# S20+ first runs under the lean contract, 23 December 2026

The operator applied revision 173 (`d538db57f9`) and saved a 24-hour attended
grant. Times are KST. Evidence is private under `workspace/private/runs/s20plus-lean/`.

## Start 1: stopped on the host

`98c3cefa…`, 06:54:16 to 06:56:06. Nothing was sent. The runner launched adb
through a held descriptor that the child process did not inherit, so the
reboot command never started. Android stayed up and closed healthy. Fixed in
`1a64c26df9`, with tests that start real processes.

## Run 2: OPP, one gated mux write and the timed return

`6bc58d3a…`, AP `d124a7ec…`, [design and VM results](S20PLUS_G986N_USB_MUX_H0_2026-12-23.md#timed-return-to-download--23-december-2026).

| Time | Observation |
| --- | --- |
| 06:57:39 | Candidate transfer complete, USB gone |
| 06:57:39 to 07:00:48 | No USB event of any kind on this connector in the host kernel log |
| 07:00:48 | Samsung Download, 189 s after the transfer. No key cue had been given |
| 07:01:01 | Original BOOT transfer complete |
| 07:04:01 | The health check timed out |
| 07:05:10 | `recover()` closed `ANDROID_CLOSED_HEALTHY` |

**Measured.** The phone reached Download by itself in host terms: the runner
sent nothing and showed no cue. The time fits 150 s of kernel uptime plus the
boot and reset paths. **Inferred.** PID 1 and its timer were alive at 150 s
and IYC2 accepted the Download reason. No earlier S20+ candidate returned
this way. The runner recorded `return_by: unknown` because it cannot see the
keys. **Operator confirmation afterwards:** nobody touched the S20+ during the
run.

**Open.** USB never enumerated with OPP and the mux code combined. The RAM
record was gone on the first Android boot (`no_record`), so this run does not
say whether SE0 registered, what CONTROL1 held or whether the write happened.

**The timeout was ours.** The retained BOOT check pinned block number 259:7.
On this boot the same partition was 259:26. Name, partition number, size and
content were right: the decoded BOOT hash equals the original
(`d67d0af2…`). The check now reads the number on each boot (`c2b9db3b89`).

## Next

The next image keeps everything and lets the return time carry the result:
150 s plus 6 s per result code, for example which SE0 stage failed, which
connection check refused, or that the write was verified and the controller
stayed detached. It needs neither USB nor surviving RAM.
