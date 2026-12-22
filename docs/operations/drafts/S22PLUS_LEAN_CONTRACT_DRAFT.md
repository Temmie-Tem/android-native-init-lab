# S22+ lean contract

While in drafts this contract is inactive. Apply it only when live AGENTS.md
registry selects the promoted lean contract for the operator's Samsung Galaxy
S22+ SM-S906N / g0q / S906NKSS7FYG8. Never transfer authority, artifacts or
recovery between devices. Preserve existing open recovery owners.

## Session

- Only the operator may issue, change or renew a session grant. Bind the
  individual handset, experiment scope, end time and attended or unattended
  mode. One grant covers many runs, including in-scope image swaps and fixes
  unless the operator limits it to one AP digest. Remove the grant to revoke it.
- Ask the operator only before taking a new kind of risk. Do not extend an
  expired or revoked grant. Stop new experiments on expiry, revocation or
  loss of required attendance. Finish the reserved recovery.
- For attended runs the operator must be able to enter Download physically.
  For unattended runs require one earlier attended run of this exact image
  on this handset that returned and closed healthy without a hand on the
  phone. That does not prove recovery from every stall. A wedged phone then
  waits for the operator with all further runs stopped.
- Require one independent review only when code affecting the charger,
  PMIC, partition writes, recovery or watchdog changes. Review the changed
  behavior once. Image swaps and bug fixes need no contract amendment.

## Damage prevention

- Write only BOOT through a single-member BOOT AP. Any other partition or
  UFS write, including from a running candidate or filesystem, requires
  separate explicit operator approval outside this runner.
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
