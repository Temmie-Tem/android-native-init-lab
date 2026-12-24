"""Apply narrow edits to the private Kbuild source view."""
import re
from pathlib import Path
import sys
from server3_stock import render
from prepare import nodes, require

HERE=Path(__file__).resolve().parent


def once(s, old, new):
    require(s.count(old)==1,'source drift at '+old[:32])
    return s.replace(old,new)


def build(src, w, vendor):
    root=HERE.parents[5]
    main=root.parent/'android-native-init-lab'
    live=main/'workspace/private/outputs/s22plus-abl-dt-d0-20261027-1/live.fdt'
    render(live, vendor, root.parent/'android-native-init-lab-dtmem/workspace/private/outputs/rdx-pair/B/delivery/dtb', w/'stock.h')
    guest=nodes(w/'overlay/merged.dtb')
    zones=(root.parent/'android-native-init-lab-resident/workspace/private/scratch/ram30-armed/board-final/zone_names.inc').read_text()
    names=re.findall(r'"([a-z0-9-]+)"',zones)
    require(len(names)==len(set(names))==17 and all('/thermal-zones/'+z in guest for z in names),'TSENS zones')
    zones='static const char *const s4_zones[] = {'+','.join('"'+z+'"' for z in names)+'};\n'

    # Read the handled IRQ and actual successful OPP request. A failed OPP
    # must not populate current_kbps and suppress the next retry.
    f=Path('drivers/soc/qcom/icc-bwmon.c')
    bw=(src/f).read_text()
    decl='void s4_monitor(struct device *dev, int event, u32 value);\n'
    bw=once(bw,'static irqreturn_t bwmon_intr(',decl+'\nstatic irqreturn_t bwmon_intr(')
    bw=once(bw,'\tzone = get_bitmask_order(status)', '\ts4_monitor(bwmon->dev, 1, 0);\n\tzone = get_bitmask_order(status)')
    bw=once(bw,'\tif (IS_ERR(target_opp))\n\t\treturn IRQ_HANDLED;', '''\tif (IS_ERR(target_opp)) {
\t\ts4_monitor(bwmon->dev, 3, 0);
\t\treturn IRQ_HANDLED;
\t}''')
    bw=once(bw,'\tdev_pm_opp_set_opp(bwmon->dev, target_opp);', '''\tif (dev_pm_opp_set_opp(bwmon->dev, target_opp)) {
\t\ts4_monitor(bwmon->dev, 3, 0);
\t\tgoto out;
\t}
\ts4_monitor(bwmon->dev, 2, bwmon->target_kbps);''')
    bw=once(bw,'\tbwmon_start(bwmon);','\tbwmon_start(bwmon);\n\ts4_monitor(dev, 0, 0);')
    bw=once(bw,'\tfree_irq(bwmon->irq, bwmon);','\tfree_irq(bwmon->irq, bwmon);\n\ts4_monitor(bwmon->dev, 4, 0);')
    (w/'src'/f).write_text(bw)

    f=Path('drivers/interconnect/core.c')
    core=(src/f).read_text()
    core=once(core,'static bool synced_state;', 'static bool synced_state;\n'+(HERE/'server4_sample.inc').read_text())
    core=once(core,'\tif (count < providers_count)\n\t\treturn;', '''\tif (count < providers_count)
\t\treturn;

\ts4_sample(0);''')
    core=once(core,'\n}\nEXPORT_SYMBOL_GPL(icc_sync_state);','\n\ts4_sample(1);\n}\nEXPORT_SYMBOL_GPL(icc_sync_state);')
    core=once(core,'\tmutex_lock(&icc_bw_lock);\n\n\told_avg =', '''\tif (unlikely(peak_bw && path->reqs[0].dev && path->reqs[0].dev->of_node &&
\t    of_device_is_compatible(path->reqs[0].dev->of_node, "qcom,pcie-sm8450-pcie0") &&
\t    path->reqs[path->num_nodes - 1].node->name &&
\t    str_has_prefix(path->reqs[path->num_nodes - 1].node->name, "ebi")))
\t\ts4_pcie();
\tmutex_lock(&icc_bw_lock);

\told_avg =''')

    # Keep the server3 manual request and expiry on their own two paths.
    floor=(HERE/'server3_icc.inc').read_text()
    floor=once(floor,'{ "off", 0, 0 }','{ "auto", 0, 0 }')
    floor=once(floor,'static int s3_level;', 'static int s3_level;\nstatic bool s4_rescue;')
    floor=once(floor,'static int s3_change(int level)\n{','''static int s3_change(int manual)
{
\tint level = manual ?: s4_rescue;
\tint old = s3_level ?: (s3_llcc->reqs[1].peak_bw ? 1 : 0);''')
    floor=once(floor,'level > s3_level && level','level > old && level')
    floor=once(floor,'level && level < s3_level','level && level < old')
    floor=once(floor,'(!level && s3_level)','(!level && old)')
    floor=once(floor,'s3_level = level;', 's3_level = manual;')
    # At HZ=250 a 150 s delayed work item occupies a 16.384 s timer-wheel
    # bucket. Keep the absolute deadline but use the fine bucket near it.
    floor=once(floor,'&s3_release, 150 * HZ);','&s3_release, HZ);')
    floor=once(floor,'''if (s3_level > 0 && time_after_eq(jiffies, s3_deadline))
		s3_change(0);''','''if (s3_level > 0) {
		unsigned long now = jiffies;

		if (time_after_eq(now, s3_deadline))
			s3_change(0);
		else
			mod_delayed_work(system_percpu_wq, &s3_release,
					 min_t(unsigned long, HZ, s3_deadline - now));
	}''')
    floor=once(floor,'if (i == ARRAY_SIZE(s3_levels))','''if (sysfs_streq(buf, "off") && (count == 3 || (count == 4 && buf[3] == '\\n')))
\t\ti = 0;
\tif (i == ARRAY_SIZE(s3_levels))''')
    floor=once(floor,'static int __init s3_init(void)',zones+decl+(HERE/'server_heat.h').read_text()+(HERE/'server4_policy.inc').read_text()+'\nstatic int __init s3_init(void)')
    floor=once(floor,'&dev_attr_bandwidth, &dev_attr_dram','&dev_attr_bandwidth, &dev_attr_dram, &dev_attr_status')
    floor=once(floor,'\treturn 0;\n}\nlate_initcall(s3_init);','\treturn s4_start();\n}\nlate_initcall(s3_init);')
    (w/'src'/f).write_text(core+(w/'stock.h').read_text()+floor)


if __name__=='__main__':
    build(*map(Path,sys.argv[1:]))
