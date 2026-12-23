"""Assemble only private IYC2 radio assets and the arm64 station tool closure."""
from pathlib import Path
import re,subprocess as sp,hashlib,os
here=Path(__file__).resolve().parent
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def assets(d,h,j):
    c=d/'candidate'
    root=h/'followup/debian-wifi/tree/usr'
    libs=root/'lib/aarch64-linux-gnu'
    rows=['dir /lib/firmware 0755 0 0','dir /lib/firmware/brcm 0755 0 0']
    def add(path,file,mode):
        rows.append(f'file /{path} {file} {mode} 0 0')
    fw=['bcmdhd_sta.bin_b1','nvram.txt_CS01_semco_b1','bcmdhd_clm.blob']
    hashes=re.findall(r'"([0-9a-f]{64})"',(here.parent/'brcmfmac-4375b1.patch').read_text())
    for file,ext,digest in zip(fw,['.bin','.samsung,y2q-CS01_semco_b1.txt','.clm_blob'],hashes[:3],strict=True):
        assert sha(j/file)==digest
        add('lib/firmware/brcm/brcmfmac4375-pcie'+ext,j/file,'0600')
    reg=h/'vm-root/lib/firmware/regulatory.db'
    assert sha(reg)=='2fb33ca0074db573e05ef7dd50bb45b63c0ff98b7e852e1105ebad536fae8e6b'
    add('lib/firmware/regulatory.db',reg,'0600')
    tools=['iw','wpa_supplicant','wpa_cli']
    queue=[root/'sbin'/name for name in tools]
    seen=set()
    while queue:
        f=queue.pop()
        if f.name in seen:continue
        seen.add(f.name)
        assert f.resolve().is_relative_to(root) and f.read_bytes()[:5]==b'\x7fELF\x02'
        info=sp.check_output(['aarch64-linux-gnu-readelf','-dW',f],text=True)
        queue.extend(libs/n for n in re.findall(r'NEEDED.*?\[(.*?)\]',info))
        if f.name in tools:
            add('bin/'+f.name,f,'0700')
        elif not (c/'ramfs/lib'/f.name).exists():
            add('lib/'+f.name,f.resolve(),'0755')
        else:
            assert sha(f)==sha(c/'ramfs/lib'/f.name)
    for name in 'awk sed timeout ip ping sleep mkdir chmod udhcpc kill tail tr cut mv rm touch'.split():
        rows.append(f'slink /bin/{name} busybox 0777 0 0')
    return rows

def station_profile(d,h):
    # The S22+ resident source is read by path only. Narrow mixed AKMs to WPA2.
    src=h/'station-profile/g0q.conf'
    assert not src.is_symlink() and src.stat().st_mode & 0o777 == 0o600
    data=src.read_bytes()
    assert data.count(b'network={')==1 and b'\0' not in data
    def one(k):
        v,=re.findall(rb'(?m)^[ \t]*'+k+rb'=(.*)$',data)
        return v.strip()
    assert b'WPA-PSK' in one(b'key_mgmt').split() and one(b'proto')==b'RSN'
    ssid,psk=one(b'ssid'),one(b'psk')
    assert re.fullmatch(rb'("[^"\r\n]{1,32}"|(?:[0-9A-Fa-f]{2}){1,32})',ssid)
    assert re.fullmatch(rb'("[^"\r\n]{8,63}"|[0-9A-Fa-f]{64})',psk)
    out=d/'candidate/ramfs/station.conf'
    with out.open('xb') as f:
        os.fchmod(f.fileno(),0o600)
        f.write(b'ctrl_interface=/run/wpa_supplicant\ncountry=KR\nupdate_config=0\np2p_disabled=1\n'
                b'network={\nssid='+ssid+b'\npsk='+psk+b'\nproto=RSN\nkey_mgmt=WPA-PSK\npairwise=CCMP\n}\n')
    return f'file /etc/station.conf {out} 0600 0 0'

def station_pc(d):
    """Use only the PC field of the operator's private home LAN plan."""
    import ipaddress,json
    plan=Path((d/'pc-source').read_text()).resolve(strict=True)
    host=ipaddress.IPv4Interface(json.loads(plan.read_bytes())['lan_plan']['host'])
    assert host.ip.is_private and not host.ip.is_loopback and not host.ip.is_link_local
    assert host.ip not in (host.network.broadcast_address,host.network.network_address)
    out=d/'candidate/ramfs/station.pc'
    with out.open('xb') as f:
        os.fchmod(f.fileno(),0o600)
        f.write(str(host.ip).encode())
    return f'file /etc/station.pc {out} 0600 0 0'
