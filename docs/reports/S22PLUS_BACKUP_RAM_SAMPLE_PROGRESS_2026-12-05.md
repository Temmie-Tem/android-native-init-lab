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
