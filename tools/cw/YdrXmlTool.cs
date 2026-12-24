// YdrXmlTool: CodeWalker round trip for one drawable, so a vanilla ydr can be edited as XML (MapKit does ymap/ybn/ytyp only).
//   YdrXmlTool <cwDir> toxml <in.ydr> <out.ydr.xml>   |   YdrXmlTool <cwDir> toydr <in.ydr.xml> <out.ydr>
using System;
using System.IO;
using System.Reflection;
using System.Runtime.CompilerServices;
using CodeWalker.GameFiles;
class YdrXmlTool
{
    static int Main(string[] a)
    {
        var cw = Path.GetFullPath(a[0]);
        AppDomain.CurrentDomain.AssemblyResolve += (s, e) => { var p = Path.Combine(cw, new AssemblyName(e.Name).Name + ".dll"); return File.Exists(p) ? Assembly.LoadFrom(p) : null; };
        System.Threading.Thread.CurrentThread.CurrentCulture = System.Globalization.CultureInfo.InvariantCulture;
        try { Run(a); return 0; } catch (Exception ex) { Console.WriteLine("FAIL " + ex); return 1; }
    }
    [MethodImpl(MethodImplOptions.NoInlining)]
    static void Run(string[] a)
    {
        if (a[1] == "toxml")
        {
            var ydr = new YdrFile(); RpfFile.LoadResourceFile(ydr, File.ReadAllBytes(a[2]), 165);
            File.WriteAllText(a[3], YdrXml.GetXml(ydr, Path.GetDirectoryName(Path.GetFullPath(a[3]))));
        }
        else
        {
            var ydr = XmlYdr.GetYdr(File.ReadAllText(a[2]), Path.GetDirectoryName(Path.GetFullPath(a[2])));
            var data = ydr.Save(); File.WriteAllBytes(a[3], data); Console.WriteLine(a[3] + " " + data.Length + " bytes");
        }
    }
}
