/* CT1's arch check and setuid-preserving installation. Inner systemd
 * still needs PID-namespace reboot, and bind/remount/propagation inside
 * its locked user namespace. A new legacy mount must have NODEV and
 * NOSUID. The user namespace cannot mount block-backed superblocks,
 * regardless of flags. No block device is exposed or creatable. */
#include <linux/audit.h>
#include <linux/filter.h>
#include <linux/seccomp.h>
#include <stddef.h>
#define DENY(call) BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,SYS_##call,0,1), \
    BPF_STMT(BPF_RET|BPF_K,SECCOMP_RET_ERRNO|EPERM)
static void restrict_root(void)
{
    struct sock_filter filter[]={
        BPF_STMT(BPF_LD|BPF_W|BPF_ABS,offsetof(struct seccomp_data,arch)),
        BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,AUDIT_ARCH_AARCH64,1,0),
        BPF_STMT(BPF_RET|BPF_K,SECCOMP_RET_KILL_PROCESS),
        BPF_STMT(BPF_LD|BPF_W|BPF_ABS,offsetof(struct seccomp_data,nr)),
        DENY(io_uring_setup),DENY(io_uring_enter),DENY(io_uring_register),
        DENY(open_tree),DENY(move_mount),DENY(mount_setattr),
        BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,SYS_clone3,0,1),
        BPF_STMT(BPF_RET|BPF_K,SECCOMP_RET_ERRNO|ENOSYS),
        BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,SYS_clone,1,0),
        BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,SYS_unshare,0,4),
        BPF_STMT(BPF_LD|BPF_W|BPF_ABS,offsetof(struct seccomp_data,args[0])),
        BPF_JUMP(BPF_JMP|BPF_JSET|BPF_K,CLONE_NEWUSER,0,1),
        BPF_STMT(BPF_RET|BPF_K,SECCOMP_RET_ERRNO|EPERM),
        BPF_STMT(BPF_RET|BPF_K,SECCOMP_RET_ALLOW),
        DENY(init_module),DENY(finit_module),DENY(delete_module),DENY(kexec_load),
        DENY(kexec_file_load),DENY(bpf),DENY(perf_event_open),DENY(keyctl),
        DENY(add_key),DENY(request_key),DENY(ptrace),DENY(process_vm_readv),
        DENY(process_vm_writev),DENY(pidfd_getfd),DENY(syslog),DENY(acct),
        DENY(swapon),DENY(swapoff),DENY(clock_settime),DENY(adjtimex),
        DENY(clock_adjtime),DENY(settimeofday),DENY(fsopen),
        DENY(fspick),DENY(fsconfig),DENY(fsmount),DENY(open_by_handle_at),
        /* Permit FIFOs (including systemd-initctl.socket), never devices. */
        BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,SYS_mknodat,0,5),
        BPF_STMT(BPF_LD|BPF_W|BPF_ABS,offsetof(struct seccomp_data,args[2])),
        BPF_STMT(BPF_ALU|BPF_AND|BPF_K,S_IFMT),
        BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,S_IFIFO,1,0),
        BPF_STMT(BPF_RET|BPF_K,SECCOMP_RET_ERRNO|EPERM),
        BPF_STMT(BPF_RET|BPF_K,SECCOMP_RET_ALLOW),
        BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,SYS_mount,0,5),
        BPF_STMT(BPF_LD|BPF_W|BPF_ABS,offsetof(struct seccomp_data,args[3])),
        BPF_JUMP(BPF_JMP|BPF_JSET|BPF_K,
            MS_BIND|MS_REMOUNT|MS_MOVE|MS_SLAVE|MS_SHARED|MS_PRIVATE|MS_UNBINDABLE,3,0),
        BPF_STMT(BPF_ALU|BPF_AND|BPF_K,MS_NODEV|MS_NOSUID),
        BPF_JUMP(BPF_JMP|BPF_JEQ|BPF_K,MS_NODEV|MS_NOSUID,1,0),
        BPF_STMT(BPF_RET|BPF_K,SECCOMP_RET_ERRNO|EPERM),
        BPF_STMT(BPF_RET|BPF_K,SECCOMP_RET_ALLOW)
    };
    struct sock_fprog program={sizeof filter/sizeof *filter,filter};
    EQ(prctl(PR_SET_SECCOMP,SECCOMP_MODE_FILTER,&program),0);
}
#undef DENY
