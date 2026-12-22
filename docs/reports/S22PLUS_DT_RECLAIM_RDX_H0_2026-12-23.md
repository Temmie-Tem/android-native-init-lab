# S22+ FYG8 · RDX-only reserved memory comparison

**H0, 23 December 2026 · SM-S906N / g0q · Linux 7.2.11-g0q-ram-h0**

**Measured in a VM** — removing the 173 MiB carve-out increased MemTotal by
176,812 KiB (172.67 MiB). **Unknown on the phone** — both the net gain and
whether the AP owns any of these pages at Linux entry. Keep RDX reserved on
hardware. The two private BOOT images are inert, unsealed and unregistered.
No handset operation, live controller change or new authority.

## What stock actually releases

**Measured from retained inputs.** The [December 20 crosswalk](S22PLUS_DT_RESERVED_REGIONS_2026-12-20.md)
and its private `regions.json`, `stock-effective-reserved.dts` and
`mainline.dts` identify the same half-open interval
`[0x800c00000, 0x80b900000)` (0xad00000 bytes, 44,288 4 KiB pages).
Stock declares `sec_qcom_rdx_bootdev_region@800C00000` as
`samsung,carve-out` without no-map or reusable. Its one DT consumer,
`/soc/samsung,qcom-rdx_bootdev`, takes memory-region index 0. Mainline
instead reserves those exact bytes as an unreferenced no-map child.

* The FYG8 vendor ramdisk's normal `modules.load` lists `sec_debug.ko`
  at line 105. The RDX module is on the recovery list and, importantly,
  in **vendor_dlkm** `/lib/modules/modules.load` at line 215. On a copy of
  the extracted F2FS image, inode 278's first 16 KiB needed LZ4 expansion.
  The reconstructed 26,464-byte module matches the vendor ramdisk module
  byte-for-byte (SHA-256 `3591fd6438b23c86051aa31c8a9e83912dbcff880a483fbb513125e47a3e3212`).
  A load list establishes intent only.
* In Samsung's retained P290 kernel source,
  `drivers/samsung/debug/common/sec_debug_main.c` lines 26–53 and
  `include/dt-bindings/samsung/debug/sec_debug.h`, LOW (0x4f4c) returns
  the truth value of `force_upload`. MID joins that branch only with
  SEC_FACTORY. Other levels use `enable` (default 1).
  In the shipped `sec_debug.ko`, the comparison at 0x32c in the text
  disassembly and conditional select at 0x330 select force_upload for
  LOW alone. The RDX module calls that exported function and branches on
  false. The compile-out stub does not explain this binary.
* The [October FYG8 capture](S22PLUS_FYG8_ABL_DT_HANDLING_H0_2026-10-27.md)
  (`s22plus-abl-dt-d0-20261027-1/cmdline.raw`) carries LOW,
  `sec_debug.force_upload=0x0` and `sec_debug.enable=0`. Its bootconfig
  agrees on LOW and force_upload. The [older parameter readback](S22PLUS_SEC_DEBUG_READONLY_PROBE_LIVE_2026-07-08.md)
  is consistent. LOW with nonzero force_upload would retain the area
  even if enable were zero.
* In `drivers/samsung/debug/qcom/rdx_bootdev/sec_qc_rdx_bootdev.c`
  lines 36–54, 102–210 and 246–269, successful DT parsing precedes the
  debug check **at platform probe**. A false result requests a full free.
  After bounds checks the driver zeroes through the direct map, calls
  `memblock_free`, then frees reserved pages only on success. A memblock
  error leaves zeroed but unreleased memory. The helper's `-ENODEV` is
  ignored here and probe continues to create a dummy proc entry.
  A true result keeps the reservation. The write protocol distinguishes
  NULL plus zero count (full free) from a metadata write retaining the
  digest, FIEMAP header and mapped extents up to a page boundary and
  freeing the suffix. A proc entry or a partial free cannot prove full release.

**Measured on historical FYG8 vendor-kernel boots.** Two retained last-kmsg
captures demonstrate different timings. Paths are relative to the main
checkout's private `runs/`. These were experiments, so their observations
do not establish a universal retail boot sequence.

* [O11](NATIVE_INIT_V3409_S22PLUS_O11_LIVE_PASS_2026-07-10.md),
  `s22plus_o11_stock_first_stage_control_live_gate_20260709T193558Z/android_pstore/postrollback_o11_last_kmsg.bin`
  (SHA-256 `8db1b9211818f654b5c8f50151004dd3373a4c925b8c57aa19c210a8fa157787`),
  lines 594, 1094, 1408, 2080 and 12998. The same module-loading task
  reported debug disabled at 3.855656 s and **177,152 KiB freed at
  3.896560 s** before module load completed. At 21.834288 s the driver
  reported a null base in rdxd context, consistent with the full free.
* `s22plus_v3443r_high_panic_20260711T015902Z/post_recovery_last_kmsg.bin`
  (SHA-256 `7791a811db90cf4fa145fa44756d941d3e6efd6ead6229a8ce7ed1433aff0574`),
  lines 3003, 3881 and 15807. Module loading completed first. The same
  **177,152 KiB** free appeared at **22.578163 s in rdxd context**.
  The line alone does not identify the arguments of the proc write.

**Inference.** The October parameters select the full-free branch if they
reach the driver unchanged. The July logs prove that FYG8 has actually
returned the full page count later in boot. Deleting the DT reservation
permits early mapping and allocation before a driver can check policy or
zero the range. Neither historical free establishes this earlier handoff.

**Unknown.** We lack a firmware lifetime guarantee from bootloader handoff
through reset, AP assignment evidence from Gunyah and secure firmware, and
evidence that no DMA, SMMU mapping, dump producer or warm-reset reader still
uses these bytes. The kernel starts 1 MiB above RDX. That gap proves
placement only. A clean boot, System RAM label or missing remoteproc class
cannot answer ownership or preservation of crash evidence.

## Build and audit

The private root below is `workspace/private/outputs/rdx-h0/` in this worktree.
[rdx.py](../../workspace/public/src/platform/base_v2/dtmem/rdx.py) uses
local copies in `inputs/` of the ACM `board-r167` inert donor, sealed
ACM kernel and DTB, matching config and release, FYG8 live FDT and
canary uniLoader source and relocation patch. It applies the existing
early ACM board rendering for 1,800 s. With no flag it builds `plain/`.
`--probe` builds `probe/`. Both omit RDX. The only different initramfs
member is `init`. The retained kernel SHA-256 is
`ac4f605ad97d25cfc7c8358c77dd1e7c53ef184aae87f91b3e9267d138db4591`.

The normal [canary audit](../../workspace/public/src/mainline/s22plus_canary_h0/prepare.py)
passes the parent and rejects the candidate. The separate H0 keyword
requires the exact live FDT, exact candidate bytes and exactly one gap,
with just one stock interval intersecting it. The build removes
`g0q-retained-6@800c00000` using fdtput after checking the original
DTB and properties. Every other parsed property, the reserve map and five
RAM banks match. Fixed children fall from 50 to 49. The result explicitly
reports incomplete no-map coverage. [Loader placement](../../workspace/public/src/mainline/s22plus_canary_h0/build_loader.py)
still excludes RDX from destination writes. No default exception or generic
range option was added.

| Private artifact | SHA-256 |
|---|---|
| Parent DTB, 141,732 bytes | `2c9f4152421d4dd3be316aa7224b8daa85d1bfdb5ac5ea1b3059171b618e7e19` |
| Both `rdx.dtb`, 141,656 bytes | `72dd97150211a4bd2f7fedeba2513d77630c987136c751745429000a0aba818e` |
| `plain/boot/boot.img` | `aab4f8ee7f72c49b1786e26056c336ad029277a2dcf488458f58ad99adc841ee` |
| `probe/boot/boot.img` | `12aad2ddf13eada0aa617ca94117a424c5b403258f0b9449174a3b1a21467ba3` |
| `probe/loader/source/uniLoader` | `77eb20dc85a3d13da8dd18a7fccb9f993ffab65fa7ddaac7fa3dc268c004fc0c` |

**Measured.** Private `repack.py` used the existing boot-v4 repack and
readback checks, stopping before AP creation. Both 96 MiB images retain
the outer ramdisk and trailer. Each contains the expected uniLoader and
exactly one copy each of the Image, DTB and inner archive. Retained
signature bytes do not authenticate the modified images.

## Observation and VM evidence

The optional [guest probe](../../workspace/public/src/platform/base_v2/dtmem/memory.inc)
takes one pre-service snapshot in the wire child before its uid drop.
It reads proc meminfo and iomem, OF child properties (hex bytes and flag
presence), remoteproc names and states, and both memblock debugfs arrays.
The overlay tries a private read-only debugfs mount and drops that view
after capture. It never opens physical memory, maps a carve-out, walks
pages, writes a remoteproc control or prints the snapshot to ACM.
Missing files and per-file overflow carry errno. The directory cap is
128 entries, each text file is bounded to 64 KiB, and aggregate overflow
suppresses the reply. Missing or truncated observations remain unknown.

The opt-in copy of BV21 accepts an `M` challenge only on its existing
diagnostic side after startup. It uses the existing per-boot key, slot check,
fresh token and signed response. The zero cursor selects the snapshot.
It grants no contact credit or deadline extension. [observe.py](../../workspace/public/src/platform/base_v2/dtmem/observe.py)
constructs and verifies bytes offline. The snapshot timestamp is boot time
at capture, independent of the later reply. The normal service decoder,
operation schedule and live controller have no new behavior. A future
collector would need to retain this private response and use the separate
decoder. Authentication alone provides no confidentiality.

**Measured, exact embedded board payload.** A copy of the QEMU entry
harness loaded the probe image's actual uniLoader on one Cortex-A76
with a sparse address space covering all five banks. A control rebuilt
with the original DTB matched all 61,287,792 loader bytes outside the DTB
slot at offset 44,355,584. The two 15 s instruction translation traces
(`board.trace`, `control.trace`) show Linux entry, early reserved-memory
scan, paging, `memblock_free_all`, `kernel_init` and CPU bring-up. Both
show `__ipi_send_mask`, a synchronous EL1 abort, `do_translation_fault`
and `die_kernel_fault`. Neither demonstrated userspace init or delivery
of a snapshot. The final newly translated block is in `cpu_do_idle`.
Translation order is not a full instruction or exception log. The ACM
vmlinux used for symbol matching reproduced the exact Image via objcopy.

**Inference.** This fault reproduces with RDX intact. The board describes
the GIC distributor and redistributors at 0x17100000 and 0x17180000,
while virt exposes them at 0x08000000 and 0x080a0000. The mismatch is
consistent with a failure on the interprocessor interrupt path. Neither
causation nor RDX safety follows. QEMU started at the loader, skipping ABL.

**Measured, diskless QEMU virt comparison.** The local ACM harness copy
used the exact Image, a test PID 1 with the same compiled probe source
and BV21 responder, two Cortex-A76 CPUs and a virtual DT. Sparse guest
address space allowed the original high addresses. Linux received 768 MiB
low and 256 MiB high usable memory. The two trees project retained-5 and
the presence or absence of retained-6 from the respective board DTBs.
Both boots reached the observer and powered off. Peak QEMU RSS stayed
below 300 MiB per boot. Raw exchanges and decoded snapshots are
`{retained,released}.{raw,txt}` alongside `fixture.py` and `model.py`.

| One sample per boot | Retained | Released | Difference |
|---|---:|---:|---:|
| Boot time, ms | 1,199 | 1,188 | −11 |
| MemTotal, KiB | 715,812 | 892,624 | +176,812 |
| MemAvailable, KiB | 639,560 | 797,736 | +158,176 |
| CmaTotal, KiB | 32,768 | 32,768 | 0 |

The released range joins System RAM and loses NOMAP in memblock/memory.
It was absent from memblock/reserved even in the control. Retained-5
stays NOMAP in both. Remoteproc returns ENOENT in both, consistent with
CONFIG_REMOTEPROC being off. MemTotal gained 340 KiB less than the gross
interval. The cause of that difference and steady-state availability
remain unmeasured.

**Checks.** Ten existing mainline canary tests passed. The private
`check.py` ran 59 DT checks, including deletion of
each of the remaining 49 nodes, partial coverage, changed flags, model
and stock drift. The native fixture checked a synthetic offline remoteproc
and missing files, a 65,537-byte input and aggregate overflow in three
cases. Each guest exercised six requests over a socket pair
with PL011 carrying the test traffic. Only the valid request returned
bytes. Pre-ready, wrong path, wrong MAC, wrong slot and nonzero cursor
returned none. The host also rejected truncation, tamper, foreign boot and
a different challenge on both replies. No physical network was involved.
The exact probe loader passed 20 Unicorn cases and 1,051 copy checks,
including the handoff with only the expected initrd edits to the DT and
a malformed-tree refusal (`probe/unicorn/`).

**Limits of the checks.** The separate GDB entry suite did not complete.
Sandboxed loopback was unavailable. A stdio run reached EL1 relocation
and wrote a comparison result but timed out at shutdown. A second reached
the breakpoint and lost the connection at its time limit. The optional
repeat was cancelled while waiting for the shared VM lock. No EL1–EL3
suite pass is claimed. The board traces above came from separate runs.
The past-failure checklist's artifact, ABI and wire checks cover the
embedded bytes, ARM64 fixture and authenticated exchange. The production
station, time budgets, hardware and return path remain untested here.

## Ranked follow-up

**Inference, gross upper bounds.** These ranks favor isolating an owner
before increasing exposure. All have high or very high risk while ownership
is unresolved. The remaining 12 whole candidates total 424.109375 MiB.

| Rank | Candidate | MiB | Risk and next evidence |
|---|---|---:|---|
| 1 | CVP then camera LX7 | 7 + 8 | High. Check each media firmware load, power state and DMA lifetime independently. |
| 2 | CDSP | 32 | High. Establish compute firmware shutdown and AP assignment. Exclude secure heap. |
| 3 | SLPI | 25 | High. Rule out always-on sensor activity and verify the 23 MiB stock extent plus 2 MiB tail. |
| 4 | ADSP group | 46 | High. Reconcile all 59 MiB of stock audio ownership. Only retained-0, mainline video, ADSP and retained-1 contribute 5 + 7 + 33 + 1. Keep the mixed 13 MiB excluded. |
| 5 | MPSS | 306 | Very high. Require independent modem, PAS, VM and DMA lifetime evidence across reset. Keep RMTFS and shared buffers separate. |
| 6 | IPA firmware, GSI and GPU zap | 0.109375 | Very high for 112 KiB. Defer pending modem and secure-loader ownership evidence. |

Investigate the separate 44 MiB stock gap in the mixed secure-heap node
on the host before splitting anything. Never count the entire 70 MiB
as available. Keep all KEEP and UNKNOWN nodes unchanged.

**Operator decision.** Favor a separately reviewed observation with all
reservations intact before considering any physical reclaim. Decide whether
to pursue that baseline and firmware ownership evidence. Neither private
image here is that baseline. A VM cannot reproduce Samsung boot policy,
Gunyah assignment, secure-world activity, independent DMA, reset retention,
handset service timing or recovery.
