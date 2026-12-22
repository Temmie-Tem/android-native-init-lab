# HoneyDispatch for FYG8 Debian arm64

Build from the repository root with a trusted, read-only local checkout. Use
a **new** directory in this worktree's private scratch area and a 022 umask.
Only the overlay contains the selected upstream Python modules.

```sh
pkg=workspace/public/src/platform/honeydispatch
src=../HoneyDispatch
umask 022
python3 -IB "$pkg/install.py" "$src" workspace/private/scratch/honey-root
python3 -IB "$pkg/test_package.py" "$src" -v
```

The installer only writes files. It appends the shared sandbox to four
services, so inspect and verify the **assembled** units. Do not deploy
the templates directly. No package transaction, accounts, mounts, seed,
enabling links, listener, route or firewall change is produced. The tests use
the assembled code, a temporary private directory, an in-process WSGI call
and a mock response. No upstream scripts run in the source checkout.

## Build in a disposable guest

1. Use the retained Debian 13 arm64 root copy. Resolve signed arm64 packages
   and their dependencies for `systemd` 257, `systemd-sysv`, `python3` (3.11+
   with ssl and sqlite3), `ca-certificates`, `nginx`, `nftables`, `tcpdump`,
   `logrotate`, `mount`, `util-linux` and `e2fsprogs`. No pip, compiler or
   cross-built Python extension is required. Plan the sysvinit-core replacement
   and PID 1 handoff together. Suppress maintainer-script service starts and
   distribution nginx, lighttpd and global firewall autostart in the test copy.
   Preserve the intended management and recovery path. Leave tcpdump idle.
2. For a future board build, merge [kernel.fragment](kernel.fragment) into a
   **copy** of the selected kernel configuration. Inspect the resolved config
   including NFT_FIB, loop and CPU bandwidth. Require equivalent features on
   the guest kernel. Use unified cgroups and verify mount namespaces, seccomp,
   cgroup BPF, memory/pids and nft inet, conntrack, route and FIB expressions.
3. Place overlay files as root-owned, non-group-writable files with traversable
   parents. Run sysusers in the guest and confirm three distinct unprivileged
   IDs and matching private groups before nft resolves them. Provision a
   fresh seed as specified in [placeholders.conf](placeholders.conf).
4. Provide two **private, preallocated, fixed-size ext4 filesystems** in
   root-only `/var/lib/honeydispatch/`, files `hdlogs.ext4` (384 MiB) and
   `hdstore.ext4` (256 MiB), mode 0600. Their filesystem roots must be
   traversable. Leave the mountpoints empty. The mount units cap the loop
   devices in bytes. The guest must create them through those units. Never
   substitute ordinary directories. Keep both volumes out of web roots.
5. Populate the private nft copy only for the isolated test network. Set
   `clients` to the tester, `home` to **all** local prefixes including routed
   and public space, `gateways` to the actual next hop, and `destinations`
   only to approved remote literal addresses. Keep the last set empty for
   passive operation. Adapt the guest's isolated NIC name consistently.
   Do not share a ruleset with a service that can flush this table.
6. In the guest, precompile the installed code as root with
   `python3 -I -m compileall -q -j 1 /opt/honeydispatch`. Keep the resulting
   caches in that guest. After verifying isolation, start the proxy and
   both timers together. The proxy pulls in the firewall and app. The app
   signals readiness to systemd once the Unix socket is listening. The
   timers are independent and static. There is no TLS endpoint, general DNS
   exception, raw capture daemon, sample server or sample execution stage.

See the [original package limits](../../../../../docs/reports/S22PLUS_HONEYDISPATCH_PACKAGE_H0_2026-12-23.md)
and [isolated VM results](../../../../../docs/reports/S22PLUS_HONEYDISPATCH_VM_H0_2026-12-23.md).
