script = script.replace(' import tty', ''' import tty,fcntl
 fd=open("/tmp/claude-1000/s/771088834033/scratchpad/vm4.lock","rb")
 fcntl.flock(fd,fcntl.LOCK_EX)
 ramfile=out/"guest.ram"''')
script = script.replace(' for f,a in [(img,base)', ''' args[args.index('-machine')+1]+=',memory-backend=ram'
 args+=['-object',f'memory-backend-file,id=ram,size=2048M,share=on,mem-path={ramfile}']
 for f,a in [(img,base)''')
script = script.replace(" 'mem=lambda a,n: bytes(gdb.selected_inferior().read_memory(a,n))',",
""" 'import os',f'ramfd=os.open("{ramfile}",os.O_RDONLY)','def mem(a,n):','    if a >= 0xc0000000: return bytes(gdb.selected_inferior().read_memory(a,n))','    assert 0x40000000<=a<=a+n<=0xc0000000','    b=os.pread(ramfd,n,a-0x40000000)','    assert len(b)==n','    for off in (0,max(0,n-64)):','        assert b[off:off+64]==bytes(gdb.selected_inferior().read_memory(a+off,min(n,64)))','    return b','',""")
script = script.replace('stdin=master,stdout=master', 'pass_fds=(fd.fileno(),),stdin=master,stdout=master')
script = script.replace('os.close(slave)', 'os.close(slave);ramfile.unlink(missing_ok=True);fd.close()')
assert all(x in script for x in ('os.pread','memory-backend=ram','fd.close()', 'fcntl.flock','pass_fds'))
if d.name == 's20-u9':
    # The five loader shards each run nine short-lived CPUs in series.
    # Retain the lock between these cases. The VM inherits a duplicate.
    claim = 'fd=open("/tmp/claude-1000/s/771088834033/scratchpad/vm4.lock","rb")'
    assert script.count(claim)==1
    script=script.replace(claim,'fd=os.fdopen(os.dup(shard.fileno()),"rb")')
    script=script.replace('rows=[]\nfor label,','import fcntl\n'+claim.replace('fd=','shard=')+
                          '\nfcntl.flock(shard, fcntl.LOCK_EX)\nrows=[]\nfor label,')
    assert 'fcntl.flock(shard, fcntl.LOCK_EX)' in script
