// light_dump (ref): lights (LightAttributes) and emissive shader settings of drawables, read through CodeWalker.Core.
// Built by map_lights.py with .NET Framework csc into %LOCALAPPDATA%/infrontofx/mapkit/LightDump.exe.
//   LightDump.exe <cwDir> files <out.jsonl> <file.ydr|yft ...>                    local files (our builds)
//   LightDump.exe <cwDir> game  <out.jsonl> <gtaDir> <regex> [--max N]           base-game ydr/yft whose name matches regex
// One JSON object per line:
//   {"kind":"model","src":..,"name":..,"bbmin":[..],"bbmax":[..],"lights":n,"shaders":[{"shader":"emissive.sps","params":{..}}],"textures":[..]}
//   {"kind":"light","src":..,"name":..,"i":k, <every public LightAttributes property>}
// Reads only; base game through GameFileCache (Steam GTA V folder on C:, read-only), below-normal priority.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text;
using System.Text.RegularExpressions;
using CodeWalker.GameFiles;
using SharpDX;

static class LightDump
{
    static readonly CultureInfo IC = CultureInfo.InvariantCulture;
    static StreamWriter W;
    static readonly string[] KnownNames = {
        "default.sps", "normal.sps", "spec.sps", "normal_spec.sps", "emissive.sps", "emissivenight.sps", "emissivestrong.sps",
        "emissive_alpha.sps", "emissivenight_alpha.sps", "emissivestrong_alpha.sps", "emissive_additive_alpha.sps",
        "emissive_additive_uv_alpha.sps", "emissive_clip.sps", "emissive_speclum.sps", "emissive_tnt.sps", "emissive_tnt_alpha.sps",
        "emissivenight_geomnightonly.sps", "glass_emissive.sps", "glass_emissivenight.sps", "glass_emissive_alpha.sps",
        "glass_emissivenight_alpha.sps", "decal_emissive_only.sps", "decal_emissivenight_only.sps", "normal_spec_emissive.sps",
        "spec_reflect.sps", "normal_spec_reflect.sps", "normal_reflect.sps", "alpha.sps", "cutout.sps", "decal.sps",
        "normal_alpha.sps", "spec_alpha.sps", "normal_spec_alpha.sps", "glass.sps", "glass_pv.sps", "trees.sps",
        "normal_spec_decal.sps", "normal_decal.sps", "spec_decal.sps", "default_tnt.sps", "normal_tnt.sps", "normal_spec_tnt.sps",
        "emissiveMultiplier", "DiffuseSampler", "BumpSampler", "SpecSampler", "specularIntensityMult", "specularFalloffMult",
        "specularFresnel", "bumpiness", "HardAlphaBlend", "useTessellation", "wetnessMultiplier", "globalAnimUV0", "globalAnimUV1",
        "matMaterialColorScale", "TintPaletteSelector", "TextureSamp", "distMapMul", "hardAlphaBlend", "Diffuse2Sampler",
        "DistanceMapSampler", "EnvironmentSampler", "reflectivePower", "SpecularIntensityMult" };

    static string F(float v) { return float.IsNaN(v) || float.IsInfinity(v) ? "null" : v.ToString("0.######", IC); }
    static string Q(string s) { return "\"" + (s ?? "").Replace("\\", "/").Replace("\"", "'") + "\""; }
    static string Nm(uint h) { var s = JenkIndex.TryGetString(h); return string.IsNullOrEmpty(s) ? "hash_" + h.ToString("X8") : s; }

    static string Val(object v)
    {
        if (v == null) return "null";
        if (v is Vector3) { var x = (Vector3)v; return "[" + F(x.X) + "," + F(x.Y) + "," + F(x.Z) + "]"; }
        if (v is Vector4) { var x = (Vector4)v; return "[" + F(x.X) + "," + F(x.Y) + "," + F(x.Z) + "," + F(x.W) + "]"; }
        if (v is Quaternion) { var x = (Quaternion)v; return "[" + F(x.X) + "," + F(x.Y) + "," + F(x.Z) + "," + F(x.W) + "]"; }
        if (v is MetaHash) return ((uint)(MetaHash)v).ToString(IC);
        if (v is float) return F((float)v);
        if (v is Enum) return Q(v.ToString());
        if (v is bool) return ((bool)v) ? "true" : "false";
        if (v is byte || v is sbyte || v is short || v is ushort || v is int || v is uint || v is long || v is ulong) return Convert.ToString(v, IC);
        return Q(v.ToString());
    }

    static readonly HashSet<string> Skip = new HashSet<string> { "BlockLength", "FilePosition", "UpdateRenderable" };

    static void Lights(object listObj, string src, string name, int start)
    {
        if (listObj == null) return;
        var items = Items(listObj);
        if (items == null) return;
        int i = start;
        foreach (var la in items)
        {
            var sb = new StringBuilder("{\"kind\":\"light\",\"src\":" + Q(src) + ",\"name\":" + Q(name) + ",\"i\":" + i);
            foreach (var p in la.GetType().GetProperties(BindingFlags.Public | BindingFlags.Instance))
            {
                if (Skip.Contains(p.Name) || p.GetIndexParameters().Length > 0) continue;
                object v; try { v = p.GetValue(la, null); } catch { continue; }
                sb.Append(",\"" + p.Name + "\":" + Val(v));
            }
            W.WriteLine(sb.Append("}").ToString());
            i++;
        }
    }

    static Array Items(object listObj)
    {
        if (listObj == null) return null;
        var t = listObj.GetType();
        var f = t.GetField("data_items");
        if (f != null) return f.GetValue(listObj) as Array;
        var p = t.GetProperty("data_items");
        return p != null ? p.GetValue(listObj, null) as Array : null;
    }

    static int Count(object listObj)
    {
        if (listObj == null) return 0;
        var a = Items(listObj);
        return a == null ? 0 : a.Length;
    }

    static void Model(DrawableBase d, object lightList, string src, string name)
    {
        var sb = new StringBuilder("{\"kind\":\"model\",\"src\":" + Q(src) + ",\"name\":" + Q(name));
        sb.Append(",\"bbmin\":" + Val(d.BoundingBoxMin) + ",\"bbmax\":" + Val(d.BoundingBoxMax) + ",\"lights\":" + Count(lightList));
        var texs = new SortedSet<string>();
        sb.Append(",\"shaders\":[");
        var shaders = d.ShaderGroup != null && d.ShaderGroup.Shaders != null ? d.ShaderGroup.Shaders.data_items : null;
        if (shaders != null)
        {
            bool first = true;
            foreach (var s in shaders)
            {
                if (s == null) continue;
                sb.Append((first ? "" : ",") + "{\"shader\":" + Q(Nm((uint)s.FileName)) + ",\"name\":" + Q(Nm(s.Name.Hash)) + ",\"params\":{");
                first = false;
                var pl = s.ParametersList;
                bool pf = true;
                if (pl != null && pl.Parameters != null)
                    for (int k = 0; k < pl.Parameters.Length; k++)
                    {
                        var pn = k < pl.Hashes.Length ? Nm((uint)pl.Hashes[k]) : "p" + k;
                        var data = pl.Parameters[k].Data;
                        string v;
                        if (data is TextureBase) { var tn = ((TextureBase)data).Name ?? ""; texs.Add(tn); v = Q(tn); }
                        else if (data is Vector4) v = Val(data);
                        else if (data is Vector4[]) v = "[" + string.Join(",", ((Vector4[])data).Take(4).Select(x => Val(x))) + "]";
                        else v = "null";
                        sb.Append((pf ? "" : ",") + Q(pn) + ":" + v);
                        pf = false;
                    }
                sb.Append("}}");
            }
        }
        sb.Append("],\"textures\":[" + string.Join(",", texs.Select(Q)) + "]");
        int emb = 0;
        if (d.ShaderGroup != null && d.ShaderGroup.TextureDictionary != null && d.ShaderGroup.TextureDictionary.Textures != null)
        {
            var et = d.ShaderGroup.TextureDictionary.Textures.data_items;
            if (et != null)
            {
                emb = et.Length;
                sb.Append(",\"embedded\":[" + string.Join(",", et.Select(t => "{\"name\":" + Q(t.Name) + ",\"w\":" + t.Width + ",\"h\":" + t.Height + ",\"mips\":" + t.Levels + ",\"fmt\":" + Q(t.Format.ToString()) + "}")) + "]");
            }
        }
        W.WriteLine(sb.Append("}").ToString());
        Lights(lightList, src, name, 0);
    }

    static void Ydr(YdrFile y, string src, string name)
    {
        if (y == null || y.Drawable == null) return;
        Model(y.Drawable, y.Drawable.LightAttributes, src, name);
    }

    static void Yft(YftFile y, string src, string name)
    {
        if (y == null || y.Fragment == null || y.Fragment.Drawable == null) return;
        var fl = y.Fragment.LightAttributes;
        Model(y.Fragment.Drawable, (object)fl, src, name);
    }

    static int Main(string[] args)
    {
        if (args.Length < 4) { Console.Error.WriteLine("usage: LightDump <cwDir> files <out.jsonl> <files...> | game <out.jsonl> <gtaDir> <regex> [--max N]"); return 2; }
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
        foreach (var n in KnownNames) { JenkIndex.Ensure(n); JenkIndex.Ensure(n.ToLowerInvariant()); }
        var sw = Stopwatch.StartNew();
        int ok = 0, fail = 0;
        using (W = new StreamWriter(args[2], false, new UTF8Encoding(false)))
        {
            if (args[1] == "files")
            {
                foreach (var f in args.Skip(3))
                {
                    var name = Path.GetFileNameWithoutExtension(f).ToLowerInvariant();
                    JenkIndex.Ensure(name);
                    try
                    {
                        var bytes = File.ReadAllBytes(f);
                        var ext = Path.GetExtension(f).ToLowerInvariant();
                        if (ext == ".ydr") { var y = new YdrFile(); RpfFile.LoadResourceFile(y, bytes, 165); Ydr(y, f, name); }
                        else if (ext == ".yft") { var y = new YftFile(); RpfFile.LoadResourceFile(y, bytes, 162); Yft(y, f, name); }
                        else throw new Exception("no reader for " + ext);
                        ok++;
                    }
                    catch (Exception ex) { fail++; Console.WriteLine("FAIL " + f + " " + (ex.InnerException ?? ex).Message); }
                }
            }
            else if (args[1] == "game")
            {
                string gta = args[3];
                var rx = new Regex(args[4], RegexOptions.IgnoreCase);
                int max = int.MaxValue;
                for (int i = 5; i < args.Length; i++) if (args[i] == "--max") max = int.Parse(args[++i], IC);
                GTA5Keys.LoadFromPath(gta, null);
                var cache = new GameFileCache(512L << 20, 10.0, gta, "", false, "mods");
                cache.EnableDlc = true; cache.LoadPeds = false; cache.LoadVehicles = false; cache.LoadAudio = false; cache.LoadArchetypes = false;
                cache.Init(_ => { }, e => { });
                Console.WriteLine("init " + sw.Elapsed.TotalSeconds.ToString("0.0", IC) + " s");
                var seen = new HashSet<string>();
                foreach (var rpf in cache.RpfMan.AllRpfs)
                {
                    if (rpf.AllEntries == null) continue;
                    foreach (var en in rpf.AllEntries)
                    {
                        var fe = en as RpfFileEntry;
                        if (fe == null) continue;
                        var nl = fe.NameLower;
                        if (!(nl.EndsWith(".ydr") || nl.EndsWith(".yft"))) continue;
                        var name = nl.Substring(0, nl.Length - 4);
                        if (name.EndsWith("_hi") || !rx.IsMatch(name) || !seen.Add(name)) continue;  // newest rpf first? keep the first copy found
                        if (ok >= max) break;
                        JenkIndex.Ensure(name);
                        try
                        {
                            if (nl.EndsWith(".ydr")) Ydr(cache.RpfMan.GetFile<YdrFile>(fe), fe.Path, name);
                            else Yft(cache.RpfMan.GetFile<YftFile>(fe), fe.Path, name);
                            ok++;
                        }
                        catch (Exception ex) { fail++; Console.WriteLine("FAIL " + name + " " + (ex.InnerException ?? ex).Message); }
                    }
                }
            }
            else { Console.Error.WriteLine("unknown mode " + args[1]); return 2; }
        }
        Console.WriteLine("ok files=" + ok + " failed=" + fail + " in " + sw.Elapsed.TotalSeconds.ToString("0.0", IC) + " s");
        return fail > 0 && ok == 0 ? 1 : 0;
    }
}
