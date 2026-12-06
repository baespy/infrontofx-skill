local scriptname = GetCurrentResourceName()
local Shop = {}
Shop.ServerState = { sessions = {}, rows = {} }

function Shop:Buy(src, payload)
    if type(payload) ~= "table" or type(payload.item) ~= "string" then
        return false
    end
    local item = Config.Items[payload.item]
    if not item then
        return false
    end
    local amount = math.floor(tonumber(payload.amount) or 0)
    if amount <= 0 or amount > 10 then
        return false
    end
    local xPlayer = Core.GetPlayerFromId(src)
    xPlayer.addInventoryItem(payload.item, amount)
    self.ServerState.sessions[src] = true
    return true
end

function Shop:Drop(src)
    self.ServerState.sessions[src] = nil
end

function Shop:Push(src)
    for _, row in ipairs(self.ServerState.rows) do
        TriggerClientEvent(scriptname .. ":CL:row", src, row)
    end
    TriggerClientEvent(scriptname .. ":CL:done", -1)
end

function Shop:Claim(src, id)
    local row = MySQL.single.await("SELECT id FROM claims WHERE id = ?", { id })
    if row then
        return true
    end
    return false
end

function Shop:Run()
    CreateThread(function()
        while true do
            Wait(1000)
            if not self.ServerState.active then
                break
            end
        end
    end)
end

RegisterNetEvent(scriptname .. ":SV:buy", function(payload)
    local src = source
    Shop:Buy(src, payload)
end)

RegisterNetEvent(scriptname .. ":SV:claim", function(id)
    local src = source
    if type(id) ~= "number" then
        return
    end
    local ok = Shop:Claim(src, id)
    if ok then
        Shop:Push(src)
    end
end)

RegisterNetEvent(scriptname .. ":SV:legacy", function(id)
    local source = source
    if type(id) ~= "number" then
        return
    end
    local row = MySQL.single.await("SELECT id FROM claims WHERE id = ?", { id })
    if row then
        Shop:Push(source)
    end
end)

AddEventHandler("playerDropped", function()
    local src = source
    Shop:Drop(src)
end)
