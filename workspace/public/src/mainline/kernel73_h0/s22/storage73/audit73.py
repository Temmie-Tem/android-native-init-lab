"""Offline comparison of final cold delivery and frozen server7-30 inputs."""
from paths73 import OLD,OUT,check,pins,digest
from pathlib import Path
from compression import zstd
import gzip
import hashlib
import json
import s1,cold
from bundle import BOARD_MAP,board_inputs
from s22plus_native_records_v3 import read,verify
from s22plus_autonomous_inspect_v1 import unpack_boot


def tree(folder):
    station=read(folder/'delivery.json')
    for field in ('ap','boot'):
        verify(station[field],maximum=128<<20)
    obj=unpack_boot((folder/'AP.tar.md5').read_bytes())
    check('embedded_boot',obj['image_sha256'],digest(folder/'boot.img'))
    blob=obj['kernel']
    check('tree',blob.count((OUT/'dtb').read_bytes()),1)
    stream=zstd.ZstdDecompressor()
    data=stream.decompress(blob[blob.index(bytes.fromhex('28b52ffd')):])
    check('initramfs',stream.eof,True)
    return blob,s1.sk.unpack(gzip.compress(data,mtime=0))


def modules(ram,role):
    files={}
    for k in ram:
        if not k.endswith('.ko'):
            continue
        name=Path(k).name
        if name in ('nf_nat.ko','nft_nat.ko','nft_masq.ko','nft_chain_nat.ko'):
            rel='modules/'+name
        elif k=='g0q_ml030.ko':
            rel=role
        else:
            rel=cold.MODULES.get(k,'kbuild/'+name)
        files[k]=rel
        check('pin '+k,(OUT/rel).is_file(),True)
    return files


def audit():
    pins()
    src=OLD/'outputs/server7-30'
    check('run35_AP',digest(src/'AP.tar.md5'),'527d09baed9264f7665e1c36c04059f876529acf0442e90301e53c722078710c')
    _,server=tree(src)
    mapping=modules(server,'modules/board.ko')
    check('server7_board',hashlib.sha256(server['g0q_ml030.ko'][0]).hexdigest(),
          'c47aa3fab632277e4b07d9d2980b219bfca21695d7e851d78ab5b72fc311b42b')
    for name,file in (('sd_mod.ko','diskroot/sd/sd_mod.ko'),('veth.ko','diskroot6/veth/veth.ko')):
        check(name,hashlib.sha256(server[name][0]).hexdigest(),digest(OLD/file))
    print('run35 board module map',len(mapping))
    out=OUT/'server7-map.json'
    pairs=json.dumps(mapping,indent=2)+'\n'
    if not out.exists():
        with out.open('x') as file:
            file.write(pairs)
    check('roles',json.loads(out.read_bytes()),mapping)
    check('role manifest',digest(out),BOARD_MAP)
    inputs=board_inputs(OUT)
    check('module names',sorted(inputs['modules']),sorted(mapping))
    check('leased module',inputs['modules']['g0q_ml030.ko']==(OUT/'modules/board.ko').read_bytes(),True)
    blob,actual=tree(cold.DEST)
    check('embedded_kernel',blob.count((OUT/'Image').read_bytes()),1)
    before=cold.original()
    check('archive_names',sorted(actual),sorted(before))
    changes={name for name in actual if actual[name]!=before[name]}
    mods=modules(actual,'cold.ko')
    check('cold_delta',sorted(changes),sorted(set(mods)|s1.s.three.REPLACED))
    for name,rel in mods.items():
        check(name+' pin',hashlib.sha256(actual[name][0]).hexdigest(),digest(OUT/rel))
    for name in actual:
        check(name+' metadata',actual[name][1:],before[name][1:])
    print('cold-b matched all',len(actual),'entries except',len(mods),'modules and station credentials')
    print('cold AP',digest(cold.DEST/'AP.tar.md5'))


if __name__=='__main__':
    audit()
