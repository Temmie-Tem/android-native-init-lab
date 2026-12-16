# SK02 execution review corrections · FYG8 · 17 December 2026

H0 only. Confirmation base `59cae7a9c3cdc0dd2e52e75d6ac2f15807815fc2`. The held diff was `281f938ccdf494a8d71c4c5186b00039a0550def494c2af4fd1ab7746c48df26`.
The previous AP, delivery and v185 proposals remain at their original paths. The v185 terminal verdict covers the previous pins. The shared pins changed for the task controller, registry and catalog. Both worker pins are unchanged and the live selector remains v184. No device action or grant.

## Three counterexamples

1. [Readiness and preflight](../../workspace/public/src/scripts/revalidation/s22plus_mainline_task_v1.py#L276-L280) both require the shared LOW and temperature checks and impose the same SK02-only [0, 45) °C range. The [fixture](../../tests/test_s22plus_v2_soak12h_hold.py#L45-L110) ran the production Python functions on the host and under ARM64 CPython with simulated Android readings. Same-boot 44.9 °C readiness followed by 45.0 °C failed before completion. SK02 accepted 0 and 44.9 °C. LINK_02 still accepted 45.0 and rejected 45.1 °C.
2. The [feed check](../../workspace/public/src/platform/soak12h/board_live.inc#L180-L211) checks the guardian and fresh BOOTTIME at each KEEPALIVE. The coordinator processes pending sensor, lease, host and completion stops first. The [ARM64 loop fixture](../../tests/s22plus_v2_soak12h_interlocks.c#L64-L123) counted zero feeds at 170,000 ms with last WLAN at 79,990 and previous kick at 165,000 ms. It also rejected equality at both silence limits and a radio read crossing the deadline. Fresh WLAN at 140,000 ms allowed exactly one feed.
3. PID 1 retains [a pidfd for the original guardian](../../workspace/public/src/platform/soak12h/board_guard.inc#L17-L35) across the coordinator fork. The guardian flags its return before attempting Download. Exit, poll failure or return in progress stops feeds and precludes intentional disarm. The coordinator parks with the watchdog descriptor open for the bite. The [VM fault](../../workspace/public/src/platform/soak12h/station_faults.py#L30-L55) exited the guardian after promotion and channel close, bypassing the flag. PID 1 still saw armed=1 and the last ping unchanged at 65,036 ms after two missed intervals. Real bites, Download and subsequent Android health remain unproved.

## Requalification

Private base `workspace/private/outputs/s22plus-v2-soak12h-board-20261217/`. The kernel, DTB and station transport match the previous build. The init and initramfs changed. Two static AArch64 builds matched. Both BOOT packages matched with one `boot.img.lz4` member. All 99 RAM entries, 20 loader cases, 1,051 copy cases and three exception levels passed. The existing isolated Odin harness accepted the exact AP with empty device and sysfs views.

- `pkg-hold1/package/pack-a/odin4/AP.tar.md5` SHA-256 `e382419af25c2b7a5621c8dd4a2daba52aed417a19202385a922acf44e77e652`.
- `sealed-r2/delivery.json` SHA-256 `67dd6d4f5330a4c64302017d1edc106c6ff8b465b591a3c43a8191e8e080183b`. Seven real LINK_02 health captures, rollback identity and recovery evidence revalidated offline.
- `trial-czxtczqy` covered 43,200 modeled seconds in 720.176 s. Authenticated replay confirmed 1,441 samples, 45 wraps, 721 HTTP/SSH pairs and 145 pulls. One promotion and clean disarm.
- `trial-_aee_xju` covered 1,805.085 real seconds, 61 samples, 31 probe pairs and seven pulls. The short control has no 12-hour verdict.
- Guardian exit `trial-u_kxw0tk`, coordinator freeze `trial-6razo9vq`, battery `trial-tn3kiq2b`, CPU `trial-5v5n7n11`, expired lease `trial-1kbx6f1l`, WLAN loss `trial-drhikovk`, both lost `trial-p8dwqjxw` and DHCP renewal `trial-c5td5xdn` passed. The RAM admission tests each rejected 21 cases and promoted once.
- All 302 offline tests passed (56 soak, 105 autonomous, 113 terminal and 28 LINK_02), with raw logs in `hold-tests-SBHOXpgd/`. Fresh proposal directory `workspace/private/outputs/s22plus-v2-soak12h-review-main-v186-20261217/`. Confirmation of the three corrections and refreshed pins remains pending.
