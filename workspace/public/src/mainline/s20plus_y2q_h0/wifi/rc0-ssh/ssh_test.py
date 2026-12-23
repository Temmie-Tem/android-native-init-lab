"""Positive SSH interop test. Transport is only the private virtio serial socket."""
from pathlib import Path
import os
import subprocess as sp
import time
import json
import re


def exercise(d, out, guest):
    console = out/"console.log"
    def wait(token):
        until = time.monotonic()+45
        while not console.is_file() or token not in console.read_bytes():
            if guest.poll() is not None or time.monotonic()>until:
                raise RuntimeError("VM milestone missing")
            time.sleep(.1)
    wait(b"H0_CHANNEL 7")
    assert b"SIM pin" not in console.read_bytes()
    env = dict(os.environ, LC_ALL="C", SSH_ASKPASS_REQUIRE="never")
    env.pop("SSH_AUTH_SOCK",None)
    def run(n, cmd):
        with (out/f"ssh{n}.out").open("wb") as stdout, (out/f"ssh{n}.err").open("wb") as stderr:
            sp.run(["ssh","-F","/dev/null","-T","-o",f"ProxyCommand=nc -U ch{n}",
                    "-o","HostKeyAlias=y2q-ram","-o","StrictHostKeyChecking=yes","-o","UpdateHostKeys=no",
                    "-o","UserKnownHostsFile="+str(d/"keys/known_hosts"),"-o","GlobalKnownHostsFile=/dev/null",
                    "-o","IdentitiesOnly=yes","-o","IdentityAgent=none","-o","BatchMode=yes",
                    "-o","ClearAllForwardings=yes","-o","PreferredAuthentications=publickey",
                    "-o","ConnectTimeout=12","-o","ConnectionAttempts=1","-i",d/"keys/client","lab@y2q-ram",
                    cmd],stdin=sp.DEVNULL,stdout=stdout,stderr=stderr,cwd=out,env=env,timeout=24,check=True)
        return (out/f"ssh{n}.out").read_bytes()
    before = run(1,'''set -e
test "$(id -u)" = 1000
test ! -r /etc/host
test ! -w /dev/kmsg
test ! -w /dev/i2c-0
test ! -w /run/kernel.log
grep ' /tmp tmpfs ' /proc/mounts >/dev/null
echo scratch >/tmp/probe
test "$(cat /tmp/probe)" = scratch
test -s /run/kernel.log
rc0 status''')
    assert before.strip()==b"idle"
    ready = run(2,'if rc0 id; then exit 1; fi; rc0 suppliers')
    assert ready==b"ready wl_bind=0 qmp=0\n"
    assert b"SIM pin1" not in console.read_bytes() and b"SIM pin0=1" not in console.read_bytes()
    result=run(3,'if rc0 suppliers; then exit 1; fi; rc0 link && rc0 id')
    assert b"linked wl_bind=0" in result and b"reads=1 vendor=5348 device=17525" in result
    assert result.endswith(b" end=0\n")
    wait(b"H0_ACM_END")
    final=run(4,'if rc0 link || rc0 id || rc0; then exit 1; fi; rc0 status')
    assert final==result.splitlines(keepends=True)[-1]
    snap=run(5,"cat /run/kernel.log")
    log=run(6,"dmesg")
    assert 0<len(snap)<=131072
    for raw in snap,log:
        assert b"Linux version 7.2.11" in raw and raw.count(b"Y2Q_RC0 reads=1")==1 and b"Y2Q_RC0 end=0" in raw
    line=console.read_bytes().split(b"H0_ACM 00 480 ")[1].splitlines()[0]
    assert line.endswith(final.strip()) and len(line)<512
    assert run(7,"cat /tmp/probe")==b"scratch\n"
    assert console.read_bytes().count(b"Y2Q_RC0 request=")==3
    (out/"ssh.json").write_text(json.dumps(dict(lab=True, ordered=True, replay_refused=True,
        tmpfs=True,snapshot=len(snap),dmesg=len(log),acm_bytes=len(line)+1))+"\n")
