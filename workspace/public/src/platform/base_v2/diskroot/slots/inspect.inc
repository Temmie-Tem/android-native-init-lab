/* Preflight is advisory. No digest or writable handle is accepted from
 * the session. The final seal repeats the walk after child PID 1 exits. */
static void inspect_poll(pid_t *pid,int slot)
{
    if(!*pid && !child_detail->inspect)return;
    if(!*pid){
        pid_t parent=getpid();
        *pid=fork();
        if(!*pid){
            if(prctl(PR_SET_PDEATHSIG,SIGKILL) || getppid()!=parent ||
               (slot!=3 && dup3(slot,3,O_CLOEXEC)<0) || close_range(4,~0U,0))_exit(1);
            alarm(SLOT_SCAN_MS/1000+1);
            int rc=walk_slot(3,NULL,-1,PLAN);
            snprintf(notice->check,sizeof notice->check,"%s",rc?proof.check:"");
            snprintf(notice->path,sizeof notice->path,"%s",refusal_path);
            notice->measured=proof.observed;
            notice->limit=proof.wanted;
            notice->sockets=skipped_sockets;
            _exit(0);
        }
    }
    int st=0;
    pid_t got=*pid>0?waitpid(*pid,&st,WNOHANG):-1;
    if(!got || (got<0 && *pid>0 && errno==EINTR))return;
    if(got<0 || st){
        strcpy(notice->check,"inspect_exit");
        strcpy(notice->path,".");
        notice->measured=got<0?errno:st;
        notice->limit=0;
    }
    *pid=0;
    slot_status(notice->check[0]?"checkpoint refused, disk still writable":"disk ready, preflight OK");
    child_detail->inspect=0;
}
