"""Abrupt loss of a disposable VM during first publication, then two cold starts.
VM-only instrumentation edits generated fixture sources, never the phone build.
"""
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess as sp
import sys
import time

SENTINEL=b'station-model-checkpoint-'+b'x'*32
POINTS = ('generation', 'mkdir', 'midcopy', 'copy_sync', 'copy_dir', 'copy_parent', 'configured', 'stage_sync',
          'C_rename', 'C_parent', 'key_write', 'key_sync', 'key_rename', 'key_parent',
          'key_auth', 'selector_write', 'selector_sync', 'selector_rename', 'selector_parent',
          'publish', 'publish_parent')


def instrument(work, old):
    def edit(file, a, b):
        path=work/file
        s=path.read_text()
        if s.count(a)!=1:raise ValueError((file,a,s.count(a)))
        path.write_text(s.replace(a,b))
    if old:
        for file,source in [('working.inc','working.inc'),('runtime.inc','board_runtime.inc')]:
            (work/file).write_bytes(sp.check_output(['git','show','f1f40d31c1:workspace/public/src/platform/base_v2/home_server/'+source]))
        keys=work/'keys.inc'
        text=keys.read_text().replace('s7_binding','seed_map')
        text=text[:text.index('    char tmp[40];')]+text[text.index('    int fd=slot_file(dir,tmp,'):]
        keys.write_text(text.replace('dir,tmp,','dir,"server7.keys.new",'))
    edit('storage.inc','#include "worker.inc"',r'''
static void checkpoint(const char *point) {
    char cmd[1024], key[100];
    get("/publication",cmd,sizeof cmd);
    snprintf(key,sizeof key,"checkpoint=%s ",point);
    if (strstr(cmd,key)) {
        dprintf(2,"PUBLICATION_LOSS %s\n",point);
        for (;;) pause();
    }
}
#define POINT(expr,name) ({ int result_=(expr); if (!result_) checkpoint(name); result_; })
#include "worker.inc"''')
    def wrap(file, expr, name):
        edit(file,expr,'POINT('+expr+',"'+name+'")')
    wrap('plant.inc','mkdirat(parent,slot,0700)','mkdir')
    edit('plant.inc','syncfs(d) || fsync(d) || fsync(parent)',
         'POINT(syncfs(d),"copy_sync") || POINT(fsync(d),"copy_dir") || POINT(fsync(parent),"copy_parent")')
    edit('working.inc','if (syncfs(p) || renameat2(p,S7_STAGE,p,"C",RENAME_NOREPLACE) || fsync(p))',
         '''checkpoint("configured");
    if (POINT(syncfs(p),"stage_sync") || POINT(renameat2(p,S7_STAGE,p,"C",RENAME_NOREPLACE),"C_rename") ||
        POINT(fsync(p),"C_parent"))''')
    edit('working.inc','ssize_t n=write(f,&id,sizeof id);','ssize_t n=write(f,&id,sizeof id); checkpoint("selector_write");')
    wrap('working.inc','fsync(f)','selector_sync')
    edit('working.inc','renameat2(p,S7_TEMP,p,S7_SELECT,RENAME_NOREPLACE) || fsync(p)',
         'POINT(renameat2(p,S7_TEMP,p,S7_SELECT,RENAME_NOREPLACE),"selector_rename") || POINT(fsync(p),"selector_parent")')
    if not old:
        wrap('working.inc','mkdirat(parent,tmp,0700)','generation')
        edit('plant.inc','        if ((rc=copy_one(d,e))) break;', '        if (i==NITEMS/2) checkpoint("midcopy");\n        if ((rc=copy_one(d,e))) break;')
        edit('keys.inc','int e=fsync(fd);','checkpoint("key_write"); int e=POINT(fsync(fd),"key_sync");')
        edit('keys.inc','renameat(dir,tmp,dir,S6_KEYS) || fsync(dir)',
             'POINT(renameat(dir,tmp,dir,S6_KEYS),"key_rename") || POINT(fsync(dir),"key_parent")')
        edit('working.inc','if (s7_enroll(p)) return EIO;', 'if (s7_enroll(p)) return EIO;\n    checkpoint("key_auth");')
        edit('working.inc','renameat2(parent,tmp,parent,S7_LIVE,RENAME_NOREPLACE) || fsync(parent)',
             'POINT(renameat2(parent,tmp,parent,S7_LIVE,RENAME_NOREPLACE),"publish") || POINT(fsync(parent),"publish_parent")')
    edit('runtime.inc','    last_stop=replay?', '''    if (!access("/publication",F_OK)) {
        if (read_operators(parent,1)) return EIO;
        dprintf(2,"PUBLICATION_LOGIN first=%d replay=%d keys=%u\\n",first,replay,op_list.length);
        operator_close();
        return 0;
    }
    last_stop=replay?''')


def execute(work, kernel, label, disk, lose=None):
    import lab
    q=lab.model.vm.retained_qemu()
    payload=(work/'boot.cpio').read_bytes()
    assert payload.count(SENTINEL)==1
    (work/'step.cpio').write_bytes(payload.replace(SENTINEL,('checkpoint='+str(lose)+' ').encode().ljust(len(SENTINEL))))
    args=[q/'usr/bin/qemu-system-aarch64','-machine','virt,gic-version=3','-cpu','cortex-a76','-smp','2',
          '-m',str(lab.MODEL.ram_mib),'-nodefaults','-no-reboot','-display','none','-serial','stdio',
          '-monitor','none','-nic','none','-device','virtio-rng-pci','-audio','none','-kernel',kernel,
          '-initrd',work/'step.cpio','-append','console=ttyAMA0 rdinit=/init panic=1 loglevel=5',
          '-device','ufs,id=testufs,mcq=off','-drive',f'if=none,id=d0,file={disk},format=raw,cache=writeback',
          '-device','ufs-lu,drive=d0,lun=0']
    path=work/(label+'.log')
    env=dict(LD_LIBRARY_PATH=str(q/'usr/lib/x86_64-linux-gnu'),LANG='C',TMPDIR=os.environ['TMPDIR'])
    with Path(os.environ['VM7_LOCK']).open() as lock, path.open('xb',buffering=0) as log:
        fcntl.flock(lock,fcntl.LOCK_EX)
        with sp.Popen(args,cwd=work,env=env,stdin=sp.DEVNULL,stdout=log,stderr=sp.STDOUT) as vm:
            try:
                deadline=time.monotonic()+200
                marker=('PUBLICATION_LOSS '+str(lose)).encode()
                while vm.poll() is None:
                    if time.monotonic()>=deadline:raise TimeoutError(label)
                    if lose and marker in path.read_bytes():
                        vm.kill()
                        break
                    time.sleep(.05)
                rc=vm.wait()
            finally:
                if vm.poll() is None: vm.kill()
    raw=path.read_bytes()
    if lose:
        assert rc==-9 and raw.count(marker)==1 and b'PUBLICATION_LOGIN' not in raw,label
    else:
        assert rc==0,label
    return raw


def main():
    import lab
    lab.init()
    work=Path(sys.argv[1])
    assert work.resolve()==work and work.parent==lab.WORK and work.name.startswith('run-')
    old=sys.argv[2:]==['old']
    seed=lab.seed_disk(work)
    lab.archive(work,'station',seed.parent,publication='old' if old else 'new')
    kernel=Path(sp.check_output([sys.executable,'-B',lab.HERE/'timing.py','kernel'],text=True).strip())
    meta={'kernel':lab.sha(kernel.read_bytes()),'fixture':lab.sha((work/'boot.cpio').read_bytes())}
    prefix='old-' if old else 'new-'
    for point in (('C_parent','selector_parent') if old else POINTS):
        disk=work/'publish.raw'
        name=prefix+point
        receipt=work/(name+'.json')
        assert not receipt.exists()
        assert not disk.exists()
        lab.model.clone(seed,disk)
        execute(work,kernel,name,disk,point)
        results=[]
        for i in (1,2):
            out=execute(work,kernel,name+str(i),disk)
            lab.model.compare(seed,disk,False)
            if old:
                expected=b'operator_open' if point=='selector_parent' else b'selector_open'
                assert b'RAM_FALLBACK' in out and expected in out and b'PUBLICATION_LOGIN' not in out,out[-500:]
                results.append(expected.decode())
                break
            row,=re.findall(rb'PUBLICATION_LOGIN first=(\d) replay=(\d) keys=(\d+)',out)
            assert int(row[2])>0 and int(row[1])==(i==1),row
            assert i==1 or row[0]==b'0'
            assert b'GATE_CLOSED' in out and b'pending=0 denied=0' in out and b'RAM_END good=1' in out,out[-500:]
            results.append([int(x) for x in row])
        disk.unlink()
        receipt.write_text(json.dumps(dict(meta,point=point,results=results))+'\n')
        print(name,results,flush=True)


if __name__=='__main__':main()
