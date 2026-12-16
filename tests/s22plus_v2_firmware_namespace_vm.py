"""H0 firmware lookup using the retained ARM64 kernel and a synthetic blob.

Separate QEMU boots. No USB pass-through, persistent disk, device credentials,
real firmware, platform drivers or external NIC. Only the guest loads the
fixture module. Run in the private lab namespaces used for the USB VM.
"""
from pathlib import Path
import json
import os
import stat
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import s22plus_v2_usb_regression as lab

MODULE = r"""
#include <linux/completion.h>
#include <linux/device.h>
#include <linux/firmware.h>
#include <linux/module.h>
#define STEM "brcm/brcmfmac4389c1-pcie"
#define BOARD ".samsung,g0q"
static int async_rc;
static DECLARE_COMPLETION(loaded);

static int check(const struct firmware *fw)
{
    int rc = !fw ? -ENOENT : fw->size == 8 && !memcmp(fw->data, "verified", 8) ? 0 : -EBADMSG;
    if (fw)
        release_firmware(fw);
    return rc;
}

static void finished(const struct firmware *fw, void *data)
{
    async_rc = check(fw);
    complete(&loaded);
}

static int binary(struct device *d, bool alt)
{
    int rc;
    reinit_completion(&loaded);
    if (alt)
        rc = firmware_request_nowait_nowarn(THIS_MODULE, STEM BOARD ".bin", d,
                                             GFP_KERNEL, NULL, finished);
    else
        rc = request_firmware_nowait(THIS_MODULE, true, STEM ".bin", d,
                                     GFP_KERNEL, NULL, finished);
    if (rc)
        return rc;
    wait_for_completion(&loaded);
    return async_rc;
}

static int sync_read(struct device *d, const char *file)
{
    const struct firmware *fw;
    int rc = firmware_request_nowarn(&fw, file, d);
    return rc ? rc : check(fw);
}

static int __init lookup(void)
{
    const struct firmware *fw;
    struct device *d = root_device_register("namespace-test");
    int direct, alt, image, txt, clm_alt, clm;
    if (IS_ERR(d))
        return PTR_ERR(d);
    alt = binary(d, true);
    image = binary(d, false);
    txt = sync_read(d, STEM BOARD ".txt");
    clm_alt = sync_read(d, STEM BOARD ".clm_blob");
    clm = sync_read(d, STEM ".clm_blob");
    direct = request_firmware_direct(&fw, "regulatory.db", d);
    if (!direct)
        direct = check(fw);
    root_device_unregister(d);
    if (alt != -ENOENT || clm_alt != -ENOENT || image != txt ||
        txt != clm || clm != direct)
        return -EBADMSG;
    return direct;
}
module_init(lookup);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("QEMU-only synthetic firmware namespace lookup");
"""

INIT = r"""
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <sched.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/reboot.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/wait.h>
#include <unistd.h>
#define NEED(expr) do { if(!(expr)) { dprintf(2,"FW_ERROR %d %d\n",__LINE__,errno); _exit(91); } } while(0)
int main(void) {
    if(getpid()!=1 || access("/firmware-vm",F_OK))return 1;
    NEED(!mount("devtmpfs","/dev","devtmpfs",MS_NOSUID|MS_NOEXEC,NULL));
    NEED(!mount("proc","/proc","proc",MS_NOSUID|MS_NOEXEC,NULL));
    NEED(!mount("sysfs","/sys","sysfs",MS_NOSUID|MS_NOEXEC,NULL));
    int f=open("/dev/ttyAMA0",O_RDWR|O_NOCTTY);
    NEED(f>=0);
    for(int i=0;i<3;i++)NEED(dup2(f,i)==i);
    pid_t pid=fork();
    NEED(pid>=0);
    if(!pid) {
        int mode=open("/firmware-vm",O_RDONLY);
        char test=0;
        NEED(mode>=0 && read(mode,&test,1)==1);
        if(test!='0') {
            NEED(!unshare(CLONE_NEWNS));
            NEED(!mount(NULL,"/",NULL,MS_REC|MS_PRIVATE,NULL));
        }
        NEED(!mount("tmpfs","/run","tmpfs",MS_NOSUID|MS_NODEV,"size=12m,nr_inodes=256,mode=0755"));
        NEED(!mkdir("/run/net",0700));
        NEED(!mount("/network","/run/net",NULL,MS_BIND,NULL));
        NEED(!mount(NULL,"/run/net",NULL,MS_REMOUNT|MS_BIND|MS_RDONLY|MS_NOSUID|MS_NODEV,NULL));
        struct stat src,alias,other;
        NEED(!stat("/network/fw/brcm/brcmfmac4389c1-pcie.bin",&src));
        NEED(!stat("/run/net/fw/brcm/brcmfmac4389c1-pcie.bin",&alias));
        NEED(src.st_dev==alias.st_dev && src.st_ino==alias.st_ino);
        int visible=!stat("/proc/1/root/run/net/fw/brcm/brcmfmac4389c1-pcie.bin",&other);
        NEED(visible || errno==ENOENT);
        const char *path=test=='2'?"/network/fw":"/run/net/fw";
        int p=open("/sys/module/firmware_class/parameters/path",O_WRONLY);
        NEED(p>=0 && write(p,path,strlen(path))==(ssize_t)strlen(path) && !close(p));
        int mod=open("/lookup.ko",O_RDONLY);
        NEED(mod>=0);
        int rc=syscall(SYS_finit_module,mod,"",0);
        int result=rc<0?-errno:rc;
        dprintf(2,"FW_RESULT %c alias_in_pid1=%d request=%d\n",test,visible,result);
        _exit(0);
    }
    int status;
    NEED(waitpid(pid,&status,0)==pid && !status);
    dprintf(2,"FW_END\n");
    reboot(RB_POWER_OFF);
    return 1;
}
"""


def main():
    lab.require(__debug__ and sys.flags.isolated and os.geteuid()==0 and
                all(os.readlink("/proc/self/ns/"+k)!=os.environ["HOST_"+k] for k in ("net","mnt")),
                "isolated VM only")
    lab.require(lab.sha(lab.build.PERF_KERNEL)=="3f23ce796895f70ab92cd9b8df52291c3125790ee45956c99be14cfbc819458c",
                "kernel drift")
    lab.vm.checked(lab.vm.QEMU,"15d18809121fe6237c9170a5d820cc44196942d1df2df0dad0c5d8cd6154b35e")
    d = Path(tempfile.mkdtemp(dir=lab.OUT,prefix="s22plus-firmware-mount-vm-"))
    print(d.name,flush=True)
    (d/"lookup.c").write_text(MODULE)
    (d/"Makefile").write_text("obj-m := lookup.o\n")
    subprocess.run(["bwrap","--unshare-all","--die-with-parent","--new-session","--ro-bind","/","/",
        "--proc","/proc","--dev","/dev","--tmpfs","/tmp","--bind",d,d,"--chdir",d,"--cap-drop","ALL",
        "make","--no-print-directory","-C",lab.K,"ARCH=arm64","CROSS_COMPILE=aarch64-linux-gnu-",
        "M="+str(d),"modules"],check=True)
    (d/"init.c").write_text(INIT)
    subprocess.run(["aarch64-linux-gnu-gcc","-O2","-Wall","-Werror","-static",d/"init.c","-o",d/"init"],check=True)
    entries = {n:(b"",stat.S_IFDIR|0o755,0,0,0)
               for n in ("dev","proc","sys","run","network","network/fw","network/fw/brcm")}
    for n in ("init","lookup.ko"):
        entries[n] = ((d/n).read_bytes(),stat.S_IFREG|0o500,0,0,0)
    for name in ("regulatory.db", "brcm/brcmfmac4389c1-pcie.bin",
                 "brcm/brcmfmac4389c1-pcie.samsung,g0q.txt", "brcm/brcmfmac4389c1-pcie.clm_blob"):
        entries["network/fw/"+name] = (b"verified",stat.S_IFREG|0o400,0,0,0)
    result = {}
    for i, (name,visible,rc) in enumerate([("shared",1,0),("private_alias",0,-2),("private_source",0,0)]):
        entries["firmware-vm"] = (str(i).encode(),stat.S_IFREG|0o400,0,0,0)
        ram = d/(name+".cpio.gz")
        ram.write_bytes(lab.codec().archive(entries))
        cmd = [lab.vm.QEMU,"-machine","virt,gic-version=3,virtualization=on","-cpu","cortex-a76",
               "-smp","2","-m","768","-nodefaults","-display","none","-monitor","none","-no-reboot",
               "-serial","stdio","-nic","none","-kernel",lab.build.PERF_KERNEL,"-initrd",ram]
        log = d/(name+".log")
        with log.open("xb") as out:
            subprocess.run(cmd,cwd=d,check=True,stdin=subprocess.DEVNULL,stdout=out,stderr=subprocess.STDOUT,
                           env=dict(LD_LIBRARY_PATH=str(lab.vm.QROOT/"usr/lib/x86_64-linux-gnu"),LANG="C"),
                           timeout=35)
        marks = [s for s in log.read_text(errors="replace").splitlines() if s.startswith("FW_")]
        print(name,marks,flush=True)
        lab.require(marks==[f"FW_RESULT {i} alias_in_pid1={visible} request={rc}", "FW_END"],"unexpected lookup")
        result[name]=dict(events=marks,log=lab.sha(log),ram=lab.sha(ram))
    (d/"result.json").write_text(json.dumps(dict(kernel=lab.sha(lab.build.PERF_KERNEL),
        module=lab.sha(d/"lookup.ko"), test=lab.sha(Path(__file__)), cases=result,
        authority=False, physical=False,device_actions=0),indent=2))


if __name__=="__main__":
    os.umask(0o077)
    main()
