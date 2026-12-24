# S20+ first runs under the lean contract, 23 December 2026

The operator applied revision 173 (`d538db57f9`) and saved a 24-hour attended
grant. Times are KST. Evidence is private under `workspace/private/runs/s20plus-lean/`.

## Start 1: stopped on the host

`98c3cefa…`, 06:54:16 to 06:56:06. Nothing was sent. The runner launched adb
through a held descriptor that the child process did not inherit, so the
reboot command never started. Android stayed up and closed healthy. Fixed in
`1a64c26df9`, with tests that start real processes.

## Run 2: OPP, one gated mux write and the timed return

`6bc58d3a…`, AP `d124a7ec…`, [design and VM results](S20PLUS_G986N_USB_MUX_H0_2026-12-23.md#timed-return-to-download--23-december-2026).

| Time | Observation |
| --- | --- |
| 06:57:39 | Candidate transfer complete, USB gone |
| 06:57:39 to 07:00:48 | No USB event of any kind on this connector in the host kernel log |
| 07:00:48 | Samsung Download, 189 s after the transfer. No key cue had been given |
| 07:01:01 | Original BOOT transfer complete |
| 07:04:01 | The health check timed out |
| 07:05:10 | `recover()` closed `ANDROID_CLOSED_HEALTHY` |

**Measured.** The phone reached Download by itself in host terms: the runner
sent nothing and showed no cue. The time fits 150 s of kernel uptime plus the
boot and reset paths. **Inferred.** PID 1 and its timer were alive at 150 s
and IYC2 accepted the Download reason. No earlier S20+ candidate returned
this way. The runner recorded `return_by: unknown` because it cannot see the
keys. **Operator confirmation afterwards:** nobody touched the S20+ during the
run.

**Open.** USB never enumerated with OPP and the mux code combined. The RAM
record was gone on the first Android boot (`no_record`), so this run does not
say whether SE0 registered, what CONTROL1 held or whether the write happened.

**The timeout was ours.** The retained BOOT check pinned block number 259:7.
On this boot the same partition was 259:26. Name, partition number, size and
content were right: the decoded BOOT hash equals the original
(`d67d0af2…`). The check now reads the number on each boot (`c2b9db3b89`).

## Run 3: the return time names the refused check

`504124a6…`, AP `c9e8281e…`, 14:51:22 to 14:59:20. `ANDROID_CLOSED_HEALTHY`.
Transfer 14:51:52.7, Download 14:58:14. `(381.4 - 189) / 6 = 32.1`, so slot 32:
the mux check read a nonzero CC_STATUS1 and sent no write. SE0, the adapter,
the chip ID, BC_STATUS and CC_STATUS0 had therefore all passed.

**Measured afterwards in stock Android**, same port and cable, USB working:
BC `0x81`, CC_STATUS0 `0xb1`, CC_STATUS1 `0x09` (VSAFE0V and Altmode). The
refusal was ours, on flags that are normal here. `a7506b7773` allows those two
bits, still refuses shorts, VCONN, attach and water faults, and only records
the read-to-clear interrupt bytes. An independent API review returned GO.
The Samsung boot logo stayed lit throughout (operator). No key was pressed.

## Run 4: USB on mainline without a replug

`987e2586…`, AP `940c2d63…`, 15:32:55 to 15:39:53. `ANDROID_CLOSED_HEALTHY`.

| Host time | Observation |
| --- | --- |
| 15:33:32 | Candidate transfer complete |
| 15:34:11 | High-speed device `1d6b:0104`, "S20+ y2q mainline witness", `cdc_acm` |
| 15:34:12 | Witness line with this image's nonce |
| 15:38:47 | Samsung Download, on slot 21 (switch verified, UDC configured) |
| 15:39:53 | Rooted Android healthy, original BOOT verified |

```
se0=09010000,00000002,0c000000,03000000,0c030000 status=81b108005d first=03f route=080b013f053f0109
```

**Measured.** CONTROL1 was OPEN (`0x3f`), one COM_USB write was echoed and the
readback was `0x09`. The phone then enumerated 39 s after the transfer. The
cable was not touched. CC_STATUS1 was `0x08` and CC_INT `0x5d`: the old check
would have refused on either. This is the same cause and the same command as on
the S22+. The line is unsigned and one way. **Limits.** One boot, one cable, one
port. The RAM record was again gone on the first Android boot.

## Next

USB logs now work, so later images report directly: two-way USB and SSH first,
then the watchdog, panel off and sensors, and a RAM Debian.

## Run 5: kernel log on the panel

`ad9b2071…`, AP `039c36d9…`, 16:24:20 to 16:31:21. `ANDROID_CLOSED_HEALTHY`.
The guest reported its build id `021fd7f3` over USB 40 s after the transfer,
with the same route status as run 4, and returned by itself. **Whether text
appeared on the panel is not known:** only a person can see it and no
observation was recorded.

## Run 6: first SSH login on mainline

AP `04a889b1…`, started 16:31:36. The [USB SSH image](S20PLUS_G986N_USB_SSH_H0_2026-12-23.md)
enumerated 42 s after the transfer. A key-only login as the unprivileged user
succeeded at 8.7 s of guest uptime and returned its exact exit status.

| Measured in the guest | Value |
|---|---|
| CPUs online | 0 to 7 (four A55 class, four A77 class) |
| MemTotal | 10,619,680 KiB (10.13 GiB) |
| MemAvailable | 10,534,052 KiB |
| Camera heap still reserved | 1,048,576 KiB at `0x1c0000000`, `map non-reusable` |
| SSH throughput, 64 MiB | phone to PC 14.5 MB/s, PC to phone 6.1 MB/s |
| SMMU | 0 preserved boot mappings, no global or context fault |

**Observed gaps.** `psci: failed to set PC mode: -3` and no cpuidle driver
(also `cpuidle.off=1` on the command line). No cpufreq, so the CPUs stay at the
bootloader's clocks, which may explain the USB throughput; not tested. No
thermal zone. The unprivileged user has no writable directory, so a CPU and
memory benchmark could not be uploaded.

The guest answered 37 polls over about nine minutes and the link ended at
16:42:15. Closed `ANDROID_CLOSED_HEALTHY` at 16:43:16 (`550cf25f…`).

## Run 7: Linux 7.2.11 boots, PCIe PHY driver does not bind

`7fd2da23…`, AP `f5edb4b6…`, 16:43:28 to 16:50:24. `ANDROID_CLOSED_HEALTHY`.
[Image](S20PLUS_G986N_RC0_ID_BUILD_H0_2026-12-23.md). First run with the
[isolated transfer runner](LEAN_TWO_PHONE_RUNS_H0_2026-12-23.md); both BOOT
transfers, the census and the health check worked on the real phone.

**Measured.** The maintained-branch kernel enumerated 39 s after the transfer
without a replug and returned to Download by itself about 5 min 20 s after it.
Its frozen line reads
`status=81b108005d first=03f route=080b013f053f0109 Y2Q_RC0 done wl_bind=0 qmp=-19 end=-19`.

**Meaning.** The WLAN switch driver bound. The QMP PCIe PHY driver returned
`-ENODEV`, so RC0 was never powered and no endpoint read was attempted. This
says nothing about the Wi-Fi chip. The QEMU fixtures stubbed that provider and
could not show it.

## Run 8: first readings of the inherited hardware state

AP `c44df1be…`, started 16:52:45, [read-only diagnostics image](S20PLUS_G986N_DIAGNOSTICS_IMAGE_H0_2026-12-23.md).
Enumerated 43 s after the transfer. Login at 8.6 s of guest uptime. All nine
reader groups completed at 10.2 to 10.4 s without a hang or SMMU fault.

| Group | Measured on the phone | Consequence (inferred) |
|---|---|---|
| CPU clocks | little cores 1,516.8 MHz, three big cores 710.4 MHz, prime core 844.8 MHz | Big cores sit at a low bootloader setting. This can explain the low SSH throughput |
| SoC temperature | 25 sensors, 34.5 to 38.3 °C | The sensors read without any setup write |
| APSS watchdog | disabled at handoff, count 0, default bark and bite | A hung kernel is not reset. Linux has to arm it |
| Charger MAX77705 | mode 5 (charging), wired path, CV 4,350 mV, input about 570 mA | The bootloader leaves charging on under mainline |
| Battery | 4.335 V, about +370 mA (5 mΩ assumed), cached 29.6 °C | Near the end of charge. The temperature is cached, not a fresh conversion |
| UFS | power domain on, all ten clock branches off or unproved | A read has to start the clocks first |
| PCIe RC0 | power domain collapsed | Linux has to power it. Nothing is inherited |
| Display | AXI and AHB branches report off at the GCC level | Panel state still unknown |
| PMIC | PM8150 `51/1e`, no warm reset flag | |

Reserved memory from memblock is 1,567,323,355 bytes in total,
of which 1,073,741,824 bytes are the camera heap and 181,403,648 bytes the
loader's own reservation at `0x100000000`.

Run 8 closed `ANDROID_CLOSED_HEALTHY` at 17:04:24 (`c0553f3b…`).

## Run 9: base image refuses itself after 0.7 s

`839d4c48…`, AP `5e5bdd28…`, 17:06:38 to 17:09:03. `ANDROID_CLOSED_HEALTHY`,
no USB. [Base image](S20PLUS_G986N_BASE_IMAGE_H0_2026-12-23.md). Transfer to
Download took 41.8 s. The two SSH images measured 41.1 s of fixed overhead, so
the guardian asked for Download about 0.7 s after kernel start, in its first
temperature sweep. The cause (status bits left by the bootloader, or a warm CPU
right after the loader) is not distinguished by this run. Run 8 read the same
sensors as valid and cool ten seconds after boot. This was the first run that
overlapped a run of the other phone: the S22+ was serving Debian throughout.

## Run 10: the Wi-Fi chip answers on mainline

AP `e010cccc…`, started 17:09:33, overlapping the same S22+ run.
[Stepped PCIe image](S20PLUS_G986N_RC0_SSH_BUILD_H0_2026-12-23.md), Linux 7.2.11.
Each step was started over SSH.

| Step | Result |
|---|---|
| Suppliers | WLAN switch and QMP PHY bound, `qmp=0`. The run 7 failure is fixed |
| Link | LTSSM and link up, Gen1 x1 |
| One configuration read | vendor `14e4`, device `4475` (BCM4375) |
| Cleanup | every release step returned 0 |

No firmware, bus mastering, DMA or radio operation was attempted.

Run 10 closed `ANDROID_CLOSED_HEALTHY` at 17:21:03 (`783e7f15…`).

## Run 11: base image with CPU scaling, thermal stop and 1 GiB more RAM

`c3fbfadb…`, AP `20858f0d…`, 17:21:05 to 17:25:56. `ANDROID_CLOSED_HEALTHY`.
[Corrected base image](S20PLUS_G986N_BASE_IMAGE_H0_2026-12-23.md#phone-result-and-fix),
Linux 6.18, overlapping the S22+ Debian run.

| Measured | Result |
|---|---|
| Run 9 cause | TSENS critical status `0x40000000` left by the bootloader. All sensors valid, first peak 39.9 °C |
| Camera heap | 134,217,728 words written and verified, no mismatch, 262,144 pages released |
| MemTotal | 11,668,256 KiB (11.13 GiB), 1,048,576 KiB more than run 6 |
| CPU scaling | registered on all three domains; under load 1.80 GHz (CPU 0–3) and 1.86 GHz (CPU 4–7) by a dependent-add loop |
| Memory speed | fill, verify and memset of 512 MiB at about **0.3 GB/s** |
| SSH over USB | 3.1 MB/s to the phone |

**Thermal stop on real hardware.** With a busy loop on all eight CPUs the guest
held full clocks at 5, 10 and 15 s, then ended the run and entered Download by
itself about 20 s into the load. No log line of the final temperature
survived, so the 70 °C reason is inferred from the design and the timing.

**Consequence (inferred).** The CPUs are no longer the limit. The memory speed
points to DDR, LLCC or L3 held at a minimal vote. A server also has to slow
down before it stops.

## Run 12: Wi-Fi firmware runs and answers, then a wrong length check

AP `16744f37…`, started 17:59:18. [Station image](S20PLUS_G986N_WIFI_STATION_BUILD_H0_2026-12-23.md),
Linux 7.2.11. First bus mastering, DMA and firmware execution on this phone.

**Measured.** `wifi attach` ended after 1.8 s with code 13. Before that the driver logged:
SID verified, strict translated DMA, shared area v7 with flags `30040007` and
flags2 `40801001`, 511 receive buffers, 40/43/5 rings, 8 event and 8 reply
buffers, INTx working, and the first control reply acknowledged with length 20
through the XOR-checked completion path. MemTotal is 10,618,776 KiB: dropping
the unused pools returned 447 MiB on 7.2.11. SoC 30.2 to 33.6 °C.

**Cause (from log and source).** The next step reads the station address back
and requires a reply length of exactly 6. This firmware returns the whole
request buffer: 14 bytes of name plus 6 bytes of value, 20 bytes. The missing
`local_address=1` line fits this check. No country, scan or radio step ran.

Run 12 closed `ANDROID_CLOSED_HEALTHY` at 18:10:56 (`15c9c715…`). `wifi off`
returned code 43 because no interface existed.

## Run 13: charging switched off, cooling steps hold, main memory slow

AP of the [reduced long-stay variant](S20PLUS_G986N_LONG_STAY_H0_2026-12-23.md#reduced-first-variant),
started 18:12:33, Linux 6.18. The charger write had two independent reviews.

| Part | Measured |
|---|---|
| Charging | One write, `B7` `15` to `14`, verified by readback, protection byte unchanged. Battery current from about +370 mA (run 8) to 0–7 mA at 4.30 V. Detail `38`, input still supplies the system |
| Eight busy cores, 90 s | 54.7 to 59.8 °C. The guest lowered the clocks in two steps (1.42/1.57/1.63 GHz, then 1.17/1.38/1.40 GHz) and settled at 56 °C. No stop. Run 11 stopped after about 20 s |
| L3 votes | Row read back as requested (825.6 and 921.6 MHz) |
| Caches | 2 to 38 ns up to 2 MiB, 10 to 50 GB/s |
| Main memory | **702 to 819 ns** and **0.19 to 0.27 GB/s** at 16 and 64 MiB on CPU 0, 4 and 7 |

**Reading.** The caches are healthy. The path beyond L3 behaves like a 19.2 MHz
clock on a 16-byte bus (307 MB/s), although Linux counts a maximum vote for
DDR and LLCC. Either the votes do not take effect or another clock on that
path is at its lowest rate. Not yet explained.

Run 13 closed `ANDROID_CLOSED_HEALTHY` at 18:24:05 (`0fa4ad43…`). Stock Android
then showed `Full`, fast charge type and a small positive current, so the
charger works normally again after its stock initialization.

## Run 14: on the home Wi-Fi from mainline

AP `8c519b4d…`, started 18:25:03, Linux 7.2.11.
[Second station image](S20PLUS_G986N_WIFI_STATION_BUILD_H0_2026-12-23.md#station-2-after-run-12--23-december).

| Step | Result |
|---|---|
| Attach | ok in 1.9 s on the first attempt. The address readback has length 20, which confirms the cause of run 12 |
| Passive scan | ok in 4.3 s, 13 networks (10 at 2.4 GHz, 3 at 5 GHz), -94 to -50 dBm |
| Join | ok in 4.9 s: WPA2 completed, DHCP address on `wlan0`, gateway answered |
| SSH over WLAN | key login from the bound PC, 32 MiB each way intact in 18.3 s (about 3.7 MB/s) |
| 100 gateway pings | 0% loss, 1.7 / 2.0 / 6.2 ms, transmit rate 650 Mbit/s |
| Off | **failed, code 44:** the kernel refused or could not finish the verified stop |

The failed stop did not affect the timed return. Its cause is open. The low SSH
rate fits the slow main memory measured in run 13 and was not separated from
the radio path here. The PC's own wired link runs at 100 Mbit/s.

Run 14 closed `ANDROID_CLOSED_HEALTHY` at 18:36:34 (`3951886a…`).

## Run 15: memory votes are not the cause, stock is 90 times faster

`8f48c74d…`, AP `9716c3a0…`, 18:38:52 to 18:50:25. `ANDROID_CLOSED_HEALTHY`.
[Stepwise memory image](S20PLUS_G986N_LONG_STAY_H0_2026-12-23.md#run-13-and-memfix), Linux 6.18.

**Mainline.** The bootloader's hardware votes were already high. SH4, SH0,
MC0 with ACV and L3 were released one at a time, and every command was echoed
by the hardware. Memory stayed at 598 to 650 ns and 236 to 286 MB/s throughout.
The CPU slice of the system cache is inactive in all four banks.

**Control on stock Android**, same phone, same static binary, run from tmpfs:

| 64 MiB working set | S20+ stock | S20+ mainline | S22+ stock |
|---|---:|---:|---:|
| Latency, prime core | 134 ns | 731 ns | 127 ns |
| Stream read, prime core | 21.9 GB/s | 0.25 GB/s | 31.3 GB/s |
| Stream read, little core | 4.35 GB/s | 0.19 GB/s | 10.5 GB/s |

S22+ mainline measured 3.0 GB/s with a different loop in its run 7. Stock's own
clock meter showed the S20+ DRAM clock moving between 768 and 2,740 MHz.

**Reading.** The hardware is healthy. The vote hypothesis is refuted. Mainline
either lacks another setting or changes one during boot.

## Run 16: Debian with systemd on the S20+, on Wi-Fi by itself

AP `b4903344…`, started 18:55:56. [Debian1 image](S20PLUS_G986N_DEBIAN1_H0_2026-12-23.md),
Linux 7.2.11.

| Measured | Result |
|---|---|
| Transfer to USB | 43 s, login over USB at 8.9 s of uptime |
| System | Debian GNU/Linux 13 (trixie), systemd as PID 1, host name `s20-resident` |
| Wi-Fi | Joined without a command. Address seen about 19 s after kernel start. Key login and nginx page over WLAN from the bound PC |
| Memory | MemTotal 11,665,880 KiB (11.13 GiB) with the 1 GiB heap released, 55 to 64 MiB used |
| CPU | caps 1.80 and 1.86 GHz, conservative governor |
| Temperature | 36.0 to 39.5 °C |
| Charging | switched off, verified, battery current about 0 to 6 mA |
| SSH over WLAN | 4.3 MB/s in, limited by the slow memory path of run 15 or not separated from it |

This is the first run with all parts of the S20+ work in one image.

The guest returned by itself at its fixed limit. USB went away at 19:06:36, the
last sample was at 540 s of uptime with Wi-Fi still joined, 38.3 °C and
11,530,012 KiB available. Stock BOOT was restored and Android came back:
`ANDROID_CLOSED_HEALTHY` at 19:07:38. The result file gives `return_by` as
`unknown`, and the recorder held no record.

## Run 17: memory slows down when Linux switches off unused clocks

AP `ae304a4a…`, started 19:21:53, `ANDROID_CLOSED_HEALTHY` at 19:33:34.
[Memory ladder image](S20PLUS_G986N_LONG_STAY_H0_2026-12-23.md#run-15-and-memladder).
The kernel timed memory at each boot phase from the same CPU and pool.

| Phase | Time | Latency per hop | Read speed | DRAM clock |
|---|---:|---:|---:|---:|
| Before SMP | 0.03 s | 168 ns | 3,823 MB/s (CPU 0) | 1.56 GHz |
| Driver probes | 0.07 to 0.17 s | 145 to 266 ns | 7,000 to 7,700 MB/s | 1.56, then 2.74 GHz |
| Before clock cleanup | 0.261 s | 197 ns | 7,469 MB/s | 2.74 GHz |
| **After clock cleanup** | 0.263 s | **1,085 ns** | **226 MB/s** | 2.74 GHz |
| Until about 1.19 s | | 526 to 2,084 ns | 207 to 248 MB/s | 2.74 GHz |
| From about 1.22 s | | about 6,000 to 7,000 ns | about 110 MB/s | 2.74 GHz |

- The first drop is between two samples 2.2 ms apart on CPU 5, around
  `clk_disable_unused()`. DRAM keeps its highest clock. The path between CPU
  and DRAM is the suspect. The clock is not named yet.
- The second drop, near 1.2 s, is seen in the kernel pool only. `memlat` from
  user space still reads about 750 ns and 245 MB/s. Not explained.
- Activating the CPUSS cache slice worked on all four banks and did not change
  large-set speed. It is not the cause.
- The S22+ is also about ten times slower than stock, but its Debian image
  already runs with `clk_ignore_unused`
  ([analysis](S22PLUS_SERVER2_CLOCKS_H0_2026-12-23.md)). This cause does not
  explain the S22+.

## Run 18: same image with unused clocks kept on, memory is fast

AP `a1d582ef…`, started 19:33:35, `ANDROID_CLOSED_HEALTHY` at 19:45:09. Same
kernel and ramdisk as run 17. The only change is `clk_ignore_unused`.

| 64 MiB, user space | Run 17, clocks off | Run 18, clocks on | Stock |
|---|---:|---:|---:|
| CPU 7 latency | 749 ns | **191 ns** | 134 ns |
| CPU 7 read | 244 MiB/s | **12,515 MiB/s** | 21.9 GB/s |
| CPU 4 read | 242 MiB/s | 12,450 MiB/s | |
| CPU 0 read | 182 MiB/s | 4,624 MiB/s | |

- The kernel ladder stays at about 7,700 MB/s through the whole cleanup phase.
  The second drop of run 17 is gone too, although unused power domains were
  still switched off. Both drops therefore need the clock cleanup.
- CPU 7 gains a factor of 51. The rest of the gap to stock is open. CPU clocks
  are capped at 1.80 and 1.86 GHz here.
- Highest temperature was 39.9 °C, no cooling step. The power cost of keeping
  the clocks on was not measured.
- The clock is not named yet.

## Run 19: panel shutdown refused itself, screen stayed lit

AP `f6784b6f…`, started 19:45:12, `ANDROID_CLOSED_HEALTHY` at 19:56:46.
[Debian2 image](S20PLUS_G986N_PANEL_OFF_H0_2026-12-23.md). `panel read` stopped
at its first gate, `gcc-clock`, so no downstream register was read, no power
vote was made and no panel command was sent.

| GCC branch | Value | State |
|---|---|---|
| Display AHB | `00000001` | on |
| Display XO | `80000000` | off |
| HF AXI | `00004221` | on |
| SF AXI | `80004220` | off |
| QMIP | `80000002` | off, not required |

The boot log stayed on the panel all the time, so this frame does not need XO
and SF at GCC, or the panel shows a kept frame. The gate is being corrected.
Debian with systemd and SSH ran to the fixed limit.

## Run 20: clocks turned off one at a time, none is slow at once

AP `3aacfd17…`, started 19:56:48, `ANDROID_CLOSED_HEALTHY` at 20:08:32. Same
kernel family as run 17, but the cleanup turns off the 29 unused GCC clocks one
by one and measures CPU 7 memory speed before and after each.

- No clock lowered the speed within its own measurement. All values lie between
  7,255 and 7,971 MB/s.
- The gates ran from 262.4 to 266.5 ms. Memory stayed fast (7,677 to 7,753 MB/s)
  until 279.5 ms and was slow (199 MB/s) in the next sample at 281.1 ms. The
  DRAM clock stayed at 2.74 GHz. It stayed slow: CPU 7 64 MiB 244 MiB/s and
  750 ns in user space, as in run 17.
- So the loss comes 13 to 19 ms after a gate, not at once. In run 17, where the
  same cleanup ran without pauses, it came within 2.2 ms. Unused power domains
  were queued for shutdown at 270 ms, but run 18 did the same with the clocks
  kept on and stayed fast.
- No clock was turned back on, so the run names no clock.

Hypothesis, not tested: turning off `gcc_disp_hf_axi_clk` while the firmware
panel still reads its frame leaves transactions stuck. A varying delay of up to
about one 60 Hz frame (16.7 ms) would fit that. Images that keep only
this clock, and that turn off only display clocks, are being built. Until then
`clk_ignore_unused` is the working setting.

## Run 21: one display clock keeps memory fast

AP `55d78d37…`, started 20:53:32, `ANDROID_CLOSED_HEALTHY` at 21:05:16.
[Image B](S20PLUS_G986N_LONG_STAY_H0_2026-12-23.md#delayed-loss-and-display-isolation)
turns off 28 unused GCC clocks and keeps only `gcc_disp_hf_axi_clk`.

| CPU 7, 64 MiB | Read | Latency |
|---|---:|---:|
| Run 17, all 29 off | 244 MiB/s | 749 ns |
| Run 18, all kept | 12,515 MiB/s | 191 ns |
| **Run 21, only this one kept** | **12,663 MiB/s** | **194 ns** |

- CPU 0 also recovers: 4,621 MiB/s and 196 ns.
- Keeping this one clock is enough. The other 28 are free to go off. Image C
  tests the reverse, gating only the display clocks.
- The firmware panel was lit and scanning. The likely mechanism is a display
  read that cannot finish and holds a shared memory path. Not proved.

**Partition table, read only, on stock Android after the run.** The headers of
all four UFS units were read. Header CRCs are valid and both copies agree. Unit 0
has 62,458,880 blocks of 4 KiB and 44 table slots, as the offline study
predicted. Userdata is entry 37 with 226.76 GiB, 11.48 GiB used. The tool then
refused, because the backup table starts 32 blocks before the end and not 8 as it
assumed. The tables themselves are not saved yet. Nothing was written.

## Run 22: gating that one clock alone makes memory slow

AP `7d587d82…`, started 21:06:03, `ANDROID_CLOSED_HEALTHY` at 21:17:49. Image C
allows only the three display clocks to go off. Two were already off, so exactly
one was gated, `gcc_disp_hf_axi_clk`.

CPU 7 fell to 245 MiB/s and 759 ns, CPU 0 to 182 MiB/s. Together with run 21 this
clock is both necessary and sufficient for the loss while the panel is lit. The
permanent fix is a one-line hold on it until the panel is shut down properly.

**Partition table saved, read only.** With the corrected bound the reader copied
both tables of all four UFS units at 21:18. All CRCs and mirrors match and the
kernel agrees. Unit 0: 44 slots, 37 used, slots 38 to 44 free, userdata blocks
3,015,168 to 62,458,846. A second private copy exists. Nothing was written.

## Run 23: the panel went dark while Debian kept running

AP `a1dab4ef…`, started 21:18:39, `ANDROID_CLOSED_HEALTHY` at 21:30:15.
[Debian3 image](S20PLUS_G986N_PANEL_OFF_H0_2026-12-23.md), attended, with the
operator watching the screen.

- `panel read` stopped at `mmcx-unproven` as expected. `panel hold` succeeded and
  turned on GCC display XO. The second read showed a live command-mode panel with
  autorefresh on and frames advancing (2058 to 2060).
- `panel off` at 21:20:26 sent three commands and all three completed.
  Autorefresh stopped. **The operator saw the screen dark.**
- Debian 13 on Linux 7.2.11 kept running for the remaining 8.8 minutes: SSH over
  USB, Wi-Fi joined, about 38 °C, return at the fixed limit.
- Memory stayed fast after the panel was off: 12,801 MiB/s and 183 ns on CPU 7.
- **Open:** the battery thermistor sample never became valid after
  `panel confirm-dark`, so no stay beyond 552 s was possible.
- The operator confirmed that the screen works normally in Android after the
  return.

## Run 24: the remaining memory gap is mostly the CPU speed cap

AP `df41027d…`, started 21:33:10, `ANDROID_CLOSED_HEALTHY` at 21:44:50. Linux
6.18 with the display clock held. CPU 7, 64 MiB, one boot. Each step raises one
request and was measured one to six times.

| Step | Read | Latency |
|---|---:|---:|
| Off (CPU 7 capped at 1,862 MHz) | 12,402 to 12,748 MiB/s | 234 to 239 ns |
| LLCC request raised | 12,503 to 12,616 MiB/s | 231 to 237 ns |
| L3 request raised | 12,145 to 12,631 MiB/s | 212 to 239 ns |
| **CPU ceiling 2,842 MHz** | **16,029 to 16,838 MiB/s** | 200 to 211 ns |
| All together (`opp`) | 15,435 to 16,767 MiB/s | 187 to 201 ns |
| Stock Android | about 20,900 MiB/s | 134 ns |

- Raising the CPU ceiling is the only single step seen to help. The `cpu`,
  `l3` and `opp` readings on CPU 7 come from direct writes to the control file,
  because the packaged series stopped early.
- For `cpu` the 2,842 MHz peak was read back each time. One reading that still
  showed 1,862 MHz is excluded. For `l3` on CPU 7 the applied state was not
  read back, so that row is weaker.
- The DDR step alone was measured only on CPU 0 (4,461 MiB/s, no change). CPU 0
  stays at 4,397 to 4,533 MiB/s in every step. On CPU 7 DDR was raised only
  within `opp`, which did not beat the CPU step alone.
- About 20% of the read speed and 60 ns of latency are still missing.
- **Tool fault:** the guard ended steps early with reason `thermal` at a battery
  reading of 29.8 °C. It fires at 58 °C or on an incomplete sensor set. Which
  one is unknown, so the packaged series never completed.

## Run 25: first look at the UFS controller from mainline, observation only

AP `9d78ec4e…`, started 22:08:23, `ANDROID_CLOSED_HEALTHY` at 22:20:15. [U1 image](S20PLUS_G986N_UFS_U1_U2_H0_2026-12-23.md),
Linux 7.2.11, attended. No controller write, no command, no link start.

| Read at 41 s | Value |
|---|---|
| Supply and clock holds | ok, reference 19.2 MHz, core and UniPro 300 MHz |
| Voltage requests | VCC 2.504 V, VCCQ 1.2 V, VCCQ2 1.8 V, PHY 0.88 V, PLL 1.2 V |
| Controller | capability `1587031f`, version 3.0, hardware 4.2, enabled |
| Activity | transfer and task doorbells 0/0 in both samples, interrupts off |
| SMMU | streams e0 and 4e0 each match one translating entry |

The bootloader leaves the controller enabled and idle. All conditions that the
report sets for the U2 read are met.

## Run 26: controller restarted by mainline, UFS link refused, nothing read

AP `99e77123…`, started 22:20:29, `ANDROID_CLOSED_HEALTHY` at 22:32:01. U2 image,
attended. The read was armed once, at 22:22:21.

- Admission passed. The old request lists were retired, and controller reset, PHY
  setup and controller enable succeeded (`retire=0`, `bcr_phy_hce=0`).
- **Link startup returned 1**, a failure result from the UFS link command. The image
  stopped there. No doorbell was rung and no storage command was sent.
- The kernel log could not be read by the lab user, so the reason is open. The
  image does not reset the UFS device itself. That is one candidate.

## Run 27: the unified base on Linux 7.2.11 works on its first run

AP `f52ba33a…`, started 22:32:12. [Base v1](S20PLUS_BASE_V1_H0_2026-12-23.md),
attended, short stay, panel left on.

| Measured | Result |
|---|---|
| System | Debian 13, systemd, SSH over USB at 6 s, over Wi-Fi within 22 s of uptime |
| CPU 7, 64 MiB | **17,515 and 17,611 MiB/s**, 187 ns (run 24: 16,029 to 16,838) |
| CPU 4 / CPU 0 | 16,075 / 4,605 MiB/s |
| Memory requests | DDR 2.2 to 8.4 GB/s and L3 0.8 to 1.6 GHz, following CPU speed without help |
| Eight busy CPUs, 40 s | ceilings stepped down to 1,171 / 1,382 / 1,402 MHz and held, no stop |
| **Wi-Fi, 3 × 100 MiB each way** | 11.2 to 11.5 MB/s, 306,004 packets received, no stall |
| USB, 2 × 100 MiB each way | 39 MB/s to the phone, 30 to 33 MB/s from it |

- Results from 6.18 now hold on 7.2.11, and slightly better.
- **Battery thermistor cause found.** The image refuses the PMIC at address 4
  because it answers 51/26 (PM8150C upstream) where another part was expected. No
  conversion ever started. This blocked the longer stay in run 23 as well.
- The Wi-Fi result matters for the S22+: this driver family crosses many ring
  laps here. The S22+ stall is not a general fault of the shared code.

Run 27 closed `ANDROID_CLOSED_HEALTHY` at 22:43:55.

## Run 28: the UFS device does not answer, with or without a reset

AP `e7296057…`, started 22:43:59, `ANDROID_CLOSED_HEALTHY` at 22:55:48. U3 image,
attended, armed once at 22:46:08.

| Attempt | Link startup | Time |
|---|---|---:|
| 1, as in run 26 | failure 1, PA error `80000010`, DME error `80000001` | 100.5 ms |
| 2, after one device reset with stock pin states | the same | 100.5 ms |

- All local UniPro settings before the link command were accepted, and the PHY
  reports ready. The device side never answers within the full 100 ms.
- A missing device reset is ruled out as the only cause.
- The controller register CFG1 reads `5c5c052c` before our reset and `1c00052c`
  after it. We do not restore the lost bits. Whether they matter is open.
- No storage command was sent.

## Run 29: the battery thermistor works, base v1.1

AP `053b86cd…`, started 22:56:35, `ANDROID_CLOSED_HEALTHY` at 23:08:42.
Base v1 with one change: it accepts the PMIC at address 4 as 51/26.

- `panel sense` now gives valid samples: 18 of 18 good, battery 31.3 °C, 775.9 mV,
  3.9 ms per conversion.
- The panel was not touched. Nobody was at the screen within the four minutes
  that the client waits, so the one-hour stay was not tried. Return at the
  normal limit.

## Run 30: U4 froze the phone right after the trigger, nothing learned about UFS

AP `25c65663…`, started 23:12:21, attended. SSH login at 23:13:43.

- Before the trigger all was as planned: VCC vote 2.944 V, empty doorbells, both
  stream IDs translating, `eligible=1`.
- The trigger command returned at 23:14:17. From then on SSH got no answer. The
  USB device stayed listed on the PC but took no more packets.
- **The phone did not return by itself** at 552 s. The return guardian stopped
  with the rest of the guest, so physical keys were needed.
- **Leading cause: a wrong address in our own trace code.** `warm.inc` mapped
  `0x1077000` and `0x108c000`. The clock controller sits at `0x100000`, size
  `0x1f0000`, so `0x177000` and `0x18c000` were meant. The VM build left this code
  out, so no test covered it. The exact stop point is not proved.
- The warm takeover, the VCC change and the PHY change remain untested.
- The image has no storage write command.
- The runner's key wait ended at 23:28:58 with `RECOVERY_FAILED`, before anyone
  was at the phone. The operator entered Download with the keys at 23:51:07. The
  pending recovery restored the original BOOT once and closed
  `ANDROID_CLOSED_HEALTHY`, `return_by=keys`. No recorder text was left.

## Run 31: panel off confirmed on 7.2.11, one-hour stay refused by a gauge limit

AP `053b86cd…` (base v1.1), started 23:53:12, `ANDROID_CLOSED_HEALTHY` at
00:04:45, returned by itself.

- **The panel went off** at 23:55:57 with three completed DSI commands. The
  operator confirmed a black screen. First time on 7.2.11.
- The stay was refused with `extension=charger-or-gauge`. The full battery reads
  `soc256=25603`, 100.01 %. Our condition allows 25,600 at most.
- Every other condition passed: battery 31.5 °C, CPU sensors cool, charging
  verified off.
- A 24 s CPU load did not lower the reading, USB power carried it all.
- Next: base v1.2 with a bound taken from the gauge's real range.

## Run 32: first storage read under mainline, hash matches

AP `d2b9bf43…` (U5), started 00:05:01 on 12-24, attended.

- U5 took over the link that the bootloader leaves running. All 14 stages passed
  between 00:06:54 and 00:06:55. The worker ran on CPU 6.
- NOP, device init, test unit ready, read capacity and one 4 KiB READ(10) all
  completed without error. `sequence=0 sha256_match=1 stopped=1 warm_rc=0`.
- **The S20+ storage works with mainline Linux.** SSH and USB stayed up.
- Without the two wrong addresses the freeze of run 30 is gone. That fits them as
  its cause.
- Open: a cold link start. It failed in runs 26 and 28 with the low VCC vote. The
  corrected vote was not needed here, so it stays untested.

Run 32 closed `ANDROID_CLOSED_HEALTHY` at 00:16:40. The phone returned by itself.

## Run 33: base v1.2 stays one hour with the panel off

AP `a467acce…`, started 00:29:21 on 12-24, `ANDROID_CLOSED_HEALTHY` at 01:30:54,
returned by itself.

- Panel off at 00:30:52, confirmed dark by the operator, stay admitted at
  00:37:25. No refusal, no lost heartbeat until the planned end at 01:29:44.
- About one hour from boot. Battery 29.4 to 30.2 °C, no cooling step, gauge at
  100 %, USB carried the load.
- **Base v1.2 is qualified** for the panel, the hour and the automatic return.

## Run 34: U6 not exercised, error in our PC client

AP `db5ad632…`, started 01:31:04. Login was fine. The PC client stopped on a
wrong file path expression before the first stage line, so U6 did not run. The
client is fixed and tested offline for all storage images. The same image runs
again as run 35.

Run 34 closed `ANDROID_CLOSED_HEALTHY` at 01:42:35.

## Run 35: U6 reads two GPT blocks twice, then our reply check stops it

AP `db5ad632…`, started 01:42:44 on 12-24. SSH and ACM stages in step.

- Warm takeover worked for the second time. Ten commands were accepted, among them
  capacity twice and blocks 1 and 2 of the partition table twice each.
- The first read of block 3 came back GOOD with 18 bytes of sense data attached.
  Our checker accepts no extra bytes on GOOD and returned `-71`. The phone and the
  link were fine and the warm stop was clean.
- The cold startup was not reached. A corrected U6b follows.

Run 35 closed `ANDROID_CLOSED_HEALTHY` at 01:54:18, returned by itself.

## Run 36: U6b reads both partition tables, both match the originals

AP `dcc05854…`, started 03:16:04 on 12-24, attended.

- Warm takeover worked a third time. 27 commands, 17 stages, about two seconds.
- **Primary and backup GPT read twice each, equal and matching the pinned hashes.**
  LU0 has 62,458,880 blocks.
- Storage health: life estimate 1 of 10 for both memory types, pre-EOL normal. The
  chip has used less than 10 % of its rated life.
- The refused reply of run 35 is explained. It is the HPB region notice, raw
  `801001000100`, a legal extra on a good read.
- Stopped at the unit descriptor of LU0 with `-34`: our check wants "enabled = 1".
  Leading reading: a unit with HPB reports 2. The descriptor has 45 bytes.
- The cold startup was again not reached. U6c follows with descriptive values only
  logged, not refused.

Run 36 closed `ANDROID_CLOSED_HEALTHY` at 03:27:36, returned by itself.

## Run 37: U6c, first cold storage start-up on this phone

AP `8c26b913…`, started 08:42:45 on 12-24, attended. The S22+ server run was live on
the other port.

- Warm part complete for the first time: 43 commands, `items_failed=0`, both partition
  tables match the pinned hashes, all four units answered. LU0 reports `enable=2`, as
  expected for an HPB unit. LU1 to LU3 report 1.
- **Cold start-up works.** After a clean stop the host controller was reset through the
  BCR, the device through RST_n, the PHY was powered and calibrated, and the link came up
  on the first attempt in 12.15 ms (`link_rc=0`, `hcs=f`). Total start-up 840 ms, of which
  548 ms passed between reset release and the link command.
- The device then answered as freshly reset: one Unit Attention 06/29/00, then ready.
  Capacity read twice and equal (62,458,880 blocks), primary GPT matches the pinned hash.
- 58 commands in total, `read_rc=0`, `stopped=1`, `worker=0`. No writes are in the
  opcode allowlist.
- Not shown: high-speed gear, ordinary disk driver, sustained load. U7c is next.

Run 37 closed `ANDROID_CLOSED_HEALTHY` at 08:54:17, returned by itself.

## Run 38: U7c cold, Linux's own disk driver attaches all four units

AP `a8689006…`, started 08:54:26 on 12-24, attended.

- Direct cold probe without a warm phase: link in 12.13 ms, start-up 828 ms, geometry
  and identity good. `sda` to `sdd` attached read-only with every partition listed.
  Jobs `partitions` and `identify` returned 0.
- **Job `qd1` ended with rc 14, our own 90 s alarm in `observe7.c`.** The link stays in
  its start-up gear (gear 1, power mode 0x55) and delivered about 0.6 MB/s, measured from
  two `diskstats` samples, so 128 MiB could not finish. No transport or link error. The
  worker then took the disks offline as designed. `qd4` did not run.

Run 38 closed `ANDROID_CLOSED_HEALTHY` at 09:06:01, returned by itself.

## Run 39: U7w warm, all disk jobs pass on the firmware's fast link

AP `87f7756d…`, started 09:06:10 on 12-24, attended.

- Inherited link (PA gear 3 both ways, power mode 0x11). All 25 stages, `worker=0`.
- 128 MiB at depth 1 in 4.093 s, 31.27 MiB/s. At depth 4 in 1.026 s, 124.80 MiB/s.
- Reading, not yet proved in the source: these figures measure our completion polling.
  Every reply takes 3.93 to 3.95 ms, one 250 Hz tick, and 128 KiB per 4 ms is
  31.25 MiB/s. The link itself is probably much faster.
- U8 will combine the cold start with a change to gear 3 and completion without the
  tick wait.

Run 39 closed `ANDROID_CLOSED_HEALTHY` at 09:17:42, returned by itself.

## Run 40: first boot of Linux 7.3.11 on this phone, matches 7.2.11, cut short by our client

AP `6cc49cc5…`, started 09:21:27 on 12-24, attended. Dark screen confirmed by the operator
and admitted at 09:25:00.

| | 7.2.11, run 27 | 7.3.11, this run |
|---|---|---|
| CPU 7 stream, 64 MiB | 17,515 and 17,611 MiB/s, 187 ns | 17,707 and 17,435 MiB/s, 190 ns |
| CPU 4 and CPU 0 stream | 16,075 and 4,605 | 16,220 and 4,451 |
| USB in / out | 39 / 30 to 33 MB/s | 39.5 to 39.8 / 41.0 to 41.8 MB/s |
| Wi-Fi, both ways | 11.2 to 11.5 MB/s | 11.2 to 11.5 MB/s |
| Eight-core load, 40 s | steps to 1,171/1,382/1,402 MHz | same steps, peak 59.0 °C |

- No kernel error seen. Idle at 36 to 39 °C, battery 30.5 °C, free memory flat over
  12 minutes, thermistor 1,712 of 1,712 good.
- **Two faults in our PC client, none in the phone.** (1) The guest refuses heartbeats
  while it is cooling, by design. The client gave up after two refusals. A second script
  resumed 40 s later and the guest accepted. (2) The client removed its network profile at
  a fixed limit of 1,020 s, at 09:38:35. Heartbeats could not arrive, the last pulse
  expired after 30 s and the guardian returned the phone at 09:38:57, as designed.
- Both faults are fixed. So the planned 30 minutes became 15.9. The missing 14 minutes are
  not evidence against 7.3.11, and not evidence for it either.

Run 40 closed `ANDROID_CLOSED_HEALTHY` at 09:40:06.

## Run 41: U8, cold start plus high speed, 708 MiB/s read

AP `b8ffb30b…`, started 09:40:15 on 12-24, attended. All 47 stages, `worker=0`.

- Linux started the link itself, proved identity, GPT and one 1 MiB hash in the slow gear,
  then made **one power mode change to gear 3, rate B, two lanes each way**. Read back:
  `gear=3/3 lanes=2/2 series=2 mode=11 term=1/1`. No PACP error.
- The same 1 MiB was read once slow (1.685 s) and twice fast (0.033 s each). All three
  hashes match, and the GPT matches in both gears.
- Two active transmit lanes work. The firmware's own warm link had only one active.
- 1 GiB at depth 1 in 3.70 s, **276.5 MiB/s**. At depth 4 in 1.45 s, **707.6 MiB/s**, CPU
  10.6 and 15.2 %, peak 42.6 °C.
- 16,384 benchmark completions came by interrupt, none by the fallback. This confirms that
  the U7 figures measured the 4 ms polling.
- Not shown: sustained load, error recovery, idle power states, writes.

Run 41 closed `ANDROID_CLOSED_HEALTHY` at 09:51:57.

## Run 42: base v1.2, 15 minutes at rest, the reference for power work

AP `a467acce…`, started 10:14:37 on 12-24, attended. Dark screen confirmed by the operator.

| 900 s, idle, dark | Value |
|---|---|
| Timer interrupts | 2,000 per second, exactly 250 on each of 8 CPUs |
| CPU idle share | 98.9 to 99.99 % per CPU |
| CPU idle states | none, no cpuidle driver |
| USB input current | mean 244 mA, about 1.2 W if VBUS is 5 V |
| Battery | gained 3.5 mW, so the input carried the whole load |
| A 20 ms sleep | 24 ms, 4 ms late every time |
| SSH echo | 4.0 ms |
| CPU 7 stream | 17,636 MiB/s |

- VBUS was not measured, so the wattage is an estimate.
- The 4 ms delay and the 2,000 wake-ups both come from the periodic 250 Hz tick. How much
  of the 1.2 W it causes is not known. Three images test it one change at a time.

Run 42 closed `ANDROID_CLOSED_HEALTHY` at 10:41:53.

## Run 43: U9, recovery after a forced stop, and 804 MiB/s for a minute

AP `af26c6f2…`, started 10:42:02 on 12-24, attended. All 86 stages, `worker=0`.

| Read test | Result |
|---|---|
| Sequential, 128 KiB, depth 1 / 8 / 32 | 270.9 / 802.1 / 802.8 MiB/s |
| Random, 4 KiB, depth 1 / 8 / 32 | 4,758 / 20,716 / 21,217 IOPS |
| Sequential, depth 8, 60 s, 47 GiB | **803.6 MiB/s**, CPU 19.9 %, peak 47.3 °C |

- **Recovery.** We stopped the controller on purpose. Linux reset it, brought the link up
  again, changed to gear 3 again and registered the disk again. One recovery, one attempt.
  The 1 MiB identity hash matched in both gears afterwards. The 256 MiB hash job ran before
  and after without a read error.
- 385,730 completions in the long read came by interrupt, none by the fallback.
- Not shown: recovery from a fault the hardware produces by itself, idle power states,
  writes.

Run 43 closed `ANDROID_CLOSED_HEALTHY` at 10:53:41.

## Run 44: C1, read-only census of the Android data area

AP `21a944f7…`, started 10:53:51 on 12-24, attended. 24 stages, `worker=0`, 2,121 metadata
reads, no write path in the image.

- F2FS 1.14 in the old layout, 2 MiB segments, one segment per section. The metadata is
  readable without a key. File contents were not read.
- 226.8 GiB in total, 8.9 GiB in use (3.9 %). Both checkpoint packs are valid and agree on
  the free space, and the free count matches the segment table.
- Largest unbroken free areas: **88.9, 53.3 and 19.7 GiB**. A 12 GiB image file fits in one
  piece in each of them.
- The newest checkpoint is not marked as a clean unmount. Mainline must not mount this
  filesystem read-write while that is so.
- The two superblock copies differ in some bytes, while their geometry is equal. Not
  explained yet.

Run 44 closed `ANDROID_CLOSED_HEALTHY` at 11:05:37.

## Run 45: Debian server for 30 minutes, with the operator logged in

AP `954b8fe5…` (srv30), started 11:05:46 on 12-24, attended. Dark screen confirmed by the
operator, admitted at 11:14:45. Returned by itself at the 1,800 s deadline.

- USB and Wi-Fi SSH both worked. The operator logged in from the daily phone over Wi-Fi
  with their own key, added to the running server.
- 144 heartbeats without a refusal. No cooling step. Hourly record at minute 7: CPU
  42.2 °C, battery 32.4 °C, 36 receive drops, no reconnect.
- Idle reference for the power trials, 600 s: input mean 238.1 mA (241.4 and 234.5 in the
  two halves), 2,000 timer interrupts per second, a 20 ms sleep 4.0 ms late, SSH echo
  4.0 ms. The operator session may have been open. Run 42 without the server had 244 mA.
- Not shown: the lease renewal, key removal and a six-hour stay.

Run 45 closed `ANDROID_CLOSED_HEALTHY` at 11:38:12.

## Run 46: O1A, booted but not measured

AP `7904a042…`, started 11:38:21 on 12-24, attended. The first kernel here with
high-resolution timers booted, both the USB login and the panel sequence worked. The dark
check was not answered in time, so the guest was never admitted and returned at its normal
deadline. No idle figures. The same image runs again.

Run 46 closed `ANDROID_CLOSED_HEALTHY` at 11:49:57.
