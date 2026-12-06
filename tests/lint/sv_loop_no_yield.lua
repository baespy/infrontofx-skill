local Spin = {}

function Spin:Run()
    CreateThread(function()
        while true do
            Spin:Step()
        end
    end)
end
