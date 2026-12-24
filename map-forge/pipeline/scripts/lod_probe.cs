// lod_probe: how the base game links HD entities to LOD / SLOD parents (ref, read-only, CodeWalker.Core on the retail RPFs).
//   lod_probe.exe <cwDir> <gtaDir> <out.csv> <x0,y0,x1,y1> [--drawables N]
// rows:
//   M,ymap,flags,contentFlags,parentName,smin(3),smax(3),emin(3),emax(3),nEntities,nLights
//   E,ymap,index,archetype,lodLevel,parentIndex,numChildren,lodDist,childLodDist,flags,priority,pos(3),inRegion
//   A,archetype,lodDist,bbmin(3),bbmax(3),assetType,hdTexDist,flags
//   D,archetype,distHigh,distMed,distLow,distVlow,trisHigh,trisMed,trisLow,trisVlow,modelsH,modelsM,modelsL,modelsV
// A ymap with at least one entity inside the region is dumped completely (entities outside the region too, so
// parentIndex stays resolvable).
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using CodeWalker.GameFiles;
using SharpDX;

static class LodProbe
{
    static readonly CultureInfo IC = CultureInfo.InvariantCulture;
    static string F(float v) { return v.ToString("0.####", IC); }
    static string V(Vector3 v) { return F(v.X) + "," + F(v.Y) + "," + F(v.Z); }
    static string Nm(uint h) { var s = JenkIndex.TryGetString(h); return string.IsNullOrEmpty(s) ? h.ToString(IC) : s; }

    static int Tris(DrawableModel[] ms)
    {
        int t = 0;
        if (ms == null) return 0;
        foreach (var m in ms)
        {
            if (m == null || m.Geometries == null) continue;
            foreach (var g in m.Geometries)
                if (g != null && g.IndexBuffer != null && g.IndexBuffer.Indices != null) t += g.IndexBuffer.Indices.Length / 3;
        }
        return t;
    }

    static int Main(string[] args)
    {
        var cw = Path.GetFullPath(args[0]);
        AppDomain.CurrentDomain.AssemblyResolve += (s, e) =>
        {
            var p = Path.Combine(cw, new AssemblyName(e.Name).Name + ".dll");
            return File.Exists(p) ? Assembly.LoadFrom(p) : null;
        };
        return Run(args);
    }

    static int Run(string[] args)
    {
        System.Threading.Thread.CurrentThread.CurrentCulture = IC;
        try { Process.GetCurrentProcess().PriorityClass = ProcessPriorityClass.BelowNormal; } catch { }
        string gta = args[1], outCsv = args[2];
        var g = args[3].Split(',').Select(x => float.Parse(x, IC)).ToArray();
        int maxDraw = 80;
        for (int i = 4; i < args.Length; i++) if (args[i] == "--drawables") maxDraw = int.Parse(args[++i]);
        var sw = Stopwatch.StartNew();
        GTA5Keys.LoadFromPath(gta, null);
        var cache = new GameFileCache(512L << 20, 10.0, gta, "", false, "mods");
        cache.EnableDlc = true; cache.LoadPeds = false; cache.LoadVehicles = false; cache.LoadAudio = false;
        cache.LoadArchetypes = true;
        cache.Init(_ => { }, e => Console.WriteLine("[cache] " + e));
        Console.WriteLine("init " + sw.Elapsed.TotalSeconds.ToString("0.0", IC) + " s");
        Func<Vector3, Vector3, bool> hit = (mn, mx) => mx.X >= g[0] && mn.X <= g[2] && mx.Y >= g[1] && mn.Y <= g[3];
        var arch = new Dictionary<uint, int>();
        var lodArch = new HashSet<uint>();
        using (var W = new StreamWriter(outCsv))
        {
            int nym = 0;
            foreach (var kv in cache.YmapHierarchyDict)
            {
                var n = kv.Value;
                if (!hit(n.entitiesExtentsMin, n.entitiesExtentsMax) && !hit(n.streamingExtentsMin, n.streamingExtentsMax)) continue;
                var e = cache.GetYmapEntry(kv.Key);
                if (e == null) continue;
                var nm = e.NameLower.Replace(".ymap", "");
                YmapFile ym;
                try { ym = cache.RpfMan.GetFile<YmapFile>(e); } catch (Exception ex) { Console.WriteLine("FAIL ymap " + nm + " " + ex.Message); continue; }
                if (ym == null || ym.CEntityDefs == null || ym.CEntityDefs.Length == 0) continue;
                var d = ym._CMapData;
                bool any = false;
                foreach (var en in ym.CEntityDefs) if (en.position.X >= g[0] && en.position.X <= g[2] && en.position.Y >= g[1] && en.position.Y <= g[3]) { any = true; break; }
                if (!any) continue;
                W.WriteLine("M," + nm + "," + d.flags + "," + d.contentFlags + "," + Nm(d.parent.Hash) + "," + V(d.streamingExtentsMin) + "," + V(d.streamingExtentsMax) + "," + V(d.entitiesExtentsMin) + "," + V(d.entitiesExtentsMax) + "," + ym.CEntityDefs.Length + "," + (ym.LODLights == null ? 0 : ym.LODLights.direction == null ? 0 : ym.LODLights.direction.Length));
                for (int i = 0; i < ym.CEntityDefs.Length; i++)
                {
                    var c = ym.CEntityDefs[i];
                    var p = c.position;
                    bool ir = p.X >= g[0] && p.X <= g[2] && p.Y >= g[1] && p.Y <= g[3];
                    uint h = c.archetypeName.Hash;
                    string lv = c.lodLevel.ToString();
                    W.WriteLine("E," + nm + "," + i + "," + Nm(h) + "," + lv + "," + c.parentIndex + "," + c.numChildren + "," + F(c.lodDist) + "," + F(c.childLodDist) + "," + c.flags + "," + c.priorityLevel + "," + V(p) + "," + (ir ? 1 : 0));
                    if (ir)
                    {
                        int k; arch.TryGetValue(h, out k); arch[h] = k + 1;
                        if (lv != "LODTYPES_DEPTH_HD" && lv != "LODTYPES_DEPTH_ORPHANHD") lodArch.Add(h);
                    }
                }
                nym++;
            }
            Console.WriteLine("ymaps " + nym + " " + sw.Elapsed.TotalSeconds.ToString("0.0", IC) + " s");
            var order = lodArch.Concat(arch.OrderByDescending(x => x.Value).Select(x => x.Key).Where(x => !lodArch.Contains(x)).Take(maxDraw)).ToList();
            int nd = 0;
            foreach (var h in order)
            {
                var a = cache.GetArchetype(h);
                if (a == null) continue;
                var b = a._BaseArchetypeDef;
                W.WriteLine("A," + Nm(h) + "," + F(b.lodDist) + "," + V(b.bbMin) + "," + V(b.bbMax) + "," + b.assetType + "," + F(b.hdTextureDist) + "," + b.flags);
                try
                {
                    DrawableBase dr = null;
                    var ye = cache.GetYdrEntry(h);
                    if (ye != null) { var y = cache.RpfMan.GetFile<YdrFile>(ye); if (y != null) dr = y.Drawable; }
                    if (dr == null && b.assetType.ToString() == "ASSET_TYPE_DRAWABLEDICTIONARY")
                    {
                        // LOD and SLOD models live in drawable dictionaries (.ydd) named by the archetype's assetName
                        var de = cache.GetYddEntry(b.drawableDictionary.Hash != 0 ? b.drawableDictionary.Hash : b.assetName.Hash);
                        if (de != null)
                        {
                            var yd = cache.RpfMan.GetFile<YddFile>(de);
                            if (yd != null && yd.Dict != null) { Drawable dd; if (yd.Dict.TryGetValue(h, out dd)) dr = dd; }
                        }
                    }
                    if (dr == null) continue;
                    var dm = dr.DrawableModels;
                    if (dm == null) continue;
                    Func<DrawableModel[], int> cnt = m => m == null ? 0 : m.Length;
                    W.WriteLine("D," + Nm(h) + "," + F(dr.LodDistHigh) + "," + F(dr.LodDistMed) + "," + F(dr.LodDistLow) + "," + F(dr.LodDistVlow) + "," + Tris(dm.High) + "," + Tris(dm.Med) + "," + Tris(dm.Low) + "," + Tris(dm.VLow) + "," + cnt(dm.High) + "," + cnt(dm.Med) + "," + cnt(dm.Low) + "," + cnt(dm.VLow));
                    nd++;
                }
                catch (Exception ex) { Console.WriteLine("drawable " + Nm(h) + ": " + ex.Message); }
            }
            Console.WriteLine("drawables " + nd);
        }
        Console.WriteLine("ok lod_probe in " + sw.Elapsed.TotalSeconds.ToString("0.0", IC) + " s");
        return 0;
    }
}
