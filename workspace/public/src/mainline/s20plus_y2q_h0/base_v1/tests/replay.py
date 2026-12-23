"""Replay locally recorded status and client summaries without emitting identifiers."""
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
import re
import subprocess as sp
import sys

here = Path(__file__).resolve().parent
src = here.parent/'init'


def functions(name, start, end):
    s = (src/name).read_text()
    return s[s.index(start):s.index(end, s.index(start))]


def replay(records):
    # Compile the functions verbatim. Only kernel clock, UID and access primitives are simulated.
    text = (functions('base.c','#define SENSORS','static int sample') +
            'static int sample[SENSORS];\n' +
            functions('base.c','static bool fresh(', '#if MODEL') +
            functions('off.h','static unsigned long gauge_valid;', 'static int inherited') +
            functions('battery.h','static bool battery_ok(void)', 'static ssize_t battery_show') +
            functions('panel.h','static bool panel_health(', 'static bool panel_safe(') +
            functions('extend.h','static bool admitted;', 'static bool hold_used;'))
    with TemporaryDirectory() as tmp:
        d = Path(tmp)
        (d/'conditions.h').write_text(text)
        flags = ['-O2','-Wall','-Werror','-I',src,'-I',d,here/'replay.c']
        sp.run(['aarch64-linux-gnu-gcc',*flags,'-c','-o',d/'replay.o'],check=True)
        sp.run(['file',d/'replay.o'],check=True)
        sp.run(['cc',*flags,'-o',d/'check'],check=True)
        data = ''.join(' '.join(map(str,r))+'\n' for r in records)
        lines = sp.check_output([d/'check'],input=data,text=True).splitlines()
        assert len(lines)==len(records)
        return [tuple(line.split()) for line in lines]


def field(line, key):
    return re.search(r'\b'+key+r'=([\w-]+)',line)[1]


def status(line):
    g = line.split('gauge_read=',1)[1]
    peak = max(map(int,re.findall(r'y2q-tsens0-\d+ mC=(\d+)',line)))
    assert line.count('y2q-tsens0-')==14 and 'off_attempt=off_verified' in line
    expected = int(field(line,'inherited_mode')) & ~1
    accepted = int(field(line,'detail')=='38' and int(field(line,'protect'),16) & 12 == 12)
    cell = (int(field(g,'uv'))*8+624)//625
    assert cell*625//8 == int(field(g,'uv'))
    return [int(field(line,k)) for k in ('now_s','confirmed','adc_valid','cooling_level')] + [
        peak,int(field(line,'charger_read')),accepted,expected,int(field(line,'mode')),
        int(field(line,'gauge_read')),int(field(g,'status'),16),int(field(g,'soc256')),cell]


def main(raw, clients):
    records, groups, partials = [], [], []
    for number, clock, idx in [(23,'211840',38),(27,'223213',45),(29,'225636',48),(31,'235312',52)]:
        path = raw/('s20-ssh-20261223-'+clock)
        client, = clients.glob(f'{idx}-s20*client.log')
        bits = client.read_text(errors='replace')
        panels = re.findall(r'confirmed=(\d) admitted=(\d) adc_valid=(\d)',bits)
        why = Counter(re.findall(r'\bextension=([a-z-]+)',bits))
        assert all(k in ('cooling','not-confirmed-dark','charger-or-gauge') for k in why)
        lines = (path/'samples.log').read_text().splitlines()
        lines += [f.read_text() for f in sorted(path.glob('*.txt'))
                  if 'off_attempt=' in f.read_text(errors='ignore') and 'y2q-tsens0-' in f.read_text(errors='ignore')]
        unique = {}
        for line in lines:
            if 'off_attempt=' in line:
                unique[field(line,'sample')] = status(line)
        start = len(records)
        records.extend(unique.values())
        groups.append((number,start,len(records)))
        # Panel-only lines do not contain simultaneous power or temperature
        # register dumps. Replay the visible prefix using a good full-charge
        # point for missing fields. Never treat this as a real admission.
        panel_rows = bits.split('confirmed=')[1:]
        assert len(panel_rows) == len(panels)
        partial = len(records)
        for row, (dark, admitted, adc) in zip(panel_rows, panels):
            assert admitted == '0'
            cool = int('extension=cooling' in row)
            records.append([100,int(dark),int(adc),cool,39000,1,1,20,20,1,128,25603,55254])
        partials.append((number,partial,len(records)))
        # Kernel logs lack dark, clock ages and other charger fields. Evaluate
        # only the power subset and deduplicate overlapping klog/dmesg ranges.
        kernel = {}
        for file in sorted(path.glob('*.txt')):
            if 'klog' not in file.name and 'dmesg' not in file.name:
                continue
            for line in file.read_text(errors='replace').splitlines():
                if 'Y2Q_OFF sample=' not in line:
                    continue
                v = [field(line,key) for key in ('charger_read','detail','mode','gauge_read','status','soc256','uv')]
                assert kernel.setdefault(field(line,'sample'),v) == v
        kstart = len(records)
        for ok,detail,mode,read,status_bits,soc,uv in kernel.values():
            records.append([100,0,0,0,39000,int(ok),int(detail=='38'),20,int(mode,16),
                            int(read),int(status_bits,16),int(soc),(int(uv)*8+624)//625])
        groups[-1] += (kstart,len(records))
        print('run',number,'client panel reports',len(panels),'admissions',
              sum(int(p[1]) for p in panels),'recorded reasons',dict(why))
    outcomes = replay(records)
    for number,a,b in partials:
        print('run',number,'panel-only, assuming other checks good',dict(Counter(o[1] for o in outcomes[a:b])))
    for number,a,b,k,l in groups:
        points = records[a:b]
        old = sum(p[11] > 25600 for p in points)
        print('run',number,'status rows',len(points),'old SOC refusals in isolation',old,
              'power',dict(Counter(o[0] for o in outcomes[a:b])),
              'first block',dict(Counter(o[1] for o in outcomes[a:b])),
              'before admission cutoff and eligible',sum(int(o[2]) for o in outcomes[a:b]),
              'kernel subset',dict(Counter(o[0] for o in outcomes[k:l])),
              'max uV',max(p[-1]*625//8 for p in points+records[k:l]))
        assert all(o[0]=='ok' for o in outcomes[a:b])
        assert all((o[1]=='ok') == (number==31) for o in outcomes[a:b])
        assert all((o[2]=='1') == (number==31 and p[0]<540) for p,o in zip(points,outcomes[a:b]))
        assert all(o[0] == ('ok' if p[6] else 'charger-state') for p,o in zip(records[k:l],outcomes[k:l]))
    print('PASS word ranges, time boundaries and one-hour pulse simulation')


if __name__ == '__main__':
    assert __debug__ and len(sys.argv)==3
    main(*map(Path,sys.argv[1:]))
