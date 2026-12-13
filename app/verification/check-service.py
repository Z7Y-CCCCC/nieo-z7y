"""Self-hosted pairing checks. In memory only, no real player or external endpoint."""
from pathlib import Path
import json,runpy,secrets,threading,time,concurrent.futures
root=Path(__file__).resolve().parents[1]
api=runpy.run_path(str(root/'friends/room-server.py'))
def expect_refused(fn):
    try:fn()
    except (TypeError,ValueError):return
    raise AssertionError('unexpectedly accepted operation')
def run():
    key=secrets.token_urlsafe(24)
    lobby=api['Lobby'](key)
    def act(op,**kw):return lobby.request(dict(op=op,**kw))
    expect_refused(lambda:act('create',createKey=''))
    first=act('create',createKey=key)
    code=first['code']
    assert key not in json.dumps(first) and len(code)==24
    # Two simultaneous guest clicks must not occupy the same seat.
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        arrivals=list(pool.map(lambda _:act('join',code=code),range(2)))
    assert len([r for r in arrivals if r.get('busy')])==1
    second=next(r for r in arrivals if r.get('seat'))
    host=dict(code=code,seat=first['seat']);guest=dict(code=code,seat=second['seat'])
    assert host!=guest
    event={'t':'visit','map':1,'nick':'访客','color':56432,'x':120,'y':360}
    assert act('send',**host,seq=1,data={**event,'notForPeer':'excluded'})['ok']
    assert act('send',**host,seq=1,data=event)['ok']
    batch=act('poll',**guest,paired=True,ack=0)
    assert batch['events']==[(1,event)]
    assert act('poll',**guest,paired=True,ack=0)==batch
    expect_refused(lambda:act('send',**host,seq=3,data=event))
    expect_refused(lambda:act('send',**host,seq=2,data={'t':'say','map':1,'text':'超'*41}))
    expect_refused(lambda:act('send',**host,seq=2,data={'t':'other'}))
    expect_refused(lambda:act('poll',**guest,paired=True,ack=2))
    for n in range(2,45):act('send',**host,seq=n,data=dict(t='walk',map=1,x=n,y=25))
    batch=act('poll',**guest,paired=True,ack=1)
    assert [n for n,data in batch['events']]==list(range(2,42))
    batch=act('poll',**guest,paired=True,ack=41)
    assert [n for n,data in batch['events']]==[42,43,44]
    other=act('create',createKey=key)
    assert other['code']!=code and not lobby.pairs[other['code']].queues[0]
    with concurrent.futures.ThreadPoolExecutor(1) as pool:
        waiting=pool.submit(act,'poll',**guest,paired=True,ack=44)
        time.sleep(.06)
        assert not waiting.done()
        assert act('leave',**host)['ok']
        assert waiting.result(3)['closed']
    assert act('join',code=code)=={'closed':True}
    lobby.pairs[other['code']].created-=601
    assert act('join',code=other['code'])=={'closed':True}
    wrong=act('create',createKey=key)
    act('join',code=wrong['code']);lobby.pairs[wrong['code']].last[0]-=56
    assert act('poll',**wrong,ack=0)['closed']
    assert not lobby.pairs
    result={'pairLimit':2,'simultaneousGuests':2,'duplicateDelivery':False,'orderedEvents':44,
        'maxBatch':40,'ackReplay':True,'separateRooms':True,'leaveWakesPeer':True,'expiry':True,
        'missingHeartbeat':True,'publicFieldsOnly':True,'network':'none'}
    (root/'verification/audit/room-service-behavior.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
    print('[ok] self-hosted room lifecycle, acknowledgement, separation, limits and retry semantics')
if __name__=='__main__':run()
