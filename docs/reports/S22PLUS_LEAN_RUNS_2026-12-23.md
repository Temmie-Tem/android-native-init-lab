# S22+ first runs under the lean contract, 23 December 2026

The operator applied revision 172 (`d470ae89c4`) and saved one 24-hour
attended grant. Both runs below used that one grant and the
[lean runner](../../workspace/public/src/scripts/revalidation/s22plus_lean.py).
Times are KST. Private evidence is under `workspace/private/runs/s22plus-lean/`.

## Run 1: repeat of the BV2-30M image

`adacd730…`, 05:54:33 to 06:28:22. `ANDROID_CLOSED_HEALTHY`, station
`HEALTHY_30M`, console `DATA`. The image is the one that passed on
[the previous run](S22PLUS_BV2_30M_FSA_RUN_2026-12-23.md) (AP `e5b6ac68…`).
Service started at 60.325 s and ended with `status=0` at 1,869.214 s, against
60.324 s and 1,869.203 s before. This qualifies the new runner's normal path
on the handset: checks, transfer, signed station, console, return and health.

## Run 2: one deliberate kernel panic

`c68bf23f…`, 06:28:41 to 06:38:10. `ANDROID_CLOSED_HEALTHY`. The
[image](S22PLUS_DT_RECLAIM_RDX_H0_2026-12-23.md#panic-recovery-check-built-with-the-same-packager)
(AP `a93a5c75…`) adds only a sysrq crash from PID 1, five minutes after service.

| Host time | Kernel uptime | Observation |
| --- | --- | --- |
| 06:29:32 | | Candidate transfer complete |
| ~06:30:57 | 60.329 s | Service started |
| ~06:35:57 | 360.335 s | `panic-test=1`, then the console stopped |
| 06:36:02 | | USB gone |
| 06:36:33 | 4.819 s | Same image running again, new boot |
| | 15.048 s | CONTROL1 was OPEN again. One write in this boot |
| ~06:37:09 | 40.867 s | `status=2048`, no service in the second boot |
| 06:37:13 | | Samsung Download on the same connector |
| 06:37:17 | | Original BOOT transfer complete |
| 06:38:10 | | Rooted Android healthy, original BOOT verified |

**Measured.** After the panic the phone restarted, did not repeat the
experiment, and reached Download 71 s after USB was lost, 76 s after the panic
note. The host then restored Android. `station` is `BOTH_LOST`, the expected
verdict when the phone resets during observation.

**Limits.** The console stopped before any panic text, so the log does not
show which mechanism reset the phone. The 5 s gap to USB loss matches
`panic=5`. This covers one panic in steady service. A hang before the
watchdog is armed (about the first 60 s) is still uncovered. The runner sent
no command between the panic and Download. **Operator confirmation afterwards:**
nobody was near the phone during this run.

## Run 3: memory baseline with every reservation intact

`b47c32ce…`, 07:05:35 start. `ANDROID_CLOSED_HEALTHY`, station `HEALTHY_30M`,
console `DATA`. Image A of the
[RDX pair](S22PLUS_DT_RECLAIM_RDX_H0_2026-12-23.md) (AP `f8e28b7c…`).
At 41.98 s the kernel reported MemTotal 6,945,044 KiB (6,782 MiB) and
MemAvailable 6,729,572 KiB (6,572 MiB). Image B, with the 173 MiB RDX region
released, is compared against these two numbers. Expect about 6,955 MiB total
if the whole region becomes ordinary memory. B has not run on the phone.

## Run 4: watchdog kept armed through the final restart

`325fcfe0…`, AP `9fd59bf1…`, 14:59:29 to 15:32:44. `ANDROID_CLOSED_HEALTHY`,
station `HEALTHY_30M` (61 samples, no transient failure).

**Measured.** The authenticated finish at 1,869.193 s reported the watchdog
armed and not disabled, 362 feeds, last feed 3.0 s earlier. The host saw
Download about 5.7 s after that message. No key was needed.

**Not measured.** The console log is empty: the collector opened the tty before
udev had set its group and stopped on `PermissionError`. So this run does not
show when the watchdog was armed after boot, and no hang was provoked. The
1.1 s arming time is still a VM result.

## Run 5: 173 MiB of debug reservation released

`d8117a00…`, AP `a982ff0d…`, 15:50:48 to 16:24:09. `ANDROID_CLOSED_HEALTHY`,
station `HEALTHY_30M`, console `DATA`. Image B of the
[RDX pair](S22PLUS_DT_RECLAIM_RDX_H0_2026-12-23.md).

| Kernel value, KiB | Run 3, reserved | Run 5, released | Gain |
|---|---:|---:|---:|
| MemTotal | 6,945,044 | 7,121,848 | 176,804 (172.7 MiB) |
| MemAvailable | 6,729,572 | 6,910,520 | 180,948 (176.7 MiB) |

**Measured.** 16,802 pages (about 66 MiB, 38% of the region) were taken from
the released region, written and read back 0.05 s later without a mismatch.
The phone then ran its normal 30 minutes and returned by itself. This is also
the first run with the corrected console collector: it recorded the whole boot.

**Limits.** The other 62% was not tested directly. The pages were held only
briefly, so slow or periodic writes by firmware would not have been seen.
MemAvailable was sampled once per run. No crash was provoked with the region
released, and Samsung's RDX dump on a crash is expected to be unavailable.

## Run 6: no candidate sent, new runner stopped early

`86c5cfff…`, 16:50:32 to 16:52:23. `ANDROID_CLOSED_HEALTHY`, candidate
`NOT_SENT`. The new Download node was still being set up by udev when the
isolated runner read it once. It restored the original BOOT. Cause and fix are
in the [two-phone report](LEAN_TWO_PHONE_RUNS_H0_2026-12-23.md#first-use-on-the-phones).

## Run 7: Debian with systemd serving over USB and Wi-Fi

`34443fd4…`, AP `5eed29ef…`, 17:04:31 to 17:37:45. `ANDROID_CLOSED_HEALTHY`,
station `HEALTHY_30M`, console `DATA`.
[Resident Debian image](S22PLUS_RESIDENT_INTEGRATION_H0_2026-12-23.md), Linux 7.2.11.
Four S20+ runs were made on the same PC during this run.

| Measured | Result |
|---|---|
| PID 1 and system | systemd, Debian GNU/Linux 13 (trixie), host name `s22-resident` |
| Login | Public key as an unprivileged user over USB and over Wi-Fi, host key checked against the signed boot identity |
| Web page | nginx answered on both links |
| Memory in use | about 100 MiB of 6,782 MiB, unchanged from 88 s to 1,745 s of uptime |
| Temperature | 36.6 to 40.0 °C |
| CPU under a short load | 1.78, 2.42 and 2.84 GHz |
| Memory speed | 3.0 GB/s (512 MiB, one core), below what this SoC should reach |
| SSH over USB | 36.5 MB/s in, 4.4 MB/s out |
| SSH over Wi-Fi | 11.1 MB/s in, 11.3 MB/s out |
| Finish | watchdog still armed after 362 feeds, Download about 4.5 s after the signed finish, no keys |

**Gaps.** The guest clock was wrong (no time source). `systemctl` as the lab
user has no system bus. Everything lives in RAM and is lost at the end.

## Run 8: 44 MiB more, held and checked for 25 minutes

`f904bd65…`, AP `290da3f8…`, 17:37:59 to 18:11:29. `ANDROID_CLOSED_HEALTHY`,
console `DATA`, station **`NO_PROOF`**. [Image C](S22PLUS_MEMORY_SPLIT_C_H0_2026-12-23.md):
image B plus the 44 MiB split.

| Measured | Result |
|---|---|
| MemTotal | 7,166,820 KiB, 44,972 KiB more than run 5 and 221,776 KiB (216.6 MiB) more than run 3 |
| 44 MiB hole | 11,264 of 11,264 pages held (100%), no abort or refused access |
| RDX region | 27,392 of 44,288 pages held (61.8%) |
| Checks | 1, 5, 10, 20 min, then the inverse pattern at 21 and 25 min: no mismatch, `verdict=CLEAN passes=6/6` |

**Why the station says `NO_PROOF`.** All 61 samples arrived without a
transient failure, and the guest logged its normal final `status=0`. The host
never received the signed finish message, so the last proof is missing. The
phone left USB and reached Download at the usual time. An S20+ run was
returning on the same PC during those seconds. Whether that or a lost packet
is the reason is not known. The memory result does not depend on it.

## Run 9: read-only backup image returned after 31 seconds

`032da444…`, AP `d6662b41…`, 18:13:12 to 18:17:20. `ANDROID_CLOSED_HEALTHY`,
console `ABSENT`, station `NO_PROOF`. The
[file backup image](S22PLUS_L2_STORAGE_H0_2026-12-23.md) reached Download
30.8 s after the transfer. The working images of this family show their USB
console at about that time and return after about 1,898 s. No guest USB device
appeared, so the guest ended itself, reset or was refused within the first
seconds. The cause is under analysis. Nothing shows that storage was reached.

## Run 10: Wi-Fi control timeout as the load began

`2076062d…`, AP `14f3d772…`, 18:18:04 to 18:21:34. `ANDROID_CLOSED_HEALTHY`,
console `DATA`, station `BOTH_LOST`. The
[load image](S22PLUS_LOAD_AND_72H_PREP_H0_2026-12-23.md) booted, joined Wi-Fi
and accepted the first signed exchange. At 66.9 s, about 6.5 s after service
start, the Wi-Fi driver logged `Timeout on response for query command`. All
later checks over Wi-Fi and USB failed and the guest returned to Download by
itself. No load result was obtained. The other runs of the day had no such
timeout. Load as the trigger is plausible and not proven.

## Run 11: Debian files copied from storage, read only

`d29830c6…`, AP `a4731da5…`, 19:08:41 to 19:35:16. `ANDROID_CLOSED_HEALTHY`,
console `DATA`, station `WIFI_LOSS_USB_ALIVE`. The
[armed backup image](S22PLUS_L2_STORAGE_H0_2026-12-23.md#1814-return-and-armed-backup-successor--23-december-2026)
booted normally, so the early return of run 9 is gone.

- **Storage:** partition 41 was mounted read only, copied to RAM and released at
  62.8 s. Counters: 0 writes, 0 refused SCSI commands before release, 10,361
  SCSI reads and other commands. At shutdown the guard refused the cache flush
  and the power mode change, as designed.
- **Copy on the PC:** 207,841,280 bytes, 9,191 entries, signature and hashes
  verified. A restore into a disk image showed 0 differences and a clean fsck,
  and that disk booted Debian as PID 1 in a VM. Nothing was restored to the phone.
- **Wi-Fi went silent again.** The driver logged `Timeout on response for query
  command` at 1,438.9 and 1,441.0 s. The copy had ended at about 129 s, so the
  link had been almost idle for 21 minutes. Heavy sending is therefore not needed
  for this stall. The USB channel stayed alive and the guest ended early at
  about 1,454 s. The PCIe link uses ASPM L1. Whether that matters is not tested.

## Run 12: HoneyDispatch on the phone for the first time

`215124a6…`, AP `9f4e5c63…`, 19:35:28 to 19:57:50. `ANDROID_CLOSED_HEALTHY`,
console `DATA`, station `WIFI_LOSS_USB_ALIVE`.
[server1 image](S22PLUS_SERVER1_IMAGE_H0_2026-12-23.md).

- Debian answered on USB and Wi-Fi. The PC set UTC once over SSH, and
  HoneyDispatch started after that.
- Tests at about 0, 3, 8 and 14 minutes passed. Each sent one request per link
  and exported the records: 2, 4, 6 and 8 JSONL records with correct UTC.
- Between the 14 and 20 minute tests Wi-Fi went silent. The driver logged
  `Timeout on response for query command` at 1,214.1 s and the image ended the
  run early, as built. HoneyDispatch did not cause a fault that we can see.

**A pattern that did not hold.** In runs 11 and 12 the stall was logged within
about 30 s of an S20+ run closing healthy in Android (19:33:34 and 19:56:46).
Runs 10 and 13 stalled with no S20+ return near, and the return at 19:45:09
caused no stall. An S20+ return is not needed.

## Run 13: Wi-Fi stops answering while sending, CPU load runs into the heat stop

`c12dbbf8…`, AP `fe659a71…`, 19:58:10 to 20:27:02. `ANDROID_CLOSED_HEALTHY`,
console `DATA`, station `WIFI_LOSS_USB_ALIVE`.
[Load image that goes on without Wi-Fi](S22PLUS_WIFI_UNDER_LOAD_H0_2026-12-23.md).

- **Stall early in step 1, sending at 8 Mbit/s.** The interrupt count froze at
  1,051 between 60 and 68 s. First timed-out query at 73.5 s: control requests
  58 written, 57 read. Control completions 41/41 and transmit completions
  426/426, nothing pending. 2,489 packets submitted, 2,474 completed.
- So the chip stopped reading requests and stopped publishing completions. The
  host drained 1,591 times and missed nothing visible. This points to the
  firmware or the link, not to a lost interrupt. The timed-out requests stayed
  unread, and the state was the same to the end of the run.
- The host paces its sending. That does not prevent the stall.
- **The run continued without Wi-Fi**, as built. Return after a loss now works.

| Step | CPU workers | Highest temperature |
|---|---:|---:|
| 3 | 1 | 44.6 °C |
| 4 | 2 | 47.7 °C |
| 5 | 4 | 61.5 °C, throttled above 60 °C |
| 6 | 8 | 64.6 °C after 6 s |

- **It ended about 250 s early**, 7 s into step 6. The last samples read 64.6 and
  64.3 °C and the image stops at 65 °C in any zone. The stop line itself was lost
  to log rate limiting, so the heat stop is inferred. Idling the workers above
  60 °C is too slow for eight busy CPUs. Steps 2 and 6 gave no network result.

## Run 14: memory is about eleven times slower than on stock

`83820f9a…`, AP `884c9af5…`, 20:27:45 to 20:56:07. `ANDROID_CLOSED_HEALTHY`,
console `DATA`, station `BOTH_LOST`.
[server2 image](S22PLUS_SERVER2_CLOCKS_H0_2026-12-23.md).

| 64 MiB, `memlat` | CPU 7 read | CPU 7 latency |
|---|---:|---:|
| Stock Android | 31.3 GB/s | 127 ns |
| This image, minute 0 | 2.9 GB/s | 625 ns |
| This image, minute 14 | 3.0 GB/s | 605 ns |

- All eight CPUs read 64 MiB at 2.5 to 3.0 GB/s. Inside the caches speed is
  normal: CPU 7 reads 21 to 25 GB/s up to 4 MiB. The limit is therefore between
  the CPU cluster and memory, not in a core. Unused clocks are kept on here, so
  the S20+ cause (display clock) does not explain this phone.
- HoneyDispatch passed at minutes 0, 8, 14 and 20 with 8 records.
- **Wi-Fi stalled at 1,513.9 s** under light use and ended the run early. The
  minute 26 test found no link.

**How stock does it, read on this phone after the run.** At idle the DDR request
is 547 MHz, LLCC 300 MHz and L3 307 MHz. While `dd` moved 13 GB/s they rose to
2,092 to 3,196 MHz, 806 MHz and 1,651 MHz within 0.25 s, and fell back after it.
Bandwidth and latency monitors raise them. This kernel has neither, and nothing
else asks for memory speed on behalf of the CPUs. A missing request is the
leading explanation. server3 tests it by switching the request within one boot.

## Run 15: memory is slow because nobody asks for speed

`c67ecfdf…`, AP `f88985b2…`, 20:59:15 to 21:32:40. `ANDROID_CLOSED_HEALTHY`,
station `HEALTHY_30M`. server3 image, CPU 7, 64 MiB, switched within one boot.

| Request | DRAM clock | Read | Latency |
|---|---:|---:|---:|
| Off | 200 MHz | 2,814 to 2,869 MiB/s | 591 to 615 ns |
| Medium | 1,555 MHz | 16,071 to 16,338 MiB/s | 204 to 205 ns |
| Max | 3,205 MHz | 19,163 to 19,486 MiB/s | 139 ns |

- **Cause proven.** The effect appeared and disappeared in three series.
- Max is about 65% of the stock read speed (31.3 GB/s) and near its latency
  (127 ns).
- No Wi-Fi stall in this run. HoneyDispatch passed with 8 records.

## Run 16: USB is at its limit, and a Wi-Fi bulk send stalls at once

`2a199ab0…`, same server3 AP, 21:33:39 to 21:49:07. `ANDROID_CLOSED_HEALTHY`,
station `WIFI_LOSS_USB_ALIVE`.

- **USB transfer** of 150 MiB ran at about 39.5 MB/s from the phone and 35 to
  37 MB/s to it. The memory request made no difference. That is close to the
  practical limit of USB 2. server1 gave about 4.4 MB/s, before the USB
  transfer fix in server3.
- **Wi-Fi send** of 40 MiB from the phone started at about 768 s with memory at
  `off`. It never finished. The driver's first query timeout is at 778.3 s, so
  the link had stopped by about 776 s. The run ended early as built.
- Wi-Fi had been healthy for over 12 minutes of light use.

## Run 17: receiving stalls it too, within one second

`5e3e3695…`, same server3 AP, 21:49:56 to 21:56:34. `ANDROID_CLOSED_HEALTHY`,
station `BOTH_LOST`. Memory request at `max` before the transfer.

| 1 s samples on the phone | Before | After |
|---|---:|---:|
| Packets received | 196 | 954, then frozen |
| Bytes received | 34,667 | 1,152,165, then frozen |
| Interrupts | 580 | 903, then frozen |
| Packets queued to send | 201 | 506, later 511 with retries |

- A 10 MiB upload to the phone stopped after 1.1 MB. **Neither sending nor slow
  memory is needed for the stall.** A burst is enough in this image.
- Run 7 moved 64 MiB each way over Wi-Fi at 11 MB/s and stayed up for 30
  minutes. The PC and its wired link (100 Mbit/s) are unchanged and
  the [server1 build](S22PLUS_SERVER1_IMAGE_H0_2026-12-23.md) reports the same 13 modules.
  Its device tree is byte-identical to that of the load images that stalled in
  runs 10 and 13. The next run repeats the run 7 image with the same transfer.

## Run 18: the run 7 image now stalls as well, at the same packet count

`9bb4cbf1…`, AP `5eed29ef…` (the run 7 file), 21:57:06 to 22:00:58.
`ANDROID_CLOSED_HEALTHY`, station `WIFI_LOSS_USB_ALIVE`.

- The same upload froze at once. Received packets went from 89 to 974 and
  stopped, 1.35 MB, interrupts 741.
- **So nothing we changed between the images causes the stall.**
- **The packet count is the pattern.** Received at the stall: 970 completions in
  run 13, 954 packets in run 17, 974 in run 18. The driver posts 1,007 receive
  buffers at start (run 13, `rxbuf_post w=1007 r=0`). Leading reading: the chip
  uses up the first batch and never uses the buffers posted after it. Light use
  reaches that number later, which would fit runs 12 and 14.
- Not proved. The `r=1007` in the run 13 dump may be the host's cached copy.
  Run 7 itself is a counterexample, with about 45,000 packets received.

## Run 19: packet ID 0 reserved plus a DMA barrier, no stall in 30 minutes

`45c9cbdb…`, AP `e6803f42…` (server-net-p), started 22:53:24,
`ANDROID_CLOSED_HEALTHY` at 23:26:56, station `HEALTHY_30M`.

Two driver changes against run 18: receive packet IDs run from 1 to 1,024, never
0, and a barrier sits before each ring doorbell.

| Measure | Runs 13, 17, 18 | Run 19 |
|---|---|---|
| First 64 MiB upload | stopped within 1 s | 5.97 s, 11.2 MB/s |
| Packets received | 954 to 974, then nothing | **407,046** |
| Receive ring laps | 0 | 398 |
| Transfers | first one failed | 54 of 54 good |

- The driver counted 422 times when ID 0 would have carried data.
- Not separated yet: which of the two changes cured it. Run 20 uses the same
  image with the barrier but with ID 0 allowed.

## Run 20: ID 0 allowed again, stall at 976 packets. Cause proved

`12510836…`, AP `0298251b…` (server-net-q), started 23:27:17. Same image as run
19 with the barrier kept, but packet ID 0 allowed.

- The first upload stopped after 0.3 s and 3.19 MiB. 976 packets received, and
  no more after that. The driver counted ID 0 carrying data exactly once.
- **Packet ID 0 is the cause of the S22+ Wi-Fi stall.** The barrier alone does
  not cure it.
- Every S22+ mainline image needs `pktid0.patch`. The S20+ did not stall with the
  shared pool and is a different chip.

Run 20 closed `ANDROID_CLOSED_HEALTHY` at 00:00:24 on 12-24, station `NO_PROOF`.

## Run 21: full stock match, also no stall

`d40b0f8d…`, AP `8ee03328…` (server-net-w), started 00:00:32 on 12-24.
Packet ID 0 reserved, receive depth 2,048 and the stock completion doorbell.

- All transfers completed. 410,060 packets received, 200 ring laps, ID 0 skipped
  101 times where it would have carried data.
- Same speed as run 19, 11.2 to 11.3 MB/s. The extra stock settings bring no
  visible gain, so server images keep the smaller change of run 19.

Run 21 closed `ANDROID_CLOSED_HEALTHY` at 00:33:52, station `HEALTHY_30M`.

## Run 22: server4, automatic memory speed and the Wi-Fi fix together

AP `0731c9b0…` (server4 with exit diagnostics), started 00:49:11 on 12-24.

| Check | Result |
|---|---|
| First 64 MiB Wi-Fi upload | 10.7 MiB/s, no stall |
| 200 MiB each way, twice, Wi-Fi | 11.0 MiB/s, no stall |
| 200 MiB each way, twice, USB | 34.8 to 37.4 MiB/s |
| **CPU 7 read, 64 MiB, automatic votes** | **18,048 and 18,731 MiB/s** |
| Same, manual medium and maximum | 17,454 and 19,546 MiB/s |
| Latency, automatic / maximum | 294 / 140 ns |
| Health at 9, 13, 17, 21 and 25 minutes | good, probe 228 to 248 ms |
| Idle votes after traffic | back at the minimum, no fallback |
| Peak temperature | 42 °C in the last vote sample, no cooling step |

- **Memory speed now rises by itself.** Without votes it was 2,855 MiB/s (run 15).
  Latency under automatic votes is still twice the maximum setting.
- The operator logged in over SSH and looked around.
- The two early VM exits came from a busy PC. server3 failed the same way there.

Run 22 closed `ANDROID_CLOSED_HEALTHY` at 01:22:28, station `HEALTHY_30M`.

## Run 23: diskroot S1, read-only census of the Linux partition

`27f31a79…`, AP `4c33cfe5…`, started 02:08:25 on 12-24, attended.

- Upstream `ufshcd` and `sd` brought up the disk 61 s after kernel start, on the
  server4 system with Wi-Fi and USB running.
- `native_data` mounted read-only and unmounted cleanly. **Zero writes admitted.**
- Signed census: 49,727,889 blocks of 4 KiB (189.7 GiB), 189.5 GiB free. The
  partition is 191.458 GiB, not 128 GiB as older notes say.
- `os-release`, `dpkg` and the package status match the retained backup. So a
  Debian 13 tree with 131 packages is already there.
- Six device queries were refused by our barrier (exception events, current level,
  clock). They do not affect reads.

Run 23 closed `ANDROID_CLOSED_HEALTHY` at 02:41:44.

## Run 24: diskroot S2 refuses itself before the write

`f6ed5b78…`, AP `18c54b3f…`, started 02:44:08 on 12-24, attended, approved by the
operator. Closed `ANDROID_CLOSED_HEALTHY`.

- Record: error 117 at the opening of the write window. No filesystem was mounted
  read-write.
- Cause: our board driver marks the disk read-only in two places and the worker
  cleared one. The VM had only one, so it passed there.
- The old record left its counters at zero on failure. A flush may have been sent.
  No data write was possible on that path. The approval was treated as used.

## Run 25: diskroot S2b, first approved write under this contract, good

`b298f058…`, AP `68eda27f…`, started 03:17:34 on 12-24, attended, fresh approval.
`ANDROID_CLOSED_HEALTHY` at 03:50:49, station `HEALTHY_30M`.

- One 64-byte file created, synced and closed in 17 ms at service +45 s.
- 15 writes, 22 blocks, 10 flushes. The VM had 13 writes and the same 22 blocks and
  10 flushes.
- The same boot reopened the filesystem read-only and read the file back.
- Cold check after a reboot follows as run 26.

## Run 26: cold check not reached, USB network never got its carrier

`35021419…`, AP `85cc9bcf…` (diskroot-coldb), started 03:57:44 on 12-24, away.
`ANDROID_CLOSED_HEALTHY` at 04:01:25, station `NO_PROOF`, returned by itself.

- The PC saw the USB network device, but it stayed without a carrier until the
  guest gave up at uptime 47 s, as designed. No earlier run shows this.
- The check worker starts later, so storage was never opened. The same image runs
  again as run 27.

Correction to run 26: the USB carrier was not lost. The guest opens its USB network
only after the Wi-Fi start-up and route permit. That earlier stage did not finish
in time. See the [carrier study](S22PLUS_NCM_CARRIER_H0_2026-12-24.md). It happened
once in 24 registrations.

## Run 27: the file survived the reboot

`8deba177…`, AP `85cc9bcf…` (diskroot-coldb), started 04:05:19 on 12-24, away.
`ANDROID_CLOSED_HEALTHY` at 04:38:38, station `HEALTHY_30M`.

- The 64-byte file from run 25 was there after a full trip through Android.
- Zero writes and zero flushes. The file map equals the one signed in run 25.
- **S2 is complete.** Mainline can write to `native_data` and read it back after a
  restart. Next is the Debian installation, S3, with its own approval.

## Run 28: server5, a six-hour Debian server with the operator logged in

`2ccd7b96…`, AP `ffa18399…`, started 04:40:24 on 12-24, away.
`ANDROID_CLOSED_HEALTHY` at 10:43:40, station `HEALTHY_6H`.

- 71 health samples over 356 minutes. Zero Wi-Fi drops and zero reconnects, five lease renewals.
- CPU peak at the last records 43 to 45 °C, battery 33.0 °C, 99 % charge, slab memory
  flat at 41 MB.
- The operator logged in over Wi-Fi from the daily phone with their own key, added to the
  running server.
- The server runs from RAM, so everything on it was gone at the end. That is what the
  disk root is for.

## Run 29: diskroot S3, Debian installed twice on the phone's own disk

`e4db0503…`, AP `1a495f59…`, started 10:43:50 on 12-24, attended, fresh approval for this
one write. `ANDROID_CLOSED_HEALTHY` at 11:17:19, station `HEALTHY_30M`.

- Two copies of the Debian tree, A and B, were written into new directories of the
  existing `native_data` ext4 and published. No partition change and no format. The older
  Debian from the Samsung-kernel experiments is kept as source and rescue copy.
- 691 writes, 113,424 blocks (443 MiB) and 18 flushes in 2.34 s. The limits were 524,288
  blocks and 300 s.
- The same boot reopened the disk read-only and read both trees back. The signed record
  verifies on the PC, `errno=0`, all seven steps complete.
- Not shown yet: that the trees survive a restart. The next disk start checks that.

## Run 30: first boot of Linux 7.3.11 on this phone, equal to 7.2.11

`a4793151…`, AP `7b93586f…` (compare73-g0q), started 11:17:29 on 12-24, attended.
`ANDROID_CLOSED_HEALTHY` at 11:50:52, station `HEALTHY_30M`. Same user space as run 22.

| | 7.2.11, run 22 | 7.3.11, this run |
|---|---|---|
| CPU 7 read, 64 MiB, automatic votes | 18,048 and 18,731 MiB/s | 18,142 and 18,826 MiB/s |
| Same, manual medium / maximum | 17,454 / 19,546 MiB/s | 17,103 / 19,299 MiB/s |
| Latency, automatic / maximum | 294 / 140 ns | 293 to 295 / 138 ns |
| Wi-Fi, 200 MiB each way, twice | 11.0 MiB/s | 11.0 to 11.1 MiB/s |
| USB, 200 MiB each way, twice | 34.8 to 37.4 MiB/s | 34.4 to 37.3 MiB/s |
| Probe time at 9 to 25 minutes | 228 to 248 ms | 193 to 258 ms |

- First 64 MiB Wi-Fi upload 10.8 MiB/s, no stall. Five health checks good.
- One boot of 30 minutes. No storage, no long stay and no lease renewal on 7.3.11 yet.

## Run 31: server6-short, first Debian from the phone's own disk, ended by our heat limit

`6536424f…`, AP `2e65ed97…`, started 12:09:34 on 12-24, attended, fresh approval for this one
write session. `ANDROID_CLOSED_HEALTHY` at 12:20:53, station `BOTH_LOST`.

- Both Debian copies from run 29 were still there and matched after the restart. Disk ready
  about 105 s after boot, copy A as source and B as the trial.
- The operator logged in from the daily phone through the PC, ran `apt update` (10.2 MB in
  3 s) and started `apt install tree`.
- At uptime 519.98 s the station stopped: `cpu_mc value=65700 limit=65000`. The limit is
  ours. One short burst on a fast core reached it. Idle was 38 to 43 °C.
- Storage closed in order: 264 commands, 38,603 blocks, 24 flushes, nothing failed or
  pending. The trial was dropped, the installed package with it. Copy A stays the last
  closed one.
- The write approval is spent. The next run needs a heat policy that holds such bursts by
  frequency steps, an independent review of it and a new approval.

## Run 32: six hours on Linux 7.3.11 with nobody at home

AP `67ae065c…` (server5-73), started 16:43:12 on 12-24, unattended. The operator had left for
work. `ANDROID_CLOSED_HEALTHY` at 22:46:37, station `HEALTHY_6H`, returned by itself.

- 72 health samples, five minutes apart: Wi-Fi drops 0, reconnects 0, five DHCP renewals.
- Hottest CPU sensor 36.2 to 44.1 °C, battery 26.5 to 31.6 °C at 99 %, charging held.
- Probe time 231 to 292 ms without a trend.
- Available memory fell by 56 MiB in six hours, kernel slab grew by 7 MiB. Run 28 on
  7.2.11 had no Wi-Fi drop either.
- RAM server only. No disk writes. The panel was not confirmed dark for this run.
- Revision 176 was adopted 18 s after the start. The run kept its original grant.
- **Rule missed.** The contract, before and after revision 176, excludes released memory
  reservations from away runs. This image releases the RDX reservation and the caller did
  not check it. Away runs 26, 27 and 28 missed the same rule. All four closed healthy. No
  further away run releases RDX. [The review](S22PLUS_RDX_AWAY_H0_2026-12-25.md) recommends an image that keeps it.

## Run 33: restart1, the phone restarts itself

`a5abc230…`, AP `699b9fc0…`, started 01:47:56 on 12-25, attended. `ANDROID_CLOSED_HEALTHY` at
01:53:36, station `NO_PROOF` as expected.

- After 75 healthy seconds Linux asked for a plain restart at uptime 141 s. The same BOOT
  came up again with a different boot tag. No key was pressed.
- The second boot loaded the Wi-Fi firmware as the first did, then ended at 47.07 s and went
  to Download. The rescue login never opened.
- Cause by VM reproduction: our own 15 s progress deadline. The exact radio state on the
  phone is unknown. [restart2](S22PLUS_RESTART2_WIFI_H0_2026-12-25.md) carries the fix.

## Run 34: stall1, the hardware watchdog brings the phone back

`680f44c6…`, AP `ca942270…`, started 01:54:21 on 12-25, attended. `ANDROID_CLOSED_HEALTHY` at
02:01:02, station `BOTH_LOST` as expected.

- Feeding stopped at uptime 140.9 s while all other checks went on. The console was lost
  and a new boot with a different tag followed. No key was pressed. The log does not name
  the reset source.
- The second boot ended at 47.07 s exactly like run 33 and returned to Download.

## Run 35: server7, a separate Debian on the phone's own disk

`e9e01042…`, AP `527d09ba…`, started 02:02:42 on 12-25, attended, storage consent of the operator.
`ANDROID_CLOSED_HEALTHY` at 02:36:12, station `HEALTHY_30M`.

- Storage came up at 91 s and the inner Debian ran from entry 41, `native_data`. The PC
  renewed the storage permit every 45 s, 38 times. It closed on its timer at 1,782 s.
- The signed record verifies on the PC: `errno=0`, all seven steps, 108,845 of 524,288
  blocks, 142 of 16,384 flushes, 1,036 writes, nothing pending or refused.
- The operator logged in from the daily phone. A chroot walk as inner root stayed on the
  inner root (same device and inode).
- `apt` first failed to resolve names. Our setup had copied `/etc/resolv.conf` and one apt
  preference file with mode 0400, and apt downloads as an ordinary user. After
  `chmod 644`, `apt update` and `apt install tree` worked. The VM had other file modes.
- `~/hello.txt` and `tree` were left on the disk for the next start to check.
- Not shown: a second start of this Debian, an interrupted write, away use.

## Run 36: restart2, Wi-Fi and a login after the phone restarts itself

`03c72666…`, AP `fccbc054…`, started 03:16:19 on 12-25, attended. `ANDROID_CLOSED_HEALTHY` at
03:24:20, station `NO_PROOF` as expected.

- Plain restart at uptime 141.4 s. The second boot had no answer from the PC and went on by
  itself. Wi-Fi came back and the rescue login opened at 60.9 s.
- The PC logged in over home Wi-Fi with the pinned host key at 61.8 s of that boot.
- The rescue service ended after exactly 120 s and the phone returned to Download. No key.
- Runs 33 and 34 failed at this point with the old 15 s deadline.

## Run 37: server5-73k-30, first boot with the RDX reservation kept

`c35db569…`, AP `08faa63a…`, started 03:24:34 on 12-25, attended. `ANDROID_CLOSED_HEALTHY` at
03:57:54, station `HEALTHY_30M`.

- The phone reported the 173 MiB reservation intact and outside system RAM.
- Available memory stayed at 6.30 GiB from minute 10 to 20. No Wi-Fi drop. CPU up to
  43.4 °C, battery 31.3 °C.
- The operator saw the panel dark and touched nothing. This run is the attended first boot
  for the six-hour away image with the same kernel, tree and guest.

## Run 38: server7-30b, the same Debian after a restart of the phone

`28ac7c48…`, AP `e0ed1f32…`, started 03:59:54 on 12-25, attended, storage consent of the operator.
`ANDROID_CLOSED_HEALTHY` at 04:33:18, station `HEALTHY_30M`.

- `~/hello.txt` from run 35 had its old content and time. The package `tree` was still
  installed. Both files with the wrong mode were repaired, the clock showed KST.
- `apt update` and the installation of `htop` worked without help.
- The signed record verifies on the PC: `errno=0`, 32,822 blocks, 58 flushes, 304 writes.
- At the operator's request the agent logged in. It added a PC test key with the signed
  key command and removed it again after the test.
- The operator's own login from the daily phone did not reach the server this time. The
  server log shows no attempt.
- After the close the agent removed the storage consent from the session on the operator's
  word. It added nothing.
