/* VM-only, common single and batch virtio submission. Backing file is
 * writable so that an accidental submission is independently detectable. */
#include <linux/unaligned.h>
#include "pure.h"
static atomic_t reads, rejected, mutations;
static int ro_stat(char *buf,const struct kernel_param *kp)
{
    u32 a[G0Q_GATE_SNAPSHOT_WORDS]={atomic_read(&reads),atomic_read(&rejected)};
    return g0q_gate_final_line(buf,a,atomic_read(&mutations));
}
static const struct kernel_param_ops ro_ops={.get=ro_stat};
module_param_cb(handoff_final_gate,&ro_ops,NULL,0400);

static bool ro_allow(struct virtblk_req *v)
{
    u64 sector=le64_to_cpu(v->out_hdr.sector);
    unsigned bytes=blk_rq_bytes(blk_mq_rq_from_pdu(v));
    unsigned char cdb[16]={0x88};
    put_unaligned_be64(sector>>3,cdb+2);
    put_unaligned_be32(bytes>>12,cdb+10);
    if(le32_to_cpu(v->out_hdr.type)!=VIRTIO_BLK_T_IN)
        atomic_inc(&mutations);
    else if(!(sector & 7) && ro_scsi(cdb,16,0,1,0,bytes)){
        atomic_inc(&reads);
        return true;
    }
    atomic_inc(&rejected);
    return false;
}
