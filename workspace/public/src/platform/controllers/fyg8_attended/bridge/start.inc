/* Private mount tree, shared WLAN. The only worker-visible IPC is the
 * phase stream. Neither the watchdog nor the media is open yet. */
static void board_station(void);
static int bridge_start(int control)
{
    if(nextbyte(control,'B') || now_ms()>=105000)return -1;
    pid_t parent=getpid(), p=fork();
    if(p<0)return -1;
    if(!p){
        if(prctl(PR_SET_PDEATHSIG,SIGKILL) || getppid()!=parent ||
           dup2(control,7)<0 || fcntl(7,F_SETFD,0) ||
           close_range(3,6,0) || close_range(8,UINT_MAX,0))_exit(92);
        mark('+');
        board_station();
        mark('t');
        if(!station_ready())_exit(93);
        _exit(0);
    }
    int status;
    if(waitpid(p,&status,0)!=p || !WIFEXITED(status) || WEXITSTATUS(status) ||
       now_ms()>=120000)return -1;
    return 0;
}
