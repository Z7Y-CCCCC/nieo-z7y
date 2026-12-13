"""Start the UI test on the dedicated Orbit fixture, never the player profile."""
from pathlib import Path
import json
import runpy
import sys

root = Path(__file__).resolve().parents[1]
server = runpy.run_path(str(root / "gm" / "server.py"))
catalog = server["model"]["Catalog"]()
saves = server["saves"]
gallery_readonly = sys.argv[1:] == ["--gallery-readonly"]
TEST = __import__('os').environ.get('Z7Y_DISPOSABLE_LAB','') if sys.argv[1:] else "lab-000000"
if sys.argv[1:] and not __import__('re').fullmatch(r'lab-[a-zA-Z0-9]{6}', TEST):
    raise RuntimeError("Use a disposable QA profile or run the default in-memory test.")
marker = saves["HOME"] / "player.lab"
if sys.argv[1:] and (not marker.is_file() or marker.read_text(encoding="ascii").strip()==TEST):
    raise RuntimeError("The QA save must be separate from the player.")
bench = server["Workbench"](TEST, catalog)
if sys.argv[1:] not in ([], ["--readonly"], ["--gallery-readonly"], ["--commit"]):
    raise ValueError("Unknown QA mode.")
if sys.argv[1:]:
    bench.refresh()
else:
    # The default test is deterministic and never reads any actual game save.
    actor = dict(nick="Orbit", coins=102020, expPool=0, energy=100, color=0xE86C4B,
                 pets=[], storagePets=[], items={"300001":{"count":4},"500502":{"count":1},
                     "500503":{"count":1},"100027":{"count":1}},
                 clothes=[100027],fitments=[dict(id=500001,x=0,y=0,dir=0,status=0),
                     dict(id=500503,x=500,y=350,dir=0,status=0)], lastMapId=10,
                 mapID=10, nono={"nick":"NoNo","power":10000,"mate":10000,"color":0x2277DD,"iq":7},
                 taskList={str(i):3 for i in range(85,89)})
    for sid,level in ((7,5),(13,1)):
        catalog.give(actor,dict(id=sid,level=level,dv=25,target="party"))
    actor.update(currentPetId=7,catchId=actor["pets"][0]["catchTime"])
    raw = server["encode"]({"users":{"fixture":{}}, "gameData":{"100000001":actor}})
    example = Path("20261212-142544-982426.nieosave")
    saves.update(backups=lambda lab: [example], decode=lambda lab,p:raw,
                 transfer=lambda lab,*,inspect: (raw,False))
    bench.load(raw, False, None)
if bench.user.get("nick") != "Orbit" or len(bench.doc["gameData"])!=1:
    raise RuntimeError("Not the dedicated QA fixture.")
if gallery_readonly and (bench.selected!="100000001" or bench.user.get("archiveGallery")!=1):
    raise RuntimeError("A live disposable Orbit display is required.")
if bench.busy and sys.argv[1:] != ["--readonly"] and not gallery_readonly:
    raise RuntimeError("Close only the QA game before running this test.")
if "--readonly" in sys.argv[1:] or gallery_readonly:
    if not bench.busy:
        raise RuntimeError("Expected running QA fixture.")
if "--commit" not in sys.argv[1:]:
    def refuse(_):
        raise RuntimeError("QA preview never writes.")
    bench.disk_write = refuse
else:
    if [p["id"] for p in bench.user["pets"]] != [7,13] or bench.user.get("coins")!=102020:
        raise RuntimeError("One-time preset already applied, or QA progress has moved on. Use the dry regression.")
    path=saves["backup_bytes"](TEST, bench.raw, exact=True)
    assert saves["decode"](TEST, path)==bench.raw
with server["LocalServer"](bench) as srv:
    print(srv.url(), flush=True)
    srv.run()
