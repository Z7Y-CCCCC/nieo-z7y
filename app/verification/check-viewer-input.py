"""Exercise pointer translation and the input allowlist without opening a player."""
from pathlib import Path
import runpy

here=Path(__file__).resolve().parents[1]/"native-check"/"no-reboot"
viewer=runpy.run_path(str(here/"lab-viewer.py"))
bridge=runpy.run_path(str(here/"lab-viewer-bridge.py"))
viewport=viewer["viewport"]
valid=bridge["valid"]
events=[]
def send(event):
    assert valid(event.encode("ascii")),event
    events.append(event)
m=viewer["GamePointer"](send)
assert viewport(1280,800)==(0,0,1280,800)
assert viewport(1600,800)==(160,0,1280,800)
assert viewport(640,600)==(0,100,640,400)
rect=viewport(640,600)
m.input("down",10,50,rect)
m.input("up",20,230,rect)
m.input("move",27,99,rect)
m.flush()
assert events==[]   # outside press does not become a click on entry
m.input("move",20,200,rect)
m.input("move",25,202,rect)
m.flush()
assert events==["move 50 204"]
events.clear()
m.input("move",80,104,rect)
m.input("down",100,345,rect)
m.input("move",120,349,rect)
m.input("move",135,367,rect)
m.flush()
m.input("move",146,370,rect)
m.input("up",187,354,rect)
m.flush()
assert events==["down 200 490","move 270 534","up 374 508"],events
events.clear()
m.input("down",319,293,rect)
m.input("up",319,293,rect)
m.input("up",319,293,rect)
assert events==["down 638 386","up 638 386"]
events.clear()
m.input("down",3,111,rect)
m.input("move",700,-1,rect)
m.flush()
m.input("up",-10,509,rect)
m.release()
assert events==["down 6 22","move 1279 0","up 0 799"]
events.clear()
m.input("down",45,300,rect)
m.input("move",53,301,rect)
m.release()   # focus loss with an unsent motion
m.flush()
m.release()   # close following unmap
assert events==["down 90 400","up 106 402"]
for w,h in [(480,300),(1366,768),(1024,820),(1920,1080),(1777,997),(1,1)]:
    rect=viewport(w,h)
    for x,y in ((0,0),(w//2,h//2),(w-1,h-1)):
        m.input("down",x,y,rect)
        m.input("move",x+20,y-30,rect);m.flush()
        m.input("up",x-40,y+10,rect)
    assert m.held is None
for action in (b"click",b"move",b"down",b"up"):
    assert valid(action+b" 0 0") and valid(action+b" 1279 799")
    assert not any(valid(action+suffix) for suffix in (
        b" 1280 0",b" 0 800",b" 2",b" -1 20",b" 0 40 1",b" 0 0\n",b" 1.5 1"))
assert not valid(b"drag 10 10 20 20")
print("[ok] viewport, letterboxing, quick click, drag, edge clamp, focus loss, no duplicate release, bounded bridge")
