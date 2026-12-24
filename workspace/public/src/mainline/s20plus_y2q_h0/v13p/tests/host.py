"""No connections. Reconstruct the root and use simulated SSH and recorded inputs."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import os, py_compile, runpy, shutil, subprocess as sp, sys, time
from tempfile import TemporaryDirectory
from unittest.mock import patch

assert __debug__
source=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(source))
v=runpy.run_path(str(source/'build.py'))
build=v['B']
base,p,c=v['base'],v['p'],v['c']
donor,operators,root=map(Path,sys.argv[2:])
os.nice(10)
with TemporaryDirectory(dir=p/'tmp') as tmp:
    out=Path(tmp)
    for name in list(source.rglob('*.py'))+[p/'s20']:
        py_compile.compile(str(name),cfile=str(out/'check.pyc'),doraise=True)
    sp.check_call(['dash','-n',source/'power-read'])
    sp.check_call(['bash','-n',source/'check.sh'])
    work=out/'candidate'
    (work/'ramfs').mkdir(parents=True)
    for name in ('link.h','build-id.h','board.dtb'):
        shutil.copyfile(c/name,work/name)
    keys=p/'keys'
    for name in ('client','host.openssh','ct-host','ct-operator'):
        assert (keys/name).read_bytes()!=(donor/'keys'/name).read_bytes()
    def pinned(name):
        assert name in ('ct-operator','ct-host')
        return keys/name
    write=Path.write_bytes
    def check_write(path,data):
        if path==keys/'ct-known':
            assert path.read_bytes()==data
            return len(data)
        assert path.is_relative_to(out)
        return write(path,data)
    make=v['package']
    with patch.object(build,'p',out), patch.object(build,'c',work),patch.object(build.r,'c',work), \
         patch.object(build,'key',pinned),patch.object(Path,'write_bytes',check_write), \
         patch.dict(make.__globals__,p=out,c=work):
        make(donor,operators,True)
    for name in ('board.dtb','ramfs/init'):
        assert (work/name).read_bytes()==(c/name).read_bytes()
    def extract(path):
        return sp.check_output(['zstd','-dc',path/'initrd.gz'])
    assert extract(work)==extract(c)
    assert (out/'s20').read_bytes()==(p/'s20').read_bytes()
    print('Exact uncompressed root, DT, init, operator binding and reader')

def exercise(args,admission=True):
    reader=p/'s20'
    clock=[0]
    commands=[]
    def remote(argv,**kw):
        assert argv[0]=='ssh' and '-oStrictHostKeyChecking=yes' in argv
        assert '-oBatchMode=yes' in argv and kw['stdin']==sp.DEVNULL and not any('sudo' in w for w in argv)
        cmd=argv[-1]
        commands.append(cmd)
        if cmd=='cat /proc/sys/kernel/random/boot_id':
            return b'a'*36
        if 'panel status;' in cmd:
            return b'1775 0\nconfirmed=1 admitted=%d end_s=1800 '%int(admission)
        if 'heartbeat' in cmd:
            assert 'a'*36 in cmd and cmd.endswith('{ heartbeat && power-read; }')
            if clock[0]==10:
                raise OSError()
            return b'V13P row=0\n'
        return 0
    output=StringIO()
    with patch.object(sys,'argv',[str(reader)]+args),patch.object(sp,'call',remote), \
         patch.object(sp,'check_output',remote),patch.object(time,'monotonic',lambda:clock[0]), \
         patch.object(time,'sleep',lambda n:clock.__setitem__(0,clock[0]+n)),redirect_stdout(output):
        try:
            runpy.run_path(str(reader))
        except SystemExit as e:
            assert (e.code in (None,0))==admission
        else:
            raise AssertionError('client did not exit')
    if args==['watch'] and admission:
        assert output.getvalue().count('V13P row=0')==1 and clock[0]==30
        assert 'check=pulse' in output.getvalue()
    return commands

assert exercise(['power'])==['power-read']
for verb in 'read status hold off confirm-dark still-lit admit'.split():
    assert exercise(['usb','panel',verb])==['panel '+verb]
assert len(exercise(['watch'],False))==2 and len(exercise(['watch']))==5
print('Mocked passive read, manual panel actions, admission, pulse loss and deduplication')
sp.check_call([sys.executable,'-B',source/'tests/noise.py',root/'ops/20261224'])
sp.check_call([sys.executable,'-B',base/'tests/stay.py',root/'raw-logs',p])

# Replay the patch against the same three unmodified base headers, and
# distinguish the parent-domain object from its VM counterpart.
with TemporaryDirectory(dir=p/'tmp') as tmp:
    patch_text=(source/'power.patch').read_text()
    for path in ('init/base.c','init/bandwidth.h','init/panel_clock.h'):
        chunk='--- a/'+path+'\n'
        assert patch_text.count(chunk)==1
        delta=chunk+patch_text.split(chunk,1)[1].split('--- a/',1)[0]
        tree=Path(tmp)/path
        tree.parent.mkdir(exist_ok=True)
        shutil.copyfile(base/path,tree)
        sp.run(['patch','-sp1','--fuzz=0','--batch'],input=delta.encode(),cwd=tmp,check=True)
        expected=tree.read_bytes()
        if path=='init/base.c':
            sp.run(['patch','-sp1','--fuzz=0','--batch'],input=(base/'patches/06-guest.patch').read_bytes(),cwd=tmp,check=True)
            assert tree.read_bytes()!=expected
        assert tree.read_bytes()==(p/'linux'/path).read_bytes()
    domain='drivers/cpuidle/cpuidle-psci-domain'
    trial=sp.check_output(['patch','-s','--fuzz=0','-o','-',p/'linux'/(domain+'.c'),
                           source/'parent.patch'])
    assert b'!of_node_name_eq(np, "power-domain-cpu1"))\n\t\tpd->flags |= GENPD_FLAG_ALWAYS_ON;' in trial
    for mode in ('board','model'):
        obj=(p/('obj-'+mode)/(domain+'.o')).read_bytes()
        assert (b'power-domain-cpu1\0' in obj)==(mode=='board')
    print('Parent pin in board object, study overlay and VM-only input separation')

with TemporaryDirectory(dir=p/'tmp') as tmp:
    proof=Path(tmp)/'proof'
    for cc in ['aarch64-linux-gnu-gcc','cc']:
        sp.check_call([cc,'-Wall','-Wextra','-Werror',source/'tests/proof.c','-o',proof,'-lm'])
        sp.check_call(['file',proof])
    sp.check_call([proof],timeout=5)
