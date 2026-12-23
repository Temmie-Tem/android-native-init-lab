"""Instrument only the paired copy of L2. Keep other profiles byte-identical."""
from s1 import only

def instrument(c):
    def sub(a,b):
        nonlocal c
        c=only(c,a,b)

    sub('    return !fstat(fd, &st) && S_ISBLK(st.st_mode) && st.st_rdev == dev &&\n'
        '           !ioctl(fd, BLKSSZGET, &logical) && logical == FS1_BLOCK &&\n'
        '           !ioctl(fd, BLKGETSIZE64, &size) && size == bytes &&\n'
        '           !ioctl(fd, BLKROGET, &readonly) && readonly == ro;', '''    if (fstat(fd, &st)) return reject(40,errno);
    if (!S_ISBLK(st.st_mode) || st.st_rdev != dev) return reject(41,ESTALE);
    if (ioctl(fd, BLKSSZGET, &logical)) return reject(42,errno);
    if (logical != FS1_BLOCK) return reject(43,ESTALE);
    if (ioctl(fd, BLKGETSIZE64, &size)) return reject(44,errno);
    if (size != bytes) return reject(45,ESTALE);
    if (ioctl(fd, BLKROGET, &readonly)) return reject(46,errno);
    if (readonly != ro) return reject(ro ? 47 : 48,EROFS);
    return 1;''')
    # Preserve short circuiting, first failure and cleanup even when the
    # outward API maps a failed close to EUCLEAN.
    sub('if (!l2_clean(part, p, 1)) return EUCLEAN;',
        'if (!l2_clean(part, p, 1)) return fault(49,EUCLEAN);')
    sub('|| !l2_clean(part, p, 1)) return EUCLEAN;',
        '|| !l2_clean(part, p, 1)) return fault(50,EUCLEAN);')
    sub('|| !l2_clean(part, p, 0))\n        return EUCLEAN;',
        '|| !l2_clean(part, p, 0))\n        return fault(51,EUCLEAN);')
    sub('int claim, rc = EIO;', '''int claim, rc = EIO;
    proof.pass = rw ? 2 : (mode == L2_CREATE ? 1 : 3);''')
    sub('noinit_itable")) goto release;', 'noinit_itable")) { fault(52,errno); goto release; }')
    sub('if (dir >= 0 && close(dir)) rc = EIO;', '''if (rc && !proof.reason) fault(53,rc);
        if (dir >= 0 && close(dir)) rc = fault(54,EIO);''')
    sub('if (root >= 0 && rw && syncfs(root)) rc = EIO;',
        '''if (rc && !proof.reason) fault(55,rc);
    if (root >= 0 && rw && syncfs(root)) rc = fault(56,EIO);''')
    for n,a,b in [(57,'if (root >= 0 && close(root)) rc = ','EIO'),
                  (58,'if (umount(L2_ROOT)) return ','EBUSY'),
                  (59,'if (claim < 0) return ','EBUSY'),
                  (60,'if (rw && fsync(claim)) rc = ','EIO'),
                  (61,'if (close(claim)) rc = ','EIO')]:
        sub(a+b+';',a+f'fault({n},{b});')
    sub('? 0 : EEXIST;', '? 0 : fault(62,EEXIST);')
    sub('if (fd < 0) return errno;', 'if (fd < 0) return fault(63,errno);')
    sub('''if (write(fd, p->nonce, 64) == 64 && !fsync(fd) && !fsync(dir)) rc = 0;
            else if (errno == ENOSPC) rc = ENOSPC;''','''ssize_t n = write(fd, p->nonce, 64);
            if (n != 64) rc = fault(64,n<0 ? errno : EIO);
            else if (fsync(fd)) rc = fault(65,errno);
            else if (fsync(dir)) rc = fault(66,errno);
            else rc = 0;''')
    sub('return close(fd) ? EIO : rc;', '''if (rc && !proof.reason) fault(67,rc);
    return close(fd) ? fault(68,EIO) : rc;''')
    sub('if (mode < L2_INSPECT || mode > L2_CREATE || !p || !l2_identity(disk, part, p))\n        return ESTALE;',
        'if (mode < L2_INSPECT || mode > L2_CREATE || !p || !l2_identity(disk, part, p))\n        return fault(69,ESTALE);')
    return c
