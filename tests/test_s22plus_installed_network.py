"""Authenticated same-boot composition and direct LAN rejection cases."""
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import struct
import sys
import unittest

root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'workspace/public/src'),str(root/'workspace/public/src/scripts/revalidation')]
from mainline.s22plus_installed_network_h0 import lan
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
