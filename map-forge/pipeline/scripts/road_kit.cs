// RoadKit (ref road track): base-game road facts and vehicle path nodes through CodeWalker.Core, read-only on the
// Steam GTA V files. Built by road_lib.ensure_roadkit() beside MapKit.exe.
//   RoadKit.exe <cwDir> coll <gtaDir> <out.csv> <x0,y0,x1,y1>
//       C,<ybn>,<type flags>,<material index>,<material name>,9 floats      static collision triangles with material
//   RoadKit.exe <cwDir> yndget <gtaDir> <outDir> <area ids, comma>
//       writes nodes<id>.ynd.xml (CodeWalker YndXml of the retail file, newest archive wins)
//   RoadKit.exe <cwDir> xml2ynd <in.ynd.xml> <out.ynd>       CodeWalker XmlYnd -> binary
//   RoadKit.exe <cwDir> ynd2xml <in.ynd> <out.ynd.xml>        binary -> CodeWalker YndXml (read-back)
//   RoadKit.exe <cwDir> collf <in.ybn> <out.csv>              a stand-alone ybn as C rows (materials and flags read back)
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text;
using CodeWalker.GameFiles;
using SharpDX;

static class RoadKit
{
    static readonly CultureInfo IC = CultureInfo.InvariantCulture;
    static string F(float v) { return v.ToString("0.####", IC); }
    static string V(Vector3 v) { return F(v.X) + "," + F(v.Y) + "," + F(v.Z); }

    static Vector3 Xf(Matrix4F_s[] xfs, int i, Vector3 p)
    {
        if (xfs == null || i >= xfs.Length) return p;
        var m = xfs[i];
        if (m.Column1.X == 0 && m.Column2.Y == 0 && m.Column3.Z == 0) return p;
        return m.Column1 * p.X + m.Column2 * p.Y + m.Column3 * p.Z + m.Column4;
    }

    static StreamWriter W;

    static void Geometry(Bounds b, string name, string fl, Matrix4F_s[] xfs, int ci)
    {
        var g = b as BoundGeometry;
        if (g == null || g.Polygons == null) return;
        for (int pi = 0; pi < g.Polygons.Length; pi++)
        {
            var t = g.Polygons[pi] as BoundPolygonTriangle;
            if (t == null) continue;
            int mi = (g.PolygonMaterialIndices != null && pi < g.PolygonMaterialIndices.Length) ? g.PolygonMaterialIndices[pi] : 0;
            int mt = -1; string mn = "?";
            if (g.Materials != null && mi < g.Materials.Length)
            {
                mt = g.Materials[mi].Type.Index;
                try { mn = BoundsMaterialTypes.GetMaterialName(g.Materials[mi].Type); } catch { mn = "?"; }
            }
            W.WriteLine("C," + name + "," + fl + "," + mt + "," + mn + "," + V(Xf(xfs, ci, g.GetVertexPos(t.vertIndex1))) + "," +
                        V(Xf(xfs, ci, g.GetVertexPos(t.vertIndex2))) + "," + V(Xf(xfs, ci, g.GetVertexPos(t.vertIndex3))));
        }
    }

    static void Bound(Bounds b, string name)
    {
        var c = b as BoundComposite;
        if (c == null) { Geometry(b, name, "", null, 0); return; }
        var items = c.Children == null ? null : c.Children.data_items;
        if (items == null) return;
        for (int i = 0; i < items.Length; i++)
        {
            if (items[i] == null) continue;
            var fl = (c.ChildrenFlags1 != null && i < c.ChildrenFlags1.Length) ? c.ChildrenFlags1[i].Flags1.ToString().Replace(", ", "|") : "";
            Geometry(items[i], name, fl, c.ChildrenTransformation1, i);
        }
    }

    static GameFileCache Cache(string gta, bool archetypes)
    {
        GTA5Keys.LoadFromPath(gta, null);
        var cache = new GameFileCache(512L << 20, 10.0, gta, "", false, "mods");
        cache.EnableDlc = true; cache.LoadPeds = false; cache.LoadVehicles = false; cache.LoadAudio = false;
        cache.LoadArchetypes = archetypes;
        cache.Init(_ => { }, e => Console.WriteLine("[cache] " + e));
        try { BoundsMaterialTypes.Init(cache); } catch (Exception ex) { Console.WriteLine("materials: " + ex.Message); }
        return cache;
    }

    static int Coll(string gta, string outCsv, string reg)
    {
        var g = reg.Split(',').Select(x => float.Parse(x, IC)).ToArray();
        var cache = Cache(gta, false);
        var items = new Dictionary<uint, BoundsStoreItem>();
        foreach (var cf in cache.AllCacheFiles)
            if (cf != null && cf.AllBoundsStoreItems != null)
                foreach (var it in cf.AllBoundsStoreItems)
                    if (it.Max.X >= g[0] && it.Min.X <= g[2] && it.Max.Y >= g[1] && it.Min.Y <= g[3]) items[it.Name.Hash] = it;
        int n = 0;
        using (W = new StreamWriter(outCsv))
        {
            foreach (var kv in items)
            {
                var e = cache.GetYbnEntry(kv.Key);
                if (e == null) continue;
                var nm = e.NameLower.Replace(".ybn", "");
                YbnFile y;
                try { y = cache.RpfMan.GetFile<YbnFile>(e); } catch (Exception ex) { Console.WriteLine("FAIL ybn " + nm + " " + ex.Message); continue; }
                if (y == null || y.Bounds == null) continue;
                var b = y.Bounds;
                if (b.BoxMax.X < kv.Value.Min.X - 5 || b.BoxMin.X > kv.Value.Max.X + 5 || b.BoxMax.Y < kv.Value.Min.Y - 5 || b.BoxMin.Y > kv.Value.Max.Y + 5) continue;
                Bound(b, nm);
                n++;
            }
            if (BoundsMaterialTypes.Materials != null)
                for (int i = 0; i < BoundsMaterialTypes.Materials.Count; i++)
                    W.WriteLine("MAT," + i + "," + BoundsMaterialTypes.Materials[i].Name);
        }
        Console.WriteLine("ok coll ybns=" + n);
        return 0;
    }

    static int YndGet(string gta, string outDir, string ids)
    {
        var want = new HashSet<int>(ids.Split(',').Select(s => int.Parse(s, IC)));
        var cache = Cache(gta, false);
        Directory.CreateDirectory(outDir);
        // newest entry per ynd name: later archives (update, dlc) override earlier ones in AllRpfs order
        var byName = new Dictionary<string, RpfFileEntry>();
        foreach (var rpf in cache.RpfMan.AllRpfs)
        {
            if (rpf.AllEntries == null) continue;
            foreach (var en in rpf.AllEntries)
            {
                var fe = en as RpfFileEntry;
                if (fe == null || !fe.NameLower.EndsWith(".ynd") || !fe.NameLower.StartsWith("nodes")) continue;
                var p = fe.Path.ToLowerInvariant();
                if (p.Contains("\\mods\\") || p.StartsWith("mods\\")) continue;
                RpfFileEntry old;
                // prefer the update archive over the base one
                if (byName.TryGetValue(fe.NameLower, out old) && old.Path.ToLowerInvariant().StartsWith("update") && !p.StartsWith("update")) continue;
                byName[fe.NameLower] = fe;
            }
        }
        foreach (var kv in byName)
        {
            YndFile y;
            try { y = cache.RpfMan.GetFile<YndFile>(kv.Value); } catch (Exception ex) { Console.WriteLine("FAIL ynd " + kv.Key + " " + ex.Message); continue; }
            if (y == null || y.Nodes == null || y.Nodes.Length == 0) continue;
            int area = y.Nodes[0].AreaID;
            if (!want.Contains(area)) continue;
            // XML only: Save() on a cache-loaded YndFile writes nodes without links (measured ref); a binary is made
            // from the XML (xml2ynd), which round-trips exactly (street names come back as hashes)
            File.WriteAllText(Path.Combine(outDir, kv.Key + ".xml"), YndXml.GetXml(y), new UTF8Encoding(false));
            Console.WriteLine("ynd " + kv.Key + " from " + kv.Value.Path + " nodes=" + y.Nodes.Length);
        }
        Console.WriteLine("ok yndget files=" + byName.Count);
        return 0;
    }

    static int Xml2Ynd(string inXml, string outFile)
    {
        var doc = new System.Xml.XmlDocument();
        doc.Load(inXml);
        var y = XmlYnd.GetYnd(doc);
        var data = y.Save();
        Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(outFile)));
        File.WriteAllBytes(outFile, data);
        Console.WriteLine("ok xml2ynd " + outFile + " " + data.Length + " bytes nodes=" + y.Nodes.Length);
        return 0;
    }

    static int CollFile(string inFile, string outCsv)
    {
        var y = new YbnFile();
        y.Load(File.ReadAllBytes(inFile));
        using (W = new StreamWriter(outCsv)) Bound(y.Bounds, Path.GetFileNameWithoutExtension(inFile).ToLowerInvariant());
        Console.WriteLine("ok collf " + outCsv);
        return 0;
    }

    static int Ynd2Xml(string inFile, string outXml)
    {
        var data = File.ReadAllBytes(inFile);
        var y = new YndFile();
        y.Load(data);
        File.WriteAllText(outXml, YndXml.GetXml(y), new UTF8Encoding(false));
        Console.WriteLine("ok ynd2xml " + outXml + " area=" + (y.Nodes != null && y.Nodes.Length > 0 ? y.Nodes[0].AreaID : -1) + " nodes=" + y.Nodes.Length);
        return 0;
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

    static int Run(string[] a)
    {
        System.Threading.Thread.CurrentThread.CurrentCulture = IC;
        try
        {
            switch (a[1])
            {
                case "coll": return Coll(a[2], a[3], a[4]);
                case "yndget": return YndGet(a[2], a[3], a[4]);
                case "xml2ynd": return Xml2Ynd(a[2], a[3]);
                case "ynd2xml": return Ynd2Xml(a[2], a[3]);
                case "collf": return CollFile(a[2], a[3]);
            }
        }
        catch (Exception ex) { Console.WriteLine("FAIL " + ex); return 1; }
        Console.WriteLine("FAIL unknown command");
        return 2;
    }
}
