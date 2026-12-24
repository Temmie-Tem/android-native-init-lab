"""Run only the guest helper's signature detector on synthetic headers."""
import fcntl
from pathlib import Path
import subprocess as sp
import sys

here = Path(__file__).resolve().parent
d = Path(sys.argv[1]).resolve(strict=True)
assert __debug__ and d in (
    here.parents[4]/'private/analysis/s20-u7c',
    here.parents[4]/'private/analysis/s20-u7cc',
    here.parents[4]/'private/analysis/s20-u8',
    here.parents[4]/'private/analysis/s20-u9',
    here.parents[4]/'private/analysis/s20-c1')
source = (here/'observe7.c').read_text()
body = source[source.index('static const char *identify('):source.index('static int inventory(')]
test = r'''
#include <assert.h>
#include <stdio.h>
#include <string.h>
''' + body + r'''
int main(void) {
    struct sample { unsigned off,len; const char *signature,*kind; };
    static const struct sample cases[] = {
        {1024,4,"\x10\x20\xf5\xf2","f2fs"},
        {1024,4,"\xe2\xe1\xf5\xe0","erofs"},
        {1080,2,"\x53\xef","ext-family"},
        {0,4,"hsqs","squashfs"}, {0,4,"XFSB","xfs"},
        {0,8,"ANDROID!","android-boot"}, {0,8,"VNDRBOOT","vendor-boot"},
        {0,4,"AVB0","avb"}, {0,6,"LUKS\xba\xbe","luks"},
        {4086,10,"SWAPSPACE2","swap"},
    };
    unsigned char buf[4096] = {0};
    for(unsigned i=0;i<sizeof(cases)/sizeof(*cases);i++) {
        const struct sample *v=cases+i;
        memset(buf,0,sizeof(buf));
        memcpy(buf+v->off,v->signature,v->len);
        assert(!strcmp(identify(buf),v->kind));
        buf[v->off]^=1;
        assert(!strcmp(identify(buf),"unknown"));
    }
    memset(buf,0,sizeof(buf)); buf[1080]=0x53; buf[1081]=0xef; buf[1120]=0x40;
    assert(!strcmp(identify(buf),"ext4"));
    for(int i=54;i<=82;i+=28){
        memset(buf,0,sizeof(buf)); memcpy(buf+i,"FAT",3);
        assert(!strcmp(identify(buf),"unknown"));
        buf[510]=0x55; buf[511]=0xaa;
        assert(!strcmp(identify(buf),"vfat"));
    }
    puts("PASS 13 signature cases and 12 negative controls");
}
'''
tmp=d/'tmp'
(tmp/'id7.c').write_text(test)
for cc,arch in [('gcc','native'),('aarch64-linux-gnu-gcc','arm64')]:
    exe=tmp/('id7-'+arch)
    sp.run([cc,'-Wall','-Werror','-O2',tmp/'id7.c','-o',exe],check=True)
    sp.run(['file',exe],check=True)
    if arch=='native':
        sp.run([exe],check=True)
    else:
        with open('/tmp/claude-1000/s/771088834033/scratchpad/vm4.lock','rb') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            sp.run(['qemu-aarch64','-L','/usr/aarch64-linux-gnu',exe],check=True)
