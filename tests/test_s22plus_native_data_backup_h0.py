"""Protocol, independent comparison and partial-capture cases for the offline model."""
import hashlib
import io
from pathlib import Path
import struct
import tempfile
import unittest
from mainline.s22plus_native_data_backup_h0 import model_receive as reader

def header(number, rows):
    return b'S22BKH01' + struct.pack('<II', number, len(rows)) + b''.join(
        struct.pack('<II', start, count) for start, count in rows)

class CaptureTests(unittest.TestCase):
    block = b'q' * reader.BLOCK_BYTES
    rows = [(1, 1)]

    def capture(self, directory, second=None, tail=b'S22BKEND', digest=None):
        frame = header(1, self.rows) + self.block
        if second is None:
            second = header(2, self.rows) + self.block
        expected = hashlib.sha256(struct.pack('<QQ', 1, 1) + self.block).hexdigest()
        return reader.receive(io.BytesIO(frame + second + tail), directory/'partial.ext4', digest or expected)

    def test_two_pass_copy_and_dest_exclusion(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self.assertEqual(self.capture(folder)['blocks'], 1)
            with (folder/'partial.ext4').open('rb') as f:
                self.assertEqual(f.read(reader.BLOCK_BYTES), bytes(reader.BLOCK_BYTES))
                self.assertEqual(f.read(reader.BLOCK_BYTES), self.block)
            with self.assertRaises(FileExistsError):
                self.capture(folder)

    def test_bad_extent_layouts_and_budget(self):
        for row in [[(0, 0)], [(reader.BLOCKS, 1)], [(1, 2), (2, 1)],
                    [(2, 1), (1, 1)], [(2, 1), (3, 1)], [(32767, 2)],
                    [(g*32768, 32768) for g in range(65)]]:
            with self.subTest(rows=row[:2]), self.assertRaises(ValueError):
                reader.ranges(io.BytesIO(header(1, row)), 1)

    def test_second_pass_rejections(self):
        for second in [header(1, self.rows), header(2, [(2, 1)]),
                       header(2, self.rows) + b'x' * reader.BLOCK_BYTES,
                       header(2, self.rows) + self.block[:-1]]:
            with tempfile.TemporaryDirectory() as tmp, self.assertRaises(ValueError):
                self.capture(Path(tmp), second=second, tail=b'')

    def test_untrusted_digest_truncation_and_trailing_data(self):
        for kw in [dict(digest='0'*64), dict(tail=b''), dict(tail=b'S22BKENDX')]:
            with tempfile.TemporaryDirectory() as tmp, self.assertRaises(ValueError):
                self.capture(Path(tmp), **kw)
