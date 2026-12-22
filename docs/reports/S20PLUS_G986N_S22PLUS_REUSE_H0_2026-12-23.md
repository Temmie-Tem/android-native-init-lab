# Shortest S22+ base v2 port to the Galaxy S20+ 5G

23 December 2026 · H0 · SM-G986N / y2q / G986NKSS8IYC2 · SM8250 (Kona v2.1)

**Keep 6.18.0 through the first authenticated USB SSH boot. Move ongoing development to
7.2.11 before porting the late UFS stack.** First prove button-free Download from a
responsive RAM kernel. Then add NCM and a single key-only health command to that boot.
The shortest path uses the y2q loader, return code and existing Debian arm64 Dropbear
fixture. Wi-Fi, installed Debian, charge control and a hardware watchdog can wait.
This is the first server milestone in [the S20+ goal](../../GOAL_S20PLUS.md).

**Measured** means inspected artifacts, host checks here or the cited earlier handset
record. **Reported** means operator or public port evidence. **Inferred** marks port
choices and estimates. **Unknown** covers missing y2q measurements. This is a design
comparison against `bf31a337a8`. No new handset or VM run, policy change or run authority.

## What actually shipped

* **Measured, S22+.** The [12 h ACM boot](S22PLUS_BV2_ACM_12H_2026-12-20.md)
  produced 1,441 rows. The later [early ACM boot](S22PLUS_BV2_30M_FSA_RUN_2026-12-23.md)
  produced 61 rows and 359 watchdog keepalives in the 30 min trial. Both closed healthy.
  The latter sealed Image matches the retained `7.2.11-g0q-ram-h0` ACM build. Its config has
  `SCSI_UFSHCD=n`. L0/L1 ran RAM PID 1, station, authenticated HTTP and SSH **banner**
  checks. [Installed Debian PID 1, SMP8 and actual SSH over USB and LAN](S22PLUS_MAINLINE_SMP_RUN_2026-12-03.md)
  came from a different build. L2, charge stop and signed rescue are separate work.
* **Measured, S20+.** [December 3](S20PLUS_G986N_USB_DOWNLOAD_2026-12-03.md)
  established two-way RAM PID 1 ACM with a fresh nonce after replug. December 4 AP
  `7437ccf1…` appeared on USB2 at +61.235 s after a replug cue. The retained record
  `runs/s20plus-g986n-opp-handoff-replug-f1/run-1796372573654479353` has one completed
  candidate transfer, one original transfer, healthy rooted return and
  `OPP_HANDOFF_NO_PROOF_ORIGINAL_RETURNED`. The marker objective stayed open.
  **Reported today** are about 11 GB usable RAM, MAX77705, PCA9468, S2MPB02, KLUEG8UHDB
  and BCM4375B1 files. RAM capacity does not establish free bootloader placement space.

## Reuse inventory

Paths below start at [workspace/public/src](../../workspace/public/src/).
`B` = [platform/base_v2](../../workspace/public/src/platform/base_v2/),
`S` = [platform/soak12h](../../workspace/public/src/platform/soak12h/),
`M` = [mainline](../../workspace/public/src/mainline/),
`Y` = [mainline/s20plus_y2q_h0](../../workspace/public/src/mainline/s20plus_y2q_h0/),
`R` = [mainline/s22plus_root_handoff_h0](../../workspace/public/src/mainline/s22plus_root_handoff_h0/),
`U` = [mainline/s22plus_ufs_upstream_h0](../../workspace/public/src/mainline/s22plus_ufs_upstream_h0/),
`H` = [scripts/revalidation](../../workspace/public/src/scripts/revalidation/).
**Unchanged** applies to the named source primitive only. **Parameters** means keep
the algorithm with the listed substitutions. **New** requires different behavior or
a board-specific implementation. Classifications are inferred from the cited code.

| Component and source | Reuse | Exact difference or blocker |
|---|---|---|
| Ordered newc writer, `S/build_board.py:archive`. ELF dependency parsing, `H/s22plus_bv2_layout_v1.py:parse_elf` | Unchanged | Use on y2q inputs. The surrounding archive inventory, interpreter paths, VM exceptions and pins belong to FYG8. |
| Provisioning and artifact checks, `B/{provision.py,external.py,carrier.py,seal_bv2.py}` | Parameters | Preserve the inert build, external personalization and deterministic comparison. Replace the pinned board, expected member set, credential roles, kernel/module ABI, predecessor and packaging adapter. No FYG8 secret or delivery is an input to a y2q run. |
| Loader and BOOT, `B/package_l0.py`, `S/package_soak.py` | New | Use `Y/mainline-handoff/{entry.S,guard.c,compose.c,build.py,package_stage.py}` and `Y/build_uniloader_android.py:split_boot`. Android v2, 64 MiB, embedded stock DTB, Kona input and y2q output replace FYG8 v4, 96 MiB and g0q geometry. See size calculation below. |
| RAM PID 1, `S/build_board.py:render`, `S/board_live.inc`, `B/build_l0.py`, `B/build_l1.py` | Parameters | Keep process supervision, private mounts and bounded child lifetimes. Select y2q init, UDC, roles, services and deadlines. The OPP config lacks namespaces, POSIX timers, timerfd, futex, epoll, Unix98 PTYs and networking. Check required syscalls for the chosen binary set. |
| Absolute deadline pair, `M/s22plus_soak_h0/guard.h` | Unchanged | BOOTTIME arm, verify and switch logic has no board dependency. Requires timerfd. No long promotion for the first short boot. |
| Return guardian, `S/board_guard.inc:return_owner`, `S/ram_guard.h`, `M/s22plus_wdt_h0/handset/board.inc` | New | Retain pidfd, local socket credentials, independent timer and failure handling. The FYG8 child can request reboot. The y2q PON writer admits only PID 1. Keep the return timer and sole PON action in RAM PID 1 and fork the service worker. Revisit before exec of Debian init. |
| Early ACM, `B/acm/{board.py,boot.inc,console.config}`, `B/acm_early/{build_early.py,early.inc}` | Parameters | Keep fixed kmsg notes and one bind. Same `a600000.usb`, different gadget identity, port and readiness. FYG8 links NCM first, ACM interface 02. Use ACM first for y2q interface 00. Keep the initial binary control tty free of printk. Use a separate diagnostic-only console profile later. USB routing remains with the other job. |
| USB service admission, `B/route.inc:pre_route`, `H/s22plus_early_station_v1.py` | New | FYG8 deliberately keeps usb0 down until WLAN `BV2ROUTE/BV2ALLOW`, then verifies the signed route and USB TLS peer. y2q needs a USB-only authenticated bootstrap before service. No WLAN success flag or fabricated FYG8 receipt. |
| Signed observation, `platform/controllers/fyg8_attended/early/relay.inc`, `M/s22plus_native_data_backup_h0/receive_tls.py`, `H/s22plus_early_station_v1.py:hello_info,stage` | Parameters | Keep mutual TLS, ECDSA/SHA-256, fresh challenge and chained ordering. Bind a distinct y2q domain, peer, build, boot, stage list and real fields. FYG8 signs an 832-byte route record and fixed station events. A nonce echo or printk alone cannot supply that proof. |
| NCM and SSH, `M/s22plus_wdt_h0/handset/board.inc:usb,network`, `R/resident/local_network_ram.inc` | Parameters | Enable NET, UNIX, INET and USB_CONFIGFS_NCM. Bind private y2q gadget and host addresses, interface, server pin and restricted client role. Reuse the y2q Dropbear payload described below. Require command output and exit status. |
| L1 firewall and time, `B/l1_filter.c`, `B/l1.nft`, `B/l1_time.c`, `B/l1.config` | Parameters | Enable nftables and conntrack if using L1. Its USB allowlist excludes SSH. Render only the bound USB peer and required ports with default drop before exposure. Omit LAN time until a peer exists. Keep wall clock out of deadlines. |
| CPU and idle, `R/smp_kernel.py`, `B/policies.inc`, `M/s22plus_wdt_h0/session/guarded-unused.patch` | Parameters | y2q already has SMP, eight DT CPU nodes, PSCI domains and `cpuidle.off=1` with no `maxcpus=1`. CPU_FREQ is off. Measure online mask twice, then enable SM8250 EPSS / `ARM_QCOM_CPUFREQ_HW` and verify actual policy groups and schedutil. Do not import g0q clock or idle changes. |
| Watchdog and lockups, `M/s22plus_wdt_h0/g0q_wdt_lifecycle.c`, `S/build_board.py`, `B/l1.config` | New | Replace Gunyah registration, device identity, status and keepalive checks with APSS-specific ones. Keep one descriptor owner, fresh progress before feeding and verified disarm on clean completion. Buddy, hung-task and panic settings need measured coverage and a known reset destination. |
| Thermal and power, `S/meter.{c,h}`, `B/battery.{inc,py}`, `R/resident/pc_service_power.c` | New | The 17 g0q CPU labels, ADC7 calibration, I²C path, charger identity and current scale do not fit. y2q THERMAL is off. Bind actual TSENS, battery and input sensors before sustained service. |
| OLED, `B/panel_gate.inc`, `R/resident/g0q_dsi0_panel_off.c` | New | r4 checks a specific DSI0 path, clocks, drain, packet sequence and restoration. Disabling y2q simple-framebuffer leaves panel state unknown. Establish the actual panel and darkness before a soak. |
| Charge stop, charge sibling `B/charge_stop.inc`, `B/charge_bus.inc`, `B/build_charge.py` | New | Reuse the state-machine test cases only. Resolve y2q gauge scaling, primary versus direct charging, controller revision, competing writers and reset behavior. See below. |
| Wi-Fi radio, `M/s22plus_wifi_h0/rc0-enumeration.dts`, `M/s22plus_wifi_completion_h0/completion-recheck.patch` | New | BCM4389C1, RC0 power, DMA mappings and completion protocol are g0q-specific. Port BCM4375 separately. |
| Station, `M/s22plus_wdt_h0/session/{station.sh,sustain-dhcp.sh}`, `platform/controllers/fyg8_attended/early/setup.sh` | Parameters | After managed mode works, rebind interface, module order, regulatory and calibration files, credentials, DHCP, peer and witness. Measure data traffic and renewal independently of USB. |
| HTTP, SSH banner and soak, `S/{build_board.py,board_live.inc,radio_wire.inc}`, `B/bv2_12h.py` | Parameters | Keep the bounded ring, elapsed-time schedule and path-specific failure handling. Bind new startup and service budgets and sample coverage. FYG8 observes every 30 s, probes WLAN every 60 s and pulls USB every 300 s. A USB-only boot cannot meet this schedule's two-path verdict. |
| UFS command predicates, `U/g0q_ufs_gate.h:g0q_gate_scsi_allowed,g0q_gate_devman_allowed` | Unchanged | Useful as read-phase policy fixtures. Their broader allowed commands exceed the current y2q local-GET experiment. No write predicate or LU range transfers. |
| UFS driver and ownership, `U/{gate_render.py,combine_render.py,phy_render.py,upstream_overlay.py,g0q_handover.c}` | New | Exact 7.2.11 hooks can be retained on that source. Replace SM8450 PHY, rails, resets, clocks, SMMU, host and LU bindings. DMA stop remains unresolved. |
| Debian root and service, `R/{root_admission.c,pid1_transition.c,root_table.py}`, `R/resident/m4_installed_service.inc` | Parameters | Keep held-root validation, exec as host PID 1 and key-only service checks. Supply a y2q root manifest, device identity, mounts, init dependencies and a working post-exec return owner. No installed y2q root established. |
| Persistent writes and rescue, `R/resident/{m4_ufs_gate.patch,m4_write_window.h}`, `B/signed_rescue_h0.py` | New | No y2q dedicated extent, tested data restore, signed slot map or resident recovery. FYG8 entry 41, LBA limits, roles, counters and RECOVERY exception cannot transfer. |
| Attended owner, `H/s22plus_v2_attended_registry.py`, `H/s22plus_mainline_m4_v1.py:bv2_collect` | New | Use the y2q owner family in `H/s20plus_g986n_{opp_handoff_replug,usb_download}_f1.py`. Bind new BOOT, original Magisk return, retained T2 baseline, exact connector generations and rooted first-return health. Existing runs are consumed. |
| Console collector, `B/acm/collect.py:identify,connect` | Parameters | Match the y2q product, build, CDC function and generation. `H/s20plus_g986n_cstage_acm.py` uses the interface-00 reader in `H/s20plus_g986n_p0_pid1_usb_observer.py`. Give the command tty one reader. Console capture remains optional. |
| Service collector, `S/{probe.py,classify.py,bv21.py,radio_wire.inc}`, `H/s22plus_soak12h_owner_v1.py` | Parameters | Keep authenticated challenges, per-boot HMAC, raw-before-decode, monotonic cursor, 32-row tail and replay checks. Define a distinct USB-only result. BV21 assumes two paths, 336-byte rows, FYG8 power, policy and r4 evidence. Never fill missing fields with zeros. |

## Kernel and BOOT decision

**Measured.** Compared `analysis/s20plus-y2q-se0-opp-handoff-replug-20261204/candidate`
with `outputs/s22plus-performance-h0-20261214/src` and
`outputs/s22plus-bv2-early-fsa-board/sealed` under the main checkout's private
workspace. The ACM kernel output in the read-only `-acm` worktree matches the seal
(Image `ac4f605a…`). These trees include local changes. Their differences are
not a pristine upstream changelog.

* Both trees have SM8250 common, x1q and r8q files, no stock y2q target. Both compiled
  `Y/sm8250-samsung-y2q-h0.dts`. The 6.18 DTB matched the November baseline exactly.
  7.2.11 already reserves GPIOs 20–23 and 40–43 in `sm8250-samsung-common.dtsi`.
  6.18 needs `Y/build_tlmm_reserved_h0.py` for the first range. Preserve **both**.
  Both base DTBs retain disabled UFS, PCIe and the same USB2 peripheral path.
  The bare DTS lacks later board edits. Compare the final bound tree, including
  PHY tuning and supplier enables, before replacing a working candidate.
* The OPP output has `PM_OPP=y`, PSCI idle domains and `rdinit=/init cpuidle.off=1`.
  The retained 7.2.11 `drivers/cpuidle/cpuidle-psci-domain.c` skips OSI setup when
  unsupported. Its g0q forced command line would override y2q. Start a lean SM8250
  config from the resolved y2q config and `Y/y2q.fragment`, preserve that boot line,
  then requalify clocks, domains, SMP and modules. Never reuse g0q binaries.
* `U/gate_render.py` accepted 7.2.11 `ufshcd.c` (`a99c7260…`) and refused 6.18
  (`a8123912…`). Those core files differ by 1,096 added and 662 removed lines.
  Moving before UFS avoids a second port of the command checks. Neither tree
  supplies BCM4375. **Inferred** benefit of staying on 6.18 for the first two trials
  is isolation of the return and service changes on the only physically observed
  y2q base. A 7.2.11 regression leaves the 6.18 comparison available.

**Measured sizes, inferred fit.** `Y/mainline-handoff/entry.S` compares the firmware
ramdisk to an embedded copy. The layout puts the Image after a 4 KiB-aligned
`0x210000 + board DTB + initrd`. BOOT adds a page, the page-rounded handoff,
another page-rounded initrd and the rounded stock DTB. Using the actual 150,215-byte
y2q board and 1,580,275-byte stock DTB gives these byte counts before AVB.

| Inputs | Image | Compressed initrd | BOOT subtotal | Space left of 67,108,864 |
|---|---:|---:|---:|---:|
| OPP, reproduced 7,065,608-byte handoff | 4,448,264 | 300,637 | 8,957,952 | 58,150,912 |
| Historical y2q host composite + SSH sizing only | 6,551,560 | 2,868,240 | 16,191,488 | 50,917,376 |
| FYG8 early ACM sizes in y2q layout | 44,308,992 | 16,784,114 | 81,780,736 | −14,671,872 |

`Y/usb-control/build.py:prepare` also caps the new archive at its predecessor's
length. A server needs fresh placement and expected extent, Image header runtime
size, all 64 load slots, six DT inputs, reservation and AVB fit checks. Keep the
duplicate check. Trim the payload first. [Existing host evidence](S20PLUS_G986N_MAINLINE_HOST_RESEARCH_2026-11-27.md)
and private `analysis/s20plus-y2q-host-research-20261127/{ssh.py,guest-ssh.inc,src/ssh.c,debian/}`
supply the package closure, fixed command and wrong-key controls. Exclude dummy HCD,
the in-guest client, test accounts and generated test keys. Use a real external
pinned peer. The projected subtotal does not qualify an image.

## Button-free Download

**Best candidate, inferred.** Use the existing y2q one-shot PM8150 Gen2 reason
followed by orderly restart. A responsive command, an automatic deadline and recovery
from a wedged kernel are three distinct outcomes.

1. **Measured source.** IYC2 `drivers/power/reset/msm-poweroff.c` calls
   `drivers/samsung/debug/sec_debug.c:sec_debug_update_restart_reason`.
   `download` selects `PON_RESTART_REASON_DOWNLOAD = 0x15`
   (`include/linux/samsung/debug/sec_debug.h`), with no Samsung IMEM override in
   that table entry. It delegates to a registered NVMEM writer or
   `drivers/input/misc/qpnp-power-on.c:qpnp_pon_set_restart_reason`. All six
   stock DT inputs mark PM8150 primary PON for system reset and hard-reset reason
   storage. This supports the latter route. Actual firmware acceptance after a
   mainline restart is unknown.
2. **Measured implementation.** `Y/usb-control/{board.patch,pon-download.inc,return-acm.h,wire.py}`
   binds the build, nonce and boot challenge, then PID 1 checks the unique primary at
   `/soc@0/spmi@c440000/pmic@0/pon@800`, revision 1, subtype 4. It refuses a stale
   Download reason, preserves bit 0 at `PON_SOFT_RB_SPARE` (base + `0x8f`) and
   requires full readback of `(old & 1) | 0x2a` before `RESTART2("download")`.
   Keep a single writer. `drivers/power/reset/reboot-mode.c` has no matching
   `mode-download` on the retained y2q PON node. PSCI `psci_sys_reset` itself
   does not encode Samsung's destination. FYG8 uses an NVMEM cell at a different
   PMIC path. Qualcomm dump/EDL modes are unrelated and excluded.
3. **Measured gap.** December 3 AP `8d2b4572…` has `POWER_RESET_QCOM_PON=y`
   and `y2q_download_store` in vmlinux. The untouched-cable trial sent no return
   command. `Y/se0-opp-handoff/build.py:recipe` disables the driver explicitly.
   AP `7437ccf1…` lacks that symbol. The old Download owner specifies no
   replug, while the OPP owner has no commanded return. A successor combining
   the two needs its own y2q binding. The command
   implementation parks on timeout. A later, separately bounded short PID 1 timer
   must make a single terminal decision shared with the command path. Never retry
   after uncertain reason write or restart. Keep physical recovery available.
4. **Watchdog.** `sm8250.dtsi` describes APSS at `0x17c10000` with
   `qcom,kpss-wdt` fallback. `drivers/watchdog/qcom-wdt.c` controls bark and bite,
   with no PON reason selection. WATCHDOG is off on the OPP build. Its DT sleep clock
   is 32,764 Hz, giving `floor(0xfffff / 32764) = 32` seconds maximum in this
   driver and 30 s default. With `CONFIG_WATCHDOG` and `CONFIG_QCOM_WDT`,
   verify the actual rate, ownership, IRQ, timeout,
   disarm and reset behavior. Probe can reprogram a running timer. A bite alone
   cannot promise Download. Do not pre-latch a reason throughout service.
   A possible later route is reset → fresh RAM PID 1 → spent-permit refusal →
   one orderly Download. It depends on re-entry and PON working. [FYG8 W3](S22PLUS_W3_USB_2026-12-13.md)
   observed hands-off re-entry and return without isolating the reset source.
   **Unknown on y2q** are bite destination, early-hang coverage and DMA safety.
   The [physical key sample](S20PLUS_G986N_UFS_FIRMWARE_AND_HANDOFF_2026-12-01.md)
   established combined-key DVDD hard-reset configuration before the key action.
   It supplies no post-reset cause or automatic recovery proof.

## BCM4375B1 Wi-Fi

**Inferred verdict — feasible for a station, with a real board port.** No stock
brcmfmac match in either retained tree. The best evidence is a reported working
port with the same firmware build ID. The highest uncertainties are power and
PCIe DMA, the selected calibration and actual data RX. Keep this off the USB SSH
critical path.

**Measured inputs.** The IYC2 `y2q_kor_singlex_defconfig` selects BCM4375 and
BCMDHD_PCIE. `drivers/net/wireless/broadcom/Makefile` selects `bcmdhd_101_16/`
(DHD below). The mainline files below are under `broadcom/brcm80211/`.

| Question | Evidence and consequence |
|---|---|
| Chip versus PCI ID | DHD `include/bcmdevs.h` defines ChipCommon `0x4375`, dual-band `14e4:4475`, 2.4-only `4476` and 5-only `4477`. Expect dual-band and chip revision 5 (B1), pending actual enumeration. Match only the measured function and revision. Decimal 43752 with `449d` is a different chip. See the [Linux ID table](https://codebrowser.dev/linux/linux/drivers/net/wireless/broadcom/brcm80211/include/brcm_hw_ids.h.html). |
| Board | DHD `dhd_custom_msm.c` chooses RC0 on Kona and waits 200 ms for WLAN enable. All six stock inputs give enable 90, host wake 150, RC0 PERST 79, target speed 1. y2q mainline disables RC0 `1c00000` and Gen3×1 PHY `1c06000`. Resolve actual rails, clocks, pin states, PERST, MSI and stream mappings. The controller's PHY capability does not establish link speed. |
| Firmware | Re-read private IYC2 vendor `/firmware/bcmdhd_sta.bin_b1`, 1,297,036 bytes, SHA-256 `1676f46ce56b…`, `4375b1-roml/config_pcie_release`, 18.41.117 B1 Network/rsdb, FWID `01-1b4772fd`. Use raw PCIe STA firmware as `brcm/brcmfmac4375-pcie.bin`. Exclude manufacturing, monitor and Bluetooth HCD files. DHD `dhd_pcie.c` and `include/sbchipc.h` select CR4 RAM base `0x170000`. Verify bank size and BAR coverage at probe. |
| CLM and NVRAM | `bcmdhd_clm.blob` is a 28,436-byte binary BLOB (`2ba5cce619d3…`) for `.clm_blob`. Verify CLM acceptance and regulatory channels. Of 12 NVRAM files, four B1 text candidates have LF-separated assignments and boardrev, `nvram.txt_1rh_es{41,42,43}_b1` and `nvram.txt_CS01_semco_b1`. DHD `dhd_custom_cis.c:bcm4375_naming_table` and `dhd_pcie.c` select by module. Use only the stock-selected one as `.txt`. No generic calibration guess. |
| Packing | DHD `bcmutils.c:process_nvram_vars` and `brcmfmac/firmware.c:brcmf_fw_nvram_strip` produce NUL-separated entries. The length token is a little-endian word count with complemented upper half. DHD pads before the final terminator. Linux normally rounds after it. |
| Message buffers | DHD `dhd_pcie.h` selects shared API 7. `dhd_pcie.c:dhdpcie_readshared` gets the runtime revision from the low flags byte. Both brcmfmac trees accept 5–7. **Likely 7**, still unknown on this handset. Record flags, index width and location, ring counts, completion sync mode and host-ready behavior before assuming compatibility. |
| Security offload | `brcmfmac/feature.c` probes `sup_wpa`, `mfp` and capability strings. `cfg80211.c` can advertise PSK four-way offload. IYC2 support for firmware handshake, SAE, PMF and GTK rekey offload is unknown. Start with host `wpa_supplicant` WPA2-PSK/CCMP on a controlled network, observe EAPOL, key installation, bidirectional data and group rekey. Verify offloads separately. The g0q `g0q-fwsup-query.patch` has a 4389-specific NOTREADY rule. |

**Measured NVRAM comparison.** Ran the retained C parsers with host allocation
stubs, no platform MAC override and DHD's final padding and token modeled from
`dhd_pcie.c:dhdpcie_bus_write_vars` with equal usable and physical RAM. The
entry bytes matched for all four files. The complete frames differed as follows.

| B1 suffix | DHD model bytes | Standard 6.18 and 7.2.11 bytes | 7.2.11 Samsung framing |
|---|---:|---:|---|
| 1rh_es41 | 7,908 | 7,904 | Exact match |
| 1rh_es42 | 7,980 | 7,976 | Exact match |
| 1rh_es43 | 9,080 | 9,080 | Exact match |
| CS01_semco | 9,812 | 9,808 | Exact match |

Reuse the framing logic in `M/s22plus_wifi_h0/g0q-nvram-framing.patch` with a
distinct y2q selector. Check the final personalized bytes separately. Firmware
tolerance for the four-byte difference remains unknown.

**Reported public precedents.** The Exynos 990 [z3s firmware record](https://github.com/Bentlybro/z3s-mainline-linux/blob/main/firmware/README.md)
names the same version and FWID, chip 4375/5 and shared v7. Its
[driver notes](https://github.com/Bentlybro/z3s-mainline-linux/blob/main/kernel/drivers/wifi-brcmfmac/README.md)
report scan and association but no EAPOL M1 until host capabilities were advertised
at shared +84, then WPA and DHCP succeeded. This is a firmware match by tag, without
byte identity or y2q RF proof. [SM8150 beyond2q](https://github.com/firear/beyond2q-linux)
also reports BCM4375 brcmfmac on 6.18.60. Neither establishes SM8250 support.
Do not transplant Exynos S2MPU or forced INTx.

**Smallest inferred patch.** Roughly 30–80 driver lines if standard CR4 discovery
and rings work, plus roughly 60–150 lines of board DTS/config and power sequencing
if the existing Qualcomm host and PHY suffice. This excludes new DMA, wake or
firmware protocol work. Add the exact IDs in `include/brcm_hw_ids.h`, CR4 case in
`brcmfmac/chip.c` and a revision-limited PCI match, firmware/CLM entry and v6+
host capability handling in `brcmfmac/pcie.c`. Reuse the existing Samsung packing
option on the retained 7.2.11 base. Check DHD `include/bcmpcie.h` and
`dhd_msgbuf.c:dhd_set_host_cap`. The public v7 example is `0x00821407`.
The retained 7.2.11 tree already has `brcmf_pcie_set_host_cap`, called only for
4389. It omits the extended-trap bit and skips legacy ring-update allocation on
that branch. Check the actual layout and advertise only implemented features.
Do not widen every 4389 condition. An ID-only patch misses RAM and RX setup.

**First Wi-Fi experiment.** On stock, identify the already active PCI function,
module-selected STA/CLM/NVRAM names and available DHD startup revision and flags
from bounded existing records. No network secrets needed. Then test y2q RC0
enumeration with brcmfmac unbound, record link, IDs, BARs and SMMU association
over independent USB. Only after DMA containment and teardown are understood,
try firmware attach through shared pointer, ring setup, version, CLM and a managed
interface. If calibration cannot be selected or DMA cannot be bounded, leave
Wi-Fi off and retain USB service.

## Storage and power differences that affect the design

**UFS.** [Earlier y2q measurements](S20PLUS_G986N_UFS_FIRMWARE_AND_HANDOFF_2026-12-01.md)
give Samsung `0x01ce` KLUEG8UHDB-C2D1, cached HCI `0x300` and Android G1/G1,
2/2 lanes, rate A. A separate candidate observed inherited UTRLRSR=1. Seven local
GETs gave initial IS `0x400`, TX0 FSM 5 at both ends, PA_PWRMODE `0x11`, TX/RX
G3/G3 and 1/2 lanes. That proves neither a new link nor a media read. The
[ML066 g0q result](S22PLUS_MAINLINE_ML066_UFS_UPSTREAM_HANDOVER_PASS_2026-11-29.md)
was a late G4-B ×2 takeover with different silicon and media.

* Start from `Y/ufs-link/kernel.h`, host `1d84000`, QMP v4 `1d87000`, three
  host rails and eight clocks. Reconcile VCC/VCCQ/VCCQ2 loads, shared USB L5A,
  PLL L9A, reference supply L6, parents, interconnect, lane clocks and reset ownership. The earlier
  G4 table comparison matched 116 common offsets with four RX settings left
  after accounting for power-up. G3 had 22 differing common values. Do not
  apply g0q's three QSERDES v5 edits, skip-reset assumption or fixed late delay.
* Keep UFS disabled at boot. The installed-root precedent used a separately
  loaded gated composite. Preserve checks before SCSI issue and after device
  UPIU composition including error and passthrough paths. The g0q read policy
  includes W-LU start/stop, sync, NOP, query reads and setting fDeviceInit.
  Each needs its own y2q scope. Retain refusal counters, no arbitrary query
  writes, raw commands or RPMB, AHIT zero, W-LU runtime PM forbidden, no clock
  gating/scaling, WriteBooster, auto-BKOPS suspend, aggressive collapse,
  autosuspend, crypto/ICE or TX equalization. Validate legacy single-doorbell
  handling and actual capabilities before enabling a queue.
* **Hold DMA experiments.** `Y/ufs-link/{board-nop-owned.h,nop-owned.h}` and
  `H/s20plus_g986n_owned_nop_return_h0.py` retain mappings on uncertain stop.
  Stuck HCE, hold after list swap and permanent reply loss lack a proved route
  to safe memory reuse. Cached readback recovers some lost replies. A prior key
  reset, Download enumeration or watchdog bite cannot establish later DMA stop.
  Resolve this separately before any NOP or normal discovery.
* The read-only `-l2store` sibling's `B/l2/{gate.h,mount.inc}` is a disabled
  prototype. Reuse direction, extent, geometry and clean-release checks only.
  Identify y2q media independently before any filesystem design. Keep the first
  installed-root inspection `ro,noload` with no replay, no writes and no borrowed
  partition identity. No repartitioning, format or userdata plan is implied.

**Thermal and charge.** The y2q handoff DT pairs stock TSENS SROT/TM bases at
`c222000/c263000` and `c223000/c265000`. It names 12 CPU zones (four single,
four top and four bottom) and two cluster zones. Confirm sensor mappings, working
reads, trip behavior and battery thermistor conversion on the phone. Port the
freshness checks with measured inputs. Never equate TSENS with cell temperature.

All six stock inputs set `fuelgauge,fg_resistor=2`. IYC2
`drivers/battery_v2/max77705_fuelgauge.c:max77705_fg_read_current` therefore
implies signed **312.5 µA/count**, against **781.25** in `B/battery.inc`.
Copying that constant scales current by 2.5×. Verify sign, gain and offset
independently. Both retained `drivers/mfd/max77705.c` trees require PASS3
and update MAINCTRL1 during probe. Generic probe is unsuitable for a read-only
meter. Part presence alone gives no revision or calibrated reading.

The read-only `-charge` sibling's `S22PLUS_CHARGE_STOP_H0_2026-12-23.md` models
MAX77705 buck+charge → buck-only → resume (modes 5 → 4 → 5). IYC2
`drivers/battery_v2/max77705_charger.c:max77705_chg_set_mode_state` agrees
for simple wired input. All six stock DTs route main MAX77705 and direct
PCA9468 through `sec-direct-charger`. Check `pca9468_charger.c:pca9468_stop_charging`
and exclude direct, wireless and reverse paths before considering a change.
S2MPB02 presence does not identify the active charger. The [FYG8 L3 comparison](S22PLUS_L3_CHARGE_CAP_H0_2026-12-18.md)
covers a CV decrease only. Neither a mode readback nor lower CV proves net
charge stopped, battery isolation or persistence across reset. Keep y2q read-only.

## One tree and the next handset experiments

**Inferred implementation plan.** Keep the FYG8 entry points and exact assertions
unchanged. Start under `Y` with its own fixed board recipe and existing y2q
transport. Select a board at build time. Share the pure archive, timing, protocol
framing and parser routines where byte-compatible. Put SoC config, DT and loader
geometry, gadget ordering, peer identity, boot deadlines, CPU and sensor lists,
firmware selection and units in the board recipe. Keep reset, power, watchdog,
DMA ownership and health decisions in explicit board code. Use one 7.2.11
source input with separate output trees, module ABIs and patch lists once y2q
passes the short comparison.

Do not turn FYG8 exact matches into alternatives or add a generic target switch
to its runner. Produce and consume the y2q evidence layout together. Reject
crossed DT, build, peer, boot, role, ordinal and stale samples in fixtures, and
replay unchanged FYG8 fixtures against the original decoder. Keep private keys,
endpoint identities, rollback bytes, journals, recovery and approvals separate.
The existing source-pinned renderers make a shared live refactor premature.

**Proposed order, no dispatch.** Each handset trial needs its own applicable
y2q scope, attended recovery and fresh binding. For candidate boots retain the
physical fallback and close with the exact original Magisk BOOT and fresh rooted
Android health. Separate scientific success from successful recovery.

1. **Commanded return, 6.18 RAM only.** Use the established ACM path with
   replug if needed under a matching future profile. After the fresh challenge,
   distinguish command sent, reason accepted if observable, and new same-connector
   SuperSpeed Samsung Download before any button action. Record physical fallback
   separately. No UFS or watchdog. Do not wait on the parallel USB routing study.
2. **First useful server, 6.18.** One ACM-first composite, external NCM peer,
   pinned host key, restricted key-only health command, verified output and exit,
   controlled return. Exercise denied identities offline. Repeat on a fresh boot
   to establish reproducibility. Preserve an independent return deadline.
3. **7.2.11 parity.** Repeat only that small service and return with the lean
   y2q build. Collect actual RAM, online CPUs, policy groups and available TSENS.
   Keep the 6.18 reference if any step regresses. Validate gauge and panel
   separately before extending runtime.
4. **Automatic return.** Demonstrate the short PID 1 deadline without a host
   command, then clean APSS arm/feed/disarm in RAM. Only a separately covered
   expiry trial could show reset, refusal of a spent run, Download and healthy
   recovery without touching buttons. No deliberate fault is proposed for the
   initial service boots.
5. **Wi-Fi.** Use the stock selection, enumeration, attach and protected data
   experiments above in that order. Stock evidence may be collected earlier if
   available. Retain independent USB access.
6. **Storage.** If needed, separate a PMIC-only before/after key-cause
   observation from storage. Keep NOP on hold until failure-specific DMA recovery
   is demonstrated. Progress from guarded LU identification and bounded reads to
   verified read-only Debian PID 1 and SSH only with an identified root.
7. **Later decisions.** Dedicated storage and tested restore precede writes.
   Consider charge-stop comparison only after independent power and thermal
   measurements. Defer resident boot and rescue until recovery is demonstrated.

**Checks here.** 18 focused host tests passed (5 y2q local GET/cached status,
10 UFS policy and rendering, 3 BV21 battery decoder). The 12 NVRAM comparisons
above cover four vendor files with three parser settings. Two DT builds each emitted
30 duplicate-unit-address and two unnecessary-address-size warnings. With a
worktree-local copy of the OPP C composer and libfdt, six historical stock inputs
per base composed successfully, 12 wrong initrd lengths and one g0q DTB were
rejected, and the retained OPP case matched all 152,877 output bytes. These are
host composition results only. No kernel Image build, VM, handset action or new
carrier qualification. **Operator choice** is whether to prioritize the proposed
attended command-return and USB SSH pair with the known replug fallback. Storage
allocation and charge intervention are independent later decisions.
