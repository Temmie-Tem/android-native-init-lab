"""H0 only. Exercise a single prepared cycle with temporary records and the fake adapter."""
from pathlib import Path
import sys
import threading
import time
from unittest import mock

import test_s22plus_autonomous_cycle_v1 as fixtures
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'workspace/public/src/scripts/host_tools'))
import s22plus_approved_terminal_tasks_v1 as backend
import s22plus_approved_terminal_persistent_v1 as worker

cycle = fixtures.cycle_mod
records = cycle.records
TOOL = 'run_autonomous_candidate'


class RemoteCycleTests(fixtures.CandidateMixin, fixtures.Base):
    def patch(self, obj, key, value):
        handle = mock.patch.object(obj,key,value)
        handle.start()
        self.addCleanup(handle.stop)

    def setUp(self):
        super().setUp()
        # The existing fixture imports the cycle under a private module identity.
        modules = mock.patch.dict(sys.modules, {'s22plus_autonomous_cycle_v1':cycle})
        modules.start()
        self.addCleanup(modules.stop)
        self.c = self.cycle(h0=fixtures.FakeH0(self))
        self.c.record_grant(self.line())
        lease = self.c.take('codex','test')
        self.health(debug_level='0x4f4c',battery_temp_decic=260)
        self.q = self.outputs/'s22plus-session-fixture-h0-20261214-1'
        self.candidate(review=False).rename(self.q)
        self.assertEqual(self.run_review(self.q)['verdict'],'PASS')
        self.assertEqual(self.c.qualify(self.q)['status'],'PASS')
        task = self.c.run(self.q,'codex','test',prepare_only=True)['task']
        self.base_dir = Path(task['path']).parents[1]
        self.task_dir = self.base_dir/'task-1'
        image = records.read(self.base_dir/'session-image.json')
        self.bound = dict(task=task,task_value=dict(N=image,recovery_mode='automatic'),base=self.base_dir,
                          operation='mainline-ram',namespace='ml001',directory=self.task_dir,
                          preceding_closed=records.pin(self.c.last_healthy_closed()))
        self.controller = backend.Controller(self.root,bridge_check=lambda root:dict(identity='fixture'))
        self.controller.bundle = mock.Mock(return_value=self.bound)
        self.request = dict(preparation_directory=str(self.base_dir),driver='codex',session='test',
            generation=lease['generation'],grant_sha256=records.pin(self.state/'grant.json')['sha256'],
            task_sha256=task['sha256'])
        self.folder = self.base_dir/backend.REMOTE
        outer = self
        self.started = []
        self.on_ready = lambda: None
        self.healthy = True
        self.on_start = 'PROCESS_EXITED'
        class Adapter(fixtures.FakeAdapter):
            def __init__(self, root, controller):
                outer.assertEqual((root,controller),(outer.root,outer.controller))
                super().__init__(cycle=outer.c,state=outer.on_start)
                self.started = outer.started

            def readiness(self, base, tick=None):
                outer.assertEqual(base,outer.base_dir)
                outer.on_ready()
                return outer.health('fresh',debug_level='0x4f4c',battery_temp_decic=300 if outer.healthy else 490)

        init = cycle.Cycle.__init__
        def create(job,root,**kw):
            outer.assertEqual(root,outer.root)
            return init(job,root,clock=outer.clock,base=outer.base,allowlist=outer.allowlist,
                        h0=outer.c.h0,adapter=kw.get('adapter') or outer.c.adapter)
        self.patch(cycle.Cycle,'__init__',create)
        self.patch(cycle,'DeviceAdapter',Adapter)
        self.ordinary = mock.Mock()
        self.patch(cycle,'require_ordinary_terminal',self.ordinary)

    def submit(self,**updates):
        return self.controller.call(TOOL,dict(self.request,**updates))

    def wait(self):
        result = self.folder/'result.json'
        end = time.monotonic()+6
        while not result.exists() and time.monotonic()<end:
            time.sleep(.01)
        return records.read(result)

    def test_nested_delivery_requires_exact_registration(self):
        import s22plus_mainline_m4_v1 as m4
        folder = self.outputs/'s22plus-v2-lan-qualification-20261217'/'01'
        folder.mkdir(parents=True)
        image = self.bound['task_value']['N']
        prior = self.bound['preceding_closed']
        delivery = records.publish(folder/'delivery.json', dict(records.read(records.verify(image['qualification'])),
                                                               predecessor=prior))
        records.publish(folder/m4.SESSION_REGISTRATION, dict(m4.registration(image['qualification']), delivery=delivery))
        image['qualification'] = delivery
        study = m4.V2_LOSS._replace(ap=image['ap']['sha256'], seal=delivery['sha256'], previous=prior['sha256'],
                                    delivery=str((folder/'delivery.json').relative_to(self.root)))
        with self.assertRaises(ValueError):
            backend.remote_binding(self.controller, self.c, self.request)
        with mock.patch.dict(m4.V2_DATA, fixture=study), mock.patch.object(m4, 'V2_ATTENDED', (*m4.V2_ATTENDED, study)):
            self.assertEqual(backend.remote_binding(self.controller, self.c, self.request)['delivery'], delivery)
            image['qualification'] = records.publish(folder/'copy.json', records.read(folder/'delivery.json'))
            with self.assertRaisesRegex(ValueError, 'wrong registered V2 delivery'):
                backend.remote_binding(self.controller, self.c, self.request)

    def test_one_normal_return_and_durable_replay_rejection(self):
        self.assertTrue(self.submit()['accepted'])
        result = self.wait()
        self.assertEqual(result['state'],'CLOSED_HEALTHY',result)
        self.assertEqual(self.started,[self.base_dir])
        self.assertIsNone(self.c.read_lease()['open_effect'])
        self.assertEqual(self.c.read_lease()['owner']['session'],'test')
        self.assertGreaterEqual(self.ordinary.call_count,2)
        with self.assertRaises(ValueError):
            self.submit()

    def test_rpc_schema_and_bad_arguments(self):
        row, = [r for r in worker.tools() if r['name']==TOOL]
        self.assertEqual(set(row['inputSchema']['required']),set(self.request))
        self.assertFalse(row['inputSchema']['additionalProperties'])
        self.assertTrue(row['annotations']['destructiveHint'])
        self.assertFalse(row['annotations']['idempotentHint'])
        for bad in (dict(driver='other'),dict(driver='claude'),dict(session='other'),dict(generation=True),
                    dict(generation=99),dict(grant_sha256='0'*64),dict(task_sha256='0'*64),dict(argv=['test']),
                    dict(preparation_directory=str(self.q)),dict(preparation_directory=str(self.base_dir)+'/..'),
                    dict(approval='text'),dict(recover=True),dict(task_sha256=None),dict(grant_sha256='0'*63)):
            with self.subTest(keys=bad), self.assertRaises((ValueError,OSError)):
                self.submit(**bad)
        self.assertFalse(self.folder.exists())

    def test_entry_needs_ordinary_identity_and_review(self):
        self.ordinary.side_effect = ValueError('identity')
        with self.assertRaisesRegex(ValueError,'identity'):
            self.submit()
        self.ordinary.side_effect = None
        self.controller.bridge_check = lambda root: {}
        with self.assertRaises(ValueError):
            self.submit()
        self.assertFalse(self.folder.exists())

    def test_no_attended_or_preconsumed_owner(self):
        with self.assertRaises(ValueError):
            self.controller.call('start_approved_task',dict(preparation_directory=str(self.base_dir)))
        with mock.patch.dict(self.bound['task_value'],recovery_mode='attended'),self.assertRaises(ValueError):
            self.submit()
        for path in (self.base_dir/'operator-approval.json',self.base_dir/'session-approval.json',
                     self.task_dir/'grant.json',self.task_dir/'closed.json'):
            path.write_bytes(b'{}')
            with self.assertRaises(ValueError):
                self.submit()
            path.unlink()
        self.assertFalse(self.folder.exists())

    def test_stopped_during_readiness_does_not_dispatch(self):
        self.healthy = False
        self.submit()
        self.assertEqual(self.wait()['state'],'STOPPED')
        self.assertEqual(self.started,[])
        self.assertFalse((self.base_dir/'session-approval.json').exists())

    def test_lease_generation_changes_before_approval(self):
        def change():
            self.c.release('codex','test')
            self.c.take('codex','test')
        self.on_ready = change
        self.submit()
        self.assertEqual(self.wait()['state'],'STOPPED')
        self.assertEqual(self.started,[])
        self.assertFalse((self.base_dir/'session-approval.json').exists())

    def test_changed_manifest_or_expired_authority(self):
        self.clock.now += 32*86400
        with self.assertRaises(ValueError):
            self.submit()
        self.clock.now -= 32*86400
        with (self.q/cycle.MANIFEST).open('ab') as f:
            f.write(b' ')
        self.submit()
        self.assertEqual(self.wait()['state'],'STOPPED')
        self.assertEqual(self.started,[])

    def test_disconnected_client_and_duplicate_during_run(self):
        entered = threading.Event()
        resume = threading.Event()
        def block():
            entered.set()
            resume.wait(5)
        self.on_ready = block
        self.submit()
        try:
            self.assertTrue(entered.wait(3))
            with self.assertRaises(ValueError):
                self.submit()
        finally:
            resume.set()
        result = self.wait()
        self.assertEqual(result['state'],'CLOSED_HEALTHY',result)
        self.assertEqual(self.started,[self.base_dir])

    def test_uncertain_dispatch_keeps_original_effect(self):
        self.on_start = 'RAISE'
        self.submit()
        self.assertEqual(self.wait()['state'],'STOPPED')
        self.assertEqual(self.started,[self.base_dir])
        self.assertEqual(self.c.read_lease()['open_effect']['base'],str(self.base_dir))
        with self.assertRaises(ValueError):
            self.submit()

    def test_no_legacy_rpc_for_automatic_recovery(self):
        with mock.patch.object(self.controller,'continuation_binding') as binding:
            for name in backend.CONTINUATIONS:
                with self.subTest(name=name),self.assertRaisesRegex(ValueError,'attended cycle recovery'):
                    self.controller.call(name,dict(preparation_directory=str(self.base_dir)))
            binding.assert_not_called()
        for phase,_ in backend.CONTINUATIONS.values():
            self.assertFalse((self.base_dir/phase).exists())

    def interrupted(self,live=False):
        owner = self.outputs/'s22plus-autonomous-run-h0-20261001-99'
        taskdir = owner/'task-1'
        taskdir.mkdir(parents=True)
        folder = owner/backend.REMOTE
        folder.mkdir()
        task = records.publish(taskdir/'task.json',dict(fixture='original'))
        identity = backend.process_identity(backend.os.getpid())
        if not live:
            identity['start_ticks'] -= 1
        intent = records.publish(folder/'intent.json',dict(schema='s22plus-terminal-autonomous-v1',
            task=task,pins=dict(task=task),process=identity))
        records.publish(folder/'spawned.json',dict(intent=intent,process=identity))
        return taskdir,task

    def close_prior(self,taskdir,task):
        state = 'ANDROID_CLOSED_HEALTHY'
        terminal = records.publish(taskdir/'terminal.json',dict(terminal_state=state,research_closed=True))
        records.publish(taskdir/'closed.json',dict(task=task,terminal_state=state,current_android_terminal=terminal,
                        original_A_transfers_total=1, original_N_transfers_total=1))
        # Keep the fixture predecessor newer than this historical owner.
        backend.os.utime(taskdir/'closed.json',(1,1))

    def test_interrupted_result_only_settled_exact_prior_close_allows_next(self):
        taskdir,task = self.interrupted()
        with self.assertRaises(ValueError):
            self.submit()
        self.close_prior(taskdir,task)
        self.submit()
        result = self.wait()
        self.assertEqual(result['state'],'CLOSED_HEALTHY',result)
        self.assertEqual(self.started,[self.base_dir])

    def test_live_prior_still_blocks_even_with_close(self):
        self.close_prior(*self.interrupted(live=True))
        with self.assertRaises(ValueError):
            self.submit()
        self.assertFalse(self.folder.exists())

    def test_wrong_prior_task_cannot_resolve_missing_result(self):
        taskdir,task = self.interrupted()
        self.close_prior(taskdir,dict(task,sha256='a'*64))
        with self.assertRaises(ValueError):
            self.submit()
        self.assertFalse(self.folder.exists())


class BackendLifetimeTests(fixtures.unittest.TestCase):
    def test_detached_cycle_finishes_after_backend_reply(self):
        """A real fresh interpreter must keep running after the client receives its frame."""
        import subprocess
        import tempfile
        source = r"""
import json, pathlib, sys, time
import test_s22plus_autonomous_terminal as test
folder = pathlib.Path(sys.argv[1])
case = test.RemoteCycleTests()
case.setUp()
backend = test.backend
publish = backend.records.publish
def record(path, value, *args, **kwargs):
    result = publish(path, value, *args, **kwargs)
    if path == case.folder/'result.json':
        (folder/'outcome').write_text(value['state']+' '+value.get('detail','') if value['state']!='CLOSED_HEALTHY' else value['state'])
    return result
backend.records.publish = record
def delayed_readiness():
    deadline = time.monotonic()+10
    while not (folder/'continue').exists():
        if time.monotonic()>deadline: raise TimeoutError('client saw no reply')
        time.sleep(.02)
    # Exercise a lazy import that registers a shutdown callback and starts a waiter.
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=1) as pool:
        assert pool.submit(int,'1').result()==1
case.on_ready = delayed_readiness
backend.Controller = lambda *a,**kw: case.controller
(folder/'request').write_text(json.dumps(dict(tool=test.TOOL,arguments=case.request,review={})))
(folder/'path').write_text(str(case.folder))
backend._serve_request()
"""
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td)
            with subprocess.Popen([sys.executable,'-B','-c',source,td], cwd=Path(__file__).parent,
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as p:
                limit = time.monotonic()+10
                while not (folder/'path').exists() and p.poll() is None and time.monotonic()<limit:
                    time.sleep(.02)
                if not (folder/'path').exists():
                    self.fail(p.communicate(timeout=15)[1].decode()[-500:])
                intent_dir = Path((folder/'path').read_text())
                p.stdin.write((folder/'request').read_bytes()+b'\n')
                p.stdin.flush()
                import json
                reply = json.loads(p.stdout.readline())
                self.assertTrue(reply['value']['accepted'],reply)
                self.assertFalse((intent_dir/'result.json').exists())
                time.sleep(.1)
                (folder/'continue').touch()
                _,errors = p.communicate(timeout=15)
                self.assertEqual(p.returncode,0,errors.decode())
                # The temporary fixture is cleaned on process exit. Retain only its verdict.
                self.assertEqual((folder/'outcome').read_text(),'CLOSED_HEALTHY')
