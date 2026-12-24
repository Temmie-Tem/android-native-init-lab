"""H0 only. Real-time short suite and both accelerated signed finishes."""
from compression import zstd
import gzip
from pathlib import Path
import shutil
import sys

import server573k as k
from server573k_render import render,compile_init
from server573 import s,resolve,check,HERE
import server573_model
import server573_edge as edge


def short():
    ref=resolve('s22-73')
    w=k.ROOT
    src=ref/'capped/vm-short'
    check('model',s.sha(src/s.INITRD),'419ff055852f56b3dee528086d2cecc564e7c4f84953cbdf56849e62c2e31434')
    # Copy out of the sealed store. The model renderer needs writable sources.
    local=w/'model-input'
    target=local/'capped/vm-short'
    shutil.copytree(src,target)
    shutil.copytree(ref/'vm-modules',local/'vm-modules')
    target.chmod(0o700)
    for f in target.iterdir():
        if f.is_file():
            f.chmod(0o600)
    server573_model.prepare(local,w,'short')
    out=w/'vm-short'
    p=target/'init.c'
    stop=' || !strcmp(vm_mode,"stop")'
    p.write_text(s.base.only(p.read_text(),stop,''))
    render(out,target,vm=True)
    # The model alone shortens service after selecting the short profile.
    p=out/'init.c'
    p.write_text(s.base.only(p.read_text(),'!begin_watchdog()','!begin_watchdog()'+stop))
    p.write_text(s.base.only(p.read_text(),'    acm_note("guardian",1);',
        '    if (service_seconds==1800) service_seconds=300;\n    acm_note("guardian",1);'))
    p=out/'ram_guard.h'
    p.write_text(s.base.only(p.read_text(),'(service_seconds+220ULL)','2020ULL'))
    p=out/'server573k.inc'
    p.write_text(s.base.only(p.read_text(),'(service_seconds+(extra))','(1800ULL+(extra))'))
    compile_init(out,True)
    archive=out/s.INITRD
    ram=s.sk.unpack(gzip.compress(zstd.decompress(archive.read_bytes()),mtime=0))
    ram[k.PROFILE]=(b'1800\n',0o100400,0,0,0)
    for member,path in [('init',out/'init'),('debian/server5_history.py',s.HERE/'server5_history.py')]:
        ram[member]=(path.read_bytes(),*ram[member][1:])
    data=gzip.decompress(s.sk.archive(ram))
    archive.write_bytes(zstd.compress(data,level=5))
    check('model_archive',s.base.unpack_initrd(archive)==data)
    (out/'public.sha256').write_text(s.sha(archive))


def edges():
    # Reuse the existing mock clock, intercepted datagram and PSCI tests.
    # Use the rendered coordinator and the real profile read, with no synthetic
    # change to either service duration, feed cadence or fallback deadline.
    w=k.ROOT
    edge.W=w
    edge.FINAL=w/'capped/board-final'
    src=w/'edge-src'
    src.mkdir()
    for p in (w/'vm-short').iterdir():
        if p.suffix in ('.inc','.c','.h'):
            (src/p.name).write_bytes((edge.FINAL/p.name if p.name=='server573k.inc' else p).read_bytes())
    p=src/'init.c'
    # Discard the short-only main and its accelerations at the same cut as server573_edge.
    check('vm_anchor',p.read_text().count('static int observe(void)'),1)
    body=(HERE/'server573_edge.c').read_text()
    for old,new in [('_Static_assert(SOAK_DURATION==21600,"six hours only");',''),
                    ('SOAK_DURATION','service_seconds'),('21608500','(service_seconds*1000+8500)'),
                    ('kicks==4322 && pulled==721','kicks==service_seconds/5+2 && pulled==service_seconds/30+1'),
                    ('    vm_mode="normal";','    assert(k_profile("/identity/service"));\n    vm_mode="normal";')]:
        check('edge_anchor',old in body)
        body=body.replace(old,new)
    edge.EDGE=w/'edge'
    edge.build(source=src,program=body)
    guest=s.sk.unpack((edge.EDGE/'init.cpio.gz').read_bytes())
    guest['identity']=(b'',0o40700,0,0,0)
    for name,(_,seconds) in k.STUDY.items():
        dest=w.with_name(name)/'edge'
        dest.mkdir(exist_ok=True)
        for f in ('key','challenge'):
            if dest!=edge.EDGE:
                (dest/f).write_bytes((edge.EDGE/f).read_bytes())
        guest[k.PROFILE]=(f'{seconds}\n'.encode(),0o100400,0,0,0)
        (dest/'init.cpio.gz').write_bytes(s.sk.archive(guest))


def run(name,out):
    seconds=k.STUDY[name][1]
    edge.W=k.ROOT.with_name(name)
    edge.EDGE=edge.W/'edge'
    edge.run(edge.W/out,seconds)


if __name__=='__main__':
    if sys.argv[1]=='run':
        run(sys.argv[2],sys.argv[3])
    else:
        {'short':short,'edges':edges}[sys.argv[1]]()
