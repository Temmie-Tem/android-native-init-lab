# S22+ calibrated USB backup preparation

The new FYG8 BOOT archive has SHA-256
`a96916796a42d8232245d3270c9fdb0a21b93a7c5bb96f0c20a4054d166df004`
and size 26,327,081 bytes. Two packages were byte-identical. The actual
loader passed 20 cases. The Odin parser accepted the single BOOT member
offline. An independent review reopened that member, found exactly the
handset RAM archive and distinguished its credentials from the models.
The selected experiment measures two encrypted 16 MiB RAM samples on the
same connection before media permission. It budgets both actual allocation
passes at two-thirds of the slower sample with a 30-second margin.

| Host or guest check | Observed result |
| --- | --- |
| Compiled UFS command filter | Arm64 fixture accepted the specified GPT/native_data read boundaries, rejected crossing requests, wrong LUN, overflow and write opcodes. The actual read-only module omits the legacy out-of-partition probe and writer control. |
| Full two-pass ARM64 model | 507,062 allocated 4096-byte blocks in 119 extents per pass. The independent allocated-byte digest matched. Read-only e2fsck, network-isolated installed SysVinit boot and clean unmount passed. |
| Final USB NCM model | The modeled host used dummy_hcd and cdc_ncm with distinct network namespaces. A second clean test filesystem retained the geometry and used a smaller journal. Both transfers of its 249,013 allocated blocks completed, followed by successful e2fsck. Reopening the sparse file reproduced the signed transcript. |
| Mid-stream disconnect | The model received its allocation map and at least 64 KiB before losing the USB relay. The guest saw a broken pipe, ended the capture and requested Download once at boot +13.443 s. |
| Slow or unauthenticated peer | At a calibrated 1,150,072 B/s on the full model, the guest stopped before the first payload byte. A client without its certificate failed authentication. |
| Blocked storage | With the final ARM64 model and disk reads throttled to 32 B/s, the service stopped at boot +780.018 s. The independent child issued the sole fallback reset at +825.001 s. QEMU exited after reset. |
| Original Android return | Reopened an earlier consumed FYG8 stop, including its later measured USB generation, sole original Android transfer, changed Android boot and seven fresh rooted health captures. The new profile's H0 return-window check accepted that later ticket and rejected the original one. The new candidate's actual USB enumeration, throughput and physical Android return need its own attended run. |

The authenticated full-size run used virtio networking. On the large fixture
a final NCM attempt timed out during handshake and another reached the
insufficient-rate decision. The successful smaller NCM and interrupted
runs used identical guest admission logic and the actual measured rates.

The host preserves incomplete captures privately. A signed successful capture
stays provisional until original Android health and offline verification of
the restored bytes, filesystem and installed boot. The private post-close
tool is `restore_on_host.py` in
`workspace/private/outputs/s22plus-usb-backup-image-h0-20261204-1/`.
Its model positive exercised independent first-block selection, protected
virtio, tree admission, zero-write counter and healthy PID 1 exit. A severed
physical cable needs to be reconnected for the host to see Download and
transfer the original Android image.

[Single-operation scope](../operations/S22PLUS_MAINLINE_RAM_BACKUP_V1.md)

## First attended handset run

The original owner closed with `ANDROID_CLOSED_HEALTHY / NO_PROOF`. Candidate
BOOT transfer finished at session +17.05 s. All 116 successful host USB
observations in the 120-second window reported ENOENT on the fixed target
path and zero interfaces. The host never obtained a backup endpoint, opened
a TLS connection, issued a read permit or created a staging file. This leaves
the on-device cause, USB bandwidth and UFS performance undetermined.

The original owner observed a later Download generation and transferred the
exact original Android BOOT once, finishing at +169.23 s. The seven health
captures proved rooted Android on a boot distinct from preflight at +224.61 s.
Host evidence establishes the return and its owner. The guest's reset trigger
was unobserved. Both BOOT transfers are consumed. The next host comparison is
the early USB setup of a candidate with proven enumeration and this image's
passive NCM path. Physical service writes still await a restorable handset copy.

Private closure is in `s22plus-backup-attended-h0-20261205-1/task-1/closed.json`
under the private outputs directory, SHA-256
`65b5b389bce83b8cb14910601b9af3d1ee15c76a7512e382ff32134b7c0933de`.
