"""Keep the v13 cgroup layout, creating its host leaf before any exec."""
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import shutil

old='''cd "$base"
mkdir host box second third
echo $$ >host/cgroup.procs
'''
new='''# systemd places the supervisor and even the first short-lived helper
# in the host leaf. Never enable controllers in a populated parent.
case "$base" in
    */ct1.service/host) cd "${base%/host}" ;;
    *) log "check=delegation value=$base limit=ct1.service/host"; exit 1 ;;
esac
mkdir box second third
'''
def edit(text,source,replacement):
    assert text.count(source)==1,source
    return text.replace(source,replacement)

def supervisor(text):
    return edit(text,old,new)

def unit(text):
    key='Delegate=cpu memory pids\n'
    return edit(text,key,key+'DelegateSubgroup=host\n')

@contextmanager
def templates(build):
    with TemporaryDirectory(dir=build.p/'tmp') as folder:
        stage=Path(folder)
        for name in ('guest','units','shared'):
            shutil.copytree(build.base/name,stage/name)
        shutil.copyfile(build.base/'client.py',stage/'client.py')
        for path,fn in [('guest/supervise',supervisor),('units/outer/ct1.service',unit)]:
            f=stage/path
            f.write_text(fn(f.read_text()))
        with patch.object(build,'base',stage):
            yield
