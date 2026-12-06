local Attach = {}

function Attach:Check(attach, index)
    if not attach[tostring(index)] == true then
        return false
    end
    return true
end
