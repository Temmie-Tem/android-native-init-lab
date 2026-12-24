# S22+ FYG8 · six-hour RAM and return evidence · 25 December 2026

**H0 PASS for an attended six-hour diagnostic.** Run 32 shows startup allocation, steps and transient dips.
There is no demonstrated kernel regression or unbounded leak. Keep the limits and collect better data.

## Confirmed on the phone

[Run 28](S22PLUS_LEAN_RUNS_2026-12-23.md) lasted six hours. Run 30 was 30 minutes on 7.3.11.
[Replay](../../workspace/public/src/mainline/kernel73_h0/s22/server573_samples.py) verifies signed station evidence and matches
USB tails, all 360 minute rows and PC pulls. Each long run had 721 samples including both endpoints. Grid lag ≤4 ms.

| Measure | 28 · server5 · 7.2.11 | 32 · server5-73 · 7.3.11 |
| --- | ---: | ---: |
| PC pulls, service minutes | 71, 4–356 | 72, 0–356 |
| PC change in available KiB | −29,204 | −56,440 |
| Signed change 0–360 / 1–360 min, MiB | −65.34 / −28.95 | −63.02 / −30.50 |
| Hourly median available KiB | 6794582 6786914 6781560 6777942 6775206 6767330 | 6788862 6783046 6779964 6775198 6768548 6768460 |
| Slab added in first 30 min / whole run, KiB | 5956 / 7764 | 5272 / 7256 |
| Available MiB/h after 30 min / last two hours | −4.76 / −6.64 | −4.08 / +0.62 |
| Dips >4 MiB reversing >4 MiB within 30 s | 16 | 19 |

The reported 56 is 55.12 MiB on the PC interval. The two PC starts bias the comparison.
Slopes fit nonoverlapping half-hour medians by least squares. The last four bins flatten only on 32.
The five pre-finish lease renewals there changed availability by −1020, +644, +60, −2412 and +8020 KiB.
The sixth coincided with a 17,544 KiB rebound. The final export window is noisy. No consistent lease cost is evident.

**Conditional projection.** Count startup once through the first bin midpoint, then extend the later slope.
At 7 / 30 days that costs 836 / 3463 MiB on 28 and 718 / 2970 MiB on 32.
Repeating every endpoint loss including startup gives 1829 / 7840 and 1765 / 7562 MiB.
Both naive month totals exceed initial availability. Six hours cannot distinguish a later plateau from continuing growth.

## What accounts for it

- Slab growth slowed to 0.04 / 0.14 MiB/h over the last two hours. Its reclaimable split is missing.
  Minute available minus free varied over only 1272 / 1456 KiB. The net reclaim credit changed little.
  Linux 7.3.11 `mm/show_mem.c` discounts file pages and reclaimable kernel memory and subtracts reserves.
  The readings cannot isolate cache, anonymous pages, shared memory or offsetting changes.
- The [meter](../../workspace/public/src/platform/soak12h/meter.c) keeps the first 16 nonzero RSS entries in scan order.
  It omitted processes on 720 rows per run. For 14 always visible PIDs summed RSS rose 6276 / 6260 KiB,
  mostly journald (+3708 / +3660) and PID 1 (+2280 / +2184). Two later PIDs stayed at about 31 and 8 MiB
  whenever seen (720 and 711 rows). A missed process or PID reuse remains possible.
- The last exports contain 5,466,430 / 5,448,743 bytes of rendered journal, 39,758 / 39,629 lines,
  including 38,015 / 37,944 sshd lines and 12,417 / 12,432 loopback accepts. The health probe logs in repeatedly.
  Other exported app payloads were empty. The temporary journal copy and tar during export can cost RAM briefly.
- **Plausible.** Journald RSS on 32 went from 8080 to a peak 14732 and ended at 11740 KiB.
  It fell roughly 3 MiB at minutes 119, 179.5, 239, 299 and 359, closely matching 28.
  Rotation and growth on tmpfs fit this pattern. Mapped pages overlap RSS and cache. Plain text size is not allocated space.
- **Contradicted.** The donor already specifies volatile journal use of 96 MiB, 8 MiB per file,
  16 files and a 200/30 s rate setting. Both boots logged 8M of 96M. App logs and store already have 8 and 1 MiB bounds.
  No evidence justifies changing logging, leases, the probe cadence or any stop condition.

## Return gap

| Run | Last guest row to armed note | Feed age then | Host note to Download proof | Margin |
| --- | ---: | ---: | ---: | ---: |
| 28 | 8.855 s | 1.400 s | 4.561 s | 6.763 s |
| 30 | 8.645 s | 3.600 s | 4.755 s | 6.670 s |
| 32 | 8.846 s | 3.042 s | 4.605 s | 6.721 s |

Each receipt matches restore intent and Android closure. Guest and host use separate clocks.
[Owner](../../workspace/public/src/scripts/revalidation/s22plus_soak12h_owner_v1.py) requires fresh Download before the earliest
of receipt +12 s, final U request +15 s and owner expiry. There is no continuous health observation during reset.
Neither the 44 ms difference between long runs nor the final sample shows a missed deadline. No return change.

## Diagnostic and checks

[Reader](../../workspace/public/src/platform/base_v2/resident_ram/server5_history.py) appends a live snapshot only to the newest
`s22-health` row. `s22-health memory` prints that row alone. The signed 30 s station records, minute ring and exports are unchanged.
Use `live_uptime_s` for the new observation. Its free and available readings include SSH and the reader (about 14 MiB RSS in QEMU).
It records Slab, both reclaim classes, Shmem, Cached, active/inactive file, AnonPages, allocated journal KiB,
largest visible PID and RSS, visible count and the reader's own RSS separately. No process names or commands.
These Linux kB fields are nonnegative KiB with no device threshold. Missing values use −1. Exited tasks are skipped.
Compare journal, Shmem, SUnreclaim and anonymous trends across rotations. Smaller processes can hide. No new health gate.

18 host tests passed including 72 scheduled pulls, a missed sample, proof refusal and 13 normal exports.
The 1536 MiB ARM64 VM used test credentials and the exact 7.3.11 Image and reader. The 300 s model passed both logins,
operator enrollment, HoneyDispatch, export during WLAN loss, renewal, reconnect and 11 signed samples.
It finished armed with 62 service feeds and zero stops. Journal allocation stayed at 8192 KiB. Shmem rose 8 KiB.
Three TCG starts returned armed before the reader ran (5002, 5164, 5046 ms health age versus 5000).
The pass staggered secondary PC checks by 12 s. No guest deadline changed. Host contention is plausible.

One combined stress attempt returned armed at 5123/5000 ms. The [isolated burst](../../workspace/public/src/mainline/kernel73_h0/s22/server573m_probe.py)
kept station checks, omitted extra PC tools and raised only the fixture's journal burst allowance to 60,000.
We discarded a batch missing [field terminators](https://systemd.io/JOURNAL_NATIVE_PROTOCOL/). It rendered zero messages.
The corrected run read back all 40,000 in order. After startup (4,000 to 40,000), eight journal steps added 24,544 KiB.
Shmem and Cached each rose 24,548 KiB, SUnreclaim 220 KiB. Top RSS stayed at 32,472 KiB. Count overlapping fields once.
This makes bounded journal growth a strong candidate. Different records and compression prevent a byte estimate for the phone.

## Delivery and operation

`workspace/private/outputs/server5-73m` · AP SHA-256 `7c078f0e60e866475c2418710f75d7d13df13c59ef28961cbafe573f3617395f`.
[Composition](../../workspace/public/src/mainline/kernel73_h0/s22/server573m.py) read back 818 members. Only the reader and six
fresh identity/binding files differ from run 32. Kernel, DTB, init, operator and host keys, stops and return are unchanged.
PASS for 20 loader cases, 1051 copy cases, EL1/2 entry and EL3 rejection, duplicate package equality, lean replay and disposable import.
No new full-duration VM or phone test. After merge, import from main and start watch during authorized service.

```sh
python3 workspace/private/tools/lean/import_delivery.py ../android-native-init-lab-honey/workspace/private/outputs/server5-73m server5-73m 60
workspace/public/src/platform/base_v2/resident_ram/s22 --profile server5-73m usb watch
```

Keep PC awake, home LAN and bound cable connected. Verify panel dark and UTC. Watch writes `memory-*.txt`
in the delivery worktree's private scratch directory for this profile at startup and each five-minute boundary.
Ordinary attended BOOT-only, minimum 60%, 21,600 s service and 23,200 s return budget plus restore and health.
No storage. [Revision 176](../operations/S22PLUS_LEAN_CONTRACT.md#session) excludes away use with released reservations.
The [inherited tree](../../workspace/public/src/platform/base_v2/resident_ram/server4.py) releases RDX. Run 32 began before adoption.

## Useful later

All external links checked 25 December 2026. [Linux-next proc](https://docs.kernel.org/next/filesystems/proc.html) and
[tmpfs](https://docs.kernel.org/filesystems/tmpfs.html) agree with retained 7.3.11 procfs accounting and the VM.
[Debian 13 journald](https://manpages.debian.org/trixie/systemd/journald.conf.5.en.html) prunes archived files.
Donor settings were verified. Phone rotation and steady state remain unobserved.

## Traps seen elsewhere

[VmRSS](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html) is approximate. [Allocated blocks](https://man7.org/linux/man-pages/man7/inode.7.html)
use 512-byte units here (checked against 7.3.11 task accounting and VM allocation respectively).
The [27 August 2025 S22 port](https://lists.openwall.net/linux-kernel/2025/08/27/1467) targets another model, checked against our DT.
No matching attribution from the upstream and lore searches, SM8250/8450 Samsung ports, postmarketOS, LineageOS, Asahi or errata.
