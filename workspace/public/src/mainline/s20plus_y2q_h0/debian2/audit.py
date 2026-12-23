"""Independent stock packet and guest evidence checks. No private values on stdout."""
from pathlib import Path
import hashlib
import json
import re
import struct
import subprocess as sp
import sys
import tempfile

here = Path(__file__).resolve().parent
p = Path(sys.argv[1]).resolve(strict=True)
assert __debug__ and p.parent == here.parents[4]/'private/analysis'
sha = lambda f: hashlib.sha256(f.read_bytes()).hexdigest()
dtbo = p/'stock/dtbo'
assert sha(dtbo) == 'b1135536cc5016352fa38a5406d42c67197c8134d5215cba8e5bba65f9d9dded'
blob = dtbo.read_bytes()
magic, size, hsize, stride, num, offset = struct.unpack_from('>6I',blob)
assert magic == 0xd7b7ab1e and num == 3 and size <= len(blob)
name = 'ss_dsi_panel_S6E3HAB_AMB677TY01_WQHD'
panel = '/fragment@171/__overlay__/'+name
tables = []
for idx in range(num):
    length, start = struct.unpack_from('>II',blob,offset+idx*stride)
    tree = blob[start:start+length]
    if idx == 2:
        assert name.encode() not in tree
        continue
    with tempfile.NamedTemporaryFile(dir=p/'tmp') as f:
        f.write(tree)
        f.flush()
        def prop(node,key,fmt='s'):
            return sp.check_output(['fdtget','-t',fmt,f.name,node,key],text=True).strip()
        assert prop(panel,'label') == name
        modes = panel+'/qcom,mdss-dsi-display-timings'
        names = sp.check_output(['fdtget','-l',f.name,modes],text=True).split()
        assert len(names) == 12
        for n in names:
            mode = modes+'/'+n
            assert prop(mode,'qcom,mdss-dsi-off-command-state') == 'dsi_hs_mode'
            tables.append(bytes(int(x,16) for x in prop(mode,'qcom,mdss-dsi-off-command','bx').split()))
assert len(set(tables)) == 1
wire = tables[0]
groups = []
packet = bytearray()
delays = []
while wire:
    typ, last, vc, ack, wait, n = struct.unpack_from('>5BH',wire)
    data,wire = wire[7:7+n],wire[7+n:]
    assert len(data)==n and vc==ack==0 and last in (0,1)
    delays.append(wait)
    if typ==0x29 and n==3:
        packet.extend(struct.pack('<HBB',n,typ,64+128*last)+data+b'\xff')
    else:
        assert typ==5 and n==1
        packet.extend(data+bytes([0,typ,128*last]))
    if last:
        groups.append((len(packet),bytes(packet)+bytes(-len(packet)%8)))
        packet.clear()
assert not packet and delays==[0,0,0,0,0,160] and [x[0] for x in groups]==[12,20,8]
print('Verified',len(tables),'tables, encoded groups',len(groups))
if len(sys.argv)>2 and sys.argv[2]=='tables':
    sys.exit(0)

cases = ('live idle ssh busy clocks gdsc xo byte dual ar drain loss timeout error stale '
         'no-vote hold-failed pstate steady expire gauge adc-hot adc-old blind').split()
results = {}
for case in cases:
    folder = p/('vm-'+case)
    trace = folder/'console.log'
    log = trace.read_bytes()
    out = (folder/'ssh.out').read_bytes() if case=='ssh' else log
    info = (p/(case+'.log')).read_text()
    assert info.startswith(case+' complete\n') and b'PANEL_TEST_OK' in out and b'H0_ERROR' not in log,case
    observed = [(int(n),bytes.fromhex(h.decode())) for n,h in re.findall(rb'Y2Q fifo bytes=(\d+) words=([a-f0-9]+)',log)]
    count = 3 if case in 'live idle ssh no-vote steady expire gauge adc-hot adc-old blind'.split() else {'timeout':1,'error':2}.get(case,0)
    assert observed==groups[:count],case
    if case in ('no-vote','hold-failed','pstate'):
        assert b'panel=mmcx-unproven' in out and b'cc_read=0' in out
    if case=='ssh':
        assert (folder/'http.out').read_bytes().endswith(b'resident-ok\n')
        assert b'1000\nsystemd\nprotected\n' in out and b'panel=operator-confirmed' in out
    times = re.findall(rb'\[\s*([\d.]+)\] Y2Q return cause=(.) due=(\d+)',log)
    assert len(times)==int(case!='ssh')
    if count==3:
        assert b'trigger=3 completed=3' in out
    if times:
        t,code,deadline = float(times[0][0]),times[0][1],int(times[0][2])
        assert log.count(b'Y2Q_MODEL write')==log.count(b'Restarting system')==1
        assert code==(b'B' if case=='adc-hot' else b'T')
        assert deadline==(3552 if case in ('steady','expire','adc-hot','gauge') else 552)
        lo,hi = {'expire':(570,582),'adc-hot':(575,577),'gauge':(575,577)}.get(case,(deadline,deadline+.2))
        assert lo<=t<hi
    results[case] = dict(console=sha(trace),groups=count,seconds=float(times[0][0]) if times else None)
files = json.loads((p/'checks.json').read_text())['files']
for key,value in files.items():
    assert sha(p/key)==value
assert sha(p/'candidate/board.dtb')=='cb063c84e87b90374cfb94131e5c8511641946dba95df4b7bd5787126d162ad4'
for name in ['panel.h','supply.h','extend.h','adc_model.h','display_model.h']:
    for mode in ['board','model']:
        tree = p/'retained'/mode if (p/'retained'/mode).is_dir() else p/('linux-'+mode)
        assert sha(tree/'init'/name)==sha(here/name)
board = (p/'obj-board/arch/arm64/boot/Image').read_bytes()
model = (p/'obj-model/arch/arm64/boot/Image').read_bytes()
assert b'lab,panel-' not in board and b'lab,panel-' in model
assert b'mmcx-unproven' in board and b'y2q_pulse' in board
for mode in ['board','model']:
    flags = (p/('obj-'+mode)/'.config').read_text()
    assert ('CONFIG_USB_DUMMY_HCD=y' in flags)==(mode=='model')
evidence = dict(files=files, dtbo=sha(dtbo), tables=len(tables),
                table_sha256=hashlib.sha256(tables[0]).hexdigest(), guests=results,
                sources={x.name:sha(x) for x in sorted(here.iterdir()) if x.is_file()},
                retained={str(x.relative_to(p)):sha(x) for x in sorted((p/'retained').rglob('*')) if x.is_file()})
(p/'panel-checks.json').write_text(json.dumps(evidence,indent=2)+'\n')
print('PASS',len(results),'panel guests and all FIFO traces')
