using System;
using System.IO;
using CodeWalker.GameFiles;
class L {
  static int Main(string[] a) {
    var y = new YtypFile();
    y.Load(File.ReadAllBytes(a[0]));
    var arr = y.AllArchetypes;
    Console.WriteLine("count=" + (arr==null?0:arr.Length));
    if (arr==null) return 0;
    foreach (var x in arr) {
      Console.WriteLine((x.Name ?? "?") + "\t" + ((uint)x.Hash).ToString("X8") + "\t" + x.GetType().Name);
    }
    return 0;
  }
}
