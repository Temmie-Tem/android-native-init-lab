"""Compare both audited catalogues. Import and test away preparation only in disposable namespaces."""
import os
from pathlib import Path
import shutil
import subprocess as sp
from tempfile import TemporaryDirectory

from server573k import (base,s,ROOT,PRIVATE,SHORT,LONG,STUDY,FRESH,PROFILE,read,delta,check,
                        TREE,resolve)

MAIN=base.MAIN


def compare():
    manifests=[]
    for name,(_,seconds) in STUDY.items():
        w=ROOT.with_name(name)
        files=read(w/'planned.json')
        check('reviewed_init',files['init'][0],'b643fe16a51177abe4e1923cdd52cdf0d19428b5e1fece425e2c41c5a924c5e1')
        check('sealed_duration',files[PROFILE],[base.digest(f'{seconds}\n'.encode()),0o100400,0,0,0])
        c=w/'carrier'
        check('loader_tree',read(c/'prepared.json')['dtb_sha256'],TREE)
        check('kernel',read(c/'kernel-1-result.json')['sha256'],base.IMAGE)
        for key in ('loader-tests','entry-tests'):
            check('loader_'+key,read(c/key/'result.json')['loader_sha256'],read(c/'loader/result.json')['loader']['sha256'])
        manifests.append(files)
    check('pair',delta(*manifests),dict(added=[],removed=[],changed=sorted(FRESH|{PROFILE})))
    print('PASS exact guest, reviewed init, kernel, tree. Only profile and station identities differ.')


def importer():
    root=MAIN.parents[1]
    ref=MAIN/'outputs/s22plus-lean-contract-20261223/task.json'
    closed=root/read(ref)['repeat_from']['path']
    original=closed.with_name('task.json')
    qualification=Path(read(original)['N']['qualification']['path'])
    script=MAIN/'tools/lean/import_delivery.py'
    away=script.with_name('away_task.py')
    stock=resolve('s22-dt')
    images=Path('outputs/s22plus-lean-images')
    with TemporaryDirectory(dir=ROOT) as disposable:
        temp=Path(disposable)
        shadow=temp/'private'
        (shadow/images).mkdir(parents=True)
        patched=temp/'away_task.py'
        shutil.copyfile(away,patched)
        sp.run(['patch','-s','--fuzz=0',patched,s.base.SRC/'platform/base_v2/dtmem/away_task.patch'],
               check=True,timeout=5)
        box=['bwrap','--unshare-all','--new-session','--die-with-parent','--ro-bind','/usr','/usr',
             '--ro-bind','/etc','/etc','--symlink','usr/lib','/lib','--symlink','usr/lib64','/lib64',
             '--symlink','usr/bin','/bin','--symlink','usr/sbin','/sbin','--dev','/dev','--proc','/proc',
             '--ro-bind',s.base.SRC,root/'workspace/public/src','--bind',shadow,MAIN,
             '--ro-bind',patched,away,'--setenv','TMPDIR',MAIN,'--chdir',root]
        for path in (script,ref,closed,original,qualification,stock.parent,stock.parents[2]/'catalog.json'):
            check('input',path.resolve(strict=True)==path and path.is_relative_to(root))
            box+=['--ro-bind',path,path]
        env=dict(PATH='/usr/sbin:/usr/bin:/bin',LANG='C.UTF-8')
        for name in (SHORT,LONG,'server5-73m'):
            source=PRIVATE/'outputs'/name
            dest=shadow/images/name
            args=box+['--ro-bind',source,source,'--','python3','-B']
            sp.run(args+[script,source,name,'60'],env=env,check=True,timeout=180)
            task=read(dest/'task.json')
            v=read(dest/'delivery.json')
            check('station_pin',task['station']['sha256'],s.sha(dest/'delivery.json'))
            check('ap',task['ap']==v['ap'] and task['ap']['sha256']==s.sha(source/'AP.tar.md5')==s.sha(dest/'AP.tar.md5'))
            check('boot',task['boot_sha256'],s.sha(source/'boot.img'))
            check('minimum',task['min_battery_pct'],60)
            check('unmodified','storage' not in task and 'unattended' not in task)
            if name in STUDY:
                check('schedule',(v['study'],v['duration']),STUDY[name])
                check('budget',task['return_seconds'],v['duration']+1600)
            if name==SHORT:
                attended=task
                continue
            check('same_scope',all(task[k]==attended[k] for k in ('target','scope')))
            why='H0 disposable fixture only'
            r=sp.run(args+[away,name,why],env=env,capture_output=True,timeout=140)
            receipt=dest/'task-away.json'
            if name==LONG:
                check('away_exit',r.returncode,0)
                check('away_tree',TREE.encode() in r.stdout)
                check('task_only',read(receipt)==dict(task,unattended=why))
            else:
                check('released_refusal',r.returncode!=0 and not receipt.exists() and
                      b'check=away_uncovered_bytes value=181403648 limit=0' in r.stderr)
        print('PASS importer, intact away preparation, released refusal before publication')


if __name__=='__main__':
    os.umask(0o077)
    compare()
    importer()
