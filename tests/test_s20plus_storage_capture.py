"""In-memory GPT images and a fake shell-v2 transport only."""
from contextlib import nullcontext
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zlib

SCRIPTS = Path(__file__).resolve().parents[1]/'workspace/public/src/scripts/revalidation'
with patch.object(sys, 'path', [str(SCRIPTS), *sys.path]):
    import s20plus_storage_capture as gpt


def image(bs=4096, *, count=41, backup=None, overlap=False, duplicate=False):
    length = 512
    back = length - (9 if bs == 4096 else 33) if backup is None else backup
    data = bytearray(bs * length)
    data[510:512] = b'\x55\xaa'
    data[450] = 0xee
    table = bytearray(count * 128)
    parts = {23: (64, 16), 37: (79 if overlap else 96, 350)}
    for i, (start, blocks) in parts.items():
        name = 'userdata' if i == 37 else 'boot'
        uid = 1 if duplicate else i
        struct.pack_into('<16s16sQQQ72s', table, (i-1)*128, b'T'*16, bytes([uid])*16,
                         start, start+blocks-1, 0, name.encode('utf-16le'))
    for cur, alt, array in [(1, length-1, 2), (length-1, 1, back)]:
        data[array*bs:array*bs+len(table)] = table
        struct.pack_into('<8sIIIIQQQQ16sQIII', data, cur*bs, b'EFI PART', 65536, 92, 0, 0,
                         cur, alt, 48, 463, b'D'*16, array, count, 128, zlib.crc32(table))
        crc_header(data, cur*bs)
    disk = dict(logical=bs, blocks=length, parts=parts)
    return disk, data


def crc_header(data, offset):
    struct.pack_into('<I', data, offset+16, 0)
    struct.pack_into('<I', data, offset+16, zlib.crc32(data[offset:offset+92]))


def reader(data, bs=4096):
    return lambda label, spans: b''.join(data[s*bs:(s+n)*bs] for s, n in spans)


def census():
    rows = []
    for num, device in enumerate(('sda', 'sdc', 'sdb', 'sdd')):
        rows += [f'disk {gpt.HOST}/host2/target2:0:0/2:0:0:{num}/block/{device} 8:{num*16} 4096 4096 4096',
                 f'part {device}23 512 128', f'part {device}37 768 2800']
    return ('\n'.join(rows) + f"""
link boot /dev/block/sda23
link userdata /dev/block/sda37
prop ro.crypto.state=encrypted
prop ro.crypto.type=file
prop ro.crypto.metadata.enabled=
mounted 253:7 /sys/devices/virtual/block/dm-7 {gpt.HOST}/host2/target2:0:0/2:0:0:0/block/sda/sda37 f2fs
stat 4096 320 120 90 f2f52010
""").encode()


class StorageCapture(unittest.TestCase):
    def test_iyc2_tail32(self):
        # Measured geometry, synthetic contents. Materialize only the metadata.
        for lu, (total, slots) in enumerate(((62458880, 44), (2048, 4), (2048, 4), (15360, 40))):
            with self.subTest(lu=lu):
                last, backup, bs = total-1, total-33, 4096
                i, start = (37, 3015168) if not lu else (1, 6)
                entries = bytearray(slots*128)
                struct.pack_into('<16s16sQQQ72s', entries, (i-1)*128, b'T'*16, b'P'*16,
                                 start, backup-1, 0, 'test'.encode('utf-16le'))
                heads = bytearray(3*bs)
                for offset, cur, alt, array in ((bs, 1, last, 2), (2*bs, last, 1, backup)):
                    struct.pack_into('<8sIIIIQQQQ16sQIII', heads, offset, b'EFI PART', 65536,
                                     92, 0, 0, cur, alt, 6, backup-1, b'D'*16, array,
                                     slots, 128, zlib.crc32(entries))
                    crc_header(heads, offset)
                disk = dict(logical=bs, blocks=total, parts={i: (start, backup-start)})
                blocks = 2 if lu in (0, 3) else 1
                arrays = entries.ljust(blocks*bs, b'\0') * 2
                requests = []

                def fetch(label, spans):
                    requests.append((label, spans))
                    return heads if label == 'headers' else arrays

                parsed = gpt.inspect(disk, fetch)
                self.assertEqual(parsed['entries'][i]['last'], total-34)
                self.assertEqual(requests, [('headers', [(0, 2), (last, 1)]),
                                            ('arrays', [(2, blocks), (backup, blocks)])])

    def test_array_limits_before_io(self):
        # Valid CRCs. Isolate last-33, usable overlaps at either end, header
        # overlap, and an unpublished-in-GPT but kernel-visible partition.
        for start, lo, hi, extra in ((478, 48, 463, False), (479, 48, 479, False),
                                     (479, 3, 463, False), (510, 48, 463, False),
                                     (479, 48, 463, True)):
            disk, data = image()
            if extra:
                disk['parts'][38] = (480, 1)
            for off in (4096, 511*4096):
                struct.pack_into('<QQ', data, off+40, lo, hi)
                if off != 4096:
                    struct.pack_into('<Q', data, off+72, start)
                crc_header(data, off)
            calls = []
            with self.assertRaisesRegex(ValueError, 'array bounds|published partition'):
                gpt.inspect(disk, lambda label, r: calls.append(label) or reader(data)(label, r))
            self.assertEqual(calls, ['headers'])

    def test_headers_arrays_and_rounded_blocks(self):
        for bs, count in ((4096, 41), (512, 128)):
            disk, data = image(bs, count=count, duplicate=True)
            digest = hashlib.sha256(data).digest()
            result = gpt.inspect(disk, reader(data, bs))
            self.assertEqual(result['entries'][37]['last'], 445)
            self.assertEqual(result['repeated_guid_at'], [37])
            self.assertEqual(len(result['free']), count-2)
            self.assertTrue(result['pmbr_ee'])
            self.assertEqual(hashlib.sha256(data).digest(), digest)

    def test_crc_and_mirror(self):
        for sector in (1, 2, 503, 511):
            disk, data = image()
            data[sector*4096 + 16] ^= 1
            with self.assertRaises(gpt.InvalidGPT):
                gpt.inspect(disk, reader(data))
        for pos in (24, 32, 40, 56, 80, 84):
            disk, data = image()
            data[511*4096+pos] ^= 1
            crc_header(data, 511*4096)
            with self.assertRaises(gpt.InvalidGPT):
                gpt.inspect(disk, reader(data))

    def test_valid_individual_crcs_but_different_arrays(self):
        disk, data = image()
        data[503*4096+22*128+16] ^= 1
        table = data[503*4096:503*4096+41*128]
        struct.pack_into('<I', data, 511*4096+88, zlib.crc32(table))
        crc_header(data, 511*4096)
        with self.assertRaises(gpt.InvalidGPT):
            gpt.inspect(disk, reader(data))

    def test_no_unchecked_pointer_read(self):
        for pointer in (0, 2, 96, 470, 510, 512, 2**64-1):
            disk, data = image()
            struct.pack_into('<Q', data, 511*4096+72, pointer)
            crc_header(data, 511*4096)
            calls = []
            with self.assertRaises(gpt.InvalidGPT):
                gpt.inspect(disk, lambda label, r: calls.append(label) or reader(data)(label, r))
            self.assertEqual(calls, ['headers'])

    def test_overlap_short_and_sysfs(self):
        disk, data = image(overlap=True)
        with self.assertRaisesRegex(gpt.InvalidGPT, 'overlap'):
            gpt.inspect(disk, reader(data))
        disk, data = image()
        with self.assertRaisesRegex(ValueError, 'short'):
            gpt.inspect(disk, reader(data[:-1]))
        disk['parts'][37] = (96, 349)
        with self.assertRaisesRegex(ValueError, 'kernel'):
            gpt.inspect(disk, reader(data))
        disk['parts'][37] = (96, 408)
        with self.assertRaisesRegex(ValueError, 'published'):
            gpt.inspect(disk, reader(data))

    def test_inventory_fail_closed(self):
        for old, new in [(b'1d84000', b'1d85000'), (b'sdd', b'sdi'), (b'sdc', b'sda'),
                         (b'2:0:0:1/', b'2:0:0:0/'), (b'sda37 768', b'sda37 769'),
                         (b'120 90', b'120 150'), (b'4096 4096 4096', b'4096 2048 4096'),
                         (b'/dev/block/sda37', b'/dev/block/sdb37')]:
            with self.assertRaises(ValueError):
                gpt.inventory(census().replace(old, new))
        with self.assertRaises(ValueError):
            gpt.inventory(b'\n'.join(l for l in census().splitlines() if b'sdd' not in l))

    def test_mounted_backing(self):
        source = b'/sys/devices/virtual/block/dm-7'
        direct = census().split(source + b' ')[1].split()[0]
        self.assertEqual(gpt.inventory(census().replace(source, direct))['userdata']['source'],
                         direct.decode())
        for bad in (census().replace(b'sda37 f2fs', b'sda23 f2fs'),
                    census().replace(source, b'/sys/devices/virtual/block/loop0')):
            with self.assertRaisesRegex(ValueError, 'unbound'):
                gpt.inventory(bad)

    def test_complete_fixed_scripts_with_simulated_transport(self):
        _, data = image()
        calls = []

        def run(label, script, maximum):
            cmd = gpt.PRE.replace('BOOT_HASH', '0'*64) + script
            subprocess.run(['bash', '-n'], input=cmd.encode(), check=True)
            self.assertNotRegex(cmd, r'\b(of=|mount |reboot|sync |blockdev|setprop|mknod|chmod|rm )')
            self.assertLess(len(cmd), 4000)
            calls.append(label)
            if label in ('inventory', 'final'):
                return census()
            name = label.split('-')[0]
            self.assertIn(f'd=/dev/block/{name}\n', script)
            spans = [(int(a), int(n)) for a, n in re.findall(
                r'dd bs=4096 skip=(\d+) count=(\d+) status=none <&3', script)]
            self.assertEqual(spans, [(0, 2), (511, 1)] if label.endswith('headers') else [(2, 2), (503, 2)])
            self.assertEqual(script.count('exec 3<"$d"'), 2)
            raw = reader(data)(label, spans)
            self.assertLessEqual(len(raw), maximum)
            return raw

        result = gpt.collect(run)
        self.assertEqual(len(calls), 10)
        self.assertFalse(result['unverified'])
        self.assertEqual(result['disks']['sdc']['lun'], 1)
        self.assertEqual(result['userdata']['used_bytes'], 200*4096)
        self.assertEqual(result['crypto']['ro.crypto.type'], 'file')

    def test_incomplete_lu_and_lost_identity(self):
        _, data = image()

        def run(label, script, maximum):
            if label in ('inventory', 'final'):
                return census()
            if label == 'sdd-headers':
                return bytes(12288)
            return reader(data)(label, [(0, 2), (511, 1)] if label.endswith('headers') else [(2, 2), (503, 2)])

        self.assertEqual(gpt.collect(run)['unverified'], {'sdd':'GPT format'})
        for old, new in ((b'dm-7', b'dm-8'), (b'253:7', b'253:8'), (b'file', b'block'),
                         (b'320 120', b'310 120'), (b'f2fs\nstat 4096 320 120 90 f2f52010',
                                                   b'ext4\nstat 4096 320 120 90 ef53')):
            with self.assertRaisesRegex(ValueError, 'inventory changed'):
                gpt.collect(lambda label, *args: census().replace(old, new)
                            if label == 'final' else run(label, *args))
        gpt.collect(lambda label, *args: census().replace(b'120 90', b'119 89')
                    if label == 'final' else run(label, *args))
        with self.assertRaisesRegex(ValueError, 'lost'):
            def disconnected(label, *args):
                if label == 'sda-headers':
                    raise ValueError('lost')
                return run(label, *args)
            gpt.collect(disconnected)

    def test_operator_entry_with_offline_stubs(self):
        with patch.object(sys, 'path', [str(SCRIPTS), *sys.path]):
            import s20plus_lean as lean
        prior = '1'*32
        _, data = image()

        def transport(tool, args, folder, label, guard, **kwargs):
            guard()
            self.assertEqual(args[:-1], ['-s', 'fixture', 'shell', '-T', 'su', '-c'])
            self.assertIn('a'*64, args[-1])
            if label in ('inventory', 'final'):
                return census()
            return reader(data)(label, [(0, 2), (511, 1)] if label.endswith('headers') else [(2, 2), (503, 2)])

        scratch = SCRIPTS.parents[3]/'private/scratch'
        with tempfile.TemporaryDirectory(dir=scratch) as tmp:
            root = Path(tmp)
            output = root/'capture-checkout'
            (output/'workspace/private').mkdir(parents=True)
            src = root/lean.RUNS/prior
            src.mkdir(parents=True)
            lean.publish(src/'result.json', dict(evidence=str(src.relative_to(root)),
                         status='ANDROID_CLOSED_HEALTHY', target=dict(topology=lean.LANE, serial_sha256='test')))
            good = ('fixture', 'a'*64, 'generation')
            with (patch.multiple(lean, ROOT=root, OWNER=root/'owner', CAMPAIGN_GUARD=root/'campaign',
                                 _selected=lambda: None, _tool=lambda name: nullcontext(),
                                 _serial=lambda: 'test', _read=transport),
                  patch.object(lean.lean_boot, 'session', return_value=nullcontext()),
                  patch.object(lean, '_android', side_effect=[good, good, good, ('fixture', 'b'*64, 'generation')]),
                  patch.object(gpt, 'OUTPUT_ROOT', output), patch.object(gpt.os, 'umask'), patch('builtins.print')):
                gpt.capture(prior)
                with self.assertRaisesRegex(ValueError, 'bracket'):
                    gpt.capture(prior)
                lean.OWNER.touch()
                with self.assertRaisesRegex(ValueError, 'busy'):
                    gpt.capture(prior)
            self.assertFalse(list(root.glob('workspace/private/runs/s20-gpt-*')))
            (out,) = output.glob('workspace/private/runs/s20-gpt-*/inventory.json')
            self.assertEqual(out.stat().st_mode & 0o777, 0o400)
            self.assertEqual(out.parent.stat().st_mode & 0o777, 0o700)
            self.assertEqual(len(json.loads(out.read_bytes())['disks']), 4)


if __name__ == '__main__':
    unittest.main()
