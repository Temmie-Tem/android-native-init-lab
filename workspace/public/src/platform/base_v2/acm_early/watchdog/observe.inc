/* Public VM only. Watchdog counters are updated by the hypercall model. */
static const char *vm_mode;
static unsigned long vm_value(const char *name)
{
    char path[128];
    snprintf(path,sizeof path,"/sys/module/g0q_wdt_lifecycle/parameters/%s",name);
    FILE *f=fopen(path,"r");
    unsigned long v;
    assert(f && fscanf(f,"%lu",&v)==1 && !fclose(f));
    return v;
}
static void vm_counts(const char *where)
{
    dprintf(2,"VM %s ms=%lu arm_us=%lu starts=%lu pings=%lu stops=%lu\n",where,
            now_ms(),vm_value("arm_us"),vm_value("starts"),vm_value("pings"),vm_value("stops"));
}
static void vm_fds(const char *where, int owner)
{
    DIR *all=opendir("/proc");
    struct dirent *p,*e;
    int count=0;
    assert(all);
    while ((p=readdir(all))) {
        int pid=atoi(p->d_name);
        if (pid<=0) continue;
        char path[80];
        snprintf(path,sizeof path,"/proc/%d/fd",pid);
        DIR *fds=opendir(path);
        if (!fds) continue;
        while ((e=readdir(fds))) {
            char name[64]={0};
            if (readlinkat(dirfd(fds),e->d_name,name,sizeof name-1)>0 && !strcmp(name,"/dev/watchdog0")) {
                assert(pid==owner);
                count++;
            }
        }
        closedir(fds);
    }
    closedir(all);
    assert(count==(owner!=0));
    dprintf(2,"VM %s ms=%lu fds=%d owner=%d\n",where,now_ms(),count,owner);
}
static void vm_reboot(long call, unsigned a, unsigned b, unsigned cmd, const char *reason)
{
    assert(call==SYS_reboot && a==LINUX_REBOOT_MAGIC1 && b==LINUX_REBOOT_MAGIC2 &&
           cmd==LINUX_REBOOT_CMD_RESTART2 && !strcmp(reason,"download"));
    dprintf(2,"VM intercepted RESTART2 download ms=%lu\n",now_ms());
    reboot(RB_POWER_OFF);
}
