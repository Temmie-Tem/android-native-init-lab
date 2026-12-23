# FYG8 BV2-30M early ACM return to Download · 2026-12-21

**Leading diagnosis — an optional FSA4480 read can now end the boot.**
Both preceding successful 12-hour runs reported FSA read failure *and a
successful MAX77705 CONTROL1 read*. Option B newly rejects their shared
error counter. One failed FSA read suffices to make PID1 immediately ask
its guardian for Download, before either the COM_USB write or the
already-USB skip, before the first guardian note and before WLAN.
This reproduces offline. Whether this handset reached that branch is
**unproved**. The same endpoint can come from an earlier bind failure or
from ABL without any Linux execution.

## What returned, and when

Read-only reconstruction at `eea55873ac`. The owner under
`workspace/private/outputs/s22plus-bv2-early-attended-h0-20261220-1/task-1`
has task SHA-256 `e60b56cb6c6925258a961133aa76027f195dd7d7990b945224c1939231914137`
and closure `4d92015deaf226710a4dd80e5a326da532f4c5f5a88e525af75c3d1528acd7f2`.
One N and one original A, `ANDROID_CLOSED_HEALTHY`, scientific
`NO_PROOF`. The terminal proves original A return and records automatic
Download arrival and A dispatch. It does **not** prove the automatic
trigger, automatic recovery mechanism, mainline PID1, or any replay right.

* The operator observed transfer completion at 02:20:14 KST, disconnect,
  no `1d6b:0104` or CDC-ACM and Samsung `04e8:685d` at 02:20:44.
  The registered recovery transfer succeeded. That identifies real
  Download and rules out an upload-only endpoint at the observed return.
* Under `operation-0001`, the completed `install-native-first.json` raw
  record has mtime 02:20:14.587527. Three saved endpoint birth captures
  matching the target of `io-mainline-auto-recovery/observation.json`
  agree on 02:20:44.290741. Difference **29.703 s**. The recovery launch
  record dates to 02:22:23.147. Waiting for evidence and later recognizing
  the endpoint adds host time. It cannot extend candidate uptime.
* `io-mainline-evidence/station/acm/result.json` reports ABSENT, zero
  opens and zero bytes, consistent with the hashed log. Neither
  `route-consumed.json` nor `consumed.json` exists. The host evidence
  timeout gives no stage or reboot reason. An earlier host tty open
  cannot help when the composite never appears. The [rev168 replay
  loss](S22PLUS_BV2_ACM_12H_2026-12-20.md) occurred **after** enumeration.
  Its roughly 67 s host opening interval includes firmware time. Live
  peer and service notes carried kernel times 45.674 and 60.326 s.

### Estimating the guest window

Use the two healthy owners ending in `bv2-12h-attended-h0-20261219-2`
and `bv2-acm-12h-attended-h0-20261219-1`. Subtract the guest BOOTTIME
stamp in the accepted BV2ROUTE packet (byte 56, big-endian ms) from
the host interval between transfer capture and saving that packet.
For return, measure from saving BV2CLOSE after disarm to Download
endpoint birth. These are proxies including packet and filesystem delays.

| Healthy comparison | Estimated host interval before guest clock | Close to Download | BEGIN CONTROL1 | FSA status / total errors | Write after mux start |
| --- | ---: | ---: | --- | --- | ---: |
| [rev167 run 2](S22PLUS_BV2_12H_RUN2_2026-12-19.md) | 25.416 s | 3.857 s | OPEN at 13 ms | 0xff / 3 | 3.319 s |
| rev168 ACM | 25.412 s | 3.866 s | OPEN at 13 ms | 0xff / 3 | 3.325 s |

Transferring these estimates gives **about 0.43 s** from Linux clock
origin to an equivalent return request (29.703 − 25.412 − 3.866).
This is a consistency check, with no measured N uptime or error bound.
Reset origin, clock offsets, firmware, shutdown work and host latency
can differ. An ABL-only fallback would invalidate that decomposition.
The [older broken interpreter case](S22PLUS_BV2_12H_ACTIVATION_H0_2026-12-18.md)
(`bv2-12h-attended-h0-20261219-1`) gave **29.708 s** by the same
host measure. An immediate pre-WLAN exit fits remarkably well. Milliseconds
of agreement cannot identify the failing check.

## The new veto and its reproduction

Board line references below use the generated `board02` under private
`s22plus-bv2-early-perboot-board`, compared with
`s22plus-bv2-acm-12h-board/board01`. I checked the generated hashes
against the sealed board inventories and rebuilt the physical ARM64
static PID1 from its recorded command to identical bytes.

The [overlay](../../workspace/public/src/platform/base_v2/acm_early/build_early.py#L17-L38)
moves setup from the observer after the WLAN decision to PID1, makes ACM
mandatory, and reverses `mx_begin()` and `usb()`. Rev168 `init.c:197–205`
had no overall error veto after `mx_begin`. In option B the
[early loop](../../workspace/public/src/platform/base_v2/acm_early/early.inc#L4-L45)
requires a live guardian, recovery platform and bound gadget, then
rejects a bad adapter, missing status or initial UIC, **any**
`mx.io_errors`, an IC change or failed initial CONTROL1.

1. `board.inc:347–354,469–499` uses the same counter for required
   PMIC and USB-C reads and diagnostic FSA address 0x42 registers
   0x00, 0x04 and 0x05. The CONTROL1_R mailbox follows the FSA reads.
   Thus the read can succeed and the overall decision still fail.
   Even a retained 0x09 cannot reach the skip on that path.
2. I rechecked both saved station hellos with the bound public certificates,
   nonce and boot context using [hello_info and admit_route](../../workspace/public/src/scripts/revalidation/s22plus_early_station_v1.py#L66-L87).
   Their signed 832-byte records have valid initial UIC, BEGIN UIC 0x80
   (mailbox response), CC interrupt 29 (initial latch excluded), BC
   0x82, CC0 0xa1, CONTROL1 0x3f, gate written once. The same FSA
   signature appears in [earlier route work](S22PLUS_MAINLINE_MAX77705_ROUTE_RUN_2026-11-26.md)
   and [W3](S22PLUS_W3_USB_2026-12-13.md).
3. The three errors are consistent with all three FSA reads failing.
   The signed record has a cumulative count and no per-register errno.
   `mx_read` returns −1 on error and the code ORs shifted returns.
   A first failure alone can give 0xff. Shifting a negative signed
   value also lacks portable C semantics. Treat 0xff as evidence of
   failure, never a precise three-bit census or proof of an absent chip.

I compiled the two generated includes for static ARM64 with the
[fixture](../../workspace/public/src/platform/base_v2/acm_early/fixture.inc)
and ran under user-mode QEMU. I stubbed PID, guardian, platform, bind,
clock, adapter and mailbox, held required status stable, and injected
all eight subsets of the three FSA failures in each initial mux state.
The assertions checked CONTROL1 success, no IC change, decisions, write
attempts, error count and rejection of a second call. **16/16 passed.**

| FSA fault | Initial OPEN | Initial COM_USB |
| --- | --- | --- |
| None | pass, one write, 4.2 s synthetic sleeps | pass, zero writes, 1 s sleep |
| Any of seven nonempty subsets | refuse, zero writes, zero sleeps | refuse, zero writes, zero sleeps |

The all-three case reproduced 0xff and three errors. Zero sleeps excludes
I/O and actual setup time. CONTROL1_R itself uses command and strobe
transactions. Zero here counts only CONTROL1_W. The harness ends at
the return value. The following PID1 `D` dispatch and guardian are
established by source inspection.

## Provider order on the sealed g0q tree

Kernel paths refer to the matching 7.2.11 build under private `acm/src`
and `acm/kernel`. I decompiled the embedded DTB. The kernel config and
System.map put GENI SE, GENI I²C, i2c-dev, Qualcomm DWC3 and nvmem
reboot-mode registration in built-in device initcalls. Late deferred
probe processing and async synchronization precede userspace
(`drivers/base/dd.c:340–371`, `init/main.c:1553–1579,1663`).
An unresolved supplier can still defer beyond PID1. A configured 10 s
deferred probe timeout gives no universal readiness guarantee.

* **DWC3 first.** Enabled `usb@a600000` uses SM8450 Qualcomm DWC3,
  USB2 PHY, high-speed peripheral, `usb-role-switch`, no extcon property.
  With `CONFIG_USB_ROLE_SWITCH=y`, `dwc3_get_extcon` returns NULL here
  (`drivers/usb/dwc3/core.c:2006–2053`, `dwc3-qcom.c:610–708`).
  There is no required MAX77705 extcon probe. Clocks, resets, PHY,
  power and interconnect still matter. `board.inc:62–114` polls an
  empty or missing UDC class every 10 ms to **absolute 120 s**. A
  persistent missing UDC is a poor fit. It requires exactly
  `a600000.usb` before binding. A wrong or multiple UDC, other lookup
  error, configfs or link error, failure to create NCM then ACM,
  unexpected ACM port/console or failed UDC write can refuse immediately.
  The class entry proves publication only. Physical attach and host
  enumeration can still fail. `f_acm.c:800–823,891` and
  `u_serial.c:1077–1113,1165–1182,1330–1338` show port zero requests
  console allocation at line creation. Reading console 1 checks the
  allocated object, independent of DTR or host open.
* **Adapter second.** Enabled `geniqup@9c0000/i2c@994000` is GENI
  (DT symbol `i2c5`). No child MAX77705 or FSA4480 client is declared.
  PID1 does raw adapter transactions. There is no chip-driver probe
  barrier. GENI setup includes protocol, resources and transfer mode
  before adapter registration (`drivers/i2c/busses/i2c-qcom-geni.c:1011–1159`).
  i2c-dev attaches through its notifier and bus walk. PID1 scans once
  for the unique `994000.i2c` parent and opens its matching node
  (`board.inc:358–400`). Missing, ambiguous, not yet published or open
  failure is immediately fatal. PMIC identity at 0x66, USB-C at 0x25,
  latch/status or mailbox may also fail on an already registered bus.
  No evidence dates any physical probe or transfer here.
* **Qualification blind spot.** The [virtual build](../../workspace/public/src/platform/base_v2/acm_early/build_early.py#L106-L128)
  replaces the early platform and USB expression with guardian liveness,
  compiles out adapter discovery, supplies stable synthetic IC reads
  including successful zero FSA data, and models UDC state. Station VM
  uses a virtual path instead of the 32 s physical wait and powers off
  on guardian return. Real-time, accelerated and spent-permit tests
  cannot expose that ordering. The separate dummy_hcd trial exercises
  actual configfs and ACM with a synthetic controller and mailbox. It
  cannot establish board probe order, plug state, or FSA response.

## Return paths and clocks

There is **one explicit physical Download syscall** in the reachable
board path. All the deliberate cases below converge in the independent
guardian. Times are seconds on the guest boot clock unless shown as
increments. They describe eligibility or limits, subject to scheduling
and blocking I/O. They do not date events on this handset.

| Producer and source | Trigger and earliest plausible time |
| --- | --- |
| Before owner, `init.c:255–273`, `guardian_end.inc:1–25` | Mount, console, dup, shared memory, control directory, channel, fork, owner setup, timer initialization or readiness failure parks PID1 (1–4) or exits the helper. Readiness wait up to 3 s. No direct reboot. An already live owner can still expire if the parent loses its acknowledgment or pidfd. |
| PID1 early refusal, `init.c:273–278`, `early.inc` | Immediately after readiness, on duplicate/wrong caller, liveness, platform, gadget, adapter, identity, status, latch, I/O, change, CONTROL1 error or unsupported value. A mailbox wait has 100 polls with 1.5 ms sleeps plus I/O. Sends `D` and parks (6) before the guardian note. A dead guardian cannot carry out that request. |
| Dwell and command, `board.inc:504–663` | OPEN starts 200 ms ticks. Lost coverage, IC change, unreadable/unknown UDC or departure from detached can stop at the first tick. After ≥3 s detached (typically +3.2 s), budget, fresh CONTROL1_R, double UDC sample, interrupts, BC/CC/status, VBUS, SDP/CDP, sink, 50 ms freshness, deadline, payload, strobe, response or echo failure can end the attempt. A write attempt is consumed before I/O. No retry. |
| Early exit checks, `early.inc:21–45` | A confirmed USB skip at either read or a successful write still requires a 1 s gap. Interrupted sleep, guardian loss or the 119 s clock guard can refuse. Final tick records evidence without another early result check. Successful skip from BEGIN adds ≥1 s, successful OPEN path usually ≥4.2 s before observer. Empty UDC wait separately reaches 120 s. |
| PID1 observer supervision, `init.c:86–89,185–207,278–318` | Immediately after early success, socketpair, fork, ticket, release, namespace, local socket, filter exec or rules failure can end the observer. PID1 polls every 50 ms and on exit, wait error, missing child or deadline asks for `D` and parks (5). The guard channel may close first. Pre-epoch ceiling 150 s, outer ceiling 1960 s. |
| WLAN and peers, `route.inc:22–61`, `init.c:202–249` | A failed absolute sleep can return early. Otherwise start at 32 to <60 s, platform checks around station, helper completion <85 s, BV2ALLOW within 8 s and <90 s. Failures there, device network setup, NCM peer, TLS, signed report, worker or helper setup lead to observer exit. Peer deadline 120 s, stage checks <148 s. A spent permit on re-entry can refuse here without another service. |
| Coordinator, `board_live.inc:159–350` | Lease, workers, permit (<103 s), gauge/thermal, policies, watchdog, panel and promotion checks can refuse. Arming and promotion require ≥60 and <105 s. Armed failure sets stopped and parks, retaining the descriptor. Lost contact, stale readings, lease, helper, panel, power, time, ping or disarm failure can force return. Healthy completion takes 1800 s from service epoch (roughly 1860–1905 s plus completion overhead), with <20 s extra freshness and 1949 s cutoff. |
| Owner itself, `board_guard.inc:66–131`, `ram_guard.h:15–23,70–106` | From readiness, valid D **or** malformed end traffic, channel loss/error, invalid child credentials/ticket, poll or timer event/error, stopped state, promotion, namespace, witness, sample or acknowledgment failure break to return. Unpromoted cutoff 165 s, absolute short alarm 820 s. Active CPU, ping and gauge ages reach 2, 15 and 35 s respectively, or independent completion check fails. Long alarm 2020 s. No traffic required for expiry. |

**Orderly mechanism.** The guardian rechecks recovery readiness and
time before `download.inc:1–3` invokes `RESTART2("download")`. A
persistent platform failure or reaching 825 s unpromoted / 2025 s
promoted exits 73 without the syscall. A returned syscall exits 74.
A failed D send leaves the owner's independent exits in play.
`board.inc:115–175` checks the bound reboot-mode driver, its modes
and the live DT properties. Linux `kernel/reboot.c:288–299,788–796`
calls the blocking reboot notifier. `drivers/power/reset/reboot-mode.c:75–114`
maps the exact name to the DT value **0x15**. `nvmem-reboot-mode.c:20–39`
writes the reboot-reason cell at PMIC SDAM offset 0x48, bits 1–7.
The notifier does not propagate a failed write as proof of success.
ARM64 restart can use EFI if present or the restart handlers including
PSCI system reset (`arch/arm64/kernel/process.c:130–149`,
`drivers/firmware/psci/psci.c:309–330`). The Samsung stock SEC
command parser is absent from this Image and archive. The generic
nvmem mapping supplies the Samsung reason here.

**Other reset paths and limits of attribution**

* Kernel entry, unpack, init exec, fatal PID1 loss or a later kernel
  fault can panic. A normal parked PID1 survives. The forced `panic=5`
  gives approximately 5 s **after panic**, plus handling and reset.
  A detected hard or soft lockup adds roughly the 5 or 10 s detector
  scale first, subject to sampling and other CPUs making progress.
  Hung-task timeout is 120 s. Oops panic is not forced. No crash kernel
  is staged. `kernel/panic.c:719–743` → `emergency_restart` →
  `machine_restart(NULL)` bypasses the orderly mode notifier. A
  generic restart with no matching command likewise supplies no
  Download magic. These require a separate firmware choice, surviving
  reason or subsequent boot and guardian refusal to reach Download.
* Gunyah watchdog is modular, QCOM_WDT disabled. The registration and
  driver modules load only inside the permitted arm path. The 32 s
  bite from open or last ping would first be plausible around **92 s**
  or later. Target kicks every 5 s with a <15 s interval guard.
  `drivers/watchdog/gunyah_wdt.c:136–165,190–202` also has a distinct
  1 ms restart callback at priority 0 behind PSCI at 129. Neither path
  writes 0x15. [W3](S22PLUS_W3_USB_2026-12-13.md) observed a different
  boot denied re-entry before Download, without identifying the reset
  source. No such witness here. Independent firmware, hypervisor,
  power or PMIC resets have unknown timing and destination.
* The [exact FYG8 LinuxLoader study](S22PLUS_FYG8_BOOTLOADER_REBOOT_REASON_AND_RETAINED_MEMORY_STATIC_RE_2026-07-11.md#non-unique-odin-paths)
  maps 0x15 to Download and separately documents the download-fail
  parameter, mission load/auth failure and returned BootLinux handoff
  converging on Odin. Pre-Linux cases have **zero guest uptime**.
  uniLoader itself hangs if the kernel returns (`main/main.c:39–44`).
  A panic after handoff cannot return through that ABL call.
  The same study documents disabling the boot-services watchdog at
  handoff. There is no demonstrated 30 s inherited Download timer.

## AP and BOOT byte comparison

For each task I followed N through delivery, verified AP, decompressed
the sole `boot.img.lz4` and matched the sealed BOOT and embedded
components. Both 100,663,296-byte images exactly match the 96 MiB
original A extent and [packager check](../../workspace/public/src/mainline/s22plus_canary_h0/package_loader.py#L48-L73).
I verified original A against the tasks' boot partition digest.
This uses retained evidence without a fresh partition read.

| Field, bytes unless stated | rev168 | rev169 |
| --- | ---: | ---: |
| AP / compressed member | 40,867,881 / 40,856,995 | 40,867,881 / 40,859,315 |
| v4 kernel field (uniLoader) at 4096 | 61,284,272 | 61,284,640 |
| Outer ramdisk offset | 61,288,448 | 61,292,544 |
| Signature offset | 62,717,952 | 62,722,048 |
| Footer original size including 16-byte marker | 62,722,064 | 62,726,160 |
| vbmeta offset | 62,726,144 | 62,730,240 |
| Embedded gzip archive | 16,783,213 | 16,783,570 |

Only offsets 8 and 9 change in page zero (kernel length). Header
1584 bytes, v4, OS field 402653592, empty outer cmdline. Adding
368 bytes crosses a page with only 80 bytes left. The unchanged outer
ramdisk (1,428,430), signature (4096), Samsung enforcement marker and vbmeta
(2112, flags 0) move one page together. Padding and footer agree.
Retained signature bytes do not establish authentication of a changed
kernel. The loader source `7781b33c87`, patches `77043487eca6` and
`8db0f45195e7`, config and first 64 bytes match. ARM64 text offset 0,
image size 61,792,256, flags 0xa. Retained loader results bind each
binary and report 20 cases and 1,051 aligned copies each. No physical
handoff proof follows.

Linux Image (44,308,992 at loader offset 45,056), DTB (141,732 at
44,355,584) and embedded IKCONFIG match byte for byte. Archive offset
44,498,944 is unchanged. Of 109 ordered entries only static `init`
differs (861,440 in both). Rechecked [ELF layout](../../workspace/public/src/scripts/revalidation/s22plus_bv2_layout_v1.py#L151-L198)
on both archives, 63 ELF including 13 modules, all 50 non-module objects
resolved. The early filter interpreter resolves to
`/network/lib/ld-linux-aarch64.so.1` before station mounts in both.

No DT bootargs override. Both force the following kernel command line.

```text
rdinit=/init clk_ignore_unused pd_ignore_unused ignore_loglevel console=ttyGS0,115200 console=tty0 panic=5 watchdog_thresh=5 log_buf_len=4M
```

No added dump or Download selector. DT `qcom,dload-mode` locates
SCM control, and XBL ramdump memory is a reservation. Neither requests
Odin. Qualcomm full/mini dump control starts zero here and orderly
shutdown requests NODUMP (`drivers/firmware/qcom/qcom_scm.c:39,2847,2884`).
No new size, header, flags or layout defect emerged. Actual installed
bytes, ABL acceptance and execution remain unobserved.

| SHA-256 | rev168 | rev169 |
| --- | --- | --- |
| AP | `c42051835d2449cda5b84234eee19802681fab794427430b9ecf1085c7dfc9d2` | `56d27c6a39fc10948c41360ffc70b19dc69a91e6c5f6e43b6d95b0618cda221b` |
| BOOT | `d331951b71a314661a2d8d63c9f88e55aff534921231bd9d7ff79542f40d527a` | `96a82a49a66620f3d411a20432b5920b67a44ef02279dd87b8242e26980c1be4` |
| Delivery seal | `f958e62ecc4a9d5f9e1aa12180c59fbf3d7e9d07f687cb55016be817dbe44743` | `d7b16e38299928c6bd44dfe15e30ecb83b6d8980d43ad75d5f6fa2c7a74c588d` |

## Ranking and minimal follow-up

1. **FSA diagnostic error → aggregate veto → guardian.** Recurrent
   positive evidence on successful hardware, a newly fatal predicate,
   reproduced immediate rejection and no need for an exceptional reset.
   The prior measurements were later and before bind. There is no sample
   at the new time. Confidence is high in the defect, lower in attribution.
2. **Another immediate early refusal.** Mandatory ACM setup or bind
   could fail before any bus access. GENI publication, chip readiness,
   an unexpected mux value or a live IC change could preempt or accompany
   FSA errors. None has a comparable positive failure record here.
   Unstable first ticks fit better than a failure after the full dwell.
3. **Independent guardian/channel exit or ABL fallback.** Both can
   produce the observed endpoint. Neither has a specific new failure
   signature. A guard platform check that stays failed would prevent the
   explicit request. An observer namespace or filter failure also needs
   the new early gate to have passed first. The historical broken ELF link
   is absent.
4. **Panic, lockup or independent reset** needs additional latency or
   firmware behavior. A full 120 s UDC wait, ordinary WLAN deadline,
   peer timeout, service watchdog bite and soak expiry are incompatible
   with a normal single boot returning in this host interval.

**Independent challenge.** Automatic approval review rejected sending
the detailed nonpublic analysis. Only an abstract question about an
earlier startup and a newly fatal optional check went to `oai`
(gpt-6.3-astra). It judged the ranking plausible and challenged the
extrapolation. The injected result establishes sufficiency. An earlier
failure or successful diagnostic reads on a failing boot would overturn
the ranking. A readiness race could itself cause an FSA error. Record
the first failed decision and actual check results together. This was
a causal rebuttal without access to the repository or evidence.

**Smallest proposed successor change.** First add this fault matrix to
the existing gate test. Keep the same ordering and timing to isolate
one variable. Separate only the three FSA diagnostics from required
errors at the read sites. Preserve the total, capture each return as
an unsigned failure bit and record the first failing stage, boot ms,
required error count, initial CONTROL1 status and resulting decision.
Compute in RAM whether the old aggregate check alone would have
refused. Do not subtract three from a cumulative total or accept a
failed mandatory read. Qualify each required fault alone and mixed
with FSA failures, both skip paths, the one-write limit and spent
re-entry before considering a fresh, separately reviewed image.

Carry that compact result in authenticated same-boot evidence with
matching producer and decoder checks. Repeat a bounded summary with the
15 s guardian/observer note for convenience. A successful signed route
showing FSA-only errors and a valid skip or write would demonstrate the
old veto under early conditions. Leave identity, attach, freshness,
single bind, per-boot write ceiling, BV2ALLOW before usb0, guardian and
immediate return on mandatory or uncertain failures intact. No blanket
fail-open, new probe delay or retry.

That minimal comparison still cannot report a failure preceding both
transports. Prefer an existing, independently preserved boot-sequenced
reset record if available. A PON 0x15 alone identifies a destination,
and Android's later boot reason can describe original A. Neither names
the failed stage. This kernel has no pstore and the [retained regions](S22PLUS_DT_RESERVED_REGIONS_2026-12-20.md)
have other owners. Avoid placing markers there or modifying reboot
magic. If a negative-path witness is essential, separately design a
bounded authenticated WLAN-only diagnostic return for healthy guardian
and platform cases, carrying the first failure without service, USB
retry or permit. That would change the current immediate-return policy
and needs separate review. No such change or device action is part of
this diagnosis.

## Offline verification

Private working files are under
`workspace/private/outputs/s22plus-bv2-early-failure-h0-20261221/`.
`audit.py` and `history.py` checked the task comparisons and timing,
`layout.py` checked both ELF layouts, and `replay.py` rebuilt PID1
and ran the 16 gate cases. The two focused unittest modules
`test_s22plus_base_v2_acm_early` and `test_s22plus_bv2_layout`
initially passed eight with five missing historical fixture skips.
Redirecting only the latter module's private output root to the
read-only archived fixtures gave **13/13 passing**. The generic review
input and response are in `review-input.txt` and
`oai-conceptual/verdict.txt`. This report changes no image, contract
or consumed record.
