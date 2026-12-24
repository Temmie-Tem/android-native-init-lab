"""Both sides of every limit of the server6 slot clone, host only.

The checkpoint walk (SEAL), the preflight (PLAN) and the next boot's clone
are one function in digest.inc over the constants of clone_limits.h. A tree
the clone refuses must be refused by the checkpoint with the same check,
value and limit, and boot authentication (AUTH) must still accept it so that
an already closed selector stays readable. No device, network or key."""
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess as sp
import tempfile
import unittest

os.umask(0o022)
ROOT=Path(__file__).resolve().parents[1]
SLOTS=ROOT/'workspace/public/src/platform/base_v2/diskroot/slots'
INCLUDE=ROOT/'workspace/public/src/native-init'
SCRATCH=ROOT/'tmp'
KEY=re.compile(r'(\w+)=(\S*)')


def limits():
    text=(SLOTS/'clone_limits.h').read_text()
    out={}
    for name,value in re.findall(r'^#define SLOT_(\w+)\s+(\(?[0-9ULul<]+\)?)\s*(?:/\*.*)?$',text,re.M):
        out[name]=eval(re.sub(r'[ULul]+\b','',value))
    return out


L=limits()


def build(tmp):
    exe=Path(tmp)/'check_clone'
    sp.run(['cc','-Wall','-Wno-unused-function','-Werror','-O2','-I',SLOTS,'-I',INCLUDE,
            SLOTS/'check_clone.c','-o',exe],check=True)
    return exe


class Walk(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        SCRATCH.mkdir(exist_ok=True)
        cls.work=Path(tempfile.mkdtemp(prefix='clone-',dir=SCRATCH))
        cls.exe=build(cls.work)
        cls.count=0

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.work,ignore_errors=True)

    def tree(self):
        Walk.count+=1
        base=self.work/f't{Walk.count}'
        src,dst=base/'a',base/'b'
        src.mkdir(parents=True)
        dst.mkdir()
        # The slot parent must not be group or world writable.
        src.chmod(0o755)
        dst.chmod(0o755)
        self.addCleanup(shutil.rmtree,base,True)
        return src,dst

    def run_exe(self,verb,*paths,**env):
        got=sp.run([self.exe,verb,*map(str,paths)],capture_output=True,text=True,
                   env={**os.environ,**{k:str(v) for k,v in env.items()}})
        line=got.stdout.strip().splitlines()[-1]
        fields=dict(KEY.findall(line))
        fields['ok']=line.startswith('OK')
        self.assertEqual(got.returncode,0 if fields['ok'] else 1,got.stderr)
        return fields

    def accepted(self,src,dst,**env):
        """The checkpoint, the preflight and the clone all accept it."""
        for verb in ('seal','plan','auth'):
            r=self.run_exe(verb,src,**env)
            self.assertTrue(r['ok'],(verb,r))
        r=self.run_exe('clone',src,dst,**env)
        self.assertTrue(r['ok'],r)
        return r

    def refused(self,src,dst,check,measured=None,limit=None,file=None,**env):
        """The checkpoint, the preflight and the clone refuse identically."""
        seen=[]
        for verb in ('seal','plan'):
            r=self.run_exe(verb,src,**env)
            self.assertFalse(r['ok'],(verb,r))
            seen.append(r)
        seen.append(self.run_exe('clone',src,dst,**env))
        for r in seen:
            self.assertFalse(r['ok'],r)
            self.assertEqual((r['check'],r['measured'],r['limit'],r['file']),
                             (seen[0]['check'],seen[0]['measured'],seen[0]['limit'],seen[0]['file']))
        r=seen[0]
        self.assertEqual(r['check'],check)
        if measured is not None:self.assertEqual(int(r['measured']),measured)
        if limit is not None:self.assertEqual(int(r['limit']),limit)
        if file is not None:self.assertEqual(r['file'],file)
        self.assertFalse(any(dst.iterdir()),'a refused clone must leave nothing authoritative to read')
        return r

    def same_tree(self,src,dst):
        a=sorted((p.relative_to(src),p.is_symlink(),p.is_dir()) for p in src.rglob('*') if not p.is_socket())
        b=sorted((p.relative_to(dst),p.is_symlink(),p.is_dir()) for p in dst.rglob('*'))
        self.assertEqual(a,b)

    # ---- shared constants -------------------------------------------------
    def test_one_header_feeds_every_check(self):
        text=(SLOTS/'clone_limits.h').read_text()
        out=sp.check_output([self.exe,'limits'],text=True)
        got={k:int(v) for k,v in KEY.findall(out)}
        for key,name in [('depth','DEPTH'),('entries','ENTRIES'),('component','COMPONENT'),
                         ('link_text','LINK_TEXT'),('groups','GROUPS'),('links','LINKS'),
                         ('attributes','ATTRIBUTES'),('file_bytes','FILE_BYTES'),
                         ('tree_bytes','TREE_BYTES'),('min_blocks','MIN_BLOCKS'),
                         ('min_inodes','MIN_INODES'),('headroom','HEADROOM')]:
            self.assertEqual(got[key],L[name])
        # No numeric copy of a limit exists outside the header.
        for name in ('digest.inc','copy.inc','inspect.inc','service.inc','session.inc','operators.inc'):
            body=re.sub(r'/\*.*?\*/','',(SLOTS/name).read_text(),flags=re.S)
            for key in ('DEPTH','ENTRIES','COMPONENT','LINK_TEXT','GROUPS','LINKS','FILE_BYTES',
                        'TREE_BYTES','MIN_BLOCKS','MIN_INODES'):
                value=L[key]
                # usleep(100000) in the session loop is a pause, not a limit.
                if value>=1000 and not (name=='service.inc' and key=='MIN_INODES'):
                    self.assertIsNone(re.search(rf'(?<![\w.]){value}U?L?L?(?![\w.])',body),(name,key,value))
        digest=(SLOTS/'digest.inc').read_text()+(SLOTS/'copy.inc').read_text()
        for macro in ('SLOT_DEPTH','SLOT_ENTRIES','SLOT_COMPONENT','SLOT_LINK_TEXT','SLOT_GROUPS',
                      'SLOT_LINKS','SLOT_ATTRIBUTES','SLOT_FILE_BYTES','SLOT_TREE_BYTES',
                      'SLOT_MIN_BLOCKS','SLOT_MIN_INODES','SLOT_HEADROOM'):
            self.assertIn(macro,digest+text,macro)
        # The checkpoint uses the walk that the clone uses.
        service=(SLOTS/'service.inc').read_text()
        self.assertIn('walk_slot(slot,out->whole,-1,mode)',service)
        self.assertIn('checkpoint(slot,role,policy_id,&mark,SEAL)',service)
        self.assertIn('clone_slot(source,trial)',service)

    # ---- reproduced review finding ---------------------------------------
    def test_reproduced_1025_links_and_linked_symlink(self):
        for kind in ('regular','symlink'):
            with self.subTest(kind):
                src,dst=self.tree()
                for i in range(1025):
                    f=src/f'f{i}'
                    if kind=='regular':f.touch()
                    else:f.symlink_to('no-target')
                    os.link(f,src/f'g{i}',follow_symlinks=False)
                self.accepted(src,dst)
                self.same_tree(src,dst)
                for i in (0,1024):
                    self.assertEqual(os.lstat(dst/f'f{i}').st_ino,os.lstat(dst/f'g{i}').st_ino)
                    self.assertEqual(os.lstat(dst/f'f{i}').st_nlink,2)

    # ---- hard links -------------------------------------------------------
    def test_link_groups(self):
        limit=L['GROUPS']
        for extra,ok in ((0,True),(1,False)):
            with self.subTest(groups=limit+extra):
                src,dst=self.tree()
                for i in range(limit+extra):
                    f=src/f'{i}'
                    f.touch()
                    os.link(f,src/f'l{i}')
                if ok:
                    self.accepted(src,dst)
                    self.assertEqual(os.lstat(dst/'0').st_ino,os.lstat(dst/'l0').st_ino)
                else:
                    r=self.refused(src,dst,'clone_links',limit+1,limit)
                    self.assertTrue(r['file'].startswith(('l','0','1','2','3','4','5','6','7','8','9')))
                    # A selector written before this limit existed must still open.
                    self.assertTrue(self.run_exe('auth',src)['ok'])

    def test_link_count(self):
        src,dst=self.tree()
        f=src/'f'
        f.touch()
        for i in range(1,L['LINKS']):
            os.link(f,src/f'l{i}')
        self.assertEqual(os.stat(f).st_nlink,L['LINKS'])
        self.accepted(src,dst)
        self.assertEqual(os.stat(dst/'f').st_nlink,L['LINKS'])
        src,dst=self.tree()
        (src/'f').touch()
        self.refused(src,dst,'clone_nlink',L['LINKS']+1,L['LINKS'],'f',FAKE_NLINK=L['LINKS']+1)

    def test_link_leaving_the_slot(self):
        src,dst=self.tree()
        (src/'f').touch()
        os.link(src/'f',src.parent/'outside')
        self.refused(src,dst,'links_in_slot',1,2,'f')

    def test_links_across_directories_and_symlink_alias(self):
        src,dst=self.tree()
        (src/'d/e').mkdir(parents=True)
        (src/'z').mkdir()
        (src/'d/e/file').write_text('x')
        os.link(src/'d/e/file',src/'z/again')
        (src/'z/ln').symlink_to('d/e/file')
        os.link(src/'z/ln',src/'z/ln2',follow_symlinks=False)
        self.accepted(src,dst)
        self.assertEqual(os.stat(dst/'z/again').st_ino,os.stat(dst/'d/e/file').st_ino)
        self.assertEqual(os.lstat(dst/'z/ln2').st_ino,os.lstat(dst/'z/ln').st_ino)
        self.assertEqual(os.readlink(dst/'z/ln2'),'d/e/file')

    # ---- types --------------------------------------------------------------
    def test_fifo_is_refused_and_named(self):
        src,dst=self.tree()
        (src/'d').mkdir()
        os.mkfifo(src/'d/pipe')
        self.refused(src,dst,'walk_special',None,None,'d/pipe')

    def test_device_is_refused(self):
        src,dst=self.tree()
        (src/'dev').touch()
        self.refused(src,dst,'walk_special',None,None,'dev',FAKE_DEV=1)

    def test_sockets_are_skipped_with_a_note(self):
        src,dst=self.tree()
        (src/'run').mkdir()
        keep=[]
        for name in ('run/agent.sock','run/tmux.sock'):
            s=socket.socket(socket.AF_UNIX)
            s.bind(str(src/name))
            keep.append(s)
        (src/'plain').write_text('x')
        r=self.accepted(src,dst)
        self.assertEqual(self.run_exe('seal',src)['sockets'],'2')
        self.assertEqual(sorted(p.name for p in dst.rglob('*') if p.is_file()),['plain'])
        self.assertFalse((dst/'run/agent.sock').exists())
        for s in keep:s.close()

    def test_attributes(self):
        for kind in ('file','dir','symlink'):
            with self.subTest(kind):
                src,dst=self.tree()
                (src/'f').write_text('x')
                (src/'d').mkdir()
                target=src/{'file':'f','dir':'d','symlink':'ln'}[kind]
                if kind=='symlink':
                    (src/'ln').symlink_to('f')
                    # A user xattr cannot be set on a symlink. A refusal there is
                    # exercised through the file cases and the shared helper.
                    continue
                try:os.setxattr(target,'user.note',b'1')
                except OSError as e:self.skipTest(f'no user xattr here: {e}')
                self.refused(src,dst,'walk_xattrs',len(b'user.note\0'),L['ATTRIBUTES'],target.name)
                os.removexattr(target,'user.note')
                self.accepted(src,dst)

    def test_acl_is_an_attribute(self):
        if not shutil.which('setfacl'):self.skipTest('no setfacl')
        src,dst=self.tree()
        (src/'f').write_text('x')
        sp.run(['setfacl','-m','u:nobody:r','--',src/'f'],check=True)
        self.refused(src,dst,'walk_xattrs',None,L['ATTRIBUTES'],'f')

    # ---- names and shape ----------------------------------------------------
    def test_component_length(self):
        src,dst=self.tree()
        (src/('n'*L['COMPONENT'])).touch()
        self.accepted(src,dst)
        # A longer name cannot exist: the header statically asserts that the
        # limit does not exceed NAME_MAX, so readdir cannot present more.
        self.assertLessEqual(L['COMPONENT'],255)
        self.assertIn('SLOT_COMPONENT<=NAME_MAX',(SLOTS/'clone_limits.h').read_text())

    def test_link_target_length(self):
        src,dst=self.tree()
        (src/'ln').symlink_to('x'*L['LINK_TEXT'])
        self.accepted(src,dst)
        self.assertEqual(len(os.readlink(dst/'ln')),L['LINK_TEXT'])
        src,dst=self.tree()
        (src/'ln').symlink_to('x')
        self.refused(src,dst,'clone_target',L['LINK_TEXT']+1,L['LINK_TEXT'],'ln',FAKE_LINK_LEN=L['LINK_TEXT']+1)

    def test_depth(self):
        for extra,ok in ((0,True),(1,False)):
            with self.subTest(depth=L['DEPTH']+extra):
                src,dst=self.tree()
                here=src
                for _ in range(L['DEPTH']+extra):
                    here=here/'d'
                    here.mkdir()
                if ok:self.accepted(src,dst)
                else:self.refused(src,dst,'walk_depth',L['DEPTH']+1,L['DEPTH'])

    def test_entries(self):
        # Every directory counts "." and ".." as well.
        room=L['ENTRIES']-2
        for extra,ok in ((0,True),(1,False)):
            with self.subTest(files=room+extra):
                src,dst=self.tree()
                for i in range(room+extra):os.close(os.open(src/str(i),os.O_CREAT|os.O_WRONLY))
                if ok:self.accepted(src,dst)
                else:self.refused(src,dst,'entries',L['ENTRIES']+1,L['ENTRIES'])

    # ---- bytes --------------------------------------------------------------
    def sparse(self,path,size,data=None):
        with open(path,'wb') as f:
            f.truncate(size)
            if data:
                f.seek(size//2)
                f.write(data)

    def test_file_size(self):
        src,dst=self.tree()
        self.sparse(src/'big',L['FILE_BYTES'])
        self.accepted(src,dst)
        self.assertEqual(os.stat(dst/'big').st_size,L['FILE_BYTES'])
        src,dst=self.tree()
        self.sparse(src/'big',L['FILE_BYTES']+1)
        self.refused(src,dst,'file_size',L['FILE_BYTES']+1,L['FILE_BYTES'],'big')

    def test_tree_bytes(self):
        half=L['TREE_BYTES']//2
        src,dst=self.tree()
        self.sparse(src/'a',half)
        self.sparse(src/'b',half)
        self.accepted(src,dst)
        src,dst=self.tree()
        self.sparse(src/'a',half)
        self.sparse(src/'b',half+1)
        self.refused(src,dst,'tree_bytes',L['TREE_BYTES']+1,L['TREE_BYTES'],'b')

    def test_sparse_stays_sparse_and_exact(self):
        src,dst=self.tree()
        self.sparse(src/'s',300<<20,b'DATA')
        self.accepted(src,dst)
        self.assertEqual((src/'s').read_bytes()==(dst/'s').read_bytes(),True)
        self.assertLess(os.stat(dst/'s').st_blocks*512,16<<20)

    # ---- space ----------------------------------------------------------------
    def test_free_space_and_inodes(self):
        src,dst=self.tree()
        (src/'f').write_text('x')
        plan_need=L['MIN_BLOCKS']
        seal_need=L['MIN_BLOCKS']+L['HEADROOM']
        self.assertTrue(self.run_exe('plan',src,FAKE_FREE=plan_need)['ok'])
        r=self.run_exe('plan',src,FAKE_FREE=plan_need-1)
        self.assertEqual((r['check'],r['measured'],r['limit']),('available',str(plan_need-1),str(plan_need)))
        # The checkpoint demands the next boot's floor plus the selector headroom.
        self.assertTrue(self.run_exe('seal',src,FAKE_FREE=seal_need)['ok'])
        r=self.run_exe('seal',src,FAKE_FREE=seal_need-1)
        self.assertEqual((r['check'],r['measured'],r['limit']),('available',str(seal_need-1),str(seal_need)))
        need=L['MIN_INODES']+L['HEADROOM']
        self.assertTrue(self.run_exe('seal',src,FAKE_FINODES=need)['ok'])
        r=self.run_exe('seal',src,FAKE_FINODES=need-1)
        self.assertEqual((r['check'],r['limit']),('free_inodes',str(need)))
        self.assertTrue(self.run_exe('plan',src,FAKE_FINODES=L['MIN_INODES'])['ok'])
        r=self.run_exe('plan',src,FAKE_FINODES=L['MIN_INODES']-1)
        self.assertEqual(r['check'],'free_inodes')

    def test_free_space_charges_the_tree(self):
        src,dst=self.tree()
        self.sparse(src/'a',L['FILE_BYTES'])
        self.sparse(src/'b',L['TREE_BYTES']-L['FILE_BYTES'])
        need=max(L['MIN_BLOCKS'],(L['TREE_BYTES']+4095)//4096+2*(2+2))+L['HEADROOM']
        self.assertTrue(self.run_exe('seal',src,FAKE_FREE=need)['ok'])
        self.assertEqual(self.run_exe('seal',src,FAKE_FREE=need-1)['check'],'available')

    # ---- ordinary trees ------------------------------------------------------
    def test_ordinary_use(self):
        src,dst=self.tree()
        git=src/'home/lab/proj/.git/objects/ab'
        git.mkdir(parents=True)
        for i in range(300):
            pack=git/f'o{i}'
            pack.write_bytes(os.urandom(64))
            os.chmod(pack,0o444)
        # git clone --local hard links the object files into a second repository.
        other=src/'home/lab/copy/.git/objects/ab'
        other.mkdir(parents=True)
        for i in range(300):os.link(git/f'o{i}',other/f'o{i}')
        # pip and npm: many small files, shared cache links and relative links.
        site=src/'home/lab/.venv/lib/python3/site-packages/pkg'
        site.mkdir(parents=True)
        for i in range(2000):(site/f'm{i}.py').write_text('x=%d\n'%i)
        nm=src/'home/lab/web/node_modules/.bin'
        nm.mkdir(parents=True)
        (nm/'tool').symlink_to('../tool/cli.js')
        (src/'home/lab/web/node_modules/tool').mkdir()
        (src/'home/lab/web/node_modules/tool/cli.js').write_text('#!/usr/bin/env node\n')
        # tar extraction of an archive with hard links, symlinks and a dangling link.
        tar=src/'home/lab/x'
        tar.mkdir()
        (tar/'a').write_text('a')
        os.link(tar/'a',tar/'b')
        (tar/'dangling').symlink_to('/nonexistent')
        # sockets left by tmux and ssh-agent.
        (src/'home/lab/.ssh').mkdir()
        (src/'tmp').mkdir()
        keep=[]
        for name in ('tmp/tmux-1000-default','home/lab/.ssh/agent.1'):
            s=socket.socket(socket.AF_UNIX)
            s.bind(str(src/name))
            keep.append(s)
        r=self.accepted(src,dst)
        self.assertEqual(self.run_exe('seal',src)['sockets'],'2')
        self.same_tree(src,dst)
        for s in keep:s.close()

    def test_auth_accepts_what_the_old_checkpoint_sealed(self):
        """An already closed selector with an over-limit tree stays readable."""
        src,dst=self.tree()
        for i in range(L['GROUPS']+1):
            f=src/f'{i}'
            f.touch()
            os.link(f,src/f'l{i}')
        self.assertTrue(self.run_exe('auth',src)['ok'])
        self.assertFalse(self.run_exe('clone',src,dst)['ok'])
        self.assertFalse(self.run_exe('seal',src)['ok'])


if __name__=='__main__':
    unittest.main()
