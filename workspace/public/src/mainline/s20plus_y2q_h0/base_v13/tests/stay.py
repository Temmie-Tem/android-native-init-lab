"""Recompile the real predicates and replay only the fields recorded on y2q."""
from collections import Counter
from pathlib import Path
import ipaddress
import re
import subprocess as sp
import sys
from tempfile import TemporaryDirectory

here=Path(__file__).resolve().parent
base=here.parent
raw=Path(sys.argv[1])
runs=[(23,'211840'),(27,'223213'),(29,'225636'),(31,'235312'),(33,'002921'),(40,'092127')]
src=base/'init'

def functions(name, start, end):
    s = (src/name).read_text()
    return s[s.index(start):s.index(end, s.index(start))]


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





def compile_replay(folder):
    f=functions
    code=(f('base.c','#define SENSORS','static int sample')+'static int sample[SENSORS];\n'+
          f('base.c','static bool fresh(', '#if MODEL')+
          f('off.h','static unsigned long gauge_valid;', 'static int inherited')+
          f('battery.h','static bool battery_ok(void)', 'static ssize_t battery_show')+
          f('panel.h','static bool panel_health(', 'static bool panel_safe(')+
          'static unsigned long cooling_since;\nstatic unsigned int server_end=1800;\n'+
          f('extend.h','static bool admitted;', 'static void explain_stay(')+
          '#define explain_stay(event) ((void)0)\n'+
          f('extend.h','static ssize_t pulse_store(', 'static bool dpu_quiet'))
    (folder/'conditions.h').write_text(code)
    for compiler in ['aarch64-linux-gnu-gcc','cc']:
        args=['-O2','-Wall','-Werror','-I',src,'-I',folder,here/'replay.c']
        if compiler!='cc':
            args.append('-c')
        sp.run([compiler,*args,'-o',folder/'check'],check=True)
        sp.run(['file',folder/'check'],check=True)


runs.extend([(45,'110546'),(47,'115716'),(48,'122001'),(49,'134334'),(50,'141529'),(51,'150940'),(52,'154602')])
with TemporaryDirectory() as tmp:
    folder=Path(tmp)
    compile_replay(folder)
    for run,stamp in runs:
        root=raw/(('s20-ssh-20261223-' if run<33 else 's20-ssh-20261224-')+stamp)
        records={}
        prefixes=[]
        if len(sys.argv)>2:
            peers=(Path(sys.argv[2])/'candidate/peers.h').read_text()
            pc=int(re.search(r'WIFI_PC (\d+)U',peers)[1])
            for capture in root.glob('*.txt'):
                data=capture.read_text(errors='ignore')
                if 'wlan0' in data:
                    for addr,mask in re.findall(r'\b((?:\d{1,3}\.){3}\d{1,3})/(\d{1,2})\b',data):
                        prefixes.append((int(ipaddress.IPv4Address(addr))>>8==pc>>8,int(mask)))
            if run in (27,40):
                assert prefixes and all(same and mask==24 for same,mask in prefixes)
                print(run,'recorded WLAN in bound /24')
        for file in [*root.glob('samples.log'),*root.glob('*.txt')]:
            for text in (file.read_text(errors='ignore').splitlines() if file.suffix=='.log'
                         else [file.read_text(errors='ignore')]):
                if all(k in text for k in ['off_attempt=','y2q-tsens0-','confirmed=','soc256=']):
                    row=status(text)
                    records[row[0]]=row
        assert records
        start=None
        data=[]
        spans=[]
        for sec,row in sorted(records.items()):
            if row[3]:
                if start is None:
                    start=sec
                spans.append(sec-start)
            else:
                start=None
            data.append(row+[0 if start is None else sec-start])
        # Conditional evaluation only. Complete good clocks and prior admission
        # are synthetic. The first observed nonzero is a lower bound on age.
        result=sp.check_output([folder/'check'],text=True,input=''.join(' '.join(map(str,row))+'\n' for row in data))
        why=Counter(line.split()[1] for line in result.splitlines())
        print(run,len(records),'level',max(x[3] for x in data),'span_s',max(spans,default=0),
              'peak',max(x[4] for x in data),'power',Counter(line.split()[0] for line in result.splitlines()),why)
        if run>=45:
            assert data and all(line.split()[0]=='ok' for line in result.splitlines())
            continue
        if run in (27,29):
            continue
        def panel(file):
            text=(root/file).read_text()
            return {k:int(field(text,k),16) for k in ('ar','te','status','fifo','lanes','trigger','completed')}
        live=panel('panel-read1.txt')
        off=panel('panel-off.txt')
        assert live['te']>>20&1 and live['ar']>>31 and not off['te']>>20&1 and not off['ar']>>31
        assert off['trigger']==off['completed']==3 and not off['status'] and off['fifo']&0x11111000==0x11111000
        print('host quiet, panel unknown, same lit DSI tuple',all(live[k]==off[k] for k in ('status','fifo','lanes')))
