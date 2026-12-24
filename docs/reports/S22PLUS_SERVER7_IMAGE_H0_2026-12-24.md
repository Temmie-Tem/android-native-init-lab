# S22+ server7-30 · g0q FYG8 · 24 December 2026

## 1 · One attended service

**Withdrawn.** AP `177bea29…` is quarantined outside outputs. Never run it.
[Replacement](../../workspace/public/src/platform/base_v2/home_server/seal.py) sealed against run 29 at
`workspace/private/outputs/server7-30/`. Awaiting second review.

[Revision 175](../operations/S22PLUS_LEAN_CONTRACT.md) requires independent
review of the changes, an attended BOOT grant and separate storage approval.
Preparation stayed on the host.

**After review**, import once from this worktree root.

```sh
python3 ../android-native-init-lab/workspace/private/tools/lean/import_delivery.py \
  workspace/private/outputs/server7-30 server7-30 60
```

1. Verify the full AP digest below. After approval use the imported task with
   the attended lean runner. Start at 60% or above. Stay connected, awake
   and able to enter Download until restored BOOT and healthy Android.
2. From [home_server](../../workspace/public/src/platform/base_v2/home_server/client.py)
   run `./s22 show` for the address, host fingerprint and disk state.
   `./s22 watch` is optional observation and export. RAM sets its own clock.
3. When C is up, in Termux use `ssh -p 2222 lab@HOST` with the
   existing operator key. Check the fingerprint. Allow first-boot sudo
   installation to finish. Try `sudo apt update`, `sudo apt install tree`
   and `tree --version`. Use `sudo systemctl` on the minimal system.
4. On the PC use `./s22 status`, `./s22 rescue` (station key only, port
   2223) or `./s22 stop`. Expect Download 30 minutes after promotion,
   plus startup and recovery.

**Separate approval.** “I approve one attended server7-30 run of AP SHA-256
f1091e0006e67a95ba7aab7326fe72f8ac00bbfc7b58bf9d8593a1e9645f2b26
on my S22+ FYG8, allowing only gated ext4 writes on verified LU0 entry 41
native_data to stage and publish one fresh Debian C generation or resume
the committed one, persist home files and operator keys, run services, sudo
and apt, and write the selector, metadata and journal including necessary
replay and bounded dpkg configuration, up to 2,097,152 blocks of 4 KiB and
16,384 flushes within 1,800 seconds, with no guest changes to A, B or
Android partitions, no abandoned tree cleanup, reset test or retry.”

**Limits.** Stop admitting apt with 180 seconds left and check again
before dpkg. Start closure at 90 seconds remaining, 1,835,008 blocks or
14,336 flushes. Root can override apt policy. Long transactions can
overrun the reserve. UFS enforces extent, time and counters. BOOT
restoration leaves guest writes intact.

---

## 2 · Review findings and H0 evidence

**Creation and keys.** [VM interruption tests](../../workspace/public/src/platform/base_v2/home_server/publication.py)
reproduced `selector_open` and `operator_open` on the withdrawn logic.
[RAM](../../workspace/public/src/platform/base_v2/home_server/working.inc)
checks A against run 29, stages and verifies C in a fresh directory,
syncs and authenticates its keys, then syncs the selector. One exclusive rename and
parent fsync commit `.diskroot/server7.live/`. Missing committed keys
never restore seed keys. Leave abandoned trees untouched. They cost space.
The station rescue login can inspect a verified read-only copy of A in
RAM at `/slot/A` during fresh creation after interruption.

All 21 loss points passed two cold starts through key verification each.
The last rename without parent sync led to fresh creation. After sync
it resumed C. After a separate loss before publication, Debian booted twice
with systemd, SSH, sudo, persistent home and packages.

**Stop.** The independent [RAM guardian](../../workspace/public/src/platform/base_v2/home_server/operator.inc)
polls the authenticated stop marker every 250 ms plus scheduling. It latches
stop, cancels admission and initiates armed return upon release, failure
or ten seconds, even without UTC or a responsive manager. No added wait
after drain expiry or failed sensing. Eight old failures now pass.

**Closure.** Same [heat kernel and policy](S22PLUS_SERVER_HEAT_H0_2026-12-24.md).
Normal-priority VM times from the 68 °C latch to verified read-only were
2.838 s idle and 3.309 s during a six-package apt install. The final five
seconds of ten leave 1.691 s over the slower trial. Both passed read-only
fsck. A hard stop can preempt release and lose unsynced work. A separately
approved next start replays the internal journal inside the gate. C runs
`dpkg --configure -a` automatically after replay, with 60 seconds to finish
and a three-second kill grace period. SSH starts independently. No automatic repair fsck.

**Isolation and time.** The [launcher](../../workspace/public/src/platform/base_v2/home_server/restrict.h)
uses seccomp, user, PID and mount namespaces, filtered devices and cgroups.
Guest root could not load modules, kexec, use BPF, keyctl or ptrace,
or mount block devices. Rejoin, restart and memory pressure passed. Unchanged
[CT4 modules](../../workspace/public/src/mainline/s20plus_y2q_h0/ct4/shared/README.md)
provide time, login status and bounded volatile logs. Without three providers
on distinct networks agreeing within two seconds, C stays offline. QEMU
accepted three of six. S20+ run 52 had five. NTP is unauthenticated.

**Checks.** Replayed 793 historical readings and the 65.7 °C event.
Verified the signed index and 85 archives. First TLS, sudo, SSH and apt
boot used 108,188 blocks and 135 flushes. Resume used 119 and 19. Separate
apt update and install trials used 3 and 177 flushes including other writes.
An unpacked package configured automatically. A failing maintainer script
left SSH and sudo working. Inner shutdown reported locked mounts. Outer
release and fsck passed. Nine no-write refusals covered keys, selector,
missing C, altered A and space. UID 1000 could only read the rescue copy.
Passed 20 loader cases, 1,051 copies, EL1–3, lean reader and offline importer.

## Useful later

[Device ranges](S22PLUS_SERVER6_H0_2026-12-24.md#device-value-audit),
[station runs](S22PLUS_LEAN_RUNS_2026-12-23.md) and
[CT4 run 52 at 8daabb40f3](S20PLUS_LEAN_RUNS_2026-12-24.md).

## Traps seen elsewhere

A clean journal cannot prove freshness or complete a dpkg transaction.
On refusal preserve evidence and use RAM rescue. VM timing cannot bound
handset latency or establish g0q radio continuity.
