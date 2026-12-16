# SK02 watchdog stop and return · FYG8 · 17 December 2026

H0 confirmation of the remaining class-2 finding against `e0f8114be4e046b57de4fe88fe7b834e2f539311`. The held review diff was `f0eb82d107442fd796af1d280722023f55f9c92de759bb3d4b15f9a5c961314d`. No device action, approval or activation.

## Descriptor lifetime

The previous fixture missed the cleanup ping. In the packaged kernel, `drivers/watchdog/watchdog_dev.c:710–726` pings on a nonempty write, including magic close. A plain close or process exit with an active watchdog can also ping at lines 948–964. The packaged module matches the retained `gunyah_wdt.ko` byte for byte. Its stop and ping operations are separate (`gunyah_wdt.c:92–99,143–147`).

* [On stop](../../workspace/public/src/platform/soak12h/board_live.inc#L162-L169), the coordinator signals the guardian through shared RAM and parks with the descriptor open. No watchdog write, ioctl, close or process exit follows that decision. [The guardian](../../workspace/public/src/platform/soak12h/board_guard.inc#L60-L71) observes the stop in its bounded loop and takes the existing Download path. If the guardian is gone the last successful feed still bounds the 32 s bite. [Meter failures](../../workspace/public/src/platform/soak12h/meter.c#L121-L170) also report a stop instead of aborting the descriptor owner.
* [On full completion](../../workspace/public/src/platform/soak12h/board_live.inc#L217-L232), recheck guardian, time, coverage and safety. Issue only WDIOC_SETOPTIONS with WDIOS_DISABLECARD. The kernel calls watchdog_stop, clears active on success and allows release without another ping (lines 292–317, 781–793, 955–964). Verify disabled status before closing. If disable or verification fails, retain the descriptor and request return. Actual disarm is uncertain on that failure path.
* The [ARM64 fixture](../../tests/s22plus_v2_soak12h_interlocks.c#L19-L88) counts descriptor writes, ioctls, active releases and implicit pings. The [runner](../../tests/test_s22plus_v2_soak12h_hold.py#L113-L131) replaces one sleep and runs the production cleanup. Magic write plus successful close and plain active close each produced one modeled ping. WLAN at 79,990 ms, previous kick at 165,000 and tick at 170,000 produced zero writes, ioctls, closes and pings. A healthy close used one disable, one disabled check and one close with zero pings. Failed disable or status produced no close.
* [Timing](../../workspace/public/src/mainline/s22plus_root_handoff_h0/m4_collect.py#L29-L37) stays 240 + 120 + 43,425 + 32 + 120 + 825 + 105 + 680 = 45,547 s. No feed extends the original deadline. At 46,500 s the 60 s reserve leaves 893 s for departure. The last allowed instant passed and one nanosecond later failed.

## Requalification

Private base `workspace/private/outputs/s22plus-v2-soak12h-board-20261217/`. The two init and AP builds matched. Kernel, DTB and transport are unchanged. All 99 RAM members, 20 loader cases, 1,051 copy cases and three entry levels passed. Isolated Odin accepted the exact AP. Real Gunyah, Download and Android return were not exercised.

- `pkg-hold2/package/pack-a/odin4/AP.tar.md5` SHA-256 `b9b203c463e945642f949300de7b7cc15f682659d3e4ef9b206c1446c59e10ad`.
- `sealed-r3/delivery.json` SHA-256 `4c3eb0a34b0729f435377f138baf66114e089909106e57ab91d4b82495184a33`. Original deliveries remain in place.
- `trial-wklpsg9s` modeled 43,200 s in 720.172 s, 1,441 samples, 721 HTTP/SSH pairs, 145 pulls, 45 wraps, one promotion and clean disarm. `trial-mka28_u5` covered 1,805.088 real seconds, 61 samples, 31 pairs and seven pulls.
- WLAN loss `trial-mg9yx7v0`, both lost `trial-a0yvradv`, battery `trial-roo_w3xi`, CPU `trial-cqifngvt`, lease expiry `trial-d7mhad5r` and coordinator freeze `trial-8l8pgd60` all reached guardian return with armed=1. Guardian exit `trial-v11gk7lf` preserved the last ping and armed state. DHCP renewal `trial-5wz6d44u` passed.
- All 302 offline tests passed (56 soak, 105 autonomous, 113 terminal and 28 LINK_02). Logs are under `hold2-tests-wpKGvDdQ/`. Fresh inputs are in `workspace/private/outputs/s22plus-v2-soak12h-review-main-v187-20261217/`. Both inventories require confirmation on the new registry and catalog bytes. The worker and live v184 selector remain unchanged.
