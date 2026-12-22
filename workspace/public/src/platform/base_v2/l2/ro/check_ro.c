/* Offline exhaustive opcode check against the exact rendered policy. */
#include <assert.h>
#include <string.h>
#include "g0q_ufs_gate.h"

static int scsi(unsigned char *c,unsigned n,unsigned lun,int in,int none,unsigned bytes)
{
    return g0q_gate_scsi_allowed(c,n,lun) && ro_scsi(c,n,lun,in,none,bytes);
}

int main(void)
{
    for(unsigned op=0;op<256;op++){
        unsigned char c[16]={op};
        for(unsigned n=1;n<=16;n++){
            assert(!scsi(c,n,0,0,0,4096));
            assert(!scsi(c,n,0,0,0,0));
            if(scsi(c,n,0,1,0,4096))
                assert(op==3||op==8||op==0x12||op==0x1a||op==0x25||op==0x5a||op==0xa0);
            if(scsi(c,n,0xd0,0,1,0))assert(op==0);
        }
        for(unsigned id=0;id<256;id++){
            unsigned char u[32]={0x16};
            u[12]=op;u[13]=id;
            for(unsigned write=0;write<2;write++){
                u[5]=write?0x81:1;
                int expected=write?(op==6&&id==1):(op==1||op==3||op==5);
                assert((g0q_gate_devman_allowed(u)&&ro_query(u))==expected);
                u[11]=1;
                assert(!ro_query(u));
                u[11]=0;
            }
        }
    }
    unsigned char c[16]={0x28,0,0,0xb8,0xdd,0,0,0,1};
    unsigned start=12115456;
    for(int i=0;i<4;i++)c[2+i]=start>>(24-8*i);
    assert(scsi(c,10,0,1,0,4096));
    assert(!scsi(c,10,0,1,0,512));
    assert(!scsi(c,10,1,1,0,4096));
    c[0]=0x2a;
    assert(!scsi(c,10,0,1,0,4096));
    for(int i=0;i<4;i++)c[2+i]=62305023u>>(24-8*i);
    c[0]=0x28;c[8]=2;
    assert(!scsi(c,10,0,1,0,8192));
    return 0;
}
