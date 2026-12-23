// SPDX-License-Identifier: GPL-2.0-only
/* Called by the bound provider, before generic HCE, PHY, IRQ or list setup. */
#include <linux/iommu.h>
#include <linux/vmalloc.h>
#if !FIXTURE
extern bool y2q_stream_report(char *);
#endif

void y4_trace(void __iomem *b, const char *stage);
void y4_trace(void __iomem *b, const char *stage)
{
    pr_info("U4 %s hce=%x hcs=%x ie=%x is=%x ahit=%x run=%x/%x db=%x/%x\n",
            stage,readl(b+0x34),readl(b+0x30),readl(b+0x24),readl(b+0x20),
            readl(b+0x18),readl(b+0x60),readl(b+0x80),readl(b+0x58),readl(b+0x78));
#if !FIXTURE
    {
        void __iomem *g=ioremap(0x1077000,0x1000);
        void __iomem *q=ioremap(0x108c000,0x1000);
        void __iomem *p=ioremap(0x1d87000,0x1000);

        pr_info("U4 %s cfg1=%x cfg2=%x usclk=%x\n",stage,readl(b+0xdc),
                readl(b+0xe0),readl(b+0xc0));
        if (g && q)
            pr_info("U4 %s bcr=%x qref=%x tx0=%x rx0=%x rx1=%x aux=%x\n",
                    stage,readl(g),readl(q),readl(g+0x1c),readl(g+0x20),
                    readl(g+0xb8),readl(g+0x9c));
        if (p)
            pr_info("U4 %s pcs=%x start=%x pwr=%x swrst=%x linecfg=%x multi=%x cap=%x/%x intf=%x/%x gm=%x/%x dcc=%x/%x\n",
                    stage,readl(p+0xd80),readl(p+0xc00),readl(p+0xc04),readl(p+0xc08),
                    readl(p+0xd48),readl(p+0xde0),readl(p+0xc74),readl(p+0xcb4),
                    readl(p+0x734),readl(p+0xb34),readl(p+0x6dc),readl(p+0xadc),
                    readl(p+0x7bc),readl(p+0xbbc));
        if (p) iounmap(p);
        if (g) iounmap(g);
        if (q) iounmap(q);
    }
#endif
}

static bool y4_mapped(struct device *dev, void *cpu, dma_addr_t dma)
{
#if FIXTURE
    return !inject("unmapped");
#else
    struct iommu_domain *domain = iommu_get_domain_for_dev(dev);
    struct page *page = is_vmalloc_addr(cpu) ? vmalloc_to_page(cpu) :
                        (virt_addr_valid(cpu) ? virt_to_page(cpu) : NULL);
    return domain && page && dma &&
           iommu_iova_to_phys(domain,dma)==page_to_phys(page) &&
           iommu_iova_to_phys(domain,dma+PAGE_SIZE-1)==page_to_phys(page)+PAGE_SIZE-1;
#endif
}

static bool y4_streams(void)
{
#if FIXTURE
    return !inject("bad-stream");
#else
    char routes[550];
    bool ok=y2q_stream_report(routes);
    pr_info("U4 %s",routes);
    return ok;
#endif
}

/* A failed warm link may leave slot zero outstanding. In that case only
 * a lone NOP in our pinned list may be retired by HCE reset. Never reset
 * a busy firmware queue or issue a second media read. */
static bool y4_own_nop(void __iomem *b)
{
    return issued==1 && !read_sent && swap_base(&x,x.slot.list_dma) &&
           readl(b+0x34)==1 && readl(b+0x60)==1 && !readl(b+0x80) &&
           !readl(b+0x78) && !(readl(b+0x58)&~1U) &&
           !readl(b+0x24) && !readl(b+0x18) &&
           !(readl(b+0x20)&INT_FATAL_ERRORS);
}

int y4_warm(struct device *dev, void __iomem *b);
int y4_warm(struct device *dev, void __iomem *b)
{
    static atomic_t once = ATOMIC_INIT(0);
    u32 val, run;
    int rc;
    if (atomic_xchg(&once,1) || !y2q_permit() || !y4_streams())
        return -EPERM;
    y4_trace(b,"inherited");
    if ((!FIXTURE && (readl(b)!=0x1587031f || readl(b+8)!=0x300 ||
                      readl(b+0xe4)!=0x40020000 || readl(b+0xd0)!=0x42)) ||
        readl(b+0x24) || readl(b+0x18) || readl(b+0x78) || readl(b+0x58) ||
        readl(b+0x80) || readl(b+0x34)!=1 || inject("busy"))
        return -EBUSY;
    x.base=b;
    x.hcs=readl(b+REG_CONTROLLER_STATUS);
    x.is=readl(b+REG_INTERRUPT_STATUS);
    run=readl(b+0x60);
    x.original=((u64)readl(b+0x54)<<32)|readl(b+0x50);
    if (run>1 || (x.is & ~(UIC_COMMAND_COMPL|UIC_LINK_STARTUP|UIC_ERROR)) ||
        !swap_ready(&x,x.original,run,false))
        return -EBUSY;
    if (!run || (x.hcs&0xff)!=15 || !x.original || !IS_ALIGNED(x.original,1024) ||
        inject("nolink"))
        return -ENOLINK;
    if (dma_set_mask_and_coherent(dev,DMA_BIT_MASK(32)))
        return -ERANGE;
    x.slot.list=dma_alloc_coherent(dev,PAGE_SIZE,&x.slot.list_dma,GFP_KERNEL);
    x.slot.command=dma_alloc_coherent(dev,PAGE_SIZE,&x.slot.command_dma,GFP_KERNEL);
    payload=dma_alloc_coherent(dev,PAGE_SIZE,&bus,GFP_KERNEL);
    if (!payload || !x.slot.list || !x.slot.command ||
        !IS_ALIGNED(bus | x.slot.list_dma | x.slot.command_dma,PAGE_SIZE) ||
        bus==x.slot.list_dma || bus==x.slot.command_dma ||
        x.slot.list_dma==x.slot.command_dma ||
        !y4_mapped(dev,x.slot.list,x.slot.list_dma) ||
        !y4_mapped(dev,x.slot.command,x.slot.command_dma) ||
        !y4_mapped(dev,payload,bus))
        return -EFAULT;
    memset(x.slot.list,0,PAGE_SIZE);
    memset(x.slot.command,0,PAGE_SIZE);
    memset(payload,0,PAGE_SIZE);
    dma_wmb();
    if (!y4_streams() || !y2q_permit() || !swap_list(&x,x.original,x.slot.list_dma,false))
        return -EBUSY;
    y4_trace(b,"warm-owned");
    rc=sequence();
    y2q_ufs_note("sequence=%d issued=%d sha256_match=%d\n",rc,issued,!rc);
    y4_trace(b,"warm-result");
    if (swap_ready(&x,x.slot.list_dma,1,true)) {
        writel(0,b+0x60);
        if (!swap_ready(&x,x.slot.list_dma,0,true))
            return -EBUSY;
    } else if (!rc || !y4_own_nop(b) || !y2q_permit()) {
        return rc ?: -EBUSY;
    }
    writel(0,b+0x34);
    if (readl_poll_timeout(b+0x34,val,!val,10,100000) ||
        readl(b+0x58) || readl(b+0x78) || readl(b+0x60) || readl(b+0x80))
        return -EBUSY;
    if (!rc) {
        y2q_ufs_note("stopped=1\n");
        return 0;
    }
    if (read_sent || rc==-EPERM || rc==-ERANGE || rc==-EBUSY || !y2q_permit())
        return rc;
    /* No firmware pointer is ever restored. Keep all failed DMA pinned. */
    if (readl(b+0x54) || (readl(b+0x50) && !swap_base(&x,x.slot.list_dma)))
        return -EBUSY;
    writel(0,b+0x50);
    if (!swap_base(&x,0)) return -EBUSY;
    return -ENOLINK;
}
