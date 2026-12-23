"""Host-only check of reply.inc against an independent reference.

The reference below is written from SAM/SPC/UFS field rules, not from the C.
Every one-byte mutation of twelve reply shapes, in all 41 header and sense
positions, and every pair of changes to the sense-key, ASC and status bytes
must give the same verdict in both. Native and, when available, ARM64."""
from pathlib import Path
import itertools
import shutil
import subprocess as sp
import sys
import tempfile

here = Path(__file__).resolve().parent
HARNESS = r'''
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
typedef uint8_t u8; typedef uint16_t u16; typedef uint32_t u32;
#define get_unaligned_be16(p) ((unsigned)((((const u8*)(p))[0]<<8)|((const u8*)(p))[1]))
#define get_unaligned_be32(p) ((u32)((((const u8*)(p))[0]<<24)|(((const u8*)(p))[1]<<16)|(((const u8*)(p))[2]<<8)|((const u8*)(p))[3]))
#include "reply.inc"
int main(void)
{
    u8 r[512];
    unsigned int expected;
    while (scanf("%u",&expected) == 1) {
        struct reply_info info;
        for (int i = 0; i < 512; i++) { unsigned v; if (scanf("%x",&v) != 1) return 1; r[i] = v; }
        int rc = scsi_reply(r,expected,&info);
        printf("%d %u %02x %02x %02x %02x\n",rc,info.hpb,info.code,info.key,info.asc,info.ascq);
    }
    return 0;
}
'''


def ref(r, expected):
    """Verdict: ok, again (retry), eio (device failure), proto (malformed)."""
    be16 = lambda o: r[o] << 8 | r[o+1]
    n, res = be16(10), int.from_bytes(r[12:16], 'big')
    resp, status, flags = r[6], r[7], r[1]
    if r[0] != 0x21 or r[8] or resp > 1 or flags & ~0x20 or res > expected:
        return 'proto'
    if bool(res) != bool(flags & 0x20) or n == 1 or n > 20:
        return 'proto'
    sense = b''
    if n:
        length = be16(32)
        if length + 2 != n:
            return 'proto'
        sense = bytes(r[34:34+length])
    key = None
    if sense:
        if sense[0] == 0x80:
            ok = (len(sense) == 18 and sense[1] == 0x10 and sense[2] == 1 and
                  sense[4] <= 2 and sense[5] <= 2 and (sense[4] or sense[5]))
            return 'ok' if ok and not resp and not status and not res else 'proto'
        if not 8 <= len(sense) <= 18 or len(sense) != 8 + sense[7]:
            return 'proto'
        if sense[0] & 0x7e == 0x70:
            if sense[7] < 6 or sense[2] & 0x10:
                return 'proto'
            key, asc = sense[2] & 15, sense[12]
        elif sense[0] in (0x72, 0x73):
            if sense[1] & 0xf0 or any(sense[4:7]):
                return 'proto'
            i = 8
            while i < len(sense):
                if len(sense) - i < 2 or sense[i+1] > len(sense) - i - 2:
                    return 'proto'
                i += 2 + sense[i+1]
            key, asc = sense[1], sense[2]
        else:
            return 'proto'
        if sense[0] in (0x71, 0xf1, 0x73):
            return 'eio'
    if status == 0:
        if resp or res:
            return 'proto'
        return 'eio' if key is not None and key > 1 else 'ok'
    if status == 2:
        if key is None:
            return 'proto'
        if key == 6 and asc in (0x29, 0x2a, 0x3f) and res in (0, expected):
            return 'again'
        return 'eio'
    return 'eio' if status in (0x08, 0x18, 0x28, 0x30, 0x40) else 'proto'


def reply(n=0, status=0, resp=0, flags=0, res=0, sense=b'', d9=0):
    r = bytearray(b'\xff'*512)
    r[0:12] = bytes([0x21,flags,0,0,0,0,resp,status,0,d9]) + n.to_bytes(2,'big')
    r[12:16] = res.to_bytes(4,'big')
    r[16:32] = bytes(16)
    if sense is not None and n:
        r[32:34] = len(sense).to_bytes(2,'big')
        r[34:34+len(sense)] = sense
    return r


def fixed(code=0x70, key=0, asc=0, ascq=0, extra=10):
    s = bytearray(8+extra)
    s[0], s[2], s[7] = code, key, extra
    if extra >= 6:
        s[12], s[13] = asc, ascq
    return bytes(s)


def hpb(a=1, i=0):
    return bytes([0x80,0x10,1,0,a,i,0x12,0x34])+bytes(10)


bases = [
    (reply(), 4096), (reply(2), 4096), (reply(20,sense=fixed()), 4096),
    (reply(20,sense=fixed(0xf0,1,0x17,1)), 4096), (reply(20,sense=hpb()), 4096),
    (reply(10,sense=bytes([0x72,1,0x5d,0,0,0,0,0])), 4096),
    (reply(20,2,1,0x20,4096,fixed(0x70,6,0x29,0)), 4096),
    (reply(12,2,0,0x20,32,bytes([0x72,6,0x2a,1,0,0,0,0])), 32),
    (reply(20,2,1,0x20,4096,fixed(0x70,3,0x11,0)), 4096),
    (reply(0,8,0,0x20,4096), 4096), (reply(20,0,0,0,0,fixed(0x71,3,0x11,0)), 4096),
    (reply(18,0,0,0,0,bytes([0x72,1,0,0,0,0,0,8,2,6,0,0,0,0,0,0])), 4096),
]


def cases():
    for base, expected in bases:
        yield bytes(base), expected
        for pos in range(41):
            for value in range(256):
                if value != base[pos]:
                    m = bytearray(base); m[pos] = value
                    yield bytes(m), expected
    # Pairs over status, response, key, ASC and ASCQ on an UA and a GOOD reply.
    for base, expected in (bases[6], bases[3]):
        for (p, q) in itertools.combinations((6,7,36,46,47,1,12),2):
            for a in (0,1,2,3,6,8,0x20,0x29,0x2a,0x3f,0xff):
                for b in (0,1,2,3,6,8,0x20,0x29,0x2a,0x3f,0xff):
                    m = bytearray(base); m[p], m[q] = a, b
                    yield bytes(m), expected


def run(binary, runner, rows):
    text = ''.join(f'{e} '+' '.join(f'{x:02x}' for x in r)+'\n' for r, e in rows)
    out = sp.run(runner+[binary], input=text, capture_output=True, text=True, check=True).stdout.split('\n')
    return [line.split() for line in out if line]


def main():
    rows = list(cases())
    names = {0:'ok', -11:'again', -5:'eio', -71:'proto'}
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        (t/'h.c').write_text(HARNESS)
        targets = [('native',['gcc'],[])]
        if shutil.which('aarch64-linux-gnu-gcc') and shutil.which('qemu-aarch64'):
            targets.append(('arm64',['aarch64-linux-gnu-gcc','-static'],['qemu-aarch64']))
        for label, cc, runner in targets:
            sp.run(cc+['-O1','-Wall','-Wextra','-Werror','-I',str(here),str(t/'h.c'),'-o',str(t/label)],check=True)
            got = run(str(t/label), runner, rows)
            kinds = {'ok':0,'again':0,'eio':0,'proto':0}
            assert len(got) == len(rows)
            for (r, e), g in zip(rows, got):
                want = ref(r, e)
                assert names[int(g[0])] == want, (label, g, want, r[:48].hex())
                if int(g[0]) == 0 and int(g[1]):
                    assert r[7] == 0 and r[34] == 0x80
                if int(g[0]) == 0:
                    # Accepted: GOOD, nothing short, nothing failed, key 0 or 1 at most.
                    assert r[7] == 0 and r[6] == 0 and not int.from_bytes(r[12:16],'big')
                    assert int(g[3],16) in (0,1,0xff)
                kinds[want] += 1
            print(label, len(rows), 'cases, same verdict as the reference', kinds)


main()
