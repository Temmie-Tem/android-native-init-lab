# Disposable build folders | 24 December 2026

**Two removal candidates, 536 MiB combined.** Six host input plans resolve from
a private store. Main was read-only, so the verified store is staged in
`android-native-init-lab-process/workspace/private/inputs/lab-builds`.
Keep this checkout until the operator installs the store and saves the tables.
No deletion, kernel build, VM, phone action, grant, push or change to a sealed record.

## What a fresh build needs

Use a fresh checkout, Python 3.14 and the host toolchain. Enrollment, closed-run
evidence and final qualification stay separate. Legacy builders retain older paths.

| Image | Retained inputs and remaining conditions |
| --- | --- |
| S22+ server5 | Server4 BOOT and template, armed RAM sources and models, RDX and live trees, signed Debian tools, server identity, meter and nft sources, 7.2 module headers and symbols. No full disk image or base-v2 checkout. |
| S22+ server5-73 | Server5 and compare73 APs, 7.3.11 source and patch, kernel, DT, symbols, modules and watchdog model. The builder still checks the two closed runs and PC identity in main. |
| S22+ server7-30 | Heat kernel, S1 board, S3 inventory, post and checkpoint, gate and PCI fixtures, signed backup, package pool, loader and VM tools. Final sealing still verifies the original S3 nonce under `-diskroot` and the closed S3 run. Keep both. |
| S20+ server30 (`srv30`) and o1b | v1.2 manifest and 116 files, including the kernel archive, stock inputs and station assets, plus the pinned server5 overlay. Use `OUT root 1800` and the `s20-o1b` output name for o1b. |
| S20+ ct4 | v1.2, CT3 AP, pair, receipt, board maps, configs and prior identities for comparison, plus verified OpenSSL. Supply the enrolled public list through `CT1_PUBLIC`. |

The resolver checks name, revision, manifest SHA-256, size, bytes and executable
mode. Store files are read-only, private and single-link. Fixed build layouts get
independent copies. A conflicting file stops preparation. Existing pins still apply.

From this checkout the operator can install into a fresh destination.
`replicate` verifies copies and compares catalogs. Run `prepare server7-30`
before individual server7 stages. The other builders select their inputs.

```sh
tool=workspace/public/src/scripts/lab/build_inputs.py
export LAB_INPUT_STORE="$PWD/workspace/private/inputs/lab-builds"
nice -n 15 ionice -c 3 python3 -B "$tool" plan server7-30
shared="$(dirname "$PWD")/android-native-init-lab/workspace/private/inputs/lab-builds"
nice -n 15 ionice -c 3 python3 -B "$tool" replicate "$shared"
unset LAB_INPUT_STORE
```

## Dependency and removal tables

The private tables live in `workspace/private/outputs/input-store-20261224/` here.
At main `8daabb40f3`, 46 of 89 linked tips were ancestors, including 26 of the
33 sibling folders. Detached tips count. Main advanced to `d977eecbfd` with
policy changes only. `tip-changes.csv` also records diskroot, honey and process
changes during the audit. All three stay on hold. A trial text merge with
diskroot `5d8c7da79a` parsed cleanly for lab, phone and seal. Retest the
combined server7 build before use.

- `worktrees.csv` maps aliases. `incoming/` and `outgoing/` give one compressed CSV
  per merged sibling. `edges.csv.gz` and `matrix.csv` cover both directions.
  Literal paths, links, build inputs and historical mentions have different labels.
  Computed paths can escape a text scan. `unreadable.json` lists 163 inaccessible
  locations in main. Grant files were excluded.
- `rebuild.csv.gz` maps 20,397 members to origins and store files. `bundles.csv`
  indexes 27 manifests totaling 2,666,779,126 payload bytes. Fourteen host tests
  passed. Isolated checks covered all six plans, CT3 extraction, the server5 and
  compare73 APs and the signed 85-package set. Full image reproduction remains untested.
- `current.csv` matched all 63 effective input receipts. S20+ rebases both APs,
  including the missing CT4 rollback source. S22+ uses main's imported delivery.
  Server7's old station and loader paths include four missing pinned files.
  `lean-records.csv.gz` lists path fields from 11,196 JSON records. `preserved.csv` lists
  unchanged source and evidence, including both runners, the pair reader, station
  clients, slot checks and delivery code. The clients still use Honey's identity.
- `november.csv` gives one line per unmerged November tip. A bundle preserves
  Git history. Ten trees need private-file review first, 21 have at most caches
  beyond Git and three tips have no attached tree. See the commit and path tables
  for patch equivalence and later divergence on main.

After merging this branch, check **`-awayrev` / `s22-awayrev` (269 MiB)** then
**`-rescue` / `s22-rescue` (267 MiB)**. Only inventories and job logs mention them.
Referenced files match main. `removal.csv` lists every hold, including the five
active jobs. Before each removal check for owners, review unreadable paths and
run the command below. Recheck ancestry before dropping a branch. Never force.

```sh
audit=workspace/private/outputs/input-store-20261224
check=workspace/public/src/scripts/lab/check_retirement.py
nice -n 15 ionice -c 3 python3 -B "$check" "$audit" s22-awayrev
# Repeat with s22-rescue before the second removal.
```
