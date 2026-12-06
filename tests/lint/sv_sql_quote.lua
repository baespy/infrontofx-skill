local Log = {}

function Log:Find(item)
    return MySQL.query.await("SELECT id FROM shop_log WHERE item = '" .. item .. "'")
end

function Log:Safe(item)
    return MySQL.query.await("SELECT id FROM shop_log WHERE item = ?", { item })
end
