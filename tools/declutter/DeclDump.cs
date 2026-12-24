using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using CodeWalker.GameFiles;
using SharpDX;

// DeclDump <gtaPath> <outDir> <names.txt> <boxRoot> <started.tsv> <zones.tsv> [hashes.txt]
// Live map = vanilla YmapDict winners, each name replaced by the box's streamed copy (highest ensure rank), plus new streamed names.
// Always writes allnames.tsv (per archetype: live / city / in-new-streamed counts, bbox). With hashes.txt also writes rows.tsv
// (one row per placed entity of those archetypes, with LOD parent resolved on the live graph) and lights.tsv
// (every live DistantLODLights position with its tightest containing entity sphere, r <= 25 m).
static class D
{
    static readonly System.Globalization.CultureInfo C = System.Globalization.CultureInfo.InvariantCulture;
    static string F(float v) => v.ToString("0.###", C);
    static bool IsLight(string n) => n.Contains("lodlights") || n.Contains("distantlights") || n.Contains("distlodlights");

    record Zone(float x1, float y1, float z1, float x2, float y2, float z2, string label, int city);
    record Src(string kind, string res, string path);

    static int Main(string[] a)
    {
        string gta = a[0], outDir = a[1], namesTxt = a[2], boxRoot = a[3], startedTsv = a[4], zonesTsv = a[5];
        var hashFile = a.Length > 6 ? a[6] : null;
        Directory.CreateDirectory(outDir);
        var pr = Process.GetCurrentProcess();
        pr.PriorityClass = ProcessPriorityClass.Idle;
        pr.ProcessorAffinity = (IntPtr)(1 << 5);
        var sw = Stopwatch.StartNew();
        GTA5Keys.LoadFromPath(gta, null);
        var cache = new GameFileCache(1024L * 1024 * 1024, 10.0, gta, "", false, "");
        cache.EnableDlc = true; cache.LoadPeds = false; cache.LoadVehicles = false; cache.LoadAudio = false;
        cache.Init(_ => { }, e => Console.WriteLine("[cache] " + e));
        foreach (var l in File.ReadLines(namesTxt)) { var n = l.Contains('|') ? l.Split('|')[1] : l; n = n.Trim(); if (n.Length > 0) JenkIndex.Ensure(n.ToLowerInvariant()); }
        Console.WriteLine($"[init] {sw.Elapsed} YmapDict={cache.YmapDict.Count}");

        var zones = File.ReadLines(zonesTsv).Skip(1).Select(l => l.Split('\t')).Select(p => new Zone(float.Parse(p[0], C), float.Parse(p[1], C), float.Parse(p[2], C), float.Parse(p[3], C), float.Parse(p[4], C), float.Parse(p[5], C), p[6], int.Parse(p[7]))).ToList();
        var zgrid = new Dictionary<long, List<Zone>>();
        long ZK(int gx, int gy) => (long)(gx + 1000) * 4000 + gy + 1000;
        foreach (var z in zones)
            for (int gx = (int)Math.Floor(z.x1 / 200f); gx <= (int)Math.Floor(z.x2 / 200f); gx++)
                for (int gy = (int)Math.Floor(z.y1 / 200f); gy <= (int)Math.Floor(z.y2 / 200f); gy++)
                {
                    if (!zgrid.TryGetValue(ZK(gx, gy), out var zl)) zgrid[ZK(gx, gy)] = zl = new List<Zone>();
                    zl.Add(z);
                }
        Zone ZoneOf(Vector3 p)
        {
            if (!zgrid.TryGetValue(ZK((int)Math.Floor(p.X / 200f), (int)Math.Floor(p.Y / 200f)), out var zl)) return null;
            return zl.FirstOrDefault(z => p.X >= z.x1 && p.X <= z.x2 && p.Y >= z.y1 && p.Y <= z.y2 && p.Z >= z.z1 && p.Z <= z.z2)
                ?? zl.FirstOrDefault(z => p.X >= z.x1 && p.X <= z.x2 && p.Y >= z.y1 && p.Y <= z.y2);
        }

        var started = File.ReadLines(startedTsv).Skip(1).Select(l => l.Split('\t')).ToDictionary(p => p[0], p => int.Parse(p[1]));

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

        var allGroups = new Dictionary<string, List<RpfFileEntry>>();
        foreach (var r in cache.AllRpfs)
            foreach (var e in r.AllEntries)
                if (e is RpfFileEntry fe && fe.NameLower.EndsWith(".ymap"))
                {
                    var n = Path.GetFileNameWithoutExtension(fe.NameLower);
                    if (!allGroups.TryGetValue(n, out var l)) allGroups[n] = l = new List<RpfFileEntry>();
                    l.Add(fe);
                }
        foreach (var n in allGroups.Keys) JenkIndex.Ensure(n);

        var vanilla = new Dictionary<string, RpfFileEntry>();
        foreach (var kv in cache.YmapDict) vanilla[Path.GetFileNameWithoutExtension(kv.Value.NameLower)] = kv.Value;
        foreach (var kv in allGroups)
            if (IsLight(kv.Key) && !vanilla.ContainsKey(kv.Key)) vanilla[kv.Key] = kv.Value.OrderByDescending(Rank).First();

        var box = new Dictionary<string, (string res, string path, int rank)>();
        var dupes = new List<string>();
        foreach (var f in Directory.GetFiles(boxRoot, "*.ymap", SearchOption.AllDirectories))
        {
            var parts = f.Replace('\\', '/').Split('/');
            int si = Array.IndexOf(parts, "stream");
            var res = si > 0 ? parts[si - 1] : parts[^2];
            if (!started.TryGetValue(res, out var rank)) continue;
            var n = Path.GetFileNameWithoutExtension(f).ToLowerInvariant();
            JenkIndex.Ensure(n);
            if (box.TryGetValue(n, out var old)) { dupes.Add($"{n}\t{old.res}\t{res}"); if (old.rank >= rank) continue; }
            box[n] = (res, f, rank);
        }

        var live = new Dictionary<string, Src>();
        foreach (var n in vanilla.Keys) live[n] = new Src("vanilla", "", vanilla[n].Path);
        foreach (var kv in box)
            live[kv.Key] = new Src(vanilla.ContainsKey(kv.Key) ? "override" : allGroups.ContainsKey(kv.Key) ? "twin" : "new", kv.Value.res, kv.Value.path);
        var byHash = live.Keys.ToDictionary(n => JenkHash.GenHash(n), n => n);

        var loaded = new Dictionary<string, YmapFile>();
        YmapFile Get(string n)
        {
            if (n == null) return null;
            if (loaded.TryGetValue(n, out var y)) return y;
            y = null;
            try
            {
                var s = live[n];
                if (s.kind == "vanilla") y = cache.RpfMan.GetFile<YmapFile>(vanilla[n]);
                else { y = new YmapFile(); RpfFile.LoadResourceFile(y, File.ReadAllBytes(s.path), 2); }
            }
            catch (Exception e) { Console.WriteLine($"[fail] {n} {e.Message}"); }
            loaded[n] = y;
            return y;
        }
        string NameOf(uint h) => byHash.TryGetValue(h, out var n) ? n : null;
        string Arch(uint h) { var s = JenkIndex.TryGetString(h); return string.IsNullOrEmpty(s) ? "hash_" + h.ToString("X8") : s; }

        HashSet<uint> want = null;
        if (hashFile != null) want = File.ReadLines(hashFile).Select(l => l.Trim()).Where(l => l.Length > 0).Select(l => (uint)(long.Parse(l.Split('\t')[0]) & 0xFFFFFFFF)).ToHashSet();

        var counts = new Dictionary<uint, int[]>();
        var grid = new Dictionary<long, List<(Vector3 c, float r, string key, uint h)>>();
        long Cell(float x, float y) => ((long)Math.Floor(x / 32f) + 4096) * 8192 + (long)Math.Floor(y / 32f) + 4096;
        StreamWriter rows = null;
        if (want != null)
        {
            rows = new StreamWriter(Path.Combine(outDir, "rows.tsv"));
            rows.WriteLine("ymap\tsrc\tres\tidx\thash\tarch\tx\ty\tz\tqx\tqy\tqz\tqw\tlodDist\tarchLodDist\tlodLevel\tnumChildren\tparentIndex\tlodInParentYmap\tparentYmap\tparentArch\tparentLodLevel\tparentNumChildren\tparentLodDist\tpx\tpy\tpz\tzone\tcity\tbsx\tbsy\tbsz\tbsr");
        }
        int nY = 0, nE = 0, nMlo = 0, nFail = 0;
        foreach (var n in live.Keys.Where(k => !IsLight(k)).OrderBy(k => k))
        {
            var y = Get(n); if (y == null) { nFail++; continue; }
            nY++;
            var es = y.AllEntities; if (es == null) continue;
            var src = live[n];
            for (int i = 0; i < es.Length; i++)
            {
                var en = es[i]; if (en == null) continue;
                if (en.IsMlo) { nMlo++; continue; }
                nE++;
                var d = en.CEntityDef; uint h = d.archetypeName.Hash;
                var p = en.Position;
                var z = ZoneOf(p);
                bool city = z != null && z.city == 1;
                if (!counts.TryGetValue(h, out var c)) counts[h] = c = new int[4];
                c[0]++; if (city) c[1]++; if (src.kind == "new") c[2]++; if (city && src.kind == "new") c[3]++;
                if (want == null) continue;
                var arch = cache.GetArchetype(h);
                Vector3 bc = p; float br = 0;
                if (arch != null)
                {
                    float sm = Math.Max(Math.Abs(en.Scale.X), Math.Max(Math.Abs(en.Scale.Y), Math.Abs(en.Scale.Z)));
                    bc = p + Vector3.Transform(arch.BSCenter * en.Scale, en.Orientation);
                    br = arch.BSRadius * Math.Max(sm, 0.001f);
                    if (br > 0 && br <= 25f)
                    {
                        var k = Cell(bc.X, bc.Y);
                        if (!grid.TryGetValue(k, out var gl)) grid[k] = gl = new List<(Vector3, float, string, uint)>();
                        gl.Add((bc, br, n + ":" + i, h));
                    }
                }
                if (!want.Contains(h)) continue;
                string pY = "", pA = "", pL = "", pN = "", pD = "", pX = "", pYy = "", pZ = "";
                if (d.parentIndex >= 0)
                {
                    YmapFile py; string pn;
                    if (en.LodInParentYmap) { pn = NameOf(y.CMapData.parent.Hash); py = Get(pn); }
                    else { pn = n; py = y; }
                    pY = pn ?? ("hash_" + y.CMapData.parent.Hash.ToString("X8"));
                    var pes = py?.AllEntities;
                    if (pes != null && d.parentIndex < pes.Length && pes[d.parentIndex] != null)
                    {
                        var pd = pes[d.parentIndex].CEntityDef;
                        pA = Arch(pd.archetypeName.Hash); pL = ((int)pd.lodLevel).ToString(); pN = pd.numChildren.ToString(); pD = F(pd.lodDist); var pp = pes[d.parentIndex].Position; pX = F(pp.X); pYy = F(pp.Y); pZ = F(pp.Z);
                    }
                    else pA = "MISSING";
                }
                var q = en.Orientation;
                rows.WriteLine(string.Join("\t", n, src.kind, src.res, i, h, Arch(h), F(p.X), F(p.Y), F(p.Z), q.X.ToString("0.#####", C), q.Y.ToString("0.#####", C), q.Z.ToString("0.#####", C), q.W.ToString("0.#####", C),
                    F(d.lodDist), arch == null ? "" : F(arch.BaseArchetypeDef.lodDist), (int)d.lodLevel, d.numChildren, d.parentIndex, en.LodInParentYmap ? 1 : 0, pY, pA, pL, pN, pD, pX, pYy, pZ,
                    z?.label ?? "", city ? 1 : 0, F(bc.X), F(bc.Y), F(bc.Z), F(br)));
            }
            if (nY % 1000 == 0) Console.WriteLine($"[ymaps] {nY} entities={nE} {sw.Elapsed}");
        }
        if (rows != null)
            foreach (var n in live.Keys.Where(k => live[k].kind == "override" && !IsLight(k)).OrderBy(k => k))
            {
                YmapFile y = null;
                try { y = cache.RpfMan.GetFile<YmapFile>(vanilla[n]); } catch { }
                var es = y?.AllEntities; if (es == null) continue;
                for (int i = 0; i < es.Length; i++)
                {
                    var en = es[i]; if (en == null || en.IsMlo) continue;
                    uint h = en.CEntityDef.archetypeName.Hash;
                    if (!want.Contains(h)) continue;
                    var p = en.Position; var z = ZoneOf(p);
                    rows.WriteLine(string.Join("\t", n, "replaced", live[n].res, i, h, Arch(h), F(p.X), F(p.Y), F(p.Z), "", "", "", "", F(en.CEntityDef.lodDist), "", (int)en.CEntityDef.lodLevel, en.CEntityDef.numChildren, en.CEntityDef.parentIndex, en.LodInParentYmap ? 1 : 0, "", "", "", "", "", "", "", "", z?.label ?? "", z != null && z.city == 1 ? 1 : 0, "", "", "", ""));
                }
            }
        rows?.Dispose();

        using (var w = new StreamWriter(Path.Combine(outDir, "allnames.tsv")))
        {
            w.WriteLine("hash\tname\tlive\tcity\tnewStreamed\tnewStreamedCity\tloaded\tbbMin\tbbMax\tbsRadius\tlodDist");
            foreach (var kv in counts.OrderByDescending(k => k.Value[1]))
            {
                var ar = cache.GetArchetype(kv.Key);
                w.WriteLine(string.Join("\t", kv.Key, Arch(kv.Key), kv.Value[0], kv.Value[1], kv.Value[2], kv.Value[3], ar != null ? 1 : 0,
                    ar == null ? "" : F(ar.BBMin.X) + "," + F(ar.BBMin.Y) + "," + F(ar.BBMin.Z),
                    ar == null ? "" : F(ar.BBMax.X) + "," + F(ar.BBMax.Y) + "," + F(ar.BBMax.Z),
                    ar == null ? "" : F(ar.BSRadius), ar == null ? "" : F(ar.BaseArchetypeDef.lodDist)));
            }
        }

        int nL = 0, nLy = 0;
        if (want != null)
        {
            using var lw = new StreamWriter(Path.Combine(outDir, "lights.tsv"));
            lw.WriteLine("lymap\tsrc\tres\ti\tx\ty\tz\targb\tnumStreetLights\tcount\towner\townerArch\townerR");
            foreach (var n in live.Keys.Where(IsLight).OrderBy(k => k))
            {
                var y = Get(n); var dl = y?.DistantLODLights;
                if (dl?.positions == null || dl.positions.Length == 0) continue;
                nLy++;
                var src = live[n];
                for (int i = 0; i < dl.positions.Length; i++)
                {
                    var p = dl.positions[i].ToVector3();
                    float best = float.MaxValue; string ok = ""; uint oh = 0;
                    long cx = (long)Math.Floor(p.X / 32f), cy = (long)Math.Floor(p.Y / 32f);
                    for (long gx = cx - 1; gx <= cx + 1; gx++)
                        for (long gy = cy - 1; gy <= cy + 1; gy++)
                            if (grid.TryGetValue((gx + 4096) * 8192 + gy + 4096, out var gl))
                                foreach (var s in gl)
                                    if (s.r < best && Vector3.DistanceSquared(s.c, p) <= s.r * s.r) { best = s.r; ok = s.key; oh = s.h; }
                    string col = dl.colours != null && i < dl.colours.Length ? dl.colours[i].ToString("X8") : "";
                    lw.WriteLine(string.Join("\t", n, src.kind, src.res, i, F(p.X), F(p.Y), F(p.Z), col, dl.CDistantLODLight.numStreetLights, dl.positions.Length, ok, ok == "" ? "" : Arch(oh), ok == "" ? "" : F(best)));
                    nL++;
                }
            }
        }
        File.WriteAllLines(Path.Combine(outDir, "dupes.tsv"), new[] { "ymap\tlower\thigher" }.Concat(dupes));
        File.WriteAllLines(Path.Combine(outDir, "live.tsv"), new[] { "ymap\tkind\tres\tpath" }.Concat(live.OrderBy(k => k.Key).Select(k => $"{k.Key}\t{k.Value.kind}\t{k.Value.res}\t{k.Value.path}")));
        Console.WriteLine($"[done] {sw.Elapsed} live={live.Count} box={box.Count} ymaps={nY} fail={nFail} entities={nE} mloSkipped={nMlo} archetypes={counts.Count} lightYmaps={nLy} lights={nL}");
        return 0;
    }
}
