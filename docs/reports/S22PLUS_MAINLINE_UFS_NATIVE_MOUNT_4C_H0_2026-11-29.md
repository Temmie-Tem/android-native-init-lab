# S22+ UFS step 4c (H0): read-only native_data mount, report V19, adoption, ML067 preparation

Status: **adopted (v77, `94d1c95725`); capability-12 frozen; ML067 run
2026-11-29, `PASS_MAINLINE_UFS_LINK` / `ANDROID_CLOSED_HEALTHY`
([ML067](S22PLUS_MAINLINE_ML067_UFS_NATIVE_MOUNT_PASS_2026-11-29.md)).**
This record itself is host-only. The operator chose `native_data` as
the 4c target in the approved
[step-4 design](S22PLUS_MAINLINE_UFS_UPSTREAM_DRIVER_DESIGN_H0_2026-11-28.md)
(question 4, 2026-11-28). On 2026-11-29 they asked for 4c ("4C 진행하자")
after [ML066](S22PLUS_MAINLINE_ML066_UFS_UPSTREAM_HANDOVER_PASS_2026-11-29.md)
closed PASS.

## What 4c runs

V19 is the ML066 composite (`g0q_ml030.ko`) built with `G0Q_NATIVE_MOUNT`.
The floor Image, the gate, the overlay, the shutdown rule and the 150-second
budget are unchanged. After a successful 4b read, the same worker runs
`g0q_native_mount.h`. Each step starts only while the budget is still open.

1. **GPT.** The GPT digest just read must be `a0de4421…`.
2. **Partition.** `/dev/<LU0 disk>41` must be entry 41 of the same disk, at
   4096-byte LBA 12,115,456 with 50,189,568 blocks. The stage opens it read-only
   by device number.
3. **First block.** The partition's first block, read directly, must equal
   `81481607…`. That is the superblock block retained after P463: journal
   recovery needed, no orphans, `errors=remount-ro`. If it differs, nothing is
   mounted.
4. **Read-only disk.** `set_disk_ro` is applied to LU0. This makes ext4 skip
   orphan cleanup and its error-info superblock writes. The block layer's own
   read-only check only warns on Linux 7.2.11, so the core gate stays the
   write barrier.
5. **Mount.** ext4 is mounted in the kernel, attached to no namespace:
   - read-only, with `noload` and `errors=remount-ro`;
   - `MNT_NODEV`, `MNT_NOSUID` and `MNT_NOEXEC` are set on the mount;
   - the device name is re-checked just before the mount, and the mounted
     device is checked after it.

   With `noload`, ext4 neither loads nor replays the journal, does not mark
   recovery complete, and commits nothing at unmount.
6. **Files.** Six files of the original root are hashed in order:
   - `etc/debian_version`
   - `usr/lib/os-release`
   - `usr/sbin/init`
   - `usr/lib/aarch64-linux-gnu/libc.so.6`
   - `usr/bin/dpkg`
   - `usr/bin/bash`

   Each path is resolved beneath the mount without crossing any symlink or
   mount, and must be a regular file before it is opened. The expected list
   digest is `6e1d4268…` over 3,594,691 bytes. It comes from `rootfs.tar`
   `8b119203…`, whose installed copies the root inspector matched.
7. **Release.** The mount is dropped, and the release is proved by an
   exclusive claim of the mounted device. The first block is re-read and must
   be unchanged.

**Report V19:** 96 fields in a 2048-byte envelope, tag `0xf0400000`.

**Completion** requires the V18 conditions, plus:
- the exact partition;
- the pinned superblock;
- the read-only disk;
- the pinned file digest;
- the proved release;
- the unchanged first block;
- zero refused SCSI commands.

## Contract (v77)

**Common details.** A new paragraph, "Read-only mount (step 4c)", for an exact
floor capability with report V19. It states:
- the steps above;
- the gate as the barrier against any write issued anyway;
- what happens after the deadline: a mount or read that has already started
  may finish after the report is fixed, and the restart does not wait for it;
- one stated residual. ext4 resolves the device name once more when it mounts.
  A different device in that window would need a process that renames `/dev`,
  and the RAM root runs none. Such a device would be read under the same gate,
  its mount dropped and released, and the run left incomplete.

Not delegated: journal replay, orphan cleanup, fsck or repair, a read-write or
userspace-visible mount, any other partition or LU, execution, a
caller-selected path, or a series step.

**Other edits.** The route policy gains a V19 section, and the target contract
gains the adoption sentence. Binding: `task_v1.handover_sources(19)` adds
`g0q_native_mount.h`. The builder requires the compiled copies of the stage
sources to equal the receipt's digests. The validator compares those digests
with the rendered ones; this also applies to V18 receipts, and the adopted one
passes. Gateway v77 is selected. Six receipts were restaged: loader cue v21,
SCM cue v22, USB v20, route v18, timer v17.

**Review.** Independent Codex review, 4 rounds under the one-round rule:
- **Round 1:** stopped by the service before a verdict. Its interim notes were
  fixed:
  - name re-resolution;
  - steps continuing past the deadline;
  - decoder states.
- **Round 2: full review, HOLD on 6 blocking findings.**
  - a mismatched mount's release was proved on the wrong device;
  - special files were opened before the type check;
  - budget re-checks were missing after calls that can sleep;
  - the decoder rejected one possible report;
  - the decoder accepted some impossible ones;
  - the receipt hashed live sources instead of the compiled copies.
- **Round 3: confirming, HOLD on one deadline gap.** The budget was not
  re-checked after a file lookup.
- **Round 4: PASS.**

Records: `s22plus-cue-adoption-reviews-20261122/ufs-native-mount-v77-review-r1..r4`.

## Artifacts

All of these are under `workspace/private/outputs/s22plus-ufs-native-mount-h0-20261129-1/`.

| Artifact | Identity |
| --- | --- |
| `component-mount-1` (from adopted main) | module `f4f3f8b3…`, 666,944 bytes, 322 imports (V18 plus exactly 19 mount, lookup, read and hash symbols), no diagnostics; byte-identical to the round-4 reviewed trial |
| `candidate-mount-1`, `-2` | report V19, witness floor 60 000, distinct APs; joins and reproduction pass |
| `native-files-expectation.json` | the six members, the archive digest and the list digest |
| `capability-12` | `ec647915…`, 98 sources, 954 evidence rows; check `efd4cf2a…` |

**Owner review of capability-12.** One Codex round: PASS_GO, no blocking
findings. The review covered:
- the provenance;
- the eight shared objects, byte-identical to V18;
- the mount flags and the lookup, taken from the relocations;
- the embedded pins against the retained block and the archive;
- candidate freshness, joins and reproduction.

**ML067.** Task `4ff84d66…` at
`workspace/private/outputs/s22plus-ml067-ufs-native-mount-h0-20261129-1/task-1`.

| Field | Value |
| --- | --- |
| Qualified image | candidate a, `70febe1b…` |
| Preceding closure | ML066 |
| Approval scope | single run, 1800 s, attended |
| Spare | candidate b |

## Next

ML067 runs once, attended, under one exact returned single-run approval. If
the first block no longer matches, nothing is mounted and the report shows
it. If a file differs, the run is reported but not completed. 4d, a writable
mount, needs its own contract and approval.
