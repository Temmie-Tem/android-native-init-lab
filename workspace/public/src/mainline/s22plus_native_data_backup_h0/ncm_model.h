/* H0 only. Run the USB host end of dummy_hcd in a separate network namespace.
 * The outer VM serial channel just relays opaque TLS bytes. */
#include <sched.h>
#include <linux/netlink.h>
#include <linux/rtnetlink.h>
static int model_load(const char *name)
{
    char path[80];snprintf(path,sizeof path,"/%s.ko",name);
    int f=open(path,O_RDONLY|O_CLOEXEC);
    if(f<0)return -1;
    int rc=syscall(SYS_finit_module,f,"",0);close(f);return rc;
}
static int move_net(unsigned index,pid_t pid)
{
    struct {struct nlmsghdr h;struct ifinfomsg m;struct rtattr a;int pid;} msg={0};
    msg.h.nlmsg_len=sizeof msg;msg.h.nlmsg_type=RTM_NEWLINK;msg.h.nlmsg_flags=NLM_F_REQUEST|NLM_F_ACK;
    msg.m.ifi_index=index;msg.a.rta_type=IFLA_NET_NS_PID;msg.a.rta_len=RTA_LENGTH(sizeof(int));msg.pid=pid;
    int fd=socket(AF_NETLINK,SOCK_RAW,NETLINK_ROUTE);
    struct sockaddr_nl addr={.nl_family=AF_NETLINK};
    char buf[512];int rc=-1;
    if(fd>=0 && sendto(fd,&msg,sizeof msg,0,(struct sockaddr*)&addr,sizeof addr)==sizeof msg &&
       recv(fd,buf,sizeof buf,0)>=(ssize_t)NLMSG_LENGTH(sizeof(struct nlmsgerr))) {
        struct nlmsghdr *head=(void*)buf;
        if(head->nlmsg_type==NLMSG_ERROR)rc=((struct nlmsgerr*)NLMSG_DATA(head))->error;
    }
    if(fd>=0)close(fd);
    return rc;
}
static void relay_copy(int from,int to)
{
    unsigned char buf[32768];
    for(;;){
        ssize_t n=read(from,buf,sizeof buf);
        if(n<=0)break;
        for(ssize_t sent=0;sent<n;){
            ssize_t k=write(to,buf+sent,n-sent);
            if(k<=0)return;
            sent+=k;
        }
    }
}
static int model_host(int coord,const char *iface)
{
    char mark;
    if(unshare(CLONE_NEWNET) || write(coord,"N",1)!=1 || read(coord,&mark,1)!=1 || mark!='M')return 1;
    int sock=socket(AF_INET,SOCK_STREAM,0);if(sock<0)return 2;
    struct ifreq ifr={0};snprintf(ifr.ifr_name,sizeof ifr.ifr_name,"%s",iface);
    struct sockaddr_in *v=(struct sockaddr_in *)&ifr.ifr_addr;v->sin_family=AF_INET;
    if(inet_pton(AF_INET,canary_host_ip,&v->sin_addr)!=1 || ioctl(sock,SIOCSIFADDR,&ifr))return 3;
    if(inet_pton(AF_INET,canary_netmask,&v->sin_addr)!=1 || ioctl(sock,SIOCSIFNETMASK,&ifr) ||
       ioctl(sock,SIOCGIFFLAGS,&ifr))return 4;
    ifr.ifr_flags|=IFF_UP;if(ioctl(sock,SIOCSIFFLAGS,&ifr))return 5;
    int port=open("/dev/vport0p1",O_RDWR);
    struct sockaddr_in to={.sin_family=AF_INET,.sin_port=htons(47649)};
    if(port<0 || inet_pton(AF_INET,canary_device_ip,&to.sin_addr)!=1 ||
       setsockopt(sock,SOL_SOCKET,SO_BINDTODEVICE,iface,strlen(iface)+1))return 6;
    int ok=0;
    for(int i=0;i<60;i++){
        if(!connect(sock,(struct sockaddr*)&to,sizeof to)){ok=1;break;}
        usleep(100000);
    }
    if(!ok)return 7;
    dprintf(2,"BACKUP_VM_PATH dummy_hcd cdc_ncm isolated_host\n");
    pid_t p=fork();
    if(p==0){relay_copy(port,sock);shutdown(sock,SHUT_RDWR);_exit(0);}
    if(p<0)return 8;
    relay_copy(sock,port);kill(p,SIGTERM);close(port);close(sock);return 0;
}
static int ncm_fixture(void)
{
    const char *mods[]={"mii","usbnet","cdc_ether","cdc_ncm","dummy_hcd"};
    for(unsigned i=0;i<sizeof mods/sizeof mods[0];i++)
        if(model_load(mods[i])){dprintf(2,"VM module %s errno=%d\n",mods[i],errno);return -1;}
    int e=usb();if(e){dprintf(2,"VM usb errno=%d\n",e);return -1;}
    char hostiface[IFNAMSIZ]={0};
    for(int i=0;i<100 && !hostiface[0];i++){
        DIR *dir=opendir("/sys/class/net");if(!dir)return -1;
        struct dirent *ent;
        while((ent=readdir(dir))){
            if(strlen(ent->d_name)>=sizeof hostiface)continue;
            char p[128],driver[PATH_MAX];snprintf(p,sizeof p,"/sys/class/net/%.15s/device/driver",ent->d_name);
            if(realpath(p,driver) && !strcmp(strrchr(driver,'/'),"/cdc_ncm"))strcpy(hostiface,ent->d_name);
        }
        closedir(dir);if(!hostiface[0])usleep(50000);
    }
    if(!hostiface[0])return -1;
    int c[2];if(socketpair(AF_UNIX,SOCK_STREAM,0,c))return -1;
    unsigned idx=if_nametoindex(hostiface);pid_t child=fork();
    if(!child){close(c[0]);int rc=model_host(c[1],hostiface);dprintf(2,"VM relay rc=%d\n",rc);_exit(rc);}
    close(c[1]);
    char b;
    if(child<0 || read(c[0],&b,1)!=1 || b!='N' || move_net(idx,child) || write(c[0],"M",1)!=1)return -1;
    close(c[0]);return 0;
}
