/* VM overlay only. The private peer has no equivalent in BOOT. */
#include <sys/mount.h>
#include <sys/ptrace.h>
#include <sys/wait.h>
static void fixture_fault(void)
{
    int action = number("/action");
    if (action < 1) return;
    if (action != 1) {
        for (int i=0; i<150 && access("/run/sshd.pid", F_OK); i++)
            usleep(200000);
        REQUIRE(!access("/run/sshd.pid",F_OK));
        sleep(3);
        pid_t child = fork();
        REQUIRE(child >= 0);
        if (!child) {
            execl("/bin/sh", "sh", "-c",
                "export PATH=/usr/bin:/bin:/usr/sbin; "
                "echo VM_SYSTEM=$(systemctl is-system-running); "
                "echo VM_STATES=$(systemctl is-active resident.target resident-ssh resident-http resident-station systemd-journald); "
                "grep -q ' cgroup2 ' /proc/mounts && echo VM_CGROUP2; "
                "test \"$(cat /proc/1/comm)\" = systemd && echo VM_SYSTEMD; "
                "test \"$(cat /proc/sys/kernel/hostname)\" = s20-resident && echo VM_HOSTNAME; "
                "test ! -e /dev/sda && echo VM_DISKLESS; "
                "wpa_supplicant -v >/dev/null && iw --version >/dev/null && wpa_cli -v >/dev/null && echo VM_STATION_TOOLS",
                NULL);
            _exit(127);
        }
        int status;
        REQUIRE(waitpid(child,&status,0)==child);
    }
    if (action==3) {
        REQUIRE(!kill(1,SIGSEGV));
        dprintf(2,"VM_SENT_SEGV\n");
        return;
    }
    if (action==1 || action==2) {
        int status;
        REQUIRE(!ptrace(PTRACE_SEIZE,1,NULL,NULL));
        REQUIRE(!ptrace(PTRACE_INTERRUPT,1,NULL,NULL));
        REQUIRE(waitpid(1,&status,__WALL)==1 && WIFSTOPPED(status));
        if (action==1) {
            REQUIRE(!mount("proc", "/proc", "proc", MS_NODEV|MS_NOSUID|MS_NOEXEC, NULL));
        }
        char comm[32]={0};
        int fd=open("/proc/1/comm",O_RDONLY);
        REQUIRE(fd>=0 && read(fd,comm,sizeof(comm)-1)>0);
        close(fd);
        dprintf(2,"VM_STOPPED %s",comm);
        for (;;) pause();
    }
}
