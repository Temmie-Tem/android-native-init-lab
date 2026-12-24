"""H0 only. Rebuild the loader, BOOT and AP around each frozen guest.

Run with /usr/bin/python3 -B tests/compare_sealed_builds.py. The installed
store and the three imported deliveries are read-only. Nothing is published.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess as sp
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'workspace/public/src'
sys.path.insert(0, str(SRC))
from scripts.lab import build_inputs as inputs

AP = {
    'server7-30-r176': '527d09baed9264f7665e1c36c04059f876529acf0442e90301e53c722078710c',
    'server5-73': '67ae065c4cac6323836606dfbd4f7180b7b7523b27633a2a2608cbae0ad6b6b6',
    'v13h': 'cdaadc6305b8ea872d5492524d4e55edefbdf26ad817718bafda3335737b5a56',
}
LZ4 = '4be960d6f6b0d7ef69e01a9e1a056591c17b8687e9851db128018b2ac5f01da0'
MAGISK = 'a18ecbd7981179494b7d281453d6c4e25b5c719e7d2ef7f6eba3c6be3043c58e'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def equal(check, value, limit):
    if value != limit:
        raise ValueError(f'check={check} measured={value} limit={limit}')


def identical(label, a, b):
    if a != b:
        offset = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
        raise ValueError(f'check={label} measured={digest(a)} limit={digest(b)} '
                         f'bytes={len(a)}/{len(b)} first_difference={offset}')


def decode(ap, tool, parse):
    equal('lz4', digest(tool.read_bytes()), LZ4)
    _, frame = parse(ap)
    return sp.check_output([tool, '-dq', '-c'], input=frame)


def s20(work, delivery, ap):
    sys.path.insert(0, str(SRC / 'mainline/s20plus_y2q_h0/base_v13'))
    from loader import container, package
    from config import HASH, IMAGE

    base = inputs.resolve('s20-base')
    src = work / 'input'
    src.mkdir()
    for member in ('lz4', 'magiskboot', 'boot.img', 'rollback.tar.md5',
                   'upstream.tar', 'uefiplat.cfg', 'fixture-inputs.json'):
        shutil.copy2(base / member, src / member)
    boot = decode(ap, src / 'lz4', container.parse_ap_tar_md5)
    pair = json.loads((delivery / 'pair.json').read_bytes())
    equal('pair_boot', digest(boot), pair['archives']['candidate']['decoded_boot']['sha256'])
    _, loader, rd, _ = container.split_boot(boot)
    equal('handoff', digest(loader), pair['raw'])
    # The y2q handoff contains the board FDT immediately before the embedded
    # root and ends with the reviewed uncompressed board Image.
    start = loader.index(rd)
    fdt = loader.rindex(bytes.fromhex('d00dfeed'), 0, start)
    board = loader[fdt:start]
    equal('board_bytes', len(board), struct.unpack_from('>I', board, 4)[0])
    image = loader[(start + len(rd) + 4095) & -4096:]
    equal('board_image', digest(image), HASH['board'])
    target = work / 'obj-board' / IMAGE
    target.parent.mkdir(parents=True)
    target.write_bytes(image)
    # ramdisk.py accepts only an analysis directory. Use its own newc codec.
    sys.argv[1:] = [str(work)]
    import ramdisk
    raw = sp.check_output(['zstd', '-dc'], input=rd)
    rows = dict(ramdisk.read(raw))
    rebuilt = ramdisk.archive(rows)
    identical('newc', rebuilt, raw)
    packed = sp.check_output(['zstd', '-q', '-T1', '-19', '--check', '-c'], input=rebuilt)
    identical('zstd', packed, rd)
    c = work / 'candidate'
    (c / 'board.dtb').write_bytes(board)
    (c / 'initrd.gz').write_bytes(packed)
    (c / 'ramfs/init').write_bytes(rows['init'][0])
    (c / 'build-id.h').write_text('#define Y2Q_BUILD_ID "' + pair['nonce'] + '"\n')
    package.package(work)
    identical('loader', (c / 'handoff/handoff.bin').read_bytes(), loader)
    return boot, work / 'packaged'


def s22(work, delivery, ap, name):
    from compression import zstd
    import gzip
    sys.path[:0] = [str(SRC / 'scripts/revalidation'), str(SRC / 'mainline/s22plus_canary_h0'),
                    str(SRC / 'mainline/kernel73_h0/s22'), str(SRC / 'platform/base_v2/home_server')]
    import server573
    import kernel_pin
    import s22plus_boot_verify as boot_reader
    import s22plus_fyg8_p286_boot_only_packager as packager
    from s22plus_native_records_v3 import pin, publish

    pack = inputs.resolve('s22-pack')
    tool = pack / 'tools/magisk-v30.7/magiskboot'
    lz4 = pack / 'tools/lz4/root/usr/bin/lz4'
    equal('magiskboot', digest(tool.read_bytes()), MAGISK)
    boot = decode(ap, lz4, boot_reader.parse_ap_tar_md5)
    identical('imported_boot', boot, (delivery / 'boot.img').read_bytes())
    loader = boot_reader.parse_boot_v4(boot).kernel
    ram = inputs.resolve('s22-ram')
    support = work / 'support'
    inputs.materialize(ram / 'support', support)
    sys.path.insert(0, str(support / 'python-deps'))
    import build_loader
    from prepare import fixed_reservations, nodes, ranges

    if name == 'server7-30-r176':
        record = json.loads((delivery / 'server7.json').read_bytes())
        symbols = json.loads((delivery / 'loader.json').read_bytes())['runtime_symbols']
        off = symbols['kernel'] - symbols['_head']
        image = loader[off:off + symbols['kernel_size']]
        equal('lease_kernel', digest(image), kernel_pin.IMAGE)
        equal('lease_config', digest((delivery / '.config').read_bytes()), kernel_pin.CONFIG)
        equal('lease_ap', record['ap_sha256'], AP[name])
        disk = inputs.resolve('s22-disk') / 'diskroot'
        tree, transport = disk / 'dtb', disk / 'transport'
        config, release = delivery / '.config', disk / 'kernel-build/include/config/kernel.release'
        start = symbols['ramdisk'] - symbols['_head']
        rd = loader[start:start + symbols['ramdisk_size']]
        equal('lease_archive', digest(rd), record['ramdisk'])
    else:
        ref = inputs.resolve('s22-73')
        image = (ref / 'Image').read_bytes()
        equal('kernel73', digest(image), server573.IMAGE)
        config, release = ref / 'kernel-build/.config', ref / 'kernel-build/include/config/kernel.release'
        equal('config73', digest(config.read_bytes()), server573.CONFIG)
        tree, transport = ref / 'dtb', ram / 'board/transport'
        start = loader.index(bytes.fromhex('28b52ffd'))
        stream = zstd.ZstdDecompressor()
        stream.decompress(loader[start:])
        equal('frame_complete', stream.eof, True)
        rd = loader[start:len(loader) - len(stream.unused_data)]
    equal('dtb', digest(tree.read_bytes()), server573.DT)
    raw = sp.check_output(['zstd', '-dc'], input=rd)
    sk = server573.s.sk
    files = sk.unpack(gzip.compress(raw, mtime=0))
    blob = sk.archive(files)
    identical('newc', gzip.decompress(blob), raw)
    (work / 'init.cpio.gz').write_bytes(blob)
    server573.s.base.compress(work)
    archive = work / server573.s.INITRD
    identical('zstd', archive.read_bytes(), rd)
    init = work / 'init'
    init.write_bytes(files['init'][0])
    kernel = work / 'Image'
    kernel.write_bytes(image)
    cfg = pin(config)
    live = inputs.resolve('s22-dt') / 'live.fdt'
    dt = nodes(tree)
    banks, = [ranges(n['reg']) for n in dt.values() if n.get('device_type') == b'memory\0']
    kr = work / 'kernel-build'
    (kr / 'include/config').mkdir(parents=True)
    shutil.copyfile(release, kr / 'include/config/kernel.release')
    shutil.copyfile(config, kr / '.config')
    prep = publish(work / 'prepared.json', dict(kernel_build=str(kr), live_fdt=pin(live),
                   config_sha256=cfg['sha256'], dtb_sha256=digest(tree.read_bytes()), memory_banks=banks,
                   candidate_reservations=fixed_reservations(dt)))
    offset, size, flags = struct.unpack_from('<QQQ', image, 8)
    publish(work / 'kernel-1-result.json', dict(image=str(kernel), sha256=digest(image), runtime_size=size,
            text_offset=offset, flags=flags, config_sha256=cfg['sha256'],
            command=dict(prepared_sha256=prep['sha256'], script=pin(Path(__file__)))))
    publish(work / 'result.json', dict(vm=False, dtb=pin(tree), initrd_address=build_loader.INITRD,
            kernel_release=release.read_text().strip(), inputs=[pin(kr / '.config'), pin(init),
            pin(transport, maximum=32 << 20)], initramfs=pin(archive, maximum=32 << 20)))
    build_loader.build(support, work, work, work / 'loader', rdx_h0=True)
    carrier = work / 'loader/source/uniLoader'
    identical('loader', carrier.read_bytes(), loader)
    baseline = pack / 'outputs/s22plus_magisk_root_boot_only/boot.img'
    profile = json.loads((SRC / 'device-action/profiles/s22plus_fyg8.json').read_bytes())
    equal('base_boot', digest(baseline.read_bytes()), profile['final_health']['boot_sha256'])
    out = work / 'pack'
    out.mkdir()
    with (out / 'repack.log').open('xb') as log:
        for args in (['unpack', '-h', baseline], ['repack', baseline, 'boot.img']):
            if args[0] == 'repack':
                shutil.copyfile(carrier, out / 'kernel')
            sp.run([tool, *args], cwd=out, stdout=log, stderr=log, check=True)
    audit = work / 'audit'
    audit.mkdir()
    result = packager.package(boot_path=out / 'boot.img', lz4_path=lz4, output_dir=out, audit_dir=audit)
    identical('AP', (out / result['paths']['ap_tar_md5']).read_bytes(), ap)
    return boot, out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('image', choices=AP)
    parser.add_argument('--outputs', type=Path, default=inputs.store().parents[1] / 'outputs')
    args = parser.parse_args()
    os.umask(0o077)
    name = args.image
    y2q = name == 'v13h'
    delivery = args.outputs / ('s20plus-lean-images' if y2q else 's22plus-lean-images') / name
    ap = (delivery / 'AP.tar.md5').read_bytes()
    equal('reference_ap', digest(ap), AP[name])
    analysis = ROOT / 'workspace/private/analysis'
    analysis.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=analysis, prefix='sealed-compare-') as tmp:
        work = Path(tmp)
        (work / 'tmp').mkdir()
        os.environ.update(TMPDIR=str(work / 'tmp'), TMP=str(work / 'tmp'), TEMP=str(work / 'tmp'),
                          GIT_OPTIONAL_LOCKS='0', MAKEFLAGS='-j6')
        boot, result = s20(work, delivery, ap) if y2q else s22(work, delivery, ap, name)
        identical('BOOT', (result / 'boot.img').read_bytes(), boot)
        if y2q:
            identical('AP', (result / 'AP.tar.md5').read_bytes(), ap)
        print(f'PASS {name} AP={AP[name]} bytes={len(ap)} BOOT={digest(boot)} bytes={len(boot)}')


if __name__ == '__main__':
    main()
