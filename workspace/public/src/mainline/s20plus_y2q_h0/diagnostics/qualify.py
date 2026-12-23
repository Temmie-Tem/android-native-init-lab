"""Only private QEMU sockets, no host NIC. Run with SSH pointing to the retained build."""
import json
import re
import subprocess
import sys
from package import d, here, ssh, local_adapter, origin, reference, audit, ref

cases = ["success", "skip", "absent", "stall"]


def handoff():
    # Use the base's timed wrapper. Keep its output under this worktree.
    wrapper = local_adapter(here.parent/"usb-ssh/handoff.py",
        "c7985399673f836e43cd73c492d0b791aaa84cf36926bb5064dc7db0c48d26b5", [
        ("    script = d /", """    change("d=stage.parent/", "d=Path("+repr(str(BASE.parent))+")/")
    script = d /""")], {})
    wrapper.run(d, "slots", [])
    rows = json.loads((d/"slots/cases.json").read_text())
    assert len(rows) == 97 and sum(r["unflatten_returned"] for r in rows) == 74


def guest(case, label):
    sys.path.insert(0, str(here.parent))
    import build_tlmm_flush_h0 as prior
    import importlib.util
    helper = origin/"analysis/s20plus-y2q-pid1-next-20261127/elf-review/verify-retained-pair.py"
    ssh.read(helper, "b10b221169b34de13e4d8ea35c2a9db9a3f210d734e6c8b4d697a2d64891f7d3")
    spec = importlib.util.spec_from_file_location("virt_fixture", helper)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    import types
    bridge = types.ModuleType("verify_tlmm_flush_h0")
    bridge.vm = mod
    bridge.REFERENCE = origin/"analysis/s20plus-y2q-consolidated-20261127/qemu-review/deployed-ordered"
    sys.modules[bridge.__name__] = bridge
    prior.EXP = ref(prior.EXP)
    vm = local_adapter(here.parent/"usb-ssh/vm.py",
        "057984907c46607018612a01f3afff97acb178cc3b075257fe4fd9f3a710fccd",
        [('cmd += ["-device", "virtio-serial-device"]',
          'cmd += ["-icount", "shift=2,sleep=off", "-device", "virtio-serial-device"]')]
        if label.startswith("fast-") else [], {})
    import login
    fixture = vm.fixture

    def setup(o, role):
        dt, loads = fixture(o, role)
        if case != "success":
            subprocess.run(["fdtput", dt, "/", "lab,diag-"+case], check=True)
        return dt, loads

    def checks(directory, o):
        keys = reference/"keys"

        def run(slot, cmd, name):
            args = ["ssh", "-T", "-F", "/dev/null", "-o", f"ProxyCommand=nc -U ch{slot}",
                    "-o", "HostKeyAlias=y2q-ram", "-o", "UserKnownHostsFile="+str(keys/"known_hosts"),
                    "-o", "GlobalKnownHostsFile=/dev/null", "-o", "StrictHostKeyChecking=yes",
                    "-o", "UpdateHostKeys=no", "-o", "IdentitiesOnly=yes", "-o", "IdentityAgent=none",
                    "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", "-o", "ClearAllForwardings=yes",
                    "-o", "PreferredAuthentications=publickey", "-i", keys/"client", "lab@y2q-ram", cmd]
            result = subprocess.run(args, cwd=o, capture_output=True, timeout=35)
            (o/(name+".out")).write_bytes(result.stdout)
            (o/(name+".err")).write_bytes(result.stderr)
            assert result.returncode == 0, (name, result.returncode)
            return result.stdout

        # Early read must neither admit nor consume the final sample.
        assert run(1, "test ! -r /etc/host && test ! -w /proc/y2q/charger && test ! -r /dev/i2c-0 && "
                   "test ! -e /dev/mem && cat /proc/y2q/charger", "early") == b"deferred until other groups attempted\n"
        safe = run(2, (here/"ordinary.sh").read_text(), "ordinary")
        last = run(3, (here/"last.sh").read_text(), "last")
        assert run(4, (here/"last.sh").read_text(), "cached") == last
        assert run(5, "id -u && echo survived", "after") == b"1000\nsurvived\n"
        (o/"ssh-complete").write_text("5 pinned sessions\n")

    vm.fixture = setup
    login.checks = checks
    o = d/label
    vm.test(d, o, "login")
    verify(case, o)


def verify(case, o):
    log = (o/"console.log").read_bytes()
    safe = (o/"ordinary.out").read_bytes()
    last = (o/"last.out").read_bytes()
    assert (o/"ssh-complete").is_file()
    groups = b"memory watchdog pmic thermal cpu display pcie ufs charger".split()
    assert re.findall(rb"y2q-diag begin (\w+)", log) == groups
    for key in (b"WARNING:", b"BUG:", b"Call trace:", b"Unhandled fault"):
        assert key not in log
    for key in (b"root iomem", b"memblock memory", b"memblock reserved", b"DT reserved-memory",
                b"APSS en=0", b"PM8150 matched", b"poff=2", b"nominal_kHz=768000 table_mV=750",
                b"skip DISPCC", b"skip RC0 link", b"ufs_phy_gdsc="):
        assert key in safe, key
    assert re.search(rb"[1-9a-f][0-9a-f]+-[1-9a-f][0-9a-f]+ : System RAM", safe)
    assert b"iomem error" not in safe and b"overflow" not in safe
    if case == "stall":
        assert b"pending thermal no retry" in safe and b"y2q-diag stalled thermal" in log
    else:
        assert b"TM0 ready=8" in safe and safe.count(b"raw=") == 25 and b"mC=-500" in safe and b"mC=37500" in safe
    if case == "absent":
        assert b"absent or failed MAX read" in last and b"cell_uV" not in last
    else:
        assert b"cell_uV=4000000 gauge_cached_mC=25000 gauge_uA_5mohm=-10000" in last
        assert b"wired_limit_mA=400 cv_mV=4350" in last
        assert b"input_uA=350000" in last and b"chg_bit=1" in last
    if case == "skip":
        assert b"skip UFS power" in safe and b"before HCI" not in log and b"HCI " not in safe
    else:
        assert b"HCI VER=300" in safe and b"HCI IS=400" in safe and b"HCI UTRLRSR=1" in safe
    result = json.loads((o/"result.json").read_text())
    assert result["restart"] and abs(result["pon_s"]-552) < .5
    print(case, "checks passed", flush=True)


if __name__ == "__main__":
    action = sys.argv[1]
    if action == "slots":
        audit()
        handoff()
    else:
        assert action in cases and re.fullmatch("[a-z0-9-]+", sys.argv[2])
        guest(action, sys.argv[2])
