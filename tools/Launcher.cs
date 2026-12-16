using System;
using System.IO;
using System.Diagnostics;
using System.Windows.Forms;

class Launcher {
    [STAThread]
    static int Main() {
        try {
            var root = AppDomain.CurrentDomain.BaseDirectory;
            var runtime = Path.Combine(root, "runtime");
            var info = new ProcessStartInfo(Path.Combine(runtime, "pythonw.exe"), "-I -B -m skytop.app");
            info.WorkingDirectory = root;
            info.UseShellExecute = false;
            foreach (var key in new [] {"PYTHONHOME","PYTHONPATH","TCL_LIBRARY","TK_LIBRARY","TCLLIBPATH"})
                info.EnvironmentVariables.Remove(key);
            using (var app = Process.Start(info)) {
                app.WaitForExit();
                if (app.ExitCode != 0) throw new Exception("Runtime exit code " + app.ExitCode);
            }
            return 0;
        } catch (Exception ex) {
            MessageBox.Show(ex.Message, "Skytop could not start", MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
    }
}
