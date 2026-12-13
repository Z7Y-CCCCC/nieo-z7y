"""Per-game loopback controls. This process neither opens nor accepts a game socket from the network."""
import collections, hashlib, hmac, json, os, re, secrets, threading, time, webbrowser
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
HERE=Path(__file__).resolve().parent
def encode(o):return json.dumps(o,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
def required(ok):
    if not ok:raise ValueError('room message')
def integer(x,lo,hi):
    required(type(x) is int and lo<=x<=hi);return x
def clean(s,n):
    required(isinstance(s,str) and 0<len(s.encode())<=n and not re.search(r'[\0-\x1f\x7f<>]',s))
    return s
def public_event(m):
    # The allowlist is used on BOTH sides. No addresses, raw game packets,
    # local identifiers, profile data, filesystem paths or chat markup.
    required(type(m) is dict)
    t=m.get('t');required(t in ('visit','walk','say','ask','accept','end','ready','move'))
    out={'t':t}
    if t in ('visit','walk','say','ask'):
        out['map']=integer(m.get('map'),0 if t=='visit' else 1,9999)
    if t in ('visit','walk') and out['map']!=0:
        out.update(x=integer(m.get('x'),0,1279),y=integer(m.get('y'),0,799))
        if t=='visit':out.update(nick=clean(m.get('nick'),15),color=integer(m.get('color'),0,0xFFFFFF))
    if t in ('ask','accept','ready','move','end'):out['id']=integer(m.get('id'),1,2100000000)
    if t in ('ask','accept'):
        p=m.get('pet');required(type(p) is dict and type(p.get('moves')) is list and 1<=len(p['moves'])<=4)
        out['pet']={'id':integer(p.get('id'),1,9999),'level':integer(p.get('level'),1,100),
                    'moves':[integer(x,1,99999) for x in p['moves']]}
    elif t=='move':out.update(n=integer(m.get('n'),1,50),skill=integer(m.get('skill'),1,99999))
    elif t=='end':
        required(m.get('kind') in ('cancel','quit','timeout','busy','decline'))
        out['kind']=m['kind']
    elif t=='say':out['text']=clean(m.get('text'),120)
    return out
def local_command(m):
    op=m.get('op');required(op in ('invite','decline','cancel','accept','chat','skill','status'))
    out={'op':op}
    if op=='chat':out['text']=clean(m.get('text'),120)
    if op=='skill':out.update(n=integer(m.get('n'),1,50),skill=integer(m.get('skill'),1,99999))
    return out

class LocalHTTP(ThreadingHTTPServer):
    daemon_threads=True
    request_queue_size=12
    allow_reuse_address=False

class Endpoint(BaseHTTPRequestHandler):
    server_version='z7y'
    def log_message(self,*a):pass
    def reply(self,code,data=b'',mime='application/json; charset=utf-8'):
        self.send_response(code)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(data)))
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Cache-Control','no-store')
        self.send_header('Cross-Origin-Resource-Policy','same-origin')
        # Only the explicitly selected room-service worker can contact a custom endpoint.
        policy=("default-src 'none'; connect-src https: http://127.0.0.1:*; base-uri 'none'; frame-ancestors 'none'"
                if self.path=='/service.js' else
                "default-src 'self'; connect-src 'self' wss://0.peerjs.com https://0.peerjs.com; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; worker-src 'self'; object-src 'none'; frame-ancestors 'none'; form-action 'none'; base-uri 'none'")
        self.send_header('Content-Security-Policy',policy)
        self.end_headers()
        try:self.wfile.write(data)
        except (ConnectionError,OSError):pass
    def valid(self):
        r=self.server.room
        return self.headers.get('Host')==r.host and self.client_address[0]=='127.0.0.1'
    def do_GET(self):
        r=self.server.room
        if not self.valid() or self.path not in r.static:return self.reply(404)
        src,typ=r.static[self.path]
        try:data=src if isinstance(src,bytes) else src.read_bytes()
        except OSError:return self.reply(404)
        self.reply(200,data,typ)
    def do_POST(self):
        r=self.server.room
        self.connection.settimeout(8)
        if not self.valid() or self.path!='/rpc' or self.headers.get('Origin')!='http://'+r.host:
            return self.reply(403)
        try:
            if self.headers.get('Content-Type','').split(';',1)[0]!='application/json':return self.reply(400)
            n=int(self.headers.get('Content-Length',0))
            if not 0<n<=4096:return self.reply(413)
            m=json.loads(self.rfile.read(n))
            required(type(m) is dict)
            if not hmac.compare_digest(m.get('key',''),r.key):return self.reply(403)
            ans=r.rpc(m)
            self.reply(200,encode(ans))
        except (ValueError,TypeError,UnicodeError,RecursionError):self.reply(400)
        except (OSError,RuntimeError):self.reply(503)

class Room:
    def __init__(self,send):
        self.send=send;self.key=secrets.token_urlsafe(32)
        self.owner=None;self.heartbeat=0;self.stop=threading.Event();self.serial=0
        self.guard=threading.Condition(threading.RLock());self.q=collections.deque(maxlen=512)
        self.phase=None;self.server=None;self.host=None;self.rt=collections.deque()
        self.static={};self.last_open=0
    def start(self):
        with self.guard:
            if self.server:return self.url
            if self.stop.is_set():raise RuntimeError('game closed')
            for name,kind in [('index.html','text/html; charset=utf-8'),('room.css','text/css; charset=utf-8'),
                              ('room.js','text/javascript; charset=utf-8'),('service.js','text/javascript; charset=utf-8'),
                              ('peerjs.min.js','text/javascript; charset=utf-8')]:
                self.static['/' if name=='index.html' else '/'+name]=(HERE/name,kind)
            previews=HERE.parent/'gm/previews'
            index=json.loads((previews/'manifest.json').read_text(encoding='utf8'))
            grids=[]
            for g in index['grids']:
                n=g['file']
                if g['kind']=='pet' and re.fullmatch(r'pets-\d+-\d+\.webp',n):
                    self.static['/icons/'+n]=(previews/n,'image/webp');grids.append(g)
            self.static['/pets.json']=(encode(grids),'application/json')
            self.static['/favicon.ico']=(b'','image/x-icon')
            http=LocalHTTP(('127.0.0.1',0),Endpoint);http.room=self;self.server=http
            self.host='127.0.0.1:'+str(http.server_address[1]);self.url='http://'+self.host+'/#'+self.key
            threading.Thread(target=http.serve_forever,daemon=True).start()
            threading.Thread(target=self._watch,daemon=True).start()
            self.send({'op':'status'})
            return self.url
    def show(self):
        if time.monotonic()-self.last_open<1:return
        self.last_open=time.monotonic()
        url=self.start()
        if os.name=='nt':os.startfile(url)
        else:webbrowser.open(url)
    def _watch(self):
        while not self.stop.wait(2):
            with self.guard:
                if self.owner and time.monotonic()-self.heartbeat>30:self.drop()
    def drop(self):
        if self.owner is not None:
            self.owner=None;self.send({'op':'disconnect'})
            self.q.clear();self.serial+=1
            self.guard.notify_all()
    def close(self):
        self.stop.set()
        with self.guard:
            self.guard.notify_all()
        if self.server:self.server.shutdown();self.server.server_close()
    def event(self,m):
        try:
            target=m.get('to');event=m.get('data')
            if target not in ('ui','peer') or type(event) is not dict:return
            if target=='peer':event=public_event(event)
            elif event.get('t') not in ('state','notice','chat','turn','ready'):return
            with self.guard:
                if target=='peer' and not self.owner:return
                if target=='ui' and event['t']=='state':self.phase=event
                self.serial+=1
                self.q.append((self.serial,target,event,self.owner))
                self.guard.notify_all()
        except (ValueError,TypeError,KeyError,AttributeError):return
    def rpc(self,m):
        ident=m.get('tab');required(isinstance(ident,str) and re.fullmatch('[a-f0-9]{24}',ident))
        op=m.get('op')
        with self.guard:
            if self.stop.is_set():return {'closed':True}
            if self.owner==ident:self.heartbeat=time.monotonic()
            if op=='poll':
                here=integer(m.get('since'),0,2**53-1)
                if here==self.serial and here!=0:self.guard.wait(6)
                if self.stop.is_set():return {'closed':True}
                rows=[[k,ev] for i,k,ev,owner in self.q if i>here and (k=='ui' or owner==ident==self.owner)]
                return {'serial':self.serial,'events':rows,'state':self.phase,
                        'room':'mine' if self.owner==ident else 'other' if self.owner else 'off'}
            if op=='disconnect':
                if self.owner==ident:self.drop()
                return {'ok':True}
            if op=='join':
                if self.owner and self.owner!=ident:return {'busy':True}
                side=integer(m.get('side'),1,2)
                self.heartbeat=time.monotonic();self.owner=ident;self.q.clear();self.rt.clear()
                self.send({'op':'join','side':side})
                return {'ok':True}
            if op=='status':self.send({'op':'status'});return {'ok':True}
            required(self.owner is not None)
            now=time.monotonic()
            while self.rt and self.rt[0]<now-2:self.rt.popleft()
            required(len(self.rt)<120);self.rt.append(now)
            if op=='peer':
                required(ident==self.owner)
                self.send({'op':'peer','data':public_event(m.get('data'))})
            else:self.send(local_command(m))
            return {'ok':True}
