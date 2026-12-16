# S22+ FYG8 V2 USB serial comparison and evidence gap

2026-12-16 · SM-S906N / g0q / S906NKSS7FYG8 · H0 only

**Held before candidate creation.** The static diff does not explain the
missing attachment. The existing station reader needs a working USB path.
No applicable V2 channel was found that could identify the last guest
stage after failed USB and the original owner's Android return. No new
guest code, VM qualification, readiness, approval, transfer or replay.
The last completed step was host verification of the evidence path.
There is no new guest stage or handset result.

## What would the serial comparison test?

Would [LISTENER_01](S22PLUS_V2_LISTENER_01_RUN_2026-12-16.md) still
enumerate with [LINK_01](S22PLUS_V2_LINK_01_RUN_2026-12-16.md)'s gadget
serial and corresponding host expectation? A positive would rule out
that value always preventing enumeration in this configuration. A
negative needs a guest stage to distinguish setup failure from a bound
but unconfigured controller. The [earlier timing comparison](S22PLUS_V2_USB_CAUSAL_DESIGN_2026-12-16.md)
shows why elapsed time cannot do that.

## Ordered static diff

I checked the closed operation, original return and seven health captures
for the pilot, BRIDGE_02, LINK_01 and LISTENER_01. I unpacked their APs,
located the Image, DTB and initramfs, and checked the embedded init and
all seven declarations with the [packaged identity reader](../../workspace/public/src/platform/controllers/fyg8_attended/usb_identity.py).
Recompiling both comparison inits reproduced the exact ARM64 executables
in the [LINK](../../workspace/public/src/device-action/bindings/s22plus_v2_link_catalog.json)
and [listener](../../workspace/public/src/device-action/bindings/s22plus_v2_listener_catalog.json)
catalogs. BRIDGE and LINK share the same init. The common helper block
from `static uint64_t deadline;` through `usb()` is byte-identical
(SHA-256 `375e8f6615e7c8a6c2c9fced93eeef1aaa27e25f33ee15694568dd3ce5424a68`).
This establishes the programmed order. Execution depth on LINK is unknown.

Both call `mx_begin()` before `usb()`. The UDC check comes **first**.
It repeats on `ENOENT` at 10 ms intervals up to the absolute 120 s
deadline, rejects multiple entries and requires the one expected name.
Both mount configfs at `/config`, enter `usb_gadget`, exclusively create
and enter `g0q-canary` (0700). Paths below are relative to that directory.

| Write | Attribute | LISTENER_01 | LINK_01 |
| ---: | --- | --- | --- |
| 1 | `idVendor` | `0x1d6b` | same |
| 2 | `idProduct` | `0x0104` | same |
| 3 | `bcdDevice` | `0x0100` | same |
| 4 | `bcdUSB` | `0x0200` | same |
| 5 | `bDeviceClass` | `0xef` | same |
| 6 | `bDeviceSubClass` | `0x02` | same |
| 7 | `bDeviceProtocol` | `0x01` | same |
| 8 | `max_speed` | `high-speed` | same |
| 9 | `strings/0x409/serialnumber` | station, 21 bytes | pilot, 23 bytes |
| 10 | `strings/0x409/manufacturer` | `Native Init Lab` | same |
| 11 | `strings/0x409/product` | `G0Q RAM Canary` | same |
| 12 | `configs/c.1/MaxPower` | `250` | same |
| 13 | `configs/c.1/bmAttributes` | `0x80` | same |
| 14 | `functions/ncm.usb0/dev_addr` | `canary_device_mac` | same bytes |
| 15 | `functions/ncm.usb0/host_addr` | `canary_host_mac` | same bytes |
| 16 | `UDC` | checked `canary_udc`, 11 bytes | same bytes |

Both create the language, configuration and function directories (0700)
just before writes 9, 12 and 14 respectively. Between 15 and 16 they
create `configs/c.1/ncm.usb0` with target `functions/ncm.usb0`. After
binding they configure `usb0` and return to `/`. The other six network
fields match exactly, including both IPs and netmask used outside configfs.
The integrated header also declares and checks a one-use route authorization
flag. Its caller sets it before `mx_begin()`. That difference is outside
configfs and is excluded from the proposed serial change.

Exact private values and the comparison script are in
`workspace/private/outputs/s22plus-v2-serial-h0-20261216-09FjGx/`.
`configfs.json` SHA-256 is `cb357f9726978cf745cee0905a212c2243158eadac5e126f83c4e8aeb3aeb1b7`.

## Can the kernel reject or shorten this serial?

The embedded Image is `7.2.11-g0q-ram-h0`, SHA-256
`3f23ce796895f70ab92cd9b8df52291c3125790ee45956c99be14cfbc819458c`.
Its embedded config matches the retained build. Recompiling the following
three objects with the saved build flags reproduced each object exactly.

* The write path in `fs/configfs/file.c` (lines 181–233) copies up to 4,095 bytes, appends
  a NUL and passes the copied length to the store. Guest `put()` writes
  exactly `strlen` bytes once, without newline or NUL. It propagates
  open/write errors, treats a short write as `EIO` and checks close.
* `drivers/usb/gadget/configfs.c` lines 113–136 and 781 and
  `include/linux/usb/gadget_configfs.h` lines 7–30 use `usb_string_copy`.
  Empty input returns `EINVAL`, more than 126 bytes returns `EOVERFLOW`,
  and allocation can fail with `ENOMEM`. The store copies the full C
  string, removes one final newline if present and returns the count.
  There is no alphanumeric-only filter. Neither serial contains a NUL,
  newline or non-ASCII byte. Both contain only letters, digits or hyphens.
* The descriptor code in `drivers/usb/gadget/usbstring.c` (lines 57–65) converts UTF-8 to UTF-16LE
  under the 126 limit in `include/uapi/linux/usb/ch9.h`. These inputs
  fit unchanged, yielding descriptors of 44 and 48 bytes including the header.
  No value-specific rejection or truncation follows. Runtime errors remain
  possible.

The [host matcher](../../workspace/public/src/scripts/revalidation/s22plus_mainline_access_v1.py)
accepted the [successful pilot](S22PLUS_V2_PILOT_01_RUN_2026-12-16.md)'s
indexed USB receipt under LINK's expectation and LISTENER's receipt under
the station expectation. It rejected both crossed pairs. BRIDGE expected
the station serial although its image contained the pilot value. LINK
corrected the expectation. All 117 LINK endpoint captures rechecked as
path absent, before descriptor comparison. The earlier 3,016 port samples
also showed no attachment. A host serial mismatch cannot explain that.

## Which evidence survives?

* In the [listener build](../../workspace/public/src/platform/controllers/fyg8_attended/listener/build_listener.py)
  the observation child returns 9 on any `usb()` error and 10 on peer or
  socket-pair failure. Only a successful peer path reaches `mx_fill`.
  Physical PID 1 requests return without exporting the child's status.
  The VM console status exists only under `STATION_VM`.
* The [station reader](../../workspace/public/src/scripts/revalidation/s22plus_early_station_v1.py)
  receives the 832-byte signed route report in the TLS hello. Replaying
  LISTENER's hello verified seven route events, one successful route write
  at +3,304 ms relative to observation start and a final configured state.
  The [route decoder](../../workspace/public/src/mainline/s22plus_canary_h0/max77705_route_record.py)
  has fixed event types and checks reserved bytes. The 27 signed station
  stages and LAN receipt follow the USB permit. None can carry a failed
  pre-USB trace home. The [L1 reader](../../workspace/public/src/platform/targets/s22plus_fyg8/sensors.py)
  consumes a complete measurement frame, with no persistent guest log.
* The shared kernel has `CONFIG_PSTORE` disabled. The separate
  [post-return reader](../../workspace/public/src/scripts/revalidation/s22plus_mainline_retention_v1.py)
  rejected both actual closed tasks offline with `not an instrumented mainline task`.
  Neither binds `retained_marker` or `udc_observation`. The former has
  fixed boot sites. The [ML049/050 UDC reader](../../workspace/public/src/mainline/s22plus_udc_observation_h0/decode.py)
  covers a bind callback and six scheduled state slots in a different
  [instrumented kernel scope](../operations/S22PLUS_MAINLINE_RAM_V1.md#ml049-retained-udc-observation).
  Its magic is absent from both packaged loader images. Replaying the
  [ML050 returned snapshot](S22PLUS_MAINLINE_ML050_RETENTION_ANALYSIS_2026-11-12.md)
  found zero authenticated frames in 2,097,136 bytes. Whether the writer
  committed anything remains unknown.

## Requested checkpoints and ARM64 fault matrix

No checkpoint was added. Each would need its own monotonic timestamp
and return code. These are missing tests, with no decoder passes claimed.

| Guest observation | Fault to inject and distinguish | ARM64 VM |
| --- | --- | --- |
| Available UDC list before configfs | Absent through deadline, multiple, unexpected name | Unrun |
| Gadget directory creation | Exclusive create fails | Unrun |
| Writes 1–15 above, individually | Write error or short count at each named path | Unrun |
| Function symlink | Link fails before bind | Unrun |
| Write 16, UDC bind | Bind fails after link | Unrun |
| UDC state through attach or timeout | Read error, never attached, attached but never configured | Unrun |
| Conditional COM_USB result | Gate skipped, write error, response failure | Unrun |
| Role and extcon if exposed | Missing interface versus failed read | Unrun |

Existing 200 ms peer polls call the route tick only with time remaining.
It skips state sampling when the adapter or initial sample is unavailable.
There is no independent wait for `configured`. Adding a blocking wait
would change the comparison and could prevent the conditional route.

**Cost and stop.** Reusing ML050 would require a different kernel producer,
a changed authenticated format and decoder, new owner and post-return
bindings, independent review, and evidence of survival across this return.
That exceeds a listener-only edit and the existing-channel constraint.
No harness revisions were attempted. The [listener scope](../operations/DEVICE_ACTION_CONTRACT_DETAILS.md#one-attended-fyg8-v2-station-release-listener)
is consumed. The next useful evidence is a matching V2 producer and reader
recovering a timed pre-authentication failure across original-owner return.
Keep the serial trial held until that and the fault matrix are demonstrated.
Stop at the first failing stage and preserve the original recovery owner.
