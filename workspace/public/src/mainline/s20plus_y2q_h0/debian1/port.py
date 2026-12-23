"""Apply the narrow Debian delta to the retained station2 and long-off sources."""
from pathlib import Path
import sys
import shutil

here = Path(__file__).resolve().parent
d, src, longoff, station, donor = map(Path, sys.argv[1:])
old = longoff/'retained/linux-6.18/init'
target = src/'init'


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError(old)
    return text.replace(old, new)


def span(text, start, end, new):
    a = text.index(start)
    return text[:a] + new + text[text.index(end, a):]


# The timer owns thermal liveness. Keep sampling independent of slow workers.
base = (old/'base.c').read_text()
base = replace(base, '#include "off.h"', 'static DECLARE_COMPLETION(services);\n#include "off.h"')
base = span(base, '/* The guardian never', '#include "heap.h"', '#include "guardian.h"\n')
base = replace(base, 'if (IS_ERR(kthread_run(probe_epss', '''wait_for_completion(&services);
	if (!fresh())
		return 0;
	if (IS_ERR(kthread_run(probe_epss''')
base = replace(base, 'if (IS_ERR(kthread_run(monitor', '''owner = kthread_create(guardian, NULL, "y2q-return");
	if (IS_ERR(owner)) {
		owner = NULL;
		return -ENOMEM;
	}
	wake_up_process(owner);
	wait_for_completion(&armed);
	if (IS_ERR(kthread_run(monitor''')
base = replace(base, 'return sysfs_create_file(kernel_kobj, &health_attr.attr);',
               '''filtered = !nf_register_net_hook(&init_net, &input_filter);
	return sysfs_create_file(kernel_kobj, &slot_attr.attr);''')
base = replace(base, 'if (fault("lab,hot")', 'if (fault("lab,late-hot") && sec >= 24)\n\t\treturn BIT(21) | 700;\n\tif (fault("lab,hot")')
(target/'base.c').write_text(base)
for path in [here/'guardian.h', d/'candidate/peers.h', d/'candidate/y2q-trial-data.h']:
    shutil.copyfile(path, target/path.name)

off = (old/'off.h').read_text()
off = replace(off, 'if (task_tgid_nr(current) != 1 || count != 5',
              'if (!completion_done(&services) || !fresh() || task_tgid_nr(current) != 1 || count != 5')
off = replace(off, 'if (bus->retries)', 'if (!fresh() || bus->retries)')
off = replace(off, 'first.mode & ~1 : -1;', 'first.mode & ~1 : !strcmp(result, "already_off") ? first.mode : -1;')
off = replace(off, 'for (i = 1; observe(', 'for (i = 1; !READ_ONCE(stopped) && observe(')
(target/'off.h').write_text(off)

# Remove the user-reachable PON store. Resolve the exact bound driver device
# under the driver core lock and keep the existing board/revision/once checks.
reset = Path('drivers/power/reset')
pon = (donor/reset/'qcom-pon.c').read_text()
pon = span(pon, '\tif (of_device_is_compatible(pdev->dev.of_node, "qcom,pm8998-pon")',
           '\treturn devm_of_platform_populate', '')
(src/reset/'qcom-pon.c').write_text(pon)
inc = Path('drivers/power/reset/y2q-pon-download.inc')
s = (station/inc).read_text()
s = span(s, '/* Included by', 'bool y2q_reason_verified;', 'extern bool y2q_is_owner(void);\n')
s = span(s, 'static ssize_t y2q_download_store', '\tstruct qcom_pon *pon',
         'static int write_reason(struct device *dev)\n{\n')
s = span(s, '\t/* Any thread', '\tif (!pon', '')
s = s[:s.index('\treturn count;')] + '''	return 9;
}

static struct platform_driver qcom_pon_driver;
int y2q_pon_once(void);
int y2q_pon_once(void)
{
	struct device_node *np;
	struct device *dev;
	int result = -ENODEV;

	if (!y2q_is_owner())
		return -EPERM;
	np = of_find_node_by_path(PON_PATH);
	if (!np)
		return -ENODEV;
	dev = driver_find_device_by_of_node(&qcom_pon_driver.driver, np);
	of_node_put(np);
	if (dev) {
		if (device_trylock(dev)) {
			if (dev->driver == &qcom_pon_driver.driver)
				result = write_reason(dev);
			device_unlock(dev);
		}
		put_device(dev);
	}
	return result;
}
'''
path = s.split('expected = of_find_node_by_path(')[1].split(');')[0]
(src/inc).write_text(s.replace('PON_PATH', path))
reboot = Path('kernel/reboot.c')
s = (station/reboot).read_text()
s = replace(s, 'extern bool y2q_reason_verified;', 'extern bool y2q_reason_verified;\n\textern bool y2q_is_owner(void);')
s = replace(s, 'task_tgid_nr(current) == 1 && cmd', 'y2q_is_owner() && cmd')
(src/reboot).write_text(s.replace('original\n\t * PID 1 Download', 'guardian\n\t * Download'))

# Claim the idle state before choosing the restart path. A racing attach
# either won first (direct restart) or cannot pass its Y_IDLE cmpxchg.
radio = Path('drivers/pci/controller/dwc/station.inc')
s = (station/radio).read_text()
s = replace(s, 'bool y2q_station_spent(void);', '''static bool sealed;
static bool retain_dma;
void y2q_station_seal(void);
void y2q_station_seal(void)
{
	smp_store_release(&sealed, true);
	retain_dma = atomic_cmpxchg(&y2q_phase, Y_IDLE, Y_DONE) != Y_IDLE;
}

bool y2q_station_spent(void);''')
s = replace(s, 'return atomic_read_acquire(&y2q_phase) != Y_IDLE;', 'return retain_dma;')
s = replace(s, 'if (!uid_eq(current_euid()', 'if (smp_load_acquire(&sealed) || !uid_eq(current_euid()')
(src/radio).write_text(s)
shutil.copyfile(here/'stop.h', target/'stop.h')

# Only the generic PCI fixture used the old reset predicate to defer probe.
# Keep its live attach decision separate from the terminal DMA snapshot.
if station.name == 'model':
    pci = Path('drivers/net/wireless/broadcom/brcm80211/brcmfmac/pcie.c')
    s = (station/pci).read_text()
    assert s.count('y2q_station_spent') == 2
    (src/pci).write_text(s.replace('y2q_station_spent', 'y2q_sim_attach'))
    with (src/radio).open('a') as f:
        f.write('''
bool y2q_sim_attach(void);
bool y2q_sim_attach(void)
{
	return !smp_load_acquire(&sealed) && atomic_read_acquire(&y2q_phase) == Y_TRAIN;
}
''')
