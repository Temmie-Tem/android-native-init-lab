# Where the lean runners spend their dependencies

The [S22+ table](s22plus.csv) and [S20+ table](s20plus.csv) list every
file in the static revalidation graph plus extra files loaded in each
test process. Counts below include the runner and use only `static=yes`.
Each function count is a distinct pair of source file and qualified name.

| Measurement | S22+ | S20+ |
| --- | ---: | ---: |
| Static files / physical lines | 165 / 47,057 | 19 / 14,672 |
| Files loaded by the initial import | 17 | 19 |
| Files loaded through the end of the tests | 108 | 19 |
| Files with function calls during tests | 23 | 14 |
| Distinct functions during tests | 215 | 183 |
| Files with calls under `run` or `recover` | 14 | 12 |
| Distinct functions under those entries | 151 | 132 |

## What was measured

Run the [probe](../../../workspace/public/src/scripts/analysis/lean_reach.py)
once per target in a fresh process with CPython 3.12 or newer. The recorded
runs used 3.14 and passed 86 S22+ tests and 103 S20+ tests.

```sh
python3 -B workspace/public/src/scripts/analysis/lean_reach.py s22plus
python3 -B workspace/public/src/scripts/analysis/lean_reach.py s20plus
```

The source scan follows absolute Python imports under `scripts/revalidation`
and `workspace/public/src`, including function-local branches. The CSV covers
the revalidation directory. Relative imports, dynamic loading and other
directories can add dependencies. For example, the S20+ test run reached
eight functions in the dynamically loaded attended root health reader
outside its static list.

`loaded` marks module execution during import, fixture loading or testing.
The call columns use Python function entry events. They omit module bodies,
class construction code, generated annotations, anonymous expressions and
native calls. The stack subset requires a same-thread runner frame and
excludes the nested peer runner. The full S22+ suite includes an S20+
concurrency test. Test callbacks can also run on a runner stack. A mock
can hide a required call. In particular S22+ replaces `validate_recovery`
and `load_acm`. Zero hits cannot justify deleting a safety check.

## Smallest useful split for review

1. **S22+** uses `PROFILE` and `validate_recovery` from
   `s22plus_native_task_v3`. Isolate those two from the old profile selection
   and grant code. Preserve every exporter, raw transfer and Android health
   check. Keep the artifact identities and historical exports unchanged.
2. Split the station's `bv2_link`, `observe`, `bv2_observed_plan` and their
   direct helpers from the older catalogue loaders. Isolate the shared TLS
   context, ACM reader and timing constants without changing the station
   exchange, USB binding, diagnostics, deadlines or cleanup.
3. **S20+** reached two functions in the 5,772-line B0 module,
   `classify_odin_capture` and `classify_odin_output`. It also reads the
   rollback pins, guard, endpoint constants, environment and limits. Extract
   those together and keep the exact transcript and identity checks.

First compare host traces on real retained positive and malformed evidence,
including late return, grant loss, ambiguous transfer, concurrent owners
and recovery-only health. Exercise the currently mocked paths. Review the
changed execution code before adoption. Never replace an in-flight owner
or revise a historical pin to fit a proposed split.
