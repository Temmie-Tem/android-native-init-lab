"""Compile finite questions against one VM target. The descriptor supplies no code."""
from .files import SOURCE, SCOPE, fingerprint, label, read, require, load, sha


REGISTRY = SOURCE / "targets/registry.json"
SERIAL_BOUND = 4 << 20


def limits(registry):
    """Cumulative time excludes time outside an emulator, such as an explicit pause."""
    classes = registry["classes"]
    require(set(classes) == {"short", "endurance"} and registry["boot_reserve_s"] == 30, "unknown timing class")
    for group in classes.values():
        require(set(group) == {"max_seconds", "max_boots", "max_total_s"}
                and all(type(n) is int and n > 0 for n in group.values())
                and group["max_boots"] <= 8
                and group["max_seconds"] + registry["boot_reserve_s"] <= group["max_total_s"] <= 43240,
                "invalid timing class")
    maximum = max(c["max_seconds"] for c in classes.values())
    require(512 + maximum*80 <= SERIAL_BOUND and maximum*1000 < 2**32, "guest counters or serial limit")
    return maximum


def versions():
    guest = SOURCE / "guest"
    header = sha(load(guest / "lab.h"))
    return dict(guard=fingerprint([header, sha(load(guest / "init.c")), limits(read(REGISTRY))]),
                workload=fingerprint([header, sha(load(guest / "work.c"))]),
                platform=fingerprint({p.relative_to(SOURCE).as_posix(): sha(load(p))
                                      for p in sorted(SOURCE.rglob("*.py"))}),
                assets=fingerprint(read(SOURCE / "targets/arm64-virt.json")))


def compile_study(recipe):
    registry = read(REGISTRY)
    limits(registry)
    keys = {"schema", "target", "question", "steps"}
    require(type(recipe) is dict and set(recipe) in (keys, keys | {"class"})
            and recipe["schema"] == "study-v2" and recipe["target"] == registry["target"] == "s22plus-fyg8-virt"
            and registry["domain"] == "H0_QEMU_ONLY" and registry["wire"] == "LAB2", "unsupported study or target")
    name = recipe.get("class", "short")
    require(type(name) is str and name in registry["classes"], "unknown class")
    bounds = registry["classes"][name]
    question, rows = recipe["question"], recipe["steps"]
    require(type(question) is str and 0 < len(question.strip()) <= 400 and
            type(rows) is list and 0 < len(rows) <= bounds["max_boots"], "empty or unbounded study")
    seen, budget = {}, 0
    for row in rows:
        keys = {"id", "workload", "seconds", "duty"}
        require(type(row) is dict and keys <= set(row) <= keys | {"when", "fixture"}, "unexpected step fields")
        name, kind = label(row["id"]), label(row["workload"])
        require(name not in seen and kind in registry["workloads"], "unknown workload or duplicate step")
        duration, duty = row["seconds"], row["duty"]
        require(type(duration) is int and 5 <= duration <= bounds["max_seconds"] and
                type(duty) is int and duty in (25, 75), "unsupported timing")
        fixture = row.get("fixture", "normal")
        require(fixture == "normal" or (fixture == "meter-silence" and duration == 5),
                "unknown or unbounded fault")
        if "when" in row:
            cond = row["when"]
            require(type(cond) is dict and "step" in cond and len(cond) == 2 and
                    label(cond["step"]) in seen, "unknown or forward condition")
            metric, = set(cond) - {"step"}
            left = seen[cond["step"]]
            if metric == "outcome":
                require(cond[metric] in ("observed", "meter_stop"), "unknown condition")
            else:
                require(metric in ("faster_than", "not_faster_than") and label(cond[metric]) in seen
                        and cond[metric] != cond["step"], "invalid comparison")
                right = seen[cond[metric]]
                require(left["workload"] == right["workload"] and left["seconds"] == right["seconds"] and
                        left["fixture"] == right["fixture"] == "normal", "incomparable inputs")
        workload = registry["workloads"][kind]
        cost = duration + registry["boot_reserve_s"]
        require(cost == duration + 30 and workload["id"] in (1, 2), "unrecognized guest envelope")
        budget += cost
        seen[name] = dict(row, fixture=fixture, budget_s=cost, codec=workload, serial_bytes=512+80*duration)
    require(budget <= bounds["max_total_s"], "study exceeds aggregate VM budget")
    return dict(SCOPE, timing=recipe.get("class", "short"), question=question, steps=list(seen.values()), budget_s=budget,
                target=recipe["target"], profile=registry["profile"], meter=registry["meter"],
                guard=registry["guard"], wire=registry["wire"], registry=fingerprint(registry),
                versions=versions(), recipe=fingerprint(recipe))


def selected(step, results):
    if "when" not in step:
        return True
    cond = step["when"]
    left = results[cond["step"]]
    if "outcome" in cond:
        return left["outcome"] == cond["outcome"]
    field, = set(cond) - {"step"}
    right = results[cond[field]]
    if (left["outcome"], right["outcome"]) != ("observed", "observed"):
        return False
    faster = left["blocks"]*right["elapsed_ms"] > right["blocks"]*left["elapsed_ms"]
    return faster if field == "faster_than" else not faster


def request(step, token):
    fields = [token, step["codec"]["id"], step["duty"], step["seconds"], int(step["fixture"] == "meter-silence")]
    return ("LAB2 " + " ".join(map(str, fields)) + "\n").encode("ascii")
