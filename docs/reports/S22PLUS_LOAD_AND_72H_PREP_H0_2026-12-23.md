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

## Initial isolated VM results and reproduction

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

**Initial scope.** The optional `--sustained` VM profile
(six 300 s steps), real Wi-Fi, sensor lag, board overhead, actual 72 h
stability and recovery under load were untested. The proposal was to
pursue the separate 30-minute load trial first, with the proposed limits,
then the 72 h baseline with hourly cache evidence. See the subsequent
integration below. The live L0/L1 profile excludes load. No physical authority follows from H0.

## Early-ACM image integration

**Scope.** These are two additional unregistered, private FYG8 board builds.
Neither has a seal, grant, task, operator session or registration. The
original 12 h and early-ACM owners stay consumed. The following design
supersedes the initial VM's HTTP exchange and its storage estimate for
these images. No change to the live runner or target selection.

[Board overlay](../../workspace/public/src/platform/load72_h0/images.py) ·
[phone worker](../../workspace/public/src/platform/load72_h0/study.inc) ·
[lab PC](../../workspace/public/src/platform/load72_h0/lab_pc.py) ·
[BOOT packager](../../workspace/public/src/platform/load72_h0/package_study.py)

The local inputs are verified copies of early-FSA `board02`, the
`qualification/rt02` public VM, and the matching retained Image, DTB and
delivery. The board keeps the privately provisioned station, TLS relay,
panel r4, read-only meter interface, watchdog and automatic Download
guardian. The ordered archive changes PID 1, the per-study binding and
one L1 outbound rule. Only the 72 h build also replaces the read-only
meter module. Each PC delivery carries its own local absolute paths.
The host client key stays outside the guest.

**Station and workload.** Preserve early ACM, the signed same-boot mux
decision, WLAN bootstrap, one BV2ALLOW, NCM, pinned TLS, 27 signed station
stages, LAN witness, single A permit and panel/policy evidence. The workload
has no watchdog descriptor. The observer creates it before opening that
descriptor. No payload flows before promotion. The only new connection
is from the phone on wlan0 to the pinned PC, TCP 18080, bound to the
interface with routing disabled. Preserve the existing health, DHCP,
time and return paths. No new inbound port on the phone. Derive an
auxiliary key from the station key, signed route boot and nonce, and
the study binding. Keep study frames and counters outside BV21.

The **load** image runs one connection with mutual HMAC confirmation
and length-fixed 1 MiB transfers. The phone selects the direction. TX
requires a full comparison on the PC before acknowledgment. RX requires
a full comparison on the phone. Six 300 s slots begin with a 3 s offset
from promotion. Each works for 295 s, leaving 5 s between offers for the
outstanding block and summary. The last cutoff is service second 1,798.
Require six authenticated `LD72` summaries, matching PC counts and the
earlier 5 Mb/s floor. The coordinator checks worker progress, the 5 s
transfer deadline and the tighter 65 °C zone and 42 °C battery limits
on its normal ≤200 ms target tick. The worker also checks shared health
between blocks. Keep the original sensor-age stops. Missing work cannot
disarm the watchdog. Armed stop keeps the descriptor and signals the
independent return path. A blocked transfer cannot delay that decision.

The **baseline** image issues no bulk offer or CPU work. The coordinator
hands the 73 selected rows to a separate process with a nonblocking local
send. Each triggers one bounded slabinfo snapshot and a short PC connection
carrying the authenticated `SL72` record. Verify sequence, BOOTTIME and
aggregate slab against the corresponding BV21 row. No retry, feed credit
or delay to recovery. Incomplete auxiliary evidence precludes complete
cache attribution even if the service observation succeeds.

### Duration and evidence limits

| Limit | Load | Baseline |
|---|---:|---:|
| Service seconds | 1,800 | 259,200 |
| BV21 rows / WLAN slots / scheduled pulls | 61 / 31 / 7 | 8,641 / 4,321 / 865 |
| Maximum watchdog step count | 420 | 51,900 |
| Feed and wire cutoff, boot s | 1,949 | 259,349 |
| Owner cutoff / long alarm / outer return, boot s | 1,960 / 2,020 / 2,025 | 259,360 / 259,420 / 259,425 |
| Delivery `return_seconds` | 3,400 | 260,800 |
| Auxiliary raw maximum | 960 bytes | 9,575,264 bytes |

Keep the original 820 s early alarm and 60–<105 s promotion. The 30 m
build consumes 61 reads from the retained module. The 72 h module was
cross-compiled against the matching ACM configuration and symbols with
8,641 acquisitions through boot second 259,350, preserving the 25–35 s
interval and read-only semantics. The 32-bit millisecond fields fit.

The lean observer separates the 240 s startup bound from service through
the return deadline less 105 s. The later lean revision reserves 1,487 s
above the study duration. Both deliveries include 1,600 s. Lean checks
the shutdown MAC and route, duration +60 to <duration +149 s of BOOTTIME,
positive kick count ≤duration/5 + 60, no kick regression and a final
row less than 20 s before shutdown. Lean pins and reopens the station
trace at **32 MiB** and calls the duration-aware replay directly.
The older standalone classifier CLI's 4 MiB and 12 h limits remain
unchanged. Plan for the earlier 1 GiB total PC allowance, but only a
station trace within the lean limit is admissible. The hourly raw
records use a separate file. No traffic bodies are logged.

### What the first handset run would show

**Prospective.** Use the 30-minute image first if this work is adopted.
The PC needs the [lean study hook](../../workspace/public/src/platform/load72_h0/lean_study.patch)
and its two Python modules `lab_pc.py` and `load72.py`. The hook is a
separate patch for the inactive lean branch. It wraps only the two new
studies, opens the listener on the measured interface before A and uses
the signed station source and route. It cannot answer a route permit,
select a phase, retry a failed transfer, disarm the watchdog or delay
return waiting for a study report. Stock lean checks the delivery but
does not start this listener. Without a PC peer, expect early armed return
on the load build and missing cache diagnostics on the baseline.

* **Startup.** Look for optional ACM diagnostics, then the authenticated
  same-boot mux receipt, station stages and WLAN witness. Failure before
  promotion yields no load result. ACM text can be incomplete. The signed
  panel sequence records four starts and completions. Actual OLED darkness
  remains a physical observation.
* **Work.** During normal service the PC receives 31 scheduled WLAN pairs
  and seven scheduled USB pulls containing 61 distinct BV21 rows. The rows
  cover hottest zone, battery, current, charger, link, RSSI, lease, memory
  and watchdog progress. The separate private `station/study.raw` contains
  six 160-byte authenticated phase summaries on completion. The PC writes
  `station/study.json` with whole bodies, goodput, completion gaps, worker
  runtimes and sampled temperatures. CPU-only phases have no bulk traffic.
  A short or incomplete prefix proves only completed phases. A sudden stop
  between health rows may leave its exact cause unknown.
* **End.** A full health trace plus the verified same-boot shutdown note
  supports lean's `HEALTHY_30M`. Look independently for the six workload
  results. The handset should request Download. Only the existing return
  owner can restore original BOOT and verify Android. Missing shutdown,
  expired scope or service loss cannot establish a clean service finish.
  A separate `ANDROID_CLOSED_HEALTHY` would establish restoration. Neither
  an ACM log nor a VM shutdown proves physical return.
* **Later baseline.** Expect `HEALTHY_72H` only with complete service and
  shutdown evidence. Independently require the 73 matching cache records
  for hourly attribution. A 30-minute result cannot qualify a different
  image for unattended use.

The station exchange authenticates its session. Retaining the original
outer BOOT signature and footer does not authenticate a changed payload.

### Private artifacts and offline verification

**Measured.** Both independent packs per image were byte-identical.
Each AP is 40,867,881 bytes, with the single regular member
`boot.img.lz4` expanding to the checked 100,663,296-byte BOOT. Paths
below are relative to this worktree's `workspace/private/outputs/bv2-load72/`.

| File | SHA-256 |
|---|---|
| `delivery-load/AP.tar.md5` | `14f3d7724feab0429c2a91378c929a7253c225ad7b8f4787e54f0a959826865b` |
| `delivery-load/boot.img` | `955207d7b9a9255a9e1da8baddb5b92fbfeb9b3838e86189e5732621dbeafc61` |
| `delivery-load/delivery.json` | `5c9e0d2273cd4f615348bc80f6cd11bb1bc47945e6078ecf99d07a6b180c0391` |
| `delivery-slab/AP.tar.md5` | `e5185d7ece2665717e3de8a8d7c0968076be641e34600ddf32f635d5294c3cb2` |
| `delivery-slab/boot.img` | `d0982f517245a9ac3adeade4fedc886e8e757831348f67af835ef81af1424fa3` |
| `delivery-slab/delivery.json` | `ff39ce7eb0696dfc603dd5f05dedf5ba8eb39d5a8b67bd49febec129024a166d` |

Both used early-ACM kernel
`ac4f605ad97d25cfc7c8358c77dd1e7c53ef184aae87f91b3e9267d138db4591`.
Each loader passed 20 ARM64 instruction cases and 1,051 aligned-copy
checks in the retained qualification. QEMU verified EL1 and EL2 entry
and EL3 refusal for each. The final embedded 109-member layout matched
its public-credential VM counterpart. Private provisioning never ran
in QEMU. The board and VM differ in their modeled hardware and identities.

[Delivery checks](../../workspace/public/src/platform/load72_h0/check_delivery.py)
used original private copies from `s22-lean` at `25586f5973` and
`0f427a1134`. Both APs passed each copy's pinned deterministic-member
and decompressed BOOT check and Station constructor through actual
certificate and LAN identity validation. For each, wrong AP, wrong BOOT
and insufficient return time were refused. The check deliberately raises
at the first LAN measurement. No session, authorization, preflight,
physical observer or recovery call was made. The optional peer patch
applied separately without fuzz to a disposable copy of the latter
owner. Its hook ran with a synthetic six-phase PC stream. A subsequent
interruption test confirmed that the hook shuts down an already accepted
connection as well as the listener. The unmodified lean constructor checks do not test the network hook.

### Integrated VM measurements

[Locked namespace harness](../../workspace/public/src/platform/load72_h0/run_vm.sh) ·
[observer](../../workspace/public/src/platform/load72_h0/station_vm_run.py) ·
[model clock](../../workspace/public/src/platform/load72_h0/accelerated.py)

**Real time, `real03/`.** The signed 27-stage station exchange and panel
fixture completed. From the A response to the last scheduled probe took
1,805.124 s. All 61 acquisitions, 31 HTTP responses, 31 SSH banners and
seven USB pulls succeeded, with zero transient misses. Replay reproduced
the 47,331-byte trace and seven tails totaling 120,679 bytes. The final
row recorded 359 kicks. The authenticated shutdown reported 362 at
boot 1,868.721 s after verified disable. The VM guardian recorded
`active=1 armed=0` and powered off.

| Phase | Complete MiB | Mb/s | Worst completed block gap ms | CPU time per worker s |
|---|---:|---:|---:|---|
| TX | 18,094 | 514.52 | 60 | — |
| RX | 33,234 | 945.04 | 36 | — |
| One worker | 0 | — | — | 288.052 |
| Two workers | 0 | — | — | 281.061 / 280.548 |
| TX + two workers | 11,114 | 316.04 | 108 | 141.820 / 142.562 |
| RX + two workers | 26,144 | 743.43 | 39 | 189.040 / 190.069 |

Maximum observed worker progress gap was 328 ms. The simulated zone
maximum and battery were 38.016 and 31.0 °C. The 960-byte study trace
contains all six authenticated results. Rates measure the isolated
virtio/SLIRP path and host contention. No physical rate, thermal headroom
or handset recovery is implied.

An initial VM host marker type mismatch timed out before A. The second
boot stopped on a failed payload write and recorded armed return at
64.039 s. A timeout-mode Python socket could return only the first TCP
segment. The PC now assembles the full expected length under a deadline.
A segmented-stream test reproduces that requirement. The same guest
then completed the full window. The previous short fault boots remain
separate. Host tests on the compiled board source's exact health and
worker predicates covered the two thermal boundaries, stale gauge and
zone, progress loss, missed transfer deadline, incomplete completion
and worker exit. No fault was induced on a handset.

**Accelerated baseline, `model01/`.** The signed station advanced through
259,200 logical seconds in 918.098 wall seconds including setup and return.
All 8,641 distinct BV21 rows passed replay. The ring wrapped 270 times.
All 4,321 HTTP checks succeeded. The model received **831 SSH banners and
3,490 temporary SSH refusals**. Every missed banner was a 26-byte explicit
refusal. All 865 USB pulls succeeded, with no WLAN fallback, HTTP miss,
reset or USB miss. Per the existing station rule, verified HTTP covers a
banner miss. Continuous SSH availability remains unproved. Rapid connection
churn is a plausible explanation. No sshd policy was relaxed.

The last row recorded 51,840 kicks at boot 259,260.041 s. Shutdown
authenticated 51,842 at 259,268.828 s. The simulated guardian recorded
`active=1 armed=0` and 8,641 rows. The **6,496,065-byte** wall trace
reopened under the copied lean owner's 32 MiB bound. Replaying original
raw prefixes through BV21 retention produced 865 matching tails totaling
21,001,926 bytes, largest 24,463 bytes. The previous 2 MiB whole-trace
pin would have failed. Both integrated trials used one startup request.

All 73 slab frames matched BV21 sequence, aggregate slab and boot time.
The 1,284,070-byte stream had 161 caches per frame. Reads took
0.958–4.807 ms, median 1.584 ms. VM slab at logical hours 0, 24, 48
and 72 was 11,652, 13,236, 13,324 and 13,360 KiB. The +1,708 KiB
aggregate included +1,568 KiB nominal cache change and +140 KiB residual.
The largest nominal changes were nf_conntrack +488 and tw_sock_TCP +164
KiB. These are **model observations**. TCP timers run on the emulator's
wall clock, connection arrivals are compressed and the diagnostic socket
itself adds work. This cannot attribute either historical handset curve.

**Clock and proof boundaries.** Only the VM substitutes a clock after
promotion. It advances through coordinator polls and pauses at each
scheduled PC slot for actual authenticated contact, with a separate wall
timeout. Gauge, thermal, association and hourly lease renewal inputs
are simulated. All host transactions and their wall timestamps remain
in the trace. Replay projects the slot origins onto logical time and
keeps measured transaction latencies. The lean station copy's virtual
shutdown branch is fixed to 12 h and 8,700 kicks. The model adapter uses
the same function with its duration-specific window branch for the two
numeric limits, retaining virtual identity, source, route and MAC checks.
The real-time VM used the original virtual branch. The shared classifier
returns no standalone verdict at these durations. These are H0 schedule,
wire and return checks. No physical lean verdict was issued.

### Recheck and decision

The private build root also holds `inputs/`, copied early-ACM renders
and metadata, `kbuild/` with the ACM source and module build inputs,
`canary/` with the retained loader source and patch, `tools/` and two
private lean source copies. All VM invocations used the shared lock
with a 3,600 s wait, one VM at a time. To recheck the existing files
offline from this worktree:

```sh
L=workspace/public/src/platform/load72_h0
python3 -B -m unittest tests/test_s22plus_load72_h0.py tests/test_s22plus_load72_station.py tests/test_s22plus_base_v2_integration.py
python3 -B "$L/check_delivery.py" lean-0f427a1134 load
python3 -B "$L/check_delivery.py" lean-0f427a1134 slab
```

The 16 focused tests, Python compilation, shell syntax, report links and
diff checks passed. The integrated VM used the PC transfer and frame
logic directly. The later host guard and interruption wiring were tested
separately on synthetic streams, without repeating either guest run. For a new H0 build, `images.py meter` builds the
extended module once. `images.py MODE NAME` and its `--vm` variant
render separate board and virtual archives. The retained names are
`board-load`, `vm-load`, `board-slab` and `vm-slab`. The locked
harness takes the virtual archive directory name and a fresh output
name. Packaging uses `package_study.py loader MODE`, `run_vm.sh entry MODE`,
then the pack and deliver stages. Keep existing outputs intact.

**Operator decision.** Review the two inactive profiles, tighter load
limits and PC hook together before considering a first attended load
trial. Separately decide whether to pursue the 72 h baseline and its
attendance conditions. The current contract and all prior permits remain
unchanged. Hardware thermal response, actual radio load, physical automatic
return, sustained SSH and 72 h behavior are unknown.
