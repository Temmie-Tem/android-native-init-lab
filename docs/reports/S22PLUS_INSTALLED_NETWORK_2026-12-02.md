# Installed Debian gateway and LAN SSH candidate on S22+ FYG8

The [single-mount predecessor](S22PLUS_MAINLINE_SINGLE_MOUNT_2026-12-02.md) proved installed Debian PID 1 on the physical handset and returned to healthy Android. The [combined candidate](../operations/S22PLUS_MAINLINE_INSTALLED_NETWORK_V1.md) keeps that root read-only and tests both network milestones before the original Android return.

| ARM64 comparison | Gateway | Installed-root SSH | Authenticated return |
| --- | --- | --- | --- |
| Separate USB and LAN links, pinned host key | Reply | Boot ID, root device and inode, installed init inode and unprivileged identity matched | ACK |
| Same configuration with a deliberately wrong host key | Reply | Host-key verification refused the session | ACK |

The VM used a second virtio NIC for the LAN and a separate management link. It exercised the production host socket binding, SSH client and proof decoder. The kernel requested the board firmware after switching to the installed root. The first comparison exposed a firmware lookup failure. Selecting the RAM firmware directory fixed the request. The VM models the station link. Physical Broadcom association, personal-network authentication and real gateway traffic on the installed root remain to be measured.

Two packaged boot images matched byte for byte. The isolated Odin accepted the final candidate and the original Android rollback. The exact candidate AP SHA-256 is `8775f0c58b1546c0e4ba21c8360cf3a92f86e2888d3e73ef37b5ccbc00938374`. The host regression suite passed 131 tests.

The independent review requested three corrections. The authenticated station report now includes the DHCP mask and checks both addresses. The Linux client binds its socket to the selected interface and disables gateway routing before passing the connected socket to OpenSSH. An unexplained station failure holds further goal progression after recovery. The two VM rows above exercised the resulting host path. Private captures, key material, address bindings, Odin output and candidate provenance are retained in the installed-network H0 owner directory.

The confirming independent review returned PASS_GO for the exact AP, the 123-source owner and the v95 terminal bridge. Both milestones are enrolled as one attended child. One goal approval covers the single boot and original-A recovery. The 555-second guest timer remains the fallback. The physical gateway and SSH results are pending.
