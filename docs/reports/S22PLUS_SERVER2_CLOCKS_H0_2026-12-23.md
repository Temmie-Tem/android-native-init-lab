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

## Useful later

- **Confirmed in source and VM.** The [clock diagnostic patch, 2023-03-06](https://lists.openwall.net/linux-kernel/2023/03/06/745) distinguishes the two branches. [Clock tracing, 2023-04-11](https://lists.openwall.net/linux-kernel/2023/04/11/1397) suggests how to observe a different kernel. Local tracepoints exist. A disable trace precedes the callback, so check hardware state too.
- **Confirmed in local bindings only.** [linux-next 53582489](https://kernel.googlesource.com/pub/scm/linux/kernel/git/next/linux-next/%2B/5358248961ae23f7253d010ddfde1cfd2556ce22/Documentation/devicetree/bindings/interconnect/qcom%2Cmsm8998-bwmon.yaml) and [SDM845, 2022-07-20](https://lists.openwall.net/linux-kernel/2022/07/20/1306) distinguish CPU and LLCC monitors. Validate Waipio resources independently.
- **Plausible, untested on g0q.** [SM8350 OPP votes, 2026-10-16](https://lists.openwall.net/linux-kernel/2026/10/16/550) couple L3, LLCC and DDR. Check the local EPSS LUT before any OPP experiment. [GCC CX proposal, 2026-09-24](https://lkml.rescloud.iu.edu/2609.3/00872.html) includes both SoCs. Recheck PM on an upgrade.

## Traps seen elsewhere

- **Confirmed on an earlier g0q build.** In [ML034](S22PLUS_MAINLINE_ML035_BCM_ALIAS_H0_2026-11-10.md) duplicate display votes zeroed SH1 despite a valid USB request. [ML035](S22PLUS_MAINLINE_ML035_RUN_2026-11-10.md) passed that check but stopped later. Those duplicate producers are absent here. Check final votes after ICC sync.
- **Contradicted as a description of this kernel.** The [late registration proposal, 2026-09-17](https://lists.openwall.net/linux-kernel/2026/09/17/2065) schedules later cleanup. Our source has only the one late walk. The [A510 erratum and Samsung port notes](S22PLUS_SERVER1_IMAGE_H0_2026-12-23.md#useful-later) supply no measured explanation for this gap.
