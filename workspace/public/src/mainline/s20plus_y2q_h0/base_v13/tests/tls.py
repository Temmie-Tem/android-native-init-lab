"""One short-lived, private TLS test origin shared by all isolated VMs."""
import hashlib
import subprocess as sp

def tls(p,add):
    d=p/'tmp/tls'
    if not d.is_dir():
        d.mkdir(mode=0o700)
        def openssl(*args):
            sp.run(['openssl',*args],cwd=d,stdout=sp.DEVNULL,stderr=sp.DEVNULL,check=True)
        # The isolated Debian mirror and guest clock are a dated snapshot.
        dates=('-not_before','20261223000000Z','-not_after','20261226000000Z')
        openssl('req','-new','-newkey','rsa:2048','-nodes','-x509',*dates,'-sha256',
                '-subj','/CN=CT2 VM CA','-addext','basicConstraints=critical,CA:TRUE',
                '-addext','keyUsage=critical,keyCertSign,cRLSign','-keyout','ca.key','-out','ca.pem')
        # The isolated Debian mirror and guest clock are a dated snapshot.
        dates=('-not_before','20261223000000Z','-not_after','20261226000000Z')
        openssl('req','-new','-newkey','rsa:2048','-nodes','-keyout','mirror.key','-out','mirror.req',
                '-subj','/CN=deb.debian.org')
        (d/'ext').write_text('subjectAltName=DNS:deb.debian.org\nextendedKeyUsage=serverAuth\nbasicConstraints=critical,CA:FALSE\n')
        openssl('x509','-req','-in','mirror.req','-CA','ca.pem','-CAkey','ca.key','-CAcreateserial',
                *dates,'-sha256','-extfile','ext','-out','mirror.pem')
        openssl('verify','-attime','1798110000','-CAfile','ca.pem','-verify_hostname','deb.debian.org','mirror.pem')
        (d/'ca.key').unlink()
    for name in ('mirror.pem','mirror.key'):
        add(name,(d/name).read_bytes(),0o600)
    exe=(p/'tmp/openssl').read_bytes()
    assert hashlib.sha256(exe).hexdigest()=='ef437d6d4088fb209e02d98d86c2f258f95bc68c0130ea358bbaca32b1462ab5'
    add('tls-server',exe,0o700)
    return (d/'ca.pem').read_bytes()
