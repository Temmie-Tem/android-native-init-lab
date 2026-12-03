"""Build the exact read-only SE0 probe diagnostic from the qualified cable transport."""
from pathlib import Path
import argparse
import hashlib
import shutil
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from build_consolidated import local_adapter, sub

PARENT = HERE.parent/"usb-control/build.py"
PARENT_SHA = "5820dd57cae4b22eddab24e44edddef5aa90a86e958e57641ac72f84b4731a6b"
CABLE = HERE.parent/"cable-compare"
PINS = {"build.py":"28179158376cd15bad207163c712b1e48c065ed700aa7be471d663ca2957b6b6",
        "observe.h":"52ab596b99aee251eb0eed6c19a4d70b59db094a9de03257f60c212fc4345322"}

def checked(path, digest):
    if hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
        raise ValueError("unexpected "+path.name)
    return path.read_text()

def kernel_probe(path, digest, function, address, markers):
    source=checked(path,digest)
    declaration="static int "+function+"(struct platform_device *pdev)"
    inner=function+"_observed"
    source=sub(source,declaration,'#include "se0-probe.h"\n\nstatic int '+inner+
               "(struct platform_device *pdev, unsigned int *word)")
    begin=source.index("static int "+inner+"(")
    end=source.index("\n}\n",begin)+3
    body=source[begin:end]
    for target,code in markers:
        body=sub(body,target,code+target)
    wrapper=f"""
static int {function}(struct platform_device *pdev)
{{
	unsigned int *word = se0_target(pdev, {address});
	se0_mark(word, 1, 0);
	return se0_finish(word, {inner}(pdev, word));
}}
"""
    path.write_text(source[:begin]+body+wrapper+source[end:])
    shutil.copyfile(HERE/"probe.h",path.parent/"se0-probe.h")

def instrument(candidate):
    adapter=local_adapter(CABLE/"build.py",PINS["build.py"],[],{})
    adapter.instrument(candidate)
    code=checked(CABLE/"observe.h",PINS["observe.h"])
    timing=code[code.index("static long long started;"):code.index("static int i2c_transfer(")]
    serve=code[code.index("static int return_tty("):]
    serve=sub(serve,"stage>INITIAL &&\n            (stage==SAMPLE_COUNT || now-started>=55000)","early.ms")
    a=serve.index("            int n=snprintf(")
    b=serve.index("            if (write(fd,reply",a)
    serve=serve[:a]+'''            struct se0_snapshot late = {0};
            snapshot(&late);
            check_sample_time();
            if (late.ms >= 120000) park("REPORT_DEADLINE",0);
            int n=snprintf(reply,sizeof(reply),"\\nY2QC R " Y2Q_BUILD_ID " %s G1 %u,%08x,%08x,%u,%u %u,%08x,%08x,%u,%u\\n",
                line+sizeof(prefix)-1,early.ms,early.wrapper,early.driver,early.path,early.error,
                late.ms,late.wrapper,late.driver,late.path,late.error);
            if (n<0 || (size_t)n>=sizeof(reply)) park("REPORT_SIZE",0);
'''+serve[b:]
    (candidate/"return-acm.h").write_text('#include <poll.h>\n#include <time.h>\n#include <sys/stat.h>\n'+timing+(HERE/"snapshot.h").read_text()+serve)
    k=candidate/"linux-6.18/drivers"
    kernel_probe(k/"soc/qcom/qcom-geni-se.c","1459cccdb7d3566624d136a041d970492c4dbdd29e2220686ce6450283606fdb",
                 "geni_se_probe","0x9c0000",[
                     ("\t\tret = devm_clk_bulk_get","\t\tse0_mark(word, 2, 0);\n"),
                     ("\treturn devm_of_platform_populate","\tse0_mark(word, 3, 0);\n")])
    driver=k/"i2c/busses/i2c-qcom-geni.c"
    # Preserve hardware-read ordering, including the short circuit on a non-I2C protocol.
    checked(driver,"53d611129f2dd898ac7d5ce79a7a507aba57081af718f4ddfb48e6fef4cfda39")
    original=driver.read_text()
    check='(proto != GENI_SE_I2C || (readl_relaxed(gi2c->se.base + GENI_IF_DISABLE_RO) & FIFO_IF_DISABLE))'
    if original.count(check)!=1:
        raise ValueError("unexpected Y2Q FIFO gate")
    target='\t\tret = -ENODEV;\n\t\tgoto err_resources;'
    source=sub(original,target,'\t\tse0_mark(word, proto != GENI_SE_I2C ? 8 : 9, proto);\n'+target)
    # The retained driver reads FIFO availability again before selecting its mode.
    # If those samples differ, stop before the legacy GPI setup changes registers.
    target="\tif (fifo_disable) {\n\t\t/* FIFO is disabled"
    source=sub(source,target,"\tif (word && fifo_disable) {\n"
               "\t\tse0_mark(word, 13, proto);\n\t\tret = -ENODEV;\n"
               "\t\tgoto err_resources;\n\t}\n"+target)
    driver.write_text(source)
    phases=[
        ("\tgi2c->se.base = devm_platform_ioremap_resource",2),
        ("\tgi2c->se.clk = devm_clk_get",3),
        ("\tgi2c->irq = platform_get_irq",4),
        ("\tret = geni_icc_get",5),
        ("\tret = clk_prepare_enable(gi2c->core_clk);",6),
        ("\tproto = geni_se_read_proto",7),
        ("\tif (proto == GENI_SE_INVALID_PROTO)",10),
        ("\tclk_disable_unprepare(gi2c->core_clk);\n\tret = geni_se_resources_off",11),
        ("\tret = i2c_add_adapter",12)]
    kernel_probe(driver,hashlib.sha256(source.encode()).hexdigest(),"geni_i2c_probe","0x980000",[
        (t,f"\tse0_mark(word, {n}, "+("proto" if n>=10 else "0")+");\n") for t,n in phases])

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    target=parser.parse_args().output.resolve()
    build=local_adapter(PARENT,PARENT_SHA,[
        ("    elf=c/'ramfs/init'","    instrument(c)\n    elf=c/'ramfs/init'"),
        ("'-Os'","'-Os','-ffunction-sections','-fdata-sections','-Wl,--gc-sections'"),
        ('"-e","POWER_RESET_QCOM_PON"','"-d","POWER_RESET_QCOM_PON"'),
        ("profile='usb-commanded-download-h0'","profile='se0-observation-h0'")],{"instrument":instrument})
    if target.parent!=build.root/"workspace/private/analysis" or target.exists():
        parser.error("choose a fresh private experiment")
    build.d,build.c=target,target/"candidate"
    build.build()

if __name__=="__main__":
    main()
