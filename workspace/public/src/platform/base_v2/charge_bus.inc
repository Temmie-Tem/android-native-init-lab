/* Included only by the opt-in meter. No caller-selected register or byte. */
struct charge_sample {
    unsigned ok, input, prot, mode;
};
static struct charge_sample control;
static unsigned charge_owner, charge_stamp, charge_soc, charge_detail;
static int charge_adapter;

/* All four reads use the meter's existing 0x69 reservation. */
static int charge_snapshot(struct i2c_client *client, u64 deadline)
{
    static const u8 regs[]={0xb2,0xb3,0xbd,0xb7};
    u8 value[4];
    for (unsigned i=0;i<4;i++) {
        if (boot_ms()>=deadline) return -ETIME;
        int v=i2c_smbus_read_byte_data(client,regs[i]);
        if (v<0) return v;
        value[i]=v;
    }
    control=(struct charge_sample){value[0],value[1],value[2],value[3]};
    charge_adapter=client->adapter->nr;
    charge_owner=task_ppid_nr(current);
    return 0;
}

static int charge_read(struct i2c_adapter *a, u8 addr, u8 reg, u8 expected)
{
    u8 data=0;
    struct i2c_msg msg[]={
        {.addr=addr,.len=1,.buf=&reg},
        {.addr=addr,.flags=I2C_M_RD,.len=1,.buf=&data}
    };
    return __i2c_transfer(a,msg,2)==2 && data==expected;
}

static int charge_change(struct i2c_adapter *a, u64 deadline)
{
    int rc=-EIO;
    if ((control.mode!=4 && control.mode!=5) || (control.ok&0x60)!=0x40 ||
        (control.input&0x60)!=0x60 || (control.prot&12)!=12) return -EINVAL;
    if ((control.mode==4 && charge_detail!=0x38) ||
        (charge_detail&15)==0x0b) return -EINVAL;
    struct i2c_client *top=i2c_new_dummy_device(a,0x66);
    if (IS_ERR(top)) return PTR_ERR(top);
    struct i2c_client *chg=i2c_new_dummy_device(a,0x69);
    if (!IS_ERR(chg)) {
        if (i2c_trylock_bus(a,I2C_LOCK_SEGMENT)) {
            u8 bytes[]={0xb7,control.mode^1};
            struct i2c_msg msg={.addr=0x69,.len=2,.buf=bytes};
            if (!a->retries && charge_read(a,0x66,0,0x15) && charge_read(a,0x66,1,2) &&
                charge_read(a,0x69,0xb2,control.ok) && charge_read(a,0x69,0xb3,control.input) &&
                charge_read(a,0x69,0xbd,control.prot) && charge_read(a,0x69,0xb4,charge_detail) &&
                charge_read(a,0x69,0xb7,control.mode) &&
                !a->retries && boot_ms()<deadline && __i2c_transfer(a,&msg,1)==1 &&
                charge_read(a,0x69,0xb7,control.mode^1)) rc=0;
            i2c_unlock_bus(a,I2C_LOCK_SEGMENT);
        }
        i2c_unregister_device(chg);
    }
    i2c_unregister_device(top);
    return rc;
}

/* A single request for the sampled direction, consumed before any I/O.
 * Module parameters serialize this callback and snapshot on the same lock. */
static int charge_set(const char *value, const struct kernel_param *kp)
{
    unsigned seq,stamp,when,old,soc;
    char tail;
    (void)kp;
    if (!charge_stamp || stopped || !uid_eq(current_euid(),GLOBAL_ROOT_UID) ||
        task_tgid_nr(current)!=charge_owner) return -EPERM;
    stopped=true;
    if (sscanf(value,"%u %u %u %u %u%c",&seq,&stamp,&when,&old,&soc,&tail)!=5 ||
        seq!=samples || stamp!=charge_stamp || old!=control.mode || soc!=charge_soc ||
        when<stamp || when>boot_ms()) return -EINVAL;
    charge_stamp=0;
    struct i2c_adapter *a=i2c_get_adapter(charge_adapter);
    if (!a) return -ENODEV;
    int rc=-ENODEV;
    struct device_node *np=of_find_node_by_path(I2C_NODE);
    if (np && a->dev.parent && a->dev.parent->of_node==np &&
        !strcmp(dev_name(a->dev.parent),"994000.i2c"))
        rc=charge_change(a,min(stamp+5000ULL,when+750ULL));
    of_node_put(np);
    i2c_put_adapter(a);
    if (!rc) stopped=false;
    return rc;
}
static const struct kernel_param_ops charge_ops={.set=charge_set};
module_param_cb(charge_once,&charge_ops,NULL,0200);
