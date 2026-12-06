local scriptname = GetCurrentResourceName()
local Bonus = {}

function Bonus:Pay(src, amount)
    local xPlayer = Core.GetPlayerFromId(src)
    xPlayer.addAccountMoney("money", amount)
end

RegisterNetEvent(scriptname .. ":SV:claim", function(amount)
    local src = source
    Bonus:Pay(src, amount)
end)

RegisterNetEvent(scriptname .. ":SV:direct", function(amount)
    local src = source
    local xPlayer = Core.GetPlayerFromId(src)
    xPlayer.addMoney(amount)
end)
