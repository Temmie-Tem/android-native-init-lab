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
The subsequent handset run is recorded below.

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


## December 4 handset result

The S22+ completed `PASS_M3_SHORT_BASELINE` with WLAN disabled. Both pre-permit witnesses recorded eight
online CPUs. All three authenticated USB sessions returned the installed-root identity on the same boot.
The table gives the maximum across 17 named zones and the observed frequency ranges from the 12 one-second
samples in each phase. SSH open and close times use guest BOOTTIME.

| Phase | SSH window (s) | Peak (°C) | Policy 0 (MHz) | Policy 4 (MHz) | Policy 7 (MHz) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Idle | 72.674–75.103 | 39.0 | 307.2–1267.2 | 633.6–1651.2 | 806.4–2841.6 |
| Load | 84.673–87.170 | 36.2 | 307.2–1171.2 | 633.6 | 806.4 |
| Cooldown | 96.673–99.116 | 36.6 | 307.2–1363.2 | 633.6 | 806.4–2169.6 |

The highest temperatures in the last two idle sets were 35.9°C and 35.5°C. Relative to its own final
idle reading, the largest rise for any zone was 1.0°C during load and 1.1°C during cooldown.
The longest interval between completed sensor sets was 1.005 s. Worker CPU time rose from 0.200585 to
0.799929 s across the load SSH slot and totaled 2.398285 s. The owner reaped the worker at 95.663 s,
before the cooldown slot. All service children exited. The signed final gate recorded zero admitted writes.

The original owner completed the authenticated early return and transferred original A once, with one candidate
transfer in total. The canonical timeline records original-A transfer completion at 159.579 s after grant and
fresh rooted Android health at 213.846 s. The closed record is `ANDROID_CLOSED_HEALTHY`, SHA-256
`c4d8773c9cf4c59110a8b067012e281a9aab3afa3476607dda4abc01dd43f33b`. Its signed captures, source snapshot
and timeline are under `workspace/private/outputs/s22plus-m3-baseline-h0-20261204-1/task-1/`.
The initial read-only readiness attempt captured the ADB daemon startup notice on stderr. The subsequent
read-only attempt passed before any Android departure. The single attended operation is consumed.
