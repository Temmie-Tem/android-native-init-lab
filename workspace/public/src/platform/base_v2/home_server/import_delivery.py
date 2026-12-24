"""Operator-only adapter for the pinned importer without a storage field.
The existing tool still checks the sole BOOT member and creates the task once.
No run, grant, or update of an existing import. Invoke in this worktree.
"""
import hashlib
import json
import os
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'diskroot'))
from profiles import MODEL, STORAGE, IMPORT_NAME

LAB=HERE.parents[4]/'private'
MAIN=LAB.parents[2]/'android-native-init-lab'
IMPORTER=MAIN/'workspace/private/tools/lean/import_delivery.py'
PIN='3ef68169f1fe795b938eca00230b558a680cf34413002d0b4ee378acaef57847'


def verify(src):
    blob=IMPORTER.read_bytes()
    if hashlib.sha256(blob).hexdigest()!=PIN:raise ValueError('importer changed')
    delivery=json.loads((src/'delivery.json').read_bytes())
    fields=json.loads((src/'station-fields.json').read_bytes())
    digest=hashlib.sha256((src/'AP.tar.md5').read_bytes()).hexdigest()
    if (delivery['duration']!=MODEL.seconds or delivery['storage']!=STORAGE or
            fields['storage']!=STORAGE or fields['ap']!=delivery['ap'] or
            delivery['ap']['sha256']!=digest):
        raise ValueError('storage declaration or AP mismatch')
    prefix='task = dict(target='
    code=blob.decode()
    if code.count(prefix)!=1:raise ValueError('task constructor changed')
    return compile(code.replace(prefix,"task = dict(storage=new['storage'], target="),str(IMPORTER),'exec')


if __name__=='__main__':
    if not __debug__ or len(sys.argv)!=3:raise SystemExit('import_delivery.py AP_SHA256 MIN_BATTERY')
    os.umask(0o077)
    src=LAB/'outputs'/MODEL.loader
    if src.resolve(strict=True)!=src:raise ValueError('delivery path')
    code=verify(src)
    if json.loads((src/'delivery.json').read_bytes())['ap']['sha256']!=sys.argv[1]:
        raise ValueError('expected the reviewed AP')
    battery=int(sys.argv[2])
    if not 1<=battery<=100:raise ValueError('invalid minimum battery')
    sys.argv=[str(IMPORTER),str(src),IMPORT_NAME,str(battery)]
    exec(code,dict(__file__=str(IMPORTER),__name__='__main__'))
