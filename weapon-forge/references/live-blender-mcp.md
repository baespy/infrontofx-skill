# Live Blender MCP (Blender 5.3 สด, พอร์ต 9876)

โปรโตคอลทำงานในหน้าต่าง Blender 5.3 ของเจ้าของผ่าน `mcp__blender__*` วิธีเปิดซ็อกเก็ต รายชื่อ 26 เครื่องมือ และกฎไฟล์ `.blend` อยู่ใน `antigravity.md` ส่วนสร้างและส่งออกจริงเป็นหน้าที่ CLI 4.2.3 (`modeling-pipeline.md`)

## 1. ก่อนแตะฉาก

1. หนึ่ง agent ต่อหนึ่ง Blender สด ห้ามยิงซ็อกเก็ตเดียวกันพร้อมกัน ถ้าเจ้าของหรืองานอื่นกำลังใช้อยู่ให้ถามก่อน
2. อ่านก่อนเขียน: `get_objects_summary` แล้ว `execute_blender_code` ดึงสถานะเดียวส่งใน `result` (version, `bpy.data.filepath`, `unit_settings.system/scale_length`, โหมดและ active, collections, จำนวน mesh/material/image) ห้ามเดาค่าที่ไม่ได้อ่าน
3. หน่วยต้องเป็นเมตร scale 1.0 ถ้าไม่ใช่ให้แจ้งเจ้าของ ห้ามแก้เอง (ค่า bevel, dimensions ทั้งหมดอิงหน่วยนี้)
4. ตั้งชื่อชุดงานแล้วใช้ตลอด: collection `WF_<id>`, object `WF_<id>_<part>` และ custom property `ob["wf_owner"] = "<id>"` ลบหรือเขียนทับได้เฉพาะของที่มีตรานี้

## 2. กติกาต่อหนึ่งคำสั่ง

| กฎ | เหตุผลและวิธีทำ |
| --- | --- |
| namespace ใหม่ทุกคำสั่ง | ไม่มีตัวแปรค้างข้ามคำสั่ง `import` ใหม่ทุกครั้ง หา object ด้วย `bpy.data.objects[name]` |
| ก้าวเล็ก | หนึ่งคำสั่ง = หนึ่งขั้น (สร้าง, วัด, ดู) ห้ามรวม boolean + bevel + bake ไว้คำสั่งเดียว เพราะ timeout และไล่ผิดไม่ได้ |
| คืนข้อมูลใน `result` | `result = {"ok": True, "tris": n, "dims": [...]}` สั้นและเป็นตัวเลข ไม่ `print` ไม่ dump ทั้งฉาก |
| data API ก่อน operator | `bpy.data`, `bmesh`, `foreach_get/set` ถ้าต้องใช้ operator ให้ `with bpy.context.temp_override(object=ob, active_object=ob, selected_objects=[ob], selected_editable_objects=[ob]):` แล้วตรวจ `{'FINISHED'}` |
| ตั้งโหมด active selection เอง | จบทุกคำสั่งในโหมด OBJECT; bmesh ต้อง `to_mesh` + `free` + `me.update()`; แก้ใน Edit Mode ใช้ `from_edit_mesh` + `update_edit_mesh` |
| อัปเดตก่อนอ่าน | `bpy.context.view_layer.update()` ก่อนอ่าน `matrix_world`, `dimensions`, evaluated mesh; ห้ามเชื่อม `bound_box` หลังแก้ mesh |
| ref ตายหลัง apply/remove | เก็บชื่อก่อน (`[m.name for m in ob.modifiers]`) แล้วหาใหม่ด้วยชื่อ |
| ไม่เดา API | ค้น `search_api_docs`, `get_python_api_docs`; enum ดูจาก `T.bl_rna.properties[p].enum_items`; หาโหนดด้วย `n.type` ไม่ใช่ `n.name` |
| ไม่ยิง brush ผ่านสคริปต์ | Sculpt Mode operator เปราะ (ใน `-b` ทำ Blender ล้ม) ใช้ SDF ของ `sculpt-forge` หรือ voxel remesh ระดับ object แทน |

## 3. ของที่ไม่ใช่ของเรา

| ห้าม | ทำแทน |
| --- | --- |
| `read_factory_settings`, `open_mainfile` | เจ้าของจะเสียฉาก ถ้าต้องเปิดไฟล์อื่นให้ใช้ CLI |
| `orphans_purge` ทั้งไฟล์ | ใน live มันลบ datablock ว่างของเจ้าของ ลบเฉพาะที่ตรา `WF_<id>` และไม่มี user |
| ลบ แก้ชื่อ ย้าย object ของเจ้าของ | ทำงานบนสำเนา `WF_` (`ob.copy()`, `ob.data = ob.data.copy()` เมื่อ `ob.data.users > 1`) |
| เปลี่ยน render, world, view transform, shading, workspace แล้วไม่คืน | เก็บค่าเดิมไว้ใน dict แล้วคืนใน `finally` (`review_shots.py` ทำให้แล้ว) |
| `save_as_mainfile` ทับไฟล์เจ้าของ | สำรองด้วย `copy=True` เท่านั้น (หัวข้อ 4) |

ก่อนขั้นเสี่ยงสั่ง `bpy.ops.ed.undo_push(message="WF: <ขั้นตอน>")` ให้เจ้าของกด Ctrl+Z ได้

## 4. สำรองและเก็บสคริปต์

- ก่อนเริ่มและหลังแต่ละหลักไมล์: `bpy.ops.wm.save_as_mainfile(filepath=<weapon_id>/source/_bak/<id>_<HHMMSS>_5x.blend, copy=True)` ไม่เปลี่ยนเส้นทางไฟล์ที่เจ้าของเปิดอยู่ ไฟล์ `_5x` เปิดได้ใน Blender 5.x เท่านั้น ถ้า `bpy.data.filepath == ""` ให้บอกเจ้าของ ไม่เซฟแทน
- ทุกคำสั่งที่สำเร็จและมีผลต่อโมเดล ให้ต่อโค้ดเดียวกันลง `weapon_<id>/source/build_<id>.py` ใช้ API ที่ 4.2.3 มี (หัวข้อ 6) สคริปต์นี้คือต้นฉบับจริง ฉากสดเป็นแค่ที่ลอง

## 5. ตรวจด้วยตัวเลขและตา

| ต้องการ | เครื่องมือ |
| --- | --- |
| modifier, material, parent หลังแก้ | `get_object_detail_summary` |
| gate ตัวเลข | `qa_weapon.py` ผ่าน runpy (ด้านล่าง) ต้อง `"pass": true` |
| ภาพหลายมุม | `review_shots.py` ผ่าน runpy ได้ PNG แผ่นเดียว แล้วเปิดด้วย Read; รอบสองใช้ `mode="silhouette", tile=160` |
| มุมที่เจ้าของกำลังเห็น | `jump_to_view3d_object_by_name` แล้ว `get_screenshot_of_area_as_image` (`VIEW_3D`) |
| render ตามค่าปัจจุบัน | `render_viewport_to_path`, `render_thumbnail_to_path` ลด samples ก่อนและคืนค่า |
| ภาพ texture ขาด | `get_blendfile_summary_missing_files` |

```python
import runpy
S = r"<project>\.claude\skills\infrontofx\weapon-forge\scripts\blender"
qa = runpy.run_path(S + r"\qa_weapon.py")["QaWeapon"]().run(slot="knife")
shots = runpy.run_path(S + r"\review_shots.py")["ReviewShots"]().run(out=r"<work>\renders\review.png")
result = {"pass": qa["pass"], "errors": qa["errors"], "warnings": qa["warnings"], "tris": qa["tris"], "sheet": shots["sheet"]}
```

`hardsurface_stack.py` เรียกแบบเดียวกัน (`HardSurfaceStack().run(objects=[...], cutters=[...])`) bake Cycles, `export_ydr.py`, boolean EXACT บนโมเดลหนัก ทำใน CLI 4.2.3 เท่านั้น ไม่ทำใน live

## 6. ส่งต่อให้ CLI 4.2.3

ไฟล์ที่ 5.3 เซฟเป็น `BLENDER17` ซึ่ง 4.2.3 เปิดไม่ได้ และ `export_ydr.py`, `validate_model.py` อาศัย 4.2.3

| ทาง | ใช้เมื่อ | ขั้นตอน |
| --- | --- | --- |
| A สคริปต์เล่นซ้ำ (หลัก) | โมเดลสร้างจากโค้ด | รัน `build_<id>.py` ใน 4.2.3 `-b -t 10 --factory-startup` แล้ว QA, bake, export ตาม `modeling-pipeline.md` |
| B ส่งเรขาคณิต | ปั้นด้วยมือในฉากสดจนเป็นรูปแล้ว | บนสำเนา apply modifier, `bpy.ops.export_scene.gltf(filepath=..., export_format='GLB', use_selection=True, export_apply=True)` แล้ว CLI 4.2.3 รัน `import_ai_model.py --src x.glb --slot <slot> --id <id> --out <DIR> --strip-islands 0 --bake-mode color` ยังไม่เคยลองกับโมเดลปั้นสด ตรวจ QA ซ้ำหลังนำเข้า |
| C ไฟล์จาก 4.2.3 | เปิดดูหรือปั้นแต่งใน 5.3 | เปิดไฟล์ `BLENDER-v402` ได้ แก้แล้ว Save As ชื่อใหม่ `*_5x.blend` ห้ามเซฟทับต้นฉบับ แล้วย้ายขั้นที่แก้เข้าสคริปต์ทาง A |

API ที่ต้องรันได้ทั้งสองรุ่น:

| เรื่อง | 4.2.3 | 5.x | โค้ดที่ปลอดภัย |
| --- | --- | --- | --- |
| EEVEE | `BLENDER_EEVEE_NEXT` | `BLENDER_EEVEE` | ใช้ `BLENDER_WORKBENCH` ดูรูป, `CYCLES` bake |
| Boolean solver | `FAST`, `EXACT` | `FLOAT`, `EXACT`, `MANIFOLD` | ลองตามลำดับด้วย `try/except TypeError` |
| `image_settings.media_type` | ไม่มี | ต้องตั้งก่อน `file_format` | `if hasattr(...)` |
| `material.use_nodes` | ต้องเปิดเอง | deprecated | ใช้ `mat.node_tree` และหา node ด้วย `type` |
| shade smooth | attribute `sharp_face` | เหมือนกัน | ลบ attribute `sharp_face` แทน `use_auto_smooth` (ถูกลบตั้งแต่ 4.1) |
| compositor | `scene.node_tree` | `compositing_node_group` | ไม่ใช้ compositor ในสคริปต์ของแพ็ก |

## 7. เมื่อเชื่อมต่อไม่ได้

1. error, timeout หรือ connection refused: ลอง `get_objects_summary` อีกครั้งเดียว ถ้ายังพังให้หยุด ไม่วนลองถี่
2. ดูว่า Blender 5.3 ยังเปิดอยู่ (`Get-Process blender`), พอร์ตตอบ (`Test-NetConnection localhost -Port 9876`) และ extension `bl_ext.lab_blender_org.mcp` ทำงาน
3. ห้าม agent เปิด Blender GUI หรือสั่ง `bpy.ops.blmcp.server_start()` เองขณะเจ้าของใช้งาน ส่งคำสั่งใน `antigravity.md` ให้เจ้าของรัน
4. ระหว่างรอ ทำต่อแบบไม่ต้องใช้ GUI: สคริปต์ CLI 4.2.3 กับไฟล์บนดิสก์ และเครื่องมือ `*_for_cli` (`execute_blender_code_for_cli`, `get_blendfile_summary_*_for_cli`)
5. เชื่อมกลับแล้วอ่านสถานะใหม่ทั้งหมดก่อนเขียน เพราะฉากอาจเปลี่ยนไประหว่างนั้น
6. รายงานแยกว่าตรวจผ่านฉากสดหรือ CLI และงานที่ค้างเพราะต่อไม่ได้
