"""Single-user GM workbench. The browser only sees a sanitized projection of the local save."""
import hashlib
import json
import os
import re
from pathlib import Path
import runpy
import secrets
import subprocess
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
NATIVE = ROOT / "native-check" / "no-reboot"
model = runpy.run_path(str(HERE / "model.py"))
saves = runpy.run_path(str(NATIVE / "local-saves.py"))
project = model["public_role"]


def actors(doc):
    return {key:u for key,u in doc["gameData"].items()
            if isinstance(u,dict) and str(key).isdecimal() and isinstance(u.get("pets"), list) and u["pets"]}


def encode(d):
    return json.dumps(d,ensure_ascii=False,allow_nan=False,separators=(",",":")).encode("utf-8")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def local_previews(build):
    """Serve only whitelisted, content-checked images. Never expose the QA directory."""
    directory = HERE / "previews"
    empty = dict(grids=[], scenes={}, stats={})
    try:
        index = json.loads((directory / "manifest.json").read_text(encoding="utf8"))
        if index.get("version") != 1 or index.get("build") != build:
            return empty, {}
        static, available = {}, set()
        for filename, expected in index["files"].items():
            if not re.fullmatch(r"[a-z0-9-]{1,90}\.webp", filename):
                continue
            path = directory / filename
            try:
                if path.is_symlink() or path.stat().st_size > 2500000:
                    continue
                blob = path.read_bytes()
            except OSError:
                continue
            if blob[:4] != b"RIFF" or blob[8:12] != b"WEBP" or digest(blob) != expected:
                continue
            available.add(filename)
            static["/previews/"+filename] = ("image/webp", blob)
        grids = [g for g in index["grids"] if g["file"] in available
                 and g["kind"] in ("item","pet","reward") and 1 <= g["cols"] <= 12
                 and 1 <= g["rows"] <= 12 and len(g["ids"]) <= g["rows"]*g["cols"]]
        scenes = {}
        for key, rows in index["scenes"].items():
            rows = [[name,caption] for name,caption in rows if
                    "frame-"+name+".webp" in available and "thumb-"+name+".webp" in available]
            if rows:
                scenes[key] = rows
        return dict(grids=grids,scenes=scenes),static
    except (OSError, KeyError, TypeError, AttributeError, ValueError):
        return empty, {}


class Workbench:
    def __init__(self, lab, catalog, *, allow_launch=False):
        if not saves["LAB"].fullmatch(lab):
            raise ValueError("本地环境编号不正确。")
        self.lab, self.catalog, self.allow_launch = lab,catalog,allow_launch
        self.history, self.selected, self.doc = [],None,None
        self.serial = secrets.token_hex(12)
        self.lock = threading.Lock()
        self.dirty_read = False

    def refresh(self, selected=None):
        raw,busy = saves["transfer"](self.lab,inspect=True)
        self.load(raw,busy,selected)

    def load(self, raw, busy, selected):
        doc = saves["validate"](raw)
        available = actors(doc)
        if not available:
            raise ValueError("未找到可用角色。请先进游戏完成建角并退出。")
        if selected is not None and selected not in available:
            raise ValueError("该角色已不在当前存档。请刷新。")
        self.doc, self.raw, self.busy = doc,raw,busy
        self.selected = selected or next(iter(available))
        self.history, self.dirty_read = [],False
        self.serial = secrets.token_hex(12)

    @property
    def user(self):
        return self.history[-1][0] if self.history else self.doc["gameData"][self.selected]

    def snapshot(self):
        return dict(role=self.selected,serial=self.serial,busy=self.busy,
            characters=[{"id":k,"nick":u.get("nick","未命名")} for k,u in actors(self.doc).items()],
            data=project(self.user),changes=[note for _,note in self.history],
            backups=[p.stem for p in saves["backups"](self.lab)[:12]], canLaunch=self.allow_launch)

    def disk_write(self, target):
        # The WSL side rechecks the exact old file under the SAME lock as the launcher.
        if self.busy:
            raise ValueError("游戏运行中，只可查看。请退出后刷新。")
        saves["validate"](target)
        if self.raw == target:
            raise ValueError("与当前存档相同，无须写入。")
        if not actors(saves["validate"](target)):
            raise ValueError("目标存档没有可读取的角色。")
        current, busy = saves["transfer"](self.lab,inspect=True)
        if busy:
            raise ValueError("游戏正在运行，请先关闭。草稿已保留。")
        if self.raw != current:
            raise ValueError("游戏已产生新存档。未覆盖，请刷新后重新编辑。")
        previous = saves["backup_bytes"](self.lab,current,exact=True)
        if saves["decode"](self.lab,previous) != current:
            raise ValueError("备份复核失败，没有写入。")
        saves["transfer"](self.lab, target, expected=digest(current))
        self.dirty_read = True
        verify, busy = saves["transfer"](self.lab,inspect=True)
        if verify != target:
            raise RuntimeError("已尝试写入，但重新读取不一致。不要重复提交，请先刷新并核对备份。")
        selected = self.selected if self.selected in actors(saves["validate"](target)) else None
        self.load(verify,busy,selected)
        return "已写入并重新读取核对。修改前的备份：" + previous.stem

    def api(self, msg):
        with self.lock:
            action = msg.get("action")
            if action == "ping":
                return {"ok":True}
            if action == "load":
                if self.doc is None or msg.get("refresh") is True:
                    self.refresh(msg.get("role"))
                return self.snapshot()
            if self.doc is None or self.dirty_read or msg.get("serial") != self.serial:
                raise ValueError("当前视图已经过期，请刷新后再操作。")
            message = ""
            if action == "backup":
                path = saves["backup"](self.lab)
                message = "磁盘存档已备份并校验：" + path.stem
            elif action == "inspect_backup":
                path = self.backup_path(msg.get("stamp"))
                raw = saves["decode"](self.lab,path)
                entries = actors(saves["validate"](raw))
                if not entries:
                    raise ValueError("备份中没有可读取的本地角色。")
                return dict(same=self.raw==raw,characters=[dict(nick=u.get("nick","未命名"),
                    id=k,coins=u.get("coins",0),party=len(u["pets"]),bank=len(u.get("storagePets") or []),
                    map=u.get("lastMapId") or u.get("mapID") or 1) for k,u in entries.items()])
            elif self.busy:
                raise ValueError("游戏运行中，只可查看和备份。退出后请刷新。")
            elif action == "change":
                if len(self.history)>=60:
                    raise ValueError("一次最多 60 项修改，请先保存或撤销。")
                self.history.append(self.catalog.apply(self.user, msg.get("edit")))
            elif action == "undo" and self.history:
                self.history.pop()
            elif action == "discard":
                self.history.clear()
            elif action == "commit" and self.history:
                if msg.get("role") != self.selected or msg.get("count") != len(self.history):
                    raise ValueError("草稿已改变，请重新确认。")
                doc = {**self.doc,"gameData":{**self.doc["gameData"],self.selected:self.user}}
                message = self.disk_write(encode(doc))
            elif action == "restore" and not self.history:
                path = self.backup_path(msg.get("stamp"))
                message = self.disk_write(saves["decode"](self.lab,path))
            elif action == "launch" and self.allow_launch and not self.history:
                if (saves["HOME"] / "player.lab").read_text(encoding="ascii").strip()!=self.lab:
                    raise ValueError("本地环境已改变，请重新打开 GM。")
                os.startfile(str(ROOT / "Start-Local-Game.cmd"))
                self.busy = True
                message = "已请求启动游戏。退出游戏后，请刷新存档再编辑。"
            else:
                raise ValueError("当前不能执行此操作，请先处理待保存的修改。")
            self.serial = secrets.token_hex(12)
            return dict(**self.snapshot(),message=message)

    def backup_path(self, stamp):
        for p in saves["backups"](self.lab):
            if p.stem==stamp:
                return p
        raise ValueError("未找到这份备份，可能已经轮换。请刷新。")


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*_):
        pass

    def send(self, code, mime, payload):
        self.send_response(code)
        picture = mime == "image/webp"
        self.send_header("Content-Type",mime if picture else mime+"; charset=utf-8")
        self.send_header("Content-Length",str(len(payload)))
        self.send_header("Cache-Control","private, max-age=1800" if picture else "no-store")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("X-Frame-Options","DENY")
        self.send_header("Content-Security-Policy",
            "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(payload)

    def json_reply(self,code,obj):
        self.send(code,"application/json",encode(obj))

    def do_GET(self):
        if self.headers.get("Host") != self.server.host:
            return self.send(403,"text/plain",b"Denied")
        if self.path not in self.server.static:
            return self.send(404,"text/plain",b"Not found")
        self.send(200,*self.server.static[self.path])

    def do_POST(self):
        srv = self.server
        if (self.path != "/api" or self.headers.get("Host") != srv.host
                or self.headers.get("Origin") != "http://"+srv.host
                or self.headers.get_content_type() != "application/json"
                or not secrets.compare_digest(self.headers.get("X-Workbench","").encode(),srv.key.encode())):
            return self.json_reply(403,{"error":"请从本机 GM 启动器重新打开。"})
        try:
            n = int(self.headers.get("Content-Length","0"))
            if not 1 <= n <= 16384:
                raise ValueError("请求大小异常。")
            msg = json.loads(self.rfile.read(n))
            if not isinstance(msg,dict):
                raise ValueError("操作格式无效。")
            srv.last = time.monotonic()
            if msg.get("action")=="catalog":
                return self.send(200,"application/json",srv.catalog_json)
            if msg.get("action")=="close":
                self.json_reply(200,{"ok":True})
                srv.stop.set()
                return
            data = srv.workbench.api(msg)
        except (ValueError, RuntimeError) as err:
            return self.json_reply(400,{"error":str(err)[:240]})
        except subprocess.TimeoutExpired:
            return self.json_reply(503,{"error":"读取或写入超时，请刷新核对游戏存档，不要重复保存。"})
        except (BrokenPipeError, ConnectionResetError):
            return
        except Exception:
            return self.json_reply(500,{"error":"本机读写异常，请检查 WSL 环境和存档备份，再刷新核对。"})
        self.json_reply(200,data)


class LocalServer(ThreadingHTTPServer):
    daemon_threads = False
    def __init__(self,workbench):
        super().__init__(("127.0.0.1",0),Handler)
        self.timeout = .75
        self.workbench = workbench
        self.stop = threading.Event()
        self.last = time.monotonic()
        atlas = json.loads((HERE / "content.json").read_text(encoding="utf8"))
        if atlas.get("build") != workbench.catalog.build:
            raise ValueError("内容索引与精灵资料的版本不一致，请重新生成目录。")
        previews, images = local_previews(workbench.catalog.build)
        self.catalog_json = encode(dict(**workbench.catalog.public(),atlas=atlas,previews=previews))
        self.key = secrets.token_urlsafe(32)
        self.host = "127.0.0.1:"+str(self.server_port)
        self.static = {"/":("text/html",(HERE/"index.html").read_bytes()),
                       "/style.css":("text/css",(HERE/"style.css").read_bytes()),
                       "/ui.js":("text/javascript",(HERE/"ui.js").read_bytes()),
                       "/atlas.js":("text/javascript",(HERE/"atlas.js").read_bytes()),
                       "/collection.js":("text/javascript",(HERE/"collection.js").read_bytes()),
                       "/base.js":("text/javascript",(HERE/"base.js").read_bytes()),
                       "/previews.js":("text/javascript",(HERE/"previews.js").read_bytes()),
                       "/previews.css":("text/css",(HERE/"previews.css").read_bytes()),
                       "/atlas.css":("text/css",(HERE/"atlas.css").read_bytes())}
        self.static.update(images)

    def get_request(self):
        sock,addr = super().get_request()
        sock.settimeout(20)
        return sock,addr

    def url(self):
        return "http://"+self.host+"/#"+self.key

    def run(self):
        while not self.stop.is_set() and time.monotonic()-self.last<180:
            self.handle_request()


def main():
    marker = saves["HOME"]/"player.lab"
    if not marker.exists():
        raise ValueError("还没有玩家存档。请先用 Start-Local-Game.cmd 建角，正常退出后再打开 GM。")
    lab = marker.read_text(encoding="ascii").strip()
    with LocalServer(Workbench(lab,model["Catalog"](),allow_launch=True)) as server:
        target=server.url()+(":saves" if sys.argv[1:]==["--saves"] else "")
        print("尼尔号 · z7y 版本 · 本机 GM 已启动。关闭页面后服务将自动退出。",flush=True)
        if not webbrowser.open(target,new=1):
            if sys.argv[1:] in (["--saves"],["--launcher"]):
                raise RuntimeError("没有打开浏览器，请先设置默认浏览器。")
            print("请在本机浏览器打开：",target)
        server.run()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (ValueError,OSError,RuntimeError) as e:
        print("无法启动 GM：",str(e))
        sys.exit(1)
