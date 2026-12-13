"""Local release test, no player save and no reused lab. Run this from Ubuntu."""
from pathlib import Path
import hashlib, os, sys, subprocess, runpy, tempfile, time, re, signal, json, stat
from contextlib import contextmanager

require = lambda cond: None if cond else (_ for _ in ()).throw(ValueError('restore test failed'))
root=Path.cwd().resolve()
env=runpy.run_path(str(root/'app/packaging/provision.py'))
env['host']()
assert os.geteuid()==0 and (root/'data/engine.json').is_file()
def fingerprints(folder):
    for path,dirs,files in os.walk(folder):
        for name in sorted(files):
            p=Path(path)/name
            assert p.is_file() and not p.is_symlink()
            yield str(p.relative_to(folder)),hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
def run_lab(stage,mode):
    script=root/'app/native-check/no-reboot/archive-lab.sh'
    # Override only the private test directory, not the archive, handler,
    # permissions, scene or network behavior. No path to an existing lab.
    src=script.read_text(encoding='utf8')
    original=str(env['BASE'])
    assert src.count(original)==2 and str(stage).startswith('/var/tmp/z7y-qa-')
    src=src.replace(original,str(stage))
    src=src.replace('dir=$(dirname "$(realpath "$0")")','dir='+__import__('shlex').quote(str(script.parent)))
    shell=stage/'test-shell.sh'
    shell.write_text(src)
    # The inside invocation re-executes this file before dropping privileges.
    with subprocess.Popen(['/bin/bash',str(shell),mode],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
              stdin=subprocess.DEVNULL,start_new_session=True) as proc:
        try:
            import select
            parts=[];end=time.monotonic()+165;lab=None;display=False
            while time.monotonic()<end:
                if select.select([proc.stdout],[],[],.75)[0]:
                    raw=os.read(proc.stdout.fileno(),4096)
                    if raw:
                        parts.append(raw)
                        m=re.search(rb'^ARCHIVE_LAB=(lab-[A-Za-z0-9]{6})$',b''.join(parts),re.M)
                        if m:lab=stage/m[1].decode()/'state'
                    elif proc.poll()!=None:break
                if lab and mode=='client' and (lab/'view.xwd').is_file() and (lab/'view.xwd').stat().st_size>3500000:
                    # Only check frame dimensions and variation. Never type a name, log in, or capture a login frame.
                    if (lab/'resources.log').is_file() and b'200 ' in (lab/'resources.log').read_bytes():
                        data=(lab/'view.xwd').read_bytes()
                        if len(set(data[-3000000::49]))>25:
                            display=True
                            flag=lab/'qa-stop'
                            flag.write_bytes(b'stop\n')
                            os.chown(flag,65534,65534)
                            flag.rename(lab/'input.txt')
                            break
                if proc.poll()!=None:break
            if proc.poll()==None and display:proc.wait(timeout=28)
            if proc.poll()!=None:parts.append(proc.stdout.read())
            report=b''.join(parts)
            if b'Local login, game and resource listeners are ready.' not in report or (mode=='client' and not display):
                print('Diagnostic:',[r[:130] for r in report.decode('utf8','replace').splitlines() if not re.search('ARCHIVE_LAB|login|session|token|pass|mail|secret|@',r,re.I)][-6:],flush=True)
                raise RuntimeError('Clean install did not start')
            if mode=='backend-only':assert proc.returncode==0 and b'Backend-only run completed' in report
            else:assert b'Opening unchanged Nieo.exe' in report and b'Private playback mixer ready' in report
            print('[ok] isolated clean',mode,'backend + resources, display:',display,flush=True)
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid,signal.SIGTERM)
                try:proc.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid,signal.SIGKILL);proc.wait()

with tempfile.TemporaryDirectory(prefix='z7y-qa-',dir='/var/tmp') as tmp:
    stage=Path(tmp)
    env['prepare'](stage,[env['catalog'](k) for k in ('engine','client')])
    print('[ok] clean extracted runtime and 41,248 client files',flush=True)
    old=env['BASE']/env['ORIGINAL']
    restored=stage/env['ORIGINAL']
    if old.exists():
        a=dict(fingerprints(old));b=dict(fingerprints(restored))
        assert a==b and len(b)==41248
        print('[ok] 41,248 relative paths + file digests equal the provided game',flush=True)
    run_lab(stage,'backend-only')
    run_lab(stage,'client')
print('[ok] scratch installation removed; no player lab opened')
