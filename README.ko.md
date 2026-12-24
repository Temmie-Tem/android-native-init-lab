# Android Native Init Lab

[![repository boundary](https://github.com/Temmie-Tem/android-native-init-lab/actions/workflows/boundary.yml/badge.svg)](../../actions/workflows/boundary.yml)
[![lean host tests](https://github.com/Temmie-Tem/android-native-init-lab/actions/workflows/lean-host.yml/badge.svg)](../../actions/workflows/lean-host.yml)
[![license](https://img.shields.io/github/license/Temmie-Tem/android-native-init-lab)](LICENSE)
[![last commit](https://img.shields.io/github/last-commit/Temmie-Tem/android-native-init-lab)](../../commits)

[English](README.md) · **한국어**

**오래된 삼성 폰을 작은 리눅스 서버로 바꾸는 연구입니다. 한 단계씩 실제로 재보며 진행합니다.**

갤럭시 S22+에서 메인라인 리눅스로 데비안을 돌립니다. RAM에서도, 폰의 저장장치에서도
돌며 Wi-Fi와 SSH가 됩니다. 실험하는 동안 안드로이드는 돌지 않고, 실험이 끝날 때마다
다시 되돌립니다. 결과마다 그것을 보여준 실행 기록을 연결했고, 실패한 기록도 남겨 둡니다.

<p align="center">
  <img src="docs/images/s22plus-native-runtime/05-boot-to-native-hud.gif" width="25%" alt="S22+가 PID 1이 직접 그린 상태 화면으로 부팅하는 모습">
  <img src="docs/images/a90/boot-sequence.gif" width="28%" alt="A90이 순정 벤더 커널에서 자체 init으로 부팅하는 모습">
  <img src="docs/images/a90/01-debian-pid1-appliance.jpg" width="24%" alt="A90에서 PID 1로 도는 데비안 12.14">
</p>

<p align="center"><sub>
실제 폰에서 찍었습니다. 삼성 벤더 커널에서 진행한 서로 다른 세 번의 실행입니다.
왼쪽은 S22+ 상태 화면, 가운데는 A90 콜드 부팅, 오른쪽은 A90에서 PID 1로 도는 데비안입니다.<br>
아래의 메인라인 서버는 화면을 끄고 돕니다.
사진 더 보기: <a href="docs/devices/A90_VISUAL_EVIDENCE.ko.md">A90</a> ·
<a href="docs/devices/S22PLUS_BOOT_HUD_VISUAL_EVIDENCE.ko.md">S22+ 부팅</a> ·
<a href="docs/devices/S22PLUS_DISPLAY_VISUAL_EVIDENCE.ko.md">S22+ 화면</a>
</sub></p>

## 지금 어디까지 왔나

2026년 12월 25일 기준입니다. 최신 상태는 [현재 실험](docs/operations/CURRENT.md)에 있습니다.

| | 갤럭시 S22+ (`SM-S906N`) | 갤럭시 S20+ 5G (`SM-G986N`) | 갤럭시 A90 5G (`SM-A908N`) |
| --- | --- | --- | --- |
| **역할** | 홈서버 후보 | 빠른 시험용 | 프로젝트의 출발점, 지금은 보류 |
| **칩** | 스냅드래곤 8 Gen 1 | 스냅드래곤 865 | 스냅드래곤 855 |
| **커널** | 메인라인 7.3.11 (디스크 서버는 아직 7.2.11) | 메인라인 7.3.11 | 삼성 벤더 4.14 |
| **데비안** | RAM과 폰 저장장치에서 실행 | RAM에서 실행 | 제한된 시간 동안 PID 1로 실행 |
| **Wi-Fi와 SSH** | 됨 | 됨 | 제한된 실행에서 됨 |
| **리눅스의 저장장치 접근** | 읽기와 쓰기 | 읽기만 | 제한된 실행에서 읽기와 쓰기 |
| **자세히** | [목표](GOAL.md) · [기기 페이지](docs/devices/S22PLUS.ko.md) | [목표](GOAL_S20PLUS.md) · [기기 페이지](docs/devices/S20PLUS.ko.md) | [목표](GOAL_A90.md) · [기기 페이지](docs/devices/A90.ko.md) |

### S22+에서 확인한 것

| 결과 | 근거 |
| --- | --- |
| RAM 서버로 6시간 동안 Wi-Fi 끊김 없음, 커널 두 버전에서 한 번씩 | [실행 28, 32](docs/reports/S22PLUS_LEAN_RUNS_2026-12-23.md) |
| 폰 저장장치의 데비안이 30분 동안 돌고 `apt`도 됨. 쓰기 허가는 PC가 45초마다 갱신 | [실행 35](docs/reports/S22PLUS_LEAN_RUNS_2026-12-23.md) |
| 폰을 재시작한 뒤에도 파일과 설치한 프로그램이 남아 있음 | [실행 38](docs/reports/S22PLUS_LEAN_RUNS_2026-12-23.md) |
| 워치독에 신호를 끊으면 폰이 재시작함. 로그에 재시작 원인은 남지 않음 | [실행 34](docs/reports/S22PLUS_LEAN_RUNS_2026-12-23.md) |
| 스스로 재시작한 뒤 PC 도움 없이 61초 만에 Wi-Fi와 로그인 복귀 | [실행 36](docs/reports/S22PLUS_LEAN_RUNS_2026-12-23.md) |

모두 별개의 실행입니다. 이 모든 것을 한 번에 보여준 실행은 아직 없습니다.

### 아직 안 되는 것

- 디스크에 쓰다가 끊겼을 때 PC 없이 복구하기
- 사람이 없을 때 디스크에 쓰기
- PC를 떼고 충전기만으로 며칠 버티기
- 유선랜
- 쉴 때 쓰는 전기 줄이기

## 폰에서 리눅스가 켜지는 순서

```mermaid
flowchart LR
    A["부트 ROM<br/>퀄컴"] --> B["XBL<br/>RAM 준비"]
    B --> C["ABL<br/>삼성 부트로더"]
    C --> D["우리 로더"]
    D --> E["메인라인 리눅스"]
    E --> F["우리 PID 1"]
    F --> G["데비안"]
    classDef ours fill:#1f6feb,color:#fff,stroke:#1f6feb
    class D,E,F,G ours
```

보통의 실행에서는 파란 부분만 바꾸고, 그 부분은 BOOT 파티션에 들어갑니다. 부트로더는 삼성이
넣은 그대로라서, 다운로드 모드로 들어가 원래 BOOT를 다시 넣을 수 있습니다. 커널이 죽어도
폰이 죽지 않는 가장 큰 이유입니다.

- **S22+**: [uniLoader](workspace/public/src/mainline/s22plus_canary_h0/README.md)에 이 기종용 수정을 더해 씁니다.
- **S20+**: [직접 만든 작은 로더](workspace/public/src/mainline/s20plus_y2q_h0/mainline-handoff/)를 씁니다.
  에뮬레이션에서, 이 폰의 부트로더가 고를 수 있는 주소 일부에서 uniLoader가 멈췄기 때문입니다.
- **A90**: 삼성 커널을 그대로 두고 `/init`만 바꿉니다.

## 읽어볼 만한 문제들

- **Wi-Fi가 패킷 약 970개 뒤에 멈췄습니다.** 드라이버가 패킷 번호 0을 쓰고 있었습니다.
  0번을 비워두니 멈추지 않았고, 다시 쓰게 하니 또 멈췄습니다.
  [실행 16~20](docs/reports/S22PLUS_LEAN_RUNS_2026-12-23.md)
- **메모리가 안드로이드보다 열한 배 느렸습니다.** 하드웨어에 더 빠른 속도를 요청하는
  드라이버가 없었습니다. [실행 14, 15](docs/reports/S22PLUS_LEAN_RUNS_2026-12-23.md)
- **메인라인 첫 부팅에서는 아무것도 보이지 않았습니다.** 로고에서 멈췄고 USB도 조용했습니다.
  [ML001](docs/reports/S22PLUS_MAINLINE_ML001_RUN_2026-10-28.md)
- **엉뚱한 커널을 분석하고 있었습니다.** 들여다보던 심볼이 폰에 넣은 이미지의 것이 아니었습니다.
  [프로젝트 연혁](docs/overview/PROJECT_HISTORY.ko.md)

## 작업 방식

1. 한 번의 실행으로 답할 수 있는 질문을 하나 정합니다.
2. PC와 가상머신에서 먼저 시험합니다.
3. 폰 한 대의 BOOT 파티션에 이미지 하나를 넣습니다.
4. 정해진 시간 동안 USB나 Wi-Fi로 지켜봅니다. 온도, 배터리, 워치독 제한은 폰이 직접 지킵니다.
5. 원래 BOOT를 되돌리고 안드로이드가 정상인지 확인합니다.
6. 실패했더라도 있었던 일을 기록합니다.

저장장치에 쓰는 일처럼 새로운 위험이 있는 작업은 소유자가 따로 허락해야 합니다.
코드, 검토, 보고서의 상당 부분은 Codex와 Claude 같은 AI 코딩 에이전트가 같은 규칙 안에서 작성합니다.

| 문서 | 내용 |
| --- | --- |
| [현재 실험](docs/operations/CURRENT.md) | 최신 결과와 다음 질문 |
| [실험 절차](docs/operations/EXPERIMENT_WORKFLOW.md) | 실행을 계획하고 마치는 방법 |
| [S22+ 계약](docs/operations/S22PLUS_LEAN_CONTRACT.md) · [S20+ 계약](docs/operations/S20PLUS_LEAN_CONTRACT.md) | 각 폰에 해도 되는 일 |
| [`AGENTS.md`](AGENTS.md) | 사람과 에이전트가 지키는 안전 규칙 |
| [기기 안내](docs/devices/README.ko.md) | 폰마다 확인한 것과 못 한 것 |
| [프로젝트 연혁](docs/overview/PROJECT_HISTORY.ko.md) | 여기까지 온 과정, 잘못 든 길 포함 |
| [문서 지도](docs/README.ko.md) | 그 밖의 문서와, 무엇이 정본인지 |

문서가 서로 다르면 각 폰의 계약과 실행 보고서가 맞습니다. 이 페이지는 요약입니다.

## 저장소 구조

| 경로 | 내용 |
| --- | --- |
| [`docs/`](docs/) | 보고서, 계약, 기기 페이지, 연혁 |
| [`workspace/public/src/mainline/`](workspace/public/src/mainline/) | 메인라인 커널 패치, 로더, 폰 이미지 |
| [`workspace/public/src/platform/`](workspace/public/src/platform/) | 서버 플랫폼: PID 1, 감시 코드, 디스크 관문, 접속 도구 |
| [`workspace/public/src/native-init/`](workspace/public/src/native-init/) | A90의 자체 `/init` |
| [`workspace/public/src/scripts/`](workspace/public/src/scripts/) | 실행기, 검증기, 빌드 도구 |
| [`tests/`](tests/) | 폰 없이 PC에서만 도는 테스트 |
| `workspace/private/` | 펌웨어, 이미지, 열쇠, 원본 로그. 공개하지 않습니다 |

위 배지는 [공개 트리 식별자 검사](docs/operations/PUBLIC_TREE_SANITIZATION_POLICY.md)와 간단한 PC 테스트의
결과입니다. 전체 테스트는 비공개 자료가 필요해서 CI에서 돌지 않습니다.

## 범위와 한계

- 관리자가 직접 가진 폰으로 하는 연구입니다. 설치 프로그램이나 커스텀 롬이 아니며, 이미지는
  정확히 같은 모델과 펌웨어에만 맞습니다.
- 카메라, 통신망, GPU, 소리는 서버의 목표가 아닙니다.
- 다른 사람의 기기, 계정, 네트워크에 들어가는 방법은 없습니다.
- 비슷한 일을 해보려면 먼저 정확한 순정 펌웨어와, 직접 확인한 복구 방법을 갖추세요.
- 기기 일련번호 같은 개인 식별 정보는 [공개 트리에 넣지 않습니다](docs/operations/PUBLIC_TREE_SANITIZATION_POLICY.md).

## 기여

쓸모 있는 작업의 대부분은 폰이 없어도 할 수 있습니다. 분석 도구, 테스트, 문서가 그렇습니다.
[`CONTRIBUTING.md`](CONTRIBUTING.md)를, 보안 제보는 [`SECURITY.md`](SECURITY.md)를 봐주세요.

## 라이선스

직접 쓴 코드와 문서는 [MIT 라이선스](LICENSE)를 따릅니다. 삼성 펌웨어, 커널 소스, 벤더 이미지는
여기에 해당하지 않고 이곳에서 배포하지도 않습니다. 외부 구성요소는 각자의 라이선스를 따르며
[`NOTICE`](NOTICE)에 정리했습니다.

이 저장소의 이름은 2026년 7월까지 `A90_5G_rooting`이었습니다. A90 밖으로 넓어지면서
바꿨고, 의미가 남은 곳에는 예전 `a90_*` 이름을 그대로 둡니다. A90 칩의 메모리 경계 연구는
[soc-memory-boundary-lab](https://github.com/Temmie-Tem/soc-memory-boundary-lab)에 있습니다.
