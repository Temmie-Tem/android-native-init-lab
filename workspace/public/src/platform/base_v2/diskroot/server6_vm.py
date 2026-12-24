"""Reproduce the combined storage, operator, package and LAN suite offline."""
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile

from service_vm import SLOTS, require
from slot_packages import STORE
from server_profiles import SERVERS

OUT=STORE.parent/'server6'


def vm_lock():
    # The RAM and UFS builders each import their own build.py.
    cmd='import seal_short,os;seal_short.vm_lock();print(os.environ["VM7_LOCK"])'
    os.environ['VM7_LOCK']=sp.check_output([sys.executable,'-B','-c',cmd],cwd=SLOTS.parent,text=True).strip()


def discard(folder,*names):
    import slot_vm
    require(folder.is_dir() and folder.resolve()==folder and
            folder.parent in (slot_vm.ROOT,STORE,OUT) and
            folder.name.startswith(('s3-vm-','vm-','suite-')),'generated fixture only')
    for name in names:
        p=folder/name
        if p.exists():
            require(p.is_file() and not p.is_symlink() and p.stat().st_nlink==1,'single use media')
            p.unlink()


def main():
    import slot_suite as suite
    import slot_vm
    os.umask(0o077)
    if os.nice(0)<18:os.nice(18-os.nice(0))
    vm_lock()
    sys.path.insert(0,str(SLOTS))
    import media
    OUT.mkdir(exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix='suite-',dir=OUT))
    print(work,flush=True)
    suite.SERVER6=work
    media.LAB=suite.LAB=slot_vm.LAB=work/'media'
    sp.run(['ssh-keygen','-q','-N','','-t','ed25519','-C','','-f',work/'test'],check=True)
    discard(work,'test')
    pending=set()
    def test(kind,parent=None):
        spec=SERVERS['server6' if kind in ('remove-test','again','reject','disabled','stop') else 'server6-short']
        path=suite.run(kind,spec.slot,parent or suite.BASE)
        pending.add(path)
        return path
    def done(path):
        discard(path,'job.gz','scratch.raw','write','client','wrong','failed.deb')
        pending.remove(path)
    try:
        media.prepare()
        suite.BASE=slot_vm.trial('s3','install')
        # Import after binding the disposable base for offline fsck.
        import slot_recover
        for negative in ('missing','dirty','mismatch'):done(test(negative))
        first=test('home-test')
        done(test('bad-keys',first))
        revoked=test('cut-remove',first)
        after=slot_recover.recover(revoked)
        pending.add(after)
        done(after)
        done(revoked)
        second=test('remove-test',first)
        done(first)
        done(test('verify-test',second))
        done(second)
        for kind in ('idle','one'):done(test(kind))
        cut=test('cut')
        resumed=slot_recover.recover(cut)
        pending.add(resumed)
        done(resumed)
        done(cut)
        batch=test('batch')
        done(test('again',batch))
        done(batch)
        for kind in ('rollback','failure','firmware','upgrade'):done(test(kind))
        rejected=test('reject')
        done(test('resume',rejected))
        done(rejected)
        live=test('lan')
        restored=test('restore',live)
        done(test('disabled',restored))
        done(restored)
        done(test('stop',live))
        done(live)
        done(test('nginx'))
        # Clone limits. A checkpoint that the next clone could not copy is
        # refused at close; an already stuck selector still opens read-only.
        refused=test('refuse-links')
        done(test('after-refuse',refused))
        done(refused)
        seed=test('stuck-seed')
        first=test('stuck-boot',seed)
        done(test('stuck-boot',first))
        done(first)
        done(test('stuck-fixed',seed))
        done(seed)
        print('server6 original storage cases complete',flush=True)
        # Run the additional deadline-sensitive heat tests after all regressions.
        # An overrun still fails the suite.
        for kind in ('heat','heat-seal'):done(test(kind))
        discard(suite.BASE,'job.gz','job.raw','job.other','write')
        print('server6 storage suite PASS',flush=True)
    finally:
        for path in list(pending):done(path)
        discard(work,'test.pub','media/install.gz','media/restore','media/clean.raw','media/clean.ext4')


if __name__=='__main__':main()
