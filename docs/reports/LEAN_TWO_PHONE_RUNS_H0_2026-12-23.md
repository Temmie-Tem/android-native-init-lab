# Two lean phone runs on one PC · 23 December 2026

**READY for one phone at a time, overlap only after each phone has passed one such run.** Two independent reviews followed version 2. The confirmation review of version 3 found one remaining defect: an interrupt between publishing the restore intent and starting the tool marked an unused restore as spent. `lean_boot.send` now reports it as a refusal, with a test that fails without the fix. It named no other software blocker for overlap.

**Accepted risk, maintainer decision.** The USB number reuse case below needs one `open()` call to pause between its permission check and the usbfs lookup while its phone disconnects and the other phone receives the same number, which takes about 120 further enumerations or a host controller restart. The window is microseconds and one enumeration takes hundreds of milliseconds. No tool change is planned for it.

These are H0 results on base `4170fef4f9`. No phone, real USB node, real ADB, live owner or grant was used, and no contract was edited.

## First use on the phones

**S20+, 16:43.** Candidate and original BOOT transfers, both censuses and the health check worked in the sandbox (`7fd2da23…`).

**S22+, 16:50.** No candidate was sent (`86c5cfff…`). The one snapshot taken as Download appeared failed with `usbfs endpoint changed during snapshot`, because udev was still setting the owner and mode of the new node. The runner then restored the original BOOT through the sandbox and closed healthy. The S20+ code already repeated this read. `_settled` now waits up to ten seconds for two equal reads on the S22+ side too, only before any intent. A short independent review objected to the 0.25 s step at the deadline; the step is now capped by the time left, and the restore window is far longer than one step.

## What runs independently

The [FYG8 runner](../../workspace/public/src/scripts/revalidation/s22plus_lean.py) and [IYC2 runner](../../workspace/public/src/scripts/revalidation/s20plus_lean.py) share [lean_boot.py](../../workspace/public/src/scripts/revalidation/lean_boot.py). Each holds a shared lock on the validated legacy registry inode and an exclusive lock on its own runs directory through health, also for `recover()`. A legacy exclusive session excludes both. There is no transfer queue, peer presence proof or shared transfer deadline. All programs need the same private tree and lock inodes. Tests used disposable registries.

| Handset | Download port and serial-less product | Decoded BOOT |
| --- | --- | --- |
| S22+ FYG8 | `usb:2-1.3`, `SAMSUNG USB` | 96 MiB |
| S20+ IYC2 | `usb:2-2`, `SM8250` | 64 MiB |

Normal waits, S20+ key cues and settling use the local connector and previous generation. Verify the exact Android identity, single BOOT member and decoded hash. Revalidate the owner, pinned AP and tool, lane, device birth and identity, and time limits across intent publication. Supply the canonical USBFS path via `-d`. Empty startup census must see nothing. The bound census must list exactly that path without stderr before intent.

Each normal process sees a private root, empty sysfs, no procfs, no network, dropped capabilities, minimal libraries, read-only tool and optional AP, and a private /dev with at most one device bind from the held O_PATH descriptor. The shell compares mounted filesystem device, inode and rdev before proceeding. No entire bus mount from the [older wrapper](../../workspace/public/src/scripts/revalidation/s20plus_g986n_uniloader_android_f1.py) is carried over.

## Version 2 review and failure handling

| Finding | Version 3 disposition and evidence |
| --- | --- |
| 1. Reused USB device number | **Open for overlap.** Normal removal revokes new unprivileged opens. An open already through permission checking can reach device lookup later. See the source trace below. |
| 2. Setup failure consumed the restore | **Fixed for proved non-launch.** Both completion parsers require the marker followed by the correct AP and selector. The table below separates a local refusal from uncertainty. Only an unused restore can go through fresh identification on explicit recovery. |
| 3. Two stranded owners | **Fixed.** A pending peer no longer vetoes exclusive original-only recovery. Check sole host Download and vacant peer routes before census and on both sides of intent. The fake peer returned at intent and blocked launch, then removal allowed one restore with its owner unchanged. A running peer still excludes legacy mode. |
| 4. Supervisor dies mid-write | Transfers omit `--die-with-parent` so supervisor death alone cannot interrupt an active write, while censuses retain it. The external 240 s timeout with 2 s escalation survives Python death, and a surviving runner waits for bubblewrap’s `--sync-fd` to close before accepting complete capture. |
| 5. Free space and metadata | **Mitigated.** One admission floor of 4 GiB available and 4,096 free inodes, tested independently. Each run still allocates 64 MiB plus two 8 MiB zero-length KEEP_SIZE streams for its own automatic restore. The floor is a point-in-time check. External writers can still exhaust space. |
| 6. ADB daemon inherits locks | **Fixed in the launcher.** The 15 s supervisor retains the registry, phone and run leases. Its child closes all three before executing the pinned reboot client. All three were reacquired while a fake detached daemon remained alive. Real server replacement remains untested. |
| 7. Crash after preparation | **Fixed.** Under the same phone’s lease, require no owner and preserve departure captures, results, intents and recovery histories. A lone `download.json` survives cleanup but no longer pins the abandoned reserve or empty prepared streams. |

The owner digest covers the `lean-port-v3` discriminator in `download.json`. New admission accepts a matching peer owner even if the runner died. Legacy or invalid peer bindings and an old S20+ campaign still block admission. Older owners require exclusive continuation under their original terms. Shared research intent and own-owner stops remain. Legacy recovery checks both IYC2 Type-C routes or the FYG8 hub aliases and port state, as applicable. Keep the peer physically absent throughout fallback. A last host check cannot prevent a new attachment.

Explicit recovery uses fresh streams. Reopening or moving abandoned prepared files safely would require verifying their provenance and changing the capture writer’s exclusive-create rules. The small change keeps those rules intact. Budget for fresh metadata and streams, including after a crash.

### Restore classification

The new transfer intent names the producer format. After the inode and executable checks, a successful write of `LEAN_ODIN_EXEC_V1` plus newline to the captured stdout is mandatory immediately before exec, including in legacy mode. A marker proves possible launch. It does not prove an upload.

| Observation | Disposition |
| --- | --- |
| Failed or wrong census, no transfer intent or output | No write. Preserve the owner if recovery cannot finish. |
| Final callback refused or Popen failed before a child, empty verified captures and no return code | Unused. Missing timeout exercised this path. |
| Finished marked-format producer, intact receipt and streams, empty stdout and stderr | Unused. Includes exit 125 for inode mismatch or absent executable and a kill before the marker. Exit status alone never suffices. |
| Empty stdout and a single recognized setup diagnostic from bubblewrap or timeout with setup status 1, 126 or 127 | Unused. Covers missing or failing bubblewrap after a good census. Other diagnostics fail closed. |
| Marker, partial output, even a parse error after the marker, or any uncertain capture after intent | No retry. Require the full valid transcript for completion. On uncertainty preserve the owner and check Android health only. |
| Missing, corrupt, timed-out, still-live or truncated post-intent capture | No retry. Older unmarked histories never acquire the new empty-output rule. Their exact historical local rejection remains recognized. |

The [S20+ tests](../../tests/test_s20plus_lean.py) inject each launch failure after a successful fake census. The [S22+ tests](../../tests/test_s22plus_lean.py) also exercise fresh recovery, swapped identities, uncertain restore and a peer run and recovery during the station soak. Re-entry at a recycled path, wrong image, both phones in Download, dead owners, local key cues and inventory churn are covered with fakes.

## Kernel evidence for finding 1

`/proc/version_signature` reported `Ubuntu 7.0.0-48.48-generic 7.0.14`. I checked the [matching Ubuntu source package](https://archive.ubuntu.com/ubuntu/pool/main/l/linux/linux-source-7.0.0_7.0.0-48.48_all.deb) against APT SHA-256 `f830e195fd80fb933edba1ab185e476811a961bbefee87489b2d4a67921bab22`. The installed kernel config enables devtmpfs, POSIX ACLs and tmpfs ACLs. References below are to that package.

1. **Removal.** `drivers/usb/core/hub.c` lines 2325–2391, `usb_disconnect()`, marks NOTATTACHED and calls `device_del()` before `release_devnum()`. `choose_devnum()` at 2252–2269 can wrap. `drivers/base/core.c` lines 3941–3962 calls `devtmpfs_delete_node()` before bus removal. In `drivers/base/devtmpfs.c`, `devtmpfs_submit_req()` waits for completion (162–172). `handle_remove()` (368–396) checks ownership of the node, sets root UID/GID and clears 0777 via `notify_change()` before unlink. Its return value for the attribute change is ignored.
2. **New opens.** On successful revocation the non-root process loses access even through the held inode. In `mm/shmem.c`, `shmem_special_inode_operations` uses `shmem_setattr()`, which calls `posix_acl_chmod()` (1387–1389). In `fs/posix_acl.c`, `__posix_acl_chmod_masq()` (516–555) zeros the effective ACL mask from group bits. Named uaccess entries may remain but `posix_acl_permission()` (381–443) masks them. `fs/namei.c:acl_permission_check()` (433–480) skips the ACL lookup with no group bits. On an ordinary scratch file, chmod 000 left a named ACL ineffective. Reopening via the held O_PATH after unlink failed EACCES. An already-open file stayed readable. This only tests the permission distinction.
3. **Open in progress.** `fs/namei.c:do_open()` (4674–4676) calls `may_open()` and its permission check before `vfs_open()`. Then `fs/open.c:do_dentry_open()` and `fs/char_dev.c:chrdev_open()` reach `drivers/usb/core/devio.c:usbdev_open()` (1022–1067). It looks up `inode->i_rdev` through `usbdev_lookup_by_devt()` and locks the device it finds. A paused opener could already have passed access checks when removal and number reuse occur. NOTATTACHED rejects the old object but cannot identify a replacement found by number. Once open, `usbdev_do_ioctl()` (2600–2640) uses `ps->dev`, so an established session does not retarget on reuse.

No cross-write was demonstrated. The smallest proposed follow-up is a `USBDEVFS_CONNINFO_EX` check on **the same open file descriptor used by the transfer**, before any effect and after every reopen. Match bus, device number and full port count and chain against the fresh binding, bus 2 with [1, 3] for FYG8 or [2] for IYC2. Reject missing or inconsistent data. `devio.c:proc_conninfo_ex()` (1469–1499) derives this from `ps->dev`. A separate probe cannot establish that property for Odin. This requires support at the tool’s open boundary and remains unimplemented.

## Offline experiments and shared resources

This revision used installed bubblewrap 0.11.1 and timeout with a shell stand-in and regular scratch file only. Killing the shell before and after the marker gave **137 in both cases**. Only the first was unused. A simulated write finished after killing its supervisor (−9, 0.76 s total). A live one-second supervisor stopped a five-second simulation (124, 1.08 s). Wrong inode and missing executable gave 125, mount failure 1 and missing bubblewrap 127, all unused. The separate Python-death test held the locks until the child timeout. A stopped or dead timer, uninterruptible I/O or simultaneous host failures preclude a hard release guarantee. Establish quiescence before any further action.

Earlier H0 evidence used the pinned real Odin only inside private, synthetic views with zero real nodes. Empty listing returned nothing. Concurrent listings each returned their own regular-file descriptor path. Selecting the hidden sibling failed with no such file, selecting the visible fake failed descriptor validation, and neither uploaded. No real Odin invocation was repeated for this revision.

[Android health](../../workspace/public/src/scripts/revalidation/s22plus_native_target_io_v3.py) retains both full inventories and ambiguity checks. Lean FYG8 compares the selected row across the bracket. Legacy callers retain full equality. IYC2 uses its exact row and devpath. No runner explicitly restarts the server. IYC2 selects 5037, FYG8 inherits its environment. Server auto-start, version conflicts and malformed inventories can still disrupt health. Udev renumbering invalidates changed generations. No global rule reload or settle.

The [station](../../workspace/public/src/scripts/revalidation/s22plus_lean_station.py) alone uses the temporary UUID-bound, non-default NCM profile, existing LAN, UDP 48479, TCP 47649 and service peers 8080/2222. Neither runner creates a hotspot. Rebooting a phone that supplies the LAN would interrupt it. Shared disk, host load, external listeners and NetworkManager remain operational risks.

## First attended use after confirmation

1. Qualify one phone at a time. Physically disconnect the other and exclude every other Download-capable handset through final health. Reconcile both owners, campaign and research intent first. Verify the shared registry inodes, current attended scope, matching serial, connector, build, battery, temperature, rooted stock health, original AP and decoded resident BOOT hashes, size and demonstrated physical recovery. Check power, memory, process limits, free blocks and inodes, suspend settings and time budget. Avoid heavy writers and the station soak.
2. **Census only, before any candidate.** Under the target session lease with pinned tool and fresh private captures, run `lean_boot.census` on `view(tool)` and require no output. With original Android still installed, power off, hold both volume keys while connecting USB on the selected connector, then use only a short Volume Up at the ordinary Download warning. Follow the [physical key procedure](S20PLUS_G986N_USB_MUX_H0_2026-12-23.md) and stop on an unexpected screen. No ADB reboot.
3. Recheck the lane, fresh USBFS birth, product and serial absence with the target snapshot and identity checks. Hold `bound_node(path, inode)`. In a separate capture directory call `census(view(tool, path, node), directory, guard, fds, path)` with the held locks, tool and node descriptors. Require exit 0, exactly the expected path plus newline and empty stderr, and repeat the identity check. Use only `-l`, no AP, `run()`, `send()` or `recover()`. A listing cannot qualify transfer ioctls. Exit Download with [Volume Down and Side for about seven seconds](S22PLUS_FYG8_R4W1C2_SEALED_AP_PARSE_FAILURE_AND_NOAP_RECOVERY_DESIGN_2026-07-21.md). Confirm healthy original Android before a separate writing trial.
4. Under separately established authority, use one short attended candidate. Verify empty and bound censuses, the marked AP and USBFS transcript, real USBFS access and normal upload, guest observation, fresh Download return, complete sandboxed original transfer, changed rooted Android boot, exact resident original BOOT and healthy closure. Repeat separately for the other handset.
5. On census failure stop before transfer. Preserve the owner if automatic recovery fails. Only a proved unused restore permits fresh explicit recovery. For sandbox failure, `recover(legacy=True)` is the exclusive, single-Download, original-only fallback with the other phone disconnected. Never switch automatically. After possible restore launch, observe health only and preserve evidence for separately authorized emergency recovery if needed.

Hardware permissions, actual server replacement, USB address churn, power, controller resets, bandwidth and concurrent deadlines remain untested. Single-phone success cannot clear finding 1. Reassess overlap only after the same-descriptor issue is resolved and reviewed.

Revision 174 and the [FYG8](../operations/S22PLUS_LEAN_CONTRACT.md) and [IYC2](../operations/S20PLUS_LEAN_CONTRACT.md) contracts require target locks and preservation of pending recovery. Neither expressly bans healthy overlap. If the root pending-recovery stop is global, the following clarification would be needed before allowing new admission beside a pending owner. Proposed wording only.

> For FYG8 and IYC2 lean sessions, a pending recovery blocks new experiments on its own handset. An independently bound lean session on the other handset may proceed only when the pending owner supports per-phone isolation. Earlier owners retain global exclusion. Exclusive original-only recovery may proceed with a pending peer owner if the peer is physically disconnected and remains so throughout recovery. Preserve the peer owner unchanged.

## Tests and collector

Ran `python3 -B -m unittest discover -s tests -p <file>` per file with the worktree's `workspace/public/src` on PYTHONPATH and private scratch as TMPDIR. **288 passed, 6 skipped, 0 failed** across 294 cases. All nine changed Python files passed `py_compile`. The registry duplicate-claim test now uses its disposable fixture. Diff and local links passed.

| Test files in tests/ | Passed in order | Skipped |
| --- | --- | --- |
| test_s20plus_lean.py, test_s22plus_lean.py | 102, 85 | 0 |
| test_s22plus_native_target_io_v3.py, test_device_action_f1_consumed_candidate_registry_v1.py | 14, 13 | 0 |
| test_s22plus_base_v2_acm.py, test_s22plus_base_v2_delivery.py, test_s22plus_base_v2_registration.py | 10, 13, 17 | 0 |
| test_s22plus_lan_observation.py, test_s22plus_fyg8_p324_typec_lane_binding.py | 11, 9 | 0 |
| test_s22plus_boot_only_f1_transport.py, test_s22plus_wifi_odin_preflight.py | 8, 2 | 0 |
| test_s22plus_base_v2_acm_early.py, test_s20plus_g986n_connector_acm.py | 3, 1 | 3 each, missing inert donor and retained observer/capture fixtures |

[Collector](../../workspace/public/src/platform/base_v2/acm/collect.py) and [test](../../tests/test_s22plus_base_v2_acm.py) still match `611ec882ea` byte-for-byte, with 5 s per generation. Persistent denial remains an error. [BV21 sealing](../../workspace/public/src/platform/base_v2/seal_bv2.py) and [verification](../../workspace/public/src/scripts/revalidation/s22plus_v2_attended_registry.py) include the collector in the observer pins. Preserve earlier source closures or requalify. Lean loads the current diagnostic separately. No delivery was repinned.
