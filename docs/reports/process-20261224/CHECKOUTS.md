# Local checkout inventory · 24 December 2026

[101 worktrees](worktrees.csv) · [102 local branches](branches.csv)

Sampled from 10:27 to 10:34 KST. Merge state uses local `main` at
`1ddf1a278caaf32d902751bc411bf4e039d5a40a`. Main advanced during the
audit. This worktree was at `290b520ef0` with the report in progress.
The counts include main, this checkout and 19 detached worktrees. Twenty
branches had no checkout. No remote was consulted.

| Inventory | In main | Outside main | Keep | Needs operator | Retirement candidates |
| --- | ---: | ---: | ---: | ---: | ---: |
| Worktrees | 55 | 46 | 31 | 59 | 11 |
| Local branches | 53 | 49 | 31 | 50 | 21 |

## How to read the tables

- `in_main` means the recorded tip is an ancestor of the snapshot.
  A squash or cherry-pick can leave equivalent changes outside that history.
- Last use is an estimate. Worktrees use the latest HEAD reflog, private
  modification time and timestamps on changed or ignored paths. Branches
  also include the tip date and branch reflog. Reading a file or keeping
  a worker alive can leave no such timestamp.
- `du -sx -B1` measured allocated bytes under each `workspace/private`,
  including tracked placeholders. The main figure is at least **542.3 GiB**
  rounded to one decimal. Permission checks denied 163 paths. Nested
  worktrees count inside main too. Never sum rows or treat sizes as savings.
  A branch without a checkout has no attributable private directory.
- Git status included untracked and ignored entries with optional writes
  disabled. Counts are entries, including whole directories. Nineteen
  worktrees showed changes. Another column distinguishes ignored Python
  caches from other ignored paths. `extra` includes untracked private material.
- Directory labels abbreviate home (`dev`), Codex worktrees (`codex`),
  main's private storage (`private`) and external storage (`external`). Random scratch suffixes are masked.
  Reidentify by branch, tip and directory together.

## Proposed order, subject to operator decision

1. Recheck `retire 1` trees first. Start with the detached CI copies W007
   and W010. The 11 candidates were merged, had no changes or extra private
   contents and showed at most Python caches outside private storage.
   Check references from builds, recovery records, retained evidence and
   active workers before removing any checkout. Preserve nested source
   snapshots if a consumer still refers to them.
2. Only after their worktrees are released, reassess the five `retire 2`
   branches. Finally consider the 16 merged, unattached `retire 3` branches.
   Recheck tips, ancestry and ownership each time. Never force removal.
3. Leave all other rows alone. `keep` protects main, this worktree,
   activity since the lean change on 23 December and moving checkouts.
   `needs operator` covers older divergent work, changed files, private
   material or other ignored data. Preserve current builds, original
   research records and tested recovery copies. No row authorizes deletion.
