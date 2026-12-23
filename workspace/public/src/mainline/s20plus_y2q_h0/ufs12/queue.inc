/* The generic core has never installed a list. No free/unmap path after
 * publication, even on a timeout. Only local coherent RAM can be targeted. */
#include <linux/iopoll.h>
#include <linux/atomic.h>
#include <linux/completion.h>
#include <linux/cred.h>
#include <linux/kobject.h>

static atomic_t taken = ATOMIC_INIT(0);
int y2q_owned(struct device *dev, void __iomem *b);
int y2q_owned(struct device *dev, void __iomem *b)
{
    u32 val;
    int rc = -EBUSY;

    if (atomic_xchg(&taken,1) || !y2q_permit())
        return -EPERM;
    x.base=b;
    x.hcs=readl(b+REG_CONTROLLER_STATUS);
    x.is=readl(b+REG_INTERRUPT_STATUS);
    y2q_ufs_note("link hcs=%x is=%x\n",x.hcs,x.is);
    if ((x.hcs & 0xff) != 15 || (x.is & ~(UIC_COMMAND_COMPL | UIC_LINK_STARTUP)) ||
        !swap_ready(&x,0,0,false) || inject("busy"))
        return -EBUSY;
    if (dma_set_mask_and_coherent(dev,DMA_BIT_MASK(32)))
        return -ERANGE;
    x.slot.list=dma_alloc_coherent(dev,PAGE_SIZE,&x.slot.list_dma,GFP_KERNEL);
    x.slot.command=dma_alloc_coherent(dev,PAGE_SIZE,&x.slot.command_dma,GFP_KERNEL);
    payload=dma_alloc_coherent(dev,PAGE_SIZE,&bus,GFP_KERNEL);
    if (!payload || !x.slot.list || !x.slot.command ||
        !IS_ALIGNED(bus | x.slot.list_dma | x.slot.command_dma,PAGE_SIZE) ||
        bus==x.slot.list_dma || bus==x.slot.command_dma ||
        x.slot.list_dma==x.slot.command_dma || !x.slot.list_dma)
        return -ENOMEM;
    memset(x.slot.list,0,PAGE_SIZE);
    dma_wmb();
    if (!swap_ready(&x,0,0,false) || !y2q_permit())
        return -EPERM;
    writel(0,b+REG_UTP_TRANSFER_REQ_LIST_BASE_H);
    if (!swap_ready(&x,0,0,false)) return -EIO;
    writel(lower_32_bits(x.slot.list_dma),b+REG_UTP_TRANSFER_REQ_LIST_BASE_L);
    if (!swap_ready(&x,x.slot.list_dma,0,false)) return -EIO;
    writel(1,b+REG_UTP_TRANSFER_REQ_LIST_RUN_STOP);
    if (!swap_ready(&x,x.slot.list_dma,1,false)) return -EIO;
    rc=sequence();
    y2q_ufs_note("sequence=%d issued=%d sha256_match=%d\n",rc,issued,!rc);
    if (!swap_ready(&x,x.slot.list_dma,1,true)) return rc ?: -EBUSY;
    writel(0,b+REG_UTP_TRANSFER_REQ_LIST_RUN_STOP);
    if (!swap_ready(&x,x.slot.list_dma,0,true)) return -EBUSY;
    writel(0,b+REG_CONTROLLER_ENABLE);
    if (readl_poll_timeout(b+REG_CONTROLLER_ENABLE,val,!val,10,100000) ||
        readl(b+REG_UTP_TRANSFER_REQ_DOOR_BELL) ||
        readl(b+REG_UTP_TASK_REQ_DOOR_BELL) ||
        readl(b+REG_UTP_TRANSFER_REQ_LIST_RUN_STOP) ||
        readl(b+REG_UTP_TASK_REQ_LIST_RUN_STOP)) return -EIO;
    y2q_ufs_note("stopped=1\n");
    return rc;
}

#if FIXTURE
static int launch(void)
{
    struct pci_dev *pdev;
    void __iomem *b;
    u32 val;

    pdev=pci_get_device(0x1b36,0x0013,NULL);
    if (!pdev || pdev->class!=0x010901 || pdev->driver ||
        pci_enable_device_mem(pdev) || pci_request_region(pdev,0,"u2-vm"))
        return -ENODEV;
    b=pci_iomap(pdev,0,4096);
    if (!b || readl(b+REG_UFS_VERSION)!=0x400)
        return -EINVAL;
    pci_set_master(pdev);
    writel(1,b+REG_CONTROLLER_ENABLE);
    writel(UIC_CMD_DME_LINK_STARTUP,b+REG_UIC_COMMAND);
    if (readl_poll_timeout(b+REG_INTERRUPT_STATUS,val,val & UIC_COMMAND_COMPL,10,100000))
        return -ETIMEDOUT;
    return y2q_owned(&pdev->dev,b);
}
#else
extern int y2q_register_host(void);
#define launch y2q_register_host
#endif

static DECLARE_COMPLETION(start);
static atomic_t armed = ATOMIC_INIT(0);
static ssize_t request_store(struct kobject *k,struct kobj_attribute *attr,
                             const char *buf,size_t n)
{
    if (!uid_eq(current_euid(),KUIDT_INIT(1000)) || n!=4 || memcmp(buf,"read",4) ||
        !y2q_permit() || atomic_cmpxchg(&armed,0,1))
        return -EPERM;
    complete(&start);
    return n;
}
static struct kobj_attribute request = __ATTR(y2q_read_once,0200,NULL,request_store);

static int __init request_init(void)
{
    int rc;
    if (!of_machine_is_compatible("samsung,y2q")) return -EINVAL;
    rc=sysfs_create_file(kernel_kobj,&request.attr);
    if (rc) return rc;
    return sysfs_file_change_owner(kernel_kobj,"y2q_read_once",KUIDT_INIT(1000),KGIDT_INIT(1000));
}
late_initcall(request_init);

int y2q_cold(void);
int y2q_cold(void)
{
    y2q_ufs_note("eligible=1\n");
#if FIXTURE
    if (!inject("manual"))
        complete(&start);
#endif
    while (!try_wait_for_completion(&start)) {
        if (!y2q_permit()) return -ETIME;
        msleep(100);
    }
    if (!y2q_permit()) return -EPERM;
    return launch();
}
