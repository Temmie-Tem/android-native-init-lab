"""Re-render server5 or run 22 RAM offline. Model credentials are disposable."""
import gzip
import hashlib
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys

D, H, S = [Path(os.environ[k]) for k in ('D','H','S')]
sys.path.insert(0, str(S))
import server5 as s
import server5_init
import server5_root
import server5_tools
from server5_keys import parse

w = D/'s22'
case = sys.argv[1]
compare = os.environ.get('KERNEL73_COMPARE30')=='1'
board = case == 'board'
os.environ['TMPDIR'] = str(w)


def pin(data, want):
    got = hashlib.sha256(data).hexdigest()
    if got != want:
        raise ValueError(f'check=sha256 value={got} limit={want}')


if case == 'prepare':
    import ram_build
    ram_build.LAB = H.parents[1]
    if compare:
        shutil.copyfile(s.ARM/'board-client.pub',w/'board-client.pub')
    else:
        server5_tools.extract(w/'tools')
        s.hostkey(w/'model/host')
        s.hostkey(w/'model/operator')
    shutil.copyfile(s.ARM/'vm-client', w/'vm-client')
    shutil.copytree(H/'scratch/server5/lean', w/'lean')
    boot = (H/'outputs/server4/boot.img').read_bytes()
    i = boot.index(bytes.fromhex('28b52ffd'))
    raw = boot[i:i+21093516]
    pin(raw,'ab45e1e91f2f5898de152c24a0b366175fe0dad12f3c9cbe33fed09350e02118')
    (w/'donor.gz').write_bytes(gzip.compress(sp.check_output(['zstd','-dc'],input=raw),mtime=0))
    sys.exit()

out = w/'capped'/('board-final' if board else 'vm-'+case)
s.server4_thermal.compile_case(out.name if compare or board else 'vm-long', target=out)
donor = s.sk.unpack((w/'donor.gz').read_bytes())
if board:
    ram = donor
    pin((out/'init').read_bytes(),'1bb148c0c828d3cb034b7d1e5a10ae7eef794018123da77485aa4151765305b3')
    s.three.credentials(w/'station')
    for k in s.three.REPLACED:
        ram[k] = ((w/'station'/Path(k).name).read_bytes(), *ram[k][1:])
    if compare:
        template = H/'outputs/server4/delivery.json'
        pin(template.read_bytes(),'28e4873964230ce98229c5fface8490e1d239df8d011e7e669c6adec9b0910e8')
        old = s.prev.read(template)
        keys = w/'station'
        old.update(credentials={k:s.three.pin(keys/k) for k in old['credentials']},
                   wifi_key=s.three.pin(keys/'wifi.key'),binding=s.three.pin(keys/'binding'))
        s.prev.publish(w/'delivery.json',old)
    else:
        secret = H/'keys-server/s22'
        operators = parse(s.OPERATORS.read_bytes() if s.OPERATORS.exists() else b'')
else:
    blocked = compare and case=='short'
    src = s.ARM/('vm-blocked' if blocked else 'vm-final')
    pin((src/s.INITRD).read_bytes(), s.prev.SHORT if blocked else s.first.INPUT['vm'])
    raw = (src/'init.cpio.gz').read_bytes()
    s.require(s.base.unpack_initrd(src/s.INITRD)==gzip.decompress(raw),'model input')
    ram = s.sk.unpack(raw)
    shutil.copytree(src/'keys', out/'keys')
    (out/'keys/binding').write_bytes(os.urandom(32))
    ram['identity/binding'] = ((out/'keys/binding').read_bytes(),*ram['identity/binding'][1:])
    # server3's exact service delta. Preserve the model's own early RAM and test keys.
    for k in ('etc/ssh/lab.pub','probe.sh','keys.sh'):
        s.require(donor['debian/'+k]==ram['debian/'+k],k)
    ram.update({k:v for k,v in donor.items() if k.startswith('debian/')})
    for role in ('keys','ssh','http'):
        k = 'debian/'+s.first.U+'resident-'+role+'.service'
        data,*meta = ram[k]
        ram[k] = (data.replace(b'StandardError=journal',b'StandardError=tty\nTTYPath=/dev/ttyAMA0'),*meta)
    rules,*meta = ram['l1.nft']
    import honey_ram
    rules = s.first.only(honey_ram.firewall(rules.decode(),out), "udp sport { 48479, 123 }", "udp sport 48479")
    ntp, = [line for line in rules.splitlines(True) if 'udp dport 123 ' in line]
    ram['l1.nft'] = (s.first.only(rules,ntp,'').encode(),*meta)
    if not compare:
        secret = w/'model/host'
        operators = b'' if case=='short' else parse((w/'model/operator.pub').read_bytes())

seconds = s.server4_thermal.CASES[out.name][1] if compare or board else (3600 if case=='long' else 300)
if not compare:
    server5_init.render(out,seconds,case)
    server5_root.overlay(ram,out,w,secret,operators,case)
for k in list(ram):
    if k.endswith('.ko'):
        folder = 'vm-modules' if not board and k in ('driver.ko','reg.ko') else 'kbuild'
        name = {'driver.ko':'gunyah_wdt.ko','reg.ko':'g0q_wdt_lifecycle.ko'}.get(k,Path(k).name)
        ram[k] = ((w/folder/name).read_bytes(), *ram[k][1:])
ram['init'] = ((out/'init').read_bytes(),*ram['init'][1:])
if board:
    s.require(all((w/'station/client.key').read_bytes() not in row[0] for row in ram.values()),'client key in archive')
    s.prev.emit(out,ram,ram['identity/binding'][0])
else:
    raw = gzip.decompress(s.sk.archive(ram))
    (out/s.INITRD).write_bytes(sp.check_output(['zstd','-T1','-6','-c'],input=raw))
    s.require(s.base.unpack_initrd(out/s.INITRD)==raw,'VM archive')
    (out/'public.sha256').write_text(s.sha(out/s.INITRD))
print(case,seconds,s.sha(out/s.INITRD))
