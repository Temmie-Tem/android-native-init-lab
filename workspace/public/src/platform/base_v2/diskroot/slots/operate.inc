/* One isolated owner keeps the same LU and partition descriptors until
 * ordinary unmount, exclusive flush, window close and read-only verification.
 */
static int active(void) {return service_live();}
static void progress_mark(const char *label)
{
#ifdef PAIR_VM
    dprintf(1,"VM STEP %s\n",label);
#else
    acm_note(label,proof.phase);
#endif
}
static int problem(const char *name,long long got,long long limit);
#include "plant.inc"

static int problem(const char *name,long long got,long long limit)
{
    if (!proof.reason) {
        snprintf(proof.check,sizeof proof.check,"%s",name);
        proof.observed=got;
        proof.wanted=limit;
        proof.index=item_number;
        fault(70,EIO);
    }
    return EIO;
}

#include "verify.inc"
#ifdef SLOT_SERVICE
#include "service.inc"
#endif

static int space_for_job(int root)
{
    struct statvfs space;
    if (fstatvfs(root,&space)) return problem("space",errno,0);
    if (space.f_frsize!=4096) return problem("units",space.f_frsize,4096);
    if (space.f_bavail<2621440) return problem("available",space.f_bavail,2621440);
    if (space.f_favail<100000) return problem("free_inodes",space.f_favail,100000);
    return 0;
}

static int run_pass(int pass)
{
    const int rw=pass==2;
    proof.pass=pass;
    if (!l2_device(part_fd,plan.part,FS1_BYTES,!rw)) return EIO;
    char source[64];
    snprintf(source,sizeof source,"/proc/self/fd/%d",part_fd);
    int rc=0;
    if (mount(source,L2_ROOT,"ext4",L2_SAFE|(rw?0:MS_RDONLY),
              rw?"data=ordered,barrier=1,nodiscard,noinit_itable,errors=remount-ro":
              "noload,nodiscard,noinit_itable,errors=remount-ro")) {
        rc=problem("mount",errno,0);
    } else {
        int root=open(L2_ROOT,O_DIRECTORY|O_RDONLY|O_NOFOLLOW|O_CLOEXEC);
        struct stat st;
        struct statvfs sv;
        if (root<0 || fstat(root,&st) || fstatvfs(root,&sv)) rc=problem("mount_stat",errno,0);
        else if (st.st_dev!=plan.part) rc=problem("mount_dev",0,1);
        else if ((sv.f_flag&(L2_SAFE|ST_RDONLY))!=(L2_SAFE|(rw?0:ST_RDONLY)))
            rc=problem("mount_flags",sv.f_flag&(L2_SAFE|ST_RDONLY),L2_SAFE|(rw?0:ST_RDONLY));
        else if (pass!=3 && space_for_job(root)) rc=EIO;
        else if (!active()) rc=problem("pass_live",0,1);
#ifdef SLOT_SERVICE
        else rc=service_pass(root,pass);
#else
        else if (pass==1) {
            if (vacant(root,PUBLISHED) || vacant(root,STAGING)) rc=EEXIST;
            else rc=stage_source(root);
        } else if (rw) {
            if (window(L2_RESERVE)) rc=EPERM;
            else rc=plant(root);
        } else rc=check_slots(root);
#endif
        if (root>=0 && rw && syncfs(root)) rc=problem("syncfs",errno,0);
        if (root>=0 && close(root)) rc=problem("close_root",errno,0);
        if (umount(L2_ROOT)) {problem("unmount",errno,0);return EBUSY;}
    }
    int claim=open(source,O_RDONLY|O_CLOEXEC|O_EXCL);
    if (claim<0) {problem("exclusive",errno,0);return EBUSY;}
    if (rw && fsync(claim)) rc=problem("release_flush",errno,0);
    if (close(claim)) rc=problem("claim_close",errno,0);
    return rc;
}

static int operate(void)
{
    int rc;
    if (memcmp(proof.before,seed_map,32)) return problem("pre_map_match",0,1);
    if ((rc=read_inventory())) return rc;
    if ((rc=fingerprints())) return fault(11,rc);
    if ((rc=l2_run(L2_VERIFY,whole_fd,part_fd,&plan))) return fault(16,rc);
    if ((rc=run_pass(1))) return rc;
    if (!l2_identity(whole_fd,part_fd,&plan)) return fault(69,ESTALE);
    if (!l2_clean(part_fd,&plan,1)) return fault(50,EUCLEAN);
    proof.phase=4;
    rc=window(L2_BEGIN);
    if (!rc) rc=run_pass(2);
    int end=window(L2_END);
    if (rc || end) return rc?rc:EUCLEAN;
    proof.phase=5;
    if (!l2_identity(whole_fd,part_fd,&plan) || !l2_clean(part_fd,&plan,0)) return fault(51,EUCLEAN);
    if ((rc=census_map(part_fd,&plan,proof.post))) return problem("post_map",rc,0);
    if (close(part_fd)) return fault(14,EIO);
    part_fd=open("/run/part",O_RDONLY|O_DIRECT|O_CLOEXEC|O_NOFOLLOW);
    if (part_fd<0) return problem("reopen",errno,0);
    proof.phase=6;
    if ((rc=l2_run(L2_VERIFY,whole_fd,part_fd,&plan))) return fault(16,rc);
    if ((rc=run_pass(3))) return rc;
    if ((rc=fingerprints())) return fault(16,rc);
    uint8_t final[32];
    if (!l2_identity(whole_fd,part_fd,&plan) || census_map(part_fd,&plan,final) ||
        memcmp(proof.post,final,32) || close(part_fd) || close(whole_fd)) return fault(17,EUCLEAN);
    proof.release=proof.verified=1;
    if (!active()) return fault(18,ETIMEDOUT);
    return 0;
}
