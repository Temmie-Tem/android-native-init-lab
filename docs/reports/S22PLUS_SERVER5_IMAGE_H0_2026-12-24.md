# S22+ FYG8 server5 · 24 December 2026

**HOLD for a phone run.** Six hours of RAM service still require an attended PC, authenticated USB and a separately reviewed station update. On exit the guest requests Download with the watchdog armed. The PC restores stock. No live import, phone access or push.

No permanent filesystem or network route is added. The private delivery is `workspace/private/outputs/server5/`. Use a minimum starting charge of 60% for this first longer trial. This recommendation leaves 25 percentage points before the guest floor. It does not guarantee six hours.

## Image and time

| Item | Result |
|---|---|
| AP SHA-256 | `01ca0312a9295611f4c98952f3c2ffcf37b04d575df96e3ce5382a7d6205e4c5` |
| BOOT SHA-256 | `5059a21c445f62902a87b228a6f91d50254f2ed1b1ac7edea9c4cdb3f5443863` |
| Delivery SHA-256 | `8808071d65ec9e8124442ab4e8dbc487d480ed06a378b18068998deb1cb39081` |
| Zstd SHA-256 | `facb87c3612c8dfc2f491208460fde493245cdc03afa6c059e473b1aee5c439c` |
| Image / DTB | Same as [server4](S22PLUS_SERVER4_IMAGE_H0_2026-12-23.md), including automatic votes, expiry, cooling, NCM timer and Wi-Fi packet ID fix |
| Compressed RAM archive | 21,093,516 → 21,706,652 bytes. Limit 24,031,232 leaves 2,324,580 bytes. BOOT stays 96 MiB. |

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

## Runner delta required separately

Leave the old study intact. For the exact new study and 21,600 s pair only, change these consumers together.

1. In `s22plus_early_station_v1.verify_shutdown` recognize the 116-byte armed receipt for the bound window. Retain challenge, MAC, owner, last-feed and elapsed checks. In `s22plus_lean_station.Station.confirm_download` accept the same pair with the existing direct Download evidence and time bounds.
2. In the live BV21 observer and `classify.Replay.assess`, use a study-specific slot function. On WLAN-only failure send an ordinary authenticated U for that slot and require its current boot, exact cursor, sequence and age. Continue periodic USB pulls. Never send the terminal diagnostic ! for a WLAN miss. Keep USB loss, reset and real guest stops terminal. Classify the degraded trace separately. Keep the final signed note and restore checks in `s22plus_soak12h_owner_v1`.
3. In `s22plus_lean.py` replace the unconditional `HEALTHY_30M` promotion after confirmed Download with a duration-specific result and preserve the degraded flag. The importer's duration + 1,600 s and the lean return cap already fit. Do not label an early battery exit healthy.

The armed receipt uses WLAN UDP. If WLAN is still down at the end, require a separately validated USB finish receipt or leave completion unproved. The guardian must never wait for a receipt.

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

The private tree stores the persistent host key at mode 600. Every image uses a new station secret for the signed host proof. The client checks the original station proof again before each scheduled export. Use the import command only after a separate runner update and qualification. From the main checkout the command is `python3 workspace/private/tools/lean/import_delivery.py ../android-native-init-lab-honey/workspace/private/outputs/server5 server5 60`.

From the honey worktree add the client directory to this shell. Only use live commands during a separately authorized run.

```sh
export PATH="$PWD/workspace/public/src/platform/base_v2/resident_ram:$PATH"
s22 fingerprint
s22 watch
```

Use a second terminal for `s22`, `s22 usb` or `s22 wifi`. The default is USB. `s22 show` checks the current address and prints a private SSH command and fingerprint. `s22 watch` sets UTC once, starts the collector, saves an initial tar, then exports every half hour one minute before each boundary. `s22 export` takes a single snapshot. `s22 usb s22-health hourly` gives hourly summaries. `s22 usb s22-health` retrieves the ring.

Bash has a colour prompt, built-in completion, UTF-8 and Asia/Seoul time. The welcome shows boot-sampled memory speed, current sampled votes, temperature, uptime, battery and remaining time. The lab workspace is `~/work`. Use `ip`, `ss`, `ps`, `top`, `less`, `vi`, `tree`, `python3`, `journalctl` and `labctl`. The small tree listing is local. Top, less and vi are BusyBox applets. Procps supplies ps. Procps top returned 1 without output in the VM, including with a writable home and C locale.

Verified retained trixie packages by InRelease, Packages and SHA-256. Missing trixie payloads ranked by installed KiB before dependencies are git 49,556, nano 2,867, bash-completion 1,952, curl 503 and htop 464. A future signed trixie arm64 package set is needed. The cache has older Debian 12 copies of nano and less. No downloads.

## Home LAN

Only WLAN TCP 2222 gains access. HoneyDispatch, host proof and station ports remain PC-only. The passive collector still has no sample download or public listener. Require the exact DHCP subnet matching the bound home /24 before assigning the address. Other prefixes fail closed. New non-PC SSH traffic is limited to 12 per minute, burst four. All other PC source checks, IPv6 drop, no forwarding and no outbound internet remain. I left s22.local disabled. No verified responder was retained, and mDNS would require another allowed port. No router changes or UPnP. USB and loopback have a separate reserved sshd. Four Wi-Fi connections maximum, two per source, one session each. Each WLAN service has 18 tasks, 80 MiB and CPU 2. This kernel lacks CFS quota enforcement.

No operator key was supplied. Put plain Ed25519, ECDSA or RSA (at least 2,048 bits) public lines in the main checkout’s `workspace/private/keys-operator/authorized_keys` before repacking. No key options. Comments are stripped. `s22 repack server5-next` generates a fresh private delivery using the same kernel and host identity. Select that delivery with `export SERVER5_NAME=server5-next` after separate adoption. `s22 add operator.pub` and `s22 remove operator.pub` change the RAM list over PC SSH with a fresh authenticated challenge. Removal affects new logins. All enrolled users share lab privileges. Protect the AP and all private copies like the host key.

The driver reads the firmware address and has a random fallback for a default value. Twenty authenticated station reports used one lease address. This does not prove identical MAC bytes. Check the router's observed client identity across boots before reserving the address.

## H0 evidence

**Independent review PASS_GO** for the guardian, feed and return timers and SOC stop. The firewall and SSH review first held on retaining a stale WLAN address. The reviewed correction flushes it on rejection, deconfiguration or expiry and checks the previous tuple before rebind. No other device path was submitted for review.

The earlier service needed a healthy LAN every 90 s. This image still requires the authenticated station startup and a valid initial lease. During service, ordinary U can bridge a missing H without granting WLAN credit. USB still expires after 330 s. Poll the association every 5 s, request reassociation every 30 s while down, and renew or reacquire the original DHCP tuple. A changed lease stays offline. The firmware and router have yet to demonstrate this on hardware.

| Check | Evidence |
|---|---|
| Loader and package | 20 placements, 1,051 copies, EL1/2/3, two matching packages, sole BOOT member and offline lean preflight. 752 entries. Board and hour model differ inside Debian only in model credentials, LAN binding and console routing. |
| Six-hour clock model | Rendered contact and feed predicates with 721 rows, five hours without Wi-Fi, duplicate suppression, expiry equality and terminal pull |
| Shortened service | 300 s, 11 signed rows, 62 service feeds, WLAN absent for two samples, U pull during loss, same-tuple lease renewal and armed Download interception |
| Fault | 36% accepted. At 35% the guest gave the first cause and requested Download at uptime 93.998 s, armed with zero stops. |
| SSH | Separate virtual key, restricted LAN rule, add/remove, revoked key, absent key and password-only negotiation. Excluded source blocked with a positive HTTP control. No password submitted. The actual nft_limit evaluator admitted four of 1,000 simultaneous logical arrivals and refilled one after five seconds. No live traffic flood. |
| 60 real minutes | **HOLD**. One attempt. Service ended after 489 s at uptime 553.043 s. The guardian requested Download, armed with zero stops. |
| Host tests | 45 passed, Python compilation, shell syntax and ARM64 file inspection. No device access. |

The final short guest exported over USB at 0, 120 and 240 s. At 120 s WLAN was down. At 240 s the same tuple had returned, the operator logged in again, and the ring showed one drop, one reconnect and one renewal. Available memory went from 510,000 to 473,336 KiB, with a minimum of 466,876 KiB. No growth warning. This cannot establish the six-hour trend.

The hour attempt used vm3.lock, nice 0 and taskset CPUs 2,4,5,7,9,11. USB, WLAN, HoneyDispatch, export and concurrent use of both allowed WLAN sessions plus the PC passed. The five-minute client slot finished. No 30-minute snapshot or complete hour was obtained.

**Confirmed failure.** At 553,027 ms the guardian measured guard_health_ms at 5,023 against 5,000. The last success was stamped at probe start 548,004. Two probes took 1,979 and 1,580 ms around a 1,503 ms gap. Completion at 553,066 came 39 ms too late. Selected CPU idle was 11.6% and 19.7%. Steal was zero. The last service feed was at 548,814. The VM intercepted Download at 553,052.

**Likely contributor.** Of 214 probes, the 144 with host idle ≥80% had median work 588 ms. The other 70 had median 1,241 ms. A busy short test returned at 279.8 s with 5,148 ms health age. Two others stopped in startup or just after promotion. The first repair fixture looked for a missing VM-only carrier marker and stopped before promotion. The corrected fixture reads the virtual interface carrier. This matches [server4's host contention](S22PLUS_SERVER4_IMAGE_H0_2026-12-23.md#matched-vm-comparison). Affinity did not reserve the cores. This is a real guest deadline. No deadline changed and no second hour attempt was made.

**Boot time.** The server4 model reached Debian health in 63.885 s. Server5 took 63.652 s in the hour fixture and 64.961 s in the final short fixture. The packaged AP grew from 45,148,201 bytes on server4 to 45,752,361 bytes. Do not infer phone boot time from TCG. The VM uses the real kernel with the original virtual hardware model, disposable secrets and the virtual armed receipt verifier. The radio model lowers the virtual NIC, withdraws its address and brings it back. It cannot prove WPA reassociation, RF behavior, the gauge or the physical watchdog bite.

Private evidence is under `workspace/private/scratch/server5/`. See `trial-hour/health.tsv`, `host.tsv` in that folder, `trial-capacity/verified.json`, `trial-export/`, `trial-floor.log`, `clock.log`, `verified-archive.log` and `package.log`. All synthetic identities are separate from the persistent host key.

## Useful later

- [OpenSSH, Debian 13, source 2026-05-06](https://manpages.debian.org/trixie/openssh-server/sshd_config.5.en.html) and [systemd sockets, source 2026-04-13](https://manpages.debian.org/trixie/systemd/systemd.socket.5.en.html) distinguish sessions per connection from connections per source. Checked against the generated configuration and guest policy.
- [Linux watchdog API, reviewed 2007](https://www.kernel.org/doc/html/latest/watchdog/watchdog-api.html) describes keepalive and driver-dependent close behavior. Checked against the W12 experiments and the retained armed finish.
- [SM8250 Galaxy S20 FE binding proposal, 2025-08-15](https://lkml.indiana.edu/hypermail/linux/kernel/2508.1/11386.html) is a porting lead only. Its board identity differs from our DT. No hardware inference.

## Traps seen elsewhere

- **Plausible elsewhere.** [Asahi, November 2022](https://asahilinux.org/2022/11/november-2022-report/) describes a firmware readiness race. Our init sets the firmware path before module loading. [A brcmfmac D3 patch, 2026-09-08](https://lkml.iu.edu/2609.1/02161.html) concerns a different chip and suspend. Server5 does not suspend.
- **Contradicted here.** A generic radio timeout does not explain the old bulk stall. The ID-zero A/B runs did. DHCP repair cannot fix a wedged receive ring. Keep the P module.
- **Unproved.** [MAX77705 revision patch, 2025-10-14](https://lkml.iu.edu/hypermail/linux/kernel/2510.1/05916.html) concerns revision recognition. Our read-only meter cannot establish charging permission. Upstream, linux-next, lore, vendor, LineageOS and postmarketOS searches across S20, S20 FE, Note20, Tab S7, S22 and Tab S8 yielded no transferable FYG8 charging or MAC guarantee.
