"""Prepare a non-activated S22+ read-only handoff image under private outputs."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys

from build import HERE, ROOT, build
from vm_trial import TREE, OUTPUT, runtime, debian_ram
sys.path.insert(0, str(HERE.parent/'s22plus_ufs_upstream_h0'))
import handover_build
import report_modes

BASE = OUTPUT/'s22plus-root-delta-h0-20261202-1/integrated-component-v22'
FLOOR = handover_build.FLOOR


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError('retained build input has changed')
    return text.replace(old, new)


def identification_only(text):
    # The source manifest was verified above. Preserve the fixed GPT/disk/partition
    # checks and remove the kernel filesystem and exclusive-claim code entirely.
    opening = text.index('static struct file *g0q_native_open(')
    entry = text.index('static int g0q_native(struct file *lu0,')
    prefix = text[:text.index('static const char *const g0q_native_files[]')]
    lookup = text[opening:text.index('/* ext4 holds its device', opening)]
    check = text[entry:text.index('work.step = STEP_SUPER;', entry)]
    check = replace(check, 'struct vfsmount *mnt;', '')
    check = replace(check, 'struct file *part, *claim;', 'struct file *part;')
    check = replace(check, 'dev_t dev = 0, mounted;', 'dev_t dev = 0;')
    return prefix + lookup + check + """work.step = STEP_SUPER;
	work.handoff_dev = dev;
out_part:
	bdev_fput(part);
	return rc;
}
"""


def module(out, *, single_mount=False):
    manifest = BASE/'result.json'
    if runtime.digest(manifest) != '2056a26f469d058b514adf7da21ebd3ff10569387f0ef60fbd474009ff84b49e':
        raise ValueError('retained V22 component record differs')
    old = json.loads(manifest.read_bytes())
    src = out/'module'
    src.mkdir()
    for name, digest in old['rendered'].items():
        p = BASE/'module'/name
        if runtime.digest(p) != digest:
            raise ValueError('retained kernel source differs: ' + name)
        if name != 'g0q_ml030.mod.c':
            shutil.copyfile(p,src/name)
    kbuild = (BASE/'module/Kbuild').read_text()
    expected = ('obj-m += g0q_ml030.o\ng0q_ml030-y := ' + ' '.join(handover_build.OBJECTS) +
                '\nCFLAGS_ufshcd.o += -I$(src)\nCFLAGS_g0q_handover.o += -DG0Q_NATIVE_MOUNT\n'
                'CFLAGS_g0q_handover.o += -DG0Q_NATIVE_CENSUS\nCFLAGS_g0q_handover.o += -DG0Q_CENSUS_PATHS\n')
    if kbuild != expected:
        raise ValueError('composite has a different write gate')
    (src/'Kbuild').write_text(kbuild)
    receipt = 'single_mount_partition.h' if single_mount else 'partition_receipt.h'
    shutil.copyfile(HERE/receipt,src/'partition_receipt.h')
    p = src/'g0q_handover.c'
    body = replace(p.read_text(),'struct g0q_report {','struct g0q_report {\n\tdev_t handoff_dev;')
    p.write_text(replace(body, '#include "g0q_native_mount.h"',
                         '#include "g0q_native_mount.h"\n#include "partition_receipt.h"'))
    p = src/'g0q_native_mount.h'
    if single_mount:
        p.write_text(identification_only(p.read_text()))
        census = src/'g0q_root_census.h'
        contents = census.read_text()
        census.write_text(contents[contents.index('struct census_stats {'):contents.index('struct census_dir {')])
    else:
        p.write_text(replace(p.read_text(), 'fput(claim);\n\treturn rc ? rc : work.sb_after_rc;',
                             'fput(claim);\n\tif (!rc && !work.sb_after_rc) work.handoff_dev = mounted;\n'
                             '\treturn rc ? rc : work.sb_after_rc;'))
    builddir = BASE/'kbuild'
    if runtime.digest(builddir/'vmlinux.symvers') != runtime.digest(builddir/'Module.symvers'):
        raise ValueError('floor versioned exports differ')
    env = json.loads(handover_build.RETAINED.read_bytes())['command']['environment']
    with (out/'module.log').open('xb') as log:
        subprocess.run(['make','-s','-C',handover_build.KS,'O='+str(builddir),'ARCH=arm64',
                        'CROSS_COMPILE=aarch64-linux-gnu-','M='+str(src),'-j8','modules'],
                       env=os.environ|env,stdout=log,stderr=subprocess.STDOUT,check=True)
    if any(word in (out/'module.log').read_text() for word in ('warning:', 'ERROR', 'undefined!')):
        raise ValueError('module diagnostics')
    mod = src/'g0q_ml030.ko'
    if ('ARM aarch64' not in subprocess.check_output(['file',mod],text=True) or
        subprocess.check_output(['modinfo','-F','vermagic',mod],text=True).strip() != old['vermagic']):
        raise ValueError('module format differs')
    return mod


def prepare(out, *, single_mount=False, lan_peer=None):
    out = out.resolve()
    if not out.is_relative_to(OUTPUT):
        raise ValueError('private output required')
    out.mkdir(mode=0o700)
    network = lan_peer is not None
    config = FLOOR/'kernel-build/.config'
    if network:
        if not single_mount: raise ValueError('installed LAN workload needs the single-mount owner')
        sys.path.insert(0,str(HERE.parent/'s22plus_installed_network_h0'))
        import payload
        config = ROOT/'workspace/private/analysis/s22plus-wifi-20261129/donor-build/.config'
        original = OUTPUT/'s22plus-single-mount-h0-20261202-1/station-ufs-module/g0q_ml030.ko'
        if runtime.digest(original) != '612c5c77bf0a83a924b501e775f0c8d5777ef5dea7778544613ab1460fa99fb2':
            raise ValueError('station-kernel single-mount module differs')
        (out/'module').mkdir()
        mod=out/'module/g0q_ml030.ko'
        shutil.copyfile(original,mod)
        assets, modes = payload.build(out/'lan',peer=lan_peer,model=False)
    else:
        mod = module(out, single_mount=single_mount)
    build(out/'components',model=False,network=network)
    init = out/'init'
    init.mkdir()
    tree = init/'tree'
    tree.mkdir()
    source = runtime.observer_source(route=True,witness_floor=True)
    # Add the post-PID1 record after the authentic kernel result on the
    # already admitted connection. Its digest binds *both* records for return.
    anchor = '    if(!error)error=ml030_dwell(client,response);'
    patched_runtime = replace((runtime.HERE/'link-runtime.h').read_text(),
                              'static uint8_t ml030_result_digest[32];',
                              'static uint8_t ml030_result_digest[32];\nstatic int handoff_module_ok;')
    patched_runtime = replace(patched_runtime, '    memcpy(record, witness, ML030_BODY);',
                              '    handoff_module_ok = !load_error && !read_error;\n    memcpy(record, witness, ML030_BODY);')
    if single_mount:
        patched_runtime = replace(patched_runtime, '/parameters/result"', '/parameters/handoff_partition"')
        patched_runtime = replace(patched_runtime, '"G030RES1"', '"G0QDEV01"')
    source = replace(source, '#include "link-runtime.h"', patched_runtime)
    source = replace(source, 'static int serve(void) {',
                     '#include "media.c.inc"\n#include "post_result.h"\nstatic int serve(void) {')
    # Capture the already-verified late witness in the original scope.
    source = replace(source, 'static int ml030_dwell(int fd,', 'static uint8_t post_witness[ML030_FRAME];\nstatic int ml030_dwell(int fd,')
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
    if network:
        source = replace(source, '#include "post_result.h"',
                         'static dev_t network_root_dev;\n#include "post_result.h"\n' +
                         (payload.HERE/'network_result.h').read_text())
        anchor = 'g_hash(hashes, sizeof(hashes), ml030_result_digest);'
        source = replace(source,anchor,anchor+'\n            error=installed_network_result(client,post_witness);')
    (init/'observer.c').write_text(source)
    key = secrets.token_bytes(32)
    helpers = ('coordinator','pid1_transition','root_admission','witness','exec_view')
    inputs = [debian_ram.pin(p) for p in [*sorted(HERE.glob('*.py')),*sorted(HERE.glob('*.c')),
            *sorted(HERE.glob('*.h')),HERE/'media.c.inc',mod,BASE/'result.json',
            config,runtime.HERE/'link_initramfs.py',runtime.HERE/'recovery.h',
            runtime.HERE/'link-runtime.h',runtime.HERE/'link-report.h',runtime.CANARY/'protocol.h',
            runtime.CANARY/'download-return.h',init/'observer.c',*[out/'components'/n for n in helpers]]]
    if network:
        inputs.extend(debian_ram.pin(payload.HERE/name) for name in
                      ('payload.py','station','lease','serve.c','ssh_proof.c','check_lease.c','network_result.h'))
        inputs.extend(debian_ram.pin(path) for path in (payload.STATION/'ramdisk',
                      out/'lan/known',out/'lan/client.pub',out/'lan/lan-peer.h'))
        for i,row in enumerate(inputs):
            source=Path(row['path'])
            if source.is_relative_to(ROOT/'workspace/public'):
                kept=out/'source-snapshot'/source.relative_to(ROOT)
                kept.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(source,kept)
                snapshot=debian_ram.pin(kept)
                if snapshot['sha256']!=row['sha256']:raise ValueError('source changed during snapshot')
                inputs[i]=snapshot
    identity = hashlib.sha256(b'S22PLUS-RO-HANDOFF-1' + key + b''.join(bytes.fromhex(p['sha256']) for p in inputs)).digest()
    template = json.loads((TREE.parent/'result.json').read_bytes())
    net = template['network'].copy()
    for name, chunk in [('device_mac',identity[:5]),('host_mac',identity[5:10])]:
        net[name] = '02:' + ':'.join(f'{v:02x}' for v in chunk)
    net['serial'] = 'g0q-'+identity.hex()[:20]
    (init/'seal.h').write_text(runtime.seal_text(identity,key,net,mod))
    (init/'key.bin').write_bytes(key)
    cmd = runtime.compile_command(init,vm=False,**report_modes.modes(22))
    cmd[1:1] = ['-I',str(HERE)] + (['-DG0Q_INSTALLED_NETWORK'] if network else [])
    subprocess.run(cmd,check=True)
    exe = init/'observer'
    if 'ARM aarch64' not in subprocess.check_output(['file',exe],text=True):
        raise ValueError('observer format')
    files = {n:(TREE/n).read_bytes() for n in debian_ram.MEMBERS}
    if any(hashlib.sha256(data).hexdigest() != debian_ram.MEMBERS[n][1] for n,data in files.items()):
        raise ValueError('signed Debian package bytes differ')
    extras = {'handoff/'+n:(out/'components'/n).read_bytes() for n in helpers}
    extras[runtime.MODULE] = mod.read_bytes()
    files.update(extras)
    files.update({debian_ram.OBSERVER:exe.read_bytes(),'etc/inittab':debian_ram.INITTAB})
    spec = (debian_ram.MEMBERS | dict.fromkeys(extras), debian_ram.INITTAB,
            (*debian_ram.DIRS, 'handoff', 'newroot'), debian_ram.LINKS, {'etc/inittab':0o644,runtime.MODULE:0o400})
    if network:
        spec=payload.extend(spec,files,assets,modes)
    debian_ram.populate(tree,files,specification=spec)
    archive = init/'initramfs.cpio.gz'
    archive.write_bytes(gzip.compress(debian_ram.pack(files,False,specification=spec),mtime=0))
    ir = {field:template[field] for field in ['dtb','initrd_address','kernel_release','port']}
    ir.update(vm=False,physical_admitted=False,device_actions=0,candidate_id=identity.hex(),
              network=net,inputs=inputs,initramfs=debian_ram.pin(archive),init=debian_ram.pin(tree/'usr/sbin/init'),
              key_path=str(init/'key.bin'),status='H0_INSTALLED_PID1_PROSPECTIVE',schema=('s22plus-installed-single-mount-v1' if single_mount else 's22plus-installed-ro-pid1-v1'),
              handoff_members={name:debian_ram.pin(tree/name) for name in extras},observer=debian_ram.pin(exe))
    if network:
        ir.update(schema='s22plus-installed-network-v1',dtb=debian_ram.pin(payload.STATION/'dtb'),
                  net_members={n:debian_ram.pin(tree/n) for n in assets},
                  lan_peer=lan_peer)
    (init/'result.json').write_text(json.dumps(ir,indent=2)+'\n')
    return ir


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('out',type=Path)
    cli.add_argument('--single-mount', action='store_true')
    cli.add_argument('--lan-peer', help='enroll one numeric LAN client for the integrated workload')
    args = cli.parse_args()
    os.umask(0o077)
    print(prepare(args.out, single_mount=args.single_mount,lan_peer=args.lan_peer)['status'])
