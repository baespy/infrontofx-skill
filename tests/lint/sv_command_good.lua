local Staff = {}

function Staff:Give(src, args)
    local xTarget = Core.GetPlayerFromId(tonumber(args[1]))
    if not xTarget then
        return
    end
    xTarget.addInventoryItem(args[2], 1)
end

RegisterCommand("giveitem", function(src, args)
    if src ~= 0 and not IsPlayerAceAllowed(src, scriptname .. ".giveitem") then
        return
    end
    local xTarget = Core.GetPlayerFromId(tonumber(args[1]))
    if xTarget then
        xTarget.addInventoryItem(args[2], 1)
    end
end, true)

RegisterCommand("grant", function(src, args)
    Staff:Give(src, args)
end, false)

function Staff:Lookup(id)
    local row = MySQL.single.await("SELECT reward FROM claims WHERE id = ?", { id })
    return row
end
