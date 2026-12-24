"""CT3 keeps the only real lease. Neither private peer may reach local services."""
from ipaddress import IPv4Address
import re

def wire(rows,put,inner,edit):
    # CT3's outer RAM image intentionally used files-only host lookup.
    # DNS replies reach only the separate routed peer through forward rules.
    edit('etc/nsswitch.conf','hosts: files\n','hosts: files dns\n')
    net=rows['etc/ct-net'][0].decode()
    fields=dict(line.split('=') for line in net.splitlines())
    # Adjacent private /30 in the CT1 reserved range, disjoint from USB and LAN.
    host=int(IPv4Address(fields['outside']))^4
    peer=IPv4Address(host+1)
    put('etc/ct-net',net+f'testgw={IPv4Address(host)}\ntestip={peer}\n')
    inner('etc/lab-peer',str(peer)+'\n',0o600)
    rules=rows['usr/bin/net'][0].decode()
    dest=re.search(r'  iifname "cth" ip daddr (\{[^}]+\}) drop',rules)[1]
    extra='''  iifname "testh" ip saddr != $testip drop
  iifname "testh" oifname "cth" ip daddr $inside tcp dport { 2223, 18080 } accept
  iifname "cth" oifname "testh" ip daddr $testip ct state established,related accept
  iifname "wlan0" oifname "testh" ip daddr $testip ct state established,related accept
  iifname "testh" oifname "wlan0" ip daddr $resolver udp dport 53 accept
  iifname "testh" oifname "wlan0" ip daddr $resolver tcp dport 53 accept
  iifname "testh" ip daddr PRIVATE drop
  iifname "testh" oifname "wlan0" udp dport 123 accept
'''.replace('PRIVATE',dest)
    edit('usr/bin/net','  iifname "cth" oifname "wlan0" ct state',extra+'  iifname "cth" oifname "wlan0" ct state')
    edit('usr/bin/net','  iifname "cth" drop','  iifname "cth" drop\n  iifname "testh" drop')
    edit('usr/bin/net','  oifname "wlan0" ip saddr $inside masquerade',
         '  oifname "wlan0" ip saddr { $inside, $testip } masquerade')
    edit('usr/bin/net','>/ct/etc/resolv.conf','>/ct/etc/resolv.conf\n    echo "nameserver $resolver" >/etc/resolv.conf')
