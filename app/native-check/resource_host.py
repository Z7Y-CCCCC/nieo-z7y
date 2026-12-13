"""Loopback resource server for the unmodified original Nieo developer client."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import re
import time
from urllib.parse import unquote, urlsplit


PORT = 37777
MIMES = {
    ".swf": "application/octet-stream", ".manifest": "application/octet-stream",
    ".txt": "text/plain", ".version": "text/plain", ".xml": "application/xml",
    ".html": "text/html", ".css": "text/css", ".js": "application/javascript",
    ".wasm": "application/wasm", ".mp3": "audio/mpeg", ".mp4": "video/mp4",
    ".jpg": "image/jpeg",
}
ROOT = Path(os.environ["NIEO_ASSET_ROOT"]).resolve(strict=True)
LOCAL_IP = os.environ.get("NIEO_LOCAL_IP") == "1"
BOOT_GATE = os.environ.get("Z7Y_WAIT_BACKEND") == "1"
if not (ROOT / "nieo.manifest").is_file():
    raise RuntimeError("Expected the original NieoData directory")


class ResourceHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass  # Never write request queries or arbitrary control strings.

    def headers_for(self, status, mime, size, extra=()):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(size))
        self.send_header("Connection", "close")
        self.send_header("Cache-Control", "no-store")
        for name, value in extra:
            self.send_header(name, value)
        self.end_headers()
        self.close_connection = True

    def plain(self, status, content=b""):
        self.headers_for(status, "text/plain", len(content))
        if self.command != "HEAD":
            self.wfile.write(content)

    def do_HEAD(self):
        self.serve()

    def do_GET(self):
        self.serve()

    def serve(self):
        try:
            url = urlsplit(self.path)
            path = unquote(url.path, errors="strict")
            if url.netloc or url.scheme or not path.startswith("/"):
                raise ValueError("Expected a relative route")
        except ValueError:
            self.plain(400)
            return
        if path == "/_nieo_probe_ready":
            self.plain(200, b"NIEO_RESOURCE_PROBE_V1")
            return
        if BOOT_GATE:
            # The Windows executable may initialise graphics in parallel with
            # Lua, but no game resource is released until all listeners pass.
            end = time.monotonic() + 30
            while not Path("/tmp/z7y-game-ready").is_file():
                if time.monotonic() >= end:
                    self.plain(503)
                    return
                time.sleep(.03)
            if not Path("/tmp/z7y-asset-started").exists():
                Path("/tmp/z7y-asset-started").touch()
        path = "/index.html" if path == "/" else path
        parts = path[1:].split("/")
        if any(
            not p or p.endswith((".", " ")) or re.search(r'[<>:"\\|?*\x00-\x1f\x7f]', p)
            or re.match(r"^(?:CON|PRN|AUX|NUL|COM[0-9¹²³]|LPT[0-9¹²³])(?:\.|$)", p, re.I)
            for p in parts
        ):
            self.plain(400)
            return
        try:
            target = ROOT.joinpath(*parts).resolve(strict=True)
            target.relative_to(ROOT)
            mime = MIMES[target.suffix.lower()]
            if not target.is_file():
                raise FileNotFoundError
        except (OSError, KeyError, ValueError, RuntimeError):
            self.plain(404)
            print(f"[asset] 404 {path!r}", flush=True)
            return
        if LOCAL_IP and path == "/ip.txt":
            self.plain(200, b"127.0.0.1:1863")
            print("[asset] /ip.txt: sent candidate local address; client acceptance is separate", flush=True)
            return

        with target.open("rb") as src:
            size = os.fstat(src.fileno()).st_size
            start, end = 0, size - 1
            status = 200
            extra = [("Accept-Ranges", "bytes")]
            byte_range = self.headers.get("Range")
            if byte_range:
                match = re.fullmatch(r"bytes=(\d{1,19})-(\d{0,19})", byte_range)
                if match:
                    start = int(match[1])
                    end = min(end, int(match[2])) if match[2] else end
                if not match or start > end:
                    self.headers_for(416, mime, 0, [("Content-Range", f"bytes */{size}")])
                    return
                status = 206
                extra.append(("Content-Range", f"bytes {start}-{end}/{size}"))
            remaining = end - start + 1
            self.headers_for(status, mime, remaining, extra)
            try:
                if self.command != "HEAD":
                    src.seek(start)
                    while remaining:
                        chunk = src.read(min(remaining, 65536))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        remaining -= len(chunk)
            except (ConnectionResetError, BrokenPipeError):
                return  # A media reader may close an outstanding request.
            print(f"[asset] {status} {path!r} (original bytes)", flush=True)


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", PORT), ResourceHandler) as server:
        print(f"Native asset test: http://127.0.0.1:{PORT}/  ip.txt experiment={LOCAL_IP}", flush=True)
        server.serve_forever()
