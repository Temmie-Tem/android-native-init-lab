/* VM-only. Exercise the real client, session broker and disk UID. */
#include <pty.h>
static void interactive(void)
{
    assert(!mkdir("/debian",0755) && !mkdir("/debian/slot",0755));
    assert(!symlink("/debian/slot","/slot"));
    mkdir("/dev/pts",0755);
    assert(!mount("devpts","/dev/pts","devpts",MS_NOSUID|MS_NOEXEC,
                  "ptmxmode=0666,mode=0620,gid=5"));
    assert(!chmod("/dev/ptmx",0666));
    uint64_t end=now_ms()+500000;
    while (access(CONTROL,F_OK) && now_ms()<end) usleep(50000);
    assert(!access(CONTROL,F_OK));
    int master,slave;
    assert(!openpty(&master,&slave,NULL,NULL,NULL));
    pid_t child=fork();
    assert(child>=0);
    if (!child) {
        assert(!setsid() || getpid()==getsid(0));
        assert(!ioctl(slave,TIOCSCTTY,0));
        assert(dup2(slave,0)==0 && dup2(slave,1)==1 && dup2(slave,2)==2 && !close_range(3,~0U,0));
        assert(!setgroups(0,NULL) && !setgid(1000) && !setuid(1000));
        execl("/slot-enter","slot-enter",NULL);
        _exit(126);
    }
    close(slave);
    unsigned step=0;
    static char log[262144];
    size_t pos=0;
    struct pollfd p={master,POLLIN,0};
    while (now_ms()<end) {
        if (poll(&p,1,250)!=1) continue;
        ssize_t n=read(master,log+pos,sizeof log-pos-1);
        if (n<=0) break;
        assert(write(2,log+pos,n)==n);
        pos+=n;
#ifdef SERVER6
        if (step==1 && strstr(log,"Unpacking tree") && !access("/heat",F_OK)) {
            life->heat_at=now_ms();
            life->slot_heat=S4_CPU_DRAIN_MC;
            dprintf(1,"VM drain begin=%llu limit=%u\n",(unsigned long long)life->heat_at,S4_DRAIN_MS);
            step=2;
        }
#endif
        if (!step && strstr(log,"lab@s22-")) {
#ifdef SLOT_SUITE
            dprintf(master,"%s","id -u; pwd; bash /run/s4/suite && echo DISK_''OK; exit\n");
#else
            dprintf(master,"id -u; pwd; echo saved > ~/vm-demo; apt install tree && /usr/bin/tree --version && echo DISK_''OK; exit\n");
#endif
            step++;
        }
    }
    close(master);
    int st;
    assert(waitpid(child,&st,0)==child);
#ifdef SERVER6
    if(!access("/heat",F_OK)){
        assert(life->slot_heat && strstr(log,"Thermal shutdown check=cpu_mc"));
        dprintf(1,"VM drain notification PASS\n");
        return;
    }
#endif
    if(st || !strstr(log,"DISK_OK")){
        life->slot_utc=2;
        dprintf(1,"VM shell failed status=%d\n",st);
        return;
    }
    assert(!st && strstr(log,"DISK_OK") && strstr(log,"1000") && strstr(log,"/home/lab"));
    dprintf(1,"VM shell PASS\n");
    life->slot_utc=2; /* The fixture's scheduled end. */
}
