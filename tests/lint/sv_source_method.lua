local Claims = {}

function Claims:Grant(id)
    local row = MySQL.single.await("SELECT reward FROM claims WHERE id = ?", { id })
    if row then
        Core.GetPlayerFromId(source).addInventoryItem(row.reward, 1)
    end
end
