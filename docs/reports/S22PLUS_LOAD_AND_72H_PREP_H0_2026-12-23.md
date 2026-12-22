# S22+ FYG8 load and 72-hour soak preparation

23 December 2026 · SM-S906N / g0q / S906NKSS7FYG8 · **H0 only**

**Measured.** Both 12-hour runs gained about 3.6 MiB of slab. The last four
hours averaged +79 and +46 KiB/h. Neither run identifies the cache. The
offline fixture adds authenticated hourly cache snapshots and a separate
load mode. Both default off. No handset session, sealed image, registration,
contract, controller or recovery change.

## Two retained runs

[Reconciliation](../../workspace/public/src/platform/load72_h0/tails.py)
used private copies of `task-1/operation-0001/io-mainline-evidence/station/`
under these two output directories.

* **Base** — `s22plus-bv2-12h-attended-h0-20261219-2`
  ([original report](S22PLUS_BV2_12H_RUN2_2026-12-19.md)).
* **ACM** — `s22plus-bv2-acm-12h-attended-h0-20261219-1`
  ([original report](S22PLUS_BV2_ACM_12H_2026-12-20.md)).

**Measured.** In each case all 145 USB tail files matched the boot, cursor,
length and SHA-256 of their trace prefix and every decoded row in the
corresponding rolling window. The 4,576 row appearances per run reduced to
1,441 unique contiguous sequences spanning 43,200.003 s. This compares
the saved tails with the saved U responses. They share a source. Original
authentication comes from the closed runs. This analysis used no old keys
and did not recheck the original MACs.

| Per run, 30 s samples | Base | ACM |
|---|---:|---:|
| Slab, first → last KiB | 28,492 → 32,160 | 28,548 → 32,156 |
| Growth, KiB (MiB) | 3,668 (3.582) | 3,608 (3.523) |
| First 30 s growth, KiB | 556 | 652 |
| Growth in successive 4 h blocks, KiB | 2,596 / 756 / 316 | 2,760 / 664 / 184 |
| Falling 30 s intervals | 19 | 36 |
| MemAvailable change / minimum, KiB | −17,392 / 6,714,780 | −19,460 / 6,712,160 |
| Sum of sampled RSS, KiB | 21,904 → 21,420 | 21,908 → 21,424 |
| Hottest of 17 zones, min / median / max °C | 34.5 / 39.0 / 40.3 | 34.2 / 39.6 / 40.7 |
| Battery, start / median / max / end °C | 26.4 / 31.0 / 31.8 / 30.8 | 26.0 / 31.7 / 32.4 / 32.1 |
| VCELL range, mV rounded | 4,329–4,340 | 4,331–4,341 |
| Signed current, min / median / max mA | −38.281 / 2.343 / 111.718 | −42.968 / 2.343 / 103.906 |
| RSSI, min / median / max dBm | −53 / −47 / −44 | −54 / −49 / −45 |
| Reported TX link rate, min / median / max Mb/s | 292.5 / 325 / 433.3 | 292.5 / 325 / 390 |

Both showed SOC 100 → 99%, charger status `full` on every row, current
of both signs, no skin channel (`−1`), 12 lease renewals and zero recorded
disconnects, DHCP failures, rekey failures, brcmfmac errors or overruns.
Reported link rate and RSSI cannot measure application goodput. The gauge
samples cannot resolve instantaneous power, unsampled peaks or cell wear.

| Hour ending | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Base Δ KiB | 1540 | 456 | 344 | 256 | 224 | 212 | 144 | 176 | 92 | 24 | 104 | 96 |
| ACM Δ KiB | 1740 | 504 | 344 | 172 | 216 | 144 | 172 | 132 | 140 | 16 | 32 | −4 |

Hour *h* uses sequence `1 + 120h` because sequence 1 is time zero. The
older tables match `120h`, one sample earlier. For example, ACM peaked at
32,188 KiB at sequence 1,440 and ended 32 KiB lower. This explains the
different last increment.

**Inferred.** Both curves are consistent with early cache population and
slower subsequent growth. Neither curve decays monotonically. Averages
over hours 1–4, 5–8 and 9–12 fall from 649 to 189 to 79 KiB/h and from
690 to 166 to 46 KiB/h. The similar totals with and without ACM make ACM
unnecessary to observe this pattern. One boot per configuration cannot
isolate its incremental cost.

**Unknown.** BV21 has aggregate Slab, no per-cache counts or reclaim split.
An allocation site, driver, lasting leak, eventual plateau and 72 h slope
remain unidentified. RSS includes shared pages, MemAvailable is an estimate
and their differences cannot be assigned to slab. Ambient temperature, RF
conditions and workload were uncontrolled between runs.

## Optional cache evidence

[Producer](../../workspace/public/src/platform/load72_h0/evidence.inc) ·
[decoder](../../workspace/public/src/platform/load72_h0/load72.py)

The diagnostic takes a copy of the base v2 meter row at time zero and
every 120th interval through sequence 8,641. One bounded read of
`/proc/slabinfo` v2.1 per selected row keeps all caches for offline ranking.
The VM sends raw bytes on a separate virtio port. Its 64-byte header
binds type, boot, BV21 sequence, BOOTTIME, elapsed time, aggregate slab,
read duration and payload length. The existing STA1 HMAC-SHA256 code
covers header and body with a fresh private VM key per boot. The host
syncs raw output before decoding, checks the console boot and validates
MAC, order, schedule, extent and cache format. No BV21 wire change, health
credit, extra gauge read or workload on the default path.

For each hour and since baseline, rank the eight largest absolute changes
in nominal KiB (`num_slabs × pagesperslab × 4`) with signed active-byte
deltas (`active_objs × objsize`), the balance of other caches and the
difference from the aggregate Slab change. New and disappeared names have
a zero opposite endpoint. Reject ambiguous duplicates or incomplete frames.
The retained kernel's `mm/slab_common.c:cache_show` prints nominal order and
slot size. `mm/slub.c:get_slabinfo` uses approximate free counts. Cache
merging, allocation order fallback and different sampling instants can
leave a residual. A cache name narrows the investigation without proving
ownership, liveness or reclaimability.

## Load design and proposed criteria

[ARM64 fixture](../../workspace/public/src/platform/load72_h0/peer.c) ·
[workers](../../workspace/public/src/platform/load72_h0/load.inc) ·
[VM harness](../../workspace/public/src/platform/load72_h0/qualify.py)

The fixture reuses the retained archive selection, static ARM64 build,
two-NIC harness, HMAC and exact 1 MiB GET/PUT exchange from Wi-Fi work
`73046c882d`. The protected L1 kernel runs diskless with two vCPUs and
768 MiB. The second NIC belongs to the simulated lab PC in its own guest
network namespace. QEMU's internal hub has no host backend or forwarding.
Both sockets bind the compiled private IPv4 address and interface with
`SO_DONTROUTE`. The server checks the source, and the client has one
destination on TCP 18080. No DNS, gateway, public traffic, host listener,
bulk storage or SSH login. Each request gets a fresh connection and one
boot-specific body checked byte-for-byte in RAM, fixed HTTP response and
EOF. Traffic data does not authenticate a physical PC.

**Proposed load pass.** A separate 30-minute trial has six consecutive
300 s phases. Send to the PC, receive from the PC, run one then two
lower-priority integer workers, then repeat send and receive with both
workers running. No load during the proposed 72 h idle-service baseline.
Require all six complete phases in order and authenticated summaries.
Count only verified bodies completed within each window. Divide whole
payload bits by scheduled seconds. Require ≥5 decimal Mb/s per network
phase and progress from each selected CPU worker throughout. Record
worker CPU time, work blocks and largest observed progress gap. No CPU
frequency or core-affinity changes.

**Stop.** Check before starting and poll at 50 ms during load. Stop at
any of 17 zones ≥65 °C, battery ≥42 °C, invalid/missing inputs, zone
or monitor age ≥750 ms, gauge age ≥35 s, worker death, CPU progress
gap ≥1 s, late or incorrect body, completion gap ≥5 s including startup,
or insufficient throughput. These are proposed test limits. The VM
injects readings. Real thermal margins under load are unknown. Allow one
outstanding request, at most 100,000 attempts per network phase and no
retry. A boundary-crossing request keeps its original gap limit and earns
no rate credit. A separate supervisor terminates and reaps workers before
reporting. Its alarm caps the full VM load at 1,860 s. All base health,
contact, watchdog and return stops would still apply independently.

## Proposed 72 h evidence budget

**Schedule and pass.** For 259,200 s after promotion require one boot,
8,641 ordered distinct 30 s BV21 acquisitions, 4,321 scheduled 60 s
HTTP/SSH slots and 865 scheduled 300 s pulls including endpoints. Keep
[base v2](../operations/S22PLUS_BASE_V2_CAPABILITY.md) slot rules, fresh
challenges, bounded rechecks and transient counts. Require full same-boot
coverage, valid lease, link, sensor and feed evidence, no reset, disconnect,
DHCP/rekey failure, overrun or safety stop, verified disarm, return and
healthy closure. Stop on any earlier base failure, including zone ≥70 °C,
battery outside [0,45) °C, stale health, watchdog or guardian loss,
WLAN silence ≥90 s or USB silence ≥330 s. Keep the 5 s feed target and
gaps below 15 s. Diagnostics never delay a stop or establish health.

Report cache coverage separately. Require 73 valid snapshots matched to
the same boot and selected BV21 rows for complete attribution. Preserve
a partial prefix on loss and label affected intervals unknown. Compare
first, middle and last 24 h rates, 4 h changes, MemAvailable, RSS, cache
deltas and residuals. A persistent or accelerating late increase with
falling available memory warrants follow-up. Two short runs cannot justify
a numeric leak cutoff or a saturation prediction.

| Private evidence | Count or size | Provisioning estimate |
|---|---|---|
| BV21 health | 336 bytes × 8,641 = 2,903,376 bytes before framing | 32 guest slots = 10,752 bytes. The existing 28-byte acquisition array would need 241,948 bytes. |
| Station trace | 1,053,462 / 1,056,641 bytes measured at 12 h | About 6.05 MiB at six times the larger run. Reserve 512 MiB including base64, errors and rechecks. |
| Retained USB tails | 3,507,519 / 3,506,944 bytes measured at 12 h | About 20.1 MiB at six times the larger run. Reserve 320 MiB including extra banner witnesses. |
| Slab evidence | 73 × (128 KiB + 64-byte header + 32-byte MAC) ≤ 9,575,264 bytes | 10 MiB raw, 10 MiB for summaries. One reusable 128 KiB guest payload buffer plus framing and one overflow byte. |
| Optional ACM | Existing 64 MiB cap | Separate, diagnostic only. No assumed sixfold extension. |

**Inferred storage envelope.** Reserve 1 GiB on the PC for these streams.
The conservative trace allowance fits one startup plus seven transactions
per slot (two H, two S, two U, one fallback), each budgeted at 16 KiB for
a maximum 10,945-byte capture plus encoding and metadata. That overcounts
mutually exclusive failures. Allow one tail up to 64 KiB per slot, including
unscheduled witnesses. These planning allowances leave live
limits unchanged. No packet dumps or bulk bodies. Reserve recovery evidence and
time separately. Keep mandatory raw bytes on exhaustion and stop before
loss. Optional diagnostics can end without extending service.

**Current limits.** A duration substitution would fail. The
[board coordinator](../../workspace/public/src/platform/soak12h/board_live.inc)
rejects step 8,700, while 72 h targets about 51,840 feeds. The
[12 h build](../../workspace/public/src/platform/base_v2/bv2_12h.py)
has a fixed meter count and multiple absolute cutoffs. The
[owner](../../workspace/public/src/scripts/revalidation/s22plus_soak12h_owner_v1.py)
pins the whole trace with the default
[2 MiB record bound](../../workspace/public/src/scripts/revalidation/s22plus_native_records_v3.py).
The [standalone classifier](../../workspace/public/src/platform/soak12h/classify.py)
also has a 12 h horizon and 4 MiB trace check. Even the unencoded row
payload exceeds 2 MiB. A future implementation needs a duration-specific
meter, watchdog and return budget, bounded trace handling and matching
replay. Avoid re-reading and hashing the growing trace at every pull by
maintaining the same prefix digest incrementally. No active path changed.

## VM results and reproduction

**Measured.** Seven final ARM64 boots passed in
`workspace/private/outputs/load72-4rehw1fa/`. The default emitted zero
bytes. The accelerated slab run exercised all 8,641 calls to the retained
meter's `snapshot` in 239.786 s of guest BOOTTIME between selected endpoints.
Only the schedule advanced by 72 h. The 73 authenticated frames occupied
1,284,070 bytes and each contained 161 caches. Slabinfo reads took
1.220–3.446 ms, median 1.888 ms, excluding transport and MAC. A separate
synthetic maximum-size replay passed at 9,575,264 bytes.

**Positive control.** Holding 128 unconnected TCP sockets across the
second snapshot produced +352 KiB nominal TCP and +96 KiB sock_inode_cache.
Total nominal change was +500 KiB against +740 KiB aggregate, leaving
+240 KiB unassigned. The next snapshot after close retained the nominal
capacity. This is a VM control only. The first all-row attempt stopped
at the 80 s fixture alarm with 45 frames. The final accelerated meter
fixture alone uses a 300 s cap.

| Short VM phase, 4 s each | Whole MiB | Payload Mb/s | Worst completion gap ms | CPU time per worker ms |
|---|---:|---:|---:|---|
| Phone TX | 119 | 249.56 | 147 | — |
| Phone RX | 141 | 295.70 | 49 | — |
| CPU 1 | 0 | — | — | 3,881 |
| CPU 2 | 0 | — | — | 3,917 / 3,901 |
| TX + CPU 2 | 92 | 192.94 | 76 | 2,051 / 1,859 |
| RX + CPU 2 | 99 | 207.62 | 90 | 1,828 / 1,743 |

All four network phases excluded one crossing request. Longest observed
worker progress gap was 77 ms during the normal run. The simulated PC
shares both vCPUs with the server. These numbers measure virtio, emulation
and host contention. They cannot estimate radio throughput or throttling.

Four separate combined-load boots exercised stops. A simulated 65 °C
last zone, 42 °C battery and absent gauge at 1,000 ms ended with workers
reaped by 1,044, 1,023 and 1,045 ms respectively. With 32 KiB of the
fifth body sent and the remainder withheld, the peer recorded four whole
bodies, five attempts and 5,052 ms since the last completion. No retry.

Run from this worktree with a private copy of each station's trace and
tails directly under `load72-inputs/<run-name>/`. The harness wraps each
VM with the shared flock and copies its retained inputs locally.

```sh
L=workspace/public/src/platform/load72_h0
python3 -B "$L/tails.py" workspace/private/outputs/load72-inputs
python3 -m py_compile "$L"/*.py tests/test_s22plus_load72_h0.py
python3 -B -m unittest tests/test_s22plus_load72_h0.py tests/test_s22plus_base_v2_integration.py
python3 -B "$L/qualify.py" --slab --load
```

**Checks.** Eight [new tests](../../tests/test_s22plus_load72_h0.py)
and four base integration tests passed. The [FYG8 checklist](../operations/S22PLUS_FYG8_PAST_FAILURE_CHECKLIST.md)
ABI and ARTIFACT checks cover the static AArch64 ELF (`file`), retained
kernel and diskless archive. IO, WIRE, SEMANTIC, PERSIST and AUDIT cover
the actual C producer, synced raw stream, MAC, chronology, negative
fixtures and retained trace comparisons. Physical HOST, ROUTE, DISPLAY
and RETURN are outside this fixture.

**Unknown and operator decision.** The optional `--sustained` VM profile
(six 300 s steps), real Wi-Fi, sensor lag, board overhead, actual 72 h
stability and recovery under load remain untested. Decide whether to
pursue the separate 30-minute load trial first, with the proposed limits,
then the 72 h baseline with hourly cache evidence. Both need a future
scope and integration. The live L0/L1 profile excludes load. A handset
version needs the real fresh sensor source, isolated PC endpoint and
filter, authenticated same-boot diagnostic drain independent of health,
and validated timing and return. No physical authority follows from H0.
