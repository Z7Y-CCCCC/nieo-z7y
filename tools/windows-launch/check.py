"""Run on an extracted, installed Windows 1.1.0 copy. Never open a character."""
import argparse
import os
from pathlib import Path
import runpy
import subprocess as sp
import sys
import time
from unittest.mock import patch


def events(api):
    class Trace:
        def __init__(self):
            self.events = []

        def start(self):
            self.events.append('on')

        def finish(self):
            self.events.append('off')

    trace = Trace()
    q = api['Notices'](trace)
    stream = [('status', 'AVAILABLE NEW'), ('status', 'ERROR wsl'),
              ('status', 'FAILED'), ('verify', 'VERIFIED'),
              ('install', 'PART engine 1 8'), ('install', 'READY NEW'),
              ('play', 'GAME_OPEN'), ('play', 'SAVING'),
              ('play', 'SAVED'), ('play', 'END'), ('gm', 'GM_OPEN')]
    for pair in stream:
        q.put(pair)
    assert [q.get_nowait() for _ in stream] == stream and q.empty()
    assert trace.events == ['on', 'off', 'on']
    test = api['Idle'](4000)
    assert test.seconds == 300
    with patch.object(sp, 'Popen', side_effect=OSError('test')):
        test.start()
        assert test.proc is None
    test.finish(final=True)
    with patch.object(sp, 'Popen', side_effect=AssertionError('unwanted respawn')):
        test.start()
    assert api['load_panel'](Path('missing-directory')) is None
    print('[ok] events, fresh install, error, no-restart, timer cap, fallback', flush=True)


def status(panel, q):
    start = time.perf_counter()
    panel.schedule(q, 'status')
    op, msg = q.get(timeout=135)
    assert op == 'status' and msg.startswith('READY '), 'Requires an existing Ubuntu installation'
    assert q.get(timeout=8) == ('status', 'END')
    return round(time.perf_counter() - start, 3)


def running():
    out = sp.check_output([str(Path(os.environ['SystemRoot']) / 'System32/wsl.exe'),
                           '--list', '--running', '--quiet'], timeout=45, creationflags=sp.CREATE_NO_WINDOW)
    return b'Ubuntu' in {n.strip() for n in out.replace(b'\x00', b'').splitlines()}


def measure(api, panel, assisted, seconds):
    import queue
    hold = api['Idle']()
    q = api['Notices'](hold) if assisted else queue.Queue()
    try:
        pre = running()
        first = status(panel, q)
        print('[trial] assist=%s UbuntuInitiallyRunning=%s first=%.3fs interval=%ds' %
              (assisted, pre, first, seconds), flush=True)
        if assisted:
            p = hold.proc
            assert p and p.poll() is None
        time.sleep(seconds)
        second_pre = running()
        if assisted:
            assert second_pre and p.poll() is None
        again = status(panel, q)
        print('[trial] stillRunning=%s second=%.3fs' % (second_pre, again), flush=True)
        if assisted:
            assert hold.proc is p
            q.put(('play', 'GAME_OPEN'))
            assert q.get_nowait() == ('play', 'GAME_OPEN')
            assert p.wait(10) == 0 and hold.proc is None
            q.put(('play', 'SAVED'))
            assert q.get_nowait() == ('play', 'SAVED')
            resumed = hold.proc
            assert resumed is not None and resumed is not p
    finally:
        hold.finish(final=True)
    if assisted:
        assert resumed.wait(10) == 0
        short = api['Idle'](2)
        short.start()
        try:
            assert short.proc.wait(20) == 0
        finally:
            short.finish(final=True)
        print('[ok] one idle child, release on game, resume on save, close and expiry', flush=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('folder', type=Path, help='outer folder containing z7y and 版本资料')
    ap.add_argument('--trial', choices=['plain', 'assisted'])
    ap.add_argument('--seconds', type=int, default=35)
    a = ap.parse_args()
    assert __debug__ and sys.platform == 'win32' and 15 <= a.seconds <= 180
    base = a.folder.resolve()
    api = runpy.run_path(str(base / '版本资料' / '启动辅助.py'))
    os.chdir(base / 'z7y')
    panel = api['load_panel'](Path.cwd())
    assert panel and panel.initial is None
    events(api)
    if a.trial:
        measure(api, panel, a.trial == 'assisted', a.seconds)
