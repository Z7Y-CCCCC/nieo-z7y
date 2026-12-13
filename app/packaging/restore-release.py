"""Restore the private release to this folder. No account material is read or stored here."""
import concurrent.futures, hashlib, json, os, re, subprocess, sys, time, shutil
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
DATA=ROOT/'data'
REPO='Z7Y-CCCCC/nieo-z7y'
TAG='v1.1.0'
def require(ok,text):
    if not ok:raise ValueError(text)
def safe(p):
    return p.resolve().parent==DATA.resolve() and not p.is_symlink()
def valid(p,row):
    if not p.is_file() or not safe(p) or p.stat().st_size!=row['bytes']:return False
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()==row['sha256']
def files():
    require(DATA.is_dir() and DATA.resolve()==ROOT/'data','请使用完整的 z7y 目录。')
    rows=[]
    for kind in ['client','engine']:
        doc=json.loads((DATA/(kind+'.json')).read_text(encoding='utf8'))
        for i,r in enumerate(doc['parts'],1):
            require(r['name']==f'z7y-{kind}-{i:03d}.part' and re.fullmatch('[0-9a-f]{64}',r['sha256']),'分卷清单无效。')
            rows.append(r)
    require(len(rows)==50,'分卷数量不一致。')
    return rows
def fetch(row):
    name=row['name'];p=DATA/name
    if not safe(p):raise ValueError('请使用普通本地文件夹。')
    if valid(p,row):return '已核实'
    require(not os.path.lexists(p),'同名分卷不完整，请移到其他位置后重试：'+name)
    for attempt in range(4):
        temp=DATA/(name+'.download')
        require(safe(temp),'下载目录不正确。')
        # Resume completed parts, never overwrite a user's file.
        if temp.exists():
            if valid(temp,row):
                temp.rename(p);return '已核实'
            require(temp.is_file() and temp.stat().st_nlink==1,'请检查临时目录。')
            temp.unlink()
        try:
            result=subprocess.run(['gh','release','download',TAG,'--repo',REPO,'--pattern',name,'--output',str(temp)],
                stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=840)
            if result.returncode==0 and valid(temp,row):
                temp.rename(p);return '已下载'
        except subprocess.TimeoutExpired:pass
        time.sleep(3*(attempt+1))
    raise ValueError('下载未完成，请检查 GitHub 连接，重新运行可续传：'+name)
def main():
    rows=files()
    require(shutil.which('gh'),'请安装 GitHub CLI。')
    check=subprocess.run(['gh','repo','view',REPO,'--json','visibility','--jq','.visibility'],
                          capture_output=True,timeout=50)
    require(not check.returncode and check.stdout.strip()==b'PRIVATE','请在 GitHub CLI 登录有权限的账号。')
    print('正在恢复 z7y 版本的原客户端和运行环境。已核实的分卷不会重复下载。')
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        jobs={pool.submit(fetch,row):row['name'] for row in rows}
        for num,job in enumerate(concurrent.futures.as_completed(jobs),1):
            print('%2d/%d  %s  %s'%(num,len(rows),job.result(),jobs[job]),flush=True)
    print('已核实全部 50 个分卷。可双击 z7y.cmd。此备份不包含个人角色。')
if __name__=='__main__':
    try:main()
    except Exception as ex:
        print('恢复暂停：',str(ex) if isinstance(ex,ValueError) else '请检查网络、空间和 GitHub CLI 登录状态，再打开恢复程序。')
        sys.exit(1)
