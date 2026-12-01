# S22+ installed Debian census on mainline, December 2

The attended V21 run on the FYG8 S22+ completed a read-only comparison of the
Debian installation on UFS native_data. The authenticated report reached
`DONE` with census errno zero. The original Android boot image was restored.
The seven final health captures verified the original boot and supporting
partition hashes, root access and a new Android boot ID. The original owner
closed the task as `ANDROID_CLOSED_HEALTHY` (receipt `fbfe6ae7bfc7…`)
after one candidate transfer, one rollback transfer and three controls.

| Measure | S22+ | ARM64 VM fixture |
| --- | ---: | ---: |
| Archive entries compared | 9,007 | 9,007 |
| Matched | 9,004 | 9,004 |
| Changed | 3 | 3 |
| Missing | 0 | 0 |
| Boot-input mismatches out of 8,175 | 0 | 0 |
| Directories enumerated | 1,006 | 1,006 |
| Names encountered | 9,076 | 9,070 |
| Names outside the original archive table | 69 | 63 |
| Regular file bytes hashed | 199,364,898 | 199,364,898 |

The legacy six-file comparison also matched. The UFS disk was marked read-only,
the kernel mount had no journal replay, the module had no write window, and
the SCSI gate refused zero commands. The mount released successfully and the
first block still matched the clean digest measured after ML069.

The scanner observes names in the directories it visits. It does not enumerate
unlisted subtrees, except for the fixed implicit parent. Equal change counts
and byte totals do not identify the three changed paths on the handset. The
six-name difference is a net count. The report has neither the names nor
per-path digests for those differences. The next root-admission measurement
must distinguish expected package and runtime entries from changes to
executable startup inputs. Installed PID 1 and Wi-Fi SSH remain open.

## Return and timing

The host received the complete USB report and requested Download on the same
connection. The handset acknowledged the request. The operator did not have
to replug or use a key combination. Times below are seconds from grant opening.

| Completed event | Seconds |
| --- | ---: |
| Initial Android departure for Download | 21.7 |
| Candidate transfer | 34.7 |
| Mainline evidence and return handshake | 157.5 |
| Original Android image transfer | 183.1 |
| Final Android health | 227.8 |

The single-use task hash begins `5134fb63`, the census AP begins `377b5064`,
and the rollback AP begins `d2373bf8`. Private receipts are under
`workspace/private/outputs/s22plus-installed-root-census-h0-20261201-1/task-1/`.
The signed report and final Android health were independently rederived from
the saved raw captures on the host. The preceding [preparation and VM
comparison](S22PLUS_MAINLINE_DEBIAN_ROOT_5A_H0_2026-12-01.md) describe the
scope of the measurement.
