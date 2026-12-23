using System;
using System.IO;
using System.Text.Json;
using System.Threading.Tasks;
using Avalonia.Controls;
using Avalonia.Controls.ApplicationLifetimes;
using Avalonia.Platform.Storage;

namespace AudionImageTools.Core;

internal static class PathDialogs
{
    internal static async Task<IStorageFolder?> StartFolder(IStorageProvider storage, string? current)
    {
        try
        {
            var directory = await Task.Run(() => Directory.Exists(current) ? current : Path.GetDirectoryName(current));
            if (!string.IsNullOrEmpty(directory)) return await storage.TryGetFolderFromPathAsync(directory);
        }
        catch { }
        return null;
    }

    internal static async Task<string?> OpenFolder(IStorageProvider storage, string title, string? current)
    {
        var picked = await storage.OpenFolderPickerAsync(new FolderPickerOpenOptions
        {
            Title = title,
            AllowMultiple = false,
            SuggestedStartLocation = await StartFolder(storage, current),
        });
        return picked.Count == 0 ? null : picked[0].TryGetLocalPath();
    }
}

internal sealed record FolderPickerRequest(string Kind, string Start, string Result)
{
    internal static bool Supports(string kind) => kind is "source-folder" or "target-folder";

    internal void Open(IClassicDesktopStyleApplicationLifetime desktop)
    {
        // Give the Windows dialog an owner without showing the main application window.
        var owner = new Window
        {
            Width = 32, Height = 32, Opacity = 0, ShowInTaskbar = false, Topmost = true,
            WindowDecorations = WindowDecorations.None, WindowStartupLocation = WindowStartupLocation.CenterScreen,
        };
        desktop.ShutdownMode = ShutdownMode.OnExplicitShutdown;
        desktop.MainWindow = owner;
        owner.Opened += async (_, _) =>
        {
            try
            {
                var title = Kind == "source-folder" ? Lang.T("Папка-источник") : Lang.T("Папка назначения");
                var path = await PathDialogs.OpenFolder(owner.StorageProvider, title, Start);
                using (var stream = File.Open(Result, FileMode.CreateNew, FileAccess.Write))
                    JsonSerializer.Serialize(stream, path);
                desktop.Shutdown(0);
            }
            catch (Exception error)
            {
                Console.Error.WriteLine(error.Message);
                desktop.Shutdown(1);
            }
        };
    }
}
