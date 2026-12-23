# S22+ watchdog v2 history, December 18, 2026

Historical evidence only. No activation, transfer of authority or replay.
Each excerpt is verbatim from `ef0455ae1167a827cfe95e656779be5ec78c0357`. Paths, links and
line references inside the fences use the original source context.

## D 3531–3602

`docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md` at lines 3531–3602, source SHA-256 `62730aeab803b0dd65480829209e1298d8b9ca97ae8e64435c23dc4fb81892b9`

````markdown
### S22+ watchdog auto-recovery qualification

Two independently qualified SM-S906N/g0q/FYG8 mainline RAM candidates, W12 then W3, may each run once under a fresh 2100-second attended grant, to qualify automatic recovery from a hung candidate kernel. Both use the retained base1 kernel source with the SMP v1 configuration plus only `CONFIG_GUNYAH_WATCHDOG=m` (forced command line unchanged, including `panic=0`), the SMP v1 initial DTB, and the native-data backup board's coordinator and guardian (Download request at boot time 825 s, never after 840 s; immediate Download when the session ends earlier). They have no UFS access, no installed tree, no SSH or HTTP service. They load the closed drain run's WLAN station modules and Wi-Fi lease, then two experiment modules: one that, only on the bound image and the FYG8 vendor-hypervisor UID, reads raw Gunyah watchdog status and registers the upstream watchdog device, and the upstream Gunyah watchdog driver. W3 adds one stall module.

Every boot starts with its experiment closed. After joining the Wi-Fi lease and before 110 s, the coordinator sends one authenticated switch-permission request (HMAC, fresh boot ID, image binding, nonce) to the original host owner. The owner durably records every authenticated request and publishes the single switch consumption before replying; every later request, a stop, an expired window or a host reboot is denied. Only the permitted boot performs the adopted single MAX77705 COM_USB route write and starts the USB NCM gadget. Over mutual TLS 1.3 with pinned certificates the owner then durably consumes the single experiment permit, bound to the same boot ID, image binding and challenge, before allowing it. A boot without both permits loads no experiment module and requests its Download return at once. Each host progress acknowledgement is recorded before it is sent. A candidate re-entry after a reset is therefore expected and is not a second operation.

W12, after its permits: verifies disabled status, binds and identifies the device, opens it with a 32-second timeout and magic close, sends 14 keepalives 5 seconds apart, each only after the host acknowledges that step and each followed by an enabled-status check, closes with the magic character, verifies disabled status, waits 33 seconds without pings, verifies disabled status again and requests its normal Download return. W3, after its permits: arms as W12, sends 3 acknowledged keepalives, and after the host has durably recorded the fault-entry marker and acknowledged it, loads the stall module from a child pinned to the highest-numbered CPU. The module disables interrupts in a RAM-only loop on that CPU. The watchdog stays open and no further keepalive is sent. If no reset occurs within 120 seconds, or the stall returns, W3 magic-closes and returns normally. No storage write, other module, panel, other power-rail or clock change is authorized in either candidate.

The runner's automatic original-A return is not gated on a confirmed disarm. A reset request pending from the previous boot could at worst interrupt the original BOOT write. That state is recoverable by physical-key Download and a repeated original transfer, and P437 has already shown a watchdog bite followed by physical-key Download, original BOOT restore and healthy Android. Such a case is recorded as automatic recovery exhausted and recovered by the original attended owner.

W3 qualifies only if, after the stall, the handset returns to fresh rooted original-A Android health with one candidate transfer, one original-A transfer and the operator confirming no key, cable or power action. Without an independent reset witness the result is recorded as a hands-off return after an induced stall, with the reset cause unproved. Landing in an upload/RDX screen, a non-enumerating Download or any needed physical action fails W3 and keeps attended F1. A bus fault or hang on these boots is otherwise resolved by the original recovery owner, including attended physical Download recovery. W3 runs only after W12 has closed, and its delivery is re-sealed with the closed W12 run as predecessor.

#### One attended W12 r2 successor

After the first W12 closed NO_PROOF with one candidate BOOT transfer, one original BOOT transfer and healthy rooted Android (closure SHA-256 `882b88415a342db21e6d62543f30a24d72e937dac66f3129fb72831d221e3754`), one separately prepared and qualified W12 successor may run on this same SM-S906N/g0q/FYG8. Bind the unchanged W12 r2 AP `ad77b466fa02e5a59d15a71355d82ec03cc4b8c5ee1ca7047ecfee826221998d`, this predecessor, a new immutable task and a fresh one-operation 2100-second attended grant to its sole owner `workspace/private/outputs/s22plus-wdt-attended-h0-20261212-1`. Preserve the consumed first W12 and the December 9 readiness-only owner, its approval and its journal. No effect or approval transfers from either owner.

Only on this successor, before receiving the switch permit, the handset may send a fresh authenticated request on a communications error, including a missing or unauthenticated reply. Each attempt uses a new nonce and current guest time, starts before 105 seconds of guest uptime and uses a three-second receive timeout. After an error the handset waits one second before retrying. An authenticated denial ends the exchange. Only an authenticated grant received before guest time 119 seconds admits the existing route operation. The original host owner retains its authentication, time window, same-host checks and single durable switch consumption before reply. A lost grant response cannot authorize another switch permit. The separately consumed same-boot TLS experiment permit, original W12 watchdog sequence, return owner, budgets, health requirements and all other boundaries above continue to apply. This successor expires on consumption or grant expiry. W3 and autonomous sessions gain no additional attempt or retry authority from this paragraph.

#### One attended W12 r3 host-interface successor

After the W12 r2 owner closed NO_PROOF with one candidate BOOT transfer, one original BOOT transfer and verified healthy rooted FYG8 (closure SHA-256 `ee4dfcb043ef387ad8f05c0f718aa14ef6a6a4d51d66050dae64e888bd066815`), one newly qualified W12 r3 candidate may run once on the same SM-S906N/g0q/FYG8. Its only owner is `workspace/private/outputs/s22plus-wdt-lan-r3-attended-h0-20261212-1`. Bind AP `08599b4c4f8ad504d57c49404487f75f6722f8012b300ddb6f2f5a76f92f13bb`, delivery `f46d1c99307b8b6de0297c8eb590ca6e449651dae4f3bc68eb5cde5311e52e91`, the r2 closure and the new immutable task to a fresh explicit 2100-second, one-operation attended grant. Both prior W12 transfers and all prior approvals remain consumed.

The r3 delivery uses the same handset code, kernel, DTB, modules, host LAN address and interface name as r2, with fresh per-candidate credentials and image binding. The independently reviewed host preflight checks that the named interface resolves to the current ifindex sealed in this delivery before departure and before candidate transfer. Keep this check on the candidate path and the collector. Original-A recovery remains available under its existing owner even if the host interface disappears. The same bounded r2 switch-request retries, one durable switch consumption, one same-boot experiment permit, W12 arm/14 keepalives/disarm/33-second observation, return budgets and final original-A health apply. Physical Download recovery and attendance through healthy return are required. The r2 stopped-owner recovery is a usable fallback; it supplies no evidence of automatic recovery. This grant expires at consumption or deadline. This addition gives W3 and autonomous sessions no extra scope.

#### One attended W12 r4 station loader successor

After W12 r3 closed NO_PROOF with one candidate and one original BOOT transfer and healthy rooted FYG8 (closure SHA-256 `bf1fdf2e6b44594db9964b7f378c0cfeb16866e22ccf0f540787aadc12ca4f99`), one newly qualified W12 r4 may run on the same SM-S906N/g0q/FYG8. Only `workspace/private/outputs/s22plus-wdt-station-r4-attended-h0-20261212-1` may own it. Bind AP `6c5db5c149cddfa33050d0768b4f3f3429736e49bd8112438ac781316d36c4a3`, delivery `7275334e497b56e6ec2edc35010ced2b5321e1c15bc37f8c6cf4965efc1b233e`, this predecessor and the immutable new task to one fresh explicit 2100-second, one-operation attended grant. The grant expires on consumption or deadline. All earlier runs and approvals remain consumed.

The r4 RAM root adds only the donor's `/lib` directory and `/lib/ld-linux-aarch64.so.1` link to `/run/net/lib/ld-linux-aarch64.so.1`, alongside fresh credentials and image binding. Retain r3's exact station tree, executables, modules, kernel, DTB, LAN plan, host interface checks, bounded r2 request retries, one durable switch permission, one same-boot experiment permit, W12 arm, 14 keepalives, disarm, 33-second check, all deadlines and original-A recovery through fresh rooted health. The operator must remain present and able to enter physical Download through that return. A received Wi-Fi request alone proves no experiment action. This scope adds no authority for W3 or autonomous operation.

#### One attended W12 r5 status successor

After W12 r4 closed NO_PROOF with one candidate and one original BOOT transfer and healthy rooted FYG8 (closure SHA-256 `84ddfb8848a3dacbabd823875e52a5104bd87b2ffc5fa84be82d26594c6720f3`), one newly qualified W12 r5 may run on the same SM-S906N/g0q/FYG8. Only `workspace/private/outputs/s22plus-wdt-status-lan-attended-h0-20261213-1` may own it. Bind AP `493be8c39557c0a4bc085152210dae412be2fefd0f042ce3752a93a53d0fdebc`, delivery `09e77a5adc21bd315acf73ff93563f70f64d5b4eacc0bfc146040098db3cbcd5`, this predecessor and the immutable new task to one fresh explicit 2100-second, one-operation attended grant. The grant expires on consumption or deadline. All earlier runs and approvals remain consumed.

The December 12 r5 preparation (task SHA-256 dd96f3521519eb833637f0aef429df0e073f05d070d378bbba3c66711321270b) ended at read-only preflight without approval, grant or dispatch. It is superseded and ineligible. Its replacement is the sole r5 preparation for the same untransferred AP. The only LAN change permitted is the measured PC interface index from 2 to 5 on the same MAC-derived interface name and host address with the same prefix. Keep the exact index checks at preflight, departure, transfer and collection.

Retain r4's kernel, DTB, modules, station, remaining LAN plan and interface checks, request bounds, single durable switch and same-boot experiment permits, host acknowledgements, 14 keepalives, magic close, disabled checks before and after the 33-second dwell, deadlines, original-A recovery and fresh rooted health. The operator must remain present and able to enter physical Download through that return. The RAM coordinator and TLS relay carry fixed same-boot W12DIAG1 records with fresh credentials and binding. With the bound 32/32-second driver and verified 32-second timeout only, each successful ping needs STATUS return 0, flags exactly 1 or 0x80000001, age and ping-through-sample time each below 1000 ms and less than 15000 ms from the preceding ping start or initial open start. Disabled samples still require return and flags both zero. A complete ordered transcript and authenticated completion are required for success. These records authorize no effect. W3 and autonomous operation remain excluded.

#### One attended W12 conduit observation

Only after the W12 r5 NO_PROOF closure 788a0f0d6e96b980c6e71110b27a0df97703f5ed2808c843ed0b7a9a0e100f8c with one transfer each of candidate and original BOOT and healthy rooted SM-S906N/g0q/FYG8, the sole owner workspace/private/outputs/s22plus-wdt-conduit-attended-h0-20261213-1 may run AP d618943026952109b193081b291919ce67827c4888090f7c5f27232dc82c4e11, delivery 89bbd67b827449466e11f1359968bb9bd21e6c453b99e35b444cd5b7fd665056, once with a new explicit 2100-second, one-operation attended approval for that exact task. The previous operation and approval stay consumed. The operator remains present and able to enter physical Download until the original Android BOOT is restored and fresh rooted health verified. The single-use scope expires at consumption or deadline.

Use the r5 kernel, DTB, station and LAN plan, interface checks, bounded request retries, one durable switch permission and its single USB route write, one same-boot TLS permit and only the first durable progress acknowledgement with fresh credentials and binding. The RAM coordinator may load only the observation module after those permits, in addition to unchanged station setup. This module reads the cached SMCCC version and conduit and the PSCI device-tree method. It issues no firmware call and never registers or opens a watchdog. No watchdog driver, stall module, media access or additional write is admitted. Retain the r5 guardian, deadlines, normal Download return and original-A recovery. Three bound records and W12PATH1 can establish only AUTHENTICATED_W12_CONDUIT_ONLY. This is a permanent distinction from a watchdog qualification. No returned value permits further action. The diagnostic neither qualifies W12 nor enables W3 or an autonomous session.

#### One attended W12 guest snapshot

After the consumed conduit observation 80e4657aed75b5579563e8422961d00754bdbe6d2cd2126ab7d215011e68083c and healthy original Android return, only workspace/private/outputs/s22plus-wdt-snapshot-attended-h0-20261213-1 may transfer AP c96857304fc3fa7a67d046b8b4e480e8b3dea7444ece9bfa4e9a91771d7a1238, delivery 9d3b1fea51e02bcb213fb2c7dbf098afac2f35b953906b3ec62e7c877344c12a, once on the bound SM-S906N/g0q/FYG8. Require a new explicit 2100-second, one-operation attended approval for the exact task. The operator remains present and able to enter physical Download through restoration and fresh rooted health. Prior approvals remain consumed. The single-use scope expires at consumption or deadline.

Retain the conduit image's kernel, DTB, station, LAN plan and interface checks, bounded retries, guardian, deadlines, normal Download return and original-A recovery. Require fresh credentials and binding, one durable switch permission for the single USB route write, one same-boot TLS permit and step 00. Only then may the RAM coordinator load the fixed snapshot module once. Require exact board and release, enabled PSCI smc, cached SMCCC 1.0 with NONE and exactly CPUs 0 through 7 online. In order on those CPUs, allow one vendor-hypervisor UID query each using the kernel SMC wrapper. Only after eight exact FYG8 UID matches may it read STATUS once on each CPU in the same order. Stop sampling at the first mismatch, error, enabled, expired or unknown flag. No registration, watchdog open, driver load, control, ping, timeout change, stall, media access or further write is admitted by this diagnostic. Eleven bound observations and W12SNAP1 may establish only AUTHENTICATED_W12_DISABLED_SNAPSHOT. This result gives no authority for another action. W12 arm qualification, W3 and unattended sessions remain closed.

#### One attended W12 lifecycle successor

Only after the W12 disabled snapshot closure de7bce5768122f90785e8764bb636b49b7d8f112bcd5c6c25236949f43191e6b with healthy rooted SM-S906N/g0q/FYG8 and exactly one candidate and one original BOOT transfer, the sole owner workspace/private/outputs/s22plus-wdt-lifecycle-attended-h0-20261213-1 may run AP 573268c4ddca75a9e7b476fd4093702240128828f0d54838220015001eb9e818, delivery b165b8afa945716a6f3f9452972b79bbe3570890d6195cebeaac3aded100a511, once. Require a fresh explicit 2100-second, one-operation attended approval for this exact new task. The operator remains present and able to enter physical Download through verified original Android return and fresh rooted health. Previous tasks and approvals stay consumed. The single-use scope expires at consumption or deadline.

Use the preceding snapshot's kernel, DTB, station and LAN plan. Keep its interface checks, bounded retries, one durable switch permission for the single USB route write and same-boot TLS permit with fresh keys and binding. Only after those permits and the first progress acknowledgement may the new registrar load. Require the snapshot board, release, active PSCI smc, cached SMCCC 1.0 with NONE, exactly CPUs 0 through 7 online under the hotplug read lock, one fixed UID query per CPU and all eight exact FYG8 matches before a STATUS query on each CPU. The first mismatch, error or nonzero flags ends admission. Register the platform device only after both passes. Require the complete WREG2 masks and disabled result, then fresh disabled STATUS before loading the pinned r5 driver. Its probe may check status and request stop before device registration. Confirm the device and a fresh disabled state again before open.

Apply the W12 procedure and r5 timing and status rules above. This permits the driver's normal start sequence including its initial stop request and equal 32-second settings, 14 explicit keepalives at the acknowledged steps and the normal keepalive implicit in the magic close write. Attempt magic close and release on every path after a successful open. Success requires all 42 ordered same-boot W12DIAG1 observations, disabled immediately after close and after 33 seconds without pings, and authenticated W12DONE1. Retain the guardian, existing deadlines, immediate normal Download return, original-A recovery even without a confirmed disarm, no replay and final rooted health. A pending reset can interrupt return and require physical Download. No stall, other experiment, media access, W3 or unattended session is authorized.

#### One attended W3 stall and return trial

Only after the consumed W12 lifecycle closure 1ad6931fd9510476ece93f51f2c34d904f558d01e1867b0d3ac175840d015577 and its complete verified arm, ping, disarm and rooted original-A health evidence may workspace/private/outputs/s22plus-wdt-w3-attended-h0-20261213-1 run AP 2d6c11ac02b41fbbfc4589b973659b87d33933a90ec5e84c4f88f0210c0c4643 with delivery 5888b547d197a85165d626649712fcdcadd199bc2f3a29388278fe5ec7bda3fd on the exact SM-S906N/g0q/FYG8. This is the sole enrolled W3 owner. Require one new exact explicit 2100-second, one-operation attended approval. The operator must be able to enter physical Download and remain present through verified original Android return. Expire on consumption or deadline. No replay of earlier tasks, approvals, candidate transfers or uncertain effects.

Retain the lifecycle kernel, DTB, registrar, driver, station, LAN plan, interface checks, authenticated bounded retries, one durable switch permission and its single USB route write, same-boot TLS permit and fresh keys. Apply the W12 lifecycle CPU, registration, probe stop, open, identity, 32-second, timing and fresh status checks to exactly three acknowledged keepalives on CPU 0. Require all 16 ordered observations before the durable fault marker and its ACK. A fresh active reading after ACK must still be within 1000 ms of the final ping. The child drops its watchdog file reference, checks affinity on CPU 7 and reports readiness within the same limit before attempting the single pinned RAM-only stall. The parent retains the descriptor without another ping while the child remains pending. Retain magic close with its implicit keepalive and release on abort, child return or the 120-second fallback. Preserve the guardian, deadlines, normal Download return, original-A recovery and fresh rooted health. A stall or pending reset may require physical Download recovery. No other experiment, installed media access or additional write is admitted.

AUTHENTICATED_W3_PENDING_REENTRY_REFUSED requires 19 context-bound records including fresh post-ACK status, child readiness, a parent pending-child observation and the W3ENTRY1 terminal, followed by denial of a distinct authenticated re-entry boot. This proves neither the reset cause nor a hands-off return by itself. Qualifying W3 further requires automatic Download observation, automatic original-A dispatch, healthy return with one transfer each and the operator's explicit post-run confirmation of no key, cable or power action and no Upload or RDX screen. Record only the actual confirmation against this exact closure in operator-hands-off.json. A missing confirmation or manual recovery cannot qualify unattended work. No session is granted here.

#### One attended W3 USB diagnostic successor

The first attended W3 closed NO_PROOF at USB enumeration without the TLS permit, followed by one verified original BOOT return and healthy rooted Android. Its task, AP, owner and approval are consumed. After that exact closure 87f213c50b02a400c7a98de67ed426907173f88e7c9d7c58d2871a343a974811, only workspace/private/outputs/s22plus-wdt-w3-usb-attended-h0-20261213-1 may run AP 163f816010783f83fe080e8d0eb4d63530fedce4f615a08e188e3ddc8a42c5cd, delivery 18da282b169048a86c467afd1bbb8f2002c30e317c7a1ecd6400fc92e0c9195d, on SM-S906N/g0q/FYG8 once. Bind the same verified W12 lifecycle 1ad6931fd9510476ece93f51f2c34d904f558d01e1867b0d3ac175840d015577 and all 42 observations. Require a fresh exact 2100-second, one-operation attended approval for the new task. The operator stays present and able to enter physical Download through verified original Android return. Expire on consumption or deadline. No replay of prior or uncertain effects.

Keep the entire attended W3 stall and return procedure above including its kernel, DTB, station, LAN plan and interface checks, single authenticated switch permit and at most one route write, same-boot TLS permit, CPU and freshness gates, three pings, one CPU 7 stall attempt, child and re-entry evidence, guardian, deadlines, original-A recovery and final health. Keep the probe stop, magic close abort and 120-second fallback. Only the RAM coordinator and fresh binding and credentials change in the archive. The coordinator may send up to nine distinct, fixed, nonblocking authenticated W3U1 observations per boot to the existing Wi-Fi owner before USB authentication. These report reply disposition, adapter, gadget, cached controller and route state, and peer outcome. No added hardware read, write, retry, response or authorization is permitted. Accept records only for the switch-consumed boot, never use them as a permission or upgrade missing evidence. Retain the post-run operator confirmation requirement. No autonomous session is granted.

````

## D 3603–3647

`docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md` at lines 3603–3647, source SHA-256 `62730aeab803b0dd65480829209e1298d8b9ca97ae8e64435c23dc4fb81892b9`

````markdown
### One attended FYG8 V2 pilot

For SM-S906N/g0q/S906NKSS7FYG8 only, admit one new attended mainline RAM
operation under a separate reviewed V2 pilot schema. The only eligible
owner is `s22plus-v2-pilot-attended-h0-20261216-1` with the following
immutable inputs, identified by SHA-256.

- Candidate BOOT-only AP `1651d9e3cdf196ceb5f63466e78531974cadef8f91e001d5414cade3eaa88433`
- Delivery `ee5dea22ebdf6c78824b46ba4bcaa5b2effb263de3de734f092756006c9b66cb`
- Previous healthy closure `e5e5c30cf6a8cef2388a527171bfb854b9428101bf0fa8835960f770f7447f08`

Use the same serial, lane, full original-A BOOT and physical-key Download
recovery as that closure. Require a fresh exact returned 2,100-second
one-operation attended approval and actual attendance through original-A
transfer and seven-read rooted Android health. Require the independent
source and artifact review, current controller registration, foreground
preapproval D0 and fresh preflight. Include the existing fixed same-boot
debug level LOW and 0 through 45 degrees C battery checks at both D0 and
preflight. No session, goal, series or prior approval can start this pilot.

The exact image retains the standard one-use switch and experiment permits,
single adopted USB route, Gunyah watchdog, standard guardian Download,
protected service B-only admission and read-only installed service access
of the preceding sustained candidate. Allow only the existing boot-cycle
screen off, fixed LAN and USB observations, CPU 0 through 3 load for 180 s,
four battery observations and a 170 s central LAN comparison interval.
The existing one-at-a-time 1 MiB HTTP worker ends by the earlier of
its triggering acknowledgement plus 198 s and the service deadline
minus 25 s, capped at 65,536 requests. Preserve W3U1-32 diagnostics and
the 32,000 ms inclusive to 105,000 ms exclusive switch window. The changed guardian
also requires the kernel record of completed measurements, fails closed
on stale or absent progress, and keeps the original absolute timer. No
fault injection, persistent service change, new write, rail change or new
partition scope. Keep the original 780 s service limit and the 680 s
host return reserve. The producer's SESSION wire format confers no grant.

The attended owner keeps the standard bounded return attempt. An incomplete
experiment must not delay the original-A return. Only the existing owner
may continue or recover under the original host, journal, consumption and
recovery rules. An uncertain transfer never repeats. Raw-proved completed
A permits health-only continuation. Preserve the attended physical Download
fallback. Separate missing scientific evidence from restoration and final
health. This scope ends after the single operation and excludes unattended
runs, any longer workload and any new image.

````

## D 3648–3689

`docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md` at lines 3648–3689, source SHA-256 `62730aeab803b0dd65480829209e1298d8b9ca97ae8e64435c23dc4fb81892b9`

````markdown
### One attended FYG8 V2 completion loss

For SM-S906N/g0q/S906NKSS7FYG8 only, one fresh 2,100-second attended
mainline RAM operation follows the consumed and healthy V2 pilot.
Its sole owner is `s22plus-v2-loss-attended-h0-20261216-1`.
Bind these exact SHA-256 digests.

- Candidate BOOT-only AP `fa616b3c6b20549f85f330a87c824052445b249748b58c7a74f0a7bcd6650b66`
- Delivery `8cceb6c78d6748abfff33b2e86893dbe39f992f58ad2993c884026c3d12800dd`
- Pilot 01 closure `83352ea68f40d4d6e148fd27a91bd0476b7119c02da7e7e7cc326da87fe528f5`

Carry forward the pilot's exact target, single-use permits, boot-only
scope, B-only read-only service admission and seal, OLED off, W3U1-32,
180 s CPU load, four real battery observations and bounded HTTP and SSH
conditions including the 170 s comparison interval. Retain its independent
review and qualification requirements, new exact one-operation grant,
foreground preapproval health and fresh preflight with LOW and 0 through
45 degrees C, 780 s service cutoff, absolute guardian limits, 680 s
original-A reserve and same-owner attended physical recovery through
seven-read rooted health. Never reuse a session, series, old grant or
consumed candidate. The previous pilot remains closed.

The only injected fault is withholding one fresh completed-measurement
reply from the existing private read-only observer to the guardian.
Use a single-use anonymous shared flag, armed only after complete service,
sealed B release, four samples, 180 health checks, an error-free CPU
trace through the final sample and worker join, and verified watchdog
disarm. The coordinator may wait less than 1,800 ms for the commitment
within the existing limits. Neither the guardian nor its absolute timer
waits on this flag. Retain the 1,000 ms reply deadline, 90,000 ms stale
threshold and existing normal return signal. No live sensor, protection,
watchdog, storage or network failure may be induced. No new switch,
measurement, panel, partition, clock, remote command or persistent effect.

Only the exact authenticated final L1 and DONE on this image can establish
the committed omission with normal evidence checks. Download observation
and original-A transfer plus health are independent. Do not infer the
precise physical return cause, reset latency or hands-off recovery from
these records. Even missing evidence must lead to the original bounded
return attempt. Unknown transfers never repeat. This grants no unattended
operation and no second experiment.

````

## D 3703–3883

`docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md` at lines 3703–3883, source SHA-256 `62730aeab803b0dd65480829209e1298d8b9ca97ae8e64435c23dc4fb81892b9`

````markdown
### One attended FYG8 V2 LINK-02 failure diagnostic

Only the separately registered LINK-02 study `link-20261217-2` on the
operator's SM-S906N/g0q/S906NKSS7FYG8 is eligible. Require the consumed,
healthy LISTENER_01 original-A closure
`a9176c62ca00ecfffb9d194a2b7a9b4b4a82a16297ca5a730e48b63a07fe1e3b`.
[Station release listener](#one-attended-fyg8-v2-station-release-listener)
supplies the predecessor closure only. Its initial inventory-reread
exception (rev-158 lines 3762–3763) grants no inventory-reread authority
to LINK-02.

Inherit the service identity comparison, USB1 service and applicable STA1
route and station conditions except for this predecessor, separate
registration and the express changes below. No preceding grant,
registration, candidate or operation is reusable. Require a separate
reviewed registration and target enrollment before admission.

Override the identical executable and RAM delta limits of the
[service identity comparison](#one-attended-fyg8-v2-service-identity-comparison)
(rev-158 lines 3904–3905) only for the owner changes below. Override
that section's device-behavior restriction (rev-158 line 3922) solely
for the 90 s pre-authentication deadline change and this terminal
diagnostic. All other service-path requirements remain unchanged.
Rebuild LINK_01 exactly first. Renew only the same eleven RAM identity
and credential members. These are identity/binding, wifi.key, identity/client.crt,
identity/server.crt, identity/server.key, and client.crt, server.crt
and server.key under each prefix identity/observe- and identity/cancel-.
Preserve their metadata. Keep the normal service source, transport,
kernel, DTB, modules, firmware, scripts, guardian, watchdog, protected B,
LAN and original-A recovery unchanged.

Only the pre-authentication deadline in w12_session and loop limit in
accept_peer change from 120 to 90 seconds BOOTTIME. Keep the 32 s floor,
under-60 s start, 105 s admission checks, recovery readiness, mx_begin,
gadget, physical gates, one conditional COM_USB attempt, 32-command
limit, no retry and the 1,000 ms tick guard. Require the identical
waiting prefix through 89,000 ms for the same inputs while waiting.
Keep all post-accept 120 s bounds, the signed 832-byte route, mutual
TLS, 28-stage protocol, USB station permission, readiness, workload
permission, 140 s readiness limit and all service limits on that path.

Only after recovery_platform_ready succeeds and mx_begin returns,
and only before the transport socket pair and fork, take the failure
branch on nonzero usb() or exactly −1 from accept_peer("usb0").
Save the error returned by usb() immediately. No rc-only selection.
Timeout and a rejected wrong-peer accept both return −1 before TLS and
authentication. Exclude rc 10, every pre-MX failure and every nonnegative
return from accept_peer, including later pair, close, fork, transport,
station and ACK failures.
Take one RAM snapshot of original rc, USB error or zero, BOOTTIME,
MX start, adapter status, have_last, gate, route-write count, dispatch
time, write status, echo and last UDC state. Zero UDC means unsampled. No further
I2C, route, controller or USB operation.

Only for this terminal branch, override the following conditions.

- [Service identity comparison](#one-attended-fyg8-v2-service-identity-comparison)
  forbids radio before USB permission (rev-158 line 3922). Permit one
  post-failure station attempt solely for this datagram.
- [USB-first service](#one-attended-fyg8-v2-usb-first-service) requires
  prior observation permission, signed phases and readiness exchange
  (rev-158 lines 3952–3956). Omit these only on this terminal path.
- [STA1](#one-attended-fyg8-v2-usb-first-station-diagnosis) forbids
  Wi-Fi fallback before USB (rev-158 line 4003) and requires the prior
  USB proof and station permit (rev-158 lines 4003–4006). Permit this
  one terminal attempt without them. Replace STA1's numeric signed
  stages before acknowledgement (rev-158 line 4009) solely here with
  fixed local fd 7 acknowledgements, in order, without signing or USB.
  Keep every signed-stage and permission requirement on the service path.

No rejoin, authorization, watchdog arm, installed-media access, service,
new workload, reconnection, second station attempt or replay.

Skip station setup at or after BOOTTIME 115,000 ms. In the private
mount tree use the same RAM firmware via /network/fw, never the private
alias for kernel firmware lookup. Load only rfkill, cfg80211, brcmutil,
brcmfmac, brcmfmac-wcc, g0q_wlan_gate and phy-qcom-qmp-pcie, in order.
Keep STA1's authenticated station, supplicant, physical link, AP
association and recheck, one-shot DHCP, minimum 825 s lease, address,
on-link gateway and echo checks. Keep network/station and network/lease
byte-identical. Acknowledge their ordered events locally on private
fd 7, without USB or signing.

Only after all checks pass allow at most one nonblocking, on-link,
183-byte S22APTQ1 verb-5 datagram via wlan0 to the same fixed host on
UDP 48480. Use the existing /wifi.key HMAC-SHA256 over the 91-byte
header and 60-byte body, unique /identity/binding, fresh nonce and
guest boot UUID. Require both unique members bound to the exact task
and sealed image. The body is SHA256("FYG8-LINK02-DIAG-1") and the
28-byte network-order snapshot specified in the LINK_02 H0 report.
Use a 64-bit snapshot time and 32-bit MX start and dispatch times in
BOOTTIME milliseconds. Reject impossible fields before boot attribution.
Require 32,000 ≤ start ≤ snapshot < 135,000 and reject station-ineligible
snapshots at or after 115,000. Use the same floored BOOTTIME milliseconds
for MX and snapshot times. Each eligible tick follows a 200 ms poll
timeout. A sampled UDC requires start + 200 ≤ min(snapshot, 89,000).
Dwell starts no earlier than the first eligible tick. Outcomes requiring
the 3,000 ms dwell need two ticks (start + 400 ≤ 89,000) and a snapshot
at or after start + 3,200. A write requires start + 3,200 ≤ dispatch ≤ snapshot and
dispatch < 90,000. Without a write require zero dispatch. After a
write, any last UDC other than NOT_ATTACHED requires dispatch + 200
≤ min(snapshot, 89,000). The 89,000 limit governs tick entry. Allow
a later dispatch within its own deadline. Impose no tick alignment.
DIAG_WRITE_NO_ACCEPT denotes a write attempt without peer acceptance.
Report last sampled UDC and write disposition separately. Neither proves
continuous nonattachment.
No fd 7 send report, reply, retry, command or readiness effect.

Create the diagnostic child with CLONE_NEWPID as private PID namespace
init and run the station in its own process group.
End polling and sending by 132,500 ms. SIGKILL the group and namespace
init, reap including detached supplicant descendants, and clear wlan0
IFF_UP. Bound station reap to 133,750 ms and interface cleanup including
reap to 134,750 ms. Finish strictly before 135,000 ms. Preserve the
original failure rc on every outcome. Check both kill results, namespace
reap, interface-child creation, exit status, IFF_UP readback, any timeout
kill and reap, and completion time. Retain any failed or unproved cleanup
as a fault flag in the parent and VM qualification. Never wait longer
for proof or send another packet. The datagram cannot certify teardown.

This is a bounded terminal observation that may defer readiness EOF
until strictly before BOOTTIME 135 s. PID 1 requests Download immediately
on the resulting failure. Neither the result nor its availability may
extend the host recovery window, guardian deadlines or Android reserve.

Only this pre-EOF guest interval is excepted from any earlier guest
failure return implied by the following clauses. Preserve their host
obligations in full.

- [Common F1 Invariants](#common-f1-invariants) require rollback without
  waiting (rev-158 lines 1738–1739). No host wait or deferred physical
  recovery is added.
- [Attended pilot](#one-attended-fyg8-v2-pilot) forbids delaying original A
  for an incomplete experiment (rev-158 lines 3688–3689). Keep the
  original owner's standard bounded return attempt.
- [USB-first service](#one-attended-fyg8-v2-usb-first-service) makes
  recovery independent of station, LAN, observer and classification
  (rev-158 lines 3967–3968). Never condition return on a station outcome.
- [Observed service](#one-attended-fyg8-v2-observed-service) forbids
  gating return on diagnostic availability and preserves the independent
  fallback (rev-158 lines 4078–4079). Do not wait for a packet.

Override the [service identity comparison](#one-attended-fyg8-v2-service-identity-comparison)
host observe-only restriction (rev-158 line 3918) only to allow one
separate passive receiver for this datagram.
Bind the approved LAN interface and host address on UDP 48480 outside
the worker. Observe from launch until the earliest of launch +240 s,
grant deadline −680 s and closed.json. Do not modify the worker,
its 120 s USB window, UDP 48479 or immediate automatic recovery.
The M4 recovery observation cap remains grant deadline −680 s.
Preserve at most 64 private raw captures of ≤184 bytes each before parsing.
Set capture_saturated at 64. Limit every distinct-boot conclusion to the
retained valid records. Retain all captured bytes. Validate the
on-link source, window, exact snapshot and frame, purpose, HMAC, task
and sealed image. Require fresh /wifi.key and /identity/binding for
this single operation and a nonzero guest boot UUID. Absent an independent
boot witness, accept the first valid snapshot and record its boot UUID
as guest-asserted. Keep checking all captures. Ignore same-boot duplicates.
Two or more distinct valid boot UUIDs make the result
DIAG_AMBIGUOUS_MULTIBOOT. Keep the first snapshot and all raw evidence.
If an independent boot witness exists, require a matching UUID, label
the accepted boot corroborated and reject mismatches. Invalid records
never create ambiguity. The result is evidence only.
Apply STA1 privacy limits. No public SSID, hardware or network addresses,
nonces, keys or packet contents. Separate local send, receipt,
authenticated USB, recovery and health. Absence proves no stage.
No result may authorize an action or delay recovery.

Require inherited independent review, matching dual builds, entry,
placement, parser, seven-field USB identity and both capture controls,
service and interruption qualification and ARM64 failure and timeout
evidence. Require fresh seven-read D0 within 300 seconds on the same
host boot, LOW, 0 through 45 C, the same USB path without replug,
revalidated LAN and preflight, verified original A and usable physical
Download. Require a fresh exact 2,100-second one-operation attended
approval and attendance through fresh Download identity, the original
owner's single original BOOT restore and seven final Android health
checks. No induced handset fault, substitution, unattended authority or
replay after consumption or uncertainty. The scope ends with this
operation and its recovery obligations.

````

## D 3884–3916

`docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md` at lines 3884–3916, source SHA-256 `62730aeab803b0dd65480829209e1298d8b9ca97ae8e64435c23dc4fb81892b9`

````markdown
### One attended FYG8 V2 station release listener

Only the [registered listener comparison](../../workspace/public/src/device-action/bindings/s22plus_v2_listener_catalog.json)
on SM-S906N/g0q/S906NKSS7FYG8 inherits the
[mount comparison](#one-attended-fyg8-v2-station-mount-isolation),
[station inventory conditions](#one-attended-fyg8-v2-station-inventory-reread),
[ready pair](#one-attended-fyg8-v2-ready-socket-pair) and
[STA1 conditions](#one-attended-fyg8-v2-usb-first-station-diagnosis).
Require the consumed, healthy mountns-02 closure
`c97073d093aac3fdbf5a8c439d8b53ed4131169cd6e3a7e8bb68e958e2fc8daa`.
Require a new registered task, AP and review. Only init and the five
renewed credential and binding members may differ in the RAM archive.

After the existing mount isolation and before USB setup the observation
child may add only one AF_UNIX SOCK_SEQPACKET | SOCK_CLOEXEC socket,
bind it at `/control/session-release` and listen with backlog one.
On error exit immediately through the existing parent return path.
Retain the listener in the observer until exit. No client, accept,
listener I/O, release message, unlink, retry or change to the inert
ready pair, PID 1 or the guardian's separate `/control/return`.
Keep the same kernel, DTB, USB identity, transport, timings, single
conditional route, authorization before radio and `/network/fw` source.

Explicitly retain the single matched initial inventory reread under all
previous conditions and the original return deadline. Require the same
fresh Download identity, same-owner fallback, single original BOOT
restoration and seven final checks. Never retry a transfer. Require
current foreground D0 within 300 seconds, LOW, 0–45 C, the same USB
and LAN paths and a new 2,100-second attended approval for one operation
with physical Download available through original Android return and
health. No induced failure, parallel radio, service, replay or unattended
operation.

````

## D 3917–3950

`docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md` at lines 3917–3950, source SHA-256 `62730aeab803b0dd65480829209e1298d8b9ca97ae8e64435c23dc4fb81892b9`

````markdown
### One attended FYG8 V2 station mount isolation

Only the [registered mount comparison](../../workspace/public/src/device-action/bindings/s22plus_v2_mountns_catalog.json)
on SM-S906N/g0q/S906NKSS7FYG8 inherits the
[inventory reread conditions](#one-attended-fyg8-v2-station-inventory-reread),
[ready pair conditions](#one-attended-fyg8-v2-ready-socket-pair)
and [STA1 conditions](#one-attended-fyg8-v2-usb-first-station-diagnosis).
The sole predecessor is the healthy, consumed inventory study
`4ceb0712dae0da65c0b49c7859ab6cb20b54710ef4cc9081ace9539298ff5b5e`.
Use a new task, review, registration and AP. Preserve archive layout,
kernel, DTB, transport and USB identity. Renew the five per-run binding
and credential members. Only init may additionally differ. After closing
the opposite ready descriptor, the observation child alone adds
CLONE_NEWNS and MS_REC | MS_PRIVATE on the root at observe entry.
On either error return immediately to the unchanged parent recovery.
Descendants inherit the child's mount namespace. After USB authorization
only, give the kernel firmware loader the original RAM directory
`/network/fw` backing the private `/run/net/fw` bind. This is the sole
pathname adjustment. Preserve the firmware bytes, module paths, private
read-only bind and load order. No change to the initial namespace.
Keep the ready pair inert, the guardian, conditional single USB route,
all absolute time limits and USB authorization before radio unchanged.

This registration explicitly includes only the same single matched
initial inventory reread within the existing automatic return window.
Retain all its evidence and identity conditions, original deadline,
same-owner fallback, one original BOOT restoration and seven final
checks. No retry of a transfer, induced fault, service, parallel radio,
unattended registration or replay. Require fresh foreground D0 within
300 seconds, LOW, 0–45 C, the same USB and LAN paths and one new exact
2,100-second attended approval with physical Download recovery available
through original Android return and health. A successful return alone
does not prove that the exceptional reread ran.

````

## D 3951–3983

`docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md` at lines 3951–3983, source SHA-256 `62730aeab803b0dd65480829209e1298d8b9ca97ae8e64435c23dc4fb81892b9`

````markdown
### One attended FYG8 V2 station inventory reread

Only the [registered reread candidate](../../workspace/public/src/device-action/bindings/s22plus_v2_reread_catalog.json)
on SM-S906N/g0q/S906NKSS7FYG8 may use this comparison. Inherit the
[ready pair conditions](#one-attended-fyg8-v2-ready-socket-pair)
and [STA1 conditions](#one-attended-fyg8-v2-usb-first-station-diagnosis).
Exceptions are limited to the new task and registration, the healthy
ready pair predecessor
`2af0241e457da66a465a7b6cbbd3fc78347de4a70d5086a762971ecf345f0d39`
and the one additional inventory read below. Renew only the five binding
and credential members. Require identical guest executables, USB identity,
kernel, DTB and archive layout. No service, parallel startup, induced
fault, reconnect instruction or unattended authority.

Within the original post-launch automatic Download observation only,
before any snapshot, allow at most one fresh census after a measured
usbfs endpoint departure in the initial inventory. Require a complete
authenticated station trace and packet, matching before/TLS captures,
a departed path from the inventory matching those bus and device
numbers, the durable diagnostic, matching evidence and exclusive
one-use marker. Missing or conflicting evidence cannot authorize the
extra read. A path match is neither proof of physical identity nor
a ticket. Preserve the deadline, generation checks, fresh exact
Download identity, Android reserve, original-owner fallback, single
original BOOT restoration and all seven final checks. Never retry a
transfer. A second initial departure stops automatic observation.

Require reviewed bindings, fresh foreground D0 within 300 seconds,
LOW, 0–45 C, the same USB and LAN paths and a new exact attended
2,100-second one-operation approval with physical Download available
through healthy Android return. Even a run without a departure consumes
the operation and cannot establish that the additional read worked.

````

## D 3984–4011

`docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md` at lines 3984–4011, source SHA-256 `62730aeab803b0dd65480829209e1298d8b9ca97ae8e64435c23dc4fb81892b9`

````markdown
### One attended FYG8 V2 ready socket pair

Only the [registered ready-pair study](../../workspace/public/src/device-action/bindings/s22plus_v2_readyfd_catalog.json)
on SM-S906N/g0q/S906NKSS7FYG8 may use this comparison. Inherit all
[STA1 conditions](#one-attended-fyg8-v2-usb-first-station-diagnosis)
including physical checks, recovery, deadlines and no replay. The only
exceptions are the new registration and identity, the predecessor and
the exact init change below. Require the healthy, authenticated station
control closure
`2278bbc385706cf840d8adda13274047bf99edcb4344c9e36b59145efedc9077`.
Its recovery needed the original attended owner after host USB inventory
stopped. It gives no automatic return guarantee or approval.

Preserve its kernel, DTB, transport, station scripts, modules, USB identity,
RAM layout and order. Renew all five RAM binding and credential members.
Only the reviewed init may add one inert close-on-exec Unix sequenced
packet pair after recovery setup and immediately before the observer
fork. Close the opposite ends, hold the parent end through the existing
wait loop and close it before return. Creation failure follows the same
return as failed fork. No send, receive, new wait, service, pre-auth radio,
parallel startup, workload, induced hardware fault or unattended action.
Require independent review, reproducible package, placement, VM and
parser checks. Require matching USB and LAN paths, foreground D0 within
300 seconds, LOW, 0–45 C and a new exact 2,100-second one-operation
attended approval. Require usable physical Download recovery and attendance
through original BOOT restoration and all seven final health checks.
Even a negative consumes this candidate.

````

## D 4012–4037

`docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md` at lines 4012–4037, source SHA-256 `62730aeab803b0dd65480829209e1298d8b9ca97ae8e64435c23dc4fb81892b9`

````markdown
### One attended FYG8 V2 station control

Only the [registered control](../../workspace/public/src/device-action/bindings/s22plus_v2_control_catalog.json)
on SM-S906N/g0q/S906NKSS7FYG8 may use this comparison. Inherit all
[STA1 conditions](#one-attended-fyg8-v2-usb-first-station-diagnosis)
including the physical checks, recovery and no-replay rules. The only
exceptions are the registration, new task identity and predecessor.
Require the recovered link NO_PROOF closure
`8969cc98307a853b9202077ac540f71007d7c7b8ee6edc559a34579deb9a7f5a`.
The prior successful STA1 closure
`4af9085009ca05487cd961b351b913818aca3bac6c95999e56344bc91fd8ec76`
is an immutable binary and observation reference only. Neither old
operation nor its approval may be replayed.

Require the exact reference kernel, DTB, init, transport, station
scripts, modules, USB identity and RAM layout. Only the five per-candidate
RAM binding and credential members may change and all must be fresh.
Verify the new package, independent review, dual build, placement, VM
and parser checks. No new USB behavior, pre-authentication radio,
parallel startup, service, workload, induced fault or unattended action.
Require fresh foreground D0 within 300 seconds, LOW, 0–45 C and matching
USB and LAN paths. One new exact 2,100-second attended approval covers
one operation with usable physical Download recovery and attendance
through original BOOT restoration and all seven final health checks.
A negative result consumes this control as well.

````

## D 4038–4070

`docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md` at lines 4038–4070, source SHA-256 `62730aeab803b0dd65480829209e1298d8b9ca97ae8e64435c23dc4fb81892b9`

````markdown
### One attended FYG8 V2 service identity comparison

Only the [registered link comparison](../../workspace/public/src/device-action/bindings/s22plus_v2_link_catalog.json)
on SM-S906N/g0q/S906NKSS7FYG8 may use this sibling scope. It requires the
healthy USB1 NO_PROOF closure
`efb15add98ba8a2f21ad77ab06e9188bd2141be5039e81fdd41bb4d3740a5c4e`.
That closure certifies original recovery only. This scope inherits all
[USB1 service limits](#one-attended-fyg8-v2-usb-first-service) except
the predecessor and registration. Keep the existing 28-stage protocol,
single conditional USB route, observation and workload permissions,
guardian, watchdog, LAN, protected B, service timing and original A.
Keep identical service executables, kernel, DTB and modules. Only the RAM
identities and credentials change. Use a new exact 2,100-second attended
approval for one operation, fresh D0 within 300 seconds, LOW and 0–45 C,
the same host boot and USB path, physical Download available and attendance
through original BOOT recovery and the seven final health checks.

An exact host USB plan matching the new BOOT's embedded init and the
service pilot is permanent for this comparison. It addresses the serial
mismatch in the consumed USB1 package. Require the full seven-field check
and pinned positive service and negative station capture controls in the
qualification. Do not broaden host identity acceptance. Repeat the existing
independent review, two builds, isolated parser, ARM64 placement, service
and interruption VM checks before admission.

Read-only host diagnostics may observe only the selected port's kernel
state and existing local records. Keep them outside the worker and
independent of every permission, time limit and recovery decision.
USB absence supplies no direct evidence of the guest's UDC state.
No radio before USB permission, change to device behavior, extra controller
access, replug, fault injection, repeated operation or unattended authority.
The scope ends with the one operation and its recovery obligations.

````

## D 4071–4118

`docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md` at lines 4071–4118, source SHA-256 `62730aeab803b0dd65480829209e1298d8b9ca97ae8e64435c23dc4fb81892b9`

````markdown
### One attended FYG8 V2 USB-first service

This integration is limited to one new attended operation on the operator's
SM-S906N/g0q/S906NKSS7FYG8. Use the exact healthy STA1 closure
`4af9085009ca05487cd961b351b913818aca3bac6c95999e56344bc91fd8ec76`
with all 27 stages and matching packet as the predecessor. This proves
only early connectivity. The [USB1 registration](../../workspace/public/src/device-action/bindings/s22plus_v2_bridge_catalog.json)
binds a separate service image, private delivery, VM results and review.
Use the [observed service conditions](#one-attended-fyg8-v2-observed-service)
for every other service, apparatus, thermal, time, target, health,
original recovery and no-replay condition. Require fresh seven-read D0
within 300 seconds on this host boot, LOW, 0 through 45 C, the same
USB port and LAN identity, and a fresh exact 2,100-second one-operation
approval with physical Download available and attendance through original
Android health. No V1 session substitution, induced physical fault, second
candidate, write to installed media or unattended dispatch.

Only here, replace the Wi-Fi-first USB permission with the following
sequence. Start the return owner first. Use the [STA1 route conditions](#one-attended-fyg8-v2-usb-first-station-diagnosis)
including the 32 to under 60 second start, hardware gates, single conditional
attempt per boot, command and time limits. Preserve the signed 832-byte
route, physical interface and mutual TLS binding. No retry or reconnect.
For this member only, the signed USB stages replace the earlier optional
W3U1 Wi-Fi diagnostic messages. Retain the W3U1-32 timing marker for the
32-second lower bound. It supplies no proof of message delivery. The new
RAM image also includes the reviewed station and lease script changes.
Before station setup consume one dedicated observation permit on this
host, task, image, boot and TLS exchange. Require the same seven modules,
AP, lease, address and gateway checks, and record each signed phase before
its acknowledgement. Only then send one separately tagged authenticated
Wi-Fi readiness request. Its one durably consumed positive response
authorizes no USB change. Match the signed send digest with the received
packet and require the signed confirmation of the accepted reply on the
same connection before the single existing workload permit. Keep the
330-second host admission deadline and 105-second guest request cutoff.
Never start the installed service before watchdog readiness. Preserve
the 140-second guest readiness check, 32-second watchdog, 780-second
service ceiling, independent guardian and 680-second original-A reserve.

Keep the fixed 180-second observed service, role-separated cancellation
and read-only B seal. Abort admission on station failure or lost proof.
Keep partial records without inferring service completion. Recovery does
not depend on the station, LAN, observer, or result classification.
Require fresh Download identity, the existing owner's single original
BOOT restoration and seven final health checks. This scope expires at
consumption with recovery obligations retained. Review any change in
control, recovery or unattended scope before activation.

````

## D 4119–4175

`docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md` at lines 4119–4175, source SHA-256 `62730aeab803b0dd65480829209e1298d8b9ca97ae8e64435c23dc4fb81892b9`

````markdown
### One attended FYG8 V2 USB-first station diagnosis

Only for the operator's SM-S906N/g0q/S906NKSS7FYG8, register the
[STA1 observation](../../workspace/public/src/device-action/bindings/s22plus_v2_early_usb_catalog.json)
as a separate diagnostic after the healthy NO_PROOF closure
`ba8c260ce714f5405284a7144d3eb909ba66b35688236b6a590620c7e417dc96`.
This record does not qualify that predecessor's service or authorize
another service attempt. The Wi-Fi-gated switch, watchdog, service
and unattended profiles retain their requirements.

Use one new exact 2,100-second attended mainline operation with the
same target, lane, original A and original-owner recovery rules as the
[observed operation](#one-attended-fyg8-v2-observed-service). Require
attendance through full original Android recovery, usable physical
Download, connection on the same USB port without replug, fresh seven-read
D0 within 300 seconds on this host boot, LOW, battery 0 through 45 C and
the same preflight conditions. Revalidate the frozen LAN adapter and route.
An approved capability, observation or VM result grants no device
authority. Bind the newly reviewed apparatus, unique keys, AP, delivery,
entry and placement checks, identical dual builds, isolated parser and
station VM evidence. No session, series or automatic substitution.

Use the retained kernel and DTB, RAM-only PID 1 and independent return
owner. Only this separate diagnostic may reuse the pre-authentication
USB-first path of the [routed backup](S22PLUS_MAINLINE_RAM_BACKUP_V1.md#single-routed-successor)
without the storage or export path. After arming recovery, begin NCM
setup between guest seconds 32 and 60. Preserve that exact adapter
identity, physical gates, single conditional COM_USB attempt per boot,
32-command limit, 120-second bound, no retry and signed 832-byte
report. No fallback to Wi-Fi before USB. Require the bound NCM endpoint,
mutual TLS 1.3, fresh challenges, exact certificate pins and accepted
route report before the host durably consumes the one station permit for
this task and boot. Only then may this boot begin station setup. No
repeat permit, reconnect, later boot admission or remote shell.

Record numeric, signed USB stages before acknowledging them. Use only
the existing seven radio modules in order, firmware and authenticated
station, link, association, one-shot DHCP, lease, address and gateway
checks. Keep the minimum 825-second lease. Send at most one new
purpose-bound authenticated datagram to the fixed on-link host over
wlan0. The listener never replies. A local send and matching packet
receipt are separate observations. Preserve incomplete evidence without
inferring later stages. No SSID, hardware addresses, secrets or packet
contents in public reports. No installed media, UFS, hardware watchdog,
panel operations, SSH, HTTP, CPU load or fault injection on the handset.

On exit, error or the 150-second guest limit PID 1 requests Download.
The independent guardian retains its first freshness check from 165 s
and its existing 820-second fallback. Physical recovery can be needed
even before the guardian starts. Stop accepting observation events at 240 s
from the candidate launch and preserve the original 680-second return
reserve. Keep the original single automatic Download observation and
verified original-A recovery path regardless of evidence. Require fresh
Download identity, exactly one original BOOT restore, final seven-read
health and no replay after consumption or uncertainty. This scope ends
with the one operation and its recovery obligations.

````

## D 4176–4227

`docs/operations/DEVICE_ACTION_CONTRACT_DETAILS.md` at lines 4176–4227, source SHA-256 `62730aeab803b0dd65480829209e1298d8b9ca97ae8e64435c23dc4fb81892b9`

````markdown
### One attended FYG8 V2 observed service

The closed, disarmed LAN180 run with closure digest
`2dcebb12991b91789964d6afb648b4bdb5a0c013611bfa1f7c82d82f42d91020`
is the only predecessor. The [SVO1 registration](../../workspace/public/src/device-action/bindings/s22plus_v2_observed_catalog.json)
binds a separate FYG8 SM-S906N/g0q/S906NKSS7FYG8 attended capability.
Inherit the [registered LAN conditions](#registered-fyg8-v2-attended-lan-diagnostics)
for admission, fresh seven-read D0, LOW, temperature, fixed host route,
protected B service, expiry, ownership, recovery, original-A health and
no replay. Require independent review of this exact new apparatus,
two identical packages, entry and placement checks, isolated parser, VM
service qualification, live binding and a fresh exact 2,100-second
one-operation attended approval. Require physical Download availability
and attendance through original Android health. Never use a session grant.

The following changes apply only to this registered member. Permit the
specified RAM-only init, transport and host observer changes in place of
identical pilot executables. Keep the original service binary, B validation,
deep mode, display-off, CPU 0–3, thermal and battery rules, 5-second
control steps, 32-second watchdog, guardian, 780-second service limit and
680-second return reserve. Keep the 180-second comparison, 1 MiB single
GET schedule, 2-second deadline and five existing SSH checks unless
stopped early. No additional query to the LAN or change on installed B.

Permit two single-use mutually authenticated USB connections on this
owner's exact NCM path. Bind each to separate new credentials, role and
the same admitted boot. One delivers at most 1,200 numeric 224-byte
frames, normally at 1 Hz plus up to four events per ten seconds.
Permit only the fixed service's local TCP counters for the expected
IPv4 peer and UID 33 on port 8080, connection correlation, wlan0 link
and counter observations, copies of existing temperature and battery
measurements, and counts of kernel errors and cursor overruns. Keep
private evidence bounded. No raw kernel text, packet content or keys
in reports. No watchdog permissions, writes or recovery commands from
the observer. Unavailable samples confer no evidence of success.

After a post-send HTTP timeout on the verified workload, stop new requests
and allow at most one authenticated work cancellation on the second
connection. No retry, extra watchdog ping, power action or deadline
extension. The one service coordinator may accept it only from that
channel while the original actor is active, after a valid first battery
read, with no sample pending and before the actor summary. Start no
further battery samples after cancellation is accepted. The actor
stops CPU work and joins workers. Keep the same orderly shutdown,
read-only B seal and checked watchdog disablement. A distinct early
record and HALT acknowledgement prove a partial result only. Silence,
an incomplete or rejected cancellation or a host send alone never prove
shutdown. Diagnostic availability cannot delay or gate the original
return. Preserve the independent fallback. Revisit this scope before
any different apparatus, owner, effect or expansion. This entry ends
with consumption of the single operation and its recovery obligations.

````

## T 23–40

`docs/operations/targets/S22PLUS_FYG8_TARGET_CONTRACT.md` at lines 23–40, source SHA-256 `f125472a67ec92040a21d8ae8904564fbb36ea61883c90bc24dae582b238618a`

````markdown
The [single attended W12 r2 successor](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-w12-r2-successor) is enrolled only for the exact owner, AP, first W12 closure, request bounds and grant in that common scope. Each historical owner retains its original evidence and consumption.

The [single attended W12 r3 host-interface successor](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-w12-r3-host-interface-successor) enrolls the exact new task under its common one-operation scope after the r2 closure. The operator must be able to perform physical Download recovery through the original-A return.

The [single attended W12 r4 station loader successor](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-w12-r4-station-loader-successor) enrolls only the new one-operation owner after r3 closure under the exact common scope. Physical Download recovery and attendance through healthy original-A return remain required.

The [single attended W12 r5 status successor](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-w12-r5-status-successor) enrolls only the December 13 replacement owner for the same single operation after r4 closure. The December 12 readiness-only r5 task is retired. The exact common scope binds the remeasured PC interface index. Physical Download recovery and attendance through healthy original-A return remain required.

The [single attended W12 conduit observation](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-w12-conduit-observation) admits only the observation owner after the consumed r5 closure. The operator must remain present with physical Download recovery available through healthy original Android return. No watchdog qualification or session authority follows from this observation.

The [single attended W12 guest snapshot](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-w12-guest-snapshot) is limited to the fixed UID and disabled-state reads after the consumed conduit observation. Require physical Download recovery and attendance through verified original Android return. No arm, stall or unattended use follows from that result.

The [single attended W12 lifecycle successor](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-w12-lifecycle-successor) requires the consumed disabled snapshot and fresh eight-CPU checks before registration. The exact new approval includes the driver's probe stop, normal arm, 14 acknowledged keepalives and magic close. The operator remains available for physical Download through healthy original Android return. No W3 or unattended session is admitted.

The [single attended W3 stall and return trial](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-w3-stall-and-return-trial) follows the consumed W12 lifecycle. Require a new exact grant and attendance with physical Download available through original Android health. Qualifying a hands-off return also requires explicit post-run operator confirmation. The trial grants no session.

The [one attended W3 USB diagnostic successor](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-w3-usb-diagnostic-successor) follows the first W3 USB timeout and its healthy closure. Retain all prior W3 prerequisites, attendance and recovery. The additional one-way Wi-Fi records confer no permission. Require the exact new grant and separate hands-off confirmation.

````

## T 41–51

`docs/operations/targets/S22PLUS_FYG8_TARGET_CONTRACT.md` at lines 41–51, source SHA-256 `f125472a67ec92040a21d8ae8904564fbb36ea61883c90bc24dae582b238618a`

````markdown
### FYG8 V2 attended pilot

Only the [one attended FYG8 V2 pilot](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-pilot)
is selected for a new 180-second L1 observation. The independent review
must bind the exact pilot image and its new guardian and meter, the current
controller, host receiver, same-owner recovery and its common scope. The
previous original-A closure is a prerequisite. Require the additional fixed
battery and LOW check at foreground D0 and preflight, a new exact 2,100-second
one-operation attended grant and physical recovery availability through final
health. This pilot has no automatic-session authority.

````

## T 52–61

`docs/operations/targets/S22PLUS_FYG8_TARGET_CONTRACT.md` at lines 52–61, source SHA-256 `f125472a67ec92040a21d8ae8904564fbb36ea61883c90bc24dae582b238618a`

````markdown
### FYG8 V2 attended completion loss

The [one attended FYG8 V2 completion loss](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-completion-loss)
is the only new operation after closed pilot 01. Require the exact member
and source review, a fresh LOW and battery health check, a fresh attended
2,100-second approval, and physical Download recovery availability through
verified original-A return. Withhold only one private observer reply after
B seal and watchdog disarm. Real measurement and protection remain active.
No automatic-session enrollment or reuse follows.

````

## T 76–166

`docs/operations/targets/S22PLUS_FYG8_TARGET_CONTRACT.md` at lines 76–166, source SHA-256 `f125472a67ec92040a21d8ae8904564fbb36ea61883c90bc24dae582b238618a`

````markdown
### FYG8 V2 LINK-02 failure diagnostic

Only the [one attended FYG8 V2 LINK-02 failure diagnostic](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-link-02-failure-diagnostic)
for separately reviewed study `link-20261217-2` on SM-S906N/g0q/S906NKSS7FYG8
is selected under that complete common scope. Require the exact healthy
LISTENER_01 closure named there. The [station release listener](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-station-release-listener)
supplies predecessor closure only. Its matched initial inventory reread
(rev-158 lines 3762–3763) confers no inventory-reread authority here.
Require new registration, fresh independent review and qualification,
current seven-read D0 and LAN checks, one new exact attended 2,100-second
one-operation approval and physical Download availability through
verified original BOOT return and seven final health checks.

Apply only the following common-section overrides.

- [Service identity comparison](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-service-identity-comparison)
  requires identical executables (rev-158 lines 3904–3905) and limits
  host observation (rev-158 line 3918). Override those clauses only for
  the named init change and separate passive receiver, respectively.
  Override the device-behavior restriction (rev-158 line 3922) solely
  for the 90 s pre-auth deadline change and the terminal diagnostic.
  The radio exception (rev-158 line 3922) applies only to that branch.
- [USB-first service](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-usb-first-service)
  requires a permit, signed phases and readiness (rev-158 lines 3952–3956).
  Only the terminal branch omits these exchanges.
- [STA1](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-usb-first-station-diagnosis)
  prohibits fallback (rev-158 line 4003) and requires prior USB proof
  and a station permit (rev-158 lines 4003–4006). Override these only
  for the terminal diagnostic. Only there replace the signed-stage
  requirement (rev-158 line 4009) with fixed local fd 7 acknowledgements.

Require recovery readiness and completed mx_begin followed by nonzero
usb() or exactly −1 from accept_peer before the transport pair and fork.
Timeout and a rejected wrong-peer accept both return −1 before TLS.
Exclude all nonnegative peer returns. All other service-path
requirements remain unchanged.

Only for this one post-failure datagram, use the CLONE_NEWPID diagnostic
child in its own process group, /network/fw and the unchanged STA1
checks. Use only local fd 7 ACKs for the unchanged scripts.
Skip station entry at or after 115 s BOOTTIME. Stop polling and sending
by 132.5 s, kill and reap the group including detached descendants by
133.75 s, clear wlan0 IFF_UP and finish cleanup by 134.75 s. Return the
original failure strictly before 135 s. Check kill results, namespace
reap, interface cleanup child creation and exit, flag readback and
completion time. Flag every failed or unproved cleanup in retained H0
evidence without extending time, resending or changing the original rc.

The bounded terminal observation may defer readiness EOF until strictly
before BOOTTIME 135 s. PID 1 requests Download immediately on the
resulting failure. Neither the result nor its availability may extend
the host recovery window, guardian deadlines or Android reserve.
The original M4 observation cap remains grant deadline −680 s.
Only the common section's pre-EOF guest exception applies. Preserve
[Common F1](../DEVICE_ACTION_CONTRACT_DETAILS.md#common-f1-invariants)
rollback without host waiting (rev-158 lines 1738–1739), the
[pilot](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-pilot)
standard original-A attempt despite incompletion (rev-158 lines 3688–3689),
[USB1](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-usb-first-service)
recovery independent of station, LAN, observer and classification
(rev-158 lines 3967–3968), and the
[observed service](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-observed-service)
independent fallback without a diagnostic gate (rev-158 lines 4078–4079).

Allow at most one 183-byte authenticated datagram on UDP 48480 to the
fixed host. Bind the fresh /wifi.key and /identity/binding to this
one-operation task and exact image. Preserve at most 64 private raw
captures of ≤184 bytes each before parsing. Set capture_saturated at 64.
Limit all distinct-boot conclusions to the retained valid records.
Before boot attribution require 32,000 ≤ start ≤ snapshot < 135,000 ms
and station entry below 115,000 ms. Use floored BOOTTIME milliseconds.
A sampled UDC needs a 200 ms timeout, so start + 200 ≤ min(snapshot,
89,000). The 3,000 ms dwell starts no earlier than the first tick.
Gate outcomes requiring dwell need two eligible ticks by the entry
cutoff (start + 400 ≤ 89,000) and snapshot ≥ start + 3,200.
For a write require start + 3,200 ≤ dispatch ≤ snapshot and dispatch
< 90,000. A last UDC other than NOT_ATTACHED after a write requires
dispatch + 200 ≤ min(snapshot, 89,000). Allow equality at the tick
guard and later in-tick dispatch before its own deadline. Require
zero dispatch without a write. Reject producer-inconsistent records.
Report last sampled UDC and write disposition separately from
DIAG_WRITE_NO_ACCEPT. Neither proves continuous nonattachment.
Without an independent boot witness, accept the first valid snapshot
and record its UUID as guest-asserted. Check all later frames.
Ignore same-boot duplicates and mark two or more
distinct valid boot UUIDs DIAG_AMBIGUOUS_MULTIBOOT. With an independent
witness require a match, label it corroborated and reject mismatches.
Retain all raw evidence. This separate passive receiver supplies evidence
only, grants no authority and never delays recovery. No previous
approval, session, unattended dispatch, repeat or replay applies.

````

## T 167–176

`docs/operations/targets/S22PLUS_FYG8_TARGET_CONTRACT.md` at lines 167–176, source SHA-256 `f125472a67ec92040a21d8ae8904564fbb36ea61883c90bc24dae582b238618a`

````markdown
### FYG8 V2 station release listener

The [single attended listener comparison](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-station-release-listener)
inherits the [mount comparison](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-station-mount-isolation).
Add only the passive Unix socket in the observation child. No client,
accept, release protocol or guardian change. Preserve the same matched
inventory rule and recovery. Require fresh readiness and a new one-shot
2,100-second attended approval with physical Download available through
verified original return and health. No service, session or replay.

````

## T 177–187

`docs/operations/targets/S22PLUS_FYG8_TARGET_CONTRACT.md` at lines 177–187, source SHA-256 `f125472a67ec92040a21d8ae8904564fbb36ea61883c90bc24dae582b238618a`

````markdown
### FYG8 V2 station mount isolation

The [single attended mount comparison](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-station-mount-isolation)
inherits the [station inventory conditions](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-station-inventory-reread).
Isolate the observation child and its descendants. For the same firmware
after USB authorization, use the existing RAM source path visible to the
kernel instead of the private bind alias. Keep the same
bounded host reread and recovery. Require fresh readiness and a new
2,100-second attended approval for one operation with physical Download
available through original return and health. No session or replay.

````

## T 188–196

`docs/operations/targets/S22PLUS_FYG8_TARGET_CONTRACT.md` at lines 188–196, source SHA-256 `f125472a67ec92040a21d8ae8904564fbb36ea61883c90bc24dae582b238618a`

````markdown
### FYG8 V2 station inventory reread

The [single attended inventory comparison](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-station-inventory-reread)
retains the ready pair guest and its [STA1 conditions](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-usb-first-station-diagnosis).
Only an initial departure matching the authenticated station coordinates
may spend one sealed reread in the same return window. No transfer retry
or autonomous use. Require fresh checks, physical Download available and
one new 2,100-second attended approval through original return and health.

````

## T 197–205

`docs/operations/targets/S22PLUS_FYG8_TARGET_CONTRACT.md` at lines 197–205, source SHA-256 `f125472a67ec92040a21d8ae8904564fbb36ea61883c90bc24dae582b238618a`

````markdown
### FYG8 V2 ready socket pair

The [single attended socket comparison](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-ready-socket-pair)
inherits the [STA1 conditions](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-usb-first-station-diagnosis).
Add only an inert socket pair to the successful control. Require current
readiness, physical Download available and a fresh 2,100-second attended
approval for one operation through original return and health checks.
No service, parallel startup, retry or unattended operation.

````

## T 206–214

`docs/operations/targets/S22PLUS_FYG8_TARGET_CONTRACT.md` at lines 206–214, source SHA-256 `f125472a67ec92040a21d8ae8904564fbb36ea61883c90bc24dae582b238618a`

````markdown
### FYG8 V2 station control

The [single attended control](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-station-control)
retains the [STA1 conditions](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-usb-first-station-diagnosis)
after the recovered link negative. Require the successful station binary
reference, current readiness, physical Download available and a new
2,100-second one-operation attended approval through verified original
return. No service, parallel station admission, retry or unattended use.

````

## T 215–222

`docs/operations/targets/S22PLUS_FYG8_TARGET_CONTRACT.md` at lines 215–222, source SHA-256 `f125472a67ec92040a21d8ae8904564fbb36ea61883c90bc24dae582b238618a`

````markdown
### FYG8 V2 service identity comparison

The [attended service identity comparison](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-service-identity-comparison)
uses the exact service USB identity after the healthy USB1 negative.
Require a new 2,100-second attended one-operation approval, fresh target
and LAN checks and physical Download availability until verified original
return. The old registration stays consumed. No session grant applies.

````

## T 223–231

`docs/operations/targets/S22PLUS_FYG8_TARGET_CONTRACT.md` at lines 223–231, source SHA-256 `f125472a67ec92040a21d8ae8904564fbb36ea61883c90bc24dae582b238618a`

````markdown
### FYG8 V2 USB-first service

The [one attended USB1 service](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-usb-first-service)
combines the proven early station sequence and the observed service.
Only the separate registration may use this order. Require fresh D0,
one exact 2,100-second attended approval, available physical Download,
original BOOT recovery and final health. No automatic admission or
change to the existing autonomous grant.

````

## T 232–240

`docs/operations/targets/S22PLUS_FYG8_TARGET_CONTRACT.md` at lines 232–240, source SHA-256 `f125472a67ec92040a21d8ae8904564fbb36ea61883c90bc24dae582b238618a`

````markdown
### FYG8 V2 USB-first station diagnosis

The [single attended STA1 diagnostic](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-usb-first-station-diagnosis)
is separate from the Wi-Fi-gated service. It requires the exact healthy
NO_PROOF parent, fresh review, seven-read preflight, physical Download
availability, one new 2,100-second attended operation and original BOOT
return with final health. The sole station permit follows USB authentication.
No installed media, unattended grant, service qualification or replay.

````

## T 241–249

`docs/operations/targets/S22PLUS_FYG8_TARGET_CONTRACT.md` at lines 241–249, source SHA-256 `f125472a67ec92040a21d8ae8904564fbb36ea61883c90bc24dae582b238618a`

````markdown
### FYG8 V2 observed service

The [one attended SVO1 operation](../DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-observed-service)
requires original LAN180 closure and separate apparatus review. Require
a new exact attended approval, 2,100 seconds for one operation including
original BOOT restore and final health. Keep physical Download available.
A timeout may cancel only workload execution. A verified early return
never counts as 170 seconds of throughput or automatic qualification.

````

## T 259–271

`docs/operations/targets/S22PLUS_FYG8_TARGET_CONTRACT.md` at lines 259–271, source SHA-256 `f125472a67ec92040a21d8ae8904564fbb36ea61883c90bc24dae582b238618a`

````markdown
### Autonomous S22+ research session V1

After W3 qualifies, one operator grant `APPROVE S22PLUS AUTONOMOUS SESSION V1 <runbook sha256> <days>d <runs>/day` (1 to 30 days, 1 to 96 candidate BOOT transfers per local calendar day) opens a session on this exact handset, driven per [the autonomous cycle runbook](../S22PLUS_AUTONOMOUS_CYCLE_V1.md). Within it the agent may design, build and qualify candidates and run them through the existing mainline RAM-v1 runner — candidate BOOT transfer, observation, release, Download, original-A transfer and fresh rooted health — without another approval per run, up to the daily run limit. No minimum interval between runs is set; the previous run must be durably closed with healthy original-A Android before the next candidate transfer. Each candidate must use a kernel with the qualified Gunyah watchdog driver, arm the watchdog from the coordinator before its experiment through the qualified one-shot permit owner, and keep the guardian and the standard return route, and pass its H0 tests, VM qualification, isolated Odin parse and the mechanical denylist check before its transfer. The agent may vary modules, overlays, kernel source and configuration, PID1/coordinator code and MMIO, DCS and memory access within the candidate. The adopted single MAX77705 `COM_USB` route write and the reviewed protected B-only UFS admission are permitted fixed effects.

A fresh registered FYG8 V2 study may run as a SESSION candidate under
this grant when it meets every session condition. Use its registered
delivery, qualification and fresh readiness checks with the same mainline
RAM V1 runner. Registration alone grants no authority.

Permanently forbidden in the session (the denylist): any partition payload other than BOOT, and any UFS write outside the reviewed protected B-only admission; RPMB, EFS, persist, modem, bootloader and partition tables; fuse/QFPROM, secure-world, hypervisor or modem memory writes; PMIC OTP, charger, battery-protection or thermal-protection changes and rail voltages outside the FYG8 DT ranges; DSI panel MTP/OTP programming and any panel command sequence absent from the stock FYG8 panel command tables; clock or PLL rates outside the FYG8 DT tables; sustained full-brightness static images over 10 minutes; Android-side configuration changes; and any action the common boundaries forbid. A candidate whose mechanical denylist check and, for every class the check cannot decide, one recorded independent automated review cannot show it within the denylist is not run. Before each candidate transfer, the last original-A health read must show debug level LOW (`0x4f4c`) and battery temperature between 0 and 45 °C.

The session ends at expiry, operator stop, or the stop conditions in the common delegation. Only the operator records the grant, by running the cycle tool's grant command on an interactive terminal; an agent recording, renewing or extending a grant is a forbidden effect. Physical recovery remains the fallback; a needed physical action is a stop condition. Every run keeps its own journal, closed record and committed report; GOAL.md and the runbook's cycle log carry the state any successor driver resumes from.

````
