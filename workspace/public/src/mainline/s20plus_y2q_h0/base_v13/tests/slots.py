"""Execute the raw handoff in an isolated QEMU CPU, record actual stops and copied bytes."""
from pathlib import Path
import sys,os,json,struct,subprocess as sp,time,hashlib
from slot import acquire
slot_lock=acquire()
stage=Path(sys.argv[1]).resolve(strict=True)
d=stage/'input'
b=stage/'candidate/handoff'
outroot=stage/('boards-'+sys.argv[2]);outroot.mkdir()
res=json.loads((b/'result.json').read_text());cfg=res['layout'];kernel=b/'bound-Image';ram=b/'bound-initrd.gz';q=d/'qemu';g=d/'gdb-multiarch'
img=b/'handoff.bin';assert hashlib.sha256(img.read_bytes()).hexdigest()==res['image_sha256']
host=stage/'candidate'; syms={l.split()[2]:int(l.split()[0],16) for l in (host/'kernel-build/System.map').read_text().splitlines() if len(l.split())==3}
loader={l.split()[2]:int(l.split()[0],16) for l in sp.check_output(['aarch64-linux-gnu-nm',b/'handoff.elf'],text=True).splitlines() if len(l.split())==3}
env=dict(os.environ,LD_LIBRARY_PATH=str(q/'lib/x86_64-linux-gnu'))
cases=[(f'board-{i}',i,(0,1,32,47,48,63)[i],1+i%2,None) for i in range(6)]
cases += [(k,0,1,1,s) for k,s in [('non-grid','reject_source'),('bad-magic','reject_fdt'),('wrong-fdt','reject_fdt'),('source-reserved','reject_range'),('workspace-reserved','reject_range'),('kernel-reserved','reject_range'),('source-split','reject_range'),('initrd-bounds','reject_range'),('usable-override','reject_range'),('disabled-ram','reject_range'),('wrong-initrd','reject_initrd'),('unknown-pool','reject_compose')]]+[('unsupported-el',0,1,3,'reject_cpu')]
cases += [('three-banks',2,7,1,None),('header-reserved',0,1,2,'reject_range'),('new-pool-driver',0,1,1,'reject_compose'),('misaligned-pool',0,1,1,'reject_compose')]
cases += [('strict-alignment-i-cache',0,15,1,None),('dcache-on',0,15,1,'reject_cpu'),('unmasked-irq',0,15,2,'reject_cpu')]
cases += [(f'grid-{slot:02}',slot%6,slot,1+slot%2,None) for slot in range(64)]
cases += [('duplicate-pool-field',0,1,1,'reject_compose')]
cases += [('debug-open-el1',0,0,1,None),('debug-open-el2',0,63,2,None),('unmasked-abort',0,15,1,'reject_cpu'),('unmasked-fiq',0,15,2,'reject_cpu')]
cases += [('token-not-member',0,12,1,'reject_range'),('unterminated-tail',0,13,1,'reject_range')]
part=int(sys.argv[2])
cases=[c for c in cases if not c[0].startswith('grid-')]
cases+=[(f'mix-{i}-{slot:02}',i,slot,1+slot%2,None) for slot in range(64) for i in range(6)]
cases=cases[part::5]
rows=[]
for label,i,slot,el,reject in cases:
 out=outroot/label;out.mkdir()
 base=cfg['SRC_MIN']+slot*32768+(0x1000 if label=='non-grid' else 0)
 fp=cfg['IN_FDT'];rd=cfg['IN_RD'];dest=cfg['OUT_KERNEL'];dt=cfg['OUT_FDT'];rt=cfg['KERNEL_RUNTIME'];total=cfg['FILE_END']
 tree=out/'in.dtb';tree.write_bytes((d/f'input-{i}.dtb').read_bytes())
 ts=['qcom,kona','qcom,y2q'] if i%2 else ['qcom,y2q','qcom,kona']
 if label=='token-not-member':ts=['qcom,kona-extra','qcom,y2q']
 if label=='unterminated-tail':
  sp.run(['fdtput','-tbx',tree,'/','compatible',*[format(x,'x') for x in b'qcom,kona\x00qcom,y2q']],check=True)
 else:sp.run(['fdtput','-ts',tree,'/','compatible',*ts],check=True)
 def put(node,key,*words):sp.run(['fdtput','-tx',tree,node,key,*[f'{x:x}' for x in words]],check=True)
 # Model this candidate's new compressed initrd size in the bootloader-supplied DT.
 put('/chosen','linux,initrd-start',0,cfg['IN_RD'])
 put('/chosen','linux,initrd-end',0,cfg['IN_RD_END'])
 def resv(a,n):
  node='/reserved-memory/test-range';sp.run(['fdtput','-pc',tree,node],check=True);put(node,'reg',0,a,0,n)
 if label in ('three-banks','header-reserved'):
  # Insert a header entry before the existing table, move both later offsets.
  data=bytearray(tree.read_bytes()); header=list(struct.unpack_from('>10I',data))
  record=struct.pack('>QQ',dest if label=='header-reserved' else 0x60000000,4096)
  data[header[4]:header[4]]=record
  for index in (1,2,3): header[index]+=16
  struct.pack_into('>10I',data,0,*header);tree.write_bytes(data)
 if label=='three-banks':
  more='/memory@60000000'
  sp.run(['fdtput','-pc',tree,more],check=True)
  sp.run(['fdtput','-ts',tree,more,'device_type','memory'],check=True)
  put(more,'reg',0,0x60000000,0,0x1000000,0,0x70000000,0,0x1000000)
  hidden='/memory@50000000'
  sp.run(['fdtput','-pc',tree,hidden],check=True)
  for key,value in [('status','disabled'),('device_type','memory')]:
   sp.run(['fdtput','-ts',tree,hidden,key,value],check=True)
  put(hidden,'reg',0,0x50000000,0,0x1000000)
  sp.run(['fdtput','-ts',tree,'/chosen','research-fixture','do-not-import'],check=True)
 if label=='new-pool-driver':
  sp.run(['fdtput','-ts',tree,'/reserved-memory/adsp_region','compatible','test,unsupported'],check=True)
 if label=='misaligned-pool':put('/reserved-memory/adsp_region','alignment',0,0x5000)
 if label=='duplicate-pool-field':
  # Repeat an identical existing property without changing its data.
  blob=bytearray(tree.read_bytes()); h=list(struct.unpack_from('>10I',blob)); off=h[2]
  parent=[]; inserted=False
  while off<h[2]+h[9]:
   start=off; tok,=struct.unpack_from('>I',blob,off);off+=4
   if tok==1:
    stop=blob.index(0,off);parent.append(bytes(blob[off:stop]).decode());off=(stop+4)&~3
   elif tok==2:parent.pop()
   elif tok==3:
    n,idx=struct.unpack_from('>II',blob,off);off+=8+(n+3&~3)
    k=h[3]+idx
    if parent==['','reserved-memory','adsp_region'] and blob[k:blob.index(0,k)]==b'alignment':
     item=bytes(blob[start:off]);blob[off:off]=item
     for i in (1,3,9):h[i]+=len(item)
     struct.pack_into('>10I',blob,0,*h);tree.write_bytes(blob);inserted=True;break
  assert inserted
 if label=='bad-magic':tree.write_bytes(b'xxxx'+tree.read_bytes()[4:])
 if label=='source-reserved':resv(base+total-1,1)
 if label=='workspace-reserved':resv(cfg['STACK_TOP']-1,1)
 if label=='kernel-reserved':resv(dest+rt-1,1)
 if label=='initrd-bounds':put('/chosen','linux,initrd-end',0,rd+ram.stat().st_size-1)
 if label=='usable-override':put('/chosen','linux,usable-memory-range',0,base,0,0x10000)
 if label=='disabled-ram':sp.run(['fdtput','-ts',tree,'/memory','status','disabled'],check=True)
 if label=='source-split':
  bank=cfg['SRC_MIN']-0x80000;cut=base+0x210000
  put('/memory','reg',0,bank,0,cut-bank,0,cut,0,bank+0x10000000-cut)
 if label=='unknown-pool':put('/reserved-memory/camera_mem_region','unmodeled-reference',1)
 rdfile=ram
 if label=='wrong-initrd':rdfile=out/'different.gz';rdfile.write_bytes(b'X'+ram.read_bytes()[1:])
 trampoline=out/'trampoline.bin';trampoline.write_bytes(struct.pack('<IIIIQQ',0x58000080,0x580000a1,0xd61f0020,0xd503201f,fp+(8 if label=='wrong-fdt' else 0),base))
 if label in ('strict-alignment-i-cache','dcache-on','unmasked-irq','debug-open-el1','debug-open-el2','unmasked-abort','unmasked-fiq'):
  ins={'strict-alignment-i-cache':'mrs x3,sctlr_el1\norr x3,x3,#2\norr x3,x3,#0x1000\nmsr sctlr_el1,x3',
       'dcache-on':'mrs x3,sctlr_el1\norr x3,x3,#4\nmsr sctlr_el1,x3',
       'unmasked-irq':'msr daifclr,#2','debug-open-el1':'msr daifclr,#8','debug-open-el2':'msr daifclr,#8','unmasked-abort':'msr daifclr,#4','unmasked-fiq':'msr daifclr,#1'}[label]
  source=out/'reset.S';source.write_text(ins+'\nisb\nldr x0,1f\nldr x1,2f\nbr x1\n.balign 8\n1: .quad '+hex(fp)+'\n2: .quad '+hex(base)+'\n')
  sp.run(['aarch64-linux-gnu-as',source,'-o',out/'reset.o'],check=True)
  sp.run(['aarch64-linux-gnu-objcopy','-j','.text','-O','binary',out/'reset.o',trampoline],check=True)
 import tty
 master,slave=os.openpty();tty.setraw(slave)
 sock=os.ttyname(slave)
 args=[q/'bin/qemu-system-aarch64','-machine',f'virt,virtualization={"on" if el>1 else "off"},secure={"on" if el==3 else "off"},dtb-randomness=off','-cpu','cortex-a76','-m','2048M','-nodefaults','-nic','none','-display','none','-serial','none','-monitor','none','-S','-gdb','stdio']
 # The CPU is stopped at handoff. Compare bulk physical RAM directly with
 # the exact files, checking both edges against GDB. Kernel virtual pointers
 # still go through GDB. Each VM gets a fresh sparse file under the worktree.
 ramfile = out/'virt-ram'
 args[2] += ',memory-backend=vmram'
 args += ['-object',f'memory-backend-file,id=vmram,size=2048M,share=on,mem-path={ramfile}']
 for f,a in [(img,base),(tree,fp),(rdfile,rd),(trampoline,0x41000000)]:
  args+=['-device',f'loader,file={f},addr={a},force-raw=on']
 args+=['-device','loader,addr=0x41000000,cpu-num=0']
 script=['set pagination off','set confirm off','target remote '+sock]
 for name in ('reject_cpu','reject_source','reject_fdt','reject_range','reject_initrd','reject_compose'):
  script+=[f'hbreak *{base+loader[name]:#x}']
 script+=['hbreak *0x200','hbreak *0x0',f'hbreak *{dest:#x}','continue','info reg pc sp x30','python','from pathlib import Path','import struct', 'mem=lambda a,n: bytes(gdb.selected_inferior().read_memory(a,n))',f'assert int(gdb.parse_and_eval("$pc"))=={base+loader[reject] if reject else dest},hex(int(gdb.parse_and_eval("$pc")))',f'assert mem({base},{total})==Path("{img}").read_bytes()',f'assert mem({fp},{tree.stat().st_size})==Path("{tree}").read_bytes()',f'assert mem({rd},{rdfile.stat().st_size})==Path("{rdfile}").read_bytes()']
 if reject:
  script += [f'assert not any(mem({dest},{rt}))']
  if reject not in ('reject_initrd','reject_compose'):
   script += [f'assert not any(mem({dt},{cfg["STACK_TOP"]-dt}))']
 else:
  script += ['assert int(gdb.parse_and_eval("$cpsr")) & 0x3c0 == 0x3c0', f'assert mem({dest},{kernel.stat().st_size})==Path("{kernel}").read_bytes()',f'assert [int(gdb.parse_and_eval("$x"+str(i))) for i in range(4)]==[{dt},0,0,0]',f'n=struct.unpack(">I",mem({dt}+4,4))[0]',f'assert 40<=n<={cfg["FDT_CAP"]}',f'Path("{out}/output.dtb").write_bytes(mem({dt},n))']
 index = next(i for i,line in enumerate(script) if line.startswith('mem=lambda'))
 script[index:index+1] = f"""raw = lambda a,n: bytes(gdb.selected_inferior().read_memory(a,n))
def mem(a,n):
    offset = a - 0x40000000
    if n < 4096 or offset < 0 or offset + n > 2048 << 20:
        return raw(a,n)
    with open({str(ramfile)!r}, 'rb') as stream:
        stream.seek(offset)
        data = stream.read(n)
    assert len(data) == n and data[:64] == raw(a,64) and data[-64:] == raw(a+n-64,64)
    return data""".splitlines()
 script+=['end']
 if not reject:
  verify=syms['early_init_dt_verify']; unflat=syms['unflatten_device_tree']
  script+=[f'hbreak *{verify:#x}','continue',f'python assert int(gdb.parse_and_eval("$pc"))=={verify}',f'python assert mem(int(gdb.parse_and_eval("$x0"))%2**64,n)==Path("{out}/output.dtb").read_bytes()','python ret=int(gdb.parse_and_eval("$x30"))%2**64','python gdb.execute("thbreak *"+hex(ret))','continue','python assert int(gdb.parse_and_eval("$pc"))==ret and int(gdb.parse_and_eval("$x0"))==1',f'hbreak *{unflat:#x}','continue',f'python assert int(gdb.parse_and_eval("$pc"))=={unflat}','python ret=int(gdb.parse_and_eval("$x30"))%2**64','python gdb.execute("thbreak *"+hex(ret))','continue','python assert int(gdb.parse_and_eval("$pc"))==ret']
 script+=['detach'];(out/'check.gdb').write_text('\n'.join(script)+'\n')
 with (out/'qemu.log').open('wb') as f:
  proc=sp.Popen(["timeout","-k","3","48",*args],stdin=master,stdout=master,stderr=f,env=env)
  try:
   with (out/'gdb.log').open('wb') as glog:
    sp.run([g,'-nx','-q','-batch','-x',out/'check.gdb'],stdout=glog,stderr=glog,check=True,timeout=35)
  finally:
   proc.terminate();proc.wait(timeout=5);os.close(master);os.close(slave)
   ramfile.unlink(missing_ok=True)
 rows.append(dict(case=label,level=el,expected_abort=reject,entered_kernel=not reject,unflatten_returned=not reject))
 print(label,reject or 'unflatten returned',flush=True)
(outroot/'cases.json').write_text(json.dumps(rows,indent=2)+'\n')
