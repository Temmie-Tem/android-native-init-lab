"""Public test vectors for an isolated VM. No provisioning or real keys."""
import datetime
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization as ser
from cryptography.hazmat.primitives.asymmetric import ec, ed25519
from cryptography.x509.oid import NameOID

SENTINEL = b"BASE-V2-H0-NOT-A-CREDENTIAL\n"


def fixtures(folder, virtual):
    folder.mkdir(mode=0o700)
    for name in ("binding","wifi.key"):
        (folder/name).write_bytes(("public H0 fixture "+name).encode().ljust(32,b"."))
    if not virtual:
        for name in ("client.crt","server.crt","server.key","host"):
            (folder/name).write_bytes(SENTINEL)
        return
    # Public scalars 1 and 2, not random key generation. Valid only as
    # disposable TLS inputs for the local station protocol exercise.
    for scalar,label in enumerate(("client","server"),1):
        key = ec.derive_private_key(scalar,ec.SECP256R1())
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,"Public H0 "+label)])
        utc = datetime.timezone.utc
        cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
                .public_key(key.public_key()).serial_number(scalar)
                .not_valid_before(datetime.datetime(2020,1,1,tzinfo=utc))
                .not_valid_after(datetime.datetime(2040,1,1,tzinfo=utc))
                .sign(key,hashes.SHA256()))
        (folder/(label+".crt")).write_bytes(cert.public_bytes(ser.Encoding.PEM))
        (folder/(label+".key")).write_bytes(key.private_bytes(
            ser.Encoding.PEM,ser.PrivateFormat.PKCS8,ser.NoEncryption()))
    (folder/"host").write_bytes(ed25519.Ed25519PrivateKey.from_private_bytes(bytes(32)).private_bytes(
        ser.Encoding.PEM,ser.PrivateFormat.OpenSSH,ser.NoEncryption()))


def scrub_board(ram):
    for name in ("network/ssid","network/station.conf"):
        ram[name]=(SENTINEL,*ram[name][1:])
    for name in ("identity/server.key","hostkey","identity/client.crt","identity/server.crt"):
        if ram[name][0]!=SENTINEL:
            raise ValueError("board must contain only H0 placeholders")
