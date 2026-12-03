"""Bounded desktop completion for the attended G3 follow-up."""
import os
import subprocess
import time

SECONDS = 55

def popup(current, report, *, observing, notice, test=False, spawn=subprocess.Popen):
    title = notice.TITLE + (" · 알림 시험" if test else "")
    message = "호스트 알림 시험입니다." if test else notice.TEXT
    commands = [
        ["/usr/bin/zenity", "--question", "--no-wrap", "--title", title, "--text", message,
         "--ok-label=완료", "--cancel-label=취소", f"--timeout={SECONDS}"],
        ["/usr/bin/paplay", notice.SOUND],
    ]
    children = []
    try:
        for command in commands:
            if not current():
                return
            children.append(spawn(command, env=dict(os.environ, GDK_BACKEND="x11"),
                                  stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        end = time.monotonic() + SECONDS
        report("shown", time.time())
        while children[0].poll() is None and observing() and time.monotonic() < end:
            time.sleep(0.1)
        if children[0].poll() == 0 and observing() and time.monotonic() < end:
            report("operator-confirmed", time.time())
    finally:
        for child in children:
            if child.poll() is None:
                child.kill()
            child.wait()

def within_window(original_edge, obs, run, intent, generation):
    if not original_edge(obs, run, intent, generation):
        return False
    ticket = obs.ticket(run)
    shown = obs.saved(ticket / "replug-shown.json")["monotonic_ns"]
    completed = obs.saved(ticket / "replug-operator-confirmed.json")["monotonic_ns"]
    return 0 <= completed - shown < SECONDS * 1_000_000_000
