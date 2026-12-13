"""Two independent Luvit game servers, temporary synthesized roles, no saved accounts."""
from pathlib import Path
import json, os, queue, subprocess as sp, sys, threading, time, hashlib, contextlib
base=Path(__file__).resolve().parents[1]
class Peer:
    def __init__(self,side):
        self.side=side;self.out=queue.Queue();self.events=[];self.packets=[];self.state={};self.saves=[];self.boot=False
        command=['/bin/bash','verification/check-archive.sh','--friend',str(side)]
        if os.name=='nt':command=['wsl.exe','-d','Ubuntu','-u','root','--exec',*command]
        self.proc=sp.Popen(command,stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.STDOUT,cwd=base)
        self.lock=threading.Lock();self.other=None;self.on_event=None;self.tail=[]
        threading.Thread(target=self.read,daemon=True).start()
    def read(self):
        for line in self.proc.stdout:
            if not line.startswith((b'Z7Y_EVENT ',b'Z7Y_QA ')):
                if b'error' in line or b'exception' in line or b'/state/' in line:self.tail=(self.tail+[line.decode('utf8','replace')[:165]])[-7:]
                continue
            try:m=json.loads(line.split(b' ',1)[1])
            except Exception:continue
            if line.startswith(b'Z7Y_EVENT '):
                if self.on_event:self.on_event(m)
                if m.get('to')=='peer':
                    self.events.append(('out',m['data']))
                    if self.other:self.other.push({'op':'peer','data':m['data']})
                    continue
                event=m['data'];self.events.append(('ui',event))
                if event['t']=='state':self.state=event
            elif m['t']=='boot':self.boot=True
            elif m['t']=='packet':self.packets.append(m['value'])
            elif m['t']=='save':self.saves.append(m['value'])
    def push(self,m):
        with self.lock:
            self.proc.stdin.write(json.dumps(m,separators=(',',':'),ensure_ascii=False).encode()+b'\n')
            self.proc.stdin.flush()
    def qa(self,n,*args,more=None):self.push(dict(op='qa',cmd=n,words=list(args),more=more))
    def packets_for(self,n):return [v for v in self.packets if v['cmd']==n]
    def close(self):
        if self.proc.poll() is None:
            try:self.push({'op':'qa','stop':True});self.proc.wait(timeout=7)
            except Exception:self.proc.terminate();self.proc.wait(5)
        self.proc.stdout.close();self.proc.stdin.close()
def wait(fn,label,q,timeout=10):
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        if fn():return
        if any(p.proc.poll() is not None for p in q):break
        time.sleep(.012)
    for p in q:print('status',p.side,p.proc.poll(),p.state,p.packets[-3:],p.events[-3:],p.tail,flush=True)
    raise AssertionError(label)
@contextlib.contextmanager
def pair():
    ps=[]
    try:
        for i in [1,2]:ps.append(Peer(i))
        wait(lambda:all(p.boot for p in ps),'boot',ps,90)
        yield tuple(ps)
    finally:
        for p in ps:p.close()
def test(q):
    a,b=q
    def until(fn,label):wait(fn,label,q)
    def both(phase):until(lambda:all(p.state.get('phase')==phase for p in q),phase)
    def packet(p,n):return p.packets_for(n)[-1] if p.packets_for(n) else {}
    def join():
        for p in q:p.push({'op':'join','side':p.side})
        until(lambda:all(p.state.get('same') and packet(p,2003).get('count')==2 for p in q),'same map')
    def duel(native=False):
        if native:a.qa(2401,710000002)
        else:a.push({'op':'invite'})
        until(lambda:b.state.get('phase')=='invited','received challenge')
        b.push({'op':'accept'});both('loading')
        for p in q:
            r=packet(p,2503)
            assert r['size']==228 and r['first']==100000001 and r['second']==710000002,r
        a.qa(2404);b.qa(2404);both('turn')
        for p in q:
            r=packet(p,2504)
            assert r['first']==100000001 and r['second']==710000002 and r['size']==108,r
    a.other=b;b.other=a;join()
    print('[ok] Two independent roles with identical local IDs, mutually visible via 2001/2003')
    a.qa(2101,0,651,328,0)
    until(lambda:packet(b,2101).get('x')==651,'walk')
    assert packet(b,2101)['actor']==710000002 and packet(b,2101)['y']==328
    msg='一起去草原！'
    a.qa(2102,0,len(msg.encode()),more=msg)
    until(lambda:packet(b,2102).get('msg')==msg,'native chat')
    b.push({'op':'chat','text':'好，马上来'})
    until(lambda:packet(a,2102).get('msg')=='好，马上来','room chat')
    b.qa(2002);b.qa(2001,0,10,332,241)
    until(lambda:a.state.get('otherMap')==10 and not a.state.get('same'),'different map')
    assert packet(a,2002)['actor']==710000002
    c=len(b.packets_for(2102))
    a.push({'op':'chat','text':'not here'});a.push({'op':'invite'});a.qa(2001,0,10,334,245)
    until(lambda:all(p.state.get('same') for p in q),'reunited')
    assert c==len(b.packets_for(2102))
    a.qa(2051,710000002);b.qa(2052,710000002)
    until(lambda:packet(a,2051) and packet(b,2052),'friend profiles')
    print('[ok] Walk, Chinese chat in both directions, visibility/leave/rejoin and read-only remote profiles')
    for p in q:p.push({'op':'qa','snapshot':True})
    until(lambda:all(p.saves for p in q),'baselines')
    b.push({'op':'invite'});until(lambda:a.state['phase']=='invited','invite')
    a.push({'op':'decline'});both('idle')
    a.push({'op':'invite'});until(lambda:b.state['phase']=='invited','invite timeout')
    a.push({'op':'qa','now':65});both('idle')
    print('[ok] Invitation declined and invitation timed out without forced battle')
    duel(True)
    a.qa(2406,300011);a.qa(2409,300001);a.qa(2407,123456)
    until(lambda:packet(a,2407),'reject items')
    assert all(packet(a,n)['result']!=0 for n in (2406,2407,2409))
    first=packet(a,2504)
    for i in range(1,51):
        before=len(a.packets_for(2505))
        a.qa(2405,10001)
        until(lambda:a.state.get('locked'),'first choice locked')
        assert len(a.packets_for(2505))==before
        if i==1:
            a.qa(2405,10006)
            b.push({'op':'skill','n':99,'skill':10006})
            b.qa(2405,99998)
            until(lambda:packet(b,2405).get('result')==5001,'invalid skill')
            assert not a.packets_for(2505) and not b.packets_for(2505)
        b.qa(2405,10006)
        until(lambda:all(len(p.packets_for(2505))==i and (p.state['round']>i or p.state['phase']=='idle') for p in q),'turn resolved')
        x,y=[packet(p,2505) for p in q]
        assert x['size']==228 and y['size']==228 and x['a']==y['b'] and x['b']==y['a']
        assert [x[k] for k in ('hpA','hpB','skillA','skillB')]==[y[k] for k in ('hpA','hpB','skillA','skillB')]
        if i==1:assert {x['skillA'],x['skillB']}=={10001,10006}
        if a.state['phase']=='idle':break
    both('idle')
    assert i<50 and {packet(p,2506)['win'] for p in q}=={100000001,710000002}
    print('[ok] No AI: %d actual two-choice rounds, matching HP/owner/skill records, one winner; duplicate, stale, invalid and item choices rejected'%i)
    duel();b.qa(2410);both('idle')
    assert packet(a,2506)['win']==100000001 and packet(b,2506)['win']==710000002
    duel();a.push({'op':'disconnect'});b.push({'op':'disconnect'});both('idle')
    assert all(packet(p,2506)['why']==3 and packet(p,2506)['win']==0 for p in q)
    join()
    for p in q:p.push({'op':'qa','snapshot':True})
    until(lambda:all(len(p.saves)==2 for p in q),'save report')
    assert all(p.saves[0]==p.saves[1] and not p.saves[1]['mutated'] for p in q)
    print('[ok] Resign, disconnect, reconnect, no rewards or writes to either save')
    return dict(servers=2,turns=i,packets=[len(p.packets) for p in q],winnerChecks=True,persistentChanges=0)
if __name__=='__main__':
    with pair() as q:report=test(q)
    (base/'verification/audit/z7y-duel.json').write_text(json.dumps(report,indent=2)+'\n')
