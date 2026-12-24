# S22+ FYG8 · second server7 · 25 December 2026

**H0 PASS. Independent review required before use.** Resume existing C on Linux 7.2.11. No watchdog experiment in this AP.
Delivery `workspace/private/outputs/server7-30b/` · import as `server7-30b-r176`.

## One attended run

From this worktree, after independent review and with the phone healthy, original BOOT verified, ≥60% battery, both recovery paths and enough time for recovery, the operator imports once.

```sh
s=workspace/public/src/platform/base_v2/home_server
ap=e0ed1f32c4b8cb3aa30369a351c72460d1c7cb340094d78838a8d3d3b72fb80d
python3 -B "$s/import_delivery.py" "$ap" 60
```

[Revision 176](../operations/S22PLUS_LEAN_CONTRACT.md#damage-prevention) requires explicit storage. BOOT alone is insufficient. Only the operator can grant it.
Use the exact imported task storage plus `away=false` and integer `end_unix` within the session. Scope and ceilings are byte-for-byte the first delivery's. Its staging allowance is unused.
The approval for this image is “I approve one attended 1,800-second server7-30b run of AP SHA-256 e0ed1f32c4b8cb3aa30369a351c72460d1c7cb340094d78838a8d3d3b72fb80d on my S22+ FYG8, resuming existing C only on verified LU0 entry 41 native_data ext4, including known configuration updates, home, packages, services, keys, necessary metadata, internal journal replay and LU0 flushes, with at most 524,288 written 4 KiB blocks including rewrites and 16,384 flushes. Leave A and B untouched. No repair, cleanup, reset experiment or retry.”

1. Use the ordinary attended station procedure with that additional storage scope. Immediately after authentication run `"$s/s22" lease`. Keep it running and remain present. Each permit lasts at most 180 s, renewed every 45 s.
2. In another terminal run `"$s/s22" show`. Verify the fingerprint. Use its SSH line in Termux, port 2222 as lab. Check **before writing**.

```sh
cat ~/hello.txt
dpkg-query -W tree && tree --version
date '+%Z %z'
stat -c '%a %n' /etc/resolv.conf /etc/apt/preferences.d/90-no-boot
sudo -u _apt getent ahostsv4 deb.debian.org
```

Compare the original file contents. Expect tree installed, KST +0900 and both modes 644. If missing, keep the evidence and stop. Never manufacture a pass by reinstalling.
3. With time and budget left, `sudo apt update` exercises the real mirror. Check `"$s/s22" status`. Use `"$s/s22" stop` for early return. Withdrawal is an emergency denial with no clean close proof.
4. Allow 30 minutes after promotion plus startup and recovery. Require signed clean close and healthy Android with stock BOOT. BOOT restoration cannot undo file changes. Neither away use nor a second run is implied.

## Confirmed on the first phone run

The closed result and [signed reader](../../workspace/public/src/platform/base_v2/diskroot/slot_read.py) matched the first AP and S3 run 29. Healthy 30-minute station and Android closure. Ledger 108,845 blocks, 142 flushes, read-only flags 7/4/7, completion 7, errno 0. The initial ~58k/71 was an interim count.
Replaying all 61 signed samples through the storage health checks passed, including gauge, freshness and stop boundaries. Observed battery 29.5–31.9 °C, CPU 38.6–45 °C. No new sensor thresholds. The operator observed UFS startup at 91.2 s and reported that making both files 0644 restored apt and installed tree. Neither file contents nor installed packages follow from a signed flush count.

## Checked on host and virtual UFS

- The first archive supplied both sources as 0400. Copying to new files preserved that restriction. The resolver broke name lookup. A private preferences file separately hides boot policy from unprivileged readers. No evidence of a router fault.
- [Configuration](../../workspace/public/src/platform/base_v2/home_server/configure.sh) now sets all copied data to 0644 and scripts to 0555. The station VM imports archive modes and restores library links. All 533 shared entries matched. In the complete payload comparison all 855 member names, modes, ownership and device fields matched.
- Before launch, [stopped-C migration](../../workspace/public/src/platform/base_v2/home_server/upgrade.inc) uses anchored nonblocking descriptors beneath C, no symlinks or crossed mounts. A regular file with read bits for all is left alone. Only a root-owned, single-link 0400 regular file without an access ACL matching the corresponding RAM bytes can be widened. Check both before either change. Recheck admission, fchmod, fsync, read back. Partial application converges on a later approved run.
- The A inventory has the UTC link, Seoul tzdata and Teletype frontend. [Defaults](../../workspace/public/src/platform/base_v2/home_server/defaults.inc) atomically replace only the stock UTC link and exact original apt and apt-get scripts. A cut can leave an unreferenced temporary file. No cleanup. An intentional reset to the identical stock default is indistinguishable. TTY uses teletype, redirected input noninteractive. Explicit choices reaching the wrapper win. Direct dpkg calls are unchanged.
- POSIX permission bits span 0000–0777, with special bits up to 07777. 0400 and 0644 are both legal. These are application defaults. Tests exercised the two phone states, a partial update, no-op reapplication, changed private bytes, links, FIFO and a symlinked ancestor. A missing committed generation gave `resume_missing measured=0 limit=1`, RAM and zero writes. Corrupt, missing or changed authority never permits fresh enrollment.
- First sealed AP in QEMU reproduced failure for both _apt and lab. Migrating a clone gave two successful lookups and two hash-verified apt-helper downloads from an isolated DNS/HTTP mirror. Existing hello.txt and tree survived. KST and all three frontend choices passed. Combined migration boot 595 blocks and 32 flushes. Separate station tests ran a signed-index update and install over TLS, untrusted CA refusal, sudo, SSH, key change, late package refusal and cold resume.
- Final AP on the operator-corrected model ran for 1,800.031 s after promotion. Probe, 35 accepted lease records, C login, two DNS and hash-download checks, KST, debconf, saved file and installed tree passed. Both 0644 files were left alone. First login used 510 blocks and 9 flushes. Signed verified close used 573/27 total with 78 s left and no errors. Compared both directions outside entry 41, including GPTs. No bytes differed.
- As in the [first image](S22PLUS_SERVER7_IMAGE_H0_2026-12-24.md), the whole-image test replaces only init for virtual hardware, synthetic identity, simulated sensors, RAM station and peer. The additional vm directory holds lab keys, model GPT/UUID/nonce, PCI UFS module and a verified package. No host network. This cannot establish radio, real UFS durability or real file persistence.
- New station install 108,364 blocks/139 flushes. Cold resume 120/19. Fresh stop, consent, budget, reader and missing-generation checks passed. Rechecked retained heat, interrupted-publication (21), lease (4), isolation and fault (13) transcripts. They are historical coverage. No new physical measurements.
- All 20 loader tests, 1,051 aligned copies, EL1/2 entry and EL3 refusal passed with 256 + 1,024 MiB split memory. Signed receipt boundaries, BOOT-only package, importer relocation and armed station replay passed. Seal took 7 min 14 s including VM lock wait. The PC remains needed for admission and renewals.
- Reproduce from home_server with `python3 -B original.py` to restore the pinned Image. Use [sealed_boot.py](../../workspace/public/src/platform/base_v2/home_server/sealed_boot.py) with one private fixture and its S3 model. Run legacy then upgrade on the old batch, manual on that batch and final on the new batch. The manual variant applies the operator's two chmods in the old guest. Final verifies neither mode needed another change.

## Separate offline recovery experiment

[Contract](../operations/S22PLUS_LEAN_CONTRACT.md#damage-prevention) “Require attended recovery with that code on this phone without PC help after power loss or a watchdog reset mid-write.”
It already permits one same-run restart after verified clean replay and writable mount with no deadline extension. **No amendment needed for that case.** The current operator scope excludes reset tests. No substitute for a stop, loss of attendance or consent withdrawal. Ambiguous authority means RAM.
- [Explicit H0 model](../../workspace/public/src/platform/base_v2/home_server/continuation.py) only. Run `lab.py init` on a private model, then `continuation.py --model-one-restart WORK`. A synthetic HMAC ticket binds one random run and fixture, entry, caps and expiry. A private QEMU memory register models protected state outside ext4. No host decision, QMP control or network answer on reboot.
- The first boot consumes phase 1. With verified C it syncs a known file and directory, binds the boot and generation, then arms phase 2. The watchdog expires with dpkg frozen at tree unpack. Second boot spends the register before admission, requires a distinct boot and dirty journal, validates the ticket and translates only remaining time to a monotonic gate deadline. No renewals. The 180 s total loses a two-second rounding guard. Refuse with ≤48 s left. These are synthetic policy values, not new phone requirements.
- Both portions use the per-portion compiled caps above. Journal writes count. Validate GPT, LU, UUID, journal and extent before ordinary ordered ext4 mount. Verify kernel recovery, writable mount, selector, operators and synced bytes before starting Debian offline. No fsck or dpkg repair. An unsynced tail and package consistency are unproved. Inspect dpkg before further work.
- Twice QMP recorded watchdog → one reset → guest shutdown. Remaining time 175→125 and 176→116 s. The restarted portions used 1,178/20 and 1,172/23 blocks/flushes. Both started systemd, sshd, cron and journald with Wi-Fi down, closed and verified read-only, zero pending or denied, unchanged exterior. Negative checks covered time, MAC, binding, generation, caps, phase and replay.
- **Phone HOLD.** The virtual clock and register assume trusted elapsed time, exclusive access and irreversible spend. They prove neither power-fail atomicity nor reset provenance. A real implementation needs those, a boot-bound authorization, independent stop and attendance enforcement across reset, autonomous routing and preserved return. If any is unavailable, refuse and use RAM. No marker on dirty C can authorize replay. See [cut design](S22PLUS_SERVER7_CUT_H0_2026-12-25.md).
- Require restart2's RAM callback for ordered milestones 16/18/22/24, a bounded unavailable outcome and subsequent verified link-loss/rejoin notifications. The required interface would enable routed service only after milestone 24 and trusted time. No permit or deadline refresh from association. Keep local checks and timed return independent. Milestones follow the sibling S22PLUS restart2 Wi-Fi report, 2026-12-25. No second Wi-Fi implementation here.

## Kernel decision

**Storage parity is contradicted by local evidence.** The [7.3.11 server5](S22PLUS_SERVER5_7311_H0_2026-12-24.md) RAM result does not establish storage parity. Both configs build ext4/JBD2. The newer one omits CFS_BANDWIDTH and NFT_CONNLIMIT. The [storage suite](../../workspace/public/src/mainline/kernel73_h0/s22/storage_vm.py) tests S4-short wrong, bad inventory and bad nonce only.
The selected Image SHA-256 is `9dcea78f01c8cf57a5cab1d6a8b4313516cfbc0b258c6421f8f3272451edeb42`. Board UFS SHA-256 is `c47aa3fab632277e4b07d9d2980b219bfca21695d7e851d78ab5b72fc311b42b`.
Retain the first kernel, DTB, Wi-Fi, SD and UFS gate bytes. A 7.3.11 move needs the missing config, rebuilt leased board and PCI twins, positive writes, wrong-LU and partition checks, authenticated resume, lease expiry/withdrawal, replay, heat-close and timed return on that build.

## Useful later

External links were read on 2026-12-25. Dates below are source dates or commits where available. Undated references use that retrieval date.
- Confirmed against the local tree and VM. Debian [localtime, 2026-04-13](https://manpages.debian.org/trixie/systemd/localtime.5.en.html), [debconf, 2025-03-10](https://manpages.debian.org/trixie/debconf-doc/debconf.7.en.html) and [openat2](https://man7.org/linux/man-pages/man2/openat2.2.html) explain symlink, frontend and lookup behavior.
- Checked against QEMU 10.2.1. [ivshmem BAR2](https://www.qemu.org/docs/master/specs/ivshmem-spec.html) exposes shared memory. [QMP](https://www.qemu.org/docs/master/interop/qemu-qmp-ref.html) distinguishes watchdog action and reset. [virt placement, 266ccbb2](https://qemu.googlesource.com/qemu/%2B/266ccbb27b3ec6661f22395ec2c41d854c94d761/hw/arm/virt.c) informs the split RAM fixture.
- Plausible leads only, no local equivalence or phone validation. [S22 r0q UFS, 2025-09-19](https://lkml.iu.edu/2509.2/08090.html), [S20 FE bring-up, 2025-08-15](https://lkml.iu.edu/2508.1/11385.html) and [Gunyah watchdog patch, 2026-03-11](https://www.spinics.net/lists/kernel/msg6090597.html) concern other configurations.

- Background only, no g0q test. [Asahi watchdog handoff](https://asahilinux.org/docs/hw/soc/wdt/), [Android UFS quirks](https://android.googlesource.com/kernel/common/%2B/refs/heads/android-mainline/drivers/ufs/host/ufs-qcom.c) and [LineageOS Tab S7](https://lineageos.github.io/lineage_wiki/devices/gts7lwifi/) cannot establish a trusted reset counter on this phone.

## Traps seen elsewhere

- [Debian #810365, 2016-01-08](https://bugs.debian.org/cgi-bin/bugreport.cgi?bug=810365) records the same symptom even with 0644. Compared with the phone report and old AP. Always probe as the actual fetch user.
- [postmarketOS, 2022-06-12](https://postmarketos.org/edge/2022/06/12/ppp-initramfs-not-found/) lost boot support in initramfs packaging. Different board, no phone cross-check. Test the final archive.
- [Linux-next ext4](https://docs.kernel.org/next/admin-guide/ext4.html) and [JBD2](https://docs.kernel.org/next/filesystems/ext4/journal.html) describe skipped recovery and transaction replay. Checked against local mount flags and VM. Read-only alone cannot guarantee zero writes. Journal success cannot prove a complete apt transaction.
