"""Hermetic registration, read-only dispatch and LAN observation tests. No physical I/O."""
import copy
import hashlib
import os
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/"workspace/public/src"
sys.path[:0]=[str(ROOT/"tests"),str(SRC/"scripts/revalidation"),str(SRC/"scripts/host_tools"),str(SRC)]
import test_s22plus_mainline_terminal_v1 as fixture
import s22plus_mainline_m4_v1 as m
import s22plus_d0_receipt as d0
import s22plus_v2_attended_registry as catalog
from s22plus_native_records_v3 import read,pin
from mainline.s22plus_wdt_h0 import watchdog_owner as owner


class Settlement(unittest.TestCase):
    def setUp(self):
        data=fixture.TerminalTests("test_running_or_uncertain_readiness_blocks_f1_and_is_not_retried")
        data.setUp()
        self.addCleanup(data.doCleanups)
        self.data=data
        self.worker=data.controller
        self.name=str(data.base)

    def completed(self):
        result=self.worker.check_readiness(self.name)
        self.assertTrue(result['dispatched'])
        self.data.settle()
        return self.data.base/d0.PHASE/result['readiness']['attempt']

    def state(self):
        return self.worker.status(self.name)['readiness']['state']

    def test_no_parent_result_before_or_after_restart(self):
        p=self.completed()
        (p/'result.json').unlink()
        self.assertEqual(self.state(),'D0_SETTLED')
        with patch.object(d0,'host_boot',return_value='new-epoch'),patch.object(d0,'clock',return_value=1):
            self.assertEqual(self.state(),'D0_SETTLED')
            with self.assertRaises(ValueError):
                d0.run(self.data.root,self.data.directory/'task.json',p.name,lambda *_:self.fail())
        self.assertFalse((self.data.directory/'grant.json').exists())

    def test_no_child_receipt_is_not_reaped_by_parent_exit(self):
        p=self.completed()
        self.data.approve()
        (p/'settled.json').unlink()
        self.assertEqual(self.state(),'DISPATCH_UNCERTAIN')
        with patch.object(d0,'host_boot',return_value='new-epoch'):
            self.assertEqual(self.state(),'DISPATCH_UNCERTAIN')
        self.assertFalse(self.worker.check_readiness(self.name)['dispatched'])
        with self.assertRaises(ValueError):
            self.worker.start(self.name)

    def test_prevent_start_is_exclusive(self):
        with patch.object(fixture.backend.subprocess,'Popen',side_effect=OSError('no spawn')):
            with self.assertRaises(OSError):
                self.worker.check_readiness(self.name)
        p=next((self.data.base/d0.PHASE).glob('attempt-*'))
        self.assertEqual(self.state(),'D0_NOT_STARTED')
        with self.assertRaises((FileExistsError,ValueError)):
            d0.run(self.data.root,self.data.directory/'task.json',p.name,lambda *_:self.fail())
        self.assertEqual(self.state(),'D0_NOT_STARTED')

    def test_process_must_exit(self):
        p=self.completed()
        intent=read(p/'intent.json')
        proc=read(p/'claim.json')['process']
        self.assertIsNone(d0.settlement(self.data.root,p,intent,lambda pid:proc))
        new=dict(proc,start_ticks=proc['start_ticks']+1)
        self.assertEqual(d0.settlement(self.data.root,p,intent,lambda pid:new),'D0_SETTLED')
        with self.assertRaises(ValueError):
            d0.settlement(self.data.root,p,dict(intent,task={}),lambda pid:new)

    def test_orphan_settlement_does_not_grant(self):
        p=self.completed()
        intent=pin(p/'intent.json')
        before=read(p/'claim.json')
        d0.prevent_start(p,intent)
        self.assertEqual(read(p/'claim.json'),before)
        (p/'result.json').unlink()
        self.data.approve()
        with self.assertRaises(ValueError):
            self.worker.start(self.name)
        self.assertFalse((self.data.directory/'fixture-start').exists())

    def test_settled_sibling_allows_only_current_validated_task(self):
        p=self.completed()
        (p/'result.json').unlink()
        data=self.data
        data.base=fixture.fixture(data.root,2)
        data.directory=data.base/'task-1'
        data.approve()
        with self.assertRaises(ValueError):
            self.worker.start(str(data.base))
        data.ready_for_f1()
        self.assertTrue(self.worker.start(str(data.base))['dispatched'])
        data.settle()
        self.assertTrue((data.directory/'fixture-start').is_file())
        self.assertFalse((Path(self.name)/'task-1/fixture-start').exists())

    def test_only_returned_receipt_eligible_for_use(self):
        p=self.completed()
        receipt=read(p/'settled.json')['result']
        task=pin(self.data.directory/'task.json')
        d0.require_returned(task,receipt)
        with self.assertRaises(ValueError):
            d0.require_returned(task,dict(receipt,sha256='0'*64))
        end=read(p/'settled.json')
        (p/'settled.json').unlink()
        with self.assertRaises(ValueError):d0.require_returned(task,receipt)
        fixture.save(p/'settled.json',dict(end,state='FAILED',result=None))
        with self.assertRaises(ValueError):d0.require_returned(task,receipt)
        self.assertTrue(self.worker.check_readiness(self.name)['dispatched'])
        self.data.settle()
        with self.assertRaises(ValueError):d0.require_returned(task,receipt)

    def test_preceding_complete_row_does_not_override_failed_child(self):
        p=self.completed()
        end=read(p/'settled.json')
        from s22plus_native_records_v3 import Journal
        Journal(self.data.directory/'journal').append('readiness-complete',result=end['result'])
        (p/'settled.json').unlink()
        fixture.save(p/'settled.json',dict(end,state='FAILED',result=None))
        task=pin(self.data.directory/'task.json')
        with self.assertRaises(ValueError):d0.require_returned(task,end['result'])
        self.data.approve()
        with self.assertRaises(ValueError):self.worker.start(self.name)
        self.assertTrue(self.worker.check_readiness(self.name)['dispatched'])

    def test_bound_corruption(self):
        p=self.completed()
        end=read(p/'settled.json')
        end['claim']['sha256']='f'*64
        self.data.approve()
        (p/'settled.json').unlink()
        fixture.save(p/'settled.json',end)
        with self.assertRaises(ValueError):self.state()


class Entries(unittest.TestCase):
    def setUp(self):
        self.one=dict(id='lan-20261220-1',after=m.V2_LOSS.ap,previous=catalog.ORIGIN,ap='1'*64,seal='2'*64)
        self.two=dict(id='lan-20261220-2',after=self.one['ap'],previous='3'*64,ap='4'*64,seal='5'*64)

    def compile(self,*rows):
        data=dict(target=catalog.TARGET,schema=catalog.TEMPLATE,entries=list(rows))
        return catalog.compile_catalog(data,m.Release,(m.V2_PILOT,m.V2_LOSS),'6'*64)

    def test_data_only_successor(self):
        a,b=self.compile(self.one,self.two).values()
        self.assertEqual(a.owner,b.previous_owner)
        self.assertEqual(a.previous_owner,m.V2_LOSS.owner)
        self.assertEqual(a.scope,b.scope)
        self.assertFalse(m.is_session(b))
        self.assertIn('6'*64,b.review)

    def test_forks_replay_unknown_fields(self):
        for edit in (dict(after=m.V2_LOSS.ap),dict(ap=self.one['ap']),dict(id=self.one['id']),
                     dict(previous=catalog.ORIGIN),dict(seal=self.one['seal']),dict(id='../other'),
                     dict(id='lan-20261220-01'),dict(command='ignored'),dict(seconds=7200)):
            with self.subTest(edit=edit),self.assertRaises(ValueError):
                self.compile(self.one,dict(self.two,**edit))
        with self.assertRaises(ValueError):self.compile(self.two)

    def test_no_automatic_authority(self):
        for version in m.V2_DATA.values():
            image=dict(schema=version.schema,ap=dict(sha256=version.ap),qualification=dict(sha256=version.seal))
            self.assertTrue(m.registered_v2(m.release(image)))
            m.require_recovery_image(image)
            with self.assertRaises(ValueError):m.session_release(image)
            with self.assertRaises(ValueError):m.release(dict(image,qualification=dict(sha256=m.V2_LOSS.seal)))
            with self.assertRaises(ValueError):m.release(dict(image,ap=dict(sha256=m.V2_PILOT.ap)))

    def test_input_drift_in_same_process(self):
        with patch.object(m,'V2_CATALOG_SHA','f'*64), self.assertRaises(ValueError):
            m.catalog_current()


class Socket:
    def __init__(self,phase,blocks):
        self.phase=phase
        self.blocks=iter(blocks)
        self.calls=0
        self.sent=0
    def __enter__(self):return self
    def __exit__(self,*ignored):pass
    def setsockopt(self,*args):pass
    def settimeout(self,*args):pass
    def bind(self,addr):self.local=addr[0]
    def getpeername(self):return self.peer
    def getsockname(self):return self.local,10
    def getsockopt(self,*args):return b'fixture\0' if len(args)==3 else 1
    def connect(self,peer):
        self.calls+=1
        if self.phase=='connect':raise TimeoutError()
        self.peer=peer
    def sendall(self,data):
        self.sent+=1
        if self.phase=='send':raise TimeoutError()
    def recv(self,n):
        item=next(self.blocks,None)
        if item is None:raise TimeoutError()
        return item


class Passive(unittest.TestCase):
    def test_one_request_failure_stages(self):
        head=b'HTTP/1.0 200 OK\r\n\r\n'
        body=b'Z'*owner.LAN_BYTES
        for phase,blocks,n in [('connect',[],0),('send',[],0),('first-byte',[],0),('headers',[b'HTTP/1.'],0),
                               ('body',[head[:-1],head[-1:]+b'Z'],1),('eof',[head,body],len(body))]:
            test=Socket(phase,blocks)
            trace={}
            with self.subTest(phase=phase),patch.object(owner.socket,'socket',return_value=test), \
                    patch.object(owner.socket,'if_nametoindex',return_value=3):
                with self.assertRaises(TimeoutError):
                    owner._fixed_web('peer','local','fixture',3,b'',lambda:None,trace=trace)
                self.assertEqual((trace['phase'],trace['body_bytes']),(phase,n))
                self.assertEqual(test.calls,1)
                self.assertEqual(test.sent,int(phase!='connect'))

    def test_observer_preserves_wire(self):
        body=b'Z'*owner.LAN_BYTES
        results=[]
        for diag in (None,{}):
            test=Socket('ok',[b'HTTP/1.0 200 OK\r\n\r\n',body,b''])
            with patch.object(owner.socket,'socket',return_value=test), \
                 patch.object(owner.socket,'if_nametoindex',return_value=3),patch.object(owner,'clock',return_value=12):
                results.append(owner._fixed_web('peer','local','fixture',3,hashlib.sha256(body).digest(),
                                                lambda:None,trace=diag))
        self.assertEqual(*results)


if __name__=='__main__':
    unittest.main()
