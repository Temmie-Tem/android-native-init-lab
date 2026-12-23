/* Drop authority in the broker itself, not only its exec descendants.
 * All callers have entered the child PID, mount, network, IPC and UTS views. */
#include <linux/filter.h>
#include <linux/seccomp.h>
#include <linux/audit.h>
#include <stddef.h>
static int restrict_slot(void)
{
    if (setgroups(0,NULL) || prctl(PR_SET_DUMPABLE,0) ||
        prctl(PR_SET_NO_NEW_PRIVS,1,0,0,0) || prctl(PR_CAP_AMBIENT,PR_CAP_AMBIENT_CLEAR_ALL,0,0,0))
        return -1;
    struct __user_cap_header_struct header={.version=_LINUX_CAPABILITY_VERSION_3};
    struct __user_cap_data_struct caps[2]={{0}};
    unsigned mask=(1U<<CAP_CHOWN)|(1U<<CAP_DAC_OVERRIDE)|(1U<<CAP_FOWNER)|
        (1U<<CAP_FSETID)|(1U<<CAP_SETGID)|(1U<<CAP_SETUID);
    for (int i=0;i<=CAP_LAST_CAP;i++) {
        if (i<32 && (mask&(1U<<i))) continue;
        if (prctl(PR_CAPBSET_DROP,i,0,0,0) && errno!=EINVAL) return -1;
    }
    /* PID 1 must signal the unprivileged shell and nginx. CAP_KILL
     * was dropped from the bounding set above, so exec removes it. */
    caps[0].permitted=caps[0].effective=mask|(1U<<CAP_KILL);
    if (syscall(SYS_capset,&header,caps)) return -1;

#define NO(n) BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,SYS_##n,0,1), \
              BPF_STMT(BPF_RET|BPF_K,SECCOMP_RET_ERRNO|EPERM)
    struct sock_filter insns[]={
        BPF_STMT(BPF_LD|BPF_W|BPF_ABS,offsetof(struct seccomp_data,arch)),
        BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,AUDIT_ARCH_AARCH64,1,0),
        BPF_STMT(BPF_RET|BPF_K,SECCOMP_RET_KILL_PROCESS),
        BPF_STMT(BPF_LD|BPF_W|BPF_ABS,offsetof(struct seccomp_data,nr)),
        NO(setns), NO(unshare), NO(chroot), NO(pivot_root), NO(mount), NO(umount2),
        NO(move_mount), NO(open_tree), NO(fsopen), NO(fsmount), NO(fsconfig), NO(mount_setattr),
        NO(open_by_handle_at), NO(name_to_handle_at), NO(bpf), NO(perf_event_open),
        NO(process_vm_readv), NO(process_vm_writev), NO(ptrace), NO(pidfd_getfd),
        NO(userfaultfd), NO(kexec_load), NO(kexec_file_load), NO(reboot), NO(swapon), NO(swapoff),
        NO(init_module), NO(finit_module), NO(delete_module), NO(syslog), NO(keyctl),
        NO(add_key), NO(request_key), NO(io_uring_setup), NO(io_uring_enter), NO(io_uring_register),
        NO(settimeofday), NO(clock_settime), NO(adjtimex), NO(clock_adjtime),
        /* glibc falls back to clone when clone3 is unavailable. */
        BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,SYS_clone3,0,1),
        BPF_STMT(BPF_RET|BPF_K,SECCOMP_RET_ERRNO|ENOSYS),
        BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,SYS_clone,0,3),
        BPF_STMT(BPF_LD|BPF_W|BPF_ABS,offsetof(struct seccomp_data,args[0])),
        BPF_JUMP(BPF_JMP|BPF_JSET|BPF_K,CLONE_NEWUSER|CLONE_NEWNET|CLONE_NEWNS|
            CLONE_NEWPID|CLONE_NEWIPC|CLONE_NEWUTS|CLONE_NEWCGROUP,0,1),
        BPF_STMT(BPF_RET|BPF_K,SECCOMP_RET_ERRNO|EPERM),
        BPF_STMT(BPF_LD|BPF_W|BPF_ABS,offsetof(struct seccomp_data,nr)),
        BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,SYS_ioctl,0,3),
        BPF_STMT(BPF_LD|BPF_W|BPF_ABS,offsetof(struct seccomp_data,args[1])),
        BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,TIOCSTI,0,1),
        BPF_STMT(BPF_RET|BPF_K,SECCOMP_RET_ERRNO|EPERM),
        BPF_STMT(BPF_RET|BPF_K,SECCOMP_RET_ALLOW),
    };
#undef NO
    struct sock_fprog policy={.len=sizeof insns/sizeof insns[0],.filter=insns};
    struct rlimit as={768UL<<20,768UL<<20},core={0,0},files={512,512};
    return setrlimit(RLIMIT_AS,&as) || setrlimit(RLIMIT_CORE,&core) || setrlimit(RLIMIT_NOFILE,&files) ||
        prctl(PR_SET_SECCOMP,SECCOMP_MODE_FILTER,&policy);
}
