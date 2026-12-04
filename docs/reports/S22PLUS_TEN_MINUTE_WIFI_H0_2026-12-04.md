# S22+ ten-minute Wi-Fi service comparison on the host

The December 4 M3 handset result covered a short CPU load with WLAN disabled. The new question is whether
the installed Debian service stays reachable over the lab WLAN for ten minutes after a first successful
wireless SSH reply. USB provides an independent check on the same device, boot and installed root.
The first successful wireless reply starts the clock. Measuring only from power-on would count boot and association time.

## Paired service paths in the ARM64 VM

The retained ARM64 kernel booted the installed Debian SysVinit on a read-only modeled ext4 disk.
Two virtio network devices represented USB and the station-side LAN. The host offered a two-minute
DHCP lease on the LAN in a private network namespace. The client opened a new key-pinned, unprivileged
OpenSSH session for each checkpoint, with a fresh challenge. It checked the actual direct route,
interface, socket endpoints, guest BOOTTIME, installed root and boot identity. The raw session
receipts cover 601.36 seconds of guest time and 601.365 seconds of host monotonic time.

| Comparison | Observed result |
| --- | --- |
| LAN checkpoints | All eleven fresh sessions succeeded across the ten-minute window, including the last session after 600 s |
| USB controls | Early, midpoint and final sessions reached the same boot and root on the separate device |
| DHCP | 10 same-address renewals on the modeled station path |
| USB link down after final checkpoints | An additional fresh LAN session succeeded |
| Modeled LAN route lost in a separate VM | The host lost that direct route and a new USB session still succeeded |

The allocated disk extents matched the retained input before and after both VMs. An initial bring-up
fixture identified NICs by enumeration order and timed out before DHCP; the completed fixtures bound
the roles to their two declared virtual NICs. This comparison exercises Debian services, timing and
path attribution. It does not exercise 802.11 association, AP airtime, Broadcom radio/firmware, handset
temperatures, or the production control and recovery protocol.

## Recovery timing

A separate ARM64 QEMU test exercised the original recovery-child loop with only the proposed deadline
constants and a VM serial marker at the reset call. Each case had an isolated guest without a network
or disk and an accelerated guest clock. A valid commit led to a single QMP guest-reset at the boundary
recorded by the guest at 752.000 s. Losing the control peer produced one guest-reset at 825.100 s.
These cases cover the reset owner's timing. No Samsung Download endpoint or original-A transfer was
present. A separate C clock/IPC model also covered an expired commit and refusal at the last
840-second boundary.

## Handset preparation

Approved common revision 97 defines one prospective successor with eleven WLAN and three USB
challenges, continuous station events, bounded thermal observation, read-only media, one early return
or fallback and the original recovery owner. A new implementation must join signed service receipts,
real station/lease events, an independent thermal stop, both clock domains and the final storage
gate. Its USB-loss test must run through the eligible host recovery observation window. The host
window must remain bound to the original N launch plus 930 s and the original host epoch.
The older host code uses a 540 s late window and 660 s Download-arrival window.
The experiment needs its own guest and host timing profile, exact boot-only AP, target enrollment
and returned single-operation attended grant. No phone control, flash, or device read was performed
during this qualification.

The historical M3 raw stream and final Android health rederived under the original owner. The
goal reader reports all seven closed milestones after the common review moved on. A different
closure cannot claim the historical M3 result. Raw VM records, comparison scripts, review patch,
and QMP events are private under `workspace/private/outputs/s22plus-long-wifi-h0-20261204-1/`.

[Common ten-minute service scope](../operations/DEVICE_ACTION_CONTRACT_DETAILS.md#s22-attended-ten-minute-installed-wi-fi-service-observation) · [M3 handset evidence](S22PLUS_M3_SHORT_BASELINE_H0_2026-12-04.md#december-4-handset-result)

## Restricted installed service and physical candidate

The retained SMP, M2 and M3 handset archives contained the same eight kernel modules, including
the UFS module. None had an appended kernel-module signature. Common revision 98 adopted their
original bytes and RAM load order for this trial. The installed service uses the M2 process
and mount namespaces, read-only procfs and the existing capability masks.

In the integrated two-interface VM, the confined BusyBox client obtained its first address but
exited at the first renewal when its UDP port 68 bind returned EACCES. With a 30-minute lease,
the control boot completed eleven modeled WLAN sessions and three USB sessions over 600.014 seconds.
The candidate's single-purpose client uses the existing station capability for ordinary DHCP
renewal to the original on-link server. The per-boot lease timer comes from the accepted lease.
The station validates the prepared prefix before applying the address, and each SSH slot must
finish before lease expiry. The independently built ARM64 client binaries matched byte for byte.

The shorter-lease comparison captured ten unicast renewal requests and ten matching ACKs from
the same DHCP server. Missing renewals, an unexpected subnet or prefix and expiry just after
the station checkpoint stopped the experiment. The near-expiry comparison opened zero SSH slots.
An absent sensor, a stalled sensor, thermal rise and a brief virtual link loss also produced
signed partial results in their respective comparisons.

The boot AP passed 20 actual ARM64 loader cases, QEMU exception-level entry checks, duplicate
packaging and offline Odin validation. Its ramdisk has 91 members. The kernel, DTB and all eight
module digests matched the reviewed inputs. The exact
[ten-minute target policy](../operations/S22PLUS_MAINLINE_TEN_MINUTE_WIFI_V1.md)
binds this candidate and the original return. The machine-prepared parent contains one operation.

With the final lease-expiry checks, the integrated ARM64 model completed all eleven station-side and
three USB SSH challenges. The final WLAN slot opened 600.022 seconds after the first WLAN slot closed.
The signed report contains 611 modeled sensor sets, ten same-address renewals and zero admitted
storage writes. The separate Ethernet capture contains ten unicast renewal requests and ten
matching acknowledgments. The original guest returned early at 684.778 seconds BOOTTIME.
The VM uses a wired station model and synthetic sensor readings. Handset radio continuity and
temperature remain open.

A final fault comparison disconnected the original control stream after the first authenticated
station-side session. QEMU observed exactly one fallback reset at guest BOOTTIME 825.101 seconds.
The host fixture recorded its modeled return 825.632 seconds after its original modeled launch,
rejected the original Download generation, admitted a new modeled generation and rejected an
arrival at the 930-second deadline. It performed zero handset transfers.

The first preapproval preparation stopped on an absent colon in the child policy status before
connected reads. The corrected r2 review and v105 backend use a fresh preparation.
The final common revision 100 adds an S20+ clause. Its S22+ ten-minute delegation is byte-identical
to the earlier reviewed clause. Physical results require a fresh attended operation and verified
original Android return. Raw model evidence stays under the private ten-minute analysis worktree
and the qualified-h0-20261204-2 delivery directory.

The reviewed foreground readiness check completed on the S22+ and its raw health projection
verified the rooted original Android boot. The readiness record reports zero device controls and
zero partition transfers. The parent had no opened grant at preparation close.

## December 4 handset result

The single attended operation closed with NO_PROOF. Both CPU witnesses reported eight online CPUs.
At guest BOOTTIME 69.836–69.837 seconds the first reference set covered all 17 temperature zones.
The hottest readings were 39.0 °C on both cpuss0-thermal and cpuss1-thermal. The cpu6-bottom-thermal
reading was 38.3 °C. The entry condition requires every zone at or below 38.0 °C for two reference
sets. The observer stopped on the first set. It recorded zero station events, zero WLAN and USB
SSH offers and zero admitted storage writes. The original USB control stream completed the
authenticated return exchange.

The canonical timeline measured from grant opening records candidate transfer completion at 28.49 s,
original-A transfer completion at 137.32 s and verified rooted Android health at 178.38 s.
There was one candidate transfer and one original-A transfer. The terminal is ANDROID_CLOSED_HEALTHY.
The original owner, journal, signed raw evidence and timeline are under
workspace/private/outputs/s22plus-wifi-ten-minute-h0-20261204-2/task-1/.
The closure SHA-256 is c511705f78e54e8c7196981da4943c69b6f039825b06f7077d01a3d482cdf247.

The goal reader reports “unresolved ten-minute result”. The early thermal stop precedes service
admission, so the signed result has no service-cleanup receipt and the current negative-result
classifier cannot advance. This one-shot grant is consumed. The next host-side question is how
to represent a thermal stop before any service starts while preserving the existing cleanup
requirement for every run that admitted the service.

## CPU-temperature successor

The changed observation requires two complete pre-station samples at or below 45 °C on all
17 CPU TSENS zones. During service, 50 °C on any of those zones stops new work. The signed
one-second readings preserve each zone's change relative to its second reference, with no
independent stop at a 3 °C increase. The profile keeps the original invalid-sensor, timing,
link and peer stops, one workload-free ten-minute WLAN observation and single-owner recovery.

The guest labels this candidate's signed final frame G0QLWZ02. The collector selects the
expected frame from the pinned guest profile. The first run still decodes with its original
key, frame format and thresholds. Reopening the original Android health, signed thermal stop,
zero station events, zero SSH offers and zero-write gate permits this specific successor
and retains the original Wi-Fi outcome as NO_PROOF.

The unchanged SMP kernel, DTB, eight module files, RAM load order and confined service were
checked against retained artifacts. The new boot-only AP is
`f55cd57d705411d74110eef1f5fe6017cb07f26b8c72a641388b94cbb9903fe7`.
Both packages matched byte for byte. Offline Odin, 20 ARM64 loader cases and the three
exception-level cases passed. The H0 boot images and private raw records are kept under
`workspace/private/outputs/s22plus-wifi-45-50-h0-20261204` and its isolated analysis worktree.

In the ARM64 VM, a 45.001 °C first sample stopped admission before any SSH attempt.
A 50.000 °C sample in service stopped further work after the first WLAN/USB pair.
A missing sensor stopped admission. All three negative comparisons authenticated the original
early return and recorded zero admitted writes. The first VM projection omitted the candidate's
profile define and its V1 frame failed V2 authentication. The corrected projection carries the
profile from the actual handset source. Only its paired V2 captures qualify this comparison.

The V2 normal ARM64 case admitted two 45.000 °C reference samples. A modeled zone then reached
49.000 °C. The final WLAN slot opened 600.021 seconds after the first WLAN close. All eleven
modeled WLAN and three USB sessions authenticated, ten same-lease renewals were acknowledged,
610 sample sets were recorded and the storage gate reported zero writes. The guest authenticated
its early return at BOOTTIME 681.570 seconds.

After the first authenticated WLAN slot, the control-loss VM observed the single fallback
at guest BOOTTIME 825.101 seconds. Its modeled Download arrival was 825.696 seconds after
the original modeled N launch. The original generation and an arrival at the 930-second
deadline were both rejected. The matching target adopted the new AP for one fresh attended
operation. No handset run follows from VM qualification.

## Handset result with the 45/50 CPU thresholds

The signed service result rederived as PASS_INSTALLED_WIFI_TEN_MINUTES on the physical S22+.
All eleven key-pinned Wi-Fi SSH sessions and all three USB-NCM controls authenticated to the
same boot and installed Debian root. The station journal recorded one association and lease,
remained continuous through the final pair and sealed without a disconnect. No lease renewal
was recorded during this handset observation.

| Measurement | Handset result |
| --- | --- |
| First WLAN close to final WLAN open | 600.012 s |
| First WLAN close to final WLAN close | 602.508 s |
| Initial and second reference sets, maximum across 17 CPU zones | 42.0 °C and 38.3 °C |
| Hottest reading between the first and last WLAN closes | 41.7 °C |
| Overall peak and final sample maximum | 42.0 °C and 39.6 °C |
| Largest per-zone rise from its own second reference | 3.4 °C |
| Sensor sampling | 620 complete sets, maximum gap 1.013 s |
| Service cleanup and final storage gate | Clean, zero admitted writes |

### Return and closure

The host recorded its early-return intent, then rejected the comparison against the rederived
evidence before sending the command. The signed outcome contained fourteen SSH slot rows and
five station events. JSON encoded those rows as arrays, while the decoder reconstructed tuples.
All field values and timing bounds matched. The connection receipt records no complete return
command sent. The original A owner subsequently observed a different Download generation
861.431 seconds after its native launch. Original A transfer completed at grant+893.284 s,
with fresh rooted original Android health at grant+948.475 s. There was one candidate transfer,
one original-A transfer and no replay. The triggering mechanism of the Download return remains
unproved.

The complete operation retains NO_PROOF and ANDROID_CLOSED_HEALTHY. The signed Wi-Fi result
remains independently reproducible. Final host-side reporting encountered the same JSON
array comparison. An independently reviewed H0-only reporter for this exact owner rendered
only the fourteen slot and five event tuples as arrays. The reconstructed canonical terminal
bytes matched the original SHA-256
`27966342894160c4e8f2fe197797ef715d8be8587dfa9d502138acd5655cd1fc`.
The raw capture index, timeline and closure are in
`workspace/private/outputs/s22plus-wifi-45-50-h0-20261204-1/task-1/`.
The closure SHA-256 is `39789684a6848b7d7263e4a6832ecf12e860faf07fa366db8f5c5893cfc646a7`.
The reporter and signed service reconstruction are in
`workspace/private/outputs/s22plus-wifi-45-50-physical-report-20261204/`.
The goal reader holds at “previous journal is unresolved”. A future candidate needs a reviewed
host fix and a host-side test spanning intent persistence and verification. This operation is consumed.

### Host verification of the return intent

The corrected collector returns SSH slots and station events as JSON arrays directly from
the signed frame decoder. The production pre-send verifier reopened the ten-minute handset's
recorded intent and independently rederived its signed evidence, journal binding, original
deadline and control bytes. The 14 slot rows and five station events matched without a
representation conversion. At publication the intent had 78.111 seconds left before its cutoff.

In two separate in-memory comparisons, changing one SSH close time or one station event time
by 1 ms caused the same verifier to reject the intent. The physical connection receipt still
records no complete control transmission. End-to-end return verification now reaches that
receipt and rejects it. The earlier V1 handset trial, which received an authenticated return
reply, still passes its return verification.

The recovered terminal computed with the new checker also passes a write/read equality check
in a temporary directory. Relative to the retained terminal, only the checker's diagnostic
message changes, from the intent-ordering error to the incomplete-connection error. The historical
terminal and closure hashes remain intact. The original overall NO_PROOF, verified Android
health and signed Wi-Fi PASS are preserved. This host-side check dispatched no command and
opened no grant. The regression tests are in
[the Wi-Fi return tests](../../tests/test_s22plus_wifi_ten_return_json.py), and the local
verification transcript is under `workspace/private/outputs/s22plus-host-return-json-h0-20261204/`.

## Attended early-return verification preparation

Bridge v107 selects the corrected collector for the new boot-only AP
`ae4db4d54b1e548437f11917ab9f671df3f5652d85e4a7b019db86eee7272118`.
The reviewed source commit is `ed59750dff55b0fe6ac0a0f86ee849e288459b2c`.
Reconstruction from the previous handset captures validated the command before
send, its empty acknowledgment, one original-A recovery, and fresh rooted
Android. The two consumed APs failed prospective admission.

The rebuilt AP passed the 20-case loader check, exception-level entry
checks, duplicate packaging and archive verification. Reopening the recorded
V2 VM frames with the selected collector verified the normal, hot, hot-entry
and missing-sensor results and their same-boot ACKs. Empty or altered ACKs
were rejected. The original disconnected VM case retained only the fallback
result. All 191 focused host tests passed with the published sources.

The connected worker reported v107. The first preapproval health read
captured the ADB daemon startup message on stderr. A fresh read completed all
seven health captures and verified the target and original Android. The new
physical early-return command and its ACK await the operator's returned
single-operation approval. The private host checks are in
`workspace/private/outputs/s22plus-wifi-return-check-h0-20261204/`.

## Handset verification of early return

On December 4 the attended successor completed with PASS_INSTALLED_WIFI_TEN_MINUTES.
The signed service result covered 600.021 seconds, eleven authenticated WLAN SSH replies
and three USB SSH replies. It recorded 618 sample sets, a peak CPU-zone temperature of
40.7 °C, a maximum per-zone rise of 4.1 °C, clean service shutdown and zero admitted
storage writes.

The production collector verified its persisted intent against the signed stream and sent
the command once. The original connection captured the 120-byte same-boot acknowledgment
and closed 74.843 seconds before the host's early-return cutoff. The normal original-A
transfer started on a new measured Download generation 726.734 seconds after the candidate
launch. Both candidate and original A transferred once. Seven final health captures verified
a fresh Android boot and rooted FYG8 health. The canonical timeline closed at grant+809.486 s.
The original journal reached ANDROID_CLOSED_HEALTHY through the normal return steps.

The host reopened the command, acknowledgment, Download tickets, transfer receipts and
final health captures. The goal reader accepted all eight enrolled topics. The private
closure is `workspace/private/outputs/s22plus-wifi-return-check-h0-20261204-1/task-1/closed.json`
with SHA-256 `62055523abb225dd17191cd358aa322083af0a082c2c9e1cf9cdf494aeab9aec`.
