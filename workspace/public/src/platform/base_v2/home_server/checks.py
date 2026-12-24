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
    api=old.parse(old.server5.OPERATORS.read_bytes())
    require(api and api==old.parse(api),'public operator seed')
    print('Control grammar and operator public key PASS')


def main():
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('closed',nargs=3,type=Path,metavar='RUN')
    args=parser.parse_args()
    runs=[p.resolve(strict=True) for p in args.closed]
    require(all(p.parent==seal_short.RUNS for p in runs),'closed runs only')
    before=seal_short.closure(runs[1])
    rows=station.replay(*runs)
    require(before==seal_short.closure(runs[1]),'receipt changed')
    require(old.KERNEL==sha(old.WORK/'Image') and sha(old.WORK/'kernel-build/.config')==old.s.CONFIG,
            'phone kernel or config')
    require(sha(old.ROOT/'inventory')==old.PLAN,'A inventory')
    require(rows[1]['errno']==0 and rows[1]['blocks']<=MODEL.blocks and
            rows[1]['flushes']<=MODEL.flushes,'S3 budget replay')
    print(json.dumps(rows,sort_keys=True))
    require(set(p.seconds for p in STAYS.values())=={1800} and
            set(p.blocks for p in STAYS.values())=={2097152} and MODEL.flushes==16384,'profile')
    require(sha(old.WORK/'sd/sd_mod.ko')=='0b1b1d7015f82bdffb67df7bfb88346756df70af816d13cc8559a87122d9289a','SCSI')
    for path in ('/dev/sda','/dev/watchdog','/slot.key','/wifi.key'):
        require(path in (phone.HERE/'inside.sh').read_text(),'guest negative coverage')
    require(sha(OUT/'modules/pci.ko')!=sha(OUT/'modules/board.ko'),'adapter roles')
    nft=route.rules((old.ROOT/'server5.l1').read_text()).decode()
    for part in ('ct status dnat','oifname "s7net"','masquerade','dport 2222 dnat','policy drop'):
        require(part in nft,'filter missing '+part)
    controls()
    print('Closed station and S3 replay, gate and kernel bindings PASS')


if __name__=='__main__':
    main()
