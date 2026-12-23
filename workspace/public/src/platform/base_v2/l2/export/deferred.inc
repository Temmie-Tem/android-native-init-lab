/* One optional operation. Only the coordinator owns the service watchdog.
 * This process has already dropped every inherited fd above stderr. It never
 * polls a block device, sysfs or a potentially blocked worker synchronously. */
static int export_active(void)
{
    return life->permitted && life->armed && !life->stopped && !life->failed &&
           !life->returning && !life->done;
}

static void export_once(pid_t parent,const char *wifi)
{
    helper(parent);
    while(!life->epoch && !life->failed && !life->stopped && !life->returning &&
          now_ms()<150000)usleep(50000);
    uint64_t epoch=life->epoch;
    if(!epoch || !export_active())_exit(1);
    acm_note("l2-admitted-ms",now_ms());
    int progress[2];
    if(pipe2(progress,O_NONBLOCK|O_CLOEXEC)){
        acm_note("l2-pipe-error",errno);
        _exit(2);
    }
    pid_t owner=getpid(),child=fork();
    if(!child){
        close(progress[0]);
        if(prctl(PR_SET_PDEATHSIG,SIGKILL)||getppid()!=owner||!export_active())_exit(1);
        uint8_t field[32];
        if(getrandom(field,sizeof field,GRND_NONBLOCK)!=sizeof field)_exit(2);
        acm_note("l2-inspect",1);
        if(ro_observe(field) || !export_active())_exit(3);
        if(write(progress[1],"R",1)!=1)_exit(4);
        acm_note("l2-snapshot",1);
        export_snapshot(owner,wifi,field,progress[1]);
        _exit(5);
    }
    if(child<0){
        acm_note("l2-fork-error",errno);
        _exit(2);
    }
    close(progress[1]);
    int phase=1;
    uint64_t until=epoch+16000;
    while(export_active() && now_ms()<until){
        int status;
        pid_t got=waitpid(child,&status,WNOHANG);
        if(got==child){
            acm_note("export-exit",status);
            _exit(status?3:0);
        }
        if(got<0 && errno!=EINTR){
            acm_note("export-wait-error",errno);
            _exit(4);
        }
        char stage;
        if(read(progress[0],&stage,1)==1){
            if(phase==1 && stage=='R'){
                phase=2;
                until=epoch+240000;
            }else if(phase==2 && stage=='S'){
                phase=3;
                until=epoch+1450000;
            }else break;
        }
        usleep(100000);
    }
    acm_note(export_active()?"export-timeout":"export-stop",phase);
    kill(child,SIGKILL);
    _exit(5);
}
