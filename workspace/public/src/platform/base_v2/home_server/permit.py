"""Embedded in the real-root RAM operator service. No disk paths."""
import fcntl
import hmac
import os
from pathlib import Path
import time


def uptime_ms():
    return time.clock_gettime_ns(time.CLOCK_BOOTTIME)//1_000_000


def challenge():
    return uptime_ms().to_bytes(8,'big')+os.urandom(24)


def receive(op,public,line,nonce,secret,enroll,policy,root=Path('/slot'),
            bootfile=Path('/proc/sys/kernel/random/boot_id'),
            window=Path('/sys/module/g0q_ml030/parameters/window')):
    def check(ok,key,value,limit):
        if not ok:raise ValueError(f'check={key} measured={value} limit={limit}')
    check(op in (b'permit',b'withdraw') and hmac.compare_digest(
          line,enroll(secret,nonce,op.decode(),public)),'lease_mac',0,1)
    boot,stamp,end,blocks,flushes,scope,consent=public.decode('ascii').split()
    check(boot==bootfile.read_text().strip(),'lease_boot',0,1)
    issue=int.from_bytes(nonce[:8],'big')
    check(str(issue)==stamp,'lease_challenge',stamp,issue)
    check(scope==policy['scope'] and len(bytes.fromhex(consent))==32,'lease_scope',0,1)
    check(int(blocks)==policy['blocks'],'lease_blocks',blocks,policy['blocks'])
    check(int(flushes)==policy['flushes'],'lease_flushes',flushes,policy['flushes'])
    with (root/'permit.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        now=uptime_ms()
        check(0<=now-issue<=policy['fresh_ms'],'lease_age',now-issue,policy['fresh_ms'])
        if op==b'withdraw':
            # Irreversible within this boot. A stop does not need a live grant.
            (root/'withdrawn').touch(exist_ok=True)
            try:window.write_text('withdraw')
            except FileNotFoundError:pass  # driver not loaded yet
            return
        dest=root/'permit'
        check(not any((root/f).exists() for f in ('withdrawn','closed','stop')),'lease_closed',1,0)
        if dest.exists():
            old=dest.read_text().split()
            check(old[0]==boot and old[6]==consent,'lease_binding',0,1)
            check(issue>int(old[1]),'lease_sequence',issue,old[1])
            check(now<int(old[2])-policy['drain_ms'],'lease_late',now,int(old[2])-policy['drain_ms'])
            check(int(end)>int(old[2]),'lease_extension',end,old[2])
        check(now+policy['drain_ms']<int(end)<=issue+policy['duration_ms'],
              'lease_end_ms',end,issue+policy['duration_ms'])
        tmp=root/'permit.next'
        tmp.write_bytes(public)
        tmp.replace(dest)
