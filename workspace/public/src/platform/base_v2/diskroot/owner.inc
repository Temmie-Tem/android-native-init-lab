/* SPDX-License-Identifier: GPL-2.0-only
 * RAM worker owns one software read-only hold. Never clear hardware or
 * driver protection. No other disk users, revalidation or hotplug.
 */
static bool s2_drained;
static struct task_struct *s2_owner;
static struct gendisk *s2_held;
static unsigned int s2_reason;

void s2_claim_owner(void);
void s2_claim_owner(void)
{
    get_task_struct(current);
    WRITE_ONCE(s2_owner, current);
}

static bool s2_alive(void)
{
    struct task_struct *owner = READ_ONCE(s2_owner);
    return owner && !(READ_ONCE(owner->flags) & PF_EXITING) &&
        !READ_ONCE(owner->exit_state) && !fatal_signal_pending(owner);
}

static bool s2_bad(unsigned int reason, bool bad)
{
    if (bad)
        cmpxchg(&s2_reason, 0U, reason);
    return bad;
}

int s2_hold_ro(struct gendisk *disk);
int s2_hold_ro(struct gendisk *disk)
{
    if (s2_bad(101, s2_held || get_disk_ro(disk)))
        return -EROFS;
    bdev_set_flag(disk->part0, BD_READ_ONLY);
    s2_held = disk;
    return 0;
}

static bool s2_ready(struct block_device *p)
{
    struct gendisk *d = p->bd_disk;
    return !(s2_bad(102, s2_held != d) ||
             s2_bad(103, test_bit(GD_READ_ONLY, &d->state)) ||
             s2_bad(104, bdev_test_flag(p, BD_READ_ONLY)) ||
             s2_bad(105, !bdev_test_flag(d->part0, BD_READ_ONLY)) ||
             s2_bad(106, !bdev_write_cache(p)) ||
             s2_bad(107, !bdev_fua(p)));
}

#ifdef PAIR_PCI_TEST
/* The PCI adapter has no OF handover. Only it has this test control. */
static int s2_vm_hold(unsigned int fd, unsigned int inject)
{
    struct file *f = fget(fd);
    int rc = -EINVAL;
    if (f && S_ISBLK(file_inode(f)->i_mode) && s2_lu && !s2_tried) {
        struct block_device *w = file_bdev(f);
        if (w == w->bd_disk->part0 && w->bd_disk->queue == s2_lu->request_queue) {
            if (inject == 1) set_disk_ro(w->bd_disk, true);
            if (inject == 2) bdev_set_flag(w, BD_READ_ONLY);
            rc = s2_hold_ro(w->bd_disk);
            if (!rc && inject == 3) set_disk_ro(w->bd_disk, true);
        }
    }
    if (f) fput(f);
    return rc;
}
#endif
