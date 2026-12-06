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
