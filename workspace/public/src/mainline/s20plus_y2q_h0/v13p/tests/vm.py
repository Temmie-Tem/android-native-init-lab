"""Use the pinned base guest harness. Only this overlay simulates panel/pulses."""
from pathlib import Path
import json
import re
import sys

here=Path(__file__).resolve().parent
base=here.parents[1]/'base_v13'
tests=base/'tests'
sys.path[:0]=[str(tests),str(base)]
import ramdisk as r
from slot import acquire

case=sys.argv[2]
assert case in ('plan','miss','hang','lost','unknown','bcm','dev')
lock=acquire()
p=r.d
fixture=(tests/'fixture.py').read_text()

def edit(old,new):
    global fixture
    assert fixture.count(old)==1,old
    fixture=fixture.replace(old,new)

cores=(tests/'guest.py').read_text().split("put(dt,'/','lab,panel-'+case)\n",1)[1].split("login = case==",1)[0]
edit("heap = '/reserved",cores+"""
put('-tu',dt,'/','samsung,server-seconds','1800')
put(dt,'/','lab,power-plan')
put(dt,'/','lab,power-'+case)
if case=='unknown':
    put(dt,'/','lab,panel-steady')
heap = '/reserved""")
edit('*virt.qemu(),','*virt.qemu(),"-smp","2",')
edit("'4','105'","'4','500'")
edit('timeout=113','timeout=507')
# Supply only simulated cached link readings. The VM never accesses a radio.
root='''export PATH=/usr/bin:/bin
while :; do
    read sec rest </proc/uptime
    printf '%s\\nsignal: -53 dBm\\n' "${sec%.*}" >/run/iw.current
    sleep 5
done
'''
script='''set -eu
export PATH=/usr/bin:/bin
if echo 1 >/sys/kernel/y2q_probe 2>/dev/null; then echo H0_ERROR-permission; exit 1; fi
panel read >/dev/null
panel off >/dev/null
panel confirm-dark >/dev/null
sleep 2
panel admit >/dev/null
echo VM_ADMITTED
while :; do
  read sec rest </proc/uptime
  if [ "${sec%.*}" -lt PULSE_LIMIT ]; then heartbeat; fi
  if [ "${sec%.*}" -ge COPY_AT ]; then
    echo PASSIVE_BEGIN
    power-read
    echo PASSIVE_END
    while :; do heartbeat; sleep 10; done
  fi
  sleep 10
done
'''.replace("PULSE_LIMIT","722" if case=="lost" else "1800").replace("COPY_AT","1720")
extra='''    if (action==4) {
        int child=fork();
        REQUIRE(child>=0);
        if(!child) {
            execl("/bin/sh","sh","-c",SYNTHETIC,NULL);
            _exit(2);
        }
        REQUIRE(setgid(1000)==0 && setuid(1000)==0);
        execl("/bin/sh","sh","-c",SCRIPT,NULL);
        _exit(2);
    }
'''.replace('SYNTHETIC',json.dumps(root)).replace('SCRIPT',json.dumps(script))
fault=(tests/'fault.inc').read_text().replace('    if (action==3)',extra+'    if (action==3)')
edit("(here/'tests/fault.inc').read_text()",repr(fault))
peer=(tests/'peer.c').read_text()
index=peer.index('    _exit(0);',peer.index('dprintf(2, "H0_ACM'))
peer=peer[:index]+r'''    close(fd);
    sleep(542);
    fd=open("/dev/ttyACM0", O_RDWR|O_NOCTTY);
    REQUIRE(fd>=0 && !tcsetattr(fd,TCSANOW,&t));
    char record[1024];
    int pos=0;
    for (;;) {
        char ch;
        if (read(fd,&ch,1)!=1) {usleep(100000); continue;}
        if (ch=='\n') {
            record[pos]=0;
            if (pos) dprintf(2,"SERIAL %s\n",record);
            if(strstr(record,"V13P transition=3 ")) _exit(0);
            pos=0;
        } else if (pos<1023 && ch!='\r') record[pos++]=ch;
    }
'''+peer[index:]
if case=='hang':
    edit("(here/'tests/peer.c').read_text()",repr(peer))
exec(compile(fixture,str(tests/'fixture.py'),'exec'),{'__file__':str(tests/'fixture.py')})
