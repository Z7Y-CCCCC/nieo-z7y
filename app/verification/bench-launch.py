"""Linux-side timing on a brand new disposable profile only. No player login."""
import argparse, os, pathlib, signal, re, shlex, select, subprocess, tempfile, time, json, statistics
from pathlib import Path
d=Path(__file__).resolve().parents[1]
arg=argparse.ArgumentParser();arg.add_argument('app',nargs='?',type=Path,default=d);arg.add_argument('--runs',type=int,default=2);arg.add_argument('--out')
arg.add_argument('--linked',action='store_true')
arg.add_argument('--compare',type=Path,help='1.0.0 app directory; alternate two independent profiles, no saved character')
a=arg.parse_args()
src=a.app.resolve()/'native-check/no-reboot'
base=Path('/var/tmp/nieo-wine-dlCu5i')
assert os.geteuid()==0 and (base/'root').is_dir()
def once(sh,stage,lab,linked):
    marks={};start=time.monotonic()
    def stamp(key):
        if key not in marks:marks[key]=round(time.monotonic()-start,3)
    p=subprocess.Popen(['/bin/bash',str(sh),'client',*([lab.name] if lab else [])],stdin=subprocess.PIPE if linked else subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,start_new_session=True)
    lines=b'';pending=b'';frames=0
    try:
        while time.monotonic()-start<155:
            if select.select([p.stdout],[],[],.045)[0]:
                b=os.read(p.stdout.fileno(),8192)
                if not b and p.poll() is not None:break
                lines+=b;pending+=b
                while b'\n' in pending:
                    line,pending=pending.split(b'\n',1)
                    if re.fullmatch(rb'ARCHIVE_LAB=lab-[A-Za-z0-9]{6}',line):
                        new=stage/line.split(b'=')[1].decode()
                        assert not lab or lab==new
                        lab=new;stamp('profile')
                    if line.startswith(b'Z7Y_EVENT '):
                        ev=json.loads(line[10:])
                        if ev['data']['t']=='ready':
                            stamp('link');p.stdin.write(b'{"op":"status"}\n');p.stdin.flush()
                        elif ev['data']['t']=='state':stamp('duplex')
                    for chain,key in [(b'New network namespace','sandbox'),(b'Archive lab:','worker'),(b'Local login, game and resource listeners','services'),(b'Private playback mixer ready','audio'),(b'Client bootstrap running','bootstrap'),(b'Opening unchanged','wine')]:
                        if chain in line:stamp(key)
            if lab and 'wine' in marks:
                state=lab/'state';screen=state/'view.xwd'
                try:
                    if screen.stat().st_size>3500000:
                        stamp('frame')
                        if (state/'resources.log').stat().st_size>100 and b'200 ' in (state/'resources.log').read_bytes():
                            stamp('resources')
                            with screen.open('rb') as f:
                                f.seek(1760000)
                                if len(set(f.read(850000)[::37]))>38:
                                    stamp('picture')
                                    break
                except FileNotFoundError:pass
            if p.poll() is not None:break
        if 'picture' not in marks:
            print('failed at',marks,'exit',p.poll(),'tail', [s[:100] for s in lines.decode('utf8','ignore').splitlines() if not re.search(r'lab-|login|token|authentication|pass|session|user|@',s,re.I)][-4:],flush=True)
            raise RuntimeError('no interactive game picture')
        if linked:assert 'duplex' in marks,marks
        flag=lab/'state'/'qa-stop'
        flag.write_bytes(b'stop\n');os.chown(flag,65534,65534);flag.rename(flag.parent/'input.txt')
        try:p.wait(12)
        except subprocess.TimeoutExpired:pass
        print('[clean profile]',marks,flush=True)
        return marks,lab
    finally:
        if p.poll() is None:
            os.killpg(p.pid,signal.SIGTERM)
            try:p.wait(6)
            except subprocess.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL);p.wait()
        p.stdout.close()
with tempfile.TemporaryDirectory(prefix='z7y-speed-',dir='/var/tmp') as scratch:
    stage=Path(scratch);stage.chmod(0o711);sh=stage/'start.sh'
    for n in ['root','game-dsplLm','private-audio']:(stage/n).symlink_to(base/n,target_is_directory=True)
    scripts={'new':src}
    if a.compare:
        scripts['old']=a.compare.resolve()/'native-check/no-reboot'
    labs={};profiles={}
    for name,wd in scripts.items():
        body=(wd/'archive-lab.sh').read_text()
        assert body.count(str(base))==2
        body=body.replace(str(base),str(stage)).replace('dir=$(dirname "$(realpath "$0")")','dir='+shlex.quote(str(wd)))
        (stage/(name+'.sh')).write_text(body)
        labs[name]=[];profiles[name]=None
    for i in range(a.runs):
        for name in (list(scripts) if i%2 else list(reversed(scripts))):
            print('[launch]',name,i+1,flush=True)
            marks,profiles[name]=once(stage/(name+'.sh'),stage,profiles[name],name=='new' and a.linked)
            labs[name].append(marks)
    result=labs['new']
    if a.compare:
        assert a.runs>=3
        def summary(rows):
            typical=statistics.median(r['picture'] for r in rows[1:])
            return dict(first=rows[0]['picture'],repeatMedian=round(typical,3),runs=rows)
        result={'v1.0.0':summary(labs['old']),'v1.1.0':summary(labs['new']),
                'scope':'两份隔离临时环境交替启动。计时从 Ubuntu 内执行启动脚本到原版首个非空彩色画面；不含 Windows、WSL 唤醒、解压、登录或建角。新版本双向联机接口启用。'}
        print('medians',result['v1.0.0']['repeatMedian'],result['v1.1.0']['repeatMedian'],flush=True)
    if a.out:
        assert re.fullmatch('[a-z0-9-]+',a.out)
        (d/'verification/audit'/('startup-'+a.out+'.json')).write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
print('[ok] isolated benchmark removed; no login or saved profile touched')
