# S22+ resident boot QEMU qualification, 2026-12-03

**Status: H0. VM only. No device authority.**
**Design:** `docs/operations/S22PLUS_RESIDENT_BOOT_DESIGN_V1.md` §6.
**Harness:** commit `8b6bcd028b`.

## Result

The retained ARM64 QEMU 10.2.1 ran all seven §6 cases, their two paired controls and three signed-exchange controls. All 13 passed, and the suite verdict is PASS. No phone, adb, fastboot, Odin, USB or host-network action was taken.

Evidence is in `workspace/private/outputs/s22plus-resident-qemu-20261203/final-3/`, with `summary.json` SHA-256 `f80490383d3c28d8…`. The agent's full report sits beside it as `agent-report.md`.

| Case | Stage | errno | Clean release |
|---|---|---|---|
| normal: resident mode with no observer, permit or recovery socket | teardown | 0 | yes |
| held-claim | mount | EBUSY | no |
| claim-released: fresh-guest control | teardown | 0 | yes |
| wrong-media | digest, before mount | EBADMSG | no |
| teardown-busy: holder identified by pid, cwd and fd | teardown | EBUSY | no |
| teardown-clean: holder released and reaped | teardown | 0 | yes |
| run-bytes | run-bytes | ENOSPC | yes |
| run-inodes | run-inodes | ENOSPC | yes |
| log-growth: 8, 16 and 32 KiB rings | teardown | 0 | yes |
| log-full: sink full | teardown | 0 | yes |
| signed control: normal | installed-proof | 0 | n/a |
| signed control: foreign marker | tree | 125 | n/a |
| signed control: wrong board | module | ENODEV | n/a |

**What a PASS requires.** A case passes only at its specified stage with its specified errno. The host also checks each case independently of the guest:

- The admitted device is virtio 254:0.
- The root and init inodes match what `debugfs` reads from the image on the host: 2 and 3063.
- The disk is attached `readonly=on`.
- A SHA-256 over every allocated extent is identical before and after each case.

Unchanged main code from a scratch checkout produced the signed controls, which were then re-verified from their authenticated records. The resident and signed identity joins are equal: `(65024, 2, 3063, 15)`. The commit adds five files and modifies none, so the SMP-pinned sources still equal main.

**Review.** Gemini first returned BLOCK with three blocking findings and three NITs:

- signed controls passed when the VM merely exited;
- the guest attested its own mount identity;
- the zero-write baseline was taken after mount.

All six were fixed. The re-review returned PASS_GO with three NITs:

- the producer receipt is not checked for exit or case;
- `verify()` skips the partition payload;
- one stale item remains in the report's change list.

## Design findings

1. **The shutdown helper must exec from a RAM path.** A SysV re-exec through a bind mount over `/usr/sbin/init` keeps that bind mount busy. The first teardown therefore failed with EBUSY. A second exec through the RAM image's own path left no installed-root mappings, and all 13 child mounts and the root unmounted cleanly. This corrects §8, "Normal startup and final unmount".
2. **Failed starts leave runtime objects behind.** A listener that hit ENOSPC left its directory and state file in the service pool, which cost 2 inodes. "Reap failed starts" in §2 and §5 covers processes only. A product needs object cleanup or precreated objects.
3. **Confirmed in the VM:**
   - handoff without the host;
   - one ext4 superblock, moved to `/`;
   - a service parented and reaped by installed init;
   - mount-stage EBUSY under a live exclusive claim;
   - digest-stage refusal of wrong media;
   - an identified busy holder;
   - a bounded logger whose dropped count rises while sessions stay available.

   The §2 budget of 262,144 bytes and 128 inodes held for this workload. None of this identifies the historical handset `EBUSY` syscall.

## Not established

- **Storage and write gate.** A virtio disk and its write counters stand in for UFS, `g0q_ml030` and the write gate.
- **Network.** "USB" and "LAN" are in-guest virtio-net pairs. A lease change is an address reassignment. There is no sshd, supplicant, DHCP or radio.
- **Real components versus VM-only ones.** The service, request and shutdown actor are a single VM-only binary. The ring logger is a prototype. The installed SysVinit and the checker, exec-view and transition helpers are real.
- **Held claim.** The holder is a userspace `O_EXCL` open. `claimprobe.ko` releases its claim inside module init, so it was copied and pinned but not loaded.
- **Authentication.** Resident results are serial records checked by the host. Unlike the signed controls, they are not authenticated.
- **Deadlines and resources.** Handset deadlines of 510–555 s, RPMh, reset and handset resource sizing are not exercised. Guests finish in 2–21 s.

## Next

- Apply findings 1 and 2 to the design document. That is a separate change.
- Milestone 2, Debian-owned SSH and WLAN reconnection, needs its own attended child contract. This qualification grants none.


## Recovery of the installed Debian init

On December 5, the ARM64 guest booted a disposable copy of the previously verified APT disk with the execute bits removed from the installed SysVinit. The RAM init checked the virtual board, disk identity, exact packaged init bytes and ownership on a read-only mount. It observed EACCES, persisted one attempt, restored mode 0755, synced the inode, unmounted and rebooted. QEMU supplied the same kernel and RAM disk on reset. The host sent no repair or reboot command.

Installed SysVinit then started packaged lighttpd as www-data. A loopback client received HTTP 200 and the exact content digest from the preceding APT experiment. The guest recorded the new request in a fresh access log and shut down normally. A read-only e2fsck passed. Reintroducing the fault on a separate copy with the attempt already recorded stopped before writable mount or reboot. That copy and the original input each retained their expected logical digest across their respective checks.

The [result, serial transcripts and disposable fixture](../../workspace/private/outputs/s22plus-resident-rescue-vm-lpu4diWF/verified.json) cover one metadata fault with a functioning virtual kernel and RAM boot path. An interrupted repair, physical UFS, failure of the resident kernel and autonomous recovery on the S22+ still need separate evidence.
