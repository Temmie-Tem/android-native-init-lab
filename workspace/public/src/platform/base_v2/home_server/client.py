"""Station-bound RAM client for a previously imported delivery. Never starts a run."""
import argparse
import hmac
from pathlib import Path
import os
import select
import subprocess as sp
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'diskroot'))
import slot_pc
from profiles import MODEL, STAYS
from route import RESCUE, SSH


def parser():
    cli=argparse.ArgumentParser(prog='s22')
    cli.add_argument('--profile',choices=STAYS,default=MODEL.loader)
    actions=cli.add_subparsers(dest='command',required=True)
    for name in ('show','status','watch','stop','rescue','lease'):
        actions.add_parser(name)
    for name in ('add','remove'):
        actions.add_parser(name).add_argument('key',type=Path)
    return cli


def request_stop(server,ssh,secret):
    with sp.Popen(ssh+['python3 -IB /server5_keys.py relay'],stdin=sp.PIPE,stdout=sp.PIPE) as child:
        try:
            slot_pc.check(bool(select.select([child.stdout],[],[],12)[0]),'stop_reply','late',12)
            nonce=bytes.fromhex(child.stdout.readline(66).decode())
            slot_pc.check(len(nonce)==32,'nonce_length',len(nonce),32)
            frame=server.enroll(hmac.digest(secret,server.TAG,'sha256'),nonce,'stop',b'disk\n')
            answer,_=child.communicate(frame,timeout=14)
            slot_pc.check(child.returncode==0 and answer==b'updated\n','stop','uncertain','ack')
        finally:
            if child.poll() is None:child.kill()
    print('Stop requested. Wait for disk close, Download and Android closure.')


def main(args):
    os.umask(0o077)
    cmd=args.command
    if cmd=='lease':
        import lease
        slot_pc.check(args.profile==lease.MODEL.loader,'attended_profile')
        return lease.main()
    with slot_pc.session(args.profile,'wifi',home_server=True) as active:
        server,ssh,work,seconds,proof,_,peer,live,secret=active
        slot_pc.check(ssh[-2]==str(RESCUE) and live(),'rescue_port_or_owner')
        if cmd=='show':
            if sys.stdout.isatty():
                print(f'ssh -p {SSH} lab@{peer}')
                print(sp.check_output(['ssh-keygen','-lf',slot_pc.HOST],text=True).split()[1])
            return sp.call(ssh+['cat /slot/view/status'])
        if cmd=='status':
            return sp.call(ssh+['s22-health welcome && cat /slot/view/status'])
        if cmd=='watch':
            return server.watch(ssh,work,seconds,False,proof,observer=True)
        if cmd=='rescue':
            return sp.call([ssh[0],'-tt',*ssh[1:]])
        if cmd=='stop':
            return request_stop(server,ssh,secret)
        key=server.parse(args.key.read_bytes())
        slot_pc.check(key.count(b'\n')==1,'key_count',key.count(b'\n'),1)
        proof()
        server.update(ssh,secret,cmd,key)
        print('Key change committed for subsequent logins.')


if __name__=='__main__':
    sys.exit(main(parser().parse_args()))
