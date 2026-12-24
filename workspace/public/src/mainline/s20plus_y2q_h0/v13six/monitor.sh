        break
    fi
done
group=/sys/fs/cgroup/system.slice/ct1.service/third
due=270
while [ "$due" -lt 21600 ]; do
    read -r up rest </proc/uptime
    wait_s=$((due-${up%.*}))
    if [ "$wait_s" -gt 0 ]; then sleep "$wait_s"; fi
    read -r up rest </proc/uptime
    read -r a b c d start ttl generation </run/lease.active
    read -r mem <"$group/memory.current"
    read -r pids <"$group/pids.current"
    oom=$(awk '$1=="oom_kill" {print $2}' "$group/memory.events")
    sys=$(awk '/^MemAvailable:/{m=$2} /^Slab:/{s=$2} /^Shmem:/{t=$2} END {print m,s,t}' /proc/meminfo)
    bytes=$(wc -c </run/light)
    status=$(awk '$1~/^sample_s=/{print $1,$2}' /run/board/status)
    echo SIX tick="$due" real="${up%.*}" kb="$sys" mem="$mem" tasks="$pids" oom="$oom" lease="$start/$ttl/$generation" table="$bytes" "$status"
    due=$((due+300))
done
echo LIGHT_SAMPLE
cat /run/light
echo LIGHT_END
ct1-read | wc -c
echo SIX_READ_END
