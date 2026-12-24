"""Replay closed station observations, carrier inputs and control grammar, offline."""
import argparse
from contextlib import contextmanager
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import Mock, patch
import json

import phone
from phone import old, require, sha, seal_short, STAYS, MODEL, OUT
import client
import station
import route


def budget():
    """Compile the actual admission policy. Include the last open value,
    both crossings, saturation and the largest prior ordinary fixture."""
    import subprocess as sp
    source=r'''
#include <stdio.h>
#include <assert.h>
#include <string.h>
#include "budget.inc"
int main(void) {
    assert(s7_limit(112871,0)==S7_OPEN);
    assert(s7_limit(262143,12287)==S7_OPEN);
    assert(s7_limit(262144,0)==S7_NO_APT);
    assert(s7_limit(0,12288)==S7_NO_APT);
    assert(s7_limit(393215,14335)==S7_NO_APT);
    assert(s7_limit(393216,0)==S7_CLOSE);
    assert(s7_limit(0,14336)==S7_CLOSE);
    char b[128];
    s7_blocks=112871;s7_flushes=2;
    assert(s7_usage(b,sizeof b)>0);
    assert(!strcmp(b,"storage_4k used=112871 remaining=411417 flushes_used=2 flushes_remaining=16382\n"));
    s7_blocks=SLOT_BLOCK_LIMIT;s7_flushes=SLOT_FLUSH_LIMIT;
    assert(s7_usage(b,sizeof b)>0);
    assert(!strcmp(b,"storage_4k used=524288 remaining=0 flushes_used=16384 flushes_remaining=0\n"));
    ++s7_blocks;++s7_flushes;
    assert(s7_usage(b,sizeof b)>0);
    assert(!strcmp(b,"storage_4k used=524289 remaining=0 flushes_used=16385 flushes_remaining=0\n"));
}
'''
    with tempfile.TemporaryDirectory(dir=OUT/'tmp') as t:
        exe=Path(t)/'check'
        sp.run(['cc','-Wall','-Werror','-I',phone.HERE,'-x','c','-','-o',exe,
                f'-DSLOT_BLOCK_LIMIT={MODEL.blocks}',f'-DSLOT_FLUSH_LIMIT={MODEL.flushes}',
                f'-DS7_CLOSE_BLOCKS={MODEL.close_blocks}',f'-DRESERVE_FLUSHES={MODEL.reserve_flushes}'],
               input=source,text=True,check=True)
        sp.run([exe],check=True)
    print('Package admission, release reserves, usage and saturation PASS')


def controls():
    # No live path resolution, socket or real client in these tests.
    cli=client.parser()
    api=Mock()
    check=Mock()
    @contextmanager
    def fixture(*args,**kwargs):
        require(kwargs.get('home_server') is True,'server7 control context')
        yield (api,['ssh','-p',str(route.RESCUE),'lab@test'],OUT,MODEL.seconds,check,
               None,None,lambda:True,bytes(32))
    with patch.object(client.slot_pc,'session',fixture), patch.object(client.sp,'call',return_value=0) as call, \
            patch.object(client,'request_stop') as stop,patch.object(sys.stdout,'isatty',return_value=False):
        for action in ('show','status','watch','rescue','stop'):
            client.main(cli.parse_args([action]))
        require(call.call_count==3 and stop.call_count==1 and api.watch.call_count==1,'control actions')
        with tempfile.TemporaryDirectory(dir=OUT/'tmp') as t:
            k=Path(t)/'pub'
            k.write_bytes(b'fixture\n')
            api.parse.side_effect=lambda data:data
            for op in ('add','remove'):
                client.main(cli.parse_args([op,str(k)]))
            require([i.args[2] for i in api.update.call_args_list]==['add','remove'],'key path')
            k.write_bytes(b'x\ny\n')
            try:
                client.main(cli.parse_args(['add',str(k)]))
            except ValueError:
                pass
            else:
                raise AssertionError('multi-key command accepted')
            require(api.update.call_count==2,'rejected request sent')
    require(api.watch.call_args.kwargs=={'observer':True},'PC clock enabled')
    api=old.parse(old.server5.OPERATORS.read_bytes())
    require(api and api==old.parse(api),'public operator seed')
    print('Control grammar and operator public key PASS')


def storage_reader(installed):
    """Derive fake job-6 envelopes from the authenticated run 29 shape.
    Never change a saved record. Sign the test variants with a fresh VM key.
    """
    import hashlib, hmac, re, struct, uuid
    from slot_read import record
    from s22plus_native_records_v3 import verify
    info=old.read(old.ROOT/'post.json')
    facts=info['census']
    nonce=verify(info['nonce']).read_bytes()
    console,=(installed/'acm').glob('printk-*.log')
    text=console.read_text(errors='replace')
    fields=[re.search(r'BV2 L2 slot-'+str(i)+r'=([a-f0-9]{64})',text)[1] for i in range(11)]
    src=bytearray.fromhex(''.join(fields))
    require(len(src)==352 and struct.unpack_from('<I',src,344)==(3,),'reference job')
    boot=str(uuid.uuid4())
    key=os.urandom(32)
    def decode(blocks,flushes,duration):
        buf=bytearray(src)
        struct.pack_into('<II',buf,344,6,1)
        struct.pack_into('<3I',buf,16,blocks+flushes,blocks,flushes)
        start,=struct.unpack_from('<Q',buf,72)
        struct.pack_into('<Q',buf,80,start+duration)
        mac=hmac.digest(key,b'SLOTREP4'+boot.encode()+b'\n'+buf,'sha256')
        fixture=''.join(f'BV2 L2 slot-{i}={buf[i*32:i*32+32].hex()}\n' for i in range(11))
        return record(fixture+'BV2 L2 slot-mac='+mac.hex(),key,boot,facts,nonce,MODEL.loader)
    maxes=[MODEL.blocks,MODEL.flushes,1000*MODEL.seconds]
    require(decode(*maxes)['errno']==0,'inclusive bounds')
    for i in range(3):
        bad=maxes.copy()
        bad[i]+=1
        try:decode(*bad)
        except ValueError as e:
            if str(e)!='limits':raise
        else:raise ValueError('over-limit signed report accepted')
    print('Normal receipt bounds and one-past refusals PASS')


def heat_replay(runs, terminal):
    import slot_replay
    import subprocess as sp
    import timing
    import zlib
    image=timing.heat_image().read_bytes()
    require(zlib.decompress(image[image.index(b'IKCFG_ST')+8:],31)==
            (timing.heat_image().parent/'.config').read_bytes(),'heat image config')
    board=old.ROOT/'s3/board-final'
    require((board/'battery.inc').read_bytes()==
            (old.HONEY/'scratch/server5/capped/board-final/battery.inc').read_bytes(),'gauge drift')
    data=[r for run in runs for r in slot_replay.samples(run)]
    # Combine the separately observed terminal peak with the last complete
    # health row. Do not invent the missing sub-second measurements.
    data.append(dict(data[-1],cpu=terminal))
    feed=''.join(' '.join(str(row[k]) for k in ('boot','gauge_ms','battery','cpu','soc'))+'\n' for row in data)
    with tempfile.TemporaryDirectory(dir=OUT/'tmp') as tmp:
        for cc in ('cc','aarch64-linux-gnu-gcc'):
            exe=Path(tmp)/cc
            sp.run([cc,'-Wall','-Werror','-Wno-unused-function','-O2','-I',board,
                    '-DSLOT_SERVICE','-DSERVER7',old.SLOTS/'replay.c','-o',exe],check=True)
            sp.run(['file',exe],check=True)
            if cc!='cc':continue
            result=sp.check_output([exe],input=feed,text=True)
            require(f'replay cpu={terminal} level=4' in result,'terminal peak')
            print(result.splitlines()[-1], 'including terminal peak substitution')


def reservation():
    import struct, hashlib
    saved=old.base.MAIN/'workspace/private/outputs/s22plus-debian-apt-p463-h0-20261027-1'
    record=saved/'post-recovery-superblock-analysis-1.json'
    require(sha(record)=='085859f432e76a9cef79baebcbbea853562924c823303753652de58b6153ab74',
            'retained superblock report')
    capture=(saved/'post-recovery-baseline-d0-1/read/baseline.stdout.bin').read_bytes()
    raw=capture[163:163+4096]
    require(hashlib.sha256(raw).hexdigest()==json.loads(record.read_bytes())['block_sha256'] and
            raw[1128:1144]==(old.RO/'uuid').read_bytes(),'retained superblock or UUID')
    low,high=(struct.unpack_from('<I',raw,1024+off)[0] for off in (8,0x154))
    print('Reserved blocks (retained ext4)',low+(high<<32),'running reserve',MODEL.reserve_blocks)


def main():
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('closed',nargs=3,type=Path,metavar='RUN')
    args=parser.parse_args()
    runs=[p.resolve(strict=True) for p in args.closed]
    require(all(p.parent==seal_short.RUNS for p in runs),'closed runs only')
    before=seal_short.closure(runs[1])
    storage_reader(runs[1])
    rows=station.replay(*runs)
    heat_replay(runs,rows[-1]["cpu_stops"][-1][0])
    require(before==seal_short.closure(runs[1]),'receipt changed')
    require(old.KERNEL==sha(old.WORK/'Image') and sha(old.WORK/'kernel-build/.config')==old.s.CONFIG,
            'phone kernel or config')
    require(sha(old.ROOT/'inventory')==old.PLAN,'A inventory')
    require(rows[1]['errno']==0 and rows[1]['blocks']<=MODEL.blocks and
            rows[1]['flushes']<=MODEL.flushes,'S3 budget replay')
    print(json.dumps(rows,sort_keys=True))
    require(set(p.seconds for p in STAYS.values())=={1800} and
            set(p.blocks for p in STAYS.values())=={524288} and MODEL.flushes==16384,'profile')
    require(sha(old.WORK/'sd/sd_mod.ko')=='0b1b1d7015f82bdffb67df7bfb88346756df70af816d13cc8559a87122d9289a','SCSI')
    for path in ('/dev/sda','/dev/watchdog','/slot.key','/wifi.key'):
        require(path in (phone.HERE/'inside.sh').read_text(),'guest negative coverage')
    require(sha(OUT/'modules/pci.ko')!=sha(OUT/'modules/board.ko'),'adapter roles')
    nft=route.rules((old.ROOT/'server5.l1').read_text()).decode()
    for part in ('ct status dnat','oifname "s7net"','masquerade','dport 2222 dnat','policy drop','ct count over 64',
                 'meter ssh_clients { ip saddr','udp dport 53','tcp dport 53'):
        require(part in nft,'filter missing '+part)
    reservation()
    budget()
    controls()
    print('Closed station and S3 replay, gate and kernel bindings PASS')


if __name__=='__main__':
    main()
