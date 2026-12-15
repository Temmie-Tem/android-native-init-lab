"""Adapters to existing read-only checks. Never grab a lease, prepare, launch or recover."""
from .archive import cycle, owner, sustain, need, cohort, bound, read, HEALTHY
from mainline.s22plus_soak_h0.twelve import plan, registry
import s22plus_mainline_m4_v1 as m4
import experiment_workflow as workflow


def screen(name):
    """Compare actual local package membership to the existing V1 consumer.
    This records pre-build gaps only, no formal qualification or health decision.
    """
    row = registry.match(name, inspect_ap=False)
    need(row["kind"] == "board", "board required")
    board = registry.location(name, "board")
    summary = workflow.profile(cycle, owner, m4, row["seconds"], board)
    need(summary["current_durations"] == sorted(set(sustain.DURATIONS.values()) &
                                               set(cycle.SUSTAIN_INIT.values())), "unexpected V1 duration list")
    report = dict(package=name, image=row["image"], ap=row["ap"], v1=summary,
                  authority=False, admission="NOT_EVALUATED", device_actions=0)
    if row["profile"] == "full":
        p = plan.Plan("full")
        counts = p.counts()
        budget = plan.budget(plan.BUDGET, 0, 0)
        report.update(host_steps=counts["max_steps"], http_rows=counts["raw_get_ceiling"],
                      modeled_worst=budget["fault"], modeled_margin=budget["margin"],
                      dhcp_offer="UNKNOWN", needs_single_lease_s=p.limits()["reset"],
                      operation_gap_s=budget["fault"]-m4.WATCHDOG_SECONDS)
    return report


def transport_view(exposed):
    """Compare an optional caller-provided name list. Never invoke any remote method."""
    import s22plus_approved_terminal_persistent_v1 as transport
    published = {item["name"] for item in transport.tools()}
    name = "run_autonomous_candidate"
    seen = None if exposed is None else set(exposed)
    return dict(required=name, server_declares=name in published,
                client_reports=None if seen is None else name in seen,
                missing=None if seen is None else sorted(published - seen),
                scope="Schema comparison only. Check worker and current client separately.")


def observe_closed_worker(status):
    """Read the two public status methods only. Never submit a remote request."""
    import s22plus_approved_terminal_persistent_v1 as transport
    bridge = transport.forward("bridge_status", {})
    need(bridge.get("ok") is True, "worker unavailable")
    meta = bridge["value"]
    need(meta["worker_connected"] is True and meta["fresh_backend_per_request"] is True
         and meta["device_authority"] is False, "unknown worker")
    _, receipt = transport.selected_review(cycle.ROOT, expected=meta["bridge_review"])
    result = dict(connected=True, reviewed_backend=receipt["sha256"], owner="NOT_COMPARED")
    if workflow.session_issue(status):
        return result
    case = cohort()[-1]
    folder = case["root"]
    if status["last_closed"]["path"] != str(folder / "closed.json"):
        return result
    closed = read(folder / "closed.json")
    bound(closed["task"], folder / "task.json")
    answer = transport.forward("task_status", {"preparation_directory": str(folder.parent)})
    need(answer.get("ok") is True, "worker cannot attest to this owner")
    record = answer["value"]
    need(record["task_sha256"] == closed["task"]["sha256"] and record["closed"] is True and
         record["terminal_state"] == closed["terminal_state"] == HEALTHY and
         record["dispatch"]["state"] == "CLOSED_BY_ORIGINAL_OWNER" and
         record["autonomous_request"]["state"] == "CLOSED_HEALTHY", "inconsistent terminal observation")
    result.update(owner="HISTORICAL_CLOSE_MATCH", terminal=HEALTHY)
    return result


def handoff(exposed=None, worker=False):
    status = cycle.Cycle().status()
    issue = workflow.session_issue(status)
    return dict(as_of=status["time"], session_issue=issue, transport=transport_view(exposed),
                worker=observe_closed_worker(status) if worker else None, physical_queue="HELD", authority=False,
                device_actions=0, open_effect=status["open_effect"] is not None,
                unclosed=len(status["unclosed_dispatches"]), lease=status["lease"]["state"],
                advice=issue or "Keep V1 held. Review the smallest unresolved comparison offline.")
