local Core = {}

RegisterNetEvent("1nfx_core:playerLoaded", function(playerId)
    Core:Load(playerId)
end)

RegisterNetEvent("playerDropped", function()
    Core:Drop(source)
end)
