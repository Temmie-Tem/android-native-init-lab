"""Cut QEMU power during a bounded, witnessed write stream. No guest shutdown."""
import json
import socket
import sys
import time
from pathlib import Path
from vm import check

# Write a separate canary, never fabricate application records. Keep one synced
# checkpoint and report completed writes to the host while the next ones proceed.
WRITER = b"""set -e
test "$(findmnt -n -o SOURCE /)" = /dev/vda
sync
runuser -u hdweb -- python3 -u - <<'PY'
import os,time
with open('/srv/HoneyDispatch/storage/power-canary','xb',buffering=0) as f:
    for i in range(4096):
        assert f.write(('%08d'%i).encode() + b'X'*4087 + b'\\n') == 4096
        if i == 127:
            os.fsync(f.fileno())
            print('SYNC', i+1)
        if i % 32 == 31:
            print('WRITE', i+1)
        time.sleep(.002)
PY
"""


def execute(channel, name):
    channel.write(json.dumps({"execute": name}).encode() + b"\n")
    while True:
        msg = json.loads(channel.readline())
        if "error" in msg:
            raise RuntimeError(msg)
        if "return" in msg:
            return


def cut(w, confirm=False):
    check(w.resolve())
    with socket.socket(socket.AF_UNIX) as ctl, socket.socket(socket.AF_UNIX) as qmp:
        ctl.settimeout(30)
        qmp.settimeout(5)
        ctl.connect(str(w / "control"))
        qmp.connect(str(w / "qmp"))
        with qmp.makefile("rwb", buffering=0) as channel:
            if "QMP" not in json.loads(channel.readline()):
                raise RuntimeError("missing VM monitor")
            execute(channel, "qmp_capabilities")
            ctl.sendall(WRITER.replace(b"power-canary", b"power-confirm") if confirm else WRITER)
            synced = False
            for line in ctl.makefile("rb"):
                print(time.time(), line.decode().strip(), flush=True)
                if line.strip() == b"SYNC 128":
                    synced = True
                if synced and line.strip() == b"WRITE 512":
                    execute(channel, "quit")
                    print("QEMU quit", time.time())
                    return
                if line.strip() == b"WRITE 4096":
                    break
    raise RuntimeError("no witnessed cut")


if __name__ == "__main__":
    cut(Path(sys.argv[1]), sys.argv[2:] == ["confirm"])
