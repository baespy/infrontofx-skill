# Database And Persistence

## Defaults

- oxmysql only: `"@oxmysql/lib/MySQL.lua"` in `server_scripts`.
- Before new integrations or upgrades, check the official oxmysql releases and installed version. Prefer the current stable supported API; record the tested tag and database version. Do not silently upgrade a running server or freeze a claim of "latest" into generated code.
- Parameterized queries with `?` always. Never concatenate values into SQL.
- Use callbacks or `.await` in a yieldable context, including yieldable event/callback handlers. Await yields the calling coroutine; spawning a dedicated thread per query does not make SQL cheaper. Keep state locks and revalidate sessions across yields.
- Keep live data in RAM (`ServerState`), mark dirty, save in batches.
- Ship `install.sql` with `CREATE TABLE IF NOT EXISTS` and the indexes your queries use.

## API Shape

```lua
local rows = MySQL.query.await("SELECT id, owner, state FROM resource_entities WHERE owner = ?", { identifier })
local row = MySQL.single.await("SELECT money FROM users WHERE identifier = ?", { identifier })
local id = MySQL.insert.await("INSERT INTO resource_entities (owner, state) VALUES (?, ?)", { identifier, state })
local affected = MySQL.update.await("UPDATE resource_entities SET state = ? WHERE id = ?", { state, id })
local ok = MySQL.transaction.await({
    { query = "UPDATE resource_entities SET state = ? WHERE id = ?", values = { state, id } },
    { query = "INSERT INTO resource_history (entity_id, state) VALUES (?, ?)", values = { id, state } },
})
```

Use `MySQL.prepare` for hot repeated statements.

A transaction boolean means SQL success, not business success. An `UPDATE ... WHERE balance >= ?` affecting zero rows is not an SQL error; a later grant/insert can still commit. A purchase must make its dependent operations conditional on the debit succeeding within the same atomic design. Check affected rows; use a supported connection-bound transaction mechanism or database routine when conditional branching is required. Do not issue separate `query` calls and assume they share a transaction connection. Keep framework-owned money/items (via `Core`) under their existing persistence owner; an independent SQL debit can be overwritten by the next framework save.

Prepare accepts `?` value placeholders and can execute multiple parameter sets. Its SELECT return shape and date/boolean conversion differ from query/single. A prepared batch still executes SQL statements and is not automatically an atomic transaction or one bulk SQL statement. Pick the API by required result shape and benchmark repeated statements.

## Query Shape And Throughput

- Select only the columns the caller consumes. Avoid `SELECT *` in gameplay and UI paths.
- Never await one query per row or player. Fetch with one bounded `IN (...)` query, join, transaction, or prepared batch.
- Use keyset pagination (`WHERE id > ? ORDER BY id LIMIT ?`) for large tables. Offset pagination is acceptable only for small admin views.
- Use `INSERT ... ON DUPLICATE KEY UPDATE` for atomic upserts. Do not use `REPLACE` when deleting and recreating the row would break relations or metadata.
- Keep transactions short. Do not call exports, HTTP, callbacks, or `Wait` while a transaction is open.
- Bound batch sizes from config. Split large saves so one autosave cannot monopolize the database queue.
- Inspect slow queries with the database slow-query log and `EXPLAIN`; add composite indexes in the same order used by `WHERE` and `ORDER BY`.

## Dirty Save Pattern

```lua
function NameServer:MarkDirty(entity)
    entity.revision = (entity.revision or 0) + 1
    entity.dirty = true
end

function NameServer:SaveDirty()
    local batch = {}
    local revisions = {}
    for id, entity in pairs(self.ServerState.entities) do
        if entity.dirty then
            batch[#batch + 1] = { query = "UPDATE resource_entities SET data = ? WHERE id = ?", values = { json.encode(entity.data), entity.id } }
            revisions[id] = entity.revision
            if #batch >= Config.General.save.batch_size then
                break
            end
        end
    end
    if #batch > 0 then
        MySQL.transaction(batch, function(ok)
            if ok then
                for id, revision in pairs(revisions) do
                    local entity = NameServer.ServerState.entities[id]
                    if entity and entity.revision == revision then
                        entity.dirty = false
                    end
                end
            end
        end)
    end
end
```

- Autosave interval from config (`Config.General.save.interval_sec`).
- Autosave processes a bounded batch and carries remaining dirty entries into the next run.
- Save the player's rows on `playerDropped` when `on_player_dropped = true`.
- Flush periodically and use a controlled shutdown flush while dependencies are alive. Treat `onResourceStop` writes as best effort; awaiting does not guarantee completion during teardown, dependency stop, process kill, or crash. Define the acceptable loss window; critical trades need durable writes and deduplication before success acknowledgement.
- Deleted rows go to `ServerState.deletedEntities` and are removed in the same batch.
- Clear an entity's dirty revision only after its matching write succeeds. If it changed during the write, leave the newer revision dirty.

## Failure Modes

- `MySQL.*.await` raises a Lua error on an SQL failure (`MySQL.transaction.await` returns `false` instead). `pcall` it wherever a lock, in-flight flag or dirty flag must be restored afterwards, otherwise one error locks the player out until reconnect. `pcall` is yield-safe in CfxLua 5.4.
- A callback-style query never calls back on an error unless the manifest declares `mysql_option 'return_callback_errors'`; code that handles failure in the callback is unreachable without it, so use `pcall` around `.await`.
- A MariaDB outage is silent: oxmysql queues the queries and runs them when the connection returns, so `.await` just hangs and nothing errors. Bound long awaits with a watchdog and confirm the outage in the oxmysql and MariaDB logs.
- A conditional `UPDATE ... WHERE money >= ?` that matches 0 rows is not an error. `MySQL.startTransaction` (stable since oxmysql 2.14.2) rolls back when the callback returns `false`, so the debit can gate the grant inside one transaction; otherwise run the debit alone and grant only when it affected exactly 1 row.
- `INSERT ... ON DUPLICATE KEY UPDATE` is for rows this resource creates. On a save path it recreates a row deleted while the owner was online and can collide with another unique key; save existing rows with a plain `UPDATE`. Never `REPLACE INTO` for a normal upsert: it deletes and reinserts the row.
- A migration that adds a column needs the privilege to do it: check `SHOW GRANTS` first, because a failed `ALTER TABLE` leaves every join failing with `ERROR 1054` on the missing column. Gate the join on the column existing and log loudly.
- Persistence must fail visibly: retry in a capped window, re-mark dirty, reject the action or roll back the RAM state. Never swallow a load failure and leave the player on the loading screen.
- A save that is decided by a client-sent flag (`spawned`) is a dupe: save every loaded player and substitute only the ped-derived fields until the flag arrives or a server grace period passes.

## Save Throughput

Measured outside this server on 2048 synthetic players (FXServer 35945, MariaDB 12.3); re-measure here before copying a number.

- One multi-row `UPDATE t JOIN (SELECT ? AS pk, ? AS col UNION ALL SELECT ?, ?) v ON t.pk = v.pk SET t.col = v.col` per statement shape beat N single-row updates in a transaction (0.25-0.28 s to 0.14-0.15 s per 10k rows). Collapse duplicate keys to the newest row first, because MariaDB picks the winning value of a duplicate non-deterministically. Send variable row counts through `MySQL.update`, not `MySQL.prepare`: every batch size is another prepared statement and the per-connection cache fills at `max_prepared_stmt_count`.
- Building every player's row in one frame was a 222 ms main-thread frame; 150 players per frame with `Wait(0)` between chunks cut the worst frame to 69 ms. Prefer a time budget per frame over a fixed count.
- Calling oxmysql from Lua packs the arguments with msgpack on the main thread before the query exists, about 31 ms of a 45-50 ms save burst. Split large parameter arrays across frames; this cost never shows as database time.
- Server `SetResourceKvp*` and `DeleteResourceKvp` fsync on every call (about 0.6 ms each, so 500 writes stall the tick about 300 ms). For a bulk write use the `*NoSync` variants and one `FlushResourceKvp()`.

## Resource KVP

Good for: fast-start snapshots, small server caches (owner names), client UI preferences.

```lua
local ok, encoded = pcall(json.encode, list)
if ok and encoded and self.ServerState.lastSnapshot ~= encoded then
    SetResourceKvp("resource:entities_snapshot:v1", encoded)
    self.ServerState.lastSnapshot = encoded
end
```

- Write the key literal at the use site (no file-level constant); if several methods share it, make it a module field (`Module.SnapshotKey`).
- Version keys (`:v1`) and bump when the shape changes.
- `pcall(json.decode, raw)` and type-check the result.
- Skip writes when the encoded string did not change.
- Pair a snapshot with a signature (`count:stateSum:maxTimestamp`) and compare against a cheap `SELECT COUNT(*) ...` on start to decide whether the snapshot is still valid (see `memory/patterns.md` -> KVP Snapshot With Signature).
- Never store authority (money, items) only in client KVP.

## Schema

- Use `INT UNSIGNED AUTO_INCREMENT` ids, `VARCHAR(60)` identifiers, index every `WHERE` column.
- Timestamps as `INT` unix seconds when compared in Lua (`os.time()`).
- Store flexible data as `LONGTEXT` JSON only when it is never queried by field.
- Use a unique key for every upsert identity and foreign keys only when their delete/update behavior is deliberate.
- Check the real schema first and create only indexes that do not already exist (check left prefixes). Use `ALGORITHM=INPLACE, LOCK=NONE` on a live table, back up the schema first, and keep an `indexes.sql` in the resource using `ADD INDEX IF NOT EXISTS` for other machines.

## Query Details

Read from the FiveM source or measured outside this server; not tested here.

- Table and column names cannot be bound with `?`. When one depends on input, look it up in a fixed list on the server and insert only the entry from that list. Put backticks around names that are reserved words.
- Use `?`. The named forms `@name` and `:name` still work but are deprecated in oxmysql.
- Take the narrowest call: `MySQL.scalar.await` for a single value, `MySQL.single.await` for a single row.
- `MySQL.startTransaction(function(query) ... end)` runs only what goes through its `query` argument, rolls back when the function returns `false` or raises, and ends by itself after 30 seconds. Before 2.14.2 it did not wait for the commit.
- No `nil` in the parameter list: a hole moves the later values, and only oxmysql 2.14.2 and newer fills it. One value for every `?`.
- `MySQL.prepare` with several sets takes a list of plain lists, `{ { a, b }, { c, d } }`. Rows with names (`{ name = a }`) insert nothing, without an error.
- `TINYINT(1)` and `BIT(1)` come back as `true` and `false`, not `1` and `0`. A multi-row `INSERT` returns only the first new id.
- The callback of `MySQL.transaction` always runs and gets `false` on an SQL error, unlike the other callbacks.
- `INSERT ... ON DUPLICATE KEY UPDATE` also uses up an auto-increment number on every save. Save with `UPDATE` and `INSERT` only when no row was changed.
- Log what a query was for and how many rows it had, never the SQL with the player's data.
- `json.encode` writes NaN and infinity as text that is not valid JSON, keeps 14 decimals, and fails on cycles, functions and more than 32 levels. Check numbers before saving, and store money and counts as integers.
- JSON turns number keys into text when a table has gaps or mixed keys: slot 20 is found under `"20"` after loading. Save a list of rows (`{ slot = 20, ... }`) or turn the keys back with `tonumber`.

## Saving Details

Read from the FiveM source or measured outside this server; not tested here.

- Keep a save statement during play to about 16 rows: binding the values runs on the main thread, about 29 us per row (measured outside this server).
- Server KVP written with a `NoSync` call survives a killed process but not a power cut before `FlushResourceKvp()`.
- Migrations are numbered files that are only added to and can run twice without harm, with the applied number in a small table. A step that deletes data never runs by itself.
- Never create a missing important row because a client asked for it: refuse and log.
- Set the dirty flag in the same step as the change, with no yield between, and run follow-up work in its own thread. A player who leaves in the gap is otherwise not saved.
- Put a loaded entry into the shared table only after its load has finished: other threads run during the await and would read half an object.
- Take an entry out of memory only after its save has returned. A fast reconnect otherwise reads the old row.
- Saving on `playerDropped`: wait for a running autosave of the same player (10 seconds at most), save, then clear. Keep the identifier in a `pendingDrop` table until the save returns; the loader waits for it and refuses the join with a visible text when it takes too long.
- When a guarded batch (`WHERE t.save_seq < v.save_seq`) changed fewer rows than it had, read the numbers back with one `SELECT ... IN (...)`: `MySQL.transaction` returns only true or false, never counts.
- A `playerDropped` handler of another part of the resource that yields can still change the data after the save. Look at the dirty flag one tick later and save again, twice at most.
