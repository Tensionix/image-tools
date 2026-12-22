using System;
using System.Collections.Generic;
using System.Text.Json;
using Avalonia.Controls.Shapes;
using Avalonia.Media;

namespace AudionImageTools;

/// <summary>The shared Hairline catalogue is embedded so the window needs no external files.</summary>
public static partial class Icons
{
    static readonly JsonElement Pack = Load();
    static readonly Dictionary<(string, int), Geometry> Made = new();

    static JsonElement Load()
    {
        using var stream = typeof(Icons).Assembly.GetManifestResourceStream("AudionImageTools.Hairline")
            ?? throw new InvalidOperationException("Missing Hairline icon resource");
        using var document = JsonDocument.Parse(stream);
        return document.RootElement.Clone();
    }

    internal static IEnumerable<string> Names
    {
        get { foreach (var item in Pack.GetProperty("mapping").EnumerateObject()) yield return item.Name; }
    }

    public static bool Has(string name) => Pack.GetProperty("mapping").TryGetProperty(name, out _);

    public static Geometry? Glyph(string name, int size = 16)
    {
        if (Made.TryGetValue((name, size), out var geometry)) return geometry;
        if (!Pack.GetProperty("mapping").TryGetProperty(name, out var key)) return null;
        var svg = Pack.GetProperty("artwork").GetProperty(key.GetString()!).GetProperty(size.ToString()).GetString()!;
        geometry = Outline(svg);
        geometry.Transform = new ScaleTransform(10.0 / size, 10.0 / size);
        return Made[(name, size)] = geometry;
    }

    public static Path Sign(string name, bool compact = false)
    {
        var sign = new Path { Classes = { "icon" } };
        if (compact) sign.Classes.Add("compact");
        sign.Data = Glyph(name);
        return sign;
    }
}
