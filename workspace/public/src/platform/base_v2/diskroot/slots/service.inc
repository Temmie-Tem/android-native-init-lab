/* No station protocol or guardian change. The parent alone holds the LU
 * window. A nested PID 1 gives the whole disk job one termination boundary. */
#ifndef PAIR_VM
static int slot_listener;
#endif
#include "digest.inc"
struct child_note {
    char check[32];
    int64_t got,limit;
};
static struct child_note *child_detail;
static int child_error(const char *check,int got,int wanted,int status)
{
    if (!child_detail->check[0]) {
        child_detail->got=got;
        child_detail->limit=wanted;
        snprintf(child_detail->check,sizeof child_detail->check,"%s",check);
    }
    return status;
}
#include "session.inc"
#define ACTIVE_NAME "session.pending"
#define CLOSED_NAME "session.closed"

struct checkpoint {
    uint8_t domain[8],seed[32],nonce[32],plan[32],whole[32],mac[32];
};

static int checkpoint(int slot,struct checkpoint *out)
{
    memcpy(out->domain,"S4CLOSE1",8);
    memcpy(out->seed,seed_map,32);
    memcpy(out->nonce,proof.nonce,32);
    memcpy(out->plan,proof.inventory_hash,32);
    if (slot_digest(slot,out->whole)) return EIO;
    if (fixed_bytes("/slot.key",apt_key,sizeof apt_key)) return problem("slot_key",0,1);
    apt_mac((const void*)out,offsetof(struct checkpoint,mac),out->mac);
    explicit_bzero(apt_key,sizeof apt_key);
    return 0;
}

static int check_marker(int p,int a,int allow_fresh)
{
    if (vacant(p,ACTIVE_NAME)) return EBUSY;
    int fd=slot_file(p,CLOSED_NAME,O_RDONLY);
    if (fd<0 && errno==ENOENT && allow_fresh) {
        if (memcmp(proof.before,seed_map,32)) return problem("first_S3_map",0,1);
        return compare_slot(a);
    }
    if (fd<0) return problem("closed_marker",errno,0);
    struct stat st;
    struct checkpoint cached,expected;
    int ok=!fstat(fd,&st) && S_ISREG(st.st_mode) && st.st_size==sizeof cached &&
           !st.st_uid && st.st_nlink==1 && (st.st_mode&07777)==0600 &&
           read(fd,&cached,sizeof cached)==sizeof cached;
    if (close(fd) || !ok) return problem("closed_record",0,1);
    if (checkpoint(a,&expected) || memcmp(&cached,&expected,sizeof cached))
        return problem("closed_match",0,1);
    if (allow_fresh) proof.reserved=1;
    return 0;
}

static int live_session(int a)
{
    child_detail=mmap(NULL,sizeof *child_detail,PROT_READ|PROT_WRITE,
                      MAP_ANONYMOUS|MAP_SHARED,-1,0);
    if (child_detail==MAP_FAILED) return problem("child_note",errno,0);
    int dir=fcntl(a,F_DUPFD_CLOEXEC,10);
    if (dir<0) return problem("dir_ref",errno,0);
#ifndef PAIR_VM
    int ctl=broker_socket(CONTROL);
    if (ctl<0) {close(dir);return problem("listen",errno,0);}
    int listener=fcntl(ctl,F_DUPFD_CLOEXEC,10);
    close(ctl);
    if (listener<0) {close(dir);return problem("socket_ref",errno,0);}
#endif
    pid_t child=syscall(SYS_clone,CLONE_NEWNS|CLONE_NEWPID|CLONE_NEWIPC|CLONE_NEWUTS|SIGCHLD,
                        NULL,NULL,NULL,0);
    if (!child) {
        if (prctl(PR_SET_PDEATHSIG,SIGKILL) || dup3(dir,3,O_CLOEXEC)<0) _exit(37);
#ifndef PAIR_VM
        if (dup3(listener,4,O_CLOEXEC)<0) _exit(38);
        slot_listener=4;
#endif
        if (close_range(5,~0U,0)) _exit(39);
        _exit(session(3));
    }
    close(dir);
#ifndef PAIR_VM
    close(listener);
#endif
    int st=0,rc=0;
    uint64_t requested=0, next_check=0;
    if (child<0) rc=problem("pid_namespace",errno,0);
    else for (;;) {
        pid_t got=waitpid(child,&st,WNOHANG);
        if (got==child) {
            if (st && child_detail->check[0]) {
                child_detail->check[sizeof child_detail->check-1]=0;
                rc=problem(child_detail->check,child_detail->got,child_detail->limit);
            } else if (st) rc=problem("service_exit",WIFEXITED(st)?WEXITSTATUS(st):128+WTERMSIG(st),0);
            break;
        }
        if (got<0 && errno!=EINTR) {rc=problem("service_wait",errno,0);break;}
        uint64_t age=now_ms()-proof.epoch;
        if (age>=next_check) {
            unsigned cmds,blocks,flushes;
            char buf[192];
            next_check=age+500;
            if (ro_text(WINDOW,buf,sizeof buf) ||
                sscanf(buf,"%u %u %u",&cmds,&blocks,&flushes)!=3) {
                problem("window_sample",0,1);
                life->slot_stop=1;
            } else if (blocks>=196608 || flushes>=12288) {
                acm_note("slot-blocks",blocks);
                acm_note("slot-flushes",flushes);
                life->slot_stop=1;
            }
        }
        if (life->slot_stop && !requested) requested=now_ms();
        if ((requested && now_ms()-requested>=1500) || !active() || age>=(SLOT_SECONDS-240)*1000ULL) {
            kill(child,SIGKILL);
            do got=waitpid(child,&st,0); while (got<0 && errno==EINTR);
            rc=problem("service_ms",age,(SLOT_SECONDS-240)*1000ULL);
            break;
        }
        usleep(100000);
    }
#ifndef PAIR_VM
    if (unlink(CONTROL)) rc=problem("unlink_socket",errno,0);
#endif
    munmap(child_detail,sizeof *child_detail);
    return rc;
}

static int service_write(int p,int a)
{
    if (life->slot_stop) return problem("stop_reserve",1,0);
    if (window(L2_RESERVE)) return EPERM;
    if (life->slot_stop) return problem("stop_pending",1,0);
    int fd=slot_file(p,ACTIVE_NAME,O_WRONLY|O_CREAT|O_EXCL);
    if (fd<0) return problem("pending_create",errno,0);
    int rc=0;
    if (fsync(fd) || fsync(p) || syncfs(p)) rc=problem("pending_sync",errno,0);
    if (!rc) rc=live_session(a);
    struct checkpoint mark;
    if (!rc && syncfs(a)) rc=problem("root_sync",errno,0);
    if (!rc) rc=checkpoint(a,&mark);
    if (!rc && (write(fd,&mark,sizeof mark)!=sizeof mark || fsync(fd))) rc=problem("mark_sync",errno,0);
    if (close(fd)) rc=problem("pending_close",errno,0);
    if (!rc && (renameat(p,ACTIVE_NAME,p,CLOSED_NAME) || fsync(p) || syncfs(p)))
        rc=problem("mark_rename",errno,0);
    return rc;
}

static int service_pass(int root,int pass)
{
    if (vacant(root,STAGING)) return EEXIST;
    int p=slot_file(root,PUBLISHED,O_RDONLY|O_DIRECTORY);
    if (p<0) return problem("slots_parent",errno,0);
    int a=slot_file(p,"A",O_RDONLY|O_DIRECTORY);
    int b=slot_file(p,"B",O_RDONLY|O_DIRECTORY);
    int rc=0;
    if (a<0 || b<0) rc=problem("slots_open",errno,0);
    if (!rc && pass==1) {
        if (stage_source(root) || compare_slot(b) || check_marker(p,a,1)) rc=EIO;
        else proof.completed|=2;
    } else if (!rc && pass==2) {
        rc=service_write(p,a);
    } else if (!rc) {
        if (check_marker(p,a,0) || compare_slot(b)) rc=EIO;
        else proof.completed|=4;
    }
    if (a>=0 && close(a)) rc=problem("close_A",errno,0);
    if (b>=0 && close(b)) rc=problem("close_B",errno,0);
    if (close(p)) rc=problem("close_slots",errno,0);
    return rc;
}
