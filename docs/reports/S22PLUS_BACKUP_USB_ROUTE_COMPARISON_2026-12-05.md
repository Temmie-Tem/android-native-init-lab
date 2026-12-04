# FYG8 wired SSH and backup USB initialization

The successful wired-SSH image and the passive backup use the same kernel
Image, DTB and configfs NCM function. The difference most directly relevant
to a cable that stays plugged in is how userspace connects the board's USB
data switch after binding the gadget.

| Physical evidence | Wired SSH | First backup |
| --- | --- | --- |
| BOOT AP SHA-256 prefix | `ae4db4d54b1e` | `a96916796a42` |
| USB setup | The observer runs `mx_begin()`, binds the fixed UDC and NCM gadget, brings up `usb0`, then calls the guarded MAX77705 observer on 200 ms listener timeouts. | RAM init arms Download and checks recovery readiness, binds the same UDC and NCM gadget and brings up `usb0`. Its listener only waits for a peer. |
| Host observation | Three wired SSH slots succeeded at guest uptime 86.381, 388.748 and 688.646 s. No attach cue was issued. | All 116 host samples in the 120 s admission window found the selected USB path absent, with zero related network interfaces. No TLS handshake or calibration followed. |

These results were rechecked against the wired run's verified closure and
the passive run's sealed USB captures. The wired image's receipt does not
record a switch write. A separate FYG8 diagnostic authenticated that sequence
on the phone: unattached and OPEN at +3.302 s, one USB selection at +3.306 s,
configured at +4.126 s and readback 0x09 at +4.334 s. No replug cue was
issued. The passive run has no device-side switch or UDC sample. Its exact
failure point, including whether init reached gadget binding, remains unknown.
[Instrumented physical run](S22PLUS_MAINLINE_MAX77705_ROUTE_RUN_2026-11-26.md)

## Routed backup candidate

AP `f89bdd3cbb22e5787d6159c438af9b110f863adbb49941c13cf7b23514bb51e3`
restores the successful observer's exact board code to the dedicated backup
service. It evaluates the switch only before the first connection. An already
enumerated device proceeds directly. An unattached device can receive one
guarded USB selection. The service closes the I2C descriptor before starting
TLS. The authenticated client receives a signed copy of the observations
before RAM calibration, so link evidence can survive a later backup refusal.

Kernel, DTB, protected UFS module, allocation reader, two-pass limits and
the original Android return timer are retained. The host reopened the
single-member BOOT package and verified the embedded handset initramfs,
separate credentials and read-only composite. The rendered switch code was
exercised with a simulated device for 12 cases, including early enumeration,
wrong identity, a stale sample, absent VBUS and a write timeout. Only the
eligible scenarios emitted one route request. USB model results concern
the encrypted transport; the physical switch is absent in QEMU. The ARM64
NCM model transferred 249,013 blocks twice. Reopening the signed sparse
copy, read-only e2fsck and a network-isolated Debian boot passed with zero
guest disk writes. A separate mid-transfer disconnect requested return once.
Signed reports with two route writes, 33 commands, a missing identity for a
claimed write or an expired route start stopped before calibration or media
permission. The independently reviewed source tree is
`cf7664fd214ad55777d0de0df96eaa3a008226b8`.

Private comparison, signed model receipts, build and loader receipts are
under `workspace/private/outputs/s22plus-backup-route-h0-20261205-1/`.
[Attended scope](../operations/S22PLUS_MAINLINE_RAM_BACKUP_V1.md#single-routed-successor)

## Attended routed result

The physical successor enumerated on the fixed NCM interface and completed
mutual TLS. The host independently verified the session signature and the
USB switch record, joined it to the capture intent and USB generation, and
rechecked it after closure. Times below are relative to the switch observer.

| Elapsed | Device observation |
| --- | --- |
| 0.235 s | UDC unattached |
| 3.282 s | CONTROL1 read as OPEN (0x3f) |
| 3.284 s | The sole COM_USB command was dispatched and later acknowledged |
| 3.897 s | UDC default |
| 4.100 s | UDC configured |
| 4.306 s | CONTROL1 read back as 0x09 |

The host saved the signed switch report, then its read timed out before
receiving a usable bandwidth result. The before-permit endpoint capture,
durable read permit, sparse staging file and signed backup completion are
all absent. The current calibration stream does not retain interim byte
counts or sample ACKs. It cannot establish which sample stalled or supply
a throughput estimate. This run proves USB attachment and authenticated
control; the calibrated native_data backup remains unproved.

The same owner observed a new Download generation, transferred the original
Android BOOT once (finished at session +177.253 s), and closed at +231.338 s
with all seven rooted health captures verified on a changed Android boot.
The closure is `ANDROID_CLOSED_HEALTHY / NO_PROOF` for backup, with one
candidate and one original-Android transfer. The first passive run's switch
state remains unknown. Private closure SHA-256 is
`2f226879be393bf806f6a9e188d2acdc137f743a92910880ffdbfb3fc20d4e24`
in `s22plus-backup-route-attended-h0-20261205-1/task-1/closed.json`.
