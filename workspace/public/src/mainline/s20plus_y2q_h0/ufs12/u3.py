"""Bounded U3 overlay after the pinned U2 transformations."""
from pathlib import Path

here = Path(__file__).resolve().parent


def overlay(modify, once):
    def core(s):
        anchor = '/**\n * ufshcd_send_uic_cmd -'
        s = once(s,anchor,(here/'attempt.inc').read_text()+'\n'+anchor)
        # Even if a late completion makes the upstream wait return success,
        # never take it as permission for another command.
        s = once(s,'/**\n * ufshcd_wait_for_uic_cmd -',
                 'static bool y3_late;\n/**\n * ufshcd_wait_for_uic_cmd -')
        s = once(s,'ret = -ETIMEDOUT;\n\t\tdev_err(hba->dev,\n\t\t\t"uic cmd',
                 'y3_late = true;\n\t\tret = -ETIMEDOUT;\n\t\tdev_err(hba->dev,\n\t\t\t"uic cmd')
        anchor = 'int ufshcd_send_uic_cmd(struct ufs_hba *hba, struct uic_command *uic_cmd)\n{'
        s = once(s,anchor,anchor+'\n\tktime_t t;')
        anchor = '\tret = __ufshcd_send_uic_cmd(hba, uic_cmd);\n\tif (!ret)\n\t\tret = ufshcd_wait_for_uic_cmd(hba, uic_cmd);'
        s = once(s,anchor,r'''	atomic_set(&y3_is, 0);
	t = ktime_get();
	if (y3_timeout || !y2q_permit()) {
		ret = -ETIME;
	} else {
		ret = __ufshcd_send_uic_cmd(hba, uic_cmd);
		if (!ret)
			ret = ufshcd_wait_for_uic_cmd(hba, uic_cmd);
		if (y3_late)
			ret = -ETIMEDOUT;
	}
	if (ret < 0)
		y3_timeout = true;
	y3_record(hba, uic_cmd, ret, t);''')
        anchor = 'while (intr_status && retries--) {\n\t\tenabled_intr_status ='
        s = once(s,anchor,'while (intr_status && retries--) {\n\t\tatomic_or(intr_status, &y3_is);\n\t\tenabled_intr_status =')
        anchor = 'static int y2q_start(struct ufs_hba *hba)'
        s = once(s,anchor,(here/'start.inc').read_text()+'\n'+anchor)
        i = s.index('\trc = ufshcd_hba_execute_hce(hba);',s.index(anchor))
        j = s.index('\tufshcd_writel(hba, 0, REG_INTERRUPT_ENABLE);',i)
        return s[:i]+'\trc = y3_startup(hba);\n'+s[j:]

    def qcom(s):
        anchor = 'static int ufs_qcom_power_up_sequence(struct ufs_hba *hba)'
        s = once(s,anchor,'''extern int y3_reset_device(void);
extern void y2q_ufs_note(const char *fmt, ...) __printf(1,2);
'''+anchor)
        s = once(s,anchor+'\n{',anchor+'\n{\n\tstatic unsigned int pass;')
        anchor = '\tret = ufs_qcom_host_reset(hba);\n\tif (ret)\n\t\treturn ret;'
        s = once(s,anchor,r'''	if (++pass > 2)
		return -EALREADY;
	pr_info("U3 a=%u before_bcr cfg1=%x\n", pass, ufshcd_readl(hba, REG_UFS_CFG1));
'''+anchor+r'''
	pr_info("U3 a=%u after_bcr cfg1=%x\n", pass, ufshcd_readl(hba, REG_UFS_CFG1));
	if (pass == 2) {
		if (ufshcd_readl(hba, REG_CONTROLLER_ENABLE) ||
		    ufshcd_readl(hba, REG_UTP_TRANSFER_REQ_LIST_RUN_STOP) ||
		    ufshcd_readl(hba, REG_UTP_TASK_REQ_LIST_RUN_STOP) ||
		    ufshcd_readl(hba, REG_UTP_TRANSFER_REQ_DOOR_BELL) ||
		    ufshcd_readl(hba, REG_UTP_TASK_REQ_DOOR_BELL))
			return -EBUSY;
		ret = y3_reset_device();
		y2q_ufs_note("device_reset=%d\n", ret);
		if (ret)
			return ret;
	}''')
        return s

    def apply(src, name, transform):
        extra = {'drivers/ufs/core/ufshcd.c':core, 'drivers/ufs/host/ufs-qcom.c':qcom}
        if name in extra:
            modify(src,name,lambda text:extra[name](transform(text)))
        else:
            modify(src,name,transform)
    return apply
