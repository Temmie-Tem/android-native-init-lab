/* Isolated broker. Only a running foreground daemon on a private UNIX
 * socket can be the destination. Never hand an inet descriptor to disk code. */
static pid_t streams[4];
static int web_index(int id){return id=='L'||id=='l'?2:0;}

static int web_backend(pid_t daemon)
{
    struct sockaddr_un a={.sun_family=AF_UNIX,.sun_path="/run/http/service"};
    struct ucred u;
    socklen_t len=sizeof u;
    int s=socket(AF_UNIX,SOCK_STREAM|SOCK_CLOEXEC|SOCK_NONBLOCK,0);
    if(s<0)return -1;
    if(connect(s,(void*)&a,sizeof a) || getsockopt(s,SOL_SOCKET,SO_PEERCRED,&u,&len) ||
       len!=sizeof u || u.uid!=33 || u.pid!=daemon || fcntl(s,F_SETFL,0)){
        close(s);
        return -1;
    }
    return s;
}

static void forward_http(void)
{
    int c=relay_message(ingress,-1);
    if(c<0)return;
    int id=child_detail->actual;
    pid_t daemon=daemon_pid[web_index(id)];
    for(unsigned i=0;web_port(id) && id==policy_id && daemon>0 && i<4;i++){
        if(streams[i])continue;
        pid_t p=fork();
        if(!p){
            alarm(30);
            if(dup2(c,0)<0 || close_range(3,~0U,0) || setgroups(0,NULL) ||
               setgid(33) || setuid(33) || prctl(PR_SET_DUMPABLE,0))_exit(1);
            int s=web_backend(daemon);
            if(s>=0)copy_streams(0,s);
            _exit(0);
        }
        if(p>0)streams[i]=p;
        break;
    }
    close(c);
}

static int gate_change(int id)
{
    child_detail->want=id;
    child_detail->pending=1;
    uint64_t until=now_ms()+2000;
    while(child_detail->pending){
        if(now_ms()>=until)return child_error("gate_ack_ms",2000,1999,65);
        usleep(10000);
    }
    int actual=child_detail->actual;
    if(actual!=id)return actual<0?-actual:EIO;
    return 0;
}

static int pause_http(void)
{
    int rc=child_detail->actual?gate_change(0):0;
    if(rc)return child_error("gate_close",rc,0,66);
    for(unsigned i=0;i<4;i++)if(streams[i]){
        kill(streams[i],SIGKILL);
        if(waitpid(streams[i],NULL,0)!=streams[i])return child_error("stream_stop",errno,0,67);
        streams[i]=0;
    }
    struct pollfd p={ingress,POLLIN,0};
    while(poll(&p,1,0)>0 && p.revents&POLLIN){
        int c=relay_message(ingress,-1);
        if(c<0)break;
        close(c);
    }
    return 0;
}

static int publication(int op,int output)
{
    if(op=='P'){
        int actual=child_detail->actual;
        dprintf(output,"HTTP configured=%s port=%d active=%d errno=%d expected_errno=0\n",
            policy_id?(web_index(policy_id)?"lighttpd":"nginx"):"off",
            web_port(policy_id),web_port(actual),actual<0?-actual:child_detail->web_error);
        return 0;
    }
    if(op=='O'){
        if(pause_http())return 1;
        child_detail->web_error=0;
        policy_id=0;
        dprintf(output,"HTTP off. Save at clean return.\n");
        return 0;
    }
    if(!web_port(op))return 1;
    if(child_detail->actual==op)return publication('P',output);
    if(policy_id && policy_id!=op){
        dprintf(output,"check=existing_rule value=%d limit=0. Use s22 unpublish first.\n",web_port(policy_id));
        return 1;
    }
    if(!active() || life->slot_stop){
        dprintf(output,"check=lan_live value=0 limit=1\n");
        return 1;
    }
    int which=web_index(op);
    if(daemon_pid[2-which]){
        dprintf(output,"check=other_web_pid value=%d limit=0. Use apt service stop.\n",daemon_pid[2-which]);
        return 1;
    }
    if(launch_service(which,output)){
        child_detail->web_error=ENOEXEC;
        return 1;
    }
    int s=-1;
    for(int i=0;i<100 && (s=web_backend(daemon_pid[which]))<0;i++)usleep(20000);
    if(s<0){
        child_detail->web_error=ENOTCONN;
        dprintf(output,"check=daemon_peer value=0 limit=1\n");
        return 1;
    }
    close(s);
    int rc=gate_change(op);
    child_detail->web_error=rc;
    if(rc){
        dprintf(output,"check=lan_bind_filter value=%d limit=0 port=%d\n",rc,web_port(op));
        return 1;
    }
    policy_id=op;
    return publication('P',output);
}
