using System;
using System.Collections.Generic;
using System.Xml.Linq;
using Avalonia;
using Avalonia.Media;

namespace AudionImageTools;

public static partial class Icons
{
    // The bundled Outline subset consists of round strokes, filled details, and white
    // masks with black cutouts. Resolve these once into a single theme-coloured fill.
    static Geometry Outline(string svg)
    {
        var root = XElement.Parse(svg);
        var masks = new Dictionary<string, Geometry>();
        var width = (double)root.Attribute("stroke-width")!;
        return Merge(root);

        static Geometry Circle(XElement element)
        {
            double r = (double)element.Attribute("r")!;
            return new EllipseGeometry(new Rect((double)element.Attribute("cx")! - r,
                (double)element.Attribute("cy")! - r, 2*r, 2*r));
        }

        Geometry Merge(XElement layer)
        {
            Geometry? result = null;
            foreach (var part in layer.Elements())
            {
                var kind = part.Name.LocalName;
                if (kind == "mask")
                {
                    masks.Add((string)part.Attribute("id")!, Merge(part));
                    continue;
                }
                if (kind == "rect") continue; // Full white base of a mask.
                Geometry shape;
                if (kind == "g")
                {
                    var mask = (string)part.Attribute("mask")!;
                    shape = new CombinedGeometry(GeometryCombineMode.Exclude, Merge(part), masks[mask[5..^1]]);
                }
                else
                {
                    var path = kind switch
                    {
                        "circle" => Circle(part),
                        "path" => Geometry.Parse((string)part.Attribute("d")!),
                        _ => throw new InvalidOperationException(kind)
                    };
                    var fill = (string?)part.Attribute("fill") is "currentColor" or "#000";
                    var stroke = (string?)part.Attribute("stroke") ?? (string?)layer.Attribute("stroke");
                    if (stroke == "none") shape = path;
                    else
                    {
                        var pen = new Pen(Brushes.Black, (double?)part.Attribute("stroke-width") ?? width,
                            null, PenLineCap.Round, PenLineJoin.Round);
                        var ink = path.GetWidenedGeometry(pen);
                        shape = fill ? new CombinedGeometry(GeometryCombineMode.Union, path, ink) : ink;
                    }
                }
                result = result == null ? shape : new CombinedGeometry(GeometryCombineMode.Union, result, shape);
            }
            return result ?? throw new InvalidOperationException("Empty Hairline geometry");
        }
    }
}
