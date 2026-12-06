# Universal Bespoke Weapon Sculpting & Multi-Slot Anatomy Craft (ปั้นได้ทุกทรง ทุกสไตล์ จากศูนย์)

> **หลักการสำคัญสูงสุด:** สกิล `weapon-forge` **ไม่ใช่เมนูพรีเซ็ตตายตัวให้เลือก** แต่เป็นชุดเครื่องมือปั้น 3D, วาดลวดลายเวกเตอร์ 2D และประกอบวัสดุระดับสตูดิโอ (**First-Principles Bespoke Sculpting**) ที่รองรับครบ **ทั้ง 7 ช่องอาวุธ FiveM** (`poolcue`, `bottle`, `knife`, `machete`, `bat`, `knuckle`, `revolver`) และ **3D `Kill.Prop` Finisher** — สร้างได้ทุกแนวตั้งแต่คลีนสตรีทอาร์เคด/มอเตอร์สปอร์ต/โมโนป้ายโซ่, โกธิกโครเมียม-ทองสลักลาย, คาวาอี้ตุ๊กตาพอง/โบว์/คมคลื่นเมฆ/ของเล่นสัตว์เลี้ยง, เมคาสามสี/ดาบบีม, ไซไฟหลุมดำ, มังกร/ปีศาจ/จิ้งจอก/โอนิ/พยัคฆ์, ผลึกผีเสื้อ ไปจนถึงสายฟ้าฟาดและแนวลูกผสมใหม่ทั้งหมด

> **กฎต้นฉบับ (Strict Originality Rule):** แนวทางทั้งหมดในเอกสารนี้เป็นหลักวิศวกรรมทรง สัดส่วน และวัสดุเท่านั้น **ห้ามคัดลอกหรือใส่ชื่อแบรนด์ ชื่อร้านค้า ชื่อผู้สร้างอื่น โลโก้ ลายน้ำ มาสคอต หรือชื่อตัวละครที่มีลิขสิทธิ์ใด ๆ ลงในโค้ด โมเดล เท็กซ์เจอร์ หรือเอกสารเด็ดขาด** ทุกชุดต้องตั้งชื่อใหม่และสร้างสัญลักษณ์ต้นฉบับของเราเองทั้งหมด

---

## 1. โครงสร้างการทำงานแบบปั้นอิสระ (`lib_weapon_craft.py` Full SDK Map)

ทุกชุดสกินใหม่ให้เขียนสคริปต์เฉพาะชุดไว้ที่ `weapon_<id>/source/build_<id>.py` แล้วนำเข้า **`scripts/blender/lib_weapon_craft.py`** (ไม่ต้องพึ่งแพ็กเกจ Python ภายนอก — ใช้เฉพาะ `bpy`, `bmesh`, `mathutils`, `numpy`, stdlib ใน Blender 4.2.3 เท่านั้น):

```python
import os, sys
sys.path.insert(0, r"<project>\.claude\skills\infrontofx\weapon-forge\scripts\blender")
import lib_weapon_craft as wc
```

### สารบัญเครื่องมือประกอบอิสระใน `lib_weapon_craft.py`

| หมวด | เครื่องมือพร้อมใช้ | บทบาทและค่าคืนกลับ |
| --- | --- | --- |
| **ตัวสะสม & SDF** | `WeaponForge` (`put`, `put_object`, `put_sdf_smooth`) | สะสม `BMesh` แยกวัสดุ, ดึงชิ้นงานจาก `sculpt-forge` เข้าโครงกระดูก, หรือหลอมรูปทรงออร์แกนิกด้วย OpenVDB `VOXEL` Remesh + Smooth + Decimate ในตัว |
| **รูปทรงฐาน CAD** | `lathe`, `loft`, `blade_loft(..., hollow_grind=0.0)`, `glow_spine_strip`, `molded_box`, `sphere_prim`, `extrude_poly_2d`, `extrude_loops_2d`, `beveled_ring`, `tube_along_path(..., aspect=1.0)`, `helix_points` | คืน `BMesh` แบบ watertight พร้อมจัดเรียง normal ออกด้านนอก |
| **ฮาร์ดแวร์ซ้ำชุด** | `puffy_medallion`, `dangling_charm`, `sawback_row`, `rivet_row` | รับ `forge` เป็นอาร์กิวเมนต์แรก วางชิ้นหลายวัสดุลงโมเดลทันที |
| **โครงหลักคลีนเชิงพาณิชย์ (PRIMARY)** | **`sculpt_sleek_cue`**, **`sculpt_tactical_knife`**, **`sculpt_sleek_bat`**, **`sculpt_ball_chain_tag`** | สร้างโครง Poolcue ตรงเพรียว (`max_r <= 21 mm`, ไร้หัวดอกบัว), มีดยุคใหม่ด้ามเว้าร่องนิ้วจริง (`cyber_tanto`/`m9_bowie`/`karambit`/`stiletto_clean`), ไม้เบสบอลคลีน และป้ายห้อยโซ่ไข่ปลาโลหะ |
| **โครงหลักเฉพาะช่องอื่น** | `sculpt_knuckle_chassis`, `sculpt_pistol_chassis`, `sculpt_bottle_vessel` | รับ `forge`, สร้างโครงหลายวัสดุถูกสรีระ `weapon-anatomy.md` และคืน `dict` ของจุดยึด (`crest_anchor`, `muzzle`, `charm_anchor`, `r_fn`, ฯลฯ) เพื่อต่อยอดอิสระ |
| **ออร์แกนิก & แฟนตาซี *(ใช้เฉพาะเมื่อผู้ใช้สั่งแนวแฟนตาซี/มาสคอตชัด!)* ** | `sculpt_bow_3d`, `sculpt_wing_pair`, `sculpt_horn_pair`, `sculpt_crystal_cluster`, `sculpt_crown_3d`, `sculpt_drip_collar`, `sculpt_tsuka_wrap`, `sculpt_animal_ears`, `sculpt_flame_fin`, `sculpt_chain_links` | **ห้ามนำมาแปะหัว Poolcue แนวคลีนจนบานเป็นดอกบัว!** ใช้เฉพาะเมื่อโจทย์สั่งคทาเวท/ปีก/มาสคอต/มังกรชัดเจน |
| **เอนจินกราฟิก 2D (`render_vector_decal` & `DecalCanvas`)** | **`render_vector_decal`** (`2048px` TrueType + Vector via Windows `.NET`) + `DecalCanvas` (`gradient_stops`, `checker_band`, `hazard_stripes`, `circuit_traces`, `edge_gleam_fade`, ฯลฯ) | ใช้ **`render_vector_decal`** เป็นหลักสำหรับตัวอักษร/สติกเกอร์คมกริบ (แทนฟอนต์ 5×7 แตกหยาบ!) และ `DecalCanvas` สำหรับลาย SDF เฉพาะทาง |
| **วัสดุ PBR สตูดิโอคลีน (`MaterialKit`)** | **`setup_clean_studio`** + **`pbr_clean_ceramic`**, **`pbr_clean_anodized`**, **`pbr_knurled_grip`**, **`pbr_brushed_chrome`**, **`pbr_clean_frost_glass`**, **`pbr_inlay_glow`**, **`pbr_clean_decal`** (พร้อมชุด `pbr_metal`/`pbr_quilted_leather`/`satin`/`gloss` เดิม) | อบ `COMBINED` multi-bounce ด้วย `setup_clean_studio` ให้ขาวเป็นขาวบริสุทธิ์ ดำเป็นดำลึก โครเมียมเงาสมจริง ไร้จุด Voronoi เลอะเทอะ |
| **กรอบจอ & ส่งออก** | `ScreenCanvas` (`vignette`, `cloud_scallop_border`, `save_verified`), `render_showcase`, `render_dual_icons`, `finish_weapon`, `finish_kill_prop` | ตรวจ `center60_max_alpha == 0`, อบ `1024`/`2048` + DXT5 `.dds`, ไอคอนคู่ `96×96`, โครงกระดูก + Sollumz tag + `.ydr`/`.ytd` |

---

## 2. สเปกมิลลิเมตรแม่นยำ, โซนมือจับปลอดภัย & งบโพลีกอนทุก 7 ช่อง + `Kill.Prop`

ตัวเลขด้านล่างตรงตาม `references/weapon-anatomy.md`, `references/bone-and-memory-safety.md` และเกณฑ์ผ่าน `validate_model.py` (`fail=0, warn=0`):

| ช่องอาวุธ (`slot`) | แกนยาว & ทิศหลัก | ขอบเขตปลอดภัย X / Y / Z (มม.) | โซนมือจับปลอดภัย (`Grip Envelope`) | งบโพลีเป้าหมาย / เพดาน | กระดูกบังคับ |
| --- | --- | --- | --- | --- | --- |
| **`poolcue`** | `+Z` (ปลายบน, ส้นล่าง) | X,Y: `±22` (คลีน) / `±27` (ทั่วไป)<br>Z: **`-142 … +695`** *(เพดาน `-180…+780`)* | **`Gun_GripR`**: `Z ∈ [-38, +32]` (`Ø 27–32 มม.`)<br>**`Gun_GripL`**: `Z ∈ [+355, +465]` ที่ `(X=0, Y=0)` เรียบ 100% | `6,000–22,000 tris`<br>*(Cap `30,000`)* | 4: `Gun_Root`, `Gun_GripR`, `Gun_Main_Bone`, `Gun_GripL` |
| **`bat`** | `+Z` (หัวไม้บน, ลูกบิดล่าง) | X,Y: `±35` (หัวไม้ `Ø 62–70 มม.`)<br>Z: **`-140 … +670`** *(เพดาน `-180…+720`)* | **`Gun_GripR`**: `Z ∈ [-40, +160]` (`Ø 26–30 มม.`) ศูนย์กลาง `(0, 0)` | `6,000–20,000 tris`<br>*(Cap `30,000`)* | 3: `Gun_Root`, `Gun_GripR`, `Gun_Main_Bone` |
| **`bottle`** | `+Z`, คมมีด `+X` (ถ้าทำมีด) | X: `-42 … +36`, Y: `±18` (มีด) / `±36` (ขวด)<br>Z: **`-52 … +282`** *(เพดาน `-65…+310`)* | **`Gun_GripR`**: `Z ∈ [-36, +34]` ศูนย์กลาง `(0, 0)` (`Ø 26–30 มม.`), กระบังเหนือ `Z >= +34` | `5,500–20,000 tris`<br>*(Cap `30,000`)* | 3: `Gun_Root`, `Gun_GripR`, `Gun_Main_Bone` |
| **`knife`** | `+Z`, คมหัน `+X`, สัน `-X` | X: `-48 … +38`, Y: `±16.5`<br>Z: **`-52 … +238`** *(เพดาน `-65…+270`)* | **`Gun_GripR`**: `Z ∈ [-28, +28]` ศูนย์กลาง `(0, 0)` (`Ø 23–28 มม.`), ห่วงท้าย `Z <= -45` | `4,500–18,000 tris`<br>*(Cap `30,000`)* | 3: `Gun_Root`, `Gun_GripR`, `Gun_Main_Bone` |
| **`machete`** | `+Z`, คมหัน `+X`, สัน `-X` | X: `-38 … +48`, Y: `±18`<br>Z: **`-46 … +436`** *(เพดาน `-60…+490`)* | **`Gun_GripR`**: `Z ∈ [-38, +35]` ศูนย์กลาง `(0, 0)` (`Ø 26–32 มม.`), กระบัง `Z = +36…+68` | `7,000–24,000 tris`<br>*(Cap `30,000`)* | 3: `Gun_Root`, `Gun_GripR`, `Gun_Main_Bone` |
| **`knuckle`** | แบนในระนาบ **YZ**, บางสุดที่ **X**, ยาวตาม **Z** | X: **`+11 … +35`** (`หนา 18–22 มม.`)<br>Y: **`-62 … +24`**, Z: **`-66 … +98`** *(เพดาน `-75…+120`)* | **ห้ามกลับหัว 180°:** สันฝ่ามือเรียบอยู่ **`+Y` (`+12…+24 มม.`)**, รูนิ้ว 4 รู (`Y ≈ -24`) และหน้ากระแทก/หนามชี้ไป **`-Y` (`-49…-62 มม.`)** | `5,000–18,000 tris`<br>*(Cap `30,000`)* | 3: `Gun_Root`, `Gun_GripR`, `Gun_Main_Bone` |
| **`revolver`** | ปากกระบอก **`+X`**, บน **`+Z`**, ด้าม **`-Z`** | X: **`-118 … +244`** (`ยาว 320–365 มม.`)<br>Y: `±20`, Z: **`-129 … +92`** *(เพดาน `-140…+100`)* | ด้ามปืนต้องครอบ **`Gun_GripR (-94.8, -16.7, -61.4 มม.)`**, แกนลำกล้องตรง **`Gun_Muzzle (+246.8, 0, +38.9 มม.)`**, ศูนย์เล็งบนสไลด์สูงไม่เกิน `Z = +95 มม.` | `8,000–25,000 tris`<br>*(Cap `30,000`)* | 10 bones (`Gun_Root` … `Gun_Muzzle`, `Gun_Hammer`) |
| **`Kill.Prop`** | อาวุธปักพื้น/ตรา/หลุมดำ 3D | สเกลฉากจริง `0.4–2.4 ม.` ตามแนวคิด (origin ตรงฐานสัมผัสพื้น `Z = 0` สำหรับเสา/ดาบปักพื้น) | ไม่ได้ถือในมือ — เน้นเส้นเงาชัดกลางคืนและงบโพลีเบา | **`150–2,500 tris`**<br>*(Hard Cap **`4,000 tris`**)* | 3 bones (ใช้ `finish_kill_prop`, `bake=512`) |

> **กฎโซนมือจับ (Hand-Safe Ergonomic Rule):** ห้ามวางหนามแหลม, ปุ่มนูน, ห่วงโซ่ หรือจี้ห้อยในระยะ `±38 มม.` รอบ `Gun_GripR` และ `Z ∈ [+355, +465 มม.]` รอบ `Gun_GripL` บน `poolcue` — ให้วางป้ายห้อย/โบว์/จี้ไว้ที่ปลอกคอเหนือมือ (`Z >= +38 มม.`) หรือใต้ส้นด้าม (`Z <= -48 มม.`) เสมอ

---

## 3. วิศวกรรมพื้นผิว 3D, รัศมีลบมุม, Cavity AO & วัสดุกลางคืน

### 3.1 ตารางรัศมีลบมุม (`Edge Fillet Radii`) และระยะอ่านออกในเกม

รายละเอียดที่เล็กกว่า **`4.0 มม.`** จะเลือนหรือแตกลายคลื่นใน mipmap ระดับไกลของเท็กซ์เจอร์ `1024×1024` DXT5 ทุกชิ้นส่วนจึงต้องคุมสเกลและขอบมนตามภาษาทรง:

| ภาษาทรง / ชิ้นส่วน | รัศมีลบมุม (`fillet` / `bevel`) | จำนวน Segment | ค่า `sharp_deg` ตอน `finalize_mesh` | หมายเหตุวิศวกรรม |
| --- | --- | --- | --- | --- |
| **ก้อนอิฐโมดูลาร์ (`Brick`)** | `0.55 มม.` (`45°` V-chamfer) | `1` | `38°` | เว้น `gap = 0` ให้ร่องตัว V กว้าง `1.1 มม.` รับเงา AO โดยไร้แสงรั่ว |
| **ใบมีดโลหะ / คมดาบ / ผลึกคริสตัล** | `0.8–1.2 มม.` + `hollow_grind=0.25–0.42` | `1–2` | `36°–42°` | คม `+X` ต้องแหลมชัดและมีสัน `shinogi` รับเส้นวาว (`edge_gleam_fade`) |
| **เกราะหล่อฉีด / CNC / เมคา / ปืน** | **`1.4–2.4 มม.`** (`profile=0.55`) | `2–3` | `42°–48°` | รับ Rim Highlight นุ่มเนียนใต้ Dual-Softbox โดยไม่เป็นแท่งเหลี่ยมแข็ง |
| **ของเล่นไวนิล / คาวาอี้พอง / มาสคอต** | **`3.0–6.0 มม.`** หรือ OpenVDB SDF | `smooth_iters=4–6` | `58°–65°` | ห้ามมีมุมหัก `90°` บนชิ้นพอง ให้ใช้ `put_sdf_smooth` หรือ `sculpt-forge` |

### 3.2 กฎ Cavity AO และร่องรอยต่อใต้ `emissive.sps`

เพราะอาวุธ FiveM ใช้ `emissive.sps` (ไม่รับแสงเงาแบบไดนามิกของฉาก) มิติความลึกทั้งหมดต้องถูกอบลงในแผนที่สี `_d.dds` ตั้งแต่ต้น:
1. **ร่องรอยต่อจริง (`Seam Groove`):** เว้นขั้นหรือร่องลึก `0.8–1.4 มม.` ระหว่างชิ้นสีเดียวกัน (เช่น ร่องระหว่างปลอกคอกับก้าน, ระหว่างสไลด์กับโครงปืน, ระหว่างแผ่นเกราะเมคา) เพื่อให้ `ShaderNodeAmbientOcclusion` 2 ระยะ (`15 มม.` และ `3.8 มม.`) ใน `_studio_rig` วาดเงาซอกคมกริบ
2. **คุมพื้น AO ตามความสว่างของวัสดุ:**
   - วัสดุมืด/ซาติน/โลหะ/คาร์บอน/แลกเกอร์ (`satin`, `rubber`, `metal`, `carbon`, `damascus_steel`, `quilted_grip`, `velvet_lacquer`): ใช้พื้น AO `0.42–0.50` เพื่อแยกชั้นลึกชัด
   - วัสดุพาสเทล/มุก/แก้ว/คริสตัล (`crystal`, `pearl_iridescent`, `glass_shell`): ยกพื้น AO ขึ้นเป็น **`0.68–0.72`** เพื่อไม่ให้สีขาวมุกหรือชมพูอ่อนกลายเป็นสีเทาตุ่น
   - เส้นเรืองแสง (`emissive_core`, รอยแยกของ `obsidian_veins`): **ห้ามคูณทับด้วย AO** ให้ผสมหลัง AO เพื่อให้แกนพลังงานสว่างคมตัดกับซอกมืด
3. **กฎสีกลางคืน `70 / 20 / 10`:** โครงหลักคุมซิลูเอต `~70%`, สีรองแยกโซน `~20%`, จุดเรืองแสง `5–10%` ฝังในร่องหรือกรอบเข้ม (ไม่สว่างขาวทั้งชิ้นจนกลบดีเทลใต้ Bloom)

### 3.3 คู่มือเลือกใช้ `MaterialKit` ครบทั้ง 14 ชนิด (สมมาตรหน้า-หลัง `abs(N.y)`)

| เมธอดใน `MaterialKit` | ลุคพื้นผิวที่ได้หลังอบ `EMIT` | เหมาะกับงานสไตล์ไหน |
| --- | --- | --- |
| `satin(key, col_hex)` | พลาสติก/เซรามิกซาตินเนียนไร้จุดเลอะ | Street-Arcade, Mecha Armor, Cozy Pet, Clean Sci-Fi |
| `gloss(key, col_hex)` | ไวนิล/กระเบื้องเงาฉ่ำสเปกคูลาร์คม | Kawaii Plush/Candy, Classic Toy, โบว์/มาสคอต |
| `rubber(key, col_hex)` | ยางจับด้านนุ่มไม่สะท้อนแยงตา | ด้ามจับ `Gun_GripR` / `Gun_GripL`, ปุ่มกันลื่น |
| `metal(key, col_hex, floor)` | โครเมียม/ทอง/กันเมทัลแถบสะท้อนคู่ | โกธิกโครเมียม, ปลอกคอ, ห่วง, โซ่, กระบังมือ |
| `carbon(key, dark, sheen)` | ลายทอคาร์บอนไฟเบอร์เงาเฉียง | Motorsport, Mono Street, Tactical Pistol |
| `crystal(key, col_a, col_b)` | ผลึกแก้วไล่สีเหลือบขอบสว่าง | Crystal Butterfly, Frost/Prism Blade |
| `emissive_core(key, core, edge, boost)` | แกนพลังงานแกนขาวขอบสีเรือง | ดาบบีมเมคา, ศูนย์เล็ง, ร่องเลือดเรือง, หลุมดำ |
| `image_panel(key, img_path, mapping, ...)` | ฉาย `DecalCanvas` ลงทรงกระบอก (`cyl`) หรือระนาบ (`planar_xz`) พร้อม `flip_back=True` | ลายสติกเกอร์, ตารางหมากรุก, ลายเสือ, วงจร PCB, ลายสลัก, ใบมีดอโนไดซ์ |
| **`pearl_iridescent(key, a, b, c)`** | เหลือบมุก/โฮโลแกรมพาสเทล 3 เฉด | Pastel Jewel, Fairy/Butterfly, Kawaii Luxury |
| **`damascus_steel(key, dark, bright)`** | เหล็กตีทบคลื่นดามัสกัสเงาวาวขอบคม | Mythic Katana, Oni/Dragon Blade, Luxury Tactical |
| **`quilted_grip(key, col, stitch)`** | หนังเย็บบุนวมข้าวหลามตัดพอง 3D + ร่องตะเข็บ | Luxury Gothic Grip, Royal Chrome, Velvet Venom |
| **`obsidian_veins(key, stone, vein, core)`** | หินภูเขาไฟดำเงาแตกร่องลาวา/พลังงานเรือง | Demon/Oni/Dragon, Singularity, Volcanic Blade |
| **`velvet_lacquer(key, col, deep, coat)`** | แลกเกอร์เปียโนลึกฉ่ำเคลือบใสสเปกคูลาร์คม | Festival Lantern, Oni Black-Gold, Velvet Luxury |
| **`glass_shell(key, tint, edge, inner)`** | แก้ว/อะคริลิกใสจำลองความหนาขอบ Fresnel ปลอดภัยกับ `emissive.sps` | Bottle/Potion Vessel, Crystal Dome, Hologram Shell |

### 3.4 สูตรแก้สัดส่วน UV สำหรับ `DecalCanvas` (`aspect_v`)

ทุกฟังก์ชันวาดลายบน `DecalCanvas` ใช้พิกัด UV `[0..1] × [0..1]` — หากชิ้น 3D สูงยาวกว่าความกว้าง ต้องส่ง **`aspect_v = physical_height_V / physical_width_U`** เสมอเพื่อให้วงกลม ดาว ลายสลัก กลีบดอกไม้ หมุดย้ำ และเส้นวงจร `45°` ไม่ยืดเป็นวงรี:
- ปลอกก้าน `Poolcue` (`Ø 30 มม.` → เส้นรอบวง `0.094 ม.`, สูง `0.50 ม.`): `aspect_v ≈ 5.3`
- ใบมีด `Bottle`/`Knife` (กว้าง `0.036 ม.`, สูง `0.21 ม.`): `aspect_v ≈ 5.8`
- แผ่นสัน `Machete` (กว้าง `0.068 ม.`, สูง `0.38 ม.`): `aspect_v ≈ 5.6`
- ข้างสไลด์ `Revolver` (กว้าง `0.28 ม.`, สูง `0.048 ม.`): `aspect_v ≈ 0.17` (แนวนอนกว้างกว่าสูง!)
- พิมพ์ทับด้วย `MaterialKit.image_panel(..., mapping="planar_xz", flip_back=True)` เสมอเพื่อไม่ให้ตัวอักษรกลับซ้าย-ขวาบนฝั่ง `+Y`

---

## 4. สูตรประกอบโครงสร้างครบทั้ง 7 ช่องอาวุธ (`7-Slot Composable Blueprints`)

> ตัวอย่างด้านล่างคือ **โครงฐานประกอบอิสระ** ที่ผ่าน `validate_model.py` (`fail=0, warn=0`) ทุกช่อง — เปลี่ยนสมการ, ซ้อนชิ้น `sculpt_*`, เปลี่ยนลาย `DecalCanvas` และเปลี่ยนวัสดุ `MaterialKit` ได้ไม่จำกัด

### 4.1 `Poolcue` (`Z ∈ [-0.140, +0.695]`) — ไม้คิวคลีนเพรียว หรือ ไม้เท้า/หอกแฟนตาซี
- **สายคลีน (`max_r <= 0.022 ม.`):** `lathe` ก้านเรียว `r: 0.0175 → 0.0125` + ปลอกยางจับเรียบช่วง `Gun_GripR [-0.038..+0.032]` และ `Gun_GripL [+0.355..+0.465]` + ปลอกคอ 3 จุด + `puffy_medallion` ฝังเรียบที่ `Z = +0.085` + `dangling_charm` (หรือ `sculpt_chain_links`) ปลอดโซนอุ้งมือ + `DecalCanvas` (`mapping="cyl"`, `v_range=(0.08, 0.64)`).
- **สายแฟนตาซี/มาสคอต/โกธิก:** เพิ่ม `sculpt_crown_3d` / `sculpt_wing_pair` / `sculpt_crystal_cluster` / `sculpt_horn_pair` ที่ยอด `Z = +0.62..+0.72` และพันเกลียวด้วย `sculpt_chain_links(wc.helix_points(0.11, 0.34, 0.0185, turns=2.5))` หรือ `sculpt_drip_collar` เหนือปลอกคอ (เว้น `Gun_GripL` โล่งเสมอ!).

### 4.2 `Bat` (`Z ∈ [-0.140, +0.670]`) — ไม้เบสบอล / กระบองเมคา / คทาพอง
- ปั้นลำตัวด้วย `lathe` จากปุ่มส้นด้าม `r=0.022 (Z=-0.14)` → กริปเรียว `r=0.0135 (Z=-0.12..+0.08)` → ลำไม้พองเนียน `r=0.033 (Z=+0.34..+0.64)` → ปลายมน `Z=+0.67`
- เติมเอกลักษณ์ที่ช่วง `Z = +0.16..+0.62` (พ้นมือจับ): ลวดหนาม/โซ่ `sculpt_chain_links`, หยดสไลม์ `sculpt_drip_collar`, ครีบไฟ `sculpt_flame_fin`, แผ่นเกราะ `rivet_seam_plate`, หรือลาย `tiger_stripes` / `filigree_scroll` (`mapping="cyl"`, `aspect_v ≈ 2.6`).

### 4.3 `Bottle` (`Z ∈ [-0.052, +0.282]`) — เลือกได้ 3 โครง: มีดดีไซเนอร์, ขวดแก้ว/ฟลาสก์ หรือ คทาจิ๋ว
- **แบบ A (ขวดแก้ว / ฟลาสก์ / โพชัน / ขวดแตก):** เรียก 1 บรรทัดแล้วต่อยอด:
  ```python
  anc = wc.sculpt_bottle_vessel(forge, style="classic", # หรือ "flask", "potion", "jagged"
                                body_mat="body", glass_mat="glass", grip_mat="grip", trim_mat="chrome")
  forge.put(wc.sculpt_drip_collar(radius=anc["body_r"], max_drop=0.055, r_fn=anc["r_fn"]),
            "accent", wc.xform((0, 0, anc["belly_z"] + 0.04)))
  ```
- **แบบ B (มีดสั้นยุทธวิธี / มีดคมคลื่นเมฆ / วากิซาชิสั้น):** ด้าม `Z ∈ [-0.050, +0.032]` ที่ `(0, 0)` + `blade_loft(0.038, 0.280, shape_fn, hollow_grind=0.30)` + `glow_spine_strip(..., placement="edge")` + `puffy_medallion` ที่โคนใบมีด (`Z = 0.045`).
- **แบบ C (คทาจิ๋วสายหวาน/แฟนตาซี):** ด้ามเรียบถึง `Z = +0.16` + วงแหวน `beveled_ring` ที่ `Z = +0.215` + `sculpt_wing_pair("angel"|"butterfly")` + `sculpt_bow_3d` ที่คอคทา `Z = +0.155`.

### 4.4 `Knife` (`Z ∈ [-0.052, +0.238]`) — คารัมบิต / มีดพกคลีน / กริชผลึก
- ด้ามร่องนิ้วตรง `(0, 0)` ช่วง `Z ∈ [-0.032, +0.028]` + ห่วงท้ายนิ้ว `beveled_ring(0.017, 0.0115, 0.0045, plane="XZ")` ที่ `Z = -0.048` + ใบมีด `blade_loft(0.032, 0.236, shape_fn, hollow_grind=0.35)`
- สำหรับทรงคารัมบิตโค้ง: เลื่อน `x_sp, x_mid, x_ed` โค้งเป็นวงเสี้ยวด้วย `x_shift = 0.032 * (t ** 1.7)` (ห้ามเอียงช่วงด้าม `Z ∈ [-0.020, +0.028]` ออกนอก `(0, 0)`!).

### 4.5 `Machete` (`Z ∈ [-0.046, +0.436]`) — ดาบคาตานะ / ปังตอ / ดาบลำแสงเมคา / ดาบปีศาจ
- ด้ามวงรี `(rx=0.0135, ry=0.0105)` ช่วง `Z ∈ [-0.044, +0.036]` หุ้มเชือกญี่ปุ่นแท้ด้วย `wc.sculpt_tsuka_wrap(-0.040, 0.032, rx=0.0135, ry=0.0105, diamonds=5)`
- กระบังมือ (`tsuba` / guard) ช่วง `Z = +0.036..+0.052`: `extrude_poly_2d` หรือ `sculpt_wing_pair` + `sculpt_horn_pair`
- ใบดาบ `blade_loft(0.048, 0.434, shape_fn, steps=52, fuller_depth=0.0012, hollow_grind=0.32)` + เส้นพลังงาน `glow_spine_strip(0.048, 0.434, shape_fn, placement="spine"|"fuller"|"edge")` + ฟันเลื่อย `sawback_row` หรือครีบไฟ `sculpt_flame_fin`.

### 4.6 `Knuckle` (`X ∈ [+0.011, +0.035], Y ∈ [-0.062, +0.024], Z ∈ [-0.066, +0.098]`) — สนับมือ 4 ห่วงถูกทิศ 100%
```python
anc = wc.sculpt_knuckle_chassis(forge, style="tactical", # หรือ "luxury", "kawaii", "blade"
                                strike_studs="pyramid",  # หรือ "cone", "dome", "blade", "none"
                                body_mat="primary", trim_mat="chrome", grip_mat="grip",
                                accent_mat="accent", glow_mat="glow")
# เติมชิ้นเอกลักษณ์เฉพาะทางฝั่งหน้ากระแทก (-Y) หรือบนสัน (ห้ามวางหนามฝั่งฝ่ามือ +Y!)
forge.put(wc.sculpt_flame_fin(length=0.095, height=0.018, plane="YZ"),
          "glow", wc.xform((anc["x_center"], anc["strike_y"] + 0.002, -0.042)))
wc.dangling_charm(forge, anc["charm_anchor"], wc.molded_box(0.004, 0.011, 0.016, 0.001), tilt_deg=0.0)
```

### 4.7 `Revolver` (`X ∈ [-0.118, +0.244], Y ∈ [-0.020, +0.020], Z ∈ [-0.129, +0.092]`) — ปืนพกยุทธวิธี / ลูกโม่ / ปืนไซไฟ
```python
anc = wc.sculpt_pistol_chassis(forge, style="tactical", # หรือ "revolver", "scifi", "luxury"
                               has_optic=True, has_rail=True, has_comp=True,
                               body_mat="slide_decal", frame_mat="frame", metal_mat="chrome",
                               grip_mat="grip", accent_mat="accent", glow_mat="glow")
# ตกแต่งข้างสไลด์ (ไม่บังศูนย์เล็ง และคุมยอดสูงสุด Z <= 0.098 ม.!)
forge.put(wc.sculpt_wing_pair(span=0.036, chord=0.018, thickness=0.0038, style="mecha", gap=0.011),
          "accent", wc.xform((0.035, 0.0, anc["slide_top_z"] - 0.012), (0, 0, 90)))
wc.dangling_charm(forge, anc["charm_anchor"], wc.sphere_prim(0.006), chain_beads=3, tilt_deg=-15.0)
```

---

## 5. คู่มือปั้น 7 อาณาจักรภาพเชิงพาณิชย์ (`7 Major Commercial Visual Domains`)

ใช้สูตรด้านล่างเป็น **คลังชิ้นส่วนผสมอิสระ** (จับข้ามโดเมนได้ไม่จำกัด เช่น โกธิก + เมคา, พยัคฆ์ + มอเตอร์สปอร์ต, หรือ ผลึก + หลุมดำ):

### โดเมน 1: Clean Street / Arcade / Motorsport / Mono + Hangtag
- **ซิลูเอต:** กระชับตรงตามจริง (`Poolcue r <= 0.022 ม.`, `Bottle` มีดสันเกราะ `bolster <= 0.044 ม.`), ขอบหล่อมน `1.4–2.4 มม.` ทุกจุด
- **3D ซิกเนเจอร์:** `puffy_medallion` 1 จุดซ้ำทุกช่อง + `sawback_row` สันฟันเลื่อย + `dangling_charm` (ป้ายโซ่ไข่ปลาโลหะแบบ hand-safe) + `rivet_row`
- **2D กราฟิก (`DecalCanvas`):** `edge_gleam_fade` (ใบมีดไล่สีอโนไดซ์พร้อมลายแปรงและเส้นวาวคม), `checker_band` (Motorsport), `hazard_stripes`, `halftone_band`, `micro_barcode`, `graffiti_drips` (สตรีทหยดสี), `text` สั้นคมไม่เกิน 4 ตัวอักษร
- **วัสดุ (`MaterialKit`):** `satin` (ไร้จุด noise), `rubber`, `carbon`, `metal`, `image_panel(..., flip_back=True)`

### โดเมน 2: Luxury Gothic Chrome & Gold Filigree
- **ซิลูเอต:** คมสง่ามีซุ้มโค้ง ไม้กางเขนปลายบาน โซ่จริงพันเฉียง และมงกุฎยอดแหลม
- **3D ซิกเนเจอร์:** `sculpt_wing_pair(style="angel"|"bat")`, `sculpt_crown_3d(style="gothic"|"royal")`, `sculpt_chain_links(helix_points(...))` (โซ่ห่วงรีคล้องกันจริง 3D), `extrude_loops_2d` (กระบังกางเขนเจาะช่องโปร่ง)
- **2D กราฟิก (`DecalCanvas`):** `filigree_scroll(..., shadow_hex="#0c0c10")` วาดลายสลักโบราณสมมาตรพร้อมเงาร่องแกะสลัก
- **วัสดุ (`MaterialKit`):** `metal` (โครเมียมสว่าง `#e8ecf4` หรือทองแชมเปญ `#e2b85c`) + **`quilted_grip`** (ด้ามบุนวมข้าวหลามตัด) + **`velvet_lacquer`** (ดำเงาหรือแดงเบอร์กันดีเข้ม) + `emissive_core` แต้มเฉพาะแกนกลาง

### โดเมน 3: Kawaii Plush / Mascot / Candy / Cozy Pet + `sculpt-forge` OpenVDB SDF
- **ซิลูเอต:** พองมนไร้เหลี่ยมคม (`fillet 3–6 มม.`), ใบมีดคมคลื่นก้อนเมฆใน `blade_loft`:
  `x_ed = base_ed + 0.0038 * abs(math.sin(t * 5.0 * math.pi))`
- **3D ซิกเนเจอร์:** `sculpt_bow_3d(puffy=0.72, return_parts=True)` (โบว์ห่วงพองกลวง 3D + ปมแยกสี), `sculpt_animal_ears(style="cat"|"bunny"|"bear", return_parts=True)` (แยกหูชั้นนอก-ชั้นในสีชมพู), `sculpt_drip_collar` (น้ำตาลไอซิ่ง/ครีมหยด), `sculpt_bottle_vessel(style="potion")` (ขวดนม/โพชันหวาน)
- **วัสดุ (`MaterialKit`):** `gloss` ไวนิลหวาน, `satin` นุ่มสไตล์ตุ๊กตา (Cozy Pet ครีม-แทน-น้ำตาลอุ่น), **`pearl_iridescent`**, **`glass_shell`** (พื้น AO `>= 0.68` ไม่ให้สีพาสเทลตุ่น!)
- **เวิร์กโฟลว์ออร์แกนิก 2 ระดับ (OpenVDB SDF):**
  1. **หลอมในสคริปต์เดียว (`forge.put_sdf_smooth`):** รวม `sphere_prim` + `tube_along_path` + `sculpt_animal_ears` หลายชิ้นเข้า `forge.put_sdf_smooth(bms, "plush", voxel_size=0.0012, smooth_iters=4, target_tris=2000)` เพื่อละลายรอยต่อเป็นเนื้อพองเนียนเหมือนฟิกเกอร์ไวนิล
  2. **ปั้นมาสคอตจิบิเต็มตัว / ตัวอักษรพอง 3D ระดับมาสเตอร์ด้วย `sculpt-forge`:**
     - ปั้นชิ้นฮีโร่ด้วย `SculptBuilder` ในสกิล `sculpt-forge` (OpenVDB SDF → Decimate → Triangulate → **Transfer Normals จาก High-Poly เป็นขั้นตอนสุดท้าย!** บันทึก `.blend` ด้วย Blender 4.2.3 CLI เท่านั้น)
     - โหลดวัตถุนั้นเข้าสคริปต์ `build_<id>.py` ด้วย `bpy.data.libraries.load(...)` แล้ววางเชื่อมลงอาวุธด้วย **`forge.put_object(obj, mat_key, mat=wc.xform(...))`** (ห้ามรัน smooth/subsurf/decimate ซ้ำหลังโอน normal และคุมงบโพลีส่วนมาสคอต `1,500–4,500 tris`)

### โดเมน 4: Mecha Tricolor & Sci-Fi Singularity
- **ซิลูเอต:** แผ่นเกราะตัดเฉียงคมชัดเจน แยกร่องเกราะ (`0.8–1.2 มม.`), ดาบบีม/ดาบพลังงานสองคม (`blade_loft(..., double_edge=True, hollow_grind=0.38)`) + ช่องระบายความร้อน
- **3D ซิกเนเจอร์:** `sculpt_wing_pair(style="mecha")`, `glow_spine_strip(..., placement="center"|"edge")`, `sculpt_pistol_chassis(style="scifi", has_optic=True)`, `molded_box` ซ้อนชั้นเกราะ, `rivet_row`
- **2D กราฟิก (`DecalCanvas`):** `rivet_seam_plate` (แผ่นเกราะตอกหมุดมีขอบวาว), `circuit_traces` (เส้นวงจร PCB มุม `0°/45°/90°` + จุด via เรือง), `grid_lines`, `micro_barcode`, `text` โค้ดยูนิต (`UNIT-01`, `MK-4`)
- **วัสดุ (`MaterialKit`):** ขาวเซรามิก `satin("#f4f6fa")` + แม่สีสามสี (`#1c54d8`, `#e0282e`, `#ffd028`) หรือ Sci-Fi Singularity (`obsidian_veins` ดำ-ม่วง-ไซอัน + `emissive_core`) + `carbon`

### โดเมน 5: Mythic Beast (Dragon / Demon / Kitsune / Oni / Tiger)
- **ซิลูเอต:** ดาบโค้งคาตานะ (`x_shift = -0.018 * (t ** 2.1)`), คมหักเขี้ยว, หอกมังกร, หรือสนับมือกรามอสูร
- **3D ซิกเนเจอร์:** `sculpt_horn_pair(style="oni"|"dragon"|"ram")` (เขามีปล้องนูนหรือกิ่งเขามังกร), **`sculpt_tsuka_wrap`** (เชือกพันด้ามดาบญี่ปุ่นลายข้าวหลามตัดสานสลับบน-ล่างจริง!), `sculpt_flame_fin` (ครีบไฟสันดาบ/กระบัง), `sculpt_animal_ears(style="fox")` (หูจิ้งจอกคิตสึเนะ), `sculpt_chain_links`
- **2D กราฟิก (`DecalCanvas`):** **`tiger_stripes`** (ลายพยัคฆ์ปลายแหลมพลิ้วพร้อมเส้นทองแกนกลาง), **`petal_scatter`** (กลีบซากุระเว้าปลาย), `wave_stripes`
- **วัสดุ (`MaterialKit`):** **`damascus_steel`** (ใบดาบเหล็กพับลายน้ำ), **`obsidian_veins`** (หินดำแตกรอยลาวา/ไฟ), **`velvet_lacquer`** (แลกเกอร์ดำ-แดงเลือดหมู), `metal` ทองโบราณ, `emissive_core`

### โดเมน 6: Crystal Butterfly & Sky-Lightning Elemental
- **ซิลูเอต:** ใบมีดเหลี่ยมเจียระไน (`double_edge=True, hollow_grind=0.45`) หรือไม้คิวเพรียวตัดเส้นสายฟ้าวิ่งเลียบก้าน
- **3D ซิกเนเจอร์:** **`sculpt_crystal_cluster`** (กลุ่มแท่งผลึก 6 เหลี่ยมปลายเอียงไม่สมมาตร), `sculpt_wing_pair(style="butterfly")`, `tube_along_path` เส้นสายฟ้าซิกแซกพันก้าน, `glow_spine_strip(..., placement="fuller")`
- **2D กราฟิก (`DecalCanvas`):** `lightning_veins` (แขนงสายฟ้าแกนขาว-ขอบฟ้า), `edge_gleam_fade` เฉดปริซึมรุ้ง, `star` ดาว 4–8 แฉก
- **วัสดุ (`MaterialKit`):** `crystal`, **`pearl_iridescent`**, **`glass_shell`**, `metal` เงิน-ทอง, `emissive_core` (`boost=1.30`)

### โดเมน 7: 3D `Kill.Prop` Finishers (`150–2,500 tris`, Hard Cap `<= 4,000 tris`)
ใช้ `wc.finish_kill_prop(forge, mats, "w_fx_<id>_finisher", out_dir, ydr_dir=stream_dir, bake=512)` ปั้นวัตถุ 3D ประกอบเอฟเฟกต์สังหาร (สอดคล้องกับโครงสร้าง `Kill.Prop` ใน `references/vfx-weapon-field-study.md` และเพดานหน่วยความจำ `references/bone-and-memory-safety.md`):
- **ดาบยักษ์ปักพื้น (`sword_drop`):** `blade_loft(0.0, 1.45, ..., steps=20, double_edge=True, hollow_grind=0.35)` + กระบัง `sculpt_wing_pair(span=0.32, layers=1, feathers=4)` + ด้าม `lathe` + `glow_spine_strip` (รวม `~1,400 tris`, ปลายปักที่ `Z=0`)
- **หลุมดำซิงกูลาริตี้ (`black_hole`):** แกนดำสนิท `sphere_prim(0.32, seg_u=20, seg_v=14)` (`satin("#040408")`) + แหวน `beveled_ring` เอียง 2–3 ระนาบ (`emissive_core` ไซอัน-ม่วง) + แผ่นจานวน (รวม `~1,200 tris`)
- **กางเขนโครเมียมโกธิก (`chrome_cross`):** `extrude_poly_2d` ทรงกางเขนปลายบานสูง `1.6 ม.` + `sculpt_chain_links` พันเฉียง (ลด `seg=10, tube_seg=5` ให้เบา) + แกนเรือง (รวม `~1,800 tris`)
- **ตราติดปีก / ผลึกยักษ์ (`winged_emblem`):** `sculpt_crystal_cluster(count=5, main_height=1.1, base_r=0.22)` + `sculpt_wing_pair(span=0.65, layers=1)` (รวม `~1,600 tris`)
- **กฎ Lua คู่กัน:** ทุก `Kill.Prop` ต้องมีอายุลบตัวเอง (`DeleteEntity`), คืน `SetModelAsNoLongerNeeded` ทันทีหลังสร้าง, และจำกัดพร้อมกันไม่เกิน `12` ชิ้น (ดู `references/bone-and-memory-safety.md`)

---

## 6. ด่านตรวจรับและกฎเหล็กก่อนส่งงาน (`Mandatory Pre-Ship Gate`)

1. **เปิดดูด้วยตาทุกมุมก่อนส่งออก:** รัน `--preview` → เปิดตรวจภาพ `render_showcase(..., yaw_deg=0)` และ `yaw_deg=55` (3/4 view) + แผ่นลาย `DecalCanvas` + เท็กซ์เจอร์หลังอบ `_d.png` + ไอคอนคู่ `96×96` (ห้ามผ่านงานจากเลขล้วน!)
2. **ตรวจโครงสร้าง 3D & ไบนารี 100%:**
   - `scripts/blender/validate_model.py` → **`RESULT fail=0`** (และไม่มี WARN ที่อธิบายไม่ได้)
   - `scripts/inspect-ydr.ps1 -Path <file.ydr> -Slot <slot>` → **`RESULT fail=0`** ทั้งไฟล์หลักและ `_hi.ydr`
   - ล้าง orphan datablocks ใน Blender (`orphans_purge`) และบันทึก `.blend` ด้วย **Blender 4.2.3** เท่านั้น
3. **เชื่อมโยง VFX & ขอบจอให้ครบชุด:** ออกแบบ `.ypt` Hold/Hit/Kill ตามคู่มือล่าสุดใน `references/particles.md` (ตรวจด้วย `ptfx.ps1 lint` จน `RESULT ok`, `0 errors / 0 warnings`) และขอบจอ `1920×1080` ผ่าน `ScreenCanvas.save_verified` หรือ `render_clean_screens.py` (ดู `references/screen-sound.md`) ที่รับประกัน `center60_max_alpha == 0`
4. **ข้อบังคับฮาร์ดแวร์เครื่องนี้:** รัน Blender ด้วย **`-t 10`** เสมอ ไม่เกิน 3 โปรเซสพร้อมกัน (แนะนำรันทีละ 1 โปรเซสตามลำดับเพื่อป้องกันเครื่องดับ)
5. **ความเป็นต้นฉบับ 100%:** ตรวจซ้ำว่าไม่มีชื่อแบรนด์/ผู้สร้างอื่น/ตัวละครมีลิขสิทธิ์หลงเหลือในชื่อไฟล์ โมเดล เท็กซ์เจอร์ หรือโค้ดแม้แต่คำเดียว
