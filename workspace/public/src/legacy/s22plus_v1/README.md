# S22+ V1 legacy baseline

V1 experimental development is frozen at Git commit `26d6880cceac281504ec933d6b0fa7b13d838271`. The 105 paths in [baseline.json](baseline.json) remain in their original locations. This preserves the worker, reviewed bindings, historical readers and recovery paths. No grants, lease state, credentials or private evidence are part of this snapshot. They retain their existing lifetimes and ownership. A frozen path is not authority to execute it.

Use [the standalone V2 directory](../../platform/v2/) for new host research. Existing V1 tasks remain the responsibility of their original owner. A V2 result cannot qualify a V1 operation. See the [migration note](../../../../../docs/operations/S22PLUS_PLATFORM_V2.md).

From the repository root run `python3 -I -B workspace/public/src/legacy/s22plus_v1/audit.py` to compare file contents. CI reports a changed or missing file. It does not prevent filesystem edits or modify a live process. The fingerprint scope deliberately excludes unrelated targets and shared project guides. Do not regenerate the baseline as a side effect of testing. Any necessary maintenance to a live control or recovery path follows the existing review and approval contract.
