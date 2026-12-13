#include <poll.h>
#include <sys/un.h>
extern int session_watchdog(int ready);
static void await_watchdog(void)
{
    int pair[2];
    if(getpid()!=1 || socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC,0,pair))fail("coordinator");
    pid_t child=fork();
    must(child,"watchdog child");
    if(!child) {
        close(pair[0]);
        int rc=session_watchdog(pair[1]);
        dprintf(2,"BASE_OWNER rc=%d\n",rc);
        _exit(rc);
    }
    close(pair[1]);
    struct pollfd p={pair[0],POLLIN,0};
    char answer=0;
    if(poll(&p,1,140000)!=1 || recv(pair[0],&answer,1,0)!=1 ||
       answer!='A' || uptime_ms()>=140000) {
        (void)m4_request_end("/control",'D');
        fail("no active watchdog");
    }
    close(pair[0]);
    dprintf(2,"BASE_READY before_media=1\n");
}

static int supervising(const char *path)
{
    struct sockaddr_un addr={.sun_family=AF_UNIX};
    if(strlen(path)>=sizeof(addr.sun_path))return 0;
    strcpy(addr.sun_path,path);
    int c=socket(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC|SOCK_NONBLOCK,0);
    if(c<0)return 0;
    struct pollfd p={c,POLLIN,0};
    char answer=0;
    int ok=!connect(c,(struct sockaddr*)&addr,sizeof(addr)) &&
        send(c,"?",1,MSG_NOSIGNAL)==1 && poll(&p,1,8000)==1 &&
        recv(c,&answer,1,MSG_TRUNC)==1 && answer=='Y';
    close(c);
    return ok;
}

static void require_owner(void)
{
    if(!supervising("/control/session-release")){
        dprintf(2,"BASE_ABORT owner not active\n");
        (void)m4_request_end("/control",'D');
        fail("session aborted");
    }
}

static void sealed_release(int completed)
{
    struct sockaddr_un addr={.sun_family=AF_UNIX,.sun_path="/control/session-release"};
    int c=socket(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC,0);
    struct pollfd p={c,POLLIN,0};
    char reply=0;
    int verified=getpid()==1 && c>=0 && !connect(c,(struct sockaddr*)&addr,sizeof(addr)) &&
        send(c,completed?"B":"X",1,MSG_NOSIGNAL)==1 && poll(&p,1,15000)==1 && recv(c,&reply,1,0)==1 && reply=='D';
    if(c>=0)close(c);
    dprintf(2,"BASE_SEALED disarm_received=%d\n",verified);
    if(m4_request_end("/control",'D'))fail("return");
    for(;;)pause();
}

static int service_window(pid_t pid)
{
    uint64_t start=uptime_ms();
    if(start>=190000 || !supervising("/run/control/session-release"))return 0;
    dprintf(2,"BASE_SERVICE PID1=SysV HTTP=lighttpd\n");
    for(unsigned i=0;i<30;i++){
        struct timespec wait={1,0};
        while(nanosleep(&wait,&wait))if(errno!=EINTR)return 0;
        if(!supervising("/run/control/session-release"))return 0;
        if(active_lighttpd()!=pid || uptime_ms()>=225000)return 0;
    }
    uint64_t end=uptime_ms();
    if(end<start || end-start<30000 || end>=225000)return 0;
    dprintf(2,"BASE_WINDOW complete_ms=%llu\n",(unsigned long long)(end-start));
    return 1;
}
