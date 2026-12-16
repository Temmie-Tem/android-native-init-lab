"""Offline ARM64 dummy_hcd regression experiments. Run with python3 -I -B.
No physical USB, external network, station, service, workload or production keys.
"""
import concurrent.futures
import datetime
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.x509.oid import NameOID

TEST = Path(__file__).resolve().parent
ROOT = TEST.parent
SRC = ROOT/"workspace/public/src"
sys.path.insert(0, str(SRC/"platform/controllers/fyg8_attended/lan"))
from baseline import OUT, PILOT, sha, codec, unpack, build, require
import vm

BASE = OUT/"s22plus-v2-usb-regression-h0-20261216"
K = OUT/"s22plus-performance-h0-20261214/kernel"
G = OUT/"s22plus-fyg8-v2-enroll-20261216/rebuild/guard/io.o"
RES = SRC/"mainline/s22plus_root_handoff_h0/resident"
STATION = OUT/"s22plus-v2-station-qualification-20261216/02/build/board"
LINK = OUT/"s22plus-v2-link-qualification-20261216/01/build/board"
LAB = TEST/"s22plus_v2_usb_regression.c"
CLIENT = TEST/"s22plus_v2_usb_peer.go"
READY = {name: OUT/f"s22plus-v2-{name}-qualification-20261216/01/build/board"
         for name in ("control","readyfd")}
DRIVERS = ["drivers/net/usb/"+n+".c" for n in ("usbnet","cdc_ether","cdc_ncm")] + [
    "drivers/net/mii.c", "drivers/usb/gadget/udc/dummy_hcd.c"]
CC = ["aarch64-linux-gnu-gcc","-std=gnu11","-O2","-static","-s","-ffunction-sections","-fdata-sections",
      "-Wl,--gc-sections","-Wall","-Werror","-Wno-unused-function","-Wno-misleading-indentation",
      "-I",RES,"-I",SRC/"native-init"]
CASES = ("station","ready","mount","listener","serial","relay","link","wrong_serial","wrong_tls")

def once(s,a,b):
    require(s.count(a)==1, "donor drift: "+a[:32])
    return s.replace(a,b)

def modules(d):
    m = d/"lab"
    m.mkdir()
    for f in DRIVERS:
        shutil.copyfile(K/"source"/f,m/Path(f).name)
    (m/"Makefile").write_text("obj-m := dummy_hcd.o mii.o usbnet.o cdc_ether.o cdc_ncm.o\n")
    subprocess.run(["bwrap","--unshare-all","--die-with-parent","--new-session","--ro-bind","/","/",
        "--proc","/proc","--dev","/dev","--tmpfs","/tmp","--bind",m,m,"--chdir",m,"--cap-drop","ALL",
        "make","--no-print-directory","-C",K,"ARCH=arm64","CROSS_COMPILE=aarch64-linux-gnu-",
        "M="+str(m),"-j4","modules"],check=True)
    require(len(list(m.glob("*.ko")))==5,"modules")

def keys(d):
    build.credentials(d)
    key=serialization.load_pem_private_key((d/"server.key").read_bytes(),None)
    name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,"regression.invalid")])
    server=(x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(datetime.datetime(1970,1,1))
            .not_valid_after(datetime.datetime(2099,1,1))
            .add_extension(x509.SubjectAlternativeName([x509.DNSName("regression.invalid")]),False)
            .sign(key,hashes.SHA256()))
    (d/"server.crt").write_bytes(server.public_bytes(serialization.Encoding.PEM))

def original(base, d):
    sources=["init.c"] if base==STATION or base in READY.values() else ["debian/service.c","owner.c"]
    subprocess.run([*CC,*(base/f for f in sources),G,"-o",d/"rebuilt"],check=True)
    require(sha(d/"rebuilt")==sha(base/"init"),"different original init")
    return sources

def station_steps(s, step):
    """Cumulative changes in the same station scaffold, ending at the signed hello."""
    if step == 0:
        return s
    owner = (LINK/"owner.c").read_text()
    # Keep the station parent timer. The service-only 140 s poll appears
    # in the full link arm. First add the same ready descriptors across fork.
    s=once(s, "    pid_t child_pid=fork();", """    int ready[2];
    if(socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC,0,ready))park(6);
    pid_t child_pid=fork();""")
    s=once(s, "    if(!child_pid)_exit(observe());", """    if(!child_pid){close(ready[0]);_exit(observe());}
    close(ready[1]);""")
    setup=""
    if step >= 2:
        setup+=owner[owner.index("    if(unshare(CLONE_NEWNS)"):owner.index("    release_socket=socket(")]
    if step >= 3:
        setup+=owner[owner.index("    release_socket=socket("):owner.index("    return w12_session();")]
        setup="""    int release_socket;
    const struct sockaddr_un rendezvous = {.sun_family=AF_UNIX,.sun_path="/control/session-release"};
"""+setup
    return once(s,"static int observe(void)\n{","#include <sched.h>\n#include <sys/un.h>\nstatic int observe(void)\n{\n"+setup)

def prepare(d,case):
    service=case in ("link","wrong_serial","wrong_tls")
    step=0 if case in READY else CASES.index(case)
    base=READY.get(case, LINK if service else STATION)
    relay=LINK if step>=5 else base
    sources=original(base,d)
    text=(base/"board.inc").read_text()
    fields=dict(re.findall(r'static const char canary_(\w+)\[\]="([^"]+)";',text))
    if step>=4:
        value = re.search(r'canary_serial\[\]="([^"]+)"', (LINK/"board.inc").read_text()).group(1)
        if not service:
            text=once(text,fields["serial"],value)
        fields["serial"]=value
    defines=dict(HOST_IP=fields["host_ip"],DEVICE_IP=fields["device_ip"],MASK=fields["netmask"],
                 HOST_MAC=fields["host_mac"],SERIAL=fields["serial"],EXPECTED=(re.search(r'canary_serial\[\]="([^"]+)"',(STATION/"board.inc").read_text()).group(1) if case=="wrong_serial" else fields["serial"]),
                 REQUEST="W12REQ01" if relay==LINK else "STAREQ01",RESPONSE="W12HEL01" if relay==LINK else "STAHEL01")
    (d/"lab-address.h").write_text("".join(f'#define {k} "{v}"\n' for k,v in defines.items()))
    # Keep usb(), network(), one_entry() and the recovery VM predicates.
    # No physical route implementation or adapter access in the fixture.
    text=once(text,fields["udc"],"dummy_udc.0")
    text=text[:text.index("#define CANARY_DEBIAN_RAM")]
    text+="""
#define MX_TICK_GUARD_MS 1000U
#define MX_RECORD_SIZE 832
static struct { int fd; } mx={-1};
static void mx_tick(void){}
static void mx_fill(unsigned char *p){memset(p,0,832);p[0]=2;p[4]=1;}
static void mx_begin(void){
    dprintf(2,"VM_SETUP %llu\\n",(unsigned long long)now_ms());
}
static int vm_usb(void){
    int rc=usb();dprintf(2,"VM_BIND %d %llu\\n",rc,(unsigned long long)now_ms());
    return rc;
}
#define usb vm_usb
"""
    (d/"board.inc").write_text(text)
    for src in sources:
        p=d/src
        p.parent.mkdir(exist_ok=True)
        for h in ("peer_constants.h","phase_peer.h"):
            shutil.copyfile((base/src).parent/h,p.parent/h)
        s=(base/src).read_text().replace('"/dev/console"','"/dev/ttyAMA0"')
        if not service:
            s=station_steps(s,step)
        p.write_text(s)
    subprocess.run([*CC,"-DCANARY_H0_VM","-I",d,"-I",base,*(d/f for f in sources),LAB,G,
                    "-Wl,--wrap=m4_start_return_owner,--wrap=m4_request_end","-o",d/"init"],check=True)
    keys(d/"keys")
    entries={n:(b"",stat.S_IFDIR|(0o700 if n=="control" else 0o755),0,0,0)
             for n in ("dev","proc","sys","run","config","control","identity")}
    def put(name,b,mode=0o555,uid=0):
        entries[name]=(b,stat.S_IFREG|mode,uid,uid,0)
    put("regression-vm",b"virtual",0o444)
    put("init",(d/"init").read_bytes())
    put("client",(d.parent/"client").read_bytes())
    put("transport",(relay/"transport").read_bytes())
    if case=="wrong_tls":
        keys(d/"foreign")
    for m in (d.parent/"lab").glob("*.ko"):
        put(m.name,m.read_bytes(),0o400)
    for k in ("client.key","client.crt","server.key","server.crt","binding"):
        src="foreign" if k=="client.crt" and case=="wrong_tls" else "keys"
        put("identity/"+k,(d/src/k).read_bytes(),0o400,0 if k=="client.key" else 65534)
    if case=="wrong_tls":
        put("wrong-tls",b"reject",0o400)
        put("own.crt",(d/"keys/client.crt").read_bytes(),0o400)
    data=codec().archive(entries)
    require(unpack(data)==entries, "cpio round trip")
    (d/"lab.cpio.gz").write_bytes(data)

def trial(d,case):
    folder=d/case
    folder.mkdir()
    prepare(folder,case)
    cmd=[vm.QEMU,"-machine","virt,gic-version=3,virtualization=on","-cpu","cortex-a76","-smp","2",
         "-m","768","-nodefaults","-display","none","-monitor","none","-no-reboot","-serial","stdio",
         "-nic","none","-kernel",build.PERF_KERNEL,"-initrd",folder/"lab.cpio.gz"]
    with (folder/"serial.log").open("xb") as log:
        p=subprocess.run(cmd,cwd=folder,env=dict(LD_LIBRARY_PATH=str(vm.QROOT/"usr/lib/x86_64-linux-gnu"),LANG="C"),
                         stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,timeout=175)
    s=(folder/"serial.log").read_text(errors="replace")
    print(case,p.returncode,"VM_END" in s,flush=True)
    expected = ["VM_GUARD", "VM_SETUP", "VM_BIND 0", "VM_ENUM"]
    if case=="wrong_serial":
        expected+=["VM_WRONG_EXPECTATION"]
    else:
        expected+=["VM_NCM", "VM_TCP", "VM_TLS_REJECT" if case=="wrong_tls" else "VM_AUTH_NO_PERMIT"]
    expected+=["VM_RETURN_REQUEST","VM_END"]
    observed = [line for line in s.splitlines() if line.startswith("VM_")]
    require(p.returncode==0 and len(observed)==len(expected)
            and all(x==y or x.startswith(y+" ") for x,y in zip(observed,expected)), "check VM stages")
    times = {x.split()[0]:int(x.split()[-1]) for x in observed if x.split()[-1].isnumeric()}
    require(list(times.values())==sorted(times.values()) and 32000 <= times["VM_SETUP"] < 60000
            and times["VM_RETURN_REQUEST"]<150000, "guest timing")
    result=dict(case=case, events=observed, physical=False, authority=False, device_actions=0,
                archive=sha(folder/"lab.cpio.gz"), init=sha(folder/"init"), serial=sha(folder/"serial.log"),
                original_init=sha(folder/"rebuilt"), transport=sha((READY[case] if case in READY else LINK if CASES.index(case)>=5 else STATION)/"transport"))
    (folder/"result.json").write_text(json.dumps(result,indent=2))

def main():
    require(__debug__ and sys.flags.isolated and os.geteuid()==0 and
            all(os.readlink("/proc/self/ns/"+k)!=os.environ["HOST_"+k] for k in ("net","mnt")), "private VM only")
    require(sha(build.PERF_KERNEL)=="3f23ce796895f70ab92cd9b8df52291c3125790ee45956c99be14cfbc819458c"
            and sha(G)=="10915f529f7379bf3674006d1a5e811f83e8dbe7c67ba453bc9e9c523e9fafeb","kernel/owner drift")
    vm.checked(vm.QEMU,"15d18809121fe6237c9170a5d820cc44196942d1df2df0dad0c5d8cd6154b35e")
    BASE.mkdir(mode=0o700,exist_ok=True)
    require(BASE.resolve()==BASE,"lab path")
    d=Path(tempfile.mkdtemp(dir=BASE,prefix="sweep-"))
    print(d.name,flush=True)
    modules(d)
    subprocess.run(["go","build","-trimpath","-buildvcs=false","-o",d/"client",CLIENT],check=True,
                   env=dict(os.environ,GOARCH="arm64",GOOS="linux",CGO_ENABLED="0",GOPROXY="off",GOTOOLCHAIN="local"))
    require(sys.argv[1:] in ([],["--readyfd"]), "unexpected suite")
    cases=tuple(READY) if sys.argv[1:] else CASES
    if sys.argv[1:]:
        require(sha(READY["control"]/"transport")==sha(READY["readyfd"]/"transport")==sha(STATION/"transport")
                and sha(READY["control"]/"init")==sha(STATION/"init")!=sha(READY["readyfd"]/"init"),
                "station input drift")
    else:
        original(PILOT/"board",d)
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(lambda name:trial(d,name),cases))
    files=[Path(__file__),LAB,CLIENT,K/".config",G,vm.QEMU,build.PERF_KERNEL,*(K/"source"/f for f in DRIVERS)]
    (d/"result.json").write_text(json.dumps(dict(inputs={f.name:sha(f) for f in files},
        cases={k:sha(d/k/"result.json") for k in cases},physical=False,device_actions=0),indent=2))

if __name__=="__main__":
    os.umask(0o077)
    main()
