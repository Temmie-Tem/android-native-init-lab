"""Add passive HoneyDispatch to the retained diskless Debian board and VM."""
import gzip
import hashlib
import ipaddress
import lzma
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from ram_build import LAB, MAIN, WORK, HERE, sk, compress, only, sha, require, read
from root import LIB, needed
from delivery import create, prepare_reader

sys.path.insert(0, str(HERE.parents[1]/'honeydispatch'))
from install import assemble

DONOR = LAB.parent/'android-native-init-lab-resident/workspace/private/scratch/ram30'
BASE = {'board': 'ca100148903e1cecd45d3f451c8f4cdc5abe95841784a2ec253509e10ba799ae',
        'vm': '376cf6e1673e13af2ab2f11778a2ff717f02754254edb366c7ecf4e72922b6f9'}
UNITS = 'etc/systemd/system/'
APP = 'opt/honeydispatch/'
STUDY = 'BV2-HONEYDISPATCH-RAM-30M'


def prepare():
    WORK.mkdir(mode=0o700, parents=True, exist_ok=True)
    for name in ('Image', 'dtb', 'delivery.json', 'kernel-build/.config',
                 'kernel-build/arch/arm64/boot/Image', 'kernel-build/include/config/kernel.release'):
        dst = WORK/name
        dst.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not dst.exists():
            shutil.copyfile(DONOR/name, dst)
    for name in ('qemu', 'board'):
        if not (WORK/name).exists():
            shutil.copytree(DONOR/name, WORK/name, symlinks=True)
    require(sha(WORK/'Image') == '3ba97f7c218a4fcea2b1268e144c752b80ef7ce31aaca11c348b604744d86bca'
            and sha(WORK/'kernel-build/.config') == '8285e6b9f9d207220aa2ca459b2db5eaa30adbb0572bcdd62d003a452b3e9934'
            and sha(WORK/'dtb') == '2c9f4152421d4dd3be316aa7224b8daa85d1bfdb5ac5ea1b3059171b618e7e19'
            and sha(WORK/'delivery.json') == 'de62bca04db72530bc3b40c8d9f354d675a8a0a1c5eff1adc0146ec57d6dc648',
            'wrong retained inputs')
    prepare_reader()
    py = WORK/'py'
    if not py.exists():
        py.mkdir()
        disk = LAB/'workspace/private/hdvm/base.ext4'
        if not disk.exists():
            disk = MAIN/'workspace/private/outputs/s22plus-honeydispatch-vm-20261216T183320Z-4dcs/root.ext4'
        with (py/'extract.log').open('xb') as log:
            subprocess.run(['debugfs', '-f', '-', disk], cwd=py, check=True, stdout=log, stderr=log,
                           input=b'dump /usr/bin/python3.13 python3\nrdump /usr/lib/python3.13 .\n')
    require(sha(py/'python3') == '273cb29e073b748379ba546affa562283ed795f84ff230349e12ce610e60975c',
            'unexpected interpreter')


def firewall(rules, src):
    # Use only the original per-interface station identities.
    lan = re.search(r'APT_HOST_IP "([^"]+)"', (src/'peer_constants.h').read_text())[1]
    usb = re.search(r'canary_host_ip\[\]="([^"]+)"', (src/'board.inc').read_text())[1]
    router = re.search(r'ip saddr (\S+) udp sport 67', rules)[1]
    if src.name == 'board-final':
        value = read(WORK/'delivery.json')
        require(lan == str(ipaddress.IPv4Interface(value['lan_plan']['host']).ip)
                and usb == value['network']['host_ip'], 'PC binding drift')
    for dev, peer, ports in [('usb0',usb,'47649, 8080, 8081, 2222'), ('wlan0',lan,'2222, 8080, 8081')]:
        start = f'iifname "{dev}" ip saddr {peer} tcp dport {{ {ports}'
        rules = only(rules, start+' } ct state new', start+', 18080 } ct state { new, established }')
    rules = only(rules, 'iifname "lo" accept\n        ct state established,related counter accept',
                 f'''iifname "lo" tcp dport 18080 counter drop
        iifname "lo" accept
        iifname "wlan0" ip saddr {lan} udp sport {{ 48479, 123 }} ct state established accept
        iifname "wlan0" ip saddr {router} icmp type echo-reply ct state established accept''')
    # Only the early station needs DHCP, gateway ICMP and the UDP peers.
    rules = rules.replace('oifname "wlan0" ip daddr', 'oifname "wlan0" meta skuid 0 ip daddr')
    rules = only(rules, 'oifname "lo" accept\n        ct state established,related counter accept',
                 f'''oifname "usb0" ip daddr {usb} meta l4proto tcp ct direction reply ct state established accept
        oifname "wlan0" ip daddr {lan} meta l4proto tcp ct direction reply ct state established accept
        meta skuid {{ 981, 982 }} counter drop
        oifname "lo" accept''')
    return rules


def overlay(ram, src, package):
    def put(path, data=b'', mode=0o100644):
        parent = path.rpartition('/')[0]
        if parent and 'debian/'+parent not in ram:
            put(parent, mode=0o40755)
        ram['debian/'+path] = (data, mode, 0, 0, 0)

    def edit(path, old, new):
        data, *meta = ram[path]
        ram[path] = (only(data.decode(), old, new).encode(), *meta)

    def append(path, extra):
        data, *meta = ram['debian/'+path]
        ram['debian/'+path] = (data+extra.encode(), *meta)

    rules, *meta = ram['l1.nft']
    ram['l1.nft'] = (firewall(rules.decode(),src).encode(), *meta)
    py = WORK/'py'
    modules = 'collections email encodings html http importlib json logging pathlib re urllib wsgiref zipfile'.split()
    for file in sorted((py/'python3.13').rglob('*.py')):
        parts = file.relative_to(py/'python3.13').parts
        if file.is_symlink():  # Never follow the model's sitecustomize into host /etc.
            continue
        if len(parts) == 1 or parts[0] in modules:
            put('usr/lib/'+str(file.relative_to(py)), file.read_bytes())
    # Debian's socket, math and zlib modules are built into this interpreter.
    put('usr/bin/python3', (py/'python3').read_bytes(), 0o100755)
    extra = [py/'python3', *sorted((py/'python3.13/lib-dynload').glob('*.so'))]
    for file in extra:
        if file != py/'python3':
            if file.name.split('.')[0] not in ('_hashlib','_ssl','_queue','_uuid','_contextvars'):
                continue
            put('usr/lib/'+str(file.relative_to(py)), file.read_bytes(), 0o100755)
        for name in needed(file):
            if 'debian/'+LIB+'/'+name not in ram:
                lib = (DONOR/'trixie/libs/aarch64-linux-gnu'/name).resolve(strict=True)
                require(lib.is_relative_to(DONOR/'trixie/libs'), 'foreign library')
                put(LIB+'/'+name, lib.read_bytes(), 0o100755)

    put('var/tmp', mode=0o41777)
    for user, uid in [('hdapp',981), ('hdproxy',982)]:
        append('etc/passwd', f'{user}:*:{uid}:{uid}::/:/bin/false\n')
        append('etc/group', f'{user}:x:{uid}:\n')
    append('keys.sh', '''mkdir -p /var/lib/hdlogs /var/lib/hdstore
mount -t tmpfs -o size=8m,nr_inodes=256,nodev,nosuid,noexec,nosymfollow,mode=0755 tmpfs /var/lib/hdlogs
mount -t tmpfs -o size=1m,nr_inodes=32,nodev,nosuid,noexec,nosymfollow,mode=0700 tmpfs /var/lib/hdstore
''')
    for m in '__init__ app canary config log_store masking paths patterns rate_limit tracking utils'.split():
        name = APP+'honeypot/'+m+'.py'
        put(name, (package/name).read_bytes())
    edit('debian/'+APP+'honeypot/log_store.py', '        return path\n',
         '        from passive import publish\n        publish(config.ingest_dir)\n        return path\n')
    put(APP+'run.py', (package/APP/'run.py').read_bytes())
    put(APP+'passive.py', (HERE/'passive.py').read_bytes())
    for name in ['etc/honeydispatch/nginx.conf', UNITS+'honey.slice']:
        put(name, (package/name).read_bytes())
    for unit in ('honey-app.service','honey-proxy.service'):
        name = UNITS+unit
        text = (package/name).read_text().replace('var-lib-hdlogs.mount ', '')
        # The station installs L1 before bringing up either link. The resident
        # oneshot mounts the bounded tmpfs volumes before these services.
        text = text.replace('honey-firewall.service', 'resident-keys.service')
        text = only(text, '[Unit]', '[Unit]\nDefaultDependencies=no')
        text = only(text, 'Restart=on-failure\nRestartSec=10s', 'Restart=no')
        if unit == 'honey-app.service':
            text = only(text, 'LoadCredential=seed:/etc/honeydispatch/canary.seed\n', '')
            text = only(text, 'start.py app', 'passive.py')
            text = only(text, 'RuntimeDirectoryMode=0750', 'RuntimeDirectoryMode=0751')
        put(name, text.encode())
    for field in ('Requires=', 'After='):
        edit('debian/'+UNITS+'resident.target', field, field+'honey-proxy.service ')
    edit('debian/probe.sh', 'systemd-journald.service',
         'systemd-journald.service honey.slice honey-app.service honey-proxy.service')
    edit('debian/probe.sh', '!= 5', '!= 8')
    edit('debian/probe.sh', '[ -s /run/http.pid ]',
         '[ -s /run/http.pid ] && [ -S /run/hdapp/http.sock ] && [ -s /run/hdproxy/nginx.pid ]')


def build(kind):
    src = DONOR/(kind+'-final')
    virtual = kind == 'vm'
    folder = WORK/(kind+'-final')
    require(sha(src/'init.cpio.xz') == BASE[kind] and
            lzma.decompress((src/'init.cpio.xz').read_bytes()) == gzip.decompress((src/'init.cpio.gz').read_bytes()),
            'unexpected resident archive')
    folder.mkdir(mode=0o700)
    for name in ('init','board.inc','peer_constants.h'):
        shutil.copyfile(src/name, folder/name)
    if virtual:
        shutil.copytree(src/'keys', folder/'keys')
    client = WORK/(kind+'-client')
    if not client.exists():
        subprocess.run(['ssh-keygen','-q','-t','ed25519','-N','','-C','ram-trial','-f',client],check=True)
    ram = sk.unpack((src/'init.cpio.gz').read_bytes())
    old = dict(ram)
    assemble(LAB.parent/'HoneyDispatch', folder/'package')
    overlay(ram, folder, folder/'package')
    ram['debian/etc/ssh/lab.pub'] = (client.with_suffix('.pub').read_bytes(), 0o100644, 0, 0, 0)
    tag = hashlib.sha256(STUDY.encode()+b'\0'+sk.archive(ram)).digest()
    ram['identity/binding'] = (tag,*ram['identity/binding'][1:])
    if virtual:
        (folder/'keys/binding').write_bytes(tag)
    require(all(old[k] == v for k,v in ram.items() if not k.startswith('debian/')
                and k not in ('l1.nft','identity/binding')), 'early boot drift')
    (folder/'init.cpio.gz').write_bytes(sk.archive(ram))
    compress(folder)
    require((folder/'init.cpio.xz').stat().st_size <= 24031232, 'initrd overlaps loader')


if __name__ == '__main__':
    os.umask(0o077)
    if sys.argv[1:] == ['delivery']:
        create(WORK/'board-final', WORK/'carrier/package',
               LAB/'workspace/private/outputs/s22plus-honeydispatch-ram30-20261223', STUDY)
    elif len(sys.argv) == 2 and sys.argv[1] in BASE:
        prepare()
        build(sys.argv[1])
    else:
        raise SystemExit('Usage: honey_ram.py board|vm|delivery')
