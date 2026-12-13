"""Two unmodified clients, disposable local profiles, input via the same fixed game controls.
No Windows screen, host app, existing account, or player data is accessed.
This developer test is not installed by the launcher.
"""
import json,sys,time,os,re,hashlib,subprocess as sp,tempfile,select,threading,shlex,signal,runpy,secrets,queue,struct,zlib
import concurrent.futures as futures
from pathlib import Path
here=Path(__file__).resolve().parent
app=here.parent
private=app.parent/'z7y-build-cache'/'native-room-qa'
if app.name=='app' and app.parent.name=='z7y':
    private=app.parent.parent/'qa-results'/'native-room-qa'
root=Path('/var/tmp/nieo-wine-dlCu5i')
clock=time.monotonic
browser='--browser' in sys.argv
output_lock=threading.Lock()
def emit(v):
    with output_lock:print(json.dumps(v,separators=(',',':'),ensure_ascii=False),flush=True)
if os.name=='nt':
    raise SystemExit('Run the disposable integration test in Ubuntu')
assert os.geteuid()==0
bridge=runpy.run_path(str(app/'native-check/no-reboot/lab-viewer-bridge.py'))
def line(*a):print(*a,flush=True)
def atomic(path,data):
    tmp=path.with_suffix('.tmp')
    for attempt in range(30):
        try:
            tmp.write_bytes(data);tmp.replace(path);return
        except PermissionError:time.sleep(.12)
def rgba(raw):
    return bridge['pixels'](raw)
class Native:
    def __init__(self,i,stage,entry):
        self.i=i;self.stage=stage;self.id=None;self.state=None;self.ready=False;self.duplex=False
        self.summary={};self.out=[];self.plain=[];self.started=clock();self.room=None;self.sent=False
        self.buf=queue.Queue();self.photos=0
        self.testname='OrbitA' if i==1 else 'OrbitB'
        self.account='qa'+secrets.token_hex(4)+'@test.invalid'
        self.pw=secrets.token_hex(6)
        self.p=sp.Popen(['/usr/bin/nice','-n','8','/bin/bash',str(entry),'client'],start_new_session=True,stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.STDOUT,bufsize=0)
        self.thread=threading.Thread(target=self.read,daemon=True);self.thread.start()
    def read(self):
        for row in self.p.stdout:
            if row.startswith(b'ARCHIVE_LAB='):
                name=row.strip().split(b'=')[1].decode()
                assert re.fullmatch('lab-[a-zA-Z0-9]{6}',name)
                self.id=name;self.state=self.stage/name/'state'
            elif row.startswith(b'Z7Y_EVENT '):
                event=json.loads(row[10:])
                if browser:emit({'i':self.i-1,'event':event})
                if event['to']=='peer':
                    data=event['data'];self.out.append(data['t'])
                    if self.room:self.room.send({'op':'peer','data':data})
                elif event['to']=='ui':
                    data=event['data'];typ=data['t']
                    if typ=='ready':self.duplex=True
                    if typ=='state':self.summary=data
                    elif typ in ('notice','turn','chat'):self.plain.append(data)
            elif row.startswith(b'[probe] Opening'):self.ready=True
        self.ready=False
    def send(self,d):
        try:self.p.stdin.write((json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n').encode())
        except OSError:pass
    def readfile(self,n,nbytes=160000):
        if not self.state:return b''
        p=self.state/n
        if not p.is_file() or p.is_symlink():return b''
        try:
            with p.open('rb') as f:
                f.seek(max(0,os.fstat(f.fileno()).st_size-nbytes));return f.read(nbytes)
        except OSError:return b''
    def frame(self):
        raw=self.readfile('view.xwd',4250000)
        if len(raw)<4096000:return None
        try:return rgba(raw)
        except (struct.error,ValueError):return None
    def act(self,*keys):
        if not self.state or not self.ready:raise RuntimeError('not ready')
        items=[x.encode('ascii') for x in keys]
        assert all(bridge['valid'](v) for v in items)
        fd=os.open(self.state,os.O_DIRECTORY|os.O_RDONLY|os.O_NOFOLLOW)
        try:
            deadline=clock()+6
            while items and clock()<deadline:
                temp='.qa-'+secrets.token_hex(5)
                raw=os.open(temp,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600,dir_fd=fd)
                try:
                    os.fchown(raw,65534,65534)
                    os.write(raw,b'\n'.join(items)+b'\n')
                finally:os.close(raw)
                try:os.link(temp,'input.txt',src_dir_fd=fd,dst_dir_fd=fd);items.clear()
                except FileExistsError:pass
                finally:os.unlink(temp,dir_fd=fd)
                if items:time.sleep(.065)
            assert not items
        finally:os.close(fd)
    def click(self,x,y):
        assert 0<=x<1152 and 0<=y<672
        self.act('click %s %s'%(x+4,y+30))
    def identity(self):
        self.act('text '+self.account)
    def password(self):
        self.act('text '+self.pw)
    def summary_data(self):
        resources=self.readfile('resources.log').decode('utf8','replace')
        files=[p for p in re.findall(r"\[asset\] 200 '([^']+)'",resources) if p.endswith(('.swf','.mp3','.version','.xml'))]
        rpc=self.readfile('backend.log').decode('utf8','replace')
        return {'up':self.p.poll() is None,'worker':self.ready,'link':self.duplex,'map':self.summary.get('map',0),
            'same':self.summary.get('same',False),'phase':self.summary.get('phase','-'),'round':self.summary.get('round'),
            'lead':(self.summary.get('me') or {}).get('id'),'result':self.summary.get('result'),
            'events':self.out[-8:],'types':[s['t'] for s in self.plain[-4:]],
            'assets':len(files),'recent':[Path(f).name for f in files[-6:]],
            'cmd':re.findall(r'(?:cmdId=|CMD.?|cmd=|-> |→ |cmdId: )(\d{3,6})(?!\d)',rpc)[-14:],
            'errors':rpc.count('stack traceback'),'time':round(clock()-self.started,1)}
    def wait(self,pred,what,timeout=75):
        end=clock()+timeout
        while clock()<end:
            if self.p.poll() is not None:break
            if pred():return
            time.sleep(.24)
        summary=self.summary_data()
        raise RuntimeError('client %d timeout: %s; up=%r worker=%r link=%r map=%d assets=%d commands=%r errors=%d'%
            (self.i,what,summary['up'],summary['worker'],summary['link'],summary['map'],summary['assets'],summary['cmd'],summary['errors']))
    def play_steps(self,*steps):
        for item in steps:self.perform(item)
    def login(self):
        # State transitions, never search screenshots for stored account fields.
        self.wait(lambda:b'/Login.swf' in self.readfile('resources.log'),'loaded original title',190)
        self.play_steps(4.5,[576,616],3.3,[582,195],.7,'user',1.9,[588,234],.75,'pw',1.6,[537,364])
        self.wait(lambda:'104' in self.summary_data()['cmd'],'new local test role',35)
        self.play_steps(3.5,[705,505],1.0,[811,548],3.5,[853,202],.8,'name',1.4,
            [854,370] if self.i==1 else [712,442],1.15,[810,535],2.8,[820,581])
        self.wait(lambda:'105' in self.summary_data()['cmd'],'realm selection',35)
        self.play_steps(4.2,[428,228])
        self.wait(lambda:'2003' in self.summary_data()['cmd'],'initial room',100)
        self.play_steps(1.3)
        if not browser:self.perform('join')
    def diag(self):
        # Only emit a downsampled frame of these dedicated empty QA clients when
        # an assertion or target needs diagnosis. Never issue a login capture after typing.
        if '2003' not in self.summary_data()['cmd'] and not self.summary.get('map'):return
        f=self.frame()
        if f is None:return
        w,h=576,336
        pix=bytearray()
        for y in range(30,702,2):
            pix.append(0)
            start=(y*1280+4)*4
            row=bytearray(w*3)
            row[0::3]=f[start+2:start+4608:8]
            row[1::3]=f[start+1:start+4608:8]
            row[2::3]=f[start:start+4608:8]
            pix.extend(row)
        def chunk(k,b):return struct.pack('>I',len(b))+k+b+struct.pack('>I',zlib.crc32(k+b))
        content=b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(pix,2))+chunk(b'IEND',b'')
        atomic(private/('window-%d.png'%self.i),content)
    def stop(self):
        if self.p.poll() is None:
            try:
                if self.ready:self.act('stop')
                self.p.wait(timeout=5)
            except Exception:
                if self.p.poll() is None:
                    os.killpg(self.p.pid,signal.SIGTERM)
                    try:self.p.wait(timeout=4)
                    except sp.TimeoutExpired:os.killpg(self.p.pid,signal.SIGKILL);self.p.wait(5)
        self.p.stdin.close();self.p.stdout.close();self.thread.join(2)
    def perform(self,op):
        if isinstance(op,list) and len(op)==2 and all(type(x)==int for x in op):return self.click(*op)
        if type(op) is float or type(op) is int:time.sleep(max(0,min(10,op)));return
        if op=='name':self.act('text '+self.testname)
        elif op=='user':self.identity()
        elif op=='pw':self.password()
        elif op=='tab':self.act('key Tab')
        elif op=='enter':self.act('key Return')
        elif op=='image':self.diag()
        elif op=='check':self.send({'op':'status'})
        elif op=='join':self.send({'op':'join','side':self.i})
        elif op in ('invite','accept','cancel','decline','disconnect'):self.send({'op':op})
        elif op=='skill':
            m=self.summary.get('me',{}).get('moves') or []
            if m:self.send({'op':'skill','n':self.summary['round'],'skill':m[0]['id']})
        elif op=='chat':self.send({'op':'chat','text':'飞船见！' if self.i==1 else '我到了！'})
        else:raise ValueError('bad action')
with tempfile.TemporaryDirectory(prefix='z7y-native-',dir='/var/tmp') as scratch:
    st=Path(scratch);st.chmod(0o711)
    for n in ['root','game-dsplLm','private-audio']:(st/n).symlink_to(root/n,target_is_directory=True)
    wd=app/'native-check/no-reboot'
    original=(wd/'archive-lab.sh').read_text()
    assert original.count(str(root))==2 and str(st).startswith('/var/tmp/z7y-native-')
    script=original.replace(str(root),str(st)).replace('dir=$(dirname "$(realpath "$0")")','dir='+shlex.quote(str(wd)))
    # Use standard local signup in the original game. No identity, role,
    # battle, or map overrides are installed by this test.
    target=st/'start.sh';target.write_text(script)
    private.mkdir(parents=True,exist_ok=True)
    if (private/'request.json').exists():
        # The previous fixture exited while its status file was being read.
        (private/'request.json').rename(private/('stale-'+secrets.token_hex(3)+'.json'))
    peers=[]
    try:
        peers=[Native(1,st,target),Native(2,st,target)]
        if browser:
            # The only route between the clients is the production room UI
            # and its selected transport. No Python peer or synthetic packets.
            def serve_pages():
                for raw in sys.stdin:
                    m=json.loads(raw)
                    if m.get('finish'):break
                    if 'event' in m:peers[m['i']].send(m['event'])
                    elif 'click' in m:peers[m['i']].click(*m['click'])
                    elif 'state' in m:emit({'clients':[p.summary_data() for p in peers]})
                    elif 'mapSample' in m:
                        for p in peers:
                            if p.summary.get('same'):
                                p.diag()
                                path=private/('window-%d.png'%p.i)
                                label='map' if p.summary.get('phase')=='idle' else 'turn'
                                if path.is_file():path.replace(private/('%s-%d.png'%(label,p.i)))
            with futures.ThreadPoolExecutor(max_workers=2) as pool:
                login=[pool.submit(p.login) for p in peers]
                # Do not use a buffered reader in a daemon thread at interpreter shutdown.
                t=threading.Thread(target=serve_pages,daemon=True);t.start()
                for f in login:f.result()
                emit({'loggedIn':True})
                t.join(480)
                assert not t.is_alive(),'room UI timeout'
            sys.exit(0)
        for p in peers:p.room=peers[2-p.i]
        if '--auto' in sys.argv:
            def report(stage):
                meta={'stage':stage,'processes':[p.summary_data() for p in peers]}
                atomic(private/'auto.json',json.dumps(meta,ensure_ascii=False).encode())
                line('[native]',stage,[(s['map'],s['phase'],s['round'],s['errors']) for s in meta['processes']])
            def phase(name,t=35):
                for p in peers:p.wait(lambda:p.summary.get('phase')==name,name,t)
            try:
                report('starting')
                with futures.ThreadPoolExecutor(max_workers=2) as pool:
                    list(pool.map(lambda p:p.login(),peers))
                a,b=peers
                for p in peers:p.wait(lambda:p.summary.get('same'),'same map',10)
                report('two clients connected')
                a.click(354,408);b.click(711,365)
                for p in peers:p.wait(lambda:'walk' in p.out,'native move',12)
                time.sleep(2.5)
                for p in peers:p.perform('chat')
                for p in peers:p.wait(lambda:any(m.get('who')=='other' for m in p.plain),'chat',12)
                time.sleep(.85)
                a.diag();b.diag()
                report('walk and chat')
                a.perform('invite');b.wait(lambda:b.summary.get('phase')=='invited','invite',12)
                b.perform('accept');phase('turn')
                report('both clients acknowledged original battle')
                time.sleep(2.5)
                for p in peers:p.diag();(private/('window-%d.png'%p.i)).replace(private/('fight-%d.png'%p.i))
                for n in range(1,30):
                    if a.summary.get('phase')=='idle':break
                    for p in peers:p.perform('skill')
                    for p in peers:p.wait(lambda:p.summary.get('round')!=n,'turn '+str(n),12)
                    assert a.summary['round']==b.summary['round']
                    if a.summary.get('phase')!='idle':
                        assert a.summary['me']['hp']==b.summary['foe']['hp']
                        assert b.summary['me']['hp']==a.summary['foe']['hp']
                    report('round '+str(n))
                    time.sleep(4)
                phase('idle')
                assert {p.summary['result'] for p in peers}=={'切磋胜利','切磋落败'}
                time.sleep(4)
                for p in peers:p.diag();(private/('window-%d.png'%p.i)).replace(private/('result-%d.png'%p.i))
                report('both settled')
            except Exception as ex:
                report('failed: '+str(ex)[:120])
                for p in peers:
                    if p.summary.get('map'):p.diag()
                raise
            finally:
                for p in peers:p.stop()
                peers=[]
            sys.exit(0)
        last=clock();number=0;prev=None
        for p in peers:p.first=False
        while clock()-last<720:
            if any(p.p.poll() is not None for p in peers):break
            q=private/'request.json'
            if q.exists():
                msg=json.loads(q.read_bytes());q.unlink()
                last=clock();number=msg['id']
                if msg.get('stop'):break
                def actions(p):
                    for op in msg.get(str(p.i),[]):p.perform(op)
                ts=[threading.Thread(target=actions,args=(p,)) for p in peers]
                for t in ts:t.start()
                for t in ts:t.join()
            status=[p.summary_data() for p in peers]
            for p,data in zip(peers,status):
                if not p.first and data['assets']>=8 and p.ready and clock()-p.started>10:
                    f=p.frame()
                    if f is not None and len(set(f[::173]))>60:
                        p.first=True;p.click(575,616)
            ident=(number,repr([{k:v for k,v in a.items() if k!='time'} for a in status]))
            if ident!=prev:
                atomic(private/'state.json',json.dumps({'n':number,'processes':status},ensure_ascii=False).encode())
                prev=ident
            time.sleep(.32)
    finally:
        for p in peers:p.stop()
line('[ok] both disposable native test profiles closed and removed')
