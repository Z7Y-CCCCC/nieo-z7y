-- One invited friend. Only typed game events cross the room boundary; neither
-- login IDs nor the save/credentials go to a peer. Nothing here writes a save.
if _G.Z7Y_LINK then return _G.Z7Y_LINK end
local L={enabled=os.getenv('NIEO_FRIENDS')=='1' and _G.Z7Y_JSON~=nil,side=0,here=0,sequence=0}
local W=require('utils/binary_writer')
local Reader=require('utils/binary_reader')
local response=require('utils/response_builder').build
local Party=require('game/archive_party')
local Assets=require('game/archive_assets')
local Pets=require('game/seer_pets')
local Skills=require('game/seer_skills')
local Battle=require('game/seer_battle')
local rng=require('game/archive_rng')
local json=_G.Z7Y_JSON
local function int(n,lo,hi)
    return type(n)=='number' and n>=lo and n<=hi and n==math.floor(n)
end
local function text(s,size)
    if type(s)~='string' then return '' end
    s=s:gsub('[%z\1-\31\127<>]',''):sub(1,size)
    local last=s:match('([\194-\244][\128-\191]*)$')
    if last then
        local n=last:byte()<224 and 2 or (last:byte()<240 and 3 or 4)
        if #last<n then s=s:sub(1,#s-#last) end
    end
    return s
end
local function clamp(n,default,limit)return int(n,0,limit) and n or default end
local function emit(to,data)
    if L.enabled then
        local ok,raw=pcall(json.stringify,{to=to,data=data})
        if ok and #raw<=4096 then io.stdout:write('Z7Y_EVENT ',raw,'\n');io.stdout:flush() end
    end
end
local function ui(e)emit('ui',e)end
local function wire(e)if L.side~=0 then emit('peer',e) end end
local function notice(s)ui({t='notice',text=s})end
local function peerId()
    return L.ctx and L.ctx.userId==710000002 and 710000003 or 710000002
end
local function body(n)return W.new():writeUInt32BE(n):toString() end
local function send(c,payload,id,err)
    if L.ctx then L.ctx.sendResponse(response(c,id or L.ctx.userId,err or 0,payload or '')) end
end
local function same()
    return L.side~=0 and L.here>0 and L.remote and L.remote.mapId==L.here and L.ctx~=nil
end
local function fullname()
    local nick=text(L.user and (L.user.nick or L.user.nickname),15)
    return nick~='' and nick or '赛尔'
end
local function pack(p)
    if not p or not Assets.pets[p.id] or not int(p.level,1,100) then return end
    local m={}
    for _,s in ipairs(Party.moves(p,true)) do
        if Skills.get(s.id) and Assets.moves[s.id] then m[#m+1]=s.id end
    end
    if #m==0 then return end
    return {id=p.id,level=p.level,moves=m}
end
local function pet(w)
    if type(w)~='table' or not int(w.id,1,9999) or not Assets.pets[w.id] or not int(w.level,1,100)
        or type(w.moves)~='table' or #w.moves<1 or #w.moves>4 then return end
    local data=Pets.getData(w.id)
    if not data then return end
    local seen,ids={},{}
    for i,id in ipairs(w.moves) do
        if not int(id,1,99999) or not Assets.moves[id] or not Skills.get(id) or seen[id] then return end
        ids[i],seen[id]=id,true
    end
    local stats=Pets.getStats(w.id,w.level,31,nil)
    stats.id,stats.name,stats.level,stats.skills,stats.type=w.id,data.defName,w.level,ids,data.type or 8
    stats.hp=stats.maxHp
    return stats
end
local function unitView(u,moves)
    if not u then return nil end
    local v={id=u.id,name=u.name,level=u.level,hp=u.hp,max=u.maxHp}
    if moves then
        v.moves={}
        for i,id in ipairs(u.skills) do
            local s=Skills.get(id)
            v.moves[i]={id=id,name=s.name,pp=u.skillPP[i],power=s.power or 0}
        end
    end
    return v
end
local function units(d)
    if L.side==1 then return d.battle.player,d.battle.enemy end
    return d.battle.enemy,d.battle.player
end
local function state()
    if not L.enabled then return end
    local d=L.duel
    local v={t='state',map=L.here,nick=L.user and fullname() or '',same=same() and true or false,
        side=L.side,other=L.remote and L.remote.nick or '',otherMap=L.remote and L.remote.mapId or 0,
        phase=d and d.phase or 'idle',result=L.result or '',round=0}
    if d and d.battle then
        local me,foe=units(d)
        v.me=unitView(me,true);v.foe=unitView(foe,false)
        v.round=d.battle.turn+1;v.locked=d.mine~=nil
    elseif L.user then
        local lead=Party.lead(L.user)
        if lead then v.me=unitView(pet(pack(lead)),false) end
        if d and d.theirPet then v.foe=unitView(pet(d.theirPet),false) end
    end
    ui(v)
end
local function speech(id,nick,msg)
    local w=W.new():writeUInt32BE(id):writeStringFixed(nick,16):writeUInt32BE(0):writeUInt32BE(#msg):writeBytes(msg)
    send(2102,w:toString(),id)
end
local function removePeer()
    if L.visible and L.ctx then send(2002,body(peerId()),peerId()) end
    L.visible=false
end
local function showPeer()
    if not same() then removePeer();return end
    local id=peerId()
    if not L.visible then send(2001,L.people(id,L.remote),id) end
    L.visible=true
    local w=W.new():writeUInt32BE(2):writeBytes(L.people(L.ctx.userId,L.user)):writeBytes(L.people(id,L.remote))
    send(2003,w:toString())
end
local function visit()
    if L.side==0 then return end
    if not L.user or L.here==0 then wire({t='visit',map=0});return end
    local u=L.user
    wire({t='visit',map=L.here,nick=fullname(),color=clamp(u.color,0x66ccff,0xffffff),
          x=clamp(u.x,360,1279),y=clamp(u.y,275,799)})
end
local function finish(msg,winner,reason,signal)
    local d=L.duel
    if not d then return end
    if signal then wire({t='end',id=d.id,kind=signal}) end
    if d.battle and L.ctx then
        local win=winner==L.side and L.ctx.userId or (winner and winner~=0 and peerId() or 0)
        send(2506,body(reason or 0)..body(win)..string.rep('\0',20))
    end
    L.duel=nil;L.result=msg;state()
end
local function leave()
    if L.duel then finish('已离开地图，切磋取消',0,3,'cancel') end
    removePeer();L.here=0;L.user=nil;L.ctx=nil;L.pve=false
    if L.side~=0 then visit() end
    state()
end
function L.enter(ctx,user,map)
    if not L.enabled then return end
    if L.ctx and (map~=L.here or L.ctx.userId~=ctx.userId) then leave() end
    if not int(map,1,9999) or map==515 or not Assets.maps[map] then return end
    L.ctx,L.user,L.here=ctx,user,map
    if L.side~=0 then visit();showPeer() end
    state()
end
function L.leave()if L.enabled then leave() end end
function L.extra(w)
    if same() then w:writeBytes(L.people(peerId(),L.remote));return true end
end
function L.onMap()return same() and true or false end
function L.profile(id)
    if L.enabled and id==peerId() then return L.remote or {nick='好友',mapId=0} end
end
function L.walk(x,y)
    if L.side~=0 and L.here>0 and int(x,0,1279) and int(y,0,799) then wire({t='walk',map=L.here,x=x,y=y}) end
end
function L.chat(msg,show)
    if not same() then return end
    msg=text(msg,120)
    if msg=='' then return end
    if show then speech(L.ctx.userId,fullname(),msg) end
    ui({t='chat',who='me',text=msg});wire({t='say',map=L.here,text=msg})
end

-- Both copies use the same host-first combat state. Exchanged messages carry
-- approved species and skill IDs, NOT damage, win flags, item counts or saves.
local function validAction(u,id)
    for i,s in ipairs(u.skills) do if s==id and u.skillPP[i]>0 then return true end end
    return false
end
local function aliveMoves(u)
    for _,n in ipairs(u.skillPP) do if n>0 then return true end end
end
local function engage(d)
    local my,other=pet(d.myPet),pet(d.theirPet)
    if not my or not other or not same() or L.user.inFight or L.pve then return finish('无法开始切磋',0,3,'cancel') end
    local lead=Party.lead(L.user)
    if not lead or lead.id~=my.id then return finish('首发已改变，请重新邀请',0,3,'cancel') end
    my.catchTime=lead.catchTime or 1;other.catchTime=2
    local host,guest=my,other
    if L.side==2 then host,guest=other,my end
    d.battle=Battle.createBattle(1,host,guest);d.battle.friendly=true
    d.phase='loading';d.at=os.time()
    local w=W.new():writeUInt32BE(2)
    local function add(id,nick,p)
        local spells={}
        for i,n in ipairs(p.skills) do spells[i]={id=n,pp=Skills.get(n).pp or 30} end
        w:writeBytes(L.rules.person(id,nick)):writeUInt32BE(1)
        w:writeBytes(L.rules.simple(p.id,p.level,p.hp,p.maxHp,p.catchTime,spells,301)):writeUInt32BE(0)
    end
    add(L.ctx.userId,fullname(),my);add(peerId(),L.remote.nick,other)
    assert(w:getLength()==228)
    send(2503,w:toString());state()
end
local function beginRound(d)
    if not d.ownReady or not d.peerReady or d.phase~='loading' then return end
    d.phase='turn';d.at=os.time()
    local me,foe=units(d)
    local w=W.new():writeUInt32BE(0)
    for _,a in ipairs({{L.ctx.userId,me},{peerId(),foe}}) do
        local u=a[2]
        w:writeBytes(L.rules.fighter(a[1],u.id,u.catchTime,u.hp,u.maxHp,u.level,0))
    end
    w:writeUInt32BE(0)
    send(2504,w:toString());state()
end
local function resolve(d)
    if not d.mine or not d.other then return end
    local b=d.battle
    local first,second=d.mine,d.other
    if L.side==2 then first,second=second,first end
    local n=b.turn+1
    local seed=(d.id+n*104729+first*373+second*101)%2147483646+1
    local res=rng.with(seed,Battle.executeTurn,b,first,second)
    local w=W.new()
    local function record(atk,side)
        local u=side==1 and b.player or b.enemy
        atk=atk or {skillId=0,atkTimes=0}
        w:writeBytes(L.rules.action(side==L.side and L.ctx.userId or peerId(),atk.skillId,
            atk.atkTimes,atk.damage,atk.gainHp,u.hp,u.maxHp,(atk.missed or atk.blocked) and 1 or 0,
            0,u.status,u.battleLv,u.type))
    end
    local starter=(res.firstAttack and res.firstAttack.userId==0) and 2 or 1
    record(res.firstAttack,starter);record(res.secondAttack,3-starter)
    w:writeBytes(string.rep('\0',32));assert(w:getLength()==228)
    send(2505,w:toString())
    local me,foe=units(d)
    ui({t='turn',n=n,mine=d.mine,other=d.other,hp=me.hp,enemy=foe.hp})
    d.mine,d.other=nil,nil;d.at=os.time()
    if res.isOver or n>=50 or not aliveMoves(b.player) or not aliveMoves(b.enemy) then
        local winner=(res.winner==1 and 1 or (res.winner==0 and 2 or 0))
        local msg=winner==0 and '切磋平局' or (winner==L.side and '切磋胜利' or '切磋落败')
        return finish(msg,winner,winner==0 and 3 or 0)
    end
    state()
end
local function choose(id,ctx)
    local d=L.duel
    if not d or d.phase~='turn' or d.mine or not validAction(units(d),id) then
        if ctx then send(2405,'',nil,5001) end
        return
    end
    d.mine=id
    send(2405,'')
    wire({t='move',id=d.id,n=d.battle.turn+1,skill=id})
    state();resolve(d)
end
local function canDuel()
    return same() and L.rules and not L.pve and not L.user.inFight and not L.user.battle and pack(Party.lead(L.user))
end
local function ask()
    local p=canDuel()
    if not p or L.duel then return notice('请在同一公共地图、非战斗状态发起切磋。') end
    L.sequence=(L.sequence+1)%997
    local id=(os.time()%1000000)*2000+L.sequence*2+L.side
    L.result=nil;L.duel={id=id,phase='sent',at=os.time(),myPet=p}
    wire({t='ask',id=id,map=L.here,pet=p});state()
end
local function command(m)
    if m.op=='status' then return state() end
    if m.op=='chat' then return L.chat(m.text,true) end
    if m.op=='invite' then return ask() end
    local d=L.duel
    if not d then return end
    if m.op=='accept' and d.phase=='invited' then
        d.myPet=canDuel()
        if not d.myPet then return finish('请先结束当前战斗',0,3,'decline') end
        wire({t='accept',id=d.id,pet=d.myPet});engage(d)
    elseif m.op=='cancel' or m.op=='decline' then
        if d.battle then return finish('已认输',3-L.side,1,'quit') end
        finish('邀请已取消',0,3,'decline')
    elseif m.op=='skill' and d.phase=='turn' and m.n==d.battle.turn+1 then choose(m.skill) end
end
local function peer(m)
    if type(m)~='table' or L.side==0 then return end
    if m.t=='visit' then
        if m.map==0 then
            removePeer();L.remote=nil
            if L.duel then finish('好友离开了地图',0,3) end
            return state()
        end
        if not int(m.map,1,9999) or not Assets.maps[m.map] or m.map==515 then return end
        local nick=text(m.nick,15)
        if nick=='' then return end
        if L.duel and m.map~=L.here then finish('好友切换了地图',0,3) end
        local firstVisit=not L.remote
        L.remote={mapId=m.map,nick=nick,x=clamp(m.x,360,1279),y=clamp(m.y,275,799),
                  color=clamp(m.color,0x66ccff,0xffffff)}
        if firstVisit and L.here>0 then visit() end
        showPeer();return state()
    end
    if m.t=='walk' and L.remote and m.map==L.remote.mapId and int(m.x,0,1279) and int(m.y,0,799) then
        L.remote.x,L.remote.y=m.x,m.y
        if same() then send(2101,body(0)..body(peerId())..body(m.x)..body(m.y)..body(0),peerId()) end
        return
    end
    if not same() then return end
    if m.t=='say' and m.map==L.here then
        local msg=text(m.text,120)
        if msg~='' then speech(peerId(),L.remote.nick,msg);ui({t='chat',who='other',text=msg}) end
        return
    end
    if not int(m.id,1,2100000000) then return end
    local d=L.duel
    if m.t=='ask' and m.map==L.here and pet(m.pet) then
        if d and d.id==m.id then return end
        if d and d.phase=='sent' and L.side==2 then finish('以房主邀请为准',0,3);d=nil end
        if d or not canDuel() then return wire({t='end',id=m.id,kind='busy'}) end
        L.result=nil;L.duel={id=m.id,phase='invited',at=os.time(),theirPet=m.pet}
        speech(peerId(),L.remote.nick,'邀请你切磋，按 F6 查看')
        return state()
    end
    if not d or m.id~=d.id then return end
    if m.t=='end' then
        if m.kind=='quit' and d.battle then return finish('好友认输，切磋胜利',L.side,1) end
        return finish(m.kind=='busy' and '对方正忙' or '对方已取消切磋',0,3)
    end
    if m.t=='accept' and d.phase=='sent' and pet(m.pet) then d.theirPet=m.pet;return engage(d) end
    if m.t=='ready' and d.phase=='loading' then d.peerReady=true;return beginRound(d) end
    if m.t=='move' and d.phase=='turn' and not d.other and m.n==d.battle.turn+1 then
        local _,foe=units(d)
        if validAction(foe,m.skill) then d.other=m.skill;resolve(d) end
    end
end
function L.receive(m)
    if type(m)~='table' or not L.enabled then return end
    if m.op=='join' or m.op=='disconnect' then
        if L.duel then finish('连接已结束，本次切磋不计胜负',0,3) end
        removePeer();L.remote=nil;L.side=0
        if m.op=='join' and (m.side==1 or m.side==2) then L.side=m.side;L.result=nil;visit() end
        return state()
    elseif m.op=='peer' then return peer(m.data) end
    return command(m)
end
function L.tick(now)
    local d=L.duel
    if d and now-d.at>(d.phase=='turn' and 120 or 60) then finish('等待超时，切磋已取消',0,3,'timeout') end
end
function L.native(cmd,ctx)
    if not L.enabled or not L.ctx or ctx.userId~=L.ctx.userId then return false end
    local d=L.duel
    if cmd==2401 then
        if same() and #ctx.body>=4 and Reader.new(ctx.body):readUInt32BE()==peerId() then
            send(2401,'');ask()
        else send(2401,'',nil,5001) end
        return true
    end
    if cmd==2402 or cmd==2403 then
        send(cmd,'')
        if d and not d.battle then
            if cmd==2402 then command({op='cancel'}) else notice('请在好友房间确认邀请。') end
        end
        return true
    end
    if not d or not d.battle then
        if cmd==2408 or cmd==2411 then
            if d then finish('已进入单人战斗',0,3,'cancel') end
        end
        return false
    end
    if cmd==2404 then d.ownReady=true;beginRound(d);wire({t='ready',id=d.id})
    elseif cmd==2405 then choose(#ctx.body>=4 and Reader.new(ctx.body):readUInt32BE() or -1,ctx)
    elseif cmd==2410 then send(2410,body(ctx.userId));command({op='cancel'})
    else send(cmd,'',nil,5001) end
    return true
end
function L.bind(rules)L.rules=rules end
function L.start(people)
    L.people=people
    if not L.enabled or L.booted then return end
    L.booted=true
    local process=_G.process
    local buf=''
    process.stdin:on('data',function(chunk)
        buf=buf..tostring(chunk)
        while true do
            local i=buf:find('\n',1,true)
            if not i then break end
            local line=buf:sub(1,i-1);buf=buf:sub(i+1)
            if #line<=4096 then
                local ok=pcall(function()L.receive(json.parse(line))end)
                if not ok then
                    if L.duel then finish('同步异常，切磋已取消',0,3,'cancel') end
                    notice('联机事件未能处理。')
                end
            end
        end
        if #buf>4096 then buf='' end
    end)
    process.stdin:resume()
    _G.Z7Y_TIMER.setInterval(2000,function()L.tick(os.time())end)
    ui({t='ready'})
end
_G.Z7Y_LINK=L
return L
