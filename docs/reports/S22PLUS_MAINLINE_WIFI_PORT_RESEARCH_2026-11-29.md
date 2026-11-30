# S22+ FYG8 Wi-Fi on mainline Linux

The phone's stock Wi-Fi endpoint is a Broadcom BCM4389C1 on SM8450 PCIe root complex 0. The most promising station-mode port is the Linux brcmfmac driver with the BCM4389 work already exercised on a Pixel 7, plus the S22+'s own board description and FYG8 firmware. The latest uninstrumented station package includes the replayed firmware capability query, the BCM4389 SYSMEM bank-selection delay and verified PCIe link-control updates during function reset. ARM64 guest tests and stock Android observations support this choice. The December 1 handset run enumerated the endpoint on mainline at PCIe Gen2 ×1. Mainline radio firmware startup, association and traffic on g0q remain open.

### Status on December 1

| Question | Current evidence |
| --- | --- |
| What ran on the handset? | Stock Android observed the BCM4389C1 on RC0. Nine distinct logged starts progressed from FLR and CPU release to a valid shared pointer, chip response and CLM success. Seven earlier mainline captures recovered a USB switch readback on this handset. The second Wi-Fi owner retrieved both live PCI headers from the handset over USB NCM. The subsequent station boot bound brcmfmac to the endpoint but produced no managed Wi-Fi interface during the first station observation. Two further D0 reads linked the physical Wi-Fi PCI function to the applications SMMU and the DT node used for endpoint DMA policy. |
| What ran offline? | The packaged Linux station driver completed cold probe, WPA2 and group rekey against a modeled radio. Its successor also restored service after the modeled firmware explicitly reported losing association during system sleep. Real FYG8 firmware instructions copied the Linux-supplied parameters and boot seed. A pending fast-clock response reached the on-chip ROM boundary. The functional PCI radio also completed 64 verified UDP round trips with enforced DMA mappings and the board’s distinct DMA-stream and ITS IDs. |
| What remains on g0q? | Mainline radio startup, association and bidirectional RF traffic still require separate physical observations. |

## Exact board and stock observations

Two operator-authorized unprivileged D0 snapshots used the exact FYG8 serial and USB topology from ML069, bracketed each read with matching product, build and boot identity, and retained raw output before decoding. Only the selected S22+ received commands. The first snapshot resolved the endpoint's driver symlink to `pcieh` and its IOMMU group. Shell access to numeric PCI attributes was unavailable. The second returned `ro.boot.dtb_idx=0`, `ro.boot.dtbo_idx=10` and revision 16. These indices settle the previously open stock tree selection. The first vendor_boot DTB is Waipio v2, and the eleventh DTBO is Samsung G0Q board-id revision 12. Android's revision property and the overlay revision use different numbers.

All 44 combinations of four stock base DTBs and eleven stock overlays merged offline. WLAN GPIOs 80 and 185 agreed across the matrix. The final ES selector was 1 for overlays 0–6 and 0 for 7–10. The observations below use the pair explicitly selected by the handset. Retained July FYG8 Android bugreports independently contain the boot-time PCI ID, firmware requests, and transport diagnostics.

| Component | Evidence | Consequence for g0q |
| --- | --- | --- |
| Controller and link | Stock enumerated `14e4:4441`, class 028000, at 01:00.0 under RC0 at 1c00000. RC0 reached Gen2 ×1. The board sets target speed 2. | Select RC0 and its Gen3 ×1 QMP PHY. RC1 has no role established for Wi-Fi. |
| WLAN enable and wake | The merged board routes WLAN enable to TLMM 80 and host wake to TLMM 185. The shipped DHD power function calls the GPIO output and readback APIs. Samsung's matching glue waits 200 ms during GPIO initialization and calls the vendor PCIe enumeration API. | Arrange power before RC enumeration. PCI PERST on 94, CLKREQ on 95 and the SoC PCI wake pin on 96 have separate roles. The stock board overrides the controller's wake GPIO property with an empty value. |
| Controller/PHY power | Stock RC0 references the PCIe 0 GDSC, CX and MX votes, PM8350 L5 at 880,000 µV and L6 at 1,200,000 µV. The stock property named 1p8 actually requests 1.2 V. | The base DTB declares L5. ML069’s later UFS overlay publishes L6 and its S12B parent at 1.256 V. Neither stage wires the PCIe PHY to those providers. |
| Board power sequencing | Linux 7.2.11's Qualcomm host powers the PHY, creates PCI power-control devices, and calls their power-on path before completing port initialization. The slot driver can acquire regulators and an optional clock. | This offers an existing place for endpoint sequencing. The selected WLAN DT node identifies no discrete 32 kHz supply. Actual clock wiring, rail sharing and cold-start timing beyond stock observation remain open. |
| Calibration choice | The final merged WLAN node has `nvram-ES=0`. The archive records ueventd serving the ordinary NVRAM, STA firmware and CLM from vendor firmware, followed by FW 20.82.44 and a CLM version. | Use the retained FYG8 STA, normal NVRAM and CLM triplet. ES10 is a different calibration. The firmware search first logged unsuccessful paths before its successful fallback. |

A private supply-only overlay resolved `vdda-phy` to the existing USB-held L5 and `vdda-pll` to the UFS-created L6 on the exact applied ML069 tree. The same overlay failed with missing L6 on the base tree, as expected. PCIe and TLMM stayed disabled in the fixture. An integrated boot must order WLAN after the shared providers or provide a single common owner earlier. Duplicating the PM8350 bank would introduce competing consumers of the same hardware. The g0q floor has SM8450 pinctrl built in, with TLMM disabled in DT. Its existing GPIO reservations cover 36–39, 50 and 93. Both the WLAN enable line and the PCI reset path need a functioning pinctrl/GPIO provider. ML017 established the earlier canary had no active TLMM consumers. No run isolated TLMM as the cause of an earlier stall. [UFS rail ownership](S22PLUS_MAINLINE_UFS_UPSTREAM_4A_H0_2026-11-28.md) · [TLMM exclusion evidence](S22PLUS_MAINLINE_ML017_TLMM_EXCLUSION_H0_2026-11-04.md)

The stock WLAN module has a wildcard Broadcom network-class alias. The actual PCI identity comes from enumeration. Its vermagic is Samsung Android 5.10.226. Its module metadata and relocations show dependencies on cfg80211, the Qualcomm vendor PCIe driver, HDM and the vendor RIL bridge. A private direct 7.2.11 build of Samsung's PCI source first lost legacy Kbuild include flags. After translating those flags to `ccflags-y`, compilation reached the removed `net/lib80211.h` include. This is one measured downstream adaptation cost. Google's separate BCM4389 PCIe implementation and a Pixel 6 Linux 7.2 DHD port are source comparators. [Google BCM4389 Kbuild](https://android.googlesource.com/kernel/google-modules/wlan/bcmdhd/bcm4389/%2B/1366c40e1c7e70cde31a4c1f1fd91d189a251714/Kbuild) · [Pixel 6 DHD port](https://github.com/m8l8th814n-eng/raviole_bcmd_postmarketos/tree/43de0a21afd3f5265038c493e93c548eddb9ee49)

## Mainline integration and host build

The actual ML069 floor config has PCI and the Qualcomm PCIe host built in, the QMP PCIe PHY and cfg80211 modular, and WLAN disabled. Its shipped DTB disables both PCIe controllers and both PHYs. Its candidate initramfs includes the UFS research module and omits the wireless stack and PCIe PHY module. The initial bring-up therefore requires a kernel/config, DT and userspace packaging change.

The g0q RC0 DTB carries **two five-cell** IOMMU mappings. The unmodified Linux 7.2.11 Qualcomm host's selected SID programming function consumes four-cell records. Re-decoding the ten cells as that code does yields a spurious second requester ID of 1 and a phandle in the SID field. The DT maps endpoint requester ID 0x100 to SID 0x1c01. The older parser can complete with a wrong translation table. The sister r0q port supplies a correction for the controller driver. The code and DT establish this mismatch on the g0q floor. Any g0q interrupt or DMA consequence needs its own observation.

Pristine 7.2.11 brcmfmac has no 4441 PCI match, 4389 firmware map or 4389 CA7 RAM-base entry. Omamobile supplies a same-chip port with separate changes for discovery and for station functionality. Its project reports Wi-Fi association and ping on Pixel 7. The hosts, firmware builds and board calibration differ. [Chip enablement commit](https://github.com/derekross/linux-omamobile/commit/9080c4a7b3b54bcfa124e43b56b0feb23fd5a880) · [Pixel 7 functional result](https://omamobile.org/devices/panther/)

A private 7.2.11 build enabled WLAN, the Broadcom vendor, brcmfmac PCIe and MSGBUF. The first build cross-compiled the unmodified PCI, chip, message-buffer and QMP PHY objects. The next build applied chip identification and the RC SID fix with zero fuzz. The extended build incorporated the following independently checked changes.

| Driver area | Samsung evidence and host result |
| --- | --- |
| RAM discovery | Firmware's embedded debug pointer resolves to a version-1 DEBG structure. Its RAM starts at 0x200000 with size 0x2a0000. Stock measured coreinfo 0x115, eight ROM banks and 21 RAM banks of 128 KiB. The donor sizing code starts at the first RAM bank and reproduces this total. |
| Firmware startup | FYG8 logs PCIe core revision 72 and reports DAR unavailable. Stock and donor sources distinguish core mailbox doorbells from the DAR path. The private port includes the runtime flag check, host capabilities and host-ready sequencing. [Non-DAR change](https://github.com/derekross/linux-omamobile/commit/c14375b1401363eb9764a9f0aa86153521ba2331) |
| Rings | Stock reports four-byte indices, 43 submission queues, 40 TX flows, four completion queues, and creates an EDL ring. Upstream supports four-byte indices. DHD's first TX index is 2, with separate wire ring IDs and an extra debug ring after the TX flows. It advertises EDL through host-cap bit 0x10000000. The private port omits that capability and has no EDL consumer. Firmware behavior with that feature omitted is unmeasured. |
| Shared revision | ARM64 disassembly of the shipped DHD masks the firmware flags to a byte and rejects values ≥8. The stock counts distinguish the ≥6 ring-layout branch from the older equal-count branch. This bounds the observed revision to 6 or 7. The published shared pointer is outside the flat firmware file, in runtime RAM. The available observations do not distinguish the two numbers. |
| Association | FYG8 reports WLC 14.4 and `join_ver:1`. The donor implements the corresponding versioned join structure. Samsung's sources independently describe the prefixed join and versioned association fields. [Join format change](https://github.com/derekross/linux-omamobile/commit/1cc97e9611675e66a882fc78ed41384322894ed6) |
| TX format | The STA binary contains `host_sfhllc`. DHD selects the host-built 802.3/LLC TX path from the negotiated feature. The private brcmfmac changes likewise use the firmware capability and chip identity. Actual negotiation and packet delivery on g0q mainline remain open. [TX format change](https://github.com/derekross/linux-omamobile/commit/4a152b284403d19dc418c7c49fab9b0700515a35) |
| Band coverage | Samsung defines a separate 6 GHz chanspec band (0x4000 under mask 0xc000). The examined floor's D11AC band decoder handles 2.4/5 GHz. Initial station proof and 6 GHz/6E operation need separate results. |

Three donor changes needed contextual adaptation to the floor's shared-flags read, connect path and TX completion path. An initial module-only link lacked the built kernel’s export table. The isolated full rebuild produced its own ARM64 vmlinux and passed modpost for rfkill, cfg80211, brcmutil, brcmfmac, its WCC module and the Qualcomm QMP PCIe PHY. The resulting module advertises a match for the exact Broadcom PCI device and network class. The host-cap writer constructs its word from the negotiated version and an explicit capability set that excludes EDL. TX LLC conversion checks the advertised firmware capability, and the 4389 bank loop skips the ROM banks. A nine-file private diff reproduces the source changes against the floor with zero fuzz and exact post-image hashes. The experiment uses Samsung firmware and a translated mainline IOMMU path as its design inputs. Pixel DMA, regulator, interrupt-polling and sleep settings have their own platform assumptions.

The matching kernel and six modules also booted in an ARM64 QEMU virt guest with networking disabled. Guest init inserted the six modules, verified registration of the brcmfmac PCI driver and the ieee80211 class, emitted the success marker and powered off. In a negative control, omitting brcmutil caused brcmfmac insertion to fail with an unresolved symbol and the PCI driver stayed absent. The VM exercised module linkage and registration. It contained no Broadcom endpoint or S22+ PHY. The private patch is `g0q-wifi-h0.patch` (SHA-256 `40cc5f5e7374d343d7ee3ee18768645da6497a8131c9d61fa7bf117c7556aa66`), with per-file pre/post hashes in `patch-replay.json`.

## Firmware delivery and calibration

The extracted FYG8 partitions use compressed F2FS clusters. The local dump utility's unexpanded inode output had the expected size and wrong digest. Reconstructing mapped LZ4 clusters independently reproduced both earlier exact hashes for the shipped WLAN module and STA firmware. Private reference files and raw logs remain under the evidence directory. [Earlier component inventory](S22PLUS_FYG8_COMPONENT_INVENTORY_H0_2026-11-22.md)

| FYG8 vendor file | Size (bytes) | SHA-256 prefix |
| --- | ---: | --- |
| bcmdhd_sta.bin | 1,687,508 | 8c703b5c20ee923f |
| nvram.txt | 21,344 | f1ca9d2624601329 |
| nvram.txt_ES10 | 20,910 | 2c43c60ac9f838e0 |
| bcmdhd_clm.blob | 52,292 | 61b47e22e4ebdadf |

The base driver request is `brcm/brcmfmac4389c1-pcie` with .bin, .txt and .clm_blob suffixes and optional board variants. The Linux loader treats NVRAM and CLM as optional requests. The stock evidence establishes which artifacts the g0q packaging should supply. cfg80211 in the floor has signed regulatory database verification enabled. The ML069 RAM archive lacks the wireless modules, wireless-regdb and a station supplicant. The retained Debian bootstrap package manifest also lacks wpasupplicant, iwd, iw and wireless-regdb. A candidate for authenticated station service should supply its selected supplicant, policy and regulatory data. The bootstrap manifest is historical evidence about the build.

A host harness ran the actual floor NVRAM parser and Samsung's process_nvram_vars on both FYG8 files. Under the explicit assumption of no platform MAC override, the pre-trailer payloads matched byte for byte, including 479 normal entries and 482 ES10 entries. The normal file contains a MAC key. The file's contents and any unit address remain private. Mainline produced length token 0xefca1035. DHD appends a NUL after its padded 16,596-byte parse and rounds the result to 16,600 bytes for download, yielding 0xefc91036, exactly the value logged by stock. The two tokens describe a four-byte framing difference. Firmware acceptance of the mainline frame remains unmeasured.

## Same-session adversarial review

Gemini 4 Carbon High reviewed five successive evidence briefs in the same conversation. Local checks corrected the review's initial Apple-only driver attribution, two-byte-only index assumption, predicted parser error, TX flow start index, assumed absence of a MAC key, and claim that the runtime shared pointer was an initializer inside the flat file. The review also prompted the explicit bank-index check, EDL host-capability comparison, negotiated TX-header check and board supply test. The final round identified no outstanding host observation likely to change the driver choice or order of bring-up. The review covered the porting argument. Hardware integration and execution review are separate work.

## Reopened implementation audit

The first five Carbon rounds addressed driver choice and staging. The last prompt expressly narrowed the question to facts that could reverse that choice. The original 25-minute investigation ended before several reachable implementation paths were checked. Two further reviews in the same conversation challenged those paths. The following results supersede the earlier stopping judgment.

**Endpoint reset and power.** Two Wi-Fi startup traces record function-level reset (FLR) before firmware download. The 09:57 archive’s previous-boot last_kmsg records start, success and firmware selection at 13.015138, 13.096015 and 13.103613 seconds. The 14:20 archive’s current-boot ap_klog records them at 13.106010, 13.182469 and 13.191752 seconds. The shipped ARM64 `dhdpcie_dongle_reset` calls `dhd_bus_perform_flr` and branches around the fallback unless the result equals −23, Samsung's unsupported code. Its timeout path in the matching sources returns a distinct dongle-down result. The private nine-file port uses the chipcommon watchdog reset. It omitted the donor FLR and backplane power-request changes. Stock demonstrates one successful sequence on these boots. Cold-boot necessity and warm reattachment on mainline remain unmeasured.

A direct backport requires additional work. The donor's caller enters watchdog fallback on any nonzero FLR result, including timeout. Its power request only warns on a domain-ready timeout. In the floor, chip recognition discards the return from the bus-specific reset callback before another passive transition and RAM discovery. A firmware-start implementation must propagate an uncertain reset or power failure through this caller before any subsequent action. The matching Samsung sources also distinguish temporary power requests from the rev-68-and-later WLAN-domain request. The Pixel implementation holds domain votes while bound. Power cost and Bluetooth coexistence on g0q remain unmeasured. The selected active Bluetooth node uses reset GPIO 81, separate from WLAN enable GPIO 80. This pin distinction cannot establish electrical independence.

**Pre-enumeration power.** Three isolated ARM64 VM boots ran the built kernel’s real PCI power-control code. A synthetic host and GPIO-backed fixed regulator made the supply state observable before power-on, after power-on and on deliberate cleanup. The virtual slot used a test supply property. These fixtures exercise driver matching and sequencing only.

| DT child in the VM | Kernel power-on result | Observed supply |
| --- | --- | --- |
| Bare child, corresponding to the base tree's missing compatible and supply | 0 | off → off → off |
| `pci14e4,4441` with a supply | −517 (probe deferred) | off → off → off |
| `pciclass,0604` with a supply | 0 | off → on → off |

The actual Qualcomm host asserts PERST, initializes its host and PHY, creates and powers the DT power-control children, then deasserts PERST and programs the SID table. The DesignWare host starts the link if necessary and waits before scanning the bus. A link wait that returns −ETIMEDOUT unwinds before the scan. The positive VM's off transition was requested by the fixture during cleanup. The power-on return alone cannot establish that WLAN enable was asserted. The prior supply-only overlay connects the two analog PHY rails and leaves the endpoint enable path unimplemented.

**Firmware delivery.** Three more ARM64 boots linked the exact previously compiled brcmfmac `firmware.o` into a fixture that supplied the mapping, board type and completion observer. The real asynchronous Linux firmware loader and NVRAM parser ran against the verified FYG8 files. Each case was a fresh guest without a radio.

| Files available to the guest loader | Completion | Firmware bytes | Packed NVRAM | CLM bytes |
| --- | ---: | ---: | --- | ---: |
| Conventional brcmfmac names, ordinary retail NVRAM | 0 | 1,687,508 | 16,600 bytes, token efca1035 | 52,292 |
| Correctly named STA code, only Android names for the other files | 0 | 1,687,508 | absent | 0 |
| Normal files plus a deliberately mislabelled g0q-specific ES10 file | 0 | 1,687,508 | 16,420 bytes, token eff71008 | 52,292 |

A packaging check must verify the payload identities and the file actually selected for this board. Successful loader completion can omit calibration, and a board-specific filename can override the correct generic file. This fixture stops at delivery to the host driver. It does not transfer firmware to the chip.

**Power management and remaining evidence.** One reviewer suggested that a successful probe necessarily drops its runtime-PM reference before the asynchronous firmware callback. Linux 7.2.11 `local_pci_probe` retains the increment on success, and the examined brcmfmac path has no probe-time runtime put. The reviewer retracted this race. D3cold, radio firmware behavior, actual IRQ delivery, association and suspend on g0q remain separate questions. A physical enumeration-only stage can test the RC and the board sequencing without binding the WLAN driver or downloading firmware. Independent host work remains on the reset/power implementation and its failure paths.

The six fixtures, serial logs, exact shipped reset disassembly and the cross-check against both original archives are under `workspace/private/analysis/s22plus-wifi-20261129/followup/`. All follow-up device behavior described as stock comes from retained archives. The follow-up VMs used no connected device.

## What the stock board did before firmware

The same two stock traces preserve two distinct Gen2 ×1 link startups within each boot. During module initialization DHD read back WLAN enable high and called the RC0 enumeration routine. The controller released endpoint reset and logged link initialization. It later reported L2 idle and DHD requested power off. On the Wi-Fi service's power-on request, DHD waited 200 ms, RC0 released endpoint reset again, and its second link initialization preceded the logged FLR. Associating the firmware reset with the first enumeration would join two separate events.

| Observed interval | 09:57 archive, previous boot | 14:20 archive, current boot |
| --- | ---: | ---: |
| First WLAN enable high readback to RC0 reset release | 207.617 ms | 211.331 ms |
| First reset release to RC0 link initialized | 17.681 ms | 16.544 ms |
| Second link initialized to firmware-stage FLR start | 0.921 ms | 0.943 ms |

These are software timestamps. The mainline Qualcomm host also waits 100 ms in its PERST deassertion function after slot power-on. Its sequencing therefore has an additional wait beyond the fixed regulator's 200 ms startup delay. The stock observations establish neither an electrical minimum nor a need to duplicate its intermediate power cycle.

## Reset error propagation in the ARM64 kernel

Four new guest boots exercised chip recognition over a simulated backplane. The first linked the exact `chip.o` from the earlier private ARM64 kernel build. Its bus callback returned either a timeout or a missing device error. In both cases chip attach returned success, performed 84 further simulated bus accesses, queried 21 RAM banks and called setup. A second guest with a single return-value check in chip recognition propagated each error and performed zero further accesses. Both healthy controls calculated 2,752,512 bytes. Errors during prepare and late setup reached the caller in both builds.

Two additional guests tested the PCIe side together with chip recognition. They used the donor's reset, power and coherency function bodies with modeled PCI configuration, MMIO and polling. The donor combination returned success for all eleven error cases, including failed domain readiness, unreadable status, unset coherency and FLR timeout. On FLR timeout the model recorded one FLR attempt, 200 polls, a config restore and a watchdog reset, followed by a mailbox acknowledgement and all 21 bank queries. The checked comparator returned the expected errno in all eleven cases and reached neither the mailbox acknowledgement nor the bank loop. Both healthy paths made one FLR attempt and one config restore with identical RAM discovery.

The private comparator declines the watchdog fallback even for an unsupported FLR. This is an experimental choice. The traces establish successful stock FLRs. They cannot establish the correct policy on unsupported hardware, physical reset completion or readiness of each power domain. The guest modeled individual bus operations and did not transfer firmware. After binding, both recovery and removal release IRQ, scratch and ring resources before calling the device reset. Hardware quiescence during this sequence remains unmeasured. The checked attach path cannot qualify it.

## RC0 layout on the UFS board tree

A private H0 overlay applied to the board tree after its UFS overlay supplies L6. Applying it to the earlier transport tree failed on the missing symbol. Comparing the flattened result with the UFS input found four changed existing properties (RC0, PHY and TLMM status, and RC0 pinctrl selection), 35 added nodes or properties and zero deletions. RC1 remained disabled. The layout preserves the board's reserved GPIO ranges, sets one Gen2 lane, active-low PERST on 94 and the CLKREQ function on 95. The generic root-port child references a GPIO80 active-high fixed regulator with a 200 ms startup delay through the experimental property `lab,wl-enable-supply`. A guest instantiated the compatible, supply name, enable polarity and delay from the composed tree. The observable virtual regulator went from disabled to enabled, then back to disabled on explicit cleanup.

The ninth Carbon exchange in the same conversation challenged whether the two analog supplies had been put on the slot. In the composed DTB the QMP PHY itself references PM8350 L5 and L6. The host driver's separate `vdda` and `vddpe-3v3` supply properties are absent. A sixth guest in this round exercised the built kernel's regulator API with the same consumer names. With no host supply properties, both bulk get and enable returned zero and both supplies logged dummy fallback. With two explicit fixed providers the PHY fixture read 880,000 and 1,200,000 µV. A named phandle pointing to an unregistered provider returned probe deferral (−517). These are framework outcomes. Measuring board rail votes, physical voltages and PLL lock requires separate evidence.

The research kernel builds the Qualcomm host and generic PCI power control in, and the QMP PCIe PHY and brcmfmac as modules. The inspected UFS initramfs contains only its UFS module. An enumeration-only assembly needs the matching PHY present and loaded and an observable RC0 endpoint with its driver binding recorded. Comparing 328 undefined UFS symbol names against the research kernel's export table found all 328. This name check cannot qualify cross-build module ABI. No combined handset image was assembled or booted in this round.

The four chip/reset guest transcripts and decoded results are in `followup/reset-audit/` beneath the private Wi-Fi evidence directory. The composed trees, stock trace intervals and checks are in `followup/rc0-layout/`. The virtual slot and regulator observations are in `followup/slot-composed/` and `followup/rail-test/vm-1/`.

## Enumeration-only RAM package and observer

The stock PCI scan messages identify both ends of the topology. In the 09:57 archive RC0's root port at `0000:00:00.0` reported `17cb:0110`, class 060400, at 3.481228 s. Its endpoint at `0000:01:00.0` reported `14e4:4441`, class 028000, at 3.539446 s. The corresponding times in the 14:20 archive were 3.589449 and 3.678282 s. The earlier unprivileged Android D0 could not read the numeric sysfs attributes. The independent boot scans supply those values.

A private guest initramfs contains static BusyBox, an observer and the research kernel's QMP PCIe PHY module. The archive inventory excludes WLAN drivers and firmware. The QMP module loaded and registered its platform driver in all four final VM topologies. A virtual machine has no SM8450 PHY for that driver to bind. The g0q predicate selects the exact host OF path, `qcom-pcie` driver, direct root-port and endpoint addresses, bridge class and endpoint vendor/device/class. The same observer accepts fixture identities to exercise positive controls. It separately records endpoint driver binding, the first four PCI configuration bytes from each function, and the kernel's link speed/width readouts.

| Virtual topology | Observer using fixture identities | g0q observation |
| --- | --- | --- |
| Host with no root port | Root port unobserved | g0q host unobserved |
| Root port with no downstream device | Endpoint unobserved | g0q host unobserved |
| Intel endpoint with its driver omitted | Enumerated and unbound. Both configuration headers matched on two samples separated by a one-second guest sleep. | g0q host unobserved |
| Virtio RNG with built-in PCI driver | Enumerated and bound to virtio-pci. Both configuration headers matched. | g0q host unobserved |

A wrong class failed the endpoint match. A wrong platform driver was distinguished from an absent host. The correct Intel ID under an unexpected port or function address produced a separate topology mismatch. The tenth Carbon exchange raised the distinction between cached enumeration IDs and surviving configuration access. The PCI sysfs implementation reads link status under a runtime PM reference. The observer reports those samples separately. A positive header read timestamps configuration access only. It cannot establish continuous link survival, rail voltages, correct SID translation, IRQ delivery or DMA.

The VM initramfs has a stand-alone guest init. It has no handset UFS init, recovery or boot envelope. Earlier guests using QEMU's padded 1 MiB DTB dump timed out without an observer receipt. The same Intel initramfs returned both header matches with a libfdt-packed copy of that tree. A paired 12-second run using the padded original produced no init marker. The four final topology comparisons use QEMU's generated DT. The private archive inventories, source, serials, stock scan join and receipts are under `followup/enum-package/`.

## Independent Wi-Fi layout on the untouched transport floor

The actual ML069 init uses SysV inittab to start an authenticated observer. Its UFS module is compiled with the native writable-mount trial enabled. A private offline rebuild copied all 68 retained source/header/Kbuild files byte-for-byte and completed against the research kernel. All 328 imports resolved, and the QMP PCIe and rebuilt UFS modules have identical vermagic. The rebuilt UFS module was never loaded. Replaying ML069's UFS trial would introduce an unrelated storage operation into an enumeration experiment.

A second host layout removes that dependency. The original transport DT already declares the PM8350 regulator provider for PMIC b and its S12 input. The Wi-Fi layout adds S12 and L6 as children of that existing provider, using the retained 1.256 V and 1.2 V setpoints, and resolves the PHY's L5 and L6 supplies there. It applies directly to the original transport DTB. The decoded tree contains 51 added nodes or properties, the same four changed existing properties as the late-tree layout and zero deletions. The complete UFS host and UFS PHY subtrees and the RC1 subtree are byte-identical at the property level and remain disabled. No UFS module is required to describe the WLAN regulator chain. Actual rail votes, PHY lock and handset enumeration remain unmeasured. The flattened-tree receipt is in `followup/rc0-standalone/` and the separate compile-only receipt is in `followup/ufs-link-only/`.

## Handset init and loader handoff on the host

Four ARM64 guests used the original ML069 SysV init executable, interpreter, libraries, device nodes and unchanged inittab. A Wi-Fi observer occupied the inittab's existing executable path. The archive omitted the UFS module. Each observer measured its parent as PID 1 and hashed the running init. The correct QMP module registered in both the empty-port and Intel NIC guests. Removing the module or truncating it prevented registration, while all three Intel samples still returned matching PCI configuration headers in both negative guests. A real g0q PHY binding therefore needs its own observation. On every guest the g0q host was absent.

The [RC0 study overlay](../../workspace/public/src/mainline/s22plus_wifi_h0/rc0-enumeration.dts) reproduces the private standalone DTBO and composed transport DTB byte-for-byte. An ARM64 userspace fixture linked the retained loader's actual ramdisk DT handler and libfdt objects with the new RAM archive size. It compared the rewritten board tree property by property. Only the two chosen initrd bounds were added, and their difference equaled the archive's byte length. A 4 KiB destination returned FDT no-space. Removing the chosen node returned FDT not-found. This checks the DT rewrite and SysV entry independently. The complete loader-to-kernel boot on g0q remains open.

## Debian regulatory data and authenticated station control

The host retrieved Debian trixie ARM64 packages through signed APT indexes and checked their SHA-256 values. The `wireless-regdb` package version was `2026.09.03-1~deb13u1`. Its two database variants have identical bytes and different signatures. Its postinst assigns priority 100 to the Debian-signed pair and 50 to the upstream-signed pair. The research kernel trusts its built-in upstream keys. Selecting the pair explicitly matters both for an extracted RAM archive and for a normally installed Debian root.

| Input to the ARM64 guest's cfg80211 | Return from the country request | Observed global regulatory domain |
| --- | ---: | --- |
| Packaged upstream-signed pair | 0 | KR |
| Same database, packaged Debian signature | 0 | World (00), signature rejected |
| No database | 0 | World, file missing |
| Database without its signature | 0 | World, signature missing |
| Database with the upstream signature for a different release | 0 | World, signature rejected |

Two more guests ran Debian hostapd and wpa_supplicant with two mac80211_hwsim radios. The AP and station occupied distinct network namespaces, each with a route to the other through its wireless interface. With a matching secret the AP logged completion of the RSN handshake, the station reported WPA2-PSK with pairwise and group CCMP, and each direction delivered two of two ICMP echoes. With a different station secret the supplicant logged WRONG_KEY, and each direction delivered zero of two. The first harness accidentally invoked BusyBox ip. An intermediate run completed the handshake before its status client could open its local socket. The final runs used Debian iproute2 by absolute path and supplied the writable temporary directory. These observations establish a working ARM64 userspace and software-radio control. BCM4389 uses a distinct FullMAC authentication, key and data path.

## FYG8 firmware locale and CLM delivery

The shipped DHD ELF's `translate_custom_table` contains 138 entries. Its KR row specifies revision 48. Both stock boot archives record a successful `wldev_set_country` call using **KR revision 0**. The successful setter logs the effective code and revision after the firmware call. The later “already configured” log prints the request arguments after a translated comparison. A table entry or a later abbreviated log alone would give an ambiguous account. The retail NVRAM specifies US revision 0 as its file default.

A new ARM64 guest linked the existing brcmfmac OF object and compiled the matching country translation functions. With a KR map on a PCI-ID-only OF node, the parser returned zero but loaded no entries. With the driver's OF compatible and no map it also loaded none. For BCM4389, both attempts to translate a change from XZ to KR returned −22. With the driver compatible and the explicit observed KR mapping it loaded one row and selected KR revision 0. When the incoming firmware abbreviation was already KR and its revision was 48, the translator returned −11 and left 48 intact. These tests identify what a later firmware-stage endpoint description must supply and what a firmware readback needs to measure. The enumeration-only overlay intentionally has no such endpoint node.

The original ARM64 `common.o` download routine sent the verified 52,292-byte stock CLM to an in-memory IOVAR receiver. All 38 transfers had the expected payload bytes, header length, version, type and first/last flags. There were 37 full 1,400-byte chunks and a 492-byte final chunk. On a rejected first or ninth transfer, the routine stopped, queried status once and returned −5, including when the status query itself failed. The shipped Samsung ARM64 code instead uses a 1,408-byte ceiling and rounds header plus payload up to eight bytes. It would split this file into 37 full chunks and a 196-byte tail. The host receivers do not establish which framings the firmware accepts.

The model’s eleventh and twelfth reviews in the same Carbon conversation challenged signature selection, the stock country table, CLM padding, and confusing SoftMAC association with BCM4389 operation. A separate archived vendor service entry reports supported-channel counts of 14, 29 and 59 for the three bands. A guest using the actual brcmutil decoder handled normal 2.4 and 5 GHz descriptors. On a valid Samsung 6 GHz channel-5 descriptor it left the band field at its preceding value, once 2.4 GHz and once 5 GHz. The floor's channel-list consumer reuses that structure. The vendor service counts give no station association measurement on 6 GHz. Faithful 6 GHz channel reporting and the first physical two-band station result remain open.

**FullMAC RAM package.** A separate g0q package combines the six research modules, the upstream-signed regulatory pair, Debian iw and wpa_supplicant, and the three verified FYG8 assets. The retail NVRAM uses the board-specific filename selected by the root's first compatible, `samsung,g0q`. The package omits hwsim, mac80211, hostapd and the UFS trial. A second build links the earlier checked reset/power implementation into a complete brcmfmac module and its matching WCC module. Both packages booted on QEMU through the SysV entry. Each registered brcmfmac and QMP, selected KR and ran the supplicant version query. Both had zero wiphys. A diagnostic sibling of each package added only the earlier firmware resolver fixture. The callback measured 1,687,508 firmware bytes, the 16,600-byte packed retail NVRAM with token efca1035, and 52,292 CLM bytes in both guests. The fixture explicitly supplies the board identity. Driver binding to a BCM4389 and firmware-side consumption still need separate evidence. The checked bundle retains the experimental choice to stop when FLR is unsupported.

Private structured assertions and raw evidence are in `sysv-wireless-verified.json`, `sysv-stage/`, `loader-fdt/`, `debian-wifi/`, `board-locale/`, `clm-wire/`, `bands/` and `fullmac-ram/` in the private follow-up directory.

## First observable firmware exchanges

The two retained boot logs distinguish publication of a shared RAM pointer by the chip from a subsequent two-way protocol exchange. Both reported the same firmware build and RAM size. The pointer differed between the boots. Samsung's polling diagnostic said 340,000 µs on each boot. The kernel timestamps give the distinct elapsed times below. The EDL response had status zero, ring 3 and the debug ring's request ID. The revision query then returned the Broadcom vendor, PCI device and chip IDs. These are the earliest matched request and successful reply identified in these traces. The mainline port omits EDL, so this stock sequence leaves its own first control reply unmeasured. [Retained-log reader](../../workspace/public/src/mainline/s22plus_wifi_h0/stock_startup.py)

| Interval | Previous-boot kernel log | Current-boot kernel log |
| --- | ---: | ---: |
| ARM released to changed shared word | 365.325 ms | 362.193 ms |
| EDL request to matched successful response | 1.302 ms | 1.182 ms |
| ARM released to GET_REVINFO reply | 369.587 ms | 367.277 ms |
| ARM released to successful CLM download | 418.883 ms | 426.186 ms |

Both stock boots selected SEQNUM synchronization for chip-to-host completions. Samsung's receive code calls the negotiated synchronization operation before dispatching a completion. The examined mainline receive loop dispatches from the common-ring read pointer. It has no corresponding modulo-253 completion-marker check. The host evidence establishes a difference in how completions are consumed. Its effect on this handset's mainline traffic remains unknown.

Nine ARM64 userspace cases ran the checked driver's firmware-download and shared-header function bodies with memory-backed I/O. The fixture used the FYG8 firmware and the retail NVRAM with the mainline trailer, checked both copies, and modeled chip release, register reads and 50 ms sleeps. Both stock pointer values worked with the modeled revision-6 and revision-7 headers respectively. Synthetic headers independently selected four- or two-byte indices and the doorbell choice. Publication on poll 100 succeeded. Publication on poll 101 or no publication returned −19 after 100 polls. Both possible header revisions worked in this fixture, so this experiment cannot assign the actual FYG8 revision.

A separate guest ran the complete `brcmf_c_preinit_dcmds` body from the checked ARM64 build's `common.o` against a recording control backend. It read or set `cur_etheraddr` before requesting revision information, depending on whether the host already held a valid address. A revision timeout remained in the revision record but preinit returned zero when later exchanges succeeded. A missing CLM file likewise allowed zero transfers and successful preinit. A rejected third CLM chunk or a failed firmware-version read stopped the sequence. These cases show why a hardware record needs the actual revision reply, CLM outcome and firmware version individually. They do not attribute a physical cause to a timeout.

## Channel identity from a scan request to a BSS report

The baseline encoded a 5975 MHz scan request as 2.4 GHz channel 5. With a normal firmware control-channel field of 5 its BSS-reporting path handed 2432 MHz to the observation callback. For the special 5935 MHz channel it handed over 2417 MHz. The problem persists when a previous decode left no residual band value, because the BSS path independently infers the band from the channel number. A new private module build changes scan/chandef encoding and the BCM4389 BSS path. It preserves the observed 2.4 and 5 GHz controls.

Samsung's matching channel utility generated 230 valid test descriptors across 20, 40, 80 and 160 MHz. These comprise 59 regular 20 MHz primary channels, special channel 2, and the wider channel combinations. The comparator compiled three functions from the same source used to link the complete module. In an ARM64 guest it matched all 230 scan encodings and all 230 channel definitions. With a synthetic 6 GHz band in the kernel's channel table, both a supplied and a derived control channel produced the correct frequency in all 460 BSS cases. With that band absent it skipped all 460. The baseline scored zero in those four comparisons. The rebuilt module registered through the normal SysV RAM package. Its diagnostic sibling still resolved all three selected firmware assets. Neither virtual machine had a Broadcom wiphy. The final BSS publication callback was instrumented, and the production wiphy setup still exposes only 2.4 and 5 GHz. These are channel-format tests, independent of permitted runtime channel count.

The shipped ELF data and relocations bind the shipped Samsung 6 GHz band object to its 60 channel entries and HE capability table. The container is band 3. The individual static channel entries are tagged band 1 and store a full firmware chanspec in `hw_value`. Both Samsung's kernel source and Linux 7.2.11 set each entry's band from its container during wiphy registration. The mainline firmware-channel lookup, however, expects a plain primary channel number in `hw_value`.

A station-only wiphy fixture used the HE MAC/PHY capabilities, MCS/NSS maps, PPE bytes and 6 GHz capability field cross-checked against the shipped module. Linux accepted registration and Debian iw showed all 60 frequencies. Omitting HE made registration fail with −22. With the stock-format hardware values, iw still listed 60 frequencies but zero matched a plain primary number in the driver's lookup. With normalized values all 60 matched. In the 14:20 archive, four stock wificond system-log entries enumerate all 60 frequencies, including 5935, 5975 and 7115 MHz. Their sets exactly match the shipped channel table. The stock WIPS line reports 59 and lists no frequencies. The records do not explain the difference or show that 5935 MHz was disabled. Neither a list nor a count demonstrates an association on a particular channel. A fresh, unprivileged D0 on the exact FYG8 device read the framework country as KR, with matching boot and target checks before and after. It supplied no per-channel firmware readback.

In two isolated software-radio guests the real Debian station completed SAE with required protected management frames at 5180 and 5975 MHz. The AP and station used separate network namespaces and each direction delivered two of two echoes. With a different station secret at 5975 MHz neither direction delivered a packet. Hardware eligibility still requires the actual FullMAC band's firmware response, bandwidth and channel list, and the negotiated authentication path. The port uses the WCC vendor module. Its SAE password callback calls the WSEC PMK command with the passphrase flag. The CYW module uses a different IOVAR. An hwsim SAE success cannot establish either firmware exchange.

Three further reviews in the same Carbon conversation challenged the meaning of the 340 ms diagnostic, the effect of omitting EDL, and the 60 versus 59 comparison. Source and measurements support neither a particular missing channel nor a diagnosis of a dead chip from a control timeout.

The private `followup/channel-start-verified.json` joins the stock timelines, modeled startup, preinit, channel corpus, HE registrations, SAE results and country readback. The original failed BSS fixture omitted its wiphy pointer. The corrected fixture provided the wiphy through the same field as the driver. The checked results use that corrected run. Research files and the linked channel comparator remain under `followup/channel-path/`, `fw-start/`, `preinit-io/`, `stock-he/` and `debian-wifi/` in the private evidence directory.

## Effective 6 GHz channels after driver registration

The earlier HE fixture omitted a step in the real attach path. brcmfmac applies its four-rule regulatory domain before registering the wiphy. Those rules cover 2.4 and 5 GHz. Two otherwise matching ARM64 guests used the same signed regulatory DB, KR country, 60-frequency table and station HE data. Both reported 60 frequencies to Debian iw. With the driver's exact domain, all 60 were disabled at registration. Without that call, all 60 were enabled in the control. This is a result for the Linux port. The stock wificond list, WIPS count and KR framework read are separate observations. A fresh identity-bracketed stock D0 found no iw executable on the shell PATH, so it supplied no per-channel kernel flags. Linux documents the registration-time limits cached on each channel. [cfg80211 regulatory processing](https://wireless.docs.kernel.org/en/latest/en/developers/regulatory/processing_rules.html)

A complete private ARM64 brcmfmac build now checks the BCM4389 g0q board, firmware band list, 6 GHz bandwidth capability and version-1 channel inventory before allocating a station band. Eleven device-free cases exercised the linked implementation's inventory code with controlled firmware replies. Three eligible primaries survived the generic control. The driver's regulatory domain reduced those three to zero. A narrower refresh reduced three to two, and a read failure reduced three to zero. A 20 MHz-only capability and conflicting 80 MHz entries in both orders preserved the width restrictions. The wrong board and dual-band controls skipped both 6 GHz queries. An unsupported query or a mismatched response version yielded no 6 GHz band. Both SysV packages loaded the rebuilt driver and the QMP PHY on plain QEMU, reported zero wiphys, and the diagnostic package resolved the three retail assets.

This prototype only adds restrictions during a direct inventory refresh. Repeating that function alone cannot restore an eligible channel after a temporary failure. The regulatory core can recompute flags before calling the driver notifier. The exact Samsung source falls back from chan_info_list to chanspecs and per_chan_info specifically for firmware BCME_UNSUPPORTED. The normal mainline getter collapses firmware failures into one Linux error. A fallback needs the individual firmware status, a successful transport, and a complete response. The stock format actually returned on these boots, board power limits and the effective per-channel permissions remain unmeasured.

## Real Debian SAE clients through the WCC control path

An ARM64 QEMU station with no network backend exercised the packaged Debian trixie clients, real nl80211 and cfg80211, selected brcmfmac authentication functions and the unchanged WCC object from the rebuilt module. The recording firmware backend checked that the passphrase sent to the WSEC PMK command matched the guest's temporary input. The comparison retained only presence and equality. The scan and connect callbacks were local to the guest. Each connection attempt ended before association.

| Client and synthetic station case | Request delivered to cfg80211 | Result in the selected WCC path |
| --- | --- | --- |
| wpa_supplicant 2.10-24, 5180 MHz, only SAE and four-way offload advertised | The client saw the BSS but could not select a key management method. | No connect request arrived. |
| Same client, legacy SAE feature also advertised | Version bit 2, SAE AKM, no offload password, MFP required, hash-to-element requested. | Key management returned −22 before the password command. |
| iwd 3.8-2, 5180 MHz, default station policy | Version bit 4, SAE AKM, password present, MFP required, PWE unspecified. | WCC submitted the matching passphrase. The firmware-facing MFP field was 1 (capable). Requiring MFP in iwd's configuration changed that field to 2 (required). |
| iwd 3.8-2, 5975 MHz, default station policy | Version bit 4, SAE AKM, password present, MFP required, PWE unspecified. | WCC submitted the matching passphrase and set the firmware-facing MFP field to 2. The local backend accepted both. |

The base donor guest started D-Bus but iwd stopped at its kernel crypto checks. Adding the matching ARM64 AF_ALG hash and skcipher interfaces and algorithm modules allowed the same Debian binary to start. The working station case is conditional on those guest dependencies. Independent failure cases stopped when the firmware-supplicant enable failed, the password command failed, or the WCC callback was absent.

A second 5975 MHz comparison fed a valid synthetic firmware scan record directly into the complete brcmf_inform_single_bss function from the rebuilt port. Its real cfg80211 publication and lookup supplied iwd with a usable BSS when the record included the 6 GHz HE Operation element. iwd's actual request then reached the WCC password command. Removing that element produced a zero return from the same scan-record publisher but no regular BSS lookup and no iwd connect request. This tests the IE bytes and Linux BSS use checks in the host path. The board's real scan-record format, firmware acceptance, H2E selection, association and data transfer still need evidence. The two stock framework archives each advertise WPA3_SAE. The shipped Samsung module also has passphrase handling and a distinct vendor PWE setting. Neither source establishes which authentication path the stock station used.

Nine virtual event sequences exercised the rebuilt port's actual link predicates and connect-result function with the final notification recorded in memory. For the SAE offload profile, successful SET_SSID and completed PSK_SUP produced one success in either order. Either event alone, including a repeated copy, produced none. A failed supplicant event after SET_SSID and a deauthentication after PSK_SUP each produced one failure. Repeating a successful pair after the connection attempt was consumed produced no second notification. The two association-data queries used stubs in this fixture. Separately, the packaged iwd source skips creation of its host EAPOL state machine for SAE offload and has a connect-success path after processing the association response. Delivery of both events and valid association IEs by the FYG8 firmware, and iwd's final station state on the S22+, remain unmeasured.

The private receipt `followup/band-client-verified.json` binds the D0 result, channel tests, ARM64 objects, package manifests and station transcripts to their hashes. Its verifier is `followup/verify-band-client.py`. Source, fixtures and guest receipts are under `followup/driver-reg/`, `fw-bands/`, `wcc-auth/` and `client-shape/`. Eighteen successful reviews used the same Carbon conversation. The last review retracted the inference of exclusive external authentication on stock. The reviewer challenged the scope of the offload and regulatory results. Its claim that stock had disabled 5935 MHz had no supporting per-channel readback. Its proposed WCC password IOVAR also differed from the command in the linked object.

## Stock association and firmware channel-list fallback

Two explicitly authorized, unprivileged station-status reads on the same stock FYG8 boot returned a completed 5745 MHz association. The second read captured the full 802.11ac field and link rates of 390 Mbps TX and 780 Mbps RX. The first read's formatter captured only the prefix of the standard field. The Android security type was 2 (PSK). This is a stock 5 GHz association. No traffic test was run during these reads. The private observer filtered out network names and addresses before host capture, verified the exact target and boot around each read, and sent no command to another device. [Android WifiInfo API](https://developer.android.com/reference/android/net/wifi/WifiInfo#SECURITY_TYPE_PSK)

The ARM64 instructions in the shipped dhd.ko reference chan_info_list, issue a 4096-byte GET_VAR, compare the returned status with −23, and branch around the chanspecs request on inequality. A later instruction sequence references per_chan_info. The stock message builder caps the submitted input at 2008 bytes. The source passes 256-byte buffers for scalar requests. A list request therefore has a meaningful name prefix, a padded 2008-byte input and a 4096-byte reply reservation. The actual returned byte count comes from the completion. The stock RAM firmware image has no standalone NUL-terminated copy of these three names under the search used. Neither of the two retained dumpstate texts contains the names. The shipped host branches establish supported host behavior. Which branch the physical firmware took remains unknown.

The new private g0q build keeps a completed firmware status separate from transport errors, checks the echoed command and 16-bit transaction ID, and reads only the returned bytes. It uses the observed stock buffer sizes. The legacy path queries each unique, explicitly listed 6 GHz 20 MHz primary once and withholds wider widths when only per-primary evidence exists. This conservative interpretation can understate capability. It also withholds the whole new band if an individual query cannot be validated. The production brcmfmac and WCC objects loaded through the SysV RAM package. The diagnostic sibling still delivered the retained board assets. Plain QEMU reported zero physical wiphys.

Eighteen ARM64 cases exercised the actual port getter, request-header builder, completion parser, reply validation, inventory filter and cfg80211 registration against a controlled responder. A completed −23 selected the legacy queries. A different firmware error, a timeout, a mismatched transaction or command, and an incomplete version-1 list each stopped before the legacy request. The mixed legacy list produced five unique primary queries and three eligible primaries, including one passive channel. A duplicate-filled full-band case queried 60 unique primaries once each. Its synthetic policy restricted one. Four-byte and padded scalar replies both worked. All registered 6 GHz channels remained disabled under the driver's original regulatory rules. The first fixture used the wrong reservation pointer. The retained passing cases use the corrected fixture and check zero unexpected requests.

## Completion-ring timing and repeated attachment

Both stock boots logged SEQNUM and later enabled fr_phase_nibble. The matching sources assign separate roles to them. SEQNUM selects the chip-to-host completion check per ring. The phase nibble applies when a host-to-chip TX flow ring wraps. The chip-to-host sequence starts at 254, so the first expected last-word marker is 1 modulo 253. Samsung's compiled routine contains a modulo-253 comparison, five 512-iteration polling stages and a final failure path. A model ran the matching ARM64 source with the control, TX and RX ring lengths from the Samsung header. All 1,518 ready items across three independent rings passed, including six zero-valued wrap markers. Publication after 2,559 modeled delay calls succeeded. Publication during the 2,560th delay was too late for another sample. The latter case scheduled 768,000 microseconds of delays in the model. It gives no physical DMA latency or safe Linux interrupt wait budget. In a separate ARM64 test, the donor's normal common-ring reader dispatched 54 ready items across a wrap and published three read-pointer updates. Implementing a negotiated non-EDL synchronization path and checking it against actual firmware remain open.

Four radio-free QEMU rounds then ran the rebuilt driver's real message-buffer attach and detach functions with a software peer on the control rings. The peer used real kernel workqueues and the guest DMA API. It supplied the firmware reply bytes in memory. It sent the ACK and completion through the donor receive loop. The full query path rediscovered three eligible primaries on the first legacy attachment, one on the version-1 attachment, none on the other-board control, and three on the final legacy attachment. The real wiphy register, unregister and band-free path ran in the three positive rounds and retained the four-rule regulatory limit. All 16 requests received matching completions across those rounds. Every streamed mapping had a matching unmap (27, 22, 20 and 27 per round). The coherent buffer allocation and free sizes also matched (2008, 2008, 1518 and 2008 bytes). Each detach cleared the protocol pointer. This resource accounting covers the exercised device-free paths. KASAN and kmemleak were disabled. The PCI remove path still releases IRQ, scratch and rings before invoking the device reset. Endpoint DMA quiescence at removal remains unobserved.

The nineteenth and twentieth reviews in the same Carbon session challenged reply lengths and teardown. The Samsung header and shipped comparison corrected the suggested buffer-too-short code to −14. The two accepted review suggestions led to separate reservation and returned-length checks, then repeated attach and teardown through the actual message-buffer implementation. The private receipt `followup/legacy-ring-verified.json` binds the disassembly, modules, QEMU records and D0 results. The inputs and verifier are under `followup/fw-legacy/`, `ring-sync/`, `msgbuf-life/`, `msgbuf-wire/` and `followup/verify-legacy-ring.py`.

## Why stock selects KR revision 0 and when Linux rechecks it

Both FYG8 stock archives report successful lookup of the external CLM file before the KR/0 setter succeeds. The shipped blob-lookup function stores one on success and zero on failure. The shipped country customizer branches on the same field. For KR with the blob present, it preserves the caller's revision. On the other branch it can select the KR/48 translation-table row. An ARM64 replay of the matching Samsung functions with the table bytes from the shipped module produced revisions 0 and 48 for those two paths when given input revision 0. An input of 48 stayed 48 on both paths. The shipped no-change check compares the returned 32-bit revision and the two letters of each country field after translation. This accounts for the apparent discrepancy between the static table and the boot records. The country behavior depends on the blob path. A successful mainline preinit with no CLM transfer still provides no evidence of that equivalence.

The private g0q notifier now checks a complete firmware tuple against an explicit board mapping before and after a channel inventory. It only adds restrictions to the kernel's channel flags. Eleven targeted callback cases covered same-abbreviation revision and locale mismatches, a short read, firmware rejection, an unrecognized country, a missing mapping, and a change first visible on the second read. The three-band guest ran the actual driver's wiphy setup and channel-list decoder. With the supplied firmware list, 2412 and 5745 MHz remained enabled through all eleven cases. The driver's original regulatory domain kept every 6 GHz channel disabled.

A separate guest used actual cfg80211 user country requests and the signed DB. After a modeled inventory failure at registration, two further KR requests returned success. Neither caused a driver callback. A DE transition and a later KR transition did deliver notifications. The latter completed the inventory. A final port build instead retains a single read-only recheck for the next ordinary primary station open after a qualifying failed notification. With the same KR domain throughout, the real driver open path read the country twice around one fresh inventory. A second open issued no additional country or inventory requests. The test used an already configured virtual dongle and a previously allocated 6 GHz band. Recovery here means that the inventory could be measured again. The wiphy still had zero enabled 6 GHz channels. Missing initial band discovery and a station that stays open without another notification or open have their own limits.

## Three completion rings and the FullMAC data path

For this board, the private driver now selects its receive path from the shared firmware flags. With SEQNUM selected, a single work item serves the control, transmit-completion and receive-completion rings. Each has its own modulo-253 sequence. The reader samples the last word and orders payload reads after a matching marker. The threaded IRQ schedules the work and can return. The DMA-index-only path retains its existing consumer. An XOR-only indication is unsupported by this prototype. Shared revisions before 7 use 16-byte TX and 32-byte RX slots, revision 7 uses 24 and 40. Control completions use 24 bytes in both. Neither stock archive exposed a numeric shared revision or RX offset in the searched DHD log formats. The real hardware values remain open. [Linux DMA ordering guidance](https://docs.kernel.org/core-api/dma-api-howto.html)

Six ARM64 guest attachment cases exercised a ready marker, publication after the first notification, pause and resume with the head still pending, expiry followed by a later notification, and cleanup with an unfinished head. A 255-query sequence crossed both the ring index and sequence wraps. A late completion before expiry was consumed without a second notification. After expiry the driver retained the cursor and processed the item on a later notification. A permanently missing head can therefore stop progress on its ring. The 768 ms automatic recheck window is an experimental scheduling choice derived from the stock delay model. The tests provide no physical timing distribution. An ordinary cfg80211 attach failure with the virtual bus down cleared the interface state and canceled pending work before release. The test device had no physical PCI IRQ.

The final instrumented sibling used a real registered Linux netdevice, the brcmfmac TX queue, flow creation and deletion, three kernel DMA rings, the normal RX completion handler, and a local software peer. Each row below is a separate run. The peer returned each well-formed Ethernet payload to a kernel packet handler, which compared every byte. Each flow and coherent control buffer was freed with its own original address and size.

| Modeled layout | TX framing and RX payload offset | Frames returned intact | Full 1500-byte payloads | Payload bytes returned |
| --- | --- | ---: | ---: | ---: |
| Pre-revision-7 TX/RX slots | Ordinary Ethernet TX, shared RX offset 8 | 260 / 260 | 65 | 136,695 |
| Revision-7 TX/RX slots | Host short-form LLC/SNAP TX, explicit RX offset 12 | 260 / 260 | 65 | 136,695 |

Each run exercised 27-, 64-, 512- and 1500-byte payloads, nine receive-buffer posting batches and 320 posted data buffers. Both RX and TX completion counters advanced independently across the modulo boundary. There was no AP, air interface, IP protocol exchange, measured throughput, or physical DMA producer in this experiment. The uninstrumented final module and WCC sibling also loaded through the ordinary Debian SysV package. Its diagnostic companion resolved all three stock firmware assets.

## Stock runtime power transitions

The first complete stock runtime suspend/resume sequence in each archive includes a D3 mailbox request and acknowledgement, RC0 reaching L2 idle, endpoint reset assertion, resume entry, endpoint reset release, link initialization, Gen2 ×1 readout and the recorded runtime resume end. The decoder rejects a sequence that crosses another suspend entry. Net-queue logging differed between archives, so the timing joins use the common resume-end event.

| Observed stock interval | First archive | Second archive |
| --- | ---: | ---: |
| D3 request to chip acknowledgement | 20.577 ms | 20.464 ms |
| Endpoint reset release to RC0 link initialized during resume | 16.493 ms | 16.607 ms |
| Runtime resume entry to runtime resume end | 22.831 ms | 23.436 ms |

Other attempts in the retained sections logged suspension aborted for a wake lock. An acknowledgement alone cannot certify entry into a low-power state. The donor's PCI driver registers system suspend/resume and freeze/restore callbacks. The stock runtime trace does not establish equivalent Linux runtime power management. A guest ran the system-PM function bodies with the real message-buffer worker and substituted mailbox and device-register operations. The missing D3 acknowledgement returned −5, restored the up state and re-enabled the worker. A successful D3/hot-resume pair preserved the pending ring cursor, then delivered the ready item. Physical IRQ masking, clock and rail behavior, cold re-probe and actual S22+ suspend/resume still need their own evidence.

Four more reviews in the same Carbon conversation challenged the early-return inference, what qualifies as a recovered inventory, the small initial frame sample and the distinction between hot resume and physical recovery. The private verifier and receipt are `followup/verify-station-rings.py` and `followup/station-rings-verified.json`. The complete uninstrumented module source and binary are under `followup/station-open/port/`. The initial data fixture compared the last allocation size with the last free size despite different release order. The final fixtures check individual allocation/free pairs. The first stock timing join could cross into another cycle when a net-queue line was absent. The published values use the corrected single-cycle decoder.

## IPv4 and IPv6 through the FullMAC message rings

A Debian ARM64 guest ran two Linux network namespaces with independent addresses, routes and neighbor tables. The station netdevice sent packets through the driver's message-buffer TX function. A software firmware peer consumed TX posts and delivered the decoded Ethernet frames to the other namespace. Its outbound frames filled the station driver's posted RX buffers. The guest had no QEMU network adapter. The netdevice entry used a test transmit wrapper, so this experiment starts below station association and authorization.

| Test in each slot layout | Observed result |
| --- | --- |
| Dynamic neighbors after flushing both tables | Both endpoints resolved IPv4 and IPv6 neighbors |
| Two echoes per direction at 56-byte ICMP payload | 8 replies across the two address families |
| Two echoes per direction at 1472-byte IPv4 or 1452-byte IPv6 ICMP payload | 8 replies at IP MTU 1500 with fragmentation disabled |
| Lower peer interface, flush the IPv4 neighbor, try again | Zero replies in both layouts while the simulated transmitter continued to consume descriptors |

The two layouts together produced 32 echo replies. In the short-form LLC layout, the peer read both Ethernet addresses and the protocol from the DMA-mapped frame and checked them against the TX descriptor. Both layouts verified the posted DMA address. Driver TX and RX completion counts matched the frames seen in each direction, with paired mappings and allocation release. The first guest package omitted the parent directory of the Debian IP tools. A subsequent attempt completed IPv4 but its neighbor-state parser rejected trailing whitespace. Both issues were corrected before counting any completed runs. TCP retransmission, queue backpressure and radio traffic remain unmeasured.

## Samsung scan records and duplicate handling across bands

An ARM64 userspace program compiled against the vendor headers generated three valid synthetic ESCAN records independently of the port definitions. The same 60 bytes of information elements followed fixed BSS portions of 132, 144 and 152 bytes for v109, v109_1 and v109_2. All had a 12-byte outer header. Disassembly of the shipped FYG8 driver's single-BSS reporter independently confirmed loads at offsets 72 and 78 for chanspec and signal, and 116 and 120 for IE offset and length. These stock instructions identify fields the driver consumes. The actual firmware record length and scan request version remain unknown.

Each layout passed through the rebuilt driver's partial ESCAN handler, list copy and success handler. Real cfg80211 lookup returned the 5975 MHz entry, the exact IE bytes, −40 dBm and beacon interval 100. Debian iwd subsequently issued the SAE connect request. The harness supplied the firmware events directly and observed the completion callback. It used a wiphy on which the test channel was available. No firmware association occurred.

The port used the legacy 2/5 GHz channel decoder again during duplicate comparison. Its default branch leaves the band unset for the 6 GHz encoding. The successor compares the D11AC band bits when either record is 6 GHz on the exact g0q board. Two guest boots submitted four valid partial results apiece with the same SSID and BSSID, repeating 5 and 6 GHz reports in different orders. Both retained two entries. The 5180 MHz signal stayed at −51 dBm, while the stronger repeat updated the 5975 MHz entry from −40 to −33 dBm. The complete uninstrumented module built under `followup/scan-port/port/`.

Two further reviews in the original Carbon conversation challenged the DMA-header shortcut and the inference from vendor headers to firmware emission. The proposed event delivery path still needs verification. The donor provides an explicit `MSGBUF_TYPE_WL_EVENT` consumer tied to posted event buffers. An ordinary Ethernet RX completion alone does not exercise that handler. Checking two archived stock dumpstate files also yielded no named SET_SSID/PSK_SUP pair that establishes firmware event order for a completed association. The private verifier and receipt are `followup/verify-stack-scan.py` and `followup/stack-scan-verified.json`.

## Stock scan request version and the complete guest scan transaction

Two independently retained stock boots log `__wl_cfg80211_up : scan_params version:3`. The Samsung source selects that value from the interface-major field of the `scan_ver` response. It puts the selected major in the outer ESCAN request and the inner scan body. When reading or writing these formats the fixed request body length, total ioctl length and returned BSS-record length have different meanings. The two log lines settle the stock driver's version selection. Neither log includes the raw firmware reply or the bytes of an individual scan request.

The previous private port asked an integer-style availability question and serialized at most v2. The new g0q path reads the typed reply on the first normal scan. It validates the reply version, declared length, interface major and returned bytes before caching a decision for the attachment. A completed firmware unsupported status selects the legacy layout. Incomplete replies and other errors leave the scan unsent and allow a later normal request to observe the version again. An unknown reported major stays unsupported. Other boards retain their existing version selection.

The Debian guest ran the real `brcmf_cfg80211_scan` callback, the message-buffer GET/SET commands, and the driver's scan completion path. An independent encoder built standard firmware event headers with the Samsung types. The software peer used the DMA address and packet ID from an actual posted event buffer, then published a `WL_EVENT` completion with the expected sequence marker. Linux recovered the packet, dispatched it through the firmware event worker, updated the cfg80211 cache and notified a subscribed nl80211 listener. The listener subscribed before starting `iw scan trigger` and checked the terminal event's interface. `iw scan dump` then read the result. Real firmware, PCI interrupt and RF operation remain outside this guest.

| Guest case | Observations |
| --- | --- |
| Interface majors 2 and 3 | Passive scans produced empty caches. Directed scans returned the synthetic network at 5180 MHz and −51 dBm. A subsequent scan with no completion reached the driver's ten-second timer and produced an aborted nl80211 notification. |
| Legacy firmware unsupported response | The same sequence ran with a v1 request and legacy abort body. |
| Unknown major | Two separate scan attempts queried the version. Neither submitted an ESCAN command. |
| Short response or other firmware error, followed by a valid response | The first attempt submitted no scan. A later normal request selected v2 or v3 and completed the same positive and timeout cases. |

An independent ARM64 decoder compiled against the Samsung headers read all 15 start bodies and five abort bodies from the actual guest command ring. The v2/v3 inner length was 72 bytes and the v1 fixed portion was 64. The channel count, aligned directed SSID, broadcast destination and passive flag matched. The directed `coloc` request set the RNR bit in v3. The zero-filled timeout bodies were 66 bytes for v1 and 74 for v2/v3, including the single no-channel sentinel. Disassembly of the shipped abort function corroborated both buffer sizes and channel locations. The guest does not measure the firmware's response to these commands, dwell times or discovery of a colocated AP.

The first immediate-completion fixture could finish before the combined `iw scan` invocation observed a multicast notification. The final listener eliminates that observer race. A separate early fixture omitted the driver's wiphy pointer on an error-reporting path. The fully bound fixtures supplied the pointer and completed every negative case. Two further same-conversation Carbon reviews challenged the completion transport, request lengths, firmware acceptance and scan identity. The private verifier and receipt are `followup/verify-event-scans.py` and `followup/event-scans-verified.json`. The uninstrumented port and two verified Debian RAM bundles are under `followup/scan-version/`. Both bundled guests loaded the modules and had zero hardware wiphys.

One limitation is directly visible in the captures. The scan-version build used a constant sync ID. The modeled partial result had a different ID and still reached the cache. The evidence demonstrates the complete scan data path for a single outstanding request. It leaves correlation across consecutive or timed-out scans open.

## Correlating consecutive scans on g0q

In the shipped `wl_do_escan`, the host loads an unsigned byte and writes it to the 16-bit outgoing request field. The shipped `wl_escan_handler` reads the incoming 16-bit field at byte 8, compares it with the host byte and branches on mismatch. The source and executable also show one- and two-step counter advances on different stock paths. This establishes stock host behavior. The firmware's full supported ID range and the timing of real late events remain unknown.

The successor assigns a new ID per submitted ordinary primary managed-station scan, using the low byte on the wire. The event handler requires the same interface and a matching returned header for that active scan. A full-width host generation protects against previously queued timeout work. The host can therefore distinguish adjacent scans through byte rollover. An event delayed until its wire ID is reused could still alias a later scan. The prototype advances once per submission and retains the Linux single result buffer. P2P, roaming scans and cross-attachment event lifetime have separate behavior.

Two ARM64 guest executions made six ordinary `iw` requests apiece. One sequence used IDs 0 through 5 and the other used 254, 255, 0, 1, 2, 3. Each included a real driver timer expiry. During the next scan the peer delivered a previous scan's partial result, success and abort, plus an untagged success. At an observation point after both worker queues drained, the current request remained active and its result list was empty. Running the timeout worker again with the previous captured generation also left it active. Valid tagged results then appeared in the Debian cache, and a matching firmware abort produced an aborted notification before a subsequent scan succeeded. The test covers an asynchronous firmware model. Actual FYG8 terminal payloads and delays still require hardware evidence.

## What the Debian station connect path sends and reports

The port already contained a versioned join encoder and its WLC version selector. The earlier report identified WLC 14.4, and both archived stock boots explicitly selected `join_ver:1`. Compiling Samsung's v0 and v1 fill routines against the vendor headers produced independent ARM64 reference bodies. Given a zeroed v1 allocation, the routines left both version fields zero. The ordinary target join included one chanspec, took 78 bytes and requested a 320 ms active dwell with 16 probes. A channel-only or BSSID-hinted join took 78 bytes with 80 ms and four probes. Only the hinted case set the association-hint bit. The wildcard body was 76 bytes. These are encoded requests, not measured radio dwell times.

The g0q primary station now preserves explicit BSSID precedence, distinguishes a hint from a fixed BSSID and uses the stock dwell choices in the existing v1 encoder. The shipped association-info reader also subtracts four fixed request bytes, ten for a reassociation request, and six fixed response bytes before reporting the information elements. The donor treated the two body lengths as IE lengths. The new g0q reader checks firmware status and actual returned byte counts, then publishes the complete IE pair. A failure in the second read clears the first result as well.

| Eight guest requests to a modeled open AP | Linux observation |
| --- | --- |
| Three successful joins with complete metadata | Fixed BSSID, channel-only and hint commands each produced a success event. Its four request IE bytes and five response IE bytes matched exactly. `iw link` showed connected and carrier was up. Both association-style and reassociation-style length accounting were exercised. |
| One successful hinted join with unavailable response IEs | The connection and carrier came up. Both IE attributes were absent. |
| Two accepted join commands followed by a firmware no-network result | Linux reported connection failure, carrier stayed down and `iw link` showed disconnected. |
| Two join commands rejected at command submission | Userspace received a command error, carrier stayed down and no second join encoding was submitted. |

All eight outgoing bodies matched the independent Samsung reference byte for byte. The model supplied a 14.4 WLC version, ordinary firmware commands and valid association frames through posted event buffers. Real driver callbacks, nl80211 clients and kernel carrier state participated. The mock advertised an open network. The test establishes neither protected key negotiation nor real radio association. In particular, setting the reassociation flag in the modeled metadata exercises the length accounting only.

The first join fixture omitted station statistics support needed by `iw link` after a successful connect and inherited a scan-error setting in one rejection case. The final fixture supplies a vendor-format station record, uses the real station query callback and keeps the scan setup independent of the join outcome. Two further original-session Carbon replies covered scan lifetime and an initial join question. That join prompt incorrectly described the donor as having only the unversioned encoder. A corrected review request hit the provider's quota before it returned a reply. The comparative command evidence above comes from local executions.

The compiled successor, RAM bundles and cumulative driver source overlay are under `followup/join-port/`. The patch applies to the retained donor source including its earlier patch series. A clean temporary replay matched all recorded source files and rebuilt matching code and read-only-data sections for both brcmfmac modules. It does not include a qualified board boot image. The private verifier and receipt are `followup/verify-scan-join.py` and `followup/scan-join-verified.json`.

## WPA2 offload, IP and TCP on one managed interface

A Debian ARM64 guest ran the normal Linux WPA2-PSK connect request with CCMP and a fresh, guest-generated PMK. The firmware model acknowledged supplicant enablement and the PMK command. The complete brcmfmac connection callback and event worker processed the association and key-completion notifications. With either notification alone, the station remained connecting with carrier down. Both orders of successful notification brought carrier up. A firmware key-failure notification produced a failed nl80211 connection result and zero data completions in both slot layouts. The guest supplied firmware decisions. There was no radio or cryptographic handshake on this FullMAC path. The separate software-radio handshake remains independent evidence.

The same managed wireless netdevice then used the normal brcmfmac transmit entry, both data rings, and two Linux network namespaces with distinct routes and dynamic neighbor tables. IPv4 and IPv6 pings, including 1500-byte IP packets, completed in both directions. On a user-initiated disconnect the g0q station now lowers carrier before reporting the local disconnection. The model delivered a later ordinary link-down event, and the real driver retired its flow rings. Reconnecting preserved the interface index, created fresh flows and returned IPv4 and IPv6 replies.

A TCP application simultaneously wrote and checked an independent byte sequence in each direction. Across both layouts, both address families and three firmware-model configurations the endpoints sent 24 MiB of application data, counted once per sender. All receivers matched every byte. In the loss configuration the peer discarded one ordinary data segment per family per layout. Each of the four station endpoints reported one TCP retransmission, with complete streams at both ends. These runs measured transport correctness within the guest. Radio throughput, aggregation, saturation of the driver's queue watermarks and physical suspend remain unmeasured.

## Stock TX phase negotiation and wrap

Both archived stock boots log `fr_phase_nibble enabled`. The vendor source requests it through `WLC_SET_VAR` with the name `bus:fr_phase_nibble` and a one-byte value. In the shipped driver's TX function, an ARM64 byte load of the flow ring's current phase feeds byte 2 of the outgoing TX descriptor. The allocator changes phase on a reservation at the ring base, including the first reservation. The executable selects 0xa0 followed by 0x50 for the nibble format, or alternates 0x80 and 0x00 for the single-bit format. The source's TX-post path does not assign a per-post epoch counter. The modulo-253 device-to-host completion markers are a separate mechanism.

The uninstrumented mainline candidate now performs the phase SET through its normal message-buffer initialization hook before creating station flows. A matching successful command response selects the nibble format and a completed firmware unsupported response selects the single-bit format. An unrelated firmware error or missing completion leaves the selected format unconfirmed and initialization returns an error. A second call on the same attachment sent no second command. Freshly configured TX rings start with a new phase state.

| ARM64 test | Result |
| --- | --- |
| Accepted nibble format, explicit single-bit fallback, and nibble with one TCP loss per family | An independent per-flow ordinal check matched all 9,979 TX descriptors across 18 wraps. |
| Disconnect followed by a new join | Each positive run retired all old flows, reused two flow identifiers and checked the first post on each new flow. |
| Other firmware error and missing reply | No station interface or data path ran. Each attachment issued exactly one negotiation command. |

The first reconnect fixture omitted the link-down event subscription and consequently left two flows allocated until teardown. The corrected fixture registered the normal handler and checked retirement before reconnect. The synthetic peer uses 512 completion slots for sustained traffic. Actual chip slot depths, raw hardware descriptors, host-to-chip control and RX-post formatting, and firmware acceptance on a mainline boot retain their own proof requirements.

The same archive check also found, in each stock boot, a country read classified by Samsung as uninitialized, a successful external CLM download, a subsequent initialized country read and the firmware-reported CLM version. This narrows the remaining CLM question to what happens on a fresh **mainline** attachment. No new device action was needed. The private verifier is `followup/verify-managed-flow.py`, its receipt is `followup/managed-flow-verified.json`, and the replayed uninstrumented driver overlay and two Debian bundles are under `followup/flow-phase/`. The previously deferred Carbon review still has no response in this unit.

## External CLM bytes on a fresh driver attachment

The g0q port now sends the retail CLM using Samsung's 1,408-byte chunks and eight-byte alignment. An ARM64 reference program compiled from the matching vendor encoder emitted 38 commands for the 52,292-byte file. The shipping module's disassembly independently agrees on the chunk and alignment constants. In an ARM64 guest the kernel firmware loader opened the packaged file, the actual brcmfmac preinit routine submitted the commands on its message ring, and a modeled endpoint replied. All serialized command bytes, including the 148 padding bytes, matched the vendor reference. The final command carried 196 file bytes.

| Model response on a fresh attachment | Driver observation |
| --- | --- |
| All chunks acknowledged | The driver queried country before and after the transfer. The model produced unset → initialized, initialized → initialized, and unset → unset in separate runs. A short final country reply produced an unknown result. |
| Ninth chunk rejected | Nine submissions, eight acknowledgements, one diagnostic status read, and preinit returned −5. |
| Final completion carried a different transaction ID | The driver counted 37 acknowledgements for 38 submissions, collected status once and returned −5. Whether the endpoint consumed the last command remains unknown. |
| External file omitted from the RAM archive | All six runs submitted zero chunks and still queried the firmware version. One returned the same model-supplied version label as the successful transfer. |

The paired guest archives differed by just the CLM file. Thus a version label alone cannot establish an external transfer. Receipt of every matching completion also leaves the regulatory outcome dependent on firmware. Both uninstrumented Debian bundles booted with the updated driver. Its cumulative source overlay replayed on the retained donor tree and reproduced the recorded module sections.

## Debian iwd on the combined 5 GHz FullMAC path

Debian iwd discovered a modeled 5180 MHz SAE network through the brcmfmac scan path. It requested required management-frame protection and the firmware supplicant received a 24-byte disposable passphrase argument. The test advertised SAE offload and used the shipping-path WCC callback body. When association arrived first, the station stayed connecting until key completion. Reversing the order also kept carrier down until the second event. In each successful guest, iwctl reported connected, IPv4 and IPv6 pings returned in both directions, and the local disconnect lowered carrier. A modeled key failure gave iwctl an error, left carrier down and produced zero data completions. All three runs finished with no pending scan and balanced streaming DMA mappings.

The fixture supplied the association and key decisions. These runs exercise iwd, the driver and IP on one managed interface. Physical SAE exchange on the BCM4389C1 remains unmeasured. In the initial fixture D-Bus policy prevented client observation, and an inherited scan shortcut left a new scan unfinished after the negative case. The final runs used the working client policy, completed pending scans and synchronized guest teardown separately from interface state.

## RC0 requester translation on the composed g0q tree

An isolated ARM64 guest used the exact g0q RC0 map bytes and provider cell counts on inert device-tree nodes. A virtual PCIe root port supplied a real Linux endpoint at requester 0x100. The PCI alias walk, kernel OF map lookup and ARM SMMU specifier decoder produced stream ID 0x1c01, mask zero. The separate MSI lookup returned ITS DeviceID 0x5981. The root request resolved to 0x1c00 and 0x5980 respectively.

The sister-board host parser placed the endpoint word 0x01000100 in slot 21 of a RAM-backed controller table. The unmodified floor parser returned success but populated only slot 7 with the wrong word. A separate function lookup for requester 0x101 exposed a second false positive. The generic IOMMU helper returned zero and passed the input ID through without a matching provider, while the MSI mask still mapped it to 0x5981. A provider match and the resulting specifier are required to identify a translation. These observations cover the host calculations. Physical link, endpoint DMA and interrupt delivery remain separate measurements.

The verifier and receipt are `followup/verify-clm-sae-sid.py` and `followup/clm-sae-sid-verified.json`. The latest uninstrumented driver overlay and bundles are under `followup/clm-attach/`. CLM, iwd and PCI model inputs and results are under `followup/clm-session/`, `followup/iwd-fullmac/` and `followup/rc0-sid-guest/`. The deferred corrected same-session Carbon review remains pending.

## Station TX queue stop and wake under load

Four isolated Debian ARM64 guests used the managed 5 GHz iwd connection and an ordinary UDP socket to fill a station flow. A fixture withheld TX descriptor posting, then granted counted batches to observe both boundaries. In each of twelve cycles the real netdevice remained awake with 1,024 queued packets, stopped at 1,025, stayed stopped with 768 remaining, and woke at 767. Carrier remained up throughout. After each cycle the peer application checked all 1,033 consecutive datagrams and their contents. The aggregate was 12,396 verified datagrams. These runs establish queue behavior under controlled backpressure. They provide no physical throughput or latency figure.

A separate fixture attached two driver flow queues to the same live station netdevice. With both flows blocked, draining just one left the netdevice queue stopped. Draining the second while the firmware flow-control reason was held also kept the netdevice stopped. This isolated test exposed an interaction with the driver's bus-up callback. The previous g0q port woke the queue on bus-up even when its own state still recorded a blocked ring or a firmware hold. The corrected g0q port checks the stop-reason mask under the interface lock. It preserved both holds in separately observed transitions, and it woke a bus-only stop after the holds cleared. The comparison called the actual bus-state function in the guest. A physical suspend, endpoint reset or link retraining did not participate.

The first traffic fixture used the default socket send buffer and stalled before reaching the target backlog. A later batch on the shared traffic priority produced an extra queued frame at one threshold. The final runs reserved sufficient guest socket buffer, selected a dedicated socket priority and confirmed delivery on that flow before applying the hold. The replayed uninstrumented driver and both verified Debian bundles are under `followup/flow-wake/`. The comparison data, executable checks and digests are under `followup/flow-water/`, `followup/verify-flow-wake.py` and `followup/flow-wake-verified.json`.

## Chip identity before message-buffer attachment

The preceding FullMAC guests supplied the board name and bus chip number before message-buffer attachment. Following the ordinary PCI probe uncovered a missing handoff. The chip-recognition code had already decoded the chip number and revision into the chip object. PCI probe copied a different, zero-initialized field into the bus. Its only use in the previous source was this read. The message-buffer code chose its coherent input buffer and TX phase initialization from that zero before the later firmware revision query could update the bus.

Six ARM64 guests exercised the real PCI probe from chip identification through module settings, board lookup and wiphy allocation. The chip-register result and PCIe core were modeled. An unbound QEMU PCI test function supplied the Linux device and DMA API; the driver was handed the BCM4389 table entry. The fixture stopped the hardware probe before OTP and firmware download, installed modeled rings, then ran the normal protocol dispatcher, preinit commands and post-preinit phase hook. The g0q board name came from the device-tree root. The experiment exercised the software handoff without enumerating a Broadcom chip.

| Probe and firmware-revision case | Coherent command buffer | TX phase negotiation |
| --- | --- | --- |
| Prior g0q port, successful revision read | 1,518 bytes both before and after the read. The bus learned the chip number late. | Zero requests, default format. |
| Prior g0q port, unavailable revision | 1,518 bytes. The bus still had no chip number. | Zero requests, default format. |
| Corrected g0q port, successful or unavailable revision | 2,008 bytes from attachment in both guests. The recognized chip and revision were already present on the bus. | One request, nibble format after modeled success. |
| Other board with the same chip, or g0q board with another chip | 1,518 bytes in both controls. | Zero requests, default format. |

All six guests returned success from preinit and the phase hook, which illustrates why those return codes alone missed the defect. The g0q PCI port now publishes the recognized chip and revision before allocating the core driver. The existing PCI completion-mode selector uses the same board/chip predicate. The earlier command-ring tests still describe behavior after selection. This test identifies which behavior the actual probe ordering selects. It does not establish physical attachment or firmware acceptance.

The final guest uses asynchronous modeled completions and a packed virtual DTB for the comparison board. The initial synchronous-completion fixture did not reach its end marker, and the original padded QEMU DTB produced no userspace result for that control. The latest replayed uninstrumented source overlay and two Debian RAM bundles are under `followup/probe-identity/`. The verifier and receipt are `followup/verify-probe-identity.py` and `followup/probe-identity-verified.json`.

## Control and RX-buffer submission headers

The shipped FYG8 module initializes the control-submission and RX-buffer-submission ring sequences to 254 and their phases to zero. For data RX posts, event/reply buffer posts, IOCTL requests and flow create/delete requests, the shipped ARM64 instructions and matching vendor source store phase in byte 2 and epoch in byte 3. In common rings the phase alternates between 0x80 and 0x00 starting with the first slot. Each ring has its own 32-bit sequence and writes sequence modulo 253, giving first epoch 1. TX flow-ring nibble negotiation is independent.

Four Debian ARM64 guests captured the type, ring slot, phase and epoch of each descriptor at the modeled consumer. Each saw 607 control posts from five message types and 1,120 data RX-buffer posts. In all four, the station application received and checked 1,056 ordered UDP datagrams sent by its guest peer. The earlier port left both header bytes zero. Per guest, 605 control posts and 1,116 RX posts differed from the reference, despite successful traffic on the permissive model. In the corrected port all 3,454 descriptor records across two guests matched an ARM64 encoder built from the vendor's header types and producer assignments. These cases covered both accepted TX nibble format and explicit single-bit fallback. Each guest crossed nine control-ring and eight RX-ring boundaries, as well as two and four epoch rollovers respectively.

The guest deliberately cancelled its first entire RX reservation, then posted three buffers from a partially fulfilled RX reservation. The control path also filled three of eight reserved event buffers. The normal driver cancelled the unused slots. The corrected sequence advanced only for populated descriptors. The fixture initially lacked the wiphy normally allocated before protocol attachment and could not log an allocation failure. The final fixture supplied it. Physical acceptance and the requirement level of each header field on FYG8 remain open.

The uninstrumented driver, rebuilt section comparison, ARM64 vendor reference, four guest logs and two Debian bundles are under `followup/common-submit/`. The machine comparison is `followup/verify-common-submit.py`, with hashes and per-ring counts in `followup/common-submit-verified.json`.

## PCI cold re-probe and the asynchronous firmware result

A userspace PCI endpoint behind a virtual root port exposed Broadcom 14e4:4441 with class 028000. The real guest PCI core bound the instrumented driver through its normal ID table. Changing only the class to 020000 left the function enumerated and unbound. The QEMU endpoint exposes an inert memory BAR. It uses a local Unix socket and no physical PCI device. [QEMU vfio-user device documentation](https://www.qemu.org/docs/master/system/devices/vfio-user.html)

The Linux system-PM resume callback read a zero interrupt-mask register from that BAR and took the cold branch. It retired the previous chip and driver state, invoked PCI probe with a null ID argument and matched the table again. The normal firmware resolver loaded the packaged FYG8 assets by name. A test gate separated the firmware callback's completion from the return of resume, so a zero resume result could be checked independently of readiness.

| Guest | Subsequent observations |
| --- | --- |
| All files present, two successive cold callbacks | Three generations loaded 1,687,508 firmware bytes, 16,600 packed NVRAM bytes and 52,292 CLM bytes. Every generation started both common rings at phase 0x80 and epoch 1, observed 38 CLM acknowledgements, and issued one TX phase negotiation. DMA mapping and allocation counts balanced at every retirement. |
| Required firmware removed after first attachment | Resume returned zero. The asynchronous lookup then reported −2. The normal firmware-error branch unbound the driver, cleared its device data and never initialized the second protocol instance. |
| Only external CLM removed after first attachment | Resume returned zero and the second protocol initialized. The firmware callback received zero CLM bytes and the second generation recorded zero CLM acknowledgements. |

The firmware filenames, PCI matching, BAR access, callback scheduling, protocol assembly and resource release ran in the guest. The chip-recognition result, mailbox peer and chip register reset were modeled. The guest invoked the real resume callback directly and did not suspend a physical system. The gate proves that callback success can follow a successful return or that an error can happen after it. It supplies no natural timing distribution. A positive session deliberately unbound through the driver core at the end. The first observer treated the last completed generation as ready after unbind. The final readout also checks live driver data and reports ready zero after retirement.

The fixture, source inputs and serial records are under `followup/cold-pci/`. The verifier and receipt are `followup/verify-cold-pci.py` and `followup/cold-pci-verified.json`. Physical electrical restart, firmware execution and renewed traffic after a board power loss remain open.

## Virtual PCI interrupts across cold re-probe

The software endpoint gained an MSI capability, two mapped BARs and a mailbox status register with write-one-to-clear behavior. The driver used its actual PCI resource setup, enabled bus mastering, registered its ordinary hard and threaded interrupt handlers and enabled the mailbox mask. The modeled producer placed completions in guest rings and signaled the QEMU PCI endpoint. Direct calls from the producer to the receive worker were removed. Three complete protocol attachments processed 156 endpoint notifications. The backend counted 156 MSI signals and status acknowledgements. The guest counted 156 hard-handler entries, threaded handlers and receive dispatches. Each generation completed CLM transfer and TX phase negotiation. The two intervening cold resumes reallocated the guest IRQ.

With notification suppressed, MSI registration still succeeded. The endpoint recorded one request, both guest handler counts remained zero, and the first normal firmware query timed out. The port's preinit returned −5 and sent no CLM. The endpoint's final status-clear count in this control includes IRQ teardown. An earlier fixture left bus mastering disabled and could signal its eventfd without reaching the guest interrupt handler. The corrected fixture used the same resource setup as the driver. These observations establish virtual MSI delivery for this port; the SM8450 interrupt controller, actual endpoint DMA and board IRQ wiring remain unmeasured.

The verifier and receipt are `followup/verify-pci-msi.py` and `followup/pci-msi-verified.json`. The endpoint, driver instrumentation, early comparison and terminal guest logs are retained under `followup/irq-pci/`.

## Which mailbox carried the D3 acknowledgement?

The matched Samsung source uses a control-ring mailbox on shared revisions 6 and later when USE_MAILBOX (bit 25) is clear. The shipped module extracts bit 25 and contains both the control-message sender and the receive routine that loads D2H data at byte 12. The vendor ARM64 headers place H2D type 0x23 data at byte 8 in a 40-byte item and D2H type 0x24 data at byte 12 in a 24-byte item, with the sequence marker at byte 20. The ordinary stock D3-send message is printed after the TCM and control-ring paths converge. Two D2H handlers also contain the same D3 ACK message. Neither retained dumpstate contains the route-specific labels checked here. The handset's exact bit-25 value at those events remains unknown.

An experimental revision-7 SEQNUM guest modeled bit 25 clear. The current port wrote the legacy TCM mailbox and timed out against this peer. A separate prototype placed D3 on the control ring and left the completion worker running until the acknowledgement. The modeled peer supplied a D2H control record through the virtual MSI path. After a valid acknowledgement the real system-PM callbacks paused the worker, performed a hot return, rang host-ready and completed a fresh version query. Two consecutive successful cycles retained the ring sequence. The second request occupied slot 59 with epoch 124 after the first at slot 56 with epoch 121.

With the reply omitted or with only an unrelated status bit set, suspend failed and the model still answered an ordinary version query. A reply containing the D3 bit together with another status bit satisfied the D3 test. A reply deliberately delivered after the two-second timeout changed the prototype acknowledgement flag after suspend had already failed. This last run made one suspend attempt. It leaves the real chip's late power transition and safe handling of a subsequent request unresolved. Setting the legacy-mailbox flag kept the comparator on the TCM route; that test supplied no legacy acknowledgement.

These eight guests and nine suspend calls measure software routing, notification and timing under the specified model. The prototype remains in `followup/pm-route/`. The current uninstrumented port remains `followup/common-submit/`. The verifier and receipt are `followup/verify-pm-route.py` and `followup/pm-route-verified.json`. The next physical discriminators are the negotiated shared flag, the transport carrying D3, and evidence that the chip and link are usable after wake.

Two additional Debian guests invoked the Linux system PM core by writing `freeze` to `/sys/power/state`. In the positive guest Linux suspended devices, the g0q prototype received the ring acknowledgement through MSI, and a test-only wake request in its noirq callback led to normal PCI resume dispatch. The endpoint counted one host-ready write and the subsequent firmware version query succeeded. In the other guest the endpoint withheld the acknowledgement. The sysfs write failed before the noirq wake point. No host-ready write occurred and a subsequent ordinary query succeeded. This gives an end-to-end PM entry and error result for the model. The deliberately generated wake provides no measurement of sleep residency, external wake wiring, or lost-power recovery. Guest stages, raw serial, backend records and the receipt are under `followup/system-pm/`.

## Original Carbon session resumed and WCC supplier ordering

Two further adversarial reviews completed in the original Carbon conversation after quota reset. The corrected join brief described the donor's existing versioned encoder. The reviewer challenged the evidence for a hinted join to an alternate BSSID, for SAE feature advertisement before userspace connects, and for associating a late D3 acknowledgement with a particular request. It initially assumed a 256-byte capability buffer and later retracted that after comparing the exact source. The source uses 768 bytes, binds the firmware vendor in `brcmf_attach` and later runs feature discovery from `brcmf_bus_started`. The reviewer also proposed host-managed WPA2 as an independent test of the ordinary EAPOL and key-install path. A full runtime capability reply and the chip's late power state have not been measured on g0q.

The PCI guest then loaded the actual WCC vendor module. With the supplier available at firmware attachment, the core acquired the registered WCC operations, allocated a 213-code event table with a 27-byte mask, and sent one typed SAE passphrase command on each of two fresh protocol instances. The disposable guest input was never logged. This test called the registered callback and observed the firmware command. It did not perform an SAE handshake. When firmware attachment ran before the vendor module loaded, the kernel's empty modprobe path left attachment at −2; the driver unbound. Loading WCC afterward did not spontaneously rebind during the observed interval. The current RAM stage loads WCC before the QMP PCIe PHY, which matters when that modular PHY gates enumeration. The inverted guest ordering alone cannot establish a handset boot failure.

The reply conversation IDs, output digests and usage records were verified against the original session and both private before/after entries. Provider-reported totals were retained separately from their changes; quota snapshots were unavailable. The verifier and receipt are `followup/verify-carbon-wcc.py` and `followup/carbon-wcc-verified.json`. The paired WCC evidence is under `followup/wcc-binding/`.

## Capability discovery before wiphy publication

Seven ARM64 guests started from an empty feature bitmap. PCI vendor selection bound the real WCC provider, the driver sent its normal `cap`, `mfp` and `sup_wpa` queries over the interrupt-backed ring, and its regular wiphy setup consumed the replies. The model advertised one 5 GHz band. Debian iw read the registered PHY. A modeled SAE token at byte 300 or 760 was visible to the existing port. A capability-length error removed the token-derived SAE bit while the two independent queries could still succeed. Explicit unsupported status for `sup_wpa` suppressed station SAE offload even with an SAE token. Unsupported `mfp` removed AES-CMAC from iw's cipher list while leaving SAE offload advertised. A different firmware error from both integer probes still marked both features present under the existing “anything except unsupported” rule. These are firmware-response models. The observations establish publication behavior and the limits of those flags.

The shipped ARM64 DHD capability routine clears 1,024 bytes and asks its IOVAR helper for 1,023. The matched vendor helper zero-pads the request to the response length. The prior port's 768-byte userspace-facing capability parser sent a 772-byte IOCTL, including the four-byte IOVAR name and terminator. The g0q successor now sends a sized, zero-padded 1,023-byte query and recognizes whole words. Eleven paired cases (22 guests) compared the output in Debian iw. A token at byte 900, a final NUL-terminated token and a newline-delimited token became visible. A longer word ending in `sae` stopped advertising offload. An unterminated final word reaching the full capacity was treated as potentially clipped; a complete word followed by a separator at the same limit was accepted. Separate external-auth and unsupported-supplicant controls retained their distinct results. The shipped call size is physical-firmware artifact evidence. The actual FYG8 runtime capability reply, userspace selection of the connection path and over-air handshake remain open.

The latest uninstrumented overlay and both Debian RAM bundles are under `followup/cap-response/`. The private verifier `followup/verify-cap-response.py` and receipt `followup/cap-response-verified.json` bind the guest records, stock disassembly and rebuilt modules. This successor includes the common-ring and early-identity corrections. The mailbox prototype remains a separate experiment.

## BSSID hints with two APs in one modeled ESS

Six Debian ARM64 connection requests used two separately listed open BSSes with the same SSID and channel. The modeled endpoint decoded the normal brcmfmac join command using offsets from Samsung's ARM64 headers. Its explicit selection rule preferred AP B for a hint or channel-only request and honored an available fixed address. For a hint naming AP A, both the nl80211 connection notification and Debian iw reported AP B. Fixing AP A instead reported A. Channel-only and fixed-B requests reported B. A fixed address absent from the scan returned status 16 and left carrier down. The same absent address supplied as a hint allowed B and carrier up. Every command matched the independent version-1 encoder after substituting the requested test address.

Each successful nl80211 notification carried the two complete request information elements (seven bytes) and two response elements (eight bytes). The observer walked every element and checked the bytes. The failure carried neither list. The second test interface exercised the driver's reassociation length calculation. An initial fixture inherited a missing-response-IE scenario from a different test; the final guests isolated address selection from that setting. These results establish that the driver and cfg80211 can publish the selected BSS independently of the hint. Firmware scoring, physical roaming and protected association remain separate observations. The guest sources and logs are in `followup/alternate-join/`; `followup/verify-alternate-join.py` and `followup/alternate-join-verified.json` bind the inputs and results.

## Host-managed WPA2 with a Debian authenticator

Packaged Debian hostapd and wpa_supplicant negotiated WPA2-PSK with CCMP across two network namespaces in an ARM64 guest. The station ran the normal brcmfmac connect, key and data paths in the current g0q port. The test wiphy selected host-managed authentication. The AP used an emulated nl80211 interface. Its association notification carried the station's 22-byte request IE. Software handled the Ethernet link, and QEMU had no external network device. The AP reached enabled state after the guest applied its packaged KR regulatory data.

Two positive boots selected ordinary Ethernet headers and short headers with LLC, respectively. In each, four EAPOL transfers alternated between the endpoints, wpa_supplicant reported COMPLETED, and hostapd authorized the station. Each station EAPOL transmit completion returned the pending count to zero. Every instrumented key wait completed without a timeout. The short-header indicator was set on the station's EAPOL descriptors in the second boot. This tests Carbon's proposed missing-header-restoration failure on successful completions.

The model observed a 16-byte CCMP pairwise key at index 0, the initial group key at index 1 and the scheduled replacement at index 2. Each key programmed by the station matched hostapd's corresponding key in guest memory. The evidence records the equality result and key metadata. Before and after group rekey, each boot returned four full-MTU IPv4 and four full-MTU IPv6 echo replies per stage across the two namespaces, with requests originating on both sides. A third guest with different endpoint passphrases reported a mismatch at the authenticator while the station was in the four-way exchange. At that observation the AP had withheld authorization and the station had issued no key install.

The model passes Ethernet frames without applying a radio cipher. This establishes host-side negotiation, key programming and traffic under the selected capabilities. Physical CCMP, the capability reply that selects the handshake path on FYG8, and continued service across an actual BSSID change remain open. The sources and per-boot evidence are in `followup/managed-wpa/`. The private verifier and receipt are `followup/verify-managed-wpa.py` and `followup/managed-wpa-verified.json`.

## Key descriptor fields and connected roaming

Samsung's ARM64 headers give a 164-byte key structure. The shipped module's add-key routine passes 164 as the input size at multiple calls to the BSS configuration setter. An independent decoder using the header offsets compared three descriptors from an ordinary guest handshake and group rekey against the station's cfg80211 inputs. The pairwise key used flags 0 and the AP address. The two group keys used flags 2 and a zero peer address. All three carried AES-CCM and preserved the supplied receive sequence. After the two clients exited, a separate guest-only callback used a six-byte sequence with distinct octets and checked the upper and lower fields independently.

The original Carbon session withdrew its assertion that the primary flag belongs on the pairwise key. The matched DHD CCMP routines zero-initialize the descriptors and do not assign that flag. Physical acceptance of the port's group-key flag on FYG8 remains unresolved. The shipped setter size corroborates the layout. The live handset's programmed keys were never collected. The private verification is in `followup/verify-key-descriptor.py` and `followup/key-descriptor-verified.json`.

A separate guest kept its station connected while the modeled firmware signaled an open-network roam between previously scanned BSSes. One netlink listener subscribed before association, checked the interface index, and would fail on a disconnect before the roam. In each direction it received CONNECT for the starting BSS and ROAM for the destination. The initial and reassociation paths removed four and ten fixed request bytes respectively. Both notifications retained every expected request and response information element. Debian iw identified the starting BSS before the trigger and the destination afterward, with carrier up at both checks. The guest repeated this in the reverse direction on a second interface. Protected roaming still needs a new handshake with the destination authenticator and traffic observed at that destination. The private verification is in `followup/verify-connected-roam.py` and `followup/connected-roam-verified.json`.

## Reauthentication at a second protected AP

Two independent Debian hostapd processes served the same WPA2-PSK network on separate guest AP interfaces and in separate network namespaces. The station used brcmfmac and Debian wpa_supplicant. After initial association with A, a firmware-model event selected B. A netlink listener subscribed before connection recorded CONNECT for A and ROAM for B with no intervening disconnect. Both messages carried the 22-byte request RSN information element. A's authenticator withdrew authorization and B's authenticator completed a new four-way exchange. On both software transmit formats the new pairwise key differed from A's, and B's pairwise and group keys matched those installed through the station driver.

At each AP, full-MTU IPv4 and IPv6 echo requests originating in either direction reached that AP's own namespace. A third guest completed association and traffic at A, then encountered a different passphrase at B. B reported the mismatch, withheld authorization and received no successful IPv4 echo. The fixture routes Ethernet to the selected AP and implements the AP's controlled-port state. It cannot establish station-side data suppression during reauthentication or continuity of an existing connection to one gateway. Real RF selection, cipher enforcement and timing remain open. The guests, userspace observer and private verification are under `followup/protected-roam/`, `followup/verify-protected-roam.py` and `followup/protected-roam-verified.json`.

## RC0 supply bindings observed on stock FYG8

Two read-only observations used the exact handset identity and the same stock boot. The unprivileged shell enumerated 115 regulator class links but could read none of their name attributes. Resolving the links themselves associated RC0's `vreg-0p9` consumer with `ldob5` and `vreg-1p8` with `ldob6`. The stock regulator driver had bound the L5, L6, S12 and BOB wrapper devices. In the shipped driver, the probe reads the resource name, looks up its command-database address and returns −19 on a zero result. The observed bindings therefore support a successful lookup at stock probe time. The D0 operation collected no address, rail voltage, mode or load.

In the linked ARM64 research kernel, the OF match for PM8350 selects a table containing L5, L6 and S12. The separate PMIC instance letter b produces the expected RPMh names. Both composed board trees route L5 through BOB on PM8350C and L6 through S12 on PM8350. Both branches reach VPH. Stock and both research trees describe the same reserved command-database region. Both Debian RAM packages carry the matching QMP PHY module alias. The generic slot and fixed-regulator drivers are linked into the kernel. The original Carbon session withdrew its proposed PMIC-variant mismatch and missing slot-driver explanation.

The stock RC0 controller's DT requests 880,000 µV and 80,900 µA on L5, and 1,200,000 µV and 18,200 µA on L6. The shipped PCI driver contains the load call. In both research trees L5 allows 880,000–888,000 µV and L6 specifies 1,200,000 µV. Both request high-power initial mode. The exact QMP driver zero-initializes its bulk entries and supplies only their names. The bulk getter requests an initial load only for positive values. The packaged QMP object imports bulk get, enable and disable, with no direct set-load call. Carbon withdrew its prediction that an explicit QMP load request would fail here. This establishes a difference in requested loads. The phone’s mainline RPMh requests and physical PLL behavior remain unmeasured.

The stock PCI module also contains an active-low reset sequence. Its PERST table entry specifies a raw asserted value of zero, and its release path writes one minus that value. The research DT describes GPIO94 as active-low for the mainline logical GPIO API. These static encodings agree on reset polarity. The checks do not sample the physical pin. The private sources, raw observation brackets, module disassembly and receipts are under `followup/rc0-provider-audit/`.

## QMP rail requests with an emulated RPMh transport

Five ARM64 guests used the research kernel's regulator core, the QMP driver's bulk-get function and the RPMh regulator probe and operations. The fixture copied regulator constraints from the standalone research tree. It substituted resource lookups and a command recorder for the physical transport. On first enable, BOB requested 3,032 mV before L5 requested 880 mV. S12 requested 1,256 mV before L6 requested 1,200 mV. Both LDOs had already requested high-power initial mode at registration. The healthy guest returned successful enable and disable. The voltage and mode readbacks came from driver state.

Omitting L6 from the modeled command database made the provider return −19. The consumer deferred with −517 before enable. Rejecting the L6 enable request instead propagated −5 and unwound the already enabled BOB, L5 and S12 votes. The initial fixture had sampled the consumer before supplier registration finished. The recorded final guests observed the actual provider probe result first.

Two guests also held L6 through a second consumer. With a modeled 18 mA request, L6 changed to idle mode. With 40 mA it stayed in normal mode. In both cases releasing the QMP consumer left L6 and S12 enabled until the independent consumer released its reference. These loads test the driver response around its 30 mA threshold. Neither the other consumer's demand nor the resulting rail voltage was measured on the phone. The next hardware-facing host check is how the QMP driver selects its clocks, resets and PLL-ready condition for this g0q PHY. The guest sources and private verification are in `followup/qmp-rpmh-votes/`, `followup/verify-qmp-rpmh-votes.py` and `followup/qmp-rpmh-votes-verified.json`.

## RC0 PHY programming and the PIPE clock

All 44 pairings of the four stock base trees and eleven overlays yielded the same RC0 PHY sequence and no override property. Its 79 three-word entries match the retained Waipio base source, including their order and zero per-entry delays. On the selected board, stock and mainline use the same PHY window and test bit 6 at offset 0x214 for clear. This is the PCS ready check. Physical PLL lock and completion of the downstream PCIe link have separate evidence requirements.

A RAM-backed ARM64 guest ran the QMP driver's RC-mode power-on path. Its 76 table writes and three control writes covered exactly the 79 stock offsets, each once. With unrelated control bits initially clear, 76 final values agreed and 46 offsets appeared in the same ordinal position. Three table values differed.

| Register | Stock FYG8 | Mainline Gen3 ×1 RC |
| --- | --- | --- |
| TX RES_CODE_LANE_OFFSET_TX | 0x12 | 0x16 |
| TX RES_CODE_LANE_OFFSET_RX | 0x01 | 0x04 |
| RX VGA_CAL_CNTRL2 | 0x0f | 0x07 |

The BSP source already contains the stock values. Their effect on link margin or startup is unknown. In a separate guest, unrelated bits seeded in the three control registers survived mainline's read-modify-write operations. In the normal readiness case the driver sampled once. When the modeled busy bit cleared on the fourth sample, the same power-on call succeeded. Holding bit 6 set through the 10 ms budget returned −110. Failures at reset release, the auxiliary clock and PIPE enable stopped at different points before the first status sample.

Decoding the shipped driver's clock-info array maps stock's two nonzero initial rate requests to the auxiliary clock at 19.2 MHz and the PHY rate-change clock at 100 MHz. The latter is the mainline PHY's assigned 100 MHz clock. The RC host and PHY share GCC clock 54 for PIPE. In a PHY-only guest the PIPE enable callback followed 77 register writes. When the guest first acquired the twelve host clock handles and enabled them, the gate opened before the first write and remained held until the host released it. The real linked SM8450 branch and mux operations, exercised against a RAM-backed clock controller, selected PHY source 0 on enable and parked on reference source 2 on final disable. The compiled SM8450 configuration of the mainline gate uses BRANCH_HALT_SKIP. It performed zero halt-register reads with CLK_OFF held. A comparator using polling read the same status four times across enable and disable. Carbon corrected its earlier halt-poll prediction in the original session. No clock waveform was measured.

Across the two retained kernel log sections, all 13 distinct readiness reports preceded RC0 endpoint reset release and link initialization. Twelve logged one retry. One logged zero. The shipped inner loop increments the count, sleeps for a requested 1,000–1,005 µs and returns directly to the status read. The loop performs no second reset or power-on. The interval does not measure analog lock time. The private verification for these observations and 15 ARM64 guests is in `followup/verify-qmp-pcs.py` and `followup/qmp-pcs-verified.json`.

## What a successful host scan establishes

Nine additional ARM64 guests exercised the Qualcomm link callbacks, the linked DesignWare link waiter and the host's wait-to-scan decision. The PCI core used a real host bridge whose modeled configuration reads returned no devices. Detect.Quiet and Detect.Active returned −19 from the waiter. Polling.Active and Polling.Compliance returned −5. In all four cases the host continued to scan and registered an empty root. Polling.Configuration and L0 with the Data Link Layer Link Active bit held clear returned −110 and stopped before the scan. A delayed active-bit transition yielded a Gen2 ×1 report and an empty root.

With the modeled controller configuration window filled with ones, the capability lookup returned zero, the driver's link predicate returned true, and the waiter printed Gen15 ×63. The root scan still found zero functions. This guest result gives a concrete reason to record the actual root and endpoint configuration headers independently of the kernel link message. The stock handset has separate positive enumeration evidence. An initial fixture used an unallocated PCI domain number and warned on teardown. The final nine guests let the PCI core manage the domain and completed without that warning. The private verification is in `followup/verify-rc0-link-wait.py` and `followup/rc0-link-wait-verified.json`.

## Exact root and endpoint headers in the enumeration observer

The earlier observer accepted a root configuration header if its decoded words agreed with the root's cached sysfs ID. It did not check that ID against the expected root. In a SysV guest the old two-word decoder also accepted a three-byte root header because BusyBox padded the final word with a zero high byte. The corrected observer requires exactly four bytes and decodes PCI little-endian IDs explicitly. For the g0q target it checks root 17cb:0110 and endpoint 14e4:4441 against their respective live headers. Cached enumeration remains visible when a live read is short, unavailable or different.

The corrected guest refused the short header, an unexpected root ID and an all-ones endpoint header. Restoring the original configuration files restored a match. Guest syscall traces on the real virtual PCI sysfs files showed one four-byte read per header with the packed BusyBox executable. Another guest took the ordinary file-logging branch under SysV init, loaded QMP and wrote all three samples and the end record to the RAM filesystem. Both concerns identified by Carbon about read length and log startup were resolved in the original review session. These boots qualify the host-only experiment. Live g0q header reads and retrieval of a resulting mainline log still need a handset observation. The successor archive is `followup/enum-root-id/enumeration/ram.gz` and its verification is in `followup/rc0-enum-id-verified.json`.

## First downstream configuration read

Both device trees place the RC0 configuration aperture at the same address with a 1 MiB resource. The shipped stock accessor selects a 4 KiB slice when programming a new BDF. On the research floor, the aperture does not meet the generic ECAM alignment or bus-coverage requirements. The DesignWare child accessor programs outbound translation region zero with the full 1 MiB aperture. This is the host-side window for configuration transactions. The endpoint's BARs and the IOMMU requester map have separate purposes.

Twelve ARM64 guests invoked the kernel's normal PCI bus read accessor against the g0q aperture and modeled translation registers. Bus 1 selected CFG0 and bus 2 selected CFG1. The peer returned the Broadcom identity only for the expected bus, slot and function after the translation enable acknowledged. Changing the function discarded the previous successful ID. A delayed acknowledgement succeeded on the third poll. A missing acknowledgement returned a PCI device-not-found status and all-ones data. A link-down result, absent outbound window or misaligned input stopped before any translation write. An absent modeled function could instead return all ones with a successful bus-read status.

When the model used the same window for configuration and I/O, the driver restored I/O translation after reading the endpoint. Failure to acknowledge the restore changed the public accessor result to a PCI set-failed status and all ones, even though the peer had accepted the preceding configuration transaction. The simulated window counts, alignment, controller revision and acknowledgement latency do not establish those values on the handset. The private verification is in `followup/verify-rc0-config-window.py` and `followup/rc0-config-window-verified.json`.

## Stock BAR assignments expose a firmware-startup incompatibility

Both retained FYG8 boot sections record the same endpoint assignments. PCI BAR0 is a 64 KiB register aperture. PCI BAR2, called BAR1 in the DHD TCM code, is a 4 MiB aperture. The stock kernel assigned both endpoint resources despite a separate bridge I/O assignment warning. DHD reported 2,752,512 bytes of chip RAM beginning at 2 MiB. Stock power-transition snapshots also show the TCM window selector at 4 MiB. These observations establish upper-window use. They do not directly trace every switch during firmware loading.

The current uninstrumented research driver maps PCI BAR2 at its reported length and adds chip addresses directly to that mapping. The retail firmware image fits within the initial window, and its header does not override the detected RAM size. The upper 640 KiB of chip RAM extends past the end of the linear mapping. Normal NVRAM staging and the final RAM word used for firmware handoff require that upper portion. The stock DHD implementation divides the backplane address into a window selection and an offset and serializes the normal access. The earlier virtual IRQ/attachment tests did not run this firmware handoff on stock geometry.

The existing `cap-response` artifacts remain host-only references. Validating endpoint enumeration would still leave this separate startup incompatibility. An H0 successor needs a bounded window-relative access path for normal firmware, shared state and ring users, including transfer splits and synchronization across selector changes. It also needs a defined outcome when reprogramming fails or prior selector state is lost. The stock evidence, source checks and artifact-identity verification are in `followup/rc0-bars/verified.json`.

### Live stock resource sizes and a host reference for window switching

Two bounded, unprivileged D0 reads on the same FYG8 boot confirmed that the Broadcom endpoint was bound to the stock `pcieh` driver. The aggregate PCI resource table was unreadable to the shell. The inode lengths of `resource0` and `resource2` were 65,536 and 4,194,304 bytes. The stock kernel derives these file sizes from the PCI resources. The D0 reads used metadata only and never opened either MMIO region. The stock assignment evidence comes from the separate kernel log entries for the two BARs.

A memory-backed ARM64 harness ran the Samsung window-selection and transfer functions with both supported transfer widths. In each run the complete 1,687,508-byte firmware image, the 16,600-byte NVRAM payload including its trailer, the reset vector and the modeled shared word matched the expected bytes. A 32-byte transfer crossed the window boundary correctly. Two threads in opposite banks completed 8,000 write/read pairs in total. After a simulated loss of the hardware selector, the harness detected a stale cached selection. Explicitly invalidating it restored correct access. These tests executed transfer code only.

Disassembly of the shipped module identifies the TCM selector as PCI_BAR1_WIN and shows the lock around selection and access. Carbon corrected its earlier BAR0 register identification in the same review session. The current port has 14 direct TCM base-address additions in 11 functions, plus indirect ring-index callbacks. The open integration work includes firmware and ring users, reset and resume paths, selector errors and lock-context checks. The host reference does not measure PCI transaction ordering on the handset. The replay receipt and source inventory are in `followup/rc0-bars/reference-verified.json` and `followup/rc0-bars/access-sites.json`.

## Windowed access in the cumulative port

The [driver change](../../workspace/public/src/mainline/s22plus_wifi_h0/g0q-tcm-window.patch) applies to the previous `cap-response` source. It selects the bank through the endpoint PCI configuration register, transfers within the mapped aperture and holds one device lock across both operations. Each hold covers at most 1 KiB. It reads the selector on every transaction, including after writes. The port preserves scalar access widths. Failure to stage the reset vector now reaches the chip activation caller before it releases the CPU. The uninstrumented cumulative overlay replayed against the retained donor source and rebuilt both modules. Two Debian bundles booted with the new modules and zero wiphys.

Four ARM64 guests ran the cumulative firmware downloader against a userspace PCI endpoint. Linux enumerated a 64 KiB BAR0 and a 4 MiB BAR2. The endpoint compared all 1,687,508 firmware bytes, the **mainline-framed** 16,600-byte NVRAM, and the reset vector at modeled CPU release. Both ordinary and seed-enabled cases matched. The latter also placed a 256-byte seed and its footer before NVRAM. The peer then supplied a shared pointer. A 35-byte transfer crossed the bank boundary, two kernel threads read back their own indices on opposite banks, and an idle selector change was detected on the next access. When the upper bank or the subsequent return to the vector bank failed to select, the guest returned −5 without releasing the modeled CPU.

Three further guests exercised the cumulative module's actual shared-header parser, common rings, scratch buffer and host-ready path. The model placed the ring information across the aperture boundary. In the two positive runs the endpoint observed five populated DMA ring descriptors, the scratch address and length, host capabilities and the expected doorbell. Both chip-resident indices and two-byte host DMA indices worked. With the lower bank unavailable while reading ring information, the module returned −5 and the endpoint observed zero host-ready writes. These guests replaced physical chip discovery and the firmware reply. The later control exchange, real CPU execution, real suspend/resume and link ordering remain unmeasured. The model supplies no lockdep result.

Carbon's same-session review highlighted activation error propagation and the cost of uncached config reads. It also asserted that a configuration read could never drain a posted PCI memory write on this controller. Linux documents same-device readback, including configuration-space reads. A target-specific exception remains unverified. The request for a specific source hit the provider's quota. Both calls have private accounting. The receipt for the seven endpoint guests and both Debian boots is `followup/tcm-window/verified.json`. [Linux device I/O guidance](https://docs.kernel.org/driver-api/device-io.html#accessing-the-device)

## Stock NVRAM framing through the windowed driver

The earlier windowed driver correctly copied the upstream NVRAM representation, which is four bytes shorter than the stock retail frame. The [board-specific parser change](../../workspace/public/src/mainline/s22plus_wifi_h0/g0q-nvram-framing.patch) applies after the window patch. For g0q, it aligns the entries first, adds a zero word, then writes the length token. A separate ARM64 program compiled the Samsung parser and its normal variables writer. The writer staged and read back both the data and the token. The shipped module's disassembly and four resolved transfer calls corroborate its length encoding and write/read sequence.

| Board file | Complete reference bytes including token | Length token | Evidence |
| --- | ---: | --- | --- |
| Retail FYG8 | 16,604 | `0xefc91036` | Samsung producer, complete QEMU endpoint byte comparison, token in both stock boots |
| ES10 | 16,424 | `0xeff61009` | Samsung producer and complete QEMU endpoint byte comparison |

Eight ARM64 PCI guests started with board text files and called the port's normal PCI firmware-request builder and asynchronous firmware loader. The emulator compared endpoint memory to the complete bytes from the independently compiled reference. The retail and ES10 files passed, as did four short synthetic inputs covering each entry-length remainder modulo four. With another board identity, the same driver retained the upstream retail representation of 16,600 bytes. The prior g0q driver also delivered 16,600 bytes. The comparison endpoint deliberately withheld its reply on that mismatch, and the earlier driver's firmware wait expired. Whether real firmware accepts that earlier representation remains unknown.

The cumulative source replay rebuilt both modules. An updated SysV diagnostic bundle independently reported 16,604 retail bytes and `0xefc91036` through the firmware loader compiled into the successor. Each positive endpoint case reached ring setup and host-ready after the model supplied its shared pointer. The next missing integration result on this endpoint is the ordinary firmware control reply and subsequent CLM acceptance on the same windowed path. The uninstrumented overlay, both Debian bundles and the replay receipt are under `followup/nvram-framing/`. Carbon's quota-limited follow-up remains pending in the original conversation.

## First control exchange and CLM on the windowed endpoint

Seven ARM64 guests joined the retail firmware and board-data download to the actual brcmfmac control path. The isolated QEMU PCI endpoint read the common-ring DMA descriptors written by the cumulative driver. It consumed the control submission entries, read the request buffers, used posted response buffers, wrote acknowledgement and completion entries and signaled MSI. The kernel's registered interrupt handlers and SEQNUM worker consumed those responses. The firmware peer and chip discovery were modeled. The fixture called the normal protocol attachment and preinitialization routines with an allocated, unregistered wiphy.

With chip-resident indices, two-byte host DMA indices, and four-byte host DMA indices, the first request read the station address. A revision query followed and the guest received the modeled Broadcom vendor and device identifiers. Each run submitted 51 commands, consumed 118 control entries across a ring wrap, and handled 51 MSI deliveries. Each submitted all 52,292 CLM bytes in 38 commands. The length-prefixed wire digest, including padding, matched the independently compiled Samsung encoder. Both country reads and the CLM version were separately visible in the guest.

With the ninth CLM command rejected, the driver stopped after eight successful acknowledgements and returned −5. The first nine wire records still matched the reference. Suppressing MSI left the endpoint's first reply queued while the driver timed out before the revision query. Omitting the external CLM gave a successful preinit with zero uploaded bytes. Another peer acknowledged every chunk but kept the country uninitialized, and the guest reported this difference even though preinit succeeded. These are software transport results. Physical firmware behavior, regulatory acceptance, association and radio traffic remain open. The raw guest records, peer counters and verifier are in `followup/window-control/verified.json`.

## Cold reprobe on the windowed endpoint

A driver-core unbind/rebind and a separate invocation of the real cold-resume branch both started a second firmware generation on the same virtual PCI function. The test peer discarded its ring state and left the upper bank selected. The first data write in the new generation reached chip address 2 MiB in the lower bank. Each generation matched the firmware, board data and 38 CLM commands and answered a fresh version query. The peer used chip-resident indices in generation one and host DMA indices in generation two. The fixture modeled chip discovery, hardware teardown and the firmware response. It called the firmware loader with a completion bound to each test session. It waited for the result during reprobe. The production asynchronous callback can finish later.

With the firmware file absent during the cold return, generation two returned −2 and the endpoint counted zero data writes, CPU releases, commands and interrupts. Restoring the file and binding again produced a healthy third modeled generation with matching CLM bytes. The generic PM entry points previously assumed driver data existed. The [PCI teardown and PM change](../../workspace/public/src/mainline/s22plus_wifi_h0/g0q-pcie-pm-lifetime.patch) clears the published pointer before freeing the bus on probe failure, retains the bus until resource teardown ends on removal, and returns −19 from either PM callback when no bus is present. Both corrected callbacks returned −19 in the missing-file guest, with no new peer effect. The full uninstrumented overlay replayed and both Debian bundles booted. Results are in `followup/window-pm-state/verified.json`. An earlier fixture placed the sysfs attribute in the underlying driver groups; the PCI core replaced those groups during registration. The final guests registered the attribute through the PCI driver.

## Hot sleep and receive-buffer replenishment

Eleven further ARM64 guests used the windowed endpoint to investigate revision-7 SEQNUM system-PM callbacks. With the modeled legacy-mailbox flag clear, the cumulative driver used the legacy TCM route and timed out. The earlier control-ring prototype completed two ordinary sleep/wake cycles, selected the upper bank again after the model lost the selector, and answered fresh version queries. A concurrent version request exposed another behavior: when its reply arrived beside the sleep acknowledgement, the driver posted a replacement IOCTL response buffer after D3 inform and before host-ready. Samsung's ring writer records D3 inform under its bus power lock, and its ordinary doorbell routine checks that state.

A host-only candidate returned −16 before submitting D3 while an ordinary command held the protocol mutex. The command completed. The next idle suspend and resume succeeded. In another guest the acknowledgement arrived after the two-second wait. The worker consumed the late message, the bus stayed down, and the endpoint observed only one D3 request across two suspend calls. A fresh binding restored the version query. This behavior is specific to the tested candidate.

The firmware model also returned one previously posted event buffer per sleep request. Serializing IOCTLs still allowed two event-buffer reposts between D3 and wake. Deferring control-buffer replenishment moved both posts after host-ready and restored the pool to eight. A separate paired trial delivered 40 Ethernet frames in each of two cycles. The control-only change still posted 64 new RX buffers after D3. The candidate that also paused RX replenishment registered zero such posts and restored all 100 slots on wake. In both runs an isolated Linux packet socket received all 80 frames and verified each of the 7,680 application bytes. The comparison measured receive-buffer traffic separately from application delivery.

The fixture used a registered Ethernet test netdevice, a modeled PCI peer and direct system-PM callback calls. It did not measure radio reception, sleep residency, physical wake wiring or station TX flow-ring behavior during suspend. The hot-PM changes remain experimental. The packaged uninstrumented port is still `window-pm-state`. The comparison receipt is `followup/window-hot-rx/verified.json`. Carbon's follow-up for this work is pending in its original session.

## Station TX through the windowed PCI rings

An ARM64 application sent Ethernet frames through the driver's normal netdevice transmit callback and the PCI message-buffer worker. The peer read the flow-create request, the DMA TX descriptors and the payloads and issued TX completions. The kernel consumed them via MSI. Four guests tested the previous RX-oriented sleep candidate, and seven tested a TX-aware candidate. Both negotiated phase formats crossed the 512-slot ring boundary in separate 544-frame runs with all payload bytes checked. The short-form header/LLC capability was set by the fixture in its selected cases. This series did not perform radio association.

When the endpoint held the flow-create response until D3, 16 application frames remained queued while the ring's outstanding-DMA counter was zero. In this run all 16 were posted between D3 and wake. Holding 16 TX completions instead left 16 mapped packets at sleep entry. A private candidate counted each accepted packet through synchronous failure, queued drop, DMA completion or retirement. In both busy cases the first suspend returned −16 without issuing D3. After the peer released the response, all 16 packets completed and the next idle sleep/wake succeeded. Sending during an already accepted sleep left the peer at zero data posts until wake, after which all 16 frames arrived. A rejected first flow creation retired its packet; a fresh flow then sent successfully.

The cumulative driver now enqueues the [first station packet](../../workspace/public/src/mainline/s22plus_wifi_h0/g0q-first-flow-packet.patch) before scheduling the flow-create worker. This closes the source ordering gap between work publication and the first queue insertion. The modeled baseline observation concerned sleep with a delayed flow response; it does not establish that a handset previously lost its first packet. The uninstrumented overlay replayed on the donor tree, rebuilt both modules and booted in both Debian bundles.

A successful TX completion here proves buffer return. Samsung's matched source negotiates extended D11 TX status through the secondary shared flags before applying the returned status to packet fate. The shipped function returns success when this mode is disabled, or when its supplied status is zero. Neither the negotiated handset flag nor an over-air acknowledgement was measured. Guest logs, the shipped-function disassembly, the source replay and the uninstrumented bundles are under `followup/window-tx-owner/`. The TX-aware sleep candidate remains separate from those bundles.

## Managed station and IPv4 over the windowed PCI endpoint

Six ARM64 boots exercised the normal PCI probe, asynchronous firmware loader and setup, WCC provider, cfg80211 registration and driver-core unbind. The private fixture modeled the BCM4389 rev3 core inventory, RAM geometry and CPU release and skipped the physical reset on removal. Its probe requires the dummy machine and modeled PCI subsystem. The other 80 source and build-description files matched the cumulative port. The driver selected the board from the guest tree, took the retail image and NVRAM, and sent 38 CLM chunks. Their bytes matched the Samsung encoder in all six runs. The peer supplied the firmware replies, advertised a synthetic 5 GHz band and returned unsupported status to queries it did not implement. QEMU had no external NIC.

Debian iw found a managed wlan0 and channels 36 and 149. Its passive scan at 5180 MHz completed through nl80211 and populated the kernel scan cache. The open association reached the driver's join command over PCI. On acceptance the listener matched all four request IE bytes and five response IE bytes and carrier rose. Refusal returned status 16 with carrier down. A third peer accepted but omitted the IEs. The listener then saw zero IE bytes even though carrier rose. When the stage ended, unbinding removed both wlan0 and phy0 and both driver modules unloaded.

Two of these boots continued from association to an ordinary IPv4 UDP socket. One used chip-resident indices and ordinary Ethernet headers. The other negotiated four-byte host DMA indices and short-form headers with LLC. In each boot the station and peer completed one ARP exchange and 64 UDP request/reply pairs across the PCI rings. The application sent four payload lengths from 16 to 1,200 bytes. The peer checked the request bytes and the socket checked every byte of the separately computed reply, 29,216 bytes in each direction. The guest netdevice counted 65 packets each way, matching the endpoint's DMA counts. Receipts and exact inputs are in `followup/window-network/verified.json`.

Four further boots kept the same successful scan and association. One repeated the 64 round trips. In the other three, the peer changed the fourth reply. A valid-checksum reply with one wrong byte reached the socket and failed content comparison. Suppressing the reply timed out, with four Ethernet frames received. Giving the reply an incorrect UDP checksum also timed out, with five frames received and one kernel UDP checksum error. These controls distinguish carrier, frame reception and application delivery. The results are in `followup/window-network-controls/verified.json`. Protected association over this PCI endpoint, real firmware execution, RF and physical power management remain open.

A fresh unprivileged D0 took two stock S22+ samples 5.28 seconds apart with matching target and boot brackets. The selected shell could not read wlan0 carrier, operstate or the eight requested traffic counters. Neither sample provides a current packet count. In the two archived stock reports, the wlan0 network-device and link tables agreed within each report. One recorded two TX packets (176 bytes), the other three (266 bytes). Both recorded zero RX packets. These snapshots contain no per-packet acknowledgement or application exchange. The raw identity brackets and parsed archive records are under `followup/window-network/`.

## WPA2 over PCI and firmware supplicant selection

On November 30, Debian hostapd and wpa_supplicant completed a host-managed WPA2-PSK association on the windowed PCI path. The station used the normal probe, WCC, cfg80211 and PCI message-buffer paths from the managed-station experiment. Hostapd owned a separate software AP in a different guest network namespace. A test-only PCI BAR carried events and Ethernet frames between that AP and the modeled radio. Each run used a fresh disposable secret. The AP received the station's 22-byte RSN information element. In both the ordinary-header and short-header configurations the peer counted two EAPOL frames each way before group rekeying. Both processes reported authorization or completion, selected CCMP, and installed matching pairwise and group keys. With different secrets the AP signaled a mismatch, the station was still in four-way handshake, and no station key had been installed when sampled. The AP-side authorization gate was modeled. The guest did not implement on-air CCMP encryption or measure RF frames.

In two longer runs, each side of the link had a Linux UDP socket in its own namespace. In each configuration both applications checked 64 variable-length request/reply pairs before and 64 after group rekeying. The replacement group key matched at both ends. The first attempts reached the second key but failed to deliver the first post-rekey request. The corrected stage waited for the second server's successful bind. A deliberate closed-port control then observed one ICMP port-unreachable reply and a socket receive error before the freshly bound server completed all 64 exchanges. The original failing runs did not measure the ICMP type. Their records are under `followup/window-psk-lifecycle/`.

Firmware capability discovery determines which component the Debian station asks to perform the handshake. When the endpoint advertised firmware PSK handling, the station enabled the firmware supplicant and submitted a 32-byte PMK. The station emitted zero EAPOL replies to the real AP during the observation. This endpoint did not implement a firmware authenticator exchange. The two Debian configuration values tested for `key_mgmt_offload` produced the same selection here. Masking the driver's firmware-supplicant feature selected the host-managed route and that guest passed the handshake, rekey and UDP tests.

The previous port also advertised this capability on a malformed three-byte response, a BADARG reply, and a missing response. With BADARG on both the query and enable, Debian repeatedly tried to enable firmware authentication and never issued the join. The matched Samsung source separately identifies NOTREADY (−25) as a possible indication that a modular firmware supplicant exists. The [g0q probe change](../../workspace/public/src/mainline/s22plus_wifi_h0/g0q-fwsup-query.patch) preserves that case. It sends the original 12-byte request through the existing sized IOCTL path, which distinguishes transport completion, firmware status and returned length.

| Modeled probe and later firmware behavior | Observed station behavior on the corrected port |
| --- | --- |
| Successful reply containing a four-byte integer, including value zero | Advertised firmware PSK handling, enabled it and sent the PMK |
| NOTREADY during probing, enable succeeds later | Advertised firmware PSK handling, enabled it and sent the PMK |
| Unsupported, BADARG, empty success, three-byte success, or missing response | Published no firmware PSK feature. Host-managed WPA2, rekey and both application exchanges passed in each respective guest |
| Four-byte success, subsequent enable returns BADARG | Advertised firmware PSK handling. Enable failed and the peer observed no join in the bounded run |

The initial host-only candidate treated every firmware error as absence. The final candidate retains the documented NOTREADY case. The shipped ARM64 DHD module contains ordinary and vendor PMK setters that construct command 268 and call the local IOCTL entry. Neither of the two stock Android archive texts contained the selected explicit firmware-supplicant, EAPOL-direction or handshake-completion markers. The stock handset's observed 5 GHz PSK association still does not identify which component completed its handshake. A failure to enable after a successful probe remains a distinct open case for the port.

The receipt `followup/window-fwsup-typed/verified.json` covers 26 PCI guest runs, the matched sources and shipped module disassembly. The cumulative overlay replayed against the retained donor and reproduced both uninstrumented modules' executable and read-only data sections. The two packaged Debian RAM images also booted; neither contains the software AP module. The original Carbon session has not yet reviewed these results.

## Radio enable and reset before enumeration

On November 30, eight ARM64 guests exercised the donor Qualcomm host's port parsers, PERST helpers, PHY operations and host init/deinit control flow. The guest used the kernel's PCI slot power-control and fixed-regulator drivers, an emulated PL061 GPIO bank, and a test PHY. The fixture supplied host initialization, post-init and SID callbacks and omitted DBI programming. In the tree layout used for g0q, the PHY is referenced on the root controller. The per-port PHY lookup returned −19 in the corresponding guest and the driver's legacy path bound the root PHY and active-low reset line.

On three successful first starts, the guest recorded 305.1–308.3 ms between requesting WLAN enable high and releasing reset. The fixed regulator has a 200 ms startup delay, and the host waits another 100 ms before reset release. Supplying the active-low reset without the enable supply still returned success, with zero enable calls. Supplying the enable without the reset descriptor also returned success, with zero reset calls. PHY startup failure stopped before enable. Post-init failure enabled the gate and then turned it off without releasing reset. SID failure briefly released reset before reasserting it and turning the gate off. A modeled cold suspend lowered enable and raised it on resume. With the power-retention flag selected, reset still cycled but enable stayed high. The fixture selected the retention flag directly.

The shipped FYG8 DHD routine requests WL_REG_ON with a zero flags argument, calls raw direction-output with value one, reads the line, conditionally reads it again for the log, and then sleeps for 200 ms. The matched Samsung source names the first request `GPIOF_OUT_INIT_LOW`. Each archived stock boot logs the successful request before logging a high value. From that high log to the first RC0 reset-release log the intervals were 207.617 and 211.331 ms. These timestamps start after GPIO initialization. The bootloader's prior state and the electrical pulse width cannot be recovered from that pair of messages.

Six further guests loaded the real fixed-regulator provider over an observable GPIO bank initially high or low. With the current DT properties, registering the provider requested low even when the bank started high. The slot consumer's subsequent enable raised the bank; releasing the consumer lowered it. Adding boot-on kept an initially high bank high during registration and still allowed consumer shutdown. Adding only always-on briefly requested low, raised the bank during registration and kept it high after consumer shutdown. Combining both properties kept it high throughout the high-start case. These were comparison trees. The tracked board overlay retains its original properties.

The [passive GPIO observer](../../workspace/public/src/mainline/s22plus_wifi_h0/rc0_gpio_observer/gpio_witness.c) resolves the selected g0q paths and both GPIO specifiers, including provider, offsets and polarity. It records only output requests for enable and PERST from the kernel GPIO tracepoint. The enumeration RAM stage loads it before QMP and includes its bounded records beside the existing PCI-header samples. Three successive reads returned the same retained sequence. A saturated buffer retained the first 32 records and set its overflow bit. The exact packaged module rejected the wrong board, wrong reset polarity, missing supply reference and absent controller in separate guests. A file-backed SysV boot retained all eight expected requests in the RAM log. A GPIO provider deliberately returning −5 still produced a recorded high request while its bank stayed low. The observer therefore measures software requests; actual GPIO voltage, PHY lock and live PCI function headers each require separate observations. Events before the observer arms and retrieval of the RAM log after a failed handset boot remain open.

The verification receipt is `followup/rc0-gpio-observe/verified.json`. It includes the eight host-sequencing guests, six provider-handoff guests, and eleven observer guests. The rebuilt module matches the one in `followup/rc0-gpio-observe/enumeration/ram.gz` byte for byte. That RAM archive adds only the passive module and changes only the observer stage from the earlier enumeration archive. No handset image or device run was produced in this round.

## Root-port power retention and stock wake evidence

Eight more ARM64 guests ran the linked DesignWare system-suspend function and the PCI core's bus walk. A real guest PCI bus scanned a model function with a configurable PM capability. The test used PCI core calls to set D0 or D3hot, enable the function or bind a driver, and select wake policy. The model supplied link state, PM turn-off and link-stop callbacks. The suspend function called the Qualcomm deinit sequence from the preceding study. Its GPIO and PHY observations distinguish three results even though every suspend call returned zero.

| Guest at suspend entry | WLAN enable after callback | PERST and PHY |
| --- | --- | --- |
| Unbound, disabled function in D0 with active link | Low | Reset asserted, PHY off |
| Enabled D0 function, or bound but disabled D0 function, with active link | High | Reset released, PHY on |
| Enabled D3hot function with wake disabled and active link | Low | Reset asserted, PHY off |
| Enabled D3hot function with wake enabled, D3cold PME supported and active link | High | Reset asserted, PHY off |
| Same wake request with D3cold PME absent and active link | High | Reset released, PHY on |
| Same wake request with D3cold PME supported but link reported down | Low | Reset asserted, PHY off |

For the link-down case, a separate bus walk found the wake-enabled function eligible for power retention. The real suspend entry took the earlier link-down branch, sent zero PM turn-off requests and powered the slot down. In a different guest the host sent the request but the model kept LTSSM in L0. The L2-entry wait logged a timeout and the host still asserted reset and removed slot power. These observations concern the root-port callback. They do not measure a full system sleep transaction or wake delivery.

The two stock PCI enumeration archives show PME support from D0, D3hot and D3cold at RC0's root port. The endpoint additionally advertised D1 and D2. Both stock kernel sections independently log a successful WLAN_HOST_WAKE GPIO request followed by the DHD out-of-band IRQ registration message with flags 4. Those facts leave open which signal actually woke a handset. A fresh, unprivileged D0 sampled the exact stock S22+ on one boot; its shell could not read the four selected PM attributes on either PCI function, including runtime status and wake policy. No other target received a command. The original guest logs, PCI and OOB archive parsers, and D0 receipt are in `followup/rc0-pm-policy/verified.json`.

## Retrieving the enumeration report over USB NCM

On November 30, the host recovered the PCI/GPIO report from an ARM64 Debian SysV guest over an emulated USB NCM link. The kernel ran its configfs NCM gadget, a test-only dummy USB controller and the host cdc_ncm driver. The two ends had separate network namespaces. The external OpenSSH client entered the guest-side collector through a local virtual serial channel; the collector's connection to sshd crossed NCM. No outside network was connected. The packaged OpenSSH executables and libraries match the ML028 dependency list. The experiment used new H0 keys. ML028's historical command, response format and device authority are separate.

The [producer](../../workspace/public/src/mainline/s22plus_wifi_h0/rc0_report/produce) records the boot ID and the three observations in a private temporary file in the RAM filesystem. It appends a digest covering the body through END and publishes the completed file by rename. The [fixed command](../../workspace/public/src/mainline/s22plus_wifi_h0/rc0_report/read-report) checks UID/GID 1000, zero effective capabilities and the current boot ID before streaming the same open file. The [host capture checker](../../workspace/public/src/mainline/s22plus_wifi_h0/enumeration_report.py) checks SSH status, the digest, sample ordinals, per-sample target observations, and consistent GPIO/QMP framing. A caller can supply an independently known boot ID. A complete report may contain a failed GPIO observer or an absent PCI function.

One guest supplied a virtual root port and endpoint whose live configuration headers matched the fixture identities on all three samples. An empty port produced a complete report with the endpoint unobserved. A separate modeled GPIO bank gave four, eight and twelve output requests at the three sample points. The host's received file matched the original file hash in each case. Wrong user keys, a mismatched pinned host key, another SSH command, a still-open file, a killed producer and a sealed file from a different guest boot all failed without returning report bytes. Removing the END line or changing body text after publication still gave SSH exit zero but failed host verification.

Three two-session guests tested retrieval on one boot. A completed transfer followed by a USB disconnect/reconnect returned the identical file twice. When the first reader arrived early, it exited 75 and then retrieved the completed report on the second connection. When USB was disconnected after the server sent its first line, the host saved only the 42-byte BOOT line and SSH exited 255. After NCM re-enumerated and the collector reconfigured its host interface, a fresh SSH connection recovered the original sealed file without repeating the observations. The gadget retained its address in this model. The client used bounded SSH keepalives in the in-flight disconnect/reconnect test.

The output file was already present before network setup in three SysV boots. Starting sshd immediately on the dedicated address failed at bind and its once-only init entry stayed down even when the address arrived later. The [service entry](../../workspace/public/src/mainline/s22plus_wifi_h0/rc0_report/serve-report) waits for the configured IPv4 address on usb0. It served the existing file when that address appeared. A third guest assigned the address to another interface name first. The service waited until the actual NCM interface was named usb0 and then served the file.

The verifier and its 18 ARM64 guest records are under `followup/rc0-ncm-sysv/verified.json`. The fixture-free H0 image is `followup/rc0-ncm-sysv/service/ram.gz`. It contains the report programs, passive GPIO observer, QMP module, SSH service and its H0 public-key configuration. It expects an already provisioned NCM link and dedicated address. The dummy controller, collector relay and GPIO stimulus belong to the test archives. A first harness fetched the same positive result for two intended cases because the floor kernel forces its command line. The final harness supplied the case as an initramfs file and checked the observed branch. Handset gadget provisioning, Type-C routing, timing against physical recovery, and evidence survival after the RAM root is lost remain unverified for this Wi-Fi package.

## Combined loader-to-kernel handoff

A private H0 build embedded the Wi-Fi donor Image, the tracked RC0 overlay applied to the transport board tree, and the fixture-free report-service RAM archive into one uniLoader binary. It used the retained patched loader source and configuration from the S22+ mainline floor. The linked bytes matched all three inputs. The four destination extents were disjoint, in the board memory banks, and clear of the retained fixed reservations. The carrier was 53,007,520 bytes. As a size check, the retained boot-v4 layout with its existing outer ramdisk and metadata would still leave 46,208,896 bytes of padding. The calculation reproduced the previous packaged carrier's metadata offset before substituting the new size. No outer boot image was built.

Two ARM64 instruction-emulator runs executed the combined loader from its staging address and from an overlapping source that required relocation. Both stopped at the first kernel instruction, with the DTB in x0 and x1–x3 zero. At handoff the complete kernel and all 8,846,421 initramfs bytes matched their source artifacts. The board tree retained its properties apart from the two chosen initrd bounds, whose difference matched the archive length. Invalidating the input FDT header in a separate run left the kernel destination untouched and stopped at the loader's FDT error branch. Three QEMU runs checked the entry guard at actual EL1, EL2 and EL3: EL1 and EL2 reached the loader's staged entry, and EL3 reached the rejection branch. These entry runs did not change register state to satisfy the guard.

These experiments now bind the report-service archive to the memory actually passed to Linux by this loader. The earlier full Debian service and NCM tests ran in separate guests. Executing this Image past kernel entry on the real board, provisioning the handset gadget, observing a physical RC0 endpoint and collecting its report remain open. Input hashes, rewritten trees, executable checks, QEMU results and the envelope calculation are under `followup/rc0-report-handoff/`.

## Shared power for the USB and PCIe PHYs

The stock USB2 PHY and RC0 reference the same PM8350 L5 regulator child in the selected FYG8 device tree. The composed mainline board also gives both PHYs the same L5 phandle: USB calls it vdda-pll and the PCIe QMP PHY calls it vdda-phy. The USB PHY's other inputs are PM8350 L2 and PM8350C L1. The PCIe PHY's other input is PM8350 L6 with S12 as its parent. L5 and both USB-only regulators ultimately reference BOB in the composed tree.

An unprivileged D0 first confirmed the RC0 consumer links but could not resolve the USB PHY's OF link. Both retained stock archives independently named the PHY platform device. A subsequent fixed lookup found its vdd, vdda33 and vdda18 consumer links under ldob5, ldob2 and ldoc1 respectively. In the same sample RC0's vreg-0p9 and vreg-1p8 linked to ldob5 and ldob6. Both invocations bracketed the same stock boot and addressed only the S22+. These observations establish the stock consumer bindings. They do not measure rail voltage or load.

Seven ARM64 guests ran the real Linux regulator core, the Qualcomm RPMh regulator provider with a modeled command transport, the donor SNPS USB PHY init/exit functions, and the QMP supply acquisition and bulk enable/disable path. The USB test used two clock-framework consumers, RAM-backed PHY registers and an empty reset handle. The first guest brought USB up, enabled and disabled the PCIe rails, and then stopped USB. A second reversed ownership. Two guests restarted one consumer while the other held L5. In all four, the peer received just one L5 enable and one L5 disable. The disable came after the last consumer released L5. BOB showed the same sequence in this isolated provider tree.

With USB active, rejecting the L6 enable rolled the PCIe attempt back, left the L5 and USB-only rail votes in place, and left both USB clocks enabled. With PCIe active, rejecting USB's L2 enable left the PCIe votes intact. Failing the second USB clock after the three USB supply enables also restored the USB-only votes to off, with L5 and L6 still on. The USB PHY's initialization flag stayed clear in both USB failure cases. The guest source and individual regulator writes are in `followup/rc0-usb-shared-l5/verified.json`. These tests measured provider commands and software state; they did not measure analog transients, data continuity on the handset or votes from additional board consumers.

## Provisioning the report gadget in the RAM image

The November 30 successor runs the [NCM provisioner](../../workspace/public/src/mainline/s22plus_wifi_h0/rc0_report/provision-ncm) and the Wi-Fi report producer as independent SysV entries. The provisioner checks the g0q board and the single UDC named by the packaged configuration. It creates a USB 2.0 high-speed NCM gadget, binds it, reads the registered interface name from the NCM function, configures the report address on that interface and starts SSH. The research kernel builds the Qualcomm DWC3 gadget driver, USB2 SNPS PHY, configfs and NCM function in. The target configuration names `a600000.usb`, matching the retained S22+ canary. The guest controls substituted the dummy controller in this configuration file. The dummy module and collector belong to the test images. This service does not operate the Type-C switch.

The unmodified SysV provisioner was observed waiting before a UDC existed. With no controller, the PCI report still completed in RAM. When a controller appeared later, the host fetched the previously completed file. Another run occupied the usual usb0 name with a test TAP interface; the new NCM function reported usb1, received the dedicated address there, and served the file while the TAP remained unaddressed. Wrong board, unexpected or multiple controllers, an existing gadget directory and an occupied UDC each stopped new setup. In the occupied case the independent gadget remained bound. An invalid IPv4 address after binding unwound the newly created gadget and released the controller.

With the host class driver withheld, the gadget and its local SSH listener existed while the collector had no NCM netdevice. Three samples half a second apart reported UDC configured, carrier zero and no host netdevice. Installing the class driver later usually gave a working link. One run timed out waiting for the SSH banner, before the harness reported its network connection. Three subsequent runs with the same archive and device tree transferred correctly. A two-second delay before opening the harness relay also permitted a transfer, both with early client launch and with the client waiting for relay readiness. Nine further guests measured carrier and packet counters and verified an initial and a second IP echo before SSH. The unmodified links worked at initial driver delays from zero to 3.5 seconds in those runs. These comparisons leave the original timeout unexplained.

The capture verifier covers 29 ARM64 guest cases, including 19 successful authenticated transfers. The target-configured fixture-free archive and receipts are under `followup/rc0-ncm-provision/`. A fresh H0 uniLoader includes this archive; both emulated Linux-entry cases, the invalid-FDT case and the QEMU exception-level checks were repeated. The linked bytes, chosen initrd bounds and size calculation are in `followup/rc0-provision-handoff/`. Current evidence covers gadget provisioning once Linux exposes the expected UDC. A physical Type-C route, an actual USB host connection to this image and a real Wi-Fi endpoint report remain open.

## Cold probe with the packaged station driver

Earlier station tests supplied a prepared chip object and a PCIe core to the driver. Eight new ARM64 boots used the uninstrumented brcmfmac and WCC binaries from the station package. The endpoint exposed a synthetic five-core enumeration ROM through BAR0. Linux read the descriptors, found the CPU and memory cores, issued PCI function-level reset, reacquired power, selected the RAM banks and wrote the reset vector. The modeled radio published its firmware-ready word only after the CPU halt bit cleared and the image, parameters and vector matched. The host-side model supplied the firmware responses. The phone's complete enumeration ROM and its interconnect type have yet to be measured.

Two retained FYG8 bugreports independently record PCIe core revision 72, chip ID 0x4389, SYSMEM coreinfo 0x115 and the same 21 banks. Banks 8 through 28 each report bankinfo 0x0f00060f and 131,072 bytes, giving 2,752,512 bytes in total. The shipped stock module decodes this layout for SYSMEM revisions below 12. Those observations establish the revision range. The fixture used revision 11 as a representative value. Separate controls supplied three differently sized RAM banks for either revision layout and reordered the modeled cores while retaining their registration addresses.

The four open-network cases each carried 64 checked UDP round trips. Two more cases used Debian hostapd and wpa_supplicant with separate network namespaces. Each carried 64 checked round trips before and 64 after group rekey. The mismatched-secret case installed zero station keys and exchanged zero IPv4 frames. With FLR support absent, the packaged module returned EOPNOTSUPP before the first TCM access and left the endpoint unbound. Stock geometry, model and module hashes, console captures and peer counters are in `followup/chip-discovery/verified.json` and `followup/chip-discovery-auth/`.

Disassembly of the shipped bank reader shows a 10 µs delay between the index write and information read. The station package used for these eight boots reads the information directly. The model above provides immediate bank visibility. These results leave hardware settling time and cold-start power timing open. Google's BCM4389 source independently shows the same delay. [BCM4389 bank reader](https://android.googlesource.com/kernel/google-modules/wlan/bcmdhd/bcm4389/+/1366c40e1c7e70cde31a4c1f1fd91d189a251714/siutils.c)

## RAM bank selection timing

The [BCM4389 SYSMEM change](../../workspace/public/src/mainline/s22plus_wifi_h0/g0q-sysmem-bank-delay.patch) gives the bank selector the same 10 µs settling interval used by the shipped driver. Two ARM64 test modules linked the chip object from the preceding station package or its successor. Each ran the actual chip attach and RAM discovery functions against one immediately visible register bank and three repetitions of a model exposing the previous bank value during the first 10 µs. This is an imposed timing condition. The physical settling interval on g0q remains unknown.

Both chip objects calculated 2,752,512 bytes with immediate visibility. With delayed visibility, the previous reader sampled the preceding bank 21 times in each run and calculated 2,654,208 bytes. The successor read all 21 intended banks and calculated 2,752,512 bytes in every run. The smallest observed gap in its three delayed cases was greater than 10 µs. The timing change applies to the SYSMEM core on the BCM4389. The original and successor chip objects, raw guest measurements, and shipped ARM64 disassembly are pinned in `followup/sysmem-settle/verified.json`.

A fresh replay from the retained donor tree reproduced the loadable text and read-only data of both wireless modules. Both station RAM archives booted. The successor passed the full cold PCI open-network and WPA2 rekey cases. Its missing-FLR and mismatched-secret controls retained their respective refusal outcomes. The measurement-only RC0 report carrier remains a separate artifact.

## Memory-core readiness before reading its banks

The wider retained-log search found 55 S22+ kernel log files, with 40 distinct file hashes. Twelve distinct files contained the complete stock bank vector. Deduplicating by the timestamps of the geometry and its 21 bank prints gave 16 distinct observations, seven during module loading and nine from the Wi-Fi service. Each recorded a first reset request because SYSMEM was down, followed by the correct geometry 50–217 µs later. These times include driver work and logging. The search also covered the main text and 22 recovery-log members of the two archived bugreports. The selected records did not reveal the full EROM or the interconnect tag.

The packaged bank-delay driver requests one reset when SYSMEM starts down. It then reads geometry without checking the ready state again. Under a modeled 150 µs delay it read the retained geometry early. It also accepted the expected size when the readiness signal remained low and registers retained valid data. A six-boot full PCI comparison showed that the ordinary driver could even reach UDP in this favorable model. When the unready geometry instead read zero, probe stopped before the first firmware transfer. Thus a working guest can conceal an unobserved readiness transition.

A private comparison driver waited for both clock and reset status after its one reset. In a full PCI boot it waited for a modeled 500 µs delayed readiness signal and then transferred successfully. When readiness stayed low with valid-looking retained geometry, it performed zero geometry reads and zero firmware transfers. The initial comparator exposed an experimental 1 ms polling limit and the outer caller's ENOMEM result on timeout. A subsequent private comparator propagated ETIMEDOUT when the core stayed down, retained ENOMEM when a ready core reported zero geometry, and retained EOPNOTSUPP for missing FLR. Each failure occurred before firmware transfer. Two initial positive guest commands lacked the UDP executable bit and stopped after association. The same code and corrected fixture carried 64 UDP round trips with immediate and delayed readiness. The 1 ms cutoff remains unqualified on the phone. These typed outcomes are in `followup/sysmem-ready-error/verified.json`. The station package still contains only the bank-selection delay from the preceding section. Per-case results, run inputs and the deduplicated stock observations are recorded in `followup/sysmem-readiness/verified.json`.

## First instructions of the retail radio firmware

The earlier radio peer published a ready word after checking the host upload. An instruction emulator now runs the unmodified FYG8 station image from the four-byte reset vector. With a Cortex-A7 model in Thumb state, the vector branched into the downloaded image. The first external read was ChipCommon's chip ID. Supplying a modeled chip ID exposed the EROM pointer as the next dependency. The firmware code then walked the modeled enumeration table to find the ARM CA7 and SYSMEM cores. Relocating their descriptors changed the bases stored by the firmware. With ARM state at entry the same supplied bytes reached the end of the four-byte vector without entering the downloaded image. The physical reset state has not been sampled.

The firmware's own early code sets the RAM base and size to 0x200000 and 0x2a0000. With the modeled core map in place it accepted the normal frame, decoded its trailer and copied all 16,600 parameter bytes to its working buffer. With the normal seed footer and 256 seed bytes supplied it also copied the full seed and footer. Execution then reached a read of the ARM clock-control/status register. The BCM4389-specific register table in Samsung's matching driver source names that address. Executing the table initialization instructions from the shipped stock module into host-side scratch memory reproduced the ARM, PCIe and three MAC register entries. This identifies the register and several core addresses. Its live value and the handset's complete enumeration table remain unknown.

Two coupled tests took the actual vector, image, framed parameters, footer and fresh seed written by the packaged Linux driver on a virtual PCI function. They passed those bytes directly to the firmware emulator when the CA7 halt bit cleared. A subsequent test below corrected the timing of this trigger relative to reset deassertion. The firmware copied the parameters and seed in both runs. With no synthetic ready word, Linux reached its firmware-start timeout and sent zero firmware control commands. An explicit comparison with the peer supplying readiness and subsequent replies completed 64 UDP round trips. The normal driver and the real firmware therefore agree on the early data handoff. The emulator has reached the clock register, and the package's runtime-ready and RF behavior on the phone remain open. Eleven standalone entry cases and both coupled results are pinned in `followup/firmware-entry/verified.json`.

## Shared host and firmware topology and CPU reset correction

The first coupled bench started the radio interpreter when CPUHALT cleared. Instrumenting both wrapper registers showed that reset was still asserted at that instant and the clock was still forced. The previous result establishes what the uploaded instructions and data do once execution is permitted. It did not establish that the core could execute at the instant used by that fixture.

A revised endpoint ran radio instructions only after observing halt clear, reset deasserted and the ordinary clock enabled. It passed exactly the EROM bytes exposed to the host driver and the observed clock control word to the radio interpreter. Both consumers now saw the same seven descriptors. The chip ID, PCIe revision and old-format RAM bank geometry come from retained evidence. ARM, PCIe and three MAC register regions come from the shipped module's BCM4389 table. The EROM order, unobserved revisions, SYSMEM address and remaining wrapper choices are modeled.

Five cold PCI boots compared two EROM orders and a held-reset endpoint. Both orders delivered the same parameter and seed copies and reached the same ARM clock-status dependency after reset deassertion. Linux timed out without a synthesized firmware-ready word and completed 64 UDP round trips with the comparison peer. Holding reset suppressed all radio instruction execution despite the host writing the vector and clearing halt. In each descriptor order the driver asserted and deasserted reset on exactly two of the three modeled MAC wrappers. The untouched physical-address slot changed with enumeration order. Static presence of three slots in Samsung's table leaves their runtime use and the handset's actual wrapper transitions open. The five joined traces and source identities are in `followup/firmware-common-topology/verified.json`.

## Clock response and the first on-chip ROM dependency

A second execution of the same bytes in QEMU system-mode on a Cortex-A7 reached the same boundaries as the Unicorn harness. With the default ARM reset state QEMU advanced past the four-byte vector. With Thumb state explicitly selected it reached the ChipCommon ID read. Under both modeled EROM orders it then produced byte-identical NVRAM and seed copies and reached ARM clock control. QEMU's backing memory is ordinary RAM. The comparison uses breakpoints and copied bytes. The Unicorn harness additionally stops on reads of unprovided memory.

The first ARM clock read feeds a read-modify-write. The firmware requests the low-power clock, programs the modeled PMU PLL controls, requests the fast ARM clock and reads the status bit. On an immediate modeled acknowledgement it advanced to the following ARM-core register read. If the status was still pending on its first check, both execution paths entered a routine outside the downloaded image. Its address is within the ROM extent declared in the image's own version-1 debug structure. Even the model configured to acknowledge on the third poll reached ROM before there was a second sample. Actual ROM contents, the physical fast-clock response and the firmware-ready word remain unobserved. A targeted textual search in 40 distinct retained kernel files and 24 archived log members found no matching clock-register observation in Wi-Fi context. Four conditional clock cases and six QEMU checkpoints are in `followup/firmware-clock/verified.json`.

The FYG8 vendor partition contains station, manufacturing and monitor radio images. A read-only F2FS reconstruction reproduced the known station image byte-for-byte. All three describe the same RAM and ROM ranges and identify themselves as RAM firmware linked against ROM. No standalone radio ROM was identified in the inspected firmware directory. In a counterfactual model, returning from only the first missing ROM call reached a second distinct ROM entry. If the entire wait helper was assumed to return normally, acknowledgement on the third sample advanced after three samples. Permanently pending status advanced to the same next register after 201 samples and 200 helper calls. This describes the caller's finite loop under the stated assumption. Its wall time and the ROM helper's actual effects remain unmeasured.

The real firmware's early parameter-copy code consumed three normal producer outputs. It copied 16,600 payload bytes from the stock retail frame, 16,596 from the earlier generic Linux frame and 16,420 from the engineering frame. All three copied their full supplied payload and seed and reached the first ARM clock-status read. The stock-matched frame reproduces FYG8's trailer. A four-byte difference alone did not prevent this early copy. This observation does not establish that firmware later accepts each board calibration for radio operation.

## Stock release-to-ready timing on both sides of the PCI memory window

Fourteen retained log records yielded nine distinct radio CPU release timestamps. In all nine, stock observed an aligned shared pointer inside radio RAM 361.181–365.325 ms after logging CPU release, with a median of 362.193 ms. The host selected sequence-number synchronization and received a chip revision reply afterward. CLM download success followed 414.978–440.956 ms after release. These are differences between host log timestamps. They include driver polling and log latency. Five shared pointers were below the 4 MiB host PCI memory window boundary and four were above it.

Nine new ARM64 guests used each original observed time and pointer as a pair. After the real radio fragment reached its clock dependency, the peer held the NVRAM token until the chosen interval had elapsed. All nine packaged drivers read the original token six times and then read the shared pointer on their seventh poll, 390–404 ms after the modeled hold began. Each configured the rings, received all 38 CLM acknowledgements from the peer and carried 64 checked UDP round trips. This qualifies delayed notification on both sides of the host window while preserving the distinction between the observed stock pointer and the modeled firmware publication. The deduplicated stock and guest receipts are in `followup/stock-ready-times/verified.json`.

## PCIe link control around function reset

Reinspection of the original virtual PCI console showed rejected four-byte writes at the endpoint's fixed link-control address. The guest could nevertheless complete a station session. Those early runs confirm the subsequent software path but cannot establish that the link power-management setting changed. A new virtual capability modeled an initially active ASPM setting, an unrelated control bit and a neighboring write-one-to-clear link status bit. With the expected capability offset the previous driver switched ASPM but cleared the neighboring status bit. Moving the capability made it access the wrong register. The peer then counted ASPM still active at both function resets. A model that ignored the disable request also let the old driver continue.

The [BCM4389 link-control change](../../workspace/public/src/mainline/s22plus_wifi_h0/g0q-pcie-link-control.patch) locates Link Control through the PCIe capability, updates the two ASPM bits with a 16-bit access, and reads them back before reset and after restoration. It uses the existing BCM4389 PCI device selection. The successor handled both capability positions with the unrelated control and status bits preserved. An ignored disable request produced EIO before any FLR or firmware upload. Both the successful WPA2 group-rekey case and the mismatched-secret case ran against the updated module. A fresh cumulative replay and both station archives passed. These observations apply to configuration transactions in the virtual endpoint. The handset's link-control readbacks for this port remain open. The comparison and successor results are in `followup/pcie-link-scope/verified.json`.

## Counterchecking the original Carbon session

Gemini 4 Carbon High resumed the original conversation after its quota reset. On turn 49 it withdrew its earlier overall closure judgment and its categorical claim that an endpoint configuration read could not flush posted memory writes. Linux documents a configuration read as one way to flush pending writes if the device might be resetting. No handset bus timing was measured. [Linux device I/O documentation](https://docs.kernel.org/driver-api/device-io.html)

The reviewer proposed resetting all three MACs and reconsidering the watchdog fallback. Six ARM64 guests compared the packaged policy, an isolated all-three comparator and a comparator issuing no direct MAC resets in the CA7 passive transition. Each used two EROM orders. The peer observed exactly two, three and zero distinct MAC wrapper resets respectively. All six reached the same clock dependency in the actual radio code and, with artificial ready and later replies supplied, carried 64 verified UDP round trips. The stock CA7 download entry selects the ARM and SYSMEM cores. Its shipped function has no explicit D11 selection. Three MAC slots in the separate BCM4389 register table establish available addresses. These results leave the physical reset requirement open. Neither experimental MAC policy was incorporated into the station package.

The stock module reads the configuration dword at 0xb0, tests bit 28, and initiates FLR with bit 15 at 0xb4. It also checks stock-specific completion status. The caller uses its watchdog fallback only on the unsupported return. Nine stock FLR success messages were joined to CPU release, a changed shared pointer and subsequent functioning firmware. This is indirect evidence that stock took its FLR-capable path. The searched stock logs contained no literal capability value. The H0 station package continues to stop if it cannot establish standard FLR support.

An H0-only reader followed the advertised PCI capability chain in three driverless guests. With sufficient access it found FLR present at both modeled capability positions and absent in the unsupported case. With unprivileged access each result was unmeasured. The current sealed RC0 report reads four bytes per configuration identity and cannot report FLR. A missing SSH report also leaves RC0 state unknown. The comparator outputs, stock module disassembly and archive joins are in `followup/carbon-closure-challenge/verified.json`.

Turn 50 in the same Carbon conversation withdrew the three-MAC reset recommendation, the objection that stock's FLR capability test was nonstandard, and the assertion that the current RC0 report measures FLR. The reviewer also distinguished the eight skipped SYSMEM ROM banks from the firmware's separately declared ROM range. A retrieved report with matching root and endpoint headers remains the first physical discriminator. Each PCI identity read is four bytes. The sealed report also includes the surrounding observation and integrity fields. Both provider responses and the private usage receipts are retained under `carbon/`.

## Interpreting the three PCI samples

Ten ARM64 guest boots exercised the report producer, PCI observer and fixed SSH reader over NCM. Each report passed the existing integrity check against the boot identity independently read through the test console. The model used a QEMU PCI bridge and network endpoint. Only the test images included the code for changing virtual PCI or file visibility. The phone received no such actions.

| Guest condition | Three successive observations |
| --- | --- |
| Stable endpoint | Match, match, match |
| Remove after the first sample | Match, endpoint unobserved, endpoint unobserved |
| Remove then rescan | Match, endpoint unobserved, match |
| Initially removed then rescanned | Endpoint unobserved, match, match |
| Last endpoint header read returns short | Match, match, headers unconfirmed |
| Alternate which header returns short | Headers unconfirmed in all three, although both expected IDs appear somewhere in the report |
| Add another matching device on a different PCI path | Direct headers match in each sample and the topology state reports `other_topology` |

A timing fixture changed which config file was readable just after the root read completed. Each sample still reported matching headers. An independent byte-count witness saw four root bytes and zero endpoint bytes before the change, then zero root bytes and four endpoint bytes. Removing the virtual PCI endpoint at that same point instead produced `endpoint_unobserved`. These observations establish the difference between successful ordered reads and simultaneous availability. For a driverless g0q observation, inspect `enumerated_unbound`, the exact root and endpoint header pair, and `headers_match` together in the same sample. Describe later samples separately. Carbon confirmed that interpretation in turn 51 of the original session. The path checks resolve the sysfs names at observation time. They do not lock link state between the reads. The captures and witness are in `followup/rc0-sample-order/verified.json`.

## Optional FLR advertisement in the RC0 report

A fresh unprivileged D0 on the selected S22+ found the stock PCI endpoint's sysfs link and its `pcieh` driver. The shell could read neither the cached vendor attribute nor the PCI configuration file; neither a raw configuration word nor the advertised FLR bit was obtained. Exact identity and same-boot checks bracketed the read. No other target received a command. The private result and raw records are in `followup/rc0-report-flr/stock-access/`.

A separate H0 enumeration RAM image includes [a read-only PCIe capability reader](../../workspace/public/src/mainline/s22plus_wifi_h0/rc0_report/pcie-flr.c). The packed [observer](../../workspace/public/src/mainline/s22plus_wifi_h0/rc0_report/observe) calls it after the target's path and both headers match with a single unambiguous bound or unbound endpoint. The helper opens the config file read-only, confirms the BCM4389 ID, follows the advertised standard capability list within the first 256 bytes, reads Device Capabilities bit 28 and rechecks identity on the same open file. Its per-sample `PCIE_FLR` line says `present` for an observed set bit, `absent` for an observed clear bit and `unmeasured` when it lacks sufficient evidence. It issues no reset. The configuration file interface is documented in the [Linux PCI sysfs guide](https://docs.kernel.org/PCI/sysfs-pci.html).

Seven ARM64 PCI guests returned complete authenticated reports over NCM. The bit was set at two different capability positions and clear in the unsupported control. Limited file length, unprivileged access, a missing endpoint and a wrong root identity all yielded `unmeasured`. In the limited-read cases both live identity headers still matched. Eighteen register fixtures separately exercised the ARM64 helper. The new service archive contains the optional helper and the changed observer, with no test fixtures. A fresh H0 uniLoader embeds this archive; both valid ARM64 handoff placements reached the kernel, the invalid tree was rejected, and the exception-level controls passed. The compiled carrier is 53,284,624 bytes. No outer boot image or physical boot was produced.

The optional helper is synchronous. Delaying each of its three calls by one second left the report unpublished during all three calls and increased the time from the first to the third sample from 3.21 to 5.27 seconds in paired guests. A returned read failure preserves the earlier header classification, while a slow optional read can delay publication and retrieval. The retained **header-only** carrier remains the first physical discriminator. The extended carrier and checks are under `followup/rc0-report-flr/` and `followup/rc0-flr-handoff/`. Carbon reviewed the helper and shell integration on turn 52. On turn 53 it accepted the measured timing correction and retained its offline-only PASS_GO. The review grants no device authority.

## What the previous physical USB path supplies

The retained ML069 and Wi-Fi header-only RAM images contain the same Debian PID 1 executable. Their SysV entries start different programs. ML069's measured observer binary sets up the canary gadget and was compiled with its timed return enabled. The report image starts the PCI observer and its NCM provisioner. It does not include that retained observer as its route or recovery owner. In the earlier attended route experiment, the initially open USB switch was observed before a single route write, then the gadget configured without a cable change. This is physical evidence for that boot. [Physical route record](S22PLUS_MAINLINE_MAX77705_ROUTE_RUN_2026-11-26.md)

The retained ML069 and report device trees have identical properties across the USB controller, USB PHYs and route I²C subtrees examined. The comparison covered 16 nodes and 17 first-hop provider or endpoint nodes, with three nodes in both groups. All 30 distinct nodes matched. USB2 and the route I²C controller are enabled; the SuperSpeed PHY is disabled in both trees. Ten selected USB gadget, PHY and I²C kernel options are built into both. Matching these inputs leaves the real switch state and the report image's return path open.

Replaying the retained pre-connect USB capture through the historical owner's decoder reproduced its saved endpoint record exactly. Four ARM64 report-gadget boots then returned authenticated reports using the new service. On their host side the report gadget exposed the expected NCM driver and 480 Mbps virtual USB speed, no serial or manufacturer descriptor, a different product string and a newly generated host MAC in each boot. The historical decoder rejected all four even when given the expected port in an offline fixture. It requires the canary's descriptors and interface identity. Consuming these Wi-Fi reports on a handset requires a separately bound collection path; the historical owner and its consumed grants were left intact.

Three bounded D0 observations used the selected stock Android phone, with matching before/after target and boot checks in each invocation. On the Android USB generation the host reported 5000 Mbps. Android's `sys.usb.controller` property named `a600000.dwc3` and its USB state reported ADB. The fixed mainline report configuration selects `a600000.usb`. Neither name exposed readable UDC speed or state through the unprivileged Android sysfs checks. The property identifies Android's selected controller and does not measure mainline UDC state. The historically selected mainline USB2 device path was different and empty during the second observation. Linux exposed both port nodes and no reciprocal peer links. These reads identify the current Android link and the empty historical path. They do not establish the physical connector mapping from sysfs or predict mainline attachment. No other target received a command. Source and artifact bindings, descriptor controls and the D0 receipts are in `followup/rc0-transport-binding/verified.json`.

## Report retrieval between two Linux kernels

Seven pairs of ARM64 QEMU guests ran independent Linux instances. The gadget guest ran the report producer, NCM provisioner, SSH daemon and fixed unprivileged reader from the header-only archive. Its virtual UDC and the collector's virtual USB host controller communicated over USB/IP on an isolated virtio link between the two QEMU processes. The collector ran Linux `cdc_ncm` and Debian OpenSSH in its own guest. It checked the USB parent of the netdev, installed the direct NCM route and verified the pinned host key. There was no SSH relay between guests. The test-only modules and keys for the collector were not added to the handset archive. USB/IP carried the virtual USB transactions; these experiments did not run the physical DWC3 or Type-C switch. [Linux USB/IP protocol](https://docs.kernel.org/usb/usbip_protocol.html)

| Control | Result |
| --- | --- |
| Normal or delayed host NCM driver | Both collectors retrieved the sealed report. In the delayed case USB enumeration preceded loading the NCM host driver. |
| Wrong pinned host key | SSH exited 255 and returned no report. |
| Virtual USB removed, virtio link still up | The NCM netdev and report route disappeared. The collector could still ping the gadget guest over virtio. SSH failed at the report address and was refused at the virtio address. |
| Virtual USB reimported within the same two boots | A new USB device number and interface index appeared. A fresh SSH connection to the same running server returned the identical sealed file. |
| Wrong client key or unsupported command | The server refused the offered key and returned no report. With the correct key, each of two unsupported commands exited 64. The allowed command then returned the original file. |
| Same guest images, Broadcom PCI fixture populated or empty | Both collectors authenticated. Three live samples matched the virtual Broadcom endpoint in the populated case; all three recorded `endpoint_unobserved` in the empty case. |

The six successful initial transfers and three same-boot rereads produced files matching the gadget-side file digest. For each successful boot, the host-side report validator also matched the producer's boot ID observed independently on the gadget console. Crossing two valid captures' expected boot IDs was rejected. This independent console is a bench instrument. A future physical collector still needs its own target and boot binding. During bench preparation the first collector had no gadget-side exporter because the fixture tried to use the serial device before its device filesystem was available. The first client-rejection assertion expected a different OpenSSH message. The corrected fixtures verified the actual key offer, server disconnect and empty output. The kernel, modules, packages, images, console logs and observations are pinned in `followup/rc0-two-kernel/verified.json`. In the original Carbon conversation, turn 54 requested the live-underlay detach, client-key and command controls. Turn 55 accepted those results for this bench and corrected the DT comparison to 30 distinct nodes. Physical Type-C switching, DWC3 attachment, shared-rail coexistence during RC0 startup and handset enumeration remain open.

## Timing of the return actor, the report and the WLAN supply

The header-only handset archive still has two independent SysV entries and no return actor. A private ARM64 comparator put the report producer and NCM provisioner behind one successful timer handshake. It ran the same kernel Image pinned in the board package. The bench compiled the original boot clock and the original arm, IPC and timer-child code with the VM readiness check. The terminal system call was replaced at compile time by a timestamped receipt. Nothing in these measurements resets a handset or verifies its return.

Four guest boots reached the receipt at 555.004–555.101 s of *guest boot time*, using the original 555 s trigger and 570 s upper bound. The four cases covered a completed report, a blocked first PCI sample, an exited parent, and an authenticated report over CDC-NCM between two Linux kernels. The blocked sampler never published a file. In the exited-parent case the timer child had been reparented to PID 1. In the paired run the collector had already received all three virtual Broadcom endpoint samples. A fresh arm started at 123.914 s failed admission, as did a readiness refusal near the start of boot. Both withheld the workload. The two checks in the original arm path require time below 120 s before creating the child.

A different paired run deliberately terminated the notification-only timer child after its initial acknowledgement and verified its termination with `waitpid`. The fixed SSH command, issued while the producer's temporary file was nonempty, exited 75 with zero report bytes. Once the producer published its file, the same collector received all three samples and validated the seal. An authenticated report can therefore outlive its timer actor. The early attempt, during a 23 s injected delay in the first virtual PCI read, also confirms the reader cannot see that pending file through the fixed command.

Six retained route-timer boots provide a separate physical baseline. Each run's pinned decoder and original nonce reproduced its saved proof from the raw response. The six boot IDs and response digests were distinct. The signed observer responses recorded 6.008–6.075 s of guest uptime, and the route write preceded the configured event by 0.819–1.024 s. All six returned to healthy Android. Four terminal records explicitly identify an automatic Download arrival and original-A dispatch and leave the cause of reset unproved. The other two terminal records omit those fields. These are older route observers with their own images and USB identities. They do not establish a time budget for retrieving this Wi-Fi report on the handset.

### A stopped timer child can miss the window even after it resumes

Three additional guests stopped only the notification-only timer child at guest uptime 80 s, after procfs showed it asleep in the kernel poll wait. They used QEMU's accelerated guest clock and the original timer constants. The parent had already closed the IPC connection. A five-second stop shifted the receipt to 560.102 s. Resuming at 200.061 s, with nearly six minutes still available before the trigger, produced no receipt. The parent observed exit 121 at 675.194 s. Resuming at 556.127 s, inside the permitted window, also produced no receipt. The parent observed exit 121 at 1031.259 s. In a separate run the parent observed the resumed child still in the poll wait after the 570 s cutoff. An initial wall-clock bench that stopped the child timed out without a terminal observation. The accelerated runs retained the controlled resume, wait state and exit status. There is no measurement of such a process stop on an S22+.

The source calls libc `poll`. Disassembly of the bench ELF shows the ARM64 wrapper passing syscall number 73. Sampling the sleeping child in a fresh VM confirmed syscall 73, `ppoll`. The comparison task was in syscall 115, `clock_nanosleep`. All six historical observer binaries contained the same syscall-argument instruction sequence. Only the bench tasks were sampled live. Linux documents that time spent stopped by a signal is not deducted for a restarted `ppoll`. This accounts for the shift in these guest runs. They establish no bound on ordinary scheduling delay or suspend on g0q. [Linux restart_syscall manual](https://man7.org/linux/man-pages/man2/restart_syscall.2.html)

A private comparator changed only the wait taken after the IPC descriptor was closed. It slept to the absolute boot-time deadline and then rechecked the original limits. Under the same three interruptions it produced one receipt at 555.000, 555.000 and 556.124 s, respectively. Resuming past 571 s gave exit 121 and zero receipts. These are results for the closed-IPC branch and a running kernel. The existing device owner and board images were unchanged.

### Readiness with the actual kernel class and board properties

Five more ARM64 guests used the original non-VM readiness functions. They exercised the kernel's real NVMEM reboot-mode driver and its live sysfs class. The board package, all six retained route-timer device trees and the positive VM tree matched on nine reboot-mode and cell properties. The board tree selects the SPMI PMIC arbiter, PMK8350 and SPMI SDAM. All six corresponding SPMI, PMIC, NVMEM and reboot-mode kernel options checked are built in. The guest substituted an NVMEM provider that rejects every data operation, and the final operation remained a notice.

With matching properties, the real driver bound, the class returned its 30-byte mode list, and the timer handshake succeeded. Provider read and write counts both stayed zero. Omitting the provider prevented class readiness. Changing only the cell bit field or the Download-mode value preserved class readiness but failed platform readiness. Hiding the class file's trailing NUL also failed readiness. These failures all withheld the workload. The results tie admission to the board's declarations and Linux driver binding. They leave the real PMIC access, reset, return path and the physical Wi-Fi run unmeasured.

### The fixed WLAN regulator can acquire its GPIO before the observer starts

Three boots ran the real built-in fixed-regulator and PL061 GPIO drivers. The comparison copied the packaged WLAN regulator's polarity, name and 200 ms startup delay onto an unused virtual GPIO. At the check before attempting to arm the timer, the ordinary provider already owned the line as output low and had zero enable votes. Without that provider the line was unclaimed. A boot-on plus always-on comparison had already requested output high. This locates a gap in the userspace GPIO observer. It cannot recover an earlier request merely by starting before the QMP module. PL061 line state is a virtual controller observation. The state inherited from the handset bootloader and the voltage on g0q GPIO 80 remain unmeasured.

In a separate comparator the virtual provider started disabled. A fixed VM-only overlay enabled just that node after the handshake. The driver registered, owned the output low, and had no enable votes. A denied arm left it unregistered. Removing the fixture selector made the overlay module reject the attempt. This used the kernel's dynamic device-tree API. [Linux device-tree overlay documentation](https://docs.kernel.org/devicetree/overlay-notes.html)

With the slot's supply phandle intact, its first power request before registration deferred with error 517. After registration a new request turned the virtual output high and completed in about 220 ms. Removing the vote returned the line low. With the supply property omitted, both slot calls returned success and the line stayed low. A separate persistent mock host using the Linux PCI power-control core and generic slot driver deferred on its first probe and bound on its second, without user reinsertion. Omitting the phandle let it bind on its first probe with no vote.

Three boots then kept the same DT, including the host's PHY and reset references. They supplied a virtual PHY with no hardware operations. Registering the gate first left the mock host probe count at zero and its line low. Registering the PHY next produced one successful probe and a high line. In the opposite order, the first probe deferred with error 517 and the second succeeded when the gate registered. With the PHY alone the host stayed unbound. This distinguishes a host callback that never ran from one that ran and deferred on the slot supply. It leaves actual Qualcomm PHY lock, link training and endpoint headers open.

Carbon turns 56–59 in the original conversation challenged admission timing, partial reports, provider readiness and physical interpretation. After the syscall observations, turn 59 withdrew the full-timeout restart explanation and the unsupported claim of a scheduling-delay bound on g0q. A retrieved root and endpoint header can establish that each function answered its four-byte identity read at its sample time. A negotiated speed and width require separate observations. The virtual Broadcom reports in this round returned matching headers alongside unknown speed and width zero. The next handset question is whether the driverless image provides a reachable USB2 report from the correct boot, and whether its samples identify both the RC0 root and the Broadcom endpoint.

Raw results, matched hashes and the VM controls are retained under `followup/rc0-timer-composition/`. The initial bench opened a nonserial console and a diagnostic shell expected a process-children file absent in this kernel. The verified runs used the actual PL011 console and a parent that identified its child through procfs and waited for it directly.

## Which PCIe link state did the observer actually read?

Both retained FYG8 bugreports contain RC0 maximum, target and current log messages. Across their four named previous/current kernel-log sections, all 24 groups reported RC maximum Gen3, endpoint maximum Gen2, RC target Gen2, endpoint target Gen1, then current Gen2 ×1. Each current print had a different uptime. These are startup and runtime observations, not 24 boots or continuous monitoring. The retained unprivileged stock D0 reported the endpoint's current and maximum speed/width sysfs files unavailable.

The `msm_pcie_enable` routine in the pinned FYG8 `pci-msm-drv.ko` explains what “Current” means. Its ARM64 code takes one 32-bit load, extracts speed from bits 16–19 and lane count from bits 20–25, and supplies both to the current-state log format. ELF relocations identify the format and the logging call. Executing the extracted load and bit-field instructions with opposite low-half values reproduced all 2,048 test combinations. This ties the two values in each stock line to the same controller read. It does not establish how long that state lasted.

In the mainline report, the existing endpoint speed and width strings come from separate sysfs attributes. Each attribute calls the kernel's PCIe Link Status reader independently. A virtual endpoint alternating between 5.0 GT/s ×1 and 2.5 GT/s ×2 produced a sealed report containing 2.5 GT/s ×1, a combination that endpoint never returned. The ×2 option was a bench control. With two rates at the board's single-lane width, the old values remained plausible. With a single-lane state alternating with zero, the old readout returned unknown speed and width one. [Linux PCI sysfs implementation](https://codebrowser.dev/linux/linux/drivers/pci/pci-sysfs.c.html#223)

An optional report image now reads one 16-bit Link Status word per selected function. It checks each function's ID around the field read, validates the PCIe capability and port type, and records the raw word, rate code and width field. Only the root record decodes the training bit. The root and endpoint reads happen at different times. The kernel executes one config-word read for each aligned field access. No physical bus transaction was measured.

| Two-kernel guest control | Result recovered over USB NCM |
| --- | --- |
| Steady 5.0 GT/s ×1 | Root `0x2012` and endpoint `0x0012` both encoded rate 2 and width 1. |
| Alternating rate and width | The root returned `0x2021` and the endpoint `0x0012` in each of three samples. Every endpoint word was offered by the model. Repeated identical samples missed the intervening changes. |
| Empty port | The root returned `0x0204`, with the training bit clear and width field 32. There was no endpoint. Those root bits alone cannot establish a negotiated link. |
| Zero, all ones and reserved values | A readable zero remained zero. A full all-ones endpoint read yielded `unmeasured` despite matching identity headers. `0x03ff` remained a raw rate code 15 and width field 63, with no valid negotiated rate or width attributed to it. |
| Short field or changed final identity | In eight ARM64 helper controls spanning both roles, each attempt made exactly one two-byte field request. The short, all-ones and changed-ID cases returned `unmeasured`. The root fixture's set training bit appeared only on the root readout. |

All 18 collector/gadget pairs returned authenticated reports with the expected boot and matching file digest. The optional handset RAM archive adds the status helper and updates the observer. It contains no FLR helper. The separate FLR archive and the original header-only image retain their prior contents. The optional archive, board DT and kernel were linked into an H0 loader. At both tested source addresses the emulated handoff reproduced the embedded RAM bytes. EL1/EL2 reached kernel entry and EL3 was rejected. No outer boot image was built and no Wi-Fi candidate was booted on the phone.

The original Carbon conversation's turns 60–61 reviewed the result. Turn 61 withdrew the physical-TLP inference after the kernel source and empty-port control were supplied. The first handset question remains whether the header-only image can return a sealed report with the expected RC0 root and endpoint. The optional status carrier can then distinguish a Gen1 fallback from a Gen2 ×1 observation. USB2 report retrieval, physical training and real Wi-Fi firmware startup remain open. Raw inputs and results are in `followup/rc0-link-readout/verified.json` and `followup/rc0-dual-status-handoff/`.

## Bringing up the USB report route when the I²C adapter arrives late

A pair of ARM64 Linux guests retrieved the sealed Wi-Fi report after running the retained MAX77705 route logic with the original Linux adapter discovery, character device, combined I²C transfers, boot clock and UDC state reads. The gadget guest armed the notification-only timer through the kernel reboot-mode class before starting route observation. A virtual kernel adapter supplied the PMIC identity, mailbox responses and switch state. The existing NCM provisioner alone created and bound the gadget. A separate bench process allowed USB/IP export when the modeled switch held the USB route. The collector authenticated to the NCM interface. This tested software ordering with a digital switch and virtual USB controllers. It did not exercise the handset switch, DWC3 pins or timed hardware return. [Linux I²C userspace interface](https://docs.kernel.org/i2c/dev-interface.html)

| Guest condition | Route and retrieval |
| --- | --- |
| Initially open switch and an eligible cable state | The adapter counted one route packet and one strobe. A later read returned the USB state, the UDC became configured and the collector retrieved all three Wi-Fi samples. The same sequence with an empty virtual PCI port retrieved three endpoint-absent samples. |
| Switch initially routed to USB | The collector retrieved the report with zero route packets. When the PCI producer was delayed, the fixed SSH command returned exit 75 and zero bytes until the completed file became available. |
| Wrong adapter parent or two matching parents | Discovery failed before any bus transfer. A wrong PMIC identity on the correct adapter caused two reads and zero writes. An ineligible charger state also withheld the route packet. |
| Mailbox acknowledged but switch stayed open, or acknowledgement timed out | Each case recorded one attempt. The subsequent read returned open and no USB report was retrieved. The report existed on the gadget and the collector could still reach it over the separate test network by ICMP. |
| Switch held USB but the virtual interconnect remained disconnected | The route readback succeeded while the UDC stayed unattached. No report reached the collector. The missing reboot-mode provider in a separate case withheld both route work and report startup. |
| Virtual gadget unbound during the final pre-read | The virtual UDC changed to its default state. The original state check and a comparator checking gadget ownership both withheld the route packet. |

The single discovery attempt has an ordering dependency. With the adapter published four seconds late and the switch initially open, the actor had already finished with no matching adapter. No bus transfers followed publication and the local report remained inaccessible. A comparison started PCI sampling independently and waited for one matching adapter parent and character node before its first bus access. The counters still showed zero reads and writes at admission. The original discovery and route logic then completed once, and the collector retrieved the report. An adapter with the wrong parent and an adapter appearing beyond the wait both produced zero bus transactions. With the switch initially routed, the collector could retrieve a report even though the route actor had missed the delayed adapter. Report delivery alone cannot show that the actor ran successfully.

### What makes the GENI adapter available

The six earlier physical route builds and the Wi-Fi board package match on the selected GENI wrapper and I²C node properties. The retained I²C driver, GENI core, i2c-dev and SM8450 clock driver sources compared byte-for-byte. The Wi-Fi kernel builds GENI and i2c-dev in; GPI DMA is modular and the report archive contains no GPI DMA module. The board selects the wrap0 S5 clock. Its driver frequency table includes both 19.2 and 32 MHz. The board wrapper has no serial-engine firmware filename and its I²C node has no output-frequency property.

Separate QEMU boots ran the actual GENI wrapper and I²C platform drivers from the Wi-Fi kernel and the historical route kernel. Their registers were backed by reserved *guest* RAM; no PMIC or bus completion was emulated in these boots. For both kernels, preset I²C protocol, FIFO mode, nonzero FIFO depth and a 19.2 MHz source produced the adapter and its character node. Zero depth, a protocol requiring firmware with no filename, and FIFO-disabled mode with no DMA channel each prevented registration. The Wi-Fi kernel also rejected a preset SPI protocol. A missing adapter can therefore mean a permanent probe failure. Extending the userspace wait only helped the late-publication case.

The FYG8 stock DT selects the downstream driver, carries `qcom,shared` and omits its vendor-specific frequency setting. Both stock kernel traces explicitly report the multi-execution-environment configuration, 400 kHz and a successful probe for this controller. One also records deferred probing and a later retry. In the shipped ARM64 driver, the property lookup sets the flag and logs that configuration. A transfer branch clears the same flag outside one controller mode. The Samsung base source identifies the clearing branch as non-GSI. Neither that configuration log nor successful PMIC transactions identify the transfer mode. A search for the driver's two mode messages found neither in 24 archive members representing 13 distinct contents.

The mainline driver defaults to 100 kHz with the packaged DT. Four guest runs confirmed that changing the intended output to 400 kHz, or changing the source between 19.2 and 32 MHz, programmed the corresponding divider and SCL counters on the first virtual read. A 64 MHz-only source and unsupported 300 kHz output failed probe and left the register words zero. The four admitted reads timed out without receiving bytes from the simulated bus. The register values establish the requested timing, not an SCL waveform or measured throughput on the handset.

The receipt in `followup/rc0-route-composition/verified.json` covers 26 completed two-kernel comparisons, nine authenticated downloads, nine GENI probe comparisons and six timing cases. Initial bench attempts exposed a virtual adapter that rejected the DMA-safe flag added by Linux i2c-dev and an unsupported 24 MHz virtual source clock. The corrected adapter handled the kernel's actual message flags. The retained header-only Wi-Fi image still has no route actor. No handset image was built or booted for this composition. The original Carbon session returned a quota error on turn 62 and supplied no review of these results.

## In-band Wi-Fi interrupts on stock and the mainline station driver

**The stock handset delivered Wi-Fi interrupts through the GICv3 ITS.** Four completed unprivileged D0 observations bracketed the same FYG8 boot. The PCI endpoint had the stock `pcieh` driver and one numeric entry in its `msi_irqs` directory. The shell could list that entry but could not read its mode. Looking up that exact IRQ in `/proc/interrupts` joined it to the `ITS-MSI` chip, an edge trigger and the exact `dhdpcie:0000:01:00.0` action. The sum across eight CPU columns went from **27,691 to 27,695** over a three-second interval. An earlier three-second pair was flat at 27,684. No traffic was generated for either measurement. The increase identifies activity on the Wi-Fi endpoint vector. Its source inside the radio and the payload of any firmware reply remain unmeasured. The separate stock WLAN_HOST_WAKE GPIO registration describes a different IRQ.

One intermediate read exited early because the host had expanded a newline inside the Android awk program. Its raw failure is retained. A host fixture checked the corrected parser before a fresh bounded observation. The successful reads each had their own target and boot brackets. No other target received a command. Fifteen distinct retained stock log contents contained neither the exact PCI IRQ action nor the driver's formatted method line. The live observations supplied evidence those archives lacked.

The shipped DHD module initializes `enable_msi` to one. Its single-vector request selects PCI MSI. A negative allocation result frees the vector and clears the method before IRQ registration. Execution of the stock ARM64 predicate with the boot log's BCM4389 and PCIe core revision 72 returned true. Revision 14 returned false, revision 15 returned true, and BCM4385 at revision 72 returned false. The stock method branch skips the mailbox cause read on MSI. For the other method, a zero cause takes the early exit. Samsung's corresponding source attributes the skipped read to firmware clearing the status. Neither the binary nor the IRQ counter measures when the running firmware clears it.

### Interrupt translation before firmware handling

The selected stock RC0 maps requester 0x100 to ITS DeviceID 0x5981 over a range of 0x20. Its separately named local MSI controller is disabled. The candidate mainline board uses the same first endpoint ID with a range of one and a requester mask of 0xff00. In the ARM64 test guest the PCI device sends requester 0x100. The following comparisons changed the Linux device-tree mapping on the virtual host. The physical Samsung controller's requester translation was outside the model. QEMU obtains the incoming ID from the transaction attributes. [QEMU 10.2.1 ITS implementation](https://github.com/qemu/qemu/blob/v10.2.1/hw/intc/arm_gicv3_its.c)

| ARM64 guest condition | Observed delivery |
| --- | --- |
| Matching endpoint ID, including a changed root-port ID | 52 hard IRQs, 52 threaded callbacks, 38 CLM blocks |
| Linux installed the endpoint translation for 0x5981, virtual endpoint sent 0x100 | The ITS received the write and rejected the unregistered sender. The driver registered MSI, received zero callbacks and timed out on its first query |
| Matching mapping, silent endpoint | No endpoint write and zero callbacks |
| Linux issued one software ITS INT for 0x5981 with one reply already pending | One hard IRQ and one threaded callback. Further commands timed out. The same control worked with endpoint MSI transmission suppressed |
| MSI and a legacy pin offered, MSI domain absent | Linux used the legacy pin. When MSI allocation succeeded with a mismatched incoming ID, the driver stayed on MSI despite the pin |

The software INT cases distinguish an installed ITS mapping from successful delivery by the endpoint. One fixture exceeded its finish-observer deadline. A follow-up kept observing through the final protocol error, released the registered resources and recorded the terminal marker. Neither the mapping mismatch on QEMU nor the software INT gives grounds to change the g0q board mapping.

### A delivered vector can still lose a firmware reply

The packaged brcmfmac driver reads the mailbox cause in both its hard and threaded interrupt handlers. With the same station module and a working MSI route, changing only when the virtual firmware cleared the cause gave two failures. Clearing before the first read lost the first reply. Clearing between the two reads also stopped initialization before a wiphy appeared. Both peers had queued the first command's response and issued one MSI.

A private comparator let a zero-cause MSI wake the message-ring consumer on BCM4389 g0q. Inspecting the setup sequence found that the PCI state becomes UP before protocol attachment. The revised comparator enables that behavior only at bus preinit, after protocol attachment, and withdraws it at the existing completion-quiesce step before IRQ synchronization. The existing nonzero-cause and shared legacy-pin paths remain in use. The following tests ran the revised module with the same firmware, board data and userspace as the packaged baseline.

| Virtual peer and driver input | Result |
| --- | --- |
| MSI cause cleared before the first read or between the two reads | Both cases completed all 38 CLM blocks, association to the modeled peer and 64 verified UDP round trips, with 29,216 payload bytes in each direction |
| Ordinary persistent cause, or an extra empty vector followed by genuine ring completions | Both completed the same station test |
| One MSI on the first query with no completion posted | The ITS received one write. Zero CLM blocks, no wiphy and zero UDP packets |
| Shared legacy pin with a cleared cause | Zero CLM blocks and no wiphy |
| Shared legacy pin with a pending cause and proper level reassertion | Both the packaged and revised drivers completed 64 UDP round trips |

The first legacy-pin station fixture omitted level reassertion on unmask. It stalled after eight or ten firmware commands. Restoring that behavior allowed the unchanged packaged driver to complete. The peer supplies the firmware's ring responses in these tests. The physical BCM4389 supplied none of those responses to mainline. The positive station cases disconnected, unbound the driver, removed the wiphy and unloaded the modules. Deployment of the comparator remains open pending evidence of real cause timing and power-management behavior. A message-ring drain alone does not acknowledge a legacy mailbox power event.

### Station service after a failed system suspend

Ten more ARM64 boots exercised Linux system suspend with the full station driver. Each guest associated and verified 64 UDP exchanges before requesting `freeze`. The packaged driver and the comparator sent the legacy D3 mailbox request. The model answered in the advertised device-to-host mailbox word and sent a notification, or deliberately left the request unanswered. Both ordinary-status and zero-status notifications left the posted acknowledgement word unread. The kernel reported a D3 timeout and returned from system suspend with an error. The BCM4389 register table used here sets the legacy function-interrupt mask to zero. Kicking the data-ring consumer did not consume the separate mailbox word. These cases implement a legacy-word peer. They do not establish that the physical revision-7 firmware uses that channel.

An immediate application retry failed. The station had disconnected during the suspend attempt. Repeating the scan and join restored association. The first rejoin fixture restarted its UDP payload serial at zero while its independent peer expected 64. The corrected second client sent serials 64 through 127, preserving the peer's checks. Three independent guests then recovered all 64 responses after the failed suspend, including the case with an unanswered power request. Each guest transferred 58,432 payload bytes in each direction across the two sessions and reached clean driver removal. Actual sleep residency, spontaneous reconnection, ring-based D3 acknowledgement in this packaged driver and physical radio power behavior remain open.

The receipt in `followup/rc0-its-delivery/verified.json` binds 46 guest cases, the stock module branch checks, the corrected host builds, the compared archives and the physical D0 records. Carbon has not reviewed this unit. Its original conversation remains selected for the next review after the provider quota reset.

## Negotiated sleep, authenticated reconnection and the handset wake line

**The full station driver completed Linux system suspend and reconnected to a WPA2 test AP on both modeled firmware mailbox routes.** The retained station package used for comparison still times out. The successor is a private ARM64 research build. The radio and AP are modeled and a separate QEMU-only module requests system wake during the noirq phase. The measurements cover the firmware-message exchange, Linux suspend/resume callbacks and subsequent network service. Physical sleep residency and the circuit that wakes the phone remain open.

### Which acknowledgement did the driver consume?

An ARM64 instruction emulator ran the FYG8 DHD module's shared-header selection and the downstream send branch against the same memory field. At shared revisions 6 and 7, clearing bit 25 selected the control-ring sender. Setting it selected the mailbox-word reader on the outgoing path. Revision 5 selected the word path with either bit value. Within the two stock bugreports and the retained startup inventory, 51 distinct contents matched the driver or power-management search filters. Common D3 request and acknowledgement strings occurred in 45 and 43 contents respectively. The revision and route-specific strings sought here did not occur. The live FYG8 revision remains bounded to 6 or 7 and its bit 25 remains unknown.

On the ring path, the full Linux station sent a 40-byte type 0x23 request and received a 24-byte type 0x24 device completion. The comparator accepted the acknowledgement only on the expected control-completion ring while a request was pending. A missing reply, a late reply, a response with nonzero completion status, and unrelated data each failed to authorize hot return. After a timeout a second system suspend did not submit another ring request. A software wake at noirq fired only when the system advanced that far. The legacy-word comparator checks the dedicated MSI and the selected g0q firmware mode, reads the device-to-host word during the pending transition and clears a matching D3 acknowledgement. That branch sent a separate D0 word on hot return. Delivering the answer over the opposite channel failed in both directions.

| Full-station ARM64 test | What happened |
| --- | --- |
| Ring reply with ordinary MSI status, or with the status cleared before or between handler reads | Suspend returned zero, the guest issued host-ready on hot resume and the station completed fresh traffic |
| Word reply with ordinary or pre-cleared MSI status | The guest consumed and cleared the word, issued D0 and host-ready, and completed fresh traffic |
| Two consecutive cycles, with revisions 6 and 7 and chip or host DMA indices | Each of six guests completed 192 checked UDP round trips across three association periods. The peer checked 87,648 payload bytes in each direction per guest. The revision-6 data completion slots were 16/32 bytes and the revision-7 slots were 24/40 bytes for TX/RX respectively |
| Previous packaged module against the same workload | Both freeze requests failed in each of two guests. Explicit reconnection still recovered the 192 round trips. Packet recovery by itself would have hidden both suspend failures |

The first experimental modules inherited the earlier link-control comparison tree. Its reset code differs from the retained scoped station package. The successor restores that package's exact BCM4389-scoped reset implementation and removes the experimental PM prints. Four two-cycle guests repeated the positive result with those exact module bytes, and two negative guests retained the late and wrong-channel refusals. The rebuilt private overlay also reproduced the loaded text and read-only-data sections of both modules. Both Debian RAM package variants booted independently. The ordinary bundle contains no test wake module and reported zero wiphys without a virtual radio. The receipt is `followup/station-ring-sleep/verified.json`; the replayable source overlay and RAM bundles are under `followup/station-sleep-package/`.

### WPA2 after the kernel returns

A real Debian supplicant and hostapd ran in a QEMU guest with the full station driver and an independent AP network namespace. Before suspend, they completed WPA2-PSK/CCMP, verified 64 UDP round trips, completed a group rekey and verified another 64. Both wireless devices shared the guest's system power management. In the initial word-route run Linux completed its hot return. Hostapd reported ENABLED, the AP fixture delivered no second association to hostapd and the station stayed ASSOCIATED through the observation window. The later instrumented control recorded cfg80211 stopping the AP fixture during the suspend sequence. In a later AP-control case the kernel refused system suspend with error −16 before either D3 request appeared. Neither failure establishes a radio wake failure. Two earlier launches stopped before the PM test because the copied UDP executables lost their execute bits. Their logs are retained independently.

Configuring only the virtual AP to stay available through guest suspend and forwarding station departure to it gave a fresh second connection on both mailbox routes. The same supplicant process reconnected without a station-side reconnect command. The AP authorized the station a second time, a fresh pairwise key comparison matched, and all 64 additional application round trips succeeded. A separate guest recovered after restarting the AP service following hot return. The medium transports modeled Ethernet and EAPOL frames inside QEMU. These results do not measure over-air delivery or a successful connection to an external AP.

### The separate physical host-wake signal

Two bounded unprivileged stock D0 invocations bracketed the same FYG8 boot. Both found exactly one `dhdpcie_host_wake` GPIO level interrupt and the PCI function's separate edge-triggered ITS-MSI interrupt. The kernel reported GPIO hardware line **185**, the line named by the selected stock device tree. Its cumulative count increased from **2,442 to 2,447** between the two observations. Over the same span the matched PCI vector increased from **28,284 to 28,303**. Within each three-second sample pair both counters were flat. The shell could not obtain `pm_wakeup_irq`. These are observed IRQ deliveries on stock, without an attribution of a particular system wake. Only the selected S22+ received commands.

The mainline SM8450 pinctrl table maps GPIO 185 to power-domain-controller input 112. The board DT connects TLMM's wakeup parent to that PDC and its range translates input 112 to GIC SPI index 627. This is a static mapping. The port's OF helper returns on PCI before its SDIO-only out-of-band IRQ setup, and its PCI path checks the endpoint's PME capability. The mainline kernel has yet to demonstrate registration, wake enable and a wake event on the separate board GPIO. The guest noirq wake used above cannot establish any of those three facts. Original-session Carbon review of this unit remains pending after the provider quota response.

## Delivering board host-wake through a bound PCI station

**The g0q PCI station can now use a separate GPIO interrupt to return from Linux system suspend in the ARM64 bench.** With wake enabled, a peripheral alarm returned the sleeping guest, the same WPA2 supplicant reconnected and the application verified another 64 UDP exchanges. With wake disabled, the alarm still fired but the guest remained asleep until a separate reference interrupt. Both cases eventually restored traffic, so traffic after resume alone would have missed the wake-policy difference.

### From TLMM to the GIC

The guest ran the actual SM8450 pinctrl, Qualcomm PDC and GICv3 drivers. The TLMM and PDC register windows were backed by reserved guest RAM. With the exact board ranges Linux registered TLMM 185 → PDC 112 → GIC INTID 659 (SPI 627). The virtual GIC distributor reported 288 interrupt IDs in total. This configuration establishes the software mapping. Registration and successful wake enable did not demonstrate delivery on INTID 659.

A control changed the PDC parent SPI to one supplied by the virtual GIC. A pulse at that input during suspend returned the guest and incremented the GPIO consumer's count once. Disabling wake, selecting GPIO 187, or omitting the PDC parent prevented that pulse from waking the guest. A separate armed input then returned it. Reserving GPIO 185 prevented the consumer from acquiring it. Presetting the virtual PDC version to 3.2 selected a different enable register and also delivered the wake. These controls exercised Linux IRQ routing using QEMU's virtual interrupt inputs. Actual TLMM/PDC electrical forwarding, PDC version and deep-power retention on g0q remain unmeasured. A separate incomplete PDC-range fixture terminated before its observation marker and supplied no mapping result. [QEMU interrupt-input test interface](https://www.qemu.org/docs/master/devel/testing/qtest.html#setting-interrupt-level)

### Keeping PCI data interrupts separate from host-wake

Describing the GPIO as the endpoint's first named interrupt initially seemed sufficient. In the guest the PCI OF parser also selected that same entry for legacy INTx. With only a legacy pin available, the normal data IRQ registration failed before the first firmware command. A separate initial virtual bridge fixture lacked a correct INTx map and failed even without the GPIO consumer. Installing the correct bridge map restored the previous package's legacy data path. The first named interrupt still collided with the data path when both used it.

The research overlay gives the PCI function its ordinary INTA mapping and supplies the wake line through a separate active-high GPIO descriptor. The driver claims that input on the matching g0q BCM4389 endpoint and arms it only for an admitted system suspend when device wake is enabled. The first reported assertion masks the level IRQ. Resume and removal release the corresponding enable or registration. Device-tree application and a normal ARM64 Linux OF parse of the retained board properties resolved INTA to GIC SPI 149, the alternate pin to SPI 150 and the wake descriptor to TLMM 185. The existing brcmfmac board binding does not specify this new PCI GPIO property or this PCI compatible. Both files are H0 research inputs. [Driver patch](../../workspace/public/src/mainline/s22plus_wifi_h0/g0q-pcie-host-wake.patch) · [Board overlay](../../workspace/public/src/mainline/s22plus_wifi_h0/g0q-pcie-host-wake.dts)

The selected stock board describes pull-down and 2 mA for GPIO 185. Its WLAN glue references the group using a singular `pinctrl-name` property. With the emulated pin initially set to pull-up and 12 mA, acquiring the GPIO left those two settings in place. Selecting an explicit Linux default pinctrl state changed both fields to pull-down and 2 mA. A singular name and an unused named state each left the original fields intact. All four guests could exchange traffic and wake because the virtual interrupt source operates independently of analog bias. The published H0 overlay explicitly selects the board's declared settings. The Android shell could not read the pin configuration, so the applied stock electrical state is unknown.

### What woke the station guest?

For the station tests an emulated PL031 generated an alarm on its own interrupt output. The harness programmed a future alarm and sampled its raw and masked status. QEMU's RTC output was connected at the GIC side of the test mapping for PDC input 112. It supplied no radio packet or electrical GPIO transition. A separate reference input was available when the alarm did not return the guest. The reference module observed the noirq and resume phases; it did not initiate a wake from its PM callback.

| Full station test | Result |
| --- | --- |
| Separate wake GPIO plus PCI MSI, with a ring or word D3 acknowledgement | Two alarm-driven returns, two counted GPIO interrupts, zero reference interrupts and 192 checked UDP round trips per guest |
| Separate wake GPIO plus legacy INTx for station data | The data IRQ remained on the virtual PCI pin, the wake IRQ remained on GPIO 185, and the same two-cycle network test passed |
| Wake policy disabled | The alarm asserted on both cycles. Both needed the reference input. Network service recovered after each reference wake |
| Assert the alarm before suspend and hold it through admission | The final handler reported the already-asserted source as a hard wake event. Linux returned an error before the noirq observer on the first cycle, completed a later alarm-driven suspend, and delivered all 192 checked round trips. The early result held with and without a userspace wakeup-count handshake |
| Missing descriptor, opposite declared polarity, or missing station firmware | No wiphy; the guest confirmed no bound driver and no remaining host-wake IRQ action |
| WPA2 with an available virtual AP, on each D3 route | The alarm returned the guest, hostapd authorized a second connection and a fresh pairwise key comparison matched. All 64 post-resume UDP exchanges succeeded. The disabled-policy control required its reference wake before achieving the same application result |

An earlier dedicated-IRQ comparator allowed many handler entries while one modeled level remained asserted. The final driver counted one IRQ per awake transition in the two-cycle tests. The shipped FYG8 DHD hard handler calls its interrupt control with zero before waking its thread. The stock thread also contains separate runtime bus-wake and wakeup-source calls. Its IRQ count cannot identify a unique system wake. In a fresh D0, the unprivileged stock shell could read neither of the two last-wake interfaces. A separate D0 could not read the two selected pinctrl debugfs files. Both measurements verified the target and boot before and after, and no other target received a command.

The receipt `followup/host-wake-pdc/verified.json` covers 51 completed guest results, the separate incomplete control, published sources, rebuilt modules, and stock reads. The prior scoped sleep-package overlay is the base of the small driver patch. The full replayed source overlay and both Debian RAM smoke-test packages are under `followup/station-host-wake-package/`. The ordinary package still runs a QEMU-only registration stage. It is not a handset boot qualification. Physical mainline enumeration, the radio's actual wake assertion, and firmware wake-filter programming while maintaining an association remain open. Same-session Carbon review is pending after its quota response.

## Staying associated through sleep and checking packet-triggered wake

The packaged g0q station stayed associated through an ARM64 Linux system suspend when the station and virtual AP both requested WoWLAN. The supplicant recorded one connection across the sleep, the AP and endpoint retained authorization, and 64 fresh UDP round trips succeeded after resume. The earlier configuration exercised a disconnect followed by a second association. Both configurations had previously completed the four-way handshake and a group rekey.

The station used Debian `iw` to install a four-byte pattern at Ethernet offset 14 with one wildcard. A separate endpoint process decoded the mask, offset and pattern from the driver's actual firmware control-ring request. After the guest entered its sleep stage, the endpoint evaluated two 64-byte Ethernet fixtures. They differed in one significant byte. The first left the guest asleep, and the second matched. The runner asserted the board wake route through the virtual RTC only after the peer published a match. The station's nl80211 listener received pattern index zero. A guest with the same board GPIO and peer protocol but no advertised PCI D3hot PME got no firmware WoWLAN feature query and could not configure the trigger. Retained stock PCI enumeration reports D3hot PME on this endpoint. Linux documents station configuration, bus wake and the resume notification as separate steps. [Linux Wireless WoWLAN documentation](https://wireless.docs.kernel.org/en/latest/en/users/documentation/wowlan.html)

| Firmware response or fixture | Packaged station | Private g0q comparator |
| --- | --- | --- |
| One accepted pattern and a matching frame | Woke through the board GPIO and reported index 0 | Same result |
| Pattern addition or activation rejected | Entered sleep, missed the matching frame and needed the reference interrupt. Userspace received an unspecified reason | First suspend returned an error, cleared filter state and restored the prior power mode. The same authenticated station succeeded on a second suspend after the peer accepted the request |
| Firmware rejected clearing the old indication or setting the trigger mask | Unchecked in the source | The rejection reached the caller. Cleanup and a successful same-boot retry were observed for each case |
| Two patterns installed, only the second matched | The original report path returned index 0 on both D3 transports in the setup-checked comparator | The attribution change preserved wake and association and reported an unspecified reason on both transports. A single installed pattern still reported 0 |

The two-pattern peer recorded index 1 independently. The firmware reply supplied the NET cause bit and no index. The vendor wake-indication declaration also contains only a PCI wake indication and firmware cause bits. The private comparator retains multi-pattern wake capability and withholds an ambiguous index on the primary g0q station. The setup error change was exercised for pattern requests without network-detect offload. Persistent cleanup failures, GTK rekey or loss during sleep, and longer association retention remain unmeasured.

The shipped FYG8 DHD ELF has a distinct ordinary packet-filter path. Its enable routine calls the packet-filter offload helper, which calls the firmware ioctl transport. Of 40 byte-distinct retained kernel inputs, 16 contained the explicit filter-value message, all with value zero (28 occurrences). Across 396 distinct inputs from the retained kernel set and two bug reports, the search found no literal `wowl_pattern`, `wowl_activate` or `wowl_wakeind`. These observations show the stock disable path ran. They leave the retail radio's acceptance of the Linux wake commands open.

The private receipt `followup/wake-filter/verified.json` binds 15 completed guest cases. Three earlier fixture runs had published PCI capabilities out of order and the station failed to bind. Their logs are separate from the 15. The stock observations reuse archived inputs. The AP and supplicant ran in different network namespaces in the same guest. The radio response, sleeping frame comparison and electrical wake were modeled. An independently running AP that transmits or rekeys while the station sleeps, retail firmware behavior and physical mainline RC0 enumeration are still open. The Carbon review request is queued for the original conversation.

## An independently running AP during station sleep

The station and AP now run in separate ARM64 QEMU processes, each with its own Linux kernel, userspace and memory. Debian hostapd controls the AP and wpa_supplicant controls the packaged PCI station. An AP userspace socket sent real UDP through the AP kernel while the station kernel remained in its measured sleep stage. Both machines used an isolated userspace radio model. The AP's clock and WPA retransmission timer continued to run while the station slept.

| Observation | Result |
| --- | --- |
| AP sent two 74-byte Ethernet frames during sleep | The station's programmed payload mask ignored the first frame and matched the second. On both D3 transports the subsequent board pulse counted one GPIO wake and zero reference interrupts. The same association carried 64 checked UDP round trips before sleep and 64 after resume. |
| AP sent the matching frame, but the runner withheld the board pulse | The station stayed in its sleep stage for a further 1.4 seconds. A reference interrupt woke it. The GPIO count stayed zero, yet nl80211 still reported pattern 0. A remembered match alone cannot identify the system wake source. |
| AP sent only the nonmatching frame | The reference interrupt woke the station. The firmware model reported no cause, and nl80211 returned an unspecified reason. |
| AP began a group key exchange before a prompt packet wake | The model saw a group EAPOL-Key message during sleep. After resume, hostapd completed its rekey, the two virtual drivers agreed on the new group key, and UDP passed on the original association. |
| Station remained asleep during the group exchange | Four group-key messages arrived. During the ten-second observation the AP removed authorization. After reference wake the supplicant still reported `COMPLETED` and one connection. On the AP fixture that propagates deletion to the data path, the station's first UDP request timed out while an AP receiver was listening. Explicit disconnect and reconnect established a second authorized association with 64 successful round trips. |

The AP-side deletion trace gave reason 16 for the group-key handshake timeout. The first long run measured loss of AP authorization without testing packet delivery. The AP fixture's earlier delete callback returned success without closing the modeled data port. A revised callback closed the port for the identified station and recorded the dropped frame. One original test observer expected a receive error, while the UDP application actually timed out in poll. Its incomplete run is retained separately from the completed recovery trial. A different initial timing trial returned before a GPIO interrupt was counted. The positive GPIO observations above use the later runs which preserved the asserted level through interrupt service.

**Group key wake reporting.** With GTK capability advertised, the real supplicant sent a 40-byte rekey offload payload to the firmware control ring. The bench recorded its length and acceptance. The model could then return a standalone GTK failure cause on receipt of an AP group-key frame. The old packaged driver returned an unspecified nl80211 reason for that bit. The rebuilt g0q station reported GTK rekey failure on both D3 transports. Rejecting provisioning or disabling that trigger produced no modeled GTK event. The AP completed the key exchange after an independently induced resume in those controls. The model supplied the offload failure. This test measures host provisioning, notification and userspace recovery. It leaves retail in-radio GTK execution and cryptography unmeasured. [Linux wireless documentation on WoWLAN and group rekeying](https://wireless.docs.kernel.org/en/latest/en/users/documentation/wowlan.html)

The rebuilt package also exercised combined causes. With one requested pattern the endpoint reported a packet match and GTK failure, and nl80211 reported both with index 0. With two patterns, only the second matched and nl80211 reported GTK failure alone. With a stale GTK bit that userspace never requested and an ambiguous pattern index, Linux reported an unspecified reason. Four filter-setup rejection cases still returned an error and restored the prior power mode before a successful retry. A peer that rejected key provisioning could still enter suspend with a GTK trigger requested. The appropriate behavior when the radio itself owns authentication remains open.

**FYG8 stock evidence.** The shipped DHD module contains a 32-byte WoWLAN descriptor referenced by `wl_cfg80211_attach`. It declares the ANY flag, eight patterns, lengths 1–255 and maximum offset 255. Neither GTK flag is set. In its compiled cfg80211 operations table, nine neighboring callback relocations independently place `set_rekey_data` at offset 592 using the Samsung base header. The slot contains eight zero bytes and has no relocation. The corresponding function in vendor source is conditional on `GTK_OFFLOAD_SUPPORT`. This establishes the shipped static table. Other internal firmware or Android key-management paths remain unmeasured. A search of 396 distinct retained kernel and bug-report inputs found no matching runtime group-key trace or explicit GTK offload command.

The [connected wake patch](../../workspace/public/src/mainline/s22plus_wifi_h0/g0q-connected-wake.patch) applies to the preceding host-wake station source. The cumulative overlay replay checked 82 source inputs and rebuilt both ARM64 modules. Both Debian RAM bundles completed their registration smoke stage. The private receipt `followup/independent-ap/verified.json` binds 21 terminal two-guest runs, including the early timing observation, and six single-guest package controls. The AP sent network traffic independently. The peer still modeled the sleeping radio, and the virtual RTC supplied the board level. Delivery of the triggering datagram to a station application, physical RC0 enumeration, retained power and over-the-air operation remain open. This unit used retained stock data and performed no handset action. Review in the original Carbon conversation is pending.

## Does the waking datagram reach the station socket?

In 15 two-kernel trials a station application kept one IPv4 UDP socket bound across sleep. The AP transmitted distinct 64-byte payloads before sleep, during sleep and after resume. Each payload carried a fresh per-run tag, a message ID and a byte pattern. The receiver checked the AP source and all 64 bytes, recorded order and continued receiving for 600 ms after the post-resume message. Every completed trial also completed 64 checked UDP round trips before sleep and 64 after resume on the original WPA2 association.

| Modeled radio behavior | Wake notification and IRQ | Station application |
| --- | --- | --- |
| Matched the AP datagram and retained only its cause | Pattern 0, one board GPIO interrupt | Received both awake controls. The triggering datagram never arrived during the observation. |
| Retained the matching Ethernet frame and published an ordinary RX completion on host-ready or during the resume cause query | Pattern 0, one GPIO interrupt | Received the original 64 bytes once before the later control. When the AP sent two different matching datagrams, both arrived once in order. |
| Published the RX completion during the sleep stage before the board pulse | The host still observed the sleep stage before pulsing the board GPIO. The station subsequently reported pattern 0. | Received the original datagram. The socket observation alone does not timestamp the kernel's first consumption of the completion. |
| Retained a matching frame, withheld the GPIO, then resumed by reference interrupt | Zero GPIO interrupts, one reference interrupt. With the firmware cause present, nl80211 reported pattern 0. With the cause cleared, it reported an unspecified reason. | Received the triggering datagram in both cases. |
| AP sent only the nonmatching datagram during sleep | Unspecified cause on reference wake | Received the awake controls. The nonmatching datagram did not arrive. |

The RX completion and the nl80211 notification carried different information. With the Broadcom wake flag `0x08` set in a completion, the station could deliver the UDP payload while nl80211 supplied neither an 802.3/802.11 packet nor a packet-length attribute. Conversely, the pattern notification could be present when the radio model discarded the frame. The kernel's notification encoder adds optional packet attributes when the driver provides the corresponding data. [Linux cfg80211 API](https://docs.kernel.org/driver-api/80211/cfg80211.html)

The same packaged ARM64 station module received a buffered packet with 32-byte RX/16-byte TX completion slots for shared revision 6 and 40-byte RX/24-byte TX slots for revision 7. With shared RX offset 8 and descriptor offset zero, the socket received the original bytes. With shared offset 8 and an explicit descriptor offset of 16, two retained packets reached the socket intact. The firmware replies, buffered frames and electrical board pulse were supplied by the virtual endpoint and RTC. These are port compatibility observations. FYG8 radio retention depth, publication time, negotiated offset and per-packet flag on a handset remain open.

**Stock FYG8.** The shipped DHD RX completion handler tests bit 3 of the common flags byte. A bounded ARM64 instruction run used its extracted code, the two relocated debug-level reads and synthetic packet/counter storage. Flags 0 and `0x80` left the counter unchanged. Flags `0x08` and `0x88` incremented it once, with the same request ID reaching the common continuation in all four cases. The counter records a marked completion before the later packet-ID and delivery handling. The search of 396 distinct retained kernel and bug-report inputs found no matching marked-RX log, counter dump or shared-offset message.

Two unprivileged D0 reads bracketed the same boot of the exact FYG8 phone. The bound PCI function had its expected driver and interrupt action. The first three one-second-spaced samples could read the PCI and GPIO interrupt counts but could not read the wlan0 statistics via sysfs. In the second invocation `/proc/net/dev` exposed 17,448 cumulative RX packets and 8,116,954 bytes on wlan0. Those totals and both interrupt counts were steady across that interval. The stock handset received no test traffic or suspend request, and no other device received a command. These totals do not identify a wake-tagged packet or a receiving application.

The receipt `followup/waking-datagram/verified.json` binds the 15 corrected two-kernel trials, both stock D0 observations, the archived search and the ELF counter test. An early endpoint fixture accidentally incremented the ordinary RX-post sequence counter when publishing a retained frame. Its partial runs were preserved. The corrected fixture maintained the original sequence and all 15 runs finished with clean control-ring accounting. No station driver change was needed for these cases.

## Device nodes and the original enumeration report image

The retained g0q report RAM archive contains a static `/dev/null`. Its observer used that node to decide whether to mount devtmpfs. During an actual SysV guest boot the observer skipped the mount. A delayed virtual GENI adapter then appeared under `/sys/class/i2c-dev`, while its character node was missing from `/dev`. The unmodified route discovery logic could not open the adapter. It sent zero route packets and the host could not retrieve the report while the modeled switch remained open. The report itself had already been sealed. Earlier route fixtures had mounted devtmpfs to obtain a serial console, covering up this startup dependency.

The [report producer](../../workspace/public/src/mainline/s22plus_wifi_h0/rc0_report/produce) now reads the process mount table after mounting procfs. It mounts devtmpfs on an unmounted device directory and preserves an existing mount at or below `/dev`. Only the producer changed among the 98 members of the new report archive. The retained kernel enables both `DEVTMPFS` and `DEVTMPFS_MOUNT`; the Kconfig help explicitly excludes initramfs startup from the latter's automatic mount behavior.

| ARM64 boot condition | Observation |
| --- | --- |
| Retained producer, matching digital adapter and available NCM service | Sysfs published one adapter. Its character node was absent, the virtual switch received no route packet and the collector saw no USB export. |
| Same producer, fixture explicitly mounted devtmpfs | The character node appeared. The unchanged route logic sent one route packet and one strobe, read back the USB switch setting and the collector authenticated and downloaded the sealed report. |
| Updated producer, initially unmounted `/dev` | The new producer had mounted devtmpfs before adapter registration. The route actor found the character node as soon as the adapter appeared. One packet and one strobe led to an authenticated download. |
| Devtmpfs already mounted | Its mount ID was unchanged. The adapter, route and download succeeded. |
| Existing tmpfs at `/dev` or an existing submount at `/dev/shm` | Each retained its original mount ID. No dynamic character node was supplied in these controls, and route work stayed inactive. |
| Different adapter parent or charger-only input | The corrected startup still produced zero route packets and zero strobes. The collector could reach the independent underlay but could not retrieve the report. |

**Archive and transport fidelity.** The original kernel and all 98 original RAM members ran unchanged in one group of tests. A separate appended archive supplied the virtual hardware helpers and a SysV `.tab` entry; its member names did not overlap the retained archive. Another comparison supplied those helpers in a test kernel's built-in initramfs and passed the original external RAM archive byte-for-byte as the only `-initrd`. The same test kernel also booted the corrected external archive. In all positive cases the original Debian PID 1 started the observer and provisioner from their own inittab. The report was already sealed when the virtual USB controller appeared. The unmodified provisioner bound its configured name and the independently booted collector retrieved a matching same-boot file digest over NCM. The bench supplied the name `a600000.usb` on its USB/IP controller. A different controller name, a closed modeled route and a wrong SSH host key each prevented retrieval. [SysVinit supplementary inittab implementation](https://raw.githubusercontent.com/slicer69/sysvinit/main/src/init.c)

The exact report selector matters. With a generic PCI host at the ordinary QEMU location, an independent sysfs read saw the virtual Broadcom function. All three observations in the transferred report correctly said `host_unobserved`, the same result as the empty-bus control. Placing an unbound platform device at the expected RC0 path changed the report to `host_unbound`. Moving the actual generic PCI controller there changed it to `host_driver_mismatch`; the independent read still saw the endpoint. These tests show that an authentic download or a Broadcom device elsewhere in sysfs does not establish a working g0q RC0.

**Stock and loader evidence.** On the exact stock phone, a fresh same-boot D0 read observed tmpfs at `/dev`, a bound `994000.i2c` platform controller and one adapter child. The unprivileged read did not establish an i2c-dev class link or character node. Both archived bug reports identify `SM-S906N/g0q/S906NKSS7FYG8` and both embedded Android kernel configurations disable `I2C_CHARDEV` and `DEVTMPFS`. The mainline report kernel builds i2c-dev and devtmpfs in. The D0 read made no bus transaction, and no other phone received a command.

The successor H0 loader embeds the original kernel and board DT and the corrected RAM archive. The emulator checked the actual kernel and initramfs bytes at handoff, and the exception-level checks reached the kernel at EL1 and EL2 and rejected EL3. The packaged archive contains neither the bench route actor nor a timed return actor. An outer boot image and a handset run were not produced. The private receipts are `followup/rc0-retained-ram-transport/verified.json` and `followup/rc0-devnodes-handoff/verified.json`. They bind 22 completed guest pairs, 14 authenticated reports, the same-boot stock read and the offline loader checks. The initial invisible serial observer and an older virtual adapter that rejected the kernel's DMA-safe message flag were excluded from those counts. Physical RC0 enumeration, switch routing and recovery under this Wi-Fi image remain open.

### Which I²C mode carried the earlier handset route?

**Seven earlier mainline handset captures contain a successful MAX77705 transaction.** Each historical decoder accepted the raw response against its own request nonce, observer and expected loader DT. The seven different responses each report PMIC ID 0x15, revision low bits 2, one route write and a successful readback of USB switch value 9. The transferred artifacts and closed runs trace to one historical kernel. It built GENI and i2c-dev in, configured GPI as a module and had no kernel modules in any of the seven RAM archives. Both the input and expected loader DT in every run disable the DMA controller referenced by both GENI channels. The GPI-only driver branch requires those channels before exposing the adapter. Together these facts identify the working historical branch as FIFO/SE-DMA. The captures do not distinguish FIFO from per-transfer SE-DMA within that branch.

The report kernel is a different binary. Its I²C and GPI driver source files match the historical sources. All 34 properties of the wrapper, bus and DMA controller match across the historical input DTs, expected loader DTs and current report DT. This establishes which path has handset precedent. A new Wi-Fi boot can still differ in clock, power or device initialization.

**Stock D0 provides an independent check.** On the exact FYG8 boot, the GENI controller and its separate GPI supplier were both bound. The dedicated controller action on GIC interrupt 638 accumulated 3,770,890, 3,770,890 and 3,771,878 interrupts across eight CPUs in three samples. In the shipped I²C module the direct IRQ starts disabled. Of the three mode values evaluated against its ARM64 resume code, only mode 1 reaches the enable call. The driver's mode selection maps that value to FIFO/SE-DMA. This supports the same mode family under stock Android. The counter does not identify a particular PMIC transaction, measure the bus frequency or establish that the GPI supplier transferred data.

**Linux guest comparisons.** The actual report kernel drove a virtual serial engine through its normal register and GIC interfaces. Three i2c-dev tests returned the expected bytes, surfaced a first-address NACK as ENXIO, and surfaced a silent first transaction as ETIMEDOUT. Both failure cases completed the next two requests. Two independent Linux guests then exercised the report path with the corrected SysV RAM plus a bench-only route actor, a digital MAX77705 peer and USB/IP.

| Peer and controller configuration | Observed result |
| --- | --- |
| Default 100 kHz or configured 400 kHz, 19.2 MHz virtual source | Linux programmed divider/high/low/cycle values of 7/10/12/26 or 2/5/11/22 respectively. In each case the peer saw one packet and one strobe, held USB value 9, and the collector authenticated and retrieved the report. |
| Charger or unexpected PMIC ID | Zero route packets or strobes. The management connection remained live and the collector saw no NCM export. |
| Switch acknowledged but stayed open, or withheld write acknowledgement | One packet and strobe each. Readback stayed at 63 and neither case exported NCM. |
| GPI-only mode | With the supplier disabled or the module absent, no adapter appeared. With both present, the real GPI driver still needed successful event/channel allocation and start. A register peer acknowledging all five commands allowed registration. A silent event or an incorrect event state prevented it. |
| FIFO with the GPI provider loaded | The I²C adapter appeared without a GPI command. |

The paired reports matched the producer's local digest and boot identity. All three RC0 samples in each report said `host_unobserved` on the virtual machine. The route fixture substitutes its virtual controller address, and its transport export follows modeled switch state. The GPI register peer tested channel setup only. The archive for a prospective handset still lacks both route and return actors. The historical results give no reason to enable GPI or change the board clock solely to recover the report. Private evidence in `followup/rc0-route-gpi/verified.json` covers the seven re-decoded captures, two same-boot stock observations, twelve adapter controls, three FIFO tests and six guest pairs. An incomplete additional GPI control is excluded.

### Does the retrieved report depend on timer admission?

The actual reboot-mode driver enumerates the DT properties in order and appends each mode to the list exposed by sysfs. The historical recovery actor compares the complete class-file bytes, including newline and trailing NUL. Reversing the order of three mode properties while keeping all six property values the same changed the class file from “recovery bootloader download” to “download bootloader recovery”. The class device and its platform driver were bound in both cases. The order that the actor expects is present in all six historical route-timer input DTs, all six expected loader DTs, and the latest report tree after both simulated loader entry paths. Comparing property dictionaries alone missed this distinction. The existing handset DT already has the expected order.

Five guest boots combined the corrected report producer, the Linux reboot-mode class, a virtual NVMEM provider, the real GENI FIFO driver and the independently collected USB/IP report. The comparator delayed the readiness step by six seconds. The recovery code used its original boot-time thresholds and IPC handshake. Its terminal operation emitted a serial notice. The named virtual UDC and PMIC route were bench components.

| SysV startup | Readiness condition | Result |
| --- | --- | --- |
| Report and NCM start after admission | Matching property order | No sealed report before admission. The actor routed USB, the collector verified all three report samples and the timer emitted its notice at 555.004 s. |
| Report and NCM start independently | Matching order | The producer sealed the report before admission. The collector downloaded it and the timer later emitted its notice at 555.004 s. |
| Report and NCM start after admission | Reversed order or absent NVMEM provider | The timer refused admission. No report, UDC or PMIC bus command appeared during observation. |
| Report and NCM start independently | Reversed order | The timer refused admission. The actor still routed USB. The collector authenticated and retrieved the sealed report. |

A retrieved report alone is therefore insufficient evidence that the return timer was armed. The three delivered reports each matched the local boot identity and full sealed-file digest. All three reported an unobserved RC0 host in the VM. The combined RAM archives are bench-only. The original report archive still has no return actor, and a timer notice cannot establish handset recovery. Receipts are in `followup/rc0-route-timer-fifo/verified.json`.

### Which address does the station publish on attachment?

The retail and ES10 FYG8 NVRAMs each contain the same globally administered unicast address. Its bytes differ from the one template that the retained upstream brcmfmac code replaces. The shipped Samsung driver's ARM64 generator requests six random bytes, clears the multicast and local bits, then sets the local bit. Both exact-build stock bug reports record the generator running. Across them and the retained kernel logs the search found ten distinct timestamps with the generation message. The addresses in those records were masked. The messages establish generation, without identifying the on-air address, per-network policy, factory address or firmware source.

Two builds of the g0q Linux station ran the following four inputs independently. The second used the current wake-datagram station archive with a diagnostic init supplement. Its driver, firmware and board file were unchanged. The virtual firmware supplied the initial address on the ordinary `cur_etheraddr` exchange. The evidence records equality, address type and firmware acknowledgement. It omits address bytes.

| Firmware reply on attachment | Result in both builds |
| --- | --- |
| Address from the retail board file | Linux published that address as permanent; the peer saw one read and zero address writes. |
| Distinct synthetic locally administered address | Linux kept the returned address, also classified as permanent; the peer saw zero writes. Here “permanent” is the netdev assignment type. |
| The one template recognized by brcmfmac | Linux requested a distinct locally administered unicast address. When the peer accepted it, the netdev reported random assignment. |
| Same recognized template, peer refused replacement | The attempted replacement reached the peer. No station wiphy was observed in the guest's five-second wait. |

These tests identify a conditional difference that matters if the retail radio returns the shared board-file entry. They do not establish that the radio actually does so. A mainline physical observation can distinguish the cases using the assignment type and an equality result without collecting the address. A driver change or duplication claim would require that evidence. Private receipts are in `followup/station-address/verified.json`.

### Station address policy during WPA2 association

A second Linux machine ran Debian hostapd and recorded its authorized station. The station ran the current brcmfmac package and Debian wpa_supplicant. The virtual radio honored address changes on the normal firmware control ring. At each scan and join request it recorded whether its selected address had changed. Station and AP independently calculated an equality token using the per-run bench secret. Each of the four successful pairs agreed on the associated address, and the outgoing EAPOL frames used that same address on the station ring.

| Debian station policy | Firmware address at scan request | Firmware address at join | Authenticated traffic |
| --- | --- | --- | --- |
| Permanent for both stages | Initial | Initial | 64 checked UDP round trips |
| Randomize only for association | Initial | Changed at join | 64 checked UDP round trips |
| Randomize only before association | Changed before scan | Restored initial address | 64 checked UDP round trips |
| Randomize at both stages | Changed before scan | Kept the scan address on this association | 64 checked UDP round trips |

With the virtual firmware refusing the requested change, association-only policy reached the scan request but never issued the join during the observation. Pre-association-only policy stopped before the scan request. The guest allowed about twelve seconds to observe authentication in both negative cases. Data and management traffic stayed inside the isolated model. The peer measured its configured address at scan time. It did not emit or capture over-the-air probe requests. The initial synthetic address was already locally administered, so a changed bit in the first octet alone would have missed these distinctions. Receipts from the six independent guest pairs are in `followup/station-address/association/v2/verified.json`.

### Can Debian load the station from the PCI device event?

**The PCI alias works. The default RAM kernel then misses the WCC supplier.** Previous station guests inserted five modules explicitly. This comparison booted the current station package with Debian's ARM64 udev 257.13 and kmod 34.2. The authentic Debian driver rule received the kernel's PCI modalias and invoked the built-in kmod loader. It resolved brcmfmac and its dependencies. The private baseline kernel sets `CONFIG_MODPROBE_PATH=""`. Firmware attachment then requested the separate WCC module by name, got −2, and left the function unbound with no wiphy. The rule and the firmware vendor request are two distinct module-loading paths.

| Guest condition | Observable result |
| --- | --- |
| Coldplug of an enumerated endpoint or an actual later kernel add after virtual PCI rediscovery | Both exposed the same working alias. With the empty kernel helper both loaded the core and missed WCC. With Debian modprobe selected as the guest kernel helper both loaded WCC, bound the function and created the wiphy. |
| Debian driver rule masked | No station module on either discovery path, even with the indexed files and the kernel helper available. |
| Vendor module file missing from the module directory | The alias still resolved the core. The working helper could not supply WCC and no wiphy appeared. |
| Explicit named WCC load, or a Debian post-softdep to load WCC | Both produced a bound station with the empty helper in their observed startup order. These runs do not establish every firmware/module scheduling order. |
| Port and original floor modules with the same name and vermagic | With the port under `updates/`, Debian's default index selected it and the endpoint bound. With the floor under `updates/`, or a search directive giving its kernel directory priority, the selected floor module lacked the 4441 alias. No station module loaded. Debian modinfo independently verified the selected paths and byte digests. |
| Compressed modules | The kernel build's file-based Zstandard command produced modules that Debian indexed and loaded. A separate pipe-compressed control lacked a frame content size. Debian depmod reported decompression errors and the PCI alias lookup failed before udev startup. |

Two additional guest pairs completed WPA2 and 64 checked bidirectional UDP exchanges each through this normal loader path. One used the file-compressed modules and a coldplug event. The other used live kernel PCI rediscovery. The archived driver binaries and retail firmware remained unchanged. All interfaces, driver loads, helper settings and PCI rediscovery in this unit belonged to isolated guests.

In two limited observations after an initial attachment failure, adding WCC or setting the helper and then repeating the udev event left the function unbound. An explicit virtual driver probe made the driver symlink appear, but no wiphy appeared in the following five-second observation. The earlier failed attachment logged a kernel warning during cleanup. These runs give no recovery result for the phone. Private receipts in `followup/debian-autoload/verified.json` cover 15 completed boots, the compression control, the two limited observations and four independent Debian module-index resolutions. The retained signed Debian release, ARM64 package index and udev package hash were checked before use.

### Does the original Debian init and boot script start the station?

The closed ML069 handset run carried a 31-member archive with Debian init. Its archive and the current 98-member header-only Wi-Fi report archive contain neither the station modules and firmware nor the Debian module loader and udev rule. The previous station test archive contained the modules and firmware and started its guest under BusyBox. A successful test of the latter cannot establish the init system or installed contents of either handset archive.

A guest comparator now runs the byte-identical ML069 Debian SysV init at `/usr/sbin/init` as PID 1. The station boot service observed that executable's digest, parent PID 1 and a shared PID namespace in every counted boot. The module-loader configuration completed WPA2 and 64 verified UDP round trips on coldplug and on late kernel PCI rediscovery. The same startup with an empty helper and no vendor-loading rule again loaded the core without the WCC supplier. The clock and device access in these cases belong to the guests.

The separate retained Debian bootstrap filesystem used for host tests contains `kmod` and the `initscripts` 3.14-4 startup entry `S02udev`. Its dpkg status lacks the udev package and the daemon executable is absent. Four further guests invoked that exact startup script under SysV init with the Debian dash shell and package binaries. The script generated its normal subsystem and device events.

| Boot fixture | Script exit | Daemon and station |
| --- | --- | --- |
| Daemon package absent | 0 | No daemon, station module or wiphy. The script exits early when its daemon path is not executable. |
| Daemon present, kernel helper empty | 0 | The daemon started. Coldplug loaded the station core but not WCC, and the function remained unbound. |
| Daemon present, Debian modprobe available to the kernel | 0 | WCC loaded, the function bound and the station completed WPA2 and 64 checked UDP round trips. |
| Daemon present, helper empty, WCC post-softdep declared | 0 | The observed loader order supplied WCC. The station completed WPA2 and 64 checked UDP round trips. |

Two bench construction details affected the result. The kernel forces `rdinit=/init`, so changing the QEMU command line alone still ran BusyBox as PID 1. Packaging the original init symlink and declaring its parent directories before their files reached the real Debian executable. A subsequent BusyBox-shell pilot selected its own start-stop-daemon applet, which rejected `--notify-await`. The four distro-script cases above used Debian's dash, start-stop-daemon and mountpoint. The signed packages supplied the daemon and rules in the positive guest. No package was installed on the handset or its persistent Debian filesystem. The private receipts are `followup/debian-autoload/inventory.json` and `followup/debian-autoload/sysv-verified.json`.

### Integrated report archive and the original Carbon review

**Turn 63 completed in the original Carbon conversation.** The reviewer challenged overall closure and placed an integrated driverless report archive first. The review response, conversation binding, brief digest, and before/after provider usage records were checked locally. Four details affect how its conclusions can be used.

- The original report RAM and its successor both contain 98 members. The successor already carries the corrected devtmpfs producer. The two missing actors were the USB route and timed return.
- The seven historical transfers constrain the controller to the FIFO/SE-DMA branch. They contain no bus frequency measurement or per-message FIFO/SE-DMA selection, and they used a different mainline kernel.
- The shared board address became the station address when the model returned it. Retail firmware returning that value on an unprovisioned handset remains an open condition. The working WCC post-softdep likewise demonstrates one startup ordering.
- A retained test directly contradicts a general claim that GTK provisioning rejection must abort connected suspend. The exact same station module received −23 on `gtk_key_info`, later received success on `wowl_activate`, and entered its measured guest sleep stage. It reported no GTK wake in that control and checked 64 UDP round trips after an independently induced resume. The shipped Android driver lacks the GTK cfg80211 callback. Retail firmware's response under mainline remains unknown.

The same-session correction request on turn 64 returned a quota error and no review text. The provider reported a reset in 92 h 41 m 42 s. This records the local counterevidence without claiming the reviewer accepted it. The private review receipt is `followup/rc0-merged-stage/review-check.json`.

**One standalone H0 base now owns workload admission.** Starting from the corrected 98-member RAM, the comparison changes only `etc/inittab` among existing members and adds three executables: the startup script, a notification-only timer and a virtual MAX77705 route actor. The resulting 101-member base contains the original report producer, NCM service and GPIO/QMP observer bytes. It checks for the designated virtual machine and model. The ten-member bench supplement sets up virtual devices and observes output. Its entries are disjoint from the base. The base alone launches the report, service and route actor.

| Same H0 base | Measured result |
| --- | --- |
| Normal timer admission and immediate adapter | The real GENI driver completed the PMIC transactions, the peer held USB value 9 and the other guest retrieved the sealed three-sample report. The timer emitted one notice at 555.008 s of guest boot time. |
| Adapter initially disabled; published five seconds after route discovery began | The base waited for the correct parent and character node. It found the adapter on poll 49, routed USB once and delivered a complete report. |
| No designated VM marker, missing readiness provider, or reversed mode order | Three separate boots refused admission. No sealed report or UDC appeared, the QMP platform driver remained unregistered and the PMIC peer saw zero commands. These observations cover the workload and instruments used here; they do not measure every built-in device's early boot activity. |
| Charger-only peer or permanently absent adapter | The producer sealed its report locally. Neither case routed USB. The collector saw a live management connection and no NCM export. In the absent-adapter case the base reported that bounded discovery had expired. |

The two downloads matched their producer boot identity and digest. Each reported `host_unobserved` in all three samples on QEMU. The new H0 loader embeds the same kernel and board DT as the earlier report loader and the exact 101-member base. The two simulated loader entry locations reached the correct kernel and initramfs bytes, a missing FDT was rejected, EL1/EL2 handoff and EL3 rejection were checked, and the projected boot envelope fit. The route actor uses a virtual controller binding and the timer produces a notice. No outer boot image, real board route, hardware reset or physical Wi-Fi observation resulted. The private receipts are `followup/rc0-merged-stage/verified.json` and `followup/rc0-merged-handoff/verified.json`.

### Can the PCI report wake the bridge it observes?

**Three matching samples can each contain a separate bridge resume.** In an ARM64 guest with an unbound endpoint, Linux reported the upstream port as runtime-suspended before and after each of the three samples. Between those markers the kernel traced the port going through RESUMING, ACTIVE, SUSPENDING and SUSPENDED. The reported PCI power state stayed at D0 at the markers. These are Linux runtime-PM transitions in the guest. Electrical link state and handset rail voltage were not measured.

The measurement used the kernel, BusyBox, report producer and header observer from the 101-member archive. A bench wrapper bracketed each observer invocation with kernel trace markers and selected the QEMU host for the positive controls. The original board selector was retained as a negative control. The archived BusyBox requested exactly four bytes for its identity read in a separate syscall trace. The kernel's PCI sysfs implementation obtains a runtime-PM reference to the parent for endpoint configuration, current speed and current width. A resume *request* can succeed while the parent is already active. Only a separate transition to ACTIVE was counted as a resume. [Linux PCI sysfs interfaces](https://docs.kernel.org/PCI/sysfs-pci.html) · [Linux runtime power management](https://docs.kernel.org/power/runtime_pm.html)

| Observation in the guest | Parent resume requests per sample | Transitions to ACTIVE per sample |
| --- | ---: | ---: |
| Original header observer, modeled Broadcom ID and PM capability, autosuspend allowed | 3 | 1 |
| Same header observer with an already active parent on the reference endpoint | 3 | 0 |
| H0 comparator omitting the two link-speed and width reads | 1 | 1 |
| Optional FLR and Link Status readers together, modeled Broadcom ID and PM capability | 21 | 2 |
| Exact g0q host selector on the generic QEMU host | 0 | 0 |

Five field-isolation boots explain the baseline count. Reading the endpoint's cached vendor, device and class produced zero parent resume requests. Its live configuration header, current speed and current width produced one each. Without the additional PM capability, the optional FLR and Link Status readers each added eight parent requests on that peer. With the additional capability, each added nine. Both optional readers and the original report resolved the same modeled device. The optional readers' larger counts come from distinct configuration reads; the counts depend on the capability chain and the transitions depend on runtime timing.

Fifteen sealed reports passed the completeness and boot-identity check, with 45 separately bracketed samples. The reduced-read comparator retained both live IDs and reported speed and width as unknown. The wrong host produced `host_unobserved`; an empty virtual root produced `endpoint_unobserved`. No handset action was taken for this unit. The two earlier FYG8 archives advertise endpoint PME from D0, D1, D2, D3hot and D3cold, but the prior unprivileged D0 observation could not read either device's runtime status. Neither establishes the state of RC0 just before a future mainline read. The next handset question remains whether both IDs respond on the correct path during the sample. The trace and report receipts are in `followup/rc0-header-read-footprint/verified.json`.

### Does the RC0 address depend on probe order?

**The retained Wi-Fi board fixes RC0 at domain 0.** Its host bus range starts at 0, its root port has device/function 0, and the port's child bus range begins at 1. RC1 has domain 1 and is disabled. These properties survived both tested loader placements. The two FYG8 stock archives independently record the Qualcomm root at `0000:00:00.0` and the Broadcom endpoint at `0000:01:00.0`. The Linux device-tree binding defines the host's fixed domain property. [PCI host bridge binding](https://raw.githubusercontent.com/devicetree-org/dt-schema/main/dtschema/schemas/pci/pci-host-bridge.yaml)

There is also a software source for secondary bus 1. The Qualcomm driver calls DesignWare host initialization, which sets up the root complex before calling the PCI core to scan it. The bus-number instruction sequence in the linked kernel was matched byte-for-byte to the retained Wi-Fi Image. Executing the register arithmetic with five input words gave the same primary, secondary and subordinate bus values of 0, 1 and 255. It preserved the high latency-timer byte. The recorded read and write both targeted the four-byte DBI register at offset 0x18. This offline check supplied the read value and stopped at the write call. It verifies the programmed value, while actual register acceptance on a Wi-Fi handset boot remains open.

A separate ARM64 fixture used Linux's PCI core, generic domain allocator and bridge emulation. Its virtual platform driver was deliberately distinguishable from Qualcomm's. The archived board selector recognized that difference. Changing only the expected driver argument for the fixture exercised the real report logic at the exact OF path, PCI addresses, classes and IDs.

| Comparison | Result |
| --- | --- |
| Both hosts use the board's explicit domains, with either host probed first | The Wi-Fi function appeared at `0000:01:00.0` both times. Without either domain property, reversing the probe order moved it to domain 1. An otherwise disabled host with a declared domain 0 also reserved that number against dynamic allocation. |
| Two active hosts claim domain 0 | The first host registered. The second got −28 from host registration. When RC0 was second, the report returned `host_unbound`. |
| Emulated bridge initially reports secondary bus 5 | With the QEMU generic host active, its global bus-reassignment flag caused Linux to renumber it to 1. With that unrelated host disabled, Linux kept bus 5. The independent inventory found the Broadcom ID there and the calibrated selector returned `other_topology`. A cleared bridge register instead led to bus 1 in both conditions. |
| Endpoint OF node compared against the published host-wake description | The matching node followed device/function 0 even on secondary bus 5. Changing only the bus byte in its DT `reg` still matched; changing the slot did not. A disabled child node remained associated with the enumerated modeled function on this kernel. Removing the hardware response yielded `endpoint_unobserved` despite the node's presence. |

The 98-member board archive and its 101-member successor use a board DT without the optional Wi-Fi endpoint node. Applying the published wake overlay to that DT reproduced the tested endpoint address and wake properties. The OF tests measured node association only. They did not exercise GPIO wake or a station driver. Across all 24 boots the unchanged selector never accepted the modeled platform driver. The address evidence supports keeping the exact selector for the first handset experiment. An unexpected address would warrant checking the actual root bus registers and domain ownership before interpreting it as radio absence. The private receipt is `followup/rc0-bus-address/verified.json`.

### Can the endpoint appear after all three samples?

**A complete report with three `endpoint_unobserved` samples can precede successful enumeration on the same boot.** The retained kernel ran its normal PCI scan against a virtual root that exposed Configuration Request Retry Status (RRS). Linux enabled the advertised visibility bit. The fixture returned the reserved vendor ID until the modeled radio was ready. The early report used the original producer, sample interval and observer, with only the expected platform driver changed for the modeled host. Tests with the board's original selector continued to reject that driver.

| Endpoint response or observation order in the guest | Result |
| --- | --- |
| Valid ID from the first read | All three samples returned matching root and endpoint headers. |
| Retry status until 1.45 s into the modeled host probe | The first two samples saw no endpoint. The third matched both headers. |
| Retry status until 4.5 s | The report sealed with three misses. On a later retry, 8.687 s into that probe, Linux read the valid ID and registered the endpoint. Starting the producer after the same scan finished yielded three matches. |
| Successful read containing all ones, or host returning device-not-found | Linux made one initial ID read. The unchanged report showed no endpoint even after model readiness. A fresh virtual rescan then registered it and live headers matched. With visibility omitted, the fixture's all-ones response behaved the same way. |
| Retry status throughout the scan budget | The kernel made 17 ID reads and logged that it gave up after 65,535 ms of requested waits. The fixture measured 69.287 s to the final ID read. The report was already sealed. |

A bounded netlink listener checked a kernel-originated PCI add event against the expected ID, class, slot and complete host-relative path. In the late case it saw registration after the report sealed. Starting the listener after an already completed registration produced no replay. A different expected path rejected the event; the listener counted one candidate and zero matches. The listener issued no config read or rescan. The separate follow-up header read measures whether the function responded after the event. Linux's generic scanning implementation distinguishes the reserved RRS vendor value from an empty configuration response. [Linux PCI scan source](https://raw.githubusercontent.com/torvalds/linux/master/drivers/pci/probe.c)

Six further runs used independent Linux collector and gadget guests, the GENI/MAX77705 fixture, USB/IP NCM and the fixed SSH reader. The calibrated base differs from the 101-member H0 base in the expected platform-driver argument of one member. The synthetic platform used a virtual GPIO provider for reset and for its fixed regulator; its initial placeholder supplier prevented model probe and was excluded. The exact base returned `host_driver_mismatch` even with a kernel add event. In a late calibrated run the collector finished before the add. In another it downloaded the early report, waited for an independently observed add and live header match, and fetched the same file again in a fresh SSH call. Both downloads were byte-identical and contained three misses. Re-reading the sealed file cannot recover a later change in enumeration.

**What stock establishes.** The two FYG8 kernel log sections place the valid root and endpoint ID messages 58.218 and 88.833 ms apart respectively. Neither supplied the RRS capability setting or an endpoint retry message. In the shipped Qualcomm module, the preliminary accessibility diagnostic in `msm_pcie_enable` branches on an all-ones word. Four ARM64 instruction tests sent all ones to its inaccessible branch; the reserved RRS value, zero and the expected device ID took the accessible branch. This concerns that diagnostic only. Neither its wording nor the stock timing establishes that the retail radio returned RRS. No handset access was needed for this unit.

Private receipts in `followup/rc0-ready-scan/verified.json` bind 17 sealed single-guest runs, six coupled guest pairs, the stock archives and the shipped module. The first bridge fixture omitted a valid capability-list layout and never enabled RRS visibility; those pilot boots are excluded. The separate late registration/header observation remains bench-only.

### Retrieving late PCI registration over USB

A second fixed SSH command, `wifi-enumeration-late`, delivered a sealed same-boot record from the Debian guest through USB/IP NCM. The existing `wifi-enumeration` command continued to serve its original file. The private 103-member H0 base starts a finite listener after workload admission. It subscribes to kernel PCI add notifications before checking the cached vendor, device and class under the exact endpoint path. This also covers a device that registered before the listener started. On a match the producer invokes the existing header observer once. Its PCI configuration reads can wake the parent bridge. The follow-up file records the event observation time or cache-check time in guest boot milliseconds. The actual moment of physical link training remains unknown.

| Guest condition | What the independent USB collector received |
| --- | --- |
| Endpoint ready before subscription | Cached identity at 4.301 s and matching live bridge and endpoint IDs. |
| Endpoint becomes ready after the early file seals | The last early sample at 6.54 s still showed no endpoint. Nine requests for the follow-up returned exit 75 with empty output. The tenth returned the kernel add at 37.857 s and the expected live IDs. |
| No endpoint registered within the window | The follow-up recorded 42.001 s elapsed, zero candidate events and no header observation. |
| Modeled host with the board's original driver selector | The cached Broadcom identity was present. The live observer reported `host_driver_mismatch` and left both headers unobserved. |

In these four paired boots the collector fetched the early file again after obtaining the follow-up. It was byte-identical each time. Offline verification matched both downloaded records to the gadget boot ID and checked both digests. A near-miss command name returned exit 64. In a fifth pair a fixture replaced the follow-up's first line with a foreign boot ID before connection. The reader returned exit 65 and zero bytes. The guard-refusal and reversed-readiness boots produced neither a pending nor a published follow-up file at the refusal check. The collector used the same restricted SSH account and a fixed two-command dispatch throughout; only the benchmark supplied the modeled PCI host and route. `followup/rc0-late-receipt/verified.json` binds the two images used for collection, source and raw run records. Times describe these guests. Physical transport, return and mainline Wi-Fi operation are open.

A check against the two FYG8 dumpstates identified the line `config space 0x88 is 0x80080` in each. The BCM4389 stock driver's reset routine reads the **endpoint subsystem control** word at that offset. Bit 13 was clear in both logged words. The stock source checks that bit before requesting a function-level reset and skips initiation if reset is already in progress. The packaged station source issues the reset request before its first subsystem-status poll. The two logs cover the clear-bit path only. This gives a concrete comparison for a station guest entering probe during an existing reset. It also rules out using this stock line as evidence about the root port's retry capability. The joined source and log identities are in `followup/rc0-late-receipt/stock_diag.json`.

### What happens when the station enters probe during a reset?

All nine distinct retained FYG8 startups with a successful function-level reset (FLR), CPU release and subsequent firmware readiness logged `0x80080` at endpoint offset `0x88` and took the reset-inactive branch. The two earlier dumpstates are covered by the expanded comparison. In four instruction-emulator cases the shipped DHD routine ran from its reset-status branch through its first PCI configuration write, with PCI reads and logging state supplied by the bench. With bit 13 clear it read PTM control at `0x208`, called `pci_save_state`, then set the initiate bit in Device Control. Setting only bit 13 skipped both the PTM read and the save. The first write cleared the initiate bit. This held for both initial values of the initiate bit.

The same nine stock startup sequences recorded the power-management setting at both ends. The endpoint Link Control/Status dword changed from `0x10120102` to `0x10120100`, followed by the root changing from `0x3012004a` to `0x30120048`. After FLR success and CPU release, each log showed the root re-enabling L1, 0.995–1.038 s after the FLR success message. The next endpoint read reported L1 already enabled at `0x10120142`. The common-clock configuration bit had also changed since the earlier read. The logs do not identify the writer or the instant the endpoint re-enabled L1. The register fields follow the [Linux PCI definitions](https://github.com/torvalds/linux/blob/master/include/uapi/linux/pci_regs.h).

| Starting state in the virtual endpoint | What the packaged station or comparator actually did |
| --- | --- |
| Reset idle | The packaged station requested one FLR during initial attachment and carried 64 checked UDP round trips. |
| Reset active, endpoint accepts overlapping initiation | The packaged station requested a new FLR before its first reset-status poll and carried traffic. |
| Reset active, overlapping initiation keeps status set | The packaged station polled 200 times, returned a timeout, and issued zero firmware control commands. A private comparator that skipped initiation, issued the clear and polled reached traffic on the same model. When the model also ignored the clear, that comparator timed out. |
| Independent completion after the first probe failed | With the stock endpoint's Link Control word as the initial value, the packaged station left `0x0100` after timeout. A subsequent successful probe and 64 round trips still left `0x0100`. A comparator that checked the active reset before touching ASPM returned busy with `0x0102` intact. After the same independent completion and explicit reprobe it carried traffic with `0x0102`. |

Four additional station/AP pairs used the real Debian SysV PID 1, module autoload, WPA2 and independent UDP applications. All four completed 64 checked exchanges. In the two first-probe failure cases the function remained unbound through a two-second check after the modeled reset cleared. The test then explicitly requested reprobe. Successful traffic alone would have hidden the difference in the endpoint power-management setting.

These are prospective H0 comparisons. The bench chooses how a peer responds to overlapping resets, and the physical evidence collected so far contains only reset-idle starts. The clear-only comparator omits reconstruction of any previously saved PCI or PTM state. Neither comparator has been incorporated into the port. The next driver question is how the kernel and station driver coordinate the root and endpoint ASPM settings across reset and firmware startup. The root-side timing and the actual mainline handset link still need measurement. `followup/rc0-inflight-flr/verified.json` binds ten single-kernel runs, four station/AP pairs and the stock-side checks. Two preliminary reprobe runs were superseded by receipts that explicitly read the still-active status before the model allowed completion.

### Who sets L1, and does the policy file reflect both registers?

**On the retained kernel, the PCI core can enable L1 during device discovery, before the Wi-Fi driver runs. A later endpoint-only write can leave Linux reporting L1 enabled while the endpoint register says disabled.** The Wi-Fi board DT selects `qcom,pcie-sm8450-pcie0`, bound to the Qualcomm 1.9.0 operations. The DesignWare host calls post-init after `pci_host_probe`. The Qualcomm callback requests D0 and all supported link states while walking the devices. Its linked ARM64 code returns zero after the two calls. A successful walk therefore does not establish that the two Link Control words match. The retained Linux sources and image were used for these results. [Linux ASPM source](https://github.com/torvalds/linux/blob/master/drivers/pci/pcie/aspm.c) and [Qualcomm PCIe host source](https://github.com/torvalds/linux/blob/master/drivers/pci/controller/dwc/pcie-qcom.c)

Ten virtual boots used the retained Wi-Fi kernel, its real PCI core, a modeled root and endpoint, and copies of the Qualcomm callback and the packaged station's endpoint ASPM setter. Starting from both controls clear, default policy enabled L1 at the root, then the endpoint, during scanning. Neither a missing capability at either end, an inadequate endpoint latency allowance, nor performance policy yielded that result. Starting with the stock Link Control words and both Slot Clock Configuration bits set, the core also set the common-clock bit missing from the endpoint. Removing the endpoint's slot-clock indication cleared common-clock configuration on both ends. This demonstrates one Linux path capable of changing that bit. The writer in the earlier stock logs remains unidentified.

| Operation in the L1-capable guest | Root L1 bit | Endpoint L1 bit | Endpoint sysfs `link/l1_aspm` |
| --- | --- | --- | --- |
| Default policy after scan | 1 | 1 | 1 |
| Endpoint setter disables ASPM | 1 | 0 | 1 |
| Qualcomm bus walk repeated, followed by an explicit sysfs request for the already-cached on state | 1 | 0 | 1 |
| Explicit off transition in the virtual control | 0 | 0 | 0 |
| Subsequent on transition | 1 | 1 | 1 |

**Packaged station.** Eight station/AP guest pairs ran Debian SysV init, WPA2 and separate UDP applications. The QEMU-only ECAM adapter modeled L1 capability and control at the virtual root and ran the Qualcomm bus callback. An independent radio peer modeled the endpoint registers and firmware replies. In the packaged timeout case, both control words had L1 set before module loading. On failed probe the root remained `0x0042`, the endpoint changed from `0x0142` to `0x0140`, and sysfs still returned 1. Independent reset completion, explicit reprobe, WPA2 and 64 verified UDP round trips left all three observations unchanged. Separate ordinary and early-refusal controls retained L1 at both ends. A root that did not advertise L1 hid the sysfs attribute even though both modeled registers began with their L1 bits set. The register values describe configuration; no test measured electrical residency or energy consumption.

**Retrieving the distinction.** An opt-in [capability reader](../../workspace/public/src/mainline/s22plus_wifi_h0/rc0_report/pcie-flr.c) reads the contiguous 32-bit Link Control/Status field with device-ID checks before and after. When installed as `/usr/libexec/pcie-link-power`, the [observer](../../workspace/public/src/mainline/s22plus_wifi_h0/rc0_report/observe) emits the two port records plus a separate cached L1 value for the matched endpoint. The configuration reads may resume the bridge and the two port reads occur in sequence. In two independent USB/IP NCM boots, the fixed SSH command returned a sealed three-sample report. The calibrated host recorded root ASPM mask 2, endpoint mask 0 and cache 1 in every sample. With the original board driver selector, all optional values were unmeasured. A separate legacy-mode run returned the old Link Status rows without power rows.

**Retail evidence.** The exact FYG8 stock boot image embeds `CONFIG_PCIEASPM=y` and the default policy. Both retained dumpstates' kernel command-line lines lacked an explicit `pcie_aspm` override. One fresh unprivileged D0 on the exact FYG8 Android target found all eight selected PCI identity, ASPM and policy attributes unreadable or absent at the chosen paths. Target and boot identity matched before and after, and no other device received a command. This supplies no current register or policy reading. The separate nine stock startup logs still establish the historical two-port L1 transitions.

Private `followup/rc0-aspm-policy/verified.json` binds the board DT, kernel, module, ten policy boots, eight station/AP pairs, two downloaded reports, stock image and D0 receipt. The first policy-fixture run retained a retrain request bit in its modeled root control and is excluded. The next functional question is whether the station checks sufficient evidence of retained radio state on system resume. The selected Qualcomm host flags unreliable L1-substate context retention; the station resume routine checks a nonzero interrupt-mask register and the earlier firmware sleep acknowledgment.

### Does a successful PCI resume recover the station connection?

**The packaged driver returned success with carrier up even when the remote AP received no application data.** Two independent ARM64 guests first completed WPA2 and 64 checked UDP exchanges. The station entered Linux suspend-to-idle, and the external peer verified that the station remained in the noirq sleep stage while the chosen radio state changed. The AP remained running. A separate virtual interrupt woke the station. The trace captured the PCI bus resume callback for the exact Wi-Fi function and its return code; the next UDP request independently tested service. Linux continues system resume even if an individual resume method reports an error. [Linux device power-management documentation](https://docs.kernel.org/driver-api/pm/types.html)

| Radio state on wake | Result in the paired guests |
| --- | --- |
| Association, keys and rings retained | The earlier package returned zero and carried all 64 post-resume exchanges. Even an all-ones interrupt-mask read passed when the model still serviced the rest of the radio. |
| Association and station keys lost, rings retained | On both tested mailbox routes the earlier package returned zero, kept carrier up and got no UDP reply. Requesting a disconnect and reconnect from the same supplicant restored 64 exchanges. One route supplied a mask of 1 and the other supplied all ones. |
| Shared pointer, ring descriptors and association lost | The package accepted the nonzero mask and issued host-ready. The device resume trace recorded zero, carrier stayed up and the peer received doorbells with no usable rings. UDP timed out. |
| Only the station key state lost | The successor received a successful association query and kept the connection. The peer dropped the station's data until an explicit reconnect installed keys again. The separate AP then verified another pairwise-key match and the station completed 64 exchanges. |

**A scoped port change restores the connection when the firmware confirms the loss.** After connected wake-on-wireless resume, the g0q primary station issues one GET_BSSID query through the existing transaction-checked completion path. A matching firmware result of −17 (not associated) retires the stale host connection and notifies cfg80211. The new branch skips the disassociation command to the already-disconnected radio. On both mailbox routes the same supplicant established its second connection without a reconnect command. The independent AP's in-memory pairwise-key comparison increased from one match to two, with zero mismatches. Both stations then verified all 64 application replies. The AP's authorization flag had remained set during sleep, so that flag alone would have missed the second key installation. [Resume association patch](../../workspace/public/src/mainline/s22plus_wifi_h0/g0q-resume-association.patch)

Normal retained connections kept a single connection. An unrelated firmware error, a response tagged with another command, a stale transaction ID, and a silent control ring did not trigger a disconnect. The change cannot establish association from a silent peer, or key retention from a successful association query. The MCU, its state loss and wireless medium were modeled; the Debian applications, kernel power transition and port module ran in the guests.

**Stock evidence and limits.** The shipped FYG8 DHD PCI driver points to the prepare, complete, suspend and resume table for its runtime-PM build variant. The two retained dumpstates and 40 distinct archived log contents had timestamps for the DHD bus-suspend path, with no named `dhdpcie_pm_resume` callback marker. In the shipped receive-management handler the ARM64 code submits command 23 with a six-byte buffer. An instruction check continued for success and −17 and took the error branch for −23 and −110. This establishes that the vendor distinguishes that firmware status in another caller. It does not establish a retail resume-time query, a missing retail association, or physical recovery on mainline. In the earlier station module, zero alone took the cold-cleanup branch of the mask predicate; 1, 0x10000 and all ones continued to the hot-path checks.

The receipt in `followup/rc0-resume-context/verified.json` binds 23 paired suspend experiments and excludes a pilot that first changed state during the register read at wake. A fresh 82-source replay reproduced the loadable code and read-only data of both successor modules. Both Debian RAM bundles passed their registration smoke boot, and an independent SysV/udev station boot loaded the compressed successor by PCI alias and completed WPA2 with 64 exchanges. The private package is `followup/station-resume-association-package/`. Recovery after the firmware loses the control rings remains open.

### What survives a stock PCI suspend, and when does a station need fresh firmware?

The FYG8 Android archives contain 162 complete runtime suspend/resume cycles. Each has nine ordered markers in one log section, from the radio's D3 acknowledgement through RC0 L2 idle, endpoint reset assertion and release, link initialization and runtime-resume completion. Two BAR dwords and the BAR1 window selector matched at the three recorded sample points in every cycle. In 80 cycles the selector was zero and in 82 it was nonzero. All cycles recorded D0 → D3hot → D0. In five cycles the initial and final PMCSR also differed in the PME Status bit. The snapshots omit the firmware ring contents, endpoint control at 0x88 and PTM control at 0x208.

The shipped ARM64 DHD routine saves the two coherence bits at 0x88 and restores them with a masked update. Executing the shipped instructions against 16 combinations preserved unrelated bits each time. The resume code also writes the saved window selector after restarting the host and before enabling the PCI function. Equal values in the Android log therefore leave open what the radio retained while the link was down.

| Question in two independent ARM64 guests | Measured outcome |
| --- | --- |
| Can those two coherence bits alone matter? | With a peer that required them to service rings, the packaged driver returned success and UDP timed out. A scoped read-modify-write and readback restored traffic on both mailbox routes. A permissive peer delivered all 64 replies with the bits clear. |
| Can the entire system return while the PCI callback fails? | A refused write and an all-ones control read each produced a bus resume error of −5. The system freeze request returned zero in both cases. The station sent no host-ready notification and received no UDP reply. |
| Do the published ring fields establish liveness? | A peer with unchanged descriptors and a matching shared pointer could stop servicing traffic. A peer with only the shared pointer cleared could still deliver 64 replies. Restoring the coherence bits also left a station without data when its rings had been lost. |
| Does reloading the firmware recover a genuinely cleared peer? | With a zero interrupt mask the packaged driver took its existing cold path. With a mask of 1 a private comparator recognized the cleared metadata and selected the same path. Both runs checked the image, parameters, vector and footer on each transfer, registered a second radio and recovered WPA2. |
| Could the extra cold-path test reset a working station? | Yes in the model. Two runs exposed zeros for the same previously valid pointer and all five common-ring records while the peer retained its working routing data. The observation-only driver kept the original station and delivered 64 replies. The comparator reloaded firmware, replaced the interface and required a second association. |

After automatic reprobe and after explicit guest unbind/bind, the original supplicant processed interface removal and replacement and reconnected on its own. The AP confirmed a second key match. The new interface initially lacked its IPv4 address. In both address-unmanaged cases the first UDP attempt failed and restoring only the static address recovered 64 verified round trips.

Three further boots exercised the Debian SysV station with a real udev daemon, the retained Debian ifupdown executable, its unmodified net-device hotplug rule and helper, and a test-only static interface stanza. On both firmware mailbox routes the existing supplicant reconnected, ifupdown restored the address and the first unassisted application test completed all 64 exchanges. In the control the station withdrew `allow-hotplug` after its first successful exchange and before sleep. The udev helper still ran on replacement and WPA2 recovered, but the address was absent until explicitly restored. The retained Debian root's interfaces file sources a directory that was empty in the inspected tree. The successful static profile was supplied by the guest test. DHCP lease renewal and integration into a handset boot remain open.

The receipt `followup/rc0-resume-pci-state/verified.json` binds the 162 cycles, the instruction checks and 28 completed paired-guest experiments. Firmware execution and retention behavior were modeled. The extra cold-path criterion remains a private comparison because identical observations led to opposite traffic results. The handset's mainline RC0 enumeration, firmware retention and post-resume traffic remain open. Same-session Carbon review is queued.

### Does Debian restore a usable network after the radio is replaced?

A SysV Debian station started WPA2 and DHCP on the first network-device add event, then repeated the process after Linux reloaded firmware and published a replacement radio. The same application hostname resolved to a different address after resume. A receiver on the independent AP checked 64 UDP payloads from the first lease and another 64 from the replacement lease. Both destinations were outside the station's local subnet. The AP owned the destination addresses and the gateways in this isolated test.

**Port configuration.** The [ifupdown stanza](../../workspace/public/src/mainline/s22plus_wifi_h0/debian/wlan0) refers to a private runtime supplicant file. The ordinary Debian package's four ifupdown hooks own the supplicant lifecycle. In both mailbox modes, the station used a new supplicant process after replacement and the AP confirmed a second key installation. With a profile present the test exercised udev, ifupdown, wpa_supplicant, udhcpc and its unmodified Debian dispatcher. When the test removed the private profile before sleep, the second firmware transfer still succeeded, but no supplicant, second key match, DHCP exchange or IP address appeared in the observation window. The published stanza contains no credentials. Debian documents the client selection for the DHCP method. [Debian interfaces manual](https://manpages.debian.org/trixie/ifupdown/interfaces.5.en.html)

**Starting from unloaded modules.** Debian's udev PCI coldplug event also started this entire path with no direct station-driver insertion. With the kernel module-helper path empty, an ordinary alias lookup selected the core driver but left the WCC module unloaded and produced no radio. The tested [modprobe configuration](../../workspace/public/src/mainline/s22plus_wifi_h0/debian/g0q-wcc.conf) loaded the WCC module and delivered the named application traffic on both generations. An explicitly configured module helper and a separate pre-dependency comparison also reached the application. The current station modules were compressed with their uncompressed sizes recorded. In two earlier boot controls depmod could not read the stream sizes, the alias lookup failed, and the station stopped before the radio appeared.

| Independent observation | Outcome |
| --- | --- |
| DHCP server changed address pool, gateway and DNS during sleep | The observed Discover, Offer, Request and ACK matched by transaction ID on each firmware generation. The returned kernel selected the new gateway and source address. The AP observed the corresponding source on the payloads. |
| DHCP server absent on return | WPA2 reached COMPLETED with carrier up. The station sent Discover, obtained no address, and its route lookup reported the network unreachable. The resolver file still named the old server. |
| Short lease with the server initially present | After acquiring the replacement lease the station sent another Request and received an ACK without a user command. Once the AP stopped DHCP, requests went unanswered and the station restarted discovery. The address and route disappeared while carrier remained up. The resolver file still named the previous server. |
| Lease and new gateway present, advertised DNS absent | Hostname lookup failed. In the same boot the numerical address of the same service carried all 64 UDP exchanges. With DNS available, the AP separately observed the query from the new station address and its new answer. |

The earlier station RAM archive contains the supplicant executable and omits the ifupdown and DHCP hooks used here. The configuration was exercised in the integrated guest. For the FYG8 handset, both archived Android dumpstates contained an empty DHCP result slot. The original search for contiguous names such as `DHCPREQUEST` missed the spaced format emitted by DHD. One of the retained stock kernel captures contains a transmitted request and a received ACK, as detailed below. A complete four-message DHCP discovery sequence was not established. The physical mainline link and a handset lease remain unmeasured. Coexistence with the USB report path under simultaneous route and resolver changes is also open.

Private `followup/dhcp-reprobe/verified.json` binds 13 complete suspend/reprobe station/AP experiments and three coldplug controls that stopped before association. One DNS fixture boot lacked the service account and stopped during AP initialization. It is excluded from the 16. Same-session Carbon review of these results remains queued.

### Can the USB report survive a Wi-Fi route change?

A Debian station, wireless AP and USB collector ran in separate ARM64 guests. The collector verified the USB parent and CDC-NCM driver and used pinned SSH to fetch the sealed PCI report. The station reloaded the radio firmware, rejoined the AP, and obtained a replacement IPv4 lease, default gateway and DNS server. With separate IPv4 prefixes the new Wi-Fi application endpoint and the USB report were both reachable. During suspend the collector submitted another read while the station remained at its measured sleep stage. Across a successful run the same SSH master served all three reads and the report bytes matched the station's original digest. USB/IP supplied the virtual USB link. [Linux USB/IP architecture](https://docs.kernel.org/usb/usbip_protocol.html)

| Condition | Observed result |
| --- | --- |
| The USB /30 was inside the wireless /24 | The USB report and named off-subnet application both worked. Unbound UDP to the AP's first gateway address followed the USB route. The next gateway address was the USB subnet's broadcast address. The AP received neither set of requests. Binding the same client to wlan0 delivered all 64 replies in each phase. |
| Wireless association returned with no DHCP server | The application could not resolve its destination. The USB collector downloaded the report before, across and after suspend with the same content digest. |
| Separate network namespace for the USB interface and report listener | The unbound application delivered 64 checked exchanges to each gateway and the USB reader kept working. Even when DHCP assigned the station the exact IPv4 address used by the USB listener, the two routing tables chose their respective interfaces. |
| Collector detached its virtual USB device with Wi-Fi up | Its netdev and direct route disappeared and SSH retrieval failed with the underlying virtual link still reachable. During this interval the Wi-Fi AP confirmed application traffic. Reattachment produced a new USB device number and netdev index and recovered the same report from the original listener. |
| A pending SSH channel was refused | One run logged the existing server's one-session limit, returned 255 and delivered zero bytes for the pending read. The original SSH master was still running and the subsequent read succeeded. A separate trial opened a fresh pinned connection for the read initiated during sleep and verified the bytes after wake. |

The optional [report network namespace patch](../../workspace/public/src/mainline/s22plus_wifi_h0/g0q-report-netns.patch) preserves the original USB addresses and collector command. It uses the BusyBox already in the 103-member H0 RAM archive to give the NCM interface and SSH listener a private network namespace. An earlier comparison used Debian iproute2 and a named namespace. In the final candidate, stopping the provisioner stopped the listener, removed the gadget and released the virtual UDC. Wi-Fi then delivered another 64 exchanges. With an invalid SSH server configuration the provisioning process returned 255 and released the gadget, while the station completed its wireless test. Applying the published patch reproduced the single changed member byte-for-byte.

The fixed early and late report commands also worked on the final 103-member base with both early and delayed virtual PCI enumeration. An unchanged sealed report proves successful retrieval of that file. A fresh report identifying the replacement wireless interface and lease is a separate open measurement. The ML028 physical record covers a Debian SSH command on an earlier handset boot. The simultaneous USB/Wi-Fi measurements here use a virtual controller, USB transport and radio. [ML028 physical result](S22PLUS_MAINLINE_ML028_RUN_2026-11-05.md)

Private `followup/wifi-ncm-reprobe/verified.json` binds 12 three-guest trials, one station/AP startup-failure control and four report-archive/collector pairs. A separately retained integration pilot stopped before it recorded station authentication and is excluded. The original Carbon session still has the new results queued.

### What can a collector establish about the station after resume?

The USB collector retrieved separate same-boot records for the replacement network interface and its DHCP configuration. Each observation cycle had its own identifier. When the AP deferred its offer, the collector first received the new interface index and PHY index. At that point the lease command returned 75 with zero bytes. After the independent AP sent an ACK, a second read reported the DHCP client callback and verified the assigned address, default gateway and resolver entries in the station. A server offering the previous address also produced a verified new lease. Raw network addresses and credentials are absent from the exported records.

An awake reprobe exposed a timing error in the first implementation. Firmware and the interface had already been replaced, DHCP had completed, and the AP had checked 64 application exchanges **before** the station entered suspend. Linux's successful-suspend count advanced on the subsequent wake. A collector using the count and the earlier interface snapshot attributed the replacement to the wrong interval. The [ARM64 PM notifier](../../workspace/public/src/mainline/s22plus_wifi_h0/resume_observer/resume_observer.c) recorded the interface present at suspend preparation. Its index disagreed with the armed baseline, so the revised collector withheld the replacement claim. Linux documents the counter as a count of successful suspends. [Linux power sysfs ABI](https://www.kernel.org/doc/Documentation/ABI/testing/sysfs-power)

| Discriminator | Result in the isolated station, AP and collector |
| --- | --- |
| Cold reprobe followed by a retained second cycle in the same boot | On the first cycle the notifier saw the old interface at preparation and no matching interface yet at the post-suspend notification. The observer subsequently saw the new interface and the client accepted a lease. On the second cycle the same interface was present at both notifications and 64 exchanges succeeded. Arming that cycle made the earlier lease receipt unavailable through the current-cycle command. |
| Suspend preparation refused once | Both PM notifications fired, the failure count rose and the success count stayed zero. Both USB commands returned 75 with zero bytes. After a fresh arm and a successful suspend, the collector received the replacement lease. |
| DHCP unavailable or providing incomplete options | With no offer the station sent Discover and the report recorded no matched callback during the window. When an ACK omitted a gateway or DNS option, the report identified the missing setting. The first hook lost a callback on an unset router variable. The corrected hook preserved it and agreed with the AP packet record. A complete lease with an unreachable DNS server still failed the application's hostname lookup. |
| Stale identity, cycle or boot | An old callback copied into the replacement interface's private slot did not qualify. The fixed reader returned 65 and zero bytes for a wrong boot or an older cycle presented in a new cycle's slot. The real board selector applied to the virtual PCI host also withheld a baseline. |
| Virtual USB removed while the station was in confirmed suspend | The collector lost its USB report route. After wake it identified a new USB device number and netdev index, authenticated again, and retrieved the fresh lease report. The gadget retained its original SSH listener. |

**Stock runtime power.** Across 40 retained FYG8 kernel log contents and two Android dumpstates, 106 of 162 complete Wi-Fi runtime-PM cycles contained a printout naming both `usb_notify` and `a600000.ssusb` as active wake sources strictly between RC0 reset assertion and release. The [offline decoder](../../workspace/public/src/mainline/s22plus_wifi_h0/stock_pci_sleep.py) reproduced all 2,617 distinct paired-source samples in those intervals. The 56 other cycles yielded no qualifying sample. The median reset interval there was 0.10 seconds, compared with 59.43 seconds in the sampled cycles. The captures show CPU-side logging during Wi-Fi endpoint suspension. They do not establish system-wide sleep or continuous USB data transfer.

The shipped `usb_notifier_qcom.ko` passes its static notifier profile to the Samsung USB notification layer. Its peripheral wake setting is enabled. ARM64 instruction checks using the profile and three controls verified the conditional wake-source registration, hold and release paths. The shipped DWC3 MSM module also contains controller wake hold and release calls. These paths explain how the names seen in the logs can be active without establishing the cause of any individual wake.

**Board USB return.** The retained Wi-Fi DT selects the Qualcomm DWC3 controller in peripheral mode. In the matching linked kernel, the active gadget suspend path attempts a software disconnect. The resume path can attempt a new connection. With either a modeled core soft-reset timeout inside gadget reconnect or a RUN/STOP timeout, executing the packaged ARM64 instructions returned −110 from `dwc3_gadget_resume` and zero from its device-role caller `dwc3_resume_common`. A separate core-initialization failure propagated −5. The comparisons stubbed hardware operations. A successful system-PM count therefore cannot establish that physical USB report transport returned. The next board-specific discriminator is fresh USB enumeration and authenticated readback after controller resume, including the case where the radio returns first. Initial handset mainline RC0 enumeration is still open.

Private `followup/resume-report/verified.json` binds 21 completed three-guest trials, the archive replay and the ARM64 comparisons. Four incomplete runner trials are recorded separately. The kernel observer ran in QEMU. The original Carbon conversation has the counterexample and the handset evidence queued for review.

## Can RC0 miss an endpoint that finishes training during the final wait?

**Stock timing.** In 162 distinct FYG8 runtime resumes, the interval from the logged RC0 PERST release to “link initialized” ranged from 13.852 to 27.581 ms, with a median of 16.819 ms. The first post-resume endpoint configuration record followed release by 17.124–31.042 ms. In 160 cycles the sampled link state went from Detect.Quiet twice to L0. One cycle included Poll.Active and one had a single Detect.Quiet sample. The offline join matched the release and initialization timestamps and compared duplicated state histories across 40 retained kernel logs and two dumpstates. These measurements describe Android runtime resume. The two previously documented stock cold-start sequences and the unmeasured mainline cold boot are separate populations.

The stock RC0 node leaves the vendor driver's link-check count at 20. Seven instruction-level comparisons of the retained ARM64 PCI driver found a 5.0–5.1 ms sleep request before each poll, with up to 21 polls. The stock success path tests a link indication in ELBI and the root port's data-link-active bit in DBI. The printed LTSSM state comes from a separate field. An L0 label alone could persist for all 21 polls without success. In the confirmation path a later DBI read could change the result in either direction.

**Mainline first scan.** In the selected kernel the common DesignWare wait samples the link ten times, sleeping 90 ms after each low sample. After the last sleep it classifies the LTSSM state. We exercised the linked host initialization and PCI scanner with a virtual root port, the board driver's link-status callback, and an independently timed virtual endpoint. Power, PHY and register access were modeled. The observations below come from QEMU.

| Input at first probe | Linked baseline | One final link-status read |
| --- | --- | --- |
| Endpoint became ready before the tenth sample | Found both device IDs | Found both device IDs |
| Clock-driven transition requested at 900 or 925 ms, observed after sample ten and before classification | Logged L0, returned timeout and unwound before registering the bridge | Found root `17cb:0110` and endpoint `14e4:4441` on the first scan |
| Link stayed in Detect.Quiet or Poll.Active throughout the wait | Registered the root only | Registered the root only |
| Link stayed in Poll.Configuration, or reported L0 with data-link-active clear | Returned timeout before scanning | Returned timeout before scanning |
| A valid link appeared only during classification after the additional read | — | Still timed out |

The [one-line DesignWare comparison patch](../../workspace/public/src/mainline/s22plus_wifi_h0/designware-final-link-sample.patch) adds a read at the end of the existing wait. It adds no sleep. It is an H0 comparator. The stock timings provide no evidence that the handset needs a longer timeout or encounters this final interval. The host fixture counted cleanup callbacks. The actual board driver has no stop-link callback and its deinitialization includes hardware power actions that the fixture did not exercise.

**When the status register is unavailable.** With the model's endpoint absent, the unmodified Qualcomm callback accepted an all-ones Link Status. With the PCIe capability missing, it could also read an unrelated halfword at the zero-based offset and accept its set bit. Both cases could reach PCI scanning without an endpoint. The all-ones case also occurred on the unmodified kernel when presented one sample earlier. A guest-only comparison checking the capability offset and the all-ones value rejected both fixtures and still enumerated the genuinely late endpoint. These inputs were synthetic. A stable hardware link or a functioning station requires stronger evidence than the kernel's link-up message.

**Resume and retrieval.** The real DesignWare resume method returned timeout on the baseline final-interval case and succeeded with the extra read. In a separate Poll.Active control the resume method returned success and the cached endpoint identity survived, while an explicit configuration read returned all ones. A late arrival after the first scan appeared on an explicit guest PCI rescan. Three two-kernel USB/IP and CDC-NCM trials authenticated and retrieved the early and late reports. The unmodified late case reported an unbound host and L0 timeout. The Poll.Active case reported only the root. The modified late case returned both matching headers with an unbound endpoint. The guest event observer saw the matching addition and the collector's later subscription found it already present.

Private `followup/rc0-link-window/verified.json` binds 38 single-guest trials, three paired collector trials, the image identities, the stock module and the replayed patch. The first handset mainline measurement remains the cold-boot RC0 root and endpoint headers. A stock read-only sample can establish the Android state of its own boot. The new results are queued privately for the original Carbon conversation following its turn-64 quota error.

## Can the normal collector distinguish a link message from readable PCI headers?

The three USB trials in the preceding section delivered intact files with matching digests. On replay, the repository's normal completeness checker rejected all three early reports with `incomplete sample sequence`. The bench had appended its training diagnostic *after* the required final `END` record. The earlier digest-only check missed this incompatibility. The corrected [producer](../../workspace/public/src/mainline/s22plus_wifi_h0/rc0_report/produce) places the optional [training summary](../../workspace/public/src/mainline/s22plus_wifi_h0/rc0_report/training-log) before that record. The completeness checker and its required fields are unchanged.

Nine instrumented gadget/collector pairs retrieved three early samples and a separate late report over authenticated USB/IP CDC-NCM. For each pair the early report passed the normal checker with the observed SSH exit status and gadget boot ID. Its full file digest also matched the gadget's local copy. The late report had the same boot ID and passed its separate checksum. Linux exposes cached vendor/device attributes and a separate binary configuration interface in sysfs. The observer reads both. [Linux PCI sysfs documentation](https://docs.kernel.org/PCI/sysfs-pci.html)

| What happened in the virtual PCI host | What arrived over USB |
| --- | --- |
| Link came up in the last wait at initial probe | Baseline reported an unbound host and an L0 timeout. With the additional read, all three samples contained both exact headers and the driverless endpoint. |
| All-ones root Link Status, or a missing PCIe capability with an unrelated bit set | Both controls logged `link_up`. Each returned the expected root header, zero endpoint matches, and no matching addition in the late observation window. |
| Endpoint had enumerated but configuration space was unavailable on resume | The cached device still matched and the late watcher found it at subscription. All three fresh endpoint headers were `ffff:ffff` and all three samples said `headers_unconfirmed`. A second run also captured the resume method returning zero. |
| Endpoint configuration was readable after the final resume wait | Both kernels returned three matching header pairs. The baseline resume method returned −110 and logged an L0 timeout. The comparison returned zero and logged link-up. The fixture counted cleanup operations and kept its configuration peer powered. This establishes that a header read and a successful resume are separate observations. |
| Exact board producer observed a differently named virtual driver | The early and late readers recorded the driver mismatch. The training summary counted zero matching messages, even though the virtual endpoint had enumerated. |

The summary counts only recognized kernel messages for the platform device selected by the RC0 device-tree path and the named driver. It reports the last matching message still visible when read. It takes no new hardware measurement. Two additional ARM64 boots checked the no-host, wrong-driver, empty-history and unreadable-log paths. On the matching host, Linux log access restricted to a privileged reader produced `log=unreadable` for the unprivileged process, and the subsequent privileged read recovered the link message.

The 104-member test archive contains the exact `qcom-pcie` selector and excludes the QEMU supplement. Its SysV startup still requires a virtual machine and the GENI model marker. The linked loader retained the previous board DT and baseline kernel Image. Both emulated load addresses reached kernel entry with the expected archive bytes, the missing-DT control stopped, and the EL1/EL2/EL3 entry checks followed their expected paths. These checks cover loader handoff. The handset's cold-start RC0 headers, radio firmware start and independent USB retrieval remain open. Private `followup/rc0-sealed-training/capture-check.json` binds the received bytes, the controls and the H0 loader.

## What do the stock power-on logs and CLKREQ pin states establish?

The [stock startup decoder](../../workspace/public/src/mainline/s22plus_wifi_h0/stock_link_startup.py) recovered **ten** distinct radio power-on sequences across 40 retained FYG8 kernel logs and two dumpstates. Six also preserved the earlier module-initialization link, L2 idle, power-off and subsequent power-on in one timestamp-ordered log section. The decoder requires the intervening stage prints in order and deduplicates overlapping captures. These stock power-on sequences are separate from the 162 runtime-PM returns.

| Interval between stock software records | Distinct sequences | Observed range |
| --- | ---: | ---: |
| Initial WLAN enable high readback to RC0 reset release | 6 | 207.321–212.697 ms |
| Initial reset release to link initialization | 6 | 16.454–17.681 ms |
| Subsequent WLAN enable high readback to RC0 reset release | 10 | 206.793–212.838 ms |
| Subsequent reset release to link initialization | 10 | 16.409–16.870 ms |
| Subsequent link initialization to function-level reset start | 10 | 0.696–1.132 ms |
| Function-level reset start to its success message | 10 | 76.459–81.306 ms |
| Radio processor release to the firmware version print | 10 | 370.149–379.856 ms |

**The meaning of the L1 substate messages.** Each radio power-on included DHD messages announcing disable and enable of the endpoint's L1 substates. Both call sites in the shipped FYG8 DHD module resolve to a locally defined weak function containing only a return-address signing instruction, its matching authentication and a return. Executing it with either argument produced zero data reads or writes. A separate configuration path in the same module *can* program the settings. Given the advertised capabilities and modeled PCI accessors, the actual ARM64 instructions requested the root change before the endpoint for enable, reversed that order for disable, and skipped writes for already-matching control bits. The stock host driver also calls its own PCI link power-management routine. The startup prints establish when DHD reached the calls. They do not establish when the physical clock stopped or the negotiated substate changed.

**The board's clock-request pin.** The selected stock and prospective mainline trees agree on the default states for PERST (GPIO94) and CLKREQ (GPIO95). Both set CLKREQ to its PCIe function with a pull-up and 2 mA drive strength. All 44 stock base/overlay combinations reproduced the selected board's two pin groups and their references. The stock sleep state shares the PERST group with the default state and switches CLKREQ to GPIO while keeping the pull-up and drive-strength properties. The candidate board has only a default state. On the stock controller's retained ARM64 paths, pinctrl availability and a valid state pointer admitted the sleep or default selection on the examined suspend or resume branches. Neither the stock logs examined here nor the retained unprivileged pinctrl observation supplies a physical pad readback.

Eleven ARM64 guests exercised the mainline SM8450 pin controller over RAM-backed registers through 22 complete suspend/return cycles. A second observer read the virtual controller while the guest was suspended. Declaring the stock sleep state alone kept CLKREQ in PCIe mode. A test consumer explicitly selecting it changed the mux to GPIO and restored PCIe mode on resume. Calling the Linux sleep helper on the default-only tree returned zero and left the mux in PCIe mode. The Qualcomm controller's own suspend path selects its controller-level sleep configuration. The RC0 consumer's sleep state needs a caller. [Linux pin control and power-management interfaces](https://docs.kernel.org/driver-api/pin-control.html)

The stock sleep declaration has no direction property for CLKREQ. With output-enable initially set in the simulated pin, selecting GPIO preserved it, and the mainline driver synchronized the output latch to the sampled input on its first transition to GPIO. With independently seeded input high or low, the resulting latches differed. A comparison with explicit input-enable cleared the output-enable bit in the final snapshot. Reusing the exact stock PERST group in both states also allowed the sampled input to affect its latch on first GPIO selection with output enabled. The RAM model does not couple a pad voltage to its output latch. These observations give no basis to change the cold-boot pin setup or assume the sleep state makes the actual line an input.

Separately, the linked Qualcomm host post-init set the bridge flag for unreliable L1SS resume. The linked PCI context-retention helper then returned false with the firmware-suspend flag clear. It returned true for the otherwise identical bridge without that quirk. This is a platform retention guarantee, independent of the status of any one radio after resume. The examined station module does not import the helper. Neither this flag nor a CLKREQ mux reading establishes firmware loss on a particular transition.

Private `followup/rc0-clkreq-pins/verified.json` binds the board, stock module selections, startup evidence and register comparisons. The cold-boot RC0 header pair and subsequent firmware exchange still require a handset mainline observation.

## Can the station acquire an address when the AP appears after boot?

**Stock Android.** All ten FYG8 radio startups in the preceding section subsequently selected `wlan0` as the primary interface and produced the driver's specific “STA is not associated” result. The latter appeared 0.447–1.432 s after the DHD L1SS enable print. One retained stock D0 capture then continued through a successful association report, the four EAPOL message numbers and a DHCP exchange. The following times are relative to the firmware version print in that same uninterrupted kernel log.

| Later stock observation | Elapsed |
| --- | ---: |
| Selection of `wlan0` as primary | 0.451 s |
| Driver reported no association on its BSS-load query | 0.628 s |
| Received EAPOL M1 | 5.414 s |
| Driver reported successful connection to cfg80211 | 5.452 s |
| Transmitted EAPOL M2, received M3, transmitted M4 | 5.472–5.492 s |
| Transmitted DHCP Request, then received DHCP ACK on `wlan0` | 6.046–6.051 s |

The two transmit entries for the DHCP Request share one packet hash. The second reports the transmit fate as acknowledged. The received DHCP ACK is a separate driver record. This capture supplies no direct readback of an installed IPv4 address, selected route or successful application exchange. The two Android dumpstates each contained six native `interfaceGetCfg(wlan0)` results with an unspecified IPv4 address and zero prefix length. Two results in each archive had the running flag. These snapshots come from separate records and do not establish the address after the observed ACK.

**Debian DHCP startup.** In the original hotplug image, ifupdown selected BusyBox `udhcpc -n`. When three scans completed with no visible AP, the DHCP client exited. The same supplicant subsequently completed WPA2, the independent AP authorized it, and carrier came up. The station still had no DHCP client or IPv4 address 15 seconds later. In another run the AP was already visible at boot but the DHCP server became available only after authentication and the initial retry window. The same failure occurred. Debian's `allow-hotplug` starts configuration when the interface appears. [Debian interfaces manual](https://manpages.debian.org/bookworm/ifupdown/interfaces.5.en.html)

The tested BusyBox image now uses the [udhcpc interface stanza](../../workspace/public/src/mainline/s22plus_wifi_h0/debian/udhcpc/wlan0). Its normal ifupdown hooks start the supplicant. BusyBox backgrounds the DHCP client after the initial acquisition window and continues discovery. The stanza gives the client a per-interface PID file, enables lease release on exit, and waits for the named client to stop on ifdown. This profile uses the packaged `udhcpc`, Debian DHCP dispatcher and `start-stop-daemon`. The separate client-selecting stanza documents the earlier setup. The retained base Debian filesystem used for package comparison lacks both a DHCP client and wpasupplicant. These station measurements use the integrated H0 image with those dependencies supplied.

| Virtual condition | Result with the BusyBox profile |
| --- | --- |
| AP became visible after three empty scans | Same interface and supplicant, one join, one key match, a complete DHCP exchange and 64 checked UDP round trips through the new route. |
| DHCP server became available after the initial client retry window | The authenticated station continued discovery and received its lease on the existing association. The AP verified 64 round trips. |
| Ordinary ifdown before a lease, then ifup, association and a second ifdown | Both stops retired the DHCP and supplicant processes and PID files. The second sent a DHCP Release. The intermediate connection carried 64 round trips. |
| Virtual radio driver replaced while the AP was absent | With either early replacement or replacement after three empty scans, a new interface and supplicant appeared. The second firmware generation received a lease and completed 64 round trips. The peer modeled a fresh firmware load after confirmed removal. |
| System suspend followed by radio replacement in both mailbox modes | Both runs delivered 64 round trips before and after replacement. The replacement acquired the changed lease, gateway and DNS configuration. |

The AP and station ran in separate ARM64 guests. The fixture exposed the modeled BSS to the station's scan results only after the AP started. The peer observed DHCP packets and the AP checked the application payloads. A Debian roaming-hook comparison also handled a late AP when the packaged action helper and its `ln` dependency were present. With a late DHCP server that comparison rejoined before acquiring its lease. In a reduced dependency fixture, the pre-up hook failed and the outer action still returned zero.

Private `followup/stock-station-after-start/verified.json` covers 16 completed comparisons and the stock timestamps. Earlier timed-out runs, a harness error, an initial command-path mismatch and an incomplete replacement model are excluded. The two-kernel tests supply no handset mainline association or IP proof.

## Which report actually starts with the handset board identity?

**The 104-member archive stops before it can report on g0q.** Its only SysV startup entry calls a script that requires both the virtual-machine compatible string and the GENI model marker. The embedded board DT has neither. Its USB routing helper also names a virtual I²C parent, and its timer emits a notice. In an ARM64 guest given the exact compatible bytes from the handset board DT, SysV reached the refusal with no early report, late report, timer log or registered QMP driver. Adding the model marker alone still refused. Keeping the virtual compatible but omitting the marker also refused. The emulated loader handoff previously established that these archive bytes arrived at kernel entry. It did not test the handset startup branch.

**The 98-member report-only archive now has a verified outer boot package.** Its SysV entries start the PCI observer and NCM provisioner directly. Using a private copy of the kernel build tree, the repository's kernel and loader builders reproduced the retained Image and loader byte-for-byte. The loader passed the ordinary 20-case qualification. QEMU reached entry at EL1 and EL2 and rejected EL3. Two independent repacks produced identical 96 MiB boot-v4 images and identical 32,727,081-byte AP archives. Reopening each AP recovered a single compressed boot member. Its embedded loader, kernel Image, board DT and inner report RAM archive each matched their original input. The image retained the original outer ramdisk, signature field and vbmeta bytes. The packaged bytes alone establish neither bootloader acceptance nor physical recovery. [Android boot image header format](https://source.android.com/docs/core/architecture/bootloader/boot-image-header)

A guest booted the extracted kernel and inner RAM with the handset's compatible strings on a virtual machine description. It registered the QMP driver and sealed the three-sample report. In a separate two-guest test with a correctly named virtual USB controller, the collector authenticated over CDC-NCM and the normal reader accepted the report against the gadget boot ID. The downloaded file also matched the producer's full-file digest. All three samples reported an unbound RC0 host on that virtual machine. With another controller name, the gadget still sealed its report but had no listener or bound report gadget during observation. The startup monitors lived in a separate test-only initramfs supplement. An initial supplement omitted the inittab fragment's parent directory and produced no monitor evidence. The named test UDC also rejected the handset-compatible fixture and was exercised on its supported virtual machine.

The 98-member package supplies an observation baseline. Seven closed MAX77705 route runs returned to healthy Android. All seven of their hash-checked DTs disabled RC0, its QMP PHY and TLMM while enabling USB. The packaged Wi-Fi DT enables all four, and the seven historical RAM archives lacked this Wi-Fi report producer. Those runs supply evidence for physical USB routing under their own board configuration. A demonstrated route and return on the Wi-Fi configuration remain open. [Exact route-timer scope](../operations/S22PLUS_MAINLINE_MAX77705_ROUTE_TIMER_V1.md) Neither package supplied handset PCI headers. The private package and round-trip receipts are in `followup/rc0-outer-boot/package/result.json` and `followup/rc0-outer-boot/verified.json`. The experiment issued zero device commands and registered no candidate for transfer.

## Does the report survive replacement of the USB controller?

The 98-member report-only package produced a local report before the virtual USB device controller (UDC) existed. When the expected controller first appeared six seconds later, the packaged service started. A second Linux guest enumerated CDC-NCM and retrieved the report over authenticated SSH. Its bytes matched the producer digest, its boot ID matched the gadget guest, and all three PCI samples recorded an unbound host. The wrong-controller control stopped provisioning even after the expected controller subsequently appeared.

The same package behaved differently when the virtual controller driver was removed *after* provisioning and rebound under the same name, before the collector attached. The report, requested controller name, network interface index, IPv4 address and listener PID survived. The returned controller's actual function was empty. Both immediate return and a five-second gap ended in failed export and collector enumeration. A separate run retained this state across five more one-second observations. The kernel normally enables a gadget by binding its configfs configuration to a UDC. [Linux gadget configfs documentation](https://docs.kernel.org/usb/gadget_configfs.html)

| Guest comparison | Observed result |
| --- | --- |
| Trace the initial bind, detach and returning controller | Initial NCM network registration and detach succeeded. On return, moving the existing network device under the gadget returned −2 (ENOENT). The same error propagated through NCM bind, composite bind and gadget driver bind. |
| Clear and reselect only the expected controller | The clear took effect. Reselecting the controller failed. |
| Retire the old NCM interface and create a fresh function | The old network device disappeared. Both runs failed at reselection, before the planned address comparison could take place. |
| Restart the entire packaged service with the controller continuously present | A new network interface and listener appeared. The independent collector retrieved the original sealed report and verified all three samples. |
| Restart the entire service across removal of the controller driver or module | In four guest arrangements the new network device failed registration under its sysfs parent with −2. Orderly teardown before removing the driver also reached this failure. |

The tests used Linux's virtual USB/IP controller. A handset USB cable disconnect, a DWC3 runtime suspend and a platform driver removal are distinct transitions. The virtual failure does not establish that the handset undergoes the last transition.

**Comparison with stock Wi-Fi power management.** The 40 archived FYG8 kernel captures and two dumpstates contain 20 distinct connected-to-configured timestamp pairs in the same ordered log stream, separated by 0.240–10.434 ms. They also include peripheral on/off messages. The selected literals for driver unbind and controller removal did not occur in the timestamped lines searched. Matching all nine original Wi-Fi PCI suspend/resume markers within each monotonically ordered log section recovered the 162 known cycles. Twenty-two contained a USB state message between the Wi-Fi D3 acknowledgement and runtime resume completion. Across those windows there were 17 disconnect, seven connect and seven configured timestamped events after deduplication. This establishes temporal overlap on stock Android. It leaves the USB transition mechanism and its relevance to the physical mainline packet path open.

The private `followup/rc0-controller-return/verified.json` records 14 guest conditions, the two authenticated receipts, stock input summaries and source hashes. The report producer and its boot package were unchanged.

One bounded unprivileged D0 invocation on the stock handset confirmed the PCI endpoint remained bound to `pcieh` at the initial check. At three samples two seconds apart, Android still selected its stock USB controller and listed ADB. The PCI runtime state, accumulated active time and accumulated suspended time were all unreadable to the shell. Identity, firmware and boot matched before and after. No other target received a command. The capture is in `followup/rc0-controller-return/stock-live/result.json`.

## Can readable endpoint headers coexist with unusable BARs?

Yes. The extracted report kernel and its observer recognized the same modeled Broadcom endpoint behind a generic PCIe root port in eight ARM64 boots. The observer reported matching live headers and Gen2 ×1 in all eight. With an undersized host memory window, Linux logged failures assigning both memory BARs. The endpoint's resource table showed zeros for both entries. The `resource0` and `resource2` files still had lengths of 64 KiB and 4 MiB. Even a successful guest PCI enable request and an enable count of one coexisted with those zero entries. The mainline source explains how these observations can diverge. Sysfs asks for the binary attribute length when adding the file, while the PCI core can later clear an endpoint resource's start, end and flags after failed allocation. The test only read file metadata and the kernel's text resource table to compare assignments. [Linux PCI sysfs documentation](https://docs.kernel.org/PCI/sysfs-pci.html)

**What the stock host exposed.** Across 40 archived kernel captures and two FYG8 dumpstates, seven distinct timestamp sequences in eight inputs contained all four records, in order, for the root-bus memory window, the two endpoint BAR assignments and the downstream bridge memory window. All seven showed a 62 MiB root memory window. The 64 KiB register BAR started at its lower edge. The 4 MiB radio-memory BAR started 2 MiB above that edge. The downstream bridge covered both. The stock root port's failed I/O BAR assignment in the retained log was a separate resource.

The selected stock DT describes that first MiB as I/O and the following 61 MiB as memory. All 44 base/overlay combinations gave identical RC0 `ranges` bytes. The packaged mainline DT declares the same CPU-side partition and uses PCI bus address zero for the I/O window. The stock host module calls the managed PCI host bridge allocator and then PCI host probe. The subsequent live-tree and parser comparison below accounts for the effective 62 MiB window. A fresh unprivileged D0 read found the stock `pcieh` binding and both resource file lengths. Neither read path to the live DT ranges was accessible. The exact target and boot matched before and after and no other device received a command.

**Address translation in the linked kernel.** The actual ARM64 outbound-region routine from the extracted Image accepted both memory windows with modeled 4 KiB and 1 MiB alignment. It issued the expected base, limit and target writes, then returned zero when the enable bit read back set. With a hypothetical 2 MiB alignment it rejected the 61 MiB window's starting address with −22 before issuing a write. The 62 MiB comparison still passed. An unavailable region index returned −28 before any write. An enable bit that failed to latch returned −110 after five reads. These eight calls used modeled controller capabilities and register accessors. The 42 archived inputs yielded no timestamped match for the selected iATU or outbound-window diagnostics. The physical controller's detected alignment and active translation registers remain unobserved.

**Effect on the station.** Two ARM64 guests supplied a station and a separate AP. The station exercised the integrated Debian coldplug path and brcmfmac/WCC modules. Its generic host used the measured window sizes and alignment in the QEMU MMIO address space. A modeled radio handled the retail firmware transfer. Both positive trials and the undersized-window control used the same AP software, station modules and endpoint model.

| Station host window | Resource and functional result |
| --- | --- |
| 62 MiB memory with the stock runtime alignment | Both BARs landed inside the bridge window. The peer verified the firmware image and board parameters. The AP authorized the station, DHCP completed and the AP checked 64 UDP round trips. |
| 61 MiB memory beginning 1 MiB higher, plus a separate I/O window | Linux assigned both BARs at the same guest addresses as in the 62 MiB trial. The firmware, association, DHCP and 64 UDP round trips succeeded again. |
| 1 MiB memory | PCI matched the driver's modalias and loaded both modules. The driver read zero size and base for its radio-memory aperture (called BAR1 in the driver, PCI resource index 2). Probe returned −22 and no wireless PHY appeared. |

The guest allocator did not reproduce the stock host's exact register-BAR placement. It demonstrates that both aperture layouts can carry traffic in this model. On the handset, a matching endpoint header is still the first discriminator. An assigned endpoint range contained within the root-port memory window is a separate observation before attributing later failure to firmware.

**What the sealed report can distinguish.** Five final guests used the packaged SysV producer identified by `etc/inittab`, `g0q-ram-observer`. Two controls kept its extracted PCI observer unchanged and substituted only the generic test host selector in the producer. Both returned three positive header samples. A private ARM64 prototype read the two endpoint rows from the kernel's text resource table after the existing exact-header and topology checks. Across three samples per boot it reported the 64 KiB and 4 MiB memory records in the assigned case and explicit zero records in the starved case. The unmodified handset host selector on the generic guest yielded three unmeasured results. All five reports passed the existing body digest and boot checks over guest serial. The prototype emitted sizes and status only. The 98-member report-only boot package predates this prototype. The resource rows describe the kernel's assignment at the time of reading and do not test an MMIO transaction.

Private `followup/rc0-aperture-assignment/verified.json` binds the sealed-report comparisons, the eight completed resource tests, three driver trials with resource observations after PCI host registration, stock comparisons and the D0 result. An initial generic run timed out without a report. Three early station trials sampled resources before host registration and were superseded by the post-registration measurements. An earlier five-report comparison used the packaged `produce` copy. The conclusions above use the five runs with the active producer.

## Why did stock report a 62 MiB RC0 memory window?

The FYG8 range parser reproduces the 62 MiB window from the tree Android actually received. The October 27 D0 receipt authenticates a 980,251-byte `/sys/firmware/fdt` capture, the target identity and same-boot checks. Its RC0 node is named `qcom,pcie@1c00000` and has no `device_type`. Its raw `ranges` bytes match the selected host merge. They encode two adjacent regions, 1 MiB and 61 MiB, with contiguous child-bus and CPU addresses. A device tree range supplies both addresses and the region length. [Original FYG8 live capture](S22PLUS_FYG8_ABL_DT_HANDLING_H0_2026-10-27.md#live-d0-result) · [Devicetree specification](https://devicetree-specification.readthedocs.io/en/stable/devicetree-basics.html#ranges)

**Shipped Android kernel.** The ARM64 range parser, bus match functions and parent address translator came from the FYG8 boot image. The harness supplied the captured node properties, ancestor links and an empty indirect-I/O registration list. On this node the kernel selected its default bus parser, classified both entries as memory, and merged them into one 62 MiB region. This result matches the controller's range-processing message in seven distinct stock boot-log sequences. In each sequence that message preceded publication of the same root-bus memory window by 88–504 µs. The endpoint BAR and downstream bridge assignments followed in the same ordered log section. The October tree and the seven early log sequences have separate provenance.

Changing only the node type to `pci`, or changing only its basename to `pcie`, made the same Android kernel select the PCI parser. It returned 1 MiB of I/O space followed by 61 MiB of memory. Changing only `compatible` left the 62 MiB result intact. With the original node identity, introducing a gap on either the child or CPU side preserved two separate memory entries. These controls distinguish selection of the parser from its subsequent adjacent-range merge.

**Effect on the mainline port.** Five ARM64 guests used the extracted report Image, the generic PCI host, and the same modeled Broadcom endpoint. Their host windows retained the input sizes and relative addresses in QEMU's address space. The current candidate's `pcie` node name and `device_type = "pci"` yielded separate I/O and memory windows. With the stock node name and missing type, mainline returned the two raw flag words and published both as unknown resource types. The PCI headers still matched, but both endpoint BAR records were zero. Either single identity change restored the memory assignments.

Four further station/AP pairs exercised the consequence during normal Debian coldplug. With the copied stock node identity, both driver modules loaded, brcmfmac reported zero size and base for the radio memory aperture, and probe ended with −22 before a wiphy appeared. The type-only change, the name-only change, and the current candidate identity each carried the retail firmware and board data through the modeled endpoint, completed association and DHCP, and returned 64 checked UDP replies at the independent AP.

The 1 MiB difference therefore has a software explanation on this board. The mainline candidate already uses the identity that passed these functional comparisons. Its physical Qualcomm controller, address translation and endpoint BAR assignments remain unmeasured. The private receipt is `followup/rc0-range-origin/verified.json`. This unit issued zero device commands.

## What BAR information reaches the collector from the packaged report?

The 99-member H0 successor starts the same SysV report producer as the 98-member package. Its [PCI observer](../../workspace/public/src/mainline/s22plus_wifi_h0/rc0_report/observe) calls the [BAR reader](../../workspace/public/src/mainline/s22plus_wifi_h0/rc0_report/pcie-bars.c) after matching the host, intervening root port, endpoint identity and readable configuration headers. The reader opens the endpoint's text `resource` table. Each sample reports a byte length for a nonzero enabled memory range, `zero_record` for an all-zero kernel row, or `unmeasured` when the observation is unavailable. It emits no bus addresses. These records describe the kernel's allocation. Bridge forwarding and successful device MMIO remain separate observations. [Linux PCI sysfs ABI](https://docs.kernel.org/PCI/sysfs-pci.html)

Two independently packaged boot-v4 AP archives were byte-identical. Extracting each archive reproduced the input Linux Image, candidate DT and new RAM archive. The prior 98 files retained their mode, owner, group, link count and device numbers. Only the PCI observer's contents changed, and one executable was added. The linked loader passed the 20 existing qualification cases and the EL1, EL2 and EL3 entry checks. The package contains the report producer and USB NCM provisioner. It supplies no new handset USB route or return evidence.

| Paired Linux guest condition | Result at the USB collector |
| --- | --- |
| Packaged handset selector, virtual Broadcom endpoint present with both BARs assigned | The original producer returned three `host_unbound` samples. Both BAR fields were unmeasured in all three. |
| Generic test selector, Linux assigned both endpoint ranges | Three matching header samples. Each returned 65,536 bytes for BAR0 and 4,194,304 bytes for BAR2. |
| Same test selector and endpoint, host memory window too small | Three matching header samples. Each returned two explicit zero records. Independent gadget-side reads saw both kernel rows cleared. |
| Same test selector, empty root port | Three `endpoint_unobserved` samples and unmeasured BAR fields. |
| Packaged handset selector and wrong USB controller | The file existed locally. Provisioning stopped before binding the controller or opening the listener. |

For the first four rows a second guest enumerated CDC-NCM and fetched the complete report over authenticated SSH. Each received file matched its producer digest and boot ID. The generic-selector runs changed only the active producer's fixture selection among the packaged members. All five runs used the observer and BAR executable extracted from the new AP. Earlier trials inherited a disabled generic PCI host; their logs were retained separately.

Two additional authenticated reports captured a change between samples. After the first sample, the fixture removed the virtual PCI function from Linux. After the second it asked the guest bridge to rescan. With sufficient memory, the collector received allocated, unmeasured and allocated BAR rows in order. With the smaller window it received zero, unmeasured and zero rows. The middle sample identified an unobserved endpoint in both cases. This tests transitions between completed samples. The header and BAR reads within one sample remain sequential.

**Runtime power effects.** Four additional ARM64 boots covered two modeled endpoint wake-capability settings and upstream ports with hotplug enabled or disabled. The endpoint was runtime-suspended in all four. The upstream port was runtime-suspended in the fixed-port cases. Both PCI power-state files reported D0 during the metadata tests. In each boot, two standalone calls to the extracted BAR reader produced no traced PCI user configuration read, configuration PM acquisition or endpoint/port runtime PM event. A four-byte endpoint header read in the same boot produced one configuration read and one parent resume request. The complete old and new observers each produced two configuration dword reads, four configuration PM acquisitions and three parent resume requests. Those preexisting calls still affect the measurement.

Private `followup/rc0-bars-package/verified.json` records the exact boot package, collector receipts and trace results. No device command or transfer registration occurred in this unit.

## Which chip identity survived a failed firmware revision query?

The first ChipCommon read, the cached PCI driver chip ID and the firmware's revision reply have different origins. On the FYG8 host, the shipped `si_doattach` instructions called a locally defined weak hook immediately before loading the 32-bit ChipCommon word. That hook consisted of three instructions and returned without hardware access. Executing the actual load and decode with two modeled register words showed one four-byte read and separate chip, revision, package and interconnect-type fields. The MSI decision's chip/core log read cached silicon information. The later command-98 success log drew the device, vendor and chip values from offsets 4, 0 and 44 of the returned buffer. The stock logs do not give the raw first register value.

Across 40 retained FYG8 kernel captures and two dumpstates, six complete initial-probe sequences placed the cached MSI decision after link-up and before WLAN power-off. In ten subsequent radio power-on sequences, the DAR-status line already reported PCIe core revision 72 and chip 0x4389 **73–87 µs before** the driver's radio processor release message. The firmware revision reply appeared **365.926–369.587 ms after** that release and the CLM success message followed the reply by **47.346–72.334 ms**. The joins use ordered timestamps within each uninterrupted log section and deduplicate overlapping captures.

**What the two hosts request.** The shipped Android `dhd_sync_with_dongle` caller cleared a 352-byte buffer and submitted command 98. With logging disabled in the ARM64 replay, either supplied error (−5 or −23) was returned by that synchronization routine. A successful return from the modeled ioctl reached subsequent setup. In the Linux station, an actual function trace showed command 98 with 68 bytes. The archives yielded ten distinct named revision replies and no matching line with a request or response length. Whether FYG8 retail firmware accepts the 68-byte request remains unmeasured. An older public Broadcom header documents a 48-byte legacy structure prefix. [Android Broadcom header](https://android.googlesource.com/kernel/common/+/f02fac63308349b1dbde468adfd084fdb560eeae/drivers/net/wireless/bcmdhd/include/wlioctl.h)

**Five station/AP comparisons.** The station used the unmodified brcmfmac and WCC binaries extracted from the wake-filter station bundle. The virtual endpoint modeled the ChipCommon register and firmware replies, checked the transferred retail image and board parameters, and exchanged traffic with an independent AP. All five boots started with the same assigned BAR sizes.

| Condition | Last observed stage and station outcome |
| --- | --- |
| Normal chip read and firmware replies | ChipCommon returned the modeled ID. The 68-byte revision query and preinit returned zero. The AP verified key installation, DHCP completed, and 64 checked UDP round trips passed. |
| First ChipCommon read returned all ones | The driver logged the failed MMIO read before any firmware generation or command appeared. No wireless PHY appeared. |
| ChipCommon responded but function-level reset was unavailable | The peer recorded a successful chip read. Probe returned −95 before the firmware transfer completed. No wireless PHY appeared. |
| Only the firmware revision request was unsupported | The peer returned −23. The kernel query returned −52 and recorded the revision error. The later version query succeeded, preinit returned zero, and the AP verified 64 round trips. The driver still printed the same `Firmware: BCM4389/3 guest FW 20.82.44` line as in the normal case. Its chip name came from the bus identity. |
| Revision succeeded but the separate firmware version query was unsupported | The peer completed the 68-byte revision response and all 38 CLM requests. The subsequent version query failed, preinit returned −52, and no wireless PHY appeared. |

An earlier Debian trial used the resume-association module. The final five comparisons used the wake-filter bundle in the same Debian coldplug path. An initial repack omitted the uncompressed size from the Zstandard frame. Debian's module indexer rejected that packaging before probe. The corrected frames carried the size and decompressed to the original bundle binaries. One unprivileged stock D0 invocation confirmed the `pcieh` binding. The vendor, device, revision, subsystem IDs and class sysfs attributes were unreadable. Target and boot checks matched before and after, with no commands sent to another target.

For a handset result, a cached chip name or even the Linux firmware version banner cannot establish the outcome of command 98. Record the revision-query return value separately from the first register read, the firmware version reply and bidirectional traffic. The private receipt is `followup/rc0-first-chip-response/verified.json`.

## What length did revision command 98 carry on PCIe?

The shipped FYG8 startup code passed 352 bytes to the DHD ioctl entry. Its protocol and control-ring encoder preserved that length in **both** 16-bit fields of the request descriptor, input bytes and requested output bytes. The independently posted receive buffer serves many commands. The stock response-buffer allocator requested 8,192 bytes, and the Linux guest peer observed 8,192-byte receive buffers even for 68-byte queries. Neither allocation establishes the length returned for a particular command.

**Stock callers and returned data.** Two H0 replays ran the FYG8 ARM64 instructions from the startup caller and from the link-statistics caller through their common query and ring encoding path. The harness modeled locks, ring allocation/notification, packet mapping and the firmware response. The stock ACK handler cleared its pending bit. The completion handler matched the command and transaction ID before waking the waiting caller. With a 352-byte request and ordinary modeled replies of 48, 68 or 352 bytes, each response copy used the returned length. All three startup cases produced the same device, vendor and chip log arguments. The link-statistics routine received a zero return from its local ioctl entry in all three cases. The 48-byte comparison uses the documented legacy prefix. [Broadcom driver ABI header](https://android.googlesource.com/kernel/common/+/f02fac63308349b1dbde468adfd084fdb560eeae/drivers/net/wireless/bcmdhd/include/wlioctl.h)

The ten stock startup records do give a lower bound. The caller cleared its buffer before submission. The highest nonzero byte needed for its printed values is at offset 45, the second byte of chip ID 0x4389 at offset 44. Those prints therefore require **at least 46 bytes** on the reproduced copy path. They do not distinguish the three successful reply sizes above.

The archive search included 40 kernel captures and both the main and board text from two FYG8 dumpstates. In addition to the ten direct identity prints, there were 105 distinct timestamps for the link-statistics message that the station was unassociated. In the shipped link-statistics routine both references to that message are reachable only after its own 352-byte command-98 query returns zero. This gives evidence of successful queries outside the ten startup observations. The message contains no firmware reply size. The three timestamped DHD submission, query and completion diagnostic formats searched yielded zero matches.

**Linux comparison over the data path.** An independent virtual radio recorded the request header and the completion header as the Debian station used them. The production wake-filter module posted 68 bytes of input and requested 68 bytes of output. A private H0 comparator changed the preinit revision request to a zeroed 352-byte buffer, kept the ordinary Linux prefix decoder, and used the same WCC module, image, board data, AP and station userspace. The following six runs used the same peer binary.

| Linux request | Modeled response | Kernel query and station result |
| --- | --- | --- |
| Production, 68 bytes | 68-byte response | Query returned zero. The independent AP checked 64 UDP round trips. |
| Production, 68 bytes | 48-byte legacy prefix | Same successful query and traffic. |
| Comparator, 352 bytes | 352-byte response | Same successful query and traffic. |
| Comparator, 352 bytes | 68-byte response | Same successful query and traffic. |
| Comparator, 352 bytes | 48-byte legacy prefix | Same successful query and traffic. |
| Comparator, 352 bytes | Firmware reported unsupported | The driver recorded −52. Its subsequent version query succeeded and the station completed 64 round trips. |

Two earlier runs with the production module also captured the 48- and 68-byte completions. All eight receipts join the peer's wire fields to the station's kernel return and the AP's traffic check. The comparator preserves both request sizes for future device measurements. The production module still uses 68 bytes. The retail handset firmware's response to a 68-byte request and its exact reply length for the stock 352-byte request remain unknown. The H0 receipt is `followup/rc0-revision-transport/verified.json`. No new device commands were issued.

## Can the board report reach USB and still request the timed return?

A private H0 boot archive now starts the Debian enumeration report, NCM service, MAX77705 route observer and independent return timer from one SysV entry. Its startup requires the exact two g0q compatible strings in the packaged DT. It waits for the reboot-mode class, runs the existing platform and timer handshake, and starts the workload after successful admission. The route uses the stock board's controller parent name, the report gadget's UDC binding and the existing single-write MAX77705 logic. The timer child invokes the Linux restart syscall with the Download argument. The 103-member archive adds four executables to the 99-member report and changes its inittab. The external test devices and instruments are absent from the archive.

**A report actually crossed the virtual USB link.** One Linux guest ran the packaged observer. A second booted the existing authenticated NCM reader. The received file matched the producing guest's boot ID and full digest. Its three samples reported an unobserved RC0 host. With the exact board-compatible bytes and a named virtual I²C adapter, the switch received one route packet and strobe and retained USB. Another guest pair used the kernel's GENI I²C driver connected to a separate serial-engine and PMIC model. A fixture assigned the board's Linux parent name to this virtual GENI device. The same archive again delivered the report. A charger-only peer received zero writes. Peers that acknowledged without retaining USB or withheld the acknowledgement received one attempt and yielded no download. A wrong board identity or reversed reboot-mode order withheld the report and QMP driver. A missing or ambiguous adapter parent produced zero route packets. The first bench collector waited for USB/IP attachment before starting its peer and timed out. The corrected bench started the peer when the exporter was ready to accept a connection. Both used identical board RAM.

**A late controller exposed an archive defect.** With the real GENI driver and the first board archive, loading the virtual UDC four seconds after the report was ready delivered the report. A 17-second delay let the route program's 14-second window expire before it saw the gadget binding. The local report survived but the PMIC received zero route writes. A successor changes one executable. It waits for the report gadget to own the named controller, retains the 14-second service window following that observation, and uses 540 seconds of guest boot time as the outer deadline. The same 17-second delay then produced one route write, successful readback and an authenticated download. Late charger-only and nonretaining switches still withheld export. With the controller absent or first loaded at 539.08 s, the monitor saw route exit at 540.14–540.15 s with zero route writes. Both kernels then recorded the Download value in the virtual cell and restarted. The separate timer keeps its original 555-second trigger and 570-second upper bound. The configured-controller arrival time in a Wi-Fi-enabled handset boot remains unknown. The seven earlier handset route records began their unattached dwell 241–243 ms after route observation began and issued the route write at 3.306–3.308 s on their different boot configuration.

**Restart and Download-mode storage are separately observable.** An independent memory-backed NVMEM provider recorded the kernel's cell accesses before the hypervisor reported guest reset. The board describes a seven-bit field starting at bit one. On success, the driver read the containing byte twice and wrote it once. Starting from 0x81, the stored byte became 0x2b, encoding mode 0x15 and preserving bit zero. Refusing the first read caused zero writes. Refusing the write kept the original byte. All three guest kernels restarted. The linked reboot notifier calls the mode writer and returns to the restart sequence regardless of its result. A second series on the virtual-machine-specific startup path coupled the FIFO/PMIC route, an independently retrieved three-sample report and the real guest restart on the same boot. Both a successful cell write and a refused write produced verified reports and hypervisor reset events. [Linux NVMEM provider and cell APIs](https://docs.kernel.org/driver-api/nvmem.html)

**Handset evidence.** Six historical route-timer runs returned to verified Android with the original image. Four have a durable observation identifying the Download endpoint during the automatic window, 589.77–591.42 s after that host window opened. The other two lack the corresponding positive window record. All six used a different board configuration with the Wi-Fi root and PHY disabled. Their terminal records leave automatic recovery unproved. None measures the PMIC cell write on the Wi-Fi image.

Each board archive was packaged twice with identical bytes within the pair. Extracting each outer boot image reproduced the expected kernel, DT and inner RAM. Both loaders passed 20 host qualification cases plus the EL1, EL2 and EL3 entry tests. The receipts are in `followup/rc0-return-cell/verified.json` and `followup/rc0-return-cell/late-verified.json`. The work issued zero handset commands. Physical Wi-Fi enumeration, USB report retrieval and Download return on this image remain open.

## When do the root port and Wi-Fi endpoint first appear?

Seven distinct pairs of retained S22+ PCI setup messages put the Broadcom endpoint **7.407–100.451 ms after the Qualcomm root port**. The search covered 40 kernel captures and four texts from two bugreports. Each pair had a preceding RC0 link-initialized message in the same ordered log section. The two previously measured bugreport intervals were 58.218 and 88.833 ms. The larger corpus includes baseline and post-experiment Android captures. The seven intervals describe the kernel messages. They do not measure the first electrical response or a Wi-Fi-enabled mainline boot.

**What the board report measures.** The 106-member H0 RAM retains the original three-sample file and adds a second sealed file tied to the same boot. One reader reports at most one four-byte configuration sample per function. It checks the PCI address, parent path, platform OF node, platform driver, cached class and identity before the read and timestamps the read on both sides using the boot clock. It polls the directory metadata every 200 ms and stops after sampling both functions or reaching its time limit. It can report an all-ones first sample even when the subsequent ordinary observer sees a matching header. A separate reader extracts the first and last retained kernel log timestamps and count for each PCI setup message. It reports read errors, a missing leading part of the ring and overruns. The PCI address in a log message does not identify the host's platform driver. The PCI core in the packaged Linux source prints the setup message after obtaining the device ID. Kernel message times and userspace read times have distinct producers. [First header sampler](../../workspace/public/src/mainline/s22plus_wifi_h0/rc0_report/pcie-first-headers.c) · [PCI setup log reader](../../workspace/public/src/mainline/s22plus_wifi_h0/rc0_report/pcie-setup-log.c) · [Linux PCI sysfs](https://docs.kernel.org/PCI/sysfs-pci.html) · [Kernel log record format](https://raw.githubusercontent.com/torvalds/linux/master/Documentation/ABI/testing/dev-kmsg)

**A late host and a slow endpoint produce different records.** The preceding late reader looked up its platform device once. With the platform initially disabled, its complete file contained only the boot identity, `HOST_UNOBSERVED` and its checksum. The successor waited while the board's three early samples still missed the host. In the calibrated guest, a fixture published the platform later. Linux logged the root at 9.436 s and the endpoint at 26.611 s. The first userspace header reads started at 9.624 and 26.672 s. An independent Linux guest fetched both sealed files over authenticated USB/IP CDC-NCM and fetched the unchanged early file again. Calibration changed the expected driver name to that of the modeled host. With the exact board selector, both PCI setup messages were present and the terminal report recorded a driver mismatch with neither configuration sample admitted.

| Guest condition | Evidence recovered from the same boot |
| --- | --- |
| Root only | One matching root header and one root setup message. The sample window expired with no endpoint sample. |
| Wrong endpoint class | The first-header watcher made one root configuration read and zero endpoint configuration reads. |
| First endpoint read returned all ones | The first endpoint record retained `ffff:ffff` and the later observer returned `14e4:4441`. Instrumentation counted exactly one root and one endpoint configuration read by the watcher. |
| Host published after the 42-second comparison window | The collector received a sealed file with no matching setup messages and zero first reads. A subsequent independent fixture observation found both matching headers. |

**The kernel's retry can outlast both the original watcher and the collector.** The packaged PCI core doubles the sleep between Configuration Request Retry Status checks. With its 60,000 ms parameter, the nominal sleeps can total 65,535 ms. In a separate guest the fixture published the host after the early report and made the endpoint ready 40 seconds into the modeled scan. The 42-second file sealed with the root alone. Under the same conditions a 90-second watcher read the root at 17.544 s and the endpoint at 87.121 s of guest uptime. A collector limited to 35 attempts exhausted its retries. A collector with a 120-second late-read deadline retrieved the report and rechecked the early file. The larger window remains finite. A missing result can reflect publication after the sampled interval.

Two independent copies of the final boot archive reproduced identical bytes. Extraction matched the input kernel, board DT and inner RAM. Twenty loader qualification cases and the EL1, EL2 and EL3 entry checks passed. The exact archive was also exercised with the differently named virtual driver. The fixed SSH reader served the early file and returned status 65 with no late-file bytes when the fixture substituted a sealed file bearing a different boot ID. Receipts and the collector comparison are in `followup/rc0-board-late/verified.json` and `followup/rc0-board-late/extended-verified.json`. This work issued zero device commands. First mainline handset headers, usable BARs, firmware startup and a Wi-Fi connection remain open.

## Can the board RAM bring up a Debian Wi-Fi station?

The 106-member S22+ report image held the PCI observers and USB service. It lacked the station modules, radio firmware and wireless userspace. A 198-member H0 successor now carries them in a boot archive with the g0q board DT, Debian SysV init and the timed return. The rebuilt kernel Image matched the report kernel byte for byte. The board overlay added two nodes and 13 properties, including the Broadcom PCI function and its active-high GPIO185 wake input. The existing DT properties and fixed reservations were preserved.

**What actually loads.** The RAM contains rfkill, cfg80211, brcmutil, the cumulative brcmfmac port and its WCC provider for `7.2.11-g0q-ram-h0`. All 386 distinct undefined symbol names occur in the floor's export table. The board setup starts the station after timer admission. The station selects Debian's modprobe as the kernel module helper and requests WCC through the packaged module index. Its dependency chain registers the core driver. The FYG8 firmware, g0q board data, CLM and signed regulatory database are present under the kernel firmware search path. The managed-interface report checks the bound endpoint, its wiphy and a managed netdev belonging to that wiphy. It records the device-tree and wake observations separately. The IRQ-row count is system-wide. A registered handler does not establish a physical wake. [Station startup](../../workspace/public/src/mainline/s22plus_wifi_h0/debian/start-station) · [Linux firmware search paths](https://docs.kernel.org/driver-api/firmware/fw_search_path.html)

**Network configuration through the normal entry.** The RAM contains Debian ifupdown, its supplicant hooks, the published wlan0 stanza and the DHCP client. When a trusted source supplies the runtime profile, SysV startup invokes `ifup --allow=hotplug wlan0`. The image carries no network password or predefined AP. The tests supplied a temporary profile from a disjoint VM supplement. A separate Linux guest ran hostapd and DHCP. A third guest authenticated to the USB NCM report reader. The modeled radio checked the transferred firmware and board bytes, firmware start vector and CLM. Its command responses and radio link were simulated. The generic PCI host used by the guests differs from the Qualcomm root on the phone. [Debian station connection](../../workspace/public/src/mainline/s22plus_wifi_h0/debian/connect-station) · [Interface stanza](../../workspace/public/src/mainline/s22plus_wifi_h0/debian/udhcpc/wlan0) · [Debian interfaces manual](https://manpages.debian.org/trixie/ifupdown/interfaces.5.en.html)

| Input | Observed result |
| --- | --- |
| Valid temporary WPA2 profile, endpoint present at boot | Debian ifup returned zero. The station associated, obtained an IPv4 lease, resolved the application name and completed 64 checked UDP round trips. The AP confirmed authorization. |
| Same profile, endpoint removed by the VM fixture before startup and rediscovered after station modules loaded | The driver bound on the later discovery. The same Debian startup completed association, DHCP and all 64 round trips. |
| No runtime profile | A managed interface appeared. The station skipped ifup, and the modeled peer observed zero join attempts. |
| Wrong passphrase | Ifup returned zero. The first link report recorded no association and no IPv4 address. |
| Valid passphrase and no DHCP server | Ifup returned zero. The separate report recorded association and no IPv4 address. |
| Missing firmware image or board-data file | The core and WCC modules loaded. The bounded station observation found no managed interface. A missing WCC file produced a module-loader error. |
| Described endpoint with missing host-wake GPIO or opposite polarity | The modeled station did not expose a wiphy. With the board pin settings applied to a virtual SM8450 TLMM, the driver registered the IRQ and exchanged traffic. The observed OF path was the virtual host's path. |

**A concrete DNS failure in the report RAM.** Its name-service configuration used only local files for hostnames. With a DHCP-supplied DNS server already in the resolver file, the lookup still failed. In the same boot, the client completed 64 exchanges with the same service by numeric address. Adding DNS to the hosts lookup and using the packaged Debian DHCP hook made the name-based client pass. The listener and NCM interface use the previously tested USB network namespace, so the station and report have separate routing tables.

**Interleaved USB and Wi-Fi evidence.** After validating UDP request number 17, the AP waited while the collector authenticated and read the early PCI report. It resumed and validated through request number 49, waited for the station and link report reads, and then finished all 64 exchanges. The station checked every reply payload and the AP checked every request. The two waits deliberately extended the test client's response deadline for those packets. The early and station reports matched the gadget's boot identity and checksums. An independently sealed file carrying another boot identity was rejected with status 65, and an unknown command with status 64. Initial bench runs that used an interactive station cue did not establish a UDP result. The later AP-side synchronization provides the traffic evidence.

**First state versus later service.** In a further guest trial the AP was introduced only after the station had published its first link file showing no association and no address. The already-running clients subsequently joined, obtained an address and exchanged 64 verified datagrams without another ifup. An unprivileged query in the station namespace then saw an association and IPv4. The same unprivileged query in the USB listener's namespace could not see wlan0. A second authenticated read returned the original boot-scoped file byte for byte. A current-state measurement must account for both the observation time and network namespace.

**Platform setup must survive a failed report writer.** In the first integrated image, failing temporary-file creation in the early PCI observer left its Qualcomm QMP driver unregistered. The generic guest PCI host could still carry all 64 packets and the USB service could still return other reports. The successor starts the same GPIO observation and QMP registration before entering that optional writer. With the same writer failure, devtmpfs remained mounted, QMP registered and the station and link reports remained accessible. A missing GPIO witness also allowed QMP registration and traffic. In an intact run, the early report includes the platform setup interval and the actual module results. Applying the published change to the preceding RAM reproduced all three affected script contents and modes. [Platform startup change](../../workspace/public/src/mainline/s22plus_wifi_h0/g0q-station-platform.patch)

**Service through the timed guest restart.** The 197-member image and its 198-member successor each completed a second set of 64 checked exchanges starting at 532 s of guest uptime. The final image finished at 533.15 s, after hostapd had confirmed a group-key update. Its virtual NVMEM provider recorded the Download field write at 555.005 s, and QEMU reported guest reset. Both trials also recorded **nine joins and eight disassociation commands** in the modeled radio. The two successful traffic intervals establish service at those times. Uninterrupted association is contradicted by the peer records. The compiled port's PCI driver table has probe and remove callbacks and no shutdown callback. Its system-sleep callbacks are separate. The packaged kernel's generic PCI shutdown calls runtime resume and then checks for a driver shutdown callback. These guest observations leave the behavior of the physical Wi-Fi device and bootloader unmeasured. The timing and ABI receipts are in `followup/rc0-board-station/duration-verified.json` and `followup/rc0-board-station/abi.json`.

The 198-member platform archive was built twice with matching bytes. Extraction reproduced the input kernel, board DT and station RAM. The loader passed 20 host qualification cases, with EL1/EL2 entry and EL3 rejection checked separately. Private receipts are in `followup/rc0-board-station/verified.json` and `followup/rc0-board-station/platform-verified.json`. Turn 65 in the original Carbon conversation reached the provider quota and returned no review text. The recorded reset interval was 85 h 27 m 44 s. The archive tests ran entirely on the host. Cold training on g0q RC0, physical firmware acceptance, RF service, wake and Download return with this image remain open.

## Why did the modeled station disconnect every minute?

The Debian supplicant recorded a locally generated disconnection with reason 3. A separate nl80211 event log placed the disconnect at 66.534 s and the next connection at 66.808 s, about 275 ms later. A kernel trace in a separate boot identified the caller as `reg_check_chans_work` through `cfg80211_leave`. The packaged Linux tree schedules this regulatory check after a 60-second grace period. On 2.4 and 5 GHz it rejects an HT 20 MHz channel definition when the advertised band has no HT support. The driver had returned an HT 20 MHz definition for every 20 MHz response, including the model's legacy-only 5 GHz band.

Four controlled boots used channel 36 and the same Debian network configuration. Each carried 64 checked UDP exchanges and observed the link for another regulatory check. Firmware capability and the driver were varied independently. The corrected driver reports legacy 20 MHz when a 2.4 or 5 GHz band advertises no HT. The kernel regulatory code and signed database were identical in all four guests. [Driver change](../../workspace/public/src/mainline/s22plus_wifi_h0/g0q-legacy-channel-width.patch)

| Driver | Modeled HT support | Width returned by iw | Peer joins | Peer disassociations |
| --- | --- | --- | ---: | ---: |
| Original | Absent | 20 MHz | 2 | 1 |
| Original | Present | 20 MHz | 1 | 0 |
| Corrected | Absent | 20 MHz (no HT) | 1 | 0 |
| Corrected | Present | 20 MHz | 1 | 0 |

An independent ARM64 guest exercised the packaged kernel's channel validator on 2437 and 5180 MHz. All 24 combinations of HT support, width type and channel restriction matched the expected result. Both a disabled channel and the prohibition on 20 MHz operation rejected either width type. This check exercised kernel eligibility on both bands. The four full station tests above ran on 5180 MHz.

The corrected boot archive reproduced twice, passed the same 20 loader qualification cases and retained the board DT and kernel. Its 198-member RAM differs from its immediate predecessor in exactly one member, `brcmfmac.ko`. Applying the published patch to the prior port reproduces the compiled source. Independent ARM64 disassembly of the FYG8 stock DHD band-update function identified its `nmode` and `vhtmode` queries to the local ioctl entry. Those instructions establish the queries. The two July dumpstates yielded six connection-description fields with an unknown Wi-Fi standard and no numeric `nmode` readback in the examined forms. A fresh unprivileged D0 using the unchanged stock station reader again observed a completed FYG8 802.11ac association at 5745 MHz. The negotiated rates were 390 Mbps TX and 780 Mbps RX. Identity and boot checks matched before and after. The command addressed only the S22+. This one observation establishes the stock link mode at measurement time. The raw firmware value of `nmode` and any physical mainline association remain unmeasured. The filtered result is in `followup/rc0-board-station/stock-station-phy-d0/result.json`.

In a full-duration repeat with the corrected RAM and the original legacy firmware model, the peer counted one join and zero disassociations through guest reset. Both sets of 64 checked UDP round trips succeeded, the second from 532.38 to 533.45 s. Hostapd confirmed group-key renewal, and the virtual provider recorded the Download field write at 555.009 s. QEMU reported a guest reset. These measurements cover this modeled boot, including association events between the traffic samples. Private archive, capture and source checks are in `followup/rc0-board-station/regulatory-verified.json`.

The legacy-width module retained a separate 6 GHz porting gap. Its scan publication function, `brcmf_inform_single_bss`, recognizes the Samsung 6 GHz band encoding. Its current-channel query, `brcmf_cfg80211_get_channel`, switches on the legacy decoder's 2.4 and 5 GHz bands. The station BSS refresh calls the 6 GHz-aware publisher. Roam completion, `brcmf_bss_roaming_done`, then makes a second BSS query and selects only 2.4 or 5 GHz for its notification. This left agreement between scan publication, the roam notification and the userspace current-channel query untested in that image. The 5 GHz station tests above exercise a different band.

## Does the 6 GHz channel survive a roam report to Debian?

The next station image reports the 6 GHz primary channel, center frequency and width through the FullMAC current-channel callback. The scan publisher and the second BSS read during roaming use the same primary-channel conversion. When the two primary fields conflict or the band is unavailable, the roam path leaves the previous profile BSSID in place. This matters when different bands have the same BSSID. The packaged kernel accepts a BSSID for a roam notification and uses the supplied channel to look up the BSS. [Driver patch](../../workspace/public/src/mainline/s22plus_wifi_h0/g0q-station-channel-report.patch) · [Linux cfg80211 roaming interface](https://docs.kernel.org/driver-api/80211/cfg80211.html#c.cfg80211_roamed)

**Frequency comparison.** The shipped FYG8 DHD roam code calls the chanspec validator, the primary-20 decoder, the band-aware frequency converter and the kernel channel lookup before notifying cfg80211. In an isolated ARM64 process the shipped frequency function converted the primary and center of all 230 vendor descriptors, plus 2.4 and 5 GHz controls. The descriptors came from the separately compiled Samsung channel utility. In a guest with the complete new module, Debian `iw dev wlan0 info` matched the primary, width and center on all 230 modeled 6 GHz responses. This included 5935 MHz for channel 2. A separate guest without a registered 6 GHz band returned no channel field for a 5975 MHz firmware response. Its 5180 MHz control still returned a channel.

**Roam delivery.** The guests first associated with hostapd on 5180 MHz using the ordinary Debian station startup. The virtual PCI peer then supplied a firmware roam notification and a BSS response. The Linux channel lookup was traced at `cfg80211_roamed`. Debian independently observed netlink events and read the scan cache. The roam event identifies a BSSID. The frequencies below came from the traced lookup and separate channel, cache and link reads.

| Modeled firmware report | Linux and Debian observations |
| --- | --- |
| Another BSSID on 5180 MHz | The kernel looked up 5180 MHz, the cache held both BSS entries and Debian received a roam event. |
| Another BSSID on 5975 MHz, with an HE Operation element naming the primary | The kernel looked up 5975 MHz. The cache held entries at 5180 and 5975 MHz and Debian received a roam event. |
| Same 5975 MHz report with the HE Operation element omitted | The current-channel query and the traced roam lookup both returned 5975 MHz. Only the 5180 MHz BSS remained in the cache and Debian received no roam event in the observation window. |
| One BSSID reused at 5180 and 5975 MHz | Both frequencies remained in the cache for that BSSID. The associated flag moved to the 5975 MHz entry, Debian received the event and a fresh `iw link` returned 5975 MHz. |
| Same BSSID, conflicting explicit primary and chanspec | The separate firmware current-channel query returned 5975 MHz. The associated cache entry and `iw link` remained at 5180 MHz. No roam notification was delivered. |
| No registered 6 GHz band, same BSSID | The current-channel query omitted the channel, the 5180 MHz association stayed selected and no roam event was delivered. |

**Scan admission.** The signed database and driver regulatory settings were preserved. The complete guest driver listed channel 5 as disabled. A normal userspace scan restricted to 5975 MHz returned `EINVAL`, with zero firmware scan submissions. A scan restricted to 5180 MHz returned success and submitted once on the same guest. The 5975 MHz reports above exercise receipt of firmware metadata. The only authenticated over-the-model AP in these trials operated on 5180 MHz. Physical RF, 6 GHz authentication and a working data path after a real AP handover remain unmeasured.

The ARM64 callback fixture compared scan publication with roam notification for each of the 230 descriptors with and without an explicit primary. All 460 comparisons and four controls passed. A separate comparison exercised the previous and new inventory rules with the same 230 descriptors, all 512 combinations of the tested nine information bits and all 16 bandwidth masks. Each one-entry result and its duplicate update matched. In the final archive the kernel and board DT match the legacy-width image. Only `brcmfmac.ko` changed in the 198-member RAM. Two independently produced AP archives matched byte for byte, with 20 loader qualification cases. On the extracted RAM, the 5 GHz client completed 64 verified UDP round trips with two interleaved USB-report reads.

The two retained July stock dumpstates yielded no identifiable scan-result rows in the examined Android detailed and columnar formats, including masked BSSIDs. They supply no independent 6 GHz connection observation here. Private receipts `verified.json`, `stock-result.json`, `stock-cache.json` and `inventory-result.txt` are in `followup/rc0-station-channel/`. The final archive is in `followup/rc0-board-station/station-channel-final/`. A review question for the original Carbon session is saved in `carbon/station-channel-report.txt`. The most recent provider response reported the quota reset interval on turn 65. This follow-up has no Carbon review result.

## What do the 390 and 780 Mbps station readings measure?

A fresh unprivileged D0 on the same FYG8 boot again reported a completed 5745 MHz 802.11ac association, 390 Mbps TX and 780 Mbps RX. Target and boot checks matched on both sides of the read. Only the selected S22+ received commands. The shell returned Android's connection information. It supplied neither a contemporaneous firmware transaction nor a count of application bytes delivered.

**Factory Android path.** The service DEX was recovered from `com.android.wifi.capex` in the archived FYG8 system image. The outer and inner ZIP checksums verified after F2FS cluster decompression. The status command retrieves a WifiInfo object for printing. In the client-mode getter, the constructor copies the stored WifiInfo and returns it. In the independent update method, a positive TX poll updates the link-speed and TX fields, and a positive RX poll updates the RX field. The two conditions are independent. A missing rate can therefore leave an earlier positive value visible during that update. The factory code first tries the supplicant and falls back to wificond on a null result. Its HIDL implementation returns null from the signal-poll method. The vendor manifest and init service specify HIDL 1.4. Each July dumpstate listed a running HIDL 1.4 server and four reports that the AIDL instance was absent from the manifest. The separate HIDL connection-capabilities method reads channel bandwidth and maximum TX/RX stream counts. The D0 snapshot contained none of those fields. The factory code and historical service inventory establish the expected route. They leave the active APEX bytes and the transaction underlying the later snapshot unmeasured. [Upstream Android signal-poll routing](https://android.googlesource.com/platform/packages/modules/Wifi/+/refs/heads/main/service/java/com/android/server/wifi/WifiNative.java)

**Firmware and userspace units.** The shipped DHD station getter contains the `rate_info` query with a 256-byte buffer. Its ARM64 instructions check version 1 and a 12-byte declared length. It loads the TX and RX fields separately and multiplies each by five for the kernel's 100-kbit/s representation. The Samsung header describes these as the most frequently used rates in the firmware histograms. The shipped wificond station reader requests the TX and RX bitrate attributes and reads the 32-bit rate from each. Its signal-poll conversion divides by ten to produce integer Mbps. An isolated ARM64 replay of the arithmetic gave 390/780 Mbps for firmware values 780/1560. Values 867/1733 gave 433/866 Mbps after integer conversion. The replay exercised the numeric instructions with supplied inputs.

**Comparison with the integrated port.** Two guests started the same Debian station and associated with the private test AP. One loaded the module from the final channel-report archive. The other added a test-only reader for `rate_info` while preserving the station data returned to `iw`. Each guest ran ten station queries. The integrated port used last-frame `sta_info` rates in kbit/s and omitted the rate for a direction with no counted packets. The two firmware statistics could be changed independently.

| Modeled last-frame TX/RX | Modeled histogram TX/RX | Debian station query |
| --- | --- | --- |
| 54 / 24 Mbps | 390 / 780 Mbps | 54.0 / 24.0 Mbps |
| 390 / 780 Mbps | 390 / 780 Mbps | 390.0 / 780.0 Mbps |
| 866.7 / 433.3 Mbps | 390 / 780 Mbps, then 433.5 / 866.5 Mbps | 866.7 / 433.3 Mbps both times |
| 54 / 24 Mbps with no counted TX packets | 390 / 780 Mbps | RX 24.0 Mbps only |

The reciprocal zero-RX control returned TX only. An unsupported histogram query, a different version, and a different declared length all left the last-frame readings available. The instrumented guest excluded each of those replies from its histogram measurement. The unmodified guest sent zero histogram queries.

**The bitrate does not uniquely identify the PHY mode.** At 80 MHz the packaged kernel's VHT calculator reproduced 390/780 with one TX stream and two RX streams both at MCS 8 with short guard interval, or both at MCS 9 with long guard interval. Other combinations matched at 160 MHz. A separate ARM64 layout comparison found that the Samsung and port v7 station records each occupy 296 bytes. The generic port declares last-rate descriptors at offsets 284 and 288. In Samsung's v7 header both offsets fall inside the EHT supported-MCS bitmap at 280–295. Changing those capability entries alone left both `iw` rates unchanged. The version used in the phone's measured association remains unknown.

Private file digests, matched VHT tuples, guest transcripts and D0 bindings are indexed in `followup/station-link-rates/verified.json`. The test observer was confined to the guest. The channel-report archive remains the tested mainline image. The combined channel and rate findings were submitted for review in the original Carbon conversation. Turn 66 returned the provider quota error with a reported reset interval of 84 h 10 m 59 s and no review text.

## Can the Wi-Fi host stop before PCIe training?

Yes in the board-kernel guest. Two failures with different causes produced the same packaged Wi-Fi report. The RC0 platform driver had never received its probe callback in either case. A third guest ran the callback successfully. Its report distinguished a bound host with no visible root port.

Twenty ARM64 guests booted the kernel extracted from the final station archive. They used a virtual machine tree and test initramfs. The experiment reconstructed both interconnect paths from the archive’s g0q tree and the linked SM8450 object. The graph has 11 enabled providers, 150 nodes and 158 directed links. The memory path runs from the PCIe master through GEM NoC and LLCC to EBI. The CPU path runs from the application processor through GEM NoC to the PCIe configuration target. Both ends of each path carry tag 7. The fixtures used the kernel OPP and interconnect cores and Qualcomm aggregation function. Link status, provider hardware and the 125 MHz clock were modeled. The software bandwidth units are decimal kB/s. [Linux interconnect API](https://docs.kernel.org/driver-api/interconnect.html)

**Before and after link training.** The board caps RC0 at Gen2 ×1 but keeps three performance rows. The Qualcomm host requests the highest row before acquiring the remaining controller resources and starting the DesignWare host. With all providers synchronized, the two peak requests were 984,500/1 before training. They stayed there with the data link inactive, dropped to 500,000/1 at active Gen2 ×1 and to 250,000/1 at Gen1 ×1. Releasing the requests yielded 0/0. Delaying the last sync notification from the unrelated LPASS provider left the software aggregates at 2,147,483,647. Its notification alone exposed the pending Gen2 values. This initial floor and the OPP requests do not measure traffic or physical clocks.

An injected error on the first pre-training path left both measured peaks at zero. An error on the second path left the first at 984,500 when the helper returned. Rejecting the post-training Gen2 update left the earlier memory request in place until a later Gen1 update succeeded. These samples precede any subsequent driver cleanup. With the board’s parentless PCIe GDSC topology, the generic power domain recorded levels 3 and 64 across the transition, and the separate corner callback recorded no request. Adding a parent in a positive control produced corner callbacks. The applied voltage and the effect of other consumers on the handset remain unknown.

**Which late supplier matters?** The driver core automatically started the modeled RC0 callback when the missing memory interconnect provider bound. RC0 could already bind with the unrelated LPASS provider absent. A missing required power-domain OPP table took a different path. The OPP core returned `-ENODEV` during domain attachment, before the host callback. Repeating the order experiment with the SM8450 RPMh domain probe, all 13 domain slots, the board’s corner-table entries and the reciprocal GCC/QMP clock references gave the following results. ARC resource lookups and the hardware transport were simulated.

| Guest input | Observed before any explicit attach | Separate guest-only attach check |
| --- | --- | --- |
| RPMh table ready, then PHY binds | Host callback ran once and succeeded | Already bound |
| PHY ready, then RPMh table registered successfully | Kernel reported a missing OPP table. Host remained unbound after pending probe work and a further 1.5 seconds | Fresh attach succeeded |
| The modeled command DB lacked the graphics corner resource | RPMh probe returned `-ENODEV`. Host remained unbound after PHY registration | Fresh attach still found no usable host |

The ordering result is conditional. The station’s linked kernel registers command DB, the RPMh controller, RPMh power domains and the SM8450 interconnect driver at core init. The clock controller and PCIe host register later. The packaged platform-start script loads the QMP PHY from userspace. Driver registration gives an ordering constraint. It cannot establish when each provider finished binding on a physical boot. In particular, the graphics-resource failure was an injected control. No captured evidence here identifies a missing graphics resource on the phone.

**What the archive can report.** Three fresh guests used the unchanged `observe` and `pci-setup-log` programs extracted from the final RAM archive, with the modeled host at the board’s OF path and the observer’s driver argument set to the test driver. They performed no explicit reattach. The late-table and missing-resource guests both reported `host_unbound`, zero root and endpoint setup messages, and no kernel-log overrun. Successful platform binding without a modeled PCI bus reported `root_port_unobserved` and the same zero counts. The raw kernel stream distinguishes the provider outcomes. Neither packaged helper reports that cause. The early report records QMP driver registration, and the separate training-log script in the source tree is absent from this archive.

**Stock comparison.** The digest-checked FYG8 live tree and shipped PCIe module use the same CX/MX/clock tuple for Gen1 and Gen2 (64, 64, 19.2 MHz), and a different tuple for Gen3 (256, 256, 100 MHz). The module’s ARM64 instructions use the speed-indexed row for two regulator calls and a clock-rate call. With the captured DT property selection, the stock bandwidth-update branch requests 500 average and 800 peak on its single interconnect path for those three speeds. Stock controller votes and the port’s two aggregate paths have different consumers. Searching 42 retained stock log inputs for the two helper names or an interconnect summary found no direct runtime vote record. The phone’s known stock Gen2 link establishes neither its instantaneous vote nor a mainline probe result.

The private figures, raw board-Image logs, archive hashes and case-by-case verifier are indexed in `followup/rc0-opp-votes/verified.json`. The same-session Carbon question is in `carbon/rc0-opp-supplier-order.txt`. This result has local counterexamples and controls. An independent response from Carbon is pending its reported quota reset.

## Which power resources exist on stock, and can the board report distinguish the failure?

**The stock handset had all nine ARC resources needed by the SM8450 domain driver.** On one verified FYG8 boot, two bounded, unprivileged D0 observations found the regulator driver link for each resource and a registered regulator class device beneath every wrapper. Of 115 class links examined, 17 belonged to those nine wrappers, including one under `gfx.lvl`. The archived live tree names each resource and specifies the ARC regulator compatible. No other target received a command.

In the shipped ARM64 regulator module, that compatible selects type 1. Before registering the regulator, the probe looks up the resource by its DT name, requires a nonzero address and slave ID 3 (ARC), and checks that the auxiliary table has an even length from 2 through 32 bytes. The registered class children therefore give positive stock probe evidence for every distinct resource the modeled mainline driver queried. The injected missing graphics resource is a poor explanation for this stock boot. The mainline image still has to find the command database, bind its own controller and publish its OPP table in time. Neither D0 read measured a voltage or copied the database.

Four additional guests removed the command-DB lookup stubs. The station kernel’s built-in `cmd-db` driver bound to a guest reserved-memory node with the board’s compatible, size and no-map property. With nine synthetic ARC entries it returned the resources for all 13 domain slots, and the host callback ran when the PHY followed the power provider. With identical database bytes and the PHY first, the provider initialized but the host remained unbound during the observation window. Omitting the graphics entry yielded `-ENODEV` and presenting that entry as a different slave type yielded `-EINVAL`. The binary table and RPMh transport were simulated. The lookup, parsing and supplier registration used the board kernel or its SM8450 driver code. Private inputs and checks are indexed by `followup/rc0-opp-votes/cmd-db/verified.json`.

**The revised station archive distinguishes two causes of the same empty PCI report.** Its late-report helper resolves RC0, the QMP PHY and the RPMh power controller by their board OF nodes. It records the current driver links and timestamps errors from the kernel ring. An error must have kernel facility, matching platform-device metadata and the expected device name and message. A snapshot of a driver link describes the sampling instant. It does not date the original binding.

| Guest condition | RC0 result after 90 seconds | Evidence delivered to the collector |
| --- | --- | --- |
| Power table became available after the PHY | `host_unbound`, no PCI setup records | RC0 logged one missing-table error. The power driver link was present at sampling. |
| Power provider failed its graphics-resource lookup | `host_unbound`, no PCI setup records | The power driver had no link. Its `gfx.lvl` error preceded RC0’s missing-table error. |

Both guests ran the packaged SysV work service, late observer, SSH server and restricted reader. A second kernel received each complete report over modeled USB NCM after the actual 90-second observation window. The early and late files matched the same guest boot and their body digests. While the late report was pending the reader returned 75. An unsupported command returned 64. A repeat early read reproduced the original file.

Eight focused board-kernel controls checked successful binding, both failure orders, wrong RPMh slave ID, unrelated and similar messages, absent sysfs identity, an unavailable kernel log and exhaustion of the 8,192-read budget. Unattributed, other-device and userspace text produced no positive event. An incomplete scan reported partial coverage. Missing identity or an unavailable log supplied no event count for that condition.

Two independently packaged AP archives yielded identical boot images. Compared with the previous station archive, the extracted board kernel and DT were byte-identical and the only changed RAM member was `usr/libexec/pci-setup-log`. A further guest exercised the packaged Debian station with a modeled AP and completed all 64 bidirectional UDP exchanges while the collector read its reports. These tests cover the artifact, the report producer and the receiving side. Physical mainline enumeration, elapsed binding order, USB delivery and radio operation remain open.

The new H0 archive is under `followup/rc0-board-station/opp-report/`. The two stock read receipts, guest transcripts and byte checks are indexed by `followup/rc0-opp-votes/report/verified.json`. The follow-up question is saved for the original Carbon session in `carbon/rc0-stock-arc-and-sealed-report.txt`. A separate Codex reviewer verified the diagnostic attribution, negative controls and wire receipts and returned `PASS_GO` for the H0 reporting change. The provider’s last Carbon response reported a quota limit, and this follow-up has no new Carbon verdict.

## How does stock turn on the PCIe 0 power domain?

**Stock and the station kernel request power through different register bits.** The live FYG8 tree connects the Wi-Fi host’s `gdsc-vdd` supply to `gcc_pcie_0_gdsc`, with a CX regulator as its parent. Stock specifies bit 0 of a shared application-processor collapse-vote register for RC0. RC1 is assigned bit 1 of that same register. The station kernel’s compiled SM8450 descriptor uses bit 0 of the **local** GDSC control/status register instead. Both descriptions use the same local register for power status. A fresh same-boot unprivileged D0 saw the stock GDSC driver link, its registered regulator and the exact RC0 consumer link. The regulator state attribute was unreadable to that shell. No register was sampled on the phone.

Five host-side controls executed the factory module’s ARM64 regulator callbacks with RAM-backed regmap calls and simulated delays. With the stock properties, enable cleared only RC0’s bit in the shared vote, checked local power status, and set local retention bit 11 if it was initially clear. Disable restored RC0’s vote while preserving RC1’s bit. Omitting the vote property in a control selected the local collapse bit. The shipped callback timed out when its vote had no modeled power response. These results describe the selected software operations. The code in the upstream SM8450 clock driver also declares a local GDSC register and the retention/on states. [Linux SM8450 clock controller](https://raw.githubusercontent.com/torvalds/linux/master/drivers/clk/qcom/gcc-sm8450.c)

**The initial power state changes what the test can establish.** Ten boots used the extracted station Image, its actual Qualcomm clock-controller registration and GDSC driver, and a register model. A test-only comparator selected the stock vote register and mask while preserving the mainline retention policy. The table describes entry to the test host callback, before link training.

| Initial state and modeled response | Packaged SM8450 declaration | Shared-vote comparator |
| --- | --- | --- |
| Off, only the local request raises power status | Entered | Timed out |
| Off, only the shared vote raises power status | Timed out | Entered |
| Off, both outstanding requests must clear | Timed out | Timed out |
| Already on when the domain registers | Entered without a collapse-bit transition | Entered without a collapse-bit transition |
| Off, both controls matter but the shared vote is already clear | Entered | Timed out |

In a successful cold-start guest, runtime suspend completed with the modeled domain still powered and no further control writes. The mainline retention/on declaration leaves a software disable without a collapse write. The stock regulator’s disable callback has different behavior. These controls leave the handset’s actual power arbitration and its state at loader handoff unresolved. A published SM8450 development-board test observed interrupts from PCI endpoints with an out-of-tree DT. It gives a separate example of working SM8450 PCIe, with no measurement of the g0q handoff or its collapse bits. [Developer’s SM8450 board test](https://lkml.rescloud.iu.edu/hypermail/linux/kernel/2212.2/05431.html)

**The built-in host driver can stop on either side of its probe callback.** Eight further boots traced the actual Qualcomm and DesignWare functions in the packaged kernel. In the shared-vote-only model the unmodified GDSC enable returned `-ETIMEDOUT`. The RC0 device appeared in the kernel’s deferred-probe list and `qcom_pcie_probe` never ran. The late report returned `host_unbound` with zero for all three OPP/RPMh error counters. The raw kernel log identified `pcie_0_gdsc` as stuck off. Those counters do not cover this warning.

When the domain acknowledged the selected request, the real Qualcomm host callback ran. With the board’s twelve clock names and reset index, framework-backed test suppliers and a modeled PHY, resource acquisition and PHY initialization succeeded. The callback entered `dw_pcie_host_init` and returned `-ENODEV` with the deliberately incomplete PCI windows. In controls, omitting the PHY provider or making its init return an error stopped the host before DesignWare entry. The same final `host_unbound` can therefore follow an actual host probe and successful power-domain startup.

Four order controls also separated power timeout from the earlier missing-OPP-table case. After a power timeout, raising modeled status alone left RC0 waiting during the 400 ms observation. Binding one unrelated test device then triggered a normal driver-core retry and the host callback succeeded. With power still low the retry left RC0 deferred. After the missing-OPP-table error, binding that unrelated device did not trigger the host callback, even though the power provider had since registered. The controls did not explicitly reattach RC0.

The next board discriminator is a same-boot observation of the named GDSC warning and RC0’s deferred state or entry into the host callback. A successful warm bind on its own cannot identify which bit woke the domain. The verified stock module, live-tree link, D0 bracket, 22 board-Image guest transcripts and five stock callback replays are indexed in `followup/rc0-opp-votes/gdsc/verified.json`. The primary board image remains the preceding station package. The original Carbon session received the stock ARC, sealed-report and collapse-vote findings on turn 67. The provider reported 82 h 32 min until quota reset and returned no review text.

## Does a cold root port enumerate the endpoint and route its interrupt?

The packaged station kernel ran its built-in Qualcomm and DesignWare PCI drivers with the board's five register resources and PCI window sizes. A RAM-backed controller supplied emulated registers, headers and link status. The test relocated PARF outside usable guest RAM. Three exploratory boots had failed earlier with a resource conflict because the virtual machine restored its default memory range. Correcting the guest's usable-memory declaration allowed the actual host probe to return zero. The first positive trial began with an active link.

In the cold trial, the endpoint initially returned all ones. The model exposed the endpoint after the domain and PHY powered up, GPIO 80 went high, GPIO 94 was asserted and released, and the controller selected root mode and enabled training. The board slot regulator specified a 200 ms startup delay. The guest recorded 305.584 ms from enable to reset release. The kernel enumerated root port `17cb:0110` and endpoint `14e4:4441`. Removing the slot supply or reversing reset polarity left only the root port even though the host probe succeeded. With the board IOMMU map present, the Qualcomm driver disabled PARF bypass and wrote SID table slot 21. Removing the map left bypass enabled and the endpoint still enumerated. No endpoint DMA was exercised by these headers.

For the interrupt trial Linux allocated one MSI for the endpoint. Three separate virtual PCI senders issued the message programmed into its capability. Each sender used the ordinary QEMU EDU interrupt registers. The virtual ITS recorded the incoming transaction's requester ID. The following counts are cumulative calls to the endpoint's registered Linux handler. [QEMU EDU specification](https://www.qemu.org/docs/master/specs/edu.html) and [QEMU PCI requester-ID implementation](https://github.com/qemu/qemu/blob/v10.2.1/hw/pci/pci.c)

| DT configuration | Linux ITS device registration | After sender 0x5980 | After sender 0x5981 | After sender 0x0100 |
| --- | --- | ---: | ---: | ---: |
| Both board MSI map entries and mask | 0x5981 | 0 | 1 | 1 |
| Root entry only, same mask | 0x0100 | 0 | 0 | 1 |

Removing the entire map while preserving the board's eight named split MSI interrupts selected the DesignWare internal receiver. The kernel programmed message address `0x60100000`. Pulsing the modeled parent SPI with status absent, present and absent yielded cumulative counts of 0, 1 and 1. An early RAM model failed to clear write-one-to-clear status and caused repeated callbacks. Only the corrected run supplies the counts above. Removing both the map and the split interrupts instead made host setup return `-ENXIO`.

The receiving-side results complement the earlier stock D0 measurement of four additional interrupts on the FYG8 endpoint's ITS-MSI vector. There was no new handset read or boot in this unit. Neither the physical radio's requester ID on mainline nor its DMA is measured here. Cold-sequence transcripts, both ITS traces, the internal receiver comparison and input digests are indexed in `followup/rc0-opp-votes/dw-cold/verified.json`. The new review prompt is retained for the original Carbon session. Turn 67 returned a quota message and supplied no review of these results.

## Can that same endpoint carry a Debian station's traffic?

Yes in the guest. The extracted station kernel ran its Qualcomm host driver, enumerated a functional VFIO-user endpoint at `0000:01:00.0`, sized its BARs, loaded the packaged brcmfmac port and exchanged traffic with a separate ARM64 access point. The adapter presented the endpoint's actual configuration space at the DesignWare child window and relocated the 61 MiB PCI memory aperture to QEMU's decoded PCI region. Linux assigned 64 KiB to BAR0 and 4 MiB to BAR2. An inner PCIe port preserved the endpoint's PCIe capabilities. An outer virtual bridge supplied requester ID 0x5981 to QEMU's ITS. This arrangement exercises the board kernel's PCI and Wi-Fi software together. The physical iATU, QMP, SMMU, radio firmware execution and RF path still require handset measurements.

| Control | What reached the guest or the radio peer |
| --- | --- |
| Full board MSI map, endpoint sent 0x5981 | The peer matched the firmware image and calibration data, acknowledged all 52,292 external CLM bytes, and returned 78 control replies. Both the virtual ITS trace and the Linux Wi-Fi IRQ count recorded 78 interrupts. Debian reported a managed interface. |
| Same endpoint, DT changed only the endpoint's ITS DeviceID to 0x5980 | The peer matched the same image and calibration data, produced the first `cur_etheraddr` reply and sent MSI as 0x5981. Linux registered 0x5980. The driver failed that query with −5 and tore down setup. |
| Full MSI map, removed the IOMMU map | The managed interface still appeared with PARF bypass enabled and no occupied SID slot. Guest DMA uses shared memory here. This control rules out treating successful traffic in this fixture as validation of Qualcomm SMMU translation. |
| Ordinary PCIe topology with both sender and registration at 0x0100 | Firmware exchange, all CLM acknowledgements and a managed interface also succeeded. |
| Legacy bridge directly above the endpoint | The same BAR sizes appeared, but QEMU hid its PCIe capability, the guest classified it as a conventional endpoint, and the driver returned −95 before image transfer. [QEMU VFIO capability handling](https://github.com/qemu/qemu/blob/v10.2.1/hw/vfio/pci.c) |

With the full board MSI map, the station's packaged ifup path completed association and obtained an IPv4 lease. The separate AP confirmed authorization and one matching pairwise key. Both applications checked all 64 UDP request/reply payloads. On this run the peer counted 3,888 DMA operations and 308 interrupt deliveries, matching the virtual ITS writes and Linux hard-IRQ count. Two earlier traffic attempts had produced a managed interface but no association. The test launcher lost quotation marks in its temporary supplicant profile. Restoring that profile fixed the test without changing the station package.

The functional guest boot used a test init, a virtual root and PHY, and an inert IOMMU provider. With that provider described, the kernel logged that it ignored a deferred dependency at timeout before binding the PCI Wi-Fi driver. The no-IOMMU-map control bound earlier. The next guest discriminator is DMA through an enforcing IOMMU, with a matching stream versus an unmatched stream, while preserving the observed interrupt route. The managed-interface report, independent AP and station transcripts, model counters, ITS trace, and station package digests are indexed in `followup/rc0-opp-votes/dw-vfio/verified.json`. No physical device command was issued in this unit. The original Carbon session has no new verdict on this experiment.

## Can DMA completion be distinguished from interrupt delivery?

The same station kernel and cold Qualcomm PCI host ran three controls with an enforcing virtual Arm SMMUv3 and an in-process QEMU EDU PCI function. Linux assigned the endpoint to a translated domain with strict invalidation. The test driver allocated a coherent buffer and submitted two 256-byte transfers, first from guest RAM into the device and then back into a separately initialized destination. Each transfer requested an interrupt. The Linux IOVA-to-physical lookup and the independent SMMU hardware trace agreed on the two data addresses in both successful copies. [QEMU EDU DMA registers](https://www.qemu.org/docs/master/specs/edu.html)

| Stream registered with the SMMU | Endpoint ID registered with the ITS | 256-byte destination | Writes reaching the ITS | Linux IRQs |
| --- | --- | --- | ---: | ---: |
| Virtual topology's 0x5981 | 0x5981 | All bytes matched | 2 | 2 |
| Board's 0x1c01, sender still 0x5981 | 0x5981 | Initial fill preserved | 0 | 0 |
| Virtual topology's 0x5981 | 0x5980, sender still 0x5981 | All bytes matched | 2 | 0 |

The device cleared its command-busy flag in all three trials. With the mismatched DMA stream, both Linux and QEMU recorded an unassigned-stream event for 0x5981. In the wrong-ITS case DMA and MSI-doorbell translation both succeeded, but the handler received neither message. These controls distinguish a completed command register, a verified data copy and a delivered interrupt.

The board DT declares a Qualcomm SM8450 SMMU-500 with two-cell stream specifiers. The virtual machine uses an SMMUv3 with a one-cell specifier and a different source-ID path. The board ID in the second row deliberately mismatches that virtual sender. Applying the enforcing model directly to the functional VFIO-user radio stopped before guest execution because QEMU 10.2.1's SMMUv3 backend cannot provide its required DMA-map notification. The three EDU trials establish translation with an independent PCI function. The functional Wi-Fi radio behind an enforcing translator, and the physical board's separate stream and MSI IDs, remain open. Private input digests, guest logs, SMMU transactions, ITS writes and the VFIO-user startup diagnostic are indexed in `followup/rc0-opp-votes/dw-iommu/verified.json`.

## Which DMA policy does the stock Wi-Fi endpoint select?

Two unprivileged D0 observations identified the same FYG8 Android boot before and after the fixed reads. The bound `pcieh` PCI function had a sysfs link to the applications SMMU at `15000000`, a link to IOMMU group 37, and a reciprocal group membership entry for the endpoint. Neither observation exposed the running domain type. The second also checked the group's reserved regions, which were unreadable. Seven distinct timestamped registration messages in 40 retained kernel captures and two dumpstates reported five different group numbers. The PCI function, its driver and its supplier link provide a stable way to locate the group. The number varies between observations across boots.

The live PCI function's `of_node` resolved to `pcie0_rp/cnss_pci`. Both the selected stock tree and the separately captured live FDT give this node `status=disabled`. The PCI function still enumerated and acquired this node. Its group phandle resolves to `fastmap`, with a 256 MiB IOVA pool at 0xa0000000–0xafffffff and a 4 KiB MSI reservation request. The separate WLAN glue node specifies `qcom,iommu-dma=disabled`. Using that node to infer the PCI device's policy gives a different answer.

Five host-side executions ran the factory `arm_smmu.ko` ARM64 default-domain selector with simulated DT lookups. The actual PCI node and group returned `IOMMU_DOMAIN_UNMANAGED` (1). The WLAN glue returned `IOMMU_DOMAIN_IDENTITY` (4). Removing the group reference returned the ordinary DMA domain (3). Substituting `atomic` also returned 3, while `bypass` returned 1. Thus the integer alone cannot distinguish fastmap from bypass. The observed OF link plus the named policy explain the selection. A live handset translation, its DMA operations table and the address of an individual Wi-Fi transfer remain unmeasured. The raw identity brackets, archived registration messages, live-tree digest, module digest and selector results are in `followup/rc0-stock-iommu/`.

## Does the functional radio work with enforced DMA and distinct stream and MSI IDs?

**Yes in the guest.** The extracted board kernel ran the Qualcomm/DWC host and the packaged brcmfmac station. A test-only virtio-IOMMU module supplied a translated DMA domain. QEMU started with IOMMU boot bypass off. The radio itself requested mapped guest memory through VFIO-user. An inner PCI bus provided DMA stream 0x1c01, while the outer bridge presented requester 0x5981 to the virtual ITS. Linux still enumerated the radio at `0000:01:00.0`. The final run used both five-cell IOMMU entries from the board with the provider phandle replaced. The surrogate accepted the zero second specifier cell. The Qualcomm driver wrote the expected SID table word in slot 21. The surrogate topology supplies the two identities and leaves their generation by physical g0q hardware open. [QEMU virtio-IOMMU implementation](https://github.com/qemu/qemu/blob/v10.2.1/hw/virtio/virtio-iommu.c) and [QEMU PCI requester and IOMMU routing](https://github.com/qemu/qemu/blob/v10.2.1/hw/pci/pci.c)

| Guest setup | Independent observations |
| --- | --- |
| Correct DMA stream and ITS ID, PCI DMA aperture restricted to the stock pool | The translator attached the endpoint as 0x1c01. The radio completed 3,888 DMA accesses, all inside the stated pool, and the ITS received 308 messages from 0x5981. The separate AP confirmed a matching pairwise key. Debian obtained an IPv4 lease and both applications verified 64 UDP round trips. |
| Changed only the endpoint DMA entry to 0x1c02 | Linux registered the intended ITS ID. The radio accepted the uploaded image and board data, but completed zero DMA accesses and sent no MSI. The first control query failed. |
| Changed only the endpoint MSI entry to 0x5980 | The translator attached stream 0x1c01. The radio completed 138 DMA accesses, processed the first control command and sent one message from 0x5981. The guest failed the first query. |
| Removed the stock-sized DMA aperture in a working matched-ID control | Both applications still verified 64 round trips. All 3,888 radio DMA accesses fell outside the stock pool. |
| Reduced the aperture to 64 KiB | Ring-buffer allocation failed before the first control command. The peer had already matched the firmware and board data. |

The virtual PCI DMA aperture is a bench input. The stock vendor property and mainline PCI `dma-ranges` use different bindings. The 256 MiB run establishes compatibility with that address interval. The unrestricted run also carried traffic. A first attempt stopped after exhausting the peer's 128-region allowance. Raising that host-fixture limit to 2,048 allowed the unchanged station to complete initialization. The final two-cell run peaked at 246 mapped pages. After a normal driver unbind the map/unmap trace retained only the virtual ITS doorbell page.

**Early failure exposed a port cleanup defect.** When ring allocation or the first firmware command failed, the packaged driver removed the device before initializing its reset work. The scheduling path already tests whether the work function exists. The removal path attempted synchronous cancellation and the kernel warned in `__flush_work`. The [one-line port change](../../workspace/public/src/mainline/s22plus_wifi_h0/g0q-early-probe-reset-work.patch) applies the same initialization check during removal. Both original failures remained visible after the change, and both completed cleanup without the warning. After successful traffic, kernel probes on the removing thread recorded entry to the cleanup helper, a call to `cancel_work_sync` and return from that helper. The device then unbound.

The corrected 198-member station RAM changed only `brcmfmac.ko` and reproduced byte-for-byte on repacking. The completed traffic and removal tests used that RAM with the extracted board kernel and a bench init. Two independent assemblies of the corrected outer boot archive were byte-identical. Extracting both recovered the previous board kernel, the previous board DT and the corrected RAM. The loader passed 20 host qualification cases plus EL1 and EL2 entry and the expected EL3 rejection. The private build and round-trip results reside in the isolated host checkout recorded in `followup/rc0-opp-votes/dw-virtio-iommu/cleanup/outer-verified.json`. The work issued zero transfer or boot commands. The guest transcripts, per-access pool counts, mapping ledger, input hashes and corrected RAM receipt are indexed in `followup/rc0-opp-votes/dw-virtio-iommu/verified.json`. Original Carbon conversation turn 68 received the stock policy, functional DMA, separate-ID tests and cleanup findings. The provider returned a quota error with 81 h 24 min 56 s until reset and no review text.

## Can the Wi-Fi endpoint appear before its applications SMMU is ready?

**Yes in the board-kernel guest. The stock handset log shows a different order on one boot.** In one July FYG8 AP kernel log, the applications SMMU reported 113 stream-matching groups at 0.987244 s. Linux reported the Qualcomm root port at 3.589449 s and the Broadcom endpoint at 3.678282 s. The stock Wi-Fi driver joined an IOMMU group at 3.740614 s. The chip response and successful CLM load followed at 13.980769 s and 14.039678 s. All six messages occur in one ordered section with no intervening timestamp reversal. A group registration message does not identify an individual DMA transaction.

The stock live tree and the station DT have the same 97 interrupt triples for the applications SMMU, including one global interrupt. Stock also specifies upper limits of 78 context banks and 120 stream-matching groups. The factory configuration-probe instructions reference both property names. Samsung's source prints the group count before applying its upper limit. The logged 113 is below 120. Neither the 97 interrupt entries nor the cap of 78 measures the number of physical context banks. The search covered 40 distinct kernel captures and two dumpstates. Only the single section above yielded the group-count message, and none yielded an attributable context-bank count.

**The station's built-in MMU-500 implementation waits for SCM.** The station DT connects the secure-channel manager (SCM) through AGGRE2 NoC to the memory controller's virtual interconnect. The guest used the real Linux SCM, Qualcomm/DWC PCI and Qualcomm Arm SMMU drivers, the board interconnect graph with modeled suppliers, RAM-backed controller registers and remapped guest IRQs. Before the suppliers arrived, both SCM and the SMMU waited. With the full path, SCM bound, the SMMU registered and the endpoint acquired a translated DMA domain with stream 0x1c01. A test PCI driver mapped a page through the DMA API. The SMMU driver's software page-table lookup returned the expected physical base and byte offset, and lookup returned zero after unmapping. The virtual radio did not transfer that page. The guest SCM reported unsupported shared-memory bridge operations. The experiment measures the Linux dependency chain. An upstream Qualcomm implementation also explicitly defers until SCM is available. [Upstream Qualcomm Arm SMMU driver](https://github.com/torvalds/linux/blob/v6.12/drivers/iommu/arm/arm-smmu/arm-smmu-qcom.c)

All the following controls still enumerated the Wi-Fi endpoint. With the AGGRE2 supplier absent or its requested port invalid, SCM deferred and the SMMU reported that SCM was pending. With SCM bound, providing one global IRQ and no context IRQ, one context IRQ for 96 modeled banks, or no translation stage each stopped the SMMU for a different reason. The late PCI test saw no domain in each case. With 113 modeled stream groups, copying the two stock limit properties into the mainline DT still yielded 96 banks when the model advertised 96, and 78 when it advertised 78. The model supplied both bank counts. Initial standalone SCM trials using the default VM configuration timed out; the completed Qualcomm cases used virtual EL2 support. A separate generic Arm match registered without SCM and is excluded from the Qualcomm positives.

### Does late supplier registration repair an already bound endpoint?

| State at supplier arrival | Result before any manual guest rebind |
| --- | --- |
| Supplier arrived before the deferred-probe timeout | The test PCI driver acquired the translated domain and verified its page mapping. |
| A passive driver had already bound with no domain and issued no DMA | SCM and SMMU bound later. The endpoint still had no observed supplier link or domain. An explicit unbind and bind in the guest then attached the domain and the page test passed. |
| The passive driver had declined to bind with `-ENODEV` | The endpoint acquired a group automatically. The driver remained unbound until a later bind. |
| The test driver instead returned `-EPROBE_DEFER` | The driver retried and verified the page automatically after the supplier appeared. With the supplier permanently unavailable, it stayed unbound. This was a host test driver. |

**Even working traffic can hide this ordering.** With a permissive virtual radio that could use guest memory directly, the packaged brcmfmac station reached a managed interface before SCM and the SMMU bound. In a two-guest WPA2 test, the independent AP checked UDP request 17 and held its reply. The station reported association and no endpoint DMA-domain link. After SCM and SMMU both bound, the station still reported association and no endpoint domain. The AP then released the reply, and both applications verified all 64 exchanges. The peer recorded 4,093 successful accesses, all outside the stock IOVA pool. In contrast, a virtual backend requiring explicit mappings completed zero DMA accesses before the first control query failed. The later provider registration gave the now-unbound endpoint a group. These two data paths delimit what a working interface or packet count can establish. Packet transfer through the physical g0q SMMU remains open.

### What can the boot report distinguish?

The [observer update](../../workspace/public/src/mainline/s22plus_wifi_h0/g0q-apps-smmu-observer.patch) adds SCM and applications-SMMU platform binding to the late report. Each endpoint sample reports the observed DMA supplier and domain after its existing host ancestry, PCI identities and live header checks. The supplier is identified through its OF node. Reading the domain requires the endpoint's reciprocal group membership. A wrong root identity withheld both fields. A different IOMMU provider with a real translated domain reported `supplier=other domain=DMA`.

Independent collector guests fetched the early and late files through authenticated SSH over virtual USB NCM. With the working provider, all three early samples and the late sample reported `supplier=apps_smmu domain=DMA`. In the missing-AGGRE2 run both headers still matched, while both DMA fields were unobserved and the late report showed both providers unbound. The collector verified each file against its originating boot and digest.

Only the two observation tools changed in the 198-member RAM. Two outer boot archive assemblies reproduced identical bytes; extraction matched the previous kernel and DT and the updated RAM. The loader passed 20 qualification cases and the EL1/EL2/EL3 entry checks. Collection on a handset boot of this image is still open. The verified evidence is in `followup/rc0-smmu-provider/verified.json` and `outer-verified.json` in the same directory. This unit used archived handset evidence and issued zero handset commands. Its follow-up prompt is retained for the original Carbon conversation; turn 68's quota response remains the latest provider result.

## Can the station wait for DMA before touching the chip?

Yes, on the modeled g0q root complex. A late IOMMU separated PCI enumeration from the first safe opportunity to use translated DMA. In the baseline, ordinary PCI probe returned success before the supplier existed. The peer had already received the firmware and board parameters. It processed zero firmware control commands, even after the supplier appeared during the observation.

The [prospective driver change](../../workspace/public/src/mainline/s22plus_wifi_h0/g0q-pcie-defer-unmapped.patch) defers the PCI core's first probe for the Broadcom BCM4389 on the g0q Qualcomm RC0 host until the endpoint has a DMA-type IOMMU domain. It tests domain type. The identity of the provider, stream routing, effective translation and interrupt delivery each need separate observations.

| Supplier in the enforced-DMA virtual radio test | Probe and application result |
| --- | --- |
| Already registered | One probe entered chip attach and succeeded. Both applications verified 64 UDP exchanges. |
| Registered after the ordinary deferred-probe timeout | The first probe returned −517 before chip attach. After provider registration the PCI core retried without a rebind, driver reload or PCI rescan. The peer acknowledged the entire 52,292-byte CLM. Both applications verified 64 UDP exchanges. |
| Withheld for the observation | One probe returned −517. The peer saw zero chip reads, firmware bytes and DMA accesses. |

**A registered supplier can still have the wrong domain type.** With the virtual supplier present, setting the unbound endpoint group to identity before loading the station driver gave two deferred probes and zero chip accesses. Switching that group to translated DMA after the usual retry timeout changed its reported type but did not trigger another probe in the observation window. In a matched control, explicitly requesting one PCI probe after that switch reached chip attach and both applications verified 64 UDP exchanges. A group set to DMA with a flush queue (`DMA-FQ`) before driver load also passed all 64 exchanges. The controls changed the individual group's policy inside the VM and read it back. Two earlier command-line attempts left the domain at its compiled default because the board kernel forces its own command line. These observations bound the automatic-retry claim to provider registration. The four checked traces are in `domain-verified.json` alongside the main verification receipt.

The same revised module passed 64 UDP exchanges on the generic PCI host. A separate first-draft experiment changed the board identity without providing a matching firmware configuration and ended in a guest Oops. It provides no compatibility result for that board.

**Cold resume required a correction.** In the first draft a PM callback could return −517 after tearing down the old device. Independent review found the direct caller and confirmed the fix. The revised check runs only with an ID supplied by PCI core matching. In a separate generic-host suspend test, a kernel probe observed the actual cold resume call with a NULL ID. The peer accepted a second firmware and calibration transfer, and a second wiphy appeared. The unmanaged client re-associated but had lost its IP address. The AP and station verified another 64 exchanges after address restoration. An earlier test fixture advertised no visible BSS. A second fixture failed its second revision capture by trying to create the first generation's file again. The corrected recorder kept both generations' original bytes in distinct files. With Debian's managed interface lifecycle and the revised module, the AP changed the lease and DNS server during sleep. After the same direct cold probe, the station acquired the replacement address, used the new DNS answer and completed 64 further AP-checked UDP exchanges without a client repair command.

The change addresses early direct-DMA binding on this specific probe path. Reassess it when the kernel, board DT or provider policy changes. Retire it if the underlying ordering guarantees a translated domain before chip access under both ready and late supplier conditions. Two independent archive assemblies reproduced the same prospective boot payload. Exactly one of the 198 RAM members changed. The extracted kernel and DT matched the previous archive, and the loader passed 20 qualification cases and the three exception-level entry checks.

### Which Wi-Fi buffers did the Qualcomm SMMU actually map in the guest?

The board kernel ran its Qualcomm ARM SMMUv2 driver against modeled registers. A separate diagnostic build inspected only buffers allocated by brcmfmac. The index block and five common rings covered 33 sampled positions across page boundaries and final bytes. At every position the kernel's IOMMU translation matched the independently derived backing page and differed from the device-visible address. The peer observed all five published ring addresses and the four index group offsets. Its first request was a four-byte read at offset four inside the 56-byte index block.

The direct-memory peer could not complete that translated request. The first firmware control query timed out. All six buffer bases lost their mappings on release. Repeating the experiment with only the virtual PCI DMA aperture restricted to the stock-sized 256 MiB interval moved all six allocations into that interval and gave the same read failure. The page-table result and the earlier 64-exchange virtio-IOMMU result are from separate experiments. Handset DMA transactions through the physical applications SMMU remain open.

Private evidence is under `followup/rc0-station-dma-order/`. The verification receipt binds the probe traces, peer observations, buffer comparisons and build digests. The archive qualification is in `revised/outer-verified.json`. This unit issued zero handset commands. The original Carbon conversation has a pending review of these results following the provider quota response at turn 68.

## Which ring address did the stock handset publish to its firmware?

The FYG8 driver offered a **512 KiB device-to-host debug ring** to the BCM4389. In nine distinct timestamped Wi-Fi starts, the request specified 256 entries of 2,048 bytes. Its full address interval fell inside the selected stock device tree's 256 MiB Wi-Fi IOVA pool. Each request received a successful create reply for ring 3 with the debug-ring request ID. The acknowledgements establish acceptance of that descriptor. Actual debug data written to the advertised buffer and address translation for an individual transfer remain unmeasured.

The address appeared on an untimestamped continuation line immediately after the request announcement. The retail module's ARM64 request function references that exact multiline format. The [stock log parser](../../workspace/public/src/mainline/s22plus_wifi_h0/stock_startup.py) now checks the adjacent descriptor's ring number and the matching successful completion before reporting geometry. It publishes the full-interval range check and omits the actual address. The private corpus included 40 distinct retained kernel files and two dumpstates. Their 15 descriptor lines included overlapping captures; 14 observations could be joined from CPU release through the reply, yielding the nine distinct release timestamps. A [published DHD implementation](https://android.googlesource.com/kernel/amlogic-tv-modules/dhd-driver/%2B/refs/tags/android-tv-10.0.0_r0.1/bcmdhd.100.10.315.x/dhd_msgbuf.c) also shows how the host copies the ring base and dimensions into its control request.

**Separately, the mainline guest used a larger index buffer when presented with the stock queue counts.** The earlier enforcing radio fixture advertised two TX flows, four submission queues and three completion queues. With 40 flows, 43 submission queues, four completion queues and four-byte indices, brcmfmac allocated a 376-byte index block. The four published offsets were 0, 172, 344 and 360. The ARM SMMUv2 guest matched all 33 sampled translations across six buffers and removed their mappings after the direct-memory peer failed its first translated index read. The 376-byte index block serves the common and flow ring indices. It is a different allocation from the stock 512 KiB debug ring.

With the enforcing virtio-IOMMU peer and ordinary Debian coldplug, the AP and station verified all 64 UDP exchanges using the larger layout. The ordinary sender used one flow for its application datagrams. Changing the socket priority round-robin across 0, 1, 4 and 6 exercised four distinct TX flows, each carrying 16 independently checked datagrams. The station's driver and retail assets were unchanged. A further four-priority control with only two advertised flows associated and obtained a lease. The peer observed request zero. The harness timed out before the first application checkpoint, leaving the subsequent cause unresolved. This test series exercises four active flows in the larger layout; the firmware's behavior without the debug ring on a mainline handset boot remains open.

The private receipts are in `followup/stock-ring-geometry/stock-observed.json` and `verified.json`. The unit used archived stock evidence and isolated guests with no new handset commands.

## Does stock record the debug worker actually consuming an item?

The handset records the log worker running. In six distinct timestamped flush sequences, the caller requested a flush, the named logtrace kernel thread printed its flush marker, and the caller confirmed completion. The worker PID in decimal matched the hexadecimal identifier in the request and completion. The interval from request to confirmation ranged from 13 to 357 microseconds.

A flush can complete when there are zero items to drain. The stock driver can also skip processing during a dongle reset and then acknowledge the flush. The shipped ARM64 module contains direct calls from the logtrace thread to the EDL processor and from the EDL record decoder to the common event decoder. The ordinary host-event and separate info-buffer paths also call that common decoder. None of the 40 retained kernel files or the kernel sections of the two dumpstates contained the EDL-specific positive work-count or progress markers referenced by the shipped consumer. These observations establish thread activity and the earlier successful ring creation. Whether this handset consumed an individual debug-ring payload remains open.

## Can the station report identify the firmware build it queried?

Eleven distinct stock kernel timestamps carry a firmware banner with version 20.82.44 and the same trailing build ID as the FYG8 STA binary's embedded release tag. In the selected brcmfmac source, preinit requests the firmware version and caches the last space-delimited token on the first line. The driver's ethtool callback returns that cached value and the PCI device name. A version number alone does not establish the build ID.

The [report helper](../../workspace/public/src/mainline/s22plus_wifi_h0/debian/firmware-id.c) reads the cached ID after the [station producer](../../workspace/public/src/mainline/s22plus_wifi_h0/debian/start-station) has matched a managed interface to the endpoint. It checks both the driver name and PCI bus identity. The sealed report records a matching FYG8 ID, a different syntactically valid ID, or an unobserved ID. Station and link results remain independently observable. The helper makes one ethtool request. The common kernel ioctl path takes and releases a runtime PM reference on the parent. The driver's callback issues no additional firmware request. An ID match measures the token reported by the firmware; it cannot authenticate the executing bytes.

| Guest input or observation | Cached ID in the retrieved station report | Functional result |
| --- | --- | --- |
| Modeled firmware reports the FYG8 token | `matches_fyg8` | Managed station, 64 verified UDP exchanges |
| Same version string with a different valid build ID | `different_id` | Managed station, 64 verified UDP exchanges |
| Firmware reports only the version number | `unobserved` | Managed station, 64 verified UDP exchanges |
| Helper absent or deliberately too slow, two separate guests | `unobserved` | Both managed stations passed 64 verified UDP exchanges |

In a separate board guest the firmware rejected its normal version query during driver initialization. The station's observation window expired with both the cached ID and managed interface unobserved. In the slow-helper test BusyBox interrupted a sleeping process. It does not establish an upper bound for a kernel PM stall.

In all five cases a second guest retrieved the station report over authenticated virtual USB. Its contents and checksum matched the producer's copy. The functional radio saw one ordinary firmware version query per boot. A further test used the Qualcomm RC0 host with the delayed enforcing IOMMU and stock queue counts. After automatic probe retry it reported the matching ID and exchanged 64 verified UDP datagrams across four TX flows.

The prospective RAM adds the ARM64 helper and updates the station producer. The other 197 previous members stay byte-identical. Two host archive builds reproduced the same bytes, the extracted kernel and DT matched the previous candidate, and the loader passed 20 qualification cases and all three exception-level entry checks. The receipts are in `followup/stock-edl-consumption/verified.json` and `outer-verified.json`. No handset command or mainline handset boot was performed in this unit.

## Can the packaged PCIe PHY start the station, and what identifies a timeout?

**The archived handset logs contain 197 complete stock RC0 power-on sequences.** Each has reset assertion, a PHY readiness report, reset release and link initialization in that order and in the same task. The 40 distinct kernel captures and two dumpstates overlap. The count uses distinct timestamp tuples, including 186 beginning after 16 seconds of uptime. The PHY reported one retry in 191 sequences and zero in six. Reset release preceded link initialization by 13.852–27.581 ms. These are elapsed times between stock log messages; the electrical transition and mainline timing on the handset are unmeasured.

The station image's embedded kernel config enables the Qualcomm PCIe host, SM8450 GCC and Qualcomm RPMh regulator drivers as built-ins. The Qualcomm QMP PCIe PHY is a module, and the station RAM contains the exact module matching the packaged SM8450 Gen3 ×1 compatible. An integrated guest ran that unmodified module through the packaged platform startup, followed by the real Qualcomm host and brcmfmac. The fixture retained the board's five clock names and GCC selectors, PHY reset selector, assigned rate and regulator supply names. It provided a RAM register window, synthetic clock/reset suppliers and fixed 880 mV and 1.2 V rails. The [Linux QMP binding](https://github.com/torvalds/linux/blob/v6.12/Documentation/devicetree/bindings/phy/qcom%2Csc8280xp-qmp-pcie-phy.yaml) describes the PHY interface. Register values, power state and link transitions on a physical g0q board require separate evidence.

| Modeled PCS readiness | What the guest observed |
| --- | --- |
| Ready through initialization | The QMP module bound, the host enumerated the BCM4389 and the late DMA provider triggered station probe. The AP and station verified 64 UDP exchanges on four TX flows. |
| Changed from busy to ready after the module wrote its start controls, during the poll | The first host initialization continued. The AP verified all 64 exchanges. |
| Busy throughout the poll | The PHY module remained bound. Power-on timed out, RC0 stayed unbound and the peer observed no firmware image. |
| Ready only after the timeout | Clearing the bit changed the register value. RC0 remained unbound during observation, including after the DMA provider was registered. In a separate guest, one explicit host probe after the change enumerated the endpoint and restored the full 64-exchange path. |

At the guest barrier the readback matched all 76 mainline table entries. With reset clear, power control 3 and start control 3, 76 of the 79 final values also matched stock. The three known tuning differences remained. A first fixture stopped its simulated link response at module-registration time. It bound the host without exposing the endpoint. The full traffic trials kept the modeled link response available for the late PHY startup. The packaged GPIO witness also returned no device on the virtual pin controller; the fixture supplied those pins. None of these guests measures physical PLL lock.

**The late report can now distinguish a prior PCS timeout from current driver binding.** The [observer update](../../workspace/public/src/mainline/s22plus_wifi_h0/g0q-qmp-pcs-timeout-observer.patch) requires the exact PHY node, platform device metadata, driver prefix and timeout message. Four independent collector guests retrieved and verified the sealed report over virtual USB. Normal startup reported zero timeouts. A held-busy PHY reported one while RC0 was unbound. After a later successful host probe the report still reported one, with RC0 now bound. With the failing PHY at another OF path, the board PHY event was returned as unidentified. All four early reports showed the QMP module registered.

Only the late log reader changed in the 199-member RAM. The two resident outer archives reproduced the same kernel, DT and updated RAM, and passed 20 loader qualification cases plus EL1/EL2/EL3 entry testing. The receipts in `followup/rc0-packaged-qmp/verified.json` and `outer-verified.json` include the register samples, functional peer and collector evidence, and durable archive locations. This unit used archived stock observations and issued no handset commands.

## Can a missing PCIe regulator prevent the USB PHY from starting?

**Yes in the packaged board kernel.** The USB2 and PCIe PHYs share PM8350 L5. There is also a dependency before either PHY can request a voltage. Mainline probes the enabled children of PM8350 as one regulator bank. If it cannot find the command-database address for one child, bank probe fails and its regulator devices do not remain registered. The PM8350C bank can still bind.

| Isolated guest condition | USB2 PHY | PCIe and Wi-Fi |
| --- | --- | --- |
| All six regulator resources present | The packaged SNPS driver initialized. L5 had one user before PCIe, two with PCIe, and one after the test released USB. | The QMP driver initialized and RC0 enumerated the station. The AP and station verified 64 UDP exchanges on four TX flows. |
| All resources present, PCIe PCS stayed busy | USB kept its L5 reference through the PCIe timeout. L5 was disabled only after USB released its reference. | L6 and its S12 parent were enabled, then disabled on unwind. RC0 remained unbound. |
| Missing L6 address, otherwise unchanged board regulator declarations | The whole PM8350 bank failed to bind. USB waited for L5 even though its own three address entries existed. | The PCIe PHY and RC0 remained unbound. |
| Missing USB-only L2 address, otherwise unchanged declarations | PM8350 failed to bind; PM8350C remained available. | The PCIe PHY waited for L5 even though both of its own address entries existed. |

Two device-tree controls isolated the bank behavior. With the missing entry unchanged, disabling only the L6 child allowed the bank and USB PHY to bind while PCIe was unavailable. Disabling only the L2 child in the other guest allowed the station to complete all 64 exchanges while USB remained unavailable. Both were fault-localization tests. The station candidate retains both children.

**What the handset evidence says.** The previous exact-target stock readings resolved RC0's two consumer links to L6 and L5, and the USB PHY's three links to L5, L2 and PM8350C L1. The stock PMIC wrapper observations also include S12 and BOB. Executing the shipped ARM64 PCI driver's regulator initialization with the selected FYG8 DT values and successful regulator callbacks showed it requesting 1,200,000 µV and 18,200 µA for L6 before enabling it, then 880,000 µV and 80,900 µA for L5 before enabling it. This measures the stock caller with modeled callbacks. The retained log search found no corresponding per-rail load readback or RC0 regulator-error message. The physical voltage, load and timing remain unmeasured.

**What ran in the guest.** The board Image supplied the command database reader, Qualcomm resource controller (RSC), RPMh core, regulator driver and USB2 PHY driver. PCIe used the unmodified packaged QMP module. A small driver used the normal PHY API to hold and release the USB PHY. A guest-only register model accepted active TCS commands and delivered a level interrupt to the emulated GIC. The six resource names, both regulator bank compatibles, child order, regulator constraints and relevant supply links came from the board DT. Resource addresses, regulator hardware, RSC register responses, clock/reset providers, PHY status and link hardware were modeled. The test used solver mode and did not exercise physical USB data transfer or RSC sleep/wake sequences. The first interrupt model used a virtual PCI interrupt and two trials timed out; the four-way comparison above used the separate platform interrupt and verified each occupied command slot through its clear.

From cold PCIe initialization without a USB holder, the register peer observed BOB request 3,032 mV before L5 requested 880 mV, and S12 request 1,256 mV before L6 requested 1,200 mV. The two LDOs received initial mode 7. The QMP consumer supplied no explicit load. The observed L5-before-L6 order is one guest schedule. The mainline bulk-enable implementation schedules the children asynchronously and waits for completion. [Linux regulator consumer API](https://docs.kernel.org/power/regulator/consumer.html)

The last qualified RAM's log reader distinguished the PCS timeout. In both missing-resource controls, its existing `rpmh_address_missing` event remained zero with retained log coverage. That event tracks the RPMh **power-domain** driver. The regulator-bank driver emitted a separate, resource-specific message. A report showing zero for the former cannot establish that all regulator addresses exist. Whether such a report could be retrieved over USB from a handset that failed this early remains open. The private evidence and case-by-case verification are in `followup/rc0-rpmh-transport/verified.json`. This unit used archived handset observations and issued no new handset commands.

## Does the PCIe PIPE clock prevent the board clock controller from binding?

The packaged SM8450 global clock controller (GCC) bound before the PCIe QMP module loaded. Its PIPE source initially appeared in Linux's orphan clock list with no parent and a reported rate of zero. After QMP registered its output, GCC selected that parent and reported 125 MHz. The PCIe PHY rate-change clock selected the 600 MHz GPLL0 and reported 100 MHz. The guest recorded the driver's mux, rate-change and branch-enable writes. These are software clock rates and writes into a register model. Physical clock delivery and lock remain unmeasured. Linux revisits orphan clocks when registering clocks and providers. [Upstream clock framework](https://codebrowser.dev/linux/linux/drivers/clk/clk.c.html#3840)

| Isolated guest condition | What bound | Functional observation |
| --- | --- | --- |
| Full clock resources, packaged QMP loaded early | RPMh clocks, GCC, USB2 test client and PCIe host | Station and AP verified 64 UDP exchanges across four station TX flows. |
| Full resources, QMP withheld until after 19 seconds of guest uptime | GCC and USB were already bound. PIPE still had no parent immediately before module load. RC0 subsequently bound through normal driver probing. | The independent AP and station verified all 64 exchanges. The first bench attempt timed out collecting the terminal marker. Only the complete repeat is counted. |
| Same resources, QMP withheld for the entire run | RPMh clocks, GCC and USB bound. PIPE stayed parentless and RC0 stayed unbound through the final observation. | No enumerated Wi-Fi station. |
| Only `rfclka4` omitted from the modeled command database | Both clock providers and both PHY paths bound. | All 64 exchanges completed. |
| Only `IP0` or only `xo.lvl` omitted | The RPMh clock driver reported the exact missing resource. GCC, USB and RC0 remained unbound. The PMIC regulator devices were present. | The current packaged power-domain missing-address counter remained zero in both cases. |
| `IP0` still omitted, only GCC supplied an independent 19.2 MHz reference | GCC and RC0 bound. The RPMh clock driver and USB2 test client remained unbound. | All 64 exchanges completed. Substituting only the USB2 reference left both paths unavailable. USB2 also takes its reset from GCC. |

The two reference substitutions are causal controls in isolated guest trees. The station candidate retains its board clock wiring. With the complete board wiring the failure occurred when publishing the shared clock provider. The guest traffic result supplies no evidence that WLAN transfers data through IPA. The test used the packaged kernel and station RAM, the board's nine GCC parent names and disabled sibling PHYs, a modeled GCC register window and RSC, an emulated endpoint and AP, and a test init. A substitute still supplied power-domain/interconnect observations outside the modeled clock path.

**What the shipping Samsung module does.** The Waipio table selected by the stock FYG8 DT registered 17 named clocks when the shipped ARM64 probe ran with successful host-modeled callbacks. Omitting `rfclka5` still published the provider with 15 clocks. Omitting `rfclka4`, `IP0` or `xo.lvl` reached the stock missing-resource diagnostic before publication. The replay stopped at that diagnostic. The mainline guest's tolerance for missing `rfclka4` therefore cannot be inferred from stock behavior. A search of 40 distinct retained log blobs and the kernel sections of two dumpstates found neither the stock GCC registration message nor a missing RPMh clock address. Actual handset resource addresses and clock rates remain open.

The next on-board distinction is whether RPMh **clocks** and GCC have bound when RC0 is unbound. A missing RPMh clock resource and an unloaded QMP produced the same zero values for the current report's domain-address and PCS-timeout counters. The raw guest logs distinguish the two cases. Ten completed board-kernel runs and five stock callback cases are indexed in `followup/rc0-gcc-provider/verified.json`. This unit issued zero handset commands.

## What distinguishes a missing Wi-Fi clock from a missing regulator?

The late boot report now identifies the exact board nodes for the RPMh clock provider, GCC, PM8350 and PM8350C. It records a missing address only when the kernel message has the expected platform device metadata, driver, message and board resource. Each error has its own timestamps. A missing or relocated node produces `coverage=unidentified`. A retained zero counts matching messages. The SM8450 driver silently skips absent optional VRM clocks on its first probe, as the guest with `rfclka4` omitted demonstrated. [Supply observer patch](../../workspace/public/src/mainline/s22plus_wifi_h0/g0q-rpmh-supply-observer.patch)

| Board-kernel guest | What the sealed report showed |
| --- | --- |
| QMP module withheld | RPMh clocks and GCC bound. QMP and RC0 remained unbound, with zero missing-address messages. |
| Missing `IP0` or `xo.lvl` | The clock provider and GCC were unbound. The clock event named the omitted resource and the regulator banks remained bound. |
| Missing one of `ldob2`, `ldob5`, `ldob6` or `smpb12` | The PM8350 event identified the individual resource. |
| Missing either `ldoc1` or `bobc1` | The PM8350C event identified the resource. The PM8350 bank also remained unbound. |
| Missing both `IP0` and `ldob6` | Separate clock and regulator events named both missing resources. |
| Failing provider relocated to a different OF path | The driver still emitted the error. The report marked the unmatched board role as unidentified. |

**A USB-only rail can stop PCIe across two PMICs.** With `ldoc1` missing, the PM8350C bank failed, so its BOB regulator was unavailable. The kernel recorded PM8350 waiting for BOB and the PCIe PHY waiting for PM8350 L5. In a counterfactual guest the address was still absent, but only the L1 child was disabled. Both regulator banks and RC0 then bound, USB2 remained unavailable, and the independent AP and station verified 64 UDP exchanges on four TX flows. The station candidate keeps L1 enabled. FYG8 stock declares separate resource wrappers; this coupled bank failure was measured on the port in a guest.

**What stock actually did.** The Wi-Fi investigation previously looked for the GCC registration message. A different marker in the retained FYG8 logs now confirms execution on the handset. Eleven retained lines contain the exact Waipio GCC `sync-state` message at eight distinct kernel timestamps. In seven distinct sequences the RC0 reset assertion, PHY-ready report, reset release and successful link all precede that message in the same log section. The link-to-message interval was 412–666 ms. In the shipped driver the GCC callback calls `qcom_cc_sync_state`. The helper logs the message before calling `clk_sync_state` and dropping its proxy voltage vote. This records callback entry; it establishes neither completion of the vote change nor the PIPE frequency. Both stock bugreport module lists also contain `gcc_waipio` and `clk_rpmh`. They do not disclose the physical clock resource addresses.

**Delivery and limitations.** Eighteen completed board-kernel guests produced late reports with verified body hashes. Three independent collector boots retrieved matching reports over virtual USB NCM and SSH for normal operation, missing `IP0` and missing `ldoc1`. This transport uses a simulated gadget, so handset USB report recovery with a failed PHY is still open. Initial runs used a host wait too short for the reader's 90-second missing-endpoint window. Two quiet L2 trials also timed out before the guest barrier. The completed L2 observation used an early serial console; the two quiet attempts remain inconclusive.

Only the ARM64 log reader changed in the 199-member RAM. Two independent outer archive builds produced identical bytes and passed the 20 loader qualification cases and EL1/EL2/EL3 entry checks. Both retained archive paths were decoded again and compared with the prior kernel, DT and new RAM. Private receipts, the stock log joins and archive locations are in `followup/rc0-supply-report/verified.json` and `outer/verification.json` within that directory. This unit issued zero handset commands. Independent local review covered the observer; the new results are queued for the original Carbon conversation.

## Does the stock PCIe PHY use 100 MHz throughout a Gen2 Wi-Fi session?

**The stock driver requests two rates.** The physical GCC rate after the request remains unmeasured. The FYG8 live DT calls this clock `pcie_phy_refgen_clk`, and the mainline QMP PHY calls it `rchng`. Both refer to GCC index 52. The shipped Waipio clock provider resolves that slot to the PCIe 0 PHY rate-change branch. Its source table contains 19.2 and 100 MHz. The station archive inherits the 100 MHz assignment from the SM8450 SoC tree. [Linux SM8450 device tree](https://github.com/torvalds/linux/blob/v6.16/arch/arm64/boot/dts/qcom/sm8450.dtsi#L1984-L2003)

Replaying the clock lookup, enable loop and post-training path from the shipped ARM64 PCI driver with the captured FYG8 DT showed the initial 100 MHz request before clock enable. With a Gen2 ×1 link-status input, the post-training path requested 19.2 MHz on the **same handle**. The Gen1 control made the same request. The Gen3 control kept the initial rate. In a counterexample the modeled clock provider returned an error to the Gen2 post-training request, and the training path still returned success. A successful stock link print therefore does not establish the applied PHY clock rate.

**What the phone negotiated.** Forty distinct retained kernel captures and four named sections of two bugreports contain 197 distinct, ordered RC0 training and speed sequences. All 197 printed a Gen3 maximum and Gen2 target for the root, a Gen2 maximum and Gen1 target for the endpoint, then **current Gen2 ×1**. The current readout followed the link-initialized line by 0.209–1.525 ms. Of these, 162 fell in complete runtime suspend/resume cycles, seven followed the WLAN card-detect enumeration call, and nine followed the Wi-Fi-on request in the same task. Nineteen had insufficient context to classify. These are post-training samples. The search found no named RC0 bandwidth-switch event or direct PHY clock-rate readback in these inputs.

The factory vendor boot ramdisk contained 441 modules and vendor_dlkm contained 356. Their 306 shared filenames matched byte-for-byte. Of the 491 distinct names, only `cnss2` and `mhi_cntrl_qcom` directly imported either vendor speed/bandwidth setter. The Broadcom `dhd` module imported PCIe enumeration and power-management entry points. This identifies direct imports only; it does not identify the caller of an individual hardware transaction.

| Board-kernel guest | Rate-change clock during station traffic | Outcome |
| --- | --- | --- |
| Packaged default | 100 MHz from GPLL0 | 64 verified UDP exchanges |
| Only the test DT assignment changed | 19.2 MHz from the reference clock from PHY startup | 64 verified exchanges |
| Default during training, then a 19.2 MHz request | 19.2 MHz before firmware attachment and through traffic | 64 verified exchanges |
| Rate changed while the AP held a reply | 19.2 MHz at the packet 16 checkpoint, back to 100 MHz at packet 48 | 64 verified exchanges |
| Same two changes with another GPLL0 consumer | The PLL enable count fell from two to one at 19.2 MHz and returned to two at 100 MHz | 64 verified exchanges |

In all five guests the endpoint reported 5.0 GT/s ×1 at each checkpoint. The PIPE source stayed at 125 MHz. The register peer independently read back the selected rate-change source and divider while the AP held its reply. The guest model supplies link behavior independently of analog clock delivery. It exercises Linux reparenting and the driver and network paths, but cannot determine a physical lock margin, power saving or need for a board change. The packaged board assignment remains 100 MHz. The unresolved hardware comparison is the **accepted rate and parent after actual Gen2 training**, together with the other active PLL consumers. The private receipt is `followup/rc0-clock-rates/verified.json`. This unit issued zero handset commands.

## Can a matching firmware ID establish that external CLM data reached the radio?

**No.** In two board-kernel guests, the previous station report returned the same FYG8 firmware ID and managed interface. With the packaged external CLM (Country Locale Matrix) file, the radio peer accepted 38 chunks totaling 52,292 bytes. Removing only that file reduced the transfer to zero chunks. The firmware version query still succeeded.

**Stock startup timing.** Fourteen copies of nine distinct FYG8 starts contained the complete sequence from the RC0 Gen2 ×1 readout to CLM upload success. In each one, direct lookup returned `-ENOENT` for the CLM file, station firmware and NVRAM. Android's `ueventd` found each under `/vendor/firmware` for the exact Wi-Fi PCI function. It also found the CLM file a second time after the radio CPU was released and before DHD logged upload success. In one sequence the driver had already requested the next asset when the previous userspace worker logged its completion. The comparison matches each worker's own messages and the ordered driver landmarks within the same retained log section. [Linux firmware fallback documentation](https://docs.kernel.org/driver-api/firmware/fallback-mechanisms.html)

| Stock host-log interval, nine starts | Minimum | Median | Maximum |
| --- | ---: | ---: | ---: |
| RC0 current link readout to radio CPU release | 488.9 ms | 508.2 ms | 522.4 ms |
| CPU release to first changed shared pointer in radio RAM | 361.2 ms | 362.2 ms | 365.3 ms |
| Second CLM worker's completion message to DHD upload success | 30.1 ms | 44.9 ms | 55.9 ms |
| RC0 current link readout to DHD upload success | 913.2 ms | 934.3 ms | 957.4 ms |

**What the station can report now.** The driver caches the external CLM outcome on the primary g0q interface during preinitialization. The station reader looks up the selected netdevice beneath the verified PCI endpoint. It reports `acknowledged` only after all external chunks succeeded, `unavailable` if the driver could not obtain the blob, and `unobserved` when the interface or attribute supplies no result. The read issues no firmware command. This reports the last preinitialization's transfer outcome. Exact byte identity, current country settings and later radio state require separate evidence. [Driver change](../../workspace/public/src/mainline/s22plus_wifi_h0/g0q-clm-upload-report.patch) · [Station reader](../../workspace/public/src/mainline/s22plus_wifi_h0/debian/start-station)

Three independent virtual USB collectors retrieved sealed station reports. The complete and missing-CLM cases retained the same firmware ID but reported `acknowledged` and `unavailable`. A known-good predecessor driver with the new reader reported `unobserved`. All three virtual APs confirmed 64 UDP exchanges. On the board-kernel bench, omitting the firmware binary stopped startup before CPU release. Omitting NVRAM allowed CPU release, but the endpoint model withheld its ready pointer and saw zero control commands. A peer that rejected the ninth CLM chunk accepted eight, the driver returned an error, and the report showed no managed interface or positive CLM outcome.

Two same-boot rebind trials removed the first interface, changed CLM file availability in guest RAM, and ran the station producer on its replacement. The freshly sealed result changed from `unavailable` to `acknowledged` in one direction and from `acknowledged` to `unavailable` in the other. The first fixture could not start a second radio generation. A second fixture reused an exclusive host-side capture filename and stopped during the second revision reply. Both remained partial observations; the completed runs retained each generation's capture separately.

Only the driver module and station producer changed in the 199-member RAM. Two independent boot packages had identical bytes, and unpacking both retained archives recovered the expected kernel, DT and new RAM. The loader passed 20 qualification cases and the EL1/EL2/EL3 entry checks. Private evidence and archive locations are in `followup/rc0-firmware-timeline/verified.json` and its `outer/verification.json`. This unit used archived stock evidence and issued zero handset commands.

## Can Debian connect when the Wi-Fi interface appears after its first report?

The previous image could miss an otherwise usable interface for the rest of the boot. With its normal Debian PID 1 and a temporary trusted AP profile, the station published `not_observed` after its 100-second wait. When the virtual DMA supplier subsequently bound, the netdevice appeared at 118.56 s with CLM acknowledged. The station had already exited. The radio peer counted zero scans and zero joins. Releasing the same supplier earlier produced a netdevice at 29.61 s and 64 successful application round trips.

The revised [station startup](../../workspace/public/src/mainline/s22plus_wifi_h0/debian/start-station) publishes the original station and link reports at the usual time. After a successful module load and an initial timeout, the same process keeps looking for the selected PCI endpoint, its bound driver, its wiphy and a managed interface. When they appear, it publishes a separate station report and invokes the existing connection helper once. The two new fixed [USB report commands](../../workspace/public/src/mainline/s22plus_wifi_h0/rc0_report/read-report) are `wifi-station-late` and `wifi-link-late`. A polling iteration may start before boot uptime 540 s. A connection already in progress can extend beyond that point. The separate timed return process continues independently.

| Normal Debian entry in the board-kernel VM | Measured result |
| --- | --- |
| Virtual DMA provider released after the initial negative reports were read over USB | The radio reported CLM acknowledgment at 111.88 s. The independent USB client retrieved the later managed-interface and associated/IPv4 reports, then reread both original reports byte-for-byte. The AP and station completed 64 exchanges with 29,216 payload bytes in each direction. |
| Interface ready in the first window, with the test profile omitted | The firmware ID matched and CLM was acknowledged. The link report recorded `profile_absent`, ifup remained unrun and the peer counted zero joins. |
| Virtual DMA withheld through the first collection | The first reports recorded an unobserved interface and unrun ifup. Both late commands returned 75 while their reports were absent. An unrecognized command returned 64. |
| Initial station or link report publication prevented by a bind-mounted file | In both boots the original target file stayed empty, the kernel trace counted one ifup execution and the AP confirmed all 64 exchanges. The second boot exercised a late interface after initial link publication failed. |

The deadline control released the virtual DMA supplier at 542.04 s. Its interface exposed CLM acknowledgment at 542.70 s. At 550.13 s the guest had neither late report nor an ifup log, and the peer counted zero joins. The old image with timely connection, the revised image with timely connection, and this after-cutoff control each recorded a single modeled Download-cell write at 555.009 s followed by a QEMU guest reset. The physical PMIC and return path were outside the model.

**Counterexample on the first late-interface candidate.** In a separate guest the managed interface appeared before a trusted AP profile. The original link report correctly recorded `profile_absent`. The fixture then moved the completed temporary profile into its expected RAM location at 6.35 s. During the next 15 s the station stayed disconnected and the ifup log remained absent. A test-only invocation of the packaged ifup in that same boot completed association and all 64 exchanges. The USB collector recovered the original unchanged reports. The shipped image contains neither an AP profile nor a service that reacts to its later arrival. This distinguishes a startup-order problem from invalid test credentials. The first attempt at this control stopped on an incomplete guest monitoring script and supplied no link result.

The fixture started the shipped init, SysV inittab, workload and return process. It used the board kernel, GCC, PCIe and radio drivers, with modeled hardware and a disjoint VM-only supplement. An initial fixture construction reversed the DT property order for the reboot modes. A separate control reproduced the changed sysfs byte order and the original return guard refused to arm. Preserving the shipped DT order restored startup. Four provisional revised runs stopped before the USB collector could start because its init script had been assembled incorrectly. The reported USB results use the corrected collector.

**Stock comparison.** Seven distinct FYG8 log timestamps placed the Broadcom PCI function into an IOMMU group at 3.575–3.999 s of boot uptime, 14.095–161.962 ms after its PCI identity was logged. For each timestamp the same retained log section also contained later radio CPU release and successful CLM upload. One of those sections included the earlier applications-SMMU stream-group registration. These stock Android timings give a physical comparison for the synthetic delay. Mainline cold-boot timing on the handset remains unmeasured.

Only three of 199 RAM members changed. Both retained boot archives unpacked to the same previous kernel and board DT and the revised RAM. The loader passed 20 host qualification cases and the separate EL1/EL2 entry and EL3 rejection checks. This unit used archived physical evidence and issued zero handset commands. Private receipts are under `followup/rc0-normal-entry/`. A local independent reviewer confirmed the corrected publication-failure paths. Review by the original Carbon conversation remains pending.

## Can the normal station connect when the AP profile arrives second?

**Yes, with a trusted profile supplied in RAM.** The previous image needed a test-only ifup to connect after the profile arrived. The revised [Debian startup](../../workspace/public/src/mainline/s22plus_wifi_h0/debian/start-station) observes a missing profile within the existing boot window. Once the file becomes readable it checks the PCI function, driver, wiphy, interface name and managed mode again. The station starts ifup once. The fixed [USB command](../../workspace/public/src/mainline/s22plus_wifi_h0/rc0_report/read-report) `wifi-link-profile` retrieves the subsequent link result, preserving the original `profile_absent` record. The file is expected to be published complete by a trusted local producer. Creating and delivering that profile on a handset remains open.

| Board-kernel guest with the packaged Debian startup | Observation |
| --- | --- |
| Interface first, profile second | The collector read the negative reports before profile publication. After publication it retrieved association and IPv4 in a separate sealed report. The original bytes were unchanged. |
| Both interface and profile after the first reporting window | The collector retrieved the original negative pair, then the late managed-interface and still-missing-profile pair, then the positive link report. All four earlier files retained their bytes. |
| An unrelated virtual device took the name wlan0 while the real interface was renamed | After profile delivery the trace showed zero ifup calls and no new report. Restoring wlan0 to the endpoint's managed interface allowed one automatic connection using the same file. |
| Trusted file named an unavailable network | ifup returned 0, while the link report recorded no association and no IPv4. Replacing the file with a valid one after that report produced no second ifup in the five-second observation. The peer counted zero joins. |
| First link-report publication failed | A bind-mounted empty file prevented the initial rename. The selected interface still joined after the trusted profile appeared. |

In the deadline control, the trusted file appeared at 542.25 s. At 548.43 s there was no ifup execution or profile report. The modeled return cell recorded one write at 555.005 s and QEMU reported a guest reset. This measures the independent return timer in the VM.

In those four successful delayed-profile cases, plus the timely-profile control, the kernel trace counted exactly one ifup per guest. The station and a separate AP checked 64 bidirectional UDP exchanges per run. The first wrong-interface fixture attempted to create a dummy interface that this kernel lacked. The completed control used its built-in TUN driver. The read-only SSH interface accepts one additional fixed command. Credentials, arbitrary paths and interface control are outside that command.

**Stock time between connecting and authorization.** Two of the 40 retained raw kernel captures contained terminal color sequences around the timestamp. Removing just those display controls recovered a tenth distinct radio CPU release and CLM acknowledgment. It preserved the previous seven IOMMU group registration times. The additional capture contains monotonic kernel timestamps without per-line task IDs. It extends the physical timing evidence separately from the earlier nine starts with same-task driver landmarks.

| Message in the additional FYG8 capture | Boot uptime |
| --- | ---: |
| Android Wi-Fi on, then first PCIe Gen2 ×1 readout | 17.981891 s, 18.207500 s |
| Radio CPU release, then CLM upload success | 18.693454 s, 19.117501 s |
| wlan0 reported successful connection | 24.520975 s |
| Two cfg80211 key-index messages | 24.550196 s, 24.562811 s |
| wlan0 reported station authorization | 24.587152 s |

The connection message came 5.403 s after CLM success. Authorization followed the connection message by 66.177 ms. Three further Gen2 ×1 readouts occurred between driver open returning and the connection message. In the shipped ARM64 DHD module, the authorization path constructs command 121 with a six-byte argument and branches on the local control call's return. The success and error paths reference different strings. The key-index messages identify entry to the key operation. They do not establish its return status. The capture measures driver events. The DHCP records after authorization are examined below. Profile publication time, individual over-the-air frames and application traffic remain unmeasured.

Both independent archive builds reproduced the kernel, board DT and revised 199-member RAM. Only the station, connection helper and fixed report reader changed. The loader passed 20 host qualification cases, EL1/EL2 entry and EL3 rejection. The local review confirmed that a failed first report can still lead to a connection and retains a failure exit status if the wait expires. Receipts are in `followup/rc0-profile-arrival/`. The unit used archived handset logs and sent zero commands to a phone. Review in the original Carbon session remains pending.

## What happened after station authorization, and does an IPv4 address imply a usable route?

The archived FYG8 kernel log contains a DHCP Request on wlan0 527.625 ms after station authorization and a received DHCP ACK 5.685 ms after the request. The two transmit entries share one packet hash. The second records the transmit fate as acknowledged. A separate receive entry identifies the DHCP ACK. The archive supplies no transaction ID for matching the received message to that request.

The same log contains two DHD messages saying `DHCP is complete`. The first came **447.135 ms before** the transmitted request. Between the two messages Android set coexistence mode 1 and the driver logged the start of a DHCP session. Each completion message immediately followed an Android `BTCOEXMODE 2` command for wlan0 and a driver mode-2 print. The second was 21.493 ms after the received ACK. The shipped ARM64 handler reads the mode byte from the command string. The mode-2 branch clears the DHCP-in-progress flag and references the completion string. Mode 1 references the session-start string and sets the flag. Using either completion print to date receipt of an ACK or installation of an address would misclassify the first one.

Both separate July Android dumpstates included a wlan0 link with the kernel flag `NO-CARRIER`. Their IPv4 address listings showed only loopback. Each reported seven IPv4 route tables with five device-bearing route lines in total, all for other interfaces. These snapshots describe their own capture times. Whether Android installed an IPv4 address immediately after the August ACK remains open.

**Board-kernel guest.** The previous packaged station reported `associated=1 ipv4=1` when the virtual AP supplied an address, subnet and DNS server but omitted the router option. DNS on the local subnet worked. The kernel had no route to the off-subnet UDP service. Adding only a host route in the test guest allowed the same association and address to carry all 64 exchanges. The revised [link reporter](../../workspace/public/src/mainline/s22plus_wifi_h0/debian/connect-station) preserves the original measurements and adds `IPV4_ROUTE main_default_on_wlan0` to the sealed report.

| AP configuration at the time of collection | USB link report | Independent station and AP observations |
| --- | --- | --- |
| Working router | `present` | The lookup selected the offered gateway. The AP and station verified 64 UDP round trips. |
| Router option omitted | `absent` | DNS succeeded. Route lookup and the UDP client's connect failed. A test-only host route restored all 64 exchanges. |
| Router option named an unresponsive gateway on the subnet | `present` | The lookup succeeded. The UDP client received no reply within its wait. A host route through the working gateway restored all 64 exchanges. |
| Trusted profile absent, then supplied | Initially `unobserved`, later `present` | The collector retrieved both same-boot reports. The original bytes stayed unchanged and the AP verified the traffic. |

The field describes a unicast default in the IPv4 main table with a named wlan0 next hop at collection time. Policy routing, gateway liveness and internet access require separate observations. A standalone no-profile control also returned `unobserved`. The first implementation used BusyBox's device-filtered dump, which omitted a valid multipath route. Independent review reproduced the omission. The final implementation uses the packaged iproute2 binary. Controls covered both forms of multipath, a nexthop group with hidden interfaces, a default on another device, and routes outside the selected table or type. A default whose device cannot be resolved yields `unobserved` unless another matching default is visible.

Only the link reporter changed in the 199-member RAM. The two final archives decoded to matching kernel, board DT and RAM bytes. The loader passed 20 qualification cases and the EL1/EL2/EL3 entry checks. The first final packaging attempt exhausted a host storage quota during the second archive build. Three concurrent guest runs also stopped before collection. Their partial outputs were retained. After deduplicating byte-identical host files, packaging resumed with the already qualified loader. The five completed final guest trials and the separate predecessor control have raw and verification receipts in `followup/rc0-ipv4-route-final/verified.json`. This unit issued zero handset commands. Original-session Carbon review is pending.

## Where did Android report the Wi-Fi default route on the live handset?

At **23:03 KST on November 30**, the ordinary Android shell on the S22+ observed a global-scope IPv4 address on wlan0. The IPv4 main-table dump listed no unicast default on wlan0. A subsequent all-table dump listed a unicast default with wlan0 as a next hop. These three reads ran in one boot. They establish configured kernel state at the respective read times. They leave the table selected for a particular application, the gateway's reachability and delivery of packets unmeasured.

The new [foreground Wi-Fi D0 profile](../operations/targets/S22PLUS_FYG8_GOAL_RESEARCH_V1.md) checked shell UID 2000 and returned three classifications. The network payload's entire output was `global_address=present`, `main_default=absent` and `any_table_default=present`. The serial, topology, SM-S906N/g0q/FYG8 identity and completed boot matched before and after. The boot ID also matched the earlier stock link-rate observation, taken hours before. One other ADB device was listed and received zero commands. The Wi-Fi-only grant was closed after this single read. Seven private raw receipts and the resulting classifications are verified in `followup/stock-ipv4-current/verified.json`. The August DHCP trace and the two July dumpstates remain separate historical observations.

**The packaged board kernel behaved differently when asked to put a route in a separate table.** With an address, local DNS and no advertised router, the guest initially had no route to the off-subnet UDP service. The test monitor asked the packaged iproute2 to put a single default via the working gateway in table 125. The command succeeded, but both the main-table and all-table dumps then showed the default in main. Off-subnet route lookup succeeded before a policy rule had been added. The first fixture expected failure and stopped on this counterexample. The corrected fixture confirmed that adding the destination policy rule returned `Operation not supported`. The station and independent AP then verified all 64 UDP exchanges with the default in main. The original sealed USB report, sampled before the route change, retained its original bytes when fetched again during traffic.

The embedded configuration extracted from the exact guest kernel image has `CONFIG_IP_ADVANCED_ROUTER` disabled. In the selected Linux source, the single-table implementation of `fib_new_table` resolves a non-local table ID to main. The observed package therefore supports the ordinary Debian default-route path. Reproducing an Android-style separate IPv4 policy table on this kernel would require a different kernel configuration and fresh qualification.

In a second control, two isolated host network namespaces used the same packaged ARM64 iproute2 binary for table insertion, dumps and lookups. With a kernel supporting multiple tables, table 125 retained its default, main stayed empty and the off-subnet destination had no route. A destination rule admitted table 125 and both ends verified 64 UDP request/reply payloads. Deleting the rule removed the route to that destination while preserving the table. QEMU user-mode rejected the ARM64 rule-add message, so the host's native iproute2 installed and removed just the control rule inside the isolated namespace. The distinct guest, namespace and handset results are bound in `followup/stock-ipv4-current/comparison.json`. Review in the original Carbon conversation remains pending.

## Do the stock and mainline kernels drive the same WLAN enable pin?

**They address the same GPIO registers.** The FYG8 and mainline DTs give TLMM different resource bases. Their compiled pin tables compensate for the difference. For GPIO 80 (WLAN enable), 94 (PCIe reset), 95 (clock request) and 185 (host wake), the control and I/O addresses calculated from the FYG8 modules match the corresponding addresses in the exact station kernel Image. For example, the stock GPIO 80 I/O offset is `0x150004` from `0xf000000`, while the mainline offset is `0x50004` from `0xf100000`. Both identify `0xf150004`.

**What the stock high reading means.** The factory DHD initializer asks the GPIO core to drive enable high and then reads the line. If the first read is nonzero, it reads the line a second time and prints that second value. Both branches reach the 200 ms sleep. In host replays of the shipped instructions, input sequences `0`, `1,0` and `1,1` respectively produced no readback print, a printed zero and a printed one. The same tests all reached the delay. Six distinct retained FYG8 starts printed one, reached host-wake lookup 200.793–203.408 ms later and subsequently logged RC0 link initialization. Each start logged GPIO numbers for the two successful requests separated by 105, matching the DT offsets of 80 and 185.

The stock TLMM GPIO getter uses the group's input bit. Replaying it for all four lines with the input bit and output latch varied independently returned 0, 1, 0 and 1 for I/O words 0, 1, 2 and 3. Thus the high in those six stock logs is a controller input sample. Its duration and analog level between samples remain unknown. The mainline [GPIO witness](../../workspace/public/src/mainline/s22plus_wifi_h0/rc0_gpio_observer/gpio_witness.c) reports software output requests.

**Can another consumer select GPIO 80?** The FYG8 pinctrl references include QUP21 I²C and SPI states on the same pin. The stock tree also contains disabled QCA6490 WLAN and Bluetooth alternatives that name GPIO 80. All 44 archived FYG8 base/overlay combinations produced the same examined pin references and enabled/disabled consumers. The eight audio properties with GPIO-like names reference audio pinctrl devices rather than TLMM GPIO specifiers. In the packaged mainline DT the two serial-engine nodes and their common parent are disabled. The fixed regulator is the enabled consumer naming the pin. These are properties of the examined trees. Runtime binding, the mux register and the level at the radio are separate observations.

Six board-kernel guests exercised the real SM8450 pinctrl and fixed-regulator drivers over RAM-backed registers. Selecting QUP21 before the regulator probe prevented the regulator from binding. Selecting it after the regulator had driven GPIO 80 high changed the mux while the output latch stayed high and the regulator still reported one user and `enabled`. Releasing the competing client alone left the mux in QUP21 mode. Selecting only adjacent GPIO 81 left the enable mux intact. The bias-only and GPIO-descriptor-only variants also permitted the later mux change.

**Effect on cold enumeration in the integrated guest.** The latest station's unchanged Debian RAM booted with those same pinctrl and regulator drivers. The link model now read the virtual controller's mux, output-enable and latch for GPIO 80 and 94. The board's ordinary PCI and radio drivers ran, with the peer, analog PHY, electrical link and USB transport modeled. The packaged witness armed and a separate authenticated USB collector recovered its calls in every case.

| Competing pinctrl consumer in the VM | Sealed report and independent traffic result |
| --- | --- |
| Disabled, enabled but unbound, or bound to GPIO 81 alone | The report contained matching root and WLAN endpoint headers, a managed interface, and acknowledged CLM. The station and AP each verified all 64 UDP exchanges in each of the three boots. |
| GPIO 80/81 alternate state selected by TLMM before regulator probe | The regulator could not claim GPIO 80. The GPIO observer recorded reset assertions only. All three samples showed an unbound host and no root header. |
| Bound to the GPIO 80/81 alternate state before link training | The report recorded enable high and reset release. The regulator still reported enabled, but GPIO 80 was muxed to QUP21. Only the root header appeared, the peer counted zero joins and the station reported no managed interface. |
| Probe declined after driver-core pinctrl selection | The competing driver was unbound but the pin remained muxed to QUP21. The USB collector again saw the output requests and the root header alone. This first fixture had required a generic virtual compatible string that the normal Debian board selector excludes. A corrected fixture bound the competing driver and reproduced the same endpoint result. |

The production tree has no enabled QUP21 competitor in this comparison. Keep the enable and reset requests alongside the actual root and endpoint headers in the first handset measurement. The guest result shows why a regulator vote and a high latch alone cannot prove that the pin is driving the radio. The board characterization used retained handset logs and made no new handset call. Private receipts are in `followup/rc0-pin-owners/verified.json`. The original Carbon session has this comparison queued.

## Can a cold boot report the two PCI headers without a station profile?

The 107-member enumeration RAM starts the GPIO and PCIe PHY helpers independently of the early report writer. It keeps the earlier board DT and the two fixed USB report commands. The Wi-Fi driver, radio firmware and AP profile are absent. Two host builds produced identical outer archives. The loader passed 20 host qualification cases, entered at EL1 and EL2, and rejected EL3.

An independent USB collector retrieved and verified both same-boot reports in the board-kernel guest. With uncontested pins it read root header `17cb:0110` and endpoint header `14e4:4441`. A competing WLAN enable mux yielded only the root header. A pin conflict before host binding yielded neither. The kernel setup records matched the observed header counts in each of the three cases. The older 106-member image also returned both headers in the clean control. All four peer traces recorded zero firmware releases, joins and data frames. The timed guest recorded one modeled Download-field write at 555.005 s. The host memory reader ended with SIGBUS before saving the terminal QMP event. A sparse read recovered the cell and the matching guest boot ID from retained RAM. The terminal reset reason for that run is unverified. Private receipts are under `followup/rc0-enumeration-only/`. Physical cold enumeration on the S22+ remains open.

The separate Debian station uses a run-time supplicant profile. Its packaged ARM64 supplicant accepted an operator-selected WPA2/WPA3-Personal profile in an isolated host parser check, including PSK derivation, SAE configuration and optional protected management frames. An invalid synthetic profile failed parsing. This check ended before driver initialization. Delivering the profile in a physical station boot, negotiating a security mode with the AP and obtaining a lease on mainline remain unmeasured.

## Which authentication method does the packaged station select on a transition network?

With both WPA-PSK and SAE in the Debian profile, the board-kernel guest selected **WPA2-PSK** on a modeled WPA2/WPA3-Personal network at 5180 MHz. The same packaged ARM64 supplicant selected **SAE** on a software radio with a transition-mode AP at the same frequency. All network names and passphrases used in these guests were disposable. The comparison used the security settings of the operator-selected profile.

| Station and advertised AP modes | Result |
| --- | --- |
| Two software radios, AP offering both modes | The supplicant reported SAE and completed authentication. Two echoes in each direction returned. The same test against an SAE-only AP selected SAE, and against a PSK-only AP selected WPA2-PSK. |
| Current board station and modeled FullMAC, AP offering both modes | On two cold starts the Debian station saw both AKMs in its scan and reported WPA2-PSK, CCMP and `pmf=1`. Each run produced one modeled join, a completed four-way exchange, a DHCP lease and 64 checked UDP round trips. The independent collector retrieved the associated, addressed link report. |
| Same board station, AP offering SAE only | The supplicant saw an SAE BSS in its cache. Its interface capability list included WPA-PSK and omitted SAE. The peer recorded no join or EAPOL exchange, and the link report recorded neither association nor IPv4. |

The AP fixture initially failed to start with protected management frames because its modeled key interface accepted CCMP only. The revised fixture accepted management-key setup and recorded the security elements in the beacon handed to the AP driver. A second fixture discrepancy survived ordinary scan inspection. Both APs advertised PSK, SAE and optional management-frame protection, but the software-radio RSN capabilities were `0x008c` and the independent AP supplied `0x0080`. Feeding the software-radio security elements to the board guest yielded seven PSK join attempts with zero installed keys. Using the independent AP’s own security elements changed just those two replay-counter bits in the scan record. The station completed the exchange on both runs. The station module, firmware inputs and Debian image were unchanged across that pair.

The peer relays Ethernet and EAPOL in the lab. The reported PMF setting and accepted management keys leave protected management traffic on the air untested. The earlier stock Android status classified a 5745 MHz connection as PSK. The retained status does not identify it as the operator-selected AP. Physical mainline authentication and DHCP remain open. Private receipts and the test sources are in `followup/rc0-personal-transition/`.

## Can Debian use a private station profile supplied at boot?

The host composer appends a compressed initramfs member to the unchanged station RAM. It adds a root-owned directory at `/run/wpa_supplicant` (0700) and the selected `g0q.conf` (0600). The Wi-Fi startup script and USB report reader retain their original bytes. An independent newc decoder checked both additions and their ownership. A second composition to an existing output preserved its contents.

**Operator-selected profile.** The personalized initramfs is a local 0600 file in a 0700 directory under `workspace/private/`. The exact board kernel unpacked it in QEMU with an additional diagnostic archive that shared no member names with the station archive. The Debian SysV init process ran. The observer found only loopback and zero wireless PHYs. The file read from the guest matched the selected host input byte for byte, with its original root-only mode. The initial serial-shell trial produced no receipt because this kernel forces its compiled command line. The completed test used a SysV diagnostic entry and recorded only equality and metadata.

**Connection through the normal station entry.** Four separate board-kernel guests used disposable credentials. The station fixture neither carried the AP key file nor wrote a supplicant profile. In two boots Debian read the profile supplied in its initramfs, negotiated WPA2-PSK on the transition-mode AP, received a DHCP lease and exchanged 64 checked UDP requests and replies per boot. Permissions on the file and its directory were unchanged after connection. With a different station passphrase, the peer saw join attempts and EAPOL traffic but zero installed keys, and the USB report showed no association or IPv4. With the original unpersonalized station RAM, the USB report returned `profile_absent` and the peer saw zero joins.

Two host-built outer archives reproduced the exact lab initramfs used in one successful traffic trial, including its appended member. The loader passed 20 qualification cases, entered at EL1 and EL2, and rejected EL3. These outer builds used only disposable lab credentials. The operator-selected profile was exercised offline. Physical mainline PCI enumeration, home AP authentication and DHCP on the handset remain open. Private receipts are under `followup/rc0-private-profile-boot/`.

## Does the enumeration image leave the WLAN enable pin untouched until the return timer arms?

The built-in fixed-regulator driver can drive WLAN enable low before the Debian return program starts. The board DT requests active-high GPIO 80 and omits `regulator-boot-on`. At the GPIO request in the compiled ARM64 probe, the unset boot flag selects `0x13` (output low, nonexclusive). The set flag selects `0x17` (output high, nonexclusive). The disassembled call and flag-selection instructions matched the bytes in the packaged kernel Image.

Three board-kernel guests withheld the modeled reboot-mode provider. The timer reported ENODEV, the Wi-Fi workload stayed parked and no enumeration report appeared. Each virtual GPIO started in output mode. The independent host read its latch before releasing the CPU, during early SysV startup and after timer refusal.

| WLAN regulator and initial modeled GPIO 80 | First observation | After refusal |
| --- | --- | --- |
| Enabled node, output initially high | Low at 1.79 s, regulator bound | Low, regulator disabled with zero users |
| Disabled node, output initially high | High at 1.79 s, driver absent | High |
| Enabled node, output initially low | Low at 1.83 s, regulator bound | Low |

The first observations preceded the return program’s first record by more than six seconds. In two further boots the host seeded the reset and clock-request pins high as well. Disabling only the PCIe controller left the WLAN enable transition in place. The control and output values for GPIO 94 and 95 matched their initial values at both later samples, with the controller enabled and disabled. The handset’s bootloader handoff state, physical line voltage and behavior between samples remain unmeasured.

Two further boots of the 107-member image captured the independent timer through termination. With both PCI headers visible and USB collection complete, the modeled Download cell recorded one write at 555.005 s. With an unbound host, zero USB device controllers, no collection link and zero switch-route submissions, it recorded one write at 555.102 s. QMP reported a guest-initiated reset and QEMU exited successfully in each case. The serial and cell evidence were joined by guest boot ID. These observations establish a VM reset after a successful arm in both conditions. They supply no handset Download detection or Android return. An earlier no-host fixture stopped on its dependency on the absent forwarding interface and is excluded. The pin, timer and validator receipts are under `followup/rc0-enumeration-return/`.

The existing MAX77705 route-timer validator accepted the eight board qualifications in its allowlist. All eight DTs disabled RC0, its QMP PHY and TLMM. The enumeration image enables all three. Its actual passing H0 loader receipt was rejected by the route-timer qualification entry. A Wi-Fi physical scope would have to account for the regulator probe before userspace as well as the later PCIe, USB observation and return work. [Route-timer scope](../operations/S22PLUS_MAINLINE_MAX77705_ROUTE_TIMER_V1.md) · [Board regulator description](../../workspace/public/src/mainline/s22plus_wifi_h0/rc0-enumeration.dts)

## Can the board preserve the WLAN pin until the return timer arms and still enumerate?

A separate H0 candidate boots with the fixed-regulator node disabled. The SysV entry, return program and workload launcher retain their earlier bytes. Only the platform startup script names the new kernel module. After the return child arms, the module changes the one live DT status and waits for the platform bus to report a completed `reg-fixed-voltage` bind on that exact node. The successful insertion lets the script start the PCIe PHY. When the timer refused to arm, the seeded-high and seeded-low GPIO 80 output latches retained their initial values and the workload did not start. [Boot DT change](../../workspace/public/src/mainline/s22plus_wifi_h0/post_arm_gate/initially-disabled.dts) · [Bind observer](../../workspace/public/src/mainline/s22plus_wifi_h0/post_arm_gate/g0q_wlan_gate.c) · [Startup and report changes](../../workspace/public/src/mainline/s22plus_wifi_h0/post_arm_gate/platform-start.patch)

**Why a driver link alone was insufficient.** The fixed-regulator driver prefers asynchronous probe. In the first implementation the script sampled its sysfs driver link immediately after the DT update. A VM supplier introduced one second later allowed the regulator to bind, but the script had already skipped the PHY and neither PCI header appeared. With the bind observer the same delayed supplier produced both headers over authenticated USB. The observer waits up to five seconds for the completed-bind event after applying the DT change. In the eight-second delay control that wait expired. The regulator later bound on its own, while the PHY remained unloaded and the collector retrieved the negative report. The five seconds bound the event wait. OF notification and cleanup have their own execution time.

**What the collector can distinguish.** Local review found that the first candidate published a numeric QMP insertion failure when insertion had been skipped. The corrected producer records the gate’s actual `insmod` exit status. In three sealed USB reports, the gate/PHY results were `0/0` for a successful start, `22/unrun` after a gate timeout, and `0/254` when the gate succeeded and the requested PHY module was missing. These are userspace exit statuses. The separate registered field reports the observed driver state. The host checker accepts historical numeric reports and rejects a skipped attempt paired with a successful gate. Independent confirmation covered these three captured reports. [Host checker](../../workspace/public/src/mainline/s22plus_wifi_h0/enumeration_report.py)

The corrected enumeration guest also preserved the initial GPIO 80 control and latch at its pre-arm sample when seeded as an input or in an alternate mux with a high output latch. Both boots later selected GPIO output and returned the root and endpoint headers. In the full station guest, a seeded-high output went low after the timer armed, then high before link training. Debian negotiated WPA2-PSK with a disposable transition-mode AP, obtained a lease and checked 64 UDP round trips. This measures the software-directed sequence on modeled registers. The bootloader’s inherited state, board voltage and required pulse duration on the handset remain open.

The public module rebuilt byte-for-byte. Applying the DT and userspace changes reproduced the tested enumeration and station DTs, module and startup scripts. The corrected enumeration guest returned both PCI headers over USB, recorded one modeled Download-field write at 555.005 s and ended with a guest-initiated QEMU reset. For the 108-member enumeration RAM, two independent outer builds returned identical boot/AP bytes and the embedded Image, DT and RAM round-tripped. The loader passed 20 host cases, EL1/EL2 entry and EL3 rejection. The physical route-timer scope from the preceding comparison still has a different DT and observer. A future kernel or DT that provides the same ordering through its normal supply binding is a review point for retiring this H0 helper. The pre-arm latch controls and the late-supplier enumeration trial provide the comparison. Host receipts are under `followup/rc0-gate-outcome/`.

## Which part of the WLAN enable and reset interval does each regulator delay change?

**Stock handset.** Seven boot-log sequences bracket the interval between the DHD callback’s low output request and its next high output request. The two shorter intervals fall between 9.092 and 9.159 s, and the other five between 14.153 and 14.272 s. The lower bound runs from the completed off sleep to entry into the next on callback. The upper bound runs from entry into the off callback to the subsequent high readback. These are bounds on two software requests. The logs do not continuously observe the line between them.

The shipped ARM64 module’s board power table resolves to `dhd_wlan_power`. Both the off and on paths can print the same `WL_REG_ON on-step-2` label. When the modeled off request succeeded but the two subsequent input reads were high, the shipped instructions printed 1 and returned success. When the first on request succeeded, the initial read was low and the second request failed, the callback also returned success. In the caller’s post-callback path, success with a 10 ms delay selected a 10,000–11,000 µs sleep request, and success with 200 ms selected `msleep(200)`. Failure of the first directional request returned EIO and skipped the delay. These branch checks used modeled GPIO return values. No such failure was established on the handset.

Across the 40 distinct captures and two dumpstates, 26 task-labelled off transactions logged the 10 ms sleep completion, 10.946–13.435 ms after callback entry. Nine task-labelled on transactions logged a high readback and a completed 200 ms sleep. In all nine, the **same task** printed the controller’s reset assertion 37–124 µs after the sleep-complete message. The PHY readiness message followed the assertion by 5.381–8.133 ms, and the reset-release message followed readiness by 31–104 µs. Reset release to link initialization took 16.409–16.870 ms. A tenth on sequence retained the on, readback, sleep, release and link messages without task fields. It supplies a same-stream comparison only.

**Current board-kernel guest.** In all eight cold boots the GPIO witness observed an enable-low request, two reset-low requests, enable-high and reset-high in that order. Each test used the same post-arm enumeration RAM, the same initially high modeled latch and the same USB collector. Only the indicated DT delay properties differed. Times below are the observed ranges across two boots per setting.

| Regulator timing in the VM | Enable low request to enable high request | Enable high request to reset release |
| --- | ---: | ---: |
| Candidate baseline, 200 ms startup delay | 70.682–79.814 ms | 305.320–307.758 ms |
| 400 ms startup delay | 75.403–79.594 ms | 507.895–523.217 ms |
| 200 ms startup delay, 500 ms off-to-on delay | 511.511–516.398 ms | 307.911–308.083 ms |
| 400 ms startup delay, 500 ms off-to-on delay | 532.697–533.479 ms | 519.956–520.535 ms |

The regulator core applies the off-to-on delay before enabling. It initializes the last-off timestamp during registration for this initially disabled regulator. It applies the startup delay after enabling. The Qualcomm host has a further reset-release wait. Both PCI headers were returned over USB in every case. These comparisons locate the effect of each setting and give no physical minimum pulse width. The candidate’s delay properties remain as originally packaged. Private raw-data references, nine callback replays, stream controls and the eight sealed guest records are in `followup/stock-gate-power-window/`.

## Can a working station hide a missing PCI slot supply?

**Yes.** In the enumeration and full-station board DTs, the generic `pciclass,0604` port’s `lab,wl-enable-supply` is the sole DT supply property pointing to the WLAN regulator. Both corresponding VM descriptions have the same relationship. The regulator is active-high on TLMM GPIO 80 and initially disabled in the post-arm candidate. None of the four slot nodes declares an OF graph endpoint or slot clock. Calls in the packaged Image match the generic slot driver’s graph check, bulk regulator lookup, optional clock lookup and bulk enable.

Eight board-kernel boots varied the slot declaration and a separate test device’s request to keep the WLAN regulator enabled. The correctly wired slot brought up both PCI headers on its own. Removing the supply property, pointing it to an unwired regulator, or disabling the slot node yielded only the root header when there was no other consumer. In all three altered cases, adding the independent consumer restored both headers. The separate station guest completed authentication, DHCP and 64 checked UDP round trips in each of those three configurations and in the correctly wired control. The additional consumer exists only in the test fixtures.

| Slot declaration with independent consumer active | GPIO witness insertion | WLAN regulator consumers in the kernel summary |
| --- | ---: | --- |
| Correct and available | 0 | One active request from the slot and one from the test device |
| Missing supply property | 19 | Test device only |
| Supply points to the unwired regulator | 19 | Test device only. The slot requested the other regulator. |
| Correct property, slot node disabled | 0 | Test device only |

The GPIO witness checks the port’s declared supply, compatible strings and GPIO identities. It can therefore start on the disabled slot with intact properties. In three separate guests, the test device relinquished its request after USB had returned both headers. The correctly wired slot kept the WLAN rail enabled with one user. In the missing-property and wrong-regulator controls the count fell to zero and the output latch went low. The cached PCI device directory remained present in all three. The model does not simulate a subsequent radio power-loss response.

**What a future handset report can distinguish.** The late USB report now samples the slot’s own DT status, its supply phandle compared with the intended regulator, the platform driver symlink, the slot-specific consumer symlink on that regulator and the aggregate user count. For the disabled-slot control, USB returned matching phandle bytes, an explicitly disabled node, no observed slot driver link and a positive aggregate count. For the unwired-supply control it returned different phandle bytes and a driver link, while the expected consumer link on the WLAN regulator was missing. The correctly wired single- and two-consumer trials returned the same positive classifications. A sysfs driver link can appear before probe completes, a consumer link identifies an acquired handle, and the regulator user count covers all consumers. Individual enable requests were observed separately in the VM regulator summary. [Optional sysfs reader](../../workspace/public/src/mainline/s22plus_wifi_h0/rc0_report/slot-supply) · [Late USB report producer](../../workspace/public/src/mainline/s22plus_wifi_h0/rc0_report/late-report)

Local review caught an overstatement of driver binding and two failure-reporting issues. The corrected reader reports `linked`, classifies absent DT properties only after a successful directory listing, and discards a failed count read. The producer runs the optional helper with a three-second timeout and a one-second kill grace into a private side file. Tests with a sleeping helper, partial output followed by failure, and no helper all returned a sealed late report and a stable early report. Two outer builds reproduced the 109-member enumeration RAM, kernel and board DT. The loader passed 20 qualification cases, entered at EL1/EL2 and rejected EL3. Physical enumeration and supply behavior remain unmeasured. Private receipts are under `followup/rc0-slot-vote/`.

## Can USB reconnect between the two reads without mixing boots?

Three fresh board-kernel guests used the same enumeration RAM and strict SSH host-key pin. In one guest the virtual collector disabled and re-enabled authorization of the emulated USB device between reads. In another it detached and reattached the NCM interface driver. The collector observed the old network interface and test route disappear in both cases. It rediscovered the exact NCM parent, obtained a different interface index and reopened SSH. Each collector retrieved the sealed late file and reread an early file byte-identical to its first download. A third cold boot exercised the same collector without interruption. Physical cable removal and handset USB behavior remain unmeasured.

The collector pin matches the public part of the board image’s SSH server identity. The collector client identity also matches the board’s authorization. The earlier virtual collector archive inherited a copy of the server key. All three new collector fixtures omitted the server key, server configuration and server authorization file. The same pin worked across all three board boots, so it identifies the configured server key across boots. An expected boot ID can additionally bind a pair to a separately observed boot.

The host checker accepts the two captures with their individual SSH statuses, verifies both body hashes, checks the early samples and late watcher result and snapshot, and requires the boot IDs to match. It accepted 18 distinct retained guest boots, rejected all six ordered cross-boot combinations from the three new boots, and rejected an otherwise valid late file supplied with SSH status 75. Among the 18 boots, the late watcher ended **before** the last early sample in 15 and **after** it in three. These timestamps describe observation, not publication order. Matching files establish receipt association. Their contents determine what the guest observed. [Paired capture checker](../../workspace/public/src/mainline/s22plus_wifi_h0/enumeration_report.py)

Private receipts are under `followup/rc0-paired-boot/`. The optional CLI arguments are `--late-capture FILE --late-ssh-exit STATUS`; early-only validation retains its original interface.

## Which personal authentication method reaches the USB collector?

The previous sealed link file recorded the association, IPv4 address presence and default route. It omitted the authentication method. The revised Debian connection helper makes one bounded query to the running wlan0 supplicant. It records `wpa2_psk` or `sae` only when the supplicant reports a completed session and the corresponding exact key-management value. Other completed methods are unclassified. The report carries no SSID, BSSID or passphrase. The supplicant and kernel link readings occur in succession and can describe different instants. [Debian connection helper](../../workspace/public/src/mainline/s22plus_wifi_h0/debian/connect-station)

| Environment | Authentication evidence | Independent observation |
| --- | --- | --- |
| Post-arm board-kernel guest, modeled radio and WPA2/WPA3 transition AP | The USB client received a sealed link file with `wpa2_psk`. | The AP and station exchanged 64 checked UDP request/reply pairs. |
| Same board guest with an SAE-only AP | The USB client received `not_completed`, and the station sampled the supplicant scanning. | The modeled peer counted zero joins and installed keys. |
| Two software radios with an SAE connection | The same helper recorded `sae`. | Both peers received ping replies. The fixture established the link before invoking the helper and had no ifup executable. |
| Same connected software radios, status client substituted in the guest | Both a client returning partial fields followed by failure and a sleeping client yielded sealed `unobserved` results. | Association and address readings remained positive. The sleeping-client trial returned in 3.12 seconds. |

The new H0 station archive contains the post-arm WLAN regulator, the station DT and the revised helper. Two package outputs contained identical kernel, DT and RAM bytes. The loader passed 20 placement and execution cases and the EL1/EL2/EL3 entry checks. Using RAM extracted from the archive, the guest connected to the transition AP with a disposable profile supplied at boot, reported WPA2-PSK over USB and completed 64 UDP exchanges. In a separate radio-free boot, the same extracted RAM with the operator-selected profile delivered the exact private file to Debian with root-only permissions. The packaged supplicant also started with that exact file on loopback using its no-radio driver. Its control interface reported one configured network. Its SSID bytes matched the supplied profile, its enabled methods were WPA-PSK and SAE, and it reported RSN with optional management-frame protection. The no-profile base is retained as a verified delta against the earlier station package. Physical authentication to the selected home AP, its negotiated method and DHCP on the handset remain open.

The first packaging attempt exhausted the per-user shared-memory quota during a temporary kernel copy. The first loader invocation used a nonexistent base directory. Packaging resumed with the verified kernel and the retained, pinned loader source. The receipts and independent H0 review are in `followup/rc0-personal-akm/`.

## Which saved network name was the stock S22+ using?

At **01:47 KST on December 1**, the S22+ Android framework reported a completed primary Wi-Fi connection with the same SSID bytes as the operator-selected profile. The current security type was **PSK**. The on-device comparison returned only `selected_name=match` and `security=psk`. This identifies the network name and framework security class at that time. It leaves the individual access point, WPA protocol version and over-the-air handshake unmeasured.

The selected model, build, serial, USB topology and boot ID agreed before and after the single unprivileged read. The other ADB device in both inventories received zero commands. The boot ID also matched the earlier IPv4 observation. Those reads took place at different times, so the earlier address and route cannot establish packet delivery on this connection. The Wi-Fi-only grant closed after the read. [Fixed foreground observation](../operations/targets/S22PLUS_FYG8_GOAL_RESEARCH_V1.md)

**What the stock code reports.** In the service DEX extracted from the FYG8 Wi-Fi APEX, the nonroot path fetches the primary connection info. Its printer checks the completed supplicant state and emits the SSID, then formats the same WifiInfo object. In the framework JAR from the same APEX, the formatter calls `getSSID` and prints the stored security-type integer. Its constants assign 2 to PSK and 4 to SAE. Independent review caught an embedded NUL that could disappear in shell command substitution and cause a false name match. The corrected filter processes that byte before entering the shell variable. The binary regression and a failed-command control both passed. [Fixed status filter](../../workspace/public/src/scripts/revalidation/s22plus_wifi_current_status.sh) · [AOSP Wi-Fi status implementation](https://android.googlesource.com/platform/packages/modules/Wifi/+/0cd85b848c/service/java/com/android/server/wifi/WifiShellCommand.java)

A literal search of 40 distinct retained kernel logs and two July dumpstates found no occurrence of the selected name. Private raw receipts, the framework disassembly and comparisons are in `followup/stock-current-name/`. The physical result covers stock Android. Authentication and DHCP on the physical mainline station remain open.

## Does the return timer bound the time until Download appears?

The 555–570 s check bounds the timer child's decision to request a restart. The kernel still runs reboot notifiers and shuts down devices before it calls firmware. The board kernel's reboot-mode notifier, NVMEM writer, device shutdown, PCI shutdown, ARM64 restart and PSCI reset functions matched the bytes extracted from the packaged Image. The retained live FYG8 tree selects the SMC firmware interface under `/soc/psci`. Both Wi-Fi board trees and the closed ML069 tree select SMC under `/psci`. An earlier virtual-machine tree selected HVC.

**Same packaged kernel and RAM, modeled reset path.** Eight completed ARM64 guest boots ran the sealed enumeration or station RAM with a separate diagnostic supplement, a virtual reboot-mode cell and a virtual board tree. The three-sample report appeared despite WLAN gate status 19 and skipped QMP insertion. This series exercised return with Wi-Fi bring-up incomplete. At the end of each trace the kernel requested PSCI `SYSTEM_RESET` with zero arguments. QEMU recorded a guest-initiated reset. The normal station and enumeration images both reached this point using SMC. A separate cold control used HVC.

| Isolated guest condition | Observed order |
| --- | --- |
| Enumeration, ordinary shutdown | The cell stored the Download value at 555.100 s. The test device entered and left its shutdown callback at 555.101 s. The firmware reset request followed. |
| Same image, 20 s sleep requested inside the test device's shutdown callback | The cell held the Download value at 555.100 s. The callback entered at 555.101 s and returned at 576.480 s, after the timer’s 570 s cutoff. QEMU then received the reset request. |
| Provider refused the cell write | The submitted and retained bytes differed. Firmware still received the same reset request and the guest reset. |
| Guest reboot mode changed from cold to warm | The virtual firmware reported PSCI 1.1 and returned “not supported” for the 64-bit `SYSTEM_RESET2` feature query. The kernel issued the ordinary reset. The handset's response to that feature query is unmeasured. |

**Four historical handset observations.** The original decoders reproduced six distinct authenticated route-timer replies. Each observer sampled guest boot time after accepting the fresh request. The host timestamps for opening the attempt and journaling the completed evidence bracketed that sample by 205–299 ms. Four runs also had a positive, same-host-boot record of a Download device. Projecting the guest's 555 s milestone onto the host clock at equal elapsed rates puts host **recognition** about **9.92–11.81 s later** across these four runs, including bracket and millisecond rounding uncertainty. The records do not independently bound clock drift during the roughly 549 s projection. The projection does not measure when the handset reset, how long firmware took, or when USB first became visible. The other two runs supply no corresponding positive recognition timestamp.

**What is available for a physical trial.** Both current Wi-Fi archives differ from every AP in the eight pinned MAX77705 route-timer qualifications. The existing qualification entry rejects both Wi-Fi loader receipts. ML069 separately recorded automatic Download return, one original-A transfer and healthy Android on its own UFS image. The original-A archive still matched its pinned hash, single compressed boot member and decompressed boot hash in this host check. These results leave a Wi-Fi-specific attended owner and demonstrated handset return open. No device command ran in this investigation. [Existing route-timer qualification](../../workspace/public/src/scripts/revalidation/s22plus_mainline_max77705_route_timer_v1.py)

Private evidence is in `followup/rc0-reset-conduit/`. One initial station VM stopped before reset. Its replacement with a private memory-backed guest completed. For the write-error boot, the first host memory scan terminated after QEMU recorded reset. A streaming read recovered the single fault-tagged cell record and matched the report digest seen on that guest’s serial console.

## Does the Debian profile carry Android’s randomized station address?

The operator-selected Debian profile carries the network credentials. It contains no association or pre-association MAC policy and no explicit station address. On a radio-free boot the packaged supplicant loaded that exact profile and returned `-1` for network zero’s `mac_addr`. This value inherits the global supplicant policy. The Android settings screen separately showed a randomized MAC preference. [Debian supplicant association code](https://sources.debian.org/src/wpa/2%3A2.10-25/wpa_supplicant/wpa_supplicant.c)

**Stock implementation and records.** In the FYG8 Wi-Fi service DEX, the client reads its current address, asks the configuration manager for the address to use, validates that address and compares the two before reaching the native station-address setter. The configuration manager has persistent and nonpersistent branches. Its persistent path can look up the network key or calculate an address for that key. In 12 of 40 distinct retained kernel captures, a station-interface diagnostic was immediately followed by the DHD address-setter message with interface type 2 and the same task label. Across the captures and the two July dumpstates there were nine distinct pairs of timestamps, separated by 9–47 µs. These messages record entry into the address-setting path. They omit firmware acknowledgment and the AP’s view. The four `MacRandomizationSetting = 1` rows across the two dumpstates belonged to hotspot configuration. They cannot establish the saved station preference for the selected home network.

**Packaged Debian station.** Three cold boots used the extracted station RAM, the normal boot-time profile entry and the same disposable network profile. Each firmware peer received one current-address read and zero address writes on its control ring. Linux reported netdevice assignment type zero and retained the peer’s initial synthetic, locally administered address. Within each boot, the station address matched the AP’s sole authorized station and the hardware address in its DHCP lease file. The AP checked 64 UDP requests from the leased source IPv4 address, and the station verified the replies. Two BusyBox DHCP-server runs used different, deliberately configured one-address pools. Their resulting lease IPs differed while the station MAC stayed the same. The third run used dnsmasq, whose lease file recorded an Ethernet-type DHCP client identifier containing the authorized station MAC. The tests exercised virtual radios and a virtual AP. They used no home-network credentials.

**What the phone’s DHCP code can send.** The NetworkStack APK was extracted from the FYG8 system image and its ZIP members passed CRC verification. In its DEX, DHCP interface initialization copies the interface MAC bytes into the client hardware-address field. The Discover and Request builders receive that field. Both packet writers add option 61 using `getClientId`, which copies an explicit ID when present or prefixes the client MAC with the Ethernet type byte otherwise. The actual handset option 61, the home router's lease decision and the address a physical Debian station will receive from the BCM4389 remain unmeasured. Private receipts and disassembly are in `followup/stock-profile-address/`.

## Which board calibration reached the Wi-Fi endpoint?

The selected FYG8 handset reported DTB index 0 and overlay index 10. The retained live WLAN node has `nvram-ES = 0`. In the shipped DHD module, `dhd_bus_download_firmware` calls the board-revision helper. Its ARM64 instructions look up the Android WLAN node, read the selector and append `_ES10` when the value equals 1. All eleven overlay files matched their entries in the stock DTBO image. Overlay 10 first assigns 1 and then assigns 0 in a later fragment targeting the same WLAN node. A fresh merge with the selected base returned 0. The earlier four-base, eleven-overlay merge matrix agreed with the final assignment for each entry, with 1 at indices 0–6 and 0 at 7–10. The packaged Debian station contains the ordinary retail text under its g0q-specific filename.

**Stock transfers.** Across 40 distinct retained kernel captures and the two selected July dumpstate sections, nine distinct sets of timestamps joined a request for the ordinary file, ueventd finding that file for the exact RC0 endpoint, DHD reporting a successful download/readback comparison, and the later shared-memory log reporting the retail length token. Twelve kernel captures contained a full sequence, with overlapping captures contributing repeated observations. Request, comparison and shared-memory messages had the same task identity within each sequence. File discovery preceded the comparison by 68.169–89.764 ms. The shared-memory message followed the comparison by 361.933–366.072 ms. The stock logs identify the path and DHD's comparison result. They contain no digest of the bytes read back.

**What the current Debian loader selects.** The board-kernel VM used ordinary station startup and a virtual endpoint that compared the complete frame at chip release with independently generated Samsung reference bytes. All changes to the board files were confined to temporary VM inputs.

| Board-specific file | Generic file | Observed result |
| --- | --- | --- |
| Shipped retail file | Absent | Endpoint RAM matched the complete retail frame. |
| Absent | Retail | Endpoint RAM again matched retail. |
| ES10 | Retail | The complete frame matched ES10. |
| Retail entries with two unique entries swapped | Retail | The frame matched the reordered stream. Its key/value multiset, size and length token all matched retail. Its bytes differed. |
| Empty file | Retail | The traced board-specific request returned `-EINVAL`. The generic request succeeded, and the complete retail frame reached the endpoint. |
| File containing only a comment | Retail | The traced board-specific request returned success. The subsequent requests moved on to other file types. The generic text was never requested in the captured load sequence. At release the bytes matched none of the three complete reference frames. |

Where the virtual peer was set to expect the selected complete frame, retail, ES10 and reordered inputs all produced the same firmware build classification, external CLM acknowledgment and 64 successful UDP round trips. In a separate control the peer expected retail and received the reordered frame. It observed a matching length token and a full-frame mismatch. The negative fixtures stopped after the comparison and trace collection. These experiments distinguish file selection, byte identity and application connectivity. They do not measure the physical radio's response to a substitute calibration. Private receipts are in `followup/rc0-board-calibration/`. [g0q NVRAM framing code](../../workspace/public/src/mainline/s22plus_wifi_h0/g0q-nvram-framing.patch)

## Can a routed Linux host collect the Wi-Fi USB reports?

A read-only routing lookup on the workstation selected its existing IPv4 default gateway for the report address in both current images. The previous virtual collector assumed that any route to that address before USB attachment was an error. With a default gateway in the collector VM it stopped before USB import. That assumption worked for its original isolated underlay and would stop it on this host.

**Selecting the port.** A new host helper takes a single USB bus/port path supplied by the caller. It checks the product and speed on that port, selects the sole netdevice under its NCM control interface and checks that the class-net device links back to the same parent and bound driver. It rereads the device number and interface index before returning the tuple. On this workstation the actual guest control-interface modalias matched both installed `cdc_ncm` and `cdc_mbim` modules. The bound driver is observable in sysfs once a device exists. The selector reads a snapshot and supplies neither handset authentication nor ownership of a future attachment. [Port selector](../../workspace/public/src/mainline/s22plus_wifi_h0/host/select-report-net) · [Port-selection regressions](../../tests/test_s22plus_wifi_report_port.py)

**Separate collector routing.** In five ARM64 guest pairs, the test host moved the selected virtual NCM interface into a fresh network namespace and ran pinned SSH there. That namespace had a direct route to the report service and no default route. Both the enumeration and station RAM archives served same-boot early and late reports. In a separate control the collector's original namespace owned the report address on loopback, while the isolated collector still read both files from the board guest. During virtual USB deauthorization the direct route disappeared, SSH returned 255 with zero captured bytes and the original namespace retained its default route. After reauthorization the collector selected a new interface index, recovered the late file and reread the original early file byte-for-byte.

| Virtual USB negotiation | Host-observed bulk endpoints | Report retrieval |
| --- | --- | --- |
| High speed, 480 Mb/s | 512 bytes per endpoint | Both sealed files passed the host validator. |
| Full speed, 12 Mb/s | 64 bytes per endpoint | Both sealed files passed with the same board RAM and strict SSH pin. |

An initial selector recognized high speed only. The full-speed test limited the VM's UDC and set the matching USB/IP import speed. It exercised the packaged NCM gadget's full-speed descriptors. Eleven isolated sysfs controls also covered two matching products on different ports, the wrong driver and an ambiguous netdevice. No physical interface moved, no packet was sent to the workstation's default gateway by the route lookup, and no handset command ran. Actual enumeration and packet delivery through the workstation's USB controller during a mainline handset boot remain open. Private receipts are under `followup/rc0-host-report-port/`.

## Can the station join on the selected stock network’s observed channel?

At **02:44 KST on December 1**, one unprivileged D0 read of the FYG8 Android primary connection returned a match for the selected private SSID, PSK security and **5745 MHz (channel 149)**. All three fields came from one completed framework status response. The stock framework disassembly identifies the frequency field as `WifiInfo.mFrequency` followed by `MHz`. The on-device filter exported only the classifications and MHz. Both target and boot brackets agreed. The screenshot shows WPA2/WPA3-Personal and auto-reconnect enabled. The observation identifies the security method in use at that moment. BSSID, channel width and PHY rate were outside this read.

The packaged Debian station ran in three host simulations. Each used a disposable credential and an independently running hostapd. The virtual full-MAC peer advertised channels 36 and 149. For each trial the AP’s configured channel, its driver’s accepted frequency, the scan result’s chanspec and control channel, and the peer’s current-channel response agreed. The observer decoded the scan list and the channel sent by the station in its versioned join command.

| AP | Debian scan | Station join command | End-to-end observation |
| --- | --- | --- | --- |
| Channel 36, 5180 MHz | Included both channels | One entry, `0xd024` | Station reported 5180 MHz and WPA2-PSK. IPv4 succeeded and 64 UDP exchanges completed. |
| Channel 149, 5745 MHz | Included both channels | One entry, `0xd095` | Station reported 5745 MHz and WPA2-PSK. IPv4 succeeded and 64 UDP exchanges completed. |
| Channel 149, 5745 MHz | Limited to channel 36 | No join | All 14 scans excluded the AP. The peer withheld its BSS, zero EAPOL frames crossed and the collector reported no association or IPv4. |

The model supplies a 20 MHz BSS and carries traffic between guests. These runs establish channel selection, authentication and data flow in the packaged station with that model. Physical mainline enumeration, RF association with the personal AP and usable link width remain open. Private run evidence is indexed in `followup/rc0-channel149/d0-verified.json` and `followup/rc0-channel149/guest-verified.json`.

## What channel width did stock DHD record on 5745 MHz?

A stock kernel log collected on August 5 contains one `wl_get_bss_info` row reporting **5745 MHz, 80 MHz width and 390 Mbps**. The surrounding messages put the read during link teardown, before removal of the BSS from the cache. The driver masked the SSID. This is evidence of a historical stock observation. The December 1 observation identified the selected personal network and its frequency. Its current width is still unknown.

The search covered 40 distinct retained kernel captures, 22 recovery-log entries across the two July bugreports, and both dumpstate text members. Deduplication across the kernel inputs yielded 51 distinct byte streams. The stock row occurred in one stream. The two dumpstate text members contained no row in this producer's format. In the shipped FYG8 module the getter submits command 136 for BSS information, decodes the primary channel and band from the chanspec, then submits command 12 for the rate. At the format call, bits 11–13 of the BSS chanspec index a table of width strings. Entry four is `80`. The porting source labels these commands `WLC_GET_BSS_INFO` and `WLC_GET_RATE`. The width and rate have separate inputs even on this same log line.

**Reproducing the geometry in Debian.** An independent hostapd guest started a VHT AP on channel 149. Its kernel accepted a primary of 5745 MHz, center of 5775 MHz and width of 80 MHz. The board guest received the HT and VHT elements recorded at AP startup. Debian's BSS cache showed VHT width 80 and center channel 155. In each trial the station's join command requested the 20 MHz primary `0xd095`. The current-channel query came later.

| Station inputs in the model | Linux current-channel query | Association and traffic |
| --- | --- | --- |
| AP's HT/VHT and security elements, current chanspec `0xe09b` | 80 MHz, center 5775 MHz | WPA2-PSK completed, IPv4 available, 64 verified UDP exchanges. |
| Same AP and BSS, current chanspec `0xd095` | 20 MHz, center 5745 MHz | WPA2-PSK completed, IPv4 available, 64 verified UDP exchanges. |
| Current chanspec `0xe09b` and correct HT/VHT elements, with the previous 20 MHz AP's security element | 80 MHz, center 5775 MHz | Seven join requests. The AP received handshake message 2 and sent message 3. The peer counted zero installed keys and zero IPv4 frames. |

The last case exposed a stale test input. One byte of the advertised RSN capabilities differed from the running AP (`0x80` versus `0x8c`), although both offered PSK and SAE. Using the AP's own security elements restored the first case. The conflict control also shows why a physical report should retain the source of its width reading. The station can report 20 MHz while the BSS advertises 80 MHz and UDP succeeds. Neither read measures the width of individual radio transmissions. Private source and log hashes are indexed in `followup/rc0-channel-width/stock-verified.json` and `followup/rc0-channel-width/verified.json`.

## When does the sealed link report publish a width?

The station image now includes a `SIGNAL_POLL` row in the boot-bound link report. It samples only after the link check observed an association. Two completed supplicant status reads must agree on BSSID and frequency, with the poll between them. The producer verifies the poll frequency and the primary-to-center offsets before exporting the width and center frequencies. The BSSID stays in process memory. Failure of this observation leaves the row `unobserved` and preserves the independently sampled link, IPv4 route and authentication rows.

In the packaged Debian supplicant, the nl80211 backend takes the poll's primary frequency from its cached association frequency and reads the width and centers through `NL80211_CMD_GET_INTERFACE`. The two status snapshots can detect a change visible at either end. They cannot detect a departure and return between those reads. The row measures the driver's reported interface geometry. Per-frame transmission width and the AP's own advertised width require separate observations.

| Current packaged board station, AP on 5745 MHz with VHT80 | Sealed row received over simulated USB | Independent evidence |
| --- | --- | --- |
| Current-channel response agrees with the AP | Primary 5745, width 80, center 5775 MHz | WPA2-PSK, IPv4 and 64 verified UDP exchanges. |
| Current-channel response gives 20 MHz | Primary 5745, width 20, center 5745 MHz | Same AP advertisement, WPA2-PSK, IPv4 and 64 verified UDP exchanges. |
| Authentication fails with the stale security element | Unobserved | A separate `iw` read still printed 80 MHz. The peer recorded zero installed keys and zero IPv4 frames. |

A separate ARM64 software-radio station authenticated with SAE on 5180 MHz and reported a 20 MHz width. A failed poll that printed plausible fields, a substituted BSSID in the second status reply, and a stalled poll each produced `unobserved` while preserving the SAE row. The stalled-poll report took 3.21 seconds in that guest. The two optional calls can add about eight seconds at their deadlines. The independent return timer continues to run during those calls.

The prior kernel and board DT were reused. Of 200 RAM archive members, only the link-report producer changed. Two packaged copies matched and extracted back to the expected kernel, DT and RAM. All 20 loader cases and the three entry-level checks completed. The first packaging attempt exhausted host temporary storage during decompression of its second copy. The failed readback bytes and matching-file digests were preserved before reusing the qualified loader. A separate offline boot parsed the selected private profile with only loopback present. The shared base image contains no personal profile. Private package, report-seal and control evidence is indexed in `followup/rc0-connected-geometry/verified.json`.

## Can the host verify the first station and link reports after USB reconnects?

Four ARM64 collector boots read `wifi-enumeration`, `wifi-station` and `wifi-link` from the geometry-capable Debian station. The collector root namespace had both a default gateway and a local address matching the report service. The collector selected the virtual NCM port, moved its interface into a separate namespace and used pinned-host-key SSH there. For each command it retained the exit status and the exact stdout bytes. An independently calculated SHA-256 matched the bytes recovered from the collector’s serial transport.

| Modeled Wi-Fi or USB condition | What the host verified |
| --- | --- |
| 80 MHz and 20 MHz driver responses, in two boots | Each first link report matched its own station and enumeration boot. Both reported WPA2-PSK and IPv4. Each AP checked 64 UDP exchanges. |
| Failed Wi-Fi authentication | All three reports arrived over USB. The link report recorded no association, no IPv4 address and unobserved geometry. |
| USB detached between the station and link reads | The isolated namespace lost its route. The pinned SSH command returned 255 with zero stdout bytes. Reattachment produced a different interface index on the selected port. The final link file passed with the original station boot, and the AP completed 64 UDP exchanges. |

The [host verifier](../../workspace/public/src/mainline/s22plus_wifi_h0/station_report.py) takes three raw stdout files in command order and the actual exit status of each command. It checks the digests, canonical line framing, common boot and the current station and link formats. It rejected all 36 one-file substitutions across the four real guest captures. Independent review also exposed two gaps in the first implementation. The corrected checker rejects a resealed carriage return on the early boot line and an observed first link paired with a station that failed to expose a managed interface. [Regression cases](../../tests/test_s22plus_wifi_station_report.py)

The printed digests establish completeness and consistency of the three captures. Host-key verification and command selection are properties of the SSH acquisition. The checker expects first reports from this image, and a valid negative link report is a successful collection. The USB/IP transport and controller in these trials were virtual. The physical S22+ mainline attachment remains unmeasured. Private capture hashes and command results are indexed in `followup/rc0-host-station-reports/verified.json`.

## Does the stock Wi-Fi code examined offline match the mounted S22+ files?

At **03:20 KST on December 1**, an ordinary-shell D0 on the S22+ compared the shell-visible Wi-Fi files with the archived FYG8 image. The model, build, USB target and completed Android boot agreed before and after the read. It was the same boot that reported the selected personal network at 5745 MHz. Seven fixed fields returned across ADB. The observation used no service restart or connection change.

| D0 observation | Result |
| --- | --- |
| Mounted `com.android.wifi` APEX manifest | Matched all 24 factory bytes by SHA-256. The matching manifest declares version **352090000**. |
| Mounted `framework-wifi.jar` | Matched the 1,305,033-byte factory JAR used to disassemble `WifiInfo`. |
| Mounted `service-wifi.jar` | Matched the 5,076,278-byte factory JAR used to disassemble the Wi-Fi shell status and signal-poll paths. |
| Native `wificond` and vendor `wpa_supplicant` executables | Both digests unobserved. Init reported `wificond` running. The supplicant service state was unobserved. |

The fixed reader hashes up to 8 MiB per regular file. Each matched reference is strictly shorter than that limit, so an appended suffix would change the hashed input. Both factory ZIP checksums and the contained payload image were checked. Both JARs were re-extracted from the payload and their DEX members matched the files used for disassembly. In the two July dumpstates the matching version also appeared in paths for the decompressed Wi-Fi APEX. Mounted bytes establish the applicability of the Java artifact analysis. The D0 did not trace a particular method call, identify mapped executable pages or measure an RF exchange. [AOSP manifest field definitions](https://android.googlesource.com/platform/system/apex/+/refs/heads/main/proto/apex_manifest.proto)

**Why three fields could be unreadable.** Both native files have mode 0755 in the factory images. An offline reconstruction from ten FYG8 CIL policy files, using vendor mapping 31.0, denied the shell domain file-read access to both executable labels. The same reconstruction allowed reading the property label selected for `init.svc.wificond` and denied reading the label for `init.svc.wpa_supplicant`. This agrees with the four live outcomes. The live read exported no denial reason and did not attest the handset's loaded policy. All three policy companion hashes on the archived ODM image differed from their platform, system_ext and product counterparts, so the reconstruction used the split inputs. The initial host compilation with build-time assertions enabled failed. The host compilation using the Android init compiler options completed. [AOSP policy selection](https://source.android.com/docs/security/features/selinux/build#precompiled-selinux-policy) · [Android init compiler options](https://android.googlesource.com/platform/system/core/+/refs/heads/main/init/selinux.cpp)

The [fixed D0 profile](../operations/targets/S22PLUS_FYG8_GOAL_RESEARCH_V1.md) passed independent review. Private hash comparisons, source extraction records and the offline access decisions are indexed in `followup/stock-active-code/verified.json`, `references.json` and `policy-checked.json`.

## Do the stock and Debian drivers read back the PHY configuration writes?

Both drivers write the same 79 offsets in the PCIe PHY, but their initialization sequences make different observations. A replay of the shipped FYG8 ARM64 PCI driver used the 79 entries from the captured RC0 device tree. After every write it read the same address once. Returning the bitwise inverse of every written value on those reads still led to the same post-table delay request of 995–1,005 µs. The loop did not use the returned words to check equality.

The packaged Debian station ran with a QEMU observer on the modeled PHY window. The observer recorded CPU accesses from the QMP module. The guest supplied the loaded text base so each access could be matched to an instruction in the module extracted from the qualified RAM image. An instruction trace in a successful boot and in a held-busy boot also recorded the store barrier immediately before each of the 79 writes.

| Operation | Stock instruction replay | Packaged Debian driver in the guest |
| --- | --- | --- |
| 76 tuning entries | Each write followed by a same-address read | 76 consecutive writes from `qmp_pcie_init_registers`. No intervening PHY read from that function. |
| Power, software-reset and start controls | Three literal writes and three reads | Each control was read, modified, written and read back. A preset bit outside the changed mask survived all three updates. The stock replay replaced it. |
| PCS readiness | A bounded retry loop followed by a separate status read | When the busy bit was clear, one status read followed the control writes. With the bit held high, this boot sampled it 30 times. |

**The stock retry count alone does not identify the outcome.** Replaying the shipped poll and its final branch with controlled status values exercised both directions. A clear first sample followed by a busy final sample recorded zero retries and took the busy branch. Ten busy samples followed by a clear final sample recorded ten retries and took the ready branch. Eleven busy samples also recorded ten retries and took the busy branch. Those ten sleeps requested 1,000–1,005 µs apiece. In the 197 distinct retained stock sequences with reset, readiness and link messages, 191 recorded one retry and six recorded zero. The examined 40 distinct kernel captures and two July dumpstates had no matching per-access `rwmmio` trace line or diagnostic naming any of the three previously identified tuning differences.

With the modeled status clear, the Debian station associated, obtained IPv4 and completed 64 UDP exchanges. Holding only status bit 6 high preserved all 79 configuration writes and all three control readbacks. USB still returned sealed reports. The three early samples observed an unbound host, the station report found no managed interface and the link report recorded no association. An initial attempt to preset the control words through additional VM loader arguments left their first observed values unchanged. Replacing just those three words in the fixture's initial RAM file made the preset observable.

These are observations of driver instructions and modeled memory. Physical register visibility, analog lock and link margin on the S22+ remain unmeasured. The comparison supplies no board evidence for adding readbacks or changing the three tuning values. Linux documents the distinction between ordered MMIO access and completion at a device. [Linux device I/O documentation](https://docs.kernel.org/driver-api/device-io.html) · [Earlier offset and value comparison](#rc0-phy-programming-and-the-pipe-clock)

The private stock instruction replays, packaged-module traces, archive search and sealed guest reports are indexed in `followup/rc0-phy-write-observation/verified.json`.

## Can a missing regulator hide a PCIe PHY timeout in the USB report?

Yes. Five ARM64 boots used the qualified station RAM, the same kernel and the same modeled board. Each routed collector selected the virtual NCM port, used pinned SSH, obtained the early and late report from one boot and re-read the identical early file. The first four boots form a two-factor test. One input changes only PCS status bit 6 in the initial PHY RAM. The other removes only the `ldob6` name from the simulated RPMh command database. A fifth boot removes `ldob5` independently.

| Model input | PM8350 / QMP driver links in the late report | Retained PM8350 address error | Retained PCS timeout | PCI root and endpoint headers |
| --- | --- | --- | --- | --- |
| Both inputs available, PCS ready | Both present | 0 | 0 | Both observed |
| PCS held busy | Both present | 0 | 1 | Neither observed |
| L6 address missing | Both absent | 1, `ldob6` | 0 | Neither observed |
| L6 address missing and PCS held busy | Both absent | 1, `ldob6` | 0 | Neither observed |
| L5 address missing | Both absent | 1, `ldob5` | 0 | Neither observed |

All five log readers reached the end of their retained records with no leading gap or overrun. All four failed cases gave the same three early `host_unbound` samples. The late report distinguished an observed PCS timeout from a PM8350 resource error and named the missing resource. The L6-only and combined cases produced the same diagnostic fields. Restoring just L6 in the combined case exposed the timeout. Clearing only the busy bit left the L6 error visible.

**Where the probe stopped.** Nine separate short observer boots sampled execution sites in the packaged QMP module. With both supplies available, the module entered its probe, passed bulk regulator acquisition, registered its PHY provider and attempted the PCS status read, including in the busy case. In each missing-resource control the module had a loaded text address, but its probe-entry site was never observed through collection of the early file. One preliminary combined-case observer lost its terminal console marker after the early transfer. A fresh observer with a console-drain interval completed and was used for that comparison.

**Why a supplier message alone can point at the wrong rail.** The diagnostic guest found the QMP device waiting for the firmware node ending in `ldo5` in both the L6-loss and L5-loss cases. The qualified board DT and modeled DT list the PM8350 children in the same order, beginning with L6 and ending with L5. The RPMh regulator driver returns from the bank probe on the first child initialization error. In the L6 case this occurs before the bank can publish L5. The PCIe host's `waiting_for_supplier` attribute read zero even though the driver core recorded a deferral on the existing PHY device. The attribute checks unresolved firmware-node links. The driver core also checks managed device links and can defer on an existing supplier whose driver is unready.

For a handset capture, a retained zero in the PCS counter establishes how many matching messages the reader found. A preceding supplier failure can prevent the PHY status read altogether. The CPU trace and driver-core reasons above came from separate diagnostic boots. Voltage, PHY readiness and these fault combinations on physical mainline hardware remain open. Private capture seals, trace sites, source hashes and control results are indexed in `followup/rc0-fault-reports/verified.json`.

## What did the stock regulator driver report for the two RC0 supplies?

At **04:08 KST on December 1**, a fixed read on the stock FYG8 S22+ resolved the RC0 consumer links to the normal PM8350 L5 and L6 device-tree children. Both identity brackets passed, the previous 02:44 selected-network observation came from the same Android boot, and the grant closed after one read. The samples were taken sequentially. The rail observation did not sample connection status. [Fixed foreground observation](../operations/targets/S22PLUS_FYG8_GOAL_RESEARCH_V1.md)

| RC0 supply | Driver state | Driver voltage | Regulator core use count |
| --- | --- | ---: | ---: |
| PM8350 L5, `vreg-0p9` | enabled | 880,000 µV | 1 |
| PM8350 L6, `vreg-1p8` | enabled | 1,200,000 µV | 1 |

Both voltage values match the RC0 requests in the captured handset device tree. In the released FYG8 RPMh module, the VRM operations table resolves through its jump targets to getters for the enable and voltage request words. Replaying those ARM64 getters gave 880,000 and 1,200,000 for request words of 880 and 1,200. A zero voltage word returned the driver's unknown sentinel of 1. The enable getter returned 0, 1 and 1 for words of 0, 1 and 2. The regulator core exposes its aggregate use count. These readings establish the software state on stock Android. Pin voltage, current draw, settle time and the physical mainline PHY's readiness remain unmeasured.

An earlier ordinary-shell read could identify the consumer links but could not read any of the 115 regulator class names. A search in 40 distinct retained kernel captures and four dumpstate text members found no tagged rail row. The new private receipt in `followup/stock-rail-observation/` binds the two rows to seven raw captures and the exact D0 review. Independent host review found that canonicalizing a dangling OF link could accept a missing device-tree node. The corrected filter requires existing directories before and after sampling and rejects the dangling-link fixtures on GNU and BusyBox.

## Can the mainline driver report the stock voltages before it powers the PHY?

Yes. Four ARM64 guest conditions used the packaged station kernel and RAM. A diagnostic monitor resolved each regulator class device by its exact L5 or L6 firmware node and read its state, voltage and core use count. The emulated RPMh controller recorded the requests separately. A host read the early PCI report over the isolated virtual USB network. The two voltages in the table are L5 and L6 respectively.

| Guest condition | Reported voltages, µV | State and core use count on each rail | QMP consumer link | Commands received for each rail |
| --- | --- | --- | --- | --- |
| Normal PHY start | 880,000 and 1,200,000 | enabled, 1 | present | mode, voltage and enable |
| PHY node disabled before boot | 880,000 and 1,200,000 | unknown, 0 | absent | mode only |
| PHY status held busy | 880,000 and 1,200,000 | disabled, 0 | present | mode, voltage, enable and disable |
| L6 command database entry removed | neither class device present | unavailable | unavailable | none |

Disabling the PHY changed one property in the modeled device tree. Both rail providers registered and neither received a voltage or enable command through the observation window. By contrast, the busy-PHY case exercised both supplies and released them after the failed start. An earlier attempt to suppress the module using a kernel argument left the module present and the endpoint working. The packaged configuration forces its built-in command line.

The two getter functions in the linked kernel match the bytes in the station Image. One returns the driver's stored enable value and the other returns its voltage selector. The regulator core maps the selector to microvolts. Before the first enable or disable, the setter can cache the selected voltage and return success. A matching voltage on its own therefore cannot establish that the controller received a voltage command. A disabled state alongside that voltage cannot establish that the driver never attempted power-on. The stock D0 sample above remains an independent observation on the physical Android boot.

## Why could the PCI root reappear after a PHY timeout?

In a new same-boot USB report, the kernel recorded one PCS timeout. The 94-second window finished with the Qualcomm root header present and the Wi-Fi endpoint absent. The earlier timeout run finished with both headers absent. A separate guest log showed the first host probe return `-ETIMEDOUT`, then a second host initialization register the PCI bus while reporting that the link was down. Its RPMh controller recorded just one enable and one disable per PHY rail. Four additional boots followed the error return through the PHY, Qualcomm host initialization, DesignWare host initialization and platform probe.

**Error handling.** The packaged Qualcomm driver powers off every port if any call to `phy_power_on` fails. The generic PHY core increases its power count only when that call succeeds, but `phy_power_off` decreases the count even when it starts at zero. A later power-on calls the provider only when the count is zero. The driver also returned directly after a mode-setting failure, leaving earlier ports powered. These source paths explain how a second probe could skip the provider. The count itself was not sampled in the guest that registered the empty root.

The H0 correction releases only the ports successfully powered by the current call, in reverse order. The failed call retains its error code. Independent host review covered shared PHY references, the optional absent PHY, and the normal shutdown path. Replaying the corrected ARM64 controller loop with fixture callbacks checked 21 success and failure paths across empty, single, multiple, shared and optional-PHY port lists. [Controller correction](../../workspace/public/src/mainline/s22plus_wifi_h0/qcom-pcie-phy-power-unwind.patch)

**Whole-kernel comparison.** Rebuilding the original controller object reproduced the donor object byte for byte. Relinking the unchanged archive reproduced the previously packaged kernel Image. Replacing just that object gave a new Image. In the corrected guest, an initial busy PHY left the host unbound. A second platform probe while it was still busy produced a second timeout and another enable/disable pair on each rail. With the modeled status bit cleared, the third probe issued fresh enable requests and the host and endpoint appeared. The platform probe request returned shell status zero for both attempts. The driver links, endpoint and timeout observations distinguished their outcomes. An earlier diagnostic had selected the driver-specific bind attribute, which this driver suppresses. It did not initiate a second probe.

**Station regression.** With the corrected Image, the modeled station associated using WPA2-PSK on the 80 MHz AP at 5745 MHz, acquired IPv4 and exchanged 64 UDP round trips. A separate guest using a different BSS advertisement did not complete association and its sealed link report showed no IPv4. These guests used the existing disposable network profile. The unmodified handset supplies the stock reference. Mainline radio association on the handset remains open.

The two independent station AP builds contained identical boot, kernel, DT and RAM bytes. All 20 placement cases passed. Entry trials reached the expected target at EL1 and EL2 and rejected EL3. Earlier H0 packaging attempts exceeded temporary storage during the second copy. The completed pass used the same packager, verified file equality before sharing intermediate storage and checked both extracted copies against the input bytes.

## What is prepared for the first attended handset boot?

The first candidate is the **enumeration-only** package. It uses the corrected kernel with the prior post-arm enumeration DT and RAM. Its archive contains the PCIe enumeration workload and USB report service. The WLAN client driver module, its firmware and the station credentials are absent. Two independent AP builds matched through extraction of boot, kernel, DT and RAM. Both the candidate and the retained original-A archive have the sole member `boot.img.lz4`. Each decoded to the expected 96 MiB boot image. The enumeration candidate passed its own 20 placement cases and EL1, EL2 and EL3 checks. In a separate ARM64 guest using the same enumeration RAM and corrected kernel, the USB collector validated two same-boot reports. The late report contained both PCI headers, and the station console confirmed that no Wi-Fi PHY or profile was present. This is the scope of the prepared first experiment.

With the operator present, a new exact-target stock D0 again matched the selected network on 5745 MHz with PSK. The seven raw captures bracket the same completed FYG8 Android boot, the grant closed, and the other attached devices received zero commands. This establishes current stock connectivity at the time of the read. A future F1 owner still needs its own preflight and original-A health comparison.

**Before the dedicated owner.** The MAX77705 route-timer entry rejected this candidate's actual qualification digest. Its eight accepted receipts bind different hardware effects and a different report protocol. The approved-terminal bridge's current v79 selector matched its recorded receipt, but the receipt's source hashes differed for AGENTS.md, the common device details and the risk tiers. No transfer was issued. The missing scope needed to bind this enumeration candidate, the PCIe/GPIO and post-arm WLAN regulator operations, the exact report collector and a single original-A return. A physical run also requires a demonstrated usable Download fallback and current attendance. The host-verified rollback bytes and the timer results from earlier guests do not prove that fallback for this run. [S22+ target scope](../operations/targets/S22PLUS_FYG8_TARGET_CONTRACT.md) · [Current route-timer scope](../operations/S22PLUS_MAINLINE_MAX77705_ROUTE_TIMER_V1.md)

The two stable private archives and their verification records are under `followup/rail-class-mainline/` for the full station and `followup/attended-wifi-prep/` for the first enumeration trial. The latter directory also holds the stock read and the collector output. No handset boot result is claimed for either archive.

## Is the one-run physical enumeration path ready?

The operator selected one scoped attended operation. Independent review qualified the enumeration AP, its V3 task and original-A recovery, and the terminal dispatch update. The task checks the AP on its verified descriptor and accepts one immutable qualification. The Wi-Fi report reader can fail without blocking the original owner's recovery. The terminal reports both matched headers, root only, inconclusive evidence, or missing evidence as separate outcomes. A functioning report path is independent of the return result. [One-run policy](../operations/S22PLUS_MAINLINE_WIFI_ENUMERATION_V1.md)

A USB/IP collector confirmed that the exact gadget lacks USB manufacturer and serial sysfs files. The host rejects unexpected descriptors, binds the TCP socket to the selected USB interface, checks the device generation and verifies the SSH host key. A disconnected network namespace exercised actual OpenSSH descriptor passing, a not-ready late read, and same-boot early/late/early acquisition. The original early copy was unchanged. The four focused Wi-Fi tests, 111 shared mainline-session tests and 79 approved-terminal tests passed. The separate backend review verified 151 selected sources. The resident worker reported the new v80 receipt without restarting.

At approximately **05:00 KST on December 1**, the ordinary-terminal worker completed the exact task's preapproval D0 on the S22+. Its final journal row and raw health receipt passed the freshness and task binding checks. The receipt confirmed rooted stock Android and the original partition hashes, with zero device controls and zero partition transfers. Readiness is fresh for 300 seconds and can be observed again on the same unopened task. At preparation close there was no grant or candidate dispatch. The full station build remains outside this operation.

## Why did Odin reject the first physical enumeration package?

On December 1 the first attended owner entered Download and launched Odin once.
Odin rejected the candidate locally before opening a transfer. There were zero
candidate writes, zero original-A writes and no handset PCI report. After the
operator rebooted the phone, the 05:17 KST read-only check found a new Android
boot, completed startup, root and the expected FYG8 identity. The boot,
vendor_boot, dtbo and recovery hashes all matched the Android baseline. The
original journal and candidate claim remain consumed. The incident close links
the Odin output, manual return, health captures and timeline under the original
task. Its terminal status is `ANDROID_CLOSED_HEALTHY` and its research result
is `NO_PROOF_WIFI_ENUMERATION_ODIN_LOCAL_PARSE_FAILURE`.

The packaging tool wrote a 41-byte trailer ending in two spaces and `AP.tar`
plus a newline. The MD5 of the preceding archive matched that trailer. With
the delivered name `s22plus-wifi-enumeration.tar.md5`, the MD5 printed by the
actual Odin4 1.2.1-dc05e3ea matched the digest obtained by excluding 63 bytes
from the end. In an isolated namespace with no USB devices, the same bytes
passed the same binary's parser under both `AP.tar.md5` and an equal-length
control name. Changing one archive byte under the correct name reproduced a
checksum rejection. This identifies filename length as the cause for this
Odin build and this archive format.

The successor preserves the packaged basename `AP.tar.md5`. The candidate
and original Android return package each passed the pinned Odin binary at
their final delivery paths, with sealed stdout and stderr. After file
acceptance the isolated run terminated at the deliberately absent USB node.
The qualification also verifies the boot-only archive member and its digest.
The successor kept the same kernel, DT, timer and enumeration workload. Only
the authorized client key and SSH host key changed among 109 RAM filesystem
entries. In the guest, the report exposed both matching headers, and the
isolated OpenSSH collector retrieved early, late and repeated early reports
with the new keys. The successor and terminal backend v81 passed independent
review. At 05:29 KST the reviewed read-only preapproval check revalidated
the target and original Android health. The new task was prepared with zero
device controls, zero transfers and no grant at preparation.

## What did the physical mainline Wi-Fi enumeration run observe?

On December 1 at 05:31 KST, Odin completed the single candidate transfer
on SM-S906N/g0q. The USB NCM collector authenticated the new SSH host and
retrieved the early, late and repeated early reports on the first attempt for
each read. Their boot identities matched and the two early reports were
byte-identical. All three early samples (1.60, 2.93 and 4.08 seconds of
guest uptime) reported the Qualcomm RC0 header `17cb:0110`, the Broadcom
endpoint header `14e4:4441` and a 5.0 GT/s, one-lane link. The sealed late
report also showed exactly one matching endpoint, both live headers and an
unbound endpoint driver. The fixed decoder classified the pair as
`both_headers`. The package contains no Wi-Fi client driver, radio firmware
or station credentials. Association and IP traffic were outside this run.

At 05:40 KST the automatic Download observer stopped when a USB endpoint
disappeared during inventory (snapshot 197). No original-A transfer had
started. Download subsequently appeared on the bound port. The existing
attended recovery owner revalidated it and sent the original boot once
through Odin. Rooted FYG8 Android completed startup in a new boot, with the
boot, vendor_boot, dtbo and recovery hashes matching the preflight baseline.
The operation closed at 05:42 KST with `OBSERVED_WIFI_PCI_HEADERS` and
`ANDROID_CLOSED_HEALTHY`. This run used the recovery continuation after the
observer stopped. It does not establish uninterrupted automatic recovery.

## How is the first physical station test prepared?

The prepared one-run station image combines the corrected S22+ kernel with
the station DT, brcmfmac/WCC modules, the BCM4389C1 radio firmware, the
g0q board parameters and CLM data. Its RAM filesystem contains the
operator-selected private supplicant profile. Both independently generated
boot-only archives reproduced the same boot, kernel, DT and RAM. The pinned
Odin parsed that candidate and the original Android return package at their
final `AP.tar.md5` paths in a USB-isolated namespace.

Four sealed reports cover enumeration, station/firmware state, link state and
traffic. The traffic check brackets an interface-bound probe with completed
supplicant observations for the selected SSID and the same BSSID. It accepts
an ICMP reply from the directly routed gateway on wlan0. DHCP, a default route,
and a missing echo response are reported separately. A changed association
makes a transmitted probe unattributable. The USB report service has its own
network namespace. Network credentials, raw addresses and per-run SSH keys are
private.

With disposable credentials in the board-kernel model, the report showed a
matching association and a gateway echo reply. The simulated peer independently
verified 64 UDP round trips. When the expected SSID was deliberately changed,
the same modeled peer still completed 64 exchanges, but the station recorded
an unconfirmed target and skipped the echo probe. The physical trial uses
the gateway echo probe.
The isolated host harness also ran the actual OpenSSH socket proxy and collected
all four reports, handled a temporary not-ready result, and sent one matching
acknowledgement. A first host-only candidate could not authenticate the collector
because the probe user could not read its authorized public key file. The
qualified successor restored the donor file mode and used a fresh key pair.

In the modeled USB test the wrong receipt was rejected. A receipt matching
the four captured files reached the timer child. The emulated return cell
recorded the Download value at 26.830 s and QEMU recorded a guest reset.
An interrupted receipt cannot trigger a second host request. The same child
owns the 555 s fallback. In a separate boot the collector sent only an invalid
receipt and then exited. The modeled Download cell changed at 555.009 s and
QEMU recorded a guest reset. At 06:05 KST the physical S22+ passed its fixed
read-only preapproval health check on the original Android build, including
the four baseline partition hashes. The station task had no grant or transfer.
A fresh measured Download generation must still
pass the original owner's target checks before it sends the original A. The
station owner may reobserve one pre-enumeration USB departure after preserving
its diagnostic. An uncertain transfer has no retry. The [station run
policy](../operations/S22PLUS_MAINLINE_WIFI_STATION_V1.md) defines the exact
candidate and effects.

## What happened on the first physical station boot?

On December 1 the S22+ booted the single station AP. Both brcmfmac modules
loaded successfully and the PCI endpoint reported driver binding. The first
sample at 1.76 s did not confirm the endpoint header. At 3.47 and 4.61 s the
live Qualcomm and Broadcom headers matched, the link reported Gen2 ×1 and
the endpoint had the applications SMMU as DMA supplier. The managed-interface
observer did not find the required interface during its 100-second wait.
The firmware-ID and CLM observations require a managed interface and remained
unobserved. The link report recorded interface unavailable, with no ifup,
association or IPv4 address. The gateway probe was never sent. The captures
do not identify which firmware or interface-registration step prevented a
usable station.

The host validated all four same-boot reports, including the negative
traffic result. It recorded the USB return intent at 145.03 s from grant
opening and observed the exact new Download generation at 155.85 s, well
before the 555 s fallback. The original-A transfer completed at 159.03 s
from grant opening. The payload transfer and Download identity have separate
durable evidence from the SSH request. The same owner completed the return with
one candidate and one original-A transfer. The final read-only check verified
a new rooted FYG8 Android boot and matching boot, vendor_boot, dtbo and
recovery hashes. The task closed as `ANDROID_CLOSED_HEALTHY` with research
result `TARGET_WIFI_UNCONFIRMED`.

## Where did the physical station startup stop?

The four original captures establish PCI enumeration and two matched
configuration reads at 3.47 and 4.61 s. The root and endpoint headers were
`17cb:0110` and `14e4:4441`, with Gen2 ×1, 64 KiB and 4 MiB BARs, and the
applications SMMU as DMA supplier. The 1.76 s sample saw the brcmfmac driver
link while the endpoint header was still unconfirmed. The first station
observer then spent 100 seconds looking for a managed interface belonging
to that PCI device. Its report contained no firmware-ID or CLM result,
the first link check skipped ifup, and the traffic check sent no probe.

The packaged module matched the retained brcmfmac ELF byte for byte. In
the floor kernel, `really_probe` publishes the driver symlink before calling
the driver's probe. The PCI probe configures host wake before submitting
the asynchronous firmware request. Its setup callback handles firmware
startup and shared memory, rings and interrupts, then invokes the core
attach path. Core preinitialization precedes `wiphy_register` and primary
netdev registration. A later setup failure can detach the driver and remove
the wake IRQ. The first station observer checked several conditions together,
including endpoint identity, PHY membership and the interface's managed
type. It queried the firmware ID and CLM only after those checks passed.
Consequently the original reports cannot distinguish a firmware failure,
an interface registration failure, or the observer missing an interface.
The first negative report is a snapshot of its observation window.

The earlier successful VM had no host-wake GPIO on the endpoint and recorded
zero named wake IRQ rows. The handset had the GPIO property and also recorded
zero. The VM reported a DMA domain without identifying the handset's SMMU
supplier. Its radio peer modeled the firmware's shared-memory publication,
MSI and control replies. A matched file in the guest RAM image establishes
the input bytes, while those hardware responses still require handset evidence.

The successor retains a 64-entry read-only history in module RAM and reports
binding, PHY and netdev counts even after an unsuccessful managed-interface
search. Stages carry the actual signed return codes from the instrumented
calls. Firmware submission and callback records can interleave. Entries from
multiple probes share the same ordered list; an overflow flag identifies
an incomplete history. No radio retry, GPIO workaround or extra hardware
register access was added.

| Changed input in the ARM64 model | First decisive new evidence | Result |
| --- | --- | --- |
| Qualified diagnostic module, original VM wiring | Shared memory, firmware control, wiphy and primary netdev all returned 0 | Managed interface and gateway reply |
| Add the board's GPIO 185 host-wake selection to the modeled TLMM | Host-wake registration returned 0 and one named IRQ appeared | Managed interface and gateway reply |
| Remove the radio firmware binary only in the guest | Firmware file callback returned −2; no CPU-release event | No managed interface |
| Withhold the shared pointer in the modeled radio with GPIO 185 configured | Files available and CPU release returned 0, then shared-memory wait timed out (−19) | No managed interface |
| Inject −5 at wiphy registration in a VM-only copy of the module | Firmware boot and control returned 0, then the wiphy step recorded −5; the wrapper returned −12 | No managed interface |

With the same GPIO 185 configuration, the stalled-firmware and failed-wiphy
guests reproduced all five original handset station rows byte for byte:
module load, wake state (property present, enabled, zero named IRQs), firmware
ID, CLM and station result. In the first guest the radio CPU was released but
the shared-memory handoff never finished. In the second, firmware control
and the CLM step had already succeeded. These distinct paths explain why
the original five rows cannot identify the handset failure.

The registration fault is a controlled substitute for the kernel call. The
injected module is excluded from the handset package. The unmodified timer,
first-report USB acknowledgement and original Android return procedure are
reused. The inner RAM archive differs from the first station run in the
diagnostic module, station reporter and the two trial SSH keys. Both final
Odin paths passed the same isolated parser check. The private comparison is
retained in `followup/station-startup-diagnostic/`.

## Which operation failed on the diagnostic handset boot?

On December 1 the second station owner retrieved all four sealed reports
from the S22+. All three early PCI samples had matching live headers,
Gen2 ×1 and an applications-SMMU DMA domain. The station report later
observed the endpoint unbound, with zero associated PHYs and netdevs.
The module retained 19 startup events with no overflow and one probe entry.

| Physical milestone | Recorded result |
| --- | --- |
| Chip attachment, required host-wake setup and OTP | Completed successfully |
| Firmware file callback, radio CPU release, shared-memory initialization and firmware boot | All returned 0 |
| Completion mode, rings, scratch buffers, PCI IRQ registration and bus preinitialization | All returned 0 |
| Firmware control preinitialization | First failure: `fw_control=-5` (EIO) |
| Caller and cleanup | `bus_attach=-5`, then `setup_failed=-5` |

The exact packaged module narrows this further. In `brcmf_c_preinit_dcmds`
the only negative exits before the mandatory `clm_step` record are the
`cur_etheraddr` operations: reading the current MAC, setting a supplied MAC,
or replacing the firmware default. A GET_REVINFO failure alone continues to
the CLM call. No CLM event was recorded. This identifies the MAC-control
exchange as the failing substage. The report does not distinguish GET from
SET or reveal whether a command completion or interrupt reached the host.
The successful VM peer recorded `cur_etheraddr` as its first control query
and completed revision, CLM, PHY registration and traffic. The handset never
reached PHY/netdev registration, authentication, DHCP or a gateway probe.

The host requested early return after validating the four reports and observed
the new Download generation 10.82 seconds later. The same owner completed one
original-A transfer. A fresh rooted FYG8 Android boot matched all four baseline
partition hashes. The task closed as `ANDROID_CLOSED_HEALTHY`.

## Can the first MAC response be tested in one attended series?

The first candidate keeps the original 2-second response window for the initial
MAC exchange. It records GET/SET, host submission rc, observed PCI IRQ handler
and IOCTL completion increments over the exchange, wait result, firmware status
if received, and the return code passed to MAC initialization. An IRQ increment
can be unrelated to the request. A successful host submission alone cannot
show that the radio consumed the command.

The conditional second candidate changes one driver constant: its first MAC
response may take 6 seconds. It does not resend that command. Both candidates
reproduce the diagnostic kernel and DT, carry the same station profile, and
retain the same reporting/recovery behavior. Their separately rekeyed reports,
new modules and boot-only archives were checked through both independent
packaging passes and through Odin at the final candidate and original-A paths.

| ARM64 board model control | 2-second candidate | 6-second candidate |
| --- | --- | --- |
| Normal first MAC completion | Gateway echo reply | Gateway echo reply |
| Delay the virtual peer's first MAC MSI by 3 seconds | First GET submitted, wait expired, preinit returned EIO | Completion received and gateway echo reply |
| Wrong endpoint MSI mapping | First GET submitted, no IRQ/completion counted in the wait, timeout and EIO | Outside this control |

The two durations distinguish a late response from cases in which extending
the wait has no effect. These modeled outcomes do not establish that handset
interrupt delivery is late. The raw first-step timeout, four reports,
uninterrupted journal, original-A transfer and final rooted health must
satisfy the [attended station policy](../operations/S22PLUS_MAINLINE_WIFI_STATION_V1.md)
before the second launch. An unexpected result ends the pair. The physical
operator remains present and can stop new effects; the current original-A
recovery keeps its original owner.

Both H0 tasks and their images were prepared. Only the first connector
declaration has a preceding closure at preparation. The second declaration
must bind the actual first task's healthy closed record. Within a returned
series, each eligible connector entry reuses the operator's original series
statement and its step number. Preparation and the first read-only preapproval
health check issued no station transfer. Private raw model evidence and the
series verification index are in `followup/station-mac-control-a/` and
`followup/station-mac-control-b/`.

## Did six seconds allow the handset to finish the first MAC query?

On December 1 both S22+ candidates ran under the same attended series
approval. The first task closed on verified original Android. The second
task's admission rederived the complete timeout trace, final health and
uninterrupted journal from that first owner. Each candidate made its own
initial `cur_etheraddr` GET on a fresh boot.

| Handset measurement | First boot | Second boot |
| --- | --- | --- |
| MAC completion wait budget | 2 s | 6 s |
| Submission return | 0 | 0 |
| PCI IRQ handler count increment | 1 | 1 |
| IOCTL completion handler count increment | 0 | 0 |
| Wait result / GET result | −110 / −5 | −110 / −5 |
| Managed interface / gateway probe | Unobserved / unrun | Unobserved / unrun |

Each sealed history contained 26 events with no overflow. Both probes had
passed firmware startup, shared-memory setup, PCI IRQ registration and bus
preinitialization. After the unsuccessful GET, firmware-control initialization
and bus attach both returned EIO. Both end snapshots showed an unbound
endpoint and zero associated PHYs and netdevs. The one handler invocation
covers the interval beginning before submission. The trace does not attribute
its cause to this GET, show that the radio consumed its descriptor, or show
a device-written completion entry. In particular, the modeled 3-second MSI
delay was rescued by the 6-second wait; the physical comparison did not
reproduce that behavior. A discriminating observation would join control
submission consumer progress, completion ring producer progress, and the
driver's drain of that ring for the same request.

Both owners observed a new Download generation about 10.81 s after the
report acknowledgement intent, transferred the original boot once, and
verified a new rooted FYG8 Android boot with matching boot, vendor_boot,
dtbo and recovery hashes. Both tasks closed as ANDROID_CLOSED_HEALTHY.
Both series reservations are consumed.

## Did the handset advance past the first MAC request?

On December 1, the S22+ reported a 64-slot submission ring and a 64-slot
completion ring. The 2 s candidate recorded the reserved slot and sampled
each peer index before the first GET and after its wait. It used the
existing control-drain and sequence-check paths to count host observations.
Each number below comes from the sealed station report. The measurements
are sequential. They do not carry a transaction identifier.

| Observation | S22+ | VM with request held | VM with MSI delivery disabled | Normal VM |
| --- | --- | --- | --- | --- |
| MAC GET slot | 1 | 16 | 16 | 16 |
| Host submit write index | 1 → 2 | 16 → 17 | 16 → 17 | 16 → 18 |
| Peer submit read index | 0 → 2 | 16 → 16 | 16 → 17 | 16 → 18 |
| Peer completion write index | 0 → 1 | 0 → 0 | 0 → 2 | 0 → 2 |
| Host completion read index | 0 → 1 | 0 → 0 | 0 → 0 | 0 → 2 |
| Control drain calls / marker mismatches | 1 / 0 | 0 / 0 | 0 / 0 | 1 / 0 |
| IOCTL completions / wait result | 0 / timeout | 0 / timeout | 0 / timeout | 1 / success |

The handset's peer consumer index advanced past the MAC request slot, and
the host drained one control entry. The MAC query timed out with EIO from
firmware control before registration. The final observer found zero PHYs and
netdevs. The personal-network trial never reached association or gateway
traffic. The report contains no type or status for the drained entry, so its
relationship to the MAC command is unknown. The driver dispatches a request
acknowledgement (0x0a), a completed IOCTL (0x0c), and general or ring status
to different branches. Only the completed IOCTL enters the counted handler.

The host producer was already at slot 16 before the GET in the normal VM,
but at slot 1 on the handset. The exact driver initializes its rings at zero.
During attachment it fills the data RX ring first, using the same 1,024-entry
RX packet-ID pool as the subsequent event and IOCTL response posts. It then
requests eight event buffers and eight IOCTL response buffers. A short post
does not fail attachment. The virtual peer requests 100 initial RX buffers.
The handset's advertised count, successfully posted buffers and first
allocation failure are unmeasured. Those counts and the type of the drained
entry are the most direct follow-up. The current capture alone cannot
establish pool exhaustion, DMA mapping failure, or a firmware rejection.

The four USB reports passed the production parser and the original owner
issued its receipt-bound early return request. The same owner observed a
new Download generation and transferred the original boot once. Rooted FYG8
Android and all four partition hashes (boot, vendor_boot, dtbo and recovery)
verified at 213.88 s from grant opening. There was one candidate transfer,
one original transfer and no stopped event. The host round-tripped the
packaged kernel, DT and RAM. Only the diagnostic module and two run-specific
SSH key files differed from the preceding 2 s RAM. The final candidate and
original boot AP passed the same isolated Odin at their delivery paths.
The host loader passed 20 placement cases. The guest accepted EL1/EL2 and
rejected EL3. A separate positive guest using chip-resident indices recorded
an IOCTL completion and a gateway reply while the sampled host read index
was still zero. Wakeup can precede publication of that index. This reinforces
the need to interpret the index alongside the handler counter and wait result.
Private receipts are in `followup/station-ring-observe/` and
`workspace/private/outputs/s22plus-wifi-ring-h0-20261201-1/task-1/`.

## Can RX packet IDs explain the missing first IOCTL response?

The next S22+ station records the firmware's requested RX count, the driver's
posted data, event and IOCTL-response buffer counts, the first normal control
message type during the query, and the initial event/response posting failure
branches. The request type, command payload, radio firmware and recovery path
are unchanged. A full packet-ID table is distinguishable from a failed DMA
mapping or socket-buffer allocation in the posting path.

| ARM64 board guest | Data requested / posted | Event / response buffers posted | First control type | Outcome |
| --- | --- | --- | --- | --- |
| Ordinary model | 100 / 100 | 8 / 8 | 10 (request ACK) | WLAN gateway reply |
| High RX demand | 1,023 / 1,023 | 1 / 0 | 10 | First GET timed out |
| Same high demand, 17 IDs reserved from data | 1,023 / 1,007 | 8 / 8 | 10 | WLAN gateway reply |

The high-demand model explicitly sends an ACK when a GET arrives without a
posted response buffer. This model rule is an input to the test. Exhaustion
of the 1,024-entry packet-ID table was measured in the actual driver for
both initial control-buffer classes. Reserving 17 entries leaves space for
eight events, eight responses and one replacement before the completed
buffer's ID is released. The peer, kernel, firmware files and network trial
were the same in the high-demand comparison. Both positive guests retrieved
the sealed reports and the collector rejected a stale acknowledgement in
all three guests before the early return. Private verification receipts are
under `followup/station-pool-observe/` and `followup/station-pool-reserve/`.

The independently reviewed attended research cycle admits up to three runs
within two hours. Each subsequent candidate is adopted against the preceding
healthy closure. The scope, station capability and selected bridge are frozen
by the one series approval. Each candidate's own declaration is pinned in
its claim and rechecked before new effects. The first candidate measures
buffer availability on the handset. The correction requires a separate
evidence-based candidate review within the same approved session.

## Did the physical S22+ exhaust its first IOCTL response buffers?

The first slot of the December 1 attended cycle measured a firmware request
for **1,535 data RX buffers**. The S22+ driver posted 1,023 data buffers,
one event buffer and zero IOCTL response buffers. Both initial control posting
paths reported reason 4, exhaustion of their shared 1,024 packet IDs. The
host posted the MAC GET at slot 1, the device-reported submit consumer moved
from 0 to 2, and both completion indices advanced from 0 to 1. The one
drained item was general status (type 1). Its status payload was not sampled.
The IOCTL completion counter stayed at zero, the 2 s wait expired, and the
probe ended before creating a wireless interface.

The high-demand virtual peer returned type 10 because its empty-response-pool
test explicitly emits a request ACK. On the handset the measured type was 1.
The common observation was ID exhaustion and an empty response pool. The
host recovered four reports and the original owner returned the device to
rooted FYG8 Android at 213.00 s. Boot, vendor_boot, dtbo and recovery hashes
matched the reference, with one N transfer and one A transfer.

The candidate for the next slot caps posted data buffers at 1,007, reserving
17 of the 1,024 IDs for events, IOCTL responses and replacement. After
the physical count was recovered, a fresh ARM64 guest was given that exact
1,535-buffer demand. It posted 1,007 data, eight event and eight response
buffers, completed the MAC GET and received a WLAN gateway reply. A separate
100-buffer control retained all 100 data buffers and also received a reply.

## Did reserving control buffers bring up Wi-Fi on the handset?

Yes. In slot B of the same attended session, the S22+ again reported a
firmware demand of 1,535 data RX buffers. The revised driver posted 1,007
data buffers and eight buffers each for events and IOCTL responses. Both
control posting failure fields were zero. The module and the per-trial SSH
keys were the only changed RAM members.

| Handset observation | Slot A, existing allocation | Slot B, control reserve |
| --- | --- | --- |
| First MAC GET slot | 1 | 16 |
| First control type during the GET | 1 (general status) | 10 (request ACK) |
| Completion producer / host consumer after the wait | 1 / 1 | 2 / 2 |
| IOCTL completion count increment | 0 | 1 |
| MAC GET result | −5 after timeout | 0 |
| Registered wireless PHYs / network interfaces | 0 / 0 | 1 / 1 |
| IPv4 gateway echo via wlan0 | Unrun | Reply |

The four same-boot reports showed a managed interface, the cached FYG8
firmware identity and acknowledged external CLM upload. The supplicant
associated with the selected personal network using WPA2-PSK. The station
obtained IPv4 and had a main-table default route on wlan0. Its channel poll
reported 5,745 MHz primary, 80 MHz width and 5,775 MHz center. The workload
matched the selected network and verified a reply from its IPv4 gateway over
wlan0. This measures an on-link round trip for this boot. Throughput, Internet
reachability and long-run availability were outside the trial.

The same owner acknowledged the four reports, observed a fresh Download
generation, transferred the original boot once and verified rooted Android
with matching boot, vendor_boot, dtbo and recovery hashes. The ready evidence
was recorded at grant +56.80 s and final Android health at +118.48 s. Both
slots have sealed healthy closures. The third slot remains unclaimed and the
session's success rule rejected it on revalidation. Private evidence is in
`workspace/private/outputs/s22plus-wifi-cycle-{a,b}-h0-20261201-1/task-1/`.

## Can the mainline station reach a public HTTPS endpoint?

**Yes.** On December 1 the physical S22+ joined the selected network with
WPA2-PSK and obtained IPv4. The sealed traffic report recorded
`gateway_echo=reply`, `dns=answer` and `https=reply` in the same boot. The
client used the permitted A record returned for `one.one.one.one`, verified
the TLS hostname and certificate chain, sent one HEAD request and received
an HTTP status line. Both sockets were bound to wlan0. The channel poll
reported a 5,745 MHz primary and 80 MHz width. The capture records the
outcome of the status-line check; the exact HTTP status code was not retained.

The owner retrieved all four reports, observed a fresh Download generation
and transferred the original Android boot. Rooted FYG8 Android was verified
118.22 seconds after grant opening, with matching boot, vendor_boot, dtbo
and recovery hashes. The journal recorded one candidate transfer, one original
transfer and no stopped event. Raw captures, timeline and closure are under
`workspace/private/outputs/s22plus-wifi-internet-h0-20261201-1/task-1/`.

The gateway-success image supplies its kernel, DT, firmware, DHCP, wireless
driver and restoration path for this trial. Two new RAM files contain the
ARM64 client and a public Mozilla CA bundle. The traffic reporter calls the
client after a successful gateway echo on the selected BSS. An IPv4 UDP
socket bound to wlan0 asks the primary public resolver for an A record for
`one.one.one.one.`. The client accepts an answer for that name only from the
two standard IPv4 addresses. It attempts one authenticated HTTPS HEAD on the
selected address, or the fixed primary address when resolution fails, and
does not follow a redirect. Both outcomes are sealed in the same-boot traffic
report and bracketed by the station's BSS check.
[Cloudflare's resolver addresses](https://developers.cloudflare.com/1.1.1.1/ip-addresses/)

In isolated network namespaces the exact ARM64 client, with a fixture CA and
no physical network access, verified a DNS answer and an HTTPS 204. Separate
sessions rejected a certificate for a different hostname, an untrusted issuer
and a malformed HTTP status. A loopback A answer was rejected and the fixed
public-address fallback completed against the fixture. In the board VM, the
gateway replied while the external DNS attempt failed and HTTPS timed out;
the host retrieved that negative result, rejected a stale return acknowledgement
and observed the modeled early reset. The production CA bundle is part of the
qualified AP. The final path for both the candidate and original A passed the
same isolated Odin preflight. Private receipts are under
`followup/station-internet/`.

## Evidence boundary and next physical discriminator

First distinguish a bound RC0 host from one that stopped during domain attachment. For an unbound host, provider binding and an RC0-attributed missing-table message can distinguish a pre-probe failure from an unknown cause. The December 1 handset run established RC0 link and exact endpoint enumeration with the qualified board sequence. Interrupt delivery and radio firmware startup require separate observations. A subsequent successful firmware exchange should report the chip, firmware build, shared revision/flags, accepted board data and CLM. A wiphy, a managed interface, association, and bidirectional IP traffic each have a separate observable result. Recovery from a stalled boot, suspend/resume, and sustained operation require their own evidence.

Host evidence is retained in `workspace/private/analysis/s22plus-wifi-20261129/`. The initial D0 directories and later scoped D0 captures under `followup/` retain the corresponding identity brackets and read results. The selected stock tree, decoded floor tree, ARM64 disassembly, recovered firmware hashes, calibration harness, builds, source replay receipt, and same-conversation Carbon replies are under this directory. The December 1 physical run and its raw USB evidence are retained under the second enumeration task in the private outputs tree.
