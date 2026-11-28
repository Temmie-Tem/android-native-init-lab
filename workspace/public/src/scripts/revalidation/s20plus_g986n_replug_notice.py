"""One phone-end replug cue on the original, positively identified USB port."""
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
import hashlib
import os
from pathlib import Path
import re
import subprocess
import threading
import time

TITLE = "Codex · S20+ 케이블 재연결"
SOUND = "/usr/share/sounds/freedesktop/stereo/complete.oga"
TEXT = ("S20+ 휴대폰 쪽 케이블을 한 번 분리하고 3초 뒤 같은 방향으로 연결하세요. "
        "호스트 포트는 유지하고 버튼은 누르지 마세요. 재연결을 마쳤으면 완료를 누르세요.")


def present(path):
    try:
        path.lstat()
    except FileNotFoundError:
        return False
    return True


@dataclass(frozen=True)
class Port:
    node: Path
    physical: Path
    peer: Path | None
    inode: int

    @classmethod
    def bind(cls, digest, usb=Path("/sys/bus/usb/devices")):
        nodes = [p for p in usb.iterdir() if re.fullmatch(r"\d+-\d+(?:\.\d+)*", p.name)
                 and hashlib.sha256(("usb:" + p.name).encode()).hexdigest() == digest]
        if len(nodes) != 1:
            raise ValueError("original occupied USB port unavailable")
        node, = nodes
        physical = (node / "port").resolve(strict=True)
        if (physical / "device").resolve(strict=True) != node.resolve(strict=True):
            raise ValueError("original USB port mapping differs")
        peer = physical / "peer"
        other = peer.resolve(strict=True) if present(peer) else None
        for port in (physical, other):
            if port is not None:
                (port / "state").read_text()
        return cls(node, physical, other, physical.stat().st_ino)

    def empty(self):
        # Inspect the stable hub port even when enumeration has not created a tty.
        if self.physical.stat().st_ino != self.inode or present(self.node):
            return False
        peer = self.physical / "peer"
        if (peer.resolve(strict=True) if present(peer) else None) != self.peer:
            return False
        for port in (self.physical, self.peer):
            if port is not None and ((port / "state").read_text().strip() != "not attached"
                                     or present(port / "device")):
                return False
        return not present(self.node)


def completion_time(transfer):
    return datetime.fromisoformat(transfer["at"]).timestamp()


def timely(completed, now):
    return 15 <= now - completed < 20


def popup(current, report, *, observing, test=False, spawn=subprocess.Popen):
    title = TITLE + (" · 알림 시험" if test else "")
    message = "호스트 검증 중입니다. 기기를 조작하지 마세요." if test else TEXT
    commands = (["/usr/bin/zenity", "--question", "--no-wrap", "--title", title, "--text", message,
                 "--ok-label=완료", "--cancel-label=취소", "--timeout=28"],
                ["/usr/bin/paplay", SOUND])
    children = []
    try:
        for cmd in commands:
            if not current():
                return
            children.append(spawn(cmd, env=dict(os.environ, GDK_BACKEND="x11"),
                                  stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        report("shown", time.time())
        end = time.monotonic() + 28
        while children[0].poll() is None and observing() and time.monotonic() < end:
            time.sleep(.1)
        if children[0].poll() == 0:
            report("operator-confirmed", time.time())
    finally:
        for child in children:
            if child.poll() is None:
                child.kill()
            child.wait()


def watch(stop, cue, validate, claim, show):
    while not stop.wait(.06):
        if not present(cue):
            continue
        def current():
            return not stop.is_set() and validate()
        if current() and claim():
            show(current)
        return


@contextmanager
def watch_child(launch, argv, *, run, eligible, setup, approval, **kwargs):
    cue, validate, claim, show = setup(run, approval)
    with launch(argv, run=run, eligible=eligible, **kwargs) as child:
        stop = threading.Event()
        def worker():
            try:
                watch(stop, cue, validate, claim, show)
            except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as exc:
                print("S20+ replug notice unavailable:", type(exc).__name__, flush=True)
        thread = threading.Thread(target=worker, daemon=True)
        thread.start()
        try:
            yield child
        finally:
            stop.set()
            thread.join(timeout=.5)
