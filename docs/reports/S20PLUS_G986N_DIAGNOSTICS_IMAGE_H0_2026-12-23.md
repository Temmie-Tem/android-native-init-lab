# S20+ RAM SSH diagnostics · 23 December 2026

**PASS_GO for the reduced offline image. HOLD for a phone run.** Use **return_seconds = 660** for a later authorized task.
The guest still requests Download at **552 s** when SSH service is latched.
The new readers neither arm nor feed a watchdog. No handset, host USB, ADB, Odin, live owner or grant was accessed.

The useful new measurements are the root RAM map, APSS timer, primary PMIC causes, SoC temperatures, CPU votes and MAX power state.
The board stops at GCC for UFS, RC0 and display. **It cannot establish link state or active scanout.**
A fresh battery thermometer, hardware hang recovery and a thermal stop are still missing.
The matching target is SM-G986N / y2q / G986NKSS8IYC2 only.

## Package and measured checks

[Source and checks](../../workspace/public/src/mainline/s20plus_y2q_h0/diagnostics/) are uncommitted.
The private directory is `workspace/private/analysis/s20plus-y2q-diagnostics-20261223`.
Use its **packaged/AP.tar.md5** with **packaged/pair.json**.
The entire rollback receipt and reader digest equal the [RAM SSH base](S20PLUS_G986N_USB_SSH_H0_2026-12-23.md).
The original Magisk archive was decoded and checked again. The pair contains no new authority.

| File | Bytes | SHA-256 |
|---|---:|---|
| AP.tar.md5 | 10,485,801 | c44df1bef3a8b19418c838510ed74bbba5545c0c779ab829ae430756c79e881a |
| pair.json | 1,661 | 9987953f3c4394db557db2d03dcaa8df05f54836f59b3db8765b7fe141545750 |
| boot.img | 67,108,864 | 9473d42b057d850cdcfb191945f5ce97c3b9e2bd018840ea81b60f35642b3305 |
| Handoff | 11,431,944 | ff5491c79e5eb9d6efe374b62dccbec99a12e56699d9bcdd1810641e0f9028a7 |
| Board Image | 5,931,016 | 9956e7e69b1babfd85bb98dcb96619b88c9f87b74a8440b13ba357bf7b17fde5 |
| VM Image | 6,348,808 | 6d1059b72202ad4ddf44d5e2de6318e88476f32a9d7ae4134ea69cd9a08114f6 |
| Board config | 71,768 | 4daace3b5cd6864d93b9e46290bd34d5e29911664a8341df805701f1a8d80dab |
| VM config | 78,990 | 176e1e4e9de42f895270e5602fb3bf077f1b4ae3fcd522fc284fbb9c99ac9170 |
| Board DTB | 150,215 | 5237751d0b422ac5ba93819aecabf106206ef36db13f08a9ca45821b30b81ced |
| Initrd | 3,185,603 | c1f1a7810c45510fccf9e38ab981e50ede7065ae697179ef163cbe9d2a8309e4 |

**Measured.** The MD5 trailer and sole regular 10,475,778-byte boot.img.lz4 passed the base audit.
The v2 component extent is 16,207,872 bytes. AVB fits with 2,112 bytes of metadata.
Both initrd copies match the base byte for byte and fit the 4 MiB cap. The guest server key and single client public key passed the original inventory checks.
The board and VM runtime extents are 6,356,992 and 6,815,744 bytes. Both arm64 headers passed their separate pins.
The two sequential Linux 6.18 builds used at most six jobs. Only the trial header, init Makefile and two reader files differed from the prepared run-4 trees.
The existing rpmh-rsc pr_fmt warning remained. No new build warning appeared.
After removing intermediates the private tree occupied 292 MiB, down from 4,636,262,400 allocated bytes.
The post-cleanup package audit passed. No job QEMU process or socket remained.
The base initrd keeps the same keys, nonce, network identity, PID 1, mux, guardian, gadget, witness and SSH.
Use the package digest to distinguish images. The shared unsigned witness cannot identify the kernel revision.

**Measured loader.** All 97 cases passed in `slots/cases.json`.
All 64 load slots, six distinct input DTs and four extra positives returned from unflatten.
The other 23 stopped as expected on ten ranges, five CPU states, four compositions, two DT formats, a source alignment and an initrd mismatch.
No phone boot or firmware placement is inferred.

## PC collection in a later session

From this worktree root, use the base connector as its normal key owner. Its setup and cleanup use sudo.
Set up before the authorized boot. Use the two collection commands separately after NCM is ready.
Start both within **300 guest seconds**. After that the kernel refuses new samples to leave time for return.
Cleanup is for after the session. No connection commands were run against this PC's interfaces during H0.

~~~bash
link=../android-native-init-lab-s20usb/workspace/public/src/mainline/s20plus_y2q_h0/usb-ssh/connect.sh
readers=workspace/public/src/mainline/s20plus_y2q_h0/diagnostics/collect.py
"$link" up
python3 "$readers" safe
python3 "$readers" last
"$link" down
~~~

Each call keeps raw stdout, errors and a summary under a new private `capture-*` directory.
Only the summary reaches the terminal. Read the safe result before choosing the last command.
Partial output survives failure. No automatic retry. A repeated file read never starts another sample.
The connector itself still needs the retained sibling SSH worktree.
For an offline recheck from the root, run the following without connecting anything.

~~~bash
SSH="$PWD/../android-native-init-lab-s20usb/workspace/private/analysis/s20plus-y2q-usb-ssh-20261223" python3 -B workspace/public/src/mainline/s20plus_y2q_h0/diagnostics/package.py audit
~~~

## What the fixed readers do

The following order is a risk judgement. The final group uses an active shared bus.
Each read of a fixed `/proc/y2q/` leaf starts at most one root kernel thread. Only lab UID 1000 passes the handler.
There is no write handler, address argument, storage stack or /dev/mem.
The worker logs its group before access. An SSH read waits at most 1.5 s for the worker's completion, then reports pending.
The last group requires all eight prior attempts, including pending ones. Neither the worker nor its caller owns the timer.

| Order and leaf | Source-derived interpretation and exclusions |
|---|---|
| 1 memory | Root opens /proc/iomem. Retained memblock memory and reserved lists give inclusive ranges, sizes and flags. Enabled DT reservations give physical ranges or an explicit missing range. They can overlap. Never add all three totals. |
| 2 watchdog | APSS enable, status, count and bark/bite settings only. No reset/pet register. No secure watchdog read because nonsecure access is unproved. |
| 3 pmic | Bound primary SPMI regmap checks PM8150 type, subtype and PON identity before PON, warm, power-off, off and S3 causes. PM8150B is absent from the board DT and disabled at stock s00.dts lines 6921–6926 and 7318–7323. No extra slave. |
| 4 thermal | Two TSENS banks, 16 and 9 sensors. Require first round bit 3. Read VALID and signed 12-bit tenths together. Reject min/max flags and values outside the diagnostic −40 to 150 °C filter. No reinitialization or trip changes. |
| 5 cpu | Three EPSS domains. Read enable, per-core selection, requests, feedback and selected LUT voltage. Refuse moving, duplicate-end, boost and out-of-bounds rows. Frequencies assume 19.2 MHz XO or 300 MHz alternate. Voltage is a table value. Neither is a direct meter reading. |
| 6 display | Three GCC bus samples. MMCX and DISPCC accessibility remain unproved. No interface, mode, autorefresh or framebuffer register. |
| 7 pcie | RC0 GDSCR power bit and eight raw branch words. PIPE uses BRANCH_HALT_SKIP. A vote or retained domain cannot prove a live link. No DBI or config access. |
| 8 ufs | UFS PHY GDSCR and ten GCC branches. The PHY reference enable cannot establish host RPMH XO. Three symbol clocks use BRANCH_HALT_DELAY. Board always skips HCI. No doorbell even for reading, UIC, DMA, ICE data, reset or clock vote. |
| 9 charger | Separate manual trigger. MAX77705 identity, wired and wireless input status, phase, mode, input selection, wired enable and limit, CV, gauge voltage, current, input current and cached temperature. No PCA9468, interrupt latches, mailbox or ADC trigger. |

**Source boundary.** These are SSH-time snapshots of inherited settings after ordinary Linux initialization.
They cannot recover entry values changed by firmware or kernel cleanup.
The [UFS route](S20PLUS_G986N_UFS_READ_ROUTE_H0_2026-12-23.md) proposes local GETs and supplier votes.
Neither fits this image. Prior physical HCI reads with votes cannot justify unclocked loads.
The [screen study](S20PLUS_G986N_SCREEN_CONSOLE_H0_2026-12-23.md) found command mode and autorefresh in firmware and a wrong disabled framebuffer geometry.
A reservation cannot prove the live scanout base.

**Bus ownership.** [mux.h](../../workspace/public/src/mainline/s20plus_y2q_h0/usb-mux/mux.h) lines 141–188 use MAX top identity and the CC/MUIC mailbox on GENI SE0.
PID 1 closes i2c-0 before service. The reader matches the exact DT node and takes the segment trylock across combined register-index and read transfers.
Only the index byte is sent. No setting data is written. The base adapter can still manage its own power and issue bus transactions.
The base mux and PON return retain their existing writes. Only the new diagnostic operations are read-only.

**Decoding.** Samsung max77705_charger.h lines 123–137 and 152–168 classify modes 5, 6, 7, 13 and 15 as charge-enabled and 11 as reserved.
The raw charge bit alone is insufficient. The PC suppresses that inference if the mode changed.
The gauge IIN scale is 125 µA/count. Samsung uses unsigned data and Linux uses signed data, so the high bit withholds conversion.
Gauge current assumes the Samsung 5 mΩ scaling. Unknown CV codes give −1. Stock can write the gauge temperature.
Fresh battery temperature needs an ADC conversion write. No claim of current polarity, actual charging, sample age or thermal safety.
See [server basics](S20PLUS_G986N_SERVER_BASICS_H0_2026-12-23.md) and [watchdog evidence](S20PLUS_G986N_WATCHDOG_RETURN_H0_2026-12-23.md).

**Register evidence.** Private `registers.tsv` has the exact address, bus, width, clock source or DT binding, file lines and read rationale for each possible access.
It covers 320 MMIO entries including nine model-only HCI words, nine SPMI bytes and 14 I²C registers.
SHA-256 is 9f326a532fd09bcc8eca1357dd008ecc8f2a3f44e80fdba53e6bbf8ac65216c3.
The host cross-check matched all MAX bus and register selections, APSS offsets, EPSS layout and TSENS offsets.
See `evidence-check.log` and `qualification.json` for the cross-check result and final source, image and capture digests.
Source names refer to the prepared 6.18 tree, Samsung KOR 13 sources and board DT in the linked studies.
Read safety follows source usage, repeated reads and separate clear paths. It is not a silicon guarantee.

## Measured QEMU results

The four final `fast-*` fixtures ran with timeout and accelerated instruction time. Every VM used the audited AP initrd, a peer-only overlay, the VM kernel and virtual USB.
Each passed five pinned SSH sessions, early refusal of the final group, ordinary collection, last collection, cached reread and a fresh UID check.
Each matched the full repeated ACM route witness, one modeled PON write and restart. The base target is 552 s.

| Case | Guest PON seconds | Diagnostic result |
|---|---:|---|
| success | 552.001513 | Nonzero root RAM map, TSENS first-round-only bank, signed and invalid samples, CPU LUT, gauge and synthetic HCI values |
| skip | 552.002296 | UFS AHB off. No modeled HCI access |
| absent | 552.002297 | MAX identity read failed. No voltage invented |
| stall | 552.002296 | Thermal worker slept indefinitely. CPU, GCC, last group, cached read and next login all worked |

The earlier normal-time fixtures under `prototype/` used the pre-IIN and pre-TSENS-correction build.
They returned at 552.016–552.034 guest seconds. Only the accelerated cases above cover the final pair.
The first sandbox runs failed to bind local sockets. The successful runs used private Unix sockets with no external network adapter.

**Limits.** The model supplies synthetic register values and faults. It does not validate phone MMIO, SPMI permissions, GENI transfers, active link clocks or rail state.
The stall holds no hardware lock. A blocked SPMI transaction could contend with PON and a wedged GENI transfer could block adapter shutdown.
The [base timer](S20PLUS_G986N_USB_SSH_H0_2026-12-23.md#service-and-return) needs a responsive kernel.
Real attachment, temperatures, charging behavior, reset cause, arrival time and recovery remain untested.
Independent H0 reader review held the first UFS clock inference, then passed the GCC-only correction and the IIN and TSENS changes.
The PC capture wrapper passed with recorded VM output and a mock connector. No real namespace or interface was changed.

## Public comparisons

Rolling pages were seen 2026-12-23. All comparisons are source checks or leads. No new phone evidence.
Direct lore.kernel.org searches yielded no usable message. The patch links below use public list mirrors.

| Status | External evidence and local check |
|---|---|
| Confirmed | [Linux-next device I/O](https://docs.kernel.org/next/driver-api/device-io.html) and [memblock](https://docs.kernel.org/next/core-api/boot-time-mm.html), seen 2026-12-23. Checked readl mappings, ARCH_KEEP_MEMBLOCK and VM root output. Mapping alone cannot establish power. |
| Confirmed | [TSENS atomic sampling, 2026-08-31](https://lists.openwall.net/linux-kernel/2026/08/31/1637). Local tsens.c lines 751–779 split validity and value. Our reader uses one word and withholds invalid samples. |
| Confirmed | [EPSS feedback, 2022-10-19](https://lists.openwall.net/linux-kernel/2022/10/19/1729) separates throttled rate from requests. Checked qcom-cpufreq-hw.c lines 119–159 and 411–423. |
| Confirmed | [Linux 6.18 MAX monitoring](https://docs.kernel.org/6.18/hwmon/max77705.html), seen 2026-12-23, and [proposal, 2025-04-19](https://lists.openwall.net/linux-kernel/2025/04/19/369). Checked max77705-hwmon.c lines 24–30, 51–67 and 138–142 against Samsung max77705_fuelgauge.c lines 784–812. |
| Confirmed | [PCIe retention, 2024-07-19](https://lists.openwall.net/linux-kernel/2024/07/19/477). Local gcc-sm8250.c lines 1661–1673 and 3224–3230 confirm the PIPE exception and retention setting. |
| Confirmed | [APSS bark edge, 2023-11-03](https://lists.openwall.net/linux-kernel/2023/11/03/947). Checked sm8250.dtsi lines 6099–6104. The stock interrupt arrangement differs. No watchdog driver here. |
| Plausible | [UFS Hibern8 clock changes, 2025-09-09](https://lists.openwall.net/linux-kernel/2025/09/09/269). Local ufs-qcom.c lines 1186–1240 handles lane clocks separately. No inference of active link from GCC. |
| Contradicted | Copying [S20 FE, 2025-08-15](https://lists.openwall.net/linux-kernel/2025/08/15/1340) or [S20, 2025-09-05](https://lists.openwall.net/linux-kernel/2025/09/05/1793) unchanged would miss y2q reservations. Local common DTS line 162 lacks the [fingerprint addition, 2025-10-16](https://lists.openwall.net/linux-kernel/2025/10/16/1517). Board DT line 4612 has both ranges. |

## Useful later

* [Arm64 errata](https://docs.kernel.org/next/arm64/silicon-errata.html), seen 2026-12-23. Local table lines 99, 133 and 135 list A55 2441007 and A77 1508412 and 3324348. The three corresponding switches are off. Check core revisions before an SMP soak. No fault diagnosed.
* [OnePlus 8T, 2026-10-15](https://lists.openwall.net/linux-kernel/2026/10/15/977) groups framebuffer, UFS and battery work. [SM8250 G4, 2022-11-23](https://lists.openwall.net/linux-kernel/2022/11/23/354) is a PHY comparison for later. Local y2q disables both UFS nodes. Neither verifies this board.
* [Note20 Snapdragon](https://community.e.foundation/t/unofficial-builds-samsung-galaxy-note-20-c1q-20-ultra-c2q-snapdragon-for-e-os-u/62899) and [LineageOS Tab S7](https://blob.lineageos.org/preview/wiki/505004/devices/gts7lwifi/), seen 2026-12-23, are Android comparison leads only. Neither was validated locally.
* [S22, 2025-09-12](https://lists.openwall.net/linux-kernel/2025/09/12/1721) warns about a splash reservation name in local r0q DTS lines 41–46. [Tab S8 postmarketOS](https://github.com/kubierend/sm-x700-linux) and [Asahi display handoff](https://asahilinux.org/2021/08/progress-report-august-2021/), seen 2026-12-23, suggest testing firmware splash and driver takeover separately. No direct y2q validation.

## Traps seen elsewhere

* [S22+ P390](S22PLUS_NATIVE_THERMAL_V2_H0_2026-09-13.md) lost all 13 CPU readings with first-round complete and ready bit zero clear. [P391](S22PLUS_NATIVE_THERMAL_V3_H0_2026-09-13.md) removed that extra condition. The VM exercises this exact bit pattern.
* [ML043](S22PLUS_MAINLINE_ML043_RUN_2026-11-11.md) stopped on a pending UIC completion. [ML044](S22PLUS_MAINLINE_ML044_RUN_2026-11-11.md) reached another refusal after clearing it. The model preserves that pending indication without acknowledgment.
* [ML023](S22PLUS_MAINLINE_ML023_RUN_2026-11-04.md) exhausted a host budget before SSH spawn. [ML054](S22PLUS_MAINLINE_ML054_UFS_ROUTE_RUN_2026-11-27.md) enumerated without proving a mux write. Check the command result and route bytes independently.
* [S22+ watchdog comparison](S22PLUS_EARLY_WATCHDOG_H0_2026-12-23.md) separated a stalled task from a lost kernel. Its Gunyah timer and reset evidence do not apply to APSS here.
