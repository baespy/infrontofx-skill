# ydr-dump — อ่านว่า .ydr ข้างในมีอะไร (CodeWalker.Core)

```
YdrDump.exe <in.ydr>
```

พิมพ์: `SHADERS <n>` พร้อมคู่ `Name|FileName` (CodeWalker เก็บเป็น **hash ตัวเลข** ไม่ใช่ชื่อ),
`EMBEDDED_TEXTURES <n>` พร้อม `ชื่อ กว้างxสูง fmt= mips=`, `REFERENCED_TEXTURES <n>` จาก parameter ของ shader,
และบรรทัด `GEOMETRIES/VERTICES`

⚠️ **`GEOMETRIES 0 VERTICES 0` ไม่ได้แปลว่าโมเดลว่าง** — ชื่อ member ที่ใช้เดินหา model
(`DrawableModelsHigh` ฯลฯ) ไม่ตรงกับ CodeWalker.Core ตัวที่อยู่ใน `tools/cw/`
ตัวเลขสองค่านั้นจึงเชื่อไม่ได้ ส่วน SHADERS / EMBEDDED_TEXTURES / REFERENCED_TEXTURES อ่านได้จริง

เขียนด้วย **reflection** ทั้งไฟล์โดยตั้งใจ: ไม่ต้องรู้ชื่อ property ของ CodeWalker ให้ตรงตอน compile
ถ้าชื่อไม่ตรงมันพิมพ์ค่าว่างแทนที่จะ compile ไม่ผ่าน (ซึ่งเป็นเหตุที่สองบรรทัดท้ายเชื่อไม่ได้ — เห็นได้จากผลลัพธ์)

compile ใหม่ (ไม่ต้องมี .NET SDK):
```
csc /nologo /platform:x64 /out:YdrDump.exe ^
  /reference:C:\Windows\Microsoft.NET\Framework64\v4.0.30319\netstandard.dll ^
  /reference:CodeWalker.Core.dll /reference:SharpDX.dll /reference:SharpDX.Mathematics.dll YdrDump.cs
```
DLL ยืมจาก `tools/cw/` และต้องอยู่ข้าง .exe ตอนรัน

## ทำไมต้องมี

การเทียบ `.ydr` สองฉบับด้วย `grep -a` ใช้ไม่ได้: ชื่อที่ได้เป็นขยะทั้งชุด เพราะ `.ydr` เป็น RSC7 ที่บีบอัด
ต้องคลายก่อนจึงเทียบได้ เครื่องมือนี้จึงเทียบ shader, embedded texture, ชื่อและความละเอียด texture ของสองไฟล์
(ไฟล์ที่ชื่อเดียวกันสองฉบับอาจต่างกันแค่ความละเอียด texture: ดูว่าฝั่งไหนมี texture ที่อีกฝั่งไม่มี ก่อนลบฉบับใดฉบับหนึ่ง)
