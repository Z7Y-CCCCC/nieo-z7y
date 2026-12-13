"""Read-only release verification, except for newly created disposable extraction folders.
Cloud QA deliberately uses the downloaded batch file rather than a custom unpacker.
"""
from pathlib import Path
import argparse, hashlib, json, os, subprocess as sp, sys, time, zipfile, re

TAG = 'v1.1.0'
REPO = 'Z7Y-CCCCC/nieo-z7y'
FULL = 'z7y-1.1.0-完整备份.zip'
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def check_app(base,expected,run=True):
    assert base.is_dir() and not base.is_symlink()
    assert (base/'checksums.json').read_bytes()==(expected/'checksums.json').read_bytes()
    index=json.loads((base/'checksums.json').read_text(encoding='utf8'))
    parts={}
    for n in ('client','engine'):
        doc=json.loads((base/'data'/(n+'.json')).read_text(encoding='utf8'))
        parts.update({'data/'+i['name']:i['sha256'] for i in doc['parts']})
    assert len(parts)==50 and len(index)>1800
    names=set(index)|set(parts)|{'checksums.json'}
    assert len(names)==len(index)+51
    actual={p.relative_to(base).as_posix() for p in base.rglob('*') if not p.is_dir()}
    assert actual==names,(sorted(names-actual)[:3],sorted(actual-names)[:3])
    for name,h in {**index,**parts}.items():
        f=base/name
        assert f.is_file() and f.resolve().is_relative_to(base) and not f.is_symlink() and digest(f)==h,name
    print('[ok] exact distribution:',len(names),'files;',len(index),'program entries, index + 50 hashed parts',flush=True)
    if run:
        p=sp.run(['cmd.exe','/d','/c','z7y.cmd','--check-start'],cwd=base,capture_output=True,timeout=195)
        assert p.returncode==0 and b'[ok] z7y starter' in p.stdout,('self-test',p.returncode)
        print('[ok] Windows launcher, without opening a character:',p.stdout.decode('utf8','replace').splitlines()[-1][:160],flush=True)
    return len(names)

def download(folder,out,name):
    dst=folder/name
    if not dst.exists():
        for i in range(5):
            p=sp.run(['gh','release','download',TAG,'--repo',REPO,'--pattern',name,'--dir',str(folder)],
                     capture_output=True,timeout=240)
            if p.returncode==0:break
            time.sleep((i+1)*2)
    assert dst.is_file() and not dst.is_symlink() and digest(dst)==digest(out/name),name
    print('[ok] GitHub attachment',name,flush=True)

def run_restore(folder):
    p=sp.run(['cmd.exe','/d','/c','z7y-restore.cmd'],cwd=folder,stdout=sp.PIPE,stderr=sp.STDOUT,input=b'\r\n\r\n',timeout=10800)
    out=p.stdout.decode('utf8','replace')
    if p.returncode!=0 or '恢复完成。请双击 z7y-recovered' not in out:
        for line in out.splitlines()[-12:]:
            if line.startswith(('恢复暂停：','程序包或解压目录校验失败','恢复未完成。','请先安装')):print(line[:135],flush=True)
        raise RuntimeError('Cloud restore incomplete')
    got,used=out.count('已下载  z7y-'),out.count('已核实  z7y-')
    print('[ok] actual GitHub restore:',got,'downloaded,',used,'reused',flush=True)
    assert got+used==50
    return got,used

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('candidate',type=Path)
    ap.add_argument('mode',choices=['local','cloud','installed','resume','negative'])
    ap.add_argument('folder',type=Path)
    opt=ap.parse_args()
    out=opt.candidate.resolve();folder=opt.folder.resolve()
    assert (out/'z7y/checksums.json').is_file() and out!=folder
    assert sys.platform=='win32' and __debug__
    if opt.mode=='installed':
        check_app(folder,out/'z7y')
        return
    assert folder.is_relative_to(out.parent) and not folder.is_relative_to(out) and folder.name.startswith('verify-110-')
    if opt.mode=='local':
        folder.mkdir(exist_ok=False)
        src=out/FULL
        assert digest(src)==(out/'完整包校验.txt').read_text(encoding='utf-8-sig').split()[0]
        with zipfile.ZipFile(src) as z:
            assert len(z.namelist())==len(set(z.namelist()))
            assert all(n.startswith('z7y/') and '..' not in n.split('/') and ':' not in n and '\\' not in n for n in z.namelist())
        program="$ErrorActionPreference='Stop';Add-Type -AssemblyName System.IO.Compression.FileSystem;[IO.Compression.ZipFile]::ExtractToDirectory($env:Z7Y_QA_SRC,$env:Z7Y_QA_DST)"
        sp.run(['powershell.exe','-NoLogo','-NoProfile','-NonInteractive','-Command',program],
               env={**os.environ,'Z7Y_QA_SRC':str(src),'Z7Y_QA_DST':str(folder)},check=True,timeout=1500)
        print('[ok] independently extracted with Windows .NET; ZIP digest matched',flush=True)
        check_app(folder/'z7y',out/'z7y')
        return
    if opt.mode=='negative':
        folder.mkdir(exist_ok=False)
        (folder/'z7y-restore.cmd').write_bytes((out/'z7y-restore.cmd').read_bytes())
        saved=folder/'z7y-recovered/z7y'
        saved.mkdir(parents=True)
        sentinel=saved/'keep.txt';sentinel.write_bytes(b'keep-this')
        target=saved.parent/'z7y-Windows-x64.zip'
        for payload in (b'not a zip',(out/'z7y-Windows-x64.zip').read_bytes()):
            target.write_bytes(payload)
            p=sp.run(['cmd.exe','/d','/c','z7y-restore.cmd'],cwd=folder,input=b'\r\n',capture_output=True,timeout=90)
            assert p.returncode and '程序包或解压目录校验失败' in p.stdout.decode('utf8','replace')
            assert list(saved.iterdir())==[sentinel] and sentinel.read_bytes()==b'keep-this'
        print('[ok] invalid app zip and incomplete existing install refused without replacing existing content')
        return
    folder.mkdir(exist_ok=opt.mode=='resume')
    p=sp.run(['gh','repo','view',REPO,'--json','visibility,nameWithOwner'],capture_output=True,check=True,timeout=90)
    assert json.loads(p.stdout)=={'visibility':'PRIVATE','nameWithOwner':REPO}
    for name in ('z7y-restore.cmd','SHA256SUMS.txt','z7y-room-server-1.1.0.zip'):download(folder,out,name)
    if opt.mode=='cloud':assert not (folder/'z7y-recovered').exists()
    got,used=run_restore(folder)
    if opt.mode=='cloud':assert got==50
    assert digest(folder/'z7y-recovered/z7y-Windows-x64.zip')==digest(out/'z7y-Windows-x64.zip')
    check_app(folder/'z7y-recovered/z7y',out/'z7y')
    assert run_restore(folder)==(0,50)
    print('[ok] resume skipped every verified asset; no save accessed')
if __name__=='__main__':main()
