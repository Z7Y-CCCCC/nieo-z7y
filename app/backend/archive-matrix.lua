-- Exhaustive *server* smoke tests. This does not run the original client's animations.
assert(os.getenv("NIEO_SEALED_ORIGINAL")=="1")
_G.fs=require("fs")
_G.conf={local_server_mode=true}
local json = require("json")
local report=print
print=function() end
require("./utils/buffer_extension")
local idx=json.parse(assert(fs.readFileSync("/state/catalogue.json")))
for _,name in ipairs({"seer_pets","seer_items","seer_skills","seer_skill_effects"}) do
    local m=require("./game/"..name)
    m.load()
    assert(m.loaded,name)
end
local pets=require("./game/seer_pets")
local moves=require("./game/seer_skills")
local battle=require("./game/seer_battle")
local rng=require("game/archive_rng")
local party=require("./game/archive_party")
local Reader=require("./utils/binary_reader")
local Writer=require("./utils/binary_writer")
local stats,failures,missing,without,counts={},{},{},{},{}
local function test(key,id,fn)
    local ok,err=pcall(fn)
    stats[key]=stats[key] or {pass=0,fail=0}
    if ok then stats[key].pass=stats[key].pass+1
    else
        stats[key].fail=stats[key].fail+1
        local why=tostring(err):gsub("^[^:]+:",""):sub(1,160)
        counts[why]=(counts[why] or 0)+1
        failures[#failures+1]={group=key,id=id,reason=why}
    end
end
local function finite(v) return type(v)=="number" and v==v and math.abs(v)<1000000000 end
local function valid(p)
    assert(finite(p.hp) and finite(p.maxHp) and p.maxHp>0 and p.hp>=0 and p.hp<=p.maxHp,"HP outside bounds")
    for _,k in ipairs({"attack","defence","spAtk","spDef","speed"}) do assert(finite(p[k]) and p[k]>0,k) end
end
math.randomseed(323)
local skillset={}
for _,id in ipairs(idx.skills) do if moves.get(id) then skillset[id]=true end end
local function who(id,level)
    local p=pets.getStats(id,level,31)
    local base=assert(pets.getData(id))
    p.id,p.level,p.type,p.name=id, level,base.type or 8,base.defName
    return p
end
-- Both PCs settle independently. Never rely on the global random stream,
-- local dates, table ordering, or similar local activity between turns.
local function trace(id,noise)
    local a,b=who(7,100),who(7,100)
    a.skills={id,10001};b.skills={10006,id}
    local p=battle.createBattle(1,a,b);p.friendly=true
    local result={}
    for turn=1,3 do
        if p.isOver then break end
        local x=turn==1 and p.player.skillPP[1]>0 and id or 10001
        local y=turn==2 and p.enemy.skillPP[2]>0 and id or 10006
        for _=1,noise do math.random() end
        local r=rng.with((id*313+turn*104729)%2147483646+1,battle.executeTurn,p,x,y)
        result[#result+1]={r.turn,r.winner or -1,r.isOver and 1 or 0,r.reason or -1}
        for _,key in ipairs({'firstAttack','secondAttack'}) do
            local v=r[key] or {}
            result[#result+1]={v.userId or -1,v.skillId or 0,v.damage or 0,v.gainHp or 0,v.atkTimes or 0,v.isCrit and 1 or 0}
        end
        for _,u in ipairs({p.player,p.enemy}) do
            valid(u)
            local row={u.hp,u.maxHp,u.skillPP[1],u.skillPP[2],u.fatigue or 0}
            for i=1,6 do row[#row+1]=u.battleLv[i] or 0 end
            for i=0,18 do row[#row+1]=u.status[i] or 0 end
            result[#result+1]=row
        end
    end
    return json.stringify(result)
end
for _,id in ipairs(idx.skills) do
    if skillset[id] then
        test("duelSync",id,function()
            assert(trace(id,0)==trace(id,17),"divergent friendly turns")
        end)
        test("skill",id,function()
            local b=battle.createBattle(99,who(7,100),who(13,100))
            local s={}
            for k,v in pairs(moves.get(id)) do s[k]=v end
            -- Exercise effects even for skills normally prone to missing.
            s.mustHit=true
            s.accuracy=100
            local r=battle.executeAttack(b.player,b.enemy,s,99,true)
            assert(r and finite(r.damage) and r.damage>=0 and finite(r.targetRemainHp),"invalid attack result")
            valid(b.player);valid(b.enemy)
            assert(r.skillId==id,"skill identity lost")
            -- Also evaluate the return trip through turn order, status,
            -- HP/PP consumption, fainting and the following turn.
            local a,d=who(7,80),who(13,100)
            a.skills={id,10006};d.skills={10001}
            local paired=battle.createBattle(99,a,d)
            for turn=1,3 do
                if paired.isOver then break end
                local turnResult=battle.executeTurn(paired,turn==1 and id or 10006)
                assert(turnResult and turnResult.turn==turn and paired.turn==turn,"turn progression")
                valid(paired.player);valid(paired.enemy)
                assert(type(paired.player.status)=="table" and type(paired.enemy.status)=="table","invalid status table")
                for _,who in ipairs({paired.player,paired.enemy}) do
                    for i,stage in pairs(who.battleLv) do
                        assert(i>=1 and i<=6 and finite(stage) and stage>=-6 and stage<=6,"stage outside bounds")
                    end
                end
            end
        end)
    end
end
local reg,replies={},{}
local user={}
local ctx={userId=99,getOrCreateUser=function()return user end,saveUserDB=function()end,
    sendResponse=function(bytes)
        assert(Reader.new(bytes):readUInt32BE()==#bytes)
        local cmd=Reader.new(bytes:sub(6,9)):readUInt32BE()
        local result=Reader.new(bytes:sub(14,17)):readUInt32BE()
        assert(result==0,"non-zero result: "..result)
        replies[cmd]=#bytes-17
    end}
local h={register=function(cmd,fn)reg[cmd]=fn end}
require("./handlers/fight_handlers").register(h)
require("./handlers/pet_handlers").register(h)
local function run(cmd,value,second)
    replies={}
    local body=Writer.new()
    if value then body:writeUInt32BE(value) end
    if second then body:writeUInt32BE(second) end
    ctx.body=body:toString()
    assert(reg[cmd](ctx))
end
for _,id in ipairs(idx.pets) do
    if pets.getData(id) then
        for _,lv in ipairs({1,50,100}) do
            test("species"..lv,id,function()
                local p=who(id,lv)
                valid(p)
                local own=party.moves(p)
                assert(#own>=1 and #own<=4)
                for _,v in ipairs(own) do
                    if not skillset[v.id] then missing[tostring(v.id)]=true end
                    assert(finite(v.pp) and v.pp>=0,"move PP")
                end
                local bp=who(7,100)
                bp.catchTime=1750020001;bp.dv=31;bp.skills={{id=10006,pp=35}}
                user={nick="Orbit",mapID=10,pets={bp},catchId=bp.catchTime,currentPetId=7,items={["300001"]={count=1}},
                      archiveRules={opponent=id,level=lv},coins=500,storagePets={}}
                run(2411,13)
                assert(replies[2503]==228 and user.currentBossId==id and user.currentBossLevel==lv,"challenge")
                run(2404)
                assert(replies[2504]==108 and user.battle.enemy.id==id and user.battle.enemy.level==lv,"start")
                valid(user.battle.player);valid(user.battle.enemy)
                local has=false
                for _,x in ipairs(user.battle.enemy.skills) do if x>0 and skillset[x] then has=true end end
                if not has then without[tostring(id)..":"..lv]=true end
                run(2405,10006)
                assert(replies[2505]==228,"unexpected attack layout")
                local turns=1
                while user.battle and turns<4 do
                    run(2405,10006)
                    turns=turns+1
                    assert(replies[2505]==228,"unexpected follow-up layout")
                end
                if user.battle then
                    valid(user.battle.player);valid(user.battle.enemy)
                    run(2410);assert(not user.battle and not user.inFight)
                end
                run(2411,13);run(2404);run(2409,300001)
                local caught=user.storagePets[1]
                assert(caught and caught.id==id and caught.level==lv and not user.items["300001"],"capture")
                run(2304,caught.catchTime,1);assert(#user.pets==2 and #user.storagePets==0,"transfer")
                run(2301,caught.catchTime);assert(replies[2301]==162,"profile")
            end)
        end
    end
end
local function keys(t)
    local result={}
    for k in pairs(t) do result[#result+1]=k end
    table.sort(result)
    return result
end
report(json.stringify({stats=stats,errors=counts,failures=failures,missingMoves=keys(missing),noNativeEnemyMoves=keys(without)}))
