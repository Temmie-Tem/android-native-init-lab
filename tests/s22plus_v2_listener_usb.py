"""Passive listener with the real guardian startup and a guest-only dummy USB bus.

Run with the isolation and offline Go toolchain in s22plus_v2_usb_mount_vm.
The bus, adapter, platform checks and return request are virtual. A third
boot models only the lifetime of an open adapter descriptor with /dev/null.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parent))
from s22plus_v2_usb_mount_vm import CHECK, lab

ROOT = lab.OUT/"s22plus-v2-listener-qualification-20261216"
BOARD = ROOT/"01/build/board"

INSPECT = r"""
    int listening=0;
    socklen_t socket_size=sizeof listening;
    struct sockaddr_un addr={0};
    socklen_t addrlen=sizeof addr;
    if(getsockopt(release_socket,SOL_SOCKET,SO_ACCEPTCONN,&listening,&socket_size)
       || listening!=1 || fcntl(release_socket,F_GETFD)!=FD_CLOEXEC ||
       getsockname(release_socket,(struct sockaddr*)&addr,&addrlen) ||
       addr.sun_family!=AF_UNIX || strcmp(addr.sun_path,"/control/session-release"))return 89;
    dprintf(2,"LISTEN_FD %d\n",release_socket);
    struct stat a_path,b_path,view;
    if(lstat("/control/return",&a_path)||lstat("/control/session-release",&b_path)||
       lstat("/proc/1/root/control/session-release",&view)||!S_ISSOCK(a_path.st_mode)||
       !S_ISSOCK(b_path.st_mode)||a_path.st_ino==b_path.st_ino||view.st_ino!=b_path.st_ino||
       view.st_dev!=b_path.st_dev)return 80;
    dprintf(2,"PATH_CHECK distinct=1 visible=1\n");
"""


def inspect(text, step):
    lab.require(step==0, "unexpected station changes")
    return lab.once(text,"    int c=accept_peer",CHECK+INSPECT+"    int c=accept_peer")


def occupy(text, step):
    text = inspect(text,step)
    text = lab.once(text,"    mx_begin();",'''    mx_begin();
    mx.fd=open("/dev/null",O_RDONLY|O_CLOEXEC);
    if(mx.fd!=5)return 82;''')
    close = "    if(mx.fd>=0 && close(mx.fd))return 11;"
    return lab.once(text,close,r'''    if(c!=7 || pair[0]!=6 || pair[1]!=8)return 81;
    dprintf(2,"FD_CHECK tcp=%d pair=%d,%d placeholder=%d\n",c,pair[0],pair[1],mx.fd);
'''+close)


def main():
    lab.require(__debug__ and sys.flags.isolated and os.geteuid()==0 and
                all(os.readlink("/proc/self/ns/"+k)!=os.environ["HOST_"+k] for k in ("net","mnt")),
                "private VM only")
    lab.require(ROOT.resolve()==ROOT and lab.sha(BOARD/"init")==
                "54ef87c83376430e032292cdb4e1d9b544d2732c0e8f8e63293c5858916596a8", "board drift")
    lab.require(lab.sha(lab.build.PERF_KERNEL)=="3f23ce796895f70ab92cd9b8df52291c3125790ee45956c99be14cfbc819458c"
                and lab.sha(lab.G)=="10915f529f7379bf3674006d1a5e811f83e8dbe7c67ba453bc9e9c523e9fafeb",
                "kernel/guardian drift")
    lab.vm.checked(lab.vm.QEMU,"15d18809121fe6237c9170a5d820cc44196942d1df2df0dad0c5d8cd6154b35e")
    directory = Path(tempfile.mkdtemp(dir=ROOT, prefix="listener-usb-"))
    print(directory.name,flush=True)
    lab.modules(directory)
    subprocess.run(["go","build","-trimpath","-buildvcs=false","-o",directory/"client",lab.CLIENT],
                   check=True, env=dict(os.environ, GOARCH="arm64", GOOS="linux", CGO_ENABLED="0",
                                        GOPROXY="off", GOTOOLCHAIN="local"))
    results = {}
    for case, hook in (("plain",lab.station_steps), ("instrumented",inspect), ("mx_placeholder",occupy)):
        with patch.dict(lab.READY,{case:BOARD}), patch.object(lab,"station_steps",hook):
            lab.trial(directory,case)
        folder = directory/case
        lines = (folder/"serial.log").read_text(errors="replace").splitlines()
        markers = [s for s in lines if s.startswith(("NS_CHECK","LISTEN_FD","PATH_CHECK","FD_CHECK"))]
        expected = [] if case=="plain" else ["NS_CHECK distinct=1 parent_config=0", "LISTEN_FD 3",
                                             "PATH_CHECK distinct=1 visible=1"]
        if case=="mx_placeholder":
            expected.append("FD_CHECK tcp=7 pair=6,8 placeholder=5")
        lab.require(markers==expected, "unexpected path or inherited descriptor")
        results[case] = dict(markers=markers, receipt=lab.sha(folder/"result.json"))
    (directory/"result.json").write_text(json.dumps(dict(test=lab.sha(Path(__file__)),cases=results,
        physical=False,authority=False,device_actions=0),indent=2))


if __name__=="__main__":
    os.umask(0o077)
    main()
