-- This program mounts a tmpfs save and a synthetic role; it never opens a real account.
assert(os.getenv('NIEO_SEALED_ORIGINAL')=='1' and os.getenv('NIEO_FRIENDS')=='1')
_G.fs=require('fs');_G.conf={local_server_mode=true}
require('./utils/buffer_extension')
for _, n in ipairs({'seer_pets','seer_items','seer_skills','seer_skill_effects'}) do
    local db=require('./game/'..n);db.load();assert(db.loaded,n)
end
local R=require('./utils/binary_reader')
local W=require('./utils/binary_writer')
local json=require('json')
_G.Z7Y_JSON=json;_G.Z7Y_TIMER=require('timer')
local link=require('./game/archive_link')
local registry={}
local function reg(cmd,fn)registry[cmd]=fn end
require('./handlers/fight_handlers').register({register=reg})
require('./handlers/map_handlers').register({register=reg})
local function report(kind,m)
    io.stdout:write('Z7Y_QA ',json.stringify({t=kind,value=m}),'\n');io.stdout:flush()
end
local function u32(s,k)
    if #s<k+4 then return -1 end
    return R.new(s:sub(k+1,k+4)):readUInt32BE()
end
local side=tonumber(os.getenv('Z7Y_SIDE'))
local id=100000001
local role={nick=side==1 and 'Alpha' or 'Beta',color=side==1 and 13619151 or 9941327,currentPetId=side==1 and 7 or 4,catchId=123456,
     pets={{id=side==1 and 7 or 4,level=16,dv=25,catchTime=123456,hp=12,maxHp=48,skills={{id=10001,pp=15},{id=10006,pp=9}}}},
     coins=321,items={['300001']={count=4}},mapId=1}
local saves=0
local function send(raw)
    assert(u32(raw,0)==#raw)
    local n=u32(raw,5);local b=raw:sub(18)
    local v={cmd=n,size=#b,result=u32(raw,13)}
    if n==2001 then v.actor=u32(b,4)
    elseif n==2003 then v.count=u32(b,0)
    elseif n==2002 then v.actor=u32(b,0)
    elseif n==2101 then v.actor=u32(b,4);v.x=u32(b,8);v.y=u32(b,12)
    elseif n==2102 then v.actor=u32(b,0);v.msg=b:sub(29,28+u32(b,24))
    elseif n==2503 then v.first=u32(b,4);v.second=u32(b,116);v.petA=u32(b,32);v.petB=u32(b,144)
    elseif n==2504 then v.first=u32(b,4);v.second=u32(b,54);v.hp=u32(b,32);v.hp2=u32(b,82)
    elseif n==2505 then v.a=u32(b,0);v.b=u32(b,98);v.skillA=u32(b,4);v.skillB=u32(b,102);v.hpA=u32(b,20);v.hpB=u32(b,118)
    elseif n==2506 then v.why=u32(b,0);v.win=u32(b,4) end
    report('packet',v)
end
local ctx={userId=id,getOrCreateUser=function(i)assert(i==id,'phantom player');return role end,
    saveUserDB=function()saves=saves+1 end,sendResponse=send}
local tracker=require('./handlers/online_tracker')
tracker.playerLogin(id,nil);tracker.setClientData(id,{socket={write=function(self,raw)send(raw)end}})
local function command(n,words,more)
    local w=W.new()
    for _,x in ipairs(words or {}) do w:writeUInt32BE(x) end
    ctx.body=w:toString()..(more or '');ctx.cmdId=n
    assert(registry[n] and registry[n](ctx),'unhandled '..n)
end
local real=link.receive
function link.receive(m)
    if m.op=='qa' then
        if m.cmd then command(m.cmd,m.words,m.more)
        elseif m.now then link.tick(os.time()+m.now)
        elseif m.snapshot then
            report('save',{coins=role.coins,hp=role.pets[1].hp,pp=role.pets[1].skills[1].pp,saves=saves,mutated=role.battle~=nil or role.inFight==true})
        elseif m.stop then os.exit(0) end
        return
    end
    return real(m)
end
command(2001,{0,1,side==1 and 330 or 560,275})
report('boot',side)
