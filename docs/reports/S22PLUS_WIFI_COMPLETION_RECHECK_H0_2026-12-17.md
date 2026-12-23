# S22+ Wi-Fi 완료 재확인 H0

2026-12-17. 호스트와 ARM64 VM에서만 진행한 작업이다. 단말에는 어떤 동작도 하지 않았다. 이 기록은 실기 실행을 승인하지 않는다. 실기 A/B는 별도 계약과 등록이 필요하다.

## 결론

- 출하 모듈 `brcmfmac.ko`(sha256 `2bdde2fb8c49…`)에서 가설한 TX 정체를 VM으로 재현했다. 인터럽트가 생산자 인덱스보다 먼저 도착하고 다음 인터럽트가 없으면 MSI와 INTx 모두 6초 이상 멈춘다. 이때 TX 흐름은 막히고 netif 큐도 멈춘다. 장치 측 생산자는 511이고 호스트 소비자는 0이며 완료 511개가 남는다.
- 마커가 늦는 경우 결과는 지연 시간에 따라 다르다. 60ms 지연은 출하 코드의 768ms 마커 대기가 회복한다. 1000ms 지연은 출하 코드와 수정본 모두에서 정체로 끝난다. 이 경우는 수정 범위 밖이다.
- 두 다운스트림 패치를 이 포트의 SEQNUM 작업자에 맞게 옮겼다. 빈 인터럽트 처리 뒤에 한 번 재확인한다. 인터럽트와 도어벨 뒤에는 500ms 동안 10ms 간격으로 확인한다. 이 수정은 인덱스 지연 두 경우와 인터럽트 없는 경우를 MSI와 INTx에서 모두 회복했다. 회복한 대상은 남아 있던 511개다.
- 수정 모듈은 sha256 `a5528bd739c618d1fa70c095b95cfe83b5ffd54c4daf1b106dd82acefe35b63a`이고 vermagic은 `7.2.11-g0q-ram-h0 SMP preempt mod_unload aarch64`다. 성능 커널 트리로 빌드했다.

## 고정 입력

| 항목 | 값 |
|---|---|
| 커널 이미지 | 성능 트리 `Image` sha256 `3f23ce79…c9458c`, 7.2.11-g0q-ram-h0, HZ=250, MODVERSIONS 꺼짐 |
| 출하 모듈 | [포트 원본](../../workspace/private/analysis/s22plus-wifi-20261129/followup/station-pool-reserve/port/brcmfmac/) `brcmfmac.ko` sha256 `2bdde2fb8c49e5d478006f0477d8b826ff9ae962d40239316d5ca0334945a335` |
| 재빌드 대조 | 같은 원본을 성능 트리로 다시 빌드한 `16d86d83…`. `.text`가 출하 모듈과 바이트 단위로 같다(`ee18b954a43cc144…`) |
| QEMU | 보관본 10.2.1, TCG, `virt` GICv3, cortex-a76 2코어, 768 MiB |
| 장치 모델 | [station-ring-sleep](../../workspace/private/analysis/s22plus-wifi-20261129/followup/station-ring-sleep/) vfio-user 피어(rev7, SEQNUM, 칩 TCM 인덱스) + 이번 [fault.inc](../../workspace/public/src/mainline/s22plus_wifi_completion_h0/fault.inc) |
| 부하 | 게스트 모듈 [burst.c](../../workspace/public/src/mainline/s22plus_wifi_completion_h0/burst.c)가 1024바이트 프레임을 netif가 멈출 때까지 보낸다(최대 1700개). 관측 노드는 드라이버의 호스트 상태만 읽는다. |

성능 트리는 이미지만 빌드했으므로 cfg80211, brcmutil, rfkill의 심볼은 donor-build `Module.symvers`에서 해당 세 모듈 줄만 가져왔다. 두 트리의 `.config`는 명령줄과 무관한 모듈 하나만 다르다. Codex의 첫 시도가 `peer failed`로 끝난 원인은 Codex 샌드박스가 vfio-user 소켓 생성을 막은 것이었다(`create: Operation not permitted`). 같은 피어가 이 세션에서는 정상 동작했다.

## 고장 모델

피어는 흐름 링 512칸이 찰 때까지 완료 기술자를 호스트 메모리에 쓰기만 하고 인덱스 공개와 인터럽트를 보류한다. 511개가 차면 고장 하나를 넣고, 묶음 전체가 소비될 때까지 인터럽트를 더 보내지 않는다.

| 경우 | 내용 | 대응 가설 |
|---|---|---|
| `index` | 인터럽트 먼저. 드라이버가 인덱스를 처음 읽은 뒤 60ms에 생산자 511 공개 | (a) |
| `quick` | 같은 조건에서 처음 읽은 값이 반환된 직후 공개 | (a) 좁은 경쟁 |
| `marker` | 인덱스 공개 후 인터럽트. 첫 기술자의 modulo-253 마커는 오래된 값이고 60ms 뒤 바로잡음 | (b) |
| `markerlate` | 같은 조건에서 1000ms 뒤 바로잡음. 768ms 대기보다 길다 | (b) 대기 초과 |
| `bell` | 인터럽트 없이 채운 뒤 150ms에 공개 | 도어벨 후 폴링 |
| `none` | 대조군. 고장 없이 일반 인터럽트 사용 | — |

모델 자체의 결함 하나를 고쳤다. 피어가 1024칸 TX 완료 링을 넘겨 쓰면 이후 마커가 깨져 가짜 정체가 생긴다. 이제 호스트 읽기 인덱스를 확인하고, 읽기가 진행되면 이어서 처리한다.

## 재현 결과

표의 값은 마지막 표본 기준이다. 표본은 0.25초 간격으로 25개를 남겼다. "정체"는 netif 정지가 24/25 표본에서 유지됐다는 뜻이다.

| 경우 | 출하 MSI | 출하 INTx | 재빌드 대조 | 수정본 + `completion_recheck=0` |
|---|---|---|---|---|
| none | 정상, 1700 송신 | 정상 | 정상 | 정상 |
| index | **정체** | **정체** | **정체** | **정체** |
| quick | **정체** | **정체** | **정체** | **정체** |
| marker | 회복(공개 후 1ms) | 회복(8ms) | 회복(5, 4ms) | 회복(4, 5ms) |
| markerlate | **정체** | **정체** | **정체** | **정체** |
| bell | **정체** | **정체** | **정체** | **정체** |

출하 MSI `index`의 구체적인 값은 다음과 같다. 피어 기준으로 고장 시 인터럽트가 115에서 116으로 하나 늘었다. 드라이버는 같은 밀리초 안에 생산자 0을 읽었다. 60ms 뒤 생산자 511을 공개했고 이후 인터럽트는 없었다. 게스트 표본 S2(5.20초)부터 FINAL(11.58초)까지 6.4초 동안 `netif_stopped=1 flow_blocked=1 outstanding=511`이 유지됐다. 호스트 TX 완료 링 캐시는 `w=0 r=0`이고 흐름 링은 `w=511 r=0`이었다. 장치 측은 생산자 511, 소비자 0이었다. INTx도 같은 값이었다. 피어의 전달 수는 230에서 232가 된 뒤 멈췄다. `markerlate`에서는 호스트가 `w=511`을 봤지만 `r=0`에 머물렀다. 첫 마커가 맞지 않아 대기가 만료된 것이다.

언로드 실험에서는 나중의 펌웨어 조회 하나가 인터럽트를 만들자 정체가 풀렸다(출하 `index` 7.2초, 수정본 `markerlate` 6.6초). 이 모델에서는 나중의 인터럽트가 멈춘 링을 회복한다.

## 수정

[completion-recheck.patch](../../workspace/public/src/mainline/s22plus_wifi_completion_h0/completion-recheck.patch)는 포트 원본에 적용한다. 변경량은 `msgbuf.c` +201/−7, `msgbuf.h` +2, `pcie.c` +1, `flowring.c` +1이다. 이 중 동작 변경은 약 70줄이고 나머지는 카운터다.

- 근거: 다운스트림 [0fb7fbd0a391](../../workspace/private/analysis/s22plus-wifi-20261129/donor-patches/0fb7fbd0a3914a411b35dc0f6f97f78713e28a05.patch)은 INTx 뒤 약 1ms에 다시 확인한다. [0e5b5ac850a6](../../workspace/private/analysis/s22plus-wifi-20261129/donor-patches/0e5b5ac850a6d09afbfdb083098a44cb4edfd8f0.patch)은 인터럽트와 도어벨 뒤 500ms 동안 10ms마다 확인한다.
- 이식 방식: 두 패치를 ISR의 `usleep`이나 별도 mutex로 옮기지 않았다. 이 포트는 모든 D2H 링 처리를 `seq_work` 하나에서 수행한다. 재확인과 폴링도 같은 작업 항목의 다음 실행으로 넣어 처리가 단일 스레드로 유지된다.
  - 인터럽트: `mod_delayed_work(…, 0)`으로 즉시 실행한다. 대기 중인 폴링도 앞당긴다. 폴링 창은 지금부터 500ms다.
  - 처리 결과: 인터럽트 처리가 비어 있었으면 다음 틱(1 jiffy, 4ms)에 한 번 재확인한다. 마커 대기는 기존 1 jiffy 재시도를 유지한다. 나머지는 창이 열려 있는 동안 10ms(3 jiffy) 간격으로 확인한다.
  - 도어벨: `brcmf_pcie_ring_mb_ring_bell`이 창을 연장하고 비어 있을 때만 폴링을 예약한다. 이미 예약된 처리는 늦추지 않는다.
  - 모든 재예약은 `seq_lock` 아래에서 `seq_active`를 확인한다. 기존 pause와 detach의 `cancel_delayed_work_sync`가 그대로 정리한다.
  - `seq_poll_until`은 attach에서 `jiffies`로 초기화한다. 이를 빼면 부팅 후 5분 동안 `INITIAL_JIFFIES` 때문에 창이 열린 것으로 판정된다.
- `completion_recheck`(기본 1, 0444): 0이면 출하 코드와 같은 예약으로 돌아간다. 위 표의 마지막 열이 12개 경우 모두 출하와 같은 결과임을 보여준다. 이 값은 A/B의 같은 바이너리 대조와 현장 차단 스위치로 쓴다.

## 카운터 노드

`completion_stats`(기본 0, 0444)를 1로 적재하면 `/sys/module/brcmfmac/parameters/completion_stats` 한 노드가 텍스트를 반환한다. 끄면 `0`만 반환한다(`fixed-nostats` 4회 확인). 값은 호스트에 캐시된 상태만 읽으며 펌웨어나 TCM에 접근하지 않는다. 수명은 msgbuf attach와 detach에 묶었고 mutex로 보호한다.

```
jiffies irq irq_passes empty_irq_passes recheck_passes recheck_hits poll_passes poll_hits bell_arms marker_retry_passes marker_giveups poll_open recheck
tx_submitted tx_completed tx_outstanding flow_blocked flow_block_events
ring {ctrl_post,rxbuf_post,ctrl_cpl,tx_cpl,rx_cpl} w r depth marker_waits
flow N w r depth outstanding        (사용 중인 흐름 링, 최대 8개)
```

수정본에서 `completion_recheck=0`으로 둔 MSI `index` 정체의 FINAL 값은 다음과 같다.

```
irq=116 irq_passes=116 empty_irq_passes=1 poll_passes=0 marker_giveups=0 poll_open=0 recheck=0
tx_submitted=511 tx_completed=0 tx_outstanding=511 flow_blocked=1 flow_block_events=1
ring tx_cpl w=0 r=0 depth=1024 marker_waits=0
flow 0 w=511 r=0 depth=512 outstanding=511
```

(b) 대기 초과의 특징은 `ring tx_cpl w=511 r=0 marker_waits=1`과 `marker_giveups=1`이다. (a)에서는 장치 생산자가 앞서 있어도 호스트 캐시 `w`는 0이다. 이 노드는 펌웨어를 읽지 않으므로 그 차이를 직접 보여주지 못한다. 대신 빈 인터럽트 처리, 미완료 수, 흐름 차단과 `w==r`의 조합으로 (a)를 식별한다.

## 수정본 VM 결과

| 경우 | MSI | INTx | 회복한 처리 |
|---|---|---|---|
| none | 정상 | 정상 | — |
| index | 회복, 공개 후 12ms | 회복, 13ms | `poll_hits=1`(빈 인터럽트 뒤 재확인은 비었음) |
| quick | 회복, 6ms | 회복, 9ms | `recheck_hits=1` |
| marker | 회복, 4ms | 회복, 2ms | 기존 마커 재시도 |
| markerlate | **정체** | **정체** | `marker_giveups=1`, 수정 범위 밖 |
| bell | 회복, 6ms | 회복, 7ms | `poll_hits=1`(도어벨 창) |

회복된 모든 경우에서 같은 511개가 소비됐다. 피어의 소비자는 511에 도달했고, 이후 송신을 포함해 `tx_submitted=1536 tx_completed=1536 tx_outstanding=0`으로 끝났다. `none`에서는 1700개를 모두 보냈다.

추가로 다음을 확인했다.

- 유휴 상태: 카운터를 켠 30회 모두 두 번의 1.5초 유휴 구간(조인 후, 부하 후)에서 `poll_passes`, `recheck_passes`, `marker_retry_passes`가 변하지 않았다. `poll_open=0`이었다. 이벤트 하나당 추가 처리는 재확인 1회와 폴링 약 42회로 제한된다. 연속 트래픽 중에는 12ms마다 한 번 처리한다.
- 해제: `--unbind` 6회(none, index, markerlate × MSI, INTx). 펌웨어 조회 직후 `poll_open=1`인 상태에서 PCI unbind와 `rmmod`를 수행했다. 언로드 후 0.7초까지 dmesg에 BUG, WARNING, Oops, 호출 추적, hung task와 soft lockup이 없었다. 출하 모듈 unbind 4회도 같은 검사를 통과했다.
- 모든 62회 VM이 `VM_DONE`으로 끝났다. 커널 경고 검사는 init에서 dmesg로 수행했다.

## 산출물

| 항목 | 경로 |
|---|---|
| 하네스와 고장 모델 | [s22plus_wifi_completion_h0/](../../workspace/public/src/mainline/s22plus_wifi_completion_h0/) `vm.py build`, `vm.py run TAG --driver … CASE…` |
| 빌드 기록 | [build.json](../../workspace/private/analysis/s22plus-wifi-completion-20261217/build.json): 모듈 세 개, burst, 피어, 패치 해시 |
| 전체 결과 | [summary.json](../../workspace/private/analysis/s22plus-wifi-completion-20261217/summary.json) 62회. 각 실행의 serial, endpoint.log와 result.json은 같은 폴더의 태그별 하위 폴더에 있다 |
| 수정 모듈 | `workspace/private/analysis/s22plus-wifi-completion-20261217/build-fixed/brcmfmac/brcmfmac.ko` sha256 `a5528bd739c618d1fa70c095b95cfe83b5ffd54c4daf1b106dd82acefe35b63a` |

## 실기 A/B 제안

이 절은 제안이다. 실행에는 별도 계약 등록과 입회 허가가 필요하다.

- **구성**: USB-first station 구성을 쓴다. 통합 BRIDGE/LINK 구성은 쓰지 않는다. Wi-Fi station이 시험 대상이고, USB NCM은 [독립 관측 경로](../operations/EXPERIMENT_WORKFLOW.md#validate-the-change-that-matters) 규칙에 따른 진단 경로다.
- **비교군**: 요청은 출하 모듈과 수정 모듈의 비교였다. 그런데 출하 모듈에는 카운터가 없어 정체 시점의 진단을 남길 수 없다. 그래서 같은 수정 바이너리 `a5528bd7…`의 두 설정을 권한다.
  - A: `completion_recheck=0 completion_stats=1`. VM 12개 경우에서 출하 모듈과 같은 결과를 냈다.
  - B: `completion_recheck=1 completion_stats=1`.
  - 출하 `2bdde2fb…`는 A의 동작에 의문이 생길 때만 참조 실행으로 쓴다. 비교군마다 별도 부팅을 사용한다. 실행 중 `rmmod`나 `insmod`는 하지 않는다.
- **부하**: 12월 14~16일과 같은 unpaced 1 MiB HTTP 응답이다. 요청 하나에 새 TCP 연결 하나를 쓴다. 비교군마다 6회를 A, B, A, B 순서로 교차한다. 기존 결과는 unpaced 1 MiB에서 6회 중 4회 정체였다. 4/6 대 0/6이면 Fisher 단측 p는 약 0.03이다.
- **관측**: USB에서 `completion_stats` 노드, `/proc/interrupts`의 brcmf 줄과 `wlan0` 통계를 가져온다.
  - 시점: 부하 전, 5초 간격, 호스트가 HTTP 시간 초과를 감지한 직후, 그 뒤 1초와 5초.
  - 한 번 읽을 때의 전송량은 1 KiB 미만이다. 이 노드는 펌웨어를 읽지 않는다.
  - 접근 시각은 호스트 단조 시각과 단말 uptime으로 모두 기록한다. USB HS와 PCIe0이 `vreg_l5b_0p88`을 공유하므로 관측 트래픽을 드물게 유지한다.
- **판정**:
  - A 정체가 (a)를 지지하는 조건: `irq`가 더 늘지 않고 `tx_outstanding`이 크며 `flow_blocked=1`, `ring tx_cpl w==r`, `empty_irq_passes`가 증가했다.
  - (b) 대기 초과: `ring tx_cpl w>r`이고 `marker_giveups`가 증가했다.
  - 다른 원인: 정체 중에도 `irq`가 늘거나 링이 비고 `tx_outstanding=0`이면 이 메커니즘이 아니다. 펌웨어, 무선 구간 또는 AP를 다시 봐야 한다.
  - B의 `recheck_hits`나 `poll_hits`가 0보다 크면 실기에서도 놓친 완료를 수정본이 회수했다는 직접 증거다.
- **중지 조건**:
  - 단말 dmesg에 BUG, WARNING, Oops 또는 hung task가 생기면 중지한다.
  - USB 관측 경로가 응답하지 않으면 독립성이 깨졌으므로 해당 실행을 중지한다.
  - 유휴 10초 동안 `irq`와 `bell_arms`가 그대로인데 `poll_passes`가 늘면 즉시 중지한다. 무한 타이머 결함이다.
  - B에서 첫 정체가 나오면 기록한 뒤 해당 비교군을 중지한다.
  - SSH와 USB가 모두 끊기면 계약의 복구 경로로 넘어간다.
  - 기존 온도와 배터리 한도, 실행 횟수 상한을 유지한다.

## 증명되지 않은 것

- 실제 단말의 정체가 (a)나 (b)라는 점은 증명되지 않았다. VM은 이 메커니즘이 있으면 같은 증상이 난다는 점과 수정이 그 경우를 회복한다는 점만 보인다. 펌웨어가 완료를 만들지 않거나, PCIe 링크, ASPM 또는 L5 전원 공유에 문제가 있으면 이 수정은 효과가 없다.
- `markerlate`처럼 768ms보다 늦는 마커는 수정본에서도 정체한다. 출하 코드의 `seq_ring[].waiting`은 대기가 만료된 뒤에도 해제되지 않는다. 같은 링의 다음 마커 대기에는 1ms 재시도가 없다. 수정본의 폴링 창 안에서는 다시 읽지만, 이 잠재 문제는 고치지 않았다.
- 칩 TCM 인덱스만 시험했다. 호스트 DMA 인덱스(2바이트와 4바이트)와 실제 단말이 협상한 인덱스 방식은 이번에 확인하지 않았다. 실기는 MSI이므로 INTx 결과는 보조 자료다.
- TCG 타이밍이라 jiffy 단위의 실제 간격과 CPU 비용은 실기와 다르다. 연속 트래픽 중 12ms마다 처리하는 비용은 실기에서 측정되지 않았다.
- 성능 트리 빌드에는 donor-build의 cfg80211, brcmutil, rfkill 내보내기 목록을 사용했다. 실기에서 함께 적재되는 모듈이 같은 바이트인지는 실행 준비 단계에서 다시 확인해야 한다.
- 이 변경에는 아직 독립 검토가 없다.

## 12월 18일 재확인과 권고

호스트와 ARM64 VM에서만 진행했다. 단말 동작은 없다.

**같은 수정 모듈에서 재확인만 끄고 켠 비교.** 수정 모듈 `a5528bd7…`을 `completion_stats=1`로 올리고 `completion_recheck=0/1`만 바꿔 같은 고장 행렬을 돌렸다([compare.py](../../workspace/public/src/mainline/s22plus_wifi_completion_h0/compare.py)). 값은 IDLE1 대비 FINAL의 `[poll_hits, recheck_hits, marker_giveups]`, netif가 멈춘 표본 수(최대 24), 보낸 프레임 수다.

| 경우 | 재확인 꺼짐 (INTx / MSI) | 재확인 켜짐 (INTx / MSI) |
|---|---|---|
| bell (인터럽트가 인덱스보다 먼저) | 정체 24 / 24 | 회복, 정지 표본 0 / 0 (poll 적중 1 / 2) |
| index (인덱스 지연) | 정체 24 / 24 | 회복, 정지 표본 1 / 1 (poll 적중 1 / 1) |
| quick (빈 인터럽트 직후 공개) | 정체 24 / 24 | 회복, 정지 표본 2 / 1 (recheck 적중 1 / 1) |
| marker (60ms) | 출하 마커 대기로 회복, 정지 표본 1 / 1 | 동일 1 / 1 |
| markerlate (1000ms) | 정체 24 / 24 (마커 포기 1) | 정체 24 / 24 (수정 범위 밖) |
| none (대조) | 정상, 정지 표본 0 / 0 | 정상 0 / 0 |

재확인 경로가 세 고장 경우를 모두 회복하고, 대조와 마커 경우는 바꾸지 않는다. 1000ms 마커 지연은 여전히 범위 밖이다.

**watchdog_owner 시제품은 적용하지 않는다.** 12월 17일 미완성 SESSION 시제품(watchdog_owner.py 변경 포함)은 존재하지 않는 M4 등록에 기대고, 패널 슬롯을 건너뛰며, 워치독 해제를 TX 증거에 묶는다. 그래서 [비활성 패치](../../docs/archive/reports/S22PLUS_WIFI_RECHECK_SESSION_PROTOTYPE_2026-12-17.patch)로만 보존했다(00bb3a1d34). 새 테스트는 Wi-Fi 시간 초과가 해제를 막거나 재진입을 허용하지 않고, TX 결과가 해제를 대신하거나 제어 프레임을 추가하지 못함을 확인한다.

**권고.** 별도 실기 A/B 대신 수정 모듈(재확인 기본 켜짐)을 base v2 L0 이미지에 넣는다. L0에는 이미 1분 주기 HTTP·SSH·USB 탐침이 있으므로, 같은 실행이 정체 재발 여부를 기록한다. SK02 2차 12시간 동안 정체는 한 번도 없었으므로, 정체는 부하가 몰릴 때의 현상으로 보는 것이 맞다. 부하 시험은 L0 이후 HoneyDispatch 부하 단계에서 확인한다.
