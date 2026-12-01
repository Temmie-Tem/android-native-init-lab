# S22+ read-only handoff to the installed Debian init

The prospective SM-S906N FYG8 image boots packaged Debian SysVinit in RAM.
After the second authenticated RAM witness and the original host’s late
permit, the candidate can start the installed SysVinit from read-only
`native_data` as PID 1. A RAM-owned startup table launches one fixed child.
The physical predecessor was the [V22 handset census and healthy Android
return](S22PLUS_MAINLINE_ROOT_DELTA_V22_RUN_2026-12-02.md). The candidate
described here has host and VM evidence only.

## Which files can execute

The kernel retains the V22 SCSI write-deny gate. Its new read-only parameter
returns the device number from the ext4 partition actually mounted, released
and rechecked by the completed census. A failed or frozen worker, unexpected
census, changed six-file digest or refused SCSI command prevents admission.
The RAM observer uses that number to open one RAM-created block node
read-only, checks its size, logical block size, read-only flag and original
4 KiB block digest, and mounts ext4 read-only with journal replay disabled.

The second admission takes place through the actual new mount. It expects
9,080 fixed pathnames and the exact child count of every directory. It
checks archived ownership, modes, link targets and immutable contents.
The declared data-only exceptions include bounded logs and two historical
evidence files. Their presence, type, ownership, size and single-link checks
do not authenticate an earlier boot. The physical marker has the digest
read back during ML069. The modeled disk uses a separate synthetic marker.

The base ext4 mount remains `ro,nodev,nosuid,noexec`. Five checked,
individually bound installed ELF files can execute there: SysVinit, its
interpreter, libc, libselinux and libpcre2. Fresh RAM covers `/etc`, `/run`
and `/dev`. The new root receives read-only binds of proc and sysfs.
The old RAM observer retains both filesystems. The fixed RAM witness
contains no host authentication key.

RAM SysVinit performs its regular re-exec into a static PID 1 transition
program. The program closes inherited descriptors, including SysVinit’s
state pipe, checks the boot deadline, moves the new root into place and
executes the installed init by held file descriptor. A synchronous
failure parks PID 1, leaving the independently armed return child alive.
An early VM trial that kept the state pipe failed to run the new inittab.
Moving proc and sysfs away from the RAM observer also prevented its
post-transition verification. These two failure cases distinguish an
installed executable on disk from an observed handoff.

## Observations and return

On the original connection, the guest delivers the signed kernel census
and a separate signed post-transition record. A positive observation ties
the new root and PID 1 executable device and inode to the preselected
objects. The coordinator checks the live witness peer’s credentials,
parent PID and executable while the peer waits for acknowledgment. The
original observer independently checks PID 1 again and rechecks the
kernel media receipt. The host compares both records to its initial boot
and challenges, checks the census paths and timing, and binds the return
command to both record digests. A negative post or lost witness after the
transition leaves execution unproved. The one-shot recovery child retains
its 555-second fallback. A userspace timer cannot guarantee recovery
from a stalled kernel. Original Android health is a separate physical
measurement.

| Host test | Result |
| --- | --- |
| QEMU arm64, installed init on the complete synthetic ext4 disk, final two-record protocol | Authenticated late witness at 61.109 s. Installed PID 1 and its direct child observed at 70.420 s. The original connection delivered the two-record return ACK and the guest rebooted. |
| Physical marker expected on the modeled disk | Admission refused before re-exec. A signed negative post at 69.915 s still allowed the authenticated return. |
| Altered boot count, one-byte wtmp, changed dpkg status size, extra child under a package directory | Four separate model boots refused the affected row. None reported installed execution. |
| Handset userspace media path with a modeled kernel receipt and modeled first-block digest | A fresh RAM block node, direct read, mount through the held file descriptor and post-exec device check succeeded. The signed positive arrived at 68.597 guest seconds. |
| Actual prospective handset kernel module on an incompatible QEMU board | Module load returned ENODEV. The observer sent two authenticated records, with a negative PID 1 result at 61.283 s. The guest returned. QEMU supplied the network and platform-ready fixture. |
| Wrong root before the switch and synchronous exec failure after switching | Both parked PID 1. Earlier accelerated VM traces recorded the fallback restart call at 555.100 and 555.101 guest seconds. |
| Legacy return nonce on the final two-record VM protocol | Installed PID 1 was observed. The VM refused the stale control with EACCES. The already-armed fallback rebooted the guest 555.358 s after host launch on an unaccelerated clock. |
| Host intake with truncated, cross-boot, reordered-time and changed-path inputs | The original bounded capture retained 29 bytes of a short second frame. Complete malformed or inconsistent evidence could not become a positive observation. |

The successful guests used the floor kernel with a virtio read-only disk.
Their network was a loopback-forwarded virtual NIC. A Samsung Download
arrival, a physical root transition and a subsequent original-Android
boot require separate handset evidence.

## Exact prospective delivery

| Artifact | SHA-256 |
| --- | --- |
| Boot-only AP | `dc6587a27d1bde89feccf4ce9d020b54c471321732a14f52acad5fcc240c7b60` |
| Boot image inside each AP | `c52942c4bc8f85111e6bb5595e4e86dffed95c215521061822c51b3041fe5d5d` |
| Embedded RAM archive | `9987b0f67a7acd2a29b8c0357dc767fa896a31bd20f9bf8f5a7821b64cef24db` |
| Read-only UFS module | `e4b66d51d767cc31e626f8ee192abc4ef7c167d1a0fa261b059fd8004c1bbdb9` |
| Original Android recovery AP | `d2373bf88dda342709440dc3db468f11d80a4593856768a4d8ae402bef215a56` |

The loader qualification covered 20 cases and QEMU entry at EL1, EL2 and
EL3. Two independent packaging directories yielded identical APs containing
only `boot.img.lz4`. Decompressing either member reproduced the same 96 MiB
boot image. The designated Odin accepted both the candidate and original
recovery AP at their final paths in an environment with USB hidden.

Private sources and receipts are under
`workspace/private/outputs/s22plus-installed-sysv-handoff-h0-20261202-1/`.
`handset2` holds the candidate and original-source snapshots. `normal-net2`,
`foreign-net2` and `handset-wrong-board1` hold the final guest exchanges.
The local [candidate qualifier](../../workspace/public/src/mainline/s22plus_root_handoff_h0/qualify_artifact.py)
reconstructs the archive and checks both packaging and Odin receipts.

## Attended owner adoption

The operator selected one physical operation for this exact AP. The
[dedicated profile](../operations/S22PLUS_MAINLINE_RO_PID1_V1.md) now binds
its boot image, original recovery payload and healthy V22 predecessor. The
initial wire uses the 384-byte authenticated Download response plus FDT. The
late exchange retains both raw reports on the same connection. Valid positive
and negative pairs immediately select the two-digest Download command. The
partial-frame test preserved 29 bytes and issued no normal control. A positive
storage census alone cannot set the installed PID 1 outcome.

Independent review covered 116 owner sources and a 152-source terminal backend
with two unchanged resident-worker inputs. The new owner uses one exact
attended task, the original recovery owner and fresh final Android health.
It keeps candidate-only validation out of stopped-owner original-A recovery.
Private task and readiness records are in
`workspace/private/outputs/s22plus-ro-pid1-h0-20261202-1/`. The preparation
and review do not establish a physical installed-root result.

The [completed handset run](S22PLUS_MAINLINE_READONLY_PID1_RUN_2026-12-02.md) records the negative post-transition result and healthy original Android return.
