# S22+ experiment base v1 on installed Debian

Status: **DRAFT — NOT ADOPTED.** This text activates nothing. It becomes a
`REVIEW_GATED_CAPABILITY` only after the common details, the target contract
and the server goal adopt it, the pin cascade is regenerated and an independent
review binds one exact qualified AP. No AP, review binding, approval or grant
exists for it yet.

After the installed-network predecessor closes healthy, the
[attended server goal](S22PLUS_MAINLINE_SERVER_GOAL_V1.md) may admit one
attended, 1,800-second FYG8 Android-origin boot-only operation on the reviewed
base-v1 AP. It uses the original FYG8 Android A
`d2373bf88dda342709440dc3db468f11d80a4593856768a4d8ae402bef215a56`.

## Composition

The candidate keeps the installed-network predecessor unchanged except for
three deltas:

1. **Shared PMIC b rails.** The exact station Image
   (`14f7d7588bcd…`) and station boot DTB (`2c9f4152421d…`) are unchanged.
   The late UFS overlay points the UFS PHY `vdda-pll-supply` at the station
   DT's existing `regulators-0/ldo6` (L6B) and keeps the existing L5B. It adds
   one late `qcom,pm8350-rpmh-regulators` bank, PMIC `b`, that holds only the
   rails missing from the station DT: L7B (2.504 V) and L9B (1.2 V), each with
   minimum equal to maximum. The late bank's `vdd-l6-l9-l10-supply` is the
   station DT's existing `regulators-0/smps12` (S12B). L7B has no Linux parent,
   so no vote reaches the shared BOB rail. No RPMh resource (any PMIC
   regulator, BCM, clock or power domain) has a second provider after the
   overlay is applied. The earlier route profile's four-rail late bank keeps
   its historical meaning for its own candidates.
2. **Final gate sample.** After both SSH attempts have resolved, the RAM
   observer reads one new read-only module parameter,
   `g0q_ml030.handoff_final_gate`. It carries the unchanged 25-word gate
   snapshot and a separate `scsi_write_ok` counter of admitted write-class
   SCSI commands, which is zero by construction in this read-only build. The
   parameter does not inherit the partition receipt's early-refusal rule. The
   observer signs the sample, or the read errno and no words, on the original
   authenticated USB control stream before the return request. The counters
   cover SCSI commands and device-management (query) requests at the gate's
   two submission points. Task-management requests and UIC DME commands are
   outside these counters. After the sample, the unchanged deny-by-default
   gate allowlist and the qualified shutdown path are the coverage
   argument. Nothing is measured after the sample.
3. **One USB NCM SSH attempt.** After root and station processing, the same
   RAM caller starts one listener bound to `usb0`, its NCM address and the
   verified peer of the original control stream, independent of Wi-Fi module
   load or station success. The existing LAN listener starts only after
   station success. Each listener admits one connection from its fixed peer.
   It closes wrong-peer connections within the existing 505-second listener
   bound and hands one connection to the installed inetd-mode sshd. That
   sshd uses the same pinned host key, public-key-only authentication and
   fixed unprivileged challenge. Each interface has its own readiness errno,
   host disposition and child raw wait status.

`native_data` stays mounted read-only once. `maxcpus=1` and the strict
one-CPU decoders are unchanged. No new guest-enforced cutoff applies to an
unchanged stage. The USB attempt uses the existing 505-second listener bound
and the existing 540-second exchange deadline.

## Exchange

Following the unchanged module and post-PID-1 reports, the guest sends one
200-byte signed readiness record (`G0QRDY01`). The host makes at most one SSH
attempt per listening interface, sharing one absolute deadline. It seals both
dispositions and sends one authenticated 144-byte finish frame (`G0QFIN01`)
bound to the readiness hash and the two receipt digests. The guest validates
the finish. Each listener whose slot is not verified (disposition 0 or 1) is
sent SIGTERM, then SIGKILL after a short fixed bound, so an unreached listener
does not wait for its 505-second expiry; verified listeners are reaped
unchanged. The final record carries each child's raw wait status, decoded
strictly: an exit has only bits 8–15 set, and a signal is 1–64 in bits 0–6
with the core flag only beside a signal. Any other value is invalid. A slot
without a listener carries 0, or the well-formed status of a listener that
failed after fork. An unverified slot may carry any well-formed status. A
verified slot closes cleanly only when its child exited with code 0 or 255:
the inetd sshd ends a client-closed session through `cleanup_exit(255)`, so
the exit code carries no success information beyond the host-verified
receipt. A signal or any other code is a protocol error. It then takes the gate sample
and sends a signed 324-byte final record (`G0QGAT01`). The return digest
chains the readiness, finish and final records after the predecessor digest.
A missing, late or invalid frame leaves return to the original 555-second
fallback.

## Outcome

A full pass requires a write-free final sample after both SSH sessions, Wi-Fi
station success, one authenticated SSH proof on each interface, a verified
early digest-bound return, original-A restoration and fresh rooted Android
health. Positive admitted writes fail the experiment. Missing or malformed
counters give `NO_PROOF`. The 555-second fallback, continuous attendance,
the fresh exact grant and final Android health apply unchanged. No effect,
intent or transfer replays.
