"""Specialize the pinned base VM fixture for the two real board DT durations."""
from pathlib import Path
import re
import subprocess as sp
import sys

tests=Path(__file__).resolve().parents[2]/'base_v1/tests'
sys.path.insert(0,str(tests))
case=sys.argv[2]
p=Path(sys.argv[1]).resolve()
cap=sp.check_output(['fdtget','-tu',p/'candidate/board.dtb','/','samsung,server-seconds'],text=True).strip()
assert cap in ('1800','21600') and cap==(p/'duration').read_text().strip()
source=(tests/'guest.py').read_text()
fixture=(tests/'fixture.py').read_text()
fixture=fixture.replace("heap = '/reserved-memory",f"put('-tu',dt,'/','samsung,server-seconds','{cap}')\nheap = '/reserved-memory")
if case=='invalid-cap':
    fixture=fixture.replace("'samsung,server-seconds','"+cap+"'", "'samsung,server-seconds','21601'")
source=source.replace("positive = {","positive = {'cooled','minimum','sustained','invalid-cap',")
source=source.replace("if case in REFUSED or case in POWER_REFUSED:", "if case in REFUSED or case in POWER_REFUSED or case=='invalid-cap':")
source=source.replace("('expire','steady','adc-hot'", "('cooled','sustained','minimum','expire','steady','adc-hot'")
source=source.replace("if case=='steady':", "if case in ('steady','cooled'):")
source=source.replace('3552',cap)
if case=='blind':
    source=source.replace("if case!='blind':", """if case=='blind':
            script += 'panel still-lit\\nrefuse panel admit\\nrefuse heartbeat\\n'
        if case!='blind':""")
if case=='ssh':
    source=source.replace("script += 'memlat 0 64", """script += 's20-health hourly; labctl export | wc -c; labctl status; echo HEALTH_OK\\n'
        script += 'memlat 0 64""")
if case=='lan':
    # PC enrolls an independent home key on channel 1. A second /24 peer
    # tests login and export before and after removal on the private cable.
    fixture=fixture.replace('htons(id==2 ? 8081 : 2222)','htons(2222)')
    start=fixture.index('        server.sin_port=htons(id==3')
    fixture=fixture[:start]+fixture[fixture.index('    }\n    REQUIRE(connect(s,',start):]
    fixture=fixture.replace("f'ip addr add {server}/24 dev wlan0; ip link set wlan0 up; echo VM_LAN_READY'",
        """f'ip link set wlan0 up; export ip={server} interface=wlan0 mask=24 subnet={r.ipaddress.IPv4Network((pc,24),strict=False).netmask} '
               f'router={host} serverid={host} lease=86400; /bin/lease bound; /bin/lease renew; '
               'if lease=119 /bin/lease renew; then exit 1; fi; test -f /run/lease.stop; '
               '/bin/lease bound; test ! -f /run/lease.stop; echo VM_LAN_READY'""")
    # The private VM has no radio. Put an independent local channel on its WLAN fixture.
    start=fixture.index("    script='id -u;")
    fixture=fixture[:start]+"""    from home import exercise_home
    exercise_home(o,d)
""" +fixture[fixture.index('@contextlib.contextmanager'):]
    fixture=fixture.replace("assert (o/'ssh.out').read_bytes().startswith", "assert (o/'home.ok').exists() or (o/'ssh.out').read_bytes().startswith")
source=source.replace("fixture = (base/'fixture.py').read_text()", 'fixture = '+repr(fixture))
if cap=='21600' and case=='steady':
    source=source.replace("'4','210'","'4','1200'").replace('timeout=218','timeout=1208')
try:
    exec(compile(source,str(tests/'guest.py'),'exec'),dict(__file__=str(tests/'guest.py'),__name__='__main__'))
except SystemExit as e:
    if e.code not in (0,None):
        raise
log=p/('vm-'+case)
raw=(log/'console.log').read_bytes()
if case in ('ssh','lan','radio','absent','unit','wifi-fail'):
    if case=='ssh':
        assert b'HEALTH_OK' in (log/'ssh.out').read_bytes()
    sys.exit(0)
stamp,cause,due=re.findall(rb'\[\s*([\d.]+)\] Y2Q return cause=(.) due=(\d+)',raw)[0]
end=float(stamp)
print('seconds',end,'cause',cause.decode(),'due',int(due))
if case in ('steady','cooled','minimum','sustained','expire'):
    assert int(due)==int(cap)
    assert b'Y2Q shadow dpu_quiet=1' in raw and b'verdict=unknown human=dark' in raw
    if case=='expire':
        assert 570<=end<581
    else:
        target={'minimum':560,'sustained':620}.get(case,int(cap))
        assert target<=end<target+1
        if case!='steady':
            assert b'Y2Q_LIMIT domain=0 level=' in raw
        if case in ('minimum','sustained'):
            assert b'check=cooling' in raw
elif case=='blind':
    assert b'verdict=unknown human=lit' in raw and int(due)==552 and b'Y2Q extended' not in raw
elif case=='invalid-cap':
    assert b'invalid seconds=21601' in raw and b'extension=duration' in raw and int(due)==552
elif case in ('p-changed','p-readback'):
    assert cause==b'B' and end<60
elif case in ('normal','freeze','crash','noadmit','soc-high','cell-high'):
    assert int(due)==552 and 552<=end<553 and b'Y2Q extended' not in raw
