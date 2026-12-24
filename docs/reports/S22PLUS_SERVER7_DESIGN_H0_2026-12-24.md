# S22+ server7 · independent Debian · 2026-12-24

## 1 · Design for g0q

**Boot disk systemd in a delegated container.** A chroot shares host authority.
Disk PID 1 on bare metal would own recovery. Follow [nspawn 257](https://www.freedesktop.org/software/systemd/man/257/systemd-nspawn.html),
the [container interface](https://systemd.io/CONTAINER_INTERFACE/) and
[single-writer delegation](https://systemd.io/CGROUP_DELEGATION/).
Use a RAM [launcher with a capability allowlist](../../workspace/public/src/platform/base_v2/home_server/supervisor.c). Give Debian its own PID 1, users, sudo,
key-only sshd, cron, persistent journald and ordinary HoneyDispatch unit.

**Authority.** Private PID, mount, IPC, UTS, user, cgroup and network namespaces.
[Map](https://www.man7.org/linux/man-pages/man2/mount_setattr.2.html) IDs
0–65535 to host 65536–131071 on a nodev root. Capabilities including SYS_ADMIN
and SYS_BOOT are confined to the user namespace. No host capabilities,
NET_ADMIN, raw I/O, module loading, block nodes, inherited handles or control
sockets. Provide private proc with read-only controls, masked sys, null,
zero, full, random, urandom, tty and private PTYs. Delegate only descendants
under RAM's [CPU, memory and PID limits](https://docs.kernel.org/admin-guide/cgroup-v2.html).

RAM alone feeds the watchdog, enforces thermal, battery and charging stops,
keeps the panel off and owns Wi-Fi association, rescue SSH, timer and storage.
On request, deadline or fault, stop units, kill stragglers, sync, unmount,
flush, close the gate and verify read-only state.
Shared kernel, I/O stalls, heat and space exhaustion remain risks. Reserve
drain headroom and keep the independent hardware deadline.

**Network.** RAM routes a veth with NAT through the associated station.
Default-deny inbound, allow named home-only SSH and service ports, block
access back to RAM. No L2 [four-address assumption](https://wireless.docs.kernel.org/en/latest/en/users/documentation/iw.html).
Use DNS, trusted time and direct HTTPS to signed Debian mirrors. Exclude
kernel, boot, firmware and initramfs in apt. Guest root can change apt
policy but cannot modify physical boot partitions.

**Persistence.** Preserve [run 29 A and the B used in run 31](S22PLUS_LEAN_RUNS_2026-12-23.md).
Verify A once. Stage C by stopped full copy preserving IDs, ACLs, xattrs,
holes and links. Check space and inodes, verify, fsync, rename and sync
parent. Take another independent stopped copy before upgrades. No reflinks
or cross-tree links. Authenticate a RAM-owned selector outside C binding
volume, inode, generation and role. Ordinary writes land directly in C.
Normal starts and stops need no tree hash. No 2 GiB cap. Rollback discards later changes.

Pin LU0 entry 41, both GPTs, extent, ext4 identity and internal journal.
Keep the pre-doorbell extent check and deny discard and firmware commands. Admit
a pending journal only inside the write window. Mount ordered with barriers
and no discard. [Journal replay](https://docs.kernel.org/filesystems/ext4/journal.html)
protects metadata. Applications must fsync data and names. Unsynced changes
can vanish and [dpkg](https://wiki.debian.org/Teams/Dpkg/FAQ) can be incomplete.
Audit before resuming services. Rescue on identity, filesystem or repair
failure. No automatic fsck. A failed candidate boot reselects the stopped
copy once, then RAM rescue. Never loop or discard an active root silently.

---

## 2 · Evidence and decisions

**Confirmed in QEMU.** From [home_server](../../workspace/public/src/platform/base_v2/home_server/lab.py)
run `python3 -B lab.py check` with retained lab inputs (estimate nine minutes).
Linux 7.2.11, ARM64, 1536 MiB, two CPUs. S3 rebuilt A from the signed
backup on disposable virtual UFS.

* Debian 13 systemd 257, journald, cron and sshd ran. An isolated bridge
  served DNS and a Debian-signed HTTP mirror without external NIC or PC relay.
  Apt installed `tree` and `dbus-daemon`. A systemd unit opened its socket.
  Kernel candidate blocked. Sudo simulation only, missing archive.
  Two SSH logins spanned a disk restart under one RAM PID 1.
  Home content and a sparse 3 GiB file survived.
* Two QEMU kills during tree unpack. Both boots logged ext4 recovery
  inside the gate. Configuration, targeted fix-broken install, dpkg audit,
  apt check, service and SSH passed. No controller cache loss simulation.
  Bytes outside entry 41 matched. Offline read-only fsck passed. A grew from 131
  to 137 packages. B’s status matched. Rejected 147 altered transcripts.
* Group OOM at 384 MiB with a 192-task cap. Final normal/recovery runs
  began return 46/35 ms late. Twelve [simulated feeds](https://manpages.debian.org/trixie/systemd/system.conf.d.5.en.html)
  in 12 s, worst gap 1,002 ms. Gate closed ≥7.37 s before the drain
  deadline with zero pending or denied commands.
  Reusing a killed cgroup failed. Start each manager in a fresh subtree.

**[Station replay](../../workspace/public/src/platform/base_v2/home_server/station.py)**
covered 721/61/11 signed rows from runs 28/29/31. Run 31 contradicted
reliance on periodic samples. They peaked at 40.7 °C while the local stop
caught 65.7 °C against a 65 °C limit. Retain fast
stops and [device ranges](S22PLUS_SERVER6_H0_2026-12-24.md#device-value-audit).
No new hardware thresholds. Check, measurement and limit describe VM policy.

**Hold for phone.** Review heat, trusted time, ports, C, snapshots, routing,
rescue and [detached return](S22PLUS_AIR60_H0_2026-12-24.md).
Board superblock and `l2_clean` still reject dirty starts. Review a replay path
and longer budgets. Inherited window 6 h, 8 GiB, 16,384 flushes. No automatic
renewal. Writes require separate attended approval.

**S20+ plan only.** Eight minutes in RAM. Test container, veth, DNS, apt,
unit and SSH. Stop by minute seven. Keep its DT, clocks, radio, thermal,
watchdog and return. No storage.

**Shared build.** Consolidate station and gate under
[one profile](../../workspace/public/src/platform/base_v2/home_server/profiles.py).
Retire server1–6 wrappers, seal_short.py, slot_pc.py, slots/client.c,
mirror.py and copy/digest/session/service.inc after parity.

## Useful later

Web sources accessed 2026-12-24. Interface, cgroup, journal and apt checked
in VM. Radio, nspawn and hardware watchdog untested here. Plausible leads include
[linux-next d3609b54](https://kernel.googlesource.com/pub/scm/linux/kernel/git/next/linux-next/%2B/d3609b540838945ab2ca5b65f32a2eb67bb284c8/drivers/ufs/host/ufs-qcom.c),
[r0q](https://lkml.iu.edu/2509.2/08090.html), [Asahi watchdog](https://asahilinux.org/docs/hw/soc/wdt/) and the
[related port survey](S22PLUS_SERVER6_H0_2026-12-24.md#plausible-leads-unverified-on-this-handset).
No verified g0q erratum or matching nspawn deployment.

## Traps seen elsewhere

[Halium](https://docs.halium.org/en/latest/Distribution.html) puts Android
inside. [UBports cpusets](https://gitlab.com/ubports/development/core/rootfs-builder-debos/-/merge_requests/77)
and [postmarketOS suspend during SSH](https://gitlab.com/postmarketOS/pmaports/-/issues/843)
warn against assuming resource delegation or continuous wake. Neither reproduced here.
