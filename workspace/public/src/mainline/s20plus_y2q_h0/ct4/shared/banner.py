#!/usr/bin/python3
"""Login-only status. The RAM supervisor publishes a read-only, nonsecret feed."""
from pathlib import Path
import re
import time


def render(feed):
    data=dict(token.split('=',1) for token in feed.split() if '=' in token)
    def number(key,scale=1,fmt='.0f'):
        value=data.get(key,'')
        return format(int(value)/scale,fmt) if re.fullmatch('-?[0-9]{1,18}',value) else 'unknown'
    def choice(key,allowed):
        value=data.get(key,'')
        return value if value in allowed.split() else 'unknown'

    now=int(time.clock_gettime(time.CLOCK_BOOTTIME))
    mark=number('sample_s')
    server7='remaining_s' in data
    if (not server7 and mark=='unknown') or (mark!='unknown' and not 0<=now-int(mark)<=15):
        return 'Server status unavailable (stale telemetry)'
    deadline=number('deadline_s')
    left=str(max(0,int(deadline)-now))+' s' if deadline!='unknown' else 'unknown'
    if server7:
        left=number('remaining_s')+' s'
    soc=number('soc256',256,'.2f')
    voltage=number('uv',1e6,'.3f')
    temp=number('cpu_mc' if server7 else 'peak_mc',1000,'.1f')
    power=choice('charging','off on')
    wifi=choice('wifi','up down repairing')
    source=choice('source','ntp nts rtc')
    disk=choice('disk' if server7 else 'storage',
                'RAM disk-ro disk-rw detached first clean unclean C C-apt-closed waiting-for-utc thermal-stop closing closed prepared preparing')
    reason=choice('last_stop','none supervisor-test deadline thermal power watchdog manual crash restart first unclean clean heat operator budget timer')
    listeners=set()
    try:
        for row in Path('/proc/net/tcp').read_text().splitlines()[1:]:
            fields=row.split()
            if len(fields)>3 and fields[3]=='0A':
                listeners.add(int(fields[1].split(':')[-1],16))
    except OSError:
        pass
    app='listening' if 18080 in listeners and Path('/run/hdapp/http.sock').exists() else 'unavailable'
    ssh='listening' if (2222 if server7 else 2223) in listeners else 'unavailable'
    return (f'Server status   remaining {left}   Wi-Fi {wifi}   storage {disk}\n'
            f'SoC peak {temp} C   battery {soc}% {voltage} V   charging {power}\n'
            f'UTC {source}   last step {number("step_ms")} ms   post-set offset {number("residual_us")} us\n'
            f'HoneyDispatch {app}   SSH {ssh}   last inner stop {reason}')


if __name__=='__main__':
    try:
        feed=Path('/run/server7/status')
        if not feed.exists():
            feed=Path('/board/status')
        text=feed.read_text()
        extra=feed.with_name('telemetry')
        if extra.exists():
            text+=' '+extra.read_text()
        print(render(text))
    except OSError:
        print('Server status unavailable')
