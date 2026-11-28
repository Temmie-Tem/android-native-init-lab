# S22+ UFS step 4d (H0): writable native_data mount, report V20, adoption, ML069 preparation

Status: **adopted (v79, `041e6e19af`); capability-14 frozen; ML069 run
2026-11-29, `PASS_MAINLINE_UFS_LINK` / `ANDROID_CLOSED_HEALTHY`
([ML069](S22PLUS_MAINLINE_ML069_UFS_NATIVE_WRITE_PASS_2026-11-29.md)).**
This record itself is host-only. On 2026-11-29 the operator approved:
- the 4d scope as proposed;
- journal replay for native_data's needs-recovery state;
- booting the native_data Debian as the next feature.

It follows [4c](S22PLUS_MAINLINE_UFS_NATIVE_MOUNT_4C_H0_2026-11-29.md) and
[ML067/ML068](S22PLUS_MAINLINE_ML067_UFS_NATIVE_MOUNT_PASS_2026-11-29.md).

## What 4d runs

V20 is the 4c composite built with `G0Q_NATIVE_WRITE`, on both the stage and
the `ufshcd` core. The V18 and V19 builds stay byte-identical to the adopted
modules.

**Gate window.** WRITE(10)/WRITE(16) is allowed to LU0 only when the whole
extent lies inside native_data (LBAs 12,115,456–62,305,023). It is allowed only
while the stage holds the window, which also expires on its own one second
before the budget ends. The window bounds admission; an admitted write may
reach the device slightly later. Every other refusal is unchanged, including
UNMAP and WRITE SAME. Window writes and their blocks are counted.

**Read-only phase (as 4c), with three changes:**
- The filesystem is admitted by structure:
  - UUID, features and block count;
  - state 1, no orphans;
  - the internal journal and the retained mount options.

  A later run still admits the filesystem after the first run wrote to it.
- The guest itself checks the six-file digest `6e1d4268…` before any write.
- The previous marker is read. It may be absent, empty (left by an
  interrupted create), or a 64-byte single-link regular file.

**Write phase:**
1. The window is opened.
2. ext4 mounts read-write with `nodiscard` and `noinit_itable`. This mount
   replays the journal, including the orphan processing replay may restore.
3. The marker entry must still be what the read-only phase saw.
4. `var/lib/g0q-mainline-4d` is written in place, or by exclusive create,
   with no truncation, and fsynced. The record holds the magic, the sequence,
   16 random bytes and the previous digest.
5. The mount is dropped and the release proved; only then is the window
   closed.
6. The first block must be clean (incompat `0x2c2`, state 1).
7. A read-only remount reads the marker back.

**Report V20:** 133 fields, tag `0xf0500000`.

**Completion** needs the 4c conditions, plus:
- the clean superblock;
- the read-back;
- at least one window write;
- zero refused SCSI commands.

Persistence across runs is the marker chain. The next run's previous digest
must equal this run's written digest, and the next run's report checks that.

## Contract (v79)

**Common details.** A new paragraph, "Writable mount (step 4d)". Not delegated:
- writes outside native_data or outside the window;
- fsck or repair beyond ext4's own replay;
- any other file write;
- a userspace-visible mount;
- execution;
- a series step.

The route policy gains a V20 section, and the target contract gains the
adoption sentence. The receipts were restaged as gateway v79, loader cue v23,
SCM cue v24, USB v22, route v20 and timer v19.

**Review.** Codex, 4 rounds under the one-round rule:
- **Round 1: HOLD on 8 blocking findings, all fixed.**
  - the guest did not check the file digest before writing;
  - the journal configuration and mount options were not checked;
  - a hard link or foreign file could be truncated;
  - a stalled worker could hold the window open;
  - the worker's own deferred claim could block the next mount;
  - five decoder states;
  - a diff artefact from main advancing.
- **Round 2: HOLD on 3, fixed.** The window margin, the sequence bounds and
  the decoder's state check.
- **Round 3: HOLD on 1.** The contract claimed admitted writes reach the
  device before the budget ends; it was restated as admission only.
- **Round 4: PASS.**

Records: `s22plus-cue-adoption-reviews-20261122/ufs-native-write-v79-review-r1..r4`.

## Artifacts

All of these are under `workspace/private/outputs/s22plus-ufs-native-write-h0-20261129-1/`.

| Artifact | Identity |
| --- | --- |
| `component-write-1` | module `f3a116fe…`, 676,688 bytes, 328 imports (V19 plus `file_open_root`, `get_random_bytes`, `kernel_write`, `vfs_fsync`, `bdev_fput`, `memchr_inv`); byte-identical to the round-4 reviewed trial |
| `candidate-write-1`, `-2` | V20, witness floor 60 000, distinct APs; joins and reproduction pass |
| `capability-14` | `b4e77b96…`, 98 sources, 1,075 evidence rows; owner review PASS_GO in one round |

**ML069.** Task `35e1e22f…`, candidate a (qualified image `ef2b1917…`),
preceded by ML068, single run, attended. Candidate b is a spare.

## What ML069 will change on the device

This is the first write to native_data since P463.
- **Journal replay.** The first read-write mount replays P463's committed
  transactions, then clears the needs-recovery flag.
- **Marker.** It creates `var/lib/g0q-mainline-4d` with sequence 1.

Nothing outside native_data can be written.

## Next

After ML069, the next feature is booting the native_data Debian on mainline.
It gets its own design and approval.
