# S22+ FYG8 Binding Target Contract

Status: **BINDING**

This contract specializes `AGENTS.md` for the Samsung Galaxy S22+
FYG8 target `SM-S906N` / `g0q` / `S906NKSS7FYG8`. It is not authority for any
other model, firmware, target profile, or connected device.

`GOAL.md` owns the current experimental state. This file alone neither arms the
target nor opens a D0/D1/F1 action. The common Fast-Loop trial is retired; it
grants no standing D0, attended autonomy, or per-candidate approval waiver.

For each S22+ change, consult the existing
[past-failure checklist](../S22PLUS_FYG8_PAST_FAILURE_CHECKLIST.md) before an
expensive build or device experiment. Select the rows applicable to the actual
changed producer/consumer path and record confirmed, unconfirmed or inapplicable
findings in the existing report or change description. Reuse unchanged checks.
This is development guidance, not a new approval step, authority grant or blanket
block on work because an unrelated historical failure exists.

Conditional autonomous F1: **ACTIVATED ON QUALIFICATION** by the [autonomous S22+ research session V1](#autonomous-s22-research-session-v1). The two attended watchdog candidates run under the [S22+ watchdog auto-recovery qualification](../DEVICE_ACTION_CONTRACT_DETAILS.md#s22-watchdog-auto-recovery-qualification). Until W3 has closed healthy with a qualifying hands-off return, attended F1 remains the default and every session path refuses; the runner checks the closed W3 record mechanically. The deferred-physical native-baseline mode below is unchanged.

The [single attended W12 r2 successor](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-w12-r2-successor) is enrolled only for the exact owner, AP, first W12 closure, request bounds and grant in that common scope. Each historical owner retains its original evidence and consumption.

The [single attended W12 r3 host-interface successor](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-w12-r3-host-interface-successor) enrolls the exact new task under its common one-operation scope after the r2 closure. The operator must be able to perform physical Download recovery through the original-A return.

The [single attended W12 r4 station loader successor](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-w12-r4-station-loader-successor) enrolls only the new one-operation owner after r3 closure under the exact common scope. Physical Download recovery and attendance through healthy original-A return remain required.

The [single attended W12 r5 status successor](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-w12-r5-status-successor) enrolls only the December 13 replacement owner for the same single operation after r4 closure. The December 12 readiness-only r5 task is retired. The exact common scope binds the remeasured PC interface index. Physical Download recovery and attendance through healthy original-A return remain required.

The [single attended W12 conduit observation](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-w12-conduit-observation) admits only the observation owner after the consumed r5 closure. The operator must remain present with physical Download recovery available through healthy original Android return. No watchdog qualification or session authority follows from this observation.

The [single attended W12 guest snapshot](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-w12-guest-snapshot) is limited to the fixed UID and disabled-state reads after the consumed conduit observation. Require physical Download recovery and attendance through verified original Android return. No arm, stall or unattended use follows from that result.

The [single attended W12 lifecycle successor](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-w12-lifecycle-successor) requires the consumed disabled snapshot and fresh eight-CPU checks before registration. The exact new approval includes the driver's probe stop, normal arm, 14 acknowledged keepalives and magic close. The operator remains available for physical Download through healthy original Android return. No W3 or unattended session is admitted.

The [single attended W3 stall and return trial](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-w3-stall-and-return-trial) follows the consumed W12 lifecycle. Require a new exact grant and attendance with physical Download available through original Android health. Qualifying a hands-off return also requires explicit post-run operator confirmation. The trial grants no session.

The [one attended W3 USB diagnostic successor](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-w3-usb-diagnostic-successor) follows the first W3 USB timeout and its healthy closure. Retain all prior W3 prerequisites, attendance and recovery. The additional one-way Wi-Fi records confer no permission. Require the exact new grant and separate hands-off confirmation.

### FYG8 V2 attended pilot

Only the [one attended FYG8 V2 pilot](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-pilot)
is selected for a new 180-second L1 observation. The independent review
must bind the exact pilot image and its new guardian and meter, the current
controller, host receiver, same-owner recovery and its common scope. The
previous original-A closure is a prerequisite. Require the additional fixed
battery and LOW check at foreground D0 and preflight, a new exact 2,100-second
one-operation attended grant and physical recovery availability through final
health. This pilot has no automatic-session authority.

### FYG8 V2 attended completion loss

The [one attended FYG8 V2 completion loss](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-completion-loss)
is the only new operation after closed pilot 01. Require the exact member
and source review, a fresh LOW and battery health check, a fresh attended
2,100-second approval, and physical Download recovery availability through
verified original-A return. Withhold only one private observer reply after
B seal and watchdog disarm. Real measurement and protection remain active.
No automatic-session enrollment or reuse follows.

### FYG8 SOAK12H

Apply [the one-run exception](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-fyg8-ram-soak)
to `soak12h-20261217-2` on SM-S906N/g0q/S906NKSS7FYG8 only.
Start between 23:00 KST on 17 December and 15:00 KST on 18 December 2026.
Attend the first 30 minutes. Permit absence afterwards with the phone on
PC USB charging power and host recovery running. Physical recovery remains
available on the operator's return. Require a fresh one-operation grant. Authenticate
USB first. Keep guest storage RAM-only, run idle WLAN probes with sparse USB
diagnostics, and stop at 12 h, operator stop, battery outside [0,45) °C,
any CPU zone ≥70 °C, stale or invalid safety data, failed watchdog, invalid
lease, loss of either path, identity drift or loss of recovery. Retain local
stop on host silence, the 32 s watchdog and the 43,420 s guardian deadline. No second experiment.

### FYG8 V2 LINK-02 failure diagnostic

Only the [one attended FYG8 V2 LINK-02 failure diagnostic](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-link-02-failure-diagnostic)
for separately reviewed study `link-20261217-2` on SM-S906N/g0q/S906NKSS7FYG8
is selected under that complete common scope. Require the exact healthy
LISTENER_01 closure named there. The [station release listener](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-station-release-listener)
supplies predecessor closure only. Its matched initial inventory reread
(rev-158 lines 3762–3763) confers no inventory-reread authority here.
Require new registration, fresh independent review and qualification,
current seven-read D0 and LAN checks, one new exact attended 2,100-second
one-operation approval and physical Download availability through
verified original BOOT return and seven final health checks.

Apply only the following common-section overrides.

- [Service identity comparison](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-service-identity-comparison)
  requires identical executables (rev-158 lines 3904–3905) and limits
  host observation (rev-158 line 3918). Override those clauses only for
  the named init change and separate passive receiver, respectively.
  Override the device-behavior restriction (rev-158 line 3922) solely
  for the 90 s pre-auth deadline change and the terminal diagnostic.
  The radio exception (rev-158 line 3922) applies only to that branch.
- [USB-first service](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-usb-first-service)
  requires a permit, signed phases and readiness (rev-158 lines 3952–3956).
  Only the terminal branch omits these exchanges.
- [STA1](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-usb-first-station-diagnosis)
  prohibits fallback (rev-158 line 4003) and requires prior USB proof
  and a station permit (rev-158 lines 4003–4006). Override these only
  for the terminal diagnostic. Only there replace the signed-stage
  requirement (rev-158 line 4009) with fixed local fd 7 acknowledgements.

Require recovery readiness and completed mx_begin followed by nonzero
usb() or exactly −1 from accept_peer before the transport pair and fork.
Timeout and a rejected wrong-peer accept both return −1 before TLS.
Exclude all nonnegative peer returns. All other service-path
requirements remain unchanged.

Only for this one post-failure datagram, use the CLONE_NEWPID diagnostic
child in its own process group, /network/fw and the unchanged STA1
checks. Use only local fd 7 ACKs for the unchanged scripts.
Skip station entry at or after 115 s BOOTTIME. Stop polling and sending
by 132.5 s, kill and reap the group including detached descendants by
133.75 s, clear wlan0 IFF_UP and finish cleanup by 134.75 s. Return the
original failure strictly before 135 s. Check kill results, namespace
reap, interface cleanup child creation and exit, flag readback and
completion time. Flag every failed or unproved cleanup in retained H0
evidence without extending time, resending or changing the original rc.

The bounded terminal observation may defer readiness EOF until strictly
before BOOTTIME 135 s. PID 1 requests Download immediately on the
resulting failure. Neither the result nor its availability may extend
the host recovery window, guardian deadlines or Android reserve.
The original M4 observation cap remains grant deadline −680 s.
Only the common section's pre-EOF guest exception applies. Preserve
[Common F1](../DEVICE_ACTION_CONTRACT_DETAILS.md#common-f1-invariants)
rollback without host waiting (rev-158 lines 1738–1739), the
[pilot](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-pilot)
standard original-A attempt despite incompletion (rev-158 lines 3688–3689),
[USB1](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-usb-first-service)
recovery independent of station, LAN, observer and classification
(rev-158 lines 3967–3968), and the
[observed service](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-observed-service)
independent fallback without a diagnostic gate (rev-158 lines 4078–4079).

Allow at most one 183-byte authenticated datagram on UDP 48480 to the
fixed host. Bind the fresh /wifi.key and /identity/binding to this
one-operation task and exact image. Preserve at most 64 private raw
captures of ≤184 bytes each before parsing. Set capture_saturated at 64.
Limit all distinct-boot conclusions to the retained valid records.
Before boot attribution require 32,000 ≤ start ≤ snapshot < 135,000 ms
and station entry below 115,000 ms. Use floored BOOTTIME milliseconds.
A sampled UDC needs a 200 ms timeout, so start + 200 ≤ min(snapshot,
89,000). The 3,000 ms dwell starts no earlier than the first tick.
Gate outcomes requiring dwell need two eligible ticks by the entry
cutoff (start + 400 ≤ 89,000) and snapshot ≥ start + 3,200.
For a write require start + 3,200 ≤ dispatch ≤ snapshot and dispatch
< 90,000. A last UDC other than NOT_ATTACHED after a write requires
dispatch + 200 ≤ min(snapshot, 89,000). Allow equality at the tick
guard and later in-tick dispatch before its own deadline. Require
zero dispatch without a write. Reject producer-inconsistent records.
Report last sampled UDC and write disposition separately from
DIAG_WRITE_NO_ACCEPT. Neither proves continuous nonattachment.
Without an independent boot witness, accept the first valid snapshot
and record its UUID as guest-asserted. Check all later frames.
Ignore same-boot duplicates and mark two or more
distinct valid boot UUIDs DIAG_AMBIGUOUS_MULTIBOOT. With an independent
witness require a match, label it corroborated and reject mismatches.
Retain all raw evidence. This separate passive receiver supplies evidence
only, grants no authority and never delays recovery. No previous
approval, session, unattended dispatch, repeat or replay applies.

### FYG8 V2 station release listener

The [single attended listener comparison](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-station-release-listener)
inherits the [mount comparison](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-station-mount-isolation).
Add only the passive Unix socket in the observation child. No client,
accept, release protocol or guardian change. Preserve the same matched
inventory rule and recovery. Require fresh readiness and a new one-shot
2,100-second attended approval with physical Download available through
verified original return and health. No service, session or replay.

### FYG8 V2 station mount isolation

The [single attended mount comparison](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-station-mount-isolation)
inherits the [station inventory conditions](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-station-inventory-reread).
Isolate the observation child and its descendants. For the same firmware
after USB authorization, use the existing RAM source path visible to the
kernel instead of the private bind alias. Keep the same
bounded host reread and recovery. Require fresh readiness and a new
2,100-second attended approval for one operation with physical Download
available through original return and health. No session or replay.

### FYG8 V2 station inventory reread

The [single attended inventory comparison](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-station-inventory-reread)
retains the ready pair guest and its [STA1 conditions](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-usb-first-station-diagnosis).
Only an initial departure matching the authenticated station coordinates
may spend one sealed reread in the same return window. No transfer retry
or autonomous use. Require fresh checks, physical Download available and
one new 2,100-second attended approval through original return and health.

### FYG8 V2 ready socket pair

The [single attended socket comparison](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-ready-socket-pair)
inherits the [STA1 conditions](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-usb-first-station-diagnosis).
Add only an inert socket pair to the successful control. Require current
readiness, physical Download available and a fresh 2,100-second attended
approval for one operation through original return and health checks.
No service, parallel startup, retry or unattended operation.

### FYG8 V2 station control

The [single attended control](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-station-control)
retains the [STA1 conditions](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-usb-first-station-diagnosis)
after the recovered link negative. Require the successful station binary
reference, current readiness, physical Download available and a new
2,100-second one-operation attended approval through verified original
return. No service, parallel station admission, retry or unattended use.

### FYG8 V2 service identity comparison

The [attended service identity comparison](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-service-identity-comparison)
uses the exact service USB identity after the healthy USB1 negative.
Require a new 2,100-second attended one-operation approval, fresh target
and LAN checks and physical Download availability until verified original
return. The old registration stays consumed. No session grant applies.

### FYG8 V2 USB-first service

The [one attended USB1 service](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-usb-first-service)
combines the proven early station sequence and the observed service.
Only the separate registration may use this order. Require fresh D0,
one exact 2,100-second attended approval, available physical Download,
original BOOT recovery and final health. No automatic admission or
change to the existing autonomous grant.

### FYG8 V2 USB-first station diagnosis

The [single attended STA1 diagnostic](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-usb-first-station-diagnosis)
is separate from the Wi-Fi-gated service. It requires the exact healthy
NO_PROOF parent, fresh review, seven-read preflight, physical Download
availability, one new 2,100-second attended operation and original BOOT
return with final health. The sole station permit follows USB authentication.
No installed media, unattended grant, service qualification or replay.

### FYG8 V2 observed service

The [one attended SVO1 operation](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-observed-service)
requires original LAN180 closure and separate apparatus review. Require
a new exact attended approval, 2,100 seconds for one operation including
original BOOT restore and final health. Keep physical Download available.
A timeout may cancel only workload execution. A verified early return
never counts as 170 seconds of throughput or automatic qualification.

### FYG8 V2 registered LAN observation

Use only the [reviewed LAN180 family](../DEVICE_ACTION_CONTRACT_DETAILS.md#registered-fyg8-v2-attended-lan-diagnostics).
Require a fresh exact 2,100-second attended operation, qualified current
entry, confirmed target, live LAN binding, foreground health and physical
Download availability through restored Android health. No automatic
admission follows. The separate LAN path may fail while USB progress
continues. Keep the original return attempt independent of both results.

### Autonomous S22+ research session V1

After W3 qualifies, one operator grant `APPROVE S22PLUS AUTONOMOUS SESSION V1 <runbook sha256> <days>d <runs>/day` (1 to 30 days, 1 to 96 candidate BOOT transfers per local calendar day) opens a session on this exact handset, driven per [the autonomous cycle runbook](../S22PLUS_AUTONOMOUS_CYCLE_V1.md). Within it the agent may design, build and qualify candidates and run them through the existing mainline RAM-v1 runner — candidate BOOT transfer, observation, release, Download, original-A transfer and fresh rooted health — without another approval per run, up to the daily run limit. No minimum interval between runs is set; the previous run must be durably closed with healthy original-A Android before the next candidate transfer. Each candidate must use a kernel with the qualified Gunyah watchdog driver, arm the watchdog from the coordinator before its experiment through the qualified one-shot permit owner, and keep the guardian and the standard return route, and pass its H0 tests, VM qualification, isolated Odin parse and the mechanical denylist check before its transfer. The agent may vary modules, overlays, kernel source and configuration, PID1/coordinator code and MMIO, DCS and memory access within the candidate. The adopted single MAX77705 `COM_USB` route write and the reviewed protected B-only UFS admission are permitted fixed effects.

A fresh registered FYG8 V2 study may run as a SESSION candidate under
this grant when it meets every session condition. Use its registered
delivery, qualification and fresh readiness checks with the same mainline
RAM V1 runner. Registration alone grants no authority.

Permanently forbidden in the session (the denylist): any partition payload other than BOOT, and any UFS write outside the reviewed protected B-only admission; RPMB, EFS, persist, modem, bootloader and partition tables; fuse/QFPROM, secure-world, hypervisor or modem memory writes; PMIC OTP, charger, battery-protection or thermal-protection changes and rail voltages outside the FYG8 DT ranges; DSI panel MTP/OTP programming and any panel command sequence absent from the stock FYG8 panel command tables; clock or PLL rates outside the FYG8 DT tables; sustained full-brightness static images over 10 minutes; Android-side configuration changes; and any action the common boundaries forbid. A candidate whose mechanical denylist check and, for every class the check cannot decide, one recorded independent automated review cannot show it within the denylist is not run. Before each candidate transfer, the last original-A health read must show debug level LOW (`0x4f4c`) and battery temperature between 0 and 45 °C.

The session ends at expiry, operator stop, or the stop conditions in the common delegation. Only the operator records the grant, by running the cycle tool's grant command on an interactive terminal; an agent recording, renewing or extending a grant is a forbidden effect. Physical recovery remains the fallback; a needed physical action is a stop condition. Every run keeps its own journal, closed record and committed report; GOAL.md and the runbook's cycle log carry the state any successor driver resumes from.

### uniLoader-to-Android comparison V1

The [loader Android control](../S22PLUS_LOADER_ANDROID_V1.md) adopts one ordinary
attended boot-only F1 operation through the existing V3 Session. It preserves
the current ABL FDT and assembled initrd, inserts a qualified loader before
the exact original-A FYG8 kernel, and proves a unique loader-created marker
with fixed same-boot candidate Android health. Normal return uses one freshly
bound Android Download command and original-A transfer/health; failure keeps
attended physical Download/original-A recovery. It requires current independent
review, exact candidate qualification, a returned finite one-operation grant
and actual attendance. It grants no native_data effect or native admission.
The same named mainline foreground preapproval D0 and `ready` CLI are adopted
for this schema-exact comparison task, with unchanged fixed original-A reads,
owner exclusion and freshness. Preparation/review alone performs no effect.

Its optional schema-exact LOGM control adopts only the linked policy's one
128-byte header-preserving diagnostic slot and preallocated 128-byte final-FDT
report. Exact live region/CPU guards, actual-code/EL qualification and current
independent review are required. Fixed raw FDT/last_kmsg reads occur between
complete proofs of the same candidate Android boot before ordinary return,
within the original window. Diagnostic negatives do not replace health or
imply a failure cause; acquisition failures retain the stopped original owner.
Static candidate frames do not prove same-attempt or reset retention. The
finite attended grant and original-A/no-replay rules remain unchanged.

The linked policy also defines its exact paired boot timing variant. Each
arm is one ordinary attended loader comparison. Both may read the architectural
counter at the named post-guard points and add the fixed 128-byte final-FDT
timing report. The LOGM-on arm retains the existing single-slot effect;
LOGM-off skips that call. Two fixed 128-byte FDT reads within the linked
same-boot bracket replace the original LOGM capture for these arms. Fresh
independent review, exact per-arm qualification, physical Download recovery
and the separately returned finite attended grant apply.

Its mutually exclusive schema-exact mainline-prefix witness adopts only the
linked policy's sequential two-Image boot, fixed return before
`record_mmu_state`, unchanged two-slot V1 writers and 256-byte live-FDT report.
The enlarged loader uses independently qualified staging and union runtime
guards. One fixed report read remains between complete candidate Android
proofs inside the original window. Prefix execution/return, post-call static
frame comparison and complete mainline boot are distinct claims. This variant
adds no post-closure reader, reset, storage effect or automatic recovery.
Fresh source review, exact qualification and the same returned finite attended
grant are required; original-A recovery and consumed no-replay remain intact.

### ML030 mainline UFS link V1

The operator-adopted [ML030 mainline UFS link policy](../S22PLUS_MAINLINE_UFS_LINK_V1.md)
selects the separately incorporated common boundary-3 delegation for one
attended boot-only experiment on this exact target. It admits only the
policy's qualified ML030 four-package RAM root and fixed late module.
The same-boot five-minute witness, 540-second host/guest ceilings, 15-second
module budget, six fixed local UniPro commands and one link attempt define
the complete new hardware scope. SCSI, media, partition, ICE/key and
media-backed filesystem operations remain excluded.

This target adoption is gated on independent review of the actual execution
and recovery implementation. The current RAM variants do not select this
schema. A live ML030 owner must bind this policy and the common details,
its exact artifact closure, the existing target lease/consumption/transport,
fresh health and rollback evidence, and a returned finite one-operation
1800-second approval with attendance. Normal late Download is bound to
the authenticated final link result and settled power/USB state. The
original physical Download recovery, one original A total, final rooted
health and no-replay boundaries remain mandatory. The separate normal
return and fallback share the original durable owner. Existing grants
cannot be repinned or reused for ML030.

### ML031 mainline UFS link followup V1

The operator-adopted [ML031 followup](../S22PLUS_MAINLINE_UFS_LINK_FOLLOWUP_V1.md)
selects the separate common boundary-3 delegation for its single fresh
candidate on this exact target. It retains the preceding ML030 closed
hardware, observation, permit, return and recovery conditions, including
120/300/540/15-second bounds, one link attempt and one original A total.
Its reviewed exact source/artifact admission, fresh target/health/rollback
checks and separately returned one-operation 1800-second attended approval
remain mandatory. The fixed cue caller uses only the existing bounded attach
condition and operation-local interlock, with no added device command or
window extension. ML030 remains consumed; no old approval, source binding or
journal may be repinned. This adoption does not admit any further successor.

### ML032 mainline UFS link refreshed-census followup V1

The operator-adopted [ML032 followup](../S22PLUS_MAINLINE_UFS_LINK_CUE_REFRESH_V1.md)
selects its separate common boundary-3 delegation for one fresh candidate on
this exact target. The closed ML030 hardware, witness, permit, return and
recovery scope remains unchanged, including 120/300/540/15-second bounds,
one link attempt, one N and one original A total. Exact reviewed source and
artifact admission, fresh target/health/rollback checks, usable Download
recovery, a separately returned one-operation 1800-second approval and current
attendance remain mandatory. The corrected cue caller selects the latest
census after owner guards and retains final latest/raw/state/deadline checks
and the existing interlock. It adds no device effect or time extension.
ML030 and ML031 remain consumed, and no old approval, source binding or journal
may be repinned. No further successor is admitted by this adoption.

### ML033 mainline UFS link timely-attach followup V1

The operator-adopted [ML033 followup](../S22PLUS_MAINLINE_UFS_LINK_TIMED_ATTACH_V1.md)
selects its separate common boundary-3 delegation for one fresh candidate on
this exact target. The closed ML030 hardware, witness, permit, return and
recovery scope remains unchanged: 120/300/540/15-second bounds, one link attempt,
one N and one original A total. Exact reviewed source/artifact admission,
fresh target/health/rollback checks, usable Download recovery, a separately
returned one-operation 1800-second approval and current attendance remain
mandatory. The unchanged cue caller retains all owner, latest-census,
raw-integrity, state and deadline checks and its physical-action interlock.
Approximate timing targets grant no exception or new device effect. Consumed
ML028 and ML030–ML032 cannot be repinned or replayed; this adoption admits no
further successor.

### ML034 mainline UFS link USB-admission followup V1

The operator-adopted [ML034 followup](../S22PLUS_MAINLINE_UFS_LINK_USB_ADMISSION_V1.md)
selects its separate common boundary-3 delegation for one fresh candidate on
this exact target. Its new Image/module retain every USB/PM/ICC/BCM predicate
and add only the fixed diagnostic report and pre-hardware trylock-only whole
coverage recheck described by that policy. At most 25 attempts in 250ms and
the original 15-second budget, complete unwind, immediate non-lock failure
and late-success release are mandatory. No PM resume, vote, hardware retry or
second begin is admitted. Exact independent review and source/artifact binding
select version 2; legacy candidates retain their original report schemas.
The closed ML030 hardware, witness, permit, normal-return and physical-recovery
scope remains unchanged: 120/300/540/15-second bounds, one link attempt, one N
and one original A total. Fresh target/health/rollback checks, usable Download
recovery, a separately returned one-operation 1800-second approval and current
attendance remain mandatory. The retained cue caller and physical interlock
remain unchanged. Consumed ML028 and ML030–ML033 keep their original bindings
and cannot replay; this adoption admits no further successor.

### ML035 mainline UFS link BCM-alias followup V1

The operator-adopted [ML035 followup](../S22PLUS_MAINLINE_UFS_LINK_BCM_ALIAS_V1.md)
selects its separate common boundary-3 delegation for one new exact candidate.
Its reviewed Image removes six unused display BCM objects/registrations from
the fixed SM8450 GEM, MC and MMSS providers, preserving all node definitions,
binding indices and normal BCMs. The exact no-display DT and disjoint graph
bind the changed ordinary boot-time vote production. ML035's own exact
qualification selects the unchanged version-2 report. The complete ML034 USB
admission/report predicates and ML030 closed late-hardware, witness, permit,
normal-return and physical-recovery conditions remain mandatory, including
120/300/540/15-second bounds, one link attempt, one N and one original A total.
Fresh exact source/artifact review, target/health/rollback checks, usable
Download recovery, a separately returned one-operation 1800-second approval
and current attendance are required. The cue caller and physical interlock
remain unchanged. Consumed ML028 and ML030–ML034 retain their original bindings
and cannot replay. No further successor is admitted by this adoption.

### Reusable mainline UFS capability V2

The operator-selected [shared V2 scope](../S22PLUS_MAINLINE_UFS_CAPABILITY_V2.md)
adopts the separate common boundary-3 delegation for the fixed reviewed
Image, one reviewed module of a report version in the shared policy's version
table and key-only candidate schema. The exact
capability and its independent review bind common/target authority, fixed
artifacts, reachable source and retained evidence. New keys and deterministic
derived identities need fresh machine qualification; unchanged capability
review is reusable. Other functional, authority, recovery or health changes
and new hazards require scoped review. Each operation retains a separately
returned exact one-operation 1800-second approval, current attendance, fresh
target/health/rollback binding and usable physical Download recovery.

Except for the explicit V6–V12 specializations below and versions adopted
under the common version envelope through the shared policy,
all original guards remain. The 120/300/540/15-second bounds, one module permit,
six local UniPro commands, at most one link command and one N/original-A total remain.
In V4/V5 only the shared policy's certified settled pre-overlay coverage refusal
gains its narrow normal Download path; stage two and later remain excluded.
Unobserved predicates remain unobserved, and refusal retains UFS NO_PROOF.
The separately reviewed V5 scope preserves the original HCE read and permits
only the shared policy's five bounded additional HCI reads after a defined
nonzero HCE value. Raw captures are separate from predicate evaluation, and
all such refusals retain physical Download/original-A recovery. V5 adopts no
added HCE write, status clear, reset reordering, guard relaxation or new return class.
The existing foreground mainline preapproval D0 applies to a prepared V2 task.
The separately reviewed V6 scope adopts only the shared policy's initial
stage-two HCE handoff: exact enabled-state admission, two pre-stop pin reads,
final HCE continuity, one HCE-zero write, one-ms/original-budget HCE polling,
and unchanged post-state guards before the existing later hardware path.
HCE zero keeps the cold path; crypto/unknown state, drift, late completion or
failure refuses without retry, status clear, reset reordering or failed-stop
re-enable. Stage six cannot repeat handoff. The tagged report separates
pre-admission, stop issuance/completion and post-predicate evidence, and
retains the 256-byte envelope. V6 separately adopts the shared policy's one
pre-USB recovery child, fresh authenticated arm/liveness evidence, single
ordinary Download slot, 555/570-second guest recovery schedule and original
N-launch-plus-660-second host arrival cap. Result-bound early return is the
default after completed results; unclear results retain the same finite child
attempt. Exact new-generation Download may admit original A independently of
functional proof. Existing A intents never replay; failed automatic arrival
retains attended physical Download. Research 120/300/540/15-second bounds and
conditional unattended F1's NOT ACTIVE state remain unchanged.
The separately reviewed V7 successor inherits the V6 handoff and automatic
return/recovery, replacing only the four CTL direction checks with exact
`0x0000000b` configuration and preserving the IO bit-0 latch-high check. Their
existing pre/post-handoff and pre/post-GCC order, budgets and pulse/release
remain. This admits the existing pulse with CTL bit 31 clear, without a CTL
write, generic TLMM activation or electrical/pulse-efficacy claim. Whole CTL
drift refuses; unknown upper IO bits remain preserved. The distinct V7 tag
changes condition 10/11 meanings to RESET_CONFIG/RESET_LATCH_HIGH without
reinterpreting old records. All shared-policy V7 conditions and unchanged
kernel/DT/overlay identities, coherent review and fresh exact qualification
are mandatory. ML040/ML041 stay consumed; no review or healthy closure grants
an unattended run or transfers an old approval to the successor.
The separately reviewed V8 successor admits UCRDY 0 or 1 at the three existing
disabled-HCS sites under the shared policy's exact mask changes (0x39 to 0x31
at both quiescence calls, 0x9 to 0x1 at final pre-enable). All other conditions,
existing full-HCE-zero checks, order and budgets remain. It retains the initial
same-read 0x39-masked HCS sample separately from the 0x31 failure predicate,
with a distinct unsigned V8 tag and unchanged field/byte bounds. It does not
prove the cause of ML042's ready bit, electrical state or a new UCRDY 0-to-1
transition after enable. Enabled command readiness and exact local/link proof
remain unchanged. No extra read, wait, status write, retry or new effect is
adopted. V7 automatic-attempt and attended original-A rules remain; the shared
V8 conditions, independent review and fresh artifact qualification are required.
ML042 remains consumed and this adoption alone grants no physical execution.
The separately reviewed V9 successor additionally permits only the shared
policy's initial-stage exact UIC completion acknowledgement: pre-stop IS 0x400,
one timely HCE stop, exact post-stop IS 0x400, all eleven guards, fresh full
HCE zero and IS 0x400, then one constant status write and one timely whole-zero
readback inside the original budget. Initially zero, cold-entry and differing
pre/post words retain their specified paths. Pending later-guard refusal,
drift, missing/late/nonzero readback preserve their separate evidence and
never retry. Its new tag and prefix/site table are mandatory; stage-six and
enabled-command strict IS-zero checks and existing own-local completion
handling stay unchanged. No fault-bit clear, extra command/reset, new deadline
or unattended effect is adopted. The shared fixed V9 module, coherent review,
fresh exact qualification and returned finite attended approval are required.
ML043 remains consumed; observed samples do not prove event origin or W1C cause.
The separately reviewed V10 successor retains V9 and adds only the shared
policy's first HCI_CFG1 existing-read branch evidence. The two reads, one OR
write, short-circuited budget, EIO and subsequent HCE-one ordering are unchanged.
Its exact new tag/33-field decoder distinguishes bit-readback, budget and pass
without added access, retry or cause/old-run inference. The fixed self-capture
cue CLI uses the existing raw acquisition API, separate prepared directories
and original-window display suppression; all attach predicates, one cue and
actual operator-resolution interlocks remain. Exact module/capability review,
fresh artifact qualification and a separately returned finite attended grant
remain required. ML044 stays consumed and all original recovery/no-replay
conditions remain binding.
The separately reviewed V11 successor retains V10 except for the shared
policy's first CFG1 bit-0 assertion. The existing ordered write and two reads
stay in place; post bit 0 is data, and the original budget is checked before
HCE one for both bit values. All other predicates, fixed effects and recovery
limits remain. A distinct V11 tag and typed outcomes admit the later path
without a new wait, access, retry or ordering change. The exact source/artifact/
owner review and fresh qualification bind this functional correction; it is
not key-only V10 reuse. Cause, old-run interpretation and guaranteed hang
recovery are not inferred. ML045 remains consumed; current finite attended
approval and usable physical Download are still required before execution.
Report V12 inherits V11 and records only the existing first rejected link-poll
IRQ_STATUS sample in the interrupt field before its EIO return. Its distinct
tag binds the full-word observation and the unchanged local, completion,
one-link and recovery paths. No additional MMIO, clear or retry is admitted.
The fixed module, reviewed source closure, fresh candidate qualification,
current finite attended grant and usable original-A recovery are required.
ML046 remains consumed under its original V11 semantics.
Later report versions adopted under the common version envelope apply on
this target through the shared policy's version table and their exact
independent review, without a target amendment. Every per-operation
requirement in this section still applies to them.
Its exact common delegation, fixed artifact, independent capability/owner
review and fresh candidate qualification are required before selection.
There is no standing effect grant, replay or transfer of another target's
authority. A new candidate requires prior validated healthy closure and no
unresolved owner. All consumed artifacts, approvals and journals stay intact.

### Mainline RAM/USB first boot V1

The [mainline RAM/USB policy](../S22PLUS_MAINLINE_RAM_V1.md) adopts one ordinary
attended boot-only F1 operation through the existing V3 Session and its exact
mainline adapter. Its source-bound independent PASS_GO, qualified exact
candidate, original Android rollback/recovery, fresh rooted Android health,
finite returned operator grant and actual physical attendance are required.
The scope is RAM PID1 and authenticated USB2 evidence followed by the policy's
physical or schema-exact normal Download and original-A return/health. It grants no native baseline admission,
Linux storage access, installed-root execution or automatic recovery claim.
Preparation and this adoption text alone perform no device action.
Its original-A return health, including the existing health-only continuation,
uses the policy's fixed boot-ID-first readiness and properties reads. Command
counts, deadlines and complete seven-read health acceptance are unchanged.
Raw diagnostic boot identity supplies no health, recovery or replay authority;
preapproval/preflight, post-closure D0 and other profiles retain their commands.
Its named preapproval `ready` D0 entry is bound to the current foreground
S22+ research task without physical attendance or a per-read request. It reads
only fixed identity/root/partition-digest health and host/lane evidence, refuses
an unresolved F1 owner, and grants no control, payload or run authority.

The same policy's schema-exact optional `debian_ram` qualification adopts the
fixed packaged SysVinit RAM PID1 and one direct runlevel-2 evidence child.
Its exact signed package/CPIO closure, standard package/libselinux startup
effects, separate wire proof and initial-namespace proof limits are defined
in that policy. Exact artifact qualification and current independent review
are required. It grants no Linux storage, installed-root, general command,
reset or automatic-recovery capability. It retains the finite attended grant,
original observation window, bounded physical attach condition, separate
physical Download/original-A return, final health and consumed no-replay rules.
It is mutually exclusive with `entry_park`; preparation alone is H0.

The [one attended SCM binding observation](../S22PLUS_MAINLINE_SCM_USB_V1.md)
adopts the exact qualified moduleless Debian RAM image specified there. Its
SCM platform probe, wait-queue handling, shared-memory bridge, dump/debug
configuration, QTEE query and dependent platform initialization have the
closed scope of that policy. It uses the existing fixed foreground preapproval
D0, one finite attended mainline RAM operation, one authenticated USB
observation and physical Download for the original-A return. Exact source
review, current identity, usable recovery and final Android health apply.

The [one attended MAX77705 USB switch observation](../S22PLUS_MAINLINE_MAX77705_USB_V1.md)
adopts the exact qualified moduleless Debian RAM image with the read-only
MAX77705 observer specified there. Its built-in SCM platform probe, wait-queue
handling, shared-memory bridge, download-mode and SDI requests, QTEE query and
dependent platform initialization, its SE5 I2C enablement, the observer's bus
effects (at most 32 `CONTROL1_R` mailbox commands, register-address writes for
reads, no register value written to the PMIC or FSA4480, never `CONTROL1_W`,
and reads that clear the volatile `UIC_INT` and `CC_INT` latches) and the
disabled MPSS, UFS, SD, remote processors, TLMM and `gpi_dma0` have the closed
scope of that policy. It uses the existing fixed foreground preapproval D0,
one finite attended mainline RAM operation with the ordinary attach cue and
its operator-resolution interlock, one authenticated USB observation and
physical Download for the original-A return. Exact board qualification,
source review, current identity, usable recovery and final Android health
apply. It grants no `CONTROL1_W`, Linux storage, reset, automatic-recovery or
replay capability.

The [one attended MAX77705 USB route intervention](../S22PLUS_MAINLINE_MAX77705_ROUTE_V1.md)
adopts the exact qualified route board image specified there. Its kernel
Image and loader-handed DT are those of the MAX77705 observation above, so
the same SCM, SE5 and disabled-subsystem scope applies. Its observer has the
read-only bus effects of that observation plus at most one gated
`CONTROL1_W(COM_USB)` (`0x09`, Samsung's bulk opcode write `[0x21, 0x06,
0x09]` with the `0x41` strobe) after the gadget is bound, never retried. It
uses the existing fixed foreground preapproval D0, one finite attended
mainline RAM operation with the ordinary attach cue as the fallback and its
operator-resolution interlock, one authenticated USB observation and physical
Download for the original-A return. Exact board qualification, source review,
current identity, usable recovery and final Android health apply. It grants
no other `CONTROL1_W` value, no second write, no PMIC, charger, PD or FSA4480
write, and no Linux storage, reset, automatic-recovery or replay capability.

The [single attended Wi-Fi PCI enumeration](../S22PLUS_MAINLINE_WIFI_ENUMERATION_V1.md)
adopts only the named successor AP and the same enumerated effects. The first
AP and grant remain consumed. Both delivery files require the same-Odin
preflight at their exact final paths. Its
source-reviewed owner uses the foreground mainline preapproval D0, one finite
returned operator grant, physical attendance, the timed original-A return and
the original owner's physical fallback. Its fixed reports cannot control the
device. The full Wi-Fi station remains outside this scope.

The separate [attended Wi-Fi station](../S22PLUS_MAINLINE_WIFI_STATION_V1.md)
originally adopted the bounded attended F1 delegation for its exact two-step
MAC-control series. Both initial station APs are consumed. Physical
attendance, exact qualification of both images, the original
Android return and fresh preapproval health for each step remain required.
That two-step series has closed. Following its second healthy return, the
same policy admits one exact control-ring observation AP with its own
one-step series approval, 1,800 s reservation, fixed index sampling limits,
attendance, recovery and fresh health as specified there.
The ring trial closed healthy. The same policy now admits one finite attended
Wi-Fi cycle with up to three independently qualified station candidates after
the named closure, restricted to its module changes and fixed network trial.
One approval covers its slots within two hours. Each launch needs an exact
reviewed admission, prior healthy closure, full recovery budget and fresh D0.
The separate [Internet trial](../S22PLUS_MAINLINE_WIFI_INTERNET_V1.md) adopts
one exact station image after the successful gateway closure. Its one bounded
public DNS query and HTTPS HEAD require the new attended one-operation grant,
station binding, fixed destinations and original-owner recovery specified there.

The [one attended no-touch MAX77705 route run with timed return](../S22PLUS_MAINLINE_MAX77705_ROUTE_TIMER_V1.md)
adopts the exact qualified route-timer board image specified there. Its
kernel Image, loader-handed DT, observer bus effects and write gate are those
of the route intervention above. It has its own wire identity, and it has
no attach cue. Its PID1 arms the reviewed ML050 timer child before USB setup
and closes its IPC. The child alone owns one ordinary `RESTART2("download")`
at guest BOOTTIME 555 s, never at or after 570 s.

The original owner returns through the ML050 timed path. It waits for an
exact new Download generation within N launch plus 660 seconds, then
performs one original-A transfer and rooted Android health. This applies
after the evidence step completes and after it stops.

The scope uses the existing fixed foreground preapproval D0 and one finite
attended mainline RAM operation. The operator stays present, with physical
Download available as the fallback, and is asked to perform no action.
Exact board qualification, source review, current identity, usable recovery
and final Android health apply.

It grants none of the following:
- a cue;
- any other `CONTROL1_W` value, or a second write;
- a PMIC, charger, PD or FSA4480 write;
- a wire Download command or early commit;
- a hardware or hypervisor watchdog;
- Linux storage access;
- unattended, retry or replay capability.

The [UFS V13 route composition](../S22PLUS_MAINLINE_UFS_ROUTE_V1.md) adopts the
common delegation of that name. It runs the adopted report-v13 late-UFS
experiment with the route write, so that USB enumerates without a replug.
Its kernel Image and DT differ from the V13 capability only by I2C GENI and
SE5 enablement, as in the MAX77705 observation. Its module is the fixed V13
module, unchanged. Its observer is the V13 observer with the
route observer's reads and single gated write. It has no attach cue. It uses
the existing fixed foreground preapproval D0 and one finite attended
mainline RAM operation. The operator stays present, with physical Download
available as the fallback, and is asked to perform no action. Exact
capability and candidate qualification, source review, current identity,
usable recovery and final Android health apply. It grants nothing beyond
V13 and the route write.
This target also adopts the common witness-floor variant of that composition.
It applies only to an exact capability whose fixed inputs carry
`witness_floor_ms = 60000`. In this variant the second same-boot witness
needs a guest BOOTTIME of at least 60 seconds instead of 300 seconds of added
uptime. Its kernel and module are the common rebuilds whose only source
differences are 60-second boot-time floors, in the RPMh transport authority and
the V13 module, instead of 300 seconds. Every other route-composition
condition, limit and requirement above is unchanged.
This target also adopts the common mainline UFS storage envelope of that
witness-floor variant, for an exact floor capability with module report version
14 to 17. After the completed link, the module reads the device's capacity,
the primary GPT and the one test block at LBA 62,305,152 through its own fixed
UTP commands. From report version 17 it writes the fixed pattern to that one
block, only over zeros, and reads it back; it writes no other block. The
target also adopts the common phase 2c Android read of that block and the
common series approval for these steps. It also adopts the common read-only
upstream UFS handover (step 4b) for an exact floor capability with module
report version 18: the upstream `ufshcd`, `ufs-qcom` and QMP UFS PHY drivers
behind the compiled write gate, LU discovery and direct block-layer reads of
LBAs 1–3 and LBA 62,305,152 of LU 0, with no write, mount or series step. It
also adopts the common read-only native_data mount (step 4c) for an exact floor
capability with module report version 19: the version-18 handover, then GPT
entry 41 checked against its pinned first block and mounted read-only with
`noload` inside the kernel, six fixed file digests, the release and an
unchanged first block, with no replay, repair, write, execution or series step.
It also adopts the common writable native_data mount (step 4d) for an exact
floor capability with module report version 20: the version-19 steps with a
structurally admitted first block, then a gate write window limited to
native_data, a read-write mount that replays the journal, one 64-byte marker
file, a clean release and a read-back, with no other write, execution or series
step.
The V21 exception in the pinned common details admits the exact read-only
installed Debian census AP to one attended 1,800-second operation, after its
independent capability and owner review and returned exact grant. Its host
uses the sealed archive table to interpret the authenticated counts. A
completed measurement never admits installed execution.
The separately pinned V22 boot-only candidate may perform one attended
read-only census with bounded path identifiers under the common V22 exception,
using the same return and 1,800-second single-operation owner. It requires a
fresh capability review and returned approval. V21 remains consumed.
Every other witness-floor condition, limit and requirement above is unchanged.
The [read-only installed PID 1 profile](../S22PLUS_MAINLINE_RO_PID1_V1.md)
adopts the separate common exception for the single `dc6587a2…` AP. Its
4,276-byte kernel report and 216-byte installed-root report select immediate
same-connection original-A return after verification. The 555-second fallback,
continuous attendance, fresh exact grant and final Android health apply.
For future installed-root integration, adopt the [attended mainline server goal](../S22PLUS_MAINLINE_SERVER_GOAL_V1.md)
as the parent scope for moving between installed PID 1, Wi-Fi and LAN SSH
within one returned finite grant. A reviewed topic adapter must enroll before
its first device effect. The prior exact-image profiles keep their own grants.
Adopt the [single-mount installed PID 1 child](../S22PLUS_MAINLINE_SINGLE_MOUNT_V1.md)
for its exact qualified boot-only AP within that goal.
Adopt the [installed network child](../S22PLUS_MAINLINE_INSTALLED_NETWORK_V1.md)
for the two enrolled network milestones in one attended operation on its exact
qualified AP. The original-A and USB recovery owner remains the same.
Adopt the [base-v1 child](../S22PLUS_MAINLINE_BASE_V1.md) for its exact
qualified boot-only AP within that goal, after the installed-network owner
closed healthy. `maxcpus=1` and the one-CPU decoders are unchanged.
Adopt the [SMP child](../S22PLUS_MAINLINE_SMP_V1.md) for its exact
qualified boot-only AP within that goal, after a validated, healthy base-v1
pass. The base-v1 child keeps its exact Image and its one-CPU clauses.
Adopt the [installed-service reconnect child](../S22PLUS_MAINLINE_SERVICE_RECONNECT_V1.md)
only for the exact boot AP `e84fff7b4fb96fdc8fecd25a411b21469e3be279a00be196fb7ca44677c529c1`
after the sealed healthy SMP closure and under the common M2-only delegation.
A separate one-operation attended parent, verified physical Download and
the original recovery owner are required. Missing final or control evidence
leaves scientific closure unresolved. The earlier grants remain consumed.
For one changed comparison of that same M2 topic, adopt the corrected AP
`cc9d9fa5982fab284ddc35f188266c0c92a2fd9dbda6ca16b041bfb0b9b73e18`
only after the exact recovered first-trial closure and under the conditions
in the linked child policy. This admits a separately approved prospective
trial. The first scientific result remains NO_PROOF.
After the separately verified December 4 pre-transfer stop, adopt one fresh
attended owner for the first transfer of that exact corrected AP, under the
child policy's pre-transfer successor conditions and empty Download census.
The earlier departure, grants and Android recovery remain consumed.
For the exact healthy M2 PASS successor, adopt the [short USB service measurement](../S22PLUS_MAINLINE_M3_SHORT_BASELINE_V1.md)
only for boot AP `acb934594e868318e42e44cbf443e00b69c27ceec88524fcd8387fe58d4807ef`
under the common M3 delegation, its separately returned single-operation attended parent
and original Download and Android recovery. Apply the empty pre-departure Download census.
For the healthy M3 PASS successor, adopt the [ten-minute installed Wi-Fi observation](../S22PLUS_MAINLINE_TEN_MINUTE_WIFI_V1.md)
for the sole boot AP `496e23234e788cd7a3efae76e176ce4cf422933c90afb6aaaf659a685bd11dc9`.
For this child alone apply the common 775/780/795/825/840-second guest limits and the original
host N+930-second Download arrival and dispatch cap in place of the earlier service and reset
limits and N+660-second arrival. Require the existing physical Download and original-A recovery,
fresh exact health, empty pre-departure census and a separate one-operation attended parent.
After the original thermal-stop closure, adopt the [45/50 °C ten-minute successor](../S22PLUS_MAINLINE_TEN_MINUTE_WIFI_V1.md#attended-cpu-temperature-successor)
for the sole new boot AP `f55cd57d705411d74110eef1f5fe6017cb07f26b8c72a641388b94cbb9903fe7`. The first ten-minute candidate is consumed.
The common successor applies only to the 17 CPU sensors. Preserve the exact original return owner,
795/825/840-second early/fallback/latest reset limits, N+930-second host bound and fresh one-operation attended parent.
Research and host qualification may advance across topics now.

For the recovered pre-send stop alone adopt the [early-return verification successor](../S22PLUS_MAINLINE_TEN_MINUTE_WIFI_V1.md#attended-early-return-verification),
boot AP `ae4db4d54b1e548437f11917ab9f671df3f5652d85e4a7b019db86eee7272118`, with the same exact guest and host deadline exceptions and one fresh attended parent.


The same policy's distinct `s22plus-mainline-debian-ssh-ram-v1` variant
adds the exact packaged OpenSSH daemon/split executables and one noninteractive
public-key session executing a fixed UID/GID 1000 command. Its complete signed
CPIO, secure root/ancestor modes, account/privilege scope, bounded startup
indication, distinct wire proof and single host-client/raw-capture rules are
in that policy. Actual same-kernel package/SSH success and failure qualification,
current independent review and a new finite attended grant are required.
It grants no general command, Linux storage, reset, automatic recovery or
additional connection/retry capability. Original observation/return/health,
physical attach conditions and consumed no-replay remain unchanged.

The same policy's distinct `s22plus-mainline-debian-download-ram-v1` variant
adopts its four-package RAM SysVinit closure and one fixed authenticated
`RESTART2("download")` from the direct observer child. Its exact qualified
SDAM reboot-reason bitfield, separate existing SCM NODUMP shutdown and ordinary
cold-default PSCI reset are bounded normal control; no partition or Linux
storage access, raw NVMEM writer, new SMC, dump/reset fallback or vendor module
is added. Complete same-socket base evidence, actual driver registration,
operation-local issued-cue closure, fresh Session intent, original host/device
deadlines, one control, fixed 600-second/grant-limited normal arrival window,
exact Download ticket and original-A/final health are defined in that policy.
Current independent review, exact artifact/VM/failure qualification and a new
finite attended grant are required. Normal automatic Download/A is distinct
from automatic failure recovery, which remains unproved; mislanding or an
uncertain control retains the original physical recovery without replay.
This variant is separate from SSH, and its admission alone remains H0.

The same policy's distinct `s22plus-mainline-debian-rc-ssh-ram-v1`
specializes those fixed SSH and Download effects for one packaged Debian
rc2 start and rc6 stop of the same SSH master. The signed closure, one
nonroot fixed SSH command, one authenticated same-socket control and exact
stop receipt are mandatory. Only observed normal Download, original A and
full final health complete the cycle. All attendance, time, one-shot and
fallback limits remain in force; there is no general shutdown, persistent
Linux storage or automatic failure-recovery capability.

The same policy's schema-exact optional `entry_park` diagnostic adopts only
its unconditional V1 `primary_entry` WFE/back-branch before `record_mmu_state`.
It intentionally cannot reach PID1/USB. Complete changed-Image/source/layout
checks and actual-loader EL1/EL2 park and writer-skip fixtures replace any
claim of RAM-PID1 VM success for this diagnostic; independent exact-artifact
review remains required. Its existing two-slot writers, finite attended
grant, fixed observation, original-A recovery/health and no-replay rules are
unchanged. Returned static frames do not prove physical park, unique attempt,
same-boot pairing or past failure cause; zeros prove no execution depth.
This optional experiment creates no functional-admission prerequisite.

The same policy's optional `retained_marker` qualification adopts only its
versioned diagnostic RAM writes in the exact Samsung log slice, with unchanged
header/no-map bounds, fresh artifact qualification and independent review.
V1–V7 use two fixed slots. Positive stage occurrence is separate from USB/PID1
and recovery.
V1 places those slots at loader handoff and kernel entry. Its schema-distinct
V2 successor instead places them before MMU enablement and in early
`setup_arch`, using only the policy's fixed Normal-NC temporary header/slot
mappings after MMU enablement. Both retain the same no-map slice, two-slot
write bound, positive-only evidence and independent exact-artifact review.
V3 instead uses two C sites after FDT setup and after `paging_init`, with the
same guarded temporary writer and explicit qualification of no linear alias
over the no-map log slice. Its two records replace V2's sites; older records
and consumed owners retain their original meaning and authority.
V4 instead places both calls in `start_kernel`, after the returns from
`setup_arch` and `time_init`, with the same guarded writer and two-slot bound.
Its policy additionally qualifies the exact late-fixmap path, live early-map
state, IRQ-masked boot context, no linear alias and complete temporary mapping
cleanup at the later points. Older formats and recovery retain their existing
requirements. It adds no interrupt-delivery, timer-tick or userspace proof.
V5 replaces those sites with calls immediately before ordinary IRQ enablement
and immediately before `rest_init`, using the same writer and slot bounds.
Its policy additionally qualifies the exact bootstrap task, boot CPU, low
preemption count, differing IRQ states and absence of reachable competing
early-map users before task creation. These qualified context properties are
not dynamic fields in the static records. Historical formats and recovery
retain their meanings; no interrupt-delivery or timer-tick claim is added.
V6 replaces V5 with calls in `kernel_init` after the kthreadd wait and after
registered async synchronization, before init-memory freeing. Its policy
qualifies actual preemptible PID1 entry/return context using same-build layout
derivation, late mappings and post-initcall caller/reservation exclusions.
The writer and two-slot bound are unchanged. Kernel PID1 task progress is
separate from RAM-userspace PID1/USB proof, driver success and background
quiescence. Older formats, consumed owners and recovery retain their meanings.
V7 replaces V6 with calls immediately before and after basic setup in
`kernel_init_freeable`. It inherits the policy's PID1 context, late mapping,
reservation and lifetime qualification at the new sites, with actual linked
proof accommodating inlined driver setup and regular initcall loops. The
writer and two-slot bound remain unchanged. A post-basic positive proves
traversal return, not driver success, initramfs completion or background
quiescence. Missing records, older formats and recovery retain their meanings.
V8 replaces that pair with six fixed pre-free-init milestones and entry/return
records for the exact final regular-initcall table. The linked table binds
ordinals; at most 4,096 slots/512 KiB are permitted per kernel-init attempt.
The policy's fixed latched window preserves available leading slots when
history is short and permanently disables that attempt's writes on header
drift. Each record retains two bounded temporary mappings and reverse cleanup;
no mapping remains across an initcall. Fresh actual-code/full-traversal,
cardinality, mapping/context and durable-result-size qualification is required.
This format adds no driver-success, missing-frame localization, shared-boot,
reset-cause, userspace or USB claim. Older reviews/grants cannot authorize it;
the finite attended operation and original-A recovery remain unchanged.
V9 replaces V8's full table trace with the policy's sparse final-table and
deferred-probe observations, within the same 4,096-slot/512-KiB bound. A fixed
DT-derived node catalog and two entry-observed phases distinguish worker,
preparation and actual callback points. Persistent hooks use the reviewed
single-CPU preemption exclusion and dispatcher lifetime boundary, first-entry
tokens and explicit unknown-node buckets. Fresh actual-code, post-free and
real-MMU PID1/worker qualification is required. These are OF associations and
positive reachability, not unique driver identities, complete retries, paired
boots or missing-frame causal evidence. The policy's exact reviewed scope,
finite attended grant and original-A return/health remain mandatory.
V10 retains that catalog and generic deferred observation while adding three
early C points and the policy's exact seventeen-point TLMM observation in three
entry-observed groups. A single latch places priority events at the newest end
of its effective window. First-invocation tokens preserve group/task ownership;
the original driver body and returned values are preserved. Fresh early/late
mapping, bootstrap context, event identity, token and post-free qualification
is required within the unchanged slot/store ceilings. Positive return classes
add no GPIO-correction causality, same-boot pairing, missing-frame localization
or retention-coverage claim. Original-A recovery and finite attended authority
remain unchanged; earlier artifacts retain their original provenance.
For the one exact ML049 AP and kernel, the same policy's
[retained UDC observation](../S22PLUS_MAINLINE_RAM_V1.md#ml049-retained-udc-observation)
specializes the RAM-only profile with its fixed late configfs binding and UDC
state observations, two authenticated slots in the same 256-byte Samsung log
window, and its post-closure projection. This scope requires the ML049 and
exact artifact reviews, a cable left untouched, one finite attended grant,
the ordinary physical Download/original-A path and complete final health.
The named post-closure read below also admits this exact image. The older
early marker formats, UFS capabilities and consumed runs retain their own
scope.

The exact ML050 [timed UDC return](../S22PLUS_MAINLINE_RAM_V1.md#ml050-timed-udc-return)
adopts the separately incorporated one-child timer and post-N original-owner
recovery for its fresh UDC kernel/AP only. Keep the cable untouched and
remain present through recovery. The named UDC projection follows original-A
healthy closure under the same fixed reader. The physical fallback stays
available. This adoption requires the exact capability/package and backend
reviews, current D0 and one returned attended grant.

Its named `s22plus_mainline_retention_v1.py` foreground D0 is adopted only after
the exact marked mainline owner closes healthy original A. It performs one
bounded fixed `last_kmsg` read between same-returned-boot health brackets,
without attendance or a per-read request. A fresh invocation after a pure
read failure preserves that failure and repeats only this fixed observation;
no unresolved F1 owner, uncertain effect or prior grant is discharged. The
complete RAM/write, evidence, collection and recovery conditions are in the
linked mainline policy. This adoption alone performs no device effect.

Bounded attended F1 sessions: **REVIEW_GATED_CAPABILITY** under
[the exact S22+ session policy](S22PLUS_FYG8_ATTENDED_F1_SESSION_V1.md).
Its source-bound independent PASS_GO activation receipt and one explicit finite
operator grant are both required. A grant binds at most three reservations/two
hours and an ordered fixed catalog of reviewed READY candidates with exact
rollback and execution identities. Physical attendance remains mandatory.
Only the distinct session execution path may replace the fresh per-candidate
human approvals required elsewhere in this contract with fresh machine-validated
bindings under that grant. Legacy approvals, old manifests and consumed runs are
not repurposed. Missing/stale review, unresolved stops or unproved recovery block
new experiments; already authorized recovery retains its journal-bound rules.
This amendment itself opens no grant and performs no device action.

### Bounded attended native baseline V1

The common-incorporated [native baseline V1](../S22PLUS_NATIVE_BASELINE_V1.md)
defines the separate P385/v0.2.0-rc.3 `native-baseline-v1` owner. Its current
independent source-bound PASS_GO activation, exact N/A artifacts, finite returned
operator approval, physical attendance and usable exact Download recovery are
all required before effects. H0 readiness opens no grant and admits no image.
One grant permits at most three operation reservations and 600 seconds, including
host suspend. Bootstrap uses one previously unconsumed N installation and one
separately intended same-N qualification restoration. Only its complete raw
qualification may admit that exact image/physical target for later normal roles.
Normal baseline roles retain the original installation claim and each consumed
role intent. Ordinary experiments and P383/P384 remain one-shot under their own
unchanged policies; they gain no native-baseline admission by relabelling.

The exact-present native-start path requires current tty guard properties, fresh
fixed authenticated health, the retained boot identity and an unused nonce.
Boot preparation remains once per native boot; clean DETACH is the only session
reentry path, within eight authentications and the original 900-second lifetime.
The original grant/boot/observation deadlines never renew on reauthentication.
Complete same-boot reentry, last DETACH ACK, actual descriptor close and remaining
time/admission permit `NATIVE_CLOSED`. That snapshot grants no future responsiveness
or unattended authority. Any unexplained operation/session failure ends research
and permits only the originally bound exact A, at most once, followed by exact
Android health. A healthy native close and an Android close remain separate
structured terminals; this owner does not synthesize ordinary Process-v2 `CLOSED`.

### Attended resident native baseline V2

The separately common-incorporated [native baseline V2](../S22PLUS_NATIVE_BASELINE_V2.md)
selects the resident wire/runtime profile through the shared baseline owner.
Its exact request binds N and a distinct one-shot E independently, including
both native manifests/AP members/source/key identities and one identical exact
Android A. A complete fresh bootstrap qualification alone admits N for normal
reuse. The initial declarations are P387/v0.2.0-rc.5 and P388/v0.2.0-rc.6;
P385/P386 and their consumed approvals/results are preserved.

Current source-bound independent PASS_GO, exact artifacts, a separately returned
finite attended grant and usable physical Download recovery are prerequisites
to effects. At most three reservations/600 BOOTTIME seconds are permitted.
Experiment starts from fresh authenticated admitted N, installs E once through
the unchanged global content claim, then restores the prebound N only after
E's fixed bounded health workload and exact timely CONTROL/Download. Final N
must prove a distinct boot, health, clean reauthentication and actual final
DETACH/descriptor close. Native service lifetime has no new ceiling; signed
64-bit ordinals, exhaustion and finite host/session bounds remain binding.

`NATIVE_CLOSED` remains a past snapshot. Any unexplained failure stops native
roles and permits only the original shared one-shot A fallback/final health.
Missing completion never permits replay. This review-gated definition opens no
grant, admits no image and proves no live N/E/N roundtrip. Ordinary F1, native
baseline V1, P386's separate observation lane and all other targets retain their
existing boundaries.

### Resident idle USB reconnect V1

The [idle USB reconnect profile](../S22PLUS_NATIVE_USB_RECONNECT_V1.md) is a
**REVIEW_GATED_CAPABILITY** of the resident baseline/research owner. Its fresh
`thermal-v3-reconnect-v1` declaration retains thermal V3 and permits fixed-node
tty reacquisition only while waiting before any OPEN byte, initially or after
the existing completed DETACH cleanup. Raw-mode normalization/readback,
one-close ownership and partial-request/command terminal stops remain required.
Boot identity, authentication ordinals, preparation and sampling persist;
host ACK receipt, current health, grant and journal proof remain independent.

This profile requires current source-bound independent review and fresh normal
qualification before live use. It grants no reset, transfer or failure recovery,
does not resolve an earlier unanswered D0 read, and does not admit a baseline.
Historical P387/P391 images and consumed operations retain their meanings.

### Native baseline with deferred physical recovery V1

The separately common-incorporated [deferred physical V1 policy](../S22PLUS_NATIVE_BASELINE_DEFERRED_RECOVERY_V1.md)
is adopted as a **REVIEW_GATED_CAPABILITY** through the shared baseline owner.
Only a fresh exact V2 request with `execution_mode=deferred-physical-v1`, its
distinct current source-bound independent PASS_GO, returned finite approval,
admitted N and current N/E/A bindings activate this mode. It permits only one
native-origin experiment and at most 600 BOOTTIME seconds. Normal N -> E -> N
may run without attendance. Bootstrap and all absent-mode records retain their
existing attended interpretation.

Failure closes research and retains ownership; the device may remain powered
with unknown activity pending later physical recovery. This explicitly changes
attendance and immediate-recovery timing for that mode only. It does not prove
automatic recovery, quiescence or reliable notification after host death. The
only later partition effect is the original one-shot A, with actual attendance,
exact current physical Download binding, retained recovery closure and final
health. E/N cannot resume after a stop. Definition/review alone creates no grant,
and the consumed live runs remain unchanged.

### Proportional task-scoped research V1

The common-incorporated [proportional research V1](../S22PLUS_PROPORTIONAL_RESEARCH_V1.md)
is adopted as a **REVIEW_GATED_CAPABILITY** in the new
`proportional-research-v1` mode of the shared native-baseline owner. One exact
returned task approval binds the target, admitted N, exact A, permitted
operation/runtime/source-change scope, finite budgets and attended/deferred
recovery. Later in-scope E candidates receive machine-bound child requests
without another human approval. Current independent capability review and
fresh candidate qualification remain required.

Only this mode may admit future E images for fresh repeat experiments after
their original new-mode claim and healthy closure are proved. Historical
consumed E images remain ineligible. New experiments require current target
health and no unresolved F1 owner. The original one-shot A and its frozen
recovery closure remain available after expiry; its actual execution is
attended and never replays an uncertain transfer.

The same capability adopts the fixed native D0 reobservation profile under the
current foreground S22+ research task, without per-read approval. It permits
fresh bounded observation after a pure D0 failure, preserving the old raw and
checking exact target/boot/session identity. The strict legacy OPEN/RX-zero
import is observation-only. Only the new-mode native-start reader may use a
validated new observation tail; no read clears an unresolved F1 owner or
replays CONTROL, E, N or A.

This section expressly specializes the general D0 invocation-stop, D1
per-action approval and V2/deferred exact-E/600-second/no-repeat clauses only
through this new scope/observer. Existing absent-mode records, source pins,
approvals, consumed journals and other targets retain their original meanings.

### Native session V3

The common-incorporated [native session V3](../S22PLUS_NATIVE_SESSION_V3.md)
is adopted as a **REVIEW_GATED_CAPABILITY** for newly prepared V3 tasks on this
exact target. Its clean owner uses the shared global target/F1 exclusion and
consumed-content registry. Only its independently qualified fresh N can earn
V3 admission through the attended two-installation/four-session bootstrap.
Its N/E/N path uses one final authenticated N health/DETACH and actual close;
optional E reentry, physical USB reconnect and HUD acquisition are explicit
task selections. A freshly qualified E may be selected within the approved
native source closure and remaining original budget without another per-image
approval. V3 E content remains globally one-shot.

The common-incorporated [native UFS V1](../S22PLUS_NATIVE_UFS_V1.md) profile is
adopted only for the separately reviewed `thermal-v3-reconnect-ufs-v1` source
closure and an actual finite V3 grant. It initializes eight fixed stock
drivers with their ordinary controller/device setup and SCSI discovery;
kernel metadata probing during discovery is distinct from the explicit LU0
census. It adds no host partition-data writer, formatting, mount or key request.
An attended bootstrap may be followed by an in-scope census within the same
budget, but that census still requires actual N admission and an unused
healthy native tail. Storage access is not modified-GPT recovery proof.

Its `thermal-v3-reconnect-ufs-drain-v1` successor retains the same UFS scope
and adds only bounded delivery of buffered console output after process-group
settlement. Original command/session/output bounds and failed-session recovery
remain; current independent source review and fresh qualification are required.
Historical UFS images, admissions and consumed grants retain their identities.

The common `S22PLUS_NATIVE_STORAGE_CENSUS_V1` metadata-read exception is adopted
only through the V3 `storage-census` operation on already admitted N. Its fixed
native command binds userdata to the FYG8 `1d84000.ufshc` controller's LU0,
checks the actual block node and 4096-byte logical blocks, and reads only the
first six and final five blocks with a repeated geometry bracket. It retains
one temporary mode-0400 LU0 block-node alias `/dev/.s22-gpt-$$` in `/dev` tmpfs
only for the command, refuses a preexisting alias path and removes its own
alias before a successful terminal marker. Failed cleanup stays unproved;
it is never retried as another command. It retains
all metadata privately and requires complete matching GPT CRCs/entries before
claiming `PASS_METADATA_ONLY`. A completed negative census may still close
healthy native after DETACH; protocol uncertainty retains original A recovery.
It consumes one operation at the native attempt and sends no normal CONTROL
or image payload. It cannot write GPT, format userdata, read encryption keys
or authorize a prospective partition split. Those changes require their own
common-boundary review and demonstrated exact restoration route.

The common `S22PLUS_ANDROID_STORAGE_CENSUS_V1` exception is adopted as the
[fixed foreground Android D0 profile](../S22PLUS_ANDROID_STORAGE_CENSUS_V1.md)
for the current native-storage research task, with a current independent V3
capability `PASS_GO`. It starts only after a closed proved original-A Android
return, rederives that provenance and performs fresh before/after same-boot
rooted health around one bounded metadata read through existing Android nodes.
The live `lu0-tail9-v2` selection reads six initial and nine final blocks,
matching the observed backup-array location after userdata; a pre-read extent
check prevents reading userdata. Historical no-profile/tail5 records retain
their original decoder and verdict. Current D0 source approval is separate
from the saved source provenance of the original Android return, so a reviewed
read-profile update does not require another mode change.
It does not consume, renew or need a repeated prompt for an old transition
grant. It cannot reach Android by itself, load a storage module, create a
device node, change a partition, format or obtain encryption keys. A failed
metadata command permits only its one fixed post-read health bracket; another
metadata attempt is not part of that run. No background polling is adopted.

The task's one-to-three-operation, 60–7200-second grant and exact attended or
deferred recovery choice are separately returned by the operator. Bootstrap
and physical USB reconnect remain attended. Native-origin deferred work may
wait in unknown powered activity for later attended original A recovery; it
does not establish automatic recovery. Uncertainty closes research, prior
native tails cannot be retried after an authentication attempt, and an A
dispatch is never replayed. The fixed reviewed host setup is completed before
the grant clock opens. Historical N/E claims and admissions retain their
original meanings and cannot substitute for V3 admission.

### Minimal Android package cleanup after Android32

The common-incorporated [Android-minimal V1](../S22PLUS_ANDROID_MINIMAL_V1.md)
is adopted as **REVIEW_GATED_FIXED_FOREGROUND_D0_D1** for the current explicit
minimal management/return request only. It runs after a rederived closed
Android32 G2 task and fresh exact rooted Android health, with no F1 owner.
Its independently reviewed fixed optional-package declaration, primary-user
uninstall intents, same-boot package checks, one ordinary reboot and bounded
read-only reconciliation are the complete scope. The actual operator request
is recorded once; no per-package approval phrase is required. Effects remain
attended and each intent is nonreplayable. The profile cannot reopen G2, write
GPT, format a filesystem, stage Debian, touch another target or change required
Android/root/connectivity components. Until its source review passes, this
adoption is H0 only.
The common-incorporated four known inventory preparation cases are
adopted only with rederived H0 no-effect retirement and one immutable child
claim per retired preparation. Every ancestor must retain its existing empty
journal and successful same-boot raw health. The metadata acquisition case
must prove the exact host stdout-limit termination; its truncated metadata
remains unproved. The label case must prove a successful metadata prefix and
rejection of the first invalid capture label before its command launch.
The original foreground request
permits fresh reviewed preparation through that unique chain, never another
child after an execution start, effect intent or other unsuccessful/uncertain raw
command. Old records remain unchanged. The same-FYG8 Pass1 consumer-removal
list is reused with the historical 116 keep list plus three debug packages;
APEX, shared/service UID and persistent/default-component exclusions remain.
After independent review, a new direct additional-cleanup request may adopt
the policy's `additional-known` mode: only the four historical extra-report
removal blocks, with all existing runtime exclusions. It requires the policy's
rederived effectful closed predecessor, exact completed-effect journal, full
healthy changed-boot state and one separate immutable child claim. The qualified
same-boot read-only transport stop may be resolved for this prospective scope;
its original `INCOMPLETE` terminal and unproved USB cause stay unchanged.
No prior effect or budget is renewed. After its independent review, the new
explicit consumer-UI request adopts the policy's sole `user-apps` successor
to a closed additional-mode run. Its 31-name declaration excludes all prior
attempted names, and only Play Store is excepted from historical KEEP. Ordinary
enabled states 0/1 are eligible only in this mode; providers/services and all
other runtime exclusions remain. The policy's qualified retained partial
additional closure preserves its original verdict. Both effectful ancestors'
pins and journal lengths/tails remain checked before every command. One child
claim, fresh exact health, the same finite limits and attendance are required;
only the separately reviewed full-checkpoint successor below may follow
user-apps. Its complete retained final health may close a
persistence stop as incomplete in H0, with no additional device read.

The new direct full-cleanup request adopts the policy's `checkpoint-complement`
mode after independent review. One child of the rederived closed user-apps run
uses the complete current user-0 APK complement of effective KEEP/default owners,
excluding all prior attempts. The policy's historical-checkpoint specialization
of old UID/persistent/APEX-path/non-system exclusions applies only to APKs, with
all protected packages and exact root/health retained. The qualified prior
readiness read stop is resolved for this prospective scope by its complete
existing reconciliation; old records remain incomplete and unchanged.
One 3600-second batch, bounded journal preflight, precise consumed PM outcomes,
one ordinary reboot and at most one 300-second read-only close are the complete
scope. Report all residuals separately from batch completion. No checkpoint
descendant, retry, true APEX-module removal, new permission or partition effect
is adopted.

### Native ext4 initialization and witness V1

The common-incorporated [native ext4 V1 policy](../S22PLUS_NATIVE_EXT4_V1.md)
is adopted only as a review-gated capability for this exact target and the
closed P398 Android32 layout. One fixed initializer E and reader N share the
same sealed filesystem UUID, format/checker tools, full GPT and native extent.
It permits one initialization/witness attempt on entry 41, clean unmount,
fresh-boot read-only verification and unchanged Android32 return, only through
the named `native-ext4` operation. No GPT write, reset, Debian rootfs stage,
other-partition data write, repair or retry is authorized.

The task contains only optional fresh reader-N bootstrap and one filesystem
operation, at most two operations and 7200 original BOOTTIME seconds. Attendance
and usable physical Download recovery are mandatory; deferred mode is excluded.
Bootstrap's fourth native session qualifies the fixed partition endpoint.
The existing owner journals the initialization claim before authenticated EXEC,
retains every consumed attempt after failure and sends no further filesystem
command after uncertainty. Only the exact bootloader Download endpoint permits
the original-A recovery transfer, with final rooted Android/GPT/capacity health.
Boot recovery does not undo filesystem writes or qualify an incomplete witness.
Independent exception/closure review, fresh A/B artifact qualification and an
actual returned finite grant remain necessary. This adoption grants no effect
by itself and cannot reopen any prior G2 or cleanup run.

### Native root inspection V1

The common-incorporated [native root inspection V1](../S22PLUS_NATIVE_ROOT_INSPECT_V1.md)
is adopted only as V3's `root-inspect` operation. A fresh one-shot inspector
starts from healthy original A, performs one fixed authenticated native_data
inspection and returns once to the same A with full Android32 health. It earns
no native admission and permits no other operation, E, prior tail, reconnect
or HUD. One returned attended grant binds one operation and at most 1800 seconds.

Exact retained entry-41/GPT binding, partition-only kernel RO protection,
clean-superblock admission and a protected read-only mount precede bounded
marker/tree/file comparisons. Dirty state skips mount. There is no filesystem
write, repair, archive extraction, chroot, installed-code execution, GPT change
or read-only flag clear. P399/P400/P401 and installation claims stay consumed.
Existing V3 original-A physical recovery and health-only continuation remain
unchanged. This profile uses its own source-bound review record, qualified
actual inspector bytes and current machine binding; preparation is not a grant.

Its named fixed Android preparation reads are adopted for the current foreground
task without per-read approval: healthy original-A root brackets, shell-v2,
complete existing GPT metadata and Android32 statfs, with bounded read-only
reobservation after a pure read failure. They cannot mount or inspect native
files or perform control. No experimental image is transferred until the
operator returns the concrete finite grant.

### Fixed mountless native_data evidence V1

The common-incorporated [root evidence V1](../S22PLUS_NATIVE_ROOT_EVIDENCE_V1.md)
is adopted only as V3's `root-evidence` operation. A fresh one-shot reader N
starts from exact healthy original A, performs one fixed authenticated capture
and returns once to A with full rooted Android32/GPT/statfs health. One returned
attended grant permits one operation and at most 1800 seconds. No other role,
E, native admission, prior tail, reconnect or HUD is allowed.

Exact retained entry-41/GPT/UUID binding and partition-only kernel RO precede
the mountless uid/gid-65534 library reader. It reads only sealed paths, sizes
and private suffixes; validly identified dirty home blocks may be observed
without journal replay. There is no mount, repair, data write, installed-code
execution, RO clear or caller-selected file. Historical claims stay consumed;
missing home-block records never prove non-execution. This separate profile
does not relax root-inspection's clean-only mount or digest-only boundaries.
Its dedicated independent review and actual artifact qualification are
required, with unchanged V3 original-A physical recovery and health-only
continuation. Foreground fixed D0 preparation reuses only the adopted Android
health/GPT/statfs reads. Offline preparation establishes no current health;
execution still requires fresh exact checks and the concrete finite grant.

### Installed-bootstrap preflight V1

The common-incorporated [preflight V1](../S22PLUS_NATIVE_PREFLIGHT_V1.md) is
adopted only as V3's `preflight`. One returned finite attended grant permits
one Android-origin N measurement and original-A closure, at most 1800 seconds.
The N-transfer intent consumes the automatic boot preparation; sealed-result
retrieval cannot initiate or repeat it. There is no native admission, E, prior
tail, other operation, optional reentry, reconnect or HUD.

The exact P405 module/root preparation stops before writable mount or handoff.
Partition-only RAM RO, clean root admission, two protected mount readbacks,
fixed unprivileged loader checks, bounded child accounting, ordinary unmount,
complete mount/FD release and final superblock/GPT checks bind the result.
Only a settled same-run/current-boot sealed record admits the native observer,
which adopts the exact module set without reinsertion or historical temporal
witness claims. Partial module load, timeout, overflow or uncertain cleanup
parks for existing attended physical original-A recovery. No filesystem data
write, repair, installation, service/network startup or Debian PID 1 handoff is
authorized. All previous consumed runs remain consumed.

Its separate independent capability review, actual image qualification and
current machine binding do not open a grant. The foreground task adopts the
same fixed Android root-health/shell-v2/GPT/statfs preparation reads, including
preserved-evidence reobservation after a pure read failure. No experimental
transfer occurs until the concrete finite start is returned.

### Debian-owned early boot V1

The common-incorporated [Debian-owned early boot V1](../S22PLUS_DEBIAN_EARLY_BOOT_V1.md)
is adopted only as V3's `debian-early` operation and `debian-owned-early-v1`
profile. One fresh Android-origin boot-only candidate owns automatic 73+8
module preparation, partition-only RO/GPT/superblock observation and one fixed
ACM evidence child while Debian shell remains PID1. No native admission,
console/CONTROL, NCM/SSH, root mount/RW, repair or installed init is selected.
One returned attended 1800-second/one-operation grant binds exact artifacts,
current health and usable physical original-A recovery. Normal and failed
outcomes require attended physical Download and one original-A return; no
uncertain effect replays. Actual parent identity, bounded authenticated RAM
records, scientific preparation result and full Android32 final health remain
separate. This profile makes no inherited thermal-service or automatic-recovery
claim. Current independent review and actual A/B artifact qualification are
required; foreground preparation reuses only the fixed root-health/shell-v2/
GPT/statfs D0 reads. The definition opens no grant or device action.

The common-incorporated [Debian USB-first V1](../S22PLUS_DEBIAN_USB_FIRST_V1.md)
is adopted as the separate `debian-usb-first-v1` profile of that same operation.
Its build selects either `ram-only` evidence with exactly the 73 platform
modules, or `retained` evidence with stock `sec_log_buf` added first. Both keep
complete authenticated RAM preparation evidence and fixed USB proof, with no
UFS/storage preparation. RAM-only mode has no printk/last_kmsg dependency or
post-return capture scope. For retained mode, bounded authenticated printk stage records,
checked current-ring readback and the fixed post-closure same-returned-boot
Android `last_kmsg` D0 read are its entire logging scope. Its own independent
review and qualified fresh candidate precede the returned attended grant;
original-A recovery and every no-replay/health boundary remain unchanged.
Post-return record proof is separate from USB and final Android health.

### Debian logger-only early stage probe V1

The common-incorporated [stage probe V1](../S22PLUS_DEBIAN_STAGE_PROBE_V1.md)
is adopted only for `debian-stage-probe-v1` under the existing `debian-early`
operation. One returned attended 1800-second/one-operation grant binds a fresh
N, measured Debian parent, one stock `sec_log_buf` insertion and bounded
short authenticated stage frames. There are zero platform-prefix/UFS modules
and no USB, block-backed filesystem or installed-init work. The fixed 90-second host
window proves no execution; physical Download, one original A and full
Android32 health retain their original deadlines and no-replay owner.
Only after healthy closure may the fixed same-returned-Android-boot bounded
`last_kmsg` D0 capture run. Incomplete records and absence never prove a stop
point or non-execution. Current source review and actual A/B/ARM64 qualification
precede a concrete grant. Offline preparation performs no device observation
and claims no fresh health; this definition itself opens no grant.

### Native retained-log calibration V1

The common-incorporated [native calibration V1](../S22PLUS_NATIVE_LOG_CALIBRATION_V1.md)
is adopted only for `thermal-v3-reconnect-ufs-drain-log-calibration-v1` and V3
operation `log-calibrate`. Current source-bound review, actual A/B/ARM64
qualification and one returned attended 1800-second/one-operation grant bind
one fresh N, one fixed authenticated root-child stock logger and two bounded
RAM markers on the retained native UFS/drain carrier. No storage command,
filesystem data write, Debian execution or normal native CONTROL return is
selected. Physical Download, one original A and full Android32 health preserve
the same journal owner, original deadlines and no replay. After healthy closure,
the fixed bounded D0 read may compare exact live backend frames on the same
returned Android boot. Ring acceptance, backend membership, retention and
recovery health are separate proof; absence grants no effect. Offline readiness
claims no fresh health and opens no grant.

### Debian early file pilot V1

The common-incorporated [file pilot V1](../S22PLUS_DEBIAN_FILE_PILOT_V1.md)
is adopted only for `debian-file-pilot-v1` under the existing `debian-early`
operation. Fresh clean checker/full-root admission precedes native_data-only
RW, conditional fixed `var/lib/lab` and one exclusive run-bound file bounded
at 16384 bytes, with checked synchronization and one unmount/RO restoration.
The retained 73+8 module preparation and actual Debian shell PID1 need no USB
challenge, gadget or installed init. The original N intent consumes all writes.
A 360-second host window is an opportunity only, with offline evidence pending
and activity unknown; physical Download, one original A and full Android32
health remain mandatory within the returned attended 1800-second/one-operation
grant. New RO-clear, RW-mount, directory and file effects in the persistent-write
phase require kernel BOOTTIME below 300 seconds. No replay,
repair, overwrite, reinstall or other-partition write is admitted. Initial
strict recovery and later exact mountless retrieval have separate owners and
grants. Current source review and actual A/B/ARM64 qualification precede any
returned start. Preparation reuses only the existing fixed Android D0 reads.

### Debian storage-first file evidence V1

The common-incorporated [storage-first sibling](../S22PLUS_DEBIAN_FILE_FIRST_V1.md)
is adopted only for `debian-file-first-v1` and its fixed
`debian-failure-observer-v1` variant under the existing `debian-early` owner, its exact attended 1800-second grant and one-operation lifecycle. The
fixed logger/prefix68+UFS8 preparation precedes clean complete root admission
and one exclusive checked file; its header/log/READY and each BEGIN must be
synchronized and read back before the next of six exact client insertions.
The unchanged 16 KiB, absolute 300-second write, one mount/unmount, physical
original-A return, no-replay and separate-reader limits apply. Fixed stock RAM
retention and same-returned-boot retrieval complement the file. No gadget,
USB request, installed init, service or new recovery path is adopted.
The policy's separately reviewed `debian-failure-observer-v1` variant adopts
only the fixed supervised helper structure, bounded RAM outcome records and
version-3 file format. It uses this same attended owner and limits. A current
independent source-bound variant review and fresh complete artifact qualification
are required; its H0 review alone opens no grant or physical candidate.

### Streamed protected preparation V1

The common-incorporated [staged preflight V1](../S22PLUS_NATIVE_STAGED_PREFLIGHT_V1.md)
is adopted only as V3's `staged-preflight`. One returned finite attended grant
permits one fresh Android-origin N and one fixed preparation command, followed
by original-A closure within at most 1800 seconds. Native startup and fixed
authenticated health precede the unique pre-EXEC intent. No admission, E,
reentry, reconnect, HUD, command retry or additional operation is admitted.

Partition-only RAM RO, clean-root identity, a pinned read-only checker, full
root closure and fixed unprivileged loader children retain the inspector and
P403 command-group/cleanup boundaries. There is no writable mount, repair,
installation, installed-init execution or PID 1 handoff. Streamed stage markers
and any authenticated partial prefix are diagnostic evidence; missing final
accounting never supplies native health, completed cleanup, recovery or replay.
Existing V3 physical original-A recovery and health-only continuation remain.

Current independent source review, actual A/B qualification and fresh machine
binding do not open a grant. The foreground task adopts only the same fixed
Android preparation root-health/shell-v2/GPT/statfs reads and preserved-evidence
reobservation after a pure read failure. An experimental transfer still requires
the returned finite attended start. All prior consumed actions remain consumed.

### Readonly root-transition witness V1

The common-incorporated [root-transition witness V1](../S22PLUS_SWITCH_ROOT_WITNESS_V1.md)
is adopted only as V3's `switch-root`. One returned attended grant permits
one Android-origin fresh N, one fixed actual-PID1 terminal transition and
one original-A closure within at most 1800 seconds. First-boot authenticated
native health precedes the unique compound intent. The native worker slots
settle before exact protected checker/root admission; partition RO remains
set through readonly switch_root and a separately executed RAM witness.
Installed init, writable root, services, NCM, installation and repair are
excluded. There is no N admission, E, prior tail, reentry, reconnect or HUD.

The witness proves actual PID1/root/executable/mounts/FDs and absence of native
userspace. Its sole same-transport authenticated return is durably joined to
the original intent. Acceptance, Download arrival, exact A transfer and final
Android32 health remain separate. A reached witness may survive a later
capture/return failure as authenticated evidence; it grants no retry. Late
BusyBox/kernel failures retain unknown activity and existing attended physical
original-A recovery, never a claim of automatic recovery or old-init reentry.

Current independent source review, A/B artifact qualification and fixed
Android preparation root-health/shell-v2/GPT/statfs reads do not open a grant.
The foreground task adopts only those named preparation reads and preserved
read-only reobservation after a pure read failure. No experimental transfer
occurs until its concrete finite attended start is returned. All previously
consumed grants and actions retain their original meaning.

### Native-first installed-Debian handoff V1

The common-incorporated [handoff V1](../S22PLUS_DEBIAN_HANDOFF_V1.md) is adopted
only for V3's `debian-handoff`, one returned attended grant, one operation and
3600 original BOOTTIME seconds. Healthy original A and fresh native first-boot
health precede protected exact-root admission. Only then may the fixed parent
operation ordinarily unmount the protected root, clear entry-41 RAM RO once,
mount normal RW, switch root, prove its RAM witness and exec installed init.

One compound intent owns the native phases and fixed continuations. The first
synchronous SysVinit hook proves actual PID1/root and retired native fds before
ACM retirement; a failed hook parks without allowing rcS. Exact NCM/pinned SSH
must join the same kernel boot. Only health and one separately journaled fixed
shutdown are admitted. Normal physical Download pauses within the original
grant before the single original-A transfer and full Android32/GPT health.
No package workload, reinstall, repair, ordinary reboot, N admission or generic
command is selected. Writes are confined to the admitted Debian root on
native_data; Android recovery is not a clean-filesystem claim.

Source-bound independent review and actual A/B qualification remain required.
Host-only readiness opens no grant and must retain fresh connected preflight
as a later requirement. The named fixed Android preparation D0 may be used
within foreground preparation; no previously consumed action is reopened.
Uncertainty stops research for original attended recovery, with no repeated
handoff/control/transfer and health-only continuation after proved A.

### Debian progress and same-gadget handoff V2

The common-incorporated [V2 successor](../S22PLUS_DEBIAN_HANDOFF_V2.md) is
adopted only for `thermal-v3-reconnect-ufs-drain-debian-handoff-v2`, one fresh
Android-origin V3 `debian-handoff` operation and one finite attended grant.
Its 3600-second grant, 300-second deadline through authenticated release acceptance, fixed
continuations, one original-A physical return and health-only continuation
retain the existing no-replay and exact-target conditions.

Before RW, require clean ext4, complete protected checker and immutable P401
archive comparison, with only V2's individually validated finite mutable-data
list from P410's one writable lifetime. Unknown, dirty or partial state stops;
no repair, reinstall, journal replay or other-partition access is added.
Sequential Debian wait hooks prove actual rcS/runlevel progress and 120 seconds
of same-boot init/cron/sshd liveness before USB release. The same first g1 is
retained and reconfigured as NCM under Debian ownership. Fixed RAM overlays
defer USB and periodic cron jobs without replacing installed files.

Fresh independently reviewed revision-4 helpers may use V2's fixed exclusive
per-run native_data record and checked shared chain. Only a known reporting
I/O loss after durable authenticated START may continue the same bounded
startup/service observation with ACM permanently disabled, then park for the
bound attended return. No reopen, release, gadget change or shutdown follows
that branch. Required identity/storage/child/service/deadline checks retain
their fatal behavior. Pre-RW tree bounds are unchanged; historical local
records, host receipts, SSH and recovery remain separate evidence.

Current independent review and actual artifact qualification must cover the
changed authority, root admission, observer and gadget transition. H0 readiness
does not prove current connected health or current native_data admission.
V1/P410 remain consumed with their original frozen provenance; their catalog
data cannot inherit the V2 builder or runtime.

### Debian-owned integrated boot V1

The common-incorporated [integrated boot V1](../S22PLUS_DEBIAN_INTEGRATED_V1.md)
is adopted only for `debian-integrated-v1`, V3 `debian-integrated`, one returned
attended one-operation/3600-second grant, one fresh N and one physical original
A. The measured initial Debian shell, exact platform/provider/USB preparation,
eight UFS modules and temporary PID1 entry use a distinct authenticated compound
start recorded before its first wire write. No native admission, old worker
settlement or prior boot identity is inferred.

Complete current clean-root admission precedes the sole RO clear/RW mount and
installed SysVinit. The original device deadline covers fixed rcS/runlevel-2
children and 120-second service observation. Exact revision-4 bounded records
and the policy's reporting-only loss behavior apply; failed identity, storage,
child, service or deadline checks still park. Complete live proof permits
same-g1 NCM and same-boot pinned SSH health, then one fixed shutdown. This adds
no installation, repair, replay, unbounded command or other-partition write.

Fresh qualification and independent review cover this composed runtime and
host owner. The previous protected-preparation fixed D0 may establish original
Android32 health within foreground preparation; it is not native_data admission.
Physical attendance and usable Download/original-A recovery remain mandatory.
A stalled kernel syscall has no claimed automatic recovery. After one proved
A, only remaining health/closure may continue. Original records and consumed
candidates retain their provenance; old capabilities are not repinned.

### Automatic Debian boot V1

The common-incorporated [automatic boot V1](../S22PLUS_DEBIAN_AUTOBOOT_V1.md)
is adopted only for `debian-autoboot-v1` and V3 `debian-autoboot`, one fresh N,
one returned attended one-operation/3600-second grant and physical original A.
The N transfer intent owns fixed automatic preparation, both sequential
protected-root admissions and the two declared native_data writable lifetimes,
installed services and the single first-gadget NCM attempt. No host start or
release is required by this new lane; predecessor gates remain unchanged.

Complete clean-root checks, exact sealed historical input, bounded boot count,
checked early-file cleanup and exact current-file admission remain mandatory.
The device has one absolute 300000 ms BOOTTIME deadline and the host one
N-completion-derived 360-second observation window. Local 120-second service
records, same-boot pinned SSH, one fixed shutdown and final Android health are
separate proof. Network absence does not block the already owned local service
work or prove non-execution. No automatic recovery or quiescence is claimed.

Fresh full artifact/VM qualification and independent review cover this composed
runtime, new permanent-boundary specialization and reachable V3 owner. Physical
attendance, exact current Android32 health and usable Download/original-A
recovery remain mandatory. Uncertain transfer/control never replays; after
proved A only health/closure may continue. A does not undo native_data writes.
Any later storage reader requires its own qualification and finite grant.
Existing fixed protected-preparation Android D0 and post-closure retained-log
D0 retain their exact scope. Other targets and consumed approvals do not change.

The separately reviewed transition variant adopts only the policy's exact
two-file `post-autoboot-p432-v1` historical selection and bounded five-actor
stock-logger observations. The fixed same-returned-boot retained-log D0 is
available only after full healthy closure of that qualified variant: maximum
4 MiB/30 seconds, raw capture, closed-owner/source binding and before/after
Android health. No arbitrary read, new workload gate or persistent file is
added. P435's physical startup follows separate P434 complete-root recovery
proof and healthy closure; uncertain or unexpected post-replay data is not
silently admitted.

The separately reviewed `post-autoboot-p436-v1` automatic successor adopts the
policy's exact third historical row: P432 runtime bytes authenticated by the
closed P436 reader. The existing first same-boot clean protected checker and
full-root admission must pass before its first write; the second admission
also verifies its exact owned current early file before installed-root RW.
It adds no wildcard, new mutable directory, repair or replay. Its bounded
stock-logger observation adds only the existing rcS parent and immediate fork
child to the five original actors, under the same per-actor/deadline limits.
The existing fixed post-closure retained-log D0 applies to this qualified
variant. P434's old result and P435's separate-P434 prerequisite remain intact;
the new selection needs no separate read-only N before its own mandatory
admissions. It still requires independent current review, actual qualification
and its own returned attended one-operation/3600-second grant.

The separately reviewed `post-autoboot-p440-v1` variant adopts only the policy's
two exact P437 historical rows authenticated by the closed P440 reader, the
bounded eight-actor watchdog observer and the retained/default versus exact
`cpuidle.off=1` boot-command-line selection. Both current clean protected-root
admissions, two writable lifetimes, unchanged device/host deadlines, one NCM
attempt and original physical A remain mandatory. The same kernel/modules and
observer apply to both idle choices. No pet/control write, scheduler setting,
new process/file or automatic recovery is added. Current artifact/VM
qualification and independent review precede its own returned attended
one-operation/3600-second grant. P439's incomplete full-root result and all
consumed candidates retain their meaning.

The separately reviewed `post-autoboot-p444-v1` phase variant adopts exactly
the policy's two P441 historical rows authenticated by closed P444, for seven
rows, and the sealed twelve-callsite tracefs/RAM rcS observer. It uses the same
eight existing actors, 15-second evidence cutoff, 28 kernel/34 script records,
2000 ms shared phase budget including 500 ms cleanup reserve, one authenticated
RAM handover and at most 20 KiB per CPU for eight CPUs. Trace and channel failure
do not gate Debian progress. Cleanup is first-opportunity owned disable with
checked removal; a kernel stall can leave instrumentation activity unknown.
No hard kernel deadline or automatic recovery is claimed. Both complete
current-root admissions, original service/SSH/shutdown proof, original idle
choices, finite attended grant and physical original-A recovery remain.
Current implementation, policy and artifact/VM review must qualify this
selection before any grant; no consumed predecessor is repinned.

The separately reviewed `post-autoboot-p447-v1` single-CPU variant adopts only
P445's exact early file authenticated by closed P447, for eight historical
rows, and the policy's `cpuidle.off=1 maxcpus=1` choice on the retained kernel.
It uses the P441 proc observer without phase probes or a RAM dispatcher. CPU
online must be `0` before first admission; CPU/driver-disable/CPU reads must
all be `0` before second admission and at fifteen existing durable progress
points. Revision 6 records sampled CPU and software-enabled state only.
Two same-boot, same-count pinned SSH health responses must report CPU `0` and
span at least 120000 ms of device uptime inside the unchanged deadlines.
P445 runtime is not admitted; unexpected files or changed metadata fail the
complete current-root checks before writes. No hotplug or watchdog control,
new process/file, replay, deadline extension or recovery guarantee is added.
Both complete admissions, bounded lifetimes, local service proof, fixed
shutdown, independent review, fresh qualification and a new returned attended
one-operation/3600-second grant with physical original-A return remain required.
Consumed actions and historical H0-only candidates retain their provenance.

The separately reviewed `post-autoboot-p451-v1` single-CPU script-channel
successor adopts P448's exact pair authenticated by closed P451, for ten
historical rows, and the automatic-boot policy's shared RAM serial dispatcher.
The existing rcS parent owns at most 34 script packets and eight sparse progress
records in one 120000 ms relative window clipped to the original absolute
deadline and existing per-actor budget. No proc watchdog sampler, tracefs,
kprobe or state handover is selected. Observation failure preserves workload
behavior. Packet time is collection time; missing records do not locate a stall.
Both complete clean-root admissions, revision-6 configuration checks, original
service/SSH/shutdown proof, finite attended grant and physical original-A return
remain required. Independent current review and actual artifact/VM qualification
precede execution; no historical rejection or consumed action is repinned.

The separately qualified `post-autoboot-p455-v1` minimal-boot selection adopts
only P452's exact pair authenticated by the closed clean P455 reader, for twelve
history rows, with both complete current-root admissions unchanged. One sealed
required RAM program checks inherited mounts/devices and the RAM lock directory,
creates only absent RAM random/urandom nodes 1:8 and 1:9 with checked metadata,
then runs packaged hostname, mdev, urandom and bootmisc before unchanged rc2
services. The existing child always executes this program even when optional
observation fails; missing required inputs or a failed script stop the workload.
Five fixed step IDs and twelve packets use the original channel budgets.
The original single-CPU checks, service/SSH/shutdown proof, deadlines, finite
attended grant and physical original-A recovery remain mandatory. Independent
review and actual artifact/ARM64 qualification precede that grant. P454's
negative comparison and all consumed source/approval records remain intact.

The separate [bounded reboot specialization](../S22PLUS_DEBIAN_REBOOT_V1.md)
is adopted only for `post-autoboot-p457-reboot-v1`. It selects two admitted
Debian boots, four exact native_data writable lifetimes, sealed count M, one
ordinary reboot and final shutdown inside the same attended one-operation/
3600-second owner and original physical A recovery. Each boot retains both
complete clean protected admissions and its absolute device deadline. The
second fixed host window begins at the durable reboot intent; uncertain
control never repeats. Exact first-pair continuity, different authenticated
boots, boot-count increment, finite log rotation and the policy's restrictive
optional producer-derived shutdown file are required. Its reviewed fixed
`debian-reboot-baseline-d0-v1` is bound to the foreground task without per-read
approval or attendance, subject to exact closed-return/GPT/health and global
owner exclusion; it reads only the existing node's first 4096 bytes. It grants
no filesystem write or execution. Physical image admission requires a current
physical baseline; explicitly synthetic H0 qualification is insufficient.
Independent review and actual artifact/ARM64 qualification precede any grant.

The separate [bounded cron specialization](../S22PLUS_DEBIAN_CRON_V1.md) is
adopted only for `post-autoboot-p458-cron-v1`, namespace `p459`, under that
same two-boot owner. Boot 1 adds fixed packaged cron stop/start/restart, a
once-armed/retired RAM schedule and one exclusive 512-byte native_data report.
Boot 2 authenticates the exact first-boot report before both writable
lifetimes; the host compares its acknowledged bytes across the reboot.
Original PAM and bounded RAM temporary-file work are qualified without
altering installed package policy. No package installation, persistent-config
change, arbitrary command, repair or further boot is selected. The four final
P458 files enter only as exact authenticated producer-derived expectations;
current retention and clean state remain fresh admission facts. The existing
fixed pre-build D0 may be reused with its unchanged exact commands and review
requirements. New source-bound review, complete artifact/ARM64 qualification,
current physical baseline and a fresh attended finite grant remain required.

The separate [persistent cron configuration specialization](../S22PLUS_DEBIAN_CRON_CONFIG_V1.md)
is adopted only for `post-autoboot-p459-cron-config-v1`, namespace `p460`, under
the same two-boot/four-lifetime attended owner. Boot 1 creates one exact cron.d
file but admits no job report; both boot-2 protected admissions require the
same authenticated inode, contents and nanosecond metadata. One actual
second-boot cron job creates an exclusive report. Successful completion and
worker settlement, a fresh checked RAM revocation, daemon/cron-process
settlement and exact held-file checks precede the single configuration unlink
and parent sync. Cron must start with full identity checks before completion.
Failure/expiry permits RAM revocation only and may leave configuration on disk;
neither later Android health nor a readable failed receipt grants cleanup or
replay. Five final P459 producer snapshots retain their original provenance.
Current independent review, full artifact/ARM64 qualification, physical
baseline and the existing fresh attended finite grant remain required. No
package installation, other configuration change or new recovery lane is added.

The common-incorporated [Debian Download return specialization](../S22PLUS_DEBIAN_DOWNLOAD_RETURN_V1.md)
is adopted only for `post-autoboot-p460-download-v1`, namespace `p461`, under
the same two-boot/four-lifetime attended owner. The final RAM SysV hook checks
the exact root and ext4 superblock RO, claims preparation/control once, loads
the five exact declared stock modules and issues one literal Download restart.
The first reboot remains ordinary; all cron creation, consumption, retirement,
root admissions and original deadlines remain. Stock initialization effects
and error-path hazards are part of this attended specialization.
Only actual exact Download arrival within 90 seconds of the original final
control intent, clipped to the grant, permits automatic original-A transfer.
Physical fallback retains the original owner and cannot prove automatic
return. No control/module/transfer retry, unattended operation, automatic
failure recovery, dump acquisition, repair or new partition payload is added.
Five P460 final-producer expectations remain distinct from current clean or
post-Android retention proof. Fresh physical baseline, full qualification,
independent review and the existing finite attended grant remain mandatory.


The common-incorporated [one offline package specialization](../S22PLUS_DEBIAN_PACKAGE_V1.md)
is adopted only for `post-autoboot-p461-package-v1`, namespace `p462`, under
the same attended two-boot/four-lifetime owner and original deadlines.
One fixed first-boot dpkg transaction installs the embedded sealed hello
package after a durable intent. It includes only the declared final files and
ordinary internal transaction staging/error unwind within that invocation.
Checked completion requires settled children, empty audit/verify output,
exact file/database hashes, synchronization and the fixed hello function.
Both second-boot admissions require the completed transaction and ordinary
reboot, with exactly 52 new entries and two exact database replacements.
Second-boot work verifies and runs hello without another installation.
Unknown or partial state is rejected, never learned. Failure may leave partial
native_data changes that original A cannot undo; no package replay, repair,
removal or parent cleanup is authorized. Existing Download/A and physical
fallback remain attended. Fresh physical baseline M=34, full qualification,
independent review and the existing finite attended grant remain mandatory.

The common-incorporated [USB HTTPS APT specialization](../S22PLUS_DEBIAN_APT_V1.md)
is adopted only for `post-autoboot-p462-apt-v1`, namespace `p463`, with fresh
physical M=38 under that same finite attended two-boot/four-lifetime owner.
It permits one exact temporary host NetworkManager USB share with managed
DNS/DHCP/NAT/forwarding, guest RAM resolver/default route and one authenticated
CLOCK_REALTIME handoff per boot before cron, without RTC or persistent settings.
Signed unprivileged acquisition and a sealed single-package plan precede one
root APT transaction installing tree. The measured cumulative hello/tree rows
and both databases, empty audit/verify, exact tree output, settled children and
sync are mandatory. The second boot only verifies; partial state is never
learned, repaired or replayed. Original A cannot undo native_data changes.
Sharing cleanup must not delay automatic A. Only P463 final/recovery health
may replace one exact disappeared-target bracket within its original deadline,
without GPT/statfs/control replay. Fresh independent review, full qualification,
current binding, physical recovery and an explicit finite attended grant remain
mandatory; old P462 approval and ended attendance do not transfer.

### Fixed native_data journal recovery V1

The common-incorporated [journal recovery V1](../S22PLUS_NATIVE_JOURNAL_RECOVERY_V1.md)
is adopted only for `thermal-v3-reconnect-ufs-drain-journal-recovery-v1`, one
fresh Android-origin `journal-recovery` operation, one returned attended
one-operation/1800-second grant and the same original-A return. Exact current
health, source-bound review, qualified payloads and usable physical Download
recovery remain mandatory. H0 readiness does not open that grant.

Only its pathless pinned internal-JBD2 replayer and exact successful
finalization may write native_data. After conclusive child settlement,
restore partition RO, run the separate `e2fsck -fn` and complete protected
immutable-root/finite-mutable comparison. No generic fsck repair, orphan
cleanup, formatter, reinstall, GPT mutation, installed execution or PID1
handoff is selected. Fully observed settled negatives may use normal fixed
return; incomplete output, timeout or I/O uncertainty selects the original
attended physical recovery without retry. Original A does not undo partial
native_data changes. P410/P411 and their consumed grants remain immutable.

The separately qualified `post-autoboot-p432-v1` selection adopts only the
policy's two exact historical immutable rows and canonical boot-count bound;
the pathless strict replayer remains unchanged. Missing, changed, linked or
unexpected files fail complete post-replay admission. No new repair, removal,
retry or installed execution follows from that failure.

### Fixed installed-Debian userspace probe V1

The common-incorporated [userspace probe V1](../S22PLUS_NATIVE_USERSPACE_PROBE_V1.md)
is adopted only as V3's `userspace-probe` operation. Its fresh one-shot N starts
from healthy original A, performs one fixed protected-root execution probe and
returns once to the same A with full Android32 health. One returned attended
grant permits one operation and at most 1800 seconds; there is no native
admission, E, prior tail, additional operation, reconnect or HUD.

The complete root match, exact installation records/witness and partition-only
RAM RO control precede the fixed child. Only the child's private mount may
enable exec through a readonly bind remount. The chroot child drops UID/GID,
groups and capabilities, closes inherited extra descriptors, enables
no_new_privs and executes only the fixed installed shell/libc/fork/exit workload.
The parent retains noexec; child/group settlement, bounded raw output, ordinary
unmount and unchanged superblock/GPT are required independently of final Android
health. No installation, repair, persistent write, service, network operation,
PID 1 handoff or consumed-image replay is authorized.

Existing V3 physical original-A recovery, same-host epoch and health-only
continuation remain unchanged. Its separate independent source review and
actual candidate qualification do not open a grant. The current foreground
task adopts only the same fixed Android preparation root-health/shell-v2/GPT/
statfs reads, with preserved-evidence reobservation after a pure read failure.
No new experiment image transfers until the concrete finite start is returned.

### Debian first installation and full PID 1 handoff V1

The common-incorporated [Debian first-boot V1 policy](../S22PLUS_DEBIAN_FIRST_BOOT_V1.md)
is adopted as a **REVIEW_GATED_CAPABILITY** only through
`s22plus_debian_first_boot_v1.py`. It is separate from the consumed ext4 task,
V3 native admission and CDC CONTROL. One fresh embedded archive may install
into the already initialized native_data filesystem, preserve its witness,
and hand initial PID 1 to Debian. One attended 7200-second grant contains the
single install/workload/ordinary-reboot/shutdown/physical-original-A-return
sequence defined by the common policy. It authorizes no format, repair, GPT
change, old-image replay, later Debian session or arbitrary root SSH command.

After its independent review is current, the foreground operator request for
this first Debian unit also admits its fixed preparation D0: the existing
seven-command exact Android root-health bracket, shell-v2 tail-nine GPT read,
fixed native partition/statfs observation and final same-boot health bracket.
These named reads use the closed P399/P400 Android32 return basis, cannot mount,
create aliases, stage files or change mode, and require no per-read human
approval or attendance. A failed read may be reobserved through that fixed
profile; it never resolves a pending write/control owner or grants execution.
Actual installation still needs complete qualification, current healthy target,
demonstrated physical recovery and the explicit attended finite grant. Original-A
recovery remains owned after a host cut or deadline expiry; every intent stays
consumed and Android return does not undo or qualify incomplete rootfs writes.

### Installed Debian PID 1 and P399 native return V1

The common-incorporated [installed Debian boot V1 policy](../S22PLUS_DEBIAN_INSTALLED_BOOT_V1.md)
is adopted as a **REVIEW_GATED_CAPABILITY** only through
`s22plus_debian_installed_boot_v1.py`. It binds one fresh P405 installed-only
boot candidate, the completed P401 root, and exact Android32/native_data
identity. It cannot reopen P401's installation claim, extract an archive,
format/repair storage, or replay P403. One returned attended 3600-second grant
allows one Android Download entry, one P405 boot-only transfer, bounded
authenticated Debian PID 1/root health, one restricted shutdown request and,
only after a fresh physical Download arrival, one P399 `v0.3.1-rc.1` boot-only
normal return. Complete fresh authenticated P399 health, protected filesystem
witness, DETACH and descriptor close may close in native mode. Failure retains
the separately intended original-A physical return and exact rooted Android32
health, without replay of any intended transfer.

P404's consumed claim and healthy original-A close remain immutable. P405 is a
prospective successor with a corrected host endpoint selector, bounded private
USB observations and a candidate-specific RAM bootstrap marker. It retains the
same installed root, fixed workload vocabulary and physical recovery; no repair
or reinstall is added. The host diagnostics are explanatory evidence only and
never replace the exact endpoint predicate or authenticated PID 1/root health.

The current foreground request adopts only the fixed Android preparation D0
already named for the first-boot lane above, with bounded read-only
reobservation and no transition authority from a read. Final independent
source-bound `PASS_GO` of the common/target exception and reachable owner,
selected actual artifact qualification, current exact device/health/recovery
binding and one explicit attended grant are required before effects. The H0
review and the old P399 admission do not themselves grant a new role. This
adoption alone opens no grant or device command; A90/S20+ and all consumed S22+
results remain unchanged.

### G2 exact reservation/Android32 resize and stock initialization

The common-incorporated [G2 policy](../S22PLUS_NATIVE_GPT_RESERVATION_V1.md) is
adopted as a **REVIEW_GATED_CAPABILITY** solely through the V3 `gpt-reserve`
operation and `thermal-v3-reconnect-ufs-drain-gpt-v1` profile. Its exact four GPT
blocks, stock reset side effects, fixed reads, geometry checks, original-layout
restoration and final rooted Android reboot verification are the complete scope.
It specializes this target's otherwise boot-only/A-only recovery and no-format
rules only where that common exception expressly permits; all other targets,
old operations, deferred modes, consumed records and grants remain unchanged.

P397's creation is consumed and closed. The reviewed prospective Android32
variant starts from its completed 95.4580078125 GiB userdata / 128 GiB native
pair and changes only userdata end and existing native start, producing
32 GiB userdata / 191.4580078125 GiB native. Native GUID/type/name/attributes/end
remain exact. Its original/recovery map is P397's pair, including the native
entry, and a reset-intended restoration uses the original 95.4580078125 GiB
userdata size. The sealed image selects this variant; no caller chooses a size.
Fresh bootstrap starts from healthy Android A, with unchanged actual original-GPT
read qualification. Only this prospective variant adopts the policy's exact
missing-su setup-pending state and subsequent fresh full initial health.

The task is attended, contains only optional bootstrap and one G2 operation,
and grants at most two operations/7200 original BOOTTIME seconds. Fresh N may
bootstrap from healthy A or a machine-bound admitted old V3 N/closed tail with
unchanged ancestor sources. Two N installations/four healthy sessions remain
required; final bootstrap includes the actual complete original-GPT read before
the new endpoint can apply its sealed proposal. A negative read cannot authorize
a write. The existing global owner remains held through physical reset/setup
and unresolved recovery. Recovery never renews research budgets or replays an
uncertain metadata write, physical action, CONTROL or transfer. New exact A
dispatch after GPT requires the common policy's proved initialization/restoration
basis. Normal completion leaves Android with unchanged GPT/capacity and proved
numeric root after one ordinary reboot. Definition and independent review alone
open no grant; actual finite operator approval and usable attended recovery
remain mandatory.

### P386 attended resident observation

The [resident adoption V1](../S22PLUS_NATIVE_RESIDENT_ADOPTION_V1.md) selects
P386/v0.2.0-rc.4 for ordinary attended Process-v2: fresh exact rooted FYG8
Android health, one native candidate N, four authenticated checkpoints spanning
at least thirty minutes, one exact Android A return and final health. Each
session is bounded by 60 seconds; observation by 2100 seconds; the existing
guard derivation by 3000 seconds. Later checkpoints start no earlier than
620/920/1820 seconds after the first completed descriptor close. All bounds and
the fixed command set are bound before the candidate through the manifest and
ordinary returned F1 approval. Clean DETACH/close permits same-boot fresh
authentication within this observation; uncertainty stops further checkpoints
and retains only the exact preapproved A recovery with attended physical
Download fallback. This creates no native-baseline admission, same-N
restoration role or native terminal. Current source-bound independent review,
fresh artifact/static qualification, connected preparation and separately
returned attended F1 approval remain required. This definition opens no grant.

### P384 native roundtrip followup

The separately common-incorporated
[P384 followup V2](../S22PLUS_NATIVE_ROUNDTRIP_FOLLOWUP_V2.md) selects only
P384/v0.2.0-rc.2 with manifest ID
`s22plus-fyg8-p384-native-roundtrip-v2-ready-1`. It reuses that exact unconsumed
qualified AP and specializes only this selected graph to one N installation,
one same-N restoration and one exact A cleanup/fallback. Ordinary P384 manifests
retain the prior one-N/one-A scope. The original 1,800-second research deadline,
two 60-second observations and independent 30-second CONTROL windows are sealed
before effects. Both authenticated boot ID and nonce must change before second
CONTROL. Raw native health, optional HUD, exact Download, restoration and final
Android health remain separate evidence. A failed/uncertain research effect
permits only the predeclared one-A recovery; no role can repeat after its intent.

P383's V1 policy/claim/consumed exception and NO_PROOF result remain unchanged;
its exact Android recovery is complete. V2 uses a separate immutable claim and
cannot release the ordinary permanent target/content installation claim. Current
candidate byte keys must remain identical, and changed execution/policy inputs
require fresh source-bound qualification/preparation and independent review.
Physical attendance, usable exact A/Download recovery and a separately returned
finite Process-v2 approval remain mandatory. This definition opens no grant or
device action, and establishes no standing native baseline or unattended recovery.
Its eventual terminal report adds one `s22plus-fyg8-p384` F1 row and the linked
three-role timeline only after effects; no row is created by H0 readiness.

### Native baseline first qualification

Internal P383 / v0.2.0-rc.1 adopts the common-incorporated
[native roundtrip first qualification V1](../S22PLUS_NATIVE_ROUNDTRIP_FIRST_QUALIFICATION_V1.md).
Its exact scope is one attended N installation, one same-N restoration after
proved first native health/Download, and one exact A cleanup/fallback. The
source-bound independent owner/policy review, fresh A/B/static qualification,
exact preparation and finite attended Process-v2 approval remain prerequisites.
The fixed native health command and both arrival/CONTROL budgets are sealed
before effects. Recovery cannot invoke restoration, repeat A or release N's
permanent consumed claim. Terminal evidence independently reopens both native
arrivals, restoration and A/final Android health, with one `s22plus-fyg8-p383`
closure row and linked role timeline. No historical candidate, approval or
consumed record is repurposed. No standing native baseline or unattended
recovery is established; H0 readiness grants no device effect.

### v0.1.2-rc.5 normal journal close qualification

Internal P382 adopts [Journal Close RC5 V1](../S22PLUS_FYG8_JOURNAL_CLOSE_RC5_V1.md).
It retains P381 native output/gauge/memory behavior with fresh candidate
identities and the reviewed compact host OBSERVED journal. Existing output,
time, transfer and recovery limits remain. Six functional qualifications,
sealed-plan completion, normal close, timely exact software Download return,
one exact Magisk rollback and final rooted FYG8/original health are separate
live acceptance facts. Changed-closure review, fresh A/B/static qualification,
exact preparation, attendance and fresh Process-v2 approval remain required.
P381 stays consumed NO_PROOF/CLOSED; no old approval, artifact attempt or journal
is replayed or repinned. Reporting adds one `s22plus-fyg8-p382` closure row and
the existing canonical timeline. H0 readiness grants no effect or v0.1.2 release;
native baseline adoption and persistent storage remain outside scope.

### v0.1.2-rc.4 output delivery and bounded memory observations

Internal P381 follows [Output and Memory RC4 V1](../S22PLUS_FYG8_OUTPUT_MEMORY_RC4_V1.md).
It reserves OUTPUT queue capacity before pipe reads while retaining the existing
wire, budgets, child/control deadlines and recovery path. Six functional
qualifications precede optional fixed read-only memory commands in the sealed
plan. File metadata, nominal slab estimates and renderer-owned GEM bookkeeping
do not prove reclaimability. No deletion, RBIN/CMA change or new device authority
is introduced. Changed-closure review, fresh A/B/static qualification, exact
preparation, attendance and fresh Process-v2 approval remain required. Consumed
P380 cannot replay. Terminal reporting adds one `s22plus-fyg8-p381` F1 closure
row, canonical timeline, exact rollback and final health for its own future run.

### v0.1.2-rc.3 exact model and native memory observation

Internal P380 follows [Gauge Model and Memory V1](../S22PLUS_FYG8_GAUGE_MODEL_MEMORY_V1.md).
Its provider accepts only the exact post-close Android-observed G0Q root model;
all remaining parent/child/ABI/read guards and measurement rules are retained.
The sixth fixed console command collects two optional bounded native memory
snapshots on authenticated stderr while stdout keeps the gauge/HUD proof.
Missing memory data cannot qualify or reject that functional proof. No new
collector, device write, transport, timeout, or recovery behavior is introduced.
Independent changed-closure review, fresh A/B/static qualification and exact
preparation precede fresh attended Process-v2 approval. This definition grants
no device action. P379 is consumed and cannot be replayed. Terminal reporting
adds one `s22plus-fyg8-p380` F1 closure row, canonical timeline, exact rollback
and final health; v0.1.2 remains unconfirmed until actual gauge qualification.

### v0.1.2-rc.2 gauge diagnostics

The prospective internal P379 candidate follows [Gauge Diagnostics V1](../S22PLUS_FYG8_GAUGE_DIAGNOSTICS_V1.md).
It retains P378's measurement reads, units and qualification, adding only a
read-only provider status snapshot and bounded collector failure records.
The status snapshot performs no additional I2C transactions. A diagnostic record
is not a successful gauge measurement. This definition grants no device action.
Independent changed-closure review, exact A/B/static qualification, fresh
preparation, current physical attendance and fresh Process-v2 approval remain
required. Terminal reporting adds one `s22plus-fyg8-p379` F1 closure row with
its canonical timeline, exact rollback and final health. Consumed P378 remains
closed and cannot be replayed.

### v0.1.2-rc.1 restricted gauge HUD

The prospective internal P378 candidate follows [Gauge HUD V1](../S22PLUS_FYG8_GAUGE_HUD_V1.md).
It adds one fixed reader on the existing MAX77705 fuel-gauge MFD child and
retains the root console, collector isolation and immutable DRM lifecycle.
The existing MFD/PDIC owners are neither reloaded nor rebound. No stock fuel-gauge
initialization, charger control, firmware update or IRQ handler is added.
This definition grants no device action. Independent changed-closure review,
exact A/B/static qualification, fresh preparation, current physical attendance
and fresh Process-v2 approval are required for its single candidate run.
Terminal reporting requires one `s22plus-fyg8-p378` F1 closure row derived from
its retained result/journal, canonical timeline and exact rollback/final health.
Consumed P377 and earlier runs remain closed and cannot be replayed.

### v0.1.1-rc.1 system-status HUD

The fresh internal P377 candidate follows [Status HUD V1](../S22PLUS_FYG8_STATUS_HUD_V1.md).
It retains the reviewed root console and immutable DRM lifecycle and adds one
separately owned fixed read-only metrics collector. Missing or stale samples
cannot block the HUD, console or CONTROL. Memory/CPU freshness and battery
availability are separate evidence. No battery provider is loaded or configured.
This definition grants no device action. Independent changed-closure review,
exact A/B/static qualification, fresh preparation, current physical attendance
and fresh Process-v2 approval are required for its single candidate run.
Terminal reporting requires one `s22plus-fyg8-p377` F1 closure row derived from
its retained result/journal, canonical timeline and exact rollback/final health.
Consumed P376 and earlier runs remain closed and cannot be replayed.

### P376 boot HUD and root console

P376 is a fresh reviewed-capability candidate under [Boot HUD V1](../S22PLUS_FYG8_BOOT_HUD_V1.md).
It combines the root console with a separate PID1-supervised text HUD child,
nonblocking bounded snapshots/diagnostics and immutable per-update DRM buffers.
Exact matched flip events gate old-buffer retirement; any uncertainty parks the
HUD without blocking console CONTROL or claiming kernel-stall recovery.
P375 and prior display runs remain consumed. This clause opens no grant;
independent changed-closure review, exact static/A-B qualification, connected
preparation, current attendance and fresh Process-v2 approval remain required.
HUD submissions and physical pixels are separate evidence. A P376 candidate
transfer requires one matching `s22plus-fyg8-p376` F1 closure row at terminal
reporting, derived from its retained result and journal, with the canonical
timeline and exact rollback/final-health status. No row precedes the effect.

### Fixed requested display-step batch

P372/P373/P374 share one reviewed bounded eventfd request protocol. P372 requests
one fixed pattern, P373 two in order, and P374 exits its sole display child with
status 7 after its fixed request starts and before submission completes. The
parent never waits for child work inside the request parser; at most one request
is pending, no arbitrary payload/path/PID/shell is accepted, and CONTROL remains
available at a complete-frame boundary under the original sixty-second budget.
An enqueue ACK, exact child start/completion markers, signed STATUS/checkpoint,
child exit, Download arrival, rollback and final health are separate evidence.
A child/IPC negative fact does not become an unexplained transport failure;
malformed authentication/frame or unexpected USB failure retains the existing
stop rule. Visible pixels and kernel/PID1-stall recovery remain unproved.
Each candidate needs its own exact READY/static/artifact binding and the existing
boot-only archive/rollback/physical recovery rules. A source review qualifies
the shared capability, not a live run or an unattended route.

## Inheritance and Precedence

All common invariants and permanent safety boundaries in `AGENTS.md` apply.
This contract may specialize delegated H0/D0/D1/F1 and pre-session failure
rules only. The retired common trial is historical evidence and resolves no
procedural conflict; the more restrictive applicable live rule wins.

The ordinary S22+ F1 mechanism is
`docs/operations/DEVICE_ACTION_PROCESS_V2.md`. Full-stock evidence under
`docs/operations/S22PLUS_FYG8_STOCK_FIRMWARE_EVIDENCE_POLICY_2026-07-08.md`
is recovery evidence only and never authorizes full-firmware or non-boot
flashing. Historical `DRAFT`, `EXCEPTION`, `ACTIVE_CLAUSE`, and archived files
do not grant authority.

## Target Isolation

- Resolve the exact S22+ target and target profile before every D0, D1, or F1
  action. Device serials remain private.
- When multiple devices are attached, inventory them first, select the exact
  S22+ explicitly, and record that every other device was untouched.
- Any ambiguity between S22+, A90, transport endpoints, Download-mode devices,
  or rollback identities is an immediate stop.
- A90 approvals, health evidence, transports, artifacts, and resident-promotion
  rules never apply to S22+.

## S22+ H0

H0 includes source and artifact inspection, intent and contract design,
building, Full-LTO A/B, static and linked audits, package construction,
offline promotion, manifest construction, and dry runs with all device access
hidden. H0 may create private payload artifacts but grants no right to use
them on a device.

### Source identity

- Before intent derivation, freeze the complete byte-affecting change list and
  print the selected `SOURCE_KEYS` with their paths. Compare them against
  Git-derived tracked and untracked changes in both directions.
- After intent derivation, do not change a `SOURCE_KEYS` byte. A Tier-1 change
  invalidates the run identity and requires a new intent and qualification,
  including a new Full-LTO A/B pair when applicable.
- Verifiers, decoders, evidence adapters, and documents may remain outside
  candidate identity only when the selected contract says so and the approval
  or live-binding bundle pins their exact bytes. Such a repair must prove `CHANGED_KEYS=[]`
  and cannot alter the candidate artifact.
- Do not change a running Full-LTO build's bound inputs. Stop that build before
  changing its closure; unrelated H0 work may continue without changing those
  inputs or misrepresenting the build's source identity.

### S22+ Rule 7: evidence-led pre-session repair

A material failure is identified by its failed invariant, input/producer
contract, and causal mechanism, not merely by exception spelling or line
number.

Before any connected device command is sent and before a transfer tool begins
or reports a device session:

1. Preserve the failed invocation's evidence and repair the bounded host task
   without another approval or a fixed one-repair limit. Each retry must have
   new evidence or a relevant correction; unchanged retry loops are not progress.
2. Record the observed input or fixture, changed closure, and whether candidate
   identity is preserved in the existing change description. Run the relevant
   checks before using the corrected result. Changed candidate inputs still
   require a fresh identity and the qualification they actually affect.
3. Stop the approach when it makes no evidence-based progress, exhausts its
   resource budget, or needs a scope change. Do not rename the same failure to
   evade a stop or weaken a safety assertion to obtain PASS.
4. Before a later live window, exercise the representative actual entry,
   producer/consumer and result paths with real input or a captured fixture.
   Reuse that qualification while its relevant inputs remain unchanged.

H0 request hashes and re-entry packets are evidence bindings, not device
authority; a host correction does not need a new packet by default. A particular
operator authorization may deliberately impose a narrower stop condition; if
so, that narrower text controls that invocation.

After the first connected device command, Download-mode handoff, or transfer
tool device session begins, the common immediate-stop rule applies. No bounded
host repair in this section can be used to continue the live candidate.

## S22+ D0

D0 is bounded, connected, read-only observation of the exact S22+ target.

- Use explicit target selection and bounded commands. Reads may include exact
  identity, boot health, sysfs/procfs state, and host USB inventory.
- Do not reboot, alter modes or settings, create device files, restart a
  service, write sysfs, or send a payload.
- A D0 ambiguity or unexplained failure ends that D0 invocation. It grants no
  F1 authority and does not consume or replay a candidate transfer.
- The adopted proportional-research observer may create a fresh bounded D0
  attempt after such a failure under its exact continuation rules. This is not
  a replay of the failed invocation or an automatic healthy F1 terminal.
- With multiple attached devices, report the selected S22+ and explicitly
  confirm that the other target received no command.

### Foreground-goal D0 and attended D1

The [goal research capability](S22PLUS_FYG8_GOAL_RESEARCH_V1.md) specializes only
its named ordinary-Android profiles. An explicit current S22+ research goal
may authorize those reviewed D0 reads, including their fixed root reads,
without per-read permission or physical attendance. Named normal-reboot D1
may be selected within that same explicitly authorized goal while the operator
is actually present and able to perform physical recovery. The exact review
receipt and source checks in its owner must pass before either entry is active.

This goal grant ends on closure/cancellation, scope or target drift, or an
unexplained action failure. It cannot be renewed by the agent. No generic root
shell, caller-selected device path, Download/Recovery transition, persistent
privileged write or F1 follows. The dormant pre-F1 autonomous catalog and
unattended D1/F1 status are unchanged. Existing legacy runners keep their exact
approval checks and consumed pins; this capability does not bypass them.
Prospective Process-v2 effects additionally publish the reviewed exact-run F1
owner before Download intent; only same-owner recovery or validated terminal
retirement is permitted. Research D1 refuses an unresolved owner. This is a
cross-lane interlock, not new F1 authority; initial admission uses the reviewed
P367 CLOSED/19 baseline without repinning historical evidence.

## S22+ D1

D1 is one exact, transient, no-payload control action.

**Attendance predicate.** The operator must remain present and able to perform
the action's predeclared return or recovery step. If the action can remove the
working control channel or require a physical restart, the operator must be
able to perform that physical step within its bound. Attendance loss freezes
new effects; it never authorizes replay of the uncertain action.

- D1 requires the fresh exact authority specified by the live common and target
  rules. Any helper binding of target, command, recovery, and return health is
  an additional compatibility constraint and never substitutes for authority.
- Permit no partition payload, persistent setting, security-state change, or
  cross-target command.
- Send the bound action once. An unexplained failure after it begins stops
  D1. Do not turn it into a retry loop or an F1 substitute.
- Predeclare any attended hardware-restart contingency and its trigger. Do not
  invent a recovery action during the session.
- Verify and report the expected healthy terminal state. The sole S22+ attendance/ordinal exception is `docs/operations/targets/S22PLUS_FYG8_PREF1_AUTONOMOUS_RESEARCH_POLICY_V1.md`; it remains `DEFINED_NOT_ACTIVE` until its exact coordinator, tests, independent `PASS_GO`, activation manifest, and attended session approval are mechanically present, and it never grants persistent mutation, F1, or partition transfer.

## S22+ F1

S22+ F1 is the ordinary Process-v2 boot-only candidate transfer followed by
its mandatory exact rollback and verified final health.

**Attendance predicate.** For S22+ F1 the operator must be able to perform a
physical Download entry within the profile's recovery bound, not merely be
present. A run awaiting that physical step parks, remains F1-armed, and resumes
from durable journal state. Host-only work continues during the park.

Endpoint absence or late host discovery during that interval enters
`HEALTH_PENDING` and then `RECOVERY_PENDING_PARKED`; it is not by itself a
candidate, device-health, or recovery failure. No next candidate may be armed
and the uncertain candidate is never replayed. Passive host observation and
the exact predeclared rollback continue until final FYG8 health is proved or
the predeclared recovery path is exhausted.

**Physical-topology continuity.** From the exact Download endpoint binding
through rollback transfer and verified final-health close, the operator must
not disconnect, move, or reroute the data cable, dock, or host port. The
observer must never widen its selector or open an unapproved endpoint.

This is the permanent `S22PLUS_F1_PHYSICAL_TOPOLOGY_CONTINUITY` boundary. It
blocks physical endpoint drift from invalidating candidate attribution or
rollback authority, applies only to S22+ F1 endpoint observation and recovery,
and has no expiry. Any change to endpoint identity, topology/controller
capture, phase classification, recovery rebinding, or selector semantics
requires a new independent boundary review.

**P324 exact Type-C lane binding.** For the P324 S22+ observer and only the
exact P325, P326, and P327 successors defined below, the
approval must bind and the runner must capture/revalidate the exact `port0`
lane pair `usb:2-1.3` (`usb2-port1`, controller `0000:00:0d.0`) and `usb:3-1.3`
(`usb3-port1`, controller `0000:00:14.0`) with their shared connector/location
identity. Both lanes may be recorded, but the candidate observer may open only
the explicitly approved exact candidate endpoint at `usb:3-1.3`; foreign,
duplicate/ambiguous, incomplete, or malformed endpoint state fails closed. This
does not generalize to USB4, a shared topology suffix, another host, or another
target. Same-run Type-C partner continuity is corroborating evidence only and
never replaces the operator's no-disconnect/no-move/no-reroute condition. Any
change to this pair, its approval-bound capture/revalidation, or its
single-endpoint selector requires a fresh independent boundary review.

**P325 exact tty guard-property repair.** P325 may reuse the unchanged P324
`port0` lane capture, revalidation, single-endpoint selector, transient udev
rule, P300 passive trace, and rollback choreography only under a fresh P325
candidate identity, execution closure, connected preparation, and attended
approval. Its sole observer change is that both existing read-time
ModemManager guard property probes resolve the exact selected tty class node
instead of the USB interface node. The existing matcher must still require
both `ID_MM_DEVICE_IGNORE=1` and `ID_MM_PORT_IGNORE=1`; no parent/interface
fallback, one-flag acceptance, selector widening, retry, or extra device action
is permitted. P324 is closed and consumed and grants no replay or standing
authority. Any further guard, rule, lane, or selector change requires a fresh
independent review.

P325 D0 may classify one retained predecessor baseline as current-run clean
only when the complete raw `/proc/last_kmsg` is exactly 2,097,136 bytes with
SHA-256 `e64815cf43f0772226518d39e566d6b8670f225a0469bca89022e50a9d918552`
and the P324 decoder independently finds one integrity-clean, foreign-free
`NO_PROOF_OBSERVER` record at offset 1,657,196 for the consumed P324 run. This
exception applies only to P325 preparation, admits no other P324 bytes or
semantics, grants no replay or standing D0/F1 authority, and expires on raw
identity drift or P325 candidate intent.

P325 candidate intent has now occurred and the exact candidate is closed and
consumed. Both P325 clauses above are retained evidence only and grant no new
prepare, approval, candidate action, or replay.

**P326 fixed bidirectional-console successor.** P326 may reuse the unchanged
P324 `port0` lane selector and the proved P325 tty-class two-property guard.
It changes neither endpoint, udev rule, ModemManager predicate, P300 passive
trace, nor rollback choreography. After the exact fresh 49-byte P326 banner,
the observer may write only the two fixed run-bound lines `PING` and `SHELL`
(77 bytes total). PID 1 must return the exact run-bound `PONG ... pid=1`, and
the fixed `/bin/busybox ash` child must return the exact
`SHELL-OK ... busybox=1`; the complete device transcript is exactly 145 bytes
and is retained through the inherited raw writer before classification. Any
immediately available trailing byte is also retained and rejects the proof;
the BusyBox `ash` child exits after its fixed reply.

The P326 ramdisk may add only direct regular `/bin` and
`/bin/busybox`; the latter is the static AArch64 BusyBox 1.36.1 binary of
2,237,056 bytes with SHA-256
`d4e1ca8235fd5c47a7dfca5c9c60ad2243f5d17d3c43d58a7c42355f10fa2cba`.
The candidate remains a boot-only AP, the shell child is ephemeral, and exact Magisk
rollback plus final rooted FYG8 health remain mandatory. The two proof writes
do not authorize a caller command, a persistent shell, ADB/MTP, a package or
filesystem mutation, or a USB/Max77705 causal claim. Any command beyond those
two fixed lines, or any guard/rule/lane/selector/rollback change, is outside
P326. This clause remains H0 and inactive until its exact execution-critical
closure receives independent review and a ready declaration is published;
neither event is a device approval.

**P327 bounded framed-command successor.** P327 may reuse the exact P326
BusyBox payload and the unchanged P324/P325 topology, tty guard, udev rule,
P300 passive trace, Carrier supplement, and rollback choreography. Its sole
live-protocol change replaces the fixed P326 `PING`/`SHELL` exchange with a
16-byte little-endian `S327` version-1 frame header, CRC32, and payloads of at
most 1,024 bytes. After the exact fresh run-bound banner, the host must send
one `OPEN`, exactly the following three `EXEC` payloads in order, and one
`CLOSE`: `/bin/busybox id`, `/bin/busybox uname -a`, and the exact run-bound
`/bin/busybox echo P327-NONCE ...`. The device returns one `READY`, bounded
`DATA` plus one `EXIT` for each command, and one `DONE`. Sequence, CRC, length,
run ID, command list, and terminal status must all match.

Each child has a ten-second PID-1-owned timeout and 128-KiB output bound;
PID 1 must isolate, kill, and reap the complete child process group on timeout
or closure. The observer retains received bytes through the inherited raw
writer before classification. After `DONE`, any immediately readable trailing
byte is also retained and rejects proof. Proof requires all three fixed
commands to exit zero, root `id` evidence, a bounded Linux `uname` line, the
exact nonce reply, and clean session closure. A caller-selected or fourth
command, interactive PTY, persistent shell, filesystem mutation, ADB/MTP
substitution, selector or recovery change, or causal USB/Max77705 claim is
outside P327. The candidate
remains a boot-only AP and exact Magisk rollback plus final rooted FYG8 health
remain mandatory. This clause is H0-only until its exact execution-critical
closure receives independent review and a ready declaration is published;
neither event is a device approval.

**P328 authenticated bounded-command successor.** P328 may reuse the exact
P327 BusyBox payload, child timeout/output/process-group cleanup, P324/P325
lane and tty guard, raw-first capture, Carrier supplement, and rollback
choreography under a fresh candidate, run, preparation, and approval.  Its
protocol change replaces the public run-ID-only OPEN with one per-session
32-byte kernel-random challenge and HMAC-SHA256 authentication using one
private 32-byte key.  The key may exist only in the private candidate material
and the exact private host input; tracked files and durable results retain only
its size and SHA-256.  A short, zero, unavailable, mismatched, or replayed
challenge/tag fails before any child is created.  AUTH, READY, every EXEC, and
CLOSE bind the fresh run ID, challenge, frame role, sequence, and exact command
bytes; device comparisons are constant-time.

This symmetric-key prototype authenticates possession of that private
candidate/key pair; it does not claim hardware-backed secrecy, and anyone who
obtains the private candidate image can recover the embedded key.  That limit
must remain explicit in the P328 qualification report and any resident
successor.

The P328 live proof sends only `/bin/busybox id`, `/bin/busybox uname -a`, and
the exact run-bound BusyBox echo command.  Unlike P327, those strings are not a
device-side allowlist: the authenticated non-PTY runtime accepts one to sixteen
printable caller-selected command payloads, each bounded by the frame, a
15-second timeout, 128-KiB output, stdin `/dev/null`, and complete process-group
kill/reap for the original session group.  This establishes an authenticated
bounded command transport, not
an interactive PTY or standing command authority.  Any other P328 live
command, unauthenticated fallback, persistent session, resident retention,
filesystem or security mutation, ADB/MTP substitution, selector/recovery
change, or causal USB/Max77705 claim is outside this campaign.  P329 resident
retention is not implied; later retained command use requires its own
activated successor lane.

The candidate remains a boot-only AP and exact Magisk rollback plus final
rooted FYG8 health remain mandatory.  This clause is H0-only until the final
execution-critical closure and this boundary change receive one independent
review and a ready declaration is published; neither event is device approval.

**P329 bounded udev-settle successor.** P329 may reuse the exact P328
authenticated protocol, private key, BusyBox, command/process bounds, P324
lane, P325 two-property tty guard, raw-first capture, Carrier supplement, and
rollback choreography under a fresh P329 run identity, distinct boot-only AP,
connected preparation, and attended approval. Its only live-observer change
is a maximum 500-ms settle, polled no faster than every 25 ms, between exact
candidate endpoint selection and tty open. Every poll must keep the guard
healthy and the exact tty class node, character-device numbers, USB identity,
and approved `usb:3-1.3` topology unchanged. The observer may open only after
both `ID_MM_DEVICE_IGNORE=1` and `ID_MM_PORT_IGNORE=1` are simultaneously
present on that exact tty node. It has no parent/interface fallback, one-flag
acceptance, endpoint widening, open retry, device action, or protocol retry.
Stable absence through the bound is `guard-property-timeout`; identity or
guard drift still fails immediately.

The P328 `S328` wire magic, HMAC domains, and `P328-NONCE` proof namespace are
retained compatibility labels; all carry the fresh P329 run bytes. Reusing
those protocol labels or the same private key does not authorize P328 replay,
resident retention, an interactive PTY, or later commands. The candidate
remains boot-only and exact Magisk rollback plus final rooted FYG8 health are
mandatory. This clause is H0-only until the changed execution-critical
closure and timing boundary receive one independent review and a ready
declaration is published; neither event is device approval.

**P330 bounded pre-auth diagnostic successor.** P330 may reuse P329's exact
endpoint, 500-ms two-property udev settle, S328 HMAC protocol, private key,
command/process bounds, topology lane, raw-first capture, and rollback under a
fresh run identity and distinct boot-only AP. Its device delta emits only two
fixed type-`0x86` eight-byte diagnostic frames: `OPEN_PARSED` after exact OPEN
validation and `RNG` after nonce acquisition. `getrandom` may retry at 100-ms
cadence no more than 64 times and only for `EAGAIN`; no endpoint, open,
protocol, command, or other error is retried. The host retains actual partial
TX/RX and a bounded stage/type/hash record after raw capture closes.

Diagnostics localize failure only. They never establish challenge, HMAC,
command, shell, closure, or candidate proof; PASS still requires the unchanged
authenticated command exchange and final healthy rollback. P330 requires a
fresh preparation, exact approval, and attendance. This clause is H0-only
until the changed execution-critical closure has independent review and a
ready declaration; neither event is device approval.

**P331 bounded resident-reconnect precursor.** P331 may reuse the exact P330
endpoint, two-property settle, pre-auth diagnostics, HMAC key and framing,
command child cleanup, Type-C lane, raw-first capture, Carrier supplement, and
rollback under a fresh run identity and distinct boot-only AP. Its only device
runtime extension permits exactly two authenticated sessions and one clean
reconnect. Each session requires a fresh nonzero nonce, the unchanged HMAC
exchange, exactly one fixed heartbeat/status command, zero exit, authenticated
close, and no trailing byte. The host closes and reopens only the same exact
tty between sessions; an unclean close, timeout, authentication failure,
replayed nonce, changed endpoint, exhausted cap, or partial exchange stops
without reconnect or command replay.

This bounded two-session proof is a resident precursor only. It does not
retain the candidate after F1, install a Magisk module, create an Android
service, grant an interactive PTY or unrestricted shell, permit file transfer,
or activate A90 resident authority. Exact Magisk rollback and final rooted
FYG8 health remain mandatory. A later retained-boot or Android-resident install
requires its own target-contract lane, recovery owner, independent review, and
fresh authority. This clause is H0-only until its exact changed closure has
independent review and a ready declaration; neither event is device approval.

P331 D0 may treat one retained P330 baseline as current-run clean only when
the complete raw `/proc/last_kmsg` is exactly 2,097,136 bytes with SHA-256
`3136c504434fac224f9fb9ffe1f688d1bf73062fbb75cb0da8117a885f3e05c6`
and the fixed P330 decoder finds exactly one integrity-clean, foreign-free
`NO_PROOF_OBSERVER` Carrier record at offset 1,657,877 for consumed run
`c330f1e0a90b5e6d7c8a9b0c1d2e3f0b`. This preflight exception proves only
that the fresh P331 run is absent; it does not reuse P330 ACM proof or grant
candidate authority. It applies only to P331, and expires on raw identity
drift or P331 candidate intent.

**P332 same-FD logical-session successor.** P332 may reuse the exact P330
authenticated three-command exchange, private key, pre-auth diagnostics,
child cleanup, P329 endpoint settle, P324/P325 lane and guard, raw-first
capture, Carrier supplement, rollback, and final-health choreography under a
fresh run identity and distinct boot-only AP. Its only live runtime change is
two sequential complete P330 exchanges on one already-open tty descriptor.
The host opens and closes that descriptor once for the observation window;
there is no physical close/reopen, transport reconnect, fallback, or retry.
Session two starts only after session one returns success, both challenges
must be fresh, and proof requires both fixed-command sessions, clean closure,
zero trailing bytes, and exact ordered raw TX/RX binding.

This is a bounded logical-residency check, not a retained install or standing
session. It adds no persistent state, Android service, interactive PTY,
caller-selected command, arbitrary file transfer, selector widening, or USB/
Max77705 causal claim. Exact Magisk rollback and final rooted FYG8 health
remain mandatory. This clause is H0-only until its exact changed closure has
independent review and a ready declaration; neither event is device approval.

P332 D0 may treat the one retained P331 baseline as current-run clean only
when the complete raw `/proc/last_kmsg` is exactly 2,097,136 bytes with
SHA-256 `f33384fbedd604deca988bfb8ac9522e492aa930f5e81a816348730a5d0e3238`
and the fixed P331 decoder finds exactly one integrity-clean, foreign-free
`NO_PROOF_OBSERVER` record at offset 1,767,463 for consumed run
`c331f1e0a90b5e6d7c8a9b0c1d2e3f9b`. This proves only that the fresh P332 run
is absent; it does not reuse P331 session evidence. It expires on raw identity
drift or P332 candidate intent.

**P333 OPEN-entry diagnostic successor.** P333 keeps P332's exact two
sequential authenticated P330 exchanges on one tty descriptor, fixed three
commands, private key, endpoint settle, lane/guard, raw-first capture, Carrier
supplement, rollback, and final-health choreography under a fresh run identity
and distinct boot-only AP. Its only runtime delta emits the existing bounded
diagnostic frame with stage `0` and code `0` immediately before each of the two
out-of-line console calls. The host still sends OPEN only after the native PID1
banner, requires stage `0` before the existing OPEN-parsed and RNG diagnostics,
and performs no retry. Missing, malformed, or reordered stage `0` remains
no-proof and proceeds to the mandatory rollback.

P333 adds no framing, command, retry, reconnect, persistent state, interactive
PTY, caller-selected input, file transfer, or USB/Max77705 causal claim. Exact
Magisk rollback and final rooted FYG8 health remain mandatory. This clause is
H0-only until its exact changed closure has independent review and a ready
declaration; neither event is device approval.

P333 D0 may treat the retained P332 rollback baseline as current-run clean only
when the complete raw `/proc/last_kmsg` is exactly 2,097,136 bytes with SHA-256
`455eec000b3aa14e8fca155b857910b4ed4c16285e55e390e59dcfb2f3386ab4`
and the fixed P332 decoder finds exactly one integrity-clean, foreign-free
`NO_PROOF_OBSERVER` record at offset 1,658,084 for consumed run
`c332f1e0a90b5e6d7c8a9b0c1d2e3f8b`. This proves only that fresh P333 is
absent; it reuses no P332 session evidence and expires on raw drift or P333
candidate intent.

**P334 first-console-return diagnostic successor.** P334 keeps P333's exact
two sequential authenticated P330 exchanges on one tty descriptor, fixed
three commands, private key, stage-0 diagnostics, endpoint settle, lane/guard,
raw-first capture, Carrier supplement, rollback and final-health choreography
under a fresh run identity and distinct boot-only AP. Its only runtime change
captures the first outer console call's return and writes it into the existing
post-rollback checkpoint terminal detail: `0xB000 | errno` for return `0` or
`-1..-4094`, and `0xBFFF` when the call was not reached or the return is outside
that domain. It adds no checkpoint generation, tty response, frame, command,
retry, reconnect or persistent write. The detail identifies the first
read/OPEN boundary only when the same run retains stage 0 and no later
OPEN-parsed stage.

P334 remains a bounded diagnostic rather than a retained install or standing
session. Exact Magisk rollback and final rooted FYG8 health remain mandatory.
This clause is H0-only until the exact changed closure receives independent
review and a ready declaration is published; neither event is device approval.

P334 D0 may treat the retained P333 rollback baseline as current-run clean only
when complete raw `/proc/last_kmsg` is exactly 2,097,136 bytes with SHA-256
`ce236dfaddd23c9edd5165cee871d576cb8bb106ad4dbbf508c2861162ae617d`
and the fixed P333 decoder finds exactly one integrity-clean, foreign-free
`NO_PROOF_OBSERVER` record at offset 1,652,363 for consumed run
`c333f1e0a90b5e6d7c8a9b0c1d2e3f7b`. This proves only that fresh P334 is
absent; it reuses no P333 session evidence and expires on raw drift or P334
candidate intent.

**P335 attended current-boot resident lease.** A fresh exact P335 approval may
leave the ordinary F1 journal at `OBSERVED` after one exact candidate transfer
and the manifest-bound authenticated listener proof. Only after a separate
no-clobber lease and guard are durably published and directory-fsynced may the
candidate-observer guard and host session lock be released. The lease permits
at most one attended hour and 16 named read-only actions from the immutable
manifest during that same boot. Every action freshly revalidates the exact
target, endpoint, topology, candidate identity, unchanged nonzero per-boot
identity, private key receipt, catalog and recovery owner, then records one
durable intent and one result. The reviewed host runner never accepts a caller
command, shell fragment, path, executable or environment, and an uncertain
intent or dispatch is never replayed. The inherited device parser can accept a
bounded printable authenticated command and is not claimed as a device-side
allowlist; direct use outside the named host runner has no authority.

The lease is an intermediate nonterminal observation state, not
`RESIDENT_HEALTHY`, Android health, a reboot-persistent promotion, F1 closure,
standing authority or a new candidate. Failure or ambiguity before listener
proof takes the ordinary immediate rollback branch. Lease expiry, operator
stop, attendance loss, target or closure drift, unexpected reboot, listener
failure, recovery-path loss or an uncertain action permits only the originally
approved exact Magisk rollback. Candidate replay and a replacement artifact
remain forbidden. The F1 result and campaign-ledger row are published only
after exact rollback and final healthy rooted FYG8 Android return.

The ordinary `OBSERVED` transition and its subsequent `candidate_boot_ready`
event must both be durable before lease publication, preserving the order
`OBSERVED -> candidate_boot_ready -> lease/guard`. The lease uses schema
`s22plus_fyg8_p335_resident_lease_v1`, owns its monotonic one-hour deadline,
and keeps a separate append-only action intent/result journal. Initial proof is
exactly two same-FD sessions followed by one host close/reopen session. After
that proof the listener admits at most one authenticated session for each of
the 16 lease actions; neither the proof nor an action creates an extra retry or
reconnect budget. Named actions exist only inside the active P335 F1 lease and
are not independent D1 or standing authority.

P335 reuses P334's authenticated S328 framing, fixed BusyBox child isolation,
three named commands and exact rollback under a fresh run identity and distinct
boot-only AP. It adds only two initial same-FD logical sessions, one exact host
tty close/reopen session, a single per-boot identity shared by all sessions,
and the low-duty listener needed for later lease actions. Expected idle or
no-peer outcomes may return only to the wait state; protocol,
authentication, command, child-cleanup or unexpected I/O failure parks the
listener. P335 adds no persistent file, Android service, interactive PTY,
file transfer, generic shell authority, package, mount, property/service
change, reboot, unattended control or non-boot payload. This clause is H0-only
until its complete changed execution closure receives independent review and a
ready declaration; neither event is device approval.

**P336 long-idle resident resynchronization.** P335 is consumed and grants no
P336 session or replay authority. A fresh exact P336 candidate may retain the
same three-command, current-boot, attended lease only to repair the observed
long-idle host reopen boundary. Its initial three-session candidate proof and
all P335 lease, recovery, target, topology, authentication, command, time and
action-count restrictions remain unchanged.

Before a later P336 action reads a candidate preamble, the host sends exactly
one run-bound protocol OPEN on the freshly rebound tty and then consumes a
finite byte-bounded sequence. Before exact OPEN_PARSED, that sequence may
contain only complete exact P336 banner plus stage-zero diagnostic preambles;
foreign, partial, malformed, excessive or out-of-order bytes stop the action.
This is synchronization, not a retry: only one OPEN, AUTH and command tuple may
be sent for one durable action intent.

Every P336 post-intent exit, including a parser or timeout exception, durably
retains bounded partial TX/RX and the exact audit stage before publishing its
successful or uncertain action result. An uncertain result immediately selects
the existing rollback owner and never reopens the lease. The finalized action
runner and activation identities are part of the fresh preparation/approval
closure; no runner may be invented after candidate transfer.

P336 adds no command, caller-selected shell, interactive PTY, file transfer,
persistent state, reboot, Download request, unattended control or non-boot
payload. This clause is H0-only until its changed execution closure receives
independent review and a fresh ready declaration; neither is live authority.

**P337 first-OPEN failure diagnostic.** P336 is consumed and grants no replay.
P337 keeps its successful wire exchange, fixed three-command catalog, 300-second
observation, boot-only transfer and exact rollback unchanged. Only when the
first framed OPEN read fails, the device may make one best-effort existing
type-0x86 diagnostic write at stage 3 with the bounded negative errno; a
complete but rejected OPEN uses stage 3/code 1. The original failure is then
returned. No retry, extra wait, command, action lease or new authority is added.
The raw receipt remains authoritative if this best-effort diagnostic is absent.
Fresh D1/D0 baselines, independent review, preparation and attended F1 approval
remain required; success still requires the complete intended proof and healthy
post-rollback return.

**P338 first-OPEN branch diagnostic.** P337 is consumed and grants no replay.
P338 keeps P337's successful session, three fixed commands, 300-second
observation, boot-only transfer, exact rollback, lease, and pre-arm label
unchanged. Its sole delta is one existing stage-3/type-`0x86` diagnostic code
for the first framed OPEN read: `0` header-read errno, `1` header validation,
`2` body-read errno, or `3` CRC rejection. The original read/validation errno
is returned unchanged; the diagnostic is best effort and never changes the
success path. No retry, wait, command, lease, shell, reconnect, or global gate
is added, and the branch receipt never proves candidate success or causality.

P338 uses a distinct overlay, run, schemas, source closure, predecessor
rejection, accepted/rejected receipt path, final-stock projection, and
pre-arm lease/label. Fresh D0 preparation may use exactly one retained P337
rollback baseline only when the complete raw `/proc/last_kmsg` is exactly
2,097,136 bytes with SHA-256
`64ac7a5b6666c4a21ce23effce2ec13015cdbdb985555300202ad46d8fe26a11`, and the
current P337 adapter classifies exactly one `c337f1e0a90b5e6d7c8a9b0c1d2e3f3b`
record at offset `1,657,825`, exact/long count `1`, foreign count `0`,
`candidate_success=false`, proof class `NO_PROOF_OBSERVER`, and integrity issue
`p320-stock-envelope-shape`. This exception proves only that fresh P338 is
absent, admits no P337 replay or standing authority, and expires on raw
identity drift or P338 candidate intent. If the fresh raw differs or rejects,
the separately authorized attended D1 fallback remains the only route; this
clause creates no P338 D0/D1 clone script. P338 still requires fresh
preparation, independent review, attended approval, and healthy exact
post-rollback return.

**P339 rejected-OPEN header capture.** P338 is consumed and grants no replay.
P339 keeps the P338 success path, three fixed commands, session/reconnect
bounds, 300-second observation, boot-only transfer, exact rollback, lease, and
timeouts unchanged. Stage 3 now separates header grammar (`1`) from a
grammar-valid but semantically rejected OPEN (`4`). For only those two
rejections, stages 4 through 7 may best-effort carry the rejected 16-byte
header as four little-endian 32-bit words using the existing type-`0x86`,
8-byte diagnostic payload. Partial word capture remains no-proof. No frame
type, payload width, retry, resynchronization, drain, wait, handshake, command,
shell, reconnect, or gate is added; the original failure is returned.

P339 uses a fresh run, overlay, schemas, source closure, artifact and observer
namespaces. Fresh D0 preparation may admit exactly the retained P338 rollback
raw only when it is 2,097,136 bytes with SHA-256
`321b03b24c488aa86f9cd2809dfdfdd2fa28fc8f5905183bbfe510cb1d58ab23`,
contains the P338 run ID exactly once at byte offset `1,658,754`, contains no
P339 run ID, and the P338 adapter reproduces
`P320_STOCK_WITNESS_BASE_SHAPE_FAILURE`, one foreign family, zero exact/long
records, `candidate_success=false`, `NO_PROOF_OBSERVER`, and sole integrity
issue `foreign-or-malformed-v2-long-record`. This narrow exception proves only
that fresh P339 is absent; it expires on raw drift or P339 candidate intent.
If it does not match, only the already reviewed attended D1 baseline fallback
may create a new boot before a new D0. No P339 D0/D1 clone is introduced.
P339 still requires independent review, fresh preparation, attended F1
approval, mandatory rollback, and healthy exact return.

**P340 initial failure-capture repair.** P339 is closed and consumed, with no
replay. P340 preserves its device success/failure behavior, fixed three-command
catalog, HMAC, session/reopen bounds, deadlines, boot-only AP and exact rollback;
only the candidate identity changes on the device. The host's real initial
reader may retain at most four existing 24-byte diagnostics at stages 4–7
after stage 3/code 1 or 4, using the same descriptor, raw writer and original
deadline. It then returns the original failure to the rejecting parser.
Partial, malformed or absent suffix bytes remain retained no-proof evidence.
The fresh P340 receipt accounts for stage 0 before the stage-3 reason, without
reinterpreting the consumed P339 result. No transmission, retry, reconnect,
resynchronization, timeout extension, new frame or command, caller shell,
standing authority, or new execution gate is added. P340 uses its own run,
overlay, schemas, source closure and preparation. Existing D0/D1 baseline
rules, independent review, fresh attended F1 approval, mandatory exact rollback
and healthy return still apply; this creates no campaign-specific D0/D1 clone.

**P341 host-first OPEN.** P340 is closed, consumed and never replayable. This
successor retains the same three authenticated sessions, fixed command tuple,
HMAC, deadlines, boot-only payload and mandatory exact rollback. After existing
exact-target raw-TTY setup, the host sends the existing run-bound OPEN once
before reading a banner. The device consumes and validates that OPEN before
its sole session banner and stage-0/OPEN_PARSED diagnostics. Initial, same-FD
and reopened session entries share this ordering; no second OPEN, new frame,
resynchronization scan, retry, longer deadline or caller command is introduced.
No-input waiting emits no unsolicited bytes. Any partial OPEN consumption
survives an error and cannot be mistaken for empty idle or replayed. Malformed
pre-banner diagnostics remain bounded raw NO_PROOF evidence; the observer must
not invent a banner to normalize them. Existing authentication and command
failures still stop. This ordinary F1 closes through exact rollback and health;
it does not activate later resident actions or transfer the P335/P336 lease.
New identity, source closure, artifact qualification, independent review,
fresh preparation and returned attended F1 approval are required. This clause
grants no device authority on its own.

**P342 bounded same-FD idle reuse.** P341 is closed and consumed, never replayable.
A fresh P342 identity preserves its device listener, host-first OPEN, HMAC,
fixed three-command tuple, 30-second per-session bound, exact endpoint guards,
boot-only AP and mandatory Magisk rollback. The initial observer runs two
complete same-FD sessions, waits at least 120 seconds without transmission on
that same open descriptor, runs a third same-FD session, and closes/reopens
once for the fourth session: twelve fixed command executions total.
The idle phase may occupy at most 180 seconds, reserving four 30-second
exchange windows within the existing 300-second observation bound; it never
extends that outer bound. Unexpected idle bytes are retained and stop the
trial rather than being drained or treated as a synchronization preamble.
Any failure retains partial session/idle evidence and takes ordinary rollback;
no session, command, OPEN, descriptor reopen or uncertain action is retried.
Success requires the exact four-session proof and same-FD idle timing receipt
bound together in the immutable candidate receipt, followed by exact rollback
and healthy rooted FYG8 return. This activates no later-action lease, generic
shell, interactive PTY, persistent state or autonomous mode control.
P342's exact `live-state.json` uses the existing terminal-result 64-KiB bound
because four sessions plus decoded supplemental state exceed 32 KiB; its
fields and capture limits are unchanged and other journal records stay 32 KiB.
Fresh artifact qualification, changed-closure independent review, ordinary D0
preparation and returned attended F1 approval remain required. The existing
D1 baseline fallback is used only when needed; no new D0/D1 wrapper is created.
This clause alone grants no live authority.

**P343 named read-only exploration.** P342 is CLOSED and consumed. This fresh
successor retains host-first OPEN, HMAC, raw capture, exact current-boot binding,
initial four-session/120-second idle proof and boot-only Magisk rollback. It
reuses the P335 attended current-boot lease journal in a distinct P343 namespace:
at most one hour and sixteen later named sessions, with no renewal or replay.
The initial proof still executes the original identity/kernel/nonce tuple.
After that proof, `OBSERVED` and `candidate_boot_ready` must be durable before
lease/guard publication; successful guard release is required before returning
an active intermediate lease. This is not F1 closure or Android healthy state.

Each later session executes exactly `id`, one selected query, then the run-bound
nonce command through the existing BusyBox child. The only query names and
bytes are `kernel` (`/bin/busybox uname -a`), `processes` (`/bin/busybox ps`),
`mounts` (`/bin/busybox head -c 8192 /proc/mounts`), `memory`
(`/bin/busybox head -c 4096 /proc/meminfo`), and `usb-state`
(`/bin/busybox cat /sys/class/udc/a600000.dwc3/state`). Both host catalog and
device sequence-4 validator use this closed list. Sequence 3 and 5 keep their
exact identity/nonce checks; framing and HMAC are unchanged. No caller shell,
path, executable, environment, write, package, service, mount, persistent file,
interactive PTY, reboot or Download action is exposed by this catalog.

The action runner uses the ordinary prepared manifest/run address and accepts
only a named action. The fresh F1 execution closure binds its code, catalog,
lease core, observer, key and recovery owner; no second activation JSON or
per-query human approval is required within that attended exact lease.
Target/transaction locks serialize actions with recovery. Before every effect
the runner revalidates lease/target/topology/key, durably records one intent,
and authenticates the unchanged per-boot ID before the first EXEC. One session
has at most 30 seconds, clamped to remaining lease time immediately before
OPEN; existing command/output bounds remain. Partial RX/TX and failure details
are preserved privately. Uncertain intent, failed authentication/command,
expiry, drift, attendance loss or operator stop permits only the already bound
rollback. This does not establish automatic recovery if the listener fails.

P343 exploration PASS requires initial proof, at least one completed named
action and no unresolved/failed action, exact rollback and final rooted FYG8
health. The close record derives the bounded action summary from the retained
lease and result receipts; initial USB proof and later exploration proof remain
separate. No action or only unproved actions yields NO_PROOF after healthy
rollback, never replay. The current P342 trial remains consumed. P343 needs
independent review of this changed closure, qualified artifacts, fresh ordinary
preparation and returned attended F1 approval before execution. Until those
steps complete this capability is H0 only.

**P344 result-publication successor.** Consumed P343 remains CLOSED and NO_PROOF.
P344 retains the exact P343 five-query catalog, host-first authentication,
four-session/120-second initial idle proof, one-hour/sixteen-action attended
lease, timeouts, boot-only payload and mandatory exact rollback. The device
behavior changes only by fresh identity; the host reads CommandResult.term_signal
into the unchanged signal_number result field. P344 receives separate run,
schema, source, artifact, action/lease and journal namespaces. Actual observer
arming and action-result publication/summary regressions, changed-closure review,
qualified artifacts, ordinary fresh preparation and returned attended approval
remain required. No replay, new control/shell, baseline exception or new D0/D1
wrapper is introduced; the existing D1 fallback is used only if needed.

**P345 bounded read-only shell qualification.** P344 remains
CLOSED, consumed and never replayable. This first successor qualifies free
ash syntax within a fixed read-only child view, not a resident lease or
unrestricted root shell. The only live command sequence is the immutable
five-session qualification in the reviewed P345 observer: child read/write-denial
canary, expected nonzero exit, timeout, authenticated cancel, and successful
pipeline/substitution afterward. Every session retains fixed parent identity
and fresh-run nonce witnesses. It uses one exact already-bound tty descriptor,
five distinct authenticated challenges and one unchanged authenticated per-boot
identity; no reopen, retry, resynchronization or later caller command is allowed.

The five-session limit is enforced by the reviewed host qualification path,
not a device-side hard counter. After the fifth session the host probes for
unexpected trailing bytes, closes its descriptor and proceeds to mandatory
rollback without sending another command. The inherited device listener remains
available while awaiting physical rollback; that capability grants no sixth
session, later sender/key use, lease or standing command authority. This process
does not claim that the device listener terminates after five sessions.

Only sequence 4 enters the fixed child mount namespace. It makes mount
propagation private, constructs a volatile tmpfs view containing only static
BusyBox and the reviewed finite proc/sys text snapshots, remounts that view and
BusyBox read-only, chroots, closes extra descriptors, drops groups/UID/GID and
capabilities, applies resource limits and no_new_privs, then installs the
reviewed inherited syscall filter. Setup failure exits before ash and retains
a bounded error marker. No device nodes, storage mounts, proc process/fd/root
paths, network or control channel enter the view. The parent PID1/USB owner is
not placed inside this child restriction. Shell text validation is not the
write barrier, and this lane makes no kernel-exploit resistance claim.

S328 framing and existing authentication remain; type 5 is an authenticated
sequence-4 CANCEL bound to current run and session challenge. EXIT followed by
type 0x88 ACK0 proves active cancellation; ACK1 identifies already-completed
work without repeating a device effect. A normal nonzero exit, timeout,
truncation or cancellation is a command outcome only with proved cleanup and
terminal framing. Missing terminal, invalid/partial cancellation, identity
drift or transport uncertainty stops qualification. Existing 15-second child,
128-KiB output and 300-second outer observation bounds remain. This first
qualification requires its exact expected outcomes, not merely absence of a
transport error, and no expected failure is relabeled successful execution.

Complete qualification still requires ordinary boot-only exact Magisk rollback
and final rooted FYG8 health. It opens no later-action lease, interactive PTY,
persistent installation, reboot/Download shell command, autonomous recovery or
standing shell authority. Fresh source/artifact qualification, independent
changed-boundary review, ordinary preparation, and returned attended F1
approval are required. This capability is active only for the exact independently
reviewed P345 execution closure and its published ready declaration. Without
both matching inputs it remains H0; neither source tests nor this definition
alone authorizes a device action or waives the fresh attended F1 approval.

**P346 numeric-witness and result-projection successor.** P345 is CLOSED,
healthy, consumed and never replayable. P346 retains its five same-descriptor
qualification sessions, fixed read-only child view/filter, authenticated CANCEL,
expected exit-7/timeout/cancel/pipeline outcomes, deadlines, output bounds,
boot-only payload and mandatory exact Magisk rollback. It requests numeric
child UID/GID separately, shares numeric parent-ID validation, stores JSON-stable
metadata and uses its own receipt projection. Fixed P345 canary/setup/CANCEL
markers are inherited protocol vocabulary; fresh run ID, banner, authenticated
nonce witnesses, Image/init join, schemas and execution closure identify P346.
No syscall, command authority, lease, reopen, retry or recovery scope is added.
P344 remains the pinned packaging construction base; consumed P345 artifacts,
journals and outcomes are preserved. Successor artifact validation is read-only;
only fresh build creation publishes its new result. Independent changed-closure
review, fresh source/artifact qualification, matching raw-first audit and ready
bindings, ordinary D0 preparation and returned attended F1 approval remain
required. Existing attended normal-reboot D1 may be used only when needed for
the baseline under current operator authority; no new D0/D1 runner or baseline
exception is introduced. This clause alone grants no device authority.

**P347 output-integrity and timing successor.** P345 and P346 remain CLOSED,
consumed and never replayable. P347 keeps their five same-descriptor sessions,
fixed read-only child view, UID/GID/capability drops, resource limits, authenticated
CANCEL, 15-second child and 300-second observation bounds, 128-KiB output bound,
boot-only payload and mandatory exact Magisk rollback. Parent sequence-3/5
identity and nonce witnesses remain fixed. It opens no later shell lease.

Before child exec, P347 makes only the new output pipe's write end blocking;
the parent read end remains nonblocking, so existing timeout/cancel/cleanup
ownership is unchanged. An output setup failure exits 126. Sequence 4 ash
uses pipefail; expected-denial control flow is retained and set-e is not added.
The versioned read-only child adds only AArch64 clock_nanosleep with clock ID
CLOCK_REALTIME and flags 0, matching the fixed BusyBox relative sleep call.
Other clock IDs/flags and the inherited default-denied surface remain denied.
This permits no clock setting, sysinfo, limit mutation, new filesystem view,
process escape, network or device control. Consumed P345/P346 child sources
are not repinned or replaced.

The qualification remains exactly five sessions and fifteen commands. Canary
snapshot/ID reads now check command status. The final session checks a nonempty
fixed version snapshot via checked substitution, then exactly 120,000 bytes of
bounded awk output followed by the existing pipeline marker. The observer
requires the full expected output bytes and a timeout duration of at least
15 seconds, including retained-receipt reopening. This qualifies the named
snapshot reads and fixed witnesses, not arbitrary BusyBox applets' semantic
correctness; unsupported ulimit/uptime/free remain outside this proof.

P347 needs its own fresh run/banner, Image/init/AP and complete executed-source
closure, independently reviewed implementation and raw-first path, fresh
artifact/static/ready qualification, ordinary D0 preparation and separately
returned attended F1 approval. Existing attended ordinary-reboot D1 may be used
only when needed for baseline preparation under current operator authority;
no new D0/D1 runner, baseline exception, retry, reopen, recovery deviation or
standing authority is introduced. This capability grants no device authority
without those matching inputs.

**P348 attended retained read-only shell.** P344 and P347 remain CLOSED,
consumed and never replayable. This successor retains P347's isolated read-only
child view, resource/UID/GID/capability restrictions, syscall filter, blocking
output writer, pipefail, 15-second child limit and 128-KiB output cap. It adds
an attended current-boot shell lease with at most one hour and 16 later actions.
It does not activate an unattended session, interactive PTY, persistent install,
writable filesystem, network, new syscall, reboot or Download shell command.

Initial qualification uses the five P347 semantic cases on the fresh candidate
and one further fixed witness after exactly one clean tty close/open and at
least 120 seconds idle, inside the 300-second observer bound: six sessions,
18 commands, fresh challenges and one unchanged authenticated per-boot identity.
The first five use one descriptor; the sixth verifies clean reopen. There is no
retry, resynchronization or extra session after uncertainty. Accepted observation,
OBSERVED and candidate_boot_ready precede durable no-clobber lease/guard
publication and verified observer-guard release. ACTIVE is an intermediate F1
state, not Android health or terminal success. Publication/release failure
permits only the already bound exact rollback.

The reviewed host action runner accepts one private file containing 1–1,023
bytes under the existing shell encoding rules, binds the exact bytes to a
one-shot intent, and sends only the parent identity / selected isolated shell /
fixed nonce tuple. Each action creates a fresh child; it transfers no shell
variables, working directory or background jobs to the next action. No caller
executable, environment, transport or recovery parameter is accepted. Under
existing target/transaction locks it revalidates source, lease, target, topology,
key, candidate, host clock/boot epoch and recovery owner, opens the exact tty
once and proves unchanged authenticated device boot before EXEC. The full
30-second session window must remain before OPEN; its deadline never exceeds
lease expiry. Host reboot/suspend, pending intent, malformed receipt, drift,
expiry, budget exhaustion or attendance loss blocks further actions and requires
rollback. Neither a new invocation nor a reporting cut renews or replays work.

A complete nonzero result (except 126/127), timeout, bounded truncation or
cancel may permit another action only after valid cleanup, terminal frames and
final nonce witness. Preserve actual outcome, flags, code, signal and output
length; protocol completion is not command success. Codes 126/127 remain
stop-and-recover under the inherited ambiguous exec-failure encoding. CANCEL
is sent once by the existing descriptor owner; ACK0 and ACK1 retain their
active/already-completed meanings. Missing or inconsistent terminal evidence
is uncertainty, never a retry. Terminal raw/result evidence survives expiry or
receipt failure without rewriting consumed action intent or effect history.

P348 reuses the existing physical Download and exact Magisk boot-only rollback
owner. Malformed shell evidence must not prevent that already bound recovery.
Final capability PASS requires initial qualification, the reviewed later-action
acceptance sequence with exact outcomes and no unresolved action, exact rollback
and final rooted FYG8 health. Functional proof and rollback health remain separate;
short observed use does not prove an hour of residency or arbitrary applet meaning.

This capability is H0-only until its actual execution-critical closure, raw-first
paths, host clock and retained-receipt consumers pass independent review and
fresh artifact/static/ready qualification. Ordinary current D0 preparation and
separately returned attended F1 approval remain mandatory. Existing ordinary
reboot D1 may be used only when needed for fresh baseline preparation under
current operator authorization. No new D0/D1 profile or baseline exception is
introduced. This clause by itself grants no device effect or later shell use.

**P349 attended current-boot RAM workspace and hour witness.** P348 remains
CLOSED and consumed. P349 retains the preceding P348 attendance, exact binding,
locks, source closure, initial six-session/120-second reopen qualification,
authentication, no-replay, stop, raw evidence and physical Download/Magisk
rollback requirements. Its separate fresh candidate, schemas and journals never
reuse a consumed lease. The only child filesystem expansion is a fixed `/work`
bind of a parent-created tmpfs, bounded to 8 MiB and 256 inodes, owned by
UID/GID 65534 with nosuid/nodev. Parent setup occurs once before the listener;
the parent never traverses or processes caller-created workspace paths. A
fresh isolated child can create/read/modify/remove files and invoke the fixed
BusyBox interpreter on a workspace script. Files persist only within this
candidate boot; shell variables, cwd and background jobs do not persist.

The rest of the child view remains read-only: one fixed BusyBox and the six
bounded snapshots. The inherited privilege drop, closed inherited descriptors,
no capabilities, no_new_privs, private mount namespace and default-deny seccomp
remain required. The target filter adds write flags on openat and mkdirat,
unlinkat and renameat only within that isolated filesystem. No privileged
shell, device node, network, persistent storage, mount, reboot, separate
executable-upload API or recovery command is added. Only fixed BusyBox script
execution is qualified; arbitrary ELF execution is unqualified. The executable
workspace is still subject to the same privilege and syscall limits. Resource bounds remain
15 seconds per child, 128 KiB output, 64 KiB per file, 64 MiB address space,
16 processes and 32 descriptors. Capacity exhaustion/cleanup is host-qualified;
that evidence is not an on-device capacity claim.

The attended lease is at most 3,900 seconds with 16 later actions. Every action
still needs its complete 30-second window before expiry. Functional PASS
requires the ordered checked-snapshot, RAM create, cross-child modify, script
execution, exit-7, timeout, cancel and post-cancel success roles, followed by
20/40/60-minute workspace witnesses. The durable action intent for each timed
witness must be issued at least 1,200/2,400/3,600 seconds after durable lease
opening. Reopened authenticated raw frames must prove each command and the same
device boot. Late result publication, lease duration, wall-clock scheduling or
rollback health alone cannot prove the hour. This proves sampled residency and
workspace retention, not continuous monitoring or arbitrary applet behavior.
Exact rollback and final rooted FYG8 health remain separate required evidence.

P349 is H0-only until its execution-critical closure and higher-precedence
interactions pass independent review and fresh artifact/static/ready
qualification. Current D0 preparation, any needed already-authorized ordinary
reboot D1, and separately returned attended F1 approval remain required. This
clause grants no unattended use or device effect by itself.

**P350 attended fixed display observation.** This is a separate boot-only
successor; P349 remains unchanged. Keep the existing 73-module USB plan and
indices. After authentication, one exact `P350_DISPLAY_ONCE` command may run
the fixed packaged renderer, with its boot-local slot consumed before fork.
It loads only the nine hash-bound display additions in their checked dependency
order, using current primary-panel command-line parameters. No arbitrary root
command, secondary panel, module replay/unload or later-action lease is added.
The parent retains the existing pipe, cancellation and failure handling; only
this command has a 60-second bound. A blocked kernel call still requires the
ordinary attended physical Download recovery; killing a process is not recovery.

The fixed child creates only the primary DRM character node under checked RAM
`/dev`, opens DRM master, then drops to UID/GID 65534 with no capabilities. It
uses two WC buffers and ten counter frames, reusing a buffer only after a matching
flip-completion event. It refuses conflicting scanout and completes a disable
before normal cleanup. Persistent storage, diagnostic sysfs, POC erase/program and arbitrary device-node
access are outside this path. The retained automatic gamma-read sequence is
separately reviewed; common POC and DDI-SPI implementations are excluded. The reduced module's
existing diagnostic guards and reviewed source/config identities remain bound.

Qualification is three same-descriptor authenticated sessions: a read-only USB
witness, the fixed display command, then a read-only USB witness on the same boot.
There is no idle/reopen campaign or repeated shell qualification. The host bound
is 150 seconds, with 75 seconds for the display session. Machine PASS establishes
completed DRM events and USB return; visible run-ID/counter output needs operator
corroboration and must remain UNPROVED without it. Exact rollback and final FYG8
health are mandatory independently of display success.

P350 remains H0-only until independent execution review and fresh artifact/static
qualification pass. Fresh connected preparation and the ordinary returned
attended F1 approval are still required. This clause grants no device effect.

**P351 attended fixed display successor.** P350 is consumed and never replayable.
P351 keeps its three authenticated same-descriptor USB/display/USB sessions,
60-second child bound, 75-second display-session bound, 150-second host bound,
privilege drop, fixed DRM operations and mandatory attended physical recovery.
Only the fresh `P351_DISPLAY_ONCE` literal selects the one-shot child; no lease,
arbitrary root command or additional display attempt is authorized.

The unchanged 73-module USB plan precedes twelve exact display additions:
`pmic_class`, S2DOS05, the reviewed GPIO-I2C module restricted by platform ID to
the root `i2c@50` bus, then the existing nine additions. The generic GPIO-I2C
module is not substitutable. Its no-`reg`, pins 20/21, index 50, sole S2DOS05
child/address and reviewed initialization properties remain exact. No
`driver_override` write is permitted. All applicable merged DTs must pass the
source-bound display supplier, device-creation and driver-consumed prerequisite
closure; a symbol/CRC graph alone is insufficient.

After each insertion has completed once, the child may poll for at most 15
seconds with 200-ms intervals. It reads only the two exact driver symlinks,
bounded cached regulator `name` attributes and primary DRM `dev` attribute;
two further fixed display-driver symlinks are diagnostic only. Success requires
two fresh complete snapshots of the expected bus/PMIC bindings, four unique
panel power-regulator names and DRM `226:0`. Previous snapshots cannot fill
missing fields. This is prerequisite observation, not proof that all probes or
frame operations will succeed. The parent retains its total deadline and
physical recovery ownership if a kernel call blocks.

Only a failure during that post-insertion readiness phase permits one fixed
`syslog(SYSLOG_ACTION_READ_ALL, ..., 32768)` attempt before privilege drop. It
does not clear or consume the log and is never retried, including on error.
The last readiness snapshot and bounded tail are emitted through the existing
private framed capture; no raw log is tracked. Tail coverage cannot establish
absence of earlier errors. Module-insertion and later DRM failures do not arm
this diagnostic. This fixed exception does not authorize diagnostic sysfs,
`READ_CLEAR`, arbitrary logs, additional module loading or new recovery actions.

The renderer uses the checked white-background layout with a large counter,
green status block and run ID. Machine qualification requires twelve ordered
insertions, the fresh readiness record, ten completed flips, completed disable
and same-boot USB return. Visible panel output remains UNPROVED without operator
corroboration. P351 is H0-only until independent changed-closure review and fresh
artifact/static qualification pass; connected preparation and the ordinary
returned attended F1 approval remain separate requirements.

**P352 attended source-bound display successor.** P351 is consumed and never
replayable. P352 retains its twelve exact additions, fresh readiness observation,
white layout, three same-descriptor sessions, one-shot slot, privilege drop,
60/75/150-second bounds, and mandatory attended physical recovery. Only the
fresh `P352_DISPLAY_ONCE` literal selects the fixed child. There is no later lease.

The renderer requires the exact vendor DRM name `msm_drm`. It selects exactly
one returned `1080x2340x30xcmdHS` mode with the source-derived full timing tuple
in `s22plus_fyg8_display_kms_contract_h0.py`; absence, duplicate or changed timing
stops the attempt. Preferred-mode metadata is retained from the returned mode.
The distinct 30Hz PHS timing is not a fallback. TEST_ONLY, flip binding,
competing-state refusal and completed disable requirements remain unchanged.

Failures may additionally emit only bounded cached ioctl context: numeric
operation/object identifiers, fixed requested property names, up to 31
driver-name bytes encoded as hex and at most sixteen mode summaries. This
performs no new device read and does not arm the readiness-only kernel-log
diagnostic for later failures. Successful output qualification remains exact.

The source-derived nominal mode fixture covers all applicable stock DT merges;
it does not prove the runtime mode filter, panel output or recovery. P352 remains
H0-only until independent changed-closure review and fresh artifact/static
qualification pass. Connected preparation and the ordinary returned attended
F1 approval remain separate requirements. This clause grants no device effect.

**P353 attended static first-frame successor.** P352 is consumed and never
replayable. P353 retains the exact twelve display additions, current primary
panel inputs, fresh readiness, exact `msm_drm`/30HS timing, privilege drop and
ordinary boot-only candidate/exact rollback machinery. Its bounded functional
objective is the operator observing the boot logo replaced by the fixed
red/blue upper blocks and green lower block with a large black cross. Repeated
frames, completed display disable and post-display USB are not visual-success
criteria. Rollback and final health are recorded separately from that observation.

One fresh authenticated logical prefix verifies READY, BOOT and sequence 3's
fixed numeric-root parent identity. Only the exact sequence-4
`P353_DISPLAY_ONCE` HMAC request dispatches the fixed child. The host stops
reading at that dispatch; it sends no sequence 5, CLOSE, CANCEL or later command.
The host observer has a 60-second bound. Full request write and immutable raw
prefix replay prove authenticated host dispatch only, not receipt/execution by
the child, framebuffer submission or visible output. Partial write/uncertainty
preserves raw evidence and forbids retransmission. Machine receipts keep the
session unclosed and visual output UNPROVED. A later separately recorded operator
visual witness may establish the narrower first-image observation without
promoting the machine dispatch claim or overriding recovery/final-health status.

Exact transport/guard/lane checks remain required before dispatch. Their captured
scope is explicitly before the one-way action; there is no post-dispatch USB
success requirement. The host still retains an actual immutable raw endpoint
snapshot at candidate-observer closure, separately from that pre-dispatch proof.
Capture failure produces the existing explicit incomplete snapshot and bounded
error metadata; it never claims exactness or continuity. For P353's dispatch-only
observer, this closure measurement is a transport diagnostic, not a requirement
that USB continue responding after display dispatch. Drift or incomplete capture
does not erase a completed host write or a separate operator visual observation.
It does not authorize another experiment effect, retry or recovery deviation;
ordinary preauthorized rollback still requires fresh exact Download binding.
This specializes only the dispatch-versus-candidate-end classification below,
not the immutable snapshot requirement or the common failure/no-replay boundary.
The host may close its descriptor after the complete write.
After authentication the device's fixed display branch consumes its one-shot
slot before pipe/fork, uses the existing child/group supervisor and 60-second
child deadline, drains local diagnostic pipe bytes without tty forwarding, and
does not read CANCEL or write DATA/EXIT. Diagnostic text after dispatch is local
ephemeral output and is not claimed as a captured result. After the child path
returns, including setup failure/error/timeout, the authenticated console parks
before generic error publication or another session/listener. No command lease,
new daemon, replay, unattended recovery or indefinite usable runtime is granted.

Before any atomic ioctl, the renderer snapshots every bounded initial plane
ID/CRTC/FB tuple and rejects nonzero inherited FBs, foreign active CRTCs and
unexpected connector/CRTC attachments. Zero FB alone is not a splash-ownership
claim. In the fresh native context it explicitly handles every inherited plane
on the selected CRTC. It validates the primary's format/routing and expected
initial zpos/alpha/nonsecure-translation properties. It paints one linear
XRGB8888 WC buffer and submits one complete blocking ALLOW_MODESET atomic request:
fresh mode/active CRTC first, selected connector, selected primary FB/rectangles,
and FB_ID=0/CRTC_ID=0 for every other inherited plane on that CRTC. There is no
separate blanking transaction, TEST_ONLY ioctl, NONBLOCK flag, flip-event request,
second commit or alternative-mode attempt. The real commit's kernel validation
remains in force. Old-state duplicate mutations and any failure never permit a
userspace retry. The CRTC/CTL replacement is the reviewed proposed removal path;
actual hardware flush/latch and panel output require live evidence.

On successful ioctl return the child retains its fd/FB/GEM/mapping during the
attended observation window, without redraw or normal cleanup. Return zero from
the ioctl is not visible-output proof. The operator must be available for prompt
physical Download entry within the ordinary recovery bound; the host proceeds
to that existing manual-return path after dispatch. Killing the child is not
recovery, and its deadline does not replace physical recovery. Exact rollback
and final rooted FYG8 health remain mandatory regardless of visual outcome.

This capability remains H0-only until its changed renderer, runtime, prefix
observer/replay, shared receipt/result projection and target clause receive
independent review, exact artifact/static qualification and fresh connected
preparation. The ordinary separately returned F1 approval is still required.
This clause grants no device effect and changes no permanent boundary.

**P354 attended explicit-noise-disable successor.** P353 is consumed and
never replayable. P354 retains the complete P353 static-first-frame behavior,
pattern, single WC buffer, exact 30HS mode, twelve display additions, readiness,
privilege drop, one-way authenticated dispatch, 60-second child/host bounds,
pre-dispatch transport evidence, separate closure snapshot and mandatory
attended physical Download/exact rollback/final health. Its fresh literal is
`P354_DISPLAY_ONCE`; every run/artifact/observer/receipt namespace is P354.

The only display transaction delta is one additional selected-CRTC property:
resolve exactly one `noise_layer_v1` by name and include its literal value zero
in the same blocking atomic request, regardless of the cached property value.
Missing or duplicate property stops before any atomic ioctl. No second request,
alternative property, register access, mode change or retry is permitted.
This is a comparison of explicit disable with omission, not a proved correction.
Visible image fidelity and corruption remain separately recorded operator
observations; authenticated dispatch or ioctl success cannot establish either.

The existing property-presence check enforces this candidate's stated comparison
and prevents an unintended unchanged P353 transaction; it is not a new general
safety gate. Its scope ends with this candidate design and must be reconsidered
if the comparison changes. P354 remains H0-only until independent changed-closure
review and exact artifact/static qualification pass. Fresh connected preparation
and the ordinary separately returned attended F1 approval are still required.
This clause grants no device effect and changes no permanent boundary.

**P355 attended hardware solid-fill comparison.** P354 is consumed and
never replayable. P355 retains P354's primary selection, exact 30HS timing,
noise_layer_v1=0, twelve display additions, readiness, one-way authenticated
dispatch, one-shot child, 60-second bounds, privilege drop, pre-dispatch checks,
closure snapshot and mandatory attended physical Download/exact rollback/final
health. The fresh command is `P355_DISPLAY_ONCE`; its run/artifact/observer and
receipt namespaces are P355.

One selected-plane `color_fill` property is resolved by name and set to literal
`0x80ff00ff` in the same blocking atomic request. Missing or duplicate property
stops before atomic; no substitute, register write, extra commit or retry exists.
The original patterned WC framebuffer and geometry remain allocated, painted and
submitted. Source-defined hardware solid fill is the intended pixel path; the
old pattern is a distinct unsuccessful diagnostic outcome, not a fallback
attempt. The only transaction addition relative to P354 is the color property.

A full magenta field and its corruption/cleanliness require operator observation.
White (including the driver's priority error fill), the old pattern, unchanged
boot logo or an unobserved screen is not successful magenta qualification.
Machine host-dispatch proof remains separate and never asserts hardware fill,
visible output or cause. The branch changes internal format/scaler/source-geometry
handling as well as pixel sourcing; it does not remove every FB/GEM/SMMU prepare
operation. A clean result alone cannot establish a cache-coherency fault.

Property presence is scoped to this comparison's identity, not a general safety
gate; reconsider it when the comparison changes. This capability remains H0-only
until independent changed-closure review, exact artifact/static qualification
and fresh connected preparation pass. The ordinary separately returned attended
F1 approval is still required. No permanent boundary or recovery mechanism changes.

**P356 attended framebuffer magenta comparison.** P355 is consumed and never
replayable. P356 retains its exact 30HS timing, primary selection, twelve modules,
readiness, one WC allocation, geometry, noise_layer_v1=0, one blocking atomic,
privilege drop, one-way authenticated dispatch and 60-second bounds. Transport
checks, closure snapshot, physical Download, exact rollback and final health are
unchanged. The fresh literal and all run/artifact/observer namespaces are P356.

The visible 1080x2340 buffer pixels become XRGB8888 magenta 0x00ff00ff; the eight
padding pixels in each 4352-byte row stay white. The selected-plane color_fill
property is explicitly zero in the same request, requiring the existing unique
property lookup; absence or duplication stops before atomic. The transaction
otherwise matches P355. No alternative source, cache-control operation, extra
commit, retry or driver patch is introduced. The prior initial-plane FB-zero
requirement and fresh framebuffer remain in force; this is a first-enable
comparison, not an attempt to retain P355's old hardware state.

The intended observation is full magenta and whether corruption is present.
White/error fill, unchanged logo or an unobserved screen is not successful
framebuffer-magenta qualification. Host dispatch is not execution or visual
proof. Clean constant-color output does not prove arbitrary pattern correctness
or exclude addressing/cache faults that a uniform input can hide. Corruption
would establish failure for this ordinary-buffer input, not identify its cause.
This capability remains H0-only until independent changed-closure review and
exact artifact/static qualification pass, followed by fresh connected preparation
and the separately returned attended F1 approval. No permanent boundary changes.

**P357 attended opaque ABGR8888 framebuffer comparison.** P356 is consumed
and never replayable. P357 retains its exact normal WC GEM allocation, one
1080x2340 framebuffer with 4352-byte pitch, 30HS timing, primary selection,
twelve display modules, readiness, noise_layer_v1=0, color_fill=0, one blocking
atomic request, privilege drop, authenticated one-way dispatch and existing
60-second bounds. Exact source closure, transport checks, physical Download,
Magisk rollback and final health remain unchanged.

The renderer requires ABGR8888 support during plane selection and uses that
same FourCC in ADDFB2. Visible pixels are opaque magenta 0xffff00ff and the eight
row-padding pixels are opaque white 0xffffffff. Allocation, offset, geometry,
barrier, lifetime and atomic property set remain unchanged. No new heap,
cache-control ioctl, driver patch, retry or additional commit is introduced.

This compares a normal framebuffer format with the format used internally by
P355 hardware fill and observed among Android's allocated buffers. It changes
format/alpha-dependent processing and does not isolate cache coherency. Android
allocation metadata does not prove active scanout or the carrier photo's exact
configuration. Success requires operator-observed clean full magenta; corrupted
magenta, white/error fill, unchanged logo or an unobserved screen is not clean
output qualification. Host dispatch is not execution or visual proof. Any
result preserves uncertainty about cause and follows the exact rollback.

This capability remains H0-only until independent changed-closure review and
exact artifact/static qualification pass, followed by fresh connected preparation
and the separately returned attended F1 approval. No permanent boundary changes.

**P358 attended cached ABGR8888 framebuffer comparison.** P357 is consumed
and never replayable. P358 keeps the P357 opaque ABGR8888 magenta bytes, white
padding, 1080x2340 geometry, 4352-byte pitch, 30HS timing, primary selection,
twelve display modules, readiness, noise_layer_v1=0, color_fill=0, one blocking
atomic request, privilege drop, one-way authenticated dispatch and existing
60-second bounds. Exact source closure, transport checks, physical Download,
Magisk rollback and final rooted FYG8 health remain mandatory.

The one functional renderer change is GEM_NEW flags from
`MSM_BO_SCANOUT | MSM_BO_WC` to `MSM_BO_SCANOUT | MSM_BO_CACHED`. Allocation-size
bounds, MAP_SHARED mapping, ADDFB2 ABGR format and pixel values are unchanged.
No new heap, DMA-BUF import/export, cache-control ioctl, kernel/module patch,
userspace retry, redraw or additional atomic commit is introduced.

This flag selects cached protection and shmem-file mmap bookkeeping, retains
the GEM fault callback, and moves DMA mapping from the WC first-fault path to
the checked framebuffer-preparation path. It is not a pure cache-coherency
experiment. The source/default-buffer behavior and coherent DT declaration
justify this comparison but do not prove live native PTE/cache state or the
cause of P357 corruption. Success requires operator-observed clean full magenta;
corruption, white/error fill, unchanged logo or no observation does not qualify.
Host dispatch and supplemental Carrier remain separate from visual evidence.
Every outcome follows exact rollback and final health. The unchanged vendor
DMA-map failure branch may internally retry; this capability does not claim one
internal mapping attempt or qualify that error branch. No mapping failure has
been observed, and existing child bounds and physical recovery remain required.

This capability remains H0-only until independent changed-closure review,
exact artifact/static qualification, fresh connected preparation and separately
returned attended F1 approval. No permanent boundary or recovery mechanism changes.

**P359 attended cached static-pattern successor.** P358 is consumed and never
replayable. P359 retains P358's CACHED ABGR8888 allocation/mapping, 1080x2340
geometry, 4352-byte pitch, 30HS timing, twelve display modules, readiness,
noise_layer_v1=0, color_fill=0, privilege drop, one authenticated one-way dispatch,
one blocking atomic request and existing 60-second bounds. The only functional
renderer change is the pixel pattern: red upper left, blue upper right, green
lower half, a four-pixel black grid every 120 pixels and an eight-pixel white
visible border. Row padding stays opaque white; every visible pixel is opaque.
No redraw, second commit, new ioctl, kernel/module change or userspace retry is
introduced. P358's unchanged vendor DMA-map error-branch limitations still apply.

Success requires the operator to observe the expected color positions, regular
grid and complete border without breakup or displacement. Host dispatch remains
separate from visible-output evidence and does not prove renderer completion.
Every outcome requires physical Download, fresh exact rollback binding, exact
Magisk rollback and final rooted FYG8 health. P358's post-dispatch endpoint-
departure failure remains preserved with same-journal recovery and CLOSED/19;
its physical cause is unproved. No failed snapshot is accepted as continuity,
and no stop, selector, topology or recovery rule is changed.

This capability remains H0-only until independent changed-closure review,
exact artifact/static qualification, fresh connected preparation and separately
returned attended F1 approval. No permanent boundary or recovery mechanism changes.

**P360 attended cached two-frame successor.** P359 is consumed and never
replayable. P360 retains its geometry, pitch, ABGR8888 CACHED allocation,
30HS mode, modules, noise/fill zero, privilege drop, one-way dispatch,
60-second parent deadline and attended physical Download rollback path.
Two distinct buffers are allocated and painted before the first unchanged
blocking ALLOW_MODESET commit. Frame one is the exact P359 RGB/grid/edge image.
After its successful return, one successful five-second nanosleep precedes
exactly one blocking atomic request with flags zero and only the selected
primary plane's FB_ID changed. Frame two rotates regions to green/red/blue
and adds a large white 2 on a black backing. Both buffers, framebuffer IDs and
the mode blob remain retained, without repaint, reuse, cleanup or retry.
The second buffer's DMA mapping may occur in the second commit, not allocation.
An allocation, first commit or delay failure prevents the second request;
a second request failure is terminal without fallback or replay.

Success requires operator observation of frame one followed by frame two,
with the expected regions, grid/border and numeral without corruption.
Host dispatch and successful ioctl return do not prove visible transition.
Every outcome requires physical Download, freshly bound exact Magisk rollback
and final rooted FYG8 health. Existing vendor mapping failure limitations,
USB/session stops, topology checks and recovery rules remain unchanged.
This capability remains H0-only until independent changed-closure review,
artifact/static qualification, fresh connected preparation and separately
returned attended F1 approval. No permanent boundary changes.

**P361 attended bounded repeated-frame successor.** P360 is consumed and never
replayable. P361 retains both unchanged prepainted CACHED ABGR8888 buffers,
geometry/pitch, 30HS mode, modules, noise/fill zero, privilege drop, one-way
dispatch, first blocking ALLOW_MODESET request and the existing 60-second parent
bound. After the first successful request, exactly ten sequential iterations
each require a successful one-second nanosleep and submit one blocking atomic
with flags zero and only the selected primary FB_ID. They alternate the second
and first retained FB, ending with the first. Each sleep or atomic failure
terminates the child without further requests, fallback, cleanup or retry.
Both user FB/GEM objects, unchanged pixel contents and mode blob remain held
until parent termination or physical Download. No repaint or buffer reuse for
new content occurs. Existing vendor mapping/domain/error limitations remain;
retaining objects does not claim mappings survive unrelated domain teardown.

Success requires operator-observed repeated alternation without corruption,
freeze or unexpected order and final first-frame hold. Host dispatch and ioctl
returns remain separate from visible evidence. Neither the pattern nor its
counter proves PID1 health, a heartbeat, repeated redraw or a general HUD.
Every outcome retains attended physical Download, fresh exact Magisk rollback
binding and final rooted FYG8 health. Existing USB/session stops and recovery
rules remain intact. H0-only until independent changed-closure review,
artifact/static qualification, fresh connected preparation and separately
returned attended F1 approval. No permanent boundary change.

**P363 attended native Download control.** P361 is consumed and never
replayable. This fresh capability retains its exact ten-swap renderer, twelve
display additions, primary-panel selection, privilege drop and mandatory exact
Magisk rollback. It adds only the five stock modules and fixed parameters in
`s22plus_fyg8_p363_return_spec.py`, loaded once in native PID1 before the display
child: nvmem_qcom-spmi-sdam, sec_reboot_cmd, sec_qc_rbcmd, qcom-dload-mode
(`download_mode=0`), then sec_qc_qcom_reboot_reason. Each regular root-owned 0400
ramdisk file is size/hash checked and inserted from the same O_NOFOLLOW FD.
There is no module unload or insertion retry. Before the final writer, both
SDAM NVMEM providers must resolve to their exact stock DT nodes; dynamic
`spmi_sdamN` numbers are not identities. A fixed read-only debugfs mount and
bounded fresh reads of `/sys/kernel/debug/sec_reboot_cmd` allow up to five
seconds for asynchronous command registration. The Reboot Notifier stage must
have priority 250, a default handler and the exact download command. The final
synchronous writer must bind the exact stock platform node. No raw NVMEM data,
kernel pointers or arbitrary debugfs control is exposed to the host.

These stock initialization effects are part of this attended experiment:
qcom-dload-mode first requests NODUMP and disable_sdi; Samsung writer probe
subsequently requests FULLDUMP, creating an explicit initialization window.
A clean reboot notifier later requests NODUMP. Writer registration also writes
the stock SEC_DEBUG_MODE reboot-reason value. Local source does not establish
firmware persistence semantics for disable_sdi. The exact stock writer has a
confirmed kfree(ERR_PTR) path if its reboot-time NVMEM read fails, and its
write/readback errors do not establish successful Download. No panic, watchdog,
EDL, dump command, RAM dump collection or alternate reboot path is authorized.
Physical Download and exact rollback remain the demonstrated recovery route.

A new authenticated same-descriptor protocol permits one fixed mode-1 Download
CONTROL at sequence 5. Native PID1 owns the receiver and Linux RESTART2
`download` syscall; the renderer receives no reboot capability or host command.
READY signs module readiness, zero through ten observed swap-submission records,
and whether the child exited before readiness. A running child requires all ten
records; an early child exit leaves control available within the original child
budget and reports its incomplete count. No panel-visibility claim follows from
these records. The absolute 60-second child/control deadline begins after
module preparation; it cannot bound a blocking module/reboot kernel operation.
Child timeout, preparation failure or control failure retains physical recovery.

The host seals an exclusive durable control intent before any CONTROL byte,
binding run, exact native endpoint/lane, nonce, mode, sequence and kernel boot
identity. Existing or partial intent forbids another display/control exchange.
An unreadable or invalid local intent/window preserves its raw bytes and
forecloses software-return proof; it does not block preauthorized physical
Download and exact rollback. No such local-record handling tolerates USB errors.
Native consumption precedes ACK and syscall. ACK is acceptance only; failed ACK
write performs no syscall, while the host treats uncertainty as consumed. Any
syscall return terminates control without retry or alternate command. BOOT-v2
wire identity is SHA256 of the kernel's canonical lowercase UUID36 ASCII; host
receipt identity is SHA256 of that wire digest. Per-session RNG remains separate.
Historical random boot tokens are not reclassified. Ordinary same-PID1 restart
is implemented for H0 checks only and is not a live mode of this candidate.

After intent, one fixed 30-second host observation window precedes the physical
Download prompt. Only an actual bounded timeout selects physical fallback;
existing USB departure, membership, identity and topology errors remain fatal
and retain same-journal preauthorized recovery. ACK, USB disappearance and
Download arrival are separate evidence. Exact Download within the window plus
accepted control and final exact rollback may qualify the machine control/
arrival result; physical intervention remains unobserved and software causal
attribution remains UNPROVED without the operator's separate observation.
Neither outcome activates unattended recovery or any standing native session.

This capability remains H0-only until changed-closure independent review,
fresh artifact/static qualification, connected preparation and separately
returned attended F1 approval. Its finite scope is one candidate and one
mandatory exact rollback; no permanent boundary changes.

**P364 attended preparation diagnostics.** P363 is consumed and never
replayable. This fresh candidate retains the P363 module bytes/order/parameters,
renderer bytes, one fixed Download CONTROL and mandatory exact Magisk rollback.
It adds fixed authenticated progress before renderer creation and before the
inherited terminal park: preparation entry/completion, each module file check,
its finit_module call and close, exact SDAM providers, read-only debugfs mount,
five-second registry wait, final writer binding, pipe/clock/clone and child
exit or signal. Clone return is child creation, not renderer exec success.

One fixed frame type 0x8b carries a stage ID, event, reserved zero byte, bounded
signed return code and HMAC. A separate monotonic diagnostic ordinal is bound
to the P364 run and authenticated session nonce; CONTROL remains sequence 5.
At most 48 fixed-size frames are permitted. There are no per-poll records,
paths, pointers, raw kernel data or arbitrary diagnostic payloads. Diagnostic
writes share one absolute 60-second action-relative deadline; the existing
registry and child bounds are unchanged and do not bound blocking kernel calls.

ENTER must be fully transmitted before its operation. Any diagnostic write
failure is sticky and stops later parent operations, allowing only resource
cleanup for already-started work. A child already created by clone may run until
that cleanup; a clone RETURN does not gate its exec. The original operation
error is retained and reported before terminal park when the same channel still
works and its diagnostic deadline has not expired. After that deadline no
terminal errno is inferred; a child outcome may remain unobserved. Diagnostic
transmission never retries an operation or starts another session. The progress stream ends at CONTROL consumption before ACK; its absence
after ACK is not evidence of syscall success. Early child exit retains the
original bounded parent CONTROL path and reports its signed exit/signal state.

Signed partial progress is rederived from immutable raw RX/TX on success and
failure. Last ENTER without RETURN means return unobserved, not proven hang.
Partial authentication, identity and full host request-write facts remain
separate from full candidate qualification, renderer visibility, control
acceptance and Download arrival. No incomplete preparation enables CONTROL.
The existing physical fallback, USB-error stops and same-journal rollback are
unchanged; no automatic recovery is claimed. New exact source/artifact/static
qualification, independent changed-closure review, connected preparation and
separately returned attended F1 approval remain required. This clause alone is
H0 and grants no device effect or standing diagnostic session.

**P365 attended ABI-correct return preparation.** This fresh successor retains
P364's fixed diagnostic grammar, module bytes/order/parameters, renderer bytes,
CONTROL and mandatory exact Magisk rollback. It corrects only the two native
open operands using a source-bound ARM64 declaration: directory O_DIRECTORY
040000 and module O_NOFOLLOW 0100000. Existing same-FD metadata/hash checks and
all preparation checks remain. Consumed P363/P364 sources and pins are unchanged.

P365 prepared and live-state records use the existing 64-KiB private JSON bound;
no other candidate, journal or general writer gains a larger allowance. Actual
success and late-failure producer/reader/writer fixtures qualify these records.
The prior physical fallback, diagnostic deadline limitation and no-replay rules
remain binding. Source/artifact/static qualification, independent changed-closure
review, connected preparation and separately returned attended F1 approval are
required. This clause alone is H0 and grants no device effect or standing session.

**P366 attended exact native departure observation.** P365 is consumed and is
never replayable. This successor retains P365's ARM64 flags, module bytes/order,
renderer, diagnostic protocol, fixed CONTROL and exact Magisk rollback. Before
CONTROL intent, the existing exact native tty/lane checks enclose capture of
that endpoint's direct USB sysfs mapping and immutable usbfs identity. Bounded
coordinate bytes and node observations remain private; the sealed departure
binding is included in the intent's lane record and revalidated by its reader.

After CONTROL dispatch, only that bound native usbfs node is observed until
positive absence before beginning unchanged strict Odin arrival enumeration.
Both observations share the original 30-second CONTROL window; no new deadline
or CONTROL attempt is created. Exact native departure is not Download proof.
Reused coordinates, changed immutable identity, non-ENOENT errors and unexpected
Odin inventory failures still stop. Missing/invalid local departure records
foreclose software-return proof while preserving the existing physical rollback
route. Raw terminal evidence prevents observation replay after partial publication.

This sequencing addresses the outgoing-node inventory race class only; P365's
original post-CONTROL inner failure remains unproved. Initial-inventory failures
now retain their bounded exception class and observation stage without permitting
a retry. The sequencing condition applies only to this native-return capability;
its review trigger is a changed endpoint lifetime, mapping, observer or return
protocol, and retirement requires reviewed evidence that the outgoing-node race
is absent from the replacement observation path. Fresh artifact/static checks,
independent boundary review, connected preparation and separately returned
attended F1 approval remain required. No unattended session is activated.

**P367 attended identity-only host-path qualification.** P366 is consumed and
never replayable. P367 retains its ARM64 operands, native module bytes/order,
renderer, fixed diagnostics, ten swap submissions, one Download CONTROL and
mandatory exact Magisk rollback. Only run/namespace identity and its fresh
source/artifact binding change. It uses the reviewed acquisition-local Download
arrival receipt, resumed raw-capture numbering and target-scoped final health
below. No missing P366 record or terminal transition is synthesized.

P367 retains the reviewed 64-KiB preparation/live-state allowance, the same
bounded native departure/CONTROL window, strict pre-transfer selection,
physical fallback and original kernel-call recovery limitations. Fresh
artifact/static/integration qualification and independent review are H0;
connected preparation and separately returned attended F1 approval remain
required. This clause creates no connected action or unattended session.

**P368 attended display-child early termination.** P367 remains consumed and
never replayable. This fresh successor keeps its native PID1, return modules,
ARM64 operands, preparation, diagnostic protocol, one Download CONTROL and
mandatory exact Magisk rollback. The fixed renderer calls `_exit(7)` immediately
after flushing its third swap-submission record. It adds no host-selectable
fault mode, command, retry or privileged operation.

P368 qualification requires authenticated preparation/clone completion, signed
stage-43 CHILD_EXIT code 7 and READY child-exited=true with exactly three
submitted swaps, followed by accepted CONTROL and the existing exact Download
arrival, rollback and final health. Live and retained qualification enforce the
same witness. A different or missing fault witness remains NO_PROOF; it does
not prevent the existing bounded CONTROL or preapproved recovery. The existing
parent read/reap race can freeze fewer than three records; preserve that
outcome without weakening the criterion or replaying the candidate.

This validates only the deliberately exited display child if the complete live
run passes. Pixel visibility, driver/kernel stalls, PID1 failure and unattended
recovery remain unproved. It retains the 64-KiB records, original deadlines,
physical fallback and kernel-call limitations. Independent changed-closure
review, fresh build/static qualification, connected preparation and separately
returned attended F1 approval are required. This clause grants no device effect.

**P369 attended userspace-wait return.** P368 remains consumed and never
replayable. The fresh renderer flushes a fixed run-bound WAIT_ENTERED marker
after its third successful submission, then repeats its existing one-second
nanosleep without further rendering. Return modules, privilege drop, one
Download CONTROL, exact Magisk rollback and physical recovery stay unchanged.

PID1 sends control READY immediately after preparation and clone. READY/ACK
retain a frozen zero-submission/no-observed-exit snapshot; they no longer wait
for display completion. Bounded child-output parsing continues independently.
The host waits a fixed ten seconds after READY, then seals and sends the one
CONTROL regardless of display progress. The existing sixty-second outer
budget is unchanged; elapsed host time does not renew that budget. Auth,
transport, preparation or diagnostic-write errors retain the original stops.

After authenticating and consuming CONTROL, PID1 performs one exact-child
wait4(WNOHANG) sample and signs stage 44/event 5 before ACK. Its bounded bitfield
reports observed submission count, exact ordered wait marker, at least two
monotonic seconds since observing that marker, and a fresh unreaped-child
sample. Missing or negative facts still allow ACK/Download but cannot qualify
P369. Wait4/clock errors stop without syscall retry or an alternate reboot.
Duplicate/out-of-order markers cannot qualify. The fixed diagnostic limit is
49 frames, covering preparation, child status, checkpoint and terminal paths.

Both live and retained qualification require exactly three submissions, the
exact marker, its two-second minimum age, an unreaped-child sample and no
signed child exit, then accepted CONTROL and existing exact bounded Download
arrival, rollback and final health. An absent marker or early control remains
NO_PROOF, not a reason to suppress recovery. This proves the fixed wait witness
and one unreaped-child sample, not continuous liveness, visible pixels,
blocked-driver/kernel recovery or PID1 failure recovery. Source-bound H0 tests,
independent review, fresh qualification/preparation and returned attended F1
approval remain required. No unattended capability or device effect is granted.

**P370 attended planned host handoff.** P369 remains consumed and never
replayable. The new bounded unit retains its fixed display-child userspace
wait, but deliberately closes/reopens the exact host tty once before CONTROL.
This is a predeclared authenticated transition, not continuation after an
unexplained transport error or host crash. Attended physical Download recovery,
one candidate, one CONTROL, exact Magisk rollback and final health remain
required; no unattended or generic reconnect capability is activated.

After READY and the fixed ten-second observation, host DETACH sequence 5 is
authenticated under the first nonce. PID1 consumes its sole handoff allowance
before DETACH_ACK, retains the same child and control state, and pauses tty
reads/diagnostic writes for two seconds. Child draining/reaping continues and
any child status is deferred until reauthentication. Neither this pause nor
host reopening resets the original sixty-second deadline. Device tty ownership
is unchanged; EOF, EIO, ENODEV, EPIPE, authentication and deadline errors stop
without retry, child relaunch, a second handoff or an alternate reboot.

Only after complete authenticated DETACH_ACK, the guarded host owner clears
TIOCEXCL once, closes once, polls the same exact endpoint during a minimum
200-ms closed interval, opens once, reapplies TIOCEXCL and revalidates identity
and tty setup. Any failure ends the exchange; uncertain close/open is never
retried. Immutable private handoff intent and completed-reopen receipts bind
the prepared run, endpoint, source and monotonic interval. A retained completed
reopen reports count 1 even if subsequent authentication fails; an intent
without completed-reopen evidence reports an unknown count, never a claimed
zero. Both successful and failed observation receipts validate these records.

Resume OPEN 6 and its challenge are authenticated by the first nonce. The
challenge binds a fresh random nonce, the same kernel boot identity and consumed
handoff/retained-child/unconsumed-CONTROL state. Resume AUTH/ACK 7 uses the fresh
nonce, then the existing one-shot CONTROL is sequence 8. Retained raw evidence
is parsed as two authenticated legs with distinct nonces and exact byte ranges;
it never claims one continuous host descriptor. The original fixed wait
checkpoint is still required, as are exact bounded Download arrival, rollback
and final health. Missing wait facts remain NO_PROOF without suppressing CONTROL.

H0 must exercise the actual descriptor owner, two-leg producer/consumer, failure
cleanup and negative receipt validation before qualification. Independent
source-bound review, fresh build/static preparation, exact connected D0 and
separately returned attended F1 approval are required. This clause grants no
device effect, recovery after arbitrary disconnection, continuous child liveness,
visible pixels, kernel/PID1-stall recovery or client-process restart tolerance.

**P371 attended fixed STATUS observations.** P370 remains consumed and never
replayable. The new unit retains its one planned handoff, original child and
sixty-second budget. After resumed authentication it supports exactly two
fixed STATUS requests, sequences 8 and 9, signed under the resumed nonce.
Each ordinal is consumed before its response. No caller-selected command,
path, PID, write, child restart, deadline renewal or new handoff is permitted.

A response contains exactly eight signed data bytes: version, ordinal,
submission count, existing wait/child-state flags and a 32-bit monotonic
elapsed time since the first STATUS sample. Sampling uses the existing exact
child wait4(WNOHANG) and clock wrappers, retaining any observed reap and child
status diagnostic. It never consumes CONTROL or emits its terminal checkpoint.
The first elapsed value is zero; the second is bounded by the original budget.

The normal host asks STATUS once, waits two seconds and asks once more. Both
live and retained qualification require the expected fixed wait facts in both
responses and at least two seconds of signed native elapsed time, then the
existing final wait checkpoint, CONTROL acceptance, exact bounded Download,
rollback and final health. Host elapsed time alone is not interval proof.
Authenticated negative facts or an early second sample remain NO_PROOF;
they do not suppress CONTROL. The two observations do not prove continuous
liveness, pixels, arbitrary disconnection or kernel/PID1-stall recovery.

CONTROL sequence 10 is independently accepted at complete-frame boundaries
after reauthentication, before either STATUS, between them or after both.
Duplicate/out-of-order STATUS, bad authentication, syscall/clock/transport and
partial-response failures retain the existing terminal stops without replay.
The two authenticated legs, one reopening and six counted commands have exact
raw ranges. Partial STATUS facts are also rederived from raw bytes on failed
qualification; there is no new per-query intent or later command lease.

H0 tests must exercise the actual producer/consumer, independent CONTROL,
negative timing/child facts, duplicate/reordered requests and response failure.
Independent source-bound review, fresh A/B/static/connected preparation and
separately returned attended F1 approval remain required. Physical Download
recovery and the exact single rollback are unchanged; this clause grants no
device effect or unattended authority.

**P375 attended root console.** P372/P373/P374 and their finite grant remain
closed and never replayable. P375 is a fresh boot-only candidate with one
authenticated CDC ACM transport owned by native PID1. After five fixed
qualification commands prove numeric UID/GID 0, real `/proc`/`sys`/`dev`,
same-boot RAM persistence, separate binary stdout/stderr, nonzero exit,
process-group cancellation and post-cancel admission, the same transport may
run one pre-effect sealed operator plan of at most 64 BusyBox `sh -c` commands.
Each plan row binds exact command bytes, an absolute cwd and a 1–300,000 ms
timeout. There is no PTY, interactive stdin, environment API, reconnect,
listener reentry, session renewal or command replay.

The parent creates `/s22-root-work` once as a 64 MiB/4,096-inode tmpfs and
starts every command as a fresh numeric-root child in the real native mount
view. Files may persist for that candidate boot; shell variables and cwd do
not. This workspace is not containment. The command and cwd share the bounded
wire payload; stdout and stderr share a 1 MiB command budget. One command may
be active. At most 2,048 output frames are emitted per command, and the complete
P375 observer stream has an 80 MiB raw bound. STATUS, authenticated CANCEL and CONTROL remain available while
the parent drains output and performs nonblocking TERM/KILL/reap cleanup.
Cancellation covers the owned process group; escaped descendants and
uninterruptible tasks remain unproved. Unresolved cleanup blocks another EXEC
but does not suppress CONTROL.

Before each optional EXEC, the host reserves its full requested timeout, ten
seconds for cleanup/return, the maximum command wire bytes and the CONTROL
reply. Insufficient remaining session or raw capacity stops before that EXEC
and records the entire unexecuted suffix. A pre-spawn failure may return an
authenticated terminal without ACK; a complete known negative fixed or plan
outcome stops further work when required and still proceeds to the single
CONTROL. Unexecuted or unresolved plan rows keep the result `NO_PROOF` while
preserving their individual disposition and separate rollback health.

The optional plan is sealed into the prepared run before Download request or
candidate transfer. Each exact command receives a durable private intent before
its first byte is sent and one terminal result; a host cut or uncertain delivery
forbids retransmission. The original ten-minute native deadline covers fixed
qualification, the optional plan and terminal CONTROL. CONTROL ACK proves
acceptance only; after it fully flushes, PID1 requests Download at most once and
parks. Auth failure, malformed framing, transport loss, deadline expiry or
uncertain cleanup never reopens the console or creates another attempt.

Root execution does not relax the permanent partition, persistent-mutation,
device-isolation, evidence or recovery boundaries. Commands remain limited by
the operator-authorized experiment even though there is no command allowlist or
per-command approval ceremony. P375 still requires independent changed-closure
review, exact A/B artifact/static qualification, fresh connected preparation,
an exact rollback, physical attendance and a fresh finite live grant. Console
qualification, each command outcome, CONTROL acceptance, Download arrival,
rollback and final rooted Android health remain separate evidence. This clause
grants no device effect, unattended use, hostile-root isolation, kernel/PID1
stall recovery or standing shell authority.

**Target-scoped post-rollback final health.** Native-return prepared source
closures that bind `final_target_health` use the versioned
`s22plus_target_scoped_final_health_v1` result only after the journal records
completed exact rollback, its attempt checkpoint and validated matching AP
transfer result. This specializes final observation only. All preflight,
Download acquisition and pre-transfer global uniqueness checks remain unchanged.
No candidate/CONTROL/rollback replay or new recovery route follows from it.

The final observer revalidates the prepared Type-C source/companion mapping,
exact S22+ ADB serial and topology, Android boot identity and completion, root,
and original boot/supporting partition hashes. Complete raw Download censuses
before and after EOF collection must show no Download on either bound lane.
A separate-path Download endpoint is retained as foreign evidence and does not
block final health. Incomplete census, changed target identity/controller/path,
a bound-lane Download, changed boot or failed health remains blocking. A
recovery-only rebind cannot silently widen these final target lanes or restore
lost experimental continuity; a changed final mapping needs its own reviewed
binding. No foreign device is queried, selected or disconnected by this path.

The legacy `odin_endpoint_absent` field continues to mean global absence and
is false when either retained census has foreign Download endpoints. The new
`target_odin_endpoint_absent` field and typed `target_download_absence` evidence
state target absence separately, with distinct ordered before/after raw
receipts. Newly bound closures require that scope and reject downgrade to a
legacy result. Historical closures keep their old semantics and consumed
records are not repinned, regenerated or upgraded. Scope review is triggered
by changes to target mapping, USB mode, recovery or final-evidence semantics.
This H0 implementation/review grants no new connected run or device effect.

If a P327, P328, P329, P330, P331, P332, P333, P334, P335, P336, P337, P338, P339, P340, P341, P342, P343, P344, P345, P346, P347, P348, P349, P350, P351, P352, P353, P354, P355, P356, P357, P358, P359, P360, P361, P363, P364, P365, P366, P367, P368, P369, P370, P371, or P375 candidate transfer occurs, the same
reporting unit that confirms `CAMPAIGN_CLOSED` must append exactly one matching
`s22plus-fyg8-p327`, `s22plus-fyg8-p328`, `s22plus-fyg8-p329`,
`s22plus-fyg8-p330`, `s22plus-fyg8-p331`, `s22plus-fyg8-p332`,
`s22plus-fyg8-p333`, `s22plus-fyg8-p334`, `s22plus-fyg8-p335`, `s22plus-fyg8-p336`, `s22plus-fyg8-p337`, `s22plus-fyg8-p338`, `s22plus-fyg8-p339`, `s22plus-fyg8-p340`, `s22plus-fyg8-p341`, `s22plus-fyg8-p342`, `s22plus-fyg8-p343`, `s22plus-fyg8-p344`, `s22plus-fyg8-p345`, `s22plus-fyg8-p346`, `s22plus-fyg8-p347`, `s22plus-fyg8-p348`, `s22plus-fyg8-p349`, `s22plus-fyg8-p350`, `s22plus-fyg8-p351`, `s22plus-fyg8-p352`, `s22plus-fyg8-p353`, `s22plus-fyg8-p354`, `s22plus-fyg8-p355`, `s22plus-fyg8-p356`, `s22plus-fyg8-p357`, `s22plus-fyg8-p358`, `s22plus-fyg8-p359`, `s22plus-fyg8-p360`, `s22plus-fyg8-p361`, `s22plus-fyg8-p363`, `s22plus-fyg8-p364`, `s22plus-fyg8-p365`, `s22plus-fyg8-p366`, `s22plus-fyg8-p367`, `s22plus-fyg8-p368`, `s22plus-fyg8-p369`, `s22plus-fyg8-p370`, `s22plus-fyg8-p371`, or `s22plus-fyg8-p375` F1 closure row derived from that
run's retained journal and result. This is post-terminal
bookkeeping, not a pre-execution gate; no F1 row is written before the effect.

Process-v2 evidence must retain the exact endpoint identity, topology, host
controller/device path, and immutable raw-snapshot receipt at approved Download
start and candidate-observer closure. Before rollback transfer it must retain a
fresh exact Download/rollback binding with the same fields. A normal unchanged
path is `rollback_bound_exact`: it is a fresh revalidation of the original
predeclared rollback authority and does not require a new independent recovery
review. A missing, truncated, or unreadable snapshot is an observer failure,
not proof of path continuity.

Classification is phase-specific. A non-exact Download-start binding is a
pre-session stop and has no consumed-run proof class. Candidate-end drift is
`NO_PROOF_EXPERIMENT_PRECONDITION`, but an exact, complete same-path observer
window with no host endpoint remains eligible for the experiment's declared
host-silent device-result classification. Rollback-endpoint drift or absence
parks recovery and never changes an already retained experiment result.

For a P3.18 timing successor, “no host event” is not a default value. It is
admissible only when an exact DWC3 event latch was registered, its write-once
gate was read back before the sole UDC bind, bit 7 proves that no qualifying
host event linearized before that gate transition, the retained gate-write
timestamp is no later than the diagnostic pre sample on the same monotonic
clock, and the complete candidate-end host receipt has no endpoint. The
module-enforced `latch_install <= gate_write` order remains a structural
consistency check and diagnostic value; it is not causal evidence. An
endpoint-present receipt combined with the no-event mask `0xef` is an observer
contradiction. An incomplete or unavailable host receipt is an observer
failure and can never support a no-event claim. A latched host event under
mask `0xff` combined with a complete no-endpoint receipt is the distinct
`DEVICE_RESULT_DWC3_HOST_EVENT_NO_ENDPOINT`, not a host-silent result. A
missing install, gate-write, or pre-gate-absence bit means “host event not
observable,” never “no host event,” and cannot support a MUX ordering claim.
Legacy masks `0x6f` and `0x7f` therefore have no causal authority. Envelope-v4
`TIME_MASK=0xff` allocates all eight validity bits; another witness needs a new byte or reviewed Envelope-v5, never reinterpretation.

The P3.18 `gate_write` sample is a module-owned, write-once pre-UDC gate
timestamp from the same `ktime_get_ns()` clock as latch installation. It is
not gadget exposure or configfs bind time. The latch and gate transition share
one atomic state so a qualifying event cannot race the transition and leave a
false zero count. A qualified runtime must read back that exact gate marker
and only then perform its sole configfs UDC bind; the existing
gadget-evaluability witness must prove that bind completed. Until the producer,
pre-gate count, readback-before-bind order, and sole-bind property are
source-bound together, the gate sample and every derived no-event claim are
unavailable.

A drifted topology does not authorize rollback against the new path. Mandatory
rollback remains required, but the run parks without new device effects until
a bounded, independently reviewed recovery-only path establishes
`recovery_rebound_exact` for one exact current rollback endpoint under a new
immutable recovery binding ID. Only then may the predeclared exact rollback
resume from durable journal state. The new binding may name a different
physical path; it is recovery authority only and does not retroactively
validate candidate attribution. `rollback_bound_exact` and
`recovery_rebound_exact` are distinct authority states; the latter cannot be
inferred from an ordinary fresh rollback revalidation. Candidate replay
remains forbidden.

- Use Odin with ordinary regular `.tar.md5` paths. Each candidate and rollback
  AP must contain exactly one regular `boot.img.lz4` and no forbidden member.
- Process-v2 requires a new immutable manifest, exact D0, one fresh
  candidate/rollback binding, and the fresh exact approval required after
  Fast-Loop retirement. No retired trial clause waives per-candidate approval.
- One candidate intent covers only that attempt and its exact rollback.
  Never replay it. Once candidate execution begins, rollback does not wait,
  except in the expressly common-incorporated deferred-physical baseline mode.
- Journal before invoking Odin and after every state transition. Recover only
  from durable journal state.
- A host rejection or local parser failure that is positively proven to occur
  before Odin begins or reports a device session is a pre-session H0 failure,
  not a candidate attempt. Apply the bounded Rule-7 rule above. Any repaired
  execution-critical closure requires a new exact legacy-runner binding before
  live use. Tool creation alone is not proof that a device session started.
- Once Odin identifies or contacts the device, Download handoff starts, or any
  device command is sent, an unexplained failure is an immediate stop. Only the
  predeclared exact rollback path may continue; the candidate may not.
- Candidate boot or Odin success alone is not PASS. PASS requires the intended
  bounded observation, exact rollback, and verified healthy stock terminal
  state.

## Evidence

Routine D0/D1 evidence is proportional; F1 retains a structured result, journal,
private raw logs, exact transfers/no-replay, rollback, canonical order, and health:
`live_session_start -> candidate_flash_start -> candidate_flash_done -> candidate_boot_ready -> rollback_flash_start -> rollback_flash_done -> rollback_boot_ready -> live_session_end`.


**Raw-first observer preservation.** Every S22+ D0/F1 device-observation
subprocess output or endpoint byte stream used by a parser or classifier is bounded, no-clobber, mode-0400 and
file/directory-fsynced before parsing; parsers accept only its immutable handle, and an active-closure source audit rejects bypasses. The permanent
`S22PLUS_D0_F1_RAW_FIRST_OBSERVER_PRESERVATION` boundary blocks the P3.03/P3.19
`WRITE_AFTER_PARSE_DEVICE_EVIDENCE_LOSS` hazard, has no expiry, and requires review when acquisition, handle ABI, parser signature, or active observer reachability changes. Normal boot remains operator observation, not formal proof.

## Review and Change Control

- Changes to this binding contract require one independent safety review.
- Review must check that boot-only, rollback availability, no replay, target
  isolation, post-session immediate stop, and private-evidence rules remain
  intact.
- Re-review execution machinery only when its execution-critical closure or
  hazard class changes. A new candidate with unchanged machinery needs fresh
  qualification and any legacy runner binding, not a new policy ladder.
- This target contract may be made more precise without copying current
  campaign state into it. Put changing frontier and authority state in
  `GOAL.md`.

## One calibrated read-only native_data backup

The [attended RAM backup profile](../S22PLUS_MAINLINE_RAM_BACKUP_V1.md) is
review-gated for its exact new BOOT candidate and predecessor. The returned
single-task approval and current readiness precede Android departure and candidate execution.

The passive run is consumed and closed healthy. Only the independently
reviewed routed successor in that policy may start a new task, with its own
attended approval and the passive closure as its exact predecessor.

The routed operation is consumed and closed healthy. The RAM sample progress
successor in the same policy is the only eligible new backup task. It uses
that routed closure and a fresh separate attended approval.

The RAM sample progress run is consumed and closed healthy. Only the exact
UFS preparation successor in the incorporated backup policy is eligible for
a new task, under its fresh one-operation attended approval.

## Prospective installed-root file backup

Only the separately reviewed and exact-bound candidate in the [installed Debian file backup clause](../DEVICE_ACTION_CONTRACT_DETAILS.md#s22-one-installed-debian-file-backup-over-usb) is eligible after the named healthy closure, within its one-operation attended limits. No physical candidate is currently activated by this clause.

The original file export closed healthy before a read permit. Only the one calibration-instrumented successor in the [incorporated file backup clause](../DEVICE_ACTION_CONTRACT_DETAILS.md#s22-one-installed-debian-file-backup-over-usb) may next be qualified and separately approved.

The calibrated file backup is consumed. Its verified PC restore and healthy
original Android closure may serve the single M4 service-file successor
under the [incorporated common scope](../DEVICE_ACTION_CONTRACT_DETAILS.md#s22-m4-one-service-file-across-two-boots).
That successor requires separate activation and a fresh exact attended grant.

The M4 two-boot operation is consumed. Its authenticated first-boot release
and healthy original Android closure may be used by the [cold readback
successor](../DEVICE_ACTION_CONTRACT_DETAILS.md#s22-cold-readback-of-the-m4-service-file)
after separate activation and an exact attended grant.

The cold M4 readback is consumed and closed healthy before media admission.
The [local service and direct LAN readback](../DEVICE_ACTION_CONTRACT_DETAILS.md#s22-local-service-and-direct-lan-readback)
may qualify the single successor with local read-only startup and authenticated
LAN reporting under a new exact attended grant.

The [shared supplicant reply directory successor](../DEVICE_ACTION_CONTRACT_DETAILS.md#s22-local-lan-readback-with-a-shared-supplicant-reply-directory)
may qualify once after that local LAN owner closed healthy. Its separate exact
attended grant retains the same read-only service, one LAN exchange and
original-owner return.

The shared-supplicant LAN readback is consumed and closed healthy. One distinct lighttpd candidate may qualify under the [installed lighttpd scope](../DEVICE_ACTION_CONTRACT_DETAILS.md#s22-installed-lighttpd-from-official-debian-https). Activation requires its separately reviewed carrier and owner and fresh exact attended approval.

The consumed first official HTTPS APT trial closed healthy before package write admission. One fresh BOOT with the early RAM interpreter link may qualify under the [RAM station interpreter successor](../DEVICE_ACTION_CONTRACT_DETAILS.md#ram-station-interpreter-successor). Require its separately reviewed owner and fresh exact attended approval.

The first RAM-interpreter APT successor closed healthy before write admission. One separately reviewed [read-only APT progress diagnosis](../DEVICE_ACTION_CONTRACT_DETAILS.md#read-only-apt-progress-diagnosis) may qualify with its own exact candidate, original recovery owner and fresh attended grant.

The read-only APT stage diagnostic closed healthy after the zero-write release. One [staged official APT installation](../DEVICE_ACTION_CONTRACT_DETAILS.md#staged-official-apt-installation) may qualify with a separately reviewed BOOT, owner and fresh exact attended grant.

The staged installation closed healthy before write admission. One separately reviewed [eighth-stage APT failure successor](../DEVICE_ACTION_CONTRACT_DETAILS.md#terminal-failure-in-the-eighth-apt-stage) may qualify with its own BOOT, owner and fresh exact attended approval.

The stage-eight installation owner closed healthy after accepting the write permit. The [mountless Android inspection](../DEVICE_ACTION_CONTRACT_DETAILS.md#mountless-android-inspection-after-the-apt-write-permit) may run once through the reviewed standalone `s22plus_apt_cold_inspection_v1.py` owner with a separately returned exact attended statement. It requires a same-boot rooted health bracket and neither boots Debian nor opens a disk writer.

Following the consumed APT installation and successful stock inspection, one separately reviewed [read-only installed lighttpd service boot](../DEVICE_ACTION_CONTRACT_DETAILS.md#read-only-installed-lighttpd-service-boot) may qualify with its own exact BOOT, fresh attended approval and original-A return.

The [four read-only progress reports on the installed service boot](../DEVICE_ACTION_CONTRACT_DETAILS.md#four-read-only-progress-reports-on-the-installed-service-boot) apply only to its fresh attended successor following healthy closure of the first cold service trial.

The [terminal tree-verification result on the read-only service boot](../DEVICE_ACTION_CONTRACT_DETAILS.md#terminal-tree-verification-result-on-the-read-only-service-boot) applies to its exact successor and separate one-operation attended grant.

The [mountless retrieval of the installed boot dependency file](../DEVICE_ACTION_CONTRACT_DETAILS.md#mountless-retrieval-of-the-installed-boot-dependency-file) binds its own standalone `s22plus_depend_boot_inspection_v1.py` owner and separate one-operation attended statement.

The [cold service boot with the observed dependency file](../DEVICE_ACTION_CONTRACT_DETAILS.md#cold-service-boot-with-the-observed-dependency-file) applies only to its exact successor under a fresh attended grant.

The [mountless paired start and stop dependency readback](../DEVICE_ACTION_CONTRACT_DETAILS.md#mountless-paired-start-and-stop-dependency-readback) uses standalone owner `s22plus_depend_pair_inspection_v1.py` and its own exact one-operation attended approval.

The [cold service boot with the observed start and stop dependency files](../DEVICE_ACTION_CONTRACT_DETAILS.md#cold-service-boot-with-the-observed-start-and-stop-dependency-files) applies only to the exact successor under its own attended grant.

The [local installed service startup across one ordinary reboot](../DEVICE_ACTION_CONTRACT_DETAILS.md#local-installed-service-startup-across-one-ordinary-reboot) applies only to the exact read-only two-boot successor under separate attended approval.

The [PC USB three-minute installed service and battery observation](../DEVICE_ACTION_CONTRACT_DETAILS.md#pc-usb-three-minute-installed-service-and-battery-observation) applies only to its exact single-boot successor and fresh attended grant.

The [ten-minute installed service and battery observation on PC USB](../DEVICE_ACTION_CONTRACT_DETAILS.md#ten-minute-installed-service-and-battery-observation-on-pc-usb) uses one separately enrolled candidate and one fresh attended grant.

The [thirty-minute installed service and battery observation on PC USB](../DEVICE_ACTION_CONTRACT_DETAILS.md#thirty-minute-installed-service-and-battery-observation-on-pc-usb) uses one separately enrolled successor with its own finite attended grant.

The [one-hour installed service and battery observation on PC USB](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-hour-installed-service-and-battery-observation-on-pc-usb) requires its own exact candidate and finite attended grant.

The [short attended safety-sample loss rehearsal](../DEVICE_ACTION_CONTRACT_DETAILS.md#short-attended-safety-sample-loss-rehearsal) requires its own exact candidate, review and finite attended grant. It does not activate unattended F1.

The [short attended DISPCC supply observation](../DEVICE_ACTION_CONTRACT_DETAILS.md#short-attended-dispcc-supply-observation) requires its own exact image, independent review and single attended grant. It carries no panel control.

The [short attended DSI0 panel-off trial](../DEVICE_ACTION_CONTRACT_DETAILS.md#short-attended-dsi0-panel-off-trial) requires its own exact image, independent review and single attended grant. It activates no overnight or unattended authority.
