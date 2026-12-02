"""H0 only. Test the installed PID1 on a virtual disk and the original authenticated socket."""
import argparse
import gzip
import hashlib
import hmac
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import shutil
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
# Operator-confirmed retained build (Ubuntu 10.2.1 debs), admitted only through this harness.
BASE1_QEMU_SHA256 = '15d18809121fe6237c9170a5d820cc44196942d1df2df0dad0c5d8cd6154b35e'
SMP_VIRTIO_SHA256 = 'b06d7d0d7c0fbac4f2f4e1e0016017cce7331114972c3249d33bce558af6859e'


def sha(data):
    return hashlib.sha256(data).digest()


def prepare(out, *, physical_marker=False, handset=None, disk=None, case=None, virtio=VIRTIO,
            lan_plan=None, base_v1=False, wifi_failure=False, sshd_loglevel=None, run_prefill=False,
            smp=False):
    build(out / 'components', model=not physical_marker, network=bool(lan_plan), base_v1=base_v1, smp=smp)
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
        module = single_mount_observer(out, handset, disk, case, virtio=virtio,base_v1=base_v1,smp=smp)
        flags = ['-DML030_G0Q_MODULE', *['-D'+d for d in runtime.report_modes.defines(22, observer=True)]]
    if lan_plan:
        flags.append('-DG0Q_INSTALLED_NETWORK')
    if base_v1:
        flags.extend(['-DG0Q_BASE_V1','-I',HERE.parent/'s22plus_installed_network_h0'])
        if case!='wrong-board':
            flags.append('-DG0Q_BASE_V1_VM_GATE')
    subprocess.run(['aarch64-linux-gnu-gcc', '-O2', '-static', '-s', '-DCANARY_H0_VM',
                    '-DCANARY_DEBIAN_RAM', '-DCANARY_DOWNLOAD_RAM', *flags,
                    '-I', out, '-I', HERE, '-I', runtime.HERE, '-I', runtime.CANARY, out / 'observer.c', '-o', exe], check=True)
    if smp and 'ARM aarch64' not in subprocess.check_output(['file', exe], text=True):
        raise ValueError('SMP VM observer format')
    files = {name: (TREE / name).read_bytes() for name in debian_ram.MEMBERS}
    if any(sha(data).hex() != debian_ram.MEMBERS[name][1] for name, data in files.items()):
        raise ValueError('signed Debian member differs')
    helpers = {f'handoff/{name}': (out / 'components' / name).read_bytes() for name in
               ('coordinator', 'root_admission', 'exec_view', 'pid1_transition', 'witness')}
    module_path = 'usr/lib/g0q_ml030.ko' if handset else 'disk.ko'
    helpers[module_path] = module if handset else VIRTIO.read_bytes()
    if base_v1 and case != 'wrong-board':
        # Virtio has no Qualcomm SCSI gate. These sample words only exercise its wire contract.
        words = [0,37,0,5,0,0,1,0,1,0] + [0]*16
        helpers['vm-final-gate'] = ('g0q-final-gate-v1'+''.join(f' {word:08x}' for word in words)+'\n').encode()
    if run_prefill:
        if not base_v1 or case != 'normal' or run_prefill not in ('blocks','inodes'):
            raise ValueError('the /run prefill is a base-v1 normal-case VM fixture')
        helpers['vm-run-prefill' if run_prefill=='blocks' else 'vm-run-prefill-inodes'] = (
            b'fill /run until ENOSPC; does not model wpa_supplicant log growth\n')
    spec = (debian_ram.MEMBERS | dict.fromkeys(helpers), debian_ram.INITTAB,
            (*debian_ram.DIRS, 'handoff', 'newroot'), debian_ram.LINKS, {'etc/inittab': 0o644, module_path: 0o400})
    files.update(helpers)
    files.update({debian_ram.OBSERVER: exe.read_bytes(), 'etc/inittab': debian_ram.INITTAB})
    if lan_plan:
        sys.path.insert(0,str(HERE.parent/'s22plus_installed_network_h0'))
        import payload
        extra, modes=payload.build(out/'lan',peer=str(ipaddress.IPv4Interface(lan_plan['host']).ip),model=True,
                                   base_v1=base_v1,model_wifi_failure=wifi_failure,sshd_loglevel=sshd_loglevel,smp=smp)
        spec=payload.extend(spec,files,extra,modes)
    image = out / 'fixture.cpio.gz'
    image.write_bytes(gzip.compress(debian_ram.pack(files, True, specification=spec), mtime=0))
    return image, key, identity, net


def vm_peer(kind, facts, lan_plan):
    """Base-v1 VM peer cases on the LAN listener, before the owner's attempts.

    stray: a non-admitted source (192.168.73.5) connects; serve.c must close it and keep listening.
    stalled: the admitted LAN peer connects and stays silent, taking the single slot until LoginGraceTime.
    no-route: the host's LAN route is removed, so the owner never connects (disposition 1, idle listener).
    """
    station=(facts['station'],2222)
    iface=lan_plan['interface']
    if kind=='stray':
        subprocess.run(['ip','addr','add','192.168.73.5/24','dev',iface],check=True)
        try:
            with socket.socket() as stray:
                stray.setsockopt(socket.SOL_SOCKET,socket.SO_BINDTODEVICE,iface.encode()+b'\0')
                stray.bind(('192.168.73.5',0))
                stray.settimeout(10)
                stray.connect(station)
                try:
                    data=stray.recv(64)
                    closed='eof' if data==b'' else None
                except ConnectionResetError:
                    data,closed=b'','reset'
                if closed is None:
                    raise ValueError('stray peer was not closed by the guest listener')
                return dict(kind=kind,source='192.168.73.5',connected=True,closed_by_guest=closed), None
        finally:
            subprocess.run(['ip','addr','del','192.168.73.5/24','dev',iface],check=True)
    if kind=='stalled':
        stalled=socket.socket()
        stalled.setsockopt(socket.SOL_SOCKET,socket.SO_BINDTODEVICE,iface.encode()+b'\0')
        stalled.bind((str(ipaddress.IPv4Interface(lan_plan['host']).ip),0))
        stalled.settimeout(10)
        stalled.connect(station)
        return dict(kind=kind,source=stalled.getsockname()[0],connected=True,opened_ns=time.monotonic_ns()), stalled
    if kind=='no-route':
        net=str(ipaddress.IPv4Interface(lan_plan['host']).network)
        subprocess.run(['ip','route','del',net,'dev',iface],check=True)
        return dict(kind=kind,removed_route=net), None
    raise ValueError('unknown VM peer case')


def smp_codecs():
    sys.path[:0] = [str(ROOT/'workspace/public/src'), str(ROOT/'workspace/public/src/scripts/revalidation')]
    from mainline.s22plus_canary_h0 import smp_wire, verify, download_vm
    import device_action_raw_capture_v1 as capture
    return smp_wire, verify, download_vm, capture


def smp_vm_reset(out, proc, monitor, *, fallback):
    _, _, monitor_codec, _ = smp_codecs()
    if proc.wait(520 if fallback else 20) != 0:
        raise ValueError('SMP VM failed to exit after guest restart')
    monitor_codec.finish_monitor(monitor, out, Path.write_bytes)
    resets = monitor_codec.reset_event(out, expected=True)
    serial = (out/'serial.log').read_text(errors='replace')
    records = re.findall(r'^G0Q_VM_SMP_RESET (early|fallback) ([0-9]+)\s*$', serial, re.MULTILINE)
    if len(records) != 1:
        raise ValueError('expected one VM reset-child observation')
    mode, time_ms = records[0]
    elapsed = int(time_ms)
    if (mode != ('fallback' if fallback else 'early') or
            not (555000 <= elapsed < 570000 if fallback else 60000 <= elapsed < 540000)):
        raise ValueError('SMP VM reset-child phase or BOOTTIME differs')
    return dict(mode=mode, boottime_ms=elapsed, guest_resets=len(resets))


def exercise(disk, out, case, *, handset=None, station_virtio=None, lan_plan=None, usb_plan=None, wifi_failure=False,
             sshd_loglevel=None, peer_case=None, run_prefill=False, vcpus=None, withhold_commit=False):
    disk, out = disk.resolve(), out.resolve()
    base_v1 = usb_plan is not None
    smp = vcpus is not None
    import smp_kernel
    private = smp_kernel.OUT if smp else ROOT/'workspace/private/base1-out' if base_v1 else OUTPUT
    if ((smp and (vcpus not in (1,4,8) or not base_v1 or not station_virtio or case!='normal' or
                  peer_case or run_prefill or (vcpus != 8 and wifi_failure))) or
            (withhold_commit and (vcpus != 8 or wifi_failure))):
        raise ValueError('unselected SMP VM case')
    qemu=QEMU/'usr/bin/qemu-system-aarch64'
    if base_v1:
        if sha(qemu.read_bytes()).hex()!=BASE1_QEMU_SHA256:
            raise ValueError('retained qemu-system-aarch64 differs')
        if not handset or not handset.resolve().is_relative_to(private) or not station_virtio or not lan_plan:
            raise ValueError('base-v1 VM requires the handset module, virtio fixture and both isolated links')
    if not (disk.is_relative_to(OUTPUT) and disk.is_file() and out.is_relative_to(private)):
        raise ValueError('private VM fixture and output directory required')
    if case == 'wrong-board' and not handset:
        raise ValueError('wrong-board test requires the actual handset module')
    if (peer_case or run_prefill) and (usb_plan is None or case != 'normal' or wifi_failure):
        raise ValueError('peer and /run cases are base-v1 normal-case VM fixtures')
    kernel = KERNEL
    expected_kernel = '5139aab548d194bc078f1cfdcff5f8273eb7613a674c7e6f0ba6ae42d15c42a5'
    if station_virtio:
        if not handset or not station_virtio.resolve().is_relative_to(OUTPUT):
            raise ValueError('station-kernel comparison needs a private virtio fixture and handset observer')
        kernel = ROOT/'workspace/private/analysis/s22plus-wifi-20261129/followup/station-pool-reserve/build/extracted/Image'
        expected_kernel = '14f7d7588bcdd3cc35554d7d081ee08b2274f82679131296156e5684a7521b9c'
    if smp:
        from handset_build import STATION_TREE, STATION_CONFIG, STATION_EXPORTS
        smp_wire, canary, monitor_codec, capture = smp_codecs()
        from s22plus_native_records_v3 import pin, read
        smp_kernel.validate(STATION_TREE, STATION_CONFIG, STATION_EXPORTS)
        if smp_kernel.digest(station_virtio)!=SMP_VIRTIO_SHA256:
            raise ValueError('retained VM-only virtio module differs')
        ir_path = handset/'init/result.json'
        ir = read(ir_path)
        qualification = read(handset/'qualified-static.json')
        if (ir['schema'] != smp_kernel.SCHEMA or qualification['schema'] != f'{smp_kernel.SCHEMA}-static' or
                qualification['manifest'] != pin(ir_path) or
                pin(handset/'init/observer.c') not in ir['inputs']):
            raise ValueError('SMP VM needs the statically qualified candidate source')
        kernel, expected_kernel = smp_kernel.IMAGE, smp_kernel.IMAGE_SHA256
    if sha(kernel.read_bytes()).hex() != expected_kernel:
        raise ValueError('selected VM kernel changed')
    out.mkdir(mode=0o700, exist_ok=False)
    image, key, identity, net = prepare(out, physical_marker=(case == 'foreign-marker'), handset=handset,
                                        disk=disk, case=case, virtio=station_virtio or VIRTIO,lan_plan=lan_plan,
                                        base_v1=base_v1,wifi_failure=wifi_failure,sshd_loglevel=sshd_loglevel,
                                        run_prefill=run_prefill,smp=smp)
    loopback = str(ipaddress.IPv4Address(socket.INADDR_LOOPBACK))
    with socket.socket() as reservation:
        reservation.bind((loopback, 0))
        port = reservation.getsockname()[1]
    prefix = ipaddress.IPv4Interface(net['device_ip'] + '/' + net['netmask']).network
    log = out / 'serial.log'
    cmd = [qemu, '-machine', 'virt,gic-version=3', '-cpu', 'cortex-a76',
           '-m', '512', '-smp', str(vcpus if smp else 1), '-no-reboot', '-display', 'none', '-monitor', 'none',
           '-serial', 'file:' + str(log), '-kernel', kernel, '-initrd', image,
           '-netdev', f'user,id=n,restrict=on,net={prefix},host={net["host_ip"]},dhcpstart={net["device_ip"]},hostfwd=tcp:{loopback}:{port}-:47649',
           '-device', 'virtio-net-device,netdev=n', '-drive', f'if=none,id=d,file={disk},format=raw,readonly=on',
           '-device', 'virtio-blk-device,drive=d,logical_block_size=4096,physical_block_size=4096']
    if base_v1:
        index=cmd.index('-netdev')
        cmd[index+1]='tap,id=n,ifname='+usb_plan['interface']+',script=no,downscript=no'
    if lan_plan:
        # In the isolated VM namespace, a second adapter is the LAN. The
        # original TCP witness and recovery remain on the first adapter.
        index=cmd.index('-netdev')
        cmd[index:index]=['-netdev','tap,id=lan,ifname='+lan_plan['interface']+',script=no,downscript=no',
                          '-device','virtio-net-device,netdev=lan']
    if smp:
        cmd += ['-qmp', 'unix:qmp.sock,server=on,wait=off']
    (out/'command.json').write_text(json.dumps(list(map(str, cmd))))
    env=os.environ.copy()
    env['LD_LIBRARY_PATH']=str(QEMU/'usr/lib/x86_64-linux-gnu')
    with (out/'stderr').open('xb') as stderr:
        proc = subprocess.Popen(cmd, env=env, cwd=out if smp else None,
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=stderr)
        monitor = None
        try:
            start = time.monotonic()
            while not log.exists() or b'G0Q_RAM_OBSERVER_READY' not in log.read_bytes():
                if proc.poll() is not None or time.monotonic() - start > 45:
                    raise RuntimeError('VM initial observer unavailable')
                time.sleep(0.1)
            if smp:
                monitor = monitor_codec.open_monitor(f'/proc/{proc.pid}/cwd/qmp.sock',out,Path.write_bytes)
            with socket.create_connection((net['device_ip'],47649) if base_v1 else (loopback,port),
                                          timeout=12,source_address=(net['host_ip'],0) if base_v1 else None) as client:
                client.settimeout(135)
                def receive(name, size):
                    data = exact(client,size)
                    (out/name).write_bytes(data)
                    return data
                n0, n1 = secrets.token_bytes(32), secrets.token_bytes(32)
                if smp:
                    manifest = dict(vm=True,candidate_id=identity.hex(),key_path=str(out/'key.bin'),
                        init=dict(sha256=debian_ram.MEMBERS['usr/sbin/init'][1]),
                        kernel_release=(smp_kernel.BUILD/'include/config/kernel.release').read_text().strip(),
                        debian_ram=dict(schema=canary.SMP_SCHEMA,observer=pin(out/'observer'),
                                        inittab_sha256=sha(debian_ram.INITTAB).hex()))
                    (out/'smp-manifest.json').write_text(json.dumps(manifest))
                    request = canary.request(key,identity,n0,manifest=manifest)
                    client.sendall(request)
                    base = receive('base.bin',canary.response_size(manifest))
                    size = struct.unpack_from('<I',base,248)[0]
                    wire.check(40<=size<=canary.FDT_LIMIT,'VM SMP FDT size')
                    base_handle = capture.publish_captured_bytes(out,'smp-base',stdout=base+receive('fdt.bin',size),stderr=b'')
                    base_proof = canary.verify_vm_capture(base_handle,manifest,n0)
                    boot = uuid.UUID(base_proof['boot_id']).bytes
                    t0 = base_proof['uptime_ms']
                    (out/'smp-challenges.json').write_text(json.dumps(dict(first=n0.hex(),late=n1.hex())))
                else:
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
                from time import CLOCK_BOOTTIME, clock_gettime_ns
                query_ns=clock_gettime_ns(CLOCK_BOOTTIME)
                client.sendall(frame(b'G030ASK1',16,0))
                wire.recovery_arm(receive('late-arm.bin',168),key,identity,n0,n1,boot,late=True)
                wit = receive('late.bin',168)
                t1 = wire.witness(wit,key,identity,n0,n1,boot,t0,floor_ms=60000)
                if smp:
                    late_handle = capture.publish_captured_bytes(out,'smp-late',stdout=wit,stderr=b'')
                    cpu_handle = capture.publish_captured_bytes(out,'smp-cpu',stdout=receive('cpu.bin',smp_wire.LATE_SIZE),stderr=b'')
                    cpu = smp_wire.rederive(base_handle,late_handle,cpu_handle,manifest,n0,n1,vm=True)
                    expected_mask = (1<<vcpus)-1
                    wire.check(cpu['first']['mask']==cpu['late']['mask']==expected_mask,'VM SMP masks differ')
                    (out/'cpu-proof.json').write_text(json.dumps(cpu,indent=2)+'\n')
                    if vcpus < 8:
                        wire.check(not cpu['stable_eight'] and client.recv(1)==b'','partial VM must close before permit')
                        reset = smp_vm_reset(out,proc,monitor,fallback=True)
                        result = dict(case=case,vcpus=vcpus,cpu=cpu,partial=True,ufs_permit_sent=False,
                                      signed_post_pid1=False,authenticated_return=False,reset=reset,
                                      vm_exited=True,physical_device_actions=0,kernel_sha256=expected_kernel,
                                      initramfs_sha256=sha(image.read_bytes()).hex(),qemu_sha256=BASE1_QEMU_SHA256)
                        (out/'result.json').write_text(json.dumps(result,indent=2)+'\n')
                        return
                    wire.check(cpu['stable_eight'],'full SMP masks required before permit')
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
                if base_v1:
                    sys.path[:0]=[str(ROOT/'workspace/public/src/scripts/revalidation'),str(ROOT/'workspace/public/src')]
                    import s22plus_mainline_base_v1 as owner
                    from s22plus_native_records_v3 import clock, publish, pin
                    codec=owner.base1_wire
                    ready=receive('ready.bin',codec.READY)
                    facts=codec.readiness(module,raw,ready,wit,key,identity,BootWitness(n0,n1,boot,t0))
                    plan=dict(lan_plan,ifindex=socket.if_nametoindex(lan_plan['interface']),
                              known=str(lan_plan.get('test_known',out/'lan/known')),client=str(out/'lan/client'),
                              usb_network=str(prefix))
                    endpoint=dict(usb_plan,ifindex=socket.if_nametoindex(usb_plan['interface']))
                    manifest=dict(lan_plan=plan,lan_files={k:pin(Path(plan[k])) for k in ('known','client')},network=net)
                    peer,held=vm_peer(peer_case,facts,lan_plan) if peer_case else (None,None)
                    folder=out/'ssh-captures';folder.mkdir(mode=0o700)
                    publish(folder/'link-complete.json',dict(finished_ns=clock(),fixture='two isolated VM TAP links'))
                    limit=query_ns+(535000-t1)*1_000_000
                    attempts=codec.attempt_deadline(limit,query_ns,t1)
                    receipts=owner.observe_attempts(folder,facts,ready,manifest,endpoint,attempts,limit,lambda: None)
                    finish=codec.finish_frame(ready,receipts,key,identity)
                    (out/'finish.bin').write_bytes(finish)
                    client.sendall(finish)
                    final=receive('final.bin',codec.FINAL)
                    if held:
                        held.close()
                    facts=codec.final_result(facts,ready,finish,final,wit,key,identity)
                    if smp:
                        wire.check(facts['installed_pid1'] and facts['write_free'],
                                   'SMP VM missing installed PID1 or the modeled final gate')
                    if run_prefill=='inodes':
                        # The USB listener forks, then fails its /run/sshd mkdir before announcing R.
                        assert facts['usb_errno'] and not facts['usb_ssh'] and not facts['lan_ssh']
                    else:
                        assert facts['usb_ssh'] == (case=='normal' and not lan_plan.get('test_known'))
                    if run_prefill:
                        pass  # recorded, not predicted: an exhausted /run is the observation
                    elif peer_case=='no-route':
                        assert not facts['lan_ssh'] and facts['wifi_ok'] and facts['final_ms']-facts['ready_ms']<60000
                    elif peer_case=='stalled':
                        assert not facts['lan_ssh'] and facts['wifi_ok']
                    else:
                        assert facts['lan_ssh'] == (facts['usb_ssh'] and not wifi_failure)
                    if wifi_failure and case=='normal':
                        assert facts['wifi_errno']==2 and facts['lan_errno']==2
                    digest=facts['control_nonce']
                elif lan_plan:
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
                if not withhold_commit:
                    if smp:
                        digest = smp_wire.return_digest(digest,cpu)
                    control = download_ram.control(key,identity,digest,str(uuid.UUID(bytes=boot)))
                    if smp:
                        (out/'control.bin').write_bytes(control)
                    client.sendall(control)
                    download_ram.verify_ack(receive('return.bin',120),key,identity,digest,str(uuid.UUID(bytes=boot)))
                    client.shutdown(socket.SHUT_WR)
                    assert client.recv(1) == b''
            if smp:
                reset = smp_vm_reset(out,proc,monitor,fallback=withhold_commit)
            else:
                assert proc.wait(20) == 0
            result = dict(case=case, signed_post_pid1=bool(proof), authenticated_return=not withhold_commit, vm_exited=True,
                          late_ms=t1, post_ms=t2, media_readonly=True, physical_device_actions=0)
            if smp:
                result.update(vcpus=vcpus,cpu=cpu,ufs_permit_sent=True,commit_withheld=withhold_commit,reset=reset)
            if base_v1:
                result.update(gateway=facts['wifi_ok'],installed_usb_ssh=facts['usb_ssh'],
                              installed_lan_ssh=facts['lan_ssh'],gate_sample=facts['gate'],
                              gate_backend='real wrong-board module refusal' if case=='wrong-board' else 'modeled virtio counter',
                              wifi_failure=wifi_failure,peer_case=peer,run_prefill=run_prefill,
                              usb_child_wait_status=facts['usb_child_wait_status'],
                              lan_child_wait_status=facts['lan_child_wait_status'],
                              wifi_errno=facts['wifi_errno'],usb_errno=facts['usb_errno'],lan_errno=facts['lan_errno'],
                              ready_ms=facts['ready_ms'],final_ms=facts['final_ms'],
                              vm_diagnostics=[line for line in log.read_text(errors='replace').splitlines()
                                              if line.startswith('G0Q_VM_BASE1_')],
                              ready_sha256=sha(ready).hex(),
                              finish_sha256=sha(finish).hex(),final_sha256=sha(final).hex(),
                              kernel_sha256=expected_kernel,initramfs_sha256=sha(image.read_bytes()).hex(),
                              qemu_sha256=sha(qemu.read_bytes()).hex())
            elif lan_plan:
                result.update(gateway=facts['wifi_ok'],ssh_ready=facts['listening'],net_errno=facts['net_errno'],
                              installed_lan_ssh=ssh_proved)
            (out/'result.json').write_text(json.dumps(result, indent=2)+'\n')
            print(json.dumps(result), flush=True)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            if monitor is not None and not monitor['closed']:
                monitor_codec.finish_monitor(monitor,out,Path.write_bytes)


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
