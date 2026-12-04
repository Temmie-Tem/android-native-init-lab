"""Synthetic signed records for the S22+ short measurement. No transport."""
from pathlib import Path
import struct
import sys
import unittest

SRC = Path(__file__).resolve().parents[1]/'workspace/public/src'
sys.path[:0] = [str(SRC/'scripts/revalidation'),str(SRC)]
from mainline.s22plus_m3_short_h0 import m3_host as codec
import s22plus_mainline_profile_v1 as profile
import s22plus_mainline_goal_v1 as goal

class ShortMeasurement(unittest.TestCase):
    key, identity, chain = bytes(range(32)), bytes([12])*32, bytes([20])*32
    origin = 70000

    def setUp(self):
        o = self.origin
        self.body = bytearray(codec.FINAL)
        self.body[:40] = b'G0QM3FL1'+self.chain
        self.events = [dict(when=o+i*12000+1005,cutoff=o+(i+1)*12000) for i in range(3)]
        self.events.append(dict(when=o+35020,status=0,count=36,origin=o))
        struct.pack_into('<11I',self.body,40,o+35100,0,36,o,3,3,1,0,0,1,1)
        used=2300000
        struct.pack_into('<8I',self.body,84,0,0,used,o+24009,20000,40000,0,0)
        for i,e in enumerate(self.events[:-1]):
            struct.pack_into('<7I',self.body,116+i*28,1,1,0,255<<8,0,e['when']+1,e['when']+500)
        for i in range(36):
            offset=228+i*codec.ROW
            cpu=0 if i<=12 else (i-12)*190000 if i<24 else used
            struct.pack_into('<4I',self.body,offset,o+i*1000,o+i*1000+2,cpu,i)
            for j,mask in enumerate((15,112,128)):
                struct.pack_into('<III32sII',self.body,offset+16+j*52,0,mask,0,b'qcom-cpufreq-hw',0,307200)
            for j in range(17):
                struct.pack_into('<II',self.body,offset+172+8*j,0,35000)
        struct.pack_into('<26I',self.body,codec.FINAL-104,0,37,0,5,0,0,1,0,1,0,*([0]*16))

    def result(self):
        final=codec.signed(self.key,self.identity,54,bytes(self.body))
        return codec.facts_from_final(final,self.chain,self.key,self.identity,self.events,[True]*3)

    def test_three_phases(self):
        self.assertEqual(self.result()['verdict'],'PASS_M3_SHORT_BASELINE')

    def test_sensor_delta_and_absolute_limit(self):
        for temperature in (38000,40000):
            with self.subTest(temperature=temperature):
                struct.pack_into('<I',self.body,228+16*codec.ROW+176,temperature)
                self.assertEqual(self.result()['verdict'],'NO_PROOF')

    def test_failed_sensor_and_signed_writes(self):
        struct.pack_into('<II',self.body,228+16*codec.ROW+172,2,0)
        self.assertEqual(self.result()['verdict'],'NO_PROOF')
        struct.pack_into('<I',self.body,codec.FINAL-104,1)
        self.assertEqual(self.result()['verdict'],'SAFETY_FAILURE_ADMITTED_WRITES')

    def test_lost_cpu_progress_and_expired_sample(self):
        struct.pack_into('<I',self.body,104,20000)
        self.assertEqual(self.result()['verdict'],'NO_PROOF')
        struct.pack_into('<I',self.body,104,40000)
        struct.pack_into('<I',self.body,228+16*codec.ROW+4,self.origin+16504)
        self.assertEqual(self.result()['verdict'],'NO_PROOF')

    def test_model_and_parent_scope(self):
        image={'schema':profile.M3_SCHEMA}
        self.assertEqual(profile.goal_topic(image),profile.M3_TOPIC)
        self.assertTrue(profile.smp_witness(image) and profile.pid1_exchange(image))
        self.assertFalse(profile.base1_exchange(image) or profile.m2_v1(image))
        goal.m2_parent_scope([profile.M3_TOPIC],1)
        for topics,budget in (([profile.M3_TOPIC],2),([profile.M2_TOPIC,profile.M3_TOPIC],1)):
            with self.assertRaises(ValueError):
                goal.m2_parent_scope(topics,budget)
