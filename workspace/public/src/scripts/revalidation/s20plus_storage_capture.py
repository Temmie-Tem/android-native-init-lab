"""Operator-run IYC2 stock census. No activation, partition writer or reset path."""
import hashlib
import os
from pathlib import Path
import re
import shlex
import struct
import sys
import uuid
import zlib

HEADER = struct.Struct('<8sIIIIQQQQ16sQIII')
BACKUP_WINDOW_BLOCKS = 32  # logical blocks immediately before the final header
HOST = '/sys/devices/platform/soc/1d84000.ufshc'
OUTPUT_ROOT = Path(__file__).resolve().parents[5]


class InvalidGPT(ValueError):
    """An invalid copy is a result on this LU. Transport errors stop the census."""


def check(ok, message):
    if not ok:
        raise ValueError(message)


def valid(ok, message):
    if not ok:
        raise InvalidGPT(message)


def header(raw, here, other):
    sig, rev, size, crc, reserved, cur, alt, lo, hi, guid, start, n, width, table_crc = HEADER.unpack_from(raw)
    valid(sig == b'EFI PART' and rev == 65536 and size == HEADER.size and not reserved, 'GPT format')
    valid(zlib.crc32(raw[:16] + bytes(4) + raw[20:size]) == crc, 'header CRC')
    valid((cur, alt) == (here, other) and 2 < lo <= hi < max(here, other) and any(guid), 'GPT bounds')
    valid(0 < n <= 128 and width == 128, 'unsupported entry geometry')
    return start, (lo, hi, guid, n, width, table_crc)


def inspect(disk, fetch):
    """fetch(label, spans) returns exactly the concatenated whole blocks, in order."""
    bs, total = disk['logical'], disk['blocks']
    last = total - 1
    spans = {}

    def take(label, ranges):
        for start, length in ranges:
            check(0 <= start < start + length <= total, 'disk bounds')
            for first, count in disk['parts'].values():
                check(start + length <= first or start >= first + count, 'read overlaps published partition')
        data = fetch(label, ranges)
        check(len(data) == bs * sum(n for _, n in ranges), 'short or excess metadata')
        spans[label] = dict(ranges=ranges, sha256=hashlib.sha256(data).hexdigest())
        return data

    heads = take('headers', [(0, 2), (last, 1)])
    a, fields = header(heads[bs:2*bs], 1, last)
    b, mirror = header(heads[2*bs:], last, 1)
    valid(fields == mirror, 'inconsistent GPT headers')
    lo, hi, _, n, width, crc = fields
    size = n * width
    blocks = (size + bs - 1) // bs
    # Bound the complete padded array, not a byte distance or a full-tail read.
    valid(a == 2 and a + blocks <= lo and hi < b and
          last - BACKUP_WINDOW_BLOCKS <= b and b + blocks <= last, 'array bounds')
    tables = take('arrays', [(a, blocks), (b, blocks)])
    p, q = tables[:size], tables[blocks*bs:blocks*bs+size]
    valid(zlib.crc32(p) == crc and zlib.crc32(q) == crc and p == q, 'array CRC or mirror')
    entries, free, guids, repeated = {}, [], set(), []
    for i in range(1, n+1):
        row = p[(i-1)*width:i*width]
        if not any(row):
            free.append(i)
            continue
        kind, uid, first, end, _, name = struct.unpack('<16s16sQQQ72s', row)
        valid(any(kind) and any(uid) and lo <= first <= end <= hi, 'invalid entry')
        if uid in guids:
            repeated.append(i)
        guids.add(uid)
        entries[i] = dict(name=name.decode('utf-16le').rstrip('\0'), first=first, last=end)
    ranges = sorted((e['first'], e['last']) for e in entries.values())
    valid(all(x[1] < y[0] for x, y in zip(ranges, ranges[1:])), 'entry overlap')
    for i, (first, count) in disk['parts'].items():
        check(i in entries and (entries[i]['first'], entries[i]['last']) ==
              (first, first + count - 1), 'kernel/GPT mismatch')
    return dict(spans=spans, usable=[lo, hi], slots=n, width=width, entries=entries, free=free,
                unpublished=sorted(entries.keys() - disk['parts'].keys()),
                repeated_guid_at=repeated, pmbr_ee=heads[510:512] == b'\x55\xaa' and heads[450] == 0xee)


# Android shell-v2, no PTY. No staging, temporary files, mount or key inspection.
PRE = r"""set -eu
B=/system/bin/toybox
test "$($B id -u)" = 0
test "$(/system/bin/getprop ro.product.model)" = SM-G986N
test "$(/system/bin/getprop ro.product.device)" = y2q
test "$(/system/bin/getprop ro.build.version.incremental)" = G986NKSS8IYC2
same() {
    id=$($B cat /proc/sys/kernel/random/boot_id)
    hash=$(printf %s "$id" | $B sha256sum)
    test "${hash%% *}" = BOOT_HASH
}
same
"""
INVENTORY = r"""
for x in HOST_PATH/host*/target*:0:0/*:0:0:*; do
    kind=$($B cat "$x/type")
    [ "$kind" = 0 ] || continue
    set -- "$x"/block/sd*
    test "$#" = 1
    p=$1
    test -d "$p"
    printf 'disk %s ' "$p"
    for f in dev size queue/logical_block_size queue/physical_block_size; do
        v=$($B cat "$p/$f")
        printf '%s ' "$v"
    done
    printf '\n'
    for u in "$p"/sd*[0-9]; do
        [ -f "$u/partition" ] || continue
        start=$($B cat "$u/start")
        size=$($B cat "$u/size")
        printf 'part %s %s %s\n' "${u##*/}" "$start" "$size"
    done
done
for l in /dev/block/by-name/*; do
    v=$($B readlink -f "$l")
    printf 'link %s %s\n' "${l##*/}" "$v"
done
for prop in ro.crypto.state ro.crypto.type ro.crypto.metadata.enabled; do
    value=$(/system/bin/getprop "$prop")
    printf 'prop %s=%s\n' "$prop" "$value"
done
while read -r id parent dev root mp rest; do
    [ "$mp" = /data ] || continue
    test "$root" = /
    case "$dev" in ''|*[!0-9:]*) exit 1;; esac
    src=$($B readlink -f "/sys/dev/block/$dev")
    case "$src" in
        /sys/devices/virtual/block/dm-[0-9]*)
            set -- "$src"/slaves/*
            test "$#" = 1
            backing=$($B readlink -f "$1");;
        *) backing=$src;;
    esac
    tail=${rest#* - }
    printf 'mounted %s %s %s %s\n' "$dev" "$src" "$backing" "${tail%% *}"
done </proc/self/mountinfo
$B stat -f -c 'stat %S %b %f %a %t' /data
same
""".replace('HOST_PATH', HOST)


def inventory(raw):
    disks, links, props, mounts, stats = {}, {}, {}, [], []
    for line in raw.decode().splitlines():
        tag, *v = line.split()
        if tag == 'disk':
            path, dev, sectors, logical, physical = v
            m = re.fullmatch(re.escape(HOST) + r'/host(\d+)/target\1:0:0/\1:0:0:([0-7])/block/(sd[a-h])', path)
            check(m and re.fullmatch(r'\d+:\d+', dev), 'unexpected UFS path')
            lun, name = int(m[2]), m[3]
            bs, phys, length = int(logical), int(physical), int(sectors)*512
            check(bs in (512, 4096) and phys >= bs and phys % bs == length % bs == 0
                  and 128*bs <= length < 2**42, 'unsupported block geometry')
            check(name not in disks and all(d['lun'] != lun and d['dev'] != dev for d in disks.values()),
                  'ambiguous disk')
            disks[name] = dict(path=path, dev=dev, lun=lun, logical=bs, physical=phys,
                               blocks=length//bs, parts={})
        elif tag == 'part':
            node, start, sectors = v
            check(re.fullmatch(r'sd[a-h][1-9]\d*', node), 'invalid partition')
            d, i = disks[node[:3]], int(node[3:])
            first, length = int(start)*512, int(sectors)*512
            check(i not in d['parts'] and first % d['logical'] == length % d['logical'] == 0
                  and 0 < first < first + length <= d['blocks']*d['logical'], 'partition geometry')
            d['parts'][i] = (first//d['logical'], length//d['logical'])
        elif tag == 'link':
            key, dest = v
            check(key not in links and dest.startswith('/dev/block/'), 'by-name map')
            links[key] = dest
        elif tag == 'prop':
            key, value = v[0].split('=', 1)
            check(len(v) == 1 and key not in props, 'crypto property')
            props[key] = value or None
        elif tag == 'mounted':
            mounts.append(v)
        elif tag == 'stat':
            stats.append(v)
        else:
            raise ValueError('unexpected inventory field')
    check({0, 1, 2, 3} <= {d['lun'] for d in disks.values()} and disks['sda']['lun'] == 0
          and all(d['parts'] for d in disks.values()), 'missing PIT LU or partition inventory')
    check(links.get('boot') == '/dev/block/sda23' and re.fullmatch(r'/dev/block/sda[1-9]\d*',
          links.get('userdata', '')), 'unexpected LU0 map')
    i = int(links['userdata'].removeprefix('/dev/block/sda'))
    first, count = disks['sda']['parts'][i]
    ((dev, source, backing, fs),), ((unit, total, free, avail, magic),) = mounts, stats
    check(re.fullmatch(r'\d+:\d+', dev) and backing == disks['sda']['path'] + f'/sda{i}'
          and (source == backing or re.fullmatch(r'/sys/devices/virtual/block/dm-\d+', source)),
          'unbound /data')
    unit, total, free, avail = map(int, (unit, total, free, avail))
    check({'f2fs':'f2f52010', 'ext4':'ef53'}.get(fs) == magic and 0 <= avail <= free <= total
          and 0 < unit*total <= count*disks['sda']['logical'], 'inconsistent /data')
    check(set(props) == {'ro.crypto.state', 'ro.crypto.type', 'ro.crypto.metadata.enabled'}, 'crypto fields')
    return dict(disks=disks, by_name=links, crypto=props,
                userdata=dict(index=i, first=first, blocks=count, source=source, dev=dev,
                              backing=backing, filesystem=fs,
                              total_bytes=unit*total, used_bytes=unit*(total-free), available_bytes=unit*avail))


def read_script(disk, ranges):
    # Only called with inventory-validated numeric fields, path and checked spans.
    path = disk['path']
    node = '/dev/block/' + path.rsplit('/', 1)[1]
    bs = disk['logical']
    major, minor = map(int, disk['dev'].split(':'))
    script = f"""
p={shlex.quote(path)}
d={shlex.quote(node)}
test ! -L "$d"
test -b "$d"
test "$($B readlink -f /sys/class/block/${{d##*/}})" = "$p"
test "$($B cat "$p/dev")" = {major}:{minor}
test "$($B cat "$p/size")" = {disk['blocks'] * bs // 512}
test "$($B cat "$p/queue/logical_block_size")" = {bs}
exec 3<"$d"
test "$($B stat -Lc %t:%T /proc/self/fd/0 <&3)" = {major:x}:{minor:x}
"""
    # A fresh open for each skip. Duplicating an fd would share its file offset.
    return ''.join(script + f'$B dd bs={bs} skip={start} count={n} status=none <&3\nexec 3<&-\n'
                   for start, n in ranges) + 'same\n'


def collect(run):
    result = inventory(run('inventory', INVENTORY, 65536))
    tables, errors = {}, {}
    for name, disk in result['disks'].items():
        def fetch(label, ranges):
            return run(name+'-'+label, read_script(disk, ranges), 32768)
        try:
            tables[name] = inspect(disk, fetch)
        except InvalidGPT as exc:
            errors[name] = str(exc)
    after = inventory(run('final', INVENTORY, 65536))
    check(after['disks'] == result['disks']
          and after['by_name'] == result['by_name'] and after['crypto'] == result['crypto']
          and all(after['userdata'][k] == v for k, v in result['userdata'].items()
                  if k not in ('used_bytes', 'available_bytes')),
          'inventory changed')
    for name, table in tables.items():
        result['disks'][name]['gpt'] = table
    if 'sda' in tables:
        entries = tables['sda']['entries']
        check([i for i, e in entries.items() if e['name'] == 'userdata'] ==
              [result['userdata']['index']], 'userdata name mismatch')
    return dict(result, unverified=errors)


def capture(prior):
    import s20plus_lean as lean
    lean._selected()
    root = lean.ROOT
    previous = lean.private_path(root, root/lean.RUNS/prior/'result.json')
    record = lean.read(previous)
    target = record['target']
    check(record['status'] == 'ANDROID_CLOSED_HEALTHY' and target['topology'] == lean.LANE
          and record['evidence'] == str(previous.parent.relative_to(root)), 'need closed identity reference')
    os.umask(0o077)
    with lean.lean_boot.session(root, lean.RUNS), lean._tool('ADB') as adb:
        def guard():
            check(not any(os.path.lexists(p) for p in (lean.OWNER, lean.CAMPAIGN_GUARD))
                  and lean._serial() == target['serial_sha256'], 'busy or changed target')
        guard()
        # The enrolled checkout owns exclusion. Keep captures beside this reader.
        store = lean.private_path(OUTPUT_ROOT, OUTPUT_ROOT/'workspace/private/runs', exists=False)
        store.mkdir(mode=0o700, exist_ok=True)
        folder = lean.private_path(OUTPUT_ROOT, store/('s20-gpt-'+uuid.uuid4().hex), exists=False)
        folder.mkdir(mode=0o700)
        print(folder.relative_to(OUTPUT_ROOT), flush=True)

        def health(label):
            sub = folder/label
            sub.mkdir(mode=0o700)
            return lean._android(sub, adb, target, guard)

        serial, boot, generation = health('before')
        check(re.fullmatch('[a-f0-9]{64}', boot), 'boot hash')

        def run(label, script, maximum):
            command = PRE.replace('BOOT_HASH', boot) + script
            return lean._read(adb, ['-s', serial, 'shell', '-T', 'su', '-c', shlex.quote(command)],
                              folder, label, guard, timeout=30, maximum=maximum)

        try:
            result = collect(run)
        finally:
            check(health('after') == (serial, boot, generation), 'health bracket changed')
        lean.publish(folder/'inventory.json', dict(result, boot_sha256=boot,
                     reader_sha256=lean.digest(Path(__file__).read_bytes())))
        check(not result['unverified'], 'incomplete GPT set')


if __name__ == '__main__':
    if len(sys.argv) != 3 or sys.argv[1] != '--capture' or not re.fullmatch('[0-9a-f]{32}', sys.argv[2]):
        sys.exit('For a separately authorized read use --capture CLOSED_S20_LEAN_RUN_DIRECTORY_NAME')
    try:
        capture(sys.argv[2])
    except Exception as error:
        sys.exit(f'Incomplete capture ({type(error).__name__}). Keep private evidence.')
