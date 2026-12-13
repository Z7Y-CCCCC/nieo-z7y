"""Small local save transport for Ubuntu. No save contents in argv or logs."""

import fcntl
import hashlib
import json
import os
import re
import stat
import sys

LIMIT = 16 * 1024 * 1024
BASE = "/var/tmp/nieo-wine-dlCu5i"
DIR = os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY
READ = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK


def check(fd, uid, directory=False):
    info = os.fstat(fd)
    kind = stat.S_ISDIR if directory else stat.S_ISREG
    if not kind(info.st_mode) or info.st_uid != uid or (not directory and info.st_nlink != 1):
        raise ValueError("Unexpected save file")
    return info


def main():
    action, lab, *args = sys.argv[1:]
    if action not in ("read", "inspect", "restore", "commit") or not re.fullmatch(r"lab-[a-zA-Z0-9]{6}", lab):
        raise ValueError("Unknown save or operation")
    if (action == "commit" and (len(args) != 1 or not re.fullmatch(r"[0-9a-f]{64}", args[0]))) or (action != "commit" and args):
        raise ValueError("Missing or unexpected save revision")
    busy = False
    if action != "read":
        base = os.open(BASE, DIR)
        check(base, 0, True)
        folder = os.open(lab, DIR, dir_fd=base)
        check(folder, 0, True)
        check(os.open(".archive-lab", READ, dir_fd=folder), 0)
        lock = os.open("lock", READ, dir_fd=folder)
        check(lock, 0)
        # The game and the restore utility must hold the very same inode lock.
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            if action != "inspect":
                return 12
            busy = True
        os.setgroups([])
        os.setgid(65534)
        os.setuid(65534)
    else:
        # Lab and base directories are intentionally searchable, not listable.
        folder = os.open(BASE, os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW)
        check(folder, 0, True)
        folder = os.open(lab, os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=folder)
        check(folder, 0, True)
    if os.geteuid() != 65534 or os.getegid() != 65534:
        raise PermissionError("Save IO must run unprivileged")
    state = os.open("state", DIR, dir_fd=folder)
    check(state, 65534, True)
    backend = os.open("backend", DIR, dir_fd=state)
    check(backend, 65534, True)
    try:
        old = os.open("users.json", READ, dir_fd=backend)
    except FileNotFoundError:
        if action != "restore":
            return 13
        old = None
    if old is not None:
        info = check(old, 65534)
        if action in ("read", "inspect", "commit"):
            if not 0 < info.st_size <= LIMIT:
                raise ValueError("Invalid save size")
            with os.fdopen(old, "rb") as stream:
                data = stream.read(LIMIT + 1)
            if len(data) != info.st_size:
                raise ValueError("Save changed")
            if action == "commit":
                if hashlib.sha256(data).hexdigest() != args[0]:
                    return 14
            else:
                if action == "inspect":
                    sys.stdout.buffer.write(b"1" if busy else b"0")
                sys.stdout.buffer.write(data)
                return 0
        else:
            os.close(old)
    data = sys.stdin.buffer.read(LIMIT + 1)
    if not 0 < len(data) <= LIMIT:
        raise ValueError("Invalid size")
    parsed = json.loads(data)
    if not (isinstance(parsed.get("users"), dict) and parsed["users"]
            and isinstance(parsed.get("gameData"), dict) and parsed["gameData"]):
        raise ValueError("No local character")
    tmp = ".restore-" + os.urandom(12).hex()
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=backend)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        # GM commits already have a verified Windows-encrypted checkpoint.
        # For manual restores keep an independent copy, not a hard link: a
        # failed replace must never leave users.json with two hard links.
        if action == "restore" and old is not None:
            previous = "before-restore-" + os.urandom(8).hex() + ".save"
            with os.fdopen(os.open("users.json", READ, dir_fd=backend), "rb") as source:
                size = check(source.fileno(), 65534).st_size
                if size > LIMIT:
                    raise ValueError("Save too large")
                snapshot = source.read(LIMIT + 1)
                if len(snapshot) != size:
                    raise ValueError("Save changed")
            handle = os.open(previous, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                             0o600, dir_fd=backend)
            with os.fdopen(handle, "wb") as out:
                out.write(snapshot)
                out.flush()
                os.fsync(out.fileno())
        os.replace(tmp, "users.json", src_dir_fd=backend, dst_dir_fd=backend)
        os.fsync(backend)
    finally:
        try:
            os.unlink(tmp, dir_fd=backend)
        except FileNotFoundError:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
