# First S22+ installed-service reconnect trial

The operator-owned SM-S906N / g0q / FYG8 booted the qualified M2 image.
Both CPU witnesses passed the eight-CPU check before the storage permit.
Installed Debian ran as PID 1. The signed service record reported
`WORKER_DIED` at guest uptime 74.107 s. The station child died from
signal 6 (SIGABRT). Neither a DHCP lease nor a verified WLAN outage was
recorded. All three SSH slots remained unopened. This boot left USB SSH
during an outage and LAN SSH after reconnect unproved.

The final signed sample at 74.761 s counted 8,828 admitted SCSI commands
and zero completed writes. The supervisor reported zero surviving service
processes. It could not verify all worker exit statuses and the full cleanup
predicate was false. The result is `NO_PROOF`.

## Two independent failure points

The handset-only endpoint check uses two 256-byte destination buffers for
`realpath`. A host rebuild matched both the code and read-only data
sections of the delivered ARM64 supervisor byte for byte. Its station
routine calls the fortified libc entry, which rejects a destination smaller
than 4,096 bytes. The wired VM fixture skips that endpoint check.
This explains how ordinary endpoint discovery can cause the observed
SIGABRT. The signed report carries the signal and has no stack trace.

After the signed service result, the host stored the per-slot session exit
status as a JSON array. Its decoder returned a Python tuple for each of the
three slots. Those three fields accounted for the entire difference during
return-intent validation. The time ordering passed. The original connection
record showed no complete control send, no ACK bytes and no confirmed EOF.
The machine stopped the early return and kept the original recovery owner.

An isolated host comparison used `PATH_MAX` buffers and a JSON-compatible
session value. The supervisor cross-compiled as static ARM64. Under ARM64
user emulation the corrected endpoint check accepted matching synthetic
sysfs links and chip identity and rejected a changed chip identity, with
the managed-interface response held fixed. The corrected decoder reproduced
the sealed return intent from the original
captures. This check left the consumed run and its reviewed code intact.
The private proposal is
`workspace/private/analysis/s22plus-m2-run1-corrections-20261203/proposed.patch`.

## Original Android return

The original owner observed the exact Download endpoint in the reserved
window, transferred the original FYG8 Android boot image once, and
verified fresh rooted health against all seven raw captures on a changed
boot ID. The candidate was also transferred once. The final state was
`ANDROID_CLOSED_HEALTHY` and the device owner was released. The host
observed Download arrival, but the evidence cannot attribute its trigger.

| Seconds after grant | Journal event |
| ---: | --- |
| 29.076 | Candidate transfer complete |
| 129.450 | Conditional return intent recorded |
| 129.562 | Host stopped before sending the complete return control |
| 621.037 | Original Android transfer started |
| 622.595 | Original Android transfer complete |
| 677.710 | Fresh rooted Android health verified |

The original terminal record has SHA-256
`0cdf98f5df96e9fd1c59a87972a5c71d9f0e7d3404a7b49792f2b451f123fd39`.
Host rederivation from the preserved recovery and health records reproduced
every byte of that JSON. The historical task close command compares Python
values before serialization and rejects the slot status tuples on reread.
An independently reviewed, host-only finalizer compared the entire
serialized terminal, checked 6,983 raw captures, and published the paged
raw index, canonical timeline and task closure. The connector verified
`CLOSED_BY_ORIGINAL_OWNER`. The goal reader still reports
`previous journal is unresolved` for milestone progression.
The closure SHA-256 is
`7e7218edff23e90e68243dd2ec87e0b59fe37fcb663aaac28a64a12c66619a45`.
The terminal, journal, reporting provenance and captures remain under
`workspace/private/outputs/s22plus-m2-reconnect-h0-20261203-1/task-1/`.

## December 4 corrected candidate

The successor contains the corrected ARM64 supervisor and JSON decoder.
The loader passed 20 checks and three QEMU exception-level cases. Both
separate package copies produced the same boot-only AP, SHA-256
`cc9d9fa5982fab284ddc35f188266c0c92a2fd9dbda6ca16b041bfb0b9b73e18`.
The archive check covered 90 entries. The isolated Odin parser accepted
the final delivery. The kernel, device tree, modules and original Android
image retain their qualified identities.

On the VM's two virtual network links, the normal exchange authenticated
the first LAN, outage USB and second LAN sessions. The extra-association
control authenticated the first two and left the last unopened. Both
exchanges verified the signed final record and the return acknowledgement.
The isolated host suite passed 185 tests. Independent review accepted
the corrected image, exact first-trial evidence and host execution path.
The goal reader preserves the first M2 `NO_PROOF` and selects the same
milestone for this successor. Terminal backend v101 is connected. The new
task SHA-256 is
`36805a237548b9d5937d94691986be825c9585fc963ef7ea131e1e1e2ebb6031`.

### Attended result on December 4

Android accepted the Download request. During the transition the runner
could not read the target port's USB bus number. Both the candidate
arrival census and the automatic recovery census had observed one live
Download endpoint on a different port. The host subsequently showed two
Download devices, one on the expected S22+ port. The journal and raw
transfer directory contained no candidate transfer intent, launch or Odin
transfer capture. The Debian candidate and the three SSH checks did not run.

After the operator disconnected the other device, only the expected S22+
remained. The stopped original owner verified its endpoint, transferred the
original Android boot image once and verified all seven health captures on
a new Android boot ID. The connector recorded `CLOSED_BY_ORIGINAL_OWNER`.
The scientific result is `NO_PROOF` and the one-operation grant is consumed.
The goal reader's successor check requires a completed candidate transfer.

| Seconds after grant | Journal event |
| ---: | --- |
| 13.25 | Android departure confirmed |
| 15.72 | Candidate endpoint identification stopped |
| 16.27 | Automatic recovery observation stopped |
| 188.59 | Original Android transfer complete |
| 242.85 | Fresh rooted Android health verified |

The task closure SHA-256 is
`1dcee1d4b6071c5e107a7bd130d1f88744e314eaaf67630952211617dee347b3`.
The raw index, canonical timeline and terminal are under
`workspace/private/outputs/s22plus-m2-reconnect-h0-20261204-1/task-1/`.

### New owner preparation

The global registry confirmed that the qualified corrected AP had no candidate
claim. The new owner reuses its exact bytes and checks the preceding zero
candidate transfers and one original-A transfer against the retained journal,
raw captures and final health. The goal reader preserves five proved topics.
The new pre-departure check runs the pinned Odin executable with its list
option and records both output streams before the Android command. The real
binary passed in an isolated empty USB view. Host tests covered successful
empty output, a listed endpoint, and an enumeration failure. The last two
stopped before departure intent. The independently reviewed backend is v102.

### December 4 handset pass

The new owner verified an empty Download census, transferred the corrected
AP once and observed the three authenticated SSH sessions on the same
installed Debian boot. The guest witness times below are milliseconds
after boot, independent of elapsed host time from grant.

| Session | Open (ms) | Close (ms) | Result |
| --- | ---: | ---: | --- |
| LAN on first DHCP lease | 82,031 | 84,413 | Authenticated |
| USB during verified WLAN outage | 85,021 | 87,275 | Authenticated |
| LAN after reassociation and second DHCP lease | 91,727 | 94,087 | Authenticated |

The final signed record at 94,846 ms reported exactly two associations,
successful cleanup with zero surviving service processes, and zero
completed SCSI writes. The host verified the original-stream early-return
exchange. It finished transferring original Android A at 156.462 s after
grant and verified changed-boot rooted health from seven raw captures at
210.597 s. Both the candidate and original A were transferred once.

The original owner closed healthy with `PASS_INSTALLED_SERVICE_RECONNECT_V1`.
The goal reader rederived the pass and includes M2 among its six completed
topics. The closure SHA-256 is
`14673e298362e8b8b2380298d5cf90352ca82b0463fd7bec4d5b218ca0a42e43`.
The raw index, timeline, source snapshot and terminal are under
`workspace/private/outputs/s22plus-m2-reconnect-h0-20261204-2/task-1/`.
