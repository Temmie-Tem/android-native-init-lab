/* Run only in the RAM owner, while no disk processes exist. A is the
 * authenticated source, B may be the abandoned run 31 trial. Never
 * clean, rename or execute either. No lookup through a guest symlink. */
#include <stddef.h>
#include "layout.h"
static uint8_t s7_binding[32];
static int s7_admit(void) {return !life->slot_stop && !life->slot_heat && active() &&
    (!s7_lease.until || (now_ms()+S7_DRAIN_MS<s7_lease.until && access(S7_RAM "withdrawn",F_OK) && errno==ENOENT));}
static int s7_enroll(int p);
static int s7_keys(int p);
#include "rescue.inc"
#define S7_STAGE ".C.staging"
#define S7_SELECT "server7.active"
#define S7_TEMP ".server7.new"
struct s7_selector {
    uint8_t domain[8],seed[32],inventory[32],nonce[32],uuid[16];
    uint64_t parent,inode;
    uint32_t generation,version;
    uint8_t mac[32];
};
static int s7_create;
static int s7_run(int parent,int first,int replay);
static int s7_prepare(int c);

static int s7_room(int parent)
{
    struct statvfs fs;
    if (fstatvfs(parent,&fs)) return problem("capacity",errno,0);
    if (fs.f_frsize!=FS1_BLOCK) return problem("block_bytes",fs.f_frsize,FS1_BLOCK);
    if (fs.f_bavail<S7_BLOCKS+RESERVE_BLOCKS)
        return problem("free_blocks",fs.f_bavail,S7_BLOCKS+RESERVE_BLOCKS);
    if (fs.f_favail<NITEMS*2) return problem("free_inodes",fs.f_favail,NITEMS*2);
    return 0;
}

static int s7_identity(int p,int c,struct s7_selector *id)
{
    struct stat st;
    if (fstat(p,&st)) return problem("parent_stat",errno,0);
    id->parent=st.st_ino;
    if (fstat(c,&st)) return problem("root_stat",errno,0);
    if (st.st_uid || (st.st_mode&0022)) return problem("root_owner_mode",0,1);
    id->inode=st.st_ino;
    if (ioctl(c,FS_IOC_GETVERSION,&id->generation)) return problem("generation",errno,0);
    id->version=2;
    memcpy(id->domain,"S7-C-02",8);
    memcpy(id->nonce,proof.nonce,32);
    memcpy(id->uuid,plan.uuid,16);
    memcpy(id->seed,seed_map,32);
    memcpy(id->inventory,inventory_pin,32);
    if (fixed_bytes("/slot.key",apt_key,32)) return problem("selector_key",0,1);
    apt_mac((const void*)id,offsetof(struct s7_selector,mac),id->mac);
    explicit_bzero(apt_key,32);
    memcpy(s7_binding,id->mac,sizeof s7_binding);
    return 0;
}

static int s7_selected(int p)
{
    struct s7_selector want={0}, got;
    int c=slot_file(p,"C",O_DIRECTORY|O_RDONLY);
    if (c<0) return problem("C_open",errno,0);
    int rc=s7_identity(p,c,&want);
    if (close(c)) return problem("C_close",errno,0);
    if (rc) return rc;
    int f=slot_file(p,S7_SELECT,O_RDONLY);
    if (f<0) return problem("selector_open",errno,0);
    struct stat s;
    int ok=!fstat(f,&s) && s.st_mode==(S_IFREG|0600) && !s.st_uid && s.st_nlink==1 &&
        s.st_size==sizeof got && read(f,&got,sizeof got)==sizeof got;
    if (close(f) || !ok) return problem("selector_record",0,1);
    if (memcmp(&got,&want,sizeof got)) return problem("selector_auth",0,1);
    return s7_keys(p);
}

static int s7_open_live(int parent)
{
    int p=slot_file(parent,S7_LIVE,O_DIRECTORY|O_RDONLY);
    struct stat st;
    if (p<0) {problem("live_open",errno,0);return -1;}
    if (fstat(p,&st) || st.st_uid || (st.st_mode&07777)!=0700) {
        close(p);problem("live_owner_mode",0,1);return -1;
    }
    return p;
}

/* No selector in the legacy location may ever cause key re-enrolment.
 * Only total absence of a committed generation permits bootstrap. */
static int s7_preflight(int parent)
{
    struct stat st;
    if (vacant(parent,S7_SELECT)) return EEXIST;
    if (!fstatat(parent,S7_LIVE,&st,AT_SYMLINK_NOFOLLOW)) {
        int p=s7_open_live(parent);
        if (p<0) return EIO;
        int rc=s7_selected(p);
#if defined(PAIR_VM) && S7_CUT
        /* The cut marker lives inside the selected generation. Refuse a
         * repeated model cut on the RO pass, before opening the lease.
         * O_EXCL at creation remains the final check. */
        if (!rc) rc=vacant(p,"server7.cut-spent");
#endif
        if (close(p)) return problem("live_close",errno,0);
        return rc;
    }
    if (errno!=ENOENT) return problem("live_stat",errno,0);
    if (S7_RESUME_ONLY) return problem("resume_missing",0,1);
    if (S7_CUT) return problem("cut_needs_C",0,1);
    if (!s7_admit()) return problem("bootstrap_stop",1,0);
    int a=slot_file(parent,"A",O_DIRECTORY|O_RDONLY);
    if (a<0) return problem("A_open",errno,0);
    int rc=stage_source(a);
    if (!rc) rc=compare_slot(a);
    if (close(a)) return problem("A_close",errno,0);
    if (!rc) rc=s7_rescue(parent);
    if (!rc) s7_create=1;
    return rc;
}

/* A random collision fails closed without opening the pre-existing path.
 * No uncommitted directory is searched for data, deleted or reused. */
static int s7_random(char out[40])
{
    uint64_t id[2];
    if (syscall(SYS_getrandom,id,sizeof id,0)!=sizeof id)
        return problem("gen_random",errno,0);
    snprintf(out,40,".s7-%016llx%016llx",(unsigned long long)id[0],(unsigned long long)id[1]);
    return 0;
}

static int s7_stage(int p)
{
    if (!source_data || !s7_admit()) return problem("stage_admit",0,1);
    if (fill_slot(p,S7_STAGE)) return EIO;
    int c=slot_file(p,S7_STAGE,O_DIRECTORY|O_RDONLY);
    if (c<0) return problem("stage_open",errno,0);
    struct s7_selector id={0};
    int rc=compare_slot(c);
    if (!rc) rc=s7_identity(p,c,&id);
    if (!rc && (!s7_admit() || s7_prepare(c) || !s7_admit())) rc=problem("provision",0,1);
    if (close(c)) return problem("stage_close",errno,0);
    if (rc) return rc;
    if (munmap(source_data,CONTENT)) return problem("stage_release",errno,0);
    source_data=NULL;
    if (syncfs(p) || renameat2(p,S7_STAGE,p,"C",RENAME_NOREPLACE) || fsync(p))
        return problem("publish_C",errno,0);
    if (s7_enroll(p)) return EIO;
    int f=slot_file(p,S7_TEMP,O_WRONLY|O_CREAT|O_EXCL);
    if (f<0) return problem("selector_new",errno,0);
    ssize_t n=write(f,&id,sizeof id);
    if (n!=sizeof id) rc=problem("selector_write",n,sizeof id);
    if (!rc && fsync(f)) rc=problem("selector_sync",errno,0);
    if (close(f)) return problem("selector_close",errno,0);
    if (rc) return rc;
    if (!s7_admit() || renameat2(p,S7_TEMP,p,S7_SELECT,RENAME_NOREPLACE) || fsync(p))
        return problem("publish_selector",errno,0);
    return s7_selected(p);
}

static int s7_publish(int parent)
{
    char tmp[40];
    if (s7_random(tmp) || !s7_admit()) return problem("create_stop",1,0);
    if (mkdirat(parent,tmp,0700)) return problem("gen_create",errno,0);
    int p=slot_file(parent,tmp,O_DIRECTORY|O_RDONLY);
    if (p<0) return problem("gen_open",errno,0);
    int rc=s7_stage(p);
    if (close(p)) return problem("gen_close",errno,0);
    if (rc) return rc;
    if (!s7_admit()) return problem("publish_stop",1,0);
    if (renameat2(parent,tmp,parent,S7_LIVE,RENAME_NOREPLACE) || fsync(parent))
        return problem("gen_publish",errno,0);
    return 0;
}

static int service_pass(int root,int pass)
{
    int p=slot_file(root,PUBLISHED,O_DIRECTORY|O_RDONLY);
    if (p<0) return problem("slots_parent",errno,0);
    struct stat st;
    int rc=0;
    if (fstat(p,&st) || st.st_dev!=plan.part || st.st_uid || (st.st_mode&0022))
        rc=problem("slots_parent_identity",0,1);
    if (!rc && pass==1) rc=s7_preflight(p);
    if (!rc && pass==1) rc=s7_room(p);
    if (!rc && pass==2) {
        /* After journal replay verify the original, read-only S2b witness
         * before verifying either the committed generation or stopped A. */
        int dir=slot_file(root,"var/lib",O_RDONLY|O_DIRECTORY);
        if (dir<0 || fstat(dir,&st) || st.st_ino!=seed_ino || st.st_uid || (st.st_mode&0022))
            rc=problem("base_identity",0,1);
        else rc=l2_nonce(dir,&plan,L2_VERIFY,0);
        if (dir>=0 && close(dir)) rc=problem("base_close",errno,0);
        if (!rc && s7_replay) rc=s7_preflight(p);
        if (!rc) rc=s7_room(p);
        if (!rc && s7_create) rc=s7_publish(p);
    }
    if (!rc && pass!=1) {
        int live=s7_open_live(p);
        if (live<0) rc=EIO;
        if (!rc) rc=s7_selected(live);
        if (!rc && pass==2 && s7_admit()) {
            proof.reserved=1;
            proof.completed=3;
            rc=s7_run(live,s7_create,s7_replay);
        }
        if (!rc && pass==3) proof.completed=7;
        if (live>=0 && close(live)) rc=problem("gen_close",errno,0);
    }
    if (close(p)) return problem("slots_close",errno,0);
    return rc;
}
