"""Repeat the same-boot LAN comparison in a fresh, host-isolated TAP network."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'s22plus_root_handoff_h0'))
from vm_trial import OUTPUT, exercise


def run(build, out, wrong_key):
    if os.stat('/proc/self/ns/net').st_ino==os.stat('/proc/1/ns/net').st_ino:
        raise RuntimeError('a new VM network namespace is required')
    iface='lablan0'
    for args in (['link','set','lo','up'],['tuntap','add','dev',iface,'mode','tap'],
                 ['addr','add','192.168.73.1/24','dev',iface],['link','set',iface,'up']):
        subprocess.run(['ip',*args],check=True)
    plan=dict(interface=iface,host='192.168.73.1/24')
    if wrong_key:plan['test_known']=str(wrong_key.resolve(strict=True))
    with (out.parent/(out.name+'-dhcp.log')).open('xb') as log:
        dhcp=subprocess.Popen(['dnsmasq','--no-daemon','--port=0','--no-hosts','--no-resolv',
            '--interface='+iface,'--bind-interfaces','--user=root','--log-facility=-',
            '--dhcp-range=192.168.73.10,192.168.73.10,255.255.255.0,2m','--dhcp-option=3,192.168.73.1',
            '--dhcp-leasefile='+str(out.parent/(out.name+'-leases'))],
            stdin=subprocess.DEVNULL,stdout=log,stderr=log)
        try:
            exercise(OUTPUT/'s22plus-installed-sysv-handoff-h0-20261202-1/modeled.ext4',out,'normal',handset=build,
                     station_virtio=OUTPUT/'s22plus-single-mount-h0-20261202-1/station-virtio/virtio_blk.ko',
                     lan_plan=plan)
        finally:
            dhcp.terminate();dhcp.wait(5)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('build',type=Path);parser.add_argument('out',type=Path)
    parser.add_argument('--wrong-key',type=Path,help='use a different VM known-hosts file')
    parser.add_argument('--inside',action='store_true',help=argparse.SUPPRESS)
    args=parser.parse_args()
    if args.inside:
        os.umask(0o077)
        out=args.out.resolve();build=args.build.resolve(strict=True)
        if not all(p.is_relative_to(OUTPUT) for p in (build,out)) or out.exists():
            raise ValueError('private candidate and new VM output required')
        run(build,out,args.wrong_key)
    else:
        subprocess.run(['unshare','-Urn',sys.executable,__file__,*sys.argv[1:],'--inside'],check=True)
