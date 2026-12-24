/* Run from the RAM owner before spawning the manager. The session uses
 * explicit module loads. Do not leave a path for implicit module loads. */
static int s7_harden(void)
{
    static const char *nodes[]={"kptr_restrict","dmesg_restrict","io_uring_disabled",
                                "perf_event_paranoid","modprobe"};
    static const char *values[]={"2","1","2","3",""};
    for (unsigned i=0;i<sizeof nodes/sizeof *nodes;i++) {
        char path[96],actual[256],value[8];
        snprintf(path,sizeof path,"/proc/sys/kernel/%s",nodes[i]);
        int len=snprintf(value,sizeof value,"%s\n",values[i]);
        int fd=open(path,O_WRONLY|O_CLOEXEC|O_NOFOLLOW);
        if (fd<0) return problem(nodes[i],errno,0);
        ssize_t n=write(fd,value,len);
        int error=errno;
        if (close(fd) || n!=len) return problem(nodes[i],n<0?error:n,len);
        int rc=ro_text(path,actual,sizeof actual);
        if (rc) return problem(nodes[i],rc,0);
        actual[strcspn(actual,"\n")]=0;
        if (strcmp(actual,values[i]))
            return problem(nodes[i],i==4?(int)strlen(actual):atoi(actual),atoi(values[i]));
    }
    return 0;
}
