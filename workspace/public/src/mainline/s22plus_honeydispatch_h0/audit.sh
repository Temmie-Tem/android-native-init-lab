# Guest evidence. Run before and after the destructive VM-only comparison.
set -eu
export SYSTEMD_COLORS=0 SYSTEMD_URLIFY=0
units="hd-web.service hd-collector.service hd-pcap.service hd-archive.service hd-summary.service hd-daily.service hd-rotate.service nginx.service nftables.service"
systemctl show $units -p Id -p Result -p NRestarts -p MemoryPeak -p CPUUsageNSec -p ActiveState
systemctl list-timers 'hd-*' --no-pager
systemctl --failed --no-legend
journalctl --disk-usage
journalctl -b -k --no-pager -g 'Out of memory|Killed process|oom-kill|segfault' || :
systemd-analyze security --no-pager $units
for name in hd-web hd-collector hd-pcap nginx; do
    pid=$(systemctl show --value -p MainPID "$name")
    echo "$name"
    grep -E '^(NoNewPrivs|Seccomp|CapEff|Uid):' "/proc/$pid/status"
done
find /hdstore -name body.bin -printf '%m %u %s\n' -exec sha256sum {} \;
for job in archive summary daily rotate; do
    printf '%s completions ' "$job"
    journalctl -b -u hd-"$job".service -o cat --no-pager | grep -c '^Finished ' || :
done
