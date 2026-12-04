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

## USB가 열거되지 않을 때의 경로 진단 후보

새 후보 AP `2cbc0ce4df32dccd78e305e3e4925a5f38611527dbabfaf3493f9ef0fc7617aa`는 케이블을 유지한 채 같은 스위치 전환과 호스트 Download 절차를 시험한다. 후보의 PID 1이 UDC를 기다리기 전부터 기존 Samsung 예약 RAM에 단계와 관측값을 기록한다. GENI 어댑터를 열었는지, 지원하는 칩을 확인했는지, CONTROL1을 읽었는지와 그 바이트, mailbox 쓰기가 어디까지 반환했는지, 독립 재판독값을 구분한다. 원본 Magisk로 돌아온 첫 Android가 기존 `/proc/last_kmsg`를 기기에서 판독해 인증된 결과를 최대 256바이트로 보낸다. 후보 USB가 한 번도 열거되지 않아도 이 판독을 할 수 있다. [후보 빌드](../../workspace/public/src/mainline/s20plus_y2q_h0/usb-route-receipt/build.py) · [원복 판독기](../../workspace/public/src/mainline/s20plus_y2q_h0/usb-route-receipt/reader.py)

| ARM64 가상 기기에서 만든 조건 | 원복 형식으로 회수한 결과 |
| --- | --- |
| 배포용 커널과 PID 1, UDC 없음 | PID 1 진입과 UDC 대기 |
| UDC는 있고 GENI 어댑터가 없음 | 경로 선택 진입, 어댑터 없음 |
| 케이블 고정, OPEN | 전환 전 `0x3f`, 쓰기 opcode 응답 바이트 `0x09`, 별도 CONTROL1 재판독 `0x09` |
| opcode 적재가 기한을 넘김 | 전환 전 `0x3f`, opcode 적재 응답, 확정 신호 0회, 재판독값 없음 |
| 예약 RAM의 기록 조건 불충족 | 완전한 2,097,136바이트 스냅샷에서 `no_record` |

각 결과는 한 슬롯에서 검증된 한 시점의 값이다. 직전 단계만 남으면 이후 전환 여부는 미상이다. 실물에서 중간 리셋 또는 원복 과정이 창 전체를 지우면 원인도 미상으로 남는다. 다운로드 자동 진입은 별도로 같은 USB2 세대의 인증 응답과 명령, 물리 조작 전의 새 Samsung Download, 원본 전송과 새 루트 건강이 필요하다.

단일 boot 멤버를 확인하고, 6개 보드 인계와 2개 거부 입력, 7개 USB·PMIC 프로토콜 경우, 구성된 원복 실행기의 8개 분기를 검사했다. 후보와 실행 범위를 독립 검토하고 개정 84에 채택했다. 실제 저장소의 실행기가 USB를 숨긴 환경에서 활성 검증을 통과했다. 비공개 빌드와 결과는 `workspace/private/analysis/s20plus-y2q-route-receipt-final-20261203/`에 있다. [입회 실행기](../../workspace/public/src/scripts/revalidation/s20plus_g986n_usb_route_receipt_f1.py) · [실기 범위](../operations/targets/S20PLUS_G986N_TARGET_CONTRACT.md#s20-attended-usb-route-diagnostic-successor)

티켓 준비에서 호스트 재부팅 후의 옛 커넥터 식별값이 거부됐다. 보존한 커넥터 기록과 비교해 물리 경로, USB2·SuperSpeed 포트와 양쪽 허브 버전이 같고 Type-C 커넥터 inode만 달라진 점을 확인했다. 앞선 실기의 정확한 SuperSpeed Download 도착과 원본 복구를 다시 대조하고, 현재 호스트 세대의 정확한 값에 묶은 실행기를 별도 독립 검토·활성화했다. ADB 인벤토리 첫 조회가 멈춘 뒤 ADB 서버가 떠 있는 상태에서 준비 단계를 다시 수행했다. 04:10:37 KST에 직전 원복과 같은 기기·포트·Android 부팅, Magisk 30.7, UID 0과 SELinux Enforcing이 확인되어 900초 티켓이 발급됐다. 준비 중 후보 전송, 재부팅, Download 명령은 각각 0회였다.

## 07:55 KST 케이블 유지 진단 실기

후보 `2cbc0ce4…`를 한 번 전송했다. 180초 동안 같은 커넥터의 후보 USB2 ACM 응답은 0바이트였다. 호스트 커널 기록에서도 그 구간의 USB2 신규 장치, descriptor, 열거 오류, ACM 등록은 각각 0건이었다. 호스트는 후보 질의와 Download 명령을 보내지 않았다. 원본 Android에서 처음 Download 모드로 들어가는 경로는 성공했다.

| KST | 관측 |
| --- | --- |
| 07:55:15 | 원본 Android에서 호스트가 요청한 첫 Samsung Download 도착 |
| 07:55:43 | 후보 전송 완료, 케이블 유지 관측 시작 |
| 07:58:47 | 후보 관측 종료 후 수동 Download 복구 안내 |
| 07:59:20 | 같은 커넥터에서 수동 SuperSpeed Download 도착 |
| 07:59:38–07:59:40 | 원본 Magisk AP 1회 전송 시도. Odin은 100% 및 Close Connection을 출력하고 종료코드 0, stderr 0바이트로 끝났다. |
| 08:00:17 | 같은 기기와 포트에서 다른 부팅 ID의 Android, UID 0, Magisk 30.7, SELinux Enforcing 확인 |

**원본 전송 확인 기록이 누락되어 실행 가드는 유지된다.** 실행기는 원본 결과를 `odin_device_session_failure_or_unknown`, `replay_permitted=false`로 저장했다. 호스트 로그에는 07:59:40.109에 전송 프로세스 정리가 끝난 뒤 07:59:40.150에 USB가 끊기고 07:59:40.247에 불확실 결과가 기록됐다. 저장된 Odin 출력 자체는 기존 성공 판독기를 통과한다. 실기에서 저장한 예외 정보는 `B0F1Error` 클래스까지다.

호스트 재현에서 전송 후 사라진 USB 노드의 `FileNotFoundError`가 P0 검사에서 `B0F1Error`로 바뀌어 바깥 전송기의 정상적인 ‘노드 없음’ 분기에 도달하지 못했다. 이 경로는 실기 시간 순서와 일치한다. 실기 예외의 세부 원인은 확정할 수 없다. [전송 후 검사](../../workspace/public/src/scripts/revalidation/s20plus_g986n_boot_recovery_canary_b0_f1.py#L4017) · [P0 USB 식별 검사](../../workspace/public/src/scripts/revalidation/s20plus_g986n_p0_pid1_odin_f1.py#L5857)

실행기는 첫 원복 건강 기록을 남긴 뒤 원본 전송 증명 검사에서 멈췄다. 후보 전 기준 로그는 2,097,136바이트 전체에서 해당 기록 0건이었다. 원복 로그 판독은 시작되지 않아 이번 실물의 PID 1, GENI 및 MAX77705 값은 미측정이다. 현재 실행의 후보와 원본 전송 시도는 모두 소비됐으며 가드와 원시 기록을 보존했다. 실기 기록은 `workspace/private/runs/s20plus-g986n-usb-route-receipt-f1/run-1796252050076040770/`, 호스트 대조와 파일별 해시는 `workspace/private/analysis/s20plus-y2q-route-receipt-final-20261203/close-run-1796252050076040770/`에 있다.

## 케이블 유지·분리·재연결 비교 준비

S20+ IYC2용 단일 boot AP `a89ef3f1c2786a8cb5b40e43c3011da541a87c7c835168a7711a30afd52d34d0`를 만들었다. 같은 부팅의 PID 1이 처음 상태, VBUS 소실과 CC 분리, VBUS 복귀와 CC sink, 이후 USB 설정 완료 시점을 RAM에 저장한다. 최대 120초, 480회 표본 이내에서 측정한다. 지원 칩과 전용 버스가 확인된 경우에만 CONTROL1 읽기 opcode 5를 최대 네 번 요청한다. 응답이 불확실하면 남은 mailbox 요청을 중단한다. USB 경로 쓰기, PMIC Download 및 UFS 접근은 이번 비교 후보의 기능에서 제외했다. [폰 쪽 관측기](../../workspace/public/src/mainline/s20plus_y2q_h0/cable-compare/observe.h)

처음부터 USB가 구성된 가상 기기에서는 분리 뒤 새 USB 장치가 정상 열거됐어도 이전 tty 파일을 쥔 후보에서 보고가 끊겼다. 응답용 tty를 관측 이후에 열도록 바꿔 동일 조건의 실제 ARM64 PID 1로 다시 시험했다. 각 표본의 시간은 게스트 단조 시계 기준이다. 호스트 질의는 실제 비교 시 입회자의 한 번의 재연결 완료 뒤 동일 커넥터의 새 세대에서 시작해야 한다. 빌드·nonce·응답 세대를 확인하고, 처음부터 USB 장치가 있었으면 이전 세대와 구분한다. 처음 장치가 없었다면 호스트 빈 포트 관측이 필요하다. 폰과 호스트 시간의 일치는 근사치이므로 물리 분리·재연결은 호스트 포트 관측과 입회 기록으로 대조한다. [응답 판독](../../workspace/public/src/mainline/s20plus_y2q_h0/cable-compare/wire.py)

| ARM64 USB 모형 입력 | 최종 AP의 PID 1에서 회수한 결과 |
| --- | --- |
| 처음 미연결, 분리 뒤 USB 경로로 복귀 | CONTROL1 `3f / 00 / 09 / 09` |
| 처음부터 USB 구성, 실제 가상 포트 분리·새 장치 열거 | UDC `configured / not attached / default / configured`, 새 tty에서 네 표본 회수 |
| CONTROL1이 줄곧 USB | `09 / 09 / 09 / 09` |
| 첫 mailbox opcode echo 오류 | 추가 mailbox 요청 0회, CONTROL1 네 값 모두 미확인 |
| GENI 어댑터 없음 | 55초 뒤 부분 응답, CONTROL1 미확인 |

이 값들은 모형이 입력한 스위치 상태다. 물리 S20+ 전환값은 아직 미측정이다. 배포용 인계 6종과 거부 입력 2종을 확인했다. 직전 호스트 전송 확인 문제에는 **전송 뒤의 정확한 ENOENT**만 정상 장치 소멸로 처리하는 전용 수정안을 기존 코드에 대입해 7개 경우를 시험했다. 변경된 단말·권한 오류·I/O 오류가 성공이 되지 않음을 확인했다. 수정안과 비교 후보는 호스트 검증 단계이며 소비된 실행기에는 적용하지 않았다. 비공개 결과는 `workspace/private/analysis/s20plus-y2q-cable-return-tty-20261203/qualification-final.json`에 있다. [전송 후 검사 시험](../../workspace/public/src/mainline/s20plus_y2q_h0/cable-compare/postcheck.py)

직전 부팅의 현재 BOOT를 확인하는 별도 입회 D0를 독립 검토하고 준비했다. 해당 실행의 가드·원본 AP·Android 부팅·시리얼·포트가 맞을 때만 정확한 64 MiB BOOT를 열린 읽기 전용 fd로 기기 안에서 한 번 해시한다. 호스트에는 원본과의 일치 여부만 남긴다. 일치해도 직전 Odin 전송 완료, 최초 원복 로그, 가드 해제나 새 F1 승인을 뜻하지 않는다. 이 준비에서 기기 명령은 0회다. 현재 실기 선행 단계는 이 판독의 1회 승인이다. [판독 범위](../operations/targets/S20PLUS_G986N_TARGET_CONTRACT.md#s20-current-boot-comparison-for-the-december-3-route-incident) · [판독 실행기](../../workspace/public/src/scripts/revalidation/s20plus_g986n_route_incident_boot_d0.py)

## 08:42 KST 현재 BOOT 비교 실기

승인 유효시간 안에 기기·포트·부팅 사전 검사를 거쳐 08:42:15 KST에 단일 판독 의도를 저장하고 루트 명령을 전송했다. 비공개 `workspace/private/runs/s20plus-g986n-route-incident-boot-d0/capture.json`은 명령 종료코드 1, 표준출력 0바이트, 표준오류 51바이트를 기록했다. 시간 초과는 없었다. 이 판독 범위는 오류의 길이와 해시만 보존하므로 어느 검사에서 종료됐는지, BOOT 읽기까지 도달했는지는 미확인이다. 일치·불일치 결과가 없어 원본과의 동일성은 판정할 수 없다. 단일 판독 기회는 소비됐고 기존 실기 가드는 유지됐다. 추가 판독·전송·재부팅은 0회다.

## BOOT 비교가 멈춘 단계와 재확인 준비

08:42 판독의 실패 지점을 **열린 BOOT 파일의 장치 번호 검사**로 좁혔다. 호스트에서 보관된 IYC2 ARM64 셸과 Toybox를 실행했다. Android 속성·루트 상태·블록 메타데이터는 모형으로 공급하고, 원본 AP에서 압축을 푼 64 MiB boot 이미지를 일반 파일로 제공했다. 셸이 fd 3을 열고 자체 검사까지 통과한 뒤, 자식 명령 `stat -Lc '%t:%T' /proc/self/fd/3`에서 종료코드 1, 표준출력 0바이트, 표준오류 51바이트가 나왔다. 표준오류 SHA-256 `594416db8548e86b6740d69ca457c061a58b0936fa60039e631140d71e488a51`은 직전 실기 기록과 일치한다. `/proc/self`는 그것을 보는 프로세스 자신을 가리킨다. 모형에서 자식인 stat은 셸 전용 fd 3을 상속하지 못했고 해시 명령에 도달하지 못했다. 실기 V1 자체에는 단계 표식이 없다.

후속 판독은 셸이 검증한 fd 3을 자식의 표준입력으로 복제하고 `stat -Lc '%t:%T' /proc/self/fd/0 <&3`로 장치 번호를 확인한다. SHA-256도 같은 열린 fd에서 계산한다. 실제 ARM64 셸 시험에서 원본 이미지의 일치와 다른 64 MiB 이미지의 불일치를 각각 확인했다. 대상·노드·fd·해시·최종 부팅 등 29개 단계의 순서가 맞아야 결과를 채택한다. 실패 시 호스트 단계와 마지막으로 **진입한** 기기 단계, 종료코드와 출력 길이·해시를 비공개로 남긴다. 기기 표식을 받기 전에 끊기면 호스트 단계까지만 알 수 있다. 잘린 출력, 순서 오류, 시간 초과, 사후 부팅 변경은 비교 결과로 채택하지 않는다. [후속 판독기](../../workspace/public/src/scripts/revalidation/s20plus_g986n_route_incident_boot_staged_d0.py) · [재현 시험](../../tests/test_s20plus_route_incident_boot_staged_d0.py)

후속 D0는 독립 검토와 호스트 활성 확인을 마쳤다. 기존 미확인 결과와 가드를 유지하며, 별도의 900초 입회 승인 뒤 같은 원복 부팅에서 BOOT를 한 번만 비교한다. 이번 준비의 기기 명령은 0회다. [실기 범위](../operations/targets/S20PLUS_G986N_TARGET_CONTRACT.md#s20-staged-current-boot-comparison-after-the-december-3-fd-check)

## 09:01 KST 현재 BOOT 일치 확인

09:01:52 KST에 승인된 읽기 전용 비교를 완료했다. 같은 S20+ 원복 부팅에서 현재 BOOT 64 MiB의 SHA-256이 원본 Magisk boot와 일치했다. 열린 파일의 장치 번호 검사를 포함한 29개 표식이 순서대로 도착했고, 루트 명령은 종료코드 0, 표준오류 0바이트로 끝났다. 사후 부팅·포트·기기 검사도 통과했다. 전송과 재부팅은 0회였다. 직전 Odin 전송 확인 기록과 첫 원복 로그는 여전히 미확인이며 기존 실행 가드는 유지됐다. 비공개 결과는 `workspace/private/runs/s20plus-g986n-route-incident-boot-staged-d0/result.json`에 있다.

## 기존 실기 마감과 케이블 비교 실기 준비

09:07 KST에 운영자의 마감 지시에 따라 기존 실행의 잠금을 해제했다. 당시 원본 전송의 완료 여부와 첫 원복 로그는 미확인으로 보존했다. 이전 실행의 전송 시도는 각각 한 번으로 마감됐다. 기기에 추가 전송한 횟수는 0회다. [마감 실행기](../../workspace/public/src/scripts/revalidation/s20plus_g986n_route_incident_close.py)

새 실행기는 처음 연결된 후보 세대 또는 빈 포트를 기록하고, 화면에 재연결 안내가 표시된 뒤 두 포트의 빈 상태와 운영자의 재연결 완료를 확인한다. 이때 관측한 새 세대를 tty 열기 직전과 질의 직전에 다시 확인한다. USB를 숨긴 실행 환경에서 실제 권한 검사 안쪽에 원복 후 ENOENT 처리가 설치됐음을 확인했다. 가상 기기가 생성한 원본 응답으로 호스트 소켓을 시험해 한 번의 질의에서 네 표본을 판독하고, 포트 세대가 달라진 경우 전송이 0회임을 확인했다.

독립 검토 결과는 PASS_GO이며 활성 실행기 SHA-256은 `6913f18fe628d34580cc7c2f240759285937ae30b9a191eadbca1eaeca9d8ba5`이다. 09:16 KST에 실제 S20+의 루트·부팅·포트와 원복 경로를 확인하고 새 입회 실기표를 발급했다. 비교 중에는 케이블을 유지하다가 화면 안내 때 폰 쪽을 세 초간 분리하고 재연결한다. 관측이 끝나면 수동 Download 진입, 원본 한 번 복원, 루트 확인 순서로 마감한다. 준비 시점의 후보 전송 횟수는 0회다. [실기 실행기](../../workspace/public/src/scripts/revalidation/s20plus_g986n_cable_compare_f1.py)

## 09:21 KST 케이블 비교 실기

| 시각 KST | 실기 관측 |
| --- | --- |
| 09:19:25 | 호스트 명령 후 케이블을 유지한 상태에서 원본 Android가 Samsung Download로 진입했다. |
| 09:21:20 | 후보 boot 단일 전송 완료. 30초 뒤 원래 커넥터의 USB2와 SuperSpeed 양쪽 모두 비어 있었다. |
| 09:21:51–09:22:10 | 재연결 안내 표시, 호스트 빈 포트 관측, 운영자 완료 응답 순으로 기록됐다. 같은 커넥터에서 돌아온 후보의 USB2 ACM 세대를 선택했다. 초기 호스트 포트가 이미 비어 있었으므로 빈 상태 기록만으로 케이블을 뽑은 시각을 정할 수 없다. |
| 09:22:51 | 후보 PID 1의 준비 메시지 126바이트를 확인했다. 74바이트 질의 한 번에 빌드·nonce·USB 세대가 일치하는 103바이트 응답을 받았다. |
| 09:25:15–09:26:09 | 수동 Download 도착을 확인하고 원본 Magisk boot 단일 전송을 완료했다. |
| 09:26:58–09:27:06 | 원본 Android의 Magisk 30.7, UID 0, SELinux Enforcing 확인. 실행기가 부분 관측으로 마감하고 잠금을 해제했다. |

게스트 시각 5.257초의 첫 UDC 상태는 `not attached`였다. 55.267초에 보낸 응답은 `partial / no-adapter`였고, BC·CC·CONTROL1 판독값은 없었다. 후보는 첫 15초 동안 정해진 GENI 어댑터 경로를 찾고 장치 열기를 시도한다. 이번 응답은 경로 부재, 경로 불일치, 열기 실패를 구분하지 않는다. 실제 전송한 DT에서 `i2c0`은 예상된 `i2c@980000`을 가리키며 상위 컨트롤러와 해당 버스는 모두 enabled다. 후보 커널에는 GENI I²C와 문자 장치 드라이버가 내장돼 있다. 남은 확인 지점은 실기 부팅 시 해당 컨트롤러가 언제 등록되고 어느 단계에서 열기에 이르는지다.

원복 후 예약 로그에는 이 후보의 기록이 없었다. 두 전송은 각각 1회이며 후보에서 Download 명령, PMIC 사유 변경, UFS NOP는 각각 0회다. 비공개 실행 및 티켓은 `workspace/private/runs/s20plus-g986n-cable-compare-f1/`의 `run-1796257000718255183`과 대응 티켓에 있다. 최종 판정은 `PARTIAL_CABLE_COMPARISON_ORIGINAL_RETURNED`이다.

## IYC2 펌웨어와 전송된 후보에서 확인한 GENI 초기화 순서

실기 후 호스트에서 후보 AP의 해시를 전송 기록과 맞추고, 단일 LZ4 멤버를 풀어 64 MiB boot와 그 안의 ARM64 Image를 보관본과 바이트 단위로 대조했다. 그 Image의 명령어를 System.map으로 식별했다. 순정 IYC2와 원복용 Magisk 커널은 각각의 보존된 해시로 확인했고, 아래에서 비교한 순정 함수 여섯 개의 기계어는 원복 커널에서도 같았다. 이번 분석에서 기기에 보낸 명령은 0회다.

| 확인 대상 | 바이너리 또는 장치 트리에서 얻은 결과 |
| --- | --- |
| 실제 버스와 핀 | 여섯 순정 보드 DT와 각 후보 인계 DT에서 컨트롤러 기본 주소 0x980000, 범위 0x4000, IRQ 명세의 SPI 번호 601, 데이터 핀 GPIO28·29의 qup0 설정이 일치했다. 순정에는 MAX77705가 0x66 자식으로 있고, 후보는 i2c0 별칭으로 같은 컨트롤러를 지정한다. 후보 PID 1은 i2c-dev를 통해 어댑터에서 직접 칩을 식별한다. |
| 순정 GENI | 순정의 geni_i2c_probe는 함수 시작 기준 +0x5b8에서 i2c_add_adapter를 호출한다. 프로토콜이 I²C인지 검사하고 FIFO 사용 가능 여부에 따라 분기하는 코드는 geni_i2c_runtime_resume에 있다. FIFO 비활성 입력에서는 전송 모드 2를 선택하는 호출로, 활성 입력에서는 TX FIFO 깊이 확인 경로로 진행했다. |
| 실제 후보 GENI | 후보의 geni_i2c_probe는 IRQ, 인터커넥트 대역폭 및 클록·핀 준비 후 Y2Q 전용 검사에 들어간다. 프로토콜이 3이고 FIFO 사용이 가능해야 해당 검사를 통과한다. 다른 프로토콜이거나 FIFO가 비활성이면 ENODEV로 끝난다. 어댑터 등록 호출은 이보다 뒤인 +0x4b4에 있다. 이 검사를 통과해도 FIFO 깊이와 어댑터 등록 자체 등 후속 단계가 남는다. [후보 드라이버 변경](../../workspace/public/src/mainline/s20plus_y2q_h0/usb-control/board.patch) |
| 부트 펌웨어 | 해시를 확인한 IYC2 BL의 qupv3fw.elf에서 프로토콜 3(I²C), FW 버전 0x0103, 설정 버전 9의 유효 범위 내 ELF 세그먼트를 확인했다. devcfg.mbn에서 장치 이름과 속성 포인터를 따라가면 두 데이터 구간 모두 기본 qupac 표의 SE0은 프로토콜 3, FIFO 허용 및 펌웨어 로드 플래그 1이다. 별도 이름 qupac/15의 SE0은 프로토콜 4, FIFO 허용 0이다. 이 실행에서 선택된 표와 인계 시점의 레지스터 값은 미확인이다. 필드 해석은 Qualcomm이 공개한 구조 설명과 대조했다. [Qualcomm QUP v3 설정 필드](https://docs.qualcomm.com/bundle/publicresource/topics/80-70020-8SC/references.html) |
| 순정 USB 스위치 | 순정 MUIC 종료 함수에서 com_to_open 호출을 확인했다. OPEN과 USB_AP 함수는 각각 0x3f, 0x09를 준비하고 조건이 맞으면 opcode 6의 쓰기를 요청한다. 상태 플래그에 따라 요청을 건너뛰는 분기도 양쪽에 있다. 호출 경로만으로 후보 부팅 때의 실제 스위치 값은 정할 수 없다. |

보관된 실제 ARM64 명령 분기를 호스트에서 재실행했다. 후보는 Y2Q 조건에서 I²C·FIFO 활성 입력만 다음 검사로 갔고 I²C·FIFO 비활성, 미설정 프로토콜, 다른 프로토콜 입력은 모두 ENODEV였다. 순정은 FIFO 상태에 따라 위의 두 경로로 나뉘었다. 입력은 모형값이며 09:21 실행의 레지스터 측정값은 없다. 추출기, 디스어셈블리, 표 해석과 재현 결과는 비공개 분석 디렉터리 `workspace/private/analysis/s20plus-y2q-cable-return-tty-20261203/geni-static-audit/`에 보관했다.

다음 측정은 드라이버가 이미 읽는 값을 재사용할 수 있다. 먼저 상위 QUP가 자식 장치를 생성했는지, 해당 I²C probe가 시작됐는지와 마지막 단계·반환값을 기록한다. 이미 도달한 분기에서만 프로토콜과 FIFO 판정을 기록한다. 어댑터 등록까지 성공했다면 PID 1에서 of_node 경로 해석·비교와 장치 열기의 결과를 구분한다. 이렇게 하면 재연결 후 이미 검증한 응답 한 번으로 커널 초기화 실패와 사용자 공간 식별 실패를 가를 수 있다. [현재 PID 1의 어댑터 탐색](../../workspace/public/src/mainline/s20plus_y2q_h0/cable-compare/observe.h)

## QUP0와 SE0의 등록 단계 관측

S22+의 앞선 실기는 케이블이 연결된 채 MAX77705의 OPEN을 읽고 USB_AP 전환 후 같은 부팅에서 configured 및 0x09를 확인했다. S20+는 재연결 뒤 PID 1 응답을 받았지만 스위치까지 접근하지 못했다. IYC2 순정과 후보의 GENI 등록 순서도 다르다. 따라서 S20+의 다음 실기는 스위치를 조작하기 전에 **상위 QUP0가 SE0 자식을 만들었는지, SE0가 어디서 어떤 결과로 끝났는지**를 확인한다. [S22+ 실기 대조](S22PLUS_MAINLINE_MAX77705_ROUTE_RUN_2026-11-26.md)

후보는 앞선 실기와 동일한 DT와 커널 설정을 사용한다. QUP0·SE0 드라이버가 진행한 단계와 반환값을 각각 RAM 한 단어에 남긴다. 프로토콜과 FIFO는 기존 드라이버의 판독을 이용한다. 첫 FIFO 검사와 원래의 두 번째 판독 사이에 사용 가능 상태가 바뀌면 SE0에서 GPI 설정 전에 중단하고 이를 별도 단계로 남긴다. 각 단어는 가장 최근의 커널 probe 시도를 나타낸다. 지연된 probe가 새로 시도되면 다음 관측에서 값이 달라질 수 있다.

PID 1은 게스트 시각 5초부터 첫 표본을 저장하고, 같은 후보의 새 USB 세대에서 인증된 질의가 오면 두 번째 표본을 보낸다. 두 표본 모두 어댑터 등록 성공이 기록된 경우에만 OF 경로와 문자 장치 신원을 검사하고 읽기 전용으로 열었다 닫는다. I²C 요청, MAX77705 명령, 후보의 Download 명령, UFS NOP는 모두 0회다. USB 모형의 경로와 FIFO 상태는 시험 입력이며 실기의 레지스터 값은 실기 응답으로 확인한다. [커널 관측기](../../workspace/public/src/mainline/s20plus_y2q_h0/se0-observe/probe.h) · [PID 1 표본](../../workspace/public/src/mainline/s20plus_y2q_h0/se0-observe/snapshot.h)

| 실기 응답 | 다음 판단 |
| --- | --- |
| QUP0 또는 SE0가 not_entered | 두 단어의 시점과 QUP0의 자식 생성 결과를 비교한다. 두 단어는 순서대로 읽으며 하나의 원자적 스냅샷은 아니다. |
| 자원 단계의 음수 반환 | 클록·핀·IRQ·인터커넥트 등 기록된 단계에 한해 반환값과 공급자를 좁힌다. 단계 안에서 공동으로 처리하는 자원은 구분되지 않을 수 있다. |
| protocol_rejected / fifo_disabled / fifo_changed | 이미 읽힌 프로토콜과 어느 FIFO 검사에서 멈췄는지 판정한다. |
| register_adapter | 커널의 반환값과 PID 1의 경로 확인·장치 열기 결과를 대조한다. |
| unavailable 또는 USB 응답 누락 | 읽지 못한 단어나 구간은 미확인으로 남기고 원복한다. |

호스트는 후보 전송 완료 후 30초가 지난 시점에 원래 커넥터를 확인한다. 화면 안내가 뜨면 폰 쪽 케이블만 3초간 분리했다가 다시 연결하고 완료를 누른다. 확인된 새 USB 세대에서 질의는 최대 한 번이다. 이후 수동 Download 진입, 원본 Magisk boot 한 번 복원, Android 루트 확인 순서로 마감한다.

최종 boot AP는 `27a4a5c57a63b0c20f8a2de8e05a1a66f29de0eb2ca702c38efc9ea323eb8107`이다. 전송용 Image의 ARM64 probe 명령어를 모형 자원·레지스터로 실행해 11개 결과를 확인했다. 패키지에서 꺼낸 PID 1으로 가상 USB 7개 경우를 실행했고 보드 인계 6개와 거부 입력 2개가 통과했다. 첫 표본이 늦어지는 경우를 포함해 120초 경계에서 파일 열기·읽기 시작을 중단하는 동작도 ARM64로 확인했다. 세대가 달라진 호스트 소켓 시험에서는 요청 전송이 0회였다. 원시 결과와 실행 당시 입력은 비공개 `workspace/private/analysis/s20plus-y2q-se0-timed-20261203/`에 있다.

실행기와 범위는 독립 검토에서 PASS_GO를 받았다. 09:51 KST에 S20+ SM-G986N/IYC2의 직전 원복 부팅과 포트, Magisk 30.7, UID 0, SELinux Enforcing을 다시 확인해 15분짜리 입회 실기표를 발급했다. 준비 시점에 후보 전송·기기 재부팅은 각각 0회였다. [실기 실행기](../../workspace/public/src/scripts/revalidation/s20plus_g986n_se0_observe_f1.py)

## 09:53 KST SE0 실기 결과

| 시각 KST | 확인한 사건 |
| --- | --- |
| 09:52:56 | 원래 커넥터에서 초기 Samsung Download 도착을 확인했다. |
| 09:53:24 | 후보 boot 전송 완료. 전송 완료 30초 뒤 재연결 안내 전에는 커넥터의 두 USB 경로가 모두 비어 있었다. |
| 09:53:56–09:54:17 | 재연결 안내, 두 경로의 빈 상태, 운영자 완료 응답을 기록했다. 같은 커넥터의 새 후보 세대에서 일치하는 PID 1 준비 메시지를 받았다. |
| 09:54:17 | 질의 74바이트를 한 번 보내고 빌드·nonce·USB 세대가 일치하는 응답 132바이트를 확인했다. |
| 09:57:03–09:57:17 | 수동 Download 도착을 확인하고 원본 Magisk boot 단일 전송을 완료했다. |
| 09:58:23 | 기존 실행기의 마감 경로에서 처음 식별한 복귀 부팅과 같은 Android의 Magisk 30.7, UID 0, SELinux Enforcing을 확인했다. 최종 결과 저장 및 잠금 해제. |

| 후보의 게스트 시각 | QUP0 상위 드라이버 | 대상 SE0 드라이버 | PID 1 장치 열기 |
| --- | --- | --- | --- |
| 5.006초 | 자식 생성 함수 반환 0 | 진입 기록 없음 | 시도 0회 |
| 16.336초 | 자식 생성 함수 반환 0 | 진입 기록 없음 | 시도 0회 |

두 관측 단어 모두 읽혔다. SE0 진입 표식은 목표 기종과 실제 자원 주소 0x980000이 맞아야 기록된다. 관측된 두 시점에는 해당 표식이 없어서 FIFO나 MAX77705 값을 얻지 못했다. 두 시점 이후의 상태는 측정하지 않았다. 첫 표본 시각은 게스트 기준이며 물리 분리 전 표본으로 단정할 수 없다.

보관된 커널에서 상위 생성 함수는 개별 자식의 플랫폼 장치가 생성되지 않아도 0을 반환할 수 있다. 다음에 구분할 지점은 정확한 SE0 자식 장치가 실제 생성됐는지, 자원 주소와 드라이버가 일치했는지, 그 뒤 공급자 대기·핀 설정·DMA 구성·전원 도메인 연결 단계에서 probe 호출 전에 멈췄는지다. 현재 증거로 이 중 하나를 특정할 수 없다.

복귀 Android 상태를 폴링하던 중 처음 식별한 복귀 부팅을 기록한 뒤 한 응답이 프레이밍 검사에서 거부됐다. 그 응답 자체는 보존되지 않아 어느 바이트가 문제였는지는 미확인이다. 원본 전송 완료 영수증과 양쪽 소비 기록을 보존하고 동일 실행기의 기존 마감 경로를 재개했다. 재부팅·재전송 없이 원복 건강을 확인했다. 첫 원복 예약 로그 판독은 observation_gap으로 남았다. 후보 관측과 원복 건강은 별도로 확인됐고 최종 판정은 `SE0_OBSERVED_ORIGINAL_RETURNED`다. 후보 전송 1회, 원본 전송 1회, UFS NOP 및 다른 기기 명령은 0회다. 비공개 원시 기록은 `workspace/private/runs/s20plus-g986n-se0-observe-f1/`의 `run-1796259072678206163`과 대응 티켓에 있다.

## SE0 플랫폼 장치 생성과 probe 전 단계

IYC2 순정 DT 여섯 개에서 SE0는 `/soc/i2c@980000`에 있고 `qcom,wrapper-core`로 부모 컨트롤러를 참조한다. 순정 GENI 드라이버 기계어에서 phandle 해석과 그 플랫폼 장치 조회 호출을 확인했다. 직전 후보의 인계 DT 여섯 개에서는 같은 주소·길이(0x980000, 0x4000)의 SE0가 QUP0 아래에 있고, 활성 상태 및 호환 문자열은 드라이버의 OF 매칭 표와 맞는다. QUP0의 빈 ranges와 SoC의 항등 매핑은 이 주소를 그대로 전달한다. 직전 커널의 실제 명령 흐름에서 자식 생성이 NULL인 경우와 일반 말단 장치가 성공적으로 등록된 경우 모두 상위 OF 함수가 0을 반환할 수 있었다.

S22+의 성공 후보는 QUP0/SE5(0x994000)에서 TLMM과 GPI DMA를 비활성으로 유지하고, 해당 I²C 노드의 default pinctrl 참조를 제거했다. S20+의 SE0에는 GPIO28·29의 default 참조가 남아 있다. 이 차이는 핀 공급자 대기와 실제 핀 바인딩을 따로 기록할 이유다. S20+에서 핀을 제거하면 해결된다는 실측은 없으므로 이번 후보는 이전 S20+의 DT와 설정을 그대로 쓴다. [S22+ 보드 변경](S22PLUS_MAINLINE_MAX77705_OBSERVER_H0_2026-11-22.md#stage-1b-kernel-and-dt) · [S22+ 스위치 실측](S22PLUS_MAINLINE_MAX77705_ROUTE_RUN_2026-11-26.md)

직전 전송 Image를 수정하지 않고 가상 DT로 부팅해, 별도 PID 1이 sysfs에서 **정확히 그 OF 노드를 가진 플랫폼 장치 수**를 셌다. 새 전송 Image도 같은 입력으로 부팅했다. 아래 수치는 가상 기기의 측정이다.

| 가상 DT 조건 | 플랫폼 장치 수 | 직전 SE0 표식 | 새 기록 |
| --- | ---: | --- | --- |
| 노드 없음 | 0 | 0 | 생성·매칭 모두 미관측 |
| 노드는 있고 호환 문자열 불일치 | 1 | 0 | 등록 성공, 예상 메모리 자원, 드라이버 불일치 |
| 같은 노드 경로, 다른 주소와 호환 문자열 | 1 | 0 | 등록 성공, 다른 메모리 자원, 드라이버 불일치 |
| 클록 공급자가 장치로 존재하지만 준비되지 않음 | 1 | 0 | 등록·매칭 성공, 공급자 검사에서 GCC 계열 대기(-517) |
| 콜백에 도달한 뒤 필요한 클록이 없음 | 1 | 클록 단계 -2 | 드라이버 콜백 반환 -2 |

즉 09:53 실기의 표식 0으로 그 부팅의 장치 생성 여부를 복원할 수 없다. 새 후보는 주소 일치가 없어도 **정확한 기종과 OF 경로**로 대상을 식별한다. device_add 성공 결과와 첫 메모리 자원 분류를 RAM에 보존하고, 별도 단어에서 GENI 매칭 결과 및 가장 최근 바인딩 단계·반환값을 읽는다. 공급자 검사, 핀 설정, DMA 구성, sysfs, 전원 활성화, 기본 클록, 전원 도메인 연결과 드라이버 콜백이 구분된다. 제한된 공급자 분류는 해당 커널 검사에서 관측한 경우만 붙는다. 두 번의 순차 표본 사이에 재시도가 가능하고, 한 번 등록 성공한 장치의 기록은 같은 부팅에서 유지된다. 이 기록은 등록 성공 이력이며 임의 시점의 지속적인 바인딩 증명은 아니다.

단일 boot AP는 `1d86e7a2851f6607c31421af48492668d5d51f37861b1e1b0c9403c8c04f9733`이다. 직전·신규 전송 Image의 가상 보드 시험 10건, 패키지의 PID 1과 실제 가상 USB 응답 9건, 부트 인계 정상 6건과 거부 2건을 확인했다. USB 시험의 핀 오류와 전원 도메인 지연은 명시적으로 주입한 입력이다. 공급자 단계의 -517과 콜백 단계의 -517도 별개로 회수했다. 부팅 5초부터 보관한 표본과 재연결 후 질의 시점의 표본을 받는다. PID 1은 I²C 장치를 열지 않으며 MAX77705 명령·UFS 접근도 하지 않는다. 비공개 자료는 `workspace/private/analysis/s20plus-y2q-se0-bind-observed-20261203/`에 있다. [실기 실행기](../../workspace/public/src/scripts/revalidation/s20plus_g986n_se0_bind_f1.py) · [결과 판독](../../workspace/public/src/mainline/s20plus_y2q_h0/se0-bind/wire.py)

최종 후보는 독립 검토와 활성 실행기 확인을 통과했다. 10:10 KST에 직전 원복과 동일한 SM-G986N/IYC2 부팅·포트 및 Magisk 30.7, UID 0, SELinux Enforcing을 확인해 새 15분 입회 실기표를 발급했다. 준비까지 후보 전송과 재부팅은 각각 0회다.

## 10:14 KST SE0 장치 등록 및 전원 공급자 대기 실측

| 호스트 시각(KST) | 관측 |
| --- | --- |
| 10:13:11 | 원본 Android에서 요청한 Download 도착을 확인했다. |
| 10:13:43 | SE0 바인딩 후보의 boot 전송이 1회 완료됐다. |
| 10:14:13–10:14:35 | 폰 쪽 케이블 재연결 안내, 빈 포트, 작업자 완료 및 새 USB 연결을 기록했다. 같은 후보에 요청 74바이트를 1회 보내고 빌드와 nonce가 일치하는 응답 142바이트를 받았다. |
| 10:16:44 | 후보 관측을 마치고 수동 Download 복원 안내를 발행했다. |
| 10:19:05–10:19:20 | 수동 Download 도착을 확인하고 원본 Magisk boot 전송을 1회 완료했다. |
| 10:20:09–10:20:16 | 첫 복귀 Android에서 Magisk 30.7, UID 0, SELinux Enforcing을 확인했다. 실행이 마감됐고 공유 잠금 해제를 확인했다. |

| 후보 부팅 후 | 플랫폼 장치 등록 | GENI 드라이버 매칭 | 가장 최근 바인딩 단계 |
| --- | --- | --- | --- |
| 5.049초 | 성공, 첫 메모리 자원 0x980000 / 0x4000 | 일치 | 공급자 검사, power_controller, -517 |
| 16.245초 | 성공, 같은 자원 | 일치 | 공급자 검사, power_controller, -517 |

두 표본 모두 SE0 장치의 등록 성공을 보존하고 있었다. 최신 바인딩 시도에서는 `device_links_check_suppliers()`가 `-EPROBE_DEFER`를 반환했다. 이 반환은 `pinctrl_bind_pins()`와 GENI 콜백 호출보다 앞선다. 두 시점 사이의 모든 재시도와 공급자 자체의 실패 단계는 측정하지 않았다.

전송 후보의 인계 DT 여섯 개 모두에서 SE0의 직접 `power-domains` 참조는 `/soc@0/rsc@18200000/power-controller`의 도메인 0(`SM8250_CX`)이다. 노드는 활성이고 `qcom,sm8250-rpmhpd`와 일치하며 전송 커널 설정에는 RPMh와 RPMhPD가 내장돼 있다. S22+의 성공한 SE5 DT에는 해당 I²C 노드의 직접 `power-domains` 속성이 없다. 실기 응답에 담긴 값은 공급자 분류까지다. S20+의 다음 구분점은 부모 RSC가 자식 장치를 생성했는지, 생성됐다면 `rpmhpd_probe()`가 전원 도메인 공급자 등록까지 도달했는지다. 두 보드의 참조 대조는 비공개 분석 폴더의 `physical-preparation/run-power-domain-cross-check.json`에 보관했다.

최종 판정은 `BINDING_OBSERVED_ORIGINAL_RETURNED`이다. 후보와 원본 전송은 각각 1회로 소비됐다. 원복 후 예약 로그의 판정은 `no_record`이며, 위 두 표본은 후보 부팅 중 USB로 수신한 원시 응답에서 회수했다. 후보의 MAX77705 명령, PMIC Download 요청 및 UFS NOP는 각각 0회다. 비공개 원시 기록은 `workspace/private/runs/s20plus-g986n-se0-bind-f1/`의 `run-1796260222784052700`과 대응 티켓에 있다.

## SE0 전원 공급자와 OPP 호스트 대조

직전 전송 커널의 RSC 드라이버에는 Command DB 확인과 자식 생성 전후에 네 번의 관측 함수 호출이 있다. 해당 커널에서 `y2q_provider_progress()`의 본문은 비어 있어 지난 부팅의 값은 회수할 수 없다. 새 후보는 같은 지점의 반환값, 정확한 RPMhPD 자식의 장치 등록, 공급자 등록의 진입·결과를 RAM에 따로 기록한다. 기존 SE0 생성·매칭·바인딩 세 값과 함께 PID 1이 두 번 읽어 재연결 후 G3 응답으로 보낸다. 한 표본 안에서도 여섯 값은 순차적으로 읽는다.

| QEMU에 제공한 조건 | RSC | RPMhPD | SE0가 마지막으로 도달한 곳 |
| --- | --- | --- | --- |
| Command DB 없음 | Command DB 대기(-517) | 장치 등록·콜백 미관측 | 공급자 대기(-517) |
| 정상 DB에서 CX 항목만 제외 | 자식 생성 함수 반환 0 | 장치 등록 성공, 콜백 -19 | 공급자 대기(-517) |
| 정상 DB와 보드의 OPP 표, 전송 후보와 같은 OPP 설정 | 자식 생성 함수 반환 0 | 장치 등록 성공, 공급자 등록 -95 | 공급자 대기(-517) |
| 직전 행과 동일한 입력, 가상 커널에 CONFIG_PM_OPP=y | 자식 생성 함수 반환 0 | 장치 및 공급자 등록 성공 | GENI 콜백 진입, 클록이 없는 가상 보드에서 -2 |
| 다른 RSC 경로의 동명 자식 | 대상 RSC 미관측 | 대상 자식과 콜백 미관측 | 소비자 자신의 공급자 대기는 관측됨 |

전송 패키지에서 꺼낸 PID 1로 가상 USB 요청·응답 5건을 검증했다. OPP 대조 두 건은 DTB, Command DB, 가상 레지스터 초기값이 바이트 단위로 같고 가상 커널 설정 차이는 `CONFIG_PM_OPP=y` 한 줄이었다. Command DB 내용과 MMIO는 시험 입력이다. 별도 가상 부팅에서는 직전 실기에 전송된 Image와 새 전송용 Image 자체를 같은 입력으로 각각 부팅했다. 두 커널 모두 CX의 OPP 표 인덱스 0 등록에서 -95를 출력했고, 독립 sysfs 조사에서 SE0 장치 한 개와 같은 공급자 대기가 확인됐다. 이 두 시험은 별도의 진단 PID 1을 사용했다. 실제 폰에서 RSC가 이 지점까지 도달했는지는 새 실기의 판별 대상이다.

두 전송 커널에서는 `dev_pm_opp_of_add_table_indexed()`가 -EOPNOTSUPP를 반환하는 스텁으로 컴파일됐다. RPMhPD가 CX의 성능 상태 콜백을 지정하므로 정상 DB를 읽더라도 도메인 공급자를 게시하기 전에 이 경로를 거친다. S22+의 SE5 성공 커널에는 PM_OPP가 켜져 있었고 SE5의 직접 power-domains 참조는 없었다. S20+ 전송 후보는 기존 전원 및 핀 설정을 유지했다. 호스트 판독기는 전송 후보에서 나올 수 없는 OPP 활성 대조의 공급자 등록 성공 응답을 거부한다. [관측기 빌드](../../workspace/public/src/mainline/s20plus_y2q_h0/se0-power/build.py) · [가상 보드 시험](../../workspace/public/src/mainline/s20plus_y2q_h0/se0-power/verify.py) · [G3 판독기](../../workspace/public/src/mainline/s20plus_y2q_h0/se0-power/wire.py)

실기 후보는 boot 전용 AP `a7dcac9d6a58f2d9592a62748478d99fe82ea8b98b987d0efbc3fcdacbe3962f`이다. 인계 시험은 여섯 보드에서 통과했고 잘못된 DT와 initrd를 각각 거부했다. 상세 원시 자료는 `workspace/private/analysis/s20plus-y2q-se0-power-observed-20261203/`에 있으며 원래 전송 Image 두 개의 대조는 `physical-preparation/production-controls.json`에 있다.

실기 실행기의 독립 검토는 PASS_GO로 마감됐다. 검토 후 실제 활성형의 SHA-256은 `4c6d513458d941200ca6392a73e6965b3b08f0669f076760643ed42f1863cdd0`이다. 10:40 KST에 현재 S20+ 포트와 첫 원복 부팅의 연속성, Magisk 30.7, UID 0, SELinux Enforcing을 확인하고 15분짜리 입회표를 발급했다. 이 준비에서 후보 전송과 재부팅은 각각 0회다. 승인 후 실기는 기존과 같이 안내에 맞춘 폰 쪽 재연결 한 번과 수동 Download 원복을 사용한다.

## 10:44 KST 전원 공급자 실기 관측

| 호스트 시각(KST) | 관측 |
| --- | --- |
| 10:43:04–10:43:49 | 원본 Android에서 요청한 Download 도착을 확인하고 G3 후보 boot 전송을 한 번 완료했다. |
| 10:44:20–10:44:48 | 폰 쪽 재연결 안내 창이 표시됐다. 두 USB 포트가 비어 있다는 기록이 남았다. 창은 28.11초 후 닫혔고 완료 확인 기록은 없었다. |
| 10:46:49–10:46:52 | 관측기가 `not_seen`과 ACM 수신 0바이트를 저장했다. 수동 Download 복원 안내를 발행했다. |
| 10:47:22–10:47:46 | 같은 포트에서 물리 Download 도착을 확인하고 원본 Magisk boot를 한 번 전송했다. |
| 10:48:24–10:48:31 | 첫 복귀 Android에서 Magisk 30.7, UID 0, SELinux Enforcing을 확인했다. 최종 결과를 저장했고 실행 잠금이 해제됐다. |

완료 확인 기록이 있어야 관측기가 재연결된 USB 장치를 선택한다. 이번에는 그 조건이 충족되지 않아 질의 기록도 생성되지 않았다. 사용자가 실제로 케이블을 조작했는지는 이 기록만으로 판별할 수 없다. G3 표본은 0개이며 RSC의 Command DB 확인, RPMhPD 등록 결과와 SE0의 재시도 상태는 이번 실기에서 측정되지 않았다. 앞선 실기의 SE0 공급자 대기(-517)와 가상 보드의 RPMhPD 등록 실패(-95)는 각각 원래 근거를 유지한다.

최종 판정은 `POWER_NO_PROOF_ORIGINAL_RETURNED`다. 후보 및 원본 boot 전송은 각각 1회, G3 질의와 UFS NOP는 각각 0회다. 첫 원복 부팅의 예약 로그 판독 결과는 `no_record`였다. 비공개 원시 자료는 `workspace/private/runs/s20plus-g986n-se0-power-f1/`의 `run-1796262013285334528`과 대응 티켓에 있다.

## G3 재관측 준비와 완료 확인 시간

10:44 실기에서 남은 공백은 새 USB 장치를 선택하기 전의 완료 확인이다. 새 후보는 같은 전원 설정과 G3 판독기를 사용한다. 새 빌드 식별자를 포함한 boot AP는 `652757419fa06d338654852465837af2d19c9c7dd0f2ad1ed493e9f64cfc46c3`이다. 호스트 안내 창은 후보 전송 뒤 30초부터 35초 전까지 표시하고, 작업자는 폰 쪽 재연결 후 55초가 지나기 전에 **완료**를 누른다. 케이블을 뽑아 두는 시간은 종전처럼 3초다.

호스트 시험에서는 42초와 54.8초에 완료를 눌렀을 때 확인 기록이 생성됐고, 55초 경계·취소·관측 조기 종료에서는 생성되지 않았다. 43.5초 뒤 확인한 기록으로 실제 교환 코드를 소켓에서 실행해 질의 1회와 G3 응답을 확인했다. USB 연결 세대가 바뀐 입력에서는 전송이 0회였다. 새 패키지의 PID 1은 가상 보드 네 조건에서 이전과 같은 RSC·RPMhPD·SE0 상태를 반환했다. 가상 부트 인계는 여섯 보드와 두 거부 입력을 통과했다. 이전 실행의 물리 결과는 `POWER_NO_PROOF_ORIGINAL_RETURNED`로 보존한다. [재관측 실행기](../../workspace/public/src/scripts/revalidation/s20plus_g986n_se0_power_confirm_f1.py) · [완료 확인 처리](../../workspace/public/src/mainline/s20plus_y2q_h0/se0-power-confirm/confirmation.py)

재관측 실행기의 독립 검토는 PASS_GO로 마감됐다. 검토한 활성형의 SHA-256은 `a6ba631173056136cdc6916558e9d50859e87ce5d406d653bb97d295192d0e99`다. 10:54:06 KST에 직전 첫 원복과 동일한 Android 부팅·포트에서 Magisk 30.7, UID 0, SELinux Enforcing을 확인하고 새 입회표를 발급했다. 준비 시점에 후보 전송과 재부팅은 각각 0회다.

## 10:57 KST RPMhPD 공급자 등록 실패 실측

| 호스트 시각(KST) | 관측 |
| --- | --- |
| 10:56:17–10:57:00 | 원본 Android에서 요청한 Download 도착을 확인하고 새 G3 후보 boot를 1회 전송했다. |
| 10:57:30–10:57:38 | 폰 쪽 재연결 안내와 포트가 빈 상태를 기록했다. 안내 후 7.62초에 완료 입력이 기록됐고, 같은 포트에 돌아온 새 USB 연결을 확인했다. |
| 10:57:41 | 고정 질의 74바이트를 한 번 보내고 빌드·nonce·연결 세대가 일치하는 G3 응답 195바이트를 수신했다. |
| 11:00:02–11:00:45 | 수동 Download 안내 후 11:00:25에 같은 포트에서 도착을 확인했고 원본 Magisk boot 단일 전송을 완료했다. |
| 11:01:34–11:01:41 | 처음 확인한 원복 Android와 같은 부팅에서 Magisk 30.7, UID 0, SELinux Enforcing을 확인했다. 실행을 마감하고 잠금 해제를 확인했다. |

| PID 1 관측 시작 후 | RSC 자식 생성 | RPMhPD 자식 장치 | RPMhPD 공급자 등록 | SE0 |
| --- | --- | --- | --- | --- |
| 5.001초 | 반환 0 | 등록 성공 | 반환 -95 | 기대 주소·길이로 등록, GENI 매칭, 전원 공급자 대기(-517) |
| 5.068초 | 반환 0 | 등록 성공 | 반환 -95 | 동일 |

각 시각은 PID 1이 런타임 파일시스템을 마운트한 뒤 시작한 시계 기준이다. 두 표본은 67밀리초 간격이며, 각 표본의 여섯 값은 순서대로 읽었다. RSC가 Command DB 준비 검사를 통과해 자식 생성까지 진행했고, RPMhPD 자식이 실제로 등록됐다. RPMhPD가 호출한 `of_genpd_add_provider_onecell()`은 -EOPNOTSUPP를 반환했고, SE0는 `device_links_check_suppliers()`에서 -EPROBE_DEFER를 반환했다.

같은 설정의 호스트 대조에서는 CX의 OPP 표 등록 실패가 이 반환값을 만들었다. 전송 커널과 호스트 대조의 보드·설정·관련 OPP 및 전원 도메인 코드는 일치한다. 폰에서 회수한 G3 응답은 공급자 등록 함수의 반환값까지 담고, 함수 내부의 OPP 호출 반환값은 별도로 담지 않는다. OPP를 켰을 때 SE0가 GENI 콜백으로 진행하는 것은 현재 가상 대조에서 확인됐다.

최종 판정은 `POWER_OBSERVED_ORIGINAL_RETURNED`다. 두 표본의 근거는 후보의 USB 응답이며 원복 후 예약 로그는 `no_record`였다. 후보와 원본 boot 전송은 각각 1회, 후보의 MAX77705 명령·PMIC Download 요청·UFS NOP는 각각 0회다. 비공개 원시 기록은 `workspace/private/runs/s20plus-g986n-se0-power-confirm-f1/`의 `run-1796262845186696738`과 대응 티켓에 있다.

## OPP 활성 후보와 재연결 후 CONTROL1 판독

10:57 실기에서 확인된 공급자 등록 실패(-95)를 대조하기 위해 SM-G986N/IYC2의 보드 DT와 핀 설정을 유지하고 `CONFIG_PM_OPP=y`를 켰다. 완성된 두 커널의 설정 차이는 이 한 줄이다. I²C 어댑터가 정상 등록된 경우까지 구분하도록 기존 GENI probe 단계 단어를 G4 응답에 추가했다. 동일한 가상 DT와 Command DB에서 실제 전송용 Image 두 개를 각각 부팅했다. 직전 Image는 공급자 검사에서 -517을 기록했고 새 Image는 GENI 콜백의 SE 클록 획득 단계에 진입해 -2를 기록했다. 이 가상 보드에는 해당 클록이 없다. 이 대조는 실제 어댑터 등록 전에 관측기가 원인을 구분하는지 검사한다.

OPP 활성화는 전원 도메인 등록 뒤 실제 동작도 바꾼다. RPMhPD는 소비자 연결, 켜기·끄기, 성능 상태 변경과 `sync_state`에서 SM8250 도메인의 활성·깨움·절전 요청을 처리할 수 있다. 보드 여섯 개에서 RPMhPD 직접 참조를 가진 활성 노드는 SE0와 비디오·카메라·디스플레이 클록 컨트롤러였다. 뒤의 세 드라이버는 전송 설정에서 꺼져 있다. CPU 주파수 조정과 블록 계층도 꺼져 있고 UFS 노드는 비활성이다. 순정 IYC2 AOP 파일에는 이 RPMhPD 드라이버가 사용하는 ARC 리소스 이름 일곱 개가 각각 32바이트 보조 데이터 길이를 가진 레코드로 들어 있다. 실제 후보가 부팅 중에 받은 RAM의 레벨 값은 별도 측정 항목이다.

| 가상 시험 조건 | 새 후보에서 확인한 결과 |
| --- | --- |
| Command DB 없음 / CX 리소스 누락 | 각각 RSC의 -517과 RPMhPD 콜백의 -19를 구분했다. 스위치 질의는 생략했다. |
| 정상 DB, GENI SE 클록 없음 / 대상과 다른 RSC | 각각 GENI 클록 단계 진입과 대상 RSC 미관측을 구분했다. |
| 정상 RPMhPD와 모형 I²C 어댑터 | 열린 경로(0x3f) 및 USB 경로(0x09) 입력을 회수했다. 각 경우 opcode 5와 시작 명령을 한 번씩 보냈다. |
| 칩 ID 불일치 / 메일박스 사용 중 / 잘못된 응답 에코 | 앞 두 경우에는 명령을 보내지 않았다. 에코가 틀리면 값을 채택하지 않고 종료했다. |

시험은 새 boot 패키지의 PID 1을 사용했다. 모형 어댑터 양성 시험에서는 가상 레지스터에 전송 완료를 공급해 실제 RPMh TX 완료 핸들러를 실행했다. 이 입력이 없는 첫 가상 모형에서는 부팅 완료와 응답을 얻지 못했다. 별도 시험에서 순정 ARC 레코드의 주소와 길이를 적용하고 합성 OPP 레벨과 가상 완료를 제공한 경우에도 같은 PID 1이 0x3f 입력을 회수했다. 부트 인계는 여섯 보드에서 성공했고 잘못된 DT와 initrd에서 각각 중단됐다.

실기에서는 확인된 새 USB 연결의 질의 한 번에만 조건부 스위치 판독이 있다. SE0의 주소·길이, GENI 매칭 및 콜백 성공, RPMhPD 공급자 등록 성공, I²C 프로토콜 3과 어댑터 등록 성공을 확인한 뒤 정확한 OF 경로, 문자 장치 및 칩 ID를 확인한다. 메일박스가 비어 있을 때만 CONTROL1_R 명령과 시작 신호를 각각 한 번 보내고 완료 비트 및 opcode 에코를 검사한다. 스위치 경로 쓰기는 0회다. 얻은 값의 시점은 **폰 쪽 케이블을 다시 꽂은 뒤**다. 실기 AP는 `e693d80634621f11343a08f8d7ff6127de33fd989724daef2544a18f2b4ae1dc`이며 가상 시험·인계·판독 원본은 `workspace/private/analysis/s20plus-y2q-se0-opp-20261203/`에 있다. [실기 실행기](../../workspace/public/src/scripts/revalidation/s20plus_g986n_se0_opp_f1.py) · [조건부 판독](../../workspace/public/src/mainline/s20plus_y2q_h0/se0-opp/control.h)

실기 실행기의 독립 검토 결과는 PASS_GO다. 활성형 SHA-256은 `0b033ae7219672435f4a21fd8acdbbb893868ebb0cc229907023a5ccfafff983`이다. 11:15:57 KST에 직전 첫 원복과 동일한 S20+ 부팅·포트에서 Magisk 30.7, UID 0, SELinux Enforcing을 확인하고 15분 입회표를 발급했다. 준비까지 후보 전송과 재부팅은 0회다.

## 11:18 KST OPP 활성 실기

| 호스트 시각(KST) | 관측 |
| --- | --- |
| 11:17:41–11:18:29 | 원본 Android에서 요청한 Download 도착을 확인하고 OPP 활성 후보 boot의 단일 전송을 완료했다. |
| 11:18:59–11:19:54 | 원래 커넥터에서 재연결 안내 창 표시와 빈 포트 기록이 남았다. 창은 55.02초 뒤 닫혔고 작업자 완료 기록은 없었다. |
| 11:21:29–11:21:31 | 180초 관측을 마쳤다. ACM 수신은 0바이트였고 USB 질의는 전송되지 않았다. 수동 Download 원복 안내를 발행했다. |
| 11:21:32–11:24:34 | 원본 복원을 위한 물리 Download 도착 대기에서 종단점 0개가 기록됐다. 실행기는 대기 소진으로 종료했고 원본 전송 intent가 생성되지 않았다. |

세 실행의 180초 후보 관측 구간에 대해 저장된 호스트 커널 저널을 같은 방식으로 조회했다. 10:44 실기는 완료 입력과 질의가 없었지만 142.49초에 그 G3 빌드의 USB 일련번호가 기록됐다. 10:57의 G3 실기에서는 후보 전송 완료 후 37.53초에 그 빌드와 일치하는 USB 일련번호 기록이 1건 있었다. 이번 G4 실기의 180.16초 구간에는 해당 후보의 USB 일련번호 기록이 없었고, 직전 후보가 열거된 USB2 포트의 커널 저널 항목도 0건이었다. 이 기록으로 실제 케이블 조작 여부나 커널의 마지막 실행 지점을 판정할 수 없다. 필터와 집계는 비공개 분석의 `physical-preparation/host-window.py`와 `host-window.json`에 보관했다.

질의 없이 CONTROL1 판독에 진입하는 경로는 없다. 실기 G4 표본과 CONTROL1 값은 확보되지 않았으며 RPMhPD 등록 및 SE0 어댑터 초기화 결과는 미확인이다.

복원 안내에서 전달한 11:36:31 KST는 복원 승인 만료 시각이었다. 그 안에서 실제로 도착을 기다리는 시간은 180초이며 11:24:34에 미도착으로 확정됐다. 원래 관측과 후보 전송은 소비됐고 사건 잠금을 유지한다. 원본 복원 전용 절차는 이전 실행의 후보를 다시 보내지 않으며, 원래 커넥터에 이미 진입한 Download 종단점의 신원을 한 번 확인한 뒤 원본 Magisk boot만 복원한다. [이번 실행의 원복 조건](../operations/S20PLUS_OPP_ONE_RUN_RECOVERY_2026-12-03.md)

원본 전용 실행기는 USB가 없는 격리 환경에서 사건 진입·마감 시험 7개를 통과했다. 독립 검토 결과는 PASS_GO, 실행기 SHA-256은 `2eac33d3a6b28496eff7e2ad344fe52045c8daf4d983871b68a7682772e5e55c`다. 검토를 채택한 시점까지 실제 사건 식별·원본 전송은 각각 0회이고, 경로와 입회가 확인된 후에만 새 900초 원복 승인을 요청한다.

12월 4일에는 공통 규약 개정 95의 S22+ 추가 내용을 대조했다. 복원 전용 실행기는 현재 규약 전체와 과거 G4 승인에 사용한 문서 바이트를 각각 검증한다. 기존 검토 기록, 사건 식별·전송 예산과 G4 잠금은 보존했다. 격리 시험 7건과 독립 검토를 통과한 뒤 15:34:30 KST에 원본 복원 전용 승인을 발급했다. 발급 시점의 사건 식별과 원본 전송은 각각 0회다.

## 12월 4일 원본 Magisk boot 복원 완료

| 시각(KST) | 실기 기록 |
| --- | --- |
| 15:35:22 | 복원 전용 승인 후 원래 포트와 일치하는 Samsung Download 종단점을 식별했다. |
| 15:35:37 | 원본 Magisk boot AP의 단일 Odin 전송 완료 영수증을 확인했다. |
| 15:36:26 | 처음 식별한 복귀 Android와 같은 부팅에서 Magisk 30.7, UID 0, SELinux Enforcing을 확인했다. |
| 15:36:41 | 실행기가 `OPP_NO_PROOF_ORIGINAL_RETURNED`로 마감했고 실행 잠금 해제를 확인했다. |

G4 후보와 원본 전송은 각각 1회다. 원복 후 예약 로그 판독은 `no_record`였다. 앞선 후보에서 USB 질의는 발행되지 않아 실제 OPP 공급자 등록, SE0 어댑터 및 CONTROL1은 미확인이다. 복원 중 후보 재전송과 UFS NOP는 0회다.

## 12월 4일 USB 독립 OPP 부팅 관측 후보

G4의 USB2 포트 기록은 180.16초 동안 0건이고 원복 로그도 `no_record`였다. 같은 포트에서 G3는 서로 다른 두 실행에 열거가 기록됐다. G4의 케이블 조작과 내부 부팅 단계는 확인되지 않았다. CONTROL1 단계는 호스트 질의를 받아야 실행되므로 질의가 0회였던 G4에서 스위치 판독이 원인이 되는 경로는 없다.

`CONFIG_PM_OPP=y`는 RPMhPD 등록 이후의 경로를 연다. RPMhPD 공급자 등록이 성공하면 SE0가 SM8250 CX 전원 도메인에 붙을 수 있고, 그 과정에서 초기 CX 투표의 상향 요청이 응답을 기다릴 수 있다. RPMhPD의 `sync_state`도 별도로 활성·깨움·절전 상태에 투표한다. RPMh의 명령 제출 대기와 제출 뒤 ACK 대기는 각각 다른 지점이다. 전송용 S20+ DT에서 USB glue는 `/soc@0/usb@a6f8800`이고 GCC의 GDSC를 직접 참조한다. `/soc@0/usb@a6f8800/usb@a600000`은 그 아래 DWC3 코어다. USB 드라이버의 공급자 검사, GDSC 연결, glue probe, 코어와 PHY 단계를 각각 확인해야 CX 대기와 USB 자체 초기화 실패를 구별할 수 있다. 어느 쪽이 G4 실기 원인이었는지는 열려 있다.

새 후보는 G4와 완성된 커널 설정 및 보드 DT가 바이트 단위로 같다. Samsung 예약 RAM의 기존 256바이트 창에서 80바이트 빌드 표식과 두 개의 교대 40바이트 슬롯을 사용한다. 기존 지연 워커에는 별도 두 슬롯이 있고 헤더와 마지막 16바이트는 보존한다. RPMhPD 등록·CX 요청·동기화, SE0 연결과 probe, USB 공급자·GDSC·DWC3·PHY, 기본 초기화 및 PID 1, UDC 대기 및 bind를 기록한다. gadget bind 이후 5초와 25초의 UDC 상태 및 최초 `configured`도 기록한다. 첫 원본 Magisk Android에서 `/proc/last_kmsg`를 정해진 크기로 한 번 스캔해 무결성 검증을 통과한 슬롯의 단계·결과만 돌려준다. 부팅 루프에서는 슬롯 하나를 하나의 스냅샷으로 해석한다. 무기록은 표식의 미실행과 저장·보존·회수 실패를 함께 포함할 수 있다.

| 격리 ARM64 조건 | 실제 전송용 Image와 PID 1에서 읽은 결과 |
| --- | --- |
| UDC 없는 가상 보드, RPMhPD 등록 성공 | PID 1과 파일시스템 초기화가 끝나고 UDC 대기에 들어간 기록을 회수했다. |
| CX Command DB 리소스 없음, UDC 없음 | RPMhPD 콜백은 들어갔다가 실패했다. 공급자 등록은 없었고 PID 1과 UDC 대기까지 회수했다. |
| 가상 CX 상향 요청에 완료를 공급하지 않음 | 공급자 등록 성공, SE0 도메인 연결 진입, CX 요청 진입을 회수했다. 캡처 시점에는 해당 CX 반환과 PID 1이 없었다. |
| 예약 RAM 기록 조건 불충족 | 기준 이미지와 RAM 바이트가 동일했고 판독기는 `no_record`를 반환했다. |

네 시험은 USB 통신 경로 없이 게스트 RAM 스냅샷을 취했다. 주입한 가상 Command DB와 상태는 하드웨어 재현 모델이다. 실제 G986N의 ACK나 SEC LOG 보존에 대한 실측은 아직 없다. 각 시험에서 허용된 기록 창 바깥의 바이트와 헤더를 대조했다. 전송용 boot에서 Image와 initramfs의 일치를 확인했다. 기존 여섯 보드 DT 인계 사례와 잘못된 FDT·initrd 차단이 통과했다. 후보 AP는 `8d49a4645b43883d43fa549459a89ba60b2d39dbe8d40e73259dace245292091`이다. [생성 코드](../../workspace/public/src/mainline/s20plus_y2q_h0/se0-opp-boot/build.py) · [검증 코드](../../workspace/public/src/mainline/s20plus_y2q_h0/se0-opp-boot/verify.py)

실기는 케이블을 꽂은 채 후보를 180초 관측한 다음 같은 포트에서 입회 Download, 원본 Magisk boot 1회 전송, 첫 원본 부팅의 루트와 표식 확인으로 마감한다. 후보로 보내는 USB 질의와 스위치·PMIC 명령, UFS 명령은 0회다. USB에서 `configured`를 기록하면 gadget 이후로 좁힐 수 있고, PID 1에서 UDC 대기만 기록되면 커널 공급자·DWC3 단계와 대조한다. CX 진입만 남으면 캡처한 해당 호출의 반환은 미증명이다. [입회 범위](../operations/targets/S20PLUS_G986N_TARGET_CONTRACT.md#s20-opp-boot-stages-without-candidate-usb)

판독기는 중간에 기록된 PID 1 등 성공 전용 표식도 실패 상태로 해석할 수 없도록 검사한다. 독립 검토에서 이 조건을 보완한 후 PASS_GO를 받았다. 최종 판독기로 가상 RAM 스냅샷 네 개를 다시 읽어 기존 결과와 일치함을 확인했다. 회귀 시험 6건과 활성 실행기의 호스트 검증을 통과했다. 실기 준비용 `--prepare`가 현재 루트와 기준 로그를 검사하고 Download 도착을 확인한 뒤 15분 승인을 발급한다. 이 단계에는 현재 입회가 필요하고, 활성 검증까지는 기기 명령 0회다. [실기 실행기](../../workspace/public/src/scripts/revalidation/s20plus_g986n_opp_boot_f1.py)
