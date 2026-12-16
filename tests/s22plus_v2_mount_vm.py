"""Host-only ARM64 comparison of mount isolation and a local socket.

Boot the exact service kernel with a small synthetic RAM archive. No drive,
network device, USB controller, firmware, host address or handset adapter.
"""
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT/"workspace/public/src"
sys.path.insert(0, str(SRC/"platform/controllers/fyg8_attended/lan"))
from baseline import OUT, codec, require, sha, unpack
import vm

GUEST = r"""
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <sched.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/mount.h>
#include <sys/reboot.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/un.h>
#include <sys/wait.h>
#include <unistd.h>

#define CHECK(action) do { if ((action)<0) { dprintf(2,"MOUNT_FAIL line=%d errno=%d\n",__LINE__,errno);_exit(2); } } while (0)

static void test(int isolated, int local) {
    if (isolated) {
        CHECK(unshare(CLONE_NEWNS));
        CHECK(mount(NULL,"/",NULL,MS_REC|MS_PRIVATE,NULL));
    }
    if (local) {
        struct sockaddr_un a={.sun_family=AF_UNIX,.sun_path="/control/session-release"};
        int s=socket(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC,0);
        CHECK(s);
        CHECK(bind(s,(struct sockaddr*)&a,sizeof(a)));
        CHECK(listen(s,1));
    }
    CHECK(mount("configfs","/config","configfs",MS_NOSUID|MS_NODEV|MS_NOEXEC,NULL));
    CHECK(chdir("/config/usb_gadget"));
    CHECK(mkdir("vm-test",0700));
    CHECK(chdir("vm-test"));
    CHECK(mkdir("configs/c.1",0700));
    CHECK(mkdir("functions/ncm.usb0",0700));
    CHECK(symlink("functions/ncm.usb0","configs/c.1/ncm.usb0"));
    CHECK(access("UDC",F_OK));
    dprintf(2,"MOUNT_OK private=%d socket=%d\n",isolated,local);
    _exit(0);
}

int main(void) {
    if(getpid()!=1) return 3;
    CHECK(mount("devtmpfs","/dev","devtmpfs",MS_NOSUID|MS_NOEXEC,NULL));
    CHECK(mount("proc","/proc","proc",MS_NODEV|MS_NOSUID|MS_NOEXEC,NULL));
    CHECK(mount("sysfs","/sys","sysfs",MS_NODEV|MS_NOSUID|MS_NOEXEC,NULL));
    int fd=open("/dev/ttyAMA0",O_RDWR|O_NOCTTY|O_CLOEXEC);
    CHECK(fd);
    CHECK(dup2(fd,2));
    unsigned char bits[2];
    int mode=open("/mode",O_RDONLY);
    CHECK(mode);
    if(read(mode,bits,2)!=2) return 4;
    pid_t p=fork();CHECK(p);
    if(!p) test(bits[0],bits[1]);
    int status=0;
    if(waitpid(p,&status,0)==p && WIFEXITED(status) && !WEXITSTATUS(status))
        dprintf(2,"MOUNT_DONE\n");
    reboot(RB_POWER_OFF);
    return 1;
}
"""


def main():
    require(__debug__ and sys.flags.isolated and os.geteuid()==0 and
            os.readlink('/proc/self/ns/net')!=os.environ['HOST_NETWORK'] and
            os.readlink('/proc/self/ns/mnt')!=os.environ['HOST_MOUNT'], "private namespaces only")
    base=OUT/'s22plus-v2-bridge-qualification-20261216/02/build'
    model=json.loads((base/'vm/build.json').read_bytes())
    kernel=vm.session_kernel(model)
    require(sha(kernel)==model['kernel']==json.loads((base/'board/build.json').read_bytes())['kernel']
            =='3f23ce796895f70ab92cd9b8df52291c3125790ee45956c99be14cfbc819458c', 'kernel drift')
    vm.checked(vm.QEMU,'15d18809121fe6237c9170a5d820cc44196942d1df2df0dad0c5d8cd6154b35e')
    root=OUT/'s22plus-v2-bridge-mount-h0-20261216'
    root.mkdir(exist_ok=True,mode=0o700)
    require(root.resolve()==root, "indirect output")
    d=Path(tempfile.mkdtemp(dir=root,prefix='comparison-'))
    print(d.name,flush=True)
    (d/'guest.c').write_text(GUEST)
    subprocess.run(['aarch64-linux-gnu-gcc','-static','-O2','-Wall','-Werror','-s',d/'guest.c','-o',d/'init'],check=True)
    entries={k:(b'',stat.S_IFDIR|0o755,0,0,0) for k in ['dev','sys','proc','config','control']}
    entries['init']=((d/'init').read_bytes(),stat.S_IFREG|0o555,0,0,0)
    cases=[]
    for private,local in ((0,0),(1,0),(0,1),(1,1)):
        entries['mode']=(bytes([private,local]),stat.S_IFREG|0o400,0,0,0)
        blob=codec().archive(entries)
        require(unpack(blob)==entries,'archive drift')
        path=d/f'{private}-{local}.cpio.gz'
        path.write_bytes(blob)
        cmd=[vm.QEMU,'-machine','virt,gic-version=3,virtualization=on','-cpu','cortex-a76','-smp','2',
             '-m','768','-nodefaults','-display','none','-monitor','none','-no-reboot','-serial','stdio',
             '-nic','none','-kernel',kernel,'-initrd',path]
        res=subprocess.run(cmd,cwd=d,env=dict(LD_LIBRARY_PATH=str(vm.QROOT/'usr/lib/x86_64-linux-gnu'),LANG='C'),
                           stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=40)
        log=d/f'{private}-{local}.log'
        log.write_bytes(res.stdout)
        ok=(res.returncode==0 and res.stdout.count(f'MOUNT_OK private={private} socket={local}'.encode())==1
            and res.stdout.count(b'MOUNT_DONE')==1 and b'MOUNT_FAIL' not in res.stdout)
        cases.append(dict(private=bool(private),local_socket=bool(local),linked=ok,
                          archive_sha256=sha(path),log_sha256=sha(log)))
        print(private,local,ok,flush=True)
    (d/'result.json').write_text(json.dumps(dict(kernel=sha(kernel),test=sha(Path(__file__)),
        ram_init=sha(d/'init'),cases=cases,physical=False,device_actions=0,udc_bound=False),indent=2))
    require(all(row['linked'] for row in cases),'inspect VM logs')


if __name__=='__main__':
    os.umask(0o077)
    main()
