"""Render the isolated H0 GENI change and replay rows from local files only."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import struct
from stock import extract
import subprocess as sp
import sys

here = Path(__file__).resolve().parent
src = here.parents[2]
private = src.parents[1] / 'private'
sys.path.insert(0, str(src / 'mainline/s22plus_canary_h0'))
import max77705_record as observer
import max77705_route_record as route


def require(test, name, got, expected):
    if not test:
        raise ValueError(f'check={name} measured={got} limit={expected}')


def pinned(path, digest):
    raw = path.read_bytes()
    actual = hashlib.sha256(raw).hexdigest()
    require(actual == digest, path.name, actual, digest)
    return raw


def literal(header, name):
    found = re.findall(r'^#define\s+' + name + r'\s+(0[xX][\da-fA-F]+)', header, re.M)
    require(len(found) == 1, name, len(found), 'one definition')
    return int(found[0], 16)


def replay(outputs, out):
    # Fixed historical operations, never a moving inventory of runs.
    names = ['route-h0-20261125-1', 'usb-h0-20261125-1']
    names += [f'route-timer-h0-20261126-{i}' for i in (1, 2, 4, 5, 6, 7)]
    rows = []
    for name in names:
        base = outputs / ('s22plus-max77705-' + name) / 'task-1/operation-0001/io-mainline-evidence'
        rec = json.loads((base/'result.json').read_bytes())
        pinned(base/'response.capture.json', rec['response']['sha256'])
        raw = pinned(base/'response.stdout.bin', rec['proof']['raw_sha256'])
        decoder = observer if name.startswith('usb-') else route
        decoded = decoder.decode(raw[352:352+decoder.SIZE])
        require(decoded == rec['proof']['max77705'], 'historical_decode', 0, 1)
        for e in decoded['events']:
            vals = (decoded['pmic_id'], decoded['pmic_rev'], e['bc_status'], e['cc_status0'])
            require(all(type(x) is int and 0 <= x <= 255 for x in vals), 'byte_shape', 0, 1)
            rows.append('{%d,%d,%d,%d},' % vals)
    (out/'replay.inc').write_text('\n'.join(rows)+'\n')
    print('replayed receipts',len(names),'event rows',len(rows))


def render(out, kernel, board, ap, vendor, outputs):
    require(out.is_relative_to(private.resolve()), 'private_output', 0, 1)
    out.mkdir(mode=0o700)
    bus = kernel / 'drivers/i2c/busses/i2c-qcom-geni.c'
    original = pinned(bus, '9667129f47bb9f8084e104f993835d28dafd93b0206e9561a81bf5c1f9670625')
    pinned(board,'5212c760db37f843365c8ba432421ed49d0a5a60432520e40ee09c0ee6db6ecb')
    cc = pinned(vendor/'include/linux/usb/typec/maxim/max77705.h',
                'ff2498061ddb20c1891cb9fe6611edde655c3e1cda8fa4446d0c876a476ff1c7').decode()
    dc = pinned(vendor/'drivers/battery/charger/pca9481_charger/pca9481_charger.h',
                '986363253eddc80886524a7c795110e6eed1932bc5ef5e7ba1d9b09e2c54e70f').decode()
    role = pinned(here.parent/'role.c',
                  '8bc475a37bfe92c3a4b2c77730ac5f293716c8ce2381c4a4856f96a80e703c1d').decode()
    fg = pinned(src/'kernel-modules/s22plus_max77705_telemetry_v2/telemetry_core.h',
                'e6ab76d07568c89e8ce84e0a09dfb35805a6b380768875a074f1175c192d43fe').decode()
    meter = (src/'mainline/s22plus_root_handoff_h0/resident/pc_service_power.c').read_text()
    path, = re.findall(r'^#define I2C_NODE "([^"]+)"', meter, re.M)
    def get(f, node, key, fmt='s'):
        return sp.check_output(['fdtget','-t',fmt,f,node,key], text=True,
                               stderr=sp.DEVNULL).strip()
    require(get(board,path,'compatible')=='qcom,geni-i2c' and get(board,path,'status')=='okay',
            'meter_node_enabled', 0, 1)
    raw = pinned(ap/'vboot/dtb','2cd64d43a4f6b89a7c5523f3ef73fbb84dcad92c6d857e649cd1f0baa7c0080e')
    overlay = ap/'dtbo/ovl10.dtb'
    pinned(overlay,'79eeb405f8eae4c31329183cee1a39dc9103234ed4676450869a8a023fe7429f')
    stock = out/'merged.dtb'
    (out/'base.dtb').write_bytes(raw[:struct.unpack_from('>I',raw,4)[0]])
    sp.run(['fdtoverlay','-i',out/'base.dtb','-o',stock,overlay],check=True)
    top = get(stock,'/__symbols__','max77705')
    direct = get(stock,'/__symbols__','pca9481_charger')
    require(top.rsplit('/',1)[0]==direct.rsplit('/',1)[0] and
            top.split('/')[-2]==path.split('/')[-1], 'shared_power_bus', 0, 1)
    caps = bytes(map(int,get(stock,top,'max77705,snkcap_data','bu').split()))
    n = caps[0]
    require(len(caps)==1+4*n,'sink_cap_bytes',len(caps),1+4*n)
    pdo = int.from_bytes(caps[1:5],'little')
    print('sink PDO count',n,'first fixed mV',((pdo>>10)&1023)*50,'mA',(pdo&1023)*10,
          'DRP',(pdo>>29)&1,'DRD',(pdo>>25)&1,'FRS',(pdo>>23)&3)
    # Only the private build sees bus selectors and the board path.
    regs = {k:int(v,16) for v,k in re.findall(r'read_byte\(fd, (0x\w+), \w+, &s->(\w+)\)',role)}
    defs = dict(TOP=int(get(stock,top,'reg','u')), DIRECT=int(get(stock,direct,'reg','u')),
                FG=literal(fg,'S22_FG_ADDRESS'), PORT=regs['bc'], CHARGER=regs['cnfg_00'],
                DC_ID=literal(dc,'PCA9481_REG_DEVICE_ID'), DC_EXPECT=literal(dc,'PCA9481_DEVICE_ID'),
                DC_STATE=literal(dc,'PCA9481_REG_DEVICE_3_STS'),
                DC_CONTROL=literal(dc,'PCA9481_REG_SC_CNTL_3'))
    require(defs['TOP']==literal(fg,'S22_PMIC_ADDRESS'),'top_match',0,1)
    require(len(set(defs[k] for k in ('TOP','PORT','FG','DIRECT','CHARGER')))==5,
            'distinct_targets',0,1)
    for dest,field in [('BC','BC_STATUS'),('CC0','CC_STATUS0'),('CC1','CC_STATUS1'),
                       ('PD0','PD_STATUS0'),('PD1','PD_STATUS1')]:
        defs[dest] = literal(cc,'REG_'+field)
    defs['G0Q_ID'] = int(re.search(r'id != (0x\w+)',fg)[1],16)
    for dest,reg in zip(('SOCREP','VCELL','CURRENT_REG'),
                        re.findall(r'read_word\(context, S22_FG_ADDRESS, (0x[\da-f]+)',fg), strict=True):
        defs[dest] = int(reg,16)
    (out/'bindings.h').write_text(f'#define FYG8_NODE "{path}"\n' +
        '#define CHG(x) (MAX77705_CHG_REG_BASE + MAX77705_CHG_REG_##x)\n' +
        ''.join(f'#define {k} {v}\n' for k,v in defs.items()))
    (out/bus.name).write_bytes(original)
    sp.run(['patch','--batch','-F0','-p1'],cwd=out,input=(here/'geni.patch').read_bytes(),check=True)
    for name in ('model.c','g0q_guard.h'):
        shutil.copyfile(here/name,out/name)
    (out/'Kbuild').write_text('obj-m := model.o\n')
    replay(outputs,out)
    extract(outputs.parent/'runs',out)
    rendered = (out/bus.name).read_text()
    require(rendered.count('.xfer = g0q_read_only,') == 1 and
            rendered.count('geni_i2c_xfer') == 1, 'geni_entry_bound', 0, 1)
    begin = rendered.index('#include "g0q_guard.h"')
    end = rendered.index('static void release_gpi_dma', begin)
    (out/'geni_entry.inc').write_text(rendered[begin:end])


if __name__=='__main__':
    if len(sys.argv)!=7:
        sys.exit('prepare.py PRIVATE_OUT LINUX_73 BOARD_DTB STOCK_AP VENDOR_KERNEL HISTORICAL_OUTPUTS')
    render(*(Path(v).resolve() for v in sys.argv[1:]))
