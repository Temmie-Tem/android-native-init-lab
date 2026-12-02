"""Make a sealed network workload from the retained station and installed OpenSSH."""
import gzip
import hashlib
import ipaddress
from pathlib import Path
import re
import stat
import subprocess
import tempfile
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
sys.path.insert(0,str(HERE.parent/'s22plus_canary_h0'))
import ssh_ram

STATION = ROOT/'workspace/private/analysis/s22plus-wifi-20261129/followup/station-pool-reserve/build/extracted'
RAM_SHA = 'a27dbfb0c04d60ec33eb8e548aa8ad1d5a190da17b9e12195a22ed2875a80f98'
MODULES = ('rfkill','cfg80211','brcmutil','brcmfmac','brcmfmac-wcc','phy-qcom-qmp-pcie','g0q_wlan_gate')
STATION_MODULES = dict(
    rfkill='net/rfkill/rfkill.ko',
    cfg80211='net/wireless/cfg80211.ko',
    brcmutil='drivers/net/wireless/broadcom/brcm80211/brcmutil/brcmutil.ko',
    brcmfmac='station-port/brcmfmac.ko',
    **{'brcmfmac-wcc': 'station-port/wcc/brcmfmac-wcc.ko',
       'phy-qcom-qmp-pcie': 'drivers/phy/qualcomm/phy-qcom-qmp-pcie.ko'},
)


def donor():
    archive=(STATION/'ramdisk').read_bytes()
    if hashlib.sha256(archive).hexdigest()!=RAM_SHA:
        raise ValueError('gateway-proven station archive differs')
    # This exact old CPIO has a "." root directory. Read records in memory.
    data=gzip.decompress(archive)
    offset=0; entries={}
    while data[offset:offset+6]==b'070701':
        fields=[int(data[offset+6+i*8:offset+14+i*8],16) for i in range(13)]
        start=offset+110
        name=data[start:start+fields[11]-1].decode()
        start=(start+fields[11]+3)&~3
        value=data[start:start+fields[6]]
        offset=(start+fields[6]+3)&~3
        if name=='TRAILER!!!': break
        if name in entries: raise ValueError('duplicate station member')
        entries[name]=(fields[1],value)
    if name!='TRAILER!!!' or any(data[offset:]): raise ValueError('unexpected station trailer')
    return entries


def sshd_config(loglevel=None):
    """The installed inetd sshd configuration. The handset value is loglevel=None (LogLevel ERROR)."""
    config=ssh_ram.FIXED['etc/ssh/sshd_config'].replace(b'ListenAddress 0.0.0.0\n',b'').replace(
        b'/etc/ssh/ssh_host_ed25519_key',b'/run/net/host-key').replace(
        b'/etc/ssh/authorized_keys',b'/run/net/authorized_keys').replace(b'/usr/libexec/g0q-ssh-probe',b'/run/net/ssh_proof')
    if b'\nLogLevel ERROR\n' not in config: raise ValueError('sshd LogLevel anchor')
    if loglevel:
        config=config.replace(b'\nLogLevel ERROR\n',b'\nLogLevel '+loglevel.encode()+b'\n')
    return config


def build(directory, *, peer, model, base_v1=False, station_modules=None, model_wifi_failure=False,
          sshd_loglevel=None, smp=False):
    if base_v1 and not model and set(station_modules or {}) != set(MODULES):
        raise ValueError('base v1 requires all clean station modules')
    if model_wifi_failure and not (model and base_v1):
        raise ValueError('Wi-Fi refusal is a base-v1 VM fixture')
    if sshd_loglevel is not None and not (model and sshd_loglevel in ('VERBOSE','DEBUG1')):
        raise ValueError('sshd log level is a VM-only diagnostic')
    directory.mkdir(mode=0o700)
    peer=str(ipaddress.IPv4Address(peer))
    if not ipaddress.IPv4Address(peer).is_private or ipaddress.IPv4Address(peer).is_loopback:
        raise ValueError('private LAN peer required')
    src=donor()
    files={}; modes={}
    def add(name, data, mode=0o444):
        if name in files: raise ValueError('duplicate network input')
        files[name]=data; modes[name]=mode
    def keep(name, dest, mode):
        original,data=src[name]
        if not stat.S_ISREG(original): raise ValueError('expected a regular station member: '+name)
        add(dest,data,mode)
    for n in ('host','client'):
        subprocess.run(['ssh-keygen','-q','-t','ed25519','-N','','-C','installed-net','-f',directory/n],check=True)
    (directory/'known').write_bytes(b'g0q-installed '+b' '.join((directory/'host.pub').read_bytes().split()[:2])+b'\n')
    (directory/'lan-peer.h').write_text('#define G0Q_LAN_PEER "'+peer+'"\n')
    for n in ('serve','ssh_proof','check_lease'):
        out=directory/n
        flags = ['-DG0Q_BASE_V1'] if base_v1 and n == 'serve' else []
        if flags and model: flags.append('-DG0Q_BASE_V1_VM')
        subprocess.run(['aarch64-linux-gnu-gcc','-O2','-static','-s','-Wall','-Werror',*flags,'-I',directory,
                        HERE/(n+'.c'),'-o',out],check=True)
        if 'ARM aarch64' not in subprocess.check_output(['file',out],text=True): raise ValueError('not ARM64')
        add('network/'+n,out.read_bytes(),0o555)
    for n in ('lease','station'):
        add('network/'+n,(HERE/n).read_bytes(),0o555)
    keep('bin/busybox','network/busybox',0o555)
    if model_wifi_failure:
        # The real observer sees ENOENT from the ordered module load.
        add('network/virtio-model',b'QEMU TAP, Wi-Fi module unavailable\n')
    elif model:
        add('network/virtio-model',b'QEMU TAP only\n')
        board='usr/lib/firmware/brcm/brcmfmac4389c1-pcie.samsung,g0q.txt'
        keep(board,'network/fw/'+board.split('firmware/')[1],0o400)
        kd=directory/'firmware-model';kd.mkdir()
        (kd/'Kbuild').write_text('obj-m += vm_firmware.o\n')
        (kd/'vm_firmware.c').write_bytes((HERE/'vm_firmware.c').read_bytes())
        (kd/'firmware-digest.h').write_text('static const u8 expected[]={'+
            ','.join(map(str,hashlib.sha256(src[board][1]).digest()))+'};\n')
        if base_v1:
            kernel = (ROOT/'workspace/private/analysis/s22plus-base1-tree').resolve()
            source, build = kernel/'src', kernel/'out'
            if smp:
                from smp_kernel import BUILD
                build = BUILD
        else:
            donor_root=ROOT/'workspace/private/analysis/s22plus-wifi-20261129'
            source, build = donor_root/'donor-source', donor_root/'donor-build'
        subprocess.run(['make','-s','-C',source,'O='+str(build),
                        'ARCH=arm64','CROSS_COMPILE=aarch64-linux-gnu-','M='+str(kd.resolve()),'modules'],check=True)
        add('wifi/vm_firmware.ko',(kd/'vm_firmware.ko').read_bytes(),0o400)
    else:
        keep('run/wpa_supplicant/g0q.conf','network/station.conf',0o400)
        keep('etc/g0q-station-ssid','network/ssid',0o400)
        # Fetch only the transitively needed libraries by the names the ELF
        # loader uses. Leave the rest of the RAM-only donor out of this boot.
        libs='usr/lib/aarch64-linux-gnu/'
        with tempfile.TemporaryDirectory(dir=directory) as tmp:
            def needed(data):
                exe=Path(tmp)/'elf';exe.write_bytes(data)
                return re.findall(r'\(NEEDED\).*?\[(.*?)\]',subprocess.check_output(['readelf','-d',exe],text=True))
            pending=set()
            for name in ('iw','wpa_cli','wpa_supplicant'):
                keep('usr/sbin/'+name,'network/'+name,0o555)
                pending.update(needed(files['network/'+name]))
            while pending:
                name=pending.pop()
                dest='network/lib/'+name
                if dest in files:continue
                path=libs+name
                while stat.S_ISLNK(src[path][0]):
                    target=src[path][1].decode()
                    if '/' in target: raise ValueError('unexpected library target')
                    path=libs+target
                keep(path,dest,0o444)
                pending.update(needed(files[dest]))
        for name in MODULES:
            paths=[n for n in src if n.endswith('/'+name+'.ko')]
            if len(paths)!=1:raise ValueError('ambiguous WLAN module')
            if base_v1:
                data = station_modules[name].read_bytes()
                if not stat.S_ISREG(src[paths[0]][0]) or data != src[paths[0]][1]:
                    raise ValueError('clean station module differs: '+name)
                add('wifi/'+name+'.ko',data,0o400)
            else:
                keep(paths[0],'wifi/'+name+'.ko',0o400)
        for name in ('brcmfmac4389c1-pcie.bin','brcmfmac4389c1-pcie.clm_blob','brcmfmac4389c1-pcie.samsung,g0q.txt'):
            path='usr/lib/firmware/brcm/'+name
            keep(path,'network/fw/'+path.split('firmware/')[1],0o400)
        for name in ('regulatory.db','regulatory.db.p7s'):
            path='usr/lib/firmware/'+name
            keep(path,'network/fw/'+path.split('firmware/')[1],0o400)
    for name in ('etc/passwd','etc/group','etc/shadow','etc/nsswitch.conf'):
        add('network/accounts/'+name[4:],ssh_ram.FIXED[name].replace(b'/home/probe:',b'/:') if name=='etc/passwd' else ssh_ram.FIXED[name],0o400 if name.endswith('/shadow') else 0o444)
    add('network/accounts/inittab',b'id:2:initdefault:\nr2:2:once:@/run/g0q-proof\n')
    add('network/sshd_config',sshd_config(sshd_loglevel))
    add('network/authorized_keys',b'restrict '+b' '.join((directory/'client.pub').read_bytes().split()[:2])+b'\n')
    add('network/host-key',(directory/'host').read_bytes(),0o400)
    return files,modes


def extend(spec, files, extras, modes):
    members,inittab,dirs,links,old_modes=spec
    if files.keys() & extras.keys():raise ValueError('network payload overlaps base')
    parents={str(p) for n in extras for p in Path(n).parents if str(p)!='.'}
    files.update(extras)
    return (members|dict.fromkeys(extras),inittab,(*dirs,*sorted(parents-set(dirs))),links,old_modes|modes)
