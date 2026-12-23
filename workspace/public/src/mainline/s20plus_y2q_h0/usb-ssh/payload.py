"""Build only from retained, already authenticated y2q Debian arm64 inputs."""
import hashlib
import json
from pathlib import Path
import re
import subprocess as sp
import tempfile

CATALOG = "a76a77bd4effc3eca1882d8e8be1d55cd7c9b76300e1e541b4413e06c18afd52"
BB = "4d60ab3f5a59ebb2ca863f2f514e6924401b581e9b64f602665c008177626651"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def closure(root):
    # Resolve just the server's ELF closure. Never execute package hooks and
    # never follow a symlink outside the retained input tree.
    def one(name):
        if not re.fullmatch(r"[\w.+-]+", name):
            raise ValueError("invalid ELF dependency")
        paths = {p.resolve(strict=True) for p in root.rglob(name) if p.is_file()}
        if not paths or any(not p.is_relative_to(root) for p in paths):
            raise ValueError("missing or external arm64 input " + name)
        if len({digest(p) for p in paths}) != 1:
            raise ValueError("ambiguous input " + name)
        return sorted(paths)[0]

    files = {}
    todo = ["dropbear", "ld-linux-aarch64.so.1"]
    while todo:
        name = todo.pop()
        if name in files:
            continue
        path = one(name)
        raw = path.read_bytes()
        if raw[:6] != b"\x7fELF\x02\x01" or raw[18:20] != b"\xb7\x00":
            raise ValueError("expected little-endian arm64 ELF")
        dyn = sp.check_output(["aarch64-linux-gnu-readelf", "-d", path], text=True)
        todo.extend(re.findall(r"\(NEEDED\).*?\[([^]]+)\]", dyn))
        files[name] = path
    interp = sp.check_output(["aarch64-linux-gnu-readelf", "-l", files["dropbear"]])
    if b"/lib/ld-linux-aarch64.so.1]" not in interp:
        raise ValueError("unexpected server interpreter")
    return files, one("dropbearconvert"), one("dropbearkey")


def ramdisk(d, archive):
    c, keys = d/"candidate", d/"keys"
    retained = d.parent / "s20plus-y2q-host-research-20261127/debian"
    if not retained.is_dir() or not retained.resolve().is_relative_to(d.parent):
        raise ValueError("retained y2q Debian arm64 fixture missing in this worktree")
    busybox = d.parent / "s20plus-y2q-fdt-d0-20261123/busybox"
    assert digest(busybox) == BB
    meta = json.loads((c/"kernel-inputs.json").read_text())
    assert digest(c/"ramfs/init") == meta["init_elf"]
    with tempfile.TemporaryDirectory(dir=d/"tmp") as tmp:
        root = Path(tmp)
        manifest = retained / "catalog.json"
        if digest(manifest) != CATALOG:
            raise ValueError("changed retained y2q package catalog")
        catalog = json.loads(manifest.read_bytes())["packages"]
        packages = {}
        for pkg, record in sorted(catalog.items()):
            deb = retained / (pkg + ".deb")
            if not deb.resolve().is_relative_to(retained) or digest(deb) != record["SHA256"]:
                raise ValueError("changed retained y2q package")
            if record["Architecture"] != "arm64":
                raise ValueError("wrong package architecture")
            packages[pkg] = record["SHA256"]
            sp.run(["dpkg-deb", "-x", deb, root], check=True)
        (d/"package-inputs.json").write_text(json.dumps(packages, indent=2)+"\n")
        files, convert, key = closure(root)
        libs = c/"ramfs/lib"
        libs.mkdir(exist_ok=True)
        for name, path in files.items():
            out = c/"ramfs/dropbear" if name == "dropbear" else libs/name
            out.write_bytes(path.read_bytes())
            out.chmod(0o700)
        def arm(tool, *args):
            return sp.run(["timeout", "-k", "2", "10", "qemu-aarch64", libs/"ld-linux-aarch64.so.1",
                           "--library-path", libs, tool, *args], check=True, capture_output=True).stdout
        host = keys/"host.dropbear"
        if not host.exists():
            arm(convert, "openssh", "dropbear", keys/"host.openssh", host)
        host.chmod(0o600)
        public, = [line.split()[:2] for line in arm(key, "-y", "-f", host).splitlines()
                   if line.startswith(b"ssh-ed25519 ")]
        assert public == (keys/"host.openssh.pub").read_bytes().split()[:2]
        assert (keys/"known_hosts").read_bytes().split() == [b"y2q-ram", *public]
        client = sp.check_output(["ssh-keygen", "-y", "-f", keys/"client"]).split()[:2]
        assert client[0] == b"ssh-ed25519" and client != public
        assert client == (keys/"client.pub").read_bytes().split()
    for path in keys.iterdir():
        assert path.stat().st_mode & 0o777 == 0o600
    rows = ["dir . 0755 0 0"] + ["dir /" + n + " 0755 0 0" for n in ("config", "dev", "sys", "proc", "run", "bin",
                                                   "lib", "etc", "home", "home/lab")]
    rows += ["nod /dev/console 0600 0 0 c 5 1", "dir /home/lab/.ssh 0750 0 1000",
             f"file /init {c}/ramfs/init 0755 0 0", f"file /bin/dropbear {c}/ramfs/dropbear 0700 0 0",
             f"file /bin/busybox {busybox} 0755 0 0", f"file /etc/host {host} 0600 0 0",
             f"file /home/lab/.ssh/authorized_keys {keys}/client.pub 0640 0 1000"]
    for name in sorted(files.keys() - {"dropbear"}):
        rows.append(f"file /lib/{name} {libs/name} 0755 0 0")
    for name in "sh cat dmesg head wc grep id uptime ls stat".split():
        rows.append(f"slink /bin/{name} busybox 0777 0 0")
    for name, data in {
        "passwd": "root:*:0:0:root:/:/bin/false\nlab:x:1000:1000:lab:/home/lab:/bin/sh\n",
        "group": "root:x:0:\nlab:x:1000:\n", "shells": "/bin/sh\n",
        "nsswitch.conf": "passwd: files\ngroup: files\nhosts: files\n",
    }.items():
        path = c/"ramfs"/name
        path.write_text(data)
        rows.append(f"file /etc/{name} {path} 0644 0 0")
    manifest = c/"initramfs.list"
    manifest.write_text("\n".join(rows)+"\n")
    data = archive(manifest)
    if len(data) > 4 << 20:
        raise ValueError("exceeds USB SSH ramdisk envelope")
    (c/"initrd.gz").write_bytes(data)
    meta["initrd"] = digest(c/"initrd.gz")
    (c/"kernel-inputs.json").write_text(json.dumps(meta, indent=2)+"\n")
