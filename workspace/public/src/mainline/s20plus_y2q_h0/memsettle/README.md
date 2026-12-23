# Y2Q delayed clock test

**HF AXI is the first suspect.** The 23 December control proves a dependence on clock cleanup. The proposed outstanding AXI transaction is plausible. No captured counter identifies the master, outstanding request, NIU state or QoS starvation.

## Confirmed on the phone

| Image | Evidence |
|---|---|
| Run 15, memfix | High memory votes and matching echoes left the large set slow. The identical Android binary on CPU7 gave 134 ns at 64 MiB. |
| Run 16, Debian1 | USB login 8.90 s. First MemTotal 10,617,304 KiB. By 14.52 s it was 11,665,880 KiB. WLAN SSH ingress 4.3 MB/s. |
| Run 17, memladder | CPU5 was fast in sample 45 and slow by 46. The timestamps are starts of tests, 2.249 ms apart. The fast test itself occupied about 1.79 ms. |
| Run 18, clock bypass | Same CPU and memory test remained fast with genpd active. CPU7 at 64 MiB reached 12,515 MiB/s. The heap was released by the first memory snapshot. |
| Run 19, Debian2 | USB login 6.21 s. First MemTotal already 11,665,880 KiB. At the panel check HF AXI and display AHB were on. SF and display XO were off. No downstream reads or panel commands followed. |
| Memclk | USB login 8.15 s. All 29 callbacks cleared a local bit. The 58 short samples covered 7,255–7,971 MB/s. CPU7 later gave 750 ns and 244 MiB/s at 64 MiB. CPU0 gave 746 ns and 183 MiB/s. |

The Debian evidence supports faster heap verification. The first memory snapshots were recorded about half a second after login. The two Debian logs denied kernel-log access and contain no matched speed test. Debian2 also kept four inherited MMNOC TBU votes and exempted three display clocks ([builder](../debian2/build.py), [patch](../usb-mux/screen.patch)). Service startup controls when the heap job starts. Both used 7.2.11. The login difference alone cannot identify the cause.

**Timing correction.** Memclk finished its provider check at 262.394 ms and reached roots-done at 266.535 ms. After the fast genpd queue marker there are more samples. CPU5 sample 54 started at 279.500 ms after system-NoC sync and yielded 155 ns and 7,740 MB/s. Sample 55 started at 281.092 ms **before** aggregate-1 sync and yielded 970 ns and 199 MB/s. Both have no overlap and MCCC 365 ps. The two sample starts bound a delay of roughly 13–19 ms from the sweep, consistent with a 60 Hz frame. Averages cannot timestamp the exact stall. The first logged domain worker started after 702 ms. No frame timestamp establishes phase.

## Masters and gating

Only CPU traffic was measured directly here. An enabled branch with zero Linux references indicates a possible inherited user. It does not establish DMA. USB and mux consumers had live references at cleanup, after Linux probe. There was no complete handoff trace.

| Rank | Memclk gates | Evidence and open question |
|---|---|---|
| 1 | 14 display HF AXI | The [screen study](../../../../../../docs/reports/S20PLUS_G986N_SCREEN_CONSOLE_H0_2026-12-23.md) found firmware autorefresh configured every second sync pulse. Picture retention can hide stopped scanout. SF and display XO never appeared live. |
| 2 | 12 GPU SNOC DVM and 13 GPU MEMNOC | Both had no references. The SMMU lists them. No GPU workload was shown. The SMMU report of zero preserved streams does not rule out bypass traffic. |
| 3 | 2–5, 23–28 UFS and aggregate branches | The loader just used storage. Gate 28 is PHY AXI, gate 27 aggregate PHY AXI. No native UFS driver or pending transfer evidence. Run 8 was sampled after the sweep. |
| 4 | 15, 17–20 PCIe translation and reference paths | RC0 was collapsed on the later run 8 sample. A TBU vote is weak evidence for an active endpoint. |
| 5 | 1, 6–11, 16, 21–22 and 29 | USB superspeed auxiliaries, QUP, PRNG, NPU config and boot ROM. Active USB2 and mux references survived. The SDCC2 temporary XO reference released no gate. |

**Checked locally.** In 6.18 sm8250.dtsi 4671–4672 and 4695 tie the display to these clocks. Interconnect sm8250.c 537–551, 1167–1171 and 412–418 route MDP0/1 through MMSS HF to GEM and LLCC. CPU and GPU also reach LLCC (367–375 and 402–410). UFS goes through aggregate-1 and system NoC (82–88 and 608–615). Shared routes permit interference but do not prove a blocked fabric. The system-NoC after sample was fast. Three NoC providers still had pending sync and the memory floor remained high. See interconnect/core.c 1197–1225.

* Samsung gcc-kona.c 1896–1936 uses BRANCH_HALT for HF and SF, with critical display XO. Its clk-branch.c 71–100 normally polls branch halt up to 200 times. Upstream gcc-sm8250.c 1294–1331 instead uses BRANCH_HALT_VOTED for both AXI gates. Linux clk-branch.c 62–90 waits 10 µs on a voted disable. Neither branch test certifies an empty bus.
* The IYC2 distribution's sde_encoder.c 2587–2606 avoids scheduling idle shutdown during autorefresh. In sde_encoder_phys_cmd.c 1873–1908 sequence 1 disables refresh with TE isolated and polls frame completion. sde_vbif.c 59–117 forces a client clock on, requests XIN halt, waits for acknowledgement, then releases halt and the forced clock. This is a plane operation. It does not establish that every GCC disable must issue a halt.
* Samsung adreno.c 1690–1756 handles pending GBIF traffic and halt acknowledgements. ufs-qcom.c 832–833 disables lane clocks on an inactive link. The downstream msm_bus_noc_rpmh.c priority, limiter and sideband timeout logic gives no specific SM8250 erratum for this slowdown. There is no new halt, reset, interconnect, rate, voltage or panel programming in these packs.

## Reproduction and interpretation

[build_settle.py](build_settle.py) takes setup, build, then package and check separately for each of a, b and c. Use the dedicated VM lock and run builds serially. The board and matching model share the same policy. Each pack has the same kernel, RAM filesystem, six board inputs, login identity and witness. Distinguish the packs by the loader arguments and archive hashes.

| Pack | Loader option | Meaning |
|---|---|---|
| A | `y2q_settle=40` | Normal sweep. Read continuously for 40 ms per callback. No exclusions. |
| B | `y2q_keep=gcc_disp_hf_axi_clk` | Skip HF AXI alone. No settle or restoration. |
| C | `y2q_keep=*,!gcc_disp_hf_axi_clk,!gcc_disp_sf_axi_clk,!gcc_disp_xo_clk` | Keep everything except those three. Normal CCF checks still apply. Only HF was live on memclk. |

A comma list exempts exact names from both passes. The wildcard means keep all except each named exception. Invalid syntax, duplicate parameters or a duration outside 0–40 ms bypass cleanup. A misspelled but well-formed name cannot match a clock. Check Y2Q_SWEEP and Y2Q_KEEP. The display-only control skips even the non-display temporary parent path.

A records Y2Q_GATE pre, first post, minimum and final MB/s. low_us is the first three-sample confirmation time relative to that window. A noisy minimum alone does nothing. With a baseline of at least 1,000 MB/s, three final positive scans below one quarter trigger one reversal. The newest cleared clock is enabled first. Earlier cleared gates follow in reverse order until three consecutive scans reach half the baseline. Check every Y2Q_RESTORE rc, on and last value. A failed enable does not force a retry. Successful CCF references stay held. The rest of the sweep continues. A 3.2 s budget ends extra waits and restoration, excluding time inside provider calls. Read Y2Q_GATES for elapsed time and timeout. The first restored clock might release a shared parent or an older stall.

**Offline checks.** Replaying all 29 observed names through the compiled filter with the three actual loader strings selected 29, 28 and 1 respectively. In a host timing model the same sampling code ignored a single low result and a missing reading, caught a drop between gates, recovered on the fifteenth reverse enable, and took 2.323 s for 29 windows plus all 29 unrecovered restores. Provider overhead and time waiting for the scheduler are unknown. Adding 2.323 s to the observed 8.15 s login gives about 10.5 s under otherwise similar conditions.

Use Y2Q_STEP through provider sync and CPUSS, Y2Q_FINE and `memlat 7 64` over SSH. Fast B and slow C with only gate 14's **name** actually gated strongly support HF dependence. Fast B alone could reflect timing. Slow B weakens the single-clock explanation. Fast C with slow A implies another gate, ordering or an interaction. If clocks recover but bandwidth stays low, a latched stall is possible. No destructive reset is attempted.

## Useful later

* [6.18 hold patch](hold-hf.patch) uses CLK_IGNORE_UNUSED to preserve the inherited HF state through cleanup. It never starts a dormant branch. It is staged only. After confirmation, take a real display consumer reference before cleanup, drain refresh and outstanding traffic, power the panel off, then drop that reference. Keep the reference on refusal.
* [MDSS 2b414a95](https://linux.googlesource.com/linux/kernel/git/torvalds/linux/%2B/2b414a95b8f7307d42173ba9e580d6d3e2bcbfce/drivers/gpu/drm/msm/msm_mdss.c) describes bandwidth before AXI enable. Checked against local msm_mdss.c 251–261, 316–322. The debug restore adds no vote, so readback and speed both matter.
* [Android MDSS 748b6dc2](https://android.googlesource.com/kernel/msm/%2B/748b6dc2a170e75f816e5734e94c74f236a02aa2/drivers/video/fbdev/msm/mdss_mdp_pipe.c) keeps client clocks running during fetch halt. Compared with local SDE and upstream dpu_vbif.c 40–65 and 198–204. [A3xx proposal, 10 June 2026](https://lists.openwall.net/linux-kernel/2026/06/10/594) drains VBIF before suspend. Compared with local A6xx GBIF code. Neither identifies a Kona defect.
* Searches of upstream, linux-next, mailing lists, postmarketOS, LineageOS, S20 family, Note20, Tab S7, S22, Tab S8, Asahi and errata yielded no matching timed loss and recovery. The evidence for this hypothesis remains local.

## Traps seen elsewhere

The [S22+ drain](../../../../../../docs/reports/S22PLUS_MAINLINE_HEADLESS_PANEL_OFF_H0_2026-12-08.md) distinguished frame progress, transfer idle and visible darkness. Its [power trial](../../../../../../docs/reports/S22PLUS_PANEL_POWER_2026-12-14.md) did not prove lower consumption. Its [server clock study](../../../../../../docs/reports/S22PLUS_SERVER2_CLOCKS_H0_2026-12-23.md) found cleanup already bypassed. Do not transfer the clock diagnosis across models.
