# FYG8 RAM calibration evidence

The previous physical run authenticated USB and captured the switch state,
then timed out before a UFS permit. It has no intermediate sample counts.
The new receiver measures bytes delivered to the application by each TLS read
and records ACK send times on the host boot clock. It retains the two 16 MiB
samples, client/server authentication, device-calculated rate and recovery
limits of the routed backup.

| ARM64 QEMU NCM test | Last evidence | Host ACK sends completed |
| --- | --- | --- |
| Timeout before the first payload byte | Sample 1, 0 bytes, timeout | 0 |
| Disconnect during sample 1 | Sample 1, 1,234,567 bytes, EOF | 0 |
| Disconnect during sample 2 | Sample 2, 1,234,567 bytes, EOF | 1 |
| Timeout during sample 2 | Sample 2, 1,234,567 bytes, timeout | 1 |
| Truncated rate frame | Both samples complete, 11 of 16 rate-frame bytes, EOF | 2 |
| Normal calibration | 16,777,216 bytes per sample and complete rate frame | 2 |

The fault cases used separate test-only Go transports inside the ARM64 model
to cut or pause the stream. They stopped before a media permit and before
creation of a staging image. The positive used the production transport with
model-specific certificates. It compared both passes of 249,013 allocated
blocks, reopened the signed capture and passed read-only e2fsck. An independent host test also forced an ACK send
failure and verified a single attempt, its timestamps and the failure record.
The peer uses the same calibration deadline and rate calculation. Logging
time on the host is included in the measured exchange.

For this candidate, numbered private `calibration-*.json` records live alongside
the signed route in `task-1/operation-0001/io-mainline-evidence/`. Each row
binds the capture intent and route receipt. Times are host CLOCK_BOOTTIME,
in nanoseconds, for samples 1 and 2. An `ack_sent` row records local send
start and successful return. A guest-confirmed calibrated rate is separate.
On EOF or timeout the final error row records exact application bytes
observed. Abrupt host termination can leave only the most recent durable
checkpoint. No raw RAM sample content is stored.

New physical AP SHA-256 is
`51b02e431de3be9ee12f550b481912014c0a0333609131bed85739ccd9df422c`.
The kernel, DTB, read-only UFS composite and TLS transport executable match
the previous routed AP. The scoped credentials and derived USB serial are
fresh. This candidate requires a fresh single-operation attended grant.
[Attended policy](../operations/S22PLUS_MAINLINE_RAM_BACKUP_V1.md#ram-sample-progress-successor)

## Attended handset result

All 18 host progress records were reopened, ordered and bound to the same
capture intent and signed route receipt. The switch reported one acknowledged
write and a configured UDC. Both samples contained exactly 16,777,216 bytes.
Times below are milliseconds relative to the first sample's start.

| Sample | Host ACK send start | Host ACK send completion |
| --- | ---: | ---: |
| 1 | 419.546 | 419.613 |
| 2 | 810.020 | 810.082 |

The complete 16-byte rate frame arrived at 818.041 ms. The device's
discounted rate was 24,472,887 B/s. Host permit intent was at session
+47.885 s. Private staging creation establishes local completion of the GO
send. The next host timeout was at +172.979 s, 125.094 s after the permit
intent. Staging had zero allocated blocks and no signed completion. No
restorable backup was produced; the sparse file's apparent size was reserved
before the first allocation map.

The socket inactivity timeout is 125 s. After GO, the device can wait until
boot +60 s before loading UFS, the module has a 150 s initialization budget,
and userspace polls the protected partition receipt until boot +300 s.
The host can expire before device admission finishes. The partition receipt
also stays unavailable when its prerequisites fail. No authenticated guest
milestone covers GO receipt, module return, partition readiness, or the first
allocation map in this run. The timing mismatch is real; which condition
occurred on the handset remains unresolved. The limits use different clock
origins and must not be added together.

A later Download generation was observed 299.130 s after permit publication.
The original owner restored Android BOOT exactly once at session +350.040 s
and closed at +404.572 s with seven verified rooted health captures on a
changed boot. Closure is `ANDROID_CLOSED_HEALTHY / NO_PROOF` for backup,
SHA-256 `8ffb33f87ba2a381adc8da026e29816b0c350c38a5c9807e0f630f095e8b5da5`.
