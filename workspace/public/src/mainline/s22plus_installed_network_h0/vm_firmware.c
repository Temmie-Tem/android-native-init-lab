/* QEMU-only comparison: locate the real donor board file after PID 1 moved root. */
#include <linux/device.h>
#include <linux/firmware.h>
#include <linux/module.h>
#include <crypto/sha2.h>
#include "firmware-digest.h"
static int __init check_media(void)
{
    struct device *dev;
    const struct firmware *fw;
    u8 got[32];
    int rc;
    dev=root_device_register("g0q-vm-firmware");
    if (IS_ERR(dev)) return PTR_ERR(dev);
    rc=request_firmware_direct(&fw,"brcm/brcmfmac4389c1-pcie.samsung,g0q.txt",dev);
    if (!rc) {
        sha256(fw->data,fw->size,got);
        if (memcmp(got,expected,32)) rc=-EBADMSG;
        release_firmware(fw);
    }
    root_device_unregister(dev);
    return rc;
}
module_init(check_media);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("Read-only firmware lookup comparison after installed-root handoff in QEMU");
