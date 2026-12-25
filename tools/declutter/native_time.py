"""Run _qa/decor/declutter.lua on a real Lua 5.4 (lupa) for honest timings and the data's memory cost.
python native_time.py <fleet worktree>"""
import sys, os, time
from lupa.lua54 import LuaRuntime

root = sys.argv[1]
files = ['config/config.declutter.lua', 'config/declutter_cells.lua', 'client/declutter.lua']
lua = LuaRuntime(unpack_returned_tuples=True)
g = lua.globals()
g.FILE_N = len(files)
g.NOW = time.perf_counter
for i, rel in enumerate(files, 1):
    g[f'FILE_{i}_NAME'] = rel
    g[f'FILE_{i}_SRC'] = open(os.path.join(root, 'inf_decor', rel), encoding='utf-8').read()

src = open(os.path.join(root, 'inf_decor', 'config', 'declutter_cells.lua'), encoding='utf-8').read()
mem = lua.execute("""
local src = ...
collectgarbage('collect') local a = collectgarbage('count')
local t0 = os.clock()
Config = Config or {}
assert(load(src))()
local t = (os.clock() - t0) * 1000
collectgarbage('collect') local b = collectgarbage('count')
local d = Config.DeclutterCells
Config.DeclutterCells = nil
return string.format('data load %.1f ms, resident %.0f KiB', t, b - a)
""", src)
print('native lua54:', mem)
t0 = time.perf_counter()
print(lua.execute(open(os.path.join(root, '_qa', 'decor', 'declutter.lua'), encoding='utf-8').read()))
print(f'wall {time.perf_counter() - t0:.1f} s')
