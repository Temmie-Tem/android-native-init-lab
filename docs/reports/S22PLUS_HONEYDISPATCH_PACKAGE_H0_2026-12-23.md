# S22+ FYG8 HoneyDispatch package · 2026-12-23

**H0 only.** The [offline build](../../workspace/public/src/platform/honeydispatch/README.md)
produces a disabled root overlay for Debian 13 arm64 with systemd 257 as PID 1.
There was no VM, handset, package installation, listener, external request,
rule load, capture or charger operation. No existing service trial covers this
init change or authorizes installation or exposure.

## Measured on the host

- The installer assembled 33 files in private scratch from an explicit list
  of Python source files and local templates. It omits upstream deployment
  files, environment values, default seeds, logs, samples and caches.
- Python 3.14 compiled 21 files (three package sources and 18 staged files).
  Nine tests passed, including an in-process WSGI request through JSONL sealing,
  archival and expiry, mount rejection, source-link refusal and a fake fetch
  through the SQLite queue to an inert 0600 body. Socket and subprocess use
  was blocked in the test runner. No real fetch or sample was used.
- Host systemd 259.9 verified nine of ten assembled units with generators
  and man pages disabled. Full verification exited 1 solely for absent
  `/usr/sbin/nginx`. Offline security scores were 0.7 for app and archive,
  1.5 for proxy and collector, and 4.2 for the one-shot CAP_NET_ADMIN loader.
  These are configuration scores. The sysusers dry-run proposed three
  distinct users and groups. Effective guest IDs and restrictions are unknown.
- Logrotate parsed the config. With only the path redirected to private
  scratch, nine forced rotations retained the last seven and recreated 0600
  output. The non-root `nft -c` attempt failed at Netlink cache initialization
  with EPERM. Rule syntax and packet behavior remain unverified. No nginx
  configuration test was possible here.
- Both retained configurations match the two SHA-256 pins in
  [build_l1.py](../../workspace/public/src/platform/base_v2/build_l1.py)
  (integrated and ACM). Both disable BLK_DEV_LOOP and CFS_BANDWIDTH, with
  nft FIB support modular. **Neither unchanged configuration supports this
  storage and CPU design.** The proposed [fragment](../../workspace/public/src/platform/honeydispatch/kernel.fragment)
  adds loop and CFS bandwidth and builds in the FIB expressions. No kernel
  was built. Its eventual resident configuration and module set are unknown.

## Proposed limits and isolation

The May baseline supplied in the requirements was 29,910 requests in 31 days,
69.7 MB archived, 17.98 MB on the largest day, 36 MB of samples and a 122 MB
capture ring. These are historical quantities. The budgets below are estimates
for testing, with no phone CPU, memory, latency or power measurements here.

| Workload | Account | Memory max | CPU quota, one core = 100% | Tasks |
| --- | --- | ---: | ---: | ---: |
| Python WSGI | hdapp | 160 MiB | 40% | 32 |
| nginx | hdproxy | 48 MiB | 15% | 6 |
| Collector | hdfetch | 96 MiB | 15% | 4 |
| Hourly archive and rotation | hdapp | 80 MiB | 10% | 4 |
| Shared slice | | 320 MiB high, 384 MiB max, no swap | 75% | 64 |

The slice caps simultaneous demand. Reserve separate headroom for Debian,
systemd, WLAN, management, kernel memory and firewall setup. nginx uses one
worker, a 16-request concurrency limit, per-address rate limiting and a 12 KiB
body cap. Its only upstream is a group-restricted Unix socket. The backend and
its log owner have private network namespaces and only Unix sockets. The
archive runs as the writer because it locks, seals, chmods and removes its
own raw files. Only ingest is group-readable. The proxy cannot see log
storage and the collector has read-only ingest access and no Unix sockets.

Two independent, fixed-size ext4 filesystems impose **640 MiB total** of
persistent workload storage, less filesystem overhead. Both require
`nodev,nosuid,noexec,nosymfollow`. No automatic fallback to the root filesystem
is intended. The 384 MiB log volume has 2 MiB active-file rotation, 72 hours
from sealing to archival, 31 days from last archive modification to expiry,
and seven daily or 2 MiB server-log rotations checked hourly. The 256 MiB
quarantine contains the queue, offsets, headers and opaque bodies. The
five-minute job takes up to two queue rows, 4 MiB per body, with a 45-second
service timeout. Repeated sightings can requalify failed rows in upstream
code. No sample purge or execution is scheduled. At two full bodies each
cycle the store could fill in under three hours. Heavy traffic can also
exhaust logs before expiry. The upstream app can return HTTP success after
logging fails. Check durable records and free blocks/inodes independently.
Journal and transient runtime files are outside these two caps. Packet capture
stays off, with no raw capability in any workload.

The [nft table](../../workspace/public/src/platform/honeydispatch/honey.nft)
denies egress by workload UID while leaving unrelated management policy
intact. Only nginx replies on established inbound connections from selected
Wi-Fi clients and explicitly listed collector destinations via the selected
next hop are eligible. Home prefixes, gateway addresses and special ranges
are excluded from collection. The next hop constrains routing.
Direct connections to the router stay blocked. All allowlists ship empty. There is no
DNS or IPv6 path. The collector accepts only canonical public IPv4 literals
on HTTP 80 or certificate-verified HTTPS 443, with no redirects or proxy.
This intentionally loses hostname-only and many TLS samples. A noexec mount
still permits reading bytes with an interpreter. Keep quarantine inaccessible
to the frontend, off import paths and out of automated analysis.

## Proposed test order and remaining risks

1. **ARM64 VM, pending separate clearance.** Use a private copy of the
   retained [resident harness](../../workspace/public/src/mainline/s22plus_root_handoff_h0/resident_vm.py)
   and M4 root with the retained QEMU version, shared VM lock and resource
   limits. Keep networking synthetic and isolated. Use a signed offline arm64
   package set. Test the SysV-to-systemd transaction, cold boot twice, confirm
   PID 1, account IDs, recovery and management continuity, and rule out stock
   web listeners. Repeat verify/security on 257, nginx config validation and
   nft check in the disposable guest before exercising the units.
   - Inspect actual UID/GID, socket permissions, cgroup limits, mount flags
     and volume sizes. Remove a seed, volume or firewall input in separate
     copies and check failure behavior. Try a full volume, blocked writes,
     slow clients, bursts and a reboot through log rotation.
   - On an isolated routed fixture, check only the test client gets HTTP,
     forwarded headers cannot forge client identity and no workload initiates
     LAN, gateway, loopback, metadata, DNS or IPv6 traffic. Check counters
     and observe traffic independently. Test a controlled inert response,
     denied redirects, invalid certificates and oversized responses. Confirm
     stored bytes, no child execution and no web access to quarantine.
     Check firewall stop, replacement and reboot ordering. An external ruleset
     flush could silently remove a one-shot loader's protection.
2. **Bounded LAN.** Use charger power at home and Wi-Fi only, with no port
   forwarding. Repeat the [December 16 LAN 01](S22PLUS_V2_LAN_01_RUN_2026-12-16.md)
   1 MiB transfer comparison alongside service load and independent SSH checks.
   GET eight stalled at 327,017 body bytes and four SSH checks then failed.
   Track byte counts, timeouts, route, temperature, charge and independent
   recovery. The cause remains unknown. A VM cannot establish WLAN stability.
3. **Resident LAN.** Only after a resident scope covers persistent changes
   and independent rescue. Measure hours to days of RSS, CPU throttling,
   dropped logs, disk growth, reboot, updates and charger interruption. The
   [CV study](S22PLUS_CHARGE_LIMIT_PERSISTENCE_H0_2026-12-17.md) identifies
   boot-time reset of the cap. Early charge protection, thermal behavior and
   failure recovery remain separate prerequisites. No charge policy is set here.
4. **Internet last.** Decide the forwarded port, source scope and TLS policy
   privately. The current guest endpoint is HTTP only on TCP 18080. Do not
   forward SSH or management. Independently isolate the home LAN at the
   router, exclude hairpin and public aliases, verify IPv6 policy and
   preserve client identity. Resolve sample destinations, abuse response,
   retention/export, legal and privacy handling, patching, monitoring and
   shutdown before any public exposure. Direct forwarding is not configured.
