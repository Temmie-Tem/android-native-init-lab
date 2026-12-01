# Installed Debian gateway and LAN SSH candidate on S22+ FYG8

The [single-mount predecessor](S22PLUS_MAINLINE_SINGLE_MOUNT_2026-12-02.md) proved installed Debian PID 1 on the physical handset and returned to healthy Android. The [combined candidate](../operations/S22PLUS_MAINLINE_INSTALLED_NETWORK_V1.md) keeps that root read-only and tests both network milestones before the original Android return.

| ARM64 comparison | Gateway | Installed-root SSH | Authenticated return |
| --- | --- | --- | --- |
| Separate USB and LAN links, pinned host key | Reply | Boot ID, root device and inode, installed init inode and unprivileged identity matched | ACK |
| Same configuration with a deliberately wrong host key | Reply | Host-key verification refused the session | ACK |

The VM used a second virtio NIC for the LAN and a separate management link. It exercised the production host socket binding, SSH client and proof decoder. The kernel requested the board firmware after switching to the installed root. The first comparison exposed a firmware lookup failure. Selecting the RAM firmware directory fixed the request. The VM models the station link. The handset run below provides the physical radio evidence.

Two packaged boot images matched byte for byte. The isolated Odin accepted the final candidate and the original Android rollback. The exact candidate AP SHA-256 is `8775f0c58b1546c0e4ba21c8360cf3a92f86e2888d3e73ef37b5ccbc00938374`. The host regression suite passed 131 tests.

The independent review requested three corrections. The authenticated station report now includes the DHCP mask and checks both addresses. The Linux client binds its socket to the selected interface and disables gateway routing before passing the connected socket to OpenSSH. An unexplained station failure holds further goal progression after recovery. The two VM rows above exercised the resulting host path. Private captures, key material, address bindings, Odin output and candidate provenance are retained in the installed-network H0 owner directory.

The confirming independent review returned PASS_GO for the exact AP, the 123-source owner and the v95 terminal bridge. Both milestones are enrolled as one attended child. One goal approval covers the single boot and original-A recovery. The 555-second guest timer remains the fallback.

## Attended handset result

**PASS_INSTALLED_LAN_SSH** on the original FYG8 handset. The signed installed-init witness arrived at 71.218 seconds of guest uptime. In that same boot the managed Broadcom station authenticated to the selected personal network, acquired a lease and received an on-link gateway echo through wlan0. The workstation authenticated to the installed OpenSSH service over the directly bound LAN interface. Its fresh challenge returned the same boot ID, ext4 root device and inode, and PID 1 executable inode as the USB witness. The session ran with UID/GID 1000 and zero effective capabilities.

The original owner requested Download over USB after receiving the evidence. Candidate and original Android transfers each occurred once. Android boot, root access and original boot digest were verified. Closure was `ANDROID_CLOSED_HEALTHY`. All three installed-root goal milestones are complete. The single-operation approval is consumed.

| Time from grant | Event |
| ---: | --- |
| 23.88 s | Candidate transfer complete |
| 130.37 s | Candidate evidence step complete |
| 139.66 s | Original Android transfer complete |
| 194.09 s | Original Android health verified and session closed |

The canonical private closure digest is `9922451ae9e0a526343edac74916162a2c5d1482fe006064c3e039bd65d1bdbd`. The closure retains the raw capture index and timeline. This trial covered one fixed, authenticated LAN session. Resident service lifetime and reconnection remain open.
