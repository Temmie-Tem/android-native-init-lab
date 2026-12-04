# S22+ Debian arm64 package lifecycle in QEMU

**Result — PASS, host VM.** One QEMU system process booted the retained ARM64
kernel three times against one writable sparse copy of the installed Debian
ext4 model. The guest requested two real machine reboots. The host did not
replace the disk or restart QEMU between stages. A RAM PID 1 ran the checks
in a child rooted in the installed Debian filesystem. The guest network was
disabled. The package source was the previously qualified local Debian arm64
archive for tree 2.2.1-1. Its SHA-256 was checked before installation.

| Boot | Action | Verified evidence |
| --- | --- | --- |
| A | Simulate then install the single local package using apt-get. | Initially absent. Installed version 2.2.1-1, tree ran and listed the test data, package audit clean. File and boot identity recorded on the disk. ext4 unmounted before reboot. |
| B | Recheck and run the retained tree, then remove it using apt-get. | A new boot ID, same independent data file, installed version and package verification passed. The removal simulation selected only tree. Its executable disappeared, dpkg reported no installed package, and audit passed. ext4 unmounted before reboot. |
| C | Mount the disk read-only and check the deletion. | A third distinct boot ID, no tree executable or installed state, clean package audit, and the original data value survived. Guest unmounted ext4 and powered off. |

The final filesystem passed host e2fsck -fn. The original retained disk still
matched the sparse digest recorded by the earlier [resident VM qualification](S22PLUS_RESIDENT_QEMU_QUALIFICATION_2026-12-03.md).
This exercise covers install and remove. Network repository acquisition, purge
of conffiles and a handset package transaction remain open.

The host also qualified allocated-block backup and restoration on a separate copy
of the original model for the [read-only backup proposal](../plans/S22PLUS_NATIVE_DATA_READONLY_BACKUP_PROPOSAL_2026-12-04.md).
Private raw serial output, guest program, package and kernel provenance, three
boot identities and restoration evidence are under
`workspace/private/outputs/s22plus-resident-m4-apt-h0-20261204/`.
