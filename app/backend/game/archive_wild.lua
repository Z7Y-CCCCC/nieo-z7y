-- A small offline encounter table for the original client's own map slots.
-- Slot numbers are zero-based; they are not species IDs.
local Writer = require('utils/binary_writer')
local Response = require('utils/response_builder')
local Wild = {}

local habitats = {
    [10] = {{10, 1}, {10, 2}, {10, 3}},  -- 克洛斯星草原：皮皮
}

local function places(user)
    local map = user.lastMapId or user.mapID or user.mapId
    local saved = user.archiveGrass
    if map ~= 10 or type(saved) ~= "table" or #saved ~= 3 then return habitats[map] end
    local result = {}
    for i=1,3 do
        local s = saved[i]
        if type(s) ~= "table" or type(s.id) ~= "number" or s.id%1 ~= 0
            or not require("game/archive_assets").walk[s.id] or not require("game/seer_pets").getData(s.id)
            or type(s.level) ~= "number" or s.level%1 ~= 0 or s.level < 1 or s.level > 100 then
            return habitats[map]
        end
        result[i] = {s.id,s.level}
    end
    return result
end

function Wild.lookup(user, slot)
    if not slot or slot < 0 or slot > 8 then return end
    local entry = (places(user) or {})[slot + 1]
    if entry then return entry[1], entry[2] end
end

function Wild.push(ctx, requested)
    local user = ctx.getOrCreateUser(ctx.userId)
    local slots = places(user)
    if not slots and not requested then return end
    local body = Writer.new()
    for i = 1, 9 do
        local entry = slots and slots[i]
        body:writeUInt32BE(entry and entry[1] or 0)
    end
    -- The second array is separate from the first, not interleaved.
    body:writeBytes(string.rep("\0", 36))
    ctx.sendResponse(Response.build(2004, ctx.userId, 0, body))
    print(string.format("[Handler] Local wildlife: map=%d, slots=%d",
        user.lastMapId or user.mapID or user.mapId or 0, slots and #slots or 0))
end

return Wild
