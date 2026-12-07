static void board_station(void){
    must(mount("tmpfs","/run","tmpfs",MS_NOSUID|MS_NODEV,"size=12m,nr_inodes=256,mode=0755"),"early station RAM");
    must(mkdir("/run/net",0700),"station bin");
    must(mount("/network","/run/net",NULL,MS_BIND,NULL),"qualified station");
    must(mount(NULL,"/run/net",NULL,MS_REMOUNT|MS_BIND|MS_RDONLY|MS_NOSUID|MS_NODEV,NULL),"read-only station");
    must(mkdir("/run/wpa-root",0700),"supplicant root");
    const char *dirs[]={"run","run/net","run/wpa_supplicant","lib","proc","sys","dev","tmp"};
    for(size_t i=0;i<sizeof(dirs)/sizeof(dirs[0]);i++){char p[100];snprintf(p,sizeof(p),"/run/wpa-root/%s",dirs[i]);must(mkdir(p,0755),"supplicant dirs");}
    must(mkdir("/run/wpa_supplicant",0700),"control directory");
    const char *source[]={"/run/net","/run/wpa_supplicant","/proc","/sys"};
    const char *target[]={"/run/wpa-root/run/net","/run/wpa-root/run/wpa_supplicant","/run/wpa-root/proc","/run/wpa-root/sys"};
    for(size_t i=0;i<4;i++){
        must(mount(source[i],target[i],NULL,MS_BIND,NULL),"supplicant view");
        must(mount(NULL,target[i],NULL,MS_BIND|MS_REMOUNT|MS_NODEV|MS_NOSUID|(i==1?0:MS_RDONLY)|(i?MS_NOEXEC:0),NULL),"supplicant flags");
    }
    must(mount("tmpfs","/run/wpa-root/dev","tmpfs",MS_NOSUID|MS_NOEXEC,"size=64k,nr_inodes=16"),"supplicant dev");
    must(mknod("/run/wpa-root/dev/null",S_IFCHR|0666,makedev(1,3)),"null");
    must(mknod("/run/wpa-root/dev/urandom",S_IFCHR|0444,makedev(1,9)),"random");
    must(symlink("/run/net/lib/ld-linux-aarch64.so.1","/run/wpa-root/lib/ld-linux-aarch64.so.1"),"wpa loader");
    syswrite("/sys/module/firmware_class/parameters/path","/run/net/fw");
    const char *modules[]={"rfkill","cfg80211","brcmutil","brcmfmac","brcmfmac-wcc","g0q_wlan_gate","phy-qcom-qmp-pcie"};
    for(size_t i=0;i<sizeof(modules)/sizeof(modules[0]);i++){
        char name[128];snprintf(name,sizeof(name),"/run/net/modules/%s.ko",modules[i]);
        int f=open(name,O_RDONLY|O_NOFOLLOW|O_CLOEXEC);must(f,"station module");must(syscall(SYS_finit_module,f,"",0),"load station module");close(f);
    }
    child("/run/net/station",NULL);
}
