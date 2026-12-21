"""Offline one-shot BV21 station and evidence boundaries. Synthetic requests only."""
import hashlib
import hmac
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import MagicMock, patch
import uuid
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec

ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/"workspace/public/src"
with patch.object(sys,"path",[str(SRC),str(SRC/"scripts/revalidation"),str(SRC/"platform/soak12h"),*sys.path]), patch.dict(sys.modules):
    import s22plus_early_station_v1 as station
    import s22plus_v2_attended_registry as registry
    import s22plus_mainline_access_v1 as access
    import mainline
    import mainline.s22plus_root_handoff_h0 as handoff
    from mainline.s22plus_root_handoff_h0 import m4_collect
    import bv21
    import s22plus_soak12h_owner_v1 as owner

KEY=bytes(range(32))
BOOT=str(uuid.UUID(int=123))
STAMP=50000


def packet(boot=BOOT,stamp=STAMP):
    raw=b"BV2ROUTE"+boot.encode()+b"x"*12+stamp.to_bytes(8,"big")
    return raw+hmac.digest(KEY,raw,"sha256")


class Datagram:
    def __init__(self,folder,request):
        self.folder,self.request,self.sent=folder,request,[]

    def recvfrom(self,limit):
        return self.request[:limit],("fixture",123)

    def settimeout(self,seconds):
        assert seconds>0

    def sendto(self,data,addr):
        record=station.read(self.folder/"route-consumed.json")
        assert record["raw"]==self.request.hex()
        self.sent.append(data)
        return len(data)


class Permit(unittest.TestCase):
    def setUp(self):
        self.folder=Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        key=self.folder/"fixture"
        key.write_bytes(KEY)
        self.value=dict(wifi_key=station.pin(key))
        self.bound=dict(from_ns=station.clock(),end_ns=station.clock()+10**10)

    def consume(self,udp,guard=lambda:None):
        return station.consume_route(udp,self.value,self.folder,guard,self.bound,virtual=True)

    def test_second_boot_and_repeat_receive_no_reply(self):
        udp=Datagram(self.folder,packet())
        self.assertEqual(self.consume(udp),BOOT)
        self.assertEqual(udp.sent,[hmac.digest(KEY,b"BV2ALLOW"+packet()[8:64],"sha256")])
        for req in (packet(),packet(str(uuid.UUID(int=124)))):
            later=Datagram(self.folder,req)
            with self.assertRaises(FileExistsError):
                self.consume(later)
            self.assertFalse(later.sent)

    def test_stop_after_consumption_is_final(self):
        udp=Datagram(self.folder,packet())
        def guard():
            if (self.folder/"route-consumed.json").exists():
                raise ValueError("stop")
        with self.assertRaisesRegex(ValueError,"stop"):
            self.consume(udp,guard)
        with self.assertRaises(FileExistsError):
            self.consume(udp)
        self.assertFalse(udp.sent)

    def test_no_foreign_or_late_switch(self):
        for req in (packet(stamp=85000),packet(stamp=0),packet()[:-1],packet()+b"x",
                    b"BV2CLOSE"+packet()[8:],packet()[:-1]+bytes([packet()[-1]^1])):
            with self.subTest(size=len(req)), self.assertRaises(ValueError):
                self.consume(Datagram(self.folder,req))
        self.assertFalse((self.folder/"route-consumed.json").exists())

    def test_shutdown_requires_same_request(self):
        self.consume(Datagram(self.folder,packet()))
        station_info=dict(boot=BOOT,consumed=station.publish(self.folder/"consumed.json",dict(at=station.clock())))
        payload=b"BV2CLOSE"+packet()[8:64]+(43269000).to_bytes(8,"big")+(8642).to_bytes(4,"big")
        def save(body):
            station.publish(self.folder/"shutdown.json",dict(at=station.clock(),source="fixture",
                raw=(body+hmac.digest(KEY,body,"sha256")).hex()))
        def verify():
            return station.verify_shutdown(self.value,self.folder,self.bound,station_info,virtual=True)
        save(payload)
        self.assertEqual(verify()["kicks"],8642)
        (self.folder/"shutdown.json").unlink()
        save(payload[:44]+b"y"*12+payload[56:])
        with self.assertRaises(ValueError):
            verify()

    def test_signed_early_receipt_before_go(self):
        # A synthetic retained COM_USB boot with three diagnostic failures.
        import struct
        secret=ec.generate_private_key(ec.SECP256R1())
        cert=MagicMock()
        cert.public_key.return_value=secret.public_key()
        cert.fingerprint.return_value=hashlib.sha256(b"fixture").digest()
        value=dict(self.value,binding=self.value["wifi_key"],variant="BV21",study="BV2-30M")
        raw=bytearray(832)
        raw[0]=2
        raw[16:23]=bytes([21,2,26,110,0,1,7])
        raw[26]=1
        raw[28]=2
        raw[32:34]=bytes([1,3])
        struct.pack_into("<I",raw,36,1013)
        raw[40:42]=bytes([4,9])
        raw[45:48]=bytes([130,161,8])
        struct.pack_into("<IBBBB",raw,56,1000,0,1,1,170)
        struct.pack_into("<IBBBBBBBBB",raw,64,13,0,128,29,130,161,39,9,0,0)
        struct.pack_into("<IBBBBBBBBB",raw,80,1013,4,0,0,130,161,39,0,4,8)

        def signed(record,boot=BOOT):
            message=b"S22-FYG8-USB-ROUTE-v1"+cert.fingerprint()+KEY+boot.encode()+record
            sig=secret.sign(message,ec.ECDSA(hashes.SHA256()))
            return b"STAHEL01"+KEY*3+boot.encode()+record+bytes([len(sig)])+sig

        self.consume(Datagram(self.folder,packet()))
        hello=signed(raw)
        evidence={}
        boot,_=station.hello_info(value,cert,KEY,hello,evidence=evidence)
        receipt=evidence["early_mux"]
        self.assertEqual(receipt["decision"],"skip-initial")
        self.assertTrue(receipt["old_aggregate_veto"])
        station.check_route_boot(self.folder,value,self.bound,boot,True,receipt)
        changed=bytearray(hello)
        changed[140+56]^=1   # still a plausible time, but outside the signature
        with self.assertRaisesRegex(ValueError,"signature"):
            station.hello_info(value,cert,KEY,bytes(changed))
        for offset,wrong in ((23,1),(26,2),(27,1),(33,2),(60,1),(61,3),(62,0),(63,0)):
            forged=raw.copy()
            forged[offset]=wrong
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                station.hello_info(value,cert,KEY,signed(forged))
        late=raw.copy()
        struct.pack_into("<I",late,56,STAMP)
        for wrong in (signed(late),signed(raw,str(uuid.UUID(int=124)))):
            tls=MagicMock()
            tls.version.return_value="TLSv1.3"
            tls.session_reused=False
            tls.getpeercert.return_value=b"fixture"
            tls.recv.side_effect=[wrong[:973],wrong[973:]]
            with patch.object(station.secrets,"token_bytes",return_value=KEY), self.assertRaises(ValueError):
                station.exchange(tls,None,cert,value,self.folder,lambda:None,self.bound,virtual=True)
            tls.sendall.assert_called_once_with(b"STAREQ01"+KEY)
            self.assertFalse((self.folder/"consumed.json").exists())

    def test_foreign_boot_is_refused_before_station_authorization(self):
        self.consume(Datagram(self.folder,packet()))
        class Client:
            session_reused=False
            def version(self):
                return "TLSv1.3"
            def getpeercert(self,*_):
                return b"fixture"
            def fingerprint(self,*_):
                return hashlib.sha256(b"fixture").digest()
            def sendall(self,body):
                if not body.startswith(b"STAREQ01"):
                    raise AssertionError("foreign boot admitted")
        foreign=str(uuid.UUID(int=124))
        with patch.object(station,"exact",return_value=bytes(973)), patch.object(
                station,"hello_info",return_value=(foreign,bytes(32))), patch.object(
                station.secrets,"token_bytes",return_value=KEY):
            with self.assertRaisesRegex(ValueError,"USB boot differs"):
                station.exchange(Client(),None,Client(),dict(self.value,variant="BV21"),
                                 self.folder,lambda:None,self.bound,virtual=True)
        self.assertFalse((self.folder/"consumed.json").exists())

    def test_expired_window_cannot_authorize(self):
        self.bound.update(end_ns=0)
        with self.assertRaisesRegex(ValueError,"outside route window"):
            self.consume(Datagram(self.folder,packet()))
        self.assertFalse((self.folder/"route-consumed.json").exists())

    def test_live_observer_retains_the_authenticated_usb_tail(self):
        import test_s22plus_base_v2_registration as fixture
        body=bv21.probe.HEADER.pack(b"BV21",uuid.UUID(BOOT).bytes,1,5000,0)+fixture.sample(1)
        body+=hmac.digest(KEY,b"U"+body,"sha256")
        raw=f"HTTP/1.0 200 OK\r\nContent-Length: {len(body)}\r\n\r\n".encode()+body
        obs=owner.Observer(self.folder,KEY,lambda:None,None,uuid.UUID(BOOT).bytes)
        obs.protocol=bv21.Service
        obs.ring.boot=obs.boot
        with patch.dict(sys.modules,probe=bv21.probe):
            reply=obs.protocol.decode(raw,b"U",KEY)
        obs.ring.accept("U",reply)
        obs.log(end="U")
        with patch.object(owner.probe.Probe,"exchange",return_value=reply):
            obs.exchange("U",0)
        snapshot=station.read(self.folder/"usb-tail-00000001.json")
        self.assertEqual(snapshot["boot"],BOOT)
        self.assertEqual(snapshot["prefix_sha256"],hashlib.sha256(obs.trace.read_bytes()).hexdigest())
        self.assertEqual(snapshot["rows"][0]["voltage_uv"],3906250)

    def test_stalled_acm_never_holds_primary_or_stop(self):
        from contextlib import ExitStack
        for stall in ("import","publish"):
            for local_stop in (False,True):
                with self.subTest(stall=stall,stop=local_stop), ExitStack() as stack:
                    stack.enter_context(patch.dict(sys.modules, {
                        "mainline": mainline, "mainline.s22plus_root_handoff_h0": handoff,
                        "s22plus_mainline_access_v1":access}))
                    root=self.folder/(stall+str(local_stop))
                    root.mkdir()
                    entered,release,done=threading.Event(),threading.Event(),threading.Event()
                    module=MagicMock()
                    worker=station.acm_worker
                    def tracked(*args):
                        try:
                            worker(*args)
                        finally:
                            done.set()
                    def block(*args):
                        entered.set()
                        release.wait(3)
                        return module
                    def endpoint(net,manifest,arrival,live):
                        self.assertTrue(entered.wait(1))
                        self.assertFalse(done.is_set())
                        if local_stop:
                            (net.parent/"STOP").touch()
                        live()
                        raise ValueError("primary reached")
                    def mock(lib,name,**kw):
                        return stack.enter_context(patch.object(lib,name,**kw))
                    now=station.clock()
                    mock(station,"owner",return_value=dict(host_boot="fixture",from_ns=now-11*station.NS,
                         end_ns=now+100*station.NS,diagnostic_end_ns=now+300*station.NS))
                    mock(station,"host_boot",return_value="fixture")
                    mock(station,"tls_context",return_value=(None,None))
                    mock(station,"receiver")
                    mock(station,"consume_route")
                    mock(station,"acm_worker",side_effect=tracked)
                    mock(station,"load_acm",side_effect=block if stall=="import" else ImportError())
                    mock(station,"publish",side_effect=block if stall=="publish" else None)
                    mock(m4_collect,"wait_endpoint",side_effect=endpoint)
                    mock(m4_collect,"_PhaseNetwork")
                    cleanup=mock(access,"cleanup")
                    value=dict(ap=dict(sha256="fixture"),network=dict(serial="fixture"),
                               variant="BV21",lan_plan={},acm=True)
                    try:
                        with self.assertRaisesRegex(ValueError,"stop requested" if local_stop else "primary reached"):
                            station.collect(MagicMock(),{},value,root,lambda:None)
                        cleanup.assert_called_once()
                        self.assertFalse(done.is_set())
                    finally:
                        release.set()
                        self.assertTrue(done.wait(1))
                    module.diagnostic.assert_not_called()

    def test_optional_acm_is_outside_station_proof(self):
        # Run the real station owner with fixture-only endpoints. An error
        # starting or ending ACM cannot prevent the primary proof or cleanup.
        for case in ("normal","start-error","finish-error","legacy","primary-error","route-error"):
            with self.subTest(case=case), patch.dict(sys.modules, s22plus_mainline_access_v1=access,
                    s22plus_soak12h_owner_v1=owner, mainline=mainline):
                from contextlib import ExitStack
                with ExitStack() as stack:
                    stack.enter_context(patch.dict(sys.modules, {
                        "mainline.s22plus_root_handoff_h0": handoff}))
                    root=self.folder/case
                    root.mkdir()
                    events=[]
                    def start(folder,value,bound,topology):
                        events.append("start")
                        if case=="start-error":
                            raise OSError("cannot open")
                        def finish():
                            events.append("finish")
                            if case=="finish-error":
                                raise OSError("lost tty")
                        return finish
                    def primary(*args,**kwargs):
                        events.append("primary")
                        if case=="primary-error":
                            raise ValueError("primary failed")
                    def mock(lib,name,**kw):
                        return stack.enter_context(patch.object(lib,name,**kw))
                    now=station.clock()
                    bound=dict(host_boot="fixture",from_ns=now-11*station.NS,end_ns=now+100*station.NS)
                    found=dict(interface="fixture")
                    mock(station,"owner",return_value=bound)
                    mock(station,"host_boot",return_value="fixture")
                    mock(station,"tls_context",return_value=(MagicMock(),None))
                    mock(station,"receiver")
                    def route(*args):
                        events.append("route")
                        if case=="route-error":
                            raise ValueError("route refused")
                    mock(station,"consume_route",side_effect=route)
                    mock(station,"start_acm",side_effect=start)
                    mock(station,"exchange")
                    mock(station,"decode",return_value=dict(packet_received={}))
                    mock(station,"read",return_value=dict(source="fixture"))
                    mock(station,"verify")
                    mock(station,"proof",return_value="authenticated")
                    mock(m4_collect,"wait_endpoint",return_value=found)
                    mock(m4_collect,"_PhaseNetwork")
                    mock(access,"configure",return_value=found)
                    mock(access,"capture_endpoint")
                    mock(access,"endpoint",return_value=found)
                    mock(access,"cleanup",side_effect=lambda *a:events.append("cleanup"))
                    mock(owner,"collect",side_effect=primary)
                    mock(station.socket,"socket")
                    value=dict(ap=dict(sha256="fixture"),network=dict(host_ip="fixture",device_ip="fixture"),
                               variant="BV21",lan_plan={},acm=case!="legacy")
                    args=(MagicMock(),{},value,root,lambda:None)
                    if case=="route-error":
                        with self.assertRaisesRegex(ValueError,"route refused"):
                            station.collect(*args)
                        self.assertEqual(events,["start","route","finish","cleanup"])
                        access.configure.assert_not_called()
                        continue
                    if case=="primary-error":
                        with self.assertRaisesRegex(ValueError,"primary failed"):
                            station.collect(*args)
                    else:
                        self.assertEqual(station.collect(*args),"authenticated")
                    expected=[]
                    if case!="legacy":
                        expected.append("start")
                    expected.extend(["route","primary"])
                    if case not in ("start-error","legacy"):
                        expected.append("finish")
                    self.assertEqual(events,expected+["cleanup"])

    def test_feature_budget_keeps_bite_reentry_and_health(self):
        ns=m4_collect.SECOND
        args=dict(service_minutes=30,bv2_feature=True)
        m4_collect.check_budget(5100*ns,"departure",893*ns,**args)
        for kind,start,minutes in (("departure",893*ns+1,30),("reboot",0,30),("departure",0,720)):
            with self.assertRaises(ValueError):
                m4_collect.check_budget(5100*ns,kind,start,service_minutes=minutes,bv2_feature=True)

    def test_binding_is_scoped_to_predecessor(self):
        reference=registry.bv2_binding()
        self.assertEqual(len(bytes.fromhex(reference)),32)
        with patch.object(registry,"BV2_PREVIOUS","f"*64):
            self.assertNotEqual(reference,registry.bv2_binding())

    def test_startup_requires_full_panel_and_policies(self):
        header=bv21.probe.HEADER.pack(b"BV21",uuid.UUID(BOOT).bytes,0,0,0)
        policies=b"".join(x.ljust(32,b"\0") for x in
            (b"0:0 1 2 3:schedutil\n",b"4:4 5 6:schedutil\n",b"7:7:schedutil\n"))
        def frame(data):
            body=header+data
            body+=hmac.digest(KEY,b"A"+body,"sha256")
            return f"HTTP/1.0 200 OK\r\nContent-Length: {len(body)}\r\n\r\n".encode()+body
        with patch.object(sys,"path",[str(SRC),*sys.path]), patch.dict(sys.modules):
            for body in (b"",policies+b"PENDING\n",policies+b"LOAD-ERROR -1\n",
                         policies.replace(b"schedutil",b"userspace")+b"x"):
                with self.assertRaises(ValueError):
                    bv21.Service.decode(frame(body),b"A",KEY)
