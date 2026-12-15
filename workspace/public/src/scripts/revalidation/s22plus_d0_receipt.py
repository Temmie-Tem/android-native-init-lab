"""Single-use start fence and independent settlement for foreground D0 only."""
import os
from pathlib import Path
import re

from s22plus_native_records_v3 import clock, host_boot, pin, publish, read, require, verify

PHASE = 'terminal-tool-readiness-v1'
SCHEMA = 's22plus-terminal-readiness-v2'


def command(root, task, name):
    require(re.fullmatch(r'attempt-[0-9]{5}-[0-9a-f]{32}', name), 'wrong D0 slot')
    return ['/usr/bin/python3', str(root/'workspace/public/src/scripts/revalidation/s22plus_mainline_task_v1.py'),
            '--root', str(root), 'ready', str(task), '--attempt', name]


def checked(root, folder, intent):
    base = folder.parent.parent
    task = base/'task-1/task.json'
    require(folder.parent.name == PHASE and base.parent == root/'workspace/private/outputs'
            and folder.resolve(strict=True) == folder and intent['schema'] == SCHEMA
            and intent['task'] == pin(task) and intent['command'] == command(root, task, folder.name)
            and isinstance(intent['host_boot'],str) and type(intent['boottime_ns']) is int
            and intent['device_controls'] == intent['partition_transfers'] == 0,
            'unrelated D0 receipt')
    return pin(folder/'intent.json')


def prevent_start(folder, intent):
    # Same exclusive name as the child's claim. Losing this race proves nothing.
    try:
        publish(folder/'claim.json', dict(intent=intent, state='NOT_STARTED'))
    except FileExistsError:
        pass


def run(root, task, name, check):
    folder = task.parent.parent/PHASE/name
    require(task == folder.parent.parent/'task-1/task.json' and name == folder.name, 'indirect D0 task')
    command(root, task, name)
    row=read(folder/'intent.json')
    intent = checked(root, folder, row)
    require(row['host_boot']==host_boot() and 0<row['boottime_ns']<=clock(), 'D0 start epoch mismatch')
    ticks = int(Path('/proc/self/stat').read_text().rsplit(')', 1)[1].split()[19])
    process = dict(pid=os.getpid(), start_ticks=ticks, host_boot=host_boot())
    claim = publish(folder/'claim.json', dict(intent=intent, state='ENTERED', process=process))
    # Write only after the fixed D0 function has unwound the target lease.
    result = None
    try:
        result = check(root, task)
        return result
    finally:
        publish(folder/'settled.json', dict(intent=intent, claim=claim, process=process, result=result,
                                            state='RETURNED' if result else 'FAILED', at=clock()))


def settlement(root, folder, intent, identity):
    """A new D0 child can outlive its parent. Never infer settlement from a dead PID alone."""
    if intent.get('schema') != SCHEMA or not (folder/'claim.json').exists():
        return None
    ref = checked(root, folder, intent)
    claim = read(folder/'claim.json')
    require(claim['intent'] == ref, 'foreign D0 claim')
    if claim == dict(intent=ref, state='NOT_STARTED'):
        require(not (folder/'spawned.json').exists() and not (folder/'settled.json').exists(),
                'inconsistent D0 spawn')
        return 'D0_NOT_STARTED'
    if not (folder/'settled.json').is_file():
        return None
    end = read(folder/'settled.json')
    proc = claim['process']
    require(claim['state']=='ENTERED' and proc==end['process'] and proc['host_boot']==intent['host_boot']
            and type(proc['pid']) is int and proc['pid'] > 1
            and type(proc['start_ticks']) is int and proc['start_ticks'] > 0
            and end['intent']==ref and end['claim']==pin(folder/'claim.json')
            and type(end['at']) is int and 0<intent['boottime_ns']<=end['at'], 'D0 owner changed')
    if (folder/'spawned.json').exists():
        launch = read(folder/'spawned.json')
        require(launch['intent']==ref and launch['process']==proc, 'D0 process mismatch')
    # Cross-boot receipts establish historical exit only. D0 freshness and
    # all grant, ownership and recovery epochs are checked independently.
    if intent['host_boot']==host_boot():
        require(end['at']<=clock(), 'D0 future settlement')
        current = identity(proc['pid'])
        if current == proc or (current is None and Path('/proc',str(proc['pid'])).exists()):
            return None
    if end['state']=='RETURNED':
        data=read(verify(end['result']))
        require(data['schema']=='s22plus-mainline-ready-v1' and data['task']==intent['task']
                and data['host_boot']==intent['host_boot'] and data['device_controls']==data['partition_transfers']==0
                and Path(end['result']['path']).parent.parent==folder.parent.parent/'task-1', 'foreign D0 result')
    else:
        require(end['state']=='FAILED' and end['result'] is None,'unknown D0 outcome')
    return 'D0_SETTLED'


def current_identity(pid):
    try:
        raw=Path('/proc',str(pid),'stat').read_text().rsplit(')',1)[1].split()
        return dict(pid=pid,start_ticks=int(raw[19]),host_boot=host_boot())
    except (OSError,ValueError,IndexError):
        return None


def require_returned(task_ref, result_ref):
    """Recheck the latest v2 child, also at direct grant opening and UI presentation.

    A readiness-complete row may have preceded an exception leaving the target
    lease. Historical raw validation never consults a later live attempt.
    """
    path=Path(task_ref['path'])
    base=path.parent.parent
    attempts=sorted((base/PHASE).glob('attempt-*'))
    if not attempts:
        return
    require(len(attempts)<=10000,'D0 attempt limit')
    folder=attempts[-1]
    intent=read(folder/'intent.json')
    if intent.get('schema')=='s22plus-terminal-readiness-v1':
        return
    require(intent.get('schema')==SCHEMA and intent['host_boot']==host_boot()
            and intent['task']==task_ref and path==base/'task-1/task.json'
            and settlement(path.parents[5],folder,intent,current_identity)=='D0_SETTLED',
            'latest foreground D0 did not settle')
    end=read(folder/'settled.json')
    require(end['state']=='RETURNED' and end['result']==result_ref,
            'latest D0 child did not return this exact readiness')
