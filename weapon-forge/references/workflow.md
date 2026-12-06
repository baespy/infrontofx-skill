# Workflow and tools (full text)

The original step list and the full tool catalog, moved here from `SKILL.md` on 2026-11-24. `SKILL.md` keeps the short Quick path. Machine paths are written as `<blender-4.2.3>` and `<home>`; `scripts/doctor.ps1` prints the real ones.

## Original step list

ก่อนเริ่ม รัน `scripts/doctor.ps1` แล้วดู `references/server-catalog.md` เพื่อกันชื่อซ้ำและหาสกินใกล้เคียงที่เปิดศึกษาได้ (กฎสำคัญบน Windows PowerShell: ทุกคำสั่งที่อ้างอิงพาธที่มี `[resources]`, `[weapon]`, `[1nfx]` หรือ `[core]` **ต้องใช้ `-LiteralPath` เสมอ** และเมื่อคัดลอกโฟลเดอร์ที่มีวงเล็บเหลี่ยมให้ใช้ `robocopy` หรือ `[System.IO.File]::Copy` แทน `Copy-Item -LiteralPath "$src\*"`)

1. **รับโจทย์:** ชื่อชุด, อาวุธที่ต้องการ, สไตล์ ให้แตกโจทย์แบบอิสระเป็น **6 แกน** ตาม `references/universal-sculpt-craft.md` (ใช้ `references/style-families.md` 25 ตระกูลอ้างอิงเป็นแรงบันดาลใจและฐานจุดเริ่มต้นเท่านั้น ไม่ใช่เมนูพรีเซ็ตตายตัว)
2. **เขียนสเปก:** คัดลอก `templates/skin-spec.example.json` ไปไว้ `weapon_<id>/source/spec.json`
3. **ตรวจความเป็นต้นฉบับ:** ทำตาม "กฎที่ห้ามข้าม" ด้านล่าง
4. **ปั้น:** (ทางหลัก) เขียน `weapon_<id>/source/build_<id>.py` นำเข้า `lib_weapon_craft.py` (หรือใช้ `forge_weapon.py`/`clean_forge.py` เป็นตัวช่วยเริ่มต้น) รัน preview เปิดดู `<id>_sheet.png` แก้แล้วรันซ้ำ จนลงตัวจึง `--bake 1024 --icons` ถ้าต้องปั้นต่อแบบโต้ตอบ ใช้ Antigravity กับ Blender MCP (26 tools) ตาม `references/antigravity.md` และตรวจด้วย `validate_model.py` + สัญญากระดูก/ขอบเขตชนใน `references/bone-and-memory-safety.md` ก่อน bake ทุกครั้ง ถ้าผู้ใช้มีโมเดลจาก AI อยู่แล้ว ไม่ว่าจะชิ้นเดียวหรือทั้งชุดในไฟล์เดียว ให้ใช้ `split_ai_set.py` แทนการปั้นด้วยโค้ด และเปิดดู preview ก่อน bake
5. **Particle:** อ่าน `references/particles.md`, `references/vfx-weapon-field-study.md` และเพดานหน่วยความจำใน `references/bone-and-memory-safety.md` ก่อน แล้วเริ่มจากธีมที่ใกล้ที่สุด (`scripts/ptfx/ptfx.ps1 themes` แล้ว `new -Theme <t> -Name <id>`) หรือเขียน design ต่อจาก `templates/ptfx-design.example.json` ปรับ palette ให้ตรงชุด เพิ่ม layer เอกลักษณ์ของชุด (sheet ของชุด, `glyph`, ภาพของผู้ใช้) รัน `ptfx.ps1 build` อ่านทุกบรรทัด `ERROR` `WARN` `NOTE` เปิดดู `<dict>.preview.png` กับ `<dict>.sprites.png` แก้แล้วรันซ้ำจนจังหวะ สี และขนาดลงตัว
6. **FX และไฟล์เชื่อม:** ใส่ design ไว้ที่ `fx.ptfx` ของสเปก (หรือ `fx.theme` เมื่อใช้ธีมตรง ๆ ซึ่งเลือก preset ของ screen กับ sound ที่เข้าชุดให้ด้วย) สร้างกรอบจอด้วย `lib_weapon_craft.ScreenCanvas` หรือ `render_clean_screens.py` (7 สไตล์) / `render_fx_assets.py` (บังคับ `center60_max_alpha = 0`) แล้วรัน `scripts/new-skin.ps1` ได้ `.ypt`, ภาพเต็มจอ, เสียงตีและเสียงฆ่าแยกไฟล์, Lua, meta, SQL ดูภาพที่ได้ทุกครั้ง
7. **Export:** ทาง A ใช้ Sollumz ถ้าเครื่องยังไม่มี ให้ถามผู้ใช้ก่อนติดตั้ง ทาง B ใช้ `export_ydr.py` โดยอ่านจุดที่ต้องแก้ใน `references/modeling-pipeline.md` ก่อน แล้วตรวจผลด้วย `inspect-ydr.ps1` จนไม่มี FAIL
8. **ด่านตรวจบังคับเรื่องกระดูกและหน่วยความจำ (Mandatory Gate):** ตรวจทานทั้งโมเดล `.ydr`, ไฟล์ `.ytd`/`.ypt`, meta (`<AttachBone>gun_root</AttachBone>` ไม่เกิน 12 รายการต่อบล็อก) และโค้ด Lua ตาม **`references/bone-and-memory-safety.md`** ทุกข้อก่อนนำเข้าเซิร์ฟเวอร์
9. **เชื่อมระบบและซิงก์:** สำรองไฟล์แล้วทำตาม `references/integration.md` รัน `scripts/check-skin.ps1` จนไม่มี FAIL เมื่ออัปเดตสกินในเซิร์ฟเวอร์เสร็จให้รัน `scripts/catalog-weapons.ps1` และถ้ามีการแก้ไฟล์ใน skill ต้องรัน `scripts/sync-antigravity.ps1` เพื่อให้ `.agents/skills/weapon-forge` ตรงกัน 100% ก่อนส่งให้ผู้ใช้ทำ QA ในเกม

## Tools

| สคริปต์ | หน้าที่ |
| --- | --- |
| `scripts/blender/lib_weapon_craft.py` | **[ทางหลัก] ไลบรารีปั้นสากล (Universal Bespoke SDK)**: `WeaponForge` + `put_sdf_smooth`/`put_object` (เชื่อม `sculpt-forge`), `blade_loft` (`hollow_grind`) + `glow_spine_strip`, `extrude_poly_2d`/`extrude_loops_2d`, `tube_along_path`, 10 ตัวปั้นออร์แกนิก/ประดับ 3D (`sculpt_bow_3d`, `sculpt_wing_pair`, `sculpt_horn_pair`, `sculpt_crystal_cluster`, `sculpt_crown_3d`, `sculpt_drip_collar`, `sculpt_tsuka_wrap`, `sculpt_animal_ears`, `sculpt_flame_fin`, `sculpt_chain_links`), 3 โครงหลักรายช่อง (`sculpt_knuckle_chassis`, `sculpt_pistol_chassis`, `sculpt_bottle_vessel`), `DecalCanvas` (21 เมธอด SDF), `MaterialKit` (14 เชดเดอร์สมมาตร), `ScreenCanvas`, `finish_weapon` (ครบ 7 ช่อง) และ `finish_kill_prop` สำหรับปั้นอาวุธทุกทรงทุกสไตล์จากศูนย์ตาม `references/universal-sculpt-craft.md` |
| `scripts/blender/clean_forge.py` | ตัวอย่างอ้างอิงสคริปต์แนวคลีนดีไซเนอร์ / Street-Arcade / Motorsport / Mono (`poolcue` + `bottle`) |
| `scripts/blender/forge_weapon.py` | สร้างโมเดล 7 ช่อง 20+ สไตล์ จากสเปก (รองรับใบมีด 3D หลายคม + ร่องเลือด, มังกร 3D, หน้ากากโอนิโค้ง 3D, อาร์คีไทป์ช่อง Bottle/Knuckle/Revolver และ `--ydr`) |
| `scripts/blender/render_clean_screens.py` | สร้างกรอบจอคลีน `1920×1080` RGBA 7 สไตล์ (`street_arcade`, `motorsport`, `mono_editorial`, `mecha_hud`, `starburst_clean`, `cloud_lace`, `gothic_filigree`) ด้วย Pure-NumPy SDF พร้อม hard-assert `center60_max_alpha = 0` |
| `scripts/blender/render_fx_assets.py` | ปั้นและเรนเดอร์ 3D VFX ด้วย Blender Cycles (CPU + OpenImageDenoise): กรอบจอ 3D Forged-Carbon/Gold/Ruby `1920x1080` (`center alpha = 0`), 3D PTFX sprites/sheets (`slash`, `seal`, `katana_cross`, `blades`, `shards`) และ `512x128` seamless ribbon texture |
| `scripts/blender/import_ai_model.py` | แปลงโมเดลจากภายนอก (AI/ซื้อ: glb, fbx, obj) เป็นโมเดลช่องอาวุธ: จัดทิศ (`--pca`) ลบเศษลอย (`--strip-islands`) ปรับขนาด ลดโพลี bake texture (`--bake-mode lit|color`) ใส่ skeleton และ `--ydr` ดู `references/modeling-pipeline.md` |
| `scripts/blender/split_ai_set.py` | แยกโมเดล AI ทั้งชุดในไฟล์เดียว (หรือชิ้นเดียว) เป็นโมเดลช่องอาวุธ: นับชิ้น จัดแกนจากรูปทรง วางจุดจับ ลดโพลี bake พร้อมแสงและวัสดุ ปรับสี ใส่ skeleton |
| `scripts/ptfx/ptfx.ps1 themes`, `new -Theme t -Name id` | ธีม particle อ้างอิง 36 ธีม (รวม `brick`, `arcade_clean`, `motorsport`, `mono_drip`, `sky_thunder`, `singularity`, `spectral_cross`, `plush_cloud`, `orbit_beat`, `cozy_pet` มี Hold/Hit/Kill ครบ) และคำสั่งเขียน design ของชุดใหม่จากธีม |
| `scripts/ptfx/ptfx.ps1 build -Spec design.json -Out <stream>` | สร้าง `.ypt` ต้นฉบับจาก design: sprite ที่วาดเอง 94 แบบ (95 รวม `image`), sheet สำเร็จรูป 29 ชุด, สูตร layer 79 แบบ (รองรับ `emissiveKeys` และ `accelKeys`) แล้วอ่านกลับมาตรวจ, เทียบทุกค่ากับไฟล์จริง (lint) และออกภาพ preview |
| `scripts/ptfx/ptfx.ps1 recipes`, `sprites`, `preview` | ดูสูตร layer กับ sheet สำเร็จรูป, ดู sprite ทุกแบบ, จำลองภาพ effect จาก design หรือจาก `.ypt` ใดก็ได้ (มองข้าง 8 ช่วงเวลา + มองบน) |
| `scripts/ptfx/ptfx.ps1 inspect`, `textures`, `lint`, `decompile`, `census` | สรุป effect เป็นข้อความ, ถอด texture เป็น PNG, ตรวจไฟล์ด้วยเกณฑ์ของ build, แตกเป็น JSON, ตรวจโครงไฟล์ ใช้ศึกษา particle ที่มีอยู่ |
| `scripts/new-skin.ps1 -Spec x.json -OutRoot <[weapon]>` | สร้าง resource, particle จาก `fx.ptfx` หรือ `fx.theme`, ภาพ, เสียงตีและเสียงฆ่า, Lua, patch |
| `scripts/make-screen.ps1` | ภาพเต็มจอ 17 แบบ |
| `scripts/make-sound.ps1` | เสียงสังเคราะห์ 18 แบบ |
| `scripts/check-skin.ps1 -SkinType X [-Root <[1nfx] or [weapon]>]` | ตรวจความครบทุกจุด (รองรับทั้งโหมดเต็มเซิร์ฟเวอร์ `mainserver` และโหมดตรวจแพ็กเกจ `[weapon]` เดี่ยว) |
| `scripts/doctor.ps1` | บอกว่าเครื่องมือไหนพร้อมและขาดอะไร |
| `scripts/catalog-weapons.ps1 -WeaponRoot <[weapon]> -OutMd references/server-catalog.md -OutJson references/server-catalog.json` | อ่านสกินทั้งเซิร์ฟเวอร์ใหม่ รันเมื่อเพิ่มหรือลบสกิน |
| `scripts/blender/validate_model.py` | ตรวจ `.blend` กับสัญญาของช่องอาวุธ ใช้ได้ทั้ง headless และใน Blender สด |
| `scripts/blender/export_ydr.py` | สร้าง `.ydr` (RSC7 v165) / `.ytd` (v13) / `.dds` (DXT5 + mipmaps) โดยไม่ใช้ Sollumz ผ่าน `inspect-ydr.ps1` ทุกข้อและพิสูจน์โหลดในเกมจริงแล้ว |
| `scripts/inspect-ydr.ps1 -Path x.ydr -Slot knife` | ตรวจโครงไฟล์ `.ydr` เทียบกฎจากโมเดลจริง |
| `scripts/sync-antigravity.ps1` | ซิงก์ skill จาก `.claude/skills/infrontofx/weapon-forge` ไปยัง `.agents/skills/weapon-forge` รันทุกครั้งหลังแก้ skill |

เครื่องมือ particle, ภาพ และเสียงใช้แค่ PowerShell 5.1 ที่มากับ Windows ส่วนงานโมเดลใช้ Blender (`doctor.ps1` บอกตำแหน่งที่เจอ ค่าเดิมคือ `<blender-4.2.3>\blender.exe`) และเชื่อมต่อผ่าน Antigravity `blender` MCP server (`<home>\blender-mcp\uv.exe`) ได้โดยตรง อย่าเขียนสคริปต์เสริมที่บังคับให้เครื่องผู้ใช้ต้องลง Python แยกหรือ Node

โครงสร้างพาธใน `mainserver`: ทรัพยากรระบบอยู่ที่ `resources\[resources]\[1nfx]` (`1nfx_weaponskin`, `1nfx_inventory`, `1nfx_assetsimg`), ทรัพยากรอาวุธอยู่ที่ `resources\[resources]\[weapon]` (`weapon_core`, `weapon_<id>`), และทะเบียนไอเทมอยู่ที่ `resources\[core]\1nfx_core\items.json` (ใช้ `-LiteralPath` ทุกครั้งใน PowerShell!) สำหรับโฟลเดอร์ศึกษาภายนอก (ถ้ามีในเครื่อง) ใช้ดูแนวทางเท่านั้น ห้ามนำไฟล์ โมเดล หรือ texture ของผู้อื่นมาใส่ในงานของเราเด็ดขาด

## Original intro

สร้างชุดอาวุธใหม่สำหรับเซิร์ฟเวอร์ `[1nfx]` จากสเปกเดียว ได้โมเดล, texture, ไอคอน, particle (`.ypt` ที่ออกแบบเอง), ภาพเต็มจอ, เสียง และไฟล์เชื่อมระบบ

Particle คือส่วนที่ผู้ใช้ให้ความสำคัญที่สุดและต้องการงานละเอียด ทุกชุดต้องมี effect ของตัวเองอย่างน้อย Hold, Hit และ Kill ที่ออกแบบตาม `references/particles.md` มีอย่างน้อยหนึ่ง layer ที่เป็นเอกลักษณ์ของชุด build ต้องได้ `RESULT ok` โดยไม่เหลือ `WARN` ที่อธิบายไม่ได้ และต้องเปิดดูภาพ preview กับภาพ sprite ด้วยตาก่อนส่งงานทุกครั้ง

## Original reading table

| งาน | อ่าน |
| --- | --- |
| **[ด่านบังคับก่อนส่งงาน] ป้องกันบั๊กกระดูกเพี้ยน, เอฟเฟกต์หลุดไป `(0,0,0)` และหน่วยความจำรั่ว/เกมแครช (`.ydr` Skeleton + Lua Bone Guard + PTFX/Streaming Release)** | **`references/bone-and-memory-safety.md`** |
| **[ทางหลัก] ปั้นอิสระทุกทรง ทุกสไตล์ จากศูนย์ (`lib_weapon_craft.py` + `sculpt-forge` + 3D `Kill.Prop`)** | **`references/universal-sculpt-craft.md`** |
| เลือกสไตล์ (25 ตระกูล รวมถึง `street_arcade`, `street_racing`, `mono_street`, `mecha_armor`, `clean_lux`, `brick_modular`), กฎองค์ประกอบ 7 ข้อ, สี, ลวดลาย, ค่าใน `style` | `references/style-families.md` |
| งานคลีนระดับสตูดิโอ (ซิลูเอต `Poolcue`/`Bottle`, ขอบหล่อมน, สติกเกอร์เวกเตอร์ 2D `aspect_v`, สีกลางคืน, ลำดับชั้น VFX) | `references/clean-studio-craft.md` |
| ขนาด, งบ tris, bone, ช่องอาวุธ | `references/weapon-anatomy.md` |
| ปั้น, กฎโพลี Hero Brick/Stud, bake, shader, export | `references/modeling-pipeline.md` |
| แยกโมเดล AI เป็นอาวุธ, ค่าของแต่ละทรง, ปัญหาที่เคยเจอ | `references/modeling-pipeline.md` หัวข้อ `split_ai_set.py` และ `templates/ai-set.example.json` |
| ธีม particle, ออกแบบเอง, สูตร layer, sprite และ sheet หลายเฟรม, กฎ Hold/Hit/Kill, แกนของแต่ละช่วง, สิ่งที่พิสูจน์แล้ว, config ฝั่ง Lua | `references/particles.md` |
| สูตรคีย์เฟรมขั้นสูงจากไฟล์จริง (`twinkle_glints`, `emissiveKeys`, `accelKeys`, ริบบิ้น 2 ชั้น), กฎ `DamagePlayback` รายช่อง, `Kill.Prop` 3D Finisher, 4 ระดับ Shader/UV-Scroll (`.ycd`), และข้อผิดพลาดที่ห้ามทำซ้ำ | `references/vfx-weapon-field-study.md` |
| โครงสร้าง `.ypt`, หน่วยของค่า, ตารางเฟรมของ sheet, lint ตรวจอะไร, สเปกระดับล่าง, รายชื่อ texture ของเกม, คำสั่งทั้งหมดของ `ptfx.ps1` | `references/ptfx-format.md` |
| ภาพเต็มจอและเสียง | `references/screen-sound.md` |
| เชื่อมเข้าระบบ, พาธใน `mainserver` และ QA | `references/integration.md` |
| ปั้นผ่าน Antigravity, เครื่องมือ `blender` MCP ทั้ง 26 ตัว, กฎ `-LiteralPath`, โมเดลจาก AI | `references/antigravity.md` |
| สกินทั้งหมดในเซิร์ฟเวอร์, ชื่อที่ใช้แล้ว, สถิติจริง | `references/server-catalog.md` (รายการเต็มใน `server-catalog.json`) |

## Original hard rules

**ความปลอดภัยกระดูกและหน่วยความจำ (Mandatory Pre-Ship Gate).** ห้ามข้าม **`references/bone-and-memory-safety.md`** เด็ดขาด:
- โมเดล `.ydr` ต้องมี `Gun_Root` ที่ `(0,0,0)` identity, กระดูกลูกไม่ซ้อนทับที่ origin, `ChildParentIndices` เรียงชุดละ 4 คู่สำหรับ SIMD, `BlendWeights` ผลรวมเท่ากับ `1.0` พอดี, ไม่มี NaN normal และไม่มี orphan datablock ค้าง
- โค้ด Lua ต้องแยก `boneIndex` (`GetPedBoneIndex` / `GetEntityBoneIndexByName`) ออกจาก `boneTag` (`57005`, `28422`, `31086`), ต้องตรวจ `DoesEntityExist` และ `boneIndex ~= -1` พร้อม fallback ที่ปลอดภัยก่อนเรียก native ทุกครั้ง ห้ามปล่อยให้เอฟเฟกต์หรือ prop ไปโผล่ที่พิกัดโลก `(0,0,0)`
- ทุก streaming asset (`RequestNamedPtfxAsset`, `RequestModel`, `RequestAnimDict`, `RequestWeaponAsset`, `RequestStreamedTextureDict`) ต้องมี timeout และมีโค้ดปลดปล่อยหน่วยความจำ (`RemoveNamedPtfxAsset`, `StopParticleFxLooped` + `RemoveParticleFx`, `SetModelAsNoLongerNeeded` + `DeleteEntity`, `RemoveAnimDict`, `RemoveWeaponAsset`, `SetStreamedTextureDictAsNoLongerNeeded`) ครบทั้ง 5 จุดตัดสถานะ: สลับอาวุธ, สลับสกิน, เปลี่ยนร่าง Ped, ตาย/เกิดใหม่ และ `onResourceStop`

**ต้นฉบับ.** แนวสไตล์ใน `style-families.md` เป็นหมวดอ้างอิงทิศทางศิลปะและแรงบันดาลใจเท่านั้น (ไม่ใช่เมนูพรีเซ็ตตายตัว):

- ห้ามลอกโมเดล, โลโก้, ลายน้ำ, ชื่อชุด หรือมาสคอตเฉพาะของเขา
- ตั้งชื่อใหม่และออกแบบสัญลักษณ์ใหม่ทุกครั้ง ให้ต่างจากต้นแบบอย่างน้อยในรูปทรงหลักและลวดลายเด่น
- ห้ามใช้เครื่องหมายการค้าจริง เช่น ชื่อแบรนด์แฟชั่น, ทัวร์นาเมนต์, ตัวละครเกม

**ไฟล์ที่ล็อก.** Resource ที่มี `.fxap` ถูก Cfx escrow ห้ามถอดรหัส, ดึง หรือแก้ไฟล์ข้างใน ใช้เป็นตัวอ้างอิงได้แค่รายชื่อไฟล์ ตัวอย่างที่เปิดศึกษาได้คือ `weapon_elys`, `weapon_extreme`, `weapon_lego`, `weapon_white_rabbit`, `weapon_eclipse`, `weapon_halloween`, `weapon_flood_bite`, `weapon_effects`, `weapon_core` และห้ามคัดลอก dictionary ของผู้สร้างอื่นมาใช้ในงานใหม่

**ไฟล์ระบบ.** `new-skin.ps1` ไม่แตะไฟล์จริง การแก้ meta, config, `items.json` ต้องสำรองก่อน การรัน SQL และการรีสตาร์ตเซิร์ฟเวอร์ให้ผู้ใช้ยืนยัน

**ทำงานร่วมกัน.** Antigravity, Codex และ Claude Code แก้โฟลเดอร์นี้ได้พร้อมกัน ให้เช็กเวลาแก้ล่าสุดก่อนแก้ไฟล์ อย่าให้สอง agent ทำสกินเดียวกันพร้อมกัน ต้นฉบับ skill อยู่ที่ `.claude/skills/infrontofx/weapon-forge` ห้ามแก้สำเนาใน `.agents/skills/weapon-forge` โดยตรง เมื่อแก้ต้นฉบับเสร็จต้องรัน `scripts/sync-antigravity.ps1` ทุกครั้ง

**Particle.** สเปกที่ได้จาก `decompile` และภาพที่ได้จาก `textures` เป็นเอกสารศึกษา ห้ามนำ texture ของผู้สร้างอื่นไปใส่ในชุดของเรา และ `build` จะไม่ประกอบสเปกที่ decompile มาเว้นแต่ส่ง `-AllowDerived` ซึ่งใช้ได้กับไฟล์ที่เราสร้างเองเท่านั้น ชื่อ dictionary และชื่อ effect ต้องขึ้นต้นด้วย id ของชุด effect หนึ่งตัวมีได้ไม่เกิน 7 layer Hold กับ Hit เกาะกระดูกที่แกนไม่ตรงกับโลก ให้ใช้ `gravity` แทน `dir: "up"` (ดูตารางแกนใน `particles.md`) ธีมเป็นจุดเริ่ม ไม่ใช่งานสำเร็จ: งานขายต้องมี layer เอกลักษณ์ของชุดเสมอ

**รายงานตามจริง.** แยกให้ชัดว่าอะไรตรวจแล้วและอะไรยังไม่ได้ลองในเกม `.ypt` ที่ build ผ่าน `RESULT ok` คือโครงไฟล์ถูกและทุกค่าอยู่ในช่วงที่ไฟล์จริงใช้ ยังไม่ใช่ผลในเกม: ไฟล์ที่ตัวสร้างนี้ผลิตยังไม่เคยมีใครโหลดในเกม ภาพ preview เป็นการจำลอง เสียงที่สังเคราะห์ยังไม่มีใครฟัง ต้องให้ผู้ใช้ตัดสิน เมื่อผู้ใช้รายงานสิ่งที่เห็นในเกม ให้แก้ค่าเริ่มต้นในสูตรและอัปเดตหัวข้อ "สิ่งที่พิสูจน์แล้ว" ใน `particles.md`

## Original code style

Lua ที่เขียนเพิ่มให้เป็นไปตาม `infrontofx-skill`: 4 ช่องว่าง, double quotes, trailing comma, ไม่มีคอมเมนต์ใน Lua ที่ผลิต
