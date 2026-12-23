# S22+ USB2 Ethernet build and power observation

23 December 2026 · SM-S906N / g0q / S906NKSS7FYG8 · Linux 7.2.11 · offline H0

[Stage 2 design and power limits](S22PLUS_USB_HOST_ETHERNET_PD_H0_2026-12-23.md)
· [Isolated sources](../../workspace/public/src/mainline/s22plus_usbeth_h0/)

**Host switching stays disabled.** The kernel defaults to peripheral. The
separate observer can describe a possible data-host state but has no setter
or live source of independent power evidence. No handset or PC USB access,
new BOOT package, sealing, registration or device qualification.

## Measured on retained files

[build.sh](../../workspace/public/src/mainline/s22plus_usbeth_h0/build.sh)
adapts the ACM build for a fresh private directory, four make jobs and the
retained cross compiler. Run it from this worktree with the sibling read-only
checkout available. It copies the performance kernel sources and takes the
config from the early FSA board's embedded IKCONFIG. It edits a private copy
of that board's DTB. Outputs are under
`workspace/private/outputs/s22plus-usbeth-h0/`. SHA-256 prefixes follow.

| Artifact | Original | Stage 2 |
|---|---|---|
| ARM64 `kernel/arch/arm64/boot/Image` | `ac4f605ad97d` | `fb516ebe372a` |
| Kernel configuration | `97274b74568f` | `813373b90c4d` |
| `usb2.dtb` | `2c9f4152421d` | `2a225492a4a4` |

* `file` identified the 44,444,160-byte ARM64 Image and 141,773-byte DTB.
  The extractor's `tail` reported a broken pipe after the compressed stream.
  Independent zlib extraction through the IKCFG end marker matched all
  259,170 config bytes for each kernel. The release stays
  `7.2.11-g0q-ram-h0`. Use the hashes to distinguish these builds.
* [usb.config](../../workspace/public/src/mainline/s22plus_usbeth_h0/usb.config)
  changes eight symbols after olddefconfig. DWC3 gadget-only is off and
  dual role is built in. RTL8152, USBNET and NET_CDC_NCM move from modules
  to built-ins along with MII, NET_CDCETHER and RTL8153_ECM. xHCI platform,
  Qualcomm DWC3, USB role switching, the HS PHY and configfs ACM/NCM stay
  built in. TYPEC and MFD_MAX77705 stay off. The built-in index and linked
  symbols include `rtl8152_probe`, `cdc_ncm_bind`, usbnet, platform xHCI,
  Qualcomm DWC3 and DWC3 host, gadget and dual-role initialization.
* The full property and reservation comparison found exactly two changes at
  `/soc@0/usb@a600000`. `dr_mode` becomes `otg` and `role-switch-default-mode`
  is explicitly `peripheral`. The role switch, high-speed ceiling, UTMI clock
  substitution and sole enabled USB2 PHY at `88e3000` remain. The SS PHY stays
  disabled. Against the retained FYG8 FDT, the unchanged
  [current audit](../../workspace/public/src/mainline/s22plus_canary_h0/prepare.py)
  passed the original and rejected the variant at its role check.
* The copied source differs only in DWC3 core.c and drd.c.
  [The patch](../../workspace/public/src/mainline/s22plus_usbeth_h0/peripheral-only.patch)
  prevents fixed-host and autonomous OTG fallback, hides userspace switch
  control and rejects HOST before the Qualcomm notification. NONE and DEVICE
  map to peripheral. The work queue accepts only device mode, including from
  debugfs. A successful debugfs write count cannot establish a transition.
  ARM64 disassembly confirms both checks in the generic DWC3 path used
  by `qcom,snps-dwc3`. Other platforms have similarly named callbacks.
* Seven matching compressed firmware files on the lab PC passed `zstd -t`
  under `/lib/firmware/rtl_nic/` for RTL8153A revisions 2–4, B2, C1 and
  RTL8156A2/B2. No adapter firmware was staged or embedded.

## Observer and decision

[role.c](../../workspace/public/src/mainline/s22plus_usbeth_h0/role.c)
returns raw status and a decoded [C interface](../../workspace/public/src/mainline/s22plus_usbeth_h0/role.h).
It is unlinked from PID 1 and the kernel. The caller would have to supply
the identified `994000.i2c` descriptor. It verifies PMIC ID and revision,
then samples the following nine bytes twice. Each transaction selects one
register and reads one byte. There are no payload writes, interrupt reads,
mailbox commands, mux operations or role swaps.

| 7-bit address | Registers (hex) | Interpretation from retained FYG8 sources |
|---|---|---|
| 25 | BC_STATUS 08, CC_STATUS0/1 0a/0b | VBUS detect, CC state and pin, VCONN, water, safe-zero and fault flags |
| 25 | PD_STATUS0/1 0c/0d | PD message, DFP bit 7 and PS_RDY bit 4 of PD_STATUS1 |
| 69 | INT_OK b2, DETAILS_00 b3, CNFG_12 c3 | CHGIN_OK bit 6, WCIN_OK bit 5, wired detail bits 6–5, wireless detail bits 4–3, CHGINSEL bit 5 |
| 69 | CNFG_00 b7 | Mode nibble, including boost + OTG in A/E/F and reserved B |

Sources follow the design report's vendor tree, especially
`include/linux/usb/typec/maxim/max77705.h`,
`include/linux/mfd/max77705-private.h` and
`drivers/battery/charger/max77705_charger/max77705_charger.{h,c}`.
The charger getter treats wired detail 3 as valid. The mode describes
configuration. Neither it nor VBUS detect measures power direction.

**Inferred, conservative model.** HOST requires two matching complete
samples at most 50 ms old from the first read on CLOCK_BOOTTIME, a sink on
CC1 or CC2, no VCONN or CC_STATUS1 flags, VBUS, selected and valid wired
input, clear wireless input fields and buck mode 4 or 5. It also requires
the sink PS_RDY message and DFP + PS_RDY with FCT_OPEN and no extra
PD_STATUS1 bits.
These are narrow H0 assumptions. A last-message register can change after
a legitimate data swap. The age bound has no physical safety validation.

The pure decision additionally requires independent evidence of inward PD
power, boost off and source inhibition covering the sample through decision
time on that port and boot. Only tests provide it. Missing, stale, changed
or contradictory inputs give PERIPHERAL on that call, including after an
earlier HOST. Polling cannot rule out transients or prevent backfeed.

## Read-only tools and offline checks

* [adapter.sh](../../workspace/public/src/mainline/s22plus_usbeth_h0/adapter.sh)
  lists non-root USB devices. Compare PC listings before and after attachment
  to distinguish a hub from its NIC. Read VID:PID, bcdDevice, USB speed,
  interface class/subclass/protocol and driver. Only an interface's own
  `net/` entries lead to carrier, link speed and duplex. No interface names,
  device strings, addresses or paths are printed.
* [stock.py](../../workspace/public/src/mainline/s22plus_usbeth_h0/stock.py)
  takes `--model SM-S906N` for an already powered, unchanged setup with
  existing access. It selects one exact model from the long inventory,
  tolerating the model separator used by Android. Duplicate matches or
  incomplete inventory stop before the shell. It uses the selected transport
  ID privately. The same USB fields are joined by Type-C roles and power
  mode, partner visibility, USB role, otg/max77705-otg online, usb/ac online
  for input supply, and battery status/current_now twice one second apart.
  Missing fields are skipped or shown as `?`. This is a sequential snapshot.
  No logs, property changes, root requests or active probes.
* [Tool tests](../../workspace/public/src/mainline/s22plus_usbeth_h0/test_tools.py)
  replayed seven fixture cases. Inputs include redacted P319 inventory and
  Type-C fields, the retained NCM station and descriptor fixture. The
  1000 Mb/s link is a format control. No Nexi capture exists. No adb process
  ran. Both Python files passed py_compile and both shell scripts parsed.
* [Observer tests](../../workspace/public/src/mainline/s22plus_usbeth_h0/test_role.c)
  passed **2,411 decisions per architecture** on x86-64 and ARM64 user-mode
  QEMU. They cover all 256 values of each status byte individually, transfer
  shape and failures at all 20 reads, identity, torn and stale readings,
  UFP, source, detach, unpowered attachment and loss of PD after HOST.
  Compile with `role.c` and `-Wl,--wrap=ioctl,--wrap=clock_gettime` to
  substitute the bus and clock. A private adaptation of
  [qualify_phy.py](../../workspace/public/src/mainline/s22plus_canary_h0/qualify_phy.py)
  also passed **15 cases per architecture** using the three patched DWC3
  function bodies with mocked kernel services. Both ARM64 runs used the
  shared VM lock.

For the [past-failure checklist](../operations/S22PLUS_FYG8_PAST_FAILURE_CHECKLIST.md),
ARTIFACT and AUDIT cover the linked kernel, config and DT comparison.
ABI, IO, WIRE, SEMANTIC, HOST and ROUTE have fixture coverage only. Physical
I²C, Android permissions and controller behavior remain unknown. No
persistence, display or return path changed.

## Unknowns and operator decision

The shop's Realtek description and two USB-C ports do not settle the chip,
revision, driver, PD port assignment, USB2 fallback or swap sequence. A
1000 Mb/s Ethernet link can coexist with a 480 Mb/s raw USB ceiling.
Physical gadget operation on this DRD build, xHCI, NIC binding, traffic,
PD continuity and return with the port occupied are untested.

Keep the variant offline. Decide whether to pursue a powered sink-first
adapter after PC identification and a separately authorized stock observation.
Reject any sequence requiring the phone to source first. Before considering
a mainline host trial, establish independent source inhibition and directional
measurement through boot, detach, PD loss and reset, plus a separate control
and recovery route. Existing gadget permissions do not cover this.
