# SK02 contact expiry and feed ordering · FYG8 · 17 December 2026

H0 response to review round three against `b61a01f79c737326a2c798d1a36f701003e5aaf1`. The held diff was `facb57d3f4b292abd7b9a25494c80f8db95d12b9e37cbf30628694a33c738ad9`. No device action, contract edit, grant, activation or change to the original return owner.

## One pass over the guest stop and feed decisions

1. **Late contact and slow reply.** The [single writer](../../workspace/public/src/platform/soak12h/radio_wire.inc#L15-L49) tests both old timestamps at receipt and after sending. Equality at 90,000 ms WLAN or 330,000 ms USB expires the path. A missed deadline latches the shared stop even if traffic resumes. Only successful replies can advance a timestamp, using receipt time. The initial USB permit seeds both clocks once.
2. **Duplicate, stale or replayed request.** The [station host](../../workspace/public/src/platform/soak12h/probe.py#L122-L138) and [guest](../../workspace/public/src/platform/soak12h/build_board.py#L68-L104) bind the scheduled second to the request MAC. After A, sign the original 43-byte token followed by a big-endian 32-bit due time. The guest derives the slot from its own BOOTTIME. A new slot invalidates a captured request. Within the slot, require the current cursor, expected head and first 30 seconds. Credit H in order once, and credit the scheduled U once after H. The 128-bit challenge, reply format, traffic schedule and standalone VM protocol stay unchanged.
3. **Completion crossing a tick or path failure.** Use the head actually sent and require the same head after transmission. Only the final scheduled U after its H can set done. An authenticated W or failure U signals path loss and can still return evidence. This covers SSH failing after a successful final H. Failure U uses `!` before the tag and sets bit 31 in the authenticated due time. Changing the delimiter invalidates the tag.
4. **Replacing expired safety data.** [Battery publication](../../workspace/public/src/platform/soak12h/board_live.inc#L40-L52) checks the previous 65 s limit. [CPU acquisition](../../workspace/public/src/platform/soak12h/board_live.inc#L296-L320) rechecks the old 750 ms bound after reads and preserves acquisition time. [DHCP and radio](../../workspace/public/src/platform/soak12h/board_live.inc#L106-L168) reject a renewal first observed after expiry and stale or regressing link observations. Recheck the radio deadline at the watchdog decision.
5. **Clock and tick ordering.** [Final checks](../../workspace/public/src/platform/soak12h/board_live.inc#L180-L248) sample time after asynchronous timestamps, reject future or expired inputs, and recheck safety immediately before opening the watchdog, feeding or disabling it. Promotion publishes the same checked start time. [Only the clock fixture](../../workspace/public/src/platform/soak12h/station_model.py#L14-L54) shares the modeled supervisor tick with the wire and battery producers. The guardian keeps an independent clock.

The [armed stop](../../workspace/public/src/platform/soak12h/board_live.inc#L171-L178) parks with the descriptor open and signals the guardian. Only full healthy completion can disable, verify and close. The [return budget](../../workspace/public/src/mainline/s22plus_root_handoff_h0/m4_collect.py#L29-L37) is unchanged. The late-reset case takes 45,547 s including the 32 s bite, leaving 893 s for departure after reserving 60 s of the 46,500 s grant.

## ARM64 evidence

The [fixture](../../tests/s22plus_v2_soak12h_interlocks.c#L159-L265) uses the rendered endpoint, STA1 MAC and coordinator through cleanup. Both signed requests left the old timestamp intact, stopped the guest and kept it armed with zero watchdog writes, ioctls, closes and pings.

| Path | Previous contact | Deadline | Arrival | Last feed | Tick |
| --- | ---: | ---: | ---: | ---: | ---: |
| WLAN | 79,990 | 169,990 | 169,995 | 165,000 | 170,000 |
| USB | 80,050 | 410,050 | 410,055 | 405,100 | 410,100 |

All times are BOOTTIME milliseconds. The USB case grants a fresh H at 409,995 ms. Controls cover equality, timely receipt followed by a late send, replay in the same and later slots, stale cursor, diagnostic pulls, clock failure or reversal, CPU expiry while acquiring data, healthy feed and verified disarm.

Private evidence under `workspace/private/outputs/s22plus-v2-soak12h-board-20261217/` uses the matched `r4` builds. An intermediate WLAN fault trial `trial-ihv18bw5` mixed the updated host with the earlier `vm-hold3` endpoint. That guest rejected the new diagnostic MAC and the path classification failed. All intermediate `hold3` builds and trials are excluded from the seal.

The matched `pkg-r4` package passed 20 loader cases, 1,051 copy cases and three ARM64 entry levels. Both AP builds matched SHA-256 `91f3fd4ab5266e9103fbd8c6658964d1c276b0efd54ce63e1a3447571d02001d`. The isolated parser returned `ODIN_ACCEPTED_AP_NO_DEVICE`.

* `producer-boundaries-r4-aO1hibBX` ran the battery, DHCP and radio producers in ARM64 user emulation with fixture I/O. The old deadlines admitted publication 1 ms before expiry and rejected equality. A regressing radio timestamp was refused.
* `standalone-r4-NyaIJgvx` records nine independent ARM64 VM controls and decoder replays. WLAN loss yielded link, DHCP, rekey and firmware hints in their corresponding cases. Both-lost, thermal and reset classifications matched. USB fallback returned evidence. A stale ring was rejected for time or sequence reversal.
* Station WLAN loss `trial-lo9_f1aj` returned the USB diagnostic and both-lost `trial-tnqpdipe` exhausted the local silence limit. Both reached guardian return armed. Guardian exit `trial-mjuy_3n7` preserved the last ping and armed state. Battery `trial-1dr_xln9` also returned armed.
* CPU `trial-bsi5k6tf`, lease stop `trial-_u9q1p7g` and coordinator freeze `trial-3kinko3g` all reached guardian return armed. The timely renewal in `trial-l99mv0h6` advanced the lease once and allowed normal completion.
* Station `trial-b9k_7_sr` completed 43,200 modeled seconds in 720.174 s with 1,441 samples, 721 HTTP/SSH pairs, 145 USB pulls, 45 ring wraps and 8,640 kicks at the final sample. The VM reported `HEALTHY_12H` and returned disarmed.
* Station `trial-5muy3v4u` covered 1,805.095 real seconds, 61 samples, 31 HTTP/SSH pairs and seven USB pulls. Both station runs promoted once, disarmed and returned. Seal replay verified the authenticated traces and the retained RAM-guardian witnesses.

## Delivery and review

The new `sealed-r4/delivery.json` SHA-256 is `e1103953007911b17a28eaca837a66dd1aea4a87a6ae2e5078ff58b95a78ee69`. Earlier seals are preserved. All 303 tests passed, comprising 57 soak, 105 autonomous, 113 terminal and 28 LINK_02 tests in `r4-tests-6NzyyeDO/`. Python compilation, ARM64 binary checks, V1 inventory and repository boundary checks passed.

The proposals under `workspace/private/outputs/s22plus-v2-soak12h-review-main-v188-20261217/` cover the new host and delivery bytes. The live selector remains v184. The previous v187 verdict covers only its original pins. Independent confirmation, current D0 and the operator's grant remain outstanding. The VMs cannot prove handset timing, real Gunyah behavior, Download, original BOOT restoration or Android health. The last userspace check and kernel ioctl are separate operations.
