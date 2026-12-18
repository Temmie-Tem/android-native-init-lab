# S22+ resident history, December 18, 2026

Historical evidence only. No activation, transfer of authority or replay.
Each excerpt is verbatim from `0f6d55d1998ff654f98a8e51ce909ee572330366`. Paths, links and
line references inside the fences use the original source context.

## T 2159–2567

`docs/operations/targets/S22PLUS_FYG8_TARGET_CONTRACT.md` at lines 2159–2567, source SHA-256 `d2c5c3591ed3106baa5e8449870b3712405b0c39d238ff6837604a2c0e1faa3d`

````markdown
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

````
