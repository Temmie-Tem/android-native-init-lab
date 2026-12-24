# S20+ runs under the lean contract, from run 45

Continues [runs 1 to 44](S20PLUS_LEAN_RUNS_2026-12-23.md). Times are KST. Evidence is private
under `workspace/private/runs/s20plus-lean/`.

## Run 45: Debian server for 30 minutes, with the operator logged in

AP `954b8fe5…` (srv30), started 11:05:46 on 12-24, attended. Dark screen confirmed by the
operator, admitted at 11:14:45. Returned by itself at the 1,800 s deadline.

- USB and Wi-Fi SSH both worked. The operator logged in from the daily phone over Wi-Fi
  with their own key, added to the running server.
- 144 heartbeats without a refusal. No cooling step. Hourly record at minute 7: CPU
  42.2 °C, battery 32.4 °C, 36 receive drops, no reconnect.
- Idle reference for the power trials, 600 s: input mean 238.1 mA (241.4 and 234.5 in the
  two halves), 2,000 timer interrupts per second, a 20 ms sleep 4.0 ms late, SSH echo
  4.0 ms. The operator session may have been open. Run 42 without the server had 244 mA.
- Not shown: the lease renewal, key removal and a six-hour stay.

Run 45 closed `ANDROID_CLOSED_HEALTHY` at 11:38:12.

## Run 46: O1A, booted but not measured

AP `7904a042…`, started 11:38:21 on 12-24, attended. The first kernel here with
high-resolution timers booted, both the USB login and the panel sequence worked. The dark
check was not answered in time, so the guest was never admitted and returned at its normal
deadline. No idle figures. The same image runs again.

Run 46 closed `ANDROID_CLOSED_HEALTHY` at 11:49:57.
