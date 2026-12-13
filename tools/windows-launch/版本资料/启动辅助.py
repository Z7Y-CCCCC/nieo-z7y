"""Optional Windows entry point. Keep an already validated Ubuntu awake briefly.

The release folder stays unchanged. No permanent services or OS setting changes.
Closing our one-way pipe also ends the idle process if the panel exits abruptly.
"""
import hashlib
import importlib.util
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading

DESKTOP = '594eb6933b04c431d1d9ce95e10e7c8d7663d94faf355ffd2cbcbfa36faf2d34'
TIME_LIMIT = 300


class Idle:
    def __init__(self, seconds=TIME_LIMIT):
        self.lock = threading.Lock()
        self.closed = False
        self.proc = None
        self.seconds = max(1, min(int(seconds), TIME_LIMIT))

    def start(self):
        with self.lock:
            if self.closed or (self.proc is not None and self.proc.poll() is None):
                return
            self._release()
            try:
                self.proc = subprocess.Popen(
                    [str(Path(os.environ['SystemRoot']) / 'System32' / 'wsl.exe'),
                     '-d', 'Ubuntu', '--cd', '/', '--exec', '/usr/bin/python3',
                     '-I', '-S', '-B', '-c',
                     'import select,sys; select.select([0], [], [], int(sys.argv[1]))',
                     str(self.seconds)],
                    stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
            except (OSError, KeyError, ValueError):
                # A nonessential convenience cannot prevent the game from opening.
                self.proc = None

    def _release(self):
        p, self.proc = self.proc, None
        if p is None:
            return
        try:
            p.stdin.close()
        except OSError:
            pass
        return p

    def finish(self, final=False):
        with self.lock:
            self.closed = self.closed or final
            p = self._release()
        if p is not None:
            try:
                p.wait(timeout=1.5)
            except (subprocess.TimeoutExpired, OSError):
                # No distro shutdown or process-wide termination. EOF, then the
                # Linux-side time limit, bound even an abnormal panel exit.
                pass


class Notices(queue.Queue):
    """Preserve every unmodified launcher event, including errors and retries."""
    def __init__(self, idle):
        super().__init__()
        self.idle = idle

    def put(self, item, *args, **kwargs):
        super().put(item, *args, **kwargs)
        op, message = item
        if (op in ('status', 'install') and message.startswith('READY ')) or (
                op == 'play' and message == 'SAVED'):
            self.idle.start()
        elif op == 'play' and message == 'GAME_OPEN':
            self.idle.finish()


def load_panel(base):
    script = base / 'app' / 'packaging' / 'desktop.py'
    if (not script.is_file() or script.is_symlink() or
            hashlib.sha256(script.read_bytes()).hexdigest() != DESKTOP):
        return None
    spec = importlib.util.spec_from_file_location('z7y_desktop', script)
    panel = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(panel)
    return panel


def main():
    try:
        panel = load_panel(Path.cwd())
    except (ImportError, OSError, ValueError):
        return 70
    if panel is None:
        return 70
    idle = Idle()
    try:
        panel.initial = Notices(idle)
        panel.schedule(panel.initial, 'status')
        return panel.main()
    finally:
        idle.finish(final=True)


if __name__ == '__main__':
    sys.exit(main())
