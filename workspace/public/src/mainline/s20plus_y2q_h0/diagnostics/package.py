"""Host only. Reuse the exact SSH archive, board DT, loader and two-archive audit."""
import json
import os
from pathlib import Path
import shutil
import struct
import sys

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / "usb-ssh"))
import build_ssh as ssh
import build_uniloader_android as android
import prepare_uniloader_android as prep
from build_consolidated import local_adapter

os.umask(0o077)
private = ssh.loader.PRIVATE
reference = Path(os.environ["SSH"]).resolve(strict=True)
d = private/"analysis/s20plus-y2q-diagnostics-20261223"
c = d/"candidate"
origin = reference.parents[1]
assert __debug__ and d.resolve(strict=True) == d and reference != d
ssh.BASE = reference.with_name(ssh.BASE.name)
ssh.REF = ssh.BASE/"reference"
os.environ["TMPDIR"] = str(d/"tmp")
ssh.read(reference/"packaged/pair.json", "dc63c5dea9f9acc34a2662ad244907a88edbb729d849fe185fc9958f0f683b03")
ssh.read(reference/"candidate/initrd.gz", "c1f1a7810c45510fccf9e38ab981e50ede7065ae697179ef163cbe9d2a8309e4")
ssh.read(reference/"candidate/y2q-trial-data.h", "db20400f33ad8509b993b47a0db34214c7f3eb79c50c9904ba167c212d6972e9")


def ref(path):
    return origin/path.relative_to(private)


def package():
    for item in ("board.dtb", "kernel-inputs.json", "initrd.gz", "initramfs.list",
                 "build-id.h", "link.h", "y2q-trial-data.h"):
        shutil.copyfile(reference/"candidate"/item, c/item)
    for item in ("ramfs/init", "ramfs/dropbear"):
        (c/"ramfs").mkdir(exist_ok=True)
        shutil.copyfile(reference/"candidate"/item, c/item)
        (c/item).chmod(0o700)
    for item in ("link.env", "peer"):
        shutil.copyfile(reference/item, d/item)
    # Redirect only immutable input paths. All hash, size and output checks stay live.
    android.resident.BASE_BOOT = ref(android.resident.BASE_BOOT)
    prep.retained.ROLLBACK_AP = ref(prep.retained.ROLLBACK_AP)
    prep.prep.LZ4 = ref(prep.prep.LZ4)
    ssh.read(prep.prep.LZ4, prep.prep.LZ4_SHA256)

    def adapter(path, pin, changes, bindings):
        module = local_adapter(path, pin, changes, bindings)
        if path == Path(ssh.loader.__file__):
            for field in ("BENCH", "MODEL", "SOURCE"):
                setattr(module, field, ref(getattr(module, field)))
        return module

    import build_consolidated
    build_consolidated.local_adapter = adapter
    ssh.package(d)


def audit():
    checker = local_adapter(here.parent/"usb-ssh/audit.py",
        "c42936152ee401fa5e405347e05eaa1e459a144e9b1bc8ddf606b4a9e0293499", [
        ('d.parent == BASE.parent and d.name.startswith("s20plus-y2q-usb-ssh-")', 'd == destination'),
        ('d/"keys"', 'reference/"keys"'),
    ], dict(reference=reference, destination=d))
    report = checker.check(d)
    pair, base = [json.loads((x/"packaged/pair.json").read_bytes()) for x in (d, reference)]
    assert pair.keys() == base.keys() and pair["archives"]["rollback"] == base["archives"]["rollback"]
    assert all(pair[k] == base[k] for k in pair if k not in ("raw", "archives"))
    assert (c/"initrd.gz").read_bytes() == (reference/"candidate/initrd.gz").read_bytes()
    for which, runtime in (("board", 6356992), ("model", 6815744)):
        src, obj = ssh.paths(d, which)
        image = obj/"arch/arm64/boot/Image"
        assert struct.unpack_from("<3Q", image.read_bytes(), 8) == (0, runtime, 10)
        assert image.stat().st_size <= runtime
        assert ("y2q-diag stalled thermal" in image.read_bytes().decode("latin1")) == (which == "model")
        assert "install_readers" in (obj/"System.map").read_text()
        report[which] = dict(config=ssh.sha(obj/".config"), runtime=runtime, image=ssh.sha(image),
                             size=image.stat().st_size, map=ssh.sha(obj/"System.map"))
    (d/"audit.json").write_text(json.dumps(report, indent=2)+"\n")


if __name__ == "__main__":
    if sys.argv[1:] == ["package"]:
        package()
    else:
        assert sys.argv[1:] == ["audit"]
    audit()
