"""Verify stable signature, published checksum and retained build inputs, offline."""
from pathlib import Path
import hashlib
import os
import re
import subprocess as sp
import tarfile

K, D, L = [Path(os.environ[k]) for k in ('K','D','L')]
auth = D/'auth'
xz = K/'linux-7.3.11.tar.xz'
fingerprint = '647F28654894E3BD457199BE38DBBDC86092693E'
expected = '8113b22d40f3b971283e134e5c666b3ad7f3874d9c1e9bbc0356ca3ff6cfc65e'


def match(key, value, want):
    if value != want:
        raise ValueError(f'check={key} value={value} limit={want}')


with xz.open('rb') as f:
    match('xz_SHA256',hashlib.file_digest(f,'sha256').hexdigest(),expected)
rows = (auth/'sha256sums.asc').read_text()
match('checksum_list',re.findall(r'^([0-9a-f]+) +linux-7\.3\.11\.tar\.xz$',rows,re.M),[expected])
latest = max(map(int,re.findall(r' linux-7\.3\.(\d+)\.tar\.xz$',rows,re.M)))
match('retained_index_7.3',latest,11)
with sp.Popen(['xz','-dc',xz],stdout=sp.PIPE) as raw:
    status = sp.check_output(['gpgv','--keyring',auth/'stable.gpg','--status-fd','1',
                              auth/'linux-7.3.11.tar.sign','-'],stdin=raw.stdout,text=True)
    match('xz',raw.wait(),0)
    match('VALIDSIG',re.findall(r'VALIDSIG (\w+) ',status),[fingerprint])
paths = set()
with tarfile.open(xz,mode='r|xz') as ar:
    for row in ar:
        name = Path(row.name).relative_to(L.name)
        p = L/name
        if row.issym():
            match(str(name),os.readlink(p),row.linkname)
        elif row.isdir():
            match(str(name),p.is_dir() and not p.is_symlink(),True)
        else:
            match(str(name),p.is_file() and not p.is_symlink(),True)
            with p.open('rb') as f:
                match(str(name),hashlib.file_digest(f,'sha256').hexdigest(),
                      hashlib.sha256(ar.extractfile(row).read()).hexdigest())
        paths.add(name)
extras = set(p.relative_to(L) for p in L.rglob('*'))-paths
match('extra_source_files',len(extras),0)
print('Verified',xz.name,expected,fingerprint,len(paths),'members')
