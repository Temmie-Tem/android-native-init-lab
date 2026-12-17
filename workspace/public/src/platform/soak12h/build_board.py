"""Build a RAM-only SK02 successor from retained FYG8 objects. Host only."""
from pathlib import Path
import gzip
import os
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[1]
ROOT = SRC.parents[2]
OUT = ROOT/"workspace/private/outputs"
HOME = OUT/"s22plus-v2-soak12h-board-20261217"
IN = HOME/"inputs"
CTRL = HERE.parent/"controllers/fyg8_attended"
sys.path[:0] = [str(CTRL/"early"), str(HERE)]
from build_station import only, part, build, MEMBERS, sha, require
from s22plus_native_records_v3 import pin, publish, read

PINS = {
    "station/init.c": "eb0d49ca92e54b9eb2d7556c5259ee863189cdb6b996829ff978bd36fdd87c1d",
    "vm/init.c": "eb8f1013ce1a68f8fb5b8f9355e6980d93db4744a5f2e4947717251dddff79e0",
    "station/init.cpio.gz": "eb909f432dbc98d57c03f80505c23b5697eb9312e88c20203c36f05f5c60d873",
    "vm/init.cpio.gz": "babfd82ecb6114c2797a604c68d4fe5713a0fb84b515bec99426cd642ba79b66",
    "long/owner.c": "736fd778985677684cfbbaab5c601a57e6eb7da1226d1f683eb79759f48444d7",
    "long/io.c": "35e4b4f7d987a521e2878caee8196833a54bf1b221bd3b3bbc1bb495b40fce31",
    "long/pc_power_calibration.h": "4596230590d7827d39938643f89e4a9f13212870af9874a2e357dc1ce20f35e8",
    "modules.cpio.gz": "9c1c8c82836d4de4e8b46cfbe8bf8810a067f3253dded82c0bbe2daee8db81b4",
    "listener.json": "7f795d93b888354bea009442362729d4ccad89d60a70bc82b39e928b43e7d60c",
    "odin_bwrap.py": "41203dd181ff6539a9186fb315dcbf1a9f62421eb4bfe3f8af9bd0e11648571e",
}
MODULES = ("reg.ko","driver.ko","pc-power","pc-power/pc_service_power.ko",
           "pc-power/qcom-vadc-common.ko","pc-power/qcom-spmi-adc5.ko")


def archive(rows):
    # Same deterministic newc fields as LAN baseline, without the old
    # cpio_model import-time dependency on an unrelated build-board.log.
    parts = []
    for i,(name,(data,mode,uid,major,minor)) in enumerate(
            [*rows.items(), ("TRAILER!!!",(b"",0,0,0,0))], 1):
        n = name.encode()+b"\0"
        fields = (i,mode,uid,uid,1,0,len(data),0,0,major,minor,len(n),0)
        hdr = b"070701"+b"".join(b"%08x" % v for v in fields)+n
        parts.extend((hdr, bytes(-len(hdr)%4), data, bytes(-len(data)%4)))
    return gzip.compress(b"".join(parts),mtime=0)


def unpack(blob):
    raw = gzip.decompress(blob)
    rows = {}
    offset = 0
    while raw[offset:offset+6] == b"070701":
        h = [int(raw[offset+6+j*8:offset+14+j*8],16) for j in range(13)]
        a = offset+110
        name = raw[a:a+h[11]-1].decode()
        if name == "TRAILER!!!":
            require(archive(rows)==blob,"noncanonical archive")
            return rows
        require(name not in rows and name and not name.startswith("/") and ".." not in name.split("/"),
                "unexpected member")
        a = (a+h[11]+3)&~3
        rows[name] = (raw[a:a+h[6]], h[1], h[2], h[9], h[10])
        offset = (a+h[6]+3)&~3
    raise ValueError("no trailer")


def endpoint():
    source = (HERE/"guest.c").read_text()
    code = part(source,"static int server(","static void sign_bytes") + part(
        source,"struct header {","/* VM-only sensor")
    code = only(code,"CRYPTO_memcmp","unequal")
    code = only(code,"sizeof ring","sizeof life->ring")
    # B is a USB ring read carrying the host's per-slot SSH banner
    # witness. Keep B in the authenticated token and response MAC.
    code = only(code,"    if (path == 0 ?", """    int banner=op=='B';
    if (banner) op='U';
    if (path == 0 ?""")
    code = only(code,"    sign_bytes(token, TOKEN, mac);",r"""
    uint64_t received=now_ms();
    int diagnostic=op=='U' && token[TOKEN]=='!';
    if ((banner && diagnostic) || (!diagnostic && token[TOKEN]!='/')) return 0;
    if (ready) {
        if (!contact_window(received)) return 0;
        uint32_t due=htonl((received-life->epoch)/60000*60 | (diagnostic?0x80000000u:0));
        unsigned char signed_slot[TOKEN+sizeof due];
        memcpy(signed_slot,token,TOKEN);
        memcpy(signed_slot+TOKEN,&due,sizeof due);
        sign_bytes(signed_slot,sizeof signed_slot,mac);
    } else sign_bytes(token,TOKEN,mac);""")
    code = only(code,"    pthread_mutex_lock(&lock);",r"""
    if (!ready && op!='A') return 0;
    /* An authenticated fallback signals path loss. Still send the
     * evidence, but prevent any further feed or normal disarm. */
    if (diagnostic || op=='W') life->failed=1;
    if (op=='A') {
        if (cursor || life->permitted || !received || now_ms()>=103000) return 0;
        life->lan=life->usb=received;
        life->permitted=1;
        while (!life->epoch && now_ms()<105000) usleep(10000);
        if (!life->epoch) return 0;
    }
    unsigned head=ready?life->head:0;
    struct sample *ring=life->ring;""")
    code = only(code,"(clock_ms()-start)*scale","(uint32_t)(received-life->epoch)")
    code = only(code,'        if (is("stale") && head > 5) h.seq = cursor;', '')
    code = only(code,"    pthread_mutex_unlock(&lock);","    if (ready && life->head!=head) return 0;")
    return only(code,"return op == 'A';",
                "return life->failed ? 0 : record_contact(banner?'B':op,cursor,head,received);")


def render(folder, virtual):
    donor = IN/("vm" if virtual else "station")
    for name in ("board.inc","peer_constants.h","phase_peer.h","transport"):
        shutil.copyfile(donor/name,folder/name)
    require(sha(folder/"board.inc")=="370f7fb827756be111c125857b60a35b982d7ca5df86eb3ab7063562108ab515", "USB identity")
    for name in ("phase_peer.h","peer_constants.h"):
        if not virtual:
            require(sha(folder/name)==sha(IN/"long"/name), "station board donor drift "+name)
    shutil.copyfile(IN/"long/pc_power_calibration.h", folder/"pc_power_calibration.h")
    io = (IN/"long/io.c").read_text()
    (folder/"guardian_prefix.inc").write_text(part(io,"#define RETURN_SOCKET",'#include "guard.h"')+
        part(io,"int soak_channel=","static void return_owner"))
    (folder/"download.inc").write_text(part(io,"    if (now_ms()>=limit+5000","    _exit(74);")+"    _exit(74);\n")
    end = part(io,"static int return_armed;","static int open_bound,")
    (folder/"guardian_end.inc").write_text(only(end, "    return_armed=e?-1:1;",
        "    if (!e && !watch_guardian(child)) e=EIO;\n    return_armed=e?-1:1;"))
    src = (IN/"long/owner.c").read_text()
    watch = part(src,"enum stage {","/* Keep the only watchdog")+part(
        src,"static int observe(int ctl","extern int soak_channel;")+part(
        src,"static int long_ready;","static int continued(")+part(
        src,"static int meter_load(void)","/* VM exercises timing")
    (folder/"watchdog.inc").write_text(watch.replace("observe(","wdt_observe(").replace(
        "now<SERVICE_END","now<43360000ULL").replace("#else\n",""))
    (folder/"endpoint.inc").write_text(endpoint())
    labels = (HERE.parent/"targets/s22plus_fyg8/meter.c").read_text()
    (folder/"zone_names.inc").write_text(part(labels,"static const char *const labels","static uint64_t now"))
    src = (donor/"init.c").read_text()
    if virtual:
        src = only(src, '    while(now_ms()<120000) {',
                   '    dprintf(2,"SOAK VM listening\\n");\n    while(now_ms()<120000) {')
    src = only(src,"static int observe(void)",'#include "board_guard.inc"\n#include "board_live.inc"\nstatic int observe(void)')
    src = only(src,"    return 0;\n}\n#ifndef STATION_VM\nextern int m4_start_return_owner",
               "    close(7);\n    return sk02();\n}\n#ifndef STATION_VM\nextern int m4_start_return_owner")
    src = only(src,"#ifndef STATION_VM\n    if(m4_start_return_owner())park(4);\n#endif",r"""
    life=mmap(NULL,sizeof *life,PROT_READ|PROT_WRITE,MAP_ANONYMOUS|MAP_SHARED,-1,0);
    if (life==MAP_FAILED || m4_start_return_owner()) park(4);""")
    # Nominate before the observer can use the shared sender, even with
    # instantaneous synthetic USB authentication.
    src = only(src,"            close(ready[0]);\n            _exit(observe());",r"""            close(ready[0]);
            if(nextbyte(ready[1],'R'))_exit(56);
            int result=observe(); dprintf(2,"SOAK observer %d\n",result); _exit(result);""")
    src = only(src,"        close(ready[1]);",r"""        if(child_pid>0) {
            struct ram_ready ticket={'R',child_pid};
            if(send(soak_channel,&ticket,sizeof ticket,MSG_NOSIGNAL)!=(ssize_t)sizeof ticket ||
               send(ready[0],"R",1,MSG_NOSIGNAL)!=1) child_pid=-1;
        }
        close(soak_channel);
        close(ready[1]);""")
    src = only(src,"    uint64_t until=150000;","    uint64_t until=43360000;")
    src = only(src,"    while(child_pid>0 && now_ms()<until){",
               "    while(child_pid>0 && now_ms()<until && (life->epoch || now_ms()<150000)){")
    src = only(src,part(src,'#ifdef STATION_VM\n    dprintf(2,"STATION_VM_RETURN',"    park(5);"),
               """    dprintf(2,"SOAK PID1 status=%d\\n",status);\n    (void)m4_request_end("/control",'D');\n""")
    (folder/"init.c").write_text(src)

def station_script(ram, virtual):
    # Stay resident after the initial ACK. Only bound uses the STA1 fd.
    original = ram["network/station"][0].decode()
    old = part(original,'if ! "$b" udhcpc','IFS= read -r gateway')
    text = only(original,old,r"""
"$b" udhcpc -f -n -t 4 -T 3 -i wlan0 -s /run/net/lease >/run/dhcp.log 2>&1 &
dhcp=$!
i=0
until [ -s /run/net-gateway ]; do
    kill -0 "$dhcp" || exit 1
    i=$((i+1)); [ "$i" -le 160 ] || exit 1
    /network/busybox usleep 100000
done
""")
    if not virtual:
        text += r"""
(
    while true; do
        read -r up rest </proc/uptime
        echo "${up%.*}" >/run/iw.next
        /run/net/iw dev wlan0 link >>/run/iw.next || exit 1
        "$b" mv /run/iw.next /run/iw.current || exit 1
        "$b" sleep 15
    done
) </dev/null >/dev/null 2>&1 7>&- &
"""
    ram["network/station"] = (text.encode(), *ram["network/station"][1:])
    hook = (HERE/"soak_lease.sh").read_text()
    if virtual:
        # SLIRP restrict=on deliberately omits DHCP option 3. In virt only,
        # supply the built-in host as the fixture gateway after the ACK.
        hook = only(hook,'case "${ip-}:', 'router="$serverid"\ncase "${ip-}:')
        text = only(text, '    kill -0 "$dhcp" || exit 1', '    [ ! -f /run/lease.stop ] || exit 1\n    kill -0 "$dhcp" || exit 1')
        ram["network/station"] = (text.encode(), *ram["network/station"][1:])
    ram["network/lease"] = (hook.encode(), *ram["network/lease"][1:])


def ssh(ram, folder):
    for name in "etc usr usr/sbin usr/lib usr/lib/openssh lib lib/aarch64-linux-gnu".split():
        ram.setdefault(name,(b"",0o40755,0,0,0))
    def file(name, data, mode=0o555):
        require(name not in ram, "duplicate member "+name)
        ram[name] = (data,0o100000|mode,0,0,0)
    file("etc/passwd",b"root:x:0:0::/:/bin/false\nsshd:x:100:100::/run/sshd:/bin/false\n",0o444)
    file("etc/group",b"root:x:0:\nsshd:x:100:\n",0o444)
    file("hostkey",(folder/"keys/host").read_bytes(),0o400)
    file("ssh.conf", b"Port 2222\nHostKey /hostkey\nPidFile /run/sshd.pid\nUsePAM no\n"
         b"PasswordAuthentication no\nKbdInteractiveAuthentication no\nPubkeyAuthentication no\n"
         b"PermitRootLogin no\nAllowUsers nobody\nLogLevel ERROR\n",0o400)
    for path in ("sbin/sshd","lib/openssh/sshd-session","lib/openssh/sshd-auth"):
        file("usr/"+path,(IN/"ssh"/path).read_bytes())
    lib=IN/"ssh/lib/aarch64-linux-gnu"
    if "lib/ld-linux-aarch64.so.1" not in ram:
        file("lib/ld-linux-aarch64.so.1",(lib/"ld-linux-aarch64.so.1").read_bytes())
    for name in ("libselinux.so.1 libcrypto.so.3 libc.so.6 libpcre2-8.so.0 libz.so.1 "
                 "libzstd.so.1 libpam.so.0 libaudit.so.1 libcap-ng.so.0 libcrypt.so.1 "
                 "libgssapi_krb5.so.2 libkrb5.so.3 libk5crypto.so.3 libcom_err.so.2 "
                 "libkrb5support.so.0 libkeyutils.so.1 libresolv.so.2 libwrap.so.0 "
                 "libwtmpdb.so.0 libsqlite3.so.0 libm.so.6").split():
        key = "network/lib/"+name
        raw = (lib/name).read_bytes()
        if key in ram:
            require(ram[key][0]==raw, "SSH dependency conflict")
            ram["lib/aarch64-linux-gnu/"+name] = (("/"+key).encode(),0o120777,0,0,0)
        else:
            file("lib/aarch64-linux-gnu/"+name,raw)


def assemble(folder, virtual):
    ram=unpack((IN/("vm" if virtual else "station")/"init.cpio.gz").read_bytes())
    if virtual:
        ram["diag"]=(b"diag=ok\n",0o100400,0,0,0)
    else:
        modules=unpack((IN/"modules.cpio.gz").read_bytes())
        for name in MODULES:
            require(name not in ram, "duplicate module")
            ram[name]=modules[name]
        require(ram["pc-power/pc_service_power.ko"][0]==(IN/"long/meter/pc_service_power.ko").read_bytes(),
                "different duration meter")
    station_script(ram,virtual)
    ssh(ram,folder)
    for k,v in MEMBERS.items():
        raw=(folder/"keys"/v).read_bytes()
        require(ram[k][0]!=raw, "retired credential")
        ram[k]=(raw,*ram[k][1:])
    require(ram["transport"][0]==(folder/"transport").read_bytes(), "STA1 relay")
    ram["init"]=((folder/"init").read_bytes(),*ram["init"][1:])
    return ram


def construct(folder, virtual, seconds):
    require(folder.parent == HOME and folder.resolve()==folder and
            ((virtual and seconds in (60,300,1800,43200)) or (not virtual and seconds==43200)),
            "private board or virtual profile only")
    for name,digest in PINS.items():
        require(sha(IN/name)==digest, "retained input "+name)
    require(sha(build.PERF_KERNEL)==build.PERF_SHA,"kernel")
    folder.mkdir(mode=0o700)
    render(folder,virtual)
    build.credentials(folder/"keys")
    subprocess.run(["ssh-keygen","-q","-t","ed25519","-N","","-f",folder/"keys/host"],check=True)
    flags=["-DSTATION_VM","-DBACKUP_VM","-DCANARY_H0_VM"] if virtual else []
    cmd=["aarch64-linux-gnu-gcc","-std=gnu11","-O2","-static","-s","-ffunction-sections",
         "-fdata-sections","-Wl,--gc-sections","-Wall","-Werror","-Wno-unused-function",
         "-Wno-misleading-indentation","-I",SRC/"native-init","-I",HERE,"-I",folder,
         "-I",SRC/"mainline/s22plus_soak_h0",f"-DSOAK_DURATION={seconds}",*flags,
         folder/"init.c",HERE/"meter.c"]
    for name in ("init","init-check"):
        subprocess.run([*cmd,"-o",folder/name],check=True,timeout=40,
                       env=dict(PATH="/usr/bin:/bin",TMPDIR=str(folder)))
        require(b"ARM aarch64" in subprocess.check_output(["file",folder/name]),"ABI")
    require(sha(folder/"init-check")==sha(folder/"init"),"nonreproducible init")
    ram=assemble(folder,virtual)
    raw=archive(ram)
    require(unpack(raw)==ram,"archive mismatch")
    (folder/"init.cpio.gz").write_bytes(raw)
    sources=[HERE/n for n in ("build_board.py","guest.c","meter.c","meter.h","ram_guard.h",
             "board_guard.inc","board_live.inc","radio_wire.inc","soak_lease.sh")]
    sources.extend([SRC/"mainline/s22plus_soak_h0/guard.h",HERE.parent/"targets/s22plus_fyg8/meter.c"])
    result=dict(vm=virtual, duration=seconds, kernel=build.PERF_SHA, authority=False,device_actions=0,
                archive=sha(folder/"init.cpio.gz"), init=sha(folder/"init"),transport=sha(folder/"transport"),
                sources=[pin(p) for p in sources], files={k:build.sha(v[0]) for k,v in ram.items()})
    publish(folder/"build-sk02.json",result)
    print(folder.name,len(raw),len(ram),result["init"],flush=True)


if __name__=="__main__":
    os.umask(0o077)
    require(len(sys.argv)==4 and sys.argv[1] in ("board","vm"),"board|vm NAME SECONDS")
    construct(HOME/sys.argv[2],sys.argv[1]=="vm",int(sys.argv[3]))
