"""Generate six units with common hardening and narrowly scoped exceptions."""
from pathlib import Path
import sys

app = "/srv/HoneyDispatch"
py = "/usr/bin/python3 -B "
collect = (py + "collect.py --collect --ingest-dir /run/hdfeed --queue-db /hdstore/queue.db"
           " --artifact-dir /hdstore/artifacts --state-file /hdstore/state.json"
           " --max-bytes 65536 --timeout-seconds 4 --max-attempts 1 --limit 1 --poll-interval 3")
# No dumpcap dependency. 4 x 1 MB in the VM, one packet of overshoot per file possible.
pcap = "/usr/bin/tcpdump -n -p -i eth0 -U -s 0 -C 1 -W 4 -w /var/lib/hdpcap/ring tcp dst port 80"
jobs = {
    "web": (py + "run.py", "storage /run/honeydispatch", 0),
    "archive": (py + "-m honeypot.archive", "storage /run/hdfeed", 45),
    "summary": (py + "scripts/summarize_logs.py --window 1h --window 24h --write-daily",
                "storage/reports", 300),
    "daily": ("/bin/sh -ec 'exec /usr/bin/python3 -B scripts/daily_analysis.py "
              "--date $(TZ=Asia/Seoul date +%%F)'", "storage/reports", 420),
    "collector": (collect, "/hdstore", 0),
    "pcap": (pcap, "/var/lib/hdpcap", 0),
}


def unit(name):
    command, writable, period = jobs[name]
    writable = " ".join(x if x.startswith("/") else f"{app}/{x}" for x in writable.split())
    user = {"collector": "hdcollect", "pcap": "hdpcap"}.get(name, "hdweb")
    requires = "nftables.service" + (" hdstore.mount" if name == "collector" else "")
    extra = "PrivateNetwork=yes\nRestrictAddressFamilies=AF_UNIX\nCapabilityBoundingSet="
    if name == "archive":
        extra += "\nExecStartPre=" + py + "feed.py"
    if name == "collector":
        extra = """RestrictAddressFamilies=AF_INET AF_UNIX
CapabilityBoundingSet=
IPAddressDeny=any
IPAddressAllow=10.0.2.100/32
NoExecPaths=/hdstore
ExecStartPre=/bin/sh -ec 'findmnt -n -o OPTIONS /hdstore | grep -qw noexec; findmnt -n -o OPTIONS /hdstore | grep -qw nosuid; findmnt -n -o OPTIONS /hdstore | grep -qw nodev'"""
    if name == "pcap":
        extra = """RestrictAddressFamilies=AF_PACKET AF_NETLINK AF_INET AF_UNIX
CapabilityBoundingSet=CAP_NET_RAW
AmbientCapabilities=CAP_NET_RAW"""
    mode = "Type=oneshot\nTimeoutStartSec=180" if period else "Restart=always\nRestartSec=2"
    return f"""[Unit]
Description=HoneyDispatch {name}
After={requires} systemd-tmpfiles-setup.service network.target
BindsTo={requires}

[Service]
{mode}
User={user}
WorkingDirectory={app}
EnvironmentFile=/etc/default/honeydispatch
ExecStart={command}
ReadWritePaths={writable}
UMask=0077
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes
ProtectControlGroups=yes
ProtectKernelLogs=yes
ProtectKernelModules=yes
ProtectKernelTunables=yes
ProtectClock=yes
ProtectHostname=yes
RestrictNamespaces=yes
RestrictRealtime=yes
LockPersonality=yes
MemoryDenyWriteExecute=yes
SystemCallArchitectures=native
RestrictSUIDSGID=yes
SystemCallFilter=@system-service
TasksMax=64
MemoryMax=256M
{extra}

[Install]
WantedBy=multi-user.target
"""


def timer(name, interval):
    return f"""[Unit]
Description=VM interval for {name}
[Timer]
OnActiveSec={interval}s
OnUnitInactiveSec={interval}s
AccuracySec=1s
[Install]
WantedBy=timers.target
"""


if __name__ == "__main__":
    dest = Path(sys.argv[1])
    for name, (_, _, interval) in jobs.items():
        (dest / f"hd-{name}.service").write_text(unit(name))
        if interval:
            (dest / f"hd-{name}.timer").write_text(timer(name, interval))
    (dest / "hd-rotate.timer").write_text(timer("rotate", 60))
