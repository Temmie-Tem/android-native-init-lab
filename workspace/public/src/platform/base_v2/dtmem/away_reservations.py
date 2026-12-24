"""FYG8 only. Check the candidate bytes before publishing any away task.
This checks fixed reservations, not authority or the other away exclusions.
"""
import hashlib
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory

SRC=Path(__file__).resolve().parents[3]
sys.path[:0]=[str(SRC/'mainline/s22plus_canary_h0'),str(SRC/'scripts/revalidation'),str(SRC)]
from prepare import digest, fixed_reservations, memreserve, nodes, uncovered
from scripts.lab.build_inputs import resolve
import s22plus_lean as lean

STOCK='75593f93beef0fe659d595bc1eb23e515bcea8023b38256e808e5528bf891560'


def require(label,value,limit):
    if value!=limit:
        raise ValueError(f'check=away_{label} value={value} limit={limit}')


def embedded(kernel,path):
    # A kernel may also contain libfdt constants and an empty test blob.
    # Count hardware trees independently of whether they keep any reservation.
    offset=-1
    count=0
    while (offset:=kernel.find(b'\xd0\x0d\xfe\xed',offset+1))!=-1:
        if offset+40>len(kernel):
            continue
        size=struct.unpack_from('>I',kernel,offset+4)[0]
        if not 40<=size<=len(kernel)-offset:
            continue
        data=kernel[offset:offset+size]
        path.write_bytes(data)
        try:
            tree=nodes(path)
        except (ValueError,struct.error):
            continue
        if 'compatible' in tree.get('/',{}) or '/reserved-memory' in tree:
            count+=1
            selected=data
    require('hardware_tree_count',count,1)
    path.write_bytes(selected)


def effective(candidate):
    """Only the first reg tuple is reserved by Linux 7.3.11 of_reserved_mem.c."""
    for name in ('/','/reserved-memory'):
        props=candidate.get(name,{})
        for key in ('#address-cells','#size-cells'):
            require(key+'_bytes',len(props.get(key,b'')),4)
            require(key,int.from_bytes(props.get(key,b''),'big'),2)
        require('enabled',props.get('status',b'okay\0') in (b'okay\0',b'ok\0'),True)
    require('empty_ranges',candidate['/reserved-memory'].get('ranges')==b'',True)
    first={}
    for name,props in candidate.items():
        if name.startswith('/reserved-memory/') and name.count('/')==2 and 'reg' in props:
            reg=props['reg']
            require('reg_remainder',len(reg)%16,0)
            first[name]=dict(props,reg=reg[:16])
    return fixed_reservations(first,coverage=True)


def coverage(stock,path):
    require('stock_pin',digest(stock),STOCK)
    live,candidate=nodes(stock),nodes(path)
    banks=lambda tree:[n.get('reg') for n in tree.values() if n.get('device_type')==b'memory\0']
    require('stock_banks',banks(candidate)==banks(live),True)
    memreserve(path)  # validate the table even though coverage requires no-map
    gaps=uncovered(fixed_reservations(live)+memreserve(stock),effective(candidate))
    require('uncovered_bytes',sum(b-a for a,b in gaps),0)
    return digest(path)


def check_away_reservations(task):
    try:
        with lean._pin(task['ap'],'candidate') as ap:
            require('member_archive',ap.path.name=='AP.tar.md5',True)
            frame=lean.transport.read_boot_only_member(ap,label='BOOT')
            image=lean.boot.decompress_lz4_stream_python(frame,expected_size=lean.BOOT_SIZE,
                                                        maximum=lean.BOOT_SIZE)
            require('boot_pin',hashlib.sha256(image).hexdigest(),task['boot_sha256'])
            kernel=lean.boot.parse_boot_v4(image).kernel
            with TemporaryDirectory(dir=SRC.parents[1]/'private') as tmp:
                path=Path(tmp)/'embedded.dtb'
                embedded(kernel,path)
                result=coverage(resolve('s22-dt')/'live.fdt',path)
            lean.transport.revalidate_pinned_path(ap)
            return result
    except Exception as e:
        if isinstance(e,ValueError) and str(e).startswith('check=away_'):
            raise
        raise ValueError(f'check=away_decode value={type(e).__name__} limit=pinned_valid_AP_and_FDT') from None
