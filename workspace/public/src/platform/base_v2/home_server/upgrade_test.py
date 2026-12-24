"""Run the stopped-C permission change against disposable ordinary files only."""
import json
import os
from pathlib import Path
import subprocess as sp
import tempfile

HERE=Path(__file__).resolve().parent
BASE=HERE.parent/'diskroot/slots'
C=r'''
#define _GNU_SOURCE
#include <stdlib.h>
#include <unistd.h>
#include <errno.h>
#include <stdio.h>
#include <stdint.h>
#include <sys/syscall.h>
#include <sys/stat.h>
#include <sys/xattr.h>
#include <linux/openat2.h>
#include <string.h>
#include <fcntl.h>
static int count;
static int s7_random(char *tmp) {sprintf(tmp,"test-%d",count);return 0;}
static int problem(const char *key,long long got,long long want){
    printf("check=%s measured=%lld limit=%lld\n",key,got,want);return EIO;
}
static int s7_admit(void){return 1;}
static void acm_note(const char *label,int value){count++;}
'''
MAIN=r'''
int main(void){
    int result=s7_upgrade(AT_FDCWD);
    printf("rc=%d changed=%d\n",result,count);
    return result;
}
'''


def test():
    plant=(BASE/'plant.inc').read_text()
    code=plant[plant.index('static int slot_file'):plant.index('static int vacant')]
    # Only substitute the model UID/GID and the immutable input directory.
    src=(HERE/'upgrade.inc').read_text().replace('"/s7/','"s7/')
    cli=(HERE/'configure.sh').read_text().split("<<'CLI'\n")[1].split('\nCLI\n')[0]+'\n'
    defaults='static const char next_cli[]='+json.dumps(cli)+';\n'+(HERE/'defaults.inc').read_text()
    src=src.replace('#include "defaults.inc"',defaults)
    src=src.replace('st.st_uid || st.st_gid','st.st_uid!=getuid() || st.st_gid!=getgid()')
    code=C+code+src+MAIN
    with tempfile.TemporaryDirectory() as scratch:
        root=Path(scratch)
        for cc in ('cc','aarch64-linux-gnu-gcc'):
            sp.run([cc,'-Os','-Wall','-Werror','-x','c','-','-o',root/cc],input=code,text=True,check=True)
            sp.run(['file',root/cc],check=True)
        (root/'s7').mkdir()
        files=[root/'C/etc/resolv.conf',root/'C/etc/apt/preferences.d/90-no-boot']
        files[1].parent.mkdir(parents=True)
        a,b=files
        etc=a.parent
        zone=etc/'localtime'
        zone.symlink_to('/usr/share/zoneinfo/Etc/UTC')
        apt=root/'C/usr/local/bin/apt'
        get=apt.with_name('apt-get')
        apt.parent.mkdir(parents=True)
        old=''.join(cli.splitlines(True)[:2]+cli.splitlines(True)[-1:])
        for p in (apt,get):
            p.write_text(old)
            p.chmod(0o555)
        for source,target in zip(('resolv','pins'),files):
            target.write_text(source)
            target.chmod(0o400)
            (root/'s7'/source).write_text(source)
        def check(rc,changes):
            p=sp.run([root/'cc'],cwd=root,text=True,capture_output=True,timeout=4)
            assert not p.returncode if rc==0 else p.returncode>0
            assert f'changed={changes}\n' in p.stdout and (rc==0 or 'check=' in p.stdout),p
        check(0,5)
        assert os.readlink(zone)=='/usr/share/zoneinfo/Asia/Seoul'
        assert all(p.read_text()==cli and (p.stat().st_mode&0o7777)==0o555 for p in (apt,get))
        zone.unlink()
        zone.symlink_to('/usr/share/zoneinfo/Asia/Tokyo')
        get.unlink()
        get.write_text('operator')
        check(0,0)
        assert os.readlink(zone).endswith('/Tokyo') and get.read_text()=='operator'
        assert [p.stat().st_mode&0o7777 for p in files]==[0o644]*2
        t=[p.stat().st_ctime_ns for p in files]
        check(0,0)
        assert [p.stat().st_ctime_ns for p in files]==t
        a.chmod(0o400)
        check(0,1)
        for p in files:p.chmod(0o400)
        b.chmod(0o600)
        b.write_text('user edited')
        b.chmod(0o400)
        check(1,0)
        b.chmod(0o640)
        check(1,0)
        b.unlink()
        b.symlink_to(a)
        check(1,0)
        b.unlink()
        os.link(a,b)
        check(1,0)
        b.unlink()
        os.mkfifo(b)
        check(1,0)
        b.unlink()
        b.parent.rmdir()
        b.parent.symlink_to(root/'s7')
        check(1,0)
        assert a.stat().st_mode&0o7777==0o400
        print('Two legacy, operator-fixed, partial, idempotence, changed, mode, links, FIFO and ancestor PASS')


if __name__=='__main__':test()
