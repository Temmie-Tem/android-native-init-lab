# Galaxy S22+ RAM-only boot · reserved memory

**SM-S906N / g0q · SM8450 · S906NKSS7FYG8 · base v2 ACM · Linux 7.2.11-g0q-ram-h0**  
Offline review of the saved 20 December 2026 printk and build artifacts. All sizes are binary. [Machine-readable results](../../workspace/private/outputs/s22plus-dt-reserved-20261220/regions.json) (private, not tracked) include full paths, hashes, per-byte bounds and reference cells.

## Decision

**13 whole nodes total 597.109375 MiB of potential RAM. Zero MiB has been proved safe to reclaim.** The strongest individual lead is Samsung RDX bootdev (173 MiB), which has a conditional release path in the stock kernel. MPSS (306 MiB) offers the largest potential gain but weaker evidence that Linux could use the pages. No DT change is justified by printk alone.

| Decision | Nodes | Logged KiB | Logged MiB | Inside RAM banks, MiB |
|---|---:|---:|---:|---:|
| CANDIDATE | 13 | 611,440 | 597.109375 | 597.109375 |
| KEEP | 31 | 323,292 | 315.71484375 | 199.71484375 |
| UNKNOWN | 6 | 158,976 | 155.25 | 155.25 |
| Total | 50 | 1,093,708 | 1068.07421875 | 952.07421875 |

**CANDIDATE** means the expected client is absent or disabled in this image. **KEEP** protects active dependencies, firmware, cross-boot evidence and suspected secure or VM owners even where the exact writer is unobserved. **UNKNOWN** excludes ambiguous or mixed ownership from the estimate. These are decisions about entire mainline nodes. Firmware-owned pages can crash the system as soon as Linux maps, clears or allocates them. A RAM-only boot can be recoverable while still losing evidence or leaving ownership uncertain across reset.

| Candidate group | MiB | Confidence in eventual availability | Limiting evidence |
|---|---:|---|---|
| Samsung RDX bootdev | 173 | Medium | Stock can free it after a check. Earlier availability during mainline boot is unproven. |
| MPSS | 306 | Low | No Linux remoteproc start. No proof against preloaded modem firmware or outstanding access. |
| ADSP-related nodes | 46 | Low | Four nodes lie inside stock ADSP. Another 13 MiB is inside a mixed node excluded here. |
| SLPI and CDSP | 57 | Low | 25 + 32 MiB. Linux clients disabled. Sensor or compute firmware state unknown. |
| CVP and camera | 15 | Low | Stock maps these to vision and LX7. No media stack here. |
| IPA and GPU zap | 0.109375 | Low | 64 + 40 + 8 KiB. Modem and secure-loader interactions remain possible. |
| **Sum** | **597.109375** | **173 medium, 424.109375 low** | Gross upper bound for this set, before allocator overhead or other reservations. |

### Why the printk total overstates the cost

All 50 intervals are distinct and non-overlapping. The five embedded RAM banks match the saved effective FYG8 banks byte-for-byte and total **8,013 MiB**. The 57 and 59 MiB trusted-app nodes occupy `[0xea000000, 0xf1400000)`, inside the bank gap ending at `0xf1c00000`. Their 116 MiB is already outside declared RAM. The maximum in-bank footprint of the 50 is **952.07421875 MiB**. Linux's `drivers/of/of_reserved_mem.c:122–135` allows a no-map range outside memory. Its log line alone does not imply a loss of allocator pages.

**CMA is separate.** The log records 32 MiB at `0xfe000000–0xffffffff`, consistent with `CONFIG_CMA_SIZE_MBYTES=32`. There is no mainline fixed CMA child, no overlap with the 50, and no FDT reserve-map entries. Keep the DMA pool out of the reclaim sum. Its pages can serve movable allocations under CMA rules.

## Which tree reached Linux

1. The operation's N AP hash matches the sealed AP. Its sole archive member decompresses to the sealed boot image. The v4 kernel member at byte 4,096 equals the ACM build's 61,284,272-byte uniLoader. The sealed kernel, ramdisk and board DTB each occur exactly once inside it. The **141,732-byte DTB starts at byte 44,359,680 of boot.img**. [mainline.dts](../../workspace/private/outputs/s22plus-dt-reserved-20261220/mainline.dts) decompiles those exact bytes.
2. `platform/base_v2/build_l0.py` redirects `mainline/s22plus_wdt_h0/session/build.py`'s DTB to the SMP candidate. The ACM L1 kernel differs from the L0 performance kernel. Its sealed Image and config match the ACM build and board manifest. The DTB matches the SMP pin, the ACM loader input and the sealed copy.
3. The ACM loader's `arch/aarch64/start.S:46–47` selects its linked DTB. `main/boot.c` and `drivers/ramdisk-handler.c` patch the chosen initrd bounds. `arch/aarch64/load-kernel.c` relocates the tree to `0xb6000000` and passes it to Linux. ABL processes the outer Android boot path. Applying the stock board overlay again to the embedded mainline tree would give a misleading comparison.
4. The saved stock bootconfig selects **SoC 0 and DTBO 10** with EDtbo version 0. These bytes match the archived SoC and overlay. [Host merge](../../workspace/private/outputs/s22plus-dt-reserved-20261220/stock-merged-00-10.dts) has 4,934 nodes. The saved effective stock FDT has 4,942 including a Gunyah hypervisor subtree and three more reservations. All 61 host reservation nodes retained their reg, size, status and map/reuse flags. The three additions are `kaslr_region`, `uh_heap_region` and `uh_guest_region`. The hypervisor overlay itself was not captured. Attribution of individual changes to ABL versus hyp remains uncertain.
5. ABL and hyp can add or check nodes on their input path. The observed mainline list requires **zero extra or missing fixed nodes**. The saved printk has a later 36,919-byte gap. It proves the listed ranges and flags, while labels, compatible values, consumers and bank geometry come from the embedded DTB. No complete final mainline FDT is inferred from the log.

## Per-node reconciliation

In printk order. Addresses are inclusive. The line number links each row to the saved log. All 50 rows match the unit name, start, end, KiB and flags. **N/R** means no-map / reusable, Y for present. Labels come from `/__symbols__`. A dash means absent. Consumer cells give the actual referring property and zero-based index. “off” includes a disabled ancestor.

| Log line | Mainline node and label | Physical range | KiB | N/R | Compatible | Mainline phandle user | Owner and decision |
|---:|---|---|---:|---|---|---|---|
| 7 | `memory@80000000`<br>`hyp_mem` | `0x80000000–0x805fffff` | 6,144 | Y/N | — | — | **KEEP** · Hypervisor / Gunyah |
| 8 | `memory@80600000`<br>`xbl_dt_log_mem` | `0x80600000–0x8063ffff` | 256 | Y/N | — | — | **KEEP** · XBL / boot log |
| 9 | `memory@80640000`<br>`xbl_ramdump_mem` | `0x80640000–0x807bffff` | 1,536 | Y/N | — | — | **UNKNOWN** · XBL / inherited dump |
| 10 | `memory@807c0000`<br>`xbl_sc_mem` | `0x807c0000–0x807fffff` | 256 | Y/N | — | — | **UNKNOWN** · XBL / inherited SC |
| 11 | `memory@80800000`<br>`aop_image_mem` | `0x80800000–0x8085ffff` | 384 | Y/N | — | — | **KEEP** · AOP firmware |
| 12 | `memory@80860000`<br>`aop_cmd_db_mem` | `0x80860000–0x8087ffff` | 128 | Y/N | `qcom,cmd-db` | — | **KEEP** · AOP / command DB |
| 13 | `memory@80880000`<br>`aop_config_mem` | `0x80880000–0x8089ffff` | 128 | Y/N | — | — | **KEEP** · AOP configuration |
| 14 | `memory@808a0000`<br>`tme_crash_dump_mem` | `0x808a0000–0x808dffff` | 256 | Y/N | — | — | **KEEP** · TME / security firmware |
| 15 | `memory@808e0000`<br>`tme_log_mem` | `0x808e0000–0x808e3fff` | 16 | Y/N | — | — | **KEEP** · TME / security firmware |
| 16 | `memory@808e4000`<br>`uefi_log_mem` | `0x808e4000–0x808f3fff` | 64 | Y/N | — | — | **KEEP** · XBL / UEFI |
| 17 | `memory@80900000`<br>`smem` | `0x80900000–0x80afffff` | 2,048 | Y/N | `qcom,smem` | — | **KEEP** · Firmware / SMEM |
| 18 | `memory@80b00000`<br>`cpucp_fw_mem` | `0x80b00000–0x80bfffff` | 1,024 | Y/N | — | — | **KEEP** · CPUCP firmware |
| 19 | `memory@80c00000`<br>`cdsp_secure_heap` | `0x80c00000–0x851fffff` | 71,680 | Y/N | — | — | **UNKNOWN** · CDSP secure / video / ADSP |
| 20 | `memory@85700000`<br>`video_mem` | `0x85700000–0x85dfffff` | 7,168 | Y/N | — | — | **CANDIDATE** · Video / Venus label, FYG8 ADSP |
| 21 | `memory@85e00000`<br>`adsp_mem` | `0x85e00000–0x87efffff` | 33,792 | Y/N | — | `/soc@0/remoteproc@3000000` `memory-region[0]` (off) | **CANDIDATE** · ADSP |
| 22 | `memory@88000000`<br>`slpi_mem` | `0x88000000–0x898fffff` | 25,600 | Y/N | — | `/soc@0/remoteproc@2400000` `memory-region[0]` (off) | **CANDIDATE** · SLPI / sensors |
| 23 | `memory@89900000`<br>`cdsp_mem` | `0x89900000–0x8b8fffff` | 32,768 | Y/N | — | `/soc@0/remoteproc@32300000` `memory-region[0]` (off) | **CANDIDATE** · CDSP |
| 24 | `memory@8b900000`<br>`ipa_fw_mem` | `0x8b900000–0x8b90ffff` | 64 | Y/N | — | — | **CANDIDATE** · IPA firmware |
| 25 | `memory@8b910000`<br>`ipa_gsi_mem` | `0x8b910000–0x8b919fff` | 40 | Y/N | — | — | **CANDIDATE** · IPA / GSI |
| 26 | `memory@8b91a000`<br>`gpu_micro_code_mem` | `0x8b91a000–0x8b91bfff` | 8 | Y/N | — | `/soc@0/gpu@3d00000/zap-shader` `memory-region[0]` (off) | **CANDIDATE** · GPU zap |
| 27 | `memory@8ba00000`<br>`spss_region_mem` | `0x8ba00000–0x8bb7ffff` | 1,536 | Y/N | — | — | **KEEP** · SPSS / secure processor |
| 28 | `memory@8bb80000`<br>`spu_tz_shared_mem` | `0x8bb80000–0x8bbdffff` | 384 | Y/N | — | — | **KEEP** · SPSS / TZ |
| 29 | `memory@8bbe0000`<br>`spu_modem_shared_mem` | `0x8bbe0000–0x8bbfffff` | 128 | Y/N | — | — | **KEEP** · SPSS / MPSS |
| 30 | `memory@8bc00000`<br>`mpss_mem` | `0x8bc00000–0x9edfffff` | 313,344 | Y/N | — | `/soc@0/remoteproc@4080000` `memory-region[0]` (off) | **CANDIDATE** · Modem / MPSS |
| 31 | `memory@9ee00000`<br>`cvp_mem` | `0x9ee00000–0x9f4fffff` | 7,168 | Y/N | — | — | **CANDIDATE** · Video / CVP |
| 32 | `memory@9f500000`<br>`camera_mem` | `0x9f500000–0x9fcfffff` | 8,192 | Y/N | — | — | **CANDIDATE** · Camera / LX7 |
| 33 | `memory@9fd00000`<br>`rmtfs_mem` | `0x9fd00000–0x9ff7ffff` | 2,560 | Y/N | `qcom,rmtfs-mem` | — | **UNKNOWN** · MPSS / RMTFS |
| 34 | `memory@a6e00000`<br>`xbl_sc_mem2` | `0xa6e00000–0xa6e3ffff` | 256 | Y/N | — | — | **KEEP** · XBL / SC |
| 35 | `memory@a6f00000`<br>`global_sync_mem` | `0xa6f00000–0xa6ffffff` | 1,024 | Y/N | — | — | **UNKNOWN** · Other / IPCLite |
| 36 | `memory@bb000000`<br>`oem_vm_mem` | `0xbb000000–0xbfffffff` | 81,920 | Y/N | — | — | **UNKNOWN** · Hypervisor / OEM VM |
| 37 | `memory@e0000000`<br>`qheebsp_reserved_mem` | `0xe0000000–0xe05fffff` | 6,144 | Y/N | — | — | **KEEP** · Hypervisor / QHEE BSP |
| 38 | `memory@e0600000`<br>`cpusys_vm_mem` | `0xe0600000–0xe09fffff` | 4,096 | Y/N | — | — | **KEEP** · Hypervisor / CPU system VM |
| 39 | `memory@e0a00000`<br>`hyp_reserved_mem` | `0xe0a00000–0xe0afffff` | 1,024 | Y/N | — | — | **KEEP** · Hypervisor |
| 40 | `memory@e0b00000`<br>`trust_ui_vm_mem` | `0xe0b00000–0xe55f2fff` | 76,748 | Y/N | — | — | **KEEP** · Hypervisor / trusted UI |
| 41 | `memory@e55f3000`<br>`trust_ui_vm_qrtr` | `0xe55f3000–0xe55fbfff` | 36 | Y/N | — | — | **KEEP** · Hypervisor / TUI QRTR |
| 42 | `memory@e55fc000`<br>`trust_ui_vm_vblk0_ring` | `0xe55fc000–0xe55fffff` | 16 | Y/N | — | — | **KEEP** · Hypervisor / TUI vblk |
| 43 | `memory@e5600000`<br>`trust_ui_vm_swiotlb` | `0xe5600000–0xe56fffff` | 1,024 | Y/N | — | — | **KEEP** · Hypervisor / TUI SWIOTLB |
| 44 | `memory@e8800000`<br>`tz_stat_mem` | `0xe8800000–0xe88fffff` | 1,024 | Y/N | — | — | **KEEP** · TZ / statistics |
| 45 | `memory@e8900000`<br>`tags_mem` | `0xe8900000–0xe9afffff` | 18,432 | Y/N | — | — | **KEEP** · Other / tags |
| 46 | `memory@e9b00000`<br>`qtee_mem` | `0xe9b00000–0xe9ffffff` | 5,120 | Y/N | — | — | **KEEP** · TZ / QTEE |
| 47 | `memory@ea000000`<br>`trusted_apps_mem` | `0xea000000–0xed8fffff` | 58,368 | Y/N | — | — | **KEEP** · TZ / trusted apps |
| 48 | `memory@ed900000`<br>`trusted_apps_ext_mem` | `0xed900000–0xf13fffff` | 60,416 | Y/N | — | — | **KEEP** · TZ / trusted apps extension |
| 49 | `splash-region@b8000000`<br>— | `0xb8000000–0xbaafffff` | 44,032 | Y/N | — | — | **KEEP** · Display splash |
| 50 | `g0q-retained-0@85200000`<br>— | `0x85200000–0x856fffff` | 5,120 | Y/N | — | — | **CANDIDATE** · ADSP |
| 51 | `g0q-retained-1@87f00000`<br>— | `0x87f00000–0x87ffffff` | 1,024 | Y/N | — | — | **CANDIDATE** · ADSP |
| 52 | `g0q-retained-2@a7d00000`<br>— | `0xa7d00000–0xa7ffffff` | 3,072 | Y/N | — | — | **KEEP** · XBL / ramdump |
| 53 | `g0q-retained-3@b01ff000`<br>— | `0xb01ff000–0xb023ffff` | 260 | Y/N | — | — | **KEEP** · Hypervisor / UH and KASLR |
| 54 | `g0q-retained-4@b1000000`<br>— | `0xb1000000–0xb23fffff` | 20,480 | Y/N | — | — | **KEEP** · Hypervisor / UH guest |
| 55 | `g0q-retained-5@800100000`<br>— | `0x800100000–0x800b01fff` | 10,248 | Y/N | — | — | **KEEP** · Samsung logs / kinfo / HDM |
| 56 | `g0q-retained-6@800c00000`<br>— | `0x800c00000–0x80b8fffff` | 177,152 | Y/N | — | — | **CANDIDATE** · Samsung RDX bootdev |

### Driver dependencies

* Five mainline references resolve to fixed nodes. Four are disabled remoteprocs and one is the zap shader beneath the disabled GPU. There are no matching `qcom,*-mem` properties. The scan also covered stock `memory-regions`, `pil-mem`, shared buffers and named QSEE memory properties. Numeric coincidences in interrupt, clock and timing cells were excluded. Stock phandles were resolved independently in both trees and yielded the same consumer paths and cell indices.
* Direct bindings matter. Linux `drivers/of/platform.c:490–498` populates `qcom,cmd-db`, `qcom,smem` and `qcom,rmtfs-mem` by compatible. Command DB, RPMh, SMEM, SMP2P, SCM and TZMEM are built in. The RMTFS driver is modular and absent from the 13 packaged modules. Its source can assign memory with SCM. The stock UIO node `/soc/qcom,rmtfs_sharedmem@0` with a 2.5 MiB size does not identify a fixed buffer at `0x9fd00000`.
* USB DWC3 and PCIe0 are enabled. The PCIe endpoint is `pci14e4,4441`. The archive includes brcmfmac, its WCC plugin, the WLAN gate, the PCIe PHY, power modules, the panel-off module, `g0q_wdt_lifecycle` and `gunyah_wdt`. No fixed consumer edge was found for USB, the MAX77705 route, Broadcom Wi-Fi, BT, UFS or watchdog. Their shared platform services remain protected. UFS host and PHY are disabled in this DTB and `CONFIG_SCSI_UFSHCD` is off. The watchdog registration module explains why an explicit mainline Gunyah node is unnecessary for that path.
* `CONFIG_REMOTEPROC`, `CONFIG_DRM`, `CONFIG_MEDIA_SUPPORT` and `CONFIG_PSTORE` are off. IPA is not built. SMP2P channels named for a processor or IPA do not demonstrate firmware startup. The disabled simple-framebuffer has a raw `reg` alias for all of splash. Stock `/soc/disp_rdump_region@e1000000` maps the first 21 MiB there. A later panel-off attempt cannot establish safe reuse at early boot.
* Stock's disabled CNSS WLAN pool requests 32 MiB and disabled ramoops requests 2 MiB. Both are size-only. Stock's reusable 800 MiB rbin and other size-only pools also contribute zero to this fixed mainline list. Samsung's pmsg user is in the separate retained log area.

## Physical crosswalk to stock FYG8

Each row below follows **physical intersection**, including disabled stock reservations. The first column is the mainline start. Stock names retain their original unit-address text even where it disagrees with `reg`. Each number is the overlapping KiB. Bracketed numbers pair users with stock nodes where several overlap. The decision column describes the mainline image. The JSON supplies every full stock range, consumer status, phandle, symbol and compatible.

| Mainline start | Saved stock node · overlap KiB | Stock users of those bytes | Reason for the decision |
|---|---|---|---|
| `0x80000000` | `hyp_region@80000000` · 6,144 | — | EL2 and watchdog environment. No guest driver is needed to keep the hypervisor resident. |
| `0x80600000` | `xbl_dt_log@80600000` · 256 | — | FYG8 preserves the same boot handoff log. Protect firmware diagnostics. |
| `0x80640000` | No fixed stock node · 1,536 | — | Stock dump moved to retained-2. Historical System RAM here, but XBL scratch lifetime is unresolved. |
| `0x807c0000` | No fixed stock node · 256 | — | No fixed FYG8 match here. Distinct from the real SC range at a6e00000. |
| `0x80800000` | `aop_image_region@80800000` · 384 | — | Power and resource firmware may run independently of Linux. |
| `0x80860000` | `aop_cmd_db_region@80860000` · 128 | — | Direct qcom,cmd-db binding. Supplies addresses for RPMh resources. |
| `0x80880000` | `aop_config_region@80880000` · 128 | — | Preserve AOP state alongside its image and command DB. |
| `0x808a0000` | `tme_crash_dump_region@808a0000` · 256 | — | Firmware crash buffer can be used asynchronously. |
| `0x808e0000` | `tme_log_region@808e0000` · 16 | — | Firmware log has no demonstrated handoff to Linux. |
| `0x808e4000` | `uefi_log_region@808e4000` · 64 | — | Retain boot diagnostics. End of firmware access is unverified. |
| `0x80900000` | `smem_region@80900000` · 2,048 | `/soc/qcom,smem` `memory-region[0]` | Direct qcom,smem binding. Shared IPC and SoC services, including SMP2P. |
| `0x80b00000` | `cpucp_fw_region@80b00000` · 1,024 | — | CPU power and performance controller may remain active. |
| `0x80c00000` | [1] `cdsp_secure_heap_region@80c00000` · 6,144<br>[2] `video_region@85700000` · 7,168<br>[3] `adsp_region@85e00000` · 13,312<br>No fixed stock node · 45,056 | [1] `/soc/qcom,dma-heaps/qcom,secure_cdsp` `memory-region[0]`<br>[2] `/soc/qcom,vidc@aa00000` `memory-region[0]`<br>[3] `/soc/remoteproc-adsp@03000000` `memory-region[0]` | Mixed range. Only the first 6 MiB matches the FYG8 secure heap. Never treat all 70 MiB as idle DSP space. |
| `0x85700000` | `adsp_region@85e00000` · 7,168 | `/soc/remoteproc-adsp@03000000` `memory-region[0]` | All 7 MiB lie inside stock ADSP. Neither remoteproc nor media stack is built. |
| `0x85e00000` | `adsp_region@85e00000` · 33,792 | `/soc/remoteproc-adsp@03000000` `memory-region[0]` | Disabled remoteproc. Part of the larger FYG8 ADSP allocation. |
| `0x88000000` | `slpi_region@88000000` · 23,552<br>No fixed stock node · 2,048 | `/soc/remoteproc-slpi@02400000` `memory-region[0]` | Disabled remoteproc. Stock covers the first 23 MiB. Tail 2 MiB is historical System RAM. |
| `0x89900000` | `cdsp_region@89900000` · 32,768 | `/soc/remoteproc-cdsp@32300000` `memory-region[0]` | Disabled remoteproc. Does not include the secure heap. |
| `0x8b900000` | `ipa_fw_region@8b900000` · 64 | — | No IPA driver or direct phandle. Firmware-side loader and modem coupling remain uncertain. |
| `0x8b910000` | `ipa_gsi_region@8b910000` · 40 | `/soc/qcom,ipa@3e00000` `memory-regions[0]` | Stock IPA uses the plural memory-regions property. No IPA data path in this image. |
| `0x8b91a000` | `gpu_micro_code_region@8b91a000` · 8 | `/soc/qcom,kgsl-3d0@3d00000/zap-shader` `memory-region[0]` | Zap shader sits under disabled GPU. DRM is off. Secure-world access remains unverified. |
| `0x8ba00000` | `spss_region_region@8ba00000` · 1,536 | `/soc/remoteproc-spss@1880000` `memory-region[0]`<br>`/soc/qcom,spss_utils` `pil-mem[0]` | Stock SPSS loader and PIL utilities. Independent security-processor use cannot be excluded. |
| `0x8bb80000` | `spu_tz_shared_mem@8bb80000` · 384 | `/soc/qcom,dma-heaps/qcom,secure_sp_tz` `memory-region[0]` | Secure SP to TZ heap. No ownership release established. |
| `0x8bbe0000` | `spu_modem_shared_mem@8bbe0000` · 128 | `/soc/qcom,dma-heaps/qcom,secure_sp_modem` `memory-region[0]` | Shared with secure processor. An idle modem alone is insufficient. |
| `0x8bc00000` | `mpss_region@8bc00000` · 313,344 | `/soc/remoteproc-mss@04080000` `memory-region[0]` | Disabled remoteproc. Largest single candidate. Requires evidence against autonomous modem or prior firmware ownership. |
| `0x9ee00000` | `cvp_region@9ee00000` · 7,168 | `/soc/qcom,cvp@ab00000` `memory-region[0]` | Stock vision accelerator buffer. No media stack or CVP client in the RAM image. |
| `0x9f500000` | `camera_region@9f500000` · 8,192 | `/soc/qcom,lx7` `memory-region[0]` | Stock camera processor region. No media stack or LX7 client in this image. |
| `0x9fd00000` | No fixed stock node · 2,560 | — | Direct binding, client 1, VMID 15. Module absent. Assignment and reset revocation are unresolved. |
| `0xa6e00000` | `xbl_sc_region@a6e00000` · 256 | — | Actual stock SC region. Preserve firmware state. |
| `0xa6f00000` | `global_sync_region@a6f00000` · 1,024 (disabled) | `/soc/ipclite` `memory-region[0]` | Stock reservation disabled, yet IPCLite references it. Interprocessor synchronization may outlive a driver. |
| `0xbb000000` | `oem_vm_region@bb000000` · 81,920 (disabled) | — | Disabled stock reservation, historical System RAM. Guest provisioning and fallback ownership unresolved. |
| `0xe0000000` | No fixed stock node · 6,144 | — | Inherited hypervisor range with no fixed stock match. Require an explicit EL2 ownership account. |
| `0xe0600000` | `cpusys_vm_region@e0600000` · 4,096 | `/soc/qcom,guestvm_loader@e0600000` `memory-region[0]`<br>`/soc/qcom,gh_vm_loader_sec@e0600000` `memory-region[0]` | Stock VM loaders reference it. Preserve CPU service environment. |
| `0xe0a00000` | No fixed stock node · 1,024 | — | Inherited EL2 reservation. Historical RAM classification does not settle access rights. |
| `0xe0b00000` | [1] `trust_ui_vm_region@e0b00000` · 71,624<br>[2] `trust_ui_vm_dump@e50f2000` · 4<br>[3] `trust_ui_vm_qrtr@e50f3000` · 36<br>[4] `trust_ui_vm_vblk0_ring@e50fc000` · 16<br>[5] `trust_ui_vm_swiotlb@e5100000` · 1,024<br>No fixed stock node · 4,044 | [1] `/soc/qcom,guestvm_loader@e0b00000` `memory-region[0]`<br>`/soc/qcom,gh_vm_loader_sec@e0b00000` `memory-region[0]`<br>[2] `/soc/dmesg-dump` `shared-buffer[0]`<br>[3] `/soc/qrtr-gunyah` `shared-buffer[0]`<br>[4] `/soc/qcom,trust_ui_vm@e50fc000` `shared-buffers[0]`<br>[5] `/soc/qcom,trust_ui_vm@e50fc000` `shared-buffers[1]` | Contains all five stock TUI components and 4,044 KiB beyond them. Preserve as one node. |
| `0xe55f3000` | No fixed stock node · 36 | — | Inherited offset differs from stock. Preserve the VM transport contract. |
| `0xe55fc000` | No fixed stock node · 16 | — | Inherited offset differs from stock. Shared virtual block ring. |
| `0xe5600000` | No fixed stock node · 1,024 | — | Inherited offset differs from stock. Shared bounce buffer. |
| `0xe8800000` | `tz_stat_region@e8800000` · 1,024 | — | Firmware reporting buffer. No release evidence. |
| `0xe8900000` | `tags_region@e8900000` · 18,432 | — | Adjacent to TZ and QTEE. Precise writer uncertain. Preserve the stock exclusion. |
| `0xe9b00000` | `qtee_region@e9b00000` · 5,120 | — | Secure execution environment. SCM and TZMEM enabled. |
| `0xea000000` | No fixed stock node · 58,368 | — | Outside the five RAM banks. Deleting this node alone yields zero. |
| `0xed900000` | No fixed stock node · 60,416 | — | Outside the five RAM banks. Deleting this node alone yields zero. |
| `0xb8000000` | `splash_region` · 44,032 | — | Disabled chosen framebuffer aliases all 43 MiB. Scanout or firmware DMA can predate Linux panel-off. |
| `0x85200000` | `adsp_region@85e00000` · 5,120 | `/soc/remoteproc-adsp@03000000` `memory-region[0]` | Covers part of the stock ADSP extent missed by inherited nodes. |
| `0x87f00000` | `adsp_region@85e00000` · 1,024 | `/soc/remoteproc-adsp@03000000` `memory-region[0]` | Last 1 MiB of stock ADSP. Ends at the SLPI boundary. |
| `0xa7d00000` | `xbl_ramdump_region@80640000` · 3,072 | — | Actual FYG8 ramdump destination despite the stale unit-address in the stock name. |
| `0xb01ff000` | [1] `kaslr_region` · 4<br>[2] `uh_heap_region` · 256 | — | Boot-added KASLR page and UH heap. Mainline marks both no-map. Stock marks only the KASLR page no-map. |
| `0xb1000000` | `uh_guest_region` · 20,480 | — | Boot-added guest reservation. Protect independently of the Linux hypervisor node. |
| `0x800100000` | [1] `sec_debug_region_pool@800100000` · 1,020<br>[2] `sec_debug_region_log@8001FF000` · 9,220<br>[3] `google_debug_kinfo_region@800B00000` · 4<br>[4] `hdm_region@800B01000` · 4 | [1] `/soc/samsung,debug_region` `memory-region[0]`<br>[2] `/soc/samsung,kernel_log_buf` `memory-region[0]`<br>`/soc/samsung,pstore_pmsg` `memory-region[0]`<br>`/soc/samsung,qcom-rst_exinfo` `memory-region[0]`<br>[3] `/soc/google,debug-kinfo` `memory-region[0]`<br>`/soc/samsung,qcom-summary` `memory-region[0]`<br>[4] `/soc/samsung,sec_hdm` `memory-region[0]` | Retained diagnostics, pmsg, reset records and HDM. Preserve across resets. Not one ramoops buffer. |
| `0x800c00000` | `sec_qcom_rdx_bootdev_region@800C00000` · 177,152 | `/soc/samsung,qcom-rdx_bootdev` `memory-region[0]` | Stock driver has a full release path when sec_debug is off. No RDX driver here. Early boot and reset lifetimes remain open. |

## Boundaries that change the decision

**Mainline inherited a different layout.** The canary's `prepare.py` takes the union of fixed stock intervals, including disabled ones, and the reserve map, then fills uncovered gaps in the r0q-derived device tree with seven no-map nodes. Rechecking the final image shows full coverage of all nonzero stock fixed ranges. The generated names do not denote seven distinct devices. The existing build audit expects this coverage, so removing any covered bytes also breaks its original invariant.

* **CDSP, video and audio.** Stock partitions the 70 MiB labeled `cdsp_secure_heap` into 6 MiB of secure CDSP, **44 MiB with no fixed stock reservation** at `0x81200000–0x83dfffff`, 7 MiB of video, and 13 MiB of ADSP. Those last two spans use the stock video and ADSP consumers. The complete 59 MiB stock ADSP range starts at `0x84500000`. Its remaining 46 MiB comprises retained-0, mainline video, mainline ADSP and retained-1. Counting an extra 59 or 7 MiB would double-count. The 44 MiB gap is the strongest partial-node lead and stays outside the whole-node total.
* **Boot firmware.** Stock's `xbl_ramdump_region@80640000` actually starts at `0xa7d00000`, exactly retained-2. The two low inherited nodes cover 1.75 MiB absent from the stock fixed list. Stock SC resides at `0xa6e00000`. Retained-3 combines a 4 KiB KASLR page and a 256 KiB UH heap. Retained-4 covers the 20 MiB UH guest.
* **Trusted UI.** Stock's dump, QRTR, vblk ring and SWIOTLB start at `0xe50f2000`, `0xe50f3000`, `0xe50fc000` and `0xe5100000`. All are inside the first mainline trusted-UI node. Mainline's three separate transport nodes are 5 MiB higher than their stock counterparts. The 5 MiB difference is distributed across four nodes. Stock's lack of a reservation there does not establish a VM release.
* **Samsung retention.** Retained-5 combines debug pool (1,020 KiB), kernel log (9,220 KiB), Google kinfo (4 KiB) and HDM (4 KiB). Retained-6 instead spans `0x800c00000–0x80b8fffff`. Its single stock reference is Samsung RDX bootdev. Stock uses `samsung,carve-out` without no-map or reusable. The local Samsung driver (sec_qc_rdx_bootdev.c, lines 102–158 and 246–258) checks `sec_debug_is_enabled()` at probe and conditionally zeroes and frees the whole region. Another branch retains metadata and can free a suffix. The shipped FYG8 module contains the matching alias, debug check, free routines and messages. This is evidence of a release mechanism, with no proof it ran on this boot. The mainline kernel payload begins at `0x80ba00000`, 1 MiB above the exclusive end of RDX. That placement does not establish when firmware is finished with RDX.

### Additional evidence from older boots

P441 and P445 independently reported the same 16 PROCA System RAM intervals. Every **in-bank** mainline span absent from the stock fixed list lies inside those historical intervals. The 62.25 MiB total below is a cross-check, excluded from the reclaim sum. The 2 MiB SLPI tail already belongs to CANDIDATE. Even splash, UH guest and RDX appear within broad historical System RAM ranges, demonstrating why that label alone is insufficient.

| Embedded reservation with no stock coverage over part or all of it | Physical span, inclusive | MiB | Whole-node decision |
|---|---|---:|---|
| `memory@80640000` | `0x80640000–0x807bffff` | 1.5 | UNKNOWN |
| `memory@807c0000` | `0x807c0000–0x807fffff` | 0.25 | UNKNOWN |
| `memory@80c00000` | `0x81200000–0x83dfffff` | 44.0 | UNKNOWN |
| `memory@88000000` | `0x89700000–0x898fffff` | 2.0 | CANDIDATE |
| `memory@9fd00000` | `0x9fd00000–0x9ff7ffff` | 2.5 | UNKNOWN |
| `memory@e0000000` | `0xe0000000–0xe05fffff` | 6.0 | KEEP |
| `memory@e0a00000` | `0xe0a00000–0xe0afffff` | 1.0 | KEEP |
| `memory@e0b00000` | `0xe5200000–0xe55f2fff` | 3.94921875 | KEEP |
| `memory@e55f3000` | `0xe55f3000–0xe55fbfff` | 0.03515625 | KEEP |
| `memory@e55fc000` | `0xe55fc000–0xe55fffff` | 0.015625 | KEEP |
| `memory@e5600000` | `0xe5600000–0xe56fffff` | 1.0 | KEEP |

Stock also disables the 80 MiB OEM VM reservation and 1 MiB global sync reservation. Both were counted as fixed when computing the 62.25 MiB gap. Their status makes them worth distinguishing from active stock exclusions, but the OEM VM name and the IPCLite reference leave ownership open.

## Evidence needed from a later attended run

These are unresolved questions for a separately authorized observation. No device operation, image alteration, memory probe or change to the running session is proposed here.

| Question | Evidence that would address it |
|---|---|
| What was actually handed to Linux? | Final `/sys/firmware/fdt` or the live OF tree, full early printk, RAM banks, reserve map, chosen/initrd placement, any usable-memory restriction and all reserved children. Compare against the embedded DTB, including boot-added or checked nodes and status. |
| What did Linux exclude? | `/proc/iomem`, `/proc/meminfo` including CMA, zone and page totals, and available `/sys/kernel/debug/memblock/memory` flags plus `memblock/reserved`. NOMAP can appear only on the memory side. This config keeps memblock and debugfs, with CMA debugfs disabled. These data describe Linux accounting only. |
| Are clients idle for the full lifetime? | Available remoteproc names, states and firmware, platform bindings, module inventory, startup records, IPA/GSI, SMP2P/SMEM and subsystem events. With remoteproc compiled out, missing `/sys/class/remoteproc` is expected. Independent evidence is needed for modem, DSP, SPSS, video and camera power or startup before Linux and across restart. |
| Can the AP own all pages? | Authoritative per-range firmware, TZ/SCM and Gunyah ownership or assignment records, plus any VM parcels, outstanding DMA or SMMU mappings. The RMTFS VMID 15 reset boundary remains open. Empty debugfs, absent phandles, and a successful reboot cannot demonstrate revocation. |
| What survives reset or starts early? | RDX debug policy, release timing and recovery requirements, XBL scratch/dump use, secure logs, display fetch before panel-off and independent XBL or VM writers. Preserve command DB, SMEM, USB and Wi-Fi service, MAX77705 routing, UFS recovery and watchdog dependencies. |
| How would net gain be measured? | Like-for-like bank and memblock geometry, early and steady-state managed pages, MemTotal and CMA with the same image profile. Separate allocator overhead, boot-time copies, DMA pools and retained diagnostics. A larger free-page count alone cannot prove ownership. |

## Provenance and files

Paths below are local read-only inputs. The supplied directory contains all generated files. The comparison used dtc 1.7.2, fdtoverlay, binary FDT parsing, and saved logs. The stock effective export omits unrelated live properties such as chosen boot arguments. All 17 complete decompilations round-tripped through dtc with identical node paths, property bytes and reserve maps compared with the source trees or archived host merge. The eighteenth file round-tripped with all 64 stock reservation children intact.

* Repository — repository root
* SMP DTB — `workspace/private/outputs/s22plus-smp-v1-20261203/candidate/loader/source/blob/dtb`
* Sealed ACM board — `workspace/private/outputs/s22plus-bv2-acm-12h-board/sealed`
* Exact ACM loader — `(base-v2-acm worktree) workspace/private/outputs/s22plus-bv2-acm-12h-board/carrier/loader/source`
* ACM kernel build — `(base-v2-acm worktree) workspace/private/outputs/acm/kernel`
* Mainline printk — `workspace/private/outputs/s22plus-bv2-acm-12h-attended-h0-20261219-1/task-1/operation-0001/io-mainline-evidence/station/acm/printk-20261220T044959.010975Z.log`
* FYG8 extraction — `/mnt/android-lab-sd/extract/ap-fyg8`
* Saved stock FDT — `workspace/private/outputs/s22plus-abl-dt-d0-20261027-1/live.fdt`
* RDX driver source — `/mnt/android-lab-sd/work/s22plus_fyg8_kernel_build_p290_2ec2bbae/kernel_platform/msm-kernel/drivers/samsung/debug/qcom/rdx_bootdev/sec_qc_rdx_bootdev.c`
* P441 — `workspace/private/outputs/s22plus-autoboot-watchdog-p441-h0-20261020-1/retention-1/last-kmsg.stdout.bin`
* P445 — `workspace/private/outputs/s22plus-autoboot-phase-p445-h0-20261020-1/retention-1/last-kmsg.stdout.bin`

The key repository references are `workspace/public/src/mainline/s22plus_canary_h0/prepare.py` (fixed coverage, interval subtraction and generated nodes), `docs/reports/S22PLUS_FYG8_ABL_DT_HANDLING_H0_2026-10-27.md` (selection and post-merge changes), and `docs/reports/S22PLUS_RMTFS_VMID15_RECOVERY_H0_2026-11-22.md` (assignment evidence limits). The stock reference is historical. The saved mainline excerpt identifies the model and kernel, with its reservation lines intact before the gap.

| Artifact | SHA-256 |
|---|---|
| AP | `c42051835d2449cda5b84234eee19802681fab794427430b9ecf1085c7dfc9d2` |
| boot.img | `d331951b71a314661a2d8d63c9f88e55aff534921231bd9d7ff79542f40d527a` |
| ACM Image | `ac4f605ad97d25cfc7c8358c77dd1e7c53ef184aae87f91b3e9267d138db4591` |
| ACM config | `97274b74568f7b73275557e9a60f708c9f223bd0d6f7e6b17cd8354ecc90c148` |
| Embedded DTB | `2c9f4152421d4dd3be316aa7224b8daa85d1bfdb5ac5ea1b3059171b618e7e19` |
| Mainline printk | `5b950eee8777d18df828dbdaf19bd56a0f481be143878b717ad48fb58a658387` |
| vendor_boot.img | `096e433e049fb088cd956e083d5a1039b33cdf0ca907e713bba7feaaf1b080b7` |
| DTB section | `2cd64d43a4f6b89a7c5523f3ef73fbb84dcad92c6d857e649cd1f0baa7c0080e` |
| dtbo.img | `97a4864fee4e61892d733962d1ec76f8d14b52bc19e6f47440bc27d9dfc4bd0c` |
| Saved stock FDT | `75593f93beef0fe659d595bc1eb23e515bcea8023b38256e808e5528bf891560` |

The vendor_boot v4 DTB section starts at byte 21,819,392. All four concatenated FDTs and eleven DT table entries were parsed individually. Overlay table indices differ from Samsung board IDs. The selected host merge retains the SoC model at root. The saved stock root takes the overlay model.

| Decompilation | Input model or scope |
|---|---|
| [mainline.dts](../../workspace/private/outputs/s22plus-dt-reserved-20261220/mainline.dts) | Samsung Galaxy S22+ RAM canary (H0) |
| [stock-soc-00.dts](../../workspace/private/outputs/s22plus-dt-reserved-20261220/stock-soc-00.dts) | Qualcomm Technologies, Inc. Waipio v2 SoC |
| [stock-soc-01.dts](../../workspace/private/outputs/s22plus-dt-reserved-20261220/stock-soc-01.dts) | Qualcomm Technologies, Inc. Waipio SoC |
| [stock-soc-02.dts](../../workspace/private/outputs/s22plus-dt-reserved-20261220/stock-soc-02.dts) | Qualcomm Technologies, Inc. WaipioP v2 SoC |
| [stock-soc-03.dts](../../workspace/private/outputs/s22plus-dt-reserved-20261220/stock-soc-03.dts) | Qualcomm Technologies, Inc. WaipioP SoC |
| [stock-dtbo-00.dts](../../workspace/private/outputs/s22plus-dt-reserved-20261220/stock-dtbo-00.dts) | Samsung G0Q PROJECT (board-id,01) |
| [stock-dtbo-01.dts](../../workspace/private/outputs/s22plus-dt-reserved-20261220/stock-dtbo-01.dts) | Samsung G0Q PROJECT (board-id,02) |
| [stock-dtbo-02.dts](../../workspace/private/outputs/s22plus-dt-reserved-20261220/stock-dtbo-02.dts) | Samsung G0Q PROJECT (board-id,04) |
| [stock-dtbo-03.dts](../../workspace/private/outputs/s22plus-dt-reserved-20261220/stock-dtbo-03.dts) | Samsung G0Q PROJECT (board-id,05) |
| [stock-dtbo-04.dts](../../workspace/private/outputs/s22plus-dt-reserved-20261220/stock-dtbo-04.dts) | Samsung G0Q PROJECT (board-id,06) |
| [stock-dtbo-05.dts](../../workspace/private/outputs/s22plus-dt-reserved-20261220/stock-dtbo-05.dts) | Samsung G0Q PROJECT (board-id,07) |
| [stock-dtbo-06.dts](../../workspace/private/outputs/s22plus-dt-reserved-20261220/stock-dtbo-06.dts) | Samsung G0Q PROJECT (board-id,08) |
| [stock-dtbo-07.dts](../../workspace/private/outputs/s22plus-dt-reserved-20261220/stock-dtbo-07.dts) | Samsung G0Q PROJECT (board-id,09) |
| [stock-dtbo-08.dts](../../workspace/private/outputs/s22plus-dt-reserved-20261220/stock-dtbo-08.dts) | Samsung G0Q PROJECT (board-id,10) |
| [stock-dtbo-09.dts](../../workspace/private/outputs/s22plus-dt-reserved-20261220/stock-dtbo-09.dts) | Samsung G0Q PROJECT (board-id,11) |
| [stock-dtbo-10.dts](../../workspace/private/outputs/s22plus-dt-reserved-20261220/stock-dtbo-10.dts) | Samsung G0Q PROJECT (board-id,12) |
| [stock-merged-00-10.dts](../../workspace/private/outputs/s22plus-dt-reserved-20261220/stock-merged-00-10.dts) | Qualcomm Technologies, Inc. Waipio v2 SoC |
| [stock-effective-reserved.dts](../../workspace/private/outputs/s22plus-dt-reserved-20261220/stock-effective-reserved.dts) | Saved FYG8 effective stock reserved-memory subtree only |
