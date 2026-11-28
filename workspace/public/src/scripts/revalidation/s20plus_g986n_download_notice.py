"""Host desktop presentation for the S20+ owner's freshly published Download cue."""
from contextlib import contextmanager
import json
import os
import subprocess
import sys
import threading
import time

TITLE = "Codex · S20+ Download"
SOUND = "/usr/share/sounds/freedesktop/stereo/complete.oga"


def present(current, *, test=False, spawn=subprocess.Popen):
    title = TITLE + (" · 알림 시험" if test else "")
    message = ("팝업과 소리 시험입니다. 기기를 조작할 필요가 없습니다." if test else
               "지금 S20+를 Download 모드로 진입시켜 주세요. 같은 USB 포트와 케이블을 유지하세요.")
    commands = (["/usr/bin/zenity","--info","--no-wrap","--title",title,"--text",message,"--timeout=10"],
                ["/usr/bin/paplay",SOUND])
    children = []
    try:
        for command in commands:
            if not current():
                return
            try:
                children.append(spawn(command, env=dict(os.environ,GDK_BACKEND="x11"),
                                      stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL))
            except OSError as error:
                print(f"S20+ desktop notice: {command[0]}: {error}", file=sys.stderr, flush=True)
        end = time.monotonic()+10
        while current() and time.monotonic()<end and any(p.poll() is None for p in children):
            time.sleep(.1)
    finally:
        for child in children:
            if child.poll() is None:
                child.kill()
            child.wait()


def relay(source, output, eligible, stop, show=present):
    notified = False
    alert = None
    try:
        for line in source:
            try:
                msg = json.loads(line)
            except (ValueError, UnicodeError):
                msg = None
            if (not notified and isinstance(msg,dict) and set(msg)=={"status","expires"}
                    and msg["status"]=="ENTER_PHYSICAL_DOWNLOAD_NOW" and type(msg["expires"]) is int):
                until = msg["expires"]
                def current():
                    return not stop.is_set() and eligible(until)
                if current():
                    notified = True
                    alert = threading.Thread(target=show,args=(current,),daemon=True)
                    alert.start()
            try:
                output.write(line)
                output.flush()
            except OSError:
                pass
    finally:
        stop.set()
        if alert is not None:
            alert.join(timeout=1)


@contextmanager
def child_process(argv, *, run, eligible, **kwargs):
    with subprocess.Popen(argv, stdout=subprocess.PIPE, **kwargs) as child:
        stop = threading.Event()
        pump = threading.Thread(target=relay, args=(child.stdout,sys.stdout.buffer,
                                lambda expires: eligible(run,expires),stop), daemon=True)
        pump.start()
        try:
            yield child
        finally:
            child.wait()
            pump.join(timeout=2)
            stop.set()
