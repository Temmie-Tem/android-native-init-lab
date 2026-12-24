/* RAM owner only. Keys never come from the package tree. One authenticated
 * operator list for the installation, independent of A/B trial promotion. */
#define S6_RAM "/debian/slot/"
#define S6_KEYS "server6.keys"
#define S6_CTL S6_RAM "enroll"
#define S6_MAX 65536
static struct key_record {
    unsigned char tag[8],seed[32];
    uint32_t length;
    unsigned char data[S6_MAX],mac[32];
} op_list;
static int key_socket=-1;

static int ram_replace(const char *path,const void *data,size_t n)
{
    const char *tmp=S6_RAM ".new";
    int fd=open(tmp,O_CREAT|O_EXCL|O_CLOEXEC|O_NOFOLLOW|O_WRONLY,0600);
    if(fd<0)return errno;
    int ok=write(fd,data,n)==(ssize_t)n && !fchmod(fd,0644);
    if(close(fd) || !ok || rename(tmp,path)){unlink(tmp);return EIO;}
    return 0;
}

static void slot_status(const char *label)
{
    const char *why="";
    switch(proof.reason){
    case 1: why=" (service not ready)"; break;
    case 4: case 5: case 6: case 7: why=" (storage unavailable)"; break;
    case 8: case 69: why=" (wrong storage identity)"; break;
    case 9: case 49: case 50: case 51: why=" (dirty or invalid ext4 or journal)"; break;
    case 11: case 16: why=" (base files could not be verified)"; break;
    }
    if(!strcmp(proof.check,"slots_parent"))why=" (slot directory missing or inaccessible)";
    if(!strcmp(proof.check,"first_S3_map"))why=" (S3 receipt mismatch)";
    if(!strcmp(proof.check,"closed_match"))why=" (slot verification failed)";
    const struct walk_report *v=notice && notice!=MAP_FAILED && !proof.reason?notice:NULL;
    int warning=v && v->check[0];
    const char *file=warning?v->path:refusal_path;
    static char buf[SLOT_ESCAPED+512];
    int n=snprintf(buf,sizeof buf,
        "server6 %s%s source=%c trial=%c recovered=%d phase=%u check=%s measured=%lld limit=%lld errno=%u file=%s skipped_sockets=%u\n",
        label,why,fresh_pair||proof.reserved?current_slot:'-',!read_only_session&&(fresh_pair||proof.reserved)?trial_slot:'-',
        recovered_trial,proof.phase,
        warning?v->check:proof.check[0]?proof.check:"none",warning?v->measured:(long long)proof.observed,
        warning?v->limit:(long long)proof.wanted,proof.rc,file[0]?file:".",v&&v->sockets?v->sockets:skipped_sockets);
    int heat=life->slot_heat;
    if(heat && n>0 && n<(int)sizeof buf)
        n+=snprintf(buf+n,sizeof buf-n,"Thermal shutdown check=cpu_mc measured=%d limit=%d. Verify last closed slot on return.\n",
                    heat,heat>=S4_CPU_STOP_MC?S4_CPU_STOP_MC:S4_CPU_DRAIN_MC);
    if(n>0 && n<(int)sizeof buf){
        int e=ram_replace(S6_RAM "status",buf,n);
        if(e)acm_note("check=slot_banner limit=0 errno",e);
    }
}

static int sign_operators(struct key_record *list)
{
    if(fixed_bytes("/slot.key",apt_key,sizeof apt_key))return problem("operator_key",0,1);
    apt_mac(list,offsetof(struct key_record,mac),list->mac);
    explicit_bzero(apt_key,sizeof apt_key);
    return 0;
}

static int read_operators(int dir,int verify)
{
    struct key_record record={0};
    int fd=slot_file(dir,S6_KEYS,O_RDONLY);
    if(!verify && fresh_pair && fd<0 && errno==ENOENT){
        /* Initial seed is a private, build-time public list. An absent
         * list after bootstrap never restores a removed operator. */
        fd=open("/operator.seed",O_RDONLY|O_CLOEXEC|O_NOFOLLOW);
        if(fd<0)return problem("operator_seed",errno,0);
        struct stat st;
        if(fstat(fd,&st) || st.st_size<0 || st.st_size>S6_MAX ||
           read(fd,record.data,st.st_size)!=st.st_size){
            close(fd);
            return problem("operator_seed_read",errno,0);
        }
        if(close(fd))return problem("operator_seed_close",errno,0);
        memcpy(record.tag,"S6KEYS01",8);
        memcpy(record.seed,seed_map,32);
        record.length=st.st_size;
        op_list=record;
        return 0;
    }
    if(fd<0)return problem("operator_open",errno,0);
    struct stat st;
    int ok=!fstat(fd,&st) && S_ISREG(st.st_mode) && st.st_size==sizeof record &&
        !st.st_uid && st.st_nlink==1 && (st.st_mode&07777)==0600 &&
        read(fd,&record,sizeof record)==sizeof record;
    if(close(fd)|| !ok)return problem("operator_file",0,1);
    if(record.length>S6_MAX)return problem("operator_length",record.length,S6_MAX);
    unsigned char old[32];
    memcpy(old,record.mac,32);
    if(sign_operators(&record))return EIO;
    if(memcmp(old,record.mac,32) || memcmp(record.seed,seed_map,32) ||
       memcmp(record.tag,"S6KEYS01",8))return problem("operator_auth",0,1);
    if(verify && memcmp(&op_list,&record,sizeof record))return problem("operator_readback",0,1);
    op_list=record;
    return 0;
}

static int save_operators(int dir)
{
    if(sign_operators(&op_list))return EIO;
    int fd=slot_file(dir,"server6.keys.new",O_WRONLY|O_CREAT|O_EXCL);
    if(fd<0)return problem("operator_create",errno,0);
    ssize_t wrote=write(fd,&op_list,sizeof op_list);
    int e=fsync(fd);
    if(close(fd)||e)return problem("operator_sync",errno,0);
    if(wrote!=sizeof op_list)return problem("operator_write",wrote,sizeof op_list);
    if(renameat(dir,"server6.keys.new",dir,S6_KEYS) || fsync(dir))
        return problem("operator_publish",errno,0);
    return read_operators(dir,1);
}

static int operator_start(void)
{
    key_socket=broker_socket(S6_CTL);
    if(key_socket<0 || chmod(S6_CTL,0600))return problem("operator_socket",errno,0);
    int e=ram_replace(S6_RAM "operators",op_list.data,op_list.length);
    if(e)return problem("operator_restore",e,0);
    slot_status("disk ready");
    return 0;
}

static int operator_poll(int dir)
{
    int fd=accept4(key_socket,NULL,NULL,SOCK_CLOEXEC|SOCK_NONBLOCK);
    if(fd<0)return errno==EAGAIN || errno==EINTR?0:problem("operator_accept",errno,0);
    struct ucred peer;
    socklen_t len=sizeof peer;
    struct pollfd event={fd,POLLIN,0};
    unsigned char msg[S6_MAX+1];
    int rc=0;
    ssize_t n=-1;
    if(!getsockopt(fd,SOL_SOCKET,SO_PEERCRED,&peer,&len) && len==sizeof peer && !peer.uid &&
       poll(&event,1,200)==1)
        n=recv(fd,msg,sizeof msg,MSG_TRUNC|MSG_DONTWAIT);
    /* The sole caller is RAM systemd's root service after nonce/HMAC
     * verification and canonicalization. Never accept package-socket input. */
    if(n<1 || n>sizeof msg || msg[0]!='K' || life->slot_stop || !active()){
        acm_note("check=operator_frame limit=65537 size",n);
        close(fd);
        return 0;
    }
    memset(op_list.data,0,sizeof op_list.data);
    op_list.length=n-1;
    memcpy(op_list.data,msg+1,n-1);
    /* Withhold supplemental login during the commit. Existing sessions
     * are independent. No success reply until disk and RAM both agree. */
    int e=ram_replace(S6_RAM "operators","",0);
    if(e)rc=problem("operator_lock",e,0);
    else if(save_operators(dir))rc=EIO;
    else if((e=ram_replace(S6_RAM "operators",op_list.data,op_list.length)))
        rc=problem("operator_apply",e,0);
    if(!rc)send(fd,"K",1,MSG_NOSIGNAL);
    close(fd);
    return rc;
}

static void operator_close(void)
{
    if(key_socket>=0){close(key_socket);unlink(S6_CTL);key_socket=-1;}
    unlink(S6_RAM "operators");
}
