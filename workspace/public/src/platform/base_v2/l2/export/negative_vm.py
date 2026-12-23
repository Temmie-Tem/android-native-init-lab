"""Re-use the retained RO inputs without attaching any output channel."""
import errno
import os
import re
import subprocess as sp
import sys
from restore import VM,READER,command,require

os.umask(0o077)
require(sys.argv[1:] in ([],['armed']),'optional armed variant')
armed=bool(sys.argv[1:])
if armed:
    VM=VM.parents[1]/'l2armed/stream'

for name,expected in [('moved',errno.ESTALE),('disk-guid',errno.ESTALE),('dirty',errno.EUCLEAN),
                      ('journal',errno.EUCLEAN),('missing',errno.ENOENT),('ok',0)]:
    log=VM/(name+'.log')
    cmd,env=command(VM/'fail.gz',[READER/'vm-ch6o8xqd'/(name+'.input')],log)
    sp.run(cmd,env=env,stdin=sp.DEVNULL,check=True)
    text=log.read_text()
    rc,status,writes,reads,denied=map(int,re.search(r'EXPORT end (.*)',text)[1].split())
    require(writes==denied==0 and reads>0 and 'snapshot boot' not in text,name)
    if armed:
        require('VM storage absent before epoch' in text and 'l2-listen' not in text
                and f'l2-status={expected}\n' in text and text.count('l2-module-load=1')==1
                and status==768 and f'export-exit={768 if expected else 512}\n' in text, 'fault leaked')
        require(('l2-snapshot=1' in text)==(expected==0),'unexpected snapshot')
        if not expected:
            require('export-status=5' in text and 'export-release=1' in text,'failed tar')
        print(name,expected,reads,'clean refusal',flush=True)
        continue
    require(rc==expected,name)
    if not expected:
        require('export-status=5' in text and 'export-release=1' in text and status==512,'failed tar')
    else:
        require(status==-1,'unexpected export')
    print(name if expected else 'archiver absent',rc,status,writes,reads,denied,flush=True)
