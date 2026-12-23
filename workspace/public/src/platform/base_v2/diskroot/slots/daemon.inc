/* No host service manager or bus is delegated to a package. */
static pid_t daemon_pid[3];
static int pause_http(void);
static int stop_services(void)
{
    if(pause_http())return 66;
    for(int i=0;i<3;i++)if(daemon_pid[i]>0){
        pid_t p=daemon_pid[i];
        if(kill(p,i?SIGTERM:SIGQUIT) && errno!=ESRCH)
            return child_error("daemon_signal",errno,0,61);
        uint64_t until=now_ms()+5000;
        int st=0;
        pid_t got;
        while((got=waitpid(p,&st,WNOHANG))==0){
            if(now_ms()>=until) return child_error("daemon_stop_ms",5000,4999,62);
            usleep(20000);
        }
        if(got!=p)return child_error("daemon_wait",got<0?-errno:got,p,62);
        if(!(WIFEXITED(st) && !WEXITSTATUS(st)) &&
            !(i && WIFSIGNALED(st) && WTERMSIG(st)==SIGTERM))
            return child_error("daemon_status",st,0,62);
        dprintf(2,"service stopped index=%d status=%d\n",i,st);
        daemon_pid[i]=0;
    }
    return 0;
}

static int launch_service(int which,int output)
{
    if(daemon_pid[which])return 0;
    if(which!=1 && (daemon_pid[2-which] || (unlink("/run/http/service") && errno!=ENOENT))){
        dprintf(output,"check=web_busy value=1 limit=0\n");
        return 1;
    }
    pid_t p=fork();
    if (!p) {
        int null=open("/dev/null",O_RDWR);
        if(null<0 || setsid()<0 || dup2(null,0)<0 || dup2(null,1)<0 || dup2(null,2)<0 ||
           close_range(3,~0U,0))_exit(125);
        setenv("PATH","/usr/sbin:/usr/bin:/sbin:/bin",1);
        if(which==1)execl("/usr/sbin/cron","cron","-f",NULL);
        else {
            if(setgroups(0,NULL) || setgid(33) || setuid(33))_exit(125);
            if(which==2)execl("/usr/sbin/lighttpd","lighttpd","-D","-f","/run/s4/lighttpd.conf",NULL);
            else execl("/usr/sbin/nginx","nginx","-e","stderr","-c","/run/s4/nginx.conf",NULL);
        }
        _exit(127);
    }
    if(p<0)return 125;
    usleep(350000);
    int st=0;
    if(waitpid(p,&st,WNOHANG)!=0){
        dprintf(output,"check=service_start value=%d expected=running\n",st);
        return 1;
    }
    daemon_pid[which]=p;
    dprintf(output,"%s started in slot namespace\n",which==2?"lighttpd":which?"cron":"nginx");
    return 0;
}
