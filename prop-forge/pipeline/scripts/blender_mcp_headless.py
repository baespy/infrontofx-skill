# ref: run the "MCP for Blender" add-on's socket server inside `blender -b` (no window, no focus).
# The add-on refuses background mode because its queue is drained by bpy.app.timers, which never fire
# when `blender -b` runs a script. Here the script itself drains the queue on the main thread.
#   blender -b --python blender_mcp_headless.py -- [--port 9876] [--idle-exit 1800]
# Free libraries only: Poly Haven and Poly Pizza on; every paid generator off.
import sys, time, socket, threading, addon_utils, bpy

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
def opt(k, d):
    return type(d)(argv[argv.index(k) + 1]) if k in argv else d
PORT = opt("--port", 9876)
IDLE_EXIT = opt("--idle-exit", 1800)   # seconds with no command before quitting (0 = never)

for mod in ("blender_mcp", "Sollumz"):
    try:
        addon_utils.enable(mod, default_set=False, persistent=False)
    except Exception as e:  # Sollumz is optional for the bridge
        print(f"headless-mcp: enable {mod} failed: {e}")

import blender_mcp as M

sc = bpy.context.scene
for k in ("blendermcp_use_polyhaven", "blendermcp_use_polypizza"):
    if hasattr(sc, k):
        setattr(sc, k, True)
for k in ("blendermcp_use_hyper3d", "blendermcp_use_hunyuan3d", "blendermcp_use_tripo",
          "blendermcp_use_meshy", "blendermcp_use_worldlabs", "blendermcp_use_sketchfab"):
    if hasattr(sc, k):
        setattr(sc, k, False)

srv = M.BlenderMCPServer(host="localhost", port=PORT)
bpy.types.blendermcp_server = srv
srv.running = True
srv.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
srv.socket.bind(("localhost", PORT))   # no SO_REUSEADDR: a second bridge on the same port must fail
srv.socket.listen(5)
threading.Thread(target=srv._server_loop, daemon=True).start()
print(f"headless-mcp: listening on localhost:{PORT} (blender {bpy.app.version_string}, background={bpy.app.background})", flush=True)

last = time.time()
orig_exec = srv.execute_command
def exec_and_touch(cmd):
    global last
    last = time.time()
    return orig_exec(cmd)
# ref (idea from rust-blender-mcp transactions): a command that raises or reports an error leaves no
# half-done edit behind. We undo only what that command pushed. Skipped for commands that load/replace
# the whole file (undo cannot cross them) and for read-only commands.
NO_ROLLBACK = {"get_scene_info", "get_object_info", "get_viewport_screenshot", "get_addon_status", "search_assets"}
def exec_txn(cmd):
    t = cmd.get("type", "") if isinstance(cmd, dict) else ""
    if t in NO_ROLLBACK or "open" in t or "factory" in t:
        return exec_and_touch(cmd)
    try:
        bpy.ops.ed.undo_push(message="mcp:" + t)
    except Exception:
        return exec_and_touch(cmd)
    res = None
    try:
        res = exec_and_touch(cmd)
        failed = isinstance(res, dict) and res.get("status") == "error"
    except Exception:
        failed = True
        raise
    finally:
        if failed:
            try:
                bpy.ops.ed.undo_push(message="mcp:failed " + t)  # stores the half-done state, so one undo lands on the pre-command push
                bpy.ops.ed.undo()
                print(f"headless-mcp: rolled back failed command {t}", flush=True)
            except Exception as e:
                print(f"headless-mcp: rollback of {t} failed: {e}", flush=True)
    return res
srv.execute_command = exec_txn

try:
    while srv.running:
        srv._drain_command_queue()
        if IDLE_EXIT and time.time() - last > IDLE_EXIT:
            print("headless-mcp: idle, exiting", flush=True)
            break
        time.sleep(0.05)
finally:
    srv.running = False
    try:
        srv.socket.close()
    except Exception:
        pass
