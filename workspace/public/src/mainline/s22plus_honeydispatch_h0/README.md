# HoneyDispatch on the S22+ root model

Host-only QEMU experiment. Use a disposable copy and keep the private directory
mode 0700. The private console socket grants guest root. Neither the VM network
configuration nor the collector transport is a handset deployment.

Run from the lab root in Bash. Use separate terminals for the foreground
relay and QEMU processes, using the same h and w values. Stop each relay on
exit from its phase. Keep the APT relay off throughout testing.

```sh
umask 077
h=workspace/public/src/mainline/s22plus_honeydispatch_h0
w=$(mktemp -d workspace/private/outputs/s22plus-honeydispatch-vm-$(date -u +%Y%m%dT%H%M%SZ)-XXXX)
guest() { flock "$w/control.lock" python3 "$h/vm.py" "$w" run; }
inventory() { echo "dpkg-query -W -f='\${db:Status-Abbrev} \${binary:Package} \${Version}\\n'" | guest; }
bash "$h/prepare.sh" "$w"
python3 "$h/relay.py" install
python3 "$h/vm.py" "$w" install
```

Wait for SysV runlevel 2. Inspect the plan in a fresh VM if the mirror
changes. Only use the protected-package replacement on this isolated copy.
The relay forwards signed Debian trixie paths over HTTPS. APT checks the
repository signature and package hashes itself.

```sh
echo 'runlevel; readlink /proc/1/exe; dpkg-query -W sysvinit-core systemd; df -B1 /' | guest > "$w/baseline"
inventory > "$w/before"
guest < "$h/install.sh" > "$w/install.log"
inventory > "$w/after"
echo 'apt-get clean; rm -f /var/lib/apt/lists/10.0.2.100_*; sync; df -B1 /; ip link set eth0 down; (sleep 2; sync; busybox poweroff -f) </dev/null >/dev/console 2>&1 &' | guest > "$w/cleaned"
```

Wait for QEMU exit. Stop the install relay. Start the fixture relay and
test VM, allow systemd to start and check the inherited failed services.
Test the pinned unmodified source tree first. The test-only transport admits
one fixed URL on every hop, including redirects. The relay serves a single
inert response. Nothing consumes downloaded bytes as instructions.

```sh
python3 "$h/relay.py" test
python3 "$h/vm.py" "$w" test
echo 'readlink /proc/1/exe; findmnt /sys/fs/cgroup; systemctl --failed' | guest
python3 "$h/stage.py" "$w" > "$w/unittest.log"
python3 "$h/provision.py" "$w" > "$w/deploy"
guest < "$h/isolation.sh" > "$w/isolation-start"
curl --noproxy '*' -sS -o /dev/null http://127.0.0.1:18080/
curl --noproxy '*' -sS -o /dev/null --data 'http://fixture.invalid/fixture.txt' http://127.0.0.1:18080/action/setremoteaccesscfg
echo 'systemctl start hd-archive' | guest
touch "$w/phases"
bash "$h/monitor.sh" "$w" &
monitor=$!
# In another terminal, use watch-jobs.sh with "$w" and start shortly
# before B. Use stop after C. Capture boundary.sh via guest at transitions.
python3 "$h/load.py" "$w" > "$w/phases"
wait "$monitor"
python3 "$h/stats.py" "$w" > "$w/stats.json"
guest < "$h/isolation.sh" > "$w/isolation-end"
guest < "$h/audit.sh" > "$w/audit"
integrity() { { echo "python3 - <<'PY'"; cat "$h/integrity.py"; echo PY; } | guest; }
integrity > "$w/pre-kill"
guest < "$h/restart.sh" > "$w/restarts"
```

Check the persistent services and scheduled jobs separately. Save integrity
evidence before restarting tcpdump, which reopens slot zero. After verifying
recovery, run the destructive VM comparison with the monitor stopped.

```sh
integrity > "$w/pre-cut"
python3 "$h/cut.py" "$w" > "$w/cut"
```

Wait for QEMU exit. Keep all fsck operations offline. Use QEMU's recovery
boot to replay the journal, then query the new boot before clean shutdown.

```sh
cp --reflink=auto --sparse=always "$w/root.ext4" "$w/crashed.ext4"
python3 "$h/vm.py" "$w" recovery
guest < "$h/isolation.sh" > "$w/isolation-recovered"
guest < "$h/audit.sh" > "$w/recovered"
integrity > "$w/post-cut"
echo 'journalctl --verify; systemctl poweroff --no-block' | guest > "$w/journal-check"
# Only after QEMU exits
e2fsck -fn "$w/root.ext4" > "$w/fsck" 2>&1
python3 "$h/test_harness.py"
```

The guest uses a virtual console and an emulated virtio disk. No physical
interface is opened. The boot stage uses the retained Debian kernel, modular
virtio, ext4 and netfilter dependencies loaded directly from the initramfs.
For handset differences and measured results see the
[VM report](../../../../../docs/reports/S22PLUS_HONEYDISPATCH_VM_H0_2026-12-17.md).
