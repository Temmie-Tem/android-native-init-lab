# S22+ FYG8 run 26 · USB carrier · 24 December 2026

**H0 PASS for the notification repair in QEMU. Run 26 stopped before the USB network was opened.** The first gap in the evidence is the Wi-Fi route request at the PC. A lost positive CONNECT cannot explain that ordering. For the next image take the startup diagnostics first. Keep the bounded NCM patch as a separate improvement. No change to server5, runner, grant, watchdog or return. No phone contact or new delivery.

## Confirmed on the PC and in the retained guest

I matched both private AP copies to run 26, found the kernel and Zstd archive in the BOOT member and matched the rebuilt cold init byte for byte to the embedded one. The kernel is the server4 Image. The init SHA-256 is `a1c139a07519d26011e59c2c827af2c643e6d2800bdc6d58528864c602c0325b`.

| KST, or guest uptime where marked | Run 25, successful | Run 26, cold check |
|---|---|---|
| PC registers cdc_ncm | 03:18:42.194 | 03:58:53.202 |
| NetworkManager unavailable | 03:18:42.211 | 03:58:53.220 |
| ModemManager ACM activity | 03:18:44.210–03:19:01.671 | 03:58:55.215–03:59:12.681 |
| Authenticated route request | Guest 41.195 s. Record saved 03:19:18.575 | No record, TimeoutError, empty station/network |
| Host carrier | 03:19:18.630 | None before removal at 03:59:35.813 |
| Guest console | usb-peer at 41.678 s | PID 1 status −1 at 47.079 s, end_request at 47.080 s |
| Original Android | Healthy | Healthy |

I joined completed lean results 1–26 to the historical kernel, NetworkManager and ModemManager journals on the bound **candidate** lane and followed the interface rename. The unit is the first candidate startup in each run. Exclude run 6 without transfer and run 9 without a gadget. Each of the 24 registrations entered unavailable and had ACM activity for 17.424–18.470 s. **1/24** lacked carrier. **0/23** with a recorded route permit lacked carrier. This measures the observed symptom, with no confirmed CONNECT loss.

Carrier followed registration by 35.254–45.223 s, median 36.436 s. It followed the route file timestamp by about 52–135 ms, median 71 ms. File mtime approximates the record write. It cannot measure wire latency. Run 4 lacked console text but has the station proof. Run 10's 49.841 s route request shows why a 47 s cutoff across images would be wrong. Older [no enumeration](S22PLUS_V2_USB_REGRESSION_H0_2026-12-16.md), [late registration](S22PLUS_MAINLINE_ML033_USB_COMPARISON_H0_2026-11-10.md) and [USB-first](S22PLUS_V2_EARLY_USB_02_RUN_2026-12-16.md) studies have different ordering.

## Why the timestamps matter

1. The cold build binds NCM plus ACM early. [Early ACM](../../workspace/public/src/platform/base_v2/acm_early/build_early.py) explicitly removes the initial usb0 configuration. The USB descriptor and even a down notification are possible while the guest netdev is closed.
2. At 32 s the observer starts filtered station setup. [pre_route](../../workspace/public/src/platform/base_v2/route.inc) waits for wireless interface setup, association, DHCP and route confirmation. It sends one authenticated BV2ROUTE datagram and waits up to 8 s for BV2ALLOW. The [host](../../workspace/public/src/scripts/revalidation/s22plus_early_station_v1.py) saves route-consumed.json **before** sending permission and before looking for NCM. A lost reply alone would leave this file.
3. Only after permission and platform readiness does the guest record progress and set usb0 IFF_UP. It then accepts the bound PC, checks the TLS relay acknowledgement and logs usb-peer. A missing marker alone cannot identify the failed step. The [host reader](../../workspace/public/src/scripts/revalidation/s22plus_mainline_access_v1.py) checks identity and driver. It never got to that code on run 26.
4. **Likely exit mechanism.** [Early feeding](../../workspace/public/src/platform/base_v2/acm_early/watchdog/early_wdt.inc) needs fresh completed progress. The last scheduled step before pre_route is at 32 s. If permission had arrived near 41 s, the observer would have posted fresh progress before waiting for USB. With no next step, the strict feed gap of less than 15 s expires near 47 s. PID 1 can break with its initial status of −1 and ask for Download. The guardian's end_request value 1 means POLLIN on that channel. The record does not contain the failed boot_tick predicate or last feed. A hardware watchdog bite is unsupported.
5. **Unproved.** The logs show PCIe start. They do not distinguish slow association, DHCP, a blocked station child or a missing UDP request. There is no interrupt packet trace. Both ACM probes finished before the normal positive notification. ModemManager alone is a poor discriminator.

## Next image only

Apply [ncm-preroute.patch](../../workspace/public/src/platform/base_v2/perf/ncm-preroute.patch) with zero fuzz to a fresh rendered board directory containing acm_note. It records station start, acknowledged steps 15–24, station exit, send, permission and USB open. Steps 18, 21 and 24 indicate association, lease validation and gateway/AP confirmation. A failed checked operation reports its name, measured result and expected value or exclusive limit without packet contents. No extra datagram, keepalive or wait. Leave the existing limits in place. If the next trace ends at association or DHCP, investigate that stage before changing USB or the feed policy. The last marker survives even if the observer never returns, provided ACM is captured.

For actual lost notification use [ncm-notify.patch](../../workspace/public/src/platform/base_v2/perf/ncm-notify.patch) after [the retained TX timer patch](../../workspace/public/src/platform/base_v2/perf/ncm-flush.patch) on 7.2.11. Update the future builder's post-patch source pin only for that candidate. Patched f_ncm.c SHA-256 is `0b37927387673b8972f3019efb9e0b4e1a00793d5f5cfef65a5fc678d708a159`. The current builder and AP remain unchanged.

| Path checked in our source | Finding |
|---|---|
| Gadget f_ncm.c 537–646, 859–930 and u_ether.c 617–630, 1177–1188 | One interrupt request carries SPEED then CONNECT using is_open. A busy request normally defers work until completion. Repeated notify resets the next state to SPEED. Alt 0 queues too early. Alt 1 already invokes open or close through gether_connect. The additional set_alt call is redundant. |
| Queue or completion error | The state advances before usb_ep_queue. Failure drops the count without retry. CONNECT may be gone. Reset or shutdown clears state. Other failed completions advance without replaying that packet. An indefinitely pending request cannot be reused safely. |
| Host cdc_ncm.c 1860–1906, usbnet.c 191–219, 938, 1979 | SPEED reports rates. NETWORK_CONNECTION drives carrier. A short SPEED sets a split flag so a following header can be interpreted as its continuation. A failed interrupt URB resubmission can stop polling. Resume restarts previously submitted polling. The VM used 7.2.11. The PC ran 7.0.0-48-generic. Its exact distro driver was not rebuilt. |
| Composite and DWC3 | f_acm has its own interrupt request and endpoint. EP0, scheduling and power are shared. DWC3 gadget.c 1989–2052 can refuse disconnected endpoints or defer queued work during transfer end, stall, wedge or delayed stop. Suspend can delay polling. No proof of any of these on run 26. |
| Candidate | Remove the stray set_alt notification. On open request a fresh pair around +2 and +6 s while the link has no new RX. Skip busy requests. Close clears the budget, alt zero clears the netdev and unbind drains work. RX is only a hint. No false carrier assertion, peer credit, UDC reset or interface cycle. A wedged endpoint, absent USB or failed Wi-Fi bootstrap still needs separate handling. |

## Checks and limits

[USB-IF NCM 1.1, 2025-04-03, §§7.4, 9.1–9.2](https://www.usb.org/sites/default/files/NCM11.pdf#page=80) describes our advertised 1.0 mode. Control uses alt 0. Data alt 0 is inactive and alt 1 selects data. A positive connection needs SPEED first. [CDC §6.3.1, 1999-01-19](https://cscott.net/usb_dev/data/devclass/usbcdc11.pdf#page=85) gives NETWORK_CONNECTION values 0 down and 1 up with zero payload. Checked against our CDC headers and f_ncm. SPEED has value 0, eight payload bytes, two unsigned little-endian 32-bit rates in bit/s. No measured-throughput or timing requirement was added. No raw phone notifications survive for a field-level replay.

Replayed the actual route verifier and sealed USB captures for all 23 permit records. The 96-byte requests span 40,159–49,841 ms against the private board interval [32,000, 85,000) ms. The relay expects 32 reply bytes before 90,000 ms. These are protocol limits. The board configures USB 2 high speed and the existing reader accepts 12 or 480 Mbit/s. All 23 reported 480. There is no new device admission check. The ARM64 diagnostic decision matched the original at all 23 request times with modeled replies, seven negative cases and both sides of the 90 s edge. Raw guest poll flags and reply times were unavailable.

Run `python3 -I -B tests/s22plus_ncm_notify.py` from the worktree root. [Fixture](../../tests/s22plus_ncm_notify.c) and [builder](../../tests/s22plus_ncm_notify.py) use nice, up to three make jobs, vm.lock and one timeout-bounded ARM64 guest at a time. Both sides of dummy_hcd run inside QEMU. The real gadget function has a VM-only registration name. The cdc_ncm test hook discards positive CONNECT **after** the USB transfer. ACM stays open. No external NIC or block drive. The unrenamed driver also compiled for the FYG8 configuration.

| VM case | Result from guest IFF_UP |
|---|---|
| Before guest up | No positive notification with composite enumerated |
| Existing timer only, lose first CONNECT | No carrier over 8.1 s |
| Patched, lose zero / one / two | Carrier at 4 / 2,020 / 6,292 ms |
| Suppress every positive | Exactly three positives attempted, still down |
| Unbind at 500 ms with pending work | Released cleanly, observed another 2.6 s |
| Host starts polling after 2.6 s | Carrier at 2,635 ms |

All seven VM cases passed. These times describe this VM only. Private replay, object, diagnostic and matrix logs are in `workspace/private/scratch/ncm26/`. Physical DWC3 behavior and detached boot remain unproved.

## Detached study

Use a distinct study and signed transcript. Decide the permitted transport before boot. Never downgrade on a timeout. For a first USB-independent trial keep the bound PC's one-time route permit and move authenticated STA1, boot binding, time, permit, sample pulls and finish to the verified WLAN peer. Keep LAN filtering, nonce freshness, counters, expiry, battery, thermal stops and the independent armed return. Make USB optional for startup, health and finish. Credit WLAN samples under their own policy and never synthesize USB receipts. Leave the physical recovery cable in place for that trial. Preserve the ordinary two-link study exactly.

Today early console setup requires UDC readiness. The runner expects NCM and USB TLS. The wire requires an initial permit and authenticated USB samples within 330 s even on server5. A separate WLAN observer or a reviewed autonomous local policy is needed to remove the PC too. A charger-only phone cannot restore its original BOOT through the current PC Download path. Qualify independent recovery and an independent diagnostic channel first.

## Useful later

- [Upstream 597d3babb587](https://git.kernel.org/linus/597d3babb58720a2fe231138f33808e3aae6597f) and the [2026-10-23 LPM discussion](https://lists.openwall.net/linux-kernel/2026/10/23/1103) explain redundant set_alt traffic and pending IN data on DWC3. Checked against the local deletion. No LPM measurement on this phone.
- [linux-next 5358248961ae](https://kernel.googlesource.com/pub/scm/linux/kernel/git/next/linux-next/%2B/5358248961ae23f7253d010ddfde1cfd2556ce22/drivers/usb/gadget/function/f_ncm.c) and [Android MSM 77e0626141ba](https://android.googlesource.com/kernel/msm/%2B/77e0626141baac15ca305c039c7b1eb42eb9600d/drivers/usb/gadget/function/f_ncm.c) also discuss delayed host polling. Compared with our notification sequence only.
- [DWC3 tracing, checked 2026-12-24](https://www.kernel.org/doc/html/latest/driver-api/usb/dwc3.html) suggests a future bounded endpoint trace. Local event tracing is compiled in. Retain only event, endpoint role, status and time.

## Traps seen elsewhere

- **Contradicted here.** The Linux 7.4 [busy TX fix 78585f90feb3](https://git.kernel.org/linus/78585f90feb3bbaf3b1c642294c8c47e451dc3cf) forwards the bulk NTB flush timer. The retained patch rearms a relative soft timer. Checked both against ncm_tx_timeout. Neither sends interrupt CONNECT.
- **Plausible, unproved.** A pending SPEED can delay low power entry. Cycling the host NIC may rearm its interrupt URB but cannot complete a missing Wi-Fi permit. Rebinding the composite would disrupt the independent console. The [earlier replug experiment](S22PLUS_MAINLINE_MAX77705_USB_RUN_2026-11-25.md) also cautions against inferring switch causation.
- [ModemManager port detection, checked 2026-12-24](https://modemmanager.org/docs/modemmanager/port-and-device-detection/) explains TTY probing. The PC journal confirms overlapping probes in good and failed boots. A matching time alone cannot implicate ACM.
- **No transferable erratum.** Searches of lore, postmarketOS, LineageOS, Asahi, vendor and mainline SM8250/SM8450 work across S20, S20 FE, Note20, Tab S7, S22 and Tab S8 yielded no matched FYG8 trace of this failure.
