using System;
using System.Diagnostics;
using System.IO;
using System.Text.Json;
using System.Threading.Tasks;
using Avalonia;
using Avalonia.Automation;
using Avalonia.Controls;
using Avalonia.Layout;
using Avalonia.Media;
using Avalonia.Platform.Storage;
using AudionImageTools.Core;

namespace AudionImageTools;

public partial class MainWindow
{
    readonly Runner _mediaRunner = new();
    Action? _refreshMedia;
    string _mediaMessage = "", _mediaCancel = "";
    bool _closeAfterMedia, _localMedia, _mediaDone;
    double _mediaProgress;
    static string DefaultMediaFolder => Path.Combine(Directory.GetParent(Paths.Root)?.FullName ?? Paths.Root, "Autodesk DWG TrueView 2025");
    string MediaFolder => Paths.Full(_settings.TrueViewFolder) is { Length: > 0 } path ? path : DefaultMediaFolder;

    void TrueViewPicker()
    {
        var row = new Grid { ColumnDefinitions = new ColumnDefinitions("*,6,Auto") };
        var path = new TextBox
        {
            Text = _settings.TrueViewExecutable, MinWidth = 0,
            PlaceholderText = Lang.T("Путь к dwgviewr.exe или DWGTrueView.exe")
        };
        AutomationProperties.SetAutomationId(path, "trueview_exe");
        AutomationProperties.SetName(path, Lang.T("Путь к программе DWG TrueView"));
        string hint = Lang.T("Вставь путь к EXE из Проводника. Версия читается без запуска программы.");
        var pick = new Button
        {
            Content = Lang.T("Выбрать TrueView…"), Classes = { "small" },
            VerticalAlignment = VerticalAlignment.Center
        };
        AutomationProperties.SetAutomationId(pick, "trueview_pick");
        ToolTip.SetTip(pick, Lang.T("Выбери dwgviewr.exe или DWGTrueView.exe в любой папке."));
        Grid.SetColumn(pick, 2);
        row.Children.Add(path);
        row.Children.Add(pick);
        Add(row);
        var label = new TextBlock { TextWrapping = TextWrapping.Wrap };
        var badge = new Border
        {
            Classes = { "effect" }, Child = label, HorizontalAlignment = HorizontalAlignment.Left,
            Margin = new Thickness(0, 4, 0, 2)
        };
        AutomationProperties.SetAutomationId(label, "trueview_version");
        var search = new Button { Content = Lang.T("Найти в Windows"), Classes = { "small" } };
        AutomationProperties.SetAutomationId(search, "trueview_search");
        ToolTip.SetTip(search, Lang.T("Искать установленный DWG TrueView в реестре и папках Autodesk. Текущий путь сохранится до выбора версии."));
        var actions = Chips();
        actions.Children.Add(search);
        actions.Children.Add(badge);
        Add(actions);
        var results = new StackPanel { Spacing = 4, IsVisible = false };
        AutomationProperties.SetAutomationId(results, "trueview_installations");
        Add(results);
        void Show(string text, bool? detected = null)
        {
            badge.IsVisible = text.Length > 0;
            badge.Classes.Set("keep", detected == true);
            badge.Classes.Set("resize", detected == false);
            label.Text = text;
        }
        int revision = 0;
        async Task Inspect(bool typing)
        {
            int request = ++revision;
            string value = Paths.Full(path.Text ?? "");
            ToolTip.SetTip(path, value.Length == 0 ? hint : value + Environment.NewLine + hint);
            Show("");
            if (typing) await Task.Delay(300);
            if (request != revision || value.Length == 0) return;
            string name = Path.GetFileName(value);
            if (!name.Equals("dwgviewr.exe", StringComparison.OrdinalIgnoreCase)
                && !name.Equals("DWGTrueView.exe", StringComparison.OrdinalIgnoreCase))
            {
                Show(Lang.T("Нужен dwgviewr.exe или DWGTrueView.exe"), false);
                return;
            }
            Show(Lang.T("Проверяю версию…"));
            string? version;
            try { version = await Task.Run(() => TrueView.ReadVersion(value)); }
            catch (Exception) { version = null; }
            if (request != revision) return;
            if (version == null) Show(Lang.T("Файл недоступен. Выбери TrueView заново."), false);
            else if (version.Length == 0) Show(Lang.T("Не удалось определить версию TrueView"), false);
            else Show("DWG TrueView · " + version, true);
        }
        int generation = 0;
        void ClearMatches()
        {
            generation++;
            search.IsEnabled = true;
            results.Children.Clear();
            results.IsVisible = false;
        }
        bool showingDefault = false;
        async Task SelectProgram(string selected)
        {
            ClearMatches();
            _settings.TrueViewExecutable = selected;
            _settings.Save();
            path.Text = selected;
            await Inspect(false);
        }
        async Task SearchWindows()
        {
            ClearMatches();
            int request = generation;
            search.IsEnabled = false;
            results.IsVisible = true;
            var note = new TextBlock { Classes = { "note" }, TextWrapping = TextWrapping.Wrap,
                Text = Lang.T("Поиск DWG TrueView…") };
            results.Children.Add(note);
            try
            {
                var installed = await Task.Run(TrueView.FindInstalled);
                if (request != generation) return;
                note.Text = installed.Count == 0
                    ? Lang.T("Установленный TrueView не найден. Можно выбрать EXE вручную.")
                    : Lang.T("Выбери установленную версию");
                foreach (var item in installed)
                {
                    var button = new Button
                    {
                        Classes = { "small" }, HorizontalAlignment = HorizontalAlignment.Stretch,
                        HorizontalContentAlignment = HorizontalAlignment.Left,
                        Content = new TextBlock { Text = item.Version + "  ·  " + item.Path, TextWrapping = TextWrapping.Wrap }
                    };
                    AutomationProperties.SetAutomationId(button, "trueview_installation_" + results.Children.Count);
                    ToolTip.SetTip(button, item.Path);
                    button.Click += async (_, _) => await SelectProgram(item.Path);
                    results.Children.Add(button);
                }
            }
            catch (Exception)
            {
                note.Text = Lang.T("Не удалось проверить установки TrueView. Выбери EXE вручную.");
            }
            finally { if (request == generation) search.IsEnabled = true; }
        }
        async Task FindDefault()
        {
            int request = generation;
            var portable = Path.Combine(DefaultMediaFolder, "DWGTrueView.exe");
            string? version;
            try { version = await Task.Run(() => TrueView.ReadVersion(portable)); }
            catch (Exception) { version = null; }
            if (request != generation || !string.IsNullOrWhiteSpace(path.Text)) return;
            if (string.IsNullOrEmpty(version))
            {
                await SearchWindows();
                return;
            }
            // Only explicit choices are saved. Re-evaluate the sibling after moving the application.
            showingDefault = true;
            try { path.Text = portable; }
            finally { showingDefault = false; }
            ToolTip.SetTip(path, portable + Environment.NewLine + hint);
            Show("DWG TrueView Portable · " + version, true);
        }
        search.Click += async (_, _) => await SearchWindows();
        path.TextChanging += async (_, _) =>
        {
            if (showingDefault) return;
            ClearMatches();
            if (string.IsNullOrWhiteSpace(path.Text))
            {
                _settings.TrueViewExecutable = "";
                await Inspect(false);
                return;
            }
            if ((path.Text ?? "") == _settings.TrueViewExecutable) return;
            _settings.TrueViewExecutable = path.Text ?? "";
            await Inspect(true);
        };
        path.LostFocus += (_, _) => _settings.Save();
        pick.Click += async (_, _) =>
        {
            try
            {
                var current = Paths.Full(path.Text ?? "");
                var files = await StorageProvider.OpenFilePickerAsync(new FilePickerOpenOptions
                {
                    Title = Lang.T("Выбрать программу DWG TrueView"),
                    AllowMultiple = false,
                    SuggestedStartLocation = await PathDialogs.StartFolder(StorageProvider,
                        current.Length == 0 ? MediaFolder : current),
                    FileTypeFilter = new[] { new FilePickerFileType("DWG TrueView (*.exe)") { Patterns = new[] { "*.exe" } } }
                });
                if (files.Count != 1 || files[0].TryGetLocalPath() is not string selected) return;
                await SelectProgram(selected);
            }
            catch (Exception ex) { Show(ex.Message, false); }
        };
        _ = Inspect(false);
        if (string.IsNullOrWhiteSpace(path.Text)) _ = FindDefault();
    }

    bool _installingDesktopRuntime;
    Action? _refreshDesktopRuntime;

    void TrueViewRuntime()
    {
        var row = Chips();
        var text = new TextBlock { TextWrapping = TextWrapping.Wrap };
        var badge = new Border { Classes = { "effect" }, Child = text };
        AutomationProperties.SetAutomationId(text, "trueview_runtime");
        var install = new Button { Content = Lang.T("Установить через WinGet"), Classes = { "small" }, IsVisible = false };
        var check = new Button { Content = Lang.T("Проверить .NET"), Classes = { "small" } };
        AutomationProperties.SetAutomationId(install, "trueview_install_runtime");
        AutomationProperties.SetAutomationId(check, "trueview_check_runtime");
        ToolTip.SetTip(install, Lang.T("Установить Microsoft.DotNet.DesktopRuntime.8 x64. Windows может запросить права администратора."));
        ToolTip.SetTip(check, Lang.T("Проверить наличие .NET Desktop Runtime 8 x64 в Windows без запуска TrueView."));
        row.Children.Add(badge);
        row.Children.Add(check);
        row.Children.Add(install);
        Add(row);
        int revision = 0;
        async Task Read(bool setup)
        {
            int current = ++revision;
            check.IsEnabled = false;
            install.IsVisible = false;
            badge.Classes.Set("keep", false);
            badge.Classes.Set("resize", false);
            text.Text = _installingDesktopRuntime ? Lang.T("Установка .NET 8…") : Lang.T("Проверка .NET 8…");
            if (_installingDesktopRuntime && !setup) return;
            try
            {
                var reply = await Door.Call(setup ? new[] { "trueview-runtime", "--install" } : new[] { "trueview-runtime" },
                    setup ? 960000 : 20000);
                if (current != revision) return;
                using var doc = JsonDocument.Parse(reply.Out);
                var result = doc.RootElement;
                string version = result.GetProperty("version").GetString() ?? "";
                bool available = version.Length > 0;
                bool hasWinget = result.GetProperty("winget").GetBoolean();
                badge.Classes.Set("keep", available);
                badge.Classes.Set("resize", !available);
                install.IsVisible = !available && hasWinget;
                text.Text = available ? ".NET Desktop · " + version + " · x64"
                    : !hasWinget ? Lang.T("Не найдены .NET Desktop 8 x64 и WinGet")
                    : setup ? Lang.F("WinGet · .NET 8 не найден после установки · {0}", result.GetProperty("code").GetInt32())
                    : Lang.T("Нет .NET Desktop 8 x64");
                ToolTip.SetTip(badge, result.GetProperty("root").GetString());
            }
            catch (Exception)
            {
                if (current == revision) text.Text = Lang.T("Не удалось проверить .NET 8");
            }
            finally { if (current == revision) check.IsEnabled = true; }
        }
        Action refresh = () => _ = Read(false);
        _refreshDesktopRuntime = refresh;
        check.Click += (_, _) => refresh();
        install.Click += async (_, _) =>
        {
            if (_installingDesktopRuntime) return;
            _installingDesktopRuntime = true;
            try { await Read(true); }
            finally
            {
                _installingDesktopRuntime = false;
                if (_refreshDesktopRuntime != refresh) _refreshDesktopRuntime?.Invoke();
            }
        };
        refresh();
    }

    void TrueViewCard(Panel column)
    {
        Open(column, "CAD · DWG TrueView");
        TrueViewPicker();
        TrueViewRuntime();
        Open(column, "DWG TrueView 2025 · " + Lang.T("Загрузка"));
        Note("Комплект Autodesk для Windows x64, английский язык. Скачиваются два файла без запуска установки.");
        var row = new Grid { ColumnDefinitions = new ColumnDefinitions("*,6,Auto") };
        var folder = new TextBox { Text = _settings.TrueViewFolder, PlaceholderText = DefaultMediaFolder, MinWidth = 0 };
        AutomationProperties.SetAutomationId(folder, "trueview_folder");
        ToolTip.SetTip(folder, Lang.T("Оставь поле пустым для сохранения рядом с Image Tools."));
        var browse = new Button { Content = Icons.Sign("folder-open"), Classes = { "tool" }, VerticalAlignment = VerticalAlignment.Center };
        AutomationProperties.SetAutomationId(browse, "trueview_browse");
        ToolTip.SetTip(browse, Lang.T("Выбрать папку для комплекта TrueView"));
        Grid.SetColumn(browse, 2);
        row.Children.Add(folder);
        row.Children.Add(browse);
        Add(row);
        var buttons = Chips();
        Button ActionButton(string label, string id)
        {
            var button = new Button { Content = Lang.T(label), Classes = { "small" } };
            AutomationProperties.SetAutomationId(button, "trueview_" + id);
            buttons.Children.Add(button);
            return button;
        }
        var download = ActionButton("Скачать с Autodesk", "download");
        var local = ActionButton("Из своего ZIP…", "zip");
        var site = ActionButton("Сайт Autodesk", "site");
        var stop = ActionButton("СТОП", "stop");
        var show = ActionButton("Открыть папку", "open");
        ToolTip.SetTip(local, Lang.T("Извлечь только DWGTrueView.exe из корня собственного ZIP. Проверяй источник архива."));
        Add(buttons);
        var meter = new ProgressBar { Height = 5, Minimum = 0, Maximum = 1 };
        var status = new SelectableTextBlock { TextWrapping = TextWrapping.Wrap, Classes = { "note" } };
        AutomationProperties.SetAutomationId(status, "trueview_status");
        Add(meter);
        Add(status);
        _refreshMedia = () =>
        {
            bool running = _mediaRunner.Running;
            folder.IsEnabled = browse.IsEnabled = download.IsEnabled = local.IsEnabled = !running;
            stop.IsVisible = meter.IsVisible = running;
            meter.Value = _mediaProgress;
            show.IsVisible = !running && _mediaDone;
            status.Text = _mediaMessage.Length > 0 ? _mediaMessage : Lang.F("Папка загрузки · {0}", MediaFolder);
        };
        folder.TextChanged += (_, _) =>
        {
            if (_mediaRunner.Running || (folder.Text ?? "") == _settings.TrueViewFolder) return;
            _settings.TrueViewFolder = folder.Text ?? "";
            _mediaMessage = "";
            _mediaDone = false;
            _refreshMedia?.Invoke();
        };
        browse.Click += async (_, _) =>
        {
            try
            {
                var path = await PathDialogs.OpenFolder(StorageProvider, Lang.T("Выбрать папку для комплекта TrueView"), MediaFolder);
                if (path != null) folder.Text = path;
            }
            catch (Exception ex) { MediaStatus(ex.Message); }
        };
        download.Click += (_, _) => StartMedia(null);
        local.Click += async (_, _) =>
        {
            try
            {
                var files = await StorageProvider.OpenFilePickerAsync(new FilePickerOpenOptions
                {
                    Title = Lang.T("Выбери свой ZIP с DWGTrueView.exe"),
                    FileTypeFilter = new[] { new FilePickerFileType("ZIP") { Patterns = new[] { "*.zip" } } }
                });
                if (files.Count == 1 && files[0].TryGetLocalPath() is string file) StartMedia(file);
            }
            catch (Exception ex) { MediaStatus(ex.Message); }
        };
        site.Click += (_, _) =>
        {
            try { Process.Start(new ProcessStartInfo("https://www.autodesk.com/viewers") { UseShellExecute = true }); }
            catch (Exception ex) { MediaStatus(ex.Message); }
        };
        show.Click += (_, _) => OpenFolder(MediaFolder);
        stop.Click += (_, _) => CancelMedia();
        _refreshMedia();
    }

    void MediaStatus(string message)
    {
        _mediaMessage = message;
        _refreshMedia?.Invoke();
    }

    void StartMedia(string? archive)
    {
        if (_mediaRunner.Running) return;
        _mediaProgress = 0;
        _mediaDone = false;
        _localMedia = archive != null;
        if (!Door.Ready) { MediaStatus(Door.Trouble); return; }
        try
        {
            _mediaCancel = Path.Combine(Paths.Session, "media-" + Guid.NewGuid().ToString("N") + ".stop");
            var error = _mediaRunner.Start(Door.TrueView(MediaFolder, _mediaCancel, archive));
            MediaStatus(error ?? Lang.T("Подготовка файлов…"));
        }
        catch (Exception ex) { MediaStatus(ex.Message); }
    }

    void CancelMedia()
    {
        if (!_mediaRunner.Running) return;
        try { File.WriteAllText(_mediaCancel, "stop"); MediaStatus(Lang.T("Остановка…")); }
        catch { _mediaRunner.Stop(); }
    }

    void ConnectMediaRunner()
    {
        _mediaRunner.Output += lines =>
        {
            foreach (var line in lines)
            {
                try
                {
                    using var doc = JsonDocument.Parse(line);
                    var v = doc.RootElement;
                    if (v.TryGetProperty("part", out var n))
                    {
                        int part = n.GetInt32(), count = _localMedia ? 1 : 2;
                        double done = v.GetProperty("done").GetDouble(), total = v.GetProperty("total").GetDouble();
                        _mediaProgress = (part - 1 + (total > 0 ? done / total : 0)) / count;
                        MediaStatus(Lang.F("Файл {0} из {1} · {2:0.0} МБ", part, count, done / 1048576));
                    }
                    else if (v.TryGetProperty("error", out var error))
                    {
                        MediaStatus(error.GetString() switch
                        {
                            "http" => Lang.F("Autodesk вернул HTTP {0}. Проверь доступ на сайте Autodesk или выбери свой ZIP.", v.GetProperty("status").GetInt32()),
                            "exists" => Lang.T("Файл уже есть. Выбери другую папку, чтобы сохранить обе копии."),
                            _ => Lang.F("Ошибка подготовки · {0}", v.GetProperty("detail").GetString() ?? "")
                        });
                    }
                }
                catch (JsonException) { MediaStatus(line); }
            }
        };
        _mediaRunner.Finished += (code, stopped) =>
        {
            _mediaDone = !stopped && code == Door.ExitDone;
            if (_mediaDone) _mediaMessage = Lang.F("Файлы сохранены · {0}", MediaFolder);
            else if (stopped || code == Door.ExitStopped) _mediaMessage = Lang.T("Остановлено.");
            _refreshMedia?.Invoke();
            if (_closeAfterMedia) Close();
        };
    }
}
