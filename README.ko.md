# Android Native Init Lab — 한국어 상세 문서

[English](README.md) · **한국어**

> [`README.md`](README.md)가 이 저장소 공개 진입점의 **구조 정본**이다. 이 문서는
> 그 절 구조를 따르되 문장 단위 번역본은 아니며, 한국어 운영·연구 설명을 더 자세히
> 유지한다. 사실과 현재 상태의 권위는 각 GOAL·campaign ledger·리포트·계약에 있다.

이 저장소는 단순 rooting, 보안 우회, 또는 exploit 실습 프로젝트가
아닙니다. 저장소 소유자가 소유·관리하는 Android 기기의 vendor
boot chain과 kernel 위에 custom static `/init`(PID 1)와 최소 Linux-style
runtime을 구성·검증하는 다기기 로컬 연구/문서화 작업 공간입니다.

[현재 실험 안내](docs/operations/CURRENT.md)에서 S22+와 S20+의 메인라인 Linux,
Debian, 저장장치 실험 결과와 다음 과제를 확인하세요. A90은 별도 계약을 따릅니다.

<p align="center">
  <img src="docs/images/a90/01-debian-pid1-appliance.jpg" width="36%" alt="A90에서 PID 1으로 동작하는 Debian 12.14">
  <img src="docs/images/a90/boot-sequence.gif" width="41%" alt="스톡 Linux 4.14 벤더 커널에서 부팅하는 A90 네이티브 init">
</p>

<p align="center"><sub>
서로 다른 빌드의 서로 다른 두 A90 실행을 실제 기기에서 기록한 것.<br>
<b>왼쪽</b> — ext4 루트 위에서 <code>/usr/sbin/init</code>이 PID 1으로 도는 Debian 12.14.
로컬 USB-NCM 링크의 Dropbear SSH와, 아웃바운드 Cloudflare Quick Tunnel로도
접근된 루프백 HTTP 서비스.<br>
<b>오른쪽</b> — 스톡 삼성 Linux 4.14 벤더 커널 위의 네이티브 init 콜드 부팅.
삼성 스플래시부터 USB 시리얼 가젯이 올라오고 HUD가 뜨기까지.<br>
<a href="docs/devices/A90_VISUAL_EVIDENCE.ko.md">A90 시각 증거와 실행 리포트 더 보기 →</a>
</sub></p>

## 왜 이 접근인가

벤더 지원이 끝난 Android 기기는 소프트웨어 스택만 낡았을 뿐 하드웨어는 그대로
동작합니다. 문제는 그 하드웨어의 드라이버가 **vendor kernel 안에만** 존재한다는
점입니다. 선택지는 보통 셋인데 각각 비용이 다릅니다.

| 경로 | 하드웨어 지원 | 비용 |
| --- | --- | --- |
| stock Android 유지 | 좋음 | Android 프레임워크 전체가 따라옴 |
| 커스텀 ROM | 좋음 | 여전히 Android이고, 여전히 프레임워크 |
| 메인라인 Linux 포팅 | 초기엔 나쁨 | 모델별 GPU/디스플레이/USB/전원 bring-up |

이 프로젝트는 그 사이의 빈칸을 탐색합니다 — **vendor kernel + native Linux-style
userspace**. 벤더 드라이버는 계속 동작하고, Android 프레임워크는 사라지며,
제어는 PID 1부터 시작합니다.

## 이 기기들을 넘어 왜 의미가 있는가

기기에 의존하지 않는 산출물은 개별 기기 포팅이 아니라 **방법**입니다.

잠긴 하드웨어의 bring-up 작업은 대개 즉흥적이고, 기록이 남지 않으며, 때로는
파괴적입니다. 이 저장소는 그 작업을 감사 가능하고 반복 가능하게 만들려는
시도입니다.

- 모든 동작을 위험 등급으로 분류하는 결속 안전 계약 [`AGENTS.md`](AGENTS.md) —
  host 전용, 연결된 읽기 전용, 일시적 제어, boot 전용 전송
- 사전 선언된 롤백, no-replay 규칙, 대상 격리. 실패한 실험이 조용히 기기를
  벽돌로 만들거나 다른 대상을 오염시킬 수 없습니다
- 재현 가능한 candidate identity, 증거 원장, 그리고 기기에 손대기 전에 반드시
  통과해야 하는 host 측 검증

## 현재 범위

[기기별 진행 상황](docs/devices/README.ko.md)에서 세 기기의 성과, 현재
프론티어, 미증명 경계를 같은 증거 taxonomy로 비교할 수 있습니다.

- **Galaxy A90 5G (`SM-A908N`)**: custom native PID 1, ACM/NCM, native Wi-Fi와
  audio, 그리고 bounded Debian PID 1/SSH/display 결과가 있습니다. [H41 복구](GOAL_A90.md#selected-bounded-unit-h41-rollback-recovery-dormant)와
  격리된 Debian 서버 작업은 보류 중입니다.
  이 기기 SM8150의 메모리 경계 연구는 별도 파생 프로젝트
  [soc-memory-boundary-lab](https://github.com/Temmie-Tem/soc-memory-boundary-lab)에서
  진행합니다.
- **Galaxy S22+ FYG8** · [목표](GOAL.md) · [현행 계약](docs/operations/S22PLUS_LEAN_CONTRACT.md).
  재부팅 뒤 작은 파일을 다시 읽었습니다. Debian 설치는 별도 승인이 필요합니다.
- **Galaxy S20+ IYC2** · [목표](GOAL_S20PLUS.md) · [현행 계약](docs/operations/S20PLUS_LEAN_CONTRACT.md).
  Linux가 UFS 링크를 직접 시작해 기어 3으로 읽었습니다. 지속 부하는 아직 확인하지 않았습니다.

공용 소스는 `workspace/public/src/` 아래에 둡니다. 대상 전용 소스, 헬퍼,
리포트, rollback identity, 안전 게이트는 명시적으로 분리합니다. 한 대상의
결과가 다른 대상의 기기 작업을 승인하는 일은 없습니다.

### 만들고 있는 것

A90의 목표는 `Android vendor kernel 위의 자체 native userspace`를
반복 가능한 방법으로 만드는 것입니다.

구조는 다음과 같습니다.

```text
vendor bootloader
  -> stock or source-matched rebuilt Android vendor kernel
    -> custom static /init (PID 1)
      -> serial shell
      -> display HUD
      -> input/button handling
      -> sensor/sysfs reader
      -> logging/runtime layer
      -> optional BusyBox/network/SSH layer
```

즉 이 프로젝트는 더 이상 단순히 “Linux 진입이 가능한가?”를 확인하는 단계가 아니라,
확보한 진입점을 기반으로 **반복 운용 가능한 최소 Linux 콘솔/서버 환경**을 만드는 단계입니다.

장기 모듈 경계는 아래처럼 잡습니다.

- `init_main`: PID 1 부팅 흐름만 담당
- `util/log/timeline/dev/storage`: boot/runtime 기반 계층
- `console/shell/cmdproto/run`: serial 제어와 명령 실행 계층
- `metrics/kms/draw/hud/input/menu`: 센서 snapshot, 화면, 버튼 입력, device UI 계층
- `usb_gadget/netservice`: USB ACM/NCM, TCP control, 서버형 접근 계층

- Android vendor kernel과 기기 전용 driver를 활용하는 native userspace 실험
- boot ramdisk의 `/init`를 교체해 PID 1부터 직접 구성하는 작업
- USB serial, KMS display, input, battery/thermal sysfs를 사용하는 임베디드 콘솔
- 필요한 관측 능력을 추가하는 source-matched vendor-kernel rebuild 및 검증
- 장기적으로 BusyBox, USB network, dropbear SSH 같은 서버형 구성으로 확장할 수 있는 기반

### 현재 frontier의 정본

현재 연구 상태와 다음 작업은 각 GOAL 문서에서 확인합니다. **GOAL 문서는
기기 실행 권한을 부여하지 않습니다.** 실제 실행 직전에는 대상별 계약, 현재
승인과 점유 상태, 실행기의 최신 판정을 함께 확인합니다.

- [`GOAL.md`](GOAL.md) — S22+ 현재 상태와 다음 bounded unit
- [`GOAL_A90.md`](GOAL_A90.md) — A90 현재 상태와 다음 bounded unit
- [`GOAL_S20PLUS.md`](GOAL_S20PLUS.md) — S20+ 현재 상태와 다음 bounded unit

기기별 진행 상황의 읽기 쉬운 요약은
[`docs/devices/README.ko.md`](docs/devices/README.ko.md)에 있습니다. 기기별 다음
작업은 각각의 rollback identity와 [`AGENTS.md`](AGENTS.md)의 승인 경계를
독립적으로 만족해야 합니다.

## 이 프로젝트가 아닌 것

- 일반 Debian/Ubuntu/Red Hat 배포판 포팅 완료 상태가 아님
- Android framework, 앱, SurfaceFlinger, Zygote를 복구하는 프로젝트가 아님
- 범용 Android 커스텀 ROM 프로젝트가 아님
- 카메라, 모뎀, GPU 가속 등 vendor userspace 의존 기능을 즉시 지원하는 환경이 아님
- rooting, 우회, exploit 실습 프로젝트가 아님. 여기 있는 어떤 것도 타인의 기기,
  서비스, 계정, 네트워크에 접근하는 방법이 아님

## 작업 검증 방식

[실험 절차](docs/operations/EXPERIMENT_WORKFLOW.md)와 대상별 현행 계약을 따릅니다.
[V1 기준본](workspace/public/src/legacy/s22plus_v1/README.md)과
[V2 플랫폼](docs/operations/S22PLUS_PLATFORM_V2.md)은 이전 절차를 확인하는 기록입니다.
진행 중인 복구는 원래 실행기가 맡습니다.

작업은 완료 기준이 명시된 bounded unit 단위로 진행합니다. 확보한 증거와 집중된
host 검사에서 시작하고, 변경되지 않은 빌드·검증 결과는 재사용합니다. 독립 검토는
[`AGENTS.md`](AGENTS.md#review-rules)가 지정한 계약·실행·안전
변경에 적용합니다. 기기 검증은 질문이 그것을 요구할 때, 선택된 대상의 복구·승인
규칙 아래에서만 사용합니다. 실험 결과는 [현재 실험 안내](docs/operations/CURRENT.md)의 기기별 보고서에
기록합니다.

Codex를 포함한 AI 코딩 에이전트는 같은 경계 안에서 구현과 분석에 사용합니다.
권위는 에이전트가 아니라 계약에 있습니다.

테스트 스위트는 host 전용이며 기기에 접촉하지 않습니다. 변경된 영역부터 실행하고
변경이나 실패가 요구하면 범위를 넓힙니다. 문서만 수정한 경우에는 보통 내용·링크·diff
검사로 충분합니다.

CI는 V1 기준본과 격리된 V2 코드도 검사합니다. **Repository boundary** 배지는 공개 트리가
[`docs/operations/PUBLIC_TREE_SANITIZATION_POLICY.md`](docs/operations/PUBLIC_TREE_SANITIZATION_POLICY.md)의
식별자 경계를 만족한다는 것만 주장합니다. 테스트 스위트 상태가 아닙니다 — 전체
스위트는 소유자 비공개 픽스처에 의존하며 CI에서 실행되지 않습니다.

기기 안전 경계(`/efs`·modem·RPMB·keymaster·keystore·bootloader 계열 쓰기 금지 등)는
[`AGENTS.md`](AGENTS.md)와
[기기 작업 계약 details](docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md)가 정본입니다.

그 계약에 더해, 대상을 가리지 않고 지키는 빌드·주소지정·기록 관행 다섯 가지는
[대상 공통 엔지니어링 불변식](docs/operations/ENGINEERING_INVARIANTS.md)이 정본입니다.
known-good 이미지와 검증된 복구 경로 유지, 인과를 규명해야 하는 런에서의 변수 격리,
새 boot image의 provenance 기록, 파티션 by-name 주소지정, 그리고 원본 증거는 private
공개 요약만 public이라는 원칙입니다.

## 저장소 구조

- `docs/`
  현재 문서 인덱스, 프로젝트 상태, 사이클별 리포트(`docs/reports/`), 다음 작업 목록
- `workspace/public/src/native-init/`
  현재 native init 소스 클로저
- `workspace/public/src/scripts/revalidation/`
  현재 serial bridge, 콘솔, 재검증, 빌드 헬퍼 엔트리포인트
- `workspace/public/archive/`
  루트 경로에서 옮겨온 과거 스크립트와 native-init provenance
- `workspace/private/`
  git에서 제외되는 private 입력, boot image, 빌드 산출물, raw 로그, 시크릿
- `workspace/public/src/third_party/mkbootimg/`
  boot/recovery/vendor_boot 분석과 repack에 쓰는 도구 (AOSP, Apache-2.0)

## 주요 문서

문서 지도와 읽는 순서, 그리고 어떤 문서가 무엇의 정본인지는
[`docs/README.ko.md`](docs/README.ko.md)를 정식 인덱스로 한다. 여기서는 자주 여는
진입점만 추린다.

현재 상태 / 연구:

- `GOAL.md` — S22+ frontier와 다음 bounded unit
- `GOAL_A90.md` — A90 frontier와 다음 bounded unit
- `GOAL_S20PLUS.md` — S20+ frontier와 다음 bounded unit
- `AGENTS.md` / `CLAUDE.md` — 기기 작업 절대 안전 경계와 운영 계약
- `docs/module-map/s22plus-fyg8/subsystem-usb.md` — S22+ USB 서브시스템 연구 맵과
  단계별 근거 (현재 frontier·다음 unit 자체는 `GOAL.md` 기준)
- `docs/devices/README.ko.md` — 기기별 진행 상황, 확립된 결과, 미증명 경계
- `docs/overview/PROJECT_HISTORY.ko.md` — 첫 커밋부터 현재까지의 연혁 (서술이며 증거 아님)

운영 / 빌드:

- `docs/operations/NATIVE_INIT_FLASH_AND_BRIDGE_GUIDE.md` — flash/bridge 절차
- `docs/operations/CLAUDE_NATIVE_INIT_RUNBOOK.md` — 운영 런북
- `docs/operations/VERSIONING_POLICY.md` / `docs/overview/VERSIONING.md` — Run ID, native init version, build tag, helper version, SHA 축 분리 규칙
- `docs/operations/ENGINEERING_INVARIANTS.md` — 대상 공통 빌드·주소지정·기록 불변식
- `docs/operations/PUBLIC_TREE_SANITIZATION_POLICY.md` — 공개 트리 식별자 정리 규칙과 boundary check

이력 / 인덱스:

- `CHANGELOG.md` — A90 native-init / boot image의 역사적 이력. 현재 다기기 상태 기록이 아님
- `docs/README.ko.md` — 문서 지도와 정본 지도

`docs/plans/NATIVE_LINUX_RECHALLENGE_PLAN.md`와 `docs/plans/REVALIDATION_PLAN.md`는
진입점 확보 이전의 부트체인 재검증 기록으로 보존한다.

## 안전, 범위, 윤리

이 작업은 저장소 소유자가 직접 소유하고 복구 경로를 관리하는 로컬 기기에서만
진행합니다. README와 관련 문서는 제3자 기기, 서비스, 계정, 네트워크를 대상으로 한
접근 방법이나 우회 절차로 해석하지 않습니다.

허용 범위는 다음으로 제한합니다.

- 로컬 기기 연구
- 문서화
- 빌드 문제 해결
- native init/runtime 개발
- 읽기 전용 진단
- 복구 안전성 검증

금지/비목표 범위는 다음을 명확히 포함합니다.

- 무단 접근
- 제3자 대상 공격
- exploit 배포
- 지속성 확보(persistence)
- 악성코드
- 자격 증명 탈취
- 은닉 및 탐지 회피
- 타인 소유 기기 조작

실험 전에는 항상 해당 타깃의 검증된 recovery/Download 경로,
known-good boot/recovery/vbmeta, 로그 보존 경로를 확인하고, 복구 가능성을
해치거나 소유권이 불명확한 대상에는 적용하지 않습니다.

이 저장소에는 실제 플래시 대상 바이너리와 Samsung 전용 이미지가 포함될 수 있습니다.
실험 전에는 항상 현재 boot/recovery/vbmeta 상태와 복구 가능한 known-good 이미지를
확인한 뒤 진행합니다.

## 기여

이 프로젝트에서 쓸모 있는 작업의 대부분은 **기기 없이** 할 수 있습니다 —
분석기, 검증기, 테스트, 문서는 전부 host-only(H0)입니다. 기여 방법과
기기가 필요한 작업의 경계는 [`CONTRIBUTING.md`](CONTRIBUTING.md)를,
보안 관련 제보는 [`SECURITY.md`](SECURITY.md)를 참고하세요.

## 라이선스

이 저장소의 **문서와 스크립트**는 MIT License를 따른다 (루트 `LICENSE` 참고).

단, **Samsung 전용 펌웨어·커널 소스·patched AP/TWRP 이미지 등 proprietary 구성요소는
MIT 적용 대상이 아니며**, 각자의 라이선스를 따르고 정당한 권한 없이 재배포하지 않는다
(루트 `NOTICE` 참고). `workspace/private/inputs/firmware/`,
`workspace/private/backups/`, `workspace/private/inputs/boot_images/*.img` 등에 포함된
벤더 바이너리는 저장소 소유자가 소유·관리하는 로컬 기기 복구/연구 용도로만 보관한다.

공개 트리에 포함된 서드파티 구성요소(AOSP `mkbootimg` 등)는 각자의 라이선스를
따릅니다. 전체 목록은 루트 `NOTICE`에 있습니다.

## 저장소 이름에 관하여

이 저장소는 Galaxy A90 5G가 유일한 대상이던 시절 `A90_5G_rooting`이라는
이름이었다. 연구 범위가 Galaxy S22+와, 기기에 의존하지 않는 재사용 가능한
native PID 1 방법론으로 확장되면서 `android-native-init-lab`으로 이름을 바꿨다.
과거 경로와 대상 전용 `a90_*` 식별자는 기술적·역사적으로 의미가 남아 있는
곳에 한해 그대로 둔다.
