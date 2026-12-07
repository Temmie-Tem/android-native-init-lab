# S22+ 서버 부팅 후 패널 소등 조사

대상은 SM-S906N/g0q/FYG8이다. 서버 운용 목표에 부팅 뒤 OLED 소등을 포함한다. 이번 조사는 PC에 보존한 실기 후보, 순정 펌웨어와 커널 소스에서 수행했다. 휴대폰의 화면 설정이나 실기 이미지는 변경하지 않았다.

## 현재 서버에서 부팅 화면이 계속 보이는 이유

참관 후보에 고정된 커널 Image와 DTB의 SHA-256을 다시 확인했다. Image 안에서 꺼낸 IKCONFIG가 빌드 설정과 일치했다. DRM과 framebuffer 지원은 꺼져 있다. 백라이트 프레임워크는 모듈로 구성됐지만 이 후보의 initramfs에는 패널·백라이트·DRM 모듈이 없다. 배포한 DTB에서는 simple-framebuffer, MDSS와 DSI 컨트롤러 두 개가 모두 disabled이고 DSI0 출력에 패널로 이어지는 remote-endpoint가 없다. 이 조합에서 Debian은 디스플레이를 인수해 소등할 수 없다. 부트로더가 남긴 마지막 화면이 보인다는 설명은 이 결과와 일치한다. 실제 패널 상태 레지스터 또는 소비전력을 관측한 기록은 없다. [보드 DTS](../../workspace/public/src/mainline/s22plus_canary_h0/g0q.dtsi) · [후보와 순정 입력 대조](../../workspace/private/outputs/s22plus-server-display-off-h0-20261207/compare-panel.py)

과거 P355와 P361의 실기 영상은 이전 FYG8 벤더 커널 경로에서 색 채우기와 프레임 교체가 가능했음을 보여 준다. 현재 서버 커널의 패널 전원 상태를 판별하는 데에는 별도의 근거가 필요하다. [실기 화면 기록](../devices/S22PLUS_DISPLAY_VISUAL_EVIDENCE.ko.md)

## g0q 소등 자료와 재사용 범위

기존 기록이 식별한 패널은 S6E3FAC_AMB655AY01이다. 해시를 검증한 FYG8 순정 DTBO에서 11개 오버레이 각각의 13개 타이밍을 해석했다. 143개 항목의 종료 테이블이 동일했다. 고속 DSI 링크에서 Display Off 뒤 20ms를 기다리고 Sleep In을 전송하며, 마지막 벤더 패킷 뒤 120ms를 기다린다. 패널 상위 노드에는 별도의 display-off 테이블도 있다. 해당 테이블만 전송하면 sleep 진입까지 이루어진다고 단정할 수 없다. 기존 벤더 드라이버의 일부 종료 경로는 DSI 전송 오류를 기록한 뒤 성공을 반환한다. 후속 검증에서는 호출 반환값 외에 실제 소등을 관찰해야 한다. [오버레이별 해석 결과](../../workspace/private/outputs/s22plus-server-display-off-h0-20261207/off-tables.json) · [기존 패널 식별](S22PLUS_FYG8_NATIVE_DISPLAY_CONSOLIDATED_H0_2026-09-06.md)

일반 S22(r0q)의 공개 드라이버는 같은 S6E3FAC 계열에서 화면 끄기와 절전 진입을 구현했다. 그 기기의 패널은 AMB606AW01이다. 재사용할 부분은 DRM 패널과 DSI 호스트를 연결하는 구조다. g0q에는 위에서 확인한 명령·지연과 g0q의 리셋·전원 연결이 필요하다. Linux 패널 코어는 패널을 활성화한 이력이 없는 상태에서 disable 요청을 건너뛸 수 있으므로, 부트로더가 이미 켠 화면을 넘겨받는 경로도 검증해야 한다. [r0q 드라이버 원본](https://github.com/cammo1997/SM-S901E-Linux-Part-Working/blob/main/kernel/panel-samsung-s6e3fac.c) · [Linux DRM 패널 수명주기](https://docs.kernel.org/gpu/drm-kms-helpers.html#panel-helpers)

## 다음 구현 단위

PC의 격리된 빌드 디렉터리에서 현재 서버 설정을 복사해 ARM64 olddefconfig를 실행했다. DRM/MSM을 모듈로, MDSS·DPU·DSI·7nm PHY를 포함하고 fbdev 에뮬레이션을 제외하는 설정이 성립한다. 이 단계는 Kconfig 의존성 검사다. 드라이버 링크와 실기 바인딩은 남아 있다. [실험용 설정](../../workspace/private/outputs/s22plus-server-display-off-h0-20261207/offline-mainline.config)

다음 후보의 범위는 부팅 뒤 한 번만 패널을 넘겨받아 발광을 끄고 절전으로 보내는 것이다. 우선 g0q 출력 엔드포인트와 패널 전원 공급자를 연결하고, 부트로더의 점등 상태에서 시작할 때 종료 경로가 실제로 실행되는지 확인한다. 이후 짧은 별도 참관 시험에서 화면이 꺼지는 순간, 같은 부팅의 HTTP·SSH 응답, 배터리 표본과 원본 Android 복귀를 함께 기록한다. 전력 절감량은 같은 USB·부하에서의 측정 결과로 판단한다. 온도·전류 표본만으로 OLED의 전력이나 수명 개선분을 산출할 수 없다.

## 재사용한 실기 증거와 이번 관측의 범위

[P352](S22PLUS_FYG8_P352_INITIAL_PLANE_INVESTIGATION_H0_2026-09-07.md)는 벤더 커널의 부트로더 화면 평면을 분석했다. [P355](S22PLUS_FYG8_P355_HARDWARE_SOLID_FILL_PREPARATION_2026-09-07.md)는 실물에서 단색 표시를, [P361](S22PLUS_FYG8_P361_REPEATED_FRAME_PREPARATION_2026-09-07.md)은 두 화면의 교대와 마지막 화면 유지를 확인했다. 패널 소등과 메인라인 DSI 무리셋 인수는 여전히 별도의 실기 항목이다.

순정 FYG8의 11개 오버레이, 143개 모드에서 같은 종료 명령을 추출했다. 기존 서버 커널로 부팅한 ARM64 QEMU에서 인수 거절, 명령별 실패, 전송 길이 오류와 성공 경로를 실행했다. 설치된 Debian을 사용하는 별도 두 VM에서 전후 65바이트 HTTP 응답과 고정 키 SSH를 대조했다. DSI 전송은 모형이었다. 일반 MDSS 및 DSI 드라이버의 초기화에는 리셋이 있어서 현 후보에 적용하지 않았다. [명령별 결과](../../workspace/private/outputs/s22plus-oled-handoff-h0-20261207-1/wire-result.json)

별도 단기 후보는 첫 HTTP·SSH 및 유효한 배터리 관측이 승인된 뒤 임시 MMCX/LOW_SVS 전원 참조를 얻는다. 원본 DISPCC 미바인딩, 정확한 레지스터 영역 독점 확보, GCC 드라이버 바인딩을 확인한 뒤 여섯 상태 값을 RAM에 한 번 저장한다. 이 표본에는 관측 시의 전원 참조가 반영된다. 동일 커널의 SM8450 DISPCC 드라이버는 이 전원 조건에서 컨트롤러 자체 뱅크에 접근한다. GCC는 DISP AHB와 XO를 유지한다. 초안에 있던 ICC 요청은 제거했다. 해당 경로의 반환값만으로 하위 RPMh 투표의 성공을 판정할 수 없고, 이 뱅크에는 별도 요청이 필요하지 않다. 원본 DT의 892개 노드와 속성은 모두 일치했다. [오버레이 대조](../../workspace/private/outputs/s22plus-oled-supply-h0-20261207-r2/dt-check.json) · [판독 및 정리 경로 검증](../../workspace/private/outputs/s22plus-oled-supply-h0-20261207-r2/observer-check.json)

이 표본은 같은 부팅에서 MDSS 전원과 DSI0 클록 분기 상태를 좁히는 데 사용한다. DSI 본체와 PHY의 상태, 명령 전송 소유권, 패널 발광 여부는 별도 증거가 필요하다. 실물 소등 시험에는 리셋 없는 전송 경로와 같은 부팅의 육안·서비스 증거가 필요하다.

## S22+ 실기 전원·클록 관측

같은 PC USB 포트에서 서버 후보를 한 번 부팅했다. 기기 부팅 후 약 63초와 125초에 LAN에서 같은 65바이트 파일을 HTTP 200으로 받았고, 두 번 모두 기존 호스트 키로 SSH 접속을 확인했다. 첫 표본에는 판독 대기 표시가 있었고 두 번째에는 오류 0, 판독 수 6인 완료 응답이 있었다. 배터리는 28.9°C에서 29.4°C로 변했고 두 표본 모두 배터리로 전류가 유입됐다.

| MMCX 참조가 있는 동안 읽은 항목 | 원시 값 | 해석 |
| --- | --- | --- |
| MDSS GDSCR | `0xf822f000` | 전원 켜짐 비트가 설정됨 |
| MDSS AHB, DSI0 BYTE, BYTE INTF, PCLK, ESC | 각각 `0x00000001` | 분기 활성 비트가 설정됐고 클록 정지 비트는 해제됨 |

서명된 해제 응답과 UFS 쓰기 명령·블록 0을 대조했다. 실행기가 Download 진입을 관측하고 원본 BOOT를 복원했다. 원본 Android의 최종 상태 검사 7개를 통과했다. [실기 관측 기록](../../workspace/private/outputs/s22plus-oled-supply-attended-h0-20261207-1/task-1/operation-0001/mainline-evidence.json) · [작업 종료 기록](../../workspace/private/outputs/s22plus-oled-supply-attended-h0-20261207-1/task-1/closed.json)

이 결과로 전원·클록 상태 관측을 완료했다. 다음 대상은 이미 동작 중인 DSI0에서 기존 전송자를 식별하고 리셋 없이 명령을 보낼 수 있는지 확인하는 것이다. 클록 활성만으로 호스트·PHY의 명령 준비 상태나 패널 발광을 판정할 수 없다. 인수 조건을 입증하지 못하면 소등을 생략하고 복귀한다.

## DSI0 무리셋 인수 판정

실기 종료 기록과 후보 Image·DTB를 다시 대조했다. MDSS 전원과 다섯 클록의 측정은 유효하다. 이 이미지에는 DRM이 꺼져 있고 DSI0 출력 엔드포인트 연결이 없다. 부트 화면용 메모리는 예약돼 있다. 예약 정보에는 실시간 CTL 라우팅, 자동 새로고침 상태나 전송 소유자가 들어 있지 않다.

FYG8 벤더 커널은 활성 CTL이 선택한 INTF를 읽어 SDE 자원을 확보한 뒤 연속 부트 화면에 한해 DSI 호스트 재설정을 생략한다. 자동 새로고침이 이미 활성화된 장치에서는 별도의 중지·배출 절차가 있다. 이 실험에서는 그 절차를 호출하지 않는다. 벤더 전송 FIFO도 설정 변경과 트리거 쓰기를 수행한다. 메인라인의 일반 MDSS 바인딩은 코어 리셋을 호출하며, DSI 전원 켜기 경로도 리셋 뒤에야 전송을 허용한다. 오류 처리도 검증했다. 보존된 소스의 전송 함수와 오류 작업을 ARM64에서 실행했을 때 전원 준비 전 전송은 거절됐고, 모의 MDP FIFO 언더런에서는 리셋 함수가 한 번 호출됐다. [소스 기반 검증](../../workspace/private/outputs/s22plus-dsi0-existing-owner-h0-20261207/result.json) · [공개 Qualcomm 연속 부트 화면 구현](https://android.googlesource.com/kernel/msm-extra/display-drivers/%2B/e7ab2aa8bd2f6f27b311ccada3722d20dee4bcef/msm/dsi/dsi_display.c)

소등 후보의 명령 전송 코드에 같은 소유 구간에서 얻은 상태 판정을 연결했다. SM8450의 여섯 CTL 중 하나가 INTF1/DSI0만 선택해야 하며, 자동 새로고침·엔진 사용 중·레인 저전력 상태·불완전 판독은 소등을 생략한다. ARM64 커널 시험에서 14개 거절 조건 모두 전송 0회, 해제 1회였다. 별도 Debian QEMU 두 부팅에서는 허용된 모형이 패킷 4개를 전송했고 자동 새로고침 모형은 0개였다. 각 부팅에서 65바이트 HTTP 200 및 기존 호스트 키 SSH를 네 차례 확인했고 보호된 디스크의 쓰기는 0이었다. [구현과 QEMU 결과 대조](../../workspace/private/outputs/s22plus-dsi0-existing-owner-h0-20261207/qualification.json)

실기 승인은 보류한다. 이 판정 코드는 레지스터를 읽거나 소유권을 부여하지 않는다. 다음 구현 단위는 FYG8 메인라인에서 초기 실행 중인 디스플레이의 전원과 명령 경로를 유지하면서 해당 레지스터를 읽고, 경쟁 전송자를 배제한 채 오류 시에도 리셋을 실행하지 않는 DSI0 인수 드라이버다. 현 서버 커널에서 이 경로가 없으므로, 매번 소등을 생략할 것이 정해진 후보는 실기에 올리지 않았다.

## 리셋 없는 DSI0 소등 시험 (12월 7일, 실기)

계약 revision 133의 단기 참관 범위에서 후보 AP `0c777077…`를 한 번 부팅했다. 첫 HTTP·SSH·배터리 관측 뒤 모듈이 GCC·DISPCC 클록과 리셋 상태를 확인하고 DPU·DSI0 입장 레지스터 전체를 읽었다. 판정은 `SKIP_AUTOREFRESH`였고 패널 패킷은 0개였다. 두 번의 서비스 관측 모두 HTTP 200·65바이트와 고정 호스트 키 SSH를 확인했고 보호 저장소 쓰기는 0이었다. Download를 거쳐 원본 Android BOOT로 복귀했고 상태 검사를 통과했다(`ANDROID_CLOSED_HEALTHY`). [작업 종료 기록](../../workspace/private/outputs/s22plus-oled-off-attended-h0-20261208-1/task-1/closed.json)

| 관측 | 원시 값 | 해석 |
| --- | --- | --- |
| INTF1 TEAR_AUTOREFRESH_CONFIG | `0x80000002` | ABL이 TE 기반 자동 새로고침을 켠 상태로 넘김(2 TE당 1프레임) |
| INTF1 FRAME_COUNT, 50 ms 간격 | 5144 → 5148 | 화면 송출이 계속 진행 중 |
| INTF1 TEAR_LINE_COUNT, 50 ms 간격 | 850 → 2340 | 쓰기 포인터 이동 |
| CTL0 INTF_ACTIVE / CTL1–5 | `0x2` / `0` | INTF1 단독 경로 |
| DSI CTRL / CLK_CTRL / LANE_STATUS | `0x1f5` / `0x23f` / `0x1f00` | 명령 모드·클록·레인 조건 충족 |
| DSI STATUS / TRIG_CTRL / DMA_CTRL | `0x5` / `0x80000004` / `0x14000000` | MDP 스트림 활동, 외부 TE, SW DMA 트리거 |
| GCC DISP AHB·HF AXI, DISPCC 분기, BCR | 켜짐, 리셋 해제 | 접근 게이트 충족 |

운영자는 시험 내내 부트 화면이 꺼지지 않았다고 확인했다. 이는 패킷 0개 판정과 일치한다.

부트 화면은 정지 화면이 아니라 자동 새로고침으로 계속 다시 전송된다. 따라서 소등 전에 FYG8 벤더의 자동 새로고침 중지·배출 절차가 필요하다. 이 절차는 DPU INTF1 레지스터 쓰기를 포함하므로 revision 133 범위 밖이다. 다음 후보는 벤더 절차를 재현해 자동 새로고침을 끄고 송출이 멈춘 것을 확인한 뒤 같은 네 패킷을 보낸다.
