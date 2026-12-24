/* Isolated guest PC counterpart to client.latency, with the same serial requests. */
#define _GNU_SOURCE
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

static long long us(void)
{
    struct timespec t;
    if(clock_gettime(CLOCK_MONOTONIC,&t)) exit(2);
    return 1000000LL*t.tv_sec+t.tv_nsec/1000;
}

static int cmp(const void *a,const void *b)
{
    long long x=*(const long long *)a,y=*(const long long *)b;
    return (x>y)-(x<y);
}

int main(int argc,char **argv)
{
    int fd[2],st;
    long long latency[200];
    if(argc<2 || socketpair(AF_UNIX,SOCK_STREAM,0,fd)) return 1;
    alarm(90);
    pid_t child=fork();
    if(child<0) return 1;
    if(!child) {
        close(fd[0]);
        if(dup2(fd[1],0)<0 || dup2(fd[1],1)<0) _exit(1);
        close(fd[1]);
        execvp(argv[1],argv+1);
        _exit(2);
    }
    close(fd[1]);
    FILE *in=fdopen(fd[0],"r");
    if(!in) return 1;
    for(int i=0;i<=200;i++) {
        char wanted[32],reply[32];
        snprintf(wanted,sizeof wanted,"ct2-%d\n",i);
        long long start=us();
        dprintf(fd[0],"printf 'ct2-%d\\n'\n",i);
        if(!fgets(reply,sizeof reply,in) || strcmp(wanted,reply)) return 1;
        if(i) latency[i-1]=us()-start;
    }
    shutdown(fd[0],SHUT_WR);
    if(waitpid(child,&st,0)!=child || st) return 1;
    qsort(latency,200,sizeof *latency,cmp);
    printf("0 200 %lld %lld %lld %lld\n",latency[0],latency[99],latency[189],latency[197]);
    return 0;
}
