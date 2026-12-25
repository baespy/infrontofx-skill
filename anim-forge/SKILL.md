---
name: anim-forge
description: Makes and checks FiveM / GTA V animations (.ycd) - emotes, poses, dances from a video, mocap, moving or spinning props, and the TaskPlayAnim calls of a Lua script; also previews scripted camera shots. Use for ทำท่า, ท่าเต้น, อนิเมชันตัวละคร, อีโมท, prop ขยับ, มุมกล้องคัตซีน, ycd, emote, anim dict, TaskPlayAnim, mocap, CreateCam. Not for UI motion (ui-forge) or building the model itself (prop-forge).
---

# Anim Forge

Builds a clip from keyframe code, mocap, Blender or a dance video, writes the real `.ycd`, reads it back and lets a gate judge it before anyone looks. Everything starts through `node scripts/pipeline.mjs anim <script> <arguments>` from the pack root. The long version with every key and limit is `references/workflow.md`.

## Quick path

1. `node scripts/pipeline.mjs doctor` must say `CAN build an animation`. A ped clip also needs `PED_REF_M` (and `PED_REF_F`): a folder with the owner's own extract of `mp_m_freemode_01.yft.xml` and the body parts. No game file is in this pack.
2. Look first: the game may already have the clip. `anim_lint <resource> --game` checks what a script plays; `GtaAssets.exe find <pattern>` lists the game's own.
3. Pick the source in Choose, write `spec.json`, then `anim anim_build spec.json`.
4. Gate PASS, then open `sheet.jpg` and the mp4: side and three-quarter view, feet, hands, loop.
5. Wire it in: `.ycd` in `stream/`, played with `lib.requestAnimDict` and `TaskPlayAnim`, `RemoveAnimDict` after use, stopped in `onResourceStop`.
6. Report in Thai: what the gate proved, and what needs ต้องลองในเกม. Every picture is a render of the files, not the game: say so.

## Choose

| Job | Source |
| --- | --- |
| Pose, wave, simple emote | `{"type": "py", "path": "keys.py"}`: key poses in world terms, never guessed bone axes |
| Walk, dance, action without a video | `{"type": "bvh"}`: CMU mocap (free, also for sale; never resell the files) |
| "ท่าแบบในคลิปนี้" | `anim video_to_anim <mp4> --out <dir> --name <clip>`: one person, whole body, still camera, a video the owner may use |
| Hand-made in Blender | `{"type": "blender", "author": "author.py"}` |
| Prop that turns, opens, blinks or scrolls | `keys.py` on the prop's bones, or a UV clip; `bind` writes the flags into the `.ytyp` |
| Check a clip or a script | `{"type": "ycd"}` or `readback`: gate and preview only; `anim anim_lint <resource>` |
| Cutscene or intro camera | `anim cam_preview spec.json`: each shot rendered on the real map with posed peds, plus a plan of the camera path |

## Facts that decide whether it works

- Ped faces +Y, Z up, right hand on +X. A clip whose `SKEL_ROOT` is turned plays backwards; the gate checks it with `"ped": true`.
- One clip fits male and female: same bone tags. Look at it on both.
- Body turns with `SKEL_ROOT`; pelvis and spine root stay at rest. Forearm and calf are plain hinges.
- Never key `RB_*Roll`, `MH_*Knee`, `MH_*Elbow`, `RB_Neck_1`: the game moves them itself.
- The game keys bodies at 30 fps, fingers slower. 60 fps files build and read back, but playing all 60 keys is not proven in game.
- A loop closes within 0.5 degrees and 2 mm, or it jumps. A replay timer shorter than the clip cuts it.
- Prop flags: `0x200 | 0x80000` with a clip named like the model plays by itself; `0x400` for a UV clip, whose shader needs `globalAnimUV`.

## Video route

- `--start` and `--seconds` pick the part; `--speed 0.6` for a slowed lesson, `--mirror` for a teacher who faces the viewer, `--crowd` when others are in the picture.
- The score compares with the detector's own points and cannot see depth: 99 % can still hide a twisted arm. Look from the side.
- One camera cannot see hidden hands, fingers or the face. Repair by eye: `hand_keys` (fist, relaxed, bridge), `video_touch` (hand on the head).
- Finish with `dance_loop` (closes the loop, puts the feet on the floor) or `dance_join` (one clip from several shots).
- Needs ffmpeg, opencv and MediaPipe with its two model files (Apache 2.0). Never SMPL models or RTMPose weights: their terms forbid it.

## Hard rules

- Fix the source, never loosen the gate to pass a clip that looks wrong.
- Only videos and mocap the owner may use; the video and its music are never shipped.
- Bandai Namco and 4TU mocap are non-commercial: never.
- Lua that plays the clip follows the root `SKILL.md`: module methods, no comments, cleanup on stop.
- Known names only: `anim_lint` must not report an unknown dictionary or clip.

## Done when

- [ ] Gate PASS on the read-back file, not on the source
- [ ] Sheet and mp4 opened: limbs, feet, hands, loop, both peds when it is a ped clip
- [ ] Dictionary and clip names in the Lua match the file; released after use
- [ ] Report names the source and its rights, and what still needs the game

## References

| Need | Open |
| --- | --- |
| All spec keys, authoring helpers, camera shots, video fit, gate limits | `references/workflow.md` |
| One fact fast | `node scripts/lookup.mjs <words> --area anim` |
| Self-test | `node scripts/pipeline.mjs test anim` |
