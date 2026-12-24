"""Dry relocation under a private mount namespace. The receiver stays read-only."""
from paths73 import MAIN,PRIVATE,X,check,digest
from pathlib import Path
import json
import subprocess as sp
import tempfile

def read(path):
    return json.loads(path.read_bytes())


def test():
    root=MAIN.parents[1]
    src=PRIVATE/'outputs/diskroot-cold73'
    ref=MAIN/'outputs/s22plus-lean-contract-20261223/task.json'
    closed=root/read(ref)['repeat_from']['path']
    old=closed.with_name('task.json')
    qualification=Path(read(old)['N']['qualification']['path'])
    script=MAIN/'tools/lean/import_delivery.py'
    target=MAIN/'outputs/s22plus-lean-images'
    with tempfile.TemporaryDirectory(dir=X) as folder:
        temp=Path(folder)
        args=['bwrap','--unshare-all','--new-session','--die-with-parent','--ro-bind','/usr','/usr',
              '--ro-bind','/etc','/etc','--symlink','usr/lib','/lib','--symlink','usr/lib64','/lib64',
              '--symlink','usr/bin','/bin','--symlink','usr/sbin','/sbin','--dev','/dev','--proc','/proc']
        for path in (root/'workspace/public/src',script,ref,closed,old,qualification,src):
            check('input',path.resolve(strict=True)==path and (path==src or path.is_relative_to(root)),True)
            args+=['--ro-bind',path,path]
        args+=['--bind',temp,target,'--bind',temp,temp,'--setenv','TMPDIR',temp,'--chdir',root,
               '--','python3','-B',script,src,src.name,'60']
        sp.run(args,check=True,timeout=110,env=dict(PATH='/usr/sbin:/usr/bin:/bin',LANG='C.UTF-8'))
        t=read(temp/src.name/'task.json')
        v=read(temp/src.name/'delivery.json')
        for name in ('AP.tar.md5','boot.img'):
            check(name,digest(temp/src.name/name),digest(src/name))
        check('task_boot',t['boot_sha256'],digest(src/'boot.img'))
        check('identity',t['ap']==v['ap'] and t['ap']['sha256']==digest(src/'AP.tar.md5'),True)
        check('station',t['station']['sha256'],digest(temp/src.name/'delivery.json'))
        check('study',v['study'],'BV2-ARMED-FINISH-30M')
        check('duration',v['duration'],1800)
        check('budget',t['return_seconds'],3400)
        check('storage','storage' in t or 'storage' in v,False)
        print('isolated cold import PASS')


if __name__=='__main__':
    test()
