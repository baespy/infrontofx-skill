// MapKit: CodeWalker.Core bridge for FiveM map files (ref). Built by mapkit.py with .NET Framework csc.
//   MapKit.exe <cwDir> dump <out.csv> <files...>   world/model geometry and metadata as CSV rows:
//       T,<kind>:<name>,ax,ay,az,bx,by,bz,cx,cy,cz       triangle (ybn: world space, child transforms applied; ydr/yft/ydd: model space, high LOD;
//                                                      ydrcol: the ydr/yft's embedded collision, model space)
//                                                      collision tags end in @<type flags (CompositeFlags1.Flags1) joined by |>
//       X,<kind>:<name>,minx,miny,minz,maxx,maxy,maxz   ybn/ydrcol primitive (box/sphere/capsule/cylinder) as an AABB
//       D,<name>,minx,miny,minz,maxx,maxy,maxz          ydr/yft/ydd drawable bounding box (model space)
//       M,<ymap>,flags,contentFlags,smin(3),smax(3),emin(3),emax(3),entities,name
//       E,<ymap>,hash,px,py,pz,qx,qy,qz,qw,sxy,sz,lodDist,flags,parentIndex,lodLevel,childLodDist
//       A,<ytyp>,hash,name,bbmin(3),bbmax(3),bsx,bsy,bsz,bsr,lodDist,flags,assetType
//       ok|FAIL lines go to stdout
//   MapKit.exe <cwDir> xml2bin <in.(ymap|ybn|ytyp).xml> <out>
//   MapKit.exe <cwDir> bin2xml <in.(ymap|ybn|ytyp)> <out.xml>
using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Text;

class MapKit
{
    static StreamWriter W;
    static Assembly CW;
    static CultureInfo IC = CultureInfo.InvariantCulture;
    static string[] DumpArgs;
    static Dictionary<uint, string> HashNames;
    static MethodInfo JenkTryGet;

    static object Get(object o, string name)
    {
        if (o == null) return null;
        for (var t = o.GetType(); t != null; t = t.BaseType)
        {
            var p = t.GetProperty(name, BindingFlags.Public | BindingFlags.Instance | BindingFlags.DeclaredOnly);
            if (p != null) return p.GetValue(o, null);
            var f = t.GetField(name, BindingFlags.Public | BindingFlags.Instance | BindingFlags.DeclaredOnly);
            if (f != null) return f.GetValue(o);
        }
        return null;
    }

    static string F(object v) { return Convert.ToSingle(v).ToString("0.####", IC); }
    static float S(object v) { return Convert.ToSingle(v); }
    static string V(object v) { return F(Get(v, "X")) + "," + F(Get(v, "Y")) + "," + F(Get(v, "Z")); }
    static string H(object metaHash) { return Convert.ToUInt32(Get(metaHash, "Hash")).ToString(IC); }

    // CodeWalker Matrix4F_s child transform: p' = Column1*x + Column2*y + Column3*z + Column4 (Column4 = translation)
    static float[] Xf(object m, float x, float y, float z)
    {
        if (m == null || Get(m, "Column1") == null) return new[] { x, y, z };
        var c = new float[4, 3];
        for (int i = 0; i < 4; i++)
        {
            var col = Get(m, "Column" + (i + 1));
            c[i, 0] = S(Get(col, "X")); c[i, 1] = S(Get(col, "Y")); c[i, 2] = S(Get(col, "Z"));
        }
        if (c[0, 0] == 0 && c[1, 1] == 0 && c[2, 2] == 0 && c[0, 1] == 0 && c[1, 0] == 0) return new[] { x, y, z }; // unset
        return new[] { c[0, 0] * x + c[1, 0] * y + c[2, 0] * z + c[3, 0], c[0, 1] * x + c[1, 1] * y + c[2, 1] * z + c[3, 1], c[0, 2] * x + c[1, 2] * y + c[2, 2] * z + c[3, 2] };
    }

    static string P(float[] p) { return p[0].ToString("0.####", IC) + "," + p[1].ToString("0.####", IC) + "," + p[2].ToString("0.####", IC); }

    static void Bound(object b, string tag, object xf) { Bound(b, tag, xf, false); }

    static void Bound(object b, string tag, object xf, bool frag)
    {
        if (b == null) return;
        var children = Get(b, "Children");
        if (children != null)
        {
            var items = Get(children, "data_items") as IList;
            var xfs = Get(b, "ChildrenTransformation1") as Array;
            var cflags = frag ? Get(b, "ChildrenFlags1") as Array : null;
            if (items != null)
                for (int i = 0; i < items.Count; i++)
                {
                    if (items[i] == null) continue;
                    // child type flags (what this collision is: MAP_VEHICLE alone = vehicle-only surface, not ped/prop ground)
                    // fragment composites without ChildrenFlags1 default CompositeFlags1 to NONE, so leave flags empty like MapVanilla
                    object f1 = frag
                        ? (cflags != null && i < cflags.Length ? Get(cflags.GetValue(i), "Flags1") : null)
                        : Get(Get(items[i], "CompositeFlags1"), "Flags1");
                    var ctag = tag + "@" + (f1 == null ? "" : f1.ToString().Replace(", ", "|"));
                    Bound(items[i], ctag, xfs != null && i < xfs.Length ? xfs.GetValue(i) : null, frag);
                }
            return;
        }
        var polys = Get(b, "Polygons") as Array;
        if (polys == null)
        {
            if (!frag) return;
            // fragment leaf primitives (BoundBox/BoundCylinder/BoundSphere/BoundCapsule): AABB of transformed local box corners
            var mn = Get(b, "BoxMin"); var mx = Get(b, "BoxMax");
            if (mn == null || mx == null) return;
            float[] xs = { S(Get(mn, "X")), S(Get(mx, "X")) }, ys = { S(Get(mn, "Y")), S(Get(mx, "Y")) }, zs = { S(Get(mn, "Z")), S(Get(mx, "Z")) };
            float[] lo = { float.MaxValue, float.MaxValue, float.MaxValue }, hi = { float.MinValue, float.MinValue, float.MinValue };
            for (int ix = 0; ix < 2; ix++)
                for (int iy = 0; iy < 2; iy++)
                    for (int iz = 0; iz < 2; iz++)
                    {
                        var w = Xf(xf, xs[ix], ys[iy], zs[iz]);
                        for (int k = 0; k < 3; k++) { lo[k] = Math.Min(lo[k], w[k]); hi[k] = Math.Max(hi[k], w[k]); }
                    }
            W.WriteLine("X," + tag + "," + P(lo) + "," + P(hi));
            return;
        }
        // CodeWalker BoundGeometry.GetVertexPos already applies ChildrenTransformation1 when OwnerIsFragment is true
        var useXf = (frag && Convert.ToBoolean(Get(b, "OwnerIsFragment"))) ? null : xf;
        var pos = b.GetType().GetMethod("GetVertexPos");
        foreach (var p in polys)
        {
            if (p == null) continue;
            if (Get(p, "vertIndex1") != null)
            {
                var sb = new StringBuilder("T," + tag);
                foreach (var n in new[] { "vertIndex1", "vertIndex2", "vertIndex3" })
                {
                    var v = pos.Invoke(b, new object[] { Convert.ToInt32(Get(p, n)) });
                    sb.Append("," + P(Xf(useXf, S(Get(v, "X")), S(Get(v, "Y")), S(Get(v, "Z")))));
                }
                W.WriteLine(sb.ToString());
            }
            else
            {
                // primitives: AABB of their defining vertices, grown by the radius (box: 4 corner vertices, radius 0)
                object rad = Get(p, "sphereRadius") ?? Get(p, "capsuleRadius") ?? Get(p, "cylinderRadius");
                var vix = Get(p, "VertexIndices") as Array;
                if (vix == null || vix.Length == 0) continue;
                float r = rad == null ? 0f : S(rad);
                float[] lo = { float.MaxValue, float.MaxValue, float.MaxValue }, hi = { float.MinValue, float.MinValue, float.MinValue };
                foreach (var n in vix)
                {
                    var v = pos.Invoke(b, new object[] { Convert.ToInt32(n) });
                    var w = Xf(useXf, S(Get(v, "X")), S(Get(v, "Y")), S(Get(v, "Z")));
                    for (int k = 0; k < 3; k++) { lo[k] = Math.Min(lo[k], w[k] - r); hi[k] = Math.Max(hi[k], w[k] + r); }
                }
                W.WriteLine("X," + tag + "," + P(lo) + "," + P(hi));
            }
        }
    }

    static uint Joaat(string s)
    {
        uint h = 0;
        for (int i = 0; i < s.Length; i++)
        {
            h += (uint)char.ToLowerInvariant(s[i]);
            h += h << 10;
            h ^= h >> 6;
        }
        h += h << 3;
        h ^= h >> 11;
        return h + (h << 15);
    }

    // Row-major 4x4 bone transforms matching SharpDX Matrix.Scaling * RotationQuaternion * Translation, parent-composed
    static float[][] BoneAbs(object sk)
    {
        var items = Get(Get(sk, "Bones"), "Items") as IList;
        if (items == null || items.Count == 0) return null;
        var res = new float[items.Count][];
        for (int i = 0; i < items.Count; i++)
        {
            var b = items[i];
            var sc = Get(b, "Scale"); var rq = Get(b, "Rotation"); var tr = Get(b, "Translation");
            float sx = S(Get(sc, "X")), sy = S(Get(sc, "Y")), sz = S(Get(sc, "Z"));
            if (sx == 0f && sy == 0f && sz == 0f) { sx = sy = sz = 1f; }
            float qx = S(Get(rq, "X")), qy = S(Get(rq, "Y")), qz = S(Get(rq, "Z")), qw = S(Get(rq, "W"));
            if (qx * qx + qy * qy + qz * qz + qw * qw < 1e-8f) { qx = qy = qz = 0f; qw = 1f; }
            float xx = qx * qx, yy = qy * qy, zz = qz * qz, xy = qx * qy, zw = qz * qw, zx = qz * qx, yw = qy * qw, yz = qy * qz, xw = qx * qw;
            float[] loc = {
                sx * (1f - 2f * (yy + zz)), sx * (2f * (xy + zw)),        sx * (2f * (zx - yw)),        0f,
                sy * (2f * (xy - zw)),        sy * (1f - 2f * (xx + zz)), sy * (2f * (yz + xw)),        0f,
                sz * (2f * (zx + yw)),        sz * (2f * (yz - xw)),        sz * (1f - 2f * (xx + yy)), 0f,
                S(Get(tr, "X")),              S(Get(tr, "Y")),              S(Get(tr, "Z")),              1f
            };
            int p = Convert.ToInt32(Get(b, "ParentIndex"));
            if (p >= 0 && p < i)
            {
                var pm = res[p];
                var c = new float[16];
                for (int r = 0; r < 4; r++)
                    for (int k = 0; k < 4; k++)
                        c[r * 4 + k] = loc[r * 4] * pm[k] + loc[r * 4 + 1] * pm[4 + k] + loc[r * 4 + 2] * pm[8 + k] + loc[r * 4 + 3] * pm[12 + k];
                res[i] = c;
            }
            else res[i] = loc;
        }
        return res;
    }

    static float[] MulBone(float[] m, float x, float y, float z)
    {
        return new[] {
            x * m[0] + y * m[4] + z * m[8] + m[12],
            x * m[1] + y * m[5] + z * m[9] + m[13],
            x * m[2] + y * m[6] + z * m[10] + m[14]
        };
    }

    static Array BestLod(object block)
    {
        if (block == null) return null;
        foreach (var k in new[] { "High", "Med", "Low", "VLow" })
        {
            var a = Get(block, k) as Array;
            if (a != null && a.Length > 0) return a;
        }
        return null;
    }

    static void Drawable(object d, string name)
    {
        if (d == null) return;
        var tag = "ydr:" + name;
        var mn = Get(d, "BoundingBoxMin"); var mx = Get(d, "BoundingBoxMax");
        if (mn != null && mx != null) W.WriteLine("D," + name + "," + V(mn) + "," + V(mx));
        var eb = Get(d, "Bound");
        if (eb != null) Bound(eb, "ydrcol:" + name, null); // embedded collision, model space
        var block = Get(d, "DrawableModels");
        var high = Get(block, "High") as Array;
        if (high == null) return;
        foreach (var m in high)
        {
            var geoms = Get(m, "Geometries") as Array;
            if (geoms == null) continue;
            foreach (var g in geoms)
            {
                var vd = Get(g, "VertexData");
                var idx = Get(Get(g, "IndexBuffer"), "Indices") as ushort[];
                if (vd == null || idx == null) continue;
                var gv = vd.GetType().GetMethod("GetVector3", new[] { typeof(int), typeof(int) });
                for (int i = 0; i + 2 < idx.Length; i += 3)
                {
                    var sb = new StringBuilder("T," + tag);
                    for (int k = 0; k < 3; k++) sb.Append("," + V(gv.Invoke(vd, new object[] { (int)idx[i + k], 0 })));
                    W.WriteLine(sb.ToString());
                }
            }
        }
    }

    static void DrawableEx(object d, string name, bool frag)
    {
        if (d == null) return;
        var tag = "ydr:" + name;
        var lod = BestLod(Get(d, "DrawableModels"));
        var bones = BoneAbs(Get(d, "Skeleton"));
        bool usedBone = false;
        if (bones != null && lod != null)
            foreach (var m in lod)
                if (m != null && Convert.ToInt32(Get(m, "HasSkin")) == 0)
                {
                    int bi = Convert.ToInt32(Get(m, "BoneIndex"));
                    if (bi > 0 && bi < bones.Length) { usedBone = true; break; }
                }
        var eb = Get(d, "Bound");
        if (!usedBone)
        {
            var mn = Get(d, "BoundingBoxMin"); var mx = Get(d, "BoundingBoxMax");
            if (mn != null && mx != null) W.WriteLine("D," + name + "," + V(mn) + "," + V(mx));
            if (eb != null) Bound(eb, "ydrcol:" + name, null, frag);
            if (lod == null) return;
            foreach (var m in lod)
            {
                if (m == null) continue;
                var geoms = Get(m, "Geometries") as Array;
                if (geoms == null) continue;
                foreach (var g in geoms)
                {
                    if (g == null) continue;
                    var vd = Get(g, "VertexData");
                    var idx = Get(Get(g, "IndexBuffer"), "Indices") as ushort[];
                    if (vd == null || idx == null) continue;
                    var gv = vd.GetType().GetMethod("GetVector3", new[] { typeof(int), typeof(int) });
                    for (int i = 0; i + 2 < idx.Length; i += 3)
                    {
                        var sb = new StringBuilder("T," + tag);
                        for (int k = 0; k < 3; k++) sb.Append("," + V(gv.Invoke(vd, new object[] { (int)idx[i + k], 0 })));
                        W.WriteLine(sb.ToString());
                    }
                }
            }
            return;
        }
        var tris = new List<string>();
        float[] lo = { float.MaxValue, float.MaxValue, float.MaxValue }, hi = { float.MinValue, float.MinValue, float.MinValue };
        foreach (var m in lod)
        {
            if (m == null) continue;
            var geoms = Get(m, "Geometries") as Array;
            if (geoms == null) continue;
            float[] xf = null;
            if (Convert.ToInt32(Get(m, "HasSkin")) == 0)
            {
                int bi = Convert.ToInt32(Get(m, "BoneIndex"));
                if (bi > 0 && bi < bones.Length) xf = bones[bi];
            }
            foreach (var g in geoms)
            {
                if (g == null) continue;
                var vd = Get(g, "VertexData");
                var idx = Get(Get(g, "IndexBuffer"), "Indices") as ushort[];
                if (vd == null || idx == null) continue;
                var gv = vd.GetType().GetMethod("GetVector3", new[] { typeof(int), typeof(int) });
                for (int i = 0; i + 2 < idx.Length; i += 3)
                {
                    var sb = new StringBuilder("T," + tag);
                    for (int k = 0; k < 3; k++)
                    {
                        var v = gv.Invoke(vd, new object[] { (int)idx[i + k], 0 });
                        float vx = S(Get(v, "X")), vy = S(Get(v, "Y")), vz = S(Get(v, "Z"));
                        var p = xf != null ? MulBone(xf, vx, vy, vz) : new[] { vx, vy, vz };
                        for (int c = 0; c < 3; c++) { lo[c] = Math.Min(lo[c], p[c]); hi[c] = Math.Max(hi[c], p[c]); }
                        sb.Append("," + P(p));
                    }
                    tris.Add(sb.ToString());
                }
            }
        }
        if (tris.Count > 0) W.WriteLine("D," + name + "," + P(lo) + "," + P(hi));
        else
        {
            var mn = Get(d, "BoundingBoxMin"); var mx = Get(d, "BoundingBoxMax");
            if (mn != null && mx != null) W.WriteLine("D," + name + "," + V(mn) + "," + V(mx));
        }
        if (eb != null) Bound(eb, "ydrcol:" + name, null, frag);
        for (int i = 0; i < tris.Count; i++) W.WriteLine(tris[i]);
    }

    static void LoadHashNames()
    {
        if (HashNames != null) return;
        HashNames = new Dictionary<uint, string>();
        if (DumpArgs != null)
            foreach (var f in DumpArgs)
            {
                if (!f.EndsWith(".ytyp", StringComparison.OrdinalIgnoreCase) || !File.Exists(f)) continue;
                try
                {
                    var arcs = Get(LoadPlain("YtypFile", File.ReadAllBytes(f)), "AllArchetypes") as Array;
                    if (arcs == null) continue;
                    foreach (var a in arcs)
                    {
                        var nm = (Get(a, "Name") as string ?? "").ToLowerInvariant();
                        uint hv = Convert.ToUInt32(Get(Get(Get(a, "_BaseArchetypeDef"), "name"), "Hash"));
                        if (nm.Length > 0 && Joaat(nm) == hv) HashNames[hv] = nm;
                    }
                }
                catch { }
            }
        var cacheDir = Environment.GetEnvironmentVariable("EZ_MAPRENDER_CACHE");
        if (string.IsNullOrEmpty(cacheDir))
            cacheDir = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "infrontofx", "maprender", "cache");
        var cat = Path.Combine(cacheDir, "catalog_vanilla.csv");
        if (!File.Exists(cat)) return;
        using (var sr = new StreamReader(cat))
        {
            string line;
            while ((line = sr.ReadLine()) != null)
            {
                if (line.Length < 4 || line[0] != 'C' || line[1] != ',') continue;
                int i1 = line.IndexOf(',', 2);
                if (i1 < 0) continue;
                int i2 = line.IndexOf(',', i1 + 1);
                if (i2 < 0) continue;
                var nm = line.Substring(2, i1 - 2).ToLowerInvariant();
                if (nm.Length == 0 || nm[0] == '#') continue;
                uint hv;
                if (uint.TryParse(line.Substring(i1 + 1, i2 - i1 - 1), NumberStyles.Integer, IC, out hv) && Joaat(nm) == hv)
                    HashNames[hv] = nm;
            }
        }
    }

    static string ResolveKey(uint hash, object dr)
    {
        var dn = Get(dr, "Name") as string;
        if (!string.IsNullOrEmpty(dn))
        {
            var clean = dn.ToLowerInvariant();
            if (clean.EndsWith(".#dr") || clean.EndsWith(".#dd")) clean = clean.Substring(0, clean.Length - 4);
            if (clean.Length > 0 && Joaat(clean) == hash) return clean;
        }
        if (JenkTryGet == null)
        {
            var jt = CW.GetType("CodeWalker.GameFiles.JenkIndex");
            if (jt != null) JenkTryGet = jt.GetMethod("TryGetString", new[] { typeof(uint) });
        }
        if (JenkTryGet != null)
        {
            var js = JenkTryGet.Invoke(null, new object[] { hash }) as string;
            if (!string.IsNullOrEmpty(js))
            {
                js = js.ToLowerInvariant();
                if (Joaat(js) == hash) return js;
            }
        }
        LoadHashNames();
        string found;
        if (HashNames.TryGetValue(hash, out found)) return found;
        return hash.ToString(IC);
    }

    static object NewFile(string typeName) { return Activator.CreateInstance(CW.GetType("CodeWalker.GameFiles." + typeName)); }

    static object LoadRsc(string typeName, byte[] bytes, int version)
    {
        var o = NewFile(typeName);
        var rpf = CW.GetType("CodeWalker.GameFiles.RpfFile");
        var m = rpf.GetMethods().First(x => x.Name == "LoadResourceFile" && x.GetParameters().Length == 3);
        m.MakeGenericMethod(o.GetType()).Invoke(null, new object[] { o, bytes, (uint)version });
        return o;
    }

    static object LoadPlain(string typeName, byte[] bytes)
    {
        var o = NewFile(typeName);
        var load = o.GetType().GetMethods().First(m => m.Name == "Load" && m.GetParameters().Length == 1 && m.GetParameters()[0].ParameterType == typeof(byte[]));
        load.Invoke(o, new object[] { bytes });
        return o;
    }

    static void Dump(string file)
    {
        var ext = Path.GetExtension(file).ToLowerInvariant();
        var name = Path.GetFileNameWithoutExtension(file).ToLowerInvariant();
        var bytes = File.ReadAllBytes(file);
        if (ext == ".ybn") Bound(Get(LoadPlain("YbnFile", bytes), "Bounds"), "ybn:" + name, null);
        else if (ext == ".ydr") Drawable(Get(LoadPlain("YdrFile", bytes), "Drawable"), name);
        else if (ext == ".yft")
        {
            var f = Get(LoadPlain("YftFile", bytes), "Fragment");
            if (f == null) return;
            var d = Get(f, "Drawable");
            if (d != null) DrawableEx(d, name, true);
            var pb = Get(Get(Get(f, "PhysicsLODGroup"), "PhysicsLOD1"), "Bound");
            if (pb != null && !ReferenceEquals(pb, Get(d, "Bound"))) Bound(pb, "ydrcol:" + name, null, true);
        }
        else if (ext == ".ydd")
        {
            var y = LoadPlain("YddFile", bytes);
            var dd = Get(y, "DrawableDict");
            var hashes = Get(dd, "Hashes") as uint[];
            var items = Get(Get(dd, "Drawables"), "data_items") as IList;
            if (hashes != null && items != null && hashes.Length == items.Count)
            {
                for (int i = 0; i < hashes.Length; i++)
                    if (items[i] != null) DrawableEx(items[i], ResolveKey(hashes[i], items[i]), false);
            }
            else
            {
                var dict = Get(y, "Dict") as IDictionary;
                if (dict != null)
                    foreach (DictionaryEntry kv in dict)
                        if (kv.Value != null) DrawableEx(kv.Value, ResolveKey(Convert.ToUInt32(kv.Key), kv.Value), false);
            }
        }
        else if (ext == ".ytyp")
        {
            var y = LoadPlain("YtypFile", bytes);
            var arcs = Get(y, "AllArchetypes") as Array;
            if (arcs != null)
                foreach (var a in arcs)
                {
                    var b = Get(a, "_BaseArchetypeDef");
                    W.WriteLine("A," + name + "," + H(Get(b, "name")) + "," + Get(a, "Name") + "," + V(Get(b, "bbMin")) + "," + V(Get(b, "bbMax")) + "," +
                                V(Get(b, "bsCentre")) + "," + F(Get(b, "bsRadius")) + "," + F(Get(b, "lodDist")) + "," + Get(b, "flags") + "," + Get(b, "assetType"));
                }
        }
        else if (ext == ".ymap")
        {
            var y = LoadPlain("YmapFile", bytes);
            var md = Get(y, "CMapData");
            var ents = Get(y, "CEntityDefs") as Array;
            W.WriteLine("M," + name + "," + Get(md, "flags") + "," + Get(md, "contentFlags") + "," + V(Get(md, "streamingExtentsMin")) + "," +
                        V(Get(md, "streamingExtentsMax")) + "," + V(Get(md, "entitiesExtentsMin")) + "," + V(Get(md, "entitiesExtentsMax")) + "," +
                        (ents == null ? 0 : ents.Length) + "," + H(Get(md, "name")));
            if (ents != null)
                foreach (var e in ents)
                {
                    var q = Get(e, "rotation");
                    W.WriteLine("E," + name + "," + H(Get(e, "archetypeName")) + "," + V(Get(e, "position")) + "," +
                                F(Get(q, "X")) + "," + F(Get(q, "Y")) + "," + F(Get(q, "Z")) + "," + F(Get(q, "W")) + "," + F(Get(e, "scaleXY")) + "," +
                                F(Get(e, "scaleZ")) + "," + F(Get(e, "lodDist")) + "," + Get(e, "flags") + "," + Get(e, "parentIndex") + "," +
                                Get(e, "lodLevel") + "," + F(Get(e, "childLodDist")));
                }
        }
        else throw new Exception("no reader for " + ext);
    }

    static void Xml2Bin(string inXml, string outFile)
    {
        var m = System.Text.RegularExpressions.Regex.Match(Path.GetFileName(inXml).ToLowerInvariant(), @"\.(ymap|ybn|ytyp|ymf)\.xml$");
        if (!m.Success) throw new Exception("name the xml <name>.<ymap|ybn|ytyp|ymf>.xml");
        var text = File.ReadAllText(inXml);
        byte[] data;
        if (m.Groups[1].Value == "ybn")
        {
            var xy = CW.GetType("CodeWalker.GameFiles.XmlYbn").GetMethod("GetYbn", new[] { typeof(string) });
            var ybn = xy.Invoke(null, new object[] { text });
            data = (byte[])ybn.GetType().GetMethod("Save").Invoke(ybn, null);
        }
        else
        {
            var doc = new System.Xml.XmlDocument();
            doc.LoadXml(text);
            var fmtType = CW.GetType("CodeWalker.GameFiles.MetaFormat");
            var rsc = Enum.Parse(fmtType, m.Groups[1].Value == "ymf" ? "PSO" : "RSC"); // a ymf (pack manifest) is PSO (ref)
            data = (byte[])CW.GetType("CodeWalker.GameFiles.XmlMeta").GetMethod("GetData").Invoke(null, new object[] { doc, rsc, Path.GetDirectoryName(Path.GetFullPath(inXml)) });
        }
        if (data == null || data.Length < 16) throw new Exception("no data built from " + inXml);
        Directory.CreateDirectory(Path.GetDirectoryName(Path.GetFullPath(outFile)));
        File.WriteAllBytes(outFile, data);
        Console.WriteLine(outFile + " " + data.Length + " bytes");
    }

    static void Bin2Xml(string inFile, string outXml)
    {
        var ext = Path.GetExtension(inFile).ToLowerInvariant();
        var bytes = File.ReadAllBytes(inFile);
        string xml;
        if (ext == ".ybn")
        {
            var y = LoadPlain("YbnFile", bytes);
            xml = (string)CW.GetType("CodeWalker.GameFiles.YbnXml").GetMethod("GetXml").Invoke(null, new object[] { y });
        }
        else
        {
            object y;
            if (ext == ".ymf" || ext == ".ymt")
            {   // PSO files load only through Load(byte[], RpfFileEntry) with a binary (non-resource) entry (ref)
                y = NewFile(ext == ".ymf" ? "YmfFile" : "YmtFile");
                var e = NewFile("RpfBinaryFileEntry");
                foreach (var kv in new[] { new[] { "Name", Path.GetFileName(inFile) }, new[] { "NameLower", Path.GetFileName(inFile).ToLowerInvariant() } })
                {
                    var fi = e.GetType().GetField(kv[0]); if (fi != null) fi.SetValue(e, kv[1]); else e.GetType().GetProperty(kv[0]).SetValue(e, kv[1]);
                }
                var ld = y.GetType().GetMethods().First(x => x.Name == "Load" && x.GetParameters().Length == 2 && x.GetParameters()[0].ParameterType == typeof(byte[]));
                ld.Invoke(y, new object[] { bytes, e });
            }
            else y = LoadPlain(ext == ".ymap" ? "YmapFile" : "YtypFile", bytes);
            var mx = CW.GetType("CodeWalker.GameFiles.MetaXml").GetMethods().First(x => x.Name == "GetXml" && x.GetParameters().Length == 2 && x.GetParameters()[0].ParameterType == y.GetType());
            var args = new object[] { y, "" };
            xml = (string)mx.Invoke(null, args);
        }
        File.WriteAllText(outXml, xml, new UTF8Encoding(false));
        Console.WriteLine(outXml + " " + xml.Length + " chars");
    }

    static int Main(string[] args)
    {
        if (args.Length < 3) { Console.Error.WriteLine("usage: MapKit <cwDir> dump <out.csv> <files...> | xml2bin <in.xml> <out> | bin2xml <in> <out.xml>"); return 2; }
        var dir = Path.GetFullPath(args[0]);
        AppDomain.CurrentDomain.AssemblyResolve += (s, e) =>
        {
            var p = Path.Combine(dir, new AssemblyName(e.Name).Name + ".dll");
            return File.Exists(p) ? Assembly.LoadFrom(p) : null;
        };
        CW = Assembly.LoadFrom(Path.Combine(dir, "CodeWalker.Core.dll"));
        System.Threading.Thread.CurrentThread.CurrentCulture = IC;
        try
        {
            if (args[1] == "xml2bin") { Xml2Bin(args[2], args[3]); return 0; }
            if (args[1] == "bin2xml") { Bin2Xml(args[2], args[3]); return 0; }
        }
        catch (Exception ex) { Console.WriteLine("FAIL " + (ex.InnerException ?? ex).Message); return 1; }
        if (args[1] != "dump") { Console.Error.WriteLine("unknown command " + args[1]); return 2; }
        int fails = 0;
        DumpArgs = args.Skip(3).ToArray();
        using (W = new StreamWriter(args[2]))
        {
            foreach (var file in DumpArgs)
            {
                try { Dump(file); Console.WriteLine("ok " + Path.GetFileName(file)); }
                catch (Exception ex) { fails++; Console.WriteLine("FAIL " + Path.GetFileName(file) + " " + (ex.InnerException ?? ex).Message); }
            }
        }
        return fails == 0 ? 0 : 1;
    }
}

