# S22+ server7-30 · g0q FYG8 · 24 December 2026

## 1 · One normal attended service

[Sealed](../../workspace/public/src/platform/base_v2/home_server/seal.py)
against run 29 in `workspace/private/outputs/server7-30/`. Host checks
passed. No import, phone test or reset trigger. Obtain independent review
of storage, heat and return before use. [Revision 175](../operations/S22PLUS_LEAN_CONTRACT.md)
requires attendance and separate storage approval beyond the BOOT grant.

**After review**, import once from the build worktree root.

```sh
python3 ../android-native-init-lab/workspace/private/tools/lean/import_delivery.py \
  workspace/private/outputs/server7-30 server7-30 60
```

1. Verify the digest below. Use the imported task with the attended lean
   runner after approval. The 60% departure minimum follows run 31.
   Stay connected and ready for physical Download through BOOT restoration
   and healthy Android closure.
2. From [home_server](../../workspace/public/src/platform/base_v2/home_server/client.py),
   start `./s22 watch` within five minutes of promotion for authenticated
   time before TLS. Leave it open. In another terminal use `./s22 show`
   for the address, Debian fingerprint and disk state.
3. When C is ready, use `ssh -p 2222 lab@HOST` in Termux with the existing
   key. Check the fingerprint. Try `sudo apt update`, `sudo apt install tree`
   and `tree --version`. PC commands include `./s22 status`, `./s22 rescue`
   (station key only, port 2223) and `./s22 stop` for early closure.

**Disk.** [RAM](../../workspace/public/src/platform/base_v2/home_server/working.inc)
checks both GPTs, LU0 entry 41, ext4 identity and CRC, internal journal
and S2 witness. Run 31 changed the volume. First start verifies stopped A
against the run 29 inventory of 9,191 entries, stages and compares C,
configures, syncs, renames and fsyncs the parent. An authenticated selector
comes last. Incomplete publication selects rescue. Resume C directly.
Back up stopped C before upgrades.

**Normal end.** Expect 30 minutes from promotion plus startup and recovery.
Refuse apt with 180 seconds left and recheck before dpkg. Close at 90 seconds
remaining, 1,835,008 blocks or 14,336 flushes. Warn, wait ten seconds, stop
systemd, drain, sync, unmount, exclusively reopen, flush and verify read-only.
The armed return targets Download. Root can override apt policy and an active
transaction can overrun its reserve. UFS still enforces extent, time and counters.

**Separate approval.** “I approve one attended server7-30 run of AP SHA-256
177bea290caa6c14c4c61422f0d60239d132b5ec38511af2a11f75025e13a7e4
on my S22+ FYG8, allowing only gated ext4 writes on verified LU0 entry 41
native_data to create and run Debian C, keep home files and keys, use sudo
and apt, and write the selector, metadata and journal including necessary
replay, up to 2,097,152 blocks of 4 KiB and 16,384 flushes within 1,800
seconds, with no guest changes to A, B or Android partitions, no reset
test and no retry.”

---

## 2 · Host evidence

**Shared heat policy.** Merged main includes [847de07e7a](S22PLUS_SERVER_HEAT_H0_2026-12-24.md).
The same 7.2.11 kernel ran in QEMU and is in the AP. Poll every 50 ms
plus work and scheduling. Steps 50/54/58/62 °C, prime ceiling 1,800 MHz.
Release one level per two seconds below 47 °C. Three sustained readings
at or above 68 °C latch closure. Three consecutive valid maxima at or above
70 °C stop service. Missing sensors, gauge, battery and watchdog stops are
unchanged. Replayed 793 samples from [runs 28/29/31](S22PLUS_LEAN_RUNS_2026-12-23.md).
The separate 65.7 °C observation selected maximum cooling.

**Normal priority, one VM.** Server4 and server5 short completed 300 seconds,
62 service kicks each and signed armed return. Maximum probe ages were
4,253 and 3,144 ms against 5,000. Server5 floor accepted 36%, returned
armed at 35% and refused off-subnet SSH.

| Shared heat latch to verified read-only | Trial 1 | Trial 2 |
|---|---:|---:|
| Idle | 2.498 s | 2.394 s |
| Six-package apt install | 2.452 s | 2.544 s |

Injected three 68 °C readings. Busy trials held the package lock between
tree unpack and configuration. Excluded two later latches. All four passed
read-only fsck with zero pending or denied requests. Rejected 52 transcript
mutations. Withdraw apt and warn immediately. Allow 1.1 s notice if safe,
poll locks every 50 ms and end the wait at 5 s. The last 5 s of the shared
10 s reserve exceed the slowest complete close by 2.456 s.

**Hard stop.** Never delay it. Ext4 may remain dirty with lost unsynced data
or a half-installed package. The next separately approved start replays
a pending journal inside the gate. Use RAM rescue on refusal. No automatic
repair fsck. Inspect dpkg before any approved `sudo dpkg --configure -a`.

**Other checks.** Verified the signed index and 85 archives. C installed
[repacked sudo](../../workspace/public/src/platform/base_v2/home_server/archives.py)
from RAM. ARM QEMU passed sudo, signed apt, TLS rejection and acceptance,
late refusal, key removal and restoration, persistent tree and home file,
isolation, restart and memory pressure. First boot used 112,327 blocks
and 146 flushes, resume 826 and 34. A separate update cost 3 flushes,
installing tree and dbus-daemon through readiness 178 including concurrent
writes. Two inner temporary mounts were already
absent at shutdown. Outer release and fsck passed. Wrong and damaged
selectors, missing and full C and altered A refused without writes.
Passed 20 loader cases, 1,051 copies, EL1–3, lean reader and offline
importer relocation. No live g0q radio or mirror proof.

## Useful later

[Device ranges](S22PLUS_SERVER6_H0_2026-12-24.md#device-value-audit)
and [TLS links in runs 49–50](S20PLUS_LEAN_RUNS_2026-12-24.md).
Earlier VM comparisons on 24 December covered [OpenSSL defaults](https://docs.openssl.org/master/man3/SSL_CTX_load_verify_locations/)
and [apt hooks](https://manpages.debian.org/trixie/apt/apt.conf.5.en.html).

## Traps seen elsewhere

Server6 exceeded ten seconds hashing a tree. Server7 checks the selector,
witness, volume and gate at close. VM timings cannot bound phone latency.
