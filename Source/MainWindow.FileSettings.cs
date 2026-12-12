using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Encodings.Web;
using System.Text.Json;
using System.Text.Json.Nodes;
using AudionImageTools.Core;

namespace AudionImageTools;

public partial class MainWindow
{
    // Only changed fields, kept by operation and full source path while the window is open.
    readonly Dictionary<string, Dictionary<string, Dictionary<string, string>>> _fileSettings = new();

    Dictionary<string, string>? SettingsOf(Node node, string file, bool create = false)
    {
        if (!node.FileSettings) return null;
        if (!_fileSettings.TryGetValue(node.Id, out var files))
        {
            if (!create) return null;
            _fileSettings[node.Id] = files = new(StringComparer.OrdinalIgnoreCase);
        }
        if (!files.TryGetValue(file, out var changes) && create) files[file] = changes = new();
        return changes;
    }

    IEnumerable<(string File, string Relative, Dictionary<string, string> Changes)> FileAssignments(Node node, string source)
    {
        if (!node.FileSettings || source.Length == 0 || !_fileSettings.TryGetValue(node.Id, out var files)) yield break;
        bool single = File.Exists(source);
        var folder = single ? Path.GetDirectoryName(source)! : source;
        foreach (var (file, changes) in files)
        {
            if (changes.Count == 0 || (single && !string.Equals(file, source, StringComparison.OrdinalIgnoreCase))) continue;
            var relative = Path.GetRelativePath(folder, file);
            if (Path.IsPathRooted(relative) || relative == "." || relative == ".." ||
                relative.StartsWith(".." + Path.DirectorySeparatorChar, StringComparison.Ordinal)) continue;
            yield return (file, relative.Replace(Path.DirectorySeparatorChar, '/'), changes);
        }
    }

    string? FileParamsFor(Node node, string source)
    {
        var plan = new JsonObject();
        foreach (var (file, relative, changes) in FileAssignments(node, source))
        {
            if (!File.Exists(file)) continue;
            var patch = Values.FileChanges(node, changes);
            if (patch.Count > 0) plan[relative] = patch;
        }
        return plan.Count == 0 ? null : plan.ToJsonString(new JsonSerializerOptions { Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping });
    }

    void UpdatePreviewScope()
    {
        var node = _previewNode;
        var file = _previewFile;
        var changes = _editPreviewFile && node is not null && file is not null ? SettingsOf(node, file, create: true) : null;
        _previewValues?.EditFile(changes);
        ShowFileSettings();
    }

    void ShowFileSettings()
    {
        if (_pvFileTools is null) return;
        var node = _previewNode;
        _pvFileTools.IsVisible = node is { FileSettings: true } && _previewFile is not null;
        _pvCommon.IsChecked = !_editPreviewFile;
        _pvFile.IsChecked = _editPreviewFile;
        _pvResetFile.IsVisible = node is not null && _previewFile is { } file && SettingsOf(node, file) is { Count: > 0 };
        var count = node is null ? 0 : FileAssignments(node, _source).Count();
        FileSettingsCount.IsVisible = count > 0;
        FileSettingsCount.Text = count > 0 ? Lang.F("Свои настройки · {0}", count) : "";
    }

    void ResetPreviewFile()
    {
        Shell.Focus();
        if (_previewNode is not { } node || _previewFile is not { } file || SettingsOf(node, file) is not { } changes) return;
        _previewValues?.EditFile(null);
        changes.Clear();
        UpdatePreviewScope();
        PreviewSoon();
    }
}
