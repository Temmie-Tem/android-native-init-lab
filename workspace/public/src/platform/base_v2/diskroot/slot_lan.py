"""Offline in-guest peer. No host tap or connection to any actual network."""
from ipaddress import IPv4Address,IPv4Interface
import os
from pathlib import Path
import subprocess as sp
import sys
from service_vm import ROOT,SLOTS,policy,home,require
from slots.policy import NAMES
CACHE=ROOT.parent/'diskroot6'


def network(out):
    files={'l1.nft':policy((ROOT/'server5.l1').read_text())[0],
           'veth.ko':(CACHE/'veth/veth.ko').read_bytes()}
    for name in NAMES:
        f=Path(name).name
        if f=='l1.nft':continue
        prefix='' if f in ('l1-filter','nft_limit.ko') else 'lib/' if f.startswith('ld-') else 'lib/aarch64-linux-gnu/'
        files[prefix+f]=(CACHE/f).read_bytes()
    return files


def setup():
    import shutil
    from s1 import SOURCE,kbuild,sha
    CACHE.mkdir(exist_ok=True)
    d=CACHE/'veth'
    d.mkdir(exist_ok=True)
    shutil.copyfile(SOURCE/'drivers/net/veth.c',d/'veth.c')
    require(sha(d/'veth.c')=='32eb2254dc34e612b706ff5342d7e29d7b9aab117e170be72f11c884d6f8d3ae','veth')
    (d/'Kbuild').write_text('obj-m := veth.o\n')
    kbuild(d)
    sp.run(['file',d/'veth.ko'],check=True)
    sp.run([sys.executable,'-B',Path(__file__).with_name('service_vm.py'),'extract',CACHE],check=True)


def tamper(donor):
    """Flip only the selected port (L to l) on disposable VM media."""
    import shutil
    import tempfile
    from slot_vm import model,trial
    from slot_packages import STORE
    require(donor.parent==STORE and donor.name.startswith('vm-lan-'),'LAN VM only')
    disk=donor/'scratch.raw'
    require(disk.is_file() and not disk.is_symlink(),'regular fixture')
    with tempfile.TemporaryDirectory(dir=ROOT,prefix='s4-http-test-') as tmp:
        folder=Path(tmp)
        shutil.copyfile(donor/'fixture.json',folder/'fixture.json')
        fs=folder/'slice.ext4'
        with fs.open('xb') as f:f.truncate(model.END-model.FIRST)
        model.extent_copy(disk,fs,model.FIRST,model.END,0)
        marker='/.diskroot/session.closed'
        block=int(model.debug(fs,'blocks '+marker).strip().splitlines()[-1])
        model.clone(disk,folder/'job.raw')
        with (folder/'job.raw').open('r+b') as f:
            f.seek(model.FIRST+block*4096)
            record=f.read(169)
            require(record[:8]==b'S4ABV3-B' and record[136:137]==b'L','wrong checkpoint')
            f.seek(-33,1)
            f.write(b'l')
        trial('s4-short','tamper-http',folder)


def replay(last):
    from slot_replay import read,verify,peer
    from slot_pc import arguments
    import tempfile
    host,router,network=home((ROOT/'server5.l1').read_text())
    cutoff=(last/'result.json').stat().st_mtime_ns
    data=[]
    for closed in last.parent.glob('*/result.json'):
        folder=closed.parent
        route=folder/'station/route-consumed.json'
        if closed.stat().st_mtime_ns>cutoff or not route.is_file():continue
        value=read(verify(read(folder/'task.json')['station']))
        if value.get('variant')!='BV21':continue
        receipt=read(route)
        require(receipt['virtual'] is False and peer.route_request(bytes.fromhex(receipt['raw']),value)==receipt['boot'],
                'check=route value=invalid limit=physical_authenticated')
        lan=IPv4Interface(value['lan_plan']['host'])
        guest=IPv4Address(receipt['source'])
        require(lan.ip==host and lan.network==network and guest!=host,
                f'check=home value=prefix{lan.network.prefixlen}_mismatch limit=pinned24')
        data.append(f'{int(guest)} {int(host)} {int(router)}\n')
    with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
        for cc in ['cc','aarch64-linux-gnu-gcc']:
            exe=Path(tmp)/cc
            sp.run([cc,'-O2','-Wall','-Werror',SLOTS/'check_lan.c','-o',exe],check=True)
            sp.run(['file',exe],check=True)
            if cc=='cc':sp.run([exe],text=True,input=''.join(data),check=True)
    for port in range(65536):
        try:arguments(['publish','nginx',str(port)])
        except ValueError:ok=False
        else:ok=True
        require(ok==(port in (80,81)),f'check=port value={port} limit=80,81')
    for args in (['publish','lighttpd','80'],['ports'],['unpublish'],['web','example.org']):
        arguments(args)
    for args in (['publish','cron','80'],['publish','nginx','80','extra'],['web','*.org'],
                 ['web','https://example.org'],['publish','nginx','80|sh'],['publish','nginx','080']):
        try:arguments(args)
        except ValueError:continue
        raise AssertionError('command accepted')
    print('all TCP values and CLI grammar PASS')


if __name__=='__main__':
    os.umask(0o077)
    if len(sys.argv)==1:setup()
    elif len(sys.argv)==3 and sys.argv[1]=='replay':replay(Path(sys.argv[2]).resolve(strict=True))
    elif len(sys.argv)==3 and sys.argv[1]=='tamper':tamper(Path(sys.argv[2]).resolve(strict=True))
    else:raise SystemExit('slot_lan.py [replay LAST_CLOSED_RUN | tamper VM_LAN_DIRECTORY]')
