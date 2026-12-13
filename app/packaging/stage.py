"""Make an allowlisted distribution without players, previous probes, logs or QA credentials."""
from pathlib import Path
import sys, json, re, shutil, os, hashlib, argparse
ROOT=Path(__file__).resolve().parents[1]
NATIVE=ROOT/'native-check/no-reboot'
PY=Path(sys.base_prefix)
def copy(src,target):
    assert src.is_file() and not src.is_symlink(),src.name
    target.parent.mkdir(parents=True,exist_ok=True)
    if target.exists() and target.read_bytes()==src.read_bytes():return
    shutil.copyfile(src,target)
def source():
    for name in ['config','core','data','game','handlers','servers','utils']:
        for p in sorted((ROOT/'backend'/name).rglob('*')):
            if p.suffix in ('.xml','.lua') and p.is_file():yield p
    for name in ['local.lua','archive-audit.lua','archive-matrix.lua','archive-selftest.lua']:yield ROOT/'backend'/name
    for p in sorted((ROOT/'gm').iterdir()):
        if p.suffix in ('.py','.css','.html','.js','.json'):yield p
    index=ROOT/'gm/previews/manifest.json'
    yield index
    for name,h in json.loads(index.read_text(encoding='utf8'))['files'].items():
        assert re.fullmatch('[a-z0-9-]+[.]webp',name)
        p=index.parent/name
        assert hashlib.sha256(p.read_bytes()).hexdigest()==h
        yield p
    for n in ('archive-lab.sh','wine-probe.sh','lab-save-io.py','lab-viewer-bridge.py','lab-viewer.py','local-saves.py','start-local-game.py'):
        yield NATIVE/n
    yield ROOT/'native-check/resource_host.py'
    for n in ('provision.py','verify-restore.py','launcher.py','desktop.py','python.cmd','z7y.ico','stage.py','user-guide.py','assemble.py','export-environment.py','private-release.py','fallback.py','restore-release.py'):
        p=ROOT/'packaging'/n
        if p.is_file():yield p
    for n in ('audit/archive-regression.txt','audit/command-coverage.csv','audit/command-summary.json','audit/content-catalog.csv','audit/preview-availability.csv','audit/preview-index.csv','audit/preview-report.json','audit/battle-matrix.json','audit/map-catalog.csv','audit/honor-rewards.csv','check-archive.sh','check-battle-matrix.py','check-viewer-input.py','command-audit.py','check-gm-model.py'):
        p=ROOT/'verification'/n
        if p.is_file():yield p
    yield ROOT/'UPSTREAM-README.md'
def stage_app(out):
    for p in source():
        target=out/'app'/p.relative_to(ROOT)
        copy(p,target)
    for n in ('gm-picture-dex','gm-picture-wall','gm-picture-album','gm-picture-dive','z7y-launcher'):
        p=ROOT/'verification/audit'/(n+'.png')
        copy(p if p.is_file() else ROOT.parent/'guide'/(n+'.png'),out/'guide'/(n+'.png'))
    picture=ROOT/'verification/audit/spt-boss-list.png'
    if not picture.is_file():picture=ROOT/'packaging/galaxy.png'
    # The original QA PNG has a conflicting colour profile. Drop ancillary iCCP
    # metadata only: embedded pixel data and the original screenshot stay untouched.
    blob=picture.read_bytes()
    dst=bytearray(blob[:8]);pos=8
    while pos<len(blob):
        end=pos+12+int.from_bytes(blob[pos:pos+4],'big')
        assert end<=len(blob)
        if blob[pos+4:pos+8]!=b'iCCP':dst+=blob[pos:end]
        pos=end
    (out/'app/packaging/galaxy.png').write_bytes(dst)
    for name,where in [('z7y.cmd',out),('python.cmd',out/'app/packaging')]:
        (where/name).write_bytes((ROOT/'packaging'/name).read_text(encoding='utf8').replace('\n','\r\n').encode())
    (out/'备用入口.cmd').write_bytes(b'@echo off\r\nsetlocal\r\ncd /d "%~dp0"\r\nchcp 65001 >nul\r\ncall "app\\packaging\\python.cmd" "app\\packaging\\fallback.py"\r\npause\r\n')
    # GM and fallback use the same interpreter selection as the desktop.
    start=out/'app/Start-Local-Game.cmd'
    start.write_bytes(b'@echo off\r\nsetlocal\r\ncd /d "%~dp0"\r\nchcp 65001 >nul\r\ncall "packaging\\python.cmd" "native-check\\no-reboot\\start-local-game.py"\r\nif errorlevel 1 pause\r\n')
    for k in ('client','engine'):
        p=out/'data'/(k+'.json')
        assert p.is_file()
    print('[ok] source files:',sum(1 for x in source()))
def stage_python(out):
    assert sys.version_info[:2]==(3,11) and os.name=='nt'
    target=out/'runtime'
    for name in ('python.exe','pythonw.exe','python311.dll','python3.dll','vcruntime140.dll','vcruntime140_1.dll','LICENSE.txt'):
        copy(PY/name,target/name)
    for folder in ('DLLs','Lib','tcl/tcl8','tcl/tcl8.6','tcl/tk8.6'):
        for p in (PY/folder).rglob('*'):
            if not p.is_file():continue
            rel=p.relative_to(PY)
            if set(rel.parts)&{'__pycache__','site-packages','test','tests','idlelib','turtledemo','ensurepip','venv','distutils','lib2to3','config-3.11','demos','pydoc_data'}:continue
            if folder=='Lib' and p.suffix!='.py':continue
            if folder=='DLLs' and (p.suffix not in ('.dll','.pyd') or p.name.startswith(('_test','_ctypes_test','_tkinter_test'))):continue
            if p.suffix in ('.bat','.log','.pyc','.bak','.cmd','.exe'):continue
            copy(p,target/rel)
    print('[ok] shipped Windows interpreter and Tk, no user packages')
if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('destination',type=Path)
    args.add_argument('--runtime',action='store_true')
    opts=args.parse_args()
    out=opts.destination.resolve()
    assert out.name=='z7y' and (out/'data').is_dir() and not out.is_symlink()
    stage_app(out)
    if opts.runtime:stage_python(out)
