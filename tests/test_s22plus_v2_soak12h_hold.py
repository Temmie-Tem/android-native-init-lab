"""H0 regression tests for the SK02 execution hold. No device transport."""
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT/"workspace/public/src"
SOAK = SRC/"platform/soak12h"
PYROOT = ROOT/"workspace/private/outputs/s22plus-autoboot-rcs-p452-h0-20261021-1/guest-builder-2/base-root"
PYTHON = PYROOT/"usr/bin/python3.13"


def preflight_cases():
    from contextlib import nullcontext
    from unittest.mock import Mock, patch
    import importlib.util
    import platform

    # QEMU user-mode directory scans can truncate the large revalidation
    # directory. Load its files by exact path, with normal package semantics.
    class Direct:
        @staticmethod
        def find_spec(name, path=None, target=None):
            for item in path or sys.path:
                directory = Path(item)
                if not directory.is_relative_to(SRC):
                    continue
                stem = directory/name.split(".")[-1]
                source = stem.with_suffix(".py")
                if source.is_file():
                    return importlib.util.spec_from_file_location(name, source)
                if stem.is_dir():
                    if (stem/"__init__.py").is_file():
                        return importlib.util.spec_from_file_location(name, stem/"__init__.py")
                    spec = importlib.util.spec_from_loader(name, loader=None, is_package=True)
                    spec.submodule_search_locations = [str(stem)]
                    return spec

    sys.path[:0] = list(map(str, [SRC, SRC/"scripts/revalidation", SRC/"scripts/host_tools"]))
    sys.meta_path.insert(0, Direct)
    import s22plus_mainline_task_v1 as tasks
    import s22plus_mainline_m4_v1 as m4
    import s22plus_native_adapter_v3 as native
    from s22plus_native_records_v3 import Journal, publish
    from s22plus_v2_attended_registry import SOAK_SCHEMA, LINK02_SCHEMA

    case = unittest.TestCase()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        ready = root/"ready"
        ready.mkdir()
        task = dict(N=dict(schema=SOAK_SCHEMA), recovery_mode="attended", A={}, target={}, lane={})
        identity = publish(root/"task.json", task)
        health = dict(captures=[], boot_id_sha256="same")
        old = dict(debug_level="0x4f4c", battery_temp_decic=449, capture={}, boot_id_sha256="same")
        status = publish(ready/"ready.json", dict(schema="s22plus-mainline-ready-v1", task=identity,
                         host_boot="epoch", observed_ns=1, health=publish(ready/"health.json",health),
                         network_permissions=None, session_properties=publish(ready/"properties.json",old),
                         device_controls=0, partition_transfers=0))
        Journal(root/"journal").append("readiness-complete", result=status)
        request = dict(task=identity, N=task["N"], grant=publish(root/"fixture.json",dict(preapproval=status)))
        publish(root/"operation.json", dict(fixture=True))
        adapter = Mock(root=root, directory=root)
        adapter.original_android.return_value = nullcontext()
        adapter.configuration.return_value = task
        case.assertIn(SOAK_SCHEMA, [r.schema for r in m4.V2_ATTENDED])
        with (patch.object(tasks, "selected_profile"), patch.object(tasks, "host_ready",return_value=None),
              patch.object(tasks.profile, "backup_image",return_value=False),
              patch.object(tasks.registry, "preflight_candidate"), patch.object(native, "image_identity"),
              patch.object(tasks.target.lane, "revalidate_binding"),
              patch.object(tasks.target, "health_projection", return_value=health),
              patch.object(tasks.target, "session_projection", return_value=old)):
            tasks.validate_readiness(task,status,identity,fresh=False)
            for schema, temp, accepted in [(SOAK_SCHEMA,450,False), (SOAK_SCHEMA,449,True),
                                           (SOAK_SCHEMA,0,True), (SOAK_SCHEMA,-1,False),
                                           (LINK02_SCHEMA,450,True), (LINK02_SCHEMA,451,False)]:
                folder = root/(schema+str(temp))
                folder.mkdir()
                adapter.folder.return_value = folder
                props = dict(old,battery_temp_decic=temp)
                adapter.android.return_value.session_properties.return_value = props
                adapter.configuration.return_value = dict(task,N=dict(schema=schema))
                current = dict(request,N=dict(schema=schema))
                publish(folder/"health.json", health)
                publish(folder/"session-properties.json", props)
                if accepted:
                    tasks.preflight(adapter,current,Mock())
                else:
                    with case.assertRaisesRegex(ValueError, "last session health"):
                        tasks.preflight(adapter,current,Mock())
                case.assertEqual((folder/"complete.json").exists(), accepted)
    print(platform.machine(),"SK02 readiness 449 -> departure 450 denied; existing 450 accepted")


class Hold(unittest.TestCase):
    def test_same_boot_rise(self):
        subprocess.run([sys.executable,"-I","-B",__file__,"--preflight"],check=True,timeout=30)

    @unittest.skipUnless(PYTHON.is_file() and shutil.which("qemu-aarch64"), "retained ARM64 Python required")
    def test_arm64_preflight(self):
        self.assertEqual(hashlib.sha256(PYTHON.read_bytes()).hexdigest(),
                         "19f5e159357388b3062871c0109a525d9d01d8694ec11d79775d8443c1780740")
        result = subprocess.check_output(["qemu-aarch64","-L",PYROOT,PYTHON,"-I","-B","-S",
                                          __file__,"--preflight"],timeout=90)
        self.assertIn(b"aarch64 SK02 readiness 449 -> departure 450 denied",result)

    @unittest.skipUnless(shutil.which("aarch64-linux-gnu-gcc") and shutil.which("qemu-aarch64"),
                         "ARM64 toolchain required")
    def test_arm64_control_loss(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for name, src, start, end in (
                    ("guardian.inc","board_guard.inc","struct life {","static struct ram_witness sample_life"),
                    ("coordinator.inc","board_live.inc","static int within_limits(const struct meter *m,","static int sk02("),
                    ("stop.inc","board_live.inc","static _Noreturn void stop_armed","static int within_limits"),
                    ("wire.inc","radio_wire.inc","static unsigned char boot","static void radio_wire(")):
                raw = (SOAK/src).read_text()
                (folder/name).write_text(raw[raw.index(start):raw.index(end)])
            # Use the board renderer and the STA1 implementation. Replace
            # only the actual network I/O with memory buffers.
            code = ("import sys;sys.path.insert(0,sys.argv[1]);import build_board;"
                    "print(build_board.endpoint())")
            endpoint = subprocess.check_output([sys.executable,"-I","-B","-c",code,SOAK],text=True)
            (folder/"endpoint.inc").write_text(endpoint[endpoint.index("struct header {"):])
            mac = (SRC/"mainline/s22plus_wdt_h0/handset/phase_peer.h").read_text()
            (folder/"mac.inc").write_text(mac[mac.index("static void apt_mac("):mac.index("static int apt_call_observed")])
            coordinator = (SOAK/"board_live.inc").read_text()
            start = coordinator.index("    for (;;) {", coordinator.index("    int result=70;"))
            # Replace only the next sleep, retaining all stop branches and
            # the entire cleanup tail under the same descriptor counters.
            tick = coordinator[start:coordinator.index("\n}", start)]
            sleep = "if (clock_nanosleep(CLOCK_BOOTTIME,TIMER_ABSTIME,&ts,NULL)) break;"
            self.assertEqual(tick.count(sleep), 1)
            (folder/"tick.inc").write_text(tick.replace(sleep, "(void)ts; return 1;"))
            exe = folder/"interlocks"
            source = Path(__file__).with_name("s22plus_v2_soak12h_interlocks.c")
            subprocess.run(["aarch64-linux-gnu-gcc","-std=gnu11","-O2","-static","-Wall","-Werror",
                            "-I",folder,"-I",SOAK,"-I",SRC/"native-init",source,SOAK/"meter.c","-o",exe],
                           check=True,timeout=30)
            self.assertIn(b"ARM aarch64",subprocess.check_output(["file",exe]))
            output = subprocess.check_output(["qemu-aarch64",exe],cwd=tmp,timeout=10)
            self.assertIn(b"170000 through cleanup: writes=0 ioctls=0 closes=0 pings=0 armed=1", output)
            self.assertIn(b"late H 169995 and U 410055: stopped, armed, no descriptor activity",output)
            print(output.decode().strip())


if __name__ == "__main__":
    if sys.argv[1:] == ["--preflight"]:
        preflight_cases()
    else:
        unittest.main()
