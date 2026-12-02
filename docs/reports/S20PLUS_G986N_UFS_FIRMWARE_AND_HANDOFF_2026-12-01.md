# S20+ IYC2 UFS 인계 조사와 원복 Android 실측

2026-12-01 KST. 대상은 SM-G986N/y2q/IYC2다. 원복 Android에서 **UFSHCI 3.0, Samsung KLUEG8UHDB-C2D1, 송수신 각 2레인·HS-G1·Rate A**를 확인했다. 순정 드라이버가 보관 중인 값을 기존 USB 연결로 읽었다. 11월 29일 07:28 원복 및 08:07 승인표 준비 기록과 부팅 ID·포트·대상 해시가 일치했다. UFS 후보의 실물 링크 결과는 아직 없다. 11월 29일의 UFS 승인표는 만료됐고 해당 실행 디렉터리와 후보 소비 기록은 없다.

## 원복 Android에서 재연결 없이 읽은 값

| 관측 | 결과 | 의미 |
| --- | --- | --- |
| DT `qcom,msm-id` | 356, 0x20001 | Kona v2.1. 보관 DT 여섯 개 중 v2.1 두 개의 UFS 관련 정의가 같다. |
| `man_id`, LU0 SCSI 제품명 | 0x01ce, KLUEG8UHDB-C2D1 | 순정에 열거된 Samsung 부품. 제품명은 개별 장치 일련번호와 별개다. |
| `show_hba`의 캐시된 `ufs_version` | 0x300 | 순정 드라이버가 사용하는 HCI 버전이 후보 허용값 세 가지 중 하나다. 후보 부팅에서 MMIO로 읽힐 값은 미측정이다. |
| `capabilities` | 0x1587031f | 기존 단일 도어벨 해석으로 전송 슬롯 32개·태스크 슬롯 8개, 자동 Hibern8 및 64비트 주소 지원 비트가 있다. 이 기능들의 사용 여부는 따로 관측해야 한다. |
| `gear` 및 `power_mode` | RX/TX gear 1/1, lane 2/2, FAST/FAST, Rate A | 한 시점의 순정 캐시다. 순정에는 클록 스케일링과 gear 전환 경로가 있다. 최대 gear, 링크 속도 측정치, 기동 시 사용한 보정표는 이 값으로 결정할 수 없다. |

루트 건강 확인과 고정 관측 두 번은 각각 전체 인벤토리 2회·S20+ 지정 명령 4회였다. 세 번을 합쳐 S20+ 지정 명령 12회, 다른 대상 0회다. UID 0·Magisk 30.7·SELinux Enforcing·동일 Android 부팅으로 닫혔다. `gear`, `man_id`, `capabilities`의 IYC2 기계어는 메모리에서 값을 한 번 읽고 문자열로 변환한다. `power_mode`와 `show_hba`도 캐시를 포맷한다. 반면 `specification_version_show`는 런타임 PM으로 장치를 깨우고 `ufshcd_read_desc_param`을 호출한다. 이 속성을 읽지 않았으므로 장치 디스크립터의 `wSpecVersion`은 미확인이다. 순정 소스의 HCI 버전 대체 경로와 실제 Qualcomm 대체 함수는 0x300을 생성하지 않는다. 순정 관측은 정상 버전 레지스터 경로와 일치한다. 매체·파티션·레지스터 접근 명령, 추가 마운트, USB 역할 변경, 재부팅과 실험 이미지 전송은 0회였다. [고정 판독기](../../workspace/public/src/scripts/revalidation/s20plus_g986n_ufs_cache_d0.py) · [캐시 관측 범위](../operations/targets/S20PLUS_G986N_TARGET_CONTRACT.md#s20-foreground-stock-ufs-cached-fields-d0) · [Linux 제조사 ID](https://github.com/torvalds/linux/blob/v6.18/include/ufs/ufs_quirks.h)

## 순정 커널과 QMP 보정

순정 Image와 원복 Magisk의 전체 해시는 다르다. 압축을 푼 두 이미지에서 UFS 보정·준비·종료 관련 함수 11개의 바이트와 실제 보정 함수가 넘겨준 모든 표의 바이트가 일치했다. 중복 심볼 이름 대신 실행된 ARM64 호출의 표 포인터와 길이로 식별했다. Unicorn에서 원래 함수와 표 쓰기 루프를 실행하고 가상 PHY에 기록된 **순서·폭·값**을 벤더 헤더와 대조했다.

| 순정 보정 인수 | 첫 표 | 2레인일 때 추가 | HS-B일 때 추가 |
| --- | ---: | ---: | ---: |
| G4 설정 | 76 | 45 | 1 |
| 비-G4 설정 | 78 | 41 | 1 |

두 gear 설정·두 rate·1/2레인·두 I/O 로깅 분기, 총 16조건이 모두 일치했다. 표 전후로 PCS 소프트 리셋이 1→0이었다. 순정 상위 함수는 G4 초기화 시 Rate A를 선택한다. 두 표를 모두 지원하는 하위 함수가 G4/B에서도 동작한다는 모델 결과는 실제 순정 호출이 그 조합을 골랐다는 증거가 아니다. 순정 SerDes는 START 비트만 세우고, PCS 준비는 `+0xd80`의 bit 0을 확인한다. 즉시 준비, 지연 준비, 마감 직후 마지막 읽기에서 준비, 마지막까지 미준비를 재생했다. 마지막 경우만 `-ETIMEDOUT`이었다. 순정 제한은 약 1초, Linux 6.18 일반 QMP 경로는 10 ms다. 모델은 실제 PLL 고정 시간이나 적정 제한을 측정하지 않는다.

Linux 6.18은 기본 표, gear별 덧쓰기, HS-B 덧쓰기 순서다. G4 최종값은 공통 오프셋 116개가 같다. 순정 표에만 있던 5곳 중 `+0xc04`는 업스트림도 전원 켜기 함수에서 별도로 bit 0을 세운다. 나머지 4곳은 양쪽 RX 레인의 GM_CAL(0x0f)과 DCC_CTRL1(0x0c)이다. 비-G4/G3 비교에서는 공통 89곳 일치·22곳 차이·순정 전용 8곳이다. **현 후보는 PHY를 기동하거나 이 표를 쓰지 않는다.** 이 차이가 직접 중요해지는 시점은 다음 단계에서 PHY 초기화를 도입할 때다. 6.18과 조사한 상위 리비전 `19cc08c1a6a6`에서 SM8250의 설정·관련 표 여덟 개와 Samsung 공통 UFS 노드는 같았다. [Linux 6.18 QMP](https://github.com/torvalds/linux/blob/v6.18/drivers/phy/qualcomm/phy-qcom-qmp-ufs.c) · [대조한 상위 리비전](https://github.com/torvalds/linux/blob/19cc08c1a6a650f8e54c0461ff198be6448f425d/drivers/phy/qualcomm/phy-qcom-qmp-ufs.c)

## 전원·클록·리셋 경로

- 순정 DT 여섯 개 모두 UFS 장치 리셋 핀의 assert/deassert를 `ufs_reset`의 출력 low/high, pull-down, 8 mA로 정의한다. 순정 호스트는 컨트롤러와 장치 리셋, PHY 보정, SerDes 시작, PCS 확인을 거쳐 lane clock을 켜는 경로가 있다. 후보는 고정된 세 전원과 여덟 호스트 클록을 요청하고 HCI를 읽는다. PHY 클록·보정, 장치 리셋 핀 조작, 별도 ICE·명시적인 ICC 대역폭 투표는 이 경로에 없다.
- 순정 host VCC의 공급자 범위는 2.496–3.008 V지만 해당 host 노드가 선언한 사용 전압은 2.504/2.950 V다. 순정에는 VCCQ 부모 S8과 기준 클록 전원 L6 요청도 있다. 후보의 공급자 범위 일치만으로 순정 드라이버와 같은 전압·부하·부모 투표가 성립하지 않는다. 후보의 PM8150 레귤레이터 부모 노드에는 `vdd-l6-l9-supply` 연결이 없다.
- v1 순정 DT 두 개에만 `vdda-phy-always-on`이 있고, 이 기기의 v2.1 두 개에는 없다. 후보의 L5A(0.88 V)는 활성 USB2 PHY와 공유한다. L9A(1.2 V)는 UFS PLL에 연결되지만 후보 DT에 활성 직접 소비자가 없다. 따라서 USB2 성공으로 UFS PLL 기동을 입증할 수 없다. 레귤레이터 코어의 30초 정리 작업은 use count·상태 변경 권한·enabled 판독을 확인한다. RPMh의 enabled 판독은 드라이버 캐시이고 초기값은 음수다. 이 조건만으로 30초에 실물 L9A가 꺼졌다고 추정할 수도 없다.
- 후보에서 GCC·RPMh·전원 도메인·세 host 전원·두 ICC 경로의 DT 제공자들은 활성이다. `phys`의 목적지는 비활성이다. OF의 phandle 연계는 미생성·비활성 공급자 경로를 건너뛴다. 세 lane symbol clock의 GCC 구현은 `BRANCH_HALT_DELAY` 방식이다. 해당 클록 API의 성공은 PHY lock이나 복구된 lane 신호의 측정값을 제공하지 않는다. [SM8250 SoC DT](https://github.com/torvalds/linux/blob/v6.18/arch/arm64/boot/dts/qcom/sm8250.dtsi) · [RPMh 레귤레이터](https://github.com/torvalds/linux/blob/v6.18/drivers/regulator/qcom-rpmh-regulator.c) · [GCC SM8250](https://github.com/torvalds/linux/blob/v6.18/drivers/clk/qcom/gcc-sm8250.c)

## XBL·ABL 인계가 남기는 불확실성

순정 종료 경로는 성공 분기에서 장치 powerdown·링크 off를 요청한다. 링크 상태 전환 기계어에는 Hibern8 진입 후 HCE를 0으로 쓰고 확인하는 분기가 있다. 그 뒤 Download와 부트로더가 실행되므로 순정 종료 당시의 HCE를 후보 초기값으로 쓸 수 없다.

IYC2 BL 아카이브에서 XBL·ABL을 다시 꺼내 PI 펌웨어 볼륨을 전개했다. 이름이 있는 PE 이미지 XBL 93개·ABL 4개를 조사했다. XBL의 `UFSDxe`를 실행한 모델에서 일반 분기는 SM8250 PHY의 START에 1을 쓰고 동일한 `+0xd80` bit 0을 기다렸다. 선택값 15인 별도 분기는 다른 상태 레지스터와 비교값을 썼다. 실제 부트에서 어느 분기를 탔는지는 기록이 없다.

ABL LinuxLoader에 ExitBootServices 호출이 있다. UFSDxe의 확인된 이벤트 등록은 표준 ExitBootServices GUID와 다른 그룹을 쓴다. 그 콜백을 재생했을 때 컨텍스트에 1바이트만 기록했다. 다른 펌웨어 모듈에는 표준 GUID가 존재하며 간접 서비스 경로도 있다. 이 결과는 해당 콜백이 HCE를 내린다는 설명을 배제한다. 후보 첫 명령 직전의 HCE, 큐, Device Present, IRQ, PHY 레지스터 값은 복원하지 못한다. [UEFI 부트 서비스](https://uefi.org/specs/UEFI/2.10_A/07_Services_Boot_Services.html)

## S22+와 외부 실기에서 가져올 수 있는 것

S22+ ML054는 인계 당시 HCE=1, HCS=0x10f, IS=0x400을 관측했다. 자체 준비를 거친 뒤 HCS=0x8에서 명령을 보내 완료 0x404·결과 0·HCS=0xf를 얻었다. PA 오류 레지스터는 0x80000010이었고 나머지 네 계층은 0이었다. S20+는 인계 상태를 정리하지 않는다. ML054의 세 초기값을 S20+ 실제 판독 코드에 넣으면, 다른 busy 조건이 없을 때 `present, sent=0`, 실행 중인 전송 목록을 함께 주면 `busy, sent=0`이다. 같은 출발 상태에서도 두 실험은 다른 질문에 답한다. ML066의 G4/B 2레인과 SCSI 발견은 S22+의 후속 전체 드라이버 결과다. [ML047](S22PLUS_MAINLINE_ML047_RUN_2026-11-11.md) · [ML054](S22PLUS_MAINLINE_ML054_UFS_ROUTE_RUN_2026-11-27.md) · [ML056](S22PLUS_MAINLINE_ML056_UFS_BOOT_FLOOR_RUN_2026-11-27.md) · [ML066](S22PLUS_MAINLINE_ML066_UFS_UPSTREAM_HANDOVER_PASS_2026-11-29.md)

같은 SM8250의 Galaxy S20 FE(r8q) 포트는 Mu-Silicium UEFI와 일반 메인라인 드라이버로 모든 LUN과 GPT를 발견했다고 보고한다. Qualcomm MTP와 Samsung 공통 DT 모두 UFS와 PHY를 켜지만 레귤레이터 부하가 다르며, 같은 SoC인 Sony Edo DT는 두 노드를 명시적으로 끈다. SoC 차원의 드라이버 지원과 개별 보드의 인계·전원 정책을 구분할 비교 사례다. [r8q 포트 작성자 기록](https://github.com/sitsirK/r8q-arch/blob/main/README.md) · [Qualcomm MTP](https://github.com/torvalds/linux/blob/v6.18/arch/arm64/boot/dts/qcom/sm8250-mtp.dts) · [Samsung 공통 DT](https://github.com/torvalds/linux/blob/v6.18/arch/arm64/boot/dts/qcom/sm8250-samsung-common.dtsi) · [Sony Edo](https://github.com/torvalds/linux/blob/v6.18/arch/arm64/boot/dts/qcom/sm8250-sony-xperia-edo.dtsi)

## 후보의 한 번의 응답으로 판별할 수 있는 범위

배포 후보와 동일한 C 본문·기존 호스트 판독기에 24개 입력을 넣어 8종의 구별 가능한 페이로드를 확인했다. `[4, 0, 0x400]`, `[4, 0x400]`, `[0x404]`는 모두 오류 동반 완료로 같았다. 모델에서 0x400 뒤에 예정된 오류는 함수가 이미 반환해 깨끗한 완료와 같은 응답을 냈다. 전원 도메인·세 레귤레이터에서의 서로 다른 실패는 `power`, 여덟 개별 클록 실패는 `clocks`로 합쳐졌다. 원시 0x200은 `version`에서 정지하고 0x210은 같은 준비 상태에서 명령 경로에 들어갔다. 종전 ARM64 QEMU의 실질 ACM·UIC 0x16·매체 명령 0건 검증은 그대로 유효하다. [후보와 QEMU 원래 검증](S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md#s20-첫-ufs-링크-후보의-순정-dt-대조와-acm-호스트-검증) · [실제 UIC 처리 코드](../../workspace/public/src/mainline/s20plus_y2q_h0/ufs-link/link.h)

| 다음 실물 관측 | 판정 |
| --- | --- |
| `present` / `busy` / `stale`, sent=0 | 해당 선행 조건이 관측되어 새 링크 명령을 보내지 않았다. `present`는 이미 장치 존재 비트를 읽은 경우다. 다른 레지스터가 모두 보고되지는 않는다. |
| `hce-off` / `not-ready` / `power` / `clocks`, sent=0 | 준비가 멈춘 경계를 알려준다. 정확한 전원·클록 또는 PHY 원인을 동일 응답에서 결정할 수 없다. |
| `linked` 또는 `linked-with-uic-error`, sent=1 | 같은 부팅의 새 nonce, 명령 완료, 결과 0, Device Present 전이가 모두 확인될 때만 새 링크 성공이다. 후자는 폴링 중 UIC 오류도 보았다는 뜻이다. 계층·순서·gear·매체 상태는 별도다. |
| 완전한 상관 응답 없음 | 링크 명령의 실행 여부까지 미확인으로 둔다. |

## USB 재연결에 대한 결론

이번 D0는 기존 케이블 그대로 순정 Android에서 성공했다. 후보에서 성공한 11월 29일 07:24 양방향 ACM은 재연결 완료 응답 뒤였다. 앞선 06:59에는 완료 응답이 없고 180초 전체 호스트 USB 저널의 새 열거도 0건이었다. 당시 케이블 조작 여부는 기록되지 않았다. 순정 MUIC 종료 함수의 기계어에 `com_to_open` 호출이 있고, 순정 DT의 MAX77705 I²C 버스는 후보 DT에서 비활성이다. S22+는 별도 경로 제어를 적용한 후보에서 실제 무재연결에 성공했다. 그 변경은 S20+에 들어 있지 않다. 현재 S20+ UFS 실행기는 자발적으로 ACM이 열려도 **입회자의 재연결 완료가 없으면 UFS 요청을 보내지 않는다**. 기존 요청 경계 시험을 최종 UFS 송수신 모듈로 다시 실행했다. 완료 응답을 뺀 조건에서는 준비 데이터와 정확한 엔드포인트를 주어도 요청 쓰기 0회였다. 자발적 열거·후보 PID 1 응답·UFS 결과는 세 가지 서로 다른 관측이다. [S20+ 실기 시간선](S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md#양방향-acm-실기-결과와-원복) · [S22+ 무재연결 경로](S22PLUS_MAINLINE_UFS_ROUTE_H0_2026-11-27.md)

현재 자료로 남은 핵심 질문은 실제 Download→후보 사이에서 USB가 스스로 열리는지, 그 부팅의 HCI와 PHY가 어떤 상태이며 단일 링크 명령이 완료되는지다. 순정 Android의 추가 샘플이나 가상 PHY 표 재생으로는 그 인계 시점을 관측할 수 없다. 기존 UFS 후보 boot 패키지와 실기 실행기는 그대로 보관했다.

비공개 원자료와 재현 스크립트는 `workspace/private/analysis/s20plus-y2q-ufs-host-audit-20261201/`에 있다. 두 D0 수신 결과와 원자적 캡처 영수증은 `workspace/private/runs/s20plus-g986n-ufs-cache-d0/` 및 `workspace/private/runs/s20plus-g986n-ufs-cache-v2-d0/`에 있다. V1·V2 독립 검토 입력 SHA-256은 각각 `bab741c5…`, `7a182e49…`이며 차단 사항은 없었다.

## 12월 2일 자동 연결 우선 실험 준비

동일한 후보 AP와 원본 Magisk AP를 쓰는 실행기에 두 가지 USB 연결 경로를 추가했다. 입회자는 안내 전까지 휴대폰과 케이블을 그대로 둔다. 후보 boot 전송 완료 후 30초 동안 자동 연결을 기다린다. 원래 Type-C 커넥터에서 후보 빌드의 USB2 480 Mbit/s ACM이 먼저 선택되면, 실행기는 해당 관측·열거 세대·선택 시각을 기록하고 재연결 안내를 억제한다. 두 버스가 모두 비어 있고 선택이 아직 없으면 30초 이상 35초 미만에 한 번만 팝업·소리·채팅 안내를 허용한다. 이 안내가 먼저 시작된 경우에는 입회자의 완료 응답이 필요하다.

호스트의 안내 시작과 관측 자식의 ACM 선택은 같은 티켓의 디렉터리 잠금을 사용한다. 두 경로 모두 완전한 PID 1 준비 메시지와 새 nonce를 요구한다. 실행기는 송신 의도를 기록한 뒤 같은 경로·승인·기기 세대·파일 디스크립터를 다시 확인하고 74바이트 요청을 한 번 보낸다. 보존된 원시 응답에서 `automatic-before-cue` 또는 `confirmed-replug`를 다시 판정한다. 자동 판정은 입회자의 손대지 않기 조건과 안내 이전의 열거에 근거한다. 기계 관측으로 사람의 케이블 조작을 독립 검출할 수는 없다.

ARM64 가상 후보와 USB 장치 파일을 가린 관측 자식을 연결했다. 자동 연결·재연결 각각에서 정상 완료, 자동 연결에서 UIC 오류 동반 완료, 재연결에서 컨트롤러 부재를 판독했다. 처음 세 건은 링크 명령 각 1회, 부재는 0회였다. 네 경우 모두 매체 명령은 0회였다. 두 가지 경합 순서, 안내 시간 양끝, 다른 세대, 잘못된 선택 시각, 서로 모순되는 안내 기록, 불완전 응답과 재송신 차단을 확인했다. 호스트 데스크톱에서는 모의 빈 포트 조건으로 실제 Zenity 창·음소거 해제 상태의 소리 재생·채팅 전달용 시한부 신호를 확인했다. 원복 경로는 같은 커넥터의 SuperSpeed Download 도착 기록, 원본 AP 실물 파일 해시와 당시 원복 건강 기록을 대조했고, USB2·ACM·다른 Download 세대는 배제했다.

독립 검토는 차단 사항 0건, 검토 입력 SHA-256은 `3a978899f292f464a97c88b1e940e356f89b74a5c94e8dde75d4fd56dee97423`이다. 이전 승인표와 활성화 기록은 보존하고 같은 실행 디렉터리의 별도 활성화 기록으로 이번 규약과 소스를 고정했다. 호스트 검증과 활성화 검증을 통과했다. 비공개 시험 자료는 `workspace/private/analysis/s20plus-y2q-ufs-link-h0-20261129/dual-attach-preparation/`에 있다.

12월 2일 01:03:12 KST에 실행기가 같은 S20+·USB 포트·원복 Android 부팅과 Magisk 건강을 확인해 900초 입회 승인표를 발급했다. 만료는 01:18:12 KST다. 발급 시점에 승인 수락, 후보·원본 전송, UFS 요청은 각각 0회였다.

## 12월 2일 실기 결과와 원복

`run-1796140991612134877`은 `NO_PROOF_UFS_LINK_ORIGINAL_RETURNED`로 닫혔다. 후보 1회·원본 1회, UFS 요청 0회였다. 같은 물리 포트의 USB2 후보 연결과 UFS 링크를 관측한 결과는 다음과 같다.

| KST | 관측 |
| --- | --- |
| 01:13:57 | 후보 전송 완료. SuperSpeed Download 분리가 호스트 저널에 기록됐다. |
| 01:14:27 | 자식이 30초 재연결 안내 요청을 발행했다. 팝업·소리 시작, 채팅 알림, 입회자 완료 기록은 생성되지 않았다. |
| 후보 전송 후 180초 전체 | 원래 커넥터의 USB2 신규 열거·ACM 등록 기록 0건, 관측기 `not_seen`, 수신 0바이트. nonce 의도·송신 기록 없음. 이 부팅의 PID 1 도달 여부, HCE·PHY 상태와 UIC 링크 결과는 미확인이다. |
| 01:16:58 / 01:17:24 | 실행기가 원복용 Download 진입을 요청했고 채팅으로 전달했다. 실행기가 원래 SuperSpeed 포트의 물리 도착을 측정했다. |
| 01:17:37 / 01:18:25 | 원본 Magisk boot AP `1b33d098…` 전송 완료. 같은 기기·포트의 새 부팅에서 IYC2 부팅 완료, Magisk 30.7, UID 0, SELinux Enforcing 확인. |
| 01:18:34 | 원복 로그 `no_record`, 실행기 정상 종료 및 가드 해제. 후보 소비 기록 1건, 재실행 권한 없음. |

**재연결 안내 실패 원인.** 실기 당시 실행기 커밋 `8a0bbb0952`의 외부 실행 함수 `exclusive(run)`은 실험 전체 동안 티켓 디렉터리에 배타적 flock을 잡는다. 안내 함수가 같은 디렉터리를 별도로 열어 다시 배타 잠금을 요청하면서 멈췄다. 01:16:14의 호스트 관측에 같은 디렉터리의 보유자와 대기자가 동시에 기록됐다. 이 때문에 fallback 경로는 실물에서 시험되지 않았다. 이 충돌로 케이블 조작 전의 USB2 미열거 원인까지 설명할 수는 없다. 기존 호스트 시험은 안내와 선택 사이의 경합을 검사했지만 실제 외부 실행 잠금을 함께 잡지 않았다.

**호스트 수정.** 후보·원본·실기 영수증은 원래 바이트로 보존했다. 후속 호스트 코드에서는 이번 관측에 앞서 한 번만 발행되는 `acm-intent.json`을 읽기 전용으로 열어 선택과 안내의 잠금을 공유한다. 실행 티켓의 소유권 잠금은 그대로다. 별도 프로세스 대조에서 외부 실행 중 디렉터리 방식은 진입하지 못했고 관측 영수증 방식은 진입했다. 실제 외부 잠금을 잡은 상태로 자동·재연결 경합 양쪽과 ARM64 가상 ACM 네 경우를 재실행했다. 같은 조건에서 테스트용 Zenity 표시, 소리 재생과 6초 시한의 채팅 전달 신호도 확인했다. 수정된 잠금에 대한 독립 확인 검토는 PASS_GO였고 검토 입력 SHA-256은 `1827d0e41201327bb1f5dd18a1f5625060c3a81282311324af4cfc3a52710dd2`이다. 수정본의 실물 판독이나 신규 승인은 수행하지 않았다.

비공개 실기 원문은 `workspace/private/runs/s20plus-g986n-ufs-link-f1/run-1796140991612134877/` 및 짝이 되는 티켓에 있다. terminal SHA-256 접두사는 `b80699f3eca2`, final-health는 `7d4ff7ccb0e4`이다. 호스트 잠금 관측과 재현 기록은 같은 후보의 `dual-attach-preparation/`에 보존했다.

## 잠금 수정 후 새 후보 준비

12월 2일 01:18 원복으로 종료된 실행의 후보 소비 기록을 보존하고, 같은 레시피를 새 빌드 식별자로 다시 빌드했다. 새 boot AP의 SHA-256은 `7eb8ef7eda94c9d4dd6f63739cd15f77993ce53370d8019549f3505b53d3c35b`이고 원본 Magisk AP는 `1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2`다. 이전 후보와 새 후보의 커널 실행 코드(.text), 설정, 심볼 맵, UFS 처리 코드와 PID 1의 서비스 소스가 일치했다. 후보의 ARM64 PID 1 바이너리에는 새 식별자가 들어 있으며, 커널 인계 시험에서는 6종 DT 출력이 이전과 같고 잘못된 입력 DT를 거부했다. 승인표와 복구 경로는 직전 실행의 후보·원본 전송, 종결 결과, 새 원복 부팅에 연결했다.

실기 실행기가 티켓 디렉터리 잠금을 보유하는 조건에서 안내와 엔드포인트 선택은 먼저 발행된 ACM 관측 영수증의 잠금을 공유했다. 가상 USB2를 통해 새 후보의 PID 1에 74바이트 nonce 요청을 보냈다. 자동 연결과 안내 후 재연결 양쪽에서 정상 완료, 자동 연결에서 UIC 오류 동반 완료, 재연결에서 컨트롤러 부재를 각각 판독했다. 완료한 사례는 링크 명령 각 1회, 부재는 0회였고 네 사례 모두 매체 명령 0회였다. 별도 시험에서 다른 빌드, 세대 변경, 짧거나 실패한 쓰기와 재송신을 구분했다. 30초 미만에는 안내를 억제하고, 30초 이상 35초 미만의 적격 조건에서는 실제 테스트 창·음소거 해제 상태의 소리·시한이 있는 채팅 전달 신호를 확인했다.

USB 장치 파일을 가린 환경에서 직전 실기의 물리 Download 도착을 현 실행기의 검사에 통과시켰다. 지정된 SuperSpeed 포트와 원본 Magisk 파일 해시가 일치했다. USB2 경로·ACM 식별자·다른 Download 세대는 배제했다. 비공개 재현 자료는 `workspace/private/analysis/s20plus-y2q-ufs-replug-fix-h0-20261202/`에 보관했다.

독립 검토는 차단 사항 0건으로 PASS_GO였다. 최종 검토 입력 SHA-256은 `47ab3449ce42566614203c2d1de8be38fbcc092070ee478a234bc000ff374733`이다. 활성화 후 호스트 검증을 통과하고 12월 2일 01:25:24 KST에 900초 입회 승인표를 발급했다. 만료는 01:40:24 KST다. 기기·포트·부팅 ID는 01:18 원복 건강 기록과 같았고 Magisk 30.7, UID 0, SELinux Enforcing을 확인했다. 발급 시점에 새 후보의 승인 수락, 후보·원본 전송, UFS 요청은 각각 0회였다.

## 12월 2일 재연결 후 첫 UFS 상태 응답

새 후보 실기에서 RAM PID 1이 보낸 첫 인증된 UFS 상태는 **`busy, sent=0`**이었다. 30초 자동 연결 관측과 휴대폰 쪽 재연결을 한 부팅에서 구분했다. 수정한 잠금 경로를 통해 실제 안내가 표시됐고 같은 세대의 USB2 ACM에서 새 nonce가 일치했다.

| KST | 실기 기록 |
| --- | --- |
| 01:27:43.037 | 후보 boot 전송 완료. 첫 30초에 지정된 USB2 포트의 새 열거는 0건이었다. |
| 01:28:13.684 | 재연결 팝업·소리 시작 영수증이 발행됐다. 01:28:13.692에 채팅 전달자가 해당 실행의 안내를 선택했고 같은 채팅에 안내를 보냈다. |
| 01:28:22.289–22.479 | 지정된 USB2 포트에서 새 High-Speed 장치 열거 및 CDC ACM 등록이 순서대로 호스트 커널 저널에 나타났다. |
| 01:28:23.608–23.684 | 입회자 완료 확인 후, 빌드가 일치하는 준비 데이터 504바이트에서 `7bb`를 확인했다. 74바이트 요청 한 번에 111바이트 응답을 받았다. 실행기가 원시 프레임의 빌드·nonce와 열거 세대의 연속성을 검증했다. 연결 판정은 `confirmed-replug`였다. |
| 01:31:07 / 01:31:20 | 원래 SuperSpeed Download 도착을 확인하고 원본 Magisk AP 전송을 완료했다. |
| 01:32:10 | 같은 기기·포트의 새 부팅에서 IYC2 Android 부팅 완료, Magisk 30.7, UID 0, SELinux Enforcing을 확인했다. |

후보 코드에서 이 응답에 도달하려면 런타임 전원과 레귤레이터 3개·호스트 클록 8개 요청이 성공하고, HCI 버전이 허용값이며 HCE가 정확히 1이어야 한다. 이어서 인터럽트 활성화 레지스터, 전송·태스크 도어벨, 전송·태스크 목록 RUN/STOP 중 처음 읽은 0이 아닌 값에서 반환한다. 이번 형식은 해당 레지스터의 이름이나 값을 내보내지 않는다. HCS와 인터럽트 상태를 읽기 전이므로 응답의 0 필드로 Device Present, UIC 오류, 링크 성공·실패를 해석할 수 없다. 링크 기동 명령·매체 명령은 0회였다. [후보의 전원·버전 검사](../../workspace/public/src/mainline/s20plus_y2q_h0/ufs-link/kernel.h) · [busy 분기](../../workspace/public/src/mainline/s20plus_y2q_h0/ufs-link/link.h)

최종 판정은 `OBSERVED_UFS_BUSY_ORIGINAL_RETURNED`, 원복 로그는 `no_record`였다. 후보·원본 전송은 각각 1회였고 실행기 정상 종료, 가드 해제, 후보 소비를 확인했다. 실기 실행기 소스는 `55bdcf1c88`, 비공개 기록은 `workspace/private/runs/s20plus-g986n-ufs-link-f1/run-1796142323695200084/`와 대응 티켓이다. terminal SHA-256 접두사는 `4363554c25f7`이다.

## 첫 비영 busy 레지스터를 구분하는 호스트 후보

12월 2일 01:28의 실기 응답은 다섯 검사 중 하나가 비영임을 입증했다. 새 후보는 각 MMIO 읽기의 반환값을 지역 `u32`에 담는다. 그 값이 0이면 다음 검사로 가고, 비영이면 같은 값을 레지스터 이름과 함께 저장하고 즉시 반환한다. 이 경로에서 HCS·인터럽트 상태 읽기, UIC 인수·명령 쓰기, 두 번째 MMIO 샘플은 없다. `busy`일 때만 기존 응답 줄의 끝에 `busy=이름:8자리소문자hex`를 붙인다. 빌드·nonce 일치와 기존 상태 필드의 모순 검사를 통과해야 호스트가 이름과 부호 없는 32비트 값을 수락한다. 과거 후보의 상세 필드 없는 busy 응답은 원래 판독기로 해석한다.

| 순서 | HCI 오프셋 | 레지스터 | 각각 비영으로 설정한 가상 ACM 실측 |
| ---: | ---: | --- | --- |
| 1 | 0x24 | IE, 인터럽트 활성화 | `busy=IE:80000001` |
| 2 | 0x58 | UTRLDBR, 전송 요청 도어벨 | `busy=UTRLDBR:fedcba98` |
| 3 | 0x78 | UTMRLDBR, 태스크 관리 요청 도어벨 | `busy=UTMRLDBR:80000000` |
| 4 | 0x60 | UTRLRSR, 전송 요청 목록 RUN/STOP | `busy=UTRLRSR:00000001` |
| 5 | 0x80 | UTMRLRSR, 태스크 관리 요청 목록 RUN/STOP | `busy=UTMRLRSR:ffffffff` |

호스트 C 시험은 32개 마스크 전부에서 실제 읽기 순서를 검사했다. 비영 조합 31개는 첫 비영까지 정확히 한 번씩 읽고 MMIO 쓰기 0회·`sent=0`으로 반환했다. 전부 0인 대조군은 기존 후속 검사로 진행했다. ARM64 USB2 ACM에서는 새 AP에서 추출한 RAM PID 1과 새 nonce로 12개 사례를 시험했다. 단독 5개와 복합 2개의 busy 원본 응답을 다시 판독했다. 예를 들어 3·4·5번이 각각 `12345678`, `ffffffff`, `00000001`인 경우 보고된 값은 `UTMRLDBR:12345678` 하나였다. 일곱 busy 사례 모두 UIC 명령·매체 명령 0회였다. 정상 링크, UIC 오류 동반 링크, 컨트롤러 부재, 전원 준비 정지, 다른 빌드의 다섯 대조군도 기대 결과와 일치했다. 절단·중복, 잘못된 빌드·nonce, 미정의 레지스터, 0 값, 자릿수 오류, 상태 모순을 배제했다.

새 boot AP의 SHA-256은 `22e203df3ac3f0f52636f5dc44bcf41d9d345ce51f5910a3916663bc4f6e2aa5`다. 후보와 원본의 단일 boot 멤버·해시를 대조하고, AP 내부의 ARM64 Image·initramfs·PID 1을 빌드 산출물과 확인했다. 이전과 같은 커널 설정, 173개 initcall 순서, 여섯 인계 DT를 확인했고 잘못된 DT 대조군은 거부됐다. 가상 busy 값과 PCI 모델 주입 경로는 배포 Image에서 제외했다. 독립 검토는 이 H0 범위에서 PASS_GO였다. 실기 명령과 승인표 발급은 0회다.

[후보 빌더](../../workspace/public/src/mainline/s20plus_y2q_h0/build_ufs_busy_h0.py) · [실제 커널 변경](../../workspace/public/src/mainline/s20plus_y2q_h0/ufs-link/busy-report.patch) · [호스트 응답 판독기](../../workspace/public/src/mainline/s20plus_y2q_h0/ufs_busy_wire.py) · [회귀 시험](../../tests/test_s20plus_ufs_busy_h0.py). ARM64 재현에는 `verify_ufs_link_h0.py --busy-report`를 사용한다. 패키지와 원시 송수신·QEMU 추적은 비공개 `workspace/private/analysis/s20plus-y2q-ufs-busy-h0-20261202/`에 있다. qualification.json의 SHA-256은 `d288e3f1fa36d31db59c54c153bb36cc40b70255996e5faf53ada9b023f437b5`다.

## 첫 비영 레지스터 실기 입회 준비

실행기는 USB2 자동 연결을 30초 기다린다. 연결을 먼저 확보하면 재연결 안내를 생략한다. 같은 Type-C 커넥터의 두 포트가 모두 비어 있을 때만 전송 후 30초 이상 35초 미만에 팝업과 소리를 한 번 내고 채팅으로 알린다. 이 경로에서는 사용자의 재연결 확인 후에만 요청한다. 어느 쪽이든 같은 USB2 ACM 세대와 PID 1 준비 배너를 확인한 뒤 새 128비트 nonce를 넣은 74바이트 요청을 한 번 보낸다.

호스트에서 후보의 RAM PID 1과 실행기의 관측 자식을 연결해 busy 7건과 대조 4건을 검증했다. 단독 5건에서는 해당 이름과 전체 u32가 일치했고, 복합 2건에서는 검사 순서상 첫 비영 값만 나왔다. 모두 `sent=0`이었고 UIC 명령 기록은 비어 있었다. 이름 누락, 다른 nonce, 0 값, 잘린 응답, 중복 응답, 세대 변경은 증거로 채택되지 않았다. 자동 선택과 재연결 안내가 경합하는 두 순서도 검증했다. 데스크톱 시험에서 창의 표시, 소리 프로세스 실행, 6초 채팅 중계용 이벤트 발행을 확인했다.

직전 실기의 SuperSpeed Download 도착 기록, 원본 Magisk 단일 전송 영수증과 최종 건강 기록을 대조하고 현재 원본 AP의 SHA-256을 다시 계산했다. 같은 커넥터의 USB2 경로, ACM 식별자, 세대가 달라진 Download 세션은 호스트 검증에서 배제됐다. 이번 결과에서 busy 판독 성공은 어느 레지스터에서 명령 전 정지했는지를 뜻하며, 링크 기동 완료는 별도 결과로 기록한다.

독립 검토 PASS_GO 후 12월 2일 01:54:23 KST에 직전 01:32 원복과 같은 Magisk 부팅의 루트 건강을 확인해 900초 입회 승인표를 발급했다. 만료 시각은 02:09:23 KST다. 발급 시점에 후보 전송은 0회였다.

## 실기에서 확인한 UTRLRSR과 원복

12월 2일 첫 비영 레지스터는 네 번째 검사인 **UTRLRSR = 0x00000001**이었다. 새 빌드와 nonce가 일치한 133바이트 ACM 응답이 이를 직접 보고했다. 고정 검사 순서에 따라 앞선 IE, UTRLDBR, UTMRLDBR는 각 판독 시점에 0이었고 전송 요청 목록의 RUN 비트가 1이었다. 후보는 그 자리에서 반환해 다섯 번째 UTMRLRSR, HCS, 인터럽트 상태는 미측정이다. 링크 기동 명령은 `sent=0`이었고 실험 경로에서 저장매체 읽기·쓰기는 0회였다. 기존 링크 상태와 인계 전에 RUN을 설정한 주체는 미확인이다. [검사 순서와 조기 반환](../../workspace/public/src/mainline/s20plus_y2q_h0/ufs-link/busy-report.patch)

| KST | 실행 기록 |
| --- | --- |
| 01:56:42.112 | 후보 boot 1회 전송 완료. 지정 커넥터의 첫 30초에 USB2 신규 열거 0건. |
| 01:57:12.695 | 휴대폰 쪽 재연결 안내가 표시돼 채팅으로 전달했다. |
| 01:57:20.184–20.583 | 재연결 뒤 같은 USB2 포트에서 High-Speed 열거와 ACM 등록을 확인했다. |
| 01:57:22.418–22.502 | 입회자 완료 확인, 새 nonce 요청 74바이트 1회, 133바이트 응답 검증 완료. |
| 02:00:25 / 02:00:39 | 같은 커넥터의 SuperSpeed Download 도착 확인, 원본 Magisk boot 1회 전송 완료. |
| 02:01:25 / 02:01:33 | 같은 기기·포트의 새 IYC2 부팅에서 부팅 완료, Magisk 30.7, UID 0, SELinux Enforcing 확인 후 실행 종료. |

최종 판정은 `PROVED_UFS_BUSY_REGISTER_ORIGINAL_RETURNED`였다. 실행기는 ACM 준비 데이터에서도 GPIO 24 반환과 첫 flush 대기 완료·바깥 반환을 확인했다. 원복 로그는 `no_record`였다. 후보 소비와 가드 해제를 확인했다. 실행기 커밋은 `5fca6ecc02`, 비공개 기록은 `workspace/private/runs/s20plus-g986n-ufs-link-f1/run-1796144062275843826/`와 대응 티켓이며 종료 기록 SHA-256 접두사는 `6d03ef5415e5`다.

## 전송 목록 RUN 인계와 기존 링크 상태의 읽기 전용 관측

**IYC2 XBL에서 전송 요청 목록을 시작하는 경로를 확인했다.** 순정 `UFSDxe.efi`의 컨트롤러 0 주소 선택 함수(RVA `0x15e24`)가 반환한 베이스를 초기화 함수가 저장한다. 초기화의 공통 후반부는 전송·태스크 목록의 베이스 레지스터 네 개를 설정하고 HCS의 Device Present(bit 0)를 기다린다. 보조 호출 세 번이 성공하면 RVA `0x101d4`에서 `UTRLRSR`에 32비트 `1`을 쓰고 반환 경로로 간다. 이 구간에는 `UTMRLRSR` 쓰기가 없다. 별도의 전송 경로(RVA `0xf994`)는 `UTRLRSR`를 다시 읽고 0이면 오류 경로로 간다. 순정 Android 종료 시 HCE를 내릴 수 있어도 Download를 거치는 동안 부트 펌웨어가 RUN을 다시 세울 수 있다.

동일 EFI 바이트의 해당 구간을 합성 MMIO에서 재생했다. HCS=`0x10f`와 보조 호출 성공을 입력하면 마지막 쓰기는 UFSHCI 오프셋 `0x60`에 `1`이었다. HCS=`0x8`로 Device Present를 지우거나 세 호출 중 하나씩 실패시키면 RUN 쓰기가 없었다. 메모리 할당 결과와 보조 호출의 반환값을 제공한 부분 재생이다. 직전 실기의 `UTRLRSR=1`과 양립하는 설정 경로가 확인됐다. 그 부팅의 실제 작성자, 마지막 쓰기 시각, 이후 단계에서 값을 물려받거나 다시 설정한 과정은 미확인이다.

**S22+ 실측의 시점이 해석을 가른다.** ML054의 인계 표본은 HCE=1, HCS=`0x10f`, IS=`0x400`이었다. 이후 S22+는 그 완료 비트를 승인·해제하고 별도 준비 뒤 명령을 냈다. 명령 직전 HCS=`0x8`, 발행 후 IS=`0x404`, 명령 결과=0, 이후 HCS=`0xf`까지 이어져 해당 명령의 링크 완료를 판정할 수 있었다. ML047의 `0x4`도 명령을 보낸 뒤의 오류 표본이다. S20+의 모델에서는 ML054의 **인계 당시 HCS·IS 두 값만** 가져왔다. 두 목록의 RUN 값은 합성 입력이다. [ML054 실기](S22PLUS_MAINLINE_ML054_UFS_ROUTE_RUN_2026-11-27.md) · [ML047 실기](S22PLUS_MAINLINE_ML047_RUN_2026-11-11.md)

| S20+에서 새 nonce로 읽을 필드 | 판독할 수 있는 범위 |
| --- | --- |
| UTMRLRSR (0x80) | 태스크 관리 목록의 RUN bit 0과 전체 32비트 값. 미처리 요청 수나 I/O 진행 여부는 미측정이다. |
| HCS (0x30) | 읽은 순간의 Device Present, 전송·태스크 목록 준비, UIC 명령 준비, 호스트·장치 오류 표시와 전원 모드 변경 상태 코드. Device Present가 0이면 그 표본에서 컨트롤러가 존재를 표시하지 않았다는 의미다. |
| IS (0x20) | 읽을 때 남은 UIC 명령 완료, 링크 시작·손실, Hibern8 진입·이탈, UIC 오류 등 인터럽트 비트. ACK를 하지 않으므로 사건 순서·시각·원인과 현재 Active/Hibern8 여부는 미확인이다. |

세 레지스터는 순차로 읽는다. 예컨대 HCS=`0x10f`, IS=`0x400`은 장치 존재와 준비 비트 3개, 남은 UIC 완료 표시를 함께 설명한다. 새 링크 기동의 성공, 기어·레인 수, 매체 사용 가능 여부를 판정할 수는 없다. HCS=`0x8`, IS=0이면 해당 HCS 판독에서 UIC 명령 준비만 켜져 있었고 뒤따른 IS 판독은 0이었다. [Linux v6.18 UFSHCI 정의](https://github.com/torvalds/linux/blob/v6.18/include/ufs/ufshci.h)

**후보와 검증.** 새 AP의 SHA-256은 `5861e37b5f6e63f62bec52d455ca315a7ed8a6c2e8d6ce5d6fa4d7ad0242c367`이다. 기존 DT, initcall 순서, 고정 전원·클록 준비를 유지했다. HCE=1이고 IE·전송 도어벨·태스크 도어벨이 차례로 0일 때 UTRLRSR를 읽는다. 정확히 1이면 UTMRLRSR → HCS → IS를 각 1회 읽어 같은 빌드·nonce 응답에 담는다. 어느 조건에서든 `sent=0`이며 UIC 명령, RUN 변경, 인터럽트 해제, SCSI·블록 장치 접근 경로가 없다. 기존 실기 실행기는 이전 후보에 묶여 있다. [후보의 실제 읽기 코드](../../workspace/public/src/mainline/s20plus_y2q_h0/ufs-link/run-sample.h) · [ACM 판독기](../../workspace/public/src/mainline/s20plus_y2q_h0/ufs_run_sample_wire.py)

AP에서 꺼낸 RAM PID 1을 가상 480 Mbit/s ACM에 연결해 13건을 검증했다. 5개 전체 표본에서 0과 상위 비트를 포함한 u32가 일치했다. 다른 RUN 값·선행 조건·컨트롤러 부재 및 다른 빌드 대조군에서는 정지 위치와 표본 부재를 확인했다. 모든 사례에서 UIC·매체 명령 추적은 0건이었다. 실제 배포 Image에는 합성 읽기 경로가 없고, 6개 인계 DT 결과가 직전 후보와 일치했다. 독립 H0 검토는 PASS_GO였다. 실기 명령은 0회이며 S20+ 자체의 세 새 레지스터 값은 미측정이다. [가상 시험](../../workspace/public/src/mainline/s20plus_y2q_h0/verify_ufs_run_sample_h0.py)

펌웨어 부분 재생, AP 대조, VM 송수신과 추적은 비공개 `workspace/private/analysis/s20plus-y2q-ufs-run-sample-h0-20261202/`에 보존했다. `qualification.json` SHA-256은 `0ce0b36d8ab7823bc114e2063c58bb462be0902977a98074715ece28265615fb`다.

## RUN 유지 표본 실기 입회 준비

새 실행기는 직전 02:01 원복 부팅과 새 후보 AP `5861e37b…`에 묶었다. 후보 전송 후 자동 USB2 ACM 연결을 30초간 우선 관측한다. 원래 Type-C 커넥터의 USB2·SuperSpeed 경로가 모두 비어 있을 때만 30초 이상 35초 미만에 휴대폰 쪽 재연결 1회를 안내한다. 자동 연결과 입회자 확인을 거친 재연결 양쪽에서 같은 세대의 준비 배너를 확인한 뒤 새 128비트 nonce를 담은 요청을 한 번 보낸다.

호스트 시험은 후보 AP의 RAM PID 1, 가상 480 Mbit/s ACM과 실행기의 격리된 관측 자식을 연결했다. 13개 경로 사례에서 전체 표본·앞선 레지스터에서의 정지·컨트롤러 부재를 구분했다. 동일한 ML054 비교 입력을 자동 연결과 재연결 양쪽에서 모두 판독했다. 0과 상위 비트가 켜진 u32를 보존했고 다른 nonce, 잘린 응답, 중복, 세대 변경, sent=1 및 UTRLRSR 값이 달라진 표본을 기각했다. UIC·매체 명령은 0회였다. 전체 표본으로 승인할 수 있는 결과는 `PROVED_UFS_RUN_SAMPLE_ORIGINAL_RETURNED`다. IS에 남은 UIC 오류 비트는 응답 필드 `indications.uic_error_pending`에 기록하고 이번 명령 중 오류 필드는 미측정으로 둔다.

원래 SuperSpeed 포트의 직전 물리 Download 도착, 원본 Magisk 전송 1회, 새 Android 부팅 건강 기록과 현재 원본 boot AP 해시를 검증했다. USB2 포트, ACM 식별자, 세대가 바뀐 Download 기록은 거부했다. 데스크톱 시험은 팝업 창 표시와 소리 프로세스 시작 후 채팅 중계 이벤트가 발행됨을 확인했다. 비공개 시험 기록은 후보의 `physical-preparation/` 아래에 있다.

독립 검토 PASS_GO 후 02:01 원복과 같은 Magisk 부팅에서 루트 건강을 다시 확인했다. 12월 2일 02:54:32 KST 입회 승인표를 발급했고 만료 시각은 03:09:32 KST다. 발급 시점 후보 전송은 0회였다.

직전 시도는 S22+ 공통 규약 변경으로 승인 수락 전 중단됐다. 이전 티켓에는 수락 기록과 실행 디렉터리가 없으며 기기 전환·전송은 0회였다. S20+ 범위, 후보, 원복 파일은 동일하고 독립 검토된 새 활성화 파일을 따로 보존했다. 02:01 원복과 같은 부팅에서 UID 0과 Android 부팅 완료를 다시 확인해 12월 2일 02:56:58 KST 새 900초 승인표를 발급했다. 만료는 03:11:58 KST다. 새 승인표 발급 시점 후보 전송은 0회다.

## S20+ 실기의 RUN 유지 표본

12월 2일 02:59:14 KST에 RAM PID 1의 119바이트 응답에서 새 nonce와 후보 빌드가 일치했다. 응답은 `sample 0 00000001 00000000 0000010f 00000400`이었다. 후보는 RUN을 유지하고 UTMRLRSR, HCS, IS를 순서대로 한 번씩 읽었다.

| 필드 | 실측값 | 판독 |
| --- | --- | --- |
| UTRLRSR | `0x00000001` | 전송 요청 목록 RUN이 설정돼 있었다. 선행 검사에서 HCE=1, IE와 두 도어벨은 각각 0이었다. |
| UTMRLRSR | `0x00000000` | 태스크 관리 요청 목록 RUN은 꺼져 있었다. |
| HCS | `0x0000010f` | Device Present, 전송·태스크 목록 준비, UIC 명령 준비가 설정됐다. 호스트·장치 오류 표시는 0, 전원 모드 변경 상태 필드는 1이었다. |
| IS | `0x00000400` | 읽은 시점에 UIC 명령 완료 비트만 남아 있었다. UIC 오류·링크 손실·링크 시작 비트는 0이었다. |
| sent | `0` | 이번 후보의 UIC 명령 발행, UFSHCI 쓰기, 매체 읽기·쓰기는 모두 0회였다. |

두 기기의 인계 시점 HCE·HCS·IS는 일치했다. S20+에서도 컨트롤러가 장치 존재와 준비 상태를 표시한다는 실측을 얻었다. IS의 완료 비트를 남긴 명령의 종류·발행 주체·시각, 현재 UniPro Active/Hibern8, 기어·레인 수와 매체 I/O 가능 여부는 여전히 미확인이다. [S22+ ML054 실기](S22PLUS_MAINLINE_ML054_UFS_ROUTE_RUN_2026-11-27.md)

02:58:28.057 후보 전송 후 지정된 커넥터에서 30초간 새 USB2 열거가 없었다. 02:58:58.625에 재연결 안내가 표시됐다. 호스트 커널은 02:59:07.971에 USB2 열거, 02:59:08.366에 ACM 등록을 기록했다. 재연결 1회 완료 확인 뒤 74바이트 nonce 요청을 한 번 보내고 같은 USB2 세대에서 02:59:14.920에 응답을 검증했다. 모든 시각은 KST다.

03:01:55 원래 SuperSpeed Download 도착을 확인했고 03:02:08 원본 Magisk boot 전송이 끝났다. 첫 복귀 부팅 식별자를 저장한 뒤 최초 실행기가 최종 건강 기록 전 `B0F1Error`로 중단됐다. 세부 원인은 기록되지 않았다. 같은 실행의 원복 전송 완료 영수증을 확인하고 건강 확인만 재개했다. 03:03:29 최초 복귀 식별자와 같은 부팅에서 Android 부팅 완료, Magisk 30.7, UID 0, SELinux Enforcing을 확인했고 03:03:29 종료됐다. 후보와 원본 전송은 각각 1회, USB nonce 요청도 1회였다. 복귀 로그 증거는 `observation_gap`으로 남았다. 실시간 ACM 표본과 원복 건강 기록은 각각 검증됐다.

최종 판정은 `PROVED_UFS_RUN_SAMPLE_ORIGINAL_RETURNED`다. 실행기 커밋은 `b9d77516db`, 비공개 원본 기록은 `workspace/private/runs/s20plus-g986n-ufs-link-f1/run-1796147817574069838/`와 대응 티켓이다. 종료 기록 SHA-256 접두사는 `47f92a444e06`다. 후보 소비와 가드 해제를 확인했다.

## 기존 링크를 유지하는 다음 관측

**다음 실험으로 UIC 명령을 보내지 않는 100ms 이중 표본을 선택했다.** 같은 USB2 ACM 요청에서 UTRLRSR, HCS, IS, 자동 Hibern8 유휴 타이머(AHIT)를 각각 두 번 읽는다. 후보 설계는 직전 표본의 HCE·IE·두 도어벨·RUN 조건을 입구에서 확인하고 RUN 변경, 인터럽트 ACK, Hibern8 진입·이탈, 링크 재기동과 저장매체 접근을 모두 제외한다. 판독의 목적은 타이머 설정과 두 판독 사이 새로 표시된 이벤트다. RUN이 달라지거나 기존 IS 비트가 사라지면 두 표본을 같은 조건의 연속 기록으로 해석하지 않는다. 두 표본이 같으면 상태를 미확인으로 종결하며 이 판독만 반복하지 않는다.

직전 S20+ 원본 119바이트를 다시 판독했다. S22+ ML054와 일치하는 값은 명령 전의 HCE=1, HCS=`0x10f`, IS=`0x400`이다. ML054는 이후 HCE 정지와 기존 완료 ACK, PCS 준비, 로컬 명령 6개, 새 DME_LINK_STARTUP을 거쳐 명령 결과와 Device Present를 관측했다. 이 후반부는 기존 링크를 보존하는 실험에 적용하지 않는다. ML054는 기어·레인 협상 결과를 보고하지 않았다. [S22+ ML054](S22PLUS_MAINLINE_ML054_UFS_ROUTE_RUN_2026-11-27.md)

| 호스트에서 검증한 판독 | 가능한 결론 | 남는 불확실성 |
| --- | --- | --- |
| 두 표본의 IS가 `0x400 → 0x440` | Hibern8 진입 표시가 새로 섰다. | 두 번째 판독 순간의 링크 상태와 전체 전이 횟수 |
| IS가 `0x400 → 0x460` | 진입·이탈 표시가 모두 새로 섰다. | 전이 순서와 최종 상태 |
| HCS·IS·RUN·AHIT가 동일 | 두 번 읽은 값이 일치했다. AHIT는 설정값이다. | Active/Hibern8, 기어, 사용 중인 레인 수 |
| 별도 로컬 DME_GET 대조 | 성공한 질의 시점의 TX0 FSM, PA 전원 모드, 방향별 기어·active lane 수를 보고할 수 있다. | 요청 전 상태와 조회 중 링크 무변화. TX0 FSM=1은 해당 TX lane의 Hibern8 표시이며, 다른 값 전체를 Active로 해석하지 않는다. |

IYC2 `ufs_qcom_hce_enable_notify`는 로컬 TX lane 0의 속성 `0x41`(인자 `0x00410000`)을 읽어 1과 비교한다. `ufshcd_send_uic_cmd`는 앞서 `ufshcd_hold` 및 `ufshcd_hibern8_hold`를 호출한다. 후자의 기계어에는 작업 큐 등록과 대기가 있고, 이탈 작업에는 `ufshcd_uic_hibern8_exit` 호출이 있다. 따라서 순정 조회 경로만으로 조회 전 Hibern8 보존을 보증할 수 없다. 순정 Android의 G1·2레인 캐시, PHY의 HS 기어 capability, 보정 테이블과 PCS Ready로 현재 협상값을 대체할 수도 없다. 확인한 SM8250 소스와 IYC2 기계어에서 이 값들을 모두 알려 주는 검증된 상시 읽기 전용 MMIO 경로는 찾지 못했다. [Qualcomm의 TX FSM 판독](https://android.googlesource.com/kernel/common/%2B/0d7ca657df77a3d97698d6ec392894362d2ad334/drivers/ufs/host/ufs-qcom.c) · [SM8250 QMP v4 레지스터 정의](https://github.com/LineageOS/android_kernel_samsung_sm8250/blob/lineage-22.2/drivers/phy/qualcomm/phy-qcom-ufs-qmp-v4.h)

**H0 결과.** 기존 AP에서 추출한 RAM PID 1과 시험 전용 ARM64 커널을 사용해 가상 USB2 ACM에서 15건을 검증했다. 수동 관측 5건에서 모의 레지스터 쓰기는 0건이었다. 숨겨진 FSM·기어·레인이 다른 두 입력은 동일한 수동 표본을 냈다. 별도 모의 mailbox에서 로컬 GET 7회(TX0 FSM, PA_PWRMODE, TXGEAR, RXGEAR, ACTIVETXDATALANES, ACTIVERXDATALANES, TX0 FSM)를 사용한 경우 비대칭 TX/RX 값과 앞뒤 FSM 차이를 보존했다. 매번 이전 완료 비트 ACK와 0 확인 뒤 새 완료와 성공 결과를 요구했다. AHIT 활성, 기존 오류, ACK 뒤 남은 완료, 새 완료 시간 초과, 실패 결과, 새 오류 및 외부 RUN 변경에서는 중단했다. 성공 모델은 RUN을 쓰지 않았지만 UIC 인자·명령 쓰기와 IS ACK를 사용했다. 이 경로는 실물 무변화 조건을 검증하지 못해 선택한 실기 설계에서 제외했다. 인터럽트 ACK 없이 기존 `0x400`을 재사용해 속성값을 인정하는 경로도 없다.

QEMU 10.2.1 기본 UFS 컨트롤러에 로컬 GET을 별도로 한 번 보냈을 때 IS=`0x400`, 결과 코드=1, RUN=1이었다. 따라서 기본 모델에서는 해당 GET 데이터가 유효하지 않다. 세 성공 사례는 값을 명시적으로 넣은 가상 mailbox의 결과다. 전체 시험에서 매체 명령과 실기 명령은 0회였다. 새 실기 AP나 입회 승인표는 발급하지 않았다. 독립 H0 검토 PASS_GO. 비공개 자료는 `workspace/private/analysis/s20plus-y2q-ufs-link-state-h0-20261202/`, qualification SHA-256은 `41b328e0d490ed379e491dd2213a41a50271eb055f0ab34c3abc7ad0a8d70f91`이다. [시험 코드](../../workspace/public/src/mainline/s20plus_y2q_h0/verify_ufs_link_state_h0.py) · [가상 mailbox](../../workspace/public/src/mainline/s20plus_y2q_h0/ufs-link/vm-local-mib.h) · [QEMU UFS 명령 처리](https://github.com/qemu/qemu/blob/v10.2.1/hw/ufs/ufs.c)

## Hibern8 이중 표본 후보의 호스트 검증

새 S20+ boot AP의 SHA-256은 `f09ca9b1ab024babcf924ed8e1f1f58c589d08279d63146375164c3dd890b712`이다. 직전 실기와 같은 DT, 커널 설정, initcall 순서, 전원·클록 준비를 사용한다. HCE=1, IE=0과 두 도어벨=0을 확인한다. 첫 UTRLRSR 판독값이 정확히 1이면 그 값을 첫 표본에 보관하고 HCS, IS, AHIT를 차례로 한 번 읽는다. 100ms 대기 후 UTRLRSR, HCS, IS, AHIT를 한 번씩 다시 읽는다. 선행 조건이 충족되지 않으면 정지 사유를 반환한다. 이 경로의 UFSHCI 쓰기, UIC 명령, 인터럽트 ACK와 매체 읽기·쓰기는 모두 0회다. [커널 판독 코드](../../workspace/public/src/mainline/s20plus_y2q_h0/ufs-link/h8-window.h)

새 빌드의 RAM PID 1은 같은 USB2 ACM에서 74바이트 요청의 nonce를 받아 두 표본을 한 응답에 담는다. 온전한 응답은 150바이트이며 각 레지스터는 32비트 원시값으로 보존된다. 호스트는 빌드와 nonce를 확인한 뒤, RUN이 계속 1로 관측되고 첫 IS에서 켜져 있던 비트가 둘째 IS에서 사라지지 않은 경우에만 `둘째 IS & ~첫 IS`의 진입(0x40)·이탈(0x20)을 판독한다. 비교가 끊기면 두 원본 표본을 반환하고 진입·이탈 판정은 각각 미정으로 남긴다. [호스트 판독기](../../workspace/public/src/mainline/s20plus_y2q_h0/ufs_h8_window_wire.py)

| 첫 IS → 둘째 IS (가상 입력) | 새로 표시된 Hibern8 이벤트 |
| --- | --- |
| 0x400 → 0x440 / 0x400 → 0x420 | 각각 진입만 / 이탈만 |
| 0x400 → 0x460 | 진입과 이탈 모두. 발생 순서는 미측정 |
| 0x440 → 0x440 / 0x440 → 0x460 | 각각 새 표시 없음 / 이탈만 |
| 0x400 → 0x040 또는 둘째 RUN=0 | 비교 불가. 원시값 보존 |

배포 AP에서 꺼낸 ARM64 RAM PID 1과 동일 판독 코드로 가상 480 Mbit/s ACM 18건을 검증했다. 완전한 창 9건에서 첫 AHIT 판독과 둘째 RUN 판독 사이 가상 커널 경과 시간은 102.980–103.455ms였다. 배포 커널은 100–101ms 범위로 대기를 요청하며 실제 간격은 스케줄링에 따라 늘어날 수 있다. ACM 응답에는 두 표본이 들어있고 실측 경과 시간은 가상 커널에서만 별도로 기록했다. 나머지 9건은 정지 또는 잘못된 빌드로 완전한 창이 없었다. 전체 사례에서 UIC·매체 명령 추적은 0건이었다. 재요청에 대한 중복 응답은 없었다. 호스트에서는 진입·이탈 두 비트의 전후 16개 조합과 절단·중복·다른 nonce도 검사했다. 새 표시가 없어도 사이에 실제 전이가 없었다거나 현재 Active/Hibern8라고 확정할 수 없다. [가상 검증](../../workspace/public/src/mainline/s20plus_y2q_h0/verify_ufs_h8_window_h0.py) · [판독 회귀 시험](../../tests/test_s20plus_ufs_h8_window_h0.py)

후보와 원본 AP의 단일 boot 멤버·해시, 패키지 내부 Image·initramfs·PID 1을 대조했다. 인계 DT 6개는 이전 후보와 일치했고 손상된 DT는 거부됐다. 독립 H0 검토 PASS_GO. 실기 명령·승인표 발급은 0회다. 비공개 산출물은 `workspace/private/analysis/s20plus-y2q-ufs-h8-window-h0-20261202/`에 있으며 `qualification.json` SHA-256은 `0e80ad2873a048f30931e6d8075da4f23a952288c596ae04b41edd738ca9519b`이다.

## Hibern8 이중 표본 실기 입회 준비

실행기는 직전 실기의 원본 Magisk 복원·최종 루트 건강 기록과 이중 표본 AP `f09ca9b1…`에 묶였다. 자동 USB2 ACM을 먼저 30초 기다린다. 양쪽 경로가 모두 비었을 때만 30초 이상 35초 미만에 휴대폰 쪽 재연결 안내를 한 번 내고, 팝업·소리와 같은 채팅의 안내를 연동한다. 자동 선택과 재연결 확인은 상호 배타적이다. 같은 USB2 세대에서 빌드가 일치하는 준비 배너를 받고 새 128비트 nonce를 담은 74바이트 요청을 한 번 보낸다.

호스트 시험에서는 후보 AP의 RAM PID 1과 실행기의 격리된 관측 자식을 연결했다. 전체 150바이트 응답에서 UTRLRSR·HCS·IS·AHIT 두 세트가 순서대로 보존됐으며, 새 진입·이탈 비트를 독립적으로 구분했다. 둘째 RUN이 달라지거나 이전 IS 비트가 하나라도 소실된 경우는 두 원시 표본을 보존하고 진입·이탈을 모두 미정으로 둔다. 재연결과 자동 선택 양쪽에서 이 두 보류 사유를 검증했다. 비교가 가능한 창은 `PROVED_UFS_H8_WINDOW_ORIGINAL_RETURNED`, 보류된 창은 `OBSERVED_UFS_H8_WINDOW_INCOMPARABLE_ORIGINAL_RETURNED`로 구분한다. 새 비트가 0개인 비교 가능한 창도 유효한 관측이다.

직전 SuperSpeed Download 물리 도착과 원본 boot 단일 전송 영수증, 현재 원본 AP의 해시와 최종 건강 기록을 대조했다. USB2 경로·ACM 식별자·세대 변경은 원복 대상으로 기각했다. 관측 결과에 관계없이 동일 소유자의 원본 복원과 새 Android 건강 확인 경로를 사용한다. 검증 원본은 후보의 비공개 `physical-preparation/`에 보관했다.

독립 검토 PASS_GO 후 03:03 원복과 같은 Magisk 부팅에서 루트 건강을 다시 확인했다. 12월 2일 03:23:23 KST 입회 승인표를 발급했고 만료 시각은 03:38:23 KST다. 발급 시점 후보 전송은 0회였다.

## S20+ 실기 Hibern8 이중 표본

12월 2일 03:30:41 KST에 새 nonce와 빌드가 일치하는 150바이트 응답을 받았다. RAM PID 1이 보낸 두 표본은 다음과 같다.

| 레지스터 | 첫 표본 | 둘째 표본 |
| --- | --- | --- |
| UTRLRSR | `0x00000001` | `0x00000001` |
| HCS | `0x0000010f` | `0x0000010f` |
| IS | `0x00000400` | `0x00000400` |
| AHIT | `0x00000000` | `0x00000000` |

둘째 RUN도 1이고 첫 IS에서 사라진 비트는 0개였다. 새로 표시된 Hibern8 진입·이탈 비트는 각각 0이었다. 두 판독에서 장치 존재와 준비 비트 세 개, 이전 UIC 완료 표시가 유지됐고 자동 Hibern8 유휴 타이머 설정은 0이었다. 후보는 100ms 대기를 요청하며 실기 응답에는 실제 경과 시간이 포함되지 않는다. 이 결과만으로 구간 내 전이 횟수 또는 현재 Active/Hibern8 상태, 기어·레인 수를 확정할 수 없다. 실험 경로의 UIC 명령(`sent=0`), UFSHCI 쓰기·인터럽트 ACK, 매체 접근은 모두 0회였다.

후보 boot 전송 완료는 03:30:00.575였다. 원래 커넥터의 첫 30초 동안 신규 USB2 열거는 없었다. 실행기가 03:30:31.160에 재연결 안내를 표시했고 채팅으로 전달했다. 휴대폰 쪽 1회 재연결 뒤 03:30:39.619 USB2 열거와 03:30:39.809 ACM 등록을 확인했다. 입회자가 03:30:41.483에 완료를 확인했고 호스트는 74바이트 요청 한 번에 같은 세대에서 03:30:41.634 응답을 검증했다. 모든 시각은 KST다.

03:33:35에 같은 커넥터의 SuperSpeed Download 도착을 확인하고 03:33:48에 원본 Magisk 전송을 마쳤다. 03:34:37 최초 복귀 식별자와 같은 새 부팅에서 IYC2 Android 부팅 완료, Magisk 30.7, UID 0, SELinux Enforcing을 확인했다. 후보·원본 전송은 각각 1회였고 실행기는 03:34:44 정상 종료했다. 최종 판정은 `PROVED_UFS_H8_WINDOW_ORIGINAL_RETURNED`, 복귀 로그는 `no_record`였다. 후보 소비와 가드 해제를 확인했다. 실행기 커밋은 `b909a781f4`, 비공개 원본 기록은 `workspace/private/runs/s20plus-g986n-ufs-link-f1/run-1796149402248346276/`와 대응 티켓이며 종료 기록 SHA-256 접두사는 `3a3dd285d529`다.

## 수동 관측 종료와 로컬 DME_GET 후보

수동 관측은 03:34에 원복을 마친 이중 표본 실기로 종료했다. 추가 수동 반복은 수행하지 않았다. 새 후보는 같은 DT와 전원·클록 준비를 사용하는 별도 boot AP이며 SHA-256은 `476e18529640651066ac7265c5cd7e84189b996d3546affc3e1c0cdce351e70f`다.

**측정 범위.** RAM PID 1이 같은 빌드의 새 nonce 요청을 받으면 최대 일곱 번의 로컬 `DME_GET`(0x01)을 발행한다. 순서는 TX lane 0 FSM, PA_PWRMODE, TXGEAR, RXGEAR, ACTIVETXDATALANES, ACTIVERXDATALANES, TX lane 0 FSM이다. 일곱 값이 모두 성공한 경우에만 원래 IS와 일곱 u32를 149바이트 ACM 응답에 담는다. 중간 실패는 사유와 발행 수를 반환하고 부분 속성값은 채택하지 않는다. 전송 목록 RUN은 1, 태스크 목록 RUN은 0이어야 한다. HCE=1, IE·두 도어벨·AHIT=0, HCS=`0x10f`도 확인한다. 매 명령 직전·완료 후 조건을 확인하고 달라지면 중단한다. RUN/HCE/PHY 설정, 링크 기동·Hibern8 전환 명령, DME_SET·PEER_GET, SCSI·QUERY·매체 명령은 사용하지 않는다. [후보 커널 코드](../../workspace/public/src/mainline/s20plus_y2q_h0/ufs-link/local-get.h) · [ACM 판독기](../../workspace/public/src/mainline/s20plus_y2q_h0/ufs_local_get_wire.py)

**완료 식별.** 기존 IS를 기록하고 발행 준비 중 다시 읽어 정확히 `0x400`이면 해당 비트만 W1C로 ACK한다. IS가 0이 된 것을 확인하고 인자를 쓴 뒤 발행 직전에 0을 다시 읽는다. 발행 후 새 IS가 정확히 `0x400`이고 결과 하위 바이트가 0일 때만 반환값을 수집한다. 다른 IS 비트는 지우지 않는다. 마감, 오류, 준비 조건 변화에는 재발행하지 않으며 마지막 성공 완료 비트도 정리 목적으로 따로 지우지 않는다.

| 호스트 시험 | 결과 |
| --- | --- |
| 초기 `0x400` 고착 / 인자 쓰기 뒤 발행 전 재등장 | 각각 발행 0회, 속성값 없음 |
| 비대칭 협상값을 넣은 모의 mailbox | 7회 성공. TX/RX 기어 4/3과 TX/RX 사용 레인 1/2를 순서대로 판독 |
| 조회 중 Hibern8 이탈 표시 / 외부 RUN 변경 | 첫 명령 뒤 각각 IS=`0x420` / 준비 조건 변화로 중단. RUN 복구 쓰기·재시도 0회 |
| 마지막 GET 실패 | 발행 7회, 속성 묶음 미채택 |
| QEMU 10.2.1 기본 UFS mailbox | 가상 인계 조건만 제공하고 명령은 기본 PCI UFS 모델에 전달했다. 첫 실제 GET에서 새 `0x400`과 결과 1을 받아 중단했다. 매체 명령 추적 0건 |

**조회 영향.** TX0 FSM 두 표본은 각각 첫 GET과 마지막 GET이 반환한 값이다. 첫 응답 자체가 이미 조회 이후다. 모의 하드웨어에 Hibern8(1)을 주고 첫 GET이 값을 읽기 전에 TX를 깨우도록 하면 두 응답 모두 4였다. 별도로 1→4인 경우는 두 표본 차이를 보존했고, 이탈 표시가 완료와 함께 선 경우에는 결과 전체를 보류했다. 첫 조회 전 상태와 직접적인 인과관계는 한 번의 ACM 응답으로 복원할 수 없다. IYC2 순정 드라이버의 조회 경로에는 `ufshcd_hibern8_hold`와 이탈 작업이 있지만 이 후보는 순정 드라이버를 호출하지 않는다. S20+ 하드웨어가 GET에 어떻게 반응하는지는 미확인이다.

가상 USB2 ACM 시험 21건에서 배포 AP로부터 추출한 ARM64 PID 1을 사용해 다른 빌드, 절단·중복·다른 nonce, 재요청, 준비 중단, 지연 완료, 기존 완료 고착 및 명령 실패를 확인했다. 양성 결과는 모의 mailbox 입력이고, 기본 QEMU 모델도 실물 기어·레인 값을 제공하지 않았다. 후보의 ARM64 Image·initramfs·PID 1과 boot 단일 멤버, 원본 Magisk 해시, 기존 initcall 순서·커널 설정 및 인계 DT 6개를 검증했고 잘못된 DT는 거부됐다. 빌드 공간 제약으로 중간 패키징 실패 후 동일 커널에서 원래 패키저와 해시 검사를 재실행했다. 소스 중 동일한 디렉터리는 기존 호스트 소스와 대조해 재사용했다. 독립 H0 검토는 차단 사항 없이 PASS_GO였고 기존 수동 실행기의 호스트 회귀 시험도 통과했다. 실기 명령·승인표 발급은 0회다. [호스트 시험](../../workspace/public/src/mainline/s20plus_y2q_h0/verify_ufs_local_get_h0.py) · [QEMU 기본 UIC 처리](https://github.com/qemu/qemu/blob/v10.2.1/hw/ufs/ufs.c)

비공개 패키지, 원본 송수신, 쓰기 추적, 역어셈블과 검증 기록은 `workspace/private/analysis/s20plus-y2q-ufs-local-get-h0-20261202/`에 보존했다. qualification SHA-256은 `15a0d7f64da84ddb61ca6200c3a155e65f8319c283df6ed2ae02cdb0e61c834f`다.

## 로컬 GET 7회 한정 실기 입회 준비

이번 AP `476e1852…` 한 개에 한해 같은 빌드의 새 nonce 요청 한 번으로 정해진 순서의 로컬 DME_GET을 최대 일곱 번 발행할 수 있도록 공통 규약과 S20+ 규약에 반영했다. 허용된 컨트롤러 쓰기는 고립된 UIC 완료 비트의 조건부 ACK, 고정 인자 세 개와 로컬 GET opcode뿐이다. RUN·링크를 변경하는 명령과 매체 접근은 범위에서 제외했다. 시작 조건, 명령별 IS=0 확인, 실패 시 즉시 중단과 재발행 금지는 후보에 묶였다.

실행기는 자동 선택 또는 입회자가 확인한 휴대폰 쪽 재연결 1회를 통해 연결된 USB2 ACM에서 같은 세대의 PID 1 준비 배너를 확인한다. 74바이트 요청 뒤 빌드와 nonce가 모두 일치하는 149바이트 성공 응답에 한해 초기 IS와 일곱 결과를 반환한다. ACM에는 조회 시점의 TX0 FSM 두 값, PA 전원 모드, TX/RX 기어 및 TX/RX 사용 레인 수가 담긴다. 중단 보고는 사유와 발행 수, 해당되는 IS·결과를 보존하고 부분 속성값은 채택하지 않는다. 첫 GET이 TX를 깨우는 경우도 있어 조회 전 상태나 링크 무변화를 입증하지 않는다.

후보의 ARM64 PID 1과 실행기의 격리된 관측 자식을 연결한 시험에서는 기존 완료 ACK 뒤 고착, 발행 직전 재등장, 새 완료 시간 초과, 실패 결과, Hibern8 이탈 표시, RUN 상실과 일곱 번째 GET 실패를 구분했다. 기본 QEMU UFS 모델은 초기 IS=0에서 첫 GET에 새 IS=0x400과 결과 코드 1을 반환했다. 성공 속성값은 모의 mailbox 입력이었다. 데스크톱 시험에서 재연결 팝업·소리와 채팅 중계 이벤트를 확인했다. 원복 경로는 직전 실기의 SuperSpeed Download 도착, 원본 Magisk 전송 1회, 최종 루트 건강과 현재 원본 AP 해시로 검증했다. USB2 경로, ACM 식별자, 다른 세대의 Download 기록은 배제했다. 비공개 자료는 후보의 `physical-preparation/`에 보존했다.

독립 검토 PASS_GO 후 03:34 원복과 같은 Magisk 부팅에서 루트 건강을 다시 확인했다. 12월 2일 04:12:40 KST 입회 승인표를 발급했고 만료 시각은 04:27:40 KST다. 발급 시점 후보 전송은 0회였다.

04:27:40 KST에 첫 승인표가 실행 전에 만료됐다. 승인 수락, 재부팅과 전송은 모두 0회였다. 이후 공통 규약에 추가된 S22+ 조항과 별도 활성화 파일을 독립 검토해 동일 S20+ 범위를 확인했다. 같은 03:34 원복 부팅의 UID 0 및 Android 부팅 완료를 재확인하고 04:56:01 KST에 새 승인표를 발급했다. 만료는 05:11:01 KST다. 새 승인표 발급 시점 후보 전송은 0회다.

## S20+ 실기 로컬 DME_GET

12월 2일 05:11:01 KST에 두 번째 승인표가 수락이나 전송 없이 만료됐다. 03:34 원복과 같은 Magisk 부팅을 확인한 뒤 05:22:08에 발급한 새 입회 승인표로 실행했다. 05:23:41에 후보 boot 전송이 완료됐다. 첫 30초 동안 자동 연결은 관측되지 않았다. 05:24:12에 팝업·소리와 채팅으로 재연결을 안내했고, 휴대폰 쪽 1회 재연결 뒤 USB2 ACM에서 05:24:21에 새 nonce를 실은 74바이트 요청과 일치하는 149바이트 응답을 확인했다.

| 조회 항목 | 실기 응답 |
| --- | --- |
| 초기 IS | `0x400` |
| TX lane 0 FSM, 첫 번째와 마지막 조회 | `0x5`, `0x5` |
| PA_PWRMODE | `0x11` |
| TX / RX 기어 | 3 / 3 |
| TX / RX 사용 레인 | 1 / 2 |

성공 응답은 일곱 로컬 GET 각각에서 발행 직전 IS=0, 발행 후 새 완료 비트 0x400, 결과 코드 0을 확인한 경우에만 생성된다. 기존 완료 비트는 첫 발행 전에 ACK했다. 두 FSM 조회 시점 모두 Hibern8 표시값 1과 달랐다. 첫 조회 전 상태나 조회 도중의 전이 여부는 이 응답으로 판별할 수 없다. 후보는 RUN 변경·링크 기동·저장매체 명령 없이 속성을 읽었다. 같은 부팅의 ACM 배너에서 GPIO 24 반환, 첫 flush 대기 완료와 바깥 반환도 확인했다. 원복 후 Samsung 로그 판독은 `no_record`였다.

05:27:04에 같은 커넥터의 SuperSpeed Download 도착을 확인했고 05:27:19에 원본 Magisk boot 전송을 완료했다. 05:28:07 새 Android 부팅에서 부팅 완료, Magisk 30.7, UID 0, SELinux Enforcing을 확인했다. 후보와 원본 전송은 각각 1회다. 05:28:14에 `PROVED_UFS_LOCAL_GET_ATTRIBUTES_ORIGINAL_RETURNED`로 종료했고 가드가 해제됐다. 실행기 커밋은 `410f2fd53c`, 비공개 기록은 `workspace/private/runs/s20plus-g986n-ufs-link-f1/run-1796156527024797989/` 및 대응 티켓, 종료 기록 SHA-256 접두사는 `33eb94d6`이다.

## 기존 RUN을 유지한 NOP 호스트 대조

| 근거 | 관측 시점 | TX / RX 기어 | TX / RX 사용 레인 |
| --- | --- | --- | --- |
| IYC2 순정 Android D0 | 순정 드라이버가 보관한 전원 모드 캐시. FAST/FAST, Rate A | 1 / 1 | 2 / 2 |
| S20+ 05:24 실기 | 인계 후 로컬 GET 시점. PA_PWRMODE 0x11, HS rate는 조회하지 않음 | 3 / 3 | 1 / 2 |
| S22+ ML054 · ML057 | ML054는 새 링크 기동, ML057은 자체 목록에서 NOP OUT/IN 확인 | 이 두 결과로 판정 불가 | 이 두 결과로 판정 불가 |
| S22+ ML066 | 전체 드라이버 인계 후의 전원 모드. FAST/FAST, Rate B | 4 / 4 | 2 / 2 |

세 전원 모드 표본의 부팅 경로와 관측 시점이 다르다. S20+의 TX 1레인 원인, TX lane 1의 물리 상태, 링크 전송률은 미확인이다. [ML054](S22PLUS_MAINLINE_ML054_UFS_ROUTE_RUN_2026-11-27.md) · [ML057](S22PLUS_MAINLINE_ML057_UFS_STORAGE_READ_RUN_2026-11-28.md) · [ML066](S22PLUS_MAINLINE_ML066_UFS_UPSTREAM_HANDOVER_PASS_2026-11-29.md)

**DMA 인계.** IYC2 `UFSDxe.efi`(SHA-256 접두사 `09f330bf`)의 0x10034–0x100a4 구간은 0x1400바이트를 런타임 할당하고 주소를 1 KiB 경계로 맞춰 전송·태스크 목록 주소를 설정한다. 0x101c8–0x101d4 경로는 전송 목록 RUN을 켠다. 이것은 가능한 순정 생성 경로이며, 05:24의 목록을 실제로 남긴 호출자는 미확인이다. 인계 DT 6개에는 UFS SMMU 스트림 두 개가 있지만 목록 소유권과 수명을 넘기는 UFS `memory-region`은 없다. 도어벨이 0이어도 실행 중인 목록의 DMA 주소만으로 현재 커널이 쓸 수 있는 RAM 슬롯을 확정할 수 없다. ML057은 정지한 목록을 확인한 후 자체 coherent DMA 목록을 설치하고 RUN을 켰다. 미완료 요청에 대비한 종료 경로도 RUN 정지와 호스트 리셋을 포함한다. [S22+ 전송 목록 구현](../../workspace/public/src/mainline/s22plus_ufs_link_h0/ufs_storage.c) · [Linux DMA 주소와 매핑 수명](https://docs.kernel.org/core-api/dma-api-howto.html)

**H0 후보.** 보드용 ARM64 AP 해시 접두사는 `144c9e7e`다. 보드 진입점은 소유한 슬롯이 없으므로 RUN 등 사전 조건을 읽은 뒤 도어벨 발행 전에 종료한다. VM 전용 시험 코드는 빈 QEMU UFS 컨트롤러에서 자기 RAM에 coherent 슬롯을 준비하고 링크와 목록을 먼저 시작한다. 이후 시험 대상 코드는 RUN·목록 주소·링크 설정을 쓰지 않고 태그 0, 데이터 길이 0, PRDT 0인 NOP 하나만 발행한다. 도어벨 해제 후 DMA 읽기 배리어, 새 OCS 0과 NOP IN 헤더를 확인한다. 시간 초과 때는 재발행하거나 슬롯을 재사용하지 않는다. VM에는 LU나 디스크 이미지를 연결하지 않았다. [NOP 구현](../../workspace/public/src/mainline/s20plus_y2q_h0/ufs-link/nop.h) · [VM 전용 목록 준비](../../workspace/public/src/mainline/s20plus_y2q_h0/ufs-link/vm-nop.h) · [QEMU 컨트롤러](https://github.com/qemu/qemu/blob/v10.2.1/hw/ufs/ufs.c)

| 호스트 검증 | 결과 |
| --- | --- |
| 패키지의 RAM PID 1, VM 소유 슬롯, USB2 ACM | 새 nonce 74바이트 요청, 일치하는 83바이트 응답 `nop-in 1`. QEMU 도어벨·요청·NOP 실행 각각 1회, 종료 RUN=1, HCE=1, 도어벨=0. QUERY·SCSI 0회 |
| 소유권 없음 / 목록 base 불일치 | 각각 `list-unowned 0`, 도어벨 0회 |
| RUN 정지 / 보드 전원 미준비 / 잘못된 빌드 요청 | 각각 `guard 0`, `power 0`, 응답 없음. 도어벨 0회 |
| ARM64 오류 주입 | 시간 초과·늦은 완료·외부 RUN 변화는 `uncertain 1`. OCS 오류, 미갱신 헤더, 종류·태그·응답 코드·데이터 길이 오류는 `bad-response 1`. 재발행 0회 |
| 보드 인계 | 6개 DT가 직전 후보와 바이트 단위로 일치했고 손상된 DT는 거부됐다. 보드 Image에서 VM 백엔드와 NOP 성공 문자열이 제외됐다 |

독립 검토와 호스트 검증을 마친 뒤 운영자 선택에 따라 기존 RUN을 유지하고 H0에서 종료했다. S20+의 실물 NOP는 미확인이며 실기 명령·입회 승인표 발급은 0회다. 비공개 AP, 원시 ACM 응답, QEMU 추적과 검증 해시는 `workspace/private/analysis/s20plus-y2q-ufs-nop-h0-20261202/qualification.json` 및 같은 디렉터리에 보관했다. [검증 실행기](../../workspace/public/src/mainline/s20plus_y2q_h0/verify_ufs_nop_h0.py)

## 전송 목록 교체와 시간 초과 복원 H0

S20+의 05:28 실기까지 확인한 링크를 전제로, 전송 목록만 교체하는 방식을 호스트에서 검증했다. ML057은 정지된 목록에 자체 DMA 주소를 설치했다. 그 종료 코드는 도어벨이 남으면 HCE를 내리고 필요하면 호스트 리셋을 건다. 이번 실험은 HCE=1을 유지하는 조건에서 가능한 복원 범위를 측정했다. [ML057의 목록 설치와 shutdown](../../workspace/public/src/mainline/s22plus_ufs_link_h0/ufs_storage.c)

**정상 경로.** ARM64 VM이 동일 DMA 도메인의 독점 소유자로 기존 목록과 후보 목록·명령 페이지를 각각 별도 할당했다. 이전 AP의 RAM PID 1을 그대로 사용하고 실험 로직은 별도 VM 커널에 빌드했다. 원래 RUN=1, HCE=1, Device Present와 목록 준비, 전송·태스크 도어벨 0, 태스크 RUN·IE·AHIT=0을 확인했다. 후보는 RUN=0 읽기 확인 → base 하위·상위 기록 및 각각 확인 → RUN=1 확인 → 슬롯 0 NOP OUT 1회 → 완료 확인 → 같은 절차로 원래 base와 RUN 복원의 순서로 동작했다. 전송 목록 base와 도어벨·HCE·RUN은 발행 직전에도 확인했다. HCS와 IS는 목록 전환 및 완료·복원 단계에서 표본을 읽었다. 독점 소유를 가정하고 각 표본 사이의 변화를 연속 감시하지는 않는다. [목록 교체 코드](../../workspace/public/src/mainline/s20plus_y2q_h0/ufs-link/nop-swap.h)

QEMU의 실제 PCI UFS 모델에 일반 LU나 디스크를 붙이지 않았다. 시험 준비 때 가상 이전 소유자가 HCE와 링크를 켰고, 교체 구간의 MMIO 쓰기 9개는 RUN 4개, base 4개, 도어벨 1개였다. HCE·UIC·PHY·인터럽트 ACK 쓰기와 QUERY·SCSI 명령은 0개였다. ACM의 새 nonce 요청 74바이트에 같은 nonce의 89바이트 `nop-restored 1` 응답을 받았다. OCS 0, 일치하는 NOP IN, 빈 도어벨, 원래 base/RUN, 원래 4 KiB 페이지 전체가 보존됐음을 확인했다. QEMU에서는 HCS=0x0f·IS=0x400·HCE=1이 전후 같았고 완료 통지 CNR bit 0만 새로 표시됐다. S20+ 실물에서 봤던 HCS=0x10f는 별도 오류 주입 모델의 초기값으로 썼다. 가상 ACM 4건에는 정상 외에 기존 소유 주소 불일치(후보 명령 페이지와 겹침), 이미 정지한 목록, 다른 빌드 요청이 포함되며 셋 모두 실험 도어벨은 0회였다. [검증 실행기](../../workspace/public/src/mainline/s20plus_y2q_h0/verify_ufs_nop_swap_h0.py)

**시간 초과.** 같은 C 코드를 ARM64로 별도 컴파일해 결정적 시계와 지연 DMA를 가진 모델에서 19조건을 실행했다. NOP의 100ms 관측 기한 뒤에는 최대 250ms 동안 추가 쓰기 없이 도어벨·소유 주소·컨트롤러 상태를 관측한다. 도어벨 0과 DMA 읽기 배리어 뒤 새 OCS 0·유효한 NOP IN을 함께 확인해야 목록을 되돌린다. 아래 시간은 이 오류 주입 모델의 시각이다.

| 오류 주입 결과 | 목록과 DMA 처리 |
| --- | --- |
| 180ms에 정상 DMA 완료 | 원래 base·RUN을 복원했다. 결과는 `unproved-restored 1`로, 기한 내 NOP 성공과 구분했다. |
| 350ms까지 미완료, 이후 400ms 완료 | `hold 1`. 후보 목록과 양쪽 매핑을 유지했다. 500ms에 확인한 지연 완료는 후보 페이지에 기록됐고 원래 페이지는 온전했다. |
| 계속 미완료 / 도어벨만 0 / 외부 비트·링크 변화 / OCS·헤더 불일치 | `hold 1`. 원래 주소 재설치·메모리 해제·CLR·재발행은 0회였다. |
| 처음부터 전송 또는 태스크 도어벨이 찼음 | HCI 쓰기 0회. 목록 정지 후 태스크가 나타나거나 정지·주소·복원 읽기 확인이 실패하면 해당 쓰기에서 중단했다. |

QEMU는 완료 디스크립터를 되쓸 때 현재 목록 base로 주소를 계산한다. 미완료 상태에서 base만 먼저 복원하면 지연 DMA가 이전 목록에 닿을 수 있다. 이번 H0에서 계속 미완료인 요청은 두 매핑과 전원이 유지되는 동안 보류하는 데까지 검증했다. 실제 S20+에서 이 상태로 Download에 들어갈 때 SMMU 해제나 RAM 재사용 전에 DMA가 중지된다는 증거는 없다. 실기에서 원래 목록을 다시 켜려면 그 매핑의 유효 수명과 배타적 사용도 확인해야 한다. [QEMU UFS 완료 처리](https://github.com/qemu/qemu/blob/v10.2.1/hw/ufs/ufs.c) · [ARM64 오류 주입](../../tests/s20plus_ufs_nop_swap_faults.c)

독립 검토는 H0 범위에서 PASS_GO였다. 새 실기용 AP·승인표 발급·기기 명령은 0회다. VM 커널·이전 PID 1·원시 MMIO/ACM·오류 주입 로그 해시는 비공개 `workspace/private/analysis/s20plus-y2q-ufs-nop-swap-h0-20261202/qualification.json`에 보관했다.

## IYC2 Download 전환과 원래 목록의 수명

**실기 판정은 보류다.** 현재의 목록 교체안에는 두 가지 증거가 필요하다. 미완료 슬롯을 남긴 채 물리 Download로 넘어가도 SMMU 변환을 잃거나 DMA 대상 RAM을 재사용하기 전에 UFS가 멎는다는 순서, 그리고 정상 NOP 뒤 다시 켤 펌웨어 목록이 그때도 유효하다는 증거다. 이번에는 보관된 IYC2 바이너리, DT, 이전 실기 영수증과 ML057 당시 소스만 사용했다.

| 경로 | 호스트에서 확인한 내용 | 실기에 남은 경계 |
| --- | --- | --- |
| IYC2 동시 키 | 순정 base 3개와 overlay 2개를 다시 병합한 6개 DT 모두 KPDPWR+RESIN의 S2 타입은 8이다. `CONFIG_SEC_DEBUG=y`인 순정 `qpnp_pon_probe`의 실제 기계어(+0x1b14–0x1b6c)는 설정 구조체의 8을 1로 덮고 PMIC 레지스터 쓰기 함수에 마스크 0xf, 값 1(warm reset)을 전달한 뒤 enable을 요청한다. 이 키 조합의 순정 bark IRQ 핸들러는 1을 반환한다. | 정적 DT와 순정 probe 성공 분기의 프로그래밍이다. 후보가 실행되는 순간 PMIC에 남은 설정, 내부 리셋 도메인의 순서, 마지막 DMA 완료 시각은 관측되지 않았다. |
| IYC2 정상 커널 재시작 | `kernel_restart`는 `device_shutdown`을 먼저 호출한다. UFS 링크 off 분기는 Hibern8 성공 뒤 HCE=0을 쓰고 bit 0이 0인지 기다린다. 실제 `ufshcd_link_state_transition` 기계어에서 대기 함수에 성공과 `-ETIMEDOUT`을 각각 주입했다. 타임아웃은 오류를 기록하지만 두 경우 모두 캐시를 off로 바꾸고 0을 반환했다. | 함수 반환만으로 HCE=0 판독 성공을 알 수 없다. 물리 키 리셋이 이 정상 종료 호출열을 실행했다는 증거도 없다. |
| S22+ ML057 | 당시 V14 소스 `b6e0d3bc59`의 종료 회귀시험 두 건을 재실행했다. 자기 목록을 시작한 경우 종료 콜백이 RUN=0을 쓰고, 도어벨이 남으면 HCE=0을 쓰고 최대 1초 기다린다. 0 확인에 실패하면 블록 리셋을 요청하고 루프에서 멈춰 SMMU 종료로 진행하지 않는다. | ML057 실기는 NOP를 완료하고 Android로 돌아왔다. 고착 분기의 재현은 호스트 모델이다. S20+에서는 HCE를 유지하고 있으며 같은 종료 콜백이나 정지 증명이 없다. |
| S20+ 05:28 원복 실기 | 같은 커넥터의 SuperSpeed Download 도착, 원본 Magisk 전송, 새 Android 루트 건강이 기록됐다. | 이 실험은 로컬 GET 7회였다. 미완료 UTP DMA를 둔 전환에서 UFS 정지·SMMU 해제·최초 RAM 재사용을 함께 기록한 영수증은 없다. |

IYC2 키 결과는 보관한 IYC2 커널 바이트에서 확인했다. 공개 Samsung 계열 소스의 SEC_DEBUG 분기도 S2 타입을 warm reset으로 바꾼다. SM8250 DT에는 UFS 리셋과 SMMU 스트림이 정의되지만 물리 키 리셋 때의 버스 정지 순서는 명시되지 않는다. [PON 드라이버](https://github.com/LineageOS/android_kernel_samsung_sm8250/blob/lineage-22.2/drivers/input/misc/qpnp-power-on.c) · [SM8250 DT](https://github.com/torvalds/linux/blob/v6.18/arch/arm64/boot/dts/qcom/sm8250.dtsi) · [ML057 실기 기록](S22PLUS_MAINLINE_ML057_UFS_STORAGE_READ_RUN_2026-11-28.md)

**부트로더의 HCE 조작에도 분기가 있다.** 해시가 일치하는 IYC2 `UFSDxe.efi`에서 선택값에 따른 플래그 생성과 분기를 ARM64로 재생했다. 모델 입력의 선택값 0·컨트롤러 인덱스 0 조합은 0xfdb0에서 목록 할당(0x10034)으로 진행한다. 서로 다른 모의 할당 주소를 주었을 때 각각 1 KiB로 정렬된 주소를 전송 목록 base에 쓰고 +4 KiB를 태스크 목록 base에 썼다. 이 구간에는 이전 도어벨을 확인하거나 HCE를 내리는 쓰기가 없다. 선택값 15 또는 인덱스 1은 다른 초기화 경로로 들어간다. 그 경로의 0xfe6c에는 HCE=0 쓰기가, 0xff28 이후에는 HCE=1 쓰기와 켜짐 확인이 있다. 이 결과는 검사한 기본 블록의 분기를 구분한다. 선행 ROM·펌웨어·PMIC가 실제로 어느 시점에 UFS를 멈췄는지, 해당 Download에서 어느 분기를 탔는지는 정해지지 않는다.

**원래 목록의 물리 페이지와 DMA 주소는 수명이 다르다.**

- UFSDxe 할당 경로는 `EfiBootServicesData`(타입 4)를 요청한다. ABL LinuxLoader에는 메모리 맵 키와 함께 `ExitBootServices`를 호출하고 실패 시 다시 시도하는 경로가 있다. 성공 뒤 OS 로더는 이 타입의 페이지를 가용 메모리로 취급할 수 있다. 이전에 해제할 수도 있으므로 ExitBootServices는 보존 보장이 넘어가지 않는 경계이며, 실제 첫 재사용 시각은 아니다. 인계 DT 6개에서 UFS 노드의 전송 목록용 `memory-region`은 없었고 해당 메인라인 설정은 `CONFIG_EFI`를 사용하지 않는다. 보관본에는 실행 시 할당 주소·페이지 소유자·최초 재사용 시각을 묶은 기록이 없다. [UEFI 부트 서비스와 메모리 수명](https://uefi.org/specs/UEFI/2.11/07_Services_Boot_Services.html)
- 6개 인계 DT에서 UFS의 스트림 ID 0xe0·0x4e0은 같은 SM8250 apps SMMU를 가리킨다. 실제 GET 후보와 H0 NOP 후보의 커널 설정과 해당 SMMU 소스가 일치한다. Qualcomm probe는 기존 유효 SMR의 ID·마스크를 가져와 소프트웨어 S2CR 타입을 BYPASS로 초기화하고, 일반 SMMU 초기화는 스트림 엔트리·컨텍스트 뱅크를 다시 쓴다. 종료 콜백은 CLIENTPD를 쓴다. 펌웨어의 변환 테이블을 UFS 전용으로 승계한다는 근거가 없으며, 같은 숫자의 base가 계속 같은 RAM을 가리키는지도 실측하지 않았다. 초기 변환이 이미 bypass였을 가능성과 실제 매핑 소실 시점은 열려 있다. [Qualcomm SMMU 구현](https://github.com/torvalds/linux/blob/v6.18/drivers/iommu/arm/arm-smmu/arm-smmu-qcom.c) · [일반 ARM SMMU 구현](https://github.com/torvalds/linux/blob/v6.18/drivers/iommu/arm/arm-smmu/arm-smmu.c)

실기 전환에 충분한 증거는 미완료 DMA에 대한 **독립적인 정지 확인이 메모리·변환 해제보다 앞선다는 것**과 **복원 시점까지 유효한 원래 페이지 및 DMA 매핑**이다. 이전 USB 원복 성공, RUN/base 재판독, DT의 reset 명칭으로 이 두 조건을 충족할 수 없다. 원래 목록을 재가동할 필요가 없는 설계는 두 번째 의존성을 없앨 수 있지만, 미완료 DMA의 정지 조건은 여전히 필요하다.

재현 스크립트, 분기별 결과, V14 시험 및 입력 해시는 비공개 `workspace/private/analysis/s20plus-y2q-ufs-download-dma-audit-h0-20261202/`의 `replay.py`, `replay.json`, `ml057-tests.log`, `verification.json`에 보관했다. 기기 명령·후보 전송·승인표 발급은 모두 0회였다.

## 후보 소유 목록과 HCE 정지 확인 H0

실기에서 입증할 수 없었던 펌웨어 목록의 매핑 수명에 대한 의존성을 제거했다. 기존 목록 주소는 현재 레지스터 상태와 후보 DMA 페이지의 중복을 확인하는 데만 쓴다. 실험 코드에는 그 주소를 CPU로 역참조하거나 다시 설치하는 경로가 없다. 이전 H0의 PID 1을 재사용하고 새 코드를 ARM64 VM 커널에만 빌드했다. 가상 이전 소유자의 초기화가 끝난 뒤 전송·태스크 도어벨이 모두 비고 HCE=1·전송 RUN=1·태스크 RUN=0이며 상태와 기본 주소가 안정적인 경우에만 교체했다. 보드용 AP와 실기 실행기는 이번 변경에 포함되지 않는다. [목록 처리](../../workspace/public/src/mainline/s20plus_y2q_h0/ufs-link/nop-owned.h)

| ARM64 가상 컨트롤러와 USB2 ACM | 관측 결과 |
| --- | --- |
| 정상 NOP | 74바이트 새 nonce 요청에 88바이트 `nop-stopped 1`. OCS=0, 태그 0인 NOP IN을 확인했다. 후보 RUN=0을 재판독했고 HCE=1, DBR=0, 원래 목록의 4 KiB 내용이 유지됐다. |
| 관측 지연으로 100ms 초과 | 도어벨이 이미 비어 있어도 후보 RUN=0 읽기 확인 뒤 HCE=0을 1회 요청했다. MMIO 추적에서 바로 뒤의 HCE=0 읽기와 동일 UFSHCI 버전 읽기를 확인한 뒤에만 92바이트 `timeout-hce-off 1`을 반환했다. NOP 결과는 미확정이다. |
| 관측 지연 및 HCE 쓰기 소실 주입 | HCE가 1인 채 1초 창이 닫혔다. `hold 1`, 원복 가능 판정 0, 추가 쓰기·재전송 0회였다. 가상 장치가 보유한 후보 DMA 페이지와 도메인을 계속 유지했다. |
| 이미 정지된 목록 / 다른 빌드 요청 | 각각 `guard 0` / 응답 없음. 실험 레지스터 쓰기 0회였다. |

정상 구간 MMIO 쓰기는 6회로 최초 정지, 후보 base 하위·상위, 후보 RUN 시작, 슬롯 0 도어벨, 후보 RUN 정지였다. HCE·UIC·PHY 쓰기 없이 NOP 1회를 마쳤다. 원래 목록 재시작은 모든 경로에서 0회였다. 가상 컨트롤러에 일반 LU나 디스크를 붙이지 않았고 QUERY·SCSI 명령도 0회였다. VM의 시간 초과는 실제 가상 NOP 뒤 관측을 120ms 늦춘 시험이다. [가상 실험 검증기](../../workspace/public/src/mainline/s20plus_y2q_h0/verify_ufs_nop_owned_h0.py)

별도의 ARM64 결정적 DMA 모델에서는 23조건을 검사했다. 슬롯이 실제로 미완료인 조건에서 HCE 비활성 확인 지연, HCE 고착, 기한 경계, MMIO 접근 소실, 외부 슬롯이나 링크 변화, 잘못된 OCS·태그, 준비 및 정지 실패를 구분했다. HCE 요청 후 999ms의 유효한 0 읽기는 통과했고, 1000ms에 처음 읽은 0이나 버전까지 0인 판독은 보류했다. 후보 RUN 정지 확인이 실패해도 보류했다. HCE가 1인 채 보류된 뒤 2초에 늦은 DMA 쓰기가 완료되는 경우에도 결과와 매핑은 그대로였고 두 번째 호출의 추가 쓰기는 0회였다. [오류 주입 시험](../../tests/s20plus_ufs_nop_owned_faults.c)

원복 가능 판정은 호스트 모델의 판정이다. 보류 중에도 진단 결과는 ACM으로 읽을 수 있으며 실제 Download 전환이나 매핑 해제는 호출하지 않았다. QEMU의 HCE 쓰기 처리는 HCE/HCS 레지스터 전환을 제공한다. 실제 미완료 전송의 취소는 별도 모델의 가정이므로 SM8250 버스에서 마지막 DMA 쓰기가 끝난 시점은 미확인이다. 실기 실행기가 이 판정에 따라 Download 안내·원본 전송을 제어하는 경로도 미검증이다. [QEMU 10.2.1 UFS 구현](https://github.com/qemu/qemu/blob/v10.2.1/hw/ufs/ufs.c)

독립 검토는 H0 범위에서 PASS_GO였다. 기기 명령·승인표는 0회다. VM 커널, MMIO 추적, 원본 ACM 프레임과 ARM64 오류 시험의 해시는 비공개 `workspace/private/analysis/s20plus-y2q-ufs-nop-owned-h0-20261202/qualification.json`에 보관했다.

## 보드용 NOP 후보와 원복 실행기 호스트 검증

SM-G986N/IYC2용 boot 단일 멤버 AP `705b591094d2d55a4c7430ad6c20c3f39d70dacc362bc410df59dd4c18e7e8b7`을 호스트에서 패키징했다. 고정 HCI 버전 3.0·HCS=0x10f, 빈 목록 도어벨, 변환 DMA 도메인, 후보 소유 coherent 페이지를 요구한다. 원래 목록의 메모리를 역참조하거나 그 주소를 다시 게시하는 경로는 없다. 플랫폼 드라이버는 장치 잠금 안에서만 UFS 작업을 시작한다. 소비된 작업의 정지를 입증하지 못한 경우 정상 shutdown 콜백은 대기 루프에 머물러 DMA 자원을 유지한다. 실제 ARM64 커널의 콜백에서 이를 확인했고, ARM64 플랫폼 어댑터 시험 10건에서 도메인 변경, 할당 실패와 종료 중 진입을 포함해 판독했다. [보드 백엔드](../../workspace/public/src/mainline/s20plus_y2q_h0/ufs-link/board-nop-owned.h)

호스트 빌드는 커널 설정, initcall 순서, 인계 DT 6개가 선행 NOP 후보와 같았다. 손상된 DT는 거부했다. AP에서 추출한 RAM PID 1과 별도 VM 커널로 USB2 ACM 6건을 실행했다. 정상 `nop-stopped 1`과 기한 초과 후 정지 확인 `timeout-hce-off 1`이 각각 88·92바이트의 새 nonce 응답으로 구분됐다. HCE 고착은 `hold 1`, 보드 전원 미준비는 `power 0`, 처음부터 정지한 목록은 `guard 0`이었다. 다른 빌드 요청은 응답이 없었다. 가상 UFS에는 일반 LU나 디스크가 없었고 매체 명령은 0회였다. [VM 시험](../../workspace/public/src/mainline/s20plus_y2q_h0/verify_ufs_owned_board_h0.py)

| 원복 실행 조건 | 호스트에서 관측한 동작 |
| --- | --- |
| 같은 후보·실행·USB 세대에서 새 nonce의 두 허용 응답 | 기존 restore 함수가 물리 Download 안내 지점에 도달하고 원본 전송 대역을 한 번 호출했다. 타임아웃 후 HCE=0인 응답은 NOP 성공으로 승격하지 않았다. |
| NOP 요청 후 USB 단절, 180초 만료, 관측 종료 파일 기록 전 프로세스 중단 | 안내 출력·팝업·소리·Download 제어·원본 전송 0회. 보류 기록 후 새 Python 프로세스에서 다시 열어도 같은 결과였다. 기존 도착 기록이나 뒤늦게 채워진 응답은 보류를 풀지 않았다. |
| `hold`, 세대·후보·nonce 불일치, 잘린 프레임, 중복, 부분 송신 | 실제 원본 전송 호출 직전까지 근거를 다시 검증했다. 캐시에 남은 Download 안내도 보류되거나 릴레이가 끝났으면 출력하지 않았다. |
| 원본 전송이 이미 소비된 정상 경로 | 기존 건강 확인·마감 경로만 호출하고 원본 전송을 재실행하지 않았다. |

기기 호출은 대역을 사용했다. 실행기 시험에서는 기존 restore 구현, nonce 원시 증거 판독, 저장된 파일을 사용했고, 보드 VM의 실제 요청·응답도 같은 판정 경로로 재생했다. SuperSpeed 원복 경로는 별도로 이전 실기 도착·원본 1회 전송·최종 건강 영수증과 현재 원본 AP 해시 `1b33d098…`를 대조했다. 다른 포트·USB2 ACM·바뀐 Download 세대를 거부하는 호스트 검사도 통과했다. [원복 판정 코드](../../workspace/public/src/scripts/revalidation/s20plus_g986n_owned_nop_return_h0.py) · [복원 경로 시험](../../tests/test_s20plus_owned_nop_return_h0.py)

**입회 승인표는 보류했다.** 공통 경계 4는 전송 전에 사용 가능한 복구 경로가 입증돼야 한다. 요청 이후 USB 응답을 잃거나 실제 HCE가 계속 1이면 후보는 DMA 매핑을 유지하고, 실행기는 Download와 원본 전송을 차단한다. 그 상태에서 SM8250의 마지막 DMA보다 먼저 메모리·변환이 해제되지 않도록 원본으로 돌아가는 물리 경로가 아직 입증되지 않았다. 또한 현행 S20+ 조항은 이전 로컬 GET 후보 전용이며 NOP·HCE 쓰기를 허용하지 않는다. 이번 독립 판정은 H0 PASS_GO, F1 HOLD다. H0 전용 실행기 어댑터에는 연결 실행 진입점이 없으며 기존 규약·승인·실행기는 활성 범위를 추가하지 않았다. [공통 경계](../../AGENTS.md) · [S20+ 현행 조항](../operations/targets/S20PLUS_G986N_TARGET_CONTRACT.md#s20-attended-retained-state-ufs-link-trial)

비공개 AP, 원본 대응 정보, VM 추적, 인계 DT 결과 및 입력 해시는 `workspace/private/analysis/s20plus-y2q-ufs-owned-board-h0-20261202-r2/qualification.json`과 같은 디렉터리에 보관했다. 기기 명령·후보 전송·승인표 발급은 모두 0회였다.

## USB 응답 유실과 UFS 블록 리셋 뒤 DMA 정지

SM-G986N/IYC2의 NOP 후보 AP `705b5910…`에 대해 두 실패 경로를 호스트에서 대조했다. 일시적인 USB 단절에는 같은 부팅의 RAM 결과를 다시 읽는 설계가 가능하다. HCE가 고착된 경우에는 IYC2에서 UFS 블록 리셋을 요청할 수 있지만, DMA 매핑을 풀고 원본 Magisk로 넘어갈 시점은 아직 입증되지 않았다. 기기 명령, 승인표 및 매체 접근은 0회였다.

| 확인 대상 | 호스트에서 확인한 동작 | 원복 판단에 남는 조건 |
| --- | --- | --- |
| S22+ ML057 | 당시 소스와 종료 시험 2건에서 목록 정지 후 도어벨이 남으면 HCE를 내린다. 1초 내 비활성 확인이 실패하면 블록 리셋을 요청하고 대기에 머문다. 실기의 NOP는 성공했다. | 리셋 뒤 미완료 DMA를 해제하거나 HCE 고착에서 복귀한 실기 증거는 이 실행에 없다. [ML057 실기 기록](S22PLUS_MAINLINE_ML057_UFS_STORAGE_READ_RUN_2026-11-28.md) |
| SM8250 리셋 배선 | IYC2 순정 DT 6개와 후보 인계 DT 6개 모두 UFS 호스트가 GCC ID 33을 사용한다. 순정 이름은 `core_reset`, 후보 이름은 `rst`다. 두 커널의 실제 테이블에서 GCC 기저에 대한 오프셋은 `0x77000`, 마스크는 bit 0이었다. | 호스트 블록의 리셋 요청을 식별했다. 저장장치의 외부 리셋 핀과 PHY 상태는 별개다. |
| IYC2 순정 커널과 UFSDxe | 순정 `ufs_qcom_full_reset`은 assert 성공 뒤 200–210 µs 대기하고 deassert 결과를 반환한다. UFSDxe의 일반 선택·컨트롤러 0 분기는 BCR을 1로 쓰고 지연 함수에 500을 전달한 뒤 0으로 쓴다. 이 분기의 실제 모의 MMIO 기록에는 상태 읽기가 없다. | 이 함수들에서 이전 DMA의 완료를 확인하는 동작은 발견하지 못했다. 물리 Download 진입 때마다 이 분기가 실행된다는 근거도 없다. |
| 후보 Linux 6.18 리셋 제공자 | 실제 ARM64 코드에 regmap 오류와 반대 비트 읽기를 주입했다. 순정 제공자는 쓰기 오류를 전달했지만, 후보의 assert/deassert는 갱신 후 같은 레지스터를 읽고 오류나 비트 불일치에도 0을 반환했다. | API 성공으로 reset 비트의 설정조차 확정할 수 없다. 비트를 직접 확인해도 이미 블록 밖으로 나간 쓰기의 완료는 별도 문제다. [Linux 6.18 Qualcomm reset 제공자](https://github.com/torvalds/linux/blob/v6.18/drivers/clk/qcom/reset.c) |

**USB만 끊긴 경우.** 현재 AP의 PID 1은 NOP를 한 번 시작하고 결과를 한 번 송신한 뒤 성공·실패 어느 쪽이든 대기한다. 기존 원복 실행기 시험 9건을 다시 통과했다. 그 실행기는 요청 뒤 결과를 잃고 관측을 마감하면 재시작 후에도 보류한다. 후속 설계에는 원래 요청의 nonce와 결과를 송신 전에 RAM에 보관하고, 같은 실행의 관측 기한 안에 같은 커넥터에 새로 연결되면 별도의 읽기 전용 요청에 새 nonce를 붙여 답하는 방법이 있다. [기존 원복 실행기](../../workspace/public/src/scripts/revalidation/s20plus_g986n_owned_nop_return_h0.py)

호스트 로컬 소켓에서 첫 응답 쓰기를 실제로 실패시킨 뒤 새 소켓으로 세 VM 프레임의 저장 결과를 조회했다. `nop-stopped 1`, `timeout-hce-off 1`, `hold 1`을 각각 복원했고 조회 경로에는 NOP 시작 호출이 없다. 마지막 값은 계속 보류다. 이전 조회 응답, 틀린 빌드·작업 nonce, 잘린 응답, 중복 응답, RAM 소실, 관측 창 마감을 거부했다. 이 시험의 커넥터·세대 판정은 모의 입력이다. 현재 AP에는 재조회 기능이 없고 실제 ACM 스트림·재열거, 같은 부팅의 RAM 보존 및 Magisk 복구는 이 시험에서 실행하지 않았다.

**DMA를 해제할 수 있는 조건.** 반례 모델에서 BCR=1, HCE=0, RUN=0, 도어벨=0과 같은 RAM 내용이 관찰된 두 경우 중 하나는 뒤늦게 이전 쓰기가 페이지에 도착했다. 고정 시간 대기나 RAM 표식으로 두 경우를 구분할 수 없다. 후보 DT의 두 스트림 ID는 `0xe0`, `0x4e0`이다. 순정 DT의 apps-SMMU에 이 번호를 대입하면 서로 다른 1024개 규모의 TBU 범위에 속한다. 순정 UFS 노드에는 직접적인 `iommus` 속성이 없다. TBU의 디버그 halt ACK가 UFS 쓰기 전체의 완료를 뜻한다는 근거도 찾지 못했다.

Arm SMMUv2 §5.4.2는 대상 번역을 사용하던 트랜잭션이 전역에서 관측돼야 그 번역의 무효화가 완료된다고 규정한다. 이를 이용하려면 두 스트림이 신규 DMA를 시작하거나 우회·재번역하지 못하는 상태, 실제 도메인 및 관련 번역 전체를 포함한 무효화, 같은 범위의 동기화가 기한 안에 완료됐다는 판독, 인계 중에도 유지되는 격리가 필요하다. 페이지와 도메인을 보존한 모델에서 한 스트림만 동기화하면 다른 스트림에 쓰기가 남았다. 전체 범위라도 기한을 넘기면 보류했다. 후보의 Qualcomm TLB sync 함수는 정상·시간 초과 모두 호출자에게 상태값을 반환하지 않는다. 따라서 이 규칙을 현재 AP의 DMA 해제나 Download 진입 근거로 사용할 수 없다. [Arm SMMUv2 §5.4.2](https://documentation-service.arm.com/static/5f900d34f86e16515cdc08fb#page=139) · [후보 기준 Linux 6.18 Qualcomm SMMU](https://github.com/torvalds/linux/blob/v6.18/drivers/iommu/arm/arm-smmu/arm-smmu-qcom.c)

순정 드라이버 분기 4개, 순정·후보 리셋 제공자 조합 12개, UFSDxe 분기 2개를 실제 명령어와 모의 MMIO로 재생했다. 비공개 재현 코드와 결과는 `workspace/private/analysis/s20plus-y2q-ufs-reset-stop-h0-20261202/`에 있다. 독립 검토는 호스트 판독과 소켓 모델 범위를 확인했다. 실기 NOP는 보류한다. 다음 호스트 검증 대상은 첫 응답을 버린 실제 가상 USB ACM 재열거에서 읽기 전용 결과를 회수하는 경로와, HCE 고착 시 RAM 재사용 전에 두 스트림의 격리·동기화 완료를 증명할 경로다.

## 같은 부팅의 USB ACM 재열거 뒤 NOP 결과 재조회

디스크 없는 ARM64 QEMU에서 기존 후보의 NOP 커널과 UFS 모델을 재사용했다. 시험용 PID 1은 첫 응답을 만들 때 원래 요청 nonce와 결과를 RAM에 유지한다. USB가 다시 열거된 뒤에는 읽기 전용 조회에만 답한다. 호스트는 가상 UDC 바인딩을 해제하고 예전 tty가 사라진 뒤 같은 가젯을 다시 바인딩했다. 여섯 실행 모두 PID 1 진입 1회, 같은 가상 포트·일련번호·480 Mb/s, USB 장치 번호 2에서 3으로의 변화를 확인했다. [가상 호스트](../../tests/s20plus_acm_reenumeration/virtual-host.c) · [PID 1 재조회 코드](../../workspace/public/src/mainline/s20plus_y2q_h0/ufs-link/cached-status.h)

| RAM에 보관한 결과 | PID 1의 첫 쓰기 전 단절 | 호스트 tty 도착 뒤 폐기 | 재열거 뒤 회수한 응답 |
| --- | --- | --- | --- |
| 정상 NOP 및 목록 정지 | 0/88바이트 송신 | 88바이트 폐기 | `nop-stopped 1`, 121바이트 |
| 시간 초과 후 HCE=0 확인 | 0/92바이트 송신 | 92바이트 폐기 | `timeout-hce-off 1`, 125바이트 |
| HCE=1 고착 | 0/81바이트 송신 | 81바이트 폐기 | `hold 1`, 114바이트 |

첫 번째 조건에서는 캐시 생성과 tty 제거만 빈 시험용 플래그로 동기화했다. 결과와 nonce는 플래그에 쓰지 않았다. 두 번째 조건에서는 첫 응답 전체가 호스트 tty 대기열에 도착한 것을 확인하고 파서가 읽기 전에 폐기했다. 두 조건 모두 호스트가 수집한 스트림에는 첫 응답이 없었다. 재열거 뒤 새 조회 nonce를 생성했고, 응답에는 후보 빌드·원래 작업 nonce·새 조회 nonce와 결과가 모두 일치했다. 다른 작업에 대한 조회와 분할 전송된 미완성 조회로는 결과를 얻지 못했다.

QEMU UFS 추적에서 **실행당 슬롯 0 도어벨 1회, NOP 1회, QUERY·SCSI 명령 0회**였다. `hold 1`인 두 실행은 커널 종료 표식에 `return=0`이 남았다. 회수한 상태를 기존 원복 실행기의 합성 저널 시험에 넣었을 때도 보류 기록이 생성됐고, 다시 검사해도 Download 안내·팝업·소리·원본 전송 대역의 호출은 모두 0회였다. 기존 원복 회귀시험 9건도 통과했다. [검증기](../../tests/s20plus_acm_reenumeration/run.py) · [원복 실행기 시험](../../tests/test_s20plus_owned_nop_return_h0.py)

첫 시도에서는 PL011을 raw 모드로 바꾼 뒤 재열거 완료 로그의 줄 끝이 CRLF에서 LF로 바뀌어 호스트 검증기가 시간 초과했다. 원시 로그에서 재열거를 확인하고 호스트의 줄 끝 판독을 수정했다. 수정 후 두 단절 시점과 세 상태의 조합을 모두 재현했다. 독립 검토는 원시 USB 프레임·커널 로그·UFS 추적의 6개 조합을 확인했다. 최종 입력·출력의 해시와 원시 기록은 비공개 `workspace/private/analysis/s20plus-ufs-acm-reenum-20261202-final/`에 있다. 이 결과는 H0 시험용 RAM initrd에 적용된다. 기존 보드 AP와 실기 실행기는 그대로이며 기기 명령·승인표는 0회다. HCE 고착 상태에서 DMA를 해제하거나 원본 Magisk로 복구할 근거는 여전히 없다.

## 보드 AP에서 꺼낸 PID 1의 NOP 결과 재조회

SM-G986N/IYC2 보드용으로 RAM 결과 재조회를 포함한 후보 AP `05d8e5f3db16134f18948bcef6eed85374338beb925fd9751770eb520383f698`을 만들었다. 단일 멤버 `boot.img.lz4`를 풀고 Android boot의 initramfs에서 추출한 ARM64 정적 `/init`은 708,560바이트, SHA-256 `d4847adfbe16aa20b2c64a45edbf80d5f08f510db1fe810652f47d26d42f7783`였다. 가상 시험에는 이 initramfs에 호스트 릴레이 한 파일만 추가했다. USB 단절을 일으키는 코드와 동기화용 파일은 보드 AP에 들어가지 않는다. [보드 후보 빌드](../../workspace/public/src/mainline/s20plus_y2q_h0/build_ufs_owned_board_h0.py)

| 가상 USB2 조건 | 패키지 PID 1과 수신기에서 확인한 결과 |
| --- | --- |
| 첫 응답 쓰기 직전 USB 단절, 3건 | 가상 호스트가 PID 1의 첫 응답 쓰기 진입에서 UDC를 분리했다. 세 쓰기는 모두 `EIO`와 함께 0바이트로 끝났다. 같은 부팅의 재열거 뒤 새 조회 nonce로 각각 `nop-stopped 1`, `timeout-hce-off 1`, `hold 1`을 회수했다. |
| 첫 응답 도착 뒤 파서가 읽기 전에 폐기, 3건 | 호스트 tty에서 88·92·81바이트를 각각 폐기하고 분리했다. 같은 포트의 USB 장치 번호가 2에서 3으로 바뀐 뒤 원래 작업 nonce와 새 조회 nonce를 확인하고 각각 같은 세 결과를 회수했다. |
| 연결 유지, 1건 | 기존 형식의 첫 응답 88바이트를 정상 판독했다. 같은 연결에서 별도 조회로 받은 121바이트 응답도 `nop-stopped 1`이었다. |

7건 모두 실제 QEMU UFS 추적에서 슬롯 0 도어벨과 NOP는 각각 한 번이었고, QUERY·SCSI 명령은 0회였다. 고착 2건에서 커널은 `return=0`이었고 회수한 `hold 1`으로 기존 원복 실행기의 합성 저널을 재검사해도 안내·원본 전송 대역 호출이 없었다. 보드 AP의 원본 복구나 물리적 DMA 정지를 측정한 결과는 없다. 실제 실행기에 재조회 응답을 허용하는 변경도 없다. [가상 ACM 검증기](../../tests/s20plus_acm_reenumeration/run.py)

보드 DT와 커널 설정, UFS 백엔드 소스, 173개 initcall 순서를 이전 후보와 대조했다. 실제 후보 handoff와 보드 Image를 실행한 별도 QEMU 시험에서 6개 DT 입력이 모두 커널의 DT 전개에서 반환했고, 손상 DT와 일치하지 않는 initrd는 각각 거부됐다. ACM·UFS 시험은 별도의 가상 장치용 커널을 사용했다. 독립 검토는 AP에서 추출한 PID 1, 두 단절 방식의 가상 initramfs와 원시 증거 6건을 확인했다. 비공개 입력·출력 해시 및 증거는 `workspace/private/analysis/s20plus-y2q-ufs-owned-board-readback-h0-20261202/`에 보관했다. 기기 명령·승인표 발급은 0회였다. HCE가 고착된 경우 두 UFS 스트림의 신규 DMA 차단과 이전 DMA 완료를 인계 전에 증명하는 문제가 남아 있다.

## 재조회 후보 실기 준비와 승인표 보류

후보 AP `05d8e5f3…`와 원본 Magisk AP `1b33d098…`의 전체 바이트, 단일 boot.img.lz4 멤버, 압축 해제한 boot의 SHA-256을 확인했다. 직전 실기에서 실제 전송한 로컬 GET 후보는 `476e1852…`였고, 같은 원본을 1회 전송한 뒤 rooted Android로 건강하게 복귀한 기록이 있다. 이번 준비는 호스트에서 완료했다. 현재 연결된 폰의 부팅이나 건강은 다시 측정하지 않았다.

읽기 전용 호스트 수신기에 원래 작업 nonce로 별도 조회 nonce를 생성하는 코드와 새 응답 판독을 추가했다. 최초 작업, 빌드와 조회 nonce가 모두 일치하는 완전한 단일 프레임만 판독한다. NOP 발행 전의 9가지 결과와 발행 후의 3가지 결과를 구분하며, 응답 판독 자체는 원복 권한을 만들지 않는다. 후보 AP의 실제 PID 1로 재열거 6건과 연결 유지 1건을 다시 실행했다. 각 실행에서 NOP와 도어벨은 한 번이었고 QUERY·SCSI는 0회였다. HCE 고착 2건 모두 `hold 1`과 원복 보류가 유지됐다. 수신기와 기존 원복 경로의 집중 시험 12건도 통과했다. [호스트 수신기](../../workspace/public/src/mainline/s20plus_y2q_h0/ufs_owned_readback_wire.py) · [프로토콜 시험](../../tests/test_s20plus_owned_readback_wire.py)

| 확인 항목 | 실기 준비 판정 |
| --- | --- |
| 현재 실행기와 규약 | 활성 실행기는 로컬 GET AP `476e1852…` 및 같은 USB 세대의 최초 응답에 묶여 있다. 공통 경계 3은 이 범위에서 NOP를 제외한다. 이전 NOP의 오프라인 원복 도구도 구형 AP `705b5910…`에 묶여 있다. 새 후보의 실기 실행·재조회·원복 입회표를 발급하는 경로는 활성화되지 않았다. [공통 규약](../operations/DEVICE_ACTION_CONTRACT_DETAILS.md) · [S20+ 대상 규약](../operations/targets/S20PLUS_G986N_TARGET_CONTRACT.md) |
| DMA 정지와 원복 | 보드 Image의 `qcom_smmu_tlb_sync`를 실제 ARM64 명령어로 실행했다. 모의 MMIO에서 active가 1번째 또는 11번째 표본에 사라지면 함수가 반환했다. active를 계속 1로 유지해도 200회 판독·지연 함수 20회 후 반환했다. 이 함수는 호출자에게 성공·시간 초과 결과를 전달하지 않는다. blocked-domain 연결도 스트림 캐시 상태가 같으면 쓰기를 생략할 수 있고, 요청한 차단 상태를 두 스트림에서 직접 읽어 확인하지 않는다. 보드가 실물에서 이 경로로 DMA를 멈췄다고 판정할 근거가 없다. |
| 승인표 | 공통 경계 4가 요구하는 복구 경로는 HCE 고착 또는 정지 증거가 영구히 유실된 NOP에 대해 미입증이다. 실행기·정책 활성화, 기기 명령, 15분 승인표 발급 0회. USB 단절 후 재조회 성공과 이전 GET의 원복은 각자의 실험 결과로 유지한다. |

독립 검토는 기존 보관 증거 65개와 7개 ACM 프레임을 재검사하고 커널 동기화 시험을 재현했다. 준비 결과와 입력은 비공개 `workspace/private/analysis/s20plus-y2q-ufs-owned-board-readback-h0-20261202/physical-preparation-h0-3OiHha7t/`에 있다. 다음 하드웨어 검증에 앞서 두 스트림 전체의 신규 DMA 차단, 기존 DMA 완료와 시간 초과의 구분, Download 인계까지의 격리 유지를 확인할 경로가 필요하다.

## 키만 사용하는 복구를 위한 PM8150 판독 전용 입회 준비

IYC2 XBL 설정 ELF의 CFGL 디렉터리에서 추출한 pmic_settings.bin의 SHA-256은 `3ee6a5c9142f4a2c8b6c293e3d56666a4fb56da019e22fcc5a8e5249b24e06cd`다. 실제 XBL의 해당 테이블 처리 코드를 호스트에서 모의 SPMI 쓰기로 재생했을 때 SID 0 전원·볼륨 조합의 S2 모드 0x08과 enable 0x80을 요청했다. Samsung SM8250 정의에서 0x08은 DVDD_HARD_RESET, 0x01은 WARM_RESET이다. 서로 다른 Qualcomm 칩셋의 PMIC API는 전자를 배터리 제거에 해당하는 셧다운 뒤 자동으로 다시 켜지는 모드로 설명한다. IYC2 순정 Android 커널은 같은 키에 0x01을 요청할 수 있다. 실제 후보 부팅에서 마지막으로 적용된 값, 해당 키로 발생한 cold reset 및 RAM 재사용 순서는 이 테이블에서 판정할 수 없다. [Samsung 계열 SM8250 상수](https://github.com/LineageOS/android_kernel_samsung_sm8250/blob/lineage-22.2/include/dt-bindings/input/qcom%2Cqpnp-power-on.h) · [Qualcomm PMIC API](https://github.com/Rivko/android-firmware-qti-sdm670/blob/main/boot_images/QcomPkg/Include/api/pmic/pm/pm_pon.h#L208-L225)

NOP 후보의 H0 후속 AP `ecd5f95c…`에는 확인된 HCE 고착 분기에 한해 GCC의 UFS 블록 리셋을 한 번 요청하고 리셋 비트를 별도 판독하는 경로를 추가했다. 최초 설정 상태·선·도메인·목록 소유권이 맞지 않으면 요청하지 않는다. 리셋 요청 실패, 비트 그대로 0, 판독 실패, 비트 1을 구분하고 모두 매핑과 원복 보류를 유지한다. ARM64 오류 주입 시험에서 전송 경로 23건과 리셋 대역 14건을 검증했다. 이 AP의 실기 승인표는 발급하지 않았다. [리셋 확인 코드](../../workspace/public/src/mainline/s20plus_y2q_h0/ufs-link/checked-reset.h)

별도로 승인받은 선행 실험은 SM-G986N/IYC2의 **한 번의 판독 전용 부팅**이다. 후보 AP `70928e8797db0ac0f54196968f4125ec3927e8840e95568caa39dccb31a17641`은 UFS·NOP 백엔드를 포함하지 않는다. 정확한 PM8150 Gen2 primary에 대해 v5 arbiter EE 0의 AP 소유 observer 채널로 최대 13회 고정 EXT_READL을 발행한다. 세 키 소스의 설정 12바이트를 두 번 일치 확인하고 리셋 원인 레지스터 다섯 개를 읽는다. PMIC 레지스터 쓰기와 IRQ ACK, 저장매체 접근 및 추가 키 시험은 없다. 읽기가 불가능하거나 warm이 나와도 같은 물리 Download와 원본 Magisk 1회 복원으로 마친다. 관측 성공은 cold reset이나 DMA 정지를 입증하지 않는다. [커널 판독](../../workspace/public/src/mainline/s20plus_y2q_h0/ufs-link/pon-board.h) · [응답 판독기](../../workspace/public/src/mainline/s20plus_y2q_h0/pon_preflight_wire.py)

패키지에서 추출한 RAM PID 1을 사용해 가상 ACM의 DVDD, warm, 미지원 보드 및 과거 빌드 거부를 확인했다. 최초 VM 설정에서 USB 호스트 드라이버가 빠져 열거가 없었고 가상 커널 설정을 수정한 뒤 다시 검증했다. 실기 실행기의 USB 비가시 자식과 원래 호스트의 실제 FD 인계 경로에서 자동 연결·입회 재연결 각각에 대해 세 판독 결과를 검증했다. 별도 SuperSpeed 판독은 이전 로컬 GET의 원본 전송 및 건강 영수증에 맞췄다. 독립 검토 PASS_GO는 이 PON 관측 실행기에만 적용된다. 비공개 시험·검토 입력은 `workspace/private/analysis/s20plus-y2q-pon-preflight-h0-20261202/physical-preparation/`에 있다. [입회 실행기](../../workspace/public/src/scripts/revalidation/s20plus_g986n_pon_preflight_f1.py) · [연결·원복 검증](../../tests/test_s20plus_pon_preflight_f1.py)

판독 전용 실행기를 활성화하고 05:28에 복귀한 원본과 같은 부팅·대상·커넥터에서 현재 루트 건강을 확인했다. 12월 2일 23:34:45 KST에 15분 승인표를 발급했다. 만료는 23:49:45 KST이며 발급 시점 후보·원본 전송은 각각 0회였다. NOP Goal은 별도로 계속된다.

## PM8150 키 설정 실기 판독과 원본 복귀

12월 2일 23:41:04 KST에 `OBSERVED_PON_CONFIGURATION_ORIGINAL_RETURNED`로 마감했다. SM-G986N/IYC2 후보 `70928e87…` 전송 1회, 팝업과 채팅 안내에 따른 휴대폰 쪽 재연결 1회 후, USB2의 123바이트 nonce 응답으로 Gen2 primary(subtype 4, revision 1)를 확인했다. NOP, UFS DMA, PMIC 설정 쓰기는 0회였다.

| 판독 항목 | 값 | 해석 |
| --- | --- | --- |
| 전원 / 볼륨 / 조합 키 설정 | `0f070800 0f070400 0e060880` | 단독 키 S2 둘 다 비활성. 조합 키 S2 모드 8과 enable 비트가 설정됨. 두 번의 설정 표본이 일치했다. |
| PON / WARM / POFF / OFF / S3 | `41 00 02 80 00` (16진수) | 이 표본은 이번 복귀 키를 누르기 전이다. 이전 POFF는 PS_HOLD(bit 1)이며 조합 키(bit 5)가 아니었다. |
| 원본 복귀 | 같은 커넥터의 SuperSpeed Download, 원본 `1b33d098…` 전송 1회 | 새 Android 부팅과 rooted Magisk 건강을 확인했다. 두 전송 모두 소비됐으며 재실행 권한은 없다. |

실기에서 `DVDD_HARD_RESET` 설정과 통상 물리 복귀를 확인했다. 이번 키가 남긴 원인을 직접 읽기 위한 두 번째 후보 부팅은 이 승인 범위 밖이었다. 다음 조건부 NOP 설계는 첫 부팅을 판독만 허용하고, 입회 키 재부팅 직후 같은 후보의 새 세션에서 PMIC 표본이 새로 hard reset 및 조합 키를 가리키는지 검사한다. 이 입력과 발행 직전의 설정이 일치하는 경우에만 NOP 1회를 검토할 수 있다. 새 후보·실행기의 실제 개입 시점, 실패 시 원본 복구, 독립 검토 및 별도 승인이 필요하다.

## 12월 3일 PMIC 키 재부팅과 조건부 NOP 실기 준비

**준비 판정은 H0 완료, 결합 실기 보류다.** 직전 실기에서 마지막으로 확인한 표본은 키 조작 전의 `41 00 02 80 00`이다. 키 조작 후 원인 값은 아직 실기에서 읽지 않았다. 원본 Android의 마지막 루트 건강 확인은 12월 2일 23:40:57 KST였다. 이번 준비의 기기 명령, 전송, 재부팅, 실기 승인표 발급은 모두 0회다.

| boot 전용 AP | SHA-256 | 확인 범위 |
| --- | --- | --- |
| 조건부 NOP 후보 | `9041aac61869c163c559d98f6df3a9b59fb6003937782a7b30a5c9b616d4e947` | 보존된 후보에서 추출한 RAM PID 1로 첫 표본, 다음 부팅의 PMIC 검증 및 조건부 NOP를 가상 USB ACM에서 시험 |
| PMIC 원인 판독 전용 새 후보 | `09c3569fbe67e3816c9e2569680c5e9c65b17c8ee06e42825869400e3c37cb92` | 앞선 판독 전용 레시피로 새 빌드. 보드 Image에서 PMIC 판독·표시·요청 처리 함수 4개의 기계어가 이전 실기 후보와 일치. NOP 백엔드를 포함하지 않음 |
| 원복 Magisk | `1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2` | 직전 실기에서 원복한 AP. 두 후보의 준비 과정에서 실제 파일과 단일 `boot.img.lz4` 멤버 및 디코딩한 boot 해시 재검증 |

**입회 실험 설계.** 첫 후보 부팅에서는 PM8150 Gen2 primary(revision 1, subtype 4)의 키 설정과 원인을 한 번 판독한다. 조합 키만 S2가 활성이고 DVDD_HARD_RESET이며, POFF가 PS_HOLD(`02`), OFF가 `80`, WARM·S3가 0인 표본을 보관한다. 이 조건을 통과한 뒤에만 진행 안내를 낸다. 운영자의 조합 키 재부팅 1회와 첫 USB 세대의 소멸을 기록하고, 같은 커넥터에 다시 나타난 후보 PID 1의 준비 응답·새 세대·새 nonce를 결합한다. 두 번째 표본에서 동일 키 설정, PON `01` 또는 `41`, POFF `20` 단독, OFF `80`, WARM·S3 모두 0을 요구한다. USB 재열거만으로 키 리셋 성공을 선언하지 않는다.

결합 후보는 일치한 두 번째 표본 뒤에만 별도 nonce로 NOP를 한 번 요청한다. 커널은 요청 처리 중, 목록 교체 전 및 도어벨 직전에도 PMIC 표본을 다시 비교한다. 응답이 늦거나 불명확해도 명령을 다시 보내지 않는다. 판독 전용 후보는 두 번째 PMIC 표본에서 관측을 끝낸다. 추후 실기에서 원복을 마감하려면 같은 커넥터의 SuperSpeed Download, 정확한 원본 boot 전송 1회 및 새 원본 Android 루트 건강 기록이 필요하다.

**두 부팅 가상 시험.** 각 후보의 패키지에서 추출한 initramfs에 시험용 USB 릴레이만 덧붙였다. 가상 PMIC·UFS를 제공하는 모델 커널에서 첫 부팅의 PS_HOLD 표본과 별도로 부팅한 두 번째 표본을 호스트 판독기가 비교했다. 이는 실제 키 조작, 물리 커넥터 세대 교체, 입회 실행기 또는 보드 DMA 정지의 검증이 아니다. 별도의 보드 핸드오프 시험에서 새 판독 전용 Image는 보드 DT 입력 6개에서 DT 전개까지 반환했고, 손상 FDT와 틀린 initrd를 각각 거부했다.

| 두 번째 부팅의 모델 입력 | 결합 후보의 결과 |
| --- | --- |
| 조합 키 리셋 원인, 정상 응답 | NOP 요청·도어벨·NOP 실행 각 1회, `nop-stopped 1` |
| WARM 원인 바이트가 1, 혼합 POFF, 이전 PS_HOLD, 다른 키 활성 (각각) | 호스트 NOP 요청 0회, UFS MMIO 쓰기 0회 |
| 응답 시간 초과 후 HCE 정지 확인 | 도어벨·NOP 각 1회, `timeout-hce-off 1` |
| HCE가 켜진 채로 고착 | 도어벨·NOP 각 1회, `hold 1` |
| 목록 교체 후 도어벨 직전 설정 변경 | 호스트 요청은 1회, 도어벨·NOP 실행은 0회, `hold 0` |

판독 전용 후보는 정상·WARM·혼합·이전 원인·다른 키의 5개 두 번째 부팅에서 UFS MMIO 쓰기와 NOP가 모두 0회였다. 모든 가상 사례에서 QUERY·SCSI 명령은 0회였다. 호스트 원복 판정 시험은 정상 정지, HCE 정지, 보류, 응답 소실·절단·다른 nonce와 이른 Download 도착을 구분했다. 최초 판독 전용 호스트 점검은 컴파일러가 인라인한 함수의 독립 심볼을 찾다가 중단됐다. 실제 보드 함수 바이트를 직전 실기 후보와 비교해 재검증했다. 핸드오프 시험기의 임시 소켓 경로도 새 격리 환경에 맞춰 다시 실행했다.

**실기 보류 사유.** 독립 검토에서 공통 경계 3의 종전 PMIC 예외는 한 번의 판독 전용 부팅만 허용하며, 결합 실험은 경계 4의 복구 조건도 충족하지 못했다. `hold 1`, 목록 교체 후 `hold 0`, NOP 응답의 영구 소실에서는 UFS가 이전 메모리에 더 이상 DMA하지 않는다고 확인할 수 없다. NOP **이전**에 성공한 키 리셋과 Download 장치 출현만으로 **이후** 메모리 재사용의 안전성을 판단할 수 없다. 기존 실기 실행기에는 두 번째 키 안내 영수증 발행과 새 ACM 파일 디스크립터 인계도 연결되어 있지 않다. 결합 후보는 이 실패 상태에서도 쓸 수 있는 복구 경로가 검증되고 해당 실행기와 정확한 새 범위가 독립 검토되기 전까지 실기에 투입할 수 없다. 새 판독 전용 후보를 먼저 사용하려면 키 재부팅과 부팅별 판독을 포함하는 별도 입회 실행 범위가 필요하다.

비공개 후보·원시 프레임·QEMU UFS 추적·원복 시험·해시 목록은 `workspace/private/analysis/s20plus-y2q-pon-key-rehearsal-20261203/`에 보관했다. 결합 후보 원본은 `workspace/private/analysis/s20plus-y2q-key-nop-h0-20261202-r2/`에 있다.
