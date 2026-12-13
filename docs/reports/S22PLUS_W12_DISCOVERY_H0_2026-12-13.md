# S22+ FYG8 watchdog guest discovery, December 13

**H0 only.** The W12 observation measured SMCCC 1.0, NONE and PSCI method smc. The transferred kernel's automatic device discovery makes zero UID requests with those inputs. A separate emulated comparison found an additional service UID mismatch. The working offline hypothesis is a board-specific read-only discovery procedure, preserving the exact vendor identity and disabled-state checks. No phone action, new BOOT, operator grant, watchdog registration or watchdog control occurred here.

## Evidence and scope

- The [closed conduit observation](../../workspace/private/outputs/s22plus-wdt-conduit-attended-h0-20261213-1/task-1/closed.json) and [r5 closure](../../workspace/private/outputs/s22plus-wdt-status-lan-attended-h0-20261213-1/task-1/closed.json) bind the same kernel and device tree. The shipped Image SHA-256 is `6f6cc159aed5765ab1c267a9e084568d3382539ecd180467bc1c83ecfcabfacc`. The prior [W12 report](S22PLUS_W12_R2_PREFLIGHT_2026-12-12.md#attended-w12-conduit-result) separates the observed values from firmware discovery replay.
- A search of 37 retained S22+ binary last-kmsg files under the retention directories found 14 segments beginning with a Linux version banner and identifying G0Q. These are segments, not independent trials. The previous text-log search missed this binary format. The [P437 evidence](../../workspace/private/outputs/s22plus-wdt-guest-discovery-h0-20261213/stock.json) checks one bounded boot segment against the original capture and the selected module's successful return branch.
- P437 used a 5.10.226 FYG8-based diagnostic kernel. Its image differs from both stock Android and W12. The watchdog module from its retained early archive matches the FYG8 vendor ramdisk and Recovery byte for byte. That boot reported PSCI 1.1, SMC Calling Convention 1.0, the gh-watchdog initialization and a successful STATUS result with enabled 1, elapsed 12000 ms and bit 31 set. The success string is reachable only on return zero. This supports historical access to the status service, without establishing W12 access, guest UID or the state inherited at boot. A virtual STATUS result alone cannot qualify a reset or recovery.
- The FYG8 stock module matches a device-tree watchdog and its STATUS path issues an SMC instruction. The mainline driver also uses a fixed [SMC status call](https://github.com/torvalds/linux/blob/master/drivers/watchdog/gunyah_wdt.c). Its [Qualcomm platform registration](https://github.com/torvalds/linux/blob/master/drivers/firmware/qcom/qcom_scm.c) first requires a different discovery helper. The packaged DTB has no compatible string for the stock virtual watchdog, KPSS watchdog or SBSA watchdog. This does not exclude runtime device-tree edits. The matching prior P437 device-tree evidence concerns another boot.

## Two independent checks

The [Image replay](../../workspace/private/outputs/s22plus-wdt-guest-discovery-h0-20261213/discovery.py) resolved the actual relative kernel exports, the Qualcomm call and its UID constant. It exercised the compiled version and UUID comparison instructions with modeled registers. [Linux SMCCC code](https://codebrowser.dev/linux/linux/drivers/firmware/smccc/smccc.c.html#70) and the [invocation macro](https://codebrowser.dev/linux/linux/include/linux/arm-smccc.h.html#696) corroborate the two decisions. The [November assessment](S22PLUS_MAINLINE_GUNYAH_WATCHDOG_ABI_H0_2026-11-05.md) identified the UID mismatch. The additional version check invalidates the earlier conclusion that the UID alone blocked registration.

| Kernel inputs | Expected UID | UID requests | Match |
| --- | --- | ---: | --- |
| 1.0 and NONE, measured | Compiled Qualcomm UID | 0 | No |
| 1.0 and NONE, measured | FYG8 comparison buffer | 0 | No |
| 1.1 or 1.2 and SMC, synthetic | Compiled Qualcomm UID | 1 per case | No |
| 1.1 or 1.2 and SMC, synthetic | FYG8 comparison buffer | 1 per case | Yes |

The expected Qualcomm UID is `c1d58fcd-a453-5fdb-9265-ce36673d5f14`. The emulated firmware returns `bd54bd19-1b57-370b-9b60-6f94e69d5354` after conversion, equal to the UID pinned in the r5 registrar. Positive controls supply a comparison buffer only in the emulator. The real handset's UID was never read. No released code or guest version field was modified.

## What the alternate transport establishes

The kernel exports the [ARM64 SMCCC argument and result wrapper](https://codebrowser.dev/linux/linux/arch/arm64/kernel/smccc-call.S.html#31) used in its [PSCI SMC transport](https://codebrowser.dev/linux/linux/drivers/firmware/psci/psci.c.html#124). In a separate simulation, only the identity and STATUS reads were permitted. The CPU emulator intercepted each call, executed the FYG8 guest dispatcher on synthetic vCPU state, and passed the results back through the actual kernel's four return-word stores. This tests the transport and service behavior conditional on a valid guest context. It cannot establish that the handset will accept the same request. The initial zeroed VM metadata triggered an invalid-VM failure. Valid VM and power metadata, object backing, timer state and trace callbacks were supplied by the model. Each returned tuple was checked, and the modeled object bytes remained unchanged across each read.

Each of two firmware construction paths was exercised with a shared object, no object and one omitted attachment. The [48 serialized vCPU snapshots](../../workspace/private/outputs/s22plus-wdt-guest-discovery-h0-20261213/matrix.json) gave the same UID everywhere. Status success was 8/8, 0/8 and 7/8 respectively for each path. A missing object returned 36 only in the affected contexts. The stock status call, mainline driver status prefix and kernel wrapper agreed on each modeled reply. These are three clients of the same modeled service. No physical parallelism or 48 separate devices are implied.

The [independent QEMU controls](../../workspace/private/outputs/s22plus-wdt-guest-discovery-h0-20261213/qemu.json) ran the same kernel in TCG with a virtual-board-only fixture, no NIC, disk, USB or device passthrough. Generic matching failed on both machines. The SMC virtual board returned unsupported for the UID query. The HVC board issued no SMC. Neither tried a watchdog service. The [record controls](../../workspace/private/outputs/s22plus-wdt-guest-discovery-h0-20261213/controls.json) rejected all 88 injected identity, flag, status, disagreement and coverage mutations. This is an offline comparator with no device authority. A clean sample is insufficient to authorize an arm.

## Reproducibility

Two scratch builds of the virtual-board-only init and module matched byte for byte. A further replay in a new directory reproduced all four JSON files. The selected evidence covers original artifacts, binary call sites, read-only receipt handling, return semantics and negative observations. No live transport, display, host permission, device-session or return machinery changed. The historical P437 record concerns the diagnostic carrier and cannot stand in for a W12 service receipt.

## Next decision

Do not retry the same r5 build, alter the global SMCCC version or relax the identity check. The next useful comparison would isolate guest identity verification and, only for an exact supported binding, disabled status observations across the participating CPUs. Unavailable, inconsistent, enabled or unknown values end the comparison without registration. Keep the existing permit owner, recovery and final health obligations. Such a comparison needs a separately implemented, reviewed and approved scope. No new runtime or readiness is enrolled here. W12, W3 and unattended use remain unqualified.
