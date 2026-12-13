"""Read-only bulk check. Run under Ubuntu, in the source directory. No player profile."""
import contextlib, csv, hashlib, http.client, json, os, runpy, threading, time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote

project=Path(__file__).resolve().parents[1]
audit=project/'verification/audit'
root=Path('/var/tmp/nieo-wine-dlCu5i/game-dsplLm/original/NieoData').resolve(strict=True)
def data(name):
    with (audit/name).open(encoding='utf-8-sig',newline='') as f:return list(csv.reader(f))[1:]
def put(name,cols,rows):
    with (audit/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(cols);w.writerows(rows)
def main():
    start=time.monotonic()
    issues=[];heads=Counter();suffix=Counter();total=0
    scenes=data('map-catalog.csv')
    catalogue=data('content-catalog.csv')
    referenced={n for row in catalogue for n in row[7].splitlines() if n}
    all_maps={row[1] for row in scenes}
    audio={row[2] for row in scenes if row[2].endswith('.mp3')}
    modules={p.relative_to(root).as_posix() for p in (root/'module').rglob('*.swf')}
    focus=referenced|all_maps|audio|modules|{'index.html','Client.swf','nieo.manifest','version.swf','crossdomain.xml'}
    hashes={};info=hashlib.sha256()
    for p in sorted(root.rglob('*')):
        if not p.is_file():continue
        n=p.relative_to(root).as_posix()
        if p.is_symlink() or not p.resolve().is_relative_to(root):
            issues.append([n,'unexpected link']);continue
        suffix[p.suffix.lower()]+=1
        size=p.stat().st_size;total+=size
        with p.open('rb') as f:
            magic=f.read(8);f.seek(0);h=hashlib.file_digest(f,'sha256').hexdigest()
        if n in focus:hashes[n]=(size,h)
        info.update((n+'\0'+str(size)+'\0'+h+'\n').encode())
        if not size:issues.append([n,'empty'])
        if p.suffix.lower()=='.swf':
            tag='NIEOF' if magic[:5]==b'NIEOF' else magic[:3].hex()
            heads[tag]+=1
            if size<8 or (magic[:5]!=b'NIEOF' and magic[:3] not in (b'FWS',b'CWS',b'ZWS')):issues.append([n,'unknown header'])
    print('[read]',sum(suffix.values()),'files;',len(modules),'modules;',len(focus),'routes',flush=True)
    os.environ['NIEO_ASSET_ROOT']=str(root);os.environ['NIEO_LOCAL_IP']='0'
    mod=runpy.run_path(str(project/'native-check/resource_host.py'))
    class Local(ThreadingHTTPServer):
        request_queue_size=32
        daemon_threads=True
    results={}
    with Local(('127.0.0.1',0),mod['ResourceHandler']) as server:
        def request(name):
            if name not in hashes:return name,'缺文件'
            c=http.client.HTTPConnection('127.0.0.1',server.server_address[1],timeout=15)
            try:
                c.request('GET','/'+quote(name));resp=c.getresponse()
                h=hashlib.sha256();count=0
                while b:=resp.read(131072):h.update(b);count+=len(b)
                ok=resp.status==200 and hashes[name]==(count,h.hexdigest())
                return name,('原字节一致' if ok else '响应异常 '+str(resp.status))
            except Exception as e:return name,type(e).__name__
            finally:c.close()
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        with open(os.devnull,'w') as sink,contextlib.redirect_stdout(sink),ThreadPoolExecutor(max_workers=4) as pool:
            results=dict(pool.map(request,sorted(focus)))
        server.shutdown();thread.join()
    errors={k:v for k,v in results.items() if v!='原字节一致'}
    rows=[]
    for row in catalogue:
        files=row[7].splitlines()
        bad=[n for n in files if n in errors]
        status='通过' if files and not bad else '无路径' if not files else '异常'
        rows.append([row[0],row[1],status,len(files),row[2],row[3],'\n'.join(bad)])
    put('z7y-content-check.csv',['类别','名称','资源交付','请求文件数','既有玩法证据','范围及限制','异常路径'],rows)
    put('z7y-minigames.csv',['类别','名称','资源交付','请求文件数','既有玩法证据','范围及限制','异常路径'],[r for r in rows if r[0]=='小游戏'])
    report={'scanned':sum(suffix.values()),'bytes':total,'treeSHA256':info.hexdigest(),'types':dict(suffix),'containers':dict(heads),
            'fileIssues':issues,'localHTTP':len(focus),'httpFailures':errors,'catalogue':len(rows),
            'contentPassed':sum(r[2]=='通过' for r in rows),'miniGames':sum(r[0]=='小游戏' for r in rows),
            'miniPassed':sum(r[0]=='小游戏' and r[2]=='通过' for r in rows),'maps':len(all_maps),'mapMusic':len(audio),
            'modules':len(modules),'elapsedSeconds':round(time.monotonic()-start,2),
            'scope':'原版资源逐文件读取，重点入口经真实本地资源服务逐字节比对；不是通关或领奖证明。'}
    (audit/'z7y-asset-check.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print({k:report[k] for k in ['scanned','containers','localHTTP','catalogue','contentPassed','miniGames','miniPassed','maps','modules','elapsedSeconds']})
    print('file issues',len(issues),'http issues',len(errors))
    if errors or issues:print('sample',issues[:3],list(errors.items())[:3])
    assert sum(suffix.values())==41247 and len(rows)==389 and len(modules)==353
    if errors or issues:raise SystemExit(1)
if __name__=='__main__':main()
