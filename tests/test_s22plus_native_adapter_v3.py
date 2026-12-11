"""Concrete V3 joins: real boot-only subprocess/raw producer and native C/PTY."""
from contextlib import contextmanager
import copy
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'workspace/public/src/scripts/revalidation'))
import s22plus_native_adapter_v3 as adapter
import s22plus_native_records_v3 as records
import s22plus_native_session_v3 as owner
import s22plus_native_task_v3 as task
from test_s22plus_boot_only_f1_transport import make_ap


class AdapterTests(unittest.TestCase):
    def setUp(self):
        temporary=tempfile.TemporaryDirectory(); self.addCleanup(temporary.cleanup)
        self.root=Path(temporary.name); self.private=self.root/'workspace/private'; self.private.mkdir(parents=True)
        self.directory=self.private/'operation'; self.directory.mkdir()
        self.client=adapter.Adapter(self.root,self.directory)
        self.odin=self.private/'odin-fixture'
        self.odin.write_text('#!/bin/sh\nprintf "Setup Connection\\nUpload Binaries\\nboot.img.lz4 100%%\\nClose Connection\\n"\n')
        self.odin.chmod(0o700)
        ap=self.private/'AP.tar.md5'; make_ap(ap)
        with adapter.transport.pin_boot_only_ap(ap,label='fixture',expected_size=ap.stat().st_size,
                expected_sha256=records.digest(ap.read_bytes())) as opened:
            member=adapter.transport.boot_only_member_receipt(opened,label='fixture')
        self.image=dict(ap=records.pin(ap),member=member,profile='thermal-v3-reconnect-ufs-drain-v1')
        self.request=dict(A=self.image,N=self.image,E=self.image,operation='experiment')
        self.configuration=dict(odin=records.pin(self.odin),lane={'fixture':True})

    def environment(self):
        @contextmanager
        def setup():
            ticket=adapter.transition.EndpointTicket('/dev/bus/usb/002/007','fixture-generation',1,0,'fixture-receipt','a'*64)
            with mock.patch.object(self.client,'configuration',return_value=self.configuration), \
                    mock.patch.object(self.client,'native_host',return_value=SimpleNamespace(holders=lambda:None)), \
                    mock.patch.object(adapter.target.lane,'revalidate_binding'), \
                    mock.patch.object(adapter.target,'download_identity',return_value={'fixture':True}), \
                    mock.patch.object(adapter.transition,'wait_for_single_live_endpoint',return_value=
                        adapter.transition.WaitResult(ticket,1,False)), \
                    mock.patch.object(adapter.transition,'revalidate_endpoint_ticket',return_value={'fixture':True}):
                yield
        return setup()

    def dispatch(self, step):
        def record(detail):
            records.Journal(self.directory/'journal').append('effect-intent',step=step.name,
                role=step.role,action=step.action,detail=detail)
        return record

    def test_actual_boot_only_subprocess_and_raw_recovery_after_result_cut(self):
        step=owner.Step('recover-android','transfer','A'); publish=adapter.publish
        def failure(path,value):
            if Path(path).name=='transport.json': raise OSError('publication cut')
            return publish(path,value)
        with self.environment(),mock.patch.object(adapter,'publish',side_effect=failure),self.assertRaises(OSError):
            self.client.transfer(step,self.request,guard=lambda:None,before_launch=self.dispatch(step))
        result=self.client.recover_transfer_result(step,self.request)
        self.assertTrue(result['completed'])
        with mock.patch.object(adapter.raw,'acquire_command',side_effect=AssertionError('H0 repair must not dispatch')):
            self.client.validate_result(step,result,self.request)
        self.assertEqual(len(list(self.client.folder(step.name).glob('attempt-*'))),1)

    def test_w12_ifindex_drift_stops_before_candidate_launch(self):
        import s22plus_mainline_m4_v1 as m4
        import s22plus_mainline_session_v1 as session
        import s22plus_mainline_task_v1 as mainline
        from mainline.s22plus_wdt_h0 import watchdog_owner

        lan = dict(interface='fixture-wlan', ifindex=7)
        qualification = records.publish(self.private/'delivery.json', dict(lan_plan=lan))
        version = m4.WATCHDOG_W12._replace(ap=self.image['ap']['sha256'], seal=qualification['sha256'])
        image = dict(self.image, profile='mainline-ram-v1', schema=version.schema, qualification=qualification)
        grant = records.publish(self.private/'grant.json', dict(deadline_ns=records.clock()+2100*10**9))
        request = dict(self.request, operation='mainline-ram', N=image, grant=grant)
        step = owner.Step('install-native-first', 'transfer', 'N')
        # The fixture executable records actual launches independently of capture/intent files.
        with self.odin.open('a') as script:
            script.write('echo launch >> "$0.calls"\n')
        self.configuration['odin'] = records.pin(self.odin)
        launches = self.odin.with_suffix('.calls')
        with self.environment(), mock.patch.object(m4, 'WATCHDOG_RELEASES', (version, m4.WATCHDOG_W3)), \
                mock.patch.dict(m4.WATCHDOG_MINUTES, {version: 10}), \
                mock.patch.object(session, 'arrival_deadline', return_value=records.clock()+90*10**9), \
                mock.patch.object(watchdog_owner.socket, 'if_nametoindex', return_value=8) as lookup:
            with mock.patch.object(mainline.profile, 'image_binding', return_value={}), \
                    self.assertRaisesRegex(ValueError, 'Wi-Fi peer link changed'):
                mainline.host_ready(dict(N=image, mainline_access={}), self.private)
            lookup.assert_called_once_with('fixture-wlan')
            lookup.side_effect = OSError('fixture interface missing')
            with mock.patch.object(mainline.profile, 'image_binding', return_value={}), \
                    self.assertRaisesRegex(OSError, 'fixture interface missing'):
                mainline.host_ready(dict(N=image, mainline_access={}), self.private)
            lookup.side_effect = None

            # Exercise the real transfer callback even if an earlier preflight was accepted.
            dispatch = mock.Mock()
            with self.assertRaisesRegex(ValueError, 'Wi-Fi peer link changed'):
                self.client.transfer(step, request, guard=lambda:None, before_launch=dispatch)
            dispatch.assert_not_called()
            self.assertFalse(launches.exists())
            self.assertFalse(list(self.client.folder(step.name).glob('attempt-*/launch.json')))

            lookup.return_value = 7
            result = self.client.transfer(step, request, guard=lambda:None, before_launch=self.dispatch(step))
            self.assertTrue(result['completed'])
            self.assertEqual(launches.read_text().splitlines(), ['launch'])

            # Recovery of A must work even when the Wi-Fi interface has disappeared.
            lookup.side_effect = OSError('interface removed')
            restore = owner.Step('recover-android', 'transfer', 'A')
            result = self.client.transfer(restore, request, guard=lambda:None, before_launch=self.dispatch(restore))
            self.assertTrue(result['completed'])
            self.assertEqual(launches.read_text().splitlines(), ['launch', 'launch'])

    def test_pc_readiness_failure_never_creates_a_transfer_intent(self):
        step=owner.Step('recover-android','transfer','A'); dispatch=mock.Mock()
        with self.environment(),mock.patch.object(self.client,'native_host',return_value=
                SimpleNamespace(holders=mock.Mock(side_effect=ValueError('root census unavailable')))), \
                self.assertRaises(ValueError):
            self.client.transfer(step,self.request,guard=lambda:None,before_launch=dispatch)
        dispatch.assert_not_called()
        self.assertFalse(list(self.client.folder(step.name).glob('attempt-*/odin.capture.json')))
        # A new original-recovery preparation is permitted before dispatch,
        # while keeping the failed attempt's evidence directory.
        with self.environment():
            result=self.client.transfer(step,self.request,guard=lambda:None,before_launch=self.dispatch(step))
        self.assertTrue(result['completed'])
        self.assertEqual(len(list(self.client.folder(step.name).glob('attempt-*'))),2)

    def test_expired_original_download_window_does_not_renew_at_transfer(self):
        step=owner.Step('install-experiment','transfer','E')
        records.Journal(self.directory/'journal').append('effect-intent',step='native-start',action='observe',
            role='N',detail=dict(departure_deadline_ns=1))
        dispatch=mock.Mock()
        with self.environment(),self.assertRaisesRegex(ValueError,'window expired'):
            self.client.transfer(step,self.request,guard=lambda:None,before_launch=dispatch)
        dispatch.assert_not_called()

    def test_slow_durable_intent_cannot_extend_download_dispatch_deadline(self):
        step=owner.Step('recover-android','transfer','A');current=[records.clock()]
        original=self.dispatch(step)
        def delayed(detail):
            original(detail);current[0]+=100_000_000_000
        with self.environment(),mock.patch.object(adapter,'clock',side_effect=lambda:current[0]), \
                self.assertRaisesRegex(ValueError,'during intent publication'):
            self.client.transfer(step,self.request,guard=lambda:None,before_launch=delayed)
        intents=[row for row in records.Journal(self.directory/'journal').rows() if row['event']=='effect-intent']
        self.assertEqual(len(intents),1)
        self.assertFalse(list(self.client.folder(step.name).glob('attempt-*/odin.capture.json')))

    def test_automatic_recovery_cap_survives_transfer_and_slow_intent(self):
        import s22plus_mainline_auto_recovery_v1 as automatic
        current=[records.clock()];step=owner.Step('recover-android','transfer','A')
        bound=dict(phase='PRE_N_DEPARTURE',deadline_ns=current[0]+5_000_000_000)
        receipt=records.publish(self.directory/'auto-window.json',bound)
        original=self.dispatch(step)
        def delayed(detail):original(detail);current[0]+=6_000_000_000
        with self.environment(),mock.patch.object(automatic,'window',return_value=bound), \
             mock.patch.object(adapter,'clock',side_effect=lambda:current[0]), \
             mock.patch.object(automatic,'clock',side_effect=lambda:current[0]), \
             self.assertRaisesRegex(ValueError,'during intent publication'):
            self.client.transfer(step,self.request,guard=lambda:None,before_launch=delayed,recovery_window=receipt)
        intents=[r for r in records.Journal(self.directory/'journal').rows() if r['event']=='effect-intent']
        self.assertEqual(len(intents),1)
        launch=records.read(records.verify(intents[0]['data']['detail']['launch']))
        self.assertEqual(launch['arrival_deadline_ns'],bound['deadline_ns'])
        self.assertFalse(list(self.client.folder(step.name).glob('attempt-*/odin.capture.json')))

    def test_automatic_recovery_actual_transfer_rejects_original_n_generation(self):
        import s22plus_mainline_auto_recovery_v1 as automatic
        from test_s22plus_automatic_recovery import measured_ticket
        from dataclasses import asdict
        step=owner.Step('recover-android','transfer','A');dispatch=mock.Mock()
        ticket=measured_ticket(self.directory,'origin-ticket',100)
        origin=records.publish(self.directory/'native-launch.json',dict(ticket=asdict(ticket)))
        bound=dict(phase='N_INTENDED',basis=origin,deadline_ns=records.clock()+5_000_000_000)
        receipt=records.publish(self.directory/'auto-window.json',bound)
        with self.environment(),mock.patch.object(automatic,'window',return_value=bound), \
             mock.patch.object(adapter.transition,'wait_for_single_live_endpoint',return_value=adapter.transition.WaitResult(ticket,1,False)), \
             self.assertRaisesRegex(ValueError,'original N Download generation'):
            self.client.transfer(step,self.request,guard=lambda:None,before_launch=dispatch,recovery_window=receipt)
        dispatch.assert_not_called()
        self.assertFalse(list(self.client.folder(step.name).glob('attempt-*/odin.capture.json')))

    def test_ticket_observers_do_not_repeat_full_guard_inside_ten_second_window(self):
        step=owner.Step('recover-android','transfer','A');calls=[]
        def guard():calls.append('guard')
        def revalidate(*args,**kwargs):
            self.assertEqual(kwargs['timeout_sec'],10)
            self.assertEqual(calls[-1],'guard')
            before=len(calls)
            for _ in range(2):kwargs['endpoint_observer_factory']()
            self.assertEqual(len(calls),before)
            calls.append('ticket')
            return {'fixture':True}
        with self.environment(),mock.patch.object(adapter.transition,'measured_usbfs_observer',return_value=object()),\
                mock.patch.object(adapter.transition,'revalidate_endpoint_ticket',side_effect=revalidate):
            self.client.transfer(step,self.request,guard=guard,before_launch=self.dispatch(step))
        self.assertEqual(calls,['guard','guard','ticket','guard'])

    def test_changed_inputs_at_dispatch_guard_stop_before_actual_subprocess(self):
        step=owner.Step('recover-android','transfer','A');calls=[]
        def guard():
            calls.append('guard')
            if len(calls)==3:raise ValueError('bound source changed')
        with self.environment(),self.assertRaisesRegex(ValueError,'bound source changed'):
            self.client.transfer(step,self.request,guard=guard,before_launch=self.dispatch(step))
        self.assertFalse(list(self.client.folder(step.name).glob('attempt-*/odin.capture.json')))
        failures=list(self.client.folder(step.name).glob('attempt-*/failure.json'));self.assertEqual(len(failures),1)
        failure=records.read(failures[0])
        self.assertEqual(failure['stage'],'dispatch-guard')
        self.assertEqual(failure['message'],'bound source changed')
        self.assertIn('ValueError: bound source changed',failure['traceback'])
        self.assertGreaterEqual(failure['elapsed_ns'],failure['stage_elapsed_ns'])
        self.assertEqual(failure['source'],records.pin(Path(adapter.__file__).resolve()))

    def test_endpoint_failure_is_saved_before_owner_and_record_failure_keeps_original(self):
        step=owner.Step('recover-android','transfer','A');dispatch=mock.Mock()
        original=adapter.transition.OdinTransitionError('endpoint generation changed')
        with self.environment(),mock.patch.object(adapter.transition,'revalidate_endpoint_ticket',side_effect=original):
            with self.assertRaises(adapter.transition.OdinTransitionError) as caught:
                self.client.transfer(step,self.request,guard=lambda:None,before_launch=dispatch)
        self.assertIs(caught.exception,original);dispatch.assert_not_called()
        failure=records.read(records.verify(original.transfer_failure))
        self.assertEqual(failure['stage'],'endpoint-revalidation')
        self.assertEqual(failure['message'],str(original))
        other=adapter.transition.OdinTransitionError('second independent H0 fixture')
        with self.environment(),mock.patch.object(adapter.transition,'revalidate_endpoint_ticket',side_effect=other),\
                mock.patch.object(adapter,'publish',side_effect=OSError('diagnostic disk full')):
            with self.assertRaises(adapter.transition.OdinTransitionError) as caught:
                self.client.transfer(step,self.request,guard=lambda:None,before_launch=dispatch)
        self.assertIs(caught.exception,other)
        self.assertEqual(other.__notes__,['Private transfer diagnostics failed: OSError'])
        self.assertFalse(list(self.client.folder(step.name).glob('attempt-*/odin.capture.json')))

    def test_prior_tail_attempt_is_shared_across_operation_directories(self):
        prior=self.private/'terminal.json'; records.publish(prior,dict(fixture=True))
        request=dict(prior_terminal=records.pin(prior))
        records.publish(self.directory/'operation.json',request)
        with mock.patch.object(adapter.registry,'begin_f1_owner'):
            self.client.claim_tail(request)
        another=self.private/'operation-2'; another.mkdir(); records.publish(another/'operation.json',request)
        with mock.patch.object(adapter.registry,'begin_f1_owner'),self.assertRaises(FileExistsError):
            adapter.Adapter(self.root,another).claim_tail(request)
        self.assertFalse((another/'tail-attempt.json').exists())

    def test_storage_tail_claim_preserves_its_already_consumed_recovery_owner(self):
        prior=self.private/'terminal.json';records.publish(prior,dict(fixture=True))
        request=dict(prior_terminal=records.pin(prior))
        operation=records.publish(self.directory/'operation.json',request)
        adapter.registry.begin_f1_owner(self.root,self.directory,operation['sha256'])
        self.client.claim_tail(request)
        adapter.registry.require_f1_owner(self.root,self.directory,operation['sha256'])
        self.assertTrue(self.client.native_attempt_started(request))
        another=self.private/'different-operation';another.mkdir()
        with self.assertRaises(adapter.registry.RegistryError):
            adapter.registry.require_f1_owner(self.root,another,operation['sha256'])

    def test_original_a_must_still_exist_at_native_transfer_but_is_not_read_for_completed_a(self):
        step=owner.Step('install-experiment','transfer','E')
        other=self.private/'native.tar.md5';make_ap(other)
        self.request['E']=dict(ap=records.pin(other),member=self.image['member'])
        records.Journal(self.directory/'journal').append('effect-intent',step='native-start',action='observe',
            role='N',detail=dict(departure_deadline_ns=records.clock()+30_000_000_000))
        Path(self.image['ap']['path']).unlink()
        dispatch=mock.Mock()
        with self.environment(),self.assertRaises((OSError,adapter.transport.F1TransportError)):
            self.client.transfer(step,self.request,guard=lambda:None,before_launch=dispatch)
        dispatch.assert_not_called()
        make_ap(Path(self.image['ap']['path']))
        recover=owner.Step('recover-android','transfer','A')
        with self.environment():self.client.transfer(recover,self.request,guard=lambda:None,before_launch=self.dispatch(recover))
        Path(self.image['ap']['path']).unlink()
        self.assertTrue(self.client.android_transfer_completed(self.request))

    def test_completed_a_remains_completed_after_the_gpt_ordinary_reboot_intent(self):
        step=owner.Step('recover-android','transfer','A')
        with self.environment():self.client.transfer(step,self.request,guard=lambda:None,before_launch=self.dispatch(step))
        self.request['operation']='gpt-reserve'
        records.Journal(self.directory/'journal').append('effect-intent',step='android-reboot',action='reboot',role='A',detail={})
        Path(self.image['ap']['path']).unlink()
        self.assertTrue(self.client.android_transfer_completed(self.request))
        records.Journal(self.directory/'journal').append('effect-intent',step='recover-native',action='transfer',role='N',detail={})
        self.assertFalse(self.client.android_transfer_completed(self.request))

    def test_grant_cannot_expand_task_clock_capacity_or_recovery(self):
        value=dict(seconds=600,operation_budget=2,recovery_mode='attended')
        path=self.directory/'task.json'; records.publish(path,value); receipt=records.pin(path)
        grant=dict(schema=records.SCHEMA,task=receipt,directory=str(self.directory),host_boot=records.host_boot(),
            opened_ns=1,deadline_ns=600_000_000_001,operation_budget=2,recovery_mode='attended',
            operator_statement='fixture returned statement',returned_approval=task.approval_text(value,receipt))
        task.validate_grant(value,grant,self.directory/'grant.json')
        for changes in (dict(deadline_ns=grant['deadline_ns']+1),dict(operation_budget=3),dict(recovery_mode='deferred')):
            with self.subTest(changes=changes),self.assertRaises(ValueError):
                task.validate_grant(value,dict(grant,**changes),self.directory/'grant.json')

    def test_same_task_census_requires_completed_bootstrap_admission_and_unused_tail(self):
        directory=self.private/'task';directory.mkdir()
        value=dict(operations=['bootstrap','storage-census'],N=self.image,A=self.image,
            admission=None,prior_terminal=None,reentry=False,hud=False,usb_reconnect=False)
        grant=dict(task=records.publish(directory/'task.json',value),directory=str(directory))
        with self.assertRaisesRegex(ValueError,'no V3 admission and closed tail'):
            self.client.prepare('storage-census',grant)
        completed=directory/'operation-0001';completed.mkdir()
        tail=records.publish(completed/'terminal.json',dict(terminal_state='NATIVE_CLOSED_HEALTHY'))
        with self.assertRaisesRegex(ValueError,'no V3 admission and closed tail'):
            self.client.prepare('storage-census',grant)
        admission=records.publish(completed/'admission.json',dict(fixture=True))
        with mock.patch.object(self.client,'admission') as verify_admission, \
                mock.patch.object(self.client,'tail') as verify_tail:
            request=self.client.prepare('storage-census',grant)
            self.assertEqual(request['prior_terminal'],tail);self.assertEqual(request['admission'],admission)
            verify_admission.assert_called_once_with(admission,self.image,value)
            verify_tail.assert_called_once_with(tail,self.image,value)
            claim=self.client.tail_claim_path(tail);claim.parent.mkdir(parents=True,exist_ok=True)
            records.publish(claim,dict(fixture=True))
            with self.assertRaisesRegex(ValueError,'already has an authentication attempt'):
                self.client.prepare('storage-census',grant)

    def test_native_bootstrap_requires_predecessor_admission_and_unattempted_tail(self):
        directory=self.private/'task';directory.mkdir()
        tail=records.publish(self.private/'predecessor-terminal.json',dict(fixture='old native tail'))
        admission=records.publish(self.private/'predecessor-admission.json',dict(fixture='old N admission'))
        start=dict(N=dict(self.image,run_id_hex='a'*32),admission=admission,prior_terminal=tail)
        value=dict(operations=['bootstrap'],N=self.image,A=self.image,
            admission=None,prior_terminal=None,reentry=False,hud=False,usb_reconnect=False,
            bootstrap_start=start)
        grant=dict(task=records.publish(directory/'task.json',value),directory=str(directory))
        with mock.patch.object(self.client,'admission') as verify_admission, \
                mock.patch.object(self.client,'tail') as verify_tail:
            request=self.client.prepare('bootstrap',grant)
            self.assertEqual(request['S'],start['N'])
            self.assertEqual(request['prior_terminal'],tail)
            verify_admission.assert_called_once_with(admission,start['N'],value)
            verify_tail.assert_called_once_with(tail,start['N'],value)
            claim=self.client.tail_claim_path(tail);claim.parent.mkdir(parents=True,exist_ok=True)
            records.publish(claim,dict(fixture=True))
            with self.assertRaisesRegex(ValueError,'already attempted'):self.client.prepare('bootstrap',grant)

    def test_native_bootstrap_context_keeps_predecessor_tail_distinct_from_fresh_n(self):
        predecessor=dict(run_id_hex='a'*32)
        request=dict(operation='bootstrap',reentry=False,hud=False,N=self.image,S=predecessor,
            prior_terminal={'fixture':'tail'})
        prior=dict(nonce_sha256='1'*64,kernel_boot_identity_sha256='2'*64)
        last=dict(nonce_sha256='3'*64,kernel_boot_identity_sha256='2'*64)
        with mock.patch.object(self.client,'configuration',return_value={}), \
                mock.patch.object(self.client,'tail',return_value=prior) as tail, \
                mock.patch.object(self.client,'recover_step_result',return_value={'proof':last}):
            first=self.client.context(owner.operation_steps(request)[0],request)
            self.assertEqual(first['previous'],prior);self.assertFalse(first['first_boot'])
            tail.assert_called_with(request['prior_terminal'],predecessor,{})
            new=self.client.context(owner.operation_steps(request)[2],request)
            self.assertIsNone(new['previous']);self.assertTrue(new['first_boot'])
            self.assertEqual(new['seen_nonces'],['1'*64,'3'*64])


class NativeAdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import test_s22plus_native_observation_v3 as observation_test
        observation_test.ObservationTests.setUpClass.__func__(cls)
        cls.running = observation_test.ObservationTests.running
        cls.host_fixture = observation_test.HostFixture

    def test_completed_detach_aggregate_cut_reconstructs_through_concrete_adapter(self):
        with tempfile.TemporaryDirectory() as temporary,self.running() as ctx:
            root=Path(temporary); directory=root/'workspace/private/operation'; directory.mkdir(parents=True)
            client=adapter.Adapter(root,directory); step=owner.steps('bootstrap')[2]
            request=dict(operation='bootstrap',reentry=False,hud=False,usb_reconnect=False,prior_terminal=None,N=self.image)
            publish=adapter.native.publish
            def unavailable(path,value):
                if Path(path).name=='attempt.json': raise OSError('aggregate publication cut')
                return publish(path,value)
            with mock.patch.object(client,'wait_native'),mock.patch.object(client,'native_host',return_value=
                    self.host_fixture(ctx)),mock.patch.object(adapter.native,'publish',side_effect=unavailable), \
                    self.assertRaises(adapter.native.NativeClosePublicationError):
                client.observe(step,request,guard=lambda:None,before_terminal=lambda:None)
            self.assertIsNone(ctx.fd)
            self.assertTrue(client.final_protocol_completed(step,request))
            with mock.patch.object(adapter.native,'observe',side_effect=AssertionError('no native replay')):
                result=client.recover_step_result(step,request)
                client.validate_result(step,result,request)
            self.assertTrue(result['proof']['native_health_proved'])
            self.assertTrue((client.folder(step.name)/'attempt.json').exists())


if __name__=='__main__': unittest.main()
