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
            sources=[pin(HERE/"build_early.py"), pin(HERE/"early.inc")],
            generated=[pin(folder/name) for name in (*generated, "early.inc")],
            init=pin(folder/"init"), archive=pin(folder/"init.cpio.gz", maximum=32 << 20)))
    print(audit)


if __name__ == "__main__":
    os.umask(0o077)
    build()
