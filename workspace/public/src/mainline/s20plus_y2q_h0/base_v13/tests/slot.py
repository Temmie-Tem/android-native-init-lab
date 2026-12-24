"""Shared single VM slot, including board-loader tests."""
import fcntl
from pathlib import Path
import sys
import os
import subprocess as sp


def acquire():
    if not __debug__:
        raise RuntimeError("checks require enabled assertions")
    os.umask(0o077)
    os.nice(10)
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
    from config import LOCKS
    lock = LOCKS/'vm5.lock'
    fd = os.open(lock, os.O_NOFOLLOW | os.O_CREAT | os.O_RDWR, 0o600)
    sp.run(['flock', '-w', '1200', str(fd)], pass_fds=(fd,), check=True)
    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    return fd
