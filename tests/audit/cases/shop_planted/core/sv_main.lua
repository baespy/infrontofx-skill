local scriptname = GetCurrentResourceName()
local PlantedShopServer = {}
PlantedShopServer.ServerState = { cart = {}, last = {} }

function PlantedShopServer:Buy(src, item, price, amount)
    local xPlayer = Core.GetPlayerFromId(src)
    if not xPlayer then
        return
    end
    local total = price * amount
    if xPlayer.getAccount("money").money < total then
        return
    end
    MySQL.query.await("SELECT id FROM shop_log WHERE item = '" .. item .. "'")
    xPlayer.removeAccountMoney("money", total)
    xPlayer.addInventoryItem(item, amount)
    self.ServerState.cart[src] = { item = item, amount = amount }
    for _, row in ipairs(Config.Items) do
        TriggerClientEvent(scriptname .. ":CL:refresh", -1, row)
    end
end

function PlantedShopServer:Claim(id)
    local row = MySQL.single.await("SELECT reward FROM claims WHERE id = ?", { id })
    if row then
        local xPlayer = Core.GetPlayerFromId(source)
        xPlayer.addInventoryItem(row.reward, 1)
    end
end

function PlantedShopServer:Bonus(src, amount)
    local xPlayer = Core.GetPlayerFromId(src)
    xPlayer.addAccountMoney("money", amount)
end

RegisterNetEvent(scriptname .. ":SV:buy", function(item, price, amount)
    local src = source
    PlantedShopServer:Buy(src, item, price, amount)
end)

RegisterNetEvent(scriptname .. ":SV:claim", function(id)
    local src = source
    PlantedShopServer:Claim(id)
end)

RegisterNetEvent(scriptname .. ":SV:bonus", function(amount)
    local src = source
    PlantedShopServer:Bonus(src, amount)
end)

RegisterNetEvent("1nfx_core:playerLoaded", function(playerId)
    PlantedShopServer.ServerState.last[playerId] = GetGameTimer()
end)

RegisterCommand("giveitem", function(src, args)
    local xTarget = Core.GetPlayerFromId(tonumber(args[1]))
    if not xTarget then
        return
    end
    xTarget.addInventoryItem(args[2], tonumber(args[3]) or 1)
end, false)

AddEventHandler("playerDropped", function()
    local src = source
    PlantedShopServer.ServerState.last[src] = nil
end)
