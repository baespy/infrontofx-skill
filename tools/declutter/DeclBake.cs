using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;
using System.Xml;
using CodeWalker.GameFiles;
using SharpDX;

// DeclBake: remove approved roadside props from the live map files by exact entity (archetype + position).
//   rpfinfo <gta> <rpf...>                       dlclist and dlc_patch packs of an update.rpf
//   bake <gta> <boxRoot> <started.tsv> <zones.tsv> <hides.tsv> <out> [--extras] [--dry]
// Entities are read and written through CodeWalker's XML (MetaXml/XmlMeta): its binary loader stops at 128 entities
// on some box files (the 128-entity trap), so nothing here trusts YmapFile.AllEntities.
static class B
{
    static readonly CultureInfo C = CultureInfo.InvariantCulture;
    static string F(float v) => v.ToString("0.###", C);

    static int Main(string[] a)
    {
        var pr = Process.GetCurrentProcess();
        pr.PriorityClass = ProcessPriorityClass.Idle;
        pr.ProcessorAffinity = (IntPtr)(1 << 5);
        if (a.Length > 0 && a[0] == "rpfinfo") return RpfInfo(a[1], a[2..]);
        if (a.Length > 6 && a[0] == "bake") return Bake(a[1], a[2], a[3], a[4], a[5], a[6], a.Contains("--extras"), a.Contains("--dry"), a.SkipWhile(x => x != "--scene").Skip(1).FirstOrDefault(), a.SkipWhile(x => x != "--add").Skip(1).FirstOrDefault());
        if (a.Length > 4 && a[0] == "colprobe") return ColProbe(a[1], a[2], a[3], a[4..]);
        if (a.Length > 2 && a[0] == "ydddiff") return YddDiff(a[1], a[2]);
        Console.WriteLine("modes: rpfinfo <gta> <rpf...> | bake <gta> <boxRoot> <started.tsv> <zones.tsv> <hides.tsv> <out> [--extras] [--dry]");
        return 1;
    }

    static int RpfInfo(string gta, string[] rpfs)
    {
        GTA5Keys.LoadFromPath(gta, null);
        foreach (var path in rpfs)
        {
            var rpf = new RpfFile(path, @"update\update.rpf");
            rpf.ScanStructure(null, e => Console.WriteLine("[err] " + e));
            var all = rpf.AllEntries.OfType<RpfFileEntry>().ToList();
            var packs = all.Select(e => e.Path.ToLowerInvariant()).Where(p => p.Contains(@"dlc_patch\")).Select(p => p.Split(@"dlc_patch\")[1].Split('\\')[0]).Distinct().OrderBy(x => x).ToList();
            Console.WriteLine($"== {Path.GetFileName(path)} entries {all.Count} dlc_patch packs {packs.Count}: {string.Join(" ", packs.Where(p => p.StartsWith("mp20")))}");
            foreach (var dl in all.Where(e => e.NameLower == "dlclist.xml"))
            {
                var items = Encoding.UTF8.GetString(rpf.ExtractFile(dl)).Split('\n').Where(l => l.Contains("<Item>")).Select(l => l.Trim()).ToList();
                Console.WriteLine($"   dlclist: {items.Count} items, last: {string.Join(" ", items.TakeLast(4))}");
            }
        }
        return 0;
    }

    // ---------------------------------------------------------------- ydd diff
    // ydddiff <gta> <dir>: every <dir>/*.ydd against the game's copy, both as CodeWalker XML; only lines inside
    // <IndexBuffer> may differ (shaders, parameters, textures, vertices, bounds must be identical).
    static int YddDiff(string gta, string dir)
    {
        GTA5Keys.LoadFromPath(gta, null);
        var cache = new GameFileCache(1536L * 1024 * 1024, 10.0, gta, "", false, "");
        cache.EnableDlc = true; cache.LoadPeds = false; cache.LoadVehicles = false; cache.LoadAudio = false;
        cache.Init(_ => { }, _ => { });
        var tmp = Path.Combine(Path.GetTempPath(), "declydd"); Directory.CreateDirectory(tmp);
        int files = 0, bad = 0;
        foreach (var f in Directory.GetFiles(dir, "*.ydd").OrderBy(x => x))
        {
            var name = Path.GetFileNameWithoutExtension(f).ToLowerInvariant();
            var ye = cache.GetYddEntry(JenkHash.GenHash(name));
            if (ye == null) { Console.WriteLine($"NOSRC {name}"); bad++; continue; }
            var a0 = YddXml.GetXml(cache.RpfMan.GetFile<YddFile>(ye), tmp).Split('\n');
            var y1 = new YddFile(); RpfFile.LoadResourceFile(y1, File.ReadAllBytes(f), 165);
            var a1 = YddXml.GetXml(y1, tmp).Split('\n');
            int diff = 0, outside = 0; bool inIdx = false;
            if (a0.Length != a1.Length) { Console.WriteLine($"LINES {name} {a0.Length} -> {a1.Length}"); bad++; continue; }
            for (int i = 0; i < a0.Length; i++)
            {
                var t = a0[i].Trim();
                if (t.StartsWith("<IndexBuffer")) inIdx = true;
                if (a0[i] != a1[i]) { diff++; if (!inIdx) { outside++; if (outside <= 3) Console.WriteLine($"  {name}:{i} {t[..Math.Min(80, t.Length)]}"); } }
                if (t.StartsWith("</IndexBuffer")) inIdx = false;
            }
            files++;
            if (outside > 0 || diff == 0) bad++;
            Console.WriteLine($"{(outside == 0 && diff > 0 ? "ok" : "FAIL")} {name} lines {a0.Length}, differing {diff}, outside index buffers {outside}");
        }
        Console.WriteLine($"ydd files {files}, failed {bad}");
        return bad == 0 ? 0 : 2;
    }

    // ---------------------------------------------------------------- collision probe
    // colprobe <gta> <removed.tsv> <out.tsv> <inventory.tsv...>
    // Per removed prop archetype: does its own drawable carry collision (so it goes with the entity), and does the
    // static map collision (every vanilla .ybn) hold polygons that sit wholly inside its placed box above its base
    // (a separate copy that would stay)? Samples up to 25 placements per archetype; orientation from the inventory.
    static int ColProbe(string gta, string removedTsv, string outTsv, string[] invs)
    {
        var sw = Stopwatch.StartNew();
        GTA5Keys.LoadFromPath(gta, null);
        var cache = new GameFileCache(1536L * 1024 * 1024, 10.0, gta, "", false, "");
        cache.EnableDlc = true; cache.LoadPeds = false; cache.LoadVehicles = false; cache.LoadAudio = false;
        cache.Init(_ => { }, _ => { });
        var rm = File.ReadLines(removedTsv).Skip(1).Select(l => l.Split('\t')).Where(p => p[11] == "0").ToList();
        var removedArch = rm.Select(p => p[5]).ToHashSet();
        var rot = new Dictionary<(string, string, string), Quaternion>();
        foreach (var inv in invs)
            foreach (var p in File.ReadLines(inv).Skip(1).Select(l => l.Split('\t')))
                rot[(p[1], float.Parse(p[2], C).ToString("0.##", C), float.Parse(p[3], C).ToString("0.##", C))] = new Quaternion(float.Parse(p[16], C), float.Parse(p[17], C), float.Parse(p[18], C), float.Parse(p[19], C));
        var samples = new List<(string arch, Vector3 p, Quaternion q, Archetype ar)>();
        foreach (var g in rm.GroupBy(p => p[5]))
        {
            var ar = cache.GetArchetype(NameHash(g.Key));
            if (ar == null) continue;
            var l = g.ToList(); int step = Math.Max(1, l.Count / 25);
            for (int i = 0; i < l.Count; i += step)
            {
                var p = l[i]; var pos = new Vector3(float.Parse(p[7], C), float.Parse(p[8], C), float.Parse(p[9], C));
                var q = rot.TryGetValue((g.Key, pos.X.ToString("0.##", C), pos.Y.ToString("0.##", C)), out var qq) ? qq : Quaternion.Identity;
                samples.Add((g.Key, pos, q, ar));
            }
        }
        var grid = new Dictionary<(int, int), List<int>>();
        for (int i = 0; i < samples.Count; i++)
        {
            var k = ((int)Math.Floor(samples[i].p.X / 64f), (int)Math.Floor(samples[i].p.Y / 64f));
            if (!grid.TryGetValue(k, out var l)) grid[k] = l = new();
            l.Add(i);
        }
        var hits = new int[samples.Count]; var hitPolys = new int[samples.Count];
        // vanilla ybn winners by name: dlc_patch > dlc > base
        var dlcIdx = new Dictionary<string, int>();
        for (int i = 0; i < cache.DlcActiveRpfs.Count; i++) { var m = Regex.Match(cache.DlcActiveRpfs[i].Path.ToLowerInvariant(), @"dlcpacks\\([^\\]+)\\dlc\.rpf"); if (m.Success) dlcIdx[m.Groups[1].Value] = i; }
        int Rank(RpfFileEntry e) { var p = e.Path.ToLowerInvariant(); var m = Regex.Match(p, @"(?:dlcpacks|dlc_patch)\\([^\\]+)\\"); if (!m.Success) return 0; if (!dlcIdx.TryGetValue(m.Groups[1].Value, out var i)) return -1; return 2 * (1 + i) + (p.Contains("dlc_patch") ? 1 : 0); }
        var ybns = new Dictionary<string, RpfFileEntry>();
        foreach (var r in cache.AllRpfs)
            foreach (var e in r.AllEntries)
                if (e is RpfFileEntry fe && fe.NameLower.EndsWith(".ybn") && Rank(fe) >= 0 && (!ybns.TryGetValue(fe.NameLower, out var o) || Rank(fe) > Rank(o))) ybns[fe.NameLower] = fe;
        int nY = 0, nPoly = 0;
        foreach (var fe in ybns.Values)
        {
            YbnFile yb;
            try { yb = cache.RpfMan.GetFile<YbnFile>(fe); } catch { continue; }
            if (yb?.Bounds == null) continue;
            var bb = yb.Bounds;
            int x0 = (int)Math.Floor(bb.BoxMin.X / 64f), x1 = (int)Math.Floor(bb.BoxMax.X / 64f), y0 = (int)Math.Floor(bb.BoxMin.Y / 64f), y1 = (int)Math.Floor(bb.BoxMax.Y / 64f);
            if (x1 - x0 > 200 || y1 - y0 > 200) continue;
            var near = new List<int>();
            for (int x = x0; x <= x1; x++) for (int y = y0; y <= y1; y++) if (grid.TryGetValue((x, y), out var l)) near.AddRange(l);
            if (near.Count == 0) continue;
            nY++;
            var stack = new Stack<Bounds>(); stack.Push(bb);
            while (stack.Count > 0)
            {
                var b = stack.Pop();
                if (b is BoundComposite bc) { foreach (var ch in bc.Children?.data_items ?? Array.Empty<Bounds>()) if (ch != null) stack.Push(ch); continue; }
                if (b is not BoundGeometry bg || bg.Polygons == null) continue;
                foreach (var poly in bg.Polygons)
                {
                    if (poly == null) continue;
                    var vs = poly.VertexPositions; if (vs == null || vs.Length == 0) continue;
                    nPoly++;
                    var c = vs[0];
                    foreach (var i in near)
                    {
                        var s = samples[i];
                        if (Math.Abs(c.X - s.p.X) > s.ar.BSRadius + 1 || Math.Abs(c.Y - s.p.Y) > s.ar.BSRadius + 1) continue;
                        var inv = Quaternion.Invert(s.q); bool all = true, up = false;
                        foreach (var v in vs)
                        {
                            var l = Vector3.Transform(v - s.p, inv);
                            if (l.X < s.ar.BBMin.X - 0.1f || l.Y < s.ar.BBMin.Y - 0.1f || l.Z < s.ar.BBMin.Z - 0.1f || l.X > s.ar.BBMax.X + 0.1f || l.Y > s.ar.BBMax.Y + 0.1f || l.Z > s.ar.BBMax.Z + 0.1f) { all = false; break; }
                            if (l.Z > s.ar.BBMin.Z + 0.3f) up = true;
                        }
                        if (all && up) { hitPolys[i]++; }
                    }
                }
            }
            if (nY % 200 == 0) Console.WriteLine($"[{sw.Elapsed:mm\\:ss}] ybns scanned {nY}, polygons {nPoly}");
        }
        for (int i = 0; i < samples.Count; i++) hits[i] = hitPolys[i] > 0 ? 1 : 0;
        using var w = new StreamWriter(outTsv);
        w.WriteLine("arch\tremoved\tsampled\tsamples_with_static_ybn_polys\tmax_polys\tembedded_collision\tdrawable");
        foreach (var g in samples.Select((s, i) => (s, i)).GroupBy(x => x.s.arch).OrderByDescending(g => g.Count(x => hits[x.i] > 0)))
        {
            var ar = g.First().s.ar; string kind = "none"; bool emb = false;
            try
            {
                if (ar.DrawableDict.Hash != 0 && cache.GetYddEntry(ar.DrawableDict.Hash) is RpfFileEntry de) { kind = "ydd"; var yd = cache.RpfMan.GetFile<YddFile>(de); emb = yd?.Dict != null && yd.Dict.TryGetValue(ar.Hash, out var d) && d.Bound != null; }
                else if (cache.GetYftEntry(ar.Hash) is RpfFileEntry fe2) { kind = "yft"; var yf = cache.RpfMan.GetFile<YftFile>(fe2); emb = yf?.Fragment?.PhysicsLODGroup != null || yf?.Fragment?.Drawable?.Bound != null; }
                else if (cache.GetYdrEntry(ar.Hash) is RpfFileEntry re) { kind = "ydr"; var yr = cache.RpfMan.GetFile<YdrFile>(re); emb = yr?.Drawable?.Bound != null; }
            }
            catch { kind += "?"; }
            w.WriteLine($"{g.Key}\t{rm.Count(p => p[5] == g.Key)}\t{g.Count()}\t{g.Count(x => hits[x.i] > 0)}\t{g.Max(x => hitPolys[x.i])}\t{(emb ? 1 : 0)}\t{kind}");
        }
        Console.WriteLine($"[{sw.Elapsed:mm\\:ss}] done: {samples.Count} samples of {removedArch.Count} archetypes, {ybns.Count} ybns ({nY} near a sample), {nPoly} polygons");
        return 0;
    }

    // ---------------------------------------------------------------- model
    class Ent
    {
        public Ym F; public int I; public uint H; public string Arch = ""; public Vector3 P; public Quaternion Q; public float S = 1;
        public long Flags; public int Parent; public int Lvl; public int Kids; public bool Mlo; public float Sxy = 1, Sz = 1;
        public bool InPar => (Flags & 8) != 0;
        public Vector3 BC; public float BR;
        public int NewKids; public bool Removed; public string Why = "";
        public string Key => $"{F.Name}:{F.Res}:{I}";
    }
    class Ym
    {
        public string Name = ""; public uint Hash; public string Kind = ""; public string Res = ""; public string Src = ""; public string Rel = "";
        public RpfFileEntry? Entry; public byte[]? Bytes; public YmapFile? Y; public uint ParentHash;
        public XmlDocument? Doc; public List<Ent>? E; public int Meta, Bin; public bool Trap; public bool Live = true;
        public bool Touched; public List<string> Notes = new(); public XmlDocument? Out; public List<Ent>? E2;
        public HashSet<int> DropLights = new();
    }
    record Zone(float x1, float y1, float z1, float x2, float y2, float z2, string label, int city);

    static int Lvl(string s) => s switch
    {
        "LODTYPES_DEPTH_HD" => 0, "LODTYPES_DEPTH_LOD" => 1, "LODTYPES_DEPTH_SLOD1" => 2, "LODTYPES_DEPTH_SLOD2" => 3,
        "LODTYPES_DEPTH_SLOD3" => 4, "LODTYPES_DEPTH_ORPHANHD" => 5, "LODTYPES_DEPTH_SLOD4" => 6, _ => -1
    };
    static uint NameHash(string an) => an.StartsWith("hash_") ? Convert.ToUInt32(an[5..], 16) : JenkHash.GenHash(an.ToLowerInvariant());
    static int IntV(XmlNode it, string f) => int.Parse(it.SelectSingleNode(f).Attributes["value"].Value, C);
    static float FltV(XmlNode it, string f) => float.Parse(it.SelectSingleNode(f).Attributes["value"].Value, C);
    static Vector3 V3(XmlNode n) => new(float.Parse(n.Attributes["x"].Value, C), float.Parse(n.Attributes["y"].Value, C), float.Parse(n.Attributes["z"].Value, C));
    static Vector3 V3Items(XmlNode it) => new(FltV(it, "x"), FltV(it, "y"), FltV(it, "z"));
    // CodeWalker's YmapEntityDef: a non-identity stored rotation is inverted (checked against the binary loader at start)
    static Quaternion Orient(XmlNode r)
    {
        var q = new Quaternion(float.Parse(r.Attributes["x"].Value, C), float.Parse(r.Attributes["y"].Value, C), float.Parse(r.Attributes["z"].Value, C), float.Parse(r.Attributes["w"].Value, C));
        return q == Quaternion.Identity ? q : Quaternion.Invert(q);
    }

    static XmlDocument Dump(YmapFile y)
    {
        var d = new XmlDocument();
        d.LoadXml(MetaXml.GetXml(y, out _));
        return d;
    }
    static YmapFile Load(byte[] b) { var y = new YmapFile(); RpfFile.LoadResourceFile(y, b, 2); return y; }

    // whitespace-insensitive canonical form (text arrays are re-wrapped by MetaXml in rows of 10)
    // and empty-element form (XmlDocument.Clone writes <a /> where the parser kept <a></a>)
    static string Canon(XmlDocument d) => Regex.Replace(Regex.Replace(Regex.Replace(d.DocumentElement.OuterXml, @"\s+", " "), @"> | <", m => m.Value.Trim()), @"<([\w:]+)([^<>]*?) ?/>", "<$1$2></$1>");

    static List<Ent> ParseEnts(Ym f, XmlDocument? d = null)
    {
        var l = new List<Ent>();
        var items = (d ?? f.Doc).SelectNodes("/CMapData/entities/Item");
        for (int i = 0; i < items.Count; i++)
        {
            var it = items[i];
            var e = new Ent { F = f, I = i, Mlo = it.Attributes["type"]?.Value != "CEntityDef" };
            e.Arch = it.SelectSingleNode("archetypeName").InnerText;
            e.H = NameHash(e.Arch);
            e.P = V3(it.SelectSingleNode("position"));
            e.Q = Orient(it.SelectSingleNode("rotation"));
            e.Sxy = FltV(it, "scaleXY"); e.Sz = FltV(it, "scaleZ");
            e.S = Math.Max(Math.Max(Math.Abs(e.Sxy), Math.Abs(e.Sz)), 0.001f);
            e.Flags = long.Parse(it.SelectSingleNode("flags").Attributes["value"].Value, C);
            e.Parent = IntV(it, "parentIndex");
            e.Lvl = Lvl(it.SelectSingleNode("lodLevel").InnerText);
            e.Kids = e.NewKids = IntV(it, "numChildren");
            l.Add(e);
        }
        return l;
    }

    // ---------------------------------------------------------------- bake
    static int Bake(string gta, string boxRoot, string startedTsv, string zonesTsv, string hidesTsv, string outDir, bool extras, bool dry, string? scene = null, string? addArch = null)
    {
        var sw = Stopwatch.StartNew();
        void Log(string s) => Console.WriteLine($"[{sw.Elapsed:mm\\:ss}] {s}");
        var rep = Path.Combine(outDir, "_report"); Directory.CreateDirectory(rep);
        GTA5Keys.LoadFromPath(gta, null);
        var cache = new GameFileCache(1536L * 1024 * 1024, 10.0, gta, "", false, "");
        cache.EnableDlc = true; cache.LoadPeds = false; cache.LoadVehicles = false; cache.LoadAudio = false;
        cache.Init(_ => { }, e => Console.WriteLine("[cache] " + e));
        Log($"cache YmapDict={cache.YmapDict.Count} dlc={cache.DlcActiveRpfs.Count}");

        // zones (DeclDump rule: first zone containing the point in 3D, else in 2D; zones.tsv is smallest-first)
        var zones = File.ReadLines(zonesTsv).Skip(1).Select(l => l.Split('\t')).Select(p => new Zone(float.Parse(p[0], C), float.Parse(p[1], C), float.Parse(p[2], C), float.Parse(p[3], C), float.Parse(p[4], C), float.Parse(p[5], C), p[6], int.Parse(p[7]))).ToList();
        Zone? ZoneOf(Vector3 p) => zones.FirstOrDefault(z => p.X >= z.x1 && p.X <= z.x2 && p.Y >= z.y1 && p.Y <= z.y2 && p.Z >= z.z1 && p.Z <= z.z2)
                                  ?? zones.FirstOrDefault(z => p.X >= z.x1 && p.X <= z.x2 && p.Y >= z.y1 && p.Y <= z.y2);
        var cz = zones.Where(z => z.city == 1).ToList();
        float bx1 = cz.Min(z => z.x1) - 60, by1 = cz.Min(z => z.y1) - 60, bx2 = cz.Max(z => z.x2) + 60, by2 = cz.Max(z => z.y2) + 60;

        // live set: vanilla winners (YmapDict + light ymaps from every rpf, DLC rank) replaced by started box copies
        var dlcIdx = new Dictionary<string, int>();
        for (int i = 0; i < cache.DlcActiveRpfs.Count; i++)
        {
            var m = Regex.Match(cache.DlcActiveRpfs[i].Path.ToLowerInvariant(), @"dlcpacks\\([^\\]+)\\dlc\.rpf");
            if (m.Success) dlcIdx[m.Groups[1].Value] = i;
        }
        int Rank(RpfFileEntry e)
        {
            var p = e.Path.ToLowerInvariant();
            var m = Regex.Match(p, @"(?:dlcpacks|dlc_patch)\\([^\\]+)\\");
            if (!m.Success) return 0;
            if (!dlcIdx.TryGetValue(m.Groups[1].Value, out var i)) return -1;
            return 2 * (1 + i) + (p.Contains("dlc_patch") ? 1 : 0);
        }
        bool IsLight(string n) => n.Contains("lodlights") || n.Contains("distantlights") || n.Contains("distlodlights");
        var vanilla = new Dictionary<string, RpfFileEntry>();
        foreach (var kv in cache.YmapDict) vanilla[Path.GetFileNameWithoutExtension(kv.Value.NameLower)] = kv.Value;
        var allNames = new HashSet<string>();
        var lightGroups = new Dictionary<string, List<RpfFileEntry>>();
        foreach (var r in cache.AllRpfs)
            foreach (var e in r.AllEntries)
                if (e is RpfFileEntry fe && fe.NameLower.EndsWith(".ymap"))
                {
                    var n = Path.GetFileNameWithoutExtension(fe.NameLower);
                    allNames.Add(n); JenkIndex.Ensure(n);
                    if (IsLight(n)) { if (!lightGroups.TryGetValue(n, out var l)) lightGroups[n] = l = new(); l.Add(fe); }
                }
        foreach (var kv in lightGroups)
            if (!vanilla.ContainsKey(kv.Key)) { var best = kv.Value.OrderByDescending(Rank).First(); if (Rank(best) >= 0) vanilla[kv.Key] = best; }

        var started = File.ReadLines(startedTsv).Skip(1).Select(l => l.Split('\t')).ToDictionary(p => p[0], p => int.Parse(p[1]));
        var files = new List<Ym>();
        var live = new Dictionary<string, Ym>();
        foreach (var n in vanilla.Keys) live[n] = new Ym { Name = n, Kind = "vanilla", Entry = vanilla[n], Src = vanilla[n].Path };
        var boxCopies = new List<(Ym y, int rank)>();
        foreach (var f in Directory.GetFiles(boxRoot, "*.ymap", SearchOption.AllDirectories))
        {
            var parts = f.Replace('\\', '/').Split('/');
            int si = Array.IndexOf(parts, "stream");
            var res = si > 0 ? parts[si - 1] : parts[^2];
            if (!started.TryGetValue(res, out var rank)) continue;
            int ri = Array.LastIndexOf(parts, res);
            var n = Path.GetFileNameWithoutExtension(f).ToLowerInvariant();
            JenkIndex.Ensure(n);
            boxCopies.Add((new Ym { Name = n, Res = res, Src = f, Rel = string.Join("/", parts[(ri + 1)..]) }, rank));
        }
        var dupes = new List<string>();
        foreach (var g in boxCopies.GroupBy(b => b.y.Name))
        {
            var ord = g.OrderByDescending(b => b.rank).ToList();   // the resource started last wins the name
            var w = ord[0].y;
            w.Kind = vanilla.ContainsKey(g.Key) ? "override" : allNames.Contains(g.Key) ? "twin" : "new";
            live[g.Key] = w;
            foreach (var l in ord.Skip(1)) { l.y.Kind = w.Kind; l.y.Live = false; files.Add(l.y); dupes.Add($"{g.Key}\tlive {w.Res} ({ord[0].rank})\tshadowed {l.y.Res} ({l.rank})"); }
        }
        files.AddRange(live.Values);
        foreach (var f in files) f.Hash = JenkHash.GenHash(f.Name);
        var byHash = live.Values.ToDictionary(f => f.Hash, f => f);
        File.WriteAllLines(Path.Combine(rep, "dupes.tsv"), dupes);
        Log($"live {live.Count} (box {live.Values.Count(f => f.Kind != "vanilla")}, shadowed box copies {dupes.Count})");

        // binary pass: header, parent, extents, trap check
        int fail = 0;
        foreach (var f in files)
        {
            try
            {
                if (f.Entry != null) { f.Y = cache.RpfMan.GetFile<YmapFile>(f.Entry); f.Bytes = f.Entry.File.ExtractFile(f.Entry); }
                else { f.Bytes = File.ReadAllBytes(f.Src); f.Y = Load(f.Bytes); }
                f.ParentHash = f.Y.CMapData.parent.Hash;
                f.Meta = (int)f.Y._CMapData.entities.Count1;
                f.Bin = f.Y.AllEntities?.Length ?? 0;
            }
            catch (Exception ex) { fail++; f.Y = null; f.Notes.Add("load fail " + ex.Message); }
        }
        Log($"binary load: {files.Count - fail} ok, {fail} failed");

        bool Near(YmapFile y)
        {
            var mn = y.CMapData.streamingExtentsMin; var mx = y.CMapData.streamingExtentsMax;
            return !(mx.X < bx1 || mn.X > bx2 || mx.Y < by1 || mn.Y > by2);
        }
        var childFiles = new Dictionary<uint, List<Ym>>();
        foreach (var f in files.Where(f => f.Y != null && f.ParentHash != 0))
        {
            if (!childFiles.TryGetValue(f.ParentHash, out var l)) childFiles[f.ParentHash] = l = new();
            l.Add(f);
        }
        // XML pass: entity ymaps near the city (core), their LOD ancestors (core), and one level of child files of the
        // core so every core parent has its complete child list
        var core = new HashSet<Ym>(files.Where(f => f.Y != null && f.Meta > 0 && Near(f.Y)));
        foreach (var f in core.ToList())
            for (var c = f; c.ParentHash != 0 && byHash.TryGetValue(c.ParentHash, out var p) && p.Y != null && p.Meta > 0 && core.Add(p); c = p) { }
        var want = new HashSet<Ym>(core);
        foreach (var f in core) if (childFiles.TryGetValue(f.Hash, out var cl)) foreach (var c in cl) if (c.Y != null && c.Meta > 0) want.Add(c);
        int trapped = 0, orientChecked = 0, orientBad = 0;
        foreach (var f in want)
        {
            f.Doc = Dump(f.Y);
            f.E = ParseEnts(f);
            f.Trap = f.E.Count != f.Bin || f.E.Count != f.Meta;
            if (f.Trap) trapped++;
            // the binary loader's first entities must agree with the XML (order, archetype, position, orientation)
            var be = f.Y.AllEntities ?? Array.Empty<YmapEntityDef>();
            for (int i = 0; i < Math.Min(be.Length, f.E.Count); i++)
            {
                var x = f.E[i]; if (x.Mlo || be[i].IsMlo) continue;
                orientChecked++;
                if (be[i].CEntityDef.archetypeName.Hash != x.H || Vector3.Distance(be[i].Position, x.P) > 0.001f ||
                    Math.Abs(Quaternion.Dot(be[i].Orientation, x.Q)) < 0.9999f) orientBad++;
            }
        }
        Log($"xml pass: {want.Count} entity ymaps, {want.Sum(f => f.E.Count)} entities, trapped {trapped}, binary/xml agreement checked {orientChecked} bad {orientBad}");
        if (orientBad > 0) { Console.WriteLine("ABORT: XML entity parse disagrees with CodeWalker's binary loader"); return 3; }

        // spheres (for light ownership) and the hash grid (for hide matching)
        var grid = new Dictionary<(uint, int, int), List<Ent>>();
        var sgrid = new Dictionary<(int, int), List<Ent>>();
        var liveWant = want.Where(f => f.Live).ToList();
        foreach (var f in want)
            foreach (var e in f.E)
            {
                if (e.Mlo) continue;
                var k = (e.H, (int)Math.Floor(e.P.X), (int)Math.Floor(e.P.Y));
                if (!grid.TryGetValue(k, out var gl)) grid[k] = gl = new();
                gl.Add(e);
                if (!f.Live) continue;
                var ar = cache.GetArchetype(e.H);
                if (ar == null) continue;
                e.BC = e.P + Vector3.Transform(ar.BSCenter * e.S, e.Q);
                e.BR = ar.BSRadius * e.S;
                if (e.BR <= 0 || e.BR > 25f) continue;
                var sk = ((int)Math.Floor(e.BC.X / 32f), (int)Math.Floor(e.BC.Y / 32f));
                if (!sgrid.TryGetValue(sk, out var sl)) sgrid[sk] = sl = new();
                sl.Add(e);
            }

        // hides -> entities: same archetype hash within 0.3 m (the CreateModelHide radius the client hide used)
        var hides = File.ReadLines(hidesTsv).Skip(1).Select(l => l.Split('\t')).ToList();
        var approvedArch = new HashSet<uint>();
        var groupOf = new Dictionary<uint, string>();
        var hideGrid = new Dictionary<(uint, int, int), List<Vector3>>();
        int unmatched = 0, multi = 0;
        var um = new List<string>();
        var matchedBy = new Dictionary<Ent, string>();
        foreach (var h in hides)
        {
            uint hh = NameHash(h[0]); var p = new Vector3(float.Parse(h[2], C), float.Parse(h[3], C), float.Parse(h[4], C));
            groupOf[hh] = h[1];
            var hk = (hh, (int)Math.Floor(p.X), (int)Math.Floor(p.Y));
            if (!hideGrid.TryGetValue(hk, out var hl)) hideGrid[hk] = hl = new();
            hl.Add(p);
            int hits = 0;
            for (int dx = -1; dx <= 1; dx++)
                for (int dy = -1; dy <= 1; dy++)
                    if (grid.TryGetValue((hh, hk.Item2 + dx, hk.Item3 + dy), out var gl))
                        foreach (var e in gl)
                            if (Vector3.Distance(e.P, p) <= 0.3f) { hits++; matchedBy.TryAdd(e, "hide"); }
            if (hits == 0) { unmatched++; um.Add(string.Join("\t", h)); }
            else if (hits > 1) multi++;
        }
        File.WriteAllLines(Path.Combine(rep, "hides_unmatched.tsv"), um);
        // hide rows are LOD parents when their entity has children; the rest are the approved prop archetypes
        foreach (var e in matchedBy.Keys) if (e.Kids == 0 && e.Lvl is 0 or 5) approvedArch.Add(e.H);
        Log($"hides {hides.Count}: entities matched {matchedBy.Count} (incl. shadowed copies), unmatched hides {unmatched}, hides with >1 entity {multi}");
        // families approved later (archetype<TAB>group per line): every city placement of them goes
        var added = new HashSet<uint>();
        if (addArch != null)
            foreach (var p in File.ReadLines(addArch).Where(l => l.Trim().Length > 0 && !l.StartsWith("#")).Select(l => l.Split('\t')))
            {
                uint h = NameHash(p[0].Trim()); added.Add(h); approvedArch.Add(h);
                groupOf[h] = p.Length > 1 ? p[1].Trim() : "added";
            }

        // city entities of approved archetypes that no hide covered (trapped tails, our own additions, newer data)
        var missed = new List<string>();
        foreach (var f in want.Where(f => f.Live))
            foreach (var e in f.E)
            {
                if (e.Mlo || !approvedArch.Contains(e.H) || matchedBy.ContainsKey(e)) continue;
                var z = ZoneOf(e.P);
                if (z == null || z.city != 1) continue;
                bool tail = f.Trap && e.I >= f.Bin;
                if (added.Contains(e.H)) { if (e.Kids == 0 && e.Lvl is 0 or 5) matchedBy.TryAdd(e, "added_family"); continue; }
                missed.Add($"{f.Name}\t{f.Kind}\t{f.Res}\t{e.I}\t{e.Arch}\t{groupOf.GetValueOrDefault(e.H)}\t{F(e.P.X)}\t{F(e.P.Y)}\t{F(e.P.Z)}\t{z.label}\t{(tail ? "trapped_tail" : "not_in_hides")}");
                if (extras && tail) matchedBy.TryAdd(e, "extra_trapped_tail");
            }
        foreach (var f in want.Where(f => !f.Live))
            foreach (var e in f.E.Where(e => !e.Mlo && e.Kids == 0 && added.Contains(e.H)))
                if (ZoneOf(e.P) is Zone z && z.city == 1) matchedBy.TryAdd(e, "added_family");
        Log($"added families: {added.Count} archetypes, {matchedBy.Count(kv => kv.Value == "added_family" && kv.Key.F.Live)} city placements");
        File.WriteAllLines(Path.Combine(rep, "city_not_hidden.tsv"), new[] { "ymap\tkind\tres\tidx\tarch\tgroup\tx\ty\tz\tzone\treason" }.Concat(missed));
        Log($"approved-archetype city entities no hide covered: {missed.Count} (trapped tail {missed.Count(m => m.EndsWith("trapped_tail"))}){(extras ? " -> trapped tails INCLUDED" : "")}");

        // ---------------------------------------------------------------- LOD graph
        Ent? ParentOf(Ent e)
        {
            if (e.Parent < 0) return null;
            Ym? pf = e.InPar ? (byHash.TryGetValue(e.F.ParentHash, out var p) ? p : null) : e.F;
            if (!e.F.Live && e.InPar) return null;           // a shadowed copy never decides its parent's count
            if (pf?.E == null || e.Parent >= pf.E.Count) return null;
            return pf.E[e.Parent];
        }
        var kids = new Dictionary<Ent, List<Ent>>();
        int dangling = 0;
        foreach (var f in want.Where(f => f.Live))
            foreach (var e in f.E)
            {
                if (e.Parent < 0) continue;
                var p = ParentOf(e);
                if (p == null) { dangling++; continue; }
                if (!kids.TryGetValue(p, out var l)) kids[p] = l = new();
                l.Add(e);
            }
        // every link must land on a LOD-level entity in range; every core parent's numChildren must equal its children
        (int mism, int dang, int lvl) Graph(Func<Ym, List<Ent>> cur, List<string> log)
        {
            var have = new Dictionary<(Ym, int), int>();
            int dg = 0, bl = 0, mm = 0;
            foreach (var f in want.Where(f => f.Live))
                foreach (var e in cur(f))
                {
                    if (e.Parent < 0) continue;
                    Ym? pf = e.InPar ? (byHash.TryGetValue(f.ParentHash, out var p) ? p : null) : f;
                    var pc = pf?.E == null ? null : cur(pf);
                    if (pc == null || e.Parent >= pc.Count || pc[e.Parent].Mlo) { if (core.Contains(f) && ++dg <= 20) log.Add($"DANGLING {f.Name} {e.Arch} -> #{e.Parent}"); continue; }
                    var par = pc[e.Parent];
                    if ((par.Lvl is 0 or 5 || (par.Lvl != 6 && par.Lvl <= e.Lvl && e.Lvl != 5)) && ++bl <= 20) log.Add($"LEVEL {f.Name} {e.Arch} lvl {e.Lvl} -> {par.Arch} lvl {par.Lvl}");
                    var k = (pf, e.Parent); have[k] = have.GetValueOrDefault(k) + 1;
                }
            foreach (var f in core.Where(f => f.Live))
            {
                var c = cur(f);
                for (int i = 0; i < c.Count; i++)
                {
                    int h = have.GetValueOrDefault((f, i));
                    if (h != c[i].Kids && ++mm <= 20) log.Add($"NUMCHILDREN {f.Name}:{i} {c[i].Arch} says {c[i].Kids}, has {h}");
                }
            }
            return (mm, dg, bl);
        }
        var preLog = new List<string>();
        var (kidMismatch0, dangling0, lvl0) = Graph(f => f.E, preLog);
        File.WriteAllLines(Path.Combine(rep, "lod_before.txt"), preLog);
        Log($"LOD graph (before): parents {kids.Count}, core numChildren mismatches {kidMismatch0}, dangling links {dangling0}, level violations {lvl0}");

        // a prop that something kept stands on stays (no floating oil cans, bottles or scrap-job wrecks)
        var standGrid = new Dictionary<(int, int), List<Ent>>();
        foreach (var f in want.Where(f => f.Live)) foreach (var e in f.E.Where(e => !e.Mlo && e.Lvl is 0 or 5))
        { var k = ((int)Math.Floor(e.P.X / 8f), (int)Math.Floor(e.P.Y / 8f)); if (!standGrid.TryGetValue(k, out var l)) standGrid[k] = l = new(); l.Add(e); }
        List<(Ent sup, Ent top)> Resting(IEnumerable<Ent> sups, Func<Ent, bool> kept)
        {
            var res = new List<(Ent, Ent)>();
            foreach (var r in sups)
            {
                var ar = cache.GetArchetype(r.H); if (ar == null || ar.BBMax.Z - ar.BBMin.Z < 0.3f) continue;
                var inv = Quaternion.Invert(r.Q); int cx = (int)Math.Floor(r.P.X / 8f), cy = (int)Math.Floor(r.P.Y / 8f);
                for (int gx = cx - 1; gx <= cx + 1; gx++) for (int gy = cy - 1; gy <= cy + 1; gy++)
                    if (standGrid.TryGetValue((gx, gy), out var kl)) foreach (var k in kl)
                    {
                        if (k == r || !kept(k)) continue;
                        var l = Vector3.Transform(k.P - r.P, inv) / r.S;
                        if (l.X >= ar.BBMin.X && l.X <= ar.BBMax.X && l.Y >= ar.BBMin.Y && l.Y <= ar.BBMax.Y && l.Z >= ar.BBMax.Z - 0.3f && l.Z <= ar.BBMax.Z + 0.5f) res.Add((r, k));
                    }
            }
            return res;
        }
        var supportKeep = new HashSet<Ent>();
        var supRows = new List<string> { "kept_support\tsupport_pos\tsupport_ymap\tresting_kept\tresting_pos" };
        for (bool more = true; more;)
        {
            more = false;
            foreach (var (s, t) in Resting(matchedBy.Keys.Where(e => e.F.Live && e.Kids == 0 && !supportKeep.Contains(e)), e => !matchedBy.ContainsKey(e) || supportKeep.Contains(e)))
                if (supportKeep.Add(s)) { more = true; supRows.Add($"{s.Arch}\t{F(s.P.X)},{F(s.P.Y)},{F(s.P.Z)}\t{s.F.Name}\t{t.Arch}\t{F(t.P.X)},{F(t.P.Y)},{F(t.P.Z)}"); }
        }
        File.WriteAllLines(Path.Combine(rep, "kept_as_support.tsv"), supRows);
        var supportKeys = supportKeep.Select(e => (e.H, (int)Math.Round(e.P.X * 10), (int)Math.Round(e.P.Y * 10))).ToHashSet();
        Log($"approved props kept because something kept stands on them: {supportKeep.Count}");

        // removal set: matched live entities; a matched parent goes only when every child goes
        var removed = new HashSet<Ent>(matchedBy.Keys.Where(e => e.F.Live && e.Kids == 0 && !supportKeep.Contains(e)));
        var refused = new List<string>();
        bool changed = true;
        var cascade = new List<Ent>();
        while (changed)
        {
            changed = false;
            foreach (var kv in kids)
            {
                if (removed.Contains(kv.Key) || kv.Value.Count != kv.Key.Kids) continue;
                if (kv.Value.All(removed.Contains))
                {
                    removed.Add(kv.Key); changed = true;
                    if (!matchedBy.ContainsKey(kv.Key)) cascade.Add(kv.Key);
                }
            }
        }
        foreach (var e in matchedBy.Keys.Where(e => e.F.Live && e.Kids > 0 && !removed.Contains(e)))
            refused.Add($"{e.F.Name}:{e.I}\t{e.Arch}\tapproved parent keeps {kids.GetValueOrDefault(e)?.Count(c => !removed.Contains(c))} of {e.Kids} children -> kept");
        var partial = kids.Where(kv => !removed.Contains(kv.Key) && kv.Value.Any(removed.Contains)).ToList();
        foreach (var e in removed) { e.Removed = true; e.Why = matchedBy.GetValueOrDefault(e) ?? "cascade"; }
        foreach (var kv in kids) kv.Key.NewKids = kv.Value.Count(c => !c.Removed) + (kv.Key.Kids - kv.Value.Count);
        File.WriteAllLines(Path.Combine(rep, "lod_refused.tsv"), refused);
        using (var w = new StreamWriter(Path.Combine(rep, "lod_partial.tsv")))
        {
            w.WriteLine("parent_ymap\tres\tidx\tarch\tlodLevel\tpos\tchildren\tremoved\tremoved_archs\tydd\tydd_bytes\tidentity_rot\tscale");
            foreach (var kv in partial.OrderBy(k => k.Key.Key))
            {
                var ar = cache.GetArchetype(kv.Key.H);
                var ye = ar != null && ar.DrawableDict.Hash != 0 ? cache.GetYddEntry(ar.DrawableDict.Hash) : null;
                w.WriteLine($"{kv.Key.F.Name}\t{kv.Key.F.Res}\t{kv.Key.I}\t{kv.Key.Arch}\t{kv.Key.Lvl}\t{F(kv.Key.P.X)},{F(kv.Key.P.Y)},{F(kv.Key.P.Z)}\t{kv.Value.Count}\t{kv.Value.Count(c => c.Removed)}\t{string.Join(",", kv.Value.Where(c => c.Removed).Select(c => c.Arch))}\t{ye?.Name ?? (ar == null ? "no_archetype" : "ydr")}\t{ye?.FileSize}\t{(kv.Key.Q == Quaternion.Identity ? 1 : 0)}\t{F(kv.Key.S)}");
            }
        }
        // shadowed box copies: drop the same placements by archetype + position, nothing else
        foreach (var f in want.Where(f => !f.Live))
            foreach (var e in f.E)
                if (!e.Mlo && e.Kids == 0 && matchedBy.ContainsKey(e) && !supportKeys.Contains((e.H, (int)Math.Round(e.P.X * 10), (int)Math.Round(e.P.Y * 10)))) { e.Removed = true; e.Why = "shadowed_copy"; }
        var rmLive = removed.ToList();
        Log($"remove {rmLive.Count} live entities: matched props {rmLive.Count(e => e.Kids == 0)}, approved LOD parents {rmLive.Count(e => e.Kids > 0 && matchedBy.ContainsKey(e))}, cascade parents not in hides {cascade.Count}; partial parents {partial.Count} ({partial.Sum(p => p.Value.Count(c => c.Removed))} children); refused parents {refused.Count}");

        // ---------------------------------------------------------------- lights
        Ent? Owner(Vector3 p)
        {
            Ent? best = null; float br = float.MaxValue;
            int cx = (int)Math.Floor(p.X / 32f), cy = (int)Math.Floor(p.Y / 32f);
            for (int gx = cx - 1; gx <= cx + 1; gx++)
                for (int gy = cy - 1; gy <= cy + 1; gy++)
                    if (sgrid.TryGetValue((gx, gy), out var sl))
                        foreach (var e in sl)
                            if (e.BR < br && Vector3.DistanceSquared(e.BC, p) <= e.BR * e.BR) { br = e.BR; best = e; }
            return best;
        }
        int lightFiles = 0, lightsSeen = 0, lightsDrop = 0;
        var lightRows = new List<string>();
        var lightPairs = new List<(Ym dist, Ym? child)>();
        var misaligned = new List<string>();
        foreach (var f in files.Where(f => f.Y?.DistantLODLights?.positions != null && f.Y.DistantLODLights.positions.Length > 0))
        {
            var cands = childFiles.GetValueOrDefault(f.Hash)?.Where(c => c.Y?.LODLights != null && (f.Live ? c.Live : c.Res == f.Res)).ToList() ?? new();
            if (cands.Count > 1) f.Notes.Add($"{cands.Count} lodlights children");
            var child = cands.FirstOrDefault(c => c.Live) ?? cands.FirstOrDefault();
            var pos = f.Y.DistantLODLights.positions;
            if (!Near(f.Y)) continue;
            // the two halves are matched by index; a pair whose counts already differ cannot be cut safely
            int cc = child == null ? -1 : Dump(child.Y).SelectNodes("/CMapData/LODLightsSOA/direction/Item").Count;
            if (child != null && cc != pos.Length)
            {
                int vd = vanilla.TryGetValue(f.Name, out var ve) ? (cache.RpfMan.GetFile<YmapFile>(ve)?.DistantLODLights?.positions?.Length ?? -1) : -1;
                int vc = vanilla.TryGetValue(child.Name, out var vce) ? Dump(cache.RpfMan.GetFile<YmapFile>(vce)).SelectNodes("/CMapData/LODLightsSOA/direction/Item").Count : -1;
                misaligned.Add($"{f.Name}\t{f.Res}\t{pos.Length}\t{child.Name}\t{child.Res}\t{cc}\tvanilla {vd}/{vc}\t{pos.Count(q => Owner(q.ToVector3()) is Ent o && o.Removed)}");
                continue;
            }
            lightPairs.Add((f, child));
            lightFiles++;
            for (int i = 0; i < pos.Length; i++)
            {
                lightsSeen++;
                var p = pos[i].ToVector3();
                var o = Owner(p);
                if (o == null || !o.Removed) continue;
                f.DropLights.Add(i); lightsDrop++;
                var col = f.Y.DistantLODLights.colours != null && i < f.Y.DistantLODLights.colours.Length ? f.Y.DistantLODLights.colours[i].ToString("X8") : "";
                lightRows.Add($"{f.Name}\t{f.Res}\t{child?.Name}\t{i}\t{(i < f.Y.DistantLODLights.CDistantLODLight.numStreetLights ? 1 : 0)}\t{F(p.X)}\t{F(p.Y)}\t{F(p.Z)}\t{col}\t{o.Arch}\t{groupOf.GetValueOrDefault(o.H)}\t{o.F.Name}:{o.I}");
            }
        }
        File.WriteAllLines(Path.Combine(rep, "lights_misaligned.tsv"), new[] { "dist_ymap\tres\tcount\tlodlights_ymap\tres\tcount\tvanilla dist/child\tkept_lights_owned_by_removed" }.Concat(misaligned));
        File.WriteAllLines(Path.Combine(rep, "lights_removed.tsv"), new[] { "dist_ymap\tres\tlodlights_ymap\tidx\tstreet\tx\ty\tz\targb\towner_arch\towner_group\towner" }.Concat(lightRows));
        Log($"lights: {lightFiles} distant-light ymaps near the city, {lightsSeen} lights, remove {lightsDrop}");

        // ---------------------------------------------------------------- edit through XML
        var newIdx = new Dictionary<Ym, int[]>();
        foreach (var f in want)
        {
            if (!f.E.Any(e => e.Removed)) continue;
            var m = new int[f.E.Count];
            for (int i = 0, k = 0; i < f.E.Count; i++) m[i] = f.E[i].Removed ? -1 : k++;
            newIdx[f] = m;
        }
        var touched = new HashSet<Ym>(newIdx.Keys);
        foreach (var kv in kids) if (kv.Key.NewKids != kv.Key.Kids && !kv.Key.Removed) touched.Add(kv.Key.F);
        foreach (var f in want.Where(f => f.Live && f.ParentHash != 0 && byHash.TryGetValue(f.ParentHash, out var p) && newIdx.ContainsKey(p)))
            if (f.E.Any(e => !e.Removed && e.InPar && e.Parent >= 0)) touched.Add(f);
        foreach (var f in want.Where(f => !f.Live && f.ParentHash != 0 && byHash.TryGetValue(f.ParentHash, out var p) && newIdx.ContainsKey(p)))
            if (f.E.Any(e => !e.Removed && e.InPar && e.Parent >= 0)) { touched.Add(f); f.Notes.Add("shadowed copy whose parent file changed: remapped against the live parent"); }
        foreach (var (d, c) in lightPairs.Where(lp => lp.dist.DropLights.Count > 0)) { touched.Add(d); if (c != null) { touched.Add(c); c.DropLights = d.DropLights; } }

        var outRoot = outDir;
        var errors = new List<string>();
        var fileRows = new List<string>();
        int written = 0;
        var noop = new List<string>();
        foreach (var f in touched.OrderBy(f => f.Name))
        {
            f.Doc ??= Dump(f.Y);
            var orig = Canon(f.Doc);
            // zero-edit round trip must reproduce the dump exactly, or this file cannot be edited safely
            var rt = Dump(Load(XmlMeta.GetData(f.Doc, MetaFormat.RSC, "")));
            if (Canon(rt) != orig) { errors.Add($"{f.Name} ({f.Res}): zero-edit XML round trip differs"); continue; }

            var doc = (XmlDocument)f.Doc.Clone();
            int eBefore = 0, eAfter = 0, remapped = 0, kidFix = 0;
            var items = doc.SelectNodes("/CMapData/entities/Item").Cast<XmlNode>().ToList();
            eBefore = items.Count;
            if (f.E != null)
            {
                var pm = f.ParentHash != 0 && byHash.TryGetValue(f.ParentHash, out var pf) ? newIdx.GetValueOrDefault(pf) : null;
                var sm = newIdx.GetValueOrDefault(f);
                for (int i = 0; i < f.E.Count; i++)
                {
                    var e = f.E[i]; var it = items[i];
                    if (e.Removed) continue;
                    if (e.NewKids != e.Kids) { it.SelectSingleNode("numChildren").Attributes["value"].Value = e.NewKids.ToString(C); kidFix++; }
                    if (e.Parent < 0) continue;
                    var map = e.InPar ? pm : sm;
                    if (map == null) continue;
                    if (e.Parent >= map.Length || map[e.Parent] < 0) { errors.Add($"{f.Name}:{i} {e.Arch}: parent #{e.Parent} is removed or out of range while the child stays"); continue; }
                    if (map[e.Parent] != e.Parent) { it.SelectSingleNode("parentIndex").Attributes["value"].Value = map[e.Parent].ToString(C); remapped++; }
                }
                for (int i = f.E.Count - 1; i >= 0; i--) if (f.E[i].Removed) items[i].ParentNode.RemoveChild(items[i]);
            }
            eAfter = doc.SelectNodes("/CMapData/entities/Item").Count;
            int lBefore = 0, lAfter = 0, nslBefore = 0, nslAfter = 0;
            if (f.DropLights.Count > 0)
            {
                foreach (var soa in new[] { "LODLightsSOA", "DistantLODLightsSOA" })
                {
                    var s = doc.SelectSingleNode("/CMapData/" + soa);
                    if (s == null) continue;
                    foreach (XmlNode arr in s.ChildNodes)
                    {
                        if (arr.NodeType != XmlNodeType.Element || arr.Attributes["value"] != null) continue;
                        var its = arr.SelectNodes("Item").Cast<XmlNode>().ToList();
                        if (its.Count > 0)
                        {
                            if (arr.Name == "position" || arr.Name == "direction") { lBefore = Math.Max(lBefore, its.Count); }
                            for (int i = its.Count - 1; i >= 0; i--) if (f.DropLights.Contains(i)) arr.RemoveChild(its[i]);
                            if (arr.Name == "position" || arr.Name == "direction") lAfter = Math.Max(lAfter, arr.SelectNodes("Item").Count);
                        }
                        else if (!string.IsNullOrWhiteSpace(arr.InnerText))
                        {
                            var tok = arr.InnerText.Split((char[])null, StringSplitOptions.RemoveEmptyEntries);
                            arr.InnerText = string.Join(" ", tok.Where((t, i) => !f.DropLights.Contains(i)));
                        }
                    }
                }
                var nsl = doc.SelectSingleNode("/CMapData/DistantLODLightsSOA/numStreetLights");
                var posN = doc.SelectNodes("/CMapData/DistantLODLightsSOA/position/Item").Count;
                if (nsl != null && posN + f.DropLights.Count > 0 && f.Y.DistantLODLights?.positions?.Length > 0)
                {
                    nslBefore = int.Parse(nsl.Attributes["value"].Value, C);
                    nslAfter = nslBefore - f.DropLights.Count(i => i < nslBefore);
                    nsl.Attributes["value"].Value = nslAfter.ToString(C);
                }
            }
            var outb = XmlMeta.GetData(doc, MetaFormat.RSC, "");
            var re = Load(outb);
            var redump = Dump(re);
            bool same = Canon(redump) == Canon(doc);
            var a0 = f.Y._CMapData; var b0 = re._CMapData;
            bool hdr = a0.name == b0.name && a0.parent == b0.parent && a0.flags == b0.flags && a0.contentFlags == b0.contentFlags &&
                       a0.streamingExtentsMin == b0.streamingExtentsMin && a0.streamingExtentsMax == b0.streamingExtentsMax &&
                       a0.entitiesExtentsMin == b0.entitiesExtentsMin && a0.entitiesExtentsMax == b0.entitiesExtentsMax;
            f.Out = redump;
            if (!same)
            {
                errors.Add($"{f.Name} ({f.Res}): written file re-dumps differently from the intended XML");
                if (errors.Count <= 2) { File.WriteAllText(Path.Combine(rep, $"diff_{f.Name}_want.xml"), doc.OuterXml); File.WriteAllText(Path.Combine(rep, $"diff_{f.Name}_got.xml"), redump.OuterXml); }
            }
            if (!hdr) errors.Add($"{f.Name} ({f.Res}): name/parent/flags/contentFlags/extents changed");
            string rel = f.Kind == "vanilla" ? $"map_declutter/stream/{f.Name}.ymap" : $"{f.Res}/{f.Rel}";
            var reason = string.Join("+", new[] { newIdx.ContainsKey(f) ? "entities" : null, kidFix > 0 ? "numChildren" : null, remapped > 0 ? "parentIndex" : null, f.DropLights.Count > 0 ? "lights" : null }.Where(x => x != null));
            if (reason == "") { f.Out = null; noop.Add($"{rel}\t{f.Src}"); continue; }   // child file whose parent links all sit before the first removed index
            fileRows.Add($"{rel}\t{f.Kind}\t{f.Res}\t{(f.Live ? "live" : "shadowed")}\t{f.Src}\t{reason}\t{eBefore}\t{eAfter}\t{f.E?.Count(e => e.Removed) ?? 0}\t{kidFix}\t{remapped}\t{lBefore}\t{lAfter}\t{nslBefore}\t{nslAfter}\t{(f.Entry != null ? (long)f.Entry.FileSize : f.Bytes.Length)}\t{outb.Length}\t{(f.Trap ? 1 : 0)}\t{re.AllEntities?.Length ?? 0}\t{(same && hdr ? "ok" : "FAIL")}\t{string.Join("; ", f.Notes)}");
            if (!dry && same && hdr)
            {
                var op = Path.Combine(outRoot, rel.Replace('/', Path.DirectorySeparatorChar));
                Directory.CreateDirectory(Path.GetDirectoryName(op));
                File.WriteAllBytes(op, outb);
                written++;
            }
        }
        File.WriteAllLines(Path.Combine(rep, "files.tsv"), new[] { "path\tkind\tres\tcopy\tsource\treason\tents_before\tents_after\tremoved\tnumChildren_fixed\tparentIndex_remapped\tlights_before\tlights_after\tnumStreetLights_before\tnumStreetLights_after\tbytes_before\tbytes_after\ttrapped_source\tbinary_loader_after\tcheck\tnotes" }.Concat(fileRows));
        using (var w = new StreamWriter(Path.Combine(rep, "removed.tsv")))
        {
            w.WriteLine("ymap\tkind\tres\tcopy\tidx\tarch\tgroup\tx\ty\tz\tlodLevel\tnumChildren\twhy\tzone\tcity");
            foreach (var f in want.OrderBy(f => f.Name))
                foreach (var e in f.E.Where(e => e.Removed))
                {
                    var z = ZoneOf(e.P);
                    w.WriteLine($"{f.Name}\t{f.Kind}\t{f.Res}\t{(f.Live ? "live" : "shadowed")}\t{e.I}\t{e.Arch}\t{groupOf.GetValueOrDefault(e.H, kids.ContainsKey(e) ? "lod_parent" : "")}\t{F(e.P.X)}\t{F(e.P.Y)}\t{F(e.P.Z)}\t{e.Lvl}\t{e.Kids}\t{e.Why}\t{z?.label}\t{z?.city}");
                }
        }
        // ---------------------------------------------------------------- LOD meshes of partly emptied combo LODs
        // A combo LOD (lodLevel LOD) draws a merged copy of its HD props between their lodDist and its own; when only
        // some of its children go, cut those props out of its mesh (degenerate triangles wholly inside a removed
        // child's padded box) so no ghost draws at 100-400 m. SLOD levels are reported, not cut.
        var archCount = want.Where(f => f.Live).SelectMany(f => f.E).GroupBy(e => e.H).ToDictionary(g => g.Key, g => g.Count());
        var cutRows = new List<string> { "ydd\tparent_ymap\tparent_idx\tparent_arch\tremoved_children\ttris_cut\tstraddling\tchildren_with_no_tris\tcheck" };
        var byYdd = new Dictionary<uint, List<(Ent p, List<Ent> gone)>>();
        foreach (var kv in partial.Where(k => k.Key.Lvl == 1).OrderBy(k => k.Key.Key))
        {
            var ar = cache.GetArchetype(kv.Key.H);
            uint dd = ar?.DrawableDict.Hash ?? 0;
            if (dd == 0 || cache.GetYddEntry(dd) == null) { cutRows.Add($"-\t{kv.Key.F.Name}\t{kv.Key.I}\t{kv.Key.Arch}\t{kv.Value.Count(c => c.Removed)}\t0\t0\t0\tSKIP no drawable dictionary"); continue; }
            if (archCount.GetValueOrDefault(kv.Key.H) != 1) { cutRows.Add($"-\t{kv.Key.F.Name}\t{kv.Key.I}\t{kv.Key.Arch}\t{kv.Value.Count(c => c.Removed)}\t0\t0\t0\tSKIP archetype placed {archCount.GetValueOrDefault(kv.Key.H)} times"); continue; }
            if (!byYdd.TryGetValue(dd, out var l)) byYdd[dd] = l = new();
            l.Add((kv.Key, kv.Value.Where(c => c.Removed).ToList()));
        }
        int yddOk = 0, yddFail = 0;
        foreach (var (dd, list) in byYdd)
        {
            var ye = cache.GetYddEntry(dd);
            var yd = cache.RpfMan.GetFile<YddFile>(ye); var orig = cache.RpfMan.GetFile<YddFile>(ye);
            var hs = yd.DrawableDict.Hashes; var dr = yd.DrawableDict.Drawables.data_items;
            var cutAt = new Dictionary<int, HashSet<(int, int, int, int)>>();   // drawable -> (level, model, geometry, triangle)
            var rows = new List<(Ent p, int gone, int tris, int strad, int zero)>();
            foreach (var (p, gone) in list)
            {
                int di = Array.IndexOf(hs, p.H);
                if (di < 0) { rows.Add((p, gone.Count, -1, 0, gone.Count)); continue; }
                var boxes = gone.Select(c => (c, a: cache.GetArchetype(c.H))).Where(x => x.a != null)
                    .Select(x => (c: x.c, inv: Quaternion.Invert(x.c.Q), mn: x.a.BBMin, mx: x.a.BBMax, pad: 0.2f + 0.05f * (x.a.BBMax - x.a.BBMin).Length())).ToList();
                int InBox(Vector3 v)
                {
                    var w = p.P + Vector3.Transform(v * p.S, p.Q);
                    for (int b = 0; b < boxes.Count; b++)
                    {
                        var x = boxes[b]; var l = Vector3.Transform(w - x.c.P, x.inv) / x.c.S;
                        if (l.X >= x.mn.X - x.pad && l.Y >= x.mn.Y - x.pad && l.Z >= x.mn.Z - x.pad && l.X <= x.mx.X + x.pad && l.Y <= x.mx.Y + x.pad && l.Z <= x.mx.Z + x.pad) return b;
                    }
                    return -1;
                }
                var set = cutAt[di] = new();
                var perBox = new int[boxes.Count]; int tris = 0, strad = 0;
                var mb = dr[di].DrawableModels;
                var levels = new[] { mb?.High, mb?.Med, mb?.Low, mb?.VLow };
                for (int lv = 0; lv < 4; lv++)
                {
                    if (levels[lv] == null) continue;
                    for (int m = 0; m < levels[lv].Length; m++)
                        for (int g = 0; g < (levels[lv][m].Geometries?.Length ?? 0); g++)
                        {
                            var geo = levels[lv][m].Geometries[g]; var vd = geo.VertexData; var idx = geo.IndexBuffer?.Indices;
                            if (vd == null || idx == null) continue;
                            for (int t = 0; t + 2 < idx.Length; t += 3)
                            {
                                if (idx[t] == idx[t + 1] && idx[t] == idx[t + 2]) continue;
                                int a = InBox(vd.GetVector3(idx[t], 0)), b = InBox(vd.GetVector3(idx[t + 1], 0)), c = InBox(vd.GetVector3(idx[t + 2], 0));
                                int ins = (a >= 0 ? 1 : 0) + (b >= 0 ? 1 : 0) + (c >= 0 ? 1 : 0);
                                if (ins == 3) { idx[t + 1] = idx[t]; idx[t + 2] = idx[t]; set.Add((lv, m, g, t)); tris++; perBox[a]++; }
                                else if (ins > 0) strad++;
                            }
                        }
                }
                rows.Add((p, gone.Count, tris, strad, perBox.Count(n => n == 0) + gone.Count - boxes.Count));
            }
            // reload and compare: same dictionary, same buffers, only the listed triangles changed
            var outb = yd.Save();
            var re = new YddFile(); bool ok = true; string why = "";
            try { RpfFile.LoadResourceFile(re, outb, 165); } catch (Exception ex) { ok = false; why = "reload " + ex.Message; }
            if (ok && !re.DrawableDict.Hashes.SequenceEqual(orig.DrawableDict.Hashes)) { ok = false; why = "drawable list changed"; }
            for (int i = 0; ok && i < hs.Length; i++)
            {
                var m0 = orig.DrawableDict.Drawables.data_items[i].DrawableModels; var m1 = re.DrawableDict.Drawables.data_items[i].DrawableModels;
                var l0 = new[] { m0?.High, m0?.Med, m0?.Low, m0?.VLow }; var l1 = new[] { m1?.High, m1?.Med, m1?.Low, m1?.VLow };
                for (int lv = 0; ok && lv < 4; lv++)
                {
                    if ((l0[lv]?.Length ?? 0) != (l1[lv]?.Length ?? 0)) { ok = false; why = $"drawable {i} level {lv} model count"; break; }
                    for (int m = 0; ok && m < (l0[lv]?.Length ?? 0); m++)
                    {
                        var g0 = l0[lv][m].Geometries; var g1 = l1[lv][m].Geometries;
                        if ((g0?.Length ?? 0) != (g1?.Length ?? 0)) { ok = false; why = $"drawable {i} geometry count"; break; }
                        for (int g = 0; ok && g < (g0?.Length ?? 0); g++)
                        {
                            var i0 = g0[g].IndexBuffer?.Indices ?? Array.Empty<ushort>(); var i1 = g1[g].IndexBuffer?.Indices ?? Array.Empty<ushort>();
                            if (i0.Length != i1.Length || !(g0[g].VertexData?.VertexBytes ?? Array.Empty<byte>()).SequenceEqual(g1[g].VertexData?.VertexBytes ?? Array.Empty<byte>())) { ok = false; why = $"drawable {i} buffers"; break; }
                            var cs = cutAt.GetValueOrDefault(i);
                            for (int t = 0; t + 2 < i0.Length; t += 3)
                            {
                                bool want3 = cs != null && cs.Contains((lv, m, g, t));
                                bool same3 = i0[t] == i1[t] && i0[t + 1] == i1[t + 1] && i0[t + 2] == i1[t + 2];
                                bool deg = i1[t] == i1[t + 1] && i1[t] == i1[t + 2];
                                if (want3 ? !(deg && i1[t] == i0[t]) : !same3) { ok = false; why = $"drawable {i} triangle {t} unexpected"; break; }
                            }
                        }
                    }
                }
            }
            var rel = $"map_declutter/stream/{ye.Name}";
            if (ok) yddOk++; else { yddFail++; errors.Add($"{ye.Name}: LOD cut verification failed: {why}"); }
            foreach (var r in rows) cutRows.Add($"{ye.Name}\t{r.p.F.Name}\t{r.p.I}\t{r.p.Arch}\t{r.gone}\t{r.tris}\t{r.strad}\t{r.zero}\t{(ok ? "ok" : "FAIL " + why)}");
            fileRows.Add($"{rel}\tvanilla\t\tlive\t{ye.Path}\tlod_mesh_cut\t\t\t\t\t\t\t\t\t\t{ye.FileSize}\t{outb.Length}\t0\t\t{(ok ? "ok" : "FAIL")}\t{rows.Sum(r => r.tris)} triangles degenerated in {rows.Count} drawables");
            if (!dry && ok)
            {
                var op = Path.Combine(outRoot, rel.Replace('/', Path.DirectorySeparatorChar));
                Directory.CreateDirectory(Path.GetDirectoryName(op));
                File.WriteAllBytes(op, outb);
            }
        }
        File.WriteAllLines(Path.Combine(rep, "lod_cut.tsv"), cutRows);
        File.WriteAllLines(Path.Combine(rep, "files_unchanged_not_written.tsv"), noop);
        File.WriteAllLines(Path.Combine(rep, "files.tsv"), new[] { "path\tkind\tres\tcopy\tsource\treason\tents_before\tents_after\tremoved\tnumChildren_fixed\tparentIndex_remapped\tlights_before\tlights_after\tnumStreetLights_before\tnumStreetLights_after\tbytes_before\tbytes_after\ttrapped_source\tbinary_loader_after\tcheck\tnotes" }.Concat(fileRows));
        Log($"LOD mesh cut: {byYdd.Count} ydds ({yddOk} ok, {yddFail} failed), {byYdd.Values.Sum(l => l.Count)} combo drawables; SLOD-level partial parents left as they are: {partial.Count(k => k.Key.Lvl > 1)}");

        // ---------------------------------------------------------------- verify the written files, re-read from their bytes
        var ver = new List<string>();
        bool HideCovers(Ent e)
        {
            for (int dx = -1; dx <= 1; dx++)
                for (int dy = -1; dy <= 1; dy++)
                    if (hideGrid.TryGetValue((e.H, (int)Math.Floor(e.P.X) + dx, (int)Math.Floor(e.P.Y) + dy), out var hl) && hl.Any(p => Vector3.Distance(p, e.P) <= 0.3f)) return true;
            return false;
        }
        int vKeptBad = 0, vRemoved = 0, vNotApproved = 0, vOutCity = 0, vCascadeBad = 0;
        foreach (var f in touched.Where(f => f.Out != null && f.E != null))
        {
            f.E2 = ParseEnts(f, f.Out);
            var kept = f.E.Where(e => !e.Removed).ToList();
            if (kept.Count != f.E2.Count) { vKeptBad++; ver.Add($"COUNT {f.Name} ({f.Res}): expected {kept.Count} kept, file has {f.E2.Count}"); continue; }
            var pm = f.ParentHash != 0 && byHash.TryGetValue(f.ParentHash, out var pf) ? newIdx.GetValueOrDefault(pf) : null;
            var sm = newIdx.GetValueOrDefault(f);
            for (int i = 0; i < kept.Count; i++)
            {
                var a1 = kept[i]; var b1 = f.E2[i];
                if (a1.Mlo != b1.Mlo) { vKeptBad++; ver.Add($"KEPT {f.Name}:{i} MLO order changed"); continue; }
                var map = a1.InPar ? pm : sm;
                int wantParent = a1.Parent < 0 || map == null ? a1.Parent : map[a1.Parent];
                if (a1.H != b1.H || a1.P != b1.P || a1.Flags != b1.Flags || a1.Lvl != b1.Lvl || b1.Parent != wantParent || b1.Kids != a1.NewKids)
                { vKeptBad++; ver.Add($"KEPT {f.Name}:{i} {a1.Arch} differs (parent {b1.Parent} want {wantParent}, kids {b1.Kids} want {a1.NewKids})"); }
            }
            foreach (var e in f.E.Where(e => e.Removed))
            {
                vRemoved++;
                var z = ZoneOf(e.P);
                if (z == null || z.city != 1) { vOutCity++; ver.Add($"OUTSIDE CITY {f.Name}:{e.I} {e.Arch} {F(e.P.X)},{F(e.P.Y)} {z?.label} ({e.Why})"); }
                if (e.Why == "cascade" || (e.Kids > 0 && e.Why == "hide"))
                {
                    if (!kids.TryGetValue(e, out var cl) || cl.Count != e.Kids || !cl.All(c => c.Removed)) { vCascadeBad++; ver.Add($"PARENT {f.Name}:{e.I} {e.Arch} removed with children left"); }
                }
                else if (e.Why is "extra_trapped_tail" or "added_family") { if (!approvedArch.Contains(e.H)) vNotApproved++; }
                else if (!HideCovers(e)) { vNotApproved++; ver.Add($"NOT APPROVED {f.Name}:{e.I} {e.Arch} ({e.Why})"); }
            }
        }
        // post-edit LOD graph over the core files (written copies replace their sources), same rules as before the edit
        var (pMismatch, pDangling, pBadLevel) = Graph(f => f.E2 ?? f.E.Where(e => !e.Removed).ToList(), ver);
        // lights: pairs stay aligned, numStreetLights within range, and a second pass finds nothing left to remove
        int lBad = 0, lLeft = 0;
        foreach (var (d, c) in lightPairs.Where(lp => lp.dist.DropLights.Count > 0))
        {
            var dp = d.Out?.SelectNodes("/CMapData/DistantLODLightsSOA/position/Item").Count ?? -1;
            var cp = c?.Out?.SelectNodes("/CMapData/LODLightsSOA/direction/Item").Count ?? -1;
            var dOrig = d.Y.DistantLODLights.positions.Length;
            var nsl = int.Parse(d.Out?.SelectSingleNode("/CMapData/DistantLODLightsSOA/numStreetLights")?.Attributes["value"].Value ?? "-1", C);
            if (dp != dOrig - d.DropLights.Count || (c != null && cp != dp) || nsl < 0 || nsl > dp) { lBad++; ver.Add($"LIGHTS {d.Name}/{c?.Name}: dist {dp} (orig {dOrig}, drop {d.DropLights.Count}) child {cp} numStreetLights {nsl}"); }
            if (c?.Out != null)
                foreach (var arr in new[] { "falloff", "falloffExponent", "timeAndStateFlags", "hash", "coneInnerAngle", "coneOuterAngleOrCapExt", "coronaIntensity" })
                {
                    var n = c.Out.SelectSingleNode("/CMapData/LODLightsSOA/" + arr)?.InnerText.Split((char[])null, StringSplitOptions.RemoveEmptyEntries).Length ?? -1;
                    if (n != cp) { lBad++; ver.Add($"LIGHTS {c.Name}: {arr} has {n}, direction {cp}"); }
                }
            if (d.Out != null)
                foreach (XmlNode it in d.Out.SelectNodes("/CMapData/DistantLODLightsSOA/position/Item"))
                    if (Owner(V3Items(it)) is Ent o && o.Removed) lLeft++;
        }
        ver.Insert(0, $"removed entities checked {vRemoved}: not approved {vNotApproved}, outside city {vOutCity}, parents removed with children left {vCascadeBad}; kept entities differing {vKeptBad}");
        ver.Insert(1, $"post-edit LOD graph (core): numChildren mismatches {pMismatch} (before {kidMismatch0}), dangling links {pDangling} (before {dangling0}), parent-level violations {pBadLevel} (before {lvl0})");
        ver.Insert(2, $"lights: pair/array/numStreetLights problems {lBad}, lights still owned by a removed entity after the pass {lLeft}");
        File.WriteAllLines(Path.Combine(rep, "verify.txt"), ver);
        foreach (var v in ver.Take(3)) Log("VERIFY " + v);
        if (vNotApproved + vOutCity + vCascadeBad + vKeptBad + lBad + lLeft > 0 || pMismatch > kidMismatch0 || pDangling > dangling0 || pBadLevel > lvl0) errors.Add("verification failed, see verify.txt");

        // verify: nothing kept rests on a removed prop any more
        var restRows = Resting(removed.Where(e => e.Kids == 0), e => !e.Removed).Select(x => $"{x.sup.Arch}	{F(x.sup.P.X)},{F(x.sup.P.Y)},{F(x.sup.P.Z)}	{x.top.Arch}	{x.top.F.Name}	{F(x.top.P.X)},{F(x.top.P.Y)},{F(x.top.P.Z)}").ToList();
        File.WriteAllLines(Path.Combine(rep, "resting_on_removed.tsv"), new[] { "removed	removed_pos	kept	kept_ymap	kept_pos" }.Concat(restRows));
        Log($"VERIFY kept entities resting on top of a removed prop: {restRows.Count}");
        if (restRows.Count > 0) errors.Add("kept entities rest on removed props, see resting_on_removed.tsv");
        if (scene != null)
        {
            var b = scene.Split(',').Select(v => float.Parse(v, C)).ToArray();
            var sc = new List<string>(); var names = new HashSet<string>();
            foreach (var f in want.Where(f => f.Live)) foreach (var e in f.E.Where(e => !e.Mlo && e.Lvl is 0 or 5))
            {
                float r = cache.GetArchetype(e.H)?.BSRadius ?? 0;
                if (e.P.X + r < b[0] || e.P.X - r > b[2] || e.P.Y + r < b[1] || e.P.Y - r > b[3]) continue;
                sc.Add($"{f.Name}{(e.Removed ? "|R" : "")}	{e.Arch}	{F(e.P.X)}	{F(e.P.Y)}	{F(e.P.Z)}	{e.Q.X.ToString("0.#####", C)}	{e.Q.Y.ToString("0.#####", C)}	{e.Q.Z.ToString("0.#####", C)}	{e.Q.W.ToString("0.#####", C)}	{F(e.Sxy)}	{F(e.Sxy)}	{F(e.Sz)}	{(e.Lvl == 0 ? "HD" : "ORPHANHD")}");
                names.Add(e.Arch);
            }
            File.WriteAllLines(Path.Combine(rep, "scene_ents.tsv"), sc);
            File.WriteAllLines(Path.Combine(rep, "scene_archs.txt"), names.OrderBy(n => n));
            Log($"scene {scene}: {sc.Count} entities ({sc.Count(l => l.Contains("|R"))} removed), {names.Count} archetypes");
        }
        File.WriteAllLines(Path.Combine(rep, "errors.txt"), errors);
        Log($"files touched {touched.Count}, written {written}{(dry ? " (dry run)" : "")}, errors {errors.Count}");
        foreach (var e in errors.Take(20)) Console.WriteLine("  ERR " + e);
        return errors.Count == 0 ? 0 : 2;
    }
}
