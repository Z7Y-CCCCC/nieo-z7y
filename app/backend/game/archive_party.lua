-- Canonical pet state for the offline archive. Species IDs are not unique;
-- distinguish two of the same species by the per-capture timestamp.
local Pets = require('game/seer_pets')
local Skills = require('game/seer_skills')
local allowed = os.getenv("NIEO_SEALED_ORIGINAL")=="1" and require("game/archive_assets").moves
local Party = {}
-- Same limit as the GM bank. Do not truncate older saves above the limit:
-- retrieval stays possible even when no additional deposit can fit.
Party.MAX_STORAGE = 500

function Party.canStore(user)
    return #(user.storagePets or {}) < Party.MAX_STORAGE
end

function Party.find(list, time)
    if not time or time == 0 then return nil end
    for i, p in ipairs(list or {}) do
        if p.catchTime == time then return p, i end
    end
end

function Party.lead(user)
    local pet = Party.find(user.pets, user.catchId)
    if pet then return pet end
    for _, p in ipairs(user.pets or {}) do
        if p.id == user.currentPetId then return p end
    end
    return user.pets and user.pets[1]
end

function Party.select(user, p)
    user.currentPetId = p and p.id or 0
    user.catchId = p and p.catchTime or 0
end

function Party.stats(p)
    local ev = {hp=p.ev_hp, atk=p.ev_attack, def=p.ev_defence,
                spAtk=p.ev_sa, spDef=p.ev_sd, spd=p.ev_sp}
    local stats = Pets.getStats(p.id, p.level, p.dv or p.iv or 31, ev)
    stats.maxHp = p.maxHp or stats.maxHp
    stats.hp = math.max(0, math.min(p.hp or stats.maxHp, stats.maxHp))
    stats.attack = p.attack or stats.attack
    stats.defence = p.defence or stats.defence
    stats.spAtk = p.s_a or stats.spAtk
    stats.spDef = p.s_d or stats.spDef
    stats.speed = p.speed or stats.speed
    return stats
end

function Party.moves(p, recharge)
    local src = p.skills
    if not src or #src == 0 then src = Pets.getSkillsForLevel(p.id, p.level) end
    local result, seen = {}, {}
    for _, entry in ipairs(src) do
        local id = type(entry) == 'table' and entry.id or entry
        if type(id) == 'number' and id > 0 and not seen[id] and (not allowed or allowed[id]) then
            local definition = Skills.get(id)
            local maxPP = definition and definition.pp or 20
            local pp = type(entry) == 'table' and entry.pp or maxPP
            result[#result + 1] = {id=id, pp=recharge and maxPP or math.max(0, math.min(pp, maxPP))}
            seen[id] = true
            if #result == 4 then break end
        end
    end
    if #result == 0 then result[1] = {id=10001, pp=35} end
    return result
end

function Party.heal(p)
    p.maxHp = Party.stats(p).maxHp
    p.hp = p.maxHp
    p.skills = Party.moves(p, true)
end

function Party.gain(p, amount)
    local old = p.level
    p.exp = math.max(0, p.exp or 0) + math.max(0, amount or 0)
    while p.level < 100 do
        local need = math.max(1, Pets.getExpInfo(p.id, p.level, 0).nextLevelExp)
        if p.exp < need then break end
        p.exp = p.exp - need
        p.level = p.level + 1
    end
    if p.level == 100 then p.exp = 0 end
    if p.level ~= old then
        local s = Pets.getStats(p.id, p.level, p.dv or p.iv or 31, {
            hp=p.ev_hp, atk=p.ev_attack, def=p.ev_defence,
            spAtk=p.ev_sa, spDef=p.ev_sd, spd=p.ev_sp})
        -- A legacy starter could have a larger HP cap than the current formula.
        -- Levelling must never remove HP or revive a fainted party member.
        local previous = p.maxHp or s.maxHp
        local hp = p.hp or previous
        p.maxHp = math.max(previous,s.maxHp)
        p.hp = hp>0 and math.min(p.maxHp,hp+p.maxHp-previous) or 0
        p.attack, p.defence, p.s_a, p.s_d, p.speed = s.attack, s.defence, s.spAtk, s.spDef, s.speed
        local prior,known = Party.moves(p),{}
        for _,m in ipairs(prior) do known[m.id]=true end
        for _, move in ipairs((Pets.getData(p.id) or {}).learnableMoves or {}) do
            if move.level > old and move.level <= p.level and #prior < 4 and not known[move.id]
                and (not allowed or allowed[move.id]) then
                prior[#prior + 1] = move.id
                known[move.id]=true
            end
        end
        p.skills = prior
        p.skills = Party.moves(p)
    end
    return p.level - old
end

function Party.capture(user, species, level)
    if not Party.canStore(user) then return nil end
    local t = os.time()
    while Party.find(user.pets, t) or Party.find(user.storagePets, t) do t = t + 1 end
    local pet = {id=species, level=level, catchLevel=level, catchTime=t, exp=0,
                 catchMap=user.mapID or user.mapId or 10, dv=math.random(0,31),
                 nature=math.random(0,24), skinID=0}
    Party.heal(pet)
    user.pets = user.pets or {}
    user.storagePets = user.storagePets or {}
    -- The original client receives captured monsters in storage, then issues
    -- a withdrawal request if the player elects to bring one along.
    table.insert(user.storagePets, pet)
    return pet
end

return Party
