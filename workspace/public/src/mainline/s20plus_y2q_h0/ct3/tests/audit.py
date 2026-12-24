"""Keep CT2 rollback, DT, credentials, ELF and 417 handoff checks for CT3."""
from pathlib import Path

src=Path(__file__).resolve().parents[1]
ct1=src.parent/'ct1'
code=(ct1/'tests/audit.py').read_text()
for file in ('ct1.py','ct1.service'):
    original=f"(src/'{file}')"
    assert code.count(original)==1
    code=code.replace(original,f"(ct1/'{file}')")
marker="print('CT1 separation"
assert code.count(marker)==1
code=code.replace(marker,"exec(extra)\n"+marker)
extra="""
old=d.parent/'s20plus-y2q-ct2-20261224'
prior=json.loads((old/'packaged/pair.json').read_text())
for item in (prior,pair):
    assert item["archives"]["rollback"]["ap"].pop("path")
assert prior['nonce']!=pair['nonce'] and prior['archives']['rollback']==pair['archives']['rollback']
assert r.sha(d/'obj-board/arch/arm64/boot/Image')=='e7c0dbe18fa254a20980e87cfd47672002ff373adcbb5955364445983206bb65'
assert r.sha(d/'obj-model/arch/arm64/boot/Image')=='18814d5771ac02374b33c131be931603ff52b74c3542ea559d1917e8a5fce4ac'
def root(path):
    return dict(read(sp.check_output(['zstd','-dc',path])))
prev=root(d/'ct2.zst')
assert root(d/'test.zst')==rows
from identity import compare
compare(base,old,d,prev,rows)
assert rows['seed/ct-step'][0]==(src/'ct-step').read_bytes()
assert 'seed/ct2-web.deb' not in rows
for path in ('keeper','usr/bin/lease','usr/bin/stage','usr/bin/station','etc/station.conf','etc/systemd/system/ct1.service'):
    assert rows[path]==prev[path],path
for path in prev:
    if 'firmware/' in path:
        assert rows[path]==prev[path]
for unit in ('honey-app','honey-proxy','systemd-journald'):
    name=unit+'.service'
    assert rows['seed/etc/systemd/system/'+name][0]==(src/name).read_bytes()
assert not any('canary.seed' in path or 'collector.py' in path for path in rows)
for name in ('canary','config'):
    module=rows['seed/opt/honeydispatch/honeypot/'+name+'.py'][0]
    assert b'DEFAULT_CANARY_SEED = ""' in module
assert rows['usr/bin/outage'][0]==(src/'outage').read_bytes()
assert rows['usr/bin/net'][0]==prev['usr/bin/net'][0].replace(b'8080',b'18080')
assert rows['seed/observe.py'][0]==(src/'observe.py').read_bytes()
assert rows['seed/etc/lab-peer'][0]==rows['etc/lan-pc'][0]
assert not any(k in rows for k in ['tls-server','mirror.key','mirror.pem','seed/fixture','timing'])
certdir='seed/etc/ssl/certs/'
bundle=certdir+'ca-certificates.crt'
assert rows[bundle]==prev[bundle] and b'CAInfo' not in rows['seed/etc/apt/apt.conf'][0]
assert b'SSL_CTX_set_default_verify_paths' in prev['seed/usr/lib/apt/methods/http'][0]
assert all(rows[path]==prev[path] for path in prev if path.startswith('seed/usr/lib/ssl/'))
for key,dest in [('cert.pem','certs/ca-certificates.crt'),('certs','certs'),('openssl.cnf','openssl.cnf')]:
    rec=rows['seed/usr/lib/ssl/'+key]
    assert rec[:2]==(('/etc/ssl/'+dest).encode(),0o120777)
anchors=[k for k in rows if k.startswith(certdir) and k.endswith('.pem')]
hashlinks=[k for k in rows if re.fullmatch(certdir+r'[a-f0-9]{8}[.][0-9]+',k)]
assert len(anchors)==len(hashlinks)==rows[bundle][0].count(b'BEGIN CERTIFICATE')==150
assert {certdir+rows[k][0].decode() for k in hashlinks}==set(anchors)
for k in hashlinks:
    cert=rows[certdir+rows[k][0].decode()][0]
    assert cert in prev[bundle][0]
    assert sp.check_output(['openssl','x509','-subject_hash','-noout'],input=cert).strip()==Path(k).stem.encode()
assert b'ip saddr $peer ip daddr $phone tcp dport 18080 dnat to $inside' in rows['usr/bin/net'][0]
for k in ('host.openssh','client','ct-host','ct-operator'):
    assert (old/'keys'/k).read_bytes()!=(d/'keys'/k).read_bytes()
print('CT3 pinned kernels, roots, rollback, default OpenSSL paths, anchor set and PC scope passed')
"""
exec(compile(code,str(ct1/'tests/audit.py'),'exec'))
