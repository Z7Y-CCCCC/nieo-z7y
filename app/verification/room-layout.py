"""Exercise just the browser controls with the standard web-game Playwright client."""
from pathlib import Path
import json,os,runpy,subprocess,tempfile
root=Path(__file__).resolve().parents[1]
skill=Path(os.environ.get('CODEX_HOME',Path.home()/'.codex'))/'skills/develop-web-game'
client=skill/'scripts/web_game_playwright_client.js'
target=root.parent/'z7y-build-cache'/'room-layout'
target.mkdir(parents=True,exist_ok=True)
Room=runpy.run_path(str(root/'friends/room.py'))['Room']
room=Room(lambda m:None)
try:
    url=room.start()
    room.event({'to':'ui','data':dict(t='state',map=1,nick='Orbit',phase='idle',same=False,otherMap=0,
        me=dict(name='小火猴',level=5,id=7,hp=20,max=20))})
    with tempfile.TemporaryDirectory(dir=target) as scratch:
        path=Path(scratch)
        run=subprocess.run(['node',str(client),'--url',url,'--click-selector','#server','--iterations','1',
            '--actions-file',str(skill/'references/action_payloads.json'),'--pause-ms','350','--screenshot-dir',str(path)],
            capture_output=True,timeout=95)
        if run.returncode:raise RuntimeError(run.stderr.decode('utf8','replace').replace(url,'[test fixture]')[-400:])
        if (path/'errors-0.json').is_file():raise RuntimeError((path/'errors-0.json').read_text(encoding='utf8').replace(url,'[test fixture]')[:300])
        state=json.loads((path/'state-0.json').read_text())
        assert state['mode']=='server' and state['map']==1 and state['room']=='off'
        (target/'lobby.png').write_bytes((path/'shot-0.png').read_bytes())
        print('[ok] standard Playwright client',state)
finally:room.close()
