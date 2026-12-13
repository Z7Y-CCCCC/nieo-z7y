"""Exercise actual map/chat handlers on two isolated Lua processes. No game screens.
This measures transitions, not the presence of walkable Flash scenes or NPCs.
"""
from pathlib import Path
import csv,json,runpy,time

here=Path(__file__).resolve().parent
base=here.parent
audit=here/'audit'
lib=runpy.run_path(str(here/'check-room.py'))
assets=json.loads((base/'gm/assets.json').read_text(encoding='utf8'))
ids=set(assets['maps'])
with (audit/'map-catalog.csv').open(encoding='utf-8-sig',newline='') as f:
    catalog=list(csv.reader(f))[1:]
assert len(catalog)==979 and len(ids)==942
assert {str(i) for i in ids}<={r[0] for r in catalog}

def latest(p,cmd):
    return next((v for v in reversed(p.packets) if v['cmd']==cmd),{})
def wait(cond,case,ps):
    until=time.monotonic()+8
    while time.monotonic()<until:
        if cond():return
        if any(p.proc.poll() is not None for p in ps):break
        time.sleep(.0015)
    raise AssertionError((case,[(p.state.get('map'),p.state.get('otherMap'),p.state.get('same'),p.packets[-2:]) for p in ps]))
def exercise():
    started=time.monotonic()
    tested=set()
    with lib['pair']() as ps:
        a,b=ps;a.other=b;b.other=a
        for p in ps:p.push({'op':'join','side':p.side})
        wait(lambda:all(p.state.get('same') for p in ps),'initial ship',ps)
        for j,n in enumerate(sorted(ids-{515})):
            lead,guest=(a,b) if j%2==0 else (b,a)
            lead.qa(2002)
            wait(lambda:not a.state.get('same') and not b.state.get('same'),('leave',n),ps)
            lead.qa(2001,0,n,312,258)
            guest.qa(2001,0,n,381,275)
            wait(lambda:all(p.state.get('same') and p.state.get('map')==n and p.state.get('otherMap')==n for p in ps),('meet',n),ps)
            # Prove this map has a fresh two-actor listing, not a cached response.
            cut=[len(p.packets) for p in ps]
            for p in ps:p.qa(2003)
            wait(lambda:all(any(v['cmd']==2003 and v['count']==2 and v['result']==0 for v in p.packets[k:]) for p,k in zip(ps,cut)),('list',n),ps)
            x,y=235+(j%600),250+(j%100)
            lead.qa(2101,0,x,y,0)
            msg='报到 '+str(n)
            guest.qa(2102,0,len(msg.encode()),more=msg)
            wait(lambda:latest(guest,2101).get('actor')==710000002 and latest(guest,2101).get('x')==x and
                 latest(guest,2101).get('y')==y and latest(lead,2102).get('msg')==msg and latest(lead,2102).get('actor')==710000002,('walk/chat',n),ps)
            tested.add(str(n))
            if len(tested)%200==0:print('[ok]',len(tested),'two-end handler routes',flush=True)
        for n in (515,100000001):
            for p in ps:p.qa(2001,0,n,380,280)
            wait(lambda:all(p.state.get('map')==0 and not p.state.get('same') for p in ps),('private',n),ps)
            previous=len(b.packets)
            a.push({'op':'chat','text':'不可转发'});a.push({'op':'invite'})
            for p in ps:p.qa(2001,0,1,350,260)
            wait(lambda:all(p.state.get('same') and p.state.get('map')==1 for p in ps),('return',n),ps)
            assert not any(v['cmd']==2102 for v in b.packets[previous:]) and all(p.state.get('phase')=='idle' for p in ps)
        assert not any(p.tail for p in ps),[(p.side,p.tail) for p in ps]
    rows=[]
    for label,path,_,access,_ in catalog:
        status='双端处理器通过' if label in tested else '教程隔离' if label=='515' else '只核对资源'
        rows.append([label,path,status,access,'不代表实际地图可达、能走动或有原活动'])
    with (audit/'world-routes.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(['图号','资源路径','双端检查','GM 传送','边界']);w.writerows(rows)
    summary={'mapFiles':len(rows),'indexedMaps':len(ids),'pairedRoutes':len(tested),'steps':['leave','enter','list 2','walk','chat'],
        'isolated':['tutorial','private base'],'originalUI':False,'elapsedSeconds':round(time.monotonic()-started,2)}
    assert len(tested)==len(ids-{515})
    (audit/'world-summary.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf8')
    print('[ok]',summary)
if __name__=='__main__':exercise()
