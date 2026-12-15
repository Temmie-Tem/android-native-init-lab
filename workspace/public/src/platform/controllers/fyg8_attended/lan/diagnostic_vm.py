"""Private network namespace only. Compare existing and new HTTP with independent USB TLS."""
import os
import json
from pathlib import Path
import socket
import subprocess
import sys
from baseline import PILOT, OUT, VM_RAM, sha, require, HERE
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0,str(HERE.parent/"loss"))
import loss_build
import vm
from mainline.s22plus_wdt_h0 import watchdog_owner as owner


def run(folder, case):
    require(__debug__ and folder.is_relative_to(OUT) and folder.resolve()==folder
            and not folder.exists() and sha(PILOT/"vm/init.cpio.gz")==VM_RAM
            and os.geteuid()==0 and os.readlink('/proc/self/ns/net')!=os.environ['HOST_NETWORK']
            and [name for _,name in socket.if_nameindex()]==['lo'], "private VM inputs only")
    original_tls,original_get=vm.tls,owner._fixed_web
    def session(x,d,meta,test):
        meta['lan_diagnostics']='stages-1'
        return original_tls(x,d,meta,test)
    vm.tls=session
    def with_cut(address,local,interface,index,*args,**kw):
        trace=kw['trace']
        if trace['sequence']!=8:
            return original_get(address,local,interface,index,*args,**kw)
        require(interface=='aptlan0' and set(n for _,n in socket.if_nameindex())==
                {'lo','aptlan0','vmusb0'} and socket.if_nametoindex(interface)==index and
                (folder/'service-verified').is_file(), "not the two-tap VM")
        # Guest and both taps exist only in this empty, unshared namespace.
        with socket.create_connection((address,8080),timeout=2,source_address=(local,0)) as stream:
            subprocess.run(['tc','qdisc','add','dev','aptlan0','root','netem','loss','100%'],
                           check=True,timeout=3)
            def held():
                try:
                    stream.sendall(b'GET /retained.txt HTTP/1.0\r\n\r\n')
                    stream.recv(1)
                except TimeoutError:
                    (folder/'established-timeout').write_text("existing LAN stream timed out\n")
            with ThreadPoolExecutor(max_workers=1) as pool:
                probe=pool.submit(held)
                try:
                    return original_get(address,local,interface,index,*args,**kw)
                finally:
                    probe.result(timeout=3)
    if case=='lan-cut':
        owner._fixed_web=with_cut
    try:
        vm.run(PILOT/"vm",folder,'normal' if case=='lan-cut' else case)
    finally:
        vm.tls=original_tls
        owner._fixed_web=original_get
    if case=='lan-cut':
        res=json.loads((folder/'lan-result.json').read_bytes())
        require((folder/'established-timeout').is_file() and res['count']==7 and
                res['failure']['phase']=='connect' and res['error']=='TimeoutError' and
                (folder/'done.json').is_file(), "LAN failure not isolated")


if __name__=="__main__":
    run(Path(sys.argv[1]).absolute(),sys.argv[2])
