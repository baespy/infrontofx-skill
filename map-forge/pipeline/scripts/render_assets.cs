// render_assets: textured models, scene entities and the archetype catalogue for map_render.py / map_catalog.py (ref).
// Reads the retail GTA V files through CodeWalker.Core (read-only, BelowNormal priority) and loose server files.
//
//   render_assets.exe <cwDir> <gtaDir> <cacheDir> run [--region x0,y0,x1,y1] [--scene-out f.csv] [--exclude names.txt]
//                     [--files dir]... [--jobs jobs.txt] [--resolved-out f.csv] [--maxtex 512]
//       --region: base-game HD/orphan-HD entities whose world box touches the region -> scene csv rows
//           S,<ymap>,<hash>,<name>,<key>,px,py,pz,qx,qy,qz,qw(raw ymap rotation),sxy,sz,lodDist,lodLevel,timeFlags(-1 = always)
//       --jobs: one model per line, a name or #<hash>; resolved csv rows R,<request>,<hash>,<name>,<key>,ok|missing
//       Every model needed (scene + jobs) is written once to <cacheDir>/models/<key>.json + .bin (skipped when present).
//       key = name for base-game models, name@<size>_<mtime unix s> for a loose file found in --files (loose wins:
//       the server streams over the game's copy).
//       Textures: <cacheDir>/tex/<txd>/<texture>.png at most --maxtex px (embedded ones under txd "@<key>").
//   render_assets.exe <cwDir> <gtaDir> <cacheDir> catalog <out.csv>
//       C,<name>,<hash>,<ytyp>,<type>,bbmin(3),bbmax(3),lodDist,flags,assetType,txd,drawableDict,timeFlags
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Imaging;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using CodeWalker.GameFiles;
using CodeWalker.Utils;
using SharpDX;
using Color = SharpDX.Color;

static class RenderAssets
{
    static readonly CultureInfo IC = CultureInfo.InvariantCulture;
    static string F(float v) { return v.ToString("0.#####", IC); }
    static string Js(string s) { return "\"" + (s ?? "").Replace("\\", "/").Replace("\"", "'") + "\""; }

    static string Gta, Cache;
    static int MaxTex = 512;
    static GameFileCache GC;
    static readonly Dictionary<string, string> Loose = new Dictionary<string, string>();      // "name.ext" -> path (first dir wins)
    static readonly Dictionary<string, string> LooseTxdOf = new Dictionary<string, string>(); // archetype -> txd (loose ytyps)
    static readonly Dictionary<string, YtdFile> YtdCache = new Dictionary<string, YtdFile>();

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

    static void InitCache()
    {
        if (GC != null) return;
        var sw = Stopwatch.StartNew();
        GTA5Keys.LoadFromPath(Gta, null);
        GC = new GameFileCache(1024L << 20, 10.0, Gta, "", false, "mods");
        GC.EnableDlc = true; GC.LoadPeds = false; GC.LoadVehicles = false; GC.LoadAudio = false; GC.LoadArchetypes = true;
        GC.Init(_ => { }, e => Console.WriteLine("[cache] " + e));
        // Init empties CodeWalker's name table: without these a new piece's shared .ytd is only a hash and the first render of a
        // new region draws it white (ref)
        foreach (var n in Loose.Keys) JenkIndex.Ensure(Path.GetFileNameWithoutExtension(n));
        Console.WriteLine("init " + sw.Elapsed.TotalSeconds.ToString("0.0", IC) + " s");
    }

    static int Run(string[] args)
    {
        System.Threading.Thread.CurrentThread.CurrentCulture = IC;
        try { Process.GetCurrentProcess().PriorityClass = ProcessPriorityClass.BelowNormal; } catch { }
        Gta = args[1]; Cache = args[2];
        var cmd = args[3];
        string region = null, sceneOut = null, excl = null, jobs = null, resolvedOut = null;
        var dirs = new List<string>();
        for (int i = 4; i < args.Length; i++)
        {
            switch (args[i])
            {
                case "--region": region = args[++i]; break;
                case "--scene-out": sceneOut = args[++i]; break;
                case "--exclude": excl = args[++i]; break;
                case "--files": dirs.Add(args[++i]); break;
                case "--jobs": jobs = args[++i]; break;
                case "--resolved-out": resolvedOut = args[++i]; break;
                case "--maxtex": MaxTex = int.Parse(args[++i]); break;
            }
        }
        var sw = Stopwatch.StartNew();
        if (cmd == "catalog") { InitCache(); Catalog(args[4]); Console.WriteLine("ok catalog " + sw.Elapsed.TotalSeconds.ToString("0.0", IC) + " s"); return 0; }
        Directory.CreateDirectory(Path.Combine(Cache, "models"));
        Directory.CreateDirectory(Path.Combine(Cache, "tex"));
        foreach (var d in dirs) IndexLoose(d);
        var want = new List<Tuple<string, uint, string>>(); // request, hash, name (may be null)
        if (region != null)
        {
            InitCache();
            Scene(region, sceneOut, ReadNames(excl), want);
        }
        if (jobs != null)
            foreach (var l in File.ReadAllLines(jobs))
            {
                var r = l.Trim();
                if (r.Length == 0) continue;
                if (r.StartsWith("#")) want.Add(Tuple.Create(r, uint.Parse(r.Substring(1), IC), (string)null));
                else want.Add(Tuple.Create(r, JenkHash.GenHash(r.ToLowerInvariant()), r.ToLowerInvariant()));
            }
        int nNew = 0, nMiss = 0, nCached = 0;
        var done = new HashSet<string>();
        var res = resolvedOut != null ? new StreamWriter(resolvedOut) : null;
        foreach (var w in want)
        {
            string name = w.Item3 ?? NameOf(w.Item2);
            string key = name == null ? null : KeyOf(name);
            string status = "missing";
            if (key != null)
            {
                if (done.Contains(key) || File.Exists(Path.Combine(Cache, "models", key + ".json"))) { status = "ok"; if (done.Add(key)) nCached++; }
                else
                {
                    done.Add(key);
                    try { if (Export(name, w.Item2, key)) { status = "ok"; nNew++; } }
                    catch (Exception ex) { Console.WriteLine("FAILMODEL " + name + " " + ex.Message); }
                }
            }
            if (status != "ok") nMiss++;
            if (res != null) res.WriteLine("R," + w.Item1 + "," + w.Item2.ToString(IC) + "," + (name ?? "") + "," + (key ?? "") + "," + status);
        }
        if (res != null) res.Close();
        Console.WriteLine("ok models new=" + nNew + " cached=" + nCached + " missing=" + nMiss + " in " + sw.Elapsed.TotalSeconds.ToString("0.0", IC) + " s");
        return 0;
    }

    static HashSet<string> ReadNames(string path)
    {
        var s = new HashSet<string>();
        if (path != null && File.Exists(path)) foreach (var l in File.ReadAllLines(path)) { var n = l.Trim().ToLowerInvariant(); if (n.Length > 0) s.Add(n); }
        return s;
    }

    static void IndexLoose(string dir)
    {
        if (!Directory.Exists(dir)) return;
        foreach (var f in Directory.EnumerateFiles(dir, "*", SearchOption.AllDirectories))
        {
            var n = Path.GetFileName(f).ToLowerInvariant();
            var ext = Path.GetExtension(n);
            if (ext != ".ydr" && ext != ".yft" && ext != ".ytd" && ext != ".ytyp") continue;
            if (!Loose.ContainsKey(n)) Loose[n] = f;
            JenkIndex.Ensure(Path.GetFileNameWithoutExtension(n));
            if (ext == ".ytyp")
            {
                try
                {
                    var y = new YtypFile(); y.Load(File.ReadAllBytes(f));
                    if (y.AllArchetypes != null)
                        foreach (var a in y.AllArchetypes)
                        {
                            var an = (a.Name ?? "").ToLowerInvariant();
                            var td = a.TextureDict.Hash != 0 ? TxdName(a.TextureDict.Hash) : "";
                            if (an.Length > 0 && !LooseTxdOf.ContainsKey(an)) LooseTxdOf[an] = td;
                        }
                }
                catch (Exception ex) { Console.WriteLine("ytyp " + n + ": " + ex.Message); }
            }
        }
    }

    static string TxdName(uint h)
    {
        var s = JenkIndex.TryGetString(h);
        return string.IsNullOrEmpty(s) ? "#" + h.ToString(IC) : s.ToLowerInvariant();
    }

    static string NameOf(uint h)
    {
        var s = JenkIndex.TryGetString(h);
        if (!string.IsNullOrEmpty(s)) return s.ToLowerInvariant();
        InitCache();
        var a = GC.GetArchetype(h);
        if (a != null && !string.IsNullOrEmpty(a.Name)) return a.Name.ToLowerInvariant();
        s = JenkIndex.TryGetString(h);
        return string.IsNullOrEmpty(s) ? null : s.ToLowerInvariant();
    }

    static string LooseModel(string name)
    {
        string p;
        if (Loose.TryGetValue(name + ".ydr", out p)) return p;
        if (Loose.TryGetValue(name + ".yft", out p)) return p;
        return null;
    }

    static string KeyOf(string name)
    {
        var p = LooseModel(name);
        if (p == null) return name;
        var fi = new FileInfo(p);
        long mt = (long)(fi.LastWriteTimeUtc - new DateTime(1970, 1, 1, 0, 0, 0, DateTimeKind.Utc)).TotalSeconds;
        return name + "@" + fi.Length.ToString(IC) + "_" + mt.ToString(IC);
    }

    // ------------------------------------------------------------------ scene

    static void Scene(string region, string outCsv, HashSet<string> exclude, List<Tuple<string, uint, string>> want)
    {
        var g = region.Split(',').Select(x => float.Parse(x, IC)).ToArray();
        int n = 0;
        var seen = new HashSet<uint>();
        using (var w = new StreamWriter(outCsv))
        {
            foreach (var kv in GC.YmapHierarchyDict)
            {
                var node = kv.Value;
                var mn = node.entitiesExtentsMin; var mx = node.entitiesExtentsMax;
                if (mx.X < g[0] || mn.X > g[2] || mx.Y < g[1] || mn.Y > g[3]) continue;
                var e = GC.GetYmapEntry(kv.Key);
                if (e == null) continue;
                var ym = e.NameLower.Replace(".ymap", "");
                if (exclude.Contains(ym)) continue;
                YmapFile y;
                try { y = GC.RpfMan.GetFile<YmapFile>(e); } catch (Exception ex) { Console.WriteLine("FAIL ymap " + ym + " " + ex.Message); continue; }
                if (y == null || y.CEntityDefs == null) continue;
                foreach (var d in y.CEntityDefs)
                {
                    var lvl = d.lodLevel.ToString();
                    if (lvl != "LODTYPES_DEPTH_HD" && lvl != "LODTYPES_DEPTH_ORPHANHD") continue;
                    var h = d.archetypeName.Hash;
                    var a = GC.GetArchetype(h);
                    if (a == null) continue;
                    // world box from the archetype box (rotation: ymap stores the inverse)
                    var q = new Quaternion(-d.rotation.X, -d.rotation.Y, -d.rotation.Z, d.rotation.W);
                    var sc = new Vector3(d.scaleXY, d.scaleXY, d.scaleZ);
                    Vector3 lo = new Vector3(float.MaxValue), hi = new Vector3(float.MinValue);
                    for (int c = 0; c < 8; c++)
                    {
                        var p = new Vector3((c & 1) != 0 ? a.BBMax.X : a.BBMin.X, (c & 2) != 0 ? a.BBMax.Y : a.BBMin.Y, (c & 4) != 0 ? a.BBMax.Z : a.BBMin.Z) * sc;
                        p = Vector3.Transform(p, q) + d.position;
                        lo = Vector3.Min(lo, p); hi = Vector3.Max(hi, p);
                    }
                    if (hi.X < g[0] || lo.X > g[2] || hi.Y < g[1] || lo.Y > g[3]) continue;
                    var name = (a.Name ?? NameOf(h) ?? "").ToLowerInvariant();
                    if (name.Length == 0) continue;
                    var ta = a as TimeArchetype;
                    long tf = ta != null ? (long)ta.TimeFlags : -1;
                    var p0 = d.position;
                    w.WriteLine("S," + ym + "," + h.ToString(IC) + "," + name + "," + KeyOf(name) + "," + F(p0.X) + "," + F(p0.Y) + "," + F(p0.Z) + "," +
                                F(d.rotation.X) + "," + F(d.rotation.Y) + "," + F(d.rotation.Z) + "," + F(d.rotation.W) + "," + F(d.scaleXY) + "," + F(d.scaleZ) + "," +
                                F(d.lodDist) + "," + lvl + "," + tf.ToString(IC));
                    n++;
                    if (seen.Add(h)) want.Add(Tuple.Create(name, h, name));
                }
            }
        }
        Console.WriteLine("scene entities=" + n + " archetypes=" + seen.Count);
    }

    // ------------------------------------------------------------------ model export

    static DrawableBase FindDrawable(string name, uint h, out string src, out uint txd, out List<LightAttributes> lights)
    {
        src = null; txd = 0; lights = new List<LightAttributes>();
        DrawableBase d = null;
        var lp = LooseModel(name);
        if (lp != null)
        {
            var bytes = File.ReadAllBytes(lp);
            if (lp.EndsWith(".ydr", StringComparison.OrdinalIgnoreCase)) { var y = new YdrFile(); y.Load(bytes); d = y.Drawable; if (y.Drawable != null && y.Drawable.LightAttributes != null && y.Drawable.LightAttributes.data_items != null) lights.AddRange(y.Drawable.LightAttributes.data_items); }
            else { var y = new YftFile(); y.Load(bytes); if (y.Fragment != null) { d = y.Fragment.Drawable; if (y.Fragment.LightAttributes != null && y.Fragment.LightAttributes.data_items != null) lights.AddRange(y.Fragment.LightAttributes.data_items); } }
            src = "file:" + lp.Replace("\\", "/");
            string td;
            if (LooseTxdOf.TryGetValue(name, out td) && td.Length > 0) txd = td.StartsWith("#") ? uint.Parse(td.Substring(1), IC) : JenkHash.GenHash(td);
            else if (Loose.ContainsKey(name + ".ytd")) txd = JenkHash.GenHash(name);
            // a loose copy of a base-game model (e.g. an edited hei_dt1_20_ground2) keeps its base archetype's txd; GC may not be up yet (ref)
            if (txd == 0) { InitCache(); var a0 = GC.GetArchetype(h); if (a0 != null) txd = a0.TextureDict.Hash; }
            return d;
        }
        InitCache();
        var a = GC.GetArchetype(h);
        if (a != null) txd = a.TextureDict.Hash;
        var ye = GC.GetYdrEntry(h);
        if (ye != null) { var y = GC.RpfMan.GetFile<YdrFile>(ye); if (y != null) { d = y.Drawable; if (y.Drawable != null && y.Drawable.LightAttributes != null && y.Drawable.LightAttributes.data_items != null) lights.AddRange(y.Drawable.LightAttributes.data_items); src = "vanilla:" + ye.Path; } }
        if (d == null && a != null && a.DrawableDict.Hash != 0)
        {
            var de = GC.GetYddEntry(a.DrawableDict.Hash);
            if (de != null)
            {
                var y = GC.RpfMan.GetFile<YddFile>(de);
                Drawable dd;
                if (y != null && y.Dict != null && y.Dict.TryGetValue(h, out dd)) { d = dd; if (dd.LightAttributes != null && dd.LightAttributes.data_items != null) lights.AddRange(dd.LightAttributes.data_items); src = "vanilla:" + de.Path; }
            }
        }
        if (d == null)
        {
            var fe = GC.GetYftEntry(h);
            if (fe != null) { var y = GC.RpfMan.GetFile<YftFile>(fe); if (y != null && y.Fragment != null) { d = y.Fragment.Drawable; if (y.Fragment.LightAttributes != null && y.Fragment.LightAttributes.data_items != null) lights.AddRange(y.Fragment.LightAttributes.data_items); src = "vanilla:" + fe.Path; } }
        }
        if (txd == 0 && d != null) txd = h; // many props use a ytd of their own name
        return d;
    }

    static YtdFile LoadYtd(uint h, out string name)
    {
        name = TxdName(h);
        YtdFile y;
        if (YtdCache.TryGetValue(name, out y)) return y;
        y = null;
        string lp;
        if (Loose.TryGetValue(name + ".ytd", out lp))
        {
            try { y = new YtdFile(); y.Load(File.ReadAllBytes(lp)); } catch (Exception ex) { Console.WriteLine("ytd " + lp + ": " + ex.Message); y = null; }
        }
        if (y == null)
        {
            InitCache();
            var e = GC.GetYtdEntry(h);
            if (e != null) { try { y = GC.RpfMan.GetFile<YtdFile>(e); } catch (Exception ex) { Console.WriteLine("ytd " + name + ": " + ex.Message); } }
        }
        YtdCache[name] = y;
        return y;
    }

    // returns "<txd>/<tex>" relative to <cache>/tex, writing the png once; null when not found
    static string ResolveTexture(TextureBase tb, TextureDictionary embedded, string key, uint txd)
    {
        if (tb == null) return null;
        var th = tb.NameHash != 0 ? tb.NameHash : JenkHash.GenHash((tb.Name ?? "").ToLowerInvariant());
        var tname = (tb.Name ?? th.ToString(IC)).ToLowerInvariant();
        Texture t = null; string tdname = null;
        if (embedded != null) { t = embedded.Lookup(th); if (t != null) tdname = "@" + key.Replace("@", "_"); }
        var hseen = new HashSet<uint>();
        uint cur = txd;
        while (t == null && cur != 0 && hseen.Add(cur))
        {
            string nm;
            var y = LoadYtd(cur, out nm);
            if (y != null && y.TextureDict != null) { t = y.TextureDict.Lookup(th); if (t != null) tdname = nm; }
            if (t == null) { InitCache(); cur = GC.TryGetParentYtdHash(cur); }
        }
        if (t == null)
        {
            InitCache();
            try
            {
                var gy = GC.TryGetTextureDictForTexture(th);
                for (int k = 0; gy != null && !gy.Loaded && k < 200; k++) { GC.ContentThreadProc(); }
                if (gy != null && gy.TextureDict != null) { t = gy.TextureDict.Lookup(th); if (t != null) tdname = (gy.Name ?? "global").ToLowerInvariant().Replace(".ytd", ""); }
            }
            catch { }
        }
        if (t == null) return null;
        var rel = tdname + "/" + tname;
        var png = Path.Combine(Cache, "tex", tdname, tname + ".png");
        if (!File.Exists(png))
        {
            Directory.CreateDirectory(Path.GetDirectoryName(png));
            WritePng(t, png);
        }
        return rel;
    }

    static void WritePng(Texture t, string path)
    {
        int mip = 0;
        while (mip + 1 < t.Levels && Math.Max(t.Width >> mip, t.Height >> mip) > MaxTex) mip++;
        byte[] px = null;
        for (; mip >= 0 && px == null; mip--)
        {
            try { px = DDSIO.GetPixels(t, mip); } catch (Exception) { px = null; } // some files hold fewer mips than they declare
            if (px != null) break;
        }
        if (px == null) throw new Exception("no readable mip in " + t.Name);
        int w = Math.Max(1, t.Width >> mip), h = Math.Max(1, t.Height >> mip);
        using (var bmp = new Bitmap(w, h, PixelFormat.Format32bppArgb))
        {
            var bd = bmp.LockBits(new System.Drawing.Rectangle(0, 0, w, h), ImageLockMode.WriteOnly, PixelFormat.Format32bppArgb);
            int n = Math.Min(px.Length, w * h * 4);
            Marshal.Copy(px, 0, bd.Scan0, n);
            bmp.UnlockBits(bd);
            var tmp = path + ".tmp";
            bmp.Save(tmp, ImageFormat.Png);
            if (File.Exists(path)) File.Delete(path);
            File.Move(tmp, path);
        }
    }

    static Matrix[] BoneAbs(Skeleton sk)
    {
        if (sk == null || sk.Bones == null || sk.Bones.Items == null) return null;
        var b = sk.Bones.Items;
        var m = new Matrix[b.Length];
        for (int i = 0; i < b.Length; i++)
        {
            var loc = Matrix.Scaling(b[i].Scale == Vector3.Zero ? Vector3.One : b[i].Scale) * Matrix.RotationQuaternion(b[i].Rotation) * Matrix.Translation(b[i].Translation);
            int p = b[i].ParentIndex;
            m[i] = (p >= 0 && p < i) ? loc * m[p] : loc;
        }
        return m;
    }

    static Vector3 V3(VertexData vd, int v, int comp)
    {
        switch (vd.Info.GetComponentType(comp))
        {
            case VertexComponentType.Float3: return vd.GetVector3(v, comp);
            case VertexComponentType.Float4: { var a = vd.GetVector4(v, comp); return new Vector3(a.X, a.Y, a.Z); }
            case VertexComponentType.Dec3N: return vd.GetDec3N(v, comp);
            case VertexComponentType.Half4: { var a = vd.GetHalf4(v, comp); return new Vector3((float)a.X, (float)a.Y, (float)a.Z); }
            case VertexComponentType.Colour:
            case VertexComponentType.UByte4: { var c = vd.GetUByte4(v, comp); return new Vector3(c.R / 127.5f - 1, c.G / 127.5f - 1, c.B / 127.5f - 1); }
        }
        return Vector3.UnitZ;
    }

    static Vector2 V2(VertexData vd, int v, int comp)
    {
        switch (vd.Info.GetComponentType(comp))
        {
            case VertexComponentType.Float2: return vd.GetVector2(v, comp);
            case VertexComponentType.Half2: { var a = vd.GetHalf2(v, comp); return new Vector2((float)a.X, (float)a.Y); }
            case VertexComponentType.Float3: { var a = vd.GetVector3(v, comp); return new Vector2(a.X, a.Y); }
            case VertexComponentType.Float4: { var a = vd.GetVector4(v, comp); return new Vector2(a.X, a.Y); }
            case VertexComponentType.Half4: { var a = vd.GetHalf4(v, comp); return new Vector2((float)a.X, (float)a.Y); }
        }
        return Vector2.Zero;
    }

    static bool Has(VertexData vd, int comp) { return ((vd.Info.Flags >> comp) & 1) != 0 && vd.Info.GetComponentType(comp) != VertexComponentType.Nothing; }

    static bool Export(string name, uint h, string key)
    {
        string src; uint txd; List<LightAttributes> lights;
        var d = FindDrawable(name, h, out src, out txd, out lights);
        if (d == null) return false;
        var models = d.DrawableModels;
        DrawableModel[] lod = null;
        if (models != null) lod = models.High ?? models.Med ?? models.Low ?? models.VLow;
        if (lod == null) return false;
        var emb = d.ShaderGroup != null ? d.ShaderGroup.TextureDictionary : null;
        var bones = BoneAbs(d.Skeleton);
        var js = new StringBuilder();
        var binPath = Path.Combine(Cache, "models", key + ".bin");
        var missing = new HashSet<string>();
        using (var bw = new BinaryWriter(File.Create(binPath + ".tmp")))
        {
            js.Append("{\"name\":" + Js(name) + ",\"key\":" + Js(key) + ",\"src\":" + Js(src) + ",\"txd\":" + Js(txd != 0 ? TxdName(txd) : "") +
                      ",\"bbmin\":[" + F(d.BoundingBoxMin.X) + "," + F(d.BoundingBoxMin.Y) + "," + F(d.BoundingBoxMin.Z) + "],\"bbmax\":[" +
                      F(d.BoundingBoxMax.X) + "," + F(d.BoundingBoxMax.Y) + "," + F(d.BoundingBoxMax.Z) + "],\"geoms\":[");
            bool firstG = true;
            foreach (var m in lod)
            {
                if (m == null || m.Geometries == null) continue;
                Matrix? xf = null;
                if (bones != null && m.HasSkin == 0 && m.BoneIndex > 0 && m.BoneIndex < bones.Length) xf = bones[m.BoneIndex];
                foreach (var g in m.Geometries)
                {
                    if (g == null || g.VertexData == null || g.IndexBuffer == null || g.IndexBuffer.Indices == null) continue;
                    var vd = g.VertexData;
                    int nv = vd.VertexCount;
                    var idx = g.IndexBuffer.Indices;
                    long off = bw.BaseStream.Position;
                    bool hn = Has(vd, 3), hc0 = Has(vd, 4), hc1 = Has(vd, 5), ht0 = Has(vd, 6), ht1 = Has(vd, 7);
                    for (int v = 0; v < nv; v++) { var p = vd.GetVector3(v, 0); if (xf.HasValue) p = Vector3.TransformCoordinate(p, xf.Value); bw.Write(p.X); bw.Write(p.Y); bw.Write(p.Z); }
                    for (int v = 0; v < nv; v++) { var p = hn ? V3(vd, v, 3) : Vector3.UnitZ; if (xf.HasValue) p = Vector3.TransformNormal(p, xf.Value); bw.Write(p.X); bw.Write(p.Y); bw.Write(p.Z); }
                    for (int v = 0; v < nv; v++) { var p = ht0 ? V2(vd, v, 6) : Vector2.Zero; bw.Write(p.X); bw.Write(p.Y); }
                    for (int v = 0; v < nv; v++) { var p = ht1 ? V2(vd, v, 7) : Vector2.Zero; bw.Write(p.X); bw.Write(p.Y); }
                    for (int v = 0; v < nv; v++) { var c = hc0 ? vd.GetColour(v, 4) : Color.White; bw.Write(c.R); bw.Write(c.G); bw.Write(c.B); bw.Write(c.A); }
                    for (int v = 0; v < nv; v++) { var c = hc1 ? vd.GetColour(v, 5) : Color.White; bw.Write(c.R); bw.Write(c.G); bw.Write(c.B); bw.Write(c.A); }
                    for (int i = 0; i < idx.Length; i++) bw.Write((uint)idx[i]);
                    var sh = g.Shader;
                    string shName = sh != null ? sh.Name.ToString() : "";
                    string shFile = sh != null ? sh.FileName.ToString() : "";
                    var tex = new StringBuilder(); var prm = new StringBuilder();
                    if (sh != null && sh.ParametersList != null && sh.ParametersList.Parameters != null)
                    {
                        var ps = sh.ParametersList.Parameters; var hs = sh.ParametersList.Hashes;
                        for (int i = 0; i < ps.Length; i++)
                        {
                            var pn = hs != null && i < hs.Length ? hs[i].ToString() : "p" + i;
                            if (ps[i].DataType == 0)
                            {
                                var tb = ps[i].Data as TextureBase;
                                if (tb == null) continue;
                                string rel = null;
                                try { rel = ResolveTexture(tb, emb, key, txd); }
                                catch (Exception ex) { Console.WriteLine("texture " + tb.Name + " of " + name + ": " + ex.Message); }
                                if (rel == null) missing.Add((tb.Name ?? "").ToLowerInvariant());
                                tex.Append((tex.Length > 0 ? "," : "") + Js(pn) + ":" + (rel == null ? "null" : Js(rel)));
                            }
                            else
                            {
                                Vector4 v4;
                                if (ps[i].Data is Vector4) v4 = (Vector4)ps[i].Data;
                                else if (ps[i].Data is Vector4[] && ((Vector4[])ps[i].Data).Length > 0) v4 = ((Vector4[])ps[i].Data)[0];
                                else continue;
                                prm.Append((prm.Length > 0 ? "," : "") + Js(pn) + ":[" + F(v4.X) + "," + F(v4.Y) + "," + F(v4.Z) + "," + F(v4.W) + "]");
                            }
                        }
                    }
                    js.Append((firstG ? "" : ",") + "{\"shader\":" + Js(shName) + ",\"file\":" + Js(shFile) + ",\"bucket\":" + (sh != null ? sh.RenderBucket : 0) +
                              ",\"nv\":" + nv + ",\"ni\":" + idx.Length + ",\"off\":" + off + ",\"has\":[" + (hn ? 1 : 0) + "," + (hc0 ? 1 : 0) + "," + (hc1 ? 1 : 0) + "," + (ht0 ? 1 : 0) + "," + (ht1 ? 1 : 0) +
                              "],\"tex\":{" + tex + "},\"params\":{" + prm + "}}");
                    firstG = false;
                }
            }
            js.Append("],\"lights\":[");
            bool firstL = true;
            foreach (var l in lights)
            {
                if (l == null) continue;
                var p = l.Position;
                if (bones != null && l.BoneId != 0 && d.Skeleton.BonesMap != null)
                {
                    Bone bn;
                    if (d.Skeleton.BonesMap.TryGetValue(l.BoneId, out bn) && bn.Index >= 0 && bn.Index < bones.Length) p = Vector3.TransformCoordinate(p, bones[bn.Index]);
                }
                js.Append((firstL ? "" : ",") + "{\"type\":" + Js(l.Type.ToString()) + ",\"pos\":[" + F(p.X) + "," + F(p.Y) + "," + F(p.Z) + "],\"dir\":[" + F(l.Direction.X) + "," +
                          F(l.Direction.Y) + "," + F(l.Direction.Z) + "],\"color\":[" + l.ColorR + "," + l.ColorG + "," + l.ColorB + "],\"intensity\":" + F(l.Intensity) +
                          ",\"falloff\":" + F(l.Falloff) + ",\"cone_outer\":" + F(l.ConeOuterAngle) + ",\"cone_inner\":" + F(l.ConeInnerAngle) + ",\"time\":" + l.TimeFlags + ",\"flags\":" + l.Flags + "}");
                firstL = false;
            }
            js.Append("],\"missing_tex\":[" + string.Join(",", missing.Select(Js)) + "]}");
        }
        if (File.Exists(binPath)) File.Delete(binPath);
        File.Move(binPath + ".tmp", binPath);
        File.WriteAllText(Path.Combine(Cache, "models", key + ".json"), js.ToString(), new UTF8Encoding(false));
        return true;
    }

    // ------------------------------------------------------------------ catalogue

    static void Catalog(string outCsv)
    {
        var fi = typeof(GameFileCache).GetField("archetypeDict", BindingFlags.NonPublic | BindingFlags.Instance);
        var dict = (Dictionary<uint, Archetype>)fi.GetValue(GC);
        int n = 0;
        using (var w = new StreamWriter(outCsv))
        {
            foreach (var kv in dict)
            {
                var a = kv.Value;
                if (a == null) continue;
                var b = a._BaseArchetypeDef;
                var ta = a as TimeArchetype;
                string ytyp = a.Ytyp != null ? (a.Ytyp.Name ?? (a.Ytyp.RpfFileEntry != null ? a.Ytyp.RpfFileEntry.Name : "")) : "";
                string nm = (a.Name ?? NameOf(kv.Key) ?? "#" + kv.Key.ToString(IC)).ToLowerInvariant().Replace(",", "_");
                w.WriteLine("C," + nm + "," + kv.Key.ToString(IC) + "," + ytyp.ToLowerInvariant().Replace(",", "_") + "," + a.GetType().Name + "," +
                            F(a.BBMin.X) + "," + F(a.BBMin.Y) + "," + F(a.BBMin.Z) + "," + F(a.BBMax.X) + "," + F(a.BBMax.Y) + "," + F(a.BBMax.Z) + "," +
                            F(a.LodDist) + "," + b.flags + "," + b.assetType + "," + (a.TextureDict.Hash != 0 ? TxdName(a.TextureDict.Hash) : "") + "," +
                            (a.DrawableDict.Hash != 0 ? TxdName(a.DrawableDict.Hash) : "") + "," + (ta != null ? ((long)ta.TimeFlags).ToString(IC) : "-1") + "," + DlcOf(a));
                n++;
            }
        }
        Console.WriteLine("catalog archetypes=" + n);
    }

    // ref: the dlcpacks folder an archetype's ytyp comes from ("" = base game or update.rpf), so the catalogue can hide
    // packs newer than the server's sv_enforceGameBuild
    static string DlcOf(Archetype a)
    {
        var p = a.Ytyp != null && a.Ytyp.RpfFileEntry != null ? (a.Ytyp.RpfFileEntry.Path ?? "").ToLowerInvariant().Replace('/', '\\') : "";
        const string key = "\\dlcpacks\\";
        var i = p.IndexOf(key);
        if (i < 0) return "";
        var rest = p.Substring(i + key.Length);
        var j = rest.IndexOf('\\');
        return (j < 0 ? rest : rest.Substring(0, j)).Replace(",", "_");
    }
}
