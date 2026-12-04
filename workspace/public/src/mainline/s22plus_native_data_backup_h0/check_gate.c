/* Exercise the actual pure CDB admission predicate compiled into the composite. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "g0q_ufs_gate.h"

static void check(int expected, unsigned char op, unsigned lun, uint64_t lba, unsigned blocks, int truncate)
{
    unsigned char c[16]={op};
    unsigned n=op==0x08?6:op==0x28?10:16;
    if(n==6){c[1]=(lba>>16)&31;c[2]=lba>>8;c[3]=lba;c[4]=blocks;}
    else {
        unsigned width=n==10?4:8;
        for(unsigned i=0;i<width;i++)c[2+width-1-i]=lba>>(8*i);
        if(n==10){c[7]=blocks>>8;c[8]=blocks;}
        else for(unsigned i=0;i<4;i++)c[13-i]=blocks>>(8*i);
    }
    if (!!g0q_gate_scsi_allowed(c,n-truncate,lun)!=expected) {
        fprintf(stderr,"CDB mismatch op %u lun %u length %u\n",op,lun,n-truncate);exit(1);
    }
}
int main(void)
{
    for(int i=0;i<256;i++) {
        unsigned char c[16]={i};
        if(i!=0 && i!=3 && i!=0x12 && i!=0xa0 && i!=0x25 && i!=0x1a && i!=0x5a &&
           i!=8 && i!=0x28 && i!=0x88 && i!=0x35 && i!=0x91 && i!=0x9e && i!=0x1b &&
           g0q_gate_scsi_allowed(c,sizeof(c),0))return 2;
    }
    unsigned ops[]={0x28,0x88};
    for(size_t i=0;i<2;i++) {
        unsigned op=ops[i];
        check(1,op,0,0,6,0);check(0,op,0,0,7,0);
        check(1,op,0,12115456,3,0);check(1,op,0,62305023,1,0);
        check(0,op,0,62305023,2,0);check(0,op,0,12115455,2,0);
        check(0,op,0,62305152,1,0);check(1,op,0,62305271,9,0);
        check(0,op,0,62305279,2,0);check(0,op,1,12115456,1,0);
        check(0,op,0,12115456,0,0);check(0,op,0,12115456,1,1);
    }
    check(0,0x88,0,UINT64_MAX,2,0);check(0,8,0,0,0,0);check(1,8,0,0,1,0);
    puts("PASS media-read boundaries, LU, length, overflow and write opcode refusals");
}
