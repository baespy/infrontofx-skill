# ytyp-merge — รวมไฟล์ .ytyp (binary RSC7 Meta) เป็นไฟล์เดียว

ใช้ **serializer ของ CodeWalker** (CodeWalker.Core.dll) ผ่านโปรแกรม C# เล็ก ๆ ที่ compile ด้วย csc ในตัว Windows
โหลด ytyp ทุกไฟล์ → รวม archetype (dedup ตาม name-hash) → เขียน ytyp เดียว พร้อม verify (reload ตรวจจำนวน archetype)

## ใช้ยังไง
```
powershell -File run.ps1
```
หรือเรียกตรง:
```
MergeYtyp.exe <streamDir-หรือ-sourceDir> <outFile.ytyp> [mergedName]
```

## Safety
- **round-trip self-test**: load→save→reload ไฟล์แรก ต้องได้ archetype เท่าเดิม ไม่งั้น abort
- **verify**: reload ไฟล์รวม ต้องได้ archetype = จำนวน unique และ hash ครบ ไม่งั้น **ไม่เขียน output**
- dedup: archetype ชื่อ (hash) ซ้ำ เก็บตัวแรก

## ตัวอย่างผลการรวมครั้งแรก
- input 872 ไฟล์ → 935 archetype unique (ทิ้ง duplicate 1)
- output stream/_merged/myserver_props_merged.ytyp (37 KB)
- 872 DLC_ITYP_REQUEST → 1

## Requirement
Windows + .NET Framework 4.8 (มีในตัว) — วาง DLL ของ CodeWalker ไว้ในโฟลเดอร์นี้
compile ใหม่: `csc /platform:x64 /reference:netstandard.dll /reference:CodeWalker.Core.dll /reference:SharpDX.dll /reference:SharpDX.Mathematics.dll MergeYtyp.cs`
(netstandard.dll อยู่ที่ C:\Windows\Microsoft.NET\Framework64\v4.0.30319\)

CodeWalker.Core.dll + SharpDX มาจากการติดตั้ง CodeWalker ของคุณเอง
