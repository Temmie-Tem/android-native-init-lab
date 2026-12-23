"""Check or initialize empty PC key directories. Never read or create keys."""
import argparse
import os
from pathlib import Path
import pwd
import stat
import sys

NAME = ".s22plus-base-v2"
ROLES = ("admin", "rescue", "release", "pins")


def outside_git(path):
    for folder in (path, *path.parents):
        try:
            (folder/".git").lstat()  # Includes linked-worktree files and broken links.
        except FileNotFoundError:
            continue
        raise ValueError("refusing a Git worktree")


def private_directory(parent, name, create):
    if create:
        try:
            os.mkdir(name, 0o700, dir_fd=parent)
        except FileExistsError:
            pass
    fd = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
    meta = os.fstat(fd)
    if meta.st_uid != os.getuid() or stat.S_IMODE(meta.st_mode) != 0o700:
        os.close(fd)
        raise ValueError("expected owner-only directory (0700)")
    return fd


def check_role(fd):
    for name in os.listdir(fd):
        meta = os.stat(name, dir_fd=fd, follow_symlinks=False)
        if (name == ".git" or not stat.S_ISREG(meta.st_mode) or meta.st_nlink != 1 or
                meta.st_uid != os.getuid() or stat.S_IMODE(meta.st_mode) not in (0o400, 0o600)):
            raise ValueError("unexpected entry or unsafe role file (require 0400 or 0600)")


def check_home(create=False):
    outside_git(Path.cwd().resolve(strict=True))
    if any(name in os.environ for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR")):
        raise ValueError("refusing a Git environment")
    if os.getuid() == 0 or os.getuid() != os.geteuid():
        raise ValueError("run as the unprivileged operator")
    home = Path(pwd.getpwuid(os.getuid()).pw_dir)
    if (not home.is_absolute() or home.resolve(strict=True) != home or
            os.environ.get("HOME") != str(home)):
        raise ValueError("wrong operator home")
    outside_git(home/NAME)
    for role in ROLES:
        outside_git(home/NAME/role)
    parent = os.open(home, os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY)
    try:
        st = os.fstat(parent)
        if st.st_uid != os.getuid() or st.st_mode & 0o022:
            raise ValueError("unsafe home ownership or permissions")
        root = private_directory(parent, NAME, create)
    finally:
        os.close(parent)
    try:
        if set(os.listdir(root)) - set(ROLES):
            raise ValueError("unexpected key directory entries")
        for role in ROLES:
            fd = private_directory(root, role, create)
            try:
                check_role(fd)
            finally:
                os.close(fd)
    finally:
        os.close(root)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--init", action="store_true", help="create missing private directories only")
    os.umask(0o077)
    try:
        check_home(parser.parse_args().init)
    except (OSError, ValueError) as error:
        sys.exit("REFUSED: " + (error.strerror if isinstance(error,OSError) else str(error)))
    print("PC key directories checked. No key contents accessed.")
