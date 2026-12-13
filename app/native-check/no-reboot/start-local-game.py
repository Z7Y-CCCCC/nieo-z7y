"""Start one local archive session. Windows runs the viewer, never Nieo.exe."""

import ctypes as ct
from ctypes import wintypes as wt
import os
from pathlib import Path
import queue
import re
import runpy
import subprocess
import sys
import threading
import time

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent.parent
ID = re.compile(r"lab-[A-Za-z0-9]{6}")
save_tools = runpy.run_path(str(HERE / "local-saves.py"))

# A WSL process is not a Windows child. Keep the launcher pipe private, and
# stop only this invocation of unshare --kill-child if the pipe goes away.
SUPERVISOR = """
import os, select, signal, subprocess, sys
def ending(*_):
    raise SystemExit(0)
for sig in (signal.SIGHUP, signal.SIGTERM, signal.SIGINT):
    signal.signal(sig, ending)
child = subprocess.Popen(
    ['/bin/bash', 'native-check/no-reboot/archive-lab.sh', 'client', *sys.argv[1:]],
    stdin=subprocess.DEVNULL, start_new_session=True)
try:
    while child.poll() is None:
        if select.select([0], [], [], .3)[0] and not os.read(0, 64):
            break
finally:
    if child.poll() is None:
        child.terminate()
        try:
            child.wait(4)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()
sys.exit(child.returncode)
"""


def single_instance():
    kernel = ct.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.argtypes = [ct.c_void_p, wt.BOOL, wt.LPCWSTR]
    kernel.CreateMutexW.restype = wt.HANDLE
    # Deliberately held until process exit, including during final cleanup.
    handle = kernel.CreateMutexW(None, False, r"Local\NieoArchive-Local-20261129")
    if not handle:
        raise ct.WinError(ct.get_last_error())
    return ct.get_last_error() != 183


def remember(path, lab):
    if not ID.fullmatch(lab):
        raise ValueError("本地存档编号无效。")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(lab.encode("ascii"))
    tmp.replace(path)


def watch(stream, events):
    # Never echo game output or record credentials, packets or player data.
    try:
        for line in iter(stream.readline, b""):
            line = line.strip()
            if line.startswith(b"ARCHIVE_LAB="):
                events.put(line.split(b"=", 1)[1].decode("ascii", "replace"))
            elif line.startswith(b"[probe] Opening unchanged Nieo.exe"):
                events.put("ready")
    finally:
        events.put("end")


def finish(proc, grace):
    try:
        return proc.wait(grace)
    except subprocess.TimeoutExpired:
        proc.terminate()
        try:
            return proc.wait(3)
        except subprocess.TimeoutExpired:
            proc.kill()
            return proc.wait()


def checkpoint(lab, quiet=False):
    try:
        target = save_tools["backup"](lab)
        if not quiet:
            print("本机加密备份已核对：", target.name)
    except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired):
        if not quiet:
            print("本次未能生成额外备份。原存档仍在本地环境内，请使用 Backup-Local-Save.cmd 复核。")


def periodic(lab, stop):
    while not stop.is_set():
        checkpoint(lab, True)
        if stop.wait(300):
            break


def run(save, wsl):
    lab = save.read_text(encoding="ascii").strip() if save.exists() else None
    if lab is not None and not ID.fullmatch(lab):
        raise ValueError(f"存档编号损坏，已停止以免覆盖。请检查：{save}")
    cmd = [str(wsl), "-d", "Ubuntu", "-u", "root", "--exec",
           "/usr/bin/python3", "-I", "-u", "-c", SUPERVISOR]
    if lab:
        cmd.append(lab)
    print("正在启动尼尔号 z7y 版本，请保留此窗口。")
    game = subprocess.Popen(cmd, cwd=PROJECT, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
    viewer = saver = None
    stop_saving = threading.Event()
    try:
        events = queue.Queue()
        threading.Thread(target=watch, args=(game.stdout, events), daemon=True).start()
        deadline = time.monotonic() + 180
        while True:
            if time.monotonic() > deadline:
                raise RuntimeError("启动超时，请检查 Ubuntu 和离线环境。")
            try:
                event = events.get(timeout=.3)
            except queue.Empty:
                if game.poll() is None:
                    continue
                event = "end"
            if event == "end":
                raise RuntimeError("未能启动。请检查 WSL 离线环境、存档目录，或是否已在运行。")
            if event == "ready":
                if not lab:
                    raise RuntimeError("未获得本地存档编号。")
                break
            if not ID.fullmatch(event) or (lab and event != lab):
                raise RuntimeError("本地存档编号不匹配，已停止。")
            if not lab:
                remember(save, event)
                lab = event
        print("正在打开游戏窗口。请只使用本地新建的账号；结束时关闭游戏窗口即可。")
        print("F7 / F9 调节音量，F8 静音。关闭后请等到本机备份完成。")
        saver = threading.Thread(target=periodic, args=(lab, stop_saving), daemon=True)
        saver.start()
        viewer = subprocess.Popen([sys.executable, "-I", str(HERE / "lab-viewer.py"),
                                   lab, "--stop-on-close"], cwd=PROJECT,
                                  stdin=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
        while viewer.poll() is None:
            if game.poll() is not None:
                # The viewer normally requests stop before its own cleanup.
                try:
                    viewer.wait(7)
                except subprocess.TimeoutExpired:
                    raise RuntimeError("游戏进程已提前退出。") from None
                break
            time.sleep(.25)
        if viewer.returncode:
            raise RuntimeError("游戏显示窗口未能正常运行，请确认 Python 可使用 Tk。")
        print("正在关闭本地游戏。")
    finally:
        stop_saving.set()
        if viewer is not None and viewer.poll() is None:
            finish(viewer, 0)
        game.stdin.close()
        finish(game, 8)
        game.stdout.close()
        if saver is not None:
            saver.join(42)
            checkpoint(lab)


def main():
    if not single_instance():
        print("尼尔号本地启动器已在运行，请切换到已有窗口。")
        return 0
    save = Path(os.environ["LOCALAPPDATA"]) / "NieoArchive" / "player.lab"
    run(save, Path(os.environ["SystemRoot"]) / "System32" / "wsl.exe")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("已停止启动器。")
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"尼尔号：{exc}")
        sys.exit(1)
