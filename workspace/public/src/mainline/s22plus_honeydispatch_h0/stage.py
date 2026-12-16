"""Stage only tracked application sources, with no logs, artifacts or local env."""
import base64
import hashlib
from pathlib import Path
import subprocess
import sys
from vm import LAB, check, run

REF = 'c4a56bad0bae0bcd9484816acdbeef31eaa94d93'


def pack(data, name):
    dst = f"/run/{name}.tgz"
    return (f"base64 -d > {dst} <<'ENDTGZ'\n".encode() + base64.encodebytes(data)
            + f"ENDTGZ\necho '{hashlib.sha256(data).hexdigest()}  {dst}' | sha256sum -c -\n".encode())


if __name__ == "__main__":
    w = Path(sys.argv[1]).resolve()
    check(w)
    src = LAB.parent / "HoneyDispatch"
    app = subprocess.check_output(["git", "-C", src, "archive", "--format=tar.gz",
                                   REF, "run.py", "pyproject.toml", "deploy", "scripts", "tests", "honeypot"])
    script = b"set -e\ntest $(findmnt -n -o SOURCE /) = /dev/vda\n" + pack(app, "app")
    script += b"""mkdir /srv/HoneyDispatch
cd /srv/HoneyDispatch
tar xzf /run/app.tgz
python3 --version
unshare -n sh -ec 'ip link set lo up; exec runuser -u nobody -- python3 -B -m unittest discover -s tests'
"""
    sys.exit(run(Path(sys.argv[1]), script))
