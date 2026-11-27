using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Drawing;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;

internal static class GuiProgram
{
    [DllImport("user32.dll")]
    private static extern bool SetProcessDPIAware();

    [STAThread]
    private static void Main()
    {
        SetProcessDPIAware();
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        bool firstInstance;
        using (var instance = new Mutex(true, @"Local\BG2HD-Graphical-Installer", out firstInstance))
        {
            if (!firstInstance)
            {
                MessageBox.Show("Une fenêtre d’installation BG2 HD est déjà ouverte.", "BG2 HD");
                return;
            }
            try
            {
                using (var backend = new BG2HDGuiBackend())
                using (var form = new InstallerWindow(backend))
                    Application.Run(form);
            }
            catch (Exception exception)
            {
                MessageBox.Show(exception.Message, "Installation BG2 HD", MessageBoxButtons.OK, MessageBoxIcon.Error);
            }
        }
    }
}

internal sealed class InstallerWindow : Form
{
    private static readonly Color Canvas = Color.FromArgb(22, 23, 29);
    private static readonly Color Surface = Color.FromArgb(31, 32, 40);
    private static readonly Color Ink = Color.FromArgb(246, 239, 223);
    private static readonly Color Muted = Color.FromArgb(194, 187, 176);
    private static readonly Color Gold = Color.FromArgb(229, 193, 128);
    private static readonly Color Red = Color.FromArgb(255, 164, 145);

    private readonly BG2HDGuiBackend backend;
    private readonly TextBox gamePath = new TextBox { ReadOnly = true, Dock = DockStyle.Fill };
    private readonly Button browse = ButtonFor("Parcourir…");
    private readonly Button recheck = ButtonFor("Revérifier");
    private readonly Label gameStatus = TextLabel("", Muted);
    private readonly Label eeexStatus = TextLabel("", Muted);
    private readonly RadioButton complete = new RadioButton { Text = "Complète", AutoSize = true, Checked = true };
    private readonly RadioButton custom = new RadioButton { Text = "Personnalisée", AutoSize = true };
    private readonly ComboBox languages = new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, Width = 112 };
    private readonly TreeView options = new TreeView { CheckBoxes = true, Dock = DockStyle.Fill, HideSelection = false };
    private readonly Label summary = TextLabel("", Ink);
    private readonly Label customHint = TextLabel("Le Core est inclus. Dépliez les familles pour affiner la sélection.", Muted);
    private readonly Button install = ButtonFor("Installer", true);
    private readonly Label stage = TextLabel("En attente", Ink, true);
    private readonly ProgressBar progress = new ProgressBar { Dock = DockStyle.Fill };
    private readonly TextBox transcript = new TextBox {
        Dock = DockStyle.Fill, Multiline = true, ReadOnly = true, ScrollBars = ScrollBars.Vertical
    };
    private readonly ConcurrentQueue<string> output = new ConcurrentQueue<string>();
    private readonly System.Windows.Forms.Timer progressTimer = new System.Windows.Forms.Timer { Interval = 300 };
    private readonly Image artwork;
    private BG2HDGuiBackend.GameState detected;
    private int pending;
    private int started;
    private bool busy;
    private bool installationComplete;
    private bool updatingChecks;

    internal InstallerWindow(BG2HDGuiBackend backend)
    {
        this.backend = backend;
        Text = "BG2 HD Visual Project — Installation";
        Font = new Font("Segoe UI", 10);
        BackColor = Canvas;
        ForeColor = Ink;
        StartPosition = FormStartPosition.CenterScreen;
        AutoScaleDimensions = new SizeF(96, 96);
        AutoScaleMode = AutoScaleMode.Dpi;
        MinimumSize = new Size(920, 660);
        ClientSize = new Size(1060, 695);
        using (Stream source = BG2HDGuiBackend.Resource("startup.png"))
        using (Image image = Image.FromStream(source))
            artwork = new Bitmap(image);

        var columns = Grid(2, 1);
        columns.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 49));
        columns.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 51));
        columns.Controls.Add(BuildActivity(), 0, 0);
        columns.Controls.Add(BuildSetup(), 1, 0);
        Controls.Add(columns);
        install.Enabled = false;
        AcceptButton = install;

        Shown += async (sender, args) => await DetectAsync();
        browse.Click += async (sender, args) => await BrowseAsync();
        recheck.Click += async (sender, args) => await InspectAsync(gamePath.Text);
        install.Click += async (sender, args) =>
        {
            if (installationComplete)
                Close();
            else
                await InstallAsync();
        };
        custom.CheckedChanged += (sender, args) => ShowMode();
        languages.SelectedIndexChanged += (sender, args) => UpdateControls();
        options.AfterCheck += UpdateChecks;
        progressTimer.Tick += (sender, args) => UpdateProgress();
        FormClosing += (sender, args) => args.Cancel = busy;
    }

    private static Button ButtonFor(string caption, bool primary = false)
    {
        var button = new Button {
            Text = caption, AutoSize = true, FlatStyle = FlatStyle.Flat,
            Padding = new Padding(12, 4, 12, 4), BackColor = primary ? Gold : Surface,
            ForeColor = primary ? Canvas : Ink, UseVisualStyleBackColor = false
        };
        button.FlatAppearance.BorderColor = primary ? Gold : Color.FromArgb(88, 82, 77);
        return button;
    }

    private static Label TextLabel(string caption, Color color, bool bold = false)
    {
        return new Label {
            Text = caption, ForeColor = color, AutoSize = false, Dock = DockStyle.Fill,
            Font = new Font("Segoe UI", 10, bold ? FontStyle.Bold : FontStyle.Regular),
            TextAlign = ContentAlignment.MiddleLeft, AutoEllipsis = true
        };
    }

    private static TableLayoutPanel Grid(int columns, int rows)
    {
        return new TableLayoutPanel {
            Dock = DockStyle.Fill, ColumnCount = columns, RowCount = rows, Margin = Padding.Empty
        };
    }

    private static void Row(TableLayoutPanel layout, Control control, int height = 0)
    {
        int index = layout.RowCount++;
        layout.RowStyles.Add(height == 0 ? new RowStyle(SizeType.Percent, 100) : new RowStyle(SizeType.Absolute, height));
        layout.Controls.Add(control, 0, index);
    }

    private Control BuildActivity()
    {
        var left = Grid(1, 2);
        left.BackColor = Surface;
        var heroRow = new RowStyle(SizeType.Absolute, 290);
        left.RowStyles.Add(heroRow);
        left.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        var hero = new PictureBox {
            Image = artwork, SizeMode = PictureBoxSizeMode.Zoom, Dock = DockStyle.Fill, Margin = Padding.Empty
        };
        left.Controls.Add(hero, 0, 0);
        left.SizeChanged += (sender, args) => heroRow.Height = left.ClientSize.Width * 9f / 16f;

        var activity = Grid(1, 0);
        activity.Padding = new Padding(20, 12, 20, 18);
        Row(activity, TextLabel("Progression", Gold, true), 29);
        Row(activity, stage, 34);
        Row(activity, progress, 19);
        Row(activity, TextLabel("Journal d’installation", Muted, true), 38);
        transcript.BackColor = Canvas;
        transcript.ForeColor = Ink;
        transcript.Font = new Font("Consolas", 9);
        Row(activity, transcript);
        left.Controls.Add(activity, 0, 1);
        return left;
    }

    private Control BuildSetup()
    {
        var layout = Grid(1, 0);
        layout.Padding = new Padding(26, 19, 26, 18);
        Label heading = TextLabel("Installer BG2 HD", Ink, true);
        heading.Font = new Font("Segoe UI", 21, FontStyle.Bold);
        Row(layout, heading, 49);
        Row(layout, TextLabel("Dossier du jeu", Gold, true), 28);
        var path = Grid(2, 1);
        path.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        path.ColumnStyles.Add(new ColumnStyle(SizeType.AutoSize));
        gamePath.BackColor = Surface;
        gamePath.ForeColor = Ink;
        gamePath.AccessibleName = "Dossier du jeu";
        gamePath.Margin = new Padding(3, 7, 3, 3);
        path.Controls.Add(gamePath, 0, 0);
        path.Controls.Add(browse, 1, 0);
        Row(layout, path, 40);
        Row(layout, gameStatus, 44);
        Row(layout, eeexStatus, 44);

        var gameLanguage = new FlowLayoutPanel { Dock = DockStyle.Fill, WrapContents = false };
        gameLanguage.Controls.Add(new Label {
            Text = "Langue du jeu", AutoSize = true, Margin = new Padding(3, 7, 12, 3), ForeColor = Muted
        });
        languages.AccessibleName = "Langue du jeu";
        gameLanguage.Controls.Add(languages);
        Row(layout, gameLanguage, 36);
        Row(layout, TextLabel("Type d’installation", Gold, true), 30);
        var modes = new FlowLayoutPanel { Dock = DockStyle.Fill };
        complete.Margin = new Padding(3, 4, 20, 3);
        modes.Controls.Add(complete);
        modes.Controls.Add(custom);
        Row(layout, modes, 33);
        summary.TextAlign = ContentAlignment.TopLeft;
        summary.Padding = new Padding(2, 6, 0, 0);
        options.BackColor = Surface;
        options.ForeColor = Ink;
        options.AccessibleName = "Familles et composants à installer";
        var selection = new Panel { Dock = DockStyle.Fill, Margin = new Padding(0, 0, 0, 5) };
        var customOptions = Grid(1, 0);
        Row(customOptions, customHint, 25);
        Row(customOptions, options);
        selection.Controls.Add(summary);
        selection.Controls.Add(customOptions);
        Row(layout, selection);
        var footer = new FlowLayoutPanel {
            Dock = DockStyle.Fill, FlowDirection = FlowDirection.RightToLeft, WrapContents = false
        };
        footer.Controls.Add(install);
        footer.Controls.Add(recheck);
        Row(layout, footer, 46);
        ShowMode();
        return layout;
    }

    private void ShowMode()
    {
        if (options.Parent != null)
            options.Parent.Visible = custom.Checked;
        summary.Visible = !custom.Checked;
    }

    private void FillOptions(string root)
    {
        var catalog = BG2HDGuiBackend.Options(root);
        var components = BG2HDGuiBackend.Components(root);
        var ids = new HashSet<int>(components.Select(component => component.id));
        options.BeginUpdate();
        try
        {
            options.Nodes.Clear();
            foreach (var option in catalog.options)
            {
                var family = new TreeNode(option.name);
                if (!string.IsNullOrEmpty(option.match))
                {
                    foreach (var component in components.Where(item => Regex.IsMatch(item.label, option.match))
                        .OrderBy(item => item.label, StringComparer.OrdinalIgnoreCase))
                        family.Nodes.Add(new TreeNode(component.name) { Tag = new[] { component.id } });
                    if (family.Nodes.Count == 0)
                        continue;
                }
                else if (option.key == "ui")
                {
                    foreach (var entry in catalog.interface_options.Where(item => ids.Contains(item.component)))
                        family.Nodes.Add(new TreeNode(entry.name) { Tag = new[] { entry.component } });
                    if (family.Nodes.Count == 0)
                        continue;
                }
                else
                {
                    int[] available = option.components.Where(ids.Contains).ToArray();
                    if (available.Length != option.components.Length)
                        continue;
                    family.Tag = available;
                }
                options.Nodes.Add(family);
            }
        }
        finally { options.EndUpdate(); }
        summary.Text = "Core du mod et toutes les familles disponibles\n\n" +
            string.Join("\n", options.Nodes.Cast<TreeNode>().Select(node => "•  " + node.Text));
    }

    private void UpdateChecks(object sender, TreeViewEventArgs args)
    {
        if (updatingChecks)
            return;
        updatingChecks = true;
        try
        {
            foreach (TreeNode child in args.Node.Nodes)
                child.Checked = args.Node.Checked;
            TreeNode parent = args.Node.Parent;
            if (parent != null)
                parent.Checked = parent.Nodes.Cast<TreeNode>().All(child => child.Checked);
        }
        finally { updatingChecks = false; }
    }

    private int[] SelectedComponents()
    {
        return options.Nodes.Cast<TreeNode>()
            .SelectMany(node => node.Nodes.Count == 0 ? new[] { node } : node.Nodes.Cast<TreeNode>())
            .Where(node => node.Checked).SelectMany(node => (int[])node.Tag).ToArray();
    }

    private async Task DetectAsync()
    {
        SetBusy(true);
        gameStatus.Text = "Recherche de Baldur’s Gate II: Enhanced Edition…";
        string found = null;
        try { found = await Task.Run((Func<string>)BG2HDGuiBackend.FindGame); }
        catch (Exception exception) { AppendLog(exception.Message); }
        finally { SetBusy(false); }
        await InspectAsync(found);
    }

    private async Task BrowseAsync()
    {
        using (var dialog = new FolderBrowserDialog {
            Description = "Sélectionnez le dossier contenant Baldur.exe et chitin.key.",
            SelectedPath = gamePath.Text, ShowNewFolderButton = false
        })
            if (dialog.ShowDialog(this) == DialogResult.OK)
                await InspectAsync(dialog.SelectedPath);
    }

    private async Task InspectAsync(string root)
    {
        SetBusy(true);
        bool sameFolder = string.Equals(gamePath.Text, root, StringComparison.OrdinalIgnoreCase);
        if (!sameFolder)
        {
            transcript.Clear();
            options.Nodes.Clear();
            summary.Text = "";
        }
        gamePath.Text = root ?? "";
        detected = null;
        eeexStatus.Text = "";
        eeexStatus.ForeColor = Muted;
        languages.Items.Clear();
        try
        {
            if (!BG2HDGuiBackend.IsGame(root))
            {
                gameStatus.Text = "Jeu introuvable. Sélectionnez son dossier.";
                return;
            }
            if (!BG2HDGuiBackend.HasPackage(root))
            {
                gameStatus.Text = "Jeu détecté. Extrayez le paquet BG2 HD dans ce dossier, puis revérifiez.";
                return;
            }
            gameStatus.Text = "Vérification du jeu et d’EEex…";
            BG2HDGuiBackend.GameState state = await Task.Run(() => backend.Inspect(root));
            root = state.game_root;
            gamePath.Text = root;
            if (!sameFolder || options.Nodes.Count == 0)
                FillOptions(root);
            string game = state.game_state == "bg2hd-steam-shim-installed" ? "BG2 HD déjà installé"
                : state.game_state == "steam-repaired-bg2hd" ? "Jeu Steam réparé"
                : "Version Steam compatible";
            gameStatus.Text = game + (state.visual_cxx_available ? "" : " · Visual C++ x64 requis");
            string eeex;
            switch (state.eeex_state)
            {
                case "compatible": eeex = "compatible"; break;
                case "absent": eeex = "absent · installation proposée"; break;
                case "inactive": eeex = "désinstallé · réinstallation proposée"; break;
                case "partial": eeex = "installation partielle · réparez EEex puis revérifiez"; break;
                default: eeex = "version requise incompatible avec celle installée"; break;
            }
            eeexStatus.Text = "EEex " + state.eeex_required_version + "  ·  " + eeex;
            FillLanguages(root, state.game_language);
            detected = state;
        }
        catch (Exception exception)
        {
            gameStatus.Text = "Vérification impossible. Consultez le journal.";
            AppendLog(exception.Message);
        }
        finally { SetBusy(false); }
    }

    private void FillLanguages(string root, string configured)
    {
        if (!string.IsNullOrEmpty(configured))
        {
            languages.Items.Add(configured);
            languages.SelectedIndex = 0;
            return;
        }
        foreach (string code in BG2HDGuiBackend.GameLanguages(root))
            languages.Items.Add(code);
        string preferred = CultureInfo.CurrentUICulture.Name.Replace('-', '_');
        languages.SelectedItem = languages.Items.Cast<string>().FirstOrDefault(
            code => code.Equals(preferred, StringComparison.OrdinalIgnoreCase)) ??
            languages.Items.Cast<string>().FirstOrDefault(code => code.Equals("en_US", StringComparison.OrdinalIgnoreCase));
        if (languages.SelectedIndex < 0 && languages.Items.Count > 0)
            languages.SelectedIndex = 0;
    }

    private void SetBusy(bool value)
    {
        busy = value;
        UpdateControls();
    }

    private void UpdateControls()
    {
        bool editable = !busy && !installationComplete;
        browse.Enabled = editable;
        recheck.Enabled = editable && gamePath.Text.Length > 0;
        complete.Enabled = custom.Enabled = options.Enabled = editable && detected != null;
        languages.Enabled = editable && detected != null && detected.game_language == null;
        bool canInstall = detected != null && detected.visual_cxx_available
            && languages.SelectedIndex >= 0
            && (detected.eeex_state == "compatible" || detected.eeex_state == "absent" || detected.eeex_state == "inactive");
        install.Enabled = !busy && (installationComplete || canInstall);
    }

    private async Task InstallAsync()
    {
        string localArchive = null;
        bool download = false;
        if (detected.eeex_state != "compatible")
        {
            var answer = MessageBox.Show(this,
                "Télécharger et ouvrir l’installateur officiel d’EEex " + detected.eeex_required_version + " ?\n\n" +
                "Sélectionnez le dossier du jeu indiqué dans BG2 HD. Au menu des composants EEex, saisissez 1 pour « Minimal ».\n\n" +
                "Choisissez Non pour utiliser l’installateur officiel déjà téléchargé.",
                "Installer EEex", MessageBoxButtons.YesNoCancel, MessageBoxIcon.Question);
            if (answer == DialogResult.Cancel)
                return;
            download = answer == DialogResult.Yes;
            if (!download)
            {
                using (var dialog = new OpenFileDialog {
                    Title = "Sélectionner l’installateur officiel EEex", Filter = "Installateur EEex|EEex-*.exe",
                    CheckFileExists = true
                })
                {
                    if (dialog.ShowDialog(this) != DialogResult.OK)
                        return;
                    localArchive = dialog.FileName;
                }
            }
        }

        string root = gamePath.Text;
        bool full = complete.Checked;
        int[] selected = SelectedComponents();
        string gameLanguage = (string)languages.SelectedItem;
        SetBusy(true);
        pending = 0;
        transcript.Clear();
        AppendLog("Dossier du jeu  " + root);
        ShowStage("Vérification avant l’installation…");
        progressTimer.Start();
        try
        {
            await Task.Run(() => backend.Install(root, full, selected, gameLanguage, download, localArchive, output.Enqueue));
            UpdateProgress();
            progress.Style = ProgressBarStyle.Continuous;
            progress.Value = progress.Maximum;
            stage.Text = "Installation terminée";
            stage.ForeColor = Gold;
            gameStatus.Text = "BG2 HD installé";
            installationComplete = true;
            install.Text = "Fermer";
        }
        catch (Exception exception)
        {
            UpdateProgress();
            progress.Style = ProgressBarStyle.Continuous;
            stage.Text = "Installation interrompue";
            stage.ForeColor = Red;
            AppendLog(exception.Message);
        }
        finally
        {
            progressTimer.Stop();
            SetBusy(false);
        }
        if (!installationComplete)
            await InspectAsync(root);
    }

    private void ShowStage(string message)
    {
        progress.Style = ProgressBarStyle.Marquee;
        stage.Text = message;
        stage.ForeColor = Ink;
    }

    private void UpdateProgress()
    {
        string line;
        var batch = new StringBuilder();
        while (output.TryDequeue(out line))
        {
            if (line.StartsWith("@@BG2HD|", StringComparison.Ordinal))
            {
                string[] fields = line.Split('|');
                pending = 0;
                switch (fields[1])
                {
                    case "prepare": ShowStage("Préparation du paquet…"); break;
                    case "eeex":
                        ShowStage("Préparation d’EEex " + detected.eeex_required_version + "…");
                        break;
                    case "eeex-install":
                        ShowStage("EEex " + detected.eeex_required_version + "  ·  1] Minimal");
                        eeexStatus.Text = "Dans le menu EEex, saisissez 1 (Minimal).\nUtilisez le dossier du jeu indiqué ci-dessus.";
                        eeexStatus.ForeColor = Gold;
                        break;
                    case "eeex-ready":
                        ShowStage("EEex vérifié…");
                        eeexStatus.Text = "EEex " + detected.eeex_required_version + "  ·  compatible";
                        eeexStatus.ForeColor = Muted;
                        break;
                    case "weidu":
                        pending = int.Parse(fields[2], CultureInfo.InvariantCulture);
                        started = 0;
                        progress.Style = ProgressBarStyle.Continuous;
                        progress.Maximum = pending;
                        progress.Value = 0;
                        stage.Text = "Démarrage de WeiDU…";
                        break;
                    case "refresh": ShowStage("Actualisation de l’ouverture des cartes…"); break;
                    case "verify": ShowStage("Vérification de l’installation…"); break;
                }
            }
            else if (!string.IsNullOrWhiteSpace(line))
            {
                batch.AppendLine(line);
                if (pending > 0 && started < pending && line.StartsWith("Installing [", StringComparison.Ordinal))
                {
                    started++;
                    progress.Value = started - 1;
                    stage.Text = "WeiDU  ·  Composant " + started + " sur " + pending + " en cours";
                }
            }
        }
        if (batch.Length > 0)
            AppendLog(batch.ToString().TrimEnd());
    }

    private void AppendLog(string message)
    {
        transcript.AppendText(message + Environment.NewLine);
        const int retainedCharacters = 45000;
        if (transcript.TextLength > retainedCharacters)
            transcript.Text = transcript.Text.Substring(transcript.TextLength - retainedCharacters);
        transcript.SelectionStart = transcript.TextLength;
        transcript.ScrollToCaret();
    }

    protected override void Dispose(bool disposing)
    {
        if (disposing)
        {
            progressTimer.Dispose();
            artwork.Dispose();
        }
        base.Dispose(disposing);
    }
}
