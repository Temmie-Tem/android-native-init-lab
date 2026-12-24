"""Use the same isolated CT2 TLS archive, witness and VM. Change peer and DHCP."""
from pathlib import Path
import sys

local=Path(__file__).resolve().parent
old=local.parents[1]/'ct2/tests'
sys.path.insert(0,str(old))
script=(old/'vm.py').read_text().split('from results import verify')[0]
def change(before,after):
    global script
    assert script.count(before)==1,before
    script=script.replace(before,after)

change("(local if name=='vm-pc' else here)","local")
change("local/'timing.c'","old/'timing.c'")
change("p/'ct1.zst'","p/'ct2.zst'")
change("add('seed/fixture','')","""add('seed/fixture','')
requests=(local.parent/'requests.py').read_text()
add('requests',f'import http.client,sys,time\\nhost="{pc}"\\naddr="{phone}"\\n'+requests+
    'sys.exit(load(addr) if sys.argv[1]=="load" else int(not web(addr,sys.argv[1])))\\n')
""")
change("12 15 30 45 60 70 70 70 70 70 5","12 12 15 15 20 30 40 45 50 60 60 60 60 48 16")
change("cat /ct/extra /run/ct1.log /ct/inside.log","cat /ct/extra /run/ct1.log /ct/inside.log /run/lease.reason")
change("    ct1-read\n","""    ct1-read
    awk '/^Uid:/ {uid=$2} /^CapEff:/ {empty=($2 ~ /^0+$/)} /^NoNewPrivs:/ && (uid==200981 || uid==200982) {print "SERVICE",uid,"caps_empty",empty,"nnp",$2}' /proc/[0-9]*/status 2>/dev/null
    for proc in /proc/[0-9]*/root; do
        if test -f "$proc/observe.py"; then
            /ct/usr/bin/journalctl --directory="$proc/run/log/journal" --no-pager -o cat -n 12 2>&1 | tail -12
            break
        fi
    done
""")
change("4','320","4','620")
script=script.replace("timeout=330","timeout=630").replace("monotonic()+315","monotonic()+615")
change("('legacy','trusted','untrusted','full')","('trusted','untrusted','full')")
change("label='tls-'+case","fixture=fixture.replace('shift=2,sleep=off','shift=0,sleep=off')\nlabel='tls-'+case")
exec(compile(script,str(old/'vm.py'),'exec'))
