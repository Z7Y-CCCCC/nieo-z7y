-- Per-friendly-turn random source. The ordinary single-player PRNG is never seeded or replaced.
local R, running = {}, nil
function R.random(lo,hi)
    if not running then
        if not lo then return math.random() end
        if not hi then return math.random(lo) end
        return math.random(lo,hi)
    end
    running=(running*48271)%2147483647
    if not lo then return running/2147483647 end
    if not hi then hi,lo=lo,1 end
    return lo+(running%(hi-lo+1))
end
function R.with(seed, fn, ...)
    assert(not running and seed>0)
    running=1+(seed%2147483646)
    local ok,res=pcall(fn,...)
    running=nil
    if not ok then error(res,0) end
    return res
end
return R
