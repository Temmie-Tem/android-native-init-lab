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

## Run 47: O1A, high-resolution timers, faster waits and the same power

AP `7904a042…`, started 11:57:16 on 12-24, attended. Dark screen confirmed by the operator,
admitted at 12:02:19. 900 s at rest.

| | Run 45 reference | High-resolution timers |
|---|---|---|
| A 20 ms sleep, lateness p50 / p99 | 4,000 / 4,039 µs | **57 / 63 µs** |
| SSH echo p50 / p99 | 3,996 / 4,126 µs | **1,906 / 2,169 µs** |
| Timer interrupts | 2,000 per second | 2,059 per second |
| Input current mean | 238.1 mA | 240.9 mA |
| CPU 7 stream, 64 MiB | 17,636 MiB/s (run 42) | 17,565 MiB/s |

- As predicted, the periodic tick stays, so the power does not change. The spread between
  five-minute windows is up to 7 mA in these runs.
- No heartbeat refusal and no cooling step.

Run 47 closed `ANDROID_CLOSED_HEALTHY` at 12:19:53.

## Run 48: O1B, 89 % fewer timer wake-ups and still the same power

AP `821fd700…`, started 12:20:01 on 12-24, attended. Dark screen confirmed by the operator,
admitted at 12:25:00. 900 s at rest. Adds NO_HZ_IDLE to O1A.

| | O1A, run 47 | O1B |
|---|---|---|
| Timer interrupts | 2,059 per second | **224 per second** |
| IRQ work interrupts | 197 per second | 63 per second |
| Context switches | 695 per second | 420 per second |
| Input current mean, three windows | 240.4, 242.5, 239.4 mA | 238.5, 251.7, 240.9 mA |
| A 20 ms sleep, lateness p50 | 57 µs | 60 µs |
| SSH echo p50 / p99 | 1,906 / 2,169 µs | 2,212 / 2,886 µs |
| CPU 7 stream, 64 MiB | 17,565 MiB/s | 17,417 MiB/s |

- **The timer wake-ups are not what costs the 1.2 W.** The rest draws the same with a ninth
  of them. What remains is not measured: memory and fabric votes, clocks kept on, CPUs that
  only reach WFI, and Wi-Fi.
- Keep the O1B configuration for the next base. It costs nothing measurable at rest and
  removes the 4 ms steps.

Run 48 closed `ANDROID_CLOSED_HEALTHY` at 12:42:38.

## Run 49: CT1, a second Debian with its own systemd inside the RAM system

AP `b28b5907…`, started 13:43:34 on 12-24, attended, normal 552 s deadline, no panel step.

- The inner Debian was up at uptime 15 s. The supervisor killed its init and booted it
  again at 18 s.
- Root inside could not write the panel, heartbeat, return, charger, USB, mux, watchdog,
  sysrq, sysctl or parent limit controls, load a module or remount. All 13 refused.
- The ceilings held: 512 MiB, 96 tasks, 75 % of one CPU.
- Address translation, clock, inner sshd and DNS over the phone's own Wi-Fi worked.
- **`apt-get update` failed**: `certificate verify failed` for `deb.debian.org`. The
  certificate bundle is in the tree, but not the OpenSSL default paths that point to it.
  The VM used HTTP and could not show this. The later steps did not run.

Run 49 closed `ANDROID_CLOSED_HEALTHY` at 13:55:16.

## Run 50: CT2, an independent Debian that needs no PC, every step passed

AP `b46a52ac…`, started 14:15:29 on 12-24, attended, normal 552 s deadline. Certificate
paths repaired, the rest of the design as in run 49.

- Without the PC: `apt update`, installation of `tree` and of a web service, `sudo`, and a
  direct login over home Wi-Fi.
- The inner Debian was killed and booted a third time at uptime 33 s. Its sshd and the web
  service came back by themselves.
- Download of 20 MB from the Debian mirror at 10,076 KiB/s. 200 SSH commands over Wi-Fi:
  p50 3.5 ms, p95 9.7 ms, p99 10.1 ms.
- All containment checks and ceilings held as in run 49.
- Not shown: hours of service, Wi-Fi loss while it runs, storage. Everything was in RAM.

This is the arrangement planned for server7 on the S22+ disk.

Run 50 closed `ANDROID_CLOSED_HEALTHY` at 14:27:04.

## Run 51: CT3, HoneyDispatch through a kill and a Wi-Fi loss, every step passed

AP `b802663e…`, started 15:09:40 on 12-24, attended, normal 552 s deadline.

- HoneyDispatch ran as an ordinary systemd service in the inner Debian. All 200 requests
  from the PC were recorded with the right address, 161 of them answered by its own rate
  limit as in the VM.
- After the inner Debian was killed, the service came back and the earlier records were
  still there.
- `wlan0` was down for 20 s. After link-up the lease was renewed in 6.0 s, the web service
  answered in 9.2 s and `apt` worked in 12.3 s. No help from the PC.
- At rest 0.14 % of one core and 94 MB. Under the requests 3.3 %.
- The phone clock was 1.7 to 1.8 s behind the PC. The time still comes from the PC once.
- Not shown: loss of the access point itself, hours of service, storage.

Run 51 closed `ANDROID_CLOSED_HEALTHY` at 15:21:18.

## Run 52: CT4, no help from the PC, every step passed

AP `c0c791a0…`, started 15:46:02 on 12-24, attended, normal 552 s deadline. The PC sent
nothing but `ct1-read`.

- **Clock.** Five network time sources agreed within 3 ms. The phone set its clock before
  uptime 21 s and then agreed with the PC to the second. Network time is not
  authenticated, so someone inside the home network could falsify it.
- The phone ran its own checks: logins, `sudo`, `apt`, HoneyDispatch with 200 requests,
  the kill of the inner Debian, 20 s without Wi-Fi and the return of every service. The web
  service answered 7.6 s after link-up.
- An interactive login shows remaining time, temperature, battery, Wi-Fi, clock and
  service state.
- Full log areas were tested in the VM only.

Run 52 closed `ANDROID_CLOSED_HEALTHY` at 15:57:38.

## Run 53: v13s, the short trial of base v1.3

AP `6b4c8cbd…`, started 01:47:56 on 12-25, attended, normal 552 s deadline.

- Every step of the PC client passed: logins, `apt`, `sudo`, HoneyDispatch, the kill and
  return of the inner Debian, 20 s without Wi-Fi, lease renewal and the load test.
- Download from the mirror 7.4 MiB/s. Five time sources agreed within 6 ms.

Run 53 closed `ANDROID_CLOSED_HEALTHY` at 01:59:33.

## Run 54: v13p, four idle power switches

AP `79932324…`, started 01:59:39 on 12-25, attended, panel confirmed dark by the operator, full
1,800 s. Nine windows of 98 samples, no reconnect, no memory vote error.

| Switch | Change of input current | Reference drift | Result, limit 11 mA |
|---|---|---|---|
| Wi-Fi power saving off | +40.4 mA | 1.4 mA | Higher. Saving is already on and stays on |
| Lower idle memory votes | −4.2 mA | 6.5 mA | Unresolved |
| Added display clock halted | −6.4 mA | −12.4 mA | Unresolved |
| CPU1 deeper idle state | +6.7 mA | 7.2 mA | Unresolved. The state was used, 1,085 entries and 93.3 s |

- The idle draw stays near 240 mA. None of the three open switches explains it.

Run 54 closed `ANDROID_CLOSED_HEALTHY` at 02:32:13.

## Run 55: v13h, cut to the short form because nobody confirmed the dark panel

AP `cdaadc63…`, started 03:15:50 on 12-25, attended. The panel was off by its own record. The
operator's look did not come in time, so the half-hour extension was never admitted. The
image ended at its normal 552 s deadline. The 30 minutes of base v1.3 are still not shown.

Run 55 closed `ANDROID_CLOSED_HEALTHY` at 03:27:31.

## Run 56: v14s, the base on Linux 7.3.11, every step passed

AP `57e2a09f…`, started 03:40:50 on 12-25, attended, normal 552 s deadline.

- The same steps as run 53 passed on the new kernel. Five time sources agreed within 1 ms.
- One 20 MB download from the mirror gave 9.5 MiB/s, run 53 gave 7.4 MiB/s. Single samples.

Run 56 closed `ANDROID_CLOSED_HEALTHY` at 03:52:27.

## Run 57: v14h, the base on Linux 7.3.11 for 30 minutes

AP `83a11728…`, started 03:52:33 on 12-25, attended. The operator saw the panel dark and the
run went to its full 1,800 s.

- Samples every five minutes: hottest CPU sensor 37.5 to 38.3 °C, inner Debian steady at
  92 MB, input current 224 to 281 mA, clock within 2 ms, SSH and web service answering.
- One Wi-Fi drop, the planned 20 s cut early in the run. None after it.

Run 57 closed `ANDROID_CLOSED_HEALTHY` at 04:25:05.
