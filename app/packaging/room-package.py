"""Build and exercise the stand-alone optional relay, with no game assets or player state."""
from pathlib import Path
import hashlib, io, json, os, secrets, subprocess, sys, tempfile, threading, zipfile
import runpy, http.client

FILES = ('room-server.py','room.py','启动房间服.cmd','房间服说明.txt')
ZIP = 'z7y-room-server-1.1.0.zip'

def smoke(folder):
    api = runpy.run_path(str(folder/'room-server.py'))
    key = secrets.token_urlsafe(24)
    with api['Server'](0, key) as srv:
        worker = threading.Thread(target=srv.serve_forever, daemon=True)
        worker.start()
        def request(op, **kw):
            c = http.client.HTTPConnection('127.0.0.1',srv.server_port,timeout=8)
            try:
                c.request('POST','/z7y',json.dumps(dict(op=op,**kw)).encode(),
                          {'Origin':'http://127.0.0.1:41011','Content-Type':'application/json'})
                r = c.getresponse()
                assert r.status == 200 and r.getheader('Cache-Control')=='no-store'
                return json.loads(r.read())
            finally:c.close()
        try:
            host = request('create', createKey=key)
            code = host['code']
            guest = request('join', code=code)
            data = {'t':'say','map':1,'text':'飞船见！'}
            assert request('send',**host,seq=1,data=data)['ok']
            assert request('poll',code=code,**guest,ack=0,paired=True)['events']==[[1,data]]
            assert request('leave',**host)['ok'] and request('join',code=code)['closed']
        finally:
            srv.shutdown()
            worker.join(4)
    print('[ok] isolated four-file room service: create / join / Chinese chat / close')

def package(out):
    base = out/'z7y/app/friends'
    raw = io.BytesIO()
    with zipfile.ZipFile(raw,'w') as z:
        for n in FILES:
            src = base/n
            assert src.is_file() and not src.is_symlink()
            entry = zipfile.ZipInfo('z7y-room-server/'+n, (2026,12,13,0,0,0))
            entry.create_system=0
            entry.external_attr=0x20
            z.writestr(entry, src.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
    data=raw.getvalue()
    with tempfile.TemporaryDirectory(prefix='z7y-room-release-') as d, zipfile.ZipFile(io.BytesIO(data)) as z:
        assert z.testzip() is None and len(z.infolist())==len(FILES)
        z.extractall(d)
        smoke(Path(d)/'z7y-room-server')
    dest = out/ZIP
    dest.write_bytes(data)
    print('[ok]',ZIP,len(data),'bytes',hashlib.sha256(data).hexdigest())
    return dest

if __name__=='__main__':package(Path(sys.argv[1]).resolve())
