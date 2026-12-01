# S22+ mainline Debian root transition and read-only census

On December 1 the operator selected a physical root transition followed by
authenticated Wi-Fi SSH from a second LAN machine. The latest physical UFS
experiment replayed the native_data journal and read back marker sequence 1.
It checked six installation files. The installed filesystem after that run is
the subject of the first new census. [ML069 physical result](S22PLUS_MAINLINE_ML069_UFS_NATIVE_WRITE_PASS_2026-11-29.md)

## Installed PID 1 in QEMU

An ARM64 virt guest booted the retained ML066 floor Image (SHA-256 beginning
`5139aab5`) and a fixture-only virtio block driver. The hypervisor exposed the
historical P463 synthetic ext4 partition read-only. Initial RAM userspace
mounted it with `ro,noload,nodev,nosuid`, checked the installed
`/usr/sbin/init` against its archived SHA-256, supplied a RAM inittab with
one observation child, moved the virtual filesystems, and invoked
`switch_root`. The child verified its parent PID was 1, the executable's
device and inode matched the installed init, the PID 1 root and guest root
had the same identity, and the read-only ext4 root mount had the device number
of the fixture disk. A deliberately wrong init digest stopped the other boot
before the transition. The installed default rcS and runlevel 2 services
remain outside this witness.

In a third guest the original recovery child and arming code ran before the
root switch. Its initial challenge completed at 23,477 ms of guest BOOTTIME.
The observer parent exited, closing its end of the socket. After the installed
PID 1 witness, the surviving child issued ARM64 reboot syscall 142 with
`RESTART2` and argument `download` at 555,101 ms. QEMU terminated on restart.
The VM used an accelerated guest clock, a synthetic platform-ready result,
and serial tracing just before the real syscall. The Samsung Download endpoint,
Odin transfer and original Android boot require the handset.

## Current-root measurement prototype

The reference table contains 9,007 archive members, including 8,175 boot
inputs. An independent userspace comparison in the guest found three metadata
differences against the original archive in the P463 fixture. They were the
dpkg status and status-old files, and wtmp. All 8,175 boot inputs matched.
The full guest walk counted 9,074 entries.

The handset module was cross-compiled using the V19 read-only configuration,
the V18 SCSI write barrier and the clean first-block digest from ML069. Its
kernel mount stays private with `ro,noload,nodev,nosuid,noexec`. It performs
the original six reads and then compares file types, modes, ownership, regular
file sizes and SHA-256 digests, and symlink targets. It enumerates names under
each matching directory and the one implicit parent in the archive,
`var/lib/lab`. It counts unlisted names without descending into unlisted
subtrees, apart from that fixed parent. It releases the mount and checks the
first block through the existing V19 path. The prototype produces counts.
They do not authorize executing any measured file.

The same scanner ran on the floor kernel in QEMU. The altered case used a
separate sparse clone with only the executable mode of the installed init
changed. Both virtual disks were read-only during the guest test.

| ARM64 fixture | Rows compared | Matched | Changed | Missing | Boot rows differing | Unlisted names encountered |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Retained P463 fixture | 9,007 | 9,004 | 3 | 0 | 0 | 63 |
| Changed init permission | 9,007 | 9,003 | 4 | 0 | 1 | 63 |

Both scans saw 9,070 names in 1,006 directories. The count of 63 includes the
implicit directory itself. The VM exercises the comparison function. It
supplies a virtio disk and a mounted root in place of the physical UFS
controller, partition binding and exclusive release. The physical candidate
must retain those checks. The four entries accounted for by the difference
between the full walk and the kernel name count were outside the enumerated
directory set.

Independent review identified two missing time checks after blocking
operations. The corrected module rechecks guest BOOTTIME before each directory
enumeration and before reading a symlink target, reports timeout separately
from a count overrun, and releases acquired references on either path. Both
fixture results above are from the corrected build. An I/O already underway
may complete after the deadline.

## Physical readiness

The existing V19 reader requires the pre-ML069 dirty first block. V20 enables
a persistent marker write. The proposed read-only census uses a separate
report tag and a deny-write build. The isolated implementation at `1f7a6df35b` was brought into the selected
main checkout at `9a1a2de708`. The operator selected the existing checkout
with common-details digest beginning `eb900a8b`. The subsequent independently
reviewed amendment scopes the first physical operation to the canonical
read-only AP described below.
Full installed-root admission must account for expected package changes,
unlisted startup inputs and execution-relevant metadata before installed code
runs. The SSH stage follows physical PID 1 and original-Android recovery.

Private evidence is under
`workspace/private/outputs/s22plus-mainline-debian-root-5a-h0-20261201-1/`.
`virt-tree.log` and the matching serial traces record the two switch cases.
`kernel-vm-2.log` records both kernel comparisons. `switch-timer.serial` records the arm, the PID 1 witness and the reboot syscall in order. The reviewed scanner source
hash is `ac2c64743d837ec4a6905473167191cbea0028e48d15e014840d10150765e483`.

## Offline delivery and result checks

The integrated V21 result has 106 fields. The producer keeps the census errno
separate from the original six-file read and release outcomes. The host checks
the authenticated envelope and bounds counters against the visited prefix of
the pinned comparison table. A VM scan with a 10 ms deadline timed out after
32 rows, 4,689 bytes and 8 directories. Its counters decoded as incomplete
with recovery available. A claimed complete comparison with zero hashed bytes
was rejected. The independent review confirmed the correction. All 49 focused
checks passed, including the original V19/V20 cases and a compiled check
that rejects the V20 write flag with the V21 census flag.

The two packagings of the integrated candidate AP had SHA-256
`af4be94ba9b292ce294299cd887b2d7ec5882c158247ceeefba69dbb42421867`.
The loader passed its host qualification and QEMU exception-level checks.
The pinned Odin parsed both the candidate at its delivery path and the original
Android rollback at its own path in a USB-isolated namespace. Each reached
the expected missing-device result after accepting the MD5. The receipts are
in `odin-final-census/verified.json` and `odin-final-android/verified.json`
under the private evidence directory above.

An offline filesystem walk accounted for the P463 fixture's 67 additional
entries. Of those, 52 belong to the historical hello package installation.
All 54 package rows, including the two pre-existing dpkg files, matched their
recorded type, size and digest where applicable, ownership and permissions.
The other 15 names include the three installation witnesses, lost+found,
the implicit lab directory and runtime files. Five retained producer files
matched their expected contents. These facts describe the fixture. The first
handset measurement still needs to establish which changes persisted.


## Main-checkout preparation for the first attended census

The normal pre-transfer reproduction check rejected the isolated AP because the
recorded compiler invocation used a different source directory. The original
manifest and its refusal were retained. A fresh key and build from the selected
checkout passed the same reproduction, byte joins, loader checks and isolated
Odin preflight. Candidate and rollback both passed at their delivery basenames.

| Item | SHA-256 |
| --- | --- |
| Canonical census AP | `377b50641bf5bcda2ca56579fdc047be5c83ebebfeddc9056f755f222acd5f7a` |
| Original Android rollback AP | `d2373bf88dda342709440dc3db468f11d80a4593856768a4d8ae402bef215a56` |
| Reviewed V21 capability | `d9a864f887e213d478abb0814bac904fede18600db3305b4fe8b12ef87fd6aa6` |
| One-operation task | `5134fb63e55c1c4703ffdaf05fc5ce54d74baf956b09778d32e8f74cdbea6560` |

The independent reviewer checked the 101 capability sources, the 152-source
terminal backend with unchanged resident workers, the original-A predecessor,
and the actual compressed package and reproduced observer. The normal
validator rejected the former isolated AP. The v88 bridge uses the existing
fixed D0 readiness and the finite attended owner. The kernel write window,
series entry and execution of installed programs are outside this operation.
The predecessor is the closed Wi-Fi internet trial. The exact task, proposal
and readiness receipts are in
`workspace/private/outputs/s22plus-installed-root-census-h0-20261201-1/`.

The v88 backend completed the foreground D0 check. The task validator
rederived the exact rooted original-Android health and verified freshness
against the readiness journal. Receipt `075021f0…` records zero controls and
zero partition transfers. This is pre-grant evidence for the single census.
