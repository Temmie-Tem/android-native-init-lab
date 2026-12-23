# Stock Android USB-C logger · FYG8 and IYC2

One healthy rooted stock phone at a time. No pending recovery or other session. Use a known good compliant charger and the adapter's marked power input. Observe normal stock operation only. Stop for heat, moisture, damage, unstable power or a warning. Never force a role.

From the worktree root in Bash, first set `ANDROID_SERIAL` privately for this phone. Select exactly one row. Use the same shell for collection. The binary was built locally. The first two lines can reproduce it. Stop on any error. Do not run a second copy over an incomplete capture.

```bash
d=workspace/private/analysis/usb-host-sink-h0-20261224
mkdir -p -m 700 "$d" && TMPDIR="$PWD/$d" aarch64-linux-gnu-gcc -static -Os -s -Wall -Wextra -Werror workspace/public/src/mainline/stock_usb_pd_h0/stock_pd.c -o "$d/stock-pd"
t=S22 model=SM-S906N build=S906NKSS7FYG8
# For S20+ use this row instead
# t=S20 model=SM-G986N build=G986NKSS8IYC2
a=(adb -s "${ANDROID_SERIAL:?select this phone privately}")
p=/data/local/tmp/pd-${t,,}
log=/dev/stock-pd-${t,,}.log
umask 077
"${a[@]}" shell -T "test \"\$(getprop ro.product.model)\" = $model && test \"\$(getprop ro.build.version.incremental)\" = $build && mkdir -m 700 $p" &&
"${a[@]}" push "$d/stock-pd" "$p/watch" &&
"${a[@]}" shell -T "chmod 700 $p/watch && su -c '$p/watch $t 4'"
```

Use a stopwatch from **READY**. Record actual times privately. Keep Ethernet connected. Use the same plug orientation. The last argument is 1–10 minutes.

| Seconds | Action |
|---|---|
| 0–15 | PC baseline. Power the adapter separately. |
| 15, 30 | Pull the PC cable. At 30 connect the already powered adapter to the phone. |
| 90, 105 | Disconnect the phone from the adapter first. Then remove charger input. |
| 120, 150 | Connect the unpowered adapter to the phone. Stock may source here. Add the charger at 150. Skip this arm if the adapter disallows that order or any sourcing is unacceptable. |
| 210, 225 | Remove adapter from phone. Reconnect the same PC cable. |
| After 240 | Wait for Android USB debugging to return. Collect once into a fresh private file. |

```bash
capture=$(mktemp "$d/$t.XXXXXXXX") &&
"${a[@]}" shell -T "su -c 'cat $log'" >"$capture" &&
tail -n 1 "$capture" | grep -E '^[0-9]+ END samples='
```

A missing READY or END is incomplete. Preserve partial evidence. Only after verified collection, remove the temporary files with `"${a[@]}" shell -T "su -c 'rm $log' && rm $p/watch && rmdir $p"`. Reboot loses the RAM log. If a stock phone restricts log access or kills the detached process, do not change its protections. An incomplete trace cannot clear the powered setup.

A line starting with the elapsed time records a sample or event. Check the first and last lines for kmsg availability and gaps. A `k_us` stamp is the printk timestamp, which can diverge from elapsed time in suspend. `AP_INTENT` records selected Samsung opcode intentions before I²C submission. No payload is copied. Only repeated matching rows with partner present are useful steady-state evidence.

The detached child closes terminal descriptors, ignores hangup and uses BOOTTIME. It owns one new 0600 tmpfs file, capped at 4 MiB. It polls roles and OTG at 100 ms and supplies, CCIC, MUIC and USB netdevs each second. It follows new dmesg records through a private read cursor on /dev/kmsg. Only recognized event labels and measurements survive. No debug enable, sysfs write, interrupt acknowledgement, mailbox operation, network request or wake lock. Suspend, root policy, shell cleanup or a stalled getter can leave holes.

Only cached CCIC state, pin and water, MUIC voltage bin and selected supply properties are read. Both MAX77705 MUIC drivers read USBC_STATUS1 for vbus_value (FYG8 lines 602 and 1003, IYC2 546 and 945). Neither VSAFE0V nor SBU, register dumps, firmware-version or test getters are used. A missing directory produces no row. `online` on the MAX input may be a vendor cable enum. Keep current and voltage in the raw driver units.

## Offline checks

From the worktree root run `python3 -B workspace/public/src/mainline/stock_usb_pd_h0/test_stock_pd.py`.
The test uses synthetic directories under workspace/private. It runs a native detached child and a foreground ARM64 replay with a timeout. It never enumerates devices.
See the [trace interpretation and safety limits](../../../../../docs/reports/S22PLUS_USB_HOST_ETHERNET_SINK_H0_2026-12-24.md).
