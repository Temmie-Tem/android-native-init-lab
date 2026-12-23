"""VM-only test. TLS over virtio-serial pipes, no host or guest NIC."""
import os
from pathlib import Path
import re
import ssl
import subprocess as sp
import tempfile
import time

import receive
from restore import WORK,VM,READER,model,command,require


class Channel:
    def __init__(self,vm,context):
        self.vm=vm
        self.src,self.dst=ssl.MemoryBIO(),ssl.MemoryBIO()
        self.tls=context.wrap_bio(self.src,self.dst)
        self.call(self.tls.do_handshake)

    def call(self,op,*args):
        while True:
            try:
                return op(*args)
            except ssl.SSLWantReadError:
                pass
            finally:
                if self.dst.pending:
                    self.vm.stdin.write(self.dst.read())
                    self.vm.stdin.flush()
            head=receive.exact(self.vm.stdout,5)
            if head==bytes(5):
                raise EOFError
            self.src.write(head+receive.exact(self.vm.stdout,int.from_bytes(head[3:],'big')))

    def getpeercert(self,**kwargs):
        return self.tls.getpeercert(**kwargs)

    def read(self,n):
        return self.call(self.tls.read,n)

    def write(self,data):
        return self.call(self.tls.write,data)


def stream(vm,log,out,version=1):
    keys={n:VM/'keys'/n for n in ('server.crt','client.crt','client.key')}
    ctx,cert=receive.context(keys)
    while vm.poll() is None:
        if log.exists() and (boot:=re.search(r'snapshot boot ([0-9a-f-]+)',log.read_text(errors='replace'))):
            break
        time.sleep(.1)
    else:
        raise RuntimeError('export failed before TLS')
    boot=boot[1]
    bad,_=receive.context({**keys,'client.crt':VM/'keys/server.crt','client.key':VM/'keys/server.key'})
    try:
        Channel(vm,bad).read(1)
    except ssl.SSLError:
        require(receive.exact(vm.stdout,5)==bytes(5),'first connection boundary')
        print('foreign client rejected',flush=True)
    else:
        raise RuntimeError('foreign client admitted')
    started=time.monotonic()
    try:
        receive.fetch(Channel(vm,ctx),cert,boot,out,version)
    except EOFError:
        prefix=(out/'files.part').stat().st_size
        require(prefix>=receive.CHUNK and prefix%receive.CHUNK==0,'missing durable prefix')
    else:
        raise RuntimeError('no interruption')
    print('interrupted after',prefix,'bytes',flush=True)
    start=receive.fetch(Channel(vm,ctx),cert,boot,out,version)
    require(start*receive.CHUNK==prefix,'wrong offset')
    print('VM TLS seconds',round(time.monotonic()-started,3),flush=True)


def fixture(disk):
    old=READER/'vm-ch6o8xqd/clean.raw'
    with disk.open('xb') as f:
        f.truncate(model.SIZE)
    model.extent_copy(old,disk,0,model.FIRST,0)
    model.extent_copy(old,disk,model.END,model.SIZE,model.END)
    model.extent_copy(WORK/'donor/restored.ext4',disk,0,model.END-model.FIRST,model.FIRST)


def exercise(out,init=VM/'export.gz',version=1):
    out.mkdir(mode=0o700)
    log=out/'export.log'
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        disk=Path(tmp)/'disk.raw'
        fixture(disk)
        cmd,env=command(init,[disk],log)
        cmd+=['-chardev','stdio,id=stream,signal=off','-device','virtio-serial-device',
              '-device','virtserialport,chardev=stream,name=export']
        with sp.Popen(cmd,env=env,stdin=sp.PIPE,stdout=sp.PIPE) as vm:
            stream(vm,log,out,version)
            # Leave virtio connected until the guest sees the final TLS ACK.
            require(vm.wait()==0,'VM failure')
    text=log.read_text()
    if version==2:
        require(text.count("l2-module-load=")==1 and
                text.index("VM storage absent before epoch")<text.index("l2-module-load=1") and
                text.index("l2-release=1")<text.index("l2-archive=2")<text.index("export-release=1")
                <text.index("l2-listen=1")<text.index("export-exit=0"),'deferred operation order')
    rc,status,writes,reads,denied=map(int,re.search(r'EXPORT end (.*)',text)[1].split())
    require(rc==status==writes==denied==0 and reads>0,'unclean VM exit')
    from restore import manifest
    require(manifest(out/'files.tar')==manifest(WORK/'donor/files.tar'),'December member drift')
    print('VM reads',reads,'zero mutations or refusals, December match')


if __name__=='__main__':
    import sys
    os.umask(0o077)
    require(len(sys.argv) in (2,3) and sys.argv[1].isalnum(),'use a fresh VM case name')
    if sys.argv[2:]==['armed']:
        exercise(VM/sys.argv[1],WORK.parent/'l2armed/stream/export.gz',2)
    else:
        require(len(sys.argv)==2,'unknown variant')
        exercise(VM/sys.argv[1])
