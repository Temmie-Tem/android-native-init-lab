/* SESSION only, after step zero's active watchdog check. Use the complete
 * reviewed r4 module unchanged. No polling of the DSI hardware from here. */
static int panel_once(int ctl)
{
    unsigned char frame[2+1536]={0};
    char *line=(char *)frame+2, tail;
    ssize_t n;
#ifdef BACKUP_VM
    const char *path="/model-panel-result";
#else
    const char *path="/sys/module/g0q_dsi0_panel_off/parameters/result";
    if(load_once("/g0q_dsi0_panel_off.ko")){
        n=snprintf(line,1536,"LOAD-ERROR %d\n",-errno);
    }else
#endif
    {
        int fd=open(path,O_RDONLY|O_CLOEXEC|O_NOFOLLOW);
        if(fd<0){
            n=snprintf(line,1536,"READ-ERROR %d\n",-errno);
        }else{
            n=read(fd,line,1535);
            int err=n<0?errno:0;
            if(!err && (!n || line[n-1]!='\n' || read(fd,&tail,1)!=0))err=EPROTO;
            if(close(fd)<0 && !err)err=errno;
            if(err)n=snprintf(line,1536,"READ-ERROR %d\n",-err);
        }
    }
    if(n<=0 || n>=1536)return -1;
    frame[0]=n>>8;frame[1]=n&255;
    dprintf(2,"SESSION_PANEL bytes=%zd\n",n);
    return send(ctl,frame,n+2,MSG_NOSIGNAL|MSG_DONTWAIT)==n+2?0:-1;
}
