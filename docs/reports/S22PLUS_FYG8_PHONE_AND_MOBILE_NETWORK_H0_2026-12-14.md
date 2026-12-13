# S22+의 전화 앱, 모바일 네트워크와 AP 커널이 다루는 신호

2026-12-14 · 국내형 SM-S906N · Android 15 FYG8 · 모뎀 FYG1 · 보관 자료 분석(H0)

**통화 오디오, IP 패킷, 망 선택 정책과 무선 측정값은 AP에서 각각 다른 인터페이스로 다룬다.** 루트 권한 또는 AP 커널에서 n78 송신용 I/Q를 직접 지정하거나 수신 I/Q 스트림을 읽었다는 근거는 찾지 못했다. 이 판단은 확인한 인터페이스와 두 보고서에 한정된다.

## 권한에 따라 달라지는 것

| 주체 | 제어하거나 관측할 수 있는 범위 | 적용 조건과 한계 |
| --- | --- | --- |
| 기본 전화 앱 | 통화 화면, 발신 요청, 응답·보류·종료, 키패드 신호 | [Telecom](https://developer.android.com/develop/connectivity/telecom)이 통화 화면과 통화 연결 서비스를 중개한다. [통화별 기능](https://developer.android.com/reference/android/telecom/Call)은 연결 서비스가 지원해야 한다. |
| 시스템 전화 서비스와 통신사 권한 앱 | 지원되는 범위에서 모바일 데이터 허용, 허용 망 종류, 사업자 선택, 망 검색과 측정 보고 요청 | [TelephonyManager](https://developer.android.com/reference/android/telephony/TelephonyManager#setAllowedNetworkTypesForReason(int,%20long))의 허용 망 종류는 사유별 정책의 교집합이다. 예를 들어 5G를 허용해도 n78 접속은 보장되지 않는다. |
| 루트 프로세스 | 부여된 권한 범위에서 시스템 상태, 네트워크 인터페이스, IP 라우팅·필터 정책과 통계 | [Linux 네트워크 관리 권한](https://man7.org/linux/man-pages/man7/capabilities.7.html)과 [Android SELinux 정책](https://source.android.com/docs/security/features/selinux)이 적용된다. UID 0만으로 통신사 자격, 모뎀 내부 권한이나 기지국의 자원 할당 권한을 얻을 수 있다고 볼 근거는 없다. |
| AP 커널 | AP를 통과하는 패킷과 큐, 모뎀 기동과 서비스 간 통신, 드라이버가 제공하는 상태 | [RMNET](https://docs.kernel.org/networking/device_drivers/cellular/qualcomm/rmnet.html)은 IP 패킷을 논리 인터페이스에 배분한다. [Android 통계와 정책](https://source.android.com/docs/core/data/ebpf-traffic-monitor)은 앱별 집계와 차단을 지원한다. [테더링 오프로딩](https://source.android.com/docs/core/data/tethering-offload)에서는 일부 패킷이 AP의 소프트웨어 처리를 지나지 않을 수도 있다. |

루트 프로세스와 시스템 전화 서비스는 권한 검사의 기준이 다르다. 두 보고서는 시스템이 수행한 작업을 보여 준다. 같은 작업을 임의의 루트 프로세스가 요청해 성공하는지는 실험하지 않았다.

## 삼성 전화 앱과 모바일 네트워크 설정

두 보고서 모두 기본 전화 역할은 삼성 전화 앱에 있었다. Android 패키지 관리자의 등록 정보에서 통화 화면 서비스와 통신사 통화 연결 서비스의 소속을 구분했다.

- **전화 화면과 통화 연결.** 삼성 전화 앱에는 통화 화면 서비스가, 시스템 전화 패키지에는 통화 연결 서비스가 등록돼 있었다. 삼성 전화 앱이 속한 공유 UID에 전화 상태 변경·특권 조회 권한이 부여돼 있었다. 이는 해당 배포본에서 관측한 추가 권한이다. [기본 전화 역할](https://developer.android.com/develop/connectivity/telecom/dialer-app)만으로 같은 권한이 부여된다고 일반화할 수 없다. [전화 상태 변경 권한](https://developer.android.com/reference/android/Manifest.permission#MODIFY_PHONE_STATE)은 발신 권한과도 구분된다.
- **설정 화면.** 통신사 선택과 데이터 로밍 설정 동작은 시스템 전화 패키지의 삼성 모바일 네트워크 화면으로 연결됐다. APN 설정은 Android 설정 앱에 등록돼 있었다. 등록은 실제 메뉴 노출이나 설정 변경 성공을 보장하지 않는다.
- **IMS.** 삼성 IMS 서비스 패키지가 있었고 14:20 보고서에는 IMS 등록 상태 조회 응답 3건이 남았다. [Android IMS 서비스](https://source.android.com/docs/core/connect/ims)는 가입자 음성·영상 통화와 IMS 메시지 등을 연동한다. 이 자료에서 VoLTE 또는 VoNR 연결 성공을 확인할 수는 없다.

## 통화용 오디오

두 보고서의 오디오 정책은 같은 16비트 PCM 구성을 보여 준다. 아래 값은 AP 쪽 포트별 선언값이다.

| 구분 | 지원 표본율 | 관측 내용 |
| --- | --- | --- |
| 통화 송신 장치 | 8, 16 kHz | 음성과 통화 중 오디오 믹스가 이 장치로 연결된다. |
| 통화 중 오디오 믹스 | 8, 16, 48 kHz | 두 보고서의 출력 프로필은 48 kHz였고 활성 수는 모두 0이었다. |
| 통화 수신 장치 | 8~48 kHz 사이 9개 값 | 수신 오디오 장치와 입력 경로가 등록돼 있었다. |

통화 상대방에게 전달된 주파수 대역, 코덱, 음질은 측정하지 않았다. [Android 오디오 정책](https://source.android.com/docs/core/audio/implement-policy)은 포트와 연결 관계를 정의하며 [통화 오디오 캡처](https://developer.android.com/media/platform/sharing-audio-input)는 별도 권한과 정책의 적용을 받는다. 이 PCM의 한 표본은 음압에 대응하는 오디오 값이다. RF 반송파의 진폭과 위상을 표현하는 복소 표본과 구별해야 한다.

## 실기 기록에서 확인한 요청과 응답

기존 7월 13일 보고서의 09:57과 14:20은 보관 자료의 구분명이다. 두 ZIP과 각각의 Android 보고서 본문을 기존 해시와 대조했다. 09:57 자료의 이전 부팅 커널 로그를 현재 Android 상태와 합치지 않았다. 두 보고서의 서비스 목록에 HIDL Radio 1.6이 있고 14:20에는 등록 로그도 있었다.

무선 로그의 선별된 25개 요청 종류에서 슬롯, 프로세스, 요청 종류와 일련번호를 기준으로 송수신 순서까지 대조했다. 짝이 맞는 거래는 09:57에 326건, 14:20에 53건이었다. 표는 그중 주요 항목이다. 정상 표시는 Android 응답에 오류 표기가 없었다는 뜻이다. 망 등록이나 RF 동작의 성공은 따로 확인해야 한다.

| 항목 | 09:57 | 14:20 |
| --- | --- | --- |
| LTE 셀 목록 조회 | 정상 105건 | 오류 2건 |
| 모뎀 활동 시간 조회 | 정상 213건 | 기록 없음 |
| 신호 세기 보고 기준 설정 | 정상 2건 | 정상 3건, 오류 2건 |
| 음성·데이터 망 등록 조회 | 각각 2건, 모두 미등록 | 각각 6건, 모두 미등록 |
| 망 선택 모드 조회 | 정상 2건 | 정상 6건 |
| 허용 망 종류 조회 | 기록 없음 | 정상 2건 |
| 무선 기능 켜기·데이터 프로필 설정 | 기록 없음 | 각각 정상 1건 |
| 현재 통화 목록 | 기록 없음 | 빈 목록 1건 |

**수신 측정.** 09:57의 105개 응답에 LTE 항목이 3~6개씩 총 510개 있었다. 반복 관측을 포함하며 서로 다른 셀 510개를 의미하지 않는다. 채널 번호는 3종, RSRP는 −121~−69 dBm, RSRQ는 −20~−6 dB였다. 같은 행에서 대역폭·RSSNR·CQI는 모두 [미보고 값](https://developer.android.com/reference/android/telephony/CellInfo#UNAVAILABLE)이었다. [LTE 신호 지표](https://developer.android.com/reference/android/telephony/CellSignalStrengthLte)와 원시 수신 파형의 구분이 중요하다. 14:20의 셀 목록 오류 2건은 [하위 계층의 별도 셀 위치 조회 3건 성공](../GOAL_S22PLUS_MODEM.md#과거-fyg8-부팅의-lte-셀-관측과-망-등록-응답)과 요청 종류가 다르다.

**송수신 시간.** 09:57의 모뎀 활동 응답 213건에서 수신 시간 필드는 85~11,501 ms였고 송신 전력 구간 5개의 시간은 모두 0이었다. 무선 규격과 주파수 범위 표시는 모두 미상이었다. [모뎀 활동 통계](https://android.googlesource.com/platform/frameworks/base/+/HEAD/telephony/java/android/telephony/ModemActivityInfo.java)의 값은 합산하지 않았다. 이 수치로 관측 구간 밖의 송신 여부나 순간 송신 출력은 판정할 수 없다.

**모바일 데이터.** 두 보고서 모두 SIM이 없고 데이터 허용은 참이었으나 [실제 데이터 연결 상태](https://developer.android.com/reference/android/telephony/TelephonyManager#DATA_DISCONNECTED)는 끊김이었다. 물리 채널 설정 목록도 비어 있었다. 두 커널의 모듈 목록에는 RMNET·IPA와 GLINK·QRTR가 있었다. 각 보고서의 네트워크 통계에서 RMNET 데이터 인터페이스 15개와 IPA 인터페이스 1개의 계수는 모두 0이었다. 유심을 장착한 상태의 실제 처리량은 알 수 없다.

## n78 송수신 제어의 경계

1. [Radio HAL 1.5](https://android.googlesource.com/platform/hardware/interfaces/+/refs/heads/main/radio/1.5/IRadio.hal)는 망 검색 대상 규격·대역·채널과 백그라운드 검색 대역을 지정하는 요청을 정의한다. [1.6](https://android.googlesource.com/platform/hardware/interfaces/+/refs/heads/main/radio/1.6/IRadio.hal)에는 허용 망 종류, 무선 기능 전원, 데이터 연결과 속도 제한 등도 있다. 이 단말에서 해당 요청이 모두 구현돼 있는지나 통신사 정책이 허용하는지는 미확인이다. 검색 조건을 좁혀도 특정 주파수에서 연속 송신할 수 있다는 뜻은 아니다.
2. [물리 채널 정보](https://developer.android.com/reference/android/telephony/PhysicalChannelConfig)는 모뎀이 보고할 때 상·하향 주파수, 대역폭, 채널 번호를 제공한다. [변경 알림 권한](https://developer.android.com/reference/android/telephony/TelephonyCallback.PhysicalChannelConfigListener)이 필요하다. NR의 [셀 정보](https://developer.android.com/reference/android/telephony/CellIdentityNr)와 [신호 품질](https://developer.android.com/reference/android/telephony/CellSignalStrengthNr)도 조회 대상이 될 수 있다. 두 보고서에서 n78 실측값을 얻지는 못했다.
3. 상용 NR에서 [기지국의 자원 할당](https://www.etsi.org/deliver/etsi_ts/138300_138399/138300/17.10.00_60/ts_138300v171000p.pdf#page=108), [상향 변조·부호율](https://www.etsi.org/deliver/etsi_ts/138200_138299/138214/17.10.00_60/ts_138214v171000p.pdf#page=168), [전력 제어](https://www.etsi.org/deliver/etsi_ts/138200_138299/138213/16.17.00_60/ts_138213v161700p.pdf#page=18)는 무선 계층의 절차를 따른다. AP에서 패킷의 양과 제출 시각을 바꿔도 송신 슬롯·출력·변조 심볼을 직접 지정할 수 있다는 근거는 없다.
4. 이전 조사에서 [모뎀 기동 전후의 AP 매핑](S22PLUS_FYG1_CP_N78_TX_STATIC_H0_2026-11-18.md#2026-12-14--모뎀-인증-이후의-ap-접근-권한)과 [실행 중 재생 버퍼](S22PLUS_FYG1_CP_N78_TX_STATIC_H0_2026-11-18.md#2026-12-14--재생-버퍼의-무결성과-ap-권한)를 구분했다. AP의 펌웨어 적재 이력은 기동 이후 모뎀 내부 버퍼를 읽고 쓸 수 있다는 증거가 아니다. [앱 데이터를 바꾼 고정 조건의 모의실험](S22PLUS_FYG1_CP_N78_TX_STATIC_H0_2026-11-18.md#2026-12-14--목표-파형에-맞춘-udp-본문-최적화)의 오차를 루트나 커널의 실제 성능으로 환산할 근거도 없다.

비공개 근거는 `workspace/private/analysis/s22plus-telephony-scope.tVucgoHV/`의 `check.py`와 `totals.json`이다. 누락·역순·중복·일련번호 및 종류 불일치를 검증하고 기존 14:20 망 등록 대조 결과와 응답 행을 맞췄다. 재계산한 집계가 바이트 단위로 일치했다. 단말 연결, 설정 변경, 통화, 녹음, RF 송수신 실험은 수행하지 않았다.
