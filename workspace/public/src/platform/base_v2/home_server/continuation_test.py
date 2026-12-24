"""Exercise the exact guest ticket parser and HMAC offline, with synthetic inputs."""
from continuation import HERE, MODEL, ticket, lab
from pathlib import Path
import os
import subprocess as sp
import sys
import tempfile

PREFIX=r'''
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include <errno.h>
#include <stdio.h>
#include <assert.h>
#include "s22plus_fyg8_max77705_result_parser.inc.c"
static uint8_t apt_key[32],image[32];
static int fixed_bytes(const char *path,uint8_t *p,int n){memcpy(p,image,n);return 0;}
static int problem(const char *name,long long got,long long limit){
    printf("check=%s measured=%lld limit=%lld\n",name,got,limit);
    return EIO;
}
'''
SUFFIX=r'''
int main(void){
    struct ticket t;
    assert(fread(apt_key,1,32,stdin)==32 && fread(image,1,32,stdin)==32);
    assert(fread(&t,1,sizeof t,stdin)==sizeof t);
    memset(first_boot,1,32);
    assert(!ticket_check(&t,t.start,0));
    assert(ticket_check(&t,t.start,1));
    t.state=2;
    memset(t.parent,2,32);
    ticket_mac(&t,t.mac);
    assert(!ticket_check(&t,t.end-49,1));
    assert(ticket_check(&t,t.end-48,1));
    assert(ticket_check(&t,t.start-1,1));
    assert(ticket_check(&t,t.start,0));
    for(int i=0;i<sizeof t;i++){
        struct ticket bad=t;
        ((uint8_t *)&bad)[i]^=1;
        assert(ticket_check(&bad,t.start,1));
    }
#define DENY(change) do{struct ticket q=t;change;ticket_mac(&q,q.mac);assert(ticket_check(&q,t.start,1));}while(0)
    assert(!ticket_generation(&t,t.generation));
    assert(ticket_generation(&t,first_boot));
    DENY(q.binding[7]^=1);
    DENY(q.entry--);
    DENY(q.blocks++);
    DENY(q.flushes++);
    DENY(q.state=0);
    DENY(q.end++);
    DENY(memset(q.parent,0,32));
    DENY(memcpy(q.parent,first_boot,32));
    return 0;
}
'''


def test(work):
    assert work.resolve()==work and work.parent==lab.WORK and work.name.startswith('run-')
    src=(HERE/'continuation.inc').read_text()
    mac=(work/'storage.inc').read_text()
    code=PREFIX+f'\n#define S7_LEASE_MS {MODEL.lease_seconds*1000}\n#define S7_BLOCKS {MODEL.blocks}\n#define S7_FLUSHES {MODEL.flushes}\n'
    code+=mac[mac.index('static void apt_mac'):mac.index('static int fixed_bytes')]
    code+=src[src.index('struct ticket {'):src.index('static int model_register')]
    code+=src[src.index('static void ticket_mac'):src.index('static int lab_permit')]+SUFFIX
    with tempfile.TemporaryDirectory(dir=work) as build:
        exe=Path(build)/'ticket'
        sp.run(['cc','-Os','-Wall','-Werror','-Wno-unused-function','-Wno-unused-variable',
                '-I',HERE.parents[2]/'native-init','-x','c','-','-o',exe],input=code.encode(),check=True)
        secret,image=os.urandom(32),os.urandom(32)
        sp.run([exe],input=secret+image+ticket(secret,image,1000),check=True)
    print('ticket lifetime, state, replay, dirty, limits, image and tamper PASS')


if __name__=='__main__':test(Path(sys.argv[1]))
