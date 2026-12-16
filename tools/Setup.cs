using System;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Reflection;

class Setup {
    static int Main(string[] args) {
        if (args.Length != 1 || !Path.IsPathRooted(args[0]) || args[0].Contains("\"")) {
            Console.Error.WriteLine("Usage: Skytop-Setup.exe <new absolute installation directory>");
            return 2;
        }
        string destination = Path.GetFullPath(args[0]).TrimEnd(Path.DirectorySeparatorChar);
        string temp = Path.Combine(Path.GetTempPath(), Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(temp);
        try {
            string zip = Path.Combine(temp, "preview.zip");
            using (Stream payload = Assembly.GetExecutingAssembly().GetManifestResourceStream("preview"))
            using (FileStream file = File.Create(zip)) payload.CopyTo(file);
            ZipFile.ExtractToDirectory(zip, temp);
            string shell = Path.Combine(Environment.SystemDirectory, @"WindowsPowerShell\v1.0\powershell.exe");
            string script = Path.Combine(temp, @"Skytop-preview\tools\install.ps1");
            var info = new ProcessStartInfo(shell, "-NoProfile -NonInteractive -File \"" + script +
                "\" -Destination \"" + destination + "\"");
            info.UseShellExecute = false;
            info.WorkingDirectory = temp;
            using (var process = Process.Start(info)) {
                process.WaitForExit();
                return process.ExitCode;
            }
        } finally { Directory.Delete(temp, true); }
    }
}
