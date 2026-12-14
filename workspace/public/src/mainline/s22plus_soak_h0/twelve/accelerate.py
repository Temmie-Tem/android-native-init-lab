"""Time compression and framing checks. All timings are synthetic."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

if __package__:
    from . import build_long as b, evidence, wire, plan
else:
    import build_long as b
    import evidence
    import plan
    import wire

from idle_report import calibration

HERE=plan.HERE
STEPS=8660
CTX=hashlib.sha256(b"offline-only-12h").digest()
FAKE_BOOT="00000000-0000-4000-8000-000000000012"


def actor(root,out):
    source=(root/"vm/debian/service.c").read_text()
    generated,_=b.code(plan.Plan("full"),True,b.guardian(plan.Plan("full")))
    wire.require(generated==source,"changed full actor")
    block=source[source.index("#include <dirent.h>\n#include <pthread.h>"):source.index("static int service_window(pid_t pid)")]
    # This CPU fixture only takes the #ifdef BACKUP_VM branches.
    (out/"actor.inc").write_text(block)
    for name in ("accelerated.c","packet.inc"):
        shutil.copyfile(HERE/name,out/name)
    exe=out/"actor"
    b.model.compile_arm(out/"accelerated.c",exe,strict=False)
    raw=subprocess.check_output(["qemu-aarch64",exe],timeout=30)
    (out/"actor.bin").write_bytes(raw)
    tag=14695981039346656037
    for n in raw:
        tag=((tag^n)*1099511628211) & ((1<<64)-1)
    lines=b.model.system_vm(out,exe)
    wire.require(lines==[f"N9 accelerated 1 216081 43210 4322 {tag:016x}","N9 end"],"VM trace differs")
    return raw


def record(body):
    chain=hashlib.sha256(wire.PAGE+CTX).digest()
    stream=bytearray()
    for offset in range(0,len(body),plan.PAGE):
        payload=body[offset:offset+plan.PAGE]
        head=wire.HEADER.pack(STEPS,offset//plan.PAGE,len(payload))
        stream.extend(wire.PAGE+CTX+head+chain+payload)
        chain=hashlib.sha256(chain+head+payload).digest()
    return bytes(stream)+wire.DONE+CTX+wire.u32(STEPS)+chain


def relay(root,out,raw):
    text=(root/"vm/transport.go").read_text()
    begin=text.index("for step := uint32(0)")
    end=text.index("func main()",begin)
    body=text[begin:end]
    prefix=text[text.index("func same("):text.index("func run()")]
    # Two in-memory byte streams, with the actual generated ARM64 relay loop.
    src="""
package main
import ("os";"crypto/sha256";"encoding/binary";"time";"bytes";"fmt";"io")
type end struct { *bytes.Reader; output bytes.Buffer }
func(e *end)SetDeadline(t time.Time)error{return nil}
func(e *end)Write(p []byte)(int,error){return e.output.Write(p)}
"""+prefix+"""
func loop(ctl,sc *end,ctx [32]byte) error{
var err error
"""+body+"""
func input(name string)*end{
    data,e:=os.ReadFile(name)
    if e!=nil{panic(e)}
    return &end{Reader:bytes.NewReader(data)}
}
func main(){
    ctl,sc:=input("ctl"),input("host")
    ctx:=sha256.Sum256([]byte("offline-only-12h"))
    if err:=loop(ctl,sc,ctx);err!=nil || ctl.Len()!=0 || sc.Len()!=0 {os.Exit(2)}
    if os.WriteFile("guest",sc.output.Bytes(),0600)!=nil ||
       os.WriteFile("echo",ctl.output.Bytes(),0600)!=nil {os.Exit(3)}
}
"""
    (out/"probe.go").write_text(src)
    subprocess.run(["go","build","-trimpath","-o",out/"probe",out/"probe.go"],check=True,
        env=dict(os.environ,GOOS="linux",GOARCH="arm64",CGO_ENABLED="0",GOPROXY="off"),timeout=90)
    ctl,host,expected,echo=(bytearray() for _ in range(4))
    for i in range(STEPS):
        seq=wire.u32(i)
        if i==14:
            ctl.append(254)
            expected.extend(wire.PERF+CTX)
        ctl.extend(b"\1"+seq)
        host.extend(wire.CONT+CTX+seq)
        echo.extend(seq)
        expected.extend(wire.STEP+CTX+seq)
        if i==0:
            ctl.extend(b"\0\1X")
            expected.extend(b"W12PNL01"+CTX+b"\0\1X")
    terminal=record(raw)
    ctl.extend(b"\xff"+raw)
    host.extend(wire.SAVED+terminal[-68:])
    (out/"ctl").write_bytes(ctl)
    (out/"host").write_bytes(host)
    subprocess.run(["qemu-aarch64",out/"probe"],cwd=out,check=True,timeout=35)
    actual=(out/"guest").read_bytes()
    wire.require(actual==expected+terminal and (out/"echo").read_bytes()==echo+b"D","relay output differs")
    wire.require(wire.replay(actual[-wire.TOTAL:],CTX,STEPS)==raw,"wrong terminal payload")
    return hashlib.sha256(actual).hexdigest()


def synthetic_lan(p):
    digest=hashlib.sha256(FAKE_BOOT.encode()+b"\n"+b"Z"*(65536-37)).digest()
    raw=bytearray()
    for i in range(p.counts()["raw_get_ceiling"]):
        t=plan.NS+i*plan.GET_NS
        raw.extend(evidence.LAN.pack(t,t+1000000,t+2000000,8080,digest))
    data=evidence.http_summary(raw,FAKE_BOOT,p,plan.NS,plan.NS*(p.seconds+18))
    wire.require(len(data["windows"])==4320 and data["bytes"]==p.counts()["central_max_bytes"]>2**32,"HTTP count overflow")
    return dict(interval_ns=plan.GET_NS,records=data["raw_count"],central_count=data["requests"],bytes=data["bytes"],
                intervals=len(data["windows"]),digest=hashlib.sha256(raw).hexdigest())


def run(root,out):
    wire.require(not out.exists() and root.is_relative_to(b.ROOT.resolve()) and
                 out.is_relative_to(b.ROOT.resolve()),"fresh private directory")
    os.umask(0o077)
    out.mkdir()
    raw=actor(root,out)
    p=plan.Plan("full")
    cpu=evidence.trace(raw,p,STEPS,calibration())
    checksum=relay(root,out,raw)
    result=dict(stage="H0_SYNTHETIC_ONLY",real_time=False,physical=False,authority=False,
                device_actions=0,modeled_cpu_s=cpu["elapsed_s"],scans=cpu["scans"],steps=STEPS,
                worker_checks=cpu["checks"],battery=len(cpu["meters"]),cpu_rows=len(cpu["rows"]),
                pages=plan.PAGES,raw_bytes=len(raw),wire_sha256=checksum,lan=synthetic_lan(p),
                modeled_faults=["late-scan","worker-authorization-loss","service-loss"])
    (out/"summary.json").write_text(json.dumps(result,indent=2)+"\n")
    print(result)


if __name__=="__main__":
    run(*(Path(x).resolve() for x in sys.argv[1:]))
