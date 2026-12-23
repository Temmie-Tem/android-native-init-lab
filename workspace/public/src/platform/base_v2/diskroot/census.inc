/* SPDX-License-Identifier: GPL-2.0-only
 * S1, RAM worker only. Reuse the L2 journal validator. Retain a commitment
 * to the inputs needed by a future one-shot writer, not private disk data.
 */
static int census_map(int fd, struct l2_plan *p, uint8_t digest[32])
{
    _Alignas(FS1_BLOCK) uint8_t buf[FS1_BLOCK];
    if (pread(fd,buf,sizeof buf,0)!=sizeof buf ||
        !fs1_superblock(buf+1024,1024,p->uuid,FS1_BLOCKS)) return EUCLEAN;
    memcpy(p->first,buf,sizeof buf);
    if (pread(fd,buf,sizeof buf,FS1_BLOCK)!=sizeof buf) return EIO;
    p->itable=fs1_u32(buf+8);
    if (!p->itable || p->itable>=FS1_BLOCKS || fs1_u32(buf+40) ||
        pread(fd,buf,sizeof buf,p->itable*FS1_BLOCK)!=sizeof buf) return EUCLEAN;
    memcpy(p->inode8,buf+7*256,sizeof p->inode8);
    memset(p->leaf,0,sizeof p->leaf);
    const uint8_t *ext=p->inode8+40;
    if (fs1_u16(ext+6)) {
        uint64_t leaf=fs1_u32(ext+16);
        if (fs1_u16(ext+6)!=1 || !leaf || leaf>=FS1_BLOCKS || fs1_u16(ext+20) ||
            pread(fd,buf,sizeof buf,leaf*FS1_BLOCK)!=sizeof buf) return EUCLEAN;
        memcpy(p->leaf,buf,sizeof buf);
        ext=p->leaf;
    }
    p->journal_lba=fs1_u32(ext+20);
    if (!l2_clean(fd,p,1)) return EUCLEAN;
    struct s22plus_max77705_runtime_sha256 h;
    s22plus_max77705_runtime_sha256_init(&h);
#define S1_INPUT(member) s22plus_max77705_runtime_sha256_update(&h,(const uint8_t *)&p->member,sizeof p->member)
    S1_INPUT(first);
    S1_INPUT(itable);
    S1_INPUT(inode8);
    S1_INPUT(leaf);
    S1_INPUT(journal_lba);
#undef S1_INPUT
    s22plus_max77705_runtime_sha256_final(&h,digest);
    return 0;
}

static int census_dir(int root, dev_t dev, struct ro_result *r)
{
    struct open_how how={.flags=O_DIRECTORY|O_RDONLY|O_CLOEXEC,
        .resolve=RESOLVE_BENEATH|RESOLVE_NO_XDEV|RESOLVE_NO_SYMLINKS};
    int dir=syscall(SYS_openat2,root,"var/lib",&how,sizeof how);
    if (dir<0) return errno;
    struct stat st;
    int rc=ESTALE;
    if (!fstat(dir,&st) && st.st_dev==dev && !st.st_uid && !(st.st_mode&0022)) {
        r->lib=st.st_ino;
        if (fstatat(dir,L2_FILE,&st,AT_SYMLINK_NOFOLLOW)<0 && errno==ENOENT) rc=0;
        else rc=EEXIST;
    }
    return close(dir)?EIO:rc;
}
