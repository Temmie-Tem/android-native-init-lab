# S20+ base v1.2

H0 only. The [inventory](INVENTORY.md) records the original phone evidence. See the [decision and qualification plan](../../../../../../docs/reports/S20PLUS_BASE_V1_H0_2026-12-23.md) before using the package.

## Build from a retained input set

Run from this checkout. Use a new private output directory. The private inputs contain the retained Linux 7.2.11 archive, a selected Debian 13 arm64 filesystem, station firmware, libraries and credentials, stock container and DT inputs, boot geometry, loader archive, pinned packaging tools, test binaries and VM fixtures. The manifest protects the local input snapshot. The builder never reads a sibling checkout or experiment source. Keep the input set and all outputs private.

```bash
set -eu
umask 077
n=workspace/public/src/mainline/s20plus_y2q_h0/base_v1
p=workspace/private/analysis
ref=$p/s20plus-y2q-base-v1.2-20261223
out=$(mktemp -d "$p/s20plus-y2q-base-v1.2.XXXXXXXX")
cp -a "$ref/input" "$out/"
python3 -Bu "$n/build.py" "$out" >"$out/build.log" 2>&1
python3 -B "$n/tests/audit.py" "$out" static
for i in 0 1 2 3 4; do
    python3 -B "$n/tests/slots.py" "$out" "$i" >"$out/slots-$i.log" 2>&1
done
for t in normal ssh glitch throttle hot missing p-changed p-readback high-row bw-fail l3-fail radio live adc-old steady expire freeze crash init-hang bad-row stuck-freq p-entry-off sense adc-hot lost-write wifi-fail no-udc soc-high cell-high gauge adc-sid; do
    python3 -B "$n/tests/guest.py" "$out" "$t" >"$out/$t.log" 2>&1
    rm -f "$out/vm-$t/vm.rd"
done
python3 -B "$n/tests/audit.py" "$out"
```

The builder uses the host arm64 GNU cross compiler, GNU make, dtc, OpenSSH and zstd. The VM tests need GDB Python support, nc with Unix sockets and the project fixture tools. Each test acquires vm5.lock and runs at reduced priority. Each emulator has a timeout. The loader checks RAM with the CPU stopped, comparing the input, output kernel, ramdisk and FDT. Bulk physical reads use a temporary shared sparse RAM file with GDB cross-checks at both ends. The kernel verifies and unflattens every accepted tree. Guest network peers are local and synthetic.

Each new output generates fresh SSH keys, a private link and build ID. To reproduce bytes in isolation, copy the original keys directory, link.env and candidate/build-id.h into the new directory before building. Do not deploy a replay. Only archive paths in pair.json depend on the output directory. For a rebuild, keep the pinned input and matching toolchain. After verification remove the extracted linux tree, object intermediates and per-test RAM copies. Keep the generated configs, System.map, kernel images, package, logs, client and keys.

## Integration relative to Debian3

| Area | Debian3 | Base v1 |
|---|---|---|
| Kernel | Linux 7.2.11 | Same release and identical expanded board config. The VM has its own config hash |
| DT | Station tree, loader adds global unused-clock exemption | Same sorted board DT including phandles. Final arguments are `rdinit=/init cpuidle.off=1` |
| Display | Run 23 read, hold, reread, off | Preserve inherited HF, SF, XO and four display domains locally. Hold uses the clock framework. Keep through return. No automatic panel command |
| Charging and battery | Verified off or already off before service, old ADC | Same off-only control. PM8150C conversion checks start only on explicit sense or confirmation. Cached gauge temperature cannot qualify a stay |
| CPU and cache | Conservative governor at 1804.8 / 1862.4 / 1862.4 MHz, private demand maps | Same governor with 1804.8 / 2419.2 / 2841.6 MHz normal ceilings, CPU OPP DDR and L3 requests, separate stock LLCC map |
| Protection | Kernel guardian, TSENS, power readback, entry checks | Same guardian and charger code. Cooling levels 1–5 still index the old low tables. Extension needs human confirmation, fresh readings, admission and pulses |
| Services | Debian 13, systemd, NCM, ACM, OpenSSH, nginx, PCIe WLAN | Preserved. New bounded klog and panel sense. Fresh identity. No persistent route recorder, manual performance controls or timing ladder |
| Storage | RAM root | Unchanged. Both UFS nodes explicitly disabled. BLOCK, SCSI_UFSHCD, SCSI_UFS_QCOM and PHY_QCOM_QMP_UFS off |

The four board patches cover USB and return, station, display and interconnect. Patch 05 changes the VM tree only. The station's attach, scan and join steps and SE0 admission signals remain live dependencies. The loader preserves the reserved-memory geometry. There is no kernel progress writer. The pair binds the unmodified lean diagnostic reader, which can find no current route record. Use the ACM prefix, lab status, kernel log and observed return for measurements.

## CPU policy and limits

The release already supplies the two CPU OPP bandwidth cells, EPSS L3 and RPMh providers. The CPU path ends at DDR through LLCC. The other cell selects L3. A separate CPU-to-LLCC path comes from the unused CPU BWMON node. The built-in qcom-cpufreq-hw driver in this release would own EPSS before admission, offers boost handling and does not supply that third map. Keep one owner with the proven row readback, Linux CPUFreq conservative governor, frequency QoS and ICC. No CPU regulator request, PLL programming, boost row or new supply level is added.

| Policy | Maximum MHz | Eligible DT rows | DDR / LLCC / L3 peak request at top row, kB/s |
|---|---:|---:|---|
| Little | 1804.8 | 17 | 4068000 / 9599713 / 42393600 |
| Big | 2419.2 | 18 | 8367636 / 14927527 / 51609600 |
| Prime | 2841.6 | 20 | 8367636 / 15999172 / 51609600 |

These are individual upper bounds. Actual rows must intersect the four-core firmware LUT. Peak requests use the maximum across clusters every 100 ms. The DDR request clips to 7980 MiB/s. The L3 provider checks the selected row against 1612.8 MHz. After all paths bind, only the inherited INT_MAX floors for chm_apps, qns_llcc and ebi are replaced with stock minima. Other clients and global sync remain intact. The status file distinguishes requests, ICC accounting and actual L3 selector readback. It cannot measure DDR frequency. A failed bandwidth worker removes permission for higher rows.

The sensor thread accepts high samples even in incomplete sweeps. It lowers caps at 58, 60, 62, 64 and 66 °C, holds minimum at 68 °C and recovers one level per two seconds below 54 °C only on complete samples. Two valid peaks at 70 °C or higher stop the run. After 20 s without a usable set or after five seconds without a fresh full set past that grace, the guardian requests Download. The optional hour uses stricter freshness and temperature criteria.

## Operator observations in an authorized session

Run `status`, `klog 400` and `memlat 7 64` in the lab shell. Repeat on CPUs 4 and 0. Keep raw logs private. Inspect ceilings and readbacks during load. A ceiling alone does not establish achieved frequency.

Use `panel read`. Only for `mmcx-unproven` use `panel hold` once and read again. Only after `live=1` issue `panel off` once. Require host completion and visible darkness before `panel confirm-dark`. Inspect `panel status` for fresh battery samples. Stop on any other refusal. Leave admission and heartbeat unused on the short run. In a separately authorized long session, admission requires eligibility before 540 s. Heartbeats every ten seconds must keep the last pulse younger than 30 s. Dropping pulses before the first deadline leaves the 552 s return intact. Losing eligibility after extension requests return immediately. The hard ceiling is 3552 s.

## Full battery and extended stays

The thermistor and model include the exact v1.1 PM8150C delta. It is already in the source. Do not apply the historical patch again. No battery temperature is inferred from gauge TEMP. Charge-off still requires the original two acceptable snapshots and verified readback or a verified already-off state. The latest acceptable snapshot must continue to match that off byte.

Samsung SM-G986N KOR 13 `Kernel.tar.gz` has SHA-256 `4ed0aa2f390d9d847eee313693fe8b9b726f4decefc40b3ba8fde1b64272ae6d`. In `drivers/battery_v2/max77705_fuelgauge.c` lines 474–521 the ordinary and raw SOC readers truncate to tenths and hundredths respectively and cap the results. Line 2064 concerns **scaled** capacity. The local raw ceiling of 25625 is the last count whose ordinary conversion gives 1000 before clamping. The vendor clamp itself gives no hardware maximum. Keep diagnostic SOC raw. A positive battery current, a near-zero reading and a negative reading are all possible at full load sharing. Current sign cannot certify the charge bit.

Read `status` for `power_block` even before panel confirmation. The panel's `extension` gives the first overall veto. Polls read caches. A poll across an update can pair adjacent measurement and reason samples. Check the sample number and repeat a read if needed.

| Event | Effect after extension |
|---|---|
| Mode mismatch after verification, unverified initial write or hot battery | Danger return even during the short stay. No charger write retry |
| `charger-read`, `charger-state`, `mode`, `mode-unverified`, `gauge-read`, `status-bits`, `soc`, `voltage` | No grace for a bad required row. Status bit 1 is POR and bit 3 is battery absent. Cell window is [3.10, 4.35) V |
| `stale` or `telemetry-read` | The last complete row must be younger than two seconds. Only after fresh required checks pass may a missed current or cached TEMP retain that deadline. Poll again after 500 ms. IIN alone may be unknown |
| Battery conversion failure | Individual conversions have the existing spare budget. One failed sweep withdraws validity. Use a fresh 10–40 °C reading, inclusive |
| CPU heat or loss | A complete set must be younger than 700 ms. Any nonzero cooling or valid set reaching 58 °C vetoes extension. No change to the separate 70 °C stop |
| Heartbeat or WLAN loss | No direct radio gate. A pulse must be younger than 30 s. One miss at 10 s spacing fits, two leave no margin. Use USB SSH for pulses. The station's DHCP client exits after binding, so a subnet change or lease expiry can strand WLAN |

The guardian checks about every 100 ms. A veto seen after 552 s ends the extension. It cannot resume. Before then a non-danger veto prevents admission or extension while present. Admit before 540 s. Stay below the cooling threshold during the hour study.

### Replay

Run `python3 -B tests/replay.py RAW_LOG_ROOT CLIENT_LOG_ROOT` from this directory with a private temporary directory in this worktree. The program reads the four original sample sets and corresponding client logs in place. It compiles the production predicate and time checks into a host fixture and cross-compiles it for arm64. It checks every 16-bit SOC, voltage and status word independently, then simulates the heartbeat clock for an hour. The simulated clock tests admission at 540 s and stops accepting pulses at 3552 s.

Status samples are deduplicated by gauge sequence. Their rounded timestamps cannot establish exact sample age. The replay assumes fresh clocks and valid unlogged charger fields. Kernel-only logs supply a separate power subset. For panel-only rows, missing fields are set to a healthy full-charge point and cooling follows the reported veto. These projections cannot establish a continuous hour.

### Source checks for v1.2

Live searches on 24 December 2026 covered the gauge driver, board ports and related errata. No external code was used. These sources complement the pinned Samsung archive.

- **Confirmed locally.** [Linux MAX77705 hwmon, 6.18](https://docs.kernel.org/6.18/hwmon/max77705.html) distinguishes chip input and system currents. Our 7.2.11 hwmon source and Samsung lines 790–805 agree on 125 µA per input count. The signed battery value is a different register. `status` marks a missing or high-bit input word unknown without making that an admission test.
- **Confirmed locally.** [The 2016-09-25 RepSOC and VFSOC discussion](https://lists.openwall.net/linux-kernel/2016/09/25/208) identifies different capacity sources. Our 7.2.11 `max17042_battery.c` lines 335–343 select by current sensing and drop the fractional byte. Its POR bit and the battery-absent bit in `max17042_battery.h` agree with the existing mask. Samsung lines 277–296 likewise check bit 3. The observed 0080 sets neither veto. No claim about the meaning of bit 7 is needed.
- **Plausible future port.** The [Tab S7+ linux-next series, 2026-12-21](https://lkml.iu.edu/2612.2/12554.html) includes an [external temperature channel](https://lkml.iu.edu/2612.2/12552.html). Compared with local 7.2.11 lines 121–127 and Samsung lines 353–366, the generic TEMP path lacks run 29's freshness evidence. Test this proposal separately before changing ownership.
- **Contradicted locally.** Treating 100% as a hard raw maximum conflicts with runs 27, 29 and 31. The [MAX77705 binding discussion, 2025-01-17](https://lists.openwall.net/linux-kernel/2025/01/17/576) also separates charger and gauge. Neither MAX77705 support elsewhere nor another phone's capacity scaling certifies this image.

## Retained v1 evidence

The following details apply to the original base v1, before the thermistor and SOC fixes.

**Run 24 solved.** Base, LLCC and L3 steps ended on incomplete TSENS sweeps at 38.3, 39.5 and 39.1 °C. Masks 0200, 0100 and 0400 identify channels 10, 9 and 11. Each next sweep was complete. The old step guard labelled all three “thermal” independently of the cached 29.8 °C battery value. That interface is gone. Partial sweeps can tighten cooling but cannot relax it. Caps fall from 58 °C to minimum at 66 °C. Two 70 °C peaks or sustained sensor loss still stop the run.

Private output is `workspace/private/analysis/s20plus-y2q-base-v1-20261223/`. Keys, link.env, connect.sh and checks.json sit beside packaged/.

| File | SHA-256 |
|---|---|
| packaged/AP.tar.md5 | `f52ba33a9972f89e914a8d61ec56c34f49dfedd3b25326b6cc2a84266faca216` |
| packaged/pair.json | `a1952518e39b3643b6bde5b83a2fb26d5a3cf6765c4aabd1e927ad89ecc54393` |

The baseline clock and CPU comparisons refer to the original tests. The optional ADC path now uses PM8150C. The current artifacts and review are in the linked report.

## Source checks and leads

Public searches on 2026-12-23. Only local retained inputs built the image. Dates below are publication months or source revisions. The undated port links are discovery leads as observed on that date.

| Evidence | Local comparison and limit |
|---|---|
| [SM8250 OPP proposal, Nov 2021](https://lkml.iu.edu/2111.1/03919.html), [EPSS L3 cells, Jun 2023](https://lkml.iu.edu/2306.2/01904.html) | Confirmed in 7.2.11 sm8250.dtsi and the compiled board. Two bandwidth cells, one L3 specifier cell. No third LLCC field |
| [CPU7 correction, Mar 2025](https://lkml.iu.edu/2503.1/00099.html), [3091.2 MHz addition, Mar 2026](https://lkml.iu.edu/hypermail/linux/kernel/2603.0/13467.html) | Both 1747.2 and 3091.2 MHz occur in our DT. Applicability of the latter to this phone is contradicted by the stock maximum. It is excluded |
| [Kona vendor DT, c4540b8e](https://android.googlesource.com/kernel/msm/%2B/c4540b8ee30c18988bab093454636b0c3bf1aa94/arch/arm64/boot/dts/qcom/kona.dtsi) | Compared the two bandwidth monitors and 7980 memory point to the retained Samsung maps and run 24. The policy is a table follower, separate from the vendor governors |
| [Samsung common split, 2025-09-05](https://lists.openwall.net/linux-kernel/2025/09/05/1791), [S20 FE discussion, 2025-08-15](https://lists.openwall.net/linux-kernel/2025/08/15/1804) | Confirmed common include in our board. S20, S20 FE, Tab S7 and Note20 family membership cannot establish y2q supplies or panel timing |
| [RB5 idle regression, Oct 2022](https://lkml.iu.edu/2210.2/07208.html), [QMP clock fixes, Feb 2024](https://lkml.iu.edu/hypermail/linux/kernel/2402.0/07851.html) | Compared boot arguments and the three SM8250 UFS PHY clocks in 7.2.11. No y2q idle erratum established. Keep idle off and storage separate |
| [SM8450 duplicate producers, Aug 2024](https://lkml.iu.edu/2408.0/03077.html) | Compared with the local S22+ ML035 findings. Runs 21 and 22 contradict a missing CPU vote as the cause of the large S20+ collapse |
| [linux-next clock options, 6cad6b4a](https://kernel.googlesource.com/pub/scm/linux/kernel/git/next/linux-next/%2B/6cad6b4a3d7827900ef4a1a140ddf4c34df2fd91/drivers/clk/qcom/Kconfig), [Apple CPUFreq, 2022-11-28](https://lkml.iu.edu/2211.3/03766.html) | Survey only. Compared CLOCK and CPUFreq ownership to the local config. Neither establishes a y2q handoff fix |

Later port comparisons, retrieved 2026-12-23 and unverified on y2q, include [postmarketOS SM8250](https://github.com/jian45154/redmi-k30-pro-postmarketos), [LineageOS S20 FE](https://github.com/LineageOS/lineage_wiki/blob/main/_data/devices/r8q_variant1.yml), [Tab S8](https://github.com/kubierend/sm-x700-linux), [Tab S8+](https://github.com/aaronsb/sm-x800-linux) and [Asahi](https://asahilinux.org/2026/06/progress-report-7-1/). Searches of lore and mirrors for CPUFreq readout, boost and core count led to checking qcom-cpufreq-hw.c in the retained release. No patch from a search result was applied.
