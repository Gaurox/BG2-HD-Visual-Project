using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Diagnostics.Eventing.Reader;
using System.Drawing;
using System.Globalization;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Net;
using System.Net.Http;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using System.Xml.Linq;
using Timer = System.Windows.Forms.Timer;

internal static class BetaReport
{
    internal const string Version = "0.1.0-beta.2";
    internal const string Recipient = "gaurox@hotmail.com";
    internal const string Endpoint = "https://bg2hd-beta-report.gaurox.workers.dev/report";
    internal static readonly string Game = Path.GetFullPath(AppDomain.CurrentDomain.BaseDirectory);
    internal static readonly string Data = Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "BG2HD", "Beta");
    internal static readonly string[] LogNames = {
        "InfinityLoader-startup.log", "InfinityEngine-Enhancer.log", "WeiDU.log",
        "SETUP-BG2HD.DEBUG", "BG2HDOptions-content.log"
    };

    [STAThread]
    internal static int Main(string[] args)
    {
        int first;
        if (args.Length == 2 && args[0] == "--export") {
            new ReportSnapshot(0, "Manual diagnostics", DateTime.UtcNow, null).WriteZip(args[1], "", "Diagnostics");
            return 0;
        }
        SetProcessDpiAwarenessContext(new IntPtr(-4));
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        if (args.Length == 2 && args[0] == "--watch" && Int32.TryParse(args[1], out first)) {
            using (var watch = new GameWatch(first)) Application.Run(watch);
            return 0;
        }
        if (args.Length == 2 && args[0] == "--live" && Int32.TryParse(args[1], out first)) {
            ShowReport(new ReportSnapshot(first, "Game startup", DateTime.UtcNow, null));
            return 0;
        }
        if (args.Length == 1 && args[0] == "--startup") {
            ShowReport(new ReportSnapshot(0, "BG2 HD startup screen", DateTime.UtcNow, null));
            return 0;
        }
        uint error;
        if (args.Length == 2 && args[0] == "--launch-error" && UInt32.TryParse(args[1], out error)) {
            ShowReport(new ReportSnapshot(0, "Starting InfinityLoader", DateTime.UtcNow, error));
            return 0;
        }
        using (var game = FindGame()) {
            int pid = game == null ? 0 : game.Id;
            ShowReport(new ReportSnapshot(pid, pid == 0 ? "Game is not running" : "In game",
                DateTime.UtcNow, null));
        }
        return 0;
    }

    private static void ShowReport(ReportSnapshot report)
    {
        using (var mutex = new Mutex(false, @"Local\BG2HD.Beta.Report"))
        using (var window = new ReportWindow(report, mutex)) {
            if (window.TryOpen()) Application.Run(window);
        }
    }

    internal static Process FindGame()
    {
        var executable = Path.Combine(Game, "BaldurReal.exe");
        foreach (Process candidate in Process.GetProcessesByName("BaldurReal")) {
            try {
                if (!candidate.HasExited && String.Equals(candidate.MainModule.FileName, executable,
                    StringComparison.OrdinalIgnoreCase)) return candidate;
            } catch (System.ComponentModel.Win32Exception) { }
              catch (InvalidOperationException) { }
            candidate.Dispose();
        }
        return null;
    }

    internal static string ReadLocation(int pid, DateTime? sessionStart = null)
    {
        if (pid <= 0) return null;
        try {
            var file = Path.Combine(Data, "Context", pid.ToString(CultureInfo.InvariantCulture) + ".txt");
            var written = File.GetLastWriteTimeUtc(file);
            if (sessionStart.HasValue) {
                return written >= sessionStart.Value.AddSeconds(-1) ? ReadTail(file, 1024) : null;
            }
            using (var process = Process.GetProcessById(pid)) {
                if (written < process.StartTime.ToUniversalTime().AddSeconds(-1)) return null;
            }
            return ReadTail(file, 1024);
        } catch (ArgumentException) { return null; }
          catch (IOException) { return null; }
          catch (UnauthorizedAccessException) { return null; }
          catch (InvalidOperationException) { return null; }
          catch (System.ComponentModel.Win32Exception) { return null; }
    }

    internal static string ReadTail(string file, int maximum)
    {
        if (!File.Exists(file)) return null;
        using (var input = new FileStream(file, FileMode.Open, FileAccess.Read, FileShare.ReadWrite | FileShare.Delete)) {
            var clipped = input.Length > maximum;
            if (clipped) input.Seek(-maximum, SeekOrigin.End);
            using (var reader = new StreamReader(input, Encoding.UTF8, true)) {
                var buffer = new char[maximum];
                int count = reader.ReadBlock(buffer, 0, maximum);
                var text = new string(buffer, 0, count);
                var newline = text.IndexOf('\n');
                return clipped && newline >= 0 ? "[most recent log entries]\r\n" + text.Substring(newline + 1) : text;
            }
        }
    }

    [DllImport("user32.dll")] private static extern bool SetProcessDpiAwarenessContext(IntPtr context);
}

internal sealed class ReportSnapshot
{
    internal readonly string Id = Guid.NewGuid().ToString("N");
    internal readonly string Location;
    internal readonly bool Crash;
    internal readonly Dictionary<string, string> Logs = new Dictionary<string, string>();
    private readonly string diagnostics;

    internal ReportSnapshot(int pid, string fallback, DateTime sessionStart, uint? exitCode)
    {
        Crash = exitCode.HasValue;
        Location = BetaReport.ReadLocation(pid, Crash ? (DateTime?)sessionStart : null)
            ?? ("Screen: " + fallback + "\nArea: No active area");
        var details = new StringBuilder().AppendLine("Version: " + BetaReport.Version)
            .AppendLine("UTC: " + DateTime.UtcNow.ToString("o")).AppendLine(Location)
            .AppendLine("Windows: " + Environment.OSVersion.Version)
            .AppendLine("Game: " + FileVersion("BaldurReal.exe")).AppendLine("EEex: " + FileVersion("EEex.dll"))
            .AppendLine("Renderer: " + FileVersion("InfinityEngine-Enhancer.dll"));
        if (exitCode.HasValue) {
            details.AppendLine("Exit code: 0x" + exitCode.Value.ToString("X8"));
            string crashEvent = CrashEvent(sessionStart);
            if (crashEvent != null) Logs["windows-crash.txt"] = crashEvent;
        }
        foreach (var name in BetaReport.LogNames) {
            try {
                var log = BetaReport.ReadTail(Path.Combine(BetaReport.Game, name), 128 * 1024);
                if (log != null) Logs[name] = Redact(log);
            } catch (IOException) { details.AppendLine("Unavailable: " + name); }
              catch (UnauthorizedAccessException) { details.AppendLine("Unavailable: " + name); }
        }
        diagnostics = details.ToString();
    }

    internal string Summary(string comment, string category)
    {
        return "Report: " + Id + "\r\nType: " + category + "\r\n" + diagnostics +
            "\r\nFiles: " + String.Join(", ", Logs.Keys) + "\r\n\r\nComment\r\n" + comment;
    }

    internal void WriteZip(string path, string comment, string category)
    {
        var temporary = path + "." + Guid.NewGuid().ToString("N") + ".tmp";
        try {
            using (var zip = ZipFile.Open(temporary, ZipArchiveMode.Create)) {
                WriteEntry(zip, "report.txt", Summary(comment, category));
                foreach (var log in Logs) WriteEntry(zip, log.Key, log.Value);
            }
            if (File.Exists(path)) File.Replace(temporary, path, null);
            else File.Move(temporary, path);
        } finally { if (File.Exists(temporary)) File.Delete(temporary); }
    }

    private static void WriteEntry(ZipArchive zip, string name, string text)
    {
        using (var writer = new StreamWriter(zip.CreateEntry(name, CompressionLevel.Optimal).Open(),
            new UTF8Encoding(false))) writer.Write(text);
    }

    private static string Redact(string text)
    {
        var profile = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
        foreach (var item in new[] {
            new KeyValuePair<string, string>(BetaReport.Game.TrimEnd('\\'), "<Game>"),
            new KeyValuePair<string, string>(profile, "<UserProfile>") }) {
            if (item.Key.Length < 4) continue;
            text = System.Text.RegularExpressions.Regex.Replace(text,
                System.Text.RegularExpressions.Regex.Escape(item.Key), item.Value,
                System.Text.RegularExpressions.RegexOptions.IgnoreCase);
            text = System.Text.RegularExpressions.Regex.Replace(text,
                System.Text.RegularExpressions.Regex.Escape(item.Key.Replace('\\', '/')), item.Value,
                System.Text.RegularExpressions.RegexOptions.IgnoreCase);
        }
        return text;
    }

    private static string FileVersion(string name)
    {
        var path = Path.Combine(BetaReport.Game, name);
        try {
            var version = FileVersionInfo.GetVersionInfo(path).FileVersion;
            if (!String.IsNullOrEmpty(version)) return version;
            using (var file = File.OpenRead(path))
            using (var sha = SHA256.Create()) return BitConverter.ToString(sha.ComputeHash(file)).Replace("-", "");
        } catch (IOException) { return "Unavailable"; }
          catch (UnauthorizedAccessException) { return "Unavailable"; }
          catch (System.ComponentModel.Win32Exception) { return "Unavailable"; }
    }

    private static string CrashEvent(DateTime start)
    {
        try {
            var query = new EventLogQuery("Application", PathType.LogName, "*[System[EventID=1000]]");
            query.ReverseDirection = true;
            using (var reader = new EventLogReader(query)) {
                for (int i = 0; i < 30; i++) {
                    using (var record = reader.ReadEvent()) {
                        if (record == null || !record.TimeCreated.HasValue ||
                            record.TimeCreated.Value.ToUniversalTime() < start.AddSeconds(-2)) return null;
                        var xml = XDocument.Parse(record.ToXml());
                        XNamespace ns = "http://schemas.microsoft.com/win/2004/08/events/event";
                        var values = xml.Descendants(ns + "Data").ToList();
                        if (!values.Any(v => v.Value.Equals("BaldurReal.exe", StringComparison.OrdinalIgnoreCase) ||
                            v.Value.Equals("InfinityLoader.exe", StringComparison.OrdinalIgnoreCase))) continue;
                        var fields = new[] { "AppName", "AppVersion", "ModuleName", "ModuleVersion",
                            "ExceptionCode", "FaultingOffset" };
                        return "Windows Application Error 1000\r\n" + String.Join("\r\n", values
                            .Where(v => fields.Contains((string)v.Attribute("Name")))
                            .Select(v => (string)v.Attribute("Name") + ": " + v.Value));
                    }
                }
            }
        } catch (EventLogException) { }
          catch (UnauthorizedAccessException) { }
          catch (System.Xml.XmlException) { }
        return null;
    }
}

internal sealed class ReportWindow : Form
{
    private const string WindowTitle = "BG2 HD Beta Feedback";
    private static readonly int BringToFrontMessage = RegisterWindowMessage("BG2HD.Beta.Report.Show");
    [DllImport("user32.dll", CharSet = CharSet.Unicode)]
    private static extern int RegisterWindowMessage(string name);
    [DllImport("user32.dll", CharSet = CharSet.Unicode)]
    private static extern IntPtr FindWindow(string windowClass, string title);
    [DllImport("user32.dll")]
    private static extern uint GetWindowThreadProcessId(IntPtr window, out uint process);
    [DllImport("user32.dll")]
    private static extern bool AllowSetForegroundWindow(uint process);
    [DllImport("user32.dll")]
    private static extern bool PostMessage(IntPtr window, int message, IntPtr wParam, IntPtr lParam);
    [DllImport("user32.dll")]
    private static extern bool SetForegroundWindow(IntPtr window);

    private readonly ReportSnapshot report;
    private readonly Mutex mutex;
    private bool ownsMutex;
    private readonly ComboBox category = new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, Dock = DockStyle.Fill };
    private readonly TextBox comment = new TextBox { Multiline = true, ScrollBars = ScrollBars.Vertical,
        MaxLength = 4000, Dock = DockStyle.Fill, AccessibleName = "What happened?" };
    private readonly Button send = new Button { Text = "Send Report", AutoSize = true };
    private readonly Label status = new Label { Dock = DockStyle.Fill, AutoEllipsis = true };
    private readonly Button export = new Button { Text = "Save Report ZIP", AutoSize = true };
    private readonly ToolTip files = new ToolTip();
    private bool sending;

    internal ReportWindow(ReportSnapshot report, Mutex mutex)
    {
        this.report = report;
        this.mutex = mutex;
        Text = WindowTitle;
        TopMost = true;
        StartPosition = FormStartPosition.CenterScreen;
        Font = new Font("Segoe UI", 10F);
        AutoScaleMode = AutoScaleMode.Dpi;
        ClientSize = new Size(530, 350);
        MinimumSize = new Size(460, 360);
        var grid = new TableLayoutPanel { Dock = DockStyle.Fill, Padding = new Padding(16),
            RowCount = 8, ColumnCount = 1 };
        grid.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        Controls.Add(grid);
        for (int i = 0; i < 8; i++)
            grid.RowStyles.Add(i == 4 ? new RowStyle(SizeType.Percent, 100) : new RowStyle(SizeType.AutoSize));
        grid.Controls.Add(Label(report.Location), 0, 0);
        grid.Controls.Add(Label("Issue type"), 0, 1);
        grid.Controls.Add(category, 0, 2);
        grid.Controls.Add(Label("What happened? Include the last action or steps to reproduce."), 0, 3);
        grid.Controls.Add(comment, 0, 4);
        var attachments = Label(report.Logs.Count + " diagnostic files included. Recipient: " + BetaReport.Recipient);
        if (report.Logs.Count > 0) files.SetToolTip(attachments, String.Join(Environment.NewLine, report.Logs.Keys));
        grid.Controls.Add(attachments, 0, 5);
        var actions = new FlowLayoutPanel { Dock = DockStyle.Fill, AutoSize = true };
        actions.Controls.AddRange(new Control[] { send, export });
        grid.Controls.Add(actions, 0, 6);
        status.Height = 36;
        grid.Controls.Add(status, 0, 7);
        category.Items.AddRange(new[] { "Visual bug", "Crash", "Freeze", "Installation", "Other" });
        category.SelectedIndex = report.Crash ? 1 : 0;
        send.Click += Send;
        export.Click += Export;
        Shown += delegate { ShowAtFront(); };
        Deactivate += delegate { TopMost = false; };
        FormClosing += delegate(object sender, FormClosingEventArgs e) { e.Cancel = sending; };
    }

    private static Label Label(string value)
    {
        return new Label { AutoSize = true, Text = value, Margin = new Padding(3, 5, 3, 4) };
    }

    internal bool TryOpen()
    {
        try { ownsMutex = mutex.WaitOne(0); }
        catch (AbandonedMutexException) { ownsMutex = true; }
        if (!ownsMutex && BringToFrontMessage != 0) {
            var existing = FindWindow(null, WindowTitle);
            if (existing != IntPtr.Zero) {
                uint process;
                GetWindowThreadProcessId(existing, out process);
                AllowSetForegroundWindow(process);
                PostMessage(existing, BringToFrontMessage, IntPtr.Zero, IntPtr.Zero);
            }
        }
        return ownsMutex;
    }

    internal void ShowAtFront()
    {
        if (WindowState == FormWindowState.Minimized) WindowState = FormWindowState.Normal;
        TopMost = true;
        BringToFront();
        Activate();
        SetForegroundWindow(Handle);
        comment.Focus();
    }

    protected override void WndProc(ref Message message)
    {
        if (BringToFrontMessage != 0 && message.Msg == BringToFrontMessage) {
            ShowAtFront();
            return;
        }
        base.WndProc(ref message);
    }

    protected override void Dispose(bool disposing)
    {
        if (disposing) {
            if (ownsMutex) { mutex.ReleaseMutex(); ownsMutex = false; }
            files.Dispose();
        }
        base.Dispose(disposing);
    }

    private string Category { get { return (string)category.SelectedItem; } }

    private void Export(object sender, EventArgs e)
    {
        using (var dialog = new SaveFileDialog { Filter = "Report ZIP (*.zip)|*.zip",
            FileName = "BG2HD-" + report.Id + ".zip", AddExtension = true }) {
            if (dialog.ShowDialog(this) != DialogResult.OK) return;
            try { report.WriteZip(dialog.FileName, comment.Text, Category); status.Text = "Report ZIP saved."; }
            catch (Exception ex) { status.Text = "Could not save the report. " + ex.Message; }
        }
    }

    private async void Send(object sender, EventArgs e)
    {
        sending = true;
        send.Enabled = export.Enabled = false;
        status.Text = "Sending report…";
        string folder = Path.Combine(BetaReport.Data, "Reports");
        string path = Path.Combine(folder, report.Id + ".zip");
        try {
            Directory.CreateDirectory(folder);
            string body = report.Summary(comment.Text, Category);
            report.WriteZip(path, comment.Text, Category);
            var payload = new JavaScriptSerializer { MaxJsonLength = 2 * 1024 * 1024 }.Serialize(new {
                id = report.Id, summary = body, zip = Convert.ToBase64String(File.ReadAllBytes(path))
            });
            ServicePointManager.SecurityProtocol = SecurityProtocolType.Tls12;
            using (var handler = new HttpClientHandler { AllowAutoRedirect = false })
            using (var client = new HttpClient(handler) { Timeout = TimeSpan.FromSeconds(25) })
            using (var request = new HttpRequestMessage(HttpMethod.Post, BetaReport.Endpoint)) {
                request.Content = new StringContent(payload, Encoding.UTF8, "application/json");
                using (var response = await client.SendAsync(request)) {
                    if (!response.IsSuccessStatusCode) {
                        status.Text = (int)response.StatusCode == 429
                            ? "Too many reports. Try again later. Your ZIP is saved locally."
                            : "Send failed (" + (int)response.StatusCode + "). The ZIP is saved locally.";
                        return;
                    }
                }
            }
            status.Text = "Report accepted. Reference " + report.Id;
            send.Text = "Sent";
        } catch (Exception) {
            status.Text = File.Exists(path) ? "Send failed. The ZIP is saved locally. Try again."
                : "The report could not be saved. Try Save Report ZIP.";
        } finally {
            sending = false;
            send.Enabled = send.Text != "Sent";
            export.Enabled = true;
        }
    }
}

internal sealed class GameWatch : ApplicationContext
{
    private readonly Timer timer = new Timer { Interval = 200 };
    private readonly Process loader;
    private readonly DateTime started = DateTime.UtcNow;
    private Process game;
    private bool finished;
    private ReportWindow report;

    internal GameWatch(int loaderId)
    {
        try {
            loader = Process.GetProcessById(loaderId);
            RetainHandle(loader);
        } catch (ArgumentException) { }
        timer.Tick += Tick;
        timer.Start();
    }

    private void Open(uint? code, string place)
    {
        if (report != null) { report.ShowAtFront(); return; }
        var mutex = new Mutex(false, @"Local\BG2HD.Beta.Report");
        var next = new ReportWindow(new ReportSnapshot(game == null ? 0 : game.Id, place, started, code), mutex);
        if (!next.TryOpen()) { next.Dispose(); mutex.Dispose(); return; }
        report = next;
        next.Disposed += delegate { report = null; mutex.Dispose(); };
        next.Show();
    }

    private void Tick(object sender, EventArgs e)
    {
        if (finished) { if (report == null) ExitThread(); return; }
        if (game == null) {
            game = BetaReport.FindGame();
            if (game != null) RetainHandle(game);
        }
        if (game != null && game.HasExited) {
            uint code = ExitStatus(game);
            finished = true;
            if (code != 0) Open(code, "Game closed unexpectedly");
            return;
        }
        if (game == null && (loader == null || loader.HasExited)) {
            finished = true;
            uint code = loader == null ? 1U : ExitStatus(loader);
            if (code != 0) Open(code, "Starting game");
        }
    }

    private static void RetainHandle(Process process)
    {
        try { GC.KeepAlive(process.Handle); }
        catch (InvalidOperationException) { }
        catch (System.ComponentModel.Win32Exception) { }
    }

    private static uint ExitStatus(Process process)
    {
        try { return unchecked((uint)process.ExitCode); }
        catch (InvalidOperationException) { return 1; }
        catch (System.ComponentModel.Win32Exception) { return 1; }
    }

    protected override void Dispose(bool disposing)
    {
        if (disposing) {
            timer.Dispose();
            if (game != null) game.Dispose();
            if (loader != null) loader.Dispose();
            if (report != null) report.Dispose();
        }
        base.Dispose(disposing);
    }
}
