# S22+ Wi-Fi under load: why run 10 ended, and the next load image

23 December 2026 · SM-S906N / g0q / S906NKSS7FYG8 · offline work only, nothing was run on the phone

## Decision

**PASS_GO for one attended 30 minute run. HOLD for away runs** until one independent review of the changed stop rules (see Delivery).

1. **CPU and memory load did not cause it.** The old image starts with ten minutes of network transfer and no CPU worker. The failure came in the first seconds of the first bulk send over Wi-Fi.
2. **The USB loss was our own shutdown.** The image treated a stalled transfer as fatal and returned to Download.
3. **Why the Wi-Fi chip goes silent is still unknown.** The same stall was seen on 14 December. The new image paces the transfer, survives a stall and prints what is needed to find the cause.

## What happened in run 10

Times are seconds after the service start. Sources: phone console, station trace, PC kernel log.

| Time | Event | Source |
|---:|---|---|
| 0.0 | First signed USB exchange answered, service starts | measured |
| 3.0 | First 1 MiB block due, sent as fast as the socket accepts | image source |
| about 4.5 | The 15 s status loop (`iw dev wlan0 link`) sends a query | inferred from the 2 s wait |
| 5.0 | First Wi-Fi check from the PC gets no answer | measured |
| 6.6 | `Timeout on response for query command` | measured |
| 7.2 | The PC sees USB disconnect | measured |
| 10.9 | Download appears | measured |
| 13.1 | First USB check fails, because USB is already gone | measured |

- **The stop time fits one cause.** A clean finish drops USB within 0.4 s, and the guardian polls once a second. So the stop came between about 5.8 and 7.1 s. A refused connection or handshake would have ended the run by about 4.5 s. A block stalled just after 3 s and then hitting the 3 s socket timeout gives 6.0 to 7.1 s.
- **No CPU load was running.** The first CPU worker was due at 603 s.
- **The "7 callbacks suppressed" are unrelated.** They fit the channel list printed at 33.6 s, where the log shows exactly ten lines before the limit.
- **Which command:** the status loop asks for `tdls_sta_info`, then `sta_info`. The old driver does not say which one failed.
- **The PC was ready.** Its listener was open (`study.raw` exists, empty) and its firewall is off.

**This is the older stall.** On 14 December [three runs](S22PLUS_SUSTAIN_2026-12-14.md) lost Wi-Fi after 4, 4 and 7 blocks of 1 MiB, before any CPU load, while the USB channel worked for six more minutes. Runs with 64 KiB every 250 ms passed for 600 s. One unpaced run also passed, and so did today's 30 MB SSH copies. Speed alone is therefore not proven to be the trigger.

**The 17 December fix was already loaded.** The [completion recheck](S22PLUS_WIFI_COMPLETION_RECHECK_H0_2026-12-17.md) polls for 500 ms after each request and did not prevent this. A reply that was merely missed is now less likely. A silent chip, a late marker or a PCIe link fault remain possible.

| Statement | Confidence |
|---|---|
| Not CPU load, memory pressure or priority | very high |
| USB ended through the image's own return | very high |
| Trigger is the first bulk Wi-Fi send | high, indirect |
| Cause inside the chip, driver or PCIe link | unknown |

## What changed

**Load** ([study.inc](../../workspace/public/src/platform/load72_h0/study.inc)). Six steps of 5 minutes:

| Step | Network | CPU workers |
|---:|---|---:|
| 1 | phone sends at 8, 16, 32, 64 Mbit/s | 0 |
| 2 | phone receives, same ladder | 0 |
| 3, 4 | none | 1, 2 |
| 5 | phone sends at 32 Mbit/s | 4 |
| 6 | phone receives at 32 Mbit/s | 8 |

Workers run at normal priority. Above 60 °C they idle instead of running into the 65 °C stop. TCP itself spaces the packets. For received data only the average rate is limited, each 1 MiB block still arrives at full speed.

**Driver** ([dcmd.patch](../../workspace/public/src/mainline/s22plus_wifi_load_h0/dcmd.patch)). After 2 s without a reply it looks once more for 120 ms. It then repeats a short list of read-only queries once. Late replies are matched by command and number and cannot answer a newer request. A chip that stays silent gets no more retries. Each timeout prints both ends of the control ring.

**A Wi-Fi failure no longer ends the run** ([images.py](../../workspace/public/src/platform/load72_h0/images.py)). After a loss only the radio, address lease and PC contact stops are dropped. The CPU steps and USB continue to the scheduled end, about 1,820 s. The result is then never reported as healthy unless the station checks themselves completed. The status loop retries after 3 s, where one failed query used to end it and the run 35 s later. Heat, battery, sensor, guardian, watchdog and total time limits still end the run.

## Checks

| Check | Result |
|---|---|
| Driver rebuilt without the patch | code section identical to the shipped module |
| Real driver, reply late, without interrupt, lost, or crossing a retry | all recovered. The old module prints run 10's line and fails the query |
| Same, chip silent for good | bounded errors, clean unbind, no kernel warning |
| Status loop, two failed queries | old loop exits, new loop continues |
| Full 30 minute VM run of the matching build, no fault | passed: six steps, 61 of 61 health rows, clean stop. Up to 8 workers, longest worker gap 0.4 s |
| VM, Wi-Fi unplugged in step 1 | loss noticed after about 3 s, then at least 2.5 minutes further with every USB pull answered. **Stopped by hand, the scheduled end was not reached** |
| Current lean checker on the delivery, offline | accepted, three altered inputs refused |
| Guardian, alarm, watchdog, Download sources | byte-identical to the old image |

The earlier draft of the driver patch took a softirq lock while interrupts were off. That is fixed here. The old `--smoke` VM profile could never start, because its late alarm came before the early one. It now runs 900 s.

## Delivery

`/home/temmie/dev/android-native-init-lab-load/workspace/private/outputs/bv2-load-wifi/delivery-load`

```sh
cd /home/temmie/dev/android-native-init-lab
python3 workspace/private/tools/lean/import_delivery.py /home/temmie/dev/android-native-init-lab-load/workspace/private/outputs/bv2-load-wifi/delivery-load load-wifi 50
```

| File | SHA-256 |
|---|---|
| AP.tar.md5 | `fe659a71d4954fec39ac8a1d565170816781d1173386b765e75afc5d2fc9841c` |
| boot.img | `559098f75f2782a61025b56b04b6e8713fa2e15f6e5d7f5e85baf6f534aa4754` |
| brcmfmac.ko | `f64ebaf9a858879fbd3e07abc108597b9f154aca6f9ec059a136bebad91273db` |

Study `BV2-LOAD-30M`, 1,800 s, return limit 3,400 s. Kernel and DTB are unchanged. The PC side needs no change.

**Attendance.** Run it attended first. The return code is the same, but the watchdog is now fed after a Wi-Fi loss, where the old image stopped. The [lean contract](../operations/S22PLUS_LEAN_CONTRACT.md) asks for one independent review of changed watchdog behaviour before away use. After that review the task's `unattended` text can be: "Same kernel, DTB, guardian, alarms, watchdog driver and return code as the image that returned by itself on 23 December. After a Wi-Fi loss it keeps running to the fixed 30 minute limit; heat, battery, sensor and time stops are unchanged."

## Reading the console

| Good | Bad |
|---|---|
| `BV2 load ... step=1 mbit=8` up to `step=16`, `loss=0`, `new=` above 0 in steps 1, 2, 5, 6 | `BV2 wifi lost=N`. The line shows the step, rate and workers at that moment |
| `irq=` keeps rising during transfers | `irq=` stands still while `wifi tx_outstanding` stays high |
| `g0q dcmd recovered`, a late or lost reply was repaired | `Timeout on dcmd`, the control path is dead |
| `status=0` at the end | no `status=0`: armed return after a loss, by design |

Loss codes: 1 connect, 2 send, 3 reply, 4 link or lease, 5 no PC contact for 90 s, 6 the PC reported the loss. Steps 11 to 16 mean that step 1 to 6 has finished.

In a `g0q dcmd timeout` line, `req=A/B` is written by the phone / read by the chip, `cpl=C/D` is written by the chip / read by the phone:

- `A` differs from `B`: the chip stopped reading. Look at firmware or PCIe.
- `A` equals `B`, `C` equals `D`: the chip read the request and never answered.
- `C` ahead of `D`: a reply arrived and the driver missed it.
- A negative number: the chip could not be read at all.

## Does the resident Debian server need a Wi-Fi watchdog?

Yes, as a separate service, but not switched on yet. It should call Wi-Fi dead after two failed status queries in a row, restart only `wlan0` (supplicant, address, then the driver) at most three times with growing pauses, and log each step. No USB service may depend on it. The driver restart is the unproven part: the VM model cannot load the firmware twice, and upstream is still fixing the reset path. Until it is tested on the phone, a dead chip needs a reboot. Pace bulk sends in the meantime. This kernel has no `fq` or `tbf` queue, so use a per-socket limit such as `rsync --bwlimit`.

## Not tested

- Everything on the real phone: the pacing, the driver retry and the behaviour after a real stall.
- The return at the scheduled end after a Wi-Fi loss. It uses the same armed stop that brought the phone back in run 10, but no VM run reached it.
- The VM has no radio: the full run tests the load and the PC protocol, not the Wi-Fi driver under traffic.
- Whether pacing prevents the stall. A clean run shows only that 64 Mbit/s for 75 s was safe that time.
- Heat with eight workers. Only four slower ones were measured before (48.7 °C).
- Unpaced sending, which stays a known risk.

## Useful later

- [Silent TX stall patch, 30 July 2026](https://lkml.iu.edu/2607.3/13882.html): frames can wait without a scheduled worker under load. Our driver has the same code. It would delay data, not silence the control ring, so it was not added. Confirmed in source, plausible as a second problem.
- [Double free in PCIe reset, 17 July 2026](https://lkml.iu.edu/2607.2/04745.html): needed before any automatic driver restart. Our port has the same reset path.
- [Reset after a firmware crash, 2019](https://patchwork.kernel.org/patch/10830171/): upstream's restart mechanism, the base for a watchdog.
- [Qualcomm ASPM thread, November 2025](https://lkml.iu.edu/2511.3/06552.html): a Qualcomm developer notes that the vendor tree forbids L0s on SM8450 PCIe0. Our log shows L1 on. If the chip stops reading, repeat with L1 off, one write to the device's `link/l1_aspm` file at startup and no kernel change. Plausible, not tested.

## Traps seen elsewhere

- [Kernel bug 201853](https://bugzilla.kernel.org/show_bug.cgi?id=201853) and [Red Hat bug 1658178](https://bugzilla.redhat.com/show_bug.cgi?id=1658178): the same timeout line on other Broadcom chips, together with "Failed to reserve space in commonring". Read from search summaries only. Our console does not show the second message.
- Frequent status queries are a suspected trigger on an SDIO chip ([Infineon forum](https://community.infineon.com/t5/Wi-Fi-Bluetooth-for-Linux/WiFi-CMDS-returning-Timeout-Errors-from-Firmware-on-CYW43455/m-p/80948)). Our loop asks every 15 s and the idle runs passed, so this is unlikely here.
- One failed helper in a `set -e` style loop can end a whole server run. Check the other loops for `|| exit 1`.
