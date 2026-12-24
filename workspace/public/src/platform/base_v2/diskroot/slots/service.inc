/* No station protocol or guardian change. The parent alone holds the LU
 * window. A nested PID 1 gives the whole disk job one termination boundary. */
#ifndef PAIR_VM
static int slot_listener;
#endif
#include "digest.inc"
struct child_note {
    _Atomic int inspect,ready,fetch,want,actual,pending,saved,web_error;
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
static char current_slot='A', trial_slot='B';
static int fresh_pair,recovered_trial,read_only_session;
struct walk_report {
    char check[32],path[SLOT_ESCAPED];
    long long measured,limit;
    unsigned sockets;
};
static struct walk_report *notice;
#include "session.inc"
#ifdef SERVER6
#include "operators.inc"
#include "inspect.inc"
#endif
#define ACTIVE_NAME "session.pending"
#define CLOSED_NAME "session.closed"

struct checkpoint {
    uint8_t domain[8],seed[32],nonce[32],plan[32],whole[32],web,mac[32];
};

static int checkpoint(int slot,char role,int web,struct checkpoint *out,enum walk_mode mode)
{
    if(web && !web_port(web))return problem("http_policy",web,0);
    out->web=web;
    memcpy(out->domain,"S4ABV3-",7);
    out->domain[7]=role;
    memcpy(out->seed,seed_map,32);
    memcpy(out->nonce,proof.nonce,32);
    memcpy(out->plan,proof.inventory_hash,32);
    if (walk_slot(slot,out->whole,-1,mode)) return EIO;
    if (fixed_bytes("/slot.key",apt_key,sizeof apt_key)) return problem("slot_key",0,1);
    apt_mac((const void*)out,offsetof(struct checkpoint,mac),out->mac);
    explicit_bzero(apt_key,sizeof apt_key);
    return 0;
}

static int open_role(int p,char role)
{
    return slot_file(p,role=='A'?"A":"B",O_RDONLY|O_DIRECTORY);
}

/* session.closed is the only selector. A partial trial never wins by
 * timestamp, by presence of a binary, or by a successful journal replay. */
static int check_marker(int p,int first)
{
    int fd=slot_file(p,CLOSED_NAME,O_RDONLY);
    if(fd<0 && errno==ENOENT && first){
        if(memcmp(proof.before,seed_map,32))return problem("first_S3_map",0,1);
        if(vacant(p,ACTIVE_NAME))return EIO;
        for(char slot='A';slot<='B';slot++){
            int dir=open_role(p,slot);
            if(dir<0)return problem("initial_open",errno,0);
            int rc=compare_slot(dir);
            if(close(dir))return problem("initial_close",errno,0);
            if(rc)return rc;
        }
        fresh_pair=1;
        return 0;
    }
    if(fd<0)return problem("closed_marker",errno,0);
    struct stat st;
    struct checkpoint cached,expected;
    int ok=!fstat(fd,&st) && S_ISREG(st.st_mode) && st.st_size==sizeof cached &&
           !st.st_uid && st.st_nlink==1 && (st.st_mode&07777)==0600 &&
           read(fd,&cached,sizeof cached)==sizeof cached;
    if(close(fd) || !ok)return problem("closed_record",0,1);
    char slot=cached.domain[7];
    if(slot!='A' && slot!='B')return problem("slot_letter",slot,0);
    int dir=open_role(p,slot);
    if(dir<0)return problem("closed_open",errno,0);
    int rc=checkpoint(dir,slot,cached.web,&expected,AUTH);
    if(close(dir))return problem("closed_close",errno,0);
    if(rc || memcmp(&cached,&expected,sizeof cached))return problem("closed_match",0,1);
    if(first){
        policy_id=cached.web;
        current_slot=slot;
        trial_slot=slot=='A'?'B':'A';
        proof.reserved=1;
    }else if(slot!=trial_slot)return problem("selected_slot",slot,trial_slot);
    return 0;
}

static int archive_old(int p,const char *name,int directory)
{
    struct stat st;
    if(fstatat(p,name,&st,AT_SYMLINK_NOFOLLOW))
        return errno==ENOENT?0:problem("retained_stat",errno,0);
    if((directory?!S_ISDIR(st.st_mode):!S_ISREG(st.st_mode)) || st.st_uid)
        return problem("retained_type",st.st_mode&S_IFMT,directory?S_IFDIR:S_IFREG);
    char saved[80];
    snprintf(saved,sizeof saved,"retained.%s.%llu",name,(unsigned long long)st.st_ino);
    if(!strcmp(name,ACTIVE_NAME))recovered_trial=1;
    if(renameat2(p,name,p,saved,RENAME_NOREPLACE) || fsync(p))
        return problem("retained_move",errno,0);
    return 0;
}

static int record_slot(int p,int slot,char role)
{
    struct checkpoint mark;
    if(checkpoint(slot,role,policy_id,&mark,SEAL))return EIO;
    int fd=slot_file(p,"session.new",O_WRONLY|O_CREAT|O_EXCL);
    if(fd<0)return problem("seal_create",errno,0);
    int rc=0;
    if(write(fd,&mark,sizeof mark)!=sizeof mark || fsync(fd))rc=problem("seal_sync",errno,0);
    if(close(fd))rc=problem("seal_close",errno,0);
#ifdef SERVER6
    /* Hashing and fsync can span the entire thermal reserve. */
    if(!rc && (life->slot_stop || !active()))rc=problem("seal_live",0,1);
#endif
    if(!rc && (renameat(p,"session.new",p,CLOSED_NAME) || fsync(p) || syncfs(p)))
        rc=problem("seal_publish",errno,0);
    return rc;
}

static int slot_floor(int root)
{
    struct statvfs s;
    struct walk w={0};
    if(fstatvfs(root,&s))return problem("space",errno,0);
    return clone_space(&w,&s,0);
}

static int live_session(int a,int parent_dir)
{
    child_detail=mmap(NULL,sizeof *child_detail,PROT_READ|PROT_WRITE,
                      MAP_ANONYMOUS|MAP_SHARED,-1,0);
    if (child_detail==MAP_FAILED) return problem("child_note",errno,0);
#ifdef SERVER6
    pid_t inspector=0;
    int warned=0, notified=0;
    notice=mmap(NULL,sizeof *notice,PROT_READ|PROT_WRITE,MAP_ANONYMOUS|MAP_SHARED,-1,0);
    if(notice==MAP_FAILED)return problem("notice_alloc",errno,0);
#endif
    int dir=fcntl(a,F_DUPFD_CLOEXEC,10);
    if (dir<0) return problem("dir_ref",errno,0);
#ifndef PAIR_VM
    int ch[2];
    if(socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC|SOCK_NONBLOCK,0,ch))
        return problem("ingress_pair",errno,0);
    int end=fcntl(ch[1],F_DUPFD_CLOEXEC,10);
    if(end<0 || close(ch[1]))return problem("ingress_ref",errno,0);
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
        if(dup3(end,5,O_CLOEXEC)<0)_exit(38);
        ingress=5;
#endif
        if (close_range(6,~0U,0)) _exit(39);
        _exit(session(3));
    }
    close(dir);
#ifndef PAIR_VM
    close(end);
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
            } else if (blocks>=SLOT_BLOCK_LIMIT*3/4 || flushes>=12288) {
                acm_note("slot-blocks",blocks);
                acm_note("slot-flushes",flushes);
                life->slot_stop=1;
            }
        }
#ifdef SERVER6
        if(life->slot_heat && !notified){
            slot_status("thermal drain, finishing current job");
            notified=1;
        }
        if(!life->slot_heat && !read_only_session && !life->slot_stop && child_detail->ready && active()){
            if(!warned && age>=(SLOT_SECONDS-540)*1000ULL){
                warned=1;
                child_detail->inspect=1;
            }
            inspect_poll(&inspector,a);
            int e=key_socket<0?operator_start():operator_poll(parent_dir);
            if(e){rc=e;life->slot_stop=1;}
        }
#endif
        if (life->slot_stop && !requested) requested=now_ms();
        if ((requested && now_ms()-requested>=1500) || !active() || age>=(SLOT_SECONDS-240)*1000ULL) {
            kill(child,SIGKILL);
            do got=waitpid(child,&st,0); while (got<0 && errno==EINTR);
            rc=problem("service_ms",age,(SLOT_SECONDS-240)*1000ULL);
            break;
        }
#ifndef PAIR_VM
        if(!life->slot_stop
#ifdef SERVER6
           && !life->slot_heat
#endif
          )serve_gate(ch[0]);
        else {
            int e=close_gate();
            if(e)rc=problem("gate_emergency",e,0);
            child_detail->actual=e?-e:0;
            /* Acknowledge even a late close. A racing open sees
             * actual=0 and cannot renew the independent stop. */
            child_detail->pending=0;
        }
#endif
        usleep(100000);
    }
#ifndef PAIR_VM
    close(ch[0]);
    if(!read_only_session && close_gate())rc=problem("gate_cleanup",EIO,0);
    if(!rc)policy_id=child_detail->saved;
    if (unlink(CONTROL)) rc=problem("unlink_socket",errno,0);
#endif
#ifdef SERVER6
    if(inspector>0){
        kill(inspector,SIGKILL);
        while(waitpid(inspector,NULL,0)<0 && errno==EINTR){}
    }
    munmap(notice,sizeof *notice);
    notice=NULL;
    operator_close();
    slot_status("disk closing");
#endif
    munmap(child_detail,sizeof *child_detail);
    return rc;
}

/* A valid selector is immutable. A copy refusal cannot make a partial
 * trial authoritative. No package, key or publication changes in rescue. */
static void rescue_slot(int source)
{
    if(life->slot_stop || !active())return;
    read_only_session=1;
    policy_id=0;
#ifdef SERVER6
    slot_status("disk read-only rescue");
#endif
    (void)live_session(source,-1);
}

static int service_write(int p)
{
    if(life->slot_stop)return problem("stop_reserve",1,0);
    if(window(L2_RESERVE))return EPERM;
    if(life->slot_stop)return problem("stop_pending",1,0);
    int source=open_role(p,current_slot);
    if(source<0)return problem("source_open",errno,0);
    int rc=archive_old(p,"session.new",0);
#ifdef SERVER6
    if(!rc)rc=archive_old(p,"server6.keys.new",0);
    if(!rc && fresh_pair)rc=save_operators(p);
#endif
    if(!rc && fresh_pair)rc=record_slot(p,source,current_slot);
    if(!rc && !fresh_pair)rc=archive_old(p,ACTIVE_NAME,0);
    if(!rc){
        int fd=slot_file(p,ACTIVE_NAME,O_WRONLY|O_CREAT|O_EXCL);
        if(fd<0)rc=problem("pending_create",errno,0);
        else {
            if(write(fd,&trial_slot,1)!=1 || fsync(fd) || fsync(p) || syncfs(p))
                rc=problem("pending_sync",errno,0);
            if(close(fd))rc=problem("pending_close",errno,0);
        }
    }
    char target[]={trial_slot,0};
    if(!rc && !fresh_pair){
        if(archive_old(p,target,1))rc=EIO;
        else if(mkdirat(p,target,0700))rc=problem("clone_create",errno,0);
    }
    int trial=-1;
    if(!rc && (trial=open_role(p,trial_slot))<0)rc=problem("trial_open",errno,0);
    if(!rc && !fresh_pair)rc=clone_slot(source,trial);
    if(rc && !fresh_pair)rescue_slot(source);
    if(close(source))rc=problem("source_close",errno,0);
    if(!rc && fsync(p))rc=problem("trial_sync",errno,0);
    if(!rc && (life->slot_stop || !active()))rc=problem("trial_live",0,1);
#ifdef SERVER6
    if(!rc && life->slot_heat)rc=problem("cpu_drain_mc",life->slot_heat,S4_CPU_DRAIN_MC);
#endif
    if(!rc)rc=live_session(trial,p);
    if(!rc && syncfs(trial))rc=problem("root_sync",errno,0);
    if(!rc && (life->slot_stop || !active()))rc=problem("publish_live",0,1);
    if(!rc)rc=record_slot(p,trial,trial_slot);
    if(trial>=0 && close(trial))rc=problem("trial_close",errno,0);
    if(!rc && (unlinkat(p,ACTIVE_NAME,0) || fsync(p) || syncfs(p)))
        rc=problem("pending_clear",errno,0);
    return rc;
}

static int service_pass(int root,int pass)
{
    if(vacant(root,STAGING))return EEXIST;
    int p=slot_file(root,PUBLISHED,O_RDONLY|O_DIRECTORY);
    if(p<0)return problem("slots_parent",errno,0);
    int rc=0;
    if(pass==1){
        if(stage_source(root) || check_marker(p,1))rc=EIO;
        else proof.completed|=2;
    }else if(pass==2)rc=service_write(p);
    else {
        if(vacant(p,ACTIVE_NAME) || check_marker(p,0))rc=EIO;
        else proof.completed|=4;
    }
#ifdef SERVER6
    if(!rc && pass!=2)rc=read_operators(p,pass==3);
#endif
    if(!rc && pass==1){
        int source=open_role(p,current_slot);
        if(source<0)rc=problem("check_source",errno,0);
        else {
            rc=walk_slot(source,NULL,-1,PLAN);
            if(rc && !fresh_pair)rescue_slot(source);
            if(close(source))rc=problem("check_close",errno,0);
        }
    }
    if(close(p))rc=problem("close_slots",errno,0);
    return rc;
}
