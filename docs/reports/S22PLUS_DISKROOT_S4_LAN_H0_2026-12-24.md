# S22+ FYG8 S4 home service access and short build, 2026-12-24 KST

**Host only. S4 remains unsealed.** Use the [Korean and English guide](../operations/S22PLUS_S4_HOME.md).
This extends the [package and slot design](S22PLUS_DISKROOT_S4_APT_H0_2026-12-24.md).
The [S3 installation](S22PLUS_DISKROOT_S3_S4_H0_2026-12-24.md), its delivery
and its approval are unchanged. No phone or live client access, sibling edits,
runner, contract or AGENTS changes, import, or push. Nice 18, at most four
build jobs, one QEMU at a time under vm7.lock. No host-facing VM network.

## What the operator gets

From the S4 client directory, use `./s22 watch` for time and exports, then
`./s22` to log in. Try the installed server first. Exit the disk shell,
then issue `./s22 publish lighttpd 80` on the PC. Check `./s22 ports` and
try the sample page from another home Wi-Fi device. Use `./s22 unpublish`
and check again. Only an interactive terminal prints the current home host.
The administrative socket is available to authenticated RAM lab logins,
including other enrolled keys. Do not enroll someone who should lack this power.
Conserve SSH sessions while watch is connected.

For nginx use `apt install nginx` in Debian, then `./s22 publish nginx 81`
at the PC. Both servers support either port. Only one rule can exist.
Unpublish and run `apt service stop` before switching daemons. Unpublish
closes access immediately, leaving the process local. Stopping services
or running a package operation pauses publication. It preserves the
saved preference. Repeat publish to reopen or unpublish to remove it.
A removed binary cannot satisfy the next startup probe.

A successful scheduled commit saves the preference alongside the chosen
root. A partial trial never becomes the selector. On a recovered pending
trial the broker suppresses automatic publication. A dirty filesystem or
bad checkpoint still falls back to RAM. The initial state is closed.
The previous unsealed checkpoint format is deliberately incompatible.
S3 writes no S4 checkpoint, so the first transition requires no migration.
There is no monotonic device counter protecting against restoration of
an entire older authenticated disk snapshot.

## Network decisions

* A veth plus routes, forwarding and translation would add a routable
  interface to the slot and require an independent outbound policy.
  Keep the existing private loopback and use a small stream forwarder.
  The test peer uses veth only inside QEMU.
* [PC commands](../../workspace/public/src/platform/base_v2/diskroot/slot_pc.py)
  require the pinned delivery, live station session and fresh boot host-key
  proof. No user-supplied shell text reaches SSH. Only fixed words and
  enumerated selectors are sent. The [broker](../../workspace/public/src/platform/base_v2/diskroot/slots/session.inc)
  receives publication requests on RAM control only. The disk package
  socket cannot select an opening or web login.
* [RAM listener](../../workspace/public/src/platform/base_v2/diskroot/slots/lan.inc)
  binds a single IPv4 socket to wlan0 and the actual address on the pinned
  private /24. Binding and listening must succeed before the existing
  ARM nft loader applies the fixed port transaction in a private mount
  namespace. [Rules](../../workspace/public/src/platform/base_v2/diskroot/service_vm.py)
  start with an empty named set, match interface, home source and destination,
  original direction and state, exclude the bound DHCP/router source and
  rate-limit new connections. Replies stay on WLAN. Forward policy stays
  drop. No wildcard listener, IPv6, USB, UDP, arbitrary target, route,
  port redirection, or change to the guardian, SSH, host-key or HoneyDispatch
  services. Schema IDs L/l and W/w select lighttpd and nginx on 80/81.
  The [HMAC](../../workspace/public/src/platform/base_v2/diskroot/slots/service.inc)
  covers that byte, role, original S3 map, nonce digest, inventory and tree.
* The outer worker checks the lease and peer again, handing only accepted
  streams to the trusted child broker. [Forwarding](../../workspace/public/src/platform/base_v2/diskroot/slots/forward.inc)
  checks the private UNIX socket's creator PID and UID 33. The packaged
  server stays in the isolated slot. The worker drops credentials, retains
  no listener, executes no disk code and copies bytes to this fixed peer.
  No choice of upstream, path parser or generic TCP tunnel. Each connection
  has a 30 s alarm, 15 s idle poll and one 16 KiB copy buffer. Up to four
  relays. The broker reaps workers and stops services before disk promotion.
  Loss of the lease closes admission. There is no automatic rebind loop.
* **Trust the home network only.** Ordinary off-prefix clients, including
  Internet sources preserved by destination NAT, cannot use this opening.
  No guest process requests port forwarding. An in-prefix reverse proxy,
  tunnel or source-rewriting device can originate a new LAN connection.
  A source-prefix firewall cannot prove the identity behind it. Do not use
  this feature behind such a forwarder. The sample site is plain HTTP.
  It exposes the server's readable content to the permitted LAN. No client
  authentication, encrypted content or sustained throughput claim.

## Outbound access

Default disk programs have no external route or DNS. The existing UID 42
acquisition relay reaches just the pinned station over WLAN TCP 3143.
The normal PC listener allows CONNECT and TLS SNI for deb.debian.org on
443 during package acquisition. Read-only Debian main sources, signature,
date, package hash and certificate checks stay in force. A default curl
or Git invocation cannot freely reach the Internet.

The explicit opt-in is `./s22 web example.org` for one interactive disk
login. Select the actual exact HTTPS host of a Git remote for a clone.
The client sets https_proxy without putting a user-supplied host in
a remote command. The [station relay](../../workspace/public/src/platform/base_v2/diskroot/slots/mirror.py)
accepts that one CONNECT destination and matching clear SNI. The PC
resolves the name as absolute, checks all IPv4 answers for global unicast
and connects to one numeric answer without resolving it again. No tunnel
to a numeric, LAN, loopback or alternate-port endpoint. No raw Git, SSH
clone, plain HTTP or automatic cross-host redirect exception. Reconnect
normally for apt. The package broker refuses changes in a web shell.

This opt-in is ephemeral and shared by processes in the slot. It trusts
the selected service. A tunnel cannot police encrypted paths, a different
HTTP Host behind shared TLS infrastructure or a public service acting
as a proxy. Keep client certificate checks enabled. The parser intentionally
refuses encrypted names and a ClientHello spanning records. Other programs
may ignore the proxy. The station must be able to listen on the existing
port. Live DNS, TLS completion, Git clone, external server behavior and
local PC firewall acceptance were not exercised.

## VM evidence and review

The VM used the retained ARM64 kernel, actual UFS driver, private S3
disk model, unmodified server5 filter executable and libraries, actual
nft transaction, PTY client and a peer in a separate guest network
namespace. The private address range is drawn from the retained policy.
[Reproduction](../../workspace/public/src/platform/base_v2/diskroot/slot_lan.py)
uses `slot_lan.py` for the veth and filter inputs, then
[slot_suite.py](../../workspace/public/src/platform/base_v2/diskroot/slot_suite.py)
with `lan s4-short`. Pass its printed VM directory to `restore s4-short`
and `stop s4-short`, the restored directory to `disabled s4-short`, and
the initial directory to `slot_lan.py tamper`. Use `nginx s4-short`
independently. All VM work requires VM7_LOCK. Private logs are under
`workspace/private/diskroot6/` and reference the corresponding disposable
VM directories. No workstation network interface was created.

| Confirmed case | Result |
| --- | --- |
| lan | Installed Debian lighttpd 1.4.79-2 served the actual sample page on both ports with HTTP 200, 3,601 response bytes. Default off, conflict with an occupied listener returned errno 98 and no hole, second service refused, unpublish closed, adjacent subnet and router refused, home peer succeeded. Scheduled shutdown closed the port. 108 blocks and 23 flushes. |
| restore, disabled | Next boot verified the marker, started lighttpd and served the page without publish. Unpublish persisted. Third boot started closed. 57,405 and 57,251 blocks including copies, 26 and 27 flushes respectively. |
| nginx | Retained ARM64 nginx executable in a VM-only path served HTTP 200, 3,622 response bytes. This was not a fresh nginx package installation. Web-shell proxy variable present, apt refused there. A forged RAM-only unpublish opcode on the disk socket was refused with status 125. 105 blocks and 22 flushes. |
| tamper | Changed only L to l in a disposable checkpoint. The actual authenticated marker check refused with closed_match, measured 0 required 1. UFS command trace showed zero writes, blocks and flushes. Both virtual LUs compared unchanged. |
| stop2 | An incomplete request held open during an early stop gave two local listening or established sockets before stop and zero afterwards. Reconnect refused. The signed publish_live refusal prevented promotion, RO states 7/4/7, zero pending and denied. No clean-success claim for the interrupted trial. |

The first emergency test incorrectly required a remote FIN within three
seconds. Closing the filter also blocks teardown traffic. A remote client
can time out. The replacement checks live kernel socket states, control
removal, refusal of a new connection and the signed stop outcome.
Normal successful sessions reached phase 7, completion 7, released and
verified readback, and unchanged bytes outside native_data.

**Independent network review PASS_GO after one blocking fix.** On an
early stop the RAM parent formerly stopped servicing the close request.
A two-second acknowledgement wait exceeded the 1.5-second kill margin.
The parent now shuts the gate and acknowledges even a late close while
rejecting new opens. The reviewer confirmed the fix and held-stream
result. A stuck child can still miss the deadline. No extra watchdog time
or permission was added. The review covers the network change only.

## After S3

Run in this diskroot worktree with its existing private inputs. Use the
original completed lean directory, including station, task, result and
ACM evidence. A pasted summary or a stand-alone digest is insufficient.

```sh
cd workspace/public/src/platform/base_v2/diskroot
nice -n 18 python3 -B seal_short.py --dry-run
nice -n 18 python3 -B seal_short.py --s3-run "$S3_RUN"
```

The two commands are alternatives. Only the second can produce
`workspace/private/outputs/diskroot-s4-short/`. The
[builder](../../workspace/public/src/platform/base_v2/diskroot/seal_short.py)
locates this workspace's vm7.lock from the pinned harness. A different
override or existing output fails closed. It requires attended transfer,
the exact S3 AP, matching target and scope, healthy 30-minute station,
closed Android, physical route, signed soak and
[authenticated release](../../workspace/public/src/platform/base_v2/diskroot/slot_read.py)
for the installed image. The receipt binds the station boot, S2b nonce,
identity and inventory, counts, budgets and S3 post-map. It builds only
the short profile, retaining a private per-installation checkpoint key.
Keep that key for subsequent profiles.

The rehearsal uses a signed VM S3 receipt, a fresh synthetic key and boot,
and a modeled 45-second start through the phone decoder. A wrong
MAC, wrong boot, wrong nonce and modified data fail. The closed S2b
run was also refused as the wrong AP. The real post-S3 positive path
needs the actual receipt. No synthetic data can select a production output
through this CLI. Loader qualification and entry use the synthetic S4
board. Final packaging uses only the already qualified S3 loader in
temporary storage, reproducing the retained AP twice and replaying lean
preflight on captured inputs. This avoids making a flashable S4.
The real mode instead packages and rechecks the newly qualified short
board, prints its AP digest and stops. It performs no import or transfer.

An initial dry run took 362.5 s. A separate check caught the copied
station reader trying to load a soak decoder outside its original tree.
Receipt revalidation now runs in the parent between two fresh child
processes for loader qualification and packaging. The final one-command
rehearsal passed in **403.8 seconds**. Board and identity readback took
150.4 s. Loader and entry completed at 324.9 s. Allow about seven minutes
for the real build on this PC, as an estimate. The unsealed 22,701,739-byte
short initramfs contained 843 entries. All 20 loader placement and state
cases, 1,051 aligned copies, three exception-level entries and the 3,400 s
return budget replay passed. The synthetic board and logs remain private
under `workspace/private/diskroot5/preflight-73igrxbg/` and
`workspace/private/diskroot6/final.log`.
Budget extra time for lock contention. Wait for a successful completion
and station-fields.json. An interrupted build is not a delivery.

Only an approved run may use the new image. The
[lean damage-prevention rule](../operations/S22PLUS_LEAN_CONTRACT.md#damage-prevention)
still requires separate explicit approval for filesystem writes. Keep
the [short trial budget](S22PLUS_DISKROOT_S4_APT_H0_2026-12-24.md)
of one 1,800-second window, 1,048,576 written 4 KiB blocks including
filesystem overhead and 16,384 flushes. Include any intended HTTP
publication, later restoration of that choice and temporary web access
in the scope. No unattended trial or six-hour build follows automatically.

## Checks against the phone

The [earlier device matrix](S22PLUS_DISKROOT_S3_S4_H0_2026-12-24.md)
and [package checks](S22PLUS_DISKROOT_S4_APT_H0_2026-12-24.md) remain
applicable. No new exact SOC, sense length, transfer-size, instantaneous
window or timing equalities. The 100.01 percent incident, GOOD status with
additional sense and [S2 refusal](S22PLUS_DISKROOT_S2B_H0_2026-12-24.md)
are reasons to check actual inputs before adding another limit.

| Input and legal domain | Local policy, replay and refusal |
| --- | --- |
| [IPv4 CIDR, RFC 4632, August 2006](https://datatracker.ietf.org/doc/html/rfc4632/), prefix length 0–32 | server5 already requires the connected private /24. [Replay](../../workspace/public/src/platform/base_v2/diskroot/slot_lan.py) authenticated 24 BV21 route requests through closed run 27 and tested the associated station-recorded sources against the exact C predicate. All matched. The signed payload authenticates the boot, the PC records the source. Tested adjacent subnet, router, network and broadcast negatives. Native and AArch64 C builds. No S4 ioctl measurement exists on the phone. A missing lease, wrong prefix or mask is a publication refusal, expressed as lan_bind_filter or lan_lease with errno versus 0. No fixed phone address. |
| TCP port, unsigned 16 bits, zero reserved | Exhausted all 65,536 values in the PC parser and 256 wire bytes in C. Only 80 and 81 for named daemons. Numeric refusals show http_port, attempted number and allowed set. Including 2222, 8080, 8081, 18080, 47649 and 3143. Port 81 is a local HTTP choice. Binding conflict produced errno 98 versus 0 in QEMU. No live port probe. |
| Local credential and process identity | The backup has www-data UID 33. Require the exact foreground daemon PID and UID. This is an identity match, not a standard range for all Debian systems. A failed match reports daemon_peer 0 vs 1. Startup can span scheduler ticks. A failed start reports service_start and the wait status. No live service timing measurement. Four workers, eight new connections per second with burst eight, 30 s lifetime, one-second nft child alarm and two-second acknowledgement are resource choices. Gate timeout is gate_ack_ms 2000 vs 1999. Full queues and dropped firewall packets are not individually logged. |
| HTTP, TLS and DNS | CONNECT is more general than this policy. One lower-case ASCII hostname up to 253 bytes, labels up to 63, alphabetic final label of 2–63, one unfragmented visible ClientHello, public IPv4 and port 443 only. Malformed names yield web_host, invalid vs one public name. Relay reports the failed parser predicate or errno. Offline TLS-library and socket-pair tests covered both allowed hosts, crossed targets, missing names, wrong ports and truncation. No phone web login yet. |
| Health and receipt | [Replayed](../../workspace/public/src/platform/base_v2/diskroot/slot_replay.py) 122 real gauge and CPU rows from 25 and 27, all SOC raw inputs, both profiles and 24 authenticated route delays of 40,159–49,841 ms. Signed S2b and cold counts verified again. S3 elapsed and counters are bounded by the existing writer budget, never by a predicted exact duration. The phone has no S3 record yet. Replayed all three kernel budget fixtures and 78 UFS tests. Closure and AP mismatches are named, conflicting private identity values are suppressed. |

## External evidence and comparisons

Dates below are publication dates or version identifiers where available.
For undated references the date is retrieval on 2026-12-24 KST.
Source comparisons are to the retained 7.2.11 tree, config, archive or
the cited experiment. Nothing was downloaded for execution.

**Confirmed in local source or VM**

* [Linux network namespaces](https://man7.org/linux/man-pages/man7/network_namespaces.7.html),
  [veth](https://man7.org/linux/man-pages/man4/veth.4.html),
  [socket options](https://man7.org/linux/man-pages/man7/socket.7.html) and
  [UNIX peer credentials and descriptor passing](https://man7.org/linux/man-pages/man7/unix.7.html),
  retrieved 2026-12-24. Checked net/core/sock.c and net/unix/af_unix.c,
  NET_NS enabled and VETH modular. Actual interface binding, socket handoff,
  peer identity and peer traffic passed in the VM. No physical WLAN proof.
* [nftables named sets](https://wiki.nftables.org/wiki-nftables/index.php/Sets)
  and [Debian nftables manual](https://manpages.debian.org/bookworm/nftables/nftables.8.en.html),
  retrieved 2026-12-24. Local NF_TABLES_INET and NF_CONNTRACK built in,
  NFT_LIMIT modular. The actual ARM interpreter and filter loaded, replaced
  and flushed the set. [linux-next socket expression, commit 60f2c82e](https://kernel.googlesource.com/pub/scm/linux/kernel/git/next/linux-next/%2B/60f2c82ed20bde57c362e66f796cf9e0e38a6dbb/net/netfilter/nft_socket.c)
  is an alternative whose CONFIG_NFT_SOCKET is off here.
* [lighttpd socket binding](https://redmine.lighttpd.net/projects/1/wiki/Server_bindDetails)
  and [nginx control](https://nginx.org/en/docs/control.html), retrieved
  2026-12-24. Checked UNIX listeners in both VMs and nginx QUIT at stop.
  [systemd socket proxy, v251](https://www.freedesktop.org/software/systemd/man/251/systemd-socket-proxyd.html)
  is a precedent for socket-to-stream forwarding. No disk manager or
  new systemd dependency is required by the local implementation.
* [HTTP CONNECT, RFC 9110, June 2022](https://datatracker.ietf.org/doc/html/rfc9110#section-9.3.6)
  and [TLS server name, RFC 6066, January 2011](https://datatracker.ietf.org/doc/html/rfc6066#section-3)
  checked against the narrow parser and local ClientHello fixtures.
  [libcurl proxy variables](https://curl.se/libcurl/c/libcurl-env.html)
  and [Git proxy settings](https://git-scm.com/docs/git-config), retrieved
  2026-12-24, motivate the shell variable. Checked its installation in the
  VM only. The DNS syntax is deliberately narrower than
  [RFC 1035, November 1987](https://datatracker.ietf.org/doc/html/rfc1035#section-2.3.4).
  [Ports, RFC 6335, August 2011](https://datatracker.ietf.org/doc/html/rfc6335)
  provide field ranges, not reserved application authority.

**Plausible comparisons, no hardware transfer**

* [postmarketOS firewall proposal](https://gitlab.com/postmarketOS/pmaports/-/work_items/1024),
  [Mobian Wi-Fi SSH](https://wiki.debian.org/Mobian/How-to) and
  [Droidian SSH](https://docs.droidian.org/info/ssh/), retrieved
  2026-12-24. Default drop and explicitly selected transports are useful
  precedents. Compared with the server5 lease, SSH and USB split. No
  assumption that those distributions share the policy or kernel.
* [S20 FE r8q proposal, 2025-08-15](https://lists.openwall.net/linux-kernel/2025/08/15/1339),
  [LineageOS device data mirror](https://lineage-wiki.mainlining.org/devices/r8q/variant2/),
  retrieved 2026-12-24, and [S22 r0q, commit 11cf389c](https://git.zx2c4.com/wireguard-linux/commit/?id=11cf389c103f69d1170fbd70acbcc282cf03b748).
  Compared SM8250 r8q and SM8450 r0q DT sources with the g0q build. The
  initial S22 report covers display and USB. It does not establish this
  WLAN service. S20, Note20 and Tab S7/S8 port searches yielded no
  closer policy proof than the [prior vendor comparison](S22PLUS_WIFI_STOCK_COMPARE_H0_2026-12-23.md).
  The Note20 text mixed targets. The Tab S7 example used a vendor tree.
* [Android BCM4389 Kbuild, android-13.0.0_r0.74](https://android.googlesource.com/kernel/google-modules/wlan/bcmdhd/bcm4389/%2B/refs/tags/android-13.0.0_r0.74/Kbuild)
  is a different driver family from the mainline path. Checked against
  the [FYG8 vendor dependencies and PCIe study](S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md).
  Searches including lore.kernel.org and vendor errata did not establish
  an applicable silicon fix. The [wireless-next diagnostic proposal, 2026-09-13](https://lists.openwall.net/linux-kernel/2026/09/13/686)
  distinguishes firmware reasons on connection failure. Compared with
  the retained station diagnostics only. No diagnostic patch from the web
  was applied.

**Contradicted by local evidence**

* A successful loopback request or the [older installed lighttpd VM](S22PLUS_RESIDENT_APT_RETENTION_QEMU_2026-12-04.md)
  does not establish WLAN reachability. The new peer timed out before
  publication even with the slot running.
* A working USB path does not establish association. The main tree's
  2026-12-24 NCM carrier investigation placed run 26 before route
  permission and before opening USB networking. Keep the bounded single
  idle retry. No new guardian progress credit.
* A previous transfer does not establish sustained bandwidth. [Run 10](S22PLUS_WIFI_UNDER_LOAD_H0_2026-12-23.md)
  stalled during a bulk send before the CPU phase. Start with one small
  page. The caps bound concurrency and lifetime, not radio throughput.

## Useful later

* [Prior slot durability and rollback tests](S22PLUS_DISKROOT_S4_APT_H0_2026-12-24.md)
  for the first attended install and reboot.
* [Linux 7.2.11 station failure comparisons](S22PLUS_WIFI_COMPLETION_RECHECK_H0_2026-12-17.md)
  for a lost lease or delayed completion.
* [Existing L1 separation tests](S22PLUS_BASE_V2_L1_H0_2026-12-18.md)
  before extending the port list.

## Traps seen elsewhere

* [Asahi, November 2022](https://asahilinux.org/2022/11/november-2022-report/)
  reports Wi-Fi discovery racing firmware readiness. Compared with our
  startup ordering. No evidence of this particular fault on g0q.
* [Broadcom SDIO resume patch, 2019-09-25](https://lists.openwall.net/linux-kernel/2019/09/25/403)
  concerns loss of power across suspend. Our running PCIe service is
  different. Do not infer a fix or reset a live radio.
* The [earlier S22+ interpreter failure](S22PLUS_RESIDENT_APT_RETENTION_QEMU_2026-12-04.md)
  survived a version-only check. Test the shipped executable in its
  actual filesystem layout and use a peer outside the service namespace.
