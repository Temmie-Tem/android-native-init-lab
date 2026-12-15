"""V2 diagnostic protocol and replay tests. No emulator, phone, network or old owner required."""
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch

HERE = Path(__file__).resolve().parents[1] / 'workspace/public/src/platform/observer'
with patch.object(sys, 'path', [str(HERE), *sys.path]), patch.dict(sys.modules):
    import common as c
    import study
    import virt
    import transport
    import verify


RUN = '1'*32
BOOT = '2'*32
NONCE = '3'*32
N = c.NS
BODY = 327017
SENT = BODY+len(c.HEADER)


def sample(seq, **changes):
    now = seq*1000
    data = dict.fromkeys(c.FIELDS, 0)
    data.update(seq=seq, ms=now, sampled=now-20, request=8, written=SENT, tcp_valid=1,
                acked=SENT, state=1, rto=203000, carrier=1,
                wlan=-1, battery=-1, temp=-1, clock=-1, kernel_errors=-1)
    assert not set(changes)-data.keys()
    data.update(changes)
    return c.encode(list(data.values()))


class Frames(unittest.TestCase):
    def test_role_rotation(self):
        line = f'LAB1 observe {RUN} {BOOT}\n'.encode()
        self.assertEqual(c.hello(line,'observe',RUN),BOOT)
        for raw,role,run in [(line,'control',RUN),(line,'observe',NONCE),(line[:-1],'observe',RUN),
                             (line+b'\n','observe',RUN)]:
            with self.assertRaises(ValueError):
                c.hello(raw,role,run)

    def test_numeric_only(self):
        for bad in (dict(carrier=2),dict(ms=True),dict(event=10),dict(request=9),
                    dict(acked=-1),dict(acked=SENT*9),dict(wlan=0),dict(battery='path'),
                    dict(sampled=1),dict(sampled=0),dict(sampled=1100),dict(tcp_valid=0)):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                c.unpack(sample(1,**bad))
        for raw in (b'{}\n',b'[]\n',b'[0]\n',b'x'*513,sample(1)[:-1],sample(1)+sample(2)):
            with self.assertRaises(ValueError):
                c.unpack(raw)

    def test_sender_and_saturated_path(self):
        reader = c.Observer()
        reader.receive(sample(1),N)
        reader.receive(sample(2),2*N)
        self.assertEqual(verify.diagnose(reader,2*N,BODY,8),'sender-stall-pattern')
        self.assertEqual(verify.diagnose(reader,2*N,BODY,7),'unknown')
        self.assertEqual(verify.diagnose(reader,5*N,BODY,8),'unknown')
        reader.receive(sample(3,written=SENT+100,unacked=1,notsent=20),3*N)
        self.assertEqual(verify.diagnose(reader,3*N,BODY,8),'unknown')
        reader.receive(sample(4,written=SENT+100,unacked=1,notsent=20,retrans=1),4*N)
        self.assertEqual(verify.diagnose(reader,4*N,BODY,8),'downstream-stall-pattern')
        self.assertEqual(verify.diagnose(reader,4*N,c.SIZE,8),'unknown')

    def test_ring_and_gap(self):
        reader = c.Observer()
        for i in range(1,65):
            reader.receive(sample(i),i*N)
        self.assertEqual((reader.ring[0][1]['seq'],len(reader.ring)),(34,31))
        reader.receive(sample(66,drops=1),66*N)
        self.assertTrue(reader.degraded)
        self.assertEqual(verify.diagnose(reader,66*N,BODY,8),'unknown')

    def test_duplicate_gap_rate(self):
        for raw,at in ((sample(1),2*N),(sample(2),N),(sample(3),3*N),
                       (sample(2,ms=1900,sampled=1800),2*N)):
            reader = c.Observer()
            reader.receive(sample(1),N)
            with self.assertRaises(ValueError):
                reader.receive(raw,at)
        reader = c.Observer()
        for i in range(1,5):
            reader.receive(sample(i,event=1),i*N)
        with self.assertRaises(ValueError):
            reader.receive(sample(5,event=1),5*N)

    def test_clock_domains(self):
        reader = c.Observer()
        reader.receive(sample(1),2000*N)
        reader.receive(sample(2),2001*N)
        self.assertFalse(reader.degraded)
        reader.receive(sample(3),2005*N)
        self.assertTrue(reader.degraded)


class Cancellation(unittest.TestCase):
    def test_record_first_and_never_replay(self):
        for error in (None,TimeoutError()):
            order = []
            def send(data):
                self.assertEqual(data,f'CANCEL {RUN} {BOOT} {NONCE} 8\n'.encode())
                order.append('send')
                if error:
                    raise error
            channel = Mock(sendall=send)
            action = c.Cancellation(RUN,BOOT,NONCE,8)
            def call():
                action.send(lambda:order.append('pre'),channel)
            if error:
                with self.assertRaises(TimeoutError):
                    call()
            else:
                call()
            with self.assertRaises(ValueError):
                call()
            self.assertEqual(order,['pre','send'])

    def test_simultaneous_request(self):
        action = c.Cancellation(RUN,BOOT,NONCE,8)
        channel = Mock()
        errors = []
        gate = threading.Barrier(8)
        def go():
            gate.wait(timeout=2)
            try:
                action.send(lambda:None,channel)
            except ValueError:
                errors.append(True)
        tasks = [threading.Thread(target=go) for _ in range(8)]
        for t in tasks:
            t.start()
        for t in tasks:
            t.join(2)
        self.assertEqual(len(errors),7)
        channel.sendall.assert_called_once()

    def test_writer_stall_cannot_hold_abort(self):
        waiting,release = threading.Event(),threading.Event()
        def stall(fd):
            waiting.set()
            release.wait(3)
        with tempfile.TemporaryDirectory() as d, patch.object(transport.os,'fsync',stall):
            log = transport.Evidence(Path(d)/'journal')
            log.record('cont',0)
            try:
                self.assertTrue(waiting.wait(2))
                channel = Mock()
                c.Cancellation(RUN,BOOT,NONCE,8).send(lambda:log.record('pre-abort',[8,BODY]),channel)
                channel.sendall.assert_called_once()
                self.assertFalse(release.is_set())
            finally:
                release.set()
                log.close()


class Replay(unittest.TestCase):
    def test_compile_inputs_are_pinned(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)
            for name in virt.GUEST_GO:
                (path/name).touch()
            self.assertEqual([p.name for p in virt.sources(path)],list(virt.GUEST_GO))
            (path/'extra.go').touch()
            with self.assertRaises(ValueError):
                virt.sources(path)
            (path/'extra.go').unlink()
            (path/'worker.go').unlink()
            with self.assertRaises(ValueError):
                virt.sources(path)

    def test_invalid_cadence_does_not_poison_accepted_evidence(self):
        pins = {k:str(i)*64 for i,k in enumerate(c.ROLES)}
        launch = dict(opened=1,pins=pins)
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'journal'
            log = transport.Evidence(path)
            reader = c.Observer()
            for k in c.ROLES:
                log.record('bind',[k,RUN,BOOT,pins[k]])
            t = log.record('cont',0)
            log.record('http',[1,c.SIZE,t+1,t+2,'ok'])
            log.record('obs',sample(1).decode(),reader=reader)
            with self.assertRaises(ValueError):
                log.record('obs',sample(2,ms=1994,sampled=1980).decode(),reader=reader)
            log.record('observer-rejected',reader.seq)
            end = log.record('final','FINAL 0 NORMAL\n')
            log.close()
            wire = path.read_bytes()
            self.assertEqual(log.frames,1)
            self.assertNotIn(b'1994',b''.join(json.loads(x)[2].encode() for x in wire.splitlines()
                                              if json.loads(x)[1]=='obs'))
            result = verify.journal(wire,dict(case='invalid',run=RUN,request=1),launch,end,
                                    BOOT,[(1,'ACK 0')],{})
            self.assertEqual((result['receipt'],result['observation']),('received','unknown'))

    def test_data_only(self):
        recipe = dict(schema='v2-observer-lab-1',cases=[dict(id='one',case='sender',cut=3)])
        a = study.describe(recipe)
        recipe['cases'][0]['request'] = 5
        b = study.describe(recipe)
        self.assertNotEqual(a['recipe'],b['recipe'])
        self.assertEqual(a['capability'],b['capability'])
        self.assertFalse(b['device_authority'])
        for change in (dict(request=True),dict(request=0),dict(cut=c.SIZE),dict(id='../x'),
                       dict(case='physical'),dict(approval='anything'),dict(seconds=41)):
            invalid = dict(recipe,cases=[dict(recipe['cases'][0],**change)])
            with self.assertRaises(ValueError):
                study.plan(invalid)
        with self.assertRaises(ValueError):
            study.plan(dict(recipe,cases=recipe['cases']*2))

    def test_guard_only(self):
        head = f'OBS1 1 START {RUN} {BOOT}\nOBS1 20 ACK 0\nOBS1 5020 CONTROL_LOST\n'
        unit = dict(case='common-loss')
        verify.times((head+'OBS1 32020 GUARD_EXPIRED\n').encode(),unit,RUN)
        for tail in ('OBS1 32000 FINAL_SENT\n','OBS1 10000 GUARD_EXPIRED\n',''):
            with self.assertRaises(ValueError):
                verify.times((head+tail).encode(),unit,RUN)

    def test_receipt_is_not_telemetry(self):
        pins = {k:str(i)*64 for i,k in enumerate(c.ROLES)}
        launch = dict(opened=N,pins=pins)
        events = [[N+i+1,'bind',[k,RUN,BOOT,pins[k]]] for i,k in enumerate(c.ROLES)]
        events.extend([[2*N,'cont',0],[3*N,'http',[1,c.SIZE,2*N+1,3*N-1,'ok']],
                      [4*N,'obs',sample(1).decode()],[5*N,'control-lost',1]])
        spec = dict(case='missing-final',run=RUN,request=1)
        def parse(items):
            return verify.journal(b''.join(map(c.encode,items)),spec,launch,6*N,BOOT,[(1,'ACK 0')],{})
        self.assertEqual(parse(events)['receipt'],'unknown')
        for bad in (events[:-1],events+[[5*N+1,'final','FINAL 0 NORMAL\n']],
                    events[1:],[[N+1,'bind',['control',RUN,NONCE,pins['control']]],*events[1:]],
                    [*events[:-1],[4*N+1,'obs',sample(1).decode()],events[-1]]):
            with self.assertRaises(ValueError):
                parse(bad)


if __name__=='__main__':
    unittest.main()
