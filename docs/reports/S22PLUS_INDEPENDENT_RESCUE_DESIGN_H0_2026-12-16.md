# S22+ independent Linux rescue: design (H0)

Date: 2026-12-16. Host analysis only. This note grants no device authority and
changes no contract, grant, recovery owner or goal state.

## Why this comes next

GOAL.md names two blockers for the product (persistent Debian server, Android
retired):

- "Required for stability": before unattended use, show recovery from a failed
  normal boot or update that does not depend on that root.
- 5c (resident uptime past the guardian) needs a contract change and a recovery
  redesign, because recovery would then depend on physical Download.

Today every experiment is made safe by one mechanism: the host transfers the
original Android BOOT through Download (original-A return). A resident server
has no host in the loop, so that mechanism cannot be its recovery path. This
note designs the replacement.

## Facts this design rests on (checked 2026-12-16)

| Fact | Source |
| --- | --- |
| Session denylist forbids any partition payload other than BOOT, and any UFS write outside the reviewed protected B-only admission | target contract line 158 |
| The mainline kernel exposes `nvmem-reboot-mode` with modes `recovery bootloader download`; candidates already reboot to Download with `RESTART2 "download"`; the DT adds `mode-download = <0x15>` | `s22plus_canary_h0/download-return.h`, `prepare.py:237` |
| A watchdog bite re-boots the same BOOT; that boot finds its permit consumed and goes to Download (W3, "re-entry refused") | GOAL item 1, `watchdog_owner.py` |
| The RAM initramfs already mounts native_data, checks the installed tree and hands off to installed PID 1 | GOAL step 5a, single-mount successor |
| native_data is 128 GiB ext4 | UFS 4d / root census reports |
| RECOVERY (boot header v2) embeds its own DTB and `recovery_dtbo`; ABL uses them and skips vendor_boot | `S22PLUS_FYG8_ABL_DT_HANDLING_H0_2026-10-27.md` |

**Not verified:**

- Whether Samsung ABL honors the upstream `mode-recovery` value. 0x15 for
  Download was a Samsung-specific finding.
- Whether a PMIC reboot reason written before a Gunyah watchdog bite survives
  the bite.

## Failure classes and layers

| Class | Example | Layer that recovers it |
| --- | --- | --- |
| A. Root/userspace | bad `apt upgrade`, broken init config, full disk, corrupt ext4 | L1 (BOOT initramfs) |
| B. Kernel/initramfs in BOOT | bad kernel update, DT error, initramfs bug, early hang | L2 (RECOVERY partition) |
| C. Anything else | ABL/firmware state, both images bad | L3: Download + Odin, physical (unchanged) |

Class A is by far the most frequent for a package-managed server. L1 alone
removes the routine dependence on a host.

## L1: rescue initramfs in BOOT (fits the current denylist)

The initramfs becomes the permanent first stage and changes rarely. Routine
updates touch only native_data.

1. **Boot attempt counter.**
   - On every boot the initramfs increments `tries` in a small state file on
     native_data. It writes the file with a fixed size, then fsync, then
     rename.
   - Installed Debian clears the counter (`tries=0`, `good=<slot>`) only after
     a health target passes: multi-user reached, SSH listening, and the HTTP
     self-check passing.
   - Clearing it is a SysV init script ordered last (the installed root uses SysVinit).
2. **Root slots.** native_data holds `root.a/` and `root.b/` plus a `current`
   pointer. Rollback means pointing `current` at the last `good` slot.
   - Before an update, copy the current slot into the other slot. With 128 GiB
     a full copy is affordable.
   - Then update and boot it with `tries` armed.
3. **Decision in the initramfs.**
   - `tries < N` (N=2): boot `current`.
   - `tries == N`: boot the last `good` slot, and record the rollback.
   - `tries > N` or the mount/fsck fails: **rescue mode**.
4. **Rescue mode.** The rescue is the existing RAM station, reused:
   - USB NCM plus Wi-Fi with the stored station config, and SSH with the
     pinned key
   - fsck tools
   - a read-only mount of both slots
   - no automatic writes
   - It stays up and is never forced into Download. The host is optional.
5. **Hang coverage.** A hard hang needs a reset before the counter can act.
   - Keep the qualified Gunyah watchdog armed in resident mode.
   - Pet it from a supervisor that also checks progress, so a userspace
     livelock still bites.
   - A bite then re-enters BOOT and the counter does the rest.
   - This replaces the current behavior (bite → re-entry refused → Download).

What L1 does not cover: a BOOT image that cannot reach its own initramfs
decision. That is L2.

**Contract fit:**

- BOOT is the only partition written.
- native_data writes are new effects: the counter file, slot copies, pointer
  rename.
- They exceed today's "protected B-only admission" (`ro,noload` plus bounded
  writes). They need their own reviewed write scope. The operator decides that
  scope; it is part of the same contract change 5c already needs.

## L2: known-good rescue in RECOVERY (needs a contract change)

- **Payload.** RECOVERY holds a frozen copy of the last known-good
  kernel+initramfs, entered via uniLoader like BOOT. It is updated only when a
  BOOT image has proven itself (for example after M good boots), never
  together with BOOT.
- **Trigger.** Write reboot reason `recovery` into the PMIC reboot-mode cell
  early in every boot. Installed Debian clears it once healthy.
  - Any reset before that point (panic, watchdog bite, early hang) lands in
    RECOVERY instead of the same bad BOOT.
  - This rests on the two unverified facts above.
- **Cost.**
  - Stock Android recovery is replaced. Android itself stays restorable
    through Download + Odin with the retained original images.
  - Writing RECOVERY is denylisted today, so it needs an operator contract
    change.

## Questions that decide L2, smallest test first

| # | Question | Smallest test | Effect class |
| --- | --- | --- | --- |
| Q1 | Which reboot-mode value does FYG8 use for recovery? | Read the stock FYG8 kernel DT and reboot handler offline (firmware is on the lab disk) | H0 |
| Q2 | Does ABL boot RECOVERY on that value from mainline? | Candidate issues `RESTART2 "recovery"`; expect **stock** recovery to appear (no write) | handset, needs scope + attended exit from stock recovery |
| Q3 | Does a reason written before a Gunyah bite survive the bite? | Same as W3 with the reason set to recovery before the stall; expect stock recovery | handset, after Q2 |
| Q4 | Does uniLoader+mainline boot from the RECOVERY slot? | Only after the contract change; first boot is the rescue image itself | handset, contract change |

Q2 and Q3 need no partition writes: stock recovery is the observable target.
Leaving stock recovery needs a physical key selection, so those runs are
attended.

## Proposed order

1. **H0 now.**
   - Q1 offline.
   - L1 initramfs logic (counter, slots, rescue station reuse) with ARM64 VM
     cases: clean boot, unhealthy root → rollback, two bad slots → rescue,
     corrupt ext4 → rescue, hang + watchdog → counter.
2. **Operator decision.** One contract scope for resident operation (5c) that
   covers:
   - native_data state/slot writes
   - resident watchdog
   - optionally RECOVERY as an L2 payload
3. **Handset.**
   - L1 qualification: induce each class-A failure and see rescue SSH come up
     without a host.
   - Then Q2/Q3 attended.
   - Then L2.

Done when, with no host action, a deliberately broken root rolls back, a
doubly broken root reaches rescue SSH, and (with L2) a deliberately broken
BOOT reaches the RECOVERY rescue.

## Review round 1 (gpt-6.3-astra, hostile review) and dispositions

Verdict returned: reject as written. Each finding was checked against this note
and the sources above.

| # | Finding | Disposition |
| --- | --- | --- |
| 1 | L2 cannot catch failures before its own arm point (bad kernel/DT/uniLoader never arms the latch) | **Accepted.** See revision R1. |
| 2 | L1 and L2 both claim the same pre-health bite | **Accepted.** See revision R2: one reset-routing state machine. |
| 3 | Watchdog coverage before arming is not established | **Accepted.** That interval is terminal until proven; it falls to L3. |
| 4 | Reboot-mode latch semantics (consumed? cleared? survives power loss? repeated resets?) assumed | **Accepted.** Added to Q2/Q3 scope. |
| 5 | Counter allows only one candidate attempt | **Accepted as intended.** One attempt then rollback; stated explicitly in R3. |
| 6 | fsync+rename without parent-dir fsync; counter and pointer not atomic together | **Accepted.** See revision R3. |
| 7 | Both slots share one filesystem failure domain | **Accepted.** The RAM rescue covers it; shared data is noted. |
| 8 | Rescue credentials must not depend on native_data | **Accepted.** See revision R4. |
| 9 | Read-only ext4 mount can replay the journal | **Accepted.** Use `ro,noload` (already the project's admission form); no automatic repairing fsck. |
| 10 | Stock recovery may consume BCB/misc commands or write logs, so Q2/Q3 may not be write-free | **Accepted.** Audit stock recovery entry offline before claiming an effect class. |
| 11 | Health check too shallow | **Accepted (medium).** Add a host-reachable check where a host exists; locally, an SSH self-connect plus the HTTP content check. |

## Revisions

**R1. Prefer a frozen BOOT over L2 for kernel updates.**

- Keep BOOT as a frozen loader+rescue: kernel+initramfs, changed only under
  attendance.
- New kernels live on native_data. The BOOT initramfs boots them with `kexec`
  under the same attempt counter. L1 then also covers bad kernel/DT updates,
  and only the frozen BOOT image itself depends on L3.
- New question **Q5**: does mainline `kexec` work on this SM8450 under
  Gunyah?
  - CPU teardown runs through PSCI `CPU_OFF`.
  - The hypervisor DT overlay and the uniLoader-provided DTB must be
    re-supplied.
  - Retained memory regions must stay intact.
  - First test in an ARM64 VM, then attended.
- L2 (RECOVERY) stays as an optional second layer for latch-covered failures
  only.

**R2. One reset-routing state machine.**

| Window | Reset lands in | Owner |
| --- | --- | --- |
| ABL → frozen BOOT kernel → initramfs decision | Same BOOT; terminal if it never reaches its decision (frozen image, attended changes only) | L3 |
| initramfs decision → kexec'd kernel → Debian health commit | Frozen BOOT; counter decides | L1 |
| After health commit | Frozen BOOT; counter is 0, normal boot | L1 |

The latch, if L2 is adopted, protects only the frozen BOOT window and is
armed by the frozen initramfs. With a frozen BOOT, that window should already
have been proven.

**R3. State record.**

- One fixed-size record `{magic, version, current, good, tries, seq, crc}`.
  - Write it to a temp file, fsync it, rename it over the old record, then
    fsync the directory.
  - A bad crc or magic, or a missing record, routes to rescue, never to a
    normal boot.
- Transitions:
  - On boot, `tries+1` is written before the decision.
  - `tries==1` boots `current` (one attempt).
  - `tries==2` boots `good` once.
  - `tries>=3`, or a `good` slot that is missing or the same as a failed
    `current`, goes to rescue.
  - The health commit writes `tries=0, good=current`.
- If an interrupted slot copy is detected (marker file), the target slot is
  marked unusable.
- ENOSPC/EIO on the state write routes to rescue.

**R4. Rescue is self-contained in the frozen BOOT initramfs.**

- The image holds the pinned SSH authorized key, its host key, Wi-Fi station
  credentials and the USB NCM gadget.
- These are secrets inside BOOT. Keep the private build outputs out of the
  public tree.
- native_data is optional for the rescue and mounted only `ro,noload` for
  inspection.
- Every storage probe has a timeout so hung I/O cannot block the rescue
  network.

## Revised order

1. H0:
   - Q1 (FYG8 recovery reboot value) offline.
   - Stock recovery entry audit (finding 10) offline.
   - R3 state machine plus fault injection in ARM64 VMs.
   - Q5 kexec in an ARM64 VM.
2. Operator decision: the resident contract scope (native_data state/slot
   writes, resident watchdog, kexec, optional RECOVERY).
3. Handset:
   - Q5 attended.
   - L1 fault-injection qualification.
   - Q2/Q3 only if L2 is still wanted.

## Offline results (same day)

**Q1: recovery reboot value is 0x01 (answered offline; ABL behavior still open).**

- The stock FYG8 DT (`vendor_boot` DTB) has no `reboot-mode` node. It has
  IMEM `restart_reason@65c` (`qcom,msm-imem-restart_reason`).
- The stock `qcom-reboot-reason.ko` from the FYG8 `vendor_boot` ramdisk writes
  an nvmem PON cell. Its `reasons` table (`.data+0xf0`, 16-byte entries)
  decodes as `recovery = 0x01`, `bootloader = 0x02`, followed by entries
  3, 4 and 5.
  - The table is read from the raw ELF with relocations applied by hand. The
    names of entries 3 to 5 did not resolve cleanly, but the first two did.
- This matches the upstream `mode-recovery = <0x01>` exposed by the mainline
  candidates. Download (0x15, Samsung) already works from mainline through the
  PON cell alone.
- Samsung's `sec_qc_qcom_reboot_reason.ko` additionally reads and writes the
  IMEM restart reason. Whether ABL also needs an IMEM magic for recovery is
  unknown. Q2 settles it.

**Q5: kexec is already built (feasibility on hardware still open).**

- Base config `config-r0q.aarch64` sets `CONFIG_KEXEC=y`,
  `CONFIG_KEXEC_FILE=y` and `CONFIG_CRASH_DUMP=y`. `g0q.fragment` does not
  override them.
- The December 14 performance kernel `.config` has `CONFIG_KEXEC=y` and
  `CONFIG_KEXEC_FILE=y`.
- No kernel rebuild is needed to test kexec in a VM. Userspace needs
  `kexec-tools` (Debian package) or a direct `kexec_file_load` call in the
  initramfs.
