"""Exact S22+ endurance tuples for offline review and isolated VM execution.

No allowlist mutation, live admission, arbitrary catalog path or dispatch API.
A proposal is derived from bytes. Lookup uses the fixed repository catalog, never a proposal path.
"""
import hashlib
import re
import stat

from . import inspect_boards as boards, plan, wire
from s22plus_native_records_v3 import canonical, read, read_bytes

require = wire.require
HERE = plan.HERE
CATALOG = HERE / "endurance.json"
TARGET = "SM-S906N/g0q/FYG8"
SCHEMA = "s22plus-endurance-h0-v1"
COMMON = {"reg.ko": "g0q_wdt_lifecycle", "driver.ko": "gunyah_wdt"}
VM_GUARD = {
    "g0q_wdt_lifecycle": {"93780e3b79058babbddef3f9d1d84f5030c0e5b9b57be220862bf18423f70e71"},
    "gunyah_wdt": {"b98011c53c3628c2486c7b78c8479fb49f04ce2a053b360d600a5fb48db34fb9"},
}
REQUIRED = {
    "board": {**COMMON, "g0q_ml030.ko": "g0q_ml030", "pc-power/pc_service_power.ko": "pc_service_power",
              "g0q_dsi0_panel_off.ko": "g0q_dsi0_panel_off"},
    "vm": {**COMMON, "disk.ko": "virtio_blk", "fixture.ko": "pc_service_power"},
}
ROLES = {"board": ("init", "transport", "network/lease", "network/check_lease"),
         "vm": ("init", "transport", "station-fixture", "network/check_lease", "network/observe")}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def location(name, kind):
    require(kind in REQUIRED and re.fullmatch("[a-z][a-z0-9-]{0,54}", name), "invalid package")
    base = boards.b.ROOT / name
    path = base / ("build/board" if kind == "board" else "vm")
    require(path.resolve(strict=True) == path and path.is_dir(), "indirect package")
    return path


def members(entries, kind):
    seen, modules, files, names = {}, {}, {}, set()
    for entry in entries:
        name = entry["name"]
        require(name not in seen and "\0" not in name and all(
            x not in ("", ".", "..") for x in name.split("/")), "duplicate or noncanonical member")
        seen[name] = entry
        if not stat.S_ISREG(entry["mode"]):
            require(not name.endswith(".ko"), "non-file module")
            continue
        data = entry["data"]
        files[name] = sha(data)
        found = [(path, offset, obj) for path, raw in boards.inspect.expand(name, data)
                 for offset, obj in boards.inspect.elf_modules(raw)]
        if name.endswith(".ko") or found:
            require(name.endswith(".ko") and found == [(name, 0, data)], "missing or nested module")
            ids, unknown = boards.cycle.modinfo_names(data)
            require(len(ids) == 1 and not unknown and names.isdisjoint(ids), "module identity collision")
            names.update(ids)
            modules[name] = dict(name=next(iter(ids)), sha256=files[name])
    for name in seen:
        parts = name.split("/")
        for i in range(1, len(parts)):
            parent = "/".join(parts[:i])
            require(parent in seen and stat.S_ISDIR(seen[parent]["mode"]), "indirect archive parent")
    for path, module in REQUIRED[kind].items():
        require(path in modules and modules[path]["name"] == module, "wrong role")
        if path in COMMON:
            pins = VM_GUARD if kind == "vm" else boards.cycle.WATCHDOG_MODULES
            require(files[path] in pins[module], "watchdog changed")
    other = "board" if kind == "vm" else "vm"
    require(not ((REQUIRED[other].keys() - COMMON.keys()) & seen.keys()), "mixed VM and board")
    require("identity/client.key" not in seen and all(n in files for n in ROLES[kind]), "role missing")
    return modules, {n: files[n] for n in ROLES[kind]}, files


def describe(name, kind, *, case=None, inspect_ap=True):
    """Derive a full tuple. Metadata alone can never produce a match."""
    folder = location(name, kind)
    raw = read_bytes(folder / "build.json")
    info = read(folder / "build.json")
    require(raw == read_bytes(folder / "build.json") and info["target"] == TARGET and
            info["vm"] is (kind == "vm") and info["sealed"] is False and
            info["device_actions"] == 0 and info.get("authority", False) is False and
            info["kernel"] == boards.b.KERNEL_SHA, "wrong family")
    profile = "check" if kind == "board" and info["cpu"] == "lan180" else info["cpu"].removeprefix("soak12-")
    p = plan.Plan(profile)
    require(info["panel_window"] == p.seconds + 32 and
            (info["cpu"] == "lan180" or (info["cpu"] == "soak12-" + profile and
                                         info["wire"] == "S12-v2")), "duration or wire mismatch")
    archive = read_bytes(folder / "init.cpio.gz", maximum=128 << 20)
    require(sha(archive) == info["initramfs"], "archive changed")
    rows, _ = boards.inspect.initramfs_entries(archive)
    modules, roles, files = members(rows, kind)
    require(all(files[n] == v for n, v in info["components"].items()), "runtime drift")
    data = dict(kind=kind, profile=profile, seconds=p.seconds, cpu=info["cpu"], build=sha(raw),
                kernel=info["kernel"], dtb=info["board_dtb"], image=sha(archive),
                modules=modules, roles=roles)
    if kind == "vm":
        require(case == "normal" or (case == "silent" and profile == "check"), "wrong VM case")
        data["case"] = case
        require(info["dhcp_test"] is True and info["physical"] is False and
                info["seconds"] == p.seconds and info["profile"] == profile, "wrong VM")
    else:
        data["ap"] = sha(read_bytes(folder / "AP.tar.md5", maximum=128 << 20))
        if inspect_ap:
            receipt = boards.inspect_package(name, data["ap"])
            require(receipt["image"] == data["image"] and receipt["modules"] == len(modules)
                    and receipt["init"] == roles["init"], "package mismatch")
    return data


def catalog():
    doc = read(CATALOG)
    require(set(doc) == {"schema", "target", "packages"} and doc["schema"] == SCHEMA
            and doc["target"] == TARGET and doc["packages"], "wrong catalog")
    rows = doc["packages"]
    require(len({p["image"] for p in rows.values()}) == len(rows), "ambiguous image")
    return rows


def match(name, *, inspect_ap=True):
    expected = catalog()[name]
    observed = describe(name, expected["kind"], case=expected.get("case"), inspect_ap=inspect_ap)
    require(canonical(observed) == canonical(expected), "unregistered tuple")
    return observed
