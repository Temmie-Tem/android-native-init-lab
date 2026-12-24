"""Null contrasts at the recorded cadence. Overlapping triplets are not independent."""
from pathlib import Path
from statistics import mean,stdev,quantiles
import re
import sys
import subprocess as sp
from tempfile import TemporaryDirectory

here=Path(__file__).resolve().parents[1]
raw=Path(sys.argv[1])
all_rows=[]
null=[]
for run,name in [(45,'srv30'),(47,'o1a'),(48,'o1b')]:
    log=(raw/('y2q-idle-'+name)/'sample.log').read_text()
    windows=[]
    for part in log.split('@sample ')[1:]:
        t=int(part.splitlines()[0])/1e9
        def value(key):
            return int(re.search(r'\b'+key+r'=(\d+)',part)[1])
        ua=value('input_uA')
        assert 0<=ua<=32767*125 and ua%125==0
        assert value('confirmed')==value('pulse_valid')==value('admitted')==1
        assert value('end_s')==1800 and value('dpu_quiet')==value('dsi_complete')==1
        assert value('now_s')-value('sampled_s') in (0,1,2)
        assert value('soc256')<=25625 and 3100000<=value('uv')<4350000
        for kind,demand in [('ddr',2188000),('llcc',7455375)]:
            assert f':{kind} request_kBps={demand} icc_read_kBps={demand} aggregate_kBps={demand}' in part
        # Input words, not inferred changes in the battery charge percentage.
        assert ':gcc_probe_ahb_xo_hf_sf_qmip=00000001,80000000,00004221,' in part
        assert ':gcc_ahb_xo_hf_sf_qmip=00000001,00000001,00004221,' in part
        all_rows.extend(line[1:] for line in part.splitlines() if
                        line.startswith((':off_attempt=',':panel=',':gauge_read=',':shadow=')))
        windows.append((t,ua/1000))
    values=[v for t,v in windows]
    print(run,len(values),'mean_mA',round(mean(values),2),'sd_mA',round(stdev(values),2))
    for start in range(0,int(windows[-1][0]-windows[0][0])-360+1,3):
        a,b,c=[mean(v for t,v in windows if start+130*i<=t-windows[0][0]<start+130*i+100) for i in range(3)]
        null.append(abs(b-(a+c)/2))
print('overlapping contrasts',len(null),'p95_mA',round(quantiles(null,n=20,method='inclusive')[-1],2),
      'max_mA',round(max(null),2))
with TemporaryDirectory() as folder:
    path=Path(folder)
    (path/'parse.c').write_text('''#define main guest
#include "study.c"
#undef main
#include <assert.h>
int main(void) {
    char line[4096]; int count=0;
    while(fgets(line,sizeof line,stdin)) {
        if(strstr(line,"off_attempt=")) assert(get(line,"sample=")>0);
        if(strstr(line,"panel=")) assert(get(line,"pulse_valid=")==1);
        if(strstr(line,"shadow=")) assert(get(line,"end_s=")==1800);
        if(strstr(line,"gauge_read=")) {assert(get(line,"input_uA=")>=0);count++;}
    }
    assert(count>0);
    printf("collector replay rows=%d\\n",count);
}
''')
    sp.run(['cc','-Wall','-Werror','-I',here,path/'parse.c','-lm','-o',path/'parse'],check=True)
    sp.run([path/'parse'],input='\n'.join(all_rows)+'\n',text=True,check=True)
