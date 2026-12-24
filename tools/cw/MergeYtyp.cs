using System;
using System.Collections.Generic;
using System.IO;
using CodeWalker.GameFiles;

class MergeYtyp {
    static int Main(string[] args) {
        if (args.Length < 2) { Console.WriteLine("usage: MergeYtyp <streamDir> <outFile> [mergedName]"); return 1; }
        string streamDir = args[0];
        string outFile = args[1];
        string mergedName = args.Length > 2 ? args[2] : "myserver_props_merged";

        var files = new List<string>(Directory.GetFiles(streamDir, "*.ytyp", SearchOption.AllDirectories));
        files.Sort(StringComparer.OrdinalIgnoreCase);
        Console.WriteLine("found " + files.Count + " ytyp files under " + streamDir);
        if (files.Count == 0) return 1;

        // ---- round-trip self-test on first file: Load -> Save -> Load must preserve archetype count ----
        {
            var b = File.ReadAllBytes(files[0]);
            var y1 = new YtypFile(); y1.Load(b);
            int c1 = y1.AllArchetypes == null ? 0 : y1.AllArchetypes.Length;
            byte[] sb;
            try { sb = y1.Save(); }
            catch (Exception e) { Console.WriteLine("ROUND-TRIP Save() threw: " + e); return 2; }
            var y2 = new YtypFile(); y2.Load(sb);
            int c2 = y2.AllArchetypes == null ? 0 : y2.AllArchetypes.Length;
            Console.WriteLine("round-trip [" + Path.GetFileName(files[0]) + "]: load=" + c1 + " save->reload=" + c2 + (c1 == c2 && c1 > 0 ? "  OK" : "  *** MISMATCH ***"));
            if (c1 != c2 || c1 == 0) { Console.WriteLine("ABORT: round-trip failed — CodeWalker Save() not reliable here."); return 2; }
        }

        // ---- merge: first file is the base (keeps real CMapTypes/Meta scaffolding) ----
        YtypFile merged = null;
        var seen = new HashSet<uint>();
        int total = 0, dups = 0, empty = 0, loadfail = 0;
        var dupNames = new List<string>();

        foreach (var f in files) {
            YtypFile y = new YtypFile();
            try { y.Load(File.ReadAllBytes(f)); }
            catch (Exception e) { loadfail++; Console.WriteLine("  LOAD FAIL " + Path.GetFileName(f) + " :: " + e.Message); continue; }
            var arr = y.AllArchetypes;
            if (arr == null || arr.Length == 0) { empty++; continue; }

            if (merged == null) {
                merged = y;
                foreach (var a in arr) { total++; if (!seen.Add((uint)a.Hash)) { dups++; } }
                continue;
            }
            foreach (var a in arr) {
                total++;
                uint h = (uint)a.Hash;
                if (!seen.Add(h)) { dups++; if (dupNames.Count < 30) dupNames.Add((a.Name ?? h.ToString("X8"))); continue; }
                merged.AddArchetype(a);
            }
        }
        if (merged == null) { Console.WriteLine("ABORT: no archetypes loaded"); return 3; }
        try { merged.NameHash = JenkHash.GenHash(mergedName); } catch {}

        Console.WriteLine("archetypes: seen=" + total + "  unique=" + seen.Count + "  duplicatesDropped=" + dups + "  emptyFiles=" + empty + "  loadFail=" + loadfail);
        if (dupNames.Count > 0) Console.WriteLine("dup examples: " + string.Join(", ", dupNames));

        // ---- save + verify by reloading ----
        byte[] outBytes;
        try { outBytes = merged.Save(); }
        catch (Exception e) { Console.WriteLine("ABORT: merged Save() threw: " + e); return 4; }

        var verify = new YtypFile(); verify.Load(outBytes);
        int vc = verify.AllArchetypes == null ? 0 : verify.AllArchetypes.Length;
        var vset = new HashSet<uint>();
        if (verify.AllArchetypes != null) foreach (var a in verify.AllArchetypes) vset.Add((uint)a.Hash);
        int missing = 0; foreach (var h in seen) if (!vset.Contains(h)) missing++;

        Console.WriteLine("merged: " + outBytes.Length + " bytes  reloadArchetypes=" + vc + "  expected=" + seen.Count + "  missingHashes=" + missing);
        if (vc != seen.Count || missing != 0) { Console.WriteLine("ABORT: verify mismatch — NOT writing output."); return 5; }

        File.WriteAllBytes(outFile, outBytes);
        Console.WriteLine("WROTE " + outFile + "  (" + (outBytes.Length / 1024) + " KB)  name=" + mergedName + " hash=" + JenkHash.GenHash(mergedName).ToString("X8"));
        return 0;
    }
}
