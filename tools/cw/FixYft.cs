using System;
using System.IO;
using CodeWalker.GameFiles;

class FixYft {
    static int Main(string[] a) {
        if (a.Length < 3) { Console.WriteLine("usage: FixYft <in.yft> <out.yft> <tmpDir>"); return 1; }
        string inPath = a[0], outPath = a[1], tmp = a[2];
        Directory.CreateDirectory(tmp);
        var y = new YftFile();
        y.Load(File.ReadAllBytes(inPath));
        bool hadFrag = y.Fragment != null;
        string xml;
        try { xml = YftXml.GetXml(y, tmp); }
        catch (Exception e) { Console.WriteLine("GetXml FAILED: " + e.Message); return 2; }
        YftFile y2;
        try { y2 = XmlYft.GetYft(xml, tmp); }               // <-- import rebuilds bounds/octants
        catch (Exception e) { Console.WriteLine("GetYft FAILED: " + e.Message); return 3; }
        byte[] bytes;
        try { bytes = y2.Save(); }
        catch (Exception e) { Console.WriteLine("Save FAILED: " + e.Message); return 4; }
        var v = new YftFile();
        try { v.Load(bytes); }
        catch (Exception e) { Console.WriteLine("RELOAD FAILED: " + e.Message); return 5; }
        Console.WriteLine("in=" + new FileInfo(inPath).Length + " out=" + bytes.Length +
            " inFrag=" + hadFrag + " outFrag=" + (y2.Fragment != null) + " reloadFrag=" + (v.Fragment != null));
        if (hadFrag && v.Fragment == null) { Console.WriteLine("ABORT: fragment lost in round-trip - NOT writing"); return 6; }
        File.WriteAllBytes(outPath, bytes);
        Console.WriteLine("WROTE " + outPath + " (" + (bytes.Length / 1024) + " KB)");
        return 0;
    }
}
