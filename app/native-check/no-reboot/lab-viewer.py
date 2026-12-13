"""Windows display and mouse/keyboard for one already-started offline archive lab."""

import argparse
from array import array
import ctypes as ct
from ctypes import wintypes as wt
from collections import deque
import os
from pathlib import Path
import re
import struct
import subprocess
import threading
import tkinter as tk
import zlib

W, H = 1280, 800
BYTES = W * H * 4
KEYS = {"Return", "Tab", "Escape", "space", "BackSpace", "Left", "Right", "Up", "Down", "Delete"}


def next_frame(stream):
    header = stream.read(4)
    if len(header) != 4:
        raise EOFError()
    size, = struct.unpack(">I", header)
    if not 0 < size <= BYTES + 4096:
        raise ValueError("Unexpected frame length")
    decoder = zlib.decompressobj()
    data = decoder.decompress(stream.read(size), BYTES + 1)
    if len(data) != BYTES or not decoder.eof or decoder.unused_data:
        raise ValueError("Incomplete display frame")
    return data


def bridge(lab, audio=False):
    if not re.fullmatch(r"lab-[a-zA-Z0-9]{6}", lab):
        raise ValueError("Expected a lab-XXXXXX archive identifier")
    program = Path(__file__).with_name("lab-viewer-bridge.py").read_text(encoding="utf-8")
    wsl = Path(os.environ["SystemRoot"]) / "System32" / "wsl.exe"
    return subprocess.Popen(
        [str(wsl), "-d", "Ubuntu", "-u", "nobody", "--cd", "/", "--exec",
         "/usr/bin/python3", "-I", "-u", "-c", program, lab, *(["--audio"] if audio else [])],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )


class WaveHeader(ct.Structure):
    _fields_ = [
        ("lpData", ct.c_void_p), ("dwBufferLength", wt.DWORD),
        ("dwBytesRecorded", wt.DWORD), ("dwUser", ct.c_size_t),
        ("dwFlags", wt.DWORD), ("dwLoops", wt.DWORD),
        ("lpNext", ct.c_void_p), ("reserved", ct.c_size_t),
    ]


def play_pcm(stream, stopped, volume, ready):
    """Play a bounded, private 4 x 30 ms queue without changing device volume."""
    mm = ct.WinDLL("winmm")
    handle = wt.HANDLE()
    fmt = struct.pack("<HHIIHHH", 1, 2, 44100, 176400, 4, 16, 0)
    mm.waveOutOpen.argtypes = [ct.POINTER(wt.HANDLE), wt.UINT, ct.c_void_p,
                               ct.c_size_t, ct.c_size_t, wt.DWORD]
    for name in ("waveOutWrite", "waveOutPrepareHeader", "waveOutUnprepareHeader"):
        getattr(mm, name).argtypes = [wt.HANDLE, ct.POINTER(WaveHeader), wt.UINT]
    mm.waveOutReset.argtypes = mm.waveOutClose.argtypes = [wt.HANDLE]
    if mm.waveOutOpen(ct.byref(handle), 0xFFFFFFFF, fmt, 0, 0, 0):
        raise OSError("No local playback device")
    size = 1323 * 4
    queue = deque()
    try:
        while not stopped.is_set():
            data = stream.read(size)
            if len(data) != size:
                return
            if len(queue) == 4:
                head, backing = queue[0]
                while not head.dwFlags & 1:
                    if stopped.wait(.004):
                        return
                if mm.waveOutUnprepareHeader(handle, ct.byref(head), ct.sizeof(head)):
                    raise OSError("Audio buffer busy")
                queue.popleft()
            gain = volume()
            if not gain:
                data = bytes(size)
            elif gain < 100:
                data = array("h", (int(v * gain / 100) for v in memoryview(data).cast("h"))).tobytes()
            buf = ct.create_string_buffer(data, size)
            header = WaveHeader(ct.addressof(buf), size)
            if mm.waveOutPrepareHeader(handle, ct.byref(header), ct.sizeof(header)):
                raise OSError("Audio buffer unavailable")
            queue.append((header, buf))
            if mm.waveOutWrite(handle, ct.byref(header), ct.sizeof(header)):
                raise OSError("Local playback failed")
            ready.set()
    finally:
        mm.waveOutReset(handle)
        for header, buf in queue:
            mm.waveOutUnprepareHeader(handle, ct.byref(header), ct.sizeof(header))
        mm.waveOutClose(handle)


def viewport(w, h):
    width = min(w, h * W // H)
    height = min(h, w * H // W)
    return (w - width) // 2, (h - height) // 2, width, height


class GamePointer:
    """Send button edges in order, coalescing only intermediate moves."""
    def __init__(self, send):
        self.send = send
        self.held = self.pending = None

    def input(self, action, px, py, rect):
        x, y, w, h = rect
        if action == "up" and self.held is None:
            return
        if not w or not h:
            if action == "up":
                self.release()
            return
        if not (x <= px < x+w and y <= py < y+h) and (action == "down" or self.held is None):
            return
        # Windows keeps delivering motion on a drag outside the frame. Keep
        # these coordinates inside this private display, including the release.
        sx = max(0, min(W-1, (px-x)*W//w))
        sy = max(0, min(H-1, (py-y)*H//h))
        point = f"{sx} {sy}"
        if action == "down":
            self.release()
            self.held = point
            self.pending = None
            self.send("down " + point)
        elif action == "up":
            self.held = point
            self.release()
        elif action == "move":
            self.pending = point
            if self.held is not None:
                self.held = point

    def flush(self):
        if self.pending is not None:
            self.send("move " + self.pending)
            self.pending = None

    def release(self):
        # The worker moves to the release coordinate before lifting the button.
        # A pending hover must not jump back to the previous point afterwards.
        self.pending = None
        if self.held is not None:
            self.send("up " + self.held)
            self.held = None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lab")
    parser.add_argument("--stop-on-close", action="store_true")
    args = parser.parse_args()
    user = ct.WinDLL("user32")
    gdi = ct.WinDLL("gdi32")
    user.SetProcessDPIAware()
    user.GetDC.argtypes, user.GetDC.restype = [wt.HWND], wt.HDC
    user.ReleaseDC.argtypes = [wt.HWND, wt.HDC]
    gdi.StretchDIBits.argtypes = [wt.HDC] + [ct.c_int] * 8 + [ct.c_void_p, ct.c_void_p, wt.UINT, wt.DWORD]
    # The private Xvfb image already uses top-down BGRA; no desktop capture.
    bmi = struct.pack("<IiiHHIIiiII", 40, W, -H, 1, 32, 0, BYTES, 0, 0, 0, 0)
    root = tk.Tk()
    title = "尼尔号 · z7y 版本　F6 好友联机"
    root.title(title + "　正在等待游戏画面…")
    root.configure(bg="#142541")
    width = min(W, root.winfo_screenwidth() - 60, (root.winfo_screenheight() - 110) * W // H)
    root.geometry(f"{width}x{width * H // W}")
    root.minsize(480, 300)
    canvas = tk.Frame(root, bg="#142541", takefocus=True)
    canvas.pack(fill="both", expand=True)
    loading=tk.Label(canvas,text="正在载入尼尔号…\n\n进入地图后按 F6，可与好友联机",font=("Microsoft YaHei UI",15),
                     bg="#142541",fg="#bbf8ee",justify="center")
    loading.place(relx=.5,rely=.5,anchor="center")
    canvas.focus_set()
    proc = bridge(args.lab)
    audio_stop, audio_ready, audio_failed = threading.Event(), threading.Event(), threading.Event()
    audio_proc = None
    volume, muted = 50, False
    audio_status = None

    def playback():
        nonlocal audio_proc
        try:
            audio_proc = bridge(args.lab, audio=True)
            play_pcm(audio_proc.stdout, audio_stop, lambda: 0 if muted else volume, audio_ready)
        except (OSError, ValueError):
            pass  # Sound is optional. Losing it must not close the game.
        finally:
            audio_failed.set()
            if audio_proc is not None:
                audio_proc.stdin.close()
                try:
                    audio_proc.wait(2)
                except subprocess.TimeoutExpired:
                    audio_proc.terminate()
                    audio_proc.wait()
                audio_proc.stdout.close()

    def set_title():
        if audio_failed.is_set():
            suffix = "　无声音输出"
        elif audio_ready.is_set():
            suffix = ("　静音" if muted or not volume else f"　音量 {volume}%") + "  ·  F7 −   F8 静音   F9 +"
        else:
            suffix = ""
        root.title(title + suffix)

    frames = deque(maxlen=1)
    dead = threading.Event()
    current = None

    def receive():
        try:
            while True:
                frames.append(next_frame(proc.stdout))
        except (OSError, EOFError, ValueError, zlib.error):
            dead.set()

    def send(line):
        if not dead.is_set():
            try:
                proc.stdin.write((line + "\n").encode("ascii"))
                proc.stdin.flush()
            except OSError:
                dead.set()

    mouse = GamePointer(send)

    def draw(event=None):
        if current is None:
            return
        hwnd = canvas.winfo_id()
        rect = viewport(canvas.winfo_width(), canvas.winfo_height())
        dc = user.GetDC(hwnd)
        if dc:
            try:
                gdi.StretchDIBits(dc, *rect, 0, 0, W, H, current, bmi, 0, 0x00CC0020)
            finally:
                user.ReleaseDC(hwnd, dc)

    def tick():
        nonlocal current, audio_status, loading
        if dead.is_set():
            root.title(title + "　未连接，请检查本地测试环境或重新启动")
            return
        if frames:
            status = (audio_ready.is_set(), audio_failed.is_set())
            if status != audio_status:
                audio_status = status
                set_title()
            frame=frames.pop()
            if loading is not None and len(set(frame[::997]))>25:
                loading.destroy();loading=None
            if loading is None:
                current=frame
                draw()
        mouse.flush()
        root.after(40, tick)

    def pointer(event, action="move"):
        if current is None:
            return
        if action == "down":
            canvas.focus_set()
        mouse.input(action, event.x, event.y, viewport(canvas.winfo_width(), canvas.winfo_height()))

    def key(event):
        nonlocal muted, volume
        if event.keysym=='F6':
            print('ROOM',flush=True);return 'break'
        # Tk on Windows: Ctrl and Alt. Mod1 can be Num Lock.
        if current is None or event.state & 0x20004:
            return
        if event.keysym in ("F7", "F8", "F9"):
            if event.keysym == "F8":
                muted = not muted
            else:
                volume = max(0, min(100, volume + (10 if event.keysym == "F9" else -10)))
                muted = False
            set_title()
            return "break"
        if event.keysym in KEYS:
            send("key " + event.keysym)
            return "break"
        if re.fullmatch(r"[a-zA-Z0-9_.@-]", event.char):
            send("text " + event.char)
            return "break"

    def close():
        mouse.release()
        if args.stop_on_close:
            send("stop")
        root.destroy()

    canvas.bind("<Expose>", draw)
    canvas.bind("<Configure>", draw)
    canvas.bind("<Motion>", pointer)
    canvas.bind("<ButtonPress-1>", lambda e: pointer(e, "down"))
    canvas.bind("<ButtonRelease-1>", lambda e: pointer(e, "up"))
    canvas.bind("<FocusOut>", lambda e: mouse.release())
    canvas.bind("<Unmap>", lambda e: mouse.release())
    root.bind("<KeyPress>", key)
    root.protocol("WM_DELETE_WINDOW", close)
    threading.Thread(target=receive, daemon=True).start()
    audio_thread = threading.Thread(target=playback, daemon=True)
    audio_thread.start()
    root.after(40, tick)
    try:
        root.mainloop()
    finally:
        audio_stop.set()
        if audio_proc is not None and audio_proc.poll() is None:
            audio_proc.stdin.close()
        audio_thread.join(3)
        if args.stop_on_close and not dead.is_set():
            dead.wait(2)
        try:
            proc.stdin.close()
        except OSError:
            pass
        try:
            proc.wait(3)
        except subprocess.TimeoutExpired:
            proc.terminate()
            proc.wait()


if __name__ == "__main__":
    main()
