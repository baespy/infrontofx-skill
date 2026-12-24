// MapVanilla: base-game (vanilla) map data around a region, read from the retail GTA V RPFs through CodeWalker.Core
// (ref; the loading pattern is a CodeWalker GameFileCache loader). Output rows use MapKit's CSV format so
// mapkit.World reads them beside the live-map snapshot:
//   T,ybn:v.<name>@<type flags>,9 floats     static collision triangles (world space)
//   X,ybn:v.<name>@<type flags>,min(3),max(3) collision primitives as AABBs
//   E,v.<ymap>,hash,pos(3),rot(4),sxy,sz,lodDist,flags,parentIndex,lodLevel,childLodDist   HD/orphan-HD entities
//   A,vanilla,hash,name,bbmin(3),bbmax(3),bs(3),bsr,lodDist,flags,assetType                archetypes they use (+ --names)
//   N,<name>,<hash>,found|missing                                                             --names lookups
// usage: MapVanilla.exe <cwDir> <gtaDir> <out.csv> <x0,y0,x1,y1> [--exclude names.txt] [--names names.txt] [--no-entities]
//   --exclude: ybn/ymap base names the server streams itself (its copy replaces the vanilla one; skip vanilla's)
// Reads only; runs at below-normal priority.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text;
using CodeWalker.GameFiles;
using SharpDX;

static class MapVanilla
{
    static readonly CultureInfo IC = CultureInfo.InvariantCulture;
    static StreamWriter W;
    static string F(float v) { return v.ToString("0.####", IC); }
    static string V(Vector3 v) { return F(v.X) + "," + F(v.Y) + "," + F(v.Z); }

    static Vector3 Xf(Matrix4F_s[] xfs, int i, Vector3 p)
    {
        if (xfs == null || i >= xfs.Length) return p;
        var m = xfs[i];
        if (m.Column1.X == 0 && m.Column2.Y == 0 && m.Column3.Z == 0) return p;
        return m.Column1 * p.X + m.Column2 * p.Y + m.Column3 * p.Z + m.Column4;
    }

    static void Geometry(Bounds b, string tag, Matrix4F_s[] xfs, int ci)
    {
        var g = b as BoundGeometry;
        if (g == null || g.Polygons == null) return;
        foreach (var p in g.Polygons)
        {
            var t = p as BoundPolygonTriangle;
            if (t != null)
            {
                W.WriteLine("T," + tag + "," + V(Xf(xfs, ci, g.GetVertexPos(t.vertIndex1))) + "," + V(Xf(xfs, ci, g.GetVertexPos(t.vertIndex2))) + "," + V(Xf(xfs, ci, g.GetVertexPos(t.vertIndex3))));
                continue;
            }
            if (p == null || p.VertexIndices == null || p.VertexIndices.Length == 0) continue;
            float r = 0;
            if (p is BoundPolygonSphere) r = ((BoundPolygonSphere)p).sphereRadius;
            else if (p is BoundPolygonCapsule) r = ((BoundPolygonCapsule)p).capsuleRadius;
            else if (p is BoundPolygonCylinder) r = ((BoundPolygonCylinder)p).cylinderRadius;
            var lo = new Vector3(float.MaxValue); var hi = new Vector3(float.MinValue);
            foreach (var vi in p.VertexIndices)
            {
                var w = Xf(xfs, ci, g.GetVertexPos(vi));
                lo = Vector3.Min(lo, w - r); hi = Vector3.Max(hi, w + r);
            }
            W.WriteLine("X," + tag + "," + V(lo) + "," + V(hi));
        }
    }

    static void Bound(Bounds b, string name)
    {
        var c = b as BoundComposite;
        if (c == null) { Geometry(b, "ybn:v." + name + "@", null, 0); return; }
        var items = c.Children == null ? null : c.Children.data_items;
        if (items == null) return;
        for (int i = 0; i < items.Length; i++)
        {
            if (items[i] == null) continue;
            var fl = (c.ChildrenFlags1 != null && i < c.ChildrenFlags1.Length) ? c.ChildrenFlags1[i].Flags1.ToString().Replace(", ", "|") : "";
            Geometry(items[i], "ybn:v." + name + "@" + fl, c.ChildrenTransformation1, i);
        }
    }

    static void Model(DrawableBase d, string name)
    {
        if (d.DrawableModels == null || d.DrawableModels.High == null) return;
        foreach (var m in d.DrawableModels.High)
        {
            if (m == null || m.Geometries == null) continue;
            foreach (var g in m.Geometries)
            {
                if (g == null || g.VertexData == null || g.IndexBuffer == null || g.IndexBuffer.Indices == null) continue;
                var idx = g.IndexBuffer.Indices;
                for (int i = 0; i + 2 < idx.Length; i += 3)
                    W.WriteLine("T,ydr:" + name + "," + V(g.VertexData.GetVector3(idx[i], 0)) + "," + V(g.VertexData.GetVector3(idx[i + 1], 0)) + "," + V(g.VertexData.GetVector3(idx[i + 2], 0)));
            }
        }
    }

    static HashSet<string> ReadNames(string path)
    {
        var s = new HashSet<string>();
        if (path != null) foreach (var l in File.ReadAllLines(path)) { var n = l.Trim().ToLowerInvariant(); if (n.Length > 0) s.Add(n); }
        return s;
    }

    static void Arch(Archetype a, uint h, HashSet<uint> done)
    {
        if (a == null || done.Contains(h)) return;
        done.Add(h);
        var b = a._BaseArchetypeDef;
        string nm = JenkIndex.TryGetString(h);
        if (string.IsNullOrEmpty(nm)) nm = h.ToString(IC);
        W.WriteLine("A,vanilla," + h.ToString(IC) + "," + nm + "," + V(b.bbMin) + "," + V(b.bbMax) + "," + V(b.bsCentre) + "," + F(b.bsRadius) + "," + F(b.lodDist) + "," + b.flags + "," + b.assetType);
    }

    static int Main(string[] args)
    {
        if (args.Length < 4) { Console.Error.WriteLine("usage: MapVanilla <cwDir> <gtaDir> <out.csv> <x0,y0,x1,y1> [--exclude f] [--names f] [--no-entities]"); return 2; }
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
        // one or more regions "x0,y0,x1,y1;x0,y0,x1,y1"
        var regs = args[3].Split(';').Where(s => s.Length > 0).Select(s => s.Split(',').Select(x => float.Parse(x, IC)).ToArray()).ToList();
        string excl = null, names = null; bool ents = true;
        for (int i = 4; i < args.Length; i++)
        {
            if (args[i] == "--exclude") excl = args[++i];
            else if (args[i] == "--names") names = args[++i];
            else if (args[i] == "--no-entities") ents = false;
        }
        var exclude = ReadNames(excl);
        var want = ReadNames(names);
        var sw = Stopwatch.StartNew();
        GTA5Keys.LoadFromPath(gta, null);
        var cache = new GameFileCache(512L << 20, 10.0, gta, "", false, "mods");
        cache.EnableDlc = true; cache.LoadPeds = false; cache.LoadVehicles = false; cache.LoadAudio = false;
        cache.LoadArchetypes = ents || want.Count > 0;
        cache.Init(_ => { }, e => Console.WriteLine("[cache] " + e));
        foreach (var n in want) JenkIndex.Ensure(n);
        Console.WriteLine("init " + sw.Elapsed.TotalSeconds.ToString("0.0", IC) + " s");
        Func<Vector3, Vector3, bool> hit = (mn, mx) => regs.Any(g => mx.X >= g[0] && mn.X <= g[2] && mx.Y >= g[1] && mn.Y <= g[3]);
        Func<Vector3, bool> inside = p => regs.Any(g => p.X >= g[0] && p.X <= g[2] && p.Y >= g[1] && p.Y <= g[3]);
        int nybn = 0, nent = 0, skipped = 0;
        var done = new HashSet<uint>();
        using (W = new StreamWriter(outCsv))
        {
            // static collision: bounds store items (name, extents) from every cache file, newest wins
            var items = new Dictionary<uint, BoundsStoreItem>();
            foreach (var cf in cache.AllCacheFiles)
                if (cf != null && cf.AllBoundsStoreItems != null)
                    foreach (var it in cf.AllBoundsStoreItems)
                        if (hit(it.Min, it.Max)) items[it.Name.Hash] = it;
            foreach (var kv in items)
            {
                var e = cache.GetYbnEntry(kv.Key);
                if (e == null) continue;
                var nm = e.NameLower.Replace(".ybn", "");
                if (exclude.Contains(nm)) { skipped++; continue; }
                YbnFile y;
                try { y = cache.RpfMan.GetFile<YbnFile>(e); } catch (Exception ex) { Console.WriteLine("FAIL ybn " + nm + " " + ex.Message); continue; }
                if (y == null || y.Bounds == null) continue;
                var b = y.Bounds;
                // some store items point at local-space bounds (interiors); skip geometry that is not where the store says
                if (b.BoxMax.X < kv.Value.Min.X - 5 || b.BoxMin.X > kv.Value.Max.X + 5 || b.BoxMax.Y < kv.Value.Min.Y - 5 || b.BoxMin.Y > kv.Value.Max.Y + 5) continue;
                Bound(b, nm);
                nybn++;
            }
            if (ents)
            {
                foreach (var kv in cache.YmapHierarchyDict)
                {
                    var n = kv.Value;
                    if (!hit(n.entitiesExtentsMin, n.entitiesExtentsMax)) continue;
                    var e = cache.GetYmapEntry(kv.Key);
                    if (e == null) continue;
                    var nm = e.NameLower.Replace(".ymap", "");
                    if (exclude.Contains(nm)) { skipped++; continue; }
                    YmapFile ym;
                    try { ym = cache.RpfMan.GetFile<YmapFile>(e); } catch (Exception ex) { Console.WriteLine("FAIL ymap " + nm + " " + ex.Message); continue; }
                    if (ym == null || ym.CEntityDefs == null) continue;
                    foreach (var d in ym.CEntityDefs)
                    {
                        var lvl = d.lodLevel.ToString();
                        if (lvl != "LODTYPES_DEPTH_HD" && lvl != "LODTYPES_DEPTH_ORPHANHD") continue;
                        var p = d.position;
                        if (!inside(p)) continue;
                        var h = d.archetypeName.Hash;
                        var q = d.rotation;
                        W.WriteLine("E,v." + nm + "," + h.ToString(IC) + "," + V(p) + "," + F(q.X) + "," + F(q.Y) + "," + F(q.Z) + "," + F(q.W) + "," +
                                    F(d.scaleXY) + "," + F(d.scaleZ) + "," + F(d.lodDist) + "," + d.flags + "," + d.parentIndex + "," + lvl + "," + F(d.childLodDist));
                        Arch(cache.GetArchetype(h), h, done);
                        nent++;
                    }
                }
            }
            foreach (var n in want)
            {
                var h = JenkHash.GenHash(n);
                var a = cache.GetArchetype(h);
                W.WriteLine("N," + n + "," + h.ToString(IC) + "," + (a != null ? "found" : "missing"));
                Arch(a, h, done);
                // the model itself (high LOD, model space) so the gate tests the real shape, not the bounding box
                try
                {
                    DrawableBase d = null;
                    var ye = cache.GetYdrEntry(h);
                    if (ye != null) { var y = cache.RpfMan.GetFile<YdrFile>(ye); if (y != null) d = y.Drawable; }
                    if (d == null)
                    {
                        var fe = cache.GetYftEntry(h);
                        if (fe != null) { var y = cache.RpfMan.GetFile<YftFile>(fe); if (y != null && y.Fragment != null) d = y.Fragment.Drawable; }
                    }
                    if (d != null) Model(d, n);
                }
                catch (Exception ex) { Console.WriteLine("model " + n + ": " + ex.Message); }
            }
        }
        Console.WriteLine("ok vanilla ybns=" + nybn + " entities=" + nent + " archetypes=" + done.Count + " replaced-by-server=" + skipped + " in " + sw.Elapsed.TotalSeconds.ToString("0.0", IC) + " s");
        return 0;
    }
}
