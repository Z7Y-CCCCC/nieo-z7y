"""Optional z7y room service. Private pairs only. No player database, analytics, GM routes or upstream sockets.
Use behind your own HTTPS endpoint. A plain loopback endpoint is only for local tests / the local front-end proxy.
"""
import argparse, collections, getpass, hmac, json, os, re, runpy, secrets, threading, time
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
api=runpy.run_path(str(Path(__file__).resolve().with_name('room.py')))
public_event,encode,integer,required=(api[n] for n in ('public_event','encode','integer','required'))
class Pair:
    def __init__(self):
        self.seats=[secrets.token_urlsafe(32),None]
        self.queues=[collections.deque(),collections.deque()]
        self.last=[time.monotonic(),0];self.moves=[0,0];self.credits=[collections.deque(),collections.deque()]
        self.created=time.monotonic();self.stopped=False
    def dead(self,now):
        return self.stopped or (now-self.created>6*3600) or ((now-self.created>600) if not self.seats[1] else False) or any(tok and now-t>55 for t,tok in zip(self.last,self.seats))
class Lobby:
    def __init__(self,host_key):
        if not isinstance(host_key,str) or not 12<=len(host_key.encode())<=160:raise ValueError('创建口令请使用 12–160 字节。')
        self.key=host_key.encode();self.pairs={};self.cv=threading.Condition();self.requests=collections.deque()
    def clear(self):
        now=time.monotonic()
        for code,pair in list(self.pairs.items()):
            if pair.dead(now):pair.stopped=True;del self.pairs[code];self.cv.notify_all()
    def request(self,m):
        required(type(m) is dict)
        with self.cv:
            now=time.monotonic();self.clear()
            op=m.get('op');code=m.get('code')
            if op in ('create','join'):
                while self.requests and self.requests[0]<now-60:self.requests.popleft()
                required(len(self.requests)<100);self.requests.append(now)
            if op=='create':
                key=m.get('createKey')
                required(isinstance(key,str) and hmac.compare_digest(self.key,key.encode('utf8')))
                required(len(self.pairs)<16)
                code=secrets.token_hex(12)
                p=self.pairs[code]=Pair()
                return {'code':code,'seat':p.seats[0]}
            required(isinstance(code,str) and re.fullmatch('[0-9a-f]{24}',code))
            p=self.pairs.get(code)
            if not p:return {'closed':True}
            if op=='join':
                if p.seats[1]:return {'busy':True}
                p.seats[1]=secrets.token_urlsafe(32);p.last[1]=now
                self.cv.notify_all()
                return {'seat':p.seats[1]}
            seat=m.get('seat')
            required(isinstance(seat,str) and len(seat)==43)
            i=next((n for n in (0,1) if p.seats[n] and hmac.compare_digest(seat,p.seats[n])),None)
            required(i is not None)
            p.last[i]=now
            if op=='leave':
                p.stopped=True;self.clear();return {'ok':True}
            if op=='poll':
                ack=integer(m.get('ack'),0,2**40-1);q=p.queues[i]
                required(ack<=p.moves[1-i])
                while q and q[0][0]<=ack:q.popleft()
                if not q and bool(p.seats[1])==m.get('paired',False):
                    self.cv.wait_for(lambda:bool(q) or p.stopped or bool(p.seats[1])!=m.get('paired',False),timeout=12)
                return {'closed':p.stopped,'paired':bool(p.seats[1]),'events':list(q)[:40]}
            required(op=='send' and p.seats[1])
            seq=integer(m.get('seq'),1,2**40-1)
            if seq==p.moves[i]:return {'ok':True}
            required(seq==p.moves[i]+1 and len(p.queues[1-i])<192)
            recent=p.credits[i]
            while recent and recent[0]<now-2:recent.popleft()
            required(len(recent)<80);recent.append(now)
            data=public_event(m.get('data'))
            p.queues[1-i].append((seq,data));p.moves[i]=seq;self.cv.notify_all()
            return {'ok':True}

class Request(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def origin(self):return re.fullmatch(r'http://127\.0\.0\.1:[0-9]{1,5}',self.headers.get('Origin',''))
    def reply(self,code,value=None):
        data=encode(value) if value is not None else b''
        self.send_response(code)
        if self.origin():
            self.send_header('Access-Control-Allow-Origin',self.headers['Origin'])
            self.send_header('Access-Control-Allow-Methods','POST, OPTIONS')
            self.send_header('Access-Control-Allow-Headers','Content-Type')
            self.send_header('Access-Control-Max-Age','300')
        self.send_header('Vary','Origin');self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store');self.send_header('Content-Type','application/json; charset=utf-8')
        self.end_headers()
        try:self.wfile.write(data)
        except OSError:pass
    def do_OPTIONS(self):self.reply(204 if self.path=='/z7y' and self.origin() else 403)
    def do_POST(self):
        if self.path!='/z7y' or not self.origin():return self.reply(403)
        try:
            n=int(self.headers.get('Content-Length','0'))
            required(0<n<=3072 and self.headers.get('Content-Type','').split(';')[0]=='application/json')
            req=json.loads(self.rfile.read(n))
            self.reply(200,self.server.lobby.request(req))
        except (TypeError,ValueError,RecursionError,UnicodeError,OSError):self.reply(400)
class Server(ThreadingHTTPServer):
    request_queue_size=48
    def __init__(self,port,key):
        super().__init__(('127.0.0.1',port),Request);self.lobby=Lobby(key);self.semaphore=threading.BoundedSemaphore(80)
    def service_actions(self):
        with self.lobby.cv:self.lobby.clear()
    def process_request(self,req,addr):
        if not self.semaphore.acquire(False):return self.shutdown_request(req)
        req.settimeout(18)
        try:super().process_request(req,addr)
        except Exception:self.semaphore.release();raise
    def process_request_thread(self,req,addr):
        try:super().process_request_thread(req,addr)
        finally:self.semaphore.release()
    def handle_error(self,*a):pass
def main():
    ap=argparse.ArgumentParser(description='z7y 双人房间服 · 仅监听本机，异地服务由自有 HTTPS 站点提供 /z7y')
    ap.add_argument('--port',type=int,default=8796)
    args=ap.parse_args()
    key=os.environ.get('Z7Y_CREATE_KEY') or getpass.getpass('自定义房主创建口令（至少 12 字节，不会显示）：')
    with Server(args.port,key) as server:
        print('房间服务已就绪：http://127.0.0.1:%d/z7y；Ctrl+C 退出。'%server.server_address[1],flush=True)
        try:server.serve_forever()
        except KeyboardInterrupt:pass
if __name__=='__main__':main()
