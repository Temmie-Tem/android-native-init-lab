"""Prepare a concrete finite task; only an actual returned grant opens it."""
import argparse
import ast
import functools
import os
from pathlib import Path
import re
import stat
import sys

# Retained image qualification uses the frozen ARM64 corpus's serial decoder.
# Ordinary V3 entry points do not inherit the build driver's module path.
_corpus_modules = str(Path(__file__).resolve().parents[2] / 'debian/s22plus_initramfs_h0')
if _corpus_modules not in sys.path:
    sys.path.append(_corpus_modules)

from s22plus_native_records_v3 import (SCHEMA, canonical, clock, digest, host_boot, pin,
    private_path, publish, read, read_bytes, require, verify)

POLICY='docs/operations/S22PLUS_NATIVE_SESSION_V3.md'
TARGET_CONTRACT='docs/operations/targets/S22PLUS_FYG8_TARGET_CONTRACT.md'
DETAILS='docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md'
CAPABILITY='workspace/public/src/device-action/bindings/s22plus_native_session_v3_review.json'
ROOT_INSPECT_CAPABILITY='workspace/public/src/device-action/bindings/s22plus_native_root_inspect_p406_review.json'
USERSPACE_PROBE_CAPABILITY='workspace/public/src/device-action/bindings/s22plus_native_userspace_probe_v1_review.json'
PREFLIGHT_CAPABILITY='workspace/public/src/device-action/bindings/s22plus_native_preflight_v1_review.json'
STAGED_PREFLIGHT_CAPABILITY='workspace/public/src/device-action/bindings/s22plus_native_staged_preflight_v1_review.json'
SWITCH_ROOT_CAPABILITY='workspace/public/src/device-action/bindings/s22plus_switch_root_v1_review.json'
DEBIAN_HANDOFF_CAPABILITY='workspace/public/src/device-action/bindings/s22plus_debian_handoff_p413_review.json'
ROOT_EVIDENCE_CAPABILITY='workspace/public/src/device-action/bindings/s22plus_native_root_evidence_p457_review.json'
JOURNAL_RECOVERY_CAPABILITY='workspace/public/src/device-action/bindings/s22plus_native_journal_recovery_p454_review.json'
DEBIAN_EARLY_CAPABILITY='workspace/public/src/device-action/bindings/s22plus_debian_early_v1_review.json'
DEBIAN_USB_CAPABILITY='workspace/public/src/device-action/bindings/s22plus_debian_usb_first_v1_review.json'
DEBIAN_FILE_CAPABILITY='workspace/public/src/device-action/bindings/s22plus_debian_file_pilot_v1_review.json'
DEBIAN_FAILURE_CAPABILITY='workspace/public/src/device-action/bindings/s22plus_debian_failure_observer_argv_v1_review.json'
DEBIAN_FILE_FIRST_CAPABILITY='workspace/public/src/device-action/bindings/s22plus_debian_file_first_v1_review.json'
DEBIAN_STAGE_CAPABILITY='workspace/public/src/device-action/bindings/s22plus_debian_stage_probe_v1_review.json'
DEBIAN_INTEGRATED_CAPABILITY='workspace/public/src/device-action/bindings/s22plus_debian_integrated_v1_review.json'
DEBIAN_AUTOBOOT_CAPABILITY='workspace/public/src/device-action/bindings/s22plus_debian_autoboot_p463_review.json'
LOG_CALIBRATION_CAPABILITY='workspace/public/src/device-action/bindings/s22plus_native_log_calibration_v1_review.json'
PROFILE='workspace/public/src/device-action/profiles/s22plus_fyg8.json'
SOURCE_ENTRY=('s22plus_native_task_v3','s22plus_native_adapter_v3','s22plus_native_session_v3',
    's22plus_native_host_install_v3','s22plus_debian_usb_retention_v1')
_verified={}


@functools.lru_cache(maxsize=4)
def source_paths(root):
    """Literal local Python imports; no historical live-owner closure."""
    root=Path(root); base=root/'workspace/public/src/scripts/revalidation'
    pending=list(SOURCE_ENTRY); paths=set()
    while pending:
        name=pending.pop(); path=base/(name+'.py')
        if not path.is_file() or path in paths: continue
        paths.add(path)
        for node in ast.walk(ast.parse(read_bytes(path))):
            if isinstance(node,ast.Import): pending.extend(alias.name.split('.')[0] for alias in node.names)
            elif isinstance(node,ast.ImportFrom) and node.module: pending.append(node.module.split('.')[0])
    forbidden={'device_action_f1_v2.py','device_action_f1_live_v2.py','s22plus_native_baseline_owner_v1.py'}
    require(not forbidden.intersection(path.name for path in paths),'legacy live owner is reachable from V3')
    paths.update(root/name for name in ('AGENTS.md',DETAILS,TARGET_CONTRACT,POLICY,PROFILE,
        'workspace/public/src/native-init/s22plus_autoboot_transition_stages_v1.def',
        'workspace/public/src/scripts/host_tools/s22plus_approved_terminal_v1.py',
        'workspace/public/src/scripts/host_tools/s22plus_approved_terminal_tasks_v1.py',
        'docs/operations/S22PLUS_ANDROID_STORAGE_CENSUS_V1.md',
        'docs/operations/S22PLUS_NATIVE_UFS_V1.md',
        'docs/operations/S22PLUS_NATIVE_GPT_RESERVATION_V1.md',
        'docs/operations/S22PLUS_NATIVE_EXT4_V1.md',
        'docs/operations/S22PLUS_NATIVE_ROOT_INSPECT_V1.md',
        'docs/operations/S22PLUS_NATIVE_USERSPACE_PROBE_V1.md',
        'docs/operations/S22PLUS_NATIVE_PREFLIGHT_V1.md',
        'docs/operations/S22PLUS_NATIVE_STAGED_PREFLIGHT_V1.md',
        'docs/operations/S22PLUS_SWITCH_ROOT_WITNESS_V1.md',
        'docs/operations/S22PLUS_DEBIAN_HANDOFF_V1.md',
        'docs/operations/S22PLUS_DEBIAN_HANDOFF_V2.md',
        'docs/operations/S22PLUS_DEBIAN_INTEGRATED_V1.md',
        'docs/operations/S22PLUS_DEBIAN_AUTOBOOT_V1.md',
        'docs/operations/S22PLUS_DEBIAN_REBOOT_V1.md',
        'docs/operations/S22PLUS_DEBIAN_CRON_V1.md',
        'docs/operations/S22PLUS_DEBIAN_CRON_CONFIG_V1.md',
        'docs/operations/S22PLUS_DEBIAN_DOWNLOAD_RETURN_V1.md',
        'docs/operations/S22PLUS_DEBIAN_PACKAGE_V1.md',
        'docs/operations/S22PLUS_DEBIAN_APT_V1.md',
        'workspace/public/src/scripts/revalidation/s22plus_debian_package_files_v1.json',
        'workspace/public/src/scripts/revalidation/s22plus_debian_apt_files_v1.json',
        'docs/operations/S22PLUS_NATIVE_JOURNAL_RECOVERY_V1.md',
        'docs/operations/S22PLUS_NATIVE_ROOT_EVIDENCE_V1.md',
        'docs/operations/S22PLUS_DEBIAN_EARLY_BOOT_V1.md',
        'docs/operations/S22PLUS_DEBIAN_USB_FIRST_V1.md',
        'docs/operations/S22PLUS_DEBIAN_FILE_PILOT_V1.md',
        'docs/operations/S22PLUS_DEBIAN_FILE_FIRST_V1.md',
        'docs/operations/S22PLUS_DEBIAN_STAGE_PROBE_V1.md',
        'docs/operations/S22PLUS_NATIVE_LOG_CALIBRATION_V1.md',
        'docs/operations/DEVICE_ACTION_RISK_TIERS.md','docs/operations/DEVICE_ACTION_PROCESS_V2.md',
        'workspace/public/src/scripts/analysis/s22plus_native_artifact_v3_h0.py',
        'workspace/public/src/scripts/analysis/s22plus_native_ufs_artifact_v1_h0.py',
        'workspace/public/src/scripts/analysis/s22plus_native_output_drain_artifact_v1_h0.py',
        'workspace/public/src/scripts/analysis/s22plus_native_gpt_artifact_v1_h0.py',
        'workspace/public/src/scripts/analysis/s22plus_native_ext4_artifact_v1_h0.py',
        'workspace/public/src/scripts/analysis/s22plus_native_root_inspect_artifact_v1_h0.py',
        'workspace/public/src/scripts/analysis/s22plus_native_userspace_probe_artifact_v1_h0.py',
        'workspace/public/src/scripts/analysis/s22plus_native_preflight_artifact_v1_h0.py',
        'workspace/public/src/scripts/analysis/s22plus_native_staged_preflight_artifact_v1_h0.py',
        'workspace/public/src/scripts/analysis/s22plus_switch_root_artifact_v1_h0.py',
        'workspace/public/src/scripts/analysis/s22plus_debian_handoff_artifact_v1_h0.py',
        'workspace/public/src/scripts/analysis/s22plus_native_journal_recovery_artifact_v1_h0.py',
        'workspace/public/src/scripts/analysis/s22plus_native_evidence_artifact_v1_h0.py',
        'workspace/public/src/scripts/analysis/s22plus_native_log_artifact_v1_h0.py',
        'workspace/public/src/scripts/revalidation/s22plus_native_root_inspect_prepare_v1.py',
        'workspace/public/src/scripts/revalidation/s22plus_native_baseline_v2_candidates.py'))
    return tuple(sorted(paths))


def execution_sources(root):
    return [pin(path) for path in source_paths(str(Path(root).resolve()))]


def unchanged(receipt, *, maximum=2*1024*1024):
    path=Path(receipt['path']); info=path.lstat()
    current=(info.st_dev,info.st_ino,info.st_mode,info.st_nlink,info.st_size,info.st_mtime_ns,info.st_ctime_ns)
    key=(str(path),receipt['sha256'],receipt['size'])
    if _verified.get(key)!=current:
        verify(receipt,maximum=maximum); _verified[key]=current


def capability(root, *, recovery=False, profile=None):
    if profile in ('mainline-ram-v1','loader-android-v1'):
        from s22plus_mainline_task_v1 import capability as mainline_capability,selected_profile
        return mainline_capability(root,recovery=recovery,selected=selected_profile({'profile':profile}))
    from s22plus_native_root_inspect_profile_v1 import PROFILE as root_inspect_profile
    from s22plus_native_userspace_probe_profile_v1 import PROFILE as userspace_probe_profile
    from s22plus_native_preflight_profile_v1 import PROFILE as preflight_profile
    from s22plus_native_staged_preflight_profile_v1 import PROFILE as staged_profile
    from s22plus_switch_root_profile_v1 import PROFILE as switch_profile
    from s22plus_debian_integrated_profile_v1 import PROFILE as integrated_profile
    from s22plus_debian_autoboot_profile_v1 import PROFILE as autoboot_profile
    from s22plus_debian_handoff_profile_v1 import PROFILE as handoff_profile
    from s22plus_native_journal_recovery_profile_v1 import PROFILE as journal_profile
    from s22plus_native_evidence_profile_v1 import PROFILE as evidence_profile
    from s22plus_native_log_profile_v1 import PROFILE as log_profile
    from s22plus_debian_early_profile_v1 import PROFILE as early_profile, USB_PROFILE as usb_profile, FILE_PROFILE as file_profile, FILE_FIRST_PROFILE as file_first_profile, FAILURE_PROFILE as failure_profile, STAGE_PROFILE as stage_profile
    review_path={autoboot_profile:DEBIAN_AUTOBOOT_CAPABILITY,integrated_profile:DEBIAN_INTEGRATED_CAPABILITY,log_profile:LOG_CALIBRATION_CAPABILITY,root_inspect_profile:ROOT_INSPECT_CAPABILITY,userspace_probe_profile:USERSPACE_PROBE_CAPABILITY,
        preflight_profile:PREFLIGHT_CAPABILITY,staged_profile:STAGED_PREFLIGHT_CAPABILITY,
        switch_profile:SWITCH_ROOT_CAPABILITY,handoff_profile:DEBIAN_HANDOFF_CAPABILITY,
        journal_profile:JOURNAL_RECOVERY_CAPABILITY,evidence_profile:ROOT_EVIDENCE_CAPABILITY,early_profile:DEBIAN_EARLY_CAPABILITY,usb_profile:DEBIAN_USB_CAPABILITY,file_profile:DEBIAN_FILE_CAPABILITY,stage_profile:DEBIAN_STAGE_CAPABILITY}
    review_path[file_first_profile]=DEBIAN_FILE_FIRST_CAPABILITY
    review_path[failure_profile]=DEBIAN_FAILURE_CAPABILITY
    path=Path(root)/review_path.get(profile,CAPABILITY); result=read(path)
    require(set(result)=={'schema','verdict','scope','sources','runtime_sources','reviewer','findings'}
        and result['schema']=='s22plus-native-session-v3-review' and result['verdict']=='PASS_GO'
        and result['scope']=='V3_REACHABLE_CAPABILITY' and result['findings']==[],
        'independent V3 capability review is absent or not PASS_GO')
    require([row['path'] for row in result['sources']]==[str(path) for path in source_paths(str(Path(root).resolve()))],
        'reviewed V3 source closure differs')
    for receipt in result['sources']: unchanged(receipt)
    require(type(result['runtime_sources']) is dict and result['runtime_sources'],
        'review has no approved native source closure')
    for name,identity in result['runtime_sources'].items():
        require(not Path(name).is_absolute() and '..' not in Path(name).parts,'native source path differs')
        if not recovery: unchanged(dict(path=str(Path(root)/name),**identity))
    return pin(path)


def android_artifact(root):
    import s22plus_boot_only_f1_transport as transport
    profile=read(Path(root)/PROFILE); ap=dict(profile['rollback']['ap'])
    ap['path']=str(Path(root)/ap['path'])
    with transport.pin_boot_only_ap(Path(ap['path']),label='original Android A',
            expected_size=ap['size'],expected_sha256=ap['sha256'],require_deterministic_metadata=False) as bound:
        member=transport.boot_only_member_receipt(bound,label='original Android A',require_deterministic_metadata=False)
    return dict(ap=ap,member=member,partition_sha256=dict(boot=profile['start_health']['boot_sha256'],
        **profile['start_health']['supporting_partition_sha256']))


def validate_task(root, task, *, live=False, recovery=False, require_android=True, qualification=None):
    if task.get('N',{}).get('profile') in ('mainline-ram-v1','loader-android-v1') or any(
            op in task.get('operations',[]) for op in ('mainline-ram','loader-android')):
        from s22plus_mainline_task_v1 import validate_task as mainline_task
        return mainline_task(root,task,live=live,recovery=recovery,require_android=require_android)
    from s22plus_native_adapter_v3 import image_valid
    import s22plus_native_target_io_v3 as target
    keys={'schema','target','lane','N','E','A','adb','odin','host_installation','review','recovery_evidence',
        'operations','seconds','operation_budget','recovery_mode','reentry','hud','usb_reconnect',
        'admission','prior_terminal','runtime_scope'}
    require(set(task) in (keys,keys|{'bootstrap_start'},keys|{'debian_access'})
        and task['schema']=='s22plus-native-task-v3','native task schema differs')
    require(type(task['seconds']) is int and 60<=task['seconds']<=7200
        and type(task['operation_budget']) is int and 1<=task['operation_budget']<=3,
        'native task exceeds finite scope')
    require(type(task['operations']) is list and task['operations']
        and len(task['operations'])==len(set(task['operations']))
        and set(task['operations'])<={'bootstrap','experiment','android-exit','storage-census','gpt-reserve','native-ext4','root-inspect','userspace-probe','preflight','staged-preflight','switch-root','debian-handoff','journal-recovery','root-evidence','debian-early','log-calibrate','debian-integrated','debian-autoboot'}
        and task['recovery_mode'] in ('attended','deferred'),'native task operations or recovery differ')
    require(all(type(task[key]) is bool for key in ('reentry','hud','usb_reconnect'))
        and (not task['usb_reconnect'] or task['reentry'] and task['recovery_mode']=='attended'),
        'physical reconnect requires a selected attended E reentry')
    if task['N']['profile']=='thermal-v3-reconnect-ufs-drain-gpt-v1' or 'gpt-reserve' in task['operations']:
        require(task['N']['profile']=='thermal-v3-reconnect-ufs-drain-gpt-v1'
            and set(task['operations'])<={'bootstrap','gpt-reserve'} and task['recovery_mode']=='attended'
            and task['operation_budget']<=2
            and not any(task[key] for key in ('reentry','hud','usb_reconnect')),
            'GPT reservation requires its exact attended task scope')
    from s22plus_native_ext4_profile_v1 import PROFILES as filesystem_profiles
    from s22plus_native_root_inspect_profile_v1 import PROFILE as root_inspect_profile
    from s22plus_native_userspace_probe_profile_v1 import PROFILE as userspace_probe_profile
    from s22plus_native_preflight_profile_v1 import PROFILE as preflight_profile
    from s22plus_native_staged_preflight_profile_v1 import PROFILE as staged_profile
    from s22plus_switch_root_profile_v1 import PROFILE as switch_profile
    from s22plus_debian_integrated_profile_v1 import PROFILE as integrated_profile
    from s22plus_debian_autoboot_profile_v1 import PROFILE as autoboot_profile
    from s22plus_debian_handoff_profile_v1 import PROFILE as handoff_profile
    from s22plus_native_journal_recovery_profile_v1 import PROFILE as journal_profile
    from s22plus_native_evidence_profile_v1 import PROFILE as evidence_profile
    from s22plus_native_log_profile_v1 import PROFILE as log_profile
    from s22plus_debian_early_profile_v1 import PROFILE as early_profile, USB_PROFILE as usb_profile, FILE_PROFILE as file_profile, FILE_FIRST_PROFILE as file_first_profile, FAILURE_PROFILE as failure_profile, STAGE_PROFILE as stage_profile
    require(('debian_access' in task)==(task['N']['profile'] in (handoff_profile,integrated_profile,autoboot_profile)),'unselected Debian access inputs')
    if task['N']['profile'] in (root_inspect_profile,userspace_probe_profile,preflight_profile,staged_profile,switch_profile,handoff_profile,journal_profile,evidence_profile,early_profile,usb_profile,file_profile,file_first_profile,failure_profile,stage_profile,log_profile,integrated_profile,autoboot_profile) or set(task['operations']) & {'root-inspect','userspace-probe','preflight','staged-preflight','switch-root','debian-handoff','journal-recovery','root-evidence','debian-early','log-calibrate','debian-integrated','debian-autoboot'}:
        from s22plus_native_root_inspect_session_v1 import validate_task as root_inspect_task
        root_inspect_task(task, recovery=recovery, qualification=qualification)
    if task['N']['profile'] in filesystem_profiles or 'native-ext4' in task['operations']:
        from s22plus_native_ext4_session_v1 import validate_task as filesystem_task
        filesystem_task(task)
    require(task['target']['topology']==target.lane.SOURCE_TOPOLOGY
        and set(task['target'])=={'serial','topology'}
        and re.fullmatch('[A-Za-z0-9._:-]{1,128}',task['target']['serial']),
        'task target identity differs')
    target.lane.validate_binding(task['lane'],source_topology=target.lane.SOURCE_TOPOLOGY)
    require(task['review']==capability(root,recovery=recovery,profile=task['N']['profile']),'task capability review changed')
    # The protected-root task consumer already runs this exact autoboot
    # qualification. Other profiles retain their additional adapter checks.
    if not recovery and task['N']['profile']!=autoboot_profile: image_valid(task['N'])
    require(task['runtime_scope']==task['N']['runtime_sources']==read(verify(task['review']))['runtime_sources'],
        'native runtime scope is not the independently reviewed source closure')
    start=task.get('bootstrap_start')
    if start is not None:
        require(set(start)=={'N','admission','prior_terminal'} and 'bootstrap' in task['operations']
            and task['admission'] is None and task['prior_terminal'] is None,
            'bootstrap start must be a separate admitted predecessor')
        if not recovery: image_valid(start['N'])
        require(start['N']['run_id_hex']!=task['N']['run_id_hex']
            and start['N']['ap']['sha256']!=task['N']['ap']['sha256']
            and all(task['runtime_scope'].get(name)==identity
                for name,identity in start['N']['runtime_sources'].items()),
            'bootstrap predecessor is not an unchanged ancestor of the reviewed native scope')
    if set(task['operations']) & {'experiment','native-ext4'}:
        if not recovery: image_valid(task['E'])
        require(task['E']['runtime_sources']==task['runtime_scope'] and task['E']['ap']!=task['N']['ap']
            and task['E']['run_id_hex']!=task['N']['run_id_hex'],'E is not a distinct qualified in-scope image')
    else: require(task['E'] is None,'task contains an unselected E')
    profile=read(Path(root)/PROFILE)
    require(task['odin']==profile['transport']['odin'] and task['A']['ap']==dict(profile['rollback']['ap'],
        path=str(Path(root)/profile['rollback']['ap']['path']))
        and task['A']['partition_sha256']==dict(boot=profile['start_health']['boot_sha256'],
            **profile['start_health']['supporting_partition_sha256']),'task original Android or Odin identity differs')
    # Every guard checks the original A path. Its successful hash remains
    # reusable only while the exact filesystem identity is unchanged.
    if require_android: unchanged(task['A']['ap'],maximum=128*1024*1024)
    installation=read(verify(task['host_installation']))
    require(installation['uid']==os.getuid() and installation['topology']==target.lane.CANDIDATE_TOPOLOGY.removeprefix('usb:'),
        'host native port or invoking account differs')
    if require_android: validate_recovery(task['recovery_evidence'],task['target'],task['A'])
    if live:
        details=read_bytes(Path(root)/DETAILS)
        agents=read_bytes(Path(root)/'AGENTS.md')
        require(digest(details).encode() in agents,'common contract detail pin differs')
        require(b'S22PLUS_NATIVE_SESSION_V3.md' in details
            and b'S22PLUS_NATIVE_SESSION_V3.md' in read_bytes(Path(root)/TARGET_CONTRACT)
            and b'Status: **REVIEW_GATED_CAPABILITY**' in read_bytes(Path(root)/POLICY),
            'V3 is not common-incorporated and adopted by the exact target')
        if task['N']['profile']==log_profile:
            require(b'S22PLUS_NATIVE_LOG_CALIBRATION_V1.md' in details and
                b'S22PLUS_NATIVE_LOG_CALIBRATION_V1.md' in read_bytes(Path(root)/TARGET_CONTRACT) and
                b'Status: **REVIEW_GATED_CAPABILITY**' in read_bytes(Path(root)/
                    'docs/operations/S22PLUS_NATIVE_LOG_CALIBRATION_V1.md'),
                'native log calibration lacks common/target adoption')
        if task['N']['profile']==stage_profile:
            from s22plus_debian_stage_profile_v1 import validate_adoption
            validate_adoption(root,details)
        if task['N']['profile']==file_profile:
            from s22plus_debian_file_profile_v1 import validate_adoption
            validate_adoption(root,details)
        if task['N']['profile']==failure_profile:
            from s22plus_debian_failure_profile_v1 import validate_adoption
            validate_adoption(root,details)
        if task['N']['profile']==file_first_profile:
            from s22plus_debian_file_first_profile_v1 import validate_adoption
            validate_adoption(root,details)
        if task['N']['profile']==early_profile:
            require(b'S22PLUS_DEBIAN_EARLY_BOOT_V1.md' in details and
                b'S22PLUS_DEBIAN_EARLY_BOOT_V1.md' in read_bytes(Path(root)/TARGET_CONTRACT) and
                b'Status: **REVIEW_GATED_CAPABILITY**' in read_bytes(Path(root)/
                    'docs/operations/S22PLUS_DEBIAN_EARLY_BOOT_V1.md'),'early Debian profile lacks common/target adoption')
        if task['N']['profile']=='thermal-v3-reconnect-ufs-drain-gpt-v1':
            require(b'S22PLUS_NATIVE_GPT_RESERVATION_V1.md' in details
                and b'S22PLUS_NATIVE_GPT_RESERVATION_V1.md' in read_bytes(Path(root)/TARGET_CONTRACT)
                and b'Status: **REVIEW_GATED_CAPABILITY**' in read_bytes(Path(root)/
                    'docs/operations/S22PLUS_NATIVE_GPT_RESERVATION_V1.md'),
                'GPT profile/exception is not common-incorporated and adopted by the exact target')
        if task['N']['profile'] in filesystem_profiles:
            require(b'S22PLUS_NATIVE_EXT4_V1.md' in details and
                b'S22PLUS_NATIVE_EXT4_V1.md' in read_bytes(Path(root)/TARGET_CONTRACT) and
                b'Status: **REVIEW_GATED_CAPABILITY**' in read_bytes(Path(root)/'docs/operations/S22PLUS_NATIVE_EXT4_V1.md'),
                'native filesystem exception is not common-incorporated and adopted by the exact target')
        if task['N']['profile']==root_inspect_profile:
            require(b'S22PLUS_NATIVE_ROOT_INSPECT_V1.md' in details and
                b'S22PLUS_NATIVE_ROOT_INSPECT_V1.md' in read_bytes(Path(root)/TARGET_CONTRACT) and
                b'Status: **REVIEW_GATED_CAPABILITY**' in read_bytes(Path(root)/'docs/operations/S22PLUS_NATIVE_ROOT_INSPECT_V1.md'),
                'native root inspection is not common-incorporated and adopted by the exact target')
        if task['N']['profile']==userspace_probe_profile:
            require(b'S22PLUS_NATIVE_USERSPACE_PROBE_V1.md' in details and
                b'S22PLUS_NATIVE_USERSPACE_PROBE_V1.md' in read_bytes(Path(root)/TARGET_CONTRACT) and
                b'Status: **REVIEW_GATED_CAPABILITY**' in read_bytes(Path(root)/'docs/operations/S22PLUS_NATIVE_USERSPACE_PROBE_V1.md'),
                'native userspace probe is not common-incorporated and adopted by the exact target')
        if task['N']['profile']==preflight_profile:
            require(b'S22PLUS_NATIVE_PREFLIGHT_V1.md' in details and
                b'S22PLUS_NATIVE_PREFLIGHT_V1.md' in read_bytes(Path(root)/TARGET_CONTRACT) and
                b'Status: **REVIEW_GATED_CAPABILITY**' in read_bytes(Path(root)/'docs/operations/S22PLUS_NATIVE_PREFLIGHT_V1.md'),
                'native preflight is not common-incorporated and adopted by the exact target')
        if task['N']['profile']==staged_profile:
            require(b'S22PLUS_NATIVE_STAGED_PREFLIGHT_V1.md' in details and
                b'S22PLUS_NATIVE_STAGED_PREFLIGHT_V1.md' in read_bytes(Path(root)/TARGET_CONTRACT) and
                b'Status: **REVIEW_GATED_CAPABILITY**' in read_bytes(Path(root)/'docs/operations/S22PLUS_NATIVE_STAGED_PREFLIGHT_V1.md'),
                'staged preparation is not common-incorporated and adopted by the exact target')
        if task['N']['profile']==switch_profile:
            require(b'S22PLUS_SWITCH_ROOT_WITNESS_V1.md' in details and
                b'S22PLUS_SWITCH_ROOT_WITNESS_V1.md' in read_bytes(Path(root)/TARGET_CONTRACT) and
                b'Status: **REVIEW_GATED_CAPABILITY**' in read_bytes(Path(root)/'docs/operations/S22PLUS_SWITCH_ROOT_WITNESS_V1.md'),
                'readonly PID1 transition is not common-incorporated and adopted by the exact target')
        if task['N']['profile']==evidence_profile:
            require(b'S22PLUS_NATIVE_ROOT_EVIDENCE_V1.md' in details and
                b'S22PLUS_NATIVE_ROOT_EVIDENCE_V1.md' in read_bytes(Path(root)/TARGET_CONTRACT) and
                b'Status: **REVIEW_GATED_CAPABILITY**' in read_bytes(Path(root)/'docs/operations/S22PLUS_NATIVE_ROOT_EVIDENCE_V1.md'),
                'root evidence is not common-incorporated and adopted by the exact target')
        if task['N']['profile']==journal_profile:
            require(b'S22PLUS_NATIVE_JOURNAL_RECOVERY_V1.md' in details and
                b'S22PLUS_NATIVE_JOURNAL_RECOVERY_V1.md' in read_bytes(Path(root)/TARGET_CONTRACT) and
                b'Status: **REVIEW_GATED_CAPABILITY**' in read_bytes(Path(root)/'docs/operations/S22PLUS_NATIVE_JOURNAL_RECOVERY_V1.md'),
                'journal recovery is not common-incorporated and adopted by the exact target')
        if task['N']['profile']==autoboot_profile:
            require(b'S22PLUS_DEBIAN_AUTOBOOT_V1.md' in details and
                b'S22PLUS_DEBIAN_AUTOBOOT_V1.md' in read_bytes(Path(root)/TARGET_CONTRACT) and
                b'Status: **REVIEW_GATED_CAPABILITY**' in read_bytes(Path(root)/'docs/operations/S22PLUS_DEBIAN_AUTOBOOT_V1.md'),
                'automatic Debian is not common-incorporated and adopted by the exact target')
            if task['N']['namespace'] in ('p458','p459','p460','p461','p462','p463'):
                from s22plus_debian_reboot_v1 import POLICY as reboot_policy
                name=Path(reboot_policy).name.encode()
                require(name in details and name in read_bytes(Path(root)/TARGET_CONTRACT) and
                    b'Status: **REVIEW_GATED_CAPABILITY**' in read_bytes(Path(root)/reboot_policy),
                    'two-boot Debian specialization is not common-incorporated and adopted')
            if task['N']['namespace'] in ('p459','p460','p461','p462','p463'):
                from s22plus_debian_cron_v1 import POLICY as cron_policy
                name=Path(cron_policy).name.encode()
                require(name in details and name in read_bytes(Path(root)/TARGET_CONTRACT) and
                    b'Status: **REVIEW_GATED_CAPABILITY**' in read_bytes(Path(root)/cron_policy),
                    'cron workload specialization is not common-incorporated and adopted')
            if task['N']['namespace'] in ('p460','p461','p462','p463'):
                from s22plus_debian_cron_config_v1 import POLICY as config_policy
                name=Path(config_policy).name.encode()
                require(name in details and name in read_bytes(Path(root)/TARGET_CONTRACT) and
                    b'Status: **REVIEW_GATED_CAPABILITY**' in read_bytes(Path(root)/config_policy),
                    'persistent cron configuration is not common-incorporated and adopted')
            if task['N']['namespace'] in ('p461','p462','p463'):
                from s22plus_debian_download_v1 import POLICY as download_policy
                name=Path(download_policy).name.encode()
                require(name in details and name in read_bytes(Path(root)/TARGET_CONTRACT) and
                    b'Status: **REVIEW_GATED_CAPABILITY**' in read_bytes(Path(root)/download_policy),
                    'Download return is not common-incorporated and adopted')
            if task['N']['namespace']=='p462':
                from s22plus_debian_package_v1 import POLICY as package_policy
                name=Path(package_policy).name.encode()
                require(name in details and name in read_bytes(Path(root)/TARGET_CONTRACT) and
                    b'Status: **REVIEW_GATED_CAPABILITY**' in read_bytes(Path(root)/package_policy),
                    'offline package is not common-incorporated and adopted')
            if task['N']['namespace']=='p463':
                from s22plus_debian_apt_v1 import POLICY as apt_policy
                name=Path(apt_policy).name.encode()
                require(name in details and name in read_bytes(Path(root)/TARGET_CONTRACT) and
                    b'Status: **REVIEW_GATED_CAPABILITY**' in read_bytes(Path(root)/apt_policy),
                    'USB HTTPS APT is not common-incorporated and adopted')
        if task['N']['profile']==integrated_profile:
            require(b'S22PLUS_DEBIAN_INTEGRATED_V1.md' in details and
                b'S22PLUS_DEBIAN_INTEGRATED_V1.md' in read_bytes(Path(root)/TARGET_CONTRACT) and
                b'Status: **REVIEW_GATED_CAPABILITY**' in read_bytes(Path(root)/'docs/operations/S22PLUS_DEBIAN_INTEGRATED_V1.md'),
                'integrated Debian is not common-incorporated and adopted by the exact target')
        if task['N']['profile']==handoff_profile:
            require(b'S22PLUS_DEBIAN_HANDOFF_V2.md' in details and
                b'S22PLUS_DEBIAN_HANDOFF_V2.md' in read_bytes(Path(root)/TARGET_CONTRACT) and
                b'Status: **REVIEW_GATED_CAPABILITY**' in read_bytes(Path(root)/'docs/operations/S22PLUS_DEBIAN_HANDOFF_V2.md'),
                'Debian handoff is not common-incorporated and adopted by the exact target')
    return task


def validate_recovery(receipt, binding, android):
    import device_action_raw_capture_v1 as raw
    import s22plus_native_target_io_v3 as target
    evidence=read(verify(receipt))
    require(set(evidence)=={'schema','target','A','transfer','health','source_terminal','source_health',
        'source_transfer','exporter'} and evidence['schema']=='s22plus-native-recovery-evidence-v3'
        and evidence['target']==binding and evidence['A']==android and evidence['transfer']['ap']==android['ap'],
        'demonstrated recovery belongs to a different physical target or Android A')
    for key in ('source_terminal','source_health','source_transfer','exporter'): verify(evidence[key])
    require(evidence['exporter']['path']==str(Path(__file__).resolve().parents[1]/'analysis/s22plus_native_artifact_v3_h0.py'),
        'recovery evidence exporter differs')
    target.transfer_completed(raw.load_handle(verify(evidence['transfer']['raw'])))
    require(target.health_projection(evidence['health']['captures'],binding,android)==evidence['health'],
        'demonstrated recovery has no exact raw Android health')
    return evidence


def prepare_task(root, output, *, native, experiment, target, installation, recovery_evidence,
                 seconds=3600, operation_budget=3, recovery_mode='attended', reentry=True,
                 hud=False, usb_reconnect=True, admission=None, prior_terminal=None,
                 storage_census=False, android_exit=True, bootstrap_start=None,gpt_reserve=False,native_ext4=False,
                 root_inspect=False,userspace_probe=False,preflight=False,staged_preflight=False,switch_root=False,debian_handoff=False,journal_recovery=False,root_evidence=False,debian_early=False,log_calibration=False,debian_integrated=False,debian_autoboot=False,
                 retained_lane=None):
    import s22plus_native_target_io_v3 as target_io
    from s22plus_native_adapter_v3 import image_valid
    root=Path(root).resolve(strict=True); output=private_path(root,output,exists=False)
    require(not output.exists(),'native task preparation path already exists')
    require(type(storage_census) is bool and type(android_exit) is bool and type(gpt_reserve) is bool
        and type(native_ext4) is bool and type(root_inspect) is bool and type(userspace_probe) is bool
        and type(preflight) is bool and type(staged_preflight) is bool and type(switch_root) is bool and type(debian_handoff) is bool and type(journal_recovery) is bool and type(root_evidence) is bool and type(debian_early) is bool and type(log_calibration) is bool and type(debian_integrated) is bool and type(debian_autoboot) is bool
        and (not storage_census or (admission is None)==(prior_terminal is None)),
        'storage census needs either fresh bootstrap or an admitted N and its closed tail')
    native=read(verify(native)); experiment=read(verify(experiment)) if experiment else None
    image_valid(native,artifact_bytes=True)
    if experiment is not None: image_valid(experiment,artifact_bytes=True)
    if retained_lane is not None:
        require(debian_handoff or journal_recovery or root_evidence or debian_early or log_calibration or debian_integrated or debian_autoboot,'retained lane preparation needs its selected H0 builder')
        target_io.lane.validate_binding(retained_lane,source_topology=target_io.lane.SOURCE_TOPOLOGY)
    task=dict(schema='s22plus-native-task-v3',target=read(verify(target)),N=native,E=experiment,
        A=android_artifact(root),adb=pin(Path('/usr/bin/adb').resolve(strict=True),maximum=32*1024*1024),
        odin=read(root/PROFILE)['transport']['odin'],host_installation=installation,
        review=capability(root,profile=native['profile']),recovery_evidence=recovery_evidence,
        lane=target_io.lane.capture_binding(target_io.lane.SOURCE_TOPOLOGY) if retained_lane is None else retained_lane,
        operations=(['bootstrap'] if admission is None else [])+(['native-ext4' if native_ext4 else 'experiment'] if experiment else [])
            +(['storage-census'] if storage_census else [])+(['android-exit'] if android_exit else [])
            +(['gpt-reserve'] if gpt_reserve else []),
        seconds=seconds,operation_budget=operation_budget,recovery_mode=recovery_mode,reentry=reentry,
        hud=hud,usb_reconnect=usb_reconnect,admission=admission,prior_terminal=prior_terminal,
        runtime_scope=native['runtime_sources'])
    if bootstrap_start is not None: task['bootstrap_start']=bootstrap_start
    if root_inspect or userspace_probe or preflight or staged_preflight or switch_root or debian_handoff or journal_recovery or root_evidence or debian_early or log_calibration or debian_integrated or debian_autoboot:
        require(not experiment and not any((storage_census,android_exit,bootstrap_start,gpt_reserve,native_ext4)),
            'root inspection cannot select another operation')
        require(sum((root_inspect,userspace_probe,preflight,staged_preflight,switch_root,debian_handoff,journal_recovery,root_evidence,debian_early,log_calibration,debian_integrated,debian_autoboot))==1, 'select exactly one protected-root operation')
        task['operations']=['debian-autoboot' if debian_autoboot else 'debian-integrated' if debian_integrated else 'log-calibrate' if log_calibration else 'debian-early' if debian_early else 'root-evidence' if root_evidence else 'journal-recovery' if journal_recovery else 'debian-handoff' if debian_handoff else 'switch-root' if switch_root else 'staged-preflight' if staged_preflight else 'preflight' if preflight else 'userspace-probe' if userspace_probe else 'root-inspect']
        if debian_handoff or debian_integrated or debian_autoboot:
            from s22plus_debian_access_v1 import inputs
            task['debian_access']=inputs(native['run_id_hex'],namespace=native['namespace'])
    validate_task(root,task,live=False)
    output.mkdir(mode=0o700); receipt=publish(output/'task.json',task)
    publish(output/'proposal.json',dict(task=receipt,approval=approval_text(task,receipt),
        grants_device_authority=False))
    return receipt


def approval_text(task, receipt):
    if task.get('N',{}).get('profile')=='loader-android-v1':
        return f"APPROVE S22PLUS LOADER ANDROID V1 {receipt['sha256']} {task['seconds']}s 1operation attended"
    if task.get('N',{}).get('profile')=='mainline-ram-v1':
        return f"APPROVE S22PLUS MAINLINE RAM V1 {receipt['sha256']} {task['seconds']}s 1operation attended"
    return f"APPROVE S22PLUS NATIVE V3 {receipt['sha256']} {task['seconds']}s {task['operation_budget']}operations {task['recovery_mode']}"


def validate_grant(task, grant, path):
    mainline=task.get('N',{}).get('profile') in ('mainline-ram-v1','loader-android-v1')
    station_fields = set()
    from s22plus_mainline_profile_v1 import goal_topic
    goal_child=mainline and goal_topic(task['N']) is not None
    require(('goal_claim' in grant)==goal_child, 'goal child needs its original reservation')
    if goal_child:
        station_fields.add('goal_claim')
    if 'session_claim' in grant:
        require(mainline and not goal_child and task.get('recovery_mode')=='automatic',
                'session approval on another task type')
        station_fields.add('session_claim')
    if 'station_series_claim' in grant:
        from s22plus_mainline_profile_v1 import station_board
        require(mainline and not goal_child and station_board(task['N']), 'station reservation on another task type')
        station_fields.add('station_series_claim')
    require(set(grant)==(station_fields|{'schema','task','directory','host_boot','opened_ns','deadline_ns','operation_budget',
        'recovery_mode','operator_statement','returned_approval'}|({'preapproval'} if mainline else set())) and grant['schema']==SCHEMA,
        'native grant schema differs')
    require(Path(grant['directory'])==Path(path).parent and grant['task']['path']==str(Path(path).parent/'task.json')
        and read(verify(grant['task']))==task,'grant belongs to a different task')
    require(type(grant['opened_ns']) is int and type(grant['deadline_ns']) is int
        and grant['deadline_ns']==grant['opened_ns']+task['seconds']*1_000_000_000
        and type(grant['operation_budget']) is int and grant['operation_budget']==task['operation_budget']
        and grant['recovery_mode']==task['recovery_mode'],
        'grant changed the original time, capacity or recovery scope')
    if goal_child:
        # Frozen original authority only. A withdrawal or expired parent may
        # stop new effects, but cannot strand an already-consumed child.
        claim=read(verify(grant['goal_claim']))
        require(claim['task']==grant['task'] and claim['actual_user_text']==grant['returned_approval']
                ==grant['operator_statement'], 'goal grant/child statement mismatch')
    elif 'session_claim' in grant:
        # Frozen original session authority: a later expiry cannot strand a consumed run.
        from s22plus_autonomous_cycle_v1 import frozen_session_claim
        claim=frozen_session_claim(grant['session_claim'])
        require(claim['task']==grant['task'] and claim['grant_line']==grant['returned_approval']
                ==grant['operator_statement'], 'session grant/approval mismatch')
    else:
        require(task.get('recovery_mode')!='automatic','an automatic task needs its session approval')
        require(grant['returned_approval']==approval_text(task,grant['task'])
            and type(grant['operator_statement']) is str and 0<len(grant['operator_statement'].strip())<=4096,
            'grant has no exact returned operator statement')
    if mainline:
        from s22plus_mainline_task_v1 import validate_readiness
        ready=validate_readiness(task,grant['preapproval'],grant['task'],fresh=False)
        require(ready['host_boot']==grant['host_boot'] and
            0<=grant['opened_ns']-ready['observed_ns']<=300_000_000_000,'grant did not open on current health')


def open_grant(root, task_path, *, returned_approval, operator_statement):
    task_path=private_path(root,task_path); receipt=pin(task_path); task=read(task_path)
    if task.get('N',{}).get('profile') in ('mainline-ram-v1','loader-android-v1'):
        from s22plus_mainline_task_v1 import open_grant as mainline_grant
        return mainline_grant(root,task_path,returned_approval=returned_approval,operator_statement=operator_statement)
    validate_task(root,task,live=True)
    require(returned_approval==approval_text(task,receipt) and type(operator_statement) is str
        and operator_statement.strip(),'actual returned operator task grant is required')
    # Host setup and noninteractive readiness happen before opening this clock.
    from s22plus_native_host_v3 import NativeHost
    host=NativeHost(read(verify(task['host_installation'])),task_path.parent/'grant-host-preflight')
    host.holders()
    now=clock()
    return publish(task_path.parent/'grant.json',dict(schema=SCHEMA,task=receipt,
        directory=str(task_path.parent),host_boot=host_boot(),opened_ns=now,
        deadline_ns=now+task['seconds']*1_000_000_000,operation_budget=task['operation_budget'],
        recovery_mode=task['recovery_mode'],operator_statement=operator_statement,returned_approval=returned_approval))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[5])
    sub=parser.add_subparsers(dest='command',required=True)
    run=sub.add_parser('execute'); run.add_argument('operation',choices=('bootstrap','experiment','android-exit','storage-census','gpt-reserve','native-ext4','root-inspect','userspace-probe','preflight','staged-preflight','switch-root','debian-handoff','journal-recovery','root-evidence','debian-early','log-calibrate','debian-integrated','debian-autoboot','mainline-ram','loader-android'))
    run.add_argument('grant',type=Path); run.add_argument('--attended',action='store_true')
    run.add_argument('--reentry',action='store_true'); run.add_argument('--hud',action='store_true')
    run.add_argument('--experiment-image',type=Path)
    for command in ('recover','repair-close','continue'):
        item=sub.add_parser(command); item.add_argument('operation_directory',type=Path)
        if command in ('recover','continue'): item.add_argument('--attended',action='store_true')
        if command=='continue':item.add_argument('--operator-statement')
    census=sub.add_parser('android-storage');census.add_argument('closed_task',type=Path)
    census.add_argument('output',type=Path)
    args=parser.parse_args()
    if args.command=='android-storage':
        from s22plus_native_android_storage_v1 import observe
        value=observe(args.root,args.closed_task,args.output)
        print(canonical(value).decode(),end='')
        return
    from s22plus_native_adapter_v3 import Adapter
    from s22plus_native_session_v3 import Session, prepare_operation
    if args.command=='execute':
        directory=prepare_operation(args.root,args.grant,operation=args.operation,
            adapter=Adapter(args.root,args.grant.parent,experiment=pin(args.experiment_image) if args.experiment_image else None),
            reentry=args.reentry,hud=args.hud)
        value=Session(args.root,directory,Adapter(args.root,directory)).execute(attended=args.attended)
    else:
        directory=args.operation_directory; session=Session(args.root,directory,Adapter(args.root,directory))
        value=(session.recover(attended=args.attended) if args.command=='recover' else
            session.resume(attended=args.attended,operator_statement=args.operator_statement) if args.command=='continue'
            else session.repair_close())
    print(canonical(value).decode(),end='')


if __name__=='__main__': main()
