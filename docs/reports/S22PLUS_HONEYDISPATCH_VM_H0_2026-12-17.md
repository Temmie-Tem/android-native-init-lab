# S22+ HoneyDispatch VM, 17 December 2026

## Numbers

**Host-only, S22+ FYG8 root model.** All 11,815 attempts completed without
a 5xx or unexpected transport failure. The backend saw 3,185 load requests.
Rate limiting absorbed most of the burst. This run does not establish
handset readiness or a 10× increase in Python throughput.

| Phase | Seconds | Attempts | Application records | p50 / p95 / p99 ms | Guest CPU | Peak 1 min load | Net ext4 bytes |
| --- | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| A, 965/day compressed 48× | 1,800 | 965 | 965 | 179.2 / 252.1 / 260.3 | 7.44% | 0.327 | +2,682,880 |
| B, 10× A | 1,800 | 9,650 | 1,916 | 3.4 / 220.9 / 251.2 | 9.95% | 0.403 | +6,475,776 |
| C, eight simultaneous starts every two seconds | 303 | 1,200 | 304 | 8.8 / 5,008.4 / 5,013.2 | 9.35% | 0.338 | +1,200,128 |

- A received 173 HTTP 200, six 204, eight 401, 70 403, 681 404 and 27 405.
  B received 317, eight, 13, 139, 1,335 and 104 respectively, plus **7,734
  HTTP 429**. These include deliberately simulated application errors.
  The B median reflects fast rejections. For B excluding 429 the percentiles
  were 184.7 / 251.2 / 268.6 ms.
- C sent 750 complete concurrent requests (446 limited, 304 forwarded),
  300 bodies of 20,000 bytes (all 413) and 150 partial headers (all closed
  without a response, median 5,007.8 ms). Complete concurrent p95 was
  253.1 ms. The last partial clients drained after the five-minute send window.
- The synthetic distribution uses the 9,409 May-dated archive rows.
  The 29,910 records in the sibling span April and May. The operator's 965
  daily rate is fixed independently. Only aggregate method, path-family and
  UA-family counts survive. Unknown methods map to OPTIONS and paths to
  inert examples. No original bodies, queries, client addresses or URLs.
  See `load.py:13–30` and the earlier H0 port note at lines 26–33.

### Resources and containment

| Service | Peak sampled RSS MiB | Peak open fds | CPU % of one vCPU A / B / C | systemd exposure |
| --- | ---: | ---: | --- | ---: |
| HoneyDispatch | 30.37 | 8 | 1.300 / 2.497 / 1.969 | 1.0 |
| nginx | 12.38 | 39 | 0.250 / 1.587 / 0.801 | 6.2 |
| Collector | 29.72 | 3 | 0.465 / 0.441 / 0.391 | 1.6 |
| tcpdump | 6.56 | 6 | 0.044 / 0.129 / 0.129 | 2.1 |
| journald | 12.91 | 26 | 0.110 / 0.115 / 0.106 | infrastructure |
| Archive | 28.04 | 15 | 5.70 s observed per invocation* | 1.0 |
| Summary | 27.43 | 12 | 4.96 s observed* | 1.0 |
| Daily analysis | 52.11 | 14 | 5.19 s observed* | 1.0 |
| Rotation | 11.06 | 13 | 0.50 s observed* | 5.9 |

\* Short jobs show the largest sampled cumulative CPU time in a live
invocation, a lower bound on its finished cost. CPU for persistent services
uses cgroup deltas. Whole-guest CPU uses /proc/stat across both vCPUs
excluding idle and iowait. RSS sums process resident pages including shared
ones. There were 134 main samples about 29 seconds apart plus boundary
observations. The initial sample preceded A by 4.9 seconds. Peaks can miss
short spikes. Extra 250 ms sampling of timer jobs started late in A.
A disappearing cgroup returned ENODEV during B. Its last and next live job
observations were 96 seconds apart. The corrected sampler tolerates vanished
cgroups and propagates permission errors. The main series was uninterrupted.

No sampled OOM kills, kernel OOM reports or spontaneous service restarts.
The four jobs recorded 81 archive, 13 summary, nine daily and 65 rotation
completions through the pre-kill audit, including setup and the initial
manual archive start. Daily JSON and Markdown were populated. VM intervals
were 45/300/420/60 seconds after inactivity. The archive cutoff was shortened
to one hour for this VM. Before fault injection there were 3,038 ingest and
149 archive records, including two setup requests. All parsed. The journal
stayed at 8 MiB against a 32 MiB target.

A generated 1,906,384 new ingest bytes per modeled day. B added 3,794,004
per modeled 10× day behind the limiter. These are workload estimates, not
physical write rates. The 65-minute net ext4 change was 10,358,784 bytes,
including capture, rotations and housekeeping. Do not multiply the initial
ring fill by 48. There is no hard total cap on the application archive.

- Four tcpdump slots wrapped. Peak sampled aggregate 3,963,450 bytes.
  Largest observed slot 1,005,549 bytes. The 1,000,000-byte threshold permits
  packet overshoot. All four final pre-kill captures parsed.
- nginx held to four compressed generations per stream plus current files.
  Peak aggregate 256,020 bytes. The largest file reached 126,288 bytes.
  The 64 KiB rotation threshold is checked each minute, not a hard ceiling.
  All retained access lines parsed. Rotation intentionally evicts history.
- APT used the official mirror relay only during installation. QEMU user
  networking was restricted on every boot. The test had a loopback-only
  forward to nginx and a separate guest forward to one inert host fixture.
  The APT relay was stopped. Both address families returned ENETUNREACH
  for external connection attempts before and after traffic. No sampled
  IPv4 default route. The collector's 36-byte body matched SHA-256
  `2156da56d30fccb4fd79b2aa77a04a585ad63e3f4d6ee2cbc3b2d2b242b01f54`.
  One collected queue entry, SQLite integrity OK. No sample execution.
  Store options included noexec, nosuid and nodev. The live web, collector,
  capture and nginx main processes had NoNewPrivs=1 and Seccomp=2.
  The installed nftables loader scored 9.4 and exits after loading rules.
  Security scores describe unit configuration, not a proof of confinement.

### Fault injection and recovery

SIGKILL of the main PID of web, collector, capture and nginx caused one
systemd restart each, with distinct new PIDs. HTTP returned 200 afterward.
SIGKILL of each running oneshot left it failed with status 9, no immediate
restart and its timer active. All four next scheduled invocations completed
successfully (`timer-recovery:1–23`).

After a sync, a guest writer appended numbered 4 KiB blocks to a separate
file in the application storage directory. It fsynced at 128 blocks. QMP
quit interrupted the 4,096-block stream upon the 512-block acknowledgment
without a guest shutdown. Both attempts recovered exactly the first 128
valid blocks, losing **384 acknowledged but unsynced blocks**. The host
remained powered. This tests guest crash consistency. It cannot reproduce a
UFS controller losing power or guarantee preservation of a concurrent log tail.

| Observation | First cut | After the VM link fix |
| --- | --- | --- |
| ext4 | Journal replay on boot | Journal replay on boot |
| Application JSONL | All 3,188 records matched the pre-cut multiset SHA-256 | All 3,190 records matched |
| Other evidence | Retained access logs and queue parsed, journal verification passed | Same checks passed, fixture retained |
| Service availability | 133.521 s startup, Ethernet down, HTTP timeout despite active nginx, 50 capture restarts before correction | 13.715 s startup, HTTP 200, all four persistent units active, zero restarts |
| Remaining failures | lab-usb and networkd-wait-online | lab-usb only, so systemd still reports degraded |

Recovery counts include post-load checks. Comparing hashes of sorted per-line
digests tolerates file rotation without concealing changed records. The
table describes the application data present at the cut. The separate
canary was the active writer. See `cut:4–18`, `cut2:4–18`,
`pre-cut:1–3`, `post-cut:1–17`, `pre-confirm:1–5`, `post-confirm:1–17`,
`recovery.boot:260`, `confirm.boot:260,476,645`, `confirmed:1–20`,
`http-confirm:1` and `journal-check:4`.

An offline **scratch copy** of the first crashed image still showed free
block and inode count discrepancies after journal-only replay
(`first-fsck:7–11`). A full preen on that scratch copy corrected the
counts and the read-only recheck passed. No host repair was applied to
the VM working disk. After the second recovery and orderly poweroff,
offline `e2fsck -fn` on the working disk completed all five passes with
exit 0 and no discrepancies (`fsck:1–7`).

## Port issues ranked by impact

1. **Block deployment until the firewall and init transition work from cold
   boot.** Approved modules, network ownership and an independent recovery
   path have to exist before exposure. This root still brings SysV-generated
   lab services into systemd. The first systemd boot took 133.286 seconds.
   lab-usb failed without a handset interface and networkd-wait-online timed
   out. networkctl reload also lacked a system bus. The first static networkd
   definition left eth0 pending with no active udev. The final VM uses
   the installed ifupdown static interface and its online wait service
   instead of the redundant networkd wait. See `deploy/vm-link.sh:1–23`,
   `reboot-link:1–9` and `degraded:1–10`. Verify Wi-Fi,
   maintenance access, port ownership and any existing PID 1 checks separately.
2. **Collector separation changes the data path.** The sibling assumes an
   operator account and private 0700/0600 logs (`honeypot/config.py:8–9`).
   Its normal validator also rejects non-global destinations
   (`honeypot/malware_collector.py:986–1005`). The VM exports only the
   recognized fixture candidate to a separate feed, pins that single URL
   at every hop and keeps all downloaded data under a required restricted
   mount. This exercises ingestion, classification, queue, download and
   storage. It does not qualify arbitrary URL collection. Keep the VM-only
   fixture adapter out of any live deployment.
3. **Capture and retention need operational limits.** The sibling
   `scripts/run-pcap-capture.sh:14–16` expects dumpcap. The requested tcpdump
   package instead feeds a smaller rotating capture with CAP_NET_RAW.
   Restarting capture reopened slot zero and replaced its previous contents.
   The nginx and journal policies do not bound JSONL archive growth. Define
   retention, free-space actions and evidence export before a long run.
4. **One forwarded source masks backend saturation.** The default general
   limit is 60 requests/minute per client (`deploy/nginx/honeydispatch_limits.conf:27`
   in the sibling). The burst reached the backend at only 1.99× A. Preserve
   the limiter when interpreting this result. Distributed capacity and
   slow-client behavior on a real LAN remain unmeasured.

### VM adaptations and evidence

The [harness and repeat procedure](../../workspace/public/src/mainline/s22plus_honeydispatch_h0/README.md)
use retained QEMU 10.2.1, its private LD_LIBRARY_PATH, virt, two emulated
ARM64 CPUs and 2 GiB of guest RAM. The sparse 205,576,470,528-byte root
was copied with reflink auto and sparse always into a new directory.
Only the independent copy was attached. The first boot ran the unchanged
SysV userspace through a transient module loader and private VM console.
The VM has no connection to a handset.

| Harness location | Reason |
| --- | --- |
| `prepare.sh:7–25`, `init.c:20–52`, `vm.py:20–53` | Keep the source separate, preload matching modules, restrict networking and expose control only in the private directory. |
| `stage.py:9–31`, `provision.py:7–13` | Copy tracked runtime, scripts, tests and deployment files from sibling commit `c4a56bad0bae0bcd9484816acdbeef31eaa94d93`. Exclude local data. All 206 upstream tests passed in 9.892 s on guest Python 3.13.5 as nobody in an isolated network namespace before adaptations. |
| `deploy/units.py:10–100`, `deploy/setup.sh:7–44`, `deploy/honeydispatch.env:1–10` | Separate hdweb, hdcollect, hdpcap and www-data. Owner-only maintenance jobs share hdweb. Restrict writes and socket families, apply memory and task limits, shorten timers and seal files sooner. |
| `deploy/nginx.conf:1–38`, `deploy/nginx-override.conf:1–14`, `deploy/logrotate:1–14`, `deploy/hd-rotate.service:1–15` | HTTP-only test listener, scoped Unix socket, upstream rate limits, short header timeout, restart on failure, separate rotated logs without a Debian wildcard collision. |
| `deploy/feed.py:8–27`, `deploy/collect.py:5–15`, `deploy/hdstore.mount:1–11` | Avoid granting the collector access to private logs. Require noexec, nosuid and nodev before startup. Only the fixed inert fixture is eligible. |
| `deploy/nftables.conf:1–21`, `relay.py:15–47`, `isolation.sh:1–16` | Dedicated VM ruleset. Allow established replies, local traffic, gateway and designated DNS, drop remaining LAN and external traffic. Evaluate the collector UID first with a single fixture exception. Never replace a handset ruleset with this VM file. |

Private evidence is under
`workspace/private/outputs/s22plus-honeydispatch-vm-20261216T183320Z-4dcs/`.
Use `phases:1–6`, `load.jsonl:1–11815`, `samples.jsonl:1–134`,
`boundary-A:1–3` through `boundary-C:1–3`, `jobs1`, `jobs.jsonl` and
`stats.py:19–67` for timing and resources. See `unittest.log:5–7`,
`initial-failures:1–4`, `isolation-start:16–17`, `isolation-end:16–17`,
`fixture-evidence:1–2`, `pre-kill:1–14`, `audit:1–74,158–838,850–875`
and `restarts:1–36` for observed outcomes.

## Handset kernel blockers

The VM used the retained Debian ARM64 package
`linux-image-6.12.94+deb13-arm64` version `6.12.94-1`. The SHA-256 values are
`72db7fcfb443a4b03448bda98f4e7c1a1fa0d6c21fc57f0b119d704442f8ad49` for
the deb and `cbe59a02e7ea979a150661032440c94e2c4db0b735af2416e11ae5cac15a58e4`
for the booted Image. The lab's generic-arm64-guest config at lines 2758, 3231
and 11635 selects modular virtio block, network and ext4. The private
initramfs preloads these and their dependencies, plus netfilter. Nothing
installs a Debian kernel or its module tree in the copied root.

The comparison is against Linux 7.2.11 in
`workspace/private/outputs/s22plus-performance-h0-20261214/kernel/.config`
(SHA-256 `c10c95e33f7952108205a06da8f877fb60d772ff4a7ce15cfba6966320b71911`).
All gaps below are **port blockers for the corresponding feature**.
An unused feature still needs an explicit disposition before claiming parity.

| Area | On both | Blocker or scope |
| --- | --- | --- |
| cgroup v2 | CGROUPS, MEMCG, CGROUP_PIDS, CPU accounting, scheduler, CPU sets, device control, BLK_CGROUP and CGROUP_BPF built in | At lines 187–214 the handset lacks CFS_BANDWIDTH, CGROUP_MISC, CGROUP_RDMA, CGROUP_NET_CLASSID and CGROUP_NET_PRIO. BLK_CGROUP_IOCOST and NET_CLS_CGROUP are absent too. Do not rely on CPUQuota, those controllers or classifiers. The tested units use MemoryMax and TasksMax. |
| Namespaces and seccomp | UTS, IPC, PID, NET, USER, TIME and NAMESPACES, SECCOMP and SECCOMP_FILTER built in (214–221, 847–848) | No missing namespace or syscall filter required by these units found. Runtime policy remains unverified. |
| BPF | BPF, BPF_SYSCALL, JIT, CGROUP_BPF, BPF_EVENTS, BPF_LSM enabled (99–112, 210, 9473) | Missing BTF debugging info, BPF_STREAM_PARSER, NET_CLS_BPF, NET_ACT_BPF, LWTUNNEL_BPF, IPV6_SEG6_BPF, NETFILTER_XT_MATCH_BPF and TEST_BPF block parity for those features. No dependency on them in this ruleset. Verify systemd's cgroup IP filter attachment on the actual kernel. |
| nftables | NF_TABLES_INET, IPv4, IPv6 and PACKET enabled. NF_TABLES, NFT_CT, NF_CONNTRACK and NF_DEFRAG_IPV4/6 modular (1184, 1268, 1291–1295, 1459, 1509) | **Required firewall blocked.** Only gunyah_wdt.ko was present in this handset build directory. Build in or deliver matching modules with their actual dependencies and verify cold loading before enabling listeners. NETFILTER_NETLINK is built in on the handset and modular in the VM. |
| Storage and transport | ext4, tmpfs and ACL support | Handset ext4 is built in. VIRTIO_BLK is absent, blocking this exact VM path on that config. Physical UFS and Wi-Fi need separate tests. Debian's CRYPTO_CRC32C and LIBCRC32C modules are absent as such. Resolve dependencies against handset CRC32, not the VM list. The VM also logged a missing optional autofs4 module, built in on the handset. |

GENERIC_VDSO_TIME_NS also differs between kernel versions. It is not the
TIME_NS feature, which is enabled on both. NF_CONNTRACK_NETBIOS_NS is
absent and blocks that helper. Additional firewall parity blockers in the handset config are NF_TABLES_ARP,
NF_TABLES_BRIDGE, NETFILTER_XT_MATCH_CGROUP and the following missing NFT
options (prefix NFT_). None occurs in the deployed inet output chain.

```text
BRIDGE_META BRIDGE_REJECT COMPAT_ARP CONNLIMIT DUP_IPV4 DUP_IPV6 DUP_NETDEV
FIB_NETDEV FLOW_OFFLOAD FWD_NETDEV HASH NUMGEN OSF QUEUE QUOTA REDIR SOCKET
SYNPROXY TPROXY TUNNEL XFRM
```

## Exact package and init delta

The copied model went from 130 installed packages to 150. Existing
`systemd 257.13-1~deb13u1` stayed at that version. SysV reached runlevel 2
first. APT rejected the implicit switch because sysvinit-core was protected.
The guest transaction explicitly requested its removal, checked the simulated
removal set and installed systemd-sysv with the five requested packages
without recommends. The temporary policy-rc.d prevented starts during
unpacking. No package upgrades or holds were needed. The init symlink resolved
to /usr/lib/systemd/systemd and the next boot confirmed PID 1 and cgroup2.
See `install.sh:1`, `baseline:1–6`, `install.log:231–234`, `systemd:1–2`
and both private dpkg inventories.

| Action | Package | Version |
| --- | --- | --- |
| Remove | `initscripts` | `3.14-4` |
| Remove | `insserv` | `1.26.0-1` |
| Remove | `startpar` | `0.66-1` |
| Remove | `sysv-rc` | `3.14-4` |
| Remove | `sysvinit-core` | `3.14-4` |
| Add | `libdbus-1-3:arm64` | `1.16.2-2` |
| Add | `libexpat1:arm64` | `2.9.0-1~deb13u1` |
| Add | `libffi8:arm64` | `3.4.8-2` |
| Add | `libjansson4:arm64` | `2.14-2+b3` |
| Add | `libnftables1:arm64` | `1.1.3-1` |
| Add | `libnftnl11:arm64` | `1.2.9-1` |
| Add | `libpcap0.8t64:arm64` | `1.10.5-2` |
| Add | `libpopt0:arm64` | `1.19+dfsg-2` |
| Add | `libpython3-stdlib:arm64` | `3.13.5-1` |
| Add | `libpython3.13-minimal:arm64` | `3.13.5-2+deb13u5` |
| Add | `libpython3.13-stdlib:arm64` | `3.13.5-2+deb13u5` |
| Add | `libreadline8t64:arm64` | `8.2-6` |
| Add | `logrotate` | `3.22.0-1+b2` |
| Add | `media-types` | `13.0.0` |
| Add | `netbase` | `6.5` |
| Add | `nftables` | `1.1.3-1` |
| Add | `nginx` | `1.26.3-3+deb13u10` |
| Add | `nginx-common` | `1.26.3-3+deb13u10` |
| Add | `python3` | `3.13.5-1` |
| Add | `python3-minimal` | `3.13.5-1` |
| Add | `python3.13` | `3.13.5-2+deb13u5` |
| Add | `python3.13-minimal` | `3.13.5-2+deb13u5` |
| Add | `readline-common` | `8.2-6` |
| Add | `systemd-sysv` | `257.13-1~deb13u1` |
| Add | `tcpdump` | `4.99.5-2` |

The official trixie mirror supplied 8,093,292 archive bytes plus about
9,755 kB for signed metadata and the arm64 index. APT predicted 31.1 MB
additional installed size. Measured ext4 use went from 221,274,112 to
365,182,976 bytes after updating indexes, then 419,659,776 bytes after
installation. Cleaning archives and the VM mirror indexes left 267,624,448
bytes, a net **46,350,336 bytes** above baseline. These deltas include
package bookkeeping and filesystem effects. Reserve working space beyond
the observed 198,385,664-byte increase before cleanup.

This is input for a future native_data scope. Reconcile a fresh handset
inventory, especially its extra lighttpd 1.4.79-2 and any existing port 80
owner, before deriving the handset transaction. Account separately for
users, service enablement, persistent store, journal, logs, capture and
recovery of the prior init and network setup.

## What the VM cannot tell us

The December 16 Wi-Fi stall remains unresolved. An emulated wired link
cannot test association, firmware stalls or SSH survival over WLAN.
TCG timings neither predict handset latency nor validate thermal throttling.
Virtio and the host filesystem cannot establish real UFS latency, wear,
flush behavior or power-loss durability. This experiment measured no
charger-only stability, battery behavior or sustained power balance.
There was no handset action, internet exposure test or live malware fetch.
