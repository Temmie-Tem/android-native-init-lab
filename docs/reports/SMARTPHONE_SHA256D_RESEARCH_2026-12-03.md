# 스마트폰 기반 Bitcoin SHA-256d 연산 및 전력 효율 연구

2026년 12월 3일 KST · A90 5G, S20+ 5G, S22+ · 호스트 조사 및 벤치마크 설계

## 1. 핵심 결론

- **세 대의 첫 검증 목표는 CPU만으로 합계 100 MH/s다.** 8코어와 ARM SHA-256 명령을 활용할 수 있는 조건에서 CPU 합계 **154–261 MH/s**, GPU 합계 **29–108 MH/s**, CPU+GPU 동시 합계 **137–332 MH/s**를 현실 시나리오로 산정했다. 세 수치 모두 미실측이며, GPU는 각 기기의 컴퓨트 경로가 동작한다는 조건이 붙는다. 동시 부하는 공유 전력·열 한계로 CPU 단독보다 느려질 수 있다.
- **1 GH/s는 세 대의 계획 목표로 잡을 근거가 부족하다.** 같은 모델의 낙관적 CPU+GPU 합계는 **274–611 MH/s**다. 10 GH/s와 1 TH/s를 설명할 연산 경로도 찾지 못했다. GPU 정수 처리율은 민감도가 큰 가정이며, 이 수치들의 상단은 칩 전체에 대한 물리적 상한이 아니다.
- **우선순위는 CPU SHA 확장, A90 GPU 컴퓨트, 나머지 GPU, DSP 순서다.** A90의 삼성 커널에서 GPU 정수 패턴 dispatch와 readback이 실기로 확인됐다. S22+는 메인라인에서 설치 Debian과 LAN SSH까지 확인했으나 검증된 서버 베이스는 1코어다. S20+는 RAM PID 1과 USB2 ACM 왕복까지 확인했다. 세 대를 동일한 메인라인 서버로 운용할 수 있는 단계에는 차이가 있다. [A90 GPU 실기](NATIVE_INIT_V3302_GPU_COMPUTE_C2_PATTERN_LIVE_2026-06-26.md) · [S22+ 베이스 실기](S22PLUS_MAINLINE_BASE_V1_2026-12-03.md) · [S20+ ACM 실기](S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md#실기-usb-20-acm-양방향-nonce-응답과-원복)
- **효율 첫 후보는 중저클럭 CPU 단독**이다. 아래 예산 예에서는 3대 합계 176 MH/s, 냉각 포함 AC 11.27 W, 약 **64,100 J/TH**다. Bitaxe Gamma의 비교점 1.2 TH/s 및 DC 18 W는 약 **15 J/TH**다. 냉각·전원 경계를 맞춰도 차이는 수천 배 규모다. 실기에서는 SoC 전력과 단말·냉각을 포함한 벽전력을 각각 계측해야 한다. [Bitaxe Gamma 설계 기록](https://github.com/bitaxeorg/bitaxeGamma/blob/main/readme.md)

이 보고서의 **실기 확인**은 프로젝트에 보존된 과거 관측에 한정한다. **공개 비교**는 원 측정자 또는 구현의 결과이고, **계산**은 명시한 가정을 적용한 값이다. **미확인**은 장치의 물리 성능 또는 접근이 확인되지 않은 항목이다. 이번 조사에서는 새 기기 접속이나 부하 실행 없이, 보존된 실기 식별 결과·커널 산출물·소스를 대조했다.

## 2. 기기별 하드웨어 연산 자원

| 대상과 식별 근거 | CPU 구조와 모델에 사용한 정격 GHz | GPU | DSP 및 AI | 기타 |
| --- | --- | --- | --- | --- |
| Galaxy A90 5G, SM-A908N/r3q. 과거 단말 속성 `msmnile`, 삼성 defconfig와 실기 커널 설정 대조 | SM8150 Snapdragon 855, Kryo 485. A76 계열 1×2.84 + 3×2.42, A55 계열 4×1.80 | Adreno 640 | Hexagon 690, scalar·HVX·HTA | QCE 계열. 삼성 커널에 `QCEDEV`·`QCRYPTO` 설정 근거 |
| Galaxy S20+ 5G, SM-G986N/y2q, IYC2. D0에서 `kona`, `SM8250`, `aarch64` 관측 | SM8250 Snapdragon 865, Kryo 585. A77 계열 1×2.84 + 3×2.42, A55 계열 4×1.80 | Adreno 650 | Hexagon 698, scalar·HVX·tensor | QCE 계열. DT와 공개 드라이버 근거 |
| Galaxy S22+, SM-S906N/g0q, FYG8. 단말 FDT·TSENS와 SM8450 보드 경로 대조 | SM8450 Snapdragon 8 Gen 1, Kryo. X2 1×3.00 + A710 3×2.50 + A510 4×1.80 | Adreno 730 | 7세대 AI Engine의 Hexagon scalar·vector·tensor | QCE와 UFS inline crypto가 별도 블록 |

정격 클럭은 산정 입력이다. 장기 all-core 클럭, GPU speed bin, EL0 `HWCAP_SHA2`, 실제 사용 가능한 HVX 세대와 컨텍스트는 부팅별 관측 항목이다. 메인라인 DT의 CPU 호환 문자열에는 모델군에서 공유하는 이름도 있으므로 그것만으로 Cortex 마이크로아키텍처를 판정하지 않았다. S20·S22 계열의 지역별 SoC가 다르므로 위 결과는 표의 모델과 프로젝트 식별에 한정한다. [A90 실기·설정 인벤토리](A90_KERNEL_CAPABILITY_INVENTORY_COMPILED_UNUSED_2026-06-13.md) · [S20+ D0](S20PLUS_G986N_ONBOARDING_D0_H0_2026-08-12.md) · [S22+ FDT 대조](S22PLUS_FYG8_ABL_DT_HANDLING_H0_2026-10-27.md) · [S22+ TSENS 대조](S22PLUS_THERMAL_SENSOR_CENSUS_H0_2026-09-13.md) · [Qualcomm 855](https://www.qualcomm.com/news/releases/2018/12/qualcomm-announces-new-flagship-snapdragon-855-mobile-platform-new-decade) · [Qualcomm 865](https://www.qualcomm.com/smartphones/products/8-series/snapdragon-865-5g-mobile-platform) · [Qualcomm SM8450 브리프](https://www.qualcomm.com/content/dam/qcomm-martech/dm-assets/documents/snapdragon-8-gen-1-mobile-platform-product-brief.pdf)

## 3. 연산 장치별 활용 가능성과 제약

| 자원 | 물리 연산과 SHA-256d 적합성 | 접근·드라이버·펌웨어 제약 |
| --- | --- | --- |
| ARM64 CPU | SHA256H/H2가 4라운드 상태를 갱신하고 SU0/SU1이 메시지 스케줄을 갱신한다. 독립 nonce를 교차 실행해 의존성 지연을 숨길 수 있다. Crypto Extension 없이도 scalar·NEON 경로가 가능하다. | `getauxval(AT_HWCAP)`의 `HWCAP_SHA2`로 EL0 기능을 확인한다. 커널 Crypto API나 QCE 없이 명령 실행이 가능하다. 온라인 CPU 수, 클러스터 OPP, 스케줄링, thermal pressure가 실제 처리량을 정한다. |
| Adreno Vulkan Compute | 32비트 add·shift·XOR·AND·OR로 정확히 구현 가능하다. 독립 nonce가 많아 병렬화에 적합하다. 레지스터 압박, 정수 명령 발행량, 의존성·spill이 주요 비용이다. | Android Vulkan ICD 또는 Mesa Turnip을 사용한다. Mesa의 GPU ID와 IR3 지원은 확인했다. 메인라인에서는 MSM DRM render node, GMU/GPU 펌웨어 및 보드별 ZAP 요구, GPUCC·전원·IOMMU·OPP가 필요하다. KGSL 백엔드는 해당 빌드와 ABI를 확인한다. 헤드리스 compute queue에 KMS나 화면 출력은 필요 없다. |
| Adreno OpenCL | 같은 32비트 연산을 다른 API에서 실행할 수 있다. | Android는 OEM의 Adreno OpenCL 라이브러리·ICD 노출과 앱 접근성 확인이 필요하다. Bionic용 blob을 Debian/glibc에 그대로 가져오는 경로는 검증되지 않았다. Mesa Freedreno는 Gallium 드라이버이고 Turnip은 Vulkan ICD다. 현행 Rusticl 문서의 지원 목록으로 직접 Freedreno OpenCL을 보장할 수 없다. OpenCL 소스 재사용이 필요하면 clvk/Turnip 또는 Rusticl/Zink 조합을 별도로 검증한다. |
| Hexagon cDSP/HVX | 워드 단위 add/XOR/shift와 VLIW/HVX로 nonce마다 정확한 산술이 가능하다. 64/128바이트 벡터 모드에서는 각각 16/32개 `uint32` lane을 사용할 수 있다. 바이트 단위 벡터 회전은 SHA의 워드 내부 비트 회전과 의미가 달라 shift/merge 비용과 패킷 제약을 확인해야 한다. | cDSP remoteproc/PAS, 플랫폼 펌웨어, GLINK, FastRPC, IOMMU·DMA 맵, 호환 DSP-side shell/skel, 프로세스 도메인 권한이 모두 맞아야 한다. 타 보드에서 FastRPC가 동작해도 삼성 펌웨어의 사용자 PD 허용은 별개다. 오프로드는 작은 descriptor로 DSP 내부에서 많은 nonce를 생성할 때 유효하다. ADSP는 오디오 등 기존 역할과 접근 권한을 먼저 확인해야 한다. |
| Qualcomm Crypto Engine | 소스에서 SHA-256과 HMAC-SHA256 지원을 확인했다. 큰 메시지의 해싱에는 적합하다. SHA-256d에서는 80 B와 32 B의 서로 의존하는 두 결과가 필요해 짧은 요청의 DMA 등록·큐·완료 지연이 지배적일 수 있다. | A90 vendor는 `qcedev/qcrypto` 후보, 메인라인은 `sha256-qce` 비동기 커널 드라이버 후보다. 3종 SoC DT 노드가 있다. 실제 커널 등록·보안 소유권·클럭·DMAs 확인이 필요하다. 범용 API의 nonce 생성, 여러 독립 상태를 한 DMA로 처리하는 기능 또는 midstate 재사용은 입증되지 않았다. 열린 경로에서 요청 단위 진단을 먼저 설계한다. |
| Hexagon HTA/HTP·NPU | 텐서·양자화 MAC은 SHA-256의 정확한 32비트 carry, XOR, rotate에 직접 대응하지 않는다. 비트 분해 등을 통한 표현 가능성은 가설이며 연산·메모리 배수가 커진다. 프로그래머블 HVX와 텐서 엔진을 같은 가속기로 중복 계상하지 않는다. | QNN/QAIRT의 해당 SoC·OS 백엔드와 실제 연산 배치 확인이 필요하다. 공개된 범용 SHA-256d 커널, 정확한 32비트 그래프의 실행, 유효 처리량을 확보하지 못해 합계 기여는 미산정이다. |
| UFS ICE, RNG, TrustZone, modem·센서 DSP, ISP·비디오·디스플레이·NFC | ICE는 저장 I/O 경로 암호화, RNG는 난수, ISP·코덱·디스플레이는 고정 용도 처리다. 사용 가능한 SHA-256d 연산 인터페이스를 확인하지 못했다. 모뎀·센서 DSP에 프로그래머블 부분이 있어도 AP에 노출된 범용 연산 경로는 별도 문제다. | 이번 계획에는 공개되고 허용된 AP 인터페이스를 가진 CPU/GPU/cDSP/QCE만 포함한다. TrustZone·모뎀·전용 블록의 독립 마이닝 기여는 미산정이다. |

CPU와 GPU는 명령·큐가 독립이므로 서로 다른 nonce 구간을 동시에 실행할 수 있다. cDSP와 QCE도 각 경로가 실제로 열리면 별도 작업자로 시험할 수 있다. LPDDR·인터커넥트·전력 레일·냉각 용량을 공유하고 제출·검증에는 CPU가 필요하다. GPU 결과를 후보 nonce만으로 줄이고, CPU/GPU/DSP를 묶기 전에 각 단독 실험의 정상 종료와 동시 실행 시 주파수·전력·처리량을 대조한다. [Arm 명령과 HWCAP](https://developer.arm.com/community/arm-community-blogs/b/operating-systems-blog/posts/arm-neon-programming-quick-reference) · [Linux ELF HWCAP](https://kernel.org/doc/html/v7.1-rc2/arch/arm64/elf_hwcaps.html) · [Mesa Freedreno/Turnip](https://docs.mesa3d.org/drivers/freedreno.html) · [Mesa GPU 테이블](https://chromium.googlesource.com/external/gitlab.freedesktop.org/mesa/mesa/%2B/78bab99812036954f1fe580180faec18b903cbfc/src/freedreno/common/freedreno_devices.py) · [Qualcomm OpenCL](https://docs.qualcomm.com/doc/80-NB295-11/80-NB295-11_REV_C_Qualcomm_Snapdragon_Mobile_Platform_Opencl_General_Programming_and_Optimization.pdf) · [Rusticl 지원 목록](https://docs.mesa3d.org/envvars.html#rusticl-environment-variables) · [clvk](https://github.com/kpet/clvk)

FastRPC는 사용자 공간 API와 커널 존재 외에 DSP 쪽 실행 환경이 필요하다. QCE는 메인라인 소스에서 요청마다 scatterlist DMA 매핑과 완료 콜백을 거쳐 digest를 반환한다. AF_ALG는 Linux 7.3부터 기본 알고리즘 선택이 제한되며 최신 문서에는 하드웨어 오프로드 지원 제거가 명시돼 있다. 특정 vendor 커널의 qcedev 또는 검토된 커널 내 호출을 확인하고, `sha256` 이름으로 소프트웨어 경로가 선택된 결과를 QCE로 기록하지 않는다. [Qualcomm FastRPC](https://github.com/qualcomm/fastrpc) · [DSP-side 바이너리 요구](https://github.com/linux-msm/hexagon-dsp-binaries) · [Hexagon HVX V66 명령](https://docs.qualcomm.com/bundle/publicresource/80-N2040-44.pdf) · [Hexagon HVX V69 명령](https://docs.qualcomm.com/doc/80-N2040-49/80-N2040-49.pdf) · [QCE DT 스키마](https://gbmc.googlesource.com/linux/%2B/3996187f80a0e24bff1959609065d49041cf648d/Documentation/devicetree/bindings/crypto/qcom-qce.yaml) · [Linux QCE SHA 드라이버](https://github.com/torvalds/linux/blob/v7.2/drivers/crypto/qce/sha.c) · [Linux AF_ALG](https://www.kernel.org/doc/html/latest/crypto/userspace-if.html)

## 4. 해시레이트 근거와 시나리오

### 공개 결과와 1 hash의 정의

| 자료 | 원 측정 또는 구현 | 이 모델에서 쓰는 범위 |
| --- | --- | --- |
| SM8150 사용자 제출 | 단일 스레드 SHA-256 약 1.3 GB/s | 연속 입력의 64 B 압축 속도 기준. `1.3e9/128 ≈ 10.2 MH/s`는 같은 압축 비용을 가정한 환산 예이며 실제 nonce 탐색에는 준비·비교 비용과 최적화 차이가 있다. [원 제출](https://github.com/openzfs/zfs/issues/12171?timeline_page=1) |
| Snapdragon 865 사용자 제출 | PoCL pthread CPU, 7 MCU, 짧은 SHA2-256 모드 약 21.27 M digest/s | 정수 CPU 대조점. Adreno 수치와 Bitcoin SHA-256d 환산에는 사용하지 않았다. [원 측정 로그](https://hashcat.net/forum/thread-11571.html) |
| RK3588 개발자 제출 | Bitcoin 계열 SHA-256d, A76 1코어 약 16.3 MH/s, A76+A55 8스레드 약 90 MH/s | 비슷한 코어의 직접 비교점. 2.25–2.35 GHz / 16.3 MH/s는 약 138–144 cycles/nonce를 시사한다. 보드 전력·냉각·클럭은 대상과 다르며 독립 재현 또는 장기 열 데이터는 확인하지 못했다. [원 구현과 수치](https://github.com/PrimoLab/primo-arm-miner#performance) |
| Linux arm64 SHA-256 개발자 측정 | 4096 B에서 2-way interleave의 A76 +65%, A510 +25% | 파이프라인 교차 실행의 근거. 증가율은 SHA-256d와 클러스터 합계에 적용하지 않았다. [커널 패치와 측정](https://lists.infradead.org/pipermail/linux-arm-kernel/2025-September/1062899.html) |

대상 3종의 정확 모델과 실행 스택에서 재현 가능한 SHA-256d 지속값, Adreno GPU의 해당 작업 실측, DSP/QCE 성능을 함께 공개한 자료는 확인하지 못했다. 게임 FPS, Geekbench 점수와 AI TOPS도 해시레이트 산정에 쓰지 않았다.

Bitcoin 작업 1 hash는 **80 B 블록 헤더의 서로 다른 nonce 한 개**를 네트워크 target과 비교하는 데 해당한다. 헤더는 version 4 B, prevhash 32 B, merkle root 32 B, time 4 B, nBits 4 B, nonce 4 B다. 전체 SHA-256d에는 3개 압축 블록이 들고, 첫 64 B가 고정이면 midstate를 한 번만 구해 nonce당 2개로 줄인다. 첫 해시의 두 번째 블록에는 헤더 끝 16 B와 길이 640비트가, 두 번째 해시에는 digest 32 B와 길이 256비트가 들어간다. 같은 비용의 압축만 비교하면 3→2 압축은 이론상 1.5배다. 실제 개선량은 바이트 순서 변환, 상태 복제, 함수 호출과 입력 재사용에 영향을 받는다. 추가로 nonce 투입 전 처음 3라운드와 고정 스케줄 일부를 사전 계산할 수 있다. 타깃 비교를 단축하는 구현은 충분한 조건으로 후보를 걸러 내고, 반환 후보는 전체 digest로 재검증한다. [Bitcoin 헤더 명세](https://developer.bitcoin.org/reference/block_chain.html#block-headers) · [CPU SHA-256d 구현](https://github.com/JayDDee/cpuminer-opt/blob/master/algo/sha/sha256d.c) · [채굴용 사전 계산 연구](https://rakeshk.crhc.illinois.edu/dac_16_cam.pdf) · [AsicBoost 논문](https://arxiv.org/abs/1604.00575)

### CPU와 GPU 계산

- **CPU.** 압축 한 블록에 H/H2 32개와 SU0/SU1 24개가 드는 풀스케줄 구현을 기준으로, 두 압축에 SHA 명령 112개다. Arm의 A76·A77·X2·A710 표는 V0에서 cycle당 1개, A55 표도 cycle당 1개를 제시한다. H/H2 명령 지연은 4 cycles다. 전체 정격과 올바른 교차 실행을 가정하면 A90·S20+의 발행량 기준은 각각 약 **154 MH/s**다. A510은 문서상 VMC의 그룹 처리량이 cycle당 2개이고 같은 complex의 두 코어가 VPU를 공유할 수 있다. little 4코어를 2개 VPU로 공유하는 경우와 4개가 독립적으로 발행하는 경우를 양 끝으로 두면 S22+의 기준은 **158–222 MH/s**다. 실제 g0q의 VPU 동시 처리량은 미확인이다. 이 수치는 그대로의 두 압축 명령열에 대한 발행량 기준값이다. 실제 클러스터별 처리율·공유와 온도 한계가 있고, 반대로 고정 스케줄 생략은 명령 수를 줄인다. 실용 모델은 `1000 × s × (F_big/C_big + F_little/C_little)` MH/s다. F는 클러스터별 CPU 정격 GHz 합, s는 all-core 지속 클럭 비율, C는 nonce당 cycles다. A510 클러스터의 자원 공유 효과는 C 범위에 포함한 가정이다. [Arm A76](https://documentation-service.arm.com/static/64a2b013df6cd61d528c3fa0#page=39) · [Arm A77](https://documentation-service.arm.com/static/64adbc3e38511951cb79e6d4#page=62) · [Arm X2](https://documentation-service.arm.com/static/60d346c7677cf7536a55bae6#page=38) · [Arm A710](https://documentation-service.arm.com/static/61ba21e676bb7f0e683c2d42#page=57) · [Arm A55 가이드](https://documentation-service.arm.com/static/5f1fe66bbb903e39c84d7d75) · [Arm A510 가이드](https://documentation-service.arm.com/static/62bb4c10b334256d9ea8d28f)
- **GPU.** 1명령 rotate 가정에서 라운드당 rotate 6, XOR 4, Ch 3, Maj 4, add 7로 약 24개 lane 연산이다. 메시지 확장 워드당 rotate 4, shift 2, XOR 4, add 3으로 약 13개다. 두 압축에 `128×24 + 96×13 + 16 ≈ 4,336` lane 연산이다. rotate를 shift/shift/OR로 내리면 약 6,640개다. 상수 접기와 빠른 타깃 필터는 줄이고, 메모리·비교·제어 명령은 늘린다. `1000 × f_GPU × W_eff / I` MH/s에서 W_eff는 정수 혼합을 실행할 때 **GPU 전체가 실제로 완료하는 32비트 lane 연산/cycle**, I는 nonce당 정수 연산 예산이다. Mesa IR3 명령과 레지스터 구조에서 계산 가능성을 확인했지만 W_eff는 실기 전 가정이다. FP32 FMA, wave 크기, CCU 개수로 치환하지 않았다. 예를 들어 A730의 0.818 GHz, 768 lane-op/cycle과 3,800 ops에서 **165 MH/s**라는 조건부 발행량 상단을 얻는다. 같은 방식의 A640·A650 상단은 **39·59 MH/s**다. [Mesa IR3 명령 정의](https://chromium.googlesource.com/external/gitlab.freedesktop.org/mesa/mesa/%2B/78bab99812036954f1fe580180faec18b903cbfc/src/freedreno/isa/) · [Linux SM8150 DT](https://github.com/torvalds/linux/blob/v7.2/arch/arm64/boot/dts/qcom/sm8150.dtsi) · [Linux SM8250 DT](https://github.com/torvalds/linux/blob/v7.2/arch/arm64/boot/dts/qcom/sm8250.dtsi) · [Linux SM8450 DT](https://github.com/torvalds/linux/blob/v7.2/arch/arm64/boot/dts/qcom/sm8450.dtsi)

| 시나리오 | 지속 CPU 클럭 비율 | cycles/nonce, big / A55 / A510 | GPU ops/nonce | CPU+GPU 동시 계수 |
| --- | ---: | --- | ---: | ---: |
| 보수적 | 0.55–0.70 | 220–300 / 300–430 / 330–460 | 5,600–7,600 | 0.65–0.85 |
| 현실적 | 0.70–0.85 | 150–205 / 210–300 / 215–330 | 4,600–6,200 | 0.75–0.90 |
| 낙관적 | 0.85–0.98 | 120–155 / 165–225 / 165–235 | 3,800–4,900 | 0.80–0.95 |

| GPU 가정 | 보수적 GHz × W_eff | 현실적 GHz × W_eff | 낙관적 GHz × W_eff |
| --- | --- | --- | --- |
| A640 | 0.28–0.40 × 48–96 | 0.38–0.53 × 96–176 | 0.50–0.585 × 176–256 |
| A650 | 0.30–0.42 × 64–128 | 0.42–0.56 × 128–256 | 0.52–0.587 × 256–384 |
| A730 | 0.32–0.50 × 96–192 | 0.48–0.68 × 192–384 | 0.62–0.818 × 384–768 |

DT에 A640 675 MHz와 A650 670 MHz 항목도 있으나 별도 speed-bin 조건이 있어 모델에 넣지 않았다. GPU는 먼저 동일한 add/XOR/shift 혼합 마이크로벤치에서 W_eff를 좁힌다. 64·128 thread workgroup, 스레드당 1·2·4 nonce, unroll 깊이, 상수 배치와 spill을 비교한다. 모든 32 B digest를 외부로 쓰면 100 MH/s에서도 출력만 3.2 GB/s이므로 타깃 비교는 장치에서 수행하고 희소한 후보만 읽는다.

| 기기·경로 | 보수적 MH/s | 현실적 MH/s | 낙관적 MH/s |
| --- | ---: | ---: | ---: |
| A90 CPU | 27.7–48.9 | 51.3–86.4 | 82.6–125.2 |
| A90 GPU | 1.8–6.9 | 5.9–20.3 | 18.0–39.4 |
| A90 CPU+GPU | 19.2–47.4 | 42.9–96.0 | 80.4–156.4 |
| S20+ CPU | 27.7–48.9 | 51.3–86.4 | 82.6–125.2 |
| S20+ GPU | 2.5–9.6 | 8.7–31.2 | 27.2–59.3 |
| S20+ CPU+GPU | 19.7–49.8 | 45.0–105.8 | 87.8–175.3 |
| S22+ CPU | 27.9–48.7 | 51.1–88.0 | 83.6–128.5 |
| S22+ GPU | 4.0–17.1 | 14.9–56.8 | 48.6–165.3 |
| S22+ CPU+GPU | 20.7–56.0 | 49.5–130.3 | 105.8–279.1 |

CPU+GPU는 `d × (CPU 단독 + GPU 단독)`으로 계산했다. 양 끝점은 입력의 동시 조합이며 통계적 신뢰구간의 의미는 없다. A90·S20+ CPU 수치가 같은 이유는 정격과 cycles 범위를 묶어 보수적으로 모델링했기 때문이다. A77 우위나 S22+의 최신 코어 우위는 고정 클럭 실측으로 확인할 가설이다. 검증된 S22+ 메인라인 1코어 베이스에는 8코어 숫자를 적용할 수 없다. 예를 들어 1.8 GHz A510 한 코어에서 215–330 cycles라면 **5.5–8.4 MH/s**이며, 실제 부트 CPU·클럭·SHA2를 확인해야 한다.

최적화 전 기준은 CPU에서 범용 함수로 80 B와 32 B를 매번 해싱하는 경로, GPU에서 3압축과 전 digest 쓰기를 하는 정확도 경로다. 동일 클럭에서 오직 압축 수만 변경한 전후 가정은 최적화 후 처리량의 `2/3`이며, 3대 현실 CPU **102–174 MH/s**, GPU **20–72 MH/s**에 해당한다. 이 수치는 이미 같은 산술 경로를 사용하는 통제 비교용이다. CE 없는 scalar, 호출 오버헤드, GPU spill·전 digest 전송을 포함한 실제 초기 버전은 더 느릴 수 있다. 이후에는 midstate, CE 1/2/4-way, GPU 입력 생성·타깃 필터를 한 항목씩 적용해 효과를 분리한다.

**DSP와 QCE의 민감도.** 세 기기 각각에서 cDSP가 열린다는 가정 아래 `f_DSP=0.4–0.9 GHz`, `W_eff=16–64`, `I=3,800–6,600`이면 약 **1–15 MH/s**다. 이는 16/32개 lane 및 1–2개의 독립 벡터 연산이 가능한 조건을 탐색하기 위한 범위다. 슬롯 공유, 실제 Hz, 비트 회전 비용, RPC 손실을 모르므로 기기별 분포나 지속값은 미확인이다. QCE는 1개 nonce를 만드는 두 직렬 요청이 각각 200/50/10 µs라면 단일 in-flight에서 **2,500/10,000/50,000 H/s**다. 여러 nonce를 큐에 넣어 처리율을 높일 여지는 있으나 각 드라이버의 처리 동시성과 배치 기능을 확인해야 한다. 현재는 이 둘과 NPU를 합산하지 않았다. 공개 근거로 산정할 수 있는 DSP/QCE/NPU 실리콘 최대치는 미확인이다.

## 5. 예상 소비전력 및 효율

**전력 경계.** SoC 전력은 검증된 레일 에너지 카운터나 독립 계측으로만 산출한다. USB-C DC 입력은 단말 전체와 충전의 합이다. 장시간 비교에서는 비슷한 배터리 SOC·온도에서 순충방전이 작은 구간을 고른다. 충전 방향을 양으로 둔 `P_bat`를 별도로 기록해 `P_USB − P_bat`를 배터리 저장 에너지를 제외한 단말 입력의 근사로 본다. 이 차이에는 변환 손실, RAM·PMIC·모뎀·저장장치 등의 전력이 남는다. 화면 끄기 전후 차이나 활성-유휴 차이는 한계 소비전력으로 따로 보고한다. 벽전력은 단말 어댑터와 팬을 포함해 직접 적산한다. 아래 모델은 `P_AC = ΣP_USB/0.88 + 1.5 W`를 사용했다. 1.5 W는 외부 팬의 AC 입력 가정이고, 조정 호스트의 추가 전력은 미포함이다.

| 경로별 단말 USB DC 예산 범위 | A90 | S20+ | S22+ |
| --- | ---: | ---: | ---: |
| 화면 꺼진 유휴 | 0.5–1.2 W | 0.5–1.3 W | 0.6–1.5 W |
| CPU 중저클럭 / 상단 시험 | 2–3.5 / 3.5–6 W | 2–4 / 4–6.5 W | 2.5–4.5 / 5–8 W |
| GPU 단독 | 2.5–5 W | 3–6 W | 4–8 W |
| CPU+GPU 동시 | 4–7 W | 4.5–8 W | 6–10 W |

표는 냉각·전원 계측 범위를 고르기 위한 **공학 가정**이다. 벤더 전력 한도나 실기 열 허용치의 의미는 없다. SoC 단독 레일 값은 실측 전 미확인으로 두고, 계획 감도를 볼 때 중저클럭 1–3 W, 고부하 3–8 W/기기를 가정할 수 있다. 부하별 실제 SoC 비중은 별도로 계측한다. 다른 SM8450 단말의 공개 실측은 스로틀링과 GPU 전력 변화의 존재를 보여 주지만 g0q의 숫자를 대체할 수 없다. 프로젝트의 FYG8 vendor TSENS/배터리 자료를 센서 매핑에 재사용하고 메인라인 센서별 신뢰성은 다시 확인한다. [SM8450 원 측정 사례](https://www.youtube.com/watch?v=HO46vmsS61Y) · [FYG8 thermal 실기 기록](S22PLUS_NATIVE_THERMAL_V3_H0_2026-09-13.md#attended-live-qualification-and-close) · [FYG8 충전·배터리 조사](S22PLUS_FYG8_BATTERY_DATA_RESEARCH_2026-09-09.md)

| 예산 예시 | A90 MH/s @ USB W | S20+ MH/s @ USB W | S22+ MH/s @ USB W | 3대 MH/s @ AC W | 합계 H/s/W | 합계 J/TH |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| CPU 중저클럭 | 56 @ 2.5 | 61 @ 2.8 | 59 @ 3.3 | 176 @ 11.27 | 15.61 M | 64,050 |
| CPU 높은 처리량 | 65 @ 3.6 | 68 @ 4.0 | 70 @ 5.0 | 203 @ 15.82 | 12.83 M | 77,922 |
| GPU 단독 | 12 @ 3.3 | 20 @ 4.0 | 35 @ 5.3 | 67 @ 15.82 | 4.24 M | 236,092 |
| CPU+GPU | 65 @ 4.8 | 76 @ 5.3 | 90 @ 7.4 | 231 @ 21.39 | 10.80 M | 92,582 |

`H/s/W=해시 수/줄`, `J/TH=10^12/(H/s/W)`다. 예시 중저클럭 CPU에서 단말 DC만 보면 A90 **22.4 MH/s/W·44,643 J/TH**, S20+ **21.8·45,902**, S22+ **17.9·55,932**다. 팬이나 어댑터를 생략한 단말 DC와 냉각을 포함한 합계 AC는 같은 열에서 비교하지 않는다.

- **헤드리스 효과를 분해한다.** 화면 꺼진 순정 Android와 삼성 커널의 native userspace, 가능한 메인라인 Linux를 같은 알고리즘·스레드·클럭 구간에서 비교한다. 디스플레이, 불필요한 통신·카메라·오디오의 런타임 상태를 기록한다. Native init은 Android 사용자 공간을 덜어낼 수 있으나, 현재 g0q의 `cpuidle.off=1`, `clk_ignore_unused`, `pd_ignore_unused` 옵션은 메인라인 유휴 전력의 이점을 제한할 수 있다. USB·충전·thermal 등 필요한 경로는 그 상태를 먼저 확인한다. [g0q 커널 구성](../../workspace/public/src/mainline/s22plus_canary_h0/g0q.fragment) · [메인라인 전력·열 검토](S22PLUS_MAINLINE_SERVER_ASSESSMENT_H0_2026-10-27.md#thermal-frequency-and-idle-power)
- **클럭과 냉각을 비교한다.** CPU little-only, big-only, all-core에 affinity를 적용하고 지원되는 클러스터 OPP에서 저·중·상 구간을 관측한다. 최고 정격으로 시작하는 것보다 열 평형 구간의 H/s/W를 비교한다. GPU도 devfreq와 클럭·전력 도메인 상태를 짝지어 단독과 혼합을 비교한다. 외부 탈착형 방열판, 팬을 별도 조건으로 두고 배터리·표면·SoC 온도와 팬 전력까지 기록한다. 저클럭으로 단말 고정비가 지배할 수도 있어 최적점은 관측으로 고른다. [Linux CPUFreq](https://docs.kernel.org/admin-guide/pm/cpufreq.html)

## 6. 3대 통합 성능 및 분산 설계

| 경로 | 보수적 MH/s | 현실적 MH/s | 낙관적 MH/s |
| --- | ---: | ---: | ---: |
| CPU 합계 | 83–147 | 154–261 | 249–379 |
| GPU 합계 | 8–34 | 29–108 | 94–264 |
| CPU+GPU 합계 | 60–153 | 137–332 | 274–611 |

- **100 MH/s**는 조건부로 3대 CPU 현실 범위에 들어온다. 단일 기기는 CPU 최적화와 충분한 열 여유가 있거나 혼합 조건이 좋아야 검증할 수 있다. **1 GH/s**는 현재 모델의 3대 최고 조합을 약 1.6배 초과한다. **10 GH/s**와 **1 TH/s**는 각각 약 16배, 1,600배로, 추정의 통상적인 조정으로 설명되지 않는다.
- 조정 호스트가 `job_id`, 헤더 앞부분, target, `[start,end)` 범위와 작업 기한을 발급한다. 각 CPU/GPU/DSP 작업자가 독립 범위를 사용한다. 새 tip에서는 이전 작업을 취소하고 stale 결과를 별도 집계한다. 32비트 범위가 소진되기 전에 coinbase extranonce로 새 merkle root를 만들 수 있다. 250 MH/s에서 전체 nonce 공간은 약 17.2초다. 실제 템플릿·coinbase가 필요 없는 오프라인에서는 불변 작업 벡터나 서로 다른 검증 헤더를 발급하면 된다. [BIP 22 getblocktemplate](https://github.com/bitcoin/bips/blob/master/bip-0022.mediawiki)
- 1개 descriptor를 128 B로 잡고 3대가 1초마다 임대를 갱신하면 순수 작업 전달량은 약 384 B/s다. 실제 패킷, 인증, heartbeat와 결과가 추가돼도 우선 측정할 변수는 대역폭보다 작업 교체 지연과 Wi-Fi/USB 재접속이다. `tested_count`, 마지막 확정 범위, stale·오류, 클럭·온도·전력·boot ID를 수집한다. 연결이 끊긴 임대의 미확실 범위는 재할당하지 않고 새 nonce 범위를 발급한다. 조정기가 중복 범위와 결과를 걸러 내고, CPU 기준 digest로 후보를 검산한다.
- 무인 운용 검증 항목은 서비스 자동 시작, 유효 열 제한, 충전·냉각 실패 시 부하 종료, 감시 프로세스와 전원 복귀, 재접속 후 작업 기한 확인이다. 종료 또는 격리된 노드의 기여를 즉시 0으로 반영하고 나머지를 이어가는 구조를 VM에서 먼저 검증할 수 있다. 현 프로젝트의 RAM PID 1·SSH·정상 복귀 기록은 장기 무인 부하나 stall 후 자동 복구를 입증하지 않는다. [S22+ 로드맵과 운영 상태](../../GOAL.md) · [S20+ 상태](../../GOAL_S20PLUS.md) · [A90 상태](../../GOAL_A90.md)

## 7. Bitaxe Gamma와 비교

공개 설계는 BM1370 1개를 사용한다. 원 제작자는 S21 Pro의 234 TH/s를 195칩으로 나눈 **약 1.2 TH/s**를 제시하고, BM1370에 관해 **15 J/TH**의 Bitmain 수치를 인용한다. 이를 1.2 TH/s에 곱하면 **18 W**다. 개별 보드의 클럭·DC 입력·팬에 따라 달라진다. 독립 제작·판매자의 601 실기 기록은 순정 설정에서 약 **1.07 TH/s**를 제시한다. 본 보고서의 비교점은 1.2 TH/s @ 18 W DC를 가정하고, 88% 변환이면 약 20.5 W AC 및 **17.0 J/TH**다. 비교점의 AC는 측정값이 아니다. [Bitaxe 설계와 BM1370 근거](https://github.com/bitaxeorg/bitaxeGamma/blob/main/readme.md) · [Bitmain S21 Pro 사양](https://support.bitmain.com/hc/en-us/articles/31321354157593-S21-Pro-Specification) · [Gamma 601 자체 측정](https://bitaxe.de/en/bitaxe-overclock-settings)

- 1.2 TH/s는 현실 CPU+GPU 합계 137–332 MH/s의 약 **3,600–8,700배**, 낙관적 상단 611 MH/s의 약 **1,960배**다.
- 벽전력 모델 기준 Bitaxe의 17.0 J/TH와 스마트폰 중저클럭 CPU 64,050 J/TH는 약 **3,770배**, 스마트폰 CPU+GPU 92,582 J/TH는 약 **5,440배** 차이다. ASIC은 SHA 라운드·스케줄을 전용 파이프라인에서 수행한다. 스마트폰은 범용 명령 발행, 레지스터 접근, 런타임과 유휴 전력을 함께 부담한다.

## 8. 솔로 블록 발견 확률

2026-12-03 **07:40 KST** 조회에서 두 탐색기가 동일한 tip **978,530**와 `nBits=0x1701f0a3`를 반환했다. 현재 에포크는 높이 **977,760**에서 시작했다. 두 응답의 80 B 헤더를 직접 SHA-256d해 tip ID와 nBits를 확인했다. compact target을 직접 풀면 Bitcoin 난이도 약 **145.089 T**이며, 유효 해시 1개가 target 이하일 확률은 `p=(target+1)/2^256`, 평균 시도 횟수는 약 **6.23162×10^23**이다. 익숙한 근사는 `D×2^32`다. 표는 높이·시간·난이도를 이 시점에 고정하고 중복·stale 없는 24/7 가동과 균일 해시를 가정한다. 실제 장기 결과에는 난이도 변화, 가동 중단 및 블록 수용 지연이 반영된다. [mempool.space tip 블록 데이터](https://mempool.space/api/block/000000000000000000019f0f5a5d421793294e80e4d25c581a6b30e833967810) · [Blockstream 동일 헤더](https://blockstream.info/api/block/000000000000000000019f0f5a5d421793294e80e4d25c581a6b30e833967810) · [에포크 시작 블록](https://mempool.space/block/0000000000000000000141189eb49e8b217f8e8dc9871358c4661d9f13f345cc) · [Bitcoin nBits 정의](https://developer.bitcoin.org/reference/block_chain.html#target-nbits)

| 유효 해시레이트 | 1일 확률 | 30일 확률 | 365일 확률 | 평균 대기, 년 |
| --- | ---: | ---: | ---: | ---: |
| 50 MH/s | 6.93×10⁻¹⁰% | 2.08×10⁻⁸% | 2.53×10⁻⁷% | 3.95×10⁸ |
| 100 MH/s | 1.39×10⁻⁹% | 4.16×10⁻⁸% | 5.06×10⁻⁷% | 1.98×10⁸ |
| 203 MH/s, 현실 CPU 예 | 2.81×10⁻⁹% | 8.44×10⁻⁸% | 1.03×10⁻⁶% | 9.73×10⁷ |
| 250 MH/s, 통합 기준점 | 3.47×10⁻⁹% | 1.04×10⁻⁷% | 1.27×10⁻⁶% | 7.90×10⁷ |
| 611 MH/s, 낙관 상단 | 8.47×10⁻⁹% | 2.54×10⁻⁷% | 3.09×10⁻⁶% | 3.23×10⁷ |
| 1 GH/s | 1.39×10⁻⁸% | 4.16×10⁻⁷% | 5.06×10⁻⁶% | 1.98×10⁷ |
| 10 GH/s | 1.39×10⁻⁷% | 4.16×10⁻⁶% | 5.06×10⁻⁵% | 1.98×10⁶ |
| 1 TH/s | 1.39×10⁻⁵% | 4.16×10⁻⁴% | 0.00506% | 19,760 |
| 1.2 TH/s, Bitaxe 비교점 | 1.66×10⁻⁵% | 4.99×10⁻⁴% | 0.00607% | 16,467 |

계산은 `λ = H × p × t`, `P(≥1)=−expm1(−λ)`, `E[t]=1/(H×p)`다. 유효률을 90%로 관측했다면 H에 0.90을 곱한다. 가변 난이도와 해시레이트를 다룰 때는 구간별 `λ=Σ H_i p_i t_i`를 사용한다. 다음 코드로 표의 계산을 재현할 수 있다.

```python
from math import expm1

bits = 0x1701f0a3
target = (bits & 0x7fffff) << (8 * ((bits >> 24) - 3))
p = (target + 1) / 2**256
day = 86400
for mh in (50, 100, 203, 250, 611, 1000, 10_000, 1_000_000, 1_200_000):
    rate = mh * 1e6 * p
    percent = [-100 * expm1(-rate * day * days) for days in (1, 30, 365)]
    print(mh, *percent, 1 / (rate * 365 * day))
```

## 9. 현재 프로젝트에서 즉시 검증 가능한 항목

호스트에서 세 대상의 자료를 각각 대조했다. S20+는 12월 3일 USB/Download 첫 실기의 보존 `.config`와 `board.dtb`를 읽었고, S22+는 base-v1 보존 `.config`, g0q DT 소스와 SMP 후속 기록을 대조했다. A90은 삼성 원본 설정과 실기 `/proc/config.gz`를 대조한 인벤토리 및 컴퓨트 기록을 재사용했다.

| 대상 | 보존 소스·실기 증거 | 지금 가능한 검증과 남은 포팅 |
| --- | --- | --- |
| **A90** | 삼성 커널 native-init에서 V3301 invocation ID와 V3302 128×128 GPU UAV readback을 실기로 확인했다. V3303의 KMS 표시는 추가 증거다. 과거 UFS `switch_root`·Debian 기능은 부분적으로 확인됐다. H41은 dormant이며 현재 건강·상주 버전은 미확인이다. | H0에서 C2 readback 형식, FD640 사용자 공간 초기화 등 기존 증거를 재사용한다. 현재 resident에 같은 GPU 명령 또는 작업 바이너리가 있다는 가정은 두지 않는다. 순정 또는 vendor native의 CPU/컴퓨트 벤치를 우선 검토한다. 지속 Debian 및 MSM DRM 전환은 별도 포팅이다. [C1 실기](NATIVE_INIT_V3301_GPU_COMPUTE_C1_INVOCATIONID_LIVE_2026-06-26.md) · [C2 실기](NATIVE_INIT_V3302_GPU_COMPUTE_C2_PATTERN_LIVE_2026-06-26.md) · [A90 현재 상태](../../GOAL_A90.md#selected-bounded-unit-h41-rollback-recovery-dormant) |
| **S20+** | Android 식별과 건강 기록, 메인라인 6.18 RAM PID 1 및 USB2 ACM 왕복은 있다. 첫 12월 3일 케이블 유지 실기에서는 180초 동안 해당 USB 열거가 없었고 Android 복귀가 확인됐다. 그 보존 설정은 `SMP=y`지만 CPUFreq·thermal·DRM·remoteproc이 꺼져 있고 실제 DTB에서 GPU와 cDSP가 disabled다. QCE DT 노드에서 status 속성은 없으나 보존 설정에 사용 가능한 QCE 경로가 없다. | 기존 Android의 CPU 및 vendor Vulkan 후보가 우선이다. 메인라인은 RAM 계산 결과를 ACM으로 반환하는 유한 벤치에 적합한 출발점이다. 모든 CPU 온라인·열 관리, DRM/GMU 및 cDSP, 지속 Debian·SSH를 추가로 검증해야 한다. [메인라인 포트](S20PLUS_G986N_MAINLINE_Y2Q_H0_2026-11-22.md) · [12월 3일 실기](S20PLUS_G986N_USB_DOWNLOAD_2026-12-03.md) · [y2q DT](../../workspace/public/src/mainline/s20plus_y2q_h0/sm8250-samsung-y2q-h0.dts) |
| **S22+** | 7.2.11 계열 base-v1에서 read-only UFS Debian PID 1 및 USB/LAN SSH를 같은 부팅에서 확인했다. 보존 구성은 `SMP=y`, `maxcpus=1`, `ARM_QCOM_CPUFREQ_HW=y`, `QCOM_TSENS=y`다. DRM/remoteproc/QCE는 꺼져 있고 `QCOM_FASTRPC=m`이 있어도 g0q DT의 GPU/cDSP/QCE는 disabled다. 8코어 후속은 H0에서 검증됐다. | H0에서 SMP report와 부팅 구성, 기존 native TSENS 센서 지도, Debian 전달·결과 회수 형식을 재사용한다. 단일 코어 CPU smoke와 8코어·cpufreq·TSENS 검증은 다른 증거 단위다. Turnip, cDSP, QCE는 보드와 펌웨어 포팅이 필요하다. [base-v1](S22PLUS_MAINLINE_BASE_V1_2026-12-03.md) · [SMP H0](S22PLUS_MAINLINE_SMP_H0_2026-12-03.md) · [g0q DT](../../workspace/public/src/mainline/s22plus_canary_h0/g0q.dtsi) |

호스트에서 바로 가능한 것은 SHA-256d 기준 벡터, AArch64 교차 빌드와 역어셈블, QEMU 결과·오류 경로, SPIR-V와 IR3 정적 검토, 분산 작업 임대 모의실험이다. QEMU 타이밍은 실기 처리량과 전력 근거에서 제외한다. 연결된 D0에서는 각 대상의 계약에 포함된 정확한 읽기만 선택한다. A90은 현재 resident와 기존 owner를 확인하고 허용된 관측기로 제한한다. S20+ 순정 고정 공개 속성 프로파일과 S22+ 고정 연구 리더도 각 프로파일의 수집 범위 내에서 사용한다. 새 CPU/GPU 부하 실행이나 바이너리 전달은 D0 조회와 별도의 실기 범위다. [A90 계약](../operations/targets/A90_TARGET_CONTRACT.md#a90-d0) · [S20+ 계약](../operations/targets/S20PLUS_G986N_TARGET_CONTRACT.md#s20-routine-d0-public-property-reads) · [S22+ 계약](../operations/targets/S22PLUS_FYG8_TARGET_CONTRACT.md#s22-d0)

## 10. 추가 연구와 우선순위

| 순서 | 단위 | 다음 결정에 쓰는 증거 |
| --- | --- | --- |
| 1 | 공통 오프라인 CPU 벤치 설계 → 순정 또는 기존 정상 환경 기준선 | 기기별 SHA2, core/cluster cycles/nonce, 실제 Hz, 스레드 확장과 DC W. 100 MH/s 합계 및 저클럭 효율 검증 |
| 2 | A90 GPU compute readback 기반의 int32 혼합과 SHA-256d, S20+·S22+ vendor Vulkan 비교 | 시간당 정수 lane 처리량, 드라이버 식별, 스필·정확도·GPU 전력. A90의 기존 컴퓨트 증거를 가장 먼저 재사용 |
| 3 | S22+ SMP/TSENS·S20+ 메인라인 관측, 이후 각 기기 네이티브/Android 대응 벤치 | 동일 열·클럭에서 OS 효과, CPU+GPU 혼합 Pareto 곡선, 어떤 서비스 제거가 실제 유휴·부하 전력을 바꾸는지 |
| 4 | cDSP FastRPC 가용성·RPC 고정비 → HVX 정확도, QCE 짧은 요청 경로·지연 | 실제 실행 도메인, 작은/큰 배치의 P50/P95, 동시 작업에 추가되는 H/s/W. QCE는 80/32 B 지연으로 추가 투자 여부를 판단 |
| 5 | 분산 오프라인 리플레이와 열·전원·재접속 검증 | 유효 처리율, 중복 0, 기한 초과 처리, 통제 가능한 중단과 복구. 텐서 가속은 정확한 32비트 연산 경로가 확인될 때만 재평가 |

## 11. 실기 벤치마크 계획

1. **정답을 고정한다.** 호스트 기준은 `sha256(sha256(header).digest()).digest()`다. Python `hashlib.sha256`을 사용하며 Bitcoin 타깃 비교는 raw digest를 little-endian 정수로 읽는다. Genesis 80 B 헤더의 nonce는 2083236893이고 사람이 읽는 SHA-256d는 `000000000019d6689c085ae165831e934ff763ae46a2a6c172b3f1b60a8ce26f`다. 해당 값을 호스트에서 재계산했다. Genesis 인접 nonce, 0·1·`0xffffffff`, 두 작업의 midstate 변경, target 미만·동일·초과 케이스와 범위 끝을 테스트한다. 작은 범위의 digest 전체를 기준과 대조한 뒤, 많은 후보가 반환되는 완화 target과 결과 버퍼 overflow를 시험한다. [Bitcoin Core genesis 구성](https://github.com/bitcoin/bitcoin/blob/master/src/kernel/chainparams.cpp)
2. **부팅과 경로를 식별한다.** 승인된 범위에서 모델/보드/빌드, boot ID, 온라인 CPU, HWCAP, 실제 클러스터 Hz, 열 센서와 전력계의 단위를 기록한다. Vulkan은 device ID·드라이버·compute queue를 확인하고 소프트웨어 Vulkan/PoCL 경로를 구별한다. cDSP와 QCE는 인터페이스 존재 확인 → 작은 입력 정답 → 실제 하드웨어 실행 확인 순서로 진행한다.
3. **정확도와 지속 처리량을 각각 확인한다.** 허용된 환경에서 1–3초 smoke, 15–30초 비교, 60–180초의 유한 오프라인 부하를 순서대로 설계한다. 부팅·복구 예산이 더 짧으면 해당 한도를 따른다. CPU는 scalar/CE 1-way/2-way/4-way와 클러스터 배치, GPU는 3압축 기준·midstate·희소 readback·배치 크기를 비교한다. DSP는 같은 커널에서 RPC 제출·완료와 DSP 내부 시간을 나눠 기록한다. QCE는 짧은 두 지연과 큰 연속 입력을 별도 비교한다. 환경과 설정을 맞춘 반복 3회로 실행 간 편차를 기록한다.
4. **전력·온도·가용 시간을 합친다.** 유휴 → 부하 → 회복을 같은 환경에서 측정한다. 적산 USB/AC Wh·팬 Wh, 배터리 signed 전류/SOC, SoC·PMIC·배터리·표면 온도와 관측 Hz를 맞춘 타임라인을 남긴다. 초반 피크와 후반 median·p10, 완료된 고유 nonce 수, 시험 중 스로틀링 또는 누락된 값, 회복 시간을 보고한다. 기존 열 보호를 사용하며 센서 상실, 기기/배터리별 운영 한계 도달, 부하 종료 불능, 장치 건강 불확실 시 그 작업을 중단한다. 60–180초 동안 아직 열 평형이 없으면 그 결과는 유한 구간 수치로 보고한다. 20–30분 이상의 별도 오프라인 지속 검증과 무인 시험은 검증된 열·전원·정상 복귀가 확보된 후의 설계 항목이다.
5. **관측 수락 기준을 고정한다.** nonce 범위와 정확 구간 수, CPU 참조 digest·target 판정 일치, 지정 시간 종료와 유휴 복귀가 확인되어야 처리량에 포함한다. 3대 비교는 같은 헤더·빌드 명세·환경 조건에서 동시 구간을 계측한다. 부하와 결과는 오프라인으로 한정하고, 실제 풀 연결·채굴 서비스 가동은 이번 범위에서 제외했다. 원시 실기 데이터와 단말 식별자는 향후 각 대상의 `workspace/private/` 증거에 남긴다.

## 12. 참고 자료와 근거

- **프로젝트 소스와 실기** — 대상 식별·운용 상태는 세 GOAL과 대상 계약, 커널 구성과 runtime 증거는 해당 후보의 보존 산출물에 근거한다. 공개 체크아웃 기준은 `03c8e2c76e`다. S20+ USB/Download 실기의 `.config` SHA-256은 `5bdf086db90138444a0b764b9d2914586adfe2a2080b11ccc5fd87384a696076`, S22+ base-v1 호스트 트리의 것은 `60740d83256ce7fda32e2d16066ed4502b4ea6070828d0f4e53a8aeffe4ea989`다. [A90 GOAL](../../GOAL_A90.md) · [S20+ GOAL](../../GOAL_S20PLUS.md) · [S22+ GOAL](../../GOAL.md)
- **공개 하드웨어와 드라이버** — Qualcomm 제품 브리프와 OpenCL·HVX 매뉴얼, Arm 최적화 가이드, Linux SoC DT와 QCE 드라이버, Mesa GPU/IR3 테이블을 위 산정에 사용했다. SoC 노드와 제어기 드라이버가 존재한다는 사실과 해당 단말 부팅에서 접근 가능한지는 각각 확인해야 한다. [Qualcomm Linux 그래픽 가이드](https://docs.qualcomm.com/bundle/publicresource/topics/80-80020-19) · [Linux MSM DRM](https://github.com/torvalds/linux/tree/v7.2/drivers/gpu/drm/msm) · [Linux FastRPC 드라이버](https://github.com/torvalds/linux/blob/v7.2/drivers/misc/fastrpc.c)
- **연산·네트워크** — SHA-256 규격과 Bitcoin 블록 헤더, 공개 SHA-256d 구현을 기준으로 압축 수를 확인했다. 난이도는 두 탐색기의 같은 높이와 헤더에 기반해 compact target으로부터 다시 계산했다. [NIST FIPS 180-4](https://csrc.nist.gov/pubs/fips/180-4/upd1/final) · [Bitcoin Core PoW](https://github.com/bitcoin/bitcoin/blob/master/src/pow.cpp) · [Bitcoin 개발자 참고](https://developer.bitcoin.org/reference/block_chain.html)
