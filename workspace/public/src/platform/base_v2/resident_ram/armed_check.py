"""Match the RAM health trace against W12 counters, owner changes and PSCI."""
import re

from ram_build import read, require


def validate_armed(folder, mode, log, *, duration=None):
    def one(pattern):
        hits=re.findall('^'+pattern+'$',log,re.M)
        require(len(hits)==1,'expected one '+pattern)
        return hits[0]

    psci=re.findall(r'PSCI Call x0=0x0*8400000([89]) ',(folder/'psci.log').read_text())
    require(psci==(['9'] if mode in ('between','blocked') else ['8']),'wrong VM termination')
    guardian=int(one(rf'VM guardian ready ms=(\d+) mode={mode}'))
    arm=int(one(r'VM armed ms=\d+ arm_us=(\d+) starts=1 pings=0 stops=0'))
    checks=re.findall(r'^BASE_CHECK stage=12 step=(\d+) ok=1 errno=0 ms=(\d+) value=0 2147483649 \d{1,3} 0$',log,re.M)
    times=[int(t) for _,t in checks]
    require('WREG2 REGISTERED uids=ff states=ff' in log and 'ok=0' not in log and
            re.findall(r'^BASE_CHECK stage=(\d+)',log,re.M)==['3','4','7']+['12']*len(times) and
            times and guardian<=arm//1000<=times[0]<arm//1000+1000 and
            all(0<=b-a<15000 for a,b in zip(times,times[1:])),'watchdog gap or state')
    feeds=[int(t) for t in re.findall(r'^RAM feed \d+ (\d+) ',log,re.M)]
    if mode not in ('normal','blocked'):
        require('VM finishing' not in log and 'G0Q_RAM_PARK error=0' not in log and
                not (folder/'shutdown.json').exists(),'unexpected success')
    if mode=='between':
        require(len(times)==1 and not feeds and 'RESTART2' not in log and 'SOAK return' not in log,
                'early stall fed or returned')
        print('VM early bite PASS',arm,'us')
        return

    restart=int(one(r'VM intercepted RESTART2 download ms=(\d+)'))
    released=int(one(r'VM released ms=(\d+) fds=0 owner=0'))
    one(r'VM queued ms=\d+ fds=0 owner=0')
    one(r'VM parent ms=\d+ fds=1 owner=1')
    counters=rf' ms=\d+ arm_us={arm} starts=1 pings={len(times)-1} stops=0'
    one('VM end'+counters)
    require(60000<=released<105000 and times[-1]<=restart<times[-1]+32000,'handoff or return')
    if mode!='miss':
        received,pid=map(int,one(r'VM coordinator ms=(\d+) fds=1 owner=(\d+)'))
        require(pid>1 and released<=received<released+1200,'wrong owner')
    if mode in ('miss','start'):
        one(r'SOAK return active=0 armed='+str(int(mode=='start'))+r' rows=0 ms=\d+')
        require(not feeds and times[-1]<=released and 'SOAK long' not in log and
                (restart-released>=1200 if mode=='miss' else 'RAM stalled startup' in log),
                'unexpected startup progress')
    else:
        ready=int(one(r'RAM systemd ready (\d+)'))
        one(r'SOAK long \d+')
        require(feeds and received<=ready<=feeds[0]<105000 and times[-len(feeds)-1]<=released and
                all(int(step)==i and 0<=int(t)-feeds[i]<1000
                    for i,(step,t) in enumerate(checks[-len(feeds):])),'unaccounted service ping')
        if mode in ('hung','http'):
            one(r'SOAK return active=1 armed=1 rows=1 ms=\d+')
            marker='RAM frozen '+('PID 1' if mode=='hung' else 'HTTP')
            require(marker in log and log.rfind('RAM feed')<log.index(marker) and
                    len(feeds)==1 and restart-feeds[0]<15000,'feed after freeze')
        else:
            rows=(duration//30+1 if duration else 61) if mode=='normal' else 11
            one(rf'SOAK return active=1 armed=1 rows={rows} ms=\d+')
            one(rf'VM finish ms=\d+ fds=1 owner={pid}')
            one('VM finish'+counters)
            ms,last,n=map(int,one(r'VM finishing ms=(\d+) last=(\d+) kicks=(\d+)'))
            proof=read(folder/'verified.json')
            note=proof['shutdown']
            require(note['armed'] and not note['disabled'] and proof['report']['samples']==rows and
                    (ms,last,n)==(note['ms'],note['last_feed_ms'],note['kicks']) and
                    n==len(feeds) and last==feeds[-1] and last<=ms<last+15000 and ms<=restart and
                    'G0Q_RAM_PARK error=0' in log,'armed finish mismatch')
            if mode=='blocked':
                one('VM blocked'+counters)
                lag=(read(folder/'exit.json')['ns']-read(folder/'shutdown.json')['at'])/1e6
                require(abs(lag+ms-last-32000)<1500,'wrong bite time')
    print('VM',mode,'PASS',arm,'us',len(feeds),'service kicks, restart at',restart,'ms')
