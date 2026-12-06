RegisterCommand("giveitem", function(src, args)
    local xTarget = Core.GetPlayerFromId(tonumber(args[1]))
    if not xTarget then
        return
    end
    xTarget.addInventoryItem(args[2], tonumber(args[3]) or 1)
end, false)
