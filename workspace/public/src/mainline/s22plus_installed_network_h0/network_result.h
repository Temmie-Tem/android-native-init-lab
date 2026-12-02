/* The RAM owner retains the authenticated USB connection throughout. */
#include <poll.h>
#include <sys/ioctl.h>
static int installed_net_start(const char *program, const char *peer, char *result, size_t capacity,
                               int background, uint64_t until, pid_t *child)
{
    int pipefd[2], status = 0;
    if (pipe2(pipefd,O_CLOEXEC)) return errno;
    pid_t pid=fork();
    if (!pid) {
        int root=open("/proc/1/root",O_DIRECTORY|O_CLOEXEC);
        struct stat st;
        if (root<0 || fstat(root,&st) || st.st_dev!=network_root_dev || st.st_ino!=2 ||
            fchdir(root) || chroot(".") || chdir("/") || dup2(pipefd[1],1)<0) _exit(124);
        if (close_range(3,~0U,0)) _exit(124);
        char *const argv[]={(char *)program,peer ? "usb" : NULL,(char *)peer,NULL};
        char *const env[]={"PATH=/run/net:/usr/sbin:/usr/bin", "LANG=C", NULL};
        execve(program,argv,env);
        _exit(126);
    }
    close(pipefd[1]);
    if (pid<0) { close(pipefd[0]); return ECHILD; }
    if (child) *child=pid;
    int error=0;
    size_t used=0;
    while (used<capacity-1) {
        struct pollfd ready={.fd=pipefd[0],.events=POLLIN};
        if (now_ms()>=until) { error=ETIMEDOUT; break; }
        int rc=poll(&ready,1,250);
        if (rc<0 && errno==EINTR) continue;
        if (rc<0) { error=errno; break; }
        if (!rc) continue;
        ssize_t n=read(pipefd[0],result+used,capacity-1-used);
        if (n<0 && errno==EINTR) continue;
        if (n<0) { error=errno; break; }
        if (!n) break;
        used+=(size_t)n;
    }
    close(pipefd[0]);
    result[used]=0;
    if (used==capacity-1) error=EOVERFLOW;
    if (error) { kill(pid,SIGKILL); return error; }
    if (!background) {
        if (waitpid(pid,&status,0)!=pid || !WIFEXITED(status) || WEXITSTATUS(status)) return ECANCELED;
    }
    return 0;
}

static int installed_net_program(const char *program, char *result, size_t capacity, int background)
{
    return installed_net_start(program,NULL,result,capacity,background,475000,NULL);
}

static int installed_modules(void)
{
    /* PID 1 now owns the UFS root. Its sealed RAM mount supplies all five
     * exact firmware/regulatory files without a write to the mounted UFS. */
    const char path[]="/run/net/fw";
    int param=open("/sys/module/firmware_class/parameters/path",O_WRONLY|O_CLOEXEC|O_NOFOLLOW);
    if (param<0) return errno;
    int error=(write(param,path,sizeof(path)-1)==sizeof(path)-1)?0:EIO;
    if (close(param) && !error) error=errno;
    if (error) return error;
#ifdef CANARY_H0_VM
    static const char *const paths[]={"/wifi/vm_firmware.ko"};
#else
    static const char *const paths[]={
        "/wifi/rfkill.ko", "/wifi/cfg80211.ko", "/wifi/brcmutil.ko",
        "/wifi/brcmfmac.ko", "/wifi/brcmfmac-wcc.ko", "/wifi/g0q_wlan_gate.ko", "/wifi/phy-qcom-qmp-pcie.ko"
    };
#endif
    for (size_t i=0;i<sizeof(paths)/sizeof(paths[0]);i++) {
        if (now_ms()>=440000) return ETIMEDOUT;
        int fd=open(paths[i],O_RDONLY|O_CLOEXEC|O_NOFOLLOW);
        if (fd<0) {
#ifdef CANARY_H0_VM
            dprintf(2,"G0Q_VM_MODULE_OPEN errno=%d\n",errno);
#endif
            return errno;
        }
        int err=syscall(SYS_finit_module,fd,"",0)?errno:0;
        close(fd);
        if (err) {
#ifdef CANARY_H0_VM
            dprintf(2,"G0Q_VM_MODULE_LOAD errno=%d\n",err);
#endif
            return err;
        }
    }
    return 0;
}

static int installed_wifi(struct in_addr *ip, struct in_addr *gw, struct in_addr *mask)
{
    char text[40];
    int error=network_root_dev ? installed_modules() : ENODEV;
    if (!error) error=installed_net_program("/run/net/station",text,sizeof(text),0);
    if (!error) {
        char *lf=strchr(text,'\n');
        if (!lf || lf[1]) error=EBADMSG;
        else { *lf=0; if (inet_pton(AF_INET,text,gw)!=1) error=EBADMSG; }
    }
    if (!error) {
        int fd=socket(AF_INET,SOCK_DGRAM|SOCK_CLOEXEC,0);
        struct ifreq req={.ifr_name="wlan0"};
        if (fd<0 || ioctl(fd,SIOCGIFADDR,&req)) error=errno;
        else {
            *ip=((struct sockaddr_in *)&req.ifr_addr)->sin_addr;
            if (ioctl(fd,SIOCGIFNETMASK,&req)) error=errno;
            else *mask=((struct sockaddr_in *)&req.ifr_netmask)->sin_addr;
        }
        if (fd>=0) close(fd);
    }
    return error;
}

static int installed_network_result(int client, const uint8_t *witness)
{
    uint8_t record[196]={0}, hashes[64];
    struct in_addr ip={0}, gw={0}, mask={0};
    char text[40];
    unsigned int flags=0;
    int error=installed_wifi(&ip,&gw,&mask);
    if (!error) {
        flags=1;
        error=installed_net_program("/run/net/serve",text,sizeof(text),1);
        if (!error && strcmp(text,"R")) error=EIO;
        if (!error) flags|=2;
    }
    memcpy(record,witness,136);
    memcpy(record,"G0QNET02",8);
    g_put64(record+136,now_ms()); g_put32(record+144,error); g_put32(record+148,flags);
    if (flags&1) {memcpy(record+152,&ip,4);memcpy(record+156,&gw,4);memcpy(record+160,&mask,4);}
    g_tag(record+164,canary_key,canary_id,32,record,164);
    int rc=transfer(client,record,sizeof(record),1);
    if (!rc) {
        memcpy(hashes,ml030_result_digest,32);
        g_hash(record,sizeof(record),hashes+32);g_hash(hashes,sizeof(hashes),ml030_result_digest);
    }
    return rc;
}

#ifdef G0Q_BASE_V1
#include "base1_result.h"
#endif
