local random = require('game/archive_rng').random
-- Move.SideEffect contains move effect codes, NOT NewSeIdx.Idx.
-- Limit the offline path to rules understood by this local turn engine.
-- Unknown compound effects retain their ordinary damage, without spurious
-- buffs from the unrelated equipment index. No protected assets are read.
local Effects = require("game/seer_skill_effects")
local A = {}
local status = {[10]=0,[11]=1,[12]=2,[14]=5,[15]=6}
local function stage(p,index,value)
    if not index or index<0 or index>5 then return end
    local slot=index+1
    p.battleLv[slot]=math.max(-6,math.min(6,(p.battleLv[slot] or 0)+value))
end
local function chance(value)
    return random(1,100)<=math.max(0,math.min(100,value or 100))
end
function A.apply(attacker,defender,move,events)
    local code=move.sideEffect
    local list=move.effectCodes or (code and tostring(code))
    if not list then return end
    local args=Effects.parseArgs(move.sideEffectArg)
    if list:match("^[45%s]+$") and #args>=3 then
        local codes=Effects.parseArgs(list)
        for i=1,math.floor(#args/3) do
            local k=3*i-2
            local stat,rate,change=args[k],args[k+1],args[k+2]
            if stat>=0 and stat<=5 and chance(rate) then
                local own=(codes[i] or codes[#codes])==4
                stage(own and attacker or defender,stat,change)
                events[#events+1]={type=change>0 and "stat_up" or "stat_down",
                    target=own and "attacker" or "defender",stat=stat,stages=math.abs(change)}
            end
        end
    elseif status[code] then
        local slot=status[code]
        local duration=slot==6 and 1 or 3
        if defender.hp>0 and chance(args[1]) and (defender.status[18] or 0)<=0 then
            defender.status[slot]=math.max(duration,defender.status[slot] or 0)
            events[#events+1]={type="status",target="defender",status=slot}
        end
    elseif code==20 and chance(args[1]) then
        attacker.fatigue=math.max(1,math.min(6,args[2] or 1))
        events[#events+1]={type="fatigue",turns=attacker.fatigue}
    end
end
return A
