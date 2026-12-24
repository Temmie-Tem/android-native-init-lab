"""Offline S3 and supervised S4 inputs, sharing the reviewed S2b handover."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys

import pair_build
from pair_driver import OUT as PREV
from slot_driver import ROOT,PROFILES
from server_profiles import SERVERS
from s1 import HERE, PRIVATE, WORK, require, only, sha, publish, pin, sp
from s22plus_native_records_v3 import read, verify
import read_pair

PLAN='6b956512fdd801c7283312cebfd58b4cd3da34446b98bbdd8dd341d5cc7fef23'
SLOTS=HERE/'slots'
S3=ROOT/'s3'
DEST=PRIVATE/'outputs/diskroot-s3'


def bind(run):
    old=read(PREV/'pair.json')
    result=read(run/'result.json')
    task=read(run/'task.json')
    require(result['status']=='ANDROID_CLOSED_HEALTHY' and result['candidate']=='TRANSFERRED'
            and result['ap_sha256']==task['ap']['sha256'] and result['attendance']=='attended',
            'expected a closed attended S2b')
    w=read_pair.observe(run,'write',old,3)
    require(w['post'] and w['writes']==15 and w['blocks']==22 and w['flushes']==10 and
            w['start_ms']==45000 and w['elapsed_ms']==17,'not the retained writer')
    nonce=verify(old['nonce'])
    require(sha(nonce)==sha(PREV/'nonce') and sha(ROOT/'inventory')==PLAN,'inputs')
    info=dict(census=old['census']|dict(map_sha256=w['post'].hex()),nonce=pin(nonce),
              source=pin(run/'result.json'),station=task['station'],ap=task['ap'],inventory=PLAN)
    publish(ROOT/'post.json',info)
    print('S2b task, closed result, authenticated handover, post-map, nonce and inventory verified')


def specialize(out,profile,c,vm,*,working=None):
    if working is None:
        duration,cap,soak=PROFILES[profile]
        job=3 if profile=='s3' else next(p.job for p in SERVERS.values() if p.slot==profile)
    else:
        require(profile==working.slot and working.job in (6,7),'working slot profile')
        duration,cap,soak,job=working.seconds,working.blocks,working.seconds,working.job
    for name in ('plant.inc','operate.inc','verify.inc'):
        shutil.copyfile(SLOTS/name,out/name)
    if job!=3 and working is None:
        for name in ('service.inc','session.inc','digest.inc','request.h','egress.inc','lan.inc','lan.h','forward.inc','isolate.inc','daemon.inc','copy.inc','operators.inc','clone_limits.h','inspect.inc'):
            shutil.copyfile(SLOTS/name,out/name)
        # Test-only markers written by the VM suite. 'tiny' lowers the one
        # link-group constant so a small tree crosses it. 'legacy' makes the
        # checkpoint blind to link policy, as the earlier build was, to
        # produce a closed selector that today's clone refuses.
        if (out/'tiny').exists():
            h=out/'clone_limits.h'
            h.write_text(only(h.read_text(),'#define SLOT_GROUPS 32768U','#define SLOT_GROUPS 64U'))
        if (out/'legacy').exists():
            d=out/'digest.inc'
            t=only(d.read_text(),'else if(mode!=AUTH && !S_ISDIR','else if(mode!=AUTH && mode!=SEAL && !S_ISDIR')
            d.write_text(only(t,'if(!rc && mode!=AUTH)rc=complete_groups','if(!rc && mode!=AUTH && mode!=SEAL)rc=complete_groups'))
        # On subsequent S4 boots the authenticated clean marker binds the
        # original seed. A missing or pending marker cannot use this path.
        p=out/'operate.inc'
        p.write_text(only(p.read_text(),'if (memcmp(proof.before,seed_map,32)) return problem("pre_map_match",0,1);',
                          '/* service_pass checks the S3 map or the authenticated S4 marker */'))
        # S3 stays byte-identical. Authenticate a closed slot before space
        # policy so even a nearly full filesystem permits a read-only login.
        cpart=p.read_text()
        a=cpart.index('static int space_for_job')
        b=cpart.index('static int run_pass',a)
        cpart=cpart[:a]+cpart[b:]
        p.write_text(only(cpart,'pass!=3 && space_for_job(root)','pass==2 && slot_floor(root)'))
    pre=('#define SLOT_SERVICE 1\n' if job!=3 else '')+f'#define SLOT_SECONDS {soak}\n'
    if job!=3 and working is None:
        from service_vm import home
        addr,router,_=home((ROOT/'server5.l1').read_text())
        pre+=f'#define SLOT_PEER {int(addr)}U\n#define SLOT_ROUTER {int(router)}U\n'
        pre+=f'#define SLOT_STATION "{addr}"\n#define SLOT_BLOCK_LIMIT {cap}U\n'
    pre+='static const unsigned char inventory_pin[32]={'+','.join(map(str,bytes.fromhex(PLAN)))+'};\n'
    c=pre+c
    c=only(c,'uint32_t reason,detail,kernel,samples,pre_ro,rw_ro,end_ro,pass;', '''uint32_t reason,detail,kernel,samples,pre_ro,rw_ro,end_ro,pass;
    unsigned char inventory_hash[32];
    char check[32];
    int64_t observed,wanted;
    uint32_t index,completed,job,reserved;''')
    c=only(c,'proof.reason=code; proof.detail=err;', '''proof.reason=code; proof.detail=err;
        if (!proof.check[0]) {
            snprintf(proof.check,sizeof proof.check,"gate_%u",code);
            proof.observed=err;
            proof.wanted=0;
        }''')
    health=(SLOTS/'health.inc').read_text()
    if vm:
        health=only(health,'uint64_t health=life->health,','now_ms();\n    uint64_t health=life->health,')
    c=c[:c.index('static int service_live')]+health+c[c.index('static int selected'):]
    c=only(c,'return disk==expected && part==expected ? 0 : fault(code,EROFS);',
           'return disk==expected && part==expected ? 0 : problem("effective_ro",*observed,expected?7:4);')
    # Observe the authenticated session throughout. T+30 is the RO start.
    # Admission follows the full hash pass, never an equality on elapsed I/O time.
    c=only(c,'phase!=L2_BEGIN || wait_epoch(45000)','phase!=L2_BEGIN || !service_live()')
    c=only(c,'if (proof.start>=proof.epoch+46000) return fault(20,ETIMEDOUT);',
           'if (proof.start>=proof.epoch+600000) return problem("begin_ms",proof.start-proof.epoch,600000);')
    c=only(c,'static int do_once(void)','#include "operate.inc"\nstatic int do_once(void)')
    start=c.index('#ifdef NONCE_WRITER',c.index('proof.phase=3;'))
    end=c.index('/* Sample after every return',start)
    c=c[:start]+'''    return operate();
}

'''+c[end:]
    a=c.index('    if (!proof.blocks || proof.blocks>16384')
    b=c.index('#endif',a)
    c=c[:a]+f"""    if (proof.blocks<1) return problem("min_blocks",proof.blocks,1);
    if (proof.blocks>{cap}) return problem("max_blocks",proof.blocks,{cap});
    if (proof.flushes<2) return problem("min_flushes",proof.flushes,2);
    if (proof.flushes>16384) return problem("max_flushes",proof.flushes,16384);
    if (proof.sent<=proof.flushes) return problem("min_cmds",proof.sent,proof.flushes+1);
    if (proof.sent>proof.blocks+proof.flushes) return problem("max_cmds",proof.sent,proof.blocks+proof.flushes);
    if (proof.denied) return problem("denied",proof.denied,0);
    if (proof.pending) return problem("pending",proof.pending,0);
    if (proof.failed) return problem("failed",proof.failed,0);
    if (proof.refused) return problem("refused",proof.refused,0);
    if (proof.kernel) return problem("kernel",proof.kernel,0);
    if (proof.end<=proof.start) return problem("end_ms",proof.end,proof.start+1);
    if (proof.end-proof.start>{duration*1000}) return problem("window_ms",proof.end-proof.start,{duration*1000});
""" + c[b:]
    c=only(c,'sizeof proof==256','sizeof proof==352')
    c=only(c,'proof.version=3;',f'proof.version=4; proof.job={job};')
    c=only(c,'alarm(90);',f'alarm({soak-60});')
    c=only(c,'S2REPORT','SLOTREP4')
    c=only(c,'s2-%u','slot-%u')
    c=only(c,'s2-mac','slot-mac')
    c=only(c,'s2-status','slot-status')
    c=only(c,'s2-start','slot-start')
    if job!=3:
        # Close the admission race against the independently owned return.
        c=only(c,'proof.start=now_ms();','''int idle=0;
    if (!atomic_compare_exchange_strong(&life->slot_state,&idle,1))
        return problem("return_pending",idle,0);
    if (life->slot_stop) return problem("stop_begin",1,0);
    proof.start=now_ms();''')
        c=only(c,'    proof.rc=s2_snapshot();','''    proof.rc=s2_snapshot();
    if (life->slot_state==1)
        life->slot_state=proof.release && proof.verified && !proof.rc ? 2 : 4;''')
    if job!=3:
        c=only(c,'    emit_record();\n    acm_note', '''#ifdef SERVER6
    operator_close();
    slot_status(proof.rc?"RAM fallback":"disk closed");
#endif
    emit_record();
    acm_note''')
        c=only(c,'        emit_record();','''#ifdef SERVER6
        slot_status("RAM fallback");
#endif
        emit_record();''')
    if vm:
        c=only(c,'wait_epoch(30000)','wait_epoch(200)')
    return c


def overlay(out):
    p=out/'worker.inc'
    p.write_text(specialize(out,'s3',p.read_text(),False))
    data=(ROOT/'inventory').read_bytes()
    require(hashlib.sha256(data).hexdigest()==PLAN,'inventory changed')
    return {'inventory':(data,0o100400,0,0,0)}


def board():
    require(sha(S3/'driver/g0q_ml030.ko')==read(ROOT/'modules.json')['s3'],'driver changed')
    pair_build.board('write',work=S3,source=ROOT/'post.json',overlay=overlay)


if __name__=='__main__':
    os.umask(0o077)
    if sys.argv[1]=='bind':
        bind(Path(sys.argv[2]).resolve(strict=True))
        publish(ROOT/'modules.json',{k:sha(ROOT/k/'driver/g0q_ml030.ko') for k in PROFILES})
    elif sys.argv[1]=='board':
        board()
    else:
        pair_build.pack('write',sys.argv[1:],work=S3,dest=DEST)
