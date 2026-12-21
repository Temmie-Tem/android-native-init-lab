"""Offline overlay of the local inert ACM board. No provisioning or enrollment."""
import os
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from acm import board as acm
from build_l1 import SRC, SK, compile_arm, only, pin, publish, read, require, sha, sk

OUT = sk.OUT / "s22plus-bv2-acm-early-20261219"
BASE = acm.BOARD
BASE_SHA = "ef9d7d2f79ab727bada479533f5ada43e8e53ac7dfe9404b583fab70f556ddab"


def overlay(code, board):
    board = only(board, '    if((e=network("usb0")))return e;\n', '')
    board = only(board, '        acm_note("acm-unavailable",1);',
                 '        return ENODEV;')
    # The retained donor is shared with historical profiles. Specialize
    # only this rendering, with exact anchors for the two required read sites.
    anchor = 'static int mx_read(uint8_t addr, uint8_t reg, uint8_t *value)'
    board = only(board, anchor, (HERE/"diagnostic.inc").read_text()+"\n"+anchor)
    for indent in (8, 16):
        pad = ' ' * indent
        original = '\n'+pad+'mx.io_errors++;\n'+pad+'return '
        board = only(board, original, '\n'+pad+'mx.io_errors++;\n'+pad+
                     'if (!mx.events_total) { early_diag.required++; first_error(REQUIRED_READ); }\n'+pad+'return ')
    start = board.index('    mx.fsa_status = (uint8_t)(mx_read(MX_FSA_ADDR,')
    end = board.index('    uint8_t value = 0, seen = 0, st = mx_ctrl1', start)
    require(board[start:end].count('mx_read(') == 3 and
            board[start:end].count('MX_FSA_ADDR') == 3, "unexpected FSA block")
    board = board[:start] + '    fsa_observe();\n' + board[end:]
    board = only(board, '    g_put32(out + 28, mx.events_total);',
                 '    early_fill(out);\n    g_put32(out + 28, mx.events_total);')
    code = only(code, '    report[0]=2;report[4]=1;', '    mx_fill(report);')
    start = board.index(' * Timeline: mx_begin()')
    board = board[:start] + """ * Begin only after the sole successful composite bind. The gate is
 * final before the observer forks. Peer polling can only observe.
""" + board[board.index(' */', start):]
    code = only(code, '    mx_begin();\n    if(usb())return 9;\n#endif',
                '#endif\n    if(network("usb0"))return 9;')
    code = only(code, 'static int observe(void)', '#include "early.inc"\nstatic int observe(void)')
    code = only(code, '    acm_note("guardian",1);', '''    if(!early_console()){
        (void)m4_request_end("/control",'D');
        park(6);
    }
    acm_note("guardian",1);''')
    # Only the observer retains the CLOEXEC adapter for the existing readback
    # and receipt. The guardian fork predates the open.
    code = only(code, '    int status=-1;', '''    if(mx.fd>=0)close(mx.fd);
    int status=-1;''')
    return code, board


def compile_init(folder, seconds, flags=()):
    return compile_arm(folder, "init", [
        "-static", "-ffunction-sections", "-fdata-sections", "-Wl,--gc-sections",
        "-Wno-unused-function", "-Wno-misleading-indentation", "-I", SRC/"native-init",
        "-I", SK, "-I", SRC/"mainline/s22plus_soak_h0", f"-DSOAK_DURATION={seconds}",
        *flags, folder/"init.c", folder/"meter.c"])


def prepare(src, generated, folder):
    require(folder.resolve() == folder and folder.parent == OUT, "private early output")
    folder.mkdir(mode=0o700, parents=True)
    for name, digest in generated.items():
        require(Path(name).name == name and sha(src/name) == digest, "source drift " + name)
        shutil.copyfile(src/name, folder/name)
    shutil.copyfile(HERE/"early.inc", folder/"early.inc")
    files = [folder/"init.c", folder/"board.inc"]
    for path, code in zip(files, overlay(*(p.read_text() for p in files))):
        path.write_text(code)


def build():
    ref = BASE/"result.json"
    require(sha(ref) == BASE_SHA and BASE.resolve() == BASE, "local inert donor")
    data = read(ref)
    require(data["credentials"] == "INERT_BOARD" and data["kernel"] == acm.kernel()
            and data["archive"] == sha(BASE/"init.cpio.gz"), "board identity")
    generated = {Path(p["path"]).name: p["sha256"] for p in data["generated"]}
    folder = OUT/"board"
    prepare(BASE, generated, folder)
    command = compile_init(folder, 43200)
    ram = sk.unpack((BASE/"init.cpio.gz").read_bytes())
    require(ram["init"][0] == (BASE/"init").read_bytes() and
            sha(BASE/"init") == data["init"]["sha256"], "original PID1")
    ram["init"] = ((folder/"init").read_bytes(), *ram["init"][1:])
    raw = sk.archive(ram)
    audit = acm.layout.Layout(acm.layout.decode(raw)).audit()
    (folder/"init.cpio.gz").write_bytes(raw)
    publish(folder/"result.json", dict(authority=False, device_actions=0, credentials="INERT_BOARD",
            donor=pin(ref), kernel=pin(acm.IMAGE, maximum=64 << 20), command=command, layout=audit,
            sources=[pin(HERE/"build_early.py"), pin(HERE/"early.inc"), pin(HERE/"diagnostic.inc")],
            generated=[pin(folder/name) for name in (*generated, "early.inc")],
            init=pin(folder/"init"), archive=pin(folder/"init.cpio.gz", maximum=32 << 20)))
    print(audit)


def observer_notes(folder, code):
    code = only(code, '    child("/l1-filter",NULL);',
                '    life->observing=1;\n    acm_note("observer",1);\n    child("/l1-filter",NULL);')
    # Give a slow reader a second chance after printk replay. Signal only
    # actual observer entry, never wait for enumeration or for the reader.
    code = only(code, '    int announced=0;', '    int announced=0, snapshot=0;')
    code = only(code, '        if(!announced && life->epoch)', '''        if(!snapshot && life->observing && now_ms()>=15000 && guardian_alive()){
            snapshot=1;
            acm_note("guardian-observer",1);
            acm_note("fsa-mask",mx.fsa_status);
            acm_note("mux-decision",early_diag.decision);
            acm_note("old-veto",early_diag.old_veto);
        }
        if(!announced && life->epoch)''')
    guard = folder/"board_guard.inc"
    guard.write_text(only(guard.read_text(), "struct life {", "struct life {\n    _Atomic int observing;"))
    return code


def render(folder, virtual, scale):
    """Apply option B to the rendered ACM inputs, keeping the board member set."""
    paths = folder/"init.c", folder/"board.inc"
    code, board = overlay(*(p.read_text() for p in paths))
    code = observer_notes(folder, code)
    early = (HERE/"early.inc").read_text()
    if virtual:
        # Keep the exact member layout. Model only the platform checks, UDC
        # and mailbox. The separate dummy_hcd trial exercises actual configfs.
        fixture = (HERE/"fixture.inc").read_text().split("static void check_link(")[0]
        # On a fresh VM boot vary only the emulated mux state. Keep the
        # archive identical and emit the real 832-byte gate record on PL011.
        report = (HERE/"fixture.inc").read_text().split("static void vm_report(void)")[1]
        code = only(code, '#include "board.inc"', fixture+"static void vm_report(void)"+report)
        code = only(code, '    if(!early_console()){', '''    /* CONFIG_CMDLINE_FORCE hides QEMU -append in /proc/cmdline.
     * Read the virtual firmware property directly, only in this fixture. */
    char args[4096]={0};
    FILE *f=fopen("/sys/firmware/devicetree/base/chosen/bootargs","r");
    if(f){
        size_t n=fread(args,1,sizeof args,f);
        assert(n<sizeof args && !ferror(f) && !fclose(f));
        if(!strcmp(args,"bv2.retained_usb=1"))vm_control1=MX_COM_USB;
    } else assert(errno==ENOENT);
    if(!early_console()){''')
        code = only(code, '    acm_note("guardian",1);', '    vm_report();\n    acm_note("guardian",1);')
        early = only(early, '!guardian_alive() || !recovery_platform_ready() || usb()',
                     '!guardian_alive()')
    (folder/"early.inc").write_text(early)
    paths[0].write_text(code)
    paths[1].write_text(board)
    if scale == 1:
        # Same margins from authenticated service as the milestone schedule.
        from provision import edit
        for name, changes in {
            "ram_guard.h": [("43420*NS_S", "2020*NS_S")],
            "guardian_prefix.inc": [("43420000ULL", "2020000ULL"), ("43425000ULL", "2025000ULL")],
            "init.c": [("until=43360000", "until=1960000")],
            "watchdog.inc": [("now<43360000ULL", "now<1960000ULL")],
            "radio_wire.inc": [("now_ms()<43349000", "now_ms()<1949000")],
            "board_live.inc": [("now<43349000", "now<1949000"), ("now>=43349000", "now>=1949000")],
        }.items():
            edit(folder, name, *changes)


if __name__ == "__main__":
    os.umask(0o077)
    build()
