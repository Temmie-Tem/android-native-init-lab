# S22+ ten-minute Wi-Fi service comparison on the host

The December 4 M3 handset result covered a short CPU load with WLAN disabled. The new question is whether
the installed Debian service stays reachable over the lab WLAN for ten minutes after a first successful
wireless SSH reply. USB provides an independent check on the same device, boot and installed root.
The first successful wireless reply starts the clock. Measuring only from power-on would count boot and association time.

## Paired service paths in the ARM64 VM

The retained ARM64 kernel booted the installed Debian SysVinit on a read-only modeled ext4 disk.
Two virtio network devices represented USB and the station-side LAN. The host offered a two-minute
DHCP lease on the LAN in a private network namespace. The client opened a new key-pinned, unprivileged
OpenSSH session for each checkpoint, with a fresh challenge. It checked the actual direct route,
interface, socket endpoints, guest BOOTTIME, installed root and boot identity. The raw session
receipts cover 601.36 seconds of guest time and 601.365 seconds of host monotonic time.

| Comparison | Observed result |
| --- | --- |
| LAN checkpoints | All eleven fresh sessions succeeded across the ten-minute window, including the last session after 600 s |
| USB controls | Early, midpoint and final sessions reached the same boot and root on the separate device |
| DHCP | 10 same-address renewals on the modeled station path |
| USB link down after final checkpoints | An additional fresh LAN session succeeded |
| Modeled LAN route lost in a separate VM | The host lost that direct route and a new USB session still succeeded |

The allocated disk extents matched the retained input before and after both VMs. An initial bring-up
fixture identified NICs by enumeration order and timed out before DHCP; the completed fixtures bound
the roles to their two declared virtual NICs. This comparison exercises Debian services, timing and
path attribution. It does not exercise 802.11 association, AP airtime, Broadcom radio/firmware, handset
temperatures, or the production control and recovery protocol.

## Recovery timing

A separate ARM64 QEMU test exercised the original recovery-child loop with only the proposed deadline
constants and a VM serial marker at the reset call. Each case had an isolated guest without a network
or disk and an accelerated guest clock. A valid commit led to a single QMP guest-reset at the boundary
recorded by the guest at 752.000 s. Losing the control peer produced one guest-reset at 825.100 s.
These cases cover the reset owner's timing. No Samsung Download endpoint or original-A transfer was
present. A separate C clock/IPC model also covered an expired commit and refusal at the last
840-second boundary.

## Handset preparation

Approved common revision 97 defines one prospective successor with eleven WLAN and three USB
challenges, continuous station events, bounded thermal observation, read-only media, one early return
or fallback and the original recovery owner. A new implementation must join signed service receipts,
real station/lease events, an independent thermal stop, both clock domains and the final storage
gate. Its USB-loss test must run through the eligible host recovery observation window. The host
window must remain bound to the original N launch plus 930 s and the original host epoch.
The older host code uses a 540 s late window and 660 s Download-arrival window.
The experiment needs its own guest and host timing profile, exact boot-only AP, target enrollment
and returned single-operation attended grant. No phone control, flash, or device read was performed
during this qualification.

The historical M3 raw stream and final Android health rederived under the original owner. The
goal reader reports all seven closed milestones after the common review moved on. A different
closure cannot claim the historical M3 result. Raw VM records, comparison scripts, review patch,
and QMP events are private under `workspace/private/outputs/s22plus-long-wifi-h0-20261204-1/`.

[Common ten-minute service scope](../operations/DEVICE_ACTION_CONTRACT_DETAILS.md#s22-attended-ten-minute-installed-wi-fi-service-observation) · [M3 handset evidence](S22PLUS_M3_SHORT_BASELINE_H0_2026-12-04.md#december-4-handset-result)
