"""No real procfs, network, clock, private station or installer required."""
from contextlib import nullcontext
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

BASE=Path(__file__).resolve().parents[3]/'platform/base_v2'
with patch.object(sys,'path',[str(BASE/'resident_ram'),str(BASE/'diskroot'),*sys.path]):
    import slot_pc
    import server5_pc as pc
    from server5_history import live_memory


class Memory(unittest.TestCase):
    @patch.object(os,'getpid',return_value=1234)
    def test_numeric_only(self,_):
        with TemporaryDirectory() as temp:
            p=Path(temp)
            (p/'meminfo').write_text('Slab: 40604 kB\nSUnreclaim: 123 kB\nShmem: 345 kB\n'
                                     'Cached: 9000 kB\nOther: nonnumeric\n')
            (p/'uptime').write_text('301.9 250.0\n')
            for i in [*range(20),os.getpid()]:
                path=p/str(i)
                path.mkdir(exist_ok=True)
                (path/'status').write_text(f'Name: example\nVmRSS: {9999 if i==os.getpid() else i} kB\n')
            (p/'20').mkdir()   # One process disappeared between listing and open.
            journal=p/'logs'/'machine'
            journal.mkdir(parents=True)
            f=journal/'system.journal'
            f.write_bytes(b'0'*8192)
            (journal/'unrelated').write_bytes(b'1'*8192)
            v=live_memory(p,journal.parent)
            self.assertEqual((v['top_pid'],v['top_rss_kib'],v['reader_rss_kib']),(19,19,9999))
            self.assertEqual(v['live_uptime_s'],301)
            self.assertEqual((v['live_slab_kib'],v['sunreclaim_kib'],v['shmem_kib']),(40604,123,345))
            self.assertEqual(v['journal_kib'],f.stat().st_blocks//2)
            self.assertTrue(all(type(x) is int for x in v.values()))
            self.assertEqual(v['sreclaimable_kib'],-1)
            self.assertEqual(live_memory(p/'gone',p/'gone')['top_rss_kib'],-1)

    def test_watch(self):
        with TemporaryDirectory() as temp:
            p=Path(temp)
            proof=Mock()
            session=(['fixture'],None,p,None,21600,proof)
            tick=0
            def sleep(delay):
                nonlocal tick
                tick+=delay
            exports=[]
            pulls=[]
            def remote(argv,**kwargs):
                cmd=argv[-1]
                if cmd=='labctl export':
                    exports.append(tick)
                    return b'tar'
                if cmd=='s22-health memory':
                    pulls.append(tick)
                    if len(pulls)==2:
                        raise pc.sp.TimeoutExpired('fixture',12)
                    return b'minute=0 live_slab_kib=33348\n'
                if cmd.startswith('head -1'):
                    return b'66.0 0.0\n'+b'S5 minute=0 uptime_s=64 remaining_s=21600'.ljust(447)+b'\n'
                return b'ready\n'
            with patch.object(pc,'connect',return_value=nullcontext(session)) as connect, \
                 patch.object(pc.sp,'check_output',side_effect=remote),patch.object(pc.pc,'inspect'), \
                 patch.object(pc.time,'sleep',sleep),patch.object(pc.time,'monotonic',lambda:tick), \
                 patch('builtins.print'):
                slot_pc.main(['--profile','server5-73m','usb','watch'])
            connect.assert_called_once_with('server5-73m','usb')
            self.assertEqual(exports,[0]+[s-2 for s in pc.schedule(21600,2)])
            self.assertEqual(pulls,[0]+list(range(298,21598,300)))
            self.assertEqual(proof.call_count,84)
            log,=p.glob('memory-*.txt')
            self.assertEqual(len(log.read_bytes().splitlines()),71)
            self.assertEqual(len(list(p.glob('export-*.tar'))),13)

    def test_proof_failure_stops_before_pull(self):
        with TemporaryDirectory() as temp:
            work=Path(temp)
            history=b'66 0\n'+b'S5 minute=0 uptime_s=64 remaining_s=21600'.ljust(447)+b'\n'
            with patch.object(pc.sp,'check_output',side_effect=[b'ready\n',b'',history,b'tar']) as remote, \
                 patch.object(pc.pc,'inspect'),patch('builtins.print'), \
                 self.assertRaisesRegex(ValueError,'station changed'):
                pc.watch(['fixture'],work,21600,False,Mock(side_effect=ValueError('station changed')),memory=True)
            self.assertEqual(remote.call_args.args[0][-1],'labctl export')
            self.assertFalse(list(work.glob('memory-*.txt')))

    def test_no_downgrade(self):
        for args in (['--profile','server5-73m','repack','server5-x'],
                     ['--profile','server5','repack','server5-73m']):
            with self.assertRaisesRegex(ValueError,'repack_kernel'):
                slot_pc.main(args)


if __name__=='__main__':
    unittest.main()
