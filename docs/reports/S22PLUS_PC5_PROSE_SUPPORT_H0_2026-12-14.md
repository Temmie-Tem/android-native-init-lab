# 국내형 Galaxy S22+의 LTE ProSe 및 NR 사이드링크 지원 여부

2026-12-14 · SM-S906N · FYG8 Android 15, FYG1·GYI7·GZE4 순정 모뎀 · 보관 자료 대조(H0)

**일반 S22+ 두 대가 기지국 없이 셀룰러 PC5로 직접 데이터를 주고받을 수 있다고 확인할 근거는 부족하다.** 세 모뎀 모두 차량 통신(C‑V2X)용 사이드링크를 염두에 둔 송수신 처리의 흔적이 있다. 국내형 기기에서의 기능 활성화, 지원 대역, 일반 사용자 앱에 제공되는 통신 기능 및 상대 단말과의 실제 연결은 확인되지 않았다.

## 지원 단계별 판정

| 질문 | 자료가 보여 주는 범위 |
| --- | --- |
| X65가 어떤 세대의 제품인가 | [퀄컴의 Snapdragon 8 Gen 1 사양](https://www.qualcomm.com/smartphones/products/8-series/snapdragon-8-gen-1-mobile-platform)은 X65와 3GPP Release 16을 명시한다. 해당 제품 페이지와 [제품 요약서](https://www.qualcomm.com/content/dam/qcomm-martech/dm-assets/documents/snapdragon-8-gen-1-mobile-platform-product-brief.pdf)에서 휴대폰용 PC5 지원 선언은 찾지 못했다. |
| LTE ProSe를 지원하는가 | [LTE 단말 적합성 항목 110·111](https://www.etsi.org/deliver/etsi_ts/136500_136599/13652302/16.08.00_60/ts_13652302v160800p.pdf#page=175)은 직접 통신과 직접 발견을 별도 대역 능력으로 다룬다. 국내형 단말이 이를 지원한다고 선언한 자료는 확인되지 않았다. |
| 차량용 NR 사이드링크와 5G ProSe가 같은가 | [NR 단말의 사이드링크 능력](https://www.etsi.org/deliver/etsi_ts/138300_138399/138306/16.06.00_60/ts_138306v160600p.pdf#page=134)은 Release 16에 규정돼 있다. [5G ProSe의 시스템 규격 TS 23.304](https://portal.3gpp.org/desktopmodules/Specifications/SpecificationDetails.aspx?specificationId=3855)는 Release 17에서 시작했다. 한 기능의 진단 문구만으로 다른 기능을 지원한다고 판정할 수 없다. |
| 기지국이 없는 환경에서도 쓸 수 있는가 | 표준에 망 밖에서의 동작이 정의되어 있어도 단말이 해당 기능과 무선 구성을 지원하고 해당 용도로 사용하도록 설정돼 있어야 한다. [TS 23.304 §5.1.3 직접 통신 허용과 설정](https://www.etsi.org/deliver/etsi_ts/123300_123399/123304/17.02.01_60/ts_123304v170201p.pdf#page=31) |
| S22+가 앱에 제공하는가 | FYG8에서 살펴본 파일 목록·세 Android 패키지·두 실기 보고서에서 일반 앱의 PC5 데이터 송수신을 입증하는 인터페이스나 성공 기록을 확인하지 못했다. |

### 일반 접속 대역과 PC5 대역

[삼성 국내형 사양](https://www.samsung.com/sec/support/model/SM-S906NLBWKOO/)은 5G NR n77·n78과 LTE B38 등을 기재한다. [Release 16 TS 38.101-1 표 5.2E.1-1](https://www.etsi.org/deliver/etsi_ts/138100_138199/13810101/16.21.00_60/ts_13810101v162100p.pdf#page=32)의 **NR V2X PC5** 대역은 n38·n47이다. 삼성의 NR 목록과 교집합이 없다. LTE B38 표기로 NR n38 사이드링크 지원을 추론할 수 없다. 이 비교는 해당 판본의 NR V2X 표에 한정된다. LTE ProSe나 이후 모든 5G ProSe 구성에 대한 불가 판정으로 확대하지 않는다.

[삼성전자의 국내 재난안전통신망 사례](https://news.samsung.com/kr/%EC%82%BC%EC%84%B1%EC%A0%84%EC%9E%90-kt%EC%99%80-%EA%B5%AD%EA%B0%80%EC%9E%AC%EB%82%9C%EC%95%88%EC%A0%84%ED%86%B5%EC%8B%A0%EB%A7%9D-%EA%B3%B5%EA%B8%89%EA%B3%84%EC%95%BD-%EC%B2%B4%EA%B2%B0)는 단말 간 직접 통신을 설명하지만 국내 일반 판매용 SM-S906N의 지원 확인 자료는 아니다.

## 세 모뎀 빌드에서 발견된 근거

빌드별 파일 74개의 해시를 기존 보관 목록과 대조하고, 진단 사전(QDB)과 압축된 진단 영역을 따로 풀어 조사했다. 아래 숫자는 빌드당 값이다.

| 근거 | FYG1 | GYI7 | GZE4 |
| --- | ---: | ---: | ---: |
| 기존 형식으로 판독한 QDB 행 | 369,108 | 369,201 | 369,201 |
| 소스명 또는 문구에 V2X가 들어간 행 | 190 | 190 | 190 |
| 소스명과 문구의 고유 쌍 | 181 | 181 | 181 |
| 해당 소스명 수 | 16 | 16 | 16 |
| NR·C‑V2X 관련 소스명 두 묶음 | 10 + 2 | 10 + 2 | 10 + 2 |
| 압축 진단 영역의 PSSCH 문구 | 2 | 2 | 2 |

- **직접적인 단서.** 소스명에는 NR 차량용 송신 부호화·변조·스케줄링 및 제어 정보 처리가 나타난다. 압축 진단 영역의 두 PSSCH 문구는 모두 C‑V2X를 언급하며 하나는 인코더 상태에 관한 것이다. [PSSCH는 사이드링크의 데이터 채널](https://www.etsi.org/deliver/etsi_ts/138200_138299/138212/16.14.00_60/ts_138212v161400p.pdf#page=148)이다. LTE 쪽에도 D2D 관련 표기가 있다. 진단 문자열은 실행 기록이나 실제 단말에 허용된 기능 목록으로 볼 수 없다.
- **공통 구현과 제품 선택.** V2X 활성 상태를 출력하는 서식, C‑V2X 지원 조건을 구분하는 자료 및 지원·미지원 양쪽 시험 예시가 공존한다. 국내 단말에서 적용된 값은 미확인이다. 별도 RF 모듈 9개에서 같은 작명 규칙의 LTE B38과 NR n77·n78 송수신 객체 이름은 확인했으나 NR n38·n47 객체 이름, PC5 전용이라고 식별되는 동적 심볼은 찾지 못했다. 심볼 부재로 칩 기능의 부재를 확정할 수 없다.
- **검색 오탐.** QDB에서 PC5 부분 일치 한 건은 mmWave 문구 안에서 PC1과 같이 등장했다. ProSe 부분 일치 두 건은 오탈자였고 D2D 부분 일치 30건은 위성항법 소스명에 포함됐다. QDB 외의 RF 설정 이름에도 PC5 표기가 있으나 의미가 불분명하다.
- **빌드 차이.** V2X 진단의 정렬된 목록과 두 PSSCH 문구는 빌드 간 일치했다. 다른 이진 구간의 5자 이상 인쇄 가능 ASCII 중 V2X를 포함한 고유 문자열 조각 수는 각각 7·9·8개였다. 이 조각의 차이로 어느 빌드의 기능이 더 많다고 판단하지 않았다.

## Android와 실기 기록에서의 대조

1. FYG8의 14개 파일시스템 목록에서 항목 13,922개의 이름을 조사했다. 선택한 직접 통신 관련 명칭과 일치한 파일명은 없었다. 모든 파일 본문을 검사한 범위는 아니다.
2. 보관 해시가 일치하는 전화 프레임워크·전화 서비스·시스템 서비스 패키지 세 개의 DEX 네 개를 대조했다. 전화 프레임워크의 정확한 `PROSE`와 `V2X` 문자열은 각각 한 건이며 둘 다 USIM 서비스 종류를 정의하는 열거형의 초기화에 쓰였다. [USIM 서비스 표준](https://www.etsi.org/deliver/etsi_ts/131100_131199/131102/18.04.00_60/ts_131102v180400p.pdf#page=318)에 있는 명칭을 처리할 수 있다는 것과 유심의 실제 서비스 상태는 별개다. 전화 관련 두 패키지에서 확인한 D2D 전송 클래스에는 [통화 시 RTP와 DTMF를 쓰는 Android 기능](https://android.googlesource.com/platform/packages/services/Telephony/+/master/src/com/android/services/telephony/TelephonyConnection.java)이 포함된다.
3. [두 Android 보고서](S22PLUS_FYG8_PHONE_AND_MOBILE_NETWORK_H0_2026-12-14.md#실기-기록에서-확인한-요청과-응답)의 ZIP과 본문 해시를 확인했다. 두 보고서 모두 SIM 부재 상태였다. 무선 로그 본문 25,110행과 8,328행에서 PC5, ProSe, Sidelink, C‑V2X, PSSCH 등의 선별된 표현은 검출되지 않았다. 전체 본문에서도 LTE·NR 단말 능력 보고와 사이드링크 지원 대역을 나타내는 표준 필드명은 확인되지 않았다. 진단 비활성화나 기록 범위에 따라 지원 기능도 보이지 않을 수 있다.
4. 두 보고서의 Android 기능 목록에는 [Wi‑Fi Direct](https://developer.android.com/develop/connectivity/wifi/wifip2p)와 [Wi‑Fi Aware](https://developer.android.com/develop/connectivity/wifi/wifi-aware)가 모두 등록돼 있었고 각각의 시스템 서비스도 있었다. 공유기나 이동통신망 없이 가까운 기기끼리 데이터를 주고받는 목적이라면 두 방식이 현실적이다. 상대 기기 호환성과 실제 연결은 시험하지 않았다.

지원 판정을 갱신할 결정적인 근거는 해당 모델과 소프트웨어에 대응하는 제조사의 PC5 지원 명세, 직접 통신 지원 대역을 명시한 단말 능력 자료, 또는 허가된 환경에서 양단이 직접 통신한 기록이다. 네이티브 Linux에서 모뎀을 기동해도 이 기능의 지원 여부는 별도로 확인해야 한다.

비공개 집계와 검증기는 `workspace/private/analysis/s22plus-sidelink-support.ZmlJdqMi/validated/`의 `summary.json`과 `support.py`에 있다. 원본 판독과 비교를 두 번 수행해 같은 집계 해시를 얻었다. 기기 연결, 설정 변경과 송수신 실험은 수행하지 않았다.

## 단말 능력 정보와 LTE B38·NR n38 비교

**국내형 SM-S906N에서 실제로 사용할 수 있다고 확인된 셀룰러 직접 통신 대역은 없다.** 지원 대역이 0개라는 단말 보고를 받은 것도 아니다. 두 실기 보고서에 있는 Android 통신 방식 정보와 제조사 대역 목록, 보드별 RF 설정 표, 표준의 직접 통신 대역을 각각 대조했다.

### 실기에서 어떤 능력을 보고했나

두 FYG8·FYG1 보고서에서 Android 무선 접속 기술 값은 840583으로 같았다. 14:20 무선 로그에서 단말 능력 조회 3쌍과 허용 망 종류 조회 2쌍을 맞추자 모두 같은 값이었다. [Android의 변환 방식](https://android.googlesource.com/platform/frameworks/opt/telephony/+/a929513fb72dd3b8ccaba673f2a84046226e03fe/src/java/com/android/internal/telephony/RILUtils.java#2190)과 [망 종류 비트 정의](https://developer.android.com/reference/android/telephony/TelephonyManager#NETWORK_TYPE_BITMASK_NR)에 따르면 이 값은 LTE와 NR을 포함한다. 이 응답에는 개별 대역 번호나 PC5 지원 목록이 없다.

- [TS 36.306 §4.3.21](https://www.etsi.org/deliver/etsi_ts/136300_136399/136306/16.06.00_60/ts_136306v160600p.pdf#page=110)은 LTE의 직접 통신과 단말 발견 대역을 각각 `commSupportedBands-r12`와 `discSupportedBands-r12`로 구분한다.
- [TS 38.306](https://www.etsi.org/deliver/etsi_ts/138300_138399/138306/16.06.00_60/ts_138306v160600p.pdf#page=130)과 [TS 38.331](https://www.etsi.org/deliver/etsi_ts/138300_138399/138331/16.05.00_60/ts_138331v160500p.pdf#page=733)에는 NR 사이드링크 지원 대역과 대역별 능력을 담는 `supportedBandListSidelink-r16`이 별도로 정의돼 있다.

두 ZIP의 Android·보드 보고서 본문에서 이 필드들과 단말 능력 보고를 나타내는 표준 명칭을 찾지 못했다. 수록된 PCAP 계열 파일은 모두 UWB 쪽이었다. 두 시점 모두 유심이 없었고 현재 물리 채널 목록은 비어 있었다. 필드명 검색으로 압축·이진 기록의 존재까지 배제할 수 없으며 망에 보고된 전체 RRC 능력 정보는 확보하지 못했다.

### 일반 망 사양과 직접 통신 표의 교집합

| 항목 | 표준과 [삼성 국내형 일반 접속 사양](https://www.samsung.com/sec/support/model/SM-S906NLBWKOO/) 대조 | 해석 |
| --- | --- | --- |
| LTE ProSe 직접 통신 | B3·B7·B20·B26·B28 | 일반 LTE 대역 번호가 겹치는 5개다. 각 대역의 직접 통신 능력은 미확인이다. |
| LTE ProSe 발견만 표시된 행 | B2·B4·B41 | 주변 단말 발견과 데이터 교환은 별도 기능이다. B38은 두 목록 모두에 없다. |
| LTE 차량용 PC5 | B47은 국내형 사양에 없다. | 일반 LTE B38은 이 표의 차량용 대역에 해당하지 않는다. |
| NR 차량용 PC5 | Release 16의 n38·n47과 Release 17·18 표에 추가된 n14·n79 모두 국내형 일반 NR 목록에 없다. | 확인한 표에서 국내형 n77·n78과의 교집합은 없다. |

[LTE TS 36.101 표 5.5D-1과 5.5G-1](https://www.etsi.org/deliver/etsi_ts/136100_136199/136101/16.24.00_60/ts_136101v162400p.pdf#page=61)에서 직접 통신이 겹치는 5개 대역은 모두 FDD다. 일반 LTE에서 단말은 상향 구간으로 송신하고 다른 하향 구간에서 수신한다. 이 표의 ProSe는 양쪽 단말이 같은 상향 주파수 구간에서 송수신한다. 일반 접속용 수신 경로만 확인해서는 이 구간을 수신할 수 있는지 알 수 없다.

NR 비교에는 앞서 본 Release 16 표에 더해 [Release 17](https://www.etsi.org/deliver/etsi_ts/138100_138199/13810101/17.14.00_60/ts_13810101v171400p.pdf#page=42)과 [Release 18](https://www.etsi.org/deliver/etsi_ts/138100_138199/13810101/18.06.00_60/ts_13810101v180600p.pdf#page=55)의 표 5.2E.1-1을 사용했다. 후속 규격은 비교용이며 해당 단말의 채택 근거로 쓰지 않았다. 이 표의 대역에는 지역과 용도에 따른 조건이 있다.

### LTE B38 하드웨어로 NR n38도 가능한가

**주파수 범위는 정확히 겹친다.** [LTE B38](https://www.etsi.org/deliver/etsi_ts/136100_136199/136101/16.24.00_60/ts_136101v162400p.pdf#page=45)과 [NR n38](https://www.etsi.org/deliver/etsi_ts/138100_138199/13810101/16.21.00_60/ts_13810101v162100p.pdf#page=26)의 일반 접속은 모두 2,570~2,620 MHz TDD이며 B41·n41의 2,496~2,690 MHz 구간에 들어간다. 이 일치는 2.6 GHz RF 부품을 공유할 가능성을 뒷받침한다. 특정 NR 대역의 파형 처리, 보정, 단말 능력 선언과 PC5 동작을 각각 확인할 근거는 더 필요하다.

FYG1·GYI7·GZE4의 모듈 9개에서 대역별 송신·수신 객체 522개를 대조했다. 보드 상위 설정 표에서 무선 규격별 표를 거쳐 각 객체가 참조되는지 확인했다. 모듈마다 LTE 21개 대역은 삼성의 국내형 목록과 일치했다. NR에는 n1·n3·n5·n7·n8·n41·n77·n78이 있었다. **공통 설정에 들어 있는 대역이 국내 출하 설정에서 모두 활성화된다고 볼 수 없다.**

| 구분 | 송수신 설정 쌍 | 내용 비교 |
| --- | ---: | --- |
| LTE B38·B41 | 각각 9/9 | 서로 다른 수신 객체의 17,888바이트가 일치했다. 송신 객체는 104바이트 중 7바이트가 달랐다. |
| NR n41 | 9/9 | 수신 4,576바이트, 송신 208바이트로 별도 항목이다. 삼성 국내형의 일반 접속 목록에 없다. |
| NR n38·n47 | 각각 0/9 | 동일한 명명 규칙과 표에서 대역별 송수신 쌍이 확인되지 않았다. |

수신 설정이 같아도 실제 안테나와 RF 부품이 전부 같거나 모든 동작이 같다고 단정할 수 없다. [삼성 싱가포르의 SM-S906E 계열](https://www.samsung.com/sg/business/smartphones/galaxy-s/galaxy-s22-plus-for-business-sm-s901-sm-s906ezadxsp/)에는 일반 NR n38이 명시돼 있다. 해당 자료로 국내형 SM-S906N이나 PC5 지원을 판정하지 않았다.

검증 자료는 `workspace/private/analysis/s22plus-pc5-bands.y5KdCV5A/`의 `bands.csv`, `verified.json`, `compare.py`에 보관했다. 비교표는 각 표의 대역 합집합 38행이다. 단말별 능력 보고 원문이 없는 항목은 미확인으로 표시했다. 검증 시 누락·중복·역순·일련번호 불일치 모의 자료를 검사하고 두 번 계산해 결과가 일치했다. 기기를 연결하거나 대역 설정을 변경하지 않았다.
