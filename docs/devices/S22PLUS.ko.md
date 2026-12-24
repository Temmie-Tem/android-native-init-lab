# Samsung Galaxy S22+ FYG8

[English](S22PLUS.md) · **한국어**

## 기기

- 삼성 갤럭시 S22+ (`SM-S906N`, `g0q`), 펌웨어 `S906NKSS7FYG8`.
- 퀄컴 SM8450. 제품명은 스냅드래곤 8 Gen 1입니다.
- 이 프로젝트에서 쓴 커널: 지금은 메인라인 Linux 7.2.11과 7.3.11, 그 전에는
  삼성 벤더 Linux 5.10.226.
- 저장소: Android 데이터 파티션은 32 GiB입니다. Linux는 191.458 GiB짜리 ext4
  파티션 `native_data`를 따로 씁니다.

목표는 PC 없이 충전기와 집 Wi-Fi만으로 돌아가는 Debian 홈서버입니다.
단계별 상태는 [GOAL.md](../../GOAL.md)에 있습니다.

## 2026년 12월 25일 현재

실행 한 번은 BOOT 파티션에 이미지 하나를 보내고, 정해진 시간 동안 지켜본 뒤, 원래
BOOT를 되돌리고 Android 상태를 확인하는 순서입니다. 메인라인 Linux를 영구 설치한
것은 아닙니다. 아래 결과는 서로 다른 실행에서 나왔습니다. 한 번의 실행으로 전부
보여 준 적은 없습니다.

### 메인라인 Linux에서 되는 것

| 결과 | 실행에서 확인한 내용 | 근거 |
| --- | --- | --- |
| RAM에서 도는 Debian 서버 | 6시간씩 두 번, Wi-Fi 끊김 없음. 한 번은 7.2.11, 한 번은 7.3.11. | [실행 28](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-28-server5-a-six-hour-debian-server-with-the-operator-logged-in) · [실행 32](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-32-six-hours-on-linux-7311-with-nobody-at-home) |
| 장시간 관찰 | 한 번 부팅해 12시간, 모두 세 번. 정기 점검을 하며 지켜봤고, 첫 실행은 웹 721회와 SSH 721회에 모두 응답했습니다. | [12월 18일](../reports/S22PLUS_V2_SOAK12H_RUN2_2026-12-18.md) · [19일](../reports/S22PLUS_BV2_12H_RUN2_2026-12-19.md) · [20일](../reports/S22PLUS_BV2_ACM_12H_2026-12-20.md) |
| 폰 저장소에서 도는 Debian | 30분 실행 중 약 28분 동안 디스크를 열어 두었습니다. 로그인, `apt`, 정상 닫기까지 됐습니다. | [실행 35](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-35-server7-a-separate-debian-on-the-phones-own-disk) |
| 재시작 뒤에도 남는 파일 | 다음 디스크 실행에서 같은 파일과 패키지를 확인하고 패키지를 하나 더 설치했습니다. | [실행 38](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-38-server7-30b-the-same-debian-after-a-restart-of-the-phone) |
| 부하가 걸린 Wi-Fi | 30분 동안 패킷 407,046개, 전송 54회 모두 성공. 약 11 MB/s. | [실행 19](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-19-packet-id-0-reserved-plus-a-dma-barrier-no-stall-in-30-minutes) |
| 메모리 속도 | 자동 요청을 켜면 18,048과 18,731 MiB/s. 요청이 없던 앞선 실행에서는 약 2,850. | [실행 22](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-22-server4-automatic-memory-speed-and-the-wi-fi-fix-together) · [실행 15](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-15-memory-is-slow-because-nobody-asks-for-speed) |
| 스스로 재시작한 뒤 복귀 | 두 번째 부팅 60.9초에 Wi-Fi와 비상 로그인이 돌아왔습니다. PC 응답도, 키 조작도 없었습니다. | [실행 36](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-36-restart2-wi-fi-and-a-login-after-the-phone-restarts-itself) |
| 워치독 신호를 끊은 뒤 복귀 | 신호를 멈추자 새 부팅이 이어졌습니다. 로그인 전인 47초에 끝났고, 무엇이 리셋했는지는 로그에 없습니다. | [실행 34](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-34-stall1-the-hardware-watchdog-brings-the-phone-back) |
| Linux 7.3.11 | RAM에서 30분 비교한 결과 7.2.11과 속도가 같았습니다. | [실행 30](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-30-first-boot-of-linux-7311-on-this-phone-equal-to-7211) |

### 아직 안 되는 것

- **아직 PC가 필요합니다.** 이미지를 보내고 Android를 되돌리는 일은 PC가 합니다.
  디스크 실행에서는 짧은 쓰기 허가를 45초마다 갱신하는 일도 맡습니다. USB 호스트
  없이 충전기만 꽂고 버티는 실험은 시작하지 않았습니다.
- **쓰기 도중 끊긴 경우는 시험하지 않았습니다.** [복구 실험](../reports/S22PLUS_SERVER7_CUT_H0_2026-12-25.md)은
  설계 단계에서 멈춰 있습니다. 지금까지의 디스크 쓰기는 모두 사람이 지켜볼 때 했습니다.
- **디스크 서버는 아직 7.2.11입니다.** [7.3.11용 저장소 이식](../reports/S22PLUS_SERVER7_STORAGE_7311_H0_2026-12-25.md)은
  PC에서 하는 검사만 통과했습니다.
- **최대 부하에서의 발열은 풀리지 않았습니다.** [실행 13](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-13-wi-fi-stops-answering-while-sending-cpu-load-runs-into-the-heat-stop)에서 코어 여덟 개를
  돌리자 64.6 °C까지 올랐습니다. [실행 31](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-31-server6-short-first-debian-from-the-phones-own-disk-ended-by-our-heat-limit)은 패키지를 설치하다 우리가 정한 65 °C
  한도에 걸려 끝났습니다. [새 냉각 단계](../reports/S22PLUS_SERVER_HEAT_H0_2026-12-24.md)는
  평소 부하에서만 돌려 봤습니다.
- **스스로 재시작해도 서버까지 돌아오지는 않습니다.** 비상 로그인은 120초 뒤 닫히고
  폰은 Download 모드로 갑니다. [재시작 뒤에도 실행을 이어 가는 설계](../reports/S22PLUS_SOLO1_H0_2026-12-25.md)는
  아직 만들지 않았습니다.
- **유선 LAN은 계획만 있고 폰에서 시험하지 않았습니다.** [PC에서 만든 빌드](../reports/S22PLUS_USB_ETHERNET_BUILD_H0_2026-12-23.md)는 있습니다.

규칙을 놓친 일도 있습니다. [실행 26](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-26-cold-check-not-reached-usb-network-never-got-its-carrier), [실행 27](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-27-the-file-survived-the-reboot), [실행 28](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-28-server5-a-six-hour-debian-server-with-the-operator-logged-in), [실행 32](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-32-six-hours-on-linux-7311-with-nobody-at-home)은 예약
메모리를 풀어 둔 채 사람 없이 돌린 실행입니다. 계약은 이 조합을 금지합니다. 네 번 모두
정상으로 끝났고, [검토](../reports/S22PLUS_RDX_AWAY_H0_2026-12-25.md)를 거쳐 예약을
유지하는 이미지를 만들었습니다.

### 다음 단계

예약을 유지한 이미지로 집을 비운 채 여섯 시간을 돌리는 실행입니다. 12월 25일 04시
33분에 시작했고, 이 글을 쓸 때는 결과가 기록되지 않았습니다. 그다음은 PC 없이 쓰기
중단에서 복구하는 일, 그리고 디스크 서버를 7.3.11로 옮기는 일입니다. 지금 상태는
[현재 실험](../operations/CURRENT.md)에 있습니다.

## 메인라인이 여기까지 온 길

| 날짜 | 전환점 | 근거 |
| --- | --- | --- |
| 10월 28일 | 첫 메인라인 이미지. 부팅 로고에서 멈췄고 USB는 조용했습니다. | [ML001](../reports/S22PLUS_MAINLINE_ML001_RUN_2026-10-28.md) |
| 11월 4일 | 케이블을 한 번 뺐다 꽂자 Linux와 USB가 처음 증명됐습니다. | [ML021](../reports/S22PLUS_MAINLINE_ML021_RUN_2026-11-04.md) |
| 11월 5일 | RAM의 Debian이 SSH 명령 하나에 답했습니다. | [ML026](../reports/S22PLUS_MAINLINE_ML026_RUN_2026-11-05.md) |
| 11월 26일 | USB 스위치 칩에 한 번 쓰자 케이블을 다시 꽂을 필요가 없어졌습니다. | [경로 실행](../reports/S22PLUS_MAINLINE_MAX77705_ROUTE_RUN_2026-11-26.md) |
| 11월 28일 | 첫 저장소 쓰기. 순정 Android와 두 번째 메인라인 부팅이 그 값을 읽었습니다. | [ML060과 ML061](../reports/S22PLUS_MAINLINE_ML060_ML061_UFS_PERSISTENCE_PASS_2026-11-28.md) |
| 11월 29일 | `native_data`를 읽기 전용으로 마운트했고, 이어서 표식 하나를 썼습니다. | [ML067](../reports/S22PLUS_MAINLINE_ML067_UFS_NATIVE_MOUNT_PASS_2026-11-29.md) · [ML069](../reports/S22PLUS_MAINLINE_ML069_UFS_NATIVE_WRITE_PASS_2026-11-29.md) |
| 12월 1일 | Wi-Fi로 집 네트워크에 붙어 HTTPS 서버까지 닿았습니다. | [Wi-Fi 연구](../reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#can-the-mainline-station-reach-a-public-https-endpoint) |
| 12월 2일 | 설치된 Debian이 읽기 전용 디스크에서 PID 1로 돌고 LAN으로 SSH를 받았습니다. | [설치본 네트워크](../reports/S22PLUS_INSTALLED_NETWORK_2026-12-02.md) |
| 12월 3일 | 공통 기본 이미지, 그리고 CPU 여덟 개. | [Base v1](../reports/S22PLUS_MAINLINE_BASE_V1_2026-12-03.md) · [SMP](../reports/S22PLUS_MAINLINE_SMP_RUN_2026-12-03.md) |
| 12월 13~14일 | 일부러 멈춘 뒤 손대지 않고 복귀. 꺼진 화면을 관리자가 눈으로 확인. | [정지 실험](../reports/S22PLUS_W3_USB_2026-12-13.md) · [패널](../reports/S22PLUS_SESSION_OLED_2026-12-14.md) |
| 12월 23일 | Wi-Fi가 멈추는 원인이 패킷 ID 0임을 밝혔습니다. | [실행 20](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-20-id-0-allowed-again-stall-at-976-packets-cause-proved) |

방향이 왜 바뀌었는지는 [프로젝트 연혁](../overview/PROJECT_HISTORY.ko.md)에 있습니다.

## 앞선 삼성 벤더 커널 작업

2026년 7월부터 10월까지 이 폰은 삼성 Linux 5.10.226으로 돌았습니다. 처음에는 직접
만든 `/init`를 PID 1로 썼고, 나중에는 Debian을 올렸습니다. 10월 27일 메인라인을
선택하면서 이 작업은 끝났습니다. 결과는 각 실행의 범위 안에서 그대로 유효하고, 풀지
못한 문제도 그대로 남겨 둡니다.

### 사진과 영상

- [디스플레이](S22PLUS_DISPLAY_VISUAL_EVIDENCE.ko.md): P353~P361의 사진과 영상. 비교하기 좋은 순서로 놓았습니다.
- [부팅 HUD](S22PLUS_BOOT_HUD_VISUAL_EVIDENCE.ko.md): PID 1이 자기 상태를 직접 그리는 모습. P376과 P384입니다.

### 증명된 것

- **다시 빌드한 커널.** 삼성이 공개한 같은 버전의 소스로 만든 Full-LTO 커널이 FYG8
  Android를 부팅했습니다. [R3C1](../reports/S22PLUS_FYG8_R3C1_LIVE_RESULT_2026-07-12.md)
- **직접 만든 `/init`를 PID 1로 받아들임.** 커널이 이를 실행하고 정확한 표식 하나를
  남겼습니다. 표식만으로는 첫 사용자 공간 명령까지 증명되지 않았고, 아래 USB 결과가
  그 부분을 채웠습니다. [R4W1-D](../reports/S22PLUS_FYG8_R4W1D_F1_LIVE_PASS_2026-07-21.md)
- **PID 1의 USB 시리얼.** 먼저 [배너](../reports/S22PLUS_FYG8_P325_F1_ACM_PRIMARY_PASS_2026-09-02.md),
  다음은 [양방향 통신과 BusyBox](../reports/S22PLUS_FYG8_P326_F1_BIDIRECTIONAL_USB_BUSYBOX_PASS_2026-09-02.md),
  그다음은 [틀을 갖춘 명령 세 개](../reports/S22PLUS_FYG8_P327_F1_FRAMED_EXEC_FIXED_COMMANDS_PASS_2026-09-02.md)입니다.
- **인증된 세션.** [P3.30](../reports/S22PLUS_FYG8_P330_F1_AUTHENTICATED_COMMAND_PASS_2026-09-03.md)은
  명령 세 개를 실행했습니다. [P3.35](../reports/S22PLUS_FYG8_P335_F1_ATTENDED_RESIDENT_PASS_2026-09-04.md)는
  세션 세 번에 명령 아홉 개를 실행했고 모두 종료 코드 0이었습니다.
- **읽기 전용 셸.** [P347](../reports/S22PLUS_FYG8_P347_OUTPUT_TIMING_PREPARED_2026-09-06.md)은
  세션 다섯 번을 통과했습니다. [P348](../reports/S22PLUS_FYG8_P348_RETAINED_SHELL_PREPARED_2026-09-06.md)은
  세션 여섯 번, 명령 18개, 120초 대기를 통과했고 뒤이은 동작 다섯 개도 마쳤습니다.
  마지막 확인은 시작 후 390초였습니다. 한 시간을 증명한 것은 아닙니다.
- **화면 제어.** P353부터 [P361](../reports/S22PLUS_FYG8_P361_REPEATED_FRAME_PREPARATION_2026-09-07.md)까지
  명령 전달과 복구를 증명했습니다. 깨끗한 화면은 관리자가 보고 촬영한 것이며, 값을
  다시 읽어 확인한 것은 아닙니다.
- **루트 콘솔과 상태 HUD.** [P375](../reports/S22PLUS_FYG8_P375_ROOT_CONSOLE_H0_2026-09-09.md)로
  PID 1에 인증된 루트 명령 콘솔이 생겼습니다. [P376](../reports/S22PLUS_FYG8_P376_BOOT_HUD_H0_2026-09-09.md)은
  그 옆에 상태 글자를 그렸습니다. 이 화면 역시 눈으로 본 관측입니다.
- **네이티브 왕복.** [P384](../reports/S22PLUS_FYG8_NATIVE_ROUNDTRIP_FOLLOWUP_V2_H0_2026-09-10.md)는
  이미지를 설치하고 Download로 갔다가 같은 이미지를 다시 설치한 뒤 Android로
  돌아왔습니다. Download로 들어간 원인은 두 번 모두 증명되지 않았습니다.
- **다시 쓸 수 있는 첫 네이티브 이미지.** [P385](../reports/S22PLUS_FYG8_NATIVE_BASELINE_V1_H0_2026-09-10.md)는
  부팅 두 번에서 각각 연결을 끊었다 다시 붙는 것을 증명했습니다. 영구 설치는 아니었습니다.
- **네이티브 PID 1로 30분.** [P386](../reports/S22PLUS_P385_EXIT_P386_F1_PREPARATION_2026-09-11.md)은
  30분 25초에 걸쳐 인증 점검 네 번을 통과했습니다.
- **저장소 나누기.** 네이티브 파티션을 [만들고](../reports/S22PLUS_NATIVE_GPT_128G_LIVE_2026-09-15.md),
  [늘리고](../reports/S22PLUS_ANDROID32_LIVE_2026-09-16.md),
  [ext4로 포맷했습니다](../reports/S22PLUS_NATIVE_EXT4_FIRST_RUN_2026-09-17.md).
  시험 파일은 새로 부팅한 뒤에도 남아 있었습니다.
- **그 파티션의 Debian이 PID 1.** [P410](../reports/S22PLUS_DEBIAN_HANDOFF_P410_FIRST_RUN_2026-09-30.md)은
  Debian init까지 갔지만 서비스는 없었습니다. [P456](../reports/S22PLUS_DEBIAN_MINIMAL_P456_RUN_2026-10-24.md)이
  처음으로 SSH까지 부팅을 마쳤고 서비스를 120초 지켜봤습니다.
- **재부팅을 넘긴 Debian.** [P458](../reports/S22PLUS_DEBIAN_REBOOT_P458_SUCCESSOR_RUN_2026-10-25.md)은
  부팅 두 번을 통과했습니다. [P459](../reports/S22PLUS_DEBIAN_CRON_P459_RUN_2026-10-25.md)에서는
  cron 작업의 결과가, [P462](../reports/S22PLUS_DEBIAN_PACKAGE_P462_RUN_2026-10-27.md)에서는
  설치한 패키지가 재부팅 뒤에도 남았습니다.
- **같은 전송을 되풀이하지 않는 복구.** P3.19는 USB 증거를 얻지 못했지만 정상 상태로
  끝났습니다. PC에서 검사한 [USB 계획](../reports/S22PLUS_FYG8_P319_SSUSB_UDC_PLAN_CLOSURE_H0_2026-08-24.md)은
  73행이며 빠진 의존성이 없었습니다.

### 관측만 했거나, 실패했거나, 남은 것

- 삼성 순정 USB 시리얼은 [순정 Android](../reports/NATIVE_INIT_V3403_S22PLUS_O0_STOCK_USB_CONTROL_LIVE_2026-07-10.md)에서
  128번 주고받는 데 성공했습니다. 이후 실패와 견줄 대조군이었습니다.
- P3.23과 P3.24가 조용해 보인 것은 PC 도구의 결함 때문이었습니다. P3.36부터
  [P3.39](../reports/S22PLUS_FYG8_P339_INITIAL_CAPTURE_INCIDENT_2026-09-05.md)까지는
  배너만 나오고 인증된 세션은 없었습니다.
- P3.15는 재시작 함수가 실행됐다는 것까지만 증명했습니다. USB 연결은 증명하지 못했습니다.
- RAM 작업 공간 [P349](../reports/S22PLUS_FYG8_P349_RAM_WORKSPACE_PREPARED_2026-09-06.md)는
  PC에서만 시험했습니다. 폰에서 하려던 두 번은 모두 전송 전에 멈췄습니다.
- P363, P364, [P365](../reports/S22PLUS_FYG8_P365_ARM64_AND_PERSISTENCE_PREPARATION_2026-09-08.md)는
  네이티브에서 Download로 가는 길을 증명하지 못했습니다. P365에서는 관리자가 폰을
  만지지 않았는데 Download로 들어가는 것을 봤습니다.
- P386 뒤에 [오래 켜 둔 네이티브](../reports/S22PLUS_NATIVE_RESIDENT_D0_2026-09-14.md)는
  시리얼 콘솔에 답하지 않게 됐습니다. 원인은 찾지 못했습니다.
- 첫 Debian 시도인 [P401](../reports/S22PLUS_DEBIAN_P401_FIRST_RUN_2026-09-23.md)과
  [P404](../reports/S22PLUS_DEBIAN_INSTALLED_BOOT_P404_FIRST_RUN_2026-09-23.md)는 USB에 나타나지 않았습니다.
- USB로 `apt`를 쓰려던 [P463](../reports/S22PLUS_DEBIAN_APT_P463_RUN_2026-10-27.md)은
  PC 도구가 한글 네트워크 이름을 읽지 못해 실패했습니다.
- write-combine 프레임버퍼는 깨져 보이고 cached 버퍼는 멀쩡했던 이유는 증명되지
  않았습니다. 벤더 커널에서 USB가 켜지는 전체 과정도 마찬가지입니다.

### 기록 방법

- [버전, 후보, 실행 이름 규칙](../operations/S22PLUS_FYG8_VERSIONING.md)
- [실행 원장](../operations/CAMPAIGN_LEDGER_S22PLUS.md) · [증거 색인](../reports/S22PLUS_FYG8_NATIVE_PID1_USERSPACE_EXPERIMENT_EVIDENCE_LEDGER_2026-07-22.md)
- [P3.19 USB 감사](../reports/S22PLUS_FYG8_USB_COMPREHENSIVE_INVESTIGATION_AUDIT_H0_2026-08-30.md)
- P3.19 도구: [실행 후 해석기](../../workspace/public/src/scripts/revalidation/s22plus_fyg8_p319_postlive_decoder.py) ·
  [kmsg 시제품](../../workspace/public/src/scripts/analysis/s22plus_fyg8_p319_kmsg_record_envelope.py)

## 규칙이 있는 곳

새 실행은 [S22+ 간소 계약](../operations/S22PLUS_LEAN_CONTRACT.md)을 따릅니다.
[예전 기기 계약](../operations/targets/S22PLUS_FYG8_TARGET_CONTRACT.md)은 역사
기록입니다. 이 페이지는 폰을 만질 권한을 주지 않습니다.
