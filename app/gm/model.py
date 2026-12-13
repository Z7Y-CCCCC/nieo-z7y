"""Offline GM operations on one in-memory gameData record. No accounts or raw JSON editor."""
from copy import deepcopy
from datetime import datetime, timezone, timedelta
import json
import re
from pathlib import Path
import time
import unicodedata
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "backend" / "data"
EV = ("ev_hp", "ev_attack", "ev_defence", "ev_sa", "ev_sd", "ev_sp")
STATS = ("maxHp", "attack", "defence", "s_a", "s_d", "speed")
MAPS = {
    1: ("飞船 · 初始站", 300, 270),
    8: ("飞船 · 机械室", 456, 143),
    10: ("克洛斯星 · 草原", 544, 296),
    12: ("克洛斯星 · 林间", 798, 166),
    15: ("火山星 · 传送台", 180, 275),
    17: ("火山星 · 山洞深处", 110, 135),
    21: ("海洋星 · 海底入口", 200, 350),
    22: ("海洋星 · 海底", 203, 92),
    336: ("S 级挑战 · 战斗模拟室", 480, 340),
    488: ("精灵训练室 · 初级攻击", 480, 434),
}
TYPES = ["未知", "草", "水", "火", "飞行", "电", "机械", "地面", "普通", "冰", "超能", "战斗",
         "光", "暗影", "神秘", "龙", "圣灵", "次元", "远古", "邪灵", "自然", "王", "混沌", "神灵"]
CATS = {1:"服装", 2:"涂装", 3:"精灵道具", 4:"收藏品", 5:"小屋装扮", 6:"投掷道具",
        7:"NoNo 道具", 8:"要塞装扮", 9:"总部装扮", 10:"元神珠"}
PROFILE = {"coins": ("赛尔豆", 0, 999999999), "expPool": ("经验池", 0, 999999999),
           "energy": ("能源", 0, 100), "color": ("角色颜色", 0, 0xffffff)}
NONO = {"power": ("体力", 0, 100000), "mate": ("心情", 0, 100000),
        "iq": ("智商", 0, 999999), "color": ("NoNo 颜色", 0, 0xffffff)}
RULES = {"xp":1, "coins":1, "freeCapsule":False, "healAfter":False, "opponent":0, "level":1}
GRASS = [{"id":10, "level":level} for level in (1,2,3)]
SUPPLIES = {300001:99, 300003:30, 300011:50, 300013:30, 300016:30}
MAX_PARTY = 6
MAX_STORAGE = 500
# Exact groups from the original mechanical-room puzzles (2606).
DIVE_SUIT = (100024,100025,100026)
WATER_SUIT = (100052,100053,100054)
FIELD_BOSSES = {17:42,22:34}
# Groups are shortcuts over the matching entries in the six original VS
# pages, not new items, set bonuses, currencies, or an exchange simulator.
HONOR_GROUPS = {
    1: dict(title="真红",items=[100892,100893,100894,100895]),
    2: dict(title="银翼",items=[100338,100339,100340,100341]),
    3: dict(title="利爪",items=[100261,100262,100263,100264,100265]),
    4: dict(title="卫兵",items=[100034,100033,100035]),
    5: dict(title="荣誉精灵",pets=[164,80,56,126,196,139]),
}
WEAR_SLOTS = {"head":"头部", "eye":"眼部", "waist":"身体", "hand":"手部", "foot":"脚部",
              "mount":"坐骑", "bg":"背景"}


def clothes_id(row):
    return row.get("id") if isinstance(row,dict) else row


def number(value, lo, hi, label):
    if type(value) is not int or not lo <= value <= hi:
        raise ValueError(f"{label}须为 {lo}–{hi} 的整数。")
    return value


def label(value):
    if not isinstance(value, str) or not value.strip() or len(value.strip().encode("utf-8")) > 16:
        raise ValueError("名称不能为空，UTF-8 长度至多 16 字节（通常 5 个汉字）。")
    if any(unicodedata.category(c)[0] == "C" for c in value):
        raise ValueError("名称含有不可见字符。")
    return value.strip()


def lookup(table, value, name):
    if type(value) is not int or value not in table:
        raise ValueError(f"未在本地可选目录找到{name}，请重新选择。")
    return table[value]


def table(u, key, t):
    val = u.get(key)
    if val is None or val == [] or val == {}:
        u[key] = t()
    if not isinstance(u[key], t):
        raise ValueError("该角色的资料格式不兼容，未修改。")
    return u[key]


def effect_label(text):
    if not text:
        return "基础"
    if re.fullmatch(r"[45](?:\s+[45])*",text):
        return "能力变化"
    return {"1":"吸取","6":"反伤","7":"同生共死","8":"留 1 HP","10":"麻痹","11":"持续伤害",
            "12":"烧伤","14":"冻伤","15":"害怕","20":"疲惫","31":"连击","34":"反击",
            "35":"强化惩罚"}.get(text,"附加效果未还原")


def party_order(u):
    # The client can select a new lead without reordering the saved roster.
    team = list(u.get("pets") or [])
    lead = next((p for p in team if p.get("catchTime")==u.get("catchId")),None)
    if lead is None:
        lead = next((p for p in team if p.get("id")==u.get("currentPetId")),None)
    if lead is not None:
        team.remove(lead)
        team.insert(0,lead)
    return team


def grass_slots(u):
    slots = u.get("archiveGrass")
    if not isinstance(slots,list) or len(slots)!=3:
        return deepcopy(GRASS)
    if not all(isinstance(v,dict) and type(v.get("id")) is int and 0<v["id"]<10000000
               and type(v.get("level")) is int and 1<=v["level"]<=100 for v in slots):
        return deepcopy(GRASS)
    return [dict(id=v["id"],level=v["level"]) for v in slots]


def calendar_view(u):
    now=datetime.now(timezone(timedelta(hours=8)))
    cal=u.get("archiveCalendar") or {}
    months=cal.get("months") if isinstance(cal,dict) and cal.get("year")==now.year else {}
    value=months.get(str(now.month),0) if isinstance(months,dict) else 0
    mask=value if type(value) is int and 0<=value<2**31 else 0
    return dict(day=now.day,month=now.month,year=now.year,days=[i for i in range(1,32) if mask & (1<<(i-1))])


class Catalog:
    def __init__(self):
        manifest = json.loads((HERE / "assets.json").read_text(encoding="utf8"))
        self.build = manifest["build"]
        self.maps = set(manifest["maps"])
        self.moves = {}
        valid = set(manifest["skills"])
        for x in ET.parse(DATA / "skills.xml").iter("Move"):
            i = int(x.get("ID"))
            if i in valid and x.get("Name"):
                self.moves[i] = dict(id=i, name=x.get("Name"), pp=int(x.get("MaxPP") or 35),
                                     power=int(x.get("Power") or 0), type=int(x.get("Type") or 8),
                                     category=int(x.get("Category") or 1),effect=effect_label(x.get("SideEffect")))
        self.pets = {}
        valid, walk = set(manifest["pets"]), set(manifest["walk"])
        for x in ET.parse(DATA / "spt.xml").iter("Monster"):
            i = int(x.get("ID"))
            if i not in valid or not x.get("DefName"):
                continue
            moves = [(int(m.get("ID")), int(m.get("LearningLv") or 0))
                     for m in x.findall("LearnableMoves/Move") if int(m.get("ID")) in self.moves]
            self.pets[i] = dict(id=i, name=x.get("DefName"), type=int(x.get("Type") or 8),
                base=[int(x.get(k) or (100 if k == "HP" else 50)) for k in ("HP","Atk","Def","SpAtk","SpDef","Spd")],
                next=int(x.get("EvolvesTo") or 0),prev=int(x.get("EvolvesFrom") or 0),
                at=int(x.get("EvolvingLv") or 0), walk=i in walk, moves=moves)
        self.items = {}
        valid = set(manifest["items"])
        decor, outfits = set(manifest["furniture"]), set(manifest["wardrobe"])
        for cat in ET.parse(DATA / "items.xml").getroot():
            c = int(cat.get("ID"))
            if c not in CATS:
                continue
            for x in cat.findall("Item"):
                i = int(x.get("ID"))
                if not x.get("Name"):
                    continue
                mx = int(x.get("Max") or cat.get("Max") or 1)
                self.items[i] = dict(id=i, name=x.get("Name"), group=CATS[c], cat=c, icon=i in valid,
                                     max=1 if c in (1,2) else min(max(1,mx),999999))
                if x.get("VipOnly")=="1":
                    self.items[i]["vipOnly"] = True
                if c == 5 and i in decor and 500501 <= i < 600000:
                    self.items[i]["furniture"] = True
                if c == 1 and i in outfits and x.get("type") in WEAR_SLOTS:
                    self.items[i]["slot"] = WEAR_SLOTS[x.get("type")]
        if not {7, 13, 70}.issubset(self.pets) or not {10001,10006}.issubset(self.moves):
            raise ValueError("精灵目录与当前离线版本不匹配。")

    def public(self):
        return {"build":self.build, "pets":list(self.pets.values()), "items":list(self.items.values()),
                "moves":list(self.moves.values()), "types":TYPES, "maps":MAPS, "ev":EV, "rules":RULES,
                "grass":GRASS, "honorGroups":HONOR_GROUPS,"diveSuit":DIVE_SUIT,
                "waterSuit":WATER_SUIT,"fieldBosses":FIELD_BOSSES}

    def equipment_set(self,u,a):
        title,parts=("潜水装",DIVE_SUIT) if a["op"]=="dive_suit" else ("喷水套装",WATER_SUIT)
        equip=a.get("equip",False)
        if type(equip) is not bool:
            raise ValueError("请选择是否穿戴"+title+"。")
        worn={clothes_id(v) for v in u.get("clothes") or []}
        added,changed=[],[]
        for sid in parts:
            part=self.items[sid]
            if not part.get("slot") or part.get("vipOnly"):
                raise ValueError(title+"部件与当前客户端不匹配。")
            if sid in worn:
                continue
            if not (u.get("items") or {}).get(str(sid),{}).get("count",0):
                self.inventory(u,dict(id=sid,count=1,add=True))
                added.append(part["name"])
            if equip:
                changed.append(self.outfit(u,dict(op="wear",id=sid)))
        actions=(["补齐 "+"、".join(added)] if added else [])+changed
        if not actions:
            raise ValueError("当前已经穿齐"+title+"。" if equip else title+"三件已齐，无须重复发放。")
        return title+" · "+"；".join(actions)

    def honor_group(self, u, a):
        spec=lookup(HONOR_GROUPS,a.get("id"),"荣誉组合")
        added=[]
        if "pets" in spec:
            level=number(a.get("level"),1,100,"精灵等级")
            owned={x["id"] for loc in ("pets","storagePets") for x in u.get(loc) or []}
            need=[sid for sid in spec["pets"] if sid not in owned]
            if len(u.get("storagePets") or [])+len(need)>MAX_STORAGE:
                raise ValueError(f"仓库需要 {len(need)} 个空位。请先整理仓库，未发放。")
            for sid in need:
                self.give(u,dict(id=sid,level=level,target="storage",auto=True))
                added.append(self.pets[sid]["name"])
            u["petAllNum"]=len(u.get("pets") or [])+len(u.get("storagePets") or [])
            destination=f"Lv.{level} → 仓库"
        else:
            worn={clothes_id(v) for v in u.get("clothes") or []}
            for sid in spec["items"]:
                if sid in worn or (u.get("items") or {}).get(str(sid),{}).get("count",0)>0:
                    continue
                self.inventory(u,dict(id=sid,count=1))
                added.append(self.items[sid]["name"])
            destination="→ 物品仓库"
        if not added:
            raise ValueError("已经集齐这组奖励，不重复发放。")
        return f"荣誉手册 · 补齐{spec['title']}："+"、".join(added)+" "+destination

    def auto(self, species, level):
        choices = []
        for mid, need in self.pets[species]["moves"]:
            if need <= level and mid not in choices:
                choices.append(mid)
        return choices[-4:] or [10001]

    def skills(self, ids):
        if not isinstance(ids, list) or not 1 <= len(ids) <= 4 or any(type(i) is not int for i in ids):
            raise ValueError("请选择 1–4 个技能。")
        if len(ids) != len(set(ids)):
            raise ValueError("同一精灵不能重复设置相同的技能。")
        return [{"id":i, "pp":lookup(self.moves, i, "技能")["pp"]} for i in ids]

    def heal(self, p):
        p["hp"] = p["maxHp"]
        for i, s in enumerate(p.get("skills") or []):
            mid = s.get("id") if isinstance(s, dict) else s
            if mid in self.moves:
                p["skills"][i] = {"id":mid, "pp":self.moves[mid]["pp"]}

    def train(self, p, a, *, fresh=False):
        species = lookup(self.pets, p["id"], "精灵")
        old_level = p.get("level")
        level = number(a.get("level", old_level), 1, 100, "等级")
        dv = number(a.get("dv",p.get("dv",31)),0,31,"个体值")
        nature = number(a.get("nature",p.get("nature",0)),0,24,"性格编号")
        values = a.get("ev", [p.get(k,0) for k in EV])
        if not isinstance(values, list) or len(values) != 6:
            raise ValueError("需要六项学习力。")
        if sum(number(v,0,255,"学习力") for v in values) > 510:
            raise ValueError("学习力合计不能超过 510。")
        if fresh or old_level != level:
            p["exp"] = 0
        p.update(level=level, dv=dv, nature=nature)
        for i,(stat,base,v) in enumerate(zip(STATS,species["base"],values)):
            p[stat] = ((base*8 + dv*4 + v)*level)//400 + (level+10 if i == 0 else 5)
            p[EV[i]] = v
        if a.get("auto") is True or (fresh and "skills" not in a):
            p["skills"] = self.skills(self.auto(p["id"],level))
        elif "skills" in a:
            p["skills"] = self.skills(a["skills"])
        self.heal(p)

    def give(self, u, a):
        sid = a.get("id")
        species = lookup(self.pets, sid, "精灵")
        dest = a.get("target","auto")
        if dest not in ("auto","party","storage"):
            raise ValueError("请选择背包或仓库。")
        party, bank = table(u,"pets",list), table(u,"storagePets",list)
        if dest == "party" and len(party) >= MAX_PARTY:
            raise ValueError("精灵背包已满，选择自动分配或仓库。")
        where = bank if dest == "storage" or len(party) >= MAX_PARTY else party
        if where is bank and len(bank) >= MAX_STORAGE:
            raise ValueError("当前 GM 仓库已达 500 只上限。")
        used = {p["catchTime"] for p in party + bank}
        stamp = int(time.time())
        while stamp in used:
            stamp += 1
        p = dict(id=sid, catchTime=stamp, catchMap=u.get("mapID",1), catchLevel=a.get("level",5),
                 level=a.get("level",5), exp=0, skinID=0)
        self.train(p, a, fresh=True)
        where.append(p)
        book = table(u, "petBook", dict)
        entry = book.setdefault(str(sid), {})
        for k in ("encountered","caught"):
            entry[k] = max(1,entry.get(k,0))
        return f"发放 {species['name']} Lv.{p['level']} → " + ("背包" if where is party else "仓库")

    def inventory(self, u, a):
        item = lookup(self.items, a.get("id"), "物品")
        key = str(item["id"])
        items = table(u,"items",dict)
        old = items.get(key, {}).get("count",0)
        count = number(a.get("count"),0,item["max"],"物品数量")
        if a.get("add") is True:
            count += old
            number(count,0,item["max"],"持有总量")
        if count:
            items.setdefault(key,{"expireTime":360000})["count"] = count
        else:
            worn = [clothes_id(v) for v in u.get("clothes") or []]
            if item["id"] in worn:
                raise ValueError("该服装正在穿戴，请先在「基地与装扮」或游戏中脱下。")
            items.pop(key,None)
        return f"{item['name']} × {old} → {count}"

    def outfit(self, u, a):
        item = lookup(self.items,a.get("id"),"服装")
        slot = item.get("slot")
        if not slot:
            raise ValueError("只支持有图标、穿戴文件和部位资料的装扮。")
        clothes = table(u,"clothes",list)
        ids = [clothes_id(v) for v in clothes]
        if a["op"]=="takeoff":
            if item["id"] not in ids:
                raise ValueError("当前未穿戴这件装扮。")
            clothes.pop(ids.index(item["id"]))
            return "脱下"+item["name"]+"（仍在物品仓库）"
        if (u.get("items") or {}).get(str(item["id"]),{}).get("count",0)<1:
            raise ValueError("请先发放或在游戏中获得这件服装。")
        if item["id"] in ids:
            raise ValueError("已穿戴这件装扮。")
        changing = [i for i,v in enumerate(ids) if self.items.get(v,{}).get("slot")==slot]
        if len(changing)>1 or any(not self.items.get(v,{}).get("slot") for v in ids):
            raise ValueError("现有装扮部位不明或重复，请在角色背包中调整后再试。")
        old = "空"
        if changing:
            pos=changing[0]
            old=self.items[ids[pos]]["name"]
            clothes[pos]=item["id"]
        else:
            clothes.append(item["id"])
        return f"装扮 · {slot} · {old} → {item['name']}"

    def furnish(self, u, a):
        items=table(u,"items",dict)
        placed=table(u,"fitments",list)
        item=lookup(self.items,a.get("id"),"家具")
        if not item.get("furniture"):
            raise ValueError("仅可管理原包中有图标与模型的个人基地家具，不能替换房型。")
        key=str(item["id"])
        name=item["name"]
        mode=a["op"]
        if mode!="place":
            if not placed:
                raise ValueError("当前没有摆放该家具。")
            index=number(a.get("index"),0,len(placed)-1,"家具位置编号")
            entry=placed[index]
            if entry.get("id")!=item["id"]:
                raise ValueError("家具已改变，请重新选择。")
            if mode=="collect":
                if entry.get("status",0)!=0:
                    raise ValueError("该家具正在工作，请先在游戏中完成操作。")
                # Old saves can hold more than the catalogue purchase limit.
                # Return exactly the original item, never clamp the stock.
                row=items.setdefault(key,{"expireTime":360000})
                row["count"]=number(row.get("count",0),0,999998,"库存")+1
                placed.pop(index)
                return f"收回 {name} → 基地仓库 ×{row['count']}"
        x=number(a.get("x"),90,870,"横坐标")
        y=number(a.get("y"),180,450,"纵坐标")
        if mode=="place":
            if items.get(key,{}).get("count",0)<1:
                raise ValueError("缺少库存，请先发放家具。")
            if not any(500001<=row.get("id",0)<500100 for row in placed):
                if placed or items.get("500001",{}).get("count",0)<1:
                    raise ValueError("请先进入游戏中的个人基地，保存一次房间布局。")
                items["500001"]["count"]-=1
                placed.append(dict(id=500001,x=0,y=0,dir=0,status=0))
            if len(placed)>=50:
                raise ValueError("GM 只在布局少于 50 项时添加家具，更多请在游戏里调整。")
            items[key]["count"]-=1
            entry=dict(id=item["id"],dir=0,status=0)
            placed.append(entry)
        if any(other is not entry and (other.get("x"),other.get("y"))==(x,y) for other in placed):
            raise ValueError("这个位置已有家具，请换个位置。")
        entry.update(x=x,y=y)
        return ("摆放 " if mode=="place" else "移动 ")+f"{name} → ({x}, {y})"

    def edit(self, u, a):
        if not isinstance(a,dict):
            raise ValueError("请选择操作。")
        op = a.get("op")
        if op == "honor_group":
            return self.honor_group(u,a)
        if op in ("dive_suit","water_suit"):
            return self.equipment_set(u,a)
        if op == "give":
            return self.give(u,a)
        if op == "item":
            return self.inventory(u,a)
        if op in ("wear","takeoff"):
            return self.outfit(u,a)
        if op in ("place","reposition","collect"):
            return self.furnish(u,a)
        if op in ("profile","nono"):
            area = u if op == "profile" else table(u,"nono",dict)
            fields = PROFILE if op == "profile" else NONO
            notes = []
            for key in ("nick",*fields):
                if key not in a:
                    continue
                title,lo,hi = fields.get(key,("昵称",0,0))
                value = label(a[key]) if key=="nick" else number(a[key],lo,hi,title)
                if value != area.get(key,0):
                    before = area.get(key,0)
                    area[key] = value
                    notes.append(f"{title} {before} → {value}" if key!="color" else f"{title} → #{value:06X}")
            return ("NoNo · " if op=="nono" else "") + "，".join(notes)
        if op == "fieldLevel":
            level=number(a.get("fieldLevel"),1,100,"星球首领等级")
            if level==1:
                u.pop("archiveFieldLevel",None)
            else:
                u["archiveFieldLevel"]=level
            note=f"星球首领 · Lv.{level}（仅限已核对的星球挑战，不改投影和草原）"
            target=a.get("visitMap",0)
            if type(target) is not int or (target and target not in FIELD_BOSSES):
                raise ValueError("请选择已核对的星球首领地点。")
            if target:
                note+=" · "+self.edit(u,dict(op="map",id=target))
            return note
        if op == "fortLevel":
            level = number(a.get("fortLevel"),1,100,"模拟室等级")
            if level == 1:
                u.pop("archiveFortLevel",None)
            else:
                u["archiveFortLevel"] = level
            note=f"战斗模拟室 · 三处投影 Lv.{level}（不影响草原）"
            if type(a.get("visit",False)) is not bool:
                raise ValueError("请选择是否设置登录地点。")
            if a.get("visit"):
                note+=" · "+self.edit(u,dict(op="map",id=336))
            return note
        if op == "rules":
            rules = {}
            for key in ("xp","coins"):
                rules[key] = number(a.get(key,1),1,100,"奖励倍率")
            for key in ("healAfter","freeCapsule"):
                if type(a.get(key,False)) is not bool:
                    raise ValueError("请选择开关状态。")
                rules[key] = a.get(key,False)
            opponent = number(a.get("opponent",0),0,9999999,"对手")
            rules["opponent"] = opponent
            rules["level"] = number(a.get("level",1),1,100,"对手等级") if opponent else 1
            enemy = (lookup(self.pets,opponent,"对手")["name"] + " Lv." + str(rules["level"])) if opponent else "默认对手"
            u["archiveRules"] = rules
            return (f"战斗 · 经验 ×{rules['xp']}，赛尔豆 ×{rules['coins']}，{enemy}，战后恢复"
                    + ("开" if rules["healAfter"] else "关") + "，胶囊免消耗" + ("开" if rules["freeCapsule"] else "关"))
        if op == "grass":
            slots = a.get("slots")
            if not isinstance(slots,list) or len(slots)!=3 or not all(isinstance(v,dict) for v in slots):
                raise ValueError("克洛斯星草原需要三个位置。")
            new, notes = [], []
            for v in slots:
                pet = lookup(self.pets,v.get("id"),"野外精灵")
                if not pet["walk"]:
                    raise ValueError("该精灵未确认地图跟随资源，请选择其它精灵。")
                level = number(v.get("level"),1,100,"野外等级")
                new.append(dict(id=pet["id"],level=level))
                notes.append(pet["name"]+" Lv."+str(level))
            if new==grass_slots(u):
                raise ValueError("当前已是这组草原精灵。")
            if new==GRASS:
                u.pop("archiveGrass",None)
            else:
                u["archiveGrass"]=new
            return "克洛斯星草原 · "+" / ".join(notes)
        if op == "map":
            mid = a.get("id")
            name,x,y = lookup(MAPS,mid,"地图")
            if mid not in self.maps:
                raise ValueError("缺少对应资源。")
            if mid==22 and not set(DIVE_SUIT)<={clothes_id(v) for v in u.get("clothes") or []}:
                raise ValueError("海底需要穿齐潜水装。请在机械室领取并穿上，或到「基地与装扮 → 角色装扮」准备潜水装。")
            u.update(lastMapId=mid,mapID=mid,mapId=mid,mapType=0,x=x,y=y,posX=x,posY=y,inFight=False)
            u.pop("battle",None)
            return "下次登录 → " + name
        if op == "task":
            tid = number(a.get("id"),1,1000,"任务编号")
            if 85 <= tid <= 88:
                raise ValueError("本地开场依赖新手任务 85–88，不允许改动。")
            status = a.get("status")
            desc = lookup({0:"未接取",1:"进行中",3:"已完成"},status,"任务状态")
            task_list = table(u,"taskList",dict)
            if status:
                task_list[str(tid)] = status
            else:
                task_list.pop(str(tid),None)
                if isinstance(u.get("taskBufs"),dict):
                    u["taskBufs"].pop(str(tid),None)
            return f"任务 {tid} → {desc}（不发奖）"
        if op == "kit":
            parts = []
            for sid,amount in SUPPLIES.items():
                old = (u.get("items") or {}).get(str(sid),{}).get("count",0)
                if old < amount:
                    parts.append(self.inventory(u,dict(id=sid,count=amount)))
            return "补给 · " + "，".join(parts)
        if op == "credit":
            old = u.get("coins",0)
            u["coins"] = number(old+number(a.get("count"),1,999999999,"增加数量"),0,999999999,"赛尔豆总量")
            return f"赛尔豆 {old} → {u['coins']}"
        party = table(u,"pets",list)
        if op in ("heal","max"):
            for p in party:
                if op == "max":
                    self.train(p,dict(level=100,dv=31))
                else:
                    self.heal(p)
            return "背包全员满级、个体 31、恢复体力和 PP（保留配招）" if op=="max" else "背包全员恢复体力和 PP"
        bank = table(u,"storagePets",list)
        stamp = number(a.get("stamp"),1,4294967295,"捕获编号")
        matches = [(lst,p) for lst in (party,bank) for p in lst if p.get("catchTime")==stamp]
        if len(matches)!=1:
            raise ValueError("精灵不存在或编号冲突，请重新读取存档。")
        origin,p = matches[0]
        name = self.pets.get(p["id"],{}).get("name","精灵 #"+str(p["id"]))
        if op == "train":
            old = p["level"]
            self.train(p,a)
            moves = "、".join(self.moves.get(m["id"],{}).get("name",str(m["id"])) for m in p["skills"])
            return f"培养 {name} Lv.{old} → {p['level']}，个体 {p['dv']}，性格 {p['nature']}，学习力 {sum(p[k] for k in EV)}，{moves}"
        if op == "evolve":
            sid = lookup(self.pets,p["id"],"精灵")["next"]
            target = lookup(self.pets,sid,"下一形态")
            p.update(id=sid,skinID=0,name="")
            self.train(p,{"auto":True},fresh=True)
            entry = table(u,"petBook",dict).setdefault(str(sid),{})
            for k in ("encountered","caught"):
                entry[k] = max(1,entry.get(k,0))
            return name + " → " + target["name"] + "（同等级，重新配招，本级经验清零）"
        if op == "lead" and origin is party:
            party.remove(p)
            party.insert(0,p)
            return name + " 设为首发"
        if op == "store" and origin is party:
            if len(party)<=1 or len(bank)>=MAX_STORAGE:
                raise ValueError("须保留一只出战精灵，且仓库不能超过 500 只。")
            party.remove(p)
            bank.append(p)
            return name + " → 仓库"
        if op == "withdraw" and origin is bank:
            if len(party)>=MAX_PARTY:
                raise ValueError("背包已满，请先将一只精灵移入仓库。")
            bank.remove(p)
            party.append(p)
            return name + " → 背包"
        if op == "release" and origin is bank:
            bank.remove(p)
            return f"从仓库放生 {name} Lv.{p['level']}（捕获编号 {stamp}）"
        raise ValueError("此操作不适用于当前精灵。")

    def apply(self, original, action):
        user = deepcopy(original)
        if isinstance(action,dict) and action.get("op") in {"lead","store","withdraw","give","evolve","release"}:
            user["pets"] = party_order(user)
        note = self.edit(user,action)
        if (action.get("op") in ("wear","takeoff","water_suit","dive_suit")
            and (user.get("lastMapId") or user.get("mapID"))==22
            and set(DIVE_SUIT)<={clothes_id(v) for v in original.get("clothes") or []}
            and not set(DIVE_SUIT)<={clothes_id(v) for v in user.get("clothes") or []}):
            raise ValueError("下次登录地点是海底。请先在「地图与任务」选择其他地点，再换下潜水装。")
        party, bank = user.get("pets") or [], user.get("storagePets") or []
        if not 1 <= len(party) <= MAX_PARTY:
            raise ValueError("背包须有 1–6 只精灵。")
        stamps = [p.get("catchTime") for p in party+bank]
        if not all(type(s) is int and 0<s<=4294967295 for s in stamps) or len(set(stamps)) != len(stamps):
            raise ValueError("发现重复或无效的精灵捕获编号，未修改。")
        if user == original or not note:
            raise ValueError("当前已是目标状态，没有需要保存的变更。")
        if action.get("op") in {"lead","store","withdraw","give","evolve","release"}:
            user.update(catchId=party[0]["catchTime"], currentPetId=party[0]["id"], petAllNum=len(stamps))
        return user, note


def public_role(u):
    """Only game fields; never send accounts, credentials, logs or whole documents."""
    profile = {k:u.get(k,0) for k in PROFILE}
    profile.update(nick=u.get("nick","未命名"), map=u.get("lastMapId") or u.get("mapID") or 1)
    nono = u.get("nono") or {}
    profile["nono"] = {k:nono.get(k,0) for k in NONO}
    profile["nono"]["nick"] = nono.get("nick","NoNo")
    profile["items"] = {k:v.get("count",0) for k,v in (u.get("items") or {}).items() if isinstance(v,dict)}
    profile["outfit"] = [clothes_id(v) for v in u.get("clothes") or [] if type(clothes_id(v)) is int]
    profile["placed"] = [dict(index=i,**{k:v.get(k,0) for k in ("id","x","y","dir","status")
                                         if type(v.get(k,0)) is int})
                         for i,v in enumerate(u.get("fitments") or []) if isinstance(v,dict)]
    profile["tasks"] = {k:v for k,v in (u.get("taskList") or {}).items() if str(k).isdecimal() and type(v) is int}
    profile["rules"] = {k:(u.get("archiveRules") or {}).get(k,v) for k,v in RULES.items()}
    level=u.get("archiveFortLevel")
    profile["fortLevel"]=level if type(level) is int and 1<=level<=100 else 1
    level=u.get("archiveFieldLevel")
    profile["fieldLevel"]=level if type(level) is int and 1<=level<=100 else 1
    profile["grass"] = grass_slots(u)
    profile["calendar"] = calendar_view(u)
    profile["book"] = {}
    book=u.get("petBook")
    for key,row in (book if isinstance(book,dict) else {}).items():
        if str(key).isdecimal() and isinstance(row,dict):
            profile["book"][str(key)]={k:row[k] for k in ("encountered","caught","killed")
                                        if type(row.get(k)) is int and row[k]>=0}
    for k in ("pets","storagePets"):
        profile[k] = []
        for p in (party_order(u) if k=="pets" else (u.get(k) or [])):
            pet = {f:p.get(f,0) for f in ("id","level","catchTime","dv","nature","hp","maxHp","exp",*EV)}
            pet["skills"] = [{"id":s.get("id"),"pp":s.get("pp",0)} if isinstance(s,dict) else {"id":s,"pp":0}
                             for s in p.get("skills") or []]
            profile[k].append(pet)
    return profile
