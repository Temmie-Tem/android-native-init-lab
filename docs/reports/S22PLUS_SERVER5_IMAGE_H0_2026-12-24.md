# S22+ FYG8 server5 · 24 December 2026

**H0 GO for a six-hour trial after merge and binding.** No phone access, live import, push or grant change. Recovery still needs the PC. Keep it awake with the physical USB link intact. An early stop returns to Download and the PC restores the original BOOT.

**Sleeping counts as unattended from launch.** Start while awake. For a different AP only a mixed grant can qualify. Omit present=True. The operator must list a qualifying attended result in hands_off, confirm no intervention, and approve a task with a nonblank unattended explanation. The import alone cannot grant that authority. An attended-only session requires an awake operator throughout. See the [lean contract](../operations/S22PLUS_LEAN_CONTRACT.md#session).

Runs 22 and 23 have attended transfer, timed Download confirmation, verified original restoration and Android closure in the same scope. Only the operator can confirm hands-off operation. The same guardian keeps the watchdog armed until restart. The restore path still writes only the original BOOT and requires the same final health checks. The longer timers and earlier battery return were independently reviewed. Kernel, DT, released memory, panel, charging and storage policy are unchanged. Check the exact current grant limits, exclusions and pending stops before departure. Allow at least 24,225 seconds of remaining grant at departure plus setup margin.

No permanent filesystem or network route is added. The private delivery is `workspace/private/outputs/server5/`. Use a minimum starting charge of 60% for this first longer trial. This recommendation leaves 25 percentage points before the guest floor. It does not guarantee six hours.

## Image and time

| Item | Result |
|---|---|
| AP SHA-256 | `ffa18399a78e7b3f616f0531d4b9688cb8f75cdc778d131aff48470d5836319d` |
| BOOT SHA-256 | `3593188ea7794e3989bfabfecae61b12f6431d09ba8482ad517b44b96201ab5b` |
| Delivery SHA-256 | `c568b86eada00a5b3ab98059365926d9f1f164aacc58785d9da491f49862f53c` |
| Zstd SHA-256 | `82b13c5fa128722695591767b4ec7379722a186db0c24816e12c335676c3dfd8` |
| Image / DTB | Same as [server4](S22PLUS_SERVER4_IMAGE_H0_2026-12-23.md), including automatic votes, expiry, cooling, NCM timer and Wi-Fi packet ID fix |
| Compressed RAM archive | 21,706,652 → 22,104,160 bytes. Limit 24,031,232 leaves 1,927,072 bytes. BOOT stays 96 MiB. |

`server5.py prepare --hours 6` fixes the duration before compilation. It supports whole hours from 1 to 12. The [72 h build](../../workspace/public/src/platform/load72_h0/images.py) provides the alarm offsets. The [W12 results](S22PLUS_W12_LIFECYCLE_2026-12-13.md) and [contact-expiry failures](S22PLUS_V2_SOAK12H_CONTACT_EXPIRY_2026-12-17.md) are the reasons to keep the active descriptor and check receipt and completion time.

| Limit | Six-hour build |
|---|---|
| Startup | Original 820 s alarm, permit, panel and promotion checks. Service starts before uptime 105 s. |
| Service | 21,600 s after promotion, original 20 s finish margin. Absolute coordinator and radio cutoff 21,749 s. Owner window 21,760 s. |
| Guardian | Late alarm 21,820 s, final reset bound 21,825 s. Independent CPU, gauge and probe freshness stay at 2 s, 35 s and 5 s. |
| Watchdog | 32 s hardware timeout. Feed every 5 s, gap strictly below 15 s, fewer than 4,380 steps before each feed. Retain through restart. |
| Gauge | Read-only 721 acquisitions, every 30 s. Last-sample bound 21,750 s. The old kernel module had a separate finite budget. |
| Wire | BV21, 32-row window, 721 rows, 73 scheduled USB pulls including both ends, 361 minute slots. 32-bit milliseconds, 32-bit counters. |
| Identity | Fresh binding, TLS pair and station key. Certificates last 30 days from build. Check validity before starting. SSH host identity persists. |
| PC | Study `BV2-SERVER5-6H`, return budget 23,200 s. The station trace cap is 32 MiB. |

For 24 hours raise the builder ceiling, extend the VM verifier's 12-hour bounds, the 8,700-kick check and the client range, and bind a separate 86,400 s study. Use 2,881 samples, 1,441 minute records or guaranteed intermediate collection, 48 exports and 88,000 s return. Check the RAM budget, log retention, DHCP and thermal trend under sustained load first. No charger setting is implied.

## Six-hour proof

Runner commit `210ec25635268db56c9c823347cfb1a4dd907ad3` passed independent review. Only BV21 study `BV2-SERVER5-6H` with integer duration 21,600 activates this behavior. The [slot policy](../../workspace/public/src/platform/soak12h/probe.py) and [replay](../../workspace/public/src/platform/soak12h/classify.py) keep the original H/S probes. A WLAN miss can require an extra regular authenticated U. Never substitute diagnostic ! or W. After startup a missing or changed WLAN interface index counts as radio loss. USB checks remain independent. The original wired interface, boot, cursor, sequence, age and MAC checks still apply.

| Result | Required evidence |
|---|---|
| HEALTHY_6H, degraded=false | One authenticated STA1 boot. The pinned trace replays all 361 slots, all 721 ordered gauge rows through second 21,600, and required USB pulls. No WLAN degradation, reset, battery floor, missing kick, overrun or thermal stop. Verify the signed 116-byte BV2ARMED receipt, last feed, kick count and chronology. |
| DEGRADED_6H, degraded=true | Complete service and the same finish proof with radio losses recorded. This is not a clean six hours. |
| NO_PROOF_6H or early negative result | The final receipt still travels over WLAN. If missing, the last USB pull cannot prove completion. A battery exit, lost USB, reset, interrupted observation or failed health must never count as success. |

The armed receipt alone is provisional. Check result.json for the duration, degraded flag, armed_finish and ANDROID_CLOSED_HEALTHY. The original restore intent must show a fresh direct Download generation after the receipt, strictly before the earliest of receipt +12 s, final U +15 s and window end. Both successful results require verified original BOOT and changed healthy Android boot.

**Interruption.** A live observer exception goes directly to the reserved restore. After PC or runner death use the existing recover() only with the original pending owner and intact saved evidence. The test simulated owner death at second 10,800, reset the modeled host clock, removed task and station inputs and made grant reads fail. Recovery reacquired the locks, required the same lane, a new Download generation and the pinned original, restored once and verified health. A second recovery was refused. It does not resume observation or certify the missed hours. Recovery of an away run does not clear its stop.

## Battery and retention

**Confirmed from retained phone rows.** Each six-hour half below includes its boundary sample. Each current is a mean of 30 s samples. The two earlier [12-hour traces](S22PLUS_LOAD_AND_72H_PREP_H0_2026-12-23.md) were light workloads. Positive current is into the cell.

| Run | SOC | Mean cell mA | Minimum mV |
|---|---|---:|---:|
| BV2, first / second 6 h | 100→99 / 99→99 | +5.68 / +0.94 | 4,330 / 4,329 |
| ACM, first / second 6 h | 100→99 / 99→99 | +6.01 / +1.20 | 4,331 / 4,330 |
| 19, repeated transfers for 30 min | 99→99 | +5.99 | 4,335 |
| 22, server4 for 30 min | 99→100 | +2.42 | 4,335 |

All report full. No evidence here proves a forced charge-off state. Run 22's 17-zone maximum was 44.8 °C. The last vote observation reported 42 °C. **Unproved** under six hours of sustained load. Run 13 hit the CPU stop in seconds. Do not extrapolate short current samples to continuous load.

Stop on a valid integer SOC at or below 35%. Keep 45 °C battery and 65 °C CPU stops. No charger writes. If a deficit recurs, evaluate charge control separately with current direction, thermal, mode readback and unplug tests before considering a reviewed option.

A fixed 361 × 448 byte shared file holds the last six hours at minute resolution. Probe and temperature maxima cover the preceding interval. Votes are snapshots. Reconnects, lease renewals and packet counts are cumulative. A loss of over 128 MiB available from the initial sample or less than 128 MiB available flags growth. HoneyDispatch is optional for health. The original five-unit health probe still includes journald.

At two lab requests per five minutes, 10× for six hours is 1,440 requests. The retained 1,905-byte records imply 2.62 MiB before metadata. App logs and state use 8 and 1 MiB tmpfs. Volatile journal rotation targets 96 MiB with 8 MiB files. Exports include requests, UTC journal and minute history. The latest two server4 PC snapshots added 368,880 journal text bytes over 1,462 s. The same slope at 10× projects to 52.0 MiB in six hours. Journal storage and rendered text differ. Rotation can discard old data, so keep the PC exports.

## Operator

The private tree stores the persistent host key at mode 600. Every image uses a new station secret for the signed host proof. The client checks the original station proof again before each scheduled export. Merge both commits before importing. The task still needs its operator-approved unattended explanation for the mixed, different-AP route. From the main checkout the command is `python3 workspace/private/tools/lean/import_delivery.py ../android-native-init-lab-honey/workspace/private/outputs/server5 server5 60`.

From the honey worktree add the client directory to this shell. Only use live commands during a separately authorized run.

```sh
export PATH="$PWD/workspace/public/src/platform/base_v2/resident_ram:$PATH"
s22 fingerprint
s22 watch
```

Use a second terminal for `s22`, `s22 usb` or `s22 wifi`. The default is USB. `s22 show` checks the current address and prints a private SSH command and fingerprint. `s22 watch` sets UTC once, starts the collector, saves an initial tar, then exports every half hour one minute before each boundary. `s22 export` takes a single snapshot. `s22 usb s22-health hourly` gives hourly summaries. `s22 usb s22-health` retrieves the ring.

Bash has a colour prompt, programmable completion, UTF-8 and Asia/Seoul time. The welcome gives uptime, sampled memory speed, votes, temperature, battery and remaining time. Use `~/work`, `nano`, `htop`, `ip`, `ss`, `ps`, `top`, `less`, `vi`, `tree`, `python3`, `journalctl` and `labctl`. BusyBox supplies top, less and vi. Procps top previously returned 1 with no output.

Verified the trixie InRelease signature, signed arm64 index and all 39 cached package hashes. Added nano 8.4, htop 3.4.1 and bash-completion 2.16 with selected command definitions. Only libncursesw was new. Existing libtinfo matched the corresponding package byte for byte. Uncompressed newc grew from 96,676,540 to 97,948,772 bytes, before allocator overhead. The existing init and early modules are identical. Curl plus its 20 missing ELF libraries cost 11,067,608 bytes raw and 3,447,722 bytes in a separate Zstd -22 stream. Leave curl out. Git remains absent.

**First 20 minutes.** Start `s22 watch` on USB. Check that UTC and HoneyDispatch start and the first tar opens. In a second terminal use `s22 usb s22-health` at 1, 5, 10, 15 and 20 minutes. Look for advancing minutes, probe_max_ms near the previous 250 ms, growth_warn=0, lease_s above zero, stable charge, CPU below 65 °C, battery below 45 °C and fresh signed USB samples every five minutes. Check both logins, WLAN counters and remaining lease. Check for reconnect loops and any return reason before leaving. Do not leave during a known fault.

## Home LAN

Only WLAN TCP 2222 gains access. HoneyDispatch, host proof and station ports remain PC-only. The passive collector still has no sample download or public listener. Require the exact DHCP subnet matching the bound home /24 before assigning the address. Other prefixes fail closed. New non-PC SSH traffic is limited to 12 per minute, burst four. All other PC source checks, IPv6 drop, no forwarding and no outbound internet remain. I left s22.local disabled. No verified responder was retained, and mDNS would require another allowed port. No router changes or UPnP. USB and loopback have a separate reserved sshd. Four Wi-Fi connections maximum, two per source, one session each. Each WLAN service has 18 tasks, 80 MiB and CPU 2. This kernel lacks CFS quota enforcement.

No operator key was supplied. Put plain Ed25519, ECDSA or RSA (at least 2,048 bits) public lines in the main checkout’s `workspace/private/keys-operator/authorized_keys` before repacking. No key options. Comments are stripped. `s22 repack server5-next` generates a fresh private delivery using the same kernel and host identity. Select that delivery with `export SERVER5_NAME=server5-next` after separate adoption. `s22 add operator.pub` and `s22 remove operator.pub` change the RAM list over PC SSH with a fresh authenticated challenge. Removal affects new logins. All enrolled users share lab privileges. Protect the AP and all private copies like the host key.

The driver reads the firmware address and has a random fallback for a default value. Twenty authenticated station reports used one lease address. This does not prove identical MAC bytes. Check the router's observed client identity across boots before reserving the address.

## H0 evidence

**Independent review PASS_GO** for the guardian, feed and return timers and SOC stop. The firewall and SSH review first held on retaining a stale WLAN address. The reviewed correction flushes it on rejection, deconfiguration or expiry and checks the previous tuple before rebind. The firewall and SSH fix passed its follow-up review. A separate reviewer passed the six-hour runner.

The earlier service needed a healthy LAN every 90 s. This image still requires the authenticated station startup and a valid initial lease. During service, ordinary U can bridge a missing H without granting WLAN credit. USB still expires after 330 s. Poll the association every 5 s, request reassociation every 30 s while down, and renew or reacquire the original DHCP tuple. A changed lease stays offline. The firmware and router have yet to demonstrate this on hardware.

| Check | Evidence |
|---|---|
| Loader and package | 20 placements, 1,051 copies, EL1/2/3, two matching packages, sole BOOT member and offline lean preflight. 818 entries. The short model uses disposable credentials and console routing. |
| Six-hour clock model | Rendered contact and feed predicates with 721 rows, five hours without Wi-Fi, duplicate suppression, expiry equality and terminal pull |
| Shortened service | 300 s, 11 signed rows, 62 service feeds, WLAN absent at one minute slot, U pull during loss, same-tuple lease renewal and armed Download interception |
| Prior fault VM | 36% accepted. At 35% the guest gave the first cause and requested Download at uptime 93.998 s, armed with zero stops. |
| Prior SSH tests | Separate virtual key, restricted LAN rule, add/remove, revoked key, absent key and password-only negotiation. Excluded source blocked with a positive HTTP control. No password submitted. The actual nft_limit evaluator admitted four of 1,000 simultaneous logical arrivals and refilled one after five seconds. No live traffic flood. |
| Prior hour VM | **Waived after diagnosis.** One attempt on the earlier server5 archive. Service ended after 489 s at uptime 553.043 s. The guardian requested Download, armed with zero stops. |
| Host tests | 86 lean, 144 related, 26 resident and client tests and 15 new runner tests passed. Runs 22 and 23 each replayed 61 rows with byte-identical canonical proof, confirmed finish and result before and after. No device access. |

The accelerated six-hour tests exercised clean service, a one-hour radio loss and recovery, final radio loss, absent USB, battery exit, reset, bad finish tag, wrong duration, changed interface, failed Android health, observer exception and restart. The old 30-minute rule still requires its own study. The low-battery fixture lost both paths at second 10,800 and returned BOTH_LOST. Use the guest first cause to attribute such a loss. The runner cannot infer battery level from silence.

**New archive, short VM PASS.** Systemd ready at 63.900 s. USB and WLAN logins, s22 add from empty, operator login, tools, UTC and two collector requests passed. Pulled three tars, including one during loss. Reconnected and logged in again. Of 145 probes the slowest took 1,006 ms. The largest sampled age was 3,307 ms. The signed finish at 372,993 ms reported the last feed at 368,993 ms. Download was intercepted at 373,195 ms. These are model times.

The initial harness expected top before the new Bash welcome and used the old classifier signature. Fixed both in the fixture. A second run reached 5,004 ms at uptime 91,916 ms, with 28.5% selected CPU idle around the last probe. It returned armed. The passing run used the same archive, normal priority, six pinned cores and the original limits. The packaging step also caught a stale reader selection. Prepare and pack now check the same worktree runner.

The hour attempt used vm3.lock, nice 0 and taskset CPUs 2,4,5,7,9,11. USB, WLAN, HoneyDispatch, export and concurrent use of both allowed WLAN sessions plus the PC passed. The five-minute client slot finished. No 30-minute snapshot or complete hour was obtained.

**Confirmed failure.** At 553,027 ms the guardian measured guard_health_ms at 5,023 against 5,000. The last success was stamped at probe start 548,004. Two probes took 1,979 and 1,580 ms around a 1,503 ms gap. Completion at 553,066 came 39 ms too late. Selected CPU idle was 11.6% and 19.7%. Steal was zero. The last service feed was at 548,814. The VM intercepted Download at 553,052.

**Likely contributor.** Of 214 probes, the 144 with host idle ≥80% had median work 588 ms. The other 70 had median 1,241 ms. A busy short test returned at 279.8 s with 5,148 ms health age. Two others stopped in startup or just after promotion. The first repair fixture looked for a missing VM-only carrier marker and stopped before promotion. The corrected fixture reads the virtual interface carrier. This matches [server4's host contention](S22PLUS_SERVER4_IMAGE_H0_2026-12-23.md#matched-vm-comparison). Affinity did not reserve the cores. This is a real guest deadline. No deadline changed and no second hour attempt was made.

**Phone comparison.** The operator measured probes around 250 ms on runs 22 and 23. Keep the 5,000 ms limit. A virtual clock change would also have to preserve the separate host slot clock and signed sample times. The old VM failure remains evidence of host load sensitivity. Scaling just the modeled guardian would mask that failure.

Private evidence is under `workspace/private/scratch/server5/` and `workspace/private/scratch/server5-h0/requal/`. See `trial-qualify`, `readback.log`, `package.log`, `final-replay.log`, `server5-tests.log` and `previous/scratch/trial-hour/health.tsv` with its companion host.tsv.

## Useful later

- [QEMU icount, documentation 11.2.50 checked 2026-12-24](https://www.qemu.org/docs/master/devel/tcg-icount.html) excludes multithreaded TCG. Checked against our multithreaded VM launch and independent BOOTTIME clocks.
- [Debian Bash, source 2026-07-12](https://manpages.debian.org/trixie/bash/bash.1.en.html) covers programmable completion. The VM loaded both the default handler and the SSH command handler.
- [OpenSSH, Debian 13, source 2026-05-06](https://manpages.debian.org/trixie/openssh-server/sshd_config.5.en.html) and [systemd sockets, source 2026-04-13](https://manpages.debian.org/trixie/systemd/systemd.socket.5.en.html) distinguish sessions per connection from connections per source. Checked against the generated configuration and guest policy.
- [Linux watchdog API, reviewed 2007](https://www.kernel.org/doc/html/latest/watchdog/watchdog-api.html) describes keepalive and driver-dependent close behavior. Checked against the W12 experiments and the retained armed finish.
- [SM8250 Galaxy S20 FE binding proposal, 2025-08-15](https://lkml.indiana.edu/hypermail/linux/kernel/2508.1/11386.html) is a porting lead only. Its board identity differs from our DT. No hardware inference.

## Traps seen elsewhere

- **Plausible elsewhere.** [Asahi, November 2022](https://asahilinux.org/2022/11/november-2022-report/) describes a firmware readiness race. Our init sets the firmware path before module loading. [A brcmfmac D3 patch, 2026-09-08](https://lkml.iu.edu/2609.1/02161.html) concerns a different chip and suspend. Server5 does not suspend.
- **Contradicted here.** A generic radio timeout does not explain the old bulk stall. The ID-zero A/B runs did. DHCP repair cannot fix a wedged receive ring. Keep the P module.
- **Unproved.** [MAX77705 revision patch, 2025-10-14](https://lkml.iu.edu/hypermail/linux/kernel/2510.1/05916.html) concerns revision recognition. Our read-only meter cannot establish charging permission. Upstream, linux-next, lore, vendor, LineageOS and postmarketOS searches across S20, S20 FE, Note20, Tab S7, S22 and Tab S8 yielded no transferable FYG8 charging or MAC guarantee.
