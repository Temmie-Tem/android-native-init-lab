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

## Battery observability on the qualified SMP base (December 5)

The 17 zones in M3 qualify the short SoC thermal observation. The packaged SMP image does not supply the established FYG8 battery temperature route. An offline comparison verified the kernel configuration and the base DTB, embedded UFS overlay and applied DTB against the retained hashes. The PMK8350 ADC7 node and its ancestors are enabled in the applied tree, but the ADC has zero child channels. The exact Linux 7.2.11 driver refuses probe with zero channels. Its ADC5/ADC7 driver and common voltage/temperature conversion library are configured as modules; neither is among the eight modules in that initramfs.

Four retained FYG8 r12 DT merges agree on the battery thermistor input: SID 1, channel 0x4b, shared by adc-temp and adc-wpc-temp. Their 23 calibration points match the existing FYG8 decoder. A [prior vendor-kernel handset observation](S22PLUS_NATIVE_THERMAL_H0_2026-09-13.md) verified a fresh 17.3 °C sample on that route. Its driver returned microvolts for conversion with the board table. The mainline ADC7 driver selects its generic PM7 thermistor conversion for GPIO2 with a 100 kΩ pull-up and exposes a processed temperature. Applying the FYG8 microvolt decoder directly to that result would mix units. The same channel label cannot establish the board-calibrated value.

For extended resident operation, qualify a battery-temperature path against the FYG8 data and separately identify how external power, charge state and battery trend will be observed on mainline. Reuse the existing board table and the regular service workload. Current CPU-zone data, a USB connection and the static device tree do not establish the battery temperature or charging behavior. This finding affects longer power-dependent trials; bounded file-persistence work retains its existing scope. No charger programming or device operation was performed. Private checked inputs and inventory are in `workspace/private/outputs/s22plus-server-power-source-audit-h0-20261205/verified.json`.


### Reusing the FYG8 conversion on mainline

The host compiled the Linux 7.2.11 ADC7 thermistor conversion, the FYG8 voltage conversion and the existing revision-12 board decoder with undefined-behavior checks. It enumerated all 65,536 possible ADC words. The mainline function admitted 16,384. Of those, 13,769 lay inside the board calibration table. Every in-range word had a distinct processed output, and no out-of-range word shared one of those outputs. An exact lookup of the unchanged mainline integer can therefore recover the board temperature in tenths of a degree with no change to the driver's scaling code. An unlisted output is unavailable. This result depends on these exact scale functions, board table, prescaling and channel configuration.

Two retained handset observations independently anchor the arithmetic. P390 reported 602,400 µV and 18.6 °C. P391 reported 642,495 µV and 15.3 °C. Their unique reconstructed ADC words gave modeled mainline outputs of 19,874 and 16,633 respectively. The lookup returned both recorded board temperatures. These mainline outputs were calculated on the host. The physical observations used the vendor kernel.

An offline overlay applied the one revision-12 ratiometric channel to the qualified SMP tree with 1:1 prescaling and 200 µs settling. Removing that child reproduced the original normalized tree. The [conversion results](../../workspace/private/outputs/s22plus-smp-battery-conversion-Du423qTy/verified.json) and [tree comparison](../../workspace/private/outputs/s22plus-smp-battery-conversion-Du423qTy/dt-checked.json) are private. A future power trial can reuse the table and channel after binding the ADC modules, confirming board pin configuration and qualifying the physical reading.

For charge trend, the vendor gauge measurement core already provides signed battery current, voltage and SOC on the same phone. Its wrapper requires the Samsung MFD fuel-gauge child and locking ABI. The qualified SMP configuration enables GENI I²C, but has MAX77705 MFD disabled. The 7.2.11 MFD registers RGB, charger and haptic children and changes a discharge-control bit at probe. Enabling it would change hardware state without supplying the expected gauge child. The remaining power work is to qualify observation of net battery current and state of charge alongside input power on the intended supply. Battery temperature alone cannot establish that the supply sustains the service.

### Battery observation preflight for the installed service (December 6)

Four retained FYG8 revision-12 trees connect both battery temperature consumers to PMK8350 ADC7 SID 1, channel 0x4b. The battery consumer's WPC pin state selects **PM8350 GPIO3**, normal function and high impedance. The ADC header calls 0x4b GPIO2_100K_PU. Looking up the battery consumer's pinctrl phandle resolves the board setting. The [one-channel overlay](../../workspace/public/src/mainline/s22plus_root_handoff_h0/resident/fyg8-battery-thermistor.dts) carries only that input and its stock pin state. Applied to the actual service base, followed by the existing module's embedded UFS overlay, it yields the same device tree as the reverse application order after resolving seven phandle references/definitions. The UFS overlay remains a single application. Selecting the pin state and triggering an ADC conversion are hardware effects and require separate handset qualification.

The retained mainline ADC7 routine ignored the timeout return and could read a plausible previous sample. The [ADC7 completion patch](../../workspace/public/src/mainline/s22plus_root_handoff_h0/resident/fyg8-adc7-completion.patch) propagates a timeout and requires end-of-conversion with no pending request or conversion fault before reading the data. A host harness exercised the actual before/after routine with both completion states, all 256 status bytes and three bus-error cases for each build. Only ready, fault-free results were accepted by the changed routine. Both calibrated-input modules were built against the exact service Image configuration and symbol exports. On a diskless ARM64 QEMU boot of that Image, loading the ADC module without its provider failed, loading the common library and then the driver succeeded, and the virtual board supplied no physical battery sensor. [Private input, build and test evidence](../../workspace/private/outputs/s22plus-service-power-h0-6ggC63/qualification.json)

For the next handset pilot, use the existing service workload on one read-only boot. Record the intended supply and its data/recovery path. Capture battery temperature separately from CPU temperature, and use fresh net battery current, voltage and SOC to assess battery trend. Preserve incomplete or invalid readings as unavailable. Stop further conversions on the first ADC fault. The existing vendor gauge core and the enabled mainline I²C controller are inputs for a fixed read-only gauge observation; runtime adapter ownership, gauge identity, scale and current direction still need qualification on mainline. A PC cable or an upstream power reading alone cannot establish battery charging. A longer run needs its own duration and recovery budget.
