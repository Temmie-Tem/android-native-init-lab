"""H0 only. Test the installed PID1 on a virtual disk and the original authenticated socket."""
import argparse
import gzip
import hashlib
import hmac
import ipaddress
import json
import os
from pathlib import Path
import secrets
import socket
import struct
import subprocess
import sys
import time
import uuid

from build import HERE, ROOT, build
sys.path.insert(0, str(HERE.parent / 's22plus_ufs_link_h0'))
import link_initramfs as runtime
import link_wire as wire
from post_wire import decode, return_nonce
import download_ram
import debian_ram
from dwell_vm import exact

OUTPUT = ROOT / 'workspace/private/outputs'
KERNEL = OUTPUT / 's22plus-ufs-route-h0-20261127-1/transport-build-floor/kernel-build/arch/arm64/boot/Image'
TREE = OUTPUT / 's22plus-root-delta-h0-20261202-1/delivery-v22-current/init/tree'
VIRTIO = OUTPUT / 's22plus-mainline-debian-root-5a-h0-20261201-1/virtio/virtio_blk.ko'
QEMU = ROOT / 'workspace/private/tools/qemu-arm64-10.2.1/root'


def sha(data):
    return hashlib.sha256(data).digest()


def prepare(out, *, physical_marker=False, handset=None, disk=None, case=None, virtio=VIRTIO, lan_plan=None):
    build(out / 'components', model=not physical_marker, network=bool(lan_plan))
    key = secrets.token_bytes(32)
    identity = sha(b'S22PLUS-H0-VIRTIO-ONLY' + key)
    net = json.loads((OUTPUT / 's22plus-mainline-ml028-rc-ssh-cycle-h0-20261105-1/network.json').read_bytes())
    for name, fragment in [('device_mac', identity[:5]), ('host_mac', identity[5:10])]:
        net[name] = '02:' + ':'.join(format(value, '02x') for value in fragment)
    net.update(serial='h0-only',udc='unused')
    seal = ['#define CANARY_PORT 47649']
    for name, data in [('id', identity), ('key', key)]:
        seal.append('static const unsigned char canary_' + name + '[]={' + ','.join(map(str, data)) + '};')
    for name, value in net.items():
        seal.append('static const char canary_' + name + '[]=' + json.dumps(value) + ';')
    (out / 'seal.h').write_text('\n'.join(seal))
    (out / 'key.bin').write_bytes(key)
    # Exercise the ordinary same-boot witness floor and physical return protocol.
    # Substitute only the target-specific USB/PMIC and module/media backend.
    source = runtime.observer_source()
    dwell = runtime.dwell_header()
    anchor = '#ifdef ML030_G0Q_MODULE\n    return ml030_module_result(fd, witness);'
    if dwell.count(anchor) != 1 or source.count('#include "dwell.h"') != 1:
        raise ValueError('observer dispatch changed')
    dwell = dwell.replace(anchor, '#ifdef CANARY_H0_VM\n    return vm_handoff_exchange(fd, witness);\n#elif defined(ML030_G0Q_MODULE)\n    return ml030_module_result(fd, witness);')
    (out / 'observer.c').write_text(source.replace('#include "dwell.h"', '#include "vm_backend.h"\n' + dwell))
    exe = out / 'observer'
    flags = ['-DG0Q_AUTOMATIC_RECOVERY']
    if handset:
        from single_mount_vm import prepare as single_mount_observer
        module = single_mount_observer(out, handset, disk, case, virtio=virtio)
        flags = ['-DML030_G0Q_MODULE', *['-D'+d for d in runtime.report_modes.defines(22, observer=True)]]
    if lan_plan:
        flags.append('-DG0Q_INSTALLED_NETWORK')
    subprocess.run(['aarch64-linux-gnu-gcc', '-O2', '-static', '-s', '-DCANARY_H0_VM',
                    '-DCANARY_DEBIAN_RAM', '-DCANARY_DOWNLOAD_RAM', *flags,
                    '-I', HERE, '-I', runtime.HERE, '-I', runtime.CANARY, out / 'observer.c', '-o', exe], check=True)
    files = {name: (TREE / name).read_bytes() for name in debian_ram.MEMBERS}
    if any(sha(data).hex() != debian_ram.MEMBERS[name][1] for name, data in files.items()):
        raise ValueError('signed Debian member differs')
    helpers = {f'handoff/{name}': (out / 'components' / name).read_bytes() for name in
               ('coordinator', 'root_admission', 'exec_view', 'pid1_transition', 'witness')}
    module_path = 'usr/lib/g0q_ml030.ko' if handset else 'disk.ko'
    helpers[module_path] = module if handset else VIRTIO.read_bytes()
    spec = (debian_ram.MEMBERS | dict.fromkeys(helpers), debian_ram.INITTAB,
            (*debian_ram.DIRS, 'handoff', 'newroot'), debian_ram.LINKS, {'etc/inittab': 0o644, module_path: 0o400})
    files.update(helpers)
    files.update({debian_ram.OBSERVER: exe.read_bytes(), 'etc/inittab': debian_ram.INITTAB})
    if lan_plan:
        sys.path.insert(0,str(HERE.parent/'s22plus_installed_network_h0'))
        import payload
        extra, modes=payload.build(out/'lan',peer=str(ipaddress.IPv4Interface(lan_plan['host']).ip),model=True)
        spec=payload.extend(spec,files,extra,modes)
    image = out / 'fixture.cpio.gz'
    image.write_bytes(gzip.compress(debian_ram.pack(files, True, specification=spec), mtime=0))
    return image, key, identity, net


def exercise(disk, out, case, *, handset=None, station_virtio=None, lan_plan=None):
    disk, out = disk.resolve(), out.resolve()
    if not (disk.is_relative_to(OUTPUT) and disk.is_file() and out.is_relative_to(OUTPUT)):
        raise ValueError('private VM fixture and output directory required')
    if case == 'wrong-board' and not handset:
        raise ValueError('wrong-board test requires the actual handset module')
    kernel = KERNEL
    expected_kernel = '5139aab548d194bc078f1cfdcff5f8273eb7613a674c7e6f0ba6ae42d15c42a5'
    if station_virtio:
        if not handset or not station_virtio.resolve().is_relative_to(OUTPUT):
            raise ValueError('station-kernel comparison needs a private virtio fixture and handset observer')
        kernel = ROOT/'workspace/private/analysis/s22plus-wifi-20261129/followup/station-pool-reserve/build/extracted/Image'
        expected_kernel = '14f7d7588bcdd3cc35554d7d081ee08b2274f82679131296156e5684a7521b9c'
    if sha(kernel.read_bytes()).hex() != expected_kernel:
        raise ValueError('selected VM kernel changed')
    out.mkdir(mode=0o700, exist_ok=False)
    image, key, identity, net = prepare(out, physical_marker=(case == 'foreign-marker'), handset=handset,
                                        disk=disk, case=case, virtio=station_virtio or VIRTIO,lan_plan=lan_plan)
    loopback = str(ipaddress.IPv4Address(socket.INADDR_LOOPBACK))
    with socket.socket() as reservation:
        reservation.bind((loopback, 0))
        port = reservation.getsockname()[1]
    prefix = ipaddress.IPv4Interface(net['device_ip'] + '/' + net['netmask']).network
    log = out / 'serial.log'
    cmd = [QEMU/'usr/bin/qemu-system-aarch64', '-machine', 'virt,gic-version=3', '-cpu', 'cortex-a76',
           '-m', '512', '-smp', '1', '-no-reboot', '-display', 'none', '-monitor', 'none',
           '-serial', 'file:' + str(log), '-kernel', kernel, '-initrd', image,
           '-netdev', f'user,id=n,restrict=on,net={prefix},host={net["host_ip"]},dhcpstart={net["device_ip"]},hostfwd=tcp:{loopback}:{port}-:47649',
           '-device', 'virtio-net-device,netdev=n', '-drive', f'if=none,id=d,file={disk},format=raw,readonly=on',
           '-device', 'virtio-blk-device,drive=d,logical_block_size=4096,physical_block_size=4096']
    if lan_plan:
        # In the isolated VM namespace, a second adapter is the LAN. The
        # original TCP witness and recovery remain on the first adapter.
        index=cmd.index('-netdev')
        cmd[index:index]=['-netdev','tap,id=lan,ifname='+lan_plan['interface']+',script=no,downscript=no',
                          '-device','virtio-net-device,netdev=lan']
    (out/'command.json').write_text(json.dumps(list(map(str, cmd))))
    with (out/'stderr').open('xb') as stderr:
        proc = subprocess.Popen(cmd, env=os.environ | {'LD_LIBRARY_PATH':str(QEMU/'usr/lib/x86_64-linux-gnu')},
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=stderr)
        try:
            start = time.monotonic()
            while not log.exists() or b'G0Q_RAM_OBSERVER_READY' not in log.read_bytes():
                if proc.poll() is not None or time.monotonic() - start > 45:
                    raise RuntimeError('VM initial observer unavailable')
                time.sleep(0.1)
            with socket.create_connection((loopback,port), timeout=12) as client:
                client.settimeout(135)
                def receive(name, size):
                    data = exact(client,size)
                    (out/name).write_bytes(data)
                    return data
                n0, n1 = secrets.token_bytes(32), secrets.token_bytes(32)
                body = b'G0QNRQ1\0' + n0
                client.sendall(body + wire.tag(key, identity, 0, body))
                base = receive('base.bin',384)
                assert base[:72] == b'G0QNRS1\0' + identity + n0 and hmac.compare_digest(base[352:],wire.tag(key,identity,1,base[:352]))
                size = struct.unpack_from('<I', base, 248)[0]
                assert 40 <= size <= (2 << 20) and sha(receive('fdt.bin',size)) == base[88:120]
                assert base[120:152].hex() == debian_ram.MEMBERS['usr/sbin/init'][1]
                assert base[288:320] == sha((out/'observer').read_bytes()) and base[320:352] == sha(debian_ram.INITTAB)
                boot = base[72:88]
                t0 = struct.unpack_from('<Q', base, 216)[0]
                wire.recovery_arm(receive('arm.bin',168),key,identity,n0,n0,boot)
                time.sleep(max(0,61-t0/1000))
                def frame(magic, kind, t1):
                    return wire.frame(magic,kind,key,identity,n0,n1,boot,t0,t1,floor_ms=60000)
                client.sendall(frame(b'G030ASK1',16,0))
                wire.recovery_arm(receive('late-arm.bin',168),key,identity,n0,n1,boot,late=True)
                wit = receive('late.bin',168)
                t1 = wire.witness(wit,key,identity,n0,n1,boot,t0,floor_ms=60000)
                client.sendall(frame(b'G030GO01',18,t1))
                if handset:
                    from single_mount_intake import BootWitness, derive
                    module = receive('module.bin', wire.result_size(22))
                    raw = receive('post.bin', 216)
                    facts = derive(module, raw, wit, key, identity, BootWitness(n0,n1,boot,t0))
                    assert facts['installed_pid1'] == (case == 'normal')
                    if case == 'wrong-board':
                        assert facts['load_errno'] == 19 and facts['post_errno'] == 19
                    else:
                        assert facts['load_errno'] == facts['read_errno'] == 0
                    digest, proof, t2 = facts['control_nonce'], facts['installed_pid1'], facts['post_uptime_ms']
                else:
                    module = receive('vm-media.bin',168)
                    assert module[:8] == b'G0QVMFS1' and module[8:136] == wit[8:136]
                    assert hmac.compare_digest(module[136:],wire.tag(key,identity,31,module[:136]))
                    raw = receive('post.bin',216)
                    facts = decode(raw,wit,key,identity,vm=True)
                    assert raw[:8] == b'G0QH0PID' and raw[8:136] == wit[8:136] and hmac.compare_digest(raw[184:],wire.tag(key,identity,30,raw[:184]))
                    t2, error, proof, dev, root_ino, init_ino, flags = struct.unpack_from('<QIIQQQQ',raw,136)
                    assert t1 < t2 < 510000
                    expected = case == 'normal'
                    if expected:
                        assert (error,proof,flags) == (0,1,15) and dev and root_ino == 2 and init_ino > 2
                    else:
                        assert error and not any((proof,dev,root_ino,init_ino,flags))
                    assert facts['installed_pid1'] == expected
                    digest = return_nonce(module,raw)
                if lan_plan:
                    import lan
                    netraw=receive('network.bin',lan.SIZE)
                    facts=lan.decode(module,raw,netraw,wit,key,identity,BootWitness(n0,n1,boot,t0))
                    plan=dict(lan_plan,ifindex=socket.if_nametoindex(lan_plan['interface']),known=str(lan_plan.get('test_known',out/'lan/known')),client=str(out/'lan/client'),usb_network=str(prefix))
                    sys.path.insert(0,str(ROOT/'workspace/public/src/scripts/revalidation'))
                    sys.path.insert(0,str(ROOT/'workspace/public/src'))
                    from s22plus_installed_lan_observation_v1 import observe, outcome
                    from s22plus_native_records_v3 import clock, publish, pin
                    folder=out/'lan-captures';folder.mkdir(mode=0o700)
                    publish(folder/'link-complete.json',dict(finished_ns=clock(),fixture='isolated-LAN'))
                    manifest=dict(lan_plan=plan,lan_files={k:pin(Path(plan[k])) for k in ('known','client')})
                    limit=clock()+25_000_000_000
                    observe(folder,facts,manifest,limit,lambda: None)
                    ssh_proved=outcome(folder,facts,manifest,limit)
                    digest=facts['control_nonce']
                control = download_ram.control(key,identity,digest,str(uuid.UUID(bytes=boot)))
                client.sendall(control)
                download_ram.verify_ack(receive('return.bin',120),key,identity,digest,str(uuid.UUID(bytes=boot)))
                client.shutdown(socket.SHUT_WR)
                assert client.recv(1) == b''
            assert proc.wait(20) == 0
            result = dict(case=case, signed_post_pid1=bool(proof), authenticated_return=True, vm_exited=True,
                          late_ms=t1, post_ms=t2, media_readonly=True, physical_device_actions=0)
            if lan_plan:
                result.update(gateway=facts['wifi_ok'],ssh_ready=facts['listening'],net_errno=facts['net_errno'],
                              installed_lan_ssh=ssh_proved)
            (out/'result.json').write_text(json.dumps(result, indent=2)+'\n')
            print(json.dumps(result), flush=True)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()


if __name__ == '__main__':
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('disk', type=Path)
    cli.add_argument('out', type=Path)
    cli.add_argument('--case', choices=('normal','foreign-marker','changed-tree','wrong-board'), required=True)
    cli.add_argument('--single-mount-handset', type=Path)
    cli.add_argument('--station-virtio', type=Path, help='test the gateway-proven station kernel with this VM-only driver')
    args = cli.parse_args()
    exercise(args.disk,args.out,args.case,handset=args.single_mount_handset,station_virtio=args.station_virtio)
