"""z7y v1: offline WSL provisioning. Executed by the bundled launcher in Ubuntu.
Use the exact existing deployment as-is or atomically publish a fresh one.
Never enumerate profiles. Never replace an existing or partial installation.
"""
import ctypes
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import platform
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile

BASE=Path('/var/tmp/nieo-wine-dlCu5i')
DATA=Path.cwd()/'data'
MANIFESTS={
    'client':'83bbc4409df773f22aa0b85fc7e163a2d8b3ad6692e51abc1d78c1bd8b79fe6f',
    'engine':'5c74e8b7577fc06cdcdb0a49eddfea1b30fb60fc9a1ce32d9e0cb48a82477855'
}
ORIGINAL='game-dsplLm/original/'
KIT='game-dsplLm/kit/'
CORE={
    'Nieo.exe':'e984017ba4bbcf6f4150c19d40563ba7393f2cdf6c70e436cab5230a0035f634',
    'NieoData/nieo.manifest':'21421f9c2b56ba0d15b74df0b76f85ab0b67fa88e07e2bf97e08892c798ed472',
    'NieoData/ip.txt':'986571b2e00f015ad3de66276bba36c47887b802c88363d0e42c9b2b70adbafc'
}
def require(ok,reason='invalid'):
    if not ok:raise ValueError(reason)
def output(s):
    print(s,flush=True)
def host():
    require(os.geteuid()==0 and platform.machine()=='x86_64' and sys.version_info>=(3,10),'host')
    for name in ['ip','unshare','flock','setpriv','bash','sha256sum','realpath','python3']:
        require(shutil.which(name), 'host')
    require(Path('/var/tmp').resolve()==Path('/var/tmp'),'host')
    require(subprocess.run(['unshare','--net','--','/bin/true'],stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0,'host')
def installed(base):
    if not os.path.lexists(base):return False
    info=base.lstat()
    require(stat.S_ISDIR(info.st_mode) and info.st_uid==0 and not info.st_mode&0o022,'conflict')
    for rel,digest in CORE.items():
        p=base/(ORIGINAL+rel)
        require(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(base),'conflict')
        require(hashlib.sha256(p.read_bytes()).hexdigest()==digest,'conflict')
    for rel in [KIT+'luvi-linux-x64',KIT+'luvit-app.zip',KIT+'resource_host.py','root/usr/bin/bwrap',
                'root/usr/lib/wine/wine64','root/usr/bin/Xvfb','root/usr/bin/xdotool','root/usr/bin/python3',
                'private-audio/opt/usr/bin/parec','private-audio/opt/usr/bin/pulseaudio']:
        p=base/rel
        require(p.is_file() and p.resolve().is_relative_to(base),'conflict')
    return True
def catalog(kind):
    p=DATA/(kind+'.json')
    require(p.is_file() and not p.is_symlink(),'missing')
    raw=p.read_bytes()
    require(hashlib.sha256(raw).hexdigest()==MANIFESTS[kind],'damaged')
    doc=json.loads(raw)
    require(doc['kind']==kind and doc['format']==1)
    for i,row in enumerate(doc['parts'],1):
        require(row['name']==f'z7y-{kind}-{i:03d}.part')
        p=DATA/row['name']
        require(p.is_file() and not p.is_symlink() and p.stat().st_size==row['bytes'],'missing')
    return doc

class Parts(io.RawIOBase):
    def __init__(self,doc):
        self.doc=doc
        self.i=self.pos=0
        self.chunk=b''
        self.digest=hashlib.sha256()
    def readable(self):return True
    def readinto(self,dst):
        if not len(dst):return 0
        if self.pos==len(self.chunk):
            if self.i>=len(self.doc['parts']):return 0
            row=self.doc['parts'][self.i]
            self.chunk=b''
            self.chunk=(DATA/row['name']).read_bytes()
            require(len(self.chunk)==row['bytes'] and hashlib.sha256(self.chunk).hexdigest()==row['sha256'],'damaged')
            self.digest.update(self.chunk)
            self.pos=0;self.i+=1
            output('PART '+self.doc['kind']+' '+str(self.i)+' '+str(len(self.doc['parts'])))
        n=min(len(dst),len(self.chunk)-self.pos)
        dst[:n]=memoryview(self.chunk)[self.pos:self.pos+n]
        self.pos+=n
        return n
    def check(self):
        while self.read(1048576):pass
        require(self.digest.hexdigest()==self.doc['sha256'],'damaged')
def unpack(doc,stage):
    # Only immutable, individually digest-checked chunks enter the decompressor.
    # The root contains Linux absolute symlinks for the private filesystem.
    # Do not follow any of them during extraction, including for hard links.
    src=Parts(doc)
    files=size=0
    client=doc['kind']=='client'
    links=[];modes=[]
    with tarfile.open(fileobj=src,mode='r|gz',bufsize=1024*1024) as archive:
        for entry in archive:
            n=entry.name
            name=PurePosixPath(n)
            require(not name.is_absolute() and '..' not in name.parts and str(name)==n)
            if client:
                require(n==ORIGINAL[:-1] or n.startswith(ORIGINAL))
            else:
                require(n=='root' or n.startswith(('root/','private-audio/opt/',KIT)) or n=='private-audio/opt')
            require(entry.isdir() or entry.isfile() or (not client and (entry.issym() or entry.islnk())))
            target=stage/n
            require(not os.path.lexists(target),'duplicate')
            if entry.isdir():
                target.mkdir(parents=True,exist_ok=False)
                modes.append((target,entry.mode&0o777))
            elif entry.isfile():
                target.parent.mkdir(parents=True,exist_ok=True)
                with archive.extractfile(entry) as source,target.open('xb') as dest:
                    shutil.copyfileobj(source,dest,1024*1024)
                require(target.stat().st_size==entry.size,'damaged')
                target.chmod(entry.mode&0o777)
                files+=1;size+=entry.size
            else:
                links.append((target,entry.linkname,entry.issym()))
    src.check()
    require((files,size)==(doc['files'],doc['uncompressed']),'damaged')
    for dst,link,soft in sorted(links,key=lambda t:t[2]):
        require(dst.parent.is_dir() and dst.parent.resolve()==dst.parent)
        if soft:os.symlink(link,dst)
        else:
            p=stage/link
            require(p.resolve().is_relative_to(stage) and p.is_file() and not p.is_symlink())
            os.link(p,dst)
    for d,mode in reversed(modes):d.chmod(mode)
def prepare(stage,docs):
    require(shutil.disk_usage(stage).free>sum(o['uncompressed'] for o in docs)+2*1024**3,'space')
    for doc in docs:unpack(doc,stage)
    require(installed(stage),'damaged')
    (stage/'z7y.version').write_text('1.1.0\n',encoding='ascii')
    stage.chmod(0o711)
def provision(op):
    host()
    if op=='installed':
        output('READY' if installed(BASE) else 'NEW_INSTALL');return
    if op=='status':
        if installed(BASE):output('READY');return
        for k in MANIFESTS:catalog(k)
        output('AVAILABLE');return
    if op=='install' and installed(BASE):output('READY');return
    docs=[catalog(k) for k in ('engine','client')]
    if op=='verify':
        for doc in docs:Parts(doc).check()
        output('VERIFIED' if installed(BASE) else 'VERIFIED_NEW')
        return
    require(op=='install')
    # With a stale local profile marker the caller refuses a fresh deployment.
    # The full download remains usable after an interrupted extraction.
    with tempfile.TemporaryDirectory(dir='/var/tmp',prefix='z7y-prep-') as tmp:
        stage=Path(tmp)/'runtime'
        stage.mkdir(mode=0o700)
        prepare(stage,docs)
        libc=ctypes.CDLL(None,use_errno=True)
        rename=libc.renameat2
        rename.argtypes=[ctypes.c_int,ctypes.c_char_p,ctypes.c_int,ctypes.c_char_p,ctypes.c_uint]
        if rename(-100,os.fsencode(stage),-100,os.fsencode(BASE),1)!=0:
            raise ValueError('conflict')
    output('READY')
if __name__=='__main__':
    try:provision(sys.argv[1])
    except ValueError as e:
        msg=str(e)
        output('FAIL '+(msg if msg in ('host','missing','space','conflict','damaged') else 'damaged'))
        sys.exit(1)
    except Exception:
        output('FAIL install')
        sys.exit(1)
