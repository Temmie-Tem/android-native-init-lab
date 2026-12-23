# S20+ lean contract

This draft is inactive. Only the live AGENTS.md registry can select the
promoted contract for the operator's Galaxy S20+ 5G SM-G986N / y2q /
G986NKSS8IYC2. Keep pending owners under their original terms. Never
transfer authority, evidence, payloads or recovery between handsets.

## Session

- Only the operator may issue, change or renew a grant. Bind the individual
  handset, scope, end time and attendance. One grant covers repeated runs,
  fixes and image swaps in scope unless limited to one AP digest.
- Ask before taking a new kind of risk. Removing the grant revokes it.
  Stop new experiments on expiry, withdrawal or loss of required attendance.
  Finish the reserved recovery.
- An attended run requires an awake operator at home who can enter Download
  physically. In a `mixed` session pass `present=True` only on the operator's
  word for this run. Only that exact boolean counts as attended. Otherwise
  the run counts as away (`unattended`), including while the operator sleeps.
  Fixed `attended` and `unattended` grants keep their modes.
- For every away run the operator must list in `hands_off` an original
  attended lean `result.json` for this handset and scope, confirming no
  intervention. Require both transfers confirmed, fresh Download before
  any key cue, no report of keys and healthy Android closure. Fixed
  `unattended` requires an original healthy result reporting `self`. In
  `mixed`, listing can confirm `unknown` and a matching health-only
  `recover()` can verify closure after the completed restore.
- Use the same AP digest as the listed run. Only `mixed` also permits a
  different AP if the task's `unattended` field explains in nonblank text
  why the return mechanism is unchanged. Keep any grant AP limit. The
  caller must check that explanation and the following exclusions.
  Changed return, guardian or watchdog code needs independent review first.
- Never run unattended for the first boot of a new kernel or DTB, released
  memory reservations, a first charger or PMIC change, a first storage
  driver, any guest storage write or a screen that stays lit.
- Stop unattended runs if an away run has a departure record but no
  healthy original result, or if it needs `recover()`. Also stop on
  reported keys or missing pre-cue Download.
  A wedged phone waits for the operator. Preserve pending recovery.
  After checking the phone, only the operator can clear each stop by
  listing its run directory name in `checked_runs` in a new grant. Keep
  those names on renewal. Timestamps, renewal alone and successful
  recovery never clear a stop.
- Independently review changes affecting charging, PMIC, partition writes,
  recovery or watchdog once. Image swaps and fixes need no rule changes.

## Damage prevention

- Transfer only BOOT through AP.tar.md5 with one regular boot.img.lz4
  decoding to exactly 64 MiB. Return only the retained original Magisk BOOT.
  Other partition or UFS writes, including guest filesystem writes, require
  separate explicit operator approval outside this runner.
- Preserve the bootloader, physical Download entry and hardware protections.
  Never program fuses or make irreversible changes.
- Stay within stock clock, rail and brightness limits. Turn the panel off
  for runs over ten minutes. Only switch charging on or off. Never increase
  limits, change setpoints or override protections.
- Enforce thermal stops on the handset even after host loss. Stop on unsafe
  or missing required readings. On known danger isolate power and make the
  hardware safe before recovery. Restoring BOOT cannot prove charger safety.
- Keep secrets, identifiers, personal data and raw evidence private on this
  host. Report redacted results only.

## Each run

- Hold one target lock through final health. Check both APs, rooted Android,
  exact firmware, original BOOT and demonstrated Download recovery before
  departure. Reserve battery, host storage and time for fallback and return.
- Keep the same connector under operator control. Never substitute a phone.
  Bind Android and fresh serial-less Samsung SM8250 Download to USB 2-2.
  After a host reboot, recover() may rebind new host identifiers only
  on the same physical Type-C path and both original hub ports.
  Stop on ambiguity or loss of recovery. Never select the S22+.
- Record intent before each control or transfer. Reboot to Download once,
  send one candidate and observe its USB2 peer passively. Bound waits.
  Keep optional ACM independent of return. Allow time for the guest's own
  request, then cue physical Download keys if needed. Release all keys
  on arrival. Wait for stable Download before restoring. Keep arrival
  separate from the attendant's report. `self` means the attendant
  confirmed no intervention. `keys` means keys were used. Neither proves
  what caused the reboot. Preserve unknowns.
- Restore original BOOT once on the verified endpoint. On failure or timeout
  keep the owner for explicit recover(), including late Download. Never
  replay an uncertain control or transfer. After possible restore, check
  health only. Before either transfer, healthy original Android can close
  by observation alone. Require a changed boot after a possible transfer.
- Verify fresh rooted Android and exact original BOOT. Collect the bounded
  /proc/last_kmsg recorder summary only on the first return boot. If
  observation broke before its boot ID was recorded, skip the scan. Missing
  diagnostics or a failed candidate may be followed by another in-scope
  run after verified healthy closure. Report unresolved recovery and stop.
