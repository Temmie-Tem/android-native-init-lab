"""Host-only early ACM order, refusal and simulated mailbox tests."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parents[1]/"workspace/public/src/platform/base_v2/acm_early"
with patch.object(sys, "path", [str(HERE), *sys.path]), patch.dict(sys.modules):
    import build_early as build
    sys.path.insert(0, str(HERE))
    import check as trial
    import s22plus_early_station_v1 as station


class Evidence(unittest.TestCase):
    startup = ("VM bound usb0=down\nACM open\nRX kernel\nVM COM_USB\n"
               "VM receipt fake\nVM observer usb0=down\n")
    end = ("SOAK return active=0 armed=0 rows=0 ms=5900\n"
           "VM guardian Download request\nVM return usb0=down\n")
    data = b"Booting Linux on physical CPU\nBV2 pid=1 guardian=1\nBV2 pid=61 observer=1\n"

    def test_missing_needs_host_bytes_before_return(self):
        rx = "RX exec-errno=2\n"
        lines = self.startup + rx + self.end
        data = self.data + b"BV2 pid=45 exec-errno=2\n"
        trial.events("missing", lines, data)
        for wrong in (self.startup + self.end + rx, lines.replace(rx, ""), rx + lines,
                      lines.replace("RX kernel\n", ""), lines + "VM COM_USB\n"):
            with self.assertRaises(ValueError):
                trial.events("missing", wrong, data)
        for wrong in (self.data, data.replace(b"errno=2", b"errno=13"), data + data):
            with self.assertRaises(ValueError):
                trial.events("missing", lines, wrong)

    def test_absent_permit(self):
        lines = self.startup + "L1 nft rc=0\nVM challenge usb0=down\nSOAK observer 8\n" + self.end
        trial.events("deny", lines, self.data)
        for extra in ("BV21 route accepted", "usb0=up", "SOAK VM listening", "SOAK long "):
            with self.assertRaises(ValueError):
                trial.events("deny", lines + extra, self.data)

    def test_normal_order(self):
        lines = self.startup + """L1 nft rc=0
VM challenge usb0=down
BV21 route accepted
VM allowed usb0=down
VM configured usb0=up
SOAK VM listening
SOAK wire ready
BASE_V2 panel DONE 4/4
SOAK long 60000
SOAK stopped reason=0 disarm=0
SOAK observer 0
SOAK return active=1 armed=0 rows=11 ms=369000
VM guardian Download request
"""
        data = self.data + b"BV2 pid=61 usb-peer=1\nBV2 pid=1 guardian-observer=1\nBV2 pid=1 service=1\n"
        trial.events("normal", lines, data)
        for row in ("VM configured usb0=up\n", "SOAK VM listening\n", "SOAK long 60000\n"):
            with self.assertRaises(ValueError):
                trial.events("normal", row + lines.replace(row, ""), data)


@unittest.skipUnless((build.BASE/"result.json").is_file(), "needs local inert ACM donor")
class Candidate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ref = build.BASE/"result.json"
        assert build.sha(ref) == build.BASE_SHA
        inputs = {Path(p["path"]).name:p["sha256"] for p in build.read(ref)["generated"]}
        for name in ("init.c", "board.inc"):
            assert build.sha(build.BASE/name) == inputs[name]
        cls.code, cls.board = build.overlay((build.BASE/"init.c").read_text(),
                                            (build.BASE/"board.inc").read_text())

    def test_single_bind_and_permit(self):
        self.assertEqual(self.board.count('put("UDC",udc)'), 1)
        self.assertNotIn('network("usb0")', self.board)
        self.assertNotRegex(self.code, r"\busb\(\)")
        trial.ordered(self.code, ["m4_start_return_owner())", "if(!early_console())",
                                  'acm_note("guardian",1)', "int result=observe()"])
        trial.ordered(self.code, ['child("/l1-filter",NULL)', "if(!pre_route() || !recovery_platform_ready())",
                                  'network("usb0")', 'accept_peer("usb0")', "return sk02()"])
        self.assertEqual(self.board.split("static void mx_begin",1)[1],
                         (build.BASE/"board.inc").read_text().split("static void mx_begin",1)[1])

    def test_real_gate_with_fake_mailbox(self):
        # Run the generated gate and the real early loop. No host device I/O.
        fixture = (HERE/"fixture.inc").read_text()
        fake = fixture[fixture.index("static uint8_t opcode;"):fixture.index("static void check_link(")]
        fake = fake.replace('dprintf(2,"VM COM_USB\\n");', 'attempts++; if(fault==5)return -1;')
        fake = fake.replace("p[0] = opcode;", """
            if(mx.commands==2 && fault==2)return -1;
            if(mx.commands==2 && fault==7)vm_control1=MX_COM_USB;
            if(mx.commands==2 && fault==9)vm_control1=0x02;
            if(mx.commands==2 && fault==3)mx.last_cc0=0;
            p[0] = opcode;""")
        fake = fake.replace("case MX_CC_STATUS0:", """
            case MX_CC_STATUS0:
                if(mx.commands==2 && fault==4)clock_ms+=51;
        """)
        main = r"""
static int fault, attempts, binds;
static uint64_t clock_ms;
static int fake_usb(void) { binds++; return fault==1; }
#define getpid() 1
#define guardian_alive() 1
#define recovery_platform_ready() 1
#define usleep(n) (clock_ms+=(n)/1000,0)
#define now_ms() clock_ms
#define usb() fake_usb()
""" + fake + r"""
#include "early.inc"
int main(void) {
    for(fault=0;fault<=9;fault++) {
        /* Only a new simulated RAM boot resets the PID1 attempt. */
        early_attempted=0;
        vm_control1=fault==6 ? MX_COM_USB : fault==8 ? 0x02 : MX_COM_OPEN;
        clock_ms=1000; attempts=binds=opcode=0;
        memset(&mx,0,sizeof mx);
        assert(early_console()==(fault==0 || fault==6 || fault==7));
        assert(!early_console());
        assert(binds==1 && attempts==(fault==0 || fault==5));
        if(fault==1)assert(!mx.commands);
        if(fault==2)assert(mx.gate==MX_GATE_PREREAD_FAILED);
        if(fault==3)assert(mx.gate==MX_GATE_STATUS_CHANGED);
        if(fault==4)assert(mx.gate==MX_GATE_STALE);
        if(fault==6 || fault==7) {
            assert(mx.gate==MX_GATE_NOT_OPEN && mx.prewrite_ctrl1==MX_COM_USB);
            assert(!mx.route_writes && !attempts);
            assert(mx.commands==(fault==6 ? 1 : 2));
        }
        if(!fault || fault==6 || fault==7) {
            unsigned char receipt[MX_RECORD_SIZE];
            mx_fill(receipt);
            assert(write(1,receipt,sizeof receipt)==sizeof receipt);
        }
        if(!fault || fault==5 || fault==6 || fault==7) {
            for(int i=0;i<30;++i) { clock_ms+=200; mx_tick(); }
            assert(attempts==(fault==0 || fault==5) && mx.route_writes==attempts);
        }
    }
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            prefix = self.code.split('#include "boot.inc"')[0]
            (root/"gate.c").write_text(prefix + '#include <assert.h>\n' +
                fixture[fixture.index("#define MX_FAKE"):fixture.index('#include "board.inc"')] +
                self.board + main)
            build.compile_arm(root, "gate", ["-static", "-Wno-unused-function",
                              "-Wno-misleading-indentation", "-I", HERE, root/"gate.c"])
            raw = subprocess.check_output(["qemu-aarch64", root/"gate"], timeout=10)
        # Replay actual producer bytes through the host admission path.
        self.assertEqual(len(raw), 3*832)
        def decode(data):
            return station.early_mux(station.admit_route(dict(raw=data.hex())))
        for i, (initial, pre_read, writes) in enumerate([(63,63,1), (9,9,0), (63,9,0)]):
            record = raw[832*i:832*(i+1)]
            self.assertEqual(decode(record), dict(initial=initial, pre_read=pre_read, writes=writes))
            for offset, wrong in ((35,2), (41,2), (64+10,2), (21,0)):
                with self.subTest(case=i,offset=offset), self.assertRaises(ValueError):
                    decode(record[:offset]+bytes([wrong])+record[offset+1:])
