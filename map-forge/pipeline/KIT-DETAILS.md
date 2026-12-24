# Map Kit: ชุดทำแมพ FiveM / GTA V

ชุดนี้คือวิธีทำแมพของเรา (skill) พร้อมสคริปต์และเครื่องมือทั้งหมด ใช้ได้ทั้งกับ AI agent (Claude Code อ่าน `skills/*/SKILL.md`) และคนที่รันคำสั่งเอง

ทำอะไรได้บ้าง
- วางของลงแมพ (.ymap) โดยตรวจกับแมพจริงของเซิร์ฟเวอร์และแมพเกมเดิม: พื้นจริง ของทับกัน archetype มีจริง ไฟล์อ่านกลับได้
- สร้างพื้นที่ใหม่ (ลาน เวที ตึก) = โมเดล .ydr + collision .ybn + .ytyp, สร้าง MLO (ห้อง ประตู portal), ถนนที่ต่อกับถนนเกม (+ path node ของ NPC), ไฟถนน/ไฟป้าย/ไฟในตึก, LOD/SLOD
- ตรวจแบบที่เกมเห็นจริง (`map_game_check`): โมเดลไม่ได้ลงทะเบียน, ลำดับ LOD, หน้าโมเดลกลับด้าน, พื้นเกมโผล่ทะลุ, interior ของเกมที่ยังไม่ปิด, ไฟสว่างพอแต่ไม่จ้า
- เรนเดอร์ภาพพรีวิวด้วย texture จริงของเกม (กลางวัน ระดับสายตา กลางคืน มุมบน) ไว้ให้คนตัดสิน
- สร้าง prop ที่ใช้ในแมพ (skill `prop-pipeline`)

สิ่งที่ต้องรู้ก่อน: **ผ่าน gate ไม่ได้แปลว่าพร้อม** ภาพจากในเกมจริง (กลางวัน กลางคืน ระดับสายตา ขอบ และในห้อง) เป็นตัวตัดสินสุดท้ายเสมอ อ่าน `LESSONS.md` ก่อนเริ่มงานแรก

## โฟลเดอร์

```
map-kit/
  docs/map-kit-details.md  ไฟล์นี้
  docs/LESSONS.md      บทเรียนจากงานจริง: กับดักไฟล์, เหตุที่ gate ผ่านแต่ในเกมพัง, หลักการออกแบบ
  skills/
    map-pipeline/      SKILL.md (วิธีทำงานทั้งหมด) + scripts/ + reference/ (lights, lod, road, mlo-building, render-and-beauty)
    prop-pipeline/     SKILL.md + scripts/ (สร้าง prop .ydr/.ytyp ผ่าน Blender + Sollumz)
  tools/
    cw/                เครื่องมือ C# เล็กๆ บน CodeWalker.Core (ใส่ DLL ของ CodeWalker ไว้ที่นี่)
    mapcol/            สร้าง/พิสูจน์ collision .ybn
    lightcheck/        วัดแสงกลางคืนบนพื้นที่เดินได้
    lit-proof/         ตรวจซ้ำกฎ "lit" ว่าส่วนที่ถูกตัดออกเดินถึงจริงไหม
    declutter/         ลบ prop ข้างถนนของเกมออกจากแมพแบบระบุตัว (ขั้นสูง)
```

## ต้องติดตั้งเอง (ไม่ได้แนบมา เพราะเป็นของคนอื่นหรือใบอนุญาตไม่ให้แจกต่อ)

| ของ | รุ่นที่เราใช้ | ที่มา |
|---|---|---|
| Windows 10/11 + .NET Framework 4.8 (มี `csc.exe` ในตัว) | | มากับ Windows; สคริปต์ build ไฟล์ `.cs` เองตอนรันครั้งแรก |
| GTA V (Steam หรือ Rockstar) | build ปัจจุบัน | ตั้ง `EZ_GTA_DIR` ถ้าไม่ได้อยู่ที่ `C:/Program Files (x86)/Steam/steamapps/common/Grand Theft Auto V` |
| CodeWalker (ใช้ `CodeWalker.Core.dll`, `SharpDX*.dll`) | 30 dev46 | https://github.com/dexyfex/CodeWalker (releases) แล้วก๊อป DLL ทั้งหมดของมันมาไว้ใน `tools/cw/` หรือตั้ง `EZ_CW_DIR` |
| Blender | 5.1 | https://www.blender.org/download/ ตั้ง `BLENDER` เป็น path ของ `blender.exe` |
| Sollumz (add-on ของ Blender สำหรับไฟล์ GTA V) | 2.8.3 | https://github.com/Sollumz/Sollumz (releases) ติดตั้งใน Blender ตัวเดียวกัน |
| Python | 3.12 | https://www.python.org หรือ `uv` (https://docs.astral.sh/uv/) |
| แพ็กเกจ Python | | `pip install numpy pillow scipy opencv-python shapely` (เพิ่ม `lupa` สำหรับ declutter, `torch` ถ้าใช้ `upscale.py`) |
| Node.js | 20 ขึ้นไป | https://nodejs.org (ใช้แค่ `tools/cw/build-ytyps.js`) |
| ssh client | OpenSSH | มากับ Windows; ใช้เฉพาะ `map_snapshot.py` ดึงแมพจากเซิร์ฟเวอร์ (อ่านอย่างเดียว) |
| .NET 8 SDK + Roslyn csc | | เฉพาะ `tools/declutter` |

แมพของเกม (.rpf/.ydr ที่แตกจากเกม) และแมพของเซิร์ฟเวอร์อื่น ไม่ได้แนบมา สคริปต์อ่านจากเกมในเครื่องคุณและจากเซิร์ฟเวอร์ของคุณเอง

## ตั้งค่า (environment variables)

| ตัวแปร | ใช้ทำอะไร | ค่าเริ่มต้น |
|---|---|---|
| `EZ_CW_DIR` | โฟลเดอร์ที่มี `CodeWalker.Core.dll` + `SharpDX*.dll` + exe ใน `tools/cw` | `<kit>/tools/cw` |
| `EZ_GTA_DIR` | โฟลเดอร์ GTA V | path ของ Steam |
| `BLENDER` | `blender.exe` | `C:/Program Files/Blender Foundation/Blender 5.1/blender.exe` |
| `EZ_SNAPSHOT_ROOT` | ที่เก็บ snapshot แมพของเซิร์ฟเวอร์ | `~/map-kit-data/map-snapshot` |
| `EZ_SERVER_SSH` | `user@host` ของเครื่องเกม เช่น `<SSH_USER>@<SERVER_HOST>` | (ต้องตั้ง) |
| `EZ_SERVER_KEY` | ไฟล์ ssh key (ไม่ตั้งก็ได้ถ้าใช้ ssh-agent / `~/.ssh/config`) | |
| `EZ_SERVER_ROOT` | โฟลเดอร์บนเครื่องเกมที่มี `server.cfg` และ `resources/` เช่น `<YOUR_FIVEM_SERVER>` | (ต้องตั้ง) |
| `EZ_PROP_PACKS` | resource ที่ไม่มี ymap แต่โมเดลถูก ymap อื่นวาง (คั่นด้วย `,`) | ว่าง |
| `EZ_EXPECT_FILES` | ชื่อไฟล์ที่ต้องเจอใน snapshot (กันดึงผิดเซิร์ฟเวอร์) | ว่าง |
| `STUDIO_FAST` | ปล่อยว่างไว้ได้ (ตัวเร่งความเร็วภาษา Rust ไม่ได้แนบมา สคริปต์ใช้ Python แทนเอง) | |

cache และ exe ที่ build เองจะอยู่ใน `%LOCALAPPDATA%/infrontofx/` (ลบทิ้งได้ หลังเกมอัปเดตควรลบ `maprender/cache`)

ทดสอบว่าติดตั้งครบ (ประมาณ 10 วินาที ไม่ต้องใช้เกมหรือ Blender):

```
python -I skills/map-pipeline/scripts/selftest.py <โฟลเดอร์ทำงานว่างๆ>
```

ต้องจบด้วย `ok` และ exit 0

## ขั้นตอนทำแมพตั้งแต่ไอเดียจนเห็นในเกม

1. **ไอเดีย → ภาพอ้างอิงจริง** หาภาพสถานที่จริงหรือเกมที่ทำดี (ไม่ใช่ภาพ AI) แล้วเลือกทิศทางก่อน
2. **ภาพผัง (layout picture)** วาดผังจากมุมบนบนพิกัดจริง ใช้เต็มบล็อก ทุกพื้นที่ต้องมีหน้าที่ ถนนเข้าออกจากทุกฝั่ง ให้คนตัดสินผังก่อนสร้าง
3. **snapshot แมพจริง** `python -I skills/map-pipeline/scripts/map_snapshot.py` (อ่านอย่างเดียว) ได้ `latest.json` ที่ชี้ไป `world_live.csv`
4. **หาที่และสร้าง**
   - หาจุดว่างและเรียบ: `map_find_spot.py`
   - สร้าง prop/ชิ้นส่วน: `skills/prop-pipeline` (`build_prop.py`, `build_kit.py`)
   - วางของ: `map_build.py spec.json` / พื้นที่ใหม่: `map_area.py` / MLO: `map_mlo.py` / ถนน: `map_road.py` / ไฟ: `map_lights.py` / พื้นที่ใหญ่ใส่ LOD: `map_lod.py`
5. **gate อัตโนมัติ** `map_gate.py` (รันโดย map_build เอง) แล้ว `map_game_check.py check --stream <stream> --scene <scene csv> --live <snapshot>/files` ต้อง exit 0
6. **ภาพพรีวิว** `map_render.py <build dir>` (texture จริง: กลางวัน ระดับสายตา กลางคืน มุมบน) ไล่ checklist ใน `reference/render-and-beauty.md` แก้จนผ่านแล้วค่อยให้คนดู พร้อมป้าย "ภาพเรนเดอร์ ไม่ใช่ภาพในเกม"
7. **ลงเซิร์ฟเวอร์ทดสอบ** ใส่ `.ytyp` ใน `DLC_ITYP_REQUEST` และ `files{}` ของ fxmanifest (ไม่ใส่ = เห็นแค่หมอกเทา) ปิด interior ของเกมที่ทับด้วย `DisableInterior`
8. **ภาพจากในเกม** เดินถ่ายกลางวันและกลางคืน ระดับสายตา ทุกขอบ ทุกห้อง และวัด FPS ถ้าภาพในเกมกับ gate ขัดกัน ภาพในเกมชนะ

ก่อนปิดหรือลบแมพเดิม: `map_borrow.py <resources root> <map resource>` ก่อนเสมอ (exit 3 = มีระบบอื่นยืมโมเดล/texture ของมันอยู่)

## เครื่องมือทีละตัว

สคริปต์ Python รันด้วย `python -I <script>` ใช้ path แบบ `/` วิธีใช้ละเอียดอยู่ในหัวไฟล์ของแต่ละตัวและใน SKILL.md

**skills/map-pipeline/scripts: งานหลัก**
- `map_snapshot.py [out]` ดึงไฟล์แมพทุก resource ที่เปิดอยู่จากเซิร์ฟเวอร์ (อ่านอย่างเดียว) เป็น `world_live.csv`
- `snapshot_readback.py [snapshot]` ตรวจว่า ymap ทุกไฟล์ใน snapshot อ่านกลับได้ครบทุก entity
- `map_build.py spec.json` spec → .ymap → อ่านกลับด้วย CodeWalker → gate → ภาพพรีวิว
- `map_gate.py` gate ของ ymap: readback, archetypes, ground, overlap, extents, names, txd (map_build เรียกให้)
- `map_game_check.py check ...` ตรวจสิ่งที่ gate มองไม่เห็นแต่เกมเห็น (registered, ymap, lodorder, drawn, decals, reflectance, white, lit, facing, interiors)
- `map_area.py area.json` พื้นที่ใหม่: .ydr + collision .ybn แบบ world-space + .ytyp แล้วเข้า gate
- `map_find_spot.py <world.csv> <model> x y --radius 30` หาจุดที่ว่างและเรียบใกล้จุดที่ให้
- `map_borrow.py <resources root> <resource>` ใครยืม asset ของแมพนี้อยู่บ้าง
- `map_mlo.py spec.json [--mutations]` MLO: ห้อง portal entity set, collision ภายใน, instance (`map_mlo.py demo <dir>` ลองแบบสองห้อง)
- `mlo_building.py`, `mlo_shell.py`, `mlo_geom.py`, `mlo_gate.py`, `mlo_render.py` ตึก MLO จริง (ผนัง กระจก ประตู) พร้อม gate และภาพ
- `map_road.py road.json [--mutations]` ถนนที่ต่อกับถนนเกม + path node รถ (`road_geom.py`, `road_lib.py`, `road_ynd.py`, `road_render*.py` เป็นตัวช่วย)
- `map_lights.py lights.json [--mutations]` ไฟในโมเดล + ไฟระยะไกล (LODLights); `light_ref.py` ช่วงค่าไฟจริงของเกม, `light_render.py` ภาพกลางคืน, `lodlights.py` เขียน/อ่าน LODLights
- `map_lod.py spec.json` สร้าง LOD/SLOD; `lod_gate.py` ตรวจ, `lod_mesh.py` ทำ mesh (ใน Blender), `lod_preview.py` ภาพแต่ละระยะ, `lod_rules.py`/`lod_measure.py` กฎ LOD ที่วัดจากเกม
- `map_render.py <build dir>` ภาพด้วย texture จริงของเกม (`render_assets.py`, `render_blender.py` เป็นตัวช่วย)
- `map_preview.py` ภาพพรีวิวแบบเร็ว (มุมบน + oblique + แผ่นรวม)
- `map_catalog.py search <คำ>` ค้น prop ของเกมและของเซิร์ฟเวอร์สำหรับตกแต่ง
- `ymap_entities.py` อ่าน entity ของ ymap จากไฟล์ดิบ และซ่อม ymap ที่ block แตก (`fix`)
- `mapkit.py` ไลบรารีกลาง (bridge ไป CodeWalker, เรขาคณิตโลก, ความสูงพื้น); ไฟล์ `.cs` (MapKit, MapVanilla, MapMlo, MloNear, light_dump, lod_probe, road_kit, render_assets) ถูก build อัตโนมัติด้วย csc
- self-test: `selftest.py`, `game_check_selftest.py --fast`, `lod_selftest.py <out>`, `lodlights_selftest.py`, `readers_selftest.py`, `region_selftest.py` (บางตัวอ้างข้อมูลงานของเรา จะข้ามหรือขอ path เอง)

**skills/prop-pipeline/scripts: prop ที่วางในแมพ**
- `build_prop.py spec.json` จาก mesh/turnaround → .ydr + .ytyp ที่ตรวจแล้ว + แผ่นให้คะแนน
- `build_kit.py kit.json` ชุดชิ้นส่วนแบบ modular ทั้งชุด; `kit_gate.py` ตรวจว่าต่อกันสนิท, `kit_txd.py` รวม texture เป็น .ytd เดียว, `kit_render.py` ภาพ
- `propkit.py` (แกนส่งออกผ่าน Sollumz), `prop_verify.py` อ่านกลับใน Blender ใหม่, `prop_gate.py` gate + แผ่นให้คะแนน
- `turnaround.py`, `relief.py` ภาพหน้า/ข้าง/หลัง → โมเดลที่มีรายละเอียดจริง; `texgen.py`, `textures.py`, `bc1.py` texture และ DDS; `upscale.py` ขยายภาพ 4 เท่า (ต้องโหลดโมเดล Real-ESRGAN เอง)
- `cw.ps1 toxml|frombin` แปลง XML ⇄ binary ผ่าน CodeWalker.Core; `preview_ingame.py` วาง prop ลงภาพเกมจริง; `bridge.sh` + `blender_mcp_headless.py` เปิด Blender แบบไม่มีหน้าต่างให้ MCP ใช้

**tools/cw** (ต้องมี DLL ของ CodeWalker อยู่โฟลเดอร์เดียวกัน)
- `YdrDump.exe <in.ydr>` ดู shader และ texture ใน .ydr
- `ListYtyp.exe <in.ytyp>` รายชื่อ archetype ใน .ytyp
- `MergeYtyp.cs` รวมหลาย .ytyp เป็นไฟล์เดียวพร้อมตรวจ (compile เองตาม `README-ytyp-merge.md`); `build-ytyps.js` รวมทั้งเซิร์ฟเวอร์ (`EZ_RESOURCES_LOCAL`), `merge-ytyp.ps1` ตัวอย่างเรียก
- `FixYft.exe <in.yft> <out.yft> <tmp>` load/save .yft ใหม่ผ่าน CodeWalker
- `YdrXmlTool.exe <cwDir> toxml|toydr ...` แปลง .ydr ⇄ XML (map_game_check ใช้)
- `RpfGet.exe` ดึงไฟล์ของเกมตามพื้นที่หรือตามชื่อ (อ่านอย่างเดียว)
- `flagscan.exe <cwDir> <root> > out.csv` ดู collision flag ที่ฝังใน .ydr
- `ymapcheck.ps1 -Dir <tree> -Gta <GTA> -Cw <CodeWalker>` ตรวจ ymap/ytyp: parent, archetype, การทับไฟล์เกม

**tools/mapcol**
- `make_ybn.py` collision แบบ world-space เป็น ybn XML (วัสดุต่อสามเหลี่ยม, room id ของ MLO); map_area/map_mlo/map_road เรียกให้
- `ez-mapcol-proof.py <dump.xml> <ox> <oy> <oz> <step>` พิสูจน์ว่าเดินบน collision ได้จริง
- `ez-mapcol-cmp.py <old> <new> <ox> <oy> <oz> <step>` เทียบ collision เก่า/ใหม่ด้วยการยิง ray

**tools/lightcheck, tools/lit-proof**
- `lightcheck.py [out.png] [build dir]` แสงกลางคืนบนทุกผิวที่หันขึ้น: ต้อง ≥0.5 บน 97 % และไม่มีส่วนไหน median เกิน 1.8 (ตัวอย่างจากงานหนึ่ง ต้องปรับไฟล์ input ให้ตรงงานของคุณ)
- `leftout.py <stream> <scene csv> <live>` + `leftwalk.py <stream> <leftout.pkl>` ตรวจซ้ำว่าส่วนที่กฎ lit ตัดออกเดินถึงไม่ได้จริง

**tools/declutter** (ขั้นสูง, .NET 8): `DeclDump.cs` ทำรายการ prop ข้างถนน, `inventory.py`/`summary.py`/`groups.py` สรุป, `DeclBake.cs` + `bake.ps1` เขียนแมพที่ลบ prop ที่อนุมัติแล้วออก, `decl_render.py` ภาพก่อน/หลัง, `build_lua.py`/`hides.py`/`native_time.py` ทางเลือกซ่อนตอนรันไทม์, `decl_box.sh`/`decl_dep.sh` รันบนเครื่องเกมเพื่อเก็บ ymap และหาผู้พึ่งพา

## สิ่งที่ไม่ได้แนบมา
- ตัวเร่ง Rust (`studio-fast.exe`) เป็นตัวเลือก ไม่ได้แนบมา: สคริปต์ทุกตัวใช้ Python แทนเองโดยอัตโนมัติ (ช้ากว่าแต่ผลเท่ากัน)
- ตัวส่งงาน Blender ไปเครื่องอื่นของเรา, ตัวเฝ้าเซิร์ฟเวอร์จริง และบอร์ดให้คะแนน: ผูกกับระบบของเรา คุณรัน Blender ในเครื่องตัวเองได้เลย
- CodeWalker, Sollumz, SharpDX, ไฟล์เกม และแมพของคนอื่น: ติดตั้ง/ใช้ของคุณเองตามตารางข้างบน
- path ที่เขียนว่า `work/...` ใน SKILL.md คือโฟลเดอร์งานตัวอย่างของเรา ไม่ได้แนบมา ใช้โฟลเดอร์ของคุณแทน
