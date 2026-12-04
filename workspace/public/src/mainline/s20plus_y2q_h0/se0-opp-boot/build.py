"""Host-only S20+ G4 successor with independent reserved-RAM checkpoints."""
import argparse
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from build_consolidated import local_adapter, sub

opp = local_adapter(HERE.parent / "se0-opp/build.py",
    "be2ba6df6f1b3a11d61d218cfc8d5b7c19d19d4c009bbfc30d90e660168aabae", [], {})

SCOPED = opp.power.previous.scoped
INCLUDE = "#include <linux/y2q-opp-stages.h>\n"
HEADER = (HERE / "stages.h").read_text()


def change(root, name, pairs, include=""):
    path = root / name
    code = path.read_text()
    for before, after in pairs:
        code = sub(code, before, after)
    path.write_text(include + code)


def mark(stage, value):
    return f"y2q_opp_mark(Y2Q_{stage}, {value});"


def bracket(statement, stage, guard, value="ret"):
    return (statement, f"if ({guard}) {mark(stage, 'Y2Q_ENTER')}\n\t{statement}\n"
                       f"\tif ({guard}) {mark(stage, value)}")


def wrap(kernel, name, function, argument, stage, guard):
    path = kernel / name
    body = sub(path.read_text(), f"static int {function}(",
               f"static int {function}_observed(")
    signature = f"static int {function}({argument})"
    text = f"""{signature}
{{
	bool trace = {guard};
	int ret;

	if (trace)
		{mark(stage, 'Y2Q_ENTER')}
	ret = {function}_observed(pdev);
	if (trace)
		{mark(stage, 'ret')}
	return ret;
}}

"""
    stop = body.index("\n}\n", body.index(f"static int {function}_observed(")) + 3
    path.write_text(INCLUDE + body[:stop] + "\n" + text + body[stop:])


def kernel_hooks(kernel):
    change(kernel, "init/y2q-progress.c", [
        ("static int lane(void)", (HERE / "kernel.inc").read_text() + "\nstatic int lane(void)"),
        ("if (!smp_load_acquire(&recording) || in_interrupt() ||",
         "if (!i || !smp_load_acquire(&recording) || in_interrupt() ||"),
        ("atomic_or(BIT(Y_OPEN), &progress);", "atomic_or(BIT(Y_OPEN), &progress);\n\t"
         + mark("DEFERRED_OPEN", 0)),
        ("if (bit == Y_RETURN_TRUE || bit == Y_RETURN_FALSE)\n\t\tWRITE_ONCE(first_work, NULL);",
         "if (bit == Y_RETURN_TRUE || bit == Y_RETURN_FALSE) {\n\t\tWRITE_ONCE(first_work, NULL);\n\t\t"
         + mark("DEFERRED_RETURN", 0) + "\n\t}"),
        ("if (bit == 306 || bit == 309 || bit == 315)\n\t\ty2q_checkpoint();",
         "switch (bit) {\n" + "".join(
             f"\tcase {code}: {mark(label, 0)} break;\n" for code, label in
             ((306, "BASIC_ENTER"), (312, "BASIC_RETURN"), (313, "INITRAMFS_READY"), (315, "PID1"))) + "\t}"),
        ("armed = false;\n\t\ty2q_progress(315);", "armed = false;\n\t\topp_pid1 = true;\n\t\ty2q_progress(315);"),
    ])
    change(kernel, "kernel/ksysfs.c", [
        ("static struct attribute * kernel_attrs[] = {", """static ssize_t y2q_opp_boot_store(struct kobject *kobj,
		struct kobj_attribute *attr, const char *buf, size_t count)
{
	return y2q_opp_user(buf, count);
}
static struct kobj_attribute y2q_opp_attr = __ATTR_WO(y2q_opp_boot);

static struct attribute * kernel_attrs[] = {
	&y2q_opp_attr.attr,""")
    ], INCLUDE)
    pd = "drivers/pmdomain/qcom/rpmhpd.c"
    wrap(kernel, pd, "rpmhpd_probe", "struct platform_device *pdev", "RPMHPD_PROBE",
         "y2q_pd_target(pdev->dev.of_node)")
    file = kernel / pd
    code = SCOPED(file.read_text(), "static int rpmhpd_probe_observed", [
        bracket("ret = of_genpd_add_provider_onecell(pdev->dev.of_node, data);",
                "PROVIDER", "y2q_pd_target(dev->of_node)")
    ])
    code = SCOPED(code, "static int rpmhpd_send_corner", [
        ("if (sync)\n\t\treturn rpmh_write(pd->dev, state, &cmd, 1);", """if (sync) {
		bool trace = y2q_pd_target(pd->dev->of_node) &&
			!strcmp(pd->res_name, "cx.lvl");
		int ret;

		if (trace)
			y2q_opp_mark(Y2Q_CX_VOTE, Y2Q_ENTER);
		ret = rpmh_write(pd->dev, state, &cmd, 1);
		if (trace)
			y2q_opp_mark(Y2Q_CX_VOTE, ret);
		return ret;
	}""")])
    code = SCOPED(code, "static void rpmhpd_sync_state", [
        ("int ret;", "int ret, first_error = 0;\n\tbool trace = y2q_pd_target(dev->of_node);\n\n"
         "\tif (trace) " + mark("RPMHPD_SYNC", "Y2Q_ENTER")),
        ("if (ret)\n\t\t\tdev_err", "if (ret && !first_error)\n\t\t\tfirst_error = ret;\n\t\tif (ret)\n\t\t\tdev_err"),
        ("mutex_unlock(&rpmhpd_lock);", "mutex_unlock(&rpmhpd_lock);\n\tif (trace) "
         + mark("RPMHPD_SYNC", "first_error"))
    ])
    file.write_text(code)

    attach = "ret = dev_pm_domain_attach(_dev, PD_FLAG_ATTACH_POWER_ON |\n\t\t\t\t\t PD_FLAG_DETACH_POWER_OFF);"
    file = kernel / "drivers/base/platform.c"
    code = SCOPED(file.read_text(), "static int platform_probe", [
        (attach, "\n\t".join([
            "if (trace) " + mark("SE0_ATTACH", "Y2Q_ENTER"),
            "if (y2q_usb_glue(_dev)) " + mark("USB_GDSC", "Y2Q_ENTER"),
            attach,
            "if (y2q_usb_glue(_dev)) " + mark("USB_GDSC", "ret"),
            "if (trace) " + mark("SE0_ATTACH", "ret")])),
        bracket("ret = drv->probe(dev);", "SE0_PROBE", "trace")])
    file.write_text(INCLUDE + code)

    file = kernel / "drivers/base/dd.c"
    file.write_text(INCLUDE + SCOPED(file.read_text(), "static int really_probe", [
        bracket("link_ret = device_links_check_suppliers(dev);",
                "USB_SUPPLIERS", "y2q_usb_glue(dev)", "link_ret")]))
    wrap(kernel, "drivers/usb/dwc3/dwc3-qcom-legacy.c", "dwc3_qcom_probe",
         "struct platform_device *pdev", "DWC3_GLUE", "y2q_usb_glue(&pdev->dev)")
    core = "drivers/usb/dwc3/core.c"
    wrap(kernel, core, "dwc3_probe", "struct platform_device *pdev",
         "DWC3_CORE", "y2q_usb_core(&pdev->dev)")
    file = kernel / core
    file.write_text(SCOPED(file.read_text(), "static int dwc3_core_init", [
        bracket("ret = dwc3_phy_init(dwc);", "DWC3_PHY_INIT", "y2q_usb_core(dwc->dev)"),
        bracket("ret = dwc3_phy_power_on(dwc);", "DWC3_PHY_POWER", "y2q_usb_core(dwc->dev)")]))


def userspace_hooks(candidate):
    shutil.copyfile(HERE / "stages.h", candidate / "stages.h")
    shutil.copyfile(HERE / "userspace.h", candidate / "boot-observation.h")
    path = candidate / "init.c"
    code = sub(path.read_text(), '#include "live-acm.h"\n', "")
    a = code.index('#include "return-acm.h"')
    b = code.index("int main(void)", a)
    code = code[:a] + code[b:]
    code = sub(code, "static void mount_runtime", '#include "boot-observation.h"\n\nstatic void mount_runtime')
    anchor = '    if (mount("configfs", "/config", "configfs", MS_NOSUID | MS_NODEV | MS_NOEXEC, NULL) < 0)\n        park("CONFIGFS_FAILED", errno);'
    code = sub(code, anchor, """    mark_stage(Y2Q_MOUNTS, Y2Q_ENTER);
""" + anchor + "\n    mark_stage(Y2Q_MOUNTS, 0);")
    code = sub(code, "    const char *const directories[] = {",
               "    mark_stage(Y2Q_GADGET, Y2Q_ENTER);\n    const char *const directories[] = {")
    code = sub(code, '    const int error = write_attribute(GADGET "/UDC", UDC);',
               '''    mark_stage(Y2Q_GADGET, 0);
    mark_stage(Y2Q_UDC_BIND, Y2Q_ENTER);
    const int error = write_attribute(GADGET "/UDC", UDC);
    mark_stage(Y2Q_UDC_BIND, -error);''')
    code = sub(code, "    start_observation();", "    mark_stage(Y2Q_UDC_WAIT, Y2Q_ENTER);")
    code = sub(code, "            create_gadget();\n            send_witness();",
               "            mark_stage(Y2Q_UDC_WAIT, 0);\n            create_gadget();\n            observe_gadget();")
    code = sub(code, "        observe_tick();\n", "")
    code = sub(code, '    park("UDC_NOT_PRESENT", ENODEV);',
               '    mark_stage(Y2Q_UDC_WAIT, -ENODEV);\n    park("UDC_NOT_PRESENT", ENODEV);')
    path.write_text(code)


def instrument(candidate):
    opp.instrument(candidate)
    kernel = candidate / "linux-6.18"
    (kernel / "include/linux/y2q-opp-stages.h").write_text(HEADER)
    kernel_hooks(kernel)
    userspace_hooks(candidate)


def main():
    runner = local_adapter(HERE.parent / "se0-bind/build.py",
        "a492a2b200370023a0ae75051ff353b5a764c89dd83a63f0fcd5e1a2364fbf51",
        [('"instrument":instrument', '"instrument":boot_instrument'), ("se0-binding-h0", "se0-opp-boot-h0")],
        {"boot_instrument": instrument})
    runner.main()


if __name__ == "__main__":
    main()
