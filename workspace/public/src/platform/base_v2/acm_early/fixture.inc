/* Only the virtual mailbox and MUIC-side attach state are synthetic.
 * usb(), configfs, dummy_hcd, network() and the ACM receiver are real. */
#define MX_FAKE 1
static uint64_t mx_now(void);
static uint8_t mx_udc_state(void);
static int mx_raw_read(uint8_t, uint8_t, uint8_t *, uint16_t);
static int mx_raw_write(uint8_t, const uint8_t *, uint16_t);
#include "board.inc"
#include <ifaddrs.h>
#include <assert.h>
static uint8_t opcode;
static uint8_t vm_control1 = MX_COM_OPEN;
static uint64_t mx_now(void) { return now_ms(); }
static uint8_t mx_udc_state(void) {
    return vm_control1 == MX_COM_USB ? MX_UDC_CONFIGURED : MX_UDC_NOT_ATTACHED;
}

static int mx_raw_write(uint8_t addr, const uint8_t *p, uint16_t n)
{
    assert(addr == MX_USBC_ADDR);
    if (n == 3) {
        assert(p[0] == MX_AP_DATAOUT0 && p[1] == MX_CTRL1_WRITE && p[2] == MX_COM_USB);
        vm_control1 = p[2];
        dprintf(2,"VM COM_USB\n");
    }
    if (p[0] == MX_AP_DATAOUT0) opcode = p[1];
    return 0;
}

static int mx_raw_read(uint8_t addr, uint8_t reg, uint8_t *p, uint16_t n)
{
    memset(p, 0, n);
    /* Reproduce the three diagnostic failures on both healthy predecessors. */
    if (addr == MX_FSA_ADDR) return -1;
    if (addr == MX_PMIC_ADDR) *p = reg ? MX_PMIC_REV_LOW3 : MX_PMIC_ID_EXPECTED;
    if (addr != MX_USBC_ADDR) return 0;
    switch (reg) {
    case MX_BC_STATUS: *p = MX_BC_VBUSDET | MX_CHGTYP_CDP; break;
    case MX_CC_STATUS0: *p = MX_CC_STAT_SINK; break;
    case MX_UIC_INT: *p = opcode ? MX_APCMDRES : 0; break;
    case MX_AP_DATAIN0:
        assert(n == 2 && opcode);
        p[0] = opcode;
        p[1] = vm_control1;
        opcode = 0;
        break;
    }
    return 0;
}

static void check_link(const char *stage, int up)
{
    struct ifaddrs *all;
    int found = 0, addresses = 0;
    assert(!getifaddrs(&all));
    for (struct ifaddrs *a = all; a; a = a->ifa_next) {
        if (strcmp(a->ifa_name,"usb0")) continue;
        found++;
        assert(!!(a->ifa_flags & IFF_UP) == up);
        if (a->ifa_addr && (a->ifa_addr->sa_family == AF_INET ||
                            a->ifa_addr->sa_family == AF_INET6)) addresses++;
    }
    freeifaddrs(all);
    assert(found && !!addresses == up);
    if (!up) {
        const char *files[] = {"/proc/net/route", "/proc/net/ipv6_route"};
        for (int i=0; i<2; i++) {
            FILE *f=fopen(files[i],"r");
            char line[512];
            assert(f);
            while (fgets(line,sizeof line,f)) assert(!strstr(line,"usb0"));
            assert(feof(f) && !fclose(f));
        }
    }
    dprintf(2,"VM %s usb0=%s\n",stage,up ? "up" : "down");
}

static void vm_start(void)
{
    const char *mods[]={"/dummy_hcd.ko","/cdc-acm.ko"};
    for (int i=0; i<2; i++) {
        int fd=open(mods[i],O_RDONLY|O_CLOEXEC);
        assert(fd>=0 && !syscall(SYS_finit_module,fd,"",0) && !close(fd));
    }
    pid_t p=fork();
    assert(p>=0);
    if (!p) {
        while (access("/dev/ttyACM0",F_OK)) usleep(10000);
        execl("/proof","proof","relay",NULL);
        _exit(1);
    }
}

static void vm_report(void)
{
    unsigned char report[MX_RECORD_SIZE];
    mx_fill(report);
    char line[2*MX_RECORD_SIZE+1];
    for (unsigned i=0; i<MX_RECORD_SIZE; ++i)
        snprintf(line+2*i,3,"%02x",report[i]);
    dprintf(2,"VM receipt %s\n",line);
}
