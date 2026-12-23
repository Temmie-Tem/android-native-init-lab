"""Offline Debian4 guest and handoff tests. Debian3's harness with the changed expectations."""
from pathlib import Path
import re
import sys

here = Path(__file__).resolve().parent
prior = here.parent/'debian3'
sys.path.insert(0,str(prior))
case = sys.argv[5]
text = (prior/'test.py').read_text()


def swap(a,b):
    global text
    assert text.count(a)==1,a
    text = text.replace(a,b)


# Thermistor cases: expected final step, and whether this boot may be admitted.
ADC = {'adc-old':'stale','adc-stuck':'entry-busy','adc-open':'out-of-table','adc-cold':'cold',
       'adc-sid':'sid4-id','adc-fault':'fault','adc-slow':'ok','adc-quiet':'ok','adc-glitch':'ok','adc-lost':'bus',
       'adc-warm':'hot','adc-hot':'hot','sense':'ok'}
REFUSED = {k for k,v in ADC.items() if v not in ('ok','bus','hot')}
swap("==b'rdinit=/init cpuidle.off=1 clk_ignore_unused'","==b'rdinit=/init cpuidle.off=1'")
swap("fixture = once(fixture,'cpuidle.off=1 rdinit=/init','cpuidle.off=1 clk_ignore_unused rdinit=/init')\n",'')
swap("assert b'clk: Not disabling unused clocks' in trace","assert b'clk: Disabling unused clocks' in trace and b'Not disabling' not in trace")
swap("'adc-old','blind','noadmit'}","'blind','noadmit'} | set(ADC)")
swap("refuse heartbeat\necho ORDER_OK","""refuse heartbeat
klog 3
klog 2000 | grep -q 'Y2Q guardian armed'
refuse klog 2001
refuse klog 0
refuse klog x
if dmesg -C 2>/dev/null; then echo H0_ERROR-clear; exit 1; fi
if head -c 1 /dev/kmsg 2>/dev/null; then echo H0_ERROR-kmsg; exit 1; fi
echo ORDER_OK""")
swap("            if case=='adc-old':","            if case in REFUSED:")
swap("        script += 'panel read\\npanel off\\nrefuse panel off\\nrefuse panel read\\nrefuse panel admit\\nrefuse heartbeat\\n'\n",
     """        if case=='sense':
            script += 'panel sense\\nsleep 2\\nrefuse panel sense\\nrefuse panel admit\\nrefuse heartbeat\\npanel status\\n'
        script += 'panel read\\npanel off\\nrefuse panel off\\nrefuse panel read\\nrefuse panel admit\\nrefuse heartbeat\\n'
""")
swap("            script += 'panel confirm-dark\\nsleep 2\\nrefuse heartbeat\\n'\n",
     """            if case=='adc-warm':
                script += 'status\\necho PANEL_TEST_OK\\n'
            script += 'panel confirm-dark\\nsleep 2\\nrefuse heartbeat\\n'
            if case=='adc-warm':
                script += 'sleep 5\\necho H0_ERROR-hot-ignored\\n'
            if case=='adc-glitch':
                script += 'refuse panel admit\\nsleep 10\\n'
""")
swap("'gauge','blind','noadmit'):\n        script","'gauge','blind','noadmit','adc-lost') or case in REFUSED:\n        script")
exec(compile(text,str(prior/'test.py'),'exec'),
     dict(__file__=str(prior/'test.py'),__name__='__main__',ADC=ADC,REFUSED=REFUSED))
if case not in ADC:
    sys.exit(0)
log = (Path(sys.argv[1])/('vm-'+case)/'console.log').read_bytes()
want = ADC[case].encode()
assert b'Y2Q battery '+want+b' ' in log,(case,want)
states = re.findall(rb'^adc=(\S+) ',log,re.M)
if case not in ('adc-warm','adc-hot','adc-lost'):
    assert states[-1]==want,states
when,cause,due = re.findall(rb'\[\s*([\d.]+)\] Y2Q return cause=(.) due=(\d+)',log)[0]
when = float(when)
if case in REFUSED:
    assert b'Y2Q extended' not in log and cause==b'T' and due==b'552' and 552<=when<552.2
    assert b'admitted=1' not in log and b'extension=battery-temperature' in log and b'adc_valid=1' not in log
if case=='adc-warm':
    assert cause==b'B' and when<60
if case in ('adc-hot','adc-lost'):
    assert cause==(b'B' if case=='adc-hot' else b'T') and due==b'3552' and 575<=when<578.5
if case=='adc-stuck':
    assert b'Y2Q battery timeout ' in log
if case=='adc-glitch':
    assert b'Y2Q battery bus rc=-5' in log and b'confirmed=1 admitted=1 adc_valid=1' in log
print(case,want.decode(),when)
