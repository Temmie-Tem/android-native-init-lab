"""Retain the base pair, loader, geometry and ELF checks. Pin both O1B deltas."""
from pathlib import Path
import ast
import sys

src=Path(__file__).resolve().parents[1]
base=src.parent/'base_v1'
sys.path[:0]=[str(base),str(src.parent/'server')]
from overlay import read
import o1_config

pins,=[ast.literal_eval(n.value) for n in ast.parse((src/'ct1.py').read_text()).body
       if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id=='pins']
test=base/'tests/audit.py'
code=test.read_text().split('times = dict.fromkeys')[0]
for mode in ('board','model'):
    before,=[line for line in code.splitlines() if line.startswith('assert ') and f"obj-{mode}/.config" in line]
    code=code.replace(before,f"""assert r.sha(d/'obj-{mode}/.config')==pins['{mode}']
assert r.sha(d/'o1b-{mode}.config')==o1_config.PINS['s20-o1b']['{mode}']""")
code=code.replace("r.unpack(sp.check_output(['zstd','-dc'],input=rd))","dict(read(sp.check_output(['zstd','-dc'],input=rd)))")
code=code.replace("if sys.argv[2:] == ['static']:", """for key in 'HIGH_RES_TIMERS NO_HZ_IDLE NET_NS IPC_NS USER_NS PID_NS UTS_NS TMPFS UNIX98_PTYS NF_TABLES NFT_NAT NFT_CT NFT_MASQ MEMCG CGROUP_PIDS CFS_BANDWIDTH VETH SECCOMP_FILTER'.split():
    assert 'CONFIG_'+key+'=y' in config,key
assert 'samsung,server-seconds' not in get('-p',board,'/')
assert (d/'duration').read_text().strip()=='552'
assert rows['seed/etc/ssh/host'][0]==(d/'keys/ct-host').read_bytes()!=rows['etc/ssh/host'][0]
assert rows['seed/etc/ssh/host'][1:]==(0o100600,0,0,0)
assert (d/'keys/ct-operator.pub').read_bytes().split()[1] in rows['seed/etc/ssh/lab.pub'][0]
assert (d/'keys/ct-operator').read_bytes() not in b''.join(v[0] for v in rows.values())
assert all(k not in rows for k in ('seed/fixture','vm-setup','vm-pc','vm-peer','operator','lab-host','action','archive'))
assert b'https://deb.debian.org/debian' in rows['seed/etc/apt/sources.list'][0]
assert all(rows['usr/bin/'+name][0]==(src/name).read_bytes() for name in ('supervise','ct1-read'))
assert rows['seed/inside'][0]==(src/'inside').read_bytes()
assert rows['etc/systemd/system/ct1.service'][0]==(src/'ct1.service').read_bytes()
print('CT1 separation, immutable host policy, credentials and payload checks passed')
if sys.argv[2:] == ['static']:""")
exec(compile(code,str(test),'exec'))
print('loader',len(cases),'entered',len(passed),'rejected',len(cases)-len(passed))
