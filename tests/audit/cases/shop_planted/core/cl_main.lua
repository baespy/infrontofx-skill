local scriptname = GetCurrentResourceName()
local PlantedShop = {}

function PlantedShop:Buy(item, amount)
    TriggerServerEvent(scriptname .. ":SV:buy", item, Config.Items[item].price, amount)
end

function PlantedShop:Marker()
    CreateThread(function()
        while true do
            Wait(0)
            DrawMarker(1, Config.General.shop.x, Config.General.shop.y, Config.General.shop.z - 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 0.5, 0, 150, 255, 120, false, false, 2, false, nil, nil, false)
        end
    end)
end

RegisterNUICallback("buy", function(data, cb)
    PlantedShop:Buy(data.item, tonumber(data.amount) or 1)
    cb({ ok = true })
end)

RegisterNetEvent(scriptname .. ":CL:refresh", function(row, lastBuyer)
    SendNUIMessage({ action = "refresh", data = { row = row, lastBuyer = lastBuyer } })
end)
