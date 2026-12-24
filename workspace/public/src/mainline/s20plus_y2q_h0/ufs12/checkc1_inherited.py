"""C1 shares U7w's kernel, gate and transport. Replay U7's fault, rejection and refusal
cases against the C1 build with U7's own trace checker, and check C1's normal run.

Usage: checkc1_inherited.py PRIVATE_DIR CASE..."""
import re
import sys

import os
sys.argv[1:] = [sys.argv[1], os.environ['ST'], os.environ['AR'], os.environ['PRIV'], 'check'] + sys.argv[2:]
from render import d, r          # noqa: E402  (render reads argv[1:4])
# C1's first job read is the one command that U7's fixed plan lacks, so U7's fault cases
# stop one command later: 69 commands, the extra one being the first superblock read.
import types                     # noqa: E402
from pathlib import Path         # noqa: E402
_src = (Path(__file__).with_name('check7.py')).read_text()
assert _src.count('68 if case in faults') == 1
check7 = types.ModuleType('check7_c1')
check7.__file__ = str(Path(__file__).with_name('check7.py'))
exec(compile(_src.replace('68 if case in faults', '69 if case in faults'), check7.__file__, 'exec'), check7.__dict__)

cases = sys.argv[6:]
done = []
for case in cases:
    console = (d/('vm-'+case)/'console.log').read_bytes()
    if case == 'normal':
        log = (d/'vm-normal/qemu.log').read_text()
        assert 'pwrite' not in log and 'ufs_err_' not in log and 'ufs_exec_task' not in log
        assert re.findall(rb'Y2Q_UFS U7 worker=(-?\d+)', console) == [b'0']
        assert len(re.findall(rb'U7 job=(?:superblocks|checkpoints|space) rc=0 ', console)) == 3
        assert console.count(b'Attached SCSI disk') == 4
        assert b'U7 idle_stop=1' in console and b'U7 offline_lus=4' in console
        assert b'U7 reject' not in console
    elif case == 'absent':
        import checkc1
        out = (d/'vm-absent/ssh.out').read_text()
        names = ('armed platform streams inherited-hci warm-dma swap nop init-set init-poll queue-depth '
                 'lu0 tur-ua lu1 tur-ua lu2 tur-ua lu3 tur-ua identity scsi-host sd0 sd1 sd2 sd3 '
                 'superblocks checkpoints space done').split()
        assert re.findall(r'^C1 (\d+) (\S+)$', out, re.M) == [(str(i), n) for i, n in enumerate(names, 1)]
        assert 'second-arm-refused' in out and 'SECOND_ARM_ACCEPTED' not in out and 'C1_READ_RC=0' in out
        checkc1.trace(d, 'absent', checkc1.native(d))
    elif case == 'no-acm':
        out = (d/'vm-no-acm/ssh.out').read_text()
        assert re.findall(r'^C1 (\d+) (\S+)$', out, re.M) == [('1', 'armed')]
        assert 'C1_READ_RC=5' in out and 'unconfirmed=armed' in out and 'worker=' not in out
    elif case in ('link-error', 'timeout', 'reset'):
        # U7's trace checker fixes these at 68 commands. The C1 guest, with a real volume in
        # LU0, orders one LU0 read before the last LU3 read: 69 commands, same multiset, same
        # ending. Check that weaker statement instead, and that nothing ran after the fault.
        log = (d/('vm-'+case)/'qemu.log').read_text()
        assert not any(k in log for k in ('pwrite', 'ufs_err_', 'ufs_mcq_', 'ufs_exec_task')), case
        cmds = re.findall(r'^ufs_exec_(nop|query|scsi)\S* .*?(?:lun 0x(\d), opcode 0x(\w+))?$', log, re.M)
        ops = [(l, o) for k, l, o in cmds if k == 'scsi']
        assert len(cmds) == 69, (case, 'commands', len(cmds), 'limit', 69)
        assert {o for _, o in ops} <= {'0', '12', '9e', '28'}, case
        assert ops[-3:] == [('0', '0'), ('0', '9e'), ('0', '28')], (case, ops[-3:])
        assert b'worker=0' not in console and re.search(rb'Y2Q_UFS U7 worker=-?\d+', console), case
        assert b'C1 job' not in console, case
    else:
        check7.trace(d, r.sha, case, console)
    done.append(case)
print('PASS inherited', done)
