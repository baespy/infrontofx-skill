local scriptname = GetCurrentResourceName()
local PlantedDecoyServer = {}
PlantedDecoyServer.ServerState = { busy = {} }

function PlantedDecoyServer:BuyGuarded(src, payload)
    if type(payload) ~= "table" or type(payload.item) ~= "string" then
        return false
    end
    local amount = math.floor(tonumber(payload.amount) or 0)
    if amount <= 0 or amount > Config.General.max_amount then
        return false
    end
    local entry = Config.Items[payload.item]
    if not entry then
        return false
    end
    if lib.guard.isThrottled(src, "buy", 500) or self.ServerState.busy[src] then
        return false
    end
    if not lib.guard.isNear(src, Config.General.shop, Config.General.distance + 3.0) then
        return false
    end
    self.ServerState.busy[src] = true
    local xPlayer = Core.GetPlayerFromId(src)
    local cost = entry.price * amount
    if xPlayer and xPlayer.getAccount("money").money >= cost then
        xPlayer.removeAccountMoney("money", cost)
        xPlayer.addInventoryItem(payload.item, amount)
    end
    self.ServerState.busy[src] = nil
    return true
end

function PlantedDecoyServer:Drop(src)
    self.ServerState.busy[src] = nil
end

RegisterNetEvent(scriptname .. ":SV:buyGuarded", function(payload)
    local src = source
    PlantedDecoyServer:BuyGuarded(src, payload)
end)

AddEventHandler("playerDropped", function()
    local src = source
    PlantedDecoyServer:Drop(src)
end)
