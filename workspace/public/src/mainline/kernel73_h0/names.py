"""Compare the two actual arm64 Image symbol name sets without outputting addresses."""
import struct
import re


def align(n):
    return (n+3)&~3


def names(data):
    # scripts/kallsyms.c write_src. Locate candidate counts and validate all
    # 256-symbol markers, table offsets and terminating NULs before decoding.
    for match in re.finditer(rb'..[\x01-\x03]\0',data,re.S):
        pos = match.start()
        if pos%4:
            continue
        n = struct.unpack_from('<I',data,pos)[0]
        start = i = pos+4
        offsets = []
        for k in range(n):
            if i>=len(data) or not 1<=data[i]<=127:
                break
            if k%256==0:
                offsets.append(i-start)
            i += 1+data[i]
        else:
            markers = struct.pack('<%dI'%len(offsets),*offsets)
            if not data.startswith(markers,align(i)):
                continue
            table = align(i)+len(markers)
            tokens = data[table:table+65536].split(b'\0')[:256]
            at = 0
            index = []
            for token in tokens:
                index.append(at)
                at += len(token)+1
            if not data.startswith(struct.pack('<256H',*index),align(table+at)):
                continue
            result = set()
            i = start
            for k in range(n):
                end = i+1+data[i]
                result.add(b''.join(tokens[c] for c in data[i+1:end])[1:].decode('ascii'))
                i = end
            if {'start_kernel','schedule','kallsyms_lookup_name'} <= result:
                return result
    raise ValueError('check=kallsyms value=unrecognized limit=validated')
