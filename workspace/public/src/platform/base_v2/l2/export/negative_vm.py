"""Re-use the retained RO inputs without attaching any output channel."""
import errno
import os
import re
import subprocess as sp
from restore import VM,READER,command,require

os.umask(0o077)
for name,expected in [('moved',errno.ESTALE),('disk-guid',errno.ESTALE),('dirty',errno.EUCLEAN),
                      ('journal',errno.EUCLEAN),('missing',errno.ENOENT),('ok',0)]:
    log=VM/(name+'.log')
    cmd,env=command(VM/'fail.gz',[READER/'vm-ch6o8xqd'/(name+'.input')],log)
    sp.run(cmd,env=env,stdin=sp.DEVNULL,check=True)
    text=log.read_text()
    rc,status,writes,reads,denied=map(int,re.search(r'EXPORT end (.*)',text)[1].split())
    require(rc==expected and writes==denied==0 and reads>0 and 'snapshot boot' not in text,name)
    if not expected:
        require('export-status=5' in text and 'export-release=1' in text and status==512,'failed tar')
    else:
        require(status==-1,'unexpected export')
    print(name if expected else 'archiver absent',rc,status,writes,reads,denied,flush=True)
