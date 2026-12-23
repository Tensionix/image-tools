using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Avalonia;
using Avalonia.Automation;
using Avalonia.Controls;
using Avalonia.Layout;
using Avalonia.Media;
using AudionImageTools.Core;

namespace AudionImageTools.Views;

public sealed partial class Form
{
    public Func<string> SourcePath { get; set; } = () => "";
    public Action? RefreshPen { get; private set; }

    Control ExportSettings(Field pen, Field flags)
    {
        var badgeText = new TextBlock { TextWrapping = TextWrapping.Wrap };
        var badge = new Border { Classes = { "effect", "keep" }, Child = badgeText,
            HorizontalAlignment = HorizontalAlignment.Left };
        AutomationProperties.SetAutomationId(badge, "pen_badge");
        ToolTip.SetTip(badge, pen.Tip);
        var badges = new WrapPanel { ItemSpacing = 7, LineSpacing = 4, Children = { badge } };
        if (_values.Find("fgis_check") is Field fgis)
        {
            var limit = new Border { Classes = { "effect", "change" },
                Child = new TextBlock { Text = Lang.T("ФГИС ТП · 200 МБ · 300 DPI") } };
            AutomationProperties.SetAutomationId(limit, "fgis_badge");
            ToolTip.SetTip(limit, fgis.Tip);
            Watch(fgis, () => limit.IsVisible = _values.IsOn(fgis));
            badges.Children.Add(limit);
        }
        var processBox = new StackPanel { Orientation = Orientation.Horizontal, Spacing = 6, VerticalAlignment = VerticalAlignment.Center };
        if (_values.Find("mapinfo_processes") is Field count)
        {
            var spinner = new NumericUpDown
            {
                Minimum = (decimal)(count.Min ?? 1), Maximum = (decimal)(count.Max ?? 8),
                Increment = 1, FormatString = "0", Width = 118, MinHeight = 32, Height = 32,
                Padding = new Thickness(0), VerticalContentAlignment = VerticalAlignment.Center,
                HorizontalContentAlignment = HorizontalAlignment.Center,
                ClipValueToMinMax = true, ShowButtonSpinner = true
            };
            AutomationProperties.SetAutomationId(spinner, "field_mapinfo_processes");
            AutomationProperties.SetName(spinner, count.Name);
            ToolTip.SetTip(processBox, count.Tip);
            ToolTip.SetTip(spinner, count.Tip);
            Watch(count, () =>
            {
                if (int.TryParse(_values.Get(count), out int n) && spinner.Value != n) spinner.Value = n;
            });
            spinner.ValueChanged += (_, _) =>
            {
                if (spinner.Value is not decimal value) return;
                int n = (int)Math.Clamp(decimal.Round(value), spinner.Minimum, spinner.Maximum);
                if (value != n) spinner.Value = n;
                if (_values.Get(count) != n.ToString()) _values.Set(count, n.ToString());
            };
            spinner.LostFocus += (_, _) =>
            {
                if (spinner.Value == null && int.TryParse(_values.Get(count), out int n)) spinner.Value = n;
            };
            processBox.Children.Add(new TextBlock { Text = count.Name, VerticalAlignment = VerticalAlignment.Center });
            processBox.Children.Add(spinner);
        }
        var choices = pen.Options.Where(o => !o.Header).ToList();
        var items = choices.Select(o =>
        {
            var item = new ComboBoxItem { Content = o.Name };
            ToolTip.SetTip(item, o.Tip.Length > 0 ? o.Tip : pen.Tip);
            return item;
        }).ToList();
        var pick = new ComboBox { ItemsSource = items,
            HorizontalAlignment = HorizontalAlignment.Stretch, MaxDropDownHeight = 350 };
        AutomationProperties.SetAutomationId(pick, "field_pen");
        ToolTip.SetTip(pick, pen.Tip);
        var details = new StackPanel { IsVisible = _expandedFormats.Contains(flags.Id), Spacing = 2 };
        var arrow = Icons.Sign(details.IsVisible ? "chevron-down" : "chevron-right");
        var toggle = new Button { Classes = { "small" }, VerticalAlignment = VerticalAlignment.Center,
            Content = new StackPanel {
            Orientation = Orientation.Horizontal, Spacing = 6, Children = { arrow,
                new TextBlock { Text = flags.Name, VerticalAlignment = VerticalAlignment.Center } } } };
        AutomationProperties.SetAutomationId(toggle, "field_export_flags");
        ToolTip.SetTip(toggle, flags.Tip);
        toggle.Click += (_, _) =>
        {
            details.IsVisible = !details.IsVisible;
            if (details.IsVisible) _expandedFormats.Add(flags.Id); else _expandedFormats.Remove(flags.Id);
            arrow.Data = Icons.Glyph(details.IsVisible ? "chevron-down" : "chevron-right");
            Grown?.Invoke();
        };
        foreach (var item in flags.Options)
        {
            var check = new CheckBox { Content = new TextBlock { Text = item.Name, TextWrapping = TextWrapping.Wrap } };
            AutomationProperties.SetAutomationId(check, "field_export_flags_" + item.Key);
            ToolTip.SetTip(check, item.Tip.Length > 0 ? item.Tip : flags.Tip);
            check.Click += (_, _) =>
            {
                var on = _values.Picked(flags);
                if (check.IsChecked == true) on.Add(item.Key); else on.Remove(item.Key);
                _values.Set(flags, string.Join(Values.ListSeparator, flags.Options.Select(o => o.Key).Where(on.Contains)));
            };
            Watch(flags, () => check.IsChecked = _values.Picked(flags).Contains(item.Key));
            details.Children.Add(check);
        }
        int revision = 0;
        async void Read()
        {
            int stamp = ++revision;
            await Task.Delay(320);
            if (stamp != revision || RefreshPen != (Action)Read) return;
            var mode = _values.Get("source_mode");
            var args = JsonSerializer.Serialize(new { source_mode = mode, input_path = SourcePath(),
                files = mode == "files" ? _values.Get("files") : "",
                folders = mode == "folders" ? _values.Get("folders") : "",
                recursive = _values.Get("recursive") == "true", pen = _values.Get(pen) });
            badgeText.Text = Lang.T("Стиль линий") + " · …";
            var reply = await Door.Call(new[] { "mapinfo-pens", "--params", "-" }, 30000, args);
            if (stamp != revision || RefreshPen != (Action)Read) return;
            bool warning = true;
            try
            {
                using var doc = JsonDocument.Parse(reply.Out);
                var result = doc.RootElement;
                var text = string.Join(" / ", result.GetProperty("styles").EnumerateArray().Select(i => i.GetString()));
                bool missing = result.GetProperty("missing").GetBoolean();
                bool fallback = result.GetProperty("fallback").GetBoolean();
                warning = missing || fallback;
                badgeText.Text = Lang.T("Стиль линий") + " · " + text
                    + (missing ? " · " + Lang.T("Нет библиотеки") : fallback ? " · " + Lang.T("По умолчанию") : "");
            }
            catch (Exception) { badgeText.Text = Lang.T("Проверь стиль линий"); }
            badge.Classes.Set("keep", !warning);
            badge.Classes.Set("resize", warning);
        }
        RefreshPen = Read;
        foreach (string key in new[] { "source_mode", "folders", "files", "recursive" })
            if (_values.Find(key) is Field source) Watch(source, Read);
        Watch(pen, () => { pick.SelectedIndex = choices.FindIndex(o => o.Key == _values.Get(pen)); Read(); });
        pick.SelectionChanged += (_, _) =>
        {
            if (pick.SelectedIndex >= 0) _values.Set(pen, choices[pick.SelectedIndex].Key);
        };
        var caption = new TextBlock { Text = pen.Name, VerticalAlignment = VerticalAlignment.Center };
        var row = new Grid { ColumnDefinitions = new ColumnDefinitions("Auto,Auto,*,Auto"),
            RowDefinitions = new RowDefinitions("Auto,Auto"), ColumnSpacing = 8 };
        Grid.SetColumn(processBox, 3);
        row.SizeChanged += (_, e) =>
        {
            bool narrow = e.NewSize.Width < 700;
            caption.IsVisible = e.NewSize.Width >= 805;
            Grid.SetRow(pick, narrow ? 1 : 0);
            Grid.SetColumn(pick, narrow ? 0 : 2);
            Grid.SetColumnSpan(pick, narrow ? 3 : 1);
            Grid.SetRow(processBox, narrow ? 1 : 0);
            Grid.SetColumnSpan(toggle, narrow ? 4 : 1);
            row.RowSpacing = narrow ? 6 : 0;
        };
        ToolTip.SetTip(caption, pen.Tip);
        Grid.SetColumn(caption, 1);
        Grid.SetColumn(pick, 2);
        row.Children.Add(toggle);
        row.Children.Add(caption);
        row.Children.Add(pick);
        row.Children.Add(processBox);
        var stack = new StackPanel { Spacing = 6, Children = { badges, row, details } };
        if (_values.Find("export_mode") is Field mode)
        {
            stack.Children.Add(Choice(mode));
            if (_values.Find("native_dpi_mode") is Field policy && InSight(policy))
            {
                var line = new WrapPanel { ItemSpacing = 10, LineSpacing = 2 };
                line.Children.Add(Choice(policy));
                if (_values.Get(policy) == "adaptive")
                {
                    var scale = new TextBlock { TextWrapping = TextWrapping.Wrap, Margin = new Thickness(0, 0, 0, 4),
                        VerticalAlignment = VerticalAlignment.Center,
                        Text = Lang.T("300 → 200 → 150 → 125 → 100 DPI · при необходимости до 50 DPI") };
                    ToolTip.SetTip(scale, policy.Options.First(o => o.Key == "adaptive").Tip);
                    line.Children.Add(scale);
                }
                else if (_values.Find("native_dpi") is Field dpi && InSight(dpi))
                {
                    var label = new TextBlock { Text = dpi.Name, VerticalAlignment = VerticalAlignment.Center,
                        Margin = new Thickness(0, 0, 0, 4) };
                    ToolTip.SetTip(label, dpi.Tip);
                    line.Children.Add(label);
                    line.Children.Add(Choice(dpi));
                }
                stack.Children.Add(line);
                if (_values.Find("native_custom_dpi") is Field custom && InSight(custom))
                    stack.Children.Add(Cell(custom));
            }
            if (_values.Find("native_label_300") is Field tag && InSight(tag))
            {
                var warning = new Border { Classes = { "effect", "resize" },
                    Child = new TextBlock { Text = Lang.T("Масштаб изображения изменится") },
                    VerticalAlignment = VerticalAlignment.Center };
                AutomationProperties.SetAutomationId(warning, "native_scale_warning");
                ToolTip.SetTip(warning, tag.Tip);
                Watch(tag, () => warning.IsVisible = _values.IsOn(tag));
                var tagSwitch = Flag(tag);
                tagSwitch.Margin = new Thickness(0);
                tagSwitch.VerticalAlignment = VerticalAlignment.Center;
                stack.Children.Add(new WrapPanel { ItemSpacing = 8, LineSpacing = 4, Children = { tagSwitch, warning } });
            }
        }
        return new Border { Classes = { "grp" }, Child = stack };
    }
}
