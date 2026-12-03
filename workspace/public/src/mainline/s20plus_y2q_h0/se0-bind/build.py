"""Build the S20+ device creation and pre-probe observer from the retained SE0 profile."""
from pathlib import Path
import argparse
import shutil
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from build_consolidated import local_adapter,sub

OLD=HERE.parent/"se0-observe"
parent=local_adapter(OLD/"build.py","b66d1152c60b090c77cab5803ff1d13ac0cc4bf238f5d7e53a8cc5fce9067691",[],{})
PINS={"of/platform.c":"800495cd0114062c056842d446e06e53c356416d92644028cec46113f0e5d8fe",
      "base/platform.c":"0c94e649509f4c8df079555e3565b2e000be9db54fa184dcb44d6fc2d0de963f",
      "base/dd.c":"72d100fb5231904be20d843bb8d2d5db6c4874b0b0b57ad04d8610e6bb7ee408",
      "base/core.c":"75f21983369bcafdfc3c5aec19d3a2a17e28f7d2124b7e2d3279bf3012d0b48c"}

def scoped(text, name, replacements):
    begin=text.index(name+"(")
    end=text.index("\n}\n",begin)+3
    body=text[begin:end]
    for a,b in replacements:
        if body.count(a)!=1:
            raise ValueError(f"unexpected site in {name}: {a!r}")
        body=sub(body,a,b)
    return text[:begin]+body+text[end:]

def trace_result(call,phase,var="ret"):
    return (call, f"if (trace) y2q_se0_binding({phase}, 65535);\n\t"+call+
            f"\n\tif (trace) y2q_se0_binding({phase}, {var});")

def core_traces(k):
    sources={f:parent.checked(k/"drivers"/f,h) for f,h in PINS.items()}
    p=sources["of/platform.c"]
    key="/* Make sure it has a compatible property */"
    p=scoped(p,"static int of_platform_bus_create",[(key,
        'y2q_se0_select(bus);\n\tif (y2q_se0_node(bus)) y2q_se0_create(1, 0, 65535);\n\t'+key),
        ('pr_debug("%s() - skipping %pOF, no compatible prop', 'if (y2q_se0_node(bus)) y2q_se0_create(2, 0, 0);\n\t\tpr_debug("%s() - skipping %pOF, no compatible prop'),
        ('pr_debug("%s() - skipping %pOF node', 'if (y2q_se0_node(bus)) y2q_se0_create(3, 0, 0);\n\t\tpr_debug("%s() - skipping %pOF node'),
        ('pr_debug("%s() - skipping %pOF, already populated', 'if (y2q_se0_node(bus)) y2q_se0_create(4, 0, 0);\n\t\tpr_debug("%s() - skipping %pOF, already populated')])
    p=scoped(p,"static struct platform_device *of_platform_device_create_pdata",[
        ("struct platform_device *dev;","struct platform_device *dev;\n\tint added;\n\tbool trace;\n\tu32 resource = 0;\n\ty2q_se0_select(np);\n\ttrace = y2q_se0_node(np);"),
        ("if (!of_device_is_available(np) ||\n\t    of_node_test_and_set_flag(np, OF_POPULATED))\n\t\treturn NULL;",
         "if (!of_device_is_available(np)) {\n\t\tif (trace) y2q_se0_create(5, 0, 0);\n\t\treturn NULL;\n\t}\n"
         "\tif (of_node_test_and_set_flag(np, OF_POPULATED)) {\n\t\tif (trace) y2q_se0_create(6, 0, 0);\n\t\treturn NULL;\n\t}"),
        ("if (!dev)\n\t\tgoto err_clear_flag;","if (!dev) {\n\t\tif (trace) y2q_se0_create(7, 0, 0);\n\t\tgoto err_clear_flag;\n\t}"),
        ("if (of_device_add(dev) != 0) {","if (trace) {\n\t\tresource = y2q_se0_resource(dev);\n\t\ty2q_se0_create(8, resource, 65535);\n\t}\n"
         "\tadded = of_device_add(dev);\n\tif (trace) y2q_se0_create(added ? 8 : 9, resource, added);\n\tif (added != 0) {")])
    sources["of/platform.c"]=p
    p=sources["base/platform.c"]
    p=sub(p,"static int platform_match(struct device *dev, const struct device_driver *drv)",
          "static int se0_original_match(struct device *dev, const struct device_driver *drv)")
    p=sub(p,"static int platform_uevent(",'''static int platform_match(struct device *dev, const struct device_driver *drv)
{
	int result = se0_original_match(dev, drv);
	if (y2q_se0_driver(dev, drv))
		y2q_se0_match(result);
	return result;
}

static int platform_uevent(''')
    p=scoped(p,"static int platform_probe",[
        ("int ret;","int ret;\n\tbool trace = y2q_se0_driver(_dev, _dev->driver);"),
        trace_result("ret = of_clk_set_defaults(_dev->of_node, false);",10),
        trace_result("ret = dev_pm_domain_attach(_dev, PD_FLAG_ATTACH_POWER_ON |\n\t\t\t\t\t PD_FLAG_DETACH_POWER_OFF);",11),
        trace_result("ret = drv->probe(dev);",12)])
    sources["base/platform.c"]=p
    p=sources["base/dd.c"]
    p=scoped(p,"static int __driver_probe_device",[
        ("int ret = 0;","int ret = 0;\n\tbool trace = y2q_se0_driver(dev, drv);\n\tif (trace) y2q_se0_binding(1, 65535);"),
        ("if (dev->p->dead || !device_is_registered(dev))\n\t\treturn -ENODEV;","if (dev->p->dead || !device_is_registered(dev)) {\n\t\tif (trace) y2q_se0_binding(1, -ENODEV);\n\t\treturn -ENODEV;\n\t}"),
        ("if (dev->driver)\n\t\treturn -EBUSY;","if (dev->driver) {\n\t\tif (trace) y2q_se0_binding(1, -EBUSY);\n\t\treturn -EBUSY;\n\t}"),
        ("pm_runtime_get_suppliers(dev);","if (trace) y2q_se0_binding(2, 65535);\n\tpm_runtime_get_suppliers(dev);")])
    p=scoped(p,"static int really_probe",[
        ("int ret, link_ret;","int ret, link_ret;\n\tbool trace = y2q_se0_driver(dev, drv);"),
        ("return -EPROBE_DEFER;","if (trace) y2q_se0_binding(3, -EPROBE_DEFER);\n\t\treturn -EPROBE_DEFER;"),
        trace_result("link_ret = device_links_check_suppliers(dev);",4,"link_ret"),
        ("ret = -EBUSY;","ret = -EBUSY;\n\t\tif (trace) y2q_se0_binding(5, ret);"),
        trace_result("ret = pinctrl_bind_pins(dev);",6),
        trace_result("ret = dev->bus->dma_configure(dev);",7),
        trace_result("ret = driver_sysfs_add(dev);",8),
        trace_result("ret = dev->pm_domain->activate(dev);",9)])
    sources["base/dd.c"]=p
    p=sources["base/core.c"]
    for fw in ("sup_fw","dev_fwnode(link->supplier)"):
        s=f"y2q_supplier(dev, {fw});"
        p=sub(p,s,f"if (y2q_se0_node(dev->of_node)) y2q_se0_supplier({fw});\n\t\t\t"+s)
    sources["base/core.c"]=p
    for f,p in sources.items():
        first=p.index("#include ")
        (k/"drivers"/f).write_text(p[:first]+'#include <linux/y2q-se0-bind.h>\n'+p[first:])
    shutil.copyfile(HERE/"trace.h",k/"include/linux/y2q-se0-bind.h")
    p=k/"drivers/i2c/busses/i2c-qcom-geni.c"
    p.write_text(p.read_text()+(HERE/"trace.inc").read_text())

def instrument(c):
    parent.instrument(c)
    core_traces(c/"linux-6.18")
    path=c/"return-acm.h"
    code=path.read_text()
    a=code.index("    char target[PATH_MAX];")
    b=code.index("\n}",a)
    code=code[:a]+'''    s->ms = (unsigned)(now_ms()-started);
    s->wrapper = kernel_word("/sys/module/i2c_qcom_geni/parameters/se0_creation");
    s->driver = kernel_word("/sys/module/i2c_qcom_geni/parameters/se0_binding");
    s->path = kernel_word("/sys/module/i2c_qcom_geni/parameters/se0_matching");
'''+code[b:]
    code=sub(code,"G1 %u,%08x,%08x,%u,%u %u,%08x,%08x,%u,%u","G2 %u,%08x,%08x,%08x %u,%08x,%08x,%08x")
    code=sub(code,"early.path,early.error,","early.path,")
    code=sub(code,"late.path,late.error);","late.path);")
    path.write_text(code)

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("output",type=Path)
    target=ap.parse_args().output.resolve()
    build=local_adapter(parent.PARENT,parent.PARENT_SHA,[
        ("    elf=c/'ramfs/init'","    instrument(c)\n    elf=c/'ramfs/init'"),
        ("'-Os'","'-Os','-ffunction-sections','-fdata-sections','-Wl,--gc-sections'"),
        ('"-e","POWER_RESET_QCOM_PON"','"-d","POWER_RESET_QCOM_PON"'),
        ("profile='usb-commanded-download-h0'","profile='se0-binding-h0'")],{"instrument":instrument})
    if target.parent!=build.root/"workspace/private/analysis" or target.exists():
        ap.error("choose a fresh private experiment")
    build.d,build.c=target,target/"candidate";build.build()

if __name__=="__main__":
    main()
