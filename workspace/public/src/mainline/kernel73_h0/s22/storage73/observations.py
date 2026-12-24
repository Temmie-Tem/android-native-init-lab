"""Read closed station records only. No action on a device or active run."""
from paths73 import MAIN,OLD,PRIVATE,OUT,X,check,pins,digest
from collections import Counter
from pathlib import Path
import re
import sys
import tempfile
import subprocess as sp
import s1
from s22plus_native_records_v3 import read,verify
import s22plus_early_station_v1 as peer
import read_pair,slot_read


def station(run,ap):
    check('closed_root',run.parent,MAIN/'runs/s22plus-lean')
    result=read(run/'result.json')
    check('health',result['status'],'ANDROID_CLOSED_HEALTHY')
    check('station',result['station'],'HEALTHY_30M')
    task=read(run/'task.json')
    value=read(verify(task['station']))
    check('binding',task['ap']==value['ap'] and task['boot_sha256']==value['boot']['sha256'],True)
    check('AP',digest(verify(task['ap'],maximum=128<<20)),ap)
    verify(value['boot'],maximum=128<<20)
    folder=run/'station'
    owner=read(folder/'consumed.json')['owner']
    check('owner',owner['run']==run.name and value['duration']==owner['duration']==1800,True)
    trace=peer.decode(folder,value,owner)
    check('exchange',bool(trace['send_accepted'] and trace['packet_received']),True)
    log,=(run/'acm').glob('printk-*.log')
    return log.read_text(errors='replace'),verify(value['wifi_key']).read_bytes(),trace['boot']


def replay(log):
    # Test op/IDN from the historical printk, regardless of ordering or count.
    pattern=r'ufshcd_query_attr: opcode (0x\w+) for idn (\d+) failed, index (\d+), err = -13'
    rows=[(int(op,16),int(i),int(index)) for op,i,index in re.findall(pattern,log)]
    check('query_sample',bool(rows),True)
    code=r"""
#include <stdio.h>
#include "g0q_ufs_gate.h"
int main(void) {
    unsigned char u[32]={G0Q_GATE_UPIU_QUERY_REQ};
    while (scanf("%hhu %hhu %hhu",u+12,u+13,u+14)==3)
    {
        u[5]=u[12]==3 ? 1 : 0x81;
        printf("%d\n",g0q_gate_devman_allowed(u) && ro_query(u));
    }
}
"""
    with tempfile.TemporaryDirectory(dir=X) as t:
        exe=Path(t)/'query'
        sp.run(['cc','-O2','-Werror','-Wall','-I',OUT/'gate','-x','c','-','-o',exe],
               input=code,text=True,check=True)
        inputs=rows+[(3,i,idx) for _,i,idx in rows]+[(6,1,0),(6,2,0)]
        data=''.join('%d %d %d\n'%r for r in inputs)
        values=sp.check_output([exe],input=data,text=True)
        check('gate',list(map(int,values.split())),[0]*len(rows)+[1]*len(rows)+[1,0])
    print('Denied locally',Counter(rows))


def historical(s3,run):
    check('run35',digest(OLD/'outputs/server7-30/AP.tar.md5'),
          '527d09baed9264f7665e1c36c04059f876529acf0442e90301e53c722078710c')
    log,key,boot=station(run,digest(OLD/'outputs/server7-30/AP.tar.md5'))
    info=read(PRIVATE/'diskroot4/post.json')
    row=slot_read.decode(s3)
    check('S3',row['errno'],0)
    facts=info['census']|dict(map_sha256=row['post'])
    result=slot_read.record(log,key,boot,facts,verify(info['nonce']).read_bytes(),'server7-30')
    print({k:v for k,v in result.items() if k!='post'})
    replay(log)


def cold_record(run,previous):
    import cold
    ap=cold.AP if previous else digest(cold.DEST/'AP.tar.md5')
    info=read(OLD/'diskroot3/pair.json')
    row=read_pair.record(*station(run,ap),'cold',info['census'],info['nonce']['sha256'])
    print({k:v for k,v in row.items() if k not in ('boot','post')})


if __name__=='__main__':
    pins()
    if sys.argv[1]=='server7':
        historical(*map(Path,sys.argv[2:]))
    elif sys.argv[1] in ('cold','previous'):
        cold_record(Path(sys.argv[2]),sys.argv[1]=='previous')
    else:
        sys.exit('server7 S3_RUN RUN | previous RUN | cold RUN')
