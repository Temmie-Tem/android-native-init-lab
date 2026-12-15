"""Single-writer, restartable, finite campaigns for immutable archived evidence only."""
from contextlib import contextmanager
import fcntl
import os
from pathlib import Path
import re

from . import archive, integration, studies
from .archive import HERE, identity, need, read, pin, cycle, canonical
from s22plus_native_records_v3 import publish, sync_dir

ROOT = cycle.ROOT / "workspace/private/outputs/s22plus-platform-h0-v1"
SCOPE = dict(authority=False, device_actions=0, stage="HOST_ANALYSIS_ONLY")


def version():
    """Bind recipe interpretation, actual proof readers and metric definitions."""
    from mainline.s22plus_root_handoff_h0 import panel_off, apt_wire, pc_service_hold
    from mainline.s22plus_wdt_h0.session import panel_power
    from mainline.s22plus_native_data_backup_h0 import receive_tls
    from mainline.s22plus_canary_h0 import max77705_route_record
    import s22plus_native_records_v3 as records
    readers = [archive.owner, cycle, archive.decode, archive.sustain, archive.service_metrics,
               archive.cpu_report, archive.idle_report, integration.workflow, integration.m4,
               integration.registry, integration.plan, panel_off, panel_power, apt_wire,
               pc_service_hold, receive_tls, max77705_route_record, records]
    files = [Path(m.__file__).absolute() for m in readers] + list(HERE.glob("*.py")) + [archive.REFERENCE, integration.registry.CATALOG]
    return {str(path.relative_to(cycle.ROOT)): pin(path)["sha256"] for path in sorted(set(files))}


def directory(name):
    need(isinstance(name, str) and re.fullmatch("[a-z][a-z0-9-]{0,47}", name), "invalid study directory")
    path = ROOT / name
    need(path.resolve() == path, "indirect campaign")
    return path


@contextmanager
def lock(path, wait=False):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
        yield
    finally:
        os.close(fd)


def create(name, source):
    compiled = studies.compile_plan(source)
    cohort = archive.cohort()
    record = dict(SCOPE, schema="s22plus-offline-campaign-v1", name=name, recipe=source,
                  compiled=identity(compiled), readers=version(), closures=[r["seal"] for r in cohort])
    folder = directory(name)
    ROOT.mkdir(mode=0o700, exist_ok=True)
    folder.mkdir(mode=0o700)
    sync_dir(ROOT)
    (folder / "control").mkdir(mode=0o700)
    publish(folder / "plan.json", record)
    return folder


def load(folder):
    plan = read(folder / "plan.json")
    need(plan["schema"] == "s22plus-offline-campaign-v1" and plan["name"] == folder.name and
         all(plan[k] == v for k, v in SCOPE.items()), "foreign campaign")
    compiled = studies.compile_plan(plan["recipe"])
    need(plan["readers"] == version() and plan["compiled"] == identity(compiled),
         "reader or plan drift, preserve this campaign and use a new name")
    return plan, compiled


def control_locked(folder, action=None):
    """Caller holds the control lock across admission or final publication."""
    directory = folder / "control"
    rows = sorted(directory.glob("event-*.json"))
    paused = False
    for i, path in enumerate(rows):
        value = read(path)
        paused = not paused
        need(path.name == f"event-{i:06d}.json" and value == {"seq": i, "paused": paused}, "torn control")
    if action is not None:
        need(action in ("resume", "stop"), "unknown action")
        desired = action == "stop"
        if paused != desired:
            publish(directory / f"event-{len(rows):06d}.json", dict(seq=len(rows), paused=desired))
        paused = desired
    return paused


def control(folder):
    with lock(folder / "control", wait=True):
        return control_locked(folder)


def units(cases, plan):
    for case in cases:
        yield "record", case["index"], case
    for item in plan:
        yield "study", item["id"], item
    for name, entry in integration.registry.catalog().items():
        if entry["kind"] == "board":
            yield "compatibility", name, name
    yield "report", "final", None


def checkpoints(folder, record, jobs):
    rows, head = [], identity(record)
    for i, path in enumerate(sorted(folder.glob("unit-*.json"))):
        need(i < len(jobs) and path.name == f"unit-{i:06d}.json", "checkpoint gap")
        row = read(path)
        kind, key, _ = jobs[i]
        need(set(row) == {"kind", "key", "previous", "result", "digest"} and
             row["kind"] == kind and row["key"] == key and row["previous"] == head and
             row["digest"] == identity([head, kind, key, row["result"]]), "checkpoint mismatch")
        head = row["digest"]
        rows.append(row)
    return rows


def snapshot(folder):
    record, plan = load(folder)
    cases = archive.cohort()
    need([c["seal"] for c in cases] == record["closures"], "cohort changed")
    jobs = list(units(cases, plan))
    return record, plan, jobs, checkpoints(folder, record, jobs)


def status(name):
    folder = directory(name)
    _, _, jobs, rows = snapshot(folder)
    done = len(rows)
    if done == len(jobs):
        state = "RECORDED"
    else:
        state = "STOP_REQUESTED" if control(folder) else "CHECKPOINT"
        try:
            with lock(folder):
                pass
        except BlockingIOError:
            if state != "STOP_REQUESTED":
                state = "RUNNING"
    return dict(SCOPE, name=name, state=state, completed=done, total=len(jobs),
                record_digest=rows[-1]["digest"] if rows else None,
                next_unit=jobs[done][:2] if done < len(jobs) else None, recorded_only=True)


def stop(name):
    folder = directory(name)
    with lock(folder / "control", wait=True):
        _, _, jobs, rows = snapshot(folder)
        if len(rows) < len(jobs):
            control_locked(folder, "stop")
    return status(name)


def derive(kind, value, plan, runs, results, screens):
    if kind == "record":
        return archive.resolve(value)
    if kind == "study":
        return studies.evaluate(value, runs, results)
    if kind == "compatibility":
        return integration.screen(value)
    need(kind == "report", "unknown unit")
    return dict(SCOPE, **studies.report(runs, results), compatibility=screens,
                questions=studies.questions(plan, results), physical_queue="HELD")


def drive(name, action, limit=None):
    """Re-derive the committed prefix on resume before publishing new results."""
    need(action in ("start", "resume", "verify") and
         (limit is None or type(limit) is int and limit > 0), "invalid host action")
    folder = directory(name)
    with lock(folder):
        with lock(folder / "control", wait=True):
            record, plan, jobs, saved = snapshot(folder)
            replay = action == "verify"
            need(not replay or len(saved) == len(jobs), "cannot verify an incomplete campaign")
            if action == "resume" and len(saved) < len(jobs):
                control_locked(folder, "resume")
        head, runs, outcomes, screens = identity(record), [], {}, {}
        for i, (kind, key, value) in enumerate(jobs):
            if not replay and (control(folder) or limit is not None and i >= len(saved)+limit):
                break
            result = derive(kind, value, plan, runs, outcomes, screens)
            row = dict(kind=kind, key=key, previous=head, result=result, digest=identity([head, kind, key, result]))
            if i < len(saved):
                need(canonical(row) == canonical(saved[i]), "replay disagreement")
            else:
                need(not replay and record["readers"] == version(), "unbound publication")
                with lock(folder / "control", wait=True):
                    if control_locked(folder):
                        break
                    publish(folder / f"unit-{i:06d}.json", row)
            head = row["digest"]
            if kind == "record":
                runs.append(result)
            elif kind == "study":
                outcomes[key] = result
            elif kind == "compatibility":
                screens[key] = result
            else:
                return dict(SCOPE, state="VERIFIED" if replay else "COMPLETE", name=name,
                            completed=i+1, digest=head, report=result)
    return status(name)
