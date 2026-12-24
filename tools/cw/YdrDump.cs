using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;

class YdrDump
{
    const BindingFlags PF = BindingFlags.Public | BindingFlags.Instance;

    static object Member(object o, string name)
    {
        if (o == null) return null;
        var t = o.GetType();
        var p = t.GetProperty(name, PF);
        if (p != null) return p.GetValue(o, null);
        var f = t.GetField(name, PF);
        if (f != null) return f.GetValue(o);
        return null;
    }

    static IEnumerable<object> Items(object arr)
    {
        if (arr == null) yield break;
        var data = Member(arr, "data_items") as IEnumerable;
        if (data == null) data = arr as IEnumerable;
        if (data == null) yield break;
        foreach (var x in data) if (x != null) yield return x;
    }

    static string Str(object o) { return o == null ? "" : o.ToString(); }

    static int Main(string[] args)
    {
        if (args.Length < 1) { Console.WriteLine("YdrDump <in.ydr>"); return 2; }
        if (!File.Exists(args[0])) { Console.WriteLine("NOFILE " + args[0]); return 2; }

        var asm = Assembly.LoadFrom(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "CodeWalker.Core.dll"));
        var ydrType = asm.GetType("CodeWalker.GameFiles.YdrFile");
        if (ydrType == null) { Console.WriteLine("NOTYPE CodeWalker.GameFiles.YdrFile"); return 3; }

        var ydr = Activator.CreateInstance(ydrType);
        var load = ydrType.GetMethod("Load", new Type[] { typeof(byte[]) });
        if (load == null) { Console.WriteLine("NOLOAD"); return 3; }
        load.Invoke(ydr, new object[] { File.ReadAllBytes(args[0]) });

        var drawable = Member(ydr, "Drawable");
        if (drawable == null) { Console.WriteLine("NODRAWABLE"); return 3; }
        Console.WriteLine("FILE " + Path.GetFileName(args[0]) + " " + new FileInfo(args[0]).Length + " bytes");

        var sg = Member(drawable, "ShaderGroup");
        if (sg == null) { Console.WriteLine("NOSHADERGROUP"); return 3; }

        var shaders = Items(Member(sg, "Shaders")).ToList();
        Console.WriteLine("SHADERS " + shaders.Count);
        foreach (var s in shaders.Select(s => Str(Member(s, "Name")) + "|" + Str(Member(s, "FileName"))).OrderBy(x => x))
            Console.WriteLine("  SH " + s);

        var td = Member(sg, "TextureDictionary");
        var texs = Items(Member(td, "Textures")).ToList();
        Console.WriteLine("EMBEDDED_TEXTURES " + texs.Count);
        foreach (var line in texs.Select(x =>
                 Str(Member(x, "Name")) + " " + Str(Member(x, "Width")) + "x" + Str(Member(x, "Height")) +
                 " fmt=" + Str(Member(x, "Format")) + " mips=" + Str(Member(x, "Levels"))).OrderBy(x => x))
            Console.WriteLine("  TX " + line);

        var refs = new SortedSet<string>();
        foreach (var s in shaders)
            foreach (var p in Items(Member(Member(s, "ParametersList"), "Parameters")))
            {
                var d = Member(p, "Data");
                var n = Member(d, "Name");
                if (n != null) refs.Add(Str(n));
            }
        Console.WriteLine("REFERENCED_TEXTURES " + refs.Count);
        foreach (var r in refs) Console.WriteLine("  RT " + r);

        int geoms = 0, verts = 0;
        foreach (var mprop in new[] { "DrawableModelsHigh", "DrawableModelsMedium", "DrawableModelsLow", "DrawableModelsVeryLow" })
            foreach (var m in Items(Member(drawable, mprop)))
                foreach (var g in Items(Member(m, "Geometries")))
                {
                    geoms++;
                    var vb = Member(g, "VertexBuffer");
                    var vc = Member(vb, "VertexCount");
                    int n; if (vc != null && int.TryParse(Str(vc), out n)) verts += n;
                }
        Console.WriteLine("GEOMETRIES " + geoms + " VERTICES " + verts);
        return 0;
    }
}
