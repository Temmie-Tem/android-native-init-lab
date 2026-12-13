# S22+ session base on ARM64 QEMU, December 13

## Scope

This is an offline integration of the [qualified W3 components](S22PLUS_W3_USB_2026-12-13.md#attended-w3-usb-result) with the read-only installed Debian service. It has no grant, task, sealed AP, or handset effect. The first autonomous handset return is still open.

The [builder](../../workspace/public/src/mainline/s22plus_wdt_h0/session/build.py) reuses the SMP kernel Image and board DTB. The Image already contains the watchdog core and enables GUNYAH_WATCHDOG as a module. The work changes the early RAM filesystem and coordinator. Kernel, board DTB, registration module and driver match the successful W3 delivery byte for byte. No stall module is present. The board links the retained read-only B admission and its independent 550-second Download fallback. The new service uses a shorter 240-second watchdog budget. The target and VM builds have distinct credentials and platform adapters. A second build of each produced identical init and transport binaries. Only the five fresh credential and binding entries changed per archive.

The [coordinator](../../workspace/public/src/mainline/s22plus_wdt_h0/session/session.inc) gets one authenticated switch decision, a TLS permit and step 0 before registration. The first fresh active status permits PID 1 to continue. Each subsequent keepalive requires a new host acknowledgement. The [service](../../workspace/public/src/mainline/s22plus_wdt_h0/session/service.inc) checks that supervision is live around read-only storage admission and throughout its observation window. The watchdog owner remains in RAM in a separate mount namespace while the installed SysV init becomes PID 1. Only a completed window and sealed B release from root PID 1 allow a success request. Magic close, descriptor release and disabled status precede the final TLS message.

## Results

The [VM harness](../../workspace/public/src/mainline/s22plus_wdt_h0/session/vm.py) ran each guest on QEMU virt with two taps created inside its own temporary network namespace. It used a read-only copy of the Debian service disk. It used the same kernel Image, transport binary and host permission protocol as the board. The virtual machine used a virtual DT, modeled Gunyah calls, virtio networking and storage, and poweroff for return. The physical DT, SMC behavior, USB switch, UFS controller, Download and Android health are outside this evidence.

The [eight final results](../../workspace/private/outputs/s22plus-wdt-session-base-h0-20261213/verification.json) were rechecked from the [board and receipt decoder](../../workspace/public/src/mainline/s22plus_wdt_h0/session/check.py).

| Guest case | Observed outcome |
| --- | --- |
| Normal, eight CPUs | 20 active samples, 30.077 s service window, sealed B with zero writes and blocks, disabled status and DISARMED from the session decoder |
| Wi-Fi refusal | No experiment permit or registration |
| Connection dropped just after permit consumption | No step or registration |
| Seven CPUs | First permission acknowledged, registration refused |
| Stop at step 0 | No registration or service |
| Stop at step 2 | Two active samples, disabled status and abort before media |
| Disconnect at step 2 | Two active samples and disabled status. The owner persisted three decisions but completed two acknowledgements. Its production decoder refused the inconsistent loss record as NO_PROOF |
| Stop during service | HTTP and SSH already verified, 14 active samples, disabled status and clean read-only seal, no completed window or DONE |

The normal HTTP response on port 8080 matched the stored file. The pinned SSH session on port 2222 returned the expected file, UID, login UID and permitted boot ID. The first harness attempt had probed port 80 and failed. The check now uses the port in the installed configuration. All 73 autonomous cycle regression tests passed. Independent H0 review found no blocker. The follow-up review confirmed the explicit 30-second completion check after the initial advisory. The interrupted-send mismatch remains a negative case.

## Reproduction

Run from the repository root with the retained private inputs, the repository ARM64 compiler, the retained Go toolchain, QEMU and Python dependencies. Use a new private output directory. The virtual taps exist only for each invocation.

```bash
set -eu
out=workspace/private/outputs
src=workspace/public/src
lab=$src/mainline/s22plus_wdt_h0/session
export PYTHONPATH="$src:$src/scripts/revalidation:$out/s22plus-mainline-loader-h0-20261028-1/python-deps"
export GOROOT="$PWD/$out/s22plus-usb-backup-image-h0-20261204-1/toolchain/usr/lib/go-1.26"
export PATH="$GOROOT/bin:$PATH" GOENV=off GOTOOLCHAIN=local PYTHONDONTWRITEBYTECODE=1
umask 077
work=$(mktemp -d "$out/s22plus-wdt-session-h0-XXXXXXXX")
export GOCACHE="$PWD/$work/go-cache"
mkdir "$work/vm"
python3 "$lab/build.py" "$work/trial"
for mode in normal deny drop few stop loss disconnect service-stop
do
    HOST_NETWORK=$(readlink /proc/self/ns/net) unshare --user --map-root-user --net \
        python3 "$lab/vm.py" "$work/trial/vm" "$work/vm/trial-$mode" "$mode"
done
python3 "$lab/check.py" "$work/trial"
python3 -m unittest discover -s tests -p 'test_s22plus_autonomous_cycle*.py'
```

## Before handset qualification

The [runner](../../workspace/public/src/scripts/revalidation/s22plus_autonomous_cycle_v1.py) still requires the older g0q_gunyah_wdt_reg module. W3 used g0q_wdt_lifecycle. The older module is absent. Seven of the 149 files in the [existing session review](../../workspace/public/src/device-action/bindings/s22plus_mainline_autonomous_session_v1_review.json) differ from their reviewed bytes. Resolve the registrar identity with a reviewed change and refresh applicable source bindings before packaging, formal candidate qualification and any device dispatch. The current [runbook](../operations/S22PLUS_AUTONOMOUS_CYCLE_V1.md) hash remains unchanged. Recompute the operator line if the runbook changes. Session authorization remains separate.
