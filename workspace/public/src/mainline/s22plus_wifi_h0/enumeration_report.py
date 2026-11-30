"""Check the completeness of a captured H0 Wi-Fi enumeration report."""

import argparse
import hashlib
import re
from pathlib import Path

MAX_REPORT_BYTES = 32 * 1024
BOOT = rb"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}"


def _sealed(data: bytes, ssh_exit: int, label: bytes, expected_boot: str | None):
    if ssh_exit != 0:
        raise ValueError(f"SSH exited with status {ssh_exit}")
    if len(data) > MAX_REPORT_BYTES or not data.endswith(b"\n"):
        raise ValueError("report exceeds size limit or lacks final newline")
    body, separator, seal = data.rpartition(b"\n" + label + b" ")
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

    return lines, digest, boot[1].decode()


def _check_samples(lines: list[bytes]) -> None:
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


def check_report(data: bytes, ssh_exit: int, expected_boot: str | None = None) -> str:
    """Return the early body digest after checking its three samples."""
    lines, digest, _ = _sealed(data, ssh_exit, b"REPORT_SHA256", expected_boot)
    _check_samples(lines)
    return digest


def check_pair(early: bytes, early_exit: int, late: bytes, late_exit: int,
               expected_boot: str | None = None) -> tuple[str, str]:
    """Join two sealed command receipts. The caller interprets the observations."""
    first, early_digest, boot = _sealed(early, early_exit, b"REPORT_SHA256", expected_boot)
    _check_samples(first)
    second, late_digest, _ = _sealed(late, late_exit, b"LATE_SHA256", boot)
    for lines in (first, second):
        if any(line.startswith(b"BOOT ") for line in lines[1:]):
            raise ValueError("multiple boot records")

    # The watcher can exit before printing a window, or partway through one.
    # In either case the shell still runs the platform observer.
    terminals = [i for i, line in enumerate(second) if re.fullmatch(
        rb"WINDOW_END observed_us=[0-9]+ scans=[0-9]+ root=[01] endpoint=[01]"
        rb"|WATCH_ERROR rc=[1-9][0-9]*", line)]
    snapshots = [i for i, line in enumerate(second) if line.startswith(b"rc=")]
    if len(terminals) != 1 or snapshots != [terminals[0] + 1]:
        raise ValueError("missing or ambiguous late watcher result or platform snapshot")
    if not re.fullmatch(rb"rc=[0-9]+ bridges=[0-9]+ matches=[0-9]+ binding=\S+ state=\S+(?: .*)?",
                        second[snapshots[0]]):
        raise ValueError("invalid late platform snapshot")
    return early_digest, late_digest


def _read_capture(path: Path) -> bytes:
    with path.open("rb") as stream:
        return stream.read(MAX_REPORT_BYTES + 1)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("--ssh-exit", type=int, required=True)
    parser.add_argument("--expected-boot")
    parser.add_argument("--late-capture", type=Path)
    parser.add_argument("--late-ssh-exit", type=int)
    args = parser.parse_args()
    if (args.late_capture is None) != (args.late_ssh_exit is None):
        parser.error("--late-capture and --late-ssh-exit must be supplied together")
    try:
        data = _read_capture(args.capture)
        if args.late_capture is not None:
            early, late = check_pair(data, args.ssh_exit, _read_capture(args.late_capture),
                                     args.late_ssh_exit, args.expected_boot)
            print(f"same_boot=1 early_sha256={early} late_sha256={late}")
            return
        digest = check_report(data, args.ssh_exit, args.expected_boot)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(f"complete samples=3 sha256={digest}")


if __name__ == "__main__":
    main()
