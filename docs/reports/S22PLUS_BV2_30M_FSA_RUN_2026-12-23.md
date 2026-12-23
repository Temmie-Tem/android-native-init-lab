# S22+ FYG8 BV2-30M early ACM run under revision 170 — closed healthy (2026-12-23)

This run used the revision 170 FSA-diagnostic successor of option B
(seal `de62bca0…`, AP `e5b6ac68…`). The task owner is
`workspace/private/outputs/s22plus-bv2-early-fsa-attended-h0-20261221-1`.
It follows the revision 169 attempt in
`S22PLUS_BV2_30M_EARLY_ACM_FAILURE_H0_2026-12-21.md`. That attempt returned
to Download about 30 s after transfer.

| Item | Value |
|---|---|
| Task | `58c07393…c273` (terminal v200, LAN index bound at D0) |
| D0 ready | `ready-2a1f777463894db0a003ed41b104c9ea`, 2026-12-23 03:24:10 KST |
| Dispatch | ~03:27 KST, runner pid 1644169, exit at 04:00:45 KST |
| Verdict | `HEALTHY_30M`, `AUTHENTICATED_BV21_TRACE` |
| Samples | 61 (1,800 s service window) |
| Terminal | `ANDROID_CLOSED_HEALTHY`, recovered, 0 device actions by closure |
| closed.json | sha256 `44ef73668efed079ffe227a67c11f66a88c7e10499964d9ec20e9485f7670969` |
| mainline-evidence.json | sha256 `ee37dc43f901871e19fdbebd02fc7d965127df6f9539fa279fb6ea9ecfefb103` |

Across the run there were 359 watchdog keepalives, no fallback and no reset.
H, S and U all stayed at 0 transient failures. The run reverted to Android
through the registered `recover-android` and `recovery-health` steps.

## Early ACM console

The capture was `station/acm/printk-20261222T182806.729525Z.log`. It holds
15,587 bytes, has sha256 `77af7e9a…`, and had one open, no disconnects and
status `DATA`. It is `diagnostic_only`. The boot replay still overflowed the
kfifo (`[missed 29848 bytes]`). The early notes now arrive after that
overflow, so none of them are lost:

```
[    4.821048] BV2 pid=1 guardian=1
[    4.822055] BV2 pid=122 observer=1
[   15.049836] BV2 pid=1 guardian-observer=1
[   15.049976] BV2 pid=1 fsa-mask=7
[   15.050067] BV2 pid=1 mux-decision=3
[   15.050155] BV2 pid=1 old-veto=1
[   41.951058] BV2 pid=122 usb-peer=1
[   60.323586] BV2 pid=1 service=1
[ 1869.203229] BV2 pid=1 status=0
```

- `fsa-mask=7`: all three diagnostic FSA4480 reads failed on the handset.
  This matches the `0xff / 3` signature of the earlier healthy runs.
- `old-veto=1`: the revision 169 aggregate check would have refused this
  boot. This confirms on the handset the offline diagnosis of the
  2026-12-21 Download return.
- `mux-decision=3`: this is `WRITE_USB` (`acm_early/diagnostic.inc`
  `enum early_decision`). The fresh boot found CONTROL1 OPEN and performed
  its single gated COM_USB write.
- The guardian and observer notes at 4.8 s are visible. In the revision
  168 late-bind console they were lost. That was the goal of option B.

## Next

Revision 171 (L3 charge cap) is merged as a proposal (`cbc0ac6f7b`, patch
sha256 `a7b6d2e2…`) and awaits operator application.
