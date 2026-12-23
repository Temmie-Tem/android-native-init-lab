/* Disposable PCI model only. Issue fixed, forbidden requests through the
 * real SCSI midlayer. A gate rejection must never reach QEMU's command log. */
static int s2_test(char test)
{
    struct scsi_device *sdev;
    u8 cdb[16] = {0};
    int rc, size = 4096;
    void *buf;
    switch (test) {
    case 'U': cdb[0]=0x42; cdb[8]=24; size=24; break; /* UNMAP */
    case 'F': cdb[0]=0x3b; cdb[1]=0x0e; cdb[7]=16; break; /* WRITE BUFFER */
    case 'L': cdb[0]=0x2a; put_unaligned_be32(G0Q_GATE_NATIVE_FIRST,cdb+2); cdb[8]=1; break;
    default: return -EINVAL;
    }
    buf = kzalloc(size, GFP_KERNEL);
    if (!buf) return -ENOMEM;
    sdev = scsi_device_lookup(s2_lu->host,0,0,test=='L');
    if (!sdev) { kfree(buf); return -ENODEV; }
    rc = scsi_execute_cmd(sdev,cdb,REQ_OP_DRV_OUT,buf,size,3*HZ,0,NULL);
    scsi_device_put(sdev);
    kfree(buf);
    return rc>0 ? 0 : -EIO;
}
