"""Render the same RAM nft rules for the synthetic LAN and the sealed binding."""
from ipaddress import IPv4Network
from service_vm import home, require

DISK_IF = 's7net'
NAT = ('nf_nat', 'nft_chain_nat', 'nft_nat', 'nft_masq')
RESCUE = 2223
SSH = 2222


def addresses(original):
    station, gateway, lan = home(original)
    # A routed, point-to-point segment. Never bridge the actual STA.
    net = IPv4Network((int(lan.network_address) ^ 256, 24))
    require(net.is_private and not net.overlaps(lan), 'private routed subnet')
    return station, gateway, lan, net[1], net[2]


def rules(original, *, fixture=False):
    station, gateway, lan, _, guest = addresses(original)
    # Explicit LAN resolver. The VM uses a separate mirror DNS peer.
    resolver=station if fixture else gateway
    from ipaddress import ip_network
    local=', '.join(str(ip_network((first<<24 | second<<16,bits)))
                    for first,second,bits in ((0,0,8),(10,0,8),(100,64,10),(127,0,8),
                       (169,254,16),(172,16,12),(192,168,16),(198,18,15),(224,0,3)))
    fw = []
    for line in original.splitlines():
        if 'wlan0' in line and '2222' in line:
            if '18080' not in line:
                continue
            line = line.replace('2222, ', f'{RESCUE}, ')
        fw.append(line)
        # The only new RAM egress is root DNS to the leased resolver
        # and client-mode CT4 time. Replies must match a prior flow.
        if 'type filter hook input ' in line:
            fw.extend([f'        iifname "wlan0" ip saddr {gateway} {proto} sport 53 ct direction reply ct state established counter accept'
                       for proto in ('udp','tcp')])
            fw.append('        iifname "wlan0" meta nfproto ipv4 udp sport 123 ct direction reply ct state established counter accept')
        if 'type filter hook output ' in line:
            fw.extend([f'        oifname "wlan0" meta skuid 0 ip daddr {gateway} {proto} dport 53 counter accept'
                       for proto in ('udp','tcp')])
            fw.append('        oifname "wlan0" meta skuid 0 meta nfproto ipv4 udp dport 123 counter accept')
    text = '\n'.join(fw)+'\n'
    require('wlan0" ip saddr '+str(station)+' tcp dport { 2223,' in text,'station-only rescue')
    hook = '        type filter hook forward priority filter; policy drop;'
    require(text.count(hook)==1,'forward chain')
    return text.replace(hook,hook+f'''
        iifname "{DISK_IF}" ip saddr != {guest} counter drop
        iifname "{DISK_IF}" oifname "wlan0" ip saddr {guest} ct state {{ established, related }} counter accept
        iifname "{DISK_IF}" oifname "wlan0" ip saddr {guest} ct state new ct count over 64 counter drop
        iifname "{DISK_IF}" oifname "wlan0" ip saddr {guest} ip daddr {resolver} udp dport 53 counter accept
        iifname "{DISK_IF}" oifname "wlan0" ip saddr {guest} ip daddr {resolver} tcp dport 53 counter accept
        iifname "{DISK_IF}" ip daddr {{ {local} }} counter drop
        iifname "{DISK_IF}" oifname "wlan0" ip saddr {guest} ct state new counter accept
        iifname "wlan0" oifname "{DISK_IF}" ip daddr {guest} ct state {{ established, related }} counter accept
        iifname "wlan0" oifname "{DISK_IF}" ip saddr {lan} ip saddr != {gateway} ip daddr {guest} ct status dnat tcp dport {SSH} ct state new meter ssh_clients {{ ip saddr timeout 1m limit rate 12/minute burst 4 packets }} counter accept
    }}
    chain disk_in {{
        type nat hook prerouting priority dstnat; policy accept;
        iifname "wlan0" ip saddr {lan} ip saddr != {gateway} ip daddr {lan} tcp dport {SSH} dnat ip to {guest}
    }}
    chain disk_out {{
        type nat hook postrouting priority srcnat; policy accept;
        oifname "wlan0" ip saddr {guest} masquerade''').encode()
