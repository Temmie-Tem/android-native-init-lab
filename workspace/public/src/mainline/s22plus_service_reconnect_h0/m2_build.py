"""M2 (installed-service-reconnect-v1) guest build: observer rendering, sealed payload, initramfs.

New mode beside base v1 and SMP. The SMP Image, config, DTB, overlay, modules and recovery are
reused unchanged from the retained SMP candidate (hash-pinned below). Only the RAM observer's
service section, the sealed /run/net bundle and the installed inittab change.

The SMP observer source is re-rendered from current sources with the same steps as
handset_build.prepare(smp=True) and must equal the retained SMP candidate's observer.c byte for
byte before the M2 transform is applied. No pinned source file is modified.
"""
import gzip
import hashlib
import json
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
MAINLINE = HERE.parent
ROOT = HERE.parents[4]
NET = MAINLINE/'s22plus_installed_network_h0'
HANDOFF = MAINLINE/'s22plus_root_handoff_h0'
LINK = MAINLINE/'s22plus_ufs_link_h0'
CANARY = MAINLINE/'s22plus_canary_h0'
for path in (HANDOFF, NET, LINK, CANARY):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import debian_ram  # noqa: E402
import link_initramfs as runtime  # noqa: E402
import payload  # noqa: E402
import report_modes  # noqa: E402

OUTPUT = ROOT/'workspace/private/outputs'
M2_OUT = ROOT/'workspace/private/m2-out'
SMP_RETAINED = OUTPUT/'s22plus-smp-v1-20261203'
SMP_OBSERVER_C = '8f29944265291f05f7b96ea3d76bea0c02f4d80f42d9c6a1ba0f42ec0ce38aeb'
SMP_UFS_MODULE = '479a2fa0480b0d05cfedfdd4640b582e069e9f414c7e976ecb2e2b2336669b2a'
SMP_COMPONENT = 'da6fd6ac74391b4d0444ba9c039d05a13644f41a70c1cdc40b60d0b756f5ad7b'
SMP_IMAGE = '5daebb16ce2c79d2138bd0c17e60f60c1ee84653a7b17c4d520ca8ce6a6eb8ec'
# Retained SMP station modules (kernel-SHA256SUMS); unchanged in M2 (D1: RAM loads them in order).
SMP_MODULES = {
    'rfkill': ('kernel/net/rfkill/rfkill.ko', '7ef781443e927f895176bfdb339df020706d7d909c801eda38f66b2c0901711e'),
    'cfg80211': ('kernel/net/wireless/cfg80211.ko', '38fce0d1ab81bb0bdd07b3feb301d08b75e0e9963658670eea5e79e9318d764d'),
    'brcmutil': ('kernel/drivers/net/wireless/broadcom/brcm80211/brcmutil/brcmutil.ko',
                 '1012a5668e1ab91c98ca3e8a080d259b0db5988cfdbece8c43cbec19002c0273'),
    'brcmfmac': ('kernel/station-port/brcmfmac.ko', '2bdde2fb8c49e5d478006f0477d8b826ff9ae962d40239316d5ca0334945a335'),
    'brcmfmac-wcc': ('kernel/station-port/wcc/brcmfmac-wcc.ko',
                     '4d1c30a40f62784a90291ff22890acbfe083b09ca6f254966eb93ba81e0e1569'),
    'phy-qcom-qmp-pcie': ('kernel/drivers/phy/qualcomm/phy-qcom-qmp-pcie.ko',
                          '49692a437700c769bd5c0058804b6fefa380739a451c81ddc10738a25e6987e5'),
    'g0q_wlan_gate': ('kernel/wlan/g0q_wlan_gate.ko', '02e34a6f77fff7e98fd0977127ef4be2cb7e20a27c1fac4d16715cd4357de2d9'),
}
SCHEMA = 's22plus-installed-service-reconnect-v1'
# The RAM bootstrap table (debian_ram.INITTAB) is unchanged; the installed view gains one `once` entry.
INSTALLED_INITTAB = (b'id:2:initdefault:\nr2:2:once:@/run/g0q-proof\n'
                     b's2:2:once:@/run/net/service-supervisor\n')
VM_WIRED_CONF = b'ctrl_interface=/run/wpa_supplicant\nap_scan=0\nnetwork={\n\tkey_mgmt=NONE\n}\n'
VM_CASES = ('same-ip', 'changed-ip', 'carrier-stuck', 'reassoc-timeout', 'held-disconnected', 'extra-before-lan2', 'loss-after-checkpoint', 'late-reassoc', 'extra-before-lan1', 'monitor-loss-before-usb', 'monitor-loss-before-lan2', 'stale-callback', 'cached-lease',
            'overlap-lease', 'wrong-key', 'usb-wrong-key', 'rebound-wrong-key', 'wrong-peer', 'stalled-session', 'worker-death', 'probe', 'outage-read-error', 'extra-association-record', 'rebound-status-lost',
            'run-bytes', 'run-inodes', 'lost-finish')
GUEST_SOURCES = ('m2_proto.h', 'm2_result.h', 'service_supervisor.c', 'supervisor_confinement.h', 'm2-lease')


def digest(path):
    with Path(path).open('rb') as data:
        return hashlib.file_digest(data, 'sha256').hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def replace(text, old, new):
    require(text.count(old) == 1, 'M2 render anchor differs: ' + old[:60])
    return text.replace(old, new)


def render_smp():
    """The SMP observer source, re-rendered exactly as handset_build.prepare(smp=True) does."""
    from smp_render import base, late
    source = runtime.observer_source(route=True, witness_floor=True)
    anchor = '    if(!error)error=ml030_dwell(client,response);'
    patched = replace((runtime.HERE/'link-runtime.h').read_text(), 'static uint8_t ml030_result_digest[32];',
                      'static uint8_t ml030_result_digest[32];\nstatic int handoff_module_ok;')
    patched = replace(patched, '    memcpy(record, witness, ML030_BODY);',
                      '    handoff_module_ok = !load_error && !read_error;\n    memcpy(record, witness, ML030_BODY);')
    patched = replace(patched, '/parameters/result"', '/parameters/handoff_partition"')
    patched = replace(patched, '"G030RES1"', '"G0QDEV01"')
    source = replace(source, '#include "link-runtime.h"', patched)
    source = replace(source, 'static int serve(void) {',
                     '#include "media.c.inc"\n#include "post_result.h"\nstatic int serve(void) {')
    source = replace(source, 'static int ml030_dwell(int fd,',
                     'static uint8_t post_witness[ML030_FRAME];\nstatic int ml030_dwell(int fd,')
    source = replace(source, '    return ml030_module_result(fd, witness);',
                     '    memcpy(post_witness,witness,sizeof(post_witness));\n    return ml030_module_result(fd, witness);')
    source = replace(source, anchor, anchor + '''
    if(!error) {
        uint8_t hashes[64];
        memcpy(hashes, ml030_result_digest, 32);
        error = handoff_result(client, post_witness, physical_mount_root, "G0QP1R01", physical_post_media);
        if(!error) {
            memcpy(hashes+32, ml030_result_digest, 32);
            g_hash(hashes, sizeof(hashes), ml030_result_digest);
        }
    }''')
    source = replace(source, '#include "post_result.h"', 'static dev_t network_root_dev;\n#include "post_result.h"\n' +
                     (NET/'network_result.h').read_text())
    anchor = 'g_hash(hashes, sizeof(hashes), ml030_result_digest);'
    source = replace(source, anchor, anchor + '\n            error=installed_base1_result(client,post_witness);')
    return late(base(source))


def render_m2(smp_source):
    """M2 transform of the SMP observer: admission bind before the coordinator fork, M2 section."""
    require(hashlib.sha256(smp_source.encode()).hexdigest() == SMP_OBSERVER_C,
            'current sources do not re-render the retained SMP observer')
    source = replace(smp_source, '        error = handoff_result(client, post_witness, physical_mount_root,',
                     '        m2_admission_bind();\n        error = handoff_result(client, post_witness, physical_mount_root,')
    source = replace(source, '#include "base1_result.h"\n#endif\n', '#include "base1_result.h"\n#endif\n#include "m2_result.h"\n')
    return replace(source, '            error=installed_base1_result(client,post_witness);',
                   '            error=installed_m2_result(client,post_witness);')


def compile_static(source, out, includes, defines=()):
    subprocess.run(['aarch64-linux-gnu-gcc', '-std=gnu11', '-O2', '-static', '-s', '-Wall', '-Wextra', '-Werror',
                    *('-D' + d for d in defines), *(x for i in includes for x in ('-I', str(i))), str(source),
                    '-o', str(out)], check=True)
    info = subprocess.check_output(['file', str(out)], text=True)
    require('ARM aarch64' in info and 'statically linked' in info, 'not a static ARM64 binary: ' + info)
    return info.strip()


def library_closure(src, names, add):
    """Add the dynamic libraries the named donor ELFs need, by loader name, under network/lib."""
    libs = 'usr/lib/aarch64-linux-gnu/'
    have = set()
    with tempfile.TemporaryDirectory() as tmp:
        def needed(data):
            exe = Path(tmp)/'elf'
            exe.write_bytes(data)
            return re.findall(r'\(NEEDED\).*?\[(.*?)\]', subprocess.check_output(['readelf', '-d', exe], text=True))
        pending = set()
        for data in names:
            pending.update(needed(data))
        while pending:
            name = pending.pop()
            if name in have:
                continue
            path = libs + name
            while stat.S_ISLNK(src[path][0]):
                target = src[path][1].decode()
                require('/' not in target, 'unexpected library target')
                path = libs + target
            require(stat.S_ISREG(src[path][0]), 'library is not a regular donor member')
            have.add(name)
            add('network/lib/' + name, src[path][1], 0o444)
            pending.update(needed(src[path][1]))
    return have


def m2_payload(directory, *, peer, model, case=None, station_modules=None):
    """payload.build() plus the M2 supervisor, hook and inittab; base-v1 serve/station/lease removed."""
    require(not case or (model and case in VM_CASES), 'M2 VM case fixtures exist only in the QEMU model')
    files, modes = payload.build(directory, peer=peer, model=model, base_v1=True, station_modules=station_modules)
    for name in ('network/serve', 'network/station', 'network/lease'):
        files.pop(name)
        modes.pop(name)
    def add(name, data, mode=0o444):
        require(name not in files, 'duplicate M2 member ' + name)
        files[name] = data
        modes[name] = mode
    exe = directory/'service-supervisor'
    info = compile_static(HERE/'service_supervisor.c', exe, (directory, HERE),
                          ('M2_WIRED_FIXTURE',) if model else ())
    add('network/service-supervisor', exe.read_bytes(), 0o555)
    hook = (HERE/'m2-lease').read_bytes()
    if model and case == 'cached-lease':
        flush = b'        "$b" ip -4 addr flush dev wlan0\n'
        require(hook.count(flush) == 1, 'cached-lease fixture requires the production deconfig')
        hook = hook.replace(flush, b'        : # model a client retaining its address\n')
    add('network/m2-lease', hook, 0o555)
    files['network/accounts/inittab'] = INSTALLED_INITTAB
    if model:
        src = payload.donor()
        supplicant = src['usr/sbin/wpa_supplicant']
        require(stat.S_ISREG(supplicant[0]), 'donor supplicant')
        add('network/wpa_supplicant', supplicant[1], 0o555)
        library_closure(src, [supplicant[1]], add)
        add('network/vm-wired.conf', VM_WIRED_CONF, 0o400)
        if case:
            add('network/vm-case', case.encode() + b'\n', 0o444)
    else:
        require('network/wpa_supplicant' in files and 'network/station.conf' in files, 'handset station tools')
    config = 'network/vm-wired.conf' if model else 'network/station.conf'
    marker = b'network={\n'
    require(files[config].count(marker) == 1 and b'disabled=' not in files[config], 'expected one station profile')
    files[config] = files[config].replace(marker, marker + b'\tdisabled=1\n')
    return files, modes, info


def build_components(output, *, model):
    """The five handoff helpers (build.build with the network define) for an M2 output root."""
    import exec_seal
    import root_table
    output = Path(output).resolve()
    require(output.is_relative_to(M2_OUT.resolve()), 'M2 outputs stay below workspace/private/m2-out')
    output.mkdir(mode=0o700)
    marker = hashlib.sha256(bytes(64)).hexdigest() if model else None
    (output/'installed-tree.h').write_text(root_table.render(root_table.build(ROOT, vm_marker=marker)))
    (output/'installed-elf-seal.h').write_text(exec_seal.render(ROOT, ssh=True))
    for source in ('root_admission', 'exec_view', 'pid1_transition', 'witness', 'coordinator'):
        exe = output/source
        subprocess.run(['aarch64-linux-gnu-gcc', '-std=gnu11', '-O2', '-static', '-s',
                        '-Werror=implicit-function-declaration', '-DG0Q_INSTALLED_NETWORK', '-I', output,
                        HANDOFF/(source + '.c'), '-o', exe], check=True)
        info = subprocess.check_output(['file', exe], text=True)
        require('ARM aarch64' in info and 'statically linked' in info, info)


def smp_inputs():
    """Verify and return the retained SMP pieces M2 reuses unchanged."""
    candidate = SMP_RETAINED/'candidate'
    pins = {candidate/'init/observer.c': SMP_OBSERVER_C, candidate/'station-ufs/module/g0q_ml030.ko': SMP_UFS_MODULE,
            candidate/'station-ufs/result.json': SMP_COMPONENT,
            SMP_RETAINED/'kernel/arch/arm64/boot/Image': SMP_IMAGE}
    modules = {}
    for name, (rel, sha) in SMP_MODULES.items():
        pins[SMP_RETAINED/rel] = sha
        modules[name] = SMP_RETAINED/rel
    for path, sha in pins.items():
        require(digest(path) == sha, 'retained SMP input differs: ' + str(path))
    return dict(candidate=candidate, module=candidate/'station-ufs/module/g0q_ml030.ko',
                component=candidate/'station-ufs/result.json', image=SMP_RETAINED/'kernel/arch/arm64/boot/Image',
                modules=modules, pins={str(p): s for p, s in pins.items()})


def observer_flags():
    return ['-DG0Q_INSTALLED_NETWORK', '-DG0Q_BASE_V1', '-I', str(NET), '-I', str(HERE), '-I', str(HANDOFF)]


def prepare_handset(out, *, lan_peer, m3=False, wifi_ten=False, wifi_warm=False):
    """Non-activated handset M2 initramfs (phase 1 stops before boot-image/AP packaging)."""
    import secrets
    out = Path(out).resolve()
    require(out.is_relative_to(M2_OUT.resolve()) and not out.exists(), 'new output below workspace/private/m2-out')
    smp = smp_inputs()
    out.mkdir(mode=0o700, parents=True)
    smp_source = render_smp()
    require(smp_source == (smp['candidate']/'init/observer.c').read_text(), 'SMP re-render differs from retained')
    init = out/'init'
    (init/'tree').mkdir(parents=True)
    require(not (wifi_ten and m3),'select one service profile')
    require(not wifi_warm or wifi_ten,"thermal successor requires ten-minute Wi-Fi")
    if wifi_ten:
        from mainline.s22plus_wifi_ten_minute_h0 import build as wifi_build
        render = wifi_build.render_warm_observer if wifi_warm else wifi_build.render_observer
        make_payload = wifi_build.payload
    elif m3:
        from mainline.s22plus_m3_short_h0 import m3_build
        render, make_payload = m3_build.observer, m3_build.payload
    else:
        render, make_payload = render_m2, m2_payload
    (init/'observer.c').write_text(render(smp_source))
    assets, modes, supervisor = make_payload(out/'lan', peer=lan_peer, model=False, station_modules=smp['modules'])
    build_components(out/'components', model=False)
    key = secrets.token_bytes(32)
    sources = [HERE/n for n in GUEST_SOURCES] + [Path(__file__)]
    if m3:
        sources.extend(m3_build.SOURCES)
    label = b'S22PLUS-M3-SHORT-1' if m3 else b'S22PLUS-M2-HANDOFF-1'
    if wifi_ten:
        sources.extend(wifi_build.SOURCES)
        label=b'S22PLUS-WLAN-TEN-2' if wifi_warm else b'S22PLUS-WLAN-TEN-1'
    identity = hashlib.sha256(label + key + b''.join(bytes.fromhex(digest(p)) for p in sources) +
                              bytes.fromhex(SMP_OBSERVER_C)).digest()
    template = json.loads((smp['candidate']/'init/result.json').read_bytes())
    net = template['network'].copy()
    for name, chunk in [('device_mac', identity[:5]), ('host_mac', identity[5:10])]:
        net[name] = '02:' + ':'.join(f'{v:02x}' for v in chunk)
    net['serial'] = 'g0q-' + identity.hex()[:20]
    (init/'seal.h').write_text(runtime.seal_text(identity, key, net, smp['module']))
    (init/'key.bin').write_bytes(key)
    cmd = runtime.compile_command(init, vm=False, **report_modes.modes(22))
    cmd[1:1] = observer_flags() + (['-I',str(wifi_build.HERE)] if wifi_ten else ['-I',str(m3_build.HERE)] if m3 else [])
    subprocess.run(cmd, check=True)
    exe = init/'observer'
    require('ARM aarch64' in subprocess.check_output(['file', exe], text=True), 'observer format')
    tree = runtime.CANARY.parent/'s22plus_root_handoff_h0'
    from vm_trial import TREE
    files = {n: (TREE/n).read_bytes() for n in debian_ram.MEMBERS}
    require(all(hashlib.sha256(d).hexdigest() == debian_ram.MEMBERS[n][1] for n, d in files.items()),
            'signed Debian package bytes differ')
    helpers = ('coordinator', 'pid1_transition', 'root_admission', 'witness', 'exec_view')
    extras = {'handoff/' + n: (out/'components'/n).read_bytes() for n in helpers}
    extras[runtime.MODULE] = smp['module'].read_bytes()
    files.update(extras)
    files.update({debian_ram.OBSERVER: exe.read_bytes(), 'etc/inittab': debian_ram.INITTAB})
    spec = (debian_ram.MEMBERS | dict.fromkeys(extras), debian_ram.INITTAB, (*debian_ram.DIRS, 'handoff', 'newroot'),
            debian_ram.LINKS, {'etc/inittab': 0o644, runtime.MODULE: 0o400})
    spec = payload.extend(spec, files, assets, modes)
    debian_ram.populate(init/'tree', files, specification=spec)
    archive = init/'initramfs.cpio.gz'
    archive.write_bytes(gzip.compress(debian_ram.pack(files, False, specification=spec), mtime=0))
    require(archive.stat().st_size <= 24_031_232, 'M2 CPIO exceeds the station loader extent')
    pin = debian_ram.pin
    manifest = dict(schema='s22plus-installed-m3-short-v1' if m3 else SCHEMA,
                    status='H0_M3_PROSPECTIVE' if m3 else 'H0_M2_PROSPECTIVE', vm=False, physical_admitted=False, device_actions=0,
                    candidate_id=identity.hex(), network=net, lan_peer=lan_peer, key_path=str(init/'key.bin'),
                    initramfs=pin(archive), observer=pin(exe), observer_c=pin(init/'observer.c'),
                    supervisor=pin(out/'lan/service-supervisor'), supervisor_file=supervisor,
                    inittabs=dict(bootstrap=hashlib.sha256(debian_ram.INITTAB).hexdigest(),
                                  installed=hashlib.sha256(INSTALLED_INITTAB).hexdigest()),
                    cpio_members=sorted(files), smp_reused=smp['pins'],
                    sources={str(p.relative_to(ROOT)): digest(p) for p in sources},
                    net_members={n: pin(init/'tree'/n) for n in assets})
    if m3:
        manifest.update(schema='s22plus-m3-short-guest-h0-v1',status='H0_M3_PROSPECTIVE')
    if wifi_ten:
        manifest.update(schema='s22plus-wifi-ten-minute-guest-h0-v2' if wifi_warm else 's22plus-wifi-ten-minute-guest-h0-v1',status='H0_LONG_WIFI_PROSPECTIVE')
    (init/'result.json').write_text(json.dumps(manifest, indent=2) + '\n')
    del tree
    return manifest


if __name__ == '__main__':
    import argparse
    import os
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('out', type=Path)
    cli.add_argument('--lan-peer', required=True)
    args = cli.parse_args()
    os.umask(0o077)
    print(prepare_handset(args.out, lan_peer=args.lan_peer)['status'])
