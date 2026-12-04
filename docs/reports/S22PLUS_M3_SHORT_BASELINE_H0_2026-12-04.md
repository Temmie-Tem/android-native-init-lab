# S22+ short USB service measurement preparation, December 4

The previous handset run closed all six milestones through installed-service reconnect and returned to healthy original Android.
The next handset question is whether the same installed Debian can answer an authenticated USB SSH challenge during idle,
bounded CPU work and cooldown while all 17 CPU/cluster temperature observations remain within the M3 limits.

In the final normal ARM64 QEMU boot the installed Debian SysVinit and OpenSSH served all three fresh challenges.
The signed record contains 36 measurements of three cpufreq domains and 17 modeled temperature zones.
The worker accumulated 2.378297 CPU seconds. Its CPU time rose from 0.212373 to 0.408796 seconds across the
load challenge. The worker exited before cooldown, cleanup completed, and the modeled final storage gate recorded
zero admitted writes. Reopening the original captures reproduced the live result and the early return digest.
QEMU reported the reset after the authenticated return exchange. The QEMU NICs, storage and sensor values are modeled.
Handset temperature, frequency trajectory and M3 recovery remain to be measured.

| ARM64 comparison | Observed result |
| --- | --- |
| Zone increased 3.1°C above its idle reference during load | Thermal stop at measurement 17, no cooldown SSH |
| One named sensor disappeared or collection stalled | Distinct SENSOR and TIMING results, no cooldown SSH |
| A last idle temperature exceeded 38°C | WARM result before the worker started |
| SSH host key mismatched or a virtual TCP connection timed out | Signed SSH failure and original-stream return |
| The guest could not admit the installed root | Signed admission failure, zero SSH offers and zero samples |

The exact boot-only AP is `acb934594e868318e42e44cbf443e00b69c27ceec88524fcd8387fe58d4807ef`.
Its 91 archive members were compared with the retained images. Against M2 the only additional member was the
load worker. The qualified SMP kernel, device tree, installed init and UFS module matched the delivered M2 bytes.
Independent packaging produced identical APs. The loader passed the ARM64 placement and exception-level checks,
and the isolated Odin parser accepted the delivered path with USB hidden. A separate review verified the exact
candidate, collector, goal and original-owner recovery. The stable terminal selector is v103.

Private qualification inputs and results are under `workspace/private/outputs/s22plus-m3-baseline-h0-20261204/`.
Full guest captures are under the M3 analysis worktree's `workspace/private/m2-out/` in `signed4`,
`signed-timeout` and `signed5`. The interrupted `signed3` runs produced no terminal result. The handset owner
was prepared separately under `s22plus-m3-baseline-h0-20261204-1`.

[Scope, stop conditions and recovery limits](../operations/S22PLUS_MAINLINE_M3_SHORT_BASELINE_V1.md)
