"""Original-map boss regression. Two disposable game profiles, never a player's save.

Run under Ubuntu from the QA copy of the extracted z7y folder. The UI navigation
uses ordinary game controls; the stopped characters are set up using GM actions.
"""
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shlex
import tempfile
import threading
import time

base = Path.cwd().resolve()
assert os.geteuid() == 0 and base.name == 'z7y'
assert base.parent.name in ('v1.1.0','v1.1.0-final') and base.parent.parent.name == 'z7y-build-cache'
app = base / 'app'
data = base.parent/'qa-results'/'fields'
data.mkdir(parents=True, exist_ok=True)
assert not data.is_symlink() and data.resolve().is_relative_to(base.parent)
files = json.loads((base/'checksums.json').read_text('utf8'))
def verified(name):
    p = base/name
    assert p.resolve().is_relative_to(base) and hashlib.sha256(p.read_bytes()).hexdigest() == files[name]
    return p

# Reuse the exact fixed-input driver from the sealed package, not its multiplayer
# main loop. An isolated fixture has its own fresh launcher and separate prefix.
fixture = verified('app/verification/native-room-qa.py')
prefix, sep, _ = fixture.read_text('utf8').partition("with tempfile.TemporaryDirectory(prefix='z7y-native-',dir='/var/tmp') as scratch:")
assert sep and prefix.count('class Native:') == 1
lib = {'__file__': str(fixture), '__name__': 'qa_helpers'}
exec(compile(prefix, str(fixture), 'exec'), lib)
lib.update(private=data, browser=True, emit=lambda event: None)
Native = lib['Native']
catalog = runpy.run_path(str(verified('app/gm/model.py')))['Catalog']()
root = lib['root']
wd = app/'native-check/no-reboot'
targets = {22:34, 17:42}
guard = threading.Lock()

def log(*args):
    with guard:
        print(*args, flush=True)

def save(name, obj):
    lib['atomic'](data/name, (json.dumps(obj, ensure_ascii=False, indent=2)+'\n').encode())

def redact(p):
    return {k: v for k, v in p.summary_data().items() if k in ('up', 'map', 'assets', 'cmd', 'errors', 'time')}

def role_path(p, scratch):
    assert p.id and re.fullmatch(r'lab-[A-Za-z0-9]{6}', p.id)
    assert scratch.parent == Path('/var/tmp') and scratch.name.startswith('z7y-fields-')
    path = scratch/p.id/'state/backend/users.json'
    assert not path.is_symlink() and path.is_file() and path.resolve() == path
    assert path.stat().st_nlink == 1 and path.stat().st_uid == 65534
    return path

def configure(p, scratch, m):
    assert p.p.poll() is not None
    path = role_path(p, scratch)
    doc = json.loads(path.read_bytes())
    assert list(doc['gameData']) == ['100000001']
    u = doc['gameData']['100000001']
    assert u['nick'] == p.testname and p.testname in ('OrbitA','OrbitB')
    assert u['pets'] and not u.get('inFight')
    def change(op, **args):
        nonlocal u
        u = catalog.apply(u, dict(op=op, **args))[0]
    change('dive_suit' if m == 22 else 'water_suit', equip=True)
    change('fieldLevel', fieldLevel=5, visitMap=m)
    change('train', stamp=u['pets'][0]['catchTime'], level=80, dv=31, skills=[10001])
    assert u['lastMapId'] == m and u['pets'][0]['skills'][0]['id'] == 10001
    doc['gameData']['100000001'] = u
    tmp = path.with_name('qa-role.new')
    with tmp.open('xb') as f:
        os.fchown(f.fileno(), 65534, 65534)
        os.fchmod(f.fileno(), 0o600)
        f.write(json.dumps(doc, separators=(',',':'), ensure_ascii=False).encode())
    tmp.replace(path)
    return u['coins']

def reenter(p, m):
    # The stopped test profile can still contain the previous launch's log.
    # Do not issue any control until the new worker has actually opened Wine.
    p.wait(lambda: p.ready and b'/Login.swf' in p.readfile('resources.log') and p.frame() is not None, 'title', 190)
    p.play_steps(5.0,[576,616],3.3,[582,195],.7,'user',1.9,[588,234],.75,'pw',1.6,[537,364])
    p.wait(lambda: '105' in p.summary_data()['cmd'] or '2003' in p.summary_data()['cmd'], 'returning role', 35)
    if '2003' not in p.summary_data()['cmd']:
        p.play_steps(4.3,[428,228])
    p.wait(lambda:'2003' in p.summary_data()['cmd'], 'map list', 95)
    time.sleep(2.6)
    log('[map]', m, redact(p))
    assert p.summary_data()['map'] == m

def play(p, m, scratch, coins):
    def state():
        return p.readfile('backend.log').decode('utf8','replace')
    def ready():
        return 'Field boss: map=%d slot=0 species=%d level=5'%(m,targets[m]) in state()
    def shoot(x,y):
        p.play_steps([358,641],.7,[316,505],.8,[x,y],3.1)
    def check():
        return 'Fight Over: Winner=100000001 ' in state()
    if m == 22:
        # From the entry platform the walk takes longer than a nearby click.
        # Do not accidentally send the player walking back before the prompt.
        p.play_steps([1045,116],10,10,5,[480,424])
    else:
        shoot(956,288)
        shoot(465,136)
        shoot(628,68)
        shoot(669,93)
        p.play_steps([853,267],10,3.5,[965,217],7.8,[567,418],3.8)
        if not ready():
            p.click(479,422)
    diagnostic = 0
    def wait_target(test, timeout, label):
        nonlocal diagnostic
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if test():
                return
            assert p.p.poll() is None
            time.sleep(.3)
        diagnostic += 1
        log('[route needs input]',m,label,redact(p))
        p.diag()
        # Only after entry to an actual public map; never take a login capture.
        request = data/('route-%d.json'%m)
        end = time.monotonic() + 360
        while time.monotonic() < end:
            if test():
                return
            if request.is_file() and not request.is_symlink():
                steps = json.loads(request.read_text('utf-8-sig'))
                request.unlink()
                assert isinstance(steps,list) and len(steps) <= 36
                for step in steps:
                    assert (isinstance(step,list) and len(step)==2 and all(type(n)==int for n in step)) or type(step) in (int,float)
                    p.perform(step)
                time.sleep(.8)
                if not test():
                    p.diag()
                    log('[route]', m, redact(p))
                end = time.monotonic() + 240
            time.sleep(.36)
        raise TimeoutError(label)
    wait_target(ready, 12, 'field challenge')
    p.wait(lambda: 'vs Boss(%d)'%targets[m] in state(), 'opponent ready', 65)
    log('[opponent]', m, targets[m])
    time.sleep(7.5)
    for i in range(5):
        if check():break
        p.click(564,558)
        time.sleep(3.3)
    wait_target(check, 7, 'victory')
    log('[victory]', m, targets[m])
    end = time.monotonic()+42
    def returned():
        text = state().split('Fight Over: Winner=100000001 ',1)[-1]
        return bool(re.search(r'(?:cmdId=|CMD.?|cmd=|-> |→ |cmdId: )2003(?!\d)',text))
    while not returned() and time.monotonic()<end:
        time.sleep(3.8)
        p.click(573,432)
    wait_target(returned, 3, 'return to map')
    time.sleep(3)
    assert state().count('Local result: exp +') == state().count('Fight Over: Winner=100000001 ') == 1
    assert p.summary_data()['errors'] == 0 and p.summary_data()['map'] == m
    path = role_path(p, scratch)
    def settled():
        u = json.loads(path.read_bytes())['gameData']['100000001']
        return not u.get('inFight') and u['coins'] > coins
    p.wait(settled,'persisted result',30)
    u = json.loads(path.read_bytes())['gameData']['100000001']
    report = dict(map=m, species=targets[m], level=5, originalClient=True, scratchRole=True,
                  gmSetup=['outfit','map','level','lead training'], challenge=2411, ready=2404,
                  turns=state().count('USE_SKILL: Turn '), victory=True, coinsDelta=u['coins']-coins,
                  settlements=1, mapListAfterVictory=True, persisted=True, routeDiagnostics=diagnostic,
                  originalFirstWinReward=False)
    save('field-%d.json'%m,report)
    log('[verified]', report)

def scenario(m, scratch, entry):
    i = 1 if m==22 else 2
    first = Native(i,scratch,entry)
    try:
        first.login()
        log('[fresh test role]', m, redact(first))
        time.sleep(3.0)
    finally:
        first.stop()
    coins = configure(first,scratch,m)
    for name in ('resources.log','backend.log','view.xwd'):
        p = scratch/first.id/'state'/name
        if p.exists():
            assert p.resolve()==p and p.is_file() and p.stat().st_nlink==1
            p.rename(p.with_name('previous-'+name))
    restart = scratch/('return-%d.sh'%m)
    restart.write_text('exec /bin/bash '+shlex.quote(str(entry))+' client '+shlex.quote(first.id)+'\n')
    p = Native(i,scratch,restart)
    p.account,p.pw = first.account,first.pw
    try:
        reenter(p,m)
        play(p,m,scratch,coins)
    finally:
        p.stop()

def main():
    with tempfile.TemporaryDirectory(prefix='z7y-fields-',dir='/var/tmp') as tmp:
        scratch = Path(tmp)
        scratch.chmod(0o711)
        for d in ['root','game-dsplLm','private-audio']:
            (scratch/d).symlink_to(root/d, target_is_directory=True)
        src = verified('app/native-check/no-reboot/archive-lab.sh').read_text()
        assert src.count(str(root)) == 2
        entry = scratch/'start.sh'
        entry.write_text(src.replace(str(root),str(scratch)).replace('dir=$(dirname "$(realpath "$0")")','dir='+shlex.quote(str(wd))))
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            jobs = [pool.submit(scenario,m,scratch,entry) for m in targets]
            for job in jobs:
                job.result()
    log('[ok] both temporary field roles removed')

if __name__ == '__main__':
    main()
