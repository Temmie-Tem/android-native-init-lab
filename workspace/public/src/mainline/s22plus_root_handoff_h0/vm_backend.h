/* H0 virtio media only, reached after both RAM witnesses and the late permit.
 * Physical native_data discovery and authorization are separate. */
#ifndef CANARY_H0_VM
#error "VM backend only"
#endif
#include <linux/fs.h>
#include <sys/statvfs.h>
#include <sys/syscall.h>
static uint8_t ml030_result_digest[32];

static int vm_mount_root(void)
{
    int mod = open("/disk.ko", O_RDONLY | O_CLOEXEC);
    if (mod < 0) return errno;
    int rc = syscall(SYS_finit_module, mod, "", 0) ? errno : 0;
    close(mod);
    if (rc) return rc;
    int fd = open("/dev/vda", O_RDONLY | O_NOFOLLOW | O_CLOEXEC);
    if (fd < 0) return errno;
    int ro = 0, block = 0;
    unsigned long long bytes = 0;
    struct stat device, root;
    if (fstat(fd, &device) || !S_ISBLK(device.st_mode) || ioctl(fd, BLKROGET, &ro) ||
        ro != 1 || ioctl(fd, BLKSSZGET, &block) || block != 4096 ||
        ioctl(fd, BLKGETSIZE64, &bytes) || bytes != 205576470528ULL) rc = EINVAL;
    if (!rc && mount("/dev/vda", "/newroot", "ext4", MS_RDONLY | MS_NODEV | MS_NOEXEC | MS_NOSUID,
                     "noload,nodiscard,errors=remount-ro")) rc = errno;
    if (!rc && (stat("/newroot", &root) || root.st_dev != device.st_rdev)) rc = EXDEV;
    close(fd);
    return rc;
}


#include "post_result.h"

static int vm_handoff_exchange(int client, const uint8_t *witness)
{
    uint8_t media[168], hashes[64];
    memcpy(media, witness, 136);
    memcpy(media, "G0QVMFS1", 8);
    g_tag(media + 136, canary_key, canary_id, 31, media, 136);
    int e = transfer(client, media, sizeof(media), 1);
    if (e) return e;
    g_hash(media, sizeof(media), hashes);
    e = handoff_result(client, witness, vm_mount_root, "G0QH0PID", NULL);
    if (!e) {
        memcpy(hashes+32, ml030_result_digest, 32);
        g_hash(hashes, sizeof(hashes), ml030_result_digest);
    }
    return e;
}
