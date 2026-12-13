-- Offline audit of game actions against a fresh in-memory character.
-- Every group checks resulting state, not merely the presence of a reply.
assert(os.getenv("NIEO_SEALED_ORIGINAL")=="1")
local Reader = require('utils/binary_reader')
local Writer = require('utils/binary_writer')
local json = require("json")
local registry, replies, steps, passed = {}, {}, 0, 0
local id, other = 100000001,100000002
local original = {id=7,level=5,dv=25,nature=20,exp=0,catchTime=1750011333,catchMap=1,catchLevel=5,
        hp=19,maxHp=26,skills={{id=10006,pp=27},{id=20004,pp=20}}}
local u = {nick="Orbit",coins=1000,expPool=0,items={},pets={original},storagePets={},catchId=original.catchTime,
    currentPetId=7,nono={nick="NoNo",power=10000,flag=1,mate=10000,iq=7},mapID=10,lastMapId=10,petBook={}}
local writes = 0
local ctx = {userId=id,getOrCreateUser=function(uid) assert(uid==id);return u end,
    saveUser=function(uid,v) assert(uid==id and u==v);writes=writes+1 end,
    saveUserDB=function() writes=writes+1 end,
    sendResponse=function(raw)
        local cmd=Reader.new(raw:sub(6,9)):readUInt32BE()
        assert(Reader.new(raw):readUInt32BE()==#raw)
        replies[cmd]={result=Reader.new(raw:sub(14,17)):readUInt32BE(),body=raw:sub(18)}
    end}
local function raw(cmd,data)
    ctx.body=data
    replies={}
    assert(registry[cmd], "no handler for "..cmd)
    assert(registry[cmd](ctx), "did not handle "..cmd)
    steps=steps+1
end
local function pack(...)
    local w=Writer.new()
    for _,v in ipairs({...}) do w:writeUInt32BE(v) end
    return w:toString()
end
local function command(cmd,...) raw(cmd,pack(...)) end
local function ok(cmd,size)
    local msg=assert(replies[cmd],"no reply for "..cmd)
    assert(msg.result==0,cmd.." result "..msg.result)
    if size then assert(#msg.body==size,cmd.." bytes: "..#msg.body.." expected "..size) end
    return msg.body
end
local function rejected(cmd) assert(replies[cmd] and replies[cmd].result~=0,"expected refusal "..cmd) end
local function word(data,offset) return Reader.new(data:sub(offset+1,offset+4)):readUInt32BE() end
local function group(name) passed=passed+1;print("[audit] PASS "..name) end
local function reload() u=json.parse(json.stringify(u)) end
local handlers={register=function(cmd,fn)registry[cmd]=fn end}
for _,name in ipairs({"fight","pet","pet_advanced","item","system","task","mail","friend","game","nono","room","team","arena","teampk","exchange","misc","special","teacher","map"}) do
    require("./handlers/"..name.."_handlers").register(handlers)
end
local count=0
for _ in pairs(registry) do count=count+1 end
print("[audit] loaded "..count.." distinct game handlers")
assert(count>=214)
command(70003);assert(word(ok(70003,64),0)==0)
u.honorValue=75
command(70003);assert(word(ok(70003,64),0)==75 and u.coins==1000)
group("VS exchange view reads local honor balance only; no exchange or opponent synthesized")
command(1106);assert(word(ok(1106,8),4)==u.coins)
command(2601,300001,2);local r=ok(2601,16)
assert(word(r,0)==600 and u.coins==600 and u.items["300001"].count==2)
command(2601,300004,1);rejected(2601);assert(u.coins==600 and not u.items["300004"])
command(2602,300001,1);ok(2602);assert(u.coins==700 and u.items["300001"].count==1)
command(2602,300001,2);rejected(2602);assert(u.coins==700 and u.items["300001"].count==1)
command(2606,2,300011,300011);ok(2606,8);assert(u.coins==660 and u.items["300011"].count==2)
command(2605,300001,500001,0);assert(word(ok(2605,36),0)==2)
command(2607,300011,1);ok(2607);assert(u.items["300011"].count==1)
command(2607,300011,2);rejected(2607);assert(u.items["300011"].count==1)
group("shop buy, insufficient balance, half-price sale, batch, bag and item consumption")
do
    -- Both original wardrobe ranges and bag pagination must survive a reload.
    local keep=u.items
    u.items={["100000"]={count=1},["300001"]={count=2},["1300069"]={count=1},
             ["1300001"]={count=1},["100033"]={count=0},["1400001"]={count=1}}
    for i=30,1,-1 do u.items[tostring(100000+i)]={count=1,expireTime=360000} end
    for run=1,2 do
        command(2605,100001,101000,2)
        local inventory=ok(2605,4+16*30)
        assert(word(inventory,0)==30)
        for i=1,30 do
            local offset=4+(i-1)*16
            assert(word(inventory,offset)==100000+i and word(inventory,offset+4)==1)
        end
        command(2605,1300001,1400000,2)
        local more=ok(2605,36)
        assert(word(more,0)==2 and word(more,4)==1300001 and word(more,20)==1300069)
        command(2605,300001,500000,2)
        local tools=ok(2605,20)
        assert(word(tools,4)==300001 and word(tools,8)==2)
        reload()
    end
    u.items=keep
end
group("inventory pagination: both wardrobe ranges and pet items sorted by numeric ID across reload")
u.items["100027"]={count=1}
command(2604,1,100027);ok(2604,16);reload();assert(u.clothes[1]==100027)
command(2601,100027,1);rejected(2601);assert(u.items["100027"].count==1)
command(2604,0);ok(2604,8);assert(#u.clothes==0)
group("clothing on/off, retained across JSON round-trip, duplicate purchase declined")
do
    local before=u.coins
    for _,set in ipairs({{100024,100025,100026},{100052,100053,100054}}) do
        for n=1,2 do
            command(2606,3,unpack(set))
            local purchased=ok(2606,8)
            assert(word(purchased,0)==0 and word(purchased,4)==before)
            reload()
            for _,part in ipairs(set) do assert(u.items[tostring(part)].count==1) end
        end
        command(2604,3,set[3],set[2],set[1])
        local equipped=ok(2604,32)
        assert(word(equipped,4)==3 and word(equipped,8)==set[3] and word(equipped,16)==set[2] and word(equipped,24)==set[1])
        reload()
        assert(u.clothes[1]==set[3] and u.clothes[2]==set[2] and u.clothes[3]==set[1])
        assert(u.coins==before)
    end
    command(2604,4,100053,100054,100025,100052);ok(2604,40);reload()
    assert(u.clothes[3]==100025 and u.items["100024"].count==1)
    command(2604,0);ok(2604,8)
    group("mechanical room battery and water games: both free three-piece claims, duplicate guard, mixed outfit, reload")
end
command(10004,500001,1);ok(10004,12);assert(u.coins==560 and u.items["500001"].count==1)
command(10004,500001,10);rejected(10004);assert(u.coins==560 and u.items["500001"].count==1)
command(10005,500001,1);ok(10005,12);assert(u.coins==610 and not u.items["500001"])
command(10005,500001,1);rejected(10005);assert(u.coins==610)
group("local room furniture buy/sell, balance and stock limits")
u.items["500001"]={count=1}
u.items["500503"]={count=2,expireTime=360000}
u.items["700001"]={count=8}
local floor=pack(500001,0,0,0,0)
local pod=pack(500503,500,350,0,0)
raw(10008,pack(500001,2)..floor..pod);ok(10008,0);reload()
assert(u.items["500503"].count==1 and u.items["500001"].count==0)
command(10006,id);assert(ok(10006,52)==pack(id,500001,2)..floor..pod)
command(10007);assert(ok(10007,28)==pack(2,500001,1,1,500503,1,2))
local beforeLayout=writes
for _,bad in ipairs({pack(500001),pack(500001,2)..floor,pack(500001,3)..pod..pod..pod,
        pack(500001,1)..pack(700001,0,0,0,0),pack(500001,0)..floor}) do
    raw(10008,bad);rejected(10008)
    assert(writes==beforeLayout and #u.fitments==2 and u.items["500503"].count==1 and u.items["500001"].count==0)
end
raw(10008,pack(500001,1)..floor);ok(10008,0);reload()
assert(#u.fitments==1 and u.items["500503"].count==2 and u.items["500503"].expireTime==360000)
group("room layout persists, inventory totals exclude NoNo, retrieve keeps metadata, invalid layouts rejected atomically")
u.mapType=1;u.mapId=500001
command(10003,1,15,0,0,0);ok(2001);ok(2003)
assert(u.mapType==0 and u.lastMapId==15 and u.mapID==15 and u.posX==480 and u.posY==340)
command(2001,0,10,544,296);ok(2001);assert(u.mapId==10)
group("base exit delegates to map entry using a known destination and restores travel state")
command(2201,94);ok(2201,4);assert(u.taskList["94"]==1)
raw(2204,pack(94)..string.char(0)..pack(27));ok(2204,0)
raw(2204,pack(94)..string.char(4)..pack(55));reload()
command(2203,94);local buf=ok(2203,28);assert(word(buf,8)==27 and word(buf,24)==55)
command(2202,94);ok(2202);assert(u.taskList["94"]==3)
command(2202,88);ok(2202);assert(u.coins==50610)
command(2201,88);command(2202,88);ok(2202,16);assert(u.coins==50610 and u.taskList["88"]==3)
group("accept, progress slots 0/4 across JSON round-trip, completion, one-time beginner payout")
command(9298);assert(ok(9298,48)==string.rep(string.char(0),48))
command(9297);ok(9297);reload();assert(u.expPool==1000)
command(9298);assert(ok(9298,48)~=string.rep(string.char(0),48))
command(9297);ok(9297);assert(u.expPool==1000)
command(2319);assert(word(ok(2319,4),0)==1000)
command(2318,original.catchTime,187);assert(word(ok(2318,4),0)==813 and u.pets[1].level==6)
command(2318,original.catchTime,1200);rejected(2318);assert(u.expPool==813)
group("UTC+8 daily award paid once, experience pool transfer, level-up, insufficient pool")
command(2310,original.catchTime);ok(2310);assert(u.pets[1].hp==u.pets[1].maxHp and u.pets[1].skills[1].pp==35)
command(2309,0,13);local book=ok(2309,216)
assert(word(book,8+16*6+8)==1 and word(book,8+16*12+8)==0)
group("single cure replenishes HP/PP and owned species appears in the collection")
command(2751,1);assert(ok(2751,8)==pack(0,0));command(2757);assert(ok(2757,4)==pack(0))
command(2150);ok(2150)
command(2151,other);ok(2151);assert(#u.friends==1)
command(2151,other);ok(2151);assert(#u.friends==1)
command(2154,other);ok(2154);assert(#u.friends==0 and #u.blacklist==1)
command(2155,other);ok(2155);assert(#u.blacklist==0)
group("empty mailbox contract and local-only friend/blacklist state (not live social)")
raw(9002,"Comet"..string.rep(string.char(0),11));ok(9002);reload();assert(u.nono.nick=="Comet")
command(9003,id);assert(ok(9003):sub(13,17)=="Comet")
group("NoNo local rename and details")
local before = u.coins
for _,cmd in ipairs({2314,2315,2351,5001,5002,5003,5052,3201,2415,2425,4001,2902}) do
    command(cmd,1);ok(cmd)
end
assert(u.coins==before and #u.pets==1 and not u.battle)
group("LIMITATION CONFIRMED: evolution, hatch, fusion, mini-game, arena, team PK and exchange replies do not award pets, coins or a battle here")
u.archiveRules={opponent=10,level=2,xp=10,coins=5,freeCapsule=true,healAfter=true}
local function practice()
    command(2411,13);ok(2503);assert(u.currentBossId==10 and u.currentBossLevel==2)
    command(2404);ok(2504,108);assert(u.battle.enemy.id==10 and u.battle.enemy.level==2)
end
practice()
local beforeXp=u.pets[1].exp
for i=1,12 do
    command(2405,10006)
    if replies[2506] then break end
end
assert(word(ok(2506,28),4)==id and u.coins==before+100)
assert(u.pets[1].exp==beforeXp+60 and u.pets[1].skills[1].pp==35 and u.pets[1].hp==u.pets[1].maxHp)
practice();command(2409,300001);ok(2409,8)
assert(u.items["300001"].count==1 and #u.storagePets==1 and u.storagePets[1].id==10)
u.archiveRules.freeCapsule=false
practice();command(2409,300001);ok(2409);assert(not u.items["300001"] and #u.storagePets==2)
u.archiveRules.freeCapsule=true
practice();command(2409,300001);rejected(2409);assert(#u.storagePets==2)
command(2410);ok(2506,28)
command(2408,1);assert(u.currentBossId==10 and u.currentBossLevel==2)
u.lastMapId=1;command(2411,13);assert(u.currentBossId==13 and u.currentBossLevel==1)
group("GM opponent scoped to map 10, XP and coin multipliers, post-fight recovery, optional capsule cost")
do
    local coins,xp,stock=u.coins,u.pets[1].exp,#u.storagePets
    u.lastMapId=336
    for _,case in ipairs({{0,47,1},{1,70,25},{2,216,100},{0,47,101},{1,70,0}}) do
        local slot,species,requested=unpack(case)
        u.archiveFortLevel=requested
        reload()
        local level=requested>=1 and requested<=100 and requested or 1
        command(2411,slot)
        assert(word(ok(2503,228),144)==species and u.currentBossId==species)
        command(2404)
        local note=ok(2504,108)
        assert(word(note,58)==species and word(note,90)==level)
        assert(u.battle.enemy.id==species and u.battle.enemy.level==level)
        command(2410);ok(2506,28)
        assert(not u.battle and not u.inFight)
    end
    for _,unknown in ipairs({"",pack(3),pack(47),pack(1,2)}) do
        raw(2411,unknown);rejected(2411);assert(not replies[2503] and not u.battle)
    end
    assert(u.coins==coins and u.pets[1].exp==xp and #u.storagePets==stock)
    u.archiveFortLevel=90
    u.lastMapId=488
    command(2411,2);ok(2503);assert(u.currentBossId==2 and u.currentBossLevel==1)
    u.lastMapId=10
    command(2411,0);ok(2503);assert(u.currentBossId==10 and u.currentBossLevel==2)
end
group("336: labelled mushroom, Rey and Hamo projections, independent level, unknown stations, map isolation, escape without rewards")
do
    local coins,xp,stock=u.coins,u.pets[1].exp,#u.storagePets
    u.lastMapId=22
    for _,requested in ipairs({1,18,100,0,101,2.7,"90"}) do
        u.archiveFieldLevel=requested
        reload()
        local level=(requested==18 or requested==100) and requested or 1
        command(2411,0)
        assert(word(ok(2503,228),144)==34 and u.currentBossId==34)
        command(2404)
        local note=ok(2504,108)
        assert(word(note,58)==34 and word(note,90)==level)
        assert(u.battle.enemy.id==34 and u.battle.enemy.level==level)
        command(2410);ok(2506,28)
        assert(not u.battle and not u.inFight)
    end
    assert(u.coins==coins and u.pets[1].exp==xp and #u.storagePets==stock)
    u.archiveFieldLevel=18
    for _,unknown in ipairs({"",pack(0,0),pack(2)}) do
        raw(2411,unknown);ok(2503);assert(u.currentBossId~=34 and u.currentBossLevel==1)
    end
    u.lastMapId=17;command(2411,0);assert(word(ok(2503,228),144)==42)
    command(2404);assert(word(ok(2504,108),58)==42 and u.battle.enemy.level==18)
    command(2410);ok(2506,28);assert(not u.inFight and not u.battle)
    u.lastMapId=15;command(2411,2);ok(2503);assert(u.currentBossId==2 and u.currentBossLevel==1)
    u.lastMapId=21;command(2411,0);ok(2503);assert(u.currentBossId==13 and u.currentBossLevel==1)
    u.lastMapId=336;command(2411,0);ok(2503);assert(u.currentBossId==47 and u.currentBossLevel==90)
    u.lastMapId=10;command(2411,0);ok(2503);assert(u.currentBossId==10 and u.currentBossLevel==2)
    u.archiveFieldLevel=nil
end
group("17 and 22: original field challenges, level bounds, roster, escape and slot isolation")
u.lastMapId=10
u.archiveGrass={{id=10,level=8},{id=13,level=12},{id=7,level=6}}
reload()
local wild=require("game/archive_wild")
wild.push(ctx,true)
local grass=ok(2004,72)
assert(word(grass,0)==10 and word(grass,4)==13 and word(grass,8)==7 and grass:sub(13)==string.rep(string.char(0),60))
command(2408,1);ok(2503);assert(u.currentBossId==13 and u.currentBossLevel==12)
command(2404);assert(u.battle.enemy.id==13 and u.battle.enemy.level==12)
command(2410);ok(2506)
command(2408,3);rejected(2408)
command(2411,13);assert(u.currentBossId==10 and u.currentBossLevel==2)
u.lastMapId=1;assert(not wild.lookup(u,0))
u.lastMapId=10;u.archiveGrass[1].level=101
local fallback,lv=wild.lookup(u,0)
assert(fallback==10 and lv==1)
group("three persisted grassland slots, correct order, independent practice target and bad-config fallback")
local p=u.pets[1]
local Party=require("game/archive_party")
assert(p.level>=6)
p.level=6;p.exp=0;p.skills={{id=10006,pp=22},{id=20004,pp=25}}
command(2307,p.catchTime,10007);rejected(2307)
command(2307,1,10006);rejected(2307)
command(2307,p.catchTime,10006);ok(2307);assert(#p.skills==2 and p.skills[1].pp==22)
p.level=7;command(2307,p.catchTime,10007);ok(2307,4)
assert(#p.skills==3 and p.skills[3].id==10007 and p.skills[3].pp==25)
p.level=10;p.skills[4]={id=10001,pp=3}
command(2307,p.catchTime,20005);rejected(2307);assert(#p.skills==4)
command(2307,p.catchTime,9999999);rejected(2307)
local legacy={id=7,level=5,exp=0,dv=25,hp=26,maxHp=26,skills={{id=10006,pp=12}}}
Party.gain(legacy,187);assert(legacy.level==6 and legacy.hp==26 and legacy.maxHp==26)
legacy.hp=0;Party.gain(legacy,500);assert(legacy.level>=7 and legacy.hp==0)
group("move learning: level, ownership, PP, duplicates, four-slot limit, no HP loss or revival on legacy level-up")
local second=u.storagePets[1].catchTime
command(2304,second,1);ok(2304)
command(2308,second);ok(2308);assert(Party.lead(u).catchTime==second)
command(2308,p.catchTime);ok(2308);assert(Party.lead(u)==p)
p.skills[1].pp=0;p.hp=p.maxHp
u.archiveRules.healAfter=false
practice()
command(2405,10006);rejected(2405);assert(u.battle.turn==0)
command(2405,10176);rejected(2405);assert(u.battle.turn==0)
command(2406,300011);rejected(2406);assert(u.items["300011"].count==1)
command(2406,p.catchTime,300011,0);local full=ok(2406,16)
assert(word(full,8)==p.maxHp and word(full,12)==0 and u.items["300011"].count==1)
assert(ok(2505,228) and not replies[2405] and u.battle.turn==1)
u.battle.player.hp=u.battle.player.maxHp-8
command(2406,second,300011,0);rejected(2406)
command(2406,p.catchTime,300011,1);rejected(2406)
assert(u.items["300011"].count==1 and u.battle.player.hp==p.maxHp-8)
local beforePP=u.battle.player.skillPP[2]
command(2406,p.catchTime,300011,0);local medication=ok(2406,16)
assert(word(medication,12)==8 and not u.items["300011"] and word(medication,8)==p.maxHp)
local counter=ok(2505,228)
assert(not replies[2405] and u.battle.turn==2 and word(counter,0)==0 and word(counter,98)==id)
assert(word(counter,102)==0 and word(counter,118)==p.hp and p.hp==p.maxHp-word(counter,12))
assert(beforePP==u.battle.player.skillPP[2])
u.battle.player.hp=u.battle.player.maxHp-1
command(2406,300011);rejected(2406)
command(2407,p.catchTime);rejected(2407)
command(2407,1);rejected(2407);assert(u.battle.player.catchTime==p.catchTime)
command(2407,second);local switched=ok(2407,56)
assert(word(switched,0)==id and word(switched,4)==u.battle.player.id
    and word(switched,24)==u.battle.player.level and word(switched,28)==u.battle.player.hp
    and word(switched,32)==u.battle.player.maxHp and word(switched,36)==second)
assert(u.battle.player.catchTime==second and p.hp==p.maxHp-1)
command(2410);ok(2506);assert(not u.battle and Party.lead(u)==p)
group("lead, move/PP guards, healing without waste, switching, escape, no change to permanent lead")
local engine=require("game/seer_battle")
local effects=require("game/seer_skill_effects")
local function pair()
    local function fighter()
        return {id=7,level=25,type=8,hp=160,maxHp=160,attack=50,defence=40,spAtk=50,spDef=40,speed=50}
    end
    local b=engine.createBattle(id,fighter(),fighter())
    return b.player,b.enemy
end
local function hit(a,b,code,args,power)
    return engine.executeAttack(a,b,{id=10001,category=power and 1 or 4,type=8,power=power or 0,
        mustHit=true,sideEffect=tonumber(code),effectCodes=tostring(code),sideEffectArg=args},id,true)
end
local a,b=pair()
hit(a,b,"4 5","0 100 2 3 100 -2")
assert(a.battleLv[1]==2 and b.battleLv[4]==-2 and a.battleLv[4]==0 and b.battleLv[1]==0)
for i=1,6 do hit(a,b,"4 5","0 100 2 3 100 -2") end
assert(a.battleLv[1]==6 and b.battleLv[4]==-6)
hit(a,b,10,"100");assert(b.status[0]==3)
engine.canAct(b);assert(b.status[0]==2)
hit(a,b,12,"100");assert(b.status[2]==3 and engine.processStatusEffects(b)==10 and b.status[2]==2)
hit(a,b,20,"100 2");assert(a.fatigue==2 and not engine.canAct(a) and not engine.canAct(a) and engine.canAct(a))
local c,d=pair()
local mult=hit(c,d,31,"3 3",15);assert(mult.atkTimes==3 and mult.damage>0 and d.hp==160-mult.damage)
d.hp=2;assert(hit(c,d,8,"",200).damage==1 and d.hp==1)
c,d=pair();c.hp=14;assert(hit(c,d,7,"").damage==146 and d.hp==14)
c,d=pair();c.damageThisTurn=12;assert(hit(c,d,34,"2",1).damage==24 and d.hp==136)
d.battleLv={2,0,-4,3,0,1};assert(effects.getSpecialDamage(35,60,c,d)==180)
c,d=pair();c.hp=40;local drained=hit(c,d,1,"",40)
assert(c.hp==40+math.floor(drained.damage/2) and drained.gainHp==c.hp-40)
local oldHp=c.hp;local recoiled=hit(c,d,6,"4",40)
assert(c.hp==oldHp-math.floor(recoiled.damage/4))
group("actual effects: compound stages and bounds, paralysis, burn, fatigue, multi-hit, hold at 1, equal HP, counter, punishment, drain and recoil")
do
    local function duel()
        local a,b=pair()
        a.skills,b.skills={10006},{10001,10006}
        a.speed,b.speed=10,100
        local match=engine.createBattle(id,a,b)
        match.aiType=1
        return match
    end
    local duel1=duel()
    duel1.enemy.skillPP={0,1}
    local r=engine.executeTurn(duel1,10006)
    assert(r.firstAttack.userId==0 and r.firstAttack.skillId==10006 and duel1.enemy.skillPP[2]==0)
    r=engine.executeTurn(duel1,10006)
    assert(r.firstAttack.cannotAct and r.firstAttack.skillId==0 and r.firstAttack.reason=="no_pp")
    local duel2=duel()
    duel2.player.fatigue=1
    local prior=duel2.player.skillPP[1]
    assert(engine.executeTurn(duel2,10006).secondAttack.reason=="fatigue" and duel2.player.skillPP[1]==prior)
    local duel3=duel()
    duel3.player.hp=1;duel3.player.status[2]=1
    local burned=engine.executeTurn(duel3,10006)
    assert(burned.isOver and burned.winner==0 and not burned.firstAttack and duel3.player.skillPP[1]==prior)
    -- This known recoil move has 100 accuracy. Force a hit for deterministic tests.
    local move=require("game/seer_skills").get(10035)
    local save=move.mustHit
    move.mustHit=true
    for _,first in ipairs({true,false}) do
        local m=duel()
        m.player.hp=1;m.player.skills={10035};m.player.skillPP={5}
        m.player.speed=first and 200 or 1
        if not first then m.enemy.fatigue=1 end
        local ender=engine.executeTurn(m,10035)
        assert(ender.isOver and ender.winner==0 and m.player.hp==0 and m.enemy.hp>0)
        assert((not first or not ender.secondAttack) and m.player.skillPP[1]==4)
    end
    move.mustHit=save
    group("AI fallback with remaining PP, exhausted moves, fatigue, status KO, first/second recoil KO")
end
do
    Party.heal(p)
    practice()
    local m=u.battle
    m.enemy.skills={10001};m.enemy.skillPP={9};m.enemy.maxHp=200;m.enemy.hp=200
    m.enemy.speed=999;m.player.speed=1
    local skills=require("game/seer_skills")
    local one,two=skills.get(10001),skills.get(10006)
    local was1,was2=one.mustHit,two.mustHit
    one.mustHit,two.mustHit=true,true
    command(2405,10006)
    local packet=ok(2505,228)
    assert(word(packet,0)==0 and word(packet,98)==id and word(packet,4)==10001 and word(packet,102)==10006)
    assert(word(packet,20)==m.enemy.hp and m.enemy.hp<200 and word(packet,118)==m.player.hp)
    assert(word(packet,12)>0 and word(packet,110)>0 and packet:sub(197)==string.rep(string.char(0),32))
    m.player.hp=1
    local pp=m.player.skillPP[1]
    command(2405,10006)
    local final=ok(2505,228)
    assert(word(final,0)==0 and word(final,98)==id and word(final,102)==0 and word(final,118)==0)
    local reserve=assert(Party.find(u.pets,second))
    assert(m.player.skillPP[1]==pp and not replies[2506] and u.inFight and m.needSwitch)
    assert(p.hp==0 and (reserve.hp or 1)>0 and Party.lead(u)==p)
    group("two 98-byte actions, final HP for both sides and distinct empty player action after enemy KO")
    local coins,turn,hp,remaining=u.coins,m.turn,m.enemy.hp,m.enemy.skillPP[1]
    u.items["300001"]={count=3}
    u.items["300011"]={count=1}
    command(2405,10006);rejected(2405)
    command(2406,p.catchTime,300011,0);rejected(2406)
    command(2409,300001);rejected(2409)
    command(2407,p.catchTime);rejected(2407)
    command(2407,u.storagePets[1].catchTime);rejected(2407)
    assert(u.items["300001"].count==3 and u.items["300011"].count==1)
    assert(u.coins==coins and m.needSwitch and m.turn==turn and m.enemy.hp==hp)
    command(2407,second);ok(2407,56)
    assert(not m.needSwitch and not m.isOver and m.turn==turn and m.enemy.hp==hp)
    assert(m.enemy.skillPP[1]==remaining and m.player.catchTime==second and p.hp==0)
    command(2407,p.catchTime);rejected(2407)
    -- A successful replacement can win the same battle, but only once.
    m.enemy.hp=1;m.enemy.fatigue=1;m.player.speed=2000
    m.player.skills={10001};m.player.skillPP={5}
    command(2405,10001);ok(2505,228)
    assert(word(ok(2506,28),4)==id and not u.battle and u.coins>coins and p.hp==0)
    assert(word(ok(2508,80),8)==second and Party.lead(u)==p)
    local paid=u.coins
    command(2405,10001);assert(not replies[2508] and u.coins==paid)
    -- The next battle starts with an available fighter without changing
    -- the permanent lead. A banked pet is not a reserve.
    command(2411,13);local roster=ok(2503,308)
    assert(word(roster,32)==reserve.id and word(roster,84)==second)
    command(2404);ok(2504,108);assert(u.battle.player.catchTime==second)
    assert(Party.lead(u)==p)
    m=u.battle
    m.player.hp=1;m.player.status[2]=1
    command(2405,10001);ok(2505,228)
    assert(word(ok(2506,28),4)==0 and not u.battle and not u.inFight and u.coins==paid)
    assert(p.hp==0 and reserve.hp==0 and #u.storagePets>0)
    one.mustHit,two.mustHit=was1,was2
    group("KO: no premature payout, only live party can join, no item cost while choosing, next lead, last KO, single reward")
end
assert(writes>0)
print(string.format("[audit] COMPLETE %d groups, %d handler invocations, %d save callbacks",passed,steps,writes))
