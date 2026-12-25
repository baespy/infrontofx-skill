RegisterCommand("wipe", function(src)
    if src ~= 0 and not IsPlayerAceAllowed(src, "command.wipe") then
        return
    end
    Staff:Wipe()
end, true)
