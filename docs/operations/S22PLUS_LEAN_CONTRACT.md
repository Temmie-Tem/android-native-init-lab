# S22+ lean contract

While in drafts this contract is inactive. Apply it only when live AGENTS.md
registry selects the promoted lean contract for the operator's Samsung Galaxy
S22+ SM-S906N / g0q / S906NKSS7FYG8. Never transfer authority, artifacts or
recovery between devices. Preserve existing open recovery owners.

## Session

- Only the operator issues, changes or renews a grant for one handset, scope, end time and attendance.
  It covers repeated runs, fixes and image swaps within any AP limit. Remove the grant to revoke it.
  Ask the operator only before taking a new kind of risk. Never extend an expired or revoked grant.
  On expiry, revocation or loss of required attendance finish reserved recovery only.
- Attended requires an awake operator at home who can physically enter Download.
  Keep fixed `attended` and `unattended` modes. In `mixed` only literal `present=True` on the
  operator's word for this run counts as attended. Otherwise count it as away, including sleep.
- For each away run require the operator's `hands_off` listing of an original attended lean
  `result.json` for this handset and scope confirming no intervention, confirmed candidate
  transfer, Download return, original BOOT restore and healthy Android closure.
  Match its AP digest. Only `mixed` allows a different AP within grant limits with a nonblank
  task `unattended` explanation of unchanged return. The caller verifies it and all exclusions.
- Never run unattended with released memory reservations or a screen that stays lit, on first
  boot of a new kernel, DTB, storage driver or gate, or for a first charger or PMIC change.
  Only the storage exception below permits away writes.
- Stop away runs if an away run has a departure record without a healthy original result
  or needs `recover()`. A wedged phone waits for the operator. Keep pending recovery.
  Only the operator after inspection can clear each stop by naming its run directory in a new grant's
  `checked_runs`. Keep names on renewal. Timestamps, renewal alone and successful recovery never clear stops.
- Independently review changes affecting charging, PMIC, partition writes, recovery, return, guardian or watchdog
  once before use. Image swaps and fixes need no contract amendment.

## Damage prevention

- Flash only a single-member BOOT AP. Only the running guest may write regular files via
  ext4 on verified LU0 entry 41 `native_data` through the reviewed block-layer gate.
  Include only necessary filesystem metadata, journal writes and LU0 cache flushes.
  No raw writes, discard, partition changes, formatting, repair or other UFS writes.
- A writer needs explicit session `storage`. Never infer it from BOOT or prior runs.
  Only the operator grants, changes, spends or revokes it. Reuse within scope without per-run prompts.
  Require exact file/operation `scope`, integer `end_unix` no later than session expiry,
  positive integer per-run `blocks` (4 KiB) and `flushes`, and boolean `away` (false for attended
  only, true also permits away). Stop writing on expiry, withdrawal or loss of required attendance.
  The caller verifies task `storage` matches the scope and actual sealed image caps within consent.
  From mount to close the phone must enforce caps (including rewrites), time, heat and stops even offline. If unsure, use RAM.
- Before away writes the caller checks prior storage results and independent storage `PASS_GO`.
  Match named SHA-256s for kernel/ext4, UFS driver, gate, writer and close code across review,
  image and an attended `hands_off` run with clean storage close and self-return.
  Require attended recovery with that code on this phone without PC help after power loss or a watchdog reset mid-write.
  Write directly to the persistent working copy. Keep both verified closed copies untouched.
- An ordinary writable start may replay the internal ext4 journal only through the kernel's
  own mount inside the reviewed gate and its ceilings. Away replay requires the same code to
  have replayed it and started a working disk system at least once in that attended phone test.
  Recorded filesystem errors, failed replay or a refused writable mount mean RAM. Never block BOOT return.
  While away, never run fsck, repair, reformat, clear error flags or attempt any other fix.
- Clean close requires sync, unmount, flush, closed gate, no failed or pending I/O and verified read-only readback.
  Stop away writes on an uncertain write or flush. Never retry it or override a session stop.
  After such a stop or a run ending without close proof, any new away run with writes needs
  operator inspection and clearance of that run in `checked_runs`, even if Android is healthy.
- Within one run the same guest may restart its writable disk system once after interruption, only
  if the phone verifies clean kernel journal replay and a writable mount inside the gate. Otherwise use RAM.
  The restarted part gets one run's block and flush ceilings without extending any deadline.
  The runner cannot verify this restart. The caller checks the sealed image and the run record.
- Preserve the bootloader, Download entry, hardware protections and physical
  recovery route. Never program fuses or make irreversible hardware changes.
- Keep candidate clocks, voltage rails and panel brightness within stock limits. Turn the panel off for runs over 10 minutes.
- Only switch charging on or off. Never raise voltage or current limits,
  change setpoints or override protections. Stop at thermal limits or loss
  of required thermal readings.
  Enforce the thermal stop on the handset even if host contact fails.
  On known danger, isolate power and make the hardware safe before resuming
  recovery. A successful BOOT restore cannot prove the charger is safe.
- Keep secrets, serials and personal data on this host. Keep raw evidence
  private and report only redacted results.

## Each run

- Before departure reserve enough battery, host storage and time for the
  guest fallback, BOOT restoration and Android health checks.
- Hold one target lock through final health. Before departure verify the
  exact handset, firmware, healthy starting state, retained original BOOT
  hash, both APs and a demonstrated, currently usable Download restore path.
  Keep image identities in the task or catalog. Preserve the physical
  connection and stop on ambiguous identity or loss of recovery. Download
  has no handset serial. Never substitute another phone on the bound port.
- Keep a diagnostic observation path independent of the feature under test.
  Bound waits and preserve evidence even when boot or observation fails.
- Record intent before each control or transfer. Never retry an uncertain
  effect. On failure or timeout attempt only the remaining safe recovery.
- Restore the original BOOT automatically on the bound Download endpoint.
  Verify fresh Android health and original BOOT before another run.
  Require a changed Android boot after a possible transfer. If interrupted
  before either transfer and already on healthy original Android, close
  by observation alone. Never repeat the Download command to recover.
  Stop and report failed or uncertain recovery. Keep the original owner.
- Allow recoverable failures. A failed boot, missing observation or negative
  experiment may be followed by another in-scope run after verified recovery.
