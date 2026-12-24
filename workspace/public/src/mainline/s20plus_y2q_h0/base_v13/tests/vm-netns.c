#define _GNU_SOURCE
#include <unistd.h>
#include <sched.h>
#include <stdio.h>
#include <sys/wait.h>
int main(void)
{
    int pid=fork();
    if(pid<0) return 1;
    if(!pid) {
        if(unshare(CLONE_NEWNET)) return 2;
        FILE *f=fopen("/run/peer.pid","w");
        if(!f) return 3;
        fprintf(f,"%d\n",getpid());
        fclose(f);
        execl("/bin/sh","sh","/vm-pc",NULL);
        return 4;
    }
    return 0;
}
