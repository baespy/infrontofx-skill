# Shared Client State

Things on the client that outlive a resource or collide with another one: streamed files, runtime textures, minimap, timecycle, fonts. Facts read from the FiveM source.

## Stream Files

- A file name exists once on the whole server. With two, a joining client takes the resource whose name sorts last, a client already online the one started last: players see different things.
- Subfolders of `stream/` give no namespace.
- A `^` in a name (`mp_m_freemode_01^jbib_000_u.ydd`) means a folder only with the `subdir_file_mapping` policy. Servers of 10 slots or fewer always have it: clothes work in development and vanish on the real server.
- 65,535 files in one streaming list crash the client. Read the count with `assetscount`.
- Files are registered at join but downloaded on first use: a large asset needs a longer timeout.
- Never start a `this_is_a_map` resource with players online: every client loads all `.ybn` files and stands still.
- A `.ytyp` in use is not replaced live. List `HANDLING_FILE` and `VEHICLE_LAYOUTS_FILE` before `VEHICLE_METADATA_FILE`.
- A `data_file` also needs its file in `files {}`; only `DLC_ITYP_REQUEST` with an exact path does not.

## Runtime Textures

- Create a dictionary and a texture once, with the resource name in front. Nothing destroys them before the disconnect.
- Change the picture with `SetRuntimeTextureImage` on the first handle. Creating the same name again still draws the old one.
- Check the **texture** handle against 0; the dictionary handle is valid even when it failed. Sizes 1 to 8192.
- `CreateRuntimeTextureFromImage` takes a file of this resource or a `data:` address, never http, and decodes on the script thread.
- `AddReplaceTexture` does nothing when either texture is not loaded, and affects every resource: `RemoveReplaceTexture` on stop.

## One Owner Per Setting

- Minimap position, clip and zoom, HUD component size, water (`LoadWaterFromPath`), idle camera: shared by all resources. One resource owns each. Restore with `ResetMapZoomDataLevel`, `ResetHudComponentValues`, `ResetWater`; the minimap position has no reset, so keep the default in config.
- `DisableIdleCamera` is called once at start, never in a loop.
- `CreateTimecycleModifier` gives `-1` when the name exists, which is normal after a restart: check `GetTimecycleModifierIndexByName` first. Clone a stock modifier before editing it.
- `RegisterFontFile` tries a name once per session: the resource with the `.gfx` starts first.
- `AddTextEntry` cleans itself up; prefix the key.

## Cleanup Details

- A texture replacement is lost when the original dictionary unloads. Keep it requested while the replacement is in use, then `RemoveReplaceTexture` and `SetStreamedTextureDictAsNoLongerNeeded` on stop.
- `SetRuntimeTextureImage` scales a new picture to the size of the first one: create the texture in the final size. A GIF shows only its first frame.
- `DestroyDui` ends the page, not the runtime texture bound to it: that one stays until the disconnect.
- `data_file "GTXD_PARENTING_DATA"` is read only during a map reload: it does nothing until a `this_is_a_map` resource starts.
- The first handle of `CreateDryVolume` is `0` and is valid. Remove each one with `RemoveDryVolume` on stop.
- `DisableVehiclePassengerIdleCamera` behaves like `DisableIdleCamera`: one flag for all resources, called once.
- Audio submixes stay until the game closes, not only until the disconnect.
- `IsRawKeyUp` is also false for a disabled key. Read a disabled key with the `IsDisabledRawKey...` natives.
