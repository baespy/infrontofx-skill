# Hard-Surface Craft (ปั้นอาวุธทุกสไตล์ให้ระดับสูงสุดใน Blender)

ใช้กับปืน ไม้เบส ขวด ไม้คิว มีด ดาบ และพร็อพถือมือ ต่อจาก `universal-sculpt-craft.md` (SDK, สเปกช่อง) และ `clean-studio-craft.md` (สี, แสง, กฎ bake) งานพองเนียนไป `sculpt-forge` ที่มาของสูตรดู `credits.md` ติดต่อ Blender สดดู `live-blender-mcp.md`

## 1. ลำดับงาน (ทุกสไตล์)

1. Blockout ก้อนสเกลจริงในกรอบช่อง (`weapon-anatomy.md`) ยังไม่ bevel ผ่านเมื่อ `qa_weapon.py --slot <slot>` ไม่มี error `dims` และ `review_shots.py --mode silhouette --tile 160` บอกชนิดอาวุธได้ทันที
2. Primary: ซิลูเอตและก้อนใหญ่ราว 60% ของมวล ใช้ mirror กับใบมีดและปืน 6 มุมต้องอ่านรูปทรงออก
3. Secondary: ร่อง panel ช่อง กระบัง ด้วย boolean ลึก 0.8–1.4 mm แล้ว stack (หัวข้อ 2) ผ่านเมื่อ QA ไม่มี `zfight`, `floating`, `degenerate`
4. Tertiary: รายละเอียดต่ำกว่า 4 mm (knurl, สกรู, ตัวอักษร) อยู่ใน texture ไม่ปั้นเป็นเมช
5. วัสดุและ bake ตามหัวข้อ 5 แล้ว Gate (หัวข้อ 7), `validate_model.py`, export

## 2. Modifier stack (`hardsurface_stack.py`)

ลำดับ Mirror, Boolean Union, Boolean Difference, Bevel, Weighted Normal, Triangulate (เฉพาะสำเนาส่งออก) รันบน scale ที่ apply แล้ว ชื่อ `HS_*` รันซ้ำแทนของเดิม

| ตัวแปร | ค่า |
| --- | --- |
| Mirror | แกน Y กับใบมีดและปืน; `use_clip` + merge 0.1 mm; ครึ่งที่ปั้นต้องเปิดที่ระนาบกระจก (ลบหน้าบนระนาบ) ไม่งั้นหน้าซ้อนและ non-manifold; ไม้เบสและไม้คิวไม่ใช้ |
| Boolean | cutter ใน collection `Cutters` (WIRE, ปิด render), adder ใน `Adders`; solver `EXACT` (4.2 มี `EXACT`/`FAST`, 5.x เพิ่ม `FLOAT`/`MANIFOLD`); cutter ปิดสนิท ล้ำผิว 0.5 mm ขึ้นไป ห้าม coplanar |
| Bevel | `ANGLE` 30° (หรือ `weight` เมื่อเลือกขอบเอง), clamp overlap, `harden_normals`, miter arc, profile 0.55 |
| Weighted Normal | `FACE_AREA`, weight 50, keep sharp; ต้อง smooth shading; ห้ามกับเมช custom normals จาก `sculpt-forge` |

| preset | รัศมี x segment | ใช้กับ |
| --- | --- | --- |
| `cnc` | 1.8 mm x 3 | เกราะ หล่อฉีด CNC เมคา ปืน ด้ามหุ้ม |
| `blade` | 1.0 mm x 2 | ใบมีด คมดาบ ผลึก |
| `toy` | 4.0 mm x 4 | ของเล่นไวนิล |
| `brick` | 0.55 mm x 1 | บล็อกตัวต่อ V-chamfer 45° |

```powershell
& $blender -b -t 10 --factory-startup --python-exit-code 1 -P hardsurface_stack.py -- --blend m.blend --objects Body --preset cnc --mirror Y --cutters Cut_A Cut_B --apply --triangulate --save m_final.blend
```

`--apply` ล้างเมช (merge 0.02 mm, dissolve degenerate, ลบ loose) ก่อนใช้ Weighted Normal และ Triangulate เพื่อให้ custom normals เป็นขั้นสุดท้าย แล้วรัน `qa_weapon.py` ทันที

## 3. ขนาดบนจอและงบ segment

กล้องบุคคลที่สาม 3.5 ม. จอ 1080p ≈ 330 px ต่อเมตร: 1 mm ≈ 0.33 px, 4 mm ≈ 1.3 px จึงมีกฎ "ต่ำกว่า 4 mm ไปอยู่ใน texture" (มีด 0.3 ม. ≈ 100 px, ไม้เบส ≈ 260 px)

| ชิ้นส่วน | Ø | segment |
| --- | --- | --- |
| สกรู หมุด | ต่ำกว่า 8 mm | 6–8 หรือแบนเป็น decal |
| ด้าม ห่วง | 25–32 mm | 12–16 |
| ก้านไม้คิว ลำกล้อง ก้านไม้เบส | 20–40 mm | 24 |
| หัวไม้เบส ขวด กระบอกฮีโร่ | 50–70 mm | 32 |

ใช้ทวีคูณ 4 หรือ 8 ทรงกระบอกปิดฝา n segment ≈ 4n−4 tris, bevel 3 segment ทำให้บล็อกหนัก 2.5–3 เท่า ใส่ความหนาแน่นที่ซิลูเอตและขอบ งบรวม 4,500–22,000 tris (`qa_weapon.py` เทียบตามช่อง)

## 4. ซิลูเอตและ topology

- ซิลูเอตอ่านได้ที่ 5% ของจอ; ก้อนใหญ่ 60%, กลาง 30%, เล็ก 10%; ความหนาและช่องลบไม่ต่ำกว่า 4 mm; จุดเด่นหนึ่งจุดนอกโซนมือจับ (±38 mm); อ่านได้จากข้างและบน; สี 3 ค่าตาม `clean-studio-craft.md` §4 ข้อห้ามดอกบัว กระบังยักษ์ หนามแปะอยู่ใน §8 ของไฟล์เดียวกัน
- n-gon ได้บนหน้าเรียบ ห้ามบนผิวโค้ง; pole อยู่บนที่เรียบ; ไม่มีสามเหลี่ยมยาวบางบนผิวโค้ง
- ขอบเกิน 60° เป็น UV seam ซ่อนด้านหลังหรือใต้ชิ้น; มุมตั้งแต่ 5 mm ต้อง bevel (ไม่มีขอบมน = ไม่มี rim light)
- shell แยกต้องซ้อนทะลุกันตั้งแต่ 2 mm หรือ union; ห้าม coplanar, ห้ามหน้าชนหน้า, ไม่มีชิ้นลอย; ลบ zero-area (ทำ NaN normal)
- UV: pack margin 4–8 px ที่ 1024, texel density spread ไม่เกิน 3 เท่า, ไม่ overlap

## 5. Wear, grime, decal ที่ bake เข้าลุค `emissive`

สีที่ bake คือหน้าตาในเกม จึงทำ wear เป็นสีในภาพ ไม่พึ่งการสะท้อน

| ชั้น | หน้ากาก (Cycles ตอน bake) | ค่า |
| --- | --- | --- |
| ฐาน | สีเดียวด้าน | ด้ามดำด้าน roughness ~0.4, metallic ไม่เกิน 0.25, coat ไม่เกิน 0.12 |
| edge wear | node Bevel (normal ต่างจาก Geometry Normal = ขอบนูน) คูณ noise เม็ดชิป | `_studio_rig(g)` ใน `lib_weapon_craft.py` คืน `edge` ให้, `pbr_clean_anodized(edge_hex=...)` ใช้แล้ว; ปริมาณ 0.2–0.3 งานคลีน, 0.3–0.45 ทหารหรือสตรีท, ไม่เกิน 0.5; เผยสีใต้สว่างกว่าฐานเล็กน้อย ไม่ใช้ metallic 1.0 |
| cavity grime | AO ระยะ 15 mm และ 3.8 mm (`occl`) | มืดลง 25–35% เฉพาะร่อง ไม่คูณทับเส้นเรืองแสง |
| roughness | noise ±0.1–0.2 บนโลหะที่ bake `pbr=True` | ไฮไลต์แตกตัว |
| decal | `render_vector_decal` 2048 px หรือ `DecalCanvas` + `aspect_v`; เส้นหลักกว้าง 4 mm ขึ้นไป | อยู่ใน atlas เดียว ไม่เพิ่ม draw call |
| แผ่นนูนจริง | เมชหนา 1.2 mm ขึ้นไป วัสดุเดียวกับตัว | ห้ามออฟเซ็ต 0 (z-fight) |

ก่อน bake: `world_strength` ราว 0.55, `exposure` ราว −0.45 (บทเรียน GLACIA v5)

## 6. สไตล์ (blockout, detail, material)

ใช้ได้กับทุกช่อง ปรับสัดส่วนตามช่อง ห้ามลอกชื่อ โลโก้ มาสคอตของผู้อื่น

| สไตล์ | Blockout | Detail | Material |
| --- | --- | --- | --- |
| Mecha | แผ่นเกราะซ้อน 3 ชั้น มุมตัด 45° ใหญ่ที่ซิลูเอต; ไม้เป็นกระบองหลายท่อน | `cnc` 1.8; ร่อง panel 0.8–1.2 mm; ช่องแสงเว้า 1–2 mm; สกรู decal | ขาว ดำ สีเน้น 40/35/15; เส้นเรือง 2.8–3.8 mm ฝังร่อง; wear 0.2–0.3 |
| Sci-fi | ผิวต่อเนื่อง โค้งยาวรัศมีเดียว ช่องแสงเป็นเส้นเว้า | `cnc` 1.4; slot ยาว | ดำอโนไดซ์ด้าน, แถบสีเน้น 2.8 mm; เรืองไม่เกิน 10% |
| Katana หรือใบมีด | ใบ 3 ช่วงเรียว (กลาง, kissaki) ด้ามยาวราว 1/4 กระบังเล็ก | `blade` 1.0; hollow grind 0.25–0.42; ร่องเลือดตื้น | ดามัสกัสหรือเหล็กด้าน; hamon เป็นไล่เฉดใน texture; ด้ามดำด้าน |
| Tactical | เหลี่ยมกะทัดรัด ปืนมีสไลด์ ด้าม ไกกัน; มีด tanto หรือ drop-point ด้ามเว้า 3 ร่องนิ้ว | `cnc` 1.4–1.8; ราง 2–3 ชิ้น; knurl และ Torx เป็น decal | คาร์บอนหรือดำด้าน + โลหะแปรง สีเน้นสีเดียว; wear 0.3–0.45 |
| Fantasy | จุดเด่นหนึ่งชิ้น (หัว, คริสตัล) ไม่เกิน 25% ของความยาว นอกโซนมือ ไม่กางข้าง | ลายสลักตื้นใน decal; อัญมณีหนา 1.2 mm | ทองหรือโครเมียมแปรง + หนังบุ; wear 0.3 |
| Organic | `sculpt-forge` SDF มี fillet ทุกรอยต่อ 3–12k tris | รัศมี 3–6 mm; ไม่ใช้ Weighted Normal | สีเรียบด้าน บล็อกใหญ่ 2–3 สี; custom normals เป็นขั้นสุดท้าย |
| Toy หรือน่ารัก | ทรงพอง ไม่มีมุมแหลม ชาร์มหนึ่งชิ้น | `toy` 4 mm หรือ SDF | เงาเป็นสีเย็นอิ่ม (ม่วงหรือน้ำเงิน) ไม่ใช่เทา; พาสเทลหรือมุก; wear 0 |
| Retro | ทรงกระบอกปลายกลม แถบโครเมียมหนา | `cnc` 2.4; เส้นคู่และตัวอักษรเป็น decal | ครีมหรือมิ้นต์ + โครเมียมแปรง; wear ที่ขอบ 0.3–0.5 |

## 7. Gate ก่อนส่งออก

```powershell
& $blender -b -t 10 --factory-startup --python-exit-code 1 -P qa_weapon.py -- --blend m.blend --slot knife --final --json qa.json
& $blender -b -t 10 --factory-startup --python-exit-code 1 -P review_shots.py -- --blend m.blend --out review.png
```

`qa_weapon.py` พิมพ์บรรทัดเดียว `@@QA_WEAPON {json}` exit 1 เมื่อมี error (`--strict` นับ warning) ทุก warning แก้หรือเขียนเหตุผลรับไว้ รอบภาพใช้ `solid`, `wire`, `silhouette` และต้องเปิดดูภาพจริง
