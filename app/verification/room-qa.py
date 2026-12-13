"""Non-player fixture for browser-to-native semantic loop; only synthetic characters."""
from pathlib import Path
import sys,json,runpy,threading,time,secrets,subprocess,contextlib,queue
root=Path(__file__).resolve().parents[1]
lib=runpy.run_path(str(root/'verification/check-room.py'))
Room=runpy.run_path(str(root/'friends/room.py'))['Room']
def output(m):print(json.dumps(m,ensure_ascii=False),flush=True)
native='--native' in sys.argv
@contextlib.contextmanager
def actual():
    proc=subprocess.Popen(['wsl.exe','-d','Ubuntu','-u','root','--exec','/usr/bin/python3','-I','-B','-u','-X','utf8',
        'verification/native-room-qa.py','--browser'],cwd=root,stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    lock=threading.Lock();responses=queue.Queue()
    def signal(m):
        with lock:proc.stdin.write((json.dumps(m,separators=(',',':'))+'\n').encode());proc.stdin.flush()
    class Client:
        def __init__(self,i):self.i=i;self.on_event=None
        def push(self,m):signal({'i':self.i,'event':m})
        def click(self,x,y):signal({'i':self.i,'click':[x,y]})
    ps=[Client(0),Client(1)]
    def read():
        for raw in proc.stdout:
            if not raw.startswith(b'{'):continue
            m=json.loads(raw)
            if 'event' in m:
                p=ps[m['i']]
                if p.on_event:p.on_event(m['event'])
            elif 'clients' in m:responses.put(m)
            elif m.get('loggedIn'):responses.put({'ready':True})
        responses.put({'failed':True})
    def dump():
        signal({'state':True});return responses.get(timeout=15)
    ps[0].dump=dump;ps[0].capture=lambda:signal({'mapSample':True})
    ps[0].ready=lambda:responses.get(timeout=400)
    thread=threading.Thread(target=read,daemon=True);thread.start()
    try:yield ps
    finally:
        if proc.poll() is None:
            try:signal({'finish':True})
            except OSError:pass
        proc.stdin.close()
        try:proc.wait(110)
        except subprocess.TimeoutExpired:proc.terminate();proc.wait(15)
        thread.join(2);proc.stdout.close()
        if proc.returncode:raise RuntimeError('Disposable client test failed')
with (actual() if native else lib['pair']()) as ps:
    rooms=[];service=None
    try:
        for p in ps:
            r=Room(p.push);p.on_event=r.event;r.start();rooms.append(r)
        info={'urls':[r.url for r in rooms]}
        if '--server' in sys.argv:
            key=secrets.token_urlsafe(20)
            service=runpy.run_path(str(root/'friends/room-server.py'))['Server'](0,key)
            threading.Thread(target=service.serve_forever,daemon=True).start()
            info.update(service='http://127.0.0.1:%d/z7y'%service.server_port,createKey=key)
        output(info)
        for row in sys.stdin:
            m=json.loads(row)
            op=m['op']
            if op=='done':break
            if native:
                if op=='wait':output(ps[0].ready())
                if op=='dump':output(ps[0].dump())
                if op=='click':ps[m['i']].click(m['x'],m['y'])
                if op=='capture':ps[0].capture()
                continue
            if op=='enter':
                ps[m['i']].qa(2001,0,m['map'],370,265)
            if op=='walk':
                ps[m['i']].qa(2101,0,m['x'],m['y'],0)
            if op=='ready':
                for p in ps:p.qa(2404)
            if op=='dump':
                output({'clients':[{'packets':p.packets[-40:],'position':p.state.get('map'),'phase':p.state.get('phase')} for p in ps]})
    finally:
        for r in rooms:r.close()
        if service:service.shutdown();service.server_close()
