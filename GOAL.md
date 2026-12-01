# Goal: S22+ mainline Linux and resident Debian home server

On **2026-10-27**, the operator selected **mainline Linux as the final kernel
direction** for the operator-owned Samsung Galaxy S22+
SM-S906N / g0q / S906NKSS7FYG8. The final product boots directly into a
persistent Debian arm64 home server, with Debian init as **host PID 1 in the
initial PID namespace**, ordinary package-managed services and authenticated
headless access. A resident native supervisor or isolated Debian child is not
the selected product architecture.

**Android is to be retired from the final operating system.** Its present role
is a verified experimental return and management environment. Keep that route
during early mainline qualification, then replace its role with an independently
usable Linux rescue path and demonstrated Download recovery. Returning to
Android after each experiment is not a requirement of final resident operation.
Android retirement does not imply removing the bootloader, hypervisor,
TrustZone, calibration, device-identity or required firmware partitions.

The FYG8 vendor-kernel route remains a retained recovery/comparison resource;
it is no longer the final kernel architecture or the primary development track.
Do not update Samsung firmware, including the proposed One UI 8 / Android 16
route. Firmware stays FYG8 while the Linux kernel and device tree are developed
separately under the applicable target contract.

This goal records product direction and state, **never device authority**.
[AGENTS.md](AGENTS.md) and the [S22+ binding target contract](docs/operations/targets/S22PLUS_FYG8_TARGET_CONTRACT.md)
continue to govern actual effects. This selection changes no active lane,
permanent boundary, source review, grant or recovery owner. A90 and S20+
identities, goals, artifacts and authority remain separate.

## Where things stand (2026-11-29)

Through ML069 the mainline lane has four working pieces, all inside short
evidence runs that end in Android: boot, USB access, an automatic return to
Android, and a complete path to UFS storage. The installed Debian has not yet
run on mainline. Per-run history through ML069 is preserved byte-for-byte in
[the ML069 snapshot](docs/archive/roadmaps/GOAL_THROUGH_ML069_MAINLINE_UFS_2026-11-29.md);
each run's report remains the authoritative record.

| Area | Proven on mainline | Evidence |
| --- | --- | --- |
| Boot | uniLoader → mainline Linux + g0q DTB + RAM initramfs (current runs use the 7.2.11 floor kernel); packaged Debian SysVinit as initial PID 1 on the RAM root | [ML021](docs/reports/S22PLUS_MAINLINE_ML021_RUN_2026-11-04.md), [ML022](docs/reports/S22PLUS_MAINLINE_ML022_RUN_2026-11-04.md) |
| Access | USB NCM; fixed unprivileged SSH; rc2 start, nonroot SSH and rc6 stop in one boot (RAM root) | [ML026](docs/reports/S22PLUS_MAINLINE_ML026_RUN_2026-11-05.md), [ML028](docs/reports/S22PLUS_MAINLINE_ML028_RUN_2026-11-05.md) |
| USB without replug | One MAX77705 `COM_USB` write configures the gadget with no cable change. The mechanism, and which kernel component should own the write, are open. | [Route run](docs/reports/S22PLUS_MAINLINE_MAX77705_ROUTE_RUN_2026-11-26.md) |
| Return to Android | PID 1's timer child issues `RESTART2("download")` at guest BOOTTIME 555 s; the owner restores original A and checks health. Route-timer run 5 was the first fully hands-off cycle. | [Run 5](docs/reports/S22PLUS_MAINLINE_MAX77705_ROUTE_TIMER_RUN5_2026-11-27.md), [run 6](docs/reports/S22PLUS_MAINLINE_MAX77705_ROUTE_TIMER_RUN6_2026-11-27.md) |
| UFS link | V13 link startup, Device Present, 60 s witness floor | [ML054](docs/reports/S22PLUS_MAINLINE_ML054_UFS_ROUTE_RUN_2026-11-27.md), [ML056](docs/reports/S22PLUS_MAINLINE_ML056_UFS_BOOT_FLOOR_RUN_2026-11-27.md) |
| UFS raw I/O | Polled UTP reads of capacity, GPT and a test block; one FUA write that persisted across reboot and that stock Android read back; 4 of 4 stability runs | [ML059](docs/reports/S22PLUS_MAINLINE_ML059_UFS_STORAGE_READ_PASS_2026-11-28.md), [ML060–061](docs/reports/S22PLUS_MAINLINE_ML060_ML061_UFS_PERSISTENCE_PASS_2026-11-28.md), [ML062–065](docs/reports/S22PLUS_MAINLINE_ML062_ML065_UFS_STABILITY_PASS_2026-11-28.md) |
| Upstream UFS stack | Upstream `ufshcd`/`ufs-qcom`/QMP PHY take the controller over at HS-G4 ×2 under a deny-by-default write gate; GPT and test block read through the block layer | [ML066](docs/reports/S22PLUS_MAINLINE_ML066_UFS_UPSTREAM_HANDOVER_PASS_2026-11-29.md) |
| native_data filesystem | In-kernel ext4 read-only mount with six root files matching (2 of 2). A read-write mount replayed the journal, left the filesystem clean and wrote marker sequence 1, read back; every write landed inside native_data. | [ML067](docs/reports/S22PLUS_MAINLINE_ML067_UFS_NATIVE_MOUNT_PASS_2026-11-29.md), [ML069](docs/reports/S22PLUS_MAINLINE_ML069_UFS_NATIVE_WRITE_PASS_2026-11-29.md) |

ML056–ML069 are 14 consecutive UFS link completions, and ML059–ML069 are 11
consecutive completed storage stages. Every mainline run closed
`ANDROID_CLOSED_HEALTHY`, and ML062–ML069 needed no physical action, replug
or host recovery step.

**Not yet on mainline:**
- the installed native_data Debian as PID 1. It ran on the FYG8 vendor kernel
  (P425–P462: SSH, services, packages, reboot retention), but vendor-route
  results do not transfer to mainline;
- SSH on a persistent root, package installation, service lifecycle and
  reboot retention;
- staying up: every run must end before the BOOTTIME ceiling, and the timer
  forces Download;
- more than one CPU (the command line sets `maxcpus=1`);
- frequency, thermal, battery and charge control. The write gate also keeps
  UFS clock gating and runtime power management off;
- watchdog and stall recovery (the Gunyah watchdog ABI is studied in
  [H0](docs/reports/S22PLUS_MAINLINE_GUNYAH_WATCHDOG_ABI_H0_2026-11-05.md)
  only), and a full Debian shutdown;
- a rescue path independent of Android, and Wi-Fi.

## Milestone status

The milestones are defined in [Milestones toward the final server](#milestones-toward-the-final-server).

| # | Milestone | Status |
| --- | --- | --- |
| 1 | Mainline boot and access | **Done on the RAM root.** Boot, USB and recovery are claimed separately (ML021–ML028); the route write removed the replug. |
| 2 | Power and recoverability | **Open.** Only the timer-driven Download return exists. Watchdog is H0 only; frequency, thermal, battery and charging are untouched. |
| 3 | Protected Debian integration | **Storage half done.** Read-only UFS, journal replay and writes confined to native_data are proven (ML066–ML069). Remaining: full current-root admission before installed execution, which is step 5a. |
| 4 | Useful persistent runtime | **Next.** None of it is on mainline yet. |
| 5 | Resident recovery and updates | Open. |
| 6 | Android retirement | Open. |

## Operator roadmap

The operator's 2026-11-27 roadmap, steps 1 to 4, is done:

| Step | Content | Runs | Outcome |
| --- | --- | --- | --- |
| 1 | Shorter wait | ML055, ML056 | 60 s witness floor; session 424 s → 202 s |
| 2 | UFS read/write and persistence | ML057–ML061 | First raw reads; one FUA write persisted and Android read it |
| 3 | Stability | ML062–ML065 | 4 of 4 healthy, pattern present each time |
| 4 | Upstream driver handover | ML066–ML069 | 4b handover (report V18), 4c read-only mount (V19), 4d writable mount (V20) |

The step 4 design, gate and contract text are in
[the UFS route policy](docs/operations/S22PLUS_MAINLINE_UFS_ROUTE_V1.md) and the
[4b](docs/reports/S22PLUS_MAINLINE_UFS_UPSTREAM_4B_H0_2026-11-28.md),
[4c](docs/reports/S22PLUS_MAINLINE_UFS_NATIVE_MOUNT_4C_H0_2026-11-29.md) and
[4d](docs/reports/S22PLUS_MAINLINE_UFS_NATIVE_WRITE_4D_H0_2026-11-29.md) H0 reports.

**Step 5 (selected 2026-11-29): boot the native_data Debian on mainline.**
The operator confirmed 5a followed by 5b on December 1. [The first 5a ARM64 VM and handset census build](docs/reports/S22PLUS_MAINLINE_DEBIAN_ROOT_5A_H0_2026-12-01.md) establish a read-only comparison and installed PID 1 witness. The [December 2 handset census](docs/reports/S22PLUS_MAINLINE_DEBIAN_ROOT_CENSUS_V21_RUN_2026-12-02.md) matched all 8,175 archived boot inputs and restored original Android. It counted three changed non-boot rows and 69 unlisted names (VM 63). The [V22 path comparison](docs/reports/S22PLUS_MAINLINE_ROOT_DELTA_V22_H0_2026-12-02.md) locates the differences in VM fixtures, including a startup-directory change with identical V21 counts. The [V22 handset result](docs/reports/S22PLUS_MAINLINE_ROOT_DELTA_V22_RUN_2026-12-02.md) located the three changed rows and accounted for all six additional name fingerprints; original Android returned healthy.
- **5a. Root switch.** On December 2 the operator selected a read-only first handoff with minimal RAM startup configuration, the installed UFS init as PID 1, and timed original-Android return. Persistent startup writes belong to a later scope. The [read-only installed PID 1 pilot](docs/reports/S22PLUS_MAINLINE_READONLY_PID1_HANDOFF_H0_2026-12-02.md) now has a qualified boot-only AP and an authenticated two-record VM return. The [single-operation physical profile](docs/operations/S22PLUS_MAINLINE_RO_PID1_V1.md) binds the reviewed AP to immediate original-A return after both reports. The [first handset handoff](docs/reports/S22PLUS_MAINLINE_READONLY_PID1_RUN_2026-12-02.md) passed the UFS census, returned EBUSY without installed-PID-1 proof, and closed healthy on original Android in 166.12 seconds. Four VM comparisons isolated a pending exclusive block claim as a timing-dependent explanation.
- **5b. Access.** From another machine on the Wi-Fi LAN, authenticate over SSH and verify the session runs on the installed native_data root.
- **5c. Stay up.** Run past the BOOTTIME ceiling. This needs a contract
  change and a recovery redesign, because recovery would then depend on
  physical Download.

Candidate later steps, not yet selected: SMP and CPU frequency; thermal,
battery and charge policy; watchdog and stall recovery; restoring UFS power
management; a resident rescue path and versioned updates; Android retirement.

Working rule (operator, 2026-11-29): build new functionality first. Repeat
runs are proposed only when the operator asks for them.

## Open questions carried forward

**Wi-Fi research remains open (2026-11-30).** Original-session Carbon turn
63 challenged the evidence and prioritized the combined RC0 report image.
The 101- and 104-member integrated archives require a virtual board marker.
The 104-member startup refused the exact g0q compatible strings in QEMU.
The 99-member report package now records BAR0 and BAR2. Authenticated guest
captures distinguished allocated and zero records with identical PCI headers.
The packaged handset selector rejected the generic host. Physical USB routing,
return and handset RC0 enumeration remain open. The original Carbon
conversation returned a provider quota error on turn 64.
The report was retrieved after late initial USB-controller arrival and after
service restart on a continuously present virtual controller. Removal and
return of the virtual controller driver left the report present but its USB
function unbound. Stock USB state changes overlapped 22 of 162 Wi-Fi PCI
power cycles. Live stock D0 confirmed the PCI driver and Android USB selection,
but all three samples lacked readable PCI runtime counters.
[Controller replacement and stock Wi-Fi power cycles](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#does-the-report-survive-replacement-of-the-usb-controller).
[Packaged BAR report and USB collection](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#what-bar-information-reaches-the-collector-from-the-packaged-report) · [Report startup and outer boot package](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#which-report-actually-starts-with-the-handset-board-identity).
[Combined report image and same-session countercheck](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#integrated-report-archive-and-the-original-carbon-review).
Archived FYG8 Android logs show 162 ordered runtime PCI suspend/resume
cycles. In two guest comparisons, identical cleared host-visible ring
metadata accompanied both a working connection and loss requiring a new
firmware transfer. The additional reset criterion stays experimental.
Debian ifupdown restored a static address on the replacement station in both
mailbox modes when configured for hotplug. The Debian package hooks now
also start WPA2 and DHCP on first add and after replacement. Two independent
guests verified the new lease, route, DNS answer and 64 UDP replies. The
integrated coldplug case required a working WCC load path. A USB report subnet
inside the Wi-Fi subnet diverted traffic to the AP's gateway in the combined
guest. A one-script H0 change isolated the USB interface and SSH listener.
The ordinary Wi-Fi client then reached the AP and the collector recovered the
sealed report even with identical USB and Wi-Fi addresses. A collector now
distinguishes replacement of the interface, receipt of a DHCP lease and
application reachability in QEMU. An awake-reprobe control showed why the
interface at PM preparation matters. In 106 of 162 stock Wi-Fi runtime-PM
cycles, both USB wake sources were sampled active while RC0 held reset.
The linked mainline DWC3 device-role path can return success after a failed
gadget reconnect. Physical RC0 enumeration and USB readback after a real
controller resume remain open.
Stock runtime reset release to link initialization measured 13.852–27.581 ms
in 162 cycles. The mainline host in QEMU missed an endpoint that became
ready during its final sleep. One final read recovered both headers on the
first scan. Invalid modeled status could still yield a link-up message and
an empty port. Keep the physical cold-start header observation open.
[RC0 final-sample and register-validity comparisons](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#can-rc0-miss-an-endpoint-that-finishes-training-during-the-final-wait).
The earlier three training reports failed the normal completeness checker
because a diagnostic followed its final record. The repaired producer passed
nine paired USB guest runs. With a stale cached endpoint, all three fresh
headers were all ones. Two other runs logged link-up with no endpoint. The
104-member VM-gated archive passed emulated loader handoff on the baseline kernel.
[Collector results and limits of link messages](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#can-the-normal-collector-distinguish-a-link-message-from-readable-pci-headers).
Ten stock power-on sequences now cover reset release through the firmware
banner. Six also preserve the first link and intermediate power-off. Stock
and mainline agree on the default CLKREQ pin state. Only stock declares a
GPIO sleep state, and the tested mainline consumer needed an explicit
selection to apply it. The stock DHD L1SS startup print calls an empty hook.
[Stock startup timing and the CLKREQ sleep state](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#what-do-the-stock-power-on-logs-and-clkreq-pin-states-establish).
One of the ten retained Android startups continues through successful
association, EAPOL M1–M4 and a DHCP ACK 6.051 s after the firmware banner.
The local address applied on that boot remains unmeasured. When an AP
appeared late on Debian, udhcpc had already exited before association. The BusyBox
station image now keeps DHCP discovery running and recovers without a new join.
[Late AP and DHCP results](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#can-the-station-acquire-an-address-when-the-ap-appears-after-boot).
[Post-resume station evidence and stock USB wake samples](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#what-can-a-collector-establish-about-the-station-after-resume).
[USB and Wi-Fi route coexistence](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#can-the-usb-report-survive-a-wi-fi-route-change).
[Debian network restoration after reprobe](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#does-debian-restore-a-usable-network-after-the-radio-is-replaced).
[Stock PCI retention and recovery of the station](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#what-survives-a-stock-pci-suspend-and-when-does-a-station-need-fresh-firmware).
On a runtime-suspended virtual PCI bridge, the header report obtained both
IDs in three samples. In each sample Linux resumed and suspended the
bridge between the two status snapshots. The endpoint header, link speed
and width produced one parent resume request each. A header-only comparison
that skipped those link attributes still resumed the bridge. Physical
pre-read link power remains unmeasured.
[Runtime power during enumeration reads](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#can-the-pci-report-wake-the-bridge-it-observes).
RC0's domain is explicitly 0 in the Wi-Fi DT. The retained kernel programs
primary bus 0 and secondary bus 1 before scanning; two stock boot archives
report the same addresses. Reversing host probe order preserved those
addresses when the domains were fixed. A virtual bridge that kept bus 5
instead still exposed the Broadcom ID, and the report returned
`other_topology`. The original board selector rejected the modeled driver.
[PCI domain and secondary bus](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#does-the-rc0-address-depend-on-probe-order).
On a virtual RRS-capable root, the early report sealed before Linux finished
retrying the endpoint ID. An independent collector downloaded three misses;
the kernel later registered the endpoint and both live headers matched.
A second authenticated download still contained the original three misses.
All-ones and device-not-found controls needed a fresh virtual rescan.
Stock records give valid ID timings but do not identify an RRS response.
[Late enumeration and the sealed report](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#can-the-endpoint-appear-after-all-three-samples).

Seven retained S22+ kernel root/endpoint setup pairs span 7.407–100.451 ms.
The board report retains first configuration samples and separate kernel message times.
A 90-second guest window caught the endpoint at 87.121 s after the 42-second case missed it.
[First header timing and USB retrieval](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#when-do-the-root-port-and-wi-fi-endpoint-first-appear).
Physical mainline timings remain open. Two stock endpoint subsystem-control words show reset status clear;
the stock driver also has a branch for an already-active reset that the
packaged station driver does not take before requesting reset.
[Late USB receipt and stock reset diagnostic](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#retrieving-late-pci-registration-over-usb).
Nine retained successful stock startups now join both ends' L1 settings
to a reset-idle start. In a VM, a reset timeout left the packaged driver's
endpoint L1 setting disabled even after a successful second probe and
traffic. Checking for a prior reset first preserved the original setting
in the comparator. Neither the frequency of overlapping resets on hardware
nor the mainline root-side ASPM sequence is established.
[Reset already in progress and link power after reprobe](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#what-happens-when-the-station-enters-probe-during-a-reset).
On the retained Wi-Fi kernel, PCI discovery enabled L1 at both ends of a
capable virtual link. After the packaged station timed out, the root kept
L1 enabled, the endpoint disabled it and sysfs still reported L1 enabled
through successful WPA2 traffic. The optional two-port reader delivered
this distinction over authenticated USB. A fresh stock D0 left the live
policy unmeasured. Physical mainline link power and the station's response
to loss of radio state during suspend remain open.
[Two-port L1 evidence and policy cache](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#who-sets-l1-and-does-the-policy-file-reflect-both-registers).
During real Linux suspend-to-idle in a VM, an acknowledged sleep and a
nonzero mask still allowed the earlier station driver to return success
after the peer lost association or rings. The successor now reconciles an
explicit firmware “not associated” response. On both mailbox routes the
same supplicant reconnected, the independent AP verified a second matching
pairwise key and all 64 UDP exchanges returned. Key-only loss and silent
control rings still need separate recovery; handset resume is unmeasured.
[Station association after resume](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#does-a-successful-pci-resume-recover-the-station-connection).

The packaged station driver
now performs cold core discovery on a modeled PCIe endpoint. It read all 21
RAM banks recorded by stock, and both authenticated H0 configurations carried
64 checked UDP round trips before and after group rekey. The handset's
enumeration ROM, physical bank settling time and mainline association remain open.
The successor package matches the stock 10 µs bank-selection delay.
The earlier reader undercounted RAM by 96 KiB on the delayed-register model.
All 16 distinct retained stock bank sequences recorded a SYSMEM reset.
In a virtual endpoint the station package accepted retained geometry while
the core still indicated it was down. A private comparator with one reset
and a readiness check withheld the firmware transfer in that case.
An instruction emulator ran the actual FYG8 radio firmware from the reset
vector written by the packaged Linux driver. It located the modeled ARM and
memory cores, copied 16,600 parameter bytes and the fresh seed, and reached
an ARM clock-status read. Without the peer supplying readiness, the host
timed out with zero firmware control commands. The corrected bench waits
for CPU reset deassertion as well as halt clear. Keeping reset asserted
prevented all radio instruction execution. Linux and the radio consumed
the same modeled seven-core table under two descriptor orders. A separate
QEMU execution reproduced the early data handoff. With fast-clock status
still pending, the radio entered its declared on-chip ROM before a second
status poll. The FYG8 station, manufacturing and monitor binaries all
describe the same separate ROM range. Both stock and earlier Linux NVRAM
frames passed the firmware's early copy, with their respective lengths.
The real clock response and ROM contents remain unknown. Nine distinct
stock startup traces showed the shared pointer 361–366 ms after CPU release.
Five pointers were below the 4 MiB PCI window boundary and four were above
it. The station package consumed all nine modeled time/address pairs.
The latest BCM4389 station module updates and reads back only the ASPM bits
of PCIe Link Control around function reset. The prior driver could reach
UDP while that configuration write was rejected by the virtual endpoint.
On turn 49 in the original Carbon session, the reviewer withdrew overall
closure and proposed testing all three MAC resets. The packaged two-reset,
all-three and no-direct-MAC-reset comparators all reached the same radio
clock dependency. Stock took the FLR-capable branch in nine successful
startup sequences. After seeing those results on turn 50 in the same
session, Carbon withdrew its all-three reset recommendation and its
nonstandard-FLR objection. The next physical discriminator is a retrieved
sealed report with fresh RC0 bridge and endpoint configuration headers.
The header reads are sequential. Removing and rescanning a virtual endpoint
yielded match, absent, match across one sealed report. Check topology and
both IDs together within each sample. Fresh stock D0 identified the endpoint
driver but could not read PCI configuration as the Android shell. An optional
H0 report image distinguishes a set or clear advertised FLR bit from missing
access. Its synchronous read can delay the report. The retained header-only
image remains the first physical discriminator. The host collection and recovery path for
that image is still open. Its Debian PID 1 and 30 USB/PHY/I²C device-tree
nodes match the retained ML069 setup, but its startup omits the old route
and timed-return actor. The unchanged historical USB decoder rejected the
new gadget in four offline captures. On the selected stock Android link the
host measured 5000 Mbps and Android named `a600000.dwc3`. The historical
mainline USB2 path was empty. The mainline report image selects `a600000.usb`.
Independent Linux gadget and collector guests retrieved the same sealed
file after a virtual USB disconnect and reimport. SSH was unreachable
across the isolated virtio underlay alone. A virtual empty PCI port and
a populated one both returned reports with their respective observations.
The timer and supply startup now have separate H0 evidence. Four guest
boots recorded the original timer notice near 555 s. A blocked PCI read
did not delay it. A stopped timer task that resumed well before 555 s
could still miss the window. The absolute-time comparator is VM only.
An authenticated report was also retrieved after deliberately losing the
timer child. On the virtual GPIO controller the built-in WLAN regulator
owned its line low before the userspace observer started. With a delayed
supplier, the real PCI power-control framework voted the line high after
binding. Removing the supply phandle let the mock host bind with the line
still low. The original board readiness checks passed with a virtual NVMEM
provider and the kernel's real reboot-mode class, without any cell data
access. Physical GPIO 80, QMP lock, RC0 enumeration and return under the
Wi-Fi image remain open.
[Timer, readiness and power sequencing](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#timing-of-the-return-actor-the-report-and-the-wlan-supply).
The stock RC0 driver printed Gen2 ×1 from one controller read in 24
retained current-state observations. The original mainline reporter read
speed and width separately and combined different states in a guest.
An optional H0 image records one raw PCIe Link Status word per function.
The root and endpoint can still disagree because they are sampled in sequence;
an empty virtual root also returned nonzero rate and width fields.
The header-only archive remains the first handset discriminator.
[Stock and mainline PCIe link readouts](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#which-pcie-link-state-did-the-observer-actually-read).
The retained MAX77705 route logic has now retrieved a report between Linux
guests through the actual i2c-dev interface and a digital switch model. A
single early discovery missed an adapter published four seconds later. A
bounded wait for its exact parent and character node allowed the first
bus access and report retrieval. The stock driver logged 400 kHz on this
controller. The mainline DT selects a driver default of 100 kHz. Both
the old and Wi-Fi kernels published a virtual GENI FIFO adapter on valid
inputs and withheld it on incompatible ones. Seven historical handset route
captures now establish a working PMIC transaction with the GPI supplier
disabled and no GPI module in RAM. The historical kernel therefore used its
FIFO/SE-DMA branch. Exact-build stock D0 independently saw 988 additional
direct controller interrupts. The present Wi-Fi kernel completed USB report
retrieval through a register-level FIFO peer in two guest configurations.
Its handset switch route, NCM retrieval and RC0 enumeration remain open.
[Physical route captures and FIFO controls](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#which-i²c-mode-carried-the-earlier-handset-route). Carbon reviewed this unit
on turn 63 of the original conversation after the turn-62 quota reset.
[Route and I²C adapter startup](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#bringing-up-the-usb-report-route-when-the-i²c-adapter-arrives-late).
The retained report archive's static `/dev/null` masked a missing devtmpfs
mount. In a SysV guest the adapter was present in sysfs but its character
node never appeared. A one-file successor mounts devtmpfs on an unmounted
device directory. With the virtual route fixture it delivered the sealed
report after late adapter and USB-controller publication. Existing device
mounts, wrong-parent and charger-only controls kept their expected behavior.
A separate PCI inventory saw the virtual Broadcom endpoint even while the
exact report correctly rejected its generic host. Stock D0 found a bound
route controller; two exact-build Android kernel configs disable i2c-dev.
The new H0 loader carries the corrected RAM, the original kernel and DT.
Its physical route, timed return and RC0 result are still open.
[Report startup, device nodes and exact host selection](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#device-nodes-and-the-original-enumeration-report-image).
The board report now has an H0 archive with a g0q USB route and real timed restart.
It delivered a same-boot report through a modeled switch and the Linux GENI driver.
Waiting for the named UDC fixed a lost report path at 17 seconds of publication delay.
Four of six historical route-timer closures identify Download in the automatic window.
In guests, a refused reboot-mode write still produced a restart and retained the old byte.
The physical Wi-Fi route, endpoint, Download trigger and Android return remain open.
[Board report and timed return](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#can-the-board-report-reach-usb-and-still-request-the-timed-return) ·
[Earlier timer admission and property-order controls](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#does-the-retrieved-report-depend-on-timer-admission).
[Stock calibration selection and guest readback](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#which-board-calibration-reached-the-wi-fi-endpoint) identified retail NVRAM on overlay 10. Equal-length frames with different bytes shared a token, and an ineffective board file could mask a working generic file. Both FYG8 board files contain the same address. Both stock bug reports
record random address generation. The [selected profile and AP lease checks](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#does-the-debian-profile-carry-androids-randomized-station-address) showed the Debian profile inherits its MAC policy. Three guest boots kept the modeled firmware address through authorization and DHCP. Two Linux station builds kept the board
address when the virtual firmware returned it. Both replaced the one
upstream-known template when the peer accepted the change. The physical
mainline address source and station policy are unmeasured. Four Debian
address policies completed WPA2 and 64 checked UDP round trips each
across independent guests; the station and AP agreed on the selected address.
Two rejected-change controls withheld association during observation.
[Station address selection](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#which-address-does-the-station-publish-on-attachment).
Debian udev matched the PCI alias on both boot coldplug and a later kernel
PCI add event. The retained kernel's empty module-helper path then left the
WCC supplier unloaded and the function unbound. With indexed modules and
a working helper, the current station package associated and exchanged 64
UDP round trips on both discovery paths. With duplicate module names,
the module selected by depmod determined whether the target alias existed.
[Debian driver loading](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#can-debian-load-the-station-from-the-pci-device-event).
The original ML069 SysV init also ran the Debian station as its child.
The retained Debian bootstrap host fixture has the `S02udev` script and
kmod but lacks the udev package. The script exits zero with the daemon
absent. With the packaged daemon, indexed station modules and either
the module helper or a WCC post-softdep, separate guest pairs completed
WPA2 and 64 UDP exchanges through that exact Debian startup script.
[Debian PID 1 and the udev boot script](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#does-the-original-debian-init-and-boot-script-start-the-station).
Stock D0 now joins the bound Wi-Fi PCI function to its single IRQ vector and the
exact DHD action on ITS-MSI. Its eight-CPU count increased by four over three
seconds. The shipped driver skips the mailbox cause read on MSI. In ARM64
guests, clearing that cause before either packaged driver read stopped startup.
A private g0q comparator handled both timings and completed 64 UDP round trips
in each case. One empty vector with no posted reply produced no wiphy.
The previous station package timed out even with a D3 acknowledgement in the
legacy word. The private successor selects the ring or word route from the
shared firmware header. The exact rebuilt modules completed two Linux system
suspend/hot-return cycles in four guest configurations and retained service
across 192 checked UDP round trips per guest. A continuing WPA2 supplicant
reconnected, reauthorized and exchanged fresh traffic over each modeled route
when the virtual AP stayed available. A QEMU-only module supplied the wake.
On stock the separate GPIO 185 host-wake interrupt and the PCI MSI counter
both advanced. The H0 station driver now claims GPIO 185 separately from PCI
MSI or INTx. An independent peripheral alarm returned the suspended guest
with wake enabled. The disabled-policy control needed a reference IRQ.
On both modeled D3 routes the same WPA2 supplicant reconnected and checked
64 fresh UDP replies. A level already asserted at suspend entry caused an
early return. The board overlay preserves INTA and selects pull-down/2 mA.
Linux resolved the board route to PDC 112 and GIC INTID 659. The live guest
delivery used a lower GIC input, and the wake assertion came from a virtual
RTC. Real radio wake and wake-filter programming remain unmeasured.
[Driver, board overlay and wake controls](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#delivering-board-host-wake-through-a-bound-pci-station).
With a station wake pattern installed, the virtual AP and station retained one
WPA2 association across sleep and checked 64 fresh UDP replies after resume.
The packaged driver also slept when the modeled firmware rejected the pattern
or its activation. A private comparator returned the error, restored power mode
and completed a second suspend on the same association. Two accepted patterns
exposed a separate reporting error. The peer matched the second but Linux
reported the first. A comparator preserved wake and withheld the ambiguous index.
Retail filter acceptance, rekey during sleep and physical wake remain open.
[Packet filter, connected sleep and wake attribution](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#staying-associated-through-sleep-and-checking-packet-triggered-wake).
An independent ARM64 AP now sends traffic and rekeys while the station kernel
sleeps. A filtered UDP match could remain latched until a separate reference
interrupt woke the station. With a prompt wake, AP rekey and data passed on
the same association. With a ten-second sleep, the AP revoked authorization
while the station still reported COMPLETED. Data timed out until explicit
reassociation. The rebuilt H0 station handles GTK-only and combined wake
causes and propagates wake-filter setup failures. The shipped FYG8 DHD table
has no cfg80211 rekey-data callback, and its static WoWLAN flags omit GTK.
Retail offload remains open.
[Independent AP, rekey and packaged station](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#an-independently-running-ap-during-station-sleep).
The independent AP now sends tagged UDP datagrams to a socket held open
across station sleep. A cause-only match produced a pattern notification
without delivering the datagram. When the model retained and posted the
actual frame, the socket received it even on reference wake with no firmware
cause. Both revision-6 and revision-7 completion layouts passed. The shipped
DHD RX handler counts a marked completion. Two same-boot stock D0 reads exposed
aggregate wlan0 RX statistics and IRQ counts, without per-packet attribution.
Real radio retention and physical mainline enumeration remain open.
[Wake notification and actual socket delivery](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#does-the-waking-datagram-reach-the-station-socket).
Physical mainline enumeration, sleep residency, wake source, firmware cause
timing and RF service remain open. [Stock IRQ](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#in-band-wi-fi-interrupts-on-stock-and-the-mainline-station-driver) and [sleep and reconnection evidence](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#negotiated-sleep-authenticated-reconnection-and-the-handset-wake-line).

The cumulative H0 brcmfmac
port now handles the stock 4 MiB PCI memory window. On a virtual endpoint
with the measured BAR sizes, the retail firmware and packed NVRAM matched
byte for byte. A simulated firmware reply led to five configured rings and
a host-ready notification with either chip or host index storage. Two
selector failures prevented CPU release. A later failure prevented host-ready.
The physical RC0 link, chip execution, board-data acceptance and packet
transfer on mainline remain open. The successor now packs retail board data with the same
length token logged in both stock boots. The windowed PCI endpoint now consumes the actual DMA
submission ring. Seven ARM64 guests distinguish the first reply, revision,
38 CLM acknowledgements, country readback and missing MSI. The positive
control bytes match the Samsung encoder. A rebind and the cold-resume branch
restaged firmware and CLM after losing the selector. A missing file produced
no radio CPU release. Hot-PM comparisons found ordinary response, event
and data-buffer reposts after D3. A test candidate deferred them until wake
and delivered 80 matched Ethernet frames to a guest socket. An integrated TX peer now checks station
flow creation, frame bytes, ring wraps and completion handling. A private
PM candidate refused sleep with 16 accepted packets even before the first
DMA posting. The packaged port also queues the first packet before the flow
worker is published. The normal PCI probe and asynchronous setup now register a
managed wlan0 on the windowed model. Debian iw completed a scan and open
association. Two endpoint configurations each carried one ARP exchange and
64 checked UDP round trips. Controls distinguished a missing reply, a wrong
reply with a valid checksum, and a checksum error. On November 30, Debian
hostapd and wpa_supplicant completed host-managed WPA2 and group rekeying on
this same PCI path. Each of two index/header configurations delivered 64 UDP
round trips before and 64 after the rekey. A mismatched secret left the AP
unauthorized. The g0q port now distinguishes a complete firmware-supplicant
probe and Samsung's NOTREADY indication from a short reply, a different
firmware error, or no reply. Physical mainline operation, the stock phone's
authentication path and runtime enable failure after a positive probe remain open.
[WPA2 and firmware-supplicant selection](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#wpa2-over-pci-and-firmware-supplicant-selection).
[Managed station and socket evidence](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#managed-station-and-ipv4-over-the-windowed-pci-endpoint).
See the [TCM window results](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#windowed-access-in-the-cumulative-port)
and [board-data comparison](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#stock-nvram-framing-through-the-windowed-driver).

The enumeration RAM package now arms a passive two-line GPIO observer before
loading QMP. In ARM64 guests the host returned success with either the enable
supply or the reset descriptor absent. The observer retained output requests
and exposed when its buffer filled. Initial line level at bootloader handoff
and the physical RC0 link remain unmeasured. Both stock PCI scans advertise
D3cold PME and log registration of a separate WLAN host-wake IRQ. A linked
DesignWare suspend test kept WLAN enable high for an active link with a
wake-enabled D3hot endpoint supporting D3cold PME; the same virtual endpoint
lost enable when the host reported link down. The live stock wake setting and
the signal used to wake a suspended handset remain unknown.
[Root-port wake decisions](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#root-port-power-retention-and-stock-wake-evidence).
[Power sequencing and observer controls](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#radio-enable-and-reset-before-enumeration).

A new stock D0 on the same FYG8 boot resolved the USB HS PHY's vdd and
RC0's vreg-0p9 regulator links to L5. Both selected device trees reference
the same regulator child for these inputs. Seven ARM64 regulator tests
exercised USB-first and Wi-Fi-first startup, failed votes, a USB clock
failure and consumer restart. The modeled L5 disable command occurred
only when the final consumer released it.
[Shared rail evidence](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#shared-power-for-the-usb-and-pcie-phys).

An H0 Debian RAM image now publishes the three PCI/GPIO samples as one
same-boot file and serves it with a fixed, unprivileged SSH command. Across
an emulated USB NCM link, the host recovered the identical file after a
disconnect during transfer. The service waits for its address on usb0 and
can start after evidence collection. [Routed-host tests](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#can-a-routed-linux-host-collect-the-wi-fi-usb-reports) recovered both sealed reports on a selected virtual port at 12 and 480 Mb/s with isolated collector routing. The handset USB route, retrieval during
a real mainline Wi-Fi boot, and recovery of evidence after reboot remain open. [A routed host verified the first station and link files across a same-boot virtual USB reconnect.](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#can-the-host-verify-the-first-station-and-link-reports-after-usb-reconnects)
The same kernel, RC0 board tree and report-service RAM archive are now linked
in one H0 uniLoader binary. ARM64 emulation reached the first kernel instruction
both at the staging address and after relocation. The final initrd contents
matched the archive. The physical loader, board USB provisioning and RC0
enumeration remain separate open checks.
[Combined loader handoff](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#combined-loader-to-kernel-handoff).
[Report retrieval and same-boot reconnect](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#retrieving-the-enumeration-report-over-usb-ncm).

The successor H0 image creates its own configfs NCM function when the
expected UDC appears, configures the netdevice returned by that function,
then starts the fixed report service. With a delayed host driver the UDC
could report configured while the gadget had no carrier. Nineteen host
captures passed across the new guest series; one banner timeout remains
unexplained. The board UDC identity, physical cable route and RC0 observation
still need a handset run with suitable authority.
[Self-provisioned NCM observations](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#provisioning-the-report-gadget-in-the-ram-image).

The exact stock FYG8 board
uses BCM4389C1 on RC0 at Gen2 ×1. Two stock boot archives show a first
enumeration, power off, then a second link followed by FLR and firmware
startup. After ARM release the chip published its shared pointer in
362–366 ms. The first matched EDL reply took 1.182–1.302 ms from request.
The returned revision and successful CLM download are independently visible.
Fresh unprivileged D0 reports the stock Android framework country as KR.

The UFS-disabled [Debian station archive](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#can-the-board-ram-bring-up-a-debian-wi-fi-station) now carries the g0q DT, FullMAC modules, retail files, Wi-Fi configuration and USB reports.
Preinit can succeed without CLM. A revision error allowed 64 UDP replies. A version error stopped preinit.
Stock requested 352 input/output bytes. Its identity print requires at least 46 returned. Retail acceptance of 68 is open.
[Chip response and preinit](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#which-chip-identity-survived-a-failed-firmware-revision-query) · [Revision wire lengths](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#what-length-did-revision-command-98-carry-on-pcie).
Two guest boots disconnected eight times each. The [channel-width correction](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#why-did-the-modeled-station-disconnect-every-minute) yielded one join and zero disassociations through 555 s. [6 GHz reports](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#does-the-6-ghz-channel-survive-a-roam-report-to-debian) now match 230 descriptors and select the correct BSS after a modeled roam. An active 5975 MHz scan is rejected before firmware submission. Physical 6 GHz service remains open.
The complete port corrects BCM4389 scan/BSS conversions and matches 230 Samsung channel formats. A station-only HE fixture lists 60 static frequencies in
both layouts. Only normalized hardware values match all 60 primary numbers.
Four entries in one stock wificond log list those 60 frequencies,
including 5935 MHz. The WIPS service separately reports a count of 59. Debian SAE/PMF and bidirectional traffic passed at 5975 MHz
on software radios.

The private FullMAC build now discovers a station band from a modeled firmware
channel list. Eleven host cases cover filtering and refresh. With the original
driver regulatory rules, all 60 listed 6 GHz channels are disabled in QEMU.
On a synthetic 5975 MHz BSS, the real Debian iwd request reached the WCC
passphrase command with required management-frame protection. The Debian
wpa_supplicant request at 5180 MHz stopped at key management with −22 when
legacy SAE was advertised. The stock phone's shell lacked iw for a channel
readback. Physical mainline Wi-Fi operation remains unproved. [The sealed Debian link report now includes driver-reported width between two matching completed status reads.](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#when-does-the-sealed-link-report-publish-a-width)

Same-boot stock D0 again reported 5745 MHz 802.11ac PSK at 390/780 Mbps TX/RX. [The mounted Wi-Fi framework and service JARs matched the factory disassembly inputs.](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#does-the-stock-wi-fi-code-examined-offline-match-the-mounted-s22-files) [Stock histogram and mainline last-frame measurements](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#what-do-the-390-and-780-mbps-station-readings-measure) differ, and the rate pair admits multiple PHY modes. [The selected stock network was observed at 5745 MHz, and the Debian guest joined channel 149 and passed 64 UDP exchanges.](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#can-the-station-join-on-the-selected-stock-networks-observed-channel) [An August stock teardown recorded 80 MHz on that primary. Debian width and BSS advertisement were compared with independent AP and traffic controls.](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#what-channel-width-did-stock-dhd-record-on-5745-mhz)
The new private port implements the shipped −23-only legacy inventory fallback.
Eighteen cases distinguish transport and firmware replies. Four QEMU
attach/detach rounds exercised the real message-buffer and wiphy paths with
a software responder. All 16 queries completed, and the tested DMA map/unmap
counts matched. The two stock boots selected per-ring SEQNUM. Its ARM64
model accepts modulo-253 wraps and bounds the final poll; hardware timing
and non-EDL operation remain unmeasured.

Both stock boots found the CLM blob. The shipped country customizer then
preserves the requested KR/0 revision; its KR/48 table applies on the other
branch. The private port verifies the full country tuple around inventory.
After a refresh failure, the first ordinary primary station open recovered
the observation at KR without changing country. The 2.4/5 GHz controls
remained available and the actual driver rules still disabled 6 GHz.

The final H0 port implements negotiated SEQNUM processing for all three
completion rings. Two guest runs returned 520 Ethernet payloads intact,
including 130 full-MTU payloads, through real Linux netdevices and brcmfmac
with a software peer. Two stock runtime resumes ended 22.831 and 23.436 ms
after entry, following endpoint reset release and a Gen2 ×1 link. Linux
system-PM function tests cover modeled mailbox replies and worker lifetime.

Two isolated Linux network namespaces exchanged IPv4 and IPv6 through the
FullMAC software peer in both ring layouts. All 32 echo requests received
replies, including 16 with a 1500-byte IP packet. The peer-down controls lost
connectivity. Three independently generated Samsung v109 scan record layouts
reached the port's scan handler and cfg80211 cache. A rebuilt board-specific
port also kept distinct 5 and 6 GHz records during repeated reports of the
same network identity in either order.

Both archived FYG8 boots selected scan request major 3. The private port now
reads the typed version and produces v3 requests. In ARM64 guests Debian
`iw` drove the port's real scan callback through the command ring. Posted
firmware event buffers, the event worker and cfg80211 returned either an
empty result or the expected 5180 MHz AP. An independent Samsung-header
decoder checked 15 starts and five timeout aborts across v1/v2/v3 models.

The successor correlates primary station scan events with the issued wire
ID and local timeout work with a separate generation. Twelve ordinary
guest scans covered timeout, delayed old results, a matching firmware abort
and byte rollover. On a modeled open AP, eight Debian connect requests
matched Samsung's fixed-BSSID, channel-only, hinted or wildcard v1 command
bytes. Positive cases reported a connected link and carrier. Both kinds of
rejection left carrier down. The normal ARM64 source overlay now replays
and rebuilds against the retained donor tree.

The WPA2-PSK guest now uses one managed netdevice for connection, carrier
and data. Association and key-completion events were both needed in either
order. An explicit key failure left carrier down. On accepted connections,
Linux exchanged IPv4/IPv6 packets and 24 MiB of checked duplex TCP streams.
Four isolated data-segment losses each led to a sender retransmission.
The driver negotiates the stock TX flow-ring phase format before exposing
the interface. Guest receivers checked 9,979 ordinary TX posts across 18
wraps, including flows recreated after local disconnect and reconnect.

The fresh-attach ARM64 guests sent all 52,292 CLM bytes in 38 commands
matching the Samsung encoder. Removing only the CLM file could still yield
the same version label. Debian iwd on the combined 5 GHz SAE offload model
needed both association and key completion for carrier and bidirectional IP.
The rejected case remained disconnected. A virtual PCI endpoint with the
g0q RC0 map resolved to stream 0x1c01 and MSI DeviceID 0x5981. Only the
corrected host parser populated the expected controller table slot in RAM.

Under controlled posting delays, twelve guest queue cycles stopped at
1,025 and woke at 767 queued packets. The peer verified 12,396 ordered UDP
datagrams. The prior bus-up callback could wake the netdevice with a flow
still blocked. The corrected g0q port preserves both flow and firmware
holds, and a bus-only stop still wakes. The transitions ran in QEMU.

The earlier message-buffer guests supplied the chip number before attach.
The real PCI probe read an unset bus identity field. Six ARM64 guests showed
the previous g0q port chose 1,518 bytes and skipped TX phase negotiation
even if firmware reported the chip later. The corrected PCI handoff uses
the recognized chip and revision before attach, selects 2,008 bytes and
negotiates once. Two other-board/chip controls retained the generic path.

Two ARM64 guests verified 3,454 common-ring header records against the
vendor encoder, including phase and epoch rollover and partial posting.
The previous port sent zero phase/epoch bytes on those rings and still
passed traffic with a permissive peer. Physical acceptance remains open.

The PCI core bound a virtual function with the stock vendor, device and
class. Two cold resume callbacks re-matched the PCI ID and loaded the
files anew. Removing required firmware before a cold callback still let
resume return zero, followed by a firmware error and driver unbind.
Removing only CLM allowed protocol initialization with zero CLM transfers.

Three guest attachments reacquired MSI through the actual PCI driver. The
virtual endpoint and the hard and threaded guest handlers independently
counted 156 notifications. When notification was suppressed, IRQ
registration succeeded and the first firmware query timed out. A separate
guest-only mailbox prototype completed two consecutive hot resumes with
the modeled ring route and retained command order. A deliberately late
D3 acknowledgement arrived after the timeout and changed the old flag.
Linux's system-wide freeze entry also returned success with a ring ACK
and a deliberate noirq wake, and returned an error when the ACK was
omitted. The exact stock route, real interrupt delivery, post-wake chip state and
traffic after a board power transition still require separate evidence.
Two corrected adversarial replies arrived in the original Carbon session.
Real WCC supplier registration selected the 213-code event table and the
typed SAE callback on two guest attachments. With the provider absent at
attach, the core returned −2 and a later module load left the PCI
function unbound during observation. Six two-AP guest joins now distinguish
a fixed address from a hint. Naming A as a hint yielded B in both the
kernel event and iw, while fixing A yielded A. The modeled peer made the
selection. With host-managed WPA2, packaged Debian hostapd and wpa_supplicant
completed a four-way handshake across the modeled brcmfmac transport.
Both Ethernet transmit formats drained pending EAPOL completions. Pairwise,
initial group and replacement group keys matched at the two ends. IPv4 and
IPv6 traffic crossed guest network namespaces before and after the rekey.
A mismatched guest passphrase left the station unauthorized. Samsung's
164-byte key layout decoded the station's three descriptors. Carbon
withdrew its proposed pairwise flag reversal. The port and matched DHD
source differ on the group flag, with hardware acceptance still open.
A guest station now completes a fresh WPA2 handshake at the destination AP
after an nl80211 roam. The two independent hostapd servers see different
pairwise keys, and both IP families reach the destination namespace. A wrong
destination passphrase leaves that AP unauthorized. Same-gateway session
continuity, physical cipher enforcement and stock handshake selection remain
open. Fresh stock D0 resolved RC0 consumer links to L5 and L6 and saw all
four RPMh provider drivers bound. The linked mainline provider table matches
these resource names. The QMP consumer issues no explicit load vote on this
floor. Five ARM64 guests recorded the driver's requests to an emulated RPMh
backend. With the standalone constraints the first enable requested 880 mV
and 1,200 mV on L5 and L6. An independent L6 consumer kept that rail enabled
after the QMP consumer released it. The stock RC0 sequence and the Gen3 ×1 mainline driver touch the same 79
PHY offsets. Three TX/RX tuning values differ. On stock, all 13 retained
readiness reports preceded reset release and link initialization. Twelve
reported one additional status read and one passed on the first read. [Stock reads every PHY table write and takes a separate final readiness sample. The Debian module read back the three controls.](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#do-the-stock-and-debian-drivers-read-back-the-phy-configuration-writes)
The linked GCC pipe-clock gate skips its halt check. A host scan can also
succeed with an empty PCI root. Direct physical rail and PCS readiness measurements remain open.
[The S22+ resolved a public DNS name over wlan0 and received an authenticated HTTPS response from the resolved endpoint.](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#can-the-mainline-station-reach-a-public-https-endpoint) [The S22+ mainline station associated with the selected personal network and verified a gateway reply through wlan0 after reserving control-buffer IDs.](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#did-reserving-control-buffers-bring-up-wi-fi-on-the-handset) The attended Wi-Fi cycle runs one qualified physical trial, verifies the original Android return and the raw result, investigates or compares it in a VM, then prepares and runs the next in-scope candidate under the same finite session. The physical success criterion is a managed wlan0 associated with the selected network and a verified WLAN gateway reply. [The handset consumed past the MAC request slot and drained one control entry, with zero IOCTL completions. The first GET occupied slot 1 versus slot 16 in the normal guest.](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#did-the-handset-advance-past-the-first-mac-request) [The handset timed out on its first MAC GET at both 2 s and 6 s, each with one PCI IRQ handler invocation and zero IOCTL completions.](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#did-six-seconds-allow-the-handset-to-finish-the-first-mac-query) [The diagnostic handset boot passed firmware startup, then failed the initial MAC-control exchange with EIO before wiphy registration.](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#which-operation-failed-on-the-diagnostic-handset-boot) [The first physical station boot bound brcmfmac at Gen2 ×1. Its managed interface remained unobserved; the host recovered the four reports and saw early Download.](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#what-happened-on-the-first-physical-station-boot) [The S22+ enumerated both RC0 and Broadcom PCI headers on mainline at Gen2 ×1.](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#what-did-the-physical-mainline-wi-fi-enumeration-run-observe) [The corrected PHY rollback passed the modeled retry and traffic trials.](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#why-could-the-pci-root-reappear-after-a-phy-timeout) [The first Wi-Fi run closed healthy after Odin rejected the delivery filename before transfer. The key-rotated successor and original A passed the same Odin at their final paths.](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#why-did-odin-reject-the-first-physical-enumeration-package) [Stock D0 reported both RC0 regulators enabled at 880,000 and 1,200,000 µV, with one core user each.](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#what-did-the-stock-regulator-driver-report-for-the-two-rc0-supplies) [The sealed USB report distinguished an isolated PCS timeout from a missing RPMh rail, but L6 loss masked a simultaneous busy PHY in the model.](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#can-a-missing-regulator-hide-a-pcie-phy-timeout-in-the-usb-report) A corrected offline
SysV observer requires four bytes from each expected PCI header. The prior
decoder accepted a three-byte root header in a guest. The g0q configuration
window selected CFG0 for the immediate downstream bus in the ARM64 model.
The FYG8 kernel parsed the archived live RC0 tree as a default bus and merged
both regions into 62 MiB. The mainline candidate's PCI identity preserved the
61 MiB memory window and carried 64 UDP replies in QEMU. A copied stock node
identity left both BARs unassigned despite matching PCI headers.
[Live-tree parser and station comparisons](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#why-did-stock-report-a-62-mib-rc0-memory-window) · [Sealed BAR report](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#can-readable-endpoint-headers-coexist-with-unusable-bars).

With an empty initial feature bitmap, ordinary driver queries and the real
WCC provider produced an iw-visible wiphy on the modeled PCI endpoint.
The shipped capability query requests 1,023 bytes. The g0q successor
matches that size and recognizes whole capability words. Twenty-two
paired guests checked late tokens, word boundaries and independent
supplicant/PMF results. The physical runtime capability reply is unknown.

Stock D0 found registered regulators under all nine required ARC wrappers. The [updated station archive](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#which-power-resources-exist-on-stock-and-can-the-board-report-distinguish-the-failure) distinguished two pre-probe failures over modeled USB despite the same `host_unbound` result.
Stock D0 [identified the Wi-Fi PCI function’s applications SMMU and DMA policy node](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#which-dma-policy-does-the-stock-wi-fi-endpoint-select). Under the packaged Qualcomm host, the [functional radio completed 64 verified UDP round trips with enforced DMA](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#does-the-functional-radio-work-with-enforced-dma-and-distinct-stream-and-msi-ids), DMA stream 0x1c01 and ITS ID 0x5981. Early ring-allocation and firmware-command failures now clean up without the uninitialized-work warning in the corrected station RAM. Two outer boot archives reproduced that RAM and passed host loader qualification. [Nine stock starts](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#which-ring-address-did-the-stock-handset-publish-to-its-firmware) show an acknowledged 512 KiB debug-ring descriptor wholly inside the Wi-Fi IOVA pool. The station guest passed 64 UDP exchanges on four TX flows with stock queue counts. The [station report](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#can-the-station-report-identify-the-firmware-build-it-queried) now distinguishes the cached FYG8 build ID from another build or an unobserved token. Original Carbon turn 68 returned a quota error.
Stock and mainline select different [PCIe 0 power controls](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#how-does-stock-turn-on-the-pcie-0-power-domain). [The stock boot record and board-kernel supplier-order tests](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#can-the-wi-fi-endpoint-appear-before-its-applications-smmu-is-ready) separated PCI enumeration from SMMU attachment. The qualified report now records the endpoint’s observed DMA supplier and domain. The [packaged QMP PHY](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#can-the-packaged-pcie-phy-start-the-station-and-what-identifies-a-timeout) carried guest station traffic after modeled PCS readiness. Its sealed report distinguished a failed poll from current host binding across a later successful probe. [Coupled USB2 and PCIe tests](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#can-a-missing-pcie-regulator-prevent-the-usb-phy-from-starting) found that a missing L2 or L6 resource stopped the entire PM8350 bank, whereas a PCS timeout left the USB-held L5 vote active. Stock links for these rails were observed. The [clock tests](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#does-the-pcie-pipe-clock-prevent-the-board-clock-controller-from-binding) showed GCC binding before the packaged PCIe PHY and adopting its late PIPE output. Removing the modeled IP0 clock resource left both USB and RC0 unbound. Their physical clock state remains open. The [supply report and stock timing](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#what-distinguishes-a-missing-wi-fi-clock-from-a-missing-regulator) distinguish RPMh clock and PMIC errors in the host-tested archive. Seven stock RC0 links preceded the GCC sync-state message by 412–666 ms. The [clock-policy comparison](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#does-the-stock-pcie-phy-use-100-mhz-throughout-a-gen2-wi-fi-session) joins 197 stock Gen2 ×1 samples. Stock requests 100 MHz before enable and 19.2 MHz after Gen2 training on the same PHY clock that mainline assigns 100 MHz. The handset’s applied rate and power remain unmeasured. The [firmware report](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#can-a-matching-firmware-id-establish-that-external-clm-data-reached-the-radio) now distinguishes a matching build ID from external CLM acknowledgment. Nine stock starts took 913–957 ms from link readout to CLM upload success. [Normal Debian startup](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#can-debian-connect-when-the-wi-fi-interface-appears-after-its-first-report) now preserves the first negative reports and connected in the board-kernel VM after a delayed DMA supplier. Seven archived stock group registrations occurred by 4 s. [Late trusted profile delivery](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#can-the-normal-station-connect-when-the-ap-profile-arrives-second) now triggers one connection in the board-kernel guest. Providing the trusted file on the handset is open. One stock capture places authorization 66.177 ms after connection and DHCP ACK reception 533.310 ms after authorization. The [IPv4 route report](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#what-happened-after-station-authorization-and-does-an-ipv4-address-imply-a-usable-route) separated a missing main-table default from a configured but unresponsive gateway in the guest. [Live FYG8 D0](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#where-did-android-report-the-wi-fi-default-route-on-the-live-handset) found a wlan0 IPv4 address and a default in the all-table dump while main listed none. The current mainline image resolves a requested non-local IPv4 table to main. [WLAN pin comparison](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#do-the-stock-and-mainline-kernels-drive-the-same-wlan-enable-pin) matched four absolute register pairs across the stock modules and mainline Image. A modeled competing GPIO 80 mux hid the endpoint despite a recorded high request. The candidate disables the competing serial engines. A [firmware-free enumeration image](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#can-a-cold-boot-report-the-two-pci-headers-without-a-station-profile) distinguished two headers, root only, and neither over modeled USB. On a [transition-mode test AP](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#which-authentication-method-does-the-packaged-station-select-on-a-transition-network), the board guest negotiated WPA2-PSK and exchanged 64 UDP replies twice. The same supplicant selected SAE on software radios. [Boot-time private profile delivery](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#can-debian-use-a-private-station-profile-supplied-at-boot) now works in the guest. The exact selected profile was recovered with root-only permissions in a radio-free boot. The [built-in WLAN regulator](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#does-the-enumeration-image-leave-the-wlan-enable-pin-untouched-until-the-return-timer-arms) drove a seeded-high enable latch low before the return program started in the board-kernel guest. A [post-arm gate candidate](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#can-the-board-preserve-the-wlan-pin-until-the-return-timer-arms-and-still-enumerate) preserved the initial GPIO state in its pre-arm samples, then enumerated both PCI functions and carried mixed-mode AP traffic in the board-kernel guest. [Stock power-window and guest delay measurements](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#which-part-of-the-wlan-enable-and-reset-interval-does-each-regulator-delay-change) separate the low-request interval from the enable-to-reset wait. The [late slot-supply report](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#can-a-working-station-hide-a-missing-pci-slot-supply) distinguished three wiring controls that still carried guest station traffic with an independent regulator consumer. [USB reconnect tests](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#can-usb-reconnect-between-the-two-reads-without-mixing-boots) recovered both reports from the same guest boot and rejected all six mixed pairs across three boots. [The station USB report](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#which-personal-authentication-method-reaches-the-usb-collector) now records the supplicant’s negotiated personal authentication method. The post-arm station package carried guest traffic and loaded the selected profile in a radio-free boot. [Fresh stock D0](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#which-saved-network-name-was-the-stock-s22-using) matched the operator-selected SSID and reported PSK on the primary connection. [Reset-path tests](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#does-the-return-timer-bound-the-time-until-download-appears) traced both Wi-Fi images through a firmware reset request in the guest. The modeled mode write preceded device shutdown, which could exceed the timer cutoff. Physical mainline enumeration and RF remain open. A [separate station candidate](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md#can-the-station-wait-for-dma-before-touching-the-chip) deferred chip access, retried automatically and completed 64 guest UDP exchanges. The Qualcomm SMMU guest mapped all six real driver buffers, but the peer could not service its first translated index read. On physical mainline g0q, GDSC handoff, RPMh/PHY binding order, RC0 enumeration, DMA and interrupts,
firmware startup, regulatory state after external CLM, AP association, traffic and power
transitions remain open. This parallel work preserves step 5. [Wi-Fi research and same-session adversarial review](docs/reports/S22PLUS_MAINLINE_WIFI_PORT_RESEARCH_2026-11-29.md)

- **USB routing.** One `COM_USB` write is sufficient, but why the gadget
  needs it, and which kernel component should own it, are unproved. Before
  the route write, the first USB response depended on a physical replug
  ([ML048](docs/reports/S22PLUS_MAINLINE_ML048_NO_REPLUG_RUN_2026-11-11.md)).
- **Hands-off return.** Route-timer run 6 needed one host-side recovery step
  for a usbfs census race at the Download transition. Later runs did not hit
  it, but the race is not designed out.
- **UFS link.** CFG1 `QUNIPRO_SEL` bit 0 still reads clear although the link
  completes ([upstream-tolerance audit](docs/reports/S22PLUS_MAINLINE_UFS_UPSTREAM_TOLERANCE_AUDIT_H0_2026-11-19.md)).
- **Mount residual.** ext4 resolves the device by name inside the kernel;
  4c states this as a residual rather than closing it.

## Selected architecture and reuse

The initial preferred mainline boot route is:

    retained Samsung ABL -> reviewed uniLoader boot payload
                        -> mainline Linux + g0q DTB + minimal initramfs
                        -> admitted Debian root -> exec Debian host PID 1

uniLoader has delivered the FYG8 Android control, ML003's early mainline entry
and ML021's authenticated RAM PID1/USB boot. Installed Debian on mainline is
still unproved. The initial carrier
should retain stock vendor_boot/DTBO and avoid changing the bootloader or
recovery partition. Pin the complete loader/kernel/patch/config/DTB/initramfs
set. Do not copy the sister port's Android-removal or flashing workflow.

Reuse Debian userspace, authenticated access design, package/data expectations,
host tooling and raw-first evidence/recovery practices where compatible.
Vendor modules, platform preparation, USB ownership, watchdog controls,
kernel health predicates and prior artifact reviews do not automatically
transfer to mainline. Required firmware remains privately retained and bound.

The bootstrap owns only temporary preparation and root admission. Debian owns
services, process reaping, device events, networking, logging, filesystem
policy and shutdown after exec. Target-specific long-lived helpers must be
ordinary Debian-managed services with explicit lifecycle and logs. Normal
resident boot must not require an interactive native shell or a development
host permission exchange.

Retain the current Debian init/root where compatible for initial integration.
Evaluate systemd, containers and other ordinary Linux facilities against the
new kernel's actual configuration and runtime; do not require a simultaneous
userspace migration merely to prove the new boot path. Display, desktop,
camera, telephony, sensors and system suspend are optional later work.

## Milestones toward the final server

1. **Mainline boot and access:** close the RAM-only canary with separate boot,
   USB and recovery claims.
2. **Power and recoverability:** qualify the actual Gunyah/watchdog interface,
   bounded timeout reset and defined failure coverage; conservative thermal
   and frequency control; battery/input-current/charge limits and policy-failure
   behavior. Demonstrate safe idle and sustained combined load. A normal reboot
   does not prove stall recovery, and charge-current control is not an SOC cap
   or battery bypass.
3. **Protected Debian integration:** qualify read-only UFS first, then the
   existing root's current journal and exact package/data state. Permit writes
   only under the selected native_data scope. Require full current-root
   admission before installed execution. NFS root is an optional intermediate
   way to test userspace without local filesystem writes.
4. **Useful persistent runtime:** prove host PID1, one userspace owner,
   authenticated SSH/networking, ordinary package installation/configuration,
   service lifecycle and the selected container workload. Show synchronized
   data/configuration retention across clean reboot in the same integrated
   system. Do not combine unrelated historical runs into a mainline PASS.
5. **Resident recovery and updates:** boot without the development host;
   qualify network reconnection, clean/crash shutdown behavior, startup after
   power loss/low battery, and a rescue route independent of the writable root.
   Version the kernel/DTB/initramfs/modules together and qualify failed-update
   recovery and reboot-loop containment. Preserve exact host recovery artifacts.
6. **Android retirement:** once the new recovery role is demonstrated, perform
   a separately scoped migration to Linux-only operation and any needed storage
   reallocation. Retain required firmware/identity/calibration and usable
   Download recovery. Final normal operation stays in Debian.

Maintain a supported kernel and a reviewable local patch set; a frozen port
release is not a security-maintenance plan. Firmware remaining on FYG8 retains
its own security limitations. Keep important data backed up away from the phone.

## Retained history and continuing boundaries

The goal through ML026 is preserved byte-for-byte in
[the mainline RAM snapshot](docs/archive/roadmaps/GOAL_THROUGH_ML026_MAINLINE_RAM_2026-11-05.md),
the goal through ML050 in
[the ML050 snapshot](docs/archive/roadmaps/GOAL_THROUGH_ML050_MAINLINE_UFS_2026-11-19.md),
and the goal through ML069 in
[the ML069 snapshot](docs/archive/roadmaps/GOAL_THROUGH_ML069_MAINLINE_UFS_2026-11-29.md).
They retain ML001–ML069 research/diagnostic history, exact report links,
proof limits, completed-unit summaries, the UFS link series table, the USB
route and route-timer series, and the earlier vendor-route snapshots. The
separate S22+ modem research closed on 2026-11-22
([closure](docs/GOAL_S22PLUS_MODEM.md)). Archival changes neither retained
evidence nor current authority. Historical next-step text is superseded by
the current selected bounded unit; consumed grants remain consumed.

This product change does not relax partition/evidence boundaries, activate a
mainline lane, grant unattended operation or authorize Android deletion now.
Each future effect still needs the applicable exact target, current health,
artifact/source, scope and recovery binding. Required operational policy
changes are separately reviewed rather than inferred from this goal.
Uncertain writes, transfers and controls never replay. Preserve private raw
evidence and distinguish functionality, filesystem consistency, recovery and
terminal health in every result.
