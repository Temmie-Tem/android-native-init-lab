"""Future builds only. Extract a single v13p actuator, never the phase interface."""
from pathlib import Path
import re
import subprocess as sp

here=Path(__file__).resolve().parent
trial=here.parent/'v13p'
wifi=('brcmfmac/core.c','brcmfmac/fwil.c')
files={
    'fabric':('init/bandwidth.h','qcom/icc-rpmh.c'),
    'display-xo':('init/panel_clock.h',),
    'wifi-fast':wifi,
    'wifi-off':wifi,
    'cpu1':('cpuidle/cpuidle-psci.c',),
}

def patchset(mode):
    sections=re.split('(?m)(?=^--- a/)',(trial/'power.patch').read_text())
    chunks=[s for s in sections if s and s.splitlines()[0].endswith(files[mode])]
    assert len(chunks)==len(files[mode])
    if mode=='cpu1':
        chunks.append((trial/'parent.patch').read_text())
    return ''.join(chunks).encode()

def header(mode):
    trial_src=(trial/'probe.h').read_text()
    if mode=='display-xo':
        prefix=trial_src[trial_src.index('static int measured_xo'):trial_src.index('static int power_action')]
        prefix='static bool xo_owned;\n'+prefix
    else:
        prefix=''
    return ('#define SIX_'+mode.replace('-','_').upper()+' 1\n'+prefix+(here/'one.h').read_text()).encode()

def apply(src,mode,reverse=False):
    if mode=='off':
        return
    sp.run(['patch','-s','--batch','--fuzz=0','-p1']+(['-R'] if reverse else []),
           input=patchset(mode),cwd=src,check=True)
    path=src/'init/base.c'
    include=b'\n#include "six-power.h"\n'
    tmp=src/'init/six-power.h'
    code=path.read_bytes()
    if reverse:
        assert code.endswith(include) and tmp.read_bytes()==header(mode)
        path.write_bytes(code[:-len(include)])
        tmp.unlink()
    else:
        assert include not in code and not tmp.exists()
        path.write_bytes(code+include)
        tmp.write_bytes(header(mode))
