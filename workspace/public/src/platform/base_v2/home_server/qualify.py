"""Offline packaging and station replay. The CLI accepts only the
write-disabled normal rehearsal and leaves no transferable AP."""
import ast
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile

from phone import MODEL, OUT, STAYS, old, seal_short, require, read, sha, pin, publish

IMPORTER = '3ef68169f1fe795b938eca00230b558a680cf34413002d0b4ee378acaef57847'


def relocation(src, dst):
    # Replay just the reviewed pure path rewrite. Never evaluate the body
    # that would import into the operator's checkout.
    importer = old.base.MAIN/'workspace/private/tools/lean/import_delivery.py'
    require(sha(importer)==IMPORTER,'review the H0 importer replay')
    walk, = [node for node in ast.parse(importer.read_text()).body
             if isinstance(node,ast.FunctionDef) and node.name=='walk']
    ctx=dict(src=src, dst=dst, prefix=str(src), Path=Path, extra={})
    exec(compile(ast.Module(body=[walk],type_ignores=[]),'<relocation>','exec'),ctx)
    new=ctx['walk'](read(src/'delivery.json'))
    require(not ctx['extra'] and str(src)+'/' not in json.dumps(new),'delivery not portable')
    return new


def offline(root, destination=None):
    import delivery, package_s1
    from package_loader import package
    delivery.READERS=old.base.SRC/'scripts/revalidation'
    carrier=root/'carrier'
    with tempfile.TemporaryDirectory(dir=root) as scratch:
        stage=Path(scratch)
        src=destination or stage/'source'
        disabled=b'rehearsal_only' in (root/'board-final/init').read_bytes()
        require(root.name==MODEL.loader and disabled==(destination is None) and
                (disabled or destination==old.OUTPUTS/MODEL.loader),'normal destination')
        old.pair_build.pack('write',[],work=root,dest=src)
        package(carrier/'loader',carrier/'loader-tests',carrier/'entry-tests',stage/'package')
        delivery.create(root/'board-final',stage/'package',src,STAYS[root.name].study)
        dst=stage/'relocated'
        hypothetical=old.base.MAIN/'workspace/private/outputs/s22plus-lean-images'/root.name
        projected=relocation(src,hypothetical)
        require('/android-native-init-lab-' not in json.dumps(projected),'external path')
        new=relocation(src,dst)
        dst.mkdir()
        for f in src.iterdir():
            if f.name!='delivery.json' and f.is_file():
                shutil.copyfile(f,dst/f.name)
        # The active importer resolves repeat_from before taking the template.
        ref=json.loads(sp.check_output([sys.executable,'-B','-c',"""
import json,sys
sys.path[:0]=['workspace/public/src/scripts/revalidation','workspace/public/src']
import s22plus_lean as r
ref=r.load_task(r.ROOT/'workspace/private/outputs/s22plus-lean-contract-20261223/task.json')
print(json.dumps({k:ref[k] for k in ('target','scope','recovery_evidence','min_battery_pct')}))
"""],cwd=old.base.MAIN))
        fields={k:ref[k] for k in ('target','scope','recovery_evidence','min_battery_pct')}
        fields.update(ap=new['ap'],boot_sha256=new['boot']['sha256'],acm_serial=new['network']['serial'],
                      station=publish(dst/'delivery.json',new),
                      return_seconds=read(src/'station-fields.json')['return_seconds'])
        delivery.check(fields)
        print('offline relocation and armed station preflight PASS',root.name,flush=True)


def main():
    os.umask(0o077)
    if os.nice(0)<12:os.nice(12-os.nice(0))
    tempfile.tempdir=str(OUT/'tmp')
    os.environ['TMPDIR']=tempfile.tempdir
    seal_short.vm_lock()
    batch=Path(sys.argv[1]).resolve(strict=True)
    require(batch.parent==OUT and batch.name.startswith('profiles-'),'private rehearsal')
    name=MODEL.loader
    root=batch/name
    require(root.resolve()==root and b'rehearsal_only' in (root/'board-final/init').read_bytes(),
            'write-enabled input')
    if not (root/'carrier/entry-tests/result.json').exists():
        seal_short.fresh(seal_short.qualify,root)
    for level in (1,2,3):
        cmd=read(root/'carrier/entry-tests'/f'el{level}'/'command.json')['qemu']
        require(cmd.count('-m')==1 and cmd[cmd.index('-m')+1]=='1856M','entry RAM')
    seal_short.fresh(offline,root)
    print(name,'qualified H0 only',flush=True)


if __name__=='__main__':
    main()
