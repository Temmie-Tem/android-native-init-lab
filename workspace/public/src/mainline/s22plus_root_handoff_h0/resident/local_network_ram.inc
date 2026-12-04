/* The supplicant lives entirely on RAM across ext4 release. Its socket is shared with the station check. */
static void network_ram(void)
{
    struct stat part, root;
    require(!lstat("/handoff-part",&part) && S_ISBLK(part.st_mode) &&
            !stat("/newroot",&root) && root.st_ino==2 && part.st_rdev==root.st_dev,
            "mounted root matches the admitted block device");
    uint64_t disk=htobe64((uint64_t)part.st_rdev);
    create("/newroot/run/admitted-device",&disk,sizeof(disk),0400);
    dir("/newroot/run/wpa_supplicant");
    dir("/newroot/run/wpa-root");
    dir("/newroot/run/wpa-root/run");
    dir("/newroot/run/wpa-root/run/net");
    dir("/newroot/run/wpa-root/run/wpa_supplicant");
    dir("/newroot/run/wpa-root/lib");
    dir("/newroot/run/wpa-root/tmp");
    dir("/newroot/run/wpa-root/proc");
    dir("/newroot/run/wpa-root/sys");
    dir("/newroot/run/wpa-root/dev");
    bind_view("/network","/newroot/run/wpa-root/run/net",MS_RDONLY|MS_NODEV|MS_NOSUID);
    bind_view("/newroot/run/wpa_supplicant","/newroot/run/wpa-root/run/wpa_supplicant",SAFE);
    bind_view("/proc","/newroot/run/wpa-root/proc",SAFE|MS_RDONLY);
    bind_view("/sys","/newroot/run/wpa-root/sys",SAFE|MS_RDONLY);
    bind_view("/newroot/dev","/newroot/run/wpa-root/dev",MS_NOEXEC|MS_NOSUID|MS_RDONLY);
    require(!symlink("/run/net/lib/ld-linux-aarch64.so.1",
                     "/newroot/run/wpa-root/lib/ld-linux-aarch64.so.1"),"RAM ELF interpreter");
}

static int network_after_release(char *const args[])
{
    pid_t pid=fork();
    if (!pid) {
        if (chroot("/wpa-root") || chdir("/") || close_range(3,~0U,0)) _exit(126);
        execv(args[0],args);
        _exit(127);
    }
    if (pid<0) return -1;
    int status; pid_t done;
    do { done=waitpid(pid,&status,0); } while(done<0 && errno==EINTR);
    return done==pid && WIFEXITED(status) ? WEXITSTATUS(status) : -1;
}
static void publish_release(uint8_t digest[32],const struct m4_media_closure *closure)
{
    uint8_t body[84];
    memcpy(body,digest,32);memcpy(body+32,closure->digest,32);
    uint32_t w=htobe32(closure->writes);
    uint64_t b=htobe64(closure->blocks),t=htobe64(closure->released_ms);
    memcpy(body+64,&w,4);memcpy(body+68,&b,8);memcpy(body+76,&t,8);
    create("/wpa-root/run/service-release",body,sizeof(body),0400);
    char *const send[]={"/run/net/lease_notice","released",NULL};
    (void)network_after_release(send);
    char *const finish[]={"/run/net/finish-station",NULL};
    (void)network_after_release(finish);
}
