# Galaxy S20+ SM-G986N · Linux 7.2.11 RC0 over SSH · 2026-12-23

**PASS_GO for the offline build. HOLD for device use.** The old QMP probe has a deterministic failure. A four-line guard fixes it in QEMU. The packaged RAM environment passed SSH, staged RC0, single-read and timed-return tests. Physical PHY AUX behavior, temperature limits under load and a local thermal stop remain unproved. This report grants no device authority.

Use **`return_seconds = 660`** for planning, as in [run 6](S20PLUS_G986N_USB_SSH_H0_2026-12-23.md). The guest requests Download at **552 s** with a configured service. The phone has not run this new package.

## Final image

Private directory **`workspace/private/analysis/s20plus-y2q-7-rc0-ssh-20261223/`**. Keep the AP, keys, link settings, logs and pair together. No phone, host USB, ADB, Odin, grant, runner, contract or recovery action was used for this build.

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| packaged/AP.tar.md5 | 11,325,481 | `e010cccc2ecb241493ea1562db9ec0c8153e6ad265358f5e6424d9a9d77da515` |
| packaged/boot.img | 67,108,864 | `9d38e3de1f951b15133c4f7c6f736008d8641f785dd155b2f06f398633d3a9fa` |
| packaged/pair.json | 1,658 | `02921f89222bb218b9ed933136364dc8d38cf9879cef04708b6a8927ca51ecb6` |
| Board Image | 6,486,024 | `426dbb32ab3e756e5dd6a6855a8684b4aee5f6ecd2101a6fa5520c468cdb1364` |

**Rollback verified.** Original Magisk AP `1b33d098ea34b0396330cedf2e40c508704f1ba035b1f81e80a8526a637f1be2`, decoded BOOT `d67d0af219d40d29f9e4d34da873e7aa33577d56fab68e2beccfe707418f7efc`. Same bytes as the prior ID and run-6 rollback, also paired with run 4. The experimental APs are never rollback.

## Why the old phone said qmp=-19

**Phone, operator report at 16:44.** The [previous ID build](S20PLUS_G986N_RC0_ID_BUILD_H0_2026-12-23.md) booted and enumerated without a replug in 39 s. PID 1 reported verified routing, `wl_bind=0 qmp=-19 end=-19`. The WLAN switch bound. No RC0 attempt or WLAN enable followed. Return was pending when reported. No independent closure evidence was collected here.

**Confirmed from the actual old binary.** I matched all 402 disassembled instructions of qmp_pcie_probe against the old board Image using its System.map and vmlinux. The old config has PHY_QCOM_QMP_PCIE and PCIE_QCOM built in, MFD_SYSCON off. The driver, match table and SM8250 x1 data are linked. All six composed DTs resolve the RC PHY phandle to an enabled, late-marked x1 PHY with no child and no qcom,4ln-config-sel. Its v4x1 offsets pointer is non-null.

1. In 7.2.11 phy-qcom-qmp-pcie.c lines 5374–5392, 5417 and 5498–5503, the childless path is qmp_pcie_probe → qmp_pcie_parse_dt → qmp_pcie_get_4ln_config. It asks for a four-lane selector even on this x1 board.
2. include/linux/mfd/syscon.h lines 56–63 compiles syscon_regmap_lookup_by_phandle_args into **−ENOTSUPP (−524)**. Only −ENOENT is accepted as optional. The Image takes the non-null-offset branch to the two −524 constants for logging and return. PHY registration cannot succeed on this path.
3. drivers/base/dd.c lines 737–753 and 1064–1067 invert probe errors to positive values and convert them into a nonmatch. device_attach returns 0 after exhaustion. [The old y2q_bind](../../workspace/public/src/mainline/s20plus_y2q_h0/wifi/mux-rc0/worker.inc) maps 0 to **−ENODEV (−19)**.
4. [The old VM patch](../../workspace/public/src/mainline/s20plus_y2q_h0/wifi/mux-rc0/model.patch) returned success at QMP probe entry and substituted the RC resource path. It could never see this failure.

**Measured control.** With the previous PID 1 and real probes the VM reproduced the exact short result plus the −524 syscon error. Changing only [the selector guard](../../workspace/public/src/mainline/s20plus_y2q_h0/wifi/rc0-ssh/selector.patch) on the same VM DT yielded `wl_bind=0 qmp=0 rc=0`. It then stopped at −16 because guest RAM occupied the PCI resource windows. Reserving their backing pages fixed that separate fixture defect.

**Inference.** This is a sufficient failure in the shipped board and the best explanation of the physical line. That old summary collapsed several failures. It cannot exclude a still earlier platform, supplier or device-link error on that particular boot. The guard skips only an absent property. A declared selector still fails closed. [Upstream commit 77a0e6ae](https://git.zx2c4.com/wireguard-linux/commit/drivers/phy?id=77a0e6ae5dec54fb6049e3ab88288bc40c81f9fd) describes the same stub issue in the separate multi-PHY driver. Checked against local Kconfig and syscon.h.

## Using the RAM service

[New source](../../workspace/public/src/mainline/s20plus_y2q_h0/wifi/rc0-ssh/) builds on the [run-6 service](../../workspace/public/src/mainline/s20plus_y2q_h0/usb-ssh/). ACM and NCM share one gadget. Key-only Dropbear serves the unprivileged lab account. No RC operation starts at boot or login. The one-command test from a fresh SSH session is **`rc0`**. It stops on any failed step.

| Command inside SSH | Effect |
|---|---|
| `rc0 status` | Read the current state and all completed steps. Repeatable. |
| `rc0 suppliers` | Bind the fixed switch initially low and register QMP. No RC attach, WLAN power-on or link. State becomes ready. |
| `rc0 link` | After ready, reserve and train RC0 once. If left alone, close without an ID read. |
| `rc0 id` | Only while linked. Use the remaining part of the original three seconds from link admission. For a stepped read use `rc0 link && rc0 id` after suppliers. |
| `dmesg` | Current full kernel ring available to lab. `cat /dev/kmsg` follows it. |
| `cat /run/kernel.log` | Latest non-consuming snapshot of up to 128 KiB, refreshed on state changes and at freeze. Root owns it. Lab can read it. |
| `/tmp` | Writable 32 MiB tmpfs, 4,096 inodes, sticky permissions, nosuid and nodev. |

The snapshot is RAM-only. Collect privately over SSH before return for retention beyond reboot. The old host connect.sh hardcodes run 6’s directory. It must select this build’s pair, keys and link.env together for a future run. No host helper was changed. The lean observer can capture the new line unchanged.

Only UID 1000 can issue the three exact requests. The kernel atomically consumes each legal transition once and logs it. No reverse transition, retraining, host command at boot, enumeration of PCI children, endpoint write, BAR probe, bus mastering, endpoint DMA or radio firmware. Repeated or out-of-order requests are refused. A lost command response calls for status only.

PERST stays asserted through WLAN stabilization, host setup, QMP, SID and the pre-release hold. The driver verifies active Gen1 ×1, checks it again before CFG0 and reads one word. Returning paths unwind CFG0, reset, PHY, clocks, WLAN, pins and PM. A negative cleanup field defeats a good ID. The optional wait for ID does not extend the power budget.

**Timing.** The run-6 return header is byte-identical. PID 1 arms before mounts. The service must start within 150 s. At 344 s the independent thread samples a latched slot 33 or the original USB slot. The request time is `354 + 6 × slot`. Commands close at 500 s. Each active budget starts at admission, including scheduling delays. Independent review found and confirmed fixes for late service startup and budget drift. A kernel stall or a wedged supplier probe holding up device_shutdown remains outside this protection.

**Observation.** SSH is available before the first ACM line. PID 1 freezes one summary at terminal completion, a five-second work cutoff or about 505 s if idle or waiting. It repeats through 540 s. No preliminary ACM banner consumes the observer. A supplier failure includes the first instrumented function or resource and its errno, plus attach, stage and terminal status. The mainline prefix and nonce binding are unchanged.

* Good requires one expected 14e4:4475 word, Gen1 ×1, successful release and `done` with `end=0`. Link-only success explicitly has `link_only=1` and no read.
* Negative or incomplete includes wrong, empty or all-ones ID, failed cleanup or a missing stage. Idle, ready or a frozen active phase cannot prove a read. A missing line can be normal while waiting for SSH. Silence alone gives no stage or recovery proof.

## Measured offline

* The VM now uses the real driver matches, platform bind, QMP probe and registration, PHY acquisition, RC resource setup, power sequence, link checks, ATU and ID access. Simulated providers implement clocks, resets, GPIO and power domain. Fixed supplies, empty pin states, relocated low MMIO and seeded RAM registers cannot validate physical rails, pinmux, side effects or training.
* All **23 accelerated VM cases** wrote the PON reason once and restarted at the expected guest deadline. A blocked link worker still returned at 552 s. A connection delayed past the slot sample gave no SSH or trigger and returned at 474 s. A stalled command exhausted its budget before RC attachment.
* Missing reset and PIPE names reported qmp_pcie_reset_init and devm_clk_bulk_get at −2. A declared selector reported qmp_pcie_get_4ln_config at −524. A wrong RC PHY name reported pciephy at −19. All read zero words. Wrong ID, zero and all ones each read once. Link-only, absent link, Gen2 and wide link never read.
* A separate real-time VM passed seven pinned OpenSSH sessions via local virtio sockets and virtual NCM. Lab wrote and reread scratch data. It triggered the stages, saw one matching ID and could not repeat or reorder them. Both the 13,973-byte snapshot and 13,286-byte dmesg included the result. This login VM stopped after the checks. The accelerated cases measured restart.
* The observer function with simulated I/O accepted all 19 first captures including the SSH test. Fragment and descriptor mismatch controls failed. Success was 390 bytes including newline. Maximum observed was 408 of 512.
* **64 slots × six DTs** passed through kernel FDT verification and unflattening. Ten additional positives and 23 rejects passed. Composed boards differed from the physical ID build only in moved initrd bounds.
* One regular boot.img.lz4, valid trailer, 64 MiB BOOT v2, stock outer DT and both copies of the 3,450,818-byte archive passed. The 41 entries exclude client private keys and VM extras. Handoff 12,216,328 bytes. Runtime 6,946,816. Both resolved configs and runtime extents have variant-only pins.
* Private evidence includes final-audit.json, logs/proof.log, logs/audit.log, old-full and guard-full consoles, vm-login/ssh.json, placement archive, images, maps and configs. Source base `cb79568a1b` with this uncommitted variant.

## The two remaining limits

**PHY AUX.** Kept the prior DT and voltage and frequency requests. The [prior rail comparison](S20PLUS_G986N_RC0_ID_BUILD_H0_2026-12-23.md) stands. All six IYC2 RC lists omit the separate PHY AUX gate. Vendor pci-msm.c lines 962–974, 4146–4168 treat it as optional. Stock controller AUX requests 19.2 MHz. L5A and L9A remain 880 and 1,200 mV.

Local gcc-sm8250.c lines 259–275, 1615–1632 and 1889–1906 show two distinct gates sharing the same 9.6/19.2 MHz parent. [Kona GCC dab845b7](https://android.googlesource.com/kernel/msm/%2B/dab845b79d4dea1850d21a1f9710313fa44638e7/drivers/clk/qcom/gcc-kona.c) matches the PHY gate’s enable and halt registers, bit, parent and flags. [Upstream 7711f441](https://linux.googlesource.com/linux/kernel/git/torvalds/linux/%2B/7711f4417f1870e4bfbee1a7d501f789255bc7aa/arch/arm64/boot/dts/qcom/sm8250.dtsi) agrees with the local PHY clock list. These indexed sources confirm design intent. The probe acquires handles. QMP enables the gate only on power-on. No new AUX rate vote. Actual stock gate use and inherited rate remain unknown.

**Temperature.** [Run 6](S20PLUS_LEAN_RUNS_2026-12-23.md) and the operator’s trouble-free comparison support an idle, short SSH trial as a qualitative baseline. Both configs use a 250 Hz periodic tick and lack CPU frequency scaling, THERMAL and WATCHDOG. Both actual Images have default_idle_call → arch_cpu_idle → cpu_do_idle → WFI. This agrees with [Linux idle documentation](https://docs.kernel.org/next/admin-guide/pm/cpuidle.html), checked 2026-12-23. Disabling cpuidle still permits architectural idle.

**Inference.** With idle CPUs and prompt cleanup, the brief RC sequence should contribute little to average heat over 552 s. The lit display, inherited charging state, boot clocks and any blocked powered worker remain uncertainties. No comparable temperature series or credible maximum temperature is available. CPU benchmarks and prolonged load fall outside that comparison. No new thermal control was added. The [local safety requirement](../operations/S20PLUS_LEAN_CONTRACT.md) remains unresolved.
