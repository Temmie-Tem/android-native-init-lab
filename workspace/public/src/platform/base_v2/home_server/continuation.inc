/* Only the explicit ARM virt test links this file. This is an emulated
 * one-run register, NOT a proposed persistent storage location on g0q. */
#if !defined(PAIR_VM) || !defined(VM_TICKET) || !S7_CUT
#error no model authority on the phone
#endif
struct ticket {
    uint32_t state,entry,blocks,flushes;
    uint64_t start,end;
    uint8_t binding[32],parent[32],generation[32],mac[32];
};
_Static_assert(sizeof(struct ticket)==160,"ticket layout");
static struct ticket saved;
static volatile struct ticket *reg;
static uint8_t first_boot[32];
static int restarted;
static int field(const char *name,unsigned long long measured,unsigned long long required)
{
    if (measured==required) return 0;
    return problem(name,measured,required);
}

static int model_register(void)
{
    /* PCI memory BAR2 of the one QEMU ivshmem-plain device. */
    DIR *dir=opendir("/sys/bus/pci/devices");
    if (!dir) return problem("pci",-errno,0);
    int found=0;
    struct dirent *e;
    while ((e=readdir(dir))) {
        if (e->d_name[0]=='.') continue;
        int d=openat(dirfd(dir),e->d_name,O_DIRECTORY|O_RDONLY|O_CLOEXEC);
        if (d<0) continue;
        char v[32]={0};
        int fd=openat(d,"device",O_RDONLY|O_CLOEXEC);
        if (fd>=0 && read(fd,v,sizeof v-1)>0 && strtoul(v,NULL,0)==0x1110){
            char id[32]={0};
            int vendor=openat(d,"vendor",O_RDONLY|O_CLOEXEC);
            if (vendor>=0 && read(vendor,id,sizeof id-1)>0 && strtoul(id,NULL,0)==0x1af4){
                found++;
                int bar=openat(d,"resource2",O_RDWR|O_SYNC|O_CLOEXEC);
                if (bar>=0) {
                    reg=mmap(NULL,4096,PROT_READ|PROT_WRITE,MAP_SHARED,bar,0);
                    close(bar);
                }
            }
            if (vendor>=0) close(vendor);
        }
        if (fd>=0) close(fd);
        close(d);
    }
    closedir(dir);
    if (field("one_bar",found,1)) return EIO;
    return field("mapped_bar",reg!=MAP_FAILED && reg,1);
}

static void ticket_mac(struct ticket *t,uint8_t tag[32])
{
    apt_mac(t,offsetof(struct ticket,mac),tag);
}
static int ticket_check(struct ticket *t,uint64_t now,int dirty)
{
    uint8_t tag[32],binding[32];
    ticket_mac(t,tag);
    if (fixed_bytes("/lab-binding",binding,32)) return problem("binding_file",0,1);
    if (field("ticket_mac",!memcmp(t->mac,tag,32),1) ||
        field("image_run",!memcmp(t->binding,binding,32),1) ||
        field("entry",t->entry,41) || field("blocks",t->blocks,S7_BLOCKS) ||
        field("flushes",t->flushes,S7_FLUSHES) || field("phase",t->state,dirty?2:1)) return EIO;
    if (t->start>now) return problem("rollback",now,t->start);
    if (t->end<t->start || t->end-t->start>S7_LEASE_MS/1000)
        return problem("lifetime",t->end-t->start,S7_LEASE_MS/1000);
    if (now+48>=t->end) return problem("expired",now+48,t->end);
    if (dirty && !memcmp(t->parent,(uint8_t[32]){0},32)) return problem("missing_parent",0,1);
    if (dirty && !memcmp(t->parent,first_boot,32)) return problem("same_boot",1,0);
    return 0;
}

static int ticket_generation(const struct ticket *t,const uint8_t *live)
{
    return field("resume_generation",!memcmp(t->generation,live,32),1);
}

static int lab_permit(void)
{
    if (model_register()) return EIO;
    /* Model the firmware spend BEFORE possible mount. A torn record is
     * invalid. Never infer a new first boot from an empty register. */
    saved=*reg;
    reg->state=0;
    __sync_synchronize();
    if (field("spent",reg->state,0)) return EIO;
    char boot[40];
    if (ro_text("/proc/sys/kernel/random/boot_id",boot,sizeof boot) ||
        fixed_bytes("/lab-secret",apt_key,32)) return problem("lab_inputs",0,1);
    boot[36]=0;
    apt_sha(boot,36,first_boot);
    unsigned long long issue=now_ms();
    time_t now=time(NULL);
    int rc=now<0?problem("clock",now,0):ticket_check(&saved,now,s7_replay);
    explicit_bzero(apt_key,32);
    if (rc || field("model_live",active() && !life->slot_stop && !life->slot_heat,1)) return EIO;
    restarted=s7_replay;
    if (restarted) {
        shell("ip link set wlan0 down");
        dprintf(2,"TICKET_SPENT no_station=1 wlan=down\n");
    }
    /* Whole-second RTC. Round down by an extra two seconds. Kernel
     * still measures on this boot's monotonic clock. No renewal. */
    unsigned long long end=issue+(saved.end-now-2)*1000;
    int fd=open(S7_RAM "permit",O_WRONLY|O_CREAT|O_EXCL,0600);
    if (fd<0) return problem("mailbox",-errno,0);
    int ok=dprintf(fd,"%s %llu %llu %u %u %s %064u\n",boot,issue,end,S7_BLOCKS,
                   S7_FLUSHES,S7_SCOPE_HASH,1)>0;
    if (close(fd) || !ok) return problem("mailbox_write",0,1);
    dprintf(2,"LAB_TERM portion=%u remaining=%llu\n",saved.state,end-issue);
    return 0;
}

static int ticket_ready(int parent)
{
    static const char *file="C/home/lab/synced";
    if (!restarted) {
        int fd=slot_file(parent,file,O_WRONLY|O_CREAT|O_EXCL);
        int dir=slot_file(parent,"C/home/lab",O_DIRECTORY|O_RDONLY);
        if (fd<0 || dir<0 || write(fd,saved.binding,32)!=32 || fsync(fd) || close(fd) ||
            fsync(dir) || close(dir)) return problem("sync_witness",-errno,0);
        if (!s7_admit() || reg->state)
            return problem("arm",0,1);
        time_t now=time(NULL);
        if (now<0 || now<(time_t)saved.start || now+48>=(time_t)saved.end)
            return problem("arm_time",now,saved.end-48);
        saved.start=now;
        saved.state=2;
        memcpy(saved.parent,first_boot,32);
        memcpy(saved.generation,s7_binding,32);
        if (fixed_bytes("/lab-secret",apt_key,32)) return problem("secret_file",0,1);
        ticket_mac(&saved,saved.mac);
        explicit_bzero(apt_key,32);
        saved.state=0;
        *reg=saved;
        __sync_synchronize();
        reg->state=2;
        __sync_synchronize();
        if (field("arm_state",reg->state,2)) return EIO;
        dprintf(2,"LAB_ARMED witness_synced=1\n");
    } else {
        if (ticket_generation(&saved,s7_binding)) return EIO;
        uint8_t data[33];
        int fd=slot_file(parent,file,O_RDONLY);
        if (fd<0 || read(fd,data,sizeof data)!=32 || close(fd) ||
            memcmp(data,saved.binding,32)) return problem("witness",0,1);
        shell("dmesg | grep 'EXT4-fs (sda41): recovery complete' && "
              "! dmesg | grep -Ei 'EXT4-fs (error|warning)|JBD2:.*(abort|error)'");
        dprintf(2,"LAB_WITNESS_OK same_generation=1\n");
    }
    return 0;
}
