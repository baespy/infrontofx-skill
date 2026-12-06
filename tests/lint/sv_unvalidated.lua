local scriptname = GetCurrentResourceName()
local Notes = {}
Notes.ServerState = { notes = {} }

function Notes:Drop(src)
    self.ServerState.notes[src] = nil
end

RegisterNetEvent(scriptname .. ":SV:setNote", function(text)
    local src = source
    Notes.ServerState.notes[src] = text
end)
