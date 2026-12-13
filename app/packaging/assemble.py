"""Reproducible private z7y 1.1.0 release: compact program, 50 immutable part files,
a complete local ZIP, checksums and an independently curated Git source snapshot.
"""
from pathlib import Path
import argparse, runpy, hashlib, shutil, os, json, zipfile, sys, re, time
HERE=Path(__file__).resolve().parent
def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def allowed(p):
    assert not p.is_symlink()
    assert p.name.lower() not in {'player.lab','users.json','thumbs.db','desktop.ini','test-save.json','_netrc','.env'}
    assert p.suffix.lower() not in {'.log','.nieosave','.tmp','.bak','.lab','.xwd','.pcm','.obj','.pem','.pfx','.test','.part~','.pyc'}
def makezip(dest,base,files,keep=()):
    temp=dest.with_suffix('.partial')
    with zipfile.ZipFile(temp,'w',allowZip64=True,compresslevel=5) as z:
        for item in files:
            rel=item.relative_to(base).as_posix()
            allowed(item)
            assert rel.startswith('z7y/') and '..' not in Path(rel).parts
            info=zipfile.ZipInfo(rel,date_time=(2026,12,13,12,0,0))
            info.create_system=0
            info.external_attr=0x20
            info.compress_type=zipfile.ZIP_STORED if item.suffix.lower() in {'.png','.webp','.part','.ico'} else zipfile.ZIP_DEFLATED
            with item.open('rb') as src,z.open(info,'w') as target:
                shutil.copyfileobj(src,target,2**20)
        assert len(z.namelist())==len(set(z.namelist()))
    with zipfile.ZipFile(temp) as z:
        assert z.testzip() is None
        assert set(z.namelist())=={p.relative_to(base).as_posix() for p in files}
        for name,h in keep:
            with z.open('z7y/data/'+name) as f:assert hashlib.file_digest(f,'sha256').hexdigest()==h
    temp.replace(dest)
    print('[zip CRC and paths ok]',dest.name,len(files),dest.stat().st_size,flush=True)
def audit(base):
    assets=[]
    for k in ['engine','client']:
        data=json.loads((base/'data'/(k+'.json')).read_text(encoding='utf8'))
        assert data['kind']==k
        for row in data['parts']:
            p=base/'data'/row['name']
            assert p.parent==base/'data' and p.is_file() and not p.is_symlink() and p.stat().st_size==row['bytes']
            assets.append((p,row['sha256']))
    assert {f for f in (base/'data').glob('*.part')}=={p for p,h in assets}
    assert len(assets)==50
    return assets
def local(base):
    files=[]
    for p in sorted(base.rglob('*')):
        if p.is_dir():continue
        allowed(p)
        rel=p.relative_to(base)
        if p.suffix=='.part' or rel.as_posix()=='checksums.json':continue
        assert rel.parts[0] in {'runtime','data','app','guide','开始使用.html','功能检查.html','备用入口.cmd','z7y.cmd','版本说明.txt'}
        if rel.parts[0]=='data':assert rel.name in ('engine.json','client.json')
        if rel.parts[0]=='runtime':assert 'site-packages' not in rel.parts and '__pycache__' not in rel.parts
        if rel.parts[0]=='guide':
            assert rel.name in {n+'.png' for n in ('gm-picture-dex','gm-picture-wall','gm-picture-album','gm-picture-dive','z7y-launcher','room-turn','room-lobby')}
        if rel.parts[0]=='app':
            assert p.suffix.lower() in {'.lua','.xml','.js','.css','.html','.json','.cmd','.py','.sh','.md','.txt','.csv','.webp','.ico','.png','.cjs','.z7y'}
            if p.suffix.lower()=='.z7y':
                assert rel.as_posix()=='app/backend/startup.z7y'
                raw,key=runpy.run_path(str(base/'app/native-check/no-reboot/server-bundle.py'))['build'](base/'app/backend')
                assert p.read_bytes()==raw and 'server_digest='+key in (base/'app/native-check/no-reboot/archive-lab.sh').read_text(encoding='utf8')
            elif p.suffix.lower() not in {'.webp','.png','.ico'}:
                content=p.read_bytes()
                if rel.as_posix()=='app/verification/check-gm-model.py':content=content.replace(b'lab-'+b'QAtest',b'fixture')
                assert not re.search(rb'(?:gh[pors]_[0-9a-zA-Z]{30,}|github_pat_[A-Za-z0-9_]{30,}|BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY|[a-zA-Z]:[\\/]Users[\\/]\d+|lab-(?!XXXXXX)(?=[a-zA-Z0-9]{0,5}[A-Z])(?=[a-zA-Z0-9]{0,5}[a-z])[a-zA-Z0-9]{6}(?![a-zA-Z0-9]))',content),rel
        files.append(p)
    return files
def main():
    args=argparse.ArgumentParser()
    args.add_argument('folder',type=Path)
    args.add_argument('--publish-source',type=Path)
    args.add_argument('--full',action='store_true')
    args.add_argument('--local-only',action='store_true')
    a=args.parse_args()
    out=a.folder.resolve()
    base=out/'z7y'
    assert (base/'z7y.cmd').is_file() and (base/'app/gm/previews/manifest.json').is_file()
    assets=audit(base)
    index=base/'checksums.json'
    if not a.local_only:
        runpy.run_path(str(HERE/'feature-report.py'))['render'](base)
        runpy.run_path(str(HERE/'user-guide.py'))['guide'](base)
        copy=runpy.run_path(str(HERE/'stage.py'))['copy']
        notes=base/'版本说明.txt'
        notes.write_text((HERE/'player-notes.txt').read_text(encoding='utf-8-sig'),encoding='utf-8-sig',newline='\r\n')
        files=local(base)
        hashes={p.relative_to(base).as_posix():digest(p) for p in files}
        assert not any(k.startswith('data/') and k.endswith('.part') for k in hashes)
        index.write_text(json.dumps(hashes,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
        files.append(index)
        app=out/'z7y-Windows-x64.zip'
        makezip(app,out,files)
        template=(HERE/'z7y-restore.cmd').read_text(encoding='utf8')
        assert template.count('ZIP_DIGEST')==1
        recover=out/'z7y-restore.cmd'
        recover.write_bytes(template.replace('ZIP_DIGEST',digest(app)).replace('\n','\r\n').encode())
        room=runpy.run_path(str(HERE/'room-package.py'))['package'](out)
        sums=out/'SHA256SUMS.txt'
        sums.write_text(''.join(h+'  '+p.name+'\n' for p,h in [(app,digest(app)),(recover,digest(recover)),(room,digest(room)),*assets]),encoding='ascii',newline='\n')
        if a.publish_source:
            pub=a.publish_source.resolve()
            assert pub.name=='nieo-z7y-publish' and (pub/'.git').is_dir()
            for p in files:
                rel=p.relative_to(base)
                if rel.parts[0] in ('runtime','data') or p==index:continue
                copy(p,pub/rel)
            for p in [recover,sums]:copy(p,pub/p.name)
            for k in ['engine.json','client.json']:copy(base/'data'/k,pub/'manifests'/k)
            for n in ('z7y.cmd','z7y-restore.cmd'):
                copy(HERE/n,pub/'app/packaging'/n)
            print('[ok] source snapshot excludes all saves, installation payloads and runtime binaries')
        print('[verified] app',digest(app),'records',len(hashes),flush=True)
    else:
        files=local(base)
        doc=json.loads(index.read_text(encoding='utf8'))
        assert doc=={p.relative_to(base).as_posix():digest(p) for p in files}
        files.append(index)
    if a.full:
        dest=out/'z7y-1.1.0-完整备份.zip'
        makezip(dest,out,files+[p for p,h in assets],((p.name,h) for p,h in assets))
        result=digest(dest)
        (out/'完整包校验.txt').write_text(result+'  '+dest.name+'\n',encoding='utf-8-sig')
        print('[ok] full ZIP SHA-256',result,flush=True)
if __name__=='__main__':main()
