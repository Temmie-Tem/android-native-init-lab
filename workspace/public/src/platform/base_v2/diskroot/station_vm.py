"""Separate diskless, armed station test. Only VM credentials and boot controls."""
import os
import shutil
import sys
from s1 import (BOARD, WORK, RO, SD, MOD, INITRD, server4_thermal, base, s,
                sk, only, sha, require, compile_case, pair)

out=WORK/'vm-short'
def assemble():
    old=s.ARM/'vm-blocked'
    server4_thermal.CAP=WORK
    server4_thermal.WORK=WORK/'fixtures'
    donor=server4_thermal.WORK/'vm-short'
    donor.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(old/'init',donor/'init')
    compile_case('vm-short')
    (out/'observe.inc').rename(out/'watchdog_observe.inc')
    p=out/'init.c'
    p.write_text(only(p.read_text(),'#include "observe.inc"','#include "watchdog_observe.inc"'))
    for name in ('worker.inc','identity.inc','observe.inc','census.inc'):
        shutil.copyfile(BOARD/name,out/name)
    p=out/'board_live.inc'
    c=only(p.read_text(),'static int sk02(void)', '#include "worker.inc"\nstatic int sk02(void)')
    board=(BOARD/'board_live.inc').read_text()
    p.write_text(only(c,'    pid_t battery=fork();',board[board.index('    pid_t census='):board.index('    pid_t battery=')]+'    pid_t battery=fork();'))
    p=out/'observe.inc'
    p.write_text(only(p.read_text(),'acm_note("l2-status",r.status);',
                      'dprintf(2,"VM census rc=%u\\n",r.status); acm_note("l2-status",r.status);'))
    base.compile_init(out,300,['-DSTATION_VM','-DBACKUP_VM','-DCANARY_H0_VM'])
    shutil.copytree(old/'keys',out/'keys')
    shutil.copyfile(s.ARM/'vm-client',WORK/'vm-client')
    stamp=os.urandom(32)
    (out/'keys/binding').write_bytes(stamp)
    payload={'init':((out/'init').read_bytes(),0o100500,0,0,0),
             'identity/binding':(stamp,0o100400,65534,65534,0)}
    for name,data in [('sd_mod.ko',(SD/'sd_mod.ko').read_bytes()),
                      ('g0q_ml030.ko',(MOD/'g0q_ml030.ko').read_bytes()),
                      ('l2.gpt',pair()),('l2.uuid',(RO/'uuid').read_bytes())]:
        payload[name]=(data,0o100400,0,0,0)
    (out/INITRD).write_bytes((old/INITRD).read_bytes()+sk.archive(payload))
    (out/'public.sha256').write_text(sha(out/INITRD))


if __name__=='__main__':
    os.umask(0o077)
    if sys.argv[1:] == ['assemble']:
        assemble()
    else:
        import exercise
        standard=exercise.command
        def accelerated(src,trace,ports):
            cmd,net,ip=standard(src,trace,ports)
            return cmd+["-accel","tcg,thread=multi,tb-size=512"],net,ip
        exercise.command=accelerated
        folder=WORK/'station-test'
        exercise.run(out,folder,'blocked')
        exercise.validate(folder,'blocked')
        require((folder/'console.log').read_text(errors='replace').count('VM census rc=19')==1,
                'expected g0q refusal on ARM virt')
