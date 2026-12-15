# S22+ V1 legacy baseline

The [baseline](baseline.json) retains the 105 original SHA-256 digests at Git commit `26d6880cceac281504ec933d6b0fa7b13d838271`. Of those files, 100 remain in place. The [originals directory](originals/) preserves the exact pre-migration bytes of the worker review selector, watchdog owner, M4 release selection, mainline task controller and approved-task backend. These files have an inert `.original` suffix. The [v171 inventory](shared-v171.json) preserves the pilot state at `34544bff24`. The [v172 inventory](shared-v172.json) preserves the completion-loss registration. The [v173 inventory](shared-v173.json) tracks five shared successors for the reviewed LAN180 family. Historical reviews and consumed records retain their original bindings.

From the repository root run `python3 -I -B workspace/public/src/legacy/s22plus_v1/audit.py`. The audit verifies the 105 original digests and independently reports drift in the five shared successors. It never changes the selected worker, device policy or approvals. A snapshot cannot authorize execution.

Use the [standalone V2 directory](../../platform/v2/) for host research. The [attended FYG8 pilot](../../../../../docs/operations/S22PLUS_PLATFORM_V2.md) uses a separate reviewed registration and a fresh one-operation task. V1 grants do not transfer to V2.
