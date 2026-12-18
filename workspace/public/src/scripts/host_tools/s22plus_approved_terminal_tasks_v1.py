#!/usr/bin/env python3
"""Fresh per-request owner for the reviewed S22+ terminal transport."""
from __future__ import annotations

import fcntl
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import threading
import uuid

ROOT = Path(__file__).resolve().parents[5]
REVALIDATION = ROOT / 'workspace/public/src/scripts/revalidation'
sys.path.insert(0, str(REVALIDATION))
import consumed_candidate_registry_v1 as registry
import s22plus_native_records_v3 as records
import s22plus_d0_receipt as d0

UID = 1000
REVIEW = 'workspace/public/src/device-action/bindings/s22plus_approved_terminal_persistent_current.json'
POLICY = 'docs/operations/S22PLUS_APPROVED_TERMINAL_PERSISTENT_V1.md'
DISPATCH = 'terminal-tool-dispatch-v1'
READINESS = 'terminal-tool-readiness-v1'
CONTINUATIONS = {'continue_approved_task': ('terminal-tool-continue-v1', 'continue'),
    'recover_approved_task': ('terminal-tool-recovery-v1', 'recover'),
    'resume_approved_health': ('terminal-tool-health-v1', 'recover')}
MAX_REQUEST = 65536
MAX_RESPONSE = 262144
MAX_LOG = 32768
PROFILES = {
    'thermal-v3-reconnect-ufs-drain-root-evidence-v1': ('root-evidence', 1800),
    'thermal-v3-reconnect-ufs-drain-journal-recovery-v1': ('journal-recovery', 1800),
    'debian-autoboot-v1': ('debian-autoboot', 3600),
}
GUARDS = dict(guard_uid=UID, guard_euid=UID, guard_nnp=0, guard_argc=1,
    no_prior_grant_operation_preflight=True, exclusive_attempt_log=True,
    one_original_open_grant=True, one_original_attended_execute=True,
    no_retry_loop=True, actual_approval_record_required=True)
INSTRUCTIONS = (
    'S22+ approved task launcher, status and bounded private logs only. '
    'Use start_approved_task only after the human returned the exact attended '
    'approval and its existing operator-approval record was saved. Review or '
    'readiness alone grants nothing. Never retry a consumed dispatch, fabricate '
    'approval, bypass the original runner, or infer non-execution from absence. '
    'The operator must remain physically present through original-A return. '
    'continue_approved_task resumes only the existing automatic-boot physical '
    'return after physical Download. recover_approved_task permits only the '
    'stopped original owner to recover its exact original A after physical Download. '
    'resume_approved_health is '
    'limited to an already raw-proved original-A transfer; it cannot flash. '
    'No shell, cancellation, arbitrary recovery or other-target execution is exposed.')


def require(value, message):
    records.require(value, message)


def decode(data):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, 'duplicate JSON key')
            result[key] = value
        return result
    return json.loads(data, object_pairs_hook=unique,
        parse_constant=lambda value: require(False, 'nonfinite JSON number'))


def nnp():
    rows = dict(line.split(':', 1) for line in Path('/proc/self/status').read_text().splitlines() if ':' in line)
    return int(rows['NoNewPrivs'].strip())


def runtime_directory():
    return Path('/run/user') / str(UID) / 's22-approved-terminal-v1'


def direct_directory(path, *, create=False):
    path = Path(path)
    require(path.is_absolute() and path.resolve(strict=False) == path, 'indirect directory')
    if create:
        path.mkdir(mode=0o700, exist_ok=True)
        records.sync_dir(path.parent)
    info = path.lstat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid == UID and
        stat.S_IMODE(info.st_mode) == 0o700, 'directory owner/mode differs')
    return path


def checked_file(root, receipt, *, maximum=4 * 1024 * 1024):
    path = Path(receipt['path'])
    require(path.is_absolute() and path.is_relative_to(root) and '..' not in path.parts,
        'receipt is outside the selected repository')
    return records.verify(receipt, maximum=maximum)


# Runtime imports reached by the backend outside its common task source set.
# Include goal and evidence modules loaded by the backend. Each UFS child
# also checks its own candidate and capability closure before launch.
BACKEND_RUNTIME_IMPORTS = (
    'device-action/bindings/s22plus_mainline_ram_backup_ufs_ready_v4_review.json',
    'device-action/bindings/s22plus_mainline_ram_backup_file_export_v1_review.json',
    'device-action/bindings/s22plus_mainline_ram_backup_file_export_v2_review.json',
    'device-action/bindings/s22plus_mainline_ram_backup_file_calibration_v1_review.json',
    'device-action/bindings/s22plus_mainline_m4_service_v1_review.json',
    'device-action/bindings/s22plus_mainline_m4_cold_readback_v1_review.json',
    'device-action/bindings/s22plus_mainline_local_lan_service_v1_review.json',
    'device-action/bindings/s22plus_mainline_local_lan_reply_v1_review.json',
    'device-action/bindings/s22plus_mainline_official_apt_v1_review.json',
    'device-action/bindings/s22plus_mainline_apt_ram_link_v1_review.json',
    'device-action/bindings/s22plus_mainline_apt_stages_v1_review.json',
    'device-action/bindings/s22plus_mainline_staged_apt_install_v1_review.json',
    'device-action/bindings/s22plus_mainline_apt_stage8_result_v1_review.json',
    'device-action/bindings/s22plus_mainline_cold_lighttpd_v1_review.json',
    'device-action/bindings/s22plus_mainline_cold_stages_v1_review.json',
    'device-action/bindings/s22plus_mainline_cold_verdict_v1_review.json',
    'device-action/bindings/s22plus_mainline_depend_service_v1_review.json',
    'device-action/bindings/s22plus_mainline_local_reboot_v1_review.json',
    'mainline/s22plus_root_handoff_h0/local_service_reboot.py',
    'mainline/s22plus_root_handoff_h0/pc_service_hold.py',
    'device-action/bindings/s22plus_mainline_pc_power_v1_review.json',
    'device-action/bindings/s22plus_mainline_pc_ten_v1_review.json',
    'device-action/bindings/s22plus_mainline_pc_thirty_v1_review.json',
    'device-action/bindings/s22plus_mainline_pc_hour_v1_review.json',
    'device-action/bindings/s22plus_mainline_pc_watch_v1_review.json',
    'device-action/bindings/s22plus_mainline_dispcc_supply_v1_review.json',
    'device-action/bindings/s22plus_mainline_dsi0_panel_off_v1_review.json',
    'device-action/bindings/s22plus_mainline_dsi0_panel_off_drain_v1_review.json',
    'mainline/s22plus_root_handoff_h0/panel_off_v1.py',
    'device-action/bindings/s22plus_mainline_watchdog_w12_v1_review.json',
    'device-action/bindings/s22plus_mainline_watchdog_w3_v1_review.json',
    'mainline/s22plus_wdt_h0/watchdog_owner.py',
    'device-action/bindings/s22plus_mainline_autonomous_session_v1_review.json',
    'scripts/revalidation/s22plus_autonomous_cycle_v1.py',
    'scripts/revalidation/s22plus_autonomous_inspect_v1.py',
    'scripts/revalidation/s22plus_autonomous_module_allowlist_v1.json',
    'device-action/bindings/s22plus_mainline_pair_service_v1_review.json',
    'device-action/bindings/s22plus_apt_cold_inspection_v1_review.json',
    'scripts/revalidation/s22plus_apt_cold_inspection_v1.py',
    'device-action/bindings/s22plus_depend_boot_inspection_v1_review.json',
    'scripts/revalidation/s22plus_depend_boot_inspection_v1.py',
    'device-action/bindings/s22plus_depend_pair_inspection_v1_review.json',
    'scripts/revalidation/s22plus_depend_pair_inspection_v1.py',
    'mainline/s22plus_root_handoff_h0/apt_inspect/dependencies.py',
    'device-action/bindings/s22plus_mainline_wifi_ten_minute_return_v1_review.json',
    'mainline/s22plus_wifi_ten_minute_h0/collector.py',
    'scripts/revalidation/s22plus_mainline_wifi_ten_v1.py',
    'device-action/bindings/s22plus_mainline_m3_short_v1_review.json',
    'mainline/s22plus_m3_short_h0/m3_host.py',
    'scripts/revalidation/s22plus_mainline_m3_v1.py',
    'device-action/bindings/s22plus_mainline_m2_pretransfer_v1_review.json',
    'mainline/s22plus_service_reconnect_h0/m2_host.py',
    'mainline/s22plus_service_reconnect_h0/m2_wire.py',
    'scripts/revalidation/s22plus_mainline_m2_v1.py',
    'mainline/s22plus_canary_h0/debian_ram.py',
    'mainline/s22plus_canary_h0/download_ram.py',
    'mainline/s22plus_canary_h0/download_vm.py',
    'mainline/s22plus_canary_h0/retained_marker.py',
    'mainline/s22plus_canary_h0/retained_probe.py',
    'mainline/s22plus_canary_h0/retained_probe_v10.py',
    'mainline/s22plus_canary_h0/retained_trace.py',
    'mainline/s22plus_canary_h0/service_ram.py',
    'mainline/s22plus_canary_h0/smp_wire.py',
    'mainline/s22plus_canary_h0/ssh_ram.py',
    'mainline/s22plus_installed_network_h0/base1_wire.py',
    'mainline/s22plus_installed_network_h0/lan.py',
    'mainline/s22plus_root_handoff_h0/host_intake.py',
    'mainline/s22plus_root_handoff_h0/post_wire.py',
    'mainline/s22plus_root_handoff_h0/single_mount_intake.py',
    'mainline/s22plus_udc_observation_h0/decode.py',
    'mainline/s22plus_ufs_link_h0/link_wire.py',
    'mainline/s22plus_ufs_link_h0/report_modes.py',
    'mainline/s22plus_ufs_link_h0/root_census_bounds.py',
    'scripts/analysis/s22plus_journal_replay_tool_h0.py',
    'scripts/analysis/s22plus_native_ext4_h0.py',
    'scripts/analysis/s22plus_native_journal_recovery_h0.py',
    'scripts/analysis/s22plus_native_root_inspect_h0.py',
    'scripts/host_tools/s22plus_mainline_attach_cue_v1.py',
    'scripts/revalidation/s22plus_debian_apt_access_v1.py',
    'scripts/revalidation/s22plus_debian_artifact_v1.py',
    'scripts/revalidation/s22plus_debian_autoboot_access_v1.py',
    'scripts/revalidation/s22plus_debian_autoboot_protocol_v1.py',
    'scripts/revalidation/s22plus_debian_autoboot_qualification_v1.py',
    'scripts/revalidation/s22plus_debian_autoboot_transition_v1.py',
    'scripts/revalidation/s22plus_debian_file_first_plan_v1.py',
    'scripts/revalidation/s22plus_debian_file_profile_v1.py',
    'scripts/revalidation/s22plus_debian_file_protocol_v1.py',
    'scripts/revalidation/s22plus_debian_reboot_access_v1.py',
    'scripts/revalidation/s22plus_debian_reboot_baseline_v1.py',
    'scripts/revalidation/s22plus_debian_reboot_qualification_v1.py',
    'scripts/revalidation/s22plus_debian_usb_protocol_v1.py',
    'scripts/revalidation/s22plus_installed_lan_observation_v1.py',
    'scripts/revalidation/s22plus_mainline_base_v1.py',
    'scripts/revalidation/s22plus_mainline_goal_v1.py',
    'scripts/revalidation/s22plus_mainline_installed_network_v1.py',
    'scripts/revalidation/s22plus_mainline_installed_pid1_v1.py',
    'scripts/revalidation/s22plus_mainline_smp_v1.py',
    'scripts/revalidation/s22plus_mainline_ufs_access_v1.py',
    'scripts/revalidation/s22plus_mainline_ufs_image_v1.py',
    'scripts/revalidation/s22plus_native_android_storage_v1.py',
    'scripts/revalidation/s22plus_native_gpt_android_v1.py',
    'scripts/revalidation/s22plus_native_gpt_source_v1.py',
    'scripts/revalidation/s22plus_native_staged_preflight_evidence_v1.py',
    'scripts/revalidation/s22plus_wifi_odin_preflight_v1.py',
)


def review_sources(root):
    from s22plus_v2_attended_registry import LINK02_CATALOG, LINK02_OBSERVER, SOAK_SOURCES, BV2_SOURCES
    paths=[root / name for name in (
        'AGENTS.md', 'docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md',
        'docs/operations/targets/S22PLUS_FYG8_TARGET_CONTRACT.md',
        'docs/operations/DEVICE_ACTION_RISK_TIERS.md', POLICY,
        'workspace/public/src/scripts/host_tools/s22plus_approved_terminal_tasks_v1.py',
        'workspace/public/src/scripts/host_tools/s22plus_approved_terminal_persistent_v1.py',
        'workspace/public/src/scripts/revalidation/s22plus_native_records_v3.py',
        'workspace/public/src/scripts/revalidation/s22plus_d0_receipt.py',
        'workspace/public/src/scripts/revalidation/s22plus_v2_attended_registry.py',
        'workspace/public/src/device-action/bindings/s22plus_v2_attended_catalog.json',
        'workspace/public/src/device-action/bindings/s22plus_v2_observed_catalog.json',
        'workspace/public/src/device-action/bindings/s22plus_v2_bridge_catalog.json',
        'workspace/public/src/device-action/bindings/s22plus_v2_link_catalog.json',
        'workspace/public/src/device-action/bindings/s22plus_v2_control_catalog.json',
        'workspace/public/src/device-action/bindings/s22plus_v2_readyfd_catalog.json',
        'workspace/public/src/device-action/bindings/s22plus_v2_reread_catalog.json',
        'workspace/public/src/device-action/bindings/s22plus_v2_mountns_catalog.json',
        'workspace/public/src/device-action/bindings/s22plus_v2_listener_catalog.json',
        LINK02_CATALOG, *LINK02_OBSERVER, *SOAK_SOURCES, *BV2_SOURCES,
        'workspace/public/src/scripts/revalidation/s22plus_v2_service_start.py',
        'workspace/public/src/device-action/bindings/s22plus_v2_early_usb_catalog.json',
        'workspace/public/src/scripts/revalidation/s22plus_early_station_v1.py',
        'workspace/public/src/scripts/revalidation/s22plus_observed_usb.py',
        'workspace/public/src/scripts/revalidation/device_action_read_dependencies_v1.py',
        'workspace/public/src/scripts/revalidation/device_action_raw_capture_v1.py',
        'workspace/public/src/scripts/revalidation/s22plus_boot_only_f1_transport.py',
        'workspace/public/src/scripts/revalidation/s22plus_native_qualification_v1.py',
        'workspace/public/src/scripts/revalidation/s22plus_native_root_inspect_session_v1.py',
        'workspace/public/src/scripts/revalidation/s22plus_native_target_io_v3.py',
        'workspace/public/src/scripts/revalidation/s22plus_native_task_v3.py',
        'workspace/public/src/scripts/revalidation/s22plus_native_session_v3.py',
        'workspace/public/src/scripts/revalidation/s22plus_native_adapter_v3.py',
        'workspace/public/src/scripts/revalidation/s22plus_debian_handoff_session_v1.py',
        'workspace/public/src/scripts/revalidation/s22plus_debian_autoboot_session_v1.py',
        'workspace/public/src/scripts/revalidation/consumed_candidate_registry_v1.py',
        'workspace/public/src/scripts/host_tools/s22plus_mainline_terminal_v1.py',
        'workspace/public/src/scripts/revalidation/s22plus_mainline_series_v1.py')]
    from s22plus_mainline_task_v1 import source_paths,loader_build_only,marker_only
    import s22plus_loader_android_profile_v1 as loader_android
    import s22plus_mainline_profile_v1 as mainline
    loader_sources={p for p in source_paths(root,loader_android)
        if not loader_build_only(str(p.relative_to(root))) and not marker_only(str(p.relative_to(root)))}
    mainline_sources={p for p in source_paths(root) if not marker_only(str(p.relative_to(root)))}
    # The board task reviews bind their candidate modules for dispatch.
    # Original-owner recovery and health do not need either module.
    scm_sources={p for p in source_paths(root,image={'schema':mainline.SCM_SCHEMA},ordinary_cue=True)
        if p != root/mainline.SCM_MODULE and not marker_only(str(p.relative_to(root)))}
    mx_sources={p for p in source_paths(root,image={'schema':mainline.MX_SCHEMA},ordinary_cue=True)
        if p != root/mainline.MX_MODULE and not marker_only(str(p.relative_to(root)))}
    mxr_sources={p for p in source_paths(root,image={'schema':mainline.MXR_SCHEMA},ordinary_cue=True)
        if p != root/mainline.MXR_MODULE and not marker_only(str(p.relative_to(root)))}
    mxt_sources={p for p in source_paths(root,image={'schema':mainline.MXT_SCHEMA})
        if p != root/mainline.MXT_MODULE and str(p.relative_to(root)) not in mainline.MXT_GUEST
        and not marker_only(str(p.relative_to(root)))}
    wifi_sources = {p for p in source_paths(root, image={'schema': mainline.WIFI_SCHEMA})
                    if str(p.relative_to(root)) not in mainline.WIFI_CANDIDATE_SOURCES and not marker_only(str(p.relative_to(root)))}
    station_sources = {p for p in source_paths(root, image={'schema': mainline.STATION_SCHEMA})
                       if str(p.relative_to(root)) not in (*mainline.WIFI_CANDIDATE_SOURCES, *mainline.STATION_SOURCES)
                       and not marker_only(str(p.relative_to(root)))}
    backup_sources={root/'workspace/public/src/scripts/revalidation/s22plus_mainline_backup_v1.py',
                    root/'docs/operations/S22PLUS_MAINLINE_RAM_BACKUP_V1.md'}
    from s22plus_mainline_backup_v1 import FILE_SOURCES
    backup_sources.update(root/p for p in FILE_SOURCES)
    from s22plus_mainline_m4_v1 import APT_STAGE_SOURCE, SOURCES as m4_sources
    backup_sources.add(root/APT_STAGE_SOURCE)
    backup_sources.update(root/p for p in m4_sources if p.endswith('.py') and '/resident/' not in p)
    runtime_sources={root/'workspace/public/src'/path for path in BACKEND_RUNTIME_IMPORTS}
    return sorted(set(paths)|mainline_sources|loader_sources|scm_sources|mx_sources|mxr_sources|mxt_sources|wifi_sources|station_sources|backup_sources|runtime_sources)


def verify_bridge(root, expected=None):
    from s22plus_approved_terminal_persistent_v1 import selected_review
    value, receipt = selected_review(root, expected=expected)
    require([row['path'] for row in value['sources']] == [str(p) for p in review_sources(root)],
        'backend review source closure differs')
    return receipt


def start_link02_observer(root, bound, intent):
    """Best-effort evidence only. The original worker never calls or waits for it."""
    if bound['operation'] != 'mainline-ram':
        return
    try:
        from s22plus_mainline_m4_v1 import LINK02
        from s22plus_v2_attended_registry import LINK02_ID, LINK02_OBSERVER
        version = LINK02.get(LINK02_ID)
        task = bound['task_value']
        if (version is None or task['N']['schema'] != version.schema or
                bound['base'] != root/version.owner or task['recovery_mode'] != 'attended'):
            return
        # -I ignores PYTHONPYCACHEPREFIX. Preserve the fresh backend's source-only namespace.
        cache = sys.pycache_prefix or str(bound['base']/'v2-journal/link02/python-cache')
        subprocess.Popen(['/usr/bin/python3', '-I', '-B', '-X', 'pycache_prefix='+cache,
                          str(root/LINK02_OBSERVER[0]), intent['sha256']],
                         cwd=root, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, close_fds=True, start_new_session=True)
    except Exception as error:
        # This outcome must never change the worker's already consumed dispatch.
        try:
            records.publish(bound['base']/'v2-journal/link02-spawn-error.json',
                            dict(intent=intent, error_type=type(error).__name__))
        except Exception:
            pass


class AdmissionLock:
    """Share admission across fresh backends, while never waiting on a device."""
    def __init__(self, root):
        self.path = root / 'workspace/private/terminal-tool-admission-v1.lock'
        self.local = threading.Lock()

    def __enter__(self):
        self.local.acquire()
        self.fd = None
        try:
            require(self.path.resolve(strict=False) == self.path, 'indirect admission lock')
            self.fd = os.open(self.path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
            info = os.fstat(self.fd)
            require(stat.S_ISREG(info.st_mode) and info.st_uid == UID and info.st_nlink == 1 and
                stat.S_IMODE(info.st_mode) == 0o600 and self.path.stat().st_ino == info.st_ino,
                'admission lock identity differs')
            fcntl.flock(self.fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return self
        except BaseException:
            if self.fd is not None: os.close(self.fd)
            self.local.release()
            raise

    def __exit__(self, *error):
        try:
            fcntl.flock(self.fd, fcntl.LOCK_UN)
            os.close(self.fd)
        finally:
            self.local.release()


def process_identity(pid):
    try:
        text = Path(f'/proc/{pid}/stat').read_text().rsplit(')', 1)[1].split()
        return dict(pid=pid, start_ticks=int(text[19]), host_boot=records.host_boot())
    except (OSError, ValueError, IndexError):
        return None


def process_alive(value):
    return value is not None and process_identity(value['pid']) == value


REMOTE = 'terminal-tool-autonomous-v1'


def remote_inputs(arguments):
    """No caller-selected executable, candidate path, approval text or recovery verb."""
    require(type(arguments) is dict and set(arguments) == {
        'preparation_directory', 'task_sha256', 'grant_sha256', 'driver', 'session', 'generation'
    }, 'expected one exact prepared task and lease')
    import s22plus_autonomous_cycle_v1 as cycle
    require(arguments['driver'] in cycle.DRIVERS and type(arguments['session']) is str and
            cycle.SESSION_ID.fullmatch(arguments['session']) and type(arguments['generation']) is int and
            arguments['generation'] > 0, 'invalid driver lease')
    require(all(type(arguments[k]) is str and re.fullmatch('[a-f0-9]{64}', arguments[k])
                for k in ('task_sha256','grant_sha256')), 'invalid task or grant digest')
    name = arguments['preparation_directory']
    require(type(name) is str and len(name) <= 512 and str(Path(name)) == name and
            re.fullmatch(r's22plus-autonomous-run-h0-[0-9]{8}-[1-9][0-9]*', Path(name).name),
            'expected one autonomous preparation directory')
    return name


def remote_binding(controller, cycle, request):
    """Recheck the same live authority and prepared release at each admission edge."""
    import s22plus_mainline_m4_v1 as m4
    driver, session = request['driver'], request['session']
    require(controller.bridge_check(controller.root) == controller.bridge_identity, 'backend review changed')
    grant = records.pin(cycle.state/'grant.json')
    require(grant['sha256'] == request['grant_sha256'], 'operator grant changed')
    cycle.run_gates(driver, session, now=cycle.clock())
    lease = cycle.require_holder(driver, session)
    require(lease['generation'] == request['generation'] and lease['owner']['host_boot'] == records.host_boot()
            and lease['open_effect'] is None, 'lease changed')
    bound = controller.bundle(request['preparation_directory'])
    base, task = bound['base'], bound['task_value']
    require(bound['operation'] == 'mainline-ram' and task['recovery_mode'] == 'automatic' and
            task['N']['schema'] == m4.SESSION_SCHEMA and bound['task']['sha256'] == request['task_sha256'],
            'only the exact prepared automatic SESSION task is eligible')
    require(not any((base/f).exists() for f in (DISPATCH, 'operator-approval.json', 'session-approval.json',
            'task-1/grant.json', 'task-1/closed.json', 'execute-1.log')) and
            not list(bound['directory'].glob('operation-*')), 'prepared owner already attempted')
    delivery = task['N']['qualification']
    candidate = checked_file(controller.root, delivery).parent
    study = m4.session_study(controller.root, task['N'])
    if study is None:
        require(candidate.parent == controller.outputs and Path(delivery['path']) == candidate/'delivery.json' and
                re.fullmatch(r's22plus-[a-z0-9-]+-h0-[0-9]{8}-[0-9]+', candidate.name), 'not a direct S22+ delivery')
    else:
        m4.check_v2_mode(controller.root, study, True)
        require(records.read(candidate/'delivery.json')['predecessor'] == bound['preceding_closed'] and
                study.previous == bound['preceding_closed']['sha256'], 'wrong registered predecessor')
    registration = m4.registration(delivery)
    require(controller.root/registration['owner'] == base and registration['ap'] == task['N']['ap']['sha256'] and
            records.pin(cycle.last_healthy_closed()) == bound['preceding_closed'] and
            controller.root/registration['previous_owner']/'task-1/closed.json' == Path(bound['preceding_closed']['path']) and
            registration['previous'] == bound['preceding_closed']['sha256'], 'owner, AP or predecessor changed')
    return dict(task=bound['task'], connector=records.pin(base/'connector-preparation.json'),
                grant=grant, registration=records.pin(candidate/m4.SESSION_REGISTRATION), delivery=delivery,
                candidate=str(candidate), previous=bound['preceding_closed'])


def remote_run(controller, request, pins, intent):
    """Run only the normal cycle, never reacquire a lease or initiate recovery."""
    import s22plus_autonomous_cycle_v1 as cycle
    base = Path(request['preparation_directory'])
    driver, session = request['driver'], request['session']

    class PreparedCycle(cycle.Cycle):
        def check_request(self):
            require(records.read(records.verify(intent))['pins'] == pins and
                    remote_binding(controller, self, request) == pins, 'prepared session binding changed')

        def register(self, manifest, qualification, now):
            self.check_request()
            registration = records.read(records.verify(pins['registration']))
            require(manifest['_dir'] == Path(pins['candidate']) and
                    manifest['_seal_result'] == Path(pins['delivery']['path']) and
                    manifest['ap_sha256'] == registration['ap'] and qualification['receipt'] == registration['qualification']
                    and records.pin(manifest['_dir']/cycle.DENYLIST_REVIEW) == registration['denylist_review'],
                    'qualification or reviewed release changed')
            result = super().register(manifest, qualification, now)
            require(result['base'] == base and result['registration'] == registration, 'prepared owner changed')
            return result

        def session_approval(self, owner, task_pin, connector, grant, contract, run_id):
            self.check_request()
            require(owner == base and task_pin == pins['task'] and connector == pins['connector'] and
                    records.read(records.verify(pins['grant'])) == grant, 'readiness changed session identity')
            approval = super().session_approval(owner, task_pin, connector, grant, contract, run_id)
            value = cycle.frozen_session_claim(approval)
            require(value['grant'] == pins['grant'] and value['lease_generation'] == request['generation'],
                    'session authority changed before dispatch')
            return approval

    job = PreparedCycle(controller.root, adapter=cycle.DeviceAdapter(controller.root, controller=controller))
    job.check_request()
    run = job.run(Path(pins['candidate']), driver, session)
    lease = job.require_holder(driver, session)
    effect = lease['open_effect']
    require(lease['generation'] == request['generation'] and effect and effect['run_id'] == run['run_id']
            and effect['base'] == str(base) and effect['task'] == pins['task']['path'],
            'not the requested run, preserve its original owner')
    job._close_effect(driver, session, effect)
    return run['run_id']


class Controller:
    def __init__(self, root, *, bridge_check=verify_bridge):
        self.root = Path(root).resolve(strict=True)
        self.outputs = self.root / 'workspace/private/outputs'
        self.bridge_check = bridge_check
        self.bridge_identity = bridge_check(self.root)
        self.lock = AdmissionLock(self.root)
        self.autonomous_owner = None

    def bundle(self, name, *, current=False, approval=False, recovery=False):
        require(type(name) is str and len(name) <= 512, 'invalid preparation directory')
        base = Path(name)
        require(base.is_absolute() and base.parent == self.outputs and
            re.fullmatch(r's22plus-[a-z0-9-]+-h0-[0-9]{8}-[0-9]+', base.name) and
            base.resolve(strict=True) == base, 'not a direct S22+ preparation directory')
        if (base/'connector-preparation.json').exists():
            from s22plus_mainline_terminal_v1 import bundle
            return bundle(self.root,base,current=current,approval=approval,recovery=recovery)
        task_dir = base / 'offline-prepared-1/task'
        prepared_pin = records.pin(base / 'prepared-validation.json')
        prepared = records.read(checked_file(self.root, prepared_pin))
        task_pin = records.pin(task_dir / 'task.json')
        require(prepared['status'] == 'READY_H0_PRELIVE_ONLY' and prepared['task'] == task_pin,
            'preparation/task binding differs')
        task = records.read(checked_file(self.root, task_pin))
        namespace = task['N']['namespace']
        require(re.fullmatch(r'p[0-9]{3,6}', namespace) and
            task['N']['profile'] in PROFILES and
            task['operations'] == [PROFILES[task['N']['profile']][0]] and
            task['seconds'] == PROFILES[task['N']['profile']][1] and task['operation_budget'] == 1 and
            task['recovery_mode'] == 'attended' and task['E'] is None,
            'unsupported approved task scope')
        entry_pin = records.pin(base / f'run-approved-{namespace}.py')
        proposal_pin = records.pin(task_dir / 'proposal.json')
        proposal = records.read(checked_file(self.root, proposal_pin))
        require(proposal['task'] == task_pin and prepared['proposal'] == proposal_pin,
            'proposal differs')
        narrow_pin = records.pin(base / 'review/prepared-entry-review.json')
        narrow = records.read(checked_file(self.root, narrow_pin))
        require(narrow['schema'] == f's22plus-{namespace}-independent-prepared-entry-review-v1' and
            narrow['status'] == 'PASS_READY_H0_AND_UNEXECUTED_ENTRY' and narrow['findings'] == [] and
            narrow['entry_once_guards'] == GUARDS and narrow['approved_binding_preserved'] is True and
            narrow['prepared'] == prepared_pin and narrow['task'] == task_pin and
            narrow['proposal'] == proposal_pin and narrow['entry'] == entry_pin and
            narrow['source_snapshot'] == prepared['source_snapshot'] and
            narrow['public_binding'] == prepared['review'] == task['review'],
            'independent prepared-entry review does not match')
        checked_file(self.root, entry_pin)
        checked_file(self.root, prepared['source_snapshot'])
        core = records.read(checked_file(self.root, narrow['capability_review']))
        public = records.read(checked_file(self.root, task['review']))
        require(public['schema'] == 's22plus-native-session-v3-review' and
            public['verdict'] == 'PASS_GO' and public['scope'] == 'V3_REACHABLE_CAPABILITY' and
            public['findings'] == [] and task['runtime_scope'] == public['runtime_sources'],
            'capability binding differs')
        if task['N']['profile'] == 'debian-autoboot-v1':
            require(core.get('schema') == f's22plus-{namespace}-independent-capability-review-v1' and
                core.get('verdict') == 'PASS_GO' and core.get('findings') == [] and
                core.get('scope') == 'V3_REACHABLE_CAPABILITY' and
                core.get('candidate') == namespace and core.get('profile') == task['N']['profile'] and
                core.get('version') == task['N']['version'] and
                public['reviewer']['review'] == narrow['capability_review'], 'autoboot core review differs')
        else:
            require(core['status'] == 'PASS_GO' and core['findings'] == [], 'core review differs')
        previous_pin = narrow['actual_preceding_closed']
        previous = records.read(checked_file(self.root, previous_pin))
        previous_task = records.read(checked_file(self.root, previous['task']))
        require(previous['terminal_state'] == 'ANDROID_CLOSED_HEALTHY' and
            previous_task['target'] == task['target'] and previous_task['A'] == task['A'],
            'preceding closure target or original A differs')
        if current:
            for row in public['sources']:
                checked_file(self.root, row)
            for path, identity in public['runtime_sources'].items():
                require(not Path(path).is_absolute() and '..' not in Path(path).parts, 'invalid runtime path')
                checked_file(self.root, dict(path=str(self.root / path), **identity))
        approved = None
        if approval:
            approval_pin = records.pin(base / 'operator-approval.json')
            approved = records.read(checked_file(self.root, approval_pin))
            require(approved['task'] == task_pin and approved['entry'] == entry_pin and
                approved['preceding_closed'] == previous_pin and
                approved['selected_returned_approval'] == proposal['approval'] and
                type(approved['actual_user_text']) is str and approved['actual_user_text'].strip(),
                'actual returned operator approval does not match')
            approved = approval_pin
        return dict(base=base, directory=task_dir, task=task_pin, task_value=task,
            entry=entry_pin, review=narrow_pin, approval=approved,
            preceding_closed=previous_pin, namespace=namespace, operation=task['operations'][0])

    def dispatch_state(self, base, phase=DISPATCH):
        folder = base / phase
        intent_path = folder / 'intent.json'
        if not intent_path.exists():
            return dict(state='NOT_DISPATCHED')
        intent = records.read(intent_path)
        result_path = folder / 'result.json'
        result = None
        if result_path.exists():
            result = records.read(result_path)
            require(result['intent'] == records.pin(intent_path), 'dispatch result binding differs')
        spawned_path = folder / 'spawned.json'
        if spawned_path.exists():
            spawned = records.read(spawned_path)
            require(spawned['intent'] == records.pin(intent_path), 'spawn binding differs')
            if process_alive(spawned['process']):
                return dict(state='RUNNING', pid=spawned['process']['pid'])
        closed_path = Path(intent['task']['path']).parent / 'closed.json'
        if closed_path.exists():
            closed = records.read(closed_path)
            terminal = records.read(checked_file(self.root, closed['current_android_terminal']))
            if closed['task'] == intent['task'] and closed['terminal_state'] == 'ANDROID_CLOSED_HEALTHY' and \
                    terminal['terminal_state'] == 'ANDROID_CLOSED_HEALTHY' and terminal['research_closed'] is True:
                return dict(state='CLOSED_BY_ORIGINAL_OWNER', returncode=None)
        if folder.parent == base/READINESS and intent.get('schema')==d0.SCHEMA:
            settled=d0.settlement(self.root, folder, intent, process_identity)
            if not settled:
                return dict(state='DISPATCH_UNCERTAIN', returncode=None)
            if settled=='D0_NOT_STARTED' or result is None or result.get('state')=='SPAWN_ERROR':
                return dict(state=settled, returncode=None)
            require(result['state']=='PROCESS_EXITED' and result['process']==records.read(folder/'claim.json')['process'],
                    'D0 result identity mismatch')
        if result is not None:
            return dict(state=result['state'], returncode=result.get('returncode'),
                detail='Process exit is not device closure; this dispatch remains unresolved.')
        return dict(state='DISPATCH_UNCERTAIN', returncode=None,
            detail='Preserve intent and original journals; do not launch again.')

    def status(self, name):
        bound = self.bundle(name)
        base, directory = bound['base'], bound['directory']
        value = dict(namespace=bound['namespace'], operation=bound['operation'],
            task_sha256=bound['task']['sha256'], dispatch=self.dispatch_state(base),
            approval_record_present=(base / 'operator-approval.json').exists(),
            grant_opened=(directory / 'grant.json').exists(),
            closed=(directory / 'closed.json').exists(), terminal_state=None)
        if (base/REMOTE).exists():
            folder = base/REMOTE
            request = records.read(folder/'intent.json')
            require(request['task'] == bound['task'], 'request does not name this prepared task')
            if (folder/'result.json').is_file():
                result = records.read(folder/'result.json')
                require(result['intent'] == records.pin(folder/'intent.json'), 'request result binding differs')
                value['autonomous_request'] = {k:result[k] for k in ('state','run_id','error_type') if k in result}
            else:
                value['autonomous_request'] = dict(state='RUNNING' if process_alive(request['process']) else 'UNCERTAIN')
        value['continuations'] = {name: self.dispatch_state(base, phase)
            for name, (phase, _) in CONTINUATIONS.items()}
        terminal_paths = sorted(directory.glob('operation-*/terminal.json'))
        if terminal_paths:
            require(len(terminal_paths) == 1, 'multiple operation terminals')
            value['terminal_state'] = records.read(terminal_paths[0]).get('terminal_state')
        if bound['operation'] in ('mainline-ram','loader-android'):value['readiness']=self.readiness_status(bound)
        return value

    def readiness_status(self,bound):
        folder=bound['base']/READINESS
        attempts=sorted(folder.glob('attempt-*')) if folder.exists() else []
        require(len(attempts)<=10000,'readiness attempt inventory exceeded bound')
        if not attempts:return dict(state='NOT_REQUESTED')
        latest=attempts[-1];state=self.dispatch_state(bound['base'],str(latest.relative_to(bound['base'])))
        return dict(attempt=latest.name,**state)

    def check_readiness(self,name):
        """Only the named foreground D0; no approval record, grant or F1 entry."""
        with self.lock:
            bridge=self.bridge_check(self.root)
            require(bridge==self.bridge_identity,'bridge review changed before readiness')
            bound=self.bundle(name,current=True)
            require(bound['operation'] in ('mainline-ram','loader-android'),'no reviewed readiness profile for this task')
            base,directory=bound['base'],bound['directory']
            registry.require_no_f1_owner(self.root)
            require(not (directory/'grant.json').exists() and not list(directory.glob('operation-*')) and
                self.dispatch_state(base)['state']=='NOT_DISPATCHED','readiness cannot follow a grant or dispatch')
            for other in self.outputs.glob('*/'+DISPATCH+'/intent.json'):
                require(self.dispatch_state(other.parent.parent)['state']=='CLOSED_BY_ORIGINAL_OWNER',
                    'another F1 dispatch is active or unresolved')
            state=self.readiness_status(bound)
            if state['state'] not in ('NOT_REQUESTED','PROCESS_EXITED','D0_SETTLED','D0_NOT_STARTED'):
                return dict(dispatched=False,repeated_request=True,readiness=state)
            # A current completed D0 is reusable; neither observation nor its
            # host dispatch is repeated merely because the client asks again.
            from s22plus_mainline_task_v1 import validate_readiness
            rows=records.Journal(directory/'journal').rows()
            if rows and rows[-1]['event']=='readiness-complete':
                try:
                    validate_readiness(bound['task_value'],rows[-1]['data']['result'],bound['task'],fresh=True)
                except (ValueError,OSError,KeyError):pass
                else:return dict(dispatched=False,reused_readiness=rows[-1]['data']['result'],readiness=state)
            parent=direct_directory(base/READINESS,create=True)
            ordinal=len(list(parent.glob('attempt-*')))+1
            folder=direct_directory(parent/(f'attempt-{ordinal:05d}-'+uuid.uuid4().hex),create=True)
            argv=d0.command(self.root,directory/'task.json',folder.name)
            intent=records.publish(folder/'intent.json',dict(schema=d0.SCHEMA,
                task=bound['task'],bridge_review=bridge,host_boot=records.host_boot(),
                boottime_ns=records.clock(),command=argv,device_controls=0,partition_transfers=0))
            process=None
            try:
                with (folder/'launcher.log').open('xb') as output:
                    os.chmod(folder/'launcher.log',0o600)
                    process=subprocess.Popen(argv,cwd=self.root,stdin=subprocess.DEVNULL,stdout=output,
                        stderr=subprocess.STDOUT,close_fds=True,start_new_session=True)
                    identity=process_identity(process.pid)
                    require(identity is not None,'readiness spawn identity unavailable; preserve original attempt')
                    records.publish(folder/'spawned.json',dict(intent=intent,process=identity))
            except BaseException as error:
                try:
                    if not (folder/'spawned.json').exists():
                        d0.prevent_start(folder,intent)
                finally:
                    if process is not None:
                        process.wait()
                records.publish(folder/'result.json',dict(intent=intent,state='SPAWN_ERROR',
                    error_type=type(error).__name__,returncode=None))
                raise
            def finish():
                code=process.wait()
                records.publish(folder/'result.json',dict(intent=intent,state='PROCESS_EXITED',
                    process=identity,returncode=code,boottime_ns=records.clock()))
            try:
                threading.Thread(target=finish,daemon=False).start()
            except BaseException:
                process.wait()
                raise
            return dict(dispatched=True,readiness=self.readiness_status(bound))

    def start(self, name, *, attended_only=False):
        with self.lock:
            bridge = self.bridge_check(self.root)
            require(bridge == self.bridge_identity, 'bridge review changed; restart the worker before dispatch')
            bound = self.bundle(name, current=True, approval=True)
            if attended_only:
                require(bound['task_value']['recovery_mode'] == 'attended',
                        'use the dedicated automatic session request')
            base, directory = bound['base'], bound['directory']
            state = self.dispatch_state(base)
            if state['state'] != 'NOT_DISPATCHED':
                return dict(dispatched=False, repeated_request=True, **self.status(name))
            if bound['operation'] in ('mainline-ram','loader-android'):
                ready=self.readiness_status(bound)
                require(ready['state'] in ('NOT_REQUESTED','PROCESS_EXITED','D0_SETTLED','D0_NOT_STARTED'),
                    'readiness dispatcher is still active or uncertain')
                from s22plus_mainline_task_v1 import validate_readiness
                rows=records.Journal(directory/'journal').rows()
                require(rows and rows[-1]['event']=='readiness-complete',
                    'mainline preapproval readiness has not completed')
                validate_readiness(bound['task_value'],rows[-1]['data']['result'],bound['task'],fresh=True)
            registry.require_no_f1_owner(self.root)
            for attempt in self.outputs.glob('*/'+READINESS+'/attempt-*/intent.json'):
                other_base=attempt.parents[2]
                ready_state=self.dispatch_state(other_base,str(attempt.parent.relative_to(other_base)))
                require(ready_state['state'] in ('PROCESS_EXITED','CLOSED_BY_ORIGINAL_OWNER','D0_SETTLED','D0_NOT_STARTED'),
                    'a readiness dispatcher is active or uncertain')
            for other in self.outputs.glob('*/' + DISPATCH + '/intent.json'):
                require(self.dispatch_state(other.parent.parent)['state'] == 'CLOSED_BY_ORIGINAL_OWNER',
                    'another dispatch is running or unresolved')
            require(not (directory / 'grant.json').exists() and not list(directory.glob('operation-*')) and
                not (directory / 'grant-host-preflight').exists() and not (base / 'execute-1.log').exists(),
                'original attempt already exists; inspect its original owner')
            folder = direct_directory(base / DISPATCH, create=True)
            argv=['/usr/bin/python3',bound['entry']['path'],*bound.get('entry_args',[])]
            intent = records.publish(folder / 'intent.json', dict(schema='s22plus-terminal-dispatch-v1',
                task=bound['task'], entry=bound['entry'], approval=bound['approval'],
                entry_review=bound['review'], bridge_review=bridge,
                preceding_closed=bound['preceding_closed'], host_boot=records.host_boot(),
                boottime_ns=records.clock(), command=argv))
            try:
                with (folder / 'launcher.log').open('xb') as output:
                    os.chmod(folder / 'launcher.log', 0o600)
                    process = subprocess.Popen(argv,
                        cwd=self.root, stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT,
                        close_fds=True, start_new_session=True)
                    identity = process_identity(process.pid)
                    require(identity is not None, 'spawned process identity unavailable; dispatch remains consumed')
                    records.publish(folder / 'spawned.json', dict(intent=intent, process=identity))
            except BaseException as error:
                records.publish(folder / 'result.json', dict(intent=intent, state='SPAWN_ERROR',
                    error_type=type(error).__name__, error=str(error), returncode=None))
                raise
            def finish():
                result = process.wait()
                records.publish(folder / 'result.json', dict(intent=intent, state='PROCESS_EXITED',
                    process=identity, returncode=result, boottime_ns=records.clock()))
            threading.Thread(target=finish, daemon=False).start()
            start_link02_observer(self.root, bound, intent)
            return dict(dispatched=True, repeated_request=False, **self.status(name))

    def finished_dispatch(self, base, phase, task):
        folder = base / phase
        intent_pin = records.pin(folder / 'intent.json')
        intent = records.read(folder / 'intent.json')
        result = records.read(folder / 'result.json')
        require(intent['task'] == task and intent['host_boot'] == records.host_boot() and
            result['intent'] == intent_pin and result['state'] == 'PROCESS_EXITED' and
            type(result['returncode']) is int, 'original dispatch is unresolved')
        spawned = records.read(folder / 'spawned.json')
        require(spawned['intent'] == intent_pin and result['process'] == spawned['process'] and
            not process_alive(spawned['process']), 'original dispatch is still running or differs')
        return intent_pin

    def continuation_binding(self, bound, tool):
        """Read the existing owner and raw evidence; never create a grant or operation."""
        from s22plus_native_task_v3 import validate_grant
        from s22plus_native_session_v3 import Session, Step
        from s22plus_native_adapter_v3 import Adapter
        from s22plus_native_session_v3 import operation_steps
        base, directory = bound['base'], bound['directory']
        require(bound['operation'] in ('debian-autoboot','mainline-ram') or
            bound['operation']=='loader-android' and tool in ('recover_approved_task','resume_approved_health'),
            'unselected continuation operation')
        require(not (directory / 'closed.json').exists(), 'task is already closed')
        operation = directory / 'operation-0001'
        require(list(directory.glob('operation-*')) == [operation] and
            not (operation / 'terminal.json').exists() and not (operation / 'unused.json').exists(),
            'operation is missing, ambiguous or terminal')
        original = self.finished_dispatch(base, DISPATCH, bound['task'])
        start = records.read(checked_file(self.root, original))
        require(start['entry'] == bound['entry'] and start['approval'] == bound['approval'] and
            start['entry_review'] == bound['review'], 'original dispatch binding differs')
        for phase, _ in CONTINUATIONS.values():
            if (base / phase / 'intent.json').exists():
                self.finished_dispatch(base, phase, bound['task'])
        session = Session(self.root, operation, Adapter(self.root, operation))
        request = session.request
        grant_pin = records.pin(directory / 'grant.json')
        require(request['task'] == bound['task'] and request['grant'] == grant_pin and
            request['operation'] == bound['operation'] and request['N'] == bound['task_value']['N'] and
            request['A'] == bound['task_value']['A'] and request['E'] is None and
            request['reentry'] is False and request['hud'] is False and request['usb_reconnect'] is False,
            'original operation scope differs')
        validate_grant(bound['task_value'], session.grant, directory / 'grant.json')
        health_only = tool == 'resume_approved_health'
        stopped_recovery = tool == 'recover_approved_task'
        session.check(recovery=health_only or stopped_recovery)
        require(session.consumed() is not None, 'operation has no original consumption')
        registry.require_f1_owner(self.root, operation, session.binding)
        rows = session.rows()
        evidence = dict(original_dispatch=original, task=bound['task'], grant=grant_pin,
            operation=records.pin(operation / 'operation.json'), approval=bound['approval'],
            journal_tail=records.pin(session.journal.directory / f'{len(rows)-1:04d}.json'))
        android = [row for row in rows if row['event'] == 'effect-intent' and
            row['data']['action'] == 'transfer' and row['data']['role'] == 'A']
        reconcile_loader_stop=(stopped_recovery and bound['operation']=='loader-android' and
            not any(row['event']=='stopped' for row in rows))
        if stopped_recovery:
            require((any(row['event'] == 'stopped' for row in rows) or bound['operation']=='mainline-ram' or
                     reconcile_loader_stop) and session.has_recovery_basis(),
                'recovery requires the stopped original effect owner')
            require(not (base / CONTINUATIONS['resume_approved_health'][0] / 'intent.json').exists(),
                'health continuation already consumed the remaining recovery path')
        if health_only or (stopped_recovery and android):
            require(len(android) == 1 and android[0]['data']['step'] in ('install-android', 'recover-android'),
                'health continuation requires one exact original-A intent')
            # This raw consumer raises on uncertainty. The original recover CLI
            # also follows its existing-A branch and has no second-transfer path.
            step = Step(android[0]['data']['step'], 'transfer', 'A')
            proof = session.adapter.recover_transfer_result(step, request)
            require(proof['completed'] is True, 'original-A completion is unproved')
            evidence['android_transfer'] = proof
            evidence['remaining_health_only'] = True
        elif stopped_recovery:
            require(not any((operation / name).exists() for name in
                ('install-android.json', 'recover-android.json', 'android-final.json', 'recovery-health.json')),
                'Android result without a unique original intent')
            if bound['operation']=='mainline-ram':
                from s22plus_mainline_attach_v1 import close_for_recovery
                require(close_for_recovery(operation),
                        'resolve the issued attach cue before original-A recovery')
            evidence['remaining_health_only'] = False
        else:
            require(not android and not any(row['event'] == 'stopped' for row in rows),
                'normal continuation is stopped or already returning')
            plan = operation_steps(request)
            require(not any(row['event'] in ('step-start', 'step-complete', 'effect-intent') and
                row['data'].get('step') in ('install-android', 'android-final', 'recovery-health')
                for row in rows) and not any((operation / (step.name + '.json')).exists()
                for step in plan[-2:]), 'Android return has already started')
            for step in plan[:-2]:
                completed = [row for row in rows if row['event'] == 'step-complete' and
                    row['data']['step'] == step.name]
                require(len(completed) == 1 and completed[0]['data']['result'] ==
                    records.pin(operation / (step.name + '.json')), 'preceding step is incomplete')
                session.adapter.validate_result(step,
                    records.read(checked_file(self.root, completed[0]['data']['result'])), request)
            mainline=bound['operation']=='mainline-ram'
            ready_pin = records.pin(operation / ('mainline-return-ready.json' if mainline else 'debian-return-ready.json'))
            ready = records.read(checked_file(self.root, ready_pin))
            require(ready['operation'] == evidence['operation'] and
                ready['observation' if mainline else 'shutdown'] == records.pin(operation / ('mainline-evidence.json' if mainline else 'debian-shutdown.json')) and
                type(ready['requested_ns']) is int and type(ready['deadline_ns']) is int and
                ready['deadline_ns'] == min(session.grant['deadline_ns'], ready['requested_ns'] + 600_000_000_000) and
                session.grant['opened_ns'] <= ready['requested_ns'] <= records.clock() < ready['deadline_ns'],
                'physical return request differs or expired')
            evidence['return_ready'] = ready_pin
        if reconcile_loader_stop:
            # continue_task holds the target lease. All original ownership,
            # settled-launcher and existing-A raw checks above already passed.
            # Record the observed interruption; never fabricate old success or
            # backdate a stop. Missing/uncertain launcher results cannot reach it.
            session.journal.append('stopped',error_type='SettledLauncherInterruption',
                error_message='Original loader entry exited without publishing a stop; H0 reconciliation only.',
                effect_intended=session.has_effect(),original_dispatch=original,
                launcher_result=records.pin(base/DISPATCH/'result.json'),
                launcher_spawn=records.pin(base/DISPATCH/'spawned.json'),
                preceding_journal_tail=evidence['journal_tail'])
            evidence['journal_tail']=records.pin(session.journal.directory/f'{len(session.rows())-1:04d}.json')
            evidence['stop_reconciliation']=evidence['journal_tail']
        return operation, evidence

    def continue_task(self, name, tool, *, attended_only=False):
        phase, command = CONTINUATIONS[tool]
        with self.lock:
            bridge = self.bridge_check(self.root)
            require(bridge == self.bridge_identity, 'bridge review changed; restart the worker before dispatch')
            bound = self.bundle(name, current=True, approval=True,recovery=tool in ('recover_approved_task','resume_approved_health'))
            if attended_only:
                require(bound['task_value']['recovery_mode'] == 'attended',
                        'automatic owners require the original attended cycle recovery route')
            base = bound['base']
            if self.dispatch_state(base, phase)['state'] != 'NOT_DISPATCHED':
                return dict(dispatched=False, repeated_request=True, **self.status(name))
            with registry.target_session_lease(self.root):
                operation, evidence = self.continuation_binding(bound, tool)
                argv = ['/usr/bin/python3', str(self.root / 'workspace/public/src/scripts/revalidation/s22plus_native_task_v3.py'),
                    '--root', str(self.root), command, str(operation), '--attended']
                folder = direct_directory(base / phase, create=True)
                intent = records.publish(folder / 'intent.json', dict(schema='s22plus-terminal-continuation-v1',
                    tool=tool, **evidence, bridge_review=bridge, host_boot=records.host_boot(),
                    boottime_ns=records.clock(), command=argv))
            # The original CLI takes the same target lease and rechecks its
            # durable owner/journal before any action. A manual CLI racing this
            # boundary cannot turn an existing transfer intent into a replay.
            try:
                with (folder / 'launcher.log').open('xb') as output:
                    os.chmod(folder / 'launcher.log', 0o600)
                    process = subprocess.Popen(argv, cwd=self.root, stdin=subprocess.DEVNULL,
                        stdout=output, stderr=subprocess.STDOUT, close_fds=True, start_new_session=True)
                    identity = process_identity(process.pid)
                    require(identity is not None, 'continuation process identity unavailable; dispatch remains consumed')
                    records.publish(folder / 'spawned.json', dict(intent=intent, process=identity))
            except BaseException as error:
                records.publish(folder / 'result.json', dict(intent=intent, state='SPAWN_ERROR',
                    error_type=type(error).__name__, error=str(error), returncode=None))
                raise
            def finish():
                result = process.wait()
                records.publish(folder / 'result.json', dict(intent=intent, state='PROCESS_EXITED',
                    process=identity, returncode=result, boottime_ns=records.clock()))
            threading.Thread(target=finish, daemon=False).start()
            return dict(dispatched=True, repeated_request=False, **self.status(name))

    def log(self, name, stream='launcher', count=8192):
        bound = self.bundle(name)
        paths = {'launcher': DISPATCH + '/launcher.log', 'execution': 'execute-1.log',
            'continuation': CONTINUATIONS['continue_approved_task'][0] + '/launcher.log',
            'recovery': CONTINUATIONS['recover_approved_task'][0] + '/launcher.log',
            'health': CONTINUATIONS['resume_approved_health'][0] + '/launcher.log'}
        if bound['operation'] in ('mainline-ram','loader-android'):
            latest=self.readiness_status(bound)
            if 'attempt' in latest:paths['readiness']=READINESS+'/'+latest['attempt']+'/launcher.log'
        require(stream in paths and type(count) is int and 1 <= count <= MAX_LOG,
            'invalid log selection or byte limit')
        path = bound['base'] / paths[stream]
        if not path.exists():
            return dict(exists=False, stream=stream, text='')
        require(path.resolve(strict=True) == path, 'indirect log')
        before = path.lstat()
        require(stat.S_ISREG(before.st_mode) and before.st_uid == UID and before.st_nlink == 1,
            'invalid log path')
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW | os.O_CLOEXEC)
        try:
            info = os.fstat(fd)
            require(stat.S_ISREG(info.st_mode) and info.st_uid == UID and info.st_nlink == 1, 'invalid log file')
            start = max(0, info.st_size - count)
            data = os.pread(fd, count, start)
        finally:
            os.close(fd)
        return dict(exists=True, stream=stream, observed_size=info.st_size, offset=start,
            returned_bytes=len(data), text=data.decode('utf-8', errors='replace'))

    def submit_autonomous(self, arguments):
        import s22plus_autonomous_cycle_v1 as cycle
        name = remote_inputs(arguments)
        cycle.require_ordinary_terminal()
        base = Path(name)
        require(base.parent == self.outputs and base.resolve(strict=True) == base, 'indirect autonomous owner')
        request = dict(arguments)
        folder = base/REMOTE
        with self.lock:
            require(not folder.exists(), 'autonomous request already recorded, inspect task_status')
            for other in self.outputs.glob('*/'+REMOTE+'/intent.json'):
                finished = other.parent/'result.json'
                if finished.exists():
                    require(records.read(finished)['intent'] == records.pin(other), 'other request result differs')
                    continue
                # A cut can leave the outer result missing after original-owner closure.
                # The original request stays consumed even after healthy resolution.
                prior_base = other.parents[1]
                prior = records.read(other)
                require(prior_base != base and prior.get('schema') == 's22plus-terminal-autonomous-v1' and
                        prior['task'] == records.pin(prior_base/'task-1/task.json') and
                        prior['task'] == prior['pins']['task'] and prior['process'] is not None and
                        not process_alive(prior['process']) and
                        self.dispatch_state(prior_base, REMOTE)['state'] == 'CLOSED_BY_ORIGINAL_OWNER',
                        'another autonomous request is running or uncertain')
            job = cycle.Cycle(self.root)
            job.session_contract()
            cycle.w3_qualified(self.root)
            pins = remote_binding(self, job, request)
            identity = process_identity(os.getpid())
            require(identity is not None, 'cannot establish original result owner')
            direct_directory(folder, create=True)
            intent = records.publish(folder/'intent.json', dict(schema='s22plus-terminal-autonomous-v1',
                task=pins['task'], request=request, pins=pins, bridge_review=self.bridge_identity,
                process=identity, boottime_ns=records.clock()))
            records.publish(folder/'spawned.json', dict(intent=intent, process=identity))

        def finish():
            try:
                run_id = remote_run(self, request, pins, intent)
                result = dict(state='CLOSED_HEALTHY', run_id=run_id)
            except Exception as error:
                # Never retry, take a new lease, or clear an open effect on failure.
                result = dict(state='STOPPED', error_type=type(error).__name__, detail=str(error)[:512])
            records.publish(folder/'result.json', dict(intent=intent, boottime_ns=records.clock(), **result))

        owner = threading.Thread(target=finish, daemon=False)
        owner.start()
        self.autonomous_owner = owner
        return dict(accepted=True, task_sha256=request['task_sha256'], intent_sha256=intent['sha256'])

    def call(self, name, arguments):
        require(type(arguments) is dict, 'arguments must be an object')
        if name == 'bridge_status':
            require(not arguments, 'bridge_status takes no arguments')
            return dict(worker_connected=True, uid=os.getuid(), euid=os.geteuid(),
                no_new_privileges=nnp(), root=str(self.root), device_authority=False,
                bridge_review=self.bridge_identity)
        if name == 'run_autonomous_candidate':
            return self.submit_autonomous(arguments)
        allowed = {'preparation_directory'} | ({'stream', 'bytes'} if name == 'task_log' else set())
        require(name in ('task_status', 'start_approved_task', 'task_log', 'check_task_readiness', *CONTINUATIONS) and
            set(arguments) <= allowed and 'preparation_directory' in arguments, 'unsupported tool or arguments')
        directory = arguments['preparation_directory']
        if name == 'task_status':
            return self.status(directory)
        if name == 'check_task_readiness':return self.check_readiness(directory)
        if name == 'start_approved_task':
            return self.start(directory, attended_only=True)
        if name in CONTINUATIONS:
            return self.continue_task(directory, name, attended_only=True)
        return self.log(directory, arguments.get('stream', 'launcher'), arguments.get('bytes', 8192))


def main():
    require(os.getuid() == os.geteuid() == UID and nnp() == 0,
        'backend must inherit the ordinary-terminal worker identity')
    _serve_request()


def _serve_request():
    controller = None
    try:
        line = sys.stdin.buffer.readline(MAX_REQUEST + 1)
        require(0 < len(line) <= MAX_REQUEST and line.endswith(b'\n'), 'backend request framing differs')
        request = decode(line)
        require(type(request) is dict and set(request) == {'tool', 'arguments', 'review'},
            'backend request fields differ')
        selected = request['review']
        controller = Controller(ROOT, bridge_check=lambda root: verify_bridge(root, expected=selected))
        value = controller.call(request['tool'], request['arguments'])
        response = dict(ok=True, value=value, backend_review=controller.bridge_identity)
    except Exception as error:
        response = dict(ok=False, error=type(error).__name__ + ': ' + str(error))
    try:
        sys.stdout.buffer.write(records.canonical(response))
        sys.stdout.buffer.flush()
    except (BrokenPipeError, OSError):
        # Loss of the RPC client never cancels or retries a dispatched entry.
        pass
    finally:
        try: sys.stdout.close()
        except (BrokenPipeError, OSError): pass
        # A cycle still needs lazy imports and child waiters after the RPC reply.
        # Joining during interpreter shutdown would already be too late for both.
        if controller is not None and controller.autonomous_owner is not None:
            controller.autonomous_owner.join()


if __name__ == '__main__': main()
