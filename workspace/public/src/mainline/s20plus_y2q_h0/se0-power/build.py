"""Build a boot-only S20+ SE0 power supplier observer on the qualified G2 board."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from build_consolidated import local_adapter, sub

previous = local_adapter(HERE.parent / "se0-bind/build.py",
    "a492a2b200370023a0ae75051ff353b5a764c89dd83a63f0fcd5e1a2364fbf51", [], {})
checked = previous.parent.checked
HEADER = """bool y2q_rsc_target(const struct device_node *node);
bool y2q_pd_target(const struct device_node *node);
void y2q_rsc_mark(const struct device_node *node, unsigned int phase, int rc);
void y2q_pd_added(const struct device_node *node, int rc);
void y2q_pd_mark(const struct device_node *node, unsigned int phase, int rc);
"""

def instrument(candidate):
    previous.instrument(candidate)
    kernel = candidate / "linux-6.18"
    header = kernel / "include/linux/y2q-se0-bind.h"
    header.write_text(sub(header.read_text(), "#endif", HEADER + "#endif"))
    drivers = kernel / "drivers"
    i2c = drivers / "i2c/busses/i2c-qcom-geni.c"
    i2c.write_text(i2c.read_text() + (HERE / "trace.inc").read_text())
    path = drivers / "of/platform.c"
    code = checked(path, "64f41dd2b9112f4e7fc5d2a99bf2097ff8412ed213429fce7fa58d69f2b2611f")
    path.write_text(sub(code, "added = of_device_add(dev);", """y2q_pd_added(np, 65535);
	added = of_device_add(dev);
	y2q_pd_added(np, added);"""))
    path = drivers / "soc/qcom/rpmh-rsc.c"
    code = checked(path, "a2c6d893d334b5af299aaddc821d46d5cd3b1e843a94a5a6469ffce5f1f1b25d")
    for site, statement in [
        ("y2q_provider_progress(1,0);", "y2q_rsc_mark(dn, 3, 65535);"),
        ("y2q_provider_progress(2,ret);", "y2q_rsc_mark(dn, 3, ret);"),
        ("y2q_provider_progress(3,0);", "y2q_rsc_mark(dn, 4, 65535);"),
        ("y2q_provider_progress(4,ret);", "y2q_rsc_mark(dn, 4, ret);")]:
        code = sub(code, site, site + "\n\t" + statement)
    path.write_text('#include <linux/y2q-se0-bind.h>\n' + code)
    # The RPMhPD callback is also used for other SoCs. The recorder checks
    # the selected node itself before publishing every result.
    path = drivers / "pmdomain/qcom/rpmhpd.c"
    code = checked(path, "b3f07e7aed1f23d09851ede99c7670ebcc11ae3d79728ff2aaee7055b9b29a3f")
    alterations = [
        ("desc = of_device_get_match_data(dev);", "y2q_pd_mark(dev->of_node, 1, 65535);\n\tdesc = of_device_get_match_data(dev);"),
        ("return of_genpd_add_provider_onecell(pdev->dev.of_node, data);", """y2q_pd_mark(dev->of_node, 3, 65535);
	ret = of_genpd_add_provider_onecell(pdev->dev.of_node, data);
	y2q_pd_mark(dev->of_node, 3, ret);
	return ret;""")]
    code = previous.scoped(code, "static int rpmhpd_probe", alterations)
    # Record callback exits before the final provider-registration call.
    start = code.index("static int rpmhpd_probe(")
    end = code.index("y2q_pd_mark(dev->of_node, 3, 65535);", start)
    segment = code[start:end]
    import re
    segment, count = re.subn(r"return (-E[A-Z]+|ret);",
        r"return y2q_pd_probe_failure(dev->of_node, \1);", segment)
    if count != 6:
        raise ValueError(f"unexpected RPMhPD error exit count {count}")
    code = code[:start] + """static int y2q_pd_probe_failure(struct device_node *node, int error)
{
	y2q_pd_mark(node, 2, error);
	return error;
}

""" + segment + code[end:]
    path.write_text('#include <linux/y2q-se0-bind.h>\n' + code)
    for name, site, node, stage in [
        ("dd.c", "link_ret = device_links_check_suppliers(dev);", "dev", 1),
        ("platform.c", "ret = dev_pm_domain_attach(_dev, PD_FLAG_ATTACH_POWER_ON |\n\t\t\t\t\t PD_FLAG_DETACH_POWER_OFF);", "_dev", 2)]:
        path = drivers / "base" / name
        rc = site.split()[0]
        driver = "drv" if name == "dd.c" else "_dev->driver"
        guard = f'if ({driver} && !strcmp({driver}->name, "rpmh"))'
        path.write_text(sub(path.read_text(), site, f'{guard} y2q_rsc_mark({node}->of_node, {stage}, 65535);\n\t' + site +
            f'\n\t{guard} y2q_rsc_mark({node}->of_node, {stage}, {rc});'))
    path = candidate / "return-acm.h"
    code = sub(path.read_text(), "unsigned ms, wrapper, driver, path, error;",
               "unsigned ms, wrapper, driver, path, rsc, added, pd;")
    line = '    s->path = kernel_word("/sys/module/i2c_qcom_geni/parameters/se0_matching");'
    code = sub(code, line, line + "".join(
        f'\n    s->{field} = kernel_word("/sys/module/i2c_qcom_geni/parameters/{param}");'
        for field, param in (("rsc","se0_rsc"),("added","se0_pd_added"),("pd","se0_pd"))))
    row = "%u,%08x,%08x,%08x"
    code = sub(code, "G2 " + row + " " + row, "G3 " + " ".join([row + ",%08x,%08x,%08x"] * 2))
    for sample, suffix in (("early", ","), ("late", ");")):
        code = sub(code, sample+".path"+suffix, ",".join(sample+"."+f for f in ("path","rsc","added","pd"))+suffix)
    path.write_text(code)

if __name__ == "__main__":
    original = HERE.parent / "se0-bind/build.py"
    runner = local_adapter(original, "a492a2b200370023a0ae75051ff353b5a764c89dd83a63f0fcd5e1a2364fbf51",
        [('"instrument":instrument', '"instrument":power_instrument'), ("se0-binding-h0","se0-power-h0")],
        {"power_instrument": instrument})
    runner.main()
