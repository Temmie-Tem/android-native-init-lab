"""Decode a single sampled boot's GPIO traversal and first-flush path."""
import re
from tlmm_reserved_h0 import EXTRA, FLUSH, decode, frames


def report(value):
    gpio, flush = divmod(value, 256)
    # Low eight bits record open/call, then either an idle return or a barrier.
    if gpio not in (0, 1, 3, 7) or flush not in (0, 1, 3, 7, 67, 71, 11, 27, 59, 187):
        raise ValueError("impossible milestone prefix")
    return dict(gpio19_return=bool(gpio & 1), gpio24_before=bool(gpio & 2),
                gpio24_return=bool(gpio & 4), wait_completed=bool(flush & 32),
                outer_return=True if flush & 128 else False if flush & 64 else None)


def acm(payload, serial, nonce):
    """One bounded capture from the same previously identified ACM endpoint."""
    if not re.fullmatch("[0-9a-f]{32}", nonce) or serial != "y2q-" + nonce or len(payload) > 512:
        raise ValueError("unexpected ACM identity or size")
    build = nonce.encode()
    banner = b"S20PLUS_Y2Q_MAINLINE_V1 id=" + build + b" pid=1 stage=ACM_READY"
    states = set()
    paired = False
    lines = payload.split(b"\n")
    for i, line in enumerate(lines[1:-1], 1):
        if not line.startswith(b"Y2Q5"):
            continue
        record = re.fullmatch(b"Y2Q5 " + build + rb" ([0-9a-f]{3})", line)
        if record is None:
            raise ValueError("foreign or malformed complete ACM status")
        value = int(record[1], 16)
        if report(value)["outer_return"] is None:
            raise ValueError("incomplete first flush in PID1 status")
        states.add(value)
        if i >= 2 and lines[i-2:i] == [banner, b""]:
            paired = True
        elif i >= 3:
            raise ValueError("ACM status without its adjacent build banner")
    if len(states) > 1:
        raise ValueError("inconsistent PID1 reports")
    if not paired:
        return None
    return report(states.pop())


def retained(window, nonce):
    """Keep each authenticated slot independent, including across fixed anchors."""
    result = []
    for row in decode(window, nonce):
        gpio = sum(1 << i for i, flag in enumerate(EXTRA) if flag in row["worker"])
        flush = sum(1 << i for i, flag in enumerate(FLUSH[:8]) if flag in row["flush"])
        result.append(report(gpio * 256 + flush))
    return result


def return_snapshot(raw, nonce):
    """Offline whole-stock-snapshot reader. Preserve individual authoritative slots."""
    from reserved_return_reader import direction as historical
    from tlmm_gpio_h0 import digest

    if len(raw) != 2097136 or not re.fullmatch("[a-f0-9]{32}", nonce):
        raise ValueError("expected a complete returned log and a build key")
    rs4 = "5e7ad80b2e173bd30afe3f2a1e1be471"
    direction_key = "7d2c92216fc4a5bbc9be4efa08ee5720"
    old_keys = {historical.PREVIOUS_KEY, direction_key, rs4}
    if nonce in old_keys:
        raise ValueError("current key aliases history")
    found, old, ignored = [], 0, 0
    tags = re.compile(b"TLFIXED2|TLEPOCH2|TLP2|TLW2|TLD3")
    pos = 0
    while match := tags.search(raw, pos):
        if old + len(found) >= 256:
            raise ValueError("too many retained windows")
        start = match.start()
        window = bytes(raw[start:start + 240])
        if match.group() not in (b"TLFIXED2", b"TLEPOCH2") or len(window) != 240:
            raise ValueError("orphan slot or truncated anchor")
        key = window[8:24].hex()
        if key not in old_keys and key != nonce:
            raise ValueError("unrecognized build")
        if key == direction_key:
            historical.direction.decode(window, key)
        elif key == historical.PREVIOUS_KEY:
            historical.gpio.offline.decode(window, key)
        else:
            rows = retained(window, key)
        instance = digest(window[24:40], bytes.fromhex(key))
        # The authenticated anchor owns its payload. Only authenticated slots
        # own embedded signatures. A torn current slot owns only its header.
        owned = [(0, 80)]
        for index in range(4):
            at = 80 + 40 * index
            slot = window[at:at + 40]
            allowed = {b"TLP2"} if index < 2 else {b"TLW2"}
            if index >= 2 and key == direction_key:
                allowed.add(b"TLD3")
            if slot[:4] in allowed:
                if digest(slot[:24], instance) == slot[24:]:
                    owned.append((at, at + 40))
                elif key == nonce:
                    ignored += 1
                    owned.append((at, at + 4))
                else:
                    raise ValueError("torn historical slot")
        for tag in tags.finditer(raw, start, start + 247):
            lo, hi = tag.start() - start, tag.end() - start
            if lo < 240 and not any(a <= lo and hi <= b for a, b in owned):
                raise ValueError("unowned slot signature")
        if key == nonce:
            found.append(rows)
        else:
            old += 1
        pos = start + 240
    return dict(windows=found, historical_windows=old, torn_slots=ignored)
