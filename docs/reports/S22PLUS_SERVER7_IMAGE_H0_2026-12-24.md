# S22+ server7-30 · g0q FYG8 · 24 December 2026

## 1 · Normal boot only

**HOLD.** No AP. The heat files were still uncommitted on
`s22-superspeed` at `1bed32fb37`. No policy copied. The 23,371,123-byte
disabled ramdisk in `workspace/private/server7-image/normal/server7-30/`
uses the old 65 °C stop and synthetic S3 binding. The [normal builder](../../workspace/public/src/platform/base_v2/home_server/phone.py)
excludes the cut profile. The station keeps its armed finish and Download
return 30 minutes from promotion, plus startup and recovery.

**Release work.** Merge the shared policy, connect the thermal stop to
disk shutdown and bind the heat kernel in the VM and loader. Repeat
`lab.py station` and `lab.py resume` on one disk. The [seal preparation](../../workspace/public/src/platform/base_v2/home_server/seal.py)
checks transcripts and S3 closure. The board compiler still requires
rehearsal. Finish integration, seal and obtain independent review.
[Revision 175](../operations/S22PLUS_LEAN_CONTRACT.md) requires attendance
and separate storage approval per run.

**After import and promotion.** Run `./s22 watch`
from [home_server](../../workspace/public/src/platform/base_v2/home_server/client.py)
within five minutes for trusted time before TLS. Use `./s22 show` for the
address and previous Debian fingerprint. In Termux use
`ssh -p 2222 lab@HOST` with the existing key. Run `sudo apt update` and
`sudo apt install tree`. The RAM station alone accepts the PC key on 2223.
Banners report time, peak temperature, disk state and clean or interrupted
start. Exact past causes are volatile.

**Disk.** [RAM](../../workspace/public/src/platform/base_v2/home_server/working.inc)
checks both GPTs, LU0 entry 41, ext4 identity and CRC, internal journal
and the S2 witness. Run 31 changed the volume. Verify stopped A against
the run 29 inventory of 9,191 entries. Stage and compare C, configure,
sync, rename and fsync the parent. Publish an authenticated selector
binding S3, inventory, nonce, volume, parent, inode and generation.
Incomplete publication selects rescue. Resume C directly. Back up stopped C before upgrades.

**Limits.** Refuse new apt commands at 180 seconds remaining and check
again before dpkg. Close at 90 seconds remaining, 1,835,008 blocks or
14,336 flushes. Warn, wait ten seconds, stop systemd, drain, sync, unmount,
exclusively reopen, flush and verify read-only. An active transaction
can outgrow the reserve. Root can override apt policy. The UFS gate still
enforces time, extent and both counters before submission.

**Approval draft after review.** “I approve one attended server7-30 run on
my S22+ FYG8, allowing only ext4 writes on verified LU0 entry 41 native_data
to create and run Debian C, keep home files and keys, use sudo and apt,
and write the selector, metadata and journal including necessary replay,
up to 2,097,152 blocks of 4 KiB and 16,384 flushes within 1,800 seconds,
with no changes to A, B or Android, no reset test and no retry.”

---

## 2 · Checks and remaining limits

**Confirmed.** Replayed the signed S3 receipt and 721/61/11 station samples
from [runs 28/29/31](S22PLUS_LEAN_RUNS_2026-12-23.md). Run 31 reached
65.7 °C despite periodic samples peaking at 40.7 °C.
[Device ranges](S22PLUS_SERVER6_H0_2026-12-24.md#device-value-audit)
remain applicable. VM-only dirty start permits RECOVER, orphan zero or
first normal inode through inode count, journal start zero or first through
max minus one. No automatic repair fsck.

* [Verified](../../workspace/public/src/platform/base_v2/home_server/archives.py)
  the 21 November InRelease, arm64 index and all 85 packages. Changed
  and missing inputs refused. To fit the loader, repacked sudo
  1.9.16p2-3+deb13u5 for offline installation in C. Kept copyright and
  Korean translations, omitted other translations and documentation.
  Verified scripts, runtime bytes, modes, owners and symlinks.
* [ARM QEMU](../../workspace/public/src/platform/base_v2/home_server/lab.py)
  proved dpkg verification, UID 1000 to UID 0 via sudo, key removal and
  restoration, signed apt, late refusal and a second boot retaining sudo,
  tree and a home file. First boot used 113,140 blocks and 148 flushes.
  Resume used 824 blocks and 34 flushes. Zero pending or denied.
  The earlier isolated update cost three flushes and installing tree and
  dbus-daemon through service readiness cost 178 including other writes.
  Inner systemd reported `/tmp` and `/run/server7` already unmounted.
  RAM verified ext4 release. Read-only fsck passed. A/B package status
  matched. No host NIC or public download.
* [S20+ runs 49–50](S20PLUS_LEAN_RUNS_2026-12-24.md) exposed missing
  TLS links. C has all four. OpenSSL and apt refused the untrusted VM
  chain and succeeded with its throwaway CA. Real g0q RF rejoin, mirror
  access and sustained thermal behavior remain unproved.
* The final carrier passed 20 loader cases, 1,051 aligned copies and
  EL1–3. Lean reader and offline importer relocation passed. Rejected
  34 damaged transcripts, a wrong kernel and
  each one-unit overrun of the signed block, flush or duration bounds.
  Replayed earlier bad selector, missing/full C, changed A, isolation,
  link loss and watchdog receipts. No fresh reset test.

**Run 2 contradicts automatic resumption.** BOOT reloaded. The station reported
`BOTH_LOST`. Its spent route permit prevented another service session.
Download followed 76 seconds after the panic note. A synced disk marker
cannot renew the station handshake. A single lean run covers the original
return and recovery only. Keep cut disabled. A future reviewed RAM-only
SysRq b trigger would enter emergency restart without sync or waiting for
the 15 s guardian threshold, with the watchdog left armed. Reset destination
is unproved. Require separate re-entry design and ordinary dpkg repair.
If Download fails, enter it physically. Preserve the original owner through
BOOT restore and healthy Android closure. Never replay uncertain transfers.

## Useful later

Web checks 2026-12-24. Compared [OpenSSL defaults](https://docs.openssl.org/master/man3/SSL_CTX_load_verify_locations/),
[apt HTTPS](https://manpages.debian.org/trixie/apt/apt-transport-https.1.en.html)
and [hooks](https://manpages.debian.org/trixie/apt/apt.conf.5.en.html) to the VM.
[Other ports](S22PLUS_SERVER6_H0_2026-12-24.md#plausible-leads-unverified-on-this-handset)
and [linux-next CPUFreq](https://docs.kernel.org/next/admin-guide/pm/cpufreq.html)
are leads only. No confirmed g0q erratum.

## Traps seen elsewhere

[Ext4 replay](https://docs.kernel.org/filesystems/ext4/journal.html) cannot
finish [dpkg](https://manpages.debian.org/trixie/dpkg/dpkg.1.en.html).
The earlier VM needed targeted repair. Checked [SysRq](https://docs.kernel.org/admin-guide/sysrq.html)
against 7.2.11 sysrq.c and reboot.c. Run 2 tested panic. Direct restart remains untested.
