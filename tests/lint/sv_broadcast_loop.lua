local scriptname = GetCurrentResourceName()
local Board = {}

function Board:Push(rows)
    for _, row in ipairs(rows) do
        TriggerClientEvent(scriptname .. ":CL:row", -1, row)
    end
end

function Board:Tick()
    CreateThread(function()
        while true do
            Wait(1000)
            for _, id in ipairs(GetPlayers()) do
                self:Sync(tonumber(id))
            end
        end
    end)
end
