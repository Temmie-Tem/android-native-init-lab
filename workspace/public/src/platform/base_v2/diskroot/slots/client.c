/* The SSH entry point stays in RAM. A lab login requests a fresh terminal
 * in slot A. The only privileged operations have single-byte selectors. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <pty.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <termios.h>
#include <unistd.h>

static struct termios saved;
static void restore_tty(void){tcsetattr(0,TCSANOW,&saved);}
static volatile sig_atomic_t resize;
static void resized(int signo){(void)signo;resize=1;}
static int copy_bytes(int in,int out)
{
    unsigned char buf[4096];
    ssize_t n=read(in,buf,sizeof buf);
    if(n<=0)return -1;
    for(ssize_t pos=0;pos<n;){
        ssize_t part=write(out,buf+pos,n-pos);
        if(part<=0)return -1;
        pos+=part;
    }
    return 0;
}

int main(int argc,char **argv)
{
    char op=0;
    const char *base=strrchr(argv[0],'/');
    if(!strcmp(base?base+1:argv[0],"slot-enter") && argc==1)op='S';
    if(argc==2 && !strcmp(argv[1],"update"))op='U';
    if(argc==3 && !strcmp(argv[1],"install") && !strcmp(argv[2],"tree"))op='T';
    if(!op){dprintf(2,"Supported here: apt update or apt install tree\n");return 2;}
    int login=op=='S';
    int s=socket(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC,0);
    struct sockaddr_un a={.sun_family=AF_UNIX};
    strcpy(a.sun_path,login?"/slot/control":"/run/packages");
    if(s<0 || connect(s,(void*)&a,sizeof a))return 125;
    int master=-1,slave=-1;
    struct winsize size={0};
    int io[3]={0,1,2};
    if(login){
        if(tcgetattr(0,&saved) || ioctl(0,TIOCGWINSZ,&size) ||
           openpty(&master,&slave,NULL,&saved,&size))return 125;
        io[0]=io[1]=io[2]=slave;
    }
    struct iovec vec={&op,1};
    union {struct cmsghdr h; char bytes[CMSG_SPACE(sizeof io)];} ctl={0};
    struct msghdr m={.msg_iov=&vec,.msg_iovlen=1,.msg_control=ctl.bytes,.msg_controllen=sizeof ctl};
    struct cmsghdr *h=CMSG_FIRSTHDR(&m);
    h->cmsg_level=SOL_SOCKET;h->cmsg_type=SCM_RIGHTS;h->cmsg_len=CMSG_LEN(sizeof io);
    memcpy(CMSG_DATA(h),io,sizeof io);
    if(sendmsg(s,&m,MSG_NOSIGNAL)!=1)return 125;
    if(login){
        close(slave);
        struct termios raw=saved;
        cfmakeraw(&raw);
        if(atexit(restore_tty) || tcsetattr(0,TCSANOW,&raw))return 125;
        signal(SIGWINCH,resized);
        struct pollfd p[]={{0,POLLIN,0},{master,POLLIN,0},{s,POLLIN,0}};
        for(;;){
            if(resize){resize=0;if(!ioctl(0,TIOCGWINSZ,&size))ioctl(master,TIOCSWINSZ,&size);}
            if(poll(p,3,1000)<0){if(errno==EINTR)continue;break;}
            if(p[1].revents&POLLIN){if(copy_bytes(master,1))break;continue;}
            if(p[2].revents || p[1].revents)break;
            if(p[0].revents && copy_bytes(0,master))return 125;
        }
    }
    unsigned char status;
    return recv(s,&status,1,0)==1?status:125;
}
