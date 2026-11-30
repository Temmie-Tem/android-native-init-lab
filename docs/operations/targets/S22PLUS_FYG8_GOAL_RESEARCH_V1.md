# S22+ foreground-goal research capability v1

This capability is executable only when the tracked review receipt for the selected action scope says
`PASS_GO` and matches every declared source hash. A definition or goal alone
does not activate the runner. It specializes D0 and **attended** D1 only;
F1, unattended D1 and the dormant pre-F1 catalog are unchanged.

## Operator goal and authority

A direct operator request to pursue an S22+ research goal may authorize use of
the named profiles below where necessary for that goal. The foreground agent
records the operator's concrete objective, selected action subset and a private
exact-target binding from an existing D0 observation in `grant.json`. Opening a
grant is H0. It does not itself certify the target or permit unrelated work.
Do not invent a new goal, broaden its actions, or reopen a failed goal. Close
or stop using the grant when the objective completes, the operator cancels,
scope changes, or attendance required for an effect is unavailable. One review
is reused while its execution-critical inputs are unchanged; no per-read or
per-reboot confirmation is required inside the valid explicit goal scope.

`--attended` records attendance already established in the conversation. It
cannot manufacture presence. For every D1 effect the operator must remain able
to perform the existing physical recovery. Presence is unnecessary for D0.
Safe parking and automatic recovery are not claimed by this attended lane.

## Named scope

| Action | Tier | Fixed operation |
| --- | --- | --- |
| `identity` | D0 | root `id` and kernel release |
| `processes` | D0 | root PID, PPID, UID, state and process name census; no arguments/environment |
| `memory` | D0 | root `/proc/meminfo` and `/proc/vmstat` |
| `status-hud` | D0 | fixed bounded `/proc/meminfo`, two aggregate `/proc/stat` samples one second apart, and battery `type`, `capacity`, `status`, `temp` attributes |
| `mounts` | D0 | root `/proc/mounts` |
| `usb-state` | D0 | ordinary Android USB configuration/state property reads |
| `health` | D0 | existing exact rooted FYG8 boot/supporting hash and Android-health profile |
| `wifi-ipv4` | D0 | unprivileged wlan0 global IPv4 address and IPv4 unicast default-route membership in the main table and across tables |
| `wifi-current` | D0 | unprivileged primary Wi-Fi status and private comparison with one selected SSID |
| `wifi-code` | D0 | bounded digests of five fixed mounted Wi-Fi code and manifest files, plus the two fixed init service states |
| `wifi-rails` | D0 | fixed root observation of RC0’s two named PM8350 regulator class devices |
| `normal-reboot` | D1 | one selected-serial ordinary Android reboot, followed by bounded exact healthy return |

All profiles bind `SM-S906N/g0q/S906NKSS7FYG8`, the operator-owned private serial
and USB topology. They use the existing ADB client, private bounded raw captures
and target session lock. Initial and final identities must agree; D0 requires
the same boot. D1 requires the new healthy boot, exact original boot/supporting
hashes and Download absence. The read profiles are ordinary status interfaces;
this does not authorize arbitrary procfs/sysfs/debugfs/device-file reads.
Raw private output can contain identifiers and remains under `workspace/private`.

Each Wi-Fi grant selects one Wi-Fi action and uses the same exact-target
and boot brackets. All four require completed Android startup, a free target
session lease and no pending F1 or D1 owner. The three ordinary shell profiles
require UID 2000. Only `wifi-rails` uses UID 0 for the fixed sysfs observation
below. Each invocation checks the reviewed sources and the selected grant.
The [Wi-Fi D0 review](../../../workspace/public/src/device-action/bindings/s22plus_goal_wifi_d0_v5_review.json)
covers those four fixed reads. General actions and D1 reconciliation retain
their separate review.

The `wifi-ipv4` action uses three fixed iproute2 dumps. Each field is
`present`, `absent` or `unobserved`. Recognized access denial leaves that
field unobserved. Other command failures stop the invocation.

For `wifi-current`, the private grant binds the SHA-256 of the operator-selected
SSID bytes through `--ssid-sha256`. One fixed `cmd wifi status` read compares
a supported, quoted ASCII name on the phone when the connection line and
completed WifiInfo row agree. The filter exports the match classification and coarse
current security type. For a matching name it also reports the MHz value from
one unambiguous frequency field in that same row. A missing, malformed or
duplicate field, or any other name classification, yields an unobserved frequency. Ambiguous or unsupported output stays
unobserved. The action requests no saved credentials, scan, connection or packet transmission.
A matching name does not identify an individual access point.

For `wifi-code`, the ordinary shell hashes at most the first 8 MiB of each
of five regular files. The fixed paths are `/apex/com.android.wifi/apex_manifest.pb`,
`/apex/com.android.wifi/javalib/framework-wifi.jar`,
`/apex/com.android.wifi/javalib/service-wifi.jar`, `/system/bin/wificond`
and `/vendor/bin/hw/wpa_supplicant`. A missing or unreadable input or failed
pipeline gives `unobserved`. The other two outputs classify `init.svc.wificond`
and `init.svc.wpa_supplicant`. Only these digests and classifications cross
ADB. Comparing to a reference strictly shorter than 8 MiB permits a whole-file
equality check. This action observes the mounted artifacts and init properties.

For `wifi-rails`, resolve at most 384 regulator class links to identify the
two RC0 consumers. Require exactly one `vreg-0p9` link to RC0 from PM8350
L5 and one `vreg-1p8` link from L6. The RC0 platform OF node and both normal
regulator OF children must match the fixed FYG8 paths. Recheck the rail and
consumer identities around each sample. At each matched class device read only
the non-symlink attributes `state`, `microvolts` and `num_users`. Missing or
unreadable values, or values outside the fixed grammar, yield `unobserved`.
Ambiguous or unresolved identities stop the read. Only the two labelled rows
cross ADB. The result describes the driver and regulator core at sample time.
It does not measure electrical voltage or isolate an individual consumer's vote.

The status-HUD profile reads only `/sys/class/power_supply/battery/`'s four
named attributes, with bounded text prefixes and explicit unavailable markers.
It does not enumerate other supplies or read serials, uevent, charging controls,
thermal zones or GPU interfaces. Android availability does not establish native
boot availability. It loads no provider module and changes no charging setting.
CPU sampling sleep is observation spacing, not a reboot or mode transition.

No caller shell, root command text, device path, register, package, process kill,
service restart, module operation, security/configuration mutation, panic,
watchdog, dump, Download/Recovery, image or partition operation is accepted.
New action semantics require one scoped implementation/review; a different
research question using unchanged profiles does not require a new review.

## Effect and failure ownership

The existing shared S22+ target-session lock prevents concurrent F1/research
effects. Prospective Process-v2 F1 also publishes a durable exact-run owner
before Download intent. Named research D1 refuses a parked F1 owner, and F1
recovery requires the matching run/binding. Only validated CLOSED publication,
or a validated pre-effect abort with no Download intent or transfer start,
retires that owner. An interrupted owner publication remains blocking.
Activation review binds the existing P367 CLOSED/19 migration baseline and
confirms no current open authorized effect; historical claims are not counted
or rewritten. All future F1 runs must use the reviewed prospective owner path.
Existing consumed runs grant no new effects through owner absence. Each normal reboot records its fresh health and goal identity, then publishes
the shared pending record as the authoritative durable intent before its local
mirror and the single ADB dispatch. A fixed pending-intent record survives
host interruption and blocks new ordinary F1/research effects. The observer
waits at most 360 seconds for exact changed-boot health. Expected absent/offline
ADB enumeration during this requested reboot is observed within that window;
malformed/failed commands, unexpected identity or authorization state stop.
Once the exact serial/topology is online, a successful fixed nonroot
`getprop sys.boot_completed` read may return empty or `0` while booting; these
values wait within the same original deadline and one-second polling interval.
Only `1` enters the unchanged strict property and health checks. Any other
readiness value or failed raw capture stops; readiness alone proves no health.
Shell failures are not retried as ordinary boot settling.

Normal completion publishes the result before clearing the pending marker.
Failure closes the goal and retains intent/raw evidence. No candidate or reboot
is replayed. Read-only pending reconciliation may verify the exact changed
healthy boot and end recovery bookkeeping. It neither upgrades the failed
bounded action to PASS nor reopens the old goal. If that proof is unavailable,
the effect guard remains; required physical recovery must be separately handled
under its existing authority. Killing a host process is not device recovery.

This durable stop addresses uncertain D1 dispatch/completion and host cuts.
Its scope is the pending exact S22+ transaction, retirement is joined changed-
boot health or a separately reviewed recovery disposition, and review is
triggered by changes to action, target, observation or recovery semantics.

## Owner and usage

Owner: [s22plus_goal_research_v1.py](../../../workspace/public/src/scripts/revalidation/s22plus_goal_research_v1.py).
Review: [s22plus_goal_research_v1_review.json](../../../workspace/public/src/device-action/bindings/s22plus_goal_research_v1_review.json).

The foreground agent opens a grant with `--open-goal`, `--target-file` and
the necessary `--actions` subset, then uses `--grant` and `--action` for named
operations. Close the grant with `--grant … --close-goal` at completion or
cancellation; this never clears a pending effect. D1 additionally requires
`--attended`. `--reconcile` is a fixed
read-only health entry for an existing pending reboot; it never sends control.
Existing consumed manifests, journals and approvals are not modified or repinned.

Implementation qualification is host-only unless a separate connected run is
explicitly recorded. H0 fixtures do not prove unattended recovery or real
device behavior for every failure state.
