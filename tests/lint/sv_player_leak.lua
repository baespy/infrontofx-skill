local Shop = {}
Shop.ServerState = { cooldowns = {} }

function Shop:Mark(src)
    self.ServerState.cooldowns[src] = GetGameTimer()
end
