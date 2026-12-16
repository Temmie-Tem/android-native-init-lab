# FYG8 SOAK12H registration · 17 December 2026 · H0 HOLD

**14:00 is not ready.** This branch has a held catalog, no launchable release.
Base `b571a9e21e`, implementation `78d7ed4756`. No device, lease, live policy or approval changes.
[Common and target draft](S22PLUS_V2_SOAK12H_CONTRACT_DRAFT_2026-12-17.md#L1-L27) supersedes the first report's draft only.

## RAM prerequisite

The no-storage substitution is H0-testable. [ram_guard.h:15–106](../../workspace/public/src/platform/soak12h/ram_guard.h#L15-L106)
uses a private PID 1 nomination, the named child's single L request and two RAM-only mount censuses.
The old B message cannot promote. Require current permit, boot, station, meter and watchdog witnesses.
Read back both BOOTTIME timers before retiring the 820 s timer in favor of 43,420 s.
The full ARM64 VM switched at 60.016 s and refused 21 cases, including a private foreign mount.
The user-mode cross-check used modeled time and mounts. Twenty-one offline tests passed.
The system test used isolated QEMU 10.2.1 and Debian arm64 6.12.117, separately pinned in
[qualify_ram.py:44–63](../../workspace/public/src/platform/soak12h/qualify_ram.py#L44-L63). Safety inputs were fixtures.
Mount checks cannot exclude raw I/O. Actual board integration and return were not exercised.

## Timing and remaining dependencies

[The model](../../workspace/public/src/platform/soak12h/timeline.py#L14-L31) gives 44,570 s normal and 45,547 s with one late reset.
46,500 s leaves 953 s versus 353 s at 45,900. A 14:00 grant ends 02:55 KST on 18 December.
At 13:00 do offline work. [Readiness expires after 300 s](../../workspace/public/src/scripts/revalidation/s22plus_mainline_task_v1.py#L1041-L1054).
For 14:00 refresh near 13:56 and open the one-shot grant at dispatch, never at 13:00.

1. Require LINK_02 healthy closure. LISTENER_01 is only the build donor. [Registration](../../workspace/public/src/scripts/revalidation/s22plus_v2_attended_registry.py#L532-L551) has null closure, AP and seal.
2. This worktree lacks retained FYG8 station, loader, build, rollback and isolated Odin inputs. Read-only import permission is pending.
3. [guest.c:157–214](../../workspace/public/src/platform/soak12h/guest.c#L157-L214) drives VM fixtures. Integrate real safety, radio, renewal, guardian, stop and return owners and qualify them. M4 still selects 2,100 s and the old service limits.
4. Build and verify the exact BOOT carrier, isolated parse and delivery seal. Adopt the draft, regenerate both execution inventories, review, prepare and check fresh health. Contract adoption alone cannot activate this branch.

## Review material

Private root `workspace/private/outputs/s22plus-v2-soak12h-reg-h0-20261217/`.
Raw runs `system-7ba1yzaa` and `user-tkp3ddau`. Regenerate with `python3 -I -B` on `review/inventory.py`.
`review/soak12h.proposal.json` SHA-256 `4b755b7b1e4b0dfcef1ac27a19744841a7954b209f4b3a9db519301386ee11c1`.
`review/reviewed-proposal.diff` SHA-256 `ab816334082fe83746be52abfda62738c93a3089967858d32cb7d09a596709f9`.
The 26 H0 pins and reference inventories (159 station, 164 LINK_02, 260 terminal) support preliminary review only.
Final execution pins must bind the new package, runner and adopted contract bytes.
