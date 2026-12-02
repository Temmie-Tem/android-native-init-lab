# S22+ mainline SMP host qualification

The [base-v1 handset run](S22PLUS_MAINLINE_BASE_V1_2026-12-03.md) completed
with one CPU. The [SMP child](../operations/S22PLUS_MAINLINE_SMP_V1.md)
removes the `maxcpus=1` limit. Two authenticated samples establish which CPUs
are online before the UFS permit. A full pass also requires the installed
PID 1, USB and LAN SSH, the final write-gate observation and original Android
return on that boot.

## Host evidence

The retained image record has SHA-256
`60a34b2b33ffb6e311d5d5b9c8f4159342a4fe3a1cf45977afb27dd302c31d0a`.
The package has AP SHA-256
`2e76657f19bcaeca1275f75c27b06740d305823eea1925348a4503c10e3a9c87`.
The static, package and offline Odin receipts and both packaged AP and boot
copies were rechecked against the retained bytes.

| Retained QEMU comparison | CPU result |
| --- | --- |
| 1 vCPU and 4 vCPUs | `PARTIAL_MASK` in each case |
| 8 vCPUs, normal, Wi-Fi failure and withheld return | `STABLE_EIGHT` in all three cases |

A partial or changed mask can close as an expected negative only with the
SMP owner's sealed pre-permit evidence, a single matching journal stop,
original-A recovery and fresh rooted health. That closure leaves SMP as the
next topic. Dispatch records identify the recovery path without attributing
the Download trigger.

Two host regressions reproduced the round-eight review findings. A base-v1
owner with an SMP status and no stop passed classification. Replacing a
terminal boolean with the corresponding integer also passed in both the
sealed and projected terminal forms. The closure now checks the SMP owner for
either negative and the classifier compares canonical JSON. Both regressions
and the genuine recovery fixtures passed after the fix and independent
confirmation.

The handset CPU masks, cpufreq and TSENS observations are pending. An early
secondary-CPU stall can occur before the timed return arms. The physical
trial requires attendance and usable Download recovery.
