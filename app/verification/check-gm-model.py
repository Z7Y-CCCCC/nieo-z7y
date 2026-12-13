"""No-network GM model and save-transaction checks. Synthetic documents only."""
from pathlib import Path
from copy import deepcopy
import hashlib
import json
import runpy

base = Path(__file__).resolve().parents[1]
s = runpy.run_path(str(base/"gm"/"server.py"))
m = s["model"]
catalog = m["Catalog"]()
u = dict(nick="Test",coins=1200,energy=100,expPool=0,archiveStarted=True,mapID=10,lastMapId=10,
         currentPetId=7,catchId=111,nono={"nick":"NoNo","color":0x888888},
         pets=[dict(id=7,level=5,dv=25,exp=6,catchTime=111,hp=2,maxHp=26,
                    skills=[{"id":10006,"pp":3}])],items={},storagePets=[],taskList={"85":3})
initial = deepcopy(u)


def expect_error(call):
    try:
        call()
    except (ValueError,RuntimeError):
        return
    raise AssertionError("expected rejection")


def change(user, op, **kw):
    return catalog.apply(user,dict(op=op,**kw))[0]


for pet_id in catalog.pets:
    new = change(u,"give",id=pet_id,level=100,dv=31,nature=18,auto=True)
    pet = new["pets"][-1]
    assert pet["maxHp"]==pet["hp"]>0 and pet["id"]==pet_id
    assert 1<=len(pet["skills"])<=4 and all(sp["id"] in catalog.moves for sp in pet["skills"])
    assert pet["catchTime"]!=111
assert u==initial
print("[ok] 100-level generation for all",len(catalog.pets),"indexed species (data only)")
for i,item in catalog.items.items():
    assert item["max"]>=1
    v=change(u,"item",id=i,count=1,add=True)
    assert v["items"][str(i)]["count"]==1
for i,move in catalog.moves.items():
    assert catalog.skills([i])[0]["pp"]==move["pp"]>=0
print("[ok] item and skill catalog roundtrip",len(catalog.items),len(catalog.moves),"(not animation or effect tests)")
for bad in [dict(op="give",id=0),dict(op="train",stamp=111,level=101),
            dict(op="train",stamp=111,dv=32),dict(op="train",stamp=111,ev=[255]*6),
            dict(op="train",stamp=111,skills=[10006,10006]),dict(op="train",stamp=111,skills=[]),
            dict(op="item",id=100027,count=2),dict(op="item",id=300001,count=-1),
            dict(op="map",id=0),dict(op="rules",coins=0),dict(op="task",id=87,status=0),
            dict(op="profile",coins=True),dict(op="profile",nick="过长的角色名字"),
            dict(op="profile",nick="A\nB"),dict(op="store",stamp=111),dict(op="release",stamp=111)]:
    expect_error(lambda:catalog.apply(u,bad))
assert u==initial
print("[ok] 16 rejected edits; original unmodified")
assert m["public_role"](u)["fortLevel"]==1 and 336 in m["MAPS"]
for bad in (0,101,False,2.2,"10",None):
    expect_error(lambda:change(u,"fortLevel",fortLevel=bad))
room=change(u,"fortLevel",fortLevel=100)
room=change(room,"rules",xp=9,coins=8,opponent=13,level=17)
room=change(room,"map",id=336)
assert m["public_role"](room)["fortLevel"]==100 and room["archiveRules"]["level"]==17
assert (room["x"],room["y"])==(480,340)
reset=change(room,"fortLevel",fortLevel=1)
assert reset["archiveRules"]==room["archiveRules"] and "archiveFortLevel" not in reset
visit=change(u,"fortLevel",fortLevel=28,visit=True)
assert visit["lastMapId"]==336 and visit["archiveFortLevel"]==28 and not visit["inFight"]
expect_error(lambda:change(u,"fortLevel",fortLevel=55,visit=1))
assert u==initial
print("[ok] projection level isolated from grassland, default reset, original room spawn")
assert list(catalog.public()["diveSuit"])==[100024,100025,100026]
swim=change(u,"item",id=100027,count=1)
swim=change(swim,"wear",id=100027)
swim=change(swim,"item",id=100026,count=1)
swim["items"]["100026"]["expireTime"]=333333
stock=change(swim,"dive_suit")
assert stock["clothes"]==[100027] and len(stock["items"])==4
assert stock["items"]["100026"]["expireTime"]==333333
assert swim["taskList"]==stock["taskList"] and stock["coins"]==u["coins"]
assert set(change(swim,"dive_suit",equip=True)["clothes"])==set(m["DIVE_SUIT"])
outfit=change(stock,"dive_suit",equip=True)
assert set(outfit["clothes"])==set(m["DIVE_SUIT"]) and outfit["items"]==stock["items"]
expect_error(lambda:change(stock,"map",id=22))
assert change(outfit,"map",id=22)["lastMapId"]==22
expect_error(lambda:change(outfit,"dive_suit",equip=True))
expect_error(lambda:change(stock,"dive_suit"))
expect_error(lambda:change(swim,"dive_suit",equip="yes"))
badFit=dict(swim,clothes=[{"id":123456789}])
expect_error(lambda:change(badFit,"dive_suit",equip=True))
assert len(badFit["items"])==2 and len(swim["items"])==2
print("[ok] original diving suit: fill missing only, optional wear, displaced outfit retained, no duplicate, atomic failure")
assert list(catalog.public()["waterSuit"])==[100052,100053,100054]
water=change(outfit,"water_suit",equip=True)
assert set(water["clothes"])=={100025,100052,100053,100054}
assert len(water["items"])==7 and water["coins"]==stock["coins"] and water["taskList"]==stock["taskList"]
assert change(water,"map",id=17)["lastMapId"]==17
expect_error(lambda:change(water,"map",id=22))
expect_error(lambda:change(water,"water_suit",equip=True))
expect_error(lambda:change(water,"water_suit",equip=1))
assert catalog.public()["fieldBosses"]=={17:42,22:34}
assert m["public_role"](u)["fieldLevel"]==1
for bad in (0,101,False,2.2,"10",None):
    expect_error(lambda:change(u,"fieldLevel",fieldLevel=bad))
for bad in (True,10,336,22,"17",None):
    expect_error(lambda:change(u,"fieldLevel",fieldLevel=18,visitMap=bad))
sea=change(outfit,"fieldLevel",fieldLevel=18,visitMap=22)
assert sea["lastMapId"]==22 and m["public_role"](sea)["fieldLevel"]==18
expect_error(lambda:change(sea,"takeoff",id=100024))
expect_error(lambda:change(sea,"water_suit",equip=True))
assert change(sea,"water_suit")["clothes"]==sea["clothes"]
assert "archiveFieldLevel" not in change(sea,"fieldLevel",fieldLevel=1)
volcano=change(sea,"fieldLevel",fieldLevel=50,visitMap=17)
assert set(change(volcano,"water_suit",equip=True)["clothes"])==set(water["clothes"])
print("[ok] water gear, mixed slots, field levels, protected arrival and reset")
v=change(u,"heal")
assert v["pets"][0]["hp"]==26 and v["pets"][0]["skills"][0]["pp"]==35
v=change(v,"max")
assert v["pets"][0]["level"]==100 and v["pets"][0]["dv"]==31
v=change(v,"evolve",stamp=111)
assert v["pets"][0]["id"]==8 and v["currentPetId"]==8
v=change(v,"train",stamp=111,level=50,dv=30,nature=5,ev=[0,255,0,0,0,255],skills=[10001,10006])
assert v["pets"][0]["level"]==50 and v["pets"][0]["ev_sp"]==255
for _ in range(7):
    v=change(v,"give",id=70,level=100,target="auto")
assert len(v["pets"])==6 and len(v["storagePets"])==2
assert len({p["catchTime"] for p in v["pets"]+v["storagePets"]})==8
stamp=v["pets"][-1]["catchTime"]
v=change(v,"lead",stamp=stamp)
assert v["catchId"]==stamp and v["pets"][0]["id"]==70
v=change(v,"store",stamp=stamp)
assert v["catchId"]==111
v=change(v,"withdraw",stamp=stamp)
v=change(v,"release",stamp=v["storagePets"][0]["catchTime"])
assert len(v["storagePets"])==1 and v["petAllNum"]==7
v=change(v,"kit")
assert v["items"]["300001"]["count"]==99
v=change(v,"nono",nick="O",power=99999,iq=55,mate=95000,color=65535)
assert v["nono"]["power"]==99999
v=change(v,"map",id=1)
assert v["mapID"]==v["mapId"]==v["lastMapId"]==1
expect_error(lambda:change(v,"map",id=1))  # Already at the exact spawn, no battle.
for mid,(_,x,y) in m["MAPS"].items():
    stuck=dict(v,inFight=True,battle={"turn":2},mapType=1)
    if mid==22:stuck=change(stuck,"dive_suit",equip=True)
    dest=change(stuck,"map",id=mid)
    assert dest["mapID"]==dest["mapId"]==dest["lastMapId"]==mid
    assert (dest["x"],dest["y"],dest["posX"],dest["posY"])==(x,y,x,y)
    assert dest["mapType"]==0 and not dest["inFight"] and "battle" not in dest
    assert stuck["inFight"] and stuck["battle"]=={"turn":2}
    expect_error(lambda:change(dest,"map",id=mid))
v=change(v,"task",id=94,status=1)
assert v["taskList"]["94"]==1
v=change(v,"task",id=94,status=0)
assert "94" not in v["taskList"]
print("[ok] party overflow, duplicate species, IV/EV/skills, lead, transfer, evolution, release, kit, NoNo, maps, tasks")
atlas=json.loads((base/"gm"/"content.json").read_text(encoding="utf8"))
assert atlas["build"]==catalog.build
assert sum(atlas["groups"].values())==sum(atlas["states"].values())==len(atlas["entries"])
assert len({r["key"] for r in atlas["entries"]})==len(atlas["entries"])
assert all(r.get("pet") in catalog.pets for r in atlas["entries"] if r.get("pet"))
assert all(r["relatedItem"] in catalog.items and not r.get("item") for r in atlas["entries"] if r.get("relatedItem"))
assert catalog.items[300409]["name"]=="魔幻扫帚"
assert catalog.items[100516].get("vipOnly") and not catalog.items[100024].get("vipOnly")
assert all(r.get("map") in m["MAPS"] for r in atlas["entries"] if r.get("map"))
assert all(r["task"]<=1000 and not 85<=r["task"]<=88 for r in atlas["entries"] if r.get("task"))
assert sum(1 for r in atlas["entries"] if r["group"]=="SPT 头像" and r.get("pet"))==64
assert sum(1 for r in atlas["entries"] if r.get("configured"))==5
labEntries={r["key"]:r for r in atlas["entries"]}
assert labEntries["mini-BatteryTestTask"]["state"]=="原版实测"
assert labEntries["mini-BatteryTestTask"]["map"]==8 and labEntries["spt-34"]["map"]==22
assert labEntries["spt-47"]["map"]==12 and labEntries["spt-42"]["map"]==17
honor=[r for r in atlas["entries"] if r["group"]=="荣誉手册"]
assert len(honor)==47 and sum(bool(r.get("pet")) for r in honor)==6
assert sum(bool(r.get("item")) for r in honor)==38
assert all(catalog.items[r["item"]]["name"]==r["name"] for r in honor if r.get("item"))
for key,spec in m["HONOR_GROUPS"].items():
    ids=spec.get("items") or spec["pets"]
    field="pet" if "pets" in spec else "item"
    assert all(any(r.get(field)==i for r in honor) for i in ids)
    a=change(u,"give",id=ids[0],level=9) if field=="pet" else change(u,"item",id=ids[0],count=1)
    b=change(a,"honor_group",id=key,level=23)
    assert a["pets"]==b["pets"] and b["coins"]==a["coins"] and a["catchId"]==b["catchId"]
    if field=="pet":
        assert b["petAllNum"]==7 and [p["id"] for p in b["storagePets"]]==ids[1:]
        assert all(p["level"]==23 for p in b["storagePets"])
    else:
        assert all(b["items"][str(i)]["count"]==1 for i in ids)
    expect_error(lambda:change(b,"honor_group",id=key,level=23))
expect_error(lambda:change(u,"honor_group",id=6))
expect_error(lambda:change(u,"honor_group",id=5,level=0))
crowded=dict(u,storagePets=[dict(id=7,level=1,catchTime=1000+j) for j in range(496)])
expect_error(lambda:change(crowded,"honor_group",id=5,level=8))
assert len(crowded["storagePets"])==496 and u==initial
print("[ok] five original honor groups: fill missing only, preserve party and coins, capacity, repeat guards")
assert all(not r.get("search") or any(r["search"] in it["name"] for it in catalog.items.values()) for r in atlas["entries"])
print("[ok] content links, task boundaries, SPT matches,",len(atlas["entries"]),"catalogue records")
grass=[dict(id=7,level=6),dict(id=13,level=4),dict(id=10,level=3)]
v=change(u,"grass",slots=grass)
assert m["public_role"](v)["grass"]==grass and "archiveGrass" not in u
assert "archiveGrass" not in change(v,"grass",slots=m["GRASS"])
bad_id=next(i for i,p in catalog.pets.items() if not p["walk"])
for bad in [[],grass*2,[None,{},[]],grass[1:]+[dict(id=7,level=0)],grass[1:]+[dict(id=7,level=True)],
            grass[1:]+[dict(id=bad_id,level=1)]]:
    expect_error(lambda:change(u,"grass",slots=bad))
v=change(u,"give",id=13)
v.update(catchId=v["pets"][1]["catchTime"],currentPetId=13)
assert m["public_role"](v)["pets"][0]["id"]==13
v=change(v,"give",id=70)
assert v["pets"][0]["id"]==13 and v["catchId"]==v["pets"][0]["catchTime"]
v["petBook"]={"13":{"caught":1,"ignored":"DO_NOT_DISPLAY"}}
assert "DO_NOT_DISPLAY" not in str(m["public_role"](v))
print("[ok] wild slots and rejection cases, game-selected lead retained, filtered collection history")
decor=[i for i,v in catalog.items.items() if v.get("furniture")]
clothing=[i for i,v in catalog.items.items() if v.get("slot")]
assert 500503 in decor and 500001 not in decor and 900501 not in decor
assert 100024 in clothing and 100027 in clothing
for i in decor:
    bag={"500001":{"count":1},str(i):{"count":1,"expireTime":123}}
    a=change(dict(u,items=bag),"place",id=i,x=510,y=330)
    assert a["items"][str(i)]["count"]==0 and a["items"]["500001"]["count"]==0
    assert a["fitments"][1]["id"]==i and bag[str(i)]["count"]==1
    b=change(a,"reposition",id=i,index=1,x=345,y=302)
    assert b["fitments"][1]["x"]==345 and a["fitments"][1]["x"]==510
    back=change(b,"collect",id=i,index=1)
    assert len(back["fitments"])==1 and back["items"][str(i)]==bag[str(i)]
for i in clothing:
    a=change(dict(u,items={str(i):{"count":1}}),"wear",id=i)
    assert m["public_role"](a)["outfit"]==[i]
    assert change(a,"takeoff",id=i)["clothes"]==[]
    expect_error(lambda:change(a,"item",id=i,count=0))
v=change(dict(u,items={"100024":{"count":1},"100027":{"count":1}},
              clothes=[{"id":100027,"level":1}]),"wear",id=100024)
assert v["clothes"]==[100024] and v["items"]["100027"]["count"]==1
v=change(dict(u,items={"500001":{"count":1},"500503":{"count":2}}),"place",id=500503,x=500,y=350)
for op,kw in [("place",dict(id=500503,x=500,y=350)),("place",dict(id=500502,x=600,y=350)),
              ("place",dict(id=500503,x=-1,y=350)),("collect",dict(id=500001,index=0)),
              ("wear",dict(id=100027)),("wear",dict(id=500503)),("collect",dict(id=500502,index=1))]:
    expect_error(lambda:change(v,op,**kw))
v["fitments"][1]["status"]=1
expect_error(lambda:change(v,"collect",id=500503,index=1))
v["fitments"][1]["status"]=0
assert change(v,"collect",id=500503,index=1)["items"]["500503"]["count"]==2
assert u==initial
print("[ok] placed, moved, retrieved",len(decor),"furnishings;",len(clothing),"outfits worn/removed; inventory & housing invariants")
# Stub the transport to check two-character selection, stale drafts, busy state, exact
# backup + CAS and restore behavior without using any actual lab or user file.
doc=dict(users={"a":{"private":"DO_NOT_DISPLAY"}},gameData={"1":u,"2":{**deepcopy(u),"nick":"Second"}})
original=s["encode"](doc)
disk=[original];stored={};busy=[False]
def transfer(lab,data=None,*,inspect=False,expected=None):
    if inspect:
        return disk[0],busy[0]
    if data is None:
        return disk[0]
    assert not busy[0] and expected==hashlib.sha256(disk[0]).hexdigest()
    assert disk[0] in stored.values()
    disk[0]=data
def backup(lab,data,exact=False):
    assert exact
    p=Path(str(len(stored)+1)+".nieosave")
    stored[p]=data
    return p
s["saves"].update(transfer=transfer,backups=lambda lab:list(stored)[::-1],decode=lambda lab,p:stored[p],
                  backup_bytes=backup)
bench=s["Workbench"]("lab-QAtest",catalog)
snap=bench.api({"action":"load","refresh":True,"role":"2"})
assert "DO_NOT_DISPLAY" not in str(snap) and "users" not in snap and not snap["canLaunch"]
def action(cmd,**params):
    return bench.api(dict(action=cmd,serial=bench.serial,**params))
action("change",edit={"op":"credit","count":100})
expect_error(lambda:bench.api({"action":"undo","serial":snap["serial"]}))
busy[0]=True
expect_error(lambda:action("commit",count=1,role="2"))
busy[0]=False
disk[0]=original+b" "
expect_error(lambda:action("commit",count=1,role="2"))
assert not stored and disk[0]==original+b" "
disk[0]=original
action("commit",count=1,role="2")
edited=json.loads(disk[0])
assert edited["gameData"]["1"]==u and edited["gameData"]["2"]["coins"]==1300 and edited["users"]==doc["users"]
assert action("inspect_backup",stamp="1")["same"] is False
action("restore",stamp="1")
assert disk[0]==original and len(stored)==2
print("[ok] selected role only, private fields omitted, stale/locked writes rejected, backup before commit, rollback verified")
