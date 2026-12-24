// RpfGet: extract base-game files by region or by name through CodeWalker.Core (read-only on the GTA V RPFs).
//   RpfGet <cwDir> <gtaDir> <outDir> region <x0,y0,x1,y1>   every ymap whose entity extents touch the box (all LOD levels,
//                                                            occluders, lodlights included) + every ybn whose bounds-store box touches it
//   RpfGet <cwDir> <gtaDir> <outDir> get <name.ext>...       ymap/ybn/ydr/ydd/ytyp/yft by name
// Prints one line per file: kind,name,rpf path,bytes[,entities,lod levels]
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using CodeWalker.GameFiles;
using SharpDX;

static class P
{
    static readonly CultureInfo IC = CultureInfo.InvariantCulture;
    static int Main(string[] args)
    {
        if (args.Length < 5) { Console.Error.WriteLine("usage: RpfGet <cwDir> <gtaDir> <outDir> region <x0,y0,x1,y1> | get <names...>"); return 2; }
        var cw = Path.GetFullPath(args[0]);
        AppDomain.CurrentDomain.AssemblyResolve += (s, e) => { var p = Path.Combine(cw, new AssemblyName(e.Name).Name + ".dll"); return File.Exists(p) ? Assembly.LoadFrom(p) : null; };
        return Run(args);
    }
    static int Run(string[] args)
    {
        string gta = args[1], outDir = args[2], mode = args[3];
        Directory.CreateDirectory(outDir);
        GTA5Keys.LoadFromPath(gta, null);
        var cache = new GameFileCache(512L << 20, 10.0, gta, "", false, "mods");
        cache.EnableDlc = true; cache.LoadPeds = false; cache.LoadVehicles = false; cache.LoadAudio = false; cache.LoadArchetypes = false;
        cache.Init(_ => { }, e => Console.WriteLine("[cache] " + e));
        int n = 0;
        if (mode == "region")
        {
            var g = args[4].Split(',').Select(v => float.Parse(v, IC)).ToArray();
            Func<Vector3, Vector3, bool> hit = (mn, mx) => mx.X >= g[0] && mn.X <= g[2] && mx.Y >= g[1] && mn.Y <= g[3];
            foreach (var kv in cache.YmapHierarchyDict)
            {
                var y = kv.Value;
                if (!hit(y.entitiesExtentsMin, y.entitiesExtentsMax)) continue;
                var e = cache.GetYmapEntry(kv.Key);
                if (e == null) continue;
                var ym = cache.RpfMan.GetFile<YmapFile>(e);
                var lv = ym != null && ym.CEntityDefs != null ? string.Join("|", ym.CEntityDefs.Select(d => d.lodLevel.ToString().Replace("LODTYPES_DEPTH_", "")).Distinct()) : "";
                int ne = ym != null && ym.CEntityDefs != null ? ym.CEntityDefs.Length : 0;
                Save(e, outDir, "ymap", ne + "," + lv + "," + (ym != null ? ym._CMapData.parent.Hash.ToString(IC) : "") + "," + (ym != null ? ym._CMapData.flags.ToString(IC) : "")); n++;
            }
            var items = new Dictionary<uint, BoundsStoreItem>();
            foreach (var cf in cache.AllCacheFiles)
                if (cf != null && cf.AllBoundsStoreItems != null)
                    foreach (var it in cf.AllBoundsStoreItems)
                        if (hit(it.Min, it.Max)) items[it.Name.Hash] = it;
            foreach (var kv in items) { var e = cache.GetYbnEntry(kv.Key); if (e != null) { Save(e, outDir, "ybn", ""); n++; } }
        }
        else if (mode == "ydd-find")
        {   // which .ydd holds a drawable with one of these name hashes (hex)
            var want = args.Skip(4).Select(a => Convert.ToUInt32(a, 16)).ToHashSet();
            foreach (var rpf in cache.RpfMan.AllRpfs)
                foreach (var e in rpf.AllEntries)
                {
                    var fe = e as RpfFileEntry; if (fe == null || !fe.NameLower.EndsWith(".ydd") || !fe.Path.Contains("hollywood")) continue;
                    YddFile y = null; try { y = cache.RpfMan.GetFile<YddFile>(fe); } catch { continue; }
                    if (y == null || y.Dict == null) continue;
                    foreach (var k in y.Dict.Keys) if (want.Contains(k)) { Console.WriteLine("ydd," + fe.NameLower + "," + fe.Path + "," + k.ToString("x8") + "," + y.Dict.Count); n++; }
                }
        }
        else if (mode == "find" || mode == "hash")
        {
            var keys = args.Skip(4).Select(a => a.ToLowerInvariant()).ToList();
            foreach (var rpf in cache.RpfMan.AllRpfs)
                foreach (var e in rpf.AllEntries)
                {
                    var fe = e as RpfFileEntry; if (fe == null) continue;
                    var stem = Path.GetFileNameWithoutExtension(fe.NameLower);
                    bool ok = mode == "find" ? keys.Any(k => fe.NameLower.Contains(k)) : keys.Contains(JenkHash.GenHash(stem).ToString("x8"));
                    if (ok) { Console.WriteLine("entry," + fe.NameLower + "," + fe.Path + "," + fe.FileSize + "," + JenkHash.GenHash(stem).ToString("x8")); n++; }
                }
        }
        else
        {
            for (int i = 4; i < args.Length; i++)
            {
                var name = args[i].ToLowerInvariant(); var stem = Path.GetFileNameWithoutExtension(name); var ext = Path.GetExtension(name);
                uint h = JenkHash.GenHash(stem);
                RpfFileEntry e = null;
                if (ext == ".ymap") e = cache.GetYmapEntry(h); else if (ext == ".ybn") e = cache.GetYbnEntry(h); else if (ext == ".ydr") e = cache.GetYdrEntry(h);
                else if (ext == ".ydd") e = cache.GetYddEntry(h); else if (ext == ".yft") e = cache.GetYftEntry(h);
                if (e == null) { Console.WriteLine("missing," + name); continue; }
                Save(e, outDir, ext.TrimStart('.'), ""); n++;
            }
        }
        Console.WriteLine("ok " + n);
        return 0;
    }
    static void Save(RpfFileEntry e, string outDir, string kind, string extra)
    {
        var bytes = e.File.ExtractFile(e);
        var rfe = e as RpfResourceFileEntry;
        if (rfe != null) bytes = ResourceBuilder.AddResourceHeader(rfe, ResourceBuilder.Compress(bytes));
        var path = Path.Combine(outDir, e.NameLower);
        File.WriteAllBytes(path, bytes);
        Console.WriteLine(kind + "," + e.NameLower + "," + e.Path + "," + bytes.Length + (extra.Length > 0 ? "," + extra : ""));
    }
}
