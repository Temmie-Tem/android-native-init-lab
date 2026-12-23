"""One attended mainline RAM/USB candidate, using the existing V3 owner."""
import argparse
import os
from pathlib import Path
import re
import shutil
import socket
import uuid

import consumed_candidate_registry_v1 as registry
import s22plus_mainline_profile_v1 as profile
import s22plus_mainline_access_v1 as access
import s22plus_native_target_io_v3 as target
import s22plus_native_task_v3 as tasks
from s22plus_native_records_v3 import SCHEMA,Journal,canonical,clock,digest,host_boot,pin,private_path,publish,read,read_bytes,require,verify

# Selected mainline/Android/transport branches only. The shared modules also
# contain vendor-native operations which this exact task cannot select.
MODULES=('s22plus_mainline_task_v1','s22plus_mainline_profile_v1','s22plus_mainline_access_v1',
    's22plus_mainline_ufs_image_v1','s22plus_mainline_ufs_access_v1','s22plus_mainline_auto_recovery_v1',
    's22plus_mainline_download_access_v1','s22plus_mainline_attach_v1',
    's22plus_mainline_retention_v1',
    's22plus_native_android_storage_v1',
    's22plus_mainline_session_v1','s22plus_native_task_v3','s22plus_native_session_v3',
    's22plus_native_adapter_v3','s22plus_native_qualification_v1','s22plus_native_records_v3','s22plus_native_target_io_v3',
    's22plus_native_host_v3','s22plus_native_host_census_v1','s22plus_debian_handoff_session_v1',
    's22plus_boot_only_f1_transport','s22plus_boot_verify','s22plus_boot_only_live_core',
    's22plus_odin_transition_core','s22plus_odin_usbfs_identity','s22plus_fyg8_p324_typec_lane_binding',
    'consumed_candidate_registry_v1','device_action_raw_capture_v1','device_action_read_dependencies_v1')


# Eager dependencies of the shared coordinator and Adapter are part of the
# loader and ordinary SCM review subjects even if another profile owns them.
REVIEW_SHARED_IMPORTS = (
    's22plus_debian_access_v1',
    's22plus_debian_apt_v1',
    's22plus_debian_autoboot_minimal_v1',
    's22plus_debian_autoboot_phase_v1',
    's22plus_debian_autoboot_profile_v1',
    's22plus_debian_cron_config_v1',
    's22plus_debian_cron_v1',
    's22plus_debian_download_v1',
    's22plus_debian_early_profile_v1',
    's22plus_debian_early_protocol_v1',
    's22plus_debian_evidence_v1',
    's22plus_debian_handoff_profile_v1',
    's22plus_debian_handoff_protocol_v1',
    's22plus_debian_integrated_profile_v1',
    's22plus_debian_integrated_protocol_v1',
    's22plus_debian_package_v1',
    's22plus_debian_profile_v1',
    's22plus_debian_reboot_v1',
    's22plus_debian_usb_observation_v1',
    's22plus_fyg8_p363_return_spec',
    's22plus_local_display_observer_v1',
    's22plus_native_baseline_health_v1',
    's22plus_native_baseline_observer_v1',
    's22plus_native_baseline_protocol_v1',
    's22plus_native_baseline_resident_v2',
    's22plus_native_console_observer_v1',
    's22plus_native_evidence_profile_v1',
    's22plus_native_ext4_profile_v1',
    's22plus_native_ext4_source_v1',
    's22plus_native_gpt_profile_v1',
    's22plus_native_journal_recovery_profile_v1',
    's22plus_native_log_profile_v1',
    's22plus_native_log_protocol_v1',
    's22plus_native_observation_v3',
    's22plus_native_output_drain_source_v1',
    's22plus_native_preflight_profile_v1',
    's22plus_native_reconnect_source_v1',
    's22plus_native_resident_observer_v1',
    's22plus_native_resident_protocol_v1',
    's22plus_native_resident_source_v1',
    's22plus_native_root_inspect_profile_v1',
    's22plus_native_root_inspect_session_v1',
    's22plus_native_source_v1',
    's22plus_native_staged_preflight_profile_v1',
    's22plus_native_storage_census_v1',
    's22plus_native_thermal_observer_v1',
    's22plus_native_thermal_observer_v2',
    's22plus_native_thermal_observer_v3',
    's22plus_native_thermal_source_v1',
    's22plus_native_thermal_source_v2',
    's22plus_native_thermal_source_v3',
    's22plus_native_ufs_source_v1',
    's22plus_native_userspace_probe_profile_v1',
    's22plus_native_wire_v3',
    's22plus_root_console_v1',
    's22plus_switch_root_profile_v1',
    's22plus_switch_root_protocol_v1',
)

LOADER_BUILD_IMPORTS = (
    'workspace/public/src/scripts/revalidation/build_s22plus_direct_p3_boot.py',
    'workspace/public/src/scripts/revalidation/build_s22plus_fyg8_r4w1b_candidate.py',
    'workspace/public/src/scripts/revalidation/build_s22plus_fyg8_r4w1c_watchdog_carrier.py',
    'workspace/public/src/scripts/revalidation/build_s22plus_inplace_m23_dts_exact_qmp_park.py',
    'workspace/public/src/scripts/revalidation/build_s22plus_inplace_m4t1_magiskboot.py',
    'workspace/public/src/scripts/revalidation/build_s22plus_m31b_wdt_managed_park.py',
    'workspace/public/src/scripts/revalidation/build_s22plus_marker_m31_boot.py',
    'workspace/public/src/scripts/revalidation/build_s22plus_ramoops_dtbo_enable.py',
    'workspace/public/src/scripts/revalidation/s22plus_boot_slice.py',
    'workspace/public/src/scripts/revalidation/s22plus_fyg8_p286_boot_only_packager.py',
)

IMAGE_V2 = 's22plus-mainline-ufs-image-v2'
CAPABILITY_SCHEMA = 's22plus-mainline-ufs-capability-v2'
CAPABILITY_SCOPE = 'S22PLUS_LATE_UFS_KEY_ONLY_V2'
CAPABILITY_POLICY = 'docs/operations/S22PLUS_MAINLINE_UFS_CAPABILITY_V2.md'
# UFS V13 with the MAX77705 route write: the same V2 capability machinery with
# its own scope, the I2C Image/SE5 DT and the composed observer. No attach cue.
ROUTE_CAPABILITY_SCOPE = 'S22PLUS_LATE_UFS_ROUTE_V1'
ROUTE_CAPABILITY_POLICY = 'docs/operations/S22PLUS_MAINLINE_UFS_ROUTE_V1.md'
ROUTE_GUEST_SOURCES = ('workspace/public/src/mainline/s22plus_canary_h0/max77705-usb-route.h',)
ROUTE_SOURCES = (ROUTE_CAPABILITY_POLICY, *ROUTE_GUEST_SOURCES)
LOADER_CUE_REVIEW = 'workspace/public/src/device-action/bindings/s22plus_loader_android_timing_v3_cue_v23_review.json'
ANDROID_STORAGE_SOURCE = 'workspace/public/src/scripts/revalidation/s22plus_native_android_storage_v1.py'
# Historical policies do not authorize v2. The common/target boundaries remain
# pinned, and adoption of the shared policy is separately checked at live use.
V2_RETIRED = {
    'docs/operations/S22PLUS_MAINLINE_UFS_LINK' + suffix + '.md' for suffix in
    ('_V1', '_FOLLOWUP_V1', '_CUE_REFRESH_V1', '_TIMED_ATTACH_V1',
     '_USB_ADMISSION_V1', '_BCM_ALIAS_V1')}
V2_BUILD = tuple('workspace/public/src/mainline/s22plus_ufs_link_h0/'+name for name in
    ('build_evidence.py', 'build_module.py', 'cold_phy_tables.py', 'late_overlay.py', 'late_rails.py',
     'link_initramfs.py', 'report_modes.py', 'link_wire.py', 'dwell.h', 'link-runtime.h', 'link-report.h', 'recovery.h', 'g0q_stage.c',
     'waipio_hci.c', 'waipio_hci.h', 'waipio_phy.c', 'waipio_phy.h', 'usb-admission.h', 'reset-pin.h',
     # The witness-floor pairing decision (shared V2 admission) and its rendered kernel input.
     'boot_floor.py', 'transport/authority.inc.c')) + tuple(
    'workspace/public/src/mainline/s22plus_canary_h0/'+name for name in
    ('init.c', 'protocol.h', 'download-return.h', 'build_loader.py', 'package_loader.py',
     'qualify_loader.py', 'loader_entry_vm.py', 'uniloader-g0q-entry.patch', 'sources.json')) + (
    'workspace/public/src/scripts/revalidation/s22plus_mainline_ufs_candidate_v2.py',
    'workspace/public/src/native-init/s22plus_fyg8_max77705_result_parser.inc.c',
    'workspace/public/src/scripts/revalidation/s22plus_fyg8_p286_boot_only_packager.py',
    'workspace/public/src/scripts/revalidation/build_s22plus_fyg8_r4w1c_watchdog_carrier.py')


def candidate_v2(image):
    return image is not None and image.get('schema') == IMAGE_V2


# The UFS host decoder (link_wire.py, report_modes.py) and the candidate validator are
# bound only by the UFS capability closure above, never by the other mainline or
# gateway review receipts, so a new report version re-reviews only that capability.
# The storage stage (report V14 and later); pinned only for such a capability, so
# earlier capabilities keep their exact source and recovery closure.
STORAGE_SOURCES = tuple('workspace/public/src/mainline/s22plus_ufs_link_h0/'+name for name in
    ('ufs_storage.c', 'ufs_storage.h'))
# From report V17 only (the write stage): the fixed phase 2c rooted-Android block
# read after a V17 series step, and the series rules it binds to. V14-V16
# capabilities keep their exact source and recovery closure.
WRITE_SOURCES = ('workspace/public/src/scripts/revalidation/s22plus_mainline_ufs_android_block_v1.py',
                 'workspace/public/src/scripts/revalidation/s22plus_mainline_series_v1.py')


def ufs_storage(image):
    """Metadata only: the bound capability fixes report version 14 or later."""
    if not (candidate_v2(image) and 'capability' in image):
        return False
    fixed = read(verify(image['capability'])).get('fixed')
    version = fixed.get('report_version') if type(fixed) is dict else None
    return type(version) is int and version >= 14


# Report V18 and later are the upstream-driver handover (step 4b): read-only, never a
# phase 2b write, never a series step and never a phase 2c predecessor.
UPSTREAM_HANDOVER_VERSION = 18
# The V18 module's sources; its component receipt must carry exactly these digests, and the
# closure check keeps them unchanged before start. Pinned only for a V18 capability.
HANDOVER_SOURCES = tuple('workspace/public/src/mainline/s22plus_ufs_upstream_h0/'+name for name in
    ('g0q_handover.c', 'g0q_ufs_gate.h', 'gate_render.py', 'phy_render.py', 'combine_render.py',
     'upstream_overlay.py', 'handover_build.py'))
# Report V19 (step 4c) is the same composite with the read-only native_data mount: one more source.
NATIVE_MOUNT_VERSION = 19
NATIVE_MOUNT_SOURCES = ('workspace/public/src/mainline/s22plus_ufs_upstream_h0/g0q_native_mount.h',)


ROOT_CENSUS_VERSIONS = (21, 22)
ROOT_CENSUS_SOURCES = tuple('workspace/public/src/mainline/s22plus_ufs_upstream_h0/'+name
                            for name in ('g0q_root_census.h', 'root_census_table.py'))
ROOT_CENSUS_DECODER = 'workspace/public/src/mainline/s22plus_ufs_link_h0/root_census_bounds.py'


RO_PID1_CANDIDATE_SOURCES = (
    'workspace/public/src/scripts/revalidation/s22plus_mainline_ro_pid1_v1.py',
    'workspace/public/src/mainline/s22plus_ufs_link_h0/link_wire.py',
    'workspace/public/src/mainline/s22plus_ufs_link_h0/report_modes.py',
    ROOT_CENSUS_DECODER,
    'workspace/public/src/mainline/s22plus_root_handoff_h0/host_intake.py',
    'workspace/public/src/mainline/s22plus_root_handoff_h0/post_wire.py',
)


def root_census(image):
    return ufs_storage(image) and read(verify(image['capability']))['fixed']['report_version'] in ROOT_CENSUS_VERSIONS


def handover_sources(version):
    """The composite's reviewed sources for one handover report version (V18 or V19)."""
    return (HANDOVER_SOURCES + (NATIVE_MOUNT_SOURCES if version >= NATIVE_MOUNT_VERSION else ()) +
            (ROOT_CENSUS_SOURCES if version in ROOT_CENSUS_VERSIONS else ()))


def ufs_write(image):
    """Metadata only: a storage capability fixing a write-stage report version (V17)."""
    if not ufs_storage(image):
        return False
    version = read(verify(image['capability']))['fixed']['report_version']
    return type(version) is int and 17 <= version < UPSTREAM_HANDOVER_VERSION


def ufs_handover(image):
    """Metadata only: a storage capability fixing the upstream-handover report (V18 or later)."""
    if not ufs_storage(image):
        return False
    version = read(verify(image['capability']))['fixed']['report_version']
    return type(version) is int and version >= UPSTREAM_HANDOVER_VERSION


def ufs_native_mount(image):
    """Metadata only: a storage capability fixing the read-only native_data mount report (V19)."""
    if not ufs_storage(image):
        return False
    version = read(verify(image['capability']))['fixed']['report_version']
    return type(version) is int and version >= NATIVE_MOUNT_VERSION


NATIVE_WRITE_VERSION = 20


def ufs_native_write(image):
    """Metadata only: a storage capability fixing the range-gated read-write mount report (V20, step 4d).
    Same sources as V19; never a phase 2b write, series step or phase 2c predecessor."""
    if not ufs_storage(image):
        return False
    version = read(verify(image['capability']))['fixed']['report_version']
    return type(version) is int and version == NATIVE_WRITE_VERSION


def ufs_route(image):
    """Metadata only: the bound capability names the route scope."""
    return (candidate_v2(image) and 'capability' in image and
            read(verify(image['capability']))['scope'] == ROUTE_CAPABILITY_SCOPE)


RECOVERY_MODES = ('attended', 'automatic')
SESSION_HEADING = b'### Autonomous S22+ research session V1'


def session_image(image):
    from s22plus_mainline_m4_v1 import SESSION_SCHEMA
    return type(image) is dict and image.get('schema') == SESSION_SCHEMA


def v2_mode(root, task):
    from s22plus_mainline_m4_v1 import v2_wire_release, check_v2_mode
    if not profile.watchdog_image(task['N']):
        return None
    study = v2_wire_release(task['N'])
    if study is not None:
        automatic = session_image(task['N'])
        require((automatic or task['N']['schema'] == study.schema) and
                automatic == (task['recovery_mode'] == 'automatic'), 'wrong V2 owner mode')
        check_v2_mode(root, study, automatic)
    return study


def needs_properties(task):
    from s22plus_mainline_m4_v1 import V2_ATTENDED
    return task.get('recovery_mode') == 'automatic' or any(
        task.get('N', {}).get('schema') == v.schema for v in V2_ATTENDED)


def session_precondition(task, properties):
    """Apply the same study-specific limit at readiness and final preflight."""
    from s22plus_v2_attended_registry import SOAK_SCHEMA, BV2_SCHEMA
    return (target.session_precondition(properties) and
            (task['N'].get('schema') not in (SOAK_SCHEMA, BV2_SCHEMA) or 0 <= properties['battery_temp_decic'] < 450))


def session_authority(root):
    """A live session effect needs the adopted contract heading, the closed W3 qualification and a valid session grant."""
    import s22plus_autonomous_cycle_v1 as cycle
    return cycle.session_authority(root)


def task_seconds(image, selected):
    if profile.m4_image(image):
        from s22plus_mainline_m4_v1 import PC_TEN, PC_THIRTY, PC_HOUR, WATCHDOG_SECONDS, watchdog_image
        if watchdog_image(image):
            from s22plus_mainline_m4_v1 import SOAK, release
            from s22plus_v2_attended_registry import SOAK_GRANT, BV2_GRANT, BV2_SCHEMA
            if any(image.get('schema')==v.schema for v in SOAK.values()) and release(image) in SOAK.values():
                return BV2_GRANT if image['schema']==BV2_SCHEMA else SOAK_GRANT
            return WATCHDOG_SECONDS
        if image.get('schema')==PC_HOUR.schema:
            return 5100
        if image.get('schema')==PC_THIRTY.schema:
            return 3300
        if image.get('schema')==PC_TEN.schema:
            return 2100
    return selected.SECONDS


def selected_profile(image):
    if image.get('profile')==profile.PROFILE:return profile
    if image.get('profile')=='loader-android-v1':
        import s22plus_loader_android_profile_v1 as selected
        return selected
    require(False,'unselected mainline-project comparison profile')


def source_paths(root,selected=profile,*,image=None,ordinary_cue=False,route=None,storage=None,write=None,handover=None,
                 native_mount=None,census=None,recovery=False):
    root=Path(root)
    paths=['workspace/public/src/scripts/revalidation/'+name+'.py' for name in MODULES]
    paths+=['workspace/public/src/scripts/analysis/s22plus_fyg8_p319_max77705_irq_dt_audit.py','AGENTS.md',tasks.DETAILS,tasks.TARGET_CONTRACT,profile.POLICY,tasks.PROFILE,
        'docs/operations/S22PLUS_MAINLINE_UFS_LINK_V1.md',
        'docs/operations/S22PLUS_MAINLINE_UFS_LINK_FOLLOWUP_V1.md',
        'docs/operations/S22PLUS_MAINLINE_UFS_LINK_CUE_REFRESH_V1.md',
        'docs/operations/S22PLUS_MAINLINE_UFS_LINK_TIMED_ATTACH_V1.md',
        'docs/operations/S22PLUS_MAINLINE_UFS_LINK_USB_ADMISSION_V1.md',
        'docs/operations/S22PLUS_MAINLINE_UFS_LINK_BCM_ALIAS_V1.md',
        'workspace/public/src/scripts/host_tools/s22plus_mainline_attach_cue_v1.py',
        'docs/operations/DEVICE_ACTION_PROCESS_V2.md','docs/operations/DEVICE_ACTION_RISK_TIERS.md',
        'workspace/public/src/mainline/s22plus_canary_h0/verify.py',
        'workspace/public/src/mainline/s22plus_canary_h0/debian_ram.py',
        'workspace/public/src/mainline/s22plus_canary_h0/ssh_ram.py',
        'workspace/public/src/mainline/s22plus_canary_h0/download_ram.py',
        'workspace/public/src/mainline/s22plus_canary_h0/service_ram.py',
        'workspace/public/src/mainline/s22plus_canary_h0/download_vm.py',
        'workspace/public/src/mainline/s22plus_canary_h0/prepare.py',
        'workspace/public/src/mainline/s22plus_canary_h0/retained_marker.py',
        'workspace/public/src/mainline/s22plus_canary_h0/retained_trace.py',
        'workspace/public/src/mainline/s22plus_canary_h0/retained_probe.py',
        'workspace/public/src/mainline/s22plus_canary_h0/retained_probe_v10.py',
        'workspace/public/src/scripts/analysis/s22plus_native_artifact_v3_h0.py',
        'workspace/public/src/scripts/revalidation/device_action_f1_legacy_consumed_candidate_authority_v1.json']
    # The route-timer board has no cue but reviews the same imported closure.
    if selected is not profile or ordinary_cue or (image is not None and (profile.max77705_route_timer_board(image) or profile.wifi_board(image))):
        paths += ['workspace/public/src/scripts/revalidation/'+name+'.py' for name in REVIEW_SHARED_IMPORTS]
    if selected is not profile:
        paths += LOADER_BUILD_IMPORTS
        require(selected.PROFILE=='loader-android-v1','unselected source closure')
        paths += [selected.POLICY,
            'workspace/public/src/scripts/revalidation/s22plus_loader_android_profile_v1.py',
            'workspace/public/src/scripts/revalidation/s22plus_loader_android_access_v1.py',
            'workspace/public/src/scripts/revalidation/s22plus_loader_prefix_v1.py',
            'workspace/public/src/scripts/revalidation/s22plus_loader_android_session_v1.py',
            'workspace/public/src/scripts/revalidation/s22plus_fyg8_retained_snapshot_model.py']
        paths += ['workspace/public/src/mainline/s22plus_loader_android_h0/'+name for name in
                  ('build.py','guard.c','logm-control.c','logm-layout.h','prefix-control.c','prefix-entry.S',
                   'prefix_image.py','prefix_qualify.py','uniloader-android.patch','qualify.py','entry_vm.py',
                   'boot-timing.c','boot-timing.h','boot-timing.patch','timing.py','timing_pair_h0.py')]
        paths += ['workspace/public/src/mainline/s22plus_canary_h0/'+name for name in
                  ('build_loader.py','build_kernel.py','prepare_marked.py','retained-marker.S',
                   'package_loader.py','qualify_loader.py','uniloader-g0q-entry.patch','sources.json')]
    if image is not None and profile.scm_board(image):
        paths = [path for path in paths if path not in V2_RETIRED]
        paths += [profile.SCM_POLICY, profile.SCM_MODULE]
    if image is not None and profile.max77705_board(image):
        require(ordinary_cue, 'MAX77705 observation exists only with its cue scope')
        paths = [path for path in paths if path not in V2_RETIRED]
        paths += [profile.MX_POLICY, profile.MX_MODULE]
    if image is not None and profile.max77705_route_board(image):
        require(ordinary_cue, 'MAX77705 route observation exists only with its cue scope')
        paths = [path for path in paths if path not in V2_RETIRED]
        paths += [profile.MXR_POLICY, profile.MXR_MODULE]
    if image is not None and profile.max77705_route_timer_board(image):
        require(not ordinary_cue, 'MAX77705 route-timer has no cue scope')
        paths = [path for path in paths if path not in V2_RETIRED]
        paths += [profile.MXT_POLICY, profile.MXT_MODULE, *profile.MXT_GUEST]
    if image is not None and profile.wifi_board(image):
        require(not ordinary_cue, 'Wi-Fi enumeration has no attach cue')
        paths = [path for path in paths if path not in V2_RETIRED]
        paths.extend(profile.WIFI_CANDIDATE_SOURCES)
        if profile.station_board(image):
            paths.extend([profile.WIFI_POLICY, profile.STATION_POLICY, *profile.STATION_SOURCES,
                          'workspace/public/src/scripts/revalidation/s22plus_mainline_series_v1.py'])
        else:
            paths.append(profile.WIFI_POLICY)
    if image is not None and 'udc_observation' in image:
        require(selected is profile, 'UDC observation requires the mainline RAM profile')
        declaration = profile.UDC_TIMER_DECLARATION if profile.timed_udc(image) else profile.UDC_DECLARATION
        paths.extend([declaration, 'workspace/public/src/mainline/s22plus_udc_observation_h0/decode.py'])
    if image is not None and (profile.installed_pid1(image) or profile.integrated_network(image) or profile.base1_exchange(image) or profile.service_exchange(image)):
        paths = [path for path in paths if path not in V2_RETIRED]
        paths += [ROUTE_CAPABILITY_POLICY,
                  'workspace/public/src/scripts/revalidation/s22plus_mainline_ufs_image_v1.py',
                  'workspace/public/src/scripts/revalidation/s22plus_mainline_ufs_access_v1.py']
        paths += ['workspace/public/src/scripts/revalidation/'+name+'.py' for name in REVIEW_SHARED_IMPORTS]
    if not recovery and image is not None and profile.goal_topic(image) is not None:
        from s22plus_mainline_goal_v1 import POLICY, enrolled
        adapter=enrolled(profile.goal_topic(image))
        paths += [POLICY, adapter.policy_path, *adapter.sources,
                  'workspace/public/src/scripts/revalidation/s22plus_mainline_goal_v1.py']
    if image is not None and profile.m4_image(image):
        from s22plus_mainline_m4_v1 import HTTP_RELEASES, COLD_SERVICES, STAGED_SERVICES, VERDICT_SERVICES, DEPEND_SERVICE, PAIR_SERVICE, LOCAL_REBOOT, PC_POWER, PC_TEN, PC_THIRTY, PC_HOUR, PC_WATCH, PC_SUPPLY, PC_PANEL_OFF, PC_PANEL_OFF_DRAIN, APT_SOURCES, APT_STAGE_SOURCE, APT_STAGE8, STAGED_INSTALLS, APT_STAGES, SOURCES, release
        if release(image) in (PC_PANEL_OFF, PC_PANEL_OFF_DRAIN):
            folder = 'workspace/public/src/mainline/s22plus_root_handoff_h0/'
            paths.extend(folder+n for n in
                         ('panel_off.py', 'resident/g0q_dsi0_panel_off.c', 'resident/g0q_dsi0_panel_off.h',
                          'resident/g0q_dsi0_panel_off.dts', 'resident/g0q_dsi0_panel_off_handset.inc',
                          'resident/g0q_oled_handoff.h', 'panel_supply.py', 'pc_day_observation.py'))
        from s22plus_mainline_m4_v1 import watchdog_family, watchdog_sources
        if watchdog_family(release(image)):
            paths.extend(watchdog_sources(release(image)))
        if release(image) == PC_PANEL_OFF_DRAIN:
            # The predecessor check re-decodes the closed r2 run with its own retained decoder.
            paths.append('workspace/public/src/mainline/s22plus_root_handoff_h0/panel_off_v1.py')
        if release(image) == PC_SUPPLY:
            paths.extend('workspace/public/src/mainline/s22plus_root_handoff_h0/'+n for n in
                         ('panel_supply.py','resident/g0q_oled_supply_probe.c','resident/g0q_oled_supply_probe.dts',
                          'resident/g0q_oled_supply_handset.inc'))
        if release(image) == PC_WATCH:
            paths.extend('workspace/public/src/mainline/s22plus_root_handoff_h0/'+n for n in
                         ('pc_day_observation.py','resident/pc_day_power.h'))
        if release(image) == PC_HOUR:
            folder='workspace/public/src/mainline/s22plus_root_handoff_h0/resident/'
            paths.extend(folder+name for name in ('pc-power-hour-seal.patch','pc-power-hour-dhcp-duration.patch'))
        if release(image) in (PC_THIRTY,PC_HOUR):
            folder='workspace/public/src/mainline/s22plus_root_handoff_h0/resident/'
            paths.extend(folder+name for name in ('pc-power-thirty-seal.patch','pc-power-thirty-dhcp-duration.patch'))
        if release(image) in (PC_TEN,PC_THIRTY,PC_HOUR):
            paths.append('workspace/public/src/mainline/s22plus_root_handoff_h0/resident/pc-power-ten-seal.patch')
        if release(image) in (PC_POWER,PC_TEN,PC_THIRTY,PC_HOUR,PC_WATCH,PC_SUPPLY,PC_PANEL_OFF,PC_PANEL_OFF_DRAIN):
            folder = 'workspace/public/src/mainline/s22plus_root_handoff_h0/'
            paths.extend(folder+n for n in ('pc_service_hold.py','resident/pc_service_sample.inc',
                         'resident/pc_service_power.c','resident/pc-power-channel.dts','resident/fyg8-adc7-completion.patch'))
            paths.append('workspace/public/src/kernel-modules/s22plus_max77705_telemetry_v3/telemetry_core.h')
        if release(image) in (LOCAL_REBOOT, PC_POWER, PC_TEN, PC_THIRTY, PC_HOUR,PC_WATCH,PC_SUPPLY,PC_PANEL_OFF,PC_PANEL_OFF_DRAIN):
            paths.extend([APT_STAGE_SOURCE,'workspace/public/src/mainline/s22plus_root_handoff_h0/local_service_reboot.py',
                          'workspace/public/src/mainline/s22plus_root_handoff_h0/resident/ssh_session_audit.c'])
        if release(image) in (DEPEND_SERVICE,PAIR_SERVICE,LOCAL_REBOOT,PC_POWER,PC_TEN,PC_THIRTY,PC_HOUR,PC_WATCH,PC_SUPPLY,PC_PANEL_OFF,PC_PANEL_OFF_DRAIN):
            paths.append('workspace/public/src/mainline/s22plus_root_handoff_h0/apt_inspect/dependencies.py')
        if release(image) in VERDICT_SERVICES:
            paths.append('workspace/public/src/mainline/s22plus_root_handoff_h0/resident/cold_tree_verdict.patch')
        if release(image) in STAGED_SERVICES:
            paths.extend([APT_STAGE_SOURCE, 'workspace/public/src/mainline/s22plus_root_handoff_h0/resident/cold_service_progress.patch'])
        if release(image) in COLD_SERVICES:
            paths.append('workspace/public/src/scripts/revalidation/s22plus_apt_cold_inspection_v1.py')
        if release(image) == APT_STAGE8:
            paths.append('workspace/public/src/mainline/s22plus_root_handoff_h0/resident/apt_stage8_guest.patch')
        if release(image) in (APT_STAGES, *STAGED_INSTALLS):
            paths.append(APT_STAGE_SOURCE)
        if release(image) in HTTP_RELEASES:
            paths.extend(APT_SOURCES)
        require(selected is profile and not ordinary_cue, 'M4 requires its exact no-cue profile')
        paths = [p for p in paths if p not in V2_RETIRED]
        paths.extend(SOURCES)
        paths.extend('workspace/public/src/scripts/revalidation/'+name+'.py' for name in REVIEW_SHARED_IMPORTS)
    if image is not None and profile.backup_image(image):
        from s22plus_mainline_backup_v1 import SOURCES
        require(selected is profile and not ordinary_cue, 'backup has no cue')
        paths = [p for p in paths if p not in V2_RETIRED]
        paths += list(SOURCES)
        paths += ['workspace/public/src/scripts/revalidation/'+name+'.py' for name in REVIEW_SHARED_IMPORTS]
    if image is not None and profile.ro_pid1(image):
        paths += list(RO_PID1_CANDIDATE_SOURCES)
        require(selected is profile and not ordinary_cue,'exact PID1 owner selection')
        paths = [path for path in paths if path not in V2_RETIRED]
        paths += [profile.RO_PID1_POLICY, ROUTE_CAPABILITY_POLICY, ROOT_CENSUS_DECODER,
                  'workspace/public/src/scripts/revalidation/s22plus_mainline_ufs_image_v1.py',
                  'workspace/public/src/scripts/revalidation/s22plus_mainline_ufs_access_v1.py']
        paths += ['workspace/public/src/scripts/revalidation/'+name+'.py' for name in REVIEW_SHARED_IMPORTS]
    if candidate_v2(image):
        require(selected is profile, 'v2 requires the mainline profile')
        paths = [path for path in paths if path not in V2_RETIRED]
        paths += [CAPABILITY_POLICY, *V2_BUILD]
        # A capability is frozen before it exists; its freeze names the scope.
        if (ufs_route(image) if route is None else route):
            paths += list(ROUTE_SOURCES)
        if (ufs_storage(image) if storage is None else storage):
            paths += list(STORAGE_SOURCES)
        if (ufs_write(image) if write is None else write):
            paths += list(WRITE_SOURCES)
        if (ufs_handover(image) if handover is None else handover):
            paths += list(HANDOVER_SOURCES)
            if (image is not None and ufs_native_mount(image)) if native_mount is None else native_mount:
                paths += list(NATIVE_MOUNT_SOURCES)
            if root_census(image) if census is None else census:
                paths += [*ROOT_CENSUS_SOURCES, ROOT_CENSUS_DECODER]
    return tuple(root/path for path in sorted(set(paths)))


def source_pins(root,selected=profile,*,image=None,ordinary_cue=False,route=None,storage=None,write=None,handover=None,
                native_mount=None,census=None):
    root=Path(root)
    return [dict(pin(path),path=str(path.relative_to(root)))
            for path in source_paths(root,selected,image=image,ordinary_cue=ordinary_cue,route=route,storage=storage,write=write,
                                     handover=handover,native_mount=native_mount,census=census)]


def loader_build_only(path):
    return (path in LOADER_BUILD_IMPORTS or
        path.startswith('workspace/public/src/mainline/s22plus_loader_android_h0/')
        and path!='workspace/public/src/mainline/s22plus_loader_android_h0/timing.py' or
        path=='workspace/public/src/scripts/revalidation/s22plus_fyg8_retained_snapshot_model.py' or
        path in {'workspace/public/src/mainline/s22plus_canary_h0/'+name for name in
            ('build_loader.py','build_kernel.py','prepare_marked.py','retained-marker.S',
             'package_loader.py','qualify_loader.py','uniloader-g0q-entry.patch','sources.json')})


def marker_only(path):
    # Marker observation runs only after proved original-A closure. Marker
    # decoding and Debian candidate validation are lazy imports, unavailable
    # candidate-only code must not become a prerequisite for original A.
    return path in ('workspace/public/src/mainline/s22plus_canary_h0/retained_marker.py',
                    'workspace/public/src/scripts/host_tools/s22plus_mainline_attach_cue_v1.py',
                    'workspace/public/src/scripts/revalidation/s22plus_mainline_ufs_image_v1.py',
                    'workspace/public/src/scripts/revalidation/s22plus_mainline_ufs_access_v1.py',
                    'workspace/public/src/mainline/s22plus_ufs_link_h0/link_wire.py',
                    'workspace/public/src/mainline/s22plus_ufs_link_h0/report_modes.py',
                    'workspace/public/src/mainline/s22plus_canary_h0/debian_ram.py',
                    'workspace/public/src/mainline/s22plus_canary_h0/ssh_ram.py',
                    'workspace/public/src/mainline/s22plus_canary_h0/download_ram.py',
                    'workspace/public/src/mainline/s22plus_canary_h0/service_ram.py',
                    'workspace/public/src/mainline/s22plus_canary_h0/download_vm.py',
                    'workspace/public/src/mainline/s22plus_canary_h0/retained_trace.py',
                    'workspace/public/src/mainline/s22plus_canary_h0/retained_probe.py',
                    'workspace/public/src/mainline/s22plus_canary_h0/retained_probe_v10.py',
                    'workspace/public/src/scripts/revalidation/s22plus_mainline_retention_v1.py',
                    ANDROID_STORAGE_SOURCE)


def capability(root,*,recovery=False,selected=profile,image=None,ordinary_cue=False):
    root=Path(root)
    if candidate_v2(image):
        # This metadata branch deliberately does not import any v2 builder or
        # candidate validator: the original A owner never requalifies N.
        cap=read(verify(image['capability']))
        receipt=image['capability_review'];value=read(verify(receipt))
        scope,policy=((ROUTE_CAPABILITY_SCOPE,ROUTE_CAPABILITY_POLICY) if cap.get('scope')==ROUTE_CAPABILITY_SCOPE
                      else (CAPABILITY_SCOPE,CAPABILITY_POLICY))
        require(set(value)=={'schema','verdict','scope','capability','reviewer','findings'} and
            value['schema']=='s22plus-mainline-ufs-capability-review-v2' and
            value['scope']==scope and value['verdict']=='PASS_GO' and
            value['capability']==image['capability'] and value['findings']==[] and
            type(value['reviewer']) is str and value['reviewer'].strip(), 'v2 capability review differs')
        require(set(cap)=={'schema','scope','policy','sources','fixed','evidence','device_actions'} and
            cap['schema']==CAPABILITY_SCHEMA and cap['scope']==scope and
            cap['policy']==policy and cap['device_actions']==0, 'v2 capability scope differs')
        expected=[str(p.relative_to(root)) for p in source_paths(root,selected,image=image)]
        require([r['path'] for r in cap['sources']]==expected, 'v2 selected source closure differs')
        for row in cap['sources']:
            # Guest build inputs are candidate admission only; the policy stays bound.
            if recovery and (marker_only(row['path']) or row['path'] in V2_BUILD or
                             row['path'] in ROUTE_GUEST_SOURCES or row['path'] in STORAGE_SOURCES or
                             row['path'] in WRITE_SOURCES or row['path'] in HANDOVER_SOURCES or
                             row['path'] in NATIVE_MOUNT_SOURCES or row['path'] in ROOT_CENSUS_SOURCES or
                             row['path'] == ROOT_CENSUS_DECODER):continue
            tasks.unchanged(dict(row,path=str(root/row['path'])))
        return receipt
    udc = image is not None and 'udc_observation' in image
    # Keep the loader profile bytes bound by the retained timing qualification.
    review = LOADER_CUE_REVIEW if selected.PROFILE == 'loader-android-v1' else selected.REVIEW
    if udc:
        review = profile.UDC_TIMER_REVIEW if profile.timed_udc(image) else profile.UDC_REVIEW
    scope = selected.REVIEW_SCOPE
    if image is not None and profile.goal_topic(image) is not None:
        topic=profile.goal_topic(image)
        review,scope=profile.goal_review(topic),'S22PLUS_MAINLINE_GOAL_'+topic.upper().replace('-','_')
        if profile.integrated_network(image): scope='S22PLUS_INSTALLED_WIFI_AND_LAN_SSH'
    elif image is not None and profile.m4_image(image):
        from s22plus_mainline_m4_v1 import release
        version = release(image)
        review, scope = version.review, version.scope
    elif image is not None and profile.backup_image(image):
        from s22plus_mainline_backup_v1 import REVIEW, SCOPE
        review, scope = REVIEW, SCOPE
    elif image is not None and profile.ro_pid1(image):
        review,scope=profile.RO_PID1_REVIEW,profile.RO_PID1_SCOPE
    elif image is not None and profile.scm_board(image):
        review, scope = (profile.SCM_CUE_REVIEW, profile.SCM_CUE_SCOPE) if ordinary_cue else (
            profile.SCM_REVIEW, profile.SCM_SCOPE)
    elif image is not None and profile.max77705_board(image):
        require(ordinary_cue, 'MAX77705 observation exists only with its cue scope')
        review, scope = profile.MX_REVIEW, profile.MX_SCOPE
    elif image is not None and profile.max77705_route_board(image):
        require(ordinary_cue, 'MAX77705 route observation exists only with its cue scope')
        review, scope = profile.MXR_REVIEW, profile.MXR_SCOPE
    elif image is not None and profile.max77705_route_timer_board(image):
        require(not ordinary_cue, 'MAX77705 route-timer has no cue scope')
        review, scope = profile.MXT_REVIEW, profile.MXT_SCOPE
    elif image is not None and profile.wifi_board(image):
        require(not ordinary_cue, 'Wi-Fi enumeration has no attach cue')
        if profile.station_board(image):
            review, scope = profile.STATION_REVIEW, profile.STATION_SCOPE
        else:
            review, scope = profile.WIFI_REVIEW, profile.WIFI_SCOPE
    else:
        require(not ordinary_cue, 'ordinary cue review applies only to the SCM and MAX77705 profiles')
    path = root / review
    value = read(path)
    require(set(value)=={'schema','verdict','scope','sources','reviewer','findings'} and
        value['schema']==selected.REVIEW_SCHEMA and value['verdict']=='PASS_GO' and
        value['scope']==scope and value['findings']==[] and
        type(value['reviewer']) is str and value['reviewer'].strip(),'mainline independent review is not PASS_GO')
    goal_recovery=recovery and image is not None and profile.goal_topic(image) is not None
    if not recovery and image is not None and profile.goal_topic(image) is not None:
        controller='workspace/public/src/scripts/revalidation/s22plus_mainline_goal_v1.py'
        require([r for r in value['sources'] if r['path']==controller]==
                [dict(pin(root/controller),path=controller)], 'goal controller differs from reviewed child')
    expected=[str(path.relative_to(root)) for path in source_paths(root,selected,image=image,ordinary_cue=ordinary_cue,
                                                                  recovery=goal_recovery)]
    reviewed=[r['path'] for r in value['sources']]
    require(set(expected)<=set(reviewed) if goal_recovery else reviewed==expected,'mainline review source closure differs')
    for row in value['sources']:
        if goal_recovery and row['path'] not in expected:
            continue

        # Loader comparison recovery neither rebuilds nor requalifies N. Keep
        # only its actually imported owner/observer/transport/authority closure
        # mandatory after a stop; candidate build/checker files are not A inputs.
        source = row['path']
        if recovery and image is not None and profile.m4_image(image):
            from s22plus_mainline_m4_v1 import CANDIDATE_SOURCES
            if source in CANDIDATE_SOURCES:
                continue
        # Loader access imports the Android storage helper even during recovery.
        if recovery and image is not None and profile.backup_image(image) and (
                source.startswith('workspace/public/src/mainline/s22plus_native_data_backup_h0/') or
                source=='workspace/public/src/mainline/s22plus_canary_h0/max77705_route_record.py'):
            continue
        optional_marker = marker_only(source) and (selected is profile or source != ANDROID_STORAGE_SOURCE)
        if recovery and image is not None and profile.ro_pid1(image) and source in RO_PID1_CANDIDATE_SOURCES:
            continue
        if recovery and (optional_marker or source in profile.WIFI_CANDIDATE_SOURCES or source in profile.STATION_SOURCES or source in (profile.SCM_MODULE, profile.MX_MODULE, profile.MXR_MODULE, profile.MXT_MODULE, *profile.MXT_GUEST) or selected is not profile and loader_build_only(source) or
                         udc and source in (profile.UDC_DECLARATION, profile.UDC_TIMER_DECLARATION,
                             'workspace/public/src/mainline/s22plus_udc_observation_h0/decode.py')):continue
        tasks.unchanged(dict(row,path=str(root/source)))
    return pin(path)


def validate_access(plan,*,ssh=False):
    require(set(plan)=={'uuid','name','nmcli','ip'}|({'ssh'} if ssh else set()) and str(uuid.UUID(plan['uuid']))==plan['uuid'] and
        plan['name']=='s22plus-mainline-'+plan['uuid'],'mainline host network ownership differs')
    for name,path in [('nmcli','/usr/bin/nmcli'),('ip','/usr/sbin/ip')]:
        require(plan[name]['path']==str(Path(path).resolve(strict=True)),'host executable path differs')
        tasks.unchanged(plan[name],maximum=32*1024*1024)
    if ssh:
        require(plan['ssh']['path']==str(Path('/usr/bin/ssh').resolve(strict=True)), 'SSH executable path differs')
        tasks.unchanged(plan['ssh'],maximum=32*1024*1024)


def adopted_child_reference(policy, image, details):
    if profile.wifi_ten(image) and policy == profile.LONG_POLICY:
        return (b'### S22+ attended ten-minute installed Wi-Fi service observation' in details and
                b'### S22+ attended ten-minute Wi-Fi thermal successor' in details and
                b'### S22+ attended Wi-Fi early-return verification' in details)
    if profile.m3_v1(image) and policy == profile.M3_POLICY:
        return b'### S22+ attended M3 short read-only service measurement' in details
    if profile.m2_v1(image) and policy == profile.M2_POLICY:
        return b'For the prospective S22+ `installed-service-reconnect-v1` child alone,' in details
    return Path(policy).name.encode() in details


def validate_task(root,task,*,live=False,recovery=False,require_android=True):
    root=Path(root)
    selected=selected_profile(task.get('N',{}))
    keys={'schema','target','lane','N','E','A','adb','odin','host_installation','review','recovery_evidence',
        'operations','seconds','operation_budget','recovery_mode','reentry','hud','usb_reconnect',
        'admission','prior_terminal','runtime_scope'}|({'mainline_access'} if selected is profile else set())
    require(set(task)==keys and task['schema']==selected.TASK_SCHEMA and
        task['operations']==[selected.OPERATION] and type(task['seconds']) is int and task['seconds']==task_seconds(task['N'],selected) and
        type(task['operation_budget']) is int and task['operation_budget']==1 and task['recovery_mode'] in RECOVERY_MODES and
        all(task[k] is False for k in ('reentry','hud','usb_reconnect')) and
        all(task[k] is None for k in ('E','admission','prior_terminal')) and task['N']['profile']==selected.PROFILE,
        'mainline task exceeds one attended Android-origin operation')
    # The automatic mode exists only for registered session candidates, and they only in it.
    require((task['recovery_mode']=='automatic')==session_image(task['N']),
            'automatic recovery is the session candidate mode only')
    study = None if recovery else v2_mode(root, task)
    if task['recovery_mode']=='automatic' and live and not recovery:
        session_authority(root)
    require(set(task['target'])=={'serial','topology'} and
        re.fullmatch('[A-Za-z0-9._:-]{1,128}',task['target']['serial']) and
        task['target']['topology']==target.lane.SOURCE_TOPOLOGY,'mainline target binding differs')
    target.lane.validate_binding(task['lane'],source_topology=target.lane.SOURCE_TOPOLOGY)
    ordinary_cue = task['review'].get('path') in (str(root / profile.SCM_CUE_REVIEW), str(root / profile.MX_REVIEW),
                                                  str(root / profile.MXR_REVIEW))
    require(task['review']==capability(root,recovery=recovery,selected=selected,image=task['N'],
        ordinary_cue=ordinary_cue),'mainline capability changed')
    require(task['runtime_scope']==task['N']['runtime_sources'],'mainline runtime scope differs')
    if not recovery:
        if selected is profile and profile.wifi_ten(task['N']):
            from s22plus_mainline_wifi_ten_v1 import AP_SHA
            require(task['N']['ap']['sha256']==AP_SHA,'only current ten-minute AP is eligible')
        manifest=selected.image_binding(task['N'])
        if selected is profile:
            ssh=profile.codec.has_ssh(manifest);validate_access(task['mainline_access'],ssh=ssh)
            if ssh:
                qualification=read(verify(task['N']['debian_ram']))
                require(task['mainline_access']['ssh']==qualification['ssh']['executable'],
                        'host SSH client differs from qualified actual VM client')
    fixed=read(root/tasks.PROFILE)
    require(task['odin']==fixed['transport']['odin'] and
        task['adb']['path']==str(Path('/usr/bin/adb').resolve(strict=True)) and
        task['A']['ap']==dict(fixed['rollback']['ap'],path=str(root/fixed['rollback']['ap']['path'])) and
        task['A']['partition_sha256']==dict(boot=fixed['start_health']['boot_sha256'],
            **fixed['start_health']['supporting_partition_sha256']),'original Android/tool binding differs')
    installation=read(verify(task['host_installation']))
    require(installation['uid']==os.getuid() and
        installation['topology']==target.lane.CANDIDATE_TOPOLOGY.removeprefix('usb:'),'host account/port differs')
    if require_android:
        tasks.unchanged(task['A']['ap'],maximum=128*1024*1024)
        tasks.validate_recovery(task['recovery_evidence'],task['target'],task['A'])
    if live:
        details=read_bytes(root/tasks.DETAILS)
        require(digest(details).encode() in read_bytes(root/'AGENTS.md') and
            Path(selected.POLICY).name.encode() in read_bytes(root/tasks.TARGET_CONTRACT) and
            b'Status: **REVIEW_GATED_CAPABILITY**' in read_bytes(root/selected.POLICY),
            'mainline target adoption or common detail pin differs')
        if not recovery and profile.goal_topic(task['N']) is not None:
            from s22plus_mainline_goal_v1 import POLICY, enrolled
            target_text=read_bytes(root/tasks.TARGET_CONTRACT)
            for policy in (POLICY,enrolled(profile.goal_topic(task['N'])).policy_path):
                require(adopted_child_reference(policy,task['N'],details) and Path(policy).name.encode() in target_text
                        and b'Status: **REVIEW_GATED_CAPABILITY**' in read_bytes(root/policy),
                        'goal parent or child lacks target/common adoption')
        if not recovery and profile.m4_image(task['N']):
            from s22plus_mainline_m4_v1 import COLD_SERVICES, STAGED_SERVICES, VERDICT_SERVICES, DEPEND_SERVICE, PAIR_SERVICE, LOCAL_REBOOT, PC_POWER, PC_TEN, PC_THIRTY, PC_HOUR, PC_WATCH, PC_SUPPLY, PC_PANEL_OFF, PC_PANEL_OFF_DRAIN, APT_RAM, APT_STAGE8, STAGED_INSTALLS, APT_STAGES, APT_RELEASES, COLD, LAN_RELEASES, REPLY, release
            if release(task['N']) in APT_RELEASES:
                require(b'## S22+ installed lighttpd from official Debian HTTPS' in details and
                        b'#s22-installed-lighttpd-from-official-debian-https' in read_bytes(root/tasks.TARGET_CONTRACT),
                        'official Debian APT trial scope is not adopted')
            from s22plus_mainline_m4_v1 import WATCHDOG_RELEASES, WATCHDOG_W12, WATCHDOG_W3, is_session
            from s22plus_mainline_m4_v1 import V2_PILOT, V2_LOSS, registered_v2
            from s22plus_mainline_m4_v1 import OBSERVED, EARLY, BRIDGE, LINK, CONTROL, READYFD, REREAD, MOUNTNS, LISTENER, LINK02
            from s22plus_mainline_m4_v1 import SOAK
            if release(task['N']) in SOAK.values():
                from s22plus_v2_attended_registry import BV2_SCHEMA, bv2_adopted, soak_adopted
                adopted = bv2_adopted if task['N']['schema']==BV2_SCHEMA else soak_adopted
                require(adopted(root), 'soak scope not adopted')
            if release(task['N']) in LINK02.values():
                require(b'### One attended FYG8 V2 LINK-02 failure diagnostic' in details and
                        b'#one-attended-fyg8-v2-link-02-failure-diagnostic' in read_bytes(root/tasks.TARGET_CONTRACT),
                        'LINK_02 terminal observation not adopted')
            if release(task['N']) in LISTENER.values():
                require(b'### One attended FYG8 V2 station release listener' in details and
                        b'#one-attended-fyg8-v2-station-release-listener' in read_bytes(root/tasks.TARGET_CONTRACT),
                        'station listener not adopted')
            if release(task['N']) in (*MOUNTNS.values(), *LISTENER.values()):
                require(b'### One attended FYG8 V2 station mount isolation' in details and
                        b'#one-attended-fyg8-v2-station-mount-isolation' in read_bytes(root/tasks.TARGET_CONTRACT),
                        'station mount isolation not adopted')
            if release(task['N']) in (*REREAD.values(), *MOUNTNS.values(), *LISTENER.values()):
                require(b'### One attended FYG8 V2 station inventory reread' in details and
                        b'#one-attended-fyg8-v2-station-inventory-reread' in read_bytes(root/tasks.TARGET_CONTRACT),
                        'inventory reread not adopted')
            if release(task['N']) in (*READYFD.values(), *LISTENER.values()):
                require(b'### One attended FYG8 V2 ready socket pair' in details and
                        b'#one-attended-fyg8-v2-ready-socket-pair' in read_bytes(root/tasks.TARGET_CONTRACT),
                        'ready pair not adopted')
            if release(task['N']) in CONTROL.values():
                require(b'### One attended FYG8 V2 station control' in details and
                        b'#one-attended-fyg8-v2-station-control' in read_bytes(root/tasks.TARGET_CONTRACT),
                        'station control not adopted')
            if study in (*LINK.values(), *LINK02.values()):
                require(b'### One attended FYG8 V2 service identity comparison' in details and
                        b'#one-attended-fyg8-v2-service-identity-comparison' in read_bytes(root/tasks.TARGET_CONTRACT),
                        'service identity comparison not adopted')
            if study in BRIDGE.values():
                require(b'### One attended FYG8 V2 USB-first service' in details and
                        b'#one-attended-fyg8-v2-usb-first-service' in read_bytes(root/tasks.TARGET_CONTRACT),
                        'USB-first service not adopted')
            if release(task['N']) in (*EARLY.values(), *LINK02.values()):
                require(b'### One attended FYG8 V2 USB-first station diagnosis' in details and
                        b'#one-attended-fyg8-v2-usb-first-station-diagnosis' in read_bytes(root/tasks.TARGET_CONTRACT),
                        'early USB diagnostic not adopted')
            if study in (*OBSERVED.values(), *BRIDGE.values()):
                require(b'### One attended FYG8 V2 observed service' in details and
                        b'#one-attended-fyg8-v2-observed-service' in read_bytes(root/tasks.TARGET_CONTRACT),
                        'observed study not adopted')
            if registered_v2(study) and study not in EARLY.values():
                require(b'### Registered FYG8 V2 attended LAN diagnostics' in details and
                        b'#registered-fyg8-v2-attended-lan-diagnostics' in read_bytes(root/tasks.TARGET_CONTRACT),
                        'registered study is not adopted')
            if release(task['N']) == V2_LOSS:
                require(b'### One attended FYG8 V2 completion loss' in details and
                        b'#one-attended-fyg8-v2-completion-loss' in read_bytes(root/tasks.TARGET_CONTRACT),
                        'loss candidate has no attended adoption')
            if release(task['N']) == V2_PILOT:
                require(b'### One attended FYG8 V2 pilot' in details and
                        b'#one-attended-fyg8-v2-pilot' in read_bytes(root/tasks.TARGET_CONTRACT),
                        'V2 pilot has no attended adoption')
            if release(task['N']) == WATCHDOG_W12:
                require(b'#### One attended W12 lifecycle successor' in details and
                        b'#one-attended-w12-lifecycle-successor' in read_bytes(root/tasks.TARGET_CONTRACT),
                        'W12 lifecycle successor is not enrolled')
            if release(task['N']) == WATCHDOG_W3:
                require(b'#### One attended W3 USB diagnostic successor' in details and
                        b'#one-attended-w3-usb-diagnostic-successor' in read_bytes(root/tasks.TARGET_CONTRACT),
                        'W3 USB diagnostic successor is not enrolled')
            if is_session(release(task['N'])):
                if study is not None:
                    require(b'For a fresh registered FYG8 V2 study within the existing Autonomous S22+' in details and
                            b'A fresh registered FYG8 V2 study may run as a SESSION candidate' in read_bytes(root/tasks.TARGET_CONTRACT),
                            'V2 SESSION exception is not adopted')
                require(SESSION_HEADING in read_bytes(root/tasks.TARGET_CONTRACT),
                        'autonomous S22+ research session V1 is not adopted')
            if release(task['N']) in WATCHDOG_RELEASES:
                require(b'### S22+ watchdog auto-recovery qualification' in details and
                        b'#s22-watchdog-auto-recovery-qualification' in read_bytes(root/tasks.TARGET_CONTRACT),
                        'S22+ watchdog auto-recovery qualification not adopted')
            if release(task['N']) in (PC_PANEL_OFF, PC_PANEL_OFF_DRAIN):
                require(b'### Short attended DSI0 panel-off trial' in details and
                        b'#short-attended-dsi0-panel-off-trial' in read_bytes(root/tasks.TARGET_CONTRACT),
                        'short attended DSI0 panel-off scope not adopted')
            if release(task['N']) == PC_SUPPLY:
                require(b'### Short attended DISPCC supply observation' in details and
                        b'#short-attended-dispcc-supply-observation' in read_bytes(root/tasks.TARGET_CONTRACT),
                        'short attended display supply scope not adopted')
            if release(task['N']) == PC_WATCH:
                require(b'### Short attended safety-sample loss rehearsal' in details and
                        b'#short-attended-safety-sample-loss-rehearsal' in read_bytes(root/tasks.TARGET_CONTRACT),
                        'short attended sensor-loss rehearsal not adopted')
            if release(task['N']) == PC_HOUR:
                require(b'### One-hour installed service and battery observation on PC USB' in details and
                        b'#one-hour-installed-service-and-battery-observation-on-pc-usb' in read_bytes(root/tasks.TARGET_CONTRACT),
                        'one-hour PC USB scope not adopted')
            if release(task['N']) == PC_THIRTY:
                require(b'### Thirty-minute installed service and battery observation on PC USB' in details and
                        b'#thirty-minute-installed-service-and-battery-observation-on-pc-usb' in read_bytes(root/tasks.TARGET_CONTRACT),
                        'thirty-minute PC USB scope not adopted')
            if release(task['N']) == PC_TEN:
                require(b'### Ten-minute installed service and battery observation on PC USB' in details and
                        b'#ten-minute-installed-service-and-battery-observation-on-pc-usb' in read_bytes(root/tasks.TARGET_CONTRACT),
                        'ten-minute PC USB scope not adopted')
            if release(task['N']) == PC_POWER:
                require(b'### PC USB three-minute installed service and battery observation' in details and
                        b'#pc-usb-three-minute-installed-service-and-battery-observation' in read_bytes(root/tasks.TARGET_CONTRACT),
                        'PC service and power scope not adopted')
            if release(task['N']) == LOCAL_REBOOT:
                require(b'### Local installed service startup across one ordinary reboot' in details and
                        b'#local-installed-service-startup-across-one-ordinary-reboot' in read_bytes(root/tasks.TARGET_CONTRACT),
                        'local two-boot scope not adopted')
            if release(task['N']) == PAIR_SERVICE:
                require(b'### Cold service boot with the observed start and stop dependency files' in details and
                        b'#cold-service-boot-with-the-observed-start-and-stop-dependency-files' in read_bytes(root/tasks.TARGET_CONTRACT),
                        'paired dependency service scope not adopted')
            if release(task['N']) in (DEPEND_SERVICE,PAIR_SERVICE):
                require(b'### Cold service boot with the observed dependency file' in details and
                        b'#cold-service-boot-with-the-observed-dependency-file' in read_bytes(root/tasks.TARGET_CONTRACT),
                        'observed dependency service scope not adopted')
            if release(task['N']) in VERDICT_SERVICES:
                require(b'### Terminal tree-verification result on the read-only service boot' in details and
                        b'#terminal-tree-verification-result-on-the-read-only-service-boot' in read_bytes(root/tasks.TARGET_CONTRACT),
                        'cold service terminal result scope not adopted')
            if release(task['N']) in STAGED_SERVICES:
                require(b'### Four read-only progress reports on the installed service boot' in details and
                        b'#four-read-only-progress-reports-on-the-installed-service-boot' in read_bytes(root/tasks.TARGET_CONTRACT),
                        'cold service progress scope not adopted')
            if release(task['N']) in COLD_SERVICES:
                require(b'### Read-only installed lighttpd service boot' in details and
                        b'#read-only-installed-lighttpd-service-boot' in read_bytes(root/tasks.TARGET_CONTRACT),
                        'cold installed lighttpd scope not adopted')
            if release(task['N']) == APT_STAGE8:
                require(b'### Terminal failure in the eighth APT stage' in details and
                        b'#terminal-failure-in-the-eighth-apt-stage' in read_bytes(root/tasks.TARGET_CONTRACT),
                        'eighth-stage failure scope not adopted')
            if release(task['N']) in STAGED_INSTALLS:
                require(b'### Staged official APT installation' in details and
                        b'#staged-official-apt-installation' in read_bytes(root/tasks.TARGET_CONTRACT),
                        'staged APT installation scope not adopted')
            if release(task['N']) == APT_STAGES:
                require(b'### Read-only APT progress diagnosis' in details and
                        b'#read-only-apt-progress-diagnosis' in read_bytes(root/tasks.TARGET_CONTRACT),
                        'read-only APT progress scope not adopted')
            if release(task['N']) == APT_RAM:
                require(b'### RAM station interpreter successor' in details and
                        b'#ram-station-interpreter-successor' in read_bytes(root/tasks.TARGET_CONTRACT),
                        'RAM station APT successor scope is not adopted')
            if release(task['N']) == REPLY:
                require(b'### S22+ local LAN readback with a shared supplicant reply directory' in details and
                        b'#s22-local-lan-readback-with-a-shared-supplicant-reply-directory' in read_bytes(root/tasks.TARGET_CONTRACT),
                        'shared reply directory successor scope not adopted')
            if release(task['N']) in LAN_RELEASES:
                require(b'### S22+ local service and direct LAN readback' in details and
                        b'#s22-local-service-and-direct-lan-readback' in read_bytes(root/tasks.TARGET_CONTRACT),
                        'local LAN service scope not adopted')
            if release(task['N']) == COLD:
                require(b'### S22+ cold readback of the M4 service file' in details and
                        b'#s22-cold-readback-of-the-m4-service-file' in read_bytes(root/tasks.TARGET_CONTRACT),
                        'cold M4 readback scope not adopted')
            require(b'### S22+ M4 one service file across two boots' in details and
                    b'#s22-m4-one-service-file-across-two-boots' in read_bytes(root/tasks.TARGET_CONTRACT),
                    'M4 service-file scope not adopted')
        if not recovery and profile.backup_image(task['N']):
            from s22plus_mainline_backup_v1 import AP, POLICY
            if task['N']['schema']=='s22plus-mainline-file-backup-image-v1':
                if task['N']['ap']['sha256']==AP:
                    require(b'For one fresh file-export successor after the healthy consumed closure' in details and
                            b'calibration-instrumented successor' in read_bytes(root/tasks.TARGET_CONTRACT),'calibration successor not adopted')
                require(b'### S22+ one installed Debian file backup over USB' in details and
                        b'#s22-one-installed-debian-file-backup-over-usb' in read_bytes(root/tasks.TARGET_CONTRACT),
                        'file-level export not adopted')
            require(Path(POLICY).name.encode() in details and Path(POLICY).name.encode() in read_bytes(root/tasks.TARGET_CONTRACT)
                    and b'Status: **REVIEW_GATED_CAPABILITY**' in read_bytes(root/POLICY), 'backup adoption missing')
        if not recovery and profile.scm_board(task['N']):
            require(Path(profile.SCM_POLICY).name.encode() in read_bytes(root/tasks.TARGET_CONTRACT) and
                    b'Status: **REVIEW_GATED_CAPABILITY**' in read_bytes(root/profile.SCM_POLICY),
                    'SCM observation lacks target adoption')
            if ordinary_cue:
                require(profile.SCM_CUE_ADOPTION in read_bytes(root/profile.SCM_POLICY),
                        'ordinary SCM cue lacks target adoption')
        if not recovery and profile.max77705_board(task['N']):
            require(Path(profile.MX_POLICY).name.encode() in read_bytes(root/tasks.TARGET_CONTRACT) and
                    b'Status: **REVIEW_GATED_CAPABILITY**' in read_bytes(root/profile.MX_POLICY),
                    'MAX77705 observation lacks target adoption')
        if not recovery and profile.max77705_route_board(task['N']):
            require(Path(profile.MXR_POLICY).name.encode() in read_bytes(root/tasks.TARGET_CONTRACT) and
                    b'Status: **REVIEW_GATED_CAPABILITY**' in read_bytes(root/profile.MXR_POLICY),
                    'MAX77705 route observation lacks target adoption')
        if not recovery and profile.max77705_route_timer_board(task['N']):
            require(Path(profile.MXT_POLICY).name.encode() in read_bytes(root/tasks.TARGET_CONTRACT) and
                    Path(profile.MXT_POLICY).name.encode() in details and
                    b'Status: **REVIEW_GATED_CAPABILITY**' in read_bytes(root/profile.MXT_POLICY),
                    'MAX77705 route-timer lacks common/target adoption')
        if profile.wifi_board(task['N']):
            policy = Path(profile.STATION_POLICY if profile.station_board(task['N']) else profile.WIFI_POLICY)
            require(policy.name.encode() in details and policy.name.encode() in read_bytes(root/tasks.TARGET_CONTRACT)
                    and b'Status: **REVIEW_GATED_CAPABILITY**' in read_bytes(root/policy),
                    'Wi-Fi enumeration lacks common and target adoption')
        if not recovery and selected is profile and task['N'].get('ufs_link') is True:
            from s22plus_mainline_ufs_image_v1 import policy_for
            policy=policy_for(task['N'])
            require(adopted_child_reference(policy,task['N'],details) and
                    Path(policy).name.encode() in read_bytes(root/tasks.TARGET_CONTRACT) and
                    b'Status: **REVIEW_GATED_CAPABILITY**' in read_bytes(root/policy),
                    'selected UFS-link candidate lacks its common/target adoption')
    return task


def check_session_claim(root,request,grant,*,live):
    import s22plus_autonomous_cycle_v1 as cycle
    base=Path(request['task']['path']).parent.parent
    require(request['operation']=='mainline-ram' and session_image(request['N']) and
            grant['recovery_mode']=='automatic' and grant['task']==request['task'] and
            grant.get('session_claim')==pin(base/'session-approval.json'),'automatic session claim differs')
    claim=cycle.validate_session_approval(root,base,live=live)
    require(claim['task']==request['task'] and claim['grant_line']==grant['returned_approval']==grant['operator_statement'],
            'session approval does not cover this operation')


def validate_operation(adapter,request,*,recovery=False):
    task=adapter.configuration(request)
    selected=selected_profile(task['N'])
    completed=adapter.android_transfer_completed(request)
    validate_task(adapter.root,task,live=True,recovery=recovery or completed,require_android=not completed)
    grant_path=verify(request['grant']);grant=read(grant_path);tasks.validate_grant(task,grant,grant_path)
    expected=dict(schema=SCHEMA,operation=selected.OPERATION,reentry=False,hud=False,grant=request['grant'],
        task=grant['task'],N=task['N'],E=None,A=task['A'],admission=None,prior_terminal=None,usb_reconnect=False)
    require(request==expected,'mainline operation differs from its original finite task')
    if session_image(task['N']):
        check_session_claim(adapter.root,request,grant,live=not recovery and not completed)
    if not recovery and not completed and 'goal_claim' in grant:
        from s22plus_mainline_goal_v1 import guard
        guard(adapter.root,request['task'],grant)
    if profile.station_board(task['N']) and not recovery and not completed:
        from s22plus_mainline_series_v1 import guard_station_grant
        guard_station_grant(adapter.root, request['task'], grant)


def host_ready(task,folder,*,grant=None):
    if selected_profile(task['N']) is not profile:return None
    plan=task['mainline_access'];manifest=profile.image_binding(task['N'])
    observation = None
    if profile.watchdog_image(task['N']):
        from s22plus_mainline_m4_v1 import check_w12_wifi_interface, v2_wire_release, registered_v2, bv2_run_plan
        from s22plus_v2_attended_registry import BV2_SCHEMA, bv2_link, observe
        if task['N'].get('schema') == BV2_SCHEMA:
            value = read(verify(task['N']['qualification']))
            link = bv2_link(value)
            # Only foreground readiness can select a registration. Preflight
            # measures the same identity again against the grant's D0 index.
            expected = link['plan'] if grant is None else bv2_run_plan(value, grant)
            observation = observe(plan, folder, expected, link['station'], link['mac'], remeasure=grant is None)
        else:
            check_w12_wifi_interface(task['N'])
            if registered_v2(v2_wire_release(task['N'])):
                value=read(verify(task['N']['qualification']))
                link=read(verify(value['lan_identity']))
                require(link['plan']==value['lan_plan'],'unbound LAN identity')
                observe(plan,folder,link['plan'],link['station'],link['mac'])
    validate_access(plan,ssh=profile.codec.has_ssh(manifest))
    if profile.lan_service_image(task['N']):
        from mainline.s22plus_installed_network_h0.local_readback_owner import preflight_socket
        lan = manifest['lan_plan']
        handle = access.host_command(plan, 'ip', ['-j','-4','addr','show','dev',lan['interface']], folder, 'lan-address')
        access.require_host(handle)
        import json, ipaddress
        rows = json.loads(access.raw.decode_success_stdout(handle, maximum=262144))
        ips = [str(ipaddress.IPv4Interface(f"{a['local']}/{a['prefixlen']}")) for row in rows
               if row['ifindex'] == lan['ifindex'] for a in row['addr_info'] if a['family'] == 'inet']
        require(ips.count(lan['host']) == 1,'reviewed host LAN address missing or ambiguous')
        from s22plus_mainline_m4_v1 import APT_RELEASES, HTTP_RELEASES, release
        if release(task['N']) in HTTP_RELEASES:
            from mainline.s22plus_root_handoff_h0.apt_release_owner import checked_socket
            from s22plus_mainline_m4_v1 import check_apt_start_clock
            if release(task['N']) in APT_RELEASES:
                check_apt_start_clock(version=release(task['N']))
            with checked_socket(lan):
                pass
        else:
            preflight_socket(lan)
        return pin(handle.receipt_path)
    value=access.host_command(plan,'nmcli',['--terse','general','permissions'],folder,'permissions')
    access.require_host(value)
    permissions=dict(line.rsplit(':',1) for line in access.raw.decode_success_stdout(value,maximum=262144).splitlines())
    require(all(permissions.get('org.freedesktop.NetworkManager.'+name)=='yes'
        for name in ('network-control','settings.modify.system')),'noninteractive network authority absent')
    manifest=profile.image_binding(task['N'])
    addresses=access.host_command(plan,'ip',['-j','address','show'],folder,'preflight-addresses')
    access.network_conflicts(addresses,manifest)
    with socket.socket() as client:client.setsockopt(socket.SOL_SOCKET,socket.SO_BINDTODEVICE,b'lo\0')
    if observation is not None:
        from mainline.s22plus_wdt_h0.watchdog_owner import require_wifi_interface
        require_wifi_interface(observation['plan'])
        return dict(permissions=pin(value.receipt_path), lan=observation)
    return pin(value.receipt_path)


def preflight(adapter,request,guard):
    from s22plus_native_adapter_v3 import image_identity
    guard();task=adapter.configuration(request)
    selected_profile(task['N']).image_binding(task['N'],artifact_bytes=True)
    if profile.backup_image(task['N']):
        from s22plus_mainline_backup_v1 import check_storage
        check_storage(adapter.directory)
    with adapter.original_android(request):pass
    registry.preflight_candidate(adapter.root,image_identity(request['N'],pin(adapter.directory/'operation.json')['sha256']))
    target.lane.revalidate_binding(task['lane'],source_topology=target.lane.SOURCE_TOPOLOGY)
    adapter.native_host(request).holders()
    folder=adapter.folder('preflight',create=True)
    from s22plus_v2_attended_registry import BV2_SCHEMA
    if task['N'].get('schema') == BV2_SCHEMA:
        ready=host_ready(task,folder,grant=read(verify(request['grant'])))
    else:
        ready=host_ready(task,folder)
    android=adapter.android(request,folder,guard)
    android.health()
    extra={}
    if needs_properties(task):
        properties=android.session_properties()
        previous=read(verify(read(verify(request['grant']))['preapproval']))
        require(properties['boot_id_sha256']==read(verify(previous['health']))['boot_id_sha256'] and
                session_precondition(task, properties),'last session health changed boot or failed LOW/temperature')
        extra['session_properties']=pin(folder/'session-properties.json')
        guard()
    publish(folder/'complete.json',dict(task=request['task'],host_configuration_verified=True,
        network_permissions=ready,health=pin(folder/'health.json'),**extra))


def readiness(root,task_path):
    """Named foreground D0: fresh fixed Android health, no control or payload."""
    from s22plus_native_host_v3 import NativeHost
    root=Path(root).resolve(strict=True);task_path=private_path(root,task_path)
    receipt=pin(task_path);task=read(task_path)
    with registry.target_session_lease(root):
        registry.require_no_f1_owner(root);validate_task(root,task,live=True)
        require(not (task_path.parent/'grant.json').exists(),'task already has a grant')
        folder=task_path.parent/('ready-'+uuid.uuid4().hex);folder.mkdir(mode=0o700)
        journal=Journal(task_path.parent/'journal')
        journal.append('readiness-start',task=receipt,directory=str(folder))
        def guard():
            require(pin(task_path)==receipt,'preapproval task changed')
            validate_task(root,task,live=True);registry.require_no_f1_owner(root)
        guard();target.lane.revalidate_binding(task['lane'],source_topology=target.lane.SOURCE_TOPOLOGY)
        NativeHost(read(verify(task['host_installation'])),folder/'host').holders()
        network=host_ready(task,folder)
        from s22plus_native_adapter_v3 import image_identity
        registry.preflight_candidate(root,image_identity(task['N'],receipt['sha256']))
        android=target.Android(task['adb'],task['target'],task['A'],folder,guard=guard)
        android.health()
        extra={}
        if needs_properties(task):
            # Both session and attended V2 tasks require the same device precondition.
            android.session_properties()
            extra['session_properties']=pin(folder/'session-properties.json')
        guard()
        result=publish(folder/'ready.json',dict(schema='s22plus-mainline-ready-v1',task=receipt,
            host_boot=host_boot(),observed_ns=clock(),health=pin(folder/'health.json'),
            network_permissions=network,device_controls=0,partition_transfers=0,**extra))
        journal.append('readiness-complete',result=result)
        return result


def validate_readiness(task,receipt,task_receipt,*,fresh):
    value=read(verify(receipt))
    properties_required=needs_properties(task)
    require(set(value)=={'schema','task','host_boot','observed_ns','health','network_permissions',
        'device_controls','partition_transfers'}|({'session_properties'} if properties_required else set()) and
        value['schema']=='s22plus-mainline-ready-v1' and
        value['task']==task_receipt and
        value['device_controls']==value['partition_transfers']==0,'preapproval readiness differs')
    require(Path(receipt['path']).parent.parent==Path(task_receipt['path']).parent,'readiness belongs elsewhere')
    if fresh:
        from s22plus_d0_receipt import require_returned
        require_returned(task_receipt,receipt)
    if fresh:require(value['host_boot']==host_boot() and
        0<=clock()-value['observed_ns']<=300_000_000_000,'preapproval health is stale or from another host boot')
    health=read(verify(value['health']))
    require(target.health_projection(health['captures'],task['target'],task['A'])==health,'preapproval raw health differs')
    if properties_required:
        properties=read(verify(value['session_properties']))
        require(target.session_projection(properties['capture'],health,value['health'])==properties and
                session_precondition(task, properties),'session device precondition is not met')
    if selected_profile(task['N']) is profile:
        from s22plus_v2_attended_registry import BV2_SCHEMA, bv2_observed_plan
        permissions = value['network_permissions']
        if task['N'].get('schema') == BV2_SCHEMA:
            require(set(permissions)=={'permissions','lan'}, 'missing BV2 LAN evidence')
            # Grant validation also runs on original-A recovery. Only admission
            # and candidate guards may need the delivery or LAN captures.
            if fresh:
                from mainline.s22plus_wdt_h0.watchdog_owner import require_wifi_interface
                plan = bv2_observed_plan(read(verify(task['N']['qualification'])), permissions['lan'],
                                         Path(receipt['path']).parent)
                require_wifi_interface(plan)
            permissions = permissions['permissions']
        access.raw.require_success(access.raw.load_handle(verify(permissions)))
    else:require(value['network_permissions'] is None,'loader comparison has no network setup')
    rows=Journal(Path(task_receipt['path']).parent/'journal').rows()
    require(any(r['event']=='readiness-complete' and r['data']['result']==receipt for r in rows),
        'readiness lacks its preapproval durable journal')
    return value


def open_grant(root,task_path,*,returned_approval,operator_statement,series_claim=None,goal_claim=None,
               session_approval=None):
    root=Path(root).resolve(strict=True);task_path=private_path(root,task_path)
    receipt=pin(task_path);task=read(task_path);validate_task(root,task,live=True)
    goal_child=profile.goal_topic(task['N']) is not None
    require((goal_claim is not None)==goal_child and not (goal_child and series_claim is not None),
            'wrong approval mode for mainline child')
    automatic=task.get('recovery_mode')=='automatic'
    require((session_approval is not None)==automatic,'an automatic task opens only from its session approval')
    if automatic:
        import s22plus_autonomous_cycle_v1 as cycle
        require(not goal_child and series_claim is None,'a session run is neither a goal child nor a series step')
        session=cycle.validate_session_approval(root,task_path.parent.parent,live=True)
        cycle.w3_qualified(root)   # rev135 Edit 3: sessions follow the closed, healthy W3 qualification
        require(pin(task_path.parent.parent/'session-approval.json')==session_approval and session['task']==receipt and
                returned_approval==operator_statement==session['grant_line'],'session approval differs')
    elif goal_child:
        require(returned_approval==operator_statement,'returned goal statement differs')
    else:
        require(returned_approval==tasks.approval_text(task,receipt) and type(operator_statement) is str and
                0<len(operator_statement.strip())<=4096 and 'MAINLINE GOAL' not in operator_statement.upper(),
                'actual returned operator task grant is required')
    import s22plus_mainline_series_v1 as series
    station_series = None
    if profile.m4_image(task['N']):
        from s22plus_mainline_m4_v1 import WATCHDOG_W12, WATCHDOG_W3, delivery, release, verify_predecessor, is_session
        version = release(task['N'])
        from s22plus_mainline_m4_v1 import V2_ATTENDED
        require((not automatic and version in (WATCHDOG_W3, *V2_ATTENDED) and version.previous is not None)
                or (automatic and is_session(version)), 'earlier M4 owners are consumed')
        require(task_path == root/version.owner/'task-1/task.json' and operator_statement == returned_approval and
                series_claim is None, 'M4 requires its one exact owner')
        _, value = delivery(root, version)
        if v2_mode(root, task) is not None:
            from s22plus_mainline_m4_v1 import SOAK
            if version in SOAK.values():
                require(not automatic and session_approval is None, 'SK02 requires the attended owner')
                predecessor=pin(root/version.previous_owner/'task-1/closed.json')
                require(predecessor['sha256']==version.previous,'SK02 predecessor changed')
                value=dict(value,predecessor=predecessor)
            previous = read(verify(value['predecessor']))
            prior = read(verify(previous['task']))
            require(goal_claim is None and
                    task['target'] == prior['target'] and task['lane'] == prior['lane'] and task['A'] == prior['A'],
                    'V2 study requires the exact predecessor and original A')
        if automatic:
            # A session candidate's predecessor is the closed run its registration names.
            verify_predecessor(root, task_path.parent.parent, pin(root/version.previous_owner/'task-1/closed.json'), version)
        else:
            verify_predecessor(root, task_path.parent.parent, value['predecessor'], version)
    if profile.backup_image(task['N']):
        from s22plus_mainline_backup_v1 import AP, original_predecessor, check_storage, OWNER
        require(task['N']['ap']['sha256']==AP,'only the fresh route AP is eligible')
        require(task_path==root/OWNER/'task-1/task.json' and operator_statement==returned_approval and series_claim is None,
                'backup requires the exact new attended statement and owner')
        original_predecessor(root,task_path.parent.parent)
        check_storage(task_path.parent)
    if profile.ro_pid1(task['N']):
        require(task_path == profile.RO_PID1_OWNER/'task-1/task.json' and series_claim is None and
                operator_statement.strip()==returned_approval,'one exact attended PID1 operation required')
        require(pin(profile.RO_PID1_PREDECESSOR)['sha256']==profile.RO_PID1_PREDECESSOR_SHA,
                'PID1 predecessor closure changed')
    if profile.station_board(task['N']):
        require(series_claim is not None, 'MAC station candidates require the returned attended series approval')
        claim = read(verify(series_claim))
        station_series, _, approval = series.approved(root, claim['series'])
        require(station_series['schema'] in series.STATION_SCHEMAS and operator_statement == approval['approval']
                and receipt['path'] == str(task_path.parent.parent/'task-1/task.json'),
                'station series approval differs')
    if series_claim is not None or 'MAINLINE SERIES' in operator_statement.upper():
        # A series approval opens a grant only for a task its series already claimed.
        series.claimed_for(root,series_claim,receipt,operator_statement,task)
    with registry.target_session_lease(root):
        registry.require_no_f1_owner(root)
        if v2_mode(root, task) is not None and automatic:
            require(pin(cycle.Cycle(root).last_healthy_closed()) == value['predecessor'],
                    'V2 predecessor is no longer current')
        if ufs_write(task['N']):
            # Every V17 task lives at outputs/<run>/task-1, where the lane scan finds its closure.
            require(task_path.name=='task.json' and task_path.parent.name=='task-1' and
                task_path.parent.parent.parent==root/'workspace/private/outputs','a V17 task lives at outputs/<run>/task-1')
            # Any closed V17 run that stopped on a mismatch or foreign content stops the lane.
            stopped=series.lane_stopped(root)
            require(stopped is None,'a V17 run stopped on a mismatch or foreign content (%s); no further write run'%stopped)
        rows=Journal(task_path.parent/'journal').rows()
        require(rows and rows[-1]['event']=='readiness-complete','latest preapproval observation did not finish')
        ready=rows[-1]['data']['result'];validate_readiness(task,ready,receipt,fresh=True)
        now=clock()
        if station_series is not None:
            require(host_boot() == station_series['host_boot']
                    and now + task['seconds'] * 1_000_000_000 <= station_series['expires_ns'],
                    'station session has insufficient time for the full operation and recovery')
        grant = dict(schema=SCHEMA,task=receipt,directory=str(task_path.parent),
            host_boot=host_boot(),opened_ns=now,deadline_ns=now+task['seconds']*1_000_000_000,
            operation_budget=1,recovery_mode='automatic' if automatic else 'attended',operator_statement=operator_statement,
            returned_approval=returned_approval,preapproval=ready)
        if automatic:
            grant['session_claim']=session_approval
        if goal_child:
            import s22plus_mainline_goal_v1 as goal
            grant['goal_claim']=goal_claim
            goal.guard(root,receipt,grant)
        if station_series is not None:
            grant['station_series_claim'] = series_claim
            series.guard_station_grant(root, receipt, grant)
        return publish(task_path.parent/'grant.json', grant)


def prepare(root,output,image,retained_task):
    """H0: reuse target/recovery provenance; live checks occur in the owner."""
    root=Path(root).resolve(strict=True);output=private_path(root,output,exists=False)
    previous=read(private_path(root,retained_task));image=read(private_path(root,image))
    selected_profile_value=selected_profile(image)
    require(not output.exists(),'fresh mainline task directory required')
    selected_profile_value.image_binding(image,artifact_bytes=True)
    selected={k:previous[k] for k in ('target','lane','host_installation','recovery_evidence')}
    ident=str(uuid.uuid4())
    ordinary_cue = (profile.scm_board(image) and profile.SCM_CUE_ADOPTION in read_bytes(root/profile.SCM_POLICY)
                    or profile.max77705_board(image) or profile.max77705_route_board(image))
    task=dict(selected,schema=selected_profile_value.TASK_SCHEMA,N=image,E=None,A=tasks.android_artifact(root),
        adb=pin(Path('/usr/bin/adb').resolve(strict=True),maximum=32*1024*1024),
        odin=read(root/tasks.PROFILE)['transport']['odin'],review=capability(root,selected=selected_profile_value,image=image,ordinary_cue=ordinary_cue),
        operations=[selected_profile_value.OPERATION],seconds=task_seconds(image,selected_profile_value),
        operation_budget=1,recovery_mode='automatic' if session_image(image) else 'attended',reentry=False,hud=False,
        usb_reconnect=False,admission=None,prior_terminal=None,runtime_scope=image['runtime_sources'])
    if selected_profile_value is profile:
        task['mainline_access']=dict(uuid=ident,name='s22plus-mainline-'+ident,
            nmcli=pin(Path('/usr/bin/nmcli').resolve(strict=True)),ip=pin(Path('/usr/sbin/ip').resolve(strict=True)))
        manifest=profile.image_binding(image)
        if profile.codec.has_ssh(manifest):task['mainline_access']['ssh']=pin(Path('/usr/bin/ssh').resolve(strict=True))
    validate_task(root,task)
    if task.get('recovery_mode')=='automatic':
        session_authority(root)
    output.mkdir(mode=0o700);Journal(output/'journal');receipt=publish(output/'task.json',task)
    # Source provenance is ordinary private preparation output, not a new
    # authority gate. Preserve the bytes named by the review before effects.
    snapshot=[]
    sources = source_paths(root,selected_profile_value,image=image,ordinary_cue=ordinary_cue)
    for source in (*sources,Path(task['review']['path']),
                   *([Path(image['capability']['path'])] if candidate_v2(image) else [])):
        destination=output/'source-snapshot'/source.relative_to(root)
        destination.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        shutil.copyfile(source,destination);os.chmod(destination,0o400)
        original=pin(source);retained=pin(destination)
        require(all(original[k]==retained[k] for k in ('size','sha256')),'source snapshot changed during copy')
        snapshot.append(dict(original=original,retained=retained))
    publish(output/'source-snapshot.json',dict(task=receipt,review=task['review'],sources=snapshot))
    publish(output/'proposal.json',dict(task=receipt,approval=tasks.approval_text(task,receipt),
        grants_device_authority=False,device_actions=0))
    return receipt


def close_task(root,task_path):
    """H0-only rederivation/publication after exact original-A health."""
    from s22plus_native_adapter_v3 import Adapter
    from s22plus_native_session_v3 import Session
    root=Path(root).resolve(strict=True);task_path=private_path(root,task_path)
    task_pin=pin(task_path);task=read(task_path);selected=selected_profile(task['N'])
    validate_task(root,task,live=True,recovery=True,require_android=False)
    folder=task_path.parent;grant=pin(folder/'grant.json')
    tasks.validate_grant(task,read(verify(grant)),Path(grant['path']))
    operations=sorted(folder.glob('operation-*/operation.json'))
    require(len(operations)==1,'comparison task has no unique operation')
    operation=operations[0];request=read(operation)
    require(request['task']==task_pin and request['grant']==grant and request['operation']==selected.OPERATION,
            'close does not belong to the original comparison task')
    session=Session(root,operation.parent,Adapter(root,operation.parent))
    terminal=session.repair_close()
    require(terminal['terminal_state']=='ANDROID_CLOSED_HEALTHY' and terminal['research_closed'] is True,
            'task lacks raw-proved original-A health')
    registry.require_no_f1_owner(root)
    terminal_pin=pin(operation.parent/'terminal.json')
    def retain(name,value):
        path=folder/name
        if path.exists():
            require(read(path)==value,'retained close artifact differs: '+name)
            return pin(path)
        return publish(path,value)
    captures=[]
    for path in sorted(folder.rglob('*.capture.json')):
        handle=access.raw.load_handle(path)
        access.raw.read_stdout(handle,maximum=max(handle.stdout['size'],1))
        access.raw.read_stderr(handle,maximum=max(handle.stderr['size'],1))
        captures.append(dict(receipt=pin(path),returncode=handle.returncode,timed_out=handle.timed_out))
    raw_index=retain('raw-index.json',dict(schema='s22plus-comparison-raw-index-v1',captures=captures))
    rows=session.rows();effects=[r for r in rows if r['event']=='effect-intent']
    transfers=[r for r in effects if r['data']['action']=='transfer']
    a=[r for r in transfers if r['data']['role']=='A'];n=[r for r in transfers if r['data']['role']=='N']
    require(len(a)==1 and len(n)<=1 and len(a)+len(n)==len(transfers),'comparison transfer count differs')
    opened=read(verify(grant))['opened_ns']
    def event(label,kind,step):
        matches=[r for r in rows if r['event']==kind and r['data'].get('step')==step]
        require(len(matches)<=1,'duplicate timeline transition')
        if not matches:return dict(event=label,seconds=None,status='NOT_PROVED')
        row=matches[0]
        return dict(event=label,seconds=(row['boottime_ns']-opened)/1e9,
                    journal=pin(session.journal.directory/f"{row['sequence']:04d}.json"))
    # The final durable session row supplies a stable end even if publication
    # stops between these H0 artifacts. A retry rederives and retains bytes.
    ended=rows[-1]['boottime_ns']
    timeline=retain('timeline.json',dict(schema='s22plus-canonical-timeline-v1',events=[
        dict(event='live_session_start',seconds=0,grant=grant),
        event('candidate_flash_start','effect-intent','install-native-first'),
        event('candidate_flash_done','step-complete','install-native-first'),
        event('candidate_boot_ready','step-complete',selected.SELECTION),
        event('rollback_flash_start','effect-intent',a[0]['data']['step']),
        event('rollback_flash_done','step-complete',a[0]['data']['step']),
        event('rollback_boot_ready','step-complete',terminal['terminal_step']),
        dict(event='live_session_end',seconds=(ended-opened)/1e9,status='DURABLE_SESSION_CLOSE')]))
    result_key='mainline' if selected is profile else 'loader_android'
    value=dict(schema='s22plus-comparison-task-closed-v1',task=task_pin,grant=grant,operation=pin(operation),
        current_android_terminal=terminal_pin,terminal_state=terminal['terminal_state'],
        scientific_status=terminal[result_key]['status'],recovered=terminal['recovered'],
        closed_boottime_ns=ended,original_N_transfers_total=len(n),original_A_transfers_total=len(a),
        device_controls_total=sum(r['data']['action'] in ('download','mainline-download') for r in effects)+
                              sum(r['event']=='ml030-return-intent' for r in rows),
        automatic_recovery_proved=False,native_admitted=False,raw_captures=raw_index,canonical_timeline=timeline,
        source_binding=task['review'],source_snapshot=pin(folder/'source-snapshot.json'),
        device_actions_by_closure=0,journal_rows=len(rows),journal_tail=pin(session.journal.directory/f'{len(rows)-1:04d}.json'))
    return retain('closed.json',value)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=profile.ROOT)
    sub=parser.add_subparsers(dest='command',required=True)
    prep=sub.add_parser('prepare');prep.add_argument('image',type=Path);prep.add_argument('retained_task',type=Path)
    prep.add_argument('output',type=Path)
    ready=sub.add_parser('ready');ready.add_argument('task',type=Path)
    ready.add_argument('--attempt')
    close=sub.add_parser('close');close.add_argument('task',type=Path)
    grant=sub.add_parser('grant');grant.add_argument('task',type=Path)
    grant.add_argument('--returned-approval',required=True);grant.add_argument('--operator-statement',required=True)
    args=parser.parse_args()
    if args.command=='ready' and args.attempt is not None:
        from s22plus_d0_receipt import run
        result=run(args.root,args.task,args.attempt,readiness)
        print(canonical(result).decode(),end='')
        return
    result=(prepare(args.root,args.output,args.image,args.retained_task) if args.command=='prepare' else
        readiness(args.root,args.task) if args.command=='ready' else
        close_task(args.root,args.task) if args.command=='close' else open_grant(
            args.root,args.task,returned_approval=args.returned_approval,operator_statement=args.operator_statement))
    print(canonical(result).decode(),end='')


if __name__=='__main__':main()
