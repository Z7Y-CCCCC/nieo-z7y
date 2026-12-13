-- Standalone entry point for ReSeer's documented local game mode.
-- This process handles only a new, independent local save and never proxies.
io.stdout:setvbuf('no')
local net = require('net')
local createServer = net.createServer
net.createServer = function(...)
    local server = createServer(...)
    local listen = server.listen
    server.listen = function(self, port, host, callback)
        if type(host) == 'function' then callback = host end
        return listen(self, port, '127.0.0.1', callback)
    end
    return server
end

local function noUpstream()
    error('This is an offline game backend. Outbound game connections are disabled.', 2)
end
net.createConnection = noUpstream
net.connect = noUpstream

_G.fs = require('fs')
_G.conf = {
    local_server_mode = true,
    passthru = false,
    use_official_resources = false,
    pure_official_mode = false,
    proxy_game_server = false,
    trafficlogger = false,
    login_port = 1863,
    gameserver_port = 5000,
    login_server_address = '127.0.0.1:1863',
    hide_frequent_cmds = true,
    hide_cmd_list = {80008},
}

local Logger = require('./core/logger')
Logger.init()
require('./utils/buffer_extension')

for _, path in ipairs({
    './game/seer_pets', './game/seer_items',
    './game/seer_skills', './game/seer_skill_effects',
}) do
    local data = require(path)
    data.load()
    assert(data.loaded, 'Could not load ' .. path)
end

-- Use the same module identifiers as the corresponding upstream services.
local UserDB = require('./core/userdb')
local db = UserDB:new(conf)
local SessionManager = require('./core/session_manager')
local sessions = SessionManager:new()
local LocalGameServer = require('./servers/gameserver/localgameserver').LocalGameServer
local game = LocalGameServer:new(db, sessions)
require('./servers/loginserver/login')

local timer = require('timer')
local function flushSave()
    local ok, err = pcall(db.saveToFile, db)
    if not ok then io.stderr:write('[local] Save failed: ' .. tostring(err) .. '\n') end
end
timer.setInterval(10 * 1000, flushSave)
timer.setInterval(5 * 60 * 1000, function()
    sessions:cleanupOfflineUsers(300)
    sessions:cleanupExpiredSessions(3600)
end)
print(string.format('[local] ReSeer local login=%s game=127.0.0.1:%d',
    conf.login_server_address, game.port))
