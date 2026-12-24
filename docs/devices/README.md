# Device progress guide

**English** · [한국어](README.ko.md)

What each of the three phones has shown, and what it has not. The phones belong
to the maintainer. These pages summarize. The linked reports, the goals and the
contracts are the record.

## At a glance

As of 25 December 2026. The A90 row has not changed since 5 September.

| Phone | Chip and kernel | Shown so far | Next question | Not shown yet |
| --- | --- | --- | --- | --- |
| [Galaxy S22+](S22PLUS.md)<br>`SM-S906N` | SM8450<br>mainline 7.2.11 and 7.3.11 | Six-hour Debian server from RAM, twice. Separately, 30-minute runs from its own disk, with files kept across a restart. | Does the disk server recover from an interrupted write without the PC? | A stay without a PC. Unattended disk writes. |
| [Galaxy S20+ 5G](S20PLUS.md)<br>`SM-G986N` | SM8250<br>mainline 7.3.11 | Debian from RAM for 30 minutes on 7.3.11. Storage reads at 804 MiB/s on 7.2.11. | Can it stay up six hours, and what draws its idle power? | Storage for Linux. Return from a hang without keys. |
| [Galaxy A90 5G](A90.md)<br>`SM-A908N` | SM8150<br>vendor 4.14.190 | **PROVED:** native PID 1, USB serial and network, Wi-Fi, audio, and bounded Debian PID 1, SSH and display runs. | Paused. Last tracked on H41 Native. V2321 rollback and health closure are pending. | One persistent run with isolated Debian. H41 playback and recovery closure. |

Pictures: [A90](A90_VISUAL_EVIDENCE.md) ·
[S22+ display](S22PLUS_DISPLAY_VISUAL_EVIDENCE.md) ·
[S22+ boot HUD](S22PLUS_BOOT_HUD_VISUAL_EVIDENCE.md)

## Evidence vocabulary

- **PROVED**: accepted by the named evidence contract in one bounded run, or by
  a repeatable host-side proof for the stated scope.
- **OBSERVED**: seen directly, but not raised to PROVED. Ordinary text may use
  the word "observed" in its normal sense.
- **designed**: built or documented on the host. Not shown on a phone unless
  the text says so.
- **unproved**: the repository has no accepted evidence for the claim.

The run logs since 23 December mostly say what was measured, what was inferred
and what a run did not show. Results from different runs are never added up to
one end-to-end success.

## Reading order

1. The phone's page above.
2. [Current experiments](../operations/CURRENT.md) for the live state, then the goal:
   [S22+](../../GOAL.md), [S20+](../../GOAL_S20PLUS.md), [A90](../../GOAL_A90.md).
3. The run logs: [S22+](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md),
   [S20+ runs 1 to 44](../reports/S20PLUS_LEAN_RUNS_2026-12-23.md),
   [S20+ from run 45](../reports/S20PLUS_LEAN_RUNS_2026-12-24.md).
4. [Project history](../overview/PROJECT_HISTORY.md) for why the direction changed.

A host-side `PASS_GO` covers only the named work. It is not a result on the
phone. Permission to touch a phone comes only from [AGENTS.md](../../AGENTS.md)
and the selected contract.
