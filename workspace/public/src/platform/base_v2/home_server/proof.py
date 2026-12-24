"""Check the closed VM transcript. Never interpret it as a device receipt."""
import re


def check(label, actual, expected):
    if actual != expected:
        raise ValueError(f"check={label} measured={actual} limit={expected}")


def verify(mode, raw, model):
    text = raw.decode(errors="replace").replace("\r", "")
    restart = mode in ("test", "recover")
    check("scenario", mode in ("test", "smoke", "cut", "recover"), True)
    events = ["SUPERVISOR phase=" + mode, "BRIDGE_READY"]
    if mode == "recover":
        events.extend(["EXT4 journal_recovery_needed=1", "EXT4-fs (sda41): recovery complete",
                       "GATED_MOUNT rw replay=1"])
    else:
        events.extend(["EXT4 journal_recovery_needed=0", "GATED_MOUNT rw replay=0"])
    events.extend([f"USERSPACE {mode} pid1=systemd", "ISOLATION_OK"])
    if mode in ("test", "cut"):
        events.extend(["VM_DNS A reply", "DNS_OK", "SIGNED_INDEX_OK", "SUDO_PLAN_ONLY",
                       "KERNEL_PIN_OK", "Unpacking tree"])
    if mode == "recover":
        events.append("RECOVERY_BEGIN")
    if restart:
        events.extend(["PACKAGES_OK", "SERVER_READY " + mode, "SSH_USER_OK",
                       "SYSTEMD_STOP reaped=1 status=0", "RAM_RESTARTING_DISK supervisor_pid=1",
                       "USERSPACE restart pid1=systemd", "ISOLATION_OK", "DISK_RESTART_OK",
                       "PACKAGES_OK", "SERVER_READY restart", "SSH_USER_OK", "FLOOD_STARTED",
                       "RAM_RETURN ", "RAM_SUBTREE_KILL generation=1", "MEMORY generation=1", "oom_group_kill ",
                       "GATE_CLOSED ", "RAM_DRAINED ", "RAM_END good=1"])
    elif mode == "smoke":
        events.extend(["SERVER_READY smoke", "SSH_USER_OK", "SYSTEMD_STOP reaped=1 status=0",
                       "GATE_CLOSED ", "RAM_END good=1"])
    cursor = 0
    for event in events:
        pos = text.find(event, cursor)
        if pos == -1:
            raise ValueError(f"check={event} measured=missing limit=ordered")
        cursor = pos + len(event)
    for key in ("SUPERVISOR phase=", "SSH_USER_OK", "ISOLATION_OK", "PACKAGES_OK",
                "GATE_CLOSED ", "RAM_END ", "REFUSE ", "CHECK command_line="):
        check(key, text.count(key), sum(e.startswith(key) for e in events))

    receipts = []

    def record(key, pattern):
        lines = [s for s in text.splitlines() if s.startswith(key + " ")]
        check(key, len(lines), 1)
        row = re.fullmatch(key + " " + pattern, lines[0])
        check(key + "_format", row is not None, True)
        receipts.append(lines[0])
        return tuple(map(int, row.groups()))

    def within(key, value, low, high):
        if not low <= value <= high:
            raise ValueError(f"check={key} measured={value} limit={low}..{high}")

    if restart:
        memory = text.split("MEMORY generation=1", 1)[1].split("CYCLE phase=restart", 1)[0]
        for key in ("oom_kill", "oom_group_kill"):
            rows = re.findall(rf"^{key} (\d+)$", memory, re.MULTILINE)
            check(key + "_rows", len(rows), 1)
            within(key, int(rows[0]), 1, 2**64 - 1)
        late, feeds = record("RAM_RETURN", r"late_ms=(\d+) feeds=(\d+) oom_kill=1")
        within("late_ms", late, 0, model.max_late_ms - 1)
        within("stress_feeds", feeds, model.return_s * 1000 // model.feed_ms - 2, 2**32 - 1)
    if mode != "cut":
        blocks, = record("GATE_CLOSED", r"commands=\d+ blocks=(\d+) flushes=\d+ pending=0 denied=0")
        within("blocks", blocks, 1, model.blocks)
        if restart:
            margin, = record("RAM_DRAINED", r"margin_ms=(-?\d+)")
            within("margin_ms", margin, 0, model.drain_s * 1000)
        gap, = record("RAM_END", r"good=1 feeds=\d+ max_ms=(\d+)")
        within("feed_gap_ms", gap, 1, model.feed_ms + model.max_late_ms)
    return dict(mode=mode, events=events, ram_mib=model.ram_mib,
                gate=model.loader, receipts=receipts)
