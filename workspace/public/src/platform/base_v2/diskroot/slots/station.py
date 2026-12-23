"""Apply the retained route diagnostics and one independent association retry."""
import hashlib
from pathlib import Path
import subprocess as sp
import tempfile
from shutil import which

HERE=Path(__file__).resolve().parent
MAIN=HERE.parents[6].parent/'android-native-init-lab'
PATCH=MAIN/'workspace/public/src/platform/base_v2/perf/ncm-preroute.patch'


def diagnostics(board):
    if hashlib.sha256(PATCH.read_bytes()).hexdigest()!='59f6e3d2c5dc3af7f67b8f1c8ae27f38acc6c2d99d69233b56f08e3a96fbe981':
        raise ValueError('station diagnostics changed')
    sp.run(['patch','--fuzz=0','--batch','--forward','-p1','-i',PATCH],cwd=board,check=True)


def association(original):
    if hashlib.sha256(original).hexdigest()!='163f4e500226db7444ee128c89561271ec1755afb16d377c67c245ea243bd444':
        raise ValueError('station profile changed')
    a=original.index(b'    i=0\n    until ap=$(matched);')
    b=original.index(b'    event p\n',a)
    data=original[:a]+(HERE/'association.sh').read_bytes()+original[b:]
    sp.run([which('busybox'),'sh','-n'],input=data,check=True)
    return data


def test():
    with tempfile.TemporaryDirectory() as root:
        # Same shell code, stub controller and no sleeping or real sockets.
        script=(HERE/'association.sh').read_text().replace('/run/net/wpa_cli','controller')
        script=script.replace('/dev/kmsg','log').replace('"$b" sleep 1',':')
        shell='''set -eu
b=busybox
matched(){ [ "$i" -ge "$goal" ] || return 1; echo confirmed; }
controller(){
    case "$7" in
    status) printf '%s\\n' "$states" ;;
    reassociate) echo attempt >>requests; echo "$reply"; return "$error" ;;
    *) exit 4 ;;
    esac
}
'''+script+'\ntest "$ap" = confirmed\n'
        tests=[('COMPLETED',0,0),('SCANNING',8,0),('4WAY_HANDSHAKE',5,0),('ASSOCIATING',9,0),
               ('DISCONNECTED',8,1),('INACTIVE',44,1),('DISCONNECTED',45,1),
               ('DISCONNECTED\nwpa_state=COMPLETED',8,0),('UNKNOWN',8,0),('INACTIVE',4,0)]
        for error,reply in [('0','OK'),('0','FAIL'),('1','')]:
            for state,goal,count in tests:
                path=Path(root)/'requests'
                path.write_text('')
                (path.parent/'log').write_text('')
                result=sp.run(['busybox','sh'],text=True,input=shell,cwd=root,
                              env={'PATH':'/usr/bin:/bin','goal':str(goal),'states':'wpa_state='+state,
                                   'error':error,'reply':reply})
                assert len(path.read_text().splitlines())==count and result.returncode==(goal>=45),(state,goal)
                if count and goal<45:
                    assert f'value={int(reply!="OK")} expected=0' in (path.parent/'log').read_text()
    print(len(tests)*3,'association cases PASS')


if __name__=='__main__':test()
