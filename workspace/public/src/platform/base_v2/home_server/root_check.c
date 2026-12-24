/* QEMU only. Invalid or empty arguments, no actual target process,
 * key material, device node, program, module or reboot image. */
#define _GNU_SOURCE
#include <sys/prctl.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <sys/mount.h>
#include <linux/seccomp.h>
#include <errno.h>
#include <unistd.h>
#include <stdio.h>
#include <sched.h>
#include <string.h>
#include <sys/sysmacros.h>
#include <sys/statvfs.h>
#include <sys/resource.h>

int main(int argc,char **argv)
{
    if (getuid()!=0 || prctl(PR_GET_SECCOMP)!=SECCOMP_MODE_FILTER) return 1;
#define CHECK_DENIED(name) do { \
    errno=0; \
    if (syscall(SYS_##name,-1L,0L,0L,0L,0L,0L)!=-1 || errno!=EPERM) { \
        printf("check=" #name " measured=%d limit=%d\n",errno,EPERM);return 2; \
    } \
} while(0)
    CHECK_DENIED(io_uring_setup);CHECK_DENIED(io_uring_enter);CHECK_DENIED(io_uring_register);
    CHECK_DENIED(open_tree);CHECK_DENIED(move_mount);CHECK_DENIED(mount_setattr);
    if (syscall(SYS_clone3,NULL,0)!=-1 || errno!=ENOSYS) return 7;
    if (syscall(SYS_clone,CLONE_NEWUSER,NULL,NULL,NULL,NULL)!=-1 || errno!=EPERM) return 8;
    if (unshare(CLONE_NEWUSER)!=-1 || errno!=EPERM) return 9;
    const char *masks[]={"kcore","kallsyms","kmsg","keys","sched_debug","timer_list"};
    for (unsigned i=0;i<sizeof masks/sizeof *masks;i++){
        struct stat st;
        char path[64];snprintf(path,sizeof path,"/proc/%s",masks[i]);
        if(stat(path,&st) ? errno!=ENOENT : (!S_ISCHR(st.st_mode) || st.st_rdev!=makedev(1,3)))return 10;
    }
    struct rlimit lim;
    if(getrlimit(RLIMIT_NOFILE,&lim) || lim.rlim_max>4096)return 11;
    FILE *f=fopen("/proc/self/mountinfo","r");
    if(!f)return 12;
    int root=0;
    char line[4096],target[512],src[512];
    while(fgets(line,sizeof line,f)){
        if(sscanf(line,"%*d %*d %*s %511s %511s",src,target)!=2)return 13;
        if(!strcmp(target,"/")){
            root++;
            if(!strstr(line," - ext4 ") || !strcmp(src,"/"))return 14;
        }else if(strncmp(target,"/run/",5) && strcmp(target,"/run") &&
                 strncmp(target,"/proc/",6) && strcmp(target,"/proc") &&
                 strncmp(target,"/dev/",5) && strcmp(target,"/dev") &&
                 strncmp(target,"/sys/",5) && strcmp(target,"/sys") &&
                 strcmp(target,"/tmp") && strcmp(target,"/etc/ssh/sshd_config")){
            printf("check=mount measured=%s limit=guest_only\n",target);return 15;
        }
    }
    if(ferror(f)||fclose(f)||root!=1||!access("/realm",F_OK)||!access("/debian",F_OK))return 16;
    if(argc>1){
        struct statvfs fs;
        if(statvfs("/etc/ssh/sshd_config",&fs)||!(fs.f_flag&ST_RDONLY))return 17;
    }
    puts("INNER_MOUNTS_OK");
    CHECK_DENIED(init_module);CHECK_DENIED(finit_module);CHECK_DENIED(delete_module);
    CHECK_DENIED(kexec_load);CHECK_DENIED(kexec_file_load);CHECK_DENIED(bpf);
    CHECK_DENIED(keyctl);CHECK_DENIED(request_key);CHECK_DENIED(add_key);
    CHECK_DENIED(ptrace);CHECK_DENIED(process_vm_readv);CHECK_DENIED(pidfd_getfd);
    CHECK_DENIED(fsopen);CHECK_DENIED(fsmount);CHECK_DENIED(mknodat);
    if (!mount("/dev/sda41","/tmp","ext4",MS_RDONLY,NULL) || errno!=EPERM) return 3;
    if (!mount("/dev/sda41","/tmp","ext4",MS_NODEV|MS_NOSUID|MS_RDONLY,NULL) || errno!=EPERM) return 4;
    if (syscall(SYS_mknodat,-1,NULL,S_IFBLK,0)!=-1 || errno!=EPERM) return 5;
    if (mkfifo("/run/sample.pipe",0600) || unlink("/run/sample.pipe")) return 6;
    puts("INNER_ROOT_FILTER_OK");
    return 0;
}
