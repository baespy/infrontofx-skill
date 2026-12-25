# Animation workflow in full

The long version of `anim-forge/SKILL.md`: every source, spec key, measured limit and the video route. Commands run from the pack root.

## 1. Know what the game already has (read-only)

- `GtaAssets.exe find <regex> [max]` and `GtaAssets.exe extract <regex> <outDir>` (built into the CodeWalker folder of the cache by `node scripts/pipeline.mjs setup`, Windows): every archive of the installed GTA V, written as CodeWalker XML (`.ycd .yft .ydd .ydr .ytd`, `.ytyp .ymt` as meta XML). Read only, idle priority. It uses `INF_GTA_DIR`, else FiveM's `CitizenFX.ini`.
  **Run `find` with the same pattern before `extract`.** A pattern that matches everything writes gigabytes. In Git Bash set `MSYS_NO_PATHCONV=1` and avoid slashes, for example `[^a-z0-9_@.](a|b)[.]ycd$`.
- The freemode skeleton `mp_m_freemode_01.yft` has 128 bones; its bind pose has `SKEL_ROOT` turned 180 degrees about Z. Every game ped clip carries a `SKEL_ROOT` rotation near identity: author yours the same, or the ped plays facing backwards (the gate checks this with `"ped": true`). Preview meshes need `jbib_000_u` for the torso (`uppr_000` holds only the arms).
- The female skeleton has the same 128 bone tags and bind positions (only facial bone names differ), so one clip plays on both; gate and preview on her own skeleton and meshes. The female feet are heeled.

## 2. Check what a script plays: `anim_lint.py`

`node scripts/pipeline.mjs anim anim_lint <resource folder or .lua> [--ycd-dir stream] [--game] [--json out.json]`
Finds `TaskPlayAnim`, `PlayEntityAnim`, `RequestAnimDict` and `{dict=, name=, flag=}` tables, flags unknown dictionaries and clips, decodes the flag bits, and with `--game` prints each clip's real length, key rate and whether its loop closes (compare with replay timers: replaying a 1.000 s clip every 0.9 s cuts it). Exit 1 on an unknown name. Needs `INF_ANIM_DICTS` = your copy of `animDictsCompact.json`, the public list of the game's dictionaries and clip names.

## 3. Build a clip: `anim_build.py spec.json`

Steps `source -> binary (cw.ps1 frombin) -> readback (toxml) -> bind (ytyp flags) -> gate -> preview`, each timed in `report.json`; `--from <step>` reruns from there. Exit 1 when the gate fails; fix the source, never loosen the gate to pass a clip that looks wrong. All spec keys are in the docstring. `source`:

- `{"type":"py","path":"keys.py"}`: a `build(ctx)` returning `{anims, clips}`.
- `xml` (CodeWalker ClipDictionary XML, e.g. from Sollumz `export_ycd`), `ycd` (an existing binary), `readback` (an extracted game XML: gate and preview only).
- `{"type":"bvh","path":"x.bvh","start_s":0,"seconds":8}`: CMU mocap retargeted by `bvh.py`. Each game bone takes the mocap joint's world rotation change from the rest pose (twist included) after swinging the game A-pose onto the CMU T-pose; `SKEL_ROOT` stays identity, the hip path goes to the root position scaled by leg length, the subject is turned to face +Y. The cgspeed conversion carries a T-pose as frame 0: it is the rest and the clip starts at frame 1. Using the all-zero pose as rest gave jumps of over 100 degrees.
  Source allowed: CMU via cgspeed (mirror `github.com/sfd158/cmu-mocap`; free, commercial use allowed, never resell the files). Bandai Namco and the 4TU FBX copies are CC BY-NC: never.
- `{"type":"blender","author":"author.py","ycd":"in.ycd.xml"}`: `blender_ycd.py` runs `blender -b`, imports the skeleton XML as a Sollumz armature, optionally a clip dictionary, runs `author(ctx)` and writes CodeWalker XML with Sollumz `export_ycd`; a `.blend` is saved beside it. In `author`, move pose bones only by world rotations about their head (`pb.matrix = T(h) R T(-h) pb.matrix`) and turn `SKEL_ROOT` 180 degrees about Z from its bind first, so Blender's bone axes never matter. Set an animation's `target_id` before its `action`, or Sollumz asserts "The armature bone-map is required".

Other keys: `skeleton` `{"xml": ...}` or `{"ydr": ...}`; `clips` `[{name, anim, frames, loop, ped, pose}]`; `bind` (props) `{"ytyp","ydr","model","uv"|"autoplay"}` writes `clipDictionary` and flags into the archetype; `preview` `{"mesh":[...], "views":"front,side,q34", "frames":7, "mp4":"q34"}`.

`fps` defaults to 60. Measured on 424 clips of the game's dance, celebration and club dictionaries: the game keys bodies at 30 fps (fingers and secondary layers 15, 10 or 5) and interpolates; 60 fps files build and read back fine, but that the engine plays all 60 keys is not proven in game.

### Authoring in keys.py (`ctx.k` = animkit, `ctx.bones` = name to bone with rest t and r)

- Character: describe key poses in world terms with `k.pose_from_aims(bones, [("aim", bone, child, (x,y,z)), ("turn", bone, axis, deg)])` (ped faces +Y, Z up, its right hand on +X), then `k.keyed_quats(rest, [(t, q)], ...)` per bone. Do not guess local bone axes. Keep legs at rest unless the clip needs them; include `SKEL_ROOT` identity rotation and its rest position.
- Prop with bones: `k.keyed_rotation(rest, [(t, [(axis, deg)])], ...)` and `k.keyed_vector(...)` on the ydr bone tags.
- Scrolling or blinking UV (no bones): tracks `(0,17)` and `(0,18)` give `u' = (u,v,1).UV0`, `v' = (u,v,1).UV1`; clip name hash = `joaat(model) + shader index + 1`, archetype flag `0x400`, and the shader must have `globalAnimUV` (list in `anim_build.UV_SHADERS`).
- Auto-playing skeletal prop: flags `0x200 | 0x80000` and a clip named like the model. A script-played prop uses `PlayEntityAnim` and needs no flags.

### Helper bones

Do not key `RB_*Roll`, `MH_*Knee`, `MH_*Elbow`, `RB_Neck_1`. The game moves them on a player ped (`mp_freemode.expr` in `multiplayer.yed`); `anim_preview.py` does the same for renders.

## 4. Camera shots on the map: `cam_preview.py spec.json`

For a cutscene, intro or any `CreateCam` shot: read camera position, look point, vertical FOV (`SetCamFov`) and timing from the Lua, write one key per moment (`keys: [{label, pos, look, fov_v}]`), the actors with their clip and frame, props as boxes, lights. It adds the base game with the map pipeline of `map-forge`'s `MapVanilla` (plus an optional `world` snapshot of your own server maps made with that skill), poses freemode stand-ins and drops them on the real ground, renders every key in one windowless Blender run and draws a top view with the camera path. Checks (WARN, look at the sheet): camera above ground, nothing solid between camera and look point, actors in frame, actors clear of map objects, level ground (spread under 0.3 m). When a scene centre is cluttered, find a clear flat spot with `map_find_spot.py`.

## 5. A clip from a dance video: `video_to_anim.py <url|mp4>`

`node scripts/pipeline.mjs anim video_to_anim <url or mp4> --out <dir> --name <clip> [--speed 0.6] [--mirror] [--start s --seconds s] [--peds male,female] [--crowd] [--fov deg] [--no-hands] [--no-preview] [--from fetch|pose|fit|hands|build|eval|compare]`

Use only videos you have the right to use; the video and its music are never part of the clip. Needs `INF_POSE_PY` (a Python with mediapipe and opencv; default this one) and the Apache 2.0 MediaPipe model files in `models/` beside `scripts/` (`pose_landmarker_heavy.task`, `hand_landmarker.task`; or `INF_POSE_MODEL`, `INF_HAND_MODEL`). Never SMPL or SMPL-X models (non-commercial), never RTMPose body7 weights (dataset terms not cleared).

Steps: fetch, pose (33 points per frame), fit, hands, build per ped, evaluation, side-by-side video. `report.json` says `passed` when every gate passes and PCK@10 is at least 95.

- **Pick the clip:** one person, whole body in frame, still camera. Without `--start/--seconds` it takes the longest run with the whole body visible. A slowed tutorial ("0.6x") needs `--speed` (read from the title only). A teacher who faces you and mirrors needs `--mirror`. For a class video crop around one dancer first and pass `--fov` for the crop.
- **How the fit works:** pinhole camera (69.4 degrees across the long side unless `--fov`); each joint is lifted onto the camera ray of its keypoint at the ped's own bone length from its parent (ray against sphere); front or back of each limb is chosen over the whole clip (Viterbi over the detector's depth hint and continuity; elbow and wrist, knee and ankle together); upper arm and thigh frames come from bone direction and bend axis; the forearm hinge is local Z and the calf hinge local -Z (measured on 27,000 game frames); knee axes turn at most 600 degrees per second and elbows 1600; the world is levelled by the floor plane through the planted soles; zero-phase 7 Hz low-pass, spline to the clip rate.
- **Rig like the game:** the body turns with `SKEL_ROOT` while pelvis and spine root stay at rest; forearm and calf are pure hinges; upper arms twist about -52 to 55 degrees (5th to 95th percentile), thighs -29 to 28; roll bones have no tracks.
- **`--crowd`** (`video_pose_multi.py`): other people in the picture or fast arm swings. The detector then takes somebody else's arm for some frames, and PCK does not show it because PCK compares with the same points. Draw the points over the video and look.
- **What the numbers mean:** PCK is the read-back clip reprojected against the detector's own 2D points. It cannot see depth errors. A clip with 99.9 % PCK can still have visibly twisted limbs: look at the side view and the mp4. On a known clip rendered and run back through the detector, this fit was off by about 11 degrees in limb direction on average.
- **A single camera cannot see** depth, fingers of a blurred or hidden hand, the face, or anything behind the body.
- **Fingers** (`video_hands.py`, `video_hand_fit.py`, `video_fingers.py`): the most likely hand from the game's own finger poses given the measured segments; middle and end joints bend about local Z only, and about 6 shapes cover 92 % of the variance. Build the prior once from a few hundred dance and gesture clips of your own game:
  `node scripts/pipeline.mjs anim make_finger_prior --skel <mp_m_freemode_01.yft.xml> <folder with .ycd.xml>`
  Without it the hands step is skipped. Blurred hands are interpolated or relaxed: look at close-ups.

### After the fit

- `hand_keys.py --ycd <readback> --out <hk.ycd.xml> --key R:2.2:3.8:fist --key L:4.65:5.4:bridge`: hold a fist, a relaxed hand, or bridge between the clip's own good keys where the video hid or misread a hand (chosen by eye).
- `video_touch.py`: hold a hand against the head or cheek over a time range.
- `dance_loop.py --ycd <clip.ycd.xml> --name x --out <dir>`: a video clip ends where the cut ends and its feet float 6 to 9 cm; this closes the loop (0.5 s), puts the lower foot on the floor (real jumps stay) and holds the spot.
- `dance_join.py`: one clip from the shots of a cut video, keeping the dance on the music.

## 6. Before you show it

Gate PASS, and you looked at `sheet.jpg` yourself (the pose reads right from side and three-quarter; the "front" camera sits on +Y, so a forward-facing ped shows its face). In-game proof needs a live server: say so.

## Gate limits (calibrated on game clips)

Default maximum step per key 1350/fps degrees of rotation and 7.5/fps metres of position (4 times that on mover tracks), plus a pop detector (12 degrees or 5 cm one-frame spike), loop closure 0.5 degrees or 2 mm, UV tracks wrap-aware. Slow long clips set `max_rot_step_deg`; video dances set `motion: dance` (3000 degrees per second; the game's own dance clips reach about 2900). Your own clips also pass "smooth": residual above 6 Hz at most 3.0 degrees RMS per bone (game dance clips: median 0.15, 99th percentile 2.13, maximum 6.2). Game clips name bones the freemode skeleton lacks: use `"unknown_bones": "warn"` only for game clips.

## Self-test

`node scripts/pipeline.mjs anim selftest` checks the chain (keys build, gate mutants, the video fit's gate rules, arm choice, loop making). `PED_REF_M` and `CMU_18_15` (path of CMU `18_15.bvh`) add the BVH and video-fit checks, `INF_ANIM_DICTS` the lint, `BLENDER` the round trip, `finger_prior.json` the hand checks. The last line names what was skipped. About 2 to 3 minutes. `node scripts/pipeline.mjs anim selftest_video --video` also renders the known clip and runs MediaPipe on it (slow).
