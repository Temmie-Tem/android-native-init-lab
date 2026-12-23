"""Offline-tested checklist for a previously connected, powered FYG8 adapter."""
import argparse
from pathlib import Path
import re
import subprocess

USB = Path(__file__).with_name("adapter.sh").read_text()
STOCK = r'''
for port in class/typec/port[0-9]*; do
    case "${port##*/port}" in *[!0-9]*) continue ;; esac
    [ -d "$port" ] || continue
    partner=not-seen
    [ ! -d "$port-partner" ] || partner=present
    printf 'typec power_role=%s data_role=%s power_operation_mode=%s partner=%s\n' \
        "$(field "$port/power_role")" "$(field "$port/data_role")" \
        "$(field "$port/power_operation_mode")" "$partner"
done
for role in class/usb_role/*/role; do
    [ -r "$role" ] && printf 'usb_role=%s\n' "$(field "$role")"
done
for supply in otg max77705-otg usb ac; do
    printf '%s online=%s\n' "$supply" "$(field "class/power_supply/$supply/online")"
done
battery() {
    printf 'battery status=%s current_now=%s\n' \
        "$(field class/power_supply/battery/status)" "$(field class/power_supply/battery/current_now)"
}
battery
sleep 1
battery
'''


def select_transport(inventory, model):
    """Match the whole model before addressing any transport. No serial fallback."""
    lines = inventory.splitlines()
    if model not in ("SM-S906N", "SM_S906N") or not lines or lines[0] != "List of devices attached":
        raise ValueError
    matches = []
    seen = set()
    for line in lines[1:]:
        if not line.strip():
            continue
        _, state, *attrs = line.split()
        name, = [a.removeprefix("model:") for a in attrs if a.startswith("model:")]
        tid, = [a.removeprefix("transport_id:") for a in attrs if a.startswith("transport_id:")]
        if name.lower() in ("", "unknown", "?") or not re.fullmatch("[1-9][0-9]*", tid) or tid in seen:
            raise ValueError
        seen.add(tid)
        if name.replace("_", "-") == model.replace("_", "-"):
            if state != "device":
                raise ValueError
            matches.append(tid)
    chosen, = matches
    return chosen


def adb(*args, script=None):
    return subprocess.run(["adb", *args], input=script, text=True, capture_output=True,
                          check=True, timeout=15).stdout


def collect(model, run):
    tid = select_transport(run("devices", "-l"), model)
    return run("-t", tid, "shell", "-T", "sh", "-s", script=USB + STOCK)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True, help="exact FYG8 model SM-S906N")
    try:
        print(collect(parser.parse_args().model, adb), end="")
    except (ValueError, OSError, subprocess.SubprocessError):
        raise SystemExit("No unambiguous FYG8 transport or checklist read failed.") from None
