local Prop = {}

function Prop:Load(model)
    RequestModel(model)
    while not HasModelLoaded(model) do
        Wait(0)
    end
end
