"""Check the completeness of a captured H0 Wi-Fi enumeration report."""

import argparse
import hashlib
import re
from pathlib import Path

MAX_REPORT_BYTES = 32 * 1024
BOOT = rb"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}"


def check_report(data: bytes, ssh_exit: int, expected_boot: str | None = None) -> str:
    """Return the body digest. Hardware claims require the actual sample contents."""
    if ssh_exit != 0:
        raise ValueError(f"SSH exited with status {ssh_exit}")
    if len(data) > MAX_REPORT_BYTES or not data.endswith(b"\n"):
        raise ValueError("report exceeds size limit or lacks final newline")
    body, separator, seal = data.rpartition(b"\nREPORT_SHA256 ")
    if not separator or not re.fullmatch(rb"[0-9a-f]{64}\n", seal):
        raise ValueError("missing report digest")
    body += b"\n"
    digest = hashlib.sha256(body).hexdigest()
    if digest.encode() != seal.rstrip(b"\n"):
        raise ValueError("report digest differs")

    lines = body.splitlines()
    boot = re.fullmatch(rb"BOOT (" + BOOT + rb")", lines[0])
    if not boot or (expected_boot is not None and boot[1].decode() != expected_boot):
        raise ValueError("boot identity missing or different")

    starts = [i for i, line in enumerate(lines) if line.startswith(b"SAMPLE ")]
    end_status = re.fullmatch(rb"END load_rc=(\d+|unrun) registered=[01] samples=3", lines[-1])
    if len(starts) != 3 or not end_status:
        raise ValueError("incomplete sample sequence")
    prelude = lines[1:starts[0]]
    if not prelude or not prelude[0].startswith(b"BEGIN "):
        raise ValueError("missing producer start")
    arm = [line for line in prelude if line.startswith(b"GPIO arm_rc=")]
    qmp = [line for line in prelude if line.startswith(b"QMP ")]
    if len(arm) != 1 or not re.fullmatch(rb"GPIO arm_rc=\d+", arm[0]):
        raise ValueError("missing GPIO observer status")
    if len(qmp) != 1 or qmp[0][4:] != lines[-1][4:-len(b" samples=3")]:
        raise ValueError("QMP start and end statuses differ")
    gate = [line for line in lines if line.startswith(b"WLAN_GATE ")]
    if gate:
        if len(gate) != 1 or prelude[-2:] != [gate[0], qmp[0]]:
            raise ValueError("unexpected WLAN gate record")
        result = re.fullmatch(rb"WLAN_GATE insmod_rc=(0|[1-9][0-9]{0,2})", gate[0])
        if not result or int(result[1]) > 255:
            raise ValueError("invalid WLAN gate insertion status")
        if (result[1] != b"0") != (end_status[1] == b"unrun"):
            raise ValueError("QMP attempt differs from WLAN gate result")
        if end_status[1] != b"unrun" and (
            not re.fullmatch(rb"0|[1-9][0-9]{0,2}", end_status[1]) or int(end_status[1]) > 255
        ):
            raise ValueError("invalid QMP insertion status")
    elif end_status[1] == b"unrun":
        raise ValueError("skipped QMP insertion lacks WLAN gate result")
    for n, (start, end) in enumerate(zip(starts, [*starts[1:], len(lines) - 1])):
        if not re.fullmatch(fr"SAMPLE {n} uptime=[0-9]+(?:\.[0-9]+)?".encode(), lines[start]):
            raise ValueError("unexpected sample ordinal or uptime")
        sample = lines[start + 1:end]
        snapshots = [line for line in sample if line.startswith(b"GPIO_SNAPSHOT ")]
        wanted = [f"GPIO_SNAPSHOT {n}".encode()] if arm[0] == b"GPIO arm_rc=0" else []
        if snapshots != wanted:
            raise ValueError("GPIO snapshot differs from observer status or sample ordinal")
        if sum(line.startswith(b"TARGET rc=") for line in sample) != 1:
            raise ValueError("sample lacks a unique target observation")
    return digest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("--ssh-exit", type=int, required=True)
    parser.add_argument("--expected-boot")
    args = parser.parse_args()
    try:
        with args.capture.open("rb") as stream:
            data = stream.read(MAX_REPORT_BYTES + 1)
        digest = check_report(data, args.ssh_exit, args.expected_boot)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(f"complete samples=3 sha256={digest}")


if __name__ == "__main__":
    main()
