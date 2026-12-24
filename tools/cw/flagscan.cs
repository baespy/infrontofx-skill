// flagscan <cwDir> <root> > csv   read-only: embedded collision of every .ydr/.yft/.ydd-less model under root: path,kind,parts,parts with type flags 0,raw pointer state
using System; using System.IO; using System.Linq; using System.Reflection; using CodeWalker.GameFiles;
static class P {
  static int Main(string[] a) { var cw = Path.GetFullPath(a[0]);
    AppDomain.CurrentDomain.AssemblyResolve += (s, e) => { var p = Path.Combine(cw, new AssemblyName(e.Name).Name + ".dll"); return File.Exists(p) ? Assembly.LoadFrom(p) : null; };
    return Run(a); }
  static int Run(string[] a) {
    Console.WriteLine("path,bound,parts,zero,flags_array,size");
    foreach (var f in Directory.GetFiles(a[1], "*.ydr", SearchOption.AllDirectories)) { var rel = f.Substring(a[1].Length).TrimStart('\\', '/').Replace('\\', '/');
      try { var y = new YdrFile(); RpfFile.LoadResourceFile(y, File.ReadAllBytes(f), 165); var b = y.Drawable.Bound;
        if (b == null) { Console.WriteLine(rel + ",none,0,0,,"); continue; }
        var d = b.BoxMax - b.BoxMin; var sz = string.Format(System.Globalization.CultureInfo.InvariantCulture, "{0:0.0}x{1:0.0}x{2:0.0}", d.X, d.Y, d.Z);
        var c = b as BoundComposite; if (c == null) { Console.WriteLine(rel + "," + b.Type + ",1,0,single," + sz); continue; }
        int n = c.Children.data_items.Length; var fl = c.ChildrenFlags1; int z = fl == null ? n : fl.Count(x => (uint)x.Flags1 == 0);
        Console.WriteLine(rel + ",Composite," + n + "," + z + "," + (fl == null ? "null" : "present") + "," + sz);
      } catch (Exception ex) { Console.WriteLine(rel + ",UNREADABLE " + ex.GetType().Name + ",0,0,,"); } }
    return 0; } }
