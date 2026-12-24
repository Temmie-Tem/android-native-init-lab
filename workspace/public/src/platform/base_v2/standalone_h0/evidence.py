"""Recheck fixed, closed FYG8 evidence. No process, live owner or grant lookup."""
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import subprocess as sp
import tarfile
import zipfile

LAB = Path(__file__).resolve().parents[6]
MAIN = LAB.parent/'android-native-init-lab/workspace/private'
OUT = MAIN/'outputs'


def check(name, got, want):
    if got != want:
        raise ValueError(f'check={name} value={got} limit={want}')


def read(path):
    return json.loads((OUT/path).read_bytes())


def firmware():
    bl = read('s22plus-watchdog-firmware-delta-h0-20261020-1/firmware/extraction.json')['bl']
    ref = read('s22plus-wdt-h0-20261208/w12-pshold-reset/evidence.json')['firmware']
    bundle, = (MAIN/'inputs/firmware').glob('*SM-S906N*SKC*FYG8*fac.zip')
    with zipfile.ZipFile(bundle) as archive:
        block = archive.read(bl['member'])
    check('BL',sha256(block).hexdigest(),'e5aeb59de4ed16c21111945900aeda4743b717361b0919084e9d284d08e4e0ba')
    with tarfile.open(fileobj=io.BytesIO(block)) as files:
        for name, digest in [('abl.elf','b828dffa4ea63eeaeb5d374db96daee9e1f696487f724d18aecbbc61ed993a24'),
                             ('xbl_s.melf',ref['xbl_sha256']),('xbl_config.elf',ref['config_sha256']),
                             ('uefi.elf',ref['uefi_sha256'])]:
            data = files.extractfile(name+'.lz4').read()
            payload = sp.check_output(['lz4','-dc'],input=data,timeout=12)
            check(name,sha256(payload).hexdigest(),digest)
    index = read('s22plus-abl-dt-h0-20261027-1/index.json')
    check('LinuxLoader',index['source_sha256'],'b1ee37a2be13a557fa05a6e603fa81c827b3d8be410df1a61145f050c67cde28')
    for text in ('Device will boot into off mode charging mode','sec-battery.lpcharge=1',
                 'PreLPMCoolDown','Charging for %dmV'):
        check('referenced_'+text,any(text in s['text'] and s['xrefs'] for s in index['strings']),True)
    node = (OUT/'s22plus-abl-dt-d0-20261027-1/live.dts').read_text().split('samsung,crashkey-long {')[1].split('};')[0]
    for token in ('sec,used_key = <0x72 0x74>', 'sec,expire_msec = <0x19c8>', 'status = "okay"'):
        check('stock_key_property',token in node,True)
    print('PASS BL and four extracted hashes, LPM cross references, stock long-key DT')


def reentry():
    path = 's22plus-p437-boot-requirements-h0-20261019-1/retention/first-boot-watchdog-tail'
    pin = read(path+'.json')
    full = (MAIN.parents[1]/pin['source']).read_bytes()
    check('P437_source',sha256(full).hexdigest(),pin['source_sha256'])
    tail = full[pin['offset']:pin['offset']+pin['length']]
    check('P437_tail',sha256(tail).hexdigest(),pin['sha256'])
    for word in [b'bark',b'bite',b'expired',b'warm reset']:
        _, match, tail = tail.lower().partition(word)
        check('P437_order_'+word.decode(),bool(match),True)
    for name, n in [('lifecycle',42),('w3-usb',19)]:
        v = read('s22plus-wdt-'+name+'-analysis-h0-20261213/result.json')
        check(name+'_closed',v['terminal'],'ANDROID_CLOSED_HEALTHY')
        check(name+'_records',len(v['observed_records']),n)
        if name=='lifecycle':
            for field,want in [('timeout_seconds',32),('explicit_keepalives',14),('dwell_ms',33000)]:
                check(field,v['cycle'][field],want)
        else:
            check('different_boot',v['distinct_reentry_boot'],True)
            check('cause_known',v['watchdog_reset_cause_proved'],False)
            times = v['seconds_from_grant']
            print('W3 pending to different boot denial %.3f s'%(times['reentry_denial']-times['pending']))
    run, = (MAIN/'runs/s22plus-lean').glob('c68bf23f*')
    check('panic_closed',json.loads((run/'result.json').read_bytes())['status'],'ANDROID_CLOSED_HEALTHY')
    path, = (run/'acm').glob('printk-*.log')
    before, after = path.read_bytes().split(b'panic-test=1')
    check('first_banner',before.count(b'Linux version '),1)
    check('second_banner',after.count(b'Linux version '),1)
    check('service_refused',after.count(b'status=2048'),1)
    print('PASS P437 sequence, W12 and W3 receipts, run 2 two kernel banners')


if __name__=='__main__':
    os.nice(6)
    firmware()
    reentry()
