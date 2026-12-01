# S22+ installed Debian path comparison before the root switch

The [V21 handset run](S22PLUS_MAINLINE_DEBIAN_ROOT_CENSUS_V21_RUN_2026-12-02.md)
reported three changed archive rows and 69 names outside the archive. The VM
reference reported three and 63. In both cases the scanner hashed 243,050
fewer bytes than the regular files in the installation archive. With zero
missing rows and zero boot-input mismatches, an exhaustive size comparison
found six possible sets of positive-size files whose sizes sum to that
deficit in at most three noncritical rows. Their intersection was empty.
A same-size content change or a zero-size file can also affect the changed
count without reducing the byte total. V21 therefore cannot identify the
physical paths.

## V22 measurement

V22 collects path evidence during the existing read-only comparisons and
directory iterations. It records the first eight differing one-based table
row IDs and a missing bit. For the first 80 unlisted names it records the
parent directory ID and the first 64 bits of SHA-256 of the complete relative
path. The host can map these to a bounded dictionary of paths from the
installation, retained package records, known producer paths and the ML069
marker. An unknown fingerprint retains its parent category. A fingerprint
match describes a name only. Counts and the census errno distinguish a
complete list from truncation or a partial scan.

## ARM64 fixture results

The production scanner ran in the floor-kernel VM on read-only block devices.
A host harness placed the observed scanner words in authenticated V22 test
frames and decoded them through the normal result parser.

| Guest fixture | Differing reference rows located | Unlisted names | Dictionary matches | Unresolved names |
| --- | ---: | ---: | ---: | ---: |
| Retained P463 | 3 | 63 | 63 | 0 |
| Changed init permission | 4 | 63 | 63 | 0 |
| Six additional entries | 3 | 69 | 68 | 1 |

The first case located dpkg's status and status-old files and wtmp. The
second also located `usr/sbin/init`. The third fixture was a separate sparse
clone with six deliberately added names including one under `etc/init.d`.
It reproduced the handset's V21 counts, directory total and hashed-byte
total exactly. V22 located that unknown name under the startup directory.
This is a counterexample to admitting execution from the V21 totals.
It does not identify any of the six additions on the handset.

The earlier VM switch verified an installed init inode as PID 1. The
current handset image still boots the RAM SysVinit as PID 1 and launches its
observer as a child. Installed-root execution needs its own same-boot
admission, PID 1 handoff, surviving timer, USB observation and original-A
return. No V22 locator authorizes that handoff.

The V22 AP hash is `794a81bac97a2936c00ea03d61e7c42c6cd22432678fc26800feb1b7ada94446`.
Both packaging passes matched. The loader passed emulated placement and
exception-level checks. The pinned Odin accepted both this AP and the original
Android rollback at their delivery names with USB isolated. The reviewed
owner must bind this AP, the deny-write module and the original-A predecessor.
Host evidence is retained under
`workspace/private/outputs/s22plus-root-delta-h0-20261202-1/`.

The independent review covered the module, complete and partial report
semantics, the canonical boot package, original-A rollback and the v89
backend with unchanged resident workers. The new capability digest begins
`484d7f23` and the pre-approval observer reproduction begins `57d7e4ba`.
The focused regression run completed with 266 passing and six skipped tests.
The previous healthy V21 closure is the new task's predecessor.
The first V22 single-operation proposal begins `fac7a403` and its run
directory is `workspace/private/outputs/s22plus-root-paths-h0-20261202-1/`.

## Refreshed owner after the S20+ contract update

S20+ changes updated the common details and their pin in AGENTS.md. The v89
bridge detected the stale source binding before device control. The original
V22 preparation had only preapproval readiness records. The independent
review found that just those two source digests changed. It verified the
same 28 evidence records, package, rollback, reproduced observer, S22+ scope
and USB recovery conditions. The v90 backend has the same 152 source paths
and unchanged resident workers.

The successor capability begins `ae5f2832`, reproduction `88ddadd3` and
single-operation task `f8fb5db0`. Its preparation directory is
`workspace/private/outputs/s22plus-root-paths-h0-20261202-2/`. The old
proposal remains historical. Attendance and exact approval apply to the new
task. An observed path can inform the subsequent root-switch design only
after the census and original Android return.
