# SM8250 memory and CPU experiment

This is the 6.18 RAM SSH image with the single [HF AXI exemption](../memsettle/hold-hf.patch). There is no global clock bypass, settle sweep, restore experiment, boot timing pool or device-probe trace. The inexpensive stock MCCC read and the delayed CPUSS slice check remain. The exemptions for the other display clocks and power domains in Debian2 are absent.

## Lab commands

Use the existing lab login. Wait for the heap pass and the worker at 18 s. Check that charging is off, cooling is zero, paths are present and the mode is off. A shell already past 25 s needs no extra delay.

```sh
uptime
status
memrun 7 64
memrun 4 64
memrun 0 64
status
```

Run the three series separately. Start with CPU7. The second argument is the largest working set in MiB. [memrun](memrun) runs the unchanged [memlat](../memfix/memlat.c) and prints status before and after each measurement. Compare the 65536 KiB lines between matching begin and end markers. A missing end, a discard, thermal intervention, a failed write or an expired lease invalidates that sample. Stop the sweep if the status shows a failed path. For a single manual window use the same fixed names from the table below.

```sh
echo l3 > /sys/kernel/y2q_step
/bin/busybox sleep 1
status
memlat 7 64
status
echo off > /sys/kernel/y2q_step
```

Wait for step and applied to agree before measuring. The file accepts only fixed commands from the lab UID. No frequency, register or duration input exists. A second nonzero request while one is active or being withdrawn is refused. The final off is also the manual cancel. It restores the ordinary governor and demand-following bandwidth worker.

## Independent comparisons

| Mode | LLCC MiB/s | DDR MiB/s | L3 MHz | Little, big, prime ceilings MHz |
|---|---:|---:|---:|---|
| off | Samsung table | Samsung table | Samsung table | 1804.8 / 1862.4 / 1862.4 |
| base | 12298 | 5931 | 1228.8 | same |
| llcc | 14236 | 5931 | 1228.8 | same |
| ddr | 14236 | 6881 | 1228.8 | same |
| l3 | 14236 | 6881 | 1612.8 | same |
| cpu | 14236 | 6881 | 1612.8 | 1804.8 / 2419.2 / 2841.6 |
| opp | Samsung table | DT peak, capped at 7980 | DT peak divided by bus width | same stock ceilings |

The last off repeats the initial control. Between base and cpu each adjacent row changes one variable. Compare opp separately as an automatic policy. BusyBox sleep allows the worker to run after a request. Votes follow CPU requests every 100 ms outside the fixed windows. The governor stays conservative. A ceiling is permission to increase frequency. Check peak_kHz for the highest sampled request and lut_max_kHz for eligible limits. Neither measures completed core cycles.

Every nonzero mode expires after 30 s. A delayed work item, the policy worker and the high-row admission check independently check the deadline. A missing complete sensor sweep, stale health, cooling or a thermal stop withdraws eligibility. A new trial cannot start at or after 510 s. Cooling always indexes the original low rows. A provider that stops responding can prevent physical withdrawal. The CPU guard and PID 1 do not wait for ICC. A rejected L3 readback disables further writes to that selector. Check bw_rc, amc_error, readback and the return to off. No CPU mode bypasses cooling to finish a sample.

## Evidence and open questions

**Confirmed by operator, 23 December.** B kept only HF AXI and gated 28 other leaves. C gated HF alone. CPU7 at 64 MiB went from 245 MiB/s and 759 ns in C to 12,663 MiB/s and 194 ns in B. CPU0 went from 182 to 4,621 MiB/s. This isolates HF in the inherited-display configuration. Outstanding transactions remain an explanation without a direct counter. Remove the hold after a panel owner takes its own reference before cleanup, stops refresh, verifies transfer drain and panel shutdown, releases the reference and demonstrates fast memory after the gate closes.

**Old vote.** Run 15's special [voter](../memfix/voter.inc) deferred four BCMs. Its inherited X/Y readbacks were SH4 1074/2148, SH0 3192/5000, MC0 4729/7408 and ACV 0/8. Its finite-floor stages reached SH0 60/12895 and MC0 88/9213. This was a different kernel from B. In the ladder family the regular client maximum at 1,862.4 MHz was LLCC 12,895,387 and DDR 6,219,104 kB/s plus L3 39,321,600 kB/s. The aggregate and initial peak floor were both 2,147,483,647 kB/s for the two memory paths. MCCC at 365 ps implies about 2.74 GHz. An L3 client vote and selector are distinct from the LLCC fabric vote.

**Inferred from measured auxiliary data and source.** With that floor in each bucket, SH4, SH0 and MC0 each clamp X/Y to 16383/16383. ACV requests 0/8. The floor cannot wrap to zero. The old captures did not read back B's individual BCM words. A fast DRAM clock alone gives no CPU throughput guarantee. In the S22+ comparison the operator supplied, CPU memory votes changed throughput from 2,855 to 16,338 to 19,486 MiB/s and withdrawal returned it to 2,846. [That build](../../../../../../docs/reports/S22PLUS_SERVER2_CLOCKS_H0_2026-12-23.md) lacked CPU OPP interconnects. This mechanism does not explain the S20+ HF result.

**Plausible residual limit.** 12,663 MiB/s is 12.37 GiB/s or 13.28 GB/s, about 60.6% of Android's 21.9 GB/s. At equal bytes per cycle, scaling 1,862.4 to 2,841.6 MHz predicts 20.26 GB/s. At fixed cycles per hop 194 ns becomes 127 ns. Those are sensitivity estimates. Android measured 134 ns. CPU0 already matches or exceeds its stock stream result. Prime frequency and the 1,228.8 versus 1,612.8 MHz L3 ceiling deserve attention first. Clock residency, governor ramp, cache misses, prefetch and concurrency are unresolved. Compare the ddr→l3 and l3→cpu pairs on the phone. A flat result with unchanged sampled CPU speed cannot exclude CPU frequency.

## What changes the votes

* In 6.18 interconnect/core.c 273–299 and 1058–1084 and qcom/icc-rpmh.c 56–135, an unsynced provider can override every client request. Once all three consumers bind, [the patch](step.patch) replaces only untouched INT_MAX initial constraints on chm_apps, qns_llcc and ebi under the core's bandwidth lock. It uses the earlier shared minima of 2,288 and 762 MiB/s and zero initial average. All actual clients still aggregate. No global sync, BCM deferral or direct RPMh write is added.
* [The status code](bcm.inc) records X/Y after active command submission. These are local encoded commands, separate from client readback, floor and aggregate. SLEEP and WAKE can differ because the LLCC monitor path uses tag 3. At fixed base, expect SH0 Y 12895 and MC0 Y 9213. At llcc expect SH0 Y 14927. At ddr expect MC0 Y 10689. Larger clients can mask these transitions. SH4 follows the larger CPU request too. ACV remains 8. MCCC and L3 are the two hardware frequency indicators available. A successful batch is no direct measurement of fabric service.
* The Samsung cpu4 maps across all six DTs support the fixed DDR and LLCC values. The operator's Android dd result also reached 6,881 and 14,236 with bw_hwmon and mem_latency. The table values are converted as MiB/s following the local stock devbw driver. The four newer stock maps list 1,612.8 MHz for prime L3. Two older maps end at 1,382.4. This phone measured 1,612.8 under Android. The high step requires that exact EPSS LUT row. CPU levels require increasing nonzero firmware entries, core-count field 4, the matching board frequency, no turbo property and the stock cap. There are no voltage writes.
* CPU OPPs in sm8250.dtsi 110–111 and 380–666 carry **two** bandwidth values. The CPU→DDR path passes LLCC. The independent CPU→LLCC client is described at the CPU BWMON node. CPU0, CPU4 and CPU7 have 17, 18 and 20 rows. Their highest DDR/L3 pairs are 4,068,000/42,393,600 and twice 8,368,000/51,609,600 kB/s. The automatic trial limits DDR to 8,367,636 kB/s (7,980 MiB/s shared stock bound). It takes the maximum applicable request across domains and retains the separate Samsung LLCC mapping.
* Upstream qcom-cpufreq-hw.c 76–129, 218–265 and 663 can bind OPP paths and update them on frequency transitions. It would compete with the current EPSS owner. The existing y2q policy retains LUT filtering, readback and independent failure handling. Upstream osm-l3.c supports the SM8250 performance-state selector. We retain its bounded, checked variant. The built-in OPP mode uses the actual DT pairs via the existing ICC worker. It does not load a second frequency driver.
* Both BWMON descriptions exist (sm8250.dtsi 4022–4140). The 6.18 driver matches their fallback compatibles in soc/qcom/icc-bwmon.c 863–865. CONFIG_QCOM_ICC_BWMON and CONFIG_ARM_QCOM_CPUFREQ_HW stay off. Monitor thresholds, IRQ clearing, coordination with manual requests and stock ceilings need separate testing. After a successful automatic comparison, prefer one CPU owner and demand-driven ICC with verified low-load withdrawal.

## Useful later

* The [November 2021 SM8250 OPP proposal](https://lkml.iu.edu/2111.1/03919.html) and [June 2021 EPSS L3 proposal](https://lkml.iu.edu/2106.0/02127.html) match the local DDR/L3 pairing and 32-byte L3 width. [CPUFreq bandwidth integration, 27 May 2020](https://lists.openwall.net/linux-kernel/2020/05/27/1665) was checked against the local 6.18 driver.
* The [BWMON threshold proposal, 7 December 2026](https://lists.openwall.net/linux-kernel/2026/12/07/1072) concerns response speed. Compared with the local driver. No phone BWMON IRQ trial. Searches of upstream, linux-next, mailing lists, postmarketOS, LineageOS, Samsung S20, S20 FE, Note20, Tab S7, S22, Tab S8, Asahi and A77 errata did not establish a transferable performance ceiling.

## Traps seen elsewhere

The [S22+ BCM alias](../../../../../../docs/reports/S22PLUS_MAINLINE_ML035_BCM_ALIAS_H0_2026-11-10.md) could zero a shared vote. SM8250 has one registration each for these BCMs. Its set callback still discards commit status. Check the captured command and real speed together. The [S22+ throughput study](../../../../../../docs/reports/S22PLUS_SERVER_THROUGHPUT_H0_2026-12-23.md) also shows why a USB transfer rate or one extra Kconfig switch cannot stand in for a matched memory test.
