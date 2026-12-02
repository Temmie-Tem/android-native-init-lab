"""Repeat the same-boot LAN comparison in a fresh, host-isolated TAP network."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'s22plus_root_handoff_h0'))
from vm_trial import BASE1_QEMU_SHA256, OUTPUT, QEMU, exercise, sha


_UNREAD = object()


def init_netns_ino():
    """PID 1's netns inode, or None when this user cannot read it (unprivileged user namespace)."""
    try:
        return os.stat('/proc/1/ns/net').st_ino
    except PermissionError:
        return None


def require_fresh_netns(host_ino, links=None, init_ino=_UNREAD):
    """Refuse unless this process left the launcher's netns and the new one holds only a down lo.

    The launcher's inode is always compared. PID 1's netns is compared too whenever it is readable;
    /sys/class/net keeps showing the host's links in an unprivileged netns, so `ip -o link` is used.
    """
    own=os.stat('/proc/self/ns/net').st_ino
    if type(host_ino) is not int or host_ino<=0 or own==host_ino:
        raise RuntimeError('a new VM network namespace is required')
    if init_ino is _UNREAD:
        init_ino=init_netns_ino()
    if init_ino is not None and own==init_ino:
        raise RuntimeError('a new VM network namespace is required')
    if links is None:
        links=subprocess.check_output(['ip','-o','link'],text=True)
    rows=[line.split(':',2) for line in links.splitlines() if line.strip()]
    names=sorted(row[1].strip().split('@')[0] for row in rows)
    if names!=['lo']:
        raise RuntimeError('the new VM network namespace must contain only lo')
    flags=rows[0][2].split('<',1)[1].split('>',1)[0].split(',')
    if 'UP' in flags:
        raise RuntimeError('lo must still be down in the new VM network namespace')


def run(build, out, wrong_key, *, base_v1=False, wifi_failure=False, case='normal', lease='192.168.73.10',
        host_ino=None, sshd_loglevel=None, peer_case=None, run_prefill=False, vcpus=None, withhold_commit=False):
    require_fresh_netns(host_ino)
    iface='lablan0'
    for args in (['link','set','lo','up'],['tuntap','add','dev',iface,'mode','tap'],
                 ['addr','add','192.168.73.1/24','dev',iface],['link','set',iface,'up']):
        subprocess.run(['ip',*args],check=True)
    plan=dict(interface=iface,host='192.168.73.1/24')
    usb_plan=None
    if base_v1:
        net=json.loads((OUTPUT/'s22plus-mainline-ml028-rc-ssh-cycle-h0-20261105-1/network.json').read_bytes())
        from ipaddress import IPv4Interface
        usb=IPv4Interface(net['host_ip']+'/'+net['netmask'])
        usb_plan=dict(interface='labusb0')
        for args in (['tuntap','add','dev','labusb0','mode','tap'],['addr','add',str(usb),'dev','labusb0'],
                     ['link','set','labusb0','up']):
            subprocess.run(['ip',*args],check=True)
    if wrong_key:plan['test_known']=str(wrong_key.resolve(strict=True))
    with (out.parent/(out.name+'-dhcp.log')).open('xb') as log:
        dhcp=subprocess.Popen(['dnsmasq','--no-daemon','--port=0','--no-hosts','--no-resolv',
            '--interface='+iface,'--bind-interfaces','--user=root','--log-facility=-',
            f'--dhcp-range={lease},{lease},255.255.255.0,2m','--dhcp-option=3,192.168.73.1',
            '--dhcp-leasefile='+str(out.parent/(out.name+'-leases'))],
            stdin=subprocess.DEVNULL,stdout=log,stderr=log)
        try:
            exercise(OUTPUT/'s22plus-installed-sysv-handoff-h0-20261202-1/modeled.ext4',out,case,handset=build,
                     station_virtio=OUTPUT/'s22plus-single-mount-h0-20261202-1/station-virtio/virtio_blk.ko',
                     lan_plan=plan,usb_plan=usb_plan,wifi_failure=wifi_failure,sshd_loglevel=sshd_loglevel,
                     peer_case=peer_case,run_prefill=run_prefill,vcpus=vcpus,withhold_commit=withhold_commit)
        finally:
            dhcp.terminate();dhcp.wait(5)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('build',type=Path);parser.add_argument('out',type=Path)
    parser.add_argument('--wrong-key',type=Path,help='use a different VM known-hosts file')
    parser.add_argument('--base-v1',action='store_true')
    parser.add_argument('--smp-vcpus',type=int,choices=(1,4,8),help='boot the pinned SMP successor')
    parser.add_argument('--withhold-commit',action='store_true',help='let the SMP reset owner reach its fallback')
    parser.add_argument('--wifi-failure',action='store_true')
    parser.add_argument('--case',choices=('normal','wrong-board','foreign-marker','changed-tree'),default='normal')
    parser.add_argument('--lease',choices=('192.168.73.10','192.168.73.17'),default='192.168.73.10')
    parser.add_argument('--inside',action='store_true',help=argparse.SUPPRESS)
    parser.add_argument('--host-netns-ino',type=int,help=argparse.SUPPRESS)
    parser.add_argument('--sshd-loglevel',choices=('VERBOSE','DEBUG1'),help='VM-only sshd diagnostic log level')
    parser.add_argument('--peer-case',choices=('stray','stalled','no-route'),help='base-v1 LAN peer case before the attempts')
    parser.add_argument('--run-prefill',choices=('blocks','inodes'),help='VM-only: exhaust the installed /run before Wi-Fi')
    args=parser.parse_args()
    if args.base_v1 and sha((QEMU/'usr/bin/qemu-system-aarch64').read_bytes()).hex()!=BASE1_QEMU_SHA256:
        parser.error('the pinned retained qemu-system-aarch64 is required')
    if args.base_v1 and not Path('/dev/net/tun').exists():
        parser.error('two isolated TAP links require /dev/net/tun')
    if (args.peer_case or args.run_prefill) and not args.base_v1:
        parser.error('peer and /run cases require --base-v1')
    if args.wifi_failure and not args.base_v1:
        parser.error('--wifi-failure requires --base-v1')
    if args.smp_vcpus and not args.base_v1:
        parser.error('--smp-vcpus requires --base-v1')
    if args.withhold_commit and (args.smp_vcpus!=8 or args.wifi_failure):
        parser.error('--withhold-commit requires the eight-vCPU normal case')
    if args.inside:
        os.umask(0o077)
        out=args.out.resolve();build=args.build.resolve(strict=True)
        parent=OUTPUT.parent/'smp-out' if args.smp_vcpus else OUTPUT.parent/'base1-out' if args.base_v1 else OUTPUT
        if not all(p.is_relative_to(parent) for p in (build,out)) or out.exists():
            raise ValueError('private candidate and new VM output required')
        run(build,out,args.wrong_key,base_v1=args.base_v1,wifi_failure=args.wifi_failure,case=args.case,lease=args.lease,
            host_ino=args.host_netns_ino,sshd_loglevel=args.sshd_loglevel,peer_case=args.peer_case,
            run_prefill=args.run_prefill,vcpus=args.smp_vcpus,withhold_commit=args.withhold_commit)
    else:
        host_ino=os.stat('/proc/self/ns/net').st_ino
        subprocess.run(['unshare','-Urn',sys.executable,__file__,*sys.argv[1:],'--inside',
                        '--host-netns-ino',str(host_ino)],check=True)
