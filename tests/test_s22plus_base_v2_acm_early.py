"""Host-only early ACM order, refusal and simulated mailbox tests."""
import hmac
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch
import uuid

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
        # Keep the inherited dwell, command, write/strobe and freshness
        # checks byte-identical to the sealed donor.
        def route(text):
            return text[text.index("static void mx_route"):text.index("static void mx_fill")]
        self.assertEqual(route(self.board), route((build.BASE/"board.inc").read_text()))

    @classmethod
    def gate_records(cls):
        # Intercept each mandatory transaction on the generated OPEN path.
        # Fault ordinals are derived from that path, not hard-coded bus counts.
        fixture = (HERE/"fixture.inc").read_text()
        fake = fixture[fixture.index("static uint8_t opcode;"):fixture.index("static void check_link(")]
        fake = build.only(fake, 'dprintf(2,"VM COM_USB\\n");', 'attempts++;')
        fake = build.only(fake, '    if (p[0] == MX_AP_DATAOUT0)', '''
    if (++transactions == fail_at) return -1;
    if (p[0] == MX_AP_DATAOUT0)''')
        fake = build.only(fake, 'if (addr == MX_FSA_ADDR) return -1;', '''
    if (addr == MX_FSA_ADDR) {
        static const int regs[] = {0,4,5};
        assert(fsa_reads < 3 && regs[fsa_reads] == reg && n == 1);
        return mask & (1 << fsa_reads++) ? -1 : 0;
    }
    if (++transactions == fail_at) return -1;
    if (fault == IDENTITY && addr == MX_PMIC_ADDR) return 0;
    if (addr == MX_USBC_ADDR) {
        if (fault==NO_VBUS && reg==MX_BC_STATUS) return 0;
        if (fault==BAD_BC && reg==MX_BC_STATUS) { *p=MX_BC_VBUSDET; return 0; }
        if (fault==NOT_SINK && reg==MX_CC_STATUS0) return 0;
        if (fault==IRQ && reg==MX_UIC_INT && opcode) { *p=MX_APCMDRES|1; return 0; }
    }''')
        fake = build.only(fake, "p[0] = opcode;", """
            if(mx.commands==2 && fault==FRESH_USB)vm_control1=MX_COM_USB;
            if(mx.commands==2 && fault==FRESH_OTHER)vm_control1=0x02;
            if(mx.commands==2 && fault==CHANGED)mx.last_cc0=0;
            if(mx.commands==3 && fault==BAD_ECHO)opcode=MX_CTRL1_READ;
            p[0] = opcode;""")
        fake = build.only(fake, "case MX_CC_STATUS0:", """
            case MX_CC_STATUS0:
                if(mx.commands==2 && fault==STALE)clock_ms+=51;
        """)
        fake = build.only(fake, "return vm_control1 ==", """
    if (fault==ATTACHED) return MX_UDC_CONFIGURED;
    if (fault==UNKNOWN) return MX_UDC_UNKNOWN;
    return vm_control1 ==""")
        main = r"""
enum test { OPEN, INITIAL_USB, FRESH_USB, OTHER, FRESH_OTHER, IDENTITY,
            CHANGED, STALE, BAD_ECHO, ATTACHED, UNKNOWN, NO_VBUS, BAD_BC, NOT_SINK, IRQ,
            EXPIRED, BIND, PLATFORM, GUARD };
static int fault, mask, fsa_reads, attempts, binds, transactions, fail_at, through_ack;
static uint64_t clock_ms;
static int fake_usb(void) { binds++; return fault==BIND; }
static int delay(unsigned us) {
    if (us == MX_EVENT_COMMAND_GAP_MS*1000) through_ack=transactions;
    clock_ms+=us/1000;
    return 0;
}
#define getpid() 1
#define guardian_alive() (fault!=GUARD)
#define recovery_platform_ready() (fault!=PLATFORM)
#define usleep(n) delay(n)
#define now_ms() clock_ms
#define usb() fake_usb()
""" + fake + r"""
#include "early.inc"
static void boot(int scenario, int fail) {
    fault=scenario;
    fail_at=fail;
    early_attempted=attempts=binds=opcode=fsa_reads=transactions=through_ack=0;
    clock_ms=fault==EXPIRED ? 119000 : 1000;
    memset(&mx,0,sizeof mx);
    vm_control1=fault==INITIAL_USB ? MX_COM_USB : fault==OTHER ? 0x02 : MX_COM_OPEN;
    int ok=early_console();
    assert(ok==(!fail && fault<=FRESH_USB));
    assert(binds==(fault!=PLATFORM && fault!=GUARD));
    int calls=transactions;
    assert(!early_console() && transactions==calls && binds<=1);
    assert(attempts<=1 && attempts==mx.route_writes);
    if(fail)assert(calls>=fail);
    if(fault==NO_VBUS)assert(mx.gate==MX_GATE_VBUS);
    if(fault==BAD_BC)assert(mx.gate==MX_GATE_CHGTYP);
    if(fault==NOT_SINK)assert(mx.gate==MX_GATE_CC);
    if(fault==IRQ)assert(mx.ic_changed);
    if(fault==BIND || fault==PLATFORM || fault==GUARD)assert(!mx.commands);
    if(fault==STALE)assert(mx.gate==MX_GATE_STALE);
    if(fault==CHANGED)assert(mx.gate==MX_GATE_STATUS_CHANGED);
    if(fault==BAD_ECHO)assert(attempts==1 && mx.write_status==MX_PROTO);
    if(fsa_reads)assert(fsa_reads==3 && mx.fsa_status==mask);
    if(!ok) {
        assert(early_diag.decision==EARLY_RETURN && early_diag.first);
        if(!fail && fault!=BAD_ECHO)assert(!attempts);
    } else {
        assert(attempts==(fault==OPEN) && fsa_reads==3);
        assert(early_diag.old_veto==!!mask && early_diag.required==0);
        assert(mx.io_errors==__builtin_popcount(mask));
        if(fault!=OPEN) {
            assert(mx.gate==MX_GATE_NOT_OPEN && mx.prewrite_ctrl1==MX_COM_USB);
            assert(mx.commands==(fault==INITIAL_USB ? 1 : 2));
        }
        unsigned char receipt[MX_RECORD_SIZE];
        mx_fill(receipt);
        assert(write(1,receipt,sizeof receipt)==sizeof receipt);
    }
    if(ok || attempts) {
        int prior=attempts;
        for(int i=0;i<30;++i) { clock_ms+=200; mx_tick(); }
        assert(attempts==prior && mx.route_writes==attempts);
    }
}
int main(void) {
    for(mask=0;mask<8;mask++) {
        boot(OPEN,0);
        int count=through_ack;
        assert(count>0);
        for(int i=1;i<=count;++i)boot(OPEN,i);
        for(int i=INITIAL_USB;i<=GUARD;i++)boot(i,0);
        if(mask==7)boot(OPEN,0); /* RAM re-entry with the mux reset */
    }
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            prefix = cls.code.split('#include "boot.inc"')[0]
            (root/"gate.c").write_text(prefix + '#include <assert.h>\n' +
                fixture[fixture.index("#define MX_FAKE"):fixture.index('#include "board.inc"')] +
                cls.board + main)
            build.compile_arm(root, "gate", ["-static", "-Wno-unused-function",
                              "-Wno-misleading-indentation", "-I", HERE, root/"gate.c"])
            return subprocess.check_output(["qemu-aarch64", root/"gate"], timeout=10)

    def test_real_gate_with_fake_mailbox(self):
        raw = self.gate_records()
        self.assertEqual(len(raw), (8*3+1)*832)
        for i in range(24):
            mask, mode = divmod(i, 3)
            record = raw[832*i:832*(i+1)]
            with self.subTest(mask=mask, mode=mode):
                self.assertEqual(station.early_receipt(record), dict(
                    initial=9 if mode==1 else 63, pre_read=9 if mode else 63,
                    writes=int(mode==0), boot_ms=1000, required_errors=0,
                    first_stage=("none","fsa00","fsa04","fsa05")[(mask & -mask).bit_length()],
                    initial_status="ok", decision=("write","skip-initial","skip-fresh")[mode],
                    old_aggregate_veto=bool(mask), fsa_mask=mask, io_errors=mask.bit_count()))
            for offset, wrong in ((35,2),(41,2),(74,2),(21,0),(22,255),(26,4),(27,1),
                                  (33,4),(59,1),(60,1),(61,0),(62,int(not mask)),(63,0)):
                with self.subTest(case=i,offset=offset), self.assertRaises(ValueError):
                    station.early_receipt(record[:offset]+bytes([wrong])+record[offset+1:])

    def test_spent_reentry_after_both_mux_outcomes(self):
        # Only the initial boot may receive BV2ALLOW. Check the generated
        # boot-local decision independently of the host's durable consumption.
        raw = self.gate_records()
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        key = bytes(range(32))
        (root/"fixture").write_bytes(key)
        value = dict(wifi_key=station.pin(root/"fixture"))
        bound = dict(from_ns=station.clock(),end_ns=station.clock()+10**10)
        for seq,(index,count) in enumerate(((21,1),(22,0),(24,1)),1):
            mux = station.early_receipt(raw[index*832:(index+1)*832])
            self.assertEqual((mux["writes"], mux["old_aggregate_veto"]), (count,True))
            boot = str(uuid.UUID(int=seq))
            packet = b"BV2ROUTE"+boot.encode()+b"z"*12+(50000).to_bytes(8,"big")
            udp = MagicMock()
            udp.recvfrom.return_value = (packet+hmac.digest(key,packet,"sha256"),("fixture",123))
            udp.sendto.return_value = 32
            args = (udp,value,root,lambda:None,bound)
            if seq==1:
                self.assertEqual(station.consume_route(*args,virtual=True),boot)
                udp.sendto.assert_called_once()
                original = station.pin(root/"route-consumed.json")
            else:
                with self.assertRaises(FileExistsError):
                    station.consume_route(*args,virtual=True)
                udp.sendto.assert_not_called()
                self.assertEqual(station.pin(root/"route-consumed.json"),original)
