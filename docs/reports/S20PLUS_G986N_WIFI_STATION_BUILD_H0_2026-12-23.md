# Galaxy S20+ SM-G986N Wi-Fi station · Linux 7.2.11 · 23 December 2026

**PASS_GO for the offline build.** A virtual USB SSH login drove the real brcmfmac driver through attach, one passive scan with one BSS and a verified PCI stop. Physical station operation remains untested. This is a first DMA trial and releases memory reservations. Any future phone run must be attended and separately authorized.

Use **`return_seconds = 660`**. With the service configured, PID 1 requests Download at **552 seconds of guest uptime**. The operator's [run 10](S20PLUS_LEAN_RUNS_2026-12-23.md) established BCM4375 identity on Gen1 ×1 with the previous image. It did not test this AP, DMA, firmware or RF.

## Deliverables

The private directory is `workspace/private/analysis/s20plus-y2q-7-station-20261223/`. Keep `packaged/pair.json`, `keys/` and `link.env` together. Treat the AP, BOOT and ramdisks as secrets. The resident home profile was usable. The builder took only the network and PSK fields and restricted the RAM copy to root, mode 0600, WPA2-PSK and CCMP.

| File in packaged/ | Bytes | SHA-256 |
|---|---:|---|
| AP.tar.md5 | 26,531,881 | `16744f378913adf48b853164b8fe71f3c7f22f0164aa52041f0f7647450249ec` |
| boot.img | 67,108,864 | `20593f21e30a75df3357a89edfa402ef7a94c7b1eeeb63efaf9a4bcb54c5925b` |

Measured one regular boot.img.lz4, correct trailer, stock outer DT, 32,677,888 bytes before AVB and two identical 10,863,262-byte compressed initramfs copies. The 82 entries include the pinned IYC2 B1 station, CS01 SEMCO calibration, CLM and private server key. The client private key stayed on the PC. The run-10 rollback record matches exactly. Run 4 used another worktree path to the same verified rollback bytes.

## Commands inside the USB SSH session

Use the unprivileged `lab` shell. The existing host connect.sh selects the run-6 directory. A future connection must select this directory's pair, keys and link.env together. The lean observer needs no change. No live helper, runner, grant or contract was edited.

Run each requested stage separately. Wait for its reply. Off is available after attach, scan or join. Never replay a lost response. The cutoffs below are guest uptime, measured from boot.

| Exact command | Latest start | Meaning of success |
|---|---:|---|
| `wifi temp` | While logged in | Count and range of valid SoC readings in millidegrees Celsius. Zero sensors means unavailable. Repeatable. |
| `wifi attach` | Before 396 s | Late WLAN switch, QMP, RC0, enumeration, DMA checks, firmware, control reply, country, wiphy, managed wlan0 and interface up. |
| `cat /run/wifi.log` | After a stage | Read the latest filtered driver counters. This is a RAM snapshot. |
| `wifi scan` | Before 429 s | One passive trigger under KR, v2 escan success and cache dump. Only count, band totals and signal range leave RAM. Zero is a completed empty scan. |
| `wifi join` | Before 409 s | Requires a nonempty scan. Supplicant completed WPA2-PSK, DHCP assigned wlan0, and one wlan0-bound echo got a reply from the directly routed gateway. Allow for supplicant discovery scans. |
| `wifi off` | Before 495 s | Supplicant stopped if started, interface down, IRQ and workers drained, mastering clear, no pending PCI transactions, PERST asserted and power sequence closed. |

A zero exit with `ok` is the stage result. Only attach → scan → join advances. A failure closes forward progress. If a command returned a stage error and off has not been attempted, request off once. A timeout or uncertain response calls for observation only. Do not manually unbind, reload, cycle power or retry.

| Failure | Interpretation |
|---|---|
| `rejected` | Out of order, duplicate, late or closed. No new stage admitted. |
| 10–17 | 10 KR request, 11 host trigger, 12 status read, 13 incomplete or negative driver setup, 14 KR check, 15 managed interface, 16 interface up, 17 transport after up. |
| 20–24 | 20 readiness or country, 21 trigger, 22 completion or transport, 23 dump, 24 summary. A missing final event leaves the scan unconfirmed. |
| 30–35 | 30 readiness or country, 31 no BSS, 32 control directory, 33 supplicant, 34 transport, 35 no verified WPA2 completion. Code 35 alone cannot diagnose the passphrase. |
| 36–39 | 36 DHCP client, 37 no eligible gateway, 38 echo or source check, 39 final transport. No default route or DNS change. |
| 41–44 | 41–42 supplicant termination, 43 interface down, 44 kernel refused or failed stop. Power-off is unconfirmed. |
| 124–126 or silence | Worker deadline, worker failure or exec failure. SSH loss, a missing reply or a short witness proves no radio outcome. Leave the independent return in control. |

The root broker accepts four fixed verbs from UID 1000. Its worker limits are 44, 24, 80 and 14 seconds. The lab account retains the 32 MiB sticky tmpfs at `/tmp`. Raw scans, supplicant output and the bounded 128 KiB kernel snapshot stay private in guest RAM. Lab access to unfiltered kmsg and dmesg was removed for network privacy.

The original ACM prefix, slot latch, mux and PID 1 timer remain. The first line freezes on failure, off or about 505 s and repeats until 540 s. Its retained `Y2Q_RC0` suffix carries the station state. An earlier frozen failure can precede a later off. A matching prefix proves witness delivery only.

## What changed

The [station recipe and twelve topic patches](../../workspace/public/src/mainline/s20plus_y2q_h0/wifi/station/) build on [RC0 SSH](S20PLUS_G986N_RC0_SSH_BUILD_H0_2026-12-23.md). Both variant configs are pinned. Clean zero-fuzz replay matched both kernel source variants, the board and the composer. The old pins remain intact.

* The switch and QMP bind only on attach. The normal DesignWare host enumerates the enabled port and endpoint. The controller owns PERST and WLAN. It programs SID before releasing reset. The endpoint has no GPIO150 IRQ. Legacy INTA must resolve to SPI 149. The unused MSI receiver stays off.
* The driver checks B1 identity, the single requester, Gen1 ×1, PARF table readback, translation enabled, a single expected SMMU stream, strict DMA domain and 32-bit coherent translation before endpoint mastering. Unmatched-stream bypass policy elsewhere remains unchanged. The model substitutes generic PCI and guest DMA for Qualcomm hardware.
* No new voltage, clock, charger, display or storage setting. The [rail and clock comparison](S20PLUS_G986N_RC0_ID_BUILD_H0_2026-12-23.md#rails-and-clocks) still applies. PHY AUX is separate in Linux. Run 10 exercised that path briefly. Exact stock gate and CX equivalence remain unknown. TSENS reads TM ready and valid status only, following [diagnostics](../../workspace/public/src/mainline/s20plus_y2q_h0/diagnostics/readers.c).
* KR requires the pinned CLM, clmver, KR revision 0 readback and cfg80211 KR. The retained regulatory database signature verified offline against a shipped kernel certificate. The RAM kernel uses the pinned copy without runtime signature verification. No calibration or TX-power override. A random local unicast address is set and read back. No block stack or EFS access.
* Off masks INTx, drains network, firmware-event and flow workers, clears and reads back bus mastering and checks transactions pending before disconnect and reset. Then PHY, RC clocks, WLAN, sleep pins and runtime PM unwind. GPIO regulator status is software state. Voltage and electrical isolation are unmeasured.
* On uncertainty, published buffers stay mapped. After a station request, only PID 1's verified Download reason and matching restart request take the direct machine restart path. This avoids device shutdown waiting on the worker or disabling SMMU translation before reset. See [reset reasoning](S20PLUS_G986N_UFS_READ_ROUTE_H0_2026-12-23.md). An early kernel hang, a failed PON write, SoC reset failure or DMA continuing across reset remains outside this proof.

## The missing RAM

Measured 10,619,680 minus 10,160,588 KiB, a 459,092 KiB difference. The eleven run-10 allocations total 458,752 KiB. That explains **448 MiB**, leaving 340 KiB unattributed.

Both configs disable CMA. In kernel/dma/coherent.c, rmem_dma_setup rejects reusable requests with `-EINVAL` on 6.18 and `-ENODEV` on 7.2.11. In drivers/of/of_reserved_mem.c, fdt_init_reserved_mem_node frees the first error but retains the second as an unclaimed reservation. The 6.18 exception was `-ENOENT`.

The [composer change](../../workspace/public/src/mainline/s20plus_y2q_h0/wifi/station/pools.patch) omits only matching size-only, reusable shared pools. They have no consumer phandles in this RAM board. All six comparisons preserved every fixed and no-map entry and the mailbox. No general reserved-memory rule changed.

| Omitted requests | MiB |
|---|---:|
| ADSP, SDSP, CDSP | 12 + 8 + 4 |
| Dump, SP, user contiguous | 40 + 16 + 16 |
| QSEECom, trusted applications | 28 + 48 |
| Secure display, CNSS WLAN, default CMA | 216 + 28 + 32 |

Expected recovery is about 448 MiB before additional kernel and runtime costs. Measure the new MemTotal on the phone. Revisit the list before adding consumers.

## Offline evidence

* All **384** slot and board pairs returned from unflatten with matching per-board output. Ten other positives and 23 deliberate rejections passed. Image size was 7,084,040 bytes with 7,536,640 bytes of runtime extent. The package audit checked both keys, BOOT, member, maps, binding, RAM contents and rollback.
* Two seven-session OpenSSH tests used guest NCM and private Unix sockets. The combined VM used the packaged archive plus a guest peer overlay. SSH triggered PCI attach, one passive v2 scan with one synthetic 5 GHz BSS at −51 dBm, then a clean stop. Five first lines of 138–156 bytes passed the existing observer. Truncated and crossed samples failed.
* The [adapted endpoint](../../workspace/public/src/mainline/s20plus_y2q_h0/wifi/station/endpoint.py) checked delivered bytes, 9,812-byte frame, 128-byte seed and footer, doorbell, rings and 21 CLM acknowledgements. The driver saw shared v7, raw RX 511, offset 0, stride 4, flags 10040007 hex, flags2 zero, flow/submission/completion 40/43/5, host cap 00801407 hex, 511/8/8 posts, WLC 12.1, D11 type 2 and scan major 2. These are model inputs and results. Physical firmware execution remains unknown.
* All 13 endpoint cases passed. A late checksum recovered. Corruption on control, TX or RX stopped before consuming the bad slot. Lost interrupt, zero reply buffers and firmware timeout held. Diagnostic records exercised TX and RX validation. No successful data exchange was simulated. The clean no-match supplicant case passed 253 control completions and then stopped. Lost join control refused off. A synthetic lease exercised the real hook and rejected the wrong interface.
* Nine accelerated guests each wrote the reason once and restarted. Routed, already USB, failed attach, late trigger and a permanently blocked worker returned at 552 s. Wet returned at 546, no UDC at 360, stuck mux at 354 and no enumeration at 474. The direct reset needed a model-only console flush after the timed write to preserve its last log line.
* Independent review confirmed the reset, allocation retention, worker drain, MSI and supplicant-control fixes. The private directory retains final-audit.json, final.sha256, source snapshots, maps, configs, logs/results-final.json and logs/placement-evidence.tar.zst. No physical device was accessed.

## Useful later

* Compare `cat /run/wifi.log` with the [IYC2 predictions](S20PLUS_G986N_WIFI_ROUTE_H0_2026-12-23.md). Real shared flags, epochs, interrupts and channel availability remain unmeasured.
* A positive WPA2 handshake, live DHCP lease, gateway reply, physical shutdown, SoC temperatures and healthy Download return still need attended evidence.

## Traps seen elsewhere

The [S22+ completion study](S22PLUS_WIFI_COMPLETION_RECHECK_H0_2026-12-17.md) motivated torn-slot and interrupt tests. Its timing workaround and window switching were left out. Waiting in a combined iw scan command timed out despite two delivered events. Separate trigger, driver completion and dump passed. Only the explicit scan is one-shot. Supplicant discovery can scan again during join.

## Station 2 after run 12 · 23 December

**PASS_GO for H0.** Use `workspace/private/analysis/s20plus-y2q-7-station2-20261223/` with its own `packaged/pair.json`, `keys/` and `link.env`. Keep **return_seconds = 660** and the 552 s configured return. This section supersedes the first build's length, revision, retry and command rules. No device action is authorized.

| Private package | Bytes | SHA-256 |
|---|---:|---|
| AP.tar.md5 | 26,531,881 | `8c519b4d1394a241813f6b92a77d2ecbf0ad336f18f200537353724998d434d2` |
| boot.img | 67,108,864 | `09c5ae5fc7edb9681faa718eab1c7ad177536a54333f25b5d8a81bde1e51e7ee` |

[Run 12](S20PLUS_LEAN_RUNS_2026-12-23.md) measured 10,618,776 KiB MemTotal, successful firmware start, XOR and INTx. The 20-byte record was the first **SET** completion. The phone's GET length is unknown. Giving the previous kernel a valid 20-byte GET reproduced exactly two interrupts, no local confirmation and −13. The old `brcmf_fil_iovar_data_get` rejected 20 as −EPROTO before copying. `brcmf_c_preinit_dcmds` mapped that error or any unequal length to −EACCES. This is the leading explanation. A genuine readback mismatch remains possible.

IYC2 DHD 101.16, `include/bcmmsgbuf.h` lines 380 and 746 and `dhd_msgbuf.c` lines 8445–8497, 6434–6463 and 8025–8028 distinguish output capacity from completion length. DHD submits the caller's length, reads little-endian resp_len, caps the copy and starts at byte zero. The IOVAR name contributes 14 bytes to capacity, never to the reply offset. [Patch 13](../../workspace/public/src/mainline/s20plus_y2q_h0/wifi/station/patches/13-ioctl-capacity.patch) rejects overflow, clears short GET tails and checks typed coverage and contents. The model now returns full IOVAR capacities by default.

| Measured word | Local DHD interpretation |
|---|---|
| `30040007` | v7, XOR, HOSTRDY and no out-of-band device wake. No sequence mode, DMA indices or IDMA. Four-byte indices in device memory. |
| `40801001` | Extended trap data, enhanced debug lane, trap address support and D2H D11 TX status. The host does not request the debug buffers or ring. D11 status needs the separate H2D opt-in. |
| `00801407` | Host v7, HOSTRDY, no out-of-band wake and no trap on unsupported requests. No timestamp negotiation or new ring layout inferred. |

Checked against `include/bcmpcie.h` lines 54–171 and 414–440, `dhd_msgbuf.c` lines 3313–3414 and `dhd_pcie.c` lines 10840–10867 and 12141–12152. The model exercised these words. Optional diagnostics and TX status were not exercised physically.

Use the original commands above. Read `cat /run/wifi.log` after each step. Firmware failures report step, errno, returned length and a public scalar word. Address, opaque and absent values are masked. Shell errors retain the stage codes above. Version strings, unexpected scan or WLC versions, KR revision, tuning and provisional event masks can warn. Missing scan version selects v2. Driver activation, safe decoding, DMA integrity, matching random local address, pinned CLM and actual KR remain required.

* After `attach failed code=13`, use `wifi off` even without wlan0. Only **`off ok code=0 retry=1`** permits one further manual `wifi attach` before 396 s. Ordinary off closes the boot. Code 44, silence or a lost reply never permits retry. The witness waits through an eligible failure or first retryable off.
* Only a completed preinit rejection with intact transport qualifies. Off drains IRQ and work while retaining the unregistered interface, verifies mastering clear and transactions drained, asserts PERST and checks WLAN enable low. Restart waits 250 ms, rechecks both pins, trains again, verifies PCI identity, saved command, BARs, SID and domain, then retires old buffers and probes anew. Incomplete setup or transport faults retain mappings for timed reset. GPIO state cannot prove voltage decay.
* After successful join, `wifi speed` once before 365 s requests 100 gateway echoes on wlan0. It reports loss, minimum/mean/maximum RTT when available and the current TX rate or unknown. Codes 50–55 cover readiness, link query, incomplete statistics, transport and missing output. This measures latency and link rate.
* After join, `wifi ssh` once before 465 s arms one WLAN connection on port 2222 until 490 s. Codes 61–63 mean missing binding, socket or listener failure. USB remains separate. The private `pc-source` file selects the retained home LAN plan's PC field at packaging. Its current assignment is unverified. The source filter and accept check both require that PC. The same key-only lab account applies. Idle limit is 60 s. Finish the session before `wifi off`.
* From the PC in the new private directory, with private shell variables for the bound PC and DHCP lease, use `ssh -F /dev/null -b "$PC" -p 2222 -o IdentityAgent=none -o IdentitiesOnly=yes -o StrictHostKeyChecking=yes -o HostKeyAlias=y2q-ram -o UpdateHostKeys=no -o UserKnownHostsFile=keys/known_hosts -o GlobalKnownHostsFile=/dev/null -i keys/client "lab@$WLAN"`. Keep network details private.

All 22 endpoint cases passed, including the old-kernel control, 6/20-byte readbacks, short and oversized replies, bad local and KR values, optional warnings, one successful retry, exhausted retry and failed off. Virtual PCI reset substitutes for physical power cycling. Guest loopback tested allowed and denied sources, the Dropbear banner, duplicate rejection and synthetic ping arithmetic. Both USB SSH fixtures, nine timers, five observer records, all 384 placements, ten extra positives and 23 rejections passed. The 83-entry archive, two 10,865,652-byte ramdisks, 32,681,984 pre-AVB bytes and rollback passed audit. Independent review confirmed the IRQ lifetime and saved PCI command fixes. Physical retry, association, live latency, WLAN authentication and throughput remain untested.
