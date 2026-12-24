"""Recompile the real predicates and replay only the fields recorded on y2q."""
from collections import Counter
from pathlib import Path
import ipaddress
import re
import shutil
import subprocess as sp
import sys
from tempfile import TemporaryDirectory

here=Path(__file__).resolve().parent
base=here.parents[1]/'base_v1'
raw=Path(sys.argv[1])
runs=[(23,'211840'),(27,'223213'),(29,'225636'),(31,'235312'),(33,'002921'),(40,'092127')]
sys.path.insert(0,str(base/'tests'))
import replay as old


def compile_replay(folder):
    src=folder/'init'
    shutil.copytree(base/'init',src)
    sp.run(['patch','--batch','-s','--fuzz=0','-p1'],cwd=folder,
           input=(here.parent/'01-guardian.patch').read_bytes(),check=True)
    old.src=src
    f=old.functions
    code=(f('base.c','#define SENSORS','static int sample')+'static int sample[SENSORS];\n'+
          f('base.c','static bool fresh(', '#if MODEL')+
          f('off.h','static unsigned long gauge_valid;', 'static int inherited')+
          f('battery.h','static bool battery_ok(void)', 'static ssize_t battery_show')+
          f('panel.h','static bool panel_health(', 'static bool panel_safe(')+
          'static unsigned long cooling_since;\nstatic unsigned int server_end=21600;\n'+
          f('extend.h','static bool admitted;', 'static void explain_stay(')+
          '#define explain_stay(event) ((void)0)\n'+
          f('extend.h','static ssize_t pulse_store(', 'static bool hold_used;'))
    (folder/'conditions.h').write_text(code)
    test=(base/'tests/replay.c').read_text().replace('3552','21600').replace('3601','21650')
    test=test.replace('cooling = 1;', '''for (cooling=1; cooling<5; cooling++) {
        cooling_since=jiffies-59999;
        assert(panel_extended());
        admitted=0;
        assert(!extendable());
        admitted=1;
        sample[0]=66000;
        assert(!panel_extended());
        sample[0]=65999;
        assert(panel_extended());
        cooling_since--;
        assert(!panel_extended());
    }
    cooling_since=jiffies;''')
    test=test.replace('unsigned int now;', 'unsigned int now, age;')
    test=test.replace('"%u%u%u%u%u%u%u%d%u%u%u%u%u"', '"%u%u%u%u%u%u%u%d%u%u%u%u%u%u"')
    test=test.replace('&cell) == 13','&cell, &age) == 14').replace('cooling = level;', '''cooling = level;
        cooling_since=jiffies-age*HZ;
        admitted=1;''')
    (folder/'test.c').write_text(test)
    for compiler in ['aarch64-linux-gnu-gcc','cc']:
        args=['-O2','-Wall','-Werror','-I',src,folder/'test.c']
        if compiler!='cc':
            args.append('-c')
        sp.run([compiler,*args,'-o',folder/'check'],check=True)
        sp.run(['file',folder/'check'],check=True)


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
                    row=old.status(text)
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
        if run in (27,29):
            continue
        def panel(file):
            text=(root/file).read_text()
            return {k:int(old.field(text,k),16) for k in ('ar','te','status','fifo','lanes','trigger','completed')}
        live=panel('panel-read1.txt')
        off=panel('panel-off.txt')
        assert live['te']>>20&1 and live['ar']>>31 and not off['te']>>20&1 and not off['ar']>>31
        assert off['trigger']==off['completed']==3 and not off['status'] and off['fifo']&0x11111000==0x11111000
        print('host quiet, panel unknown, same lit DSI tuple',all(live[k]==off[k] for k in ('status','fifo','lanes')))
