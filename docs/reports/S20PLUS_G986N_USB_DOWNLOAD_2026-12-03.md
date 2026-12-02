# S20+ 케이블 유지 USB와 명령 기반 Samsung Download

SM-G986N/y2q/IYC2에서 PMIC 키 원인·UFS NOP 실험보다 USB 연결과 소프트웨어 원복을 먼저 검증한다. 이 후보에는 블록 계층과 UFS 컨트롤러 드라이버가 없고 UFS 보드 노드는 비활성이다.

## S22+ 선례와 S20+ 구현

S22+ ML054는 재연결 안내 없이 첫 인증 응답을 받았고 호스트 명령으로 Download에 진입해 원본 Android로 복귀했다. 그 실행의 응답에는 스위치 쓰기 기록이 없었다. S20+ IYC2에서는 순정 보드 DT에서 GENI I²C 컨트롤러 `980000`과 MAX77705의 주소를 확인하고, 순정 커널의 `com_to_usb_ap`에서 opcode 6 및 값 9를 확인했다. 순정의 `download` 처리 테이블 값은 `0x15`였다. [S22+ ML054 실기 기록](S22PLUS_MAINLINE_ML054_UFS_ROUTE_RUN_2026-11-27.md)

S20+ 후보는 USB 가젯을 먼저 바인딩한다. 케이블에 VBUS가 있고 충전 포트 유형이 SDP/CDP이며 CC가 sink인 조건에서 UDC가 3초 동안 미연결인 경우, 스위치가 OPEN인지 확인한다. 같은 어댑터·상태·기한을 확인하고 COM_USB를 한 번 요청한다. opcode와 데이터를 쓴 뒤에도 확정 신호를 보내기 직전에 다시 확인한다. GENI가 I²C FIFO 모드로 사용 가능해야 한다. 후보에서 컨트롤러 펌웨어 적재 및 GPI DMA 분기는 거부된다. [S20+ USB 경로 코드](../../workspace/public/src/mainline/s20plus_y2q_h0/usb-control/route.h)

호스트는 원래 커넥터의 USB2 ACM에 빌드와 새 nonce를 묻는다. 후보의 부팅별 난수 응답을 같은 USB 세대에서 확인하고, 새 요청의 의도를 기록한 다음 Download 명령을 한 번 전송한다. 후보 PID 1은 정확한 PM8150 Gen2 primary의 기존 reason 바이트를 읽어 bit 0을 보존하고 7비트 reason을 설정한다. 전체 바이트 판독이 맞아야 `RESTART2("download")`에 도달한다. 성공 판정에는 같은 커넥터의 새 SuperSpeed Samsung Download, 원본 Magisk boot 1회 전송 및 새로운 Android 부팅의 루트 건강이 필요하다. 수동 복구는 별도 분기로 기록한다. [PM8150 판독·쓰기](../../workspace/public/src/mainline/s20plus_y2q_h0/usb-control/pon-download.inc) · [호스트 실행기](../../workspace/public/src/scripts/revalidation/s20plus_g986n_usb_download_f1.py)

## 호스트 검증

후보 AP `8d2b4572c9a48fb85da511907d88929b876f58a72951bfb535dbac8abe018bf4`와 원본 AP `1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2`는 각각 단일 `boot.img.lz4` 아카이브다. 실제 후보에서 꺼낸 PID 1을 고정 케이블·열린 스위치·PMIC 레지스터를 모델링한 ARM64 가상 기기에서 구동했다. 가상 케이블은 한 번도 재연결하지 않았다.

| 시험 | 결과 |
| --- | --- |
| 가상 스위치 OPEN 및 케이블 연결 | COM_USB 확정 1회, CONTROL1 판독값 9, USB2 응답, PMIC reason 쓰기·판독, 가상 기기 재부팅 |
| opcode 적재 후 지연 | COM_USB 확정 0회, 재부팅 0회 |
| I²C 어댑터 없이 이미 USB 연결됨 | 기존 연결에서 명령과 PMIC 판독을 거쳐 재부팅 |
| 틀린 반환 키 또는 틀린 부팅 challenge | PMIC 쓰기와 재부팅 모두 0회 |
| PMIC 쓰기 오류 또는 재판독 불일치 | 쓰기 시도 1회, 재부팅 0회 |

별도 시험에서 물리 보드용 Image의 6개 DT 인계 성공과 2개 잘못된 입력 거부를 확인했다. 실제 실행기의 숨겨진 자식·단일 tty 인계·부분 쓰기 재송신 금지를 시험했다. 구성된 원복 엔진에서 정상 도착, 기록 중단 2곳, 누락된 후보 관측, 이전 USB 세대, 다른 포트, 명령 없는 도착, 수동 대기의 8개 경우를 점검했다. 독립 검토에서 나온 초기 난수 미준비, mailbox 확정 기한과 Download 도착 기록 중단 문제를 수정한 뒤 최종 후보와 실행기를 검증했다. 모델은 실제 Samsung 부트로더를 실행하지 않는다.

## 12월 3일 첫 입회 실기

**결과는 `NO_PROOF_USB_COMMANDED_DOWNLOAD_ORIGINAL_RETURNED`다.** 원본 Android에서 Download 자동 진입은 성공했다. 후보 전송 뒤 180초 동안 빌드에 맞는 USB2 ACM이 나타나지 않았다. 케이블 재연결 안내와 호스트 질의·Download 명령은 각각 0회였다. 수동 Download 후 원본 AP 복구와 새 루팅 Android 건강 확인을 마쳤다.

| KST | 실행기 기록 |
| --- | --- |
| 02:49:47 | 원본 Android의 호스트 제어 후 초기 Samsung Download 도착 |
| 02:50:17 | 후보 boot 전송 1회 완료, 케이블 유지 관측 시작 |
| 02:53:17 | 180초 관측 종료. 후보 ACM 0바이트. 같은 커넥터의 USB2 포트에서 커널의 신규 USB 장치·descriptor·ACM 등록 기록이 각각 0건 |
| 02:54:02 | 복구 안내 후 같은 커넥터의 SuperSpeed Samsung Download 도착 |
| 02:54:17 | 원본 Magisk boot 전송 1회 완료 |
| 02:55:06 | 처음 관측한 원복 Android에서 새 부팅, 부팅 완료, UID 0, Magisk 30.7, SELinux Enforcing 확인 |
| 02:55:13 | 실험 종료, 실행 가드 해제. 후보와 승인 소비 |

원복 시 판독한 Samsung 로그 2,097,136바이트에서 이 후보의 창과 슬롯은 0개였다. 실기에서 Linux PID 1 도달, GENI 프로브 결과, MAX77705 스위치 쓰기, PMIC 사유 설정 중 어느 것도 확인할 수 없었다. 명령 전송 이전에 USB 열거가 관측되지 않았으므로 이 기록으로 후보의 Download 구현을 성공 또는 실패로 판정할 수 없다.

다음 후보에서 구분해야 할 첫 지점은 PID 1이 USB 경로 선택에 도달했는지, 거기서 GENI 어댑터와 스위치를 실제로 읽었는지다. 기존 후보의 상세 상태는 USB 질의 응답으로만 나가므로 이번과 같은 무열거에서 비어 있다. 같은 케이블을 유지한 채 이 구간을 판별하려면 USB와 독립적인 관측이 필요하다. 앞선 S22+의 성공과 이번 가상 기기의 성공은 이 누락을 채우지 않는다.

비공개 실행 기록은 `workspace/private/runs/s20plus-g986n-usb-download-f1/run-1796233728284110570/`과 대응 티켓에 있다. 원시 VM 기록, 양쪽 AP 검증, 호스트 커널 저널과 마감 영수증은 `workspace/private/analysis/s20plus-y2q-usb-download-20261203/`에 있다. 이 실행에서 다른 목표 기기에 보낸 명령은 0회다.
