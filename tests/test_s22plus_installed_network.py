"""Authenticated same-boot composition and direct LAN rejection cases."""
import hashlib
import ipaddress
import json
import errno
import os
from pathlib import Path
import struct
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock

root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'workspace/public/src'),str(root/'workspace/public/src/scripts/revalidation')]
from mainline.s22plus_installed_network_h0 import base1_wire, lan
import s22plus_mainline_goal_v1 as goal

class NetworkTest(unittest.TestCase):
    def setUp(self):
        self.key=b'k'*32; self.id=b'i'*32
        self.context=lan.pid1.BootWitness(b'a'*32,b'b'*32,b'g'*16,1100)
        self.w=lan.pid1.wire.frame(b'G030WIT1',17,self.key,self.id,self.context.first,self.context.late,
                                   self.context.boot_id,1100,61500,floor_ms=60000)
        media=b'8:41\n'
        m=b'G0QDEV01'+self.w[8:136]+struct.pack('<III',0,0,len(media))+media.ljust(4096,b'\0')
        self.module=self.tag(m,20)
        p=b'G0QP1R01'+self.w[8:136]+lan.pid1.FORMAT.pack(68000,0,1,os.makedev(8,41),2,1234,15)
        self.post=self.tag(p,30)
        self.plan=dict(host='192.168.73.2/24',interface='lan0',usb_network='10.52.50.0/30')
        self.route=dict(dst='192.168.73.10',dev='lan0',prefsrc='192.168.73.2')
    def tag(self,b,k):
        return b+lan.pid1.wire.tag(self.key,self.id,k,b)
    def record(self,flags=3,error=0,when=70000):
        values=[ipaddress.IPv4Address(i).packed for i in ('192.168.73.10','192.168.73.1','255.255.255.0')]
        return self.tag(b'G0QNET02'+self.w[8:136]+struct.pack('<QII',when,error,flags)+
                        (b''.join(values) if flags else bytes(12)),32)
    def facts(self,r=None):
        return lan.decode(self.module,self.post,r or self.record(),self.w,self.key,self.id,self.context)
    def test_distinct_proofs(self):
        self.assertTrue(self.facts()['listening'])
        self.assertTrue(self.facts(self.record(1,5))['wifi_ok'])
        self.assertFalse(self.facts(self.record(0,125))['wifi_ok'])
        nonce=hashlib.sha256(lan.pid1.return_nonce(self.module,self.post)+hashlib.sha256(self.record()).digest()).digest()
        self.assertEqual(self.facts()['control_nonce'],nonce)
        for bad in (self.record(2,0),self.record(3,5),self.record(0,0),self.record(3,0,67999),self.record()[:-3]):
            with self.assertRaises(ValueError):self.facts(bad)
    def test_authenticated_but_impossible_lease(self):
        for address,gw,mask in [('10.0.0.2','192.168.73.1','255.255.255.0'),
                                ('192.168.73.255','192.168.73.1','255.255.255.0'),
                                ('192.168.73.10','192.168.73.1','255.0.255.0'),
                                ('192.168.73.10','192.168.73.1','0.0.0.255')]:
            body=self.record()[:152]+b''.join(ipaddress.IPv4Address(x).packed for x in (address,gw,mask))
            with self.assertRaises(ValueError):self.facts(self.tag(body,32))
    def test_direct_or_held(self):
        facts=self.facts()
        lan.direct(facts,self.plan,json.dumps([self.route]))
        for delta in ({'dev':'usb0'},{'type':'local'},{'gateway':'192.168.73.1'},{'via':{'family':'inet6','host':'::1'}},{'prefsrc':'192.168.73.3'}):
            with self.assertRaises(ValueError):lan.direct(facts,self.plan,json.dumps([self.route|delta]))
        with self.assertRaises(ValueError):
            lan.direct(facts,dict(self.plan,usb_network='192.168.73.0/24'),json.dumps([self.route]))
    def test_session_belongs_to_this_boot_root_and_peer(self):
        f=self.facts()
        body=('G0Q_INSTALLED_SSH1\n'+f['challenge']+'\n'+f['boot']+'\n8:41 2 1234\n1000 1000 0\n'
              '192.168.73.2 32817 192.168.73.10 2222\n').encode()
        lan.verify_reply(f,self.plan,body,source_port=32817)
        with self.assertRaises(ValueError):lan.verify_reply(f,self.plan,body,source_port=32818)
        for old,new in ((b'8:41',b'8:42'),(b'1234',b'2345'),(f['boot'].encode(),b'wrong-boot'),
                        (f['challenge'].encode(),b'wrong-challenge'),(b'1000 1000 0',b'0 0 0'),
                        (b'192.168.73.10',b'192.168.73.2')):
            with self.assertRaises(ValueError):lan.verify_reply(f,self.plan,body.replace(old,new))
        self.assertEqual(goal.advance(1,'installed-wifi','proved-both-network-topics'),3)
        self.assertEqual(goal.advance(1,'installed-wifi','proved'),2)
        with self.assertRaises(ValueError):goal.advance(0,'installed-wifi','proved-both-network-topics')

    def ready(self, wifi=0, usb=0, wlan=0, when=71000):
        lease = b''.join(ipaddress.IPv4Address(x).packed for x in ('192.168.73.17','192.168.73.1','255.255.255.0'))
        return self.tag(b'G0QRDY01'+self.w[8:136]+struct.pack('<QIII',when,wifi,usb,wlan)+
                        (bytes(12) if wifi else lease),33)

    def base_readiness(self, ready):
        return base1_wire.readiness(self.module,self.post,ready,self.w,self.key,self.id,self.context)

    def finish(self, ready, usb=2, wlan=2):
        return base1_wire.finish_frame(ready,[(usb,b'x'*32),(wlan,b'y'*32)],self.key,self.id)

    def final(self, finish, *, when=72000, writes=0, words=None, error=0, usb=0, wlan=0):
        if words is None: words=[37,0,5,0,0,1,0,1,0]+[0]*16
        return self.tag(b'G0QGAT01'+self.w[8:136]+struct.pack('<Q',when)+base1_wire.sha(finish)+
                        struct.pack('<29I',usb,wlan,error,writes,*words),35)

    def base_final(self, ready, finish, final):
        return base1_wire.final_result(self.base_readiness(ready),ready,finish,final,self.w,self.key,self.id)

    def test_base1_independent_readiness_and_challenges(self):
        ready=self.ready(wifi=errno.ENOENT,wlan=errno.ENOENT)
        facts=self.base_readiness(ready)
        usb,wlan=base1_wire.attempts(facts,ready,usb_peer='10.52.50.2')
        self.assertTrue(usb['listening'])
        self.assertEqual(usb['station'],'10.52.50.2')
        self.assertFalse(wlan['listening'])
        self.assertNotEqual(usb['challenge'],wlan['challenge'])
        self.assertTrue(self.base_readiness(self.ready(usb=errno.ENODEV))['wifi_ok'])
        for bad in (ready[:-1],ready+b'\0',self.ready(wifi=errno.ENOENT),
                    self.ready(when=67999),self.ready(usb=4096),self.record()):
            with self.assertRaises(ValueError): self.base_readiness(bad)
        unavailable=self.tag(b'G0QDEV01'+self.w[8:136]+struct.pack('<III',19,0,0)+bytes(4096),20)
        refused=self.tag(b'G0QP1R01'+self.w[8:136]+lan.pid1.FORMAT.pack(68000,19,0,0,0,0,0),30)
        ready=self.ready(wifi=19,usb=19,wlan=19)
        facts=base1_wire.readiness(unavailable,refused,ready,self.w,self.key,self.id,self.context)
        self.assertFalse(facts['installed_pid1'])

    def test_base1_gate_refusals_and_admitted_writes_are_distinct(self):
        ready=self.ready()
        finish=self.finish(ready)
        words=[37,1,5,1,1,1,0,1,0]+[0]*16
        words[10]=1<<10
        words[17]=0x402
        result=self.base_final(ready,finish,self.final(finish,words=words))
        self.assertTrue(result['write_free'])
        self.assertEqual(result['gate']['refused_opcodes'],['0x2a'])
        self.assertEqual(result['gate']['devman_refused'],1)
        self.assertEqual(result['gate']['scsi_write_ok'],0)
        self.assertEqual(result['verdict'],'INSTALLED_BASE_V1_OBSERVED')
        self.assertEqual(result['control_nonce'],base1_wire.sha(self.base_readiness(ready)['control_nonce']+
                         base1_wire.sha(ready)+base1_wire.sha(finish)+base1_wire.sha(self.final(finish,words=words))))
        bad=self.base_final(ready,finish,self.final(finish,words=words,writes=1))
        self.assertFalse(bad['write_free'])
        self.assertFalse(bad['recovery_return'])
        self.assertEqual(bad['verdict'],'NO_PROOF')
        words[10]=0
        with self.assertRaises(ValueError): self.base_final(ready,finish,self.final(finish,words=words))

    def test_base1_rejects_wrong_frame_length_binding_and_counter_combinations(self):
        ready=self.ready()
        finish=self.finish(ready)
        final=self.final(finish)
        for altered in (final[:-1],final+b'\0',final[:-32]+bytes(32),self.final(finish,when=70999),
                        self.final(finish,when=540000),self.final(finish,error=errno.EIO),
                        self.final(finish,usb=errno.ECANCELED),self.final(finish,writes=38),
                        self.final(finish,words=[0]*25)):
            with self.assertRaises(ValueError): self.base_final(ready,finish,altered)
        for altered in (finish[:-1], finish[:-32]+bytes(32), self.finish(ready,wlan=0),
                        self.finish(self.ready(when=71001))):
            with self.assertRaises(ValueError): self.base_final(ready,altered,self.final(altered))
        absent=self.base_final(ready,finish,self.final(finish,error=errno.ENODEV,words=[0]*25))
        self.assertIsNone(absent['gate'])
        self.assertTrue(absent['recovery_return'])
        self.assertFalse(absent['write_free'])
        self.assertEqual(base1_wire.attempt_deadline(10**12,10**9,61500),444500000000)

    def test_base1_child_raw_wait_status(self):
        ready=self.ready()
        verified=self.finish(ready)
        for raw in (0,255<<8):
            with self.subTest(clean=raw):
                result=self.base_final(ready,verified,self.final(verified,usb=raw,wlan=raw))
                self.assertEqual((result['usb_child_wait_status'],result['lan_child_wait_status']),(raw,raw))
                self.assertEqual(result['verdict'],'INSTALLED_BASE_V1_OBSERVED')
        # Other exit codes, signals, malformed statuses and the old ECANCELED (125) encoding never close a verified slot.
        for raw in (1<<8,254<<8,9,9|0x80,errno.ECANCELED,0x7f,0x10000,255):
            with self.subTest(verified=raw),self.assertRaises(ValueError):
                self.base_final(ready,verified,self.final(verified,usb=raw))
        failed=self.finish(ready,usb=1)
        for raw in (0,1<<8,255<<8,9,9|0x80):
            with self.subTest(failed=raw):
                self.assertEqual(self.base_final(ready,failed,self.final(failed,usb=raw))['usb_child_wait_status'],raw)
        for raw in (errno.ECANCELED,0x7f,0x10000):
            with self.subTest(failed_invalid=raw),self.assertRaises(ValueError):
                self.base_final(ready,failed,self.final(failed,usb=raw))
        absent=self.ready(usb=errno.ENODEV)
        none=self.finish(absent,usb=0)
        # A listener can fail after fork (EIO, readiness timeout): its reaped status is well-formed.
        for raw in (0,1<<8,255<<8,9,9|0x80,124<<8,126<<8):
            with self.subTest(absent=raw):
                self.assertEqual(self.base_final(absent,none,self.final(none,usb=raw))['usb_child_wait_status'],raw)
        for raw in (errno.ECANCELED,0x7f,0x80,0x10000):
            with self.subTest(absent_invalid=raw),self.assertRaises(ValueError):
                self.base_final(absent,none,self.final(none,usb=raw))

    def test_base1_impossible_wait_statuses_on_every_disposition(self):
        ready=self.ready();absent=self.ready(usb=errno.ENODEV)
        cases=((2,ready,self.finish(ready)),(1,ready,self.finish(ready,usb=1)),(0,absent,self.finish(absent,usb=0)))
        for raw in (0x0080,0xfe80,0xff80,0x10000,0x1ff00,0x89):
            for disposition,r,f in cases:
                with self.subTest(raw=hex(raw),disposition=disposition):
                    accept = raw==0x89 and disposition!=2  # SIGKILL with core flag is real, never a clean close
                    if accept:
                        self.assertEqual(self.base_final(r,f,self.final(f,usb=raw))['usb_child_wait_status'],raw)
                    else:
                        with self.assertRaises(ValueError):self.base_final(r,f,self.final(f,usb=raw))
        for raw in (0x0080,0xff80,0x10000,0x1ff00):
            with self.assertRaises(ValueError):base1_wire.clean_close(raw)

    def test_base1_child_cleanup_guards_nonpositive_pids(self):
        header = root/'workspace/public/src/mainline/s22plus_installed_network_h0/base1_result.h'
        source = header.read_text()
        # The first statement must return for both -1 and 0, before any process syscall.
        for name, result in (('base1_stop', ''), ('base1_reap', r'\s+0')):
            with self.subTest(helper=name):
                self.assertRegex(source, rf'\b{name}\(pid_t child[^)]*\)\s*\{{\s*if\s*'
                                         rf'\(child\s*<=\s*0\)\s*return{result}\s*;')

    @unittest.skipUnless(shutil.which('aarch64-linux-gnu-gcc') and shutil.which('qemu-aarch64'),
                         'installed cross compiler and QEMU user-mode required')
    def test_base1_arm64_producer_after_wifi_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            code=root/'workspace/public/src/mainline'
            binary=folder/'exchange'
            subprocess.run(['aarch64-linux-gnu-gcc','-O2','-static','-Wall','-Werror','-Wno-unused-function',
                            *[f'-I{code/d}' for d in ('s22plus_canary_h0','s22plus_installed_network_h0','s22plus_ufs_upstream_h0')],
                            root/'tests/fixtures/s22plus_base1_exchange.c','-o',binary],check=True)
            arm=['/usr/bin/qemu-aarch64',binary]
            line=subprocess.check_output([*arm,'format'],timeout=10)
            self.assertEqual(len(line),len(b'g0q-final-gate-v1')+9*26+1)
            sample=folder/'gate'
            sample.write_bytes(line)
            for wifi,usb in ((0,0),(errno.ENOENT,0),(errno.ECANCELED,0),(0,errno.ENODEV)):
                with self.subTest(wifi=wifi,usb=usb):
                    ready=self.ready(wifi=wifi,usb=usb,wlan=wifi)
                    finish=self.finish(ready,usb=0 if usb else 2,wlan=0 if wifi else 2)
                    prefix=self.w+self.base_readiness(ready)['control_nonce']
                    run=lambda data: subprocess.run([*arm,str(wifi),str(usb),sample],input=prefix+data,
                                                     capture_output=True,timeout=10)
                    actual=run(finish)
                    self.assertEqual(actual.returncode,0,actual.stderr)
                    self.assertEqual(actual.stdout[:base1_wire.READY],ready)
                    joined=self.base_final(ready,finish,actual.stdout[base1_wire.READY:-32])
                    self.assertEqual(joined['control_nonce'],actual.stdout[-32:])
                    self.assertEqual(joined['usb_ssh'],not usb)
                    self.assertEqual(joined['lan_ssh'],not wifi)
                    self.assertEqual(joined['gate']['scsi_refused'],1)
                    for invalid in (finish[:-1],finish[:-1]+bytes([finish[-1]^1])):
                        rejected=run(invalid)
                        self.assertNotEqual(rejected.returncode,0)
                        self.assertEqual(rejected.stdout,ready)
            ready=self.ready();finish=self.finish(ready)
            prefix=self.w+self.base_readiness(ready)['control_nonce']
            for end,clean in ((255,True),(1,False),(-9,False)):
                with self.subTest(child_end=end):
                    actual=subprocess.run([*arm,'0','0',sample,str(end)],input=prefix+finish,capture_output=True,timeout=10)
                    if clean:
                        self.assertEqual(actual.returncode,0,actual.stderr)
                        joined=self.base_final(ready,finish,actual.stdout[base1_wire.READY:-32])
                        self.assertEqual((joined['usb_child_wait_status'],joined['lan_child_wait_status']),(255<<8,255<<8))
                    else:
                        self.assertEqual(actual.returncode,errno.EPROTO)
                        self.assertEqual(actual.stdout,ready)
            for code,raw in ((-1,1<<8),(-2,9)):
                # Listener fails after fork: readiness carries EIO/ETIMEDOUT, the slot is disposition 0,
                # and the reaped status of that child is signed and accepted.
                with self.subTest(after_fork=code):
                    ready=self.ready(usb=errno.EIO if code==-1 else errno.ETIMEDOUT)
                    finish=self.finish(ready,usb=0)
                    actual=subprocess.run([*arm,'0',str(code),sample],input=self.w+self.base_readiness(ready)['control_nonce']+finish,
                                          capture_output=True,timeout=10)
                    self.assertEqual(actual.returncode,0,actual.stderr)
                    self.assertEqual(actual.stdout[:base1_wire.READY],ready)
                    joined=self.base_final(ready,finish,actual.stdout[base1_wire.READY:-32])
                    self.assertEqual((joined['usb_child_wait_status'],joined['usb_ssh'],joined['lan_ssh']),(raw,False,True))
            sweep=sorted(set(range(0,0x200))|{k*0x100+d for k in range(0,0x200) for d in (0,1,0x7f,0x80,0x89,0xff)})
            verdicts=subprocess.run([*arm,'clean'],input=''.join(f'{v}\n' for v in sweep).encode(),
                                    capture_output=True,timeout=30,check=True).stdout.split()
            self.assertEqual(len(verdicts),len(sweep))
            def python_clean(v):
                try:return base1_wire.clean_close(v)
                except ValueError:return False
            self.assertEqual([v for v,c in zip(sweep,verdicts) if (c==b'1')!=python_clean(v)],[])
            self.assertEqual([v for v,c in zip(sweep,verdicts) if c==b'1'],[0,255<<8])
            sample.write_bytes(line[:-1])
            ready=self.ready();finish=self.finish(ready)
            actual=subprocess.check_output([*arm,'0','0',sample],input=self.w+
                                           self.base_readiness(ready)['control_nonce']+finish,timeout=10)
            self.assertEqual(self.base_final(ready,finish,actual[base1_wire.READY:-32])['gate_errno'],errno.EBADMSG)


class BaseV1OwnerTest(unittest.TestCase):
    """Host slots: USB is attempted from its own plan whether or not the LAN listener exists."""
    def setUp(self):
        import s22plus_mainline_base_v1 as owner
        from s22plus_native_records_v3 import clock, publish
        self.owner,self.clock,self.publish=owner,clock,publish
        self.tmp=tempfile.TemporaryDirectory();self.folder=Path(self.tmp.name)/'run';self.folder.mkdir(mode=0o700)
        publish(self.folder/'link-complete.json',dict(finished_ns=clock()))
        self.manifest=dict(network=dict(host_ip='10.52.50.1',device_ip='10.52.50.2',netmask='255.255.255.252'),
                           lan_plan=dict(host='192.168.73.2/24',interface='lan0',ifindex=3,usb_network='10.52.50.0/30'))
        self.endpoint=dict(interface='usb0',ifindex=4)
        self.ready=b'r'*base1_wire.READY
        self.calls=[]
    def tearDown(self):self.tmp.cleanup()
    def facts(self,lan_errno=0,usb_errno=0):
        return dict(usb_errno=usb_errno,lan_errno=lan_errno,station='192.168.73.17')
    def run_attempts(self,facts,passed=('usb','lan')):
        def observe(path,att,bound,deadline,guard,*,direct,link):
            self.calls.append((path.name,att['station'],bound['lan_plan']['interface'],bound['lan_plan']['host'],direct))
            if att['listening']:self.publish(path/'lan-done.json',dict(finished_ns=self.clock()))
        def outcome(path,att,bound,deadline,*,direct,link,receipt_limit):
            return att['listening'] and path.name[4:] in passed
        deadline=self.clock()+60*10**9
        with unittest.mock.patch.object(self.owner,'observe',observe),unittest.mock.patch.object(self.owner,'outcome',outcome):
            receipts=self.owner.observe_attempts(self.folder,facts,self.ready,self.manifest,self.endpoint,
                                                 deadline,deadline,lambda:None)
            again=self.owner.rederive_receipts(self.folder,facts,self.ready,self.manifest,self.endpoint,deadline,deadline)
        self.assertEqual(receipts,again)
        return receipts
    def test_usb_attempt_after_wifi_failure(self):
        receipts=self.run_attempts(self.facts(lan_errno=errno.ENOENT))
        self.assertEqual([s for s,_ in receipts],[2,0])
        usb,=[c for c in self.calls if c[0]=='ssh-usb']
        self.assertEqual(usb[1:4],('10.52.50.2','usb0','10.52.50.1/30'))
        self.assertIs(usb[4],lan.direct_route)
        self.assertFalse((self.folder/'ssh-lan/lan-done.json').exists())
        finish=base1_wire.finish_frame(self.ready,receipts,b'k'*32,b'i'*32)
        self.assertEqual(len(finish),base1_wire.FINISH)
    def test_independent_dispositions(self):
        self.assertEqual([s for s,_ in self.run_attempts(self.facts(),passed=('lan',))],[1,2])
        lan_call,=[c for c in self.calls if c[0]=='ssh-lan']
        self.assertEqual(lan_call[1:4],('192.168.73.17','lan0','192.168.73.2/24'))
        self.assertIs(lan_call[4],lan.direct)
    def test_no_usb_listener_is_not_attempted(self):
        self.assertEqual([s for s,_ in self.run_attempts(self.facts(usb_errno=errno.ENODEV))],[0,2])
    def test_shared_interface_or_overlapping_subnet_is_refused(self):
        from s22plus_native_records_v3 import SessionError
        for plan in (dict(ifindex=4),dict(host='10.52.50.5/24'),dict(usb_network='10.52.51.0/30')):
            self.manifest['lan_plan'].update(plan)
            with self.subTest(plan=plan),self.assertRaises(SessionError):self.run_attempts(self.facts())
            self.tmp.cleanup();self.setUp()
    def test_changed_disposition_is_refused(self):
        receipts=self.run_attempts(self.facts())
        path=self.folder/'ssh-usb/disposition.json'
        value=json.loads(path.read_bytes());value['status']=1
        os.chmod(path,0o600);path.write_text(json.dumps(value))
        from s22plus_native_records_v3 import SessionError
        deadline=self.clock()+60*10**9
        with self.assertRaises(SessionError),unittest.mock.patch.object(
                self.owner,'outcome',lambda path,att,*a,**k:att['listening']):
            self.owner.rederive_receipts(self.folder,self.facts(),self.ready,self.manifest,self.endpoint,deadline,deadline)
        self.assertEqual(len(receipts),2)


class VmCompareNetnsGuardTest(unittest.TestCase):
    """The isolated-TAP harness refuses unless it left the launcher's netns and the new one is empty."""
    def setUp(self):
        sys.path.insert(0,str(root/'workspace/public/src/mainline/s22plus_installed_network_h0'))
        import vm_compare
        self.vm=vm_compare
        self.own=os.stat('/proc/self/ns/net').st_ino
        self.lo='1: lo: <LOOPBACK> mtu 65536 qdisc noop state DOWN mode DEFAULT group default qlen 1000\\    link/loopback\n'
    def test_missing_or_equal_launcher_inode_is_refused(self):
        for ino in (None,0,-1,'5',self.own):
            with self.subTest(ino=ino),self.assertRaisesRegex(RuntimeError,'new VM network namespace is required'):
                self.vm.require_fresh_netns(ino,self.lo,init_ino=None)
    def test_extra_or_missing_links_are_refused(self):
        extra=self.lo+'2: eth0: <BROADCAST,MULTICAST,UP> mtu 1500 qdisc noqueue state UP\\    link/ether\n'
        veth=self.lo+'3: veth0@if4: <BROADCAST,MULTICAST> mtu 1500\\    link/ether\n'
        for links in (extra,veth,''):
            with self.subTest(links=links),self.assertRaisesRegex(RuntimeError,'must contain only lo'):
                self.vm.require_fresh_netns(self.own+1,links,init_ino=None)
    def test_fresh_namespace_with_only_lo_is_accepted(self):
        self.vm.require_fresh_netns(self.own+1,self.lo,init_ino=self.own+2)
        self.vm.require_fresh_netns(self.own+1,self.lo,init_ino=None)
    def test_readable_init_netns_equal_or_lo_up_is_refused(self):
        with self.assertRaisesRegex(RuntimeError,'new VM network namespace is required'):
            self.vm.require_fresh_netns(self.own+1,self.lo,init_ino=self.own)
        up=self.lo.replace('<LOOPBACK>','<LOOPBACK,UP,LOWER_UP>')
        with self.assertRaisesRegex(RuntimeError,'lo must still be down'):
            self.vm.require_fresh_netns(self.own+1,up,init_ino=None)
    def test_unreadable_init_netns_is_ignored_only_for_permission(self):
        with unittest.mock.patch.object(self.vm.os,'stat',side_effect=PermissionError):
            self.assertIsNone(self.vm.init_netns_ino())
        with unittest.mock.patch.object(self.vm.os,'stat',side_effect=FileNotFoundError):
            with self.assertRaises(FileNotFoundError):self.vm.init_netns_ino()
    def test_run_refuses_before_any_link_change(self):
        with unittest.mock.patch.object(self.vm.subprocess,'run') as change, \
                unittest.mock.patch.object(self.vm.subprocess,'Popen') as server:
            for ino in (None,self.own):
                with self.subTest(ino=ino),self.assertRaises(RuntimeError):
                    self.vm.run(Path('/nonexistent'),Path('/nonexistent/out'),None,base_v1=True,host_ino=ino)
        change.assert_not_called();server.assert_not_called()


class StationPreparationPinTest(unittest.TestCase):
    """build_base1_loader reads the durable, SHA-pinned station preparation, never a /tmp pointer."""
    def setUp(self):
        for d in ('workspace/public/src/mainline/s22plus_root_handoff_h0','workspace/public/src/mainline/s22plus_installed_network_h0'):
            if str(root/d) not in sys.path: sys.path.insert(0,str(root/d))
        import handset_build
        if not (handset_build.STATION_PREPARED.is_dir() and (handset_build.STATION_TREE/'out/.config').is_file()):
            self.skipTest('durable station preparation and station tree required')
        import prepare_delivery
        from s22plus_native_records_v3 import SessionError
        self.hb,self.pd,self.error=handset_build,prepare_delivery,SessionError
    def copy(self,tmp):
        out=Path(tmp)/'station-prepared';out.mkdir()
        for name in self.hb.STATION_PREPARED_SHA256:
            (out/name).write_bytes((self.hb.STATION_PREPARED/name).read_bytes())
        return out
    def test_pinned_preparation_keeps_the_chain(self):
        config,kernel,build,image=self.pd.station_preparation()
        self.assertEqual((kernel['sha256'],config['config_sha256']),(self.hb.STATION_IMAGE,self.hb.STATION_CONFIG))
        self.assertIsNone(kernel.get('retained_marker'))
        self.assertEqual(image,build/'arch/arm64/boot/Image')
    def test_consistent_but_different_copy_is_refused_by_the_pin(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=self.copy(tmp)
            self.pd.station_preparation(out)
            config=json.loads((out/'prepared.json').read_bytes());config['kernel_build']='/elsewhere'
            (out/'prepared.json').write_text(json.dumps(config))
            kernel=json.loads((out/'station-result.json').read_bytes())
            kernel['command']['prepared_sha256']=hashlib.sha256((out/'prepared.json').read_bytes()).hexdigest()
            (out/'station-result.json').write_text(json.dumps(kernel))
            with self.assertRaisesRegex(self.error,'station preparation differs: prepared.json'):
                self.pd.station_preparation(out)
    def test_changed_result_byte_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=self.copy(tmp)
            data=bytearray((out/'station-result.json').read_bytes());data[-2]^=1
            (out/'station-result.json').write_bytes(bytes(data))
            with self.assertRaisesRegex(self.error,'station preparation differs: station-result.json'):
                self.pd.station_preparation(out)


class HandsetSshdConfigTest(unittest.TestCase):
    """qualify(base_v1=True) binds the packed network/sshd_config to the handset value (LogLevel ERROR)."""
    def setUp(self):
        d=root/'workspace/public/src/mainline/s22plus_installed_network_h0'
        if str(d) not in sys.path: sys.path.insert(0,str(d))
        out=root/'workspace/private/base1-out'
        if not out.is_dir() or out.resolve()!=out:
            self.skipTest('a base-v1 build in this checkout\'s own (non-indirect) base1-out is required')
        self.candidates=[c for c in (out/'rebuild3/candidate',out/'rebuild2/candidate') if (c/'init/result.json').is_file()]
        if not self.candidates: self.skipTest('private base-v1 handset build required')
        import qualify, payload
        self.qualify,self.payload=qualify,payload
    def test_handset_config_is_log_level_error(self):
        config=self.payload.sshd_config()
        self.assertIn(b'\nLogLevel ERROR\n',config)
        self.assertEqual(self.payload.sshd_config('DEBUG1').replace(b'LogLevel DEBUG1',b'LogLevel ERROR'),config)
    def test_qualify_binds_the_packed_sshd_config(self):
        candidate=self.candidates[0]
        self.qualify.qualify(candidate,base_v1=True)
        with unittest.mock.patch.object(self.payload,'sshd_config',lambda loglevel=None: b'LogLevel DEBUG1\n'):
            with self.assertRaisesRegex(ValueError,'handset sshd_config differs'):
                self.qualify.qualify(candidate,base_v1=True)
