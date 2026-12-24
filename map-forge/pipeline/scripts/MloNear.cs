// build (what map_game_check.mlo_near runs when MloNear.exe is missing or older than this file): csc -nologo -optimize -nowarn:1701,1702 -r:<CodeWalker dir>/CodeWalker.Core.dll -r:<CodeWalker dir>/SharpDX.dll -r:<CodeWalker dir>/SharpDX.Mathematics.dll -r:<framework dir>/netstandard.dll -r:System.Xml.dll -out:%LOCALAPPDATA%/infrontofx/mapkit/MloNear.exe MloNear.cs
// Interior instances (CMloInstanceDef) and interior collision of the base game around a box. MloNear <cwDir> <gtaDir> <out.csv> x0,y0,x1,y1   read-only
using System; using System.Collections.Generic; using System.Globalization; using System.IO; using System.Linq; using System.Reflection; using CodeWalker.GameFiles; using SharpDX;
static class P {
  static int Main(string[] a) { var cw = Path.GetFullPath(a[0]); AppDomain.CurrentDomain.AssemblyResolve += (s, e) => { var p = Path.Combine(cw, new AssemblyName(e.Name).Name + ".dll"); return File.Exists(p) ? Assembly.LoadFrom(p) : null; }; return Run(a); }
  static int Run(string[] a) {
    var IC = CultureInfo.InvariantCulture; System.Threading.Thread.CurrentThread.CurrentCulture = IC; GTA5Keys.LoadFromPath(a[1], null); var g = a[3].Split(',').Select(x => float.Parse(x, IC)).ToArray();
    var c = new GameFileCache(512L << 20, 10.0, a[1], "", false, "mods"); c.EnableDlc = true; c.LoadPeds = false; c.LoadVehicles = false; c.LoadAudio = false; c.LoadArchetypes = true; c.Init(_ => { }, e => { });
    Func<Vector3, Vector3, bool> hit = (n, x) => x.X >= g[0] && n.X <= g[2] && x.Y >= g[1] && n.Y <= g[3]; int maps = 0, mlo = 0, all = 0;
    using (var w = new StreamWriter(a[2])) {
      foreach (var kv in c.YmapHierarchyDict) { var n = kv.Value; if (!hit(n.entitiesExtentsMin, n.entitiesExtentsMax) && !hit(n.streamingExtentsMin, n.streamingExtentsMax)) continue;
        var e = c.GetYmapEntry(kv.Key); if (e == null) continue; YmapFile y; try { y = c.RpfMan.GetFile<YmapFile>(e); } catch { w.WriteLine("FAIL," + e.Name); continue; } if (y == null) continue; maps++;
        if (y.CMloInstanceDefs != null) foreach (var m in y.CMloInstanceDefs) { all++; var d = m.CEntityDef; var ar = c.GetArchetype(d.archetypeName.Hash); var b = ar != null ? ar._BaseArchetypeDef : new CBaseArchetypeDef(); mlo++;
          w.WriteLine(string.Join(",", "M", e.NameLower, e.Path.Replace(',', ';'), JenkIndex.GetString(d.archetypeName.Hash), d.position.X, d.position.Y, d.position.Z, b.bbMin.X, b.bbMin.Y, b.bbMin.Z, b.bbMax.X, b.bbMax.Y, b.bbMax.Z, b.bsRadius)); } }
      foreach (var cf in c.AllCacheFiles) if (cf != null && cf.AllCInteriorProxies != null) foreach (var p in cf.AllCInteriorProxies) if (hit(p.BBMin, p.BBMax)) w.WriteLine(string.Join(",", "I", p.Name, "", p.Unk01, p.Position.X, p.Position.Y, p.Position.Z, p.BBMin.X, p.BBMin.Y, p.BBMin.Z, p.BBMax.X, p.BBMax.Y, p.BBMax.Z));
    }
    Console.WriteLine("maps " + maps + " interiors " + mlo); return 0; } }
