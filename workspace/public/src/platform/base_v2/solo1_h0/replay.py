"""Replay only the three closed studies supplied on the command line, offline."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import re
import subprocess as sp
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[2]/'mainline/kernel73_h0/s22'))
from server573 import REF, DT, IMAGE, CONFIG, PRIVATE, check, read, verify, s
import s22plus_early_station_v1 as station
import s22plus_soak12h_owner_v1 as soak

W=PRIVATE/'scratch/solo1-h0'
GUARD=PRIVATE/'scratch/restart2/capped/board-final'


def closed(folder,study):
    result=read(folder/'result.json')
    check('closed',result['status'],'ANDROID_CLOSED_HEALTHY')
    value=read(verify(read(folder/'task.json')['station']))
    check('study',value['study'],study)
    check('image',result['ap_sha256'],value['ap']['sha256'])
    # This interval starts after enumeration. No measurement of pack safety.
    intent=folder/'restore/intent.json'
    gap=intent.stat().st_mtime_ns-read(intent)['snapshot']['birth_time_ns']
    print(study,'endpoint birth to restore intent mtime ms',round(gap/1e6,2))
    return value


def resets(folder,study):
    value=closed(folder,study)
    route=read(folder/'station/route-consumed.json')
    check('signed_request',station.route_request(bytes.fromhex(route['raw']),value)==route['boot'])
    file,=(folder/'acm').glob('printk-*.log')
    check('capture',s.sha(file),read(folder/'acm/result.json')['sha256'])
    boots=file.read_text(errors='replace').split('TRIAL check=boot_tag ')[1:]
    check('boots',len(boots),2)
    check('changed',boots[0].split()[0]!=boots[1].split()[0])
    for boot in boots:
        code,ms=map(int,re.search(r'check=selector value=(\d+) limit=127 ms=(\d+)',boot).groups())
        print(study,'selector',code,'read_ms',ms)
    print('last action',re.search(r'check=(neutral_restart|withhold).*?ms=(\d+)',boots[0]).groups(),
          'return_ms',int(re.search(r'S4_END name=end_request .*?uptime_ms=(\d+)',boots[1])[1]))


def samples(folder):
    value=closed(folder,'BV2-SERVER5-6H')
    f=folder/'station'
    bound=read(f/'consumed.json')['owner']
    window=read(f/'soak-intent.json')['owner']
    decoded=station.decode(f,value,bound)
    report=soak.proof_bound(value,f,decoded,bound,window)['report']
    check('signed_end',report['verdict'],'AWAITING_DOWNLOAD')
    rows={}
    for path in f.glob('usb-tail-*.json'):
        for row in read(path)['rows']:
            check('overlap',rows.setdefault(row['seq'],row)==row)
    check('count',len(rows),report['samples'])
    series=list(rows.values())
    for key in ('cpu','battery','soc','lease'):
        a=[r[key] for r in series]
        print(key,min(a),max(a))
    ages=[r['boot']-r['gauge_ms'] for r in series]
    print('row_age_ms',min(ages),max(ages))
    fields=('seq','gauge_ms','soc','battery','voltage_uv','current','charger_detail')
    p2=''.join(' '.join(str(row[k]) for k in fields)+'\n' for row in series)
    zones=''.join(' '.join(map(str,[r['cpu'],r['battery'],r['soc'],r['current'],r['charging'],*r['zones']]))+'\n'
                  for r in series)
    with TemporaryDirectory(dir=W) as td:
        for sources,data in [([HERE.parents[2]/'mainline/kernel73_h0/s22/server573_gauge.c'],p2),
                            ([GUARD/'meter.c',HERE/'meter_test.c'],zones)]:
            for cc in ('aarch64-linux-gnu-gcc','cc'):
                exe=Path(td)/'fixture'
                sp.run([cc,'-O2','-Wall','-Werror','-I',GUARD,*sources,'-o',exe],check=True)
                print(sp.check_output(['file','-b',exe],text=True).split(',')[1])
            sp.run([exe],input=data,text=True,check=True,timeout=10)


if __name__=='__main__':
    os.umask(0o077)
    restart,stall,server=map(Path,sys.argv[1:])
    for file,sha in [('Image',IMAGE),('dtb',DT),('kernel-build/.config',CONFIG)]:
        check(file,s.sha(REF/file),sha)
    cfg=(REF/'kernel-build/.config').read_text()
    print([x for x in cfg.splitlines() if 'RTC_DRV_PM8XXX' in x or 'CONFIG_PSTORE ' in x])
    for symbol in ('pmk8350_rtc','reboot_reason'):
        def prop(node,name,typ):
            return sp.check_output(['fdtget','-t',typ,REF/'dtb',node,name],text=True).strip()
        node=prop('/__symbols__',symbol,'s')
        attr,fmt=('status','s') if symbol=='pmk8350_rtc' else ('bits','u')
        print(symbol,attr,prop(node,attr,fmt))
    resets(restart,'BV2-RESTART1')
    resets(stall,'BV2-STALL1')
    samples(server)
