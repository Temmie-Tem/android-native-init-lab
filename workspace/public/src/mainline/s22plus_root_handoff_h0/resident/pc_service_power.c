/* SPDX-License-Identifier: GPL-2.0-only */
/* One FYG8 boot. Fixed sample budget. No gauge/charger setter or bus scan. */
#include <linux/i2c.h>
#include <linux/iio/consumer.h>
#include <linux/ktime.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/of_platform.h>
#include <linux/platform_device.h>
#include <linux/regmap.h>
#include <linux/uidgid.h>
#include "telemetry_core.h"
#include "pc_power_overlay.h"

#if defined(PC_POWER_HOUR)
#define SAMPLE_COUNT 61
#define LAST_SAMPLE_MS 3750000
#elif defined(PC_POWER_THIRTY_MINUTES)
#define SAMPLE_COUNT 31
#define LAST_SAMPLE_MS 1950000
#elif defined(PC_POWER_TEN_MINUTES)
#define SAMPLE_COUNT 11
#define LAST_SAMPLE_MS 750000
#else
#define SAMPLE_COUNT 4
#define LAST_SAMPLE_MS 480000
#endif

#define GPIO_NODE "/soc@0/spmi@c400000/pmic@1/gpio@8800"
#define ADC_NODE "/soc@0/spmi@c400000/pmic@0/adc@3100"
#define I2C_NODE "/soc@0/geniqup@9c0000/i2c@994000"
#define READER_NODE "/s22-service-power-reader"
#define GPIO3_BASE 0x8a00

/* Check live hardware. Never request, configure or enable a GPIO. */
static u64 boot_ms(void) { return ktime_to_ms(ktime_get_boottime()); }
static int pin_read(struct regmap *map,unsigned int offset,unsigned int *value,u64 deadline)
{
    if (boot_ms()>=deadline) return -ETIMEDOUT;
    return regmap_read(map,GPIO3_BASE+offset,value);
}
static int pin_ready(u64 deadline)
{
    struct device_node *node = of_find_node_by_path(GPIO_NODE);
    struct platform_device *gpio;
    struct regmap *map;
    unsigned int type, subtype, source, enable;
    u32 base;
    int rc = -ENODEV;

    if (!node || !of_device_is_compatible(node,"qcom,pm8350-gpio") ||
        of_property_read_u32(node,"reg",&base) || base != 0x8800)
        goto put_node;
    gpio = of_find_device_by_node(node);
    if (!gpio) goto put_node;
    if (!gpio->dev.parent || gpio->dev.parent->of_node != node->parent) goto put_gpio;
    map = dev_get_regmap(gpio->dev.parent,NULL);
    if (!map) goto put_gpio;
    rc = pin_read(map,4,&type,deadline);
    if (rc) goto put_gpio;
    rc = pin_read(map,5,&subtype,deadline);
    if (rc) goto put_gpio;
    if (type != 0x10 || subtype < 0x10 || subtype > 0x15) { rc=-ENODEV; goto put_gpio; }
    rc = pin_read(map,0x44,&source,deadline);
    if (rc) goto put_gpio;
    rc = pin_read(map,0x46,&enable,deadline);
    if (!rc && ((source & 15) || (enable & 0x80))) rc=-ESTALE;
put_gpio:
    put_device(&gpio->dev);
put_node:
    of_node_put(node);
    return rc;
}

struct gauge_bus { struct i2c_client *pmic, *gauge; u64 deadline; };
static int id_byte(void *data,unsigned int addr,unsigned int reg)
{
    struct gauge_bus *bus=data;
    if (addr!=S22_PMIC_ADDRESS || reg>1) return -EINVAL;
    if (boot_ms()>=bus->deadline) return -ETIMEDOUT;
    return i2c_smbus_read_byte_data(bus->pmic,reg);
}
static int gauge_word(void *data,unsigned int addr,unsigned int reg)
{
    struct gauge_bus *bus=data;
    if (addr!=S22_FG_ADDRESS || (reg!=6 && reg!=9 && reg!=10)) return -EINVAL;
    if (boot_ms()>=bus->deadline) return -ETIMEDOUT;
    return i2c_smbus_read_word_data(bus->gauge,reg);
}
static const struct s22_telemetry_ops reads={.read_byte=id_byte,.read_word=gauge_word};

static int read_gauge(struct s22_telemetry_sample *value,u64 deadline)
{
    struct device_node *np=of_find_node_by_path(I2C_NODE);
    struct i2c_adapter *adapter;
    struct gauge_bus bus={.deadline=deadline};
    struct s22_telemetry_state sample={};
    int rc=-ENODEV;
    if (!np || !of_device_is_compatible(np,"qcom,geni-i2c")) goto put_node;
    adapter=of_get_i2c_adapter_by_node(np);
    if (!adapter) goto put_node;
    if (!adapter->dev.parent || adapter->dev.parent->of_node!=np ||
        strcmp(dev_name(adapter->dev.parent),"994000.i2c") ||
        !i2c_check_functionality(adapter,I2C_FUNC_SMBUS_READ_BYTE_DATA|I2C_FUNC_SMBUS_READ_WORD_DATA))
        goto put_adapter;
    /* The kernel arbitrates address ownership, including unbound clients. */
    bus.pmic=i2c_new_dummy_device(adapter,S22_PMIC_ADDRESS);
    if (IS_ERR(bus.pmic)) { rc=PTR_ERR(bus.pmic); goto put_adapter; }
    bus.gauge=i2c_new_dummy_device(adapter,S22_FG_ADDRESS);
    if (IS_ERR(bus.gauge)) { rc=PTR_ERR(bus.gauge); goto put_pmic; }
    rc=s22_telemetry_identity(&reads,&bus);
    if (!rc) {
        s22_telemetry_read(&sample,&reads,&bus,value);
        rc=value->error;
        if (!rc && value->valid!=7) rc=-ERANGE;
    }
    i2c_unregister_device(bus.gauge);
put_pmic:
    i2c_unregister_device(bus.pmic);
put_adapter:
    i2c_put_adapter(adapter);
put_node:
    of_node_put(np);
    return rc;
}

static DEFINE_MUTEX(sample_lock);
static unsigned int samples;
static u64 previous_ms;
static bool stopped;
static int overlay_id;
static int sample_get(char *buf,const struct kernel_param *unused)
{
    struct device_node *reader;
    struct iio_channel *chan;
    struct s22_telemetry_sample gauge={};
    int rc,processed=0,stage=1;
    u64 now,end;
    unsigned int ordinal;
    if (!uid_eq(current_euid(),GLOBAL_ROOT_UID)) return -EPERM;
    mutex_lock(&sample_lock);
    now=boot_ms();
    if (stopped || samples>=SAMPLE_COUNT || now<60000 || now>LAST_SAMPLE_MS ||
        (samples && (now<previous_ms+55000 || now>previous_ms+65000))) {
        rc=-ETIME;goto fail;
    }
    ordinal=++samples;previous_ms=now;
    stage=2;rc=pin_ready(now+3000);
    if (rc) goto fail;
    stage=3;reader=of_find_node_by_path(READER_NODE);
    if (!reader) { rc=-ENODEV;goto fail; }
    chan=fwnode_iio_channel_get_by_name(of_fwnode_handle(reader),"battery");
    of_node_put(reader);
    if (IS_ERR(chan)) { rc=PTR_ERR(chan);goto fail; }
    rc=boot_ms()>=now+3000 ? -ETIMEDOUT : iio_read_channel_processed(chan,&processed);
    iio_channel_release(chan);
    if (rc<0) goto fail;
    stage=4;rc=boot_ms()>=now+3000 ? -ETIMEDOUT : read_gauge(&gauge,now+3000);
    if (rc) goto fail;
    stage=5;end=boot_ms();
    if (end<now || end-now>3000) { rc=-ETIMEDOUT;goto fail; }
    mutex_unlock(&sample_lock);
    return sysfs_emit(buf,"P1 %u %llu %llu %d %u %u %u\n",ordinal,now,end,processed,
                      gauge.soc_raw,gauge.voltage_raw,gauge.current_raw);
fail:
    stopped=true;
    mutex_unlock(&sample_lock);
    return sysfs_emit(buf,"E1 %d %d\n",stage,rc);
}
static const struct kernel_param_ops ops={.get=sample_get};
module_param_cb(snapshot,&ops,NULL,0400);

static int __init setup(void)
{
    struct device_node *adc;
    int rc;
    if (!of_machine_is_compatible("samsung,g0q") || !of_machine_is_compatible("qcom,sm8450")) return -ENODEV;
    adc=of_find_node_by_path(ADC_NODE);
    if (!adc) return -ENODEV;
    rc=(!of_device_is_available(adc) || !of_device_is_compatible(adc,"qcom,spmi-adc7") ||
        of_get_child_count(adc) || of_find_property(adc,"pinctrl-0",NULL)) ? -EINVAL : 0;
    of_node_put(adc);
    if (rc) return rc;
    rc=pin_ready(boot_ms()+3000);if (rc) return rc;
    return of_overlay_fdt_apply(pc_power_overlay,sizeof(pc_power_overlay),&overlay_id,NULL);
}
/* Lifetime is exactly the candidate boot. No unload or reapply interface. */
module_init(setup);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("Bounded FYG8 PC USB service power observation");
