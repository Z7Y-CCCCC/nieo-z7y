-- State-only QA: fresh, in-memory characters. No old service simulation or player I/O.
assert(os.getenv("NIEO_SEALED_ORIGINAL")=="1")
local report=print
print=function() end
_G.fs=require("fs")
_G.conf={local_server_mode=true}
local json=require("json")
require("./utils/buffer_extension")
for _,n in ipairs({"seer_pets","seer_items","seer_skills","seer_skill_effects"}) do
    local db=require("./game/"..n)
    db.load();assert(db.loaded)
end
local W=require("./utils/binary_writer")
local R=require("./utils/binary_reader")
local story=require("./handlers/task_handlers")
local conf=require("./data/seer_task_config")
local games=require("./handlers/game_handlers")
local rows=json.parse(fs.readFileSync("/state/content.json")).entries
local handlers={}
local register={register=function(n,f)assert(not handlers[n]);handlers[n]=f end}
story.register(register);games.register(register)
local role,reply,calls,writes=nil,nil,0,0
local function reset()
    role={nick="Orbit",pets={},items={},coins=127,expPool=0,storagePets={},taskList={}}
end
local function reload()role=json.parse(json.stringify(role))end
local function word(b,i)return R.new(b:sub(i+1,i+4)):readUInt32BE()end
local function pack(n)return W.new():writeUInt32BE(n):toString()end
local ctx={userId=100000001,
    getOrCreateUser=function(uid)assert(uid==100000001);return role end,
    saveUserDB=function()writes=writes+1 end,
    sendResponse=function(bytes)
        assert(not reply and word(bytes,0)==#bytes and word(bytes,13)==0)
        reply={cmd=word(bytes,5),body=bytes:sub(18)}
    end}
local function run(n,body)
    reply=nil;ctx.body=body or "";ctx.cmdId=n
    assert(handlers[n](ctx) and reply and reply.cmd==n,"reply "..n)
    calls=calls+1
    return reply.body
end
local results,seen,configured,generic={}, {}, 0,0
for _,r in ipairs(rows) do
    local id=tonumber(r.key:match("^task%-(%d+)$"))
    if id then
        assert(not seen[id]);seen[id]=true
        local cfg=conf.get(id)
        assert(r.configured==(cfg~=nil),"config "..id)
        if cfg then configured=configured+1 else generic=generic+1 end
        reset()
        local key=tostring(id)
        assert(run(2201,pack(id))==pack(id));reload()
        assert(role.taskList[key]==1)
        local expected=pack(id)..pack(1)
        for i=0,4 do
            local value=19*id+17*i+1
            assert(run(2204,pack(id)..string.char(i)..pack(value))=="")
            expected=expected..pack(value)
        end
        reload()
        assert(run(2203,pack(id))==expected,"buffer roundtrip "..key)
        local peer=id==94 and 123 or 94
        assert(run(2203,pack(peer))==pack(peer)..pack(1)..string.rep("\0",20),"cross task")
        local body=run(2202,pack(id)..pack(2));reload()
        assert(word(body,0)==id and role.taskList[key]==3)
        local n=word(body,12)
        assert(#body==16+n*8)
        if id==85 then assert(n==8 and role.items["100027"].count==1 and role.items["300650"].count==3)
        elseif id==86 then assert(n==0 and word(body,4)==7 and #role.pets==1 and role.pets[1].id==7)
        elseif id==87 then assert(n==2 and role.items["300001"].count==5 and role.items["300011"].count==3)
        elseif id==88 then assert(n==3 and role.coins==50127)
        else assert(body==pack(id)..string.rep("\0",12) and role.coins==127 and not next(role.items) and #role.pets==0) end
        local before=json.stringify(role)
        assert(run(2201,pack(id))==pack(id))
        assert(run(2202,pack(id)..pack(2))==pack(id)..string.rep("\0",12))
        assert(json.stringify(role)==before,"duplicate completion "..key)
        results[#results+1]={id=id,configured=cfg~=nil,rewardRows=n,pet=word(body,4),coinChange=role.coins-127}
    end
end
assert(#results==88 and configured==5 and generic==83)
for choice,id in ipairs({1,7,4}) do
    reset();run(2201,pack(86))
    local body=run(2202,pack(86)..pack(choice));reload()
    assert(word(body,4)==id and #role.pets==1 and role.pets[1].id==id)
    run(2202,pack(86)..pack(1));assert(#role.pets==1)
end
reset();assert(story.prepareLocalStart(role));reload()
assert(not story.prepareLocalStart(role) and #role.pets==1 and role.coins==50127)
for n=85,88 do assert(role.taskList[tostring(n)]==3) end

-- Actual HTTP/Flash entrypoints are not guessed. Check only the common game
-- handlers, verifying their current no-score/no-award behaviour, not gameplay.
local limits={}
for _,pair in ipairs({{5001,4},{5002,4},{5003,0},{5052,8},{3201,4},{2442,4},{2444,4},{2445,4},{2446,4},{2234,8}}) do
    local n,len=unpack(pair)
    local w,before=writes,json.stringify(role)
    for _,body in ipairs({pack(1),pack(2)..pack(50),pack(3)..pack(300)}) do
        assert(run(n,body)==string.rep("\0",len))
        assert(w==writes and json.stringify(role)==before,"game changed state "..n)
    end
    limits[#limits+1]={cmd=n,bytes=len}
end
-- Exercise every local calendar day including leap day and year boundaries.
-- Inject timestamps into this disposable Lua process only, not the host clock.
reset()
local clock=os.time
local checks,monthFlags,prevYear=0,{},0
for day=0,731 do
    local ts=1704038400+day*86400 -- 2024-01-01 00:00 UTC+8
    os.time=function()return ts end
    local date=os.date("!*t",ts+8*3600)
    if date.year~=prevYear then monthFlags={};prevYear=date.year end
    local key=date.month
    monthFlags[key]=(monthFlags[key] or 0)+2^(date.day-1)
    local n=writes
    run(9297);reload()
    os.time=function()return ts+86399 end
    run(9297)
    assert(writes==n+1 and role.expPool==(day+1)*1000,"duplicate check-in")
    local calendar=run(9298)
    assert(#calendar==48)
    for mo=1,12 do assert(word(calendar,4*(mo-1))==(monthFlags[mo] or 0),"month view data") end
    checks=checks+1
end
os.time=clock
report(json.stringify({tasks=results,calls=calls,calendarDays=checks,configured=configured,generic=generic,starterChoices=3,limited=limits}))
