// SPDX-License-Identifier: MIT
#include <linux/reboot.h>
#include <sys/syscall.h>
#include <poll.h>
#include <sys/random.h>
#include <dirent.h>
#include <signal.h>
#include "route.h"
#include "return-key.h"

static void entropy_timeout(int signum)
{
    (void)signum;
}

static int boot_random(unsigned char out[16])
{
    struct sigaction action = {.sa_handler=entropy_timeout};
    sigemptyset(&action.sa_mask);
    if (sigaction(SIGALRM,&action,NULL)) return 0;
    alarm(8);
    ssize_t count=getrandom(out,16,0);
    alarm(0);
    return count==16;
}

static int hex_nonce(const char *p)
{
    for (unsigned i=0;i<32;i++)
        if (!(p[i]>='0' && p[i]<='9') && !(p[i]>='a' && p[i]<='f')) return 0;
    return 1;
}

static void send_line(int fd, const char *line)
{
    size_t n = strlen(line);
    if (write(fd,line,n) != (ssize_t)n) park("ACM_WRITE",errno);
}

static void download(void)
{
    const char *root="/sys/bus/platform/drivers/qcom-pon";
    char selected[PATH_MAX]={0};
    DIR *dir=opendir(root);
    if (!dir) park("NO_PON",errno);
    struct dirent *entry;
    while ((entry=readdir(dir))!=NULL) {
        if (entry->d_name[0]=='.' || entry->d_type!=DT_LNK) continue;
        char path[PATH_MAX];
        int n=snprintf(path,sizeof(path),"%s/%s/y2q_download",root,entry->d_name);
        if (n<0 || n>=(int)sizeof(path) || access(path,F_OK)) continue;
        if (selected[0]) park("AMBIGUOUS_PON",0);
        memcpy(selected,path,(size_t)n+1);
    }
    closedir(dir);
    if (!selected[0]) park("NO_PON",0);
    int err = write_attribute(selected,"download\n");
    if (err) park("REASON_NOT_VERIFIED",err);
    syscall(SYS_reboot,LINUX_REBOOT_MAGIC1,LINUX_REBOOT_MAGIC2,LINUX_REBOOT_CMD_RESTART2,"download");
    park("RESTART_RETURNED",errno);
}

static void serve_nonce(int fd, const char *ready, size_t ready_size)
{
    const char *route = route_once();
    long long end = clock_ms()+120000, announce = 0;
    char buf[176], nonce[33] = {0}, boot_challenge[33] = {0};
    size_t used = 0;
    int discard = 0;
    while (clock_ms()<end) {
        long long now = clock_ms();
        if (!udc_is("configured\n")) {
            if (nonce[0] || used) park("SESSION_LOST",0);
            usleep(100000);
            continue;
        }
        if (!nonce[0] && now >= announce) {
            if (write(fd,ready,ready_size)!=(ssize_t)ready_size) park("READY_WRITE",errno);
            announce=now+1000;
        }
        struct pollfd item={.fd=fd,.events=POLLIN};
        int status=poll(&item,1,80);
        if (status<0 && errno==EINTR) continue;
        if (status<0 || (status && !(item.revents&POLLIN))) park("ACM_LOST",errno);
        if (!status) continue;
        char ch;
        if (read(fd,&ch,1)!=1) park("ACM_READ",errno);
        if (ch!='\n') {
            if (used+1 < sizeof(buf) && ch) buf[used++]=ch;
            else discard=1;
            continue;
        }
        buf[used]=0;
        if (used>=5 && !memcmp(buf,"Y2QD ",5)) {
            if (discard) park("INVALID_FRAME",0);
            static const char ask[]="Y2QD Q " Y2Q_BUILD_ID " ";
            if (!nonce[0] && used==sizeof(ask)-1+32 &&
                !memcmp(buf,ask,sizeof(ask)-1) && hex_nonce(buf+sizeof(ask)-1)) {
                memcpy(nonce,buf+sizeof(ask)-1,32);
                unsigned char random[16];
                if (!boot_random(random))
                    park("NO_BOOT_CHALLENGE",errno);
                for (size_t i=0;i<sizeof(random);i++)
                    snprintf(boot_challenge+2*i,3,"%02x",random[i]);
                char reply[172];
                snprintf(reply,sizeof(reply),"\nY2QD R " Y2Q_BUILD_ID " %s %s %s\n",nonce,boot_challenge,route);
                send_line(fd,reply);
            } else {
                char expected[176];
                snprintf(expected,sizeof(expected),"Y2QD D " Y2Q_BUILD_ID " %s %s " Y2Q_RETURN_KEY,nonce,boot_challenge);
                if (!nonce[0] || strcmp(buf,expected) || clock_ms()>=end ||
                    !udc_is("configured\n")) park("INVALID_RETURN",0);
                download();
            }
        }
        used=0;
        discard=0;
    }
    park("NO_RETURN_COMMAND",0);
}
