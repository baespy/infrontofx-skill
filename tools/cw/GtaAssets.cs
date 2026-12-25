// Read-only access to the installed GTA V archives, from PedBounds widened to every x64*.rpf.
//   GtaAssets.exe find <regex> [max]          lists matching archive entries (path, size), newest copy last
//   GtaAssets.exe extract <regex> <outDir>    extracts matches; .ycd/.yft/.ydd/.ydr/.ytd also as CodeWalker XML (<name>.<ext>.xml)
// The game path is IVPath in %LOCALAPPDATA%\FiveM\FiveM.app\CitizenFX.ini. Runs at Idle priority, writes only to outDir.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;
using CodeWalker.GameFiles;

class GtaAssets
{
    static string IvPath()
    {
        var set = Environment.GetEnvironmentVariable("INF_GTA_DIR");
        if (!string.IsNullOrEmpty(set)) return set;
        var ini = Path.Combine(Environment.GetEnvironmentVariable("LOCALAPPDATA"), "FiveM", "FiveM.app", "CitizenFX.ini");
        foreach (var l in File.ReadAllLines(ini))
            if (l.StartsWith("IVPath=", StringComparison.OrdinalIgnoreCase)) return l.Substring(7).Trim();
        throw new Exception("IVPath not in " + ini);
    }

    static IEnumerable<string> Tops(string gta)
    {
        foreach (var f in Directory.GetFiles(gta, "*.rpf").OrderBy(x => x, StringComparer.OrdinalIgnoreCase))
            yield return Path.GetFileName(f);
        foreach (var u in new[] { "update.rpf", "update2.rpf" })
            if (File.Exists(Path.Combine(gta, "update", u))) yield return Path.Combine("update", u);
        var dlc = Path.Combine(gta, "update", "x64", "dlcpacks");
        if (Directory.Exists(dlc))
            foreach (var d in Directory.GetDirectories(dlc).OrderBy(x => x, StringComparer.OrdinalIgnoreCase))
                if (File.Exists(Path.Combine(d, "dlc.rpf"))) yield return Path.Combine("update", "x64", "dlcpacks", Path.GetFileName(d), "dlc.rpf");
    }

    static IEnumerable<Tuple<RpfFile, RpfFileEntry>> Scan(string gta, Regex re)
    {
        foreach (var arc in Tops(gta))
        {
            var r0 = new RpfFile(Path.Combine(gta, arc), arc);
            try { r0.ScanStructure(s => { }, s => { }); } catch (Exception ex) { Console.WriteLine("SCANERR " + arc + " " + ex.Message); continue; }
            var stack = new Stack<RpfFile>(); stack.Push(r0);
            while (stack.Count > 0)
            {
                var r1 = stack.Pop();
                foreach (var e in r1.AllEntries)
                {
                    var fe = e as RpfFileEntry;
                    if (fe != null && re.IsMatch(e.Path)) yield return Tuple.Create(r1, fe);
                }
                if (r1.Children != null) foreach (var c in r1.Children) stack.Push(c);
            }
        }
    }

    static string ToXml(RpfFileEntry e, byte[] data, string outDir)
    {
        var ext = Path.GetExtension(e.NameLower);
        switch (ext)
        {
            case ".ycd": { var f = new YcdFile(); f.Load(data, e); return YcdXml.GetXml(f); }
            case ".yft": { var f = new YftFile(); f.Load(data, e); return YftXml.GetXml(f, outDir); }
            case ".ydd": { var f = new YddFile(); f.Load(data, e); return YddXml.GetXml(f, outDir); }
            case ".yed": { var f = new YedFile(); f.Load(data, e); return YedXml.GetXml(f); }
            case ".ydr": { var f = new YdrFile(); f.Load(data, e); return YdrXml.GetXml(f, outDir); }
            case ".ytd": { var f = new YtdFile(); f.Load(data, e); return YtdXml.GetXml(f, outDir); }  // textures as .dds beside the xml
            case ".ytyp": case ".ymt": case ".ymap": case ".ymf": { string fn; return MetaXml.GetXml(e, data, out fn); }
        }
        return null;
    }

    static int Main(string[] args)
    {
        Process.GetCurrentProcess().PriorityClass = ProcessPriorityClass.Idle;
        if (args.Length < 2) { Console.WriteLine("usage: find <regex> [max] | extract <regex> <outDir>"); return 2; }
        var gta = IvPath();
        try { GTA5Keys.LoadFromPath(gta, null); }
        catch (Exception) { GTA5Keys.Generate(File.ReadAllBytes(Path.Combine(gta, "GTA5.exe")), s => { }); }
        var re = new Regex(args[1], RegexOptions.IgnoreCase);
        if (args[0] == "find")
        {
            int max = args.Length > 2 ? int.Parse(args[2]) : 200, n = 0;
            foreach (var t in Scan(gta, re))
            {
                Console.WriteLine(t.Item2.Path + " " + t.Item2.GetFileSize());
                if (++n >= max) break;
            }
            Console.WriteLine("FOUND " + n);
            return 0;
        }
        if (args[0] == "extract" && args.Length > 2)
        {
            var outDir = args[2];
            Directory.CreateDirectory(outDir);
            int n = 0;
            foreach (var t in Scan(gta, re))
            {
                var data = t.Item1.ExtractFile(t.Item2);
                if (data == null) { Console.WriteLine("EMPTY " + t.Item2.Path); continue; }
                var name = t.Item2.Name;
                File.WriteAllBytes(Path.Combine(outDir, name), data);
                string xml = null;
                try { xml = ToXml(t.Item2, data, outDir); } catch (Exception ex) { Console.WriteLine("XMLERR " + t.Item2.Path + " " + ex.Message); }
                if (xml != null) File.WriteAllText(Path.Combine(outDir, name + ".xml"), xml, new UTF8Encoding(false));
                Console.WriteLine("EXTRACT " + t.Item2.Path + " " + data.Length + (xml != null ? " xml" : ""));
                n++;
            }
            Console.WriteLine("EXTRACTED " + n);
            return 0;
        }
        Console.WriteLine("unknown mode " + args[0]);
        return 2;
    }
}
