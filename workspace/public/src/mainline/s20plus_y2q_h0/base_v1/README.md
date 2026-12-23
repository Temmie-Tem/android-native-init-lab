# S20+ base v1

H0 only. The [inventory](INVENTORY.md) records the original phone evidence. See the [decision and qualification plan](../../../../../../docs/reports/S20PLUS_BASE_V1_H0_2026-12-23.md) before using the package.

## Build from a retained input set

Run from this checkout. Use a new private output directory. The private inputs contain the retained Linux 7.2.11 archive, a selected Debian 13 arm64 filesystem, station firmware, libraries and credentials, stock container and DT inputs, boot geometry, loader archive, pinned packaging tools, test binaries and VM fixtures. The manifest protects the local input snapshot. The builder never reads a sibling checkout or experiment source. Keep the input set and all outputs private.

```bash
set -eu
umask 077
n=workspace/public/src/mainline/s20plus_y2q_h0/base_v1
p=workspace/private/analysis
ref=$p/s20plus-y2q-base-v1-20261223
out=$(mktemp -d "$p/s20plus-y2q-base-v1.XXXXXXXX")
cp -a "$ref/input" "$out/"
python3 -Bu "$n/build.py" "$out" >"$out/build.log" 2>&1
python3 -B "$n/tests/audit.py" "$out" static
for i in 0 1 2 3 4; do
    python3 -B "$n/tests/slots.py" "$out" "$i" >"$out/slots-$i.log" 2>&1
done
for t in normal ssh glitch throttle hot missing p-changed p-readback high-row bw-fail l3-fail radio live adc-old steady expire freeze crash init-hang bad-row stuck-freq p-entry-off sense adc-hot lost-write wifi-fail no-udc; do
    python3 -B "$n/tests/guest.py" "$out" "$t" >"$out/$t.log" 2>&1
    rm -f "$out/vm-$t/vm.rd"
done
python3 -B "$n/tests/audit.py" "$out"
```

The builder uses the host arm64 GNU cross compiler, GNU make, dtc, OpenSSH and zstd. The VM tests need GDB Python support, nc with Unix sockets and the project fixture tools. Each test acquires vm6.lock and runs at reduced priority. Each emulator has a timeout. The loader checks RAM with the CPU stopped, comparing the input, output kernel, ramdisk and FDT. Bulk physical reads use a temporary shared sparse RAM file with GDB cross-checks at both ends. The first shard here used GDB throughout. The kernel verifies and unflattens every accepted tree. Guest network peers are local and synthetic.

Each new output generates fresh SSH keys, a private link and build ID. To reproduce bytes in isolation, copy the original keys directory, link.env and candidate/build-id.h into the new directory before building. Do not deploy a replay. Only archive paths in pair.json depend on the output directory. For a rebuild, keep the pinned input and matching toolchain. After verification remove the extracted linux tree, object intermediates and per-test RAM copies. Keep the generated configs, System.map, kernel images, package, logs, client and keys.

## Integration relative to Debian3

| Area | Debian3 | Base v1 |
|---|---|---|
| Kernel | Linux 7.2.11 | Same release and identical expanded board config. The VM has its own config hash |
| DT | Station tree, loader adds global unused-clock exemption | Same sorted board DT including phandles. Final arguments are `rdinit=/init cpuidle.off=1` |
| Display | Run 23 read, hold, reread, off | Preserve inherited HF, SF, XO and four display domains locally. Hold uses the clock framework. Keep through return. No automatic panel command |
| Charging and battery | Verified off or already off before service, old ADC | Same off-only control. Debian4 conversion checks start only on explicit sense or confirmation. Cached gauge temperature cannot qualify a stay |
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
