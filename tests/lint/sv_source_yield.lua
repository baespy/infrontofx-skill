local scriptname = GetCurrentResourceName()
local Claims = {}

RegisterNetEvent(scriptname .. ":SV:claim", function(id)
    local row = MySQL.single.await("SELECT id FROM claims WHERE id = ?", { id })
    if row then
        Claims:Grant(source, row.id)
    end
end)
