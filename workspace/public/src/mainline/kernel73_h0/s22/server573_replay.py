"""Offline proof only. No dispatch, grants, network access or live imports."""
import os
from pathlib import Path
import subprocess as sp
import sys
from tempfile import TemporaryDirectory

from server573 import FINAL,HERE,MAIN,NAME,OLD_AP,NEW_AP,PRIVATE,SIX,W,check,pin,read,s,verify


def previous():
    import s22plus_early_station_v1 as station
    import s22plus_soak12h_owner_v1 as soak
    cases={OLD_AP:SIX,NEW_AP:1800}
    data=[]
    for receipt in (MAIN/'runs/s22plus-lean').glob('*/result.json'):
        result=read(receipt)
        ap=result.get('ap_sha256')
        if ap not in cases or result.get('status')!='ANDROID_CLOSED_HEALTHY':
            continue
        seconds=cases[ap]
        run=receipt.parent
        folder=run/'station'
        task=read(run/'task.json')
        value=read(verify(task['station']))
        owner=read(folder/'consumed.json')['owner']
        window=read(folder/'soak-intent.json')['owner']
        observed=station.decode(folder,value,owner)
        report=soak.proof_bound(value,folder,observed,owner,window)['report']
        check('signed_terminal',report['verdict'],'AWAITING_DOWNLOAD')
        check('duration',report['end'],seconds)
        check('samples',report['samples'],seconds//30+1)
        note=report['shutdown']
        endpoint=pin(run/'restore/intent.json')
        stamp=read(verify(endpoint))['boottime_ns']
        check('direct_return',note['received_ns']<stamp<note['download_before_ns'])
        check('armed_receipt',dict(note,download_ns=stamp,restore_intent=endpoint)==result['armed_finish'])
        records={}
        for tail in folder.glob('usb-tail-*.json'):
            for r in read(tail)['rows']:
                check('tail_overlap',records.setdefault(r['seq'],r)==r)
        check('tail_samples',len(records),report['samples'])
        print('PASS',seconds,report['samples'],'rows',note['kicks'],'feeds',
              'last age',note['ms']-note['last_feed_ms'],'Download gap ms',(stamp-note['received_ns'])//10**6)
        for field in ('cpu','battery','soc','charger_detail','renew'):
            vals=[r[field] for r in records.values()]
            print(field,min(vals),max(vals))
        for r in records.values():
            fields=('seq','gauge_ms','soc','battery','voltage_uv','current','charger_detail')
            data.append(' '.join(str(r[f]) for f in fields)+'\n')
        cases.pop(ap)
    check('missing_baselines',len(cases),0)
    with TemporaryDirectory(dir=W) as td:
        for compiler in ('aarch64-linux-gnu-gcc','cc'):
            exe=Path(td)/'gauge'
            sp.run([compiler,'-O2','-Wall','-Werror','-I',FINAL,HERE/'server573_gauge.c','-o',exe],check=True)
            sp.run(['file',exe],check=True)
        sp.run([exe],input=''.join(data),text=True,timeout=8,check=True)


def importer():
    # The imported task and path rewrites must land in a throwaway directory.
    # Mount only the importer and its pinned historic inputs in a fresh namespace.
    root=MAIN.parents[1]
    source=PRIVATE/'outputs'/NAME
    ref=MAIN/'outputs/s22plus-lean-contract-20261223/task.json'
    closed=root/read(ref)['repeat_from']['path']
    original=closed.with_name('task.json')
    qualification=Path(read(original)['N']['qualification']['path'])
    script=MAIN/'tools/lean/import_delivery.py'
    target=MAIN/'outputs/s22plus-lean-images'
    with TemporaryDirectory(dir=W) as disposable:
        temp=Path(disposable)
        dest=temp/NAME
        args=['bwrap','--unshare-all','--new-session','--die-with-parent','--ro-bind','/usr','/usr',
              '--ro-bind','/etc','/etc','--symlink','usr/lib','/lib','--symlink','usr/lib64','/lib64',
              '--symlink','usr/bin','/bin','--symlink','usr/sbin','/sbin','--dev','/dev','--proc','/proc']
        for path in (root/'workspace/public/src',script,ref,closed,original,qualification,source):
            check('isolated_input',path.resolve(strict=True)==path and (path==source or path.is_relative_to(root)))
            args+=['--ro-bind',path,path]
        args+=['--bind',temp,target,'--bind',temp,temp,'--setenv','TMPDIR',temp,'--chdir',root,
               '--','python3','-B',script,source,NAME,'60']
        sp.run(args,check=True,timeout=130,env=dict(PATH='/usr/sbin:/usr/bin:/bin',LANG='C.UTF-8'))
        task=read(dest/'task.json')
        actual=read(dest/'delivery.json')
        check('station_pin',task['station']['sha256'],s.sha(dest/'delivery.json'))
        check('study',actual['study'],'BV2-SERVER5-6H')
        check('seconds',actual['duration'],SIX)
        check('return_budget',task['return_seconds'],SIX+1600)
        check('minimum',task['min_battery_pct'],60)
        check('explanation_pending','unattended' not in task)
        check('ap',s.sha(dest/'AP.tar.md5'),s.sha(source/'AP.tar.md5'))
        check('task_ap',task['ap']==actual['ap'] and task['ap']['sha256']==s.sha(dest/'AP.tar.md5'))
        check('task_boot',task['boot_sha256'],s.sha(source/'boot.img'))
        for ap in (OLD_AP,NEW_AP):
            matches=[p.parent for p in (MAIN/'runs/s22plus-lean').glob('*/result.json')
                     if read(p).get('ap_sha256')==ap]
            check('same_handset_scope',any(all(read(run/'task.json')[k]==task[k]
                                              for k in ('target','scope')) for run in matches))
        print('PASS disposable importer, matching scope, mixed explanation pending')


if __name__=='__main__':
    os.umask(0o077)
    {'previous':previous,'importer':importer}[sys.argv[1]]()
