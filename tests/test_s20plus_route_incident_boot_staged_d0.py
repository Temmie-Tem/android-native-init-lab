"""Device-free tests; the integration fixture uses the retained IYC2 shell and toybox."""
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"workspace/public/src/scripts/revalidation"))
import s20plus_g986n_route_incident_boot_d0 as prior
import s20plus_g986n_route_incident_boot_staged_d0 as staged

FULL = b"".join(f"S{i:02d}\n".encode() for i in range(len(staged.STAGES)))
ANDROID = ROOT/"workspace/private/work/s20plus-twrp-y2q-h0-20260831/ramdisk-stock-iyc2/system"
FIXTURE_BOOT = "12345678-1234-5678-abcd-0123456789ab"


class CaptureTests(unittest.TestCase):
    def test_wire(self):
        self.assertLessEqual(len(FULL+b"BOOT_DIFFERENT\n"),256)
        for word,match in [(b"BOOT_MATCH\n",True),(b"BOOT_DIFFERENT\n",False)]:
            self.assertIs(staged.decode("completed",0,FULL+word,b"")["current_boot_match"],match)
        for reason,rc,out,err in [
                ("completed",1,FULL+b"BOOT_MATCH\n",b""),("timeout",0,FULL+b"BOOT_MATCH\n",b""),
                ("completed",0,b"S00\nS02\n"+FULL+b"BOOT_MATCH\n",b""),
                ("completed",0,FULL+b"BOOT_MATCH\n",b"unexpected"),
                ("completed",0,FULL+b"BOOT_MATCH\nextra",b"")]:
            self.assertIsNone(staged.decode(reason,rc,out,err)["current_boot_match"])
        for i,stage in enumerate(staged.STAGES):
            with self.subTest(stage=stage):
                data=FULL[:(i+1)*4]+b"S"
                self.assertEqual(staged.decode("timeout",None,data,b"")["last_device_stage_entered"],stage)

    def test_owner_failure_attribution(self):
        for case in ("wrong-boot","root-failure","root-timeout","post-root-change","match","different"):
            with self.subTest(case=case),tempfile.TemporaryDirectory() as tmp,ExitStack() as stack:
                def mock(obj,key,**kwargs):
                    return stack.enter_context(patch.object(obj,key,**kwargs))
                o=staged.owner
                store=Path(tmp)
                mock(o,"STORE",new=store)
                mock(o,"admit",return_value="unit")
                sha=staged.io.sha
                h={"serial_sha256":sha(b"serial"),"topology_sha256":sha(b"path"),"boot_id_sha256":sha(FIXTURE_BOOT.encode())}
                mock(staged.io,"checked",return_value=json.dumps({"health":h}).encode())
                api=staged.health
                target={"serial":"serial"}
                mock(api,"parse_inventory",return_value=(target,));mock(api,"select_exact_target",return_value=target)
                mock(api,"_decode_inventory",return_value="");mock(api,"_parse_devpath",return_value="path")
                mock(api,"_validate_snapshot_binding");mock(api,"_validate_devpath_binding")
                mock(api.base,"sanitized_inventory",return_value="fixed");mock(api.base,"tool_receipt",return_value={})
                mock(api,"_validate_adb_receipt",return_value={"path":"fixture-adb"})
                mock(api.base,"bounded_command",return_value=(0,b"",b""))
                snapshots=[{"boot_id":"other" if case=="wrong-boot" else FIXTURE_BOOT},
                           {"boot_id":"other" if case=="post-root-change" else FIXTURE_BOOT}]
                mock(api,"parse_public_snapshot",side_effect=snapshots)
                idx=staged.STAGES.index("held-device-number")
                def dispatch(argv,seconds,cap):
                    self.assertTrue((store/"read-intent.json").is_file())
                    self.assertEqual((seconds,cap),(30,256))
                    self.assertEqual(argv[1:6],["-s","serial","shell","su","-c"])
                    if case=="root-failure": return "completed",1,FULL[:(idx+1)*4],b"arbitrary private error"
                    if case=="root-timeout": return "timeout",None,FULL[:(idx+1)*4]+b"S",b""
                    return "completed",0,FULL+(b"BOOT_DIFFERENT\n" if case=="different" else b"BOOT_MATCH\n"),b""
                calls=mock(staged.io,"root_capture",side_effect=dispatch)
                now=int(time.time());ticket=dict(subject="unit",issued=now,expires=now+900,nonce="unit")
                if case in ("match","different"):
                    answer=staged.collect(ticket)
                    self.assertIs(answer["current_boot_match"],case=="match")
                    self.assertFalse(answer["historical_transfer_proved"] or answer["guard_released"])
                else:
                    with self.assertRaises(ValueError): staged.collect(ticket)
                    record,=store.glob("failure-*.json");v=json.loads(record.read_bytes())
                    self.assertIsNone(v["current_boot_match"])
                    self.assertEqual(v["host_phase"],{"wrong-boot":"initial-snapshot","root-failure":"root-capture",
                                     "root-timeout":"root-capture","post-root-change":"return-snapshot"}[case])
                    if case.startswith("root-"):
                        self.assertEqual(v["last_device_stage_entered"],"held-device-number")
                        self.assertNotIn(b"arbitrary private error",(store/"capture.json").read_bytes())
                self.assertEqual(calls.call_count,int(case!="wrong-boot"))
                if calls.called:
                    with self.assertRaises(FileExistsError): o.publish("read-intent.json",ticket)


@unittest.skipUnless(ANDROID.is_dir() and shutil.which("bwrap") and shutil.which("qemu-aarch64"),
                     "requires retained Android and host user-mode ARM64 tools")
class AndroidShellFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(dir=ROOT/"workspace/private/tmp")
        cls.addClassCleanup(cls.temp.cleanup)
        d=cls.dir=Path(cls.temp.name)
        def sha(path):
            return hashlib.sha256(path.read_bytes()).hexdigest()
        assert sha(ANDROID/"bin/sh")=="617e248eb59aef8686884d931e17a354dd6b2b3430285c4da642d16a15285625"
        assert sha(ANDROID/"bin/toybox")=="320568f020278642b915c3fc9162105590a6a2e64d789b631b53e0df75303026"
        p=json.loads(prior.PAIR.read_bytes())["archives"]["rollback"]
        ap=Path(p["ap"]["path"])
        assert sha(ap)==prior.AP
        with tarfile.open(ap,"r:") as tar:
            member,=tar.getmembers()
            assert member.isfile() and member.name=="boot.img.lz4"
            image=subprocess.check_output(["lz4","-dc"],input=tar.extractfile(member).read())
        assert len(image)==67108864 and hashlib.sha256(image).hexdigest()==prior.EXPECTED
        (d/"original").write_bytes(image)
        with (d/"different").open("wb") as f: f.truncate(len(image))
        (d/"boot-id").write_text(FIXTURE_BOOT+"\n")
        sysfs=d/"sysfs";sysfs.mkdir()
        for name,value in {"dev":"259:7","partition":"23","size":"131072",
                           "uevent":"PARTNAME=boot\nDEVNAME=sda23\nDEVTYPE=partition"}.items():
            (sysfs/name).write_text(value+"\n")
        prop=d/"getprop"
        prop.write_text("#!/system/bin/sh\ncase \"$1\" in\n"+
                        "\n".join(k+") echo "+v+";;" for k,v in [
                        ("ro.product.model","SM-G986N"),("ro.product.device","y2q"),
                        ("ro.product.name","y2qksx"),("ro.build.version.incremental","G986NKSS8IYC2"),
                        ("sys.boot_completed","1")])+"\nesac\n")
        prop.chmod(0o700)

    def invoke(self, script, image="original", change=None):
        d=self.dir
        # Model only the phone identity, sysfs/block geometry and regular-file type.
        # Keep the actual Android command substitution, fd-open/stat/hash and predicates.
        health_stdout=shlex.quote(staged.health.EXPECTED_ROOT_STDOUT.decode().rstrip("\n"))
        script=script.replace(staged.health.ROOT_READ_SCRIPT, "printf '%s\\n' "+health_stdout+"\n")
        script=script.replace("/proc/sys/kernel/random/boot_id","/fixture/boot-id").replace(staged.io.ZERO_BOOT,FIXTURE_BOOT)
        script=script.replace("test -b ", "test -f ").replace(" = 103:7"," = 0:0")
        script=script.replace("/system/bin/getprop ","/fixture/getprop ")
        if change:
            before,after=change
            self.assertIn(before,script)
            script=script.replace(before,after,1)
        cmd=["bwrap","--unshare-net","--ro-bind","/usr","/usr","--symlink","usr/lib","/lib",
             "--symlink","usr/lib64","/lib64","--ro-bind",ANDROID,"/system","--proc","/proc","--dev","/dev",
             "--tmpfs","/tmp","--ro-bind",d,"/fixture","--dir","/dev/block/bootdevice/by-name",
             "--ro-bind",d/image,"/dev/block/sda23","--symlink","/dev/block/sda23","/dev/block/bootdevice/by-name/boot",
             "--dir","/sys/dev/block","--ro-bind",d/"sysfs","/sys/partition-fixture",
             "--symlink","/sys/partition-fixture","/sys/dev/block/259:7","--chdir","/tmp","--",
             "/usr/bin/qemu-aarch64","/system/bin/sh","-c",script]
        return subprocess.run(cmd,capture_output=True,timeout=30)

    def test_v1_reproduces_physical_capture(self):
        result=self.invoke(prior.template())
        receipt=json.loads((staged.old_store/"capture.json").read_bytes())
        self.assertEqual((result.returncode,len(result.stdout),len(result.stderr)),(1,0,51))
        self.assertEqual(result.returncode,receipt["rc"])
        for name in ("stdout","stderr"):
            raw=getattr(result,name)
            self.assertEqual(hashlib.sha256(raw).hexdigest(),receipt[name+"_sha256"])
            self.assertEqual(len(raw),receipt[name+"_size"])

    def test_match_and_difference(self):
        for image,expected in (("original",True),("different",False)):
            with self.subTest(image=image):
                r=self.invoke(staged.template(),image)
                self.assertEqual(r.stderr,b"")
                self.assertEqual(staged.decode("completed",r.returncode,r.stdout,r.stderr)["current_boot_match"],expected)

    def test_actual_failure_stages(self):
        for expected,old,new in [
            ("boot-before","= "+FIXTURE_BOOT+";","= wrong;"),
            ("before-open/partition-name","PARTNAME=boot","PARTNAME=other"),
            ("open-boot",'exec 3<"$node"','exec 3</fixture/not-present'),
            ("held-device-number","/proc/self/fd/0 <&3","/proc/self/fd/3"),
            ("hash","line=$(/system/bin/sha256sum <&3)","line=$(/system/bin/false)"),
            ("digest-format","set -- $line","set -- bad -"),
        ]:
            with self.subTest(stage=expected):
                r=self.invoke(staged.template(),change=(old,new))
                report=staged.decode("completed",r.returncode,r.stdout,r.stderr)
                self.assertNotEqual(r.returncode,0)
                self.assertIsNone(report["current_boot_match"])
                self.assertEqual(report["last_device_stage_entered"],expected)
