# S22+ FYG8 · server2 clock assessment · 23 December 2026

**PASS_GO for a memory baseline. HOLD for a clock comparison.** The late clock sweep gates **zero** clocks in [server1 and server2](S22PLUS_SERVER1_IMAGE_H0_2026-12-23.md#server2). The argument was already present once. There is no new clock treatment and no measured speedup. H0 only.

## Confirmed on the delivered bytes and in QEMU

The [builder](../../workspace/public/src/platform/base_v2/resident_ram/server2.py) matched the Image in the queued server1 BOOT and extracted its embedded Linux 7.2.11 config. SHA-256 `8285e6b9f9d207220aa2ca459b2db5eaa30adbb0572bcdd62d003a452b3e9934` matches the build config.
Neither B nor the actual loader's rewritten tree supplies bootargs. With `CONFIG_CMDLINE_FORCE=y`, `drivers/of/fdt.c:1122–1144` replaces even supplied bootargs. QEMU read this exact line through lab SSH from `/proc/cmdline`.

```text
rdinit=/init clk_ignore_unused pd_ignore_unused ignore_loglevel console=ttyGS0,115200 console=tty0 panic=5 watchdog_thresh=5 log_buf_len=4M
```

`drivers/clk/clk.c:1511–1558` parses the flag and returns before runtime PM, both root and orphan disable walks and both unprepare walks. The VM kernel logged `clk: Not disabling unused clocks`. Ordinary driver and hardware gating remain possible.
**Contradicted for this Image.** The reported `cpuidle.off=1` line and positive disable message belong to a different configuration. [S22+ dropped that idle argument](S22PLUS_SESSION_IDLE_2026-12-14.md). The S20+ ladder builder uses that shorter line. No handset log was collected here.

## Which clocks could explain the drop?

Checked both GCC providers, the two binding headers, actual B clock phandles and the SM8250 Linux 6.18 comparison source. Without the flag, an exact list would require live registration, enable and prepare counts, flags, hardware state and parent votes.

| Local source or ID | Finding |
|---|---|
| `gcc-sm8450.c:3462–3469` vs FYG8 `gcc-waipio.c:1869–3706` | Seven forced enables match all seven vendor `CLK_IS_CRITICAL` branches by name and register. Camera, display and video each have AHB and XO. GPU has CFG AHB. |
| GCC 21–24, 148 | CPUSS AHB, source, postdivider, CONFIG_NOC_SF and SYS_NOC_CPUSS_AHB are binding names only. Neither provider registers them. B has no consumers or protected GCC list. |
| GCC 25, 26 | DDRSS_GPU_AXI feeds GMU and lacks a disable callback in `clk_branch2_aon_ops`. DDRSS_PCIE_SF_TBU serves PCIe including enabled RC0. |
| GCC 45, 46 | GPU_MEMNOC_GFX and GPU_SNOC_DVM_GFX serve graphics or its SMMU. Both have disable operations. Waipio debugcc's `measure_only_memnoc_clk` is a measurement input. |
| GCC 38, 40, 41 | GPLL0/4/9 exist on both SoCs. EPSS reads GPLL0 as its alternate rate in `qcom-cpufreq-hw.c:658–670`. A parent name or rate read cannot establish a DRAM gate. |
| `gcc-sm8250.c:1237–1293,3646–3652` | CPUSS AHB is critical. Probe holds CPUSS DVM and SYS_NOC_CPUSS_AHB. CPUSS_RBCPR is gateable here and absent from SM8450 GCC. DDRSS_GPU_AXI is gateable here too. |

**No common culprit established.** The operator's S20+ 7,500 → 226 MB/s interval spans provider PM and both clock passes in `memladder/ladder.patch`. It cannot isolate a branch. Even at maximum DRAM frequency the fabric can limit throughput. The same late sweep cannot explain this S22+ result.
**Plausible next test.** Measure CPU and fabric requests under the same read loop. `drivers/interconnect/qcom/sm8450.c:387,481,1108,1168` routes CPU traffic through chm_apps → qns_llcc → llcc_mc → ebi. SH0 and MC0 keep minimum votes. ACV supplies an enable mask. Skipping cleanup requests no extra bandwidth.
GEM, MC and LLCC are enabled. All eight CPU nodes lack interconnects and OPP tables. CPUFreq uses its LUT without ICC scaling. B has no BWMON node. Neither modular BWMON nor OSM L3 ships in the 13 modules. Retained vendor `waipio.dtsi:2962` and `waipio-v2.dtsi:33` have memory latency maps. Actual votes and cache rates remain unknown.

## Risks and earlier phone evidence

- Retaining inherited clocks can increase idle power and heat, mask missing driver references and keep islands awake. The incremental clock change here is zero. [Nine handset snapshots](S22PLUS_SERVICE_PERF_2026-12-14.md) found 19 selected leaves already off and the twentieth lacked a disable op. That limited test excluded storage, USB, display and CPU.
- UFS host and PHY are disabled in B and UFSHCD is absent. GCC still sets FORCE_MEM_CORE_ON for the UFS ICE clock. Electrical quiescence is unproved. USB can retain unclaimed clocks or depend on them for handoff. Normal runtime gating still applies.
- [Panel r4](S22PLUS_SESSION_OLED_2026-12-14.md) takes MMCX and ICC references and checks GCC AHB/HF AXI, display power and seven DISPCC branches before sending DCS. It needs inherited clocks available. No step waits for cleanup. DONE 4/4 leaves the lease in place. Panel darkness does not establish power collapse. The [later release experiment](S22PLUS_PANEL_POWER_2026-12-14.md) is separate.
- The operator's stock 31.3 GB/s and [run 7](S22PLUS_LEAN_RUNS_2026-12-23.md#run-7-debian-with-systemd-serving-over-usb-and-wi-fi) 3.0 GB/s are context. Compare like loops on the same core at matched frequency and temperature. The earlier 10,534 MiB/s copy used a different workload. [Eight busy cores reached 70.1 °C in 3.594 s](S22PLUS_CPU_DVFS_2026-12-14.md).

## Delivery checks

Reused the MIT S20+ [measurement loop](../../workspace/public/src/platform/base_v2/resident_ram/memlat.c). `memlat [cpu [max_MiB]]` times dependent loads over a randomized cache-line cycle and checksums sequential reads, doubling from 4 KiB through 64 MiB. Default is CPUs 0–7 in sequence. Example for CPU 7 only is `memlat 7`.
SSH stays pinned to CPU 3. A mode 0600 Unix socket runs the same binary as lab with no capabilities, one worker, 96 MiB and 120 s. No shell or persistent worker. The PC saves its output separately from the HoneyDispatch tar.
Read back 691 original entries. Only binding, station HMAC and three TLS entries changed. Five additions cover the static binary and socket activation. Kernel, B, init, firewall, services, station code, panel, thermal, watchdog and restart match server1.
Two identical BOOT-only packages passed 20 loader cases, 1,051 copy checks, EL1/EL2 entry and EL3 refusal. Saved LAN replay, mutual TLS, isolated placeholder import and both PC command sets passed. No live import.
The [short VM](../../workspace/public/src/platform/base_v2/resident_ram/server2_vm.py) used the same Image and Debian tree except three stderr settings and a kernel-log check. It used virtual devices, identities and the retained 300 s armed fixture. No shared guest logic changed, so the 30-minute VM was not repeated.
Both pinned SSH and HTTP links passed. Start, test and export yielded 2, 4 and 4 UTC records. All 120 measurement rows verified. TCG rates have no handset meaning. The signed finish at +372.465 s followed 62 service kicks and zero stops. The model blocked the intercepted restart at +372.682 s and verified expiry.
Private evidence is in `workspace/private/scratch/server2/`, including `trial-1/cmdline`, `verified.json`, `memlat.txt`, `export.tar`, and the loader results. The [import instructions and AP digest](S22PLUS_SERVER1_IMAGE_H0_2026-12-23.md#server2) use a 40% floor.

| Object | SHA-256 |
|---|---|
| BOOT | `0daf748b8d2edf448ceecfe69da2a8c01f1ff0bbe74b110456c3bb76fe87db8e` |
| delivery.json | `9bd14199b72f9521383b1edcbc1a4e907bda8823fbd03f6e858dc9b2ed53c8e5` |
| Board Zstd | `87390e49c58c08a6bd6f81d324a01f562272b59c8013098855ee72c3d3b30f83` |
| Short VM Zstd | `5b126ff56296c48c4d5ee60f98dd9a557ac56063ffcf37fe985224f4ce03ce47` |
| memlat | `4c94645cea108906ad537f1624d0c8d805e7eea449eade6be58b09bfe9be2cc3` |

## server3 · controlled bandwidth comparison

**PASS_GO for H0.** Both VMs finished armed. The [consumer](../../workspace/public/src/platform/base_v2/resident_ram/server3_icc.inc) requests two peak rates directly. The operator measured 0.25 → 13.1 GB/s on S20+ CPU 7 with clock retention. Both S22+ kernels already skip clock cleanup. Handset benefit remains unknown.
The prepared perf inputs and throughput report were read in the sibling checkouts. A fixed consumer gives reproducible steps. BWMON would change the vote during each sweep. The stock memlat thresholds omit CPU LUT rows. Using those as CPU OPPs could remove CPU frequencies.
Leave EPSS L3 alone. FYG8 has L3 policy maps but the live LUT is unknown. The B tree lacks an EPSS L3 provider. If reads remain slow with higher measured DDR, compare the cache-size transitions before adding another variable.

| Mode | CPU → LLCC MHz / peak kB/s | LLCC → DDR MHz / peak kB/s |
|---|---:|---:|
| off, default | withdraw / 0 | withdraw / 0 |
| medium | 600 / 9,600,000 | 1,555 / 6,220,000 |
| max | 1,066 / 17,056,000 | 3,196 / 12,784,000 |

The [table check](../../workspace/public/src/platform/base_v2/resident_ram/server3_stock.py) uses saved FYG8 DCVS rows and vendor `dcvs_icc.c:32–35`. Multiply kHz by bus widths 16 and 4. No channel multiplier, voltage writes or sleep vote. Tag 3 selects active and wake. Average requests are zero. Raise DDR first and lower LLCC first.
Read `llcc_req` and `ddr_req` against destination `avg` and `peak` in kB/s. Recheck `synced` and initial floors if peaks stay high at idle. Other clients survive withdrawal. RPMh commit errors can be hidden by `qcom_icc_set`. Aggregates alone prove no clock rate.
**Heat.** Default off avoids extra idle demand. Elevated votes expire after 150 s and a new selection renews the interval. Expect more fabric power and heat even between samples. A faster job might consume less total energy. No measured watt estimate. Thermal, charging, guardian, watchdog, panel and return code match server2.
**Optional read.** Only `cat /sys/devices/server3/dram` requests the MCCC word. The saved stock phandle, Waipio syscon, `debugcc-waipio.c:758–773` and `clk-debug.c:463–470` agree. One exclusive 32-bit read, no mux writes. Hz is 10¹² / period in ps. This is an instantaneous estimate. A zero or unavailable word fails. Handset MMIO access remains unproved. The default comparison never reads it.

From the main checkout, use **server3** and **40%**. Import separately from any authorized service window.

```sh
h=../android-native-init-lab-honey
python3 -B workspace/private/tools/lean/import_delivery.py "$h/workspace/private/outputs/server3" server3 40
pc="$h/workspace/public/src/platform/base_v2/resident_ram/server1_pc.py"
# Once resident SSH is ready
python3 -B "$pc" server3 start
python3 -B "$pc" server3 compare
python3 -B "$pc" server3 export
```

The PC saves the comparison separately from the collector tar under `workspace/private/scratch/server3/` here. For opt-in MCCC samples before and after each sweep, substitute `python3 -B "$pc" server3 compare-dram`. To compare directly as lab, use this loop.

```sh
set -eu
v=/sys/devices/server3/bandwidth
trap 'echo off > "$v"' EXIT
for step in off medium max off; do
    echo "$step" > "$v"
    sleep 1
    cat "$v"
    memlat 7
    cat "$v"
done
```

Compare the last two sizes on the same core. Discard a sweep if the mode changes. Check the second off result for drift. Repeat after cooling. Compare NCM independently because the kernel also changes the TX timer.

### server3 checks

The [kernel build](../../workspace/public/src/platform/base_v2/resident_ram/server3_kernel.sh) keeps the config, release and exported symbols. All 500 required imports across 13 modules resolved. The [archive build](../../workspace/public/src/platform/base_v2/resident_ram/server3.py) checked all 696 entries. Five station identity files changed. The B tree, lab key, firewall and memlat are identical.
The NCM callback fixture passed absent device, success, BUSY and recovery. Forty host tests passed. The loader pin refused an indirect transport path. A direct identical copy passed 20 cases and 1,051 copies. QEMU entered EL1/EL2 and refused EL3.
Two packages matched. BOOT readback, saved LAN replay, mutual TLS, isolated empty-target import and mocked PC commands for all three names passed. No live import. The imported return budget is 3,400 s.
The [VM checks](../../workspace/public/src/platform/base_v2/resident_ram/server3_vm.py) use this Image and the same Debian files except three stderr settings. Virt models devices, station, watchdog and ICC endpoints. The framework aggregates real requests against a simulated 240,000 average and 700,000 peak DDR client. No RPMh, MCCC or physical USB measurement.
The 300 s case passed both logins, two UTC records, 60 benchmark rows, invalid writes, max → medium and automatic withdrawal. Signed finish at +372.041 s followed 62 service kicks. Restart interception at +372.108 s led to modeled expiry with zero stops.
The full 1,800 s VM passed both links every five minutes through minute 25. The last tar held 12 UTC GETs and five vote log entries. It completed 27 signed station events, 61 samples and 362 service kicks. Maximum health age was 2.982 s. No fallback, reset or watchdog stop.
The signed finish at +1,872.158 s matched the trace. Restart was intercepted at +1,872.304 s. The standalone classifier verdict is null. The armed trace and station checks passed together. See `workspace/private/scratch/server3/trial-long/verified.json` with SHA-256 `3ba9613fc61729b080133e3f5975763df582cdde3ed4efc59b74a217b81dd380`.
Rebuild in fresh server3 scratch from the worktree root. Use `server3.py build`, `server3_kernel.sh final "$vendor"` with the retained FYG8 msm-kernel directory, then `server3.py image` and `server3.py loader`. Run [server3_vm.sh](../../workspace/public/src/platform/base_v2/resident_ram/server3_vm.sh) for `loader`, `short trial-short` and `long trial-long`, then `server3.py pack`. Rebuilding generates a fresh identity.

| server3 object | SHA-256 |
|---|---|
| AP.tar.md5, 45,137,961 bytes | `f88985b2f2be0015c745b69350f3ac5d0aa37d190078f77470cefa09cfce4e3a` |
| boot.img, 96 MiB | `6521c5b56458c869a8630da489c30d8e133331b7948d6cad979bf83138963f43` |
| delivery.json | `375801bca9fc2f48c754aee5cb766a11dd104f6d0624830f08b5e69a2c167328` |
| Image | `dce03b6f3117117113372abd2bd83f5408dbd6acc9339798b10b49ea4c10a130` |
| Board Zstd | `1a612f8e877aca29bcaba27090bdb574841b3e1e6a9c26769f76f17f3c591691` |
| 300 s VM | `3012aafe9175bff149323594f60b60ae5d482ca03b288595f71f3f429fd75f61` |
| 1,800 s VM | `ae24babd5cd073523c6040dfa1c5417c9fc890569d250813338beb25fb1ba6cd` |

## Useful later

- **Confirmed in source and VM.** The [clock diagnostic patch, 2023-03-06](https://lists.openwall.net/linux-kernel/2023/03/06/745) distinguishes the two branches. [Clock tracing, 2023-04-11](https://lists.openwall.net/linux-kernel/2023/04/11/1397) suggests how to observe a different kernel. Local tracepoints exist. A disable trace precedes the callback, so check hardware state too.
- **Confirmed in local bindings only.** [linux-next 53582489](https://kernel.googlesource.com/pub/scm/linux/kernel/git/next/linux-next/%2B/5358248961ae23f7253d010ddfde1cfd2556ce22/Documentation/devicetree/bindings/interconnect/qcom%2Cmsm8998-bwmon.yaml) and [SDM845, 2022-07-20](https://lists.openwall.net/linux-kernel/2022/07/20/1306) distinguish CPU and LLCC monitors. Validate Waipio resources independently.
- **Plausible, untested on g0q.** [SM8350 OPP votes, 2026-10-16](https://lists.openwall.net/linux-kernel/2026/10/16/550) couple L3, LLCC and DDR. Check the local EPSS LUT before any OPP experiment. [GCC CX proposal, 2026-09-24](https://lkml.rescloud.iu.edu/2609.3/00872.html) includes both SoCs. Recheck PM on an upgrade.
- **Confirmed in source.** [Upstream SM8450 2dfaa023](https://kernel.googlesource.com/pub/scm/linux/kernel/git/torvalds/linux/%2B/2dfaa02387743306e1821ad01d4d4f5e7793cfb0/drivers/interconnect/qcom/sm8450.c) links LLCC to MC. [Downstream period reader dab845b7](https://android.googlesource.com/kernel/msm/%2B/dab845b79d4dea1850d21a1f9710313fa44638e7/drivers/clk/qcom/clk-debug.c) supports the period method. Only local FYG8 data selects the word.
- **Plausible later.** [SM8350 monitor tests, 2026-10-16](https://lists.openwall.net/linux-kernel/2026/10/16/576) motivate dynamic votes after the fixed comparison. Checked local monitor inputs, no g0q IRQ test. [Asahi power management, 2026-08](https://asahilinux.org/2026/08/progress-report-7-2/) separates CPU idle and platform power. No cross-platform power estimate.

## Traps seen elsewhere

- **Confirmed in source.** [NCM BUSY, 2026-08-17](https://lists.openwall.net/linux-kernel/2026/08/17/1825) and the [linux-usb follow-up, 2026-12-18](https://lore-kernel.gnuweeb.org/linux-usb/?t=20261218111657) explain the missing retry and already-queued timer. The prepared patch uses a fresh relative soft 300 µs start. Local `u_ether.c` also returns BUSY on suspend. Repeated wakeups, disconnect races and throughput remain unmeasured.
- **Confirmed in config only.** [MMU-500 prefetch errata, 2024-11-14](https://lists.openwall.net/linux-kernel/2024/11/14/1149) have a configured workaround. No evidence ties them to this rate. [Samsung and postmarketOS port notes](S22PLUS_SERVER1_IMAGE_H0_2026-12-23.md#traps-seen-elsewhere) remain board-specific.
- **Confirmed on an earlier g0q build.** In [ML034](S22PLUS_MAINLINE_ML035_BCM_ALIAS_H0_2026-11-10.md) duplicate display votes zeroed SH1 despite a valid USB request. [ML035](S22PLUS_MAINLINE_ML035_RUN_2026-11-10.md) passed that check but stopped later. Those duplicate producers are absent here. Check final votes after ICC sync.
- **Contradicted as a description of this kernel.** The [late registration proposal, 2026-09-17](https://lists.openwall.net/linux-kernel/2026/09/17/2065) schedules later cleanup. Our source has only the one late walk. The [A510 erratum and Samsung port notes](S22PLUS_SERVER1_IMAGE_H0_2026-12-23.md#useful-later) supply no measured explanation for this gap.
