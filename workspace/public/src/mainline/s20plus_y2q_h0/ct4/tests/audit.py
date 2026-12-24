"""Reuse CT3's pair, kernel, firmware, identity, trust store and slot audit."""
from pathlib import Path
import sys

ct3_tests=Path(__file__).resolve().parents[2]/'ct3/tests'
sys.path.insert(0,str(ct3_tests))
audit=(ct3_tests/'audit.py').read_text()
def edit(a,b):
    global audit
    assert audit.count(a)==1,a
    audit=audit.replace(a,b)

edit("code=(ct1/'tests/audit.py').read_text()", """code=(ct1/'tests/audit.py').read_text().replace("(src/'inside')", "(src.parent/'ct3/inside')")""")
sys.path.insert(0,str(Path(__file__).resolve().parents[4]))
from scripts.lab.build_inputs import resolve
edit("old=d.parent/'s20plus-y2q-ct2-20261224'", "old=resolve('s20-ct3')")
edit('ct2.zst','ct3.zst')
edit("assert rows['seed/ct-step'][0]==(src/'ct-step').read_bytes()",
     "assert rows['seed/ct-step']==prev['seed/ct-step']")
edit("('keeper','usr/bin/lease'","('seed/inside','usr/bin/lease'")
edit("for unit in ('honey-app','honey-proxy','systemd-journald'):", "for unit in ('honey-proxy','systemd-journald'):")
edit("(src/name).read_bytes()","(src.parent/'ct3'/name).read_bytes()")
i=audit.index("assert rows['usr/bin/net'][0]==prev")
j=audit.index("certdir=",i)
audit=audit[:i]+"""assert rows['keeper'][0]==(d/'keeper').read_bytes()
assert rows['seed/etc/lab-peer'][0]!=rows['etc/lan-pc'][0]
assert rows['etc/nsswitch.conf'][0].count(b'hosts: files dns')==1
assert rows['nettime.py'][0]==(src/'shared/nettime.py').read_bytes()
assert rows['seed/banner.py'][0]==(src/'shared/banner.py').read_bytes()
assert rows['seed/etc/systemd/journald.conf'][0]==(src/'shared/journald.conf').read_bytes()
assert rows['seed/opt/honeydispatch/retention.py'][0]==(src/'shared/retention.py').read_bytes()
assert rows['usr/bin/ct1-read'][0]==(src/'ct1-read').read_bytes()
assert b'ack ' not in rows['usr/bin/ct1-read'][0]
assert rows['etc/test-known'][0]==(d/'keys/ct-known').read_bytes()
assert (d/'ct1-client').read_bytes()==(src/'client.py').read_bytes()
rules=rows['usr/bin/net'][0]
assert rules.count(b' dnat to ')==2 and rules.count(b'udp dport 123 accept')==1
assert b'policy drop;' in rules and b'iifname "testh" drop' in rules
assert not any(k in rows for k in ('ntp-stub','tls-server','mirror.key','mirror.pem','seed/fixture','timing','seed/pressure.py','operator','no-time'))
""" +audit[j:]
edit('CT3 pinned kernels','CT4 pinned kernels')
exec(compile(audit,str(ct3_tests/'audit.py'),'exec'))
