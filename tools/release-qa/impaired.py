"""Loopback-only fault fixture for z7y-room-server. Never used in the game."""
from pathlib import Path
import json
import runpy
import threading
import time


def start_fixture(root, key):
    api = runpy.run_path(str(root / 'friends' / 'room-server.py'))
    out = root / 'verification' / 'audit' / 'room-impaired.json'
    local = threading.local()
    lock = threading.Lock()
    lost = set()
    delayed = 0
    replayed = set()
    pending = {}

    class Fixture(api['Lobby']):
        def request(self, message):
            nonlocal delayed
            with lock:
                delayed += 1
                delay = (45, 80, 110, 65)[delayed % 4]
            time.sleep(delay / 1000)
            response = super().request(message)
            op = message.get('op')
            kind = (message.get('data') or {}).get('t')
            if op == 'poll':
                kinds = {v[1].get('t') for v in response.get('events', [])}
                kind = 'say' if 'say' in kinds else None
            event = (op, kind)
            if event in [('send', 'say'), ('send', 'move'), ('poll', 'say')]:
                ident = (message['seat'], message.get('seq', message.get('ack')))
                with lock:
                    if event not in lost:
                        pending[event] = ident
                        lost.add(event)
                        local.empty = True
                    elif pending.get(event) == ident:
                        replayed.add(event)
            return response

    class DelayedRequest(api['Request']):
        def do_POST(self):
            local.empty = False
            super().do_POST()

        def reply(self, code, value=None):
            if getattr(local, 'empty', False) and code == 200:
                # The operation was applied, but the response body did not reach
                # the browser. The production Worker must retry exactly this op.
                value = None
                local.empty = False
            super().reply(code, value)

    class LocalServer(api['Server']):
        def server_close(self):
            super().server_close()
            with lock:
                report = dict(loopback=True, externalWAN=False, delayMs=[45, 80, 110, 65],
                              delayedRequests=delayed, lostBodies=sorted(lost), replayed=sorted(replayed))
            out.write_text(json.dumps(report, indent=2) + '\n', encoding='utf8')

    srv = LocalServer(0, key)
    assert srv.server_address[0] == '127.0.0.1'
    srv.lobby = Fixture(key)
    srv.RequestHandlerClass = DelayedRequest
    return srv
