"""Concrete fixed S22+ I/O for the V3 session owner; no legacy live owner."""
from dataclasses import asdict
from contextlib import contextmanager
import os
from pathlib import Path
import time
import traceback
import uuid

import consumed_candidate_registry_v1 as registry
import device_action_raw_capture_v1 as raw
import s22plus_boot_only_f1_transport as transport
import s22plus_native_host_v3 as host_module
import s22plus_native_observation_v3 as native
import s22plus_native_gpt_profile_v1 as gpt
import s22plus_native_ext4_profile_v1 as fs
import s22plus_native_root_inspect_profile_v1 as inspection
import s22plus_native_userspace_probe_profile_v1 as probe
import s22plus_native_preflight_profile_v1 as preflight
import s22plus_native_staged_preflight_profile_v1 as staged
import s22plus_switch_root_profile_v1 as switch
import s22plus_debian_handoff_profile_v1 as handoff
import s22plus_native_journal_recovery_profile_v1 as journal
import s22plus_native_evidence_profile_v1 as evidence
import s22plus_native_log_profile_v1 as calibration
import s22plus_debian_early_profile_v1 as early
import s22plus_debian_integrated_profile_v1 as integrated
import s22plus_debian_autoboot_profile_v1 as autoboot
import s22plus_native_root_inspect_session_v1 as inspection_session
import s22plus_native_target_io_v3 as target
import s22plus_odin_transition_core as transition
from s22plus_native_records_v3 import (SCHEMA, Journal, clock, digest, pin, private_path,
    publish, read, require, verify)
from s22plus_native_session_v3 import steps, operation_steps

AP_MAXIMUM=128*1024*1024
# Retain module-load provenance even if a later guard detects on-disk edits.
TRANSFER_SOURCE=pin(Path(__file__).resolve())


def before_window_transfer(image,grant,now):
    if image['profile']=='mainline-ram-v1':
        from s22plus_mainline_profile_v1 import wifi_ten, backup_image, m4_image
        if m4_image(image):
            from s22plus_mainline_m4_v1 import check_w12_wifi_interface, require_recovery_image
            from mainline.s22plus_root_handoff_h0.m4_collect import check_budget
            from s22plus_mainline_m4_v1 import APT_RELEASES, PC_MINUTES, release, check_apt_start_clock, watchdog_minutes
            require_recovery_image(image)
            check_w12_wifi_interface(image, grant=grant)
            version=release(image)
            if version in APT_RELEASES:
                check_apt_start_clock(version=release(image))
            from s22plus_mainline_m4_v1 import BV2
            check_budget(grant['deadline_ns'], 'departure', now,
                         service_minutes=PC_MINUTES.get(version, watchdog_minutes(version)),
                         bv2_feature=version in BV2.values())
        if backup_image(image):
            from s22plus_mainline_backup_v1 import exact_span
            require(now+exact_span(image)+680_000_000_000<=grant['deadline_ns'], 'backup lacks original-A and health reserve')
        if wifi_ten(image):
            from s22plus_mainline_wifi_ten_v1 import require_return_reserve
            require_return_reserve(image,grant,now)
        return
    if image['profile']=='loader-android-v1':return
    if image['profile']==autoboot.PROFILE:
        from s22plus_debian_file_profile_v1 import before_transfer
        from s22plus_debian_reboot_access_v1 import selected as reboot_selected
        before_transfer(grant,now,boots=2 if reboot_selected(dict(operation=autoboot.OPERATION,N=image)) else 1)
    elif image['profile'] in early.WINDOW_PROFILES:
        early.before_window_transfer(image,grant,now)


def image_identity(image, binding):
    """Content keys use the existing global registry, including historic claims."""
    return registry.derive_candidate_identity({'target':dict(model='SM-S906N',device='g0q')},
        dict(manifest_id='s22plus-'+image['namespace']+'-v3',run_id=image['run_id_hex'],
            candidate_ap=image['ap'],allowed_member='boot.img.lz4'),image['ap']['sha256'],
        approval_binding_sha256=binding,candidate_receipt=dict(size=image['ap']['size'],
            sha256=image['ap']['sha256'],member=image['member']))


def image_valid(image, *, artifact_bytes=False):
    if image.get('profile')=='loader-android-v1':
        from s22plus_loader_android_profile_v1 import image_binding
        return image_binding(image,artifact_bytes=artifact_bytes)
    if image.get('profile')=='mainline-ram-v1':
        from s22plus_mainline_profile_v1 import image_binding
        return image_binding(image,artifact_bytes=artifact_bytes)
    if image.get('profile') in (*early.PROFILES,integrated.PROFILE,autoboot.PROFILE):
        selected=autoboot if image['profile']==autoboot.PROFILE else integrated if image['profile']==integrated.PROFILE else early
        if image['profile'] in early.CHECKED_FILE_PROFILES:
            from s22plus_debian_file_qualification_v1 import binding
            bound=binding(image,selected.image_binding)
        else:bound=selected.image_binding(image)
        if artifact_bytes:
            if selected is autoboot:
                from s22plus_debian_autoboot_qualification_v1 import archive_binding
                archive_binding(image,bound)
                return
            if selected is integrated or image['profile'] in early.CHECKED_FILE_PROFILES:
                integrated.archive_binding(image,bound)
                return
            with transport.pin_boot_only_ap(Path(image['ap']['path']),label='Debian early image',
                    expected_size=image['ap']['size'],expected_sha256=image['ap']['sha256']) as ap:
                require(transport.boot_only_member_receipt(ap,label='Debian early')==image['member'],
                    'qualified early boot member differs')
        return
    exporters={calibration.PROFILE:'s22plus_native_log_artifact_v1_h0.py',
        'thermal-v3-reconnect-v1':'s22plus_native_artifact_v3_h0.py',
        'thermal-v3-reconnect-ufs-v1':'s22plus_native_ufs_artifact_v1_h0.py',
        'thermal-v3-reconnect-ufs-drain-v1':'s22plus_native_output_drain_artifact_v1_h0.py',
        gpt.PROFILE:'s22plus_native_gpt_artifact_v1_h0.py',
        inspection.PROFILE:'s22plus_native_root_inspect_artifact_v1_h0.py',
        probe.PROFILE:'s22plus_native_userspace_probe_artifact_v1_h0.py',
        preflight.PROFILE:'s22plus_native_preflight_artifact_v1_h0.py',
        staged.PROFILE:'s22plus_native_staged_preflight_artifact_v1_h0.py',
        switch.PROFILE:'s22plus_switch_root_artifact_v1_h0.py',
        handoff.PROFILE:'s22plus_debian_handoff_artifact_v1_h0.py',
        journal.PROFILE:'s22plus_native_journal_recovery_artifact_v1_h0.py',
        evidence.PROFILE:'s22plus_native_evidence_artifact_v1_h0.py',
        **{p:'s22plus_native_ext4_artifact_v1_h0.py' for p in fs.PROFILES}}
    keys={'schema','namespace','run_id_hex','profile','version','ap','member','key',
        'qualification','runtime_sources'}
    if image.get('profile')==calibration.PROFILE:keys.update(('log_calibration','gpt','android_return'))
    if image.get('profile')==gpt.PROFILE:keys.add('gpt')
    if image.get('profile') in fs.PROFILES:keys.update(('filesystem','gpt','android_return'))
    if image.get('profile') in (inspection.PROFILE,probe.PROFILE,staged.PROFILE,switch.PROFILE,journal.PROFILE,evidence.PROFILE):keys.update(('root_inspection','gpt','android_return'))
    if image.get('profile') == preflight.PROFILE:keys.update(('preflight','gpt','android_return'))
    if image.get('profile') == probe.PROFILE:keys.add('userspace_probe')
    if image.get('profile') == staged.PROFILE:keys.add('staged_preflight')
    if image.get('profile') == journal.PROFILE:keys.add('journal_recovery')
    if image.get('profile') == evidence.PROFILE:keys.add('root_evidence')
    if image.get('profile') == switch.PROFILE:keys.add('switch_root')
    if image.get('profile') == handoff.PROFILE:keys.update(('debian_handoff','root_admission','gpt','android_return'))
    require(set(image)==keys and image['schema']=='s22plus-native-image-v3'
        and image['profile'] in exporters,'native image qualification schema differs')
    native.identity(image); native.key_bytes(image)
    qualification=read(verify(image['qualification']))
    require(qualification['schema']=='s22plus-native-artifact-qualification-v3'
        and qualification['image']=={key:value for key,value in image.items() if key!='qualification'}
        and qualification['ab_identical'] is True and qualification['actual_ap_join'] is True,
        'native artifact qualification differs')
    built=read(verify(qualification['builder_result']))
    verify(qualification['exporter'])
    require(qualification['exporter']['path']==str(Path(__file__).resolve().parents[1]/'analysis'/exporters[image['profile']])
        and built['schema']=='s22plus-native-thermal-build-v1' and built['verdict']=='PASS_NATIVE_THERMAL_BUILD_H0'
        and built['byte_identical'] is True and built['candidate']['a']==built['candidate']['b']
        and built['source_inputs']==image['runtime_sources'] and built['run_id_hex']==image['run_id_hex']
        and built['native_selection']['namespace']==image['namespace']
        and built['native_selection']['display_version']==image['version']
        and built['native_selection']['auth_key']=={name:image['key'][name] for name in ('size','sha256')}
        and built['candidate']['a']['ap_tar_md5']=={name:image['ap'][name] for name in ('size','sha256')}
        and built['candidate']['a']['boot_img_lz4']=={name:image['member'][name] for name in ('size','sha256')},
        'native qualification does not join its actual A/B producer')
    if image['profile'] in ('thermal-v3-reconnect-ufs-v1','thermal-v3-reconnect-ufs-drain-v1',gpt.PROFILE,*fs.PROFILES,*inspection_session.PROFILES):
        require(built['native_selection']['runtime_profile']['storage_profile']=='fyg8-stock-ufs-v1',
            'UFS image does not contain its selected initialization profile')
    if image['profile'] in ('thermal-v3-reconnect-ufs-drain-v1',gpt.PROFILE,*fs.PROFILES,*inspection_session.PROFILES):
        require(built['native_selection']['runtime_profile']['console_profile']=='settled-output-drain-v1',
            'native image does not contain its selected output drain correction')
    if image['profile']==gpt.PROFILE:
        runtime=built['native_selection']['runtime_profile']
        sealed=gpt.vectors(image['gpt']);shape=gpt.geometry(sealed,'proposed')
        variant='fyg8-native-android32-gpt-v1' if shape['userdata_sectors']==gpt.ANDROID32_USER \
            else 'fyg8-native-128g-gpt-v1'
        require(built['gpt']==image['gpt'] and runtime['gpt_profile']==variant
            and runtime['gpt_proposal_sha256']==image['gpt']['proposal']['sha256']
            and runtime['gpt_native_size_bytes']==shape['native_sectors']*512,
            'GPT image differs from its sealed producer')
    if image['profile'] in fs.PROFILES:
        binding=fs.image_binding(image)
        require(built['filesystem']==image['filesystem'] and
            built['native_selection']['runtime_profile']['filesystem_profile']==image['profile'],
            'filesystem artifact role differs from its producer')
        inventory=built['candidate']['a']['inventory']
        for member, receipt, mode in (('s22-fs',image['filesystem']['helper'],0o100500),
                ('s22-fs-mke2fs',binding['formatter'],0o100500),
                ('s22-fs-e2fsck',binding['checker'],0o100500),
                ('s22-fs-mke2fs.conf',binding['configuration'],0o100400)):
            require(all(inventory[member][k]==receipt[k] for k in ('size','sha256')) and
                inventory[member]['mode']==mode and inventory[member]['uid']==inventory[member]['gid']==0,
                'filesystem ramdisk payload does not join its fixed tool binding')
    if image['profile']==calibration.PROFILE:
        binding=calibration.image_binding(image)
        require(built['log_calibration']==binding and
            built['native_selection']['runtime_profile']['log_calibration_profile']==calibration.PROFILE and
            built['native_selection']['runtime_profile']['log_calibration_logger']==calibration.LOGGER,
            'calibration role differs from its A/B producer')
        inventory=built['candidate']['a']['inventory']
        for member,receipt,mode in (('s22-log-calibration',binding['helper'],0o100500),
                ('s22-log-module.ko',binding['module'],0o100400)):
            require(all(inventory[member][k]==receipt[k] for k in ('size','sha256')) and
                inventory[member]['mode']==mode and inventory[member]['uid']==inventory[member]['gid']==0 and
                inventory[member]['nlink']==1,'calibration ramdisk member differs')
        require(not any(name in inventory for name in ('s22-fs','s22-fs-mke2fs','s22-fs-e2fsck','rootfs.tar.xz',
            's22-root-inspect','s22-root-inspect.table','s22-userspace-probe','s22-staged-preflight','s22-prehandoff',
            's22-journal-recovery','s22-root-evidence','s22-switch-root','s22-switch-witness','s22-journal-replay','s22-debian-usb')),
            'calibration contains an unselected storage or Debian workload')
    if image['profile'] == preflight.PROFILE:
        binding=preflight.image_binding(image)
        require(built['preflight']==binding and
            built['native_selection']['runtime_profile']['preflight_profile']==preflight.PROFILE,
            'preflight role differs from its A/B producer')
        inventory=built['candidate']['a']['inventory']
        for name,row in binding['members'].items():
            require(all(inventory[name][k]==row['file'][k] for k in ('size','sha256')) and
                inventory[name]['mode']==0o100000|row['mode'] and
                inventory[name]['uid']==inventory[name]['gid']==0 and inventory[name]['nlink']==1,
                'preflight ramdisk member differs')
        require(not any(name in inventory for name in ('s22-fs','s22-fs-mke2fs','rootfs.tar.xz',
            's22-root-inspect','s22-userspace-probe','p404-lab-qualify')),
            'preflight image contains an unselected payload')
    if image['profile'] in (inspection.PROFILE,probe.PROFILE,staged.PROFILE,switch.PROFILE,handoff.PROFILE,journal.PROFILE,evidence.PROFILE):
        selected = next(item for item in (inspection,probe,staged,switch,handoff,journal,evidence) if item.PROFILE==image['profile'])
        binding = selected.image_binding(image)
        require(built['root_admission' if selected is handoff else 'root_inspection'] == binding and
            built['native_selection']['runtime_profile']['root_inspect_profile'] == inspection.PROFILE,
            'root inspector role differs from its A/B producer')
        if selected is probe:
            require(built['userspace_probe'] == image['userspace_probe'] and
                built['native_selection']['runtime_profile']['userspace_probe_profile'] == probe.PROFILE and
                built['native_selection']['runtime_profile']['userspace_probe'] == image['userspace_probe'],
                'userspace workload differs from its A/B producer')
        if selected is staged:
            require(built['staged_preflight']==image['staged_preflight'] and
                built['native_selection']['runtime_profile']['staged_preflight_profile']==staged.PROFILE and
                built['native_selection']['runtime_profile']['staged_preflight']==image['staged_preflight'],
                'staged preparation differs from its A/B producer')
        if selected is switch:
            require(built['switch_root']==image['switch_root'] and
                built['native_selection']['runtime_profile']['switch_root_profile']==switch.PROFILE,
                'fixed PID1 transition differs from its A/B producer')
        if selected is handoff:
            require(built['debian_handoff']==image['debian_handoff'] and
                built['native_selection']['runtime_profile']['debian_handoff_profile']==handoff.PROFILE,
                'Debian handoff differs from A/B producer')
        if selected is evidence:
            require(built['root_evidence']==image['root_evidence'] and
                built['native_selection']['runtime_profile']['root_evidence_profile']==evidence.PROFILE and
                built['native_selection']['runtime_profile']['root_evidence']==image['root_evidence'],
                'mountless evidence reader differs from its A/B producer')
        if selected is journal:
            require(built['journal_recovery']==image['journal_recovery'] and
                built['native_selection']['runtime_profile']['journal_recovery_profile']==journal.PROFILE and
                built['native_selection']['runtime_profile']['journal_recovery']==image['journal_recovery'],
                'journal recovery differs from its A/B producer')
        inventory = built['candidate']['a']['inventory']
        helper = 's22-root-evidence' if selected is evidence else 's22-journal-recovery' if selected is journal else 's22-switch-root' if selected in (switch,handoff) else 's22-staged-preflight' if selected is staged else 's22-userspace-probe' if selected is probe else 's22-root-inspect'
        members=[(helper,binding['helper'],0o100500),('s22-root-inspect.table',binding['table'],0o100400)]
        if selected is journal:members.extend((name,image['journal_recovery'][key],0o100500) for name,key in
            (('s22-fs-e2fsck','checker'),('s22-journal-replay','replayer')))
        if selected is staged:members.append(('s22-fs-e2fsck',image['staged_preflight']['checker'],0o100500))
        if selected in (switch,handoff):
            key='debian_handoff' if selected is handoff else 'switch_root'
            members.extend((member,image[key][label],0o100500) for member,label in (
                ('s22-switch-witness','witness'),('s22-switch-busybox','busybox'),('s22-fs-e2fsck','checker')))
        if selected is handoff:
            members.extend(('s22-debian-'+name,row,0o100400 if name in ('inittab','crontab') else 0o100500)
                for name,row in image['debian_handoff']['assets'].items())
        for member, receipt, mode in members:
            require(all(inventory[member][k] == receipt[k] for k in ('size', 'sha256')) and
                inventory[member]['mode'] == mode and inventory[member]['uid'] == inventory[member]['gid'] == 0,
                'inspection ramdisk payload differs')
        excluded={'s22-fs','s22-fs-mke2fs','rootfs.tar.xz','s22-root-inspect','s22-userspace-probe','s22-staged-preflight','s22-prehandoff','s22-journal-recovery','s22-root-evidence'}-{helper}
        if selected not in (staged,switch,handoff,journal):excluded.add('s22-fs-e2fsck')
        if selected not in (switch,handoff):excluded.update(('s22-switch-root','s22-switch-witness','s22-switch-busybox'))
        if selected is not handoff:excluded.add('s22-debian-usb')
        if selected is not journal:excluded.add('s22-journal-replay')
        require(not any(name in inventory for name in excluded),
            'inspector image contains an unselected filesystem payload')
    if artifact_bytes:
        with transport.pin_boot_only_ap(Path(image['ap']['path']),label='qualified native image',
                expected_size=image['ap']['size'],expected_sha256=image['ap']['sha256']) as ap:
            require(transport.boot_only_member_receipt(ap,label='native')==image['member'],'qualified native boot member differs')


class Adapter:
    def __init__(self, root, directory, *, experiment=None):
        self.root=Path(root).resolve(strict=True)
        self.directory=private_path(self.root,directory)
        self.host=None
        self.selected_experiment=experiment
        from s22plus_native_qualification_v1 import Qualification
        self.qualification=Qualification()

    def configuration(self, request):
        return read(verify(request['task']))

    def check(self, request, *, recovery=False):
        if request.get('operation') in ('mainline-ram','loader-android') or request.get('N',{}).get('profile') in ('mainline-ram-v1','loader-android-v1'):
            from s22plus_mainline_task_v1 import validate_operation
            return validate_operation(self,request,recovery=recovery)
        from s22plus_native_task_v3 import validate_task, validate_grant
        task=self.configuration(request)
        android_completed=self.android_transfer_completed(request)
        validate_task(self.root,task,live=True,recovery=recovery or android_completed,
            require_android=not android_completed,qualification=self.qualification)
        grant_path=verify(request['grant']); grant=read(grant_path)
        validate_grant(task,grant,grant_path)
        keys={'schema','operation','reentry','hud','grant','task','N','E','A',
            'admission','prior_terminal','usb_reconnect'}
        require(set(request) in (keys,keys|{'S'})
            and request['schema']==SCHEMA and request['task']==grant['task'],
            'operation uses a different task')
        require(request['operation'] in task['operations']
            and (not request['reentry'] or task['reentry']) and (not request['hud'] or task['hud']),
            'operation options exceed the original task')
        require(request['N']==task['N'] and request['A']==task['A'],
            'operation artifact selection differs from original task')
        start=task.get('bootstrap_start') if request['operation']=='bootstrap' else None
        if start is not None:
            require(request.get('S')==start['N'] and request['admission']==start['admission']
                and request['prior_terminal']==start['prior_terminal'],
                'bootstrap predecessor differs from the original task')
        else: require('S' not in request,'operation contains an unselected bootstrap predecessor')
        if request.get('operation') in inspection_session.OPERATIONS:
            require(request['admission'] is None and request['prior_terminal'] is None and
                not request['reentry'] and not request['hud'] and not request['usb_reconnect'],
                'root inspection cannot import admission or another native session')
        if request['operation'] in ('experiment','native-ext4'):
            if not recovery and not android_completed: image_valid(request['E'])
            require(request['E']['runtime_sources']==task['runtime_scope']
                and request['E']['run_id_hex']!=task['N']['run_id_hex']
                and request['E']['ap']['sha256']!=task['N']['ap']['sha256'],
                'selected E is outside the original reviewed runtime scope')
            if request['operation']=='native-ext4':
                require(request['E']==task['E'],'filesystem E selection is fixed by the task')
        else: require(request['E'] is None,'non-experiment operation contains an E')
        require(not request['usb_reconnect'] or request['reentry'] and request['operation']=='experiment',
            'USB reconnect is not a selected E reentry')

    def folder(self, name, *, create=False):
        path=self.directory/('io-'+name)
        if create: path.mkdir(mode=0o700)
        return path

    def native_host(self, request):
        if self.host is None:
            installation=read(verify(self.configuration(request)['host_installation']))
            # A new evidence directory is used for each process, including
            # original recovery. This cannot collide with retained raw names.
            folder=self.directory/('host-'+uuid.uuid4().hex)
            self.host=host_module.NativeHost(installation,folder)
        return self.host

    def prepare(self, operation, grant, *, reentry=False, hud=False):
        task=read(verify(grant['task']))
        if operation in ('mainline-ram','loader-android'):
            from s22plus_mainline_task_v1 import validate_task
            validate_task(self.root,task,live=True)
            require(task['operations']==[operation],'comparison operation/profile mismatch')
            require(not reentry and not hud,'mainline has no optional native observations')
            return dict(task=grant['task'],N=task['N'],E=None,A=task['A'],admission=None,
                        prior_terminal=None,usb_reconnect=False)
        require(operation in task['operations'],'operation is outside the task scope')
        require(not reentry or task['reentry'],'E reentry was not selected by the task')
        require(not hud or task['hud'],'optional HUD was not selected by the task')
        experiment=None
        if operation in ('experiment','native-ext4'):
            require(operation!='native-ext4' or self.selected_experiment is None,
                'filesystem task has no candidate override')
            experiment=read(verify(self.selected_experiment)) if self.selected_experiment else task['E']
            image_valid(experiment,artifact_bytes=True)
            require(experiment['runtime_sources']==task['runtime_scope']
                and experiment['run_id_hex']!=task['N']['run_id_hex']
                and experiment['ap']['sha256']!=task['N']['ap']['sha256'],
                'prepared E is outside the original runtime scope')
        prior=None; admission=None; start=task.get('bootstrap_start') if operation=='bootstrap' else None
        if start is not None:
            admission=start['admission']; prior=start['prior_terminal']
            self.admission(admission,start['N'],task); self.tail(prior,start['N'],task)
            require(not self.tail_claim_path(prior).exists(),'bootstrap predecessor tail was already attempted')
        elif operation not in ('bootstrap', *inspection_session.OPERATIONS):
            admission=task['admission']
            prior=task['prior_terminal']
            for path in sorted(Path(grant['directory']).glob('operation-*/terminal.json')):
                closed=read(path)
                require(closed['terminal_state']=='NATIVE_CLOSED_HEALTHY',
                    'task already returned to Android or requires recovery')
                prior=pin(path)
                candidate=path.parent/'admission.json'
                if candidate.exists(): admission=pin(candidate)
            require(prior is not None and admission is not None,'native origin has no V3 admission and closed tail')
            self.admission(admission,task['N'],task)
            self.tail(prior,task['N'],task)
            require(not self.tail_claim_path(prior).exists(),'prior native tail already has an authentication attempt')
        value=dict(task=grant['task'],N=task['N'],E=experiment,A=task['A'],
            admission=admission,prior_terminal=prior,usb_reconnect=bool(task['usb_reconnect'] and reentry))
        if start is not None:value['S']=start['N']
        return value

    def preflight(self, request, *, guard):
        if request.get('operation') in ('mainline-ram','loader-android'):
            from s22plus_mainline_task_v1 import preflight
            return preflight(self,request,guard)
        guard(); task=self.configuration(request)
        before_window_transfer(request['N'],read(verify(request['grant'])),clock())
        for image in (request['N'],request['E'],request.get('S')):
            if image is not None: image_valid(image,artifact_bytes=True)
        with self.original_android(request): pass
        for role in (('N',) if request['operation'] in ('bootstrap',*inspection_session.OPERATIONS) else ('E',) if request['operation'] in ('experiment','native-ext4') else ()):
            registry.preflight_candidate(self.root,image_identity(request[role],pin(self.directory/'operation.json')['sha256']))
        target.lane.revalidate_binding(task['lane'],source_topology=target.lane.SOURCE_TOPOLOGY)
        android_start=request['operation'] in ('bootstrap',*inspection_session.OPERATIONS) and request.get('S') is None
        origin=request.get('S',request['N'])
        self.native_host(request).holders(expected_run=None if android_start else origin['run_id_hex'])
        folder=self.folder('preflight',create=True)
        if android_start:
            self.android(request,folder,guard).health()
        else:
            self.admission(request['admission'],origin,task); self.tail(request['prior_terminal'],origin,task)
        if request['operation']=='gpt-reserve':
            from s22plus_native_gpt_session_v1 import preflight
            preflight(self,request)
        if request['operation']=='native-ext4':
            from s22plus_native_ext4_session_v1 import preflight
            preflight(self,request)
        publish(folder/'complete.json',dict(task=request['task'],host_configuration_verified=True,
            health=pin(folder/'health.json') if android_start else request['prior_terminal']))

    def android(self, request, folder, guard):
        task=self.configuration(request)
        return target.Android(task['adb'],task['target'],request['A'],folder,guard=guard)

    @contextmanager
    def original_android(self, request):
        artifact=request['A']
        with transport.pin_boot_only_ap(Path(artifact['ap']['path']),label='original Android A',
                expected_size=artifact['ap']['size'],expected_sha256=artifact['ap']['sha256'],
                require_deterministic_metadata=False) as ap:
            require(transport.boot_only_member_receipt(ap,label='Android',require_deterministic_metadata=False)==artifact['member'],
                'original Android member differs')
            yield ap

    def android_download(self, step, request, *, guard, before_dispatch):
        folder=self.folder(step.name,create=True)
        candidate_proof=candidate_deadline=None
        if request.get('operation')=='loader-android' and step.name=='loader-android-download':
            from s22plus_loader_android_access_v1 import before_return,window_for
            candidate_proof=before_return(self,request,folder,guard)
            candidate_deadline=window_for(self,request)['deadline_ns']
        before=deadline=None
        def intent_detail():
            nonlocal before, deadline
            # Session.intent calls this after authority/consumption checks, so
            # both generation and clock belong to the final dispatch boundary.
            before=target.usb_snapshot(target.lane.SOURCE_TOPOLOGY,folder)
            if candidate_proof is not None:
                from s22plus_loader_android_access_v1 import return_proof
                return_proof(self,request,candidate_proof,current_usb=before)
            deadline=clock()+30_000_000_000
            receipt=publish(folder/'departure-before.json',before)
            detail=dict(departure=receipt,departure_deadline_ns=deadline)
            if candidate_proof is not None:detail['candidate_proof']=candidate_proof
            return detail
        def dispatch():
            if request.get('operation') == 'mainline-ram' and step.name == 'android-download':
                from s22plus_mainline_profile_v1 import service_exchange, backup_image, m4_image
                if backup_image(request['N']) or m4_image(request['N']):
                    before_window_transfer(request['N'],read(verify(request['grant'])),clock())
                if service_exchange(request['N']) or backup_image(request['N']) or m4_image(request['N']):
                    from s22plus_mainline_m2_v1 import check_empty_download
                    check_empty_download(self.configuration(request)['odin'], folder)
            before_dispatch(intent_detail)
            require(deadline is not None and clock()<deadline,
                'USB departure deadline expired before Android command dispatch')
            require(candidate_deadline is None or clock()<candidate_deadline,
                'original loader window expired before Android command dispatch')
        result=self.android(request,folder,guard).download(before_dispatch=dispatch)
        result['departure']=target.wait_departure(before,folder,deadline_ns=deadline,guard=guard)
        publish(folder/'result.json',result)
        return dict(action='download',result=pin(folder/'result.json'))

    def android_reboot(self,step,request,*,guard,before_dispatch):
        require(request['operation']=='gpt-reserve' and step.name=='android-reboot',
            'ordinary Android reboot is not selected')
        self.validate_result(next(s for s in operation_steps(request) if s.name=='android-initial'),
            read(self.directory/'android-initial.json'),request)
        folder=self.folder(step.name,create=True)
        before=target.usb_snapshot(target.lane.SOURCE_TOPOLOGY,folder)
        publish(folder/'departure-before.json',before);deadline=None
        def dispatch():
            nonlocal deadline
            deadline=clock()+30_000_000_000
            before_dispatch(dict(departure=pin(folder/'departure-before.json'),departure_deadline_ns=deadline))
        capture=self.android(request,folder,guard).command(
            ['-s',self.configuration(request)['target']['serial'],'reboot'],'reboot',timeout=15,before_launch=dispatch)
        raw.require_success(capture)
        departure=target.wait_departure(before,folder,deadline_ns=deadline,guard=guard)
        publish(folder/'departure.json',departure)
        value=dict(action='reboot',capture=pin(capture.receipt_path),departure=pin(folder/'departure.json'),accepted=True)
        try:publish(folder/'result.json',value)
        except Exception as error:
            from s22plus_native_session_v3 import ResultPublicationError
            raise ResultPublicationError(step) from error
        return value

    def claim(self, step, request, binding):
        if step.role=='A': return
        image=request[step.role]; identity=image_identity(image,binding)
        if step.name in ('install-native-first','install-experiment'):
            claim=registry.claim(self.root,identity)
            publish(self.directory/('claim-'+step.role+'.json'),claim)
        elif step.name=='install-native-second':
            claim=read(self.directory/'claim-N.json')
            require(registry.active_claim(self.root,identity['candidate_key'])==claim['record'],
                'bootstrap second installation has no original native claim')
            self.validate_result(operation_steps(request)[3],read(self.directory/'native-first-2.json'),request)
        elif step.name=='restore-native':
            self.admission(request['admission'],image,self.configuration(request))
            selected=next(s for s in operation_steps(request) if s.name=='experiment-final')
            self.validate_result(selected,read(self.directory/(selected.name+'.json')),request)
        elif step.name=='recover-native' and request['operation']=='gpt-reserve':
            from s22plus_native_gpt_session_v1 import gpt_intended, intents
            require(gpt_intended(self) and not intents(self,'gpt-restore')
                and not any(row['action']=='transfer' and row['role']=='A' for row in intents(self)),
                'native GPT recovery is out of order or would overwrite an intended A')
            self.admission(request['admission'],image,self.configuration(request))
        else: require(False,'unselected native restoration')

    def transfer(self, step, request, *, guard, before_launch, recovery_window=None):
        base=self.folder(step.name); base.mkdir(mode=0o700,exist_ok=True)
        folder=base/('attempt-'+uuid.uuid4().hex); folder.mkdir(mode=0o700)
        started=clock(); phase=dict(name='preparation',started_ns=started)
        def mark(name):phase.update(name=name,started_ns=clock())
        try:
            return self._transfer(step,request,guard=guard,before_launch=before_launch,
                folder=folder,mark=mark,recovery_window=recovery_window)
        except Exception as error:
            # Persist private diagnostics before owner classification/cleanup.
            # No locals are captured, and a diagnostic failure never hides the
            # original transport error or permits another dispatch.
            try:
                failed=clock(); message=str(error); trace=''.join(traceback.format_exception(error,limit=24))
                error.transfer_failure=publish(folder/'failure.json',dict(
                    schema='s22plus-native-transfer-failure-v1',step=step.name,role=step.role,
                    stage=phase['name'],started_ns=started,stage_started_ns=phase['started_ns'],
                    failed_ns=failed,elapsed_ns=failed-started,stage_elapsed_ns=failed-phase['started_ns'],
                    error_type=type(error).__name__,message=message[:8192],message_truncated=len(message)>8192,
                    traceback=trace[:32768],traceback_truncated=len(trace)>32768,
                    source=TRANSFER_SOURCE,task=request.get('task')))
            except Exception as recording_error:
                error.add_note('Private transfer diagnostics failed: '+type(recording_error).__name__)
            raise

    def _transfer(self, step, request, *, guard, before_launch, folder, mark, recovery_window=None):
        if request.get('operation')!='mainline-ram' and request.get('operation') in inspection_session.OPERATIONS and step.role == 'A':
            inspection_session.android_basis(self, request)
        if request.get('operation')!='mainline-ram' and request['N'].get('profile') in fs.PROFILES and step.role=='A':
            from s22plus_native_ext4_session_v1 import android_basis as filesystem_android_basis
            filesystem_android_basis(self,request)
        if request.get('operation')=='gpt-reserve' and step.role=='A':
            from s22plus_native_gpt_session_v1 import android_basis
            android_basis(self,request)
        task=self.configuration(request); artifact=request[step.role]['ap']
        endpoints=folder/'endpoints'; endpoints.mkdir(mode=0o700)
        mark('initial-guard')
        guard()
        mark('arrival-binding')
        from s22plus_mainline_profile_v1 import wifi_ten
        normal_wifi=(step.name=='install-android' and request.get('operation')=='mainline-ram' and wifi_ten(request['N']))
        if recovery_window is not None:
            from s22plus_mainline_auto_recovery_v1 import deadline as recovery_deadline, admit_ticket
            require(step.name=='recover-android' and step.role=='A','automatic transfer scope differs')
            arrival_deadline=recovery_deadline(self,request,recovery_window)
        elif step.name in ('recover-android','recover-native'):
            arrival_deadline=clock()+90_000_000_000
        elif request['operation']=='loader-android':
            from s22plus_loader_android_session_v1 import arrival_deadline
            arrival_deadline=arrival_deadline(self,step,request)
        elif request['operation']=='mainline-ram':
            from s22plus_mainline_session_v1 import arrival_deadline
            arrival_deadline=arrival_deadline(self,step,request)
        elif request['operation']==calibration.OPERATION and step.name=='install-android':
            from s22plus_native_log_session_v1 import return_request
            ready=return_request(self,request)
            arrival_deadline=ready['deadline_ns']
        elif request['operation']==early.OPERATION and step.name=='install-android':
            from s22plus_debian_early_session_v1 import return_request
            ready=return_request(self,request)
            arrival_deadline=ready['deadline_ns']
        elif request['operation'] in (handoff.OPERATION,integrated.OPERATION,autoboot.OPERATION) and step.name=='install-android':
            from s22plus_debian_access_v1 import access_for
            from s22plus_debian_reboot_access_v1 import download_selected,return_request
            value=access_for(self,request).rederive_shutdown()
            ready=return_request(self,request) if download_selected(request) else read(self.directory/'debian-return-ready.json')
            require(ready['operation']==pin(self.directory/'operation.json') and
                read(verify(ready['shutdown']))==value and ready['deadline_ns']<=read(verify(request['grant']))['deadline_ns'] and
                0<ready['deadline_ns']-ready['requested_ns']<=600_000_000_000,
                'Download return lacks original bounded request')
            arrival_deadline=ready['deadline_ns']
        else:
            intents=[row for row in Journal(self.directory/'journal').rows() if row['event']=='effect-intent']
            require(intents and intents[-1]['data']['action'] in ('download','observe'),
                'normal transfer has no preceding Download intent')
            # Thirty seconds for departure and ninety for Download arrival,
            # both measured from the original mode-changing intent.
            detail=intents[-1]['data']['detail']
            if request.get('operation')==switch.OPERATION and intents[-1]['data']['step']==switch.SELECTION:
                detail=self.switch_return_intent(request)
            arrival_deadline=detail['departure_deadline_ns']+60_000_000_000
        require(clock()<arrival_deadline,'original Download arrival window expired')
        with transport.pin_regular_file(Path(task['odin']['path']),label='Odin enumeration',
                expected_size=task['odin']['size'],expected_sha256=task['odin']['sha256']) as odin, \
                self.original_android(request) as android, \
                transition.transaction_session(endpoints) as lease:
            def observer():
                transport.revalidate_pinned_path(odin)
                # Keep the primitive's default raw-first command producer.
                return transition.measured_usbfs_observer(endpoints)
            def guarded_observer():
                guard()
                return observer()
            mark('endpoint-arrival')
            found=transition.wait_for_single_live_endpoint(odin.path,endpoints,timeout_sec=(arrival_deadline-clock())/1e9,
                lease=lease,endpoint_observer_factory=guarded_observer,
                monotonic=lambda:clock()/1e9)
            require(found.ticket is not None and not found.timed_out,'exact Download arrival is unproved')
            ticket=found.ticket
            identity=target.download_identity(ticket.device)
            if recovery_window is not None:admit_ticket(self,request,recovery_window,ticket)
            def bind_normal_wifi_ticket():
                if normal_wifi:
                    from s22plus_mainline_auto_recovery_v1 import wifi_normal_deadline
                    require(wifi_normal_deadline(self,request,arrival_deadline,ticket=ticket)==arrival_deadline,
                            'normal Wi-Fi return changed before dispatch')
            bind_normal_wifi_ticket()
            def launch():
                mark('prelaunch-guard')
                guard()
                mark('prelaunch-binding')
                if step.role=='N':before_window_transfer(request['N'],read(verify(request['grant'])),clock())
                if request.get('operation')!='mainline-ram' and request.get('operation') in inspection_session.OPERATIONS and step.role == 'A':
                    inspection_session.android_basis(self, request)
                if request.get('operation')!='mainline-ram' and request['N'].get('profile') in fs.PROFILES and step.role=='A':filesystem_android_basis(self,request)
                if request.get('operation')=='gpt-reserve' and step.role=='A':android_basis(self,request)
                self.native_host(request).holders()
                target.lane.revalidate_binding(task['lane'],source_topology=target.lane.SOURCE_TOPOLOGY)
                mark('endpoint-revalidation')
                # The synchronous primitive constructs its observer twice.
                # Full guards bracket it; repeating H0 qualification inside
                # its unchanged 10-second endpoint window exhausts that window.
                checked=transition.revalidate_endpoint_ticket(odin.path,endpoints,ticket,
                    sequence=found.next_sequence,lease=lease,timeout_sec=10,
                    endpoint_observer_factory=observer,monotonic=lambda:clock()/1e9)
                require(target.download_identity(ticket.device)==identity,'Download target changed before launch')
                if recovery_window is not None:
                    require(recovery_deadline(self,request,recovery_window)==arrival_deadline,
                            'automatic recovery bound changed before dispatch')
                    admit_ticket(self,request,recovery_window,ticket)
                require(clock()<arrival_deadline,'original Download arrival window expired before dispatch')
                transport.revalidate_pinned_path(android)
                mark('intent-publication')
                detail=dict(step=step.name,role=step.role,ap=artifact,member=request[step.role]['member'],
                    ticket=asdict(ticket),target=identity,revalidation=checked,boottime_ns=clock(),
                    arrival_deadline_ns=arrival_deadline)
                # The automatic owner's A names its window; no other path does.
                if recovery_window is not None:detail['recovery_window']=recovery_window
                launch_receipt=publish(folder/'launch.json',detail)
                before_launch(dict(launch=launch_receipt))
                mark('dispatch-guard')
                guard()
                transport.revalidate_pinned_path(android)
                bind_normal_wifi_ticket()
                require(clock()<arrival_deadline,'original Download deadline expired during intent publication')
                if step.role=='N':before_window_transfer(request['N'],read(verify(request['grant'])),clock())
                mark('odin-dispatch')
            receipt,handle=transport.execute_odin_boot_only(odin.path,Path(artifact['path']),ticket.device,
                odin_size=task['odin']['size'],odin_sha256=task['odin']['sha256'],
                ap_size=artifact['size'],ap_sha256=artifact['sha256'],label=step.role,
                require_deterministic_metadata=step.role!='A',capture_dir=folder,capture_name='odin',
                stdout_name='stdout.bin',stderr_name='stderr.bin',before_launch=launch)
        mark('transport-result')
        target.transfer_completed(handle)
        publish(folder/'transport.json',receipt)
        return self.recover_transfer_result(step,request)

    def recover_transfer_result(self, step, request):
        intents=[row for row in Journal(self.directory/'journal').rows() if row['event']=='effect-intent'
            and row['data']['step']==step.name]
        require(len(intents)==1,'transfer has no original unique durable intent')
        path=verify(intents[0]['data']['detail']['launch']); folder=path.parent
        require(path.name=='launch.json' and folder.parent==self.folder(step.name)
            and folder.name.startswith('attempt-'),
            'transfer launch has no original unique durable intent')
        launch=read(path)
        require(launch['step']==step.name and launch['role']==step.role
            and launch['ap']==request[step.role]['ap'] and launch['member']==request[step.role]['member']
            and launch['boottime_ns']<launch['arrival_deadline_ns'],
            'retained transfer launch differs')
        handle=raw.load_handle(folder/'odin.capture.json'); target.transfer_completed(handle)
        return dict(action='transfer',role=step.role,launch=pin(folder/'launch.json'),raw=pin(handle.receipt_path),
            completed=True)

    def context(self, step, request):
        plan=operation_steps(request)
        recovery=False
        if request['operation']=='gpt-reserve' and step not in plan:
            from s22plus_native_gpt_session_v1 import plan_for_step
            plan=plan_for_step(self,step,request);recovery=True
        index=plan.index(step); prior=[]
        if request['prior_terminal'] is not None:
            prior.append(self.tail(request['prior_terminal'],request.get('S',request['N']),self.configuration(request)))
        if recovery:
            for previous_step in operation_steps(request):
                if previous_step.action=='observe' and (self.directory/(previous_step.name+'.json')).exists():
                    prior.append(self.recover_step_result(previous_step,request)['proof'])
        for previous_step in plan[:index]:
            if previous_step.action=='observe':
                prior.append(self.recover_step_result(previous_step,request)['proof'])
        first=index>0 and plan[index-1].action in ('transfer','physical')
        return dict(previous=None if first else prior[-1] if prior else None,first_boot=first,
            seen_nonces=[proof['nonce_sha256'] for proof in prior],
            seen_boots=[proof['kernel_boot_identity_sha256'] for proof in prior])

    def wait_native(self, image, request, guard):
        host=self.native_host(request)
        seconds=300 if image['profile']==preflight.PROFILE else 90
        deadline=clock()+seconds*1_000_000_000
        while clock()<deadline:
            guard(); endpoint=host_module.census.endpoint(host.config)
            if endpoint is not None:
                host.holders(expected_run=image['run_id_hex']); return
            time.sleep(.2)
        raise TimeoutError('selected native endpoint did not arrive')

    def early_observe(self,step,request,*,guard):
        require(request['operation']==early.OPERATION and step.name==early.SELECTION,'unselected early evidence')
        if request['N']['profile'] in early.WINDOW_PROFILES:
            from s22plus_debian_file_window_v1 import observe as file_window
            return file_window(self,request,guard=guard)
        from s22plus_debian_early_observation_v1 import observe
        self.wait_native(request['N'],request,guard)
        return observe(self.folder(step.name),request['N'],self.native_host(request),guard=guard,
            deadline_ns=read(verify(request['grant']))['deadline_ns'])

    def integrated_observe(self,step,request,*,guard,before_start):
        require(request['operation']==integrated.OPERATION and step.name==integrated.SELECTION,'unselected integrated start')
        from s22plus_debian_integrated_observation_v1 import observe
        self.wait_native(request['N'],request,guard)
        return observe(self.folder(step.name),request['N'],self.native_host(request),guard=guard,before_start=before_start,
            deadline_ns=read(verify(request['grant']))['deadline_ns'])

    def observe(self, step, request, *, guard, before_terminal, consume_observation=None,before_extra=None):
        from s22plus_native_gpt_session_v1 import profile_for
        from s22plus_native_ext4_session_v1 import profile_for as filesystem_profile
        image=request[step.role]; self.wait_native(image,request,guard)
        context=self.context(step,request)
        if step.name=='experiment-final' and request['usb_reconnect']:
            self.reconnect(request,guard)
        if step.name=='experiment-first' and request['usb_reconnect']:
            before=target.usb_snapshot(target.lane.CANDIDATE_TOPOLOGY,self.directory)
            publish(self.directory/'usb-reconnect-before.json',before)
        def begin_attempt():
            if consume_observation is not None: consume_observation()
            self.claim_tail(request)
        return native.observe(self.folder(step.name),image,self.native_host(request),ending=step.ending,
            hud=step.hud,guard=guard,before_terminal=before_terminal,
            before_auth=begin_attempt if step.name in ('native-start','native-storage','native-bootstrap-start','gpt-apply') else None,
            profile=step.name if request['operation'] in inspection_session.OPERATIONS and step.name in inspection_session.SELECTIONS
                else filesystem_profile(step,request) or profile_for(step,image),before_extra=before_extra,**context)

    def tail_claim_path(self, receipt):
        verify(receipt)
        return self.root/'workspace/private/runs/s22plus-native-session-v3/tail-claims'/(receipt['sha256']+'.json')

    def claim_tail(self, request):
        path=self.tail_claim_path(request['prior_terminal'])
        path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        value=dict(schema='s22plus-native-tail-attempt-v3',prior=request['prior_terminal'],
            operation=pin(self.directory/'operation.json'),boottime_ns=clock())
        if (self.root/registry.F1_OWNER).exists():
            registry.require_f1_owner(self.root,self.directory,value['operation']['sha256'])
        else:
            registry.begin_f1_owner(self.root,self.directory,value['operation']['sha256'])
        receipt=publish(path,value)
        publish(self.directory/'tail-attempt.json',receipt)

    def native_attempt_started(self, request):
        prior=request.get('prior_terminal')
        if prior is None: return False
        path=self.tail_claim_path(prior)
        if not path.exists(): return False
        value=read(path)
        return value.get('schema')=='s22plus-native-tail-attempt-v3' and value.get('prior')==prior \
            and value.get('operation')==pin(self.directory/'operation.json')

    def android_transfer_completed(self, request):
        journal=self.directory/'journal'
        if not journal.exists(): return False
        intents=[row for row in Journal(journal).rows() if row['event']=='effect-intent']
        if not intents:return False
        last=intents[-1]['data']
        if request.get('operation')=='gpt-reserve' and (last['step'],last['action'],last['role'])==('android-reboot','reboot','A'):
            matches=[i for i,row in enumerate(intents) if row['data']['role']=='A' and row['data']['action']=='transfer']
            if len(matches)!=1 or matches[0]+2!=len(intents):return False
            last=intents[matches[0]]['data']
        if last['role']!='A' or last['action']!='transfer':return False
        from s22plus_native_session_v3 import Step
        try:
            return self.recover_transfer_result(Step(last['step'],'transfer','A'),request)['completed'] is True
        except (OSError,ValueError,raw.RawCaptureError): return False

    def reconnect(self, request, guard):
        before=read(self.directory/'usb-reconnect-before.json')
        deadline=clock()+120_000_000_000
        publish(self.directory/'usb-reconnect-window.json',dict(before=pin(self.directory/'usb-reconnect-before.json'),
            opened_ns=clock(),deadline_ns=deadline))
        print('S22+ E health and DETACH are complete. Disconnect and reconnect only the bound S22+ USB cable now.',flush=True)
        departure=target.wait_departure(before,self.directory,deadline_ns=deadline,guard=guard)
        publish(self.directory/'usb-reconnect-departure.json',departure)
        host=self.native_host(request)
        while clock()<deadline:
            guard(); endpoint=host_module.census.endpoint(host.config)
            if endpoint is None: time.sleep(.1); continue
            host.holders(expected_run=request['E']['run_id_hex'])
            after=target.usb_snapshot(target.lane.CANDIDATE_TOPOLOGY,self.directory)
            require(clock()<deadline and after['identity']!=before['identity'],
                'USB reconnect did not prove a new generation within the original window')
            publish(self.directory/'usb-reconnect-after.json',after); return
        raise TimeoutError('selected USB reconnect did not complete')

    def android_health(self, step, request, *, guard):
        if request.get('operation')!='mainline-ram' and (request.get('operation') in ('gpt-reserve',*inspection_session.OPERATIONS) or request['N'].get('profile') in fs.PROFILES):
            from s22plus_native_gpt_android_v1 import observe
            return observe(self,step,request,guard=guard)
        # A later attended recovery may take a fresh D0 health attempt. Every
        # attempt retains its raw bytes, and no A transfer is repeated.
        base=self.folder(step.name)
        base.mkdir(mode=0o700,exist_ok=True)
        if (base/'result.json').exists() or any(base.glob('attempt-*/health.json')):
            return self.recover_step_result(step,request)
        folder=base/('attempt-'+uuid.uuid4().hex); folder.mkdir(mode=0o700)
        if request.get('operation')=='mainline-ram':
            task=self.configuration(request)
            client=target.MainlineReturnAndroid(task['adb'],task['target'],request['A'],folder,guard=guard)
        else:
            client=self.android(request,folder,guard)
        client.wait_ready(deadline_ns=clock()+180_000_000_000)
        client.health()
        value=dict(action='health',health=pin(folder/'health.json'))
        publish(base/'result.json',value)
        return value

    def recover_step_result(self, step, request):
        if step.action=='mainline-download':
            from s22plus_mainline_download_access_v1 import rederive,selected
            require(selected(request) and step.name=='mainline-evidence','unselected mainline Download result')
            return rederive(self,request)
        if step.action=='loader-android-evidence':
            require(request['operation']=='loader-android' and step.name=='loader-android-evidence',
                    'unselected loader Android result')
            from s22plus_loader_android_access_v1 import rederive
            return rederive(self,request)
        if step.action=='mainline-evidence':
            require(request['operation']=='mainline-ram' and step.name=='mainline-evidence','unselected mainline result')
            from s22plus_mainline_access_v1 import rederive
            return rederive(self,request)
        if step.action=='integrated-start':
            require(request['operation']==integrated.OPERATION and step.name==integrated.SELECTION,'unselected integrated result')
            from s22plus_debian_integrated_observation_v1 import rederive
            return rederive(self.folder(step.name),request['N'])
        if step.action=='early-evidence':
            require(request['operation']==early.OPERATION and step.name==early.SELECTION,'unselected early evidence result')
            if request['N']['profile'] in early.WINDOW_PROFILES:
                from s22plus_debian_file_window_v1 import rederive as file_window
                return file_window(self,request)
            from s22plus_debian_early_observation_v1 import rederive
            return rederive(self.folder(step.name),request['N'])
        if step.action in ('debian-health','debian-shutdown','debian-reboot'):
            require(request['operation'] in (handoff.OPERATION,integrated.OPERATION,autoboot.OPERATION),'unselected Debian access result')
            from s22plus_debian_access_v1 import access_for
            access=access_for(self,request,step.name)
            if step.action=='debian-reboot':
                from s22plus_debian_reboot_access_v1 import selected as reboot_selected
                require(reboot_selected(request),'unselected reboot recovery result')
                return access.rederive_control('reboot')
            return access.rederive_health() if step.action=='debian-health' else access.rederive_shutdown()
        if step.action=='transfer': return self.recover_transfer_result(step,request)
        if step.action=='physical':
            from s22plus_native_gpt_session_v1 import physical_result
            return physical_result(self,step,request)
        if step.action=='observe':
            from s22plus_native_gpt_session_v1 import profile_for
            from s22plus_native_ext4_session_v1 import profile_for as filesystem_profile
            value=native.rederive(self.folder(step.name),request[step.role],ending=step.ending,hud=step.hud,
                profile=step.name if request['operation'] in inspection_session.OPERATIONS and step.name in inspection_session.SELECTIONS
                    else filesystem_profile(step,request) or profile_for(step,request[step.role]),**self.context(step,request))
            if step.ending in ('download','handoff'): value['departure']=pin(self.folder(step.name)/'departure.json')
            return value
        if step.action=='health':
            if request.get('operation')!='mainline-ram' and (request.get('operation') in ('gpt-reserve',*inspection_session.OPERATIONS) or request['N'].get('profile') in fs.PROFILES):
                from s22plus_native_gpt_android_v1 import rederive
                return rederive(self,step,request)
            base=self.folder(step.name); path=base/'result.json'
            if path.exists(): return read(path)
            measured=list(base.glob('attempt-*/health.json'))
            require(len(measured)==1,'no unique completed Android health proof')
            return dict(action='health',health=pin(measured[0]))
        if step.action=='download': return dict(action='download',result=pin(self.folder(step.name)/'result.json'))
        if step.action=='reboot':
            folder=self.folder(step.name)
            value=dict(action='reboot',capture=pin(folder/'reboot.capture.json'),
                departure=pin(folder/'departure.json'),accepted=True)
            if (folder/'result.json').exists():require(read(folder/'result.json')==value,'Android reboot aggregate differs')
            return value
        require(False,'unknown retained step')

    def final_protocol_completed(self, step, request):
        folder=self.folder(step.name)
        if step.action=='health':
            if request.get('operation')!='mainline-ram' and (request.get('operation') in ('gpt-reserve',*inspection_session.OPERATIONS) or request['N'].get('profile') in fs.PROFILES):
                from s22plus_native_gpt_android_v1 import final_protocol_completed
                return final_protocol_completed(self,step,request)
            return (folder/'result.json').exists() or any(folder.glob('attempt-*/health.json'))
        path=folder/'session.capture.json'
        if not path.exists(): return False
        # This is only a negative guard against another A after completed
        # protocol. Missing close evidence cannot become a terminal verdict.
        try:
            handle=raw.load_handle(path)
            completed=handle.returncode==0 and not handle.timed_out and not handle.output_exceeded and handle.producer_error_type is None
            if completed and request['operation']=='bootstrap' and step.name=='native-second-2' and \
                    request['N'].get('profile')==fs.READER_PROFILE:
                # A complete negative fixed inspection is known failed admission,
                # distinct from missing/ambiguous final proof requiring H0 repair.
                value=self.recover_step_result(step,request)
                if value['proof']['filesystem']['status']=='NO_PROOF':return False
            return completed
        except (OSError,ValueError,raw.RawCaptureError): return True

    def validate_result(self, step, value, request):
        require(value==self.recover_step_result(step,request),'step result differs from original raw evidence')
        if request.get('operation')=='loader-android':
            from s22plus_loader_android_session_v1 import validate_result
            validate_result(self,step,value,request)
        if request.get('operation')=='mainline-ram':
            from s22plus_mainline_session_v1 import validate_result
            validate_result(self,step,value,request)
        if request.get('operation')!='mainline-ram' and request.get('operation') in inspection_session.OPERATIONS:
            inspection_session.validate_result(self, step, value, request)
        if step.action=='observe' and request[step.role].get('profile') in fs.PROFILES:
            from s22plus_native_ext4_session_v1 import validate_result
            validate_result(self,step,value,request)
        if step.name in ('native-start','native-storage','native-bootstrap-start','gpt-apply'):
            claim=read(self.tail_claim_path(request['prior_terminal']))
            require(claim['schema']=='s22plus-native-tail-attempt-v3'
                and claim['prior']==request['prior_terminal'] and claim['operation']==pin(self.directory/'operation.json'),
                'native-start proof has no unique original tail attempt')
        if request.get('operation')=='gpt-reserve' and step.name in gpt.SELECTIONS:
            from s22plus_native_gpt_session_v1 import validate_command_intent
            validate_command_intent(self,step,value,request)
        if step.action=='health':
            health=read(verify(value['health'])); task=self.configuration(request)
            require(target.health_projection(health['captures'],task['target'],request['A'])==health,
                'final Android health does not rederive')
            preflight=self.folder('preflight')/'health.json'
            if preflight.exists():
                require(health['boot_id_sha256']!=read(preflight)['boot_id_sha256'],
                    'final Android health reused the initial boot')
        if step.action=='download':
            result=read(verify(value['result']))
            raw.require_success(raw.load_handle(verify(result['capture'])))
            require(result['accepted'] is True,'Android Download request is unproved')
            departure=result['departure']
        elif step.action=='reboot':
            raw.require_success(raw.load_handle(verify(value['capture'])))
            require(value['accepted'] is True,'ordinary Android reboot request is unproved')
            departure=read(verify(value['departure']))
        elif step.action=='observe' and step.ending=='download': departure=read(verify(value['departure']))
        else: return
        require(departure['departed'] is True and departure['observed_ns']<departure['deadline_ns'],
            'timely measured departure is unproved')
        intents=[row for row in Journal(self.directory/'journal').rows() if row['event']=='effect-intent'
            and row['data']['step']==step.name]
        require(len(intents)==1,'departure has no unique original step intent')
        detail=intents[0]['data']['detail']
        if request.get('operation')==switch.OPERATION and step.name==switch.SELECTION:
            detail=self.switch_return_intent(request)
        require(detail['departure_deadline_ns']==departure['deadline_ns']
            and read(verify(detail['departure']))==departure['before'],
            'departure is not bound to the original transition intent')

    def switch_return_intent(self,request):
        require(request.get('operation')==switch.OPERATION,'unselected witness continuation')
        folder=self.folder(switch.SELECTION);detail=read(folder/'witness-return-intent.json')
        original=read(folder/'transition-intent.json')
        require(detail['transition']==pin(folder/'transition-intent.json') and
            detail['request']==dict(original,mode='switch-root-return',sequence=6),
            'witness return lacks its exact original compound intent')
        return detail

    def validate_sequence(self, selected, values, request):
        require(len(values)==len(selected),'native sequence incomplete')
        for step,value in zip(selected,values): self.validate_result(step,value,request)
        if request.get('operation')=='gpt-reserve' and selected[-1].role=='A':
            from s22plus_native_gpt_session_v1 import android_basis
            android_basis(self,request)
            if any(step.name=='android-reboot' for step in selected):
                from s22plus_native_gpt_android_v1 import reboot_persistence
                require(reboot_persistence(self,request,values[-1])['status']=='PASS_CHANGED_BOOT_GPT_CAPACITY_AND_ROOT',
                    'Android reboot persistence qualification is incomplete')
        if request['usb_reconnect'] and selected[-1].role=='N':
            window=read(self.directory/'usb-reconnect-window.json')
            departure=read(self.directory/'usb-reconnect-departure.json')
            before=read(verify(window['before'])); after=read(self.directory/'usb-reconnect-after.json')
            require(departure['before']==before and departure['departed'] is True
                and departure['deadline_ns']==window['deadline_ns']
                and window['opened_ns']<=departure['observed_ns']<after['boottime_ns']<window['deadline_ns']
                and before['identity']!=after['identity'],'physical USB reconnect proof differs')

    def terminal(self, selected, values, request, *, recovered):
        healthy_native=selected[-1].action=='observe' and selected[-1].role=='N'
        result=dict(terminal_state='NATIVE_CLOSED_HEALTHY' if healthy_native else 'ANDROID_CLOSED_HEALTHY',
            terminal_step=selected[-1].name,terminal_result=pin(self.directory/(selected[-1].name+'.json')),
            operation=request['operation'],operation_record=pin(self.directory/'operation.json'),
            native_admitted=request['operation']=='bootstrap' and not recovered,
            usb_reconnect_proved=bool(request['usb_reconnect'] and healthy_native),
            host_configuration='VERIFIED_INSTALLED_EXTERNAL_CONFIGURATION')
        if request['operation']=='storage-census':
            result['storage_census_status']=values[-1]['proof']['storage_census']['status'] if healthy_native else 'NOT_COMPLETED'
        if request.get('operation')=='mainline-ram':
            from s22plus_mainline_session_v1 import terminal
            result['mainline']=terminal(self,request,recovered=recovered)
            return result
        if request.get('operation')=='loader-android':
            from s22plus_loader_android_session_v1 import terminal
            result['loader_android']=terminal(self,request,recovered=recovered)
            return result
        if request['operation']=='native-ext4':
            from s22plus_native_ext4_session_v1 import terminal
            result['filesystem']=terminal(self,request,recovered=recovered)
            result['filesystem']['android_storage']=values[-1]['gpt_android']['storage']
        if request.get('operation') in inspection_session.OPERATIONS:
            key = inspection_session.selected(request['operation']).Profile.RESULT_KEY
            result[key] = inspection_session.terminal(self, request, recovered=recovered)
            result[key]['android_storage'] = values[-1]['gpt_android']['storage']
        if request['operation']=='gpt-reserve':
            from s22plus_native_gpt_session_v1 import android_basis
            from s22plus_native_gpt_android_v1 import reboot_persistence
            result['gpt']=android_basis(self,request)
            result['gpt']['android_reboot']=reboot_persistence(self,request,values[-1])
            result['gpt']['android_storage']=values[-1]['gpt_android']['storage']
            result['gpt']['status']=('RESERVED_ANDROID_REBOOT_VERIFIED'
                if result['gpt']['android_reboot']['status']=='PASS_CHANGED_BOOT_GPT_CAPACITY_AND_ROOT'
                else 'RESERVED_AND_ANDROID_INITIALIZED') if result['gpt']['layout']=='proposed' else 'ORIGINAL_GPT_ANDROID_RECOVERED'
        return result

    def tail(self, receipt, image, task):
        terminal=read(verify(receipt))
        require(terminal['schema']==SCHEMA and terminal['terminal_state']=='NATIVE_CLOSED_HEALTHY'
            and terminal['recovered'] is False and terminal['research_closed'] is True,'native tail is not healthy and closed')
        operation=read(verify(terminal['operation_record']))
        require(operation['N']==image,'closed tail belongs to a different N')
        original=self.configuration(operation)
        require(original['target']==task['target'] and original['A']==task['A'],
            'closed native tail belongs to a different physical target or Android A')
        other=Adapter(self.root,Path(terminal['operation_record']['path']).parent)
        selected=operation_steps(operation)[-1]
        result=read(verify(terminal['terminal_result']))
        require(terminal['terminal_step']==selected.name,'native terminal step differs')
        other.validate_result(selected,result,operation)
        return result['proof']

    def admission(self, receipt, image, task):
        admission=read(verify(receipt))
        require(admission['schema']=='s22plus-native-admission-v3' and admission['N']==image,
            'V3 admission image differs')
        terminal=read(verify(admission['terminal']))
        operation=read(verify(terminal['operation_record']))
        original=self.configuration(operation)
        require(original['target']==task['target'] and original['A']==task['A'],
            'native admission belongs to a different physical target or Android A')
        require(operation['operation']=='bootstrap' and terminal['native_admitted'] is True
            and terminal['recovered'] is False,'N was not admitted by a completed V3 bootstrap')
        other=Adapter(self.root,Path(terminal['operation_record']['path']).parent)
        from s22plus_native_session_v3 import Session
        session=Session(self.root,other.directory,other)
        session.completed(operation_steps(operation))
        claim=read(other.directory/'claim-N.json')
        identity=image_identity(image,pin(other.directory/'operation.json')['sha256'])
        require(registry.active_claim(self.root,identity['candidate_key'])==claim['record'],
            'N admission has no original global content claim')
        return admission

    def admit(self, request, terminal):
        value=dict(schema='s22plus-native-admission-v3',N=request['N'],terminal=terminal)
        path=self.directory/'admission.json'
        if path.exists(): require(read(path)==value,'existing native admission differs')
        else: publish(path,value)
