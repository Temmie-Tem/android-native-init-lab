"""Independent checks of the Debian4 package, sources and every guest log."""
import hashlib
import json
import re
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile

here = Path(__file__).resolve().parent
base = here.parent/'debian1'
prior = here.parent/'debian2'
sys.path.insert(0,str(here.parent/'debian3'))
from spin_trace import events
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
assert json.loads((p/'candidate/stage.json').read_text())['profile']=='debian4-h0'

# The RAM filesystem differs from Debian3 only where intended.
new,was = [r.unpack(sp.check_output(['zstd','-dc',x/'candidate/initrd.gz'])) for x in (p,old)]
changed = {k for k in new.keys()|was.keys() if new.get(k)!=was.get(k)}
assert changed <= {'init','usr/bin/panel','usr/bin/klog','etc/ssh/host','etc/ssh/lab.pub'},changed
for f in ('panel','klog'):
    assert new['usr/bin/'+f]==((here/f).read_bytes(),0o100755,0,0,0)
assert b'/proc/sys/kernel/dmesg_restrict' in new['init'][0]

# Kernel sources are Debian3 plus debian4.patch and these headers, nothing else.
expected = {'init/extend.h','init/battery.h','init/adc_model.h','init/adc.h','init/peers.h','init/y2q-trial-data.h'}
with tempfile.TemporaryDirectory(dir=p/'tmp') as tmp:
    for mode in ('board','model'):
        dst = Path(tmp)/mode
        shutil.copytree(old/'retained'/mode,dst)
        sp.run(['patch','-s','--batch','--fuzz=0','-p1'],input=(here/'debian4.patch').read_bytes(),cwd=dst,check=True)
        (dst/'init/adc.h').unlink()
        for h in here.glob('*.h'):
            shutil.copyfile(h,dst/'init'/h.name)
        tree = p/'retained'/mode
        names = [{str(f.relative_to(x)) for f in x.rglob('*') if f.is_file()} for x in (dst,tree,old/'retained'/mode)]
        assert names[0]==names[1]
        for f in names[0]:
            if Path(f).name not in ('peers.h','y2q-trial-data.h'):
                assert sha(dst/f)==sha(tree/f),f
            if f not in expected:
                assert sha(tree/f)==sha(old/'retained'/mode/f),f
        assert names[2]-names[1]=={'init/adc.h'}
        assert sha(p/('obj-'+mode)/'.config')==sha(old/('obj-'+mode)/'.config')
battery = (here/'battery.h').read_text()
table = lambda s: [int(x) for x in re.search(r'int table\[\] = \{([\d,\s]+)\}',s)[1].split(',')]
assert table(battery)==table((here.parent/'long/charge.h').read_text()) and len(table(battery))==23
# Thermal cooling, stop, guardian and return code are inherited byte for byte.
for f in ('guardian.h','stop.h','thermal.h','off.h','base.c','panel.h','panel_worker.h','panel_clock.h','supply.h'):
    assert sha(p/'retained/board/init'/f)==sha(old/'retained/board/init'/f)
assert sha(p/'retained/board/kernel/reboot.c')==sha(old/'retained/board/kernel/reboot.c')
gcc = (p/'retained/board/drivers/clk/qcom/gcc-sm8250.c').read_text()
assert re.findall(r'\.name = "(\w+)",\n\s*\.flags = CLK_IGNORE_UNUSED,',gcc)== \
    ['gcc_disp_hf_axi_clk','gcc_disp_sf_axi_clk','gcc_disp_xo_clk'] and gcc.count('VOTABLE | KEEP_IF_ON')==4

count = 0
for dt in p.glob('boards-?/*/output.dtb'):
    assert sp.check_output(['fdtget','-ts',dt,'/chosen','bootargs']).strip()==b'rdinit=/init cpuidle.off=1'
    count += 1
assert count==394

# Debian2's packet encoder, timing and trace checks, with Debian3's and the new cases.
text = (prior/'audit.py').read_text()
def swap(x,y):
    global text
    assert text.count(x)>=1,x
    text = text.replace(x,y)
quiet = 'observed noadmit adc-slow adc-quiet adc-glitch adc-cold adc-open adc-stuck adc-sid adc-fault adc-lost sense'
swap('log = trace.read_bytes()',"log = events(trace.read_bytes()) if case=='spin' else trace.read_bytes()")
swap("adc-old blind'.split()","adc-old blind "+quiet+"'.split()")
swap("adc-old blind').split()","adc-old blind "+quiet+" gcc-read xo-loss ahb ccf attach late spin read-only').split()")
swap("'adc-hot','gauge') else 552","'adc-hot','gauge','adc-lost') else 552")
swap("'gauge':(575,577)}","'gauge':(575,577),'adc-lost':(575,578.5)}")
swap("assert sha(tree/'init'/name)==sha(here/name)","assert sha(tree/'init'/name)==sha(p/'retained/board/init'/name)")
sys.argv = [str(here/'audit.py'),str(p)]
ctx = dict(__file__=str(here/'audit.py'),__name__='__main__',events=events)
exec(compile(text,str(prior/'audit.py'),'exec'),ctx)
checks = ctx['results']
guests = json.loads((p/'checks.json').read_text())['guests']
assert len(checks)==44 and len(guests)==25
for case in [*checks,*guests,'adc-warm']:
    log = (p/('vm-'+case)/'console.log').read_bytes()
    if case=='spin':
        log = events(log)
    assert b'clk: Disabling unused clocks' in log and b'Not disabling' not in log
    assert b'genpd: Disabling unused power domains' in log and b'Y2Q guardian armed cpu=0' in log
    out = (p/'vm-ssh/ssh.out').read_bytes() if case=='ssh' else log
    # No stay without all three: dark confirmed, admitted, valid temperature.
    if b'Y2Q extended' in log:
        assert case in ('steady','expire','gauge','adc-hot','adc-lost')
        assert b'confirmed=1 admitted=1 adc_valid=1' in out
    if case in checks:
        assert b'Y2Q display worker cpu=1' in log
        if case!='ssh':
            assert log.count(b'Restarting system directly cpu=0')==1
    if case in ('attach','late','spin'):
        assert b'panel=worker-timeout channel=closed' in log
    if case in ('adc-old','adc-cold','adc-open','adc-stuck','adc-sid','adc-fault'):
        assert b'admitted=1' not in log and b'adc_valid=1' not in log
warm = (p/'vm-adc-warm/console.log').read_bytes()
assert float(re.findall(rb'\[\s*([\d.]+)\] Y2Q return cause=B',warm)[0])<60
out = (p/'vm-ssh/ssh.out').read_bytes()
assert b'cpu=0 KiB=65536' in out and out.count(b'verify=ok')==15 and b'Y2Q' in out
files = [p/'packaged'/x for x in ('AP.tar.md5','boot.img','pair.json')]+[p/'candidate/ramfs/memlat']
(p/'SHA256SUMS').write_text(''.join(sha(x)+'  '+str(x.relative_to(p))+'\n' for x in files))
print('PASS',len(checks)+len(guests)+1,'guests,',count,'output trees, sources, ramdisk and rollback')
