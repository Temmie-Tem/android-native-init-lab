"""Attended PC observer. Never issues, updates or removes a grant."""
from hashlib import sha256
import hmac
import json
import os
from pathlib import Path
import select
import subprocess as sp
import sys
import time
import uuid

from profiles import MODEL,STORAGE,lease_policy

MAIN=Path(__file__).resolve().parents[7]/'android-native-init-lab'
PRIVATE=MAIN/'workspace/private'
SESSION=PRIVATE/'s22plus-lean-session.json'


def ms():
    return time.clock_gettime_ns(time.CLOCK_BOOTTIME)//1_000_000


def check(ok,key):
    if not ok:raise ValueError('check='+key+' measured=mismatch limit=attended_sealed')


def canonical(value):
    return json.dumps(value,sort_keys=True,allow_nan=False,separators=(',',':')).encode()


def eligible(task,grant,departure,target,now):
    check(set(grant)-{'hands_off','ap_sha256','checked_runs'}==
          {'storage','device','target','scope','end_unix','attendance'},'session_fields')
    c=grant.get('storage')
    check(type(c) is dict and set(c)==set(STORAGE)|{'end_unix','away'},'consent_fields')
    check(c['away'] is False and type(c['end_unix']) is int and type(grant['end_unix']) is int
          and now<c['end_unix']<=grant['end_unix'],'consent_term')
    check(canonical({k:c[k] for k in STORAGE})==canonical(STORAGE)==canonical(task.get('storage')),'consent_scope')
    check(grant['device']==target and grant['scope']==task['scope'] and
          grant['target']==task['target']==departure['target'] and
          grant['attendance'] in ('attended','mixed') and departure['attendance']=='attended','attendance')
    check(task['ap']==departure['candidate_ap'] and
          grant.get('ap_sha256',task['ap']['sha256'])==task['ap']['sha256'],'ap')
    return c['end_unix']


class Authority:
    """Anchor once to a single live owner. A backward clock step buys no time."""
    def __init__(self,run,boot,reader,target):
        self.run,self.boot,self.read,self.target=run,boot,reader,target
        self.original=self.deadline=None
        self.final=False
        self.revoked=False

    def remaining(self):
        try:
            check(not self.revoked and self.run.parent==PRIVATE/'runs/s22plus-lean','owner')
            task=self.read(self.run/'task.json')
            departure=self.read(self.run/'download.json')
            check(not any(os.path.lexists(self.run/p) for p in
                          ('result.json','station/shutdown.json','recovery.json')),'closed')
            check(SESSION.is_file() and SESSION.resolve()==SESSION and not SESSION.stat().st_mode&0o077,
                  'private_grant')
            grant=self.read(SESSION)
            now=ms()
            wall=time.time()
            end=eligible(task,grant,departure,self.target,wall)
            identity=sha256(canonical([task,departure,grant,self.boot])).hexdigest()
            bound=now+int(1000*(end-wall))
            if self.original is None:
                self.original,self.deadline=identity,bound
            check(identity==self.original,'changed')
            self.deadline=min(self.deadline,bound)
            check(self.deadline>now,'expired')
            return self.deadline-now
        except Exception:
            self.revoked=True
            return 0

    def message(self,nonce):
        check(len(nonce)==32,'challenge')
        stamp=int.from_bytes(nonce[:8],'big')
        policy=lease_policy()
        ttl=min(self.remaining(),policy['duration_ms'])
        if ttl<=policy['drain_ms']:
            self.revoked=True
            ttl=0
        action='permit' if ttl else 'withdraw'
        fields=(self.boot,stamp,stamp+ttl,MODEL.blocks,MODEL.flushes,policy['scope'],self.original or '0'*64)
        return action,(' '.join(map(str,fields))+'\n').encode()


def transfer(active,owner):
    server,ssh,_,_,_,_,_,live,secret,run,boot=active
    check(run==owner.run and boot==owner.boot and live(),'active_boot')
    with sp.Popen(ssh+['python3 -IB /server5_keys.py relay'],stdin=sp.PIPE,stdout=sp.PIPE,
                  stderr=sp.DEVNULL) as proc:
        try:
            check(select.select([proc.stdout],[],[],7)[0],'lease_reply')
            nonce=bytes.fromhex(proc.stdout.readline(66).decode())
            # Re-read after the SSH handshake, immediately before authorizing.
            check(live(),'live')
            op,msg=owner.message(nonce)
            payload=server.enroll(hmac.digest(secret,server.TAG,'sha256'),nonce,op,msg)
            reply,_=proc.communicate(payload,timeout=6)
            check(proc.returncode==0 and reply==b'updated\n','lease_ack')
            owner.final=op=='permit' and int(msg.split()[2])-int(msg.split()[1])<MODEL.lease_seconds*1000
            return op
        finally:
            if proc.poll() is None:proc.kill()


def renew(owner,session):
    for link in ('usb','wifi'):
        try:
            with session(MODEL.loader,link,home_server=True,lease=True) as active:
                return transfer(active,owner)
        except Exception:
            continue
    return None


def main():
    import slot_pc
    sys.path[:0]=[str(MAIN/'workspace/public/src/scripts/revalidation'),str(MAIN/'workspace/public/src')]
    import s22plus_lean as lean
    check(lean.ROOT==MAIN and SESSION==lean.ROOT/lean.SESSION,'main')
    lean._selected()
    owner=None
    for link in ('usb','wifi'):
        try:
            with slot_pc.session(MODEL.loader,link,home_server=True,lease=True) as active:
                run,boot=active[-2:]
                check(str(uuid.UUID(boot))==boot,'boot')
                owner=Authority(run,boot,lean.read,lean.target.TARGET)
                break
        except Exception:continue
    check(owner is not None,'live_station')
    try:
        return maintain(owner,slot_pc.session)
    except KeyboardInterrupt:
        print("Renewal stopped. Remain present for disk close and return.",flush=True)


def maintain(owner,session):
    # A changed grant is terminal. A transport failure can only prompt
    # another fresh challenge, never retransmission of an old frame.
    while True:
        start=ms()
        if (owner.run/'result.json').exists() or (owner.run/'station/shutdown.json').exists():return
        allowed=owner.remaining()
        if not allowed:owner.revoked=True
        # The final short permit already has an absolute monotonic end.
        # Poll for revocation but never push its deadline forward.
        if allowed and owner.final:
            time.sleep(.25)
            continue
        result=renew(owner,session)
        print(result or 'No acknowledgement. The local deadline still applies.',flush=True)
        if result=='withdraw':return
        if owner.revoked:
            if not result:raise SystemExit('Withdrawal not acknowledged. Stay for recovery.')
            return
        due=start+(MODEL.renew_seconds*1000 if result else 5000)
        while ms()<due and owner.remaining():
            time.sleep(.25)
