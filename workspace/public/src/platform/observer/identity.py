"""Ephemeral VM credentials. Separate issuers, ALPN and pins for each role."""
from datetime import datetime, timedelta, timezone
import ssl
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID
from common import ROLES, sha, require, put


def pair(directory, role):
    require(role in ROLES, 'unknown role')
    pem = serialization.Encoding.PEM
    def issue(name):
        key = ec.generate_private_key(ec.SECP256R1())
        who = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)])
        now = datetime.now(timezone.utc)
        cert = (x509.CertificateBuilder().subject_name(who).issuer_name(who)
                .public_key(key.public_key()).serial_number(x509.random_serial_number())
                .not_valid_before(now-timedelta(days=1)).not_valid_after(now+timedelta(days=1))
                .add_extension(x509.SubjectAlternativeName([x509.DNSName(name)]), False)
                .sign(key, hashes.SHA256()))
        return (cert.public_bytes(pem), key.private_bytes(pem, serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption()), sha(cert.public_bytes(serialization.Encoding.DER)))
    server, sk, server_pin = issue('host.'+role+'.invalid')
    guest, gk, guest_pin = issue('guest.'+role+'.invalid')
    certfile = directory / role
    put(certfile, server + sk)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ctx.maximum_version = ssl.TLSVersion.TLSv1_3
    ctx.num_tickets = 0
    ctx.set_alpn_protocols(['lab1-'+role])
    ctx.load_cert_chain(certfile)
    certfile.unlink()
    ctx.load_verify_locations(cadata=guest.decode())
    ctx.verify_flags |= ssl.VERIFY_X509_PARTIAL_CHAIN
    ctx.verify_mode = ssl.CERT_REQUIRED
    material = dict(Cert=guest.decode(), Key=gk.decode(), CA=server.decode(), Pin=server_pin)
    return ctx, guest_pin, material
