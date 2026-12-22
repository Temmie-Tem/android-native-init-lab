"""One attended recovery check: the proven BV2-30M image plus one kernel panic.

Offline build only. The single source change is in the PID 1 loop, five
minutes after the station service starts. Everything after it is the
existing path: panic=5 resets, the same BOOT starts again, the host has
already spent the one-time permit, so PID 1 requests Download.
"""
import os

import pair
from pair import early, only, render, require, sha

NOTE = """        if (life->epoch && now_ms()>=life->epoch+300000 && !life->failed && !life->stopped) {
            acm_note("panic-test",1);
            usleep(500000);
            (void)put("/proc/sysrq-trigger","c");
            acm_note("panic-refused",1);
            break;
        }
"""


def guest(dest, board, release):
    require(not release, "original reservations only")
    render(dest)
    require(all(sha(dest/k) == digest for k, digest in board["generated"].items()),
            "expected the original early ACM rendering")
    init = dest/"init.c"
    tick = "        pid_t p=waitpid(child_pid,&status,WNOHANG);"
    init.write_text(only(init.read_text(), tick, NOTE + tick))
    early.compile_init(dest, 1800)


if __name__ == "__main__":
    os.umask(0o077)
    pair.guest = guest
    pair.build("PANIC")
