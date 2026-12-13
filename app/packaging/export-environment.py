"""Build the two offline payloads from this installation. No profile/host backup.
This publisher is for the package maintainer, never needed to play.
"""
from pathlib import Path
from hashlib import sha256
import subprocess, os, sys, json

EXPORT=r'''
import os,sys,tarfile,gzip,stat,hashlib
from pathlib import Path, PurePosixPath
base=Path('/var/tmp/nieo-wine-dlCu5i')
os.chdir(base)
assert os.getuid()==0 and base.stat().st_uid==0 and not base.is_symlink()
original='game-dsplLm/original'
kit='game-dsplLm/kit'
checks={'Nieo.exe':'e984017ba4bbcf6f4150c19d40563ba7393f2cdf6c70e436cab5230a0035f634',
        'NieoData/nieo.manifest':'21421f9c2b56ba0d15b74df0b76f85ab0b67fa88e07e2bf97e08892c798ed472',
        'NieoData/ip.txt':'986571b2e00f015ad3de66276bba36c47887b802c88363d0e42c9b2b70adbafc'}
for k,h in checks.items():
    assert hashlib.sha256((Path(original)/k).read_bytes()).hexdigest()==h
client=sys.argv[1]=='client'
allowed=[original] if client else ['root','private-audio/opt']+[kit+'/'+k for k in ('luvi-linux-x64','luvit-app.zip','resource_host.py')]
# This is the read-only private runtime root, NOT the Ubuntu distro's /.
# Empty mountpoints are required. Never descend into writable runtime state.
empty=('root/root','root/tmp','root/home','root/dev','root/proc','root/run','root/sys','root/mnt','root/media','root/boot','root/state','root/kit','root/original','root/var/log','root/var/cache','root/var/tmp','root/var/backups','root/var/lib/apt','root/var/lib/dpkg','root/var/lib/systemd','root/var/spool','root/etc/ssl/private','root/etc/apt/auth.conf.d')
exclude=('root/etc/hostname','root/etc/resolv.conf','root/etc/shadow','root/etc/shadow-','root/etc/gshadow','root/etc/gshadow-','root/etc/machine-id','root/etc/subuid','root/etc/subgid','root/etc/passwd-','root/etc/group-','root/etc/hosts.allow','root/etc/hosts.deny','root/etc/apt/auth.conf','root/etc/ssh')
count=size=0
def filtered(t):
    global count,size
    n=t.name
    if n in exclude or (n in empty and not t.isdir()) or any(n.startswith(d+'/') for d in empty):return None
    assert any(n==d or n.startswith(d+'/') for d in allowed)
    assert not n.startswith('/') and '..' not in PurePosixPath(n).parts
    assert t.isfile() or t.isdir() or (not client and (t.issym() or t.islnk())),n
    if client:
        assert n in (original,original+'/Nieo.exe') or n.startswith(original+'/NieoData')
    if t.isfile():
        assert not n.endswith(('.nieosave','.test','.xwd','.pcm','.log','.key')) and not n.endswith('/users.json'),n
        count+=1;size+=t.size
    t.uid=t.gid=0;t.uname=t.gname=''
    t.mtime=1795910400
    t.mode &= 0o777
    t.pax_headers={}
    return t
with gzip.GzipFile(filename='',fileobj=sys.stdout.buffer,mode='wb',compresslevel=3,mtime=0) as gz:
    with tarfile.open(fileobj=gz,mode='w|',format=tarfile.GNU_FORMAT,bufsize=1024*1024) as archive:
        for d in allowed:
            assert Path(d).exists() and not Path(d).is_symlink()
            archive.add(d,recursive=True,filter=filtered)
if client:assert count==41248 and size==2844445928,(count,size)
print(count,size,file=sys.stderr)
'''
MIB=1<<20
def export(kind,out):
    assert kind in ('client','engine') and not (out/f'{kind}.json').exists()
    pipe=subprocess.Popen(['wsl.exe','-d','Ubuntu','-u','root','--cd','/','--exec','/usr/bin/python3','-I','-B','-u','-',kind],
        stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    pipe.stdin.write(EXPORT.encode());pipe.stdin.close()
    whole=sha256();pieces=[]
    while True:
        block=pipe.stdout.read(64*MIB)
        if not block:break
        name=f'z7y-{kind}-{len(pieces)+1:03d}.part'
        p=out/name
        if not p.exists():
            tmp=p.with_suffix('.tmp')
            with tmp.open('wb') as f:f.write(block)
            tmp.replace(p)
        whole.update(block)
        digest=sha256(block).hexdigest()
        with p.open('rb') as f:assert digest==sha256(f.read()).hexdigest()
        pieces.append(dict(name=name,bytes=len(block),sha256=digest))
        print(name,len(block),flush=True)
    error=pipe.stderr.read().decode('utf8','replace')
    if pipe.wait()!=0:raise RuntimeError(error[-500:])
    count,size=map(int,error.strip().split())
    assert pieces and count>1000
    doc=dict(format=1,kind=kind,files=count,uncompressed=size,bytes=sum(x['bytes'] for x in pieces),
             sha256=whole.hexdigest(),parts=pieces)
    with (out/f'{kind}.json').open('x',encoding='utf8') as f:
        json.dump(doc,f,indent=2);f.write('\n')
    print('[verified]',kind,doc['bytes'],count,doc['sha256'])
if __name__=='__main__':
    directory=Path(sys.argv[1]).resolve()
    assert directory.is_dir() and directory.name=='data'
    export(sys.argv[2],directory)
