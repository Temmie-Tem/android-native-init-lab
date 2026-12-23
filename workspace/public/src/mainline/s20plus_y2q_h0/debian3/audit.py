"""Re-run the inherited Debian and stock-DT checks, including every additional case."""
import hashlib
import json
from pathlib import Path
import subprocess as sp
import sys
import tarfile
import tempfile
from spin_trace import events

here = Path(__file__).resolve().parent
base = here.parent/'debian1'
prior = here.parent/'debian2'
p, old, e, a = [Path(x).resolve(strict=True) for x in sys.argv[1:]]
assert __debug__ and p.parent == here.parents[4]/'private/analysis' and p != old
sha = lambda f: hashlib.sha256(f.read_bytes()).hexdigest()
sp.run([sys.executable,'-B',base/'check.py',p,e,a],check=True)
sys.path.insert(0,str(base))
sys.argv = [str(base/'ramdisk.py'),str(p),str(e),str(a)]
import ramdisk as r

pair,prev = [json.loads((x/'packaged/pair.json').read_text()) for x in (p,old)]
assert pair['nonce'] != prev['nonce']
for part in ('ap','only_member','decoded_boot'):
    for attr in ('size','sha256'):
        assert pair['archives']['rollback'][part][attr]==prev['archives']['rollback'][part][attr]
for f in ('keys/client','keys/host.openssh','link.env'):
    assert sha(p/f)!=sha(old/f)
rows = r.unpack(sp.check_output(['zstd','-dc',p/'candidate/initrd.gz']))
assert rows['usr/bin/memlat']==((p/'candidate/ramfs/memlat').read_bytes(),0o100755,0,0,0)
assert b'confirm-dark|admit|idle' in rows['usr/bin/panel'][0]
assert b'admit' not in rows['usr/bin/heartbeat'][0]
assert json.loads((p/'candidate/stage.json').read_text())['profile']=='debian3-h0'
for mode in ('model','board'):
    tree=p/'retained'/mode
    assert sha(p/('obj-'+mode)/'.config')==sha(old/('obj-'+mode)/'.config')
    assert (tree/'init/panel_worker.h').read_bytes()==(here/'panel_worker.h').read_bytes()
    assert (tree/'init/panel_clock.h').read_bytes()==(here/'panel_clock.h').read_bytes()
    # Everything from the first host sample through final restoration is unchanged.
    for f in ['panel.h','adc.h','off.h','stop.h','thermal.h']:
        def body(root):
            data=(root/'retained'/mode/'init'/f).read_bytes()
            return data[data.index(b'static u32 ds('):] if f=='panel.h' else data
        assert body(p)==body(old),f
    for path in (old/'retained'/mode/'drivers').rglob('*'):
        if path.is_file() and path.name!='gcc-sm8250.c':
            assert path.read_bytes()==(tree/path.relative_to(old/'retained'/mode)).read_bytes()
    assert b'kthread_bind(owner, 0)' in (tree/'init/base.c').read_bytes()

args = b'rdinit=/init cpuidle.off=1 clk_ignore_unused'
def check_tree(f):
    assert sp.check_output(['fdtget','-ts',f,'/chosen','bootargs']).strip()==args
count=0
if (p/'trees.tar.gz').is_file():
    with tarfile.open(p/'trees.tar.gz','r|gz') as archive, tempfile.NamedTemporaryFile(dir=p/'tmp') as dt:
        for member in archive:
            if member.name.endswith('/output.dtb'):
                dt.seek(0)
                dt.write(archive.extractfile(member).read())
                dt.truncate()
                dt.flush()
                check_tree(dt.name)
                count+=1
else:
    for dt in p.glob('boards-?/*/output.dtb'):
        check_tree(dt)
        count+=1
assert count==394

# Keep Debian2's independent packet encoder, timings, UID, HTTP and rollback checks.
audit = (prior/'audit.py').read_text()
assert audit.count('log = trace.read_bytes()')==1
audit = audit.replace('log = trace.read_bytes()', "log = events(trace.read_bytes()) if case=='spin' else trace.read_bytes()")
audit = audit.replace('adc-old blind\'.split()', 'adc-old blind observed noadmit\'.split()')
audit = audit.replace("adc-old blind').split()", "adc-old blind observed noadmit gcc-read xo-loss ahb ccf attach late spin read-only').split()")
# Compare both generated sources with the exact public patch applied to their verified originals.
with tempfile.TemporaryDirectory(dir=p/'tmp') as tmp:
    import shutil
    for mode in ('board','model'):
        dst = Path(tmp)/mode
        shutil.copytree(old/'retained'/mode,dst)
        sp.run(['patch','-s','--batch','--fuzz=0','-p1'], input=(here/'debian3.patch').read_bytes(),cwd=dst,check=True)
        for f in dst.rglob('*'):
            if f.is_file() and f.name not in ('peers.h','y2q-trial-data.h'):
                assert sha(f)==sha(p/'retained'/mode/f.relative_to(dst))
audit = audit.replace("assert sha(tree/'init'/name)==sha(here/name)",
                      "assert sha(tree/'init'/name)==sha(p/'retained/board/init'/name)")
sys.argv = [str(here/'audit.py'),str(p)]
ctx = dict(__file__=str(here/'audit.py'),__name__='__main__',events=events)
exec(compile(audit,str(prior/'audit.py'),'exec'),ctx)
checks=ctx['results']
assert len(checks)==34 and len(json.loads((p/'checks.json').read_text())['guests'])==25
for case in checks:
    log=(p/('vm-'+case)/'console.log').read_bytes()
    if case=='spin':
        log=events(log)
    assert b'Y2Q guardian armed cpu=0' in log and b'Y2Q display worker cpu=1' in log
    assert b'clk: Not disabling unused clocks' in log and b'genpd: Disabling unused power domains' in log
    if case!='ssh':
        assert log.count(b'Restarting system directly cpu=0')==1
    if case in ('attach','late','spin'):
        assert b'panel=worker-timeout channel=closed' in log
    if case=='spin':
        assert b'simulated unresponsive cpu=1' in log and b'failed to stop secondary CPUs' in log
    if case=='noadmit':
        assert b'confirmed=1 admitted=0 adc_valid=1' in log and b'Y2Q extended' not in log
    if case in ('steady','expire','gauge','adc-hot'):
        assert b'confirmed=1 admitted=1' in log
    if case=='observed':
        assert b'00000001,80000000,00004221,80004220,80000002 cc_read=0' in log
        assert b'00000001,00000001,00004221,80004220,80000002 cc_read=10' in log
    if case=='read-only':
        assert b'00000001,80000000,00004221,80004220,80000002 cc_read=0' in log
        assert b'panel=mmcx-unproven' in log and b'trigger=0 completed=0' in log
        assert b'cpu=0 KiB=65536' in log and log.count(b'verify=ok')==15
for case in json.loads((p/'checks.json').read_text())['guests']:
    log=(p/('vm-'+case)/'console.log').read_bytes()
    assert b'clk: Not disabling unused clocks' in log and b'genpd: Disabling unused power domains' in log
out=(p/'vm-ssh/ssh.out').read_bytes()
assert b'cpu=0 KiB=65536' in out and out.count(b'verify=ok')==15
files = [p/'packaged'/x for x in ('AP.tar.md5','boot.img','pair.json')]+[p/'candidate/ramfs/memlat']
(p/'SHA256SUMS').write_text(''.join(sha(x)+'  '+str(x.relative_to(p))+'\n' for x in files))
print('PASS exact flags in 394 output trees, new identities, unchanged rollback, 15 memlat rows')
