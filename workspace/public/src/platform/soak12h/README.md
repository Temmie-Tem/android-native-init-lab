# FYG8 V2 idle soak design (H0 only)

Can one boot stay reachable at idle for 43,200 seconds, and what
does the last independent sample say when reachability changes? Stop the
comparison at the first negative. No bulk traffic, injected CPU load,
or bulk storage. The original VM observer and the prospective SK02 board
composition are separate builds.

* Inherit the pinned LISTENER_01 observer preamble, private mounts and
  passive socket. The RAM firmware directory is visible from both mount
  namespaces. Authenticate the USB stand-in before configuring the station.
* Two restricted virtual networks carry short authenticated HTTP messages.
  Use a fresh key per VM in tmpfs. Challenge each reply and bind the path,
  request, boot and cursor. Record bounded evidence on the host. An SSH
  identification exchange measures reachability only.
* The guest owns sampling on an absolute BOOTTIME schedule, independent
  of reads. It keeps bounded counters and one overwrite ring. The host
  checks both WLAN services every minute, reads deltas on USB every fifth
  minute and on WLAN failure. Allow a second read in the same slot.
  One live WLAN service is sufficient. If only the SSH banner succeeds,
  send a signed banner witness with an exceptional USB pull. Use WLAN
  for the last ring after two USB misses. See the [run 2 timing bounds](../../../../../docs/reports/S22PLUS_V2_SOAK12H_H0_2026-12-17.md#run-2-path-loss).
  Log both ends of every USB transaction, including unsuccessful setup.
* Fail closed on incomplete coverage, stale samples, authentication errors,
  gaps or ambiguous identity. Invalid evidence cannot become a healthy run.
  Both paths disappearing is an observation. Only a new authenticated
  boot proves a reset. Timing correlations are hints.
* Prove the 12-hour schedule with a scaled VM, exercise faults, then
  qualify the same guest at real speed for at least 30 minutes. The
  shorter control cannot earn a 12-hour verdict. Keep recovery accounting
  separate from observations. See the [qualification report](../../../../../docs/reports/S22PLUS_V2_SOAK12H_H0_2026-12-17.md)
  for the first VM results. During SK02, a local `STOP` file beside the
  host's `station/trace.jsonl` stops probing and leaves return to the
  original owner and the guest silence timer.

## SK02 board and review

`build_board.py` selects distinct physical and VM inputs. `station_soak_vm.py`,
`station_model.py` and `station_faults.py` exercise only diskless virtual guests.
`package_soak.py` checks the board carrier and runs the isolated parser.
`seal_soak.py` replays the evidence and publishes a private H0 delivery.

Run 2 has a fresh owner, credentials, catalog and BOOT. Run 1 remains
consumed. Its healthy task closure is the direct predecessor. The contract
and both review records must cover the new run before attended preparation.

Absolute archive paths matter. After the predecessor closes, the operator
can stage the same unconsumed AP in a new checkout with `stage_delivery.py` and the
absolute retained checkout path. This writes only new private files in
the destination and rechecks the exact new path in isolation. The operator
patch must include the proposed catalog seal. Keep the original evidence.
After committing that patch, use `review_soak.py` with a fresh private
review directory name and the base commit to generate both review inputs.
Neither helper issues a grant or changes a review or contract.

Before review, `review_soak.py prepare <review-directory-name>` stages
the attended candidate and rollback inputs under the private proposal's
`task-1/`. Use `review_soak.py inspect <review-directory-name>` to recheck
the same inputs against the committed deployment. `PREPARED_PENDING_REVIEW`
leaves the live owner directory absent. After both reviews are accepted,
use the ordinary attended prepare step to bind the signed review into the
actual task before D0.
