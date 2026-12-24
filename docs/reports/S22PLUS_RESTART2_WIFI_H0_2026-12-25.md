# S22+ FYG8 · Wi-Fi across a warm restart · 25 December 2026

**H0. Restart1's progress deadline can end a healthy connection.** QEMU reproduced the phone signature with a valid request and a silent owner. Restart2 reached pinned rescue SSH under the same delay. The exact second-boot radio state on either phone run remains unknown.

## Operator card

- Import `workspace/private/outputs/restart2` from this worktree. AP SHA-256 `fccbc054dbbb95053b9d0fa234111bebb20feb3b594a38e6e17c057a7e872bf8`.
- Same [restart1 trial and intervention procedure](S22PLUS_RESTART_TRIALS_H0_2026-12-24.md), Linux 7.3.11, fresh station identity, RAM only. No storage driver or writer. [Lean](../operations/S22PLUS_LEAN_CONTRACT.md) attended BOOT-only with matching authority and operator acceptance of the deliberate restart. No storage approval. No live import or phone action here.
- After merge, from main run the following **import only**.

```sh
python3 workspace/private/tools/lean/import_delivery.py ../android-native-init-lab-superspeed/workspace/private/outputs/restart2 restart2 60
```

Allow 6–7 minutes to Download, reserve 47 minutes plus setup. Stay present with ≥60% battery, known cable and port, awake PC on the same LAN, verified stock return and physical Download access. The first boot still needs the PC. Rescue needs no second PC reply. The trial still uses a cable and bounded rescue. Indefinite service without a PC remains untested. Expect signed USB and WLAN contacts, `verified_feed`, `disconnect_rc value=0` and one neutral reboot. Check for a new boot tag and a dark panel. At `local_ssh` try the seeded key with host pinning on WLAN port 2222. No second permit. Expect armed Download after 120 s of rescue or earlier on failure. Login cannot extend it. Require healthy Android and original BOOT separately. No unattended operation or repeat on uncertainty.

## Reconstruction

I checked the merged [trial generator](../../workspace/public/src/platform/base_v2/restart_trials/render.py), retained board source and embedded station, [PID 1 feeding](../../workspace/public/src/platform/base_v2/acm_early/watchdog/early_wdt.inc), and the [one-shot owner](../../workspace/public/src/scripts/revalidation/s22plus_early_station_v1.py) against both complete retained ACM captures and signed primary challenges. Times below are per-boot uptime in seconds.

| Confirmed | restart1 | stall1 |
|---|---:|---:|
| BCM4389/3 firmware on first → second | 33.445 → 33.510 | 33.552 → 33.518 |
| Second CRNG ready | 33.782 | 33.758 |
| First authenticated request → USB peer | 40.831 → 41.267 | 40.618 → 41.059 |
| First service → restart request or withholding | 61.106 → 141.057 | 61.158 → 140.914 |
| Second PID 1 status −1 → end_request | 47.067 → 47.068 | 47.072 → 47.072 |
| If the first request timing repeated, silent poll would finish | 48.831 | 48.618 |

Both have changed tags, no second reply-length record, no service proof on re-entry, zero probe history at stop and healthy Android closure. The 47.067657 s printk carries uptime 47065 ms. The station results were NO_PROOF and BOTH_LOST respectively. `end_request=1` is POLLIN on the guardian's return channel. PID 1 still has its initial wait status. It says nothing about a radio rejection or a hardware watchdog bite.

**Most likely.** The last planned feed opportunity is the 32 s floor. Old `pre_route` gave no progress for loading, association, DHCP, gateway or sending. PID 1 checks every ~50 ms. A feed gap ≥15 s fails `in_window` near 47 s and PID 1 requests Download. The owner persists permission before replying once. The next boot expects silence. A request after ~39 s plus the full 8 s wait collides with that guard. Only after poll returns does the old code log reply length and credit progress. The 45-poll interface and association loops, DHCP's four 3 s tries with ~16 s parent wait, 5 s echo and 85/90 s station/permit ceilings do not guarantee that much time.

**Ranked alternatives.** The retained phone records lack the final ping time, failing predicate, second route send, AP trace, AKM, PMF, DHCP and supplicant events. They cannot locate a failed radio step. Another failed early safety check remains possible.

1. A stale AP association, scan delay or PMF SA Query/comeback could add seconds. Both reset styles lost the station. The station profile allows WPA-PSK and SAE with optional PMF. [Earlier FYG8 work](S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md) saw WPA2-PSK. No evidence selects WPA3 or status 30 here.
2. A lease delay, gateway loss or lost datagram also fits. DHCP starts afresh and still checks router, server, subnet and local address. There is no proof of a lease conflict.
3. Firmware residue is possible. Matching firmware startup and the same nonfatal warnings on successful boots weigh against a load failure. Run 32's six hours without drops and the [older RX stall](S22PLUS_WIFI_STOCK_COMPARE_H0_2026-12-23.md) do not establish warm behavior.
4. Entropy starvation at a normal request time is contradicted by both CRNG timestamps. A failed nonblocking nonce read would return early. A missing USB carrier is downstream. [Run 26](S22PLUS_NCM_CARRIER_H0_2026-12-24.md) also stopped at 47.079 s with no established cause.

## Small change and evidence

- Only the ordered, acknowledged milestones 16 (interface), 18 (secure match), 22 (lease applied) and 24 (gateway and AP recheck) now publish progress. Each can earn at most one PID 1 feed if newer and under 500 ms old. No credit for polls, elapsed time or attempts. `route_sent` reports local send only. Same single datagram, nonce, 32-byte answer and 8 s wait. Silence permits local rescue only.
- [Association](../../workspace/public/src/platform/base_v2/restart_trials/association.sh) keeps all match checks. After failed polls 4 and 10 (~3 and ~9 s), request reassociation only if a successful status query shows exactly one DISCONNECTED or INACTIVE state. The supplicant manages scanning and handshakes. A failed or uncertain command ends bootstrap without replay. One `wifi_match` line on match, refusal or poll 12 records poll and request counts, local result and last numeric reject status and disconnect reason independently. NA means unavailable at snapshot. For example, the synthetic parser test gave `status_code=30 reason=3`. These can describe different events. The 16-bit fields span 0–65535 including reserved codes (checked against local 7.3.11 frame types). No code gates admission. Earlier interface stalls can precede this line.
- [Leave](../../workspace/public/src/platform/base_v2/restart_trials/leave.inc) suppresses repair and sends one local DISCONNECT after the verified feed. Require a local OK acknowledgement with a 150 ms poll or take armed Download. This confirms command processing only. Recheck the existing 75 to <82 s action window at guardian dispatch. The 105 s startup, 165 s promotion, 260 s guardian and <265 s final dispatch bounds remain. Hardware reset and physical return still need observation.
- Independent review passed the watchdog and return source. Board source manifest SHA-256 `21be19777a4591a40f9f90c0f0fcd8ff51cc9821a065a57c17e2ae9f57b273f6`. Replayed recorded effect ages 79951/79756 ms, feed ages 211/0 ms and last temperatures through the compiled predicate with other inputs simulated. 81999 ms passed and 82000 failed. All 14 named refusals and 95 host lean tests passed. BusyBox tests exercised both retry slots, busy states, failed and missing replies and numeric redaction.
- ARM64 static init, same Image/DTB, 20 loader cases, 1,051 copies, EL1/2 entry and EL3 refusal passed. Duplicate packages matched. All 818 archive members checked. Only init, network/station, five identity members and enrollment changed from server5-73. Lean reader and isolated main importer passed with a 1,900 s return budget.

| Diskless QEMU test | Observed result |
|---|---|
| Old code, 7 s added to model phone latency, host verifies then stays silent | Request 40.779, PID 1 −1, end_request 47.091, armed Download 47.094. No reply-length line |
| Restart2, same delay, two 7.3.11 boots | First request 40.929, reboot 141.157. Second send 40.616, owner refused reuse, silence through 48.625, local SSH 63.805, pinned login passed. Rescue lasted 120.000 s. Armed Download at 183.959, zero watchdog stops |
| Link unavailable on re-entry | Virtio matched synthetically, no lease or local SSH. Coordinator exited. Armed Download 51.585, eight early feeds and zero stops |
| [Real hostapd and two hwsim radios](../../tests/s22plus_restart2_wifi.py) | WPA2 and required AP PMF. Suppress delivery of the first leave, restart the STA at the same address, verify the AP still holds an authorized protected entry. Rejoined with DHCP and echo in ~7 s. AP disabled then enabled after 5 s, ~10 s to echo with one retry. Both local disconnects acknowledged and both AP entries removed. No reject code exposed |

The 7.3.11 VM uses virtio and substitutes for the absent supplicant. The fast run reached Download at 186.737 s. Its VM wrapper skipped sleep. The delayed tests used actual BusyBox sleep. The separate radio VM uses the delivery’s exact BusyBox, wpa_cli and wpa_supplicant binaries and the retained 7.2.11 [test modules](../../workspace/public/src/platform/base_v2/detached_h0/radios.sh), virtual fast TX disabled, synthetic credentials and a fixture lease. Neither exercises BCM4389 firmware.

Kept 152 MiB privately including the delivery, generated board sources, configuration, System.map, logs and receipts. Removed duplicate inputs, VM images and objects.

## Useful later

External leads checked 25 December 2026. [Hostap control commands](https://w1.fi/wpa_supplicant/devel/ctrl_iface_page.html) match retained 2.10 ctrl_iface.c and wpa_supplicant.c. DISCONNECT requests leaving reason 3. [Linux wireless simulation](https://wireless.docs.kernel.org/en/latest/en/users/drivers/mac80211_hwsim.html) matched the guest. [January 2024 comeback proposal](https://lists.infradead.org/pipermail/hostap/2024-January/042238.html) describes temporary rejection 30. Confirmed the enum locally, no phone observation. Collect AP-side timestamps next if stage 18 stalls.

## Traps seen elsewhere

[Wireless-next 42aa76b3fd92](https://git.zx2c4.com/wireguard-linux/commit/drivers/net/wireless/broadcom/brcm80211?id=42aa76b3fd9278a8504dbfaf0a449993104d2a48) describes diagnostic loss. Local 7.3.11 brcmf_bss_connect_done maps failures to status 16. Check [cfg80211](https://docs.kernel.org/next/driver-api/80211/cfg80211.html) before treating it as an AP reply. [Vendor BCM4389 de86f6ec](https://android.googlesource.com/kernel/google-modules/wlan/bcmdhd/bcm4389/%2B/de86f6ec77fd3ea86aba02b8c045a4f9fac69732/wl_cfg80211.c) has separate disconnect handling. [Asahi, January 2024](https://asahilinux.org/2024/01/fedora-asahi-new/) warns of chip and firmware differences. Compared with local brcmfmac only. No matching FYG8 restart fix established from lore, postmarketOS, LineageOS, S20/FE, Note20, Tab S7/S8, other S22 ports or public errata.
