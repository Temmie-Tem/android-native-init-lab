# S22+ FYG8 resident Debian integration · 23 December 2026

**Measured in ARM64 virt. All 11 boots passed.** Debian systemd 257 ran
as host PID 1 with a separate RAM return path. No change
to the [base v2 capability](../operations/S22PLUS_BASE_V2_CAPABILITY.md),
image registry, live runner or handset. Only disposable VM disks are writable.

## Handoff and health

[Early init](../../workspace/public/src/platform/base_v2/resident_vm/init.c)
forks the guardian before mounting the disk. The guardian makes its mounts
private and arms the existing [BOOTTIME alarm pair](../../workspace/public/src/mainline/s22plus_soak_h0/guard.h).
PID 1 checks the mounted ext4 device, spends an attempt, moves devtmpfs
and the root, then executes the opened systemd file with `execveat`. This
keeps PID 1 and one service manager. A second PID namespace would add a
reaper and split ownership of device events and shutdown.

A coordinator forked before exec has the only surviving peer of a private
sequenced socket. Systemd and its services inherit neither endpoint. A
blocked filesystem operation, SSH client or manager request cannot block
the guardian. On failure the guest requests **Download**, represented by
one VM poweroff. The harness observes the kernel poweroff and guest reason.
It never asks QEMU to reboot into another OS.

- First health must arrive before boot +45 s. No simulated feed during
  startup. The first accepted report switches to a verified absolute
  boot +390 s trial ceiling. Neither alarm is renewed.
- Every 5 s the [probe](../../workspace/public/src/platform/base_v2/resident_vm/check.sh)
  checks the executable of PID 1, hostname and a fresh manager reply for
  the target, link, time, SSH, HTTP and journal units. It requires an
  authenticated SSH command returning UID 1000 and the exact HTTP body
  from across the peer link. The coordinator checks root device, writable
  flags, an available inode and at least 8 MiB free before and after,
  and requires successful filesystem synchronization.
- Each accepted sample buys one modeled feed. Reject a non-increasing
  sample, an age of 10 s or more, or a report at or after the preceding
  sample's start +15 s. Network checks have 4 s SSH connect and HTTP
  timeouts. An explicit failure ends service immediately. Silence gets
  at most the remainder of the 15 s interval, with no grace feeds.
- Two fixed 4 KiB pages on the fake root alternate. Each holds a repeated
  magic, sequence, count and check word for one fixture release. Validate
  both pages and their order. Write, fsync and reread the increment before
  handoff. Two uncleared launches prohibit a third. No auto-initialization
  on absence or corruption. Clear only after at least 300 s of continuous
  accepted health, then sample once more before ending the normal test.
  The second boot ends early to check persistence. The test stop is
  separate from the service lifecycle.

## Installed policy

The [harness](../../workspace/public/src/platform/base_v2/resident_vm/vm.py)
copies the retained [Debian 13 root model](S22PLUS_HONEYDISPATCH_VM_H0_2026-12-17.md#exact-package-and-init-delta),
kernel, modules and QEMU into private scratch. It starts a small
`resident.target` on the persistent root. It omits unrelated model workloads,
generated SysV network jobs and the old console shell. Two virtio NICs on
a closed QEMU hub stand in for the station and one management PC. There
is no host socket, default route, forwarding or external time traffic.

- Set `s22-resident`. Load the base v2 L1 nftables rules before bringing
  up static VM links. Use the existing L1 time client against an isolated
  synthetic LAN clock. Require the first validated step before readiness,
  allow only slews thereafter, and keep health on BOOTTIME. The five
  attempts do not provide continuous trusted time. The peer shares the
  guest clock, so UTC accuracy remains unknown.
- Remove inherited server keys in the copy. On first startup generate
  Ed25519 under `/etc/ssh`, sync it, check mode 0600 and match the public
  half. Keep the self-test client in `/run`. Require strict host checking,
  key-only non-root login and one forced command. Disable forwarding,
  root, passwords, keyboard-interactive login, user RC and TTY. The test
  pins from the local public file and compares identities across boots.
  A handset needs independent first-use pin verification and a separately
  provisioned management public key.
- Use volatile journald with 16 MiB total, 2 MiB files and a burst of 200
  messages per 30 s. Lose the local tail on reset. Keep off-device signed
  observation for qualification. Nginx access logging is off.
- Disable periodic APT and unattended reboots. Until signed rollback and
  backup restore work, have the operator review security advisories and
  stage urgent fixes on an offline copy. Test a signed compatible pair
  before a supervised change. No update, download or package install ran.

## VM evidence

Run from this worktree with retained inputs available in the adjacent
main checkout. The harness wraps every invocation with the shared VM lock.

```sh
python3 -B workspace/public/src/platform/base_v2/resident_vm/vm.py
```

**Measured** on QEMU virt with two vCPUs, 768 MiB RAM and Debian
`6.12.94+deb13-arm64`. Raw per-boot logs are in
`workspace/private/scratch/resident-q808ytnm/`. Times below are guest
BOOTTIME. For runtime faults the interval starts at the last modeled
feed and ends at the return request. It includes any injection delay.

| Case | Measured behavior |
| --- | --- |
| Normal | Debian 13, systemd 257.13. First feed at 10.602 s. 63 authenticated SSH and exact HTTP checks, 63 simulated feeds, maximum gap 5.337 s. Initial step and later slew observed. Cleared at 314.894 s, then served again at 319.874 s. |
| Second boot of that disk | Same host fingerprint without key generation. SSH and HTTP passed. Disk readback showed generation 3 cleared and generation 4 at attempt 1. |
| Missing disk | Mount failed. Return at 4.490 s, no handoff or feed. |
| Full disk | A separate 32 MiB ext4 fixture with zero free blocks failed capacity admission at 2.714 s. No attempt spent. |
| Torn counter | Flipping one bit in the second page stopped startup. No fallback to page one. |
| Frozen PID 1 | The guest confirmed a frozen cgroup containing only PID 1. One feed, then expiry after 13.429 s, 15.002 s from the sample start. |
| Peer link down | SSH reported an unreachable network. Return after 3.696 s, no further feed. |
| Root remounted read-only | The next root check failed. Return after 3.518 s, no further feed. |
| Broken HTTP unit twice | An actual failed `ExecStartPre` on consecutive boots spent attempts 1 and 2. No feed. |
| Third entry with the unit fault removed | No systemd handoff. Return at 2.285 s. Offline readback still found generations 2 and 3 with counts 1 and 2. |

An earlier read-only injection hit `EBUSY` because the counter writer
remained open. That run established no root-loss behavior. The revised
writer opens only for publication, checks device and inode against the
read-only handle and closes after sync. The fault now succeeds. A
read-only remount exercises loss of writability. Physical removal or
stalled UFS I/O remains untested.

**Static comparison.** The retained L1 config matches the capability's
`f7e65db3…` digest. Both that config and the retained ACM kernel config
enable cgroups, freezer, timerfd, devtmpfs, seccomp and ext4. Neither
enables virtio block. The Debian VM kernel logged missing optional autofs4
and systemd warned about owner-only fixture unit files. The resident units
do not use automounts.

## What must change for a handset

**Inference.** Feed the Debian result into the existing
[station coordinator](../../workspace/public/src/platform/soak12h/board_live.inc)
as an additional condition immediately before `kick()`. Never let a
blocking Debian probe share the sensor loop. Keep one Gunyah descriptor
with that coordinator, no inherited fd and no systemd runtime watchdog.
Preserve the [RAM guardian](../../workspace/public/src/platform/soak12h/board_guard.inc),
same-boot authorization and independent signed observation for qualification.
Retain r4 panel completion, lease, power, battery in [0,45) °C and younger
than 35 s, all 17 CPU zones below 70 °C and younger than 750 ms, and the
verified 32 s watchdog with kicks less than 15 s apart. Stop on any
failure, signal return, retain the armed fd without a release ping and
never disarm on failure.

**Unknown.** The VM never arms hardware. Its 45 s boot allowance cannot
be bridged with an unattended 32 s watchdog. Before trying the handoff
measure the interval from the last healthy base v2 kick to Debian readiness.
Prepare services in RAM first, keep the return guardian active and require
a handoff within the actual remaining feed window or abort. No synthetic
kick or timeout extension. Preserve the existing station, lease renewal,
time worker and packet filter through the transition with one owner each.
The VM uses new links and a new clock worker on cold boot.

The two-page model cannot verify signed release lineage, detect a whole
disk rewind or select rescue. Its reread may hit cache. Forced VM poweroff
can leave ext4 dirty and later VM boots may replay the journal. This
does not qualify clean release, media durability or handset replay.
A handset needs the L2 admission and write scope, a separate clean stop
path, the L4 signed pair and phase history and an independently proved
reset destination. Download remains the chosen failure exit here.

**Operator choice before further work.** Decide whether to pursue the
RAM-only handoff first and keep security fixes operator-managed until
signed rollback works. A service PC must remain available for the LAN
probes in this design. Decide whether an isolated but otherwise healthy
server should eventually stay up when that peer is offline. This trial
always exits on loss of the peer.

## Checks

- ABI, IO and SEMANTIC confirmed in virt by the ARM64 static builds
  (`file`), actual exec, manager freeze, non-root authenticated command,
  HTTP comparison, blocked progress and return timings.
- PERSIST and RETURN confirmed for fake media and poweroff only. Reopened
  both counter pages on the two stopped disks. Physical return, clean
  unmount and a hardware bite remain unconfirmed.
- Rechecked the 11 original logs after tightening the host parser.
  Rejected 37 edited traces including missing poweroff, wrong failed unit,
  early timeout, early clear and a post-return feed. All 6 L1 and 21
  resident VM host regressions passed. Python compilation, shell syntax,
  relative links and whitespace checks passed.

## Ordered handset experiments and risks

These are prospective, separately scoped, attended steps. L2 and L4 are
inactive. Preserve physical Download, original A, the recovery owner,
independent observations and the exact healthy Android close during trials.
Never rerun a consumed operation. Stop on lost diagnostics or uncertain
health, return or media state.

| Order | Observation to obtain | Main risk |
| --- | --- | --- |
| 1 | RAM only, measure the systemd handoff and real sensor and kick gaps with a disposable RAM root. Check panel, lease continuity, authenticated PC probes and scheduled Download. | Competing link owners or a long exec gap can cut diagnostics or trigger an armed reset. |
| 2 | Verify the off-device restore, then inspect the admitted native_data root read-only with no journal replay. Check installed PID 1 with volatile state and a bounded clean release. | Wrong root, dirty journal, inherited file descriptors or mount holders can prevent safe release. |
| 3 | Under a future L2 scope prove the single nonce write, clean drain and separate read-only readback first. Then separately qualify minimal counter and host-key persistence across boots. | A torn page, lost key, hidden metadata write or exceeded budget can damage data. Restoring BOOT cannot restore it. |
| 4 | In bounded trials exercise one fault at a time, starting with unit refusal and LAN loss. Qualify stuck PID 1 and storage stalls only with independent return and demonstrated physical recovery. Measure actual destination and final health. | A blocked kernel or failed guardian may leave only a bite. A bite may re-enter BOOT. Never fill the real volume for this test. |
| 5 | Prove independent rescue entry, exit and stock restore, then two spent launches, one signed known-good return and a 300 s health commit under L4. | A stale selector, reset loop or incompatible pair could strand the phone. Keep Android until every transition is demonstrated. |
| 6 | Only after power and charging protection are separately qualified, measure a continuous 72 h supervised run, lease renewals, temperatures, growth and return. | Battery heating, flash wear and long gaps in independent observation remain unknown. No retirement or public service follows automatically. |
