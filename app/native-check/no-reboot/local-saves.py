"""Encrypted, per-Windows-user backups of the offline game's single JSON save."""

import ctypes as ct
from ctypes import wintypes as wt
from datetime import datetime
import json
import os
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
HOME = Path(os.environ["LOCALAPPDATA"]) / "NieoArchive"
WSL = Path(os.environ["SystemRoot"]) / "System32" / "wsl.exe"
LAB = re.compile(r"lab-[A-Za-z0-9]{6}")
NAME = re.compile(r"\d{8}-\d{6}-\d{6}\.nieosave")
LIMIT = 16 * 1024 * 1024
KEEP = 12


class Blob(ct.Structure):
    _fields_ = [("size", wt.DWORD), ("ptr", ct.c_void_p)]


def protect(data, decrypt=False):
    """Use the current Windows profile, never a project key or a password file."""
    crypt = ct.WinDLL("crypt32", use_last_error=True)
    kernel = ct.WinDLL("kernel32")
    kernel.LocalFree.argtypes, kernel.LocalFree.restype = [ct.c_void_p], ct.c_void_p
    fn = crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    fn.argtypes = [ct.POINTER(Blob), ct.c_void_p, ct.c_void_p, ct.c_void_p,
                   ct.c_void_p, wt.DWORD, ct.POINTER(Blob)]
    fn.restype = wt.BOOL
    buf = ct.create_string_buffer(data)
    src = Blob(len(data), ct.addressof(buf))
    dst = Blob()
    if not fn(ct.byref(src), None, None, None, None, 1, ct.byref(dst)):
        raise ct.WinError(ct.get_last_error())
    try:
        return ct.string_at(dst.ptr, dst.size)
    finally:
        kernel.LocalFree(dst.ptr)


def validate(data):
    if not 0 < len(data) <= LIMIT:
        raise ValueError("存档大小异常。")
    try:
        doc = json.loads(data)
    except (ValueError, RecursionError):
        raise ValueError("存档内容不完整，已保留原文件。") from None
    if not isinstance(doc, dict) or not all(isinstance(doc.get(k), dict) and doc[k]
                                            for k in ("users", "gameData")):
        raise ValueError("没有可备份的本地角色。")
    if not all(isinstance(v, dict) for v in doc["gameData"].values()):
        raise ValueError("角色资料不完整。")
    return doc


def transfer(lab, data=None, *, inspect=False, expected=None):
    if not LAB.fullmatch(lab):
        raise ValueError("存档编号无效。")
    if inspect and data is not None:
        raise ValueError("不能在检查时写入存档。")
    op = ("inspect" if inspect else "read") if data is None else "restore"
    if expected is not None:
        if data is None or not re.fullmatch("[0-9a-f]{64}", expected):
            raise ValueError("存档版本无效。")
        op = "commit"
    if data is not None:
        validate(data)
    program = (HERE / "lab-save-io.py").read_text(encoding="utf-8")
    args = [str(WSL), "-d", "Ubuntu", "-u", "nobody" if op == "read" else "root",
            "--cd", "/", "--exec", "/usr/bin/python3", "-I", "-B", "-c", program, op, lab]
    if expected is not None:
        args.append(expected)
    result = subprocess.run(args, input=data or b"", stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                            timeout=100 if op in ("inspect","commit") else 40, creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode == 12:
        raise RuntimeError("游戏正在运行，请先完全关闭游戏，再刷新存档。")
    if result.returncode == 14:
        raise RuntimeError("磁盘存档已更新。没有覆盖，请刷新存档后重新操作。")
    if result.returncode == 13:
        raise RuntimeError("还没有本地存档，请先进入游戏建角，并正常退出。")
    if result.returncode:
        raise RuntimeError("无法访问对应的本地存档，未替换任何备份。")
    if op == "read":
        validate(result.stdout)
        return result.stdout
    if op == "inspect":
        if result.stdout[:1] not in (b"0", b"1"):
            raise RuntimeError("无法确认游戏运行状态。")
        validate(result.stdout[1:])
        return result.stdout[1:], result.stdout[:1] == b"1"


def backups(lab):
    if not LAB.fullmatch(lab):
        raise ValueError("本地编号无效。")
    folder = HOME / "Backups" / lab
    if not folder.is_dir():
        return []
    return sorted((f for f in folder.iterdir() if NAME.fullmatch(f.name)
                   and not f.is_symlink() and f.is_file()), reverse=True)


def decode(lab, path):
    if not 0 < path.stat().st_size <= LIMIT + 65536:
        raise ValueError("备份文件长度异常。")
    raw = protect(path.read_bytes(), True)
    marker = b"NIEOSAVE1:" + lab.encode("ascii") + b"\n"
    if not raw.startswith(marker):
        raise ValueError("备份与当前离线环境不匹配。")
    data = raw[len(marker):]
    validate(data)
    return data


def backup(lab):
    return backup_bytes(lab, transfer(lab))


def backup_bytes(lab, data, *, exact=False):
    validate(data)
    existing = backups(lab)
    if existing:
        try:
            old = decode(lab, existing[0])
            if old == data or (not exact and validate(old) == validate(data)):
                return existing[0]
        except (ValueError, OSError):
            pass
    packed = protect(b"NIEOSAVE1:" + lab.encode("ascii") + b"\n" + data)
    folder = HOME / "Backups" / lab
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / (datetime.now().strftime("%Y%m%d-%H%M%S-%f") + ".nieosave")
    tmp = path.with_suffix(".tmp")
    try:
        with tmp.open("xb") as out:
            out.write(packed)
            out.flush()
            os.fsync(out.fileno())
        if decode(lab, tmp) != data:
            raise ValueError("备份校验没有通过。")
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)
    for old in backups(lab)[KEEP:]:
        old.unlink(missing_ok=True)
    return path


def restore(lab, path):
    data = decode(lab, path)
    transfer(lab, data)
    if transfer(lab) != data:
        raise RuntimeError("写入后复核不一致，请先不要进入游戏。")


def main():
    lab = (HOME / "player.lab").read_text(encoding="ascii").strip()
    if sys.argv[1:] == ["backup"]:
        print("备份已校验：", backup(lab))
        return
    if sys.argv[1:] != ["restore"]:
        raise ValueError("请选择备份或恢复入口。")
    options = backups(lab)
    if not options:
        raise ValueError("尚没有这个存档的备份。")
    print("请关闭游戏。以下为当前 Windows 用户的本机备份，最新的排在前面。")
    for i, path in enumerate(options, 1):
        stamp = datetime.strptime(path.stem, "%Y%m%d-%H%M%S-%f")
        print(f"  {i:2}.  {stamp:%Y-%m-%d %H:%M:%S}")
    answer = input("输入要恢复的编号，直接回车取消：").strip()
    if not answer:
        return
    if not answer.isdecimal() or not 1 <= int(answer) <= len(options):
        raise ValueError("无效编号，已取消。")
    chosen = options[int(answer) - 1]
    decode(lab, chosen)
    if input("将替换当前进度并保留恢复前副本。输入 YES 确认：").strip() != "YES":
        print("已取消。")
        return
    restore(lab, chosen)
    print("恢复完成，已重新读取并核对。现在可以启动游戏。")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired, EOFError) as err:
        print("存档工具：", str(err) if isinstance(err, (ValueError, RuntimeError)) else "操作失败，请检查本机环境和备份。")
        sys.exit(1)
