using Microsoft.PowerShell;

namespace AudionImageTools.Ps;

/// <summary>
/// pwsh under the program's name: the same arguments (-NoProfile, -File, -Command...), the same
/// console host, the engine pinned by the package. Nothing of its own - a script or a wrapper that
/// worked with pwsh.exe works with this file unchanged.
/// </summary>
static class Program
{
    static int Main(string[] args)
    {
        // Use only machine-installed Microsoft components. Never probe the working directory or PATH.
        System.Runtime.Loader.AssemblyLoadContext.Default.Resolving += ResolveInfrastructure;
        return UnmanagedPSEntry.Start(args, args.Length);
    }

    static System.Reflection.Assembly? ResolveInfrastructure(
        System.Runtime.Loader.AssemblyLoadContext context, System.Reflection.AssemblyName name)
    {
        const string mmi = "Microsoft.Management.Infrastructure";
        if (!string.Equals(name.Name, mmi, System.StringComparison.OrdinalIgnoreCase) &&
            !string.Equals(name.Name, mmi + ".Native", System.StringComparison.OrdinalIgnoreCase)) return null;
        var installed = System.IO.Path.Combine(System.Environment.GetFolderPath(
            System.Environment.SpecialFolder.ProgramFiles), "PowerShell", "7", name.Name + ".dll");
        if (System.Environment.GetEnvironmentVariable("AUDION_PS_INBOX_MMI") != "1" &&
            System.IO.File.Exists(installed)) return context.LoadFromAssemblyPath(installed);
        // On clean Windows the inbox assembly provides the type accelerators needed at startup.
        // CIM queries require the .NET Core implementation from a machine-wide PowerShell 7.
        if (!string.Equals(name.Name, mmi, System.StringComparison.OrdinalIgnoreCase)) return null;
        var inbox = System.IO.Path.Combine(System.Environment.GetFolderPath(
            System.Environment.SpecialFolder.Windows),
            @"Microsoft.NET\assembly\GAC_MSIL\Microsoft.Management.Infrastructure\v4.0_1.0.0.0__31bf3856ad364e35\Microsoft.Management.Infrastructure.dll");
        return System.IO.File.Exists(inbox) ? context.LoadFromAssemblyPath(inbox) : null;
    }
}
