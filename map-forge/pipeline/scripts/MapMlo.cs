// MapMlo: CodeWalker.Core reader for MLO interiors (ref). Built by map_mlo.py with .NET Framework csc, like MapVanilla.
//   MapMlo.exe <cwDir> read <out.json> <files...>      typed read-back through CodeWalker's own classes (YtypFile ->
//       MloArchetype rooms/portals/entities/entity sets, YmapFile -> CMloInstanceDefs + entities, YbnFile -> box, room ids)
//   MapMlo.exe <cwDir> vref <gtaDir> <out.json> <xmlDir> <nXml> [mlo names...]   base-game reference: every MLO archetype in the retail
//       RPFs (rooms, portals, flags), every CMloInstanceDef in the ymaps, the ybn named like the MLO; writes the CodeWalker
//       XML of the <nXml> smallest MLO ytyps and of one ymap holding each, for templates. Read-only, below-normal priority.
//   MapMlo.exe <cwDir> tcmods <gtaDir> <out.json>   every timecycle modifier name defined in the game's timecycle XML files
//       (common + update + DLC RPFs), so a room's timecycleName can be proved to exist (ref building).
//   MapMlo.exe <cwDir> vydr <gtaDir> <out.json> <names...>   shaders and texture names of base-game drawables (reference:
//       which shader a real window uses). A .ydr given to "read" reports shaders, embedded textures and triangles per geometry.
// Output is JSON (one object); names are hashes plus the string when CodeWalker knows it.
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

static class MapMlo
{
    static readonly CultureInfo IC = CultureInfo.InvariantCulture;

    static string F(float v) { return v.ToString("0.#####", IC); }
    static string V3(Vector3 v) { return "[" + F(v.X) + "," + F(v.Y) + "," + F(v.Z) + "]"; }
    static string V4(Vector4 v) { return "[" + F(v.X) + "," + F(v.Y) + "," + F(v.Z) + "," + F(v.W) + "]"; }
    static string S(string s)
    {
        if (s == null) return "null";
        var b = new StringBuilder("\"");
        foreach (var ch in s)
        {
            if (ch == '\\' || ch == '"') b.Append('\\').Append(ch);
            else if (ch < ' ') b.Append("\\u" + ((int)ch).ToString("x4"));
            else b.Append(ch);
        }
        return b.Append('"').ToString();
    }
    static string Name(uint h) { var s = JenkIndex.TryGetString(h); return string.IsNullOrEmpty(s) ? h.ToString(IC) : s; }
    static string U(IEnumerable<uint> a) { return "[" + (a == null ? "" : string.Join(",", a.Select(x => x.ToString(IC)))) + "]"; }

    static string Ent(CEntityDef e)
    {
        return "{\"hash\":" + e.archetypeName.Hash + ",\"name\":" + S(Name(e.archetypeName.Hash)) + ",\"pos\":" + V3(e.position) + ",\"rot\":" + V4(e.rotation) +
               ",\"flags\":" + e.flags + ",\"lodDist\":" + F(e.lodDist) + ",\"childLodDist\":" + F(e.childLodDist) + ",\"lodLevel\":" + S(e.lodLevel.ToString()) +
               ",\"priority\":" + S(e.priorityLevel.ToString()) + ",\"parentIndex\":" + e.parentIndex + ",\"guid\":" + e.guid + ",\"sxy\":" + F(e.scaleXY) + ",\"sz\":" + F(e.scaleZ) + "}";
    }

    static string Mlo(MloArchetype m, bool full)
    {
        var b = m._BaseArchetypeDef;
        var sb = new StringBuilder();
        sb.Append("{\"name\":" + S(Name(m.Hash.Hash)) + ",\"hash\":" + m.Hash.Hash + ",\"flags\":" + b.flags + ",\"mloFlags\":" + m._MloArchetypeDefData.mloFlags +
                  ",\"assetType\":" + S(b.assetType.ToString()) + ",\"lodDist\":" + F(b.lodDist) + ",\"bbMin\":" + V3(b.bbMin) + ",\"bbMax\":" + V3(b.bbMax) +
                  ",\"bsCentre\":" + V3(b.bsCentre) + ",\"bsRadius\":" + F(b.bsRadius) + ",\"physicsDictionary\":" + b.physicsDictionary.Hash);
        var ents = m.entities ?? new MCEntityDef[0];
        sb.Append(",\"entityCount\":" + ents.Length);
        if (full) sb.Append(",\"entities\":[" + string.Join(",", ents.Select(e => Ent(e._Data))) + "]");
        else sb.Append(",\"entityFlags\":" + U(ents.Select(e => e._Data.flags)) + ",\"entityPos\":[" + string.Join(",", ents.Select(e => V3(e._Data.position))) + "]");
        sb.Append(",\"rooms\":[");
        var rooms = m.rooms ?? new MCMloRoomDef[0];
        for (int i = 0; i < rooms.Length; i++)
        {
            var r = rooms[i]; var d = r._Data;
            if (i > 0) sb.Append(",");
            sb.Append("{\"name\":" + S(r.RoomName) + ",\"bbMin\":" + V3(d.bbMin) + ",\"bbMax\":" + V3(d.bbMax) + ",\"blend\":" + F(d.blend) +
                      ",\"timecycle\":" + S(Name(d.timecycleName.Hash)) + ",\"timecycle2\":" + S(Name(d.secondaryTimecycleName.Hash)) + ",\"flags\":" + d.flags +
                      ",\"portalCount\":" + d.portalCount + ",\"floorId\":" + d.floorId + ",\"exteriorVisibiltyDepth\":" + d.exteriorVisibiltyDepth +
                      ",\"attached\":" + U(r.AttachedObjects) + "}");
        }
        sb.Append("],\"portals\":[");
        var ports = m.portals ?? new MCMloPortalDef[0];
        for (int i = 0; i < ports.Length; i++)
        {
            var p = ports[i]; var d = p._Data;
            if (i > 0) sb.Append(",");
            sb.Append("{\"from\":" + d.roomFrom + ",\"to\":" + d.roomTo + ",\"flags\":" + d.flags + ",\"mirrorPriority\":" + d.mirrorPriority + ",\"opacity\":" + d.opacity +
                      ",\"audioOcclusion\":" + d.audioOcclusion + ",\"corners\":[" + string.Join(",", (p.Corners ?? new Vector4[0]).Select(c => V3(c.XYZ()))) +
                      "],\"attached\":" + U(p.AttachedObjects) + "}");
        }
        sb.Append("],\"entitySets\":[");
        var sets = m.entitySets ?? new MCMloEntitySet[0];
        for (int i = 0; i < sets.Length; i++)
        {
            var s = sets[i];
            if (i > 0) sb.Append(",");
            var se = s.Entities ?? new MCEntityDef[0];
            sb.Append("{\"name\":" + S(Name(s._Data.name.Hash)) + ",\"locations\":" + U(s.Locations) + ",\"entityCount\":" + se.Length);
            if (full) sb.Append(",\"entities\":[" + string.Join(",", se.Select(e => Ent(e._Data))) + "]");
            sb.Append("}");
        }
        sb.Append("],\"timeCycleModifiers\":" + (m.timeCycleModifiers == null ? 0 : m.timeCycleModifiers.Length) + "}");
        return sb.ToString();
    }

    static Vector3 XYZ(this Vector4 v) { return new Vector3(v.X, v.Y, v.Z); }

    static string Ymap(YmapFile y, string file)
    {
        var md = y.CMapData;
        var sb = new StringBuilder();
        sb.Append("{\"file\":" + S(file) + ",\"name\":" + S(Name(md.name.Hash)) + ",\"flags\":" + md.flags + ",\"contentFlags\":" + md.contentFlags +
                  ",\"smin\":" + V3(md.streamingExtentsMin) + ",\"smax\":" + V3(md.streamingExtentsMax) + ",\"emin\":" + V3(md.entitiesExtentsMin) +
                  ",\"emax\":" + V3(md.entitiesExtentsMax) + ",\"physicsDictionaries\":" + U((y.physicsDictionaries ?? new MetaHash[0]).Select(h => h.Hash)));
        sb.Append(",\"entities\":[" + string.Join(",", (y.CEntityDefs ?? new CEntityDef[0]).Select(Ent)) + "]");
        sb.Append(",\"mlo\":[");
        var ml = y.CMloInstanceDefs ?? new CMloInstanceDef[0];
        // CodeWalker's own world orientation of each instance (it keeps the stored rotation as is, unlike CEntityDef rows; ref)
        var me = (y.MloEntities != null && y.MloEntities.Length == ml.Length) ? y.MloEntities : null;
        for (int i = 0; i < ml.Length; i++)
        {
            var m = ml[i];
            uint[] sets = null;
            try { if (y.Meta != null) sets = MetaTypes.GetUintArray(y.Meta, m.defaultEntitySets); } catch { }
            if (i > 0) sb.Append(",");
            var e = Ent(m.CEntityDef);
            sb.Append(e.Substring(0, e.Length - 1) + ",\"groupId\":" + m.groupId + ",\"floorId\":" + m.floorId + ",\"defaultEntitySets\":" + U(sets) +
                      ",\"numExitPortals\":" + m.numExitPortals + ",\"MLOInstflags\":" + m.MLOInstflags +
                      (me == null ? "" : ",\"orient\":" + V4(new Vector4(me[i].Orientation.X, me[i].Orientation.Y, me[i].Orientation.Z, me[i].Orientation.W))) + "}");
        }
        sb.Append("]}");
        return sb.ToString();
    }

    // room id of every triangle (from its material) and how many of them face up (floors), per room id
    static void Rooms(Bounds b, SortedDictionary<int, int[]> rooms, ref int tris, List<string> tl = null)
    {
        var c = b as BoundComposite;
        if (c != null)
        {
            if (c.Children != null && c.Children.data_items != null) foreach (var ch in c.Children.data_items) if (ch != null) Rooms(ch, rooms, ref tris, tl);
            return;
        }
        var g = b as BoundGeometry;
        if (g == null || g.Polygons == null) return;
        for (int i = 0; i < g.Polygons.Length; i++)
        {
            var t = g.Polygons[i] as BoundPolygonTriangle;
            if (t == null) continue;
            tris++;
            int room = 0;
            if (g.Materials != null && g.PolygonMaterialIndices != null && i < g.PolygonMaterialIndices.Length && g.PolygonMaterialIndices[i] < g.Materials.Length)
                room = g.Materials[g.PolygonMaterialIndices[i]].RoomId;
            var a = g.GetVertexPos(t.vertIndex1); var bb = g.GetVertexPos(t.vertIndex2); var cc = g.GetVertexPos(t.vertIndex3);
            var n = Vector3.Cross(bb - a, cc - a);
            int[] cnt;
            if (!rooms.TryGetValue(room, out cnt)) rooms[room] = cnt = new int[2];
            cnt[0]++;
            if (n.Length() > 1e-9f && n.Z / n.Length() > 0.9f) cnt[1]++;
            if (tl != null) tl.Add("[" + F(a.X) + "," + F(a.Y) + "," + F(a.Z) + "," + F(bb.X) + "," + F(bb.Y) + "," + F(bb.Z) + "," + F(cc.X) + "," + F(cc.Y) + "," + F(cc.Z) + "," + room + "]");
        }
    }

    static string Ybn(YbnFile y, string file, bool withTris = false)
    {
        var b = y.Bounds; var rooms = new SortedDictionary<int, int[]>(); int tris = 0;
        var tl = withTris ? new List<string>() : null;
        Rooms(b, rooms, ref tris, tl);
        var fl = "";
        var c = b as BoundComposite;
        if (c != null && c.ChildrenFlags1 != null && c.ChildrenFlags1.Length > 0) fl = c.ChildrenFlags1[0].Flags1.ToString();
        return "{\"file\":" + S(file) + ",\"boxMin\":" + V3(b.BoxMin) + ",\"boxMax\":" + V3(b.BoxMax) + ",\"type\":" + S(b.Type.ToString()) +
               ",\"rooms\":" + U(rooms.Keys.Select(x => (uint)x)) + ",\"roomTris\":{" + string.Join(",", rooms.Select(kv => "\"" + kv.Key + "\":[" + kv.Value[0] + "," + kv.Value[1] + "]")) +
               "},\"triangles\":" + tris + ",\"flags1\":" + S(fl) + (tl == null ? "" : ",\"tri\":[" + string.Join(",", tl) + "]") + "}";
    }

    // drawable read-back: embedded textures (size, mips, format), shaders (name hash, bucket, texture params) and the
    // high-LOD triangles of every geometry with its shader index, so the gate can check textures and where glass sits
    static string TexParams(ShaderFX s)
    {
        var L = new List<string>();
        var pl = s.ParametersList;
        if (pl == null || pl.Parameters == null) return "[]";
        for (int i = 0; i < pl.Parameters.Length; i++)
        {
            var p = pl.Parameters[i];
            if (p.DataType != 0) continue;
            var tb = p.Data as TextureBase;
            var hn = (pl.Hashes != null && i < pl.Hashes.Length) ? (uint)pl.Hashes[i] : 0u;
            L.Add("{\"param\":" + hn + ",\"paramName\":" + S(Name(hn)) + ",\"texture\":" + S(tb == null ? null : tb.Name) + ",\"embedded\":" + ((p.Data is Texture) ? "true" : "false") + "}");
        }
        return "[" + string.Join(",", L) + "]";
    }

    static string Ydr(DrawableBase d, string file, bool tris)
    {
        var sb = new StringBuilder("{\"file\":" + S(file));
        var sg = d.ShaderGroup;
        var tl = new List<string>();
        if (sg != null && sg.TextureDictionary != null && sg.TextureDictionary.Textures != null && sg.TextureDictionary.Textures.data_items != null)
            foreach (var t in sg.TextureDictionary.Textures.data_items)
                if (t != null) tl.Add("{\"name\":" + S(t.Name) + ",\"w\":" + t.Width + ",\"h\":" + t.Height + ",\"levels\":" + t.Levels + ",\"format\":" + S(t.Format.ToString()) +
                                      ",\"bytes\":" + (t.Data == null || t.Data.FullData == null ? 0 : t.Data.FullData.Length) + "}");
        sb.Append(",\"textures\":[" + string.Join(",", tl) + "]");
        var sl = new List<string>();
        if (sg != null && sg.Shaders != null && sg.Shaders.data_items != null)
            foreach (var s in sg.Shaders.data_items)
                sl.Add(s == null ? "null" : "{\"name\":" + s.Name.Hash + ",\"nameStr\":" + S(Name(s.Name.Hash)) + ",\"file\":" + s.FileName.Hash + ",\"fileStr\":" + S(Name(s.FileName.Hash)) +
                                            ",\"bucket\":" + s.RenderBucket + ",\"textures\":" + TexParams(s) + "}");
        sb.Append(",\"shaders\":[" + string.Join(",", sl) + "],\"geometries\":[");
        int gi = 0;
        if (d.DrawableModels != null && d.DrawableModels.High != null)
            foreach (var m in d.DrawableModels.High)
            {
                if (m == null || m.Geometries == null) continue;
                foreach (var g in m.Geometries)
                {
                    if (g == null || g.VertexData == null || g.IndexBuffer == null || g.IndexBuffer.Indices == null) continue;
                    if (gi++ > 0) sb.Append(",");
                    var idx = g.IndexBuffer.Indices;
                    sb.Append("{\"shader\":" + g.ShaderID + ",\"triangles\":" + (idx.Length / 3) + ",\"vertices\":" + g.VerticesCount +
                              ",\"layout\":" + S(g.VertexData.Info == null ? null : g.VertexData.Info.Types.ToString()));
                    if (tris)
                    {
                        sb.Append(",\"tri\":[");
                        for (int i = 0; i + 2 < idx.Length; i += 3)
                        {
                            if (i > 0) sb.Append(",");
                            sb.Append("[" + string.Join(",", Enumerable.Range(0, 3).Select(k => { var v = g.VertexData.GetVector3(idx[i + k], 0); return F(v.X) + "," + F(v.Y) + "," + F(v.Z); })) + "]");
                        }
                        sb.Append("]");
                    }
                    sb.Append("}");
                }
            }
        sb.Append("]}");
        return sb.ToString();
    }

    static int TcMods(string gta, string outJson)
    {
        var sw = Stopwatch.StartNew();
        GTA5Keys.LoadFromPath(gta, null);
        var rm = new RpfManager();
        rm.Init(gta, _ => { }, e => { }, false, false);
        var names = new SortedDictionary<string, int>(); var files = new List<string>();
        var rx = new System.Text.RegularExpressions.Regex("<modifier\\s+name=\"([^\"]+)\"", System.Text.RegularExpressions.RegexOptions.IgnoreCase);
        foreach (var kv in rm.EntryDict)
        {
            var p = kv.Key;
            if (!(p.EndsWith(".xml") && p.Contains("timecycle"))) continue;
            string txt;
            try { txt = rm.GetFileUTF8Text(kv.Value.Path); } catch { continue; }
            if (string.IsNullOrEmpty(txt)) continue;
            int n = 0;
            foreach (System.Text.RegularExpressions.Match m in rx.Matches(txt)) { var k = m.Groups[1].Value.ToLowerInvariant(); names[k] = names.ContainsKey(k) ? names[k] + 1 : 1; n++; }
            files.Add("{\"path\":" + S(kv.Value.Path) + ",\"modifiers\":" + n + "}");
        }
        File.WriteAllText(outJson, "{\"files\":[" + string.Join(",", files) + "],\"names\":[" + string.Join(",", names.Keys.Select(S)) + "],\"hashes\":[" +
                          string.Join(",", names.Keys.Select(k => JenkHash.GenHash(k).ToString(IC))) + "]}", new UTF8Encoding(false));
        Console.WriteLine("ok tcmods files=" + files.Count + " names=" + names.Count + " in " + sw.Elapsed.TotalSeconds.ToString("0.0", IC) + " s");
        return names.Count > 0 ? 0 : 1;
    }

    static int Vydr(string gta, string outJson, IEnumerable<string> names)
    {
        GTA5Keys.LoadFromPath(gta, null);
        var cache = new GameFileCache(512L << 20, 10.0, gta, "", false, "mods");
        cache.EnableDlc = true; cache.LoadPeds = false; cache.LoadVehicles = false; cache.LoadAudio = false; cache.LoadArchetypes = true;
        cache.Init(_ => { }, e => { });
        var L = new List<string>();
        foreach (var n in names)
        {
            var h = JenkHash.GenHash(n.ToLowerInvariant());
            var e = cache.GetYdrEntry(h);
            if (e == null) { L.Add("{\"file\":" + S(n) + ",\"missing\":true}"); continue; }
            var y = cache.RpfMan.GetFile<YdrFile>(e);
            L.Add(Ydr(y.Drawable, e.Path, false));
        }
        File.WriteAllText(outJson, "{\"files\":[" + string.Join(",\n", L) + "]}", new UTF8Encoding(false));
        Console.WriteLine("ok vydr " + L.Count);
        return 0;
    }

    static int Read(string outJson, IEnumerable<string> files)
    {
        var parts = new List<string>(); int fails = 0;
        foreach (var f in files)
        {
            var ext = Path.GetExtension(f).ToLowerInvariant();
            var bytes = File.ReadAllBytes(f);
            try
            {
                if (ext == ".ytyp")
                {
                    var y = new YtypFile(); y.Load(bytes);
                    var arcs = y.AllArchetypes ?? new Archetype[0];
                    var bases = arcs.Where(a => !(a is MloArchetype)).Select(a => "{\"name\":" + S(Name(a.Hash.Hash)) + ",\"hash\":" + a.Hash.Hash + ",\"bbMin\":" + V3(a._BaseArchetypeDef.bbMin) +
                                                                                   ",\"bbMax\":" + V3(a._BaseArchetypeDef.bbMax) + ",\"flags\":" + a._BaseArchetypeDef.flags + ",\"lodDist\":" + F(a._BaseArchetypeDef.lodDist) + "}");
                    var mlos = arcs.OfType<MloArchetype>().Select(m => Mlo(m, true));
                    parts.Add("{\"kind\":\"ytyp\",\"file\":" + S(f) + ",\"archetypes\":[" + string.Join(",", bases) + "],\"mlos\":[" + string.Join(",", mlos) + "]}");
                }
                else if (ext == ".ymap") { var y = new YmapFile(); y.Load(bytes); parts.Add("{\"kind\":\"ymap\"," + Ymap(y, f).Substring(1)); }
                else if (ext == ".ybn") { var y = new YbnFile(); y.Load(bytes); parts.Add("{\"kind\":\"ybn\"," + Ybn(y, f, true).Substring(1)); }
                else if (ext == ".ydr") { var y = new YdrFile(); y.Load(bytes); parts.Add("{\"kind\":\"ydr\"," + Ydr(y.Drawable, f, true).Substring(1)); }
                else throw new Exception("no reader for " + ext);
                Console.WriteLine("ok " + Path.GetFileName(f));
            }
            catch (Exception ex) { fails++; Console.WriteLine("FAIL " + Path.GetFileName(f) + " " + (ex.InnerException ?? ex).Message); }
        }
        File.WriteAllText(outJson, "{\"files\":[" + string.Join(",\n", parts) + "]}", new UTF8Encoding(false));
        return fails == 0 ? 0 : 1;
    }

    static int Vref(string gta, string outJson, string xmlDir, int nXml, HashSet<string> extra)
    {
        try { Process.GetCurrentProcess().PriorityClass = ProcessPriorityClass.BelowNormal; } catch { }
        var sw = Stopwatch.StartNew();
        GTA5Keys.LoadFromPath(gta, null);
        var cache = new GameFileCache(512L << 20, 10.0, gta, "", false, "mods");
        cache.EnableDlc = true; cache.LoadPeds = false; cache.LoadVehicles = false; cache.LoadAudio = false; cache.LoadArchetypes = true;
        cache.Init(_ => { }, e => Console.WriteLine("[cache] " + e));
        Console.WriteLine("init " + sw.Elapsed.TotalSeconds.ToString("0.0", IC) + " s");
        Directory.CreateDirectory(xmlDir);
        var mlos = new List<string>(); var small = new List<Tuple<int, MloArchetype, YtypFile>>();
        var mloHashes = new HashSet<uint>();
        foreach (var kv in cache.YtypDict)
        {
            var y = kv.Value;
            if (y == null || y.AllArchetypes == null) continue;
            foreach (var m in y.AllArchetypes.OfType<MloArchetype>())
            {
                if (!mloHashes.Add(m.Hash.Hash)) continue;
                mlos.Add(Mlo(m, false).TrimEnd('}') + ",\"ytyp\":" + S(y.RpfFileEntry == null ? y.Name : y.RpfFileEntry.Path) + "}");
                int n = (m.entities == null ? 0 : m.entities.Length);
                int nr = m.rooms == null ? 0 : m.rooms.Length, np = m.portals == null ? 0 : m.portals.Length;
                if ((nr >= 2 && np >= 1 && n > 0) || extra.Contains(Name(m.Hash.Hash).ToLowerInvariant())) small.Add(Tuple.Create(n + 50 * nr, m, y));
            }
        }
        Console.WriteLine("mlos " + mlos.Count + " at " + sw.Elapsed.TotalSeconds.ToString("0.0", IC) + " s");
        // the ybn named like the MLO (interior collision, local space?)
        var ybns = new List<string>();
        foreach (var h in mloHashes)
        {
            var e = cache.GetYbnEntry(h);
            if (e == null) continue;
            try { var y = cache.RpfMan.GetFile<YbnFile>(e); if (y != null && y.Bounds != null) ybns.Add("{\"mlo\":" + S(Name(h)) + "," + Ybn(y, e.Path).Substring(1)); } catch { }
        }
        Console.WriteLine("ybns " + ybns.Count + " at " + sw.Elapsed.TotalSeconds.ToString("0.0", IC) + " s");
        // every CMloInstanceDef in the ymaps
        var inst = new List<string>(); var ymapOf = new Dictionary<uint, string>(); int ny = 0;
        var ymapKeep = new Dictionary<uint, YmapFile>();
        foreach (var kv in cache.YmapDict)
        {
            YmapFile y;
            try { y = cache.RpfMan.GetFile<YmapFile>(kv.Value); } catch { continue; }
            ny++;
            if (y == null || y.CMloInstanceDefs == null || y.CMloInstanceDefs.Length == 0) continue;
            var js = Ymap(y, kv.Value.Path);
            inst.Add(js);
            foreach (var m in y.CMloInstanceDefs) { var h = m.CEntityDef.archetypeName.Hash; if (!ymapOf.ContainsKey(h)) { ymapOf[h] = kv.Value.Path; ymapKeep[h] = y; } }
        }
        Console.WriteLine("ymaps " + ny + " with mlo " + inst.Count + " at " + sw.Elapsed.TotalSeconds.ToString("0.0", IC) + " s");
        // templates: smallest MLOs that are placed somewhere
        int done = 0;
        foreach (var t in small.OrderBy(t => t.Item1))
        {
            var h = t.Item2.Hash.Hash;
            bool named = extra.Contains(Name(h).ToLowerInvariant());
            if (done >= nXml && !named) continue;
            if (!ymapKeep.ContainsKey(h)) continue;
            string fn;
            var xml = MetaXml.GetXml(t.Item3, out fn);
            File.WriteAllText(Path.Combine(xmlDir, Name(h) + ".ytyp.xml"), xml, new UTF8Encoding(false));
            var ym = ymapKeep[h];
            xml = MetaXml.GetXml(ym, out fn);
            File.WriteAllText(Path.Combine(xmlDir, Name(h) + ".instance." + Path.GetFileNameWithoutExtension(ymapOf[h]) + ".ymap.xml"), xml, new UTF8Encoding(false));
            if (!named) done++;
        }
        File.WriteAllText(outJson, "{\"mlos\":[\n" + string.Join(",\n", mlos) + "],\n\"ybns\":[\n" + string.Join(",\n", ybns) + "],\n\"ymaps\":[\n" + string.Join(",\n", inst) + "]}", new UTF8Encoding(false));
        Console.WriteLine("ok vref mlos=" + mlos.Count + " ymaps=" + inst.Count + " ybns=" + ybns.Count + " xml=" + done + " in " + sw.Elapsed.TotalSeconds.ToString("0.0", IC) + " s");
        return 0;
    }

    static int Main(string[] args)
    {
        if (args.Length < 3) { Console.Error.WriteLine("usage: MapMlo <cwDir> read <out.json> <files...> | vref <gtaDir> <out.json> <xmlDir> <nXml> [names...]"); return 2; }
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
        try
        {
            if (args[1] == "read") return Read(args[2], args.Skip(3));
            if (args[1] == "tcmods") return TcMods(args[2], args[3]);
            if (args[1] == "vydr") return Vydr(args[2], args[3], args.Skip(4));
            if (args[1] == "vref") return Vref(args[2], args[3], args[4], int.Parse(args[5]), new HashSet<string>(args.Skip(6).Select(x => x.ToLowerInvariant())));
        }
        catch (Exception ex) { Console.WriteLine("FAIL " + (ex.InnerException ?? ex).ToString()); return 1; }
        Console.Error.WriteLine("unknown command " + args[1]);
        return 2;
    }
}
