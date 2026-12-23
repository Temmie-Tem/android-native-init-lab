"""Diskless QEMU trials of image C's packaged module and helper. No device I/O.

usage: split_vm.py MODE [FOLDER]
full     exact phone arguments, real 25 minute hold
fast     same with a short minute, plus a host scan of guest RAM for the pattern
flip     the host changes two held words behind the guest's back
busy     a fixture module owns four single frames in four blocks before the hold
kill     the helper is killed while the pages are held
skip     the station has stopped before the helper starts
finish   the final restart request arrives while the pages are held
panic    a kernel panic arrives while the pages are held
abort    16 MiB that the DT calls RAM answers with an external abort
unsplit  image B's tree, for MemTotal only
"""
import mmap
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import time

import pair
from rdx import HOLE, RDX, early, nodes, require, sk

BASE = 0x40000000
OLD = sk.OUT/"rdx-h0"
C = pair.OUT/"C"
FAST = 3000
ABORT = (0x0e000000, 0x0f000000)
REGIONS = {"rdx": RDX, "hole": HOLE}

GUEST = r'''
#define main board_main
#include "../C/init.c"
#undef main
#include <sys/reboot.h>
#include <termios.h>
#include <assert.h>
static int port;
static void meminfo(const char *tag)
{
    char line[128];
    FILE *f=fopen("/proc/meminfo","r");
    assert(f);
    for (int i=0;i<3 && fgets(line,sizeof line,f);i++) dprintf(port,"MEM %s %s",tag,line);
    fclose(f);
}
/* Frames of a region that the kernel had in use, per 2 MiB, before the hold. */
static void in_use(const char *name, unsigned long first, unsigned long limit)
{
    int f=open("/proc/kpageflags",O_RDONLY);
    assert(f>=0);
    dprintf(port,"USED %s",name);
    for (unsigned long p=first;p<limit;p+=512) {
        uint64_t v[512];
        unsigned n=limit-p<512?limit-p:512, used=0, slab=0, movable=0;
        assert(pread(f,v,n*8,p*8)==(ssize_t)(n*8));
        for (unsigned i=0;i<n;i++) if (!(v[i]>>10&1)) {
            used++; movable+=v[i]>>5&1; slab+=(v[i]>>7&1)||(v[i]>>26&1)||(v[i]>>32&1);
        }
        dprintf(port," %u/%u/%u",used,movable,slab);
    }
    dprintf(port,"\n");
    close(f);
}
int main(void)
{
    char mode[16]={0}, line[4096];
    assert(!mount("devtmpfs","/dev","devtmpfs",0,NULL));
    port=open("/dev/ttyAMA0",O_RDWR);
    struct termios tty;
    assert(port>=0 && !tcgetattr(port,&tty));
    cfmakeraw(&tty);
    assert(!tcsetattr(port,TCSANOW,&tty));
    dup2(port,2);
    assert(!mount("proc","/proc","proc",0,NULL) && !mount("sysfs","/sys","sysfs",0,NULL));
    int f=open("/mode",O_RDONLY), log=open("/dev/kmsg",O_RDONLY|O_NONBLOCK);
    assert(f>=0 && log>=0 && read(f,mode,sizeof mode-1)>0);
    close(f);
    life=mmap(NULL,sizeof *life,PROT_READ|PROT_WRITE,MAP_ANONYMOUS|MAP_SHARED,-1,0);
    assert(life!=MAP_FAILED);
    meminfo("start");
    if (!strcmp(mode,"unsplit")) reboot(RB_POWER_OFF);
    if (strcmp(mode,"abort")) in_use("hole",0x81200,0x83e00);
    in_use("rdx",0x800c00,0x80b900);
    if (!strcmp(mode,"busy")) assert(!load_once("/busy.ko"));
    uint64_t epoch=life->epoch=now_ms(), held=0, t;
    life->armed=life->permitted=1;
    if (!strcmp(mode,"skip")) life->stopped=1;
    int helper_pid=0, over=0;
    while (!over && now_ms()<epoch+1800000) {
        t=now_ms();
        life->last_cpu=life->last_ping=life->gauge_end=life->usb=life->lan=t;
        hold_tick();
        ssize_t n;
        while ((n=read(log,line,sizeof line-1))>0) {
            line[n]=0;
            char *s=strstr(line,"BV2 pid=");
            if (s && strstr(line,"hold-load=1")) helper_pid=atoi(s+8);
            if (strstr(line,"hold ready region=hole")) { held=now_ms(); meminfo("held"); }
            if (strstr(line,"hold-exit=")) over=1;
            if (strstr(line,"BV2 ") || strstr(line,"BUG:") || strstr(line,"WARNING:") || strstr(line,"INFO:") ||
                strstr(line,"Internal error") || strstr(line,"panic") || strstr(line,"PFNs busy"))
                dprintf(port,"NOTE %s",line);
        }
        if (held && now_ms()>held+4000) {
            if (!strcmp(mode,"kill") && helper_pid) { dprintf(port,"KILL\n"); kill(helper_pid,SIGKILL); helper_pid=0; }
            if (!strcmp(mode,"panic")) { dprintf(port,"PANIC\n"); (void)put("/proc/sysrq-trigger","c"); }
            if (!strcmp(mode,"finish")) {
                dprintf(port,"RESTART\n"); tcdrain(port);
                syscall(SYS_reboot,LINUX_REBOOT_MAGIC1,LINUX_REBOOT_MAGIC2,LINUX_REBOOT_CMD_RESTART2,"download");
            }
        }
        usleep(50000);
    }
    meminfo("end");
    dprintf(port,"DONE failed=%d stopped=%d over=%d\n",life->failed,life->stopped,over);
    tcdrain(port);
    reboot(RB_POWER_OFF);
}
'''

BUSY = r'''
#include <linux/gfp.h>
#include <linux/mm.h>
#include <linux/module.h>
static int take(unsigned long pfn)
{
	int rc = alloc_contig_range(pfn, pfn + 1, ACR_FLAGS_NONE, GFP_KERNEL);
	if (!rc)
		memset(page_address(pfn_to_page(pfn)), 0x5a, PAGE_SIZE);
	return rc;
}
static int __init busy_init(void)
{
	static const unsigned long frames[] = { FRAMES };
	int i, bad = 0;
	for (i = 0; i < ARRAY_SIZE(frames); i++)
		bad += !!take(frames[i]);
	pr_info("BV2 busy failed=%d\n", bad);
	return bad ? -EBUSY : 0;
}
module_init(busy_init);
MODULE_LICENSE("GPL");
'''
# The last one lies in the final 1 MiB block of the RDX region.
BUSY_PFNS = 0x82811, 0x82c01, 0x806333, 0x80b801


def module(folder, name, source):
    work = folder/"mod"
    work.mkdir()
    (work/f"{name}.c").write_text(source)
    (work/"Makefile").write_text(f"obj-m := {name}.o\n")
    subprocess.run(["make", "-s", "-C", pair.OUT/"src", f"O={pair.OUT}/kbuild", f"M={work}",
                    "ARCH=arm64", "CROSS_COMPILE=aarch64-linux-gnu-", "modules"], check=True)
    return (work/f"{name}.ko").read_bytes()


def tree(dest, mode):
    """Virt tree with the reservations of the tested image that fall into the guest."""
    shutil.copyfile(OLD/"virt.dtb", dest)

    def put(path, name, *values):
        subprocess.run(["fdtput", "-p", "-t", "x", dest, path, name, *map(str, values)], check=True)
    put("/chosen", "linux,usable-memory-range", 8, 0, 0, "10000000",
        *((0, "e000000", 0, "a2000000") if mode == "abort" else (0, "40000000", 0, "70000000")))
    # Low RAM ends at b0000000 so that CMA lands above the hole, as on the phone.
    if mode == "abort":     # a second bank outside QEMU's RAM, name not touched by QEMU
        put("/ram@e000000", "device_type")
        subprocess.run(["fdtput", "-t", "s", dest, "/ram@e000000", "device_type", "memory"], check=True)
        put("/ram@e000000", "reg", 0, "e000000", 0, "1000000")
    for name, value in (("#size-cells", 2), ("#address-cells", 2)):
        put("/reserved-memory", name, value)
    put("/reserved-memory", "ranges")
    source = (pair.OUT/"B/delivery/dtb") if mode == "unsplit" else C/"delivery/dtb"
    for path, row in nodes(source).items():
        if path.startswith("/reserved-memory/") and "reg" in row and "no-map" in row:
            start, size = struct.unpack(">QQ", row["reg"])
            if 0x80000000 <= start < 0xb0000000 or start >= 0x800000000:
                put(path, "reg", *(f"{x:x}" for x in struct.unpack(">4I", row["reg"])))
                put(path, "no-map")


ONES = int.from_bytes(struct.pack("<Q", 1)*512, "little")
WORDS = int.from_bytes(struct.pack("<512Q", *range(0, 4096, 8)), "little")


def pattern(pfn, flip):
    return (ONES*(0xa55ac33c96696996 ^ flip ^ pfn << 12) ^ WORDS).to_bytes(4096, "little")


def chunks(path):
    """The populated parts of guest RAM."""
    with path.open("rb") as f:
        size, at = os.fstat(f.fileno()).st_size, 0
        while at < size:
            try:
                start = os.lseek(f.fileno(), at, os.SEEK_DATA)
            except OSError:
                return
            at = os.lseek(f.fileno(), start, os.SEEK_HOLE)
            for off in range(start, at, 16 << 20):
                yield BASE+off, os.pread(f.fileno(), min(16 << 20, at-off), off)


def scan(path, flip):
    """Independent census. Which guest frames hold the full pattern right now?"""
    found = []
    for base, raw in chunks(path):
        for i in range(0, len(raw), 4096):
            page = raw[i:i+4096]
            if page[4] == (0x3c ^ flip & 0xff ^ (base+i) >> 32) and page == pattern((base+i) >> 12, flip):
                found.append((base+i) >> 12)
    count = {k: sum(a >> 12 <= p < b >> 12 for p in found) for k, (a, b) in REGIONS.items()}
    return dict(count, outside=len(found)-sum(count.values()))


def poke(path, pfn, offset):
    with path.open("r+b") as f, mmap.mmap(f.fileno(), 4096, offset=(pfn << 12)-BASE) as page:
        page[offset] ^= 0x10


def main(mode, name=None):
    folder = pair.OUT/"memc"/(name or mode)
    folder.mkdir(parents=True)
    args = "" if mode == "full" else f"minute_ms={FAST}"
    (folder/"init.c").write_text(GUEST)
    shutil.copyfile(C/"meter.c", folder/"meter.c")
    early.compile_init(folder, 1800, ["-I", C, f'-DHOLD_ARGS="{args}"'])
    ram = sk.unpack((C/"delivery/initramfs").read_bytes())
    ram = {k: ram[k] for k in ("dev", "dev/console", "proc", "sys", "hold_pages.ko")}
    ram["init"] = ((folder/"init").read_bytes(), 0o100500, 0, 0, 0)
    ram["mode"] = (mode.encode(), 0o100400, 0, 0, 0)
    if mode == "busy":
        ram["busy.ko"] = (module(folder, "busy", BUSY.replace("FRAMES", ", ".join(map(hex, BUSY_PFNS)))), 0o100400, 0, 0, 0)
    if mode == "abort":
        code = (pair.HERE/"hold_pages.c").read_text()
        for a, b in (("PAGES(0x81200000ULL, 0x83e00000ULL)", "PAGES(0x0e000000ULL, 0x0f000000ULL)"),
                     ("HOLE_PAGES == 11264", "HOLE_PAGES == 4096"),
                     ("0x81200000ULL >> PAGE_SHIFT", "0x0e000000ULL >> PAGE_SHIFT")):
            code = pair.only(code, a, b)
        ram["hold_pages.ko"] = (module(folder, "hold_pages", code), 0o100400, 0, 0, 0)
    (folder/"init.cpio.gz").write_bytes(sk.archive(ram))
    tree(folder/"guest.dtb", mode)
    memory = Path("/dev/shm")/f"s22-memc-{mode}-{os.getpid()}"
    root = sk.OUT.parent/"tools/qemu-arm64-10.2.1/root"
    command = [root/"usr/bin/qemu-system-aarch64", "-machine",
               "virt,gic-version=3,virtualization=on,memory-backend=ram", "-cpu", "cortex-a76", "-smp", "2",
               "-m", "33G", "-object", f"memory-backend-file,id=ram,size=33G,share=on,reserve=off,mem-path={memory}",
               "-nodefaults", "-display", "none", "-monitor", "none", "-serial", "stdio", "-nic", "none",
               "-kernel", OLD/"inputs/kernel/kernel", "-initrd", folder/"init.cpio.gz",
               "-dtb", folder/"guest.dtb", "-no-reboot"]
    limit = 1950 if mode == "full" else 330
    lines, scans, start, done = [], {}, time.monotonic(), None
    with (folder/"qemu.stderr").open("wb") as err, (folder/"guest.log").open("w") as log:
        p = subprocess.Popen(["timeout", "-k", "5", str(limit), *command], stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE, stderr=err, text=True, errors="replace",
                             env=dict(LD_LIBRARY_PATH=str(root/"usr/lib/x86_64-linux-gnu"), LANG="C"))
        try:
            for line in p.stdout:
                lines.append(line)
                log.write(f"{time.monotonic()-start:9.2f} {line}")
                log.flush()
                if mode == "flip" and "hold ready region=hole" in line:
                    poke(memory, 0x82345, 0x123)
                    poke(memory, 0x805555, 0xff8)
                if mode in ("full", "fast", "busy", "flip") and "region=hole" in line:
                    if "pass=2 " in line:
                        scans["written"] = scan(memory, 0)
                    if "pass=5 " in line:
                        scans["inverted"] = scan(memory, 2**64-1)
                if re.match("DONE|RESTART|PANIC", line):
                    done = time.monotonic()
            code = p.wait()
            if mode in ("abort", "panic"):      # the console is gone, read the ring from RAM
                raw = [m for _, data in chunks(memory) for m in re.findall(
                    rb"(?:Kernel panic|Internal error|Unable to handle|SError|pc :|lr :)[ -~]{1,120}", data)]
                print("ring", *dict.fromkeys(m.decode() for m in raw), sep="\n  ")
            if mode == "busy":
                with memory.open("rb") as f:
                    kept = sum(os.pread(f.fileno(), 4096, (x << 12)-BASE) == b"\x5a"*4096 for x in BUSY_PFNS)
                print("busy frames unchanged", kept, "of", len(BUSY_PFNS))
            if mode == "flip":
                print("after the end, frames still holding the inverted pattern", scan(memory, 2**64-1))
        finally:
            p.kill()
            memory.unlink(missing_ok=True)
    print("".join(x for x in lines if " touch " not in x))
    print("touch lines", sum(" touch " in x for x in lines), "scans", scans, "exit", code,
          "end after", round(time.monotonic()-done, 1) if done else None,
          "total s", round(time.monotonic()-start, 1))
    require(code == 0, "VM did not end by itself")


if __name__ == "__main__":
    os.umask(0o077)
    main(*sys.argv[1:])
