// SPDX-License-Identifier: GPL-2.0-only
/* Standalone QEMU virt initramfs. No host filesystems, network or storage. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <glob.h>
#include <stdio.h>
#include <string.h>
#include <sys/klog.h>
#include <sys/mount.h>
#include <sys/reboot.h>
#include <sys/syscall.h>
#include <termios.h>
#include <unistd.h>

int main(void)
{
	static char buf[1 << 20];
	glob_t g = {0};
	int tty, fd, rc, n;
	char *line, *save;

	if (getpid()!=1) return 1;
	mount("devtmpfs","/dev","devtmpfs",0,NULL);
	mount("sysfs","/sys","sysfs",0,NULL);
	tty=open("/dev/ttyAMA0",O_WRONLY|O_NOCTTY);
	dprintf(tty,"G0Q_BOOT\n");
	fd=open("/model.ko",O_RDONLY);
	rc=syscall(SYS_finit_module,fd,"",0);
	if (rc) dprintf(tty,"G0Q_FAIL check=load measured=%d limit=0\n",-errno);
	close(fd);
	if (!rc && !glob("/sys/bus/i2c/devices/i2c-*/g0q_snapshot",0,NULL,&g) &&
	    g.gl_pathc==1) {
		fd=open(g.gl_pathv[0],O_RDONLY);
		n=read(fd,buf,sizeof(buf)-1);
		close(fd);
		if (n>0) {
			buf[n]=0;
			dprintf(tty,"G0Q_SYSFS %s",buf);
		}
	}
	n=klogctl(3,buf,sizeof(buf)-1);
	if (n>0) {
		buf[n]=0;
		for (line=strtok_r(buf,"\n",&save);line;line=strtok_r(NULL,"\n",&save)) {
			char *tag=strstr(line,"G0Q_");
			if (tag) dprintf(tty,"%s\n",tag);
			if (strstr(line,"WARNING:")||strstr(line,"BUG:")||strstr(line,"Oops:"))
				dprintf(tty,"G0Q_FAIL check=kernel_warning measured=1 limit=0\n");
		}
	}
	dprintf(tty,"G0Q_END\n");
	tcdrain(tty);
	reboot(RB_POWER_OFF);
	return 1;
}
