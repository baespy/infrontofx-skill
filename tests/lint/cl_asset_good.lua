local Prop = {}

function Prop:Load(model)
    RequestModel(model)
    local deadline = GetGameTimer() + 5000
    while not HasModelLoaded(model) and GetGameTimer() < deadline do
        Wait(0)
    end
end

function Prop:Flag(attach, index)
    if attach[index] ~= true then
        return false
    end
    return true
end
