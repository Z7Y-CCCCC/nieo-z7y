"""Resume a verified, PRIVATE GitHub draft. Never mirror a raw directory."""
import argparse, subprocess as sp, sys, json, hashlib, time, re
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
REPO='Z7Y-CCCCC/nieo-z7y'
TAG='v1.1.0'
def gh(*args,timeout=85):
    p=sp.run(['gh',*args],stdout=sp.PIPE,stderr=sp.PIPE,timeout=timeout)
    if p.returncode:raise RuntimeError(f'gh {args[0]} {args[1]} failed ({p.returncode})')
    return p.stdout.decode('utf8')
def remote():
    repo=json.loads(gh('repo','view',REPO,'--json','visibility,nameWithOwner'))
    if repo!={'visibility':'PRIVATE','nameWithOwner':REPO}:raise RuntimeError('Private repository required.')
    release=json.loads(gh('release','view',TAG,'--repo',REPO,'--json','assets,isDraft,tagName'))
    if release['tagName']!=TAG:raise ValueError('Wrong release')
    return release['isDraft'],{x['name']:x for x in release['assets']}
def inspect(files):
    return {p.name:{'bytes':p.stat().st_size,'sha256':hashlib.file_digest(p.open('rb'),'sha256').hexdigest()} for p in files}
def matches(meta,asset):
    return asset and asset.get('state')=='uploaded' and asset['size']==meta['bytes'] and asset.get('digest')=='sha256:'+meta['sha256']
def upload(p,meta):
    for attempt in range(6):
        try:
            # The publishing account is already signed in via its own CLI.
            # No tokens, URLs with temporary signatures, or session logs are recorded.
            gh('release','upload',TAG,str(p),'--repo',REPO,timeout=420)
            print('[uploaded]',p.name,flush=True)
            return
        except (sp.TimeoutExpired,RuntimeError):
            time.sleep(4*(attempt+1))
            try:draft,assets=remote()
            except (sp.TimeoutExpired,RuntimeError):continue
            if matches(meta,assets.get(p.name)):return
            if not draft or (p.name in assets and assets[p.name].get('state')=='uploaded'):raise
            if p.name in assets:
                # Only our own incomplete unpublished upload; never overwrite a completed asset.
                if assets[p.name].get('state')!='starter':raise
                gh('release','delete-asset',TAG,p.name,'--repo',REPO,'--yes')
    raise RuntimeError('Upload incomplete: '+p.name)
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('folder',type=Path)
    ap.add_argument('kind',choices=['engine','client','app','verify'])
    ap.add_argument('--threads',type=int,choices=[1,2,3,4],default=2)
    args=ap.parse_args()
    root=args.folder.resolve()
    data=root/'z7y'/'data'
    files={}
    if args.kind in ('client','engine','verify'):
        for kind in (['engine','client'] if args.kind=='verify' else [args.kind]):
            doc=json.loads((data/(kind+'.json')).read_text(encoding='utf8'))
            assert doc['kind']==kind and doc['format']==1
            for i,part in enumerate(doc['parts'],1):
                assert part['name']==f'z7y-{kind}-{i:03d}.part'
                p=data/part['name']
                assert not p.is_symlink() and p.is_file()
                assert p.stat().st_size==part['bytes'] and hashlib.sha256(p.read_bytes()).hexdigest()==part['sha256']
                files[p]=part
    if args.kind in ('app','verify'):
        for name in ['z7y-Windows-x64.zip','z7y-restore.cmd','SHA256SUMS.txt','z7y-room-server-1.1.0.zip']:
            p=root/name
            assert not p.is_symlink() and p.is_file()
            files[p]=inspect([p])[name]
    draft,assets=remote()
    pending=[]
    for p,meta in files.items():
        if matches(meta,assets.get(p.name)):continue
        if p.name in assets:raise RuntimeError('Existing mismatched asset: '+p.name)
        pending.append(p)
    if args.kind=='verify':
        assert set(assets)=={p.name for p in files} and not pending
    else:
        if not draft:raise RuntimeError('Refusing to edit a published release')
        with ThreadPoolExecutor(max_workers=args.threads) as pool:
            jobs=[pool.submit(upload,p,files[p]) for p in pending]
            for job in as_completed(jobs):job.result()
    draft,assets=remote()
    assert all(matches(meta,assets.get(p.name)) for p,meta in files.items())
    print('[verified private]',args.kind,len(files),'assets,',sum(x['bytes'] for x in files.values()),'bytes, SHA-256 matches, draft:',draft)
if __name__=='__main__':main()
