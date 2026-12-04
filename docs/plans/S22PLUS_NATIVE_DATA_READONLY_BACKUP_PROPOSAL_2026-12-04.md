# S22+ native_data read-only backup proposal

**Proposed scope for operator review, December 4.** The intended result is a
private, recoverable copy of the current installed Debian filesystem before
the M4 service-file experiment. Current target coverage is limited to named
foreground profiles. The [V22 census](../reports/S22PLUS_MAINLINE_ROOT_DELTA_V22_RUN_2026-12-02.md)
identifies extra names and changed package database rows without preserving
all their contents. The boot rollback restores Android's boot path.

## Proposed approval wording

> S22+ FYG8 한 대에서 현재 native_data의 ext4 메타데이터와 할당 블록을
> 읽어 이 PC의 비공개 저장소에 백업 1개를 만드는 범위를 승인합니다.
> 같은 대상에서 독립적으로 다시 읽어 대조하는 과정과 PC의 복원 시험을
> 포함합니다. 기기는 현재 Android 부팅을 유지하며 마운트·복구·쓰기·
> 재부팅·플래시 없이 진행합니다. 실기 파일 쓰기는 별도 승인 대상입니다.

This is the scope text for the proposed profile. Bind a future execution
statement to the actual reviewed reader, exact task, finite budget and private
destination after they have been qualified. No matching backup profile or M4
execution entry currently exists. This document does not register one.

## Capture and acceptance

1. Bind one SM-S906N/g0q/FYG8, original boot health, current boot identity,
   USB lane, the sealed partition identity and the expected ext4 geometry
   (50,189,568 blocks of 4,096 bytes). Select only the existing native_data
   block device from that binding. Exclude whole-LU, unrelated partitions,
   caller-selected device paths, flash and any repair. Android stays running.
2. Establish a quiescent, unmounted source with no writable holders and retain
   exclusive read-only ownership for the capture and second read. Verify
   clean ext4 state and the admitted feature set, including journal/orphan and
   bitmap integrity. Refuse a dirty journal, active writer, unsupported
   feature or inability to secure this source. Do not install tooling on the
   phone or modify a mount to obtain the snapshot. Actual stock-Android reader
   availability and exclusive ownership must be qualified before enrollment.
3. Derive the fixed, ordered allocation map from the validated source metadata.
   Export filesystem metadata and every allocated logical block, including
   allocated zero blocks. Only the declared native_data extent may be read.
   Free block contents are outside the backup. Bound the map and lengths
   before large reads, and receive files and manifests only on the local host
   with private permissions. Package databases, SSH keys, WLAN credentials and
   service data may be present. No contents go to public logs or external services.
4. Proposed run limits are one backup, two data passes, a 45-minute total
   window, at most 8 GiB of allocated data per pass and at most 16 GiB of
   aggregate data payload, plus a separately bounded 64 MiB of metadata reads.
   The large sparse file's logical length is 205,576,470,528 bytes. Check host
   capacity for staging and verification before capture. Validate timing and
   metadata overhead on the actual reader before adopting these proposed caps.
   Stop on overflow, timeout or disconnect. Retain incomplete results privately.
5. Reopen the allocation map, re-read source data independently and check
   ordered block offsets, lengths and bytes against the reconstructed image.
   Bind both passes to the same target, boot and filesystem. Check final target
   health. On the host verify the restored copy with read-only filesystem
   checking and a read-only ARM64 boot. Bind the checker to the restored
   handset tree or freshly authenticated inventory. A VM-only marker or an
   expectation derived solely from the received copy cannot authenticate it.
   Publish a completed backup only after raw evidence passes. Any future restore
   to the handset needs a separately qualified write operation.

## M4 operation to prepare after backup

One candidate transfer serves both mainline boots. On boot A, installed SysVinit
starts the fixed service which exclusively creates one new state file on the
admitted native_data path, writes a fresh run-bound value and synchronizes the
file and parent. Persist the authenticated digest on the host before clean
shutdown from RAM. After one ordinary reboot, boot B must take a read-only path
even if the first receipt or state file is missing. A fresh boot ID, the same
filesystem and digest, a clean superblock before any replay and zero B writes
prove retention. Only the original Android rollback and fresh health close the
owner. Never repeat a write or reboot to make up for missing evidence. The new
physical owner needs both-boot phase selection, a bounded kernel write window,
evidence decoding and independent review under the [M4 design](../operations/S22PLUS_RESIDENT_BOOT_DESIGN_V1.md).

### Conditional scope wording for the later M4 approval

> 위 백업의 원본 대조 및 복원 검증과 M4 후보의 독립 검토가 완료되면,
> 해당 후보 한 개로 S22+ 설치 Debian 서비스의 지정 파일 생성 1회,
> 정상 재부팅 1회, 두 번째 부팅의 읽기 전용 검증 및 원본 Android 복귀를
> 참관하는 범위입니다. 실제 승인문은 검증된 후보·백업·원본 Android·
> 제한 시간을 고정한 새 실행기가 발급합니다.

## Host evidence

The retained ARM64 disk has the target filesystem geometry. On a disposable
model, a normal e2image allocated-data copy passed filesystem checking and a
read-only boot but differed from the source on an allocated extent. The exact
comparison rejected it. A second model export copied every allocated range at
its original offset and represented zeros as sparse holes. The range-by-range
comparison, read-only filesystem check and read-only installed SysVinit boot
all passed on this model. The host used regular files. No handset backup was
taken. The [APT run report](../reports/S22PLUS_RESIDENT_APT_RETENTION_QEMU_2026-12-04.md)
records the evidence location.
