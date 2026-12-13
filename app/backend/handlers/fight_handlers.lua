-- 战斗相关命令处理器
-- 包括: 挑战BOSS、准备战斗、使用技能、捕捉精灵等
-- Protocol Version: 2026-01-20 (Refactored using BinaryWriter/Reader/ResponseBuilder)

local BinaryWriter = require('utils/binary_writer')
local BinaryReader = require('utils/binary_reader')
local ResponseBuilder = require('utils/response_builder')
local Elements = require('game/seer_elements')
local SeerPets = require('game/seer_pets')
local SeerSkills = require('game/seer_skills')
local SeerBattle = require('game/seer_battle')

local Party = require('game/archive_party')
local archive = os.getenv('NIEO_SEALED_ORIGINAL') == '1'
local FightHandlers = {}
local Link=require('game/archive_link')

-- Only use a saved pet owned by this local character. The old format used
-- string species IDs, while the November archive has an array of captures.
local function reservePet(user, active)
    for i,p in ipairs(user.pets or {}) do
        if i<=6 and p.catchTime and p.catchTime~=active and (p.hp or 1)>0 then return p end
    end
end

local function currentPet(user, petId)
    if archive then
        local lead = Party.lead(user)
        if lead and (lead.hp or 1)<=0 then return reservePet(user,lead.catchTime) or lead end
        return lead
    end
    return user.pets and user.pets[tostring(petId)]
end

local function loadMoves(p, id, level)
    return Party.moves(p or {id=id, level=level})
end

-- ==================== Protocol Helpers ====================

-- 构建 FightPetInfo (CMD 2504)
-- 对应: com.robot.core.info.fightInfo.FightPetInfo
-- userID(4)+petID(4)+petName(16)+catchTime(4)+hp(4)+maxHP(4)+lv(4)+catchable(4)+battleLv(6)
local function buildFightPetInfo(userId, petId, catchTime, hp, maxHp, level, catchable)
    local writer = BinaryWriter.new()
    writer:writeUInt32BE(userId)
    writer:writeUInt32BE(petId)
    writer:writeStringFixed("", 16) -- petName (empty implies default?)
    writer:writeUInt32BE(catchTime)
    writer:writeUInt32BE(hp)
    writer:writeUInt32BE(maxHp)
    writer:writeUInt32BE(level)
    writer:writeUInt32BE(catchable)       -- 0 or 1
    writer:writeBytes(string.rep("\0", 6)) -- battleLv (6 bytes)
    return writer:toString()
end

-- 构建 AttackValue (CMD 2505)
-- 对应: com.robot.core.info.fightInfo.attack.AttackValue
-- 严格各参数顺序:
-- userID(4), skillID(4), atkTimes(4), lostHP(4), gainHP(4-int), remainHp(4-int), maxHp(4), state(4)
-- skillCount(4) + skills...
-- isCrit(4), status(20), battleLv(6), maxShield(4), curShield(4), petType(4)
local function buildAttackValue(userId, skillId, atkTimes, lostHP, gainHP, remainHp, maxHp, state, isCrit, status, battleLv, petType)
    local writer = BinaryWriter.new()
    writer:writeUInt32BE(userId)
    writer:writeUInt32BE(skillId or 0)
    writer:writeUInt32BE(atkTimes or 1)
    writer:writeUInt32BE(lostHP or 0)
    writer:writeInt32BE(gainHP or 0)     -- Int
    writer:writeInt32BE(remainHp or 0)   -- Int
    writer:writeUInt32BE(maxHp or 0)
    writer:writeUInt32BE(state or 0)
    
    writer:writeUInt32BE(0) -- skillListCount (PetSkillInfo list) - Currently empty
    -- If we needed to write skills: loop { id(4), pp(4) }
    
    writer:writeUInt32BE(isCrit or 0)
    
    -- Status (20 bytes)
    local stC = 0
    if status then
        for i = 0, 19 do
            writer:writeUInt8(status[i] or 0)
            stC = stC + 1
        end
    end
    if stC < 20 then writer:writeBytes(string.rep("\0", 20 - stC)) end
    
    -- BattleLv (6 bytes)
    local blC = 0
    if battleLv then
        for i = 1, 6 do
            writer:writeInt8(battleLv[i] or 0) -- Signed byte!
            blC = blC + 1
        end
    end
    if blC < 6 then writer:writeBytes(string.rep("\0", 6 - blC)) end
    
    writer:writeUInt32BE(0)           -- maxShield
    writer:writeUInt32BE(0)           -- curShield
    writer:writeUInt32BE(archive and 0 or (petType or 0)) -- no temporary element override
    -- The two attack records in the November client need the extra space
    -- between them even when no local secondary effect is present.
    if archive then writer:writeBytes(string.rep("\0", 20)) end
    
    return writer:toString()
end

-- 构建 NoteReadyToFightInfo (CMD 2503) 相关
local function buildFighetUserInfo(userId, nick)
    local writer = BinaryWriter.new()
    writer:writeUInt32BE(userId or 0)
    writer:writeStringFixed(nick or "Seer", 16)
    if archive then writer:writeUInt32BE(0) end
    return writer:toString()
end

local function buildSimplePetInfo(petId, level, hp, maxHp, catchTime, skills, catchMap)
    local writer = BinaryWriter.new()
    writer:writeUInt32BE(petId)
    writer:writeUInt32BE(level)
    writer:writeUInt32BE(hp)
    writer:writeUInt32BE(maxHp)
    
    -- Skills: valid count but writing 4 slots
    local validCnt = 0
    local skillList = {}
    if skills then
        for _, s in ipairs(skills) do
            if s and s.id > 0 then 
                validCnt = validCnt + 1 
                table.insert(skillList, s)
            end
        end
    end
    writer:writeUInt32BE(validCnt) -- skillNum
    
    for i = 1, 4 do
        local s = skillList[i] or {id=0, pp=0}
        writer:writeUInt32BE(s.id)
        writer:writeUInt32BE(s.pp)
    end
    
    writer:writeUInt32BE(catchTime)
    writer:writeUInt32BE(catchMap or 301)
    writer:writeUInt32BE(0) -- catchRect
    writer:writeUInt32BE(level) -- catchLevel
    writer:writeUInt32BE(0) -- skinID
    if archive then writer:writeUInt32BE(0):writeUInt32BE(0) end
    
    return writer:toString()
end

-- ==================== 命令处理器 ====================

local NOVICE_BOSS_ID = 13 -- 比比鼠
-- In the original 336 simulation room 2411 carries a projection index,
-- NOT a species ID. These three pairs were observed at the labelled stations.
-- Unidentified projections must not silently turn into unrelated wild pets.
local ROOM_336 = {[0]=47, [1]=70, [2]=216}
-- A numbered field challenge is local to its map. Only add pairs confirmed
-- by the original scene/prompt and a matching four-byte 2411 request.
-- Never interpret a grass encounter (2408) as one of these challenges.
local FIELD_BOSSES = {
    [17] = {[0]=42}, -- 火山星山洞深处，里奥斯
    [22] = {[0]=34}, -- 海洋星海底，钢牙鲨
}

local function practiceLevel(level)
    if type(level) ~= "number" or not (level >= 1 and level <= 100) or level ~= math.floor(level) then return 1 end
    return level
end

local function offlineRules(user)
    if archive and type(user.archiveRules) == "table" then return user.archiveRules end
    return {}
end

local function multiplier(value)
    return math.max(1, math.min(100, math.floor(tonumber(value) or 1)))
end

local function recoverAfter(user)
    if offlineRules(user).healAfter == true then
        for _, member in ipairs(user.pets or {}) do Party.heal(member) end
    end
end

-- CMD 2411: CHALLENGE_BOSS (挑战BOSS)
local function handleChallengeBoss(ctx, encounter)
    local reader = BinaryReader.new(ctx.body)
    local bossId = 0
    if reader:getRemaining() ~= "" then
        bossId = reader:readUInt32BE()
    end
    local requestedId = bossId
    if bossId == 0 then bossId = NOVICE_BOSS_ID end
    if encounter then bossId = encounter.id end
    
    local user = ctx.getOrCreateUser(ctx.userId)
    if archive and not encounter then
        local map = user.lastMapId or user.mapID or user.mapId or 0
        print(string.format("[Handler] Local challenge: map=%d request=%d", map, requestedId))
        if map == 336 then
            local species = #ctx.body == 4 and ROOM_336[requestedId]
            if not species or not SeerPets.get(species) then
                ctx.sendResponse(ResponseBuilder.build(2411, ctx.userId, 5001, ""))
                return true
            end
            bossId = species
            local level = practiceLevel(user.archiveFortLevel)
            encounter = {id=species, level=level}
            print(string.format("[Handler] Projection: slot=%d species=%d level=%d",requestedId,species,encounter.level))
        elseif #ctx.body == 4 and FIELD_BOSSES[map] and FIELD_BOSSES[map][requestedId] then
            local species = FIELD_BOSSES[map][requestedId]
            if not SeerPets.get(species) then
                ctx.sendResponse(ResponseBuilder.build(2411, ctx.userId, 5001, ""))
                return true
            end
            bossId = species
            encounter = {id=species, level=practiceLevel(user.archiveFieldLevel)}
            print(string.format("[Handler] Field boss: map=%d slot=%d species=%d level=%d",map,requestedId,species,encounter.level))
        end
    end
    -- Only the grassland challenge accepts a GM species override.
    local rules = offlineRules(user)
    if not encounter and (user.lastMapId or user.mapID or user.mapId) == 10
        and bossId == NOVICE_BOSS_ID and type(rules.opponent) == "number"
        and rules.opponent > 0 and SeerPets.get(rules.opponent) then
        bossId = rules.opponent
        encounter = {id=bossId, level=multiplier(rules.level)}
    end
    local petId = user.currentPetId or 7
    local nickname = user.nick or user.nickname or ("Seer" .. ctx.userId)
    local catchTime = user.catchId or 0
    if catchTime == 0 then catchTime = 0x69686700 + petId end
    
    -- Prepare Data
    local Config = require('config/game_config')
    local defaults = Config.PetDefaults or {}
    local defaultLevel = defaults.level or 5
    
    local userPetData = currentPet(user, petId)
    if archive and userPetData then
        petId, catchTime = userPetData.id, userPetData.catchTime
        if userPetData==Party.lead(user) then Party.select(user, userPetData) end
    end
    local playerLevel = userPetData and userPetData.level or defaultLevel
    local playerDV = (userPetData and (userPetData.iv or userPetData.dv)) or 31
    if not userPetData and defaults.dv then 
        if type(defaults.dv) == "function" then
            playerDV = defaults.dv()
        else
            playerDV = defaults.dv 
        end
    end
    
    local playerStats = archive and userPetData and Party.stats(userPetData)
                        or SeerPets.getStats(petId, playerLevel, playerDV, nil)
    local bossLevel = encounter and encounter.level or (archive and 1 or user.currentBossLevel or 1)
    local bossStats = SeerPets.getStats(bossId, bossLevel, 15, nil)
    
    -- Save State
    user.currentBossId = bossId
    user.currentBossLevel = bossLevel
    ctx.saveUserDB()
    
    if ctx.userDB and ctx.userDB.recordEncounter then
        ctx.userDB:recordEncounter(ctx.userId, bossId)
    end
    
    print(string.format("\27[36m[Handler] CHALLENGE_BOSS: bossId=%d, petId=%d(Lv%d)\27[0m", bossId, petId, playerLevel))
    
    Link.pve=true
    -- Send NOTE_READY_TO_FIGHT (2503)
    local writer = BinaryWriter.new()
    writer:writeUInt32BE(2)
    writer:writeBytes(buildFighetUserInfo(ctx.userId, nickname))
    local team = {userPetData or {id=petId, level=playerLevel, catchTime=catchTime}}
    if archive and userPetData then
        for _, p in ipairs(user.pets) do
            if p.catchTime ~= catchTime and #team < 6 then team[#team+1] = p end
        end
    end
    writer:writeUInt32BE(#team)
    for i, p in ipairs(team) do
        local stats = i == 1 and playerStats or Party.stats(p)
        writer:writeBytes(buildSimplePetInfo(p.id or petId, p.level or playerLevel, stats.hp,
            stats.maxHp, p.catchTime or catchTime, loadMoves(p, petId, playerLevel), p.catchMap or 301))
    end
    if archive then writer:writeUInt32BE(0) end

    writer:writeBytes(buildFighetUserInfo(0, ""))
    writer:writeUInt32BE(1)
    -- Boss Skills
    local bossSkills = {}
    local bsks = SeerPets.getSkillsForLevel(bossId, bossLevel)
    for _, sid in ipairs(bsks) do
            if sid > 0 then
                local skdata = SeerSkills.get(sid)
                table.insert(bossSkills, {id=sid, pp=skdata and skdata.pp or 20})
            end
    end
    writer:writeBytes(buildSimplePetInfo(bossId, bossLevel, bossStats.hp, bossStats.maxHp, 0, bossSkills, 301))
    
    if archive then
        writer:writeUInt32BE(0)
        assert(writer:getLength() == 68 + (#team + 1) * 80, "Invalid local fight roster")
    end
    ctx.sendResponse(ResponseBuilder.build(2503, ctx.userId, 0, writer:toString()))
    return true
end

-- CMD 2404: READY_TO_FIGHT
local function handleReadyToFight(ctx)
    -- Initialization logic similar to Challenge Boss, but creates Battle Instance
    local user = ctx.getOrCreateUser(ctx.userId)
    local petId = user.currentPetId or 7
    local catchTime = user.catchId or (0x69686700 + petId)
    local bossId = user.currentBossId or NOVICE_BOSS_ID
    
    -- 1. Get Player Data
    local userPetData = currentPet(user, petId)
    if archive and userPetData then
        petId, catchTime = userPetData.id, userPetData.catchTime
        if userPetData==Party.lead(user) then Party.select(user, userPetData) end
    end
    local Config = require('config/game_config')
    local defaults = Config.PetDefaults or {}
    local playerLevel = (userPetData and userPetData.level) or defaults.level or 5
    local playerDV = (userPetData and (userPetData.iv or userPetData.dv)) or 31
    
    local playerStats = archive and userPetData and Party.stats(userPetData)
                        or SeerPets.getStats(petId, playerLevel, playerDV, nil)
    local playerPetDef = SeerPets.getData(petId)
    
    -- Skills
    local playerSkills = {}
    local savedMoves = loadMoves(userPetData, petId, playerLevel)
    for i, move in ipairs(savedMoves) do playerSkills[i] = move.id end

    -- 2. Get Enemy Data
    local enemyLevel = user.currentBossLevel or 1
    local enemyStats = SeerPets.getStats(bossId, enemyLevel, 15, nil)
    local enemyPetDef = SeerPets.getData(bossId)
    
    local enemySkills = {}
    local rawESkills = SeerPets.getSkillsForLevel(bossId, enemyLevel)
    for _, sid in ipairs(rawESkills) do
        if sid and sid > 0 then table.insert(enemySkills, sid) end
    end
    if #enemySkills == 0 then enemySkills = {10001} end -- Tackle
    
    -- 3. Create Battle Instance
    local BattleAI = require('game/seer_battle_ai')
    local aiType = BattleAI.getBossAIType(bossId)
    
    local playerBattleData = {
        id = petId,
        name = playerPetDef and playerPetDef.defName or "Pet",
        level = playerLevel,
        hp = playerStats.hp,
        maxHp = playerStats.maxHp,
        attack = playerStats.attack,
        defence = playerStats.defence,
        spAtk = playerStats.spAtk,
        spDef = playerStats.spDef,
        speed = playerStats.speed,
        type = playerPetDef and playerPetDef.type or 8,
        skills = playerSkills,
        catchTime = catchTime
    }
    
    local enemyBattleData = {
        id = bossId,
        name = enemyPetDef and enemyPetDef.defName or "Boss",
        level = enemyLevel,
        hp = enemyStats.hp,
        maxHp = enemyStats.maxHp,
        attack = enemyStats.attack,
        defence = enemyStats.defence,
        spAtk = enemyStats.spAtk,
        spDef = enemyStats.spDef,
        speed = enemyStats.speed,
        type = enemyPetDef and enemyPetDef.type or 8,
        skills = enemySkills,
        catchTime = 0
    }
    
    user.battle = SeerBattle.createBattle(ctx.userId, playerBattleData, enemyBattleData)
    if archive then
        for i, m in ipairs(savedMoves) do user.battle.player.skillPP[i] = m.pp end
    end
    user.battle.aiType = aiType
    user.inFight = true
    ctx.saveUserDB()
    
    print(string.format("\27[36m[Handler] READY_TO_FIGHT: Started battle Pet(%d) vs Boss(%d)\27[0m", petId, bossId))
    
    -- Send NOTE_START_FIGHT (2504)
    local writer = BinaryWriter.new()
    writer:writeUInt32BE(0) -- isCanAuto
    writer:writeBytes(buildFightPetInfo(ctx.userId, petId, catchTime, playerStats.hp, playerStats.maxHp, playerLevel, 0))
    writer:writeBytes(buildFightPetInfo(0, bossId, 0, enemyStats.hp, enemyStats.maxHp, enemyLevel, 1))
    
    if archive then writer:writeUInt32BE(0) end
    ctx.sendResponse(ResponseBuilder.build(2504, ctx.userId, 0, writer:toString()))
    return true
end

local function updatePetAfterTurn(user, battle)
    local p = Party.find(user.pets, battle.player.catchTime)
    if not p then return end
    p.hp = math.max(0, math.min(battle.player.hp, battle.player.maxHp))
    p.maxHp = battle.player.maxHp
    p.skills = {}
    for i, id in ipairs(battle.player.skills) do
        p.skills[i] = {id=id, pp=battle.player.skillPP[i]}
    end
    return p
end

local function notifyProgress(ctx, p)
    local exp = SeerPets.getExpInfo(p.id, p.level, p.exp)
    local base = exp.totalExp - exp.currentLevelExp
    local nextExp = p.level >= 100 and exp.totalExp or base + math.max(1, exp.nextLevelExp)
    local st = Party.stats(p)
    local msg = BinaryWriter.new()
    msg:writeUInt32BE(0):writeUInt32BE(1) -- no multiplier; one participating pet
    for _, value in ipairs({
        p.catchTime, p.id, p.level, exp.totalExp, base, nextExp,
        st.maxHp, st.attack, st.defence, st.spAtk, st.spDef, st.speed,
        p.ev_hp or 0, p.ev_attack or 0, p.ev_defence or 0,
        p.ev_sa or 0, p.ev_sd or 0, p.ev_sp or 0
    }) do msg:writeUInt32BE(value) end
    assert(msg:getLength() == 80)
    ctx.sendResponse(ResponseBuilder.build(2508, ctx.userId, 0, msg))
end

local function onProgress(ctx)
    local percent = #ctx.body >= 4 and BinaryReader.new(ctx.body):readUInt32BE() or 0
    local writer = BinaryWriter.new():writeUInt32BE(ctx.userId):writeUInt32BE(math.min(100, percent))
    ctx.sendResponse(ResponseBuilder.build(2441, ctx.userId, 0, writer))
    return true
end

-- CMD 2405: USE_SKILL
local function handleUseSkill(ctx, itemTurn)
    local reader = BinaryReader.new(ctx.body)
    local skillId = 0
    if not itemTurn and reader:getRemaining() ~= "" then skillId = reader:readUInt32BE() end
    
    local user = ctx.getOrCreateUser(ctx.userId)
    local battle = user.battle

    if archive and battle and battle.needSwitch then
        ctx.sendResponse(ResponseBuilder.build(2405,ctx.userId,5001,""))
        return true
    end
    if archive and not itemTurn and battle and not battle.isOver then
        local canUse=false
        for i,sid in ipairs(battle.player.skills) do
            if sid==skillId and (battle.player.skillPP[i] or 0)>0 then canUse=true;break end
        end
        if not canUse then
            ctx.sendResponse(ResponseBuilder.build(2405,ctx.userId,5001,""))
            return true
        end
    end
    -- Ack immediately
    if not itemTurn then ctx.sendResponse(ResponseBuilder.build(2405, ctx.userId, 0, "")) end
    
    if battle and not battle.isOver then
        print(string.format("\27[36m[Handler] USE_SKILL: Turn %d (Skill %d)\27[0m", (battle.turn or 0) + 1, skillId))
        
        local result = SeerBattle.executeTurn(battle, skillId)
        local fighter = archive and updatePetAfterTurn(user, battle)
        -- A knockout ends this turn, not the encounter, when the active
        -- party still has a replacement. Leave both sides' HP and PP intact.
        -- The native client must see the zero HP in 2505 before choosing 2407.
        if fighter and result.isOver and result.reason==0 and fighter.hp==0
            and battle.enemy.hp>0 and reservePet(user,fighter.catchTime) then
            battle.needSwitch,battle.isOver,battle.winner=true,false,nil
            result.isOver,result.winner=false,nil
            print(string.format("[Handler] Reserve needed: species=%d turn=%d enemyHp=%d",
                fighter.id,battle.turn,battle.enemy.hp))
        end
        local writer = BinaryWriter.new()
        
        -- 每条记录的动作属于出手方，剩余血量属于同一只精灵。
        -- 原版在播放完两次动作后按这两个值画血条；不能给先手方发反击前的旧 HP。
        local function writeAction(atk, owner)
            local unit = (owner == ctx.userId) and battle.player or battle.enemy
            atk = atk or {skillId=0, atkTimes=0}
            local state = (atk.missed or atk.blocked) and 1 or 0
            -- The older critical-animation flag can shift the second action
            -- on the November build. Keep computed damage; do not request that
            -- animation until its new position has been verified.
            if archive and (atk.isCrit or state~=0) then
                print(string.format("[Handler] Action flags: owner=%s critical=%s missed=%s",
                    owner==0 and "enemy" or "player",tostring(atk.isCrit),tostring(state~=0)))
            end
            writer:writeBytes(buildAttackValue(
                owner, atk.skillId, atk.atkTimes, atk.damage, atk.gainHp,
                archive and unit.hp or atk.attackerRemainHp or unit.hp,
                archive and unit.maxHp or atk.attackerMaxHp or unit.maxHp,
                state, (not archive and atk.isCrit) and 1 or 0,
                archive and unit.status or atk.attackerStatus or unit.status,
                archive and unit.battleLv or atk.attackerBattleLv or unit.battleLv,
                unit.type))
            return unit
        end
        local first = result.firstAttack and result.firstAttack.userId or ctx.userId
        local second = result.secondAttack and result.secondAttack.userId
            or ((archive and first==0) and ctx.userId or 0)
        local firstUnit = writeAction(result.firstAttack, first)
        local secondUnit = writeAction(result.secondAttack, second)
        if archive then
            -- 2026-11 原客户端双向出招样本：两段各 98 字节，尾部保留 32。
            -- 末尾语义未确认；需同时观察双方出招和血条，能弹胜利不代表布局正确。
            assert(first~=second and writer:getLength()==196,"Unexpected attack record layout")
            writer:writeBytes(string.rep("\0",32))
            local a,b = result.firstAttack or {},result.secondAttack or {}
            print(string.format("[Handler] Action pair: %d/%d hp=%d/%d damage=%d/%d bytes=%d first=%s",
                a.skillId or 0,b.skillId or 0,firstUnit.hp,secondUnit.hp,
                a.damage or 0,b.damage or 0,writer:getLength(),first==0 and "enemy" or "player"))
        end
        ctx.sendResponse(ResponseBuilder.build(2505, ctx.userId, 0, writer:toString()))
        
        -- Check Is Over
        if result.isOver then
            local winnerId = result.winner or 0
            local reason = result.reason or 0
             if winnerId == ctx.userId and ctx.userDB and ctx.userDB.recordKill then
                 local bossId = user.currentBossId or 0
                 ctx.userDB:recordKill(ctx.userId, bossId)
            end
            
            if fighter and winnerId == ctx.userId then
                local reward = SeerBattle.calculateRewards(battle, winnerId)
                local rules = offlineRules(user)
                reward.exp = reward.exp * multiplier(rules.xp)
                reward.coins = reward.coins * multiplier(rules.coins)
                Party.gain(fighter, reward.exp)
                user.coins = math.min(4294967295, (user.coins or 0) + reward.coins)
                print(string.format("[Handler] Local result: exp +%d, coins +%d, level %d, HP %d/%d",
                    reward.exp, reward.coins, fighter.level, fighter.hp, fighter.maxHp))
            end
            -- CMD 2506: Fight Over
            local endWriter = BinaryWriter.new()
            endWriter:writeUInt32BE(reason)
            endWriter:writeUInt32BE(winnerId)
            endWriter:writeBytes(string.rep("\0", 20)) -- 5 x 4 bytes stats (twoTimes etc.)
            
            ctx.sendResponse(ResponseBuilder.build(2506, ctx.userId, 0, endWriter:toString()))
            
            user.battle = nil
            user.inFight = false;Link.pve=false
            recoverAfter(user)
            if fighter and winnerId == ctx.userId then notifyProgress(ctx, fighter) end
            print(string.format("\27[32m[Handler] Fight Over: Winner=%d Reason=%d\27[0m", winnerId, reason))
        end
        
    else
        -- No battle or error, just end it
        local endWriter = BinaryWriter.new()
        endWriter:writeUInt32BE(0)
        endWriter:writeUInt32BE(0)
        endWriter:writeBytes(string.rep("\0", 20))
        ctx.sendResponse(ResponseBuilder.build(2506, ctx.userId, 0, endWriter:toString()))
    end
    
    ctx.saveUserDB()
    return true
end

local function finishLocal(ctx, user, reason, winner)
    if user.battle then recoverAfter(user) end
    user.battle, user.inFight = nil, false;Link.pve=false
    ctx.saveUserDB()
    local result = BinaryWriter.new():writeUInt32BE(reason):writeUInt32BE(winner)
    result:writeBytes(string.rep("\0", 20))
    ctx.sendResponse(ResponseBuilder.build(2506, ctx.userId, 0, result))
end

local function spendItem(user, itemId)
    local key = tostring(itemId)
    local item = user.items and user.items[key]
    if not item or (item.count or 0) < 1 then return false end
    if itemId >= 300001 and itemId <= 300010 and offlineRules(user).freeCapsule == true then return true end
    item.count = item.count - 1
    if item.count == 0 then user.items[key] = nil end
    return true
end

-- CMD 2406: USE_PET_ITEM
local function handleUsePetItem(ctx)
    local reader = BinaryReader.new(ctx.body)
    local itemId = 0
    if #ctx.body>=4 then itemId = reader:readUInt32BE() end
    local targeted=archive and #ctx.body==12
    if targeted then
        -- 原版战斗面板提交：当前精灵捕获时间、道具编号、技能位置。
        local player=(ctx.getOrCreateUser(ctx.userId).battle or {}).player
        local target=itemId
        itemId=reader:readUInt32BE()
        local slot=reader:readUInt32BE()
        if not player or player.catchTime~=target or slot~=0 then itemId=0 end
    elseif archive and #ctx.body~=4 then itemId=0 end
    local writer = BinaryWriter.new()
    writer:writeUInt32BE(ctx.userId)
    writer:writeUInt32BE(itemId)
    if archive then
        local user = ctx.getOrCreateUser(ctx.userId)
        local battle = user.battle
        local heal = ({[300011]=20, [300012]=50, [300013]=100, [300014]=150, [300015]=200})[itemId]
        if targeted and battle and not battle.isOver and battle.player.hp>0 and itemId>0
            and (not heal or battle.player.hp>=battle.player.maxHp) then
            -- 原版遇到仅有错误码的回复会停在“等待对方”。满血时回传
            -- 当前体力，实际增量为零，不从库存扣药；作为空操作结算该回合。
            writer:writeUInt32BE(battle.player.hp):writeUInt32BE(0)
            ctx.sendResponse(ResponseBuilder.build(2406,ctx.userId,0,writer:toString()))
            print("[Handler] Battle item: unchanged; not consumed")
            return handleUseSkill(ctx,true)
        end
        if not battle or battle.isOver or not heal or battle.player.hp<=0
            or battle.player.hp>=battle.player.maxHp or not spendItem(user, itemId) then
            ctx.sendResponse(ResponseBuilder.build(2406, ctx.userId, 5001, ""))
            return true
        end
        local p = battle.player
        local delta = math.max(0, math.min(p.maxHp - p.hp, heal))
        p.hp = p.hp + delta
        updatePetAfterTurn(user, battle)
        ctx.saveUserDB()
        writer:writeUInt32BE(p.hp):writeUInt32BE(delta)
        print(string.format("[Handler] Battle item: id=%d heal=%d hp=%d/%d",
            itemId,delta,p.hp,p.maxHp))
    else
        writer:writeUInt32BE(100):writeUInt32BE(50)
    end
    
    ctx.sendResponse(ResponseBuilder.build(2406, ctx.userId, 0, writer:toString()))
    if targeted then return handleUseSkill(ctx,true) end
    return true
end

-- CMD 2407: CHANGE_PET
local function handleChangePet(ctx)
    local reader = BinaryReader.new(ctx.body)
    local catchTime = 0
    if reader:getRemaining() ~= "" then catchTime = reader:readUInt32BE() end
    
    local user = ctx.getOrCreateUser(ctx.userId)
    local petId = user.currentPetId or 7
    local selected
    if archive then
        local battle = user.battle
        local nextPet, position = Party.find(user.pets, catchTime)
        if not battle or battle.isOver or not nextPet or position>6 or (nextPet.hp or 1) <= 0
            or battle.player.catchTime==catchTime then
            ctx.sendResponse(ResponseBuilder.build(2407, ctx.userId, 5001, ""))
            return true
        end
        updatePetAfterTurn(user, battle)
        selected = Party.stats(nextPet)
        petId = nextPet.id
        local def = SeerPets.getData(petId) or {}
        selected.id, selected.name, selected.level = petId, def.defName or "", nextPet.level
        selected.catchTime, selected.type = catchTime, def.type or 8
        selected.skills, selected.skillPP = {}, {}
        for i, m in ipairs(Party.moves(nextPet)) do
            selected.skills[i], selected.skillPP[i] = m.id, m.pp
        end
        selected.battleLv, selected.status = {0,0,0,0,0,0}, {}
        if battle.needSwitch then
            print(string.format("[Handler] Reserve joined: species=%d turn=%d enemyHp=%d",
                petId,battle.turn,battle.enemy.hp))
            battle.needSwitch=nil
        end
        battle.player = selected
        ctx.saveUserDB()
    end
    local writer = BinaryWriter.new()
    writer:writeUInt32BE(ctx.userId)
    writer:writeUInt32BE(petId)
    writer:writeStringFixed("", 16)
    writer:writeUInt32BE(selected and selected.level or 16)
    writer:writeUInt32BE(selected and selected.hp or 100)
    writer:writeUInt32BE(selected and selected.maxHp or 100)
    writer:writeUInt32BE(catchTime)
    if archive then
        -- 旧版 40 字节回复在本机客户端 ChangePetInfo 读取时提前结束。
        writer:writeBytes(string.rep("\0",16))
        print(string.format("[Handler] Active pet: species=%d level=%d hp=%d/%d",
            petId,selected.level,selected.hp,selected.maxHp))
    end
    ctx.sendResponse(ResponseBuilder.build(2407, ctx.userId, 0, writer:toString()))
    return true
end

-- CMD 2409: CATCH_MONSTER
local function handleCatchMonster(ctx)
    local user = ctx.getOrCreateUser(ctx.userId)
    local bossId = user.currentBossId or 58
    local catchTime = os.time()
    if archive then
        local battle = user.battle
        local item = #ctx.body >= 4 and BinaryReader.new(ctx.body):readUInt32BE() or 300001
        if item == 0 then item = 300001 end
        if not battle or battle.isOver or battle.needSwitch or not user.inFight or battle.enemy.hp <= 0
            or item < 300001 or item > 300010 or not Party.canStore(user)
            or not spendItem(user, item) then
            ctx.sendResponse(ResponseBuilder.build(2409, ctx.userId, 5001, ""))
            return true
        end
        -- Offline exploration uses deterministic catches for eligible NPCs.
        -- Persist the capture exactly once, even if the UI repeats its request.
        bossId = battle.enemy.id
        local captured = Party.capture(user, bossId, battle.enemy.level)
        catchTime = captured.catchTime
        updatePetAfterTurn(user, battle)
        user.petAllNum = #user.pets + #user.storagePets
        print(string.format("[Handler] Local catch: species=%d, party=%d, storage=%d", bossId, #user.pets, #user.storagePets))
    end

    if ctx.userDB and ctx.userDB.recordCatch then
         ctx.userDB:recordCatch(ctx.userId, bossId)
    end
    
    local writer = BinaryWriter.new()
    writer:writeUInt32BE(catchTime)
    writer:writeUInt32BE(bossId)
    
    ctx.sendResponse(ResponseBuilder.build(2409, ctx.userId, 0, writer:toString()))
    if archive then finishLocal(ctx, user, 6, ctx.userId) end
    return true
end

-- CMD 2410: ESCAPE_FIGHT
local function handleEscapeFight(ctx)
    local writer = BinaryWriter.new()
    writer:writeUInt32BE(1)
    
    ctx.sendResponse(ResponseBuilder.build(2410, ctx.userId, 0, writer:toString()))
    if archive then
        local user = ctx.getOrCreateUser(ctx.userId)
        if user.battle then updatePetAfterTurn(user, user.battle) end
        finishLocal(ctx, user, 1, 0)
    end
    return true
end

function FightHandlers.register(Handlers)
    Link.bind({person=buildFighetUserInfo,simple=buildSimplePetInfo,fighter=buildFightPetInfo,action=buildAttackValue})
    local function reg(id,fn)
        if not Link.enabled then return Handlers.register(id,fn) end
        Handlers.register(id,function(ctx)
            if Link.native(id,ctx) then return true end
            if fn then return fn(ctx) end
            ctx.sendResponse(ResponseBuilder.build(id,ctx.userId,5001,""));return true
        end)
    end
    if Link.enabled then reg(2401);reg(2402);reg(2403) end
    if archive then
        Handlers.register(2441, onProgress)
        reg(2408, function(ctx)
            local slot = #ctx.body >= 4 and BinaryReader.new(ctx.body):readUInt32BE() or -1
            local user = ctx.getOrCreateUser(ctx.userId)
            local id, level = require("game/archive_wild").lookup(user, slot)
            if not id then
                ctx.sendResponse(ResponseBuilder.build(2408, ctx.userId, 5001, ""))
                return true
            end
            print(string.format("[Handler] Local encounter: slot=%d species=%d level=%d", slot, id, level))
            return handleChallengeBoss(ctx, {id=id, level=level})
        end)
    end
    reg(2404, handleReadyToFight)
    reg(2405, handleUseSkill)
    reg(2406, handleUsePetItem)
    reg(2407, handleChangePet)
    reg(2409, handleCatchMonster)
    reg(2410, handleEscapeFight)
    reg(2411, function(ctx) return handleChallengeBoss(ctx) end)
    print("\27[36m[Handlers] Fight Handlers Registered (v2.0 fixed)\27[0m")
end

return FightHandlers
