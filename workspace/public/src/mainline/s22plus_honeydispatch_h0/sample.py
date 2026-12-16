"""Run in guest. Sample all workers in each service cgroup, including nginx."""
import errno
import json
from pathlib import Path
import os
import time

services = ["nginx", "hd-web", "hd-pcap", "hd-collector", "hd-archive",
            "hd-summary", "hd-daily", "hd-rotate", "systemd-journald"]
paths = ["/srv/HoneyDispatch/storage/logs/ingest", "/srv/HoneyDispatch/storage/logs/archive",
         "/srv/HoneyDispatch/storage/logs/app", "/srv/HoneyDispatch/storage/reports",
         "/var/log/hd", "/var/lib/hdpcap", "/var/log/journal", "/hdstore"]


def counters(path):
    return {k: int(v) for k, v in (x.split() for x in path.read_text().splitlines())}


def service(name):
    group = Path("/sys/fs/cgroup/system.slice") / (name + ".service")
    rss = fds = 0
    try:
        cpu = counters(group / "cpu.stat")["usage_usec"]
        oom = counters(group / "memory.events")["oom_kill"]
        pids = (group / "cgroup.procs").read_text().split()
        for pid in pids:
            p = Path("/proc") / pid
            rss += int((p / "statm").read_text().split()[1]) * os.sysconf("SC_PAGE_SIZE")
            fds += len(list((p / "fd").iterdir()))
        return dict(cpu=cpu, oom=oom, rss=rss, fds=fds, pids=pids)
    except OSError as exc:
        # A oneshot can remove its cgroup between open and read.
        if exc.errno in (errno.ENODEV, errno.ENOENT, errno.ESRCH):
            return None
        raise


def sizes(path):
    out = []
    for f in Path(path).rglob("*"):
        try:
            if f.is_file():
                s = f.stat()
                out.append((s.st_size, s.st_blocks * 512))
        except FileNotFoundError:
            continue
    return [len(out), sum(x for x, _ in out), max([x for x, _ in out], default=0),
            sum(y for _, y in out)]


def sample():
    fs = os.statvfs("/")
    return dict(t=time.time(), load=os.getloadavg(), disk=(fs.f_blocks - fs.f_bfree) * fs.f_frsize,
                cpu=list(map(int, Path("/proc/stat").read_text().splitlines()[0].split()[1:9])),
                svc={s: service(s) for s in services}, sizes={p: sizes(p) for p in paths},
                defaults=sum(x.startswith("00000000") for x in
                             [line.split()[1] for line in Path("/proc/net/route").read_text().splitlines()[1:]]))


if __name__ == "__main__":
    print(json.dumps(sample(), separators=(",", ":")))
