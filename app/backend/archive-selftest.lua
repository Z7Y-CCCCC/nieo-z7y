-- Offline protocol regression, no socket, account, save file or client required.
assert(os.getenv('NIEO_SEALED_ORIGINAL') == '1', 'run with verification/check-archive.sh')
_G.fs = require('fs')
_G.conf = {local_server_mode=true}
require('./utils/buffer_extension')
for _, name in ipairs({'seer_pets','seer_items','seer_skills','seer_skill_effects'}) do
    local db = require('./game/' .. name)
    db.load()
    assert(db.loaded, name)
end
local Party = require('./game/archive_party')
local Reader = require('./utils/binary_reader')
local Writer = require('./utils/binary_writer')
local commands, packets, saved = {}, {}, 0
local handlers = {register=function(id, fn) commands[id] = fn end}
require('./handlers/fight_handlers').register(handlers)
require('./handlers/pet_handlers').register(handlers)
local player = 100000001
local starter = {id=7, level=5, catchTime=1768449799, dv=25, nature=20,
    exp=0, maxHp=26, hp=26, skills={{id=10006,pp=35},{id=20004,pp=30}}}
local user = {nick='Orbit',currentPetId=7,catchId=starter.catchTime,pets={starter},
              mapID=10,coins=400,items={['300001']={count=2},['300011']={count=1}}}
local ctx = {
    userId=player, getOrCreateUser=function(id) assert(id == player); return user end,
    saveUserDB=function() saved = saved + 1 end,
    sendResponse=function(raw)
        local r = Reader.new(raw)
        assert(r:readUInt32BE() == #raw, 'packet length')
        local id = Reader.new(raw:sub(6,9)):readUInt32BE()
        local result = Reader.new(raw:sub(14,17)):readUInt32BE()
        packets[id] = {body=raw:sub(18), result=result}
    end
}
local function command(id, ...)
    packets = {}
    local w = Writer.new()
    for _, n in ipairs({...}) do w:writeUInt32BE(n) end
    ctx.body = w:toString()
    assert(commands[id](ctx), 'handler failed: ' .. id)
end
local function body(id, n)
    local msg = assert(packets[id], 'no reply: ' .. id)
    assert(msg.result == 0, 'unexpected result ' .. msg.result)
    assert(#msg.body == n, id .. ' expected ' .. n .. ' got ' .. #msg.body)
    return msg.body
end
local function word(raw, offset)
    return Reader.new(raw:sub(offset+1,offset+4)):readUInt32BE()
end
local function start()
    command(2411, 13)
    local team = body(2503, 68 + 80 * (#user.pets+1))
    assert(word(team,28) == #user.pets and word(team,32) == 7)
    assert(word(team,64 + 80*#user.pets) == 13)
    command(2441, 77)
    assert(word(body(2441,8),4) == 77)
    command(2404)
    local raw = body(2504,108)
    assert(word(raw,4) == player and word(raw,8) == 7 and word(raw,58) == 13)
end
math.randomseed(71)
command(2301,starter.catchTime)
local info = body(2301,162)
assert(word(info,20) == starter.dv and word(info,132) == starter.catchTime)
start()
for i=1,12 do
    command(2405,10006)
    local atk = body(2505,228)
    assert(atk:sub(197)==string.rep(string.char(0),32))
    assert(word(atk,0) == player or word(atk,98) == player)
    if packets[2506] then break end
end
assert(word(body(2506,28),4) == player)
assert(word(body(2508,80),8) == starter.catchTime)
assert(starter.exp == 3 and user.coins == 410 and starter.skills[1].pp < 35)
assert(not user.inFight and not user.battle)
local exp = starter.exp
command(2405,10006)
assert(starter.exp == exp and user.coins == 410, 'no duplicate rewards')
command(2306)
assert(starter.hp == starter.maxHp and starter.skills[1].pp == 35)
start()
command(2409,300001)
local caught = word(body(2409,8),0)
assert(caught > 0 and word(body(2506,28),0) == 6)
assert(#user.storagePets == 1 and user.items['300001'].count == 1)
command(2409,300001)
assert(packets[2409].result ~= 0 and #user.storagePets == 1 and user.items['300001'].count == 1)
command(2303)
assert(word(body(2303,20),8) == caught)
command(2304,caught,1)
assert(word(body(2304,174),12) == 13 and #user.pets == 2)
start()
command(2407,caught)
assert(user.battle.player.catchTime == caught)
command(2410)
assert(word(body(2506,28),0) == 1 and not user.inFight)
command(2304,caught,0)
assert(#user.pets == 1 and #user.storagePets == 1 and user.catchId == starter.catchTime)
local same = Party.capture(user,13,1)
assert(same.catchTime ~= caught and #user.storagePets == 2)
command(2303)
local bank = body(2303,36)
assert(word(bank,0)==2 and word(bank,4)==13 and word(bank,8)==caught)
assert(word(bank,20)==13 and word(bank,24)==same.catchTime)
do
    local savedBank = user.storagePets
    user.storagePets = {}
    for i=1,500 do user.storagePets[i]={id=i,catchTime=1680000000+i,skinID=0} end
    command(2303)
    local listing=body(2303,8004)
    assert(word(listing,0)==500)
    for i=1,500 do
        local off=4+(i-1)*16
        assert(word(listing,off)==i and word(listing,off+4)==1680000000+i)
    end
    assert(not Party.capture(user,13,1) and #user.storagePets==500)
    start()
    local count=user.items['300001'].count
    command(2409,300001)
    assert(packets[2409].result~=0 and user.inFight and not packets[2506])
    assert(user.items['300001'].count==count and #user.storagePets==500)
    command(2410);body(2506,28)
    -- Old oversized banks: no loss, allow retrieval but no new deposit at 500.
    local extra=savedBank[1]
    user.storagePets[501]=extra
    command(2304,extra.catchTime,1)
    assert(word(body(2304,174),8)==1 and #user.storagePets==500 and user.pets[2]==extra)
    command(2304,extra.catchTime,0)
    assert(word(body(2304,174),8)==1 and #user.storagePets==500 and user.pets[2]==extra)
    table.remove(user.storagePets)
    command(2304,extra.catchTime,0)
    assert(word(body(2304,12),8)==0 and user.storagePets[500]==extra and #user.pets==1)
    user.storagePets=savedBank
end
print('[ok] storage: 500 slots, full-bank catch and deposit guards, no capsule lost, legacy withdrawal')
require('./game/archive_wild').push(ctx, false)
assert(word(body(2004,72),0) == 10 and word(body(2004,72),12) == 0)
command(2408,1)
assert(user.currentBossId == 10 and user.currentBossLevel == 2)
assert(word(body(2503,228),144) == 10)
command(2408,8)
assert(packets[2408].result ~= 0)
local old = starter.level
Party.gain(starter,187)
assert(starter.level > old and starter.hp <= starter.maxHp)
assert(saved > 0)
print('[ok] archive: roster, loading, attacks, reward, heal, catch, storage, switch, escape, level, duplicate guards')
require('./archive-audit')
