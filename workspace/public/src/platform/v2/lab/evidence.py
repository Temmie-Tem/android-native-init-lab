"""Strict, versioned serial decoder. A clean process exit alone proves nothing."""
from .files import require, sha
from .plan import request


def numbers(parts, count):
    require(len(parts) == count and all(s.isdigit() and len(s) <= 20 and
            (s == b"0" or s[:1] != b"0") for s in parts), "malformed measurement")
    values = [int(x) for x in parts]
    require(max(values) < 2**64, "counter overflow")
    return values


def decode(raw, step, token):
    require(len(raw) <= step["serial_bytes"], "serial exceeds budget")
    require(raw.endswith(b"\n") and b"\0" not in raw, "incomplete trace")
    lines = raw.replace(b"\r\n", b"\n")[:-1].split(b"\n")
    expected = request(step, token).replace(b"LAB2 ", b"LAB2 START ", 1).rstrip(b"\n")
    require(4 <= len(lines) <= step["seconds"]+2 and lines[0] == expected, "guest or request differs")
    units = previous = meter = 0
    for idx, row in enumerate(lines[1:-1], 1):
        parts = row.split(b" ")
        require(parts[:2] == [b"LAB2", b"SAMPLE"], "unexpected serial data")
        seq, elapsed, blocks, readings, age = numbers(parts[2:], 5)
        require(idx == seq and idx*1000 <= elapsed < idx*1000+500 and blocks > units
                and meter <= readings <= 1+elapsed//100 and 0 < readings and age < 1250
                and elapsed-age >= previous, "invalid order or stale meter")
        delta, fresh = elapsed-age-previous, readings-meter
        minimum = 100*(fresh-int(meter == 0))
        require(minimum <= delta <= 1249*fresh, "heartbeat count or time differs")
        if step["fixture"] == "meter-silence":
            require(elapsed-age < 2000, "late heartbeat after silence")
        units, previous, meter = blocks, elapsed-age, readings
    end = lines[-1].split(b" ")
    require(end[:3] == [b"LAB2", b"END", token.encode()] and len(end) == 10, "wrong terminal")
    count, finish, samples, final_age, trigger, stopped = numbers(end[4:], 6)
    require(count == len(lines)-2 and stopped == 1 and meter == samples and
            finish-final_age == previous and finish >= elapsed, "missing termination evidence")
    if step["fixture"] == "normal":
        require(end[3] == b"DONE" and count == step["seconds"] and finish == elapsed and final_age < 1250 and trigger == 0,
                "incomplete workload")
        return dict(outcome="observed", blocks=units, elapsed_ms=finish, samples=samples,
                    blocks_per_s=round(units*1000/finish, 3), unit=step["codec"]["unit"])
    require(end[3] == b"STALE" and 2 <= count <= 3 and 1500 <= previous < 2000 and
            2000 <= trigger < 2250 and 100 <= trigger-previous < 1250 and
            1250 <= final_age < 1750 and finish < 4000, "not the bounded stale-meter fault")
    return dict(outcome="meter_stop", elapsed_ms=finish, age_ms=final_age, samples=samples, trigger_ms=trigger)


def interpret(step, token, data, terminal, start, until):
    require(terminal["reason"] in ("EXIT", "CANCELLED", "TIMEOUT", "OVERFLOW") and
            type(terminal["exit_code"]) is int and type(terminal["ended"]) is int and
            terminal["ended"] >= start, "invalid owner outcome")
    if terminal["reason"] != "EXIT" or terminal["exit_code"] != 0 or terminal["ended"] >= until:
        return dict(outcome="loss", reason=terminal["reason"], exit_code=terminal["exit_code"])
    try:
        result = decode(data, step, token)
        require(terminal["ended"]-start >= (result["elapsed_ms"]-500)*1000000, "impossible elapsed time")
    except ValueError:
        return dict(outcome="no_proof", evidence=sha(data))
    return result
