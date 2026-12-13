"""Private archive display transport. Runs under Ubuntu's nobody via stdin/stdout."""

import os
import re
import select
import stat
import struct
import sys
import time
import zlib

W, H = 1280, 800
BYTES = W * H * 4
LAB = re.compile(r"lab-[A-Za-z0-9]{6}")
KEY = re.compile(rb"key (Return|Tab|Escape|space|BackSpace|Left|Right|Up|Down|Delete)")


def state_directory(lab):
    if not LAB.fullmatch(lab) or os.geteuid() != 65534 or os.getegid() != 65534:
        raise PermissionError("Expected a private lab and the nobody account")
    flags = os.O_PATH | os.O_DIRECTORY | os.O_NOFOLLOW
    parent = os.open("/var/tmp/nieo-wine-dlCu5i", flags)
    for name, uid in ((lab, 0), ("state", 65534)):
        if os.fstat(parent).st_uid != 0:
            raise PermissionError("Unexpected lab owner")
        child = os.open(name, flags, dir_fd=parent)
        os.close(parent)
        parent = child
        if os.fstat(parent).st_uid != uid:
            raise PermissionError("Unexpected state owner")
    return parent


def pixels(raw):
    header = struct.unpack_from(">25I", raw)
    start = header[0] + header[19] * 12
    if not (100 <= header[0] <= 1024 and header[19] <= 1024
            and header[1:8] == (7, 2, 24, W, H, 0, 0)
            and header[11] in (24, 32) and header[12] == W * 4
            and header[14:17] == (0xff0000, 0xff00, 0xff)
            and start + BYTES == len(raw)):
        raise ValueError("Unexpected Xvfb pixel format")
    data = memoryview(raw)[start:]
    if header[11] == 32:
        return data
    # xwd on this Wine/Xvfb build reports a 5120-byte stride but packs the
    # first 3840 bytes of each row as 24-bit BGR. GDI needs 32-bit BGRX.
    # Respect both the pixel depth AND the padded row stride.
    dest = bytearray(BYTES)
    for start in range(0, BYTES, W * 4):
        row = data[start:start + W * 3].tobytes()
        end = start + W * 4
        dest[start:end:4] = row[0::3]
        dest[start + 1:end:4] = row[1::3]
        dest[start + 2:end:4] = row[2::3]
    return dest


def read_frame(state, last):
    fd = os.open("view.xwd", os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=state)
    with os.fdopen(fd, "rb") as f:
        info = os.fstat(fd)
        if not (stat.S_ISREG(info.st_mode) and info.st_uid == 65534
                and BYTES + 100 <= info.st_size <= BYTES + 13312):
            raise ValueError("Unexpected Xvfb file")
        tag = (info.st_ino, info.st_mtime_ns)
        if tag == last or abs(time.time() - info.st_mtime) > 5:
            return last, None
        return tag, pixels(f.read(info.st_size))


def valid(line):
    if line == b"stop" or KEY.fullmatch(line) or re.fullmatch(rb"text [A-Za-z0-9_.@-]{1,48}", line):
        return True
    match = re.fullmatch(rb"(click|move|down|up) ([0-9]{1,4}) ([0-9]{1,4})", line)
    return bool(match and int(match[2]) < W and int(match[3]) < H)


def publish(state, pending):
    # Link without replacing: don't drop the preceding frame's unread clicks.
    tmp = ".viewer-" + os.urandom(10).hex()
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=state)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(b"\n".join(pending) + b"\n")
        try:
            os.link(tmp, "input.txt", src_dir_fd=state, dst_dir_fd=state, follow_symlinks=False)
            pending.clear()
        except FileExistsError:
            pass
    finally:
        os.unlink(tmp, dir_fd=state)


def playback(state):
    """Forward only 44.1 kHz stereo PCM from this lab's software sink."""
    deadline = time.monotonic() + 15
    while True:
        try:
            fd = os.open("game.pcm", os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=state)
            break
        except FileNotFoundError:
            if time.monotonic() >= deadline:
                return
            time.sleep(.15)
    with os.fdopen(fd, "rb", buffering=0) as pipe:
        info = os.fstat(fd)
        if not (stat.S_ISFIFO(info.st_mode) and info.st_uid == 65534 and info.st_nlink == 1):
            raise ValueError("Expected the private audio pipe")
        while time.monotonic() < deadline:
            ready, _, _ = select.select([0, fd], [], [], 1)
            if 0 in ready:
                return
            if fd in ready:
                chunk = pipe.read(16384)
                if not chunk:
                    return
                sys.stdout.buffer.write(chunk)
                sys.stdout.buffer.flush()
                deadline = time.monotonic() + 15


def main():
    state = state_directory(sys.argv[1])
    if sys.argv[2:] == ["--audio"]:
        return playback(state)
    last, buf, pending = None, b"", []
    previous = None
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        if select.select([0], [], [], .035)[0]:
            chunk = os.read(0, 4096)
            if not chunk:
                return
            *lines, buf = (buf + chunk).split(b"\n")
            if len(buf) > 64:
                raise ValueError("Control line too long")
            for line in lines:
                if not valid(line):
                    raise ValueError("Invalid game control")
                if pending and line.startswith(b"move ") and pending[-1].startswith(b"move "):
                    pending.pop()
                if len(pending) >= 128:
                    raise ValueError("Control queue full")
                pending.append(line)
        if pending:
            stopping = b"stop" in pending
            publish(state, pending)
            if stopping and not pending:
                return
        try:
            last, frame = read_frame(state, last)
        except FileNotFoundError:
            continue
        if frame is not None:
            deadline = time.monotonic() + 20
            # Xvfb can publish the same 4 MB surface repeatedly during boot
            # and on paused screens. Keep input alive, but avoid encoding,
            # transporting and repainting an identical image.
            pixels_now = frame.tobytes() if isinstance(frame,memoryview) else frame
            if pixels_now == previous:
                continue
            previous = pixels_now
            data = zlib.compress(frame, 1)
            sys.stdout.buffer.write(struct.pack(">I", len(data)) + data)
            sys.stdout.buffer.flush()


if __name__ == "__main__":
    main()
