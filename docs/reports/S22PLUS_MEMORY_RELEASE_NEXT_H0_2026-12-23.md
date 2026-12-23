# S22+ FYG8 · memory after RDX · offline H0 · 23 December 2026

| Rank and candidate | Gross MiB | Evidence for release | If wrong (inferred) | Exact DT delta, hex base/size | Existing probe target, 4 KiB pages |
|---|---:|---|---|---|---|
| 1 · Mixed-node hole | **44** | Best. Exact stock gap outside the UEFI PIL reservation | Abort or silent DMA corruption. Edge error hits secure CDSP or video | `80c00000/04600000 → 80c00000/00600000 + 83e00000/01400000` | **11,264** in `81200000–83e00000` only |
| 2 · SLPI tail | **2** | Good Android fit, conflicting UEFI CORE profile | Sensor firmware overwrite, fault or restart | `88000000/01900000 → 88000000/01700000` | **512** in `89700000–89900000` only. Hold for CORE evidence |
| 3 · Inherited XBL dump | 1.5 | Stock gap, explicit UEFI dump label | Lose dump or corrupt pages at reset | Delete `80640000/00180000` | 384, hold for dump lifetime |
| 4 · Inherited XBL SC | 0.25 | Same UEFI dump extent | Same risk through last page before AOP | Delete `807c0000/00040000` | 64, separate from rank 3 |
| 5 · RMTFS | 2.5 | Stock buffer elsewhere, PIL overlap and VMID unresolved | Modem shares allocator pages, stale writes or denied access | Delete `9fd00000/00280000` | 640, hold for assignment and reset evidence |
| 6 · CVP, then camera LX7 | 7 + 8 | Weak. Stock clients and PIL reservation | Media DMA collision or accelerator reset | Separately delete `9ee00000/00700000`, `9f500000/00800000` | 1,792 then 2,048, hold for each owner |
| 7 · CDSP | 32 | Weak. Full firmware footprint | Compute DSP fault or memory corruption | Delete `89900000/02000000` | 8,192, hold for DSP shutdown and AP access |
| 8 · Entire SLPI | 25 | Weak. Includes rank 2 | Sensor loss, firmware crash or stale DMA | Delete `88000000/01900000` | 6,400, hold for both profiles |
| 9 · ADSP group | 46 | Weak. Inside 59 MiB audio image | Audio or PMIC messaging loss, crash | Delete `85200000/00500000`, `85700000/00700000`, `85e00000/02100000`, `87f00000/00100000` | 11,776 across `85200000–88000000`, hold for full owner |
| 10 · MPSS | 306 | Very weak. Exact UEFI and stock modem target | Access fault, silent corruption or modem/system reset | Delete `8bc00000/13200000` | 78,336, hold for independent firmware, DMA and reset evidence |
| Keep · QHEE BSP, hypervisor | 6 + 1 | UEFI VM PIL covers both | Stage-2 fault or VM corruption | Delete `e0000000/00600000`, `e0a00000/00100000` respectively | No test while VM ownership is open (1,536 / 256) |
| Keep · TUI tail | 3.94921875 | Same VM PIL, shifted transport layout | VM or dump corruption | `e0b00000/04af3000 → e0b00000/04700000` | No test (1,011) |
| Keep · TUI QRTR, ring, bounce | 0.03515625 + 0.015625 + 1 | Same VM PIL | IPC, block ring or DMA corruption | Delete `e55f3000/00009000`, `e55fc000/00004000`, `e5600000/00100000` respectively | No test (9 / 4 / 256) |

**Decision.** Only the 44 MiB split merits the next isolated DT comparison on present evidence. **No additional span has proved safe.** Ranks describe research priority. Deletions on held rows specify geometry only. The 62.25 MiB comprises ranks 1–5 and the three Keep rows. Never add the SLPI tail twice. The earlier whole-node ranking excluded the mixed node ([RDX](S22PLUS_DT_RECLAIM_RDX_H0_2026-12-23.md):384–401).

**Evidence.** M = measured in files or historical runs, S = source-derived, I = inferred, U = unknown. Hex ranges include the start and exclude the end. Each `base/size` means `reg = <0 0xBASE 0 0xSIZE>` under `/reserved-memory`. Preserve `no-map`.

The split keeps the original low node and phandle, adds `memory@83e00000` with no consumer and preserves 7 MiB video plus 13 MiB ADSP above the hole. Never just shrink away the upper 20 MiB. Delete means remove the child and its symbol, plus only the corresponding disabled remoteproc's `memory-region` if present. ADSP's outer two children are `g0q-retained-0` and `-1`. Keep those clients disabled.

## Source key

- Under `workspace/private/outputs/`, **S.dts** and **A.dts** denote line numbers from `dtc -q -I dtb -O dts` 1.7.2 on `rdx-h0/inputs/live.fdt` and `rdx-pair/A/loader/source/blob/dtb`. **L** is that loader's `source/`. **C**, **Y** are `rdx-h0/inputs/kernel/.config` and `System.map`. Y lines locate functions in the matching `vmlinux`. M — hashes match [Regions](S22PLUS_DT_RESERVED_REGIONS_2026-12-20.md):225–236 and RDX:25–41. A's embedded config and retained reconstructed Image compare byte-for-byte.
- **K** = `/mnt/android-lab-sd/work/s22plus_fyg8_kernel_build_p290_2ec2bbae/kernel_platform/msm-kernel`. **G** = sibling `common`. **PAS** = K/`drivers/remoteproc/qcom_q6v5_pas.c`, **MDT** = K/`drivers/soc/qcom/mdt_loader.c`. **Modem** = [docs/GOAL_S22PLUS_MODEM.md](../GOAL_S22PLUS_MODEM.md). Source explains mechanisms. Shipped PAS and MDT module hashes match `docs/module-map/s22plus-fyg8/inventory.tsv:105,172`.
- **Uefi** = `/mnt/android-lab-sd/extract/bl-fyg8/uefi.elf`. Count **uefiplat.cfg** from `[Config]` at file offset `0x4803c`, **uefipil.cfg** from `[PIL]` at expanded offset `0x2fdbe0` in its gzip member at `0x18a210`. Other binary offsets below refer to named files under the same BL directory unless specified.

## What stock actually called System RAM

**M, historical.** Both P441 and P445 on this operator's SM-S906N/g0q/S906NKSS7FYG8 reported the same 16 PROCA ranges covering all 11 spans ([P441](S22PLUS_AUTOBOOT_WATCHDOG_P441_RUN_2026-10-20.md):14–21, [P445](S22PLUS_AUTOBOOT_PHASE_P445_RUN_2026-10-21.md):9–19, Regions:174–192,220–221). These were experimental vendor-kernel boots, including a [diagnostic kernel](S22PLUS_AUTOBOOT_WATCHDOG_P441_H0_2026-10-20.md):18–21. The separate [October 27 Android FDT](S22PLUS_FYG8_ABL_DT_HANDLING_H0_2026-10-27.md):3–6,201–221,228–249 supplies the stock geometry. Neither experiment is a pristine retail allocator trace.

**S.** G/`security/samsung/proca/proca_config.c:32–47,65–75` logs inclusive resource endpoints from `walk_system_ram_res`. G/`kernel/resource.c:448–455` filters SYSTEM_RAM and BUSY. G/`arch/arm64/kernel/setup.c:235–259` labels mapped banks System RAM even with reserved children. G/`drivers/of/fdt.c:567–571,1175–1191` distinguishes disabled, NOMAP and ordinary reservations. **U for every row** — no PFN allocation, write, free or exclusive AP ownership follows. Splash, UH guest and RDX also sit inside such parents. Both observations use the same classifier.

**M, recomputed.** Banks minus enabled fixed stock NOMAP gives 16 intervals. I reconstructed the parents below from S.dts. Subtracting **all** 46 nonempty fixed stock ranges, including disabled ones, from A's in-bank reservations gives 15,936 pages. All 17 individual DT variants in the ranking round-tripped through dtc in memory. Each lost exactly its target, preserved unrelated properties and kept an empty reserve map. The 11 gaps preserved all fixed stock coverage (Regions:102–106,126–150). All endpoints are 4 KiB aligned. Alignment lists the largest common power of two of both cut edges. Neighbours are the first bytes exposed by extending either side one byte or one page.

| Released span | Stock RAM parent | Alignment | Immediately below / at exclusive end |
|---|---|---:|---|
| `81200000–83e00000` | exact | 2 MiB | secure CDSP heap / video |
| `89700000–89900000` | exact | 1 MiB | stock SLPI / CDSP |
| `80640000–807c0000` | `80640000–80800000` | 256 KiB | XBL DT log / inherited SC |
| `807c0000–80800000` | same | 256 KiB | inherited dump / AOP image |
| `9fd00000–9ff80000` | `9fd00000–a6e00000` | 512 KiB | LX7 / no adjacent A reservation, next SC at `a6e00000` |
| `e0000000–e0600000` | `b0200000–e0600000` | 2 MiB | no adjacent A reservation, UEFI MTE below / CPU-system VM |
| `e0a00000–e0b00000` | exact | 1 MiB | CPU-system VM / trusted UI |
| `e5200000–e55f3000` | `e5200000–e8800000` | 4 KiB | stock TUI bounce / A QRTR |
| `e55f3000–e55fc000` | same | 4 KiB | A TUI / A ring |
| `e55fc000–e5600000` | same | 16 KiB | A QRTR / A bounce |
| `e5600000–e5700000` | same | 1 MiB | A ring / no adjacent A reservation, next TZ stats at `e8800000` |

S.dts:52–73,119–155,179–261 and A.dts:673–707,753–795,813–911,941–954 give the edges. Stock's real dump and SC start at `a7d00000` and `a6e00000`. **Contrary M** — uefiplat.cfg:8–17,32–39 still calls the whole low 1.75 MiB XBL RAMDUMP (`MEM_RES`, uncached, EFI type `Conv`), and covers **all** six VM gaps with VM PIL `[e0000000,e5700000)`. The stock transport addresses are 5 MiB lower. The TUI subtraction preserves those inside the parent but says nothing about which offsets firmware uses. Size-only pools such as rbin also have low allocation windows (S.dts:279–413,466–473).

## MPSS and the DSPs at handoff

**M, pre-Linux policy.** uefiplat.cfg:16 explicitly sets `[85200000,a1400000)` (450 MiB) to **PIL Reserved**, `MEM_RES`, uncached, `Reserv`. This covers all 306 MiB between SPU-modem shared memory and CVP, the three ranked DSP extents, media and RMTFS. It excludes the 44 MiB gap **and** the first 13 MiB of stock ADSP from that label. Its SEC Debug reservation also covers RDX, which stock later freed (uefiplat.cfg:39, RDX:207–229). A firmware map entry is evidence of prior purpose, insufficient to infer either continued protection or release.

**M, load capability.** uefipil.cfg:17–43,102–112,167–177 lists **only ABL** for default loading. Retail lists FULL_ADSP and four CORE profiles bracketed by Samsung QUEST comments, omitting FULL_MODEM. Both MODEM profiles specify split `\image\modem`, subsystem 4, address override and `8bc00000/13200000`. CORE names `core_nhlos_a`. The extracted `Core_NON-HLOS.bin` is a CATE firmware volume with PIL and profile strings (LZMA at `0x78`, expanded `0x8ae1,0x9903–994a`). No matching split modem payload was found there. `xbl_config.elf`'s DTB at `0x16ea4` has SSR identities and PIL proxy votes (dtc lines 1656–1746). `hypvm.mbn` mentions HLOS-modem access and SLPI xPU setup (`0xa7c2c,0xa8607`). The loader even mentions caller overrides (expanded Uefi `0x203f80`). **U** — no early copy, reset release or hardware permission decision for these PFNs was observed. Linux exclusivity remains unproved.

**M, Linux input.** Both DTs declare `[80000000,ea000000)`, `[f1c00000,100000000)`, `[800000000,83ab00000)`, `[83b100000,83cf00000)`, `[840000000,980000000)`. Both exclude MPSS as NOMAP. Stock shows Gunyah VMID 3, initrd `[b69d4000,b7ffed74)` (S.dts:14–25,185–189,39219–39230). A uses its own linked tree, DTB at `b6000000`, initrd `[b6915000,b7917eac)` and Image runtime extent `[80ba00000,80e510000)` (A.dts:575–577,819–823, L/`.config:22–25,106–108`, L/`arch/aarch64/start.S:46–49`, `load-kernel.c:10–28`, `drivers/ramdisk-handler.c:10–47`). No usable-memory restriction found. Mainline printk confirms the 50 nodes only (Regions:37–41).

**M, actual Android startup.** FYG8 carries FYG1 CP. On July 13's 14:20 UTC report boot (R4W1-A observation kernel), Android `ueventd` supplied `/vendor/firmware-modem/image/modem.mdt` and split files. Linux reported starting modem.mdt at 7.600 s, FSG read completed at 9.087235 s, MSS up at 9.092829 s. Later stock observation found PAS bound and MPSS running. Two archived PAS mappings agree with the stock DT base and size ([CP](S22PLUS_FYG1_CP_SIGNING_AND_RECOVERY_H0_2026-11-19.md):63,126–129, Modem:123–127,252–267,349). The 09:57 log describes a different, previous boot.

**S, sequence.** Waipio PAS ID 4, `auto_boot=false`. Probe maps region 0 write-combining before any explicit start (PAS:954–980,1023–1068,1504–1518,1739–1742). K/`drivers/remoteproc/remoteproc_core.c:1815–1837,1532,1365–1400` requests firmware on the ordinary non-attach path, loads segments, then starts. PAS:461–483,625–675,753–767 and MDT:254–367,476–496 show SCM image initialization, relocatable memory setup, bounded segment copy and zero-fill, PIL record, authentication/reset and ready wait. `free_after_auth_reset` releases metadata. **All 306 MiB are required by the current layout** including 171 MiB of file-empty segments and 592 KiB of gaps (Modem:168–174).

**U.** I could not identify who requested the first start. Both sysfs and the character device can request it (`remoteproc_sysfs.c:201–207`, `remoteproc_cdev.c:34–39`). A late PIL record cannot settle preloading. Stock's first initialization clears the same 200-byte IMEM table UEFI names (uefipil.cfg:11–13, S.dts:1520–1523,1552–1555, K/`drivers/remoteproc/qcom_pil_info.c:77–106,119–159`).

**Other users.** Only MSS directly references this stock carve-out. PAS uses its second phandle for 32-bit DMA allocations from default CMA (S.dts:397–404,7644–7669, PAS:984–1004,1066–1072). Other buffers have distinct lifetimes.

- SMEM `80900000/00200000` for GLINK/SMP2P, SPU-modem `8bbe0000/00020000` and modem memshare (5 MiB on request, zero-size boot client). No fixed alias established (S.dts:107–111,179–183,7881–7906,11419–11430, Regions:124,136).
- Stock RMTFS UIO declares base zero and mapped 2.5 MiB elsewhere. A specifies client 1 and VMID 15 (A.dts:837–844). Assignment and warm-reset revocation are unproved ([RMTFS](S22PLUS_RMTFS_VMID15_RECOVERY_H0_2026-11-22.md):7–13,29–39). FS1 completed after MSS up. IPA logged a response later, before checking success (Modem:620–631).
- IPA firmware/GSI 64/40 KiB at `8b900000/8b910000`. IPA references GSI, declares 44 KiB Q6 sharing and a WLAN SMMU context. Disabled CNSS requests 32 MiB dynamically. Broadcom is enabled. Its IOVA cannot identify physical backing (S.dts:149–160,341–348,14506–14512,14559–14568,14636–14653,36332–36341).

**M, mainline A.** Four remoteprocs disabled, REMOTEPROC off, SMEM/SCM built in, RMTFS modular. A's 109-member archive has 13 modules including brcmfmac, no MDT or RMTFS module (A.dts:2487–2500,2538–2551,2796–2809,2877–2890, C:1958,2122,6919,7045–7051). Removing MPSS precludes future FYG1 boot and cellular service on this layout until restored. Current Wi-Fi uses a separate driver. Shared-service safety remains unknown.

### DSP cross-check

**M + S.** All three stock nodes enabled, same PAS pattern with auto-boot off (S.dts:7409–7423,7488–7502,7545–7559, PAS:1238–1250,1400–1412,1635–1645). I read the FAT16 directory and ELF32 headers in BL `NON-HLOS.bin`. All counted loads are relocatable. Apply `p_memsz` after subtracting the minimum load address, including the last zero-file segment (MDT:21–32,277–324,367, K/`include/linux/soc/qcom/mdt_loader.h:7–9`).

| Owner and future loss | MDT offset, valid loads, raw envelope → FYG8 destination | UEFI conflict or corroboration |
|---|---|---|
| CDSP 18 · compute/FastRPC | `0x201b000`, 16, `88900000–8a900000 → 89900000–8b900000` | Both 32 MiB. Separate 6 MiB secure heap stays (uefipil.cfg:76–86,141–151) |
| SLPI 12 · sensor hub | `0x6363000`, 22, `88000000–89700000`, unchanged | FULL 23 MiB. **CORE 25 MiB ends at 89900000** (63–73,128–138) |
| ADSP 1 · audio and stock PMIC GLINK | `0x162f000`, 24, `86300000–89e00000 → 84500000–88000000` | FULL 59, CORE 33 at `85e00000` (50–60,115–125). Rank 9 is the last 5 + 7 + 33 + 1 only |

**Timing.** The `/mnt/android-lab-sd/extract/ap-fyg8/logical/vendor.img` block starting at `0x12534000`, lines 72–75, contains early-boot writes for ADSP and CDSP. ADSP sysfs schedules work (K/`../../vendor/qcom/opensource/audio-kernel/dsp/adsp-loader.c:138–177,215–229`). A worker alone cannot exclude a userspace trigger. Historical ADSP start 6.897 s, GLINK 6.983 s, CDSP powerup in the write helper ([P319](S22PLUS_FYG8_P319_STOCK_USERSPACE_CHOREOGRAPHY_H0_2026-08-19.md):1230–1247,1288–1300). K/`drivers/soc/qcom/qdsp6v2/cdsp-loader.c:79–98,122–141` and `sensors_ssc.c:163–201,346–358` show explicit starts, including possible alternate SLPI firmware. U — exact CDSP/SLPI times, selected SLPI variant and autonomous activity through reset.

## Where image A's 8,013 MiB went

**M.** Banks minus MemTotal is **1,260,268 KiB** (8,205,312 − 6,945,044). Subtract 974,924 KiB of fixed exclusions and **285,344 KiB (278.65625 MiB)** remain. The 50 nodes total 1,093,708 KiB but 116 MiB lies outside the banks. At 41.98 s MemTotal was 6,782.2695 MiB and MemAvailable was 215,472 KiB lower. That last difference is workload and availability accounting ([Lean runs](S22PLUS_LEAN_RUNS_2026-12-23.md):48–56, Regions:10–15,29–33, Y:13866,169991).

**S → I, conditional budget.** Sizes below model normal successful allocations on this Image. Y locates the disassembled code or sized ELF object. No handset breakdown was captured.

| Outside MemTotal | KiB | Calculation and evidence |
|---|---:|---|
| `struct page` and section index | 131,136 or 132,096 | 64 populated 128 MiB sections × 32,768 PFNs × 64 bytes, including holes and NOMAP. Index adds 64 or 1,024 KiB depending on TCR_EL1.DS (C:466–475,885,1063–1068, Y:15250,155180–155181, `sparse_init+0x50–0x68`). Existing sections need no second per-page charge |
| Resident kernel | 40,576 | M 44,308,992-byte Image. 43.0625 MiB runtime including BSS less 3.4375 MiB init freed (Y:9,1250,154324,169728,237415–237416,242340) |
| Software DMA bounce pool and slots | 66,304 | 32,768 × (2,048 + 24) bytes if full SWIOTLB default obtained. High RAM exceeds DMA limit (C:1138–1139,9186–9187, Y:125258,154556,154813,171472,238557) |
| Printk expansion | 18,432 | Forced 4 MiB text + 131,072 records × (24 + 88) bytes. Static ring already in kernel (C:162–163,603–605, Y:154770,171228–171229,237929) |
| First per-CPU allocation | 1,120 | Eight × page-rounded (105,752 static + 8 KiB modules + 28 KiB dynamic). C:477 is a ceiling of 512 (A.dts:61–222, Y:157110,169380–169705) |
| Dentry and inode hashes | 12,288 | Single memory node, early tables, 8-byte buckets rounded to 2²⁰ and 2¹⁹ entries, assuming no fallback (Y:155065–155067,155257,155263,159395,159648–159649,172443) |
| Linear map leaf tables | 14,152 | 3,538 distinct 2 MiB windows touching mapped bank bytes × 4 KiB if forced down to PTEs. CPU feature dependent (Y:1299,125270,154566–154574) |
| **U, residual** | **1,336 or 376** | 285,344 − (284,008 or 284,968). Actual index branch, higher tables, FDT, alignment and other early allocations unresolved. |

**Cross-check on archived data only.** The same model with eight sections, 64 KiB index, two CPUs, 1.5 MiB hashes and 422/508 mapped windows leaves 100/96 KiB unexplained on the earlier virtual A/B pair (`rdx-pair/vm-A/A.txt:3,39,89–99`, `vm-B/B.txt:3,39,89–94`, RDX:130–142). Its 86 extra leaf tables would cost 344 KiB against the observed 340 KiB shortfall. This supports the estimate without identifying the handset branch.

**Do not subtract again.** The 32 MiB CMA pool observed on the earlier ACM boot normally rejoins managed memory for movable use (Regions:33, C:9194–9205, Y:155062,155223). A's gzip initrd is 16,789,164 bytes, normally freed after unpack. Regular files total 40,652,761 bytes, about 38.93 MiB page-rounded **inside** managed RAM before deletions. Runtime slab, stacks and user page tables also use that RAM (L/`blob/ramdisk`, C:225–227, Y:154396–154397). No confirmed A handset CmaTotal, initrd free count or real per-CPU totals.

### Configuration-only savings

**No measured savings from a changed config.** First three are isolated edits to forced `CONFIG_CMDLINE` (C:603–605, `workspace/public/src/platform/base_v2/acm/console.config:2`). Do not combine these with a DT comparison.

- **I 13.5 MiB** from `log_buf_len=4M → 1M` including metadata. Best config lead, but shorter replay can lose the early failure record. Changing LOG_BUF_SHIFT alone leaves the override.
- **I 6 MiB** from `dhash_entries=524288 ihash_entries=262144` under the table assumptions. Longer lookup chains may hurt file service (Y:155256–155257,155261–155263).
- **I 32.375 MiB** from `swiotlb=16384` if starting at full default. Defer without peak DMA demand evidence. Exhaustion risks USB or Wi-Fi mapping failure (Y:154809–154814).
- **I about 2.9 MiB** from `KALLSYMS_ALL=n` if selectable. M — 169,629 of 242,333 entries lie outside text/init text. Their compressed names and 7 index bytes per entry total 3,054,595 bytes. Recompression and lost data-symbol diagnostics matter (C:269–271, Y:9,7965,69074,125220–125226,154326,157959).
- **I about 0.17 MiB** across just topology and ACPI CPU records for `NR_CPUS=8` versus 512 (M 136 + 44 KiB now, Y:237528,241323). `IKCONFIG=n` removes about 55 KiB of embedded data but loses config verification (Y:69796). Link padding changes net savings. CMA shrink has no expected MemTotal gain. Debug info, KASAN and KFENCE already off (C:9272,9352–9354).

## What the probe and recovery could establish

1. Compare one change with its matched parent, same RDX state, kernel, CMA and timing. A is the measured intact control. A new DT with RDX omitted cannot use the existing hash-pinned B exception. The standard audit requires stock coverage. No checker or image changed (`workspace/public/src/mainline/s22plus_canary_h0/prepare.py:84–91,151–167`, `build_loader.py:177–184`).
2. Use the pre-service totals and retain the signed M snapshot separately. The existing station does **not** pull it. Compare OF children, iomem, both memblock arrays and CmaTotal. Check NOMAP disappears only inside the cut and both neighbours keep their flags. I — allowing 22 and 2 extra leaf tables respectively gives 44,968 KiB net for the split and 2,040 KiB for the tail. Missing data or extra exclusions leave the result open (RDX:71–79,296–315, `workspace/public/src/platform/base_v2/dtmem/memory.inc:37–69`).
3. The module currently tests **only RDX**. A future variant must bind FIRST, LIMIT and page count to one interval (PFNs `[81200,83e00)` or `[89700,89900)` for ranks 1 and 2). Keep the +75 s health checks, held order-zero allocations, 4 s sampling, 8 s elapsed check before cleanup, min(1 GiB, free/4) cap, 256 MiB floor, pattern, barrier, reread and cleanup. All targets are below 4 GiB. Normal allocations may stay in high RAM. Require `verified = selected > 0`, status and loader return zero. Report fraction against the table. Zero hits or a skipped helper give no write evidence. Never force a PFN. A pass excludes neither later DMA nor a reset-time reader (`dtmem/late.inc:15–33`, `rdx_pages.c:9–11,28–101`).

**U, recovery for every row.** Early mapping or allocation can fail before any probe. Denial could produce an external abort or SError. Concurrent access may silently corrupt either side or trigger a firmware reset. A mismatch, lost console or reboot cannot identify the writer. Stock PAS has actual panic paths (PAS:627–649,703–713), absent from A. After one induced steady-service panic, the phone reached Download. The host restored BOOT and verified healthy Android. The reset mechanism and first ~60 s remain uncovered (Lean runs:17–46, RDX:153–160). A successful BOOT restore reinstates the original kernel path. No proof it always recovers an early wedge, clears assignments, repairs corrupted persistent state or restores lost evidence. Testing released memory requires attendance ([lean contract](../operations/S22PLUS_LEAN_CONTRACT.md):31–33,65–82).

**Lookup limits.** This worktree lacks the two raw last-kmsgs, original October run directory, `regions.json`, lean run files and full 7.2.11 source. Used the hash-matched FDT copy, reports and ELF. No separate CP extraction here. No second `uefiplatLA.cfg` resolved despite uefiplat.cfg:64. No live EFI descriptors, earlier-stage trace, reset ownership ledger or DMA map. A binary address-pair search found no decisive policy. `7z` could not open `quest.fv` (589,974 of 590,336 bytes zero). A CDSP-like match in `tz.mbn` at `0x368ead` straddles instructions. `7z` reported unexpected EOF on NON-HLOS (117,912,064 bytes versus 157,286,400 declared). Direct FAT reads located all three complete, unique MDTs within file bounds. This verifies header geometry only. Python libfdt was unavailable, so I used dtc and the repository FDT parser. No device access, kernel build, VM execution, runner change or commit.

## Top two DT candidates for the next image

1. **44 MiB mixed-node split first.** **For** — the full stock RAM interval fits exactly between the secure heap and video. **Against** — FULL_ADSP extends below UEFI’s PIL floor. That boundary cannot guarantee AP ownership.
2. **2 MiB SLPI tail only, held separately.** **For** — the last FYG8 SLPI segment ends exactly at the cut, including zero-fill. **Against** — UEFI’s retail-listed CORE_SLPI explicitly spans both MiB. Do not bundle it with the split.
