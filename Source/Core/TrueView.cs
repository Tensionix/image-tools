using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Security;
using Microsoft.Win32;

namespace AudionImageTools.Core;

internal static class TrueView
{
    internal record Installation(string Path, string Version);

    // Version resources describe a file, without executing or authenticating it.
    internal static string? ReadVersion(string path)
    {
        if (!File.Exists(path)) return null;
        var file = FileVersionInfo.GetVersionInfo(path);
        if (!(file.ProductName ?? "").Contains("TrueView", StringComparison.OrdinalIgnoreCase)
            && !(file.FileDescription ?? "").Contains("TrueView", StringComparison.OrdinalIgnoreCase))
            return "";
        var version = (file.ProductVersion ?? file.FileVersion ?? "").Trim();
        var release = version.TrimStart('R', 'r');
        var year = release.StartsWith("25.0.", StringComparison.Ordinal) ? "2025"
            : release.StartsWith("25.1.", StringComparison.Ordinal) ? "2026" : "";
        return year.Length == 0 ? version : year + " · " + version;
    }

    internal static List<Installation> FindInstalled()
    {
        var candidates = new List<string>();
        foreach (var hive in new[] { RegistryHive.CurrentUser, RegistryHive.LocalMachine })
        foreach (var view in new[] { RegistryView.Registry64, RegistryView.Registry32 })
        {
            try
            {
                using var root = RegistryKey.OpenBaseKey(hive, view);
                using var apps = root.OpenSubKey(@"SOFTWARE\Microsoft\Windows\CurrentVersion");
                if (apps == null) continue;
                using var app = apps.OpenSubKey(@"App Paths\dwgviewr.exe");
                if (app?.GetValue(null) is string registered) candidates.Add(registered);
                using var uninstall = apps.OpenSubKey("Uninstall");
                if (uninstall == null) continue;
                foreach (var name in uninstall.GetSubKeyNames())
                {
                    try
                    {
                        using var entry = uninstall.OpenSubKey(name);
                        if (entry?.GetValue("DisplayName") is not string title ||
                            !title.Contains("TrueView", StringComparison.OrdinalIgnoreCase)) continue;
                        if (entry.GetValue("InstallLocation") is string folder && !string.IsNullOrWhiteSpace(folder))
                            candidates.Add(Path.Combine(folder.Trim().Trim('"'), "dwgviewr.exe"));
                        if (entry.GetValue("DisplayIcon") is string icon)
                        {
                            int comma = icon.LastIndexOf(',');
                            candidates.Add(comma > 0 && int.TryParse(icon.AsSpan(comma + 1), out _) ? icon[..comma] : icon);
                        }
                    }
                    catch (Exception ex) when (Unavailable(ex)) { }
                }
            }
            catch (Exception ex) when (Unavailable(ex)) { }
        }
        var roots = new[] { Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles),
            Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86),
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Programs") };
        foreach (string root in roots.Where(Path.IsPathFullyQualified))
        {
            string vendor = Path.Combine(root, "Autodesk");
            try
            {
                if (!Directory.Exists(vendor)) continue;
                foreach (var folder in Directory.EnumerateDirectories(vendor, "*TrueView*"))
                    candidates.Add(Path.Combine(folder, "dwgviewr.exe"));
            }
            catch (Exception ex) when (Unavailable(ex)) { }
        }
        return Match(candidates, ReadVersion);
    }

    static bool Unavailable(Exception ex) => ex is IOException or UnauthorizedAccessException
        or SecurityException or ArgumentException or NotSupportedException or System.ComponentModel.Win32Exception;

    internal static List<Installation> Match(IEnumerable<string> candidates, Func<string, string?> readVersion)
    {
        var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var found = new List<Installation>();
        foreach (var candidate in candidates)
        {
            try
            {
                var path = Environment.ExpandEnvironmentVariables(candidate.Trim().Trim('"'));
                if (!Path.IsPathFullyQualified(path) || path.StartsWith(@"\\", StringComparison.Ordinal)
                    || !Path.GetFileName(path).Equals("dwgviewr.exe", StringComparison.OrdinalIgnoreCase)) continue;
                path = Path.GetFullPath(path);
                if (!seen.Add(path)) continue;
                if (readVersion(path) is { Length: > 0 } version) found.Add(new(path, version));
            }
            catch (Exception ex) when (Unavailable(ex)) { }
        }
        return found.OrderBy(x => x.Path, StringComparer.OrdinalIgnoreCase).ToList();
    }
}
