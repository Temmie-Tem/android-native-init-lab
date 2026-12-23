"""PC OpenSSH tests. Only virtio serial to the isolated virtual USB host."""
import json
import os
import re
import subprocess as sp
import tempfile


def checks(d, o):
    keys = d / "keys"
    outcomes = {}
    env = dict(os.environ, LC_ALL="C", SSH_ASKPASS_REQUIRE="never")
    env.pop("SSH_AUTH_SOCK", None)

    def invoke(number, name, command, *, method="publickey", identity=keys/"client",
               pin=keys/"known_hosts", pty=False, stdin=b""):
        opts = ["ssh", "-F", "/dev/null", "-v", "-tt" if pty else "-T",
                "-o", "ProxyCommand=nc -U ch%d" % number, "-o", "HostKeyAlias=y2q-ram",
                "-o", "UserKnownHostsFile=" + str(pin), "-o", "GlobalKnownHostsFile=/dev/null",
                "-o", "StrictHostKeyChecking=yes", "-o", "UpdateHostKeys=no",
                "-o", "IdentitiesOnly=yes", "-o", "IdentityAgent=none", "-o", "BatchMode=yes",
                "-o", "ConnectTimeout=10", "-o", "ConnectionAttempts=1", "-o", "ClearAllForwardings=yes",
                "-o", "PreferredAuthentications=" + method, "-i", str(identity), "lab@y2q-ram"]
        if command:
            opts.append(command)
        with (o / (name+".out")).open("wb") as out, (o / (name+".err")).open("wb") as err:
            # Closing the local pipe immediately sends EOF to the allocated
            # terminal and can hang up the shell before its command completes.
            with sp.Popen(opts, stdin=sp.PIPE, cwd=o, env=env, stdout=out, stderr=err) as proc:
                try:
                    if stdin:
                        proc.stdin.write(stdin)
                        proc.stdin.flush()
                    if not pty:
                        proc.stdin.close()
                    proc.wait(timeout=30)
                finally:
                    if proc.poll() is None:
                        proc.kill()
                        proc.wait(timeout=5)
        outcomes[name] = proc.returncode
        return proc.returncode, (o / (name+".out")).read_bytes(), (o / (name+".err")).read_bytes()

    cmd = """set -ex
test "$(id -u)" = 1000
test ! -r /etc/host
test ! -w /dev/kmsg
test ! -w /dev/i2c-0
test ! -e /proc/net/if_inet6
test ! -e /sys/block/sda
for p in /proc/cpuinfo /proc/meminfo /proc/interrupts /sys/devices/system/cpu/online /proc/uptime; do
    test "$(wc -c < "$p")" -gt 0
done
for p in /sys/class/thermal/thermal_zone*/temp; do
    if test -r "$p"; then cat "$p" >/dev/null; fi
done
test "$(dmesg | wc -c)" -gt 0
test "$(head -n 2 /dev/kmsg | wc -l)" = 2
echo y2q-health
exit 37"""
    rc, out, err = invoke(1, "health", cmd)
    assert rc == 37 and out == b"y2q-health\n" and b'using "publickey"' in err
    with tempfile.TemporaryDirectory(dir=d/"tmp") as tmp:
        wrong = tmp + "/negative"
        sp.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "", "-f", wrong], check=True)
        rc, out, err = invoke(2, "wrong", "echo BAD", identity=wrong)
        assert rc == 255 and not out and b"Offering public key" in err and b"Permission denied (publickey)" in err
        rc, out, err = invoke(3, "password", "echo BAD", method="password")
        methods = re.findall(rb"Authentications that can continue: ([^\r\n]+)", err)
        assert methods == [b"publickey"] and rc == 255 and not out and b"Permission denied (publickey)" in err
        mismatch = o/"wrong-known"
        mismatch.write_bytes(b"y2q-ram " + (keys/"client.pub").read_bytes())
        rc, out, err = invoke(4, "wrong-server", "echo BAD", pin=mismatch)
        assert rc == 255 and not out and b"Host key verification failed" in err
    rc, out, _ = invoke(5, "interactive", None, pty=True, stdin=b"test -t 0 && test -t 1 && echo shell-$(id -u)\nexit 23\n")
    assert rc == 23 and b"shell-1000" in out
    rc, out, _ = invoke(6, "network", "cat /proc/net/tcp; echo UDP; cat /proc/net/udp; echo ROUTES; cat /proc/net/route")
    data, route = out.split(b"ROUTES\n")
    tcp, udp = data.split(b"UDP\n")
    assert len(udp.splitlines()) == 1 and b"local_address" in udp and b"local_address" in tcp
    listen = [l.split()[1] for l in tcp.splitlines()[1:] if l.split()[3] == b"0A"]
    ip = dict(l.split("=") for l in (d/"link.env").read_text().splitlines())["DEVICE_IP"]
    addr = bytes(map(int, ip.split(".")))[::-1].hex().upper().encode()
    assert rc == 0 and listen == [addr+b":0016"]
    rows = [l.split() for l in route.splitlines()[1:]]
    assert len(rows) == 1 and rows[0][1] != b"00000000" and rows[0][0] == b"usb0" and rows[0][2] == b"00000000" and rows[0][7] == b"FCFFFFFF"
    previous = os.getcwd()
    try:
        os.chdir(o)
        outcomes["password_explicit"] = password_request(keys)
    finally:
        os.chdir(previous)
    (o / "checks.json").write_text(json.dumps(outcomes)+"\n")


def password_request(keys):
    """Send one explicit negative password request to the pinned local VM.
    OpenSSH alone declines to send it when the server advertises only publickey.
    """
    import base64
    import ctypes as ct
    import socket
    lib = ct.CDLL("libssh2.so.1")
    ptr, num, buf = ct.c_void_p, ct.c_int, ct.c_char_p

    def fn(name, result, *args):
        f = getattr(lib, "libssh2_" + name)
        f.argtypes, f.restype = args, result
        return f

    assert fn("init", num, num)(0) == 0
    session = fn("session_init_ex", ptr, ptr, ptr, ptr, ptr)(None, None, None, None)
    assert session
    with socket.socket(socket.AF_UNIX) as sock:
        try:
            sock.connect("ch7")
            fn("session_set_timeout", None, ptr, ct.c_long)(session, 12000)
            assert fn("session_handshake", num, ptr, num)(session, sock.fileno()) == 0
            length = ct.c_size_t()
            host = fn("session_hostkey", ptr, ptr, ptr, ptr)(session, ct.byref(length), None)
            expected = base64.b64decode((keys/"known_hosts").read_bytes().split()[2], validate=True)
            assert host and length.value == len(expected) and ct.string_at(host, length.value) == expected
            password = b"vm-negative-control"
            rc = fn("userauth_password_ex", num, ptr, buf, ct.c_uint, buf, ct.c_uint, ptr)(
                session, b"lab", 3, password, len(password), None)
            assert rc == -18 and fn("userauth_authenticated", num, ptr)(session) == 0, rc
            return rc
        finally:
            fn("session_free", num, ptr)(session)
            fn("exit", None)()
