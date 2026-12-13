/* One fixed local request. Same installed lighttpd, no TCP destination.
 * This client can only reach the socket in root's private tmpfs directory.
 * A short write, timeout, malformed response or missed slot stops the load. */
static char http_body[66];

static int http_exact(const char *reply,size_t n)
{
    const char *header_end=memmem(reply,n,"\r\n\r\n",4);
    return n>=16 && (!memcmp(reply,"HTTP/1.1 200 ",13) || !memcmp(reply,"HTTP/1.0 200 ",13)) &&
           header_end && (size_t)(reply+n-header_end)==69 &&
           !memcmp(header_end+4,http_body,65);
}

static int http_sample(unsigned slot,uint64_t due)
{
    const struct sockaddr_un addr={.sun_family=AF_UNIX,.sun_path="/run/bench/http.sock"};
    static const char get[]="GET /retained.txt HTTP/1.0\r\nHost: localhost\r\nConnection: close\r\n\r\n";
    char reply[2048];
    size_t n=0;
    if(slot>=78 || TRACE.http_ticks[slot] || uptime_ms()>due+90)return 0;
    uint64_t begin=perf_ns(),limit=begin+100000000;
    int fd=socket(AF_UNIX,SOCK_STREAM|SOCK_CLOEXEC|SOCK_NONBLOCK,0);
    if(fd<0)return 0;
    int ok=0;
    if(connect(fd,(const struct sockaddr *)&addr,sizeof addr) ||
       send(fd,get,sizeof get-1,MSG_NOSIGNAL)!=sizeof get-1)goto out;
    for(unsigned reads=0;reads<16 && n<sizeof reply;reads++){
        uint64_t now=perf_ns();
        if(now>=limit)break;
        struct pollfd pollfd={fd,POLLIN,0};
        if(poll(&pollfd,1,(int)((limit-now+999999)/1000000))!=1)break;
        ssize_t k=recv(fd,reply+n,sizeof reply-n,0);
        if(k<0)break;
        if(!k){
            uint64_t end=perf_ns();
            if(end>begin && end<limit && http_exact(reply,n)){
                TRACE.http_ticks[slot]=(end-begin+9999)/10000;
                ok=1;
            }
            break;
        }
        n+=k;
    }
out:
    return !close(fd) && ok;
}
