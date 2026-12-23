/* Load only content named by the private, signed-backup-derived inventory.
 * Directories, modes, links, owners and times always come from the backup.
 * In particular S2b updated the original var/lib directory timestamp.
 */
static int read_inventory(void)
{
    const size_t n=NITEMS*sizeof(*inventory);
    struct stat st;
    int fd=open("/inventory",O_RDONLY|O_CLOEXEC|O_NOFOLLOW);
    if (fd<0 || fstat(fd,&st)) return problem("inventory_open",errno,0);
    if (st.st_size!=n) {close(fd);return problem("inventory_size",st.st_size,n);}
    inventory=mmap(NULL,n,PROT_READ,MAP_PRIVATE,fd,0);
    if (close(fd) || inventory==MAP_FAILED) return problem("inventory_map",errno,0);
    apt_sha(inventory,n,proof.inventory_hash);
    if (memcmp(proof.inventory_hash,inventory_pin,32)) return problem("inventory_sha",0,1);
    return 0;
}

static int check_regular(int root,const struct item *e,int original)
{
    int fd=slot_file(root,e->name,O_RDONLY);
    if (fd<0) return problem("file_open",errno,0);
    struct stat st;
    int rc=0;
    if (fstat(fd,&st)) rc=problem("file_stat",errno,0);
    else if (!S_ISREG(st.st_mode)) rc=problem("file_type",st.st_mode&S_IFMT,S_IFREG);
    else if (st.st_size!=e->size) rc=problem("file_size",st.st_size,e->size);
    unsigned char *bytes=source_data+e->offset;
    if (!rc && original) {
        size_t done=0;
        while (done<e->size) {
            ssize_t n=read(fd,bytes+done,e->size-done);
            if (n<=0) {rc=problem("source_read",n<0?-errno:n,e->size-done);break;}
            done+=n;
        }
        if (!rc) {
            unsigned char hash[32];
            apt_sha(bytes,e->size,hash);
            if (memcmp(hash,e->sha,32)) rc=problem("source_sha",0,1);
        }
    } else if (!rc) {
        /* Full comparison to immutable SHA-verified bytes, including EOF via stat. */
        unsigned char buf[32768];
        size_t done=0;
        while (done<e->size) {
            size_t left=e->size-done;
            ssize_t n=read(fd,buf,left<sizeof buf?left:sizeof buf);
            if (n<=0) {rc=problem("verify_read",n<0?-errno:n,left);break;}
            if (memcmp(bytes+done,buf,n)) {rc=problem("slot_bytes",0,1);break;}
            done+=n;
        }
        if (!rc) {
            ssize_t attrs=flistxattr(fd,NULL,0);
            if (attrs) rc=problem("file_xattrs",attrs<0?-errno:attrs,0);
        }
    }
    if (close(fd)) return problem("file_close",errno,0);
    return rc;
}

static int stage_source(int root)
{
    source_data=mmap(NULL,CONTENT,PROT_READ|PROT_WRITE,MAP_ANONYMOUS|MAP_PRIVATE,-1,0);
    if (source_data==MAP_FAILED) return problem("source_ram",errno,0);
    for (item_number=0;item_number<NITEMS;item_number++) {
        const struct item *e=&inventory[item_number];
        if (!(item_number%64) && !active()) return problem("source_health",0,1);
        if (e->type=='0' && check_regular(root,e,1)) return EIO;
    }
    if (mprotect(source_data,CONTENT,PROT_READ)) return problem("source_seal",errno,0);
    proof.completed|=1;
    return 0;
}

static int compare_slot(int d)
{
    unsigned count=1;
    for (item_number=0;item_number<NITEMS;item_number++) {
        const struct item *e=&inventory[item_number];
        struct stat st;
        if (!(item_number%64) && !active()) return problem("verify_health",0,1);
        if (fstatat(d,e->name,&st,AT_SYMLINK_NOFOLLOW)) return problem("verify_stat",errno,0);
        mode_t kind=e->type=='2'?S_IFLNK:e->type=='5'?S_IFDIR:S_IFREG;
        if (st.st_mode!=(kind|e->mode)) return problem("verify_mode",st.st_mode,kind|e->mode);
        if (st.st_uid!=e->uid) return problem("verify_uid",st.st_uid,e->uid);
        if (st.st_gid!=e->gid) return problem("verify_gid",st.st_gid,e->gid);
        uint64_t ns=st.st_mtim.tv_sec*1000000000ULL+st.st_mtim.tv_nsec;
        if (ns!=e->stamp) return problem("verify_ns",ns,e->stamp);
        if (e->type=='0') {
            unsigned links=!strcmp(e->name,"usr/bin/perl")?2:1;
            if (st.st_nlink!=links) return problem("file_links",st.st_nlink,links);
            if (check_regular(d,e,0)) return EIO;
        } else if (e->type=='1') {
            struct stat peer;
            if (fstatat(d,e->target,&peer,AT_SYMLINK_NOFOLLOW)) return problem("link_stat",errno,0);
            if (peer.st_dev!=st.st_dev || peer.st_ino!=st.st_ino) return problem("same_inode",0,1);
        } else if (e->type=='2') {
            char link[sizeof e->target];
            ssize_t n=readlinkat(d,e->name,link,sizeof link);
            if (n!=(ssize_t)strlen(e->target) || memcmp(link,e->target,n))
                return problem("symlink_match",0,1);
        } else {
            int fd=slot_file(d,e->name,O_RDONLY|O_DIRECTORY);
            if (fd<0) return problem("tree_dir",errno,0);
            ssize_t attrs=flistxattr(fd,NULL,0);
            if (attrs) {close(fd);return problem("dir_xattrs",attrs,0);}
            DIR *dir=fdopendir(fd);
            if (!dir) {close(fd);return problem("dir_stream",errno,0);}
            errno=0;
            struct dirent *de;
            while ((de=readdir(dir)))
                if (strcmp(de->d_name,".") && strcmp(de->d_name,"..")) count++;
            int err=errno;
            if (closedir(dir) || err) return problem("dir_read",err?err:errno,0);
        }
    }
    if (count!=NITEMS) return problem("entry_count",count,NITEMS);
    return 0;
}

static int check_slots(int root)
{
    int p=slot_file(root,PUBLISHED,O_RDONLY|O_DIRECTORY);
    if (p<0) return problem("published",errno,0);
    int rc=vacant(root,STAGING);
    for (unsigned i=0;!rc && i<2;i++) {
        int d=slot_file(p,i?"B":"A",O_RDONLY|O_DIRECTORY);
        if (d<0) {rc=problem("published_slot",errno,0);break;}
        rc=compare_slot(d);
        if (close(d)) rc=problem("verify_close",errno,0);
        if (!rc) proof.completed|=2U<<i;
    }
    if (close(p)) rc=problem("verify_parent",errno,0);
    return rc;
}
