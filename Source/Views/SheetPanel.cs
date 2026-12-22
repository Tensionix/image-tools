using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text.Json;
using Avalonia;
using Avalonia.Automation;
using Avalonia.Controls;
using Avalonia.Layout;
using Avalonia.Media;
using AudionImageTools.Core;

namespace AudionImageTools.Views;

/// <summary>Read-only PDF print preview for the current page.</summary>
public sealed class SheetPanel : Border
{
    sealed class Sheet
    {
        public string File { get; set; } = "";
        public int Page { get; set; }
        public string Issue { get; set; } = "";
        public double WidthMm { get; set; }
        public double HeightMm { get; set; }
        public double Ppi { get; set; }
        public bool Protected { get; set; }
        public double MinFactor { get; set; }
        public double MaxFactor { get; set; }
    }

    sealed class Snapshot
    {
        public List<Sheet> Sheets { get; set; } = new();
        public bool Truncated { get; set; }
    }

    readonly TextBlock _title = Line("cardtitle"), _file = Line("note"), _size = Line("sheetvalue");
    readonly TextBlock _print = Line("sheetvalue"), _warning = Line("note");
    readonly Border _badge;
    readonly Button _prev, _next;
    readonly Border _notice;
    Snapshot _snapshot = new();
    string? _source;
    int _at, _request, _dpi;

    static TextBlock Line(string style) => new() { Classes = { style }, TextWrapping = TextWrapping.Wrap,
        VerticalAlignment = VerticalAlignment.Center };

    public SheetPanel(string warning)
    {
        Classes.Add("card");
        Padding = new Thickness(12, 10);
        Button Tool(string icon, string id, string tip, Action act)
        {
            var button = new Button { Classes = { "tool" }, Content = Icons.Sign(icon) };
            AutomationProperties.SetAutomationId(button, id);
            ToolTip.SetTip(button, tip);
            button.Click += (_, _) => act();
            return button;
        }
        _prev = Tool("chevron-left", "sheet_back", Lang.T("Предыдущий лист"), () => Step(-1));
        _next = Tool("chevron-right", "sheet_next", Lang.T("Следующий лист"), () => Step(1));
        var refresh = Tool("refresh-cw", "sheet_refresh", Lang.T("Обновить размеры листов"), () => Read(_source ?? "", true));
        _badge = new Border { Classes = { "effect", "resize" }, VerticalAlignment = VerticalAlignment.Center,
            Child = new TextBlock { Text = warning } };
        AutomationProperties.SetAutomationId(_badge, "sheet_scale_warning");
        var head = new WrapPanel { ItemSpacing = 7, LineSpacing = 4, Children = { _title, _prev, _next, refresh, _badge } };
        AutomationProperties.SetAutomationId(_size, "sheet_dimensions");
        AutomationProperties.SetAutomationId(_print, "sheet_print");
        _notice = new Border { Classes = { "effect", "resize" }, Child = _warning, Padding = new Thickness(9, 6) };
        Child = new StackPanel { Spacing = 7, Children = { head, _file, _size, _print, _notice } };
    }

    void Step(int by)
    {
        if (_at + by < 0 || _at + by >= _snapshot.Sheets.Count) return;
        _at += by;
        Paint();
    }

    public void SetDpi(string value, double? min, double? max)
    {
        _dpi = int.TryParse(value, out var n) && n >= (min ?? 1) && n <= (max ?? 2400) ? n : 0;
        Paint();
    }

    public async void Read(string source, bool force = false)
    {
        if (!force && _source == source) return;
        _source = source;
        var request = ++_request;
        _snapshot = new();
        _at = 0;
        _file.Text = Lang.T("Читаем размеры листов…");
        Paint();
        var reply = await Door.Call(new[] { "pdf-sheets", "--source", source });
        if (request != _request) return;
        try
        {
            if (reply.Ok)
                _snapshot = JsonSerializer.Deserialize<Snapshot>(reply.Out, new JsonSerializerOptions
                    { PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower }) ?? new();
            _file.Text = reply.Ok ? Lang.T("В источнике нет PDF.") : Lang.T("Не удалось прочитать PDF.");
        }
        catch (JsonException) { _file.Text = Lang.T("Не удалось прочитать PDF."); }
        Paint();
    }

    static string Number(double n, string format = "#,0.##") =>
        n.ToString(format, CultureInfo.GetCultureInfo(Lang.Code == "ru" ? "ru-RU" : "en-US"));

    void Paint()
    {
        int count = _snapshot.Sheets.Count;
        _title.Text = Lang.T("РАЗМЕР ЛИСТА") + (count > 1 ? $"   {_at + 1} / {count}" + (_snapshot.Truncated ? "+" : "") : "");
        _prev.IsVisible = _next.IsVisible = count > 1;
        _prev.IsEnabled = _at > 0;
        _next.IsEnabled = _at + 1 < count;
        _size.IsVisible = _print.IsVisible = _badge.IsVisible = _notice.IsVisible = false;
        if (count == 0) return;
        var s = _snapshot.Sheets[_at];
        _file.Text = s.File + (s.Page > 0 ? Lang.F("  ·  Лист {0}", s.Page) : "");
        void Note(string line) { _warning.Text = line; _notice.IsVisible = true; }
        if (s.Issue != "") { Note(Lang.T("Предпросмотр недоступен. Проверь PDF и ограничения документа.")); return; }
        string Mm(double k) => Lang.F("{0} × {1} мм", Number(s.WidthMm * k, "#,0.0"), Number(s.HeightMm * k, "#,0.0"));
        _size.IsVisible = true;
        _size.Text = Lang.F("До  {0}", Mm(1));
        if (s.Ppi <= 0) { Note(Lang.T("На листе нет растров. Размер не изменится.")); return; }
        if (_dpi == 0) { Note(Lang.T("Укажи допустимое значение DPI.")); return; }
        double k = s.Ppi / _dpi;
        if (k != 1 && (s.Protected || k < s.MinFactor || k > s.MaxFactor))
        {
            Note(s.Protected ? Lang.T("Изменение заблокировано из-за аннотаций или геопривязки.") :
                Lang.T("Размер листа выходит за допустимые пределы PDF."));
            return;
        }
        _size.Text += Lang.F("   →   После  {0}", Mm(k));
        _print.IsVisible = true;
        _print.Text = $"{Number(s.Ppi)} → {_dpi} DPI";
        _badge.IsVisible = k != 1;
    }
}
