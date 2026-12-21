"""Offline ELF closure of the BV21 embedded newc. Never consult host loader paths."""
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
import json
from pathlib import PurePosixPath
import stat

from s22plus_autonomous_inspect_v1 import initramfs_entries, unpack_boot
from s22plus_native_records_v3 import verify

LOADER = "/lib/ld-linux-aarch64.so.1"
STATION_LIB = "/run/net/lib"
DEFAULTS = ("/lib/aarch64-linux-gnu", "/usr/lib/aarch64-linux-gnu", "/lib", "/usr/lib")
LIMIT = 128 << 20
# Only public test identities, a simulated hardware coordinator, and
# addresses / hardware paths for the isolated virtio peers may differ.
VM_SLOTS = frozenset(("identity/client.crt", "identity/server.crt", "identity/server.key",
                      "identity/binding", "wifi.key", "hostkey", "init", "network/ssid",
                      "network/station.conf", "network/station", "network/lease", "l1.nft", "l1-time"))


def check(ok, message):
    if not ok:
        raise ValueError("BV21 layout: " + message)


def canonical(path):
    parts = path.split("/")
    check(parts[0] == "" and len(parts) > 1 and
          all(s not in ("", ".", "..") and "\0" not in s for s in parts[1:]), "unsafe path")
    return path


@dataclass(frozen=True)
class Object:
    kind: str
    interp: str | None
    needed: tuple
    soname: str | None


def parse_elf(data, path):
    from elftools.elf.elffile import ELFFile
    from elftools.common.exceptions import ELFError
    try:
        elf = ELFFile(BytesIO(data))
        kind = elf["e_type"]
        check(elf.elfclass == 64 and elf.little_endian and elf["e_machine"] == "EM_AARCH64" and
              kind in ("ET_REL", "ET_DYN", "ET_EXEC"), "non-ARM64 object " + path)
        interps, dynamics, needed, sonames = [], [], [], []
        for seg in elf.iter_segments():
            check(seg["p_offset"] + seg["p_filesz"] <= len(data), "truncated ELF " + path)
            if seg["p_type"] == "PT_INTERP":
                raw = seg.data()
                check(raw.endswith(b"\0") and raw.count(b"\0") == 1, "invalid interpreter " + path)
                interps.append(canonical(raw[:-1].decode("ascii")))
            if seg["p_type"] == "PT_DYNAMIC":
                dynamics.append(seg)
        check(len(interps) <= 1 and len(dynamics) <= 1, "duplicate ELF segment " + path)
        for dynamic in dynamics:
            for tag in dynamic.iter_tags():
                tag_type = tag.entry.d_tag
                check(tag_type not in ("DT_RPATH", "DT_RUNPATH", "DT_AUDIT", "DT_DEPAUDIT",
                                       "DT_FILTER", "DT_AUXILIARY"), "unsupported search rules " + path)
                if tag_type == "DT_NEEDED":
                    check(tag.needed and "/" not in tag.needed and "$" not in tag.needed,
                          "nonliteral dependency " + path)
                    needed.append(tag.needed)
                if tag_type == "DT_SONAME":
                    sonames.append(tag.soname)
        check(len(sonames) <= 1 and (kind != "ET_DYN" or dynamics), "invalid dynamic object " + path)
        check((kind == "ET_REL") == path.endswith(".ko") and
              (kind != "ET_REL" or not (interps or dynamics)), "unexpected relocatable " + path)
        return Object(kind, interps[0] if interps else None, tuple(needed),
                      sonames[0] if sonames else None)
    except (ELFError, UnicodeError, IndexError, KeyError) as exc:
        raise ValueError("BV21 layout: malformed ELF " + path) from exc


class Layout:
    def __init__(self, entries):
        self.files, self.objects = {}, {}
        for item in entries:
            name = canonical("/" + item["name"])
            check(name not in self.files, "duplicate " + name)
            self.files[name] = item
            if stat.S_ISREG(item["mode"]) and item["data"].startswith(b"\x7fELF"):
                self.objects[name] = parse_elf(item["data"], name)
        for path in self.files:
            parent = str(PurePosixPath(path).parent)
            if parent != "/":
                check(parent in self.files and stat.S_ISDIR(self.files[parent]["mode"]) and
                      self.files[parent]["mode"] & 0o111, "non-directory ancestor " + parent)
        check(not any(n in self.files for n in ("/etc/ld.so.cache", "/etc/ld.so.preload")),
              "unexpected loader override")

    def resolve(self, path, view):
        # The pinned archive has no directory symlinks. The WPA root only
        # inherits the network bind mount and its own synthesized loader link.
        seen = set()
        while True:
            canonical(path)
            check(path not in seen and len(seen) < 40, "symlink loop " + path)
            seen.add(path)
            if view == "wpa" and path == LOADER:
                path = "/run/net" + LOADER
                continue
            if view != "early" and path.startswith("/run/net/"):
                path = "/network/" + path[len("/run/net/"):]
            elif view == "wpa" or path.startswith(("/run/", "/dev/", "/proc/", "/sys/")):
                return None
            entry = self.files.get(path)
            if entry is None:
                return None
            if not stat.S_ISLNK(entry["mode"]):
                return path
            path = entry["data"].decode("ascii")

    def closure(self, root, view):
        search = () if view == "wpa" else DEFAULTS
        if view in ("station", "wpa"):
            search = (STATION_LIB,) + search
        seen = set()

        def visit(path):
            if path in seen:
                return
            seen.add(path)
            obj = self.objects[path]
            if obj.interp:
                ld = self.resolve(obj.interp, view)
                check(obj.interp == LOADER and ld in self.objects and
                      self.files[ld]["mode"] & 0o111 and self.objects[ld].kind == "ET_DYN" and
                      self.objects[ld].soname == LOADER.split("/")[-1] and not self.objects[ld].interp,
                      f"{view} {path} unresolved PT_INTERP {obj.interp}")
                visit(ld)
            for lib in obj.needed:
                for directory in search:
                    dep = self.resolve(directory + "/" + lib, view)
                    if dep is not None:
                        break
                check(dep in self.objects and self.objects[dep].kind == "ET_DYN" and
                      self.objects[dep].soname == lib and self.files[dep]["mode"] & 0o444,
                      f"{view} {path} unresolved DT_NEEDED {lib}")
                visit(dep)
        visit(root)
        return seen

    def audit(self):
        check({"/init", "/transport", "/l1-filter", "/l1-time", "/network/wpa_supplicant",
               "/network/iw", "/network/wpa_cli", "/usr/sbin/sshd", "/usr/lib/openssh/sshd-session",
               "/usr/lib/openssh/sshd-auth", "/network/check_lease", "/network/busybox"} <= self.objects.keys(),
              "missing expected ELF")
        station = self.files["/network/station"]["data"]
        check(b"export LD_LIBRARY_PATH=/run/net/lib\n" in station and
              b"chroot /run/wpa-root /run/net/wpa_supplicant " in station, "station view drift")
        check(self.objects["/l1-filter"].interp == LOADER, "wrong L1 interpreter")
        self.closure("/l1-filter", "early")
        roots = Counter()
        reached = set()
        for path,obj in self.objects.items():
            if obj.kind == "ET_REL":
                continue
            if path.startswith("/network/lib/"):
                views = ("station", "wpa")
            elif path == "/network/wpa_supplicant":
                views = ("wpa",)
            elif path.startswith("/network/"):
                views = ("station",)
            elif path.startswith("/usr/"):
                views = ("service",)
            else:
                views = ("early", "service")
            if not obj.soname:
                check(self.files[path]["mode"] & 0o111 and (obj.interp or not obj.needed),
                      "unlaunchable executable " + path)
            for view in views:
                roots[view] += 1
                reached.update(self.closure(path, view))
        for path,item in self.files.items():
            if stat.S_ISLNK(item["mode"]):
                check(self.resolve(path, "early") in self.objects, "dangling root link " + path)
        check(self.resolve(LOADER, "early")=="/network"+LOADER, "unexpected root loader")
        # Do not mask metadata, link targets or an ABI change in any
        # substituted VM slot. The ordered list is the archive order.
        shape = []
        for path,item in self.files.items():
            obj = self.objects.get(path)
            substitute = path[1:] in VM_SLOTS and stat.S_ISREG(item["mode"])
            shape.append((path,item["mode"],item["rdev"],vars(obj) if obj else None,
                          None if substitute else sha256(item["data"]).hexdigest()))
        layout=sha256(json.dumps(shape,sort_keys=True,separators=(",",":")).encode()).hexdigest()
        return dict(layout=layout,members=len(self.files),elf=len(self.objects),modules=sum(
            obj.kind=="ET_REL" for obj in self.objects.values()),resolved=len(reached),views=dict(roots))


def decode(raw):
    entries,segments = initramfs_entries(raw)
    check(len(segments)==1 and segments[0]["kind"]=="gzip" and
          segments[0]["consumed"]==len(raw) and
          segments[0]["segments"]==[dict(kind="newc",offset=0,members=len(entries))],
          "expected one gzip/newc")
    return entries


def final_ap(carrier, actual=None):
    """Check the archive inside the AP, not a directory or manifest projection."""
    if actual is None:
        actual = unpack_boot(verify(carrier["ap"],maximum=LIMIT).read_bytes())
    check(actual["image_sha256"]==carrier["boot"]["sha256"], "wrong BOOT")
    raw = verify(carrier["runtime_sources"]["initramfs"],maximum=LIMIT).read_bytes()
    check(actual["kernel"].count(raw)==1, "missing or ambiguous embedded archive")
    return dict(Layout(decode(raw)).audit(),archive=sha256(raw).hexdigest())


def match_vm(report, raw, expected):
    check(sha256(raw).hexdigest()==expected,"VM archive identity")
    check(dict(Layout(decode(raw)).audit(),archive=report["archive"])==report,
          "VM differs from final board layout")
    return expected
