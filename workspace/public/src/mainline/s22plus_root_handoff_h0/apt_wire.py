"""Closed APT trial message set. Integer times are guest BOOTTIME milliseconds."""
import hashlib,hmac,struct,uuid
HELLO,ADMIT,HTTP,RELEASE,PROGRESS=1,2,3,4,5
PROGRESS_BODY=struct.Struct('>BQ32s')
FAILURE_DETAIL=struct.Struct('>BBB')
PACKAGE_OPERATIONS=('worker-setup-or-unknown', 'preflight', 'index-download', 'index-size',
                    'index-unpack', 'index-hash-and-size', 'apt-plan', 'deb-download', 'deb-verification')

class Stage8Failure(ValueError):
    def __init__(self, stamp, operation, kind, value):
        self.report = dict(guest_ms=stamp, operation=operation, outcome=kind,
                           exit_code=value if kind=='exit' else None,
                           signal=value if kind=='signal' else None)
        super().__init__(f'pre-write stage 8: {operation} {kind}' +
                         (f' {value}' if kind!='timeout' else ''))

TREE_DETAIL=struct.Struct('>BBBH')
TREE_FIELDS=('mode','owner-or-group','links','size','content','symlink-target','attributes')

class TreeFailure(ValueError):
    def __init__(self,report):
        self.report=report
        super().__init__('cold stage 4: '+report['operation']+' '+report['outcome'])

def tree_failure(detail,stamp,paths):
    op,kind,value,index=TREE_DETAIL.unpack(detail)
    need(0<=index<=len(paths),'unknown reference row')
    report=dict(guest_ms=stamp)
    if (op,kind,value,index)==(1,1,0,0):
        report.update(operation='mount-ack',outcome='timeout')
    elif op in (2,3) and index==0 and ((kind==2 and 1<=value<=255 and (op,value)!=(3,65)) or
                                         (kind==3 and 1<=value<=64)):
        report.update(operation='scanner' if op==2 else 'comparator',
                      outcome='exit' if kind==2 else 'signal',value=value)
    elif op==3 and kind==4:
        need((value==129 and index==0) or (index>0 and (1<=value<=128 or value==130)),
             'invalid object diagnostic')
        reason={128:'missing',129:'unexpected',130:'duplicate'}.get(value,'fields')
        report.update(operation='comparator',outcome=reason,exit_code=65,reference_index=index)
        if index:report['reference_path']=paths[index-1]
        if reason=='fields':report['fields']=[name for i,name in enumerate(TREE_FIELDS) if value & (1<<i)]
    elif (op,kind,value,index)==(4,4,0,0):
        report.update(operation='final-digest',outcome='mismatch')
    else:
        raise ValueError('invalid tree failure disposition')
    raise TreeFailure(report)

REQ=b'S22APTQ1';RSP=b'S22APTP1'
HEADER=struct.Struct('>8sB16s32s32sH') # verb, boot, client challenge, task, payload size
HELLO_BODY=struct.Struct('>Q')
JOIN=struct.Struct('>cQ32s32s32s32s') # phase, epoch seconds, task, app token, expected block, expected tree
ADMISSION=struct.Struct('>cQ32s32s32s32s32sI') # phase, time, identity, first block, M4 digest, tree, deb, flags
PERMIT=struct.Struct('>cQ') # phase, absolute write deadline (zero on B)
WEB=struct.Struct('>Q32s32sIIQ') # uptime, tree, app digest, effective uid/gid, root init inode
DAY_LINE_BYTES=128
CLOSED=struct.Struct('>cQ32s32s32s32sIQQ') # phase, release stamp, identity, block, tree, app hash, flags, writes, blocks
LIMIT=1024
ALL_ZERO=bytes(32)
def need(ok,why):
    if not ok:raise ValueError(why)
def packet(key,verb,boot,challenge,task,body,*,stage8_terminal=False,tree_terminal=False,day_power=False,watch_rehearsal=False):
    need(isinstance(key,bytes) and len(key)==32 and len(boot)==16 and boot!=bytes(16) and len(challenge)==len(task)==32 and challenge!=ALL_ZERO,'bad identity')
    formats={HELLO:HELLO_BODY, ADMIT:ADMISSION, HTTP:WEB, RELEASE:CLOSED, PROGRESS:PROGRESS_BODY}
    need(verb in formats,'bad verb')
    expected=formats[verb].size
    if day_power and verb==HTTP:
        expected+=DAY_LINE_BYTES
    if watch_rehearsal and day_power and verb==HTTP and len(body)==expected+8 and body.endswith(b'PARKRO01'):
        expected+=8
    extra=stage8_terminal and verb==PROGRESS and body[:1]==bytes([8]) and len(body)==expected+FAILURE_DETAIL.size
    tree_extra=tree_terminal and verb==PROGRESS and body[:1]==bytes([4]) and len(body)==expected+TREE_DETAIL.size
    need(len(body)==expected or extra or tree_extra,'bad message length')
    need((verb==HELLO)==(task==ALL_ZERO),'unexpected task')
    head=HEADER.pack(REQ,verb,boot,challenge,task,len(body))+body
    return head+hmac.digest(key,head,'sha256')
def request(key,data,*,stage8_terminal=False,tree_terminal=False,day_power=False,watch_rehearsal=False):
    need(HEADER.size+32<=len(data)<=LIMIT,'bad frame')
    magic,verb,boot,nonce,task,n=HEADER.unpack_from(data)
    need(magic==REQ and len(data)==HEADER.size+n+32,'bad frame header')
    body=data[HEADER.size:-32]
    need(hmac.compare_digest(packet(key,verb,boot,nonce,task,body,stage8_terminal=stage8_terminal,tree_terminal=tree_terminal,day_power=day_power,watch_rehearsal=watch_rehearsal),data),'bad authentication')
    return verb,boot,nonce,task,body
def reply(key,raw,body):
    head=RSP+hashlib.sha256(raw).digest()+body
    need(len(head)+32<=LIMIT,'reply length')
    return head+hmac.digest(key,head,'sha256')
def content(token):
    need(len(token)==32 and token!=ALL_ZERO,'invalid token')
    return token.hex().encode()+b'\n'
def admissible(msg,phase,identity,block,prior_m4,expected_tree,package):
    ph,clock,id_,actual,m4,tree,deb,flags=ADMISSION.unpack(msg)
    need((ph,id_,actual,m4)==(phase,identity,block,prior_m4) and expected_tree!=ALL_ZERO and tree==expected_tree,'wrong medium or original file')
    if phase==b'A':
        need(deb==package and flags==31 and 60000<=clock<=315000,'acquisition, release or time')
        return min(clock+180000,495000)
    need(phase==b'B' and deb==package and tree==expected_tree and flags==15 and 60000<=clock<465000,'read-only package or time')
    return 0
def released(msg,phase,identity,block,app_digest,tree,ready_ms,until_ms,*,before_ms=550000):
    ph,stamp,id_,actual,post,digest,flags,writes,blocks=CLOSED.unpack(msg)
    need((ph,id_,digest,flags)==(phase,identity,app_digest,63) and ready_ms<=stamp<before_ms and post!=ALL_ZERO and actual!=ALL_ZERO,'bad clean release')
    if phase==b'A':
        need(stamp<until_ms<=495000 and 0<writes<=16384 and writes<=blocks<=131072 and actual!=block,'write budget or wrong boundary')
    else:
        need(phase==b'B' and until_ms==0 and writes==blocks==0 and actual==block and post==tree,'readback modified media')
    return actual,post

def install_progress(body, ordinal, token, earliest, before, *, stage8_terminal=False,tree_paths=None):
    terminal = len(body) == PROGRESS_BODY.size + FAILURE_DETAIL.size
    boundary=tree_paths is not None and ordinal==4 and len(body)==PROGRESS_BODY.size+TREE_DETAIL.size
    need(len(body)==PROGRESS_BODY.size or boundary or (terminal and stage8_terminal and ordinal==8),
         'unexpected progress length')
    reported, stamp, challenge = PROGRESS_BODY.unpack_from(body)
    need(reported == ordinal and challenge == token and earliest <= stamp < before and
         (ordinal == 1 or stamp >= 60000), 'invalid installation stage, challenge or time')
    if boundary:
        tree_failure(body[PROGRESS_BODY.size:],stamp,tree_paths)
    if terminal:
        operation,kind,value=FAILURE_DETAIL.unpack_from(body,PROGRESS_BODY.size)
        if kind==1:
            need((operation,value)==(0,0),'invalid ACK timeout')
            raise Stage8Failure(stamp,'ack-7','timeout',None)
        need(1<=operation<=len(PACKAGE_OPERATIONS),'invalid worker operation')
        need((kind==2 and 1<=value<=255) or (kind==3 and 1<=value<=64),'invalid worker wait status')
        raise Stage8Failure(stamp,PACKAGE_OPERATIONS[operation-1],'exit' if kind==2 else 'signal',value)
    return stamp

def service_result(http,boot_a,boot,tree,block,cold,cold_progress=False):
    if cold is not None:
        result = dict(status='AUTHENTICATED_COLD_READONLY_SYSV_HTTP',http=http,service_boot=boot.hex(),
                    post_tree=tree.hex(),post_block=block.hex(),write_commands=0,write_blocks=0)
        if cold_progress:
            from .apt_stages import STAGES
            result['verified_stages']=list(STAGES[:4])
        return result
    return dict(status='AUTHENTICATED_REBOOTED_INSTALLED_APT_HTTP',http=http,write_boot=boot_a.hex(),
                read_boot=boot.hex(),post_tree=tree.hex(),post_block=block.hex())
