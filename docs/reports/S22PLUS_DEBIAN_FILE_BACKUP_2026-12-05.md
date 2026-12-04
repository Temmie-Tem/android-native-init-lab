# S22+ Debian file backup over USB SSH

## ARM64 QEMU result

A PC OpenSSH client received 171,601,920 bytes from the installed Debian model
over a virtual USB NCM link (dummy_hcd, cdc_ncm and a separate host network
namespace). Installed SysVinit was PID 1. The source ext4 was attached
read-only and mounted with journal replay disabled. The archive reader used
a nonrecursive view of that mount, so runtime mounts did not hide the
installed files or add RAM credentials to the archive. Source disk writes
were zero.

Restoration in an isolated VM populated a newly formatted ext4. Offline
e2fsck passed. A separate boot of that restored disk joined PID 1 to its
installed init inode, started the verification service and shut down cleanly
with zero disk writes. A second SSH export from the fresh filesystem matched
the PC's original archive byte for byte. All 9,081 member comparisons passed,
including file contents, numeric ownership, modes, mtime, links and archived
attributes. The set included 1,146 symbolic links and one hard-link entry.

The source archive and the independent re-export had SHA-256
`ed908a3e21d971041c9606e988840969881158c97f8b6ca129ca0c40830fe4d1`.
An intermediate tar stream created by a different process on the writable
restore mount had another digest. The read-only re-export and the per-member
comparison established the result. Filesystem UUIDs, inode numbers, creation
and change times are properties of the new filesystem. The model size is
not a measurement of this handset's files, runtime or throughput.

## Candidate qualification and return

Revision 107 limits the file export to a single read-only native_data mount,
one authorized USB SSH session and 8 GiB. A separate pinned control session
authenticates the USB route and two RAM samples and signs the 60-second
boot witness before the read permit. The handset SSH account has no media
handle. After authenticating the one fixed command, a local reader runs a
pinned GNU tar in a separate root and network namespace. Its read-only,
nodev, nosuid, noexec source view excludes later mounts. The syscall filter
restricts the reader while permitting the privileges needed to enumerate
ACLs and trusted extended attributes. The receiver checks the archive size
and hash against the signed producer result and the final write-gate sample.

| Integrated VM check | Result |
| --- | --- |
| Readable file with user and trusted attributes and a named-user ACL | The signed capture completed. After extraction to a fresh ext4, the three stored attributes matched the source, including the ACL bytes. |
| Wrong SSH key | No archive data or signed success. The sole return owner requested return at boot +74.091 s. |
| Receiver stops after its test byte cap | No signed success. The return request was observed at +74.059 s. |
| Receiver deadline expires during the archive | No signed success. The return request was observed at +76.160 s. |

Two offline packagings produced identical BOOT AP
`abfe22cd191001f7e8ac49297ff154a34522357e78dec411868e93d3103b37d6`.
Reopening the AP verified the handset initramfs, distinct host and client
credentials, fixed reader capsule and retained installed SMP UFS module.
The loader placement, EL1/EL2/EL3 entry and isolated Odin parsing passed.
The installed module retains its historical internal test-block read. SSH
exports only files on native_data. The module's SCSI opcode filter denies
writes and is not an LBA range filter.

On the handset the original Android transfer and fresh rooted health close
the attended run. Only a separately checked restore of the actual PC archive
can establish a restorable handset copy. Full model and failure evidence is
under `workspace/private/outputs/s22plus-debian-file-backup-h0-20261205/`.

## Attended handset result

One approved candidate transfer completed at session +17.334 s. The PC
authenticated the handset and reverified its signed route record against
the current certificate, nonce and operation. The record showed one
successful USB route selection at guest boot +3.296 s. The host stopped
125.811 s after journaling that signed record, with a socket read timeout.
There is no published read permit, SSH result, file staging or signed
completion. The receiver records no per-sample progress on this path.

The retained USB inventory identifies the same new Download generation
used to restore Android. Its stable usbfs node birth time was 27.338 s
after the route journal file's modification time and 98.473 s before
the stop journal file's modification time on the host wall clock. This
dates host enumeration, not the guest reset instruction. The control
peer's initial 25 s deadline covers TLS and both RAM calibration exchanges.
Expiry in that interval is a candidate explanation; neither its error
nor the last completed sample/ACK was captured on this handset.

The original owner automatically transferred the original Android BOOT
once, from session +175.820 s to +177.345 s. At +231.200 s, seven fresh
health captures verified rooted Android on a changed boot. The task closed
`ANDROID_CLOSED_HEALTHY / NO_PROOF`, SHA-256
`77fdb8fe32dee9e63d1dcf0bc304678d83e65030b36508d344e6771d796b94ab`.
The handset produced no archive for the PC restore check.

## Calibration follow-up

The PC's retained endpoint snapshots reported 480 Mb/s immediately after
connection and at the signed route observation, both for the failed file
export and the earlier successful RAM calibration. These are USB link
speeds. The earlier measured application rates were 24.47 and 25.51 MB/s.
The failed file export supplied no application-rate record. The next
experiment proposed in consultation with Claude Opus 5.5 keeps the device's
25 s initial deadline and separates encrypted sample progress, host ACK
transmission, rate receipt and the subsequent signed 60 s witness.

Three offline runs used the exact ARM64 peer embedded in the consumed image,
the deployed receiver with its calibration callback unset, and an I/O wrapper
in the QEMU harness. No disk was attached or read permit sent.

| ACK conditions | Observed outcome |
| --- | --- |
| Normal | Two 16 MiB samples acknowledged. The complete rate frame arrived 4.653 s after the first recorded sample read. The signed witness reported boot +60.003 s. |
| First ACK delayed 3 s | Complete rate frame at +8.215 s, signed witness at boot +60.003 s. |
| Second ACK held 27 s | Both samples arrived. The guest logged a control read timeout and requested return at boot +27.504 s. The host failed to read the rate frame. A locally completed ACK send did not establish guest receipt. |

This reproduces a possible early return. It does not identify which ACK, if
any, stalled on the handset. The fresh receiver records bounded byte counts
and host ACK times on the existing stream. Its 30 s deadline runs from the
authenticated route through the rate frame only. A silent socket with 2,048
bytes and no EOF stopped after 30.001 s and retained the partial byte count.
A successful rate restores the separate witness phase. The guest timer,
storage reader and Android return budgets are unchanged.

Two package builds produced BOOT AP
`f39116be9499a3b821b0dc3acdbc602c9f424f92f07813c62fbc4e8b8d1fd1ff`.
The handset runtime source differed only in the configured USB serial
between the generated board headers. The control peer, SSH relay, archiver
capsule and UFS module were retained. The new SSH and TLS keys were
separately bound, the packaged initramfs reopened and the isolated loader
and Odin checks passed. The full model export contained 171,601,920 bytes
and matched all 9,081 members of the model previously restored and booted.
The final receiver persisted both ACK completions, the rate and the wait for
the signed witness. The model requested its single return at boot +115.506 s.
Private evidence is under
`workspace/private/outputs/s22plus-file-calibration-h0-20261205-1/`.


## Verified handset copy

The revision 108 candidate ran once. From the start of the first RAM sample,
the host completed ACK 1 at +0.418 s and ACK 2 at +0.818 s. It received the
rate at +0.833 s. Both samples were 16 MiB and the calibrated rate was
23,588,070 B/s. The signed witness recorded guest boot +60.050 s. From permit
publication to authenticated completion took 14.323 s. The retained SSH archive
contains 206,018,560 bytes. Its independently recomputed SHA-256 matches the
signed device result, `f52a8053df3d8414b88bd7b72b852481b79b7cb4e61c2fbd5850810d4bbb7943`.

The PC received the final signed evidence before the return observer stopped
on a USB inventory change. The operator confirmed the Download screen. The
original owner restored Android BOOT once, with one candidate transfer and
no replay. At session +289.765 s seven captures verified rooted Android on
a changed boot. Closure SHA-256 is
`90049d90193ed88c70e603469dcd98129c1aaccd56f60b4498efc60c8c8e84b8`.

An isolated QEMU VM extracted the handset archive to a fresh private ext4.
Its re-export was byte-identical and every one of 9,081 member comparisons
passed. Read-only e2fsck passed. An independent boot of the restored disk
verified installed SysVinit as PID 1, service startup, zero disk writes and
clean release. The post-closure result is `RESTORABLE_FILE_COPY_VERIFIED`.
The private archive, restored disk and verification records are under
`workspace/private/outputs/s22plus-file-calibration-attended-h0-20261205-1/task-1/file-restore-z9zgduko/`.
