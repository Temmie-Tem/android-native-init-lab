"""Offline coverage for conversion freshness, IPC boundaries and QEMU evidence."""
import gzip
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

SRC = Path(__file__).resolve().parents[1] / "workspace/public/src"
sys.path.insert(0, str(SRC))
from mainline.s22plus_soak_h0 import completion, completion_vm, rehearse

HARNESS = r'''
#define _GNU_SOURCE
#include <assert.h>
#include <fcntl.h>
#include <limits.h>
#include <poll.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/eventfd.h>
#include <sys/prctl.h>
#include <sys/socket.h>
#include <sys/wait.h>
#include <unistd.h>
#define M4_FALLBACK_MS 820000ULL
static uint64_t times[3];
static unsigned pos;
static uint64_t now_ms(void) { return times[pos++ % 3]; }
static const char *reply;
static int fake_open(const char *path,int flags)
{
    assert(!strcmp(path,"/sys/module/pc_service_power/completed_ms"));
    assert(flags==(O_RDONLY|O_NOFOLLOW|O_CLOEXEC));
    if (!reply) return -1;
    int p[2];
    assert(!pipe(p));
    assert(write(p[1],reply,strlen(reply))==(ssize_t)strlen(reply));
    close(p[1]);
    return p[0];
}
#define open fake_open
#include "completed_sample.inc"
#undef open

static void check(uint64_t before, uint64_t at, uint64_t after, const char *value,
                  int alarm, int expected)
{
    int fd=-1, timer=eventfd(alarm,EFD_CLOEXEC);
    assert(timer>=0);
    reply=value;
    times[0]=before; times[1]=at; times[2]=after; pos=0;
    assert(sample_current(&fd,timer)==expected);
    if(fd>=0) {
        close(fd);
        int status;
        assert(waitpid(-1,&status,0)>0 && WIFEXITED(status));
    } else assert(before<165000 || before>=M4_FALLBACK_MS);
    close(timer);
}

int main(void)
{
    const char *bad[]={"","\n","123","0\n","059999\n","59999\n","-60000\n",
        "+60000\n"," 60000\n","60000 \n","60000\r\n","60000\n\n","60000\n7\n",
        "18446744073709551616\n","18446744073709611616\n","100000000000000000000\n"};
    for(unsigned i=0;i<sizeof(bad)/sizeof(*bad);i++)
        assert(!fresh_completion(bad[i],strlen(bad[i]),60000));
    assert(!fresh_completion("60000\0\n",7,60000));
    assert(fresh_completion("60000\n",6,60000));
    assert(fresh_completion("60000\n",6,149999));
    assert(!fresh_completion("60000\n",6,150000));
    assert(!fresh_completion("60000\n",6,59999));
    assert(!fresh_completion("18446744073709551615\n",21,UINT64_MAX));
    check(164999,0,0,NULL,0,1);
    check(165000,165000,165000,NULL,0,0);
    check(165000,165000,165000,"75000\n",0,0);
    check(165000,165000,165000,"75001\n",0,1);
    check(165000,165001,165999,"165999\n",0,1);
    check(165000,165001,165999,"166000\n",0,0);
    check(165000,165001,166000,"165000\n",0,0);
    check(165000,166000,166001,"165000\n",0,0);
    check(165000,165100,165099,"165000\n",0,0);
    check(165000,165000,165010,"165000\n",1,0);
    check(165000,165000,165010,"",0,0);
    check(165000,165000,165010,"1234567890123456789012\n",0,0);
    check(819900,819910,820000,"819899\n",0,0);
    check(820000,0,0,NULL,0,0);
    check(UINT64_MAX,0,0,NULL,0,0);
}
'''

TRACE = ["N9 missing zero platform cutoff ok", "N9 fresh phase ok", "N9 blocked start",
         "N9 stale age_ms=90340 polls=178 max_ms=2", "N9 observer blocked return_ms=1004",
         "N9 error unchanged", "N9 end"]


class CompletionTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("cc"), "C compiler needed")
    def test_parser_and_socket(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            src=root/"fixture.c"
            src.write_text(HARNESS)
            subprocess.run(["cc","-O2","-Wall","-Wextra","-Werror","-I",completion.HERE,
                            src,"-o",root/"guest"],check=True,timeout=15)
            subprocess.run([root/"guest"],check=True,timeout=5)

    def test_private_build_only(self):
        with self.assertRaises(ValueError):
            completion.build(Path("/"))
        with self.assertRaises(ValueError):
            completion_vm.probe(Path("/"),Path("/"))

    def test_original_ramdisk_remains_minimal(self):
        old = gzip.decompress(rehearse.initrd(b"program"))
        new = gzip.decompress(rehearse.initrd(b"program",fixture_module=b"test"))
        self.assertNotIn(b"fixture.ko",old)
        self.assertIn(b"fixture.ko",new)

    def test_require_both_failures_and_complete_order(self):
        observed=completion_vm.parse(TRACE)
        self.assertEqual(observed["return_request_age_ms"],90340)
        self.assertEqual(observed["blocked_observer_return_ms"],1004)
        for i in range(len(TRACE)):
            with self.subTest(i=i), self.assertRaises(ValueError):
                completion_vm.parse(TRACE[:i]+TRACE[i+1:])
        with self.assertRaises(ValueError):
            completion_vm.parse(TRACE+TRACE)

    def test_time_and_coverage_bounds(self):
        for field, bad in (("90340","89999"),("90340","92000"),("178","149"),
                           ("178","181"),("max_ms=2","max_ms=1000"),
                           ("1004","5001"),("1004","2000"),("1004","980")):
            with self.subTest(field=field,bad=bad), self.assertRaises(ValueError):
                completion_vm.parse([s.replace(field,bad) for s in TRACE])

    def test_vm_only_service(self):
        from mainline.s22plus_soak_h0 import completion_service_vm as service
        with self.assertRaises(ValueError):
            service.guard_meter("static int meter_load(void){return 0;}")
        with self.assertRaises(ValueError):
            service.guard_service("board", "guard")

    def test_intercepted_stop_and_order(self):
        from mainline.s22plus_soak_h0 import completion_service_vm as service
        lines = ["BASE_SERVICE started", "BASE_DISARMED release=0", "VM_RELEASE B 0 0",
                 "BASE_SEALED disarm_received=0", "VM_GUARD intercepted ms=78000"]
        serial="\n".join(lines)+"\n"
        self.assertEqual(service.check_trace(serial,False),78000)
        for bad in (serial+serial,serial.replace("78000","820000"),
                    serial.replace("B 0 0","B 1 0"),serial.replace("release=0","release=1"),
                    serial+"BASE_WINDOW complete_ms=212000\n",
                    "\n".join(lines[:3]+lines[:2:-1])+"\n"):
            with self.assertRaises(ValueError):
                service.check_trace(bad,False)

    def test_intercepted_completion_and_missing_sample(self):
        from mainline.s22plus_soak_h0 import completion_service_vm as service
        pairs=[f"METER_ORDER slot={i} checks=1\nMETER_RETURN slot={i} latency=2\n" for i in (1,2,3)]
        serial=("BASE_SERVICE started\nVM_GAUGE n=1 ms=78000\n"+"".join(pairs)+
                "BASE_WINDOW complete_ms=212000\nVM_RELEASE B 0 0\nBASE_DISARMED release=1\n"
                "BASE_SEALED disarm_received=1\nVM_GUARD intercepted ms=290000\n")
        self.assertEqual(service.check_trace(serial,True),290000)
        for bad in (serial.replace(pairs[1],""),serial.replace("slot=2","slot=1"),
                    serial+"METER_PARK\n",serial.replace("intercepted","pending")):
            with self.assertRaises(ValueError):
                service.check_trace(bad,True)

    def test_stop_replay_needs_request_progress_and_disarm(self):
        import json
        from mainline.s22plus_soak_h0 import completion_service_vm as service
        serial=("BASE_CHECK stage=12 step=0 ok=1 errno=0 ms=32000 value=0 2147483649 1 0\n"
                "BASE_CHECK stage=12 step=1 ok=1 errno=0 ms=37000 value=0 1 0 0\n"
                "BASE_CHECK stage=15 step=0 ok=1 errno=0 ms=42000 value=0 0 0 0\n"
                "BASE_DISARMED release=0\n")
        row=dict(steps=3,active_checks=2,disabled_verified=True)
        records={"stop.json":dict(reason="VM stop",at=30),
                 **{f"step-{i:02x}.json":dict(step=i,decision=v,at=10*(i+1))
                    for i,v in enumerate(("CONT","CONT","STOP"))}}
        def replay(items,obs=serial,summary=row):
            with tempfile.TemporaryDirectory() as td:
                for name,item in items.items():
                    (Path(td)/name).write_text(json.dumps(item))
                return service.check_decisions(Path(td),summary,obs,False,5,100)
        self.assertEqual(replay(records),2)
        for name in records:
            with self.subTest(name=name), self.assertRaises(ValueError):
                replay({k:v for k,v in records.items() if k!=name})
        for name,changes in (("step-02.json",dict(decision="CONT")),
                             ("step-01.json",dict(decision="STOP")),
                             ("stop.json",dict(at=31)),("stop.json",dict(at=20)),
                             ("done.json",{}),("session-lost.json",{})):
            with self.subTest(name=name,changes=changes), self.assertRaises(ValueError):
                replay({**records,name:{**records.get(name,{}),**changes}})
        for bad in (serial.replace("stage=15","stage=14"),serial.replace("2147483649","0"),
                    serial.replace("1 0 0\n","1 1000 0\n"),serial+serial):
            with self.assertRaises(ValueError):
                replay(records,bad)
        for field in ("steps","active_checks","disabled_verified"):
            with self.assertRaises(ValueError):
                replay(records,summary={**row,field:False})


if __name__=="__main__":
    unittest.main()
