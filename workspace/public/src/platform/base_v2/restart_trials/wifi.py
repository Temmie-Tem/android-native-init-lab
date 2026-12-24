"""restart2 only. The independent station predicates are inherited verbatim."""
from pathlib import Path

HERE=Path(__file__).resolve().parent


def station(script,vm):
    if vm:
        # Virtio completes too quickly to exercise the real silent-reply race.
        # Account for the board's ~7 s longer bootstrap on both boots.
        old='    event p\n'
        new='    /network/busybox sleep 7\n'+old
    else:
        old='''    i=0
    until ap=$(matched); do i=$((i+1)); [ "$i" -lt 45 ] || exit 1; "$b" sleep 1; done
'''
        new=(HERE/'association.sh').read_text()
        repair='if [ "$((tries%6))" = 0 ]'
        if script.count(repair)!=1:
            raise ValueError(f'check=repair_hook value={script.count(repair)} limit=1')
        script=script.replace(repair,'if [ ! -e /run/restart-leaving ] && [ "$((tries%6))" = 0 ]')
    if script.count(old)!=1:
        raise ValueError(f'check=association_hook value={script.count(old)} limit=1')
    return script.replace(old,new)
