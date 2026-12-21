"""Exact attended FYG8 service-file owner and evidence. No standalone device commands."""
from pathlib import Path
from typing import NamedTuple

from s22plus_native_records_v3 import Journal, host_boot, pin, publish, read, require, verify

SCHEMA = 's22plus-mainline-m4-service-file-image-v1'
AP = '4ef3cc6c5d826ffee22888c8d6660d9e324acb568654df3502e671f324028a77'
SEALED = '8e85df886e824eb837ec0e0cc5f0e8cdd8f37b95d37579f8a19ca086372f03eb'
PREVIOUS = '90049d90193ed88c70e603469dcd98129c1aaccd56f60b4498efc60c8c8e84b8'
OWNER = 'workspace/private/outputs/s22plus-m4-service-attended-h0-20261205-1'
DELIVERY = 'workspace/private/outputs/s22plus-m4-candidate-r3-hM256i3f/delivery.json'
REVIEW = 'workspace/public/src/device-action/bindings/s22plus_mainline_m4_service_v1_review.json'
SCOPE = 'S22PLUS_FYG8_M4_ONE_SERVICE_FILE_TWO_BOOTS'
STATUS = 'AUTHENTICATED_SERVICE_FILE_RETAINED'
BASE = 'workspace/public/src/'
CANDIDATE_SOURCES = tuple(BASE + p for p in (
    'mainline/s22plus_root_handoff_h0/m4_collect.py',
    'mainline/s22plus_root_handoff_h0/m4_readback.py',
    'mainline/s22plus_root_handoff_h0/resident/local_network_ram.inc',
    'mainline/s22plus_installed_network_h0/service_readback.c',
    'mainline/s22plus_installed_network_h0/service_readback.py',
    'mainline/s22plus_installed_network_h0/lease_notice.go',
    'mainline/s22plus_installed_network_h0/local_readback_owner.py',
    'mainline/s22plus_installed_network_h0/lan.py',
    'mainline/s22plus_installed_network_h0/pass_fd.py',
    'mainline/s22plus_installed_network_h0/payload.py',
    'mainline/s22plus_installed_network_h0/serve.c',
    'mainline/s22plus_installed_network_h0/ssh_proof.c',
    'mainline/s22plus_installed_network_h0/check_lease.c',
    'mainline/s22plus_installed_network_h0/station',
    'mainline/s22plus_installed_network_h0/lease',
    'mainline/s22plus_root_handoff_h0/resident/build_m4_handset_io.py',
    'mainline/s22plus_root_handoff_h0/m4_control.py',
    'mainline/s22plus_native_data_backup_h0/receive_tls.py',
    'mainline/s22plus_native_data_backup_h0/model_receive.py',
    'native-init/s22plus_fyg8_max77705_result_parser.inc.c',
    'mainline/s22plus_canary_h0/max77705_route_record.py',
    'mainline/s22plus_root_handoff_h0/resident/m4_handset_init.c',
    'mainline/s22plus_root_handoff_h0/resident/m4_handset_io.c',
    'mainline/s22plus_root_handoff_h0/resident/m4_handset_io.h',
    'mainline/s22plus_root_handoff_h0/resident/m4_installed_service.inc',
    'mainline/s22plus_root_handoff_h0/resident/m4_control.go',
    'mainline/s22plus_root_handoff_h0/resident/build_m4_ufs.py',
    'mainline/s22plus_root_handoff_h0/resident/m4_ufs_gate.patch',
    'mainline/s22plus_root_handoff_h0/resident/m4_boot_media.patch',
    'mainline/s22plus_root_handoff_h0/resident/m4_window_controller.patch',
    'mainline/s22plus_root_handoff_h0/resident/m4_write_window.h',
    'mainline/s22plus_root_handoff_h0/resident/m4_boot_media.h',
    'mainline/s22plus_root_handoff_h0/resident/m4_window_controller.h',
))
SOURCES = CANDIDATE_SOURCES + tuple(BASE + 'scripts/revalidation/' + p + '.py' for p in (
    's22plus_installed_lan_observation_v1', 's22plus_mainline_m4_v1', 's22plus_mainline_backup_v1', 's22plus_mainline_m2_v1',
    's22plus_mainline_smp_v1', 's22plus_mainline_base_v1', 's22plus_wifi_odin_preflight_v1',
))


class Release(NamedTuple):
    schema: str
    ap: str
    seal: str
    delivery: str
    owner: str
    previous: str
    previous_owner: str
    scope: str
    review: str
    status: str


WARM = Release(SCHEMA, AP, SEALED, DELIVERY, OWNER, PREVIOUS,
               'workspace/private/outputs/s22plus-file-calibration-attended-h0-20261205-1', SCOPE, REVIEW, STATUS)
COLD = Release('s22plus-mainline-m4-cold-readback-image-v1',
               'a324295f4be1cbbeeea17ee4801589c937dce7f91e98f7ec55b17d06bec20cb0',
               '484a276a6df19cae19dd48a7d56bf79bf09296b9ef7873bb9501ebe4927284bf',
               'workspace/private/outputs/s22plus-m4-readback-h0-4UkHSrXm/qualified-delivery.json',
               'workspace/private/outputs/s22plus-m4-cold-readback-attended-h0-20261205-1',
               'e3ec226f5ef90b76f3a0a786911bf56641d301dbc22d4afc5287e7850f8ca84c', OWNER,
               'S22PLUS_FYG8_M4_COLD_READBACK_ONLY',
               'workspace/public/src/device-action/bindings/s22plus_mainline_m4_cold_readback_v1_review.json',
               'AUTHENTICATED_COLD_SERVICE_FILE_READBACK')


LOCAL = Release('s22plus-mainline-local-lan-service-image-v1',
                '7aea4695df286f4390170b28fc31808bba159a8fe047c2c06f3cf554bcce9b5f',
                '3ec9cdef5ab540e19e42148fc91b4787f1d107ccbd9f464a655d87cde62840eb',
                'workspace/private/outputs/s22plus-local-lan-service-vm-WwHO0PiL/verified-delivery.json',
                'workspace/private/outputs/s22plus-local-lan-service-attended-h0-20261205-1',
                'e30a61e55a3539b194383d9c321749b90c6703c02427028fd0fdf15986075e29', COLD.owner,
                'S22PLUS_FYG8_LOCAL_LAN_SERVICE_READBACK',
                'workspace/public/src/device-action/bindings/s22plus_mainline_local_lan_service_v1_review.json',
                'AUTHENTICATED_INSTALLED_LOCAL_SERVICE_LAN_READBACK')


REPLY = Release('s22plus-mainline-local-lan-reply-image-v1',
                'b767db082399f596fbbd1d56dda29e0d47ad34be279a9071b5c4036549974b33',
                'b53bbe6db9abaf48606547e8366387f2e98fe0daca5440f9e2ed71b95b5695ae',
                'workspace/private/outputs/s22plus-lan-reply-vm-tSmt9TAj/verified-delivery.json',
                'workspace/private/outputs/s22plus-lan-reply-attended-h0-20261205-1',
                'c9a8c1586d4e930fb507d85932ed70ec8e4a42dab24068fc21ddd980d8065f95', LOCAL.owner,
                'S22PLUS_FYG8_LOCAL_LAN_REPLY_READBACK',
                'workspace/public/src/device-action/bindings/s22plus_mainline_local_lan_reply_v1_review.json',
                LOCAL.status)
APT = Release('s22plus-mainline-official-apt-image-v1',
              '8c0993feb74d4ab56073621a9d8d8b2d02cbe789683b3033db8b909bde80a4a9',
              '8bde54cc6dd10812d0e77ebf42c900d1257d64db75a45e86a360ae2a43d4310e',
              'workspace/private/outputs/s22plus-apt-handset-h0-flip0CGm/delivery.json',
              'workspace/private/outputs/s22plus-official-apt-attended-h0-20261205-1',
              '67b9b926e1f9e404ae1862dd1f4b11b9059a089da6bb8d7325a2114eefd5747a', REPLY.owner,
              'S22PLUS_FYG8_INSTALLED_OFFICIAL_APT_SERVICE',
              'workspace/public/src/device-action/bindings/s22plus_mainline_official_apt_v1_review.json',
              'AUTHENTICATED_REBOOTED_INSTALLED_APT_HTTP')
APT_RAM = Release('s22plus-mainline-official-apt-ram-link-image-v1',
                  'b5396034424e389cabfbf71867a11babb3b5abd98be59bfcf04d728c1698888f',
                  '98a523f7a1e605f2b335cfa9952ed657021eb060bb915d24c423df234f90ffc0',
                  'workspace/private/outputs/s22plus-apt-ram-link-oiwheyxf/delivery.json',
                  'workspace/private/outputs/s22plus-apt-ram-link-attended-h0-20261206-1',
                  '2330be937338d90c84d4e917a12153b554273e97c2a63ab587edd3bba2829722', APT.owner,
                  'S22PLUS_FYG8_OFFICIAL_APT_RAM_INTERPRETER',
                  'workspace/public/src/device-action/bindings/s22plus_mainline_apt_ram_link_v1_review.json',
                  APT.status)
APT_STAGES = Release('s22plus-mainline-readonly-apt-stages-v1',
                     'a5ac80733b11ec9baddea5ef2ea07eba5f98161028d3835fd6ab550715fefa03',
                     '4cd289974f746f972ddb361b6c52c3e5f72f59b6437493ac0b599e7bebfc64a7',
                     'workspace/private/outputs/s22plus-apt-stages-kstwfCz4/delivery.json',
                     'workspace/private/outputs/s22plus-apt-stages-attended-h0-20261206-1',
                     'eedfb2daf0fa870a5edfeb53f59ea9b9ddbf4cc8d21307b43bee20afe480be86', APT_RAM.owner,
                     'S22PLUS_FYG8_READONLY_APT_STAGES',
                     'workspace/public/src/device-action/bindings/s22plus_mainline_apt_stages_v1_review.json',
                     'AUTHENTICATED_READONLY_APT_STAGES')
APT_STAGE_SOURCE = BASE+'mainline/s22plus_root_handoff_h0/apt_stages.py'
APT_INSTALL = Release('s22plus-mainline-staged-apt-install-v1',
                      '87798b997c64f5c978150521c6ac0e705265d3d8e88fd72c0f0f793fceee6cfd',
                      'fcac451386a5bf643be7204832ed82545c4096e4efe4f88a954b0c67b8a6de32',
                      'workspace/private/outputs/s22plus-apt-install-staged-F9wHL6sT/delivery.json',
                      'workspace/private/outputs/s22plus-apt-install-staged-attended-h0-20261206-1',
                      '255f0797788e9621bf79052c7882e31b386ce8826c679a2f9068c483b01026b1', APT_STAGES.owner,
                      'S22PLUS_FYG8_STAGED_APT_INSTALL',
                      'workspace/public/src/device-action/bindings/s22plus_mainline_staged_apt_install_v1_review.json',
                      APT.status)
APT_STAGE8 = Release('s22plus-mainline-apt-stage8-result-v1',
                     'ea578259d57d6ee4f44bf08865ebf261ed0c54699929ee5b8d05a59687c14434', '5b1768b4d214567c1a053df00ad8fd17653ed18cd73c0c41dcf70828df38ef44',
                     'workspace/private/outputs/s22plus-apt-stage8-result-F3Cc7EFV/delivery.json',
                     'workspace/private/outputs/s22plus-apt-stage8-result-attended-h0-20261206-1',
                     '6dd3791cbf5414f8f86e11d3bf7bf2e7842e646ae1ba0e6af3395cf2b0f5bb05', APT_INSTALL.owner,
                     'S22PLUS_FYG8_APT_STAGE8_RESULT',
                     'workspace/public/src/device-action/bindings/s22plus_mainline_apt_stage8_result_v1_review.json',
                     APT.status)
STAGED_INSTALLS = (APT_INSTALL, APT_STAGE8)
APT_RELEASES = (APT, APT_RAM, APT_STAGES, *STAGED_INSTALLS)
SERVICE_BOOT = Release('s22plus-mainline-cold-lighttpd-v1',
                       '5e673941c50e2faae2c1bc628e82dfc14da7e9fe78d8618504288f0b575641e4', '638b3f25b1339492825799809d4cdd38bc1ab71bd4380c3df577c50d4124666d',
                       'workspace/private/outputs/s22plus-cold-service-7jcVseYz/qualified-delivery.json',
                       'workspace/private/outputs/s22plus-cold-service-attended-h0-20261206-1',
                       'ae6db41f32f29689ce8be6d76774e29fe29406558df772d6e3334fb6ec47dc74', APT_STAGE8.owner,
                       'S22PLUS_FYG8_COLD_LIGHTTPD_HTTP',
                       'workspace/public/src/device-action/bindings/s22plus_mainline_cold_lighttpd_v1_review.json',
                       'AUTHENTICATED_COLD_READONLY_SYSV_HTTP')
SERVICE_STAGES = Release('s22plus-mainline-cold-lighttpd-stages-v1',
                         '11ab58498078bedcf9c72b41aff3c24aa724e0a73bd2c500bf43631bc0ac0031', 'e020c7c90f274c6e080dd47c6c34138066225bff14c2b47be4b5d5be19da1d3b',
                         'workspace/private/outputs/s22plus-cold-stages-h0-20261206/qualified-delivery.json',
                         'workspace/private/outputs/s22plus-cold-stages-attended-h0-20261206-1',
                         'c0c422d485a913b53d460e551acc5558486756c491021329560f2fef41e2a648', SERVICE_BOOT.owner,
                         'S22PLUS_FYG8_COLD_LIGHTTPD_PROGRESS',
                         'workspace/public/src/device-action/bindings/s22plus_mainline_cold_stages_v1_review.json',
                         SERVICE_BOOT.status)
TREE_VERDICT = Release('s22plus-mainline-cold-tree-verdict-v1',
                       '0253f5ebc7ba353e36d14d6db22497de68fdafd5428649a2cbfee18fb9ae6cf8', '25ec2b799784aa1d387d333200f206b64b2abad2cb1303bd67b2c9ce3bafe4f0',
                       'workspace/private/outputs/s22plus-cold-verdict-h0-20261206/qualified-delivery.json',
                       'workspace/private/outputs/s22plus-cold-verdict-attended-h0-20261206-1',
                       '4225ede8522b9d43985ce0fcf8b070529a328f0da5bd7907209c1b64fe4d2e2f', SERVICE_STAGES.owner,
                       'S22PLUS_FYG8_COLD_TREE_VERDICT',
                       'workspace/public/src/device-action/bindings/s22plus_mainline_cold_verdict_v1_review.json',
                       SERVICE_STAGES.status)
DEPEND_SERVICE = Release('s22plus-mainline-depend-service-v1',
                         'e8dd839b9a17b18aee31503229462cf9a96a2a0389d1a5208c2e0d1a519a38f3', 'b023cf92086a4ee45908d8e314b6cbf41c0039baeac84c85bb775a3c8c9bf1c8',
                         'workspace/private/outputs/s22plus-depend-service-h0-20261206/qualified-delivery.json',
                         'workspace/private/outputs/s22plus-depend-service-attended-h0-20261206-1',
                         'f93df2ec980413d2e72af85abedabcd64a994942e6a30c2a214839ba86ed98eb', TREE_VERDICT.owner,
                         'S22PLUS_FYG8_OBSERVED_DEPEND_SERVICE',
                         'workspace/public/src/device-action/bindings/s22plus_mainline_depend_service_v1_review.json',
                         TREE_VERDICT.status)
PAIR_SERVICE = Release('s22plus-mainline-pair-service-v1',
                       'f5d8c9455b82d1e1efd746175d75b3e90f79875f95943493b7fd79ed6752426d', 'b1ccc0532281876bd1fcd9fa4f8cc657af8afcc6f9a4ecbee36ea46be6fbb6dd',
                       'workspace/private/outputs/s22plus-pair-service-h0-20261206/qualified-delivery.json',
                       'workspace/private/outputs/s22plus-pair-service-attended-h0-20261206-1',
                       'fb9b8590a5704460f652c81d6103e3141cecf3e2af8582a8a43b1b8263c95520', DEPEND_SERVICE.owner,
                       'S22PLUS_FYG8_OBSERVED_PAIR_SERVICE',
                       'workspace/public/src/device-action/bindings/s22plus_mainline_pair_service_v1_review.json',
                       DEPEND_SERVICE.status)
LOCAL_REBOOT = Release('s22plus-mainline-local-reboot-v1',
                       'afcd1fc8a3e437dc37d7aeb96953e7ac7def5e4a72f481d9b1da677eb18ee9a8', '25de5dcfd1cfe0fc078cc62ad3001bae8294621dd38f5f4b6e3c8b31b6e51b1c',
                       'workspace/private/outputs/s22plus-local-reboot-h0-20261206/qualified-delivery.json',
                       'workspace/private/outputs/s22plus-local-reboot-attended-h0-20261206-1',
                       '9ecf0c9dde946a4d575538c98c481f9a756a98e7501e1f16ec5a582d9ca830d9', PAIR_SERVICE.owner,
                       'S22PLUS_FYG8_LOCAL_REBOOT_HTTP_SSH',
                       'workspace/public/src/device-action/bindings/s22plus_mainline_local_reboot_v1_review.json',
                       'AUTHENTICATED_LOCAL_REBOOT_SYSV_HTTP_SSH')
PC_POWER = Release('s22plus-mainline-pc-power-v1', 'c794b414600a9e2e59a877e47a1b83a64ecf1aa7e757372c76926ba869c10170', 'd452b2fe925a69b9ab4a1db2afac8af00f062fba930c8012b753b78c95b44faf',
                   'workspace/private/outputs/s22plus-pc-power-h0-20261206/qualified-delivery.json',
                   'workspace/private/outputs/s22plus-pc-power-attended-h0-20261206-1',
                   '25bbe58c573a3b53b11c9c157aee0765b490856bb8d84539251e2eb733a599a7', LOCAL_REBOOT.owner,
                   'S22PLUS_FYG8_PC_USB_SERVICE_POWER',
                   'workspace/public/src/device-action/bindings/s22plus_mainline_pc_power_v1_review.json',
                   'PC_USB_SERVICE_POWER_180S')
PC_TEN = Release('s22plus-mainline-pc-power-ten-v1', '0e17e0abb5c30a8bb93a04a91b055af2616447b64d8af2b12c225666d879a23b', 'b4500584c0b63f8b5e2fcc7fdac1f76e00a36964293af55a8313da9830d63f1f',
                 'workspace/private/outputs/s22plus-pc-ten-h0-20261207/qualified-delivery.json',
                 'workspace/private/outputs/s22plus-pc-ten-attended-h0-20261207-1',
                 'cf299298e614b89f3501c92bd2a9a1a8903f8649d8cd2b38b7228e452a97eea9', PC_POWER.owner,
                 'S22PLUS_FYG8_PC_USB_TEN_MINUTES',
                 'workspace/public/src/device-action/bindings/s22plus_mainline_pc_ten_v1_review.json',
                 'PC_USB_SERVICE_POWER_600S')
PC_THIRTY = Release('s22plus-mainline-pc-power-thirty-v1', '04851476649547ae3aceb1bd486c7c51a30fca6b9c731834afed70474aed34c5', '683ed50d315454c56f0d9726be3ed7513475c945fc36c9c75f01d183fcbd96ba',
                    'workspace/private/outputs/s22plus-pc-thirty-h0-20261207/qualified-delivery.json',
                    'workspace/private/outputs/s22plus-pc-thirty-attended-h0-20261207-1',
                    '7a3339ce248755a67ed24d2862b8c68b1dd8588d2c4111372a79c0e0e9342bbc', PC_TEN.owner,
                    'S22PLUS_FYG8_PC_USB_THIRTY_MINUTES',
                    'workspace/public/src/device-action/bindings/s22plus_mainline_pc_thirty_v1_review.json',
                    'PC_USB_SERVICE_POWER_1800S')
PC_HOUR = Release('s22plus-mainline-pc-power-hour-v1', '8d25c5e1968a2bb93791eccd3b8d8fc0abe17faf358fadfda35ded8307a72f5f', '92c1d4bd1255ceda9650b59a01686f20d447491df8a430de70acd12d6187977d',
                  'workspace/private/outputs/s22plus-pc-hour-h0-20261207/qualified-delivery.json',
                  'workspace/private/outputs/s22plus-pc-hour-attended-h0-20261207-1',
                  '641b31fed2acc0ccc6ff78489caf03dcf1eeb655854b210595575fad970a591e', PC_THIRTY.owner,
                  'S22PLUS_FYG8_PC_USB_ONE_HOUR',
                  'workspace/public/src/device-action/bindings/s22plus_mainline_pc_hour_v1_review.json',
                  'PC_USB_SERVICE_POWER_3600S')
PC_WATCH = Release('s22plus-mainline-pc-watch-rehearsal-v1', 'c8c477e45b9f24d9536171c895cfb9dc3c3fee7b0044138cdab6f512d00b8ece', '4ca3f2b231c0c9992120ffadc761ae87403db35b3a75f18950d2f04679ef3c4c',
                   'workspace/private/outputs/s22plus-pc-watch-h0-20261207/delivery.json',
                   'workspace/private/outputs/s22plus-pc-watch-attended-h0-20261207-1',
                   'ce18659329d28869ef58e2c938fd4aef39922587dd379f4b16b3296423c7bb3d', PC_HOUR.owner,
                   'S22PLUS_FYG8_SHORT_SENSOR_LOSS_REHEARSAL',
                   'workspace/public/src/device-action/bindings/s22plus_mainline_pc_watch_v1_review.json',
                   'AUTHENTICATED_REHEARSAL_PARK_MARKER')
PC_SUPPLY = Release('s22plus-mainline-dispcc-supply-v1', '43c051228a7357fad9a7fe8898255cd8785353541ef8fcdb6e71e551ed215606', '27b997d14a528cd881c856d54446a639437aae1c7c1f0bf06f2197da6b294418',
                    'workspace/private/outputs/s22plus-oled-supply-h0-20261207-r2/delivery.json',
                    'workspace/private/outputs/s22plus-oled-supply-attended-h0-20261207-1',
                    '1553f60b2c4493b168e697bdc677baa56679a61a9e30de716a8f10170a9627dc', PC_WATCH.owner,
                    'S22PLUS_FYG8_SHORT_DISPCC_SUPPLY_SNAPSHOT',
                    'workspace/public/src/device-action/bindings/s22plus_mainline_dispcc_supply_v1_review.json',
                    'AUTHENTICATED_G0Q_DISPCC_SAMPLE')
PC_PANEL_OFF = Release('s22plus-mainline-dsi0-panel-off-v1',
                       '0c7770767421f873ee89c8f14e0002f824832630ffe33381fd3ce71228895be2',
                       'fe535f4bc02260b9759421c4748358110ddbd61fd4fec15404eb91f2641abe13',
                       'workspace/private/outputs/s22plus-oled-off-h0-20261207/r2/delivery.json',
                       'workspace/private/outputs/s22plus-oled-off-attended-h0-20261208-1',
                       '848b8e233c59efaa7590ce3aa9e2c3521546795a79e42415179845a9503a34ff', PC_SUPPLY.owner,
                       'S22PLUS_FYG8_SHORT_DSI0_PANEL_OFF',
                       'workspace/public/src/device-action/bindings/s22plus_mainline_dsi0_panel_off_v1_review.json',
                       'AUTHENTICATED_G0Q_DSI0_OFF_SEQUENCE')
# PC_PANEL_OFF is a closed run (NO_PROOF, autorefresh skip); it stays registered for historical verification.
# Its successor drains the inherited INTF1 autorefresh first and reports PANELOFF3.
PC_PANEL_OFF_DRAIN = Release('s22plus-mainline-dsi0-panel-off-drain-v1',
                             '85ff338275012bf9d904cc2d86ee81611310169bc9fbf548a100f87961f7affb',
                             'b206bb2a0acaa54aedb9338a38e29152d9fa3a300e14558afc160ff87fc4ee96',
                             'workspace/private/outputs/s22plus-oled-off-h0-20261207/r4/delivery.json',
                             'workspace/private/outputs/s22plus-oled-off-attended-h0-20261208-2',
                             '56945fc84380198513ea48038e143c373899abf9b055a4dc6be8539c04ae8437', PC_PANEL_OFF.owner,
                             'S22PLUS_FYG8_SHORT_DSI0_PANEL_OFF_DRAIN',
                             'workspace/public/src/device-action/bindings/s22plus_mainline_dsi0_panel_off_drain_v1_review.json',
                             'AUTHENTICATED_G0Q_DSI0_OFF_SEQUENCE')
PANEL_OFF_RELEASES = (PC_PANEL_OFF, PC_PANEL_OFF_DRAIN)
# Each panel-off release decodes its evidence with the decoder it ran with: r2 PANELOFF2 is retained as panel_off_v1.
PANEL_OFF_DECODER = {PC_PANEL_OFF: 'v1', PC_PANEL_OFF_DRAIN: True}
# S22+ watchdog auto-recovery qualification (contract rev135 draft, Edit 1). These boards are not
# installed-service boards: no UFS/B phase, SSH, HTTP or calibration. Their own original owner
# (mainline/s22plus_wdt_h0/watchdog_owner.py) answers the Wi-Fi switch permission and the USB/TLS
# experiment permit, both consumed on disk before sending; the M4 runner keeps the candidate transfer,
# guardian Download return, automatic original-A transfer and rooted health. W3 follows the closed W12.
# W12 lifecycle is consumed. Its delivery identifies the W3 prerequisite.
WATCHDOG_W12 = Release('s22plus-mainline-watchdog-w12-v1',
                       '573268c4ddca75a9e7b476fd4093702240128828f0d54838220015001eb9e818',
                       'b165b8afa945716a6f3f9452972b79bbe3570890d6195cebeaac3aded100a511',
                       'workspace/private/outputs/s22plus-wdt-lifecycle-h0-20261213/w12/delivery.json',
                       'workspace/private/outputs/s22plus-wdt-lifecycle-attended-h0-20261213-1',
                       'de7bce5768122f90785e8764bb636b49b7d8f112bcd5c6c25236949f43191e6b',
                       'workspace/private/outputs/s22plus-wdt-snapshot-attended-h0-20261213-1',
                       'S22PLUS_FYG8_WATCHDOG_W12_LIFECYCLE',
                       'workspace/public/src/device-action/bindings/s22plus_mainline_watchdog_w12_v1_review.json',
                       'AUTHENTICATED_W12_ARM_PING_DISARM')
# One attended W3 USB diagnostic successor. Prior W3 and W12 tasks are consumed.
WATCHDOG_W3 = Release('s22plus-mainline-watchdog-w3-v1',
                      '163f816010783f83fe080e8d0eb4d63530fedce4f615a08e188e3ddc8a42c5cd',
                      '18da282b169048a86c467afd1bbb8f2002c30e317c7a1ecd6400fc92e0c9195d',
                      'workspace/private/outputs/s22plus-wdt-w3-usb-h0-20261213/w3/delivery.json',
                      'workspace/private/outputs/s22plus-wdt-w3-usb-attended-h0-20261213-1',
                      '87f213c50b02a400c7a98de67ed426907173f88e7c9d7c58d2871a343a974811',
                      'workspace/private/outputs/s22plus-wdt-w3-attended-h0-20261213-1',
                      'S22PLUS_FYG8_WATCHDOG_W3_USB_OBSERVATION',
                      'workspace/public/src/device-action/bindings/s22plus_mainline_watchdog_w3_v1_review.json',
                      'AUTHENTICATED_W3_PENDING_REENTRY_REFUSED')
WATCHDOG_RELEASES = (WATCHDOG_W12, WATCHDOG_W3)

# Separate attended policy. SESSION identifies only the pilot's wire protocol.
V2_PILOT = Release('s22plus-mainline-v2-attended-pilot-1',
    '1651d9e3cdf196ceb5f63466e78531974cadef8f91e001d5414cade3eaa88433',
    'ee5dea22ebdf6c78824b46ba4bcaa5b2effb263de3de734f092756006c9b66cb',
    'workspace/private/outputs/s22plus-fyg8-v2-enroll-20261216/delivery.json',
    'workspace/private/outputs/s22plus-v2-pilot-attended-h0-20261216-1',
    'e5e5c30cf6a8cef2388a527171bfb854b9428101bf0fa8835960f770f7447f08',
    'workspace/private/outputs/s22plus-autonomous-run-h0-20261214-32',
    'S22PLUS_FYG8_V2_ATTENDED_PILOT_01',
    'workspace/public/src/device-action/bindings/s22plus_v2_attended_pilot_01_review.json',
    'AUTHENTICATED_SESSION_CANDIDATE')
V2_LOSS = Release('s22plus-mainline-v2-attended-loss-1',
    'fa616b3c6b20549f85f330a87c824052445b249748b58c7a74f0a7bcd6650b66',
    '8cceb6c78d6748abfff33b2e86893dbe39f992f58ad2993c884026c3d12800dd',
    'workspace/private/outputs/s22plus-fyg8-v2-loss-20261216/a2/delivery.json',
    'workspace/private/outputs/s22plus-v2-loss-attended-h0-20261216-1',
    '83352ea68f40d4d6e148fd27a91bd0476b7119c02da7e7e7cc326da87fe528f5',
    V2_PILOT.owner, 'S22PLUS_FYG8_V2_ATTENDED_LOSS_01',
    'workspace/public/src/device-action/bindings/s22plus_v2_attended_loss_01_review.json',
    'AUTHENTICATED_SESSION_CANDIDATE')
import s22plus_v2_attended_registry as attended_registry

V2_DATA, V2_CATALOG_SHA = attended_registry.load(Release, (V2_PILOT,V2_LOSS))
OBSERVED, OBS_SHA = attended_registry.load_observed(Release, list(V2_DATA.values())[-1])
V2_DATA.update(OBSERVED)
EARLY, EARLY_SHA = attended_registry.load_early(Release, OBSERVED)
V2_DATA.update(EARLY)
BRIDGE, BRIDGE_SHA = attended_registry.load_bridge(Release, EARLY)
LINK, LINK_SHA = attended_registry.load_link(Release, BRIDGE)
BRIDGE.update(LINK)
V2_DATA.update(BRIDGE)
CONTROL, CONTROL_SHA = attended_registry.load_control(Release, LINK)
EARLY.update(CONTROL)
V2_DATA.update(CONTROL)
READYFD, READYFD_SHA = attended_registry.load_readyfd(Release, CONTROL)
EARLY.update(READYFD)
V2_DATA.update(READYFD)
REREAD, REREAD_SHA = attended_registry.load_reread(Release, READYFD)
EARLY.update(REREAD)
V2_DATA.update(REREAD)
MOUNTNS, MOUNTNS_SHA = attended_registry.load_mountns(Release, REREAD)
EARLY.update(MOUNTNS)
V2_DATA.update(MOUNTNS)
LISTENER, LISTENER_SHA = attended_registry.load_listener(Release, MOUNTNS)
EARLY.update(LISTENER)
V2_DATA.update(LISTENER)
LINK02, LINK02_SHA = attended_registry.load_link02(Release, LISTENER, LINK)
BRIDGE.update(LINK02)
V2_DATA.update(LINK02)
SOAK, SOAK_SHA = attended_registry.load_soak(Release, LINK02, LISTENER)
BV2, BV2_SHA = attended_registry.load_bv2(Release)
SOAK.update(BV2)
EARLY.update(SOAK)
V2_DATA.update(SOAK)
V2_ATTENDED = (V2_PILOT, V2_LOSS, *V2_DATA.values())


def registered_v2(version):
    return version in V2_DATA.values()


def catalog_current():
    require(pin(attended_registry.ROOT/attended_registry.BV2_CATALOG)['sha256']==BV2_SHA,
            'BV2-30M catalog changed')
    require(pin(attended_registry.ROOT/attended_registry.SOAK_CATALOG)['sha256']==SOAK_SHA,
            'SK02 catalog changed')
    require(pin(attended_registry.ROOT/attended_registry.LINK02_CATALOG)['sha256']==LINK02_SHA,
            'LINK_02 catalog changed')
    require(pin(attended_registry.ROOT/attended_registry.LISTENER_CATALOG)['sha256']==LISTENER_SHA,
            'listener comparison changed')
    require(pin(attended_registry.ROOT/attended_registry.MOUNTNS_CATALOG)['sha256']==MOUNTNS_SHA,
            'mount comparison changed')
    require(pin(attended_registry.ROOT/attended_registry.REREAD_CATALOG)['sha256']==REREAD_SHA,
            'inventory comparison changed')
    require(pin(attended_registry.ROOT/attended_registry.READYFD_CATALOG)['sha256']==READYFD_SHA,
            'ready pair changed')
    require(pin(attended_registry.ROOT/attended_registry.CONTROL_CATALOG)['sha256']==CONTROL_SHA,
            'station control changed')
    require(pin(attended_registry.ROOT/attended_registry.LINK_CATALOG)['sha256']==LINK_SHA,
            'link comparison registration changed')
    require(pin(attended_registry.ROOT/attended_registry.BRIDGE_CATALOG)['sha256']==BRIDGE_SHA,
            'USB-first service registration changed')
    require(pin(attended_registry.ROOT/attended_registry.EARLY_CATALOG)['sha256']==EARLY_SHA,
            'early USB catalog changed')
    require(pin(attended_registry.ROOT/attended_registry.OBS_CATALOG)['sha256']==OBS_SHA,
            'observed service registration changed')
    require(pin(attended_registry.ROOT/attended_registry.CATALOG)['sha256']==V2_CATALOG_SHA,
            'V2 registration changed since load')


def v2_wire_release(value):
    # The same SESSION wire is used by different authority classes.
    return v2_by_ap(value.get('ap', {}).get('sha256'))


def v2_by_ap(ap):
    matches = [v for v in V2_ATTENDED if v.ap == ap]
    require(len(matches) <= 1, 'ambiguous V2 AP')
    return matches[0] if matches else None


def session_study(root, image):
    study = v2_wire_release(image)
    if study is not None:
        catalog_current()
        require(registered_v2(study) and study not in EARLY.values() and study not in LINK02.values(),
                'V2 study lacks session watchdog coverage')
        receipt = image['qualification']
        require(receipt['sha256'] == study.seal and receipt == pin(root/study.delivery),
                'wrong registered V2 delivery')
    return study


def check_v2_mode(root, study, automatic):
    # Only admission checks the opposite mode. Never make A depend on candidate freshness.
    other = root/study.owner if automatic else (root/study.delivery).with_name(SESSION_REGISTRATION)
    require(not other.exists() and not other.is_symlink(), 'V2 study already selected in another mode')


# Their guardian is the backup timer owner (Download at guest 825 s), the ten-minute guest budget:
# the departure check needs a 2100 s grant to keep the 680 s original-A reserve.
WATCHDOG_MINUTES = {WATCHDOG_W12: 10, WATCHDOG_W3: 10}
WATCHDOG_SECONDS = 2100
WATCHDOG_SOURCES = tuple(BASE+'mainline/s22plus_wdt_h0/'+name for name in (
    'watchdog_owner.py', 'g0q_gunyah_wdt_reg.c', 'handset/board.inc', 'handset/station.inc', 'handset/phase_peer.h'))
WATCHDOG_VARIANT_SOURCES = {
    WATCHDOG_W12: tuple(BASE+'mainline/s22plus_wdt_h0/'+n for n in
                        ('g0q_wdt_lifecycle.c', 'handset/w12_init.c', 'handset/w12_transport.go')),
    WATCHDOG_W3: tuple(BASE+'mainline/s22plus_wdt_h0/'+n for n in ('g0q_wdt_lifecycle.c', 'g0q_wdt_stall.c', 'handset/w3_init.c', 'handset/w3_transport.go')),
}
# Autonomous S22+ research session V1 (contract rev135 draft, Edit 3). One data-driven release per
# sealed session candidate: the cycle registers <delivery dir>/session-release.json after its
# qualification and recorded denylist review pass. Every session candidate is a watchdog-family board
# (watchdog-armed kernel, early one-shot permit, guardian, standard return route) and runs only as an
# automatic-recovery task under a valid session grant. The hardcoded releases above are unchanged.
# Session candidates use the SESSION owner variant (watchdog_owner.py): dynamic keepalive
# acknowledgements up to guest boot time SERVICE_END, W12DONE1 as the post-experiment disarm, and a
# recorded loss plus re-entry refusal when the link ends first (hang or bite).
SESSION_SCHEMA = 's22plus-mainline-session-candidate-v1'
SESSION_SCOPE = 'S22PLUS_AUTONOMOUS_SESSION_V1'
SESSION_STATUS = 'AUTHENTICATED_SESSION_CANDIDATE'
SESSION_REVIEW = 'workspace/public/src/device-action/bindings/s22plus_mainline_autonomous_session_v1_review.json'
SESSION_REGISTRATION = 'session-release.json'
SESSION_REGISTRATION_SCHEMA = 's22plus-mainline-session-release-v1'
PC_MINUTES = {PC_POWER:3, PC_TEN:10, PC_THIRTY:30, PC_HOUR:60, PC_WATCH:3, PC_SUPPLY:3, PC_PANEL_OFF:3, PC_PANEL_OFF_DRAIN:3}
PC_PARENT = {PC_TEN:PC_POWER, PC_THIRTY:PC_TEN, PC_HOUR:PC_THIRTY}
VERDICT_SERVICES = (TREE_VERDICT, DEPEND_SERVICE, PAIR_SERVICE)
STAGED_SERVICES = (SERVICE_STAGES, *VERDICT_SERVICES)
COLD_SERVICES = (SERVICE_BOOT, *STAGED_SERVICES, LOCAL_REBOOT, *PC_MINUTES)
HTTP_RELEASES = (*APT_RELEASES, *COLD_SERVICES)
APT_SOURCES = tuple(BASE+'mainline/s22plus_root_handoff_h0/'+name+'.py' for name in
                    ('apt_wire','apt_exchange','apt_tree','apt_http','apt_release_owner'))
LAN_RELEASES = (LOCAL, REPLY)


def release(image):
    for version in (WARM, COLD, *LAN_RELEASES, *HTTP_RELEASES, *WATCHDOG_RELEASES, *V2_ATTENDED):
        if image.get('schema') == version.schema:
            if registered_v2(version):
                catalog_current()
                require(image.get('ap',{}).get('sha256')==version.ap and
                        image.get('qualification',{}).get('sha256')==version.seal,
                        'wrong registered V2 identity')
            return version
    if image.get('schema') == SESSION_SCHEMA:
        return session_release(image)
    raise ValueError('unknown M4 image schema')


def registration(delivery_receipt):
    """The sealed session registration beside a candidate delivery, bound to that delivery."""
    path = Path(delivery_receipt['path']).parent / SESSION_REGISTRATION
    value = read(path)
    require(set(value) == {'schema', 'ap', 'delivery', 'variant', 'owner', 'previous_owner', 'previous',
                           'qualification', 'denylist_review', 'status'} and
            value['schema'] == SESSION_REGISTRATION_SCHEMA and value['delivery'] == delivery_receipt and
            value['variant'] == 'SESSION' and value['status'] == 'REGISTERED_QUALIFIED_REVIEWED' and
            type(value['previous']) is str and len(value['previous']) == 64, 'session release registration differs')
    for field in ('owner', 'previous_owner'):
        require(type(value[field]) is str and value[field].startswith('workspace/private/outputs/s22plus-') and
                '..' not in Path(value[field]).parts, 'session owner path differs')
    qualification = read(verify(value['qualification']))
    review = read(verify(value['denylist_review']))
    require(qualification.get('status') == 'PASS' and qualification['ap']['sha256'] == value['ap'] and
            review.get('verdict') == 'PASS' and review.get('candidate_ap_sha256') == value['ap'],
            'session candidate lacks its qualification or denylist review')
    return value


def session_release(image):
    require(image.get('schema') == SESSION_SCHEMA, 'only a SESSION image can select automatic recovery')
    value = registration(image['qualification'])
    require(image['ap']['sha256'] == value['ap'], 'session image AP differs from its registration')
    return Release(SESSION_SCHEMA, value['ap'], value['delivery']['sha256'], value['delivery']['path'],
                   value['owner'], value['previous'], value['previous_owner'], SESSION_SCOPE, SESSION_REVIEW,
                   SESSION_STATUS)


def is_session(version):
    return version.scope == SESSION_SCOPE and version.schema == SESSION_SCHEMA


def watchdog_family(version):
    return version in V2_ATTENDED or version in WATCHDOG_RELEASES or is_session(version)


def watchdog_variant(version, value=None):  # value kept for call-site symmetry
    if version in WATCHDOG_RELEASES:
        return 'W12' if version == WATCHDOG_W12 else 'W3'
    if version in V2_ATTENDED:
        return 'SESSION'
    require(is_session(version), 'not a watchdog-family release')
    receipt = pin(Path(version.delivery))
    require(receipt['sha256'] == version.seal, 'session delivery changed')
    return registration(receipt)['variant']


def watchdog_minutes(version):
    if version in BV2.values():
        return attended_registry.BV2_SECONDS // 60
    if version in SOAK.values():
        return 720
    if version in WATCHDOG_MINUTES:
        return WATCHDOG_MINUTES[version]
    return 10 if version in V2_ATTENDED or is_session(version) else None


def watchdog_sources(version):
    """Host-owner sources; a session candidate's handset sources are candidate inputs, not runner review."""
    if version in WATCHDOG_RELEASES:
        return (*WATCHDOG_SOURCES, *WATCHDOG_VARIANT_SOURCES[version])
    sources = (BASE+'mainline/s22plus_wdt_h0/watchdog_owner.py',)
    if version in SOAK.values():
        return (*watchdog_sources(LISTENER['listener-20261216-1']), attended_registry.LINK02_CATALOG,
                *attended_registry.SOAK_SOURCES,
                *(attended_registry.BV2_SOURCES if version in BV2.values() else ()))
    if is_session(version):
        # One session review covers the same reachable registry and observers for every candidate.
        return tuple(sorted({path for study in V2_DATA.values() for path in watchdog_sources(study)}))
    if version in LINK02.values():
        return (*watchdog_sources(LINK['link-20261216-1']), attended_registry.LINK02_CATALOG,
                attended_registry.LISTENER_CATALOG, *attended_registry.LINK02_OBSERVER)
    if version in LINK.values():
        return (*sources,*attended_registry.SOURCES,attended_registry.LINK_CATALOG,
                attended_registry.BRIDGE_CATALOG,attended_registry.BRIDGE_HOST,
                attended_registry.EARLY_HOST,attended_registry.OBS_HOST)
    if version in BRIDGE.values():
        return (*sources,*attended_registry.SOURCES,attended_registry.BRIDGE_CATALOG,
                attended_registry.BRIDGE_HOST,attended_registry.EARLY_HOST,attended_registry.OBS_HOST)
    if version in LISTENER.values():
        return (*sources,*attended_registry.SOURCES,attended_registry.LISTENER_CATALOG,
                attended_registry.MOUNTNS_CATALOG,attended_registry.REREAD_CATALOG,
                attended_registry.READYFD_CATALOG,attended_registry.CONTROL_CATALOG,
                attended_registry.EARLY_CATALOG,attended_registry.EARLY_HOST)
    if version in MOUNTNS.values():
        return (*sources,*attended_registry.SOURCES,attended_registry.MOUNTNS_CATALOG,
                attended_registry.REREAD_CATALOG,attended_registry.READYFD_CATALOG,
                attended_registry.CONTROL_CATALOG,attended_registry.EARLY_CATALOG,attended_registry.EARLY_HOST)
    if version in REREAD.values():
        return (*sources,*attended_registry.SOURCES,attended_registry.REREAD_CATALOG,
                attended_registry.READYFD_CATALOG,attended_registry.CONTROL_CATALOG,
                attended_registry.EARLY_CATALOG,attended_registry.EARLY_HOST)
    if version in READYFD.values():
        return (*sources,*attended_registry.SOURCES,attended_registry.READYFD_CATALOG,
                attended_registry.CONTROL_CATALOG,attended_registry.EARLY_CATALOG,attended_registry.EARLY_HOST)
    if version in CONTROL.values():
        return (*sources,*attended_registry.SOURCES,attended_registry.CONTROL_CATALOG,
                attended_registry.EARLY_CATALOG,attended_registry.LINK_CATALOG,attended_registry.EARLY_HOST)
    if version in EARLY.values():
        return (*sources,*attended_registry.SOURCES,attended_registry.EARLY_CATALOG,attended_registry.EARLY_HOST)
    if version in OBSERVED.values():
        return (*sources,*attended_registry.SOURCES,attended_registry.OBS_CATALOG,attended_registry.OBS_HOST)
    return (*sources,*attended_registry.SOURCES) if registered_v2(version) else sources


def watchdog_image(image):
    return (any(image.get('schema') == v.schema for v in V2_ATTENDED) or
            any(image.get('schema') == version.schema for version in WATCHDOG_RELEASES) or
            image.get('schema') == SESSION_SCHEMA)


APT_CLOCK_BOUNDS = (1795252544, 1796630983)

APT_WINDOWS = {APT: APT_CLOCK_BOUNDS, APT_RAM: (1795252544, 1796659695),
               APT_STAGES: (1795252544, 1796696514), APT_INSTALL: (1795252544, 1796699009),
               APT_STAGE8: (1795252544, 1796702440)}


def check_apt_start_clock(now=None, *, version=APT):
    from time import time
    from s22plus_boot_only_f1_transport import ODIN_TIMEOUT_SECONDS
    from mainline.s22plus_root_handoff_h0.m4_collect import USB_WINDOW, GUEST_FALLBACK, SECOND
    current=time() if now is None else now
    start, end=APT_WINDOWS[version]
    reserve=30+ODIN_TIMEOUT_SECONDS+(USB_WINDOW+GUEST_FALLBACK)/SECOND
    require(start <= current and current+reserve < end, 'APT candidate TLS clock window has expired or is not yet valid')


def require_recovery_image(image):
    version = release(image)
    require(image['ap']['sha256'] == version.ap and image['qualification']['sha256'] == version.seal,
            'M4 recovery identity differs')


def bv2_run_plan(value, grant):
    """Keep the same host registration from foreground D0 through the last probe."""
    ready_path = verify(grant['preapproval'])
    ready = read(ready_path)
    require(ready['task'] == grant['task'] and ready['host_boot'] == grant['host_boot'] == host_boot(),
            'foreign BV2 LAN readiness')
    return attended_registry.bv2_observed_plan(value, ready['network_permissions']['lan'], ready_path.parent)


def check_w12_wifi_interface(image, *, grant=None):
    if watchdog_image(image):
        from mainline.s22plus_wdt_h0.watchdog_owner import require_wifi_interface
        require_recovery_image(image)
        delivery_record = read(verify(image['qualification']))
        if image['schema'] == attended_registry.BV2_SCHEMA:
            require(grant is not None, 'missing BV2 run registration')
            require_wifi_interface(bv2_run_plan(delivery_record, grant))
        else:
            require_wifi_interface(delivery_record['lan_plan'])


def bv2_collect(station, adapter, request, value, root, guard, grant):
    from mainline.s22plus_wdt_h0.watchdog_owner import require_wifi_interface
    plan = bv2_run_plan(value, grant)
    def checked():
        guard()
        try:
            require_wifi_interface(plan)
        except OSError as exc:
            # A missing registration is a stop, not a transient probe miss.
            raise ValueError('BV2 LAN interface disappeared') from exc
    checked()
    # The pinned station and soak observers consume the same run-local copy.
    result = station.collect(adapter, request, dict(value, lan_plan=plan), root, checked)
    checked()
    return result


def delivery(root, version=WARM):
    receipt = pin(root / version.delivery)
    require(receipt['sha256'] == version.seal, 'M4 qualification changed')
    return receipt, read(verify(receipt))


def image_for(root, version=WARM):
    receipt, value = delivery(root, version)
    require(value['ap']['sha256'] == version.ap, 'M4 AP differs')
    return dict(schema=version.schema, profile='mainline-ram-v1', namespace='ml001', version='mainline-ram-1',
                run_id_hex=version.ap[:32], ap=value['ap'], member=value['member'], qualification=receipt,
                runtime_sources=value['runtime_sources'])


def backup_ready(value):
    # Archive and booted restore qualification are sealed in the exact carrier delivery.
    from s22plus_boot_only_f1_transport import pin_regular_file
    archive = value['archive']
    with pin_regular_file(Path(archive['path']), label='M4 recoverable native_data archive',
                          expected_size=archive['size'], expected_sha256=archive['sha256']):
        pass
    restored = read(verify(value['restore']))
    require(restored['status'] == 'RESTORABLE_FILE_COPY_VERIFIED' and
            restored['source_sha256'] == archive['sha256'] and restored['closure'] == value.get('archive_closure', value['predecessor']),
            'M4 restored root qualification differs')
    verify(restored['boot']['fsck'])
    verify(restored['boot']['boot_log'])


def binding(root, image, *, artifact_bytes=False):
    from s22plus_mainline_backup_v1 import tls_context
    from s22plus_mainline_smp_v1 import member_receipt
    from s22plus_wifi_odin_preflight_v1 import verify_evidence
    version = release(image)
    _, value = delivery(root, version)
    require(image == image_for(root, version), 'unqualified M4 image')
    study = session_study(root, image) if is_session(version) else version
    if registered_v2(study):
        attended_registry.validate(value, study, artifacts=artifact_bytes)
    if watchdog_family(version):
        from mainline.s22plus_wdt_h0 import watchdog_owner
        if version not in EARLY.values():
            require(watchdog_owner.variant_of(value) == watchdog_variant(version, value), 'watchdog variant differs')
        if artifact_bytes:
            for receipt in value['runtime_sources'].values():
                verify(receipt, maximum=128 << 20)
            require(member_receipt(value['ap']) == value['member'], 'M4 BOOT member changed')
            parse = attended_registry.bv2_parse(root) if version in BV2.values() else value['odin']
            verify_evidence(root, value['ap'], read(verify(parse)))
            tls_context(value)
            watchdog_owner.keys(value)
            for result in value['qemu']:
                verify(result)
            verify(value['qualification'])
        return dict(candidate_id=version.ap, network=value['network'], port=value['port'])
    if version in PC_MINUTES:
        verify(value['power_calibration'])
    if version in (LOCAL_REBOOT, *PC_MINUTES):
        keys = value['installed_ssh']
        for key,path in [('ssh_tool','/usr/bin/ssh'),('python_tool','/usr/bin/python3')]:
            require(verify(keys[key],maximum=32<<20)==Path(path).resolve(strict=True),'installed SSH observer tool changed')
        verify(keys['client'])
        verify(keys['known'])
    if artifact_bytes:
        for receipt in value['runtime_sources'].values():
            verify(receipt, maximum=128 << 20)
        require(member_receipt(value['ap']) == value['member'], 'M4 BOOT member changed')
        verify_evidence(root, value['ap'], read(verify(value['odin'])))
        if version in HTTP_RELEASES:
            from mainline.s22plus_root_handoff_h0.apt_release_owner import artifacts
            if version in COLD_SERVICES:
                from mainline.s22plus_root_handoff_h0.apt_release_owner import cold_binding
                cold_binding(value)
                require((value.get('cold_service_progress') is True)==(version in STAGED_SERVICES) and
                        (value.get('cold_tree_verdict') is True)==(version in VERDICT_SERVICES),
                        'cold service progress scope differs')
            else:
                require(tuple(value['clock_bounds']) == APT_WINDOWS[version], 'APT image clock bounds differ')
            artifacts(value)
            for item in value['handset_sources']:
                verify(item, maximum=128 << 20)
        elif version in LAN_RELEASES:
            for field in ('client','known','notice_key','ip_tool','ssh_tool','python_tool','origin_evidence'):
                verify(value[field], maximum=32 << 20)
            for path in value['handset_sources']:
                verify(path, maximum=32 << 20)
        else:
            tls_context(value)
        for result in value['qemu']:
            verify(result)
        backup_ready(value)
        if version in (COLD, *LAN_RELEASES, *HTTP_RELEASES):
            from mainline.s22plus_root_handoff_h0 import m4_readback
            expected = m4_readback.predecessor(root)
            require(value['media'] == dict(fs_uuid=expected.fs_uuid.hex(), initial=expected.block.hex(),
                                           identity=expected.identity.hex()), 'M4 cold media differs')
    if version in (*LAN_RELEASES, *HTTP_RELEASES):
        return dict(candidate_id=version.ap, lan_plan=value['lan_plan'])
    return dict(candidate_id=version.ap, network=value['network'], port=value['port'])


def verify_depend_predecessor(root, previous, closed, terminal, task, version):
    from mainline.s22plus_root_handoff_h0 import apt_release_owner
    from mainline.s22plus_root_handoff_h0.apt_inspect import dependencies
    from s22plus_native_adapter_v3 import Adapter
    from s22plus_native_target_io_v3 import health_projection
    import device_action_raw_capture_v1 as raw

    paired = version == PAIR_SERVICE
    prior = DEPEND_SERVICE if paired else TREE_VERDICT
    _, original = delivery(root,prior)
    verify_predecessor(root,root/prior.owner,original['predecessor'],prior)
    require(task['N']==image_for(root,prior) and closed['scientific_status']=='NO_PROOF',
            'wrong dependency comparison predecessor')
    op = verify(closed['operation']).parent
    evidence = op/'io-mainline-evidence'
    failure = {}
    stages = apt_release_owner.rederive(Adapter(root,op),read(op/'operation.json'),original,evidence,
                                        staged=True,cold=apt_release_owner.cold_binding(original),prefix=True,failure=failure)
    name = 'etc/init.d/.depend.start' if paired else 'etc/init.d/.depend.boot'
    require(stages==['join-accepted','ufs-bound','mounted-ro'] and failure==terminal['mainline']['tree_failure'] and
            failure['operation']=='comparator' and failure['outcome']=='fields' and failure['reference_index']==(115 if paired else 114) and
            failure['reference_path']==name and failure['fields']==['content'] and failure['exit_code']==65,
            'previous signed dependency mismatch differs')
    _, value = delivery(root,version)
    receipt = value['dependency_readback']
    expected_readback = ('5f23229e76d84a9463562cea1244e5448d725970c2d9859720d6bf1701d736ea' if paired else
                         '5bf024d130e428774a281d21218b9b7f757568fbc86ac235f198df3d521f25af')
    require(receipt['sha256']==expected_readback,
            'wrong mountless result')
    result = read(verify(receipt))
    inspection_task = read(verify(result['task']))
    require(inspection_task['preceding_closed']==previous and inspection_task['previous_task']==closed['task'] and
            inspection_task['fs_uuid']==original['media']['fs_uuid'] and result['error'] is None and
            result['native_data_write_operations']==result['boot_transfers']==0, 'unrelated dependency readback')
    before,after = (read(verify(result[k])) for k in ('before','after'))
    for sample in (before,after):
        require(sample==health_projection(sample['captures'],task['target'],task['A']) and sample['rooted_android_health'],
                'dependency inspection Android health differs')
    require(before['boot_id_sha256']==after['boot_id_sha256'] and before['partition_sha256']==after['partition_sha256'],
            'Android changed during readback')
    handle = raw.load_handle(verify(result['raw']))
    text = raw.decode_success_stdout(handle,maximum=4096)
    expected_rules = read(verify(original['rules']))
    if paired:
        refs = {k:verify(v).read_bytes() for k,v in inspection_task['references'].items()}
        report,copies = dependencies.decode_pair(text,refs)
        require(set(copies)=={'start','stop'}, 'incomplete dependency pair')
        for suffix,data in copies.items():
            path = verify(receipt).parent/'files'/('depend.'+suffix)
            fact = report['files'][suffix]
            require(verify(dict(path=str(path),size=fact['bytes'],sha256=fact['sha256'])).read_bytes()==data and
                    fact['comparison']['classification']=='ordering-changed-same-graph', 'unexpected dependency pair bytes')
            fact['saved_path'] = str(path)
            row = expected_rules['etc/init.d/.depend.'+suffix]['expected']
            require(row['Content']==fact['reference_sha256'] and row['Bytes']==fact['bytes'], 'dependency reference differs')
            row['Content'] = fact['sha256']
        require(report==result['inspection'], 'dependency pair observation differs')
    else:
        report,data = dependencies.decode(text,verify(inspection_task['reference']).read_bytes())
        saved = result['inspection']['retrieved_file']
        require(data==verify(saved).read_bytes() and result['inspection']==dict(report,retrieved_file=saved) and
                report['bytes']==781 and report['sha256']=='b75dde7544dfdd0ad68cace053575ac65564c3beffff9a3271c04e48603a7c14' and
                report['comparison']['classification']=='ordering-changed-same-graph', 'recovered boot dependency differs')
        row = expected_rules[name]['expected']
        require(row['Bytes']==781 and row['Content']==report['reference_sha256'], 'original dependency row differs')
        row['Content'] = report['sha256']
    old_input = read(verify(original['cold_service_input']))
    new_input = read(verify(value['cold_service_input']))
    require(read(verify(value['rules']))==expected_rules and value['baseline']==original['baseline'] and
            value['web_config']==original['web_config'] and value['inspection']==original['inspection'] and
            new_input==dict(old_input,tree=new_input['tree']) and old_input['block']==report['superblock_sha256'],
            'unexpected change to the installed service reference')
    apt_release_owner.cold_binding(value)


def verify_predecessor(root, base, previous, version=WARM):
    from s22plus_native_target_io_v3 import health_projection
    require(base == root/version.owner and previous == pin(root/version.previous_owner/'task-1/closed.json') and
            previous['sha256'] == version.previous, 'wrong M4 predecessor or owner')
    closed = read(verify(previous))
    terminal = read(verify(closed['current_android_terminal']))
    task = read(verify(closed['task']))
    health = read(verify(read(verify(terminal['terminal_result']))['health']))
    require(closed['terminal_state'] == terminal['terminal_state'] == 'ANDROID_CLOSED_HEALTHY' and
            terminal['research_closed'] and closed['original_A_transfers_total'] == closed['original_N_transfers_total'] == 1 and
            health == health_projection(health['captures'], task['target'], task['A']) and health['rooted_android_health'],
            'M4 predecessor did not recover Android')
    actual_owner = version.previous_owner
    if is_session(version):
        if v2_by_ap(version.ap) is None:
            return
        version = session_study(root, image_for(root, version))
        require(previous['sha256'] == version.previous, 'wrong V2 study predecessor')
    elif registered_v2(version):
        check_v2_mode(root, version, False)
    if version in V2_ATTENDED:
        _, value = delivery(root, version)
        if version in BV2.values():
            parent = attended_registry.bv2_prior(root)
            prior = root/attended_registry.BV2_PRIOR_OWNER/'task-1'
            require(version.previous_owner == attended_registry.BV2_PRIOR_OWNER and
                    previous['sha256'] == attended_registry.bv2_catalog(root)[0]['previous'] and
                    value['after'] == task['N']['ap']['sha256'] == parent['ap'] and
                    task['N']['schema'] == attended_registry.BV2_PRIOR_SCHEMA and
                    task['N']['qualification']['sha256'] == parent['seal'] and
                    closed['task']['sha256'] == attended_registry.BV2_PRIOR_TASK and
                    closed['current_android_terminal'] == pin(prior/'operation-0001/terminal.json') and
                    closed['operation'] == pin(prior/'operation-0001/operation.json') and
                    closed['scientific_status'] == terminal['mainline']['status'] and
                    closed['scientific_status'] in ('NO_PROOF','AUTHENTICATED_BV21_TRACE') and
                    len(health['captures']) == 7, 'BV2-30M requires closed healthy rev169 early ACM')
        elif version in SOAK.values():
            parent = read(root/attended_registry.SOAK_PRIOR_CATALOG)
            prior = root/attended_registry.SOAK_PRIOR_OWNER/'task-1'
            require(version.previous_owner == attended_registry.SOAK_PRIOR_OWNER and value['after'] == parent['ap']
                    and task['N']['schema'] == 's22plus-mainline-v2-soak12h-20261217-1'
                    and task['N']['ap']['sha256'] == parent['ap']
                    and task['N']['qualification']['sha256'] == parent['seal']
                    and closed['task']['sha256'] == '490d0a7d1241b0054323a5841cde773587677b6262827d05b5974ae5577d17cc'
                    and closed['current_android_terminal'] == pin(prior/'operation-0001/terminal.json')
                    and closed['operation'] == pin(prior/'operation-0001/operation.json')
                    and len(health['captures']) == 7, 'SK02 run 2 requires closed healthy run 1')
        require((version in SOAK.values() or value['predecessor'] == previous)
                and closed['task'] == pin(root/actual_owner/'task-1/task.json')
                and terminal['mainline']['original_a_return_proved'] is True and
                terminal['mainline']['replay_authorized'] is False and
                task['lane']['target'] == 'SM-S906N/g0q/S906NKSS7FYG8', 'wrong V2 predecessor')
        if version in SOAK.values():
            # Run 1 remains consumed regardless of its observation verdict.
            return
        if registered_v2(version):
            # Bind the actual task directory before comparing the two catalog entries.
            parent = release(task['N'])
            require(parent.owner == actual_owner, 'wrong actual V2 predecessor owner')
            if is_session(parent):
                parent = session_study(root, task['N'])
                require(parent is not None and task['recovery_mode'] == 'automatic', 'wrong SESSION predecessor')
        if version in (*READYFD.values(), *REREAD.values(), *MOUNTNS.values(), *LISTENER.values(), *LINK02.values()):
            expected = (LISTENER['listener-20261216-1'] if version in LINK02.values() else
                        MOUNTNS['mountns-20261216-2'] if version in LISTENER.values() else
                        REREAD['reread-20261216-1'] if version in MOUNTNS.values() else
                        READYFD['readyfd-20261216-1'] if version in REREAD.values() else CONTROL['control-20261216-1'])
            result=terminal['mainline']
            proof=result['observation']['proof']
            require(parent==expected and parent.owner==version.previous_owner
                    and closed['scientific_status']==result['status']=='AUTHENTICATED_STATION_TRACE'
                    and result['authenticated_usb'] is True and proof['virtual'] is False
                    and len(proof['events'])==27 and proof['send_accepted'] is True
                    and proof['packet_received'] and proof['next_unconfirmed'] is None,
                    'comparison requires the preceding authenticated station')
        elif version in CONTROL.values():
            result=terminal['mainline']
            require(parent==LINK['link-20261216-1'] and parent.owner==version.previous_owner
                    and closed['recovered'] is True and closed['scientific_status']==result['status']=='NO_PROOF'
                    and result['authenticated_usb'] is False, 'station control requires recovered link negative')
        elif version in LINK.values():
            result=terminal['mainline']
            require(parent==BRIDGE['bridge-20261216-2'] and parent.owner==version.previous_owner
                    and closed['recovered'] is True and closed['scientific_status']==result['status']=='NO_PROOF'
                    and result['authenticated_usb'] is False, 'link comparison requires the healthy USB1 negative')
        elif version in BRIDGE.values():
            result=terminal['mainline']
            evidence=result['observation']['proof']
            require(parent in EARLY.values() and parent.owner==version.previous_owner
                    and closed['scientific_status']==result['status']==parent.status and result['authenticated_usb'] is True
                    and evidence['virtual'] is False and evidence['send_accepted'] is True
                    and evidence['packet_received'] and len(evidence['events'])==27
                    and evidence['next_unconfirmed'] is None,'early station did not complete')
        elif version in EARLY.values():
            require(parent in OBSERVED.values() and parent.owner==version.previous_owner and
                    closed['scientific_status']==terminal['mainline']['status']=='NO_PROOF'
                    and closed['recovered'] is True and terminal['mainline']['authenticated_usb'] is False,
                    'station diagnosis requires the exact recovered negative')
        elif registered_v2(version):
            require(parent not in EARLY.values() and parent in (V2_LOSS,*V2_DATA.values()) and parent.owner==version.previous_owner
                    and task['N']['ap']['sha256']==parent.ap and task['N']['qualification']['sha256']==parent.seal
                    and closed['scientific_status']==parent.status
                    and terminal['mainline']['observation']['proof']['session_end']=='DISARMED',
                    'unmeasured or wrong registered predecessor')
        if version == V2_LOSS:
            require(task['N']['schema'] == V2_PILOT.schema and task['N']['ap']['sha256'] == V2_PILOT.ap and
                    closed['scientific_status'] == V2_PILOT.status and
                    terminal['mainline']['observation']['proof']['session_end'] == 'DISARMED',
                    'loss study requires a measured, disarmed pilot')
    if version == PC_PANEL_OFF:
        from mainline.s22plus_root_handoff_h0 import local_service_reboot
        from s22plus_native_adapter_v3 import Adapter
        _, prior = delivery(root, PC_SUPPLY)
        verify_predecessor(root, root/PC_SUPPLY.owner, prior['predecessor'], PC_SUPPLY)
        op = verify(closed['operation']).parent
        proof = local_service_reboot.observe(Adapter(root, op), read(op/'operation.json'), prior,
                    op/'io-mainline-evidence', pc_power=True, power_minutes=PC_MINUTES[PC_SUPPLY], supply=True)
        _, value = delivery(root, version)
        require(task['N'] == image_for(root, PC_SUPPLY) and closed['scientific_status'] == proof['status'] == PC_SUPPLY.status
                and read(verify(terminal['mainline']['observation']['receipt']))['proof'] == proof
                and terminal['mainline']['original_a_return_proved'] is True
                and all(prior[k] == value[k] for k in ('installed_ssh', 'media', 'baseline', 'rules', 'cold_service_input',
                         'web_config', 'inspection', 'init_inode', 'restore', 'archive', 'archive_closure', 'power_calibration')),
                'incorrect display supply predecessor or protected inputs')
    if version == WATCHDOG_W12:
        from mainline.s22plus_wdt_h0 import watchdog_owner
        from s22plus_native_adapter_v3 import Adapter
        prior = read(verify(task['N']['qualification']))
        _, current = delivery(root, version)
        op = verify(closed['operation']).parent
        proof = watchdog_owner.proof(Adapter(root, op), read(op/'operation.json'), prior, op/'io-mainline-evidence')
        require(task['N']['schema'] == version.schema and
                task['N']['ap']['sha256'] == 'c96857304fc3fa7a67d046b8b4e480e8b3dea7444ece9bfa4e9a91771d7a1238' and
                task['N']['qualification']['sha256'] == '9d3b1fea51e02bcb213fb2c7dbf098afac2f35b953906b3ec62e7c877344c12a' and
                closed['scientific_status'] == proof['status'] == 'AUTHENTICATED_W12_DISABLED_SNAPSHOT' and
                closed['native_admitted'] is False and prior['variant'] == 'SNAPSHOT' and
                read(verify(terminal['mainline']['observation']['receipt']))['proof'] == proof and
                [row['cpu'] for row in proof['guest_snapshot']] == list(range(8)) and
                all(row['status'][:2] == [0, 0] for row in proof['guest_snapshot']) and
                terminal['terminal_step'] == 'recovery-health' and terminal['mainline']['original_a_return_proved'] is True and
                closed['recovered'] is True and closed['automatic_recovery_proved'] is False and
                current['variant'] == 'W12' and current['steps'] == 14 and current['predecessor'] == previous and
                current.get('diagnostics') == 'W12DIAG1' and
                set(current['runtime_sources']) == {'reg.ko', 'driver.ko', 'kernel', 'dtb', 'init', 'initramfs', 'transport'} and
                current['runtime_sources']['driver.ko']['sha256'] ==
                '3dde355986e45b799119c46e099d41d5bda0547d82edc91db0ed83921c87c24a' and
                all(current['runtime_sources'][k]['sha256'] == prior['runtime_sources'][k]['sha256']
                    for k in ('kernel', 'dtb')) and current['lan_plan'] == prior['lan_plan'],
                'incorrect consumed W12 snapshot predecessor or changed LAN scope')
    if version == WATCHDOG_W3:
        from mainline.s22plus_wdt_h0 import watchdog_owner
        from s22plus_native_adapter_v3 import Adapter
        _, prior = delivery(root, WATCHDOG_W12)
        _, current = delivery(root, version)
        first = read(verify(task['N']['qualification']))
        require(task['N']['schema'] == version.schema and
                task['N']['ap']['sha256'] == '2d6c11ac02b41fbbfc4589b973659b87d33933a90ec5e84c4f88f0210c0c4643' and
                task['N']['qualification']['sha256'] == '5888b547d197a85165d626649712fcdcadd199bc2f3a29388278fe5ec7bda3fd' and
                closed['scientific_status'] == terminal['mainline']['status'] == 'NO_PROOF' and
                terminal['mainline']['authenticated_usb'] is False and closed['native_admitted'] is False and
                terminal['mainline']['original_a_return_proved'] is True and current['usb_observations'] == 'W3U1' and
                current['lifecycle'] == first['predecessor'] == pin(root/WATCHDOG_W12.owner/'task-1/closed.json') and
                current['lifecycle']['sha256'] == '1ad6931fd9510476ece93f51f2c34d904f558d01e1867b0d3ac175840d015577' and
                current['runtime_sources']['transport']['sha256'] == first['runtime_sources']['transport']['sha256'],
                'W3 USB successor requires the consumed W3 timeout and the pinned W12 closure')
        closed = read(verify(current['lifecycle']))
        terminal = read(verify(closed['current_android_terminal']))
        task = read(verify(closed['task']))
        health = read(verify(read(verify(terminal['terminal_result']))['health']))
        require(closed['terminal_state'] == terminal['terminal_state'] == 'ANDROID_CLOSED_HEALTHY' and
                terminal['research_closed'] and closed['original_A_transfers_total'] == closed['original_N_transfers_total'] == 1 and
                health == health_projection(health['captures'], task['target'], task['A']) and health['rooted_android_health'],
                'W12 lifecycle Android return differs')
        op = verify(closed['operation']).parent
        proof = watchdog_owner.proof(Adapter(root, op), read(op/'operation.json'), prior, op/'io-mainline-evidence')
        require(task['N'] == image_for(root, WATCHDOG_W12) and
                closed['scientific_status'] == proof['status'] == WATCHDOG_W12.status ==
                'AUTHENTICATED_W12_ARM_PING_DISARM' and len(proof['observations']) == 42 and
                proof == read(verify(terminal['mainline']['observation']['receipt']))['proof'] and
                terminal['mainline']['original_a_return_proved'] is True and closed['native_admitted'] is False and
                current['predecessor'] == previous and current['variant'] == 'W3' and current['steps'] == 3 and
                current['diagnostics'] == 'W3DIAG1' and current['lan_plan'] == prior['lan_plan'] and
                set(current['runtime_sources']) == set(prior['runtime_sources']) | {'stall.ko'} and
                all(current['runtime_sources'][k]['sha256'] == prior['runtime_sources'][k]['sha256']
                    for k in ('kernel', 'dtb', 'reg.ko', 'driver.ko')) and
                current['runtime_sources']['stall.ko']['sha256'] ==
                'ebe75ebd0dfef3b6b7d42a4a2d72a7a1512e64a3e4aca05da81e403eb1477d1d',
                'W3 requires the bound lifecycle image and its closed healthy W12 run')
    if version == PC_PANEL_OFF_DRAIN:
        from mainline.s22plus_root_handoff_h0 import local_service_reboot
        from s22plus_native_adapter_v3 import Adapter
        _, prior = delivery(root, PC_PANEL_OFF)
        verify_predecessor(root, root/PC_PANEL_OFF.owner, prior['predecessor'], PC_PANEL_OFF)
        op = verify(closed['operation']).parent
        proof = local_service_reboot.observe(Adapter(root, op), read(op/'operation.json'), prior,
                    op/'io-mainline-evidence', pc_power=True, power_minutes=PC_MINUTES[PC_PANEL_OFF],
                    panel_off=PANEL_OFF_DECODER[PC_PANEL_OFF])
        _, value = delivery(root, version)
        require(task['N'] == image_for(root, PC_PANEL_OFF) and closed['scientific_status'] == proof['status']
                and read(verify(terminal['mainline']['observation']['receipt']))['proof'] == proof
                and terminal['mainline']['original_a_return_proved'] is True
                and all(prior[k] == value[k] for k in ('installed_ssh', 'media', 'baseline', 'rules', 'cold_service_input',
                         'web_config', 'inspection', 'init_inode', 'restore', 'archive', 'archive_closure', 'power_calibration')),
                'incorrect DSI0 panel-off predecessor or protected inputs')
    if version == PC_SUPPLY:
        from mainline.s22plus_root_handoff_h0 import local_service_reboot
        from s22plus_native_adapter_v3 import Adapter
        prior = delivery(root,PC_WATCH)[1]
        verify_predecessor(root,root/PC_WATCH.owner,prior['predecessor'],PC_WATCH)
        op = verify(closed['operation']).parent
        proof = local_service_reboot.observe(Adapter(root,op),read(op/'operation.json'),prior,
                    op/'io-mainline-evidence',pc_power=True,power_minutes=3,day=True,watch_rehearsal=True)
        value = delivery(root,version)[1]
        require(task['N']==image_for(root,PC_WATCH) and closed['scientific_status']==proof['status']==PC_WATCH.status
                and read(verify(terminal['mainline']['observation']['receipt']))['proof']==proof
                and proof['clean_release_observed'] is False and terminal['mainline']['original_a_return_proved']
                and all(prior[k]==value[k] for k in ('installed_ssh','media','baseline','rules','cold_service_input',
                         'web_config','inspection','init_inode','restore','archive','power_calibration')),
                'incorrect recovery rehearsal or protected inputs')
    if version == PC_WATCH:
        prior = delivery(root,PC_HOUR)[1]
        verify_predecessor(root,root/PC_HOUR.owner,prior['predecessor'],PC_HOUR)
        value = delivery(root,version)[1]
        require(task['N']==image_for(root,PC_HOUR) and closed['scientific_status']=='NO_PROOF' and
                terminal['mainline'].get('automatic_original_a_dispatched') is True and
                terminal['mainline'].get('original_a_return_proved') is True and
                all(prior[k]==value[k] for k in ('installed_ssh','media','baseline','rules','cold_service_input',
                    'web_config','inspection','init_inode','restore','archive','power_calibration')),
                'incorrect preceding failed service observation or protected inputs')
    if version in PC_PARENT:
        from mainline.s22plus_root_handoff_h0 import local_service_reboot
        from s22plus_native_adapter_v3 import Adapter
        parent = PC_PARENT[version]
        prior = delivery(root,parent)[1]
        verify_predecessor(root,root/parent.owner,prior['predecessor'],parent)
        op = verify(closed['operation']).parent
        proof = local_service_reboot.observe(Adapter(root,op),read(op/'operation.json'),prior,op/'io-mainline-evidence',pc_power=True,power_minutes=PC_MINUTES[parent])
        value = delivery(root,version)[1]
        require(task['N']==image_for(root,parent) and proof==read(verify(terminal['mainline']['observation']['receipt']))['proof']
                and proof['status']==closed['scientific_status']==parent.status and len(proof['samples'])==PC_MINUTES[parent]+1
                and proof['write_blocks']==proof['write_commands']==0, 'previous PC USB physical evidence differs')
        require(all(prior[k]==value[k] for k in ('installed_ssh','media','baseline','rules','cold_service_input','web_config',
                    'inspection','init_inode','restore','archive','power_calibration')), 'service, storage or sensor inputs differ')
    if version == PC_POWER:
        from mainline.s22plus_root_handoff_h0 import local_service_reboot
        from s22plus_native_adapter_v3 import Adapter
        prior = delivery(root, LOCAL_REBOOT)[1]
        verify_predecessor(root, root/LOCAL_REBOOT.owner, prior['predecessor'], LOCAL_REBOOT)
        op = verify(closed['operation']).parent
        proof = local_service_reboot.observe(Adapter(root,op), read(op/'operation.json'), prior, op/'io-mainline-evidence')
        value = delivery(root,version)[1]
        require(task['N']==image_for(root,LOCAL_REBOOT) and proof==read(verify(terminal['mainline']['observation']['receipt']))['proof']
                and closed['scientific_status']==proof['status']==LOCAL_REBOOT.status and len(proof['boots'])==2
                and proof['boots'][0]['boot']!=proof['boots'][1]['boot'] and proof['write_blocks']==proof['write_commands']==0
                and all(x['ssh_uid']==1000 and x['ssh_host_pub_sha256']==prior['installed_ssh']['host_pub_sha256'] and
                        x['http']['http_status']==200 and x['http']['body_bytes']==65 for x in proof['boots']),
                'wrong previous physical service boot')
        require(all(prior[k]==value[k] for k in ('installed_ssh','media','baseline','rules','cold_service_input',
                    'web_config','inspection','init_inode','restore','archive')), 'service or rollback inputs changed')
    if version == LOCAL_REBOOT:
        from mainline.s22plus_root_handoff_h0 import apt_release_owner
        from s22plus_native_adapter_v3 import Adapter
        prior = delivery(root,PAIR_SERVICE)[1]
        verify_predecessor(root,root/PAIR_SERVICE.owner,prior['predecessor'],PAIR_SERVICE)
        op = verify(closed['operation']).parent
        proof = apt_release_owner.rederive(Adapter(root,op),read(op/'operation.json'),prior,op/'io-mainline-evidence',
                                           staged=True,cold=apt_release_owner.cold_binding(prior))
        observed = read(verify(terminal['mainline']['observation']['receipt']))['proof']
        value = delivery(root,version)[1]
        require(task['N']==image_for(root,PAIR_SERVICE) and closed['scientific_status']==proof['status']==PAIR_SERVICE.status
                and proof==observed and proof['write_blocks']==proof['write_commands']==0 and proof['http']['body_bytes']==65,
                'wrong preceding physical service evidence')
        require(all(prior[k]==value[k] for k in ('media','baseline','rules','cold_service_input','web_config','inspection',
                    'init_inode','restore','archive')) and value['installed_ssh']['host_pub_sha256']==
                read(verify(value['baseline'],maximum=8<<20))['etc/ssh/ssh_host_ed25519_key.pub']['Content'],
                'local service storage or host identity differs')
    if version in (DEPEND_SERVICE,PAIR_SERVICE):
        verify_depend_predecessor(root,previous,closed,terminal,task,version)
    if version in (SERVICE_STAGES,TREE_VERDICT):
        from mainline.s22plus_root_handoff_h0 import apt_release_owner, apt_stages
        from s22plus_native_adapter_v3 import Adapter
        prior = SERVICE_STAGES if version==TREE_VERDICT else SERVICE_BOOT
        original = delivery(root,prior)[1]
        verify_predecessor(root,root/prior.owner,original['predecessor'],prior)
        value = delivery(root,version)[1]
        require(task['N']==image_for(root,prior) and closed['scientific_status']=='NO_PROOF' and
                value['inspection']==original['inspection'] and value['cold_service_input']==original['cold_service_input'],
                'wrong preceding cold boot or installed content')
        op = verify(closed['operation']).parent
        folder = op/'io-mainline-evidence'
        stages=apt_stages.STAGES[:3] if version==TREE_VERDICT else ()
        expected={'start.json'}
        for name in ('hello',*stages):
            expected.update((f'b-{name}-received.json',f'b-{name}-send-intent.json'))
        require({f.name for f in (folder/'apt').iterdir()}==expected,'prior cold admission differs')
        try:
            apt_release_owner.rederive(Adapter(root,op),read(op/'operation.json'),original,folder,
                                       staged=True,cold=apt_release_owner.cold_binding(original))
        except FileNotFoundError as error:
            missing='b-tree-verified-received.json' if version==TREE_VERDICT else 'b-admit-received.json'
            require(error.filename==str(folder/'apt'/missing),'missing previous authenticated cold prefix')
        else:
            raise ValueError('preceding cold boot progressed beyond expected prefix')
    if version == SERVICE_BOOT:
        from mainline.s22plus_root_handoff_h0 import apt_release_owner, apt_wire, apt_stages
        from s22plus_native_adapter_v3 import Adapter
        from s22plus_apt_cold_inspection_v1 import decode
        import device_action_raw_capture_v1 as raw
        _, value = delivery(root, version)
        inspection = read(verify(value['inspection']))
        check = read(verify(inspection['task']))
        require(value['inspection']['sha256']=='29a53b2e04dcd08caf1d22ff1917b6e94b59ee482ace061879b7e98376d97783' and
                check['previous_task']==closed['task'] and check['preceding_closed']==previous and
                task['N']==image_for(root,APT_STAGE8) and not inspection['error'] and
                inspection['boot_transfers']==inspection['native_data_write_operations']==0, 'wrong installed-state inspection')
        ref = read(verify(check['reference']))
        handle = raw.load_handle(verify(inspection['raw']))
        facts = decode(raw.decode_success_stdout(handle,maximum=4096),ref['expected_handset'])
        require(facts==inspection['inspection'] and facts['classification']=='matches-installed-reference' and
                ref['target_task']==closed['task'], 'installed reference differs')
        before,after = (read(verify(inspection[name])) for name in ('before','after'))
        for health in (before,after):
            require(health==health_projection(health['captures'], task['target'], task['A']) and health['rooted_android_health'],
                    'inspection Android health differs')
        require(before['boot_id_sha256']==after['boot_id_sha256'] and before['partition_sha256']==after['partition_sha256'],
                'inspection changed original Android')
        folder = verify(closed['operation']).parent/'io-mainline-evidence/apt'
        original = delivery(root,APT_STAGE8)[1]
        op = verify(closed['operation']).parent
        stages = apt_release_owner.rederive(Adapter(root,op),read(op/'operation.json'),original,folder.parent,
                                            staged=True,prefix=True,stage8_terminal=True)
        require(stages==[*apt_stages.STAGES[:9],'write-permit-accepted'], 'earlier installation receipts differ')
        key,_,post = apt_release_owner.artifacts(original)
        packet = bytes.fromhex(read(folder/'a-hello-received.json')['raw'])
        reply = bytes.fromhex(read(folder/'a-hello-send-intent.json')['response'])
        token,block,boot = apt_release_owner.cold_binding(value)
        body = apt_wire.content(token)
        import hashlib
        require(apt_wire.request(key,packet)[1]==boot and apt_wire.reply(key,packet,reply[40:-32])==reply and
                apt_wire.JOIN.unpack(reply[40:-32])[2:4]==(bytes.fromhex(closed['task']['sha256']),token) and
                block.hex()==facts['superblock_sha256'] and hashlib.sha256(body).hexdigest()==facts['saved_file']['sha256'] and
                post(body).hex()==ref['expected_handset']['permitted_post_tree_sha256'], 'physical installation binding differs')
    if version == APT_STAGE8:
        from mainline.s22plus_root_handoff_h0 import apt_release_owner, apt_stages
        from s22plus_native_adapter_v3 import Adapter
        _, prior_value=delivery(root, APT_INSTALL)
        verify_predecessor(root,root/APT_INSTALL.owner,prior_value['predecessor'],APT_INSTALL)
        operation=verify(closed['operation']).parent
        evidence=operation/'io-mainline-evidence'
        folder=evidence/'apt'
        require(task['N']==image_for(root,APT_INSTALL) and closed['scientific_status']=='NO_PROOF',
                'wrong staged installation predecessor')
        expected={'start.json'}
        for stage in ('hello',*apt_stages.STAGES[:7]):
            expected.update((f'a-{stage}-received.json',f'a-{stage}-send-intent.json'))
        require({p.name for p in folder.iterdir()}==expected,'previous installation has other evidence')
        # Verify every request and reply intent. Only the missing next raw record is expected.
        try:
            apt_release_owner.rederive(Adapter(root,operation),read(operation/'operation.json'),
                                       prior_value,evidence,staged=True)
        except FileNotFoundError as error:
            require(error.filename==str(folder/'a-package-downloaded-received.json'),
                    'staged predecessor evidence is incomplete')
        else:
            raise ValueError('staged predecessor advanced beyond the seventh receipt')
    if version == APT_INSTALL:
        from mainline.s22plus_root_handoff_h0 import apt_stages
        from s22plus_native_adapter_v3 import Adapter
        _, prior_value = delivery(root, APT_STAGES)
        verify_predecessor(root, root/APT_STAGES.owner, prior_value['predecessor'], APT_STAGES)
        operation = verify(closed['operation']).parent
        require(task['N'] == image_for(root, APT_STAGES) and closed['scientific_status'] == APT_STAGES.status,
                'expected successful read-only acquisition on predecessor')
        proof = apt_stages.observe(Adapter(root,operation), read(operation/'operation.json'), prior_value,
                                   operation/'io-mainline-evidence')
        require(proof['stages'] == list(apt_stages.STAGES), 'incomplete read-only release')
    if version == APT_STAGES:
        verify_predecessor(root, root/APT_RAM.owner, delivery(root, APT_RAM)[1]['predecessor'], APT_RAM)
        prior = verify(closed['operation']).parent/'io-mainline-evidence'/'apt'
        require(task['N'] == image_for(root, APT_RAM) and closed['scientific_status'] == 'NO_PROOF' and
                {p.name for p in prior.iterdir()} == {'start.json','a-hello-received.json','a-hello-send-intent.json'},
                'prior RAM APT owner did not close before write admission')
    if version == APT_RAM:
        original = pin(root/REPLY.owner/'task-1/closed.json')
        verify_predecessor(root, root/APT.owner, original, APT)
        op = verify(closed['operation']).parent
        evidence = op/'io-mainline-evidence'/'apt'
        prior_image = task['N']
        require(prior_image == image_for(root, APT) and closed['scientific_status'] == 'NO_PROOF'
                and sorted(p.name for p in evidence.iterdir()) == ['start.json'],
                'prior APT owner lacks a healthy pre-permit closure')
        require(read(verify(delivery(root, APT)[1]['predecessor'])) == read(verify(original)),
                'prior APT owner has a different M4 baseline')



def owner_binding(request, value):
    grant = read(verify(request['grant']))
    require(grant['task'] == request['task'] and read(verify(request['task']))['N'] == request['N'],
            'M4 control belongs to another task')
    return dict(task=bytes.fromhex(request['task']['sha256']),
                **{key: bytes.fromhex(value['media'][key]) for key in ('identity', 'initial', 'fs_uuid')})


def observe(adapter, request, guard):
    import s22plus_mainline_profile_v1 as profile
    from mainline.s22plus_root_handoff_h0 import m4_collect
    from s22plus_native_session_v3 import Step
    manifest = binding(adapter.root, request['N'])
    version = release(request['N'])
    _, value = delivery(adapter.root, version)
    adapter.recover_transfer_result(Step('install-native-first', 'transfer', 'N'), request)
    grant = read(verify(request['grant']))
    require(host_boot() == grant['host_boot'], 'different M4 grant epoch')
    root = adapter.folder(profile.SELECTION, create=True)
    operation = pin(adapter.directory/'operation.json')
    intent = publish(root/'m4-collection.json', dict(operation=operation, grant=request['grant'], task=request['task']))
    journal = Journal(adapter.directory/'journal')
    journal.append('m4-collection-intent', intent=intent)
    if version in (LOCAL_REBOOT, *PC_MINUTES):
        from mainline.s22plus_root_handoff_h0 import local_service_reboot
        result = local_service_reboot.observe(adapter,request,value,root,guard,pc_power=version in PC_MINUTES,
                                                 power_minutes=PC_MINUTES.get(version),day=version==PC_WATCH,watch_rehearsal=version==PC_WATCH,
                                                 supply=version==PC_SUPPLY,panel_off=PANEL_OFF_DECODER.get(version,False))
    elif version == APT_STAGES:
        from mainline.s22plus_root_handoff_h0 import apt_stages
        result = apt_stages.observe(adapter, request, value, root, guard)
    elif version in HTTP_RELEASES:
        from mainline.s22plus_root_handoff_h0 import apt_release_owner
        result = apt_release_owner.collect(adapter, request, value, root, guard, staged=version in (*STAGED_INSTALLS, *COLD_SERVICES),
                                          cold=apt_release_owner.cold_binding(value) if version in COLD_SERVICES else None,
                                          stage8_terminal=version == APT_STAGE8)
    elif version in LAN_RELEASES:
        from mainline.s22plus_installed_network_h0 import local_readback_owner
        result = local_readback_owner.collect(adapter,request,value,root,guard)
    elif version in EARLY.values():
        import s22plus_early_station_v1 as station
        if version in BV2.values():
            result = bv2_collect(station, adapter, request, value, root, guard, grant)
        else:
            result = station.collect(adapter,request,value,root,guard)
    elif watchdog_family(version):
        from mainline.s22plus_wdt_h0 import watchdog_owner
        result = watchdog_owner.collect(adapter, request, value, root, guard)
    else:
        result = m4_collect.collect(adapter, request, manifest, value, owner_binding(request, value), grant, guard,
                                    grant['deadline_ns'] - m4_collect.ANDROID_RESERVE - m4_collect.DOWNLOAD_OBSERVATION)
    receipt = publish(root/'m4-result.json', dict(intent=intent, proof=result))
    journal.append('m4-collection-complete', receipt=receipt)
    return rederive(adapter, request)


def rederive(adapter, request):
    import s22plus_mainline_profile_v1 as profile
    from cryptography import x509
    from cryptography.exceptions import InvalidSignature
    from mainline.s22plus_root_handoff_h0 import m4_control
    root = adapter.folder(profile.SELECTION)
    version = release(request['N'])
    _, value = delivery(adapter.root, version)
    try:
        binding = None if watchdog_family(version) else owner_binding(request, value)
        if version in EARLY.values():
            import s22plus_early_station_v1 as station
            proof=station.proof(adapter,request,value,root)
        elif watchdog_family(version):
            from mainline.s22plus_wdt_h0 import watchdog_owner
            proof = watchdog_owner.proof(adapter, request, value, root)
        elif version in (LOCAL_REBOOT, *PC_MINUTES):
            from mainline.s22plus_root_handoff_h0 import local_service_reboot
            proof = local_service_reboot.observe(adapter,request,value,root,pc_power=version in PC_MINUTES,
                                                 power_minutes=PC_MINUTES.get(version),day=version==PC_WATCH,watch_rehearsal=version==PC_WATCH,
                                                 supply=version==PC_SUPPLY,panel_off=PANEL_OFF_DECODER.get(version,False))
        elif version == APT_STAGES:
            from mainline.s22plus_root_handoff_h0 import apt_stages
            proof = apt_stages.observe(adapter, request, value, root)
        elif version in HTTP_RELEASES:
            from mainline.s22plus_root_handoff_h0 import apt_release_owner
            proof = apt_release_owner.rederive(adapter, request, value, root, staged=version in (*STAGED_INSTALLS, *COLD_SERVICES),
                                          cold=apt_release_owner.cold_binding(value) if version in COLD_SERVICES else None,
                                          stage8_terminal=version == APT_STAGE8)
        elif version in LAN_RELEASES:
            from mainline.s22plus_installed_network_h0 import local_readback_owner
            proof = local_readback_owner.rederive(adapter,request,value,root)
        else:
            cert = x509.load_pem_x509_certificate(verify(value['credentials']['server.crt']).read_bytes())
            if version == COLD:
                from mainline.s22plus_root_handoff_h0 import m4_readback
                proof = m4_readback.result(root/'m4', cert, binding['task'], m4_readback.predecessor(adapter.root))
            else:
                proof = m4_control.retained_result(root/'m4', cert, **binding)
    except InvalidSignature as error:
        raise ValueError('M4 retained device signature differs') from error
    intent = pin(root/'m4-collection.json')
    receipt = pin(root/'m4-result.json')
    rows = Journal(adapter.directory/'journal').rows()
    require(read(verify(intent)) == dict(operation=pin(adapter.directory/'operation.json'), grant=request['grant'],
                                         task=request['task']) and read(verify(receipt)) == dict(intent=intent, proof=proof)
            and [(r['event'], r['data']) for r in rows if r['event'].startswith('m4-collection-')] ==
            [('m4-collection-intent', dict(intent=intent)), ('m4-collection-complete', dict(receipt=receipt))],
            'M4 signed observation differs from its original owner')
    return dict(proof=proof, receipt=receipt, intent=intent)
