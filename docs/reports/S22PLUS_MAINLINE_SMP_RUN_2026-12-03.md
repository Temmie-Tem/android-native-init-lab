# Eight CPUs on the S22+ mainline installed Debian boot

The operator-owned SM-S906N / g0q / FYG8 passed `PASS_KERNEL_SMP_V1` on
December 3. The [qualified SMP image](S22PLUS_MAINLINE_SMP_H0_2026-12-03.md)
removed the station kernel's single-CPU cap. Both authenticated reports from
the same boot listed CPU 0 through 7, with mask `0xff` and count 8. The
second sample arrived at guest uptime 62.454 s.

The guest reported three frequency domains using `qcom-cpufreq-hw`.
At the late sample, CPUs 0–3 reported 307.2 MHz, CPUs 4–6 reported
1209.6 MHz, and CPU 7 reported 806.4 MHz. All 17 named TSENS readings
succeeded and ranged from 34.0 to 36.9 °C. These are single-sample readings.
Sustained thermal behavior and idle-state recovery remain open.

The installed read-only UFS root ran Debian init as host PID 1. The gateway
replied over Wi-Fi and both USB NCM and LAN SSH authenticated on that boot.
The final signed gate sample counted 8,820 admitted SCSI commands, zero
completed writes and seven refused device-management queries. The guest
sent the final record at uptime 82.203 s and took the authenticated early
Download return.

| Time after grant | Recorded event |
| ---: | --- |
| 25.52 s | Candidate transfer complete |
| 128.35 s | Evidence step complete |
| 137.12 s | Original Android transfer complete |
| 192.10 s | Final rooted Android health verified |

The original owner transferred the candidate and original A once each. All
seven final health captures were checked, and the session closed
`ANDROID_CLOSED_HEALTHY`. Reopening the closure against its raw evidence
classified the SMP goal as proved. The one-operation grant is consumed.
The canonical private closure SHA-256 is
`3426073d95f9df9a7fdacc32b68022ad12a3e1228704dc67ce784c831bc87381`.
