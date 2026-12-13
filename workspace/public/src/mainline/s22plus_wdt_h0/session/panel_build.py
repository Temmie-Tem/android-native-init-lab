"""H0 only. Derive three immutable display consumers from the retained r4 source."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[4] / 'private/outputs'
RAD = HERE.parents[1] / 's22plus_root_handoff_h0/resident'
NAMES = ('hold', 'icc', 'mmcx')
STEM = 'g0q_dsi0_panel_off'
SOURCE = {
    STEM+'.c': '3a63dc151425eae0d3c7fbb6013de16ff72132296c695cd1499c99bf0b87c325',
    STEM+'.h': '9e371c043bd9b86ef9e521b4bd58a8416dc32af015b161d8f0dc653b187df9ab',
    STEM+'.dts': 'a9f9007e171d5ced0df4fbebd118aadf65b1c98c24fc2f1642640ab4dea4b635',
    'g0q_oled_handoff.h': '7749f2f7a0cdc2e3e14b8894b06b1388f9f12bea9b5654c71343fb5a48a40c8b',
}


def replace(s, before, after):
    if s.count(before) != 1:
        raise ValueError(before)
    return s.replace(before, after)


def source(level):
    s = (RAD/(STEM+'.c')).read_text()
    s = replace(s, 'static int result_get(', '#include <linux/pm_domain.h>\n#define PANEL_LEVEL ' +
                str(level)+'\n'+(HERE/'panel_votes.inc').read_text()+'\nstatic int result_get(')
    s = replace(s, 'return g0q_off_format(&ctx, buf);', 'return panel_format(buf, g0q_off_format(&ctx, buf));')
    s = replace(s, 'if (!err && ctx.stage > G0Q_ST_OVERLAY)\n\t\treturn 0; /* bound for the boot lifetime; overlay and lease stay */',
                'if (!err && ctx.stage > G0Q_ST_OVERLAY) {\n\t\tpanel_release();\n\t\treturn 0;\n\t}')
    s = replace(s, 'The power and interconnect references are kept for the\n * boot lifetime',
                'Reference handling follows probe in panel_release()')
    return replace(s, 'the MMCX/ICC lease lives with this device.', 'defer any vote changes until after probe.')


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def build(dest):
    if not __debug__ or any(sha(RAD/n) != h for n, h in SOURCE.items()):
        raise ValueError('retained panel source changed')
    kernel = OUT/'s22plus-performance-h0-20261214/kernel'
    assert sha(kernel/'arch/arm64/boot/Image') == '3f23ce796895f70ab92cd9b8df52291c3125790ee45956c99be14cfbc819458c'
    pins = {}
    for level, name in enumerate(NAMES):
        m = dest/name
        m.mkdir(parents=True)
        for n in SOURCE:
            if not n.endswith('.c'):
                (m/n).write_bytes((RAD/n).read_bytes())
        (m/(STEM+'.c')).write_text(source(level))
        subprocess.run(['dtc','-@','-I','dts','-O','dtb','-o',m/'off.dtbo',m/(STEM+'.dts')],check=True)
        assert sha(m/'off.dtbo') == 'aa746928ed9dc0398c5ea86d5aa2783abd163486c95defaa932aa6b5ace326a1'
        (m/(STEM+'_overlay.h')).write_text('static const u8 off_dtbo[] __aligned(8) = {' +
                                         ','.join(map(str,(m/'off.dtbo').read_bytes()))+'};\n')
        (m/'Makefile').write_text('obj-m += '+STEM+'.o\n')
        subprocess.run(['make','-s','-C',kernel,'ARCH=arm64','CROSS_COMPILE=aarch64-linux-gnu-',
                        'LOCALVERSION=','W=1','M='+str(m),'modules'],check=True)
        ko = m/(STEM+'.ko')
        assert 'ARM aarch64' in subprocess.check_output(['file',ko],text=True)
        assert subprocess.check_output(['modinfo','-F','vermagic',ko],text=True).startswith('7.2.11-g0q-ram-h0 ')
        pins[name] = sha(ko)
    assert len(set(pins.values())) == 3
    (dest/'pins.json').write_text(json.dumps(pins,indent=2)+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('destination',type=Path)
    build(parser.parse_args().destination.resolve())
