# Samsung Galaxy S20+ 5G

[English](S20PLUS.md) · **한국어**

## 기기

- 삼성 갤럭시 S20+ 5G (`SM-G986N`, `y2q`, `y2qksx`), 펌웨어 `G986NKSS8IYC2`.
- 퀄컴 SM8250 (`kona`). 제품명은 스냅드래곤 865입니다.
- 이 프로젝트에서 쓴 커널: 지금의 기본 이미지는 메인라인 Linux 7.3.11, 그 전에는
  6.18과 7.2.11. Android는 삼성 벤더 Linux 4.19.113을 그대로 씁니다.
- Android는 Magisk로 루팅돼 있고 TWRP 복구도 설치돼 있습니다.

이 폰은 빠르게 시험해 보는 용도입니다. 오래 켜 두는 서버는 [S22+](S22PLUS.ko.md)가
맡습니다. 남은 문제는 [GOAL_S20PLUS.md](../../GOAL_S20PLUS.md)에 있습니다.

## 2026년 12월 25일 현재

실행 한 번은 BOOT 파티션에 이미지 하나를 보내고, 정해진 시간 동안 지켜본 뒤, 원래
BOOT를 되돌리고 Android 상태를 확인하는 순서입니다. 메인라인 Linux를 영구 설치한
것은 아니며, Debian이 쓰는 내용은 모두 RAM에 있습니다. 아래 결과는 서로 다른 실행에서
나왔습니다. 한 번의 실행으로 전부 보여 준 적은 없습니다.

### 메인라인 Linux에서 되는 것

| 결과 | 실행에서 확인한 내용 | 근거 |
| --- | --- | --- |
| 직접 만든 PID 1 | 11월 29일에 처음. 케이블을 다시 꽂은 뒤 USB로 확인했습니다. | [USB 문답](../reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md) |
| 케이블을 다시 꽂지 않는 USB | USB 스위치 칩에 조건을 확인하고 한 번 쓰는 것으로 충분했습니다. | [실행 4](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-4-usb-on-mainline-without-a-replug) |
| Linux 7.3.11의 Debian | 30분 동안 5분마다 확인할 때 SSH와 웹 서비스가 모두 답했습니다. | [실행 57](../reports/S20PLUS_LEAN_RUNS_2026-12-24.md#run-57-v14h-the-base-on-linux-7311-for-30-minutes) |
| PC 도움 없는 Debian | 9분 실행에서 스스로 시계를 맞추고 `apt`를 썼습니다. 강제 종료와 20초 Wi-Fi 중단 뒤에도 서비스가 돌아왔습니다. | [실행 52](../reports/S20PLUS_LEAN_RUNS_2026-12-24.md#run-52-ct4-no-help-from-the-pc-every-step-passed) |
| 가장 길게 버틴 시간 | 화면을 끄고 약 한 시간. | [실행 33](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-33-base-v12-stays-one-hour-with-the-panel-off) |
| Wi-Fi | 양방향으로 100 MiB씩 세 번. 11.2~11.5 MB/s, 멈춤 없음. | [실행 27](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-27-the-unified-base-on-linux-7211-works-on-its-first-run) |
| 저장소 읽기 | 60초 동안 803.6 MiB/s. 일부러 멈춘 뒤의 복구도 됐습니다. | [실행 43](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-43-u9-recovery-after-a-forced-stop-and-804-mibs-for-a-minute) |
| 화면 끄기 | Debian이 도는 동안 화면이 꺼지는 것을 관리자가 봤습니다. | [실행 23](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-23-the-panel-went-dark-while-debian-kept-running) · [실행 31](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-31-panel-off-confirmed-on-7211-one-hour-stay-refused-by-a-gauge-limit) |
| 메모리 속도 | 디스플레이 클록 하나를 켜 두면 12,663 MiB/s, 끄면 245. | [실행 21](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-21-one-display-clock-keeps-memory-fast) · [실행 22](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-22-gating-that-one-clock-alone-makes-memory-slow) |
| 정밀한 타이머 | 20 ms 대기의 지연이 4 ms에서 57 µs로 줄었습니다. 타이머가 CPU를 깨우는 횟수는 89% 줄었습니다. | [실행 47](../reports/S20PLUS_LEAN_RUNS_2026-12-24.md#run-47-o1a-high-resolution-timers-faster-waits-and-the-same-power) · [실행 48](../reports/S20PLUS_LEAN_RUNS_2026-12-24.md#run-48-o1b-89--fewer-timer-wake-ups-and-still-the-same-power) |

### 아직 안 되는 것

- **Linux가 쓸 저장 공간이 없습니다.** 메인라인 실행에서 디스크에 쓴 적은 없습니다.
  [추천안](../reports/S20PLUS_DISK_SERVER_H0_2026-12-25.md)은 Android 데이터 영역
  안에 위치를 고정한 파일 하나를 두는 것이고, 관리자의 결정을 기다립니다.
- **쉬고 있을 때도 USB 입력 전류가 240 mA 근처입니다.** 타이머가 깨우는 횟수를 줄여도
  그대로였습니다. [실행 54](../reports/S20PLUS_LEAN_RUNS_2026-12-24.md#run-54-v13p-four-idle-power-switches)에서 바꿔 본 네 가지 중 세 가지도 뚜렷한 차이가
  없었습니다. 나머지 하나는 Wi-Fi 절전이 이미 도움이 되고 있음을 보여 줬습니다.
- **멈추면 사람이 필요합니다.** [하드웨어 워치독](../reports/S20PLUS_G986N_WATCHDOG_RETURN_H0_2026-12-23.md)은
  켜지 않습니다. [실행 30](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-30-u4-froze-the-phone-right-after-the-trigger-nothing-learned-about-ufs)에서는 우리 코드의 잘못된 주소 때문에 폰이 굳었고,
  키를 눌러야만 돌아왔습니다.
- **꺼진 화면을 확인하는 데도 사람이 필요합니다.** 누군가 화면을 봐 줘야 실행 시간이
  늘어납니다. [실행 55](../reports/S20PLUS_LEAN_RUNS_2026-12-24.md#run-55-v13h-cut-to-the-short-form-because-nobody-confirmed-the-dark-panel)는 제때 답이 없어 9분으로 끝났습니다.
- **한 시간을 넘긴 적은 없습니다.**

### 다음 단계

여섯 시간 실행입니다. 처음에는 사람이 지켜봅니다. 그다음은 쉬고 있을 때 전력을 쓰는
원인을 찾고, 저장 공간을 정하는 일입니다. 지금 상태는
[현재 실험](../operations/CURRENT.md)에 있습니다.

## 메인라인이 여기까지 온 길

| 날짜 | 전환점 | 근거 |
| --- | --- | --- |
| 11월 22일 | 메인라인 커널과 보드 파일을 만들었습니다. 폰에서는 아직 돌리지 않았습니다. | [호스트 준비](../reports/S20PLUS_G986N_MAINLINE_Y2Q_H0_2026-11-22.md) |
| 11월 25일 | 폰에 보낸 첫 커널. USB도 표식도 없었습니다. | [커널 인계 조사](../reports/S20PLUS_G986N_MAINLINE_HANDOFF_RESEARCH_2026-11-23.md) |
| 11월 27일 | 우리 로더가 삼성 커널을 띄웠고, 그 표식이 복귀한 뒤에도 남았습니다. | [로더 대조](../reports/S20PLUS_G986N_STOCK_DIRECT_HANDOFF_2026-11-26.md) |
| 11월 29일 | 케이블을 다시 꽂은 뒤 PID 1이 새 질문에 USB로 답했습니다. | [USB 문답](../reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md) |
| 12월 2일 | 저장소 컨트롤러 상태를 처음 받았습니다. 저장소 명령은 보내지 않았습니다. | [UFS 조사](../reports/S20PLUS_G986N_UFS_FIRMWARE_AND_HANDOFF_2026-12-01.md) |
| 12월 3~4일 | 케이블을 그대로 둔 USB가 여러 번 실패했습니다. 작업은 여기서 멈췄습니다. | [USB 시험](../reports/S20PLUS_G986N_USB_DOWNLOAD_2026-12-03.md) |
| 12월 23일 | 케이블을 건드리지 않는 USB, 첫 SSH 로그인, Wi-Fi, Debian, 화면 끄기를 하루에 이뤘습니다. | [실행 4](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-4-usb-on-mainline-without-a-replug) · [실행 6](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-6-first-ssh-login-on-mainline) · [실행 14](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-14-on-the-home-wi-fi-from-mainline) · [실행 16](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-16-debian-with-systemd-on-the-s20-on-wi-fi-by-itself) · [실행 23](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-23-the-panel-went-dark-while-debian-kept-running) |
| 12월 24일 | 첫 저장소 읽기, 이어서 저장소를 처음부터 켜기와 고속 전송. | [실행 32](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-32-first-storage-read-under-mainline-hash-matches) · [실행 37](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-37-u6c-first-cold-storage-start-up-on-this-phone) · [실행 41](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-41-u8-cold-start-plus-high-speed-708-mibs-read) |

방향이 왜 바뀌었는지는 [프로젝트 연혁](../overview/PROJECT_HISTORY.ko.md)에 있습니다.

## 앞선 삼성 벤더 커널 작업

2026년 8월부터 9월까지 이 폰의 목표는 삼성 커널에서 직접 만든 `/init`를 단계적으로
띄우는 것이었습니다. 이 목표는 끝내 증명하지 못했습니다. P0, P1, P2 모두 우리
PID 1의 증거 없이 끝났습니다. 위의 메인라인 실행이 PID 1을 증명했지만, 커널이 다릅니다.

### 증명된 것

- **기기 확인과 상태.** 첫 연결에서 [정확한 기기를 기록했고](../reports/S20PLUS_G986N_ONBOARDING_D0_H0_2026-08-12.md)
  다른 두 폰에는 아무것도 보내지 않았습니다.
- **순정 파일.** 펌웨어, BOOT, 커널 소스, 설정을 [모아 검사했습니다](../reports/S20PLUS_G986N_STOCK_ARTIFACT_ACQUISITION_H0_2026-08-13.md).
  순정 커널과 바이트까지 같은 빌드는 증명되지 않았습니다.
- **루팅과 되돌리기.** [Magisk 이미지](../reports/S20PLUS_G986N_MAGISK_BOOTSTRAP_F1_H0_2026-08-13.md)를
  설치한 뒤 순정 BOOT로 되돌렸습니다. 이때 공장 초기화가 필요했습니다.
  [이후 실행](../reports/S20PLUS_G986N_MAGISK_RESIDENT_F1_H0_2026-08-15.md)에서 Magisk를 계속 쓰도록 설치했습니다.
- **N1의 복구.** [N1 실험](../reports/S20PLUS_G986N_NATIVE_CANARY_N1_H0_2026-08-15.md)은
  시작 기록만 남기고 결과는 남기지 못했습니다. 복구는 정상 Android로 끝났습니다.
  이것은 Magisk 모듈이었고 우리 PID 1이 아닙니다.
- **USB 부품.** 순정 커널의 USB 컨트롤러는 `a600000.dwc3`이고
  [필요한 드라이버](../reports/S20PLUS_G986N_NATIVE_USB_SUBSTRATE_H0_D0_2026-08-16.md)가 모두 있습니다.
- **TWRP 복구.** [설치해 유지했고](../reports/S20PLUS_G986N_TWRP_T2_CONNECTED_OWNER_H0_2026-08-31.md),
  출발점이자 복귀 지점으로 [검증했습니다](../reports/S20PLUS_G986N_TWRP_BASELINE_QUALIFICATION_2026-09-08.md).
- **P0 전송과 복귀.** [P0 V3](../reports/S20PLUS_G986N_P0_PID1_ODIN_F1_OWNER_H0_2026-09-01.md)를
  한 번 보내고 한 번 되돌렸습니다. PID 1에 대한 결과는 `NO_PROOF`입니다.
- **클래식 fastboot.** 정해진 읽기 전용 질문 네 개에 [답을 받았습니다](../reports/S20PLUS_G986N_FASTBOOT_GETVAR_CENSUS_2026-09-03.md).
  임시 부팅이 된다는 뜻은 아닙니다. [별도 시험](../reports/S20PLUS_G986N_FASTBOOT_BOOT_SUPPORT_F1_H0_2026-09-03.md)으로도
  확인하지 못했습니다.
- **충돌 로그 메모리.** [순정 pstore 구성](../reports/S20PLUS_G986N_PSTORE_READINESS_D0_2026-09-05.md)을 폰에서 확인했습니다.

### 실패했거나 남은 것

- P0 V3는 180초 동안 USB 배너를 내지 않았습니다. 단계별 기록이 없어 어디서 실패했는지
  알 수 없습니다.
- [PMSG 표식 실험](../reports/S20PLUS_G986N_PMSG_WARM_REBOOT_D1_TRIAL_FAILURE_2026-09-05.md)은
  스크립트 오류로 아무것도 쓰지 못하고 멈췄습니다. [관측 설계](../reports/S20PLUS_G986N_EARLY_BOOT_OBSERVATION_H0_2026-09-05.md)에
  따른 실험이었습니다.
- [P1](../reports/S20PLUS_G986N_P1_RUN_RECOVERY_2026-09-08.md)은 한 번 보내고 정상
  복귀했습니다. 표식은 끝내 읽지 못했습니다.
- [P2](../reports/S20PLUS_G986N_P2_RAM_SNAPSHOT_H0_2026-09-23.md)는 한 번 보내고 한 번
  되돌렸습니다. 메모리 사본 대신 셸 오류가 돌아왔습니다.
- USB 시리얼 이미지 N3-U0은 PC에서 [빌드](../reports/S20PLUS_G986N_N3U0_ACM_HOST_BUILD_H0_2026-08-16.md)와
  [통합 시험](../reports/S20PLUS_G986N_N3U0_EVIDENCE_EXECUTION_INTEGRATION_H0_2026-08-20.md)을
  통과했습니다. 폰에서 돌린 기록은 없습니다.
- [자율 세션 설계](../reports/S20PLUS_G986N_AUTONOMOUS_RESEARCH_SESSION_H0_2026-08-21.md)도
  PC에서만 시험했습니다. 폰에서 돌린 기록은 없습니다.
- 첫 커스텀 부팅 때는 패치한 BOOT와 순정 BOOT 어느 쪽이든 Android 공장 초기화가
  필요했습니다. 원인은 찾지 못했습니다.
- 벤더 커널용 [단계 설계](../plans/S20PLUS_G986N_NATIVE_INIT_PHASED_DESIGN_2026-08-15.md)는
  메인라인으로 대체됐습니다.

## 규칙이 있는 곳

새 실행은 [S20+ 간소 계약](../operations/S20PLUS_LEAN_CONTRACT.md)을 따릅니다.
[예전 기기 계약](../operations/targets/S20PLUS_G986N_TARGET_CONTRACT.md)은 역사
기록입니다. 이 페이지는 폰을 만질 권한을 주지 않습니다.
