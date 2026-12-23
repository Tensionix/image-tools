using System;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.Json;
using ACadSharp;
using ACadSharp.Entities;
using ACadSharp.IO;

namespace AudionImageTools.Core;

// A separate process keeps large DWG object graphs out of the desktop window.
// The engine owns selection, validation, job lifetime and publication.
internal static class CadReader
{
    static string Viewer()
    {
        string path = Settings.Load().TrueViewExecutable.Trim().Trim('"');
        if (path.Length == 0)
        {
            path = Path.Combine(Directory.GetParent(Paths.Root)?.FullName ?? Paths.Root,
                "Autodesk DWG TrueView 2025", "DWGTrueView.exe");
            if (!File.Exists(path)) return TrueView.FindInstalled().FirstOrDefault()?.Path ?? "";
        }
        if (!Path.IsPathFullyQualified(path) || path.StartsWith(@"\\", StringComparison.Ordinal)
            || !(Path.GetFileName(path).Equals("dwgviewr.exe", StringComparison.OrdinalIgnoreCase)
            || Path.GetFileName(path).Equals("DWGTrueView.exe", StringComparison.OrdinalIgnoreCase))) return "";
        return TrueView.ReadVersion(path) is { Length: > 0 } ? Path.GetFullPath(path) : "";
    }

    public static int Run(string[] args)
    {
        if (args.Length != 3 || !args[2].EndsWith(".json", StringComparison.OrdinalIgnoreCase)) return 2;
        try
        {
            Encoding.RegisterProvider(CodePagesEncodingProvider.Instance);
            using var output = new FileStream(args[2], FileMode.CreateNew, FileAccess.Write);
            if (args[1] == "--start")
            {
                string viewer = Viewer();
                if (viewer.Length > 0)
                {
                    using var file = new FileStream(Path.ChangeExtension(args[2], ".dwg"), FileMode.CreateNew);
                    DwgWriter.Write(file, new CadDocument(ACadVersion.AC1027));
                }
                JsonSerializer.Serialize(output, new { viewer });
                return 0;
            }
            if (!args[1].EndsWith(".dwg", StringComparison.OrdinalIgnoreCase)) return 2;
            var doc = DwgReader.Read(args[1]);
            var layouts = doc.Layouts.Where(l => l.IsPaperSpace).OrderBy(l => l.TabOrder).Select(l =>
            {
                var es = l.AssociatedBlock.Entities;
                var inserts = es.OfType<Insert>().Select(e => e.Block?.Name ?? "").Distinct().ToArray();
                var layers = es.Where(e => e is LwPolyline or Line or Insert).Select(e => e.Layer.Name).Distinct();
                return new {
                    name = l.Name, width = l.PaperWidth, height = l.PaperHeight,
                    viewport = es.OfType<Viewport>().Any(v => !v.RepresentsPaper),
                    text = es.Any(e => e is MText or TextEntity),
                    layers, inserts,
                    rectangles = es.OfType<LwPolyline>().Where(e => e.Vertices.Count >= 4 && e.Vertices.Count <= 8)
                        .Select(e => new {
                            width = e.Vertices.Max(v => v.Location.X) - e.Vertices.Min(v => v.Location.X),
                            height = e.Vertices.Max(v => v.Location.Y) - e.Vertices.Min(v => v.Location.Y)
                        }).Take(500)
                };
            });
            var refs = doc.ModelSpace.Entities.OfType<Insert>()
                .Where(i => i.Block != null && !i.Block.IsUnloaded && i.Layer.PlotFlag && i.Layer.IsOn)
                .Select(i => i.Block.BlockEntity?.XRefPath).Where(p => !string.IsNullOrWhiteSpace(p))
                .Concat(doc.ImageDefinitions.Select(i => i.FileName)).Distinct();
            JsonSerializer.Serialize(output, new { layouts, refs });
            return 0;
        }
        catch (Exception e)
        {
            Console.Error.WriteLine(e.Message);
            return 1;
        }
    }
}
