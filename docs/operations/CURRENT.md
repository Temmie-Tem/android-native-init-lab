# Current experiments · 25 December 2026 (KST)

Start with one row. Read its contract before planning a run. This page
summarizes the two lean logs. It cannot show live ownership or grant access.

| Handset and process | Last evidence | Next question |
| --- | --- | --- |
| S22+ SM-S906N / g0q / S906NKSS7FYG8 · [contract](S22PLUS_LEAN_CONTRACT.md) · [runner](../../workspace/public/src/scripts/revalidation/s22plus_lean.py) | [Runs 28–35](../reports/S22PLUS_LEAN_RUNS_2026-12-23.md) showed six hours of RAM Debian on 7.2.11 and on 7.3.11 without a Wi-Fi drop, a self restart, a watchdog reset that brought the phone back, and server7, a separate Debian on `native_data`, for 30 minutes with a verified clean close. | [restart2](../reports/S22PLUS_RESTART2_WIFI_H0_2026-12-25.md): does Wi-Fi return after a restart. Then a second server7 start on the same disk session. Away runs wait for an image that [keeps the RDX reservation](../reports/S22PLUS_RDX_AWAY_H0_2026-12-25.md), first attended. |
| S20+ SM-G986N / y2q / G986NKSS8IYC2 · [contract](S20PLUS_LEAN_CONTRACT.md) · [runner](../../workspace/public/src/scripts/revalidation/s20plus_lean.py) | [Runs 45–54](../reports/S20PLUS_LEAN_RUNS_2026-12-24.md) served Debian for 30 minutes and passed base v1.3 in its short form. Idle power stays near 240 mA. Wi-Fi power saving already helps, three other switches showed nothing above the 11 mA limit. | Base v1.3 for 30 minutes, then six hours. [Where Linux storage goes](../reports/S20PLUS_DISK_SERVER_H0_2026-12-25.md): one pinned file inside userdata is recommended and awaits the operator. |

## Decisions

The agent chooses the comparison, host tests, fixes and in-scope images.
Leave new storage writes, partition changes, purchases, pushes, public
exposure and contract changes to the operator. Only the operator grants,
renews or changes a session and confirms presence. Ask before new risk.
S20+ has no guest writes. On S22+ revision 176 allows writes to `native_data` only
with an explicit `storage` consent in the operator's grant.

## From question to close

1. Pick one observable result. Check the previous owner first. Preserve
   pending recovery on its original terms. Bind the task and AP to this phone.
   Review changes to charging, PMIC, partition writes, recovery or watchdog
   independently once. Review changed return or guardian code before away use.
2. Check current grant, scope, expiry, AP limit and attendance. Attended means
   awake, at home and able to enter Download. In mixed mode only the operator's
   word for this run permits `present=True`. Away requires a listed attended
   hands-off result, the target's return evidence and no uncleared stop.
   Only mixed allows a different AP with a checked unchanged-return explanation.
   Apply all exclusions in the contract, including first boots and guest writes.
3. Keep the target lock through health. Verify handset, connector, firmware,
   starting Android, both APs, original BOOT and usable Download recovery.
   Reserve battery, disk and time. Keep hardware protections and on-device
   thermal stops. Turn the panel off for runs over ten minutes.
4. Record intent before each control or transfer. Enter Download once, send
   one BOOT candidate, observe within bounds and retain diagnostics. Keep
   S22+ observation independent. On S20+ distinguish arrival before a key
   cue from a witness reporting `self`, `keys` or unknown.
5. Finish reserved recovery even on expiry. Restore original BOOT once on
   the bound endpoint. Never repeat uncertain effects. After possible restore
   check health only. Require fresh healthy Android, original BOOT and a
   changed boot after possible transfer. Before any transfer, healthy original
   Android can close by observation. Keep unresolved owners and stop.
6. Record the experiment result separately from `ANDROID_CLOSED_HEALTHY`.
   Even a negative can close healthy. Check away stops before another run.
   Only the operator can clear them after inspection in a new grant.

Keep raw records and `result.json` under `workspace/private/runs/s22plus-lean/`
or `workspace/private/runs/s20plus-lean/`. Append redacted “Run N” entries
to the matching dated log above. Use its own sequence, KST, image or short
AP digest, observation, return, closure and remaining question.
