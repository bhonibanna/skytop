using System;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Windows.Forms;
using System.Drawing;
using System.ComponentModel;

class Setup {
    [STAThread]
    static int Main(string[] args) {
        if (args.Length > 0) return Install(args);
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        var window = new Form {
            Text = "Skytop  /  Windows setup", ClientSize = new Size(560, 340),
            Font = new Font("Segoe UI", 10), BackColor = Color.White,
            FormBorderStyle = FormBorderStyle.FixedDialog, MaximizeBox = false,
            StartPosition = FormStartPosition.CenterScreen, AutoScaleMode = AutoScaleMode.Dpi
        };
        var heading = new Label {
            Text = "   Skytop     /     Install preview", Dock = DockStyle.Top, Height = 72,
            Font = new Font("Segoe UI", 16, FontStyle.Bold), ForeColor = Color.White,
            BackColor = Color.FromArgb(18, 34, 54), TextAlign = ContentAlignment.MiddleLeft
        };
        var info = new Label {
            Left = 24, Top = 90, Width = 510, Height = 60,
            Text = "Requires Python 3.12 x64 and internet access for verified packages. " +
                   "Choose a new local folder. Previous installations will stay intact."
        };
        var path = new TextBox {
            Left = 24, Top = 155, Width = 410,
            Text = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                                "Skytop", "Preview-" + DateTime.Now.ToString("yyyyMMdd-HHmmss"))
        };
        var browse = new Button { Text = "Browse", Left = 443, Top = 152, Width = 90, Height = 31 };
        var progress = new ProgressBar { Left = 24, Top = 202, Width = 509, Height = 7 };
        var status = new Label { Left = 24, Top = 218, Width = 510, Height = 48,
                                 Text = "Install only if you trust the signer of this preview." };
        var install = new Button {
            Text = "Install", Left = 397, Top = 278, Width = 136, Height = 38,
            FlatStyle = FlatStyle.Flat, ForeColor = Color.White, BackColor = Color.FromArgb(0, 110, 97)
        };
        var work = new BackgroundWorker();
        bool complete = false;
        browse.Click += delegate {
            using (var picker = new FolderBrowserDialog()) {
                picker.Description = "Choose a parent folder for the new Skytop preview";
                if (picker.ShowDialog() == DialogResult.OK)
                    path.Text = Path.Combine(picker.SelectedPath, "Skytop-preview");
            }
        };
        install.Click += delegate {
            if (complete) { window.Close(); return; }
            if (path.Text.Length < 3 || path.Text[1] != ':' || path.Text[2] != Path.DirectorySeparatorChar ||
                Directory.Exists(path.Text) || File.Exists(path.Text)) {
                status.Text = "Choose a new local path on a drive."; return;
            }
            path.Enabled = browse.Enabled = install.Enabled = false;
            progress.Style = ProgressBarStyle.Marquee;
            status.Text = "Checking package integrity and installing the isolated runtime...";
            work.RunWorkerAsync(path.Text);
        };
        work.DoWork += delegate(object sender, DoWorkEventArgs e) {
            e.Result = Install(new string[] { (string)e.Argument });
        };
        work.RunWorkerCompleted += delegate(object sender, RunWorkerCompletedEventArgs e) {
            complete = e.Error == null && (int)e.Result == 0;
            progress.Style = ProgressBarStyle.Blocks;
            progress.Value = complete ? 100 : 0;
            status.Text = complete ? "Installed. Open Skytop.cmd in the folder above." :
                "Install failed. Check Python, network and script permissions. Retry in a new folder.";
            path.Enabled = browse.Enabled = !complete;
            install.Text = complete ? "Finish" : "Retry";
            install.Enabled = true;
        };
        window.FormClosing += delegate(object sender, FormClosingEventArgs e) { e.Cancel = work.IsBusy; };
        window.Controls.AddRange(new Control[] { heading, info, path, browse, progress, status, install });
        Application.Run(window);
        return complete ? 0 : 1;
    }

    static int Install(string[] args) {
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
