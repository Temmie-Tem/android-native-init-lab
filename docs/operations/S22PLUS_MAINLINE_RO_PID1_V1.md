# S22+ FYG8 read-only installed PID 1 handoff

Status: **REVIEW_GATED_CAPABILITY**

This profile covers one attended 1,800-second Android-origin operation on the
operator's SM-S906N/g0q FYG8. Its predecessor is the closed V22 path census
with receipt starting `d41dc8eb5ab3`. The only candidate is boot-only AP
`dc6587a27d1bde89feccf4ce9d020b54c471321732a14f52acad5fcc240c7b60`.
The only rollback payload is the original boot-only Android AP
`d2373bf88dda342709440dc3db468f11d80a4593856768a4d8ae402bef215a56`.
Both qualified with the designated Odin. The new owner uses the existing
[attended mainline transport](S22PLUS_MAINLINE_RAM_V1.md), original Android
final-health checks and consumed-candidate registry. It requires a fresh
exact single-operation grant, usable physical Download and continuous
attendance. The fixed owner directory is `s22plus-ro-pid1-h0-20261202-1`.
The V22 operation stays consumed. Series, reentry and candidate replay are
outside this profile.

The RAM observer retains the [route and recovery](S22PLUS_MAINLINE_UFS_ROUTE_V1.md)
sequence through two authenticated same-boot RAM witnesses, the 60-second
floor and the fixed late permit. The exact read-only kernel module
`e4b66d51d767cc31e626f8ee192abc4ef7c167d1a0fa261b059fd8004c1bbdb9`
performs the V22 census behind the resident SCSI write-deny gate. Only a
complete matching release, first-block reread and kernel partition receipt
can supply the device number of LU0 partition 41 for the one namespace-visible
read-only, noload ext4 mount. The RAM observer checks device identity, capacity,
4 KiB geometry, first-block digest and mount flags. The exact image may verify
the 9,080-row tree, expose the five qualified installed ELF files on individual
read-only executable binds, overlay the minimal startup configuration and
witness in RAM, and re-exec packaged SysVinit as host PID 1 on that root.
The base mount remains read-only, nodev, nosuid and noexec. The fixed child,
the original RAM observer, held inodes and the kernel media receipt establish
the post-transition evidence. The approved image contains the fixed 510-second
transition cutoff. It permits no ext4 writes, journal replay, persistent
installation, Wi-Fi, SSH or trial extension.

The host receives the 4,276-byte kernel result and the 216-byte post-transition
record in sequence on the original connection. It preserves both raw captures,
rederives them against the original challenges, validates the witness and
module timing, and compares positive observations with the selected census.
Immediately after a verified pair, including a valid negative post, it requests
Download on that connection with the digest of both record hashes. Only a
positive post proves installed PID 1. Truncation, wrong boot or invalid
authentication cannot select normal control. The already armed 555-second
child and bounded original-owner Android recovery remain available on failure.
Uncertain control or transfer never replays. Only the original A and a fresh
rooted Android health receipt can close recovery. If hardware stops responding
the operator remains available for the existing physical Download fallback.

The scope closes upon consumption and recovery of this operation. A subsequent
candidate needs its own applicable contract and grant.
