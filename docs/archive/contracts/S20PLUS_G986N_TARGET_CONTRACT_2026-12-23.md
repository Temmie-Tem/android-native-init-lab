# S20+ G986N Binding Target Contract

Status: **BINDING - ROUTINE D0/D1, ROOT-HEALTH, TWRP BOOT-IDENTITY D0, P0 ABORT, ATTENDED F1/F2, AND ATTENDED R1 ACTIVE; RETAINED-T2 FASTBOOTD CENSUS AND FIRST PREP PROBE CONSUMED WITH NO_PROOF HEALTHY RETURN; TWRP FASTBOOTD PREP Q1 CONSUMED WITH PASS HEALTHY RETURN; TWRP FASTBOOTD CENSUS Q2 CONSUMED WITH NO_PROOF HEALTHY RETURN; FASTBOOT CENSUS ORDINALS CONSUMED; FASTBOOT-BOOT SUPPORT F1 CONSUMED WITH NO_PROOF HEALTHY RETURN**

This is the binding target contract for the operator-owned Samsung Galaxy S20+
5G `SM-G986N` / `y2q` / `G986NKSS8IYC2`, listed in the binding target registry
in `AGENTS.md`. Its exact one-shot D0 onboarding inventory has been consumed.
The durable onboarding active-intent guard remains present. A separately
reviewed routine D0 public-property process may be activated below without
removing, rotating, or reusing that onboarding guard. The exact routine D1 and
attended boot-only F1 and attended native-canary R1 are reviewed and active.
The exact attended root-health and TWRP boot-identity D0 lanes are active.
Recovery-canary T0 and TWRP
T1 owners retain only their consumed-candidate journals and terminal paths;
TWRP T2 recovery is retained and its candidate is consumed; its owner remains
active only for journal validation and terminal re-emission.
R1 activation creates no run or standing approval; each transaction still
requires fresh exact preparation, its emitted approval, and attendance.

Conditional autonomous F1: **NOT ACTIVE**. AGENTS Revision 6 defines the
delegation but does not qualify this target's automatic recovery or change its
current runner. Existing attended F1/F2/R1 and consumed-candidate restrictions
remain in force until a separately reviewed exact target activation; F2 and R1
do not inherit the conditional F1 delegation.

Exact live D0 established model `SM-G986N`, device `y2q`, product `y2qksx`,
firmware incremental `G986NKSS8IYC2`, and fingerprint
`samsung/y2qksx/y2q:13/TP1A.220624.014/G986NKSS8IYC2:user/release-keys`.
Serial, USB topology, and boot ID remain private hashed evidence.

## Inheritance and Isolation

All common invariants and permanent safety boundaries in `AGENTS.md` apply.
This contract cannot relax target isolation, private evidence handling,
boot-only payload scope, rollback availability, no replay, or the forbidden
action list.

- S20+ profiles, evidence, approvals, transports, and recovery identities never
  apply to S22+ or A90, and neither existing target grants authority for S20+.
- Before every connected action, inventory all ADB rows, resolve exactly one
  `model:SM_G986N` row in state `device`, and send target commands only with its
  exact serial selector.
- Hash every ADB serial and USB topology before structured durable recording.
  The sole exact raw-first classic-fastboot census, fastboot-boot support
  probe, and any later activated retained-T2 volatile-fastbootd census below
  may preserve their unredacted ADB/fastboot streams only inside their three
  fixed private raw-capture namespaces;
  those values never enter structured output, CLI output, or tracked files.
  Never put a raw serial, IMEI, phone number, PARTUUID, MAC address, or IP
  address in tracked files.
- If no row, more than one matching row, an unauthorized/offline matching
  endpoint, a duplicate serial row, conflicting model/device/product metadata,
  a changed selection, or conflicting property evidence appears, stop that
  invocation. Do not probe another device to resolve ambiguity.
- Every result must report the selected S20+ command count and zero commands to
  S22+, A90, and every other attached target.

## S20+ H0

H0 includes contract and profile design, source review, offline fixtures,
execution-tool tests, and dry runs with device access hidden. H0 grants no ADB,
USB endpoint, Download-mode, Odin, payload, reboot, or other device authority.
Routine host repair and validation follow AGENTS' proportional-development
rules. Existing source/activation bindings and device-session stops remain
mandatory; this H0 rule never changes an active flag or consumes a live action.

## S20+ D0 Onboarding Inventory

The first proposed connected action is the exact bounded read-only onboarding
implemented by
`workspace/public/src/scripts/revalidation/s20plus_g986n_d0_inventory.py`.
Its sole purpose is to establish live identity and normal-Android health facts;
it does not establish root, recovery, rollback, or flash readiness.

The onboarding D0 uses only the reviewed `/usr/bin/adb` target and its pinned
canonical realpath and SHA-256. It may:

1. run bounded `adb version` and `adb devices -l` inventory commands;
2. select exactly one authorized `model:SM_G986N` row;
3. run bounded `adb -s <selected> get-devpath`;
4. run the runner's fixed unprivileged read-only property snapshot on only the
   selected serial;
5. bind the snapshot's model/device/product values back to the selected ADB
   metadata; and
6. repeat inventory and the snapshot to prove that target identity stayed
   stable during collection.

The fixed snapshot is limited to public product/build/kernel/SoC properties,
boot-completion and verified-boot state, SELinux mode, and the unprivileged
process identity. It must not request or retain `ro.serialno`, IMEI, telephony,
account, credential, network-address, package-list, user-data, or partition
contents.

This onboarding D0 must not use `su`, root, `setprop`, service control, device-file creation,
settings mutation, reboot, Download/recovery entry, Odin, block-device access,
payload transfer, or partition access. It has no internal retry. Before its
first connected command it durably creates one private intent and one fixed
active-intent guard. Success, failure, or an interrupted invocation leaves the
guard in place, so connected replay is mechanically refused. Any later D0
requires an H0 audit, new operator direction, and an explicit reviewed guard
rotation; it is not inferred from this authority. A D0 result grants no D1 or
F1 authority.

USB debugging was ADB-verified when the exact selected row was in state
`device`, the fixed snapshot succeeds twice, and the selection remains stable.
The one-shot result is terminal; this paragraph grants no repeat collection.

## Foreground research authorization for fixed D0

The current operator-authorized S20+ research task covers necessary invocations
of these already active fixed profiles without another per-read request or
physical attendance: Routine D0 public-property reads, Attended Root-Health D0,
and Pstore/PMSG Readiness D0. The word `Attended` in the existing root-health
section/status/source identifiers is retained for execution compatibility; it
does not impose attendance within this exact foreground-task authorization.
This section changes authorization only, not any activation flag, script,
source hash, target/build/boot binding, transport, output bound or parser.

Each invocation must answer a concrete question in that task and independently
revalidate the exact target and required current health. The authorization ends
when the task closes, the operator stops it or its target/scope changes. It is
not a recurring/background monitor or the dormant autonomous campaign below.
No automatic retry loop is permitted. A failed invocation closes; a later read
requires an evidence-based new decision after the cause/stop state is assessed,
not repeated operator consent solely because it is another read. An unresolved
device-action stop remains governed by its own journal/recovery owner; these
profiles cannot bypass that stop or a foreign guard.

Only the named fixed public/privileged reads are included. Generic `su`, new
paths/commands, writes, reboot or mode controls, firmware/payload transfer,
R1/F1/F2 and other targets receive no authority from this section. Device-effect
research continues under each actual activated lane and its bounded grant;
this D0 permission neither starts nor completes autonomous-campaign activation.

## S20+ Routine D0 Public-Property Reads

Status: **BINDING - ROUTINE D0 PUBLIC-PROPERTY READS ACTIVE**

The reusable routine D0 is implemented by
`workspace/public/src/scripts/revalidation/s20plus_g986n_routine_d0.py`. It is
separate from the consumed onboarding transaction and does not inspect,
remove, rotate, or bypass the onboarding active-intent guard.

Once activated by the review record below, a direct operator request or the
foreground research authorization above covers each fixed invocation. Each invocation:

1. pins the same reviewed `/usr/bin/adb` canonical realpath and SHA-256;
2. inventories all ADB rows and selects exactly one healthy
   `model:SM_G986N` / `device:y2q` / `product:y2qksx` target;
3. reads its USB devpath and one fixed public-property snapshot using the exact
   serial selector;
4. binds model, device, product, and `G986NKSS8IYC2` back to the selected row;
5. repeats global inventory and stops if any row or selection changed; and
6. writes one no-clobber private result or failure receipt.

The fixed snapshot is limited to public model/build identity, normal-Android
boot health, verified-boot state, and Samsung carrier/CSC/OMC properties. It
may classify Korean sales-code aliases as `KOO`, `KTC`, `SKC`, or `LUC`; no
evidence and conflicting evidence remain explicit and must not be guessed.

Routine D0 does not create an active intent because it has no device effect.
A failed read closes that invocation; later use follows the evidence-based
decision and stop rules in the foreground authorization above. There is no
automatic retry or loop. Reuse requires the unchanged reviewed execution
closure and current task/request authority; it is never background authority.

The prohibitions in the onboarding D0 apply unchanged: no `su`, root, writes,
settings or property mutation, service control, package inventory, `/efs` or
partition access, payload transfer, reboot, Download/recovery transition,
Odin, D1, or F1. A routine result cannot establish root, recovery, rollback,
firmware-package identity, or flash readiness.

## S20+ Attended Root-Health D0

Status: **BINDING - ATTENDED ROOT-HEALTH D0 ACTIVE**

This is a separate target-specific capability for one fixed read-only
root-health snapshot, under the foreground D0 authorization above or a direct
attended request outside that task. It is not part of routine public-property D0,
the autonomous-research session, or the active N1 R1 capability. Existing
resident Magisk root is a precondition only and grants no generic `su`
authority. Only the fixed read below is active; an R1 preparation, approval,
result, or recovery journal cannot
authorize this D0. The common invariants and permanent boundaries in
`AGENTS.md` and the target-isolation rules above retain higher precedence; any
conflict stops the invocation.

The active implementation path is
`workspace/public/src/scripts/revalidation/s20plus_g986n_attended_root_health_d0.py`.
Its activation constant is `ATTENDED_ROOT_HEALTH_D0_ACTIVE = True`. Its only
CLI modes are host-only `--render-plan` and one `--connected` entrypoint. The
constant is repeated at the CLI, execution-owner, and backend boundaries.

Under this reviewed activation, the foreground D0 authorization above or one
direct operator request covers each invocation with these six bounded host
commands in order:

1. one global ADB inventory;
2. one selected-target `get-devpath`;
3. one fixed unprivileged pre-snapshot whose exact keys are `model`, `device`,
   `product_name`, `incremental`, `boot_completed`, `bootanim`, `selinux`, and
   `boot_id`;
4. one selected-target `shell su -c` invocation of the fixed root-health
   literal defined below;
5. the byte-identical fixed unprivileged post-snapshot; and
6. one final global ADB inventory.

The complete non-root command closure is fixed as follows. Both inventory
commands use exactly `[adb, devices, -l]`; `get-devpath` uses exactly
`[adb, -s, <internally-selected-serial>, get-devpath]`. Those commands have a
10-second timeout, a 32-KiB combined-output bound, rc zero, and empty stderr.
Each public snapshot uses exactly
`[adb, -s, <internally-selected-serial>, exec-out, sh, -c,
<public-snapshot-script>]`, where the final host argv element is the raw fixed
script and ADB 34.0.5 applies its own `escape_arg()` exactly once. It has a
20-second timeout, an 8-KiB combined-output bound, rc zero, empty stderr, and
the following complete script bytes including the final newline:

```sh
set -eu
emit_prop() {
    printf '%s=' "$1"
    /system/bin/getprop "$2"
}
emit_prop model ro.product.model
emit_prop device ro.product.device
emit_prop product_name ro.product.name
emit_prop incremental ro.build.version.incremental
emit_prop boot_completed sys.boot_completed
emit_prop bootanim init.svc.bootanim
printf 'selinux='; /system/bin/getenforce
printf 'boot_id='; /system/bin/cat /proc/sys/kernel/random/boot_id
```

Its stdout is exactly eight ordered, LF-terminated `key=value` lines matching
the keys named above; duplicates, extra bytes, CR, NUL, non-UTF-8, or a
malformed boot ID are rejected.

Both inventories must select the same sole healthy
`model:SM_G986N` / `device:y2q` / `product:y2qksx` row. The selected row must
contain exactly one `usb:` metadata token, and it must equal
`usb:<get-devpath>`. The same exact token must remain in the final selected
row while the complete sanitized global inventory remains unchanged. The public snapshots
must bind `SM-G986N` / `y2q` / `y2qksx` / `G986NKSS8IYC2`, completed healthy
Android, enforcing SELinux, and one unchanged current boot. Selection,
devpath, public identity, health, and boot must remain stable across the
root read and final inventory. Any missing, duplicate, unauthorized, changed,
or conflicting row or field stops the invocation without selecting another
device.

The root command is one runner-owned, shell-quoted literal and accepts no
caller text. Its host argv is exactly
`[adb, -s, <internally-selected-serial>, shell, su, -c,
shlex.quote(<root-read-script>)]`. It has a 30-second timeout, a 4-KiB
combined-output bound, rc zero, empty stderr, and the following complete
script bytes including the final newline:

```sh
set -eu
uid=$(/system/bin/id -u)
gid=$(/system/bin/id -g)
context=$(/system/bin/cat /proc/self/attr/current)
magisk_version=$(/data/adb/magisk/magisk -v)
magisk_version_code=$(/data/adb/magisk/magisk -V)
selinux=$(/system/bin/getenforce)
pid1_exe=$(/system/bin/readlink /proc/1/exe)
pid1_context=$(/system/bin/cat /proc/1/attr/current)
printf '%s\n' \
    "uid=$uid" \
    "gid=$gid" \
    "context=$context" \
    "magisk_version=$magisk_version" \
    "magisk_version_code=$magisk_version_code" \
    "selinux=$selinux" \
    "pid1_exe=$pid1_exe" \
    "pid1_context=$pid1_context"
```

Its accepted stdout is exactly these eight ordered lines:

```text
uid=0
gid=0
context=u:r:magisk:s0
magisk_version=30.7:MAGISK:R
magisk_version_code=30700
selinux=Enforcing
pid1_exe=/system/bin/init
pid1_context=u:r:init:s0
```

This proves only that the fixed read observed the expected current root,
Magisk, SELinux, and stock PID-1 health fields. It does not prove native init,
module health, arbitrary root access, recovery, rollback, F1 readiness, or
future root availability. The CLI must never accept a serial, path, shell
fragment, command, executable, property, service, package, module, mount,
credential, callback, or output destination. Generic or interactive `su`, a
caller-selected `su -c`, file-byte extraction, directory enumeration, writes,
deletion, permission or ownership change, settings/property/service mutation,
package action, module action, reboot, mode transition, transfer, Odin, block
access, and partition access are outside this capability.

Private evidence belongs only under
`workspace/private/runs/s20plus-g986n-attended-root-health-d0/` and must use a
runner-allocated no-clobber run directory, bounded no-follow reads, strict
typed parsing, atomic no-replace publication, and file/directory fsync. Raw
serial, devpath, boot ID, and complete inventories must never be persisted;
only their SHA-256 representations may be retained. A success records exactly
two inventory commands, four selected-target commands, and one root command.
A failure records the actual executed prefix bounded by at most two, four, and
one respectively. Both paths record zero device effects, writes, reboots,
transfers, partition operations, and commands to S22+, A90, or every other
target. Failure is terminal for that invocation and never triggers an internal
retry.

The reviewed dormant runner is 39,830 bytes with SHA-256
`89c93b815dda6a5ad80d4e926958cfc0ce9758b563c307d286057647ebe3622b` and
activation-only normalized SHA-256
`86f7d49fc533750e9d641ae1d481fd2603f4b90e20e9051ef5e6a5080464848c`.
The 35,704-byte focused test has SHA-256
`3ebb9d538e73bd69985fa9aa4f2904cad5a3a524aaaba2722b095ce67a07111e`.
The 423-byte public script, its 449-byte quoted shell argument, the 584-byte
root script, and its 594-byte quoted shell argument have SHA-256
`f17aac6c9c946968b18ac91a05c6d8f006fef1857533518495a97d5e71d9813b`,
`0fa4c7d3b01941f467f5ad2da51059f5b7ae5d054267a39fdca2cac878f8e4f9`,
`128ba6294378442b9e2a580086c2a8f6fc2f06afe30e642066f9bca4af314da1`, and
`e5db5a7bb0fb78553e033649bc16496c008b9e5882b88f0c84234c1dede657aa`
respectively. The exact inventory helper remains 21,474 bytes at SHA-256
`3c89eaa348ec7a3a06a3ae2a0de227c781c97238b4e8f33e62b6e0bd370eec81`.

Focused validation passed 28/28 and the pinned inventory-helper suite passed
15/15; `py_compile` and scoped `git diff --check` passed. Independent hostile
review of the dormant runner, tests, command framing, target/USB/boot binding,
privacy/evidence owner, policy interaction, and prior review corrections
returned `PASS_GO` with HIGH/MEDIUM/LOW `0/0/0`. This qualifies only the
dormant bytes and creates no live request or authority.

The initial mechanical activation changed the runner boolean from false to true, made its
module help text status-neutral, and rotated the corresponding test
expectations, this section and top-level status, the single
S20+ registry process cell, and the goal/report activation record. The active
runner at that activation was 39,820 bytes with SHA-256
`7967f85dc1418473c66b418cedfc2c15063a141fed2550d040eb122fec04584a`; its
normalized SHA-256 is
`0c4c15a014d181b43f85a00a55d335e6256663969664c95c1adf953049038b91`.
The corresponding 35,922-byte focused test SHA-256 is
`70f43252ba163f854eb21c325a5087c470a7d9305bb114c593266a5457bc3cb7`.
Four existing document-assertion tests changed only the target header and/or
exact S20+ registry-row strings required by this activation:

| Test | Predecessor size / SHA-256 | Active size / SHA-256 |
|---|---|---|
| onboarding D0 | 13,218 / `40875785faf27edc2315f3735b8f200e657c0c1e4ca9fc4743d6d5c73d7ffa9c` | 13,281 / `214ae02ed69023b2096010add91e0b29502976ccece80233925281c152c343d9` |
| routine D0 | 12,332 / `19c2483934327be3e9b6815c853e69768fcca0c07a29f44547e88368c4fa5f9e` | 12,370 / `a713846021822a0f28c1514e4813c3735a10e89397dafb6daaed394d4cd07101` |
| routine actions | 37,204 / `e90eccc5bc7d5980682cdaced7bef3f4cd437b3001a5b2122cfb4f5eca7a7960` | 37,242 / `533255e6a97d18c932f236e2d68e8f25e7223ffee798ee18c4f7216ee574fedc` |
| bootstrap F1 | 96,409 / `e6325fe50fa030f455959d66004d28669df12d3484ad7aa3dfa431c2650af0ac` | 96,447 / `4ec89126082b1da183246397794b5ad5af9cad10dbd4bf2bdba2b764424e1112` |
Post-rotation independent review returned `PASS_GO` with HIGH/MEDIUM/LOW
`0/0/0`; no connected use occurred during qualification.

One 2026-08-31 attended invocation then stopped before root because the public
pre-snapshot had the wrong field count. Host-only analysis proved that the
active runner prequoted the public script before ADB's exec-out path escaped it
again. The failure receipt recorded three host commands, one public snapshot,
zero root commands, and zero device effects; the consumed request was not
replayed. The exact inactive repair qualification passed 21/21 tests and
independent HIGH/MEDIUM/LOW `0/0/0` review. Its two-fragment candidate removes
only the public prequote and rotates the render-plan description; the public
and root scripts remain byte-identical, and the root `adb shell su -c` argument
retains its required `shlex.quote()`.

Known limitation, recorded and deliberately not repaired in place: the fixed
`ROOT_READ_SCRIPT` reads `/proc/self/attr/current` through an external `cat`,
so the reported `context` is that helper's SELinux context rather than the
pinning shell's. The correct form is `/proc/$$/attr/current`, for the same
reason the PMSG marker scripts had to stop using `/proc/self`. On this target
no domain transition occurs between the `su -c` shell and a toybox helper, so
every observed invocation reported `u:r:magisk:s0` and the check has never
been wrong here. Repairing the bytes now would change this runner's pinned
size and SHA-256, which the pstore readiness D0 pins at exactly 39,819 bytes,
which the PMSG marker D1 pins in turn, and which the public-exec repair audit
also pins — three active lanes and one auditor, each needing fresh review, for
a defect with no observed effect. The repair therefore rides with the next
version bump of this runner, as a corrected version with its own hashes rather
than an in-place edit of consumed, pinned bytes. Historical reports that record
the current hashes stay unmodified.

This record previously named one site. There are three, each an independently
pinned copy of the same root-identity preamble:

| Runner | Line |
|---|---|
| `s20plus_g986n_attended_root_health_d0.py` | 114 |
| `s20plus_g986n_recovery_digest_profile_h0.py` | 83 |
| `s20plus_g986n_boot_recovery_canary_b0_f1.py` | 253 |

The same reasoning applies to all three, and the second and third are no less
consequential for being separate: `boot_recovery_canary_b0_f1` is an active F1.
The contrast that makes this a defect rather than a style choice is inside each
of those scripts, which read `/proc/1/attr/current` with an explicit pid and get
that one right.

`tests/test_s20plus_g986n_activation_document_drift.py` enumerates the three
sites mechanically, so a fourth copy, or a silent repair of one but not the
others, fails a test rather than quietly making this record false again.

Recorded on the same terms, in the pstore readiness D0: its `META_READS` reads
`pet_time` and `user_pet_enabled` under
`/sys/bus/platform/devices/17c10000.qcom,wdt/`. That node address is an
S22+-era one; both recorded `absent` on this target and the verdict logic
tolerates absent, so the two facts are vacuous rather than wrong. No S20+
evidence establishes the correct path for this SoC, so the paths are recorded
and not guessed at, and are enumerated by the same test. Any future watchdog
question on this target must first establish the node, not assume this address.

The corrected active runner is 39,819 bytes at SHA-256
`24f69cc5aa43c70558e3594534ee684db0a038e972d1b0db2f1b8d8446af2d44`;
its activation-normalized SHA-256 is
`afdae9953f6ea93d2d299857f38d93229152e834395783fb12ae3c3df5693668`.
The corrected 35,854-byte focused test SHA-256 is
`7b0029aaf7bf00bd6655cada41fcc2430192bb9bdfbf41dc6a525cce73985615`.
The 423-byte raw public argv produces the exact 456-byte ADB exec service at
SHA-256
`8ff45512fd92c37671396cf1d0abeb5b591dd1cdf37a5ee7bbc489d9f3acdbbf`.
This host-only rotation creates no invocation and no standing approval; a new
request or foreground D0 task authorization is still required before the corrected runner may
contact the device.

The activation gates required the exact runner and hostile test identities to be frozen,
focused tests to pass for dormancy, wrong/duplicate/replaced targets,
pre/post/final drift, parser/order/type/output/time bounds, identifier leakage,
no-clobber evidence and zero-effect accounting, and one independent review of
the runner, tests, this section, higher-precedence interactions, and the
mechanical activation-only transition to return `PASS_GO` with no unresolved
finding. The completed mechanical activation changed all and only these
authority atoms together: this section's status,
the runner's activation constant and exact full/normalized identity assertions,
the top-level target-contract status sentence, the single S20+ `AGENTS.md`
registry process cell, the exact test assertions, and the activation/review
record. A partial rotation, stale identity, or an omitted authority atom would
leave the capability inactive. Despite activation, the design request is not
standing live authority: every invocation requires the foreground D0
authorization above or its own direct attended request.
No activation or invocation in this section transfers authority to S22+, A90,
the autonomous lane, R1, or F1.

## S20+ Pstore/PMSG Readiness D0

Status: **BINDING - PSTORE READINESS D0 ACTIVE**
Runner-Normalized-SHA256: `85d6da3729dbd7a9ef0e3af11fc0809103c4a32ef5cfd4348242ffa00e4e4ac7`
Root-Script-SHA256: `71c86ff82ddc9ea01e5532f489ae4843eee2429897fbaa7584cd4f87f309950c`

This separate fixed read-only capability is implemented by
`workspace/public/src/scripts/revalidation/s20plus_g986n_pstore_readiness_d0.py`.
It reuses the exact root-health parser, inventory and private-publication
utilities without modifying or invoking that capability's execution owner.
The root-health source remains 39,819 bytes at SHA-256
`24f69cc5aa43c70558e3594534ee684db0a038e972d1b0db2f1b8d8446af2d44`;
its inventory helper remains 21,474 bytes at SHA-256
`3c89eaa348ec7a3a06a3ae2a0de227c781c97238b4e8f33e62b6e0bd370eec81`.

The only activation atoms for this capability are its runner's `ACTIVE`
boolean and this section's status plus the two exact identity lines above.
The normalized identity substitutes only that boolean. Both the collection
owner and concrete backend recheck activation; a missing, duplicate, partial
or drifted section stops before a device command. The existing root-health,
P0, T2, autonomous and other-target activation states do not authorize it.
One independent review of this section, the new runner and tests, its reused
reachable utilities, and interaction with AGENTS and the risk tiers is required
before mechanical activation. Review may cover the exact boolean/status flip;
it grants no source delta or expanded action surface.

After activation, the foreground D0 authorization above or one current direct
attended request covers each invocation. This is not background authority. It sends exactly
six bounded host commands: global inventory, selected `get-devpath`, the
existing fixed public pre-snapshot, one quoted fixed `shell su -c` metadata
script, the identical public post-snapshot, and final global inventory.
The pinned ADB, exact target/build/topology/current-boot continuity, enforcing
SELinux, and root/Magisk/stock-PID1 requirements of root-health D0 remain.
The public exec-out script is raw in host argv; the root script is quoted
exactly once for ADB shell argument joining. Each non-root command retains
the root-health bounds. The 5,284-byte root script has a 30-second timeout
and an 8-KiB combined-output limit. There is no internal retry.

The complete additional path and ordered field declaration is the runner's
`HEX_READS`, `LINK_READS`, `META_READS`, `pmsg_node` and `pstore_mount` closure,
included in the source and script hashes above and in `--render-plan`.
It reads only fixed ramoops DT properties and module size parameters, pstore
backend name, the fixed platform-driver link, PMSG class/device metadata,
two watchdog state attributes, the current process's mount table, and metadata
for the three fixed ramoops record filenames and `/proc/last_kmsg`.
Sysfs platform links and `/proc/self` are the explicitly expected kernel-owned
aliases; a final metadata-file symlink, special node, changed read identity,
hardlinked record or malformed/oversized value fails closed. Each hex input
reads at most 65 bytes and rejects more than 64. Mount input reads at most
65,537 bytes and rejects more than 65,536. Record size is bounded metadata
only; record contents are never opened or read. PMSG major/minor is observed
and compared, not hardcoded or used for node creation.

Results live only under
`workspace/private/runs/s20plus-g986n-pstore-readiness-d0/` in newly allocated
private directories. Reused atomic no-replace file/directory-fsynced publication
writes one result or failure receipt. Serial, topology and boot ID are hashed;
inventory, public-snapshot and root-transcript bytes are not persisted.
Failure retains bounded output digests and the actual attempted command prefix,
never the raw error text. Every result reports zero S22+/A90/other-target
commands and zero device effects, writes, reboots and partition access.

Missing/unreadable metadata and absent records remain explicit observations.
An optional DT status is treated as absent only with an accessible containing
directory. An unmounted pstore is not mounted by this reader. Successful
collection is distinct from metadata readiness; neither proves record
retention, native PID1 execution, recovery, F1 readiness or future access.
No log-body extraction, PMSG/kmsg write, directory enumeration, marker, mount,
unlink, permission, property/service, package/module, reboot, mode transition,
payload, raw block, debug-partition, R1 or F1 action is authorized.
The permanent common boundaries and target isolation remain unchanged.

## S20+ PMSG Warm-Reboot Marker D1

Status: **DEFINED - V1 TRIAL CONSUMED NO_PROOF HEALTHY; V2 NOT ACTIVE**
Runner-Normalized-SHA256: `d51eb1b6f51adc0739b9e17053b52bbab8ca2e39d211921ebd204c02ba21c52b`

The V1 capability was activated, its single transaction was consumed, and it is
now closed. The writer reached the PMSG descriptor stage and stopped at exit
`65`; every preceding root/Magisk/SELinux/PID1/identity/boot predicate passed,
no marker byte reached `/dev/pmsg0`, and no reboot, mode transition, partition
or pstore mutation occurred. The fixed readiness preflight did perform its
declared bounded pstore metadata reads, which is the only pstore access this
invocation made. Its marker intent is consumed and its fixed trial
`workspace/private/runs/s20plus-g986n-pmsg-warm-reboot-d1/trial/` is closed at
terminal `NO_PROOF_PMSG_TRIAL_HEALTHY` with the shared guard released. That
trial path stays globally non-reusable and V1 grants nothing further.

The cause was a host script defect, not a target fault: the writer and reader
verified their pinned descriptor with an external `stat` on `/proc/self/fd/N`,
which in an exec'd helper names that helper. The device shell reached through
`su -c` is MirBSD KSH, which marks `exec`-opened descriptors above 2
close-on-exec, so the check could never pass. V2 addresses the pinned
descriptor as `/proc/$$/fd/N` instead, keeping the same pin-before-write order
and the same character/rdev/link-count predicates. The evidence is in
`docs/reports/S20PLUS_G986N_PMSG_WARM_REBOOT_D1_TRIAL_FAILURE_2026-09-05.md`.

V2 is dormant, uses the distinct fixed trial
`workspace/private/runs/s20plus-g986n-pmsg-warm-reboot-d1-v2/`, and inherits no
authority from V1's consumed trial. Its activation requires a fresh independent
review and a fresh current operator request; the paragraphs below describe V2.

Independent review of the first V2 draft returned blocking findings and they
are closed here. The real write open was unproven, so V2 adds one fixed
write-path probe that runs before any action is consumed: it performs the same
sysfs gates and descriptor pin as the writer, opens descriptor 4 from the
pinned descriptor, verifies it, closes both and reports
`S20PMSG_PROBE_V1;returned=1;writable=1` without writing a byte. A marker
intent cannot exist without that probe receipt, so a shell, procfs or driver
incompatibility now costs no consumed marker action. The marker write itself
carries an explicit failure exit so a write error cannot precede a receipt.
Every helper in the scripts this runner generates is an absolute
`/system/bin` path; nothing resolves through `PATH`.

This is the sole transaction delegated by
`S20PLUS_PMSG_WARM_REBOOT_D1_DELEGATION_V1` in AGENTS and the risk tiers.
Its owner is
`workspace/public/src/scripts/revalidation/s20plus_g986n_pmsg_warm_reboot_d1.py`.
It is dormant until one independent review closes common/target policy,
reachable runner/helpers, generated scripts and hostile tests, followed by the
reviewed `ACTIVE` boolean and this section's ACTIVE status flip. Normalization
changes only that boolean. Capability review is not a live request. After
activation, one current direct operator request authorizes the whole
fixed one-marker/one-reboot transaction; no caller values or reusable session
are accepted. Only `--render-plan`, `--connected` and `--resume` exist.

AGENTS Revision 7 expressly waives physical attendance and visual confirmation
only for this single transaction. The operator need not remain beside the
phone or confirm its screen. Its fixed readiness/root-health preflight, return
checks and read-only resume are included in that authorization despite the
standalone D0 capabilities' attendance requirements. Their scripts, hashes,
identity checks and read bounds remain unchanged; this grants no independent
unattended D0 invocation, recurring session or other-target authority.
Changed boot ID together with exact target/topology/build, completed Android
boot and fixed enforcing SELinux/root/Magisk/stock-PID1 health is the machine
criterion for observed reboot/healthy return. It is not automatic recovery
proof. Nonreturn or failed health retains HEALTH_PENDING and the guard; the
agent stops new effects and may use only the fixed read-only resume. Physical
recovery requires separately authorized attended handling. No new marker,
reboot, mode transition or flashing follows from absence or uncertainty.
This policy amendment activates neither the runner nor a device transaction.

The preflight reuses the six-command readiness D0 above, pinned to 24,362 bytes
and SHA-256 `f1e61ec324b7c446ed73e14fe6318cf1a7488733b634861c6ffbbeb79001552b`.
Its transitive health/inventory/tool identities and limits remain unchanged.
Exactly one healthy `SM-G986N/y2q/y2qksx/G986NKSS8IYC2` is required, with stock
Android PID1, enforcing SELinux and Magisk 30.7/30700. The private binding holds
hashed serial/topology/current boot, normalized source, a generated 32-byte
nonce, and observed PMSG major/minor. Caller device numbers are forbidden.
The marker is exactly 144 ASCII bytes: newline, `S20PMSG1:`, the 64-hex digest
of canonical binding bytes, colon, the 64-hex nonce, `:END`, newline.

One fixed root probe and one fixed root writer each recheck exact
root/Android/current-boot health,
`/sys/devices/virtual/pmsg/pmsg0/dev`, and ramoops `pmsg_size=262144`.
It opens the direct non-symlink character `/dev/pmsg0` read-only as descriptor
3, verifies character type, rdev and link count, opens that pinned descriptor
through `/proc/$$/fd/3` for writing as descriptor 4, verifies it again, and
uses one generated fixed `printf` invocation for the marker. Every descriptor
reference names the pinning shell's own table through `/proc/$$`; `/proc/self`
is forbidden in these generated scripts because an exec'd helper resolves it to
itself and cannot see a close-on-exec descriptor. No pathname is
opened with create/truncate before its character identity is pinned. These
kernel-owned descriptor aliases are character-device API access, never a
transfer artifact adapter, file payload, node creation or block access.
The writer exports only fixed root health and an exact marker-digest receipt.

After an immediate same-boot public health check and a separate durable intent,
one selected `adb reboot` requests ordinary Android reboot. Return polling is
limited to 60 global inventories, a 180-second polling deadline, 5-second
inventory/public calls, and 2-second intervals. An already-started bounded
command and the fixed fresh six-command return preflight may finish after that
deadline. Only expected absence/offline/incomplete boot can be observed again;
identity, tool, parser or command failure stops. A different boot ID is required.
The first publicly healthy changed return boot is pinned durably before further
root/health preflight; it is not proof that no earlier unobserved boot occurred. No command targets S22+, A90 or other rows.

On that bound return, one fixed root reader opens only
`/sys/fs/pstore/pmsg-ramoops-0`: a direct readable regular file with one link and
size at most 262144. It compares opened/path metadata before and after reading,
reads at most 262145 bytes locally, and exports only full-line match count,
size/state and transcript digest. Binary surrounding content never leaves the
device. No directory scan, console/dmesg/last_kmsg body access, record unlink,
mount, permission, configuration, module/package, mode transition or partition
operation is delegated. Root write/read scripts have 30-second timeouts and
8-KiB combined output limits. Final public health must remain on the same boot.

The one fixed private `workspace/private/runs/s20plus-g986n-pmsg-warm-reboot-d1-v2/trial/`
is globally non-reusable. A local lock and the existing routine-actions
`active-action.json` interlock exclude overlapping device owners. Canonical
strict JSON, direct private nodes, atomic no-replace publication, file fsync
and directory fsync bind intent before marker, reboot and comparison dispatch.
Write/reboot intents consume their actions even with missing results. The
shared guard is revalidated before each effect. A foreign guard is untouched.
`--resume` performs no marker write, reboot or return wait: it may collect fresh
exact health and perform the first comparison only if its intent is absent.
A consumed comparison without receipt remains unproved. A changed pinned return
boot stops. A resume without durable arrival first records an observation gap;
even a later exact match then remains NO_PROOF because return continuity was lost. A missing binding with no intent may close as a host zero-effect
abort without a health claim; partial/unknown journal nodes remain a stop.
Terminal-only resume revalidates canonical claims and releases only the owned
guard without device contact. Private failures retain bounded capture digests,
never raw logs or identifiers. Command counters explicitly cover that invocation.

PASS requires exact one-marker match, completed write/reboot receipts, no durable
observation gap, and healthy same-target return. Missing, overwritten, Android-consumed, ambiguous or unreadable
records are NO_PROOF. A missing write/reboot receipt cannot prove ordinary-route
attribution even if a later marker matches. Nonreturn is HEALTH_PENDING; it
permits only the fixed read-only resume and attended handling under separately
applicable authority, never automatic flashing, mode entry or effect replay.
Success proves ordinary Android warm-reboot retention only. Native PID1,
Download/TWRP/recovery/panic/watchdog/power-loss retention remain unproved.

## S20+ last_kmsg Record-Format D0

Status: **DEFINED - LAST_KMSG RECORD-FORMAT D0 NOT ACTIVE; REVIEW REQUIRED**
Runner-Normalized-SHA256: `50f2f58086318f4befe1bf82dfbb9ac1fe288458587f6f7a3dddd2878d532aaf`
Root-Script-SHA256: `d3e7926db29571ee8a037fb0b142626230318755d6a28aac5afee69994fc51ae`

This separate fixed read-only capability is implemented by
`workspace/public/src/scripts/revalidation/s20plus_g986n_last_kmsg_observation_d0.py`,
dormant at source SHA-256
`6e304cc79b8bda773640f9c53cee5195585895280deb7579fab9a83877c67386`.
It reuses the exact root-health parser, inventory and private-publication
utilities without modifying or invoking that capability's execution owner.
The root-health source remains 39,819 bytes at SHA-256
`24f69cc5aa43c70558e3594534ee684db0a038e972d1b0db2f1b8d8446af2d44`;
its inventory helper remains 21,474 bytes at SHA-256
`3c89eaa348ec7a3a06a3ae2a0de227c781c97238b4e8f33e62b6e0bd370eec81`.

The only activation atoms are the runner's `ACTIVE` boolean and this section's
status plus the two exact identity lines above. The normalized identity
substitutes only that boolean, so both identity lines are already final and are
unchanged by activation. A missing, duplicate, partial or drifted section stops
before a device command. No existing root-health, pstore-readiness, PMSG, P0,
T2, autonomous or other-target activation state authorizes this capability.
One independent review of this section, the runner and its tests, its reused
reachable utilities, and interaction with AGENTS and the risk tiers is required
before mechanical activation. Review may cover the exact boolean/status flip;
it grants no source delta or expanded action surface.

After activation, the foreground D0 authorization above or one current direct
attended request covers each invocation. This is not background authority.
It sends exactly six bounded host commands in the same fixed shape as the
pstore readiness D0: global inventory, selected `get-devpath`, the existing
fixed public pre-snapshot, one quoted fixed `shell su -c` observation script,
the identical public post-snapshot, and final global inventory. The pinned ADB,
exact target/build/topology/current-boot continuity, enforcing SELinux, and
root/Magisk/stock-PID1 requirements of root-health D0 remain. The root script
has a 60-second timeout and an 8-KiB combined-output limit, reflecting a scan of
a multi-megabyte node rather than small metadata reads. There is no internal
retry.

The only scanned path is `/proc/last_kmsg`, the Samsung sec_log window on the
previous boot's kernel log. `CONFIG_SEC_LOG_BUF`, `CONFIG_SEC_LOG_LAST_KMSG` and
`CONFIG_SEC_LOG_STORE_LAST_KMSG` are set in the stock 4.19.113 kernel, and the
recorded pstore readiness D0 observed this node as a readable regular file with
its content deliberately unread.

Alongside it this capability surveys seven sibling `/proc` nodes for existence
and metadata only - `reset_reason`, `reset_klog`, `reset_summary`,
`reset_history`, `reset_rwc`, `store_lastkmsg` and `auto_comment`. None of them
is read.

The survey exists because the node above may be the wrong channel.
`/proc/last_kmsg` is a boot-time snapshot of an ioremapped RAM region, so its
survival across an Odin or Download round trip depends on that physical region
being left alone by the bootloader, which this contract records as unproven and
which kernel source cannot settle. This device's own extracted stock kernel
configuration carries `CONFIG_SEC_LOG_STORE_LAST_KMSG=y` and
`CONFIG_SEC_USER_RESET_DEBUG=y`, which in the Samsung debug subsystem of this
era gate a reboot notifier that writes the sec_log ring to a debug partition on
`SYS_RESTART` and the proc nodes that read it back from that partition. A
flash-backed copy would not depend on the RAM region at all. That reading of the
symbols comes from a different device's public source and is a hypothesis, not
evidence for this target; the survey is how it stops being a hypothesis, and it
assumes nothing - every node may be absent and that is a valid result.

NO surveyed node's content is read. An earlier revision of this section read
`/proc/reset_reason`, on the claim that a reset reason is a short code the reset
path itself sets rather than a string any process writes, and is therefore the
authenticated channel every refuted channel on this target lacked.

Independent review refuted that, and it was the fourth such refutation here. A
read-only `/proc` presentation excludes an ordinary unprivileged write and
nothing further. A resident-root process can request or trigger a reset class,
can write material that a reset notifier then persists, and may reach the
backing storage; a bootloader-written or stale retained value is not excluded
either. It is at most an untrusted reset-state observation, never proof of what
produced it.

The read bought no evidence and cost four defects: the content branch followed a
symlink past the survey's own `indirect` verdict, command substitution spliced
away an embedded NUL so `AA\0BB` arrived as an accepted `AABB`, the sentinel
words `absent`, `unreadable` and `empty` collided with real content of the same
spelling, and this section claimed no surveyed content leaves the device while
that content did. All four are gone with the read. Presence and metadata remain,
which `stat` alone answers, and a test now refuses any surveyed path that
reaches a reading tool.

A surveyed node's presence establishes that the kernel exposes it and nothing
more. It does not establish retention, does not say which boot wrote it, and
does not say anything survived a mode transition. The result names this directly
as `survey_is_presence_only`.

The scanned node's recorded size of 2,097,136 bytes is a property of the boot
that was observed, not a constant: `/proc/last_kmsg` is a boot-time snapshot
whose length is the previous boot's ring index, so a short boot yields a short
node. No ramoops, pstore or PMSG path is touched by this capability.

One `/data` path is read, and the earlier claim that none was is withdrawn: the
pinned root-health script this runner reuses executes
`/data/adb/magisk/magisk -v` and `-V` to bind the resident Magisk version
(`s20plus_g986n_attended_root_health_d0.py:115-116`). That is a fixed
version query on the pinned root binary, it reads no user data, and it is the
only `/data` access on any path.

No node's content crosses the device boundary, and there is no exception. From
the scanned node, only its state, `stat` size and link count, two whole-window
SHA-256 values, two scanned byte counts and seven shape counts are emitted. From
each surveyed sibling, only its state, size and link count. No content of any
observed path is emitted, captured, pulled, persisted or published anywhere, in
success or in failure.

This capability answers one question: what shape are the records in this buffer?
It makes no claim about their content, identifies no boot, and establishes no
retention. Its result declares `retention_proved`, `boot_identified` and
`content_interpreted` all false.

It was previously written with semantic predicates - a kernel version banner,
userspace `init` records, a terminal shutdown record, and a candidate banner -
and independent review refuted every one of them. Two reasons, both decisive.
No byte of this node has ever been read on this target, so the record prefix
those predicates anchored to was inferred rather than measured, and an anchor
built on an inferred prefix fails in the worse direction: too strict, and a real
record is silently not counted. And a banner written to `/dev/kmsg` is not an
authenticated record - this device carries resident root, and a ring buffer can
retain a banner from an earlier boot - so it could not identify a boot either.

What replaces them is measurement. The runner's `SHAPES` closure declares five
candidate prefix shapes - priority with timestamp and a cpu field, priority with
a plain timestamp, timestamp with a cpu field, plain timestamp, and priority
without a timestamp - and `unclassified` counts every line matching none of
them. Each is a separate `grep` pass over the node and every line falls in
exactly one, so the counts must sum to the measured line total. A sec_log
cpu/comm/pid field after the timestamp carries the finding, because it means any
anchor expecting the message immediately after the timestamp is wrong, and it is
surfaced as its own verdict. `unclassified` carries the rest of it: continuation
lines, wrapped records, and any prefix neither this lane nor its earlier guesses
anticipated. If no shape accounts for most lines, that is reported as its own
result rather than resolved by picking one.

That the shapes partition the lines matters for one reason and is bounded by
another, and both are stated because two earlier revisions of this paragraph
overstated it and independent review refuted both.

What it buys: the complement closes the class a wrong format guess lands in. The
earlier overlapping shape set's "no record prefix" counter was not the
complement of the others, so an unrecognized line beginning with `<` or `[`
matched no shape and no complement either and vanished from the measurement.

What it does not buy: the sum proves the seven `grep` passes are consistent with
each other, not that any of them read the whole node. All seven read the same
path the same way, so a window that returns the same nonzero truncated prefix to
every one of them satisfies the sum exactly and would publish an undercount. The
two verified byte-count brackets do read the full length but are separate
invocations, and nothing binds them to the `grep` reads. Binding them would
require the count and the length to come from one read, which cannot be
expressed here without writing node bytes to disk, which is forbidden. The
limitation is therefore published rather than argued: the result carries
`counts_bind_to_verified_length` false, and no shape count may be read as a
complete measurement of the node. The same applies to the two digests, which
agree with each other over whatever prefix they covered and prove nothing about
its length.

A future capability may interpret this buffer's content, and it must be designed
on the format this one measures. It must also not repeat the evidence error this
section already records. A value unique to each run establishes freshness only:
it excludes a record retained from an earlier boot and it excludes a replay, but
it does not authenticate origin. This device carries resident root, so once a
run's value exists on the host, anything running as root during that boot could
write it, and the ring would retain it exactly as it retains a real record. No
in-band token can close that gap on a rooted device. Any future proof must
therefore state plainly which producers its value excludes, which it does not,
and what operational condition - not what property of the token - excludes the
remainder.

Every branch emits every declared key exactly once and in a fixed order, so a
short, reordered or extended transcript fails closed rather than reading as a
partial observation. A symlinked, absent, non-regular or unreadable node is an
explicit observation and not an error. A node with a link count other than one
is an error and stops the observation: the recorded readiness D0 saw this node
with a single link, and a second link is a different node from the reviewed one
rather than a variation on it. The parser refuses a non-regular node that
reports metadata, an absent node that reports a scan, an unscanned window that
reports a digest, a byte count or predicate hits, counts that do not sum to the
line total or that exceed it, and any malformed count, digest or metadata value.

The node is read once per predicate, so the scan is bracketed on both sides. A
verified full-length byte count is taken before the first pass and after the
last, and the window is digested before the first and after the last; a
consuming interface that empties after its first read, a buffer that grows during
the observation, or a node that begins reading short partway through the passes
fails closed rather than reporting a partial window.

What the tests do and do not establish, stated because the gap is the reason
this capability is read-only and observed. The suite executes the complete
generated root script through the target's own mksh and toybox under
qemu-aarch64, so the shell semantics, the regex engine and the partition
property are measured on the target's own binaries rather than the host's. It
does not test procfs: the node is replaced with an ordinary file, `id -u` and
`id -g` are replaced with literal root answers, and the node is small. So
procfs read dynamics, a multi-megabyte window, live root identity and the real
`collect()` execution path are unestablished offline and are the reason the
first invocation is an attended, observed read whose result is examined before
any further use, rather than an activation that is assumed to work.

Results live only under
`workspace/private/runs/s20plus-g986n-last-kmsg-observation-d0/` in newly
allocated private directories. Reused atomic no-replace file/directory-fsynced
publication writes one result or failure receipt. Serial, topology and boot ID
are hashed; inventory, public-snapshot and root-transcript bytes are not
persisted. Failure retains bounded output digests, never raw error text. Every
result reports zero S22+/A90/other-target commands and zero device effects,
writes, reboots and partition access.

A successful observation establishes the shape of the lines in this buffer and
nothing else. It does not establish that the node carries a completed prior
boot's kernel log, does not establish that userspace `init` records are present,
and does not establish retention of any kind - those were the refuted claims,
and they were removed from this section rather than weakened. It does not prove
native PID1 execution, says nothing about whether the buffer survives an Odin or
Download-mode transition, which is a different transition from a warm reboot,
and authorizes no candidate, marker, write, reboot, mode transition, payload,
partition, R1 or F1 action. The permanent common boundaries and target isolation
are unchanged.

## S20+ Routine Connected Actions

Status: **BINDING - ROUTINE D1 SETUP/CONTROL ACTIVE**

The routine D1 process is implemented only by
`workspace/public/src/scripts/revalidation/s20plus_g986n_routine_actions.py`
under `docs/operations/ROUTINE_CONNECTED_ACTIONS.md`. A current direct operator
request naming one exact action authorizes one invocation under this section.

A fresh direct operator request may name exactly one of these closed actions:

| Action | Exact effect | Terminal meaning |
|---|---|---|
| `install-magisk` | Package Manager installs/replaces the pinned official Magisk v30.7 APK without permission grants | package path verified; no launch or root claim |
| `stage-ap` | atomically claim one fixed `/sdcard/Download` directory and copy the pinned exact stock AP inside it | final device SHA-256 verified |
| `reboot-system` | one exact `adb reboot` | dispatch only; normal health remains pending |
| `enter-download` | one exact `adb reboot download` | dispatch only; Download state remains pending observation |
| `enter-recovery` | one exact `adb reboot recovery` | dispatch only; recovery state remains pending observation |
| `exit-download` | one exact payload-free `odin4 --reboot -d <Download endpoint>` after the attended handoff below | normal Android health required before closure |

## S20+ Attended Classic-Fastboot Read-Only Census

Status: **ORDINAL 1 CONSUMED ZERO-QUERY; ORDINAL 2 CONSUMED FOUR-QUERY PASS / HEALTHY RETURN**

The common boundary delegates one S20+-only census of the already observed
bootloader fastboot transport. The exact runner is
`workspace/public/src/scripts/revalidation/s20plus_g986n_fastboot_getvar_census.py`.
It applies only to the healthy operator-owned
`SM-G986N/y2q/y2qksx/G986NKSS8IYC2` and receives no authority from S22+, A90,
Download/Odin, TWRP, P0, root, an unlocked screen, or endpoint presence alone.

The host tool is official Google Platform-Tools `37.0.1-15733141` at the fixed
private path encoded by the runner: a 3,333,552-byte direct regular executable
with SHA-256
`a686e2c7e8dc9cf4cba0cb8a2eef05f7b2bd682c925abd032fe203215d80b618`.
No caller may choose or replace its path, bytes, serial, command, variable,
timeout, evidence root, or USB identity.

One attended invocation begins in fresh exact healthy Android. It inventories
all ADB rows, selects only the sole exact S20+, binds its serial and physical
USB topology in memory, repeats its public health and inventory, and requires
the prepared topology to be the ordinary `04e8:6860` Android role. The runner
then announces readiness but sends no reboot or mode-transition command. The
awake operator selects Magisk's on-screen bootloader reboot. The runner accepts
only one same-topology endpoint with all of:

- USB `18d1:d00d`, `bcdDevice=0100`, manufacturer `Google`, product `Android`;
- exactly one `ff/42/03` interface;
- exactly one 1024-byte bulk OUT and one 1024-byte bulk IN endpoint;
- exact raw serial continuity with the prepared Android target; and
- no second host fastboot interface and no remaining S20+ ADB row.

Only after those predicates pass may the pinned tool send, once each and in
order, `getvar product`, `getvar is-userspace`,
`getvar version-bootloader`, and `getvar max-download-size`. A remote
unsupported response is retained as evidence and never widened to `getvar all`.
The runner revalidates the tool before every request and the exact endpoint
after the fourth. Structured receipts retain only hashed serial/topology
identities and redacted bounded outputs; the common raw-first module preserves
the private ADB/fastboot streams before any parser sees them beneath
`workspace/private/runs/s20plus-g986n-fastboot-getvar-census/`.

This census has no fastboot download phase and permits no `boot`, `flash`,
`erase`, `reboot`, `oem`, `flashing`, `set_active`, `fetch`, lock, unlock,
partition, artifact, payload, root, shell, property, service, package, or file
mutation. It does not prove that `fastboot boot` is implemented. After its
terminal result the operator returns only by selecting the physical on-screen
`START` item; the runner's finalizer must then prove fresh same-target healthy
Android before releasing the shared action guard. Absence, ambiguity, identity
drift, timeout, host-tool
drift, or an unexpected response closes the invocation without another
fastboot command. The census is one-use and retires when its durable entry
intent is published, whether the later result is positive or failed; any later fastboot work requires a new
separately reviewed boundary decision.

Ordinal 1 published its entry intent but timed out before any fastboot endpoint,
entry observation, query intent, or fastboot command. Its finalizer later proved
fresh same-target healthy Android, published the exact `NO_PROOF` terminal, and
released the shared guard. Replacement ordinal 2 is the sole permitted later
invocation. Before claiming a new guard it must validate the immutable ordinal-1
entry receipt and terminal by their pinned size and SHA-256, rederive zero entry
observation and zero query intent, and require the shared guard absent. It uses
the identical endpoint, tool, four requests, return path, and no-replay rules.
It is consumed; its owner permits only terminal validation/re-emission. No
third ordinal is defined.

## S20+ Fastboot Boot Support Probe

Status: **CONSUMED - NO_PROOF - HEALTHY RETURN; TERMINAL OWNER ONLY**

The exact one-use F1 owner is
`workspace/public/src/scripts/revalidation/s20plus_g986n_fastboot_boot_support_f1.py`.
It exists only to determine whether the already proved classic bootloader
implements the optional RAM-only `boot` command. Independent review returned
`PASS_GO` and mechanical activation completed for its sole invocation. That
invocation is now consumed. The owner permits only validation/re-emission of
its terminal; no fresh prepare, approval, fastboot command, or second attempt
exists.

Its sole payload is the direct mode-`0400` resident-Magisk rollback
`boot.img`, exactly 67,108,864 bytes with SHA-256
`d67d0af219d40d29f9e4d34da873e7aa33577d56fab68e2beccfe707418f7efc`.
The predecessor closure pins the prior P0 rollback transfer and healthy-rooted
terminal, the four-query classic-fastboot census and healthy return, the
official Google Platform-Tools fastboot binary, and the exact census helper
source plus its raw-capture, D0 inventory, and routine-health source closure.
The approval also binds the exact prepared ADB executable receipt; execute and
final health must use the same bytes. Drift stops before a new guard or device
command.

For the sole invocation, `--prepare` claimed the shared S20+ guard, repeated
raw-first exact Android
health twice, binds the current boot and artifact closure, creates a new
private journal, and emits one approval beginning
`S20PLUS-G986N-FASTBOOT-BOOT-SUPPORT-F1-APPROVE:`. `--execute` accepts only
that complete token. The binding includes the new run-directory digest, so an
aborted run's token cannot authorize a fresh journal even when all device and
artifact inputs are otherwise identical. Execute revalidates the same target
and boot, then publishes a
one-use entry intent before asking the operator to select Magisk's bootloader
reboot. It accepts only the same-topology `18d1:d00d` `ff/42/03` endpoint and
publishes a boot intent before exactly one command:

`fastboot -s <bound-serial> boot <bound-resident-boot.img>`

Before the durable entry intent, an interrupted or declined prepare owns no
device effect. `--abort-pre-entry` validates the exact owned guard and bound
run, accepts either an exact prepared journal or its pre-publication absence,
requires the global consumed entry and all entry/boot/result nodes absent,
publishes or resumes a zero-effect close receipt, and releases only that run's
guard. It sends no device command. Once entry intent exists it is unavailable
and only physical return plus the finalizer may close the run.

The raw command streams are durable before classification. Only an exact
return-code-zero `Booting OKAY` is `COMMAND_ACCEPTED`; an explicitly recognized
remote unsupported reply is `UNSUPPORTED`; every other result is
`UNCERTAIN`. No result permits replay. The lane sends no other fastboot
command. A valid boot intent consumes one RAM payload-transfer attempt even if
the later command result is missing; partition and persistent writes remain
zero.

After acceptance the operator waits for Android. If the phone remains in
fastboot or the transient boot fails, the recovery path is physical `START` or
a power cycle into the unchanged persistent resident boot. `--finalize` sends
no fastboot command, requires the fastboot endpoint absent and a fresh same-
target healthy Android boot, publishes supported/unsupported/`NO_PROOF`, and
only then releases the guard. Accepted command output proves only that
`fastboot boot` is implemented; it does not prove candidate execution, native
PID1, or authority for the already consumed P0 image, a new image, a second
attempt, flash, erase, unlock, or any persistent mutation. Before any final
USB/ADB health read, the finalizer revalidates the exact census, raw-capture,
D0 inventory, and routine-health runtime sources bound by preparation. A
complete terminal may be re-emitted and its own leftover guard released with
zero device contact. Any boot intent/result additionally requires the exact
prior fastboot-entry observation; a valid entry without a boot intent may
close only as `NO_PROOF` after healthy return.

## S20+ Retained-T2 Volatile Fastbootd Census

Status: **TWRP FASTBOOTD CENSUS CONSUMED - NO_PROOF RETURNED HEALTHY - TERMINAL OWNER ONLY**

This is the only repaired successor to the corrected classic-fastboot report's
fastbootd question. It applies only to the already retained exact TWRP T2 on
the operator-owned `SM-G986N/y2q/y2qksx/G986NKSS8IYC2`. The exact T2 root USB
profile is deliberately ADB-only: it creates no fastboot FunctionFS route,
never starts fastbootd, and redirects a `fastboot` property request to ADB.
Therefore this is a combined attended D1 volatile-control and D0 read-only
census, not an as-is read-only TWRP feature.

The FunctionFS-mount-repaired terminal owner is
`workspace/public/src/scripts/revalidation/s20plus_g986n_twrp_fastbootd_census.py`,
60,738 bytes at SHA-256
`9e89e9fd56630d571270faa2ee9410049c4fb8b5bd9ae8800f9a9bf840ac6225`,
with activation-normalized SHA-256
`7ea137f132f00f6fa208b647b9374d0e844560f0010174b6445d0a9d48bdd7be`.
`LIVE_ACTIVE=true` only for strict consumed-state refusal and terminal
re-emission. Its 33,031-byte focused test SHA-256 is
`f4ebe28f3114c18fa3aa8c3cd1dd4e0c652c0678a06434ebe08607b436a3036d`.
The runner exact-binds the active TWRP boot-identity D0, T2 profile, completed
T2 retained predecessor, classic census helper, common raw-capture module,
S20+ inventory/health parsers, and official Google Platform-Tools fastboot.

The sole invocation is consumed. No new connected invocation or enable attempt
is authorized. The owner remains active only to validate/re-emit the exact
terminal with zero device contact.
For this section only, the already proved retained-T2 predecessor selects its
sole row in ADB state `recovery` rather than the normal-Android `device` state;
this grants no recovery ADB command outside the fixed profile below.
It rederives the 43-node retained T2 journal and terminal SHA-256
`da24acd3b33c78f4ed41565858e5314bb2c3a1acaf020ac06fb83fd99ab84d05`,
selects only its hashed serial/topology in ADB state `recovery`, and rechecks
root UID, TWRP `3.7.1_12-AstroForge_v2`, exact incremental/security fields,
`mtp,adb`, running adbd, current boot ID, and the T2 marker. A fixed read-only
preflight requires the existing stopped fastbootd service, direct existing
`/dev/usb-ffs/fastboot` directory with no mount of any type, absent configfs
`ffs.fastboot`, active sole `ffs.adb`, controller
`a600000.dwc3`, and current `04e8:6860` recovery gadget. The read-only snapshot
prints the actual UDC, function/link/mount states, and four configfs USB values
before host-side exact comparison, so a mismatch is diagnosable without an
effect intent. Host USB descriptor `0419` is not treated as proof of the
configfs `bcdDevice` file; `0100` is written only after detaching for fastboot.

After one durable no-replay enable intent, one fixed no-input root-ADB script
requires the direct existing `/dev/usb-ffs/fastboot` directory and absent
fastboot FunctionFS mount, mounts exactly one `functionfs` instance named
`fastboot` there with fixed `rmode=0770,fmode=0660,uid=1000,gid=1000`, creates
only the absent volatile configfs `ffs.fastboot` function, starts the already
defined fastbootd service, and waits for endpoints. It then detaches only the current recovery gadget,
leaves the adbd process untouched, replaces the validated volatile configfs
`f1` symlink from `ffs.adb` to `ffs.fastboot`, writes exact `18d1:4ee0`,
`bcdDevice=0100` gadget identity and the `fastboot` configuration string, and
rebinds the same controller. Its exact
2,044-byte preflight, 2,201-byte inner control, and 2,969-byte launch strings
have SHA-256 values
`ce11dd0302c3bad95d5a1be5729e65e9805259cfdeb9b09fa3c64825895418f7`,
`5aad2d2b57b20466a687cc9e5214ec45f386f65bf094ff5388f6ae77348efc23`,
and `48a554854395191f53d505a27498c56094d61d1b81bee29cf7330206f6abbf90`.
The effect touches only the fixed volatile FunctionFS mount,
recovery-boot service/configfs, and `/tmp` state. It opens no block device and changes no persistent file or persistent
property, package, module, partition, boot image, or recovery image; its fixed
`ctl.start fastbootd` write is a volatile service control. The unlinked adbd
process is left untouched until physical reboot. A disconnect or
uncertain result never replays the enable; attended physical System reboot is
the fixed recovery path.

A guard-only or prepared-only host-reporting cut before enable intent may use
only `--abort-pre-effect`. It validates that every enable/entry/query/probe
node and the global consumed marker are absent, publishes a zero-device-effect
abort, and releases only its own guard. After enable intent it is unavailable;
the finalizer validates the complete intent/result prefix, allocates a fresh raw
capture namespace for every return attempt, and never turns malformed evidence
into PASS or `NO_PROOF`. Direct-entry existence checks include broken symlinks;
enable/query/probe/abort receipts use exact schemas and rederived raw-result
hashes, and an abort receipt/guard-release cut resumes without rewriting it.

Only the same raw serial and physical topology may enumerate as one
`18d1:4ee0`, `bcdDevice=0100`, `ff/42/03` bulk fastboot endpoint. The pinned tool then sends
exactly `getvar is-userspace`, `getvar product`,
`getvar version-bootloader`, and `getvar max-download-size`, once each and in
that order. The first must return `yes` before any later request. `getvar all`,
download, boot, flash, erase, set-active, reboot, continue, fetch, OEM,
logical-partition, lock/unlock, caller-selected variables, and every other
fastboot request are absent. Raw streams are durable before parsing and
structured output retains only hashed private identities.

Success remains return-pending until TWRP UI or physical keys reboot System and
fresh exact healthy Android appears with the same serial/topology, a different
boot ID, stable foreign-device inventory, and zero commands to S22+, A90, or
other targets. Failure after enable intent has the same physical return and
cannot replay. The one-use consumed marker survives either outcome. A PASS
proves only that this T2 boot exposed userspace fastbootd and answered the four
reads; it grants no PID1, transient boot, fastboot mutation, partition, or
future invocation authority.

The consumed invocation durably armed one volatile enable attempt but observed
no exact fastbootd entry and created zero getvar intents. The operator returned
through TWRP System to a fresh exact healthy Android boot. Its 1,456-byte final
result has SHA-256
`8979538332be37879700b2f455e77eb9e12c1ed4ccc3efbdb5d7d49bde90b0a4`
and verdict `NO_PROOF_S20PLUS_G986N_TWRP_FASTBOOTD_RETURNED_HEALTHY`.
It records zero persistent writes, partition operations, fastboot mutation
commands, and other-target commands. Replay is false, the consumed marker is
retained, and the shared guard is absent.

Any activation requires independent review of the common fastboot exception,
this section, exact runner/scripts/tests/dependencies, T2 predecessor,
volatile recovery path, raw-first behavior, and physical return. Mechanical
activation may then change only the runner boolean, its exact full identity,
this status/top-level status, the S20+ registry cell, focused activation
assertions, and current GOAL wording. Until both reviews close, every connected
mode stops before ADB, USB, fastboot, service, configfs, or device contact.

## S20+ Retained-T2 Staged Fastbootd Preparation Probe

Status: **CONSUMED - NO_PROOF RETURNED HEALTHY - TERMINAL OWNER ONLY**

This is a distinct one-use successor to the consumed fastbootd census above.
It does not retry that enable or attempt a USB role switch. Its sole question
is whether exact retained T2 can synchronously reach four preparation stages
while the existing ADB gadget remains attached: `functionfs-mounted`,
`configfs-function-created`, `service-running`, and `endpoints-ready`.

The terminal owner runner is
`workspace/public/src/scripts/revalidation/s20plus_g986n_twrp_fastbootd_prep_probe.py`,
41,056 bytes at SHA-256
`60b3e72996c87eb884ade79112301a541d5af400bbed102dd1e7a46fd71703c4`,
with activation-normalized SHA-256
`8c52caa352779509d17e675fd544089e4e3b6ccb22cde1a6aab878e39a225b26`.
`LIVE_ACTIVE=true` only for consumed-state refusal and terminal re-emission.
Its 12,815-byte focused test SHA-256 is
`b2e93d7c5070cbaf01e71f94d00823972041476b5bd6c0b4557ad1e5929389dc`.
The fixed 1,978-byte preparation script SHA-256 is
`11d05212679b5b2c488688393a3cc1ba7773b66e27e9821b212ff3c07c710b9a`;
the 987-byte post-state script SHA-256 is
`34e74bf7cbfb5185d60d28b265397873a81b41407ab44ddec49d64c5dc8e9481`.

Preparation exact-binds the consumed predecessor's 1,456-byte healthy-return
terminal SHA-256
`8979538332be37879700b2f455e77eb9e12c1ed4ccc3efbdb5d7d49bde90b0a4`
and 534-byte consumed marker SHA-256
`df486135a3619871e76b891a4b4a0f8f90d1693d0b43a9cc4629c52c3f947153`,
then rederives its strict journal with zero device contact. It requires the
shared guard absent, the exact retained-T2 predecessor, current recovery boot,
ADB identity, topology, fixed thirteen-field preflight, source closure, and
one new private no-replace journal before its effect intent.

After one durable no-replay intent, the selected root-ADB command synchronously
mounts exactly the fixed volatile FunctionFS instance, creates only the absent
volatile configfs `ffs.fastboot` function, starts only the existing fastbootd
service, and waits at most ten seconds each for the service and `ep0/ep1/ep2`.
It prints one ordered stage line only after each stage completes. A second
fixed read verifies the mount, function, service, endpoints, unchanged ADB
`f1`, absent `f2`, same UDC, `mtp,adb`, and running adbd. The same recovery boot,
topology, identity, and foreign-device inventory must remain unchanged.

The probe never detaches or writes UDC, changes VID/PID/device strings, links
the fastboot function into the gadget, sends any fastboot command, or accesses
a block device. USB role switches, fastboot requests, persistent writes,
partition operations, and commands to S22+, A90, or another target are exactly
zero. Success or any post-intent failure remains return-pending until attended
TWRP System reboot and fresh exact healthy Android. The one-use marker survives;
uncertainty never replays, while a complete terminal may only be re-emitted.

Independent dormant review returned `PASS_GO` with zero critical, major, or
minor findings for this section, exact runner/scripts, predecessor binding,
raw-capture rederivation, hostile cut/guard/final tests, physical return, and
the higher permanent FunctionFS exception. Mechanical activation changes only
the reviewed boolean, full runner/test identities, and declared status. Each
live invocation still requires a fresh direct attended request in retained T2.
Activation-only independent review returned `PASS_GO` with zero findings and
zero reviewer device contacts or writes.

The sole invocation consumed its intent, then the exact shell `mount` returned
zero with 70 stdout bytes containing an `ENOENT` diagnostic before any declared
stage line. Classification was therefore `invalid-output`; no post-state read,
USB switch, or fastboot command followed. Physical TWRP System return produced
fresh exact healthy Android and terminal
`NO_PROOF_S20PLUS_G986N_TWRP_FASTBOOTD_PREP_RETURNED_HEALTHY`. The 1,275-byte
terminal SHA-256 is
`ea9a201bf1bd9a093c70a3791ebf4fb1b1b4f489788bfe2660ee2c1d5372221d`;
the 657-byte consumed marker SHA-256 is
`b0349cb99202bb5997f196fc74db7656bf25342f068e5b955339807c0847a4c0`.
Replay remains false and USB role switches, fastboot commands, persistent
writes, partition operations, and other-target commands remain zero.

## S20+ Retained-T2 Corrected-Order Fastbootd Preparation Q1

Status: **TWRP FASTBOOTD PREP Q1 CONSUMED - PASS RETURNED HEALTHY - TERMINAL OWNER ONLY**

Q1 is the sole proposed successor to the consumed first preparation probe. It
does not alter that terminal or retry its intent. Exact T2 ramdisk inspection
shows its own init creates `functions/ffs.fastboot` before mounting the named
FunctionFS instance; the consumed probe used the inverse order and stopped at
the mount with `ENOENT`. Q1 changes only those two ordered steps.

The terminal owner runner is
`workspace/public/src/scripts/revalidation/s20plus_g986n_twrp_fastbootd_prep_q1.py`,
42,079 bytes at SHA-256
`0f7d3c5ed460ce70ceb37aca0bc369f5ec7cb65d14695067f33c5f039a3fdc3f`,
with activation-normalized SHA-256
`53d297e007b2a7246a7a1c8cbecb743ec51d53ce5d64eb66789678a25e7a4bdd`.
`LIVE_ACTIVE=true` only for consumed-state refusal and terminal re-emission.
Its 12,985-byte focused test SHA-256 is
`f0fe7f0e921e3238acf7793bf0ffb50c8b926a47f8c6881cdc92c236df82eccd`.
The fixed 1,978-byte corrected preparation script SHA-256 is
`02cea7562ec7f8b28beeec3086729322c91daff549cc7befc5320c8c86a24ffa`;
the unchanged 987-byte post-state script SHA-256 is
`34e74bf7cbfb5185d60d28b265397873a81b41407ab44ddec49d64c5dc8e9481`.

Q1 exact-binds and host-rederives the consumed predecessor's terminal and
marker above, its 688-byte command result at SHA-256
`50042ef670fd700d907773eee4f046039cdb693f1127d9878049a2909d97903e`,
and the raw return-code-zero 70-byte `ENOENT` stdout at SHA-256
`6dd9ce2743aaca177c1194e88b0ec4e88493c72f0d59ab1496163855b926ae3a`.
It requires the shared guard absent and repeats the same retained-T2 recovery,
identity, topology, preflight, source, raw-first, journal, uncertainty, and
physical-return gates.

After one new durable no-replay intent, Q1 creates only the absent volatile
configfs `ffs.fastboot` function and verifies it, mounts only the named
FunctionFS instance with the same fixed options, starts only the existing
fastbootd service, and waits for `ep0/ep1/ep2`. It emits the four stage lines in
the corrected order: `configfs-function-created`, `functionfs-mounted`,
`service-running`, `endpoints-ready`. A fixed post-read retains ADB and verifies
the same state. It never detaches or writes UDC, changes USB identity, links the
fastboot function, sends a fastboot command, accesses a block device, or writes
persistent state. Any post-intent outcome requires physical TWRP System return
and fresh exact Android health; uncertainty never replays.

Independent review covered the exact predecessor incident, corrected ordering,
common-boundary wording, runner, scripts, tests, source closure, raw ordinals,
no-replay journal, and physical return and returned `PASS_GO` with zero
findings after one raw-evidence publication defect was removed. Mechanical
activation rotated only the boolean, exact full runner/test identities,
status/registry/goal assertions, and report. Each live invocation still
requires a fresh direct attended request in retained T2.
Activation-only independent review returned `PASS_GO` with zero findings and
zero reviewer device contacts or writes.

The sole Q1 invocation proved all four ordered stages, retained ADB, and
returned through attended TWRP System to fresh exact healthy Android. Its
1,552-byte probe result SHA-256 is
`89b1bc15c3705e5f0f8c59184b1d50afbb347cfc49f8299f9f1b87510fad8462`;
its 1,273-byte terminal SHA-256 is
`afdabd50be11120dafb73793c08bbb8b78e69a108a029c13134f6825ba53cc53`
with verdict `PASS_S20PLUS_G986N_TWRP_FASTBOOTD_PREP_Q1_RETURNED_HEALTHY`.
The 654-byte consumed marker SHA-256 is
`360bffd3918aa5b693eef723e130009ff6199cbf3ac95add80e40d5990b68b9c`.
Replay is false; USB role switches, fastboot commands, persistent writes,
partition operations, and other-target commands are zero. Q1 grants no later
preparation invocation or gadget switch.

## S20+ Retained-T2 Fastbootd Census Q2

Status: **TWRP FASTBOOTD CENSUS Q2 CONSUMED - NO_PROOF RETURNED HEALTHY - TERMINAL OWNER ONLY**

Q2 was the sole reviewed successor permitted to use Q1's proved preparation to test
the host-visible userspace fastboot transport. It does not replay the consumed
census, first preparation probe, or Q1. The terminal owner runner is
`workspace/public/src/scripts/revalidation/s20plus_g986n_twrp_fastbootd_census_q2.py`,
63,723 bytes at SHA-256
`6fa7e0fd0f03406b691b36287654178bf6ebcad1daaea8bc19ef13c958767a86`,
with activation-normalized SHA-256
`00d8853eb8d43a24424dffff5e5b5edbb9326c6cfad03b5e348a3996397ef328`.
`LIVE_ACTIVE=true` only for consumed-state refusal and terminal re-emission.
Its 34,011-byte focused test SHA-256 is
`00ef3c067db164ef6cb72501051bff8956f45ff9876e4411570e783bcdc035d2`.

Q2 exact-binds and host-rederives Q1's 1,273-byte final result SHA-256
`afdabd50be11120dafb73793c08bbb8b78e69a108a029c13134f6825ba53cc53`,
654-byte consumed marker SHA-256
`360bffd3918aa5b693eef723e130009ff6199cbf3ac95add80e40d5990b68b9c`,
and 42,079-byte terminal-owner runner SHA-256
`0f7d3c5ed460ce70ceb37aca0bc369f5ec7cb65d14695067f33c5f039a3fdc3f`.
It rejects anything other than Q1 `PASS`, `prep_proved=true`, healthy Android
return, no replay, and zero USB switches, fastboot commands, persistent writes,
and partition operations. Current T2 recovery must retain Q1 serial/topology
continuity, stable other-device inventory, and a boot distinct from Q1's
returned Android boot.

The fixed 2,044-byte preflight SHA-256 is
`ce11dd0302c3bad95d5a1be5729e65e9805259cfdeb9b09fa3c64825895418f7`.
After a new durable one-use intent, the 2,244-byte inner control script SHA-256
`963ddd660fbe26e383df3150cae1338958e4cf8da02980b963ae140856ab76e3`
creates and verifies only `ffs.fastboot`, mounts only the fixed FunctionFS
instance, starts the existing service, waits for its endpoints, then detaches
the current recovery gadget, replaces only `f1` with the fastboot function,
sets the fixed `18d1:4ee0` identity, and rebinds the same controller. Its
3,015-byte fixed launch script SHA-256 is
`a1ff270dcda78d08df4ef8b547b0d62067e7055ea4482d1c0c09120a7cf022ef`.

Only the sole same-topology `18d1:4ee0`, `ff/42/03` bulk endpoint with exact
serial continuity is accepted. The pinned official Google fastboot tool may
then send exactly, once and in order, `getvar is-userspace`, `getvar product`,
`getvar version-bootloader`, and `getvar max-download-size`. The first must
return `yes`; unsupported later variables remain evidence. `getvar all`, every
download/payload, boot, flash, erase, reboot, continue, fetch, OEM,
logical-partition, set-active, lock/unlock, and caller-selected request are
forbidden. Raw streams precede parsing and remain private.

Success or any post-intent uncertainty is one-shot and requires attended TWRP
or physical-key System return followed by fresh exact healthy Android. Q2
records zero persistent writes, partition operations, mutation commands, and
commands to S22+, A90, or another target. It proves only userspace fastbootd
transport and the four fixed reads; it grants no PID1 claim or later fastboot
authority.

Independent review covered the new common-boundary delegation, Q1 predecessor,
corrected control order, exact runner/scripts, raw-first acquisition, endpoint
binding, query grammar, one-shot journal, physical return, tests, and
cross-target isolation and returned `PASS_GO` with zero findings. Mechanical
activation rotated only its boolean, full runner/test identities, and declared
registry/contract/report/goal status. Each live invocation still requires a
fresh direct attended request in retained T2.
Activation-only independent review returned `PASS_GO` with zero findings and
zero reviewer device contacts or writes.

The sole Q2 invocation durably armed one enable attempt, then observed no
matching fastbootd USB endpoint during the fixed 30-second window. Its failure
hash exactly identifies the fixed endpoint-arrival timeout, not an observed
foreign or malformed fastboot interface. No entry receipt or getvar intent was
created. Attended TWRP System return reached fresh exact healthy Android. The
1,465-byte terminal SHA-256 is
`e39a663e7eace189f6fdd1e9853efec3d7b6a0a1e68d3ace91a51fd561df5ac8`
with verdict `NO_PROOF_S20PLUS_G986N_TWRP_FASTBOOTD_Q2_RETURNED_HEALTHY`;
the 543-byte consumed marker SHA-256 is
`b8d620431c0b29c74abf8643776227a65b01a52748dabe5b3ba19a97199e2795`.
Replay is false; query intents, fastboot commands, persistent writes, partition
operations, mutation commands, and other-target commands are zero. Q2 grants
no later switch or query invocation.

## S20+ Routine Connected Action Extensions

### Download-mode normal return

Status: **BINDING - ATTENDED PAYLOAD-FREE DOWNLOAD RETURN ACTIVE**

The exact return helper is
`workspace/public/src/scripts/revalidation/s20plus_g986n_download_exit_d1.py`.
It is a D1 control action and is separate from the boot-only F1 runner. The
operator first disconnects the USB cable while the phone remains in Download
mode and runs `--arm`; the helper requires an empty `odin4 -l` baseline and
records it before any endpoint is accepted. After the operator reconnects the
same attended phone, `--confirm` requires the exact confirmation token
`S20PLUS-G986N-DOWNLOAD-EXIT-CONFIRM`, exactly one Samsung `04e8:685d`
`SM8250` endpoint, one of the two allowlisted paired-controller topology
hashes, and a stable character-device identity. The helper then sends exactly
`/usr/bin/odin4 --reboot -d <endpoint>` once. No `-a`, `-b`, `-c`, `-s`, `-u`,
PIT, archive, or partition payload is accepted.

The Odin executable is pinned to `/usr/bin/odin4`, size `3746744`, SHA-256
`6754aa54f2abe6e99ece32414cd34c8b23b28dbddde537a33203036813637c3b`.
Dispatch intent is durable before the command, output is bounded and stored
privately, and any nonzero, timeout, endpoint drift, or post-dispatch
uncertainty retains the shared action guard and forbids replay. The helper
performs bounded exact-target ADB inventory, topology, public-health, and
SELinux checks after return. Only a durable healthy result releases the guard;
`--finalize` performs that read-only health closure and never sends Odin.
The incident-reviewed recovery-only finalizer may also consume the exact
one-shot result `returncode=0`, `post_state=changed`, and
`RECOVERY_PENDING_S20PLUS_G986N_DOWNLOAD_EXIT_UNKNOWN`. It revalidates the
original no-payload intent and raw output hashes, sends no Odin command, and
releases the guard only after fresh exact-target normal Android health whose
ADB devpath hash exactly equals the already durable, allowlisted Download
endpoint topology hash. Its
terminal receipt preserves the source verdict and records
`exit_dispatch_proven=false`; it never relabels the uncertain dispatch itself
as proved. Nonzero, absent raw evidence, malformed types, other endpoint states,
or failed health retain the guard.
This activation grants one fresh attended `exit-download` D1 request at a
time. It grants no root, boot-image, recovery, partition, or F1 authority.

### Patched-AP retrieval

Status: **BINDING - ROUTINE D0 PATCHED-AP RETRIEVAL ACTIVE**

The independently reviewed `retrieve-patched-ap` implementation is present in
the runner's closed live `--action` choices. The current operator request to
bring back the completed file authorizes one invocation of this exact D0
retrieval after its normal exact-target preflight.

The D0 retrieval is limited to exactly one regular file directly under
`/sdcard/Download` matching the closed grammar
`magisk_patched-30700_[A-Za-z0-9_-]{1,64}.tar`. The runner uses a fixed `find`
expression followed by a device-side fixed `LC_ALL=C` extended-regex filter,
so invalid glob matches are never emitted to the host. It rejects zero or
multiple valid matches, requires a size from 1 GiB through 12 GiB, computes the device-side
SHA-256, and performs one `adb pull -a`. It writes only to
`workspace/private/inputs/s20plus_g986n/G986NKSS8IYC2_KTC/patched/`, checks
host free space, compares the pulled size and SHA-256, and publishes with an
atomic no-clobber hard link. Partial files are unique and removed on a handled
failure only when they are exact regular non-symlink files. An unexpected node
or cleanup failure retains the guard and fails closed. It neither deletes nor
modifies the device file.

The fixed routine guard excludes concurrent retrieval/setup/control. A
retrieval has zero device effects; a durable success releases the guard, and a
failure may release it only because no device mutation or control dispatch was
attempted. It reads no other Download name, package data, credential, app-
private path, partition, or block device and creates no root, patch, flash, or
F1 authority.

Routine public reads continue through the separately active D0 runner. A later
normal-health read may close a reboot return, but an absent or late observation
never authorizes resending the reboot or mode-entry command. No setup or
additional control action may start while normal health or the requested mode
remains unresolved.

Every proposed D1 invocation:

1. pins `/usr/bin/adb` to canonical realpath
   `/usr/lib/android-sdk/platform-tools/adb` and SHA-256
   `05a1a4435e436230931acd8737fd68f31542d652731d3ca8c464cab7a42be226`;
2. validates every fixed host artifact before device contact;
3. atomically creates the fixed private `active-action.json` guard and writes
   one no-clobber private intent before the first connected command;
4. inventories all ADB rows and selects one healthy exact
   `model:SM_G986N` / `device:y2q` / `product:y2qksx` /
   `G986NKSS8IYC2` target;
5. records only SHA-256 representations of serial, topology, and boot ID;
6. sends the named effect once with no automatic retry; and
7. writes one no-clobber private result or failure receipt.

The two fixed setup inputs are:

- official Magisk v30.7 APK: `11,613,864` bytes, SHA-256
  `e0d32d2123532860f97123d927b1bb86c4e08e6fd8a48bfc6b5bee0afae9ebd5`,
  installed only as package `com.topjohnwu.magisk` using exact
  `adb install --no-streaming -r`; and
- exact stock AP
  `AP_G986NKSS8IYC2_G986NKSS8IYC2_MQB93855401_REV00_user_low_ship_MULTI_CERT_meta_OS13.tar.md5`,
  `8,799,989,882` bytes, SHA-256
  `460a414ca8ba0d9fb64aa53de0fc1c1cc87ae75f0d79a1a1496e478bafa08753`.

AP staging requires at least 20 GiB free in shared storage. The runner first
claims the fixed artifact-specific directory
`Codex-S20Plus-IYC2-460a414ca8ba` with one atomic failing-if-present `mkdir`.
It pushes the AP only inside that newly owned directory and verifies its
device-side SHA-256. There is no rename/publish or overwrite operation. A
failure after directory creation starts may leave the directory or file and
retains the active guard; do not replay or delete it without a separately
represented action.

The fixed guard prevents concurrent or later routine setup/control. An
effect-free preflight failure removes it only after a durable failure receipt;
a setup success removes it only after a durable result. Any effect-attempted
failure and every control dispatch retain it. The runner's separate host-only
control finalizer requires durable one-dispatch evidence and a current explicit
operator confirmation matching one of: normal reboot returned, Download
observed/returned, or recovery observed/returned. Only that finalizer clears a
control guard. A missing, malformed, or mismatched guard fails closed.

This routine process never launches Magisk, patches AP, reads package data,
grants permissions, invokes root, changes settings/properties/services, sends
Odin or partition bytes, accesses `/efs` or block devices, or claims Download,
recovery, root, rollback, or flash readiness. F1 and all partition actions
remain undefined.

## Evidence

- Durable raw execution evidence belongs only under
  `workspace/private/runs/s20plus-g986n-d0-inventory/`.
- The result may retain the public model, device codename, build fingerprint,
  firmware/build versions, Android and security-patch versions, kernel/SoC
  identity, verified-boot fields, SELinux mode, and boot-completion state.
- The ADB serial, USB topology, boot ID, complete inventory, and other attached
  serials are recorded only as SHA-256 digests. Raw values remain in memory and
  are never printed or durably written by the runner.
- A public summary may contain only non-private identity and health fields plus
  command counts. S22+, A90, and other-target command counts must be zero.
- Success writes one no-clobber `result.json`. Failure writes one no-clobber
  `failure.json` containing only a hashed failure signature, actual command
  counts, zero-effect assertions, and a stop verdict. Neither path clears the
  durable active-intent guard or retries the command sequence.
- Routine D0 raw evidence belongs only under
  `workspace/private/runs/s20plus-g986n-routine-d0/`. Public summaries may
  retain only the target's public properties, CSC resolution, command counts,
  zero-effect assertions, verdict, and private result SHA-256.

## Arbitrary F1 and unlisted D1 are not defined

The binding sections above define six exact routine D1 setup/control actions,
one exact one-use census D1, and one exact D0 patched-AP retrieval. They do not
activate or imply arbitrary D0 or D1. Except for the exact fastboot-boot
support probe, bootstrap F1, resident F1, boot recovery-canary B0 F1,
and the single recovery-canary T0 F2 section immediately below, this contract
defines no S20+ F1/F2, arbitrary flash, non-boot partition recovery, or
rollback capability. Any such work requires a
later exact contract amendment, recovery design, appropriate artifacts,
proportional validation, independent safety review, and fresh authority.
Bootloader-unlocked state and a passing D0/D1 do not grant those capabilities.

## Recovery-canary T0 F2

Status: **BINDING - ATTENDED RECOVERY-CANARY T0 F2 ACTIVE**

This section activates the one S20+-only F2
exception delegated by `AGENTS.md` and
`docs/operations/DEVICE_ACTION_RISK_TIERS.md`. It applies only to the exact
operator-owned `SM-G986N` / `y2q` / `y2qksx` / `G986NKSS8IYC2`. Every other
recovery image, target, partition, path, and command remains forbidden.

The active concrete owner is
`workspace/public/src/scripts/revalidation/s20plus_g986n_recovery_canary_t0_f2.py`,
153,798 bytes at SHA-256
`a91d45e14f4cb82f10a83a8c2bdc38126deb20b9b841918888ec45842ad51e75`
and activation-normalized SHA-256
`82a357b96f5b7cc03868d5c174d70f5b3d66a4aa2525482e14bd862e40d5425b`.
`T0_F2_ACTIVE=true`. Its 54,687-byte focused test is SHA-256
`5ffb49c0836ebff473ef2a09268ee7c60073d418c10477036f7d4a8ceaea6c94`
and passes 44/44; the owner plus earlier T0 model and recovery-digest profile
pass 79/79. Activation creates no run or standing approval; live use still
requires exact fresh preparation, its emitted approval, attendance, and all
current health/recovery gates.

The owner pins the earlier H0 artifact model, fixed recovery-digest profile,
exact S20+ inventory and raw-capture helpers, and the current reviewed B0
target/USB/process-cage primitives. It calls no B0 candidate or rollback
transfer function. Any dependency byte or imported API drift stops. The CLI
accepts only an internally allocated closed-grammar run ID and exact emitted
approval/physical-confirmation tokens; it accepts no serial, endpoint, path,
artifact, partition, shell fragment, command, property, executable, or output
destination.

Its strict journal accepts only the fixed regular-file namespace and exact
typed predecessor graph. Preparation, execution pre-transfer, and either final
health or pre-candidate abort each have a separate one-shot recovery-read
intent. `--resume` first quiesces any candidate/rollback cgroup, rederives a
complete missing result from raw capture where possible, otherwise publishes
unknown without replay, and can consume only an already-bound physical
confirmation/arrival. Fake semantic JSON, an unknown node, a duplicate raw
ordinal, a result without its intent, or a classification not reproduced from
raw bytes stops.

The only candidate is the recovery-only AP at 36,556,841 bytes and SHA-256
`30227458889f1fa99eca192c9b7f8747f168d9e33cc1f407b52ae2b4d298559a`.
Its sole member is `recovery.img.lz4`, 36,547,618 bytes at SHA-256
`7f0e6b53a1036904fd02c5e8c2c014d3112ffb58fc33f9aa9a26c0962af45928`;
the decoded fixed-size recovery image SHA-256 is
`e1297613df576d25cc9391df97dac7cf316fee545f56111e6bc5340cb8ce659b`.
The only rollback is the exact-stock recovery-only AP at 36,608,041 bytes and
SHA-256
`ac9745b642c7fbd950d988671f707e47d58f8e2092464b27a37bede2267d7157`.
Its sole member is `recovery.img.lz4`, 36,600,544 bytes at SHA-256
`6b962af2fc4fcc424d16ecdcee1793bdd6d4c8dba2e80d35cb21961fcb865923`;
the decoded exact-stock recovery SHA-256 is
`dd797bc0a462d2486ff71c020e89d1137df46299374e48855012e36e86f97e0e`.
No archive may contain boot, VBMeta, DTBO, BL, CP, CSC, super, userdata,
persist, EFS, misc, or a second member.

Preparation is read-only. Under a future activation, one direct attended
request may acquire the shared S20+ action guard, validate the complete host
closure, select exactly one exact healthy S20+ while permitting but never
addressing foreign ADB rows, and run the fixed root-health plus recovery-digest
profile. `/dev/block/by-name/recovery` must resolve to the H0-derived direct
block node `/dev/block/sda24`, report exactly 82,694,144 bytes, and hash to the
exact stock recovery above. The target serial, topology, current boot, build,
healthy rooted Android, Magisk 30.7/30700, enforcing SELinux, and stock PID 1
are hash-bound around that read. Preparation records an empty Download
baseline and emits one approval beginning
`S20PLUS-G986N-RECOVERY-CANARY-T0-F2-APPROVE:` with a 15-minute expiry. It
sends no reboot, Odin, transfer, or other device effect.

Only the byte-identical approval may start execution. Execution repeats the
exact Android/root/recovery-digest read and requires the same prepared boot,
then durably records the Download intent before one exact selected-target
`adb reboot download`. A missing arrival permits no candidate claim or
transfer; after an attended payload-free/manual Android return, the health-only
`abort-pre-candidate` path may record zero partition attempts and release the
guard. It never sends a return command.

After one newly bound exact Download endpoint arrives, a global no-replace
candidate claim is published before candidate intent. That claim permanently
prevents another run from sending this candidate even if execution cuts before
the local intent. The candidate command is exactly
`/usr/bin/odin4 -a <exact-candidate-AP> -d <bound-USBFS>` with no auto-reboot.
The AP, Odin, and process-cage shell remain open and identity-stable across the
command and are revalidated afterward. Intent precedes the caged bounded raw
capture; descendant quiescence precedes observation or rollback. Missing,
partial, timed-out, locally rejected, or ambiguous output consumes the attempt
and never permits replay.

Only a completed candidate classification publishes the already-reviewed
one-shot attended direct-Recovery action intent. The operator must leave
Download directly for Recovery without booting Android. The bounded observer
requires the same serial/topology, ADB state `recovery`, a fresh boot ID, exact
IYC2 identity, running root adbd properties, and the exact fixed marker SHA-256
`5aafd7ca6918bf82aef0b7de62346d8de1b17bb0c9ececafa15978cfae2c87b0`.
Absence, malformed output, Android arrival, or timeout is `NO_PROOF`; it never
authorizes a candidate retry.

From proved recovery ADB, rollback entry is one separately journaled exact
`adb reboot download`. If recovery ADB or automatic arrival is unavailable,
the owner may instead publish one 15-minute attended physical-rollback arm;
only its exact returned confirmation may bind the current sole exact Download
endpoint. The confirmation permits one deadline-bounded initial observation;
an owner cut permits at most one separately intended resume observation before
the original deadline. Expiry, absence, ambiguity, listing/identity mismatch,
or either observation miss is durable and no later endpoint may be rebound.
Both branches converge only on
`/usr/bin/odin4 --reboot -a <exact-stock-recovery-AP> -d <bound-USBFS>`.
Rollback intent consumes its sole attempt. Uncertainty permits observation and
health finalization only, never a second Odin transfer.

Terminal closure repeats exact healthy rooted Android on a later boot and the
fixed recovery digest read. It separately records candidate/rollback attempts,
proved transfer counts, canary claim, rollback classification, and exact stock
bytes. Only exact stock recovery plus healthy Android releases the shared
guard. A raw rollback result that remains unproved cannot be relabeled as a
completed transfer merely because stock bytes are later observed.
The final Android wait retries only genuine exact-target absence; malformed or
ambiguous inventory, prepared-serial metadata mismatch, a wrong state, or a
foreign exact-target selection stops immediately.

This capability expires on target/build, recovery node, Magisk, artifact,
source, ADB/Odin, endpoint/topology, key-choreography, journal, or physical
Download-path drift; any new incident also stops activation. The first global
candidate claim permanently retires fresh T0 candidate use. A T0 terminal,
including `PROVED`, grants no T1 authority. T1 requires a separate exact
contract amendment, review, preparation, and approval.

Independent hostile review of the common revision-3
boundary, F2 tier, this section, owner, tests, exact artifacts, recovery-digest
read, key choreography, cut/recovery behavior, and higher-precedence
interactions returned `PASS_GO` with HIGH/MEDIUM/LOW `0/0/0` on dormant commit
`1084e67f3b`. The mechanical activation changes only the owner boolean,
status-derived plan assertions, reviewed identities/status assertions, this
status, the single S20+ registry cell, goal/report wording, and exact tests.
Its separate activation-diff review and commit are required before these
sentences grant live authority.

## TWRP T1 F2 retained recovery

Status: **BINDING OWNER ACTIVE - T1 CANDIDATE CONSUMED**

This section activates the separate F2-T1 exception only for
the exact operator-owned `SM-G986N/y2q/y2qksx/G986NKSS8IYC2`. It receives no
live authority from T0. The completed T0 terminal proved one recovery-only
candidate transfer, one exact-stock rollback transfer, later healthy rooted
Android, and the exact stock recovery SHA-256. Its candidate observation was
`NO_PROOF`; therefore it proves neither TWRP nor recovery ADB.
The owner must revalidate the complete fixed T0 journal and exact 2,188-byte
terminal SHA-256
`94a7edbf5607f60cb19eeb3c7f09795682ccecb26a4dc807bed2485263b9e67a`,
pin the T0 owner and 30,909-byte H0 base source, and compare the terminal's final
serial hash to the current healthy T1 preflight. It returns only a sanitized
qualification summary and never publishes the serial value.

The only T1 candidate is the 52,111,401-byte recovery-only AP at SHA-256
`3ed8498243ff09399ffd93fa3b0e90044a3cfe1709b7204dac53fe190647260f`.
Its only member is `recovery.img.lz4`, 52,100,173 bytes at SHA-256
`f4ccd3fbcd683b5597cf20b028b1230cfb0dd8f4f3c93d3db27c5314834ace7a`;
the decoded recovery is 82,694,144 bytes at SHA-256
`48406883b1f631c4dfa1b157708f2e320e70b744967024bad6cb50b08cd06cb2`.
It uses the exact IYC2 stock header, kernel, DTB, and recovery DTBO with the
pinned AstroForge V2 TWRP ramdisk and the reviewed five-entry safety delta.

The prebound rollback is the 36,608,041-byte exact-stock recovery-only AP at
SHA-256
`ac9745b642c7fbd950d988671f707e47d58f8e2092464b27a37bede2267d7157`.
No VBMeta, DTBO, boot, userdata, misc, EFS, persist, super, or other partition
member is present in either archive.

The exact profile is
`workspace/public/src/scripts/revalidation/s20plus_g986n_twrp_t1_profile_h0.py`,
12,843 bytes at SHA-256
`c495deaac141fbbbee8fa9d13501f0e593306fa40127618640615f6a498de5e1`.
The connected owner is
`workspace/public/src/scripts/revalidation/s20plus_g986n_twrp_t1_f2.py`,
161,745 bytes at SHA-256
`756289617ee4837457a5d1c0357d6a8b78d10d86f4b6822d30a86ed24a174fd0`
and activation-normalized SHA-256
`6ed9fe2ff0cf23f7ff28a2f3cc036cebc97ff48c37228fbac67d3c87cb72ee7a`.
`T1_F2_ACTIVE=true`. After the revision-5 consumed-state assertion rotation,
its focused hostile test is 60,061 bytes at SHA-256
`3f3e80a849e71244b94679207dc0f2407f852fcfa67850a7c51b01d0310487da`;
the T1 execution model and owner identity are unchanged.

Preparation requires fresh healthy exact rooted Android, a fresh stock recovery
digest, an empty Download baseline, exact host closure, no foreign guard, and a
new short-lived approval. Candidate and rollback each have at most one intent
and one caged Odin process. The candidate is globally no-replay. A completed
candidate may enter recovery only through the fixed attended key choreography.

Retention requires the same prepared serial and topology to appear once in ADB
state `recovery`, then return exact root UID, TWRP version
`3.7.1_12-AstroForge_v2`, donor incremental, ADB-only state, fresh boot ID, and
the fixed T1 marker SHA-256. The retained terminal performs no rollback, mount,
format, install, backup, restore, terminal command, or other partition action.
Visual UI is supportive observation and cannot substitute for the fixed ADB
marker proof.

The sole T1 candidate is now consumed. Its exact observer proved root UID,
TWRP version/incremental, security fields, running adbd, and the T1 marker, but
returned `sys.usb.config=mtp,adb` instead of the predeclared `adb`. The immutable
result is `NO_PROOF_T1_RETURNED_STOCK_RECOVERY_HEALTHY`: one candidate transfer,
one exact-stock rollback transfer, final healthy rooted Android, and the exact
stock recovery digest are proved. The T1 owner remains active only to validate
and re-emit that closed journal; the global claim prevents a new T1 prepare.

If that proof is absent or malformed, the candidate is not retained by proof
and may not be replayed. Before any retained terminal, the attended physical
Download path may send only the exact-stock rollback once, followed by exact
Android and stock-recovery health. A clean retained terminal closes that run
and its approval; any later stock restoration requires separately reviewed
fresh exact-stock authority. Drift or ambiguity stops. Activation required a
separate independent `PASS_GO` over the common/risk/target boundary, profile,
owner, tests, retained terminal, rollback graph, and exact identities, followed
by an independently reviewed mechanical activation-only commit. It creates no
run or standing approval; live use still requires fresh attended preparation
and its exact returned approval.

## TWRP T2 F2 corrected retained recovery

Status: **PROVED - T2 RECOVERY RETAINED, CANDIDATE CONSUMED**

This section activates F2-T2 only for the operator-owned
`SM-G986N/y2q/y2qksx/G986NKSS8IYC2`. T1 remains `NO_PROOF`; its observation is
predecessor evidence, not inherited authority or a relabeled T1 result.

The sole T2 candidate is the 52,101,161-byte recovery-only AP at SHA-256
`6d10b3154f2e899ee64305f3f3279d7d5243eb917f1fedb413b8f88d22ec88cb`.
Its only member is `recovery.img.lz4`, 52,096,466 bytes at SHA-256
`6fed66d26ff7cc75899c4471ab60eefb49bccff052de37043bced65719b65936`;
the decoded recovery is 82,694,144 bytes at SHA-256
`d46a1f72743a28acc4c820184d7318df9801ee43d425c22d092778e4b63d1f89`.
It preserves the T1 stock substrate and safety delta but carries the distinct
398-byte T2 marker SHA-256
`19a1a617fd2e97feda6362a2435e3d2bcce600fb37f983dd131e21c5ecf9c246`.
The 25,475-byte deterministic builder is SHA-256
`505f4fabc5e9684464b3c266453734db9e5f089507576df5dac00785683e635d`.
Its 11,687-byte focused test is SHA-256
`ce29e8d8f74051dcb4502835c3ebe92dec26cbfeac74cd68788ed4722d1f987c`.

The sole rollback is the already demonstrated 36,608,041-byte exact-stock
recovery-only AP SHA-256
`ac9745b642c7fbd950d988671f707e47d58f8e2092464b27a37bede2267d7157`.
Both APs contain exactly one regular `recovery.img.lz4`; neither contains
VBMeta, DTBO, boot, userdata, misc, EFS, persist, super, or another partition.

The exact profile is
`workspace/public/src/scripts/revalidation/s20plus_g986n_twrp_t2_profile_h0.py`,
12,847 bytes at SHA-256
`c02b78f2a1215a1fc2104a4634264609d2060d610bc628a068b318cb1cf55fb7`.
The connected owner is
`workspace/public/src/scripts/revalidation/s20plus_g986n_twrp_t2_f2.py`,
167,684 bytes at SHA-256
`7f5519ef76091f491165a0be5ce81733f0343318057d02f7577954db1d1a0d11`
and activation-normalized SHA-256
`67f5f1708037afb6ba8c3f2879e70195453bc36df112bb37e0a37378bebd66a7`.
`T2_F2_ACTIVE=true`. After the retained-state assertion rotation, its focused
hostile test is 64,769 bytes at SHA-256
`8657920b486039ef37ff0dcf2ec14b2bdebd64980c7ee11c8c71d1eea39f3c5c`;
the execution model and owner identity are unchanged.

Host validation must first re-run the exact active T1 source closure and the
complete fixed T1 journal. It pins the 2,144-byte T1 terminal SHA-256
`9475e2cd6f283c7390b0d4b86b5e5208f0e943b2b452439febbe1dc3ca82cd7f`,
336-byte observation SHA-256
`c2c1d123d1f26a2416252fc5da8c576efbb0bf2bd9527c2b2fcebd3529204e74`,
546-byte raw-capture receipt SHA-256
`bbd780281ffccf7991ad4a5b10c4ba063be9bc690422699b75a9b033159d024b`,
and 271-byte observer stdout SHA-256
`c2c8b4e7393153ff40e1ca3487b76d8c345e1c2816636a6f30913e9d27baf0cc`.
It strictly reparses that stdout as the T1 marker/version/security tuple with
exactly `mtp,adb`, proves its recovery boot differs from prepared and final
Android boots, and requires current serial continuity without publishing the
identifier.

Preparation still requires fresh healthy exact rooted
Android, a fresh exact-stock recovery digest, empty Download baseline, exact
host closure, no foreign guard, and a new short-lived returned approval.
Candidate and rollback each have one intent and one caged Odin process. The T2
candidate is globally no-replay. Recovery retention requires the same prepared
serial/topology in ADB state `recovery`, a fresh boot ID, root UID, exact TWRP
version/incremental, `ro.secure=0`, `ro.debuggable=1`, exactly `mtp,adb`, running
adbd, and the T2 marker SHA-256.

The first T2 approval expired before approval consumption, candidate claim,
Download intent, or transfer. Its initial `--abort-pre-candidate` invocation
proved the same prepared boot remained healthy and recovery remained exact
stock, then stopped because the original owner required a later boot after
already publishing that fixed read. The reviewed incident repair permits this
prepared-only same-boot terminal only when candidate and rollback intents are
absent, preserves zero transfer attempts and the unclaimed candidate, validates
the exact existing root/recovery receipts, and releases only that run's guard.
It neither reuses the expired approval nor performs a reboot or partition write.
Before any cleanup read or terminal publication, the repair accepts only the
exact pre-repair active closure SHA-256
`bdf8bd67962729c38152235b725ca8badca093fe1d08b229c84dd5fd2a669a57`
or the freshly rederived current reviewed closure. Any other stale/forged
closure stops while retaining the guard.
Independent incident-repair review returned `PASS_GO` with HIGH/MEDIUM/LOW
`0/0/0`; its committed exact source is required before cleanup resumes.

A retained terminal records one candidate and zero rollback transfers, releases
the shared guard, and intentionally leaves TWRP installed. It grants no UI,
mount, format, install, backup, restore, terminal, or other partition action.
Absent/malformed proof, Android arrival, transfer uncertainty, or endpoint
drift never replays or retains the candidate and may converge only on the
attended exact-stock physical rollback. A clean retained terminal closes the
run and its rollback approval; any later stock restore requires separate fresh
reviewed authority.

Activation required independent review of the common/risk/target boundary,
builder, profile, owner, tests, T1 predecessor closure, retained terminal,
rollback graph, and exact identities, followed by a mechanical activation-only
commit. Activation created no run or standing approval; the now-completed live
use still required fresh attended preparation and its exact returned approval.

The first prepared run expired and closed with zero transfer attempts under the
reviewed same-boot cleanup. The second fresh prepared run consumed the sole T2
candidate. Its caged Odin result proves one recovery-only transfer, and the
same prepared serial/topology appeared in ADB state `recovery` with a fresh boot
ID, root UID, exact TWRP version/incremental, `ro.secure=0`,
`ro.debuggable=1`, exact `mtp,adb`, running adbd, and the T2 marker. The exact
1,911-byte retained terminal SHA-256 is
`da24acd3b33c78f4ed41565858e5314bb2c3a1acaf020ac06fb83fd99ab84d05`.
It records `PROVED_T2_RECOVERY_RETAINED`, one proved candidate transfer, zero
rollback attempts, zero other partition transfers, and zero S22+/A90/other-
target commands. The guard is absent and TWRP remains installed/running.

The candidate cannot replay and the owner cannot prepare another T2 run. The
retained terminal closed its stock rollback approval; any later stock recovery
restore requires a separately reviewed fresh exact-stock authority. Retention
does not grant TWRP UI, mount, format, install, backup, restore, terminal, or
arbitrary ADB authority.

## Retained-T2 baseline for prospective native-init experiments

The [TWRP baseline profile](../S20PLUS_TWRP_BASELINE_V1.md) defines the default
preparation/terminal environment for new boot-only native-init owners adopting
its reviewed start/return predicates. It separates TWRP health from the mandatory
fixed boot rollback transfer. Existing consumed P0/P1 runs retain their original
criteria and cannot replay. The profile's independently qualified checker may
combine one exact Android-to-recovery control with the existing fixed T2 collector
under its own shared guard; successful machine observation closes that guard.
It grants no partition write, new TWRP installation, generic root or F1 authority.

## TWRP boot-identity metadata D0

Status: **BINDING - ATTENDED TWRP BOOT-IDENTITY D0 ACTIVE**

This section activates one attended read-only D0 for the exact retained
T2 recovery on the operator-owned
`SM-G986N/y2q/y2qksx/G986NKSS8IYC2`. It does not extend the consumed T2 F2
owner or inherit any T2 command, transfer, UI, terminal, mount, format,
install, backup, restore, or block-write authority.

The active implementation is
`workspace/public/src/scripts/revalidation/s20plus_g986n_twrp_boot_identity_d0.py`,
29,863 bytes at SHA-256
`a71db531a25778b2dbd38c0b05b897dac33a7cc2f7eef51ba59edd899f9ecec6`.
Its activation-normalized SHA-256 is
`abd40c644e5bbbac8da743bee8e94e427730dca252bfadcbf39f6beb71b7bdfb`,
and `ATTENDED_TWRP_BOOT_IDENTITY_D0_ACTIVE=true`. Its 21,208-byte focused
test is SHA-256
`5f895be987466257a88c59cec980a329aa1027e90b1ba018325b98fe2b6aad1d`.
The only CLI modes are host-only `--render-plan` and one attended
`--connected` entrypoint. A fresh direct operator request authorizes exactly
one invocation; it is not standing or background authority.

Before each first connected command, the runner must revalidate the exact
active T2 owner and its complete retained run: all 43 journal nodes, the
1,911-byte terminal SHA-256
`da24acd3b33c78f4ed41565858e5314bb2c3a1acaf020ac06fb83fd99ab84d05`,
`PROVED_T2_RECOVERY_RETAINED`, the consumed no-replay T2 candidate, current T2
host closure, and an absent shared S20+ action guard. The terminal's hashed
serial/topology select only the same live ADB row in state `recovery`; another
`model:SM_G986N` row is ambiguity. Foreign attached rows receive zero
commands. Raw serial, devpath, boot ID, and complete inventory bytes are never
persisted.

One invocation has exactly two global inventories and five
selected-target commands: initial inventory; selected `get-devpath`; the exact
T2 identity script; one fixed boot-metadata script; the same T2 identity
script; selected `get-devpath`; and final inventory. Both inventories,
devpaths, selected serial, topology, and current recovery identity must remain
stable. The T2 script must prove root UID 0, exact TWRP version/incremental,
`ro.secure=0`, `ro.debuggable=1`, `mtp,adb`, running adbd, the T2 marker, and
one current boot. No `su` is invoked.

The fixed 1,916-byte metadata script SHA-256 is
`1335eeee973bf4a77802c54b0eaff38a15122efe58ff7be0bded6f0557abe09d`.
It accepts no caller input and resolves only
`/dev/block/bootdevice/by-name/boot`. It requires a symlink resolving below
`/dev/block/` to a block inode, takes major/minor from that inode, then reads
only `uevent`, `dev`, `partition`, and `size` below the derived exact
`/sys/dev/block/<major>:<minor>` node. It emits only `MAJOR`, `MINOR`,
`DEVNAME`, `DEVTYPE`, `PARTNAME`, `PARTN`, direct path, partition number,
sector count, calculated size, and three fixed zero/open-type facts; it never
emits `PARTUUID`. Cross-checks require identical inode/sysfs rdev, direct
basename equal to `DEVNAME`, `DEVTYPE=partition`, `PARTNAME=boot`, equal
partition numbers, exactly 131,072 512-byte sectors, and exactly 67,108,864
bytes.

The remote script may test the fixed inode type and read its metadata, but it
must not open the block device, read a partition byte, enumerate another
partition, invoke `blockdev`, hash block bytes, stage a file, write, mount,
reboot, enter another mode, invoke Odin, or transfer a payload. Therefore
block-device opens, partition-content bytes, writes, reboots, mode transitions, Odin invocations, and transfers are all zero.
The result is one no-clobber private JSON under
`workspace/private/runs/s20plus-g986n-twrp-boot-identity-d0/`, containing only
hashed private identity plus the bounded non-secret boot metadata and exact
command/effect counters. Failure is terminal for that invocation and has no
internal retry.

One attended invocation completed on 2026-09-01 with private 2,812-byte result
SHA-256
`46ffd0388fdcf23b46608f1557d9523e9b338316537bc19c45015877eba5f6b7` and
verdict `PROVED_S20PLUS_G986N_TWRP_BOOT_IDENTITY_METADATA`. It proved the
fixed boot link resolved to direct node `/dev/block/sda23`, with block-inode
and sysfs rdev `259:7`, `DEVNAME=sda23`, `DEVTYPE=partition`,
`PARTNAME=boot`, partition number 23, 131,072 sectors, and 67,108,864 bytes.
The receipt records seven host commands, zero commands to every other target,
zero block opens or partition-content bytes, and zero writes, staging,
reboots, mode transitions, Odin invocations, or transfers. It explicitly
records F1 and direct block write as unauthorized. Completion expired that
request and creates no standing identity lease.
Independent host-only review of the exact receipt and documentation returned
`PASS_GO` with HIGH/MEDIUM/LOW `0/0/0`.

Independent review of this section, runner, scripts, parsers, current T2
predecessor, hostile tests, private schema, and higher-precedence boundaries
returned `PASS_GO` with HIGH/MEDIUM/LOW `0/0/0`. The exact T2 ramdisk command
and boot-flag delta re-review also returned `0/0/0`. Mechanical activation
changed only the reviewed boolean, activation-state test assertions, and this
status/full-hash wording; the normalized identity and command surface are
unchanged. Independent review of that exact activation delta returned
`PASS_GO` with HIGH/MEDIUM/LOW `0/0/0`. This retires only the
activation gate that blocked the hazard of treating retained T2 root ADB as
generic partition authority within this fixed metadata-only D0. Any
runner/script/parser/schema/T2/target/build/recovery/block-map or policy drift
triggers re-review. Each invocation still requires a fresh direct operator
request and attendance; disconnect, reboot, identity drift, guard conflict,
or invocation completion expires that request.

A successful result proves only that one observed current direct node maps to
`PARTNAME=boot` with the recorded rdev, partition number, and size. It is not a
write pin or standing lease. It expires for future use on any target, build,
recovery boot, TWRP, topology, block map, runner, script, parser, or policy
drift and must return to H0 design/review before an identical-resident write
qualification. It grants no F1/F2, direct block write, candidate, rollback,
reboot, Odin, partition transfer, or replay authority.

## TWRP identical-resident boot-write qualification Q0

Status: **DEFINED - H0 ONLY - NOT ACTIVE**

This section records a proposed, separately gated F1 qualification for the
exact retained S20+ T2 recovery. It does not activate a run, command, block
open, content read, stage, write, fsync, readback, reboot, approval, or
recovery action. The active metadata D0 above remains read-only and grants none
of this proposed authority.

The H0 backend source is
`workspace/public/src/native-init/s20plus_twrp_identical_resident_write_q0.c`.
The H0 builder is
`workspace/public/src/scripts/revalidation/build_s20plus_g986n_twrp_identical_resident_write_q0_h0.py`.
The source is 25,151 bytes at SHA-256
`ba79e36822487fdec23909c653bb05540bdced8678fea2a20dba972096378e06`;
the builder is 16,846 bytes at SHA-256
`57edd59c660faef1a3c39b5fcf6e9eebb1f21d273bb39ac5e63edcf3f9b5949a`;
and its 9,923-byte focused test is SHA-256
`3e33f3bc0f91c12d2e1162ef1f9ef759dd730a7733da194fea6af8b4a2839086`.
The private reproducible static executable is 597,720 bytes at SHA-256
`16271fee5c31ddb34e426b29ae5032e0fe366623eb3114862aac1ea1cc1022b5`,
and its 7,517-byte H0 manifest is SHA-256
`e9b587c558c15cf1367e271f6b05561a40131a680bf5ee299d6e6c75a2ce9d86`.
The dormant render-only owner is
`workspace/public/src/scripts/revalidation/s20plus_g986n_twrp_identical_resident_q0_owner_h0.py`,
25,040 bytes at SHA-256
`8ac859a91deee1b565896c6e6e16924a5698cbb89e80074de25556091e6054ae`;
its 13,587-byte focused test is SHA-256
`824609f8dc4f679ddd06653fe693bbe103ec85c441efb0f2eebb383c264280b7`.
The host-only evidence model is
`workspace/public/src/scripts/revalidation/s20plus_g986n_twrp_identical_resident_q0_evidence_h0.py`,
21,084 bytes at SHA-256
`6ef0ba273c164e4bd4bb3d8aae3c8c2c98d0d72dbbf5279fee8fd00e47321a89`;
its 18,326-byte focused test is SHA-256
`06d724573c0b11697f4ba52d5dfcf0ce4b5c679a771fcda53f3098df0e0b4d06`.
They construct one static AArch64 executable with no caller argument. Its only
stage is fixed tmpfs directory
`/tmp/s20plus-g986n-identical-resident-q0`, containing exactly the executable
and exact 67,108,864-byte resident Magisk boot image at SHA-256
`d67d0af219d40d29f9e4d34da873e7aa33577d56fab68e2beccfe707418f7efc`.
The only target literal is direct node `/dev/block/sda23`.

The proposed backend must reach its sole `pwrite` call site only after it has
opened and pinned that exact staged source, proved the source SHA-256, opened a
fresh O_DIRECT preimage fd, and rederived block inode rdev `259:7`, sysfs
`DEVNAME=sda23`, `DEVTYPE=partition`, `PARTNAME=boot`, partition number 23,
131,072 sectors, and 67,108,864 bytes from the opened target. The complete
preimage must equal the same resident SHA-256. It then opens one O_WRONLY fd,
repeats the complete opened-fd and sysfs guard, writes only the same full
resident image through that fd, calls `fsync`, and reopens a fresh O_DIRECT fd
whose identity is independently guarded before a complete exact-SHA readback.
It blocks host-disconnect signals before the effect and never reboots.

Identical content does not make an interrupted UFS write safe. Before any
future effect, a durable no-replay owner must publish intent, bind the current
T2 boot and D0 geometry, prove an empty exclusive stage, retain the exact
resident boot and demonstrated boot-only Download/Odin recovery artifact, and
obtain one fresh attended approval. Once write intent exists, the attempt is
consumed even if stdout, ADB, fsync, or readback is absent. No backend or
candidate replay is permitted. Pre-write rejection may close with zero writes;
post-intent uncertainty must remain in Recovery and use only a separately
reviewed exact recovery branch.

A future proved write/readback must still use an attended physical no-hook
System boot, prove the exact resident Android/Magisk health on a fresh boot,
and return by attended physical direct-to-Recovery keys before it can publish a
qualification terminal. TWRP's System-reboot hook and every `misc` write are
forbidden. Recovery, vendor_boot, DTBO, vbmeta*, userdata, EFS, RPMB, modem,
bootloader, and every non-boot partition remain outside the lane.

Activation is blocked until the exact backend, builder, artifact, manifest,
strict result parser, durable journal/owner, stage cleanup, physical
choreography, exact-stock recovery branch, hostile cut tests, this section,
and higher-precedence boundaries receive independent `PASS_GO`, followed by a
mechanical activation commit. Any source, toolchain, artifact, resident image,
D0 receipt, T2 recovery, target/build, block map, command, parser, journal,
recovery, or policy drift requires re-review. H0 build success alone is never
live authority.

Independent hostile review of the exact H0 backend, builder, artifact,
manifest, render-only owner, tests, this inactive section, report, D0/T2
predecessors, and higher-precedence boundaries returned `PASS_GO` with
HIGH/MEDIUM/LOW `0/0/0`. A delta review of the builder's fail-closed `nm`
audit correction returned the same result. A strict host-only backend parser
and canonical intent-through-backend-result journal-prefix validator are also
implemented and independently reviewed. Their initial hostile review found two
MEDIUM and two LOW issues; canonical typed comparison, prepared/write boot
continuity, and the stale owner description were corrected, and the remaining
`write-fsync` claim was withdrawn after the exact source-drift path was shown.
Final re-review returned `PASS_GO` with HIGH/MEDIUM/LOW `0/0/0`.
All of these findings qualify only H0 bytes. Durable no-replace journal publication,
the full physical/recovery continuation, stage/cleanup runner, physical
choreography, recovery owner, fresh preparation, approval, and activation
remain blockers.

The later P0 Odin-owner amendment changes this target-contract identity. The
render-only TWRP owner intentionally retains its predecessor contract pin and
therefore now fails closed; its historical `PASS_GO` is expired for current
bytes and grants no preparation or connected authority. Two current expiry
regressions pass while ten old exact-closure cases remain explicitly preserved
as historical skips.

## Boot recovery-canary B0 F1

Status: **BINDING - ATTENDED BOOT-ONLY F1 ACTIVE AFTER REVIEWED COMMIT**

This section activates only the exact attended B0 owner at
`workspace/public/src/scripts/revalidation/s20plus_g986n_boot_recovery_canary_b0_f1.py`
for the operator-owned `SM-G986N` / `y2q` / `y2qksx` /
`G986NKSS8IYC2` target. It does not activate the separate F2 owner above or the
donor-ramdisk T1 image. Within B0, recovery-partition reads, writes, and
transfers remain forbidden and fixed at zero; the independently bound F2
exception does not transfer authority into B0.

The candidate is the `36,198,441`-byte AP with SHA-256
`a8ed52d314e3b0cf5820e99ecd55e97cacdbc8a943d2181886d52d42a1c177fa`.
Its only TAR member is canonical `boot.img.lz4`; its decoded 64-MiB boot image
has SHA-256
`b42ba829a4a45728951f688b7b4ef07140686ce07f111a751bba948d1d934b4c`.
It carries the fixed recovery-canary ramdisk in `boot`, disables automatic
`/system/bin/recovery` service start, and retains only the reviewed PID1,
ueventd, root-ADB transport, and marker observation surface.

The mandatory rollback is the known resident Magisk boot AP, `25,835,561`
bytes with SHA-256
`1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2`.
Its only member is canonical `boot.img.lz4`; its decoded 64-MiB resident boot
has SHA-256
`d67d0af219d40d29f9e4d34da873e7aa33577d56fab68e2beccfe707418f7efc`.
No stock AP, builder, manifest, candidate, or prose report is a runtime
dependency after candidate intent except where the branch has not yet
consumed that input. Health-only finalization requires only the exact owner,
inventory/parser, raw-capture helper, and ADB. Rollback requires only those
execution sources, fixed tools, and the exact resident rollback AP.

One current direct attended operator request authorizes one `--prepare` under
this section. Preparation inventories every global ADB row and starts only when
exactly one row matches the healthy resident `SM_G986N` / `y2q` / `y2qksx`
target. Foreign ADB rows are permitted, receive zero selected-target commands,
and do not make the exact S20+ ambiguous. A second matching model row, missing
or conflicting target metadata, unauthorized/offline target state, or selected
serial drift stops. Every non-inventory ADB command uses the selected serial's
exact `-s` selector. The root-health capture binds the boot ID inside the same
fixed `su -c` raw output and repeats the complete sanitized inventory before
acceptance. Preparation records an empty Download baseline, durably records one
no-replay `adb reboot download` intent, binds the exact resulting Download
profile/topology/character endpoint, and then emits an approval token beginning
`S20PLUS-G986N-BOOT-RECOVERY-CANARY-B0-F1-APPROVE:`. The token expires after
15 minutes and binds the exact run, target/current source boot, candidate,
rollback, tools, source closure, and Download endpoint. Preparation itself
does not authorize candidate transfer. Only the exact token copied back by the
attended operator authorizes that run's one `--execute`.

While the selected S20+ is in Download, the candidate ADB baseline need not be
globally empty. It durably records the bounded sanitized foreign inventory but
requires both the prepared serial and every `model:SM_G986N` row to be absent;
it reports zero other-target commands. Candidate and recovery observation
likewise ignores foreign rows for target-count purposes, selects only the
prepared serial plus exact target metadata, and rechecks the complete inventory
around each selected-target transaction. A foreign row is never probed to
resolve S20+ identity.

Candidate and rollback each have one attempt. A global exact-candidate claim
is consumed before candidate intent; any complete or prefix-partial claim
prevents candidate replay while retaining recovery for the guard-owning run.
Every effect intent is durably complete before its backend and every journal,
guard, and global-claim final name is published with file fsync, atomic
no-replace `O_TMPFILE` plus `linkat(AT_EMPTY_PATH)`, and directory fsync.
Unknown or missing transfer results never authorize candidate replay.
Rollback intent likewise makes the rollback one-shot; after it, only bounded
observation and healthy resident finalization remain.

Every Odin invocation uses the exact pinned binary and a fixed environment
containing only `LANG=C`, `LC_ALL=C`, and `PATH=/usr/bin:/bin`. Candidate,
rollback, and payload-free return execute inside an intent-bound cgroup. A cut,
timeout, or output fault must kill that cgroup, prove it empty, remove it, and
publish quiescence before any device observation, later transfer, or terminal
health. Read-only `odin4 -l` uses a stable transient cgroup and the pinned
static BusyBox ten-second watchdog; a prior owner-death cage must become empty
and be removed before a new listing. Host reboot may prove an old intent-bound
cgroup absent, but does not authorize replay.

Candidate observation requires a new boot. Exact root ADB plus the fixed
marker/PID1/ueventd/service evidence may classify the B0 claim `PROVED` or
`REFUTED`; malformed or incomplete evidence remains `NO_PROOF`. An uncertain
transfer whose prepared Download endpoint never departed is
`download-unquiesced` and cannot authorize rollback on that endpoint. Regardless
of claim verdict, candidate intent makes resident rollback mandatory.

If automatic exact-target rollback entry cannot be proved, physical fallback
is a separate attended arm and confirmation. The arm binds either an exact
already-present qualified Download endpoint or a fresh empty baseline, expires
after 15 minutes, and emits one exact confirmation token. Confirmation is
durably consumed before use. The observer has one bounded attempt and, after a
reporting cut, at most one current read; absence, ambiguity, identity failure,
or expiry publishes a durable miss and permits no further observation or
transfer. A bound arrival permits only the fixed resident rollback.
The separately operator-approved [P1 one-run recovery exception](../S20PLUS_P1_ONE_RUN_RECOVERY_EXCEPTION_2026-09-08.md) completed its sole rollback and is closed; the original miss remains unchanged.

Terminal `PROVED_B0_RETURNED_RESIDENT_HEALTHY` requires completed candidate
transfer attribution, `PROVED` B0 evidence on a distinct boot, completed
resident rollback transfer, and exact rooted resident health on another fresh
boot. `REFUTED` requires completed candidate attribution; otherwise the
experiment remains `NO_PROOF`. Healthy resident return and exact rollback
transfer provenance remain separate fields. The shared S20+ guard is released
only after the terminal record is durable. S22+, A90, and every other target
receive zero commands.

The dormant H0-qualified owner was `218,089` bytes at SHA-256
`4457bb0179586fcb8edaa88e895aae17ca951ae44ed8ddb0d0c0a592de86a6b7`,
with normalized SHA-256
`7d4299e8a4fc503eee8d41ae0cf051b4f922b72c5550443e2d8cdba3cf2622b5`.
Independent dormant review returned `PASS_GO_H0`, HIGH/MEDIUM/LOW `0/0/0`,
after 48/48 focused tests and host closure
`3623bdb9b4c3d907355808e4653d46dbd6012821ca023ea2240dd0ee4c29501e`.

The first active singleton-inventory owner was `218,203` bytes at SHA-256
`80d961e06c03f4d092efb65ba92f142ec1061227bab55d19068b1b623a69a8ad`,
with reviewed normalized SHA-256
`cdd34821dbc2b555ccb9ce8f14dbeb6dd0ff2baa9af50deb46708684c9167788`.
Its focused test was `48,102` bytes at SHA-256
`872895bfd12277dc35c05c34fa5b2d0105e84df2e640bde1bf52f3a01b14a588`.
That activation received independent `PASS_GO` with HIGH/MEDIUM/LOW `0/0/0`
and was committed as `0ae1c30792`.

The multi-ADB v2 owner was `222,832` bytes at SHA-256
`0246014e50b1ff509568ee019f36680694e3a87644ccca8c340767b3dd75445d`,
with reviewed normalized SHA-256
`e2d612fc14549d0b0838ba66473b203126342362480636f3599fd9ea1548ed40`.
Its 54-test file was
`58,443` bytes at SHA-256
`8a7425b8d63582cda62e55a82c7e2b300990af0fe5809e7e24c5f33f33fb3741`;
the host closure was
`4a28081b9829a8908c079aa110b9e95be20427873367808cd50e81da418502a8`.
Those exact bytes, this contract delta, the goal delta, and the v2 review report
received independent `PASS_GO` with HIGH/MEDIUM/LOW `0/0/0` and became
effective only when their complete diff was committed together. They were
committed as `60f3f9f11a`. That revision created no standing unattended
authority. Every new run still requires fresh prepare, its exact emitted
approval, and attendance.

These identities are historical. The recovery-parser repair recorded below
superseded them in `cf8bc38a98`, and the owner that runs today is the
`224,559`-byte one named there. This paragraph was left in the present tense
across that supersession and read, wrongly, as the current identity of an armed
F1; it is corrected here without re-pinning anything, because the reviewed
current identities were already recorded below.

The first v2 run consumed its exact approval and completed one attributed
candidate transfer. Candidate observation returned `NO_PROOF` with no ADB or
Download arrival, so mandatory resident rollback remains open and candidate
replay remains forbidden. Its first physical-rollback arm stopped before any
device command because the B0 validator referenced an `argv0_name` attribute
that the pinned raw-capture loader validates in its durable JSON receipt but
does not expose on `RawCaptureHandle`.

The recovery-parser owner keeps `VERSION` v2 so it can consume the
existing journal. It reads the same direct canonical raw-capture receipt,
binds every handle-exposed field back to that validated handle, and derives
`argv0_name` from the receipt bytes whose exact size and SHA-256 are already in
the transfer result. It never accepts a caller value. Its predecessor set
contains only normalized SHA-256
`e2d612fc14549d0b0838ba66473b203126342362480636f3599fd9ea1548ed40`
and accepts that identity only for `rollback` or `health` after a durable
candidate intent; the `candidate` phase and a pre-candidate run reject it.
The existing global candidate claim must still bind the same run, so this
compatibility path cannot replay or open another candidate.

The repaired owner is `224,559` bytes at SHA-256
`82ec4cee48c3a39aa8dc4de6136e8fda3fbefe88d4821a71bdb0df55d2a17c2a`,
with normalized SHA-256
`52f2df6aa1864a956cd4d0e43a3906ffbb613116577d7735788630a43323ea06`.
Its 56-test file is `60,003` bytes at SHA-256
`e7f4add57131bdfe7ba3b2285aa02283ff2110d1e1abb9d507e35acf7cceee7b`;
the host closure is
`aa17bf9d145f4909158b9132a58e81680f94e6007777aa601630bc8104f0812a`.
Those exact bytes, this contract delta, the goal delta, and the incident report
received independent `PASS_GO` with HIGH/MEDIUM/LOW `0/0/0` and become recovery
authority only when their complete diff is committed together. They authorize
only journal-derived recovery and future fresh runs under the unchanged exact
approval gate, never candidate replay.

The repaired closure was committed as `cf8bc38a98`. The attended operator then
returned the exact physical confirmation emitted by the arm. The owner bound
the exact S20+ Download arrival, completed one resident rollback transfer, and
proved fresh exact rooted resident health. The durable terminal is
`NO_PROOF_B0_RETURNED_RESIDENT_HEALTHY`: candidate and rollback attempts are
1/1, candidate experiment pass is false, rollback transfer completion is true,
all recovery-partition access counts and other-target commands are zero, the
shared guard is released, and the global candidate claim remains consumed.
Neither candidate nor rollback may replay.

## P0 PID1 ACM Odin boot-only F1

Status: **DEFINED - H0 ONLY - NOT ACTIVE**

This section defines the smallest ordinary F1 successor for direct native PID1
first light. It applies only to the operator-owned
`SM-G986N/y2q/y2qksx/G986NKSS8IYC2`; it receives no live authority from B0,
T0/T1/T2, root, retained TWRP, the boot-metadata D0, or Q0. The exact owner is
`workspace/public/src/scripts/revalidation/s20plus_g986n_p0_pid1_odin_f1.py`.
Its reviewed activation pair is dormant 222,968 bytes at SHA-256
`9d97a5a4f80cd7a12f7ee9a0d7829d2590780821f7b4b5535330a3f7cf806018`
and active 222,967 bytes at SHA-256
`82657b47822a85a1a3961bbc362f99f4e9bce9d62dcb49316de9d7a9df218cfd`,
with activation-normalized SHA-256
`03a214c68f0f2725021796ee27155378afc81dcbe381a8a8aadcaab5fbca831e`.
The observer pair is dormant 16,479 bytes at SHA-256
`98406b1cb968943f0e9cf62cd698123ecd9aa7aa3b84660838b0ff2c89ad34ab`
and active 16,478 bytes at SHA-256
`d9304b7b6de1d366d7aea78bc44b785a1149b9d9096ad85c21be7d2d1a1d1ce3`,
with normalized SHA-256
`214e0296c5918d9f8e8512b1617a8f7cc059db739624688382a12ccf14d8e4b1`.
The owner and observer booleans must match the authoritative status. In the
dormant state, connected modes stop before ADB, USB inventory, Odin, reboot,
or any target command and only host validation or plan rendering is available.
The active state additionally requires all three current private activation
records before any connected entrypoint can pass its first gate. The
146,304-byte focused test SHA-256 is
`98c2d7a6331911d0a57b22f5ef809b472f0632f55a069e38b3fccf588778dd02`.

The owner exact-loads the currently reviewed B0 recovery owner, 224,559 bytes
at SHA-256
`82ec4cee48c3a39aa8dc4de6136e8fda3fbefe88d4821a71bdb0df55d2a17c2a`,
in a private module instance. Its inventory, raw-capture, boot-verifier, and
transport dependencies are also exact-loaded into private module instances.
It does not import or modify the ordinary B0 module or dependencies, B0 run
root, B0 global candidate claim, or any closed B0 journal. The private
instance retains B0's exact target/root-health preflight, causal
Android-to-Download transition, Odin/process-cage/raw-capture implementation,
intent-before-effect journal, physical Download fallback, mandatory resident
rollback, final rooted-Android health, and no-replay validators. The profile
changes only its private run and claim roots, exact candidate data, P0 manifest
validator, ACM observer join, approval/physical-confirmation prefixes, raw ACM
evidence nodes, an empty recovery-predecessor set, and P0 terminal spelling.
The exact profile value/function maps are shared by installation and runtime
assertion so an undocumented delta stops. Any engine, profile,
function-identity, source, artifact, observer, registry, or activation drift
stops.

The authoritative P0 no-replay record is the existing Process-v2 append-only
global registry under `workspace/private/consumed-candidate-registry-v1`, not
the recreatable local B0-compatible recovery projection. Its 53,811-byte source
SHA-256 is
`0a112d7dd2633d3465137cdb67ed4539949a3c0c0ec90b178a3ec293735dbdc4`;
its immutable 21,276-byte activation SHA-256 is
`aa50c211ee86d4b1534399c6d9fd82d4de3550856724e5788d693b012bce471b`.
Prepare fails closed before target contact when that authority is missing,
indirect, corrupt, or already contains the physical-target/candidate identity.
An intent precedes the append-only global claim. A cut after that append may
reconstruct only its exact same-run local recovery projection; it never appends
a second claim or authorizes a candidate replay. Registry failure before the
existing P0 claim intent remains a stop. If registry chain readability is lost
after that durable intent or its local claim receipt, the exact guarded run may
publish only a consumed-uncertain recovery receipt, reconstruct its local
rollback projection, and continue journal-derived rollback/health; it may not
invoke the candidate or wait for registry repair. The sole append-only release
requires the reopened raw candidate result to derive exact
`odin_local_parse_failure`, with no device session and no partition transfer.
Release intent precedes the registry release. Only afterward may the owner
remove the verified same-run local projection; that run remains non-replayable.
The normal global-claim receipt and consumed-uncertain receipt are mutually
exclusive; simultaneous, duplicate, or contradictory state is malformed and
stops before any backend.

Every connected prepare, execute, resume, physical-rollback, final-health, and
pre-candidate-abort entrypoint first acquires the fixed Process-v2 nonblocking
`target-session.lock` lease and holds its open descriptor through that
invocation. Every nested call revalidates an internally issued opaque lease,
that descriptor, the direct lock path/inode/mode/link count, and fixed payload.
The sentinel, ContextVar, lease/mutation types, and issuers remain
closure-private; a caller-created boolean, token, context, dictionary, or
module global grants nothing. The private engine graph's direct command, ADB,
USB, Odin, transfer, recovery, raw-stream and journal publication,
registry-mutation, cgroup-control, shared-guard read/write, evidence, and
observer-live calls additionally
require P0 activation and the leased dispatcher. Registry append/head writes
also require the exact closure-private claim-or-release grant. Direct
calls therefore gain no target contact or mutation while dormant and cannot
bypass the lease after activation.

The global candidate-presence check receives no mutation grant. The exact
pinned activation bytes prove the P0 AP is absent from the legacy set, and the
registry's existing shared-reader `active_claim` query checks only the fixed P0
candidate key. Head staging, an unmatched tail, or any registry inconsistency
fails closed without writer recovery. `_writer`, `_append`,
`_write_no_replace`, and `_write_head` remain reachable only through an exact
`claim` or `release` grant.

The only candidate AP is 25,733,161 bytes at SHA-256
`58479a25ae2550366d38be4fae6727eafaadcdb98567de4a00c3a1cf5c0015db`.
It contains exactly one regular `boot.img.lz4`, 25,722,068 bytes at SHA-256
`c02c1ce1c963942d96de500d6caa89118424c36d211ab9aa788a85db0859c2ee`;
the decoded 67,108,864-byte boot image SHA-256 is
`5c967babf96b8b625c4afe3edbbd473cf55042e252dacf57def8c3809fc697ff`.
Its 3,584-byte freestanding `/init` executes raw `getpid` as its first syscall,
parks unless the return is exactly one, mounts only volatile kernel
filesystems, creates one ACM function, and emits only the exact 52-byte banner
whose SHA-256 is
`6441acc62e89d8a92a54626e4635ff5ec26a51ad23f3a14dccdf7fb247913509`.
It has no reboot, block-device, persistent-mount, storage-function, network,
module, Android, Magisk, exec, or clone path.

The fixed rollback is the already demonstrated resident-Magisk boot AP,
25,835,561 bytes at SHA-256
`1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2`.
Its sole `boot.img.lz4` and decoded boot identities remain exactly those bound
by B0. Candidate intent makes this rollback mandatory regardless of proof,
timeout, malformed observation, or host reporting loss. Candidate and rollback
each have one attempt and never replay. Recovery, vendor_boot, DTBO, vbmeta*,
userdata, EFS, persist, super, misc, and every other partition remain outside
the lane.

Before allocating a cgroup for a candidate, rollback, payload-free return, or
Odin no-payload listing, the owner publishes a typed P0 cage-prepare intent.
Each bounded generation includes the exact effect binding, run, host boot,
parent identity, direct derived path, allocated cage identity, and bound
receipt before its effect intent. If a cut leaves a prepare record without an
effect intent, leased recovery verifies and removes only that empty exact cage,
publishes no-backend-replay reconciliation, and may allocate a later host-only
generation. It never reuses or overwrites the old generation. The listing lane
also journals exact `odin4 -l` no-payload intent, raw result, descendant
quiescence, and removal. A populated transfer cage, replaced/foreign path,
generation gap, or ambiguous lineage stops. P0-aware replacements for the
inherited B0 cage-binding and quiescence validators accept only the exact
generation-bound P0 candidate, rollback, or abort-return identity and preserve
the standard B0 quiescence schema. Reconciled generations remain cross-bound
to the exact effect, and exactly one generation may own that effect.

Immediately before the global candidate claim, the owner revalidates the exact
prepared Download session, maps its bound USBFS bus/device to one sysfs USB
node, proves that node's `usb:<node>` hash equals the prepared topology, and
publishes a private no-clobber P0-identity-absent baseline. It then completes
and journals non-effect candidate preflight: exact Odin/AP/shell pins,
boot-only membership, endpoint identity, and one empty bound process cage.
Only afterward may it publish global-claim intent and append the claim. On every pre-claim
cut continuation it freshly repeats the Download session, USBFS-to-sysfs
mapping, topology, and P0-identity-absence reads before the global claim. The
raw node name is not persisted. Only after that durable baseline may the global
P0 candidate claim and candidate intent exist. A cut after preflight but before
claim reconciles the host-only cage and permits only pre-candidate abort; it
does not reuse the approval. A cut after claim but before candidate intent is
consumed-uncertain and can synthesize only no-backend candidate state followed
by mandatory recovery.

After a possible candidate transfer, the observer accepts only one
`04e8:6861` endpoint on the prepared physical topology with manufacturer
`Samsung`, product `S20Plus-P0-PID1`, no serial descriptor, one `cdc_acm`
interface zero, a dynamically discovered `ttyACM<n>` character node, and the
exact banner. It opens that node no-follow/exclusive, binds its rdev before and
after the read, and repeats USB identity after the read. The actual 52 bytes
are published first as one atomic no-clobber mode-`0400` private raw file. The
structured observation binds and reopens that file's size/SHA plus the hashed
endpoint identity and descriptor rdev. Only this exact raw-derived receipt may
set `pid1_exact=true` and `claim_verdict=PROVED`; every inherited B0 environment
is restricted to `NO_PROOF`. Absence,
pending enumeration, ambiguity, conflicting identity, foreign topology,
banner mismatch, or timeout is `NO_PROOF`; none permits replay. A positive
banner still does not close F1 until one resident rollback transfer and fresh
exact rooted-Android health both pass.

The expected live sequence is one fresh healthy rooted-Android prepare, one
causal Download arrival, one short-lived approval beginning
`S20PLUS-G986N-P0-PID1-ODIN-F1-APPROVE:`, one candidate attempt, one bounded
ACM observation, attended physical Download fallback, one resident rollback,
and final health. The operator confirmation prefix is
`S20PLUS-G986N-P0-PHYSICAL-ROLLBACK-CONFIRM:`. Foreign ADB rows may remain but
receive zero commands; a second matching S20+ row or identity drift stops.

One retained P0 run consumed that physical confirmation and then stopped
before rollback intent because its qualified Download endpoint re-enumerated
from one USBFS address to another while remaining on the same allowlisted
physical topology. The run has zero rollback attempts; its candidate remains
consumed and `NO_PROOF`. The incident-only continuation permits no candidate,
reboot, generic endpoint, or artifact choice. It may bind exactly one current
sole Download endpoint only when the prior and current records have the same
USB bus, exact physical-topology digest, exact `04e8:685d` Samsung/SM8250
profile, and absent serial while the USBFS path/hash changed. It durably arms
that exact endpoint and emits a fresh confirmation beginning
`S20PLUS-G986N-P0-PHYSICAL-ROLLBACK-REENUM-CONFIRM:`. Only that copied-back
token may publish one rebind confirmation/arrival chain and enter the existing
fixed resident-Magisk rollback function. The rebound arrival validates and
stores the current complete endpoint but compares it to the arm with the same
reviewed session predicate used by transfer preflight: only volatile USBFS
`st_ctime_ns` may differ; path/hash, identity prefix, topology, and USB profile
must remain equal. Any other topology/profile/bus/endpoint drift, second
rebind, expiry before durable rebind confirmation, malformed journal, or
existing rollback intent stops. A reporting cut after timely durable
confirmation may resume only the same exact endpoint/rollback chain after
expiry; it neither repeats confirmation nor grants another observation or
effect. Once rebind confirmation is durable, any absent, ambiguous, malformed,
foreign, or changed Download identity before rollback intent durably publishes
one rebind-miss receipt and forbids another attempt. Rollback replay remains
forbidden. While the authoritative status is dormant, this continuation has
no device authority and no prior live-activation receipt can grant it. In the
active state, only fresh records matching this exact closure can do so.

The retained incident run subsequently resumed that durable confirmation once.
Its fixed resident-Magisk `boot` rollback completed with proved process
quiescence and healthy resident Android. The terminal is
`NO_PROOF_P0_RETURNED_RESIDENT_HEALTHY`: candidate/rollback attempts are 1/1,
both replays are false, recovery-partition read/write/transfer counts and
other-target commands are zero, and the shared guard is absent. This closes
the run without proving or disproving native PID1. Its activation records were
retired after terminal publication; the consumed candidate grants no further
P0 action.

At the V3 H0 review snapshot, the distinct successor was H0-only and did not
reuse V2. Journal reconstruction proved the V2 `ProcessCageError` was caused by
host ordering:
the post-claim endpoint census reconciled the candidate cage before
`candidate-intent.json` existed, so the transfer path later referenced an
already-removed cage. The corrected owner performs that census first and then
allocates a second journaled candidate cage generation for the eventual
intent/backend. The global no-replay claim still precedes candidate intent,
and candidate intent still precedes every possible Odin effect.

V3 retains the exact 52-byte direct-PID1 ACM contract with first syscall
`getpid == 1` and no persistent/block/reboot path. Its one-member boot AP is
25,733,161 bytes at SHA-256
`90a25e4a946e24a469380735aff5cdf250d2b107696353839a9030870e72b67b`;
the member SHA-256 is
`17cf78f5ceef3ef1a69bc829190fb2e99ff47a692702faf4a82239e8aa9fefae`,
and decoded boot SHA-256 is
`dd4f1d0347983ac35f7d2692ff6fc4ad89ccc1a895b948bf7c330c736f6af073`.
The fixed resident-Magisk rollback is unchanged.

The registry's activation identity now accepts only a synchronized `st_dev`
renumber of both writer/session locks while inode, size, mode, link count,
fixed payloads, namespace, and the complete append-only chain remain exact.
Asymmetric device drift or any stable-field change remains a hard stop. The
H0-reviewed unit passes 74/74 focused owner, 9/9 registry, and 179/179 wider tests
with ten historical TWRP skips; host closure is
`8473934c17a84a4aa827c13145ab56db692d01a0d76090780cdcaad9bc874797`.
These H0 facts alone grant no live authority. The authoritative status and
private activation records must show that independent review and mechanical
activation closed, and every run still requires fresh prepare, returned
approval, and attendance.

The attended V3 run completed its one boot-only candidate transfer and proved
candidate process quiescence, but the exact ACM banner did not appear within
the bounded 180-second observation. The result is `NO_PROOF`, not a PID1
disproof. The operator then entered physical Download once and the fixed
resident-Magisk boot rollback completed. Final health is exact healthy rooted
resident Android; the terminal is `NO_PROOF_P0_RETURNED_RESIDENT_HEALTHY` at
SHA-256 `3e306e703a68017850b206221454c5d311fe7cc88daad62b6fb8f19b5d2f6193`.
Candidate/rollback attempts are 1/1, both replay permissions are false, all
recovery-partition access and other-target command counts are zero, and the
shared guard is absent. V3 is globally consumed, its activation records are
retired, and this exact profile grants no further device action.

A dormant-to-active transition is blocked until the exact owner, observer
activation, focused and inherited B0 tests, this target section,
common/risk/Process-v2
interactions, physical recovery flow, and complete execution-critical closure
receive independent `PASS_GO`, followed by a separately reviewed mechanical
activation changing the owner/observer booleans, exact identities, this status,
the single S20+ registry cell, and goal/report wording only. The reviewed tests
remain byte-identical and must be rerun after that status-only activation.
Boolean activation alone remains inert. Runtime first requires a
direct mode-`0400` private zero-finding review record binding the exact dormant
normalized owner/observer, policies including the current goal, tests, engine,
and registry. A second direct mode-`0400` record must bind the allowlisted
dormant-to-active file receipts, exact semantic transitions, the first record,
and a separate zero-finding review of that mechanical diff. The final direct
mode-`0400` live activation record binds both records plus the current owner,
observer, engine, registry and activation, repository/target/risk/Process-v2
contracts, goal, qualification report, and focused tests. A stale, partial,
missing, indirect, semantically inactive, or contradictory record grants
nothing. Even after activation, each run
requires a new connected prepare, its emitted exact approval, and attendance.
The dormant state creates no preparation, approval, target contact,
reboot, mode transition, USB open, Odin invocation, candidate claim, transfer,
or live PID1 result.

The first independent hostile review returned `NO_GO`, HIGH/MEDIUM/LOW
`2/4/2`, for dormant-helper bypass, non-durable local no-replay authority,
inherited positive observations, stale baseline reuse, non-raw ACM proof,
incomplete predecessor/profile closure, activation overreporting, and stale
TWRP-sibling status. A second read-only hostile review of those corrected bytes
returned `NO_GO`, HIGH/MEDIUM/LOW `2/2/2`, for remaining inherited direct-call
bypasses, registry-loss recovery blockage, missing exact local-parse release,
missing target-session lease, an unjournaled process-cage allocation cut, and
the mislabeled local projection. A third read-only hostile review returned
`NO_GO`, HIGH/MEDIUM/LOW `4/3/0`, for registry-first recovery stranding,
forgeable lease context, directly exposed dependency effects, global claim
before complete transfer preflight, an unjournaled Odin-listing cage,
boolean-only activation, and contradictory global receipt states. A fourth
read-only hostile review returned `NO_GO`, HIGH/MEDIUM/LOW `4/4/0`, for
P0/B0 cage-validator incompatibility, module-accessible lease and registry
mutation capabilities, exposed raw/journal writers, activation not binding the
goal or dedicated review/mechanical records, dormant root creation, ungated
shared-guard reads, and reconciled cage cross-binding loss. The current
bytes then received a fifth read-only hostile `NO_GO`, HIGH/MEDIUM/LOW
`1/2/0`, because free substring status markers could be relocated into
comments or history, a raw capture writer could retain open descriptors beyond
its lease, cage prepare accepted parent traversal, and bound-cage validation
did not validate the complete nested identity. The fifth correction uses
unique structurally anchored authoritative status fields; a second
closure-private short-lived raw-acquisition capability that never returns the
writer; complete parent and nested-cage validation; and additional fences for
the inherited inventory entrypoints, local candidate-claim writer, and direct
cgroup/sysfs identity readers. A sixth read-only hostile review returned
`NO_GO`, HIGH/MEDIUM/LOW `5/0/0`, challenging closure introspection, generic
leased arguments, raw-writer method lifetime, Markdown status placement, and
stale activation-policy binding. The first two claims require a malicious
same-UID Python runtime owner excluded by the risk-tier threat model; the
ordinary surface is nevertheless narrowed to fixed target serial and
journal-bound ADB/Odin command forms, with unused inherited helpers denied.
The raw writer is now an acquisition-bound proxy that closes any unfinished
descriptor before its grant ends. Active document semantics exclude comments
and code fences and bind exact heading/status positions plus the complete
registry row. Every changing document has an activation-normalized receipt,
and the mechanical record binds their equality, an exact replacement
allowlist, and the full semantic transition; unchanged policy and tests remain
full-byte equal. The current 74-test owner implements all corrections
described above and passes a 148-test core plus 178-test wider
retained suite with ten historical skips. The exact current host-closure digest
is emitted by the validator and must be bound by the private review
record rather than recursively embedded in a closure input.
The sixth-round corrections remain exact-byte review-pending and create no
preparation, approval, claim, target contact, or live authority.

The sixth-round exact closure subsequently received a seventh read-only
hostile `PASS_GO`, HIGH/MEDIUM/LOW `0/0/0`, with zero device contacts and zero
writes. A pre-activation consistency audit then found the focused P0 tests
still assumed false module booleans, so their full-byte equality would conflict
with mechanical activation. Its exact private seventh-review record was
retired before any activation atom or device authority. The follow-on dormant
baseline makes dormant assertions explicit local false-state tests, permits
the same test bytes to validate either reviewed activation state, and gives the
standalone observer an active-component status without standalone live
authority. This source/test closure must receive a fresh exact independent
review before its zero-finding record or mechanical activation.

That follow-on review returned `NO_GO`, CRITICAL/MAJOR/MINOR `1/3/2`, for an
ADB environment/server-ownership gap, dormant-only observer pinning, a loose
review-test receipt, ambient partial-activation state, a non-unique observer
activation atom, and inaccurate unchanged-test wording. That correction used
one transaction-private pinned ADB server with an internal random localabstract
socket, exact peer/process validation, and one closed environment shared by
structured and raw ADB paths. It binds the observer's exact dormant/active pair
through one normalized identity and requires exact fixed raw test terminals.
The negative tests now set their state explicitly and require exactly one
activation atom; test bytes remain unchanged during future activation.

The same validation exposed host mount `st_dev` drift in both global-registry
lock identities while every other lock field, all six records, the chain/head,
and legacy deny list remained exact. An independently reviewed H0 one-shot
repair changed only those two activation fields, preserved the exact old
activation as its rollback backup, and closed with private durable intent and
result. Its first exchange safely rolled back after an `atime`-sensitive reader
false positive; the narrowed reader correction retained every stable identity
field, passed a second 0/0/0 independent review, and then completed. The global
registry activation is now the exact SHA-256 bound above. Candidate replay
remains false, and the repair made zero device contacts and zero record
mutations. At that correction, focused owner/observer tests passed 60/60 and
10/10; the core passed 134/134 and the wider retained suite passed 164 with
ten historical
skips. The corrected exact closure still requires a fresh final independent
review before its zero-finding record or mechanical activation.

A ninth full-closure review returned `NO_GO`, HIGH/MEDIUM/LOW `1/0/0`: one
owner test still constructed only the dormant observer and the activation
records could reuse the dormant raw test logs after changing the authority
atoms. That test derived and verified both exact observer byte forms from
either atom. The mechanical activation design additionally
binds one separate active-state test closure and a distinct mode-`0400` active
raw-log namespace with the exact 10/60/164 counts and ten skips. Missing,
stale, dormant, extra, malformed, or closure-mismatched active logs leave the
mechanical and live activation records invalid. This correction remains H0
and requires fresh final review; it creates no connected authority.

The first inert six-atom activation trial then stopped during owner import,
before any test backend or target contact, because replacing `False` with
`True` makes the exact observer one byte shorter while the loader still
required the dormant size. All six atoms were returned to dormant, and the
superseded zero-finding record was retained outside the live namespace. The
then-current activation pair bound dormant size 16,487 and active size 16,486
separately before checking their respective full hashes and shared normalized
hash. The focused test then loaded an actual generated active observer through
the production normalized loader, so this size/atom mismatch is a regression
failure. These corrected dormant bytes require a new exact review and new
zero-finding record; no active or device authority survived the stopped trial.

A subsequent exact review returned `PASS_GO` at 0/0/0 and a new dormant
zero-finding record was published. The second inert activation reached the
active owner suite, where one of 60 tests failed because the document-
normalization test still treated the current files as necessarily dormant.
The six atoms were again returned to dormant before any ADB, USB, Odin, reboot,
claim, or transfer, and both the superseded review record and partial active
logs were retained outside the live namespace. The corrected test now parses
the current authoritative semantics, constructs both exact dormant and active
document sets from that state, and compares their normalized receipts. This
test-only correction requires a fresh exact review and record sequence.

The next inert activation passed the focused observer and owner suites, then
the wider suite stopped because the expired TWRP-owner regression expected the
target-contract mismatch even though the allowlisted repository-registry atom
is checked first. The legacy owner still failed closed correctly; only its
error-order assertion was state-dependent. All six atoms were restored before
any device contact. The regression now accepts either exact repository- or
target-contract identity rejection and continues to require the qualification-
expiry report. These test/report bytes require a fresh exact review.

After the reviewed activation commit and live record, the first connected
`--prepare` stopped at its initial global candidate-presence check. The
inherited helper enters the registry writer path, but the P0 dependency fence
had allowed that internal path solely inside claim/release mutation grants.
The stop preceded run allocation, shared guard creation, ADB server
startup, target inventory, Download intent, candidate claim, and every
transfer; the registry remained at seven non-P0 records. No replay occurred.
That writer path may remove a leftover head-staging file or repair a valid
uncommitted tail before yielding, so the current correction grants it nothing.
It checks the pinned legacy set and then uses only the registry shared reader.
A real entrypoint regression runs against an isolated registry and proves the
complete namespace and bytes unchanged; a second condition proves head staging
fails closed and remains untouched. The active records were retired before
this source change. Fresh exact review, activation records, commit, and
connected preparation are required.

Two subsequent connected preparations created and then cleaned their
transient shared guard, and stopped before candidate claim, Download intent,
Odin, or transfer because the private P0 ADB server saw no exact target. The
first had no attached S20+. The second had exact healthy `SM_G986N/y2q` on the
ordinary server, but that server already owned both attached Samsung USB
interfaces. Both stops created only empty private run directories and retained
no guard; no P0 claim or device effect occurred.

The current correction removes the private ADB daemon lifecycle rather than
adding a server handoff. Structured and raw ADB clients use the inherited B0
fixed executable through one closed five-key environment and the fixed local
`tcp:5037` socket. Target-facing commands remain exact-serial leased and retain
all model/device/build, boot, root/Magisk, topology, inventory, and pre-effect
revalidation. The P0 owner never starts, stops, detaches, or rehomes an ADB
server. These bytes are H0-only until one fresh exact review and activation.

The first approved P0 candidate later stopped after its global claim but before
the candidate Odin backend. The prepared and current USBFS endpoint retained
the same path, inode, `st_rdev`, topology, and descriptors; only
`st_ctime_ns` changed. The validator incorrectly compared the exact prepared
digest with the later same-session endpoint even though the binding predicate
intentionally excludes that volatile field. Recovery sent no candidate,
completed the prebound resident-Magisk boot rollback once, returned healthy resident
Android, and closed `NO_PROOF`; the candidate remains consumed. The dormant
correction keeps exact prepared receipt binding but uses the stable
same-session predicate for later endpoint observations. Stable
path/inode/device/topology or descriptor drift still stops.

## S20+ P0 PID1 Minimal Download-Request F1 candidate

Status: **DEFINED - H0 ONLY - NOT ACTIVE - OWNER REBOUND AND OBSERVATION REPLACED; REVIEW REQUIRED**

This section defines one replacement candidate for the P0 direct-PID1 lane. It
adds no tier, no owner, no machinery and no authority of its own. Every F1
invariant of `## P0 PID1 ACM Odin boot-only F1` above applies unchanged and by
reference: the same exact owner, the same Process-v2 append-only global
no-replay registry, the same causal Android-to-Download transition, the same
process cage and raw capture, the same intent-before-effect journal, the same
physical Download fallback, the same mandatory resident-Magisk rollback, the
same final rooted-Android health, and the same requirement of operator
attendance with a fresh connected prepare and its emitted exact approval. This
section may not be read as relaxing any of them.

Only the boot partition is a payload here, as everywhere in this contract.

### Why a replacement candidate

Three P0 candidates are consumed and all closed `NO_PROOF`. Each completed its
full 180-second observation window and emitted no banner. Their evidence lay at
the end of a configfs, gadget, UDC and `ttyGS0` chain, and the ACM candidate had
to read `/sys/class/tty/ttyGS0/dev` to learn its own node's major and minor, so
the banner could only appear once that entire chain had bound. A silent failure
anywhere in it is indistinguishable from `/init` never executing, which is
precisely the observation those three runs produced. The lane does not need a
better ACM candidate; it needs a candidate whose evidence does not depend on a
chain.

### The candidate

Built by
`workspace/public/src/scripts/revalidation/build_s20plus_g986n_p0_pid1_min_h0.py`
at SHA-256 `00c483982717e298fa99ce17f15fe010938a7506ea01077323082e298b4f81d3`
from `workspace/public/src/native-init/s20plus_p0_pid1_min_init.c` at SHA-256
`4fa39972eee88896f0cde837aafd19c0ddfd07eadd224f522021adb523629c8f`.

| Artifact | Size | SHA-256 |
|---|---|---|
| `s20plus_p0_pid1_min_init` | 800 | `8fb2152224089471c4a0de6462a9bc47f333eeda2f57aac992a1ad4177eb2daf` |
| `boot.img` | 67,108,864 | `0456cec1d234c520dc39e0d6ec4919addf46ca3c051082e82e21db5d8ac91376` |
| `boot.img.lz4` | 25,720,699 | `90c2b8ee9fb657513ba07e901f2fa5b31435cb21811ce8a4efecf77d23eac414` |
| `AP.tar.md5` | 25,722,921 | `6b629932f4d441480fee5dd2019e5fee43790a0f1b41cf7e9c6cfefce02e7957` |

The builder reuses the ACM builder's materialisation path unchanged, so the
resident kernel, DTB, boot header, command line and partition geometry are the
already proven ones and only ramdisk `/init` differs. The AP carries exactly one
member, `boot.img.lz4`, and the no-change repack proof over the same base boot
is part of the build receipt.

### What the candidate does, in full

As PID1 and only as PID1 - a `getpid` gate parks the binary anywhere else - it
performs a best-effort `/dev/kmsg` banner and then requests Samsung download
mode. That is the whole program. Its runtime surface is exactly eight syscalls:
`getpid` for the gate, `mkdirat`, `mknodat`, `openat`, `write` and `close` for
the banner, `nanosleep` for the park, and `reboot` for the request. The builder
fails the build if any of `mount`, `symlinkat`, `read` or `exit_group` appears,
or if any of nine strings the ACM candidate carried is present.

Those checks are defence in depth against an accidental regression, and this
section previously described them as making a regrown gadget chain unbuildable.
That was an over-claim and is withdrawn. The syscall scan recognises only
immediate `mov x8, #constant` forms, so a computed or indirect number is
invisible to it; the expected set proves presence, not that nothing else is
invoked; and the string checks are literal byte substrings, so a constructed
path is not caught. What binds this candidate is the artifact digest pinned
above, not the scan.

`/dev/kmsg` is a fixed 1:11 character device and needs no sysfs lookup, unlike
the `ttyGS0` node it replaces. The banner is best effort in the strict sense:
every result is discarded, and no branch separates it from the download request.
A failed `mkdirat`, `mknodat`, `openat` or short `write` cannot prevent the
request, because the request is the primary evidence and must never be reachable
only on the banner's success path.

### The one deliberate difference, declared plainly

**This candidate's PID1 issues a reboot syscall and requests a mode transition
to Download.** No previous P0 candidate did. It is stated here rather than left
to the manifest because it is the property a reviewer must weigh.

It is nonetheless bounded by what already applies. The transition is
Android-to-Download, which this lane already performs under operator attendance
and already recovers from; the destination is Download mode, not recovery, not
fastboot and not a partition operation; no partition is written by the candidate;
and the mandatory resident-Magisk rollback that candidate intent makes
unconditional is unchanged and unaffected. If the kernel refuses the request the
binary parks, leaving the operator's physical Download entry and that same
rollback available - the identical recovery posture the consumed candidates had.

### Observation: this F1 cannot prove PID1, and does not claim to

An earlier form of this section made Download-mode arrival the proof that the
candidate's PID1 executed. Independent review refuted that and it is withdrawn.
The transfer command carries its own `--reboot`; the engine's Download
identification records no provenance; two Download topologies are allowlisted,
so an arrival need not even be this run's endpoint; and a bootloader fallback, a
watchdog or PMIC reset, an operator entry or a bare reconnect all produce the
same enumeration. A false positive here would be worse than the three
`NO_PROOF` results this lane already holds.

So the observation never carries a `PROVED` verdict. The positive environment is
refused outright by the validator, which means a hand-written or replayed
observation cannot reintroduce the claim either. What the F1 records is an
observation: whether a departure from Download was seen and held for a minimum
interval, whether an arrival followed, whether that arrival was on the prepared
topology, and explicitly that none of it is attributable to the candidate's
PID1. Both evidence records are decoded as records - parsed, required to be JSON
objects, and required to re-encode to exactly the bytes on disk - rather than
accepted on bounded file metadata alone.

THIS F1 HAS NO ESTABLISHED PROOF CHANNEL FOR PID1 EXECUTION, and that is
recorded here rather than papered over. An earlier revision of this paragraph
named a `## S20+ last_kmsg Observation D0` capability that does not exist, and
claimed the candidate's `/dev/kmsg` banner was proof "which only its PID1
writes". Both statements were wrong. The capability that does exist is
`## S20+ last_kmsg Record-Format D0`; it counts record prefix shapes, it reads
no banner, and it is itself still dormant pending review. And the banner claim
was refuted: this device carries resident root, a fixed string is writable by
anything, and a ring buffer can retain one from an earlier boot, so the banner
is characteristic of the candidate rather than authenticated as coming from it.

What this F1 can therefore return today is an observation, not a proof. It
records whether a departure from Download was seen and held, and no path
returns `PROVED`. Any future proof channel must be designed, reviewed and named
here before it can be read as one, and it must state which producers its
evidence excludes and which it does not.

There is no dwell. The 180-second window of the consumed candidates does not
apply as a dwell, and the candidate must not be given one.

Every branch remains informative, which is the property the three consumed runs
lacked - but the information is now correctly attributed. An arrival says the
device came back to Download, and nothing more.

An earlier revision of this paragraph ended "The banner says whose `/init` ran."
That is withdrawn: it contradicts the refutation recorded immediately above,
which this section already accepts. The banner is a FIXED string, so it is
characteristic of the candidate and not authenticated as coming from it. This
candidate has no branch that says whose `/init` ran.

One stale copy of that withdrawn claim remains outside this document and is
recorded here rather than silently corrected. The candidate source's header
comment still reads "Seeing Download proves PID1 executed". It is false and this
section supersedes it. Correcting it is not a comment-only edit on this lane's
machinery: the P0 owner pins `INIT_SOURCE_SIZE`/`INIT_SOURCE_SHA256` for that
file and re-derives its own normalized self-identity from its bytes, so the edit
moves the owner's activation-drift identity as well. Rebinding that identity to
make a self-check pass is a scoped review change, not an incidental one, so the
correction belongs to this lane's next reviewed revision and must land with it.
The compiled init, boot image and AP pinned above are unaffected either way: a
rebuild from the edited source was performed and reproduced all four digests
byte for byte, so only the init-source digest would move.

### What is still required before any device contact

The P0 owner is dormant. It is now bound to the artifacts above - builder, init
source, AP, member, boot and manifest identities - and its manifest closure
requires this candidate's declarations, including `reboot_syscall` true and
`reboot_target` `download`, so a candidate that denied the reboot or aimed it
elsewhere fails closed.

The observation is replaced. The owner no longer opens a transport or reads an
ACM banner. It takes a Download baseline and waits for Download-mode arrival
within the bounded window. It records that arrival as an observation and NOT as
proof that PID1 executed - an earlier revision of this sentence said the
opposite and is withdrawn, because the validator refuses the positive
environment outright and no path in this lane returns `PROVED`.
Both evidence nodes - `p0-download-arrival.json` and
`p0-observer-terminal-inventory.json` - are bounded canonical JSON published
atomically at mode 0400, re-read after publication, and rederived by the
validator, and the journal refuses an arrival record without its inventory.

A positive observation now requires `transport_authorized` false, and the
receipt requires `transport_opened` and `gadget_configured` false. Proving PID1
grants no transport authority at all, and a receipt asserting either is refused.

The observer's terminal inventory is published on every path, including the
no-proof and error paths, recording only exact, pending and conflicting counts -
no identity, serial or topology value. This closes the gap that made three
consumed runs unreadable: they retained an all-empty baseline and a verdict, so
"enumerated with an unexpected identity" and "never appeared" could not be told
apart afterwards.

What remains before any device contact: an independent review of this section,
the owner, the builder, the init source and their tests; then the owner's own
activation records, a fresh connected prepare, its emitted exact approval, and
operator attendance. Nothing in this section activates anything, and the
consumed candidates grant it no standing.

## S20+ P2 RAM snapshot attended F1

Status: **DEFINED — LIVE CAPABILITY REQUIRES THE EXACT REVIEWED P2 ACTIVATION RECORD**

This section activates the exact P2 capability only when its independently
reviewed `activation-v2.json` and `P2_F1_ACTIVE` source transition validate
together. It adopts ordinary attended F1 and the retained-T2 preparation and
terminal predicates above. It imports no consumed P0/P1 activation record,
approval or journal, and grants no unattended operation or candidate replay.
The owner is `workspace/public/src/scripts/revalidation/s20plus_g986n_p2_ram_snapshot_f1.py`.

A current direct operator request to prepare this P2 experiment, with actual
attendance, authorizes one exact preparation: qualified retained-T2 health,
an empty Download baseline, one journaled `adb reboot download`, bounded exact
Download arrival and publication of the prepared binding. It sends no candidate
payload. Preparation remains under its shared target guard and session lease.
A proved host rejection before any control intent does not consume that single
control budget. After H0 diagnosis/review, a fresh preparation under the same
foreground request still requires fresh exact TWRP health and an absent guard;
it preserves the failed observation and uses a new journal. An uncertain control
never receives this treatment. The prior activation-v1 record is retained as
historical provenance and cannot authorize the corrected runtime.
If preparation is interrupted, the existing journal determines observation or
physical TWRP return; the control action is never resent. A new candidate
transfer requires the returned exact approval, valid for 900 seconds, binding
one candidate attempt and its mandatory fixed boot rollback. Approval is not
inferred from activation, preparation, H0 tests or the request to prepare.

The candidate is the already built P2 AP at
`workspace/private/outputs/s20plus_g986n/p2_ram_snapshot_v1/AP.tar.md5`,
25,845,801 bytes, SHA-256
`8a3e1d95d9b4d01c4637b3d20f89547f2042122a5cecceba81a8f5d0a7d5d650`.
It contains exactly one regular `boot.img.lz4`, 25,838,065 bytes, SHA-256
`a7d67772981307b2898e57a7249361cec5b6663087024ab78bd27d5c323dd10e`.
The decoded 67,108,864-byte boot SHA-256 is
`0e6198b0fc02e5c726ff6b7a5bfab82f83d49d85302dfd273a1f2e9918e3d629`.
The fixed resident-Magisk rollback AP is 25,835,561 bytes, SHA-256
`1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2`;
its boot SHA-256 is
`d67d0af219d40d29f9e4d34da873e7aa33577d56fab68e2beccfe707418f7efc`.
No recovery-partition read, write or transfer is permitted by P2.

The bounded RAM producer, fixed reader and same-boot collector are described in
`docs/reports/S20PLUS_G986N_P2_RAM_SNAPSHOT_H0_2026-09-23.md` and the exact
source closure. The producer publishes at most 2 MiB/8,192 raw kmsg records
through its first-PID1 witness before restoring and executing the existing
Magisk init with the original argv/envp. The snapshot is a uniquely named,
non-executable RAM file under existing `overlay.d/sbin`, carried through the
existing Magisk path. It adds no persistent-file fallback, modules, namespace,
USB configuration, partition writer or runtime-selected command.

Within the owning P2 run, this section expressly permits the fixed private raw
captures declared by `s20plus_g986n_p2_snapshot_observer.py`: `p2-ready-00` through
`p2-ready-59`, `p2-post` and `p2-rollback` identity captures, and `p2-snapshot`.
Each uses its declared `.stdout`, `.stderr` and `.capture.json` filenames under
`workspace/private/runs/s20plus-g986n-p2-ram-snapshot-f1/run-*` only. The existing
shared F1 raw transfer, control and TWRP-health captures remain in that same
private run. These exact bounded streams may contain raw serial/topology/boot
identity; only hashes and non-private fixed properties enter structured results
and tracked reports. This is a closed acquisition allowance, not generic root,
filesystem or memory-dump access. Global inventories send no selected command
to any foreign row.

Candidate observation retains exact serial, topology, build, SELinux, root,
reader artifact and same-boot checks. Android UI completion is diagnostic.
Only target absence/offline state or absent reader permits bounded reobservation
within 60 attempts/180 seconds. Failed root/path lookup, malformed identity or
raw producer failure stops observation. The fixed reader itself has a five-second
output budget. Kernel-syscall or early handoff hangs have no automatic-recovery
claim; attendance and physical Download fallback remain required.

Proof requires the reviewed producer and raw-derived contiguous prefix beginning
at sequence zero, kernel init-dispatch before the first userspace witness, exact
PID/proc/namespace/boot identity, proved candidate transfer and the original
source/lease binding. A diagnostic or incomplete snapshot is NO_PROOF. This is
controlled-experiment evidence, not hostile-root attestation. Saved observations
are rederived from original raw files; partial evidence is never reacquired merely
to repair a result. Build-only development files are historical provenance after
consumption; current reader/codec/header/parser/runtime code remains validated.

The owner adopts the shared global content claim, one-shot journal, process cage,
fixed command fences and no-replay recovery. After candidate intent, the fixed
boot rollback is mandatory even after proof. Qualified same-boot Android permits
the existing one-shot Download entry; its identity check does not depend on the
snapshot reader. Otherwise physical Download is used. Rollback uses the reviewed
boot-only transfer without automatic reboot, followed by attended physical entry
to retained T2. No second approval delays preauthorized rollback. Final closure
requires both proved boot rollback and a fresh exact healthy TWRP boot; TWRP
health cannot discharge an uncertain transfer. A pre-candidate abort restores
qualified TWRP without a candidate or rollback payload.

One P2-specific immutable mode-0400 activation record replaces the unrelated
legacy P0/P1 activation-record layout. It binds the reviewed dormant and active
owner hashes, the sole literal `P2_F1_ACTIVE = False` to `True` transition,
normalized owner identity, execution-critical sources including the codec's C
header and shared kmsg parser, shared engine/registry, selected authority,
fixed candidate/rollback and finite prepared-approval rules. It creates no
prepared run or approval. A source or authority mismatch rejects new use;
consumed effects and recovery ownership are never reset by another record.

## S20+ UniLoader Android compatibility attended F1

Status: **DEFINED — CONNECTED USE REQUIRES THE EXACT REVIEWED UNILOADER ACTIVATION RECORD**

This ordinary boot-only F1 profile covers the one candidate AP
`a7a0b09633043bbdac869b3c416fa4f4f01574499602e7848eeb977ec3e59003`
and original resident Magisk AP
`1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2`.
Its owner is `workspace/public/src/scripts/revalidation/s20plus_g986n_uniloader_android_f1.py`.
The reviewed owner and exact dormant-to-active record must agree. No
P0/P1/P2 run, approval, activation, or consumed effect carries over.

This is an Android compatibility test. Full rooted Android is required
before and after the attempt. The connected preparation request requires
current attendance and demonstrated physical Download recovery. This
owner binds the immutable closed P2 physical-entry and original Magisk
rollback evidence to the current exact serial and same USB topology.
The owner revalidates the retained raw transfer, both APs, fresh rooted
Android health and the global claim registry. It proves the fixed FDT
marker is absent on that Android boot, then
owns one journaled Download entry and an exact prepared token valid for
900 seconds only after current qualified Download arrival at the same
topology. Historical evidence supplies physical recovery proof only.
A fresh operator response granting that token and attendance are
required before the candidate transfer.

The inherited target lease, shared guard, process cage, content claim and
one-shot transfer/control journals remain mandatory. The fixed
`/sys/firmware/devicetree/base/chosen/codex,y2q-uniloader-android-v1`
root read is permitted only in the reviewed preflight, candidate, and final
stages. Each read allows 10 seconds, 111 stdout bytes and 1,024 stderr bytes.
The raw marker and fixed Magisk health captures belong only within the owning
private run. All boot identifiers and USB binding values are private.
The fixed marker must match on the exact fresh, rooted candidate boot with
its proven transfer. An unavailable read leaves candidate proof unresolved.

Original resident Magisk restore remains mandatory after candidate intent.
A qualified candidate Android can enter Download through the original
one-shot control. Otherwise the owner requires attended physical Download
through its original recovery journal. Rollback runs once with the original
approval. Reporting cuts never replay the candidate, control or rollback.
No completed terminal follows from an uncertain rollback. Closure requires
the proved original transfer, a different exact healthy rooted Android boot,
and raw-derived marker absence on that same boot. Pre-candidate abort retains
the inherited payload-free return without a candidate or rollback transfer.

## S20+ UniLoader retained boot-stage attended F1

Status: **DEFINED — CONNECTED USE REQUIRES THE EXACT REVIEWED STAGE ACTIVATION RECORD**

This ordinary boot-only Process-v2 successor admits one exact fresh stage
candidate AP
`e7a3353821f39ab1d3e71a09e416f8e1f0cc8f266289cce9f707f489a2a0c9b7`
and one original resident Magisk AP
`1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2`.
The isolated owner
`workspace/public/src/scripts/revalidation/s20plus_g986n_uniloader_stage_f1.py`
inherits the reviewed UniLoader Android F1 transfer, target, recovery and
rooted health predicates above. Its new pair, source-bound zero-finding
review, activation, prepared token, run directory and content claim are
independent of the consumed compatibility candidate. Preparation requires
current attendance, demonstrated physical Download recovery, fresh exact
Android health and original FDT marker absence. The owner issues a 900-second
token after qualified Download arrival. The candidate requires the actual
returned exact approval and continuing physical attendance.

The stage candidate may record only its build-bound ordered stages in the
exact stock ramoops PMSG RAM slot after its CPU/FDT guard and positive
slot admission. This overwrites the prior PMSG header and short payload
prefix. The candidate FDT isolates that tail and adds the build-specific
kernel command-line tag. No host or candidate block operation is authorized
beyond the single boot partition transfer and single original restore.
No candidate or rollback replay is permitted. A timed-out or failed
candidate Android observer follows the inherited physical Download
recovery with the original approval. A proved candidate Android keeps
the inherited exact one-shot ADB Download path. Pre-candidate abort
keeps the inherited payload-free return.

After proved candidate and rollback transfers, the same owner admits one
fixed read of `/sys/fs/pstore/pmsg-ramoops-0` and
`/sys/fs/pstore/console-ramoops-0` on the first qualified rooted Android
return observed after rollback. The identity must match the prepared
serial and topology, and a fresh final-health boot ID must match the root
reader before and after the scan. The script also checks absent candidate
FDT, the fixed pstore mount and record descriptors. It may inspect only
fixed boot-ID and mount metadata and the two bounded records. The
record caps are 1,024 and 262,144 bytes with one overflow sentinel per
read. Only an exact PMSG prefix classification and a unique matched
console tag classification leave the device. The command allows 12
seconds, 192 stdout bytes and 1,024 stderr bytes. No record deletion,
mount, permission change, generic log access or body extraction is
admitted. A known later boot is ineligible. This procedure cannot count
unobserved physical boots before the first host-observed return.

The command requires one durable exact intent. A capture/reporting cut
retains that intent and never reissues the pstore scan. After the read or
unavailable result, inherited raw-derived original marker absence and
same-boot Magisk root health are still required for cleanup. Unavailable
records, cuts, unmatched records and an unproved candidate transfer produce
no retained-stage claim. A matching stage records only its exact
boundary. The retained-stage result does not raise the old compatibility
verdict, which still requires same-boot candidate Magisk and FDT proof.
Original Magisk restore and final health remain mandatory after candidate
intent under the inherited one-shot recovery rules.

## S20+ PMSG physical Download retention calibration F1

Status: **DRAFT - H0 ONLY - COMMON CALIBRATION DELEGATION ABSENT**

The closed UniLoader stage run's physical Download, exact original AP and
rooted return define the route for a proposed attended control experiment.
The common `S20PLUS_PMSG_PHYSICAL_DOWNLOAD_RETENTION_F1_V1` delegation,
source-bound review and activation are prerequisites to connected use.
This draft conveys no device authority. The operation would send solely the
resident Magisk restoration AP
`1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2`.
The phone must already run that known resident system. There is no
candidate image or earlier transfer. This section admits only the fixed
stock-kernel PMSG character-device writer as the calibration stimulus.
It does not change the PMSG warm-reboot delegation, other device
boundaries, consumed candidate records, or active owners.

The exact owner is
`workspace/public/src/scripts/revalidation/s20plus_g986n_pmsg_download_calibration_f1.py`.
It requires its own independent source and policy review and reviewed
activation. Preparation, requested in the current foreground task, uses
the exact active readiness metadata and a fixed no-byte descriptor-open
probe on the same rooted source boot. It records tested writable
descriptor identity and the exact AP, physical recovery, closure, private
nonce and finite expiry. Preparation permits no PMSG bytes, mode change,
reboot or payload transfer. Preparation creates an exact 900-second token
and holds the shared guard while awaiting the actual operator approval.

The returned token plus physical attendance permits one fixed PMSG
marker, exact physical Download return and one original AP transfer.
The owner binds the current exact serial, topology, rooted stock Android
health and boot identity, validates the empty Download baseline, and
publishes durable approval and marker intent before the writer. Only
the fixed consenting boot's admitted `/dev/pmsg0` character API receives
the 144-byte generated record. Opening the checked character descriptor
in prepare writes zero bytes. The approved writer must return the exact
marker digest following successful delivery. This attests acceptance by
the checked kernel PMSG API. It grants no live RAM inspection, block
access, generic root command, configuration write or log export.

Only a rederived accepted marker can arm the separate, 900-second
physical confirmation. The operator returns the exact readiness
confirmation and waits for the owner's durable Download intent before
using the same physical buttons and USB topology as the closed stage run.
The owner proves arrival against the empty baseline and revalidates the
sole exact Download endpoint, original AP, guard and source closure before
the existing caged Odin restore. There is one transfer intent and one
original AP dispatch. Uncertain write, confirmation or transfer never
replays. A reporting cut before physical confirmation can rederive only
the arm with its original deadline. A cut after confirmation may consume
one bounded current endpoint reobservation before the sole still-unused
restore. Timely durable arrival keeps that exact, still-current endpoint
eligible for original recovery after the arrival window expires. It does
not renew observation or allow a new endpoint. A proved observation miss
and any restore intent forbid another transfer attempt. Before any marker intent the owner may abort and release
its guard without a device effect.

After proved original AP completion, the owner pins the first exact
Android boot ID it publicly observes, with verified serial and topology.
Android boot completion and full Magisk health must join that boot.
One 30-second fixed read of
`/sys/fs/pstore/pmsg-ramoops-0` compares the exact full marker line in no
more than 262145 bytes locally. Only classification, match count, size
and capture digests are exported. A positive result needs the accepted
source write, exact original transfer, unique marker and bracketed
same-boot rooted health. A reporting gap before the first arrival bars
a retention claim. The first host-observed return may follow an
unobserved physical reboot. Missing data cannot locate a point of loss
within the return path. A failed or cut scan never reissues the read.
Finalization after an original transfer is read-only. Physical
retention is a run result. It is outside preparation, probe, and H0
qualification. Raw device evidence remains private.

## S20+ P1 PID1 exec-handoff witness F1 candidate

Status: **CONSUMED - NO_PROOF - RESIDENT ROLLBACK AND FINAL HEALTH COMPLETE - NOT ACTIVE**

This S20+-only successor requires the P1 activation records described below
before device contact. The ordinary boot-only boundaries, attendance, exact prepared
approval, mandatory resident rollback and final health requirements of the P0
F1 section remain unchanged. No consumed candidate or journal is reopened.

The owner is
`workspace/public/src/scripts/revalidation/s20plus_g986n_p1_pid1_witness_f1.py`.
It exact-loads an isolated copy of the complete P0 runtime and applies a fixed
P1 source configuration before that runtime builds its final dependency maps and
leased entrypoints. It reuses the Process-v2 global consumed-candidate registry,
pre-claim baseline, process-cage journals, command fences, source checks, physical
Download fallback and recovery state machine. It does not substitute the bare
B0 engine for those protections. Ordinary P0 and B0 module instances, artifacts,
activation records and closed journals remain separate.

The private P1 profile is installed. Its authoritative status above and the
`P1_F1_ACTIVE` and kmsg `OBSERVER_ACTIVE` flags must agree with its records.
Dormant entrypoints stop before contact. Activation requires P1-specific zero-finding, mechanical-activation and
live-activation records bound to the new closure; a P0 approval supplies none of
these. P1 keeps the baseline-only USB helper dormant and does not activate its
ACM observation path. Recovery uses the owner gate, not a request for another
candidate observation. The builder and candidate payload are not rollback or
health prerequisites after consumption.

### Candidate and handoff

The builder is
`workspace/public/src/scripts/revalidation/build_s20plus_g986n_p1_pid1_witness_h0.py`;
the producer is `workspace/public/src/native-init/s20plus_p1_pid1_witness_init.c`.

| Artifact | Size | SHA-256 |
|---|---|---|
| `s20plus_p1_pid1_witness_init` | 1,800 | `20c49e008a93f7ff0455384c54b2675c05d2d859a3b497f49dd153ce9edb7c3c` |
| `boot.img` | 67,108,864 | `9e6ce6689d8f36693c83b9a7137bb6df39754b63699c634a8dc1cb71baa3a2cf` |
| `boot.img.lz4` | 25,834,402 | `836c6a89b798d6f7f7509446e1bc176f85d5b571fda2b2f971242ae51805bea9` |
| `AP.tar.md5` | 25,845,801 | `2d80698a6cbcf2690cc4ae9a9ee70934df0f671102645e60f040d525b184e70b` |

These are the existing second-build artifacts; the H0 acquisition/runtime repair
changes no candidate binary. The pinned AP contains only `boot.img.lz4`. Kernel,
DTB and command line remain byte-identical to the resident base; header settings
and geometry are preserved, with ramdisk size and image checksum regenerated.
Ramdisk `init` is replaced by the witness and `init.magisk` contains the original
Magisk init, mode 0750 and SHA-256
`383670a7ba3a6a4b79e5f3467e1da4b66a5df66a9b356ab9f70916854dd6b468`.
The builder verifies this exact two-entry delta and unchanged other entries.

The witness gates on `getpid()==1`, mounts procfs, obtains its procfs PID,
namespace and boot ID, and writes one bounded `/dev/kmsg` record before handoff.
It then renames `init.magisk` over `/init` and execs `/init` with the original
argv/envp, without fork or a new namespace. The pinned Magisk v30.7 init needs
its own bytes at `/init` for its second-stage hijack and copying operations; a
naive renamed-binary exec would not preserve that behavior. Failed rename never
execs the witness again; failed exec parks. Evidence failures do not gate the
rename/exec path, but this control-flow property is not a guarantee of boot
success or automatic recovery from a hung experimental component.

Only a kmsg node created by the witness is unlinked. Both procfs unmount methods
can fail, leaving that mount visible to Magisk; the failure harness records this
rather than claiming the inherited filesystem state is always identical. The
fourteen runtime syscalls remain getpid, mkdirat, mount, readlinkat, openat, read,
mknodat, write, close, unlinkat, umount2, renameat, execve and nanosleep.

### Same-boot acquisition and evidence binding

The dormant reader is
`workspace/public/src/scripts/revalidation/s20plus_g986n_p1_pid1_kmsg_observer.py`.
After the inherited observer qualifies exact rooted Android, the reader repeats
the existing exact serial, model/device/product/build, topology, healthy public
properties and boot-ID checks before and after one fixed read. The boot must
match that qualified candidate return and differ from the prepared source boot.
Unrelated devices receive no commands and are not an acquisition identity.

The only added root command is the fixed literal:

```
exec /system/bin/toybox timeout -s KILL 5 /system/bin/toybox head -n 65536 /dev/kmsg
```

It is dispatched through the inherited fixed ADB environment and raw-acquisition
capability with the leased exact serial, a 15-second host deadline, an 8-MiB
stdout bound and a 4096-byte stderr bound. The remote timeout bounds the reader
when the host disappears; head caps lines, hence also records. The exact stock
toybox applet/timeout behavior is checked offline, not inferred from GNU tools.
No applet, executable, pathname, shell fragment or limit comes from the CLI.

Both bounded original streams and the raw acquisition receipt are published by
the existing raw owner before parsing. The fixed names are
`p1-kmsg-capture.raw`, `p1-kmsg.stderr` and `p1-kmsg.capture.json`.
`p1-kmsg-binding.json` binds pre/post identity and candidate digests;
`p1-kmsg-attestation.json` describes the derived record-aligned prefix.
Partial tails and malformed input remain in the original file. The consumer
reopens that file, checks its own size/digest, and derives the named prefix from
those bytes; a separate supplied prefix cannot stand in for the raw source.
The retained publication helper also completes short writes and verifies actual
published bytes. Its failed partial staging is not a successful capture.

The fixed reader never reports host silence as a drain. Exit 137 from the remote
timeout and a successful head exit are bounded-prefix outcomes. Host timeout,
overflow, producer errors, stderr or an unexpected status yield failed
acquisition. Capture or binding failure preserves available evidence and selects
recovery-only NO_PROOF; no capture or candidate is resent to repair a report.

### Positive result and limits

The consumer is
`workspace/public/src/scripts/revalidation/s20plus_g986n_p1_pid1_witness_evidence.py`.
Its v4 attestation and parser require exact target and candidate AP/boot digests,
a usable raw-derived prefix beginning at sequence 0 with no holes, a kernel
facility-0 `Run /init as init process` record before the witness, and exactly one
complete, unescaped facility-1 witness that is the first nonzero-facility record.
The witness must name the fixed candidate ID
`6f3a1c7d0b45e29840d17ac6e5b93f21`, PID 1, procself 1,
`pid:[4026531836]`, the independently bound candidate boot ID, and
`PRE_EXEC_HANDOFF`. Duplicate JSON keys and malformed typed receipts refuse.

These are controlled-experiment evidence conditions, not hostile-root
attestation. The procfs fields travel as userspace text: their interpretation
depends on the pinned producer and the exact candidate-transfer/boot binding.
Kernel timestamps establish ordering, not authorship. Facility 0 cannot be
requested through this kernel's `/dev/kmsg` write API, but being the first
userspace log is not by itself a universal theorem that no other userspace
process could have existed. The source/artifact execution path and declared
implementation-error threat model supply the remaining operational assumptions.
Every positive consumer result reports its assumptions. No live P1 proof exists.

The owner rederives positive observations from the durable transfer result,
prepared artifact closure, acquisition receipt, same-boot binding and raw file.
Cached reader/consumer APIs are fenced as well as their source bytes. It keeps
candidate evidence, Android return, mandatory rollback and final health separate.
A qualified same-boot Android observation retains its verified serial for the
existing rollback-to-Download path. An unexpected recovery-adb producer is not
relabelled as a P1 witness; its probes remain private and physical recovery is
required. An observation reporting cut is valid recovery-only evidence.

The earlier init-prefix ordering predicate was refuted by an evicted prefix and
a missing middle range, both of which incorrectly returned PROVED. Both remain
regression fixtures. Sequence 0 is now required; FIFO eviction can remove it
while retaining the later witness, so witness survival does not imply prefix
survival. Real-device handoff and sufficient ring retention are still unproved.
An absent or incomplete record is never a disproof of PID1 execution.

### Review and next execution prerequisites

The review closure includes the P1 producer/builder, v4 consumer, reader, profile,
fixed P0 hook/read-dispatch extension, focused producer and integration tests,
and higher-precedence contracts. It must cover actual engine closure readback,
leased acquisition, no-replay, observation failure and reporting-cut recovery.
Host tests replace device health, Odin and cgroup qualification with explicit
fixtures; they do not prove physical recovery or candidate boot success.

See `docs/reports/S20PLUS_G986N_P1_PID1_WITNESS_H0_2026-09-08.md` for H0
validation. Before any new device action, the exact reviewed closure still needs
mechanical activation, its P1 activation records, fresh attended preparation,
and the emitted exact approval. No current P0 or other-target authority is
transferred or expanded by this section.

## General machine-controlled D1 status

Status: **DEFINED - NOT ACTIVE**

The reusable Revision 8 common D1 delegation is a path for future exact S20+
capabilities, not activation of routine controls or the dormant campaign below.
Qualify the smallest useful existing runner/action scope with its actual safe
failure-state or recovery evidence and finite grant; unrelated historical H0
coordinator work is not an automatic prerequisite. Existing PMSG, fastboot,
R1/F1/F2, consumed-trial and physical-return conditions remain authoritative.
No additional device-effect authority is established by this status section.

## Bounded autonomous research session

Status: **H0 POLICY PASS_GO - NOT ACTIVE**

The common S20+ autonomous-research delegation is modeled by
`workspace/public/src/scripts/revalidation/s20plus_g986n_autonomous_research_h0.py`.
It is target-specific and does not inherit A90 unattended authority. The current
runner exposes only `--render-plan`; `RESEARCH_ACTIVE=false`, live authority is
false, and its command and device-effect lists are empty.

The proposed active session may later reuse only the exact reviewed routine D0,
routine-control, and payload-free Download-return primitives pinned by its
binding. The initial action surface contains only public health reads,
`reboot-system`, and one separately reviewed atomic `download-roundtrip`. Root
profiles remain deferred below. The roundtrip begins in healthy Android, records an empty
Download baseline, durably intents one `adb reboot download`, binds the sole
exact arrival, durably intents one exact payload-free
`/usr/bin/odin4 --reboot -d <bound-endpoint>`, and proves healthy returned
Android. It does not reuse or bypass the attended disconnect/arm/reconnect
helper. It must remain in healthy normal Android before publishing
`READY_FOR_ATTENDED_F1` and stop
before any F1 intent, F1 Download entry, approval consumption, Odin payload, or
partition transfer.

One fresh attended campaign opening creates one durable 24-hour allocation:
at most 256 read operations, 128 MiB of private evidence, and 64 control
transactions, split into at most 32 normal reboots and 32 Download roundtrips,
plus an exact 96-component-effect ceiling. Each normal reboot debits one
transaction/effect before intent; each roundtrip debits one transaction and
its entry effect plus a mandatory return reservation before the entry intent.
The return intent converts that reservation to consumed without requiring new
capacity. The allocation cannot renew or reset itself. Each child session is at
most four hours, 64 reads, 32 MiB, 16 transactions, and 24 component effects,
and debits the campaign counters monotonically.
Entry and return each publish one strict canonical atomic no-replace node that
contains both post-debit child/campaign counter snapshots and that effect's
intent. A debit-only, single-scope, malformed, or partially published state
grants no effect or recovery authority. Arrival/return recovery additionally
binds campaign, session, roundtrip ordinal, source identity, endpoint, policy
binding, and exact predecessor node.
A valid unmatched entry and reserved return survive child/campaign time expiry
only as recovery authority to observe the bound arrival, issue the exact
payload-free return, and prove final health. They grant no new baseline, entry,
transaction, or capacity. Endpoint ambiguity retains the guard and requires
attended recovery.
A fresh exact target/boot binding starts every child session. Any unexpected
boot, unhealthy return, unresolved guard, ambiguous endpoint, source drift,
budget exhaustion, or incomplete mode transition parks the session. No control
effect repeats after its durable intent.

Root profiles are deferred and are not actions in this H0 activation surface.
Their paths/node types are recorded only as design inputs. A later unit must
bind the exact root launcher/transport, timeout, per-input size ceilings,
stable no-follow before/after receipts, directory entry count/name grammar,
exact parser source identities, and hostile replacement/cut tests before adding
any root action. No file-byte extraction, root write, package operation, module
marker, mount, property/service mutation, or security/configuration change is
authorized by this unit.

This H0 policy owner is permanently render-only and is not mechanically
activatable. Activation requires a separate exact live coordinator with no
caller callback, its tests/report identities, hostile cut coverage, independent
safety review of this permanent common boundary change, and a separate
mechanical transition of this section and that coordinator. This dormant
campaign grants no connected action; the current foreground D0 and separately
activated lanes keep their own authority and limits.

The first separate coordinator unit now exists only as the dormant H0
journal/state-machine candidate
`workspace/public/src/scripts/revalidation/s20plus_g986n_autonomous_research_coordinator_h0.py`.
It models the fixed guard, canonical opening/session chain, exact empty
Download baseline, entry/arrival/payload-free-return ordering, two-scope
counters, return reservation, fresh post-effect health, and pre-F1 terminal.
It has no observer, command backend, live action integration, or mechanical
activation path and therefore grants no connected authority. Independent
exact-byte review returned `PASS_GO` for this dormant H0 journal model and its
status was mechanically rotated to `PASS_GO_NOT_ACTIVE`; all activation and
live-integration flags remain false. Exact D0/read evidence, reboot/return
execution, child-session lifecycle, reporting-cut recovery, a new independent
live-integration review, and a later binding rotation remain required.

The first exact public-health consumer closure is
`workspace/public/src/scripts/revalidation/s20plus_g986n_autonomous_health_h0.py`.
Independent review returned `PASS_GO` and its status is
`H0_AUTONOMOUS_PUBLIC_HEALTH_PASS_GO_NOT_ACTIVE`. It binds the six-command
inventory transcript, exact target/build, hashed serial/topology/boot,
stable Android, enforcing SELinux, shell identity, and zero other-target
commands. It remains render-only: durable evidence, campaign accounting,
coordinator consumption, control actions, and activation are not implemented.

The separate public-health read-leaf coordinator is exact-byte qualified only
as `H0_AUTONOMOUS_PUBLIC_HEALTH_READ_LEAF_PASS_GO_NOT_ACTIVE` at
`workspace/public/src/scripts/revalidation/s20plus_g986n_autonomous_public_health_coordinator_h0.py`.
It may model only the initial attended session's ordinal-1 lease and a
permanently parked completion. It admits no control or terminal successor and
leaves the base coordinator and qualified evidence source unchanged. Its
evidence reservation covers the exact 19-file set; eight excluded structural
JSON nodes are separately bounded by per-node limits and one 48-KiB aggregate
in both scopes. The final source SHA-256 is
`e2952245bf4433044fae12ff8114ee9ff4239cbacd173a83cdc5a3dfcfa3d2c6`
and the test SHA-256 is
`2f322e064e9f120fc04f019f5244448814a30665698fab9ab3b30d5f74fc72ab`;
46 focused and 140 aggregate tests pass. Trusted writer/clock, durable
cross-root order, execution integration, and activation remain absent. Every
live/mechanical/integration flag is false, so this paragraph grants no
campaign, connected read, standing consent, or device authority.

The separate self-contained recovery-v1 source is qualified only as
`H0_PUBLIC_HEALTH_RECOVERY_V1_STORE_SCANNER_PASS_GO_NOT_ACTIVE` at
`workspace/public/src/scripts/revalidation/s20plus_g986n_autonomous_public_health_recovery_v1.py`.
Its final source SHA-256 is
`6186221593b3778475bf3b1ac4bd28bfe013534793eca4ce5fbe0007be8eb0c3`,
normalized SHA-256 is
`1b769167018a2a08e71e67adc00c20148eb4e0a11a6c428bf8fc82b517533b5d`,
and focused-test SHA-256 is
`620d807c8038c145e738d08f4d05ca10e8e8a65e8c7881ecfc1cef8d69a50978`;
76 focused and 216 aggregate tests pass. This qualifies only its embedded
parser, unbound manifest model, inactive three-root scanner/store primitives,
and conservative cut classifier. `RECOVERY_V1_QUALIFIED`, scanner, writer,
finalizer, re-emission, manifest, contract, and live gates all remain false;
the immutable loader and finalizer are qualified separately below. No private bundle,
recovery authority, campaign, connected command, or device authority exists.

The separate immutable-loader and self-contained-finalizer H0 subset is
exact-byte qualified only as
`H0_PUBLIC_HEALTH_RECOVERY_LOADER_V1_PASS_GO_NOT_ACTIVE` and
`H0_PUBLIC_HEALTH_RECOVERY_V1_FINALIZER_PASS_GO_NOT_ACTIVE` at
`workspace/public/src/scripts/revalidation/s20plus_g986n_autonomous_public_health_recovery_loader_v1_h0.py`
and
`workspace/public/src/scripts/revalidation/s20plus_g986n_autonomous_public_health_recovery_v1_finalizer_h0.py`.
The loader is 35,315 bytes at SHA-256
`a210944447dc33b7593b42ba5c46cde9561c9449e8981523b468a4121c4284cc`
with normalized SHA-256
`8df4dc534a1d4e9ac1a73867151e4bfcf2450a52283a281c7091d9c47e1e09cc`.
The finalizer is 162,875 bytes at SHA-256
`94f6022aebcdc63bcad08757f493349d2e4b198610a367e72181a65694321f0b`
with normalized SHA-256
`38cb154e526e8a1a3ad38f8c857f03668f92fedced786745f5e8e85d91e21dac`;
its derived unbound manifest is 7,669 bytes at SHA-256
`51931dd9a084e1c7ae8d674681d34be7bd2f50b32d8c0b84b2842d51749df593`.
The loader and finalizer tests passed 21/21 and 26/26 respectively, and the
eight-suite autonomous aggregate passed 263/263. Independent exact-byte and
cut reviews returned `PASS_GO` with HIGH/MEDIUM/LOW `0/0/0`.

This H0 finalizer can model exactly one no-replace missing-node publication per
invocation from a fully revalidated retained chain: lease mirror, health,
deterministic result, or permanently parked completion. Re-emission is a
sanitized repeatable zero-write envelope. A command-6 receipt time is only a
logical completion lower bound; reporting-cut time, expiry, and drift remain
unproved. The loader verifies exact no-follow private core/manifest bytes under
the fixed lock before compiling them and caps its own source read at 64 KiB.
Direct core execution is not authority. The original store/scanner bytes above
remain unchanged.

Every loader operational-qualification/identity/operation/future-runner/contract/
mechanical/live gate and every finalizer qualification/scanner/writer/
publication/finalizer/re-emission/manifest/contract/live gate remains false.
The future-runner binding is unbound, no private bundle is installed, and the
current scanner still rejects future `opening-v1` and `campaign-binding.json`.
Therefore this qualification grants no recovery operation, campaign,
connected command, standing consent, or device authority. The exact report is
`docs/reports/S20PLUS_G986N_AUTONOMOUS_PUBLIC_HEALTH_RECOVERY_LOADER_FINALIZER_V1_H0_2026-08-31.md`.

The separate campaign-v1 Phase-A artifact model is exact-byte qualified only
as `H0_AUTONOMOUS_PUBLIC_HEALTH_CAMPAIGN_V1_MODEL_PASS_GO_NOT_ACTIVE` at
`workspace/public/src/scripts/revalidation/s20plus_g986n_autonomous_public_health_campaign_v1.py`.
Its final source is 92,607 bytes at SHA-256
`43edcfc5bf2c69f96bcef015f305d38be9c310dd92371a2a942e075261dfa8e2`,
with activation-normalized SHA-256
`be1f73de763b7fcce8e1b74da23cb662244b7b1de9bcbb862ffa59c5c296e773`;
its 39,772-byte test is SHA-256
`1ba2d127e02cf950ebd8deac6e618329eea6d1d86f9ec8eb69aa4ea6a8fe2b27`.
Focused validation passed 32 methods/37 cases. The canonical nine-suite
autonomous aggregate passed 295 tests; adding the 13-test routine-D0 suite
produced a ten-suite 308-test pass. Independent exact-byte and status-rotation
reviews returned `PASS_GO` with HIGH/MEDIUM/LOW `0/0/0`.

This qualification fixes only a planned two-phase transcript, canonical
opening/forward artifacts, logical receipt-chain cap, storage closure, and
non-authorizing cut model. Both executors and the unforgeable same-process
handoff are absent; the 12 host and six selected-target command counts are
plans only. Actual opening-to-read freshness, attended request, activation
binding, ADB-server provenance, USB generation, trusted clock, durable cut
content, process capability, finalizer resume, cross-code coordination,
private recovery binding, scanner/finalizer grammar rotation, contract,
mechanical activation, and live authority all remain unproved or false.
Durable nodes grant zero commands, and even forced true gates reach only an
unimplemented stub. The exact report is
`docs/reports/S20PLUS_G986N_AUTONOMOUS_PUBLIC_HEALTH_CAMPAIGN_V1_PHASE_A_H0_2026-08-31.md`.

The cross-code start-interlock fixture protocol is exact-byte qualified only
as `H0_AUTONOMOUS_PUBLIC_HEALTH_START_INTERLOCK_V1_MODEL_PASS_GO_NOT_ACTIVE` at
`workspace/public/src/scripts/revalidation/s20plus_g986n_autonomous_public_health_start_interlock_v1_h0.py`.
Its final source is 33,130 bytes at SHA-256
`f75c9980b044b4e51748fe92d7ed7e0558a11e8417cba257e7ad36cff77aa7d9`,
with activation-normalized SHA-256
`52e7ad159f6875f2367f0eeeaf6a05024c36bb0e3a7c76745defde79852d1e5d`;
its 33,156-byte test is SHA-256
`03acdaa34619304152fdf743ca46f60775f00992b0a46c00ab80b3e4d36c9b8b`.
Focused validation passed 46/46 and the ten-suite autonomous aggregate passed
341 tests. Independent exact-byte and status-rotation reviews returned
`PASS_GO` with HIGH/MEDIUM/LOW `0/0/0`.

This qualifies only temporary-directory fixture behavior: an exact held
leaf-root directory `LOCK_EX|LOCK_NB`, strict modeled `EMPTY` or fully parked
admission, and shared-action-guard absence under the lock. The public-health
`coordinator.lock` remains recovery-only, and modeled owned continuation or
recovery bypass grants no new start, command, replay, or recovery authority.
Fixed real-root reopening, the exact production scanner, runner-owned guard
publication, every D0/D1/F1/R1 integration, legacy-process quiescence,
contract, mechanical activation, and live authority remain unimplemented or
false. The exact report is
`docs/reports/S20PLUS_G986N_AUTONOMOUS_PUBLIC_HEALTH_START_INTERLOCK_V1_H0_2026-08-31.md`.

The separate runtime-primitives source is exact-byte qualified only as
`H0_AUTONOMOUS_PUBLIC_HEALTH_RUNTIME_PRIMITIVES_V1_PASS_GO_NOT_ACTIVE` at
`workspace/public/src/scripts/revalidation/s20plus_g986n_autonomous_public_health_runtime_v1_h0.py`.
Its final source is 85,645 bytes at SHA-256
`f6644edc1f8eee80e6f9fc5e7623c96b8e58de23312e71607e51a4658d67652f`,
with activation-normalized SHA-256
`12b993c199a104c2c0f1bdb9706c179005292971428ef26317442e600eb89ac2`;
its 79,428-byte test is SHA-256
`69b90ff55e3a4e7b48f346b9a452c1227dca345e6d334b4e443e6faeef53a403`.
Focused validation passed 64/64 and the eleven-suite autonomous aggregate
passed 405 tests. Independent exact-byte and status-rotation reviews returned
`PASS_GO` with HIGH/MEDIUM/LOW `0/0/0`.

This qualifies only the inactive source primitives for exact held-file ADB
execution, preexisting-server continuity detection, bounded clock and USB
generation ownership, direct-child cleanup, and a process-local one-shot
state object. Concrete host observers are import-reachable fixtures and Python
privacy is not authority. No closed executor call graph or journal integration
exists. ADB server autostart is detected after drift but not prevented; the
no-autostart transport remains an explicit blocker. Every execution,
same-process integration, target/cross-code, contract, mechanical, and live
gate remains false. The exact report is
`docs/reports/S20PLUS_G986N_AUTONOMOUS_PUBLIC_HEALTH_RUNTIME_PRIMITIVES_V1_H0_2026-08-31.md`.

The separate terminal-continuity adapter is exact-byte qualified only as
`H0_AUTONOMOUS_PUBLIC_HEALTH_TERMINAL_CONTINUITY_V1_MODEL_PASS_GO_NOT_ACTIVE`
at
`workspace/public/src/scripts/revalidation/s20plus_g986n_autonomous_public_health_terminal_continuity_v1_h0.py`.
Its final source is 40,593 bytes at SHA-256
`134c674d4ddfafae958436a011956e144214fc896cb67070bdc4c88e72f610ad`,
with activation-normalized SHA-256
`bba10951e24e798c57d4db103f9d591a09d495c753f106ca144b3b90d923095a`;
its 36,623-byte test is SHA-256
`4d23a89a3526dd83d8af49efdc0f859328cfc1c8b351b33cc0889344a64010d2`.
Focused validation passed 41/41 and the twelve-suite autonomous aggregate
passed 446/446. Two exact post-correction reviews independently returned
`PASS_GO` with HIGH/MEDIUM/LOW `0/0/0`.

This H0 model adds one exact `terminal_continuity` field: null on opening
receipts 1–5 and a fixed schema/clock/server/USB object on receipt 6. It hashes
the previous complete extended receipt, strips the extension through the exact
Phase-A validator, authenticates the retained 19-file set, derives the serial
only from command-2 inventory, and derives a sanitized recovery-input envelope
only from `(intent_raw, evidence)`. It exact-loads the frozen runtime solely to
enforce the Linux USB rdev mapping. It does not authenticate shared-guard
absence or a usable source identity, and explicitly leaves runtime-owner
observation false. Recovery loader/core/manifest identities are declarative
pins only; no private bundle is opened or proved.

All 14 gates, opening-result/campaign-binding/loader integration, executor,
target/cross-code coordination, contract, mechanical activation, and live
authority remain false. The scanner/finalizer still rejects this future
grammar. The ADB no-autostart/host-kill blocker also remains open. This unit
grants no campaign, recovery invocation, connected command, standing consent,
or device authority. The exact report is
`docs/reports/S20PLUS_G986N_AUTONOMOUS_PUBLIC_HEALTH_TERMINAL_CONTINUITY_V1_H0_2026-08-31.md`.

The separate restricted-ADB-proxy artifact is exact-byte qualified only as
`H0_AUTONOMOUS_PUBLIC_HEALTH_ADB_PROXY_V1_MODEL_PASS_GO_NOT_ACTIVE` at
`workspace/public/src/scripts/revalidation/s20plus_g986n_autonomous_public_health_adb_proxy_v1_h0.py`.
Its final source is 46,477 bytes at SHA-256
`18993008de3c236211c11de2756dc9b05424d9704cfdcb9c02f3cf70e9e29d92`,
with activation-normalized SHA-256
`8878c5e39f2d34ea90707bf81697aed119db1fdf3141807b56c81480fbe1c8c9`;
its 30,975-byte test is SHA-256
`058977bc8cb16cdf28af3ae2a4828e0eab035caa5d2a6177e788df8efd7f568e`.
Focused validation passed 40/40 and the thirteen-suite autonomous aggregate
passed 486/486. Two independent final reviews returned `PASS_GO` with
HIGH/MEDIUM/LOW `0/0/0`.

This qualifies only an inactive post-run protocol/relay audit model. It fixes
the exact ADB 34 local `0029` version response, per-ordinal allowlist,
`host:tport:serial` plus nonzero eight-byte transport ID and same-connection
exec sequence, fixed Phase-A snapshot escaping, exact response relay, and
server/child/accepted-peer/held-FD composition. It rejects modeled
`host:kill`, `host:start-server`, unknown services, and reconnects before an
accepted forward event. These are caller-constructed normalized trace objects,
not a live observer or causal enforcement proof.

All 17 gates remain false. The exact pins are declarative, and the concrete
AF_UNIX proxy, incremental fragmentation-safe parser/emitter, response stream,
seccomp BPF/install/failure path, FD-reuse closure, ADB child compatibility,
executor, journal/evidence, same-process handoff, target/cross-code
coordination, recovery integration, contract, mechanical activation, and live
authority are absent or unproved. Proxy absence can still trigger a local ADB
launch attempt until the filter is concretely installed. This unit grants no
connected command, campaign, recovery, standing consent, or device authority.
The exact report is
`docs/reports/S20PLUS_G986N_AUTONOMOUS_PUBLIC_HEALTH_ADB_PROXY_V1_H0_2026-08-31.md`.

The separate pure incremental-parser artifact is exact-byte qualified as
`H0_AUTONOMOUS_PUBLIC_HEALTH_ADB_PROXY_INCREMENTAL_V1_MODEL_PASS_GO_NOT_ACTIVE`
at
`workspace/public/src/scripts/revalidation/s20plus_g986n_autonomous_public_health_adb_proxy_incremental_v1_h0.py`.
Its final source is 33,817 bytes at SHA-256
`f956bc65a5e7abedd2f57ab8fa723275be1e7d6fb2b4ae86295de947c42f3f05`,
with normalized SHA-256
`ec1dcd8236f6778bdf6994b5d1a9a26132e95d92d9ce8955cfba08122c95a2cc`;
its 28,068-byte test is SHA-256
`6786cda31d30813e6243ac8189a9f0802b455aa478656456a489f743e2c31cce`.
Focused and committed proxy-audit validation passes 33/33 plus 40/40.

This model accepts only one caller-selected immutable typed transcript. Its
first pass validates the complete ordinal closure without constructing an
emission; only a success-only second pass derives a fresh frozen emission
tuple. Three earlier mutable-sink/reducer candidates remained `NO_GO` until
caller sink, owner, session, duplicated ledger, arbitrary service reducer, and
failure-traceback partial-emission surfaces were removed. Final independent
review returned HIGH/MEDIUM/LOW `0/0/0`. Acceptance authenticates only the
supplied model bytes, not a real wire observation. All 23 operational gates
remain false; there is no socket, peer, relay, process, ADB child, server
binding, journal, executor, integration, campaign, or device authority. The
exact report is
`docs/reports/S20PLUS_G986N_AUTONOMOUS_PUBLIC_HEALTH_ADB_PROXY_INCREMENTAL_V1_H0_2026-08-31.md`.

The separate exact-host seccomp artifact is qualified as
`H0_AUTONOMOUS_PUBLIC_HEALTH_ADB_SECCOMP_V1_PASS_GO_NOT_ACTIVE` at
`workspace/public/src/scripts/revalidation/s20plus_g986n_autonomous_public_health_adb_seccomp_v1_h0.py`.
Its final source is 47,577 bytes at SHA-256
`0c5ee2a7c293dd9c04d152945e29a7f5c278bce6f7960cfdc19979d8fc79d23e`,
with normalized SHA-256
`cf041861841f79d9fe158f4c650b27d5b596aff9cea26acb68e66e5a3eabe3e6`;
its 30,103-byte test is SHA-256
`d8ab5ea91385375c5af28b562869a1125cd56fbdca339e21902f44317e7a0db7`.
The deterministic 53-instruction, 424-byte classic-BPF program is SHA-256
`6f2e13a14ff7e17668fa6501535dc097960e5b1d02a83b7443d3ea86e103aaa5`,
and focused validation passes 42/42.

The filter is an inactive x86-64 launch-prevention model, not a general
sandbox. It kills architecture mismatch, traps the complete x32 namespace
before default allow, traps native bind/listen/process creation/path exec, and
compares only the five raw execveat argument values for one held-fd transition.
Classic BPF cannot dereference the pathname, argv, or envp content, retain
one-shot state, or close post-exec fd/address reuse; exact executor-owned
pathname/argv/environment bytes, ADB compatibility, process-death behavior,
production installation, and composition remain unproved. Two independent
`NO_GO` findings for x32 default-allow and omitted argv/env content visibility
were corrected before final HIGH/MEDIUM/LOW `0/0/0` review. All 17 operational
gates remain false. The exact report is
`docs/reports/S20PLUS_G986N_AUTONOMOUS_PUBLIC_HEALTH_ADB_SECCOMP_V1_H0_2026-08-31.md`.

## Magisk bootstrap F1

Status: **BINDING - ATTENDED BOOT-ONLY F1 ACTIVE**

The target-specific bootstrap process is implemented by
`workspace/public/src/scripts/revalidation/s20plus_g986n_magisk_bootstrap_f1.py`.
The Download product/topology correction passed review, but the first approved
execute then failed before candidate intent because it required ephemeral USB
inode/devnum equality across prepare and execution. A proposal to accept any
fresh generic matching Download endpoint was rejected because it could transfer
the approval to another device on the same port.

The current active correction starts prepare only from an exact healthy,
root-absent Android target. It first records an empty Download-endpoint
baseline, then records the exact hashed serial, Android topology, and boot ID in
a durable no-replay intent before one `adb reboot download`. It requires the
exact Download profile and paired-controller topology to appear after that
baseline in the same guarded invocation. Only after that observation does it
bind the observed Download character-device identity and emit an approval.
Execute treats path, endpoint hash, `st_dev`, inode, `st_rdev`, topology, and
USB profile as the stable session identity; mutable `ctime_ns` is observational
only. It refreshes the complete identity immediately before Odin and requires
that exact fresh value at dispatch. A change to any stable field is recorded as
durable
candidate re-enumeration evidence and sends no Odin transfer. It may continue
only through the attended `--confirm-candidate-endpoint` handoff with exact
token `S20PLUS-G986N-CANDIDATE-ENDPOINT-REENUM-CONFIRM`; that handoff observes
the recorded endpoint once, binds it, and permits the sole candidate transfer.
Any further replacement, missing observation, or identity ambiguity fails
closed. Physical recovery remains a separate two-step attended rollback
handoff. This correction passed an independent `PASS_GO` review with no
unresolved finding. `F1_ACTIVE` is true, but activation creates no run
approval; each run still requires a fresh connected prepare, exact approval,
and attendance.

The 2026-08-14 P1 correction additionally permits one exact pre-candidate run
prepared by runner SHA-256
`5200a4bff71f0f8996530497354ddee07c5efbd9c70be5ac7c7f92c77fc4c4d5`
to continue only after a durable runner-rotation receipt is written before
candidate intent. It does not permit a second candidate attempt or a different
path/inode/device/topology/profile.

### Generic pre-candidate abort

Status: **BINDING - ACTIVE**

The `--abort-pre-candidate` path is owned by the existing guarded F1
run; it never creates or bypasses a second shared guard. It is eligible only
after the exact Android-to-Download transition completed and while candidate
intent, candidate result/raw output/observation, endpoint confirmation,
rollback intent/result/raw output, and every partition-transfer receipt remain
absent. It validates the exact prepared target, artifacts, helpers, transition,
and either the current reviewed runner closure or the one reviewed compatible
closure named by the implementation.

If the exact S20+ is already in healthy normal Android, the path performs only
bounded exact-target health reads, requires serial/topology continuity and a
changed boot ID, writes a durable terminal receipt, and releases the owning
guard. If the phone remains in Download mode, a current attended direct request
permits one payload-free `/usr/bin/odin4 --reboot -d <endpoint>` under that same
guard. The endpoint must retain the prepared profile/topology and is pinned
immediately before dispatch. No `-a`, AP, BL, CP, CSC, PIT, archive, or other
payload option is accepted. The payload-free command is no-replay; a later
invocation may only observe exact Android health and finalize it.

The partition-transfer count is always zero. Any candidate/rollback evidence,
foreign or ambiguous endpoint, malformed journal, unhealthy Android return, or
uncertain payload-free dispatch retains the guard and grants no retry or flash
authority. Independent review returned `PASS_GO` with no unresolved finding. A
current direct operator request authorizes one invocation for the exact owning
guarded run; it grants no candidate, rollback, or partition-transfer authority.

The reviewed dormant implementation SHA-256 was
`81ac97471d4155a35cbb2fe98a4c81d98b63da0cd81b1019dd2a91e5806db93b`;
its normalized SHA-256 was
`c8c95150be76e7cde100db23a47a9fc30bc8fb836e1e92a44bcd94771f78c43e`.
Mechanical activation changed only the capability constant and reviewed hash.
The active implementation SHA-256 is
`11ca8aaef183e76c6eeec1a43e75b00bbc14e4b51650e3122c8f4bbdfdc8799f`;
its normalized SHA-256 is
`457c6c9c06a70b431a0c352d7707c1d421bbe89f190667eb2eab608cab49c57e`.
The closure refresh binds shared `device_action_f1_v2.py` SHA-256
`4e61a7511cc2ed103d1cac4d1afdd2c91d6edc41e30d9bc2832229286d9ee290`;
the added P3.18 branches are S22+-specific and leave the S20+ classifier call
surface unchanged.

The current recovery correction is limited to a candidate already transferred
exactly once by the reviewed predecessor runner. Its Odin raw output reports a
completed transfer and the pre/post USB character identity differs only in
`ctime_ns`, while the predecessor conservatively persisted an uncertain
classification and timed out before Android observation. Recovery accepts that
historical state only with the exact predecessor runner receipt, the complete
candidate intent/result/raw/observation journal, and a durable no-replay
recovery-continuation receipt. It then permits one fresh exact Android health
and bounded root observation, records `candidate-late-observation.json`, and
continues directly to the already-mandatory stock boot rollback. It never
replays the candidate. Any stable endpoint field drift, malformed evidence,
target/boot identity mismatch, or rollback uncertainty retains the guard.

The reviewed handoff surface is `--confirm-rollback-mode`. The arm token is
`S20PLUS-G986N-PHYSICAL-ROLLBACK-ARM`; it records the empty baseline and does
not dispatch Odin. The confirm token is
`S20PLUS-G986N-PHYSICAL-ROLLBACK-CONFIRM`; it accepts one exact endpoint once,
binds the physical-handoff evidence, and permits only the stock rollback
transfer. There is no automatic wait or generic endpoint fallback.

The named prior run that completed only the initial Download transition may be
closed once, and only, with `--close-pre-candidate`. It is pinned to binding
`dfb6aab5ebfcc88aa516e0463b79cb5458abf26c54177a7a1f6a6fd9d3e734f4`, requires
the exact six-node transition journal with no candidate/rollback/raw transfer
evidence, and performs a fresh exact Android health/root-absence read. It
requires the exact serial/topology and a changed boot ID after the recorded
Download transition before writing its durable close receipt and releasing the guard. This is a host
repair for that named run, not a retry or standing recovery authority.

The current endpoint-uncertain run has a separate one-shot
`--close-endpoint-uncertain` host repair bound to approval
`9bc9b25e4299126b239541b7808135ea5a55367543b44dc2fa5ba787a60b80d9`. It
requires the exact seven-node journal plus `events/`, the endpoint-uncertain
result, no candidate/rollback/raw evidence, exact serial/topology continuity,
a changed boot ID, and fresh root absence. It writes the durable close receipt
before releasing the guard and never retries endpoint discovery or invokes
Odin.

Status: **PASS_GO - EXACT HOST-ONLY PRE-EFFECT ABANDON ACTIVE**

The exact host-only pre-effect abandon finalizer may close only the named old
prepared run bound to runner SHA-256
`d2447b21b1ab22b4def7ae309220d508e66b9de6064cc5fde702870758322976`
when its directory contains only `prepared.json` and the ordinal-zero prepared
event, with no candidate/rollback intent, raw transfer log, result, or other
evidence. It writes a durable zero-effect abandonment receipt before clearing
the shared guard. Any extra node fails closed.

This is one attended experiment with two fixed private AP files.
Each AP is a deterministic TAR+MD5 archive containing only one canonical
regular member named `boot.img.lz4`. The candidate is `25,835,561` bytes with
SHA-256 `1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2`;
the stock rollback is `25,671,721` bytes with SHA-256
`48a11265a6730a6ab842b07f63cffe9cbdf1582a919b02abdaf1d2b9a2e0bd6b`.
No BL, CP, CSC, recovery, vendor_boot, DTBO, VBMeta, super, persist, userdata,
or other partition payload is accepted.

The fixed state machine pins the exact Download endpoint, artifacts, tools,
transition evidence, and reviewed helper closure; accepts one fresh exact
approval for one candidate boot transfer; observes root only on the exact
normal-Android target; and then requires one stock-boot rollback in the same
approval whether root was proved or not. Terminal health requires completed
rollback transfer, exact Android identity and health, and root absence. The
experiment deliberately leaves Magisk non-persistent.

Candidate and rollback intents are durable before their respective Odin
sessions and each transfer has exactly one attempt. Missing or uncertain
outcomes never permit candidate replay; after rollback intent, rollback replay
is also forbidden. The fixed guard remains through any unresolved state and is
removed only after healthy stock return. A Download-mode timeout parks for the
attended physical recovery path. Raw logs and identifiers remain private and
public results report zero commands to S22+, A90, and other targets.

This capability grants no native-init, TWRP, recovery write, arbitrary Odin,
arbitrary artifact, or resident-root authority.

## Magisk resident boot F1

Status: **BINDING - ACTIVE**

The proposed resident process is implemented separately by
`workspace/public/src/scripts/revalidation/s20plus_g986n_magisk_resident_f1.py`.
It reuses the already-qualified exact target, Download transition, Odin
transport, fixed Magisk-patched boot candidate, and fixed stock-boot rollback.
It changes only the terminal policy: a healthy exact-target Android boot with
bounded `uid=0(root)` proof keeps the candidate boot installed instead of
performing the bootstrap runner's mandatory stock rollback.

The fixed target is `SM-G986N` / `y2q` / `y2qksx` /
`G986NKSS8IYC2`. Candidate SHA-256 is
`1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2`;
failure recovery is limited to the fixed stock boot SHA-256
`48a11265a6730a6ab842b07f63cffe9cbdf1582a919b02abdaf1d2b9a2e0bd6b`.
Each has one attempt, candidate replay is forbidden, and no non-boot payload is
permitted. Successful resident completion records one candidate transfer,
zero rollback transfers, exact serial/topology continuity, a changed boot ID,
and Magisk root proof before releasing the shared S20+ guard.

The operator-observed first-boot behavior makes a factory reset a likely part
of this exact campaign. A fresh run approval therefore contains the literal
`DATA-RESET-ACCEPTED` hazard acknowledgement and binds it into the prepared
manifest. If Android does not return rooted after the candidate transfer, the
runner parks without rollback or replay. After an operator-performed recovery
factory reset and Android setup/USB authorization, `--finalize-resident`
performs only bounded exact-target health and root reads; it releases the guard
only if the same target returns with a changed boot ID and Magisk root.
The receipt names this only as `late_boot_finalization`; it does not claim that
a factory reset was machine-observed.

If resident root cannot be proved, recovery is an explicit attended two-step
physical Download handoff. The arm step requires an empty Download baseline;
the confirmation step permits exactly one fixed stock-boot transfer. A stock
first-boot reset may likewise be followed only by the read-only
`--finalize-stock` health/root-absence closure. Candidate or rollback outcome
uncertainty never permits replay. `--abort-pre-candidate` is available only
before candidate intent and closes only after exact healthy stock Android and
root absence are observed.

The reviewed dormant runner was 41,140 bytes with SHA-256
`3141fe6eea3fae7844715df3a6b3304e176cd608de446f382d570da643cb19e7`
and normalized SHA-256
`73388d9ba786ae9d73fe577ed5e5e202a1879de99ee5a947b051a0f76a0ebe88`.
Mechanical activation changed only the capability constant and its reviewed
identity. The active 41,139-byte runner SHA-256 is
`226842be1c5a32dd72e4af3f5d4e9936a2d389489ce09f1d904b56e955b99a22`;
its normalized SHA-256 is
`d9a47bbc6627fbfc2f57ee18952c5d9524527c23978873ea541e04c7617c8fdc`.
`RESIDENT_F1_ACTIVE` is true. Activation grants the capability only; it creates
no run, approval, transfer, reset, or recovery action.

If prepare records an initial Download intent but fails before `prepared.json`,
the shared guard deliberately remains unresolved and this capability has no
automatic finalizer for that partial state. It is a conservative stranded
state: do not delete the guard or retry. Return the phone manually and qualify
a separate exact host-only repair before any later run.

Independent review returned `PASS_GO` for the exact dormant closure with no
unresolved finding. Mechanical activation changed only the capability
constant, reviewed identities, registry/status wording, and their exact test
assertions; the post-activation S20+ aggregate passes 155/155. A fresh prepare,
its emitted `DATA-RESET-ACCEPTED` approval, and attendance remain mandatory.

## N1 exact privileged root-data transaction

Status: **BINDING - ACTIVE R1 CAPABILITY; LAST N1 RUN RECOVERED INTENT-ONLY/DISABLED ROOTED HEALTHY**

The reviewed active capability is implemented by two exact runners:

- `workspace/public/src/scripts/revalidation/s20plus_g986n_native_canary_r1.py`;
  and
- `workspace/public/src/scripts/revalidation/s20plus_g986n_native_canary_stock_recovery_r1.py`.

Both activation constants are true. This section specializes and activates the
common R1 invariants only for the exact operator-owned `SM-G986N` / `y2q` /
`y2qksx` / `G986NKSS8IYC2` target. Existing resident Magisk root is a
precondition only. It does not itself authorize `su`, `/data/adb` mutation,
module installation, cleanup, reboot, or stock transfer. Activation creates no
run or approval; each use still requires fresh connected preparation, its
emitted exact approval, and operator attendance.

The active root-data runner is 223,363 bytes at SHA-256
`63e58f99b06275ed0d1eeacc5d87dbb7fdc1a9f471fcd7645f447345b23a3b52`
and normalized SHA-256
`39cdf9eda1eb4fa8240bab49c1a45fdf54b63431908fd6721cdde2453e77544c`.
The active stock-recovery runner is 61,312 bytes at SHA-256
`b029afc3d4a899e4d83304773f8405519bacdb02de742de015a52c97689cc2a6`
and normalized SHA-256
`0bb7eab8a87d11758dac20103ede5ac16c5acbdf3cbc3b511cb30842c4f29f2d`.
These values identify the active capability. They do not identify a prepared
run, approval, target session, or device action.

One attended run prepared under the predecessor active identity consumed its
sole install attempt. Its complete rc-0/empty-stderr transcript was initially
rejected only because the host grammar omitted Magisk v30.7's preceding
system-as-root line. The reviewed no-install continuation then passed the
separate post-install tree audit and performed the first reboot without
reinstalling. The canary wrote its exact intent but no result; that reboot was
not replayed. The preauthorized Android-root recovery created the one disable
marker, performed one recovery reboot, proved the exact target rooted and the
module disabled in `intent-only` state, removed the owned staged inputs, and
released the guard. Terminal verdict is
`RECOVERED_S20PLUS_G986N_NATIVE_CANARY_N1_DISABLED_ROOTED_HEALTHY`.
Stock/Odin attempts were zero and installation/reboot replay remains forbidden.
The exact incident and reviewed continuation are
recorded in
`docs/reports/S20PLUS_G986N_NATIVE_CANARY_R1_INSTALL_TRANSCRIPT_INCIDENT_2026-08-16.md`.

The only proposed payload is the canonical data-only Magisk module ID
`s20plus_native_canary`: ZIP size `598551`, SHA-256
`e06c88c3a1c029658160b974bc5938acc1f89ab68ea9a7d7d7169d5bd51525a2`;
static binary size `597720`, SHA-256
`38e14e6f54374fc98604bdd61e50922ce9bff1c96feae7572221be548902066c`.
The finite persistent root-data surface is exactly the runner-owned state tree
`/data/adb/s20plus-native-init/n1` plus the Magisk-managed module trees
`/data/adb/modules_update/s20plus_native_canary` and
`/data/adb/modules/s20plus_native_canary`. The only staging namespace is the
fixed non-shared shell-private directory
`/data/local/tmp/Codex-S20Plus-N1-e06c88c3a1c0`, claimed direct shell:shell
`0700`; its ZIP and binding are direct shell:shell `0600` regular files with
link count one. No normal shared-storage pathname is part of R1. Paths, module
ID, bytes, and root command strings are constants. Magisk's own source-pinned temporary
installer paths are not caller-selectable and are not terminal owned state.
The CLI allocates its run directory and later accepts only its closed-grammar
`run-id`; no CLI parameter can provide a path,
module/package ID, executable, property, service, mount, credential, or shell
fragment.

Fresh preparation requires exact healthy rooted Android, stable target
identity, Magisk `30.7:MAGISK:R` / `30700`, no canary module or state/stage
namespace, zero pre-existing modules, and an absent `modules_update` tree.
`/data/adb/modules` must be a direct root-owned `0755` directory with exact
top-level count zero. This deliberately narrow zero-module baseline makes the
complete pre-existing module inventory finite; any unrelated module or pending
update rejects preparation instead of requiring a recursive third-party tree
manifest. One approval binds that state, the exact artifacts, three ordinary
reboots, one install, one exact disable marker, staged-input cleanup, and one
stock fallback. Every effect has a durable intent and one attempt; ambiguity
retains the shared S20+ guard and forbids replay.
Preparation prints one closed-schema result containing the allocated run ID and
its exact approval token. If output is lost after the guard is claimed, a
second `--prepare` invocation validates the sole guarded prepared-only journal
and re-emits the same values with zero device commands; it never allocates a
replacement run or approval.

A fixed install-closure probe may report only the ordered labels `magisk`,
`busybox`, and `util_functions`. Expected path/type or individual metadata/hash
read failures use a finite reviewed token vocabulary with raw command stderr
suppressed; all other output is malformed. Because ADB joins remote-shell
arguments without escaping, every fixed root script is shell-quoted as one
`su -c` argument before that join. The closure probe additionally verifies UID
0 inside that same quoted command before reading any path. A classified
incompatibility stops before Magisk version, inventory, guard publication,
staging, or any persistent effect and never grants a preparation retry. The
ADB behavior is pinned by the AOSP
[`client/commandline.cpp`](https://android.googlesource.com/platform/packages/modules/adb/+/7c2fd99d6ec7e0d2d977ba03cecc82375af1baad/client/commandline.cpp)
implementation. The 2026-08-16 preflight incident and its H0 corrections are recorded in
`docs/reports/S20PLUS_G986N_NATIVE_CANARY_R1_PREPARE_INCIDENT_2026-08-16.md`.
Those corrections changed only fixed command framing and failure
classification, not the CLI or authority surface; independent review qualified
each self-blocked candidate before a separate identity-only activation.
The later `unsafe-metadata` stop exposed a separate host expectation defect:
official Magisk v30.7 applies `0755` to the persistent `MAGISKBIN` tree in both
its flash and app direct-install paths. The independently reviewed correction
therefore requires exact `0755` for `util_functions.sh` through one shared
parser/validator table; it adds no command, path, effect, or retry authority.

The later install-transcript incident exposed one further host grammar defect.
Official v30.7 `mount_partitions()` emits
`- Device is system-as-root` on this exact target before the module title, so
the closed successful stdout grammar includes that line and still requires rc
zero, empty stderr, the exact remaining title/extraction lines, and no trailing
bytes. A candidate-only compatibility entrypoint is bound to exact predecessor
binding SHA-256
`89098a4190d3ab2a85ddf0efd8b12ffdd800f79cf4146b8302f8e23832cf1845`
and predecessor runner SHA-256
`35dfc7557c5c9e9b3e62d4865e81122572c57d0464997f4e2a35904a0b15432f`.
It must atomically bind the old and new runner receipts plus the exact install
result/stdout hashes before connected reads, records zero device effects and
`install_replay_permitted=false`, rebinds the same prepared Android boot before
any privileged read, and starts only at the read-only post-install tree audit.
It cannot stage or install. Missing or extra journal state, another binding,
another runner, another transcript, target/boot drift, or helper drift stops
before reboot. Independent review returned `PASS_GO` for candidate full
SHA-256 `e2725e77dc552384eedc669902e35790af940d15fc786240171b50cc608ea420`
and normalized SHA-256
`39cdf9eda1eb4fa8240bab49c1a45fdf54b63431908fd6721cdde2453e77544c`;
the separate identity-only rotation produced the active root-data runner above.

Staging and privileged install use distinct intents. Before the install intent
exists, an exact prepared-only run may be declined with zero device writes;
otherwise the only permitted finalizer proves the exact current same target,
healthy root, unchanged zero-module/Magisk baseline, and whether its boot ID is
the prepared or a later changed boot, removes only the exact staged ZIP/binding
or bounded partial regular bytes at those two fixed names if staging began,
records zero install attempts and an absent module, and releases the guard. Once
the install intent exists, the install attempt is consumed and only the disabled-rooted or
stock-recovery branches may close the run.

The ordinary shell transport first binds the host ZIP as a direct regular
link-count-one mode-`0600` input and the runner-created binding as a direct
regular link-count-one mode-`0400` input. It then claims the fixed non-shared stage as an
empty direct shell:shell `0700` directory, pushes only those ZIP and binding bytes,
makes both direct shell:shell `0600`/link-count-one files, and verifies their
exact size and SHA-256. After both pushes and immediately before the install
intent, the runner freshly rebinds the same Android serial/topology/boot,
Magisk version, and exact Magisk/BusyBox/`util_functions.sh` bytes; drift closes
only through the zero-install cleanup path. Immediately before the sink, the
fixed root command revalidates the same directory, exact two-member set,
ownership, modes, link counts, sizes, and hashes, then invokes exactly
`/data/adb/magisk/magisk --install-module` on that private-stage ZIP. Normal
apps and shared-storage writers cannot enter or replace this stage. A bounded
partial stage is removed by the consumed shell cleanup path; installation is
never repeated. A concurrent independently authorized writer with the same
shell UID is outside this lane and is an immediate stop. Because cleanup and
absence checks use the non-root shell owner, the same bounded cleanup remains
available after a stock/root-absent return. The only accepted interrupted-push
modes are the AOSP sync derivations from those bound host inputs: ZIP `0666`
and binding `0444`, plus each normalized completed mode `0600`. Magisk
v30.7's official installer extracts boot-mode modules into
`modules_update`, resets default file modes, and later promotes that directory
at boot, after which the official promotion code removes `modules_update`.
The proposed runner therefore requires that tree absent before install and
after promotion, and performs and verifies one additional
fixed `chmod 0750` only on
`modules_update/s20plus_native_canary/bin/s20plus_native_canary`; this is part
of the same preauthorized root-data effect, not a generic chmod surface. The
source authority is the official v30.7 tag commit
`e8a58776f1d7bdf852072ad0baa6eceb9a1e4aac`, particularly
[`native/src/core/applets.cpp`](https://github.com/topjohnwu/Magisk/blob/v30.7/native/src/core/applets.cpp),
[`scripts/util_functions.sh`](https://github.com/topjohnwu/Magisk/blob/v30.7/scripts/util_functions.sh)
and [`native/src/core/scripting.cpp`](https://github.com/topjohnwu/Magisk/blob/v30.7/native/src/core/scripting.cpp),
[`native/src/core/module.rs`](https://github.com/topjohnwu/Magisk/blob/v30.7/native/src/core/module.rs),
[`native/src/core/bootstages.rs`](https://github.com/topjohnwu/Magisk/blob/v30.7/native/src/core/bootstages.rs), and the documented
[`magisk --install-module` interface](https://github.com/topjohnwu/Magisk/blob/v30.7/docs/tools.md).
The native entrypoint redirects installer stderr to `/dev/null` before the
BusyBox shell, so the reviewed exact success grammar correctly requires empty
stderr even though `util_functions.sh` redirects unzip diagnostics to its
stderr. The same native entrypoint sets `umask(0)`: immediately after install,
the newly created `modules_update` parent and active-stub module directory are
therefore exact root-owned mode `0777`, while the update module root and `bin`
are `0755` and its regular payload files are separately mode/hash bound. After
promotion, the exact active module root and `bin` are `0755` and
`modules_update` is absent. Preparation also binds direct regular-file mode/owner/link/size/SHA-256
receipts for the on-device Magisk binary, BusyBox, and `util_functions.sh`, and
execution requires byte-identical receipts. Those receipts prove stable local
installer bytes and version, not upstream provenance by themselves.

Normal PASS requires exact direct directory modes/ownership and exact child
sets for the update, active, state-parent, and state trees; every regular file
has its exact mode, owner, link count, size/hash; then one exact canary result, a second boot with byte-identical
intent/result, the exact module `disable` marker, a third healthy rooted boot
with no canary journal change, unchanged unrelated module inventory, and
no-clobber namespace cleanup of only the two private staged files. The disabled module
and immutable on-device evidence remain; arbitrary module removal is not part
of this capability. Immediately before each reboot intent the runner freshly
rebinds the exact source boot, working root, prepared Magisk/helper bytes, and
the phase-specific module tree. The prepared, first, replay, disabled,
Android-recovery, and stock-terminal return boot IDs form a non-repeating
ordered history; a reused earlier ID is malformed evidence and sends no new
reboot or terminal release.

All host journals use bounded no-follow reads, exact key sets, strict JSON
types, duplicate-key rejection, no-clobber publication, and file/directory
fsync. The R1 owners build each record in an unnamed same-directory inode,
file-fsync it, and publish it with an atomic no-replace link before directory
fsync, so a final name is absent or contains the complete value and never a
partial JSON prefix. A result-write cut after an intent is `uncertain-consumed`: it cannot
authorize replay, but exact partial command evidence and an exact canary
intent-only read remain valid inputs to recovery. A cut after the canary intent
read may fetch and atomically publish only the missing fixed result read; a
result without its preceding intent remains malformed. A partial final
read-only audit may be repeated only as a read and published as one atomic
zero-effect resume receipt whose source-prefix set is exact. A durable branch-specific
`terminal-input.json` precedes cleanup, including the stock branch's exact
transfer classification, health receipt, and pre-cleanup root-absence receipt.
The named terminal finalizer can derive
that input from a complete branch journal, accept a consumed partial cleanup
only after an accessible shell-private staging parent and staged-input-absence proof,
publish a missing terminal, or validate an existing terminal and release its
leftover guard without a device command. Every other terminal publication
repeats current exact target/root and branch-state reads.
The terminal-only path revalidates only the runners/parsers and immutable
journal needed for that terminal: it may release a leftover matching guard or,
after the guard was already released and only CLI output was lost, re-emit the
byte-identical terminal with zero device command. A present foreign guard
rejects. Unrelated missing candidate inputs, ADB, or the unused stock owner
cannot strand a rooted terminal, while the stock owner remains mandatory for a
stock terminal. Stock terminal identity must equal the
durable final-health identity, not merely a self-consistent terminal record.

Canary intent/result evidence is not accepted by semantic JSON equivalence.
The host reconstructs and compares the exact ordered canonical bytes emitted
and re-consumed by the reviewed C canary, including the C parser's INT32,
INT64, and UINT64 limits. Whitespace variants, escaped fixed keys/values, and
out-of-range numeric tokens are malformed even when a generic JSON decoder
would produce the same object.

Recovery is preauthorized by the same approval and does not depend on the
candidate ZIP, builder source, or canary source remaining present after an
install intent. Candidate-only builder loading is confined to fresh prepare;
all recovery CLI entrypoints import, parse, and reach their scoped validator
when that builder is absent. Recovery revalidates the exact root-data runner and shared helper
closure. Before any rooted recovery audit or persistent disable effect it also
re-reads Magisk `30.7:MAGISK:R` / `30700` and the exact prepared on-device
Magisk, BusyBox, and `util_functions.sh` receipts. The stock dispatch branch
additionally revalidates the reviewed stock owner and fixed stock artifact;
after exact transfer completion, its health-only finalizer revalidates the
owner and completed strict journal but does not require the AP bytes to remain
present. When exact rooted Android is available after the
update tree has been promoted on a changed boot, the runner may create only
the canary module's fixed `disable` flag and perform one recovery reboot.
Install uncertainty while the device is still on the prepared pre-promotion
boot is deliberately not normalized by a root command; it proceeds only
through the stock branch. On-device
recovery audits accept only the exact filesystem state classes `binding-only`,
`intent-only`, or `completed`. When `completed` bytes are canonical and
hash-bound but the source boot was not durably observed before a recovery
transition, the terminal uses the distinct `completed-source-unobserved` class
and never claims N1 PASS or observed-source attribution. A completed result may
use the ordinary `completed` terminal class only when it matches the observed
first source boot. The recovery intent binds that canary-source boot separately
from the current disable-source identity, so an exact replay boot can disable
the module without misattributing the immutable first-boot result. Exact
monotonic advance from binding-only or intent-only to
completed during disable is accepted; regression is malformed. Physical
Magisk Safe Mode is not an R1 recovery action. Official v30.7 runs
`disable_modules()` but also changes persistent Magisk database/configuration
state, including disabling Zygisk, while its bootloop bookkeeping is outside
the finite module/state surface bound here. No Safe Mode arm, key sequence,
finalizer, marker mode, or database mutation is authorized. A future lane must
bind and independently review every such persistent side effect before it can
add that recovery path. Submitting the exact
token
`S20PLUS-G986N-NATIVE-CANARY-R1-ROOTED-RECOVERY-UNAVAILABLE-STOCK-HANDOFF`
is the attended operator's explicit assertion that the supported
rooted-Android recovery path is unavailable; it is not a
generic confirmation. Only then may the root-data runner write one exact durable handoff.
That handoff cannot supersede a durable completed rooted recovery proof,
terminal input/result, or cleanup closure;
only the separate stock-recovery runner may consume it. Preparation pins that
owner's exact reviewed size, full SHA-256, and normalized SHA-256; the owner
revalidates the same receipt before use. That runner has no candidate path. It
publishes a durable attended physical-action intent after an empty Download
baseline and before physical entry, with a fixed 300-second arrival deadline,
then publishes a separate exact endpoint-session arrival. An intent-only
reporting cut may observe the current sole endpoint once without refreshing
the baseline, arm, or physical action; the deadline bounds only the initial
attended wait and does not strand that read-only resumption. A legacy
baseline-only record or a different endpoint session fails closed. Direct operator
confirmation binds that arrival, and the owner can transfer exactly once only
the fixed stock boot AP,
size `25671721`, SHA-256
`48a11265a6730a6ab842b07f63cffe9cbdf1582a919b02abdaf1d2b9a2e0bd6b`.
Terminal stock health requires exact Android, root absence, staged-input
absence/cleanup, and a durable result. Root absence requires rc `127`, empty
stdout, one finite whole-stderr `not found`/`inaccessible or not found`/`no
such file` grammar, raw transcript bytes and hashes, and unchanged exact target
identity; `permission denied` is not absence. Only a completed transfer may
claim stock-boot provenance. Exact healthy/root-absent Android after an
unproved/failed/local-parse stock attempt uses a distinct non-PASS terminal
verdict, `stock-attempt-unproved` recovery class, and
`inactive-under-root-absent-boot` module state. An exact root-absent observation
whose boot ID did not change is recorded as a distinct recovery-pending state,
not as success and not as a malformed factory-reset receipt. A durable health receipt is
resumable evidence, not a standing lease, so terminal publication repeats the
read-only Android/root check. A complete arm/arrival or confirmation reporting
cut may resume without repeating its effect; an arm-only cut is limited to one
current read-only arrival observation without repeating or refreshing the
finite initial wait window. Once rollback intent exists, missing
or partial result evidence is classified
`odin_effect_outcome_unproved_after_intent` and only observation/final-health
continuation is allowed—Odin is never resent. Rollback intent/result JSON is re-read by the stock owner
with duplicate-key rejection and exact typed schemas. A required factory reset is an accepted
recovery cost, not permission for the runner to issue a format command.

Independent review of the common R1 boundary, this section, both dormant
runners, schemas, fixed command literals, artifact and Magisk source closure,
hostile tests, cleanup, stock handoff, and higher-precedence interactions
returned `PASS_GO`. Mechanical activation set only the two capability
constants true, rotated their full/normalized hashes and exact assertions, and
updated the single S20+ registry row without changing either command surface
or another target. Fresh connected preparation, its emitted exact approval,
and operator attendance remain mandatory for a new transaction. The closed
recovered run grants no fresh authority and cannot be replayed.
Independent H0 re-review of the exact active identities, activation-only diff,
registry/status wording, and full test closure returned `PASS_GO` with no
unresolved finding.

## Activation and Review Record

The following gates were completed before activation:

1. focused offline tests must cover wrong, missing, unauthorized, duplicated,
   and replaced target rows; snapshot schema failures; raw-identifier leakage;
   output/time bounds; and absence of control, root, transfer, and write paths;
2. one independent safety review inspected this contract, the exact runner,
   its tests, and the `AGENTS.md` registry diff and returned `PASS_GO` with no
   unresolved finding;
3. this status is `BINDING` and exactly one S20+ registry row is present in
   `AGENTS.md`; and
4. the current operator direction must still authorize this exact read-only
   onboarding collection.

This activation authorized only the now-consumed D0 onboarding inventory above.
It does not activate D1 or F1. Independent review of the routine contract,
exact runner, tests, registry transition, and activation wording returned
`PASS_GO` with no unresolved finding on 2026-08-12. The reviewed routine runner
SHA-256 is
`2377e463e1ec4869fd9ba7a5155aeb6c792bdb5b5b969c902a2b0e5a00fda77c`.
The exact S20+ registry process cell is active. The existing onboarding
active-intent guard remains consumed and must not be removed or rotated.

Independent review of the common routine policy, risk-tier and permanent-
boundary wording, this exact target contract, runner, tests, registry
transition, report, and activation wording returned `PASS_GO` with no
unresolved finding on 2026-08-13. The reviewed routine-action runner SHA-256 is
`709a89fb35f643170a72e613105af68816a0a17ee622865f2d7ebdac6442c444`.
The existing onboarding active-intent guard remains consumed and was not
removed or rotated. This activation creates no F1, root, flash, or partition
authority and does not activate any S22+ or A90 action.

Independent review of the patched-AP retrieval closure returned `PASS_GO` with
no unresolved finding on 2026-08-13. The reviewed pre-activation runner SHA-256
was `5361f986811f9283b340c7ee37f2ff6945f3081979d395409201e9b823f51bad`.
The permitted mechanical activation changed only its activation constant and
the named status/hash assertions. The active runner SHA-256 is
`7b1d8989db5ffbf012cbf356e4e1411d5e487e965361b4ea61307a508b17bc72`.
This activation adds only the exact D0 retrieval above and creates no device
write, root, patch, flash, partition, arbitrary user-data, or F1 authority.

Independent review of the exact Magisk bootstrap F1 runner, helpers, target
contract, registry transition, report, goal, tests, no-replay journal,
Download-endpoint pinning, root observation, and mandatory rollback state
machine returned `PASS_GO` with no unresolved finding on 2026-08-13. The
reviewed dormant runner SHA-256 was
`cb0d288a1f699b1958927c3c1307639ac63751d1c6bd5c532d974ee17d6b289b`;
the mechanically activated runner SHA-256 is
`211e001c492930c4490405ace09a6203980bf4092d276dcd018171624a16e887` and
its normalized reviewed identity is
`73e8800248796a542c4d9d63acbfb641302dc12fe79b14d30b23771b6bbfb23b`.
This activation grants only the attended one-shot boot-only candidate plus
mandatory stock rollback described above. It creates no resident-root,
arbitrary artifact/Odin, non-boot partition, S22+, or A90 authority.

Independent review of the Download profile correction returned `PASS_GO` with
no unresolved finding. The reviewed dormant runner SHA-256 was
`e3c0e3236d13227fd5321d348f8eb21c3f9b67d6ab7572a405735e2043c94edd`;
the corrected active runner SHA-256 is
`d2447b21b1ab22b4def7ae309220d508e66b9de6064cc5fde702870758322976`,
with normalized reviewed identity
`f85505049b899be56df0e79b95092c13afd8deaa885befce03c8e0736d1b4407`.
Only product `SM8250` and the two exact paired-controller topology hashes were
added to the Download profile; raw topology remains private. All prior target,
artifact, journal, endpoint-identity, no-replay, and mandatory rollback rules
remain unchanged.

Those two bootstrap activation records are historical and were suspended after
the first approved execute exposed the pre-effect endpoint-session defect. The
old prepared run was closed only by the independently reviewed zero-effect
abandon finalizer. The current single-session correction is active at runner
SHA-256 `fe86f61166a7f719678ca74431abb0de4f1638ead514289f973601f5b47c4cda`
and normalized SHA-256
`6ceec9037dad1e486450a7fc1085aeb5e527b1e3d1ec7420ac6aa23f03bb823e`.
It has independent `PASS_GO`; `F1_ACTIVE` is true and the registry grants only
this attended boot-only F1 authority. One later run reached pre-candidate state
with zero partition transfers and was closed through the active P0 Android
health-only branch; its owning shared guard was released after the durable
terminal receipt, as recorded in the current goal.

Independent review of the payload-free Download return helper returned
`PASS_GO` with no unresolved finding on 2026-08-14. The reviewed runner
SHA-256 is
`c00558393235b82e50b8df833fd97064801c3f297f1ce067cefcee27332a2bb6`.
The activation adds only the exact attended `exit-download` D1 action above;
it creates no current run, approval, root, boot-image, recovery, partition, or
F1 authority.

Independent review of the attended classic-fastboot census boundary, exact
runner, raw-first acquisition, guard and one-use journal, finalizer, tests, and
registry transition returned `PASS_GO` with no unresolved finding on
2026-09-02. The dormant runner was 34,571 bytes with SHA-256
`39f9362edcff06a7b6ac8f5df1290921b250ca9bb441f28903f6b3107632652f`;
the mechanically activated runner is 34,570 bytes with SHA-256
`8511556d3fbefc83cd959d05b782b5ce1989c4d1987fca7081c00172c563b5db`.
Activation changed only the live boolean, named status/registry text, and their
test assertions. It grants one attended transition and the four fixed read-only
`getvar` requests above, no payload or mutation command, and no S22+ or A90
authority.

Ordinal 1 then ended `NO_PROOF` after zero fastboot entry observations, zero
query intents, and zero fastboot commands. Its healthy-return terminal is 1,511
bytes with SHA-256
`80d075c54a65c75f0a820eb3147dbc872c9640be68b4eaf343531fd87e139f8d`;
the shared guard is absent and the original consumed entry remains immutable.
Independent review of replacement ordinal 2's exact predecessor gate, runner,
contract, tests, and registry transition returned `PASS_GO` with no unresolved
finding on 2026-09-03. The dormant runner was 38,588 bytes with SHA-256
`aae93d907433867a95ca25e13518c39a1d666343cf33d67f6bc7da3457396f42`;
the mechanically activated runner is 38,587 bytes with SHA-256
`80ab93f7e2091a5db0cedfd8d46fb2df9afaf36ceab9ca70bca6b762f535d39e`.
Activation changes no command, endpoint, query, guard, or finalizer behavior.

Ordinal 2 subsequently observed the exact classic-fastboot endpoint, completed
all four fixed `getvar` requests, and returned through physical `START` to a
fresh same-target healthy Android boot. Its probe result is 3,907 bytes with
SHA-256
`1369b7a29b2ba7c5589be0cee89a1f09a865c344d0a6dce9c99967f5e2177ba8`;
its terminal result is 1,538 bytes with SHA-256
`d9a0d858ee8030274f91deba3fbb2a5bedc667b93732dc43cafa451fb5a6184a`.
The shared guard is absent, ordinal 2 remains consumed, and no third census
authority exists. The separately reviewed one-use `fastboot boot` authority is
defined only by its section above.

Independent review of the exact dormant fastboot-boot support runner, fixed
resident rollback image, raw-first acquisition, unique approval, one-use
journal, physical recovery, finalizer, hostile tests, and higher-precedence
boundaries returned `PASS_GO` with no unresolved finding on 2026-09-03. The
dormant runner was 45,133 bytes with SHA-256
`1b46c561cb0742d3b97ac0086588ae8e0d39d32aa96e2831e43735fa0cf7bdb1`;
the mechanically activated runner is 45,132 bytes with SHA-256
`e675b9941b45f663aa1512a5cfbbfd815f1883101b7b1f79d83d94ac9fdf0f76`.
Activation changed only the live boolean, named status/registry/goal/report
text, and their test assertions. It grants one attended RAM payload-transfer
attempt with the fixed known-good boot image, no partition write, no second
attempt, and no S22+ or A90 authority.

The sole attended invocation observed the exact classic-fastboot endpoint and
published its boot intent before one command. The command returned 1 with
private raw output containing `Sending 'boot.img' ... FAILED (remote: 'unknown
command')` followed by `fastboot: error: Command failed`. Because the reviewed
classifier recognized only its fixed `Booting ... FAILED` unsupported grammar,
it conservatively recorded `UNCERTAIN`; this classification is preserved and
the attempt is never replayed. The sole allowed invocation did not establish a
usable standard `fastboot boot` path, and no retry is authorized.

Physical `START` returned the unchanged persistent resident boot to fresh
healthy Android. The 590-byte command result SHA-256 is
`04e77076e7b54b5b88abf2a69911aa531d8ed48413d3522b7d629edf6e43f367`;
the 1,426-byte terminal SHA-256 is
`97d6af22b11dddba6e515d859c08525bab1549ea49d62970f64fdb6f116cf52e`
with verdict `NO_PROOF_S20PLUS_G986N_FASTBOOT_BOOT_RETURNED_HEALTHY`. The
shared guard is absent. The run records one RAM payload-transfer attempt, zero
partition writes, and zero persistent mutation; it proves no native PID1.

## S20+ foreground FDT layout D0

This separately named fixed read-only foreground profile applies to the current operator-authorized
SM-G986N/y2q/IYC2 mainline handoff investigation under the common D0
delegation. Connected use requires a zero-finding independent PASS_GO
for the exact subject emitted by the new owner, recorded in the canonical
private activation file. The foreground task covers each necessary
invocation of this profile after activation. It requires no attendance.
A new decision following failure starts a new private observation.
The profile ends with the foreground task and grants no background session.

The fixed entry point is
`workspace/public/src/scripts/revalidation/s20plus_g986n_fdt_layout_d0.py`.
It binds the reviewed AWK source, owner, selected authority, common details,
pinned model and geometry, Magisk health and inventory dependencies.
The exact canonical evidence root is
`workspace/private/runs/s20plus-g986n-fdt-layout-d0/`. The CLI accepts
host-only `--review-input` or one `--connected` observation. It checks
existing shared and campaign owners and pending controls at dispatch.

The six host commands are inventory, exact devpath, fixed public-health
snapshot, one fixed root observation, the same public-health snapshot,
and final inventory. Reuse the root-health D0 selection, unique devpath,
exact finished enforcing Android, unchanged boot and inventory checks.
The selected serial binds ADB, and the internal pre-snapshot boot ID is the
only variable in the remote script.
The remote command rechecks the exact target/build/boot and the fixed
Magisk/stock PID1 health transcript before the FDT read.

The layout source is the canonical sysfs regular binary
attribute `/sys/firmware/fdt`. The fixed shell checks its type and sysfs
filesystem. The sole AWK provider is the canonical regular executable
`/data/adb/magisk/busybox` from the existing Magisk 30.7 installation.
Its exact 1,710,600-byte size and SHA-256
`4d60ab3f5a59ebb2ca863f2f514e6924401b581e9b64f602665c008177626651` are
checked before invocation. Bounded `od` feeds its fixed AWK filter.
It consumes at most 2 MiB and one overflow sentinel. The remote output
is one aggregate geometry line or one of the fixed unavailable states.
The owner checks the command's return code, empty stderr and exact field
grammar, including counts and booleans for full runtime bank containment,
header and fixed reservation overlap, and initrd coverage/overlap. It
conservatively includes disabled reservation declarations and counts dynamic pools.
Known usable-memory overrides make this geometry projection unsupported. Boot arguments, seeds, raw FDT, addresses,
identifiers and property values cannot be published by the filter.
The root command has a 45-second host deadline and 2,048-byte combined
output bound. A private root capture receipt contains sizes, status and
hashes only, including bounded prefixes on timeout or overflow. Private results
bind hashed boot, serial and topology and report target command counts.
Known unavailability remains an observed channel status. A parse, capture
or identity failure closes that invocation. This measures the FDT exported by
the observed Android boot and authorizes no candidate, staging, reboot, partition access,
or change to device or system configuration.

## S20+ foreground Samsung log argument D0

For the current operator-authorized SM-G986N/y2q/y2qksx/G986NKSS8IYC2
mainline research task, the fixed read-only
`workspace/public/src/scripts/revalidation/s20plus_g986n_sec_log_argument_d0.py`
may compare the restored Android boot's effective and chosen Samsung kernel
log arguments with the two numeric arguments to the retained normal IYC2
LinuxLoader's sec_log formatter. That 2 MiB ring is distinct from the
15 MiB XBL mapping and from the latter's overlap with the Kernel region.
This foreground D0 ends with the task. It requires the canonical private
activation for the exact owner, argument filter, health and session
dependencies, authority section, common rules and risk tiers following a
zero-finding independent PASS_GO. Existing profiles and receipts grant no
activation for this owner. No attendance is required for this fixed read.
After failure, a new prospective observation requires a fresh decision.

The CLI accepts either host-only `--review-input` or one `--connected` read.
Use the foreground FDT layout D0's exact ADB, stock/Magisk health requirements,
target selection, unique USB port, pre/post inventory and public snapshots,
and exclusion of shared or pending controls. Bind that authority section
in the new owner identity. The six commands are inventory,
selected devpath, public snapshot, the fixed root observation, the same
snapshot, and final inventory. Recheck admission at dispatch. Only the verified
current boot ID varies in the remote command. Health is checked internally
before reading either source. Require the same completed enforcing Android
boot at the end.

The only argument sources are regular canonical `/proc/cmdline` in procfs
and `/sys/firmware/devicetree/base/chosen/bootargs` in sysfs. Read at most
8,193 bytes per source with fixed od, including one overflow sentinel.
The existing digest-bound Magisk 30.7 BusyBox runs the fixed
`workspace/public/src/mainline/s20plus_y2q_h0/sec_log_argument.awk`
filter on the phone. Each result is one fixed classification of the Samsung
argument before the kernel command-line separator, with its proper source
terminator. Compare numeric size and base in the modeled unsigned 32-bit
domain, accepting supported kernel number forms. Unmodeled and invalid
syntax returns unsupported. Missing,
unreadable, unsupported, absent, different and ambiguous are distinct.
The root read has a 25-second deadline and a 2,048-byte combined-output bound.
Publish only the bounded capture status, sizes and digests, sanitized binding
and health, command counts and fixed classifications under
`workspace/private/runs/s20plus-g986n-sec-log-argument-d0/`. Preserve the
receipt before parsing and publish a terminal failure on invalid output.
The capability observes this boot's arguments. It grants no log-body access,
RAM access, stage-marker write, reboot or transfer.

## S20+ y2q mainline retained kernel stages attended F1

This exact boot-only Process-v2 profile is dormant until an independent
zero-finding review covers its reachable machinery, both activation literal
values and its canonical private activation. It applies only to the
operator-owned SM-G986N/y2q/y2qksx/G986NKSS8IYC2. The owner is
`workspace/public/src/scripts/revalidation/s20plus_g986n_mainline_stage_f1.py`.
It inherits the attended UniLoader Android transport, raw evidence, current
identity, process cage, registry, pre-candidate abort, original Magisk health
and demonstrated physical Download requirements. Its run root, exact content
claim, review and finite approval are separate from all consumed runs.

The one candidate AP is
`6ba1cf82de4c8385aa04cf3332416f77fd02c3b615b67252f344844a6a7eaf7f`.
The one original Magisk rollback AP is
`1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2`.
Both contain only the fixed regular boot.img.lz4 member.
The exact candidate starts the RAM-only Linux 6.18 y2q kernel with its
retained USB gadget initramfs. It has no block layer, UFS or module loading.
Entry may fail before Linux. Firmware placement simulation found the same
starting addresses and same broad XBL SEC LOG intersections as the original
at all 64 modeled placements. Live firmware ownership is unmeasured.
The existing physical Download return and exact original AP must be available
at preparation and under the inherited effect-time checks.

Only this candidate may publish the two build-specific diagnostic frames at
the reviewed post-FDT and populated-y2q-root call sites. It may overwrite
up to 256 distinct already-enumerated bytes per kernel entry in the fixed Samsung RAM kernel
log after its CPU, incoming and outgoing DT, bank, reservation, header and
index checks. It preserves all LOGM header words. These writes can replace
previous diagnostic data in those two subslots. No candidate partition or
other persistent storage operation is admitted. Existing limits on firmware
and recovery partition operations remain in force.

One direct, currently attended request permits preparation. Before Download
entry the owner checks fresh rooted stock Android, exact serial and USB
topology against the demonstrated physical recovery, a clean candidate claim,
and one complete fixed baseline scan showing neither frame. It uses the
inherited empty Download baseline, no-replay entry, stable arrival and 900-second
prepared approval. An interrupted preparation before the initial Download intent
can release its own guard under the exclusive run transaction after verifying
only pre-control records and an unconsumed candidate. This close preserves the
run, issues zero device controls and makes no final health claim. The operator
must grant the exact fresh approval and remain present. The uninterrupted path
waits 180 seconds after the verified candidate transfer with zero candidate
commands. An interrupted observation with durable intent may proceed to recovery
with a gap. Return uses physical Download on the same original USB port. The
operator separately confirms either the identified endpoint already in Download
or the fresh attended arrival. The former branch establishes no button history.
The owner reidentifies the endpoint before transfer. An uncertain transfer never replays.

The only log-body source is /proc/last_kmsg in procfs. Each of the two
fixed root scans is scoped to its run, nonce, phase and stock boot identity,
with at most 120 seconds, 96 stdout bytes and 1024 stderr bytes. Read at
most 2,097,137 bytes including one overflow sentinel with IYC2 Toybox od.
The exact existing Magisk BusyBox and reviewed filter classify complete
frames on the device. Root and target checks precede the scan and the
stock boot-ID digest must match both before and after. Only classifications,
counts, capture evidence and the inherited bounded health/identity results
may leave the phone. Root acquisition of the baseline requires the current
prepare lease. A return acquisition requires the original physical
confirmation process that began without rollback intent, proved both
transfers and observed the fresh qualified original Android boot.
A subsequent finalizer may derive saved evidence or close restored health
with a gap. It may never newly scan an intervening boot and call it the first
return. A first observed stock boot does not exclude every transient
unobserved firmware reset.

The new owner binds physical claims to the complete private capture in the
named run. A single first-stage frame proves that execution point. A single
second frame or one adjacent ordered pair proves the populated-root check.
Neither proves PID 1 or USB. A missing, failed, cut, empty, stale, ambiguous
or non-continuous result yields no stage proof. Prior candidate, original
Magisk and Download actions remain consumed. This section is not a grant
for a different candidate, a second transfer, an unattended run, or use of
the S22+ executor.

## S20+ y2q early handoff pair under one attended approval

This exact boot-only F1 successor uses s20plus_g986n_early_pair_f1.py on the
operator-owned SM-G986N/y2q/G986NKSS8IYC2. The common F1 invariants and
inherited UniLoader and mainline-stage transaction, content registry, cage,
health, read limits, evidence and no-replay rules apply. Only this section's
candidate, two observation sites and finite approval flow specialize them.
Activation requires independent zero-finding review of the owner, both
literal states, retained inputs, tested source closure and private activation.

The sole candidate AP SHA-256 is
5841af93a66fe64ed6ad5d7d744a32e24b61d72887978498d9a9f28564c22c43.
The sole original Magisk AP SHA-256 is
1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2.
Only boot.img.lz4 may occur in each AP. The exact kernel and loader may
publish two distinct 128-byte frames in existing Samsung RAM log slots
after the reviewed target, CPU, reservation, FDT and header checks.
Header stores are zero. The sites are uniLoader's final prebranch and Linux
primary_entry before its first ordinary call. They grant no other early
write, storage, control, peripheral access or transfer.

Foreground preparation reads fresh fixed stock health under the shared
target lease and binds the last positively calibrated stock boot, port,
serial, reviewed inputs, candidate and rollback, one run, nonce and
900-second deadline. One exact human approval with current attendance
covers one initial ADB Download entry, one candidate attempt, the 180-second
host-only observation, one same-port physical Download return, one original
AP attempt and first-return comparison and root health. No candidate command
is admitted. The source boot and zero-marker baseline must match before
ADB control. The inherited post-Download binding joins the authorized run
and the actual stable endpoint by machine validation within the original
deadline. Its internal transfer and physical-arrival keys carry no
independent human authority. A consumed candidate still owns original-only
recovery when its new-candidate authority expires.

The physical cue requires the original owner's empty Download inventory
and durable arm. The operator uses the same forced hardware reset and
Download keys as in the stock calibration. The machine waits for the exact
single device and reidentifies the same endpoint before one original AP.
No new physical action, rebind, second candidate or second rollback follows
an uncertain or consumed effect. A preexisting Download endpoint at arm
is a distinct recovery condition, outside this forced-entry experiment.
An interruption may use the retained owner for original-only recovery or
bounded no-replay pre-candidate return. A late finalizer may validate saved
bytes or record a gap. Only an uninterrupted transfer/return observer may
newly collect and attribute the first restored boot log. It pins the first
publicly identified changed Android boot through final rooted health and
the same-boot bounded scan. The fixed comparator reports prebranch and
primary_entry separately, with ambiguous, missing or unproved reads supplying
no stage proof. Old candidates, approvals and recovery remain consumed.

## S20+ stock Magisk direct loader marker under one attended approval

Only s20plus_g986n_stock_direct_f1.py may run this boot-only successor for
SM-G986N/y2q/G986NKSS8IYC2 after independent zero-finding review and its
exact private activation. It inherits the preceding early-handoff single-grant
owner's target lease, registry claim, durable no-replay effects, bounded process
cage, post-Download endpoint binding, 900-second new-effect deadline, physical
fallback return and root health checks. Its source boot is the exact healthy
original return from the closed early-pair trial. The candidate boot-only AP
is ad9caa48da7c58854b177d29e6552abc81eb7487b32d944a4df7c4f9baa7e696.
Original recovery is 1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2.

The single loader writer uses the retained prebranch instructions on the
firmware- and FDT-validated Samsung LOGM region. It may change only its
first 128-byte slot, leaving the header unchanged. The embedded original
vendor kernel and the resident Magisk ramdisk are byte-identical. The loader
copies the stock FDT within validated scratch RAM and inserts only one bounded
chosen property, codex,y2q-stock-direct-v1, exclusive to this fresh candidate.
Its nonce and U (unconfirmed) are prepared before the writer; C is published
only after full readback. It hands the vendor Image that tree with the
stock initrd, boot arguments, reserved memory and other properties preserved.

One currently attended affirmative token covers initial ADB Download entry,
one candidate AP, one observation of the fresh candidate Android boot, and
one mandatory original AP with final healthy rooted return. The approved
machine path may use ADB for rollback only from the authenticated same-port,
fresh rooted Android boot bearing the current exact FDT nonce. When that
path is unavailable the prior empty-baseline, one-cue attended physical
Download path applies. Both recovery branches share the single rollback
budget, independent of expiry after candidate consumption. An ambiguous
or attempted control never replays. A completed machine return is terminal.

The original source must lack the property and both log frames. Each allowed
live-property read is fixed to one current boot and that one sysfs property.
The only candidate log read is the fixed 120-second bounded previous-log
scanner, with 96 stdout bytes and 1024 stderr bytes. Candidate-time root
brackets and fixed tag plus log raw captures must bind the same fresh boot,
port, grant and completed candidate transfer. Interruption may rederive
complete saved evidence, never newly attribute a scan to a lost candidate
boot. A positive retention claim requires tag C, one matching prebranch
and zero primary_entry at candidate time. Tag U, other/missing, malformed,
ambiguous, or a record first found only after rollback cannot prove this
claim. Fresh tag and root authorize the machine recovery independently of
retention success. Before the actual rollback ADB control the owner rechecks
the same current tag and boot. Closure requires the exact original transfer,
its healthy fresh boot, and its own original-boot attribution. All previously
consumed candidates and approvals stay consumed.

## S20+ first-return stock-direct marker readback D0

For the foreground SM-G986N/y2q/G986NKSS8IYC2 postmortem only,
s20plus_g986n_stock_direct_readback_d0.py may inspect the first observed original
Magisk return of the closed stock-direct run ending in terminal e0118d4f.
Activation requires independent zero-finding review of the exact reader,
selected authority, transport, retained first-return chain, and generated scan.
The separate D0 holds the canonical target-session lease and excludes active
owners. It checks the restored serial, USB port, enforcing completed Android
boot, original Magisk and PID 1 before and after one bounded scan.
A durable observation intent precedes dispatch. The remote reader checks the
same restored boot before and after reducing only /proc/last_kmsg to the
snapshot length and two nonce-specific full-frame counts. It uses the retained
120-second scanner and a maximum of 96 stdout bytes. Unexpected primary_entry
or repeated frames are ambiguous for this single-writer control. Only a complete
snapshot supports a count. Missing, unreadable, empty and failed observations
remain distinguishable. Keep diagnostic output digests and parsed counts private.
This profile closes on its one observation or on loss of the original boot.
It authorizes no control, transfer, device write, raw log export or F1 replay.
It cannot retroactively certify the candidate-time Android or FDT witness.

## S20+ original Magisk vendor runtime FDT geometry D0

The foreground S20+ stock-direct investigation may use
`s20plus_g986n_vendor_runtime_layout_d0.py` after independent zero-finding
review of its exact subject and private activation. This read-only profile
reuses the foreground FDT layout D0's fixed sysfs reader, provider, parser,
45-second capture deadline, 2,048-byte combined output limit and digest-only
transcript. The retained control's OUT_KERNEL and KERNEL_RUNTIME specify the
only changed query interval. The fixed source-sweep check remains the same.
No caller selects a range, command, target or file. An enabled single RAM
tuple must contain both ends of the half-open runtime interval. Report fixed
reservation and initrd overlap separately from containment and dynamic pools.

Hold the shared target lease and exclude existing control owners. Bind the
same serial, USB port, exact build, first restored boot, completed enforcing
Android and original Magisk/PID 1 health before and after the geometry read.
Store each bounded observation separately in the canonical private
`runs/s20plus-g986n-vendor-runtime-layout-d0` directory. No raw FDT, boot
arguments or private device values leave the reducer. Only original Android
geometry is measured. The profile ends with this foreground investigation and
grants no device write, reboot, mode change, staging or transfer.

## S20+ restored Magisk FDT input comparisons D0

The fixed foreground owner `s20plus_g986n_fdt_input_d0.py` may read the same
first restored SM-G986N/y2q/IYC2 Magisk boot under its own exact independent
zero-finding review and private activation. Use the vendor-runtime FDT D0
transport, target-session lease, original health/port/boot brackets, canonical
/sys/firmware/fdt input, pinned BusyBox and existing 2 MiB plus sentinel
limit, 45-second deadline and 2,048-byte combined capture ceiling.

On device, compare /chosen's initrd endpoints and length with the retained
candidate layout, its root compatible with the candidate's single string,
and its chosen status, reserved child ranges and header fit. Under the assumed
IN_FDT, check input-tree and expected initrd coverage and fixed reservation
overlap. Export only the tree length and closed comparison states or a fixed
unavailable status. No raw tree, actual addresses or property contents leave
the reader. Each invocation saves a separate private result under
`runs/s20plus-g986n-fdt-input-d0`. These observations concern the original
kernel's exported FDT; they do not measure a register, examine physical RAM,
or prove candidate-time execution. This foreground read authorizes no device
write, reboot, transfer or change of mode.

After the first comparison returned different, the independently requalified
root-form refinement also classifies the NUL-separated root compatible
as missing, empty, single, list, terminal padding, noncanonical or over limit.
Inspect at most 512 bytes, 16 tokens of at most 127 printable non-space bytes.
For fully parsed nonempty forms emit only membership in qcom,kona, qcom,sm8250,
samsung,y2q and the presence of other tokens. No other string is exported.
The matching receipt is activation-root-form.json in the same evidence parent;
keep the earlier receipt, observation and source provenance.

## S20+ stock-kernel compatible-list control under one attended approval

The foreground S20+ SM-G986N/y2q/G986NKSS8IYC2 control uses only
`s20plus_g986n_stock_list_f1.py` and the preceding stock Magisk direct
marker transaction. The new boot-only AP is
`6d2ba177d6447fc166580d07e9bc34a4d771f4c97aabc272f9e7756a26463f25`.
The original Magisk boot-only AP is
`1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2`.
Both contain only boot.img.lz4. Use the closed stock-direct run's proved
same-port original return and a fresh matching original Magisk health check.
Private activation requires an exact independent zero-finding review of the
selected scope, both owner literal states, transferred artifacts and reachable
execution machinery. Fixed foreground preparation may read health and issue a
900-second token before the operator confirms attendance. It changes no mode.

Admit the stock input tree only when its entire root compatible is a valid
bounded NUL-separated list containing the complete qcom,kona token. Preserve
the retained loader's CPU, layout, reservation, writer and original kernel,
ramdisk and stock DTB checks. This trial's fresh nonce identifies its single
128-byte prebranch frame and the copied FDT's chosen property
codex,y2q-stock-list-v1. The vendor kernel contains no primary_entry recorder.

One affirmative token while physically present covers initial ADB Download,
one candidate AP, the bounded same-port candidate Android observation, and
one mandatory original AP return. Require candidate-time fresh Magisk root
health, unchanged boot and the exact current FDT tag for attribution. Only C
with exactly one current prebranch and zero primary_entry confirms complete
marker recovery. A tagged C/U candidate may return by authenticated ADB after
the effect-time recheck. An absent/unauthenticated candidate uses the inherited
machine-armed, empty-baseline same-port physical Download path. Both branches
share the same original-only rollback budget and require healthy rooted
original Android and absence of this trial's property. Existing no-replay,
uncertain-effect stops, ownership and recovery after candidate expiry apply.
No previous claim or approval is reusable.

## S20+ mainline compatible-list early pair under one attended approval

Only `s20plus_g986n_mainline_list_f1.py` may run this Linux 6.18 successor
for SM-G986N/y2q/G986NKSS8IYC2. It inherits the exact early-handoff pair
transaction, observation and interrupted-recovery limits, the list-aware
pre-stack guard qualified on the stock-kernel control, and the common F1
constraints. The candidate boot AP is
`424ace70dcf22e5b2ed2b5b34636537f42acda19c914454c773455880ed44cdf`.
The only recovery AP is the demonstrated original Magisk boot archive
`1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2`.
Require the latest closed stock-list original return, fresh matching source
health, exact artifacts, a clean claim and physical-return capability.
Activate only after independent zero-finding review of the exact owner,
both literal states, evidence, source closure and private activation.

Fixed foreground preparation may check original Android and issue a
900-second token. One affirmative token with the operator physically present
covers ADB Download, one candidate AP, a 180-second host-only dwell, the
machine-armed same-port physical Download entry, one original AP, and the
first-observed restored Android's aggregate log and Magisk root-health checks.
The candidate receives no ADB commands. Source and first-return scans count
this candidate's nonce-specific 128-byte prebranch and Linux primary_entry
frames separately. Use the inherited ordered-pair parser, exact original
transfer evidence, fresh pinned return boot and raw validation. Interrupted
observations cannot be newly attributed to a later boot. Preserve ambiguity
and gaps, and never replay an uncertain control or transfer.

A validated terminal returned by the inner operation is its final result.
After the original guard has been released, an explicit status/recovery
request may only rederive that run's completed post-candidate result from saved evidence;
it must not reenter live finalization or touch another owner's guard. If
publication was cut before release, existing same-owner guarded cleanup
applies. Pre-candidate aborts retain their dedicated abort entrypoint. All
earlier candidates, approvals and journals retain their identities.

## S20+ first-return mainline marker adjacency D0

For this foreground SM-G986N/y2q/G986NKSS8IYC2 postmortem only,
`s20plus_g986n_mainline_adjacency_d0.py` may make one fixed read of the
original Magisk first-observed return from the closed mainline-list trial
ending in terminal `2a73e13a`. Its canonical private activation requires an
independent zero-finding review of this exact owner, selected scope, retained
first-return evidence, helper identities and generated reducer. Reuse the
stock-direct first-return D0's target-session lease, owner exclusions and
same-boot, same-serial, same-port and Magisk health brackets. This capability
does not require physical attendance.

A durable intent precedes one root scan. Only canonical `/proc/last_kmsg`
is read, with the retained Magisk BusyBox and procfs checks, a 2,097,136-byte
limit plus one sentinel byte, 120 seconds and 96 combined capture bytes.
On the device, independently count both exact nonce-bound 128-byte frames
and every ordered pair with Linux primary_entry beginning precisely 128 bytes
after prebranch, including matches across stream rows. Do not join the end
and start of the exported stream. Retain only its size and the three counts
or a fixed unavailable status, plus bounded capture metadata and digests.
No raw log, frame bytes or position list leaves the reducer. A comparable
complete observation requires the original size and 4/4 stage totals to match
the retained raw `4,4,0` summary. The old terminal and counts stay immutable.

The canonical evidence directory is `runs/s20plus-g986n-mainline-adjacency-d0`.
The capability closes on the one observation or loss of the recorded boot.
Adjacency describes the layout of retained bytes in that snapshot. It does
not identify a candidate boot, establish the number of boots, attribute the
TWRP transition or prove progress into userspace. No mode change, transfer,
device write, replay or further authority is granted.

## S20+ y2q Linux C-stage and ACM PID1 under one attended approval

This single boot-only successor for SM-G986N/y2q/y2qksx/G986NKSS8IYC2 uses
`s20plus_g986n_cstage_list_f1.py`. Apply the common F1 constraints and the
retained kernel stages, one-grant early pair and compatible-list early pair
sections, including consumed-effect, physical recovery, first-return identity
and completed-terminal handling. The only candidate AP is
`32e40210c5487f37de32c3d541e454df03e86855d74a5a9c5cf420f7811b5b68`.
The only rollback AP is the demonstrated original Magisk
`1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2`.
Each contains only boot.img.lz4. The fresh candidate uses the list-aware
guard, a generic CDC ACM interface 02/02/00 in the RAM kernel (no AT
protocol or network function), Linux 6.18 after setup_machine_fdt and after populating the y2q OF
root, and the retained RAM initramfs. The exact two 128-byte Samsung log
writes retain all kernel-stage geometry, reservation and header constraints.
The prior mainline-list terminal, root and original transfer must validate.
The previous operator observed an intermediate reboot and entry through TWRP;
only same-port Download arrival and exact original transfer were host-proved.

Fixed foreground preparation verifies current original Android and issues one
900-second token. A currently attended affirmative grant covers one ADB
Download, one candidate transfer, a 180-second candidate observation, one
machine-cued same-port physical Download, one original AP transfer and
first-return rooted Android and log observation. Neither candidate nor
rollback may replay. Candidate admission and initial control use the inherited
effect-time deadline. Physical return remains mandatory for faulty or absent
USB; no automatic reboot or recovery partition action is authorized.

Preparation and dispatch of initial Download and candidate AP check the
reviewed host ModemManager binary, unit and default filter configuration.
This single-candidate check prevents unsolicited modem probing and closes
with this run or a change to the reviewed observer/host. Original-only
recovery remains available if host policy changes.

Only the original execute owner, following a completed candidate transfer and
its durable observation intent, may attempt the fixed RAM PID1 ACM witness.
The initial bound Download session on the prepared port precedes the candidate.
Observe only the same USB topology, the fixed Linux gadget 1d6b:0104, exact
product and build-specific serial, and a unique interface 00 on cdc_acm.
A host parent may send its child one newly opened read-only O_NOFOLLOW
ttyACM descriptor over its private inherited socket after validating the
accepted grant, current guard, transfer receipt, phase, window and endpoint.
Allow tty open/close, exclusive mode and raw line setup for this observation,
including normal CDC line control. No data may be written to the candidate.
Bound the serial read to 12 seconds, at most 512 private bytes, within the
candidate dwell. Verify the character device and USB session before and
after reading. Only a complete build-specific ACM_READY PID1 line from the
bound endpoint is positive. Missing or changed endpoints, an observation
cut, unexpected bytes or reporting failures never authorize candidate control.
No repeat ACM open after a failed or interrupted attempt.

Keep the USB PID1 result and both nonce-specific first-return kernel marker
counts separately. Missing, ambiguous, interrupted or changed-boot evidence
cannot become a later witness. A marker reobservation from another run
grants no authority for this trial. Activation requires independent zero-
finding review of the reachable owner, observer, artifacts, authority,
both literal states, tests and exact private activation. Keep all evidence
and the original terminal append-only. This grant closes on the one run.

## S20+ first-return C-stage marker adjacency D0

For this foreground SM-G986N/y2q/G986NKSS8IYC2 postmortem,
`s20plus_g986n_cstage_adjacency_d0.py` may make one fixed read of the original
Magisk first-observed return from C-stage-list run `1795717837883139539`,
whose terminal SHA-256 begins `4acf0f9f`. Independent zero-finding review of
the exact runner, selected rules, pinned helper and retained evidence, and a
canonical private activation apply. Reuse the first-return mainline marker
adjacency D0 target-session lease, owner exclusions, same serial/USB topology
and same-boot Magisk health brackets. Physical attendance is unnecessary.

The bounded reader uses the fixed C-stage frame format. In canonical
`/proc/last_kmsg`, count each exact nonce-bound 128-byte FDT and unflatten
frame and every ordered pair with unflatten starting exactly 128 bytes
after FDT. Include matches across stream rows without joining the end to
the beginning. Keep the inherited procfs and Magisk BusyBox checks, the
2,097,136-byte limit plus one sentinel, 120 seconds and 96 combined capture
bytes. The device emits only size, counts or a fixed unavailable status.
A complete comparable snapshot must match the retained original size and
4/4 totals. The append-only evidence root is
`runs/s20plus-g986n-cstage-adjacency-d0`. A durable intent precedes the one
scan and neither old record nor activation changes.

This scope ends on its one observation or loss of the recorded boot.
Adjacency describes the layout of retained bytes in that snapshot. It
does not identify individual candidate boots or prove PID 1 or ACM access.
No mode change, transfer, device write, replay or further authority is granted.

## S20+ y2q PID1 stage trial under one attended approval

Only the independently reviewed `s20plus_g986n_pid1_stage_f1.py` may run this
single boot-only successor on SM-G986N/y2q/y2qksx/G986NKSS8IYC2. Inherit
the y2q C-stage and ACM PID1, compatible-list early pair, one-grant early
pair and retained kernel stages conditions except for the following exact
diagnostic sites and return reducer. The fresh candidate AP is
`bd55d714cebf1a4931c31cf4592f559a460283f947ff5dd9e5603bfa709391d7`.
Its only rollback AP is the previously demonstrated original Magisk
`1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2`.
Both contain only boot.img.lz4. Validate the previous C-stage closure and
its same-boot four-pair readback. No prior token or transfer is reusable.

Keep the exact list-aware loader, device tree, RAM-only Linux configuration,
generic serial interface 02/02/00, and byte-identical static RAM /init.
Replace the earlier two C-stage writers with the following two fixed
diagnostic points. The first records at the global initial thread's exact
ramdisk /init call site immediately before kernel_execve, gated on the
pinned regular /init path and size. The second runs only for its native EL0
getpid syscall at the exact static /init main caller and syscall return PC,
with the bound executable path, same-boot arm and expected syscall number.
It witnesses syscall entry; the normal getpid result is preserved.

The fixed recorder runs in process context with late ioremap/iounmap,
after free_initmem. Use resident code, constants and per-boot state. Require
the y2q root, validated permission property, exact fixed no-map reservation,
RAM containment and absence of normal linear mappings on every touched page.
Only the two 128-byte subslots in the previously permitted Samsung log
region may be overwritten per kernel entry. Preserve the LOGM header. Both
sites retain the header and complete frame validation, publishing the
signature last. The second requires the first frame in its expected slot and
identical header before publication. A user task cannot select an address,
supply frame data or request a repeat. No new device interface or persistent
storage operation is admitted.

The foreground preparation checks current original rooted health and issues
one 900-second token. A currently attended affirmative grant covers initial
ADB Download, one candidate AP, a 180-second bounded USB PID1 observation,
one machine-cued same-port physical Download, one original AP, and the first
restored Android's log and root-health checks. Reuse the exact C-stage
ModemManager admission/dispatch checks, single bounded ACM descriptor and
candidate/rollback budgets. Recovery does not depend on a candidate USB
witness or subsequent host serial policy. The durable archive, physical
observation cuts, no replay, duplicate finalization and abort conditions
remain those of the inherited owner.

On baseline and first original return, reduce only /proc/last_kmsg as in
the C-stage reader, returning its size, exact trial-specific exec_attempt
and el0_getpid counts, and the number of ordered pairs at +128 bytes. No
end-to-start join or raw log export. Source counts must be zero. Attribute
a positive retained EL0 witness only with an exact adjacent pair, completed
transfers and a validated fresh first-return bracket. Also report the
independent ACM status. An attempt alone proves observation of that site,
not successful exec. Multiplicity cannot identify a number of boots.
Missing, nonadjacent, unreadable or interrupted records cannot bound the
last instruction executed. This profile closes on its one run. Activation
requires independent zero-finding review of exact affected capability,
artifacts, authority, tests, both owner literals and private activation.

## S20+ y2q basic setup trial under one attended approval

This one-run profile applies only to SM-G986N/y2q/G986NKSS8IYC2 and the
owner `s20plus_g986n_basic_setup_f1.py`. Its exact candidate AP is
`095fa59a69c6bfe44dfec7abdfdf275d5ae02942247c8191d578bfdc57054499`
and the original Magisk AP is
`1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2`.
It inherits the preceding PID1-stage owner's attended
transfer, passive ACM, same-port physical recovery, original AP, no-replay,
first-return and root-health checks. Use the closed PID1-stage run with both
zero-count scans and its healthy original Magisk return as the source.
Earlier candidates and grants stay consumed.

The candidate is one boot-only Linux 6.18 AP with the qualified compatible
list loader, validated y2q geometry, identical board and RAM initramfs, and
generic ACM. The only new device observations are these built-in milestones:
after arm64 unflatten_device_tree with a populated y2q tree, immediately
before do_basic_setup in kernel_init_freeable, and immediately after its
return. All three finish before free_initmem. Accept at most one attempt
at each call site per kernel invocation. No userspace input selects an
address, payload, mapping or callback.

Each site checks the live y2q tree, validated chosen property, exact enabled
no-map reservation, and RAM and NOMAP of every page it maps. Use fixmap
early_ioremap/early_iounmap only for the tree callback; use normal
ioremap/iounmap at the later sites. Use the existing byte-access, header-
preserving protocol and its 256-byte window in the Samsung log. Validate
the LOGM header and minimum cursor, latch the first eligible complete header
per kernel invocation, and reject subsequent changes. The three fixed
80-byte slots start at offsets 0, 80 and 160. Leave the other 16 bytes,
header and storage untouched. Verify the frame body and publish its
signature last. Each callback may publish with a valid unchanged header
even if an earlier callback yielded no complete frame.

A 900-second current foreground approval covers one ADB Download entry, one
candidate transfer, up to 180 seconds of the inherited passive USB PID1
observation, one machine-cued physical Download reentry, one original
Magisk AP transfer and observation of its first restored Android boot. Require
physical attendance, exact port, validated source identity, demonstrable
recovery and the reviewed owner as for the preceding trial. Recovery proceeds
regardless of the candidate's stage or USB result. Preserve all original
budgets, journal ownership, durable effects and finalization checks.

Use the fixed baseline and first-return /proc/last_kmsg reducer with the
same boot identity bracketing, byte limit and stock tools. The source scan
requires zero for all three trial-specific frames. Report each exact
occurrence, the two ordered +80-byte pair counts and the +160-byte ordered
triple count in the linear snapshot without joining its ends. Prove each
observed milestone independently from the other two and from ACM, only
after the required transfers and verified fresh first original return.
Adjacency and repetition do not identify individual boot attempts. Negative
or interrupted observations do not bound the last instruction executed.
Reserve candidate userspace claims for the separately authenticated ACM
witness. Activate only after the exact candidate, original, qualification,
owner literals and full reachable evidence/authority machinery receive an
independent zero-finding review. Close after the single run.

## S20+ current restored boot basic-setup marker readback D0

The current foreground S20+ research task may use the independently reviewed
`s20plus_g986n_basic_setup_readback_d0.py` once on the restored SM-G986N
boot identified by final health in the closed basic-setup F1 trial. Source
terminal SHA-256 is
`9e9518abbd6f3d06e3c5e15a5103adff832c5546c22ab7a88df21a3c211cd90e`
and final-health SHA-256 is
`b16dd3ec3105905362aca215d5f788b8d28fff018f7e2ebd8506c66ef007bab7`.
Bind both completed transfers, the original baseline zero counts, the retained
first-return observation gap and the exact original Magisk health. The
operator reported an intervening TWRP boot and selected System. This
observation describes the current restored Android snapshot only.

Use the fixed basic-setup reducer and nonce of that exact candidate, the
stock-direct D0 target lease and owner exclusions, and matching full root
health on each side of the read. Require the saved serial, USB topology
and current boot ID. Read only the canonical /proc/last_kmsg using the
existing boot bracket, Magisk BusyBox and procfs checks, size limit of
2,097,136 bytes plus one sentinel, 120 seconds and 96 combined output
bytes. Return only size and the three occurrence counts, two linear pair
counts and triple count, or the fixed unavailable status. Keep records in
`runs/s20plus-g986n-basic-setup-readback-d0`, apart from the F1 evidence.

This D0 requires its own independently reviewed exact activation and ends
after the single durable reservation or loss of this boot. Complete the initial
identity and health checks before reserving the read. A cut following reservation
never reissues the scan. This profile grants no device
write, mode change, transfer or F1 claim. A positive can establish that
a candidate-specific record survived; its age and the originating boot
attempt remain unknown. A zero cannot exclude candidate execution.

## S20+ y2q consolidated initcall and USB trial under one attended approval

This one-run SM-G986N/y2q/G986NKSS8IYC2 profile uses
`s20plus_g986n_consolidated_f1.py`, candidate boot-only AP
`7629240202f5fbe24efaa2a781b054755a733528e6d27b21caf646ba77e6ebe6`,
and original Magisk boot-only AP
`1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2`.
Bind the preceding basic-setup terminal, the healthy original return, its
first-return observation gap and the separate same-boot read of four ordered
DT and basic-setup call-site pairs with zero return records. All previous
experiments and their grants remain consumed.

Retain the list-compatible handoff and its firmware placement, stocks'
outer Android DTB, Linux 6.18 configuration and RAM-only init. In the payload
change the USB2 REFCLK mask/value order, only the nine qualified y2q
device-mode PHY tuning fields, the fixed RAM init's UDC wait to 90 polls
one second apart, and the fresh build identity for its existing generic ACM
serial and banner. Admit the exact newly qualified regular initcall and
milestone recorder. Continue normally into the original functional RAM
userspace path. The stage recorder cannot reboot, intentionally stall the
candidate, select a callback to skip, or access storage.

Only the initial namespace's global PID 1 thread owns the resident recording
state. Each kernel invocation admits one anchor at the previously observed
basic-setup call site and at most one attempt for each of 316 fixed progress
bits. The regular table has 153 resolved PREL32 entries. Bit pairs are the
call site immediately before each dispatch and immediately after its return.
The ten remaining eligible bits mark basic-setup entry, driver-model setup
return, both sides of the two deferred-work flushes in deferred_probe_initcall,
basic-setup return, initramfs wait return, the exact RAM /init exec attempt
and its native EL0 getpid syscall entry. The last requires the bound regular
/init inode path and size, same executable, exact new ELF PC/LR, native user
mode, expected syscall and thread. It preserves the real syscall result.

Use the previous recorder's validated live tree, permission flag, fixed
no-map reservation, RAM and NOMAP checks for every page touched, regular
ioremap/iounmap, unchanged LOGM header, bound cursor and 256-byte window.
The anchor occupies bytes 0–79. Alternate 80-byte snapshots at +80 and +160
after verified publication. The trailing 16 bytes remain untouched. Publish
the eight signature bytes last with the established ordering barriers and
readback. Each snapshot binds the trial nonce, all forty per-boot bitmap
bytes and the BLAKE2s-128 of its complete 64-byte body. The remaining four
bits stay zero. Maximum distinct diagnostic bytes per kernel entry are 240;
at most 317 publications attempt at most 27,896 byte stores per kernel
entry. A failure to publish cannot open another window or suppress ordinary
Linux execution. No user-selectable address, event or writable interface.

Require the preceding owner’s machine health, same USB port, practicable
physical recovery, current attendance and fresh 900-second foreground grant.
One grant covers one ADB Download transition, one candidate AP, the single
180-second bounded passive ACM observer for this candidate's exact serial,
descriptor and banner, one machine-cued physical Download, one original
Magisk AP and the first identified original boot's bounded scan and health.
All transport, process, busy-port, physical arrival, archive membership,
durable intent, no-replay, reporting-cut and recovery checks carry forward.
Recovery remains available under the original grant after the candidate
window; a TWRP intervention preserves the first-observation gap.

The fixed baseline and first-return scan retain original model/boot/root,
procfs, canonical busybox, size, producer and output checks. Count exact
anchors and full digest-verified snapshots of this nonce in the linear
stock log. Return only these counts, size and one bitmap (greatest set-bit
count, ties by fixed-width bitmap hex lexical order). Never join records
across the ring ends or union records across attempts. Require a clean
source baseline. A recovered positive bit establishes its compiled
observation site; missing records, duplicate counts and a missing return
do not prove a reset cause, boot count or last instruction. Keep retained
PID 1 entry and independent live ACM proof distinct. A reporting gap or
an intervening recovery boot cannot be promoted to an intact first-return
scan. Require independent exact zero-finding review before activation.

## S20+ y2q deferred worker and first flush under one attended approval

For SM-G986N/y2q/y2qksx/G986NKSS8IYC2 only, the exact new runner
`s20plus_g986n_deferred_worker_f1.py` admits one boot-only candidate AP
`bbedac5d6934a2a924a287c5f027cd1a324fccb14f4ae36a26b7788cfab01d13`
and the preceding consolidated profile's original Magisk boot-only AP
`1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2`.
Inherit the consolidated profile's exact original-root health and port,
fresh boot/nonce bindings, archive and transfer validation, hazard registry,
attended 900-second foreground admission, one initial ADB Download, one
candidate transfer, 180 seconds of passive ACM observation, one machine-cued
physical Download, one original transfer and first observed rooted Android
return. A TWRP intervention or lost continuity preserves the observation gap.
All previous candidates and grants remain consumed. Require an independent
zero-finding review of the exact new closure before activation.

Retain the original outer DTB and fresh build-bound RAM /init and ACM format.
The candidate includes the qualified PSCI power-domain configuration and PC
mode path, fixed idle-off boot arguments and the Image's 0x490000 runtime
extent. The qualified 159-entry initcall table places deferred probe at 152.
Keep the existing 256-byte no-map LOGM window, unchanged header, mapping,
bounds, barriers, readback and signature-last publication. A single global
PID 1 anchor unlocks the window after successful publication. In that window
only, PID 1 owns +80/+120 and the single deferred work item owns +160/+200.
Each producer alternates its two 40-byte slots. The per-kernel maximum is one
80-byte anchor, 328 PID and 128 worker publication attempts, 240 distinct
bytes and 21,976 byte stores. Provider hooks only observe existing PSCI,
Command DB and RSC registration events in ordinary kernel memory. Worker
hooks mark either side of the actual bus probe call and record its fixed-width
device-name hash. No new transport, device query, storage or reboot operation.

Bind the R4 scan to the original Magisk boot before and after reading, the
reviewed shell/BusyBox, the fresh trial identity and the inherited capture
limits. Require a clean baseline. Decode only complete digest-verified slots
of a matching valid anchor. A shared random epoch groups survived records
without proving they came from the final boot attempt. Without early entropy,
each lane's positive sample has run-wide attribution only. Mixed or multiple
windows, scan failure, signature saturation and interrupted capture cannot
supply a positive worker or PID witness. A missing return does not prove a
hang. A worker return does not establish probe success. The immutable
first-return receipt, independently observed USB PID 1 response and original
root health remain separate evidence. Preserve no-replay through recovery
and terminal reporting with the preceding owner's durable raw boundaries.

## S20+ deferred-worker single incident recovery

Only the [deferred-worker incident recovery](../S20PLUS_DEFERRED_WORKER_ONE_RUN_RECOVERY_2026-11-27.md) may identify a new incident endpoint for the named run and perform the first original rollback. Its exact runner, review, finite attended grant, no-replay, first-return and closure requirements apply.

## S20+ current restored boot deferred-worker marker readback D0

The current foreground task may use the independently reviewed
`s20plus_g986n_deferred_readback_d0.py` once on the exact original Magisk boot
of the closed deferred-worker run. Bind terminal SHA-256
`5028689ab1c4201e2e9ebee8dafb5dff68e2d5340c788f681f1d84f76bd4468b`
and final health `8251c1b3c2bb9159a0a5f75fadbb8cfaecfbb9716456afc06a4f6b9ac4fba6f1`,
both completed transfers, clean baseline, missing first-return scan and the
exact deferred-worker build nonce. Inherit the stock-direct read-only lease,
owner exclusions and complete target/port/boot/root brackets. After initial
health, reserve one read durably in s20plus-g986n-deferred-worker-readback-d0.
Use the R4 shell and reader qualified for the candidate with their fixed
procfs/BusyBox checks and boot bracket, 2,097,136-byte input plus sentinel,
120 seconds and 96 combined output bytes. Retain digest receipts and decoded
facts privately. A cut consumes the reservation. A boot mismatch stops the
scan. A positive describes only the currently retained snapshot, with the
R4 cohort and attribution limits. Keep the earlier observation gap intact.
The scope ends on consumption or boot loss and grants no control or reboot.

## S20+ current boot unordered deferred probe presence D0

After the closed R4 readback with result SHA-256
`abce42118bb6b43e1fc01a2c28e929f3ab34d50157e34b3bccb2c6eb92ab78b3`,
the current foreground S20+ task may use the independently reviewed
`s20plus_g986n_presence_readback_d0.py` once on that exact restored boot.
Inherit the preceding profile's closed F1 and original health bindings,
lease, owner exclusions, complete pre/post health and shell boot brackets,
procfs, BusyBox, input and time bounds. Reserve once after initial health
under s20plus-g986n-presence-readback-d0; a cut consumes the read and a
different boot stops it. The fixed filter returns at most 4656 combined bytes
of derived counts, first-flush-return presence and unique worker name hashes
before or after bus_probe_device. Only complete separate candidate windows,
matching anchor and slot digests and valid slot position and fields count.
Refuse invalid/overlapping, foreign, legacy or excess windows; ignore slots
with mismatched digests. Report name candidates from the pinned dictionary.
Keep host digest receipts and derived facts; no raw snapshot, trial ordering,
same-attempt join, control, replay or change to the closed F1 verdict.

## S20+ TLMM and first deferred flush attended trial

On SM-G986N/y2q/G986NKSS8IYC2 only, one 900-second fresh attended admission
may bind the boot-only TLMM candidate AP
`c5ebf1301144415a1b67b5607d891de27f82cac092adab37b01513570f2b7aa8`
and the physically demonstrated original resident Magisk AP
`1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2`.
The owner is s20plus_g986n_tlmm_flush_f1.py. Inherit the deferred-worker
owner's guarded stock health, calibrated original boot, port, serial, archive
validation, private ticket, intent journals, lease, caged transfer, passive
180-second candidate ACM window, one physical Download cue and observation,
one original transfer, fresh original root health and first-return capture.
Require independent zero-finding review and exact activation. An old
consumed observation, candidate, grant or incident exception has no scope here.

Preserve the qualified y2q DT, initcall order, idle-off command line, fixed
256-byte RAM log window, 80-byte anchor and alternating 40-byte slots. Allow
at most 32 publication attempts per producer and 3160 byte stores in total.
Observe TLMM supplier checks, wake-domain lookup, first callback result and
the first selected flush barrier/call/wait/return paths as qualified.
Initial denotes pre-open PID 1; worker denotes the selected work item.
No change to physical recovery, storage, reboots or target scope.

Before candidate control require a complete clean baseline for this
candidate. On a continuous first original Android return use the exact
Magisk read-only procfs and same-boot checks, 2,097,136 bytes plus one
sentinel, 120 seconds and 96 combined output bytes. Authenticate full TLMM
anchors/slots and report unordered existential bit sets only. Report a
completed barrier wait only from a single authenticated slot carrying all
its open-call-path milestones (barrier, before-wait, after-wait and outer
true return). Foreign/invalid TLMM windows or malformed evidence yield no
positive claim. A prior boot or another slot cannot fill in a missing event.
Preserve first-return gaps, earlier journals and all no-replay boundaries.

## S20+ post-wake GPIO registration attended trial

For SM-G986N/y2q/y2qksx/G986NKSS8IYC2 only, the owner
`s20plus_g986n_tlmm_gpio_f1.py` admits one boot-only candidate AP
`70f61e5b5701b86bb3635ac31583708b1d70092c8824a0f0765f905134e5ef83`
and the physically demonstrated original Magisk boot-only AP
`1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2`.
Inherit the preceding TLMM trial's target and original-root boot calibration,
archive checks, reviewed activation, 900-second fresh attended admission,
guard, one initial Download, one candidate, 180-second passive ACM observation,
one cued physical Download on the original port, one original AP transfer and
first observed original Android health. Keep all consumed candidates, grants,
first-return gaps and no-replay checks. Require independent review and the
matching active owner before ticket preparation.

Keep the qualified DT, initcall order, LOGM geometry and per-producer budgets.
The new Image observes GPIO registration checkpoints and the actual TLMM
callback return at its platform caller. The single baseline and first-return
Android reads keep the preceding same-boot, privilege, procfs, 2,097,136-byte
input plus one sentinel and 120-second limits. Only the derived stdout limit
changes to 8,288 bytes to represent both contexts' exact signed 16-bit return
values from at most 256 windows and four slots per window. A successful
read requires empty stderr. Require a clean complete candidate baseline
before control. Authenticate this candidate's GP2 anchors and slots. Keep
initial and selected-worker event sets separate. Accept wait completion,
outer true return, or outer false return only when the respective full path
is present in one slot. Publish unordered presence and distinct return values.
Log-derived observations require first-boot continuity and proven transfers.
Candidate-time ACM evidence retains its independent completed-transfer and
authenticated capture checks. Original rollback and final health remain mandatory.

## S20+ same restored boot GPIO marker readback D0

For the foreground SM-G986N/y2q/y2qksx/G986NKSS8IYC2 task, the independently
reviewed and activated `s20plus_g986n_gpio_readback_d0.py` may make one
current-boot read of the closed GPIO trial's original Magisk Android, bound
to terminal `a5756875b5e74006493aa1337169257c4021255e7f3614d98163d6838045aec1`
and final health `f48ca96698b5cb7089746aa7bc58b776ac384408fd2b0e680c4a63cb6f107aad`.
Reuse the stock-direct D0 target lease, active-owner exclusions, full original
root/port/serial and boot brackets, exclusive reservation after initial health,
digest-only receipt and private derived results. A different boot stops the
read before dispatch. A cut after reservation consumes it.
Use only the preceding trial's exact GP2 shell, nonce, scan and parser, with
2,097,136 input bytes plus one sentinel, 120 seconds and at most 8,288 combined
output bytes. Report initial and worker GPIO events, distinct signed callback
results and same-slot wait/outer return witnesses on this current boot. Keep
the prior first-return gap, consumed transfers and trial ordering unknown.

## S20+ per-line GPIO direction attended trial

On SM-G986N/y2q/y2qksx/G986NKSS8IYC2, `s20plus_g986n_tlmm_direction_f1.py`
may prepare one 900-second attended ticket for the boot-only direction AP
`ad10a1272fbdeca655cee8b8c092e396e48794af4983262ee24a81777729b1dc`
and the original Magisk AP
`1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2`.
Inherit the post-wake GPIO trial's independently reviewed activation, guarded
original-root admission, exact port and boot calibration, single candidate
transfer, 180-second passive observation, one cued physical Download arrival,
one original restoration and fresh original-root health. Keep its lease,
deadlines, one-shot journals, no replay, first-return continuity and explicit
observation gaps. A fresh operator grant and attendance through recovery are
required for dispatch. The preceding candidate and observation stay consumed.

Retain the qualified DT, initcall order, 240 distinct bytes in the 256-byte
window, zero header writes and two disjoint producer lanes. In addition to the
prior maximum 32 legacy publications per lane, the selected worker may attempt
at most 362 direction publications in its alternating slots. Total byte-store
ceiling per kernel entry is 20,536. Each direction slot records the CTL
pre-read GPIO, last callback-return GPIO (or none), tile and offset. The
qualified traversal admits 177 reads and up to 354 direction sequence values.

Require the exact clean baseline before control. Keep the original boot/root
and procfs checks, 2,097,136 bytes plus one sentinel and 120-second deadline.
First-return direction proof requires completed transfers and a continuous
first restored Android boot. Limit derived stdout to 1,152 bytes and require
empty stderr for success. Validate the anchor and complete slot MAC, worker
slot position, sequence, both GPIO fields, tile and CTL offset together.
Report distinct validated pairs across windows, without inferring the final
boot or stitching fields from different slots. The preceding GPIO candidate's
intact, separately keyed GP2 windows may be counted as historical in baseline
and return scans. They supply no direction proof. Unknown keys, malformed
windows, orphan signatures and impossible authenticated fields invalidate
the scan. USB ACM proof keeps its separate authenticated capture condition.

## S20+ upstream GPIO reservation attended trial

On SM-G986N/y2q/y2qksx/G986NKSS8IYC2, the exact reviewed
`s20plus_g986n_tlmm_reserved_f1.py` owner may prepare one 900-second attended
ticket for boot-only candidate AP
`41f4b5f7207a49b67b40931eeb0d698c5974ad2e2d8423cfa943d66204208d59`
and the original Magisk AP
`1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2`.
Inherit the post-wake GPIO trial's activation, exact health/port/boot binding,
reviewed boot-only transport, 180-second passive ACM observation, one cued
physical Download arrival, original restoration, final root health, guard,
deadlines, journal and no-replay rules. Dispatch requires a fresh exact grant
and physical attendance through recovery. All previous candidates stay consumed.

Add GPIO 20–23 to the existing 40–43 reservation in the board handed to Linux.
Preserve driver order. The selected worker may record three additional bits in
its existing cumulative milestone word for GPIO 19 callback return, GPIO 24
south CTL pre-read following return of 19, and callback return for that same
24 after the pre-read. Keep two producer lanes, at most 32 publications each,
240 distinct bytes in the original window, zero header writes and the 3,160
byte-store ceiling. The 173 qualified reads exclude both reserved ranges.

Require a clean baseline before any control. Keep the original first-return
continuity, completed transfers, root health, 2,097,136 input bytes plus one
sentinel, 120 seconds and empty stderr. Derived stdout is bounded to 8,293
bytes. Validate anchor and slot position, MAC, sequence, lane and field
bounds. Both the GPIO and direction predecessors' known, separately keyed
intact windows may count as historical. Unknown keys, orphan signatures and
impossible authenticated fields invalidate the scan. Report signed callback
returns, GPIO events and same-slot wait/outer return evidence across current
windows. Candidate boot order and reset cause remain unknown. An incomplete
return observation grants no device retry.

## S20+ reserved GPIO single incident recovery

Only the [reserved GPIO incident recovery](../S20PLUS_RESERVED_GPIO_ONE_RUN_RECOVERY_2026-11-29.md) may identify the incident Download endpoint and perform the first original boot restoration for the named run. Its exact operator grant, hashes, guard, identification, dispatch, first-return observation and validated closure apply.

## S20+ RAM and live ACM attended trial

For SM-G986N/y2q/y2qksx/G986NKSS8IYC2 the independently reviewed
`s20plus_g986n_tlmm_live_f1.py` owner may prepare a 900-second attended
ticket for the RAM/ACM candidate boot-only AP
`4cde39736a2a422581f1b9f6a3b4d39f2424228e9fc1f5b0a1ef0e1d7dbf37b9`
and the original Magisk boot-only AP
`1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2`.
Inherit the reservation trial's exact current rooted Android/port/source-boot
calibration, archive checks, fresh attended grant, exclusive lease, deadlines,
180-second passive observation, single candidate transfer, cued physical
Download, one original restoration, first-return continuity and validated
health closure. Its prior candidate and incident recovery stay consumed.

Preserve both reserved GPIO ranges, driver order, first selected worker, two
publisher lanes, 240 distinct log bytes and 3,160 byte-store ceiling. RAM
progress remains available on this boot if the Samsung log anchor fails.
The fixed PID1 reads the new read-only sysfs status and sends its three-digit
sample with its build ID following the existing 83-byte banner on ACM. Keep
the same-port and build-identified read-only descriptor, before/after endpoint
bracket, 512-byte ceiling and 12-second read within the original observation
window. A banner alone proves only the PID1 banner. A status requires its
paired banner and valid complete line in the same bracketed capture.

Retain the clean baseline, proven transfers, same-boot procfs/root checks,
120-second scan and full 2,097,136 bytes plus one sentinel. Allow at most 256
derived stdout bytes, with empty stderr. Report unique same-slot GPIO and first
flush outcomes from authenticated current slots. Discount separately keyed
historical GP2, DIR3 and RS4 windows. Preserve invalid, torn and absent
evidence distinctions. Never attribute a returned slot to the USB boot by
build ID alone. On the owner's fresh physical Download cue the desktop
launcher presents a popup and sound. These host notices grant no control and
do not count as observed arrival or extend the physical observation.

## S20+ one phone-end USB replug attended trial

For SM-G986N/y2q/y2qksx/G986NKSS8IYC2 the independently reviewed
`s20plus_g986n_tlmm_replug_f1.py` owner may prepare a 900-second attended
ticket for one fresh boot-only AP
`db1de316222aa0051d63548404040b4069bb985d791a7137c1838848ba8327d6`
and one original Magisk boot-only AP
`1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2`.
Inherit the RAM/live trial's current original boot, health and port checks,
lease, fresh exact grant, transport, evidence, recovery and no-replay rules.
All prior candidates remain consumed. Preserve its 120 send attempts, parser,
180-second observation and separate physical Download cue.

Bind the original occupied port through host sysfs. During candidate observation
only, at 15 to under 20 seconds after the successful candidate transfer receipt,
the owner may cue one phone-end disconnect, about three seconds detached, and
reconnection on the same cable, host port and orientation, with no buttons.
Use the host popup and sound only on a current one-shot cue while the original
port and its mapped peer if present report detached with no device. Suppress
the cue on unknown or occupied state, selection, expiry, observation end or
recovery. No timed retry, automatic device control, extended observation or
second replug. Record cue issuance and any operator-reported completion
separately from USB evidence. End the replug prompt before Download recovery.
A missing report leaves performance of the physical action unconfirmed.

## S20+ USB2 ACM and SuperSpeed original return attended trial

For SM-G986N/y2q/y2qksx/G986NKSS8IYC2 the independently reviewed
`s20plus_g986n_tlmm_connector_f1.py` owner may issue one 900-second attended
ticket for candidate boot AP
`d6065c4293d60429a2b11697b9267dd260c5159d60abd1b8619cabf864346d32`
and original Magisk boot AP
`1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2`.
Inherit the phone-end replug trial's grant, same restored boot and health,
exclusive ownership, single transfers, 180-second observation, 15–20 second
one-shot cue, original recovery, first-return scan and no-replay conditions.
Keep its parser, finite read and absence/ambiguity semantics. Prior candidates
and grants stay consumed.

Bind the same reciprocal host Type-C connector, root-hub ports and generations
in the host opener and observation child. The replug cue additionally requires
both mapped ports vacant. Admit candidate ACM only on the mapped USB 2.0
direct 480 Mbit/s route with the SuperSpeed route vacant, exact build, driver,
interface, read-only FD and consistent before/after endpoint. Original Android,
Download and original Magisk restoration retain their sole original SuperSpeed
topology. Failure or absence of the candidate data channel is an observation
gap and does not extend, substitute for or repeat any control or recovery.

## S20+ bidirectional USB2 ACM nonce attended trial

For SM-G986N/y2q/y2qksx/G986NKSS8IYC2 the independently reviewed
`s20plus_g986n_acm_nonce_f1.py` owner may issue a 900-second attended
ticket for one boot-only nonce responder AP
`9be9caa6aa7346aa095dd7914134e8f7b0cd37a2fbc39e1e011164379ddadd13`
and one original Magisk boot-only AP
`1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2`.
Inherit the connector trial's calibrated restored Android, current health,
physical attendance, exact Type-C and generation bindings, exclusive lease,
boot-only transport, single phone-end replug cue, original SuperSpeed Download
return, health and no-replay rules. All earlier candidates remain consumed.

Only the fixed observer may receive a read/write descriptor to this build's
verified candidate USB2 CDC ACM tty. During the 180-second candidate window
retain the 12-second total tty budget and at most 512 readiness bytes.
After the operator reports the cued replug complete and the complete matching
PID1 banner/status arrives, generate one fresh 128-bit host nonce, persist
its run/endpoint-bound request intent, recheck the grant, guard, time,
descriptor and generation and attempt one 74-byte Y2Q6 Q write. A short,
failed or uncertain write consumes that question. No retry, user-supplied
payload, device command dispatcher or other endpoint is admitted.

Capture at most 16 KiB after the write, allowing queued readiness broadcasts.
Keep the bounded raw stream before decoding. Require a complete single 78-byte
Y2Q6 R frame, exact build and question nonce, valid RAM state and continuous
endpoint bracket for roundtrip proof. Distinguish 7bb from other valid states,
passive readiness and missing proof. Recovery uses the inherited original-only
route even when observation fails; no query is permitted during recovery.

## S20+ attended nonce trial with a live chat replug cue

For SM-G986N/y2q/y2qksx/G986NKSS8IYC2 the independently reviewed
`s20plus_g986n_acm_nonce_chat_f1.py` owner may prepare a 900-second attended
ticket for the fresh boot-only AP
`cf048155facbc37eadd04e1336c670278dfbb8079ad59f16bd7213e94e88cad5`
and original Magisk boot-only AP
`1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2`.
Inherit the preceding bidirectional nonce trial's exact connector, one
phone-end replug, single post-confirmation nonce exchange, evidence,
SuperSpeed recovery, rooted health and no-replay conditions. Bind the
original Android boot from the preceding trial's validated healthy closure.
The preceding candidate, grant and run remain consumed.

The supervising foreground chat arms the host-only `--await-chat RUN` watcher
for this ticket when starting its approved owner. The watcher relays one
fresh popup-and-sound presentation from this run, after both processes have
started and the owner has published its shown receipt. Recheck both vacant
ports, grant, guard, observation and a receipt age under three seconds at the
relay. Forward immediately in the same chat before the event's six-second
deadline, only for the still-open replug prompt and only if the operator
has yet to perform that single replug. Discard a missed or stale cue.
The chat relay controls no device, cannot confirm the operator's action,
and does not change the observation deadline or the separate Download cue.

## S20+ attended retained-state UFS link trial

For SM-G986N/y2q/y2qksx/G986NKSS8IYC2 only, adopt the exact S20+ retained-state
link specialization of common boundary 3 for the independently reviewed
`s20plus_g986n_ufs_link_f1.py` owner. Prepare one 900-second attended ticket
for boot AP `476e18529640651066ac7265c5cd7e84189b996d3546affc3e1c0cdce351e70f`
and original Magisk boot AP `1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2`.
Bind the consumed December 2 UFS run's candidate and original transfers,
terminal PROVED_UFS_H8_WINDOW result and verified 03:34 original boot. The prior candidate
and approval stay consumed. Use the corrected observer which serializes the
cue and automatic selection on the published ACM intent file while the
execution owner holds the outer ticket-directory lock. Inherit
its fresh rooted health, target and reciprocal Type-C mapping, generation
checks, one-shot transfers/claims, global lease, same-port physical Download
cue, original-only SuperSpeed recovery, first-return read and health closure.
All previous tickets and candidates remain consumed.

Arm the preceding foreground chat watcher on this ticket before execution.
Instruct the operator to keep the cable untouched until a cue. Give automatic
USB2 attachment 30 seconds first. Serialize the original connector's cue claim
and candidate selection on this ticket. A pre-claim selection records its
exact generation and time under the matching observation; it suppresses the
cue. A selection following a cue claim requires the complete original
operator confirmation and can never fall back to automatic classification.
Present the phone-end replug popup and sound once at 30 to under 35
seconds after the candidate transfer if both ports are vacant. Verify the
spawned dialog has a visible titled window before sound and chat. Mirror this
cue in chat while the prompt is open under the preceding six-second relay
deadline. Keep the separate Download cue. For either attachment require the one
selected matching USB2 480 Mbit/s ACM device and complete PID 1 ready pair.
Bind the attachment evidence to the durable nonce intent, check it again
before the write, and derive the route again on readback. This permits the one
74-byte Y2Q7 L request with a fresh 128-bit host nonce. Publish durable
intent, recheck grant, generation, descriptor, guard and remaining time
before its single write. A partial or uncertain write consumes the request.

Only the qualified RAM PID 1 may start the fixed kernel operation once.
Its compatible and HCI range are fixed, with vcc, vccq, vccq2 and the eight DT
host clocks called in qualified order. No cold PHY start or storage discovery.
Use the inherited 12-second tty and 180-second observation bounds and up to
16384 post-request bytes. Accept only a complete build/nonce-matched Y2Q7 R
under a continuous generation and the fixed decoder. Only this AP may issue
the seven ordered local GETs of common boundary 3 under all its guards,
conditional completion-only W1C, fresh completion checks and stop rules.
Require the full 149-byte success reply, initial IS (0 or 0x400) and all
seven unsigned words from this request. Keep a stop's reason, issued count
and available IS/result diagnostics; do not report partial attributes.
Distinguish TX0 FSM at the first and seventh queries, PA power mode, TX/RX
gear and active TX/RX lanes. Neither equal FSM values nor an isolated
completion proves the link was undisturbed before or during the queries.
Rooted original recovery proceeds after any observation result. No replay.

## S20+ foreground stock UFS cached fields D0

For the current SM-G986N/y2q/y2qksx/IYC2 UFS investigation the operator may use
the fixed foreground read in `s20plus_g986n_ufs_cache_d0.py` after independent
PASS_GO and private activation binding its exact review input. The six-command
foreground FDT D0 inventory, unique USB topology, same-boot Magisk health and
final inventory conditions apply. Hold the shared target-session lease and
exclude pending campaign, control or F1 owners at dispatch. The grant ends
with the foreground task. A failed observation closes that invocation.

Only the fixed root health check and these sysfs data are admitted on original
Android. Select at most one of host0 through host3 under the canonical
`/sys/devices/platform/soc/1d84000.ufshc/hostN/scsi_host/hostN`. Read only
the existing cached `gear`, `man_id` and `capabilities` attributes, up to ten
bytes each, and the eight-byte root DT `qcom,msm-id` with one overflow byte.
The V2 observation also reads the corresponding LU0 cached SCSI model (18
bytes maximum, including an overflow sentinel). From an already mounted
debugfs at the exact controller directory `/sys/kernel/debug/1d84000.ufshc`,
it may read a 256-byte prefix of `show_hba` and 192-byte prefix of `power_mode`.
Only the cached HCI version line and first RX/TX gear, lane, mode and rate
line may leave the phone. The callbacks on original IYC2 format cached state.
No debugfs mount, register dump, DME or descriptor request is allowed.
V2 requires fresh independent review and its own exact private activation.
Missing fields remain missing. The 25-second root capture has a 512-byte
combined bound. Keep capture sizes, status and hashes privately before
interpretation, along with sanitized binding, counts and the parsed numeric
fields. No sysfs stores, live descriptor queries, device files, block access,
USB role changes, reboot or replug. Original-Android readings establish
facts only for that boot. The UFS F1 admission and recovery stay separate.

## S20+ attended PM8150 key configuration observation

For SM-G986N/y2q/y2qksx/G986NKSS8IYC2, the separately reviewed
`s20plus_g986n_pon_preflight_f1.py` may prepare a single 900-second attended
ticket for boot-only AP `70928e8797db0ac0f54196968f4125ec3927e8840e95568caa39dccb31a17641`
and original Magisk AP `1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2`.
It inherits the previous automatic-first connector admission, conditional one
phone-end replug with popup, sound and chat relay, SuperSpeed physical Download
return, single original transfer, root health, bounded retained-log scan and
no replay. Calibrate against the local GET run's validated original return.
Require a fresh match to its original Android boot at preparation and the
ordinary effect-time checks. A changed boot stops this owner.

The sole application request is Y2QP L with a fresh nonce after matching
readiness on the bound USB2 generation. Accept one complete Y2QP R from that
generation for the matching build and nonce. A stable 12-byte key configuration
and five Gen2 reason bytes are telemetry; read failure, missing or ambiguous
evidence still returns by the same physical Download and original route.
The PM8150 read bounds and exclusions of common boundary 3 apply. The read
is never retried. This session authorizes no extra cold-key rehearsal or
boot of the candidate, no PMIC changes and no storage experiment. Activation
requires independent PASS_GO for the exact preparation, runner and hardware
scope, plus the target's private activation identity. A grant is consumed
only by the existing attended owner and never by this policy text.

## S20+ attended untouched-cable ACM and commanded Download

For SM-G986N/y2q/y2qksx/G986NKSS8IYC2 the new exact
`s20plus_g986n_usb_download_f1.py` profile specializes only the cable-attached
Download trial in common boundary 3. Bind the preceding PM8150 run's original
Magisk transfer and fresh rooted boot. Recheck that same original Android
identity at preparation and at the original entry control. Require one exact
saved 900-second attended approval, the retained TWRP baseline, demonstrated
same-port physical recovery, unchanged candidate/original boot-only archives
and the existing shared lease, claim, effect-time and no-replay checks.

The operator keeps the cable connected. The original SuperSpeed connector and
its reciprocal USB2 port must match the reviewed mapping. Inherit the 180-second
candidate observation and fixed initial and returned log readers. Suppress all
replug offers. One fixed GENI FIFO-only route intervention may select COM_USB
on the IYC2 MAX77705 after 3 seconds of stable not-attached state. Use only its
qualified PMIC identity and BC/CC/status/CONTROL1 mailbox traffic. Require
OPEN, unchanged sink and vacant UDC within 50 ms through the start strobe.
Unknown identity, changed attach state, time or I/O errors end the route attempt.
One original execution may issue a fresh nonce query on the exact candidate tty.
Publish raw reply and durable Download intent before a single command on the
same generation and before the finite grant/deadline expires. Candidate-side
readback of the one requested reason must precede its reboot. No command
or transfer is repeated on disconnect, a partial write or recovery resume.

A proved commanded return requires the authenticated USB2 response, complete
control write, fresh SuperSpeed Download arrival before any physical cue,
one matching original transfer, and fresh UID 0 original Android health.
A matching original restoration after an uncertain command still closes
health without proving the software control. If the endpoint is absent the
original owner may use its existing attended physical Download cue and single
original-only recovery. No automatic repeat, other AP, host port power cycle,
USB role change, NOP or unattended F1. Activation requires the exact independent
execution and common-scope review.

## S20+ attended USB route diagnostic successor

The exact SM-G986N/y2q/IYC2 route receipt successor adopts the common diagnostic
paragraph and inherits the preceding cable-attached USB profile's controls and
exclusions. Bind candidate 2cbc0ce4df32dccd78e305e3e4925a5f38611527dbabfaf3493f9ef0fc7617aa
and its predecessor's proved original-only rollback and new healthy rooted boot.
The predecessor's candidate control result was negative. All old effects remain
consumed. Require an independent execution review, separate activation and one
fresh 900-second attended grant for the new exact owner. Keep the cable attached.
After one candidate transfer and at most one nonce query and Download command,
admit the same finite physical Download fallback and one original-only transfer.
Both recovery branches retain the same target, fresh endpoint, lease and effect
intent checks. Require the first returned original Android's rooted health.

Dedicated PID 1 can record its admitted getpid, UDC wait, route entry, GENI
open, supported chip, CONTROL1 byte, mailbox write progress and readback in
the inherited reserved RAM window. Retain at most eight records per candidate
boot in its two alternating PID 1 slots, sharing the existing write budget.
The two original-Android scans each check the same boot around the existing
bounded /proc/last_kmsg read and export only fixed keyed record summaries.
Treat absent, torn, ambiguous and short results as unknown. Never combine
fields from different records or infer a later effect from an earlier stage.
No extra I2C transactions, retries, partition payloads, UFS or reset experiments.

## S20+ current BOOT comparison for the December 3 route incident

Only for route-receipt run `run-1796252050076040770` on operator-owned
SM-G986N/y2q/y2qksx/IYC2, the separately reviewed
`s20plus_g986n_route_incident_boot_d0.py` may compare the contents of
current BOOT on the exact rooted Android boot recorded in final-health.
The unresolved routine guard must belong to this run and retain its exact
bytes. Hold the shared target lease and exclude any other campaign or F1
owner. Pin the candidate result, original intent, unknown rollback result,
final health, original AP identity and original decoded 64 MiB BOOT digest.
The old owner, missing receipt and first-return gap remain unchanged.

Host preparation issues a 900-second ticket. Only fresh exact operator approval
and physical attendance allow one bounded on-device comparison. Use unique
inventory, previous serial/port and same completed original Android boot
before and after, including the root-health and boot-ID bracket inside the
fixed root command. Resolve the known BOOT link to sda23. Check the direct
block node, major/minor, kernel partition name and number, and 131072 sectors.
Read only that opened node through a read-only fd, once, to compute SHA-256
against the pinned original. Only match/different and bounded health metadata
leave the phone. A 30-second/256-byte root capture and durable exclusive intent
before dispatch bound the comparison. Any uncertainty after intent consumes it.
Publish the compact result separately from the old journal. A match proves
current contents only. No reboot, transfer, mount, block write, retained-log
read, guard release, new experiment admission or automatic retry is allowed.
Activation requires independent PASS_GO over this owner, its command, inputs
and scope. The grant ends with this single comparison or its deadline.

## S20+ staged current BOOT comparison after the December 3 fd check

For the same exact route-receipt incident and unchanged returned Android boot,
the separately reviewed `s20plus_g986n_route_incident_boot_staged_d0.py` may
admit one fresh attended comparison of current BOOT against the same decoded
original digest. Its immutable owner binds the consumed 08:42 comparison's
intent and failure capture, the historical guard and the source profile's
unchanged identity, recovery, one-shot and evidence constraints. It uses its
own activation, store, approval prefix and fresh 900-second ticket. Preserve
the previous attempt and its unknown comparison outcome.

The shell opens the same validated 64 MiB BOOT node once, read-only. Verify
its held fd type in the shell, duplicate it onto stdin for the child stat
and for one SHA-256, and keep the open-node, partition geometry, root-health
and same-boot checks. Up to 256 captured bytes and 30 seconds bound the
privileged command. Fixed, ordered step codes may leave the phone alongside
the comparison verdict. A failure record may name the host phase and last
complete in-order device step, with the existing sizes and digests; arbitrary
stderr, node data and actual BOOT digest are not exported as diagnostics.
Only a complete correct sequence with clean successful exit and the final
public snapshot and inventory checks establishes a current comparison result.
No read replay after intent, guard release, transfer, reboot, block write or
historical transfer attribution. Host preparation has no device effects;
activation requires independent PASS_GO over this exact scope and owner.

## S20+ host-only disposition after current BOOT equality

For route incident run `run-1796252050076040770` only, the independently
reviewed `s20plus_g986n_route_incident_close.py` may retire its exact routine
guard on explicit operator agreement after the staged current BOOT match.
Bind the immutable old attempts, claims, quiescence, missing historical
receipt, healthy returned Android and separately approved current digest.
Keep both local and global consumption claims. Take the target-session lease
and original ticket lock, exclude competing owners, publish the separate
immutable non-replay disposition before releasing the matching guard, and
record the release. A reporting cut may resume only that ordered close.
No old journal or D0 verdict is rewritten. No observation, payload, live
control or new experiment is authorized by closure. A prospective owner
may use this exact disposition only if it explicitly adopts it and freshly
rebinds the healthy BOOT-matched Android, original AP, port and recovery.

## S20+ attended three-phase USB cable comparison

Only the exact candidate and original in the incorporated three-phase
comparison scope may use this owner. Require its independent PASS_GO,
matching activation, the disposition of run-1796252050076040770, the same
freshly verified rooted original Android boot, its demonstrated physical
Download path, and a new 900-second attended token. Previous grants and
claims stay consumed. A single boot-only transfer launches the RAM witness.
Keep the original connector attached until the observer records either the
candidate or both vacant routes and presents its cue at 30 to under 35
seconds after the completed candidate transfer. Exclude partial, foreign
and ambiguous enumeration. Permit one phone-end replug. Record the visible
cue, paired-port vacancy, operator completion and a different verified USB2
candidate generation before opening a tty. If initially vacant, require
the explicit initial vacancy and the observed post-cue vacancy.

Revalidate the live grant, build, connector, descriptor and generation
before one 74-byte Y2QC query. Bound the ready wait to 70 seconds, reply
observation to 12 seconds and total observation to 180 seconds. Interpret
the raw response against same-host monotonic evidence. A compatible guest
sequence is a timing comparison only. A partial or missing observation
still proceeds to the bounded attended physical Download and original-only
return, with final rooted health. No candidate-commanded Download or NOP.
Only the prospective transport may recognize P0's exact ENOENT after the
Odin process finishes under the retained output and quiescence checks.
No other exception, earlier check or historical receipt changes.

## S20+ attended SE0 probe observation

Use only the exact S20+ candidate and original under the incorporated SE0
paragraph. Independently qualify and activate the exact diagnostic owner.
Bind the completed candidate, one completed original transfer, terminal
partial comparison and healthy rooted Android of run-1796257000718255183.
Freshly match that returned boot, target and port and revalidate the original
and its physical Download recovery. Prepare one new 900-second attended
ticket. The earlier candidate, transfer, recovery and grants stay consumed.

The kernel records the most recent QUP0 and SE0 probe stages in two RAM
words. A retry by the original kernel probe machinery begins a new observation
in that word. A changed FIFO decision at the existing second read stops
before GPI setup and returns ENODEV with its own phase. All other probe
returns are preserved. The observer neither initiates nor delays retries. The read-only
parameters expose only phase, protocol where available and return status.
Capture one early sample from 5 seconds of guest time, then one at the
confirmed query. A sample may classify the validated adapter path, node or
read-only open only after a successful recorded adapter registration. Never
send I2C data. Unavailable words and asynchronous samples have explicit
limited meanings. A failure code is a diagnostic outcome.

Use the reviewed cable owner’s completed-transfer window, original connector,
30-to-under-35-second visible replug cue, vacancy receipt, confirmation and
new-generation tty handoff. Accept one bound 74-byte request and one G1
response under the 70-second ready, 12-second reply and 180-second outer
limits. Preserve partial evidence and carry out the attended physical
Download, single original-only return, final rooted health and first-return
stage scan. No additional USB control or storage access is admitted.

## S20+ attended SE0 creation and pre-probe binding

Only the preceding SE0 trial's subject may advance to the exact new binding
candidate and original AP in the common details. Bind the consumed SE0
terminal and its two completed transfers, healthy final rooted Android and
same first-identified return boot. Preserve its reserved-log observation gap.
Recheck the current S20+ boot, port, exact archives and demonstrated physical
Download recovery. Require independent review of the new owner and one fresh
attended 900-second ticket. All prior grants and actions stay consumed.

The diagnostic selects the exact DT path /soc@0/geniqup@9c0000/i2c@980000
on samsung,y2q, independently of translated resource availability. It keeps
the successful device_add receipt in RAM and classifies its first memory
resource as absent, expected base and extent, or different. Separate words
record the last geni_i2c platform match and reached binding stage/result.
Only an enumerated supplier class may accompany a supplier defer. No raw
kernel pointer, arbitrary device listing or supplier string is exported.
Read the three words in order at the first sample from 5 seconds and again
at the confirmed query under the existing 120-second guest deadline. The
words and time samples need not form a simultaneous snapshot. Never open an
I2C device or initiate a peripheral operation in this observer.

Retain the previous owner’s 30-to-under-35-second visual cue, original
connector generation checks, one phone-end replug, confirmation, 74-byte
request and bounded G2 response, 70-second ready, 12-second reply and
180-second outer observation. Keep original-only physical recovery, final
rooted health and the existing bounded stage reader. A partial measurement
cannot authorize control, transfer or repetition.

## S20+ attended RSC and RPMhPD observation for SE0

Only the exact S20+ SE0 binding run that closed with BINDING_OBSERVED_ORIGINAL_RETURNED
and first-return Magisk health may advance to the candidate and original AP
in the common RSC and RPMhPD observation clause. Recheck the exact target,
boot, original port, rollback artifact and physical Download recovery.
Require independent review and one fresh 900-second attended ticket.

Retain the G2 consumer word meanings and all its driver/board restrictions.
Read the six fixed RAM parameters in order at the first sample from five
seconds and the one confirmed ACM query within 120 guest seconds. G3 adds
three words selected on samsung,y2q for /soc@0/rsc@18200000 and its direct
power-controller child: the last observed RSC stage and result, sticky
successful child device_add, and the most recent RPMhPD callback or
provider-registration result. A pending, unseen, missing or later sampled
word does not establish uninterrupted waiting. Use only the reviewed unchanged
board configuration for this transfer. The OPP-enabled comparison is H0 only.
Preserve the original-port W+30 to under W+35 cue, one confirmed phone-end
replug, one 74-byte challenge, at most 256 response bytes, inherited
observation deadlines, physical Download return, one exact original boot
restore, first-return rooted health, bounded stage reads, durable consumption
and no replay. No candidate I2C open, switch command, PMIC request or UFS.

## S20+ attended G3 confirmation follow-up

Only the exact candidate and original in the common G3 confirmation
follow-up clause may be used. The predecessor is G3 run-1796262013285334528
with a closed popup, no operator confirmation, no ACM bytes or query,
one completed candidate and original transfer, and the same first-return
rooted health. Require the same healthy starting Android boot and exact
port, current physical Download recovery, independent review and a fresh
900-second attended grant. The previous run and payload remain consumed.

Retain the G3 guest observer, board and OPP configuration, stage meanings,
30-to-under-35-second cue and single phone-end replug. The bound desktop
confirmation may remain visible for up to 55 seconds. Accept an explicit
completion only while the observation remains open and strictly before
that deadline. Check the stored monotonic interval at admission and
interpretation. Without confirmation, keep the query unattempted. The
original-port vacancy and new-generation checks, one 74-byte challenge,
bounded reply, guest/host observation limits, physical Download return,
one original rollback and final first-return rooted health are inherited.
This follow-up grants no new candidate control, power vote, I2C, PMIC,
UFS or storage operation.

## S20+ attended OPP-enabled SE0 and conditional CONTROL1 read

Only the OPP-enabled S20+ candidate and original AP in the common details
may follow G3 run-1796262845186696738. Bind both completed transfers, the
matched -95 RPMhPD and -517 SE0 evidence and the first restored rooted
boot. Recheck the current healthy original boot, port, rollback artifact and
physical Download recovery. Require independent review and a fresh 900-second
attended grant. Previous trials have no further budget.

Only PM_OPP changes in the final kernel configuration. Retain the board,
pins, GENI protocol/FIFO gates, disabled UFS and block layers. Ordinary
kernel activity can now register performance tables and RPMhPD, attach and
power consumers, enable clocks and interconnects and synchronize active,
wake and sleep ARC votes for the compiled SM8250 descriptor. This includes
the provider's sync_state iteration independent of SE0. No direct userspace
performance setting, arbitrary clock operation, raw MMIO or NOP.

On the same fixed G3 receipts add the existing GENI probe/adapter word.
After the single confirmed G4 query only, all five late fields must show
registered OF child with expected resource, GENI match and callback success,
provider registration success and SE0 adapter registration success with
I2C protocol 3. Require the exact SE0 OF path and matching character device
89:0 before and after opening. One chip ID read at address 0x66 accepts
0x15/revision 2 or 0x05/revision 3 or 4 (low three bits). At 0x25 require
clear interrupt status, stage CONTROL1_R at register 0x21 and strobe 0x41
with zero once, poll register 2 at most 100 times for 0x80 alone and accept
the two-byte register 0x51 result only with opcode-5 echo. Stop on any
uncertainty and use the 120-second guest deadline before each transfer.
The result describes the time of the post-replug query. No route change,
additional host command or retry. Retain the G3 confirmation timing, new
generation receipt, 256-byte reply bound, observation and original-only
recovery limits, stage scans and first-return rooted health.

## S20+ OPP G4 single incident recovery

Only the [G4 incident recovery](../S20PLUS_OPP_ONE_RUN_RECOVERY_2026-12-03.md) may identify a newly reported Download endpoint once and perform the first original Magisk boot transfer for the named run. Require the original guard, a verified candidate transfer, zero-endpoint physical miss and no prior rollback intent, independent review, fresh finite attended incident approval, exact USB endpoint and current rollback artifact. Preserve the G4 observation gap, original first-return and health semantics, transfer quiescence and terminal checks. An uncertain identification or transfer never replays.

## S20+ OPP boot stages without candidate USB

This boot-only trial is dormant until independent review and exact owner
activation. Its owner is
`workspace/public/src/scripts/revalidation/s20plus_g986n_opp_boot_f1.py`.
The common details pin candidate AP `8d49a4645b43883d43fa549459a89ba60b2d39dbe8d40e73259dace245292091`
and original Magisk AP `1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2`.
Each AP contains only the one regular boot member. Its predecessor is G4
`run-1796264156113436101` with both transfers, exactly one original
restoration and its fresh first-observed original root accepted. The old
candidate, failed observation and incident recovery remain consumed.

Use the retained y2q mainline stage transport and proof rules under Process
v2 for this one attempt. Require an attended request, exact fresh stock
root and endpoint, the proved physical Download topology, absent unresolved
owners, an unconsumed candidate and one complete stock baseline scan with
no current anchor or records. A 900-second one-use approval binds the exact
prepared pair and device. After the proved candidate transfer, wait 180
seconds with the cable in place and send zero candidate commands. Use the
inherited separately confirmed physical Download arrival on the exact port
and one original Magisk transfer. Verify fresh Android completion, Magisk
root and SELinux Enforcing. Uncertain transfers never replay. An
unrecoverable continuity gap closes as no proof after verified original
health under the existing owner rules.

Keep the G4 DT, CONFIG_PM_OPP, boot configuration, clocks and normal
SM8250 driver power handling. The candidate includes no userspace
MAX77705 or PMIC command, media operation or UFS action. The writer uses
only the inherited checked Samsung reserved-RAM 256-byte window, with the
header untouched, a fresh per-candidate anchor, up to 96 publications into
two 40-byte alternating slots and at most 32 existing worker snapshots in
their separate two slots. The anchor is 80 bytes, leaving the final 16
bytes untouched. Thus at most 240 distinct bytes may be overwritten per
kernel entry. Before admitting the writer require the existing compatible,
DT geometry, no-map, RAM bank, LOGM header, cursor and read-back checks.
Use a bounded try-lock in sleepable contexts. Only the exact armed /init's
PID 1 can publish its fixed mount, gadget and UDC receipt fields. It checks
the named UDC state for at most 90 seconds after successful binding and
records fixed observations at 5 and 25 seconds plus first configured
state if seen. The image never reads or programs the MAX77705 switch.

After the original transfer and fresh root, the same physical confirmation
process may scan the first observed original Android boot once. Reuse the
stock-only exact UID, target, Magisk BusyBox and before/after boot checks.
Read at most 2,097,137 bytes of /proc/last_kmsg including the overflow
sentinel. The command has a 120-second timeout, a 640-byte stdout limit and
a 1024-byte stderr limit. The exact build anchor and intact keyed slot are
both required. Return at most twelve compact snapshots; keep their windows
and slots separate. A run-level anchor and a random-epoch anchor each
report one snapshot at a time without asserting the last boot of a loop.
Missing, torn, incomplete or ambiguous evidence proves no unobserved
stage. Preflight, recovery and these two narrow stock scans are the full
device scope. No rescan of a later boot may substitute for lost continuity.

## S20+ early handoff and OPP checkpoints in one boot

This exact boot-only Process-v2 trial remains dormant until independent
review and exact owner activation. Use
`workspace/public/src/scripts/revalidation/s20plus_g986n_opp_handoff_f1.py`.
Its only candidate and exact original Magisk AP are respectively
`3e0fe51344b70f5730588bc87869bad101c74168e9d587852f078c0c4619b55a` and
`1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2`.
Each AP has one regular boot member. Require the prior OPP checkpoint run
`run-1796368067040773893` to be proved closed with one verified original
transfer, first original rooted health, and the complete no-record scan.
The earlier candidate, readback and recovery stay consumed.

Inherit the reviewed y2q mainline stage transport and the preceding OPP
checkpoint trial's exact rooted baseline, endpoint, ownership, no-replay,
recovery and first-return requirements. An attended request admits
preparation. Verify current root, a complete baseline with no current build
record, the unconsumed content claim, exact boot-only APs and physical
Download recovery. The owner binds one 900-second operator approval after
the current initial Download arrival. After the proved candidate transfer, keep
the cable in place and wait 180 seconds with zero candidate commands. Then
use the inherited separately confirmed same-port physical Download arrival
and a single original Magisk transfer. Verify first original Android boot,
Magisk root, Enforcing and owned closure. Failed or uncertain effects never
replay. No original-return scan may be newly made on a later boot to fill a
lost first-return observation.

The DT and final kernel configuration match the preceding OPP candidate.
Use its ordinary driver and PID 1 gadget handling. No MAX77705 mailbox
command, direct PMIC action, UFS work, media I/O or automatic reset.
The loader prebranch and Linux primary entry may each commit one
40-byte fixed candidate-bound frame at offsets 160 and 200 of the same
256-byte Samsung RAM window. Before access retain the reviewed stock
bootarg, RAM bank, reservation, no-map, outgoing DT, execution level,
translation/cache/interrupt state, LOGM header and cursor guards. The
primary entry path must additionally match the loader cookie and
header and verify the prebranch frame at its slot. Invalidate the
destination tag before storing the payload and verify the payload and
header before publishing the tag. The LOGM header is never stored.
The later writer retains its 80-byte anchor and two alternating 40-byte
OPP slots at offsets 0, 80 and 120 with at most 96 publications. Its
previous deferred-worker reserve writes are excluded. The highest
written offset is 239 and the total distinct-byte budget is 240.

Use the same two exact stock-only scans through /proc/last_kmsg with
at most 2,097,137 bytes including the overflow sentinel, fixed Magisk
BusyBox, exact rooted before/after boot identity, 120 seconds,
640 stdout bytes and 1024 stderr bytes. Return only independently
authenticated per-build early stage counts and the existing bounded
late snapshots. Early-record counts show at-least-once execution
in a candidate attempt. Physical proximity to late records does not
prove a common boot. A complete scan with no eligible records gives
no stage proof. A complete scan with valid records supports only
their observed stages. Original recovery and final health are separately
required for closure.

## S20+ OPP handoff comparison with one phone-side replug

Only boot AP `7437ccf1b5b645c398d32437ea7ffc883126ea49facd7ef6e10e4a839a2e19e1`
and exact original Magisk boot AP `1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2`
may each transfer once. The owner is
`workspace/public/src/scripts/revalidation/s20plus_g986n_opp_handoff_replug_f1.py`.
Before admitting preparation rederive both transfers, complete no-record
first-return scan and healthy original closure of the cable-fixed comparison
`run-1796370915517676280`. Revalidate current rooted identity, same physical
topology, candidate freshness and original artifact. That previous owner
and candidate remain consumed.

Retain the early-handoff/OPP predecessor's observation and safety scope,
including its 240 distinct Samsung RAM bytes, two early and at most 96 late
publications, board and final kernel config, bounded baseline and first
original return reads, and 180-second candidate window. Fresh build identity
distinguishes this candidate from the cable-fixed one. Both APs retain only
one regular boot member. Use the same exact evidence, cage and no-replay
checks, physical return and one original boot transfer. Require independent
review, mechanical activation and a fresh, finite, attended 900-second
approval. No candidate host command or storage, PMIC, MAX77705 or UFS
operation is admitted.

Keep the cable connected for the first 30 seconds after verified candidate
transfer. When its exact USB identity has not appeared, cue one phone-side
disconnection for three seconds and reconnection while the PC end remains
on the same port. The operator confirms completed action within the 55
seconds after the cue. A missing confirmation does not count as completed.
No repeated cue or cable cycle. An early exact-build USB
descriptor is recorded as spontaneous and the replug cue is skipped.
Use bounded passive Linux kernel journal evidence for the calibrated same
port and exact build descriptor before the cue, between cue and recorded
operator completion, and after completion. The cue, operator report and
host enumeration are distinct timestamps. Keep a missing observation
or incomplete cable action inconclusive. No host request to the candidate
and no additional USB gate on recovery.

After the ordinary 180-second window, identify the original same-port
physical Download via its existing attended confirmation and restore
original Magisk once. Verify rooted Android and read the agreed bounded
first-return snapshots. Cable comparison evidence neither renews the
physical arrival/transfer budget nor permits another storage operation.
