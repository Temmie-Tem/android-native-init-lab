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

int main(void)
{
    if (getuid()!=0 || prctl(PR_GET_SECCOMP)!=SECCOMP_MODE_FILTER) return 1;
#define CHECK_DENIED(name) do { \
    errno=0; \
    if (syscall(SYS_##name,-1L,0L,0L,0L,0L,0L)!=-1 || errno!=EPERM) { \
        printf("check=" #name " measured=%d limit=%d\n",errno,EPERM);return 2; \
    } \
} while(0)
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
