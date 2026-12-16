# S22+ 연구 플랫폼 V2

2026-12-16 · 독립 실행 가능한 호스트용 ARM64 가상 실험판

**새 실험은 [V2](../../workspace/public/src/platform/v2/)에서 개발한다.** [V1 기준본](../../workspace/public/src/legacy/s22plus_v1/README.md)의 원본 105개와 기존 작업의 복귀 책임은 그대로 유지한다. 독립 VM 실행기는 기기를 제어하지 않는다. FYG8의 첫 실기는 [입회 전용 등록](../reports/S22PLUS_V2_ATTENDED_READY_2026-12-16.md)을 통해 별도 실행기가 담당한다.

## 빠른 시작

원본 연구 호스트에는 V2 전용 입력이 준비돼 있다. 저장소 루트에서 아래 명령으로 기존 결과를 읽을 수 있다. 별도 Python 패키지나 V1의 환경 변수는 필요하지 않다.

```bash
v2=workspace/public/src/platform/v2
python3 -I -B "$v2" plan "$v2/recipes/survey.json"
python3 -I -B "$v2" verify isolated-survey-02
python3 -I -B "$v2" verify isolated-heartbeat-02
```

새 실험을 시작할 때는 새 이름을 사용한다. 아래 예시의 첫 명령은 VM을 한 번 부팅한다. 다음 명령들은 저장된 상태를 확인하고 남은 분기를 실행한 뒤 처음부터 증거를 검증한다.

```bash
python3 -I -B "$v2" start trial-01 "$v2/recipes/survey.json" --units 1
python3 -I -B "$v2" status trial-01
python3 -I -B "$v2" resume trial-01
python3 -I -B "$v2" verify trial-01
```

- `start NAME RECIPE`는 새 연구를 전용 디렉터리에 한 번 생성한다. `--units`를 생략하면 선택한 단계들을 끝까지 처리한다. 건너뛴 분기도 한 단계다.
- `pause NAME`은 현재 단위가 끝난 뒤 멈춘다. `resume NAME`은 완료 단위의 원자료와 분기 결정을 다시 확인하고 다음 단위부터 계속한다.
- `cancel NAME`은 현재 VM의 종료를 요청하며 연구 종료 후 다시 시작하지 않는다. 이미 종료한 결과는 덮어쓰지 않는다.
- `status NAME`은 저장된 결과를 읽는다. `boots`는 완료 기록을 가진 부팅 횟수다. 실행기 강제 종료로 마지막 단계가 미확정이면 이 수치가 0이어도 시작하지 않았다는 뜻이 아니다.
- `verify NAME`은 끝난 연구에 한해 원자료를 재판독한다. `verified`는 증거와 판정의 일치 여부다. `STOPPED`나 `loss`가 검증돼도 실험 성공으로 바뀌지 않는다.

### 별도 설치

V2 폴더만 복사하고 `--home`으로 전용 작업 공간을 지정해도 된다. Linux, Python 3.10 이상, ARM64 정적 교차 컴파일러와 `file`이 필요하다. 운영 호스트의 기본 공간은 `workspace/private/outputs/s22plus-platform-v2`다. 비공개 입력과 원자료를 Git에 추가하지 않는다.

```bash
python3 -I -B "$v2" --home "$V2_HOME" setup --kernel "$KERNEL_IMAGE" --qemu-root "$QEMU_ROOT"
python3 -I -B "$v2" --home "$V2_HOME" start trial-02 "$v2/recipes/survey.json"
```

설치할 때 지정한 경로에서 [해시가 등록된 자료](../../workspace/public/src/platform/v2/targets/arm64-virt.json)만 복사한다. 실제 연구에서는 사본만 사용한다. 이미 설치한 자료를 자동 교체하지 않는다. 재배포할 때는 사용한 V2 버전까지 보존한다. 판독기나 소스가 달라진 상태로 기존 연구를 재개할 수 없다.

## 새 명세 작성

[예시 명세](../../workspace/public/src/platform/v2/recipes/survey.json)의 질문과 비교군 순서를 복사해 바꾼다. 지표와 조건은 명세에서 선택하며 실행 파일과 셸 명령을 받지 않는다.

| 항목 | 동작 |
|---|---|
| `target` | `s22plus-fyg8-virt` 가상 실험만 지원한다. 실제 기기 식별자로 사용하지 않는다. |
| `workload` | `integer-mix`는 정수 연산 16,384회, `ram-copy`는 65,536바이트 복사를 한 블록으로 센다. 서로 다른 단위끼리 비교하지 않는다. |
| `duty` | 각 100 ms 창에서 작업을 제출하는 시간은 25 또는 75 ms다. 측정된 실물 CPU 이용률과 구분한다. |
| `seconds` | 가상 게스트 안의 작업 시간. 기본 5~180초이며 준비·종료 예비 시간을 부팅당 30초 더한다. |
| `when` | 앞선 단계의 관측 결과 또는 같은 부하·같은 시간의 블록 처리율 비교로 후속 작업을 선택한다. 차이가 작아도 정해진 규칙으로 분기를 선택하며 통계적 유의성을 주장하지 않는다. |
| `fixture` | 기본 정상 상태. `meter-silence`는 5초짜리 별도 가상 시험에서 약 2초 이후 모의 계측기의 정기 신호를 중단한다. |

기본 시간 등급은 한 연구에 최대 8개 부팅, 예비 시간 포함 총 600초다. 모든 분기를 합해 상한을 검사한다. [장시간 예시](../../workspace/public/src/platform/v2/recipes/endurance.json)는 단일 VM에서 43,210초 작업과 30초 예비 시간을 허용하는 별도 등급이다. 한도는 VM 자원 계산용이다. 12시간 실기 권한 또는 전체 실기 복귀 예산과는 무관하다. 43,210초 실제 운전 검증은 남아 있다.

## 구성과 신뢰 범위

| 구현 | 책임 |
|---|---|
| [기능 등록부](../../workspace/public/src/platform/v2/targets/registry.json)와 [계획기](../../workspace/public/src/platform/v2/lab/plan.py) | 입력 형식과 유한 반복, 선택한 계측기·감시자·작업 코드 버전, 시간 등급, 부팅별 로그 예산을 확정 |
| [빌드 및 가상 전송](../../workspace/public/src/platform/v2/lab/machine.py) | 입력 해시와 ARM64 ABI 확인, 작은 initramfs 생성, 고정된 QEMU virt에서만 실행. 가상 디스크와 네트워크 장치 없음 |
| [가상 게스트](../../workspace/public/src/platform/v2/guest/init.c)와 [작업](../../workspace/public/src/platform/v2/guest/work.c) | PID 1이 작업자와 모의 계측기를 분리. 매 계측 신호의 간격과 최신성을 검사하고 두 프로세스의 종료를 확인 |
| [실행 책임자](../../workspace/public/src/platform/v2/lab/core.py) | 실행 전 기록, 배타 잠금, 호스트 기한, 중단·재개, 체크포인트 연결. 다른 연구의 상태를 변경하지 않음 |
| [증거 판독기](../../workspace/public/src/platform/v2/lab/evidence.py) | 부팅 토큰, 시간과 표본 수, 계측 공백, 고장 주입 시각과 정지 결과를 독립적으로 확인 |

매 부팅에서 100 ms마다 보내는 모의 계측 신호를 세고, 1초마다 진행 횟수와 최신 신호의 나이를 기록한다. 호스트는 별도의 부팅 시계를 사용해 VM 실행을 제한한다. 관측 결과는 `observed`, 의도한 정지는 `meter_stop`, 조건 미충족은 `skipped`로 남는다. 실행 실패는 `loss`, 종료했지만 근거가 부족한 경우는 `no_proof`로 남고 다음 단위가 차단된다. `COMPLETE`는 명세를 끝까지 처리했다는 뜻이다.

호스트 실행기가 사라지면 부모 사망 신호로 해당 VM을 종료한다. 이미 시작 기록을 남긴 경우 단위가 완전히 기록되지 않았다면 `INTERRUPTED`로 보존하며 같은 실행의 재전송은 없다. 기록 무결성은 신뢰된 로컬 파일시스템과 보존된 소스에 의존한다. 해시는 악의적인 호스트 관리자에 대한 외부 서명이나 물리 장치의 인증을 제공하지 않는다.

[검증 보고서](../reports/S22PLUS_PLATFORM_V2_2026-12-16.md)에서 실제 격리 부팅과 합성 자료 시험을 구분한다.

## FYG8 실기 준비와 센서 검증

[기기별 확장](../../workspace/public/src/platform/targets/s22plus_fyg8/)은 기존 V2의 파일 처리와 ARM64 VM 전송 코드를 사용한다. 이전 V2 실험의 소스 해시는 유지된다. 이 확장은 FYG8 전용이며 기기 전송 명령은 제공하지 않는다. [첫 180초 후보 보고서](../reports/S22PLUS_V2_FYG8_PREPARATION_2026-12-16.md)에 검증 범위와 실기 전 조건을 기록했다.

원본 연구 호스트에서 다음 명령으로 첫 패킷을 다시 검증한다. 검증에는 기존 비공개 자료, 호스트의 ARM64 교차 컴파일러, lz4가 필요하다. 임시 폴더에서 리더를 재빌드하고 원자료를 재판독한다. 기존 패킷이나 기기는 변경하지 않는다.

```bash
target=workspace/public/src/platform/targets/s22plus_fyg8
python3 -I -B "$target" verify pilot-01
python3 -I -B "$target" report pilot-01
```

- `vm NAME`은 디스크와 NIC가 없는 QEMU에서 새 8회 시험을 수행한다. 이름은 새로 정한다. 모의 sysfs를 읽는 정적 ARM64 게스트를 사용한다.
- `stage NAME --vm VM_NAME`은 확인한 VM과 보관 자료를 대조하고 전용 비공개 폴더에 BOOT 두 개, 근거와 계획을 한 번만 저장한다. 상태는 `PREPARED_UNAUTHORIZED`다. 동일 경로를 다시 사용하지 않는다.
- `verify NAME`은 소스, 계측 모듈, 패키지 전체, VM 원자료, 이전 실기 복구 기록과 과거 워커 관측을 함께 확인한다. `report NAME`은 검증 후 VM과 실기 이력을 구분해 요약한다. 과거 기록은 현재 기기 상태를 보증하지 않는다.
- `python3 -I -B tests/test_s22plus_v2_fyg8.py`는 비공개 입력 없이 실행 가능하다. 실제 전송 담당자는 연결하지 않는다.

## FYG8 입회 작업

[첫 입회 실험](../reports/S22PLUS_V2_PILOT_01_RUN_2026-12-16.md)은 원본 Android로 복귀해 종료됐다. 1회 승인과 후보가 소비됐으므로 재사용할 수 없다. 아래 내용은 해당 작업의 실행 전 절차를 설명한다.

원격 워커 v171에 등록된 입회 전용 작업은 180초 후보 하나뿐이다. [공통 범위](DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-pilot)와 [기기별 조건](targets/S22PLUS_FYG8_TARGET_CONTRACT.md#fyg8-v2-attended-pilot)을 따른다. 보관된 패킷의 `PREPARED_UNAUTHORIZED`와 기존 무인 승인에는 이번 실기 권한이 없다.

이미 준비한 작업은 새로 생성하지 않는다. 아래 명령은 상태와 기존 D0 결과를 검증하며 기기에 명령을 보내지 않는다. 유효한 준비 검사 뒤 승인문에 표시되는 `MAINLINE RAM V1`은 공통 실행 프로토콜 이름이다.

```bash
ctl=workspace/public/src/platform/controllers/fyg8_attended
python3 -I -B "$ctl/attended.py" inspect
python3 -I -B "$ctl/attended.py" verify-readiness
```

검사 결과의 유효 기간은 300초다. 지난 검사가 끝났고 승인이나 실행이 시작되지 않은 상태에서 유효 기간이 지났다면 동일 작업의 전용 D0 검사로 갱신한다. 진행 중이거나 불확실한 시도는 재요청하지 않는다. 원본 Android 건강 확인까지 운영자가 입회하고 필요시 직접 Download 모드로 복구할 수 있어야 한다.

## 계측 응답 누락 시험 01

[실기 시험 01](../reports/S22PLUS_V2_GUARDIAN_LOSS_01_RUN_2026-12-16.md)이 원본 Android 복귀와 건강 확인을 마쳤다. 입회 승인과 후보는 소비됐다. 최종 계측과 복귀는 확인했고 LAN 지속 처리량은 미확정이다.

v172의 [입회 준비 기록](../reports/S22PLUS_V2_GUARDIAN_LOSS_01_READY_2026-12-16.md)은 종료된 첫 실험의 검증 기록을 사용한다. [등록 범위](targets/S22PLUS_FYG8_TARGET_CONTRACT.md#fyg8-v2-attended-completion-loss)는 부하 종료 후 가디언에 전달할 응답을 한 번 보류하는 시험으로 제한된다. 아래 명령은 보관된 VM 증거와 판정 코드를 확인한다. 기기 제어나 새 작업 생성은 하지 않는다.

```bash
ctl=workspace/public/src/platform/controllers/fyg8_attended
python3 -I -B "$ctl/loss/verify.py" --vm
python3 -I -B "$ctl/loss/check_loss.py"
```

실행 전의 `inspect --study loss`와 `verify-readiness --study loss`는 승인 전 작업에만 적용된다. 종료한 작업의 준비 검사를 갱신하거나 재실행하지 않는다. 새 실기에는 별도 후보와 해당 승인이 필요하다.

## LAN 진단 01

[v173 준비 기록](../reports/S22PLUS_V2_LAN_01_READY_2026-12-16.md)과 [입회 조건](targets/S22PLUS_FYG8_TARGET_CONTRACT.md#fyg8-v2-registered-lan-observation)을 적용한다. [등록부](../../workspace/public/src/device-action/bindings/s22plus_v2_attended_catalog.json)는 이전 실험의 원본 복귀와 워치독 해제를 확인한 뒤 같은 LAN180 구성의 후속 후보만 추가할 수 있다. 같은 구성의 추가 등록에는 새 데이터와 독립 검토 결과 및 해시 갱신이 필요하다. 실행기 소스에 후보별 분기를 추가하지 않는다. 부하 시간이나 가디언 동작 변경은 이 등록 범위를 벗어난다.

아래 두 명령은 승인 전 작업과 보관된 D0 결과만 검사한다. 새 작업을 만들거나 건강 검사를 시작하지 않는다.

```bash
ctl=workspace/public/src/platform/controllers/fyg8_attended
python3 -I -B "$ctl/attended.py" inspect --study lan-20261216-1
python3 -I -B "$ctl/attended.py" verify-readiness --study lan-20261216-1
```

워커의 부모 프로세스가 종료됐더라도 자식이 점유를 반납하고 기록한 결과와 실제 종료 상태를 확인한다. 종료가 불확실하면 새 검사를 요청하거나 실험을 시작하지 않는다. 확정된 검사 실패 또는 유효 기간 만료 시에는 승인과 실행이 시작되지 않은 상태에서 같은 작업의 전용 D0만 갱신한다. LAN 인덱스나 경로가 달라지면 고정된 후보를 임의로 변경하지 않는다.

LAN은 HTTP 연결과 응답 중 실패 지점을 따로 기록한다. 완료 표본이 없거나 일부만 남았으면 처리량을 발표하지 않는다. LAN 중단과 USB 제어 상태, 원본 복귀 결과를 각각 판정한다.

## 상시 관측과 조기 복귀 시험

[관측기 확장](../../workspace/public/src/platform/observer/)은 호스트 전용이다. 기존 V2와 같은 ARM64 커널과 QEMU 자산을 읽는다. 기존 실험이 V2 디렉터리 아래 모든 Python 파일의 해시를 사용하므로 관측기는 옆 디렉터리에 배치했다. 수정하지 않은 이전 연구도 계속 검증할 수 있다.

아래 명령은 계획과 저장된 결과만 읽는다.

```bash
obs=workspace/public/src/platform/observer
python3 -I -B "$obs" plan
python3 -I -B "$obs" status matrix-02
python3 -I -B "$obs" verify matrix-02
```

새 VM 연구를 실행할 때는 새 이름으로 `python3 -I -B "$obs" start NAME --recipe FILE`을 사용한다. `--recipe`를 생략하면 [기본 시험표](../../workspace/public/src/platform/observer/matrix.json)를 사용한다. 기존 V2 자산 외에 Linux 네임스페이스와 가상 TAP, iproute2, Python cryptography, Go ARM64 교차 빌드 및 ARM64 Linux 헤더가 필요하다. 물리 USB, 외부 네트워크와 기기 전송 명령은 사용하지 않는다. 호스트에서 동시에 실행하는 VM은 최대 3개다.

저장소에 보관된 Go 도구를 사용할 경우 빌드가 필요한 새 연구를 시작하기 전에 현재 셸에서 다음 환경을 지정한다. `verify`는 Go를 실행하지 않는다.

```bash
export GOROOT="$PWD/workspace/private/outputs/s22plus-usb-backup-image-h0-20261204-1/toolchain/usr/lib/go-1.26"
export PATH="$GOROOT/bin:$PATH"
```

### 실험을 추가하는 절차

1. 질문과 변경할 조건 하나를 정한다. 예를 들어 아래 파일은 5번째 응답에서 같은 양을 받은 뒤 송신 정지와 경로 손실을 비교한다.

```json
{
  "schema": "v2-observer-lab-1",
  "cases": [
    {"id":"fifth-send","case":"sender","request":5,"cut":98304},
    {"id":"fifth-path","case":"blackhole","request":5,"cut":98304}
  ]
}
```

2. `plan --recipe FILE`로 실행 코드와 입력의 해시를 구분하고 예상 부팅 수와 제한 시간을 확인한다. 같은 유형의 조건 추가에는 JSON만 바꾼다. 임의 명령, 파일 경로, 대상, 실행 권한을 입력할 수 없다.
3. `start`는 부팅별 실행 의도와 별도 식별자를 먼저 기록한다. 중간에 중단되면 기존 기록을 보존한다. `status`의 미확정 상태는 미실행의 증거가 아니다. 같은 이름으로 자동 재시작하지 않는다.
4. `verify`에서 원자료를 읽어 통신과 시간 순서, 완료 여부를 다시 확인한다. 판독기만 바뀌면 동일 자료로 재판독하고 검증 코드의 해시를 별도로 남긴다. 실행 주체나 통신 형식이 달라지면 영향을 받는 VM 조건을 새로 확인한다.
5. 관측 결과와 정상 종료를 따로 해석한다. `verified`는 유도한 장애를 포함해 예상과 관측이 일치한다는 뜻이다. 가상 복귀 요청, 호스트의 최종 확인 수신, 타이머 만료는 서로 다른 사건이다.

일반 실행 코드가 달라지면 이전 버전의 검증에는 당시 코드가 필요하다. `verify.py`의 재판독과 진단 계산만 바뀌면 기존 부팅 결과를 그대로 확인할 수 있다. [17개 시험 결과](../reports/S22PLUS_V2_OBSERVER_H0_2026-12-16.md)에 제어가 끊기거나 관측기가 멈춘 예를 정리했다.

### 실기 전환 경계

이 VM은 가상 NIC 두 개로 LAN과 USB NCM 경로를 모사한다. 관측 전용 연결은 실험을 중단하거나 워치독을 갱신할 수 없다. 호스트에서 확인한 HTTP 시간 초과가 별도 작업 취소 연결을 통해 부하 종료를 요청한다. 진단 자료를 받거나 디스크 저장을 마칠 때까지 기다리지 않는다.

기존 LAN180 실험은 원본 Android 복귀까지 마쳤으며 당시 후보와 승인은 소비됐다. 이 절의 VM 관측기는 독립 연구용으로 유지한다.

### 설치 서비스 관측과 USB 조기 종료

[v174 준비 기록](../reports/S22PLUS_V2_OBSERVED_02_READY_2026-12-16.md)은 [등록된 서비스](../../workspace/public/src/device-action/bindings/s22plus_v2_observed_catalog.json) 한 건에만 적용된다. [기기별 입회 조건](targets/S22PLUS_FYG8_TARGET_CONTRACT.md#fyg8-v2-observed-service)과 [공통 운용 조건](DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-observed-service)을 따른다. 이전 작업이나 무인 세션의 승인을 사용할 수 없다.

[02 실기 결과](../reports/S22PLUS_V2_OBSERVED_02_RUN_2026-12-16.md)는 첫 전환 요청 미수신으로 NO_PROOF다. 원본 Android 복구와 건강 검사를 마쳤고 후보와 승인은 소비됐다. 아래 명령은 당시 실행 전의 준비 상태와 읽기 전용 검사 유효성을 확인하는 용도였다. 두 명령은 단말을 조작하거나 승인과 실행을 등록하지 않는다.

```bash
v2ctl=workspace/public/src/platform/controllers/fyg8_attended/attended.py
python3 -I -B "$v2ctl" inspect --study observed-20261216-2
python3 -I -B "$v2ctl" verify-readiness --study observed-20261216-2
```

호스트는 전송 후 대기 중인 HTTP 소켓이 시간 초과를 반환할 때 전용 채널로 부하 중단을 한 번 요청할 수 있다. USB 관측, 취소 전송, 실제 부하 종료, 원본 복귀는 각각 별도의 증거로 판단한다. 제어 연결이 끊기거나 온도 검사가 실패할 때에는 기존 복구 경로와 시간 제한을 유지한다.

### Wi-Fi보다 먼저 시작하는 USB 진단

[초기 USB 진단 준비](../reports/S22PLUS_V2_EARLY_USB_02_READY_2026-12-16.md)는 [해당 입회 범위](targets/S22PLUS_FYG8_TARGET_CONTRACT.md#fyg8-v2-usb-first-station-diagnosis)로 한정된다. v175는 기존 서비스의 허가 순서를 유지하고, 무선 초기화만 관찰하는 별도 후보를 선택한다. 기존 무인 세션의 승인과 하루 한도는 그대로이며 이 진단을 실행할 권한을 주지 않는다.

[02 실기 결과](../reports/S22PLUS_V2_EARLY_USB_02_RUN_2026-12-16.md)에서 27단계와 첫 패킷 수신, 원본 복귀를 확인했다. 이 작업의 1회 승인은 소진됐다. 아래 명령은 준비 당시의 상태와 건강 검사 유효성을 확인하는 데 사용했다.

```bash
v2ctl=workspace/public/src/platform/controllers/fyg8_attended/attended.py
python3 -I -B "$v2ctl" inspect --study station-20261216-2
python3 -I -B "$v2ctl" verify-readiness --study station-20261216-2
```

출력에서 단말 송신 성공, 호스트 수신, 원본 복귀와 최종 건강 검사를 각각 구분한다. 진단 결과가 없어도 원본 복구는 기존 작업에서 계속한다.

### USB 관측과 실제 서비스를 연결하는 첫 실험

[통합 서비스 준비 기록](../reports/S22PLUS_V2_BRIDGE_02_READY_2026-12-16.md)과 [입회 조건](targets/S22PLUS_FYG8_TARGET_CONTRACT.md#fyg8-v2-usb-first-service)을 따른다. 단독 USB 진단에서 확인한 단계 이후에 무선 응답 확인이 추가된다. 이 기록을 받아야 기존 워치독과 읽기 전용 서버 기동이 이어진다.

다음 명령은 로컬 등록과 증거를 읽는다. 실험을 시작하거나 승인 기록을 만들지 않는다.

```bash
v2root=workspace/public/src/platform/controllers/fyg8_attended
python3 -I -B "$v2root/transition.py" --study bridge-20261216-2
```

`NO_CLOSURE`는 종료 기록이 없다는 뜻이다. 실행 전 상태와 진행 중인 상태를 구별하려면 기존 워커의 작업 상태를 확인한다. 건강하게 복귀했더라도 실험 판정, 실제 복귀 원인과 사람의 개입 여부는 따로 확인한다. 이 입회 후보에는 기존 V1 무인 승인이 적용되지 않는다.

## v177 서비스 USB 식별값 비교

[준비 기록](../reports/S22PLUS_V2_LINK_01_READY_2026-12-16.md)과 [입회 조건](targets/S22PLUS_FYG8_TARGET_CONTRACT.md#fyg8-v2-service-identity-comparison)을 적용한다. 같은 단자의 원본 Android 경로와 실험용 경로를 구분한다. 기존 무인 세션으로 실행할 수 없다.

종료 전에는 다음 명령으로 로컬 준비 상태만 확인한다.

```sh
v2root=workspace/public/src/platform/controllers/fyg8_attended
python3 -I -B "$v2root/transition.py" --study link-20261216-1
```

입회 승인을 기록한 이후 담당 에이전트는 별도 프로세스에서 `link/port_trace.py sample --study link-20261216-1`을 사용한다. 이 도구는 최대 60초간 해당 작업의 실행 허가를 기다리며 허가 시각부터 45초 미만인 경우에만 관측을 시작한다. 호스트에 캐시된 두 포트의 상태만 약 50ms마다 읽고 허가 시각부터 240초 안에 수집을 종료한다. 관측기 시작이나 종료를 기다리느라 복귀를 늦추지 않는다. 관측 실패 시 실기를 반복하지 않는다.

작업 종료 후 다음 명령으로 이미 저장된 관측을 확인한다. 원본 경로의 상태 전환과 표본 누락을 함께 점검한다. 유효한 첫 서명 기록이 없으면 단말 USB 컨트롤러의 내부 상태는 미확인으로 남긴다.

```sh
python3 -I -B "$v2root/link/port_trace.py" report --study link-20261216-1
```

## v178 단독 진단 대조군

[USB 회귀 분석](../reports/S22PLUS_V2_USB_REGRESSION_H0_2026-12-16.md)에 따라 [준비한 대조군](../reports/S22PLUS_V2_CONTROL_01_READY_2026-12-16.md)은 기존 단독 진단과 같은 실행 파일, 순서와 한도를 사용한다. USB 인증과 관측 허가 이후에만 무선을 시작한다. [별도 입회 조건](targets/S22PLUS_FYG8_TARGET_CONTRACT.md#fyg8-v2-station-control)을 따른다. 서비스와 병렬화는 포함되지 않는다.

준비 상태를 읽을 때는 아래 명령을 사용한다. 이전 등록의 승인을 재사용할 수 없다.

```sh
ctl=workspace/public/src/platform/controllers/fyg8_attended/attended.py
python3 -I -B "$ctl" inspect --study control-20261216-1
python3 -I -B "$ctl" verify-readiness --study control-20261216-1
```

## v179 준비용 소켓 쌍 비교

[실기 대조군](../reports/S22PLUS_V2_CONTROL_01_RUN_2026-12-16.md)에 [소켓 쌍 하나](../reports/S22PLUS_V2_READYFD_01_READY_2026-12-16.md)만 추가했다. 복구 담당 프로세스가 준비된 뒤 관측 프로세스를 만들기 직전에 소켓을 연다. 어느 쪽도 신호를 보내거나 기다리지 않는다. USB 인증 후에만 기존 무선 진단을 허용한다. [입회 조건](targets/S22PLUS_FYG8_TARGET_CONTRACT.md#fyg8-v2-ready-socket-pair)은 원본 복구와 최종 건강 검사까지 적용된다. 직전 자동 복귀에서 발생한 USB 목록 수집 중단은 별도로 추적한다.

[소켓 쌍 실기 결과](../reports/S22PLUS_V2_READYFD_01_RUN_2026-12-16.md)에서 USB 인증, 무선 진단 27단계와 패킷 수신을 확인했다. 복귀 시 초기 USB 목록 수집이 다시 중단됐다. 기존 작업의 입회 복구로 원본을 복원하고 최종 건강 검사 7개를 통과했다. 이 후보와 승인은 사용을 마쳤다.

아래 명령은 실행 전 준비 상태를 확인할 때 사용했다.

```sh
ctl=workspace/public/src/platform/controllers/fyg8_attended/attended.py
python3 -I -B "$ctl" inspect --study readyfd-20261216-1
python3 -I -B "$ctl" verify-readiness --study readyfd-20261216-1
```

## v180 호스트의 첫 USB 목록 비교

[준비용 소켓 쌍 실기](../reports/S22PLUS_V2_READYFD_01_RUN_2026-12-16.md)에서 사용한 단말 실행 파일을 고정했다. [새 비교](../reports/S22PLUS_V2_REREAD_01_READY_2026-12-16.md)는 복귀 시 호스트의 첫 USB 목록 수집 중 사라진 경로가 인증한 실험용 USB의 번호와 일치하는지 기록한다. 정해진 [입회 조건](targets/S22PLUS_FYG8_TARGET_CONTRACT.md#fyg8-v2-station-inventory-reread)에서 목록만 한 번 다시 읽을 수 있다. 원본 전송과 건강 검사는 기존 절차를 따른다. 재조회가 발생하지 않은 정상 복귀와 재조회 후 복귀를 구분한다.

[실기 결과](../reports/S22PLUS_V2_REREAD_01_RUN_2026-12-16.md)에서 27단계와 패킷 수신, 원본 자동 복원과 최종 건강 검사를 확인했다. 첫 목록은 끝까지 읽었고 이후 빈 열거 결과를 검증하다가 장치가 사라졌다. 기존 처리가 복귀를 이어갔으므로 새 초기 목록 재조회는 실기 미검증으로 남는다. 승인과 후보는 사용을 마쳤다.

아래 명령은 실행 전 준비 상태를 확인할 때 사용했다.

```sh
ctl=workspace/public/src/platform/controllers/fyg8_attended/attended.py
python3 -I -B "$ctl" inspect --study reread-20261216-1
python3 -I -B "$ctl" verify-readiness --study reread-20261216-1
```

## v181 관측 자식의 마운트 공간 분리

[02 후보의 검증과 판정 기준](../reports/S22PLUS_V2_MOUNTNS_02_READY_2026-12-16.md)을 따른다. [입회 조건](targets/S22PLUS_FYG8_TARGET_CONTRACT.md#fyg8-v2-station-mount-isolation)에 따라 USB 인증 전에는 자식의 마운트만 분리한다. 인증 후 펌웨어는 초기 마운트 공간에도 존재하는 같은 RAM 파일을 사용한다. 첫 시안은 실기에 등록하지 않았다.

[02 실기](../reports/S22PLUS_V2_MOUNTNS_02_RUN_2026-12-16.md)는 원본 자동 복원과 최종 건강 검사를 마쳤다. 아래 명령은 실행 전 절차의 기록이다. 이 후보와 승인은 소비됐고 첫 목록 재조회 조건은 발동하지 않았다.

```sh
ctl=workspace/public/src/platform/controllers/fyg8_attended/attended.py
python3 -I -B "$ctl" inspect --study mountns-20261216-2
python3 -I -B "$ctl" verify-readiness --study mountns-20261216-2
```

## v182 복귀 대기용 Unix 소켓

[후보 01의 검증과 판정 기준](../reports/S22PLUS_V2_LISTENER_01_READY_2026-12-16.md)과 [입회 조건](targets/S22PLUS_FYG8_TARGET_CONTRACT.md#fyg8-v2-station-release-listener)을 따른다. 마운트를 분리한 관측 자식에서 기존 USB 초기화 직전에 로컬 소켓만 열어 수신 대기 상태로 둔다. 연결을 받아들이거나 복귀 명령을 처리하지 않는다. 복귀는 계속 기존 가디언이 맡는다.

[01 실기](../reports/S22PLUS_V2_LISTENER_01_RUN_2026-12-16.md)는 USB 인증과 무선 수신, 원본 자동 복원 및 최종 검사를 마쳤다. 이 후보와 승인은 소비됐다. 아래 명령은 실행 전 절차의 기록이다.

```sh
ctl=workspace/public/src/platform/controllers/fyg8_attended/attended.py
python3 -I -B "$ctl" inspect --study listener-20261216-1
python3 -I -B "$ctl" verify-readiness --study listener-20261216-1
```

## v183 USB 인증 전 실패 관측

[LINK_02 준비 기록](../reports/S22PLUS_V2_LINK02_READY_2026-12-17.md)과
[입회 조건](targets/S22PLUS_FYG8_TARGET_CONTRACT.md#fyg8-v2-link-02-failure-diagnostic)을 따른다.
LISTENER_01에서 원본 Android 복귀가 확인된 기록만 승계한다. 인벤토리 재조회는 허용하지 않는다.
USB 인증 전 대기를 90초로 줄이고, 지정한 실패에 한해 관측값을 무선 LAN으로 한 번 보낸다.
별도 수신 프로세스는 UDP 48480에서만 받는다. 복구는 수신 결과를 기다리지 않는다.

격리한 Odin 파서가 BOOT 패키지를 확인했고 카탈로그에 USB1 전송본 해시를 고정했다.
서비스와 v183 승인 단말이 독립 검토를 통과했다. [LINK_02 실기](../reports/S22PLUS_V2_LINK02_RUN_2026-12-17.md)에서
USB 인증 후 `interface-start`까지 16단계를 확인했다. 수신기는 `ATTACHED`로 판정했고
UDP 48480 수신은 0건이었다. 인증 전 실패 분기는 실행되지 않았다. 서비스 결과는
`NO_PROOF`였고 원본 BOOT 복원 후 Android 검사 7건을 모두 통과했다.
작업과 승인은 소비됐다. 아래 명령은 실행 전 절차의 기록이다.

```sh
ctl=workspace/public/src/platform/controllers/fyg8_attended/attended.py
python3 -I -B "$ctl" inspect --study link-20261217-2
python3 -I -B "$ctl" verify-readiness --study link-20261217-2
```
