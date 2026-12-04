"""M3-specific sealed ARM64 components. The base builder owns common SMP inputs."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
M2=HERE.parent/'s22plus_service_reconnect_h0'
sys.path.insert(0,str(M2))
import m2_build as base

SOURCES=tuple(HERE/name for name in ('m3_build.py','m3_owner.h','m3_result.h','m3_proto.h','load_worker.c'))
def observer(smp):
    source=base.render_m2(smp)
    return base.replace(base.replace(source,'#include "m2_result.h"','#include "m2_result.h"\n#include "m3_result.h"'),
                        'error=installed_m2_result(client,post_witness);','error=installed_m3_result(client,post_witness);')

def payload(directory, *, peer, model, station_modules=None, case=None):
    files,modes,_=base.m2_payload(directory,peer=peer,model=model,station_modules=station_modules)
    source=(M2/'service_supervisor.c').read_text()
    start=source.index('static int owner_main(')
    prep=source.index('    if (drop_caps(KEEP_OWNER, KEEP_OWNER | C(CAP_SETPCAP))',start)
    end=source.index('/* ===',prep)
    # Preserve M2 outer confinement and the entire private proc admission sequence.
    source=source[:start]+'#include "m3_owner.h"\n'+source[start:prep]+'    return m3_owner(obs,admit);\n}\n\n'+source[end:]
    supervisor=directory/'service-supervisor.c';supervisor.write_text(source)
    exe=directory/'service-supervisor'
    import subprocess
    cmd=['aarch64-linux-gnu-gcc','-std=gnu11','-O2','-static','-s','-Wall','-Wextra','-Werror',
         '-Wno-unused-function','-I',str(directory),'-I',str(M2),'-I',str(HERE)]
    if model:cmd.append('-DM2_WIRED_FIXTURE')
    subprocess.run(cmd+[str(supervisor),'-o',str(exe)],check=True)
    info=subprocess.check_output(['file',exe],text=True).strip()
    base.require('ARM aarch64' in info and 'statically linked' in info,'different supervisor format')
    worker=directory/'m3-worker'
    base.compile_static(HERE/'load_worker.c',worker,())
    files['network/service-supervisor']=exe.read_bytes()
    files['network/m3-worker']=worker.read_bytes();modes['network/m3-worker']=0o555
    if model:
        base.require(case in (None,'normal','hot','missing','admission','stale','peer-failure'), 'different M3 VM case')
        files['network/m3-case']=(case or 'normal').encode();modes['network/m3-case']=0o444
    return files,modes,info
