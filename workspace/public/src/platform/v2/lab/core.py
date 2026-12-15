"""Finite, single-writer study owner. A started VM never gets another launch."""
import os
import secrets
from pathlib import Path

from . import machine, plan, evidence
from .files import (SCOPE, direct, fingerprint, label, load, lock, mkdir, publish,
                    put, read, require, sha, sync)

HALT = {"loss", "no_proof"}


def directory(home, name):
    return direct(home/"runs"/label(name))


def create(home, name, recipe):
    spec = plan.compile_study(recipe)
    require(machine.assets(home) == spec["versions"]["assets"], "wrong asset set")
    root = directory(home, name)
    sync(home.parent)
    root.parent.mkdir(mode=0o700, exist_ok=True)
    sync(home)
    mkdir(root)
    with lock(root):
        mkdir(root/"control")
        binary = machine.build(root/"init")
        require(plan.versions() == spec["versions"], "source drift during build")
        publish(root/"recipe.json", recipe)
        publish(root/"manifest.json", dict(SCOPE, name=name, study=spec, probe=binary,
                                            nonce=secrets.token_hex(16)))
    return root


def manifest(root):
    meta = read(root/"manifest.json")
    require(meta["name"] == root.name and all(meta[k] == v for k, v in SCOPE.items()) and
            fingerprint(meta["study"]) == fingerprint(plan.compile_study(read(root/"recipe.json"))),
            "campaign version or study changed")
    machine.checked(root/"init", meta["probe"])
    return meta


def paused(root, change=None):
    """Caller holds control lock. Pause finishes a unit. Cancel terminates a VM."""
    d = root/"control"
    events = sorted(d.glob("change-*.json"))
    state = "run"
    for i, path in enumerate(events):
        row = read(path)
        require(path.name == f"change-{i:04d}.json" and row["from"] == state and
                row["to"] in {"run", "pause", "cancel"} and state != "cancel" and
                state != row["to"], "control history changed")
        state = row["to"]
    if change and state != change:
        require(state != "cancel" and change in {"run", "pause", "cancel"}, "cancel is terminal")
        publish(d/f"change-{len(events):04d}.json", {"from": state, "to": change})
        state = change
    return state


def token(meta, head, idx):
    return fingerprint([meta["nonce"], head, idx])[:32]


def trace(folder):
    path = folder/"serial.log"
    if direct(path).stat().st_size == 0:
        return b""
    return load(path, limit=machine.SERIAL_BOUND)


def boot_result(root, meta, folder, step, key, head):
    intent, end = read(folder/"intent.json"), read(folder/"exit.json")
    binary = machine.checked(root/"init", meta["probe"])
    image = machine.initramfs(binary, plan.request(step, key))
    require(intent["previous"] == head and intent["token"] == key and intent["step"] == step["id"]
            and intent["image"] == sha(image) == sha(load(folder/"ram.cpio")) and
            type(intent["start"]) is int and intent["start"] > 0 and
            intent["until"] == intent["start"]+step["budget_s"]*10**9 and
            end["intent"] == fingerprint(intent), "wrong VM claim")
    data = trace(folder)
    require(end["serial"] == sha(data), "serial changed")
    value = evidence.interpret(step, key, data, end["terminal"], intent["start"], intent["until"])
    return dict(value, serial=end["serial"], intent=end["intent"], exit=fingerprint(end))


def derive(root, meta, idx, head, previous):
    step = meta["study"]["steps"][idx]
    folder = direct(root/f"step-{idx:02d}")
    if plan.selected(step, previous):
        result = boot_result(root, meta, folder, step, token(meta, head, idx), head)
    else:
        require(not any(os.path.lexists(folder/n) for n in
                        ("intent.json", "exit.json", "serial.log", "ram.cpio")), "launch on skipped branch")
        result = {"outcome": "skipped"}
    row = dict(previous=head, index=idx, step=step["id"], result=result)
    return dict(row, digest=fingerprint(row))


def replay(root, meta):
    previous, head, state = {}, fingerprint(meta), "READY"
    steps = meta["study"]["steps"]
    observed = sorted(root.glob("step-*"))
    require(len(observed) <= len(steps), "excess units")
    for i, folder in enumerate(observed):
        require(folder.name == f"step-{i:02d}" and direct(folder).is_dir() and state == "READY",
                "order or terminal boundary differs")
        if not (folder/"record.json").is_file():
            require(i+1 == len(observed), "gap in journal")
            return previous, head, "INTERRUPTED"
        expected = derive(root, meta, i, head, previous)
        require(fingerprint(read(folder/"record.json")) == fingerprint(expected), "result differs")
        head = expected["digest"]
        previous[expected["step"]] = expected["result"]
        if expected["result"]["outcome"] in HALT:
            state = "STOPPED"
    if len(previous) == len(steps) and state == "READY":
        state = "COMPLETE"
    return previous, head, state


def outcome(state, previous, head):
    return dict(SCOPE, state=state, digest=head, results=previous,
                boots=sum(r["outcome"] != "skipped" for r in previous.values()))


def status(root):
    meta = manifest(root)
    with lock(root/"control", wait=True):
        previous, head, state = replay(root, meta)
        control = paused(root)
    running = False
    try:
        with lock(root):
            pass
    except BlockingIOError:
        running = True
    view = "RUNNING" if running else state
    if not running and state == "READY" and control != "run":
        view = "PAUSED" if control == "pause" else "CANCELLED"
    return dict(outcome(view, previous, head), control=control)


def control(root, action):
    with lock(root/"control", wait=True):
        _, _, state = replay(root, manifest(root))
        require(state in ("READY", "INTERRUPTED"), "terminal campaign")
        paused(root, action)
    return status(root)


def execute(home, root, meta, idx, head, previous):
    step = meta["study"]["steps"][idx]
    folder = root/f"step-{idx:02d}"
    key = token(meta, head, idx)
    do_boot = plan.selected(step, previous)
    if do_boot:
        binary = machine.checked(root/"init", meta["probe"])
        ram = machine.initramfs(binary, plan.request(step, key))
        require(machine.assets(home) == meta["study"]["versions"]["assets"], "asset drift")
    with lock(root/"control", wait=True):
        if paused(root) != "run":
            return False
        require(plan.versions() == meta["study"]["versions"], "runtime changed")
        mkdir(folder)
        if do_boot:
            put(folder/"ram.cpio", ram)
            start = machine.clock()
            until = start + step["budget_s"]*10**9
            intent = dict(previous=head, token=key, step=step["id"], image=sha(ram), start=start, until=until)
            publish(folder/"intent.json", intent)
    if do_boot:
        def cancelled():
            with lock(root/"control", wait=True):
                return paused(root) == "cancel"
        terminal = machine.boot(home, folder, until, cancelled)
        publish(folder/"exit.json", dict(intent=fingerprint(intent), serial=sha(trace(folder)), terminal=terminal))
    with lock(root/"control", wait=True):
        row = derive(root, meta, idx, head, previous)
        publish(folder/"record.json", row)
    return True


def drive(home, root, action, units=None):
    require(action in ("start", "resume", "verify") and
            (units is None or type(units) is int and units > 0), "unknown action or limit")
    with lock(root):
        with lock(root/"control", wait=True):
            meta = manifest(root)
            previous, head, state = replay(root, meta)
            if action == "verify":
                require(state in ("STOPPED", "COMPLETE"), "incomplete run")
                return dict(outcome(state, previous, head), verified=True)
            require(state == "READY", "terminal or interrupted study cannot launch")
            if action == "resume":
                paused(root, "run")
        for _ in range(units or len(meta["study"]["steps"])):
            if not execute(home, root, meta, len(previous), head, previous):
                break
            previous, head, state = replay(root, meta)
            if state != "READY":
                return outcome(state, previous, head)
    return status(root)
