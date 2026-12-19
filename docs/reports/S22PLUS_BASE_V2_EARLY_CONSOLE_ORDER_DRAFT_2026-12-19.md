# S22+ base v2 early console ordering — design draft (2026-12-19)

Status: **DRAFT, no authority.** Step 2 of the operator-approved two-step ACM
plan. Step 1 (ACM console with unchanged BV2 ordering) is sealed in
3a7a71fbbf and awaits rev 168. This draft feeds the next contract revision
that needs one anyway; it changes no contract, task or image.

## Problem

In BV2 the console becomes visible only after:

1. PID1 guardian
2. observer `child("/l1-filter")`
3. WLAN station (≥32 s, must finish before 85 s, `route.inc:39-41`)
4. authenticated route (`BV2ROUTE`/`BV2ALLOW`, `route.inc:43-61`)
5. the single UDC bind (`handset/board.inc:76-105`)
6. the single MAX77705 `CONTROL1_W(COM_USB=0x09)` write, gated (`board.inc:177-192`)

Run 1 (2026-12-19 02:24) failed at step 2 (dangling root loader, `_exit(82)`).
None of its ACM notes (`exec-errno`, `guardian`) could reach the host,
because the bind comes 30–60 s after the failure point. An early-PID1 fault
stays invisible in step 1's image too. Run 2 shows the console about 45 s
after install.

## Why the current order exists

`route.inc:1`: "The NCM route cannot depend on a permit delivered through
NCM." The host must decide on the USB network only from the WLAN-authenticated
exchange. The bind waits for that decision so that no USB network appears
before it.

The ACM console is output-only. It carries kernel console text and the
`acm_note` lines, with no getty or login, and it reaches the host as
`ttyACM*`. Making it visible early does not hand the device a network path,
so it needs no WLAN permit.

## Options

| | A: two-phase gadget | B: one early bind, NCM held down (recommended) |
|---|---|---|
| Bind | ACM-only bind at PID1 start; after the route, unbind, add `ncm.usb0`, rebind | one bind with ACM+NCM at PID1 start |
| UDC binds | 2 (breaks "exactly one bind") | 1 (unchanged, earlier) |
| COM_USB write | once, early | once, early |
| NCM before route | absent | link present on both sides, device `usb0` administratively down; no address, route or listener until `BV2ALLOW` |
| Host side | re-enumeration mid-boot; collector must survive it | `lan_plan` must not configure the NCM interface before the WLAN witness accepts (already true: the host decides from WLAN) |
| New risk | rebind races and a second enumeration | the early COM_USB gate leaves the authenticated window |

**Recommendation: B.** It keeps the one-bind and one-write invariants and only
moves them earlier. The safety property is restated from "no USB before the
permit" to "no USB *network* before the permit": `usb0` stays down, and the
device opens no socket on it until the route is accepted.

## B: proposed order

1. PID1 guardian (unchanged; an early observer exit still requests Download)
2. composite create (`acm.console` + `ncm.usb0`), single UDC bind
3. single `COM_USB` write. Gate redefined from "authenticated request" to
   "UDC bound, pre-read healthy, at most once". `mx_route()` gates keep the
   pre-read, status-unchanged and stale checks.
4. `acm_note("guardian")`, then observer `child("/l1-filter")`. Its failure is
   now visible on ttyACM before Download.
5. WLAN station, authenticated route (unchanged timing bounds)
6. `usb0` up plus route only after `BV2ALLOW`
7. soak/service, panel off, watchdog (unchanged)

## Contract surface (next revision)

- Base v2 capability: bind and COM_USB timing move before WLAN; the
  "exactly one" counts are unchanged.
- The NCM admission text moves from "bind after permit" to "`usb0` up after
  permit".
- The MAX77705 single-write gate moves from the authenticated window to the
  bound-UDC window. It stays one write of the same register and value, so it
  is no new device-effect class.
- No change to the charger, battery, thermal or partition scope.

## Verification plan

- VM: the dummy_udc trial (`acm/vm.py`) checks the order bind → console text
  → observer, and that `usb0` stays down until a simulated `BV2ALLOW`.
- A fault fixture: an observer that cannot exec. It must show `exec-errno` on
  ttyACM before the guardian's Download request.
- Handset: one attended normal run. Pass = ttyACM text within ~5 s of kernel
  start, NCM configured only after the route, run otherwise identical to BV2.

## Open questions

1. Does MAX77705 keep the COM_USB mux through the ~40 s before the host
   configures NCM? Run 2 holds it for hours after the write, so this is
   expected yes.
2. Is the early ttyACM before WLAN enough to retire the host-side Download
   watch as the only early-failure signal? No: it adds visibility and
   replaces nothing.

## Option B offline results · 2026-12-19

The [isolated candidate](../../workspace/public/src/platform/base_v2/acm_early/)
changes only `/init` in the 109-member inert archive. PID1 requires both
functions, binds once and finishes the existing three-second dwell and
one-shot mux gate before starting the observer. A failed gate requests
return. No registration, activation seal or contract change was made.

In ARM64 QEMU the dummy ACM reader received kernel text after bind and
before observer entry. With the root interpreter removed it received
`exec-errno=2` before the guardian's simulated Download request. With no
permit, `usb0` remained down without addresses or routes through return.
The normal trial checked the same state at the WLAN challenge and on
acceptance of `BV2ALLOW`, then observed the dummy NCM interface up.

The retained virtio transport then carried the 300 s BV21 service trial.
All 27 station events, panel DONE 4/4, 11 samples, 62 modeled watchdog
kicks, clean disarm and authenticated shutdown passed. All 67 unit tests
passed. Independent `oai` review returned `PASS_GO` for permanent damage,
recovery loss, scope and internal consistency only.

The VM models the MUIC and substitutes poweroff for Download. Dummy USB
can enumerate independently of the modeled switch. Physical timing and
mux retention remain unproved. Private evidence is under
`workspace/private/outputs/s22plus-bv2-acm-early-20261219/`.
