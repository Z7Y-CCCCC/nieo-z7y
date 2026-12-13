"""Reproducible, read-only server sources for the Windows build.

Copying and requiring dozens of small files across a Windows/Ubuntu mount is
expensive. The release reads one verified bundle and uses a content-addressed
Linux directory. The game directory, original client and saves are not inputs.
"""
import hashlib
import io
import os
import re
import stat
import sys
import tempfile
import zipfile
from pathlib import Path

DIRS = ("config", "core", "data", "game", "handlers", "servers", "utils")
NAME = re.compile(r"(?:config|core|data|game|handlers|servers|utils)/(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_-]+\.(?:lua|xml)")

def check(flag):
    if not flag:
        raise ValueError("Server source integrity check failed")

def sha(data):
    return hashlib.sha256(data).hexdigest()

def build(backend):
    """Read only the allowlisted, already staged server source tree."""
    target = io.BytesIO()
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=5) as z:
        for name in DIRS:
            folder = backend/name
            check(folder.is_dir() and not folder.is_symlink())
            for p in sorted(folder.rglob("*")):
                check(not p.is_symlink())
                if p.is_dir():
                    continue
                rel = p.relative_to(backend).as_posix()
                check(NAME.fullmatch(rel) and p.is_file())
                entry = zipfile.ZipInfo(rel, (2026, 12, 13, 0, 0, 0))
                entry.create_system = 3
                entry.external_attr = 0o100444 << 16
                z.writestr(entry, p.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=5)
    data = target.getvalue()
    check(0 < len(data) < 16 * 2**20)
    return data, sha(data)

def safe_entry(p, directory):
    st = p.lstat()
    mode = stat.S_ISDIR if directory else stat.S_ISREG
    check(mode(st.st_mode) and st.st_uid == 0 and not st.st_mode & 0o022)
    if not directory:
        check(st.st_nlink == 1)

def materialize(src, base, digest):
    check(os.geteuid() == 0 and re.fullmatch("[0-9a-f]{64}", digest))
    check(base.resolve() == base)
    safe_entry(base, True)
    check(src.is_file() and not src.is_symlink() and src.stat().st_size < 16 * 2**20)
    raw = src.read_bytes()
    check(sha(raw) == digest)
    dest = base/("server-" + digest)
    entries = {}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        info = z.infolist()
        check(0 < len(info) <= 512 and sum(i.file_size for i in info) <= 32 * 2**20)
        for i in info:
            check(NAME.fullmatch(i.filename) and i.filename not in entries)
            entries[i.filename] = z.read(i)
    check(set(n.split("/", 1)[0] for n in entries) == set(DIRS))
    if not os.path.lexists(dest):
        # Concurrent launches publish only a complete directory. Never
        # repair in place or touch any already existing player directory.
        with tempfile.TemporaryDirectory(prefix="z7y-bundle-", dir=base) as work:
            fresh = Path(work)/"ready"
            for rel, data in entries.items():
                path = fresh/rel
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("xb") as f:
                    f.write(data)
                path.chmod(0o444)
            for folder in [fresh, *(p for p in fresh.rglob("*") if p.is_dir())]:
                folder.chmod(0o755)
            try:
                fresh.rename(dest)
            except OSError:
                if not os.path.lexists(dest):
                    raise
    safe_entry(dest, True)
    # Re-validate every cached path and its bytes even on a warm start.
    seen = set()
    for folder, dirs, files in os.walk(dest, followlinks=False):
        for name in dirs:
            safe_entry(Path(folder)/name, True)
        for name in files:
            path = Path(folder)/name
            safe_entry(path, False)
            rel = path.relative_to(dest).as_posix()
            check(rel in entries and path.stat().st_size == len(entries[rel]) and path.read_bytes() == entries[rel])
            seen.add(rel)
    check(seen == entries.keys())
    return dest

if __name__ == "__main__":
    materialize(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
