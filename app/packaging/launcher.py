"""Machine-readable startup messages. No credentials or save contents on stdout."""
from pathlib import Path
import hashlib, json, os, subprocess, sys, re, runpy, traceback

APP=Path(__file__).resolve().parents[1]
BASE=APP.parent
WSL=Path(os.environ['SystemRoot'])/'System32/wsl.exe'
MARKER=Path(os.environ['LOCALAPPDATA'])/'NieoArchive/player.lab'
def emit(s):print(s,flush=True)
class Problem(Exception):pass
def bundled():
    for k in ['app/gm/index.html','app/gm/content.json','app/backend/local.lua','app/gm/previews/manifest.json',
              'app/native-check/no-reboot/start-local-game.py','app/packaging/provision.py',
              'runtime/python.exe','runtime/python311.dll','runtime/DLLs/_tkinter.pyd','开始使用.html']:
        if not (BASE/k).is_file():raise Problem('files')
def verify_app():
    index=BASE/'checksums.json'
    if not index.is_file():raise Problem('files')
    for name,digest in json.loads(index.read_text(encoding='utf8')).items():
        p=BASE/name
        if not p.is_file() or not p.resolve().is_relative_to(BASE) or p.is_symlink():raise Problem('files')
        with p.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=digest:raise Problem('files')
    emit('APP_OK')
def environment(op):
    if not WSL.is_file():raise Problem('wsl')
    args=[str(WSL),'-d','Ubuntu','-u','root','--exec','/usr/bin/python3','-I','-B','-u','app/packaging/provision.py',op]
    result=None
    with subprocess.Popen(args,cwd=BASE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,stdin=subprocess.DEVNULL,
                          creationflags=subprocess.CREATE_NO_WINDOW) as p:
        for raw in p.stdout:
            s=raw.decode('ascii',errors='replace').strip()
            if s in ('READY','AVAILABLE','VERIFIED','VERIFIED_NEW'):result=s
            elif re.fullmatch(r'PART (client|engine) [0-9]+ [0-9]+',s):emit(s)
            elif s.startswith('FAIL '):result=s
        code=p.wait()
    if (result or '').startswith('FAIL '):raise Problem(result.split(' ')[1])
    if code or not result:raise Problem('wsl')
    return result
def execute(op):
    bundled()
    if op=='verify':
        verify_app()
        emit(environment('verify'));return
    state=environment('status')
    exists=MARKER.is_file()
    if state=='AVAILABLE' and exists:raise Problem('orphan')
    if op=='status':
        emit(state+(' SAVED' if exists else ' NEW'));return
    if op=='install':
        if state!='READY':state=environment('install')
        emit(state+(' SAVED' if exists else ' NEW'));return
    if state!='READY':raise Problem('prepare')
    if op=='play':
        args=['native-check/no-reboot/start-local-game.py']
    elif op in ('gm','saves'):
        if not exists:raise Problem('first')
        args=['gm/server.py','--saves' if op=='saves' else '--launcher']
    else:raise Problem('invalid')
    with subprocess.Popen([sys.executable,'-I','-B','-X','utf8','-u',*args],cwd=APP,stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW) as p:
        for raw in p.stdout:
            s=raw.decode('utf8',errors='replace')
            for pattern,code in [('正在打开游戏窗口','GAME_OPEN'),('正在关闭本地游戏','SAVING'),('本机加密备份已核对','SAVED'),
                                 ('本次未能生成','BACKUP_WARNING'),('启动器已在运行','RUNNING'),('GM 已启动','GM_OPEN')]:
                if pattern in s:emit(code)
        if p.wait():raise Problem(op)
    emit('DONE')
if __name__=='__main__':
    try:execute(sys.argv[1])
    except Problem as err:emit('ERROR '+str(err));sys.exit(1)
    except Exception:emit('ERROR files');sys.exit(1)
