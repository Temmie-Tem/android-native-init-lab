# 프로젝트 연혁

[English](PROJECT_HISTORY.md) · **한국어**

> **이 문서는 서술이며 증거가 아닙니다.**
>
> 여기 적힌 어떤 문장도 device authority를 부여하지 않고, 어떤 claim의 정본도
> 아닙니다. 각 항목의 정본은 링크된 report, plan, campaign ledger이며, 현재
> 상태는 `AGENTS.md`의 binding target registry와 각 `GOAL*.md`가 기준입니다.
> 이 문서와 정본이 어긋나면 **정본이 이깁니다.**
>
> 증거 용어(PROVED / observed / designed / unproved)는
> [`../devices/README.ko.md`](../devices/README.ko.md)의 정의를 그대로 씁니다.
> 서로 다른 run의 결과를 합쳐 새로운 end-to-end 성공으로 읽지 마십시오.

이 문서는 2025-11-13 첫 커밋부터 현재까지 저장소가 지나온 길을 시대 단위로
정리합니다. 무엇이 언제 열리고 닫혔는지, 그리고 **왜 방향이 바뀌었는지**를
남기는 것이 목적입니다.

- 기간: 2025-11-13 ~ 2026-12-25
- 커밋: 7,960 (병합 커밋 포함)
- 활동일: 213일 (중간에 5개월 쉼)
- 대상 기기: Galaxy A90 5G → Galaxy S22+ → Galaxy S20+ 5G

합계와 시대별 커밋 수는 커밋 `9b285d53c1` 기준으로 작성일에 따라 git으로 셌습니다.
이 문서의 이전 판은 9월 2일까지의 활동일을 125일로 적었지만, git으로 세면
123일입니다.

일(day) 단위 상세는 이 문서가 아니라 `git log`가 정본입니다. 재생성 가능한
정보를 문서로 굳히지 않습니다.

---

## 한눈에 보기

| # | 시대 | 기간 | 커밋 | 이 시대가 남긴 것 |
| --- | --- | --- | ---: | --- |
| 1 | 씨앗과 휴면 | 2025-11-13 ~ 2026-04-22 | 4 | 타당성 조사만. 이후 5개월 정지 |
| 2 | PID 1 진입 | 2026-04-23 ~ 04-30 | 72 | 재개 당일 native `/init` PID 1 실증. 모듈 경계 확정 |
| 3 | 콘솔화 | 2026-05-02 ~ 05-08 | 114 | `0.9.0`~`0.9.59`. remote shell, 앱 계층, long soak, 하드닝 |
| 4 | 두 축 분리 | 2026-05-09 ~ 05-18 | 136 | flash축/연구축 분리. 호스트 하네스와 broker |
| 5 | Wi-Fi 대장정 | 2026-05-19 ~ 06-06 | 1,754 | native WLAN association·DHCP·IP 통신 도달. 최대 난관 |
| 6 | 계약 기반 운영 | 2026-06-07 ~ 06-13 | 319 | `AGENTS.md`·`GOAL.md`·`tests/` 도입. 운영 성격 전환 |
| 7 | 하드웨어 스택 | 2026-06-14 ~ 06-27 | 903 | 오디오 → 비디오 → 입력 → GPU 직접 렌더 |
| 8 | 커널 REPL과 Debian | 2026-06-28 ~ 07-05 | 608 | 런타임 커널 호출 증명, 자가 플래시, Debian PID 1/SSH |
| 9 | 두 번째 기기와 프로세스 | 2026-07-06 ~ 07-31 | 914 | S22+ 리빌드 커널 부팅, `/init` exec 수용, 위험등급 정식화 |
| 10 | 세 기기 병행과 공개 | 2026-08-01 ~ 09-02 | 942 | S20+ 합류, OSS 표면, USB 프론티어 심층 규명 |
| 11 | 네이티브 콘솔과 데이터를 둘 자리 | 2026-09-03 ~ 09-17 | 413 | S22+ 콘솔, 상태 화면, 전용 ext4 파티션 |
| 12 | 벤더 커널 위의 Debian | 2026-09-19 ~ 10-27 | 182 | 부팅부터 SSH까지, 연속 두 번. 그리고 메인라인 선택 |
| 13 | 메인라인, 침묵에서 USB까지 | 2026-10-28 ~ 11-26 | 342 | 조용한 이미지 스무 개, 케이블 한 번, USB 스위치 쓰기 한 번 |
| 14 | 저장소, Wi-Fi, 첫 장시간 실행 | 2026-11-27 ~ 12-22 | 841 | S22+ 디스크, Wi-Fi, CPU 여덟 개, 한 번 부팅해 12시간 |
| 15 | 짧은 계약과 서버 두 대 | 2026-12-23 ~ 12-25 | 416 | 한 쪽짜리 계약, 두 폰의 Debian, 재시작 뒤에도 남는 S22+ 파일 |

---

## 제1기 — 씨앗과 휴면

**2025-11-13 ~ 2026-04-22 · 커밋 4**

저장소 이름은 `A90_5G_rooting`이었고, 대상은 Galaxy A90 5G 하나였습니다. 벤더
커널 위에 정적 `/init`를 올릴 수 있는지에 대한 문헌 조사와 문서화만
이루어졌습니다(Phase 0). 이후 **약 5개월간 커밋이 없습니다.**

이 공백은 프로젝트 서술에서 지워야 할 흠이 아니라, 재개 시점에 방향이 크게
정리되어 돌아온 이유이기도 합니다.

---

## 제2기 — PID 1 진입

**2026-04-23 ~ 04-30 · 커밋 72**

재개 당일에 근본 가정이 닫혔습니다. Stage 0 기준점 캡처 → Stage 1 → Stage 2 →
**Stage 3에서 native Linux `/init`가 PID 1로 진입**했습니다. 스톡 Samsung
Linux 4.14.190 벤더 커널 위에서입니다.

같은 주에 프로젝트 정체성이 바뀝니다. 04-25 커밋
`Reframe project around native init userspace` — 목표가 "루팅"에서 **"벤더 커널
위의 자체 native userspace"**로 재정의됩니다. 저장소 이름이 실제로 바뀌는 것은
이보다 3개월 뒤지만, 방향 전환은 여기입니다.

이 시대에 확립된 것:

- serial console과 host bridge, sysfs·input 프로브, 화면 없이 물리 버튼만으로
  조작하는 blind menu
- `cmdv1` / `cmdv1x` framed shell 프로토콜 — 이후 모든 호스트 툴링의 공통 채널
- HUD, KMS/draw, display 캘리브레이션
- `v80`~`v87` 모듈 분할로 **현재까지 유지되는 모듈 경계** 확정:
  `init_main` / `util`·`log`·`timeline`·`dev`·`storage` /
  `console`·`shell`·`cmdproto`·`run` / `metrics`·`kms`·`draw`·`hud`·`input`·`menu`

---

## 제3기 — 콘솔화

**2026-05-02 ~ 05-08 · 커밋 114**

`0.9.0`(v100) remote shell 프로토타입부터 `0.9.59`(v159)까지, **사이클과 실제
flash가 1:1로 움직인 유일한 시기**입니다. 진입점 확보가 끝났으니 이제 반복
운용 가능한 콘솔로 만드는 단계입니다.

- 서비스 매니저 뷰, 진단 번들, 앱 계층 분리(about / displaytest / inputmonitor /
  cpustress)
- BusyBox 1.36.1 정적 빌드와 toybox 폴백 — 단, native PID 1 셸은 BusyBox에
  의존하지 않도록 유지
- long soak 계층: 기반 → 상태 → 상관 → 슈퍼바이저 → 호스트 단절 분류기,
  전력·발열 추세
- 외부 보안 리뷰 지적을 받아 하드닝 배치 1~6 (`0.9.24`~`0.9.26`)
- 커널 능력 인벤토리, pstore·watchdog·tracefs 타당성

버전 두 축(실제 flash `0.9.x` vs 연구 사이클 `vNNN`)의 규칙은
[`../operations/VERSIONING_POLICY.md`](../operations/VERSIONING_POLICY.md)와
[`VERSIONING.md`](VERSIONING.md)를 따릅니다. 버전별 이력은
[`../../CHANGELOG.md`](../../CHANGELOG.md)가 정본입니다.

---

## 제4기 — 두 축 분리와 호스트 하네스

**2026-05-09 ~ 05-18 · 커밋 136**

`v159` 이후 **숫자 버전과 연구 사이클이 분리**됩니다. 실제 flash는 드물게,
연구 사이클은 독립적으로 진행하는 구조입니다. flash가 비싸고 위험한 동작이라는
인식이 운영에 반영된 첫 지점입니다.

- `v160`~`v169` 안정성 축: NCM TCP, 스토리지 IO, 프로세스 동시성, 스케줄러
  지연, USB 복구
- `v170`~`v177` 호스트 하네스: observer API, module runner, evidence bundle,
  long-run supervisor, safety gate
- `v185`~`v195` communication broker: 프로토콜, 백엔드, 감사, 인증 하드닝
- `v232`~`v241`에서 Android linker·property·namespace 재현 시도 → linker
  early-abort 호출지점 매핑

마지막 항목이 다음 시대의 진입로입니다. Wi-Fi를 켜려면 Android 런타임의 일부를
native 환경에서 흉내내야 한다는 사실이 여기서 드러납니다.

---

## 제5기 — Wi-Fi 대장정

**2026-05-19 ~ 06-06 · 커밋 1,754 (전체의 22%)**

프로젝트 최대 난관입니다. Qualcomm WLAN 스택은 커널 드라이버 하나로 끝나지
않고 CNSS ↔ QRTR ↔ WLFW ↔ ICNSS ↔ 모뎀/eSoC ↔ PMIC가 서로를 기다리는
구조인데, 이걸 Android 프레임워크 없이 손으로 재현해야 했습니다.

주요 경유지:

- private property namespace 증명, execns private Binder devnode, VNDK linker
  경로, VINTF Wi-Fi 선언 수집
- native Wi-Fi SELinux 핸드오프 증명, 정책 로드, scan-only 게이트
- 모뎀 서브시스템 hold/offlining, QRTR 등록, service-manager 순서 규명
- SSCTL boot proof (`0.9.65`~`0.9.67`), qrtr-ns boot hook (**`0.9.68` / v724,
  2026-05-24 — 변경 기록의 마지막 항목. 이후 A90 이미지는 다른 곳에 기록**)
- peripheral manager 경계 추적, per-proxy 타이밍 단축(2159ms → 800ms),
  mdm_helper SELinux 컨텍스트 수리, eSoC 트리거 경로
- PMIC pinctrl·GPIO 재현, WLAN-PD DIAG 세션, macloader 게이트

**결과 (PROVED, run-scoped):** 서로 분리된 bounded experiment에서 내부
ICNSS/qcacld WLAN 경로가 association → DHCP → IP traffic까지 도달했습니다.
2026-06-05에 native `wlan0` link-up과 최소 스캔 게이트가 닫혔고, 06-06에 connect와
ping 검증이 활성화됐습니다.

- 호스트 분석: [`../reports/WLAN0_ASSOCIATION_REGULATORY_HOST_ANALYSIS_2026-06-05.md`](../reports/WLAN0_ASSOCIATION_REGULATORY_HOST_ANALYSIS_2026-06-05.md)
- 베이스라인 QA hold: [`../reports/NATIVE_INIT_WIFI_BASELINE_QA_HOLD_2026-06-06.md`](../reports/NATIVE_INIT_WIFI_BASELINE_QA_HOLD_2026-06-06.md)
- 이후 소유권 증거: [`../reports/A90_NATIVE_WIFI_OWNERSHIP_PERMANENCE_EVIDENCE_H0_2026-08-15.md`](../reports/A90_NATIVE_WIFI_OWNERSHIP_PERMANENCE_EVIDENCE_H0_2026-08-15.md)

이 시대가 남긴 방법론적 교훈은 A90 페이지에 남아 있습니다. 긴 우회(외부
SDX50M/eSoC/PCIe 추격) 끝에 실제 게이트는 **내부 모뎀 경로**였다는 것이고,
이 "잘못된 레이어를 한참 추격 → 진짜 게이트 발견 → 안전 체크포인트 남기고
닫음" 패턴은 이후 모든 에픽에서 반복됩니다.

---

## 제6기 — 계약 기반 운영 도입

**2026-06-07 ~ 06-13 · 커밋 319**

Wi-Fi가 닫힌 직후 워크스페이스를 재구성하고, transport 계층을 공통화하고,
Wi-Fi 자동연결과 HUD를 제품화합니다. 그리고 **2026-06-12에 프로젝트 성격이
바뀝니다.**

같은 날 `AGENTS.md`, `GOAL.md`, `tests/`가 함께 생깁니다. 이때부터:

- 작업은 `STATE → SELECT → DESIGN → IMPLEMENT → STATIC VALIDATE → DEVICE →
  REPORT → COMMIT` 사이클을 따릅니다
- 모든 claim에 증거 등급(PROVED / observed / designed / unproved)이 붙습니다
- 기기 작업은 binding target contract 없이는 열리지 않습니다
- 06-13에 회귀 테스트가 대량 투입되어 host-only 검증 층이 생깁니다

직전까지 커널 관측 능력의 한계를 분류하던 흐름(V2191, BPF, JOPP/ROPP slide,
kallsyms 심볼화)이 여기서 커널 내부 연구로 이어집니다.

**이 시점 이후의 모든 결과는 증거 계약 아래에서 생산됐습니다.** 그 이전 결과를
읽을 때는 이 차이를 감안해야 합니다.

---

## 제7기 — 하드웨어 스택

**2026-06-14 ~ 06-27 · 커밋 903**

휴면 상태의 벤더 하드웨어를 한 서브시스템씩 깨우는 시대입니다.

**USB 가젯 런타임 제어** — `usb status`, mass-storage expose/remove, identity
rodata 패치, multi-LUN. v2321이 롤백 체크포인트로 승격됩니다.
[`../reports/NATIVE_INIT_V2321_USB_CLEAN_IDENTITY_RODATA_LIVE_2026-06-14.md`](../reports/NATIVE_INIT_V2321_USB_CLEAN_IDENTITY_RODATA_LIVE_2026-06-14.md)

**오디오 / ADSP** — 이 시대의 최대 난관. tinyalsa 인벤토리에서 시작해 ACDB
(오디오 캘리브레이션 DB) 재현으로 들어갑니다. cal12 mem-handle 블로커,
send-v5 데드락 역공학, AFE 토폴로지 게이트를 거쳐 SET-cal 캡처·리플레이
경로가 완성됩니다.

> **PROVED (run-scoped):** bounded live run에서 SM8150 audio card를
> materialize하고, 필요한 calibration과 route를 replay하고, 내장 스피커로 PCM
> write/drain을 수행한 뒤 route를 cleanup하고 exact rollback 경로로
> 복귀했습니다.
> [`../reports/NATIVE_INIT_V2814_AUDIO_CORE_PROMOTION_CANDIDATE_MARKER_LOSS_TOLERANT_LIVE_2026-06-19.md`](../reports/NATIVE_INIT_V2814_AUDIO_CORE_PROMOTION_CANDIDATE_MARKER_LOSS_TOLERANT_LIVE_2026-06-19.md)

**비디오와 입력** — 프레임 스트리밍, A/V 싱크, 압축 스트림 포맷. 이어서
doomgeneric 이식과 시리얼 기반 입력 브리지, DRM plane·pageflip 케이던스
최적화. 화면·입력·오디오가 동시에 도는 상태가 여기서 처음 만들어집니다.

**GPU** — Adreno 직접 제어. 셰이더 출력, 캐시 무효화, 클립 가드밴드를 거쳐
KMS 위 삼각형 렌더와 compute 셰이더, 2D 텍스처까지 도달합니다.

**커널 보안 트랙 개시** — 06-27에 PROCA/FIVE UAF 후보가 기록되고 Tier-0에서
실증 트리거가 확인됩니다(비치명, 기기 생존). 수동 UAF 재사용 제어성은
**NEGATIVE**로 닫힙니다.
[`../reports/KERNEL_SECURITY_TIER2_KASAN_LITE_RECLAIM_DUMP_2026-06-28.md`](../reports/KERNEL_SECURITY_TIER2_KASAN_LITE_RECLAIM_DUMP_2026-06-28.md)

---

## 제8기 — 커널 REPL과 Debian

**2026-06-28 ~ 07-05 · 커밋 608**

06-28에 **RKP 하에서 정적 커널 `.text` 패치가 부팅됨(VIABLE)**이 기록되고,
목표가 Tier-2 런타임 커널 REPL로 재차터됩니다. kallsyms 추출기의 ULEB128 루트
디코드를 고친 뒤 커널 함수를 런타임에 호출하고 계약을 증명하는 체계가
만들어집니다(`filp_open`, `kernel_read`, `memchr`, `kmemdup` 등 다수).

이 시대에는 오퍼레이터 정정이 여러 번 기록됩니다 — "블로커는 할당자 ABI가
아니라 MAP 오라벨", "맵 감사가 UNSOUND하니 그걸로 디코더를 재작성하지 말 것",
"resident-session은 1-타깃이 아니라 세션을 PACK해야 함". **틀린 방향을 문서에
남기고 되돌리는 방식**이 이때 자리잡습니다.

병행해서 self-dd 자가 플래시가 fail-closed 가드와 폴트 주입 테스트를 갖추고
호스트 자가 플래시 라이브 PASS에 도달합니다.

그리고 server-distro 에픽이 열립니다:

- D0 Debian rootfs 빌더와 호스트 스테이징 → **D1 chroot MVP** → **D2 chroot 내
  SSH** → D4C userdata 포맷·채우기
- WSTA 시리즈: Debian STA Wi-Fi, 패킷 필터 컨트롤 플레인, 아웃바운드 터널,
  seccomp 로더, durable HUD presenter, 콜드부팅 지속성
- [`../reports/A90_PHASE3_DEBIAN_NETWORK_SSH_OWNERSHIP_H0_2026-08-03.md`](../reports/A90_PHASE3_DEBIAN_NETWORK_SSH_OWNERSHIP_H0_2026-08-03.md)

Debian PID 1 자체의 증명은 이후 7월 말에 확정됩니다:
[`../reports/A90_V3404_D3_WORK_COPY_POSTMORTEM_DEBIAN_PID1_PROVEN_2026-07-31.md`](../reports/A90_V3404_D3_WORK_COPY_POSTMORTEM_DEBIAN_PID1_PROVEN_2026-07-31.md)

---

## 제9기 — 두 번째 기기와 프로세스 정식화

**2026-07-06 ~ 07-31 · 커밋 914**

07-06에 **Galaxy S22+ (`SM-S906N`, FYG8)**가 합류합니다. 방법론이 기기에
종속되지 않는지 검증하는 것이 목적입니다. 시작은 순탄하지 않았습니다 —
recovery loop, disabled vbmeta 블로커, 공장초기화 복구를 거칩니다.

**M 시리즈 (부팅 증거 채널 확보)** — Magisk 부팅 캡처, pstore/ramoops 시도,
그리고 호스트 발견: *진짜 지속성은 mainline ramoops가 아니라 삼성
`sec_debug`(debug_level)*. EUD는 TZ 게이트(rc:-22)로 닫히고 DTS-exact QMP-PHY
전력 기질로 피벗합니다.

**O 시리즈 (양성 대조군)** — 스톡 ACM이 실제로 동작함을 먼저 증명해 관측
장비 자체를 검증합니다.
[`../reports/NATIVE_INIT_V3403_S22PLUS_O0_STOCK_USB_CONTROL_LIVE_2026-07-10.md`](../reports/NATIVE_INIT_V3403_S22PLUS_O0_STOCK_USB_CONTROL_LIVE_2026-07-10.md)

**R 시리즈 (커널 리빌드)** — Full-LTO R1, static R2를 닫고:

> **PROVED:** source-matched 리빌드 커널이 실제 기기에서 Android를
> 부팅했습니다.
> [`../reports/S22PLUS_FYG8_R3C1_LIVE_RESULT_2026-07-12.md`](../reports/S22PLUS_FYG8_R3C1_LIVE_RESULT_2026-07-12.md)

> **PROVED:** direct native candidate가 현재 PID 1 상태에서 수용된 `/init`
> exec에 도달했습니다.
> [`../reports/S22PLUS_FYG8_R4W1D_F1_LIVE_PASS_2026-07-21.md`](../reports/S22PLUS_FYG8_R4W1D_F1_LIVE_PASS_2026-07-21.md)

**같은 시기에 안전 체계가 정식화됩니다.** 07-21에
[`../operations/DEVICE_ACTION_RISK_TIERS.md`](../operations/DEVICE_ACTION_RISK_TIERS.md)와
[`../operations/DEVICE_ACTION_PROCESS_V2.md`](../operations/DEVICE_ACTION_PROCESS_V2.md)가
생기면서 D0/D1/F1 위험 등급과 boot-only F1 절차, 재사용 가능한 F1 어댑터가
공통 계층이 됩니다. 재개 가능한 Odin transition core, one-shot 라이브 정책,
소비된 후보의 영구 폐기 규칙도 이때 자리잡습니다.

07-19에 저장소 이름이 `A90_5G_rooting`에서 **`android-native-init-lab`**으로
바뀝니다. 단일 기기 프로젝트의 종료입니다.
[`../reports/REPOSITORY_RENAME_ANDROID_NATIVE_INIT_LAB_2026-07-19.md`](../reports/REPOSITORY_RENAME_ANDROID_NATIVE_INIT_LAB_2026-07-19.md)

07-24부터 **P 시리즈 USB 프론티어**가 시작됩니다. SSUSB 타임아웃이 처음
프론티어로 기록되고, [9월 2일](../reports/S22PLUS_FYG8_P325_F1_ACM_PRIMARY_PASS_2026-09-02.md)
첫 USB 배너를 받을 때까지 이어집니다. UCSI 레이스, PMIC GLINK 활성화
경로, kprobe 기반 전기적 경계 측정이 이 시기에 닫힙니다.

증거 색인:
[`../reports/S22PLUS_FYG8_NATIVE_PID1_USERSPACE_EXPERIMENT_EVIDENCE_LEDGER_2026-07-22.md`](../reports/S22PLUS_FYG8_NATIVE_PID1_USERSPACE_EXPERIMENT_EVIDENCE_LEDGER_2026-07-22.md)

---

## 제10기 — 세 기기 병행과 공개

**2026-08-01 ~ 2026-09-02 · 커밋 942**

세 갈래가 동시에 굴러갔습니다. 이 구조는 오래가지 않았습니다. A90은 중단됐고, 나머지
두 폰은 제13기에 메인라인 Linux로 옮겨 갑니다.

### A90 — self-built kernel 트랙

resident install과 reviewed D1 fast loop가 활성화되고, switch_root가 반복
증명됩니다. 08-10에 **H15~H17이 read-only UFS 직접 handoff를 검증**하면서 이전의
수 GB SD work-copy 의존이 제거됩니다.

08-12의 devtmpfs 노출 사고를 계기로 이전 공유 네임스페이스 설계가 폐기되고,
더 작은 **isolated Debian** 아키텍처가 선택됩니다:
[`../plans/A90_HEADLESS_NATIVE_WIFI_ISOLATED_DEBIAN_DESIGN_2026-08-14.md`](../plans/A90_HEADLESS_NATIVE_WIFI_ISOLATED_DEBIAN_DESIGN_2026-08-14.md)

08-21~23에 self-built kernel 트랙이 진전합니다. exact Snapdragon LLVM 10.0.7을
확보해 변경되지 않은 CFP/JOPP/ROPP 구성을 재현하고, H34에서 `rtic_mp`가 누락된
채 stale stock RTIC DTB가 유지된 아티팩트 불일치를 규명하고, public MPGen
locator를 수리해 deterministic 재현에 도달합니다.

- [`../reports/A90_EXACT_SNAPDRAGON_LLVM_1007_STOCK_REBUILD_H28_H0_2026-08-21.md`](../reports/A90_EXACT_SNAPDRAGON_LLVM_1007_STOCK_REBUILD_H28_H0_2026-08-21.md)
- [`../reports/A90_H34_RTIC_MP_STALE_DTB_HOST_CAUSAL_ANALYSIS_H0_2026-08-22.md`](../reports/A90_H34_RTIC_MP_STALE_DTB_HOST_CAUSAL_ANALYSIS_H0_2026-08-22.md)
- [`../reports/A90_RTIC_LOCATOR_REPAIRED_DETERMINISTIC_REBUILD_H0_2026-08-23.md`](../reports/A90_RTIC_LOCATOR_REPAIRED_DETERMINISTIC_REBUILD_H0_2026-08-23.md)

**이는 host-side 구조적 일치(PROVED)이며 boot result가 아닙니다.** H35 패키지는
bounded canary로 리뷰됐지만 live transaction이 candidate write 이전에 실패해
**unproved**이며 replay할 수 없습니다:
[`../reports/A90_H35_NATIVE_RECOVERY_COMMAND_PREWRITE_FAILURE_2026-08-23.md`](../reports/A90_H35_NATIVE_RECOVERY_COMMAND_PREWRITE_FAILURE_2026-08-23.md)

### S22+ — USB 프론티어 심층 규명

P3.xx가 이어집니다. 이 시대의 두 발견이 프론티어를 옮겼습니다.

**첫째, 08-11에 의심이 이동합니다.** in-kernel 경로가 refute된 뒤 Max77705
D+/D− mux가 후보로 올라오고, 08-17~20에 집중 규명이 이루어집니다: mux는
modprobe로 전환된다, 부트로더가 COM_OPEN을 쓰므로 상속 전제는 refuted,
CONTROL1 다섯 값의 의미, RDX 브링업은 5회 호출이고 실패한 MUIC 프로브는
조용하다, NoAutoIBUS는 재부팅을 생존한다.

**둘째, 08-21에 관측 기반 자체의 결함이 드러납니다** — *감사하던 vmlinux가
실제로 flash된 Image의 것이 아니었습니다.* 후보 런타임은 materialized
sources에서 읽어야 한다는 규율이 여기서 나옵니다.

당시의 정적 폐쇄와 종합 감사:

- [`../reports/S22PLUS_FYG8_P319_SSUSB_UDC_PLAN_CLOSURE_H0_2026-08-24.md`](../reports/S22PLUS_FYG8_P319_SSUSB_UDC_PLAN_CLOSURE_H0_2026-08-24.md)
- [`../reports/S22PLUS_FYG8_USB_COMPREHENSIVE_INVESTIGATION_AUDIT_H0_2026-08-30.md`](../reports/S22PLUS_FYG8_USB_COMPREHENSIVE_INVESTIGATION_AUDIT_H0_2026-08-30.md)

08-29에는 S22+에 한정된 **비례적 pre-F1 자율 레인**이 정의됩니다. 이 권한은
다른 타깃으로 이전되지 않습니다.

### S20+ — 세 번째 기기

08-12에 **Galaxy S20+ 5G (`SM-G986N`)**가 격리된 D0 온보딩 대상으로
합류합니다. A90·S22+와 달리 처음부터 계약·위험등급 체계 아래에서 시작한
유일한 기기입니다.

- exact 온보딩: [`../reports/S20PLUS_G986N_ONBOARDING_D0_H0_2026-08-12.md`](../reports/S20PLUS_G986N_ONBOARDING_D0_H0_2026-08-12.md)
- 스톡 아티팩트: [`../reports/S20PLUS_G986N_STOCK_ARTIFACT_ACQUISITION_H0_2026-08-13.md`](../reports/S20PLUS_G986N_STOCK_ARTIFACT_ACQUISITION_H0_2026-08-13.md)
- 단계 설계: [`../plans/S20PLUS_G986N_NATIVE_INIT_PHASED_DESIGN_2026-08-15.md`](../plans/S20PLUS_G986N_NATIVE_INIT_PHASED_DESIGN_2026-08-15.md)
- native canary N1: [`../reports/S20PLUS_G986N_NATIVE_CANARY_N1_H0_2026-08-15.md`](../reports/S20PLUS_G986N_NATIVE_CANARY_N1_H0_2026-08-15.md)
- USB substrate: [`../reports/S20PLUS_G986N_NATIVE_USB_SUBSTRATE_H0_D0_2026-08-16.md`](../reports/S20PLUS_G986N_NATIVE_USB_SUBSTRATE_H0_D0_2026-08-16.md)
- N3-U0 (dormant): [`../reports/S20PLUS_G986N_N3U0_EVIDENCE_EXECUTION_INTEGRATION_H0_2026-08-20.md`](../reports/S20PLUS_G986N_N3U0_EVIDENCE_EXECUTION_INTEGRATION_H0_2026-08-20.md)
- 자율 연구 인프라 (비활성): [`../reports/S20PLUS_G986N_AUTONOMOUS_RESEARCH_SESSION_H0_2026-08-21.md`](../reports/S20PLUS_G986N_AUTONOMOUS_RESEARCH_SESSION_H0_2026-08-21.md)

08-31에 boot recovery canary F1과 TWRP T2 recovery owner가 활성화되고, 09-01에
TWRP boot identity D0가 증명됩니다. **N3-U0 ACM 경로와 자율 연구 인프라는
host-qualified 상태이지만 의도적으로 활성화되지 않았습니다.** 이후 폰에서 돌린
기록도 없습니다.

### 공개 표면

08-07에 OSS 표면이 정리됩니다 — NOTICE 서드파티 목록 정정과 mkbootimg 라이선스
동봉, `.github` 구성, 공개 트리 식별자 정리 정책. 08-09에는 host 테스트
스위트의 베이스라인과 실패 분류 체계가 기록되고, 08-10에 한국어 README가
완성됩니다.

---

## 제11기 — 네이티브 콘솔과 데이터를 둘 자리

**2026-09-03 ~ 09-17 · 커밋 413**

9월 2일, S22+에서 직접 만든 PID 1이 처음으로 USB에 답했습니다. 그 뒤 2주 동안 이를
쓸 만한 것으로 다듬었습니다. 커널은 여전히 삼성 것이었습니다.

- USB로 연 인증 세션, 읽기 전용 셸, 루트 콘솔:
  [P3.30](../reports/S22PLUS_FYG8_P330_F1_AUTHENTICATED_COMMAND_PASS_2026-09-03.md),
  [P348](../reports/S22PLUS_FYG8_P348_RETAINED_SHELL_PREPARED_2026-09-06.md),
  [P375](../reports/S22PLUS_FYG8_P375_ROOT_CONSOLE_H0_2026-09-09.md)
- PID 1이 패널에 자기 상태를 직접 그렸습니다. 화면은 [눈으로 보고 촬영한](../devices/S22PLUS_BOOT_HUD_VISUAL_EVIDENCE.ko.md)
  것이며 값을 다시 읽어 확인하지는 않았습니다
- [다시 쓸 수 있는 첫 네이티브 이미지](../reports/S22PLUS_FYG8_NATIVE_BASELINE_V1_H0_2026-09-10.md)와
  [30분 네이티브 실행](../reports/S22PLUS_P385_EXIT_P386_F1_PREPARATION_2026-09-11.md)
- Android 옆에 만든 [Linux 파티션](../reports/S22PLUS_NATIVE_GPT_128G_LIVE_2026-09-15.md)과
  그 위의 [ext4](../reports/S22PLUS_NATIVE_EXT4_FIRST_RUN_2026-09-17.md)

모두 잘된 것은 아닙니다. 더 오래 켜 둔 네이티브는 [답을 멈췄고](../reports/S22PLUS_NATIVE_RESIDENT_D0_2026-09-14.md)
원인을 찾지 못했습니다. S20+의 [P1 실험](../reports/S20PLUS_G986N_P1_RUN_RECOVERY_2026-09-08.md)은
PID 1의 증거 없이 끝났습니다.

**방향이 바뀐 이유:** 콘솔과 화면이 동작했고, 파티션이 생기면서 S22+에 진짜 시스템을
올릴 자리가 마련됐습니다. 다음 질문은 Debian이었습니다.

---

## 제12기 — 벤더 커널 위의 Debian

**2026-09-19 ~ 10-27 · 커밋 182**

"Debian init가 실행된다"에서 "Debian을 쓸 수 있다"까지 한 달이 걸렸습니다.

첫 시도인 [P401](../reports/S22PLUS_DEBIAN_P401_FIRST_RUN_2026-09-23.md)은 USB에
나타나지 않았습니다. 9월 30일 [P410](../reports/S22PLUS_DEBIAN_HANDOFF_P410_FIRST_RUN_2026-09-30.md)이
Debian init를 PID 1로 증명했지만 서비스도 로그인도 없었습니다.
[10월 13일 검토](../reports/S22PLUS_DEBIAN_INTEGRATION_SYNTHESIS_2026-10-13.md)는 실험
세 번에 똑같이 들어간 잘못된 장치 이름을 찾았습니다. 우리가 만든 검사 코드의
실수였습니다. 다만 이것만으로 모든 실패가 설명되지는 않는다고 적었습니다.

10월 24일 [P456](../reports/S22PLUS_DEBIAN_MINIMAL_P456_RUN_2026-10-24.md)이 끝까지
갔습니다. 부팅부터 SSH까지 이어졌고 서비스를 120초 지켜봤습니다. 이어서
[두 번째 부팅](../reports/S22PLUS_DEBIAN_REBOOT_P458_SUCCESSOR_RUN_2026-10-25.md)과
[재부팅 뒤에도 남는 패키지](../reports/S22PLUS_DEBIAN_PACKAGE_P462_RUN_2026-10-27.md)를 확인했습니다.

S20+에서는 9월 23일의 [P2 실험](../reports/S20PLUS_G986N_P2_RAM_SNAPSHOT_H0_2026-09-23.md)이
벤더 커널의 마지막 실험이었습니다. P0, P1처럼 PID 1의 증거 없이 끝났습니다. 이 폰은
그 뒤 11월 말까지 쉬었습니다.

같은 무렵의 실패 두 번은 폰과 관계가 없었습니다. [한 번](../reports/S22PLUS_DEBIAN_REBOOT_P458_RUN_2026-10-25.md)은
명령을 기록하기도 전에 우리가 정한 제한 시간이 2.2초 지나 있었습니다.
[다른 한 번](../reports/S22PLUS_DEBIAN_APT_P463_RUN_2026-10-27.md)은 PC 도구가 한글 네트워크
이름을 읽지 못했습니다. 10월 27일의 [비용 검토](../reports/S22PLUS_PROCEDURE_COST_AUDIT_H0_2026-10-27.md)는
절차 일부가 얻는 것에 비해 너무 비싸다고 평가했습니다.

**방향이 바뀐 이유:** 같은 날 나온 [평가](../reports/S22PLUS_MAINLINE_SERVER_ASSESSMENT_H0_2026-10-27.md)는
화면 없는 서버에는 메인라인 Linux가 낫다고 권했습니다. 자매 기종 S22의 공개 이식
작업이 있어 작은 시험을 해 볼 만했습니다. 관리자는 그날 메인라인을 선택했습니다.
Debian과 복구 절차는 다시 쓸 수 있었지만, 커널에 묶인 것은 모두 새로 증명해야 했습니다.

---

## 제13기 — 메인라인, 침묵에서 USB까지

**2026-10-28 ~ 11-26 · 커밋 342**

[ML001](../reports/S22PLUS_MAINLINE_ML001_RUN_2026-10-28.md)은 아무것도 보여 주지
않았습니다. 부팅 로고에서 멈췄고 USB는 조용했습니다.
[ML002](../reports/S22PLUS_MAINLINE_ML002_RUN_2026-10-29.md)는 재부팅을 되풀이하는 것처럼
보였습니다. 같은 종류의 로더로 삼성 커널을 띄운 [대조 실행](../reports/S22PLUS_LOADER_ANDROID_LA001_RUN_2026-10-29.md)은
Android까지 갔습니다. 로더는 동작한다는 뜻이었습니다.

다음 이미지들은 재시작해도 남는 메모리에 표식을 썼습니다.
[ML010](../reports/S22PLUS_MAINLINE_ML010_RUN_2026-10-30.md)의 기록은 1,794번째 시작 함수에서
끝났습니다. 그 뒤 이미지에서는 표식이 전혀 돌아오지 않기도 했습니다.
[ML020](../reports/S22PLUS_MAINLINE_ML020_RUN_2026-11-04.md)까지 USB에 나타난 이미지는
하나도 없었습니다.

11월 4일 [ML021](../reports/S22PLUS_MAINLINE_ML021_RUN_2026-11-04.md)은 물리적인 조건 하나만
바꿨습니다. 관리자가 폰 쪽 케이블을 뺐다가 다시 꽂았습니다. 기능 구성은 ML020과
같았는데 Linux와 PID 1, USB가 곧바로 답했습니다. 실마리는 S22 이식 작업의 기록에서
얻었습니다. 하루 사이에 [Debian](../reports/S22PLUS_MAINLINE_ML022_RUN_2026-11-04.md),
[SSH](../reports/S22PLUS_MAINLINE_ML026_RUN_2026-11-05.md),
[명령으로 Download에 돌아가기](../reports/S22PLUS_MAINLINE_ML027_RUN_2026-11-05.md)가
이어졌습니다. 모두 RAM에서 돌았습니다.

저장소는 더뎠습니다. ML036부터 [ML047](../reports/S22PLUS_MAINLINE_ML047_RUN_2026-11-11.md)까지
실행마다 우리가 만든 검사에 걸려 끝났습니다. [11월 19일 감사](../reports/S22PLUS_MAINLINE_UFS_UPSTREAM_TOLERANCE_AUDIT_H0_2026-11-19.md)가
이를 한 줄로 세워 보니 하드웨어 고장을 찾은 검사는 없었습니다. 모두 일반 Linux
드라이버보다 엄격했을 뿐입니다.

케이블 문제도 전체 구성을 다시 보고서야 풀렸습니다. 삼성 드라이버는 USB 스위치
칩을 설정하는데 메인라인에는 그 드라이버가 없었습니다. 11월 26일 그 칩에
[한 번 쓰자](../reports/S22PLUS_MAINLINE_MAX77705_ROUTE_RUN_2026-11-26.md) 케이블을 그대로 둔 채
USB가 나타났습니다.

S20+도 11월 22일 메인라인으로 돌아왔습니다. [첫 커널 실험](../reports/S20PLUS_G986N_MAINLINE_HANDOFF_RESEARCH_2026-11-23.md)은
ML001만큼 조용했습니다.

**방향이 바뀐 이유:** USB가 스스로 동작하면서 실행마다 무슨 일이 있었는지 알 수 있게
됐습니다. 이제 저장소와 Wi-Fi, 진짜 시스템을 다룰 차례였습니다.

---

## 제14기 — 저장소, Wi-Fi, 첫 장시간 실행

**2026-11-27 ~ 12-22 · 커밋 841**

S22+는 일주일 만에 빠진 부분을 채웠습니다.

| 날짜 | 결과 |
| --- | --- |
| 11월 27일 | [저장소 연결을 처음 완료](../reports/S22PLUS_MAINLINE_ML054_UFS_ROUTE_RUN_2026-11-27.md) |
| 11월 28일 | [첫 쓰기. Android와 두 번째 메인라인 부팅이 다시 읽음](../reports/S22PLUS_MAINLINE_ML060_ML061_UFS_PERSISTENCE_PASS_2026-11-28.md) |
| 11월 29일 | [Linux 파티션에 첫 파일](../reports/S22PLUS_MAINLINE_ML069_UFS_NATIVE_WRITE_PASS_2026-11-29.md) |
| 12월 1일 | [Wi-Fi로 집 네트워크를 거쳐 인터넷까지](../reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#did-reserving-control-buffers-bring-up-wi-fi-on-the-handset) |
| 12월 2일 | [설치된 Debian이 읽기 전용으로 PID 1, LAN으로 SSH](../reports/S22PLUS_INSTALLED_NETWORK_2026-12-02.md) |
| 12월 3일 | [CPU 여덟 개 모두 사용](../reports/S22PLUS_MAINLINE_SMP_RUN_2026-12-03.md) |

그다음 과제는 오래 버티고 스스로 돌아오는 것이었습니다. 12월 13일에는
[일부러 멈춘 폰](../reports/S22PLUS_W3_USB_2026-12-13.md)이 손대지 않고 돌아왔습니다. 덕분에
다음 날 [사람 없는 첫 실행](../reports/S22PLUS_SESSION_FIRST_PREFLIGHT_2026-12-14.md)을 할 수
있었습니다. 첫 12시간 시도는 [45분 만에 끝났습니다](../reports/S22PLUS_V2_SOAK12H_RUN1_2026-12-17.md).
응답 하나를 놓치면 포기하도록 규칙을 정해 둔 탓이었습니다.
[다음 시도](../reports/S22PLUS_V2_SOAK12H_RUN2_2026-12-18.md)는 모든 점검에 답하며 12시간을
채웠고, 두 번 더 성공했습니다.

S20+는 11월 29일 [USB로 PID 1](../reports/S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md)을
확인했지만 케이블을 다시 꽂아야 했습니다. [그대로 둔 시험](../reports/S20PLUS_G986N_USB_DOWNLOAD_2026-12-03.md)은
12월 3일과 4일 여러 번 조용히 끝났습니다. 이 폰은 12월 23일까지 다시 쉬었습니다.

**방향이 바뀐 이유:** 절차가 가장 느린 부분이 됐습니다. 12월 17일부터 23일까지 공통
계약은 159판에서 171판까지 갔고, 이미지 하나를 허용하려고 고친 적이 많았습니다.
12월 21일에는 [새 이미지](../reports/S22PLUS_BV2_30M_EARLY_ACM_FAILURE_H0_2026-12-21.md)가 전송 후 약
30초 만에 끝났습니다. 가장 유력한 설명은 해롭지 않은 센서 오류를 우리 검사가 거부했다는
것이었습니다. [다음 실행](../reports/S22PLUS_BV2_30M_FSA_RUN_2026-12-23.md)에서 그 검사라면
실제로 그 부팅을 막았을 것임이 드러났습니다.

---

## 제15기 — 짧은 계약과 서버 두 대

**2026-12-23 ~ 12-25 · 커밋 416**

12월 23일 메인라인 폰 두 대에 한 쪽 남짓한 계약이 생겼습니다.
[S22+ 계약](../operations/S22PLUS_LEAN_CONTRACT.md)은 2,700줄이 넘는 기기 계약을,
[S20+ 계약](../operations/S20PLUS_LEAN_CONTRACT.md)은 6,100줄이 넘는 계약을 대신했습니다.
이제 관리자가 한 번 허락하면 실행을 되풀이하고 이미지를 바꿀 수 있습니다. 영구 손상과
복구 수단 상실은 여전히 넘을 수 없는 선입니다. 사흘이 안 되는 동안 S22+는 38건, S20+는
57건이 기록에 올랐습니다. 두 폰 모두 한 건씩은 전송 전에 멈췄습니다.

**S20+가 하루 만에 따라잡았습니다.** 12월 23일에
[케이블을 건드리지 않는 USB, SSH, Wi-Fi, Debian, 화면 끄기](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md)를
모두 이뤘습니다. 저장소 읽기는 다음 날이었습니다.

**느리거나 멈추던 문제 세 가지의 원인을 찾았습니다.**

- S22+ Wi-Fi는 패킷 970개쯤에서 멈췄습니다. 패킷 ID 0을 쓰지 않게 하자 나았고, 다시
  허용하자 재발했습니다. [실행 19](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-19-packet-id-0-reserved-plus-a-dma-barrier-no-stall-in-30-minutes), [실행 20](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-20-id-0-allowed-again-stall-at-976-packets-cause-proved)
- S22+ 메모리는 Android보다 열한 배쯤 느렸습니다. 하드웨어에 속도를 요청하는 코드가
  없었습니다. [실행 15](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-15-memory-is-slow-because-nobody-asks-for-speed)
- S20+ 메모리가 느린 이유는 달랐습니다. Linux가 디스플레이 클록 하나를 끈
  탓이었습니다. [실행 21](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-21-one-display-clock-keeps-memory-fast), [실행 22](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-22-gating-that-one-clock-alone-makes-memory-slow)

**S22+는 단계를 나눠 서버가 됐습니다.** RAM에서 여섯 시간([실행 28](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-28-server5-a-six-hour-debian-server-with-the-operator-logged-in)), 폰 저장소의
Debian([실행 35](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-35-server7-a-separate-debian-on-the-phones-own-disk)), 재시작 뒤에도 남은 파일([실행 38](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-38-server7-30b-the-same-debian-after-a-restart-of-the-phone))입니다.

**이 며칠의 실패는 대부분 우리 탓이었습니다.**

- 우리 코드의 잘못된 주소가 S20+를 굳게 했습니다. 키를 눌러야만 돌아왔습니다. [실행 30](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md#run-30-u4-froze-the-phone-right-after-the-trigger-nothing-learned-about-ufs)
- 새 S22+ 계약에서 처음 허락받은 디스크 쓰기는 스스로 거부하고 끝났습니다. 폰에는 읽기
  전용 표시가 두 곳에 있었는데 가상 머신에는 하나뿐이었습니다. [실행 24](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-24-diskroot-s2-refuses-itself-before-the-write)
- 우리가 정한 65 °C 한도가 디스크에서 띄운 첫 Debian을 끝냈습니다. [실행 31](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md#run-31-server6-short-first-debian-from-the-phones-own-disk-ended-by-our-heat-limit)
- 사람 없이 돌린 실행 네 번이 예약 메모리에 관한 계약 규칙을 어겼습니다. 네 번 모두
  정상으로 끝났습니다. [검토](../reports/S22PLUS_RDX_AWAY_H0_2026-12-25.md)

**이 페이지를 쓰는 지금 남은 것:** PC 없이 쓰기 중단에서 복구하기, PC를 연결하지 않고
버티기, S20+가 쉴 때 쓰는 전력입니다. A90은 중단 상태입니다.
[호스트 조사](../reports/A90_MAINLINE_ROUTE_H0_2026-12-23.md)는 당분간 삼성 커널을 유지하라고
권했습니다.

---

## 기기 합류 지점

| 기기 | 합류 | 합류 시점의 저장소 상태 |
| --- | --- | --- |
| Galaxy A90 5G (`SM-A908N`) | 2025-11-13 | 저장소 자체가 이 기기로 시작 |
| Galaxy S22+ (`SM-S906N`) | 2026-07-06 | 계약 체계 도입 후, 위험등급 정식화 직전 |
| Galaxy S20+ 5G (`SM-G986N`) | 2026-08-12 | 계약·위험등급·Process v2가 모두 갖춰진 뒤 |

세 기기는 서로에게 authority를 넘기지 않습니다. 한 기기의 결과가 다른 기기의
device 작업을 승인하는 일은 없습니다 (`AGENTS.md`).

기기별 현재 상태와 프론티어는 [`../devices/README.ko.md`](../devices/README.ko.md)를
보십시오.

---

## 이 문서가 하지 않는 것

- **현재 상태를 말하지 않습니다.** 현재 프론티어와 다음 bounded unit은
  [`CURRENT.md`](../operations/CURRENT.md), `GOAL.md`(S22+), `GOAL_A90.md`,
  `GOAL_S20PLUS.md`가 기준입니다.
- **device authority를 부여하지 않습니다.** 어떤 기기 작업도 이 문서를 근거로
  열리지 않습니다. `AGENTS.md`와 선택된 binding target contract만이 권한을
  만듭니다.
- **run 결과를 합치지 않습니다.** 위의 PROVED 표기는 각각 해당 run의 범위
  안에서만 유효합니다.
- **일 단위 이력을 담지 않습니다.** `git log`가 정본입니다.

## 관련 문서

- [`../devices/README.ko.md`](../devices/README.ko.md) — 기기별 진행 상황과 증거 taxonomy
- [`../../CHANGELOG.md`](../../CHANGELOG.md) — native init / boot image 버전 이력
- [`../operations/CAMPAIGN_LEDGER_A90.md`](../operations/CAMPAIGN_LEDGER_A90.md) ·
  [`../operations/CAMPAIGN_LEDGER_S22PLUS.md`](../operations/CAMPAIGN_LEDGER_S22PLUS.md) — run 결과 원장
- [`VERSIONING.md`](VERSIONING.md) — 버전 축 분리 규칙
- 종료된 선행 문서: [`../archive/overview/PROGRESS_LOG_2026-04-23_2026-05-02.md`](../archive/overview/PROGRESS_LOG_2026-04-23_2026-05-02.md) ·
  [`../archive/overview/PROJECT_STATUS_A90_THROUGH_2026-06-19.md`](../archive/overview/PROJECT_STATUS_A90_THROUGH_2026-06-19.md)
