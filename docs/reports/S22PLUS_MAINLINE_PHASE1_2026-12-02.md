# S22+ 메인라인 1차 정리 — Wi-Fi, UFS 부팅, 참관 실험

2026년 12월 2일 기준, SM-S906N/g0q FYG8 실기에서 RAM으로 부팅한 Debian은 개인 Wi-Fi를 통해 외부 HTTPS 응답을 받았다. 별도 실기에서는 UFS의 설치 파일을 읽고 검증했다. 두 기능을 하나의 서버 부팅으로 연결하는 다음 이정표는 **UFS의 설치된 init을 PID 1로 확인하고, 같은 부팅에서 Wi-Fi LAN의 다른 기기로 SSH 접속하는 것**이다.

## 실기에서 어디까지 확인했나

| 기능 | 확인한 결과 | 남은 확인 |
| --- | --- | --- |
| 초기 부팅과 USB 접속 | 메인라인 커널과 RAM의 Debian SysVinit이 부팅됐다. USB NCM으로 비특권 SSH 접속과 서비스 시작·종료를 검증했다. | 설치된 UFS 루트에서의 LAN SSH. [RAM SSH 실기](S22PLUS_MAINLINE_ML028_RUN_2026-11-05.md) |
| Wi-Fi | RAM Debian에서 관리형 `wlan0`이 생겼고 WPA2-PSK 연결, DHCP, 게이트웨이 응답을 확인했다. 별도 실기에서 같은 연결을 통해 공개 DNS 응답과 인증된 HTTPS HEAD 응답을 받았다. | 같은 UFS 부팅에서의 네트워크 기동, 장시간 가용성 및 재접속. [무선 연결 실기](S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#did-reserving-control-buffers-bring-up-wi-fi-on-the-handset) · [인터넷 실기](S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#can-the-mainline-station-reach-a-public-https-endpoint) |
| UFS와 설치된 Debian | `native_data`의 ext4를 읽고 9,007개 기준 항목을 검사했다. 별도 쓰기 실험에서는 지정된 마커를 기록하고 다시 읽었다. 첫 읽기 전용 루트 전환은 `EBUSY`를 보고했고, 설치된 PID 1은 미확인이다. | 한 번 마운트한 파일시스템을 실제 루트로 전환. [UFS 마커 실기](S22PLUS_MAINLINE_ML069_UFS_NATIVE_WRITE_PASS_2026-11-29.md) · [PID 1 실기](S22PLUS_MAINLINE_READONLY_PID1_RUN_2026-12-02.md) |

## Wi-Fi가 동작하기까지

1. **PCIe 장치 발견과 드라이버 초기화를 따로 관측했다.** 실기에서 무선 칩과 펌웨어 부팅은 확인됐지만 첫 MAC 주소 조회가 완료되지 않아 무선 인터페이스 등록에 도달하지 못했다. 대기를 2초에서 6초로 늘려도 결과는 같았다. [초기화 로그](S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#which-operation-failed-on-the-diagnostic-handset-boot) · [대기 시간 비교](S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#did-six-seconds-allow-the-handset-to-finish-the-first-mac-query)
2. **실기에서 측정한 수신 버퍼 수요를 VM에 반영했다.** 펌웨어가 데이터 버퍼 1,535개를 요청했다. 드라이버가 공유 ID 1,024개 중 데이터에 1,023개, 이벤트에 1개를 사용해 제어 응답용 버퍼가 0개였다. 같은 수요를 준 VM에서 제어용 ID를 남겼을 때 첫 조회가 완료됐다. [실기·VM 비교](S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#did-the-physical-s22-exhaust-its-first-ioctl-response-buffers)
3. **변경 효과를 다음 실기에서 확인했다.** 데이터 버퍼 상한을 1,007개로 낮추자 이벤트와 제어 응답용 버퍼가 각각 8개 확보됐다. 첫 조회가 끝나고 `wlan0`이 등록됐으며 게이트웨이가 응답했다. 외부 인터넷은 별도 단건에서 DNS와 HTTPS 소켓을 모두 `wlan0`에 묶어 검증했다. [드라이버 변경 전후](S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#did-reserving-control-buffers-bring-up-wi-fi-on-the-handset) · [DNS와 HTTPS](S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#can-the-mainline-station-reach-a-public-https-endpoint)

## 참관하면서 실험을 계속하는 방식

되풀이하는 단위는 **질문 하나 → 기존 기록·VM 대조 → 후보 준비·검토 → 참관 실기 → 보고서 회수·즉시 복구 → 결과 판정 → 다음 질문**이다. Wi-Fi의 경우 첫 실기에서 얻은 버퍼 수요가 다음 VM의 입력이 됐고, VM에서 고친 할당 방식이 다음 실기의 유일한 드라이버 변경이었다. UFS의 경우에는 실기에서 발생한 `EBUSY`를 보고 VM에 독점 점유 절차를 추가했다. VM에서 그 현상은 재현됐지만, 실기 보고서에는 실패한 시스템 호출이 남지 않았다. [UFS 재현 결과](S22PLUS_MAINLINE_READONLY_PID1_RUN_2026-12-02.md#why-the-vm-could-pass)

| 시점 | 실제 운용 방식 |
| --- | --- |
| 실기 전 | 직전 실행의 원본 Android 복구와 정상 상태를 확인한다. 이번 질문에 맞는 후보와 원본 복구본, Odin 검사, 장치 식별, 남은 승인 시간·횟수를 기존 실행기가 확인한다. 참관자는 물리 복구가 필요할 때 대응할 수 있도록 함께 있는다. |
| 실기 중 | Wi-Fi 후보는 같은 부팅의 열거·스테이션·링크·트래픽 보고서 **4개**, 설치 PID 1 후보는 UFS·전환 보고서 **2개**를 회수한다. 검증된 음성 결과도 정상 복귀를 시작할 수 있다. 해당 후보의 보고서가 모두 검증되면 원래 연결에서 Download 복귀를 요청한다. 555초 타이머는 보고가 끊길 때를 위한 비상 시도다. |
| 복구 후 | 원본 Android 전송과 새 부팅의 정상 상태를 확인하고 실행을 닫는다. 연구 결과와 복구 결과를 따로 기록한다. 이번 PID 1 실기는 연구 결과 `NO_PROOF`, 복구 결과 `ANDROID_CLOSED_HEALTHY`였다. |
| 다음 회차 | 현재 승인 범위 안에 다음 후보가 있고, 해당 시리즈의 계속 조건·참관·남은 예산을 충족하면 같은 승인으로 이어간다. 참관 중단, 예산 만료, 불확실한 전송·복구는 새 실기의 중지 조건이다. 결과 분석과 VM 작업은 계속할 수 있으며, 이미 소비된 후보는 다시 보내지 않는다. |

**한 번의 승인으로 실제 어디까지 반복했나.** Wi-Fi 시리즈는 생성 후 최대 2시간, 최대 3회였고 각 회차에 1,800초가 온전히 남아 있어야 했다. 첫 회차에서 응답 버퍼 고갈을 확인하고, 두 번째 회차에서 게이트웨이 응답이라는 목표에 도달해 세 번째 슬롯을 닫았다. 외부 인터넷 시험은 별도 1회 승인을 사용했다. 읽기 전용 PID 1 시험 역시 별도 1회로 종료됐다. 장시간 연구는 이런 유한한 시리즈를 이어 가는 방식이며, 후속 시리즈나 범위 변경에는 그에 맞는 승인이 필요하다. [Wi-Fi 시리즈 계약](../operations/S22PLUS_MAINLINE_WIFI_STATION_V1.md#attended-wi-fi-research-cycle) · [인터넷 단건](../operations/S22PLUS_MAINLINE_WIFI_INTERNET_V1.md) · [PID 1 단건](../operations/S22PLUS_MAINLINE_RO_PID1_V1.md)

### 회차가 끝난 뒤의 기본 동작

참관 연구에는 고정된 총 회차를 두지 않는다. 한 기능이 성공하면 다음 통합 목표로 넘어가고, 예상한 실패나 `NO_PROOF`가 나오면 원본 Android의 정상 복귀를 확인한 뒤 원인 분석과 비교 실험을 이어간다. 같은 결과가 반복되면 가설이나 관측 지점을 바꾼다.

- **다음 실기가 이미 승인 범위 안에 있으면** 직전 기록에서 바꿀 점을 정하고 후보 검증을 마치는 대로 남은 슬롯으로 진행한다. 같은 범위의 유효한 승인을 회차마다 다시 묻지 않는다.
- **승인이나 참관이 끝나면** 새 기기 조작을 멈춘다. 기록 분석, VM 대조, 다음 후보 준비는 계속하고, 새 실기 승인이 필요한 시점에 해당 작업의 승인문을 제시한다.
- **전송 여부나 복구 상태가 불확실하면** 기록을 보존하고 기존 실행기에 허용된 복구를 우선한다. 불확실한 전송을 재시도하지 않는다. 사용자가 중지를 요청하거나, 전체 목표를 달성하거나, 결정 또는 새 증거 없이는 가능한 작업이 없을 때 연구를 멈춘다.

## 다음 통합 부팅의 성공 기준

먼저 RAM에서 커널을 기동하고, 식별한 `native_data`를 `/newroot`에 **한 번만 읽기 전용으로 마운트**하는 설계를 VM에서 대조한다. 검사한 마운트를 그대로 `/`로 넘긴 뒤, 실기에서 PID 1의 루트와 실행 파일이 해당 UFS의 루트와 설치된 init에 각각 일치하는지 확인하는 것이 첫 기준이다. 다음 기준은 같은 부팅에서 Wi-Fi에 연결하고 다른 LAN 기기가 SSH로 인증한 뒤 그 세션의 루트를 확인하는 것이다. 상시 운용을 위한 쓰기 범위, 재부팅 후 서비스 복원과 장시간 복구 설계는 그 뒤의 과제다. 기존 VM의 `media-procfd1` 원본 보고서와 복귀 ACK를 다시 확인했다. 가상 장치 번호와 첫 블록 해시를 제공한 조건에서 검사한 마운트가 실제 PID 1의 루트가 됐고, 서명된 관측 시각은 68.597초였다. 이어서 대조할 부분은 실기 커널이 검사용 ext4 마운트를 따로 만들지 않고도 정확한 파티션 번호와 쓰기 차단 상태를 RAM 쪽에 넘기는 경로다. 이 통합 경로는 아직 실기 검증 전이다. [VM 매체 경로 검증](S22PLUS_MAINLINE_READONLY_PID1_HANDOFF_H0_2026-12-02.md)
