"""Exercise the packaged PID 1 with the pinned, nonshipping USB/PCI/PON model."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess as sp
import sys

HERE = Path(__file__).resolve().parent
Y = HERE.parents[1]
sys.path.insert(0, str(Y / "usb-mux"))
from verify_return import PON, verify, usb, power
from verify import reader

SLOTS = {"no-udc": 1, "no-clock": 16, "bad-id": 4, "wet": 32, "busy": 8,
         "bad-echo": 8, "slow-stage": 11, "lost-strobe": 11, "write-echo": 11,
         "readback-open": 13, "unknown": 10, "no-enumeration": 20,
         "always-usb": 25, "fresh-usb": 25, "hang-bus": 0}
EXTRA = ["run4", "wrong", "ones", "zero", "no-link", "worker-hang", "late-trigger",
         "late-link", "gen2", "wide", "drop", "no-supplier", "phy-fail", "atu-fail",
         "reset-fail", "off-fail", "no-udc", "hang-bus", "sid-busy", "qmp-off-fail",
         "qmp-reset-fail", "rc-off-fail", "late-usb"]
CASES = [*verify.CASES, *EXTRA]


def relay(exp):
    # Read-only host. Run after /init mounts devtmpfs, never as a wrapper of PID 1.
    source = (Y / "acm-nonce-vm-host.c").read_bytes()
    assert hashlib.sha256(source).hexdigest() == "d91d2bed3d5f9ef8b93fa9a05f9cfbf0a13b5bbd9f4dc5bed8db5fd9eac2d854"
    text = source.decode().split("    int console =")[0].replace("i < 160", "i < 320") + r'''
    raw_mode(fd);
    for (int i = 0; i < 3; ++i) {
        struct pollfd p = { .fd = fd, .events = POLLIN };
        if (poll(&p, 1, 140000) != 1) fail("timeout");
        unsigned char buf[512];
        ssize_t n = read(fd, buf, sizeof buf);
        if (n <= 0) fail("read");
        char hex[sizeof(buf)*2+1];
        for (ssize_t j = 0; j < n; ++j) snprintf(hex+2*j, 3, "%02x", buf[j]);
        dprintf(2, "H0_USB_RX %s\n", hex);
    }
}
int main(void) {
    int log = open("/dev/ttyAMA0", O_WRONLY | O_NOCTTY);
    if (log < 0 || dup2(log, 2) < 0) return 1;
    relay();
    return 0;
}
'''
    src = exp / "relay.c"
    src.write_text(text)
    host = exp / "lab-host"
    sp.run(["aarch64-linux-gnu-gcc", "-static", "-Os", "-Wall", "-Wextra", "-Werror",
            "-o", host, src], check=True, timeout=20)
    manifest = exp / "relay.list"
    manifest.write_text(f"file /lab-host {host} 0755 0 0\n")
    data = sp.check_output([exp/"reference/gen_init_cpio", "-t", "0", manifest], timeout=5)
    (exp / "fixture.gz").write_bytes((exp/"candidate/initrd.gz").read_bytes() + gzip.compress(data, mtime=0))


def run(exp, case, out):
    out.mkdir()
    dt = usb.fixture(out, anchor=case != "no-anchor")
    loads = power.setup(dt, out, "provider-ready")

    def put(*args):
        sp.run(["fdtput", *args], check=True, timeout=5)

    put("-ts", dt, "/", "compatible", "samsung,y2q", "lab,y2q-download", "linux,dummy-virt")
    for flag in ("cable-fixed", case, "y2q-id"):
        put(dt, "/", "lab," + flag)
    if verify.CASES.get(case, verify.CASES["routed"])[3] and case not in ("hang-bus", "no-udc"):
        put(dt, "/", "lab,observe-acm")
    if case != "no-clock":
        put(dt, power.SE, "lab,adapter")
    put(dt, power.RSC, "lab,tcs-completion")
    node = ""
    for part in PON.split("/")[1:]:
        node += "/" + part
        put("-pc", dt, node)
        put("-ts", dt, node, "compatible", "qcom,pm8998-pon" if node == PON else "simple-bus")
    put("-tx", dt, PON, "reg", "800")
    for n, compat, ph in (("/wlan", "regulator-fixed", "731"),
                          ("/qmp", "qcom,sm8250-qmp-gen3x1-pcie-phy", "732"),
                          ("/rc", "qcom,pcie-sm8250", "733")):
        put("-pc", dt, n)
        put("-ts", dt, n, "compatible", compat)
        put("-tx", dt, n, "phandle", ph)
        put(dt, n, "samsung,y2q-late")
    put("-ts", dt, "/wlan", "regulator-name", "y2q-wlan-enable")
    put("-tx", dt, "/qmp", "#phy-cells", "0")
    put("-tx", dt, "/rc", "phys", "732")
    put("-tx", dt, "/rc", "wlan-enable-supply", "731")
    put(dt, "/rc", "samsung,y2q-rc0-id-only")
    cmd = ["timeout", "-k", "3", "65", *usb.vm.qemu(), "-no-reboot",
           "-icount", "shift=1,sleep=off", "-serial", "file:" + str(out/"serial.log"),
           "-kernel", exp/"usb-model-kernel/arch/arm64/boot/Image", "-dtb", dt,
           "-initrd", exp/"fixture.gz", "-append", verify.APPEND + " printk.time=1"]
    for path, addr in loads + [(usb.REFERENCE/"seed.ram", usb.vm.BASE-usb.vm.GUARD)]:
        cmd += ["-device", f"loader,file={path},addr={addr:#x},force-raw=on"]
    with (out/"qemu.log").open("wb") as err:
        sp.run(cmd, stdin=sp.DEVNULL, stdout=err, stderr=err, env=usb.vm.ENV, check=True)


def check(out, case, pair):
    log = (out / "serial.log").read_bytes()
    assert not any(x in log for x in (b"Kernel panic", b"H0_ERROR", b"WARNING:",
                                      b"Y2Q_MAIL unexpected", b"Oops:"))
    slot = SLOTS.get(case, 21)
    goal = 150 + 6 * slot
    assert log.count(b"Y2Q_MODEL write ") == log.count(b"Y2Q_MODEL write 88f 2b") == 1
    assert log.count(b"Restarting system") == 1
    times = []
    for mark in (b"Y2Q_MODEL write", b"Restarting system"):
        match, = re.findall(rb"\[\s*([\d.]+)\][^\n]*" + mark, log)
        times.append(float(match))
        assert goal <= times[-1] < goal + .1, (case, times, goal)
    assert log.index(b"stage=ARMED") < log.index(b"Y2Q_MODEL write")
    assert (b"UDC_NOT_PRESENT" in log) == (case == "no-udc")
    assert (b"Y2Q_CABLE" in log) == (case != "no-udc")
    if case in ("hang-bus", "no-udc"):
        tx, reads, acm = 0, 0, False
    else:
        outcome, tx, reads, acm = verify.CASES.get(case, verify.CASES["routed"])
    for op, count in ((b"stage 5", reads), (b"trigger 5", reads),
                      (b"stage 6", int(tx >= 1)), (b"trigger 6", int(tx >= 3))):
        assert log.count(b"Y2Q_MAIL " + op) == count, (case, op)
    trace = re.findall(rb"RC_FIX (\w+)", log)
    frames = [bytes.fromhex(f.decode()) for f in re.findall(rb"H0_USB_RX ([0-9a-f]+)", log)]
    assert bool(frames) == acm
    if not acm:
        assert not trace
    else:
        # One tty read can contain two short, identical refusals.
        assert len(frames) == 3 and all(0 < len(f) <= 512 and f.endswith(b"\n") for f in frames)
        records = [line for frame in frames for line in frame.splitlines(keepends=True)]
        assert len(set(records)) == 1
        line = records[0]
        nonce = pair["nonce"].encode()
        attrs = re.findall(rb"H0_ATTR ([a-z]+)=([^\r\n]+)", log)
        assert len(attrs) == 3 and dict(attrs) == {
            b"serial": b"y2q-" + nonce, b"product": b"S20+ y2q mainline witness", b"speed": b"480"}
        prefix = b"S20PLUS_Y2Q_MAINLINE_V1 id=" + nonce + b" pid=1 "
        assert len(line) <= 512 and line.endswith(b"\n") and line.count(b"\n") == 1
        assert line.startswith(prefix)
        match = re.fullmatch(prefix + rb"timer=1 status=([a-f0-9]{10}) first=([a-f0-9]{3}) "
                             rb"route=([a-f0-9]{16}) Y2Q_RC0 ([^\n]+)\n", line)
        assert match and match[1] == (b"81b108005d" if case == "run4" else b"82b1098100")
        assert match[2] == (b"009" if case == "always-usb" else b"03f")
        if case == "run4":
            assert match[3] == b"080b013f053f0109"
        obs = reader.observation(bytes.fromhex(match[3].decode()))
        assert obs["stage"] == "finished" and obs["outcome"] == outcome
        assert obs["write_at_sample"] == reader.WRITES[tx]
        result = match[4]
        if case in ("write-echo", "readback-open"):
            assert not trace and result == b"skip=mux"
        elif case == "late-trigger":
            assert trace == [b"trigger"] and result == b"trigger=-110"
        elif case == "late-usb":
            assert not trace and result == b"skip=late"
        else:
            assert log.index(b"stage=ARMED") < log.index(b"Y2Q_CABLE") < log.index(b"RC_FIX trigger")
            start = b"trigger supplier assert on init phy root release ltssm wait".split()
            stop = b"assert phy_off deinit off sleep".split()
            config = [b"cfg", b"read", b"unmap"]
            if case == "worker-hang":
                assert trace == start and result.startswith(b"pending ") and result.endswith(b" ltssm=0")
            else:
                assert result.startswith(b"done ")
                fields = result.split()[1:]
                values = {k: int(v) for k, v in (item.split(b"=") for item in fields)}
                assert len(values) == len(fields) and fields[-1].startswith(b"end=")
                errors = {"wrong": -19, "ones": -5, "zero": -5, "no-link": -110,
                          "late-link": -110, "gen2": -67, "wide": -67, "drop": -67,
                          "phy-fail": -110, "atu-fail": -5, "reset-fail": -5,
                          "off-fail": -5, "qmp-reset-fail": -5, "qmp-off-fail": -5,
                          "rc-off-fail": -5, "sid-busy": -5, "no-supplier": -19}
                assert values[b"end"] == errors.get(case, 0)
                if case == "no-supplier":
                    expected = start[:2]
                elif case == "phy-fail":
                    expected = start[:6] + stop[2:]
                elif case == "sid-busy":
                    expected = start[:6] + stop
                elif case in ("no-link", "late-link", "gen2", "wide"):
                    expected = start + stop
                elif case in ("drop", "atu-fail"):
                    expected = start + [b"cfg", b"unmap"] + stop
                else:
                    expected = start + config + stop
                    assert values[b"gen"] == values[b"width"] == values[b"reads"] == 1
                    assert (values[b"device"] << 16 | values[b"vendor"]) == {
                        "wrong": 0x447614e4, "ones": 0xffffffff, "zero": 0}.get(case, 0x447514e4)
                    assert values[b"id"] == (errors[case] if case in ("wrong", "ones", "zero") else 0)
                assert trace == expected, case
                assert values.get(b"reads", 0) == trace.count(b"read")
                if not values[b"end"]:
                    for key in b"wl_bind qmp rc resources assert wlan clocks phy host root release ltssm link cfg0 id reset qmp_rst qmp_off phy_off rc_off wlan_off sleep exit pm_put".split():
                        assert values[key] == 0
                for failure, key in (("reset-fail", b"reset"), ("qmp-reset-fail", b"qmp_rst"),
                                     ("qmp-off-fail", b"qmp_off"), ("off-fail", b"wlan_off"),
                                     ("rc-off-fail", b"rc_off")):
                    if case == failure:
                        assert values[key] == -5
    summary = dict(case=case, slot=slot, pon=times[0], restart=times[1],
                   line_bytes=len(line) if frames else 0, first_read=len(frames[0]) if frames else 0, reads=trace.count(b"read"))
    (out/"summary.json").write_text(json.dumps(summary) + "\n")
    print(case, slot, times[1], summary["line_bytes"], summary["reads"], flush=True)


def main():
    os.umask(0o077)
    exp = Path(sys.argv[1]).resolve(strict=True)
    if exp.parent != Y.parents[3] / "private/analysis":
        raise ValueError("private analysis directory required")
    pair, _ = verify.boot.verify_package(exp)
    relay(exp)
    for case in sys.argv[2:] or CASES:
        assert case in CASES
        out = exp / ("vm-" + case)
        run(exp, case, out)
        check(out, case, pair)


if __name__ == "__main__":
    main()
