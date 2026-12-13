"""Offline SMP session board. Produces an initramfs, no AP, grant, registration or device IO."""
from pathlib import Path
import datetime
import hashlib
import json
import os
import re
import secrets
import shutil
import stat
import subprocess
import sys

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[2]
OUT = SRC.parents[1] / 'private/outputs'
HAND = HERE.parent / 'handset'
R4 = OUT / 's22plus-oled-off-h0-20261207/r4'
WDT = OUT / 's22plus-wdt-h0-20261208/w12-usb-first'
LIFE = OUT / 's22plus-wdt-lifecycle-h0-20261213'
ROOT = SRC / 'mainline/s22plus_root_handoff_h0'
KERNEL = WDT / 'kernel/arch/arm64/boot/Image'
DTB = OUT / 's22plus-smp-v1-20261203/candidate/loader/source/blob/dtb'
DISK = OUT / 's22plus-pair-service-h0-20261206/board-vm-t__bvnf6/working.ext4'
VIRT = OUT / 's22plus-mainline-debian-root-5a-h0-20261201-1/virtio/virtio_blk.ko'
BASE = R4 / 'board-pfh69qcs'
if not __debug__:
    raise RuntimeError('checks required')


def sha(b):
    return hashlib.sha256(b).hexdigest()


def checked(p, digest):
    b = p.read_bytes()
    if sha(b) != digest:
        raise ValueError(p)
    return b


def replace(s, a, b):
    if s.count(a) != 1:
        raise ValueError(a)
    return s.replace(a, b)


def section(s, a, b):
    i = s.index(a)
    return s[i:s.index(b, i)]


def credentials(dest):
    dest.mkdir(mode=0o700)
    for label in ('client', 'server'):
        key = ec.generate_private_key(ec.SECP256R1())
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'Session H0 '+label)])
        now = datetime.datetime.now(datetime.timezone.utc)
        cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
                .serial_number(x509.random_serial_number()).not_valid_before(now-datetime.timedelta(days=1))
                .not_valid_after(now+datetime.timedelta(days=30)).sign(key, hashes.SHA256()))
        (dest/(label+'.crt')).write_bytes(cert.public_bytes(serialization.Encoding.PEM))
        (dest/(label+'.key')).write_bytes(key.private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    for name in ('binding', 'wifi.key'):
        (dest/name).write_bytes(secrets.token_bytes(32))


PANEL_MODULE = 'g0q_dsi0_panel_off.ko'
PANEL_SHA = 'b1bcb1e661f50f6fa0842539442992a26eda282de558a800e9abb3cf669181a6'


def owner(x, vm, panel_window=None):
    w = checked(HAND/'w12_init.c', '1cd588566aa51f0359df3d937ea997ce54e16aee8d4d57da0358adca8ed351df').decode()
    helpers = section(w, 'static int parameter(', 'static int exercise(')
    # Same registration, device identity and fresh active/disabled checks as W12.
    s = w[:w.index('static void timer_owner(')] + '#include <sys/sysinfo.h>\n'
    s += section(w, 'static int accept_peer(', '#ifndef BACKUP_VM\n#include "station.inc"')
    s += section(w, 'static int acquire_route(', 'struct observation {')
    s += replace((HERE/'session.inc').read_text(), '/* W12_HELPERS */', helpers)
    s += replace(section(w, 'static int w12_session(', 'int main(void)'), '    board_station();', '')
    s += (HERE/'child.inc').read_text()
    if vm:
        s = '#define BACKUP_VM\n'+replace(s, 'if(ncm_fixture())return 11;', 'if(network("usb0"))return 11;')
    if panel_window:
        s = replace(s, 'static int exercise(int ctl)', (HERE/'panel.inc').read_text()+'\nstatic int exercise(int ctl)')
        s = replace(s, '        previous=t;', """        previous=t;
        if(!step && (now_ms()>=FIRST_LIMIT || !in_window(t,now_ms()) || panel_once(ctl) ||
                     !in_window(t,now_ms())))break;""")
    (x/'owner.c').write_text(s)
    for name in ('board.inc', 'phase_peer.h'):
        shutil.copyfile(HAND/name, x/name)
    (x/'peer_constants.h').write_text('#define APT_CONTROL_PORT 48479\n#define APT_NET_IF "wlan0"\n'
                                        '#define APT_HOST_IP "'+('192.168.73.1' if vm else '192.168.0.8')+
                                        '"\nstatic unsigned char apt_key[32];\n')
    go = checked(HAND/'w12_transport.go', '5096370611e3d2983b54bd6766a0ade1474202ac4445901ef118b590f348efd3').decode()
    go = (go[:go.index('// Relay bounded')] + section(go, 'func run()', '    for i:=byte(0);i<14;') +
          (HERE/'relay.inc').read_text() + go[go.index('func main()'):])
    if panel_window:
        ack = '        if err=send(ctl,request[:]);err!=nil{return err}'
        go = replace(go, ack, ack+'\n'+(HERE/'panel_relay.inc').read_text())
    (x/'transport.go').write_text(go)
    subprocess.run(['gofmt', '-w', x/'transport.go'], check=True)
    subprocess.run(['go', 'build', '-buildvcs=false', '-trimpath', '-ldflags=-s -w -buildid=',
                    '-o', x/'transport', x/'transport.go'], check=True,
                   env=dict(os.environ, GOOS='linux', GOARCH='arm64', CGO_ENABLED='0', GOPROXY='off'))


def service(x, vm, panel_window=None):
    y = x/'debian'
    y.mkdir()
    hdr = checked(BASE/'peer_constants.h', 'c9d867dd5e9d2942a6be53843380581069454e26be7c45c14904e0a7bfc07df8').decode()
    # Retire the donor's old control channel. SESSION has fresh credentials.
    hdr = re.sub(r'apt_key\[\] = \{[^}]+\}', 'apt_key[32] = {0}', hdr)
    assert 'apt_key[32] = {0}' in hdr
    if vm:
        with DISK.open('rb') as f:
            page = f.read(4096)
        hdr = hdr.replace('192.168.0.8','192.168.73.1')
        hdr = re.sub(r'service_block\[\] = \{[^}]+\}',
                     'service_block[] = {'+','.join(map(str,hashlib.sha256(page).digest()))+'}', hdr)
    (y/'peer_constants.h').write_text(hdr)
    (y/'phase_peer.h').write_bytes(checked(BASE/'phase_peer.h','eb4575a9418ed998b19137830c9e78a4e8355b05dd6a4c9db163af563ef285fd'))
    s = checked(R4/'core-local.inc','a6fc0333467335f686aff2e462bcd0d6bee9420cb723014b3c04d42af9c0355e').decode().split('#include <sched.h>\n#include <linux/fs.h>')[0]
    s = s[:s.index('static int worker_process;')] + '''
static _Noreturn void fail(const char *why){
    dprintf(2,"BASE_STOP %s %d\\n",why,errno);
    if(getpid()!=1)_exit(125);
    for(;;){while(waitpid(-1,NULL,WNOHANG)>0){} sleep(1);}
}
'''+s[s.index('static void must('):]
    m = checked(R4/'main-power.inc','dec392bfd2f21dbb92bc213d5e388e933c3df9d38dfc7bef7bb4798e3570cce0').decode()
    s += checked(R4/'board-station.c.inc','9ff4cda7a6ddaae32cc845233a9523f7b3bdb5f9ee3dbfaadae125b400ae136e').decode()
    s += section(m, 'struct read_boot {', 'static void observe_service(')
    s += (HERE/'service.inc').read_text()
    s += section(m, 'static void observe_service(', '    hello(&s.peer);')
    s += '    store_file("/run/observed-state",&s,sizeof(s),0400);\n    unsigned char complete=service_window(pid);\n    store_file("/run/service-window",&complete,1,0400);\n'
    s += section(m, '    child("/etc/init.d/ssh"', '    (void)released(')
    s = replace(s,'    must(chdir("/run"),"RAM release");',
                '    unsigned char complete=0; read_exact_file("/run/service-window",&complete,1);\n    must(chdir("/run"),"RAM release");')
    s += '    sealed_release(complete==1);\n}\n'
    s += m[m.index('static void fixture_state('):]
    s = replace(s, '    stage_panel_off();','')
    s = replace(s, '    s.power_setup=power_load();','')
    s = replace(s, ' /run/trial/power /run/trial/display-off','')
    s = replace(s, '    board_station();','    board_station();\n    await_watchdog();')
    # Keep the 60-second admission floor, with a live guard check on
    # each side. The retained storage path enforces its own floor too.
    s = replace(s,'    int disk=-1;','''
    while(uptime_ms()<60000){
        require_owner();
        usleep(500000);
    }
    require_owner();
    int disk=-1;''')
    s = replace(s, '    mount_media(disk,0);','    require_owner();\n    mount_media(disk,0);')
    s = replace(s, '    start_service_boot(&s);','    require_owner();\n    start_service_boot(&s);')
    if vm:
        adapter = checked(R4/'board-vm-adapter.inc','1e24c12b60b4629ab9541a57e07e05f8aa9c6f303766fa45f88fe9d82a1b37cc').decode()
        s = replace(s, 'static void board_start(void)',adapter+'\nstatic void board_start(void)')
        s = replace(s, '    board_station();','    model_early_net();')
        s = replace(s,'open("/dev/console",O_RDWR','open("/dev/ttyAMA0",O_RDWR')
        s = replace(s,'{"console",5,1,0600}','{"console",204,64,0600}')
        s = replace(s,'if(strcmp(argv[0],"apt-return-actor"))execl',
                    'int con=open("/dev/console",O_RDWR);if(con>=0){dup2(con,2);if(con>2)close(con);}'
                    'if(strcmp(argv[0],"apt-return-actor"))execl')
    if panel_window:
        s = replace(s, 'for(unsigned i=0;i<30;i++)', f'for(unsigned i=0;i<{panel_window};i++)')
        s = replace(s, 'end-start<30000', f'end-start<{panel_window * 1000}')
    (y/'service.c').write_text(s)
    objs = []
    if not vm:
        checked(R4/'io/io.o','ae6da9fdc77509a45ac7cc872930c23a67e536ee25e7d139509a5c8c4c7e9b14')
        objs.append(R4/'io/io.o')
    subprocess.run(['aarch64-linux-gnu-gcc','-std=gnu11','-O2','-static','-s','-ffunction-sections',
                    '-fdata-sections','-Wl,--gc-sections','-Wall','-Werror','-Wno-unused-function',
                    '-Wno-misleading-indentation','-I',ROOT/'resident','-I',SRC/'native-init',
                    y/'service.c',x/'owner.c',*objs,'-o',x/'init'],check=True)


def build(x, vm, panel_window=None):
    if panel_window not in (None,30,45):
        raise ValueError('unknown panel service interval')
    os.umask(0o077)
    x.mkdir(parents=True)
    cred = x/'keys'
    credentials(cred)
    owner(x, vm, panel_window)
    service(x, vm, panel_window)
    for item in ('init','transport'):
        assert 'ARM aarch64' in subprocess.check_output(['file',x/item],text=True)
    checked(R4/'cpio_model.py','f8a902f9d0883a29dd56bf156bb8a3e1e20c16e6ee4e4c30bd2e85e3fc0cbb1a')
    sys.path.insert(0,str(R4))
    import cpio_model as cp
    rows = cp.unpack(checked(BASE/'apt-board.cpio.gz','1a9bb428143393e877b64f6f08a512833b742df579ebca218f94b30f0ed68af9'))
    rows = {k:v for k,v in rows.items() if not k.startswith('pc-power') and
            (not vm or (not k.startswith('network/') and k!='g0q_ml030.ko') or k=='network/busybox')}
    for n in ('identity','config'):
        rows[n]=(b'',stat.S_IFDIR|0o755,0,0,0)

    def add(n, data, mode=0o400, uid=0):
        rows[n]=(data,stat.S_IFREG|mode,uid,0,0)

    add('init',(x/'init').read_bytes(),0o500)
    add('transport',(x/'transport').read_bytes(),0o555)
    add('wifi.key',(cred/'wifi.key').read_bytes())
    for n in ['server.crt','server.key','client.crt','binding']:
        add('identity/'+n,(cred/n).read_bytes(),0o400,65534)
    if vm:
        add('disk.ko',checked(VIRT,'d6f030d0f5dcf19a094a3fd39dbe29996267b985c2e2f296fed5a803a1101838'))
        add('station-fixture',(HERE/'station.sh').read_bytes(),0o555)
        add('reg.ko',checked(LIFE/'vm/fixture/g0q_wdt_lifecycle.ko','93780e3b79058babbddef3f9d1d84f5030c0e5b9b57be220862bf18423f70e71'))
        add('driver.ko',checked(WDT/'modules/gunyah_wdt.ko','b98011c53c3628c2486c7b78c8479fb49f04ce2a053b360d600a5fb48db34fb9'))
    else:
        add('reg.ko',checked(LIFE/'mod/g0q_wdt_lifecycle.ko','a70a96a4a3bbca77b18c0fb3b46f14252bc80e05ceeba3b3e962139d87025295'))
        add('driver.ko',checked(WDT/'hw-module/gunyah_wdt.ko','3dde355986e45b799119c46e099d41d5bda0547d82edc91db0ed83921c87c24a'))
        assert sha(rows['g0q_ml030.ko'][0])=='43cd65448c6f203bb9c8543d8c4d27c4ca7f5ad9b5740be404ddde89285bed4c'
    assert 'stall.ko' not in rows and 'identity/client.key' not in rows
    if panel_window:
        if vm:
            cases = json.loads(checked(R4/'kernel-result.json',
                '27531551aa38307511f5f474ba88773f1389826eb2dfe145ce7dfc63a7305ee5'))
            add('model-panel-result',cases['raw_lines']['live-drain'].encode())
        else:
            add(PANEL_MODULE,checked(R4/'module'/PANEL_MODULE,PANEL_SHA))
    image = cp.archive(rows)
    (x/'init.cpio.gz').write_bytes(image)
    checked(KERNEL,'6f6cc159aed5765ab1c267a9e084568d3382539ecd180467bc1c83ecfcabfacc')
    checked(DTB,'2c9f4152421d4dd3be316aa7224b8daa85d1bfdb5ac5ea1b3059171b618e7e19')
    manifest = dict(target='SM-S906N/g0q/FYG8', vm=vm, device_actions=0, sealed=False,
                    kernel=sha(KERNEL.read_bytes()),board_dtb=sha(DTB.read_bytes()),initramfs=sha(image),
                    components={n:sha(rows[n][0]) for n in ('init','transport','reg.ko','driver.ko','g0q_ml030.ko') if n in rows})
    if panel_window:
        manifest['panel_window']=panel_window
        if not vm:
            manifest['components'][PANEL_MODULE]=PANEL_SHA
    (x/'build.json').write_text(json.dumps(manifest,indent=2)+'\n')


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('directory',type=Path)
    parser.add_argument('--panel-window',type=int,choices=(30,45))
    args=parser.parse_args()
    for variant in ('board','vm'):
        build(args.directory.resolve()/variant,variant=='vm',args.panel_window)
