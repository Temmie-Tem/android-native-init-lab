# S22+ server7 · g0q FYG8 · 24 December 2026

## 1 · What was built

**HOLD for the phone.** Write-disabled Linux 7.2.11 rehearsals only in
`workspace/private/server7-image/rehearsal/{server7-30,server7-cut}`.
No AP. The [builder](../../workspace/public/src/platform/base_v2/home_server/phone.py) uses
a synthetic binding. The [run 29](S22PLUS_LEAN_RUNS_2026-12-23.md) receipt,
station, closure and operator key passed offline verification.
Release needs sudo and recovery tests, a reviewed handset cut and
return path, genuine binding and independent review. The proposed away rules
are inactive. Every real run requires attendance and separate storage
approval outside the [BOOT runner](../operations/S22PLUS_LEAN_CONTRACT.md).

**Storage.** [RAM](../../workspace/public/src/platform/base_v2/home_server/working.inc)
checks both GPTs, LU0 entry 41, ext4 structure, CRC, internal journal and
S2 witness. Run 31 changed the filesystem after S3. Check A once against the
S3-pinned inventory of 9,191 entries, modes, links and hashes.
Copy stopped A to staging, compare, provision, sync, rename and fsync
the parent. Publish the selector last. It authenticates S3, inventory,
nonce, volume, parent, inode and generation. Partial publication goes
to rescue. Resume C directly, leaving A and B untouched. Take a stopped
full copy before upgrades. This step remains manual.

**Limits.** One 1,800 s admission, 2,097,152 blocks of 4 KiB and 16,384
flushes enforced before the doorbell. Withdraw apt admission and begin
closing at 1,835,008 blocks, 14,336 flushes or 90 s remaining. Warn users,
allow ten seconds, stop systemd, drain, sync, unmount, exclusively reopen,
flush, close and verify read-only. An active transaction can outgrow the
reserve. Guest root can change apt policy but cannot enlarge the gate.
The station keeps armed finish and Download return 30 minutes from
promotion, plus startup and recovery. Emergency stops may interrupt close.

**Operator after release.** In [home_server](../../workspace/public/src/platform/base_v2/home_server/client.py),
start `./s22 watch` for the station-authenticated clock before apt TLS.
Use `./s22 show` for the address and previous Debian host fingerprint.
Log in from home as `lab` on TCP 2222 with the existing operator key.
Use `./s22 status`, `rescue`, `stop`, `add PUBLIC_FILE` or `remove PUBLIC_FILE`.
RAM rescue uses a separate host key and station login on 2223.
Both banners show time left, peak CPU temperature, disk state and clean
or interrupted start. Exact causes are volatile. DNS needs the router.
Apt goes directly through RAM NAT. The intended sudo policy grants full
container administration.

---

## 2 · Evidence and recovery

**Confirmed in ARM QEMU.** [lab.py check](../../workspace/public/src/platform/base_v2/home_server/lab.py)
uses server6-short, PCI UFS, isolated NAT and signed Debian archives.
Creating C used 57,149 blocks and 22 flushes. The normal run used
211 flushes, including 3 during update and 178 from installing tree and
dbus-daemon through service readiness. Counts include concurrent writes.
A separate station test used 72 flushes, installed tree over verified
HTTPS and passed read-only fsck. SSH accepted the key, denied it after
removal and accepted it after restoration. Sudo resolved but its ARM64
archive was absent. Sudo and public mirror access remain untested.

* Wrong MAC, truncated selector, absent C, zero available blocks and
  altered A each refused with an unchanged disk. Root checks covered
  hidden watchdog, block nodes, sysfs controls, RAM keys, cgroup limits
  and a blocked connection to a listening rescue endpoint.
* Link down at boot, loss during service and rejoin passed on veth.
  Real Wi-Fi still requires server5 association. RF loss is untested.
* Run `python3 -B phone.py` then `python3 -B qualify.py BATCH`. Both
  builds passed 20 loader cases, 1,051 aligned copies, EL1–3, lean
  reader and offline importer path rewriting.
* [Station replay](../../workspace/public/src/platform/base_v2/home_server/station.py)
  authenticated 721/61/11 samples from runs 28/29/31. Periodic CPU data
  peaked at 40.7 °C in 31 but local protection caught 65.7 °C. Heat changes
  had not landed at integration. Retain the marked 65 °C limit.
  [Existing domains](S22PLUS_SERVER6_H0_2026-12-24.md#device-value-audit)
  apply. Only RECOVER may change. Orphan may be zero or first normal
  inode through inode count. [Journal](https://docs.kernel.org/filesystems/ext4/journal.html)
  start may be zero or first through max minus one. VM evidence only.

**Cut.** The VM synced a one-use marker and froze the disk cgroup
at 44% tree unpack. QMP confirmed PCI watchdog reset. The next boot
replayed ext4 inside the gate, reopened C and configured packages. Only
the VM added targeted fix-broken. Half-installed recovery remains open.
Audit, SSH, service, saved file and read-only fsck passed. A/B dpkg
status files matched. No changed bytes outside entry 41. Group OOM killed
seven processes. RAM kept feeding and drained 7.725 s early on a
compressed timer. Reusing the spent cut wrote zero blocks.

On g0q a stale ping can send the guardian to Download at 15 s, before
the 32 s watchdog. A reset may reload the same BOOT. Cut is disabled.
Expect lost SSH and no finish proof. If Download fails, enter it physically.
Use the original owner for BOOT restore and healthy Android closure.
Never repeat an uncertain transfer. Separately approve the next normal
boot. Require replay, same C, dpkg audit, SSH and clean release. On failure
preserve evidence in RAM rescue and stop. No automatic repair fsck.

## Useful later

Web checks 2026-12-24. Checked [NAT](https://wiki.nftables.org/wiki-nftables/index.php/Performing_Network_Address_Translation_%28NAT%29)
and [apt hooks](https://manpages.debian.org/trixie/apt/apt.conf.5.en.html) against code and VM.
[linux-next UFS](https://kernel.googlesource.com/pub/scm/linux/kernel/git/next/linux-next/%2B/c0837b9cf6eabbad8b8cbddaff1a46a6d0a2e29d/drivers/ufs/host/ufs-qcom.c),
[r0q](https://lkml.iu.edu/2510.1/05925.html) and the
[port survey](S22PLUS_SERVER6_H0_2026-12-24.md#plausible-leads-unverified-on-this-handset)
are leads only. No verified g0q erratum.

## Traps seen elsewhere

[Ext4](https://docs.kernel.org/admin-guide/ext4.html) can replay on read-only
mount. Checked noload inspection and gated ordered replay.
[Watchdog close](https://docs.kernel.org/watchdog/watchdog-api.html)
depends on the driver. Compare the [armed finish](S22PLUS_EARLY_WATCHDOG_H0_2026-12-23.md).
[SSH did not prevent suspend elsewhere](https://gitlab.com/postmarketOS/pmaports/-/issues/843).
No handset reproduction here.
