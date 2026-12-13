"""Verify the whole local GM intersection. Does not touch any game save or run Flash."""
from pathlib import Path
import json
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "verification" / "audit" / "battle-matrix.json"


def run():
    if len(sys.argv) != 1:
        raise SystemExit("Usage: python -I -B -X utf8 verification/check-battle-matrix.py")
    manifest = json.loads((ROOT / "gm" / "assets.json").read_text(encoding="utf8"))
    p = subprocess.run(["wsl.exe", "-d", "Ubuntu", "-u", "root", "--exec", "/bin/bash",
                        "verification/check-archive.sh", "--matrix"],
                       cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       timeout=1200, stdin=subprocess.DEVNULL)
    if p.returncode:
        raise SystemExit((p.stdout + p.stderr).decode("utf8", "replace")[-1300:])
    result = json.loads(p.stdout.splitlines()[-1].decode("utf8"))
    expected = {key: len(set(manifest["skills"])) for key in ("skill", "duelSync")}
    expected.update({"species"+str(n): len(set(manifest["pets"])) for n in (1, 50, 100)})
    actual = result["stats"]
    error = set(actual) != set(expected)
    for key, count in expected.items():
        row = actual.get(key, {})
        ok = count > 0 and row.get("pass") == count and row.get("fail") == 0
        print("[ok]" if ok else "[FAIL]", key, row.get("pass", 0), "/", count)
        error |= not ok
    for key in ("errors", "failures", "missingMoves", "noNativeEnemyMoves"):
        if key not in result or result[key]:
            print("[FAIL]", key, str(result.get(key))[:500])
            error = True
    result["archive"] = manifest["build"]
    result["client"] = False
    target = OUT.with_name("battle-matrix-failed.json") if error else OUT
    tmp = target.with_suffix(".tmp")
    tmp.write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
    tmp.replace(target)
    if error:
        raise SystemExit("Incomplete matrix. See verification/audit/battle-matrix-failed.json")
    print("[ok] Handler/engine checks only. No assertion of complete skill effects, animations or events.")


if __name__ == "__main__":
    run()
