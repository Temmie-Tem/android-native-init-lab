"""Called inside HoneyDispatch's existing log-store lock before each append."""
import os
import stat
import time

def prune(directory,pattern,*,budget=4<<20,count=12,age=14*86400,reserve=1<<20):
    sealed=[]
    for item in directory.iterdir():
        if not pattern.fullmatch(item.name):
            continue
        info=item.lstat()
        if stat.S_ISREG(info.st_mode) and info.st_nlink==1:
            sealed.append((info.st_mtime,info.st_blocks*512,item))
    used=sum(row[1] for row in sealed)
    cutoff=time.time()-age
    removed=0
    for mtime,size,item in sorted(sealed):
        fs=os.statvfs(directory)
        if (used<=budget and len(sealed)-removed<=count and mtime>=cutoff and
                fs.f_bavail*fs.f_frsize>=reserve and fs.f_favail>=8):
            break
        item.unlink()
        removed+=1
        used-=size
    return removed
