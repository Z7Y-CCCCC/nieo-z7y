"""Machine-readable startup messages. No credentials or save contents on stdout."""
from pathlib import Path
import os, subprocess, sys, re

APP=Path(__file__).resolve().parents[1]
BASE=APP.parent
WSL=Path(os.environ['SystemRoot'])/'System32/wsl.exe'
MARKER=Path(os.environ['LOCALAPPDATA'])/'NieoArchive/player.lab'
def emit(s):print(s,flush=True)
class Problem(Exception):pass
def bundled():
    for k in ['app/gm/index.html','app/gm/content.json','app/backend/local.lua','app/gm/previews/manifest.json',
              'app/native-check/no-reboot/start-local-game.py','app/packaging/provision.py',
              'app/friends/room.py','app/friends/index.html','app/friends/room.js','app/friends/room.css',
              'app/friends/service.js','app/friends/peerjs.min.js','app/backend/game/archive_link.lua',
              'app/backend/startup.z7y','app/native-check/no-reboot/server-bundle.py',
              'runtime/python.exe','runtime/python311.dll','runtime/DLLs/_tkinter.pyd','开始使用.html','功能检查.html']:
        if not (BASE/k).is_file():raise Problem('files')
def verify_app(emit=emit):
    import hashlib, json
    index=BASE/'checksums.json'
    if not index.is_file():raise Problem('files')
    for name,digest in json.loads(index.read_text(encoding='utf8')).items():
        p=BASE/name
        if not p.is_file() or not p.resolve().is_relative_to(BASE) or p.is_symlink():raise Problem('files')
        with p.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=digest:raise Problem('files')
    emit('APP_OK')
def environment(op,emit=emit):
    if not WSL.is_file():raise Problem('wsl')
    args=[str(WSL),'-d','Ubuntu','-u','root']
    if op=='status':
        # No traversal of a mounted OneDrive tree when the installation exists.
        # The same host, permissions and original-file checks still run in Ubuntu.
        program=(APP/'packaging/provision.py').read_text(encoding='utf8')
        args+=['--cd','/','--exec','/usr/bin/python3','-I','-B','-S','-u','-c',program,'installed']
        try:
            p=subprocess.run(args,cwd=BASE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                             stdin=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW,timeout=110)
        except subprocess.TimeoutExpired:raise Problem('wsl')
        result=p.stdout.decode('ascii','replace').strip()
        if result.startswith('FAIL '):raise Problem(result.split(' ')[1])
        if p.returncode:
            # WSL emits a UTF-16 status on some Windows builds. Report the
            # cause without printing local details or altering any OS policy.
            if b'E_ACCESSDENIED' in p.stdout.replace(b'\0',b''):
                raise Problem('access')
            if b'WSL_E_DISTRO_NOT_FOUND' in p.stdout.replace(b'\0',b''):
                raise Problem('ubuntu')
            raise Problem('wsl')
        if result=='READY':return result
        if result!='NEW_INSTALL':raise Problem('wsl')
        # Only a truly new install needs Windows-mounted manifests. Reuse
        # provision.catalog instead of maintaining a second parser here.
        if MARKER.is_file():raise Problem('orphan')
        args=[str(WSL),'-d','Ubuntu','-u','root']
    args+=['--exec','/usr/bin/python3','-I','-B','-S','-u','app/packaging/provision.py',op]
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
def execute(op,emit=emit,ready=False,room_request=None):
    bundled()
    if op=='verify':
        verify_app(emit)
        emit(environment('verify',emit));return
    # The in-process panel has already validated this installation. The game
    # worker also rechecks the original client and profile before opening it.
    state='READY' if ready and op in ('play','gm','saves') else environment('status',emit)
    exists=MARKER.is_file()
    if state=='AVAILABLE' and exists:raise Problem('orphan')
    if op=='status':
        emit(state+(' SAVED' if exists else ' NEW'));return
    if op=='install':
        if state!='READY':state=environment('install',emit)
        emit(state+(' SAVED' if exists else ' NEW'));return
    if state!='READY':raise Problem('prepare')
    if op=='play':
        args=['native-check/no-reboot/start-local-game.py']
        if room_request is not None:args.append('--panel')
    elif op in ('gm','saves'):
        if not exists:raise Problem('first')
        args=['gm/server.py','--saves' if op=='saves' else '--launcher']
    else:raise Problem('invalid')
    control=op=='play' and room_request is not None
    with subprocess.Popen([sys.executable,'-I','-S','-B','-X','utf8','-u',*args],cwd=APP,stdin=subprocess.PIPE if control else subprocess.DEVNULL,
                          stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW) as p:
        if control:
            import threading
            def requests():
                while p.poll() is None:
                    if room_request.wait(.4):
                        room_request.clear()
                        try:p.stdin.write(b'ROOM\n');p.stdin.flush()
                        except (OSError,ValueError):return
            threading.Thread(target=requests,daemon=True).start()
        for raw in p.stdout:
            s=raw.decode('utf8',errors='replace')
            for pattern,code in [('好友房间已打开','ROOM_OPEN'),('无法打开好友房间','ROOM_FAILED'),('本地服务已就绪','SERVICES_READY'),('正在打开游戏窗口','GAME_OPEN'),('正在关闭本地游戏','SAVING'),('本机加密备份已核对','SAVED'),
                                 ('本次未能生成','BACKUP_WARNING'),('启动器已在运行','RUNNING'),('GM 已启动','GM_OPEN')]:
                if pattern in s:emit(code)
        if p.wait():raise Problem(op)
    emit('DONE')
if __name__=='__main__':
    try:execute(sys.argv[1])
    except Problem as err:emit('ERROR '+str(err));sys.exit(1)
    except Exception:emit('ERROR files');sys.exit(1)
