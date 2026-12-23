"""Debian2, offline. Reuse Debian1's builders and retained, target-specific overlays."""
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess as sp
import sys

here = Path(__file__).resolve().parent
base = here.parent/'debian1'
long = here.parent/'long'
step, output, prior, donor, station, armed, private = sys.argv[1:]
d,b,j,e,a,m = [Path(x).resolve(strict=True) for x in (output,prior,donor,station,armed,private)]
assert __debug__ and d.parent == here.parents[4]/'private/analysis' and d != b
os.umask(0o077)
(d/'tmp').mkdir(exist_ok=True)
os.environ.update(TMPDIR=str(d/'tmp'), PYTHONDONTWRITEBYTECODE='1', KBUILD_BUILD_USER='lab',
                  KBUILD_BUILD_HOST='y2q', KBUILD_BUILD_VERSION='1',
                  KBUILD_BUILD_TIMESTAMP='2026-12-23 00:00:00 UTC')
c = d/'candidate'
run = lambda *args: sp.run(args, check=True)
sha = lambda f: hashlib.sha256(f.read_bytes()).hexdigest()
assert sha(b/'packaged/AP.tar.md5') == 'b4903344c377686d9138067d4715c28cac69473e52ce7960fcccc79af575a4b6'


def replace(s, x, y):
    if s.count(x) != 1:
        raise ValueError(x)
    return s.replace(x, y)


def between(f, x, y):
    s = (long/f).read_text()
    return s[s.index(x):s.index(y, s.index(x))]


def ramfs():
    # Generate the private keys and link exactly once, before either kernel.
    code = (base/'ramdisk.py').read_text()
    code = replace(code, "    raw = archive(rows)", """
    file('usr/bin/panel',(delta/'panel').read_bytes(),0o755)
    file('usr/bin/heartbeat',(delta.parent/'long/heartbeat').read_bytes(),0o755)
    file('usr/bin/status',rows['usr/bin/status'][0]+b'cat /sys/kernel/y2q_panel\\n',0o755)
    raw = archive(rows)""")
    sys.argv = [str(base/'ramdisk.py'),str(d),str(e),str(a)]
    exec(compile(code,sys.argv[0],'exec'),dict(__file__=sys.argv[0],__name__='__main__',delta=here))
    for path in ['keys/host.openssh','keys/client','link.env','candidate/build-id.h']:
        assert (d/path).read_bytes() != (b/path).read_bytes()


def integrate(src, old):
    dest = src/'init'
    for f in here.glob('*.h'):
        shutil.copyfile(f, dest/f.name)
    # Compile just the ADC5 sampler from long. No charger policy or switch-on code.
    adc = '''#include <linux/spmi.h>
#include <soc/qcom/qcom-spmi-pmic.h>
#if MODEL
#include "adc_model.h"
#else
static struct spmi_device *adc;
'''
    tree = c/'board.dtb'
    pm = '/soc@0/spmi@c440000/pmic@0'
    assert sp.check_output(['fdtget','-ts',tree,pm,'compatible']).split()[0] == b'qcom,pm8150'
    assert pm.endswith('@0') and not any(x.endswith('@4') for x in sp.check_output(
        ['fdtget','-l',tree,pm.rsplit('/',1)[0]],text=True).split())
    adc += f'#define PM_PATH "{pm}"\n'
    adc += between('bus.h','static bool acquire_adc','static void release_bus')+'#endif\n'
    adc += between('writes.h','static bool start_conversion','/* Caller holds')
    adc += between('charge.h','/* Exact Samsung ADC','struct power_state')
    (dest/'adc.h').write_text(adc)
    s = (old/'off.h').read_text()
    s = replace(s,'u16 status, soc, cell, amps, temp;', 'u16 status, soc, cell, amps, temp, iin;\n\tbool input_ok, safe;')
    s = replace(s,'gauge_word(8, &row.temp);','''gauge_word(8, &row.temp);
			row.input_ok = row.gauge_ok && gauge_word(0xd0, &row.iin) && !(row.iin & BIT(15));
			row.safe = row.gauge_ok && acceptable(&s) && expected >= 0 &&
				   s.mode == expected && !(s.mode & 1) && !(row.status & 10) &&
				   row.soc && row.soc <= 25600 && row.cell >= 39680 && row.cell < 55680;''')
    s = replace(s,'n += sysfs_emit_at(buf, n, "\\ncooling_level', '''if (r.input_ok)
		n += sysfs_emit_at(buf, n, " input_uA=%u", r.iin * 125);
	else
		n += sysfs_emit_at(buf, n, " input_uA=unknown");
	n += sysfs_emit_at(buf, n, "\\ncooling_level''')
    s = replace(s,'static struct observation cache;', 'static struct observation cache;\nstatic unsigned long gauge_valid;')
    s = replace(s,'cache = row;', 'cache = row;\n\tsmp_store_release(&gauge_valid, row.safe ? started : 0);')
    s = replace(s,'struct observation row = { .seq = seq };', 'unsigned long started = jiffies;\n\tstruct observation row = { .seq = seq };')
    (dest/'off.h').write_text(s)
    (dest/'model.h').write_text(replace((old/'model.h').read_text(),'case 0x3600:',
        'case 0x36d0: v = 4560; break;\n\tcase 0x3600:'))
    model = dest/'model.h'
    model.write_text(replace(model.read_text(),'case 0x3600: v = fault("lab,p-absent") ? 8 : 0;',
        'case 0x3600: v = fault("lab,p-absent") || (fault("lab,panel-gauge") && ktime_get_seconds() >= 575) ? 8 : 0;'))
    g = (old/'guardian.h').read_text()
    assert g == (base/'guardian.h').read_text()
    g = replace(g,'static int guardian(', '#include "panel.h"\n#include "extend.h"\n\nstatic int guardian(')
    g = replace(g,"if (cause != 'T' || sec >= due)", """if (cause == 'T' && due == 552 && sec >= due && atomic_read(&slot) == 34 &&
		    sec < 3552 && panel_extended()) {
			due = 3552;
			pr_info("Y2Q extended to 3552\\n");
		}
		if (cause != 'T' || sec >= due || (due == 3552 && !panel_extended()))""")
    g = replace(g, 'this clock. Slot messages can never postpone the fixed upper bound.',
                'this clock. Only confirmed darkness and a valid pulse allow an hour.')
    (dest/'guardian.h').write_text(g)
    (dest/'base.c').write_text(replace((old/'base.c').read_text(),'setup_power();',
                                       'setup_power();\n\tpanel_setup();'))
    # Preserve only already-on display paths through unused-clock cleanup.
    patch = (here.parent/'usb-mux/screen.patch').read_text()
    patch = patch[patch.index('--- a/linux-6.18/'):]
    q = src/'drivers/clk/qcom'
    if 'KEEP_IF_ON' not in (q/'gdsc.h').read_text():
        sp.run(['patch','--batch','--fuzz=0','-p2','--no-backup-if-mismatch'],input=patch,text=True,cwd=src,check=True)
    assert (q/'gcc-sm8250.c').read_text().count('VOTABLE | KEEP_IF_ON') == 4


def kernel(mode):
    src, obj = d/('linux-'+mode), d/('obj-'+mode)
    old = b/'retained'/mode
    if not src.exists():
        obj.mkdir()
        run('cp','-a',j/('model-src' if mode=='model' else 'candidate/linux-7.2.11'),src)
        run('cp','-a',str(old)+'/.',str(src)+'/')
        shutil.copyfile(b/obj.name/'.config',obj/'.config')
    for f in ['peers.h','y2q-trial-data.h']:
        shutil.copyfile(c/f,src/'init'/f)
    integrate(src,old/'init')
    run('make','-s','-j6','-C',src,'O='+str(obj),'ARCH=arm64','CROSS_COMPILE=aarch64-linux-gnu-','Image')
    assert sha(obj/'.config') == sha(b/obj.name/'.config')
    run('file',obj/'arch/arm64/boot/Image',obj/'init/base.o',obj/'drivers/clk/qcom/gcc-sm8250.o')


if step == 'root':
    ramfs()
elif step in ('board','model'):
    kernel(step)
elif step == 'package':
    for f in ['guardian.h','adc.h','extend.h','panel.h','off.h']:
        assert sha(d/'linux-board/init'/f) == sha(d/'linux-model/init'/f)
    run(sys.executable,'-B',base/'package.py',d,e,a,m)
    run(sys.executable,'-B',base/'pc.py',d)
    pair, old = [json.loads((x/'packaged/pair.json').read_text()) for x in (d,b)]
    assert pair['nonce'] != old['nonce']
    for part in ['ap','only_member','decoded_boot']:
        for key in ['size','sha256']:
            assert pair['archives']['rollback'][part][key] == old['archives']['rollback'][part][key]
elif step == 'loaders':
    run(sys.executable,'-B',base/'loaders.py',d,e,a,m)
else:
    raise SystemExit('root | model | board | package | loaders')
