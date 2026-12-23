# S22+ FYG8 S4 package management and trial slots, 2026-12-24 KST

**Host only, unsealed.** The 30-minute and six-hour builds now use
general Debian package names. No AP was made. The imported
[S3 installer](S22PLUS_DISKROOT_S3_S4_H0_2026-12-24.md) and its approval
remain separate. No live client, phone, runner, contract, AGENTS, sibling
tree or existing delivery was modified. QEMU ran one guest at a time
under vm7.lock, with low scheduling priority and at most six jobs.
Private evidence is in `workspace/private/diskroot5/`. Prior reports
describe the previous, tree-only S4. The following replaces that S4
proposal for future preparation only.

## What works

| Evidence | Result and boundary |
|---|---|
| Real ARM64 apt update | The guest validated the retained Debian trixie main ARM64 InRelease dated 2026-11-21 and its Packages index. Offline file transport using the Debian archive keyring. No trusted=yes, replacement signing key or signature bypass. |
| Real package install | 20 explicit names, 37 archives including dependencies. Checked all 20 installed states and ran nano, tree, htop, curl, strace, cpio and dbus-daemon. Removed tree through the broker. Saved a lab file. On the next boot verified the file, nano and absence of tree, then installed and ran tree again. |
| Other requested packages | Real APT dependency simulations for git, python3-pip, nginx, gcc and vim. None of these five installation payloads was available in the retained signed pool. No network downloads were permitted. Do not count the simulations, the host compiler or the nginx service fixture as installs. |
| Service control | A real retained ARM64 nginx executable served a local readiness request as UID 1000. Graceful stop preceded the next install. The original Debian tree already contains cron. It started in the foreground and stopped under supervision. No minute-long cron job or LAN service reachability claim. |
| Failure | VM-only postinst checked confinement and then exited 42. The broker returned an error, retained the previous selector and completed the ordinary unmount path. Next guest used the real resume operation and audited a clean database with no failed script. |
| Power loss | Killed QEMU during the 37-archive batch at dpkg's Unpacking nano event. Both the pending and last valid markers survived offline journal replay. A forced read-only fsck passed. A subsequent boot made a new trial from the verified previous slot and resume worked. No package was automatically retried. |
| Policy | A real signed wireless-regdb package reached the pre-install hook and was refused before unpack because its payload writes firmware. Unit tests exercised literal names, reserved tokens and limits. |
| Networking | Loaded the full guest nftables transaction. In a separate guest with no NIC, production APT passed CONNECT and TLS SNI through the namespace relay to a simulated station. The incomplete TLS exchange was correctly rejected. Live DNS, CDN access, server certificate and successful HTTPS download still need testing. |

The 20 explicit package names were

```text
nano tree curl bash-completion htop strace cpio iw iputils-ping
dbus-bin dbus-daemon dbus-session-bus-common dbus-system-bus-common
libffi8 libatomic1 libjansson4 libexpat1 libbrotli1 libqrtr1 libqrtr-dev
```

[Pool selection](../../workspace/public/src/platform/base_v2/diskroot/slot_packages.py)
found 187 matching local archives. The host checked the signed index,
each offered archive digest and the guest's independent verification.
InRelease SHA-256
`bfacad4ca61899ce20d4a0d439f29339f66541561b67506364efb88e27dee870`,
Packages.xz
`5b9a010e6730e4019e90fcb81c92ad59f061955890d691b7d111637d3f8d3dab`.
A second search by catalog size and SHA-256 found no further requested
archives in the available local input trees. A pre-existing compiler
on the PC targets a different environment. The nginx executable came
from the server5 archive, SHA-256
`632d83707a73313aafc85c80d8560ea4c945e26d6bd39cb91ff3011603151e1c`.
The test substitutes only that executable path. The board requires
the package's installed executable.

## Operator workflow after S3 and separate approval

Use the matching [S4 client](../../workspace/public/src/platform/base_v2/diskroot/s22)
from the diskroot source directory. It has no effect on the PC's existing
client. Set `S22_SLOT=s4-short` for the attended first trial, or
`S22_SLOT=s4-long` only for a separately authorized six-hour trial.

1. Start `./s22 watch` for server5 time, service readiness and RAM exports.
   Leave that terminal in place. Use `./s22` for the interactive shell
   and the station's fixed Debian relay. Other enrolled clients on home
   Wi-Fi still need that station relay for package downloads.
2. Confirm the banner and prompt identify the trial, initially B when
   S3 has created two identical slots. A RAM rescue prompt is a different
   environment. `./s22 ram` explicitly stays there.
3. Use the following ordinary commands inside the disk shell. These are
   operator examples for a future attended run. Only the supported subset
   listed above was tested offline.

```sh
apt update
apt install nano git python3-pip nginx gcc
nano --version
git --version
python3 -m pip --version
gcc --version
apt service nginx
apt service stop
apt remove nano
```

The logged-in user is lab, UID 1000. There is no sudo path. Installed
programs run directly as lab. `apt upgrade` is a conservative upgrade
within the current trial. The helper accepts literal binary names, with
normal dependency resolution, no arbitrary options, sources, local paths,
versions, package patterns, pin overrides, essential removal or implicit
removal of other packages. No recommendations are pulled automatically.
An unavailable name or blocked dependency can therefore make a transaction
fail. A container-incompatible maintainer script can fail too. The
application does not promise that every main package can operate with
the handset hardware and system privileges withheld.

The service controls are `apt service nginx`, `apt service cron` and
`apt service stop`. nginx serves the trial web directory on isolated
port 8088 and has a /ready response. Only loopback clients inside the
trial can connect. The RAM server5 home-LAN SSH and web service are
separate. Package services are opt-in on each boot. A package operation
first stops the supervised services. Exiting the shell alone leaves the
trial running until the scheduled close.

**To abandon this trial** use `apt rollback` in the disk shell. This
terminates the trial, leaves its data uncommitted and the previous
authenticated slot selected. The failure record is intentional. Expect
the session to disconnect. Never infer authority for another boot.

**To continue after an interrupted package operation** use
`./s22 resume` on the next approved S4 boot with a clean filesystem.
The client waits up to 300 seconds for the control socket. The guest
requires an incomplete prior trial for this operation and reports
the source of the new working copy. It never runs the failed scripts
again or silently picks up uncommitted home changes. The supervisor
prepares the clean copy during boot, independently of the login request.
This is a switch to known-good state, not an in-place dpkg repair.

**After a hard power loss**, a dirty ext4 or missing valid selector still
stops admission. Both directories share one journal. No shell command
can safely bypass that refusal. [The one-command VM recovery](../../workspace/public/src/platform/base_v2/diskroot/slot_recover.py)
operates only on a disposable cut clone, performs offline preen, forced
read-only verification and a resume boot. It is not a physical fsck
capability. A handset with a dirty journal needs separate approved offline
recovery before resume. Keep the original backup and raw evidence.

## Privilege path

* The [client](../../workspace/public/src/platform/base_v2/diskroot/slots/client.c)
  and [broker](../../workspace/public/src/platform/base_v2/diskroot/slots/session.inc)
  parse the same [bounded wire grammar](../../workspace/public/src/platform/base_v2/diskroot/slots/request.h).
  The broker independently checks UNIX peer credentials, message length,
  rights layout and terminal. It constructs argv directly. No evaluation
  of user shell text. The login and package sockets admit different
  operations. Root receives a fresh environment and no client stdin.
* The RAM worker owns the LU, budget, checkpoint key, return interlock
  and signing channel. The trial gets private PID, mount, IPC, hostname
  and network namespaces. Its PID 1 checks the inode after crossing into
  its own mount namespace. The only executable disk view is the trial
  subtree with nosuid and nodev. The previous root, station and RAM
  systemd are outside it. Proc is read-only for this PID namespace, sys
  is empty, dev contains selected character devices and private devpts.
  No hardware nodes, cgroup control mount, system bus or host run directory.
* [Isolation](../../workspace/public/src/platform/base_v2/diskroot/slots/isolate.inc)
  removes supplementary groups, disables privilege gain, drops capabilities
  from both the bounding set and current credentials, and filters system
  calls including new namespaces, mount, chroot, tracing, BPF, modules,
  wall-clock changes, keyring, reboot and raw system log access.
  Executed maintenance programs keep only CHOWN, DAC_OVERRIDE, FOWNER,
  FSETID, SETGID and SETUID. The trusted supervisor retains KILL solely
  in its current credentials until exec, so it can signal nginx and the
  shell after UID change. The VM-only failing postinst measured the
  reduced bounding set, seccomp mode 2, no-new-privileges 1, no physical
  NIC or privileged devices and no RAM root or key paths.
* [Package policy](../../workspace/public/src/platform/base_v2/diskroot/slots/inside.sh)
  uses read-only policy and keyring, a private index location, exact
  name lookup, solver simulation and plan checks. Negative pins are
  backed by a dpkg pre-install hook examining actual package names,
  sections and tar paths, including dependencies. Kernel, initramfs,
  bootloader, firmware and automatic upgrade changes are blocked. Some
  ordinary packages also ship boot hooks, so full upgrades can be held.
  A scan of the retained pool flagged eight payloads, including kmod,
  systemd, udev and wireless-regdb. Rejecting unrepresentable archive
  paths is conservative. This checks package payloads, not arbitrary
  semantics of all scripts. The trust boundary is Debian-signed code
  running inside the constrained trial. The kernel gate independently
  denies other LU writes, discard and firmware commands.
* Only the [fixed relay](../../workspace/public/src/platform/base_v2/diskroot/slots/egress.inc)
  retains an outer network context. It chroots into an empty RAM
  directory, drops to UID 42, discards inherited descriptors and accepts
  at most four active workers. The slot has only loopback. A local alias
  of the pinned peer permits numeric-address resolution with glibc
  AI_ADDRCONFIG. No veth or external default route. The relay receives
  one inner listener and can connect only to the station's TCP 3143
  listener during package operations. The guest firewall restricts
  acquisition to that UID, peer, interface and port. The PC checks
  active session, source, CONNECT destination, port, DNS addresses
  and TLS server name. It does not terminate TLS. Only deb.debian.org
  on HTTPS, trixie, trixie-updates and trixie-security, main, arm64.
  Guest apt verifies certificates, archive signatures, dates, validity
  and hashes. No plaintext repository, redirects or guest DNS. The
  relay cannot enforce encrypted URL paths. The read-only sources do.
* [Services](../../workspace/public/src/platform/base_v2/diskroot/slots/daemon.inc)
  run as direct children of the trial supervisor. nginx uses UID 1000,
  foreground mode and SIGQUIT. cron uses foreground mode and SIGTERM
  as constrained slot root. Wait for the exact child and verify status.
  After five seconds without a clean stop refuse promotion. PID namespace
  exit disposes of descendants. A forced exit can interrupt a cron job.
  policy-rc.d returns 101 for standard start requests during installation.
  RAM systemd continues to manage RAM services only. No delegated
  systemd manager, user bus or automatic enabling of disk units.
* Per-process address space is limited to 768 MiB, open files to 512,
  core size to zero. The application has one interactive shell at a
  time. These limits do not impose an aggregate disk workload cgroup
  or make untrusted fork-heavy software safe. Parent monitoring, the
  finite command gate and the hardware return have independent roles.

## Slot transitions, durability and write limits

[The slot supervisor](../../workspace/public/src/platform/base_v2/diskroot/slots/service.inc)
always begins from the verified post-S3 identity, the original nonce,
a clean internal journal, the original source inventory and the held
LU0 partition descriptors. Both S3 copies must verify on first admission.
The first closed record designates A. B is already a verified duplicate,
so the first run does not recopy it. Thereafter the authenticated closed
record selects the previous good directory. The other letter receives a
fresh copy for this trial. The original 131-package tree is never a
writable slot.

* Before exposing the trial, sync the pending marker, its directory and
  the filesystem. Previous incomplete markers, abandoned copies and
  displaced inactive directories are renamed to distinct retained names
  without replacement. No recursive deletion. Repeated trials therefore
  require space monitoring and a future deliberate cleanup policy.
* The [copy](../../workspace/public/src/platform/base_v2/diskroot/slots/copy.inc)
  walks only a quiescent authenticated source. Preserve ownership, modes,
  symlinks, internal hard links, contents and entry mtimes. Never follow
  symlinks out of the tree. Compare logical digests of source and copy
  before use. The stable checkpoint also binds physical inode identity,
  the selected role, source plan, nonce, seed, journal mapping and full
  slot digest. The slot root itself binds mode, root ownership and inode.
  Inode numbers and directory allocation sizes are not portable copy
  requirements.
* A failed child, operator rollback or missing clean shutdown before
  publication leaves the old selector. The discarded trial is never
  automatically resumed as root. A successful trial must exit the
  namespace, audit, sync, hash, write and fsync a new authenticated
  selector, rename it over the old record and sync the parent and
  filesystem before clearing pending. The commit point is the atomic
  selector publication, not the later console receipt. A cut after that
  point may leave the new verified selector together with pending.
  Treat absent release evidence as uncertain even if the disk looks good.
  A crash during first selector creation can require RAM investigation.
  No anti-replay guarantee against replacement of the entire medium.
* Ordered ext4, barriers, nodiscard, noinit_itable and ordinary unmount
  remain unchanged. Exclusive reopen, flush, driver closure, restored
  RO and a second authenticated slot check precede success. The old
  selector isolates package failures, not physical corruption of the
  shared ext4 or controller cache. A forced watchdog return can interrupt
  unmount. Do not run an automatic repair or repeat the original write.

**Upgrade test.** The current signed pool contains a real zlib1g upgrade
from `1:1.3.dfsg+really1.3.1-1+b1` to
`1:1.3.dfsg+really1.3.1-1+deb13u1`. For this offline test only,
preferences held the other installed packages because their complete
upgrade payloads were unavailable. One successful upgrade closed normally.
Separately, from an authenticated A, the VM copied A to B, updated B,
compared the installed version, requested rollback, then used resume
on a new boot. The previous version was present and the audit passed.
This tests a real version transition and one failed trial. It is not
a successful distribution-wide upgrade. The board has no fixture pins.

| ARM64 UFS operation | Written 4 KiB blocks | MiB | LU0 flushes |
|---|---:|---:|---:|
| Signed update, 20 named installs, 37 archives, service test and removal | 66,539 | 259.92 | 1,724 |
| New copy, repeat boot, nginx request, stop, tree reinstall | 110,627 | 432.14 | 56 |
| Successful single-package upgrade | 46,633 | 182.16 | 73 |
| A to B copy, upgrade, reject B | 103,240 | 403.28 | 71 |
| Resume after intentional postinst failure | 56,846 | 222.05 | 25 |
| Resume after cut and offline replay | 56,932 | 222.39 | 27 |
| Resume after rejected upgrade | 56,801 | 221.88 | 25 |

The [driver](../../workspace/public/src/platform/base_v2/diskroot/slot_driver.py)
counts at submission, including metadata, journal and repeat filesystem
traffic. For 30 minutes allow **4 GiB**, 1,048,576 blocks, with a soft
stop at 3 GiB. A maximum 2 GiB regular-file source plus the measured
260 MiB batch leaves roughly 764 MiB before the soft stop for extra
index and metadata traffic. For six hours allow **8 GiB**, 2,097,152
blocks, soft stop at 6 GiB. This permits more index refreshes, package
churn, home writes and daemon logs. The ceiling is independent of
available capacity and is not a forecast of actual writes or NAND wear.
Both retain **16,384 flushes**, with soft stop at 12,288. The batch
used about 10.5 percent of the hard flush cap. The half-second counter
poll can overshoot a soft limit. The kernel does not extend a window
for teardown. Reaching a hard limit can leave a dirty filesystem.
A successful final slot must also fit the digest bounds. Neither budget
authorizes unrestricted disk growth.

Stop starting package work or services 660 seconds before scheduled
return. A process alarm is set to 300 seconds. Descendant cleanup relies
on the PID namespace and parent deadline, not the alarm alone. Begin
normal close five minutes before return. Retain the emergency interlock
and short safety-limited guardian wait. A hang, thermal limit, loss of
supervision or a high-water stop can leave pending. No hard guarantee
of a clean unmount in those cases.

## Startup diagnosis and the real-device rule

The carrier report is in the main worktree at commit `ba03f8dd56`,
`docs/reports/S22PLUS_NCM_CARRIER_H0_2026-12-24.md`. Its finding is
**no saved authenticated Wi-Fi route request on run 26**, before guest
USB network open. Slow association is plausible. The logs do not
distinguish association, DHCP, station process delay or a lost request.
A proven late association was not recorded.

[Board integration](../../workspace/public/src/platform/base_v2/diskroot/slots/station.py)
applies the exact ncm-preroute diagnostics patch with zero fuzz to each
fresh server5 board. It records the station start, acknowledged stages,
station completion, route send, permit and guest network open. The init
hunk shifted by one line. The report's two retries at roughly two and
six seconds concern a USB gadget notification. That kernel change is
separate and was not applied here.

The [new Wi-Fi change](../../workspace/public/src/platform/base_v2/diskroot/slots/association.sh)
is one conditional request on the fifth failed match poll, about four
seconds after polling begins if status calls are fast. Only one
unambiguous DISCONNECTED or INACTIVE state permits reassociation.
Skip scans, handshakes, completed or mismatched connections and
unknown states. Record command failure or a reply other than OK.
The original identity, security, lease, gateway and final AP checks
remain. No duplicate route datagram, DHCP restart, device reset, extra
watchdog progress credit, grant renewal or timing extension. A blocked
status command can still consume the existing deadline.

For **every retained or new check**, distinguish the legal ABI from
local safety policy, replay real operands where present, and record
name, observation and expected value or limit on refusal. Missing
operands remain unknown. The [prior gate table](S22PLUS_DISKROOT_S3_S4_H0_2026-12-24.md#device-value-audit)
applies to unchanged identity, geometry, ext4, nonce, permit, health
and UFS completion checks. The following covers the changes.

| Family | Legal domain, narrower policy and replay |
|---|---|
| Physical startup | Authenticated route packet 96 bytes, effective board interval [32,000, 85,000) ms, 32-byte reply before 90,000 ms. Rechecked 24 signed route requests through run 27, ranging from 40,159 to 49,841 ms. A universal 47 s cutoff would reject a real value. These times do not reveal individual supplicant states. Thirty BusyBox shell cases covered unknown and duplicate states, failure replies, 44/45 polls and retry count 0 or 1. |
| Health and storage | Replayed 122 signed rows from runs 25 and 27. SOC 99–100 percent, battery 32,200–34,400 and CPU 40,700–44,400 millidegrees, max gauge age 301 ms. The 16-bit raw SOC replay retains saturation including 100.01 percent. The S2b and cold records still verify. SCSI GOOD is judged with result and residual without requiring a zero sense length. RO observation 7, 4, 7 in each writable trial. No exact command count or first-write millisecond check. Sub-second freshness inputs absent from the records remain modeled. |
| Names and privilege | Debian binary names have at least two characters, start alphanumeric, then lowercase letters, digits, plus, minus or period. The wire allows 1–64 names and at most 2,048 total argument bytes including terminators. [Decoder test](../../workspace/public/src/platform/base_v2/diskroot/slots/check_request.c) accepted all 131 installed phone-tree names and 68,200 signed index names. Malformed names, truncation, unrecognized operations and 65 arguments refused. UID 1000 login, acquisition UID 42 and required files checked on the restored root. These UIDs are image policy, not Debian constants. |
| Slot and filesystem | Source checks use the authenticated S3 plan. The logical walk allows 2 GiB regular data including repeated hard-link encounters, 180,000 scanned names including dot entries, depth 128 and 1,024 distinct multiply linked files. 120 s for a digest, 180 s for a copy walk. No special files or nonempty regular/directory xattrs. Require at least 10 GiB available and 100,000 free inodes before opening. S1 measured 49,669,731 available 4 KiB units and 3,128,337 free inodes. These limits are policy. A valid Debian package can exceed them. Actual S3 contents and post-install headroom are pending. |
| Services, shutdown and budgets | UID transition, successful and failed status codes, five-second stop window, forced rollback, kernel block caps, expiry and flush edge cases tested on generated code or ARM models. Lower-level tags are 0–31 for this controller profile. Host fixtures passed the three actual gate budgets, 78 UFS tests and the existing freshness threshold tests. No phone service timing or workload-rate proof. |

The guest retains the signed v4 first failure with stage, check, measured
value, expected value and sampling masks. Client-side diagnostics include
invalid grammar, UID, clock, package window, plan and forbidden payload.
Some old composite predicates report only a failed Boolean or errno.
A script may report a finer reason on the terminal than the signed
apt_exit code, and an invalid socket envelope can terminate without a
full diagnostic. A hard stop can lose the final record. Thus raw
per-subcheck measurements are **not complete**. The physical records
also lack the new package, namespace and retry operands. The VM results
must not be substituted for those observations.

## Review and reproduction

**Independent privilege review PASS after two blocking fixes.** Originally
the supervisor lost the right to signal UID 1000, and a package-name
filter missed firmware inside wireless-regdb. Repaired bounding versus
current credentials, exact wait/status checks, known boot package families
and the actual payload hook. The reviewer confirmed both using source
and retained ARM64 results. Capped simultaneous relay workers and bound
the compiled peer to the actual firewall donor. The later local-address
fix was tested separately. The verdict covers the privilege changes,
not activation, hardware, independent power-cut safety or unrestricted
application compatibility.

Useful reproduction points in the diskroot source directory are
`slot_packages.py`, `slot_suite.py batch s4-short`, the failure, firmware,
upgrade, reject, cut and resume modes, `slot_recover.py CUT_DIRECTORY`,
`slot_checks.py`, `slot_replay.py WRITER COLD`, `slots/station.py`
and `slot_board.py` without a run argument. Use the same private
inputs, nice scheduling and vm7 lock. The [VM harness](../../workspace/public/src/platform/base_v2/diskroot/slot_suite.py)
uses the actual ARM64 client, broker and ufshcd over PCI UFS with a
synthetic station, accelerated admission and modeled end of service.
It checks exterior regions against the seed. The failing local .deb
and direct fixture injection exist only in the VM. The guest's real
postinst confirmed the confinement checks before deliberately failing.
The offline signed pool was used for functional package tests.
Clones were disposable. Keep primary logs and hashes in the private
tree. Earlier attempts caught a private fixture directory mismatch,
invalid local package build directory permissions, a test vector length
error and the glibc numeric proxy issue. Each affected case was rerun.

The two final unsealed inputs reside in the private
`diskroot5/preflight-u79igc_y/` directory, each with 839 entries.
Both fit the 24,031,232-byte ceiling. Readback confirmed matching
drivers, init, policy, station changes and absence of VM-only packages.
Temporary identities deliberately cannot bind to the phone.

| Input | Bytes | SHA-256 |
|---|---:|---|
| s4-short/unsealed.zst | 22,696,700 | `21d2d2ae8d0a152463d131f3ab0ae1ee11af2adf91e345f026ad2b2746894d47` |
| s4-long/unsealed.zst | 22,696,922 | `afe3517ca1ce4e3cef9294682a9e91143e73d860725d2e2886fb297b2b96c165` |

**After S3** require a verified successful signed S3 release and healthy
original closure. Generate fresh board inputs from the real post-map,
preserve one checkpoint key across both builds, qualify the appropriate
duration reader, loader, exact BOOT AP, firewall and complete RAM startup.
Confirm station host identity and clock. Test the attended short build
first. No claim of a combined 30-minute or six-hour physical soak.
Do not launch over any existing owner. A missing or ambiguous prior
release requires deliberate recovery assessment.

## Proposed separate operator approvals

These are separate guest storage permissions under the
[lean contract](../operations/S22PLUS_LEAN_CONTRACT.md). An attended
original BOOT restoration and health check are required after each
attempt. No autorun, general disk repair, automatic cleanup, other LU
or Android filesystem access is included.

**30 minutes**

> Outside the lean runner, I approve one attended 30-minute S4 boot on my FYG8 S22+ with server5 and home-LAN SSH, allowing the guest to copy the verified Debian slot, retain displaced trials, update package lists, install, remove, upgrade and run permitted signed Debian main packages and services, save lab files and commit or roll back the trial only in LU0 entry 41 native_data, preserving the original files, nonce and previous good slot, within 1,048,576 written 4 KiB blocks including ext4 and journal traffic and 16,384 LU0 cache flushes in one 1,800-second window, followed by original BOOT restoration and health verification, with no kernel, bootloader, firmware or initramfs packages, other partition writes, retry or filesystem repair.

**Six hours**

> Outside the lean runner, I approve one attended six-hour S4 boot on my FYG8 S22+ with server5 and home-LAN SSH, allowing the guest to copy the verified Debian slot, retain displaced trials, update package lists, install, remove, upgrade and run permitted signed Debian main packages and services, save lab files and commit or roll back the trial only in LU0 entry 41 native_data, preserving the original files, nonce and previous good slot, within 2,097,152 written 4 KiB blocks including ext4 and journal traffic and 16,384 LU0 cache flushes in one 21,600-second window, followed by original BOOT restoration and health verification, with no kernel, bootloader, firmware or initramfs packages, other partition writes, retry or filesystem repair.

## External evidence

All public references below were checked **2026-12-24 KST**. That is
the observation date for undated and moving pages. Dates and commits
shown identify fixed sources. Search results and documentation were
treated as untrusted evidence. No web code or binary was installed.
Where direct lore results were unavailable, the list mirrors are
identified by their URLs.

### Confirmed in the local implementation or VM

* [Debian policy, package fields](https://www.debian.org/doc/debian-policy/ch-controlfields.html),
  [apt-get for trixie](https://manpages.debian.org/trixie/apt/apt-get.8.en.html)
  and [apt.conf](https://manpages.debian.org/trixie/apt/apt.conf.5.en.html)
  inform the name grammar, solver interface and actual pre-install
  callback. Compared against the complete retained index, actual
  command lines and the signed firmware rejection. The local cap on
  names is separate from the Debian grammar.
* [apt-secure for trixie](https://manpages.debian.org/trixie/apt/apt-secure.8.en.html)
  describes archive authentication. Compared to the retained release,
  verified package hashes and guest update. Signatures do not constrain
  the effects of maintenance programs. [Debian maintainer scripts](https://www.debian.org/doc/debian-policy/ch-maintainerscripts.html)
  and [dpkg states](https://manpages.debian.org/trixie/dpkg/dpkg.1.en.html)
  explain why a failed configuration can leave partial state. Verified
  with the deliberate exit, cut and [previous interrupted service work](S22PLUS_RESIDENT_APT_RETENTION_QEMU_2026-12-04.md).
* [Linux seccomp filters](https://www.kernel.org/doc/html/latest/userspace-api/seccomp_filter.html)
  and [network namespaces](https://man7.org/linux/man-pages/man7/network_namespaces.7.html)
  were compared with the 7.2.11 build configuration and ARM negative
  fixture. The retained kernel enables network and PID namespaces,
  seccomp filters and cgroups. The capability behavior was checked
  against local security/commoncap.c and the executed postinst.
  The networkless proxy failure is a concrete reason to test actual
  acquisition, beyond an nftables parse.
* [Debian invoke-rc.d](https://manpages.debian.org/trixie/init-system-helpers/invoke-rc.d.8.en.html),
  [cron](https://manpages.debian.org/trixie/cron/cron.8.en.html) and
  [nginx process control](https://nginx.org/en/docs/control.html)
  were checked against the helper, foreground starts, local HTTP response
  and stops. [systemd.exec](https://freedesktop.org/software/systemd/man/latest/systemd.exec.html)
  was compared to the server5 service boundary only. No second
  systemd instance or host control socket was tested.
* [Ext4 mount behavior](https://cdn.kernel.org/doc/html/latest/admin-guide/ext4.html)
  matches the ordered and noload paths. Journal recovery was observed
  in the VM. [Automatic Boot Assessment](https://systemd.io/AUTOMATIC_BOOT_ASSESSMENT/)
  is a useful model for rollback decisions, compared to our one-trial
  selector. No EFI or bootloader counting feature was imported.

### Plausible, unconfirmed on this phone

* [Android common brcmfmac d0291f71](https://android.googlesource.com/kernel/common/%2B/d0291f712a37d9075856822b50178f6d300ab590/drivers/net/wireless/broadcom/brcm80211/brcmfmac/cfg80211.c)
  was compared to local connection and disconnect handling, the
  [stock receive comparison](S22PLUS_WIFI_STOCK_COMPARE_H0_2026-12-23.md)
  and [completion model](S22PLUS_WIFI_COMPLETION_RECHECK_H0_2026-12-17.md).
  A firmware stall is possible. No run 26 association or DHCP capture
  identifies one. The [under-load failure](S22PLUS_WIFI_UNDER_LOAD_H0_2026-12-23.md)
  shows how a deliberate shutdown can itself remove USB.
* [Linux-next f07317a8, 2026-09-09](https://kernel.googlesource.com/pub/scm/linux/kernel/git/next/linux-next/%2B/f07317a8d57f382ec505597816271dd72ffa20c7)
  narrows Qualcomm lane-clock operations. The retained implementation
  uses the broader list. [S22 r0q UFS, 2025-10](https://lkml.iu.edu/2510.1/05925.html)
  and [S20 FE, 2025-08-15](https://lists.openwall.net/linux-kernel/2025/08/15/1340)
  offer board comparisons only. No clock, PHY or regulator values
  were transferred from another model.
* [LineageOS r8q](https://lineage-wiki.mainlining.org/devices/r8q/variant2/),
  the [Tab S8+ port](https://github.com/aaronsb/sm-x800-linux) and
  [Tab S8 port](https://github.com/kubierend/sm-x700-linux) were checked
  against our model and boot layout only. The earlier
  [S20, Note20, Tab S7 and vendor comparison](S22PLUS_DISKROOT_H0_2026-12-24.md)
  found no matching FYG8 trace or transferable durability proof.

### Contradicted or insufficient

* Run 26 never supplied the authenticated route request. The new diagnostic
  does not establish a late Wi-Fi start retrospectively. The original
  [USB-first experiment](S22PLUS_V2_EARLY_USB_02_RUN_2026-12-16.md)
  used different ordering. A lost NCM notification cannot alone explain
  a missing earlier route record.
* A 131-entry installed-status count survived the full transaction cut
  in both directories. That cannot prove that unpacked files or triggers
  are clean. A new session must use the authenticated previous slot.
  Successful preen alone is insufficient. A controller power loss and
  damaged flash were not simulated.

## Useful later

* [Upstream ARM64 errata](https://kernel.org/doc/html/next/arch/arm64/silicon-errata.html)
  and [Asahi boot staging](https://asahilinux.org/docs/alt/boot-process-guide/)
  are references for revision checks and independent recovery. Compared
  to existing kernel notes and BOOT structure only. No matched erratum.
* [Droidian root images](https://docs.droidian.org/info/rootfs/) and
  [postmarketOS fsck ordering, 2024-06-18](https://gitlab.com/postmarketOS/pmaports/-/merge_requests/5238/reports)
  are useful for a future recovery design. Unlike independent volumes,
  the current two directories require the same journal to be sound.
  No peer hardware test.

## Traps seen elsewhere

* [Mobian FAQ](https://wiki.debian.org/Mobian/FAQ) describes boot-space
  and initramfs update problems. Compared to the kernel-package exclusion
  and sole BOOT restoration path. Never allow a normal package transaction
  to manage this boot chain.
* [Tab S7+ WriteBooster report, 2026-12-24 observation](https://lkml.iu.edu/2612.2/18831.html)
  highlights repeated unsupported reads. Compared against the retained
  vendor and upstream exclusions. No new device-management write,
  discard, cache mode or WB operation was admitted.
* A package can install boot hooks despite an innocent name. The local
  wireless-regdb refusal and provider checks are stronger evidence for
  this policy than a package-name blacklist alone. Keep negative fixtures
  when changing the package set.
