"""Check the closed VM transcript. Never interpret it as a device receipt."""
import re


def check(label, actual, expected):
    if actual != expected:
        raise ValueError(f"check={label} measured={actual} limit={expected}")


def verify(mode, raw, model):
    text = raw.decode(errors="replace").replace("\r", "")
    if mode in ('test','smoke','offline'):
        check('parent',text.count('DISK_ROOT parent=nullfs pinned=1'),2 if mode=='test' else 1)
        check('inner_filter',text.count('INNER_ROOT_FILTER_OK'),2 if mode=='test' else 1)
    restart = mode in ("test", "recover")
    check("scenario", mode in ("test", "smoke", "cut", "recover", "init", "offline"), True)
    events = ["SUPERVISOR phase=" + mode, "L1 nft rc=0", "RESCUE_LISTENING", "BRIDGE_READY"]
    if mode == "recover":
        events.extend(["EXT4-fs (sda41): recovery complete", "EXT4 journal_recovery_needed=1",
                       "GATED_MOUNT rw replay=1"])
    else:
        events.extend(["EXT4 journal_recovery_needed=0", "GATED_MOUNT rw replay=0"])
    events.append("ROOT_C created=" + ("0" if mode in ("cut","recover") else "1"))
    if mode == "cut":events.append("VM_CUT_COMMITTED")
    if mode == "init":
        events.extend(["GATE_CLOSED ", "RAM_END good=1"])
    else:
        events.extend([f"USERSPACE {mode} pid1=systemd", "ISOLATION_OK"])
    if mode in ("test", "cut"):
        events.extend(["VM_DNS A reply", "DNS_OK", "PRIVATE_HTTP_BLOCKED", "SIGNED_INDEX_OK", "SUDO_PLAN_ONLY",
                       "KERNEL_PIN_OK", "Unpacking tree"])
    if mode == "cut":events.append("VM_EXPIRY armed_s=")
    if mode == "recover":
        events.append("RECOVERY_BEGIN")
    if restart:
        events.extend(["PACKAGES_OK", "SERVER_READY " + mode, "REJOIN link=up", "SSH_USER_OK",
                       "SYSTEMD_STOP reaped=1 status=0", "RAM_RESTARTING_DISK supervisor_pid=1",
                       "USERSPACE restart pid1=systemd", "ISOLATION_OK", "DISK_RESTART_OK",
                       "PACKAGES_OK", "SERVER_READY restart", "SSH_USER_OK", "FLOOD_STARTED",
                       "RAM_RETURN ", "RAM_SUBTREE_KILL generation=1", "MEMORY generation=1", "oom_group_kill ",
                       "GATE_CLOSED ", "RAM_DRAINED ", "RAM_END good=1"])
    elif mode in ("smoke", "offline"):
        events.extend(["SERVER_READY "+mode, "REJOIN link=up", "SSH_USER_OK", "SYSTEMD_STOP reaped=1 status=0",
                       "GATE_CLOSED ", "RAM_END good=1"])
    cursor = 0
    for event in events:
        pos = text.find(event, cursor)
        if pos == -1:
            raise ValueError(f"check={event} measured=missing limit=ordered")
        cursor = pos + len(event)
    for key in ("SUPERVISOR phase=", "SSH_USER_OK", "ISOLATION_OK", "PACKAGES_OK",
                "GATE_CLOSED ", "RAM_END ", "REFUSE ", "CHECK command_line="):
        check(key, text.count(key), sum(e.startswith(key) for e in events))

    receipts = []

    def record(key, pattern):
        lines = [s for s in text.splitlines() if s.startswith(key + " ")]
        check(key, len(lines), 1)
        row = re.fullmatch(key + " " + pattern, lines[0])
        check(key + "_format", row is not None, True)
        receipts.append(lines[0])
        return tuple(map(int, row.groups()))

    def within(key, value, low, high):
        if not low <= value <= high:
            raise ValueError(f"check={key} measured={value} limit={low}..{high}")

    if restart:
        memory = text.split("MEMORY generation=1", 1)[1].split("CYCLE phase=restart", 1)[0]
        for key in ("oom_kill", "oom_group_kill"):
            rows = re.findall(rf"^{key} (\d+)$", memory, re.MULTILINE)
            check(key + "_rows", len(rows), 1)
            within(key, int(rows[0]), 1, 2**64 - 1)
        late, feeds = record("RAM_RETURN", r"late_ms=(\d+) feeds=(\d+) oom_kill=1")
        within("late_ms", late, 0, model.max_late_ms - 1)
        within("stress_feeds", feeds, model.return_s * 1000 // model.feed_ms - 2, 2**32 - 1)
    if mode != "cut":
        blocks, flushes = record("GATE_CLOSED", r"commands=\d+ blocks=(\d+) flushes=(\d+) pending=0 denied=0")
        within("blocks", blocks, 1, model.blocks)
        within("flushes", flushes, 1, model.flushes)
        if restart:
            margin, = record("RAM_DRAINED", r"margin_ms=(-?\d+)")
            within("margin_ms", margin, 0, model.drain_s * 1000)
        gap, = record("RAM_END", r"good=1 feeds=\d+ max_ms=(\d+)")
        within("feed_gap_ms", gap, 1, model.feed_ms + model.max_late_ms)
    if mode == "test":
        for key in ("UPDATE_FLUSHES", "INSTALL_FLUSHES"):
            n, = record(key, r"(\d+)")
            within(key,n,0,model.flushes)
    return dict(mode=mode, events=events, ram_mib=model.ram_mib,
                gate="server7-cut" if mode=="cut" else model.loader, receipts=receipts)


def network_time(raw):
    check('parent',raw.count(b'DISK_ROOT parent=nullfs pinned=1'),1)
    failed=b'CLOCK_NO_QUORUM_REFUSED'
    success=b'CLOCK_INDEPENDENT_OK'
    for tag in (failed,success,b'source=ntp peers='):
        check(tag.decode(),raw.count(tag),1)
    check('utc_order',raw.index(failed)<raw.index(b'source=ntp peers=')<raw.index(success)<raw.index(b'SYSTEMD_EXEC'),True)


def station(raw, model, resume=False):
    """The fixture checks an untrusted and a trusted chain before login."""
    network_time(raw)
    check("stop_ack",raw.count(b"OPERATOR_ARMED state=2"),1)
    if resume:
        check('budget_apt',raw.count(b'BUDGET_APT limit=1'),1)
        check("resume_sudo_unpacks",raw.count(b'Unpacking sudo'),0)
        proof=(b'RUNTIME_SUDO_OK', b'RESUMED_WITH_TREE')
    else:
        proof=(b'Unpacking sudo',b'RUNTIME_SUDO_OK', b'VM_DNS A reply',
               b'TLS_UNTRUSTED_REFUSED', b'https://mirror.test', b'TLS_TRUSTED_ACCEPTED')
    events = (b'L1 nft rc=0', b'RESCUE_LISTENING', b'INNER_MOUNTS_OK', b'INNER_ROOT_FILTER_OK', *proof, b'SERVER7_READY', b'STATION_HTTPS_SSH_OK',
              b'REVOKED_LOGIN_DENIED', b'KEY_READBACK_OK', b'RESTORED_LOGIN_OK', b'LATE_APT_REFUSED',
              b's7-warn.service: Deactivated successfully', b'Exiting container.',
              b'GATE_CLOSED', b'pending=0 denied=0', b'RAM_END good=1')
    cursor = 0
    for event in events:
        pos = raw.find(event, cursor)
        if pos < 0:
            raise ValueError(f'check={event.decode()} measured=absent limit=ordered')
        cursor = pos + len(event)
    for tag in (b'REFUSE ', b'RAM_FALLBACK', b's7-start.service: Failed'):
        check(tag.decode(), raw.count(tag), 0)
    rows = re.findall(rb"^GATE_CLOSED commands=\d+ blocks=(\d+) flushes=(\d+) pending=0 denied=0$",
                      raw.replace(b"\r", b""), re.MULTILINE)
    check("station_close_records", len(rows), 1)
    counters = dict(zip(("blocks", "flushes"), map(int, rows[0])))
    for key, value in counters.items():
        limit = getattr(model, key)
        if not 1 <= value <= limit:
            raise ValueError(f"check={key} measured={value} limit=1..{limit}")
    return counters


def heat(raw, model, mode):
    """Measure through verified read-only close on the independent RAM clock."""
    text=raw.decode(errors='replace').replace('\r','')
    network_time(raw)
    check('heat_mode',mode in ('heat-apt','heat-idle'),True)
    for name in ('RAM_FALLBACK','HEAT_END','CHECK command_line=', 's7-start.service: Failed'):
        check(name,text.count(name),0)
    def row(pattern):
        hits=re.findall(pattern,text,re.M)
        check('rows_'+pattern,len(hits),1)
        return tuple(map(int,hits[0]))
    start,busy,limit=row(r'^HEAT_LATCH start=(\d+) busy=(\d+) limit=(\d+)$')
    check('held_dpkg_lock',busy,int(mode=='heat-apt'))
    end,elapsed,ro,release,verified=row(r'^HEAT_CLOSE end=(\d+) elapsed=(\d+) ro=(\d+) release=(\d+) verified=(\d+)$')
    check('elapsed_ms',elapsed,end-start)
    check('disk_release',(ro,release,verified),(7,1,1))
    if not 0 < elapsed < limit:
        raise ValueError(f'check=heat_close measured={elapsed} limit={limit}')
    blocks,flushes=row(r'^GATE_CLOSED commands=\d+ blocks=(\d+) flushes=(\d+) pending=0 denied=0$')
    check('gate',0<blocks<=model.blocks and 0<flushes<=model.flushes,True)
    before='Unpacking tree' if busy else 'STATION_HTTPS_SSH_OK'
    cursor=0
    for tag in (before,'HEAT_LATCH',*(['Setting up tree'] if busy else []),
                'Exiting container.', 'HEAT_CLOSE','GATE_CLOSED','RAM_END good=1'):
        pos=text.find(tag,cursor)
        if pos<0:raise ValueError(f'check={tag} measured=absent limit=ordered')
        cursor=pos+len(tag)
    return dict(mode=mode,elapsed_ms=elapsed,limit_ms=limit,blocks=blocks,flushes=flushes)


def repair(text,repair):
    network_time(text)
    expected=b'SERVER7_DPKG_PENDING'
    check("automatic_configuration",b'Setting up tree' in text,False)
    for marker in (expected,b'RAM_DPKG_PENDING',b'REPAIR_LOGIN_OK',b'OPERATOR_ARMED state=2',b'RAM_END good=1'):
        check(marker.decode(),text.count(marker),1)
    check('closed',b'pending=0 denied=0' in text,True)


def revocation(text,mode):
    if mode=='withdraw-before':
        check('admission_wait',b'CLOCK_INDEPENDENT_OK' in text and b'RAM_FALLBACK check=permit ' in text,True)
    else:network_time(text)
    if mode=='silent':
        for mark in (b'STATION_HTTPS_SSH_OK',b'GATE_CLOSED',b'pending=0 denied=0',b'RAM_END good=1'):
            check(mark.decode(),text.count(mark),1)
        check('permits',text.count(b'NOTE lease-ms='),1)
        check('armed',text.count(b'OPERATOR_ARMED'),0)
        gap,=re.findall(rb'LEASE_CLOSED_RAM_ALIVE gap=(\d+)',text)
        check('drain_before_end',0<int(gap)<35000,True)
    else:
        sent,ro,verified,denied=map(int,re.findall(
            rb'WITHDRAW_END sent=(\d+) ro=(\d+) verified=(\d+) refused=(\d+)',text)[0])
        check('verified',verified,0)
        check('uncertain',b'RAM_END good=0' in text,True)
        if mode=='withdraw-before':
            check('no permit',b'NOTE lease-ms=' in text,False)
            check('sent',sent,0)
            check('admitted',b'SYSTEMD_EXEC' in text,False)
        else:
            busy,before=map(int,re.findall(rb'WITHDRAW_NOW busy=(\d) sent=(\d+)',text)[0])
            check('active',busy,int(mode=='withdraw-apt'))
            check('sealed',sent==before and before>0 and ro==7,True)
            check('service',b'Unpacking tree' in text if busy else b'STATION_HTTPS_SSH_OK' in text,True)


def old_parent(raw):
    # The kernel reports the superblock type of the actual mount parent.
    rows=re.findall(rb'REFUSE parent\.sb_magic line=\d+ measured=(\d+) limit=(\d+)',raw)
    check('prior_parent_records',len(rows),1)
    measured,limit=rows[0]
    check('prior_parent_tmpfs_vs_nullfs',(int(measured),int(limit)),(0x01021994,0x4e554c4c))
    check('prior_guest_started',b'SYSTEMD_EXEC' in raw,False)
    check('ram',b'RAM_FALLBACK' in raw,True)
