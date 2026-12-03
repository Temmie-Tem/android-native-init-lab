"""S20+ OPP-enabled G4 trial, retaining the qualified board and FIFO gates."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from build_consolidated import local_adapter, sub

power = local_adapter(HERE.parent/"se0-power/build.py", "661510954d9ca52df983c4a498845693b17672fdc67edc3f112a4493896a0de0", [], {})

def instrument(candidate):
    power.instrument(candidate)
    # PM_OPP is hidden in Kconfig. Select it from the already built-in RPMhPD.
    path = candidate/"linux-6.18/drivers/pmdomain/qcom/Kconfig"
    source = path.read_text()
    pos = source.index("\n\thelp", source.index("config QCOM_RPMHPD\n"))
    path.write_text(source[:pos]+"\n\tselect PM_OPP"+source[pos:])
    path = candidate/"return-acm.h"
    code = sub(path.read_text(),"path, rsc, added, pd;","path, rsc, added, pd, adapter;")
    line = '    s->pd = kernel_word("/sys/module/i2c_qcom_geni/parameters/se0_pd");'
    code = sub(code,line,line+'\n    s->adapter = kernel_word("/sys/module/i2c_qcom_geni/parameters/se0_state");')
    code = sub(code,"static void observe_tick(void)",(HERE/"control.h").read_text()+"\nstatic void observe_tick(void)")
    row = "%u,%08x,%08x,%08x,%08x,%08x,%08x"
    code = sub(code, "G3 "+row+" "+row, "G4 "+row+",%08x "+row+",%08x %04x")
    code = sub(code,"early.added,early.pd,", "early.added,early.pd,early.adapter,")
    code = sub(code,"late.added,late.pd);", "late.added,late.pd,late.adapter,control);")
    code = sub(code,"            int n=snprintf(reply", "            unsigned control = control_after_registration(&late);\n            check_sample_time();\n            int n=snprintf(reply")
    path.write_text(code)

if __name__ == "__main__":
    runner = local_adapter(HERE.parent/"se0-bind/build.py",
        "a492a2b200370023a0ae75051ff353b5a764c89dd83a63f0fcd5e1a2364fbf51",
        [('"instrument":instrument','"instrument":opp_instrument'),("se0-binding-h0","se0-opp-h0")],
        {"opp_instrument": instrument})
    runner.main()
