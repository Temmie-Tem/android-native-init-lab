"""Emit unreviewed H0 proposals from a clean committed source closure."""
from pathlib import Path
import os
import subprocess
import sys

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[1]
ROOT = SRC.parents[2]
sys.path[:0] = [str(SRC), str(SRC/"scripts/revalidation"), str(SRC/"scripts/host_tools")]
import s22plus_approved_terminal_persistent_v1 as worker
import s22plus_approved_terminal_tasks_v1 as backend
import s22plus_mainline_m4_v1 as m4
import s22plus_mainline_task_v1 as tasks
import s22plus_v2_attended_registry as reg
from s22plus_native_records_v3 import pin, read, verify, require, publish, private_path


def git(*args, data=None):
    return subprocess.run(["git", *args], cwd=ROOT, input=data, stdout=subprocess.PIPE, check=True).stdout


def sources():
    version = m4.SOAK[reg.SOAK_ID]
    image = m4.image_for(ROOT, version)
    manifest = m4.binding(ROOT, image, artifact_bytes=True)
    require(manifest == tasks.profile.image_binding(image, artifact_bytes=True)
            and not tasks.session_image(image) and tasks.task_seconds(image,tasks.profile)==46500
            and tasks.needs_properties(dict(N=image)) and tasks.profile.timed_return(image)
            and m4.watchdog_minutes(version)==720, "not the attended SK02 path")
    service = tasks.source_pins(ROOT, image=image)
    terminal = [pin(p) for p in backend.review_sources(ROOT)]
    workers = [pin(ROOT/n) for n in sorted((worker.WORKER, worker.POLICY))]
    names = {p["path"] for p in service}
    shared = {str(Path(p["path"]).relative_to(ROOT)) for p in terminal}
    required = set(reg.SOAK_SOURCES) | {reg.LINK02_CATALOG, reg.LISTENER_CATALOG, reg.EARLY_HOST,
                "workspace/public/src/mainline/s22plus_root_handoff_h0/m4_collect.py",
                "workspace/public/src/scripts/revalidation/s22plus_mainline_m4_v1.py",
                "workspace/public/src/scripts/revalidation/s22plus_mainline_task_v1.py",
                "AGENTS.md", tasks.tasks.DETAILS, tasks.tasks.TARGET_CONTRACT}
    require(required <= names and set(reg.SOAK_SOURCES) <= shared and
            all(p in terminal for p in workers), "incomplete execution review")
    return image, service, terminal, workers


def propose(name, against):
    base = git("rev-parse", "--verify", against+"^{commit}").decode().strip()
    head = git("rev-parse", "HEAD").decode().strip()
    git("merge-base", "--is-ancestor", base, head)
    image, service, terminal, workers = sources()
    delivery = read(verify(image["qualification"]))
    paths = sorted({row["path"] for row in service} |
                   {str(Path(row["path"]).relative_to(ROOT)) for row in terminal})
    git("ls-files", "--error-unmatch", "--", *paths)
    git("diff", "--exit-code", head, "--", *paths)
    delta = git("diff", "--binary", "--full-index", "--no-ext-diff", "--no-textconv", base, head)
    require(delta and len(delta) < 2 << 20, "missing or oversized proposal")
    git("apply", "--reverse", "--check", "-", data=delta)
    out = ROOT/"workspace/private/outputs"
    folder = private_path(ROOT, out/name, exists=False)
    require(folder.parent==out and name.startswith("s22plus-v2-soak12h-review-"), "private review name")
    folder.mkdir(mode=0o700)
    diff = folder/"reviewed-proposal.diff"
    with diff.open("xb") as output:
        output.write(delta)
    empty = dict(reviewer=None, findings=None, verdict=None)
    proposal = publish(folder/"soak12h.proposal.json",
                       dict(empty, schema=tasks.profile.REVIEW_SCHEMA, scope=reg.SOAK_SCOPE, sources=service))
    dispatch = publish(folder/"approved-terminal-v184.proposal.json",
                       dict(empty, schema="s22plus-approved-terminal-review-v1", scope="HOST_APPROVED_TASK_DISPATCH",
                            sources=terminal, worker_sources=workers))
    require(sources()==(image, service, terminal, workers) and git("rev-parse","HEAD").decode().strip()==head,
            "sources changed during review preparation")
    index = publish(folder/"index.json", dict(against_commit=base, candidate_commit=head, authority=False,
                    device_actions=0, state="PENDING_REVIEW", contract_adopted=reg.soak_adopted(ROOT),
                    study=reg.SOAK_ID, catalog=pin(ROOT/reg.SOAK_CATALOG), delivery=image["qualification"],
                    qualification=delivery["qualification"], odin=delivery["odin"], service=proposal,
                    review_destination=m4.SOAK[reg.SOAK_ID].review, terminal=dispatch, shared_proposal=pin(diff),
                    draft=pin(ROOT/"docs/reports/S22PLUS_V2_SOAK12H_CONTRACT_DRAFT_2026-12-17.md")))
    print("pins",len(service),len(terminal),len(workers),"commit",head)
    for receipt in (pin(diff), proposal, dispatch, index):
        print(Path(receipt["path"]).name, receipt["sha256"])


if __name__=="__main__":
    os.umask(0o077)
    require(len(sys.argv)==3, "unique review folder name and base commit")
    propose(*sys.argv[1:])
