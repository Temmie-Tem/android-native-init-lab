// SPDX-License-Identifier: MIT
/* Root starts the broker once alongside Dropbear. The SSH uid sends exactly
 * one verb. No shell text, network arguments, descriptors or environment
 * from the client are forwarded to the privileged process. */
#define _GNU_SOURCE
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/un.h>
#include <sys/wait.h>
#include <sys/klog.h>
#include <sys/time.h>
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>

static const struct sockaddr_un addr = {.sun_family = AF_UNIX, .sun_path = "/run/station"};
static const char *const verb[] = {"attach", "scan", "join", "off", "speed", "ssh"};
static const int budget[] = {44, 24, 80, 14, 115, 5};
static const int latest[] = {396, 429, 409, 495, 365, 465};

static int now(void)
{
    struct timespec t;
    return clock_gettime(CLOCK_BOOTTIME, &t) ? 600 : (int)t.tv_sec;
}
static int read_one(const char *path, char *out, int cap)
{
    int f = open(path, O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
    int n = f < 0 ? -1 : read(f, out, cap - 1);
    if (f >= 0) close(f);
    if (n <= 0) return -1;
    out[n] = 0;
    return n;
}
#include "lan.h"

static void record(const char *s)
{
    int f = open("/run/status.new", O_CREAT | O_TRUNC | O_WRONLY | O_CLOEXEC, 0600);
    if (f < 0) return;
    int ok = write(f, s, strlen(s)) == (int)strlen(s);
    if (!close(f) && ok) (void)!rename("/run/status.new", "/run/status");
}
/* Keep a bounded non-consuming private snapshot. Only driver counters leave it. */
static void snapshot(void)
{
    static char log[128*1024+1];
    int n = klogctl(3, log, sizeof(log)-1);
    if (n <= 0) return;
    log[n] = 0;
    int f = open("/run/kernel.log", O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC, 0600);
    if (f >= 0) { (void)!write(f, log, n); close(f); }
    FILE *summary = fopen("/run/summary.new", "we");
    if (!summary) return;
    char *save = NULL;
    for (char *line = strtok_r(log, "\n", &save); line; line = strtok_r(NULL, "\n", &save)) {
        char *p = strstr(line, "brcmfmac: Y2Q ");
        if (p && strlen(p) < 200 && !strchr(p+14, ':') && !strchr(p+14, '.'))
            fprintf(summary, "%s\n", p+10);
    }
    if (!fchown(fileno(summary), 0, 1000) && !fchmod(fileno(summary), 0640))
        (void)!rename("/run/summary.new", "/run/wifi.log");
    fclose(summary);
}

static int stage(int i)
{
    int end = now() + budget[i], status = 0;
    pid_t pid = fork();
    if (!pid) {
        if (setsid() < 0) _exit(125);
        char *const argv[] = {"/bin/stage", (char *)verb[i], NULL};
        char *const env[] = {"PATH=/bin", "LC_ALL=C", "HOME=/run", NULL};
        execve(argv[0], argv, env);
        _exit(126);
    }
    if (pid < 0) return 125;
    while (now() < end) {
        pid_t got = waitpid(pid, &status, WNOHANG);
        if (got == pid) return WIFEXITED(status) ? WEXITSTATUS(status) : 125;
        if (got < 0 && errno != EINTR) return 125;
        usleep(100000);
    }
    kill(-pid, SIGKILL);
    return 124; /* Never wait on an uninterruptible worker or repeat a request. */
}
static int broker(int s)
{
    umask(077);
    if (bind(s, (const void *)&addr, sizeof(addr)) || chown(addr.sun_path,0,1000) ||
        chmod(addr.sun_path,0660) || listen(s,2)) return 2;
    int next=0, attempts=0, retry=0, joined=0, speed=0, lan=0;
    record("idle");
    snapshot();
    while (now() < 505) {
        int c=accept4(s, NULL, NULL, SOCK_CLOEXEC);
        if (c < 0) continue;
        struct ucred peer;
        socklen_t len=sizeof(peer);
        struct timeval tv={.tv_sec=2};
        setsockopt(c,SOL_SOCKET,SO_RCVTIMEO,&tv,sizeof(tv));
        unsigned char i=0;
        char out[240]="rejected";
        if (!getsockopt(c,SOL_SOCKET,SO_PEERCRED,&peer,&len) && peer.uid==1000 &&
            recv(c,&i,1,MSG_TRUNC)==1 && i<6 && now()<latest[i] &&
            ((i<4 && i==next) || (i==3 && next>0 && next<4) ||
             (joined && next==3 && ((i==4 && !speed) || (i==5 && !lan))))) {
            snprintf(out,sizeof(out),"%s running",verb[i]);
            record(out);
            next=4;
            if (i==0) attempts++;
            if (i==3 && listener>0) {
                kill(listener,SIGTERM);
                listener=0;
            }
            int rc=i==5 ? wlan_ssh() : stage(i);
            if (i==0) retry=attempts==1 && rc==13;
            if (i==2) joined=!rc;
            if (i==4) speed=1;
            if (i==5) lan=1;
            if (i==3) {
                char state[16];
                if (!rc && retry && read_one("/sys/kernel/y2q_station",state,sizeof state)>0 &&
                    !strcmp(state,"1\n")) next=0;
            } else if (i>=4) next=3;
            else if (!rc) next=i+1;
            else if (rc<124) next=3;
            snprintf(out,sizeof(out),"%s %s code=%d",verb[i],rc?"failed":"ok",rc);
            if (!rc && i==3 && !next) strcpy(out,"off ok code=0 retry=1");
            if (!rc && i==4) {
                char stats[170];
                if (read_one("/run/speed",stats,sizeof stats)>0)
                    snprintf(out,sizeof(out),"speed ok %.169s",stats);
                else strcpy(out,"speed failed code=55");
            }
            if (!rc && i==1) {
                char counts[170];
                if (read_one("/run/counts", counts, sizeof(counts))>0)
                    snprintf(out,sizeof(out),"scan ok %.169s",counts);
            }
            snapshot();
            record(out);
        }
        send(c,out,strlen(out),MSG_NOSIGNAL);
        close(c);
    }
    return 0;
}
int main(int argc, char **argv)
{
    if (argc!=2) return 2;
    int s=socket(AF_UNIX, SOCK_SEQPACKET|SOCK_CLOEXEC, 0);
    if (s<0) return 2;
    if (!geteuid() && !strcmp(argv[1],"broker")) return broker(s);
    if (geteuid()!=1000) return 2;
    char out[256];
    if (!strcmp(argv[1],"temp")) {
        if (read_one("/sys/kernel/y2q_temp",out,sizeof(out))<0) return 1;
        fputs(out,stdout);
        return 0;
    }
    unsigned char i=0;
    while (i<6 && strcmp(argv[1],verb[i])) i++;
    if (i==6) return 2;
    alarm(budget[i]+4);
    if (connect(s,(const void *)&addr,sizeof(addr)) || send(s,&i,1,MSG_NOSIGNAL)!=1)
        return 3;
    ssize_t n=recv(s,out,sizeof(out)-1,0);
    if (n<=0) return 4;
    out[n]=0;
    puts(out);
    return strstr(out," ok ") ? 0 : 1;
}
