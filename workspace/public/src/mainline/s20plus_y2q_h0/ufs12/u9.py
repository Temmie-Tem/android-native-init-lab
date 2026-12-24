"""One idle HCI recovery and sustained read jobs above the U8 cold path."""
from pathlib import Path

here = Path(__file__).resolve().parent
jobs = ('partitions','identify','seq1','seq8','seq32','rand1','rand8','rand32',
        'hash-before','hash-after','sustain')


def user(script,client,once):
    script = once(script,'partitions identify qd1 qd4',' '.join(jobs))
    script = script.replace('cat y2q_ufs','cat y2q_history').replace('/run/u8-', '/run/u9-')
    client = client.replace('U8','U9').replace('u8-','u9-').replace('number > 64','number > 96')
    client = once(client,"'completion=',", """'recovery=', 'software_fault=', 'idle_stop=', 'digest=', 'offline_lus=', 'uic=', 'completion=',""")
    return script,client


def install(src,mode,once):
    init = src/'init'
    for name in ('recover9.inc','model8.inc','irq8.inc','uic8.inc','proof8.inc','mode8.inc'):
        data = (here/name).read_text().replace('U8 ','U9 ')
        if name=='proof8.inc':
            data=data[:data.index('/* Post-job GETs')]
        (init/name).write_text(data)

    f=init/'y2q-read.c'
    s=f.read_text().replace('U8 ','U9 ').replace('Y8_NEXT','Y9_NEXT').replace('arm8','arm9')
    s=once(s,'#define Y8_PROBE 1','#define Y9 1\n#define Y8_PROBE 1')
    s=once(s,'serial>=64','serial>=96')
    s=once(s,'#include "proof8.inc"','#include "proof8.inc"\n#include "recover9.inc"')
    i=s.index('        if (!active && READ_ONCE(y8_requested))')
    j=s.index('#ifndef Y8_PROBE',i)
    s=s[:i]+'''        if (!active && smp_load_acquire(&action)) {
            if (action == Y9_STOP) {
                rc = y9_idle_stop();
                if (rc) break;
                y7_offline(-ESHUTDOWN);
                action_rc = offline_count == 4 ? 0 :
                    y8_fail("offline_lus",offline_count,4,4,-EIO);
                complete(&action_done);
                return 0;
            }
            rc = y9_restart();
            if (rc) break;
            if (inject("repeat-reset")) {
                rc = y9_restart();
                if (rc != -EALREADY) rc = -EINVAL;
                break;
            }
            WRITE_ONCE(action,Y9_NONE);
            action_rc = 0;
            complete(&action_done);
        }
        if (!active)
            wait_event_timeout(queued,READ_ONCE(action) || READ_ONCE(waiting) ||
                               atomic_read(&expired),msecs_to_jiffies(100));
'''+s[j:]
    s=once(s,'    y7_offline(rc);','''    y7_offline(rc);
    if (READ_ONCE(action)) {
        action_rc = rc;
        complete(&action_done);
    }''')
    s=once(s,'{"partitions","identify","qd1","qd4"}','{'+','.join('"'+job+'"' for job in jobs)+'}')
    s=once(s,'        char *argv[] = {"/usr/bin/u8-observe"', '''        if (!strcmp(jobs[i],"hash-after")) {
            rc = y9_control(Y9_RESTART);
            if (rc) break;
        }
        char *argv[] = {"/usr/bin/u9-observe"''')
    s=once(s,'    if (!rc) rc = y8_after_jobs();','''    if (!rc) {
        rc = y9_control(Y9_STOP);
        if (!rc) return 0;
    }''')
    s=once(s,'    if (rc && published) {','    if (rc) {')
    f.write_text(s)
    # sysfs text is one page. Keep the original status file for eligibility
    # and completion. The guest retrieves the complete, bounded history.
    w=init/'watch.inc'
    s=once(w.read_text(),'report[3980]' if mode=='board' else 'report[3500]','report[16384]')
    s=once(s,'n = sysfs_emit(buf, "U%d uptime=%llu\\n%s", TRIAL, ktime_get_seconds(), report);',
           '''n = sysfs_emit(buf, "U%d uptime=%llu\\n%.3000s", TRIAL, ktime_get_seconds(), report);
	if (used > 3000)
		n += sysfs_emit_at(buf, n, "\\n%s", report + max(3000, used-900));''')
    s=once(s,'static struct kobj_attribute ufs_attr', '''static ssize_t y2q_history_read(struct file *file, struct kobject *k,
		const struct bin_attribute *a, char *buf, loff_t off, size_t count)
{
	ssize_t n;
	mutex_lock(&report_lock);
	n = memory_read_from_buffer(buf,count,&off,report,used);
	mutex_unlock(&report_lock);
	return n;
}
static const BIN_ATTR_RO(y2q_history,0);
static struct kobj_attribute ufs_attr''')
    s=once(s,'if (sysfs_create_file(kernel_kobj,','if (sysfs_create_bin_file(kernel_kobj,&bin_attr_y2q_history) ||\n	    sysfs_create_file(kernel_kobj,')
    w.write_text(s)
    if mode=='model':
        return

    f=src/'drivers/ufs/core/ufshcd.c'
    s=once(f.read_text(),'y3_try = 1;', 'if (++y3_try > 2) return -EALREADY;')
    # The old handler must be in charge during UIC. IE is masked and the
    # old UTRCS handler synchronized before changing ownership.
    s=once(s,'/**\n * ufshcd_init - Driver initialization routine', '''int y9_restart_hba(struct ufs_hba *hba);
int y9_restart_hba(struct ufs_hba *hba)
{
	int rc;

	if (y3_try != 1 || y3_timeout || !smp_load_acquire(&y8_irq_owner))
		return -EPERM;
	ufshcd_disable_irq(hba);
	rc = y2q_retire(hba);
	if (rc)
		return rc;
	smp_store_release(&y8_irq_owner, false);
	ufshcd_enable_irq(hba);
	return y2q_start(hba);
}

/**
 * ufshcd_init - Driver initialization routine''')
    f.write_text(s.replace('U8 ','U9 '))
    f=src/'drivers/ufs/host/ufs-qcom.c'
    s=once(f.read_text(),'if (++pass > 1)','if (++pass > 2)')
    s=once(s,'ret = ufs_qcom_host_reset(hba);','''if (pass == 2)
		ufs_qcom_disable_lane_clks(host);
	ret = ufs_qcom_host_reset(hba);''')
    s=once(s,'if (phy->power_count)\n\t\tphy_power_off(phy);','''if (pass == 2)
		host->is_dev_ref_clk_enabled = !!(ufshcd_readl(hba, REG_UFS_CFG1) & BIT(26));
	if (phy->power_count) {
		ret = phy_power_off(phy);
		if (ret)
			return ret;
		if (pass == 2) {
			ret = phy_exit(phy);
			if (ret)
				return ret;
		}
	}''')
    f.write_text(s.replace('U8 ','U9 '))
    for name in ('phy/qualcomm/phy-qcom-qmp-ufs.c','soc/qcom/rpmh-rsc.c'):
        f=src/'drivers'/name
        f.write_text(f.read_text().replace('U8 ','U9 '))
    pins=src/'drivers/pinctrl/qcom/pinctrl-msm.c'
    pins.write_text(once(pins.read_text(),'atomic_xchg(&spent, 1)','atomic_inc_return(&spent) > 2'))
