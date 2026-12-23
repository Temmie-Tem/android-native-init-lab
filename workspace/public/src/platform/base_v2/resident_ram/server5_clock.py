"""Accelerate six hours of the rendered contact and feed-time predicates.
No socket, watchdog, privilege or kernel call. VM and device evidence stay separate.
"""
from pathlib import Path
import subprocess as sp
import tempfile
from server5 import PRIVATE, require


def section(folder,file,start,end):
    text=(folder/file).read_text()
    a=text.index(start)
    return text[a:text.index(end,a)]


def check(work):
    src=work/'capped/board-final'
    program=r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#define SOAK_DURATION 21600
static struct {
    int stopped, failed, returning, done;
    unsigned head;
    uint64_t epoch, lan, usb;
} state, *life=&state;
static uint64_t at;
static uint64_t now_ms(void) { return at; }
#define s4_end(name,value,limit,now) ((void)0)
#define s4_fresh(name,old,now,limit) fresh(old,now,limit)
'''
    program+=section(src,'board_guard.inc','static int fresh(', '/* PID 1 is').replace('#include "server4_diag.inc"','')
    program+=section(src,'radio_wire.inc','static int contact_window(', '#include "endpoint.inc"')
    program+=section(src,'watchdog.inc','static int in_window(', 'static int read_state(')
    # Simulate arrivals in memory. No traffic generator. Exercise the actual
    # token evaluator used in the guest module with a deterministic clock.
    program+=r'''
#include <stdbool.h>
typedef uint64_t u64;
typedef int64_t s64;
typedef uint32_t u32;
typedef int spinlock_t;
#define spin_lock_bh(x) ((void)0)
#define spin_unlock_bh(x) ((void)0)
static u64 ns;
static u64 ktime_get_ns(void) { return ns; }
'''
    program+=section(work/'kbuild','nft_limit.c','struct nft_limit {','/* Use same default')
    program+=r'''
int main(void) {
    const u64 cost=60000000000ULL/12;
    struct nft_limit bucket={.tokens=4*cost};
    struct nft_limit_priv model={.limit=&bucket,.tokens_max=bucket.tokens};
    unsigned accepts=0;
    for (int i=0;i<1000;i++) accepts+=!nft_limit_eval(&model,cost);
    assert(accepts==4);
    ns=cost-1; assert(nft_limit_eval(&model,cost));
    ns++; assert(!nft_limit_eval(&model,cost));
    puts("nft_limit 1000 logical arrivals, four admitted and 5s refill PASS");
    life->epoch=life->usb=life->lan=104999;
    unsigned cursor=0, steps=0;
    uint64_t last=life->epoch;
    for (unsigned t=0; t<=SOAK_DURATION; t+=5) {
        at=life->epoch+1000ULL*t;
        assert(in_window(last,at));
        assert(steps++ < SOAK_DURATION/5+60);
        last=at;
        if (t%30==0) life->head++;
        if (t%60) continue;
        at+=5000;
        /* Five hours without WLAN. No diagnostic or stale credit. */
        if (t>=18000) assert(record_contact('H',cursor,life->head,at)=='H');
        else assert(life->lan==life->epoch);
        if (t%300) continue;
        assert(record_contact('U',cursor,life->head,at)=='U');
        assert(!record_contact('U',cursor,life->head,at));
        assert(life->usb==at);
        cursor=life->head;
    }
    assert(steps==4321 && pulled==721 && !life->done);
    at+=3499; complete_pull(); assert(!life->done);
    at++; complete_pull(); assert(life->done);
    assert(contacts_live(life->usb+329999) && !contacts_live(life->usb+330000));
    assert(in_window(21759998,21759999) && !in_window(21759999,21760000));
    assert(!in_window(last,last+15000));
    puts("6h schedule and exact timer edges PASS");
}
'''
    for file,values in [('guardian_prefix.inc',['21820000ULL','21825000ULL']),
                        ('ram_guard.h',['epoch+820*NS_S','epoch+21820*NS_S']),
                        ('board_live.inc',['21749000','step<SOAK_DURATION/5+60']),
                        ('radio_wire.inc',['21749000']),('init.c',['until=21760000'])]:
        require(all(v in (src/file).read_text() for v in values),'absolute timer mismatch')
    require('SAMPLE_COUNT 721\n#define LAST_SAMPLE_MS 21750000' in
            (work/'kbuild/pc_service_power.c').read_text(),'wrong ADC budget')
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        exe=Path(tmp)/'clock'
        sp.run(['cc','-x','c','-std=c11','-Wall','-Werror','-o',exe,'-'],input=program.encode(),check=True)
        sp.run([exe],check=True,timeout=4)


if __name__=='__main__':
    check(PRIVATE/'scratch/server5')
