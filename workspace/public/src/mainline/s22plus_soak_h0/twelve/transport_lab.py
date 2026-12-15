"""Exercise the two shipped ARM64 relays inside a disposable network-less sandbox.

The two socketpairs are the only connections. In-memory archive members, a
fictional boot ID and a deliberately synthetic route are used in the guest.
No host network interface, installed client credential or physical device is
visible to the relay. The assertions are H0 transport checks only.
"""
from contextlib import contextmanager, ExitStack
import hashlib
import json
import sys
import os
from pathlib import Path
import secrets
import socket
import ssl
import struct
import subprocess
import uuid

if __package__:
    from . import accelerate, evidence, inspect_boards as boards, plan, receiver, wire
else:
    import accelerate
    import evidence
    import inspect_boards as boards
    import plan
    import receiver
    import wire

from cryptography.hazmat.primitives import serialization
from s22plus_native_records_v3 import pin, read
from s22plus_mainline_backup_v1 import tls_context
from mainline.s22plus_native_data_backup_h0.receive_tls import verify_route_signature
from mainline.s22plus_wdt_h0.session.idle_report import calibration
from mainline.s22plus_wdt_h0.session.sustain import measurement
from mainline.s22plus_wdt_h0.watchdog_owner import _exact
require=wire.require
ROOT=boards.b.ROOT
ROUTE=struct.pack("<II",2,1)+bytes(824)
REMAP="""import os,sys,fcntl
fds=[fcntl.fcntl(int(n),fcntl.F_DUPFD_CLOEXEC,5) for n in sys.argv[1:]]
for n,v in enumerate(fds,3):
    os.dup2(v,n,inheritable=True)
os.closerange(5,1048576)
os.execv('/usr/bin/qemu-aarch64',['qemu-aarch64','/transport'])
"""


def snapshot(name):
    from mainline.s22plus_soak_h0.twelve import registry
    item=registry.match(name)
    require(item["kind"]=="board" and item["cpu"] in ("lan180","soak12-full"),"unsupported relay")
    fact=dict(package=name,ap=item["ap"],image=item["image"],cpu=item["cpu"],transport=item["roles"]["transport"])
    board=ROOT/name/"build/board"
    members,_=boards.inspect.initramfs_entries(boards.b.checked(board/"init.cpio.gz",fact["image"]))
    files={e["name"]:e["data"] for e in members}
    material={k:files[k] for k in ("identity/binding","identity/client.crt","identity/server.crt",
                                   "identity/server.key","transport")}
    require(len(members)==len(files) and hashlib.sha256(material["transport"]).hexdigest()==fact["transport"],
            "board transport changed")
    creds={key:pin(board/"keys"/key) for key in ("client.crt","client.key","server.crt")}
    for key in ("client.crt","server.crt"):
        require(hashlib.sha256(material["identity/"+key]).hexdigest()==creds[key]["sha256"],
                "certificate mismatch")
    ctx,cert=tls_context(dict(credentials=creds))
    return fact,material,ctx,cert


@contextmanager
def pair(stack):
    sockets=socket.socketpair()
    for s in sockets:
        stack.enter_context(s)
    sockets[0].settimeout(10)
    yield sockets


@contextmanager
def sandbox(material,boot):
    with ExitStack() as stack:
        a,b=stack.enter_context(pair(stack))
        c,d=stack.enter_context(pair(stack))
        args=["/usr/bin/bwrap","--unshare-all","--die-with-parent","--new-session","--clearenv",
              "--ro-bind","/usr","/usr","--symlink","usr/lib","/lib","--symlink","usr/lib64","/lib64",
              "--tmpfs","/dev","--tmpfs","/sys","--dir","/identity","--dir","/proc/sys/kernel/random",
              "--cap-drop","ALL","--setenv","LANG","C","--setenv","GOMAXPROCS","2"]
        fds=[b.fileno(),d.fileno()]
        inputs=dict(material)
        inputs["proc/sys/kernel/random/boot_id"]=boot.encode()+b"\n"
        for name,contents in inputs.items():
            fd=os.memfd_create("h0-guest",os.MFD_CLOEXEC)
            stack.callback(os.close,fd)
            require(os.write(fd,contents)==len(contents),"short member")
            os.lseek(fd,0,os.SEEK_SET)
            fds.append(fd)
            args+=["--perms","0500" if name=="transport" else "0400","--ro-bind-data",str(fd),"/"+name]
        args+=["--","/usr/bin/python3","-I","-S","-c",REMAP,str(b.fileno()),str(d.fileno())]
        proc=subprocess.Popen(args,pass_fds=fds,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                              stderr=subprocess.PIPE,env={"LANG":"C"})
        b.close()
        d.close()
        try:
            yield a,c,proc
        finally:
            if proc.poll() is None:
                proc.kill()
            proc.wait(timeout=5)
            proc.stderr.close()


def hello(tls,ctl,material,cert,boot):
    require(tls.version()=="TLSv1.3" and not tls.session_reused and
            tls.getpeercert(binary_form=True)==cert.public_bytes(serialization.Encoding.DER),
            "TLS endpoint")
    nonce=secrets.token_bytes(32)
    ctl.sendall(ROUTE)
    tls.sendall(b"W12REQ01"+nonce)
    msg=_exact(tls,972)
    length=_exact(tls,1)
    signature=_exact(tls,length[0])
    require(msg[:72]==b"W12HEL01"+material["identity/binding"]+nonce and any(msg[72:104]) and
            msg[104:140]==boot.encode() and msg[140:]==ROUTE,"identity mismatch")
    verify_route_signature(cert,dict(boot_id=boot,nonce=nonce.hex(),raw=ROUTE.hex(),
        signature=signature.hex(),peer=hashlib.sha256(tls.getpeercert(binary_form=True)).hexdigest()))
    return hashlib.sha256(msg+length+signature).digest()


def checked_close(ctl,proc):
    rc=proc.wait(timeout=10)
    require(rc==1 and not ctl.recv(1),"unexpected relay result")


def exercise(board,kind,case,previous=None):
    fact,material,ctx,cert=board
    boot=str(uuid.uuid4())
    require(fact["package"]==kind,"wrong relay")
    long=fact["cpu"]=="soak12-full"
    pilot=ROOT/"pilot/build/normal"
    panel=bytes.fromhex(read(pilot/"panel-r4.json")["raw"])
    first=14 if long else read(pilot/"perf-start.json")["step"]
    steps=accelerate.STEPS if long else read(pilot/"done.json")["steps"]
    ns=plan.NS
    if long:
        # Virtual BOOTTIME offsets. Fixed intervals deliberately cross byte
        # rollover, while real transport traffic runs without five-second sleeps.
        budget=receiver.Recovery.departure_check(0,0,plan.BUDGET*ns,plan.BUDGET*ns)
        window=budget.observe(132*ns,32000,133*ns)
        history=[]
    with sandbox(material,boot) as (a,ctl,proc):
        try:
            with ctx.wrap_socket(a) as tls:
                context=hello(tls,ctl,material,cert,boot)
                if case=="old-context":
                    require(previous is not None and previous!=context,"fresh context required")
                    tls.sendall(b"W12ALLOW"+previous)
                    checked_close(ctl,proc)
                    return context,0
                tls.sendall(b"W12ALLOW"+context)
                require(_exact(ctl,1)==b"A","start echo")
                if long:
                    deadline=window.end
                    state=receiver.Sequence(context,plan.Plan("full"),window.permit,deadline)
                for i in range(steps):
                    seq=wire.u32(i) if long else bytes([i])
                    if i==first:
                        ctl.sendall(b"\xfe")
                        require(_exact(tls,40)==(wire.PERF if long else b"W12PERF1")+context,"marker")
                        if long:
                            state.marker(context)
                    ctl.sendall((b"\1" if long else b"")+seq)
                    require(_exact(tls,40+len(seq))==(wire.STEP if long else b"W12STEP1")+context+seq,
                            "sequence")
                    if case=="wrong-ack" and i==(256 if long else 3):
                        tls.sendall((wire.CONT if long else b"W12CONT1")+context+bytes(len(seq)))
                        checked_close(ctl,proc)
                        return context,i
                    if long:
                        now=window.permit+i*5*ns
                        state.request(wire.STEP,context+seq,now)
                        def save(index,at,choice):
                            require(index==len(history) and at==now,"decision order")
                            history.append(choice)
                        go=state.decision(now,not (case=="late-stop" and i==161),
                                          save,tls.sendall,lambda:now,lambda:True)
                        if not go:
                            checked_close(ctl,proc)
                            require(case=="late-stop" and i==161 and history==["CONT"]*161+["STOP"],
                                    "unexpected stop")
                            return context,i
                    else:
                        tls.sendall(b"W12CONT1"+context+seq)
                    require(_exact(ctl,len(seq))==seq,"echo")
                    if not i:
                        payload=len(panel).to_bytes(2,"big")+panel
                        ctl.sendall(payload)
                        require(_exact(tls,40+len(payload))==b"W12PNL01"+context+payload,"panel")
                if long:
                    raw=(ROOT/"accel1/actor.bin").read_bytes()
                    report=evidence.trace(raw,plan.Plan("full"),steps,calibration())
                    require(report["first"]+1==first,"marker position")
                    ctl.sendall(b"\xff"+raw)
                    now=window.origin+43342*ns
                    proof=state.finish(lambda n:_exact(tls,n),lambda:now,lambda:True,calibration(),now)
                    require(proof["raw_sha256"]==hashlib.sha256(raw).hexdigest() and
                            history==["CONT"]*steps,"trace or decisions changed")
                    def receipt(reply):
                        if case=="bad-final":
                            reply=reply[:-1]+bytes([reply[-1]^1])
                        tls.sendall(reply)
                    state.acknowledge(receipt,lambda:now,lambda:True)
                    if case=="bad-final":
                        checked_close(ctl,proc)
                        return context,steps
                else:
                    raw=bytes.fromhex(read(pilot/"idle.json")["raw"])
                    require(measurement(raw,"lan180",steps)["status"]=="MEASURED","pilot report")
                    payload=len(raw).to_bytes(2,"big")+raw
                    ctl.sendall(b"\xff"+payload)
                    require(_exact(tls,80+len(payload))==b"W12IDL01"+context+payload+b"W12DONE1"+context,
                            "pilot terminal")
                require(case=="normal" and _exact(ctl,1)==b"D" and proc.wait(timeout=10)==0,
                        "missing final acknowledgement")
                return context,steps
        except (OSError,EOFError):
            if proc.poll() is not None:
                print("guest exit",proc.returncode,"stderr bytes",len(proc.stderr.read()),file=sys.stderr)
            raise


def cross_client(board,other):
    """Two local fixtures. Authenticate the server but present the other test certificate."""
    fact,material,_,cert=board
    keys=ROOT/other/"build/board/keys"
    target=ROOT/fact["package"]/"build/board/keys"
    require((keys/"client.crt").read_bytes()!=material["identity/client.crt"],"identical fixtures")
    ctx,_=tls_context(dict(credentials={n:pin((target if n=="server.crt" else keys)/n)
                         for n in ("client.crt","client.key","server.crt")}))
    with sandbox(material,str(uuid.uuid4())) as (a,ctl,proc):
        with ctx.wrap_socket(a) as tls:
            require(tls.getpeercert(binary_form=True)==cert.public_bytes(serialization.Encoding.DER),
                    "unrelated server certificate")
            # Supply no application input. If the client were accepted the
            # guest would wait for a challenge and this negative test times out.
            try:
                response=tls.recv(1)
            except ssl.SSLError:
                response=b""
            require(not response,"unexpected response to unrelated client")
            checked_close(ctl,proc)


def rehearse(kind):
    # Fixed negative-control donors and synthetic traces are never device inputs.
    board=snapshot(kind)
    long=board[0]["cpu"]=="soak12-full"
    cross_client(board,"pilot" if long else "envelope1")
    checks=[dict(package=kind,ap=board[0]["ap"],case="other-client",acknowledged=0,completed=False)]
    previous=None
    for case in (["normal","old-context","wrong-ack"]+(["late-stop","bad-final"] if long else [])):
        previous,n=exercise(board,kind,case,previous)
        checks.append(dict(package=kind,ap=board[0]["ap"],case=case,acknowledged=n,completed=case=="normal"))
    return checks


def suite():
    checks=[row for kind in boards.EXPECTED for row in rehearse(kind)]
    return dict(physical=False,authority=False,device_actions=0,real_time=False,transport="socketpair",tests=checks)


if __name__=="__main__":
    print(json.dumps(suite(),indent=2))
