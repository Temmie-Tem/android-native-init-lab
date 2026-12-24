"""Private H0 replay. No runner call, station contact, grant or live task edit."""
from pathlib import Path
import unittest

from away_reservations import check_away_reservations, effective, nodes, resolve, SRC
from prepare import RDX, RDX_NODE, uncovered
from s22plus_native_records_v3 import read

BASE=SRC.parents[2].parent/'android-native-init-lab/workspace/private/outputs/s22plus-lean-images'


class Away(unittest.TestCase):
    def test_linux_reservation_semantics(self):
        try:
            tree=nodes(resolve('s22-armed')/'dtb')
        except FileNotFoundError:
            self.skipTest('retained intact FYG8 DTB required')
        self.assertEqual(uncovered([RDX],effective(tree)),[])
        first=tree[RDX_NODE]
        for changed in [dict(first,reg=bytes(16)+first['reg']),dict(first,status=b'disabled\0'),
                        dict(first,reusable=b''),{'reg':first['reg']}]:
            self.assertEqual(uncovered([RDX],effective(tree|{RDX_NODE:changed})),[RDX])
        for node in ('/','/reserved-memory'):
            for key in ('#address-cells','#size-cells'):
                wrong=tree[node]|{key:bytes(4)+tree[node][key]}
                with self.assertRaisesRegex(ValueError,'bytes value=8 limit=4'):
                    effective(tree|{node:wrong})

    def test_intact_and_released(self):
        for name in ('mem-a','mem-b','mem-c','server5-73'):
            with self.subTest(name=name):
                task=BASE/name/'task.json'
                if not task.is_file():
                    self.skipTest(f'{name} retained AP and task required')
                if name=='mem-a':
                    self.assertEqual(check_away_reservations(read(task)),
                                     '2c9f4152421d4dd3be316aa7224b8daa85d1bfdb5ac5ea1b3059171b618e7e19')
                else:
                    with self.assertRaisesRegex(ValueError,'away_uncovered_bytes value=181403648 limit=0'):
                        check_away_reservations(read(task))

    def test_missing(self):
        with self.assertRaisesRegex(ValueError,'check=away_decode'):
            check_away_reservations({})


if __name__=='__main__':
    unittest.main()
