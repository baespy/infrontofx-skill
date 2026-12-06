# Credits

แนวคิดการทำงานใน `live-blender-mcp.md`, `hardsurface-craft.md` และสคริปต์ `qa_weapon.py`, `review_shots.py`, `hardsurface_stack.py` ศึกษาจากโปรเจกต์ MIT **Blender Agent Skills** (EL4CTEO/blender-skills, https://github.com/EL4CTEO/blender-skills) Copyright (c) 2026 EL4CTEO, MIT License

โค้ดและข้อความในแพ็กนี้เขียนใหม่ทั้งหมดให้เข้ากับ Blender 4.2.3 และ 5.3, สเปกช่องอาวุธ GTA V และกฎของแพ็ก ไม่ได้คัดลอกโค้ด ภาพ โมเดล หรือเท็กซ์เจอร์ และไม่ได้รันตัวติดตั้งหรือสคริปต์ของโปรเจกต์นั้น (อ่านเป็นข้อมูลศึกษาเท่านั้น)

| แนวคิดที่ปรับใช้ | สกิลต้นทาง | อยู่ที่ |
| --- | --- | --- |
| namespace ใหม่ทุกคำสั่ง, data API ก่อน operator, ไม่ทำลายข้อมูลที่ไม่ได้สร้าง | blender-core | `live-blender-mcp.md` |
| ตารางความต่าง API 4.x กับ 5.x | blender-core | `live-blender-mcp.md` §6 |
| ลำดับ Mirror, Boolean, Bevel, Weighted Normal และ cutters collection | blender-hardsurface-modeling | `hardsurface_stack.py`, `hardsurface-craft.md` §2 |
| segment ของทรงกระบอกตามขนาดบนจอ, กฎ n-gon และ pole | blender-hardsurface-modeling | `hardsurface-craft.md` §3, §4 |
| QA: z-fighting, ชิ้นลอย, normals กลับด้าน, UV, วัสดุ | blender-asset-qa | `qa_weapon.py` |
| contact sheet หลายมุมและโหมด random, wire | blender-asset-qa | `review_shots.py` |
| texel density และ seam จากขอบแข็ง | blender-retopology-uv | `qa_weapon.py`, `hardsurface-craft.md` §4 |
| ลำดับชั้น wear, grime และหน้ากากจาก curvature กับ AO | blender-texturing | `hardsurface-craft.md` §5 |
| ระยะออฟเซ็ต decal ไม่ให้ z-fight | blender-texturing | `hardsurface-craft.md` §5 |
| เงาสีเย็นอิ่มแทนเทา สำหรับสไตล์การ์ตูน | blender-stylized-npr | `hardsurface-craft.md` §6 |
| ห้ามใช้ Sculpt Mode operator ผ่านสคริปต์ | blender-sculpting | `live-blender-mcp.md` §2 |
