# S22+ FYG8 · RDX-only reserved memory comparison

**H0, 23 December 2026 · SM-S906N / g0q · Linux 7.2.11-g0q-ram-h0**

**Measured in a VM** — removing the 173 MiB carve-out increased MemTotal by
176,812 KiB (172.67 MiB). **Unknown on the phone** — both the net gain and
whether the AP owns the interval at Linux entry. The selected comparison
now has two provisioned early-ACM BV21 deliveries. Both are unregistered.
No handset operation, live controller change or new authority.

## Selected 30-minute A/B comparison

**Built, unregistered.** Under `workspace/private/outputs/rdx-pair/`,
`A/delivery/` and `B/delivery/` each contain a BOOT-only `AP.tar.md5`,
`boot.img`, `delivery.json` and the private station inputs. A keeps all 50
reservations. B deletes only retained-6, with the other 49 nodes and all
non-RDX DT properties equal. Each requests 1,800 seconds of service.
These are the comparison images. The earlier inert `rdx-h0` pair below
was for development and lacks A.

[Pair builder](../../workspace/public/src/platform/base_v2/dtmem/pair.py) ·
[late helper](../../workspace/public/src/platform/base_v2/dtmem/late.inc) ·
[page test](../../workspace/public/src/platform/base_v2/dtmem/rdx_pages.c)

| SHA-256 | A, intact | B, RDX released |
|---|---|---|
| AP.tar.md5 | `f8e28b7c8d9914c32044b6ba641736427b07783c6dec4500369d87be559b0355` | `a982ff0d174c7545b0e2fbedc9dd4dcd120a15787a2bc1e56444e3516558968f` |
| boot.img | `e8bde9e20b4d682842f9cf85984da1e65ad5495d812d1d74cd3a3eb79cd73020` | `f81bce676004276d4266f5cf88bffd22b73d34a0135e44705fba5c5386224e86` |
| delivery.json | `5dfb3e4a578ffd928a0da72b92e0bfe83d9ff127daba991efe6cc95a5487d383` | `eb6228dcd06cfbb92c432ae557a27b621c3771ec9d2f952d53b13fdf60cb016b` |
| DTB | `2c9f4152421d4dd3be316aa7224b8daa85d1bfdb5ac5ea1b3059171b618e7e19` | `72dd97150211a4bd2f7fedeba2513d77630c987136c751745429000a0aba818e` |
| initramfs | `f094aec1e2be733aa0edbe4cf863d66138fa585e8d53c41cc099d78df78291f0` | `53a456f26e65642dd5839ac4769f92b7c80580f50c6e7934fd290789b8abfd2b` |
| PID 1 | `c8e541c166088931788362be5ba60bef1b25c4b2d23e602edbf99edba47a45c2` | `0487df857dcda7a671d336cc33b56031e924120e3b6dcd9051ea3edacf224cbe` |
| uniLoader | `aa6d9a4265b3adc207a113aaa7722985fce174f36b9b7e9a1bbe4a1a8cc8c51f` | `0a086141e48f68e2c0027d92c0dcc6c0fb11c2fa51ffc49b0e535304bcbc1d1a` |
| rdx_pages.ko | absent | `84806fcbd95162126bab2d0c5cd7f3462e82d0049137e98890f8d7b54e163ff3` |

**Measured provenance.** Both use the December 21 early-FSA board's exact
generated sources before applying the common probe and comparison edits.
The same retained ACM Image and config, transport, watchdog, early mux,
thermal limits and station policies are in both. The build used local copies
of the matching ACM source tree, generated headers, scripts and Module.symvers.
The two initramfs archives differ only in PID 1, fresh per-image study
bindings and station authentication keys, and the B-only module. The provisioned donor
supplies the existing TLS identity, Wi-Fi configuration and network constants.
The private client key remains host-side. Do not publish these directories.

**Lean compatibility measured offline.** Using local copies of the inactive
`s22-lean` files, both APs passed `_pin` and `_check_boot`, including the
single deterministic boot.img.lz4 member and 96 MiB BOOT digest. Each
`Station` reached its first LAN measurement, where the test stopped
before any live observation. On each delivery the constructor rejected
a swapped delivery, wrong BOOT, wrong ACM identity and one second below
the minimum return window. Both mutual TLS 1.3 handshakes ran in memory.
Checks covered all seven network constants, embedded station inputs and
ELF dependencies (109/110 members, 13/14 modules, 50 resolved objects each).
Private `accept.py` and `accept-final.log` record the rerun against
`s22-lean` commit `0f427a1134`. The tested runner file SHA-256 was
`f79a56cb4a6544eaffe54c949902e47d4d4bfa1b869c85ff78b1718d8ac83587`,
station file `07ea4760097470bb0373b52f62e16179c0b63b69aff074f579fd1c20fa1496e2`.
The test used this worktree as the private root and intercepted only the
LAN measurement boundary in the station constructor.

Use the **new-delivery** station input, with the corresponding AP, BOOT
digest and ACM identity from the same private delivery. The station's
minimum `return_seconds` is 3,287 (1,800 + 1,487). This is separate from
the host recovery and authorization budgets. Absolute paths bind these
receipts to this worktree. A different execution root would require local
copies and rebinding paths and delivery hashes there. No other worktree
was modified. No task, session, catalog entry, grant or dispatch was created.
No new evidence of handset LAN readiness or automatic restoration exists.

### What B tests

**Measured implementation.** Both PID 1 builds attempt `rdx-boot=0/1`
as soon as the early mounts are up and `rdx-acm=0/1` immediately after
early ACM succeeds (A/B). The earlier message relies on printk replay.
The common probe emits numeric `mem-total-kib` and `mem-available-kib`
before service. The lean station does not issue the optional authenticated
M pull. The full snapshot stays behind that request. ACM messages may
be lost and provide no authenticated service or contact credit.

Only B forks a one-shot helper from PID 1 at service epoch +75 s.
It checks the armed service, recent sensor, watchdog and network activity
including a post-start diagnostic contact, and declines to start from +80 s.
Its `rdx-load` note precedes the module call. No watchdog descriptor is
passed to the helper. A load error or verification failure signals failure
to the existing supervisor. No retries. A skip or fork error is inconclusive.

The module takes ordinary order-zero, nonblocking allocations, holding
each until cleanup. The cap is the smaller of one quarter of initial free
pages and 1 GiB. Every 256 allocations it checks for 256 MiB free and a
4 s sampling limit. It also stops on allocation failure or 44,288 hits.
Only allocated pages with frame numbers in the exact half-open interval
enter the test list. No address-directed allocation, PFN-to-page lookup,
raw mapping or access to unallocated content. Normal allocation itself
can use the released memory before this point, including at early boot.

`rdx-before` reports scanned and selected counts immediately before
writes. The module fills every 64-bit word of each selected 4 KiB page
with a page- and word-specific pattern. A memory barrier separates writes
from a second page-by-page verification pass. An 8 s elapsed limit from
module entry is checked between pages. `rdx-after` records the verified
count, selected count and status before freeing every held allocation.
Cleanup is outside the time check and bounded by the allocation count.
`rdx-return` carries the loader errno after cleanup. No cache bypass or
DMA coherency test. Only a positive verified count with equal selected
count and zero status proves the sampled comparison. Zero hits prove
nothing about writable RDX pages. Full coverage requires all 44,288.
A five-case native fixture checked both interval edges, no hits, a changed
word, timeout and low memory, including cleanup and untouched outside pages.

### Measured on the new pair in QEMU

Four diskless runs used the shared VM lock. The two 15 s exact uniLoader
traces (`A.trace`, `B.trace`) again reached reserved-memory scanning,
`memblock_free_all` and `kernel_init`. Both show `__ipi_send_mask`,
`do_translation_fault` and `die_kernel_fault` before any evidence of
userspace init. The board/virt interrupt-controller mismatch discussed
below remains a plausible explanation. Neither board boot reached the
page test in this model.

The other two runs used the same Image, the earlier virt DT projections
and a fixture PID 1 with each new guest's observer code. The B fixture
also used the actual packaged module and helper with simulated healthy
service inputs and the real 75 s delay. Each authenticated snapshot
matched its numeric printk notes. Five invalid requests and four altered
reply or challenge checks per guest were rejected. PL011 carried fixture
traffic. The notes were read from the kernel log, so these tests do not
prove arrival over physical ACM.

| One sample before the helper | A | B | B − A |
|---|---:|---:|---:|
| MemTotal, KiB | 715,812 | 892,624 | +176,812 |
| MemAvailable, KiB | 639,496 | 797,724 | +158,228 |
| CmaTotal, KiB | 32,768 | 32,768 | 0 |

B scanned 53,971 allocations. **38,549 of 44,288 RDX pages were selected
and all 38,549 verified** (150.58 MiB, 87.04%). The other 5,739 were
untested. The before and after messages were 1.100 s apart, with status
and loader return both zero. A had no page-test module. Both fixtures
powered off. Private evidence is in `vm-A/` and `vm-B/` under the pair
root, including `notes.log`, raw replies and decoded text. The fixtures
did not simulate 30 minutes of station operation or a handset restore.

### Expected results and interpretation

**Inference.** A should retain NOMAP for RDX. B should merge the interval
into System RAM and gain close to 173 MiB of MemTotal before the late test.
Compare at the same stage with equal CMA and bank geometry. MemAvailable
is workload-dependent and may drop temporarily during sampling. A clean
30-minute service with no verified pages establishes no write coverage.
A sample pass cannot exclude a later firmware or reset-time reader.

| Observation | Interpretation |
|---|---|
| A succeeds, B stops before the first marker | Possible early mapping or allocation fault. Missing ACM, boot failure and a lost note remain alternatives. |
| B reports load but no before note | Check module load and ordinary allocation pressure before attributing anything to the test stores. |
| B loses progress between before and after | Look for synchronous external abort or SError, interconnect protection faults or a hypervisor stage-2 denial identifying this exact physical interval. A translated virtual fault address alone is insufficient. |
| After shows −5 or verified less than selected | −5 means a word mismatch. −110 means timeout. A mismatch while held suggests another writer, aliasing or memory failure. It cannot name firmware by itself. |
| Firmware or hypervisor explicitly attributes this interval to another owner, or a correlated DMA fault names the bus master and matching physical mapping | Strong ownership evidence. Retain the assignment, syndrome and timing. An IOVA alone is insufficient. |
| Watchdog reset, disconnected station, missing logs or successful Android return alone | No attribution to RDX. An independent recovery observation says nothing about page ownership. |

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

**State on this phone.** The saved October cmdline also reports
`sec_debug.dump_sink=0x0` and the bootconfig has
`androidboot.em.rdx_dump=false`. The later December 23 preflight in
`s22plus-bv2-early-fsa-attended-h0-20261221-1/task-1/operation-0001/io-preflight/session-properties.stdout.bin`
again reports `ro.boot.debug_level=0x4f4c` (raw SHA-256
`9c8b8b9c7856ac1fd377ce1f23766d6e05565d9eb18abe0a569a8923e2836d4f`).
It did not reread force_upload. That run's saved ACM log still lists
retained-6 as NOMAP at line 56 and shows service at boot +60.324 s.
The last combined evidence supports ordinary LOW with forced upload off.
The current bootloader latch, a future crash path and any later operator
changes are unknown. An upload offset does not indicate active upload.

**B has no runtime dependence on sec_debug.** It always omits RDX. The ACM
kernel forces its own command line, uses the linked DTB, and has no Samsung
RDX release driver. The inactive runner's separate LOW precondition does
not establish force_upload. The safety inference depends on firmware no
longer needing the pages. Forced upload or active dump retention would
undercut that inference. Even LOW plus zero cannot establish early release.

**Unknown.** We lack a firmware lifetime guarantee from bootloader handoff
through reset, AP assignment evidence from Gunyah and secure firmware, and
evidence that no DMA, SMMU mapping, dump producer or warm-reset reader still
uses these bytes. The kernel starts 1 MiB above RDX. That gap proves
placement only. A clean boot, System RAM label or missing remoteproc class
cannot answer ownership or preservation of crash evidence.

## Earlier inert build and audit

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

## Earlier observation and VM evidence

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

**Operator decision.** The comparison is prepared. I recommend A first. Any physical
use and its recovery arrangements remain a separate operator decision.
The inactive runner and unregistered packages provide no such authority.
A VM cannot reproduce Samsung boot policy, Gunyah assignment, secure-world
activity, independent DMA, reset retention, handset service timing or recovery.

## Panic recovery check built with the same packager

[panic.py](../../workspace/public/src/platform/base_v2/dtmem/panic.py) keeps
all reservations and adds one block to the PID 1 loop: five minutes after
the station service starts it writes `c` to `/proc/sysrq-trigger`.
**Measured in a VM** with the exact phone kernel (`ac4f605ad97d`): a panic
at about 3 s ended in a reset 10.4 s after launch. The same init without a
panic was still running when stopped at 40 s. The lean runner's offline checks accepted the
delivery. **Unknown on the phone:** the reset destination after a panic, and
the re-entry that must refuse the spent permit and request Download.
AP `a93a5c754822e605…`, BOOT `64d8305830c68c84…`, unregistered.
