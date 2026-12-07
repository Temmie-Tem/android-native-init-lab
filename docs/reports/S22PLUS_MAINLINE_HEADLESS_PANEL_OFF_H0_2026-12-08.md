# S22+ 리셋 없는 DSI0 소등: 자동 새로고침 배출 뒤 4패킷 전송 (12월 8일)

계약 revision 134 범위에서 후보 AP `85ff3382…`(r4)를 한 번 부팅했다. 모듈 판정은 `DONE`이다. 상속된 INTF1 자동 새로고침을 벤더 sequence 1 방식으로 멈추고 배출한 뒤 FYG8 소등 패킷 4개를 보냈다. 두 번의 서비스 관측(HTTP 200·65바이트, 고정 키 SSH)과 보호 저장소 쓰기 0을 확인했고, Download를 거쳐 원본 Android로 복귀했다(`ANDROID_CLOSED_HEALTHY`). [작업 종료 기록](../../workspace/private/outputs/s22plus-oled-off-attended-h0-20261208-2/task-1/closed.json)

| 관측 | 배출 전 | 배출 후 |
| --- | --- | --- |
| INTF1 TEAR_SYNC_CONFIG_VSYNC | `0x00180044` | `0x00080044` (외부 TE 연결 bit 20만 지움, 되읽기 일치) |
| INTF1 TEAR_AUTOREFRESH_CONFIG | `0x80000002` | `0x00000002` (enable bit 31만 지움, 되읽기 일치) |
| 배출 대기 | — | 1회 폴, 2.58 ms. 쓰기 줄 2340 = 패널 높이 |
| FRAME_COUNT / TEAR_LINE (50 ms 창) | 4545 → 4548 / 2340 | 4548 / 2340 고정 |
| DSI STATUS | `0x5` (명령 엔진·MDP 바쁨) | `0x0` |
| DSI FIFO_STATUS | `0x1310` | `0x11111010` (모든 레인 비어 있음) |
| DSI LANE_STATUS | `0x1f00` | `0x1f1f` |
| 경로 CTL0 STATUS | `1` | `1` (유휴. bit 0 = 유휴 해석과 일치) |
| DSI0 `0x05c` [31:16] | — | 2340 |
| 패킷 1–4 | — | 각 약 6 µs에 DMA 완료, 오류 0 |

패널이 실제로 꺼졌는지는 운영자가 관찰하지 못해 확인되지 않았다. 레지스터 기록은 패킷 4개가 링크로 전송되었음을 보여 줄 뿐, 패널이 명령을 받아들였다는 증거는 아니다. 시각 확인은 다음 디스플레이 시험에서 함께 하기로 했다.
