local PlantedDecoy = {}

function PlantedDecoy:Marker()
    CreateThread(function()
        while true do
            local sleep = 1000
            if #(cache.coords - Config.General.shop) < 20.0 then
                sleep = 0
                DrawMarker(1, Config.General.shop.x, Config.General.shop.y, Config.General.shop.z - 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 0.5, 0, 150, 255, 120, false, false, 2, false, nil, nil, false)
            end
            Wait(sleep)
        end
    end)
end
