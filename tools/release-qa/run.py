"""z7y release acceptance. Run on Windows against the verified program ZIP.

The archive and the live installation are read-only inputs. Every suite writes
to a new short-lived copy. No user account or multiplayer partner is needed.
"""
from pathlib import Path
import argparse
import concurrent.futures
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

HERE = Path(__file__).resolve().parent
ARCHIVE = 'z7y-Windows-x64.zip'


def extract(archive, scratch):
    expected = dict(row.split('  ')[::-1] for row in archive.with_name('SHA256SUMS.txt').read_text('ascii').splitlines())
    with archive.open('rb') as f:
        checksum = hashlib.file_digest(f, 'sha256').hexdigest()
    assert checksum == expected[ARCHIVE], 'Program ZIP differs from the release checksum.'
    with zipfile.ZipFile(archive) as z:
        entries = z.namelist()
        index = json.loads(z.read('z7y/checksums.json'))
        assert len(entries) == len(set(n.casefold() for n in entries)) == len(index) + 1
        assert set(entries) == {'z7y/' + n for n in index} | {'z7y/checksums.json'}
        for name, digest in index.items():
            assert ':' not in name and '\\' not in name and not set(name.split('/')) & {'', '.', '..'}
            data = z.read('z7y/' + name)
            assert hashlib.sha256(data).hexdigest() == digest, name
            if name.startswith(('runtime/', 'data/')):
                continue
            path = scratch / 'z7y' / name
            assert path.resolve().is_relative_to(scratch)
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(data)
    print('[ok] all', len(index), 'application hashes; test fixtures isolated', flush=True)
    return checksum


def extra_fixture(qa):
    # Only copy and extend the QA harness. App, worker, browser UI, Lua and
    # production server implementations remain exactly as in the release.
    def variant(old, new, edits):
        src = (qa / old).read_text(encoding='utf8')
        for a, b in edits:
            assert src.count(a) == 1, (old, a)
            src = src.replace(a, b)
        (qa / new).write_text(src, encoding='utf8')

    shutil.copyfile(HERE / 'impaired.py', qa / 'impaired.py')
    variant('room-qa.py', 'slow-qa.py', [
        ("runpy.run_path(str(root/'friends/room-server.py'))['Server'](0,key)",
         "runpy.run_path(str(root/'verification/impaired.py'))['start_fixture'](root,key)")
    ])
    variant('check-room-ui.cjs', 'slow-ui.cjs', [
        ("'room-qa.py'", "'slow-qa.py'"),
        ("'room-'+mode+'.json'", "'room-slow-ui.json'"),
        ("'room-turn.png'", "'room-slow-turn.png'"),
        ("cmd({op:'dump'});const first=await next();",
         """await pause(1250);
        assert.equal(await b.locator('#messages p.other').filter({hasText:'你好，一起出发！'}).count(),1);
        assert.equal(await a.locator('#messages p.other').filter({hasText:'收到，先切磋一下'}).count(),1);
        cmd({op:'dump'});const first=await next();""")
    ])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--output', type=Path, required=True, help='New JSON outside the installed z7y directory')
    parser.add_argument('--ui', action='store_true', help='Local browser tests including loss and delayed responses')
    parser.add_argument('--assets', action='store_true', help='Read all original game resources; slower')
    parser.add_argument('--manual-native', action='store_true', help='Two disposable original clients via manual WebRTC invitation (uses STUN)')
    opt = parser.parse_args()
    assert sys.platform == 'win32' and sys.version_info >= (3, 11) and __debug__
    src = opt.archive.resolve(strict=True)
    output = opt.output.resolve()
    assert src.name == ARCHIVE and output.suffix == '.json' and not output.exists()
    assert not any((p/'checksums.json').exists() for p in output.parents), 'Do not write into a game directory'
    output.parent.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    results = {}
    with tempfile.TemporaryDirectory(prefix='z7y-check-', dir=output.parent) as tmp:
        scratch = Path(tmp).resolve()
        digest = extract(src, scratch)
        app = scratch/'z7y'/'app'
        qa = app/'verification'
        audit = qa/'audit'
        py = [sys.executable, '-I', '-B', '-X', 'utf8', '-u']
        wsl = ['wsl.exe', '-d', 'Ubuntu', '-u', 'root', '--exec']
        if opt.ui:
            extra_fixture(qa)
        if opt.ui or opt.manual_native:
            # The upstream checks use the local Codex Playwright install. Also
            # allow a separately installed playwright-core for other machines.
            for file in [*qa.glob('*.cjs'), app/'packaging/check-guide.cjs']:
                content = file.read_text(encoding='utf8')
                original = "require(path.join(process.env.USERPROFILE,'.codex/node_modules/playwright-core'))"
                if original in content:
                    content = content.replace(original, "require(process.env.Z7Y_PLAYWRIGHT || path.join(process.env.USERPROFILE,'.codex/node_modules/playwright-core'))")
                    file.write_text(content, encoding='utf8')
        def execute(tag, argv, timeout=350, expects=None):
            begin = time.monotonic()
            try:
                proc = subprocess.run(argv, cwd=app, stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout,
                                      env={**os.environ, 'PYTHONUTF8':'1', 'PYTHONDONTWRITEBYTECODE':'1',
                                           'PATH':str(Path(sys.executable).parent) + os.pathsep + os.environ['PATH']})
                log = (proc.stdout + proc.stderr).decode('utf8', errors='replace')
                ok = proc.returncode == 0 and (not expects or expects in log)
                if not ok:
                    for line in log.splitlines()[-10:]:
                        if re.match(r'^(?:AssertionError|TypeError|Error:|RuntimeError|ValueError|TimeoutError|\[FAIL\]|[a-zA-Z]+\.wait)', line):
                            print(tag, re.sub(r'http\S+|[\w-]{24,}', '[redacted]', line)[:185], flush=True)
            except (OSError, subprocess.TimeoutExpired) as exc:
                ok = False
                print(tag, type(exc).__name__, flush=True)
            elapsed = round(time.monotonic() - begin, 2)
            results[tag] = {'passed':ok, 'seconds':elapsed}
            print('[ok]' if ok else '[FAIL]', tag, elapsed, 's', flush=True)
        def models():
            for name in ('viewer-input','gm-model','service'):
                execute(name, py+[f'verification/check-{name}.py'], expects='[ok]')
            execute('archive', wsl+['/bin/bash','verification/check-archive.sh'], expects='COMPLETE 24 groups, 193 handler invocations')
            for name in ('content','room','world','battle-matrix'):
                execute(name, py+[f'verification/check-{name}.py'], timeout=1250, expects='[ok]')
        def browsers():
            node = ['node']
            execute('guide', node+['packaging/check-guide.cjs','..'], expects='all 389 entries')
            for mode in ['--no-shots','--catalog']:
                execute('gm'+mode, node+['verification/check-gm-ui.cjs',mode])
            execute('room-browser', node+['verification/check-room-ui.cjs','--server'], expects='dual-player battle and leave')
            execute('impaired', node+['verification/slow-ui.cjs','--server'], expects='dual-player battle and leave')
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            jobs = [pool.submit(models)]
            if opt.ui:
                jobs.append(pool.submit(browsers))
            for job in jobs:
                job.result()
        if opt.assets:
            execute('assets', wsl+['/usr/bin/python3','-I','-B','-u','verification/sweep-archive.py'], timeout=2100, expects='file issues 0 http issues 0')
        if opt.manual_native:
            execute('manual-native', ['node','verification/check-room-ui.cjs','--native'], timeout=900, expects='full original-client path')
        evidence = {}
        def include(tag, file):
            if results.get(tag, {}).get('passed'):
                evidence[tag] = json.loads((audit/file).read_text(encoding='utf8'))
        include('world','world-summary.json')
        include('content','story-summary.json')
        include('battle-matrix','battle-matrix.json')
        include('room','z7y-duel.json')
        include('gm--catalog','catalog-ui.json')
        include('assets','z7y-asset-check.json')
        include('room-browser','room-server.json')
        include('manual-native','native-manual.json')
        if opt.ui:
            include('impaired','room-impaired.json')
            want = [['poll','say'], ['send','move'], ['send','say']]
            if 'impaired' in evidence:
                network = evidence['impaired']
                network['battle'] = json.loads((audit/'room-slow-ui.json').read_text('utf8'))
                if network['lostBodies'] != want or network['replayed'] != want:
                    results['impaired']['passed'] = False
        report = dict(programSHA256=digest, externalWAN=False, checks=dict(sorted(results.items())), evidence=evidence,
                      seconds=round(time.monotonic()-started,2))
        with output.open('x',encoding='utf8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
            f.write('\n')
    failed = [tag for tag, r in results.items() if not r['passed']]
    print('passed', len(results)-len(failed), '/',len(results), 'failed:',failed, flush=True)
    raise SystemExit(int(bool(failed)))


if __name__ == '__main__':
    main()
