# S22+ FYG8 resident Debian integration · 23 December 2026

## Experiment 1 built · diskless base v2 with systemd

**Measured in QEMU.** One continuous 1,800 s run and six fault boots
passed with the final kernel. The BOOT-only AP fits. Handset operation
remains untested. The
[earlier persistent-root VM](#handoff-and-health) below is a separate
prototype. Its fake disk, startup limit, attempt counter and five-minute
test stop do not ship in this AP. No handset operation, registration,
approval, contract change or Android retirement took place.

### Private deliverables and fit

The private directory is
`workspace/private/outputs/s22plus-resident-ram30-20261223/`.
`station-fields.json` supplies the lean task's AP, BOOT digest, station
pin, ACM identity and minimum 3,287 s return window. It deliberately
omits a target, grant and recovery authorization. Paths are absolute
in this worktree. Recreate private pins if the files move.
Keep the AP and the entire directory private. They contain lab secrets.

| Object | Bytes | SHA-256 |
| --- | ---: | --- |
| `AP.tar.md5` | 42,311,721 | `1bcd9dacacc2b68b41259d32c114cff22baf906c7d21c03c06df5c9aa1932014` |
| `boot.img` | 100,663,296 | `4aa36e9751040fb750ba06dda3a000059fdda14fe21ac264cd29701a28799117` |
| `delivery.json` | 2,272 | `18a5cec1d95e291c9698ebd8811c3de26e2b7614f5d5bfd84c0b1a791b8706cc` |
| ARM64 Linux Image | 44,243,456 | `3ba97f7c218a4fcea2b1268e144c752b80ef7ce31aaca11c348b604744d86bca` |
| FYG8 DTB | 141,732 | `2c9f4152421d4dd3be316aa7224b8daa85d1bfdb5ac5ea1b3059171b618e7e19` |
| Board early init | 861,440 | `0f30d253c59cae211c802ebcb77984501ec2e2a25e2c7503f2c1c002975576ba` |
| Board initramfs, XZ | 18,258,696 | `ca100148903e1cecd45d3f451c8f4cdc5abe95841784a2ec253509e10ba799ae` |
| uniLoader with payload | 62,694,224 | `3222ad20137200afdcd1a6333f0d449ff674e82480794c564aaa48cb4fdc083a` |
| VM initramfs, XZ | 18,247,764 | `376cf6e1673e13af2ab2f11778a2ff717f02754254edb366c7ecf4e72922b6f9` |

**Measured.** Two packaging runs agreed byte for byte. The AP has only
`boot.img.lz4`. The boot-v4 image fits 96 MiB exactly after padding,
with 36,521,856 bytes between vbmeta and the footer. Its retained outer
signature does not authenticate this modified payload. No other partition
is needed. The first gzip archive fit BOOT but exceeded the 24,031,232-byte
initrd gap in RAM by 6,313,586 bytes. XZ with the ARM64 filter and CRC32
leaves 5,772,536 bytes in that gap. Decompression reproduced the same
74,553,524-byte newc archive. The loader passed all 20 placement and
execution cases and 1,051 aligned copy checks. Actual QEMU entry reached
the expected location at EL1 and EL2 and rejected EL3. Physical placement
and cache behavior remain unknown.

### What runs

The [build](../../workspace/public/src/platform/base_v2/resident_ram/ram_build.py)
uses the final revision 170 FSA early-ACM board and rt02 renderings.
The [kernel build](../../workspace/public/src/platform/base_v2/resident_ram/build.sh)
uses the retained sources and a separate output directory. The embedded
config matches the build config, SHA-256
`8285e6b9f9d207220aa2ca459b2db5eaa30adbb0572bcdd62d003a452b3e9934`.
The only change from ACM is disabling `BLK_DEV_SD`. UFS host, MMC,
NVMe block, USB storage and virtio block drivers are disabled. None of
the 13 packaged modules supplies storage. Their release strings match
`7.2.11-g0q-ram-h0` and their strong imports resolve against kernel and
module exports. Physical module loading is untested.

The [RAM root](../../workspace/public/src/platform/base_v2/resident_ram/root.py)
contains 115 entries and 33,870,123 bytes of file data assembled from
the retained Debian 13 arm64 model. It uses systemd 257.13, OpenSSH 10.0p1,
nginx 1.26.3, BusyBox and the required libraries. No block mount, overlay
driver, package transaction or download is involved. Logs, machine ID,
host keys and changes disappear on reset. The volatile journal is capped
at 16 MiB with 2 MiB files. There is no updater in this reduced image.

The [handoff](../../workspace/public/src/platform/base_v2/resident_ram/handoff.inc)
keeps the original RAM guardian, station, DHCP worker, filter, time client,
TLS relay, meter and watchdog coordinator. After the signed same-boot
exchange and authenticated A request, early PID 1 moves its own API
mounts and executes systemd as host PID 1. The other RAM views stay
independent. The guardian tracks the coordinator by pidfd. Its RAM
mount check admits systemd's cgroup2, securityfs and BPF virtual mounts
at their fixed paths. Failure or loss of the coordinator still requests
Download. The existing 820 s and 2,020 s absolute alarms remain in place.

Systemd's watchdogs are disabled. A separate child checks the PID 1
executable, five active units through a fresh manager call, an actual
pinned non-root SSH command and an exact HTTP response. A successful
check publishes its start time. Health must be younger than 5 s at
arm, kick and normal disable. The 5 s kick period thus requires new
progress for each feed. The station still checks live guardian, contacts,
radio, lease, battery, CPU temperatures and sample ages. Its single
hardware owner retains the armed descriptor on failure. There is no
blind feed while Debian starts. The observer must reach health before
boot +103 s and complete the original promotion before +105 s.
The existing panel sequence follows the first verified kick.

### Lab access and verification

Both USB networking and Wi-Fi admit the bound PC to SSH on TCP 2222 and
nginx on TCP 8081. TCP 8080 remains the authenticated BV21 observer.
The non-root `lab` account uses public keys only. Root login, forwarding,
passwords, keyboard-interactive login and user RC are disabled. Its
trial client key is owner-only at
`workspace/private/scratch/ram30/board-client`, separate from the VM
key and absent from the AP. It is a locally generated, unencrypted
trial key, unsuitable as a permanent admin identity.

Each boot generates new Ed25519 host and local probe keys. Fetch
`/host` from nginx and use the [host verifier](../../workspace/public/src/platform/base_v2/resident_ram/exercise.py)
`host_key(body, boot, key)` with the UUID from that boot's authenticated
station trace and the delivery's verified Wi-Fi key bytes. It checks
the domain, UUID and HMAC before returning the public key. Use the
verified key with host alias `ram` and strict host checking on both links.
The proof cannot grant service or extend contact time. The root URL
returns exactly `resident-ok` and one newline.

The [offline delivery check](../../workspace/public/src/platform/base_v2/resident_ram/delivery.py)
used byte-identical private copies from main commit `573dadc07b`.
Lean `_pin` and `_check_boot` accepted the sole AP member and decoded
BOOT digest. `Station` and its preflight accepted the new binding,
credential pins, TLS context, duration, identity and LAN evidence.
Only the live LAN observation was replaced with retained address and
route captures. The real reader checked the captures twice. A shorter
return window, a different BOOT hash and an empty ACM identity were
rejected. No live preflight, session selection or dispatch was tested.

### VM observations

The [isolated harness](../../workspace/public/src/platform/base_v2/resident_ram/run.sh)
uses the same kernel, two emulated NICs, 768 MiB RAM, no drive and
no external route. The VM uses test identities and substitutes for
the physical mux, wireless hardware, panel, sensors, Gunyah and
Download. VM poweroff is the return endpoint. The Debian subtrees
differ only in the authorized PC key and three service stderr settings.
Measurements below are from `workspace/private/scratch/ram30/`.

**Full run, `full30/`.** All 27 signed station events passed. The
guest reported Debian ready at 16.078 s, first modeled feed at 60.032 s,
modeled panel completion and alarm promotion at 60.037 s. The PC measured
1,805.140 s from the authenticated service start through the final probe
at slot +5 s. All 61 samples, 31 WLAN HTTP challenges, 31 SSH banners
and seven USB pulls passed with zero transient misses, fallback reads
or resets. Separately, at minutes 0, 5, 10, 15, 20 and 25, both
emulated links returned the exact application body and UID 1000 via
host-pinned SSH. The key stayed constant on these 12 logins and differed
on another boot. All eight modified host proofs were rejected.

The 362 modeled feeds used strictly increasing health samples. Maximum
sample age at feed was 2.991 s and maximum gap was 5.018 s. The host
verified the authenticated BV2CLOSE at boot +1,868.881 s with the same
kick count. The guardian reported unarmed return at +1,868.884 s.
The short-run classifier leaves its standalone verdict null. The VM
result combines trace replay, shutdown verification and guardian state.
It supplies no physical lean-runner verdict.

| Private VM record | SHA-256 |
| --- | --- |
| `full30/trace.jsonl` | `eee1291cdb13c1e9cd4e2e7ef08f915f52602d3327b7200cbd7b9ad63a4098d7` |
| `full30/verified.json` | `ba8c7307a24c421a506d62eb455ca3fb7dd0c85ea4b647b9fac6333790bc46b4` |

| Final kernel fault | Observation and return time from boot |
| --- | --- |
| Failed HTTP unit | Real failed unit, no feed, 16.549 s |
| Next boot with a spent host decision | Second publication refused, no allow response, service or feed, 21.756 s |
| Missing Debian root | Handoff refused, no feed, 11.482 s |
| Full key-generation tmpfs | Key creation failed, no feed, 15.001 s |
| Frozen PID 1 alone | One feed at 60.017 s. Armed return at 64.798 s |
| Removed WLAN address | One feed at 60.032 s. Armed return at 61.041 s |

A separate preliminary run with the original ACM kernel and gzip used
a deliberate host-observer pause after the 300 s slot. The guest requested
armed return at 455.290 s, consistent with 90 s of WLAN silence.
The resumed host observed the stopped VM. This partial trace supplies
no time to the final run. An initial startup race reached a listening
check before sshd had bound its socket. The probe now waits for both
daemon PID files during startup and still requires both real responses.

**Checks.** ABI, ARTIFACT and WIRE were checked by ARM64 compilation
and file inspection, double packaging, embedded-byte comparisons,
signed exchange and trace replay. SEMANTIC and RETURN were checked
with the actual systemd manager, services, negative boots and simulated
endpoint. All 33 early-ACM, L1 and existing resident VM regressions
passed with the source directory on the Python path. The initial
early-ACM test invocation lacked that import path. No test assertion
changed. Physical transport and recovery remain unconfirmed.

### Reproduction from fresh private scratch

Use the [RAM source directory](../../workspace/public/src/platform/base_v2/resident_ram/)
from the repository root. The scripts expect the retained ACM kernel
source and early renderings, sealed station inputs, loader tools and
Debian disk used here. Fresh trial keys change the hashes. Keep the
tested output separate. Each VM command takes the shared lock and
timeout inside `run.sh`.

```sh
ram=workspace/public/src/platform/base_v2/resident_ram
"$ram/build.sh"
python3 -B "$ram/ram_build.py" board
python3 -B "$ram/ram_build.py" vm
python3 -B "$ram/package.py" loader
"$ram/run.sh" loader
python3 -B "$ram/package.py" pack
python3 -B "$ram/delivery.py"
python3 -B "$ram/fixtures.py"
"$ram/run.sh" vm-unit fail-unit unit
"$ram/run.sh" vm-final fail-spent spent
for fault in missing full hung network; do
    "$ram/run.sh" "vm-$fault" "fail-$fault" "$fault"
done
"$ram/run.sh" vm-final full30 normal
```

### What the first handset run can establish

An attended run can measure the actual early-ACM decision, signed WLAN
and USB startup, time to Debian readiness, inter-kick gaps, panel and
power results, 30 minutes of same-boot service, controlled Download and
original Android restoration. Test the signed host pin, login and exact
HTTP response on both physical links separately. The lean observer's
SSH banner alone cannot establish a login. Check the actual PID 1 and
hostname through the non-root account. Record independent panel darkness,
the final disarm note, physical reset destination and fresh Android health.
A lost or unverified transition stops the trial. No old decision is renewed.

**Unknown.** Hardware timing, actual firmware and module behavior, sustained
power, physical Download and restoration remain unproved for this AP.
The host's one-shot decision prevents a second service grant. A RAM boot
cannot count hard resets before reaching the host. Keep the physical exit
and rollback path. The operator still has to decide whether to adopt and
authorize this exact attended trial. The existing RAM profile is spent
and its banner-only scope cannot cover a login. No persistent installation
or unattended operation follows from this result.

## Earlier persistent-root prototype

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

## 2026-12-23 · Armed RAM Debian 13, 30 minutes · FYG8 H0

**PASS_GO for the offline image.** Independent review passed the
[combined handoff](../../workspace/public/src/platform/base_v2/resident_ram/armed.py)
and rendered board init. No handset run, registration or device authority.
The private delivery is
`workspace/private/outputs/s22plus-resident-armed-ram30-20261223/`.

| Measured artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| `AP.tar.md5` | 40,683,561 | `5eed29ef8c448679e01db3efee179cdf05612d2b28f6ae50c6475ede78a23681` |
| `boot.img` | 100,663,296 | `d4f97e57c7da6bdc3b1e560b74603c4d287212f92ca83e047c33a66542710646` |
| Board init | 861,440 | `3c32746add4e48f83737a5efd2c36beff118ff5d13c997894a26c9e14ca881d7` |
| Board initramfs | 16,623,539 | `32918c7d54518a77e563e978d28d031dcf93e86c7599be30713135b0c162f673` |

**Measured differences.** Only `init` and `identity/binding` changed in the
223-entry Debian archive. The storage-disabled kernel, DTB, 13 modules,
network, station credentials, lab public key and entire Debian tree match.
Compared with the [armed station](S22PLUS_EARLY_WATCHDOG_H0_2026-12-23.md#armed-finish-through-download),
this uses the Debian kernel and station key, adds the RAM tree, removes
`hostkey` and `ssh.conf`, and uses the Debian firewall and service checks.
It retains the armed study and 116-byte `BV2ARMED` proof. The board archive
round-tripped through Zstandard with 7,407,693 bytes spare in the loader gap.
An exploratory XZ VM took 5.148 s to arm and was stopped after login.

**Ownership.** Early PID 1 feeds on startup progress through the 60 s floor.
After permission and the last helper fork, the coordinator takes the same
open file and last ping time. Receipt within 1.2 s lets PID 1 move mounts
and exec systemd. No feed bridges startup. The gauge waits for Debian.
Every service kick requires the original station limits, a gap under 15 s
and a probe under 5 s old covering PID 1, five units, pinned SSH and HTTP.

A new probe must succeed after the final pull. The coordinator checks active
status, sends the signed finish and parks holding the file. The independent
guardian requests Download directly. No systemd stop or chroot teardown
intervenes. The 1,600 s reserve belongs to the host's 3,400 s return
budget. It adds no guest wait or service time.

**Measured in isolated ARM64 QEMU.** Enable ranged from 1.350 to 2.102 s.
The unscaled run armed at 1.737 s, released at 60.041 s and showed one
coordinator descriptor at 60.068 s. Debian was ready at 63.222 s. The first
service kick at 63.230 s followed the last early ping by 4.018 s. All 61
samples, 31 WLAN challenges, 31 banners and seven pulls passed with no
fallback, transient misses or resets. Both emulated links served the exact
HTTP body and UID 1000 via pinned SSH with the existing lab key at minutes
0, 5, 10, 15, 20 and 25. Only three stderr settings differed inside Debian.

The last row was at service +1,800.001 s. Host observation took 1,805.141 s.
One enable, 15 early pings, 362 service kicks, zero stops. Maximum active
check gap was 5.046 s and maximum health age was 3.763 s at a kick. Last
kick, signed finish and intercepted restart occurred at boot +1,868.949,
+1,871.961 and +1,872.116 s. The coordinator held the sole descriptor at
finish, with no later ping and 28.833 s of nominal margin at restart.

| Injected fault | Observed outcome |
| --- | --- |
| PID 1 stalled immediately after enable | No ping or Download request. PSCI reset about 32 s later. |
| Coordinator stalled before receipt | Return 1.212 s after release. No service kick. |
| Stalled Debian startup | No service kick. Armed return 15.244 s after the last early check, including guardian polling. |
| Frozen systemd alone | One service kick. Armed return 4.272 s later, no success frame. |
| Frozen HTTP service | One service kick. Armed return 4.274 s later, no success frame. |
| Blocked restart after the existing 300 s fixture | 11 rows, 62 service kicks, signed finish and zero stops. PSCI reset 28.391 s after receipt, about 32.012 s from the last feed including signed age. |

**Checks.** Two identical single-member packages, 20 loader cases, 1,051
copy checks, three QEMU entry checks and 145 host tests passed. The lean
reader accepted LAN replay. The unchanged importer copied identical AP and BOOT bytes
with an empty target in a disposable namespace. After correcting a checker
call mismatch, the blocked case passed replay. Fourteen altered traces
were rejected. Flag-off Debian archives and prior watchdog builds matched
byte for byte with original VM assertion paths mapped at compile time.

**Reproduction.** At `4170fef4f9` plus this change, set `BV2_RESIDENT_ARMED=1`
for the RAM build and packaging commands above. Reuse the retained kernel.
Point a private copy of `run.sh` at `workspace/private/scratch/ram30-armed/`.
Use `vm-final` for normal, between and miss, and `vm-hung`, `vm-http`,
`vm-start` and `vm-blocked` for the other faults. See `normal30/`, the fault
directories, `replay-*.log`, `delta.log` and `repro/` there. All VMs had
timeouts. Both locks were free and no fixture process remained. New files
used about 2.1 GiB with no kernel tree copy.

**Inference and limits.** A stalled probe cannot refresh health or block
the guardian. A stall after the last successful sample can escape detection.
Startup before enable remains uncovered. QEMU models Gunyah and intercepts
Download. The signed finish still needs direct Download and healthy restore.
Physical timing, reset behavior and recovery remain unproved. The retained
outer signature does not authenticate the modified BOOT.
