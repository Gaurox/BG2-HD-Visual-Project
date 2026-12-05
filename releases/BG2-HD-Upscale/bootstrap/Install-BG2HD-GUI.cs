using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Text;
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
                using (Stream iconSource = BG2HDGuiBackend.Resource("BG2HD.ico"))
                using (var icon = new Icon(iconSource))
                using (var form = new InstallerWindow(backend))
                {
                    form.Icon = icon;
                    Application.Run(form);
                }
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
    private static readonly Color Canvas = Color.FromArgb(20, 25, 34);
    private static readonly Color Chrome = Color.FromArgb(23, 28, 37);
    private static readonly Color Surface = Color.FromArgb(27, 34, 46);
    private static readonly Color Outline = Color.FromArgb(52, 64, 80);
    private static readonly Color SelectedSurface = Color.FromArgb(40, 38, 42);
    private static readonly Color SelectedOutline = Color.FromArgb(179, 139, 88);
    private static readonly Color Ink = Color.FromArgb(244, 241, 235);
    private static readonly Color Muted = Color.FromArgb(186, 194, 207);
    private static readonly Color Gold = Color.FromArgb(236, 193, 130);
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
    private readonly Label customHint = TextLabel("Core inclus. Les animations ajoutent leurs cartes HD.", Muted);
    private readonly Button install = ButtonFor("Installer BG2 HD", true);
    private readonly Button journal = ButtonFor("Journal d’installation  ▾");
    private readonly Label stage = TextLabel("En attente", Ink, true);
    private readonly Label percentage = TextLabel("", Gold, true);
    private readonly ProgressTrack progress = new ProgressTrack();
    private readonly TextBox transcript = new TextBox {
        Dock = DockStyle.Fill, Multiline = true, ReadOnly = true, ScrollBars = ScrollBars.Vertical
    };
    private readonly ConcurrentQueue<string> output = new ConcurrentQueue<string>();
    private readonly System.Windows.Forms.Timer progressTimer = new System.Windows.Forms.Timer { Interval = 300 };
    private readonly Image artwork;
    private TableLayoutPanel windowLayout;
    private Control modePanel;
    private Control progressPanel;
    private bool journalOpen;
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
        MinimumSize = new Size(920, 700);
        ClientSize = new Size(1060, 685);
        using (Stream source = BG2HDGuiBackend.Resource("startup.png"))
        using (Image image = Image.FromStream(source))
            artwork = new Bitmap(image);

        windowLayout = Grid(1, 0);
        Row(windowLayout, new Panorama(artwork), 264);
        Row(windowLayout, BuildSetup());
        Row(windowLayout, BuildFooter(), 62);
        transcript.BackColor = Canvas;
        transcript.ForeColor = Ink;
        transcript.Font = new Font("Consolas", 9);
        transcript.AccessibleName = "Journal d’installation";
        transcript.Margin = new Padding(38, 0, 38, 12);
        transcript.Visible = false;
        Row(windowLayout, transcript, 108);
        windowLayout.RowStyles[3].Height = 0;
        Controls.Add(windowLayout);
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
        complete.CheckedChanged += (sender, args) => {
            if (complete.Checked)
                custom.Checked = false;
        };
        custom.CheckedChanged += (sender, args) => {
            if (custom.Checked)
                complete.Checked = false;
            ShowMode();
        };
        journal.Click += (sender, args) => SetJournal(!journalOpen);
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
            ForeColor = primary ? Color.FromArgb(37, 23, 7) : Ink, UseVisualStyleBackColor = false,
            UseCompatibleTextRendering = true
        };
        button.FlatAppearance.BorderColor = primary ? Gold : Outline;
        button.FlatAppearance.MouseOverBackColor = primary ? Color.FromArgb(250, 211, 155) : Outline;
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
        var layout = new TableLayoutPanel {
            Dock = DockStyle.Fill, ColumnCount = columns, RowCount = rows, Margin = Padding.Empty
        };
        if (rows == 1)
            layout.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        return layout;
    }

    private static void Row(TableLayoutPanel layout, Control control, int height = 0)
    {
        int index = layout.RowCount++;
        layout.RowStyles.Add(height == 0 ? new RowStyle(SizeType.Percent, 100) : new RowStyle(SizeType.Absolute, height));
        layout.Controls.Add(control, 0, index);
    }

    private sealed class Panorama : Panel
    {
        private readonly Image image;

        internal Panorama(Image image)
        {
            this.image = image;
            Dock = DockStyle.Fill;
            Margin = Padding.Empty;
            AccessibleName = "BG2 HD Visual Project · Panorama d’Athkatla";
            DoubleBuffered = true;
            ResizeRedraw = true;
        }

        protected override void OnPaint(PaintEventArgs args)
        {
            if (ClientSize.Width == 0 || ClientSize.Height == 0)
                return;

            Graphics graphics = args.Graphics;
            Rectangle bounds = ClientRectangle;
            float scale = Math.Max((float)bounds.Width / image.Width, (float)bounds.Height / image.Height);
            float width = bounds.Width / scale;
            float height = bounds.Height / scale;
            graphics.InterpolationMode = InterpolationMode.HighQualityBicubic;
            graphics.DrawImage(image, bounds, (image.Width - width) / 2, (image.Height - height) * .64f,
                width, height, GraphicsUnit.Pixel);

            using (var shade = new LinearGradientBrush(bounds, Color.Transparent, Color.Transparent, 0f))
            {
                shade.InterpolationColors = new ColorBlend {
                    Positions = new[] { 0f, .22f, .56f, .82f, 1f },
                    Colors = new[] {
                        Color.FromArgb(238, 13, 18, 27), Color.FromArgb(196, 15, 20, 28),
                        Color.FromArgb(72, 15, 20, 28), Color.Transparent, Color.Transparent
                    }
                };
                graphics.FillRectangle(shade, bounds);
            }

            float dpi = graphics.DpiX / 96f;
            float left = 40 * dpi;
            float top = Math.Max(12 * dpi, (bounds.Height - 122 * dpi) / 2);
            graphics.TextRenderingHint = TextRenderingHint.AntiAliasGridFit;
            using (var titleFont = new Font("Georgia", 72 * dpi, FontStyle.Regular, GraphicsUnit.Pixel))
            using (var subtitleFont = new Font("Segoe UI", 15 * dpi, FontStyle.Bold, GraphicsUnit.Pixel))
            using (var title = new SolidBrush(Color.FromArgb(255, 241, 219)))
            using (var accent = new SolidBrush(Gold))
            {
                graphics.FillRectangle(accent, left, top, 34 * dpi, 2 * dpi);
                graphics.DrawString("BG2 HD", titleFont, title, left, top + 12 * dpi, StringFormat.GenericTypographic);
                graphics.DrawString("V I S U A L   P R O J E C T", subtitleFont, title,
                    left, top + 98 * dpi, StringFormat.GenericTypographic);
            }
            using (var line = new Pen(SelectedOutline))
                graphics.DrawLine(line, 0, bounds.Height - 1, bounds.Width, bounds.Height - 1);
        }
    }

    private static Label Heading(string text)
    {
        Label label = TextLabel(text, Ink, true);
        label.Font = new Font("Segoe UI Semibold", 13);
        return label;
    }

    private Control BuildSetup()
    {
        var columns = Grid(3, 1);
        columns.Padding = new Padding(38, 22, 38, 18);
        columns.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 53));
        columns.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 1));
        columns.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 47));
        columns.Controls.Add(BuildGame(), 0, 0);
        columns.Controls.Add(new Panel { Dock = DockStyle.Fill, BackColor = Outline, Margin = Padding.Empty }, 1, 0);

        var content = new Panel { Dock = DockStyle.Fill, Margin = new Padding(28, 0, 0, 0) };
        modePanel = BuildModes();
        progressPanel = BuildProgress();
        progressPanel.Visible = false;
        content.Controls.Add(modePanel);
        content.Controls.Add(progressPanel);
        columns.Controls.Add(content, 2, 0);
        return columns;
    }

    private Control BuildGame()
    {
        var layout = Grid(1, 0);
        layout.Padding = new Padding(0, 0, 28, 0);

        var heading = Grid(2, 1);
        heading.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        heading.ColumnStyles.Add(new ColumnStyle(SizeType.AutoSize));
        recheck.BackColor = Canvas;
        recheck.ForeColor = Muted;
        recheck.FlatAppearance.BorderSize = 0;
        recheck.Anchor = AnchorStyles.Right;
        heading.Controls.Add(Heading("Dossier du jeu"), 0, 0);
        heading.Controls.Add(recheck, 1, 0);
        Row(layout, heading, 34);

        var path = Grid(2, 1);
        path.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        path.ColumnStyles.Add(new ColumnStyle(SizeType.AutoSize));
        gamePath.Dock = DockStyle.None;
        gamePath.Anchor = AnchorStyles.Left | AnchorStyles.Right;
        gamePath.BorderStyle = BorderStyle.None;
        gamePath.BackColor = Surface;
        gamePath.ForeColor = Ink;
        gamePath.AccessibleName = "Dossier du jeu";
        gamePath.Margin = Padding.Empty;
        var field = Grid(1, 1);
        field.BackColor = Surface;
        field.BorderStyle = BorderStyle.FixedSingle;
        field.Padding = new Padding(8, 0, 8, 0);
        field.Margin = new Padding(3, 4, 3, 4);
        field.Controls.Add(gamePath, 0, 0);
        browse.Dock = DockStyle.Fill;
        browse.Margin = field.Margin;
        path.Controls.Add(field, 0, 0);
        path.Controls.Add(browse, 1, 0);
        Row(layout, path, 48);
        Row(layout, gameStatus, 36);
        Row(layout, eeexStatus, 48);

        var gameLanguage = Grid(3, 1);
        gameLanguage.ColumnStyles.Add(new ColumnStyle(SizeType.AutoSize));
        gameLanguage.ColumnStyles.Add(new ColumnStyle(SizeType.AutoSize));
        gameLanguage.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        gameLanguage.Controls.Add(new Label {
            Text = "Langue du jeu", AutoSize = true, Anchor = AnchorStyles.Left,
            Margin = new Padding(3, 0, 12, 0), ForeColor = Ink
        }, 0, 0);
        languages.Anchor = AnchorStyles.Left;
        languages.BackColor = Surface;
        languages.ForeColor = Ink;
        languages.FlatStyle = FlatStyle.Flat;
        languages.DrawMode = DrawMode.OwnerDrawFixed;
        languages.DrawItem += (sender, args) => {
            bool selected = (args.State & DrawItemState.Selected) != 0;
            using (var brush = new SolidBrush(selected ? Outline : Surface))
                args.Graphics.FillRectangle(brush, args.Bounds);
            if (args.Index >= 0)
                TextRenderer.DrawText(args.Graphics, languages.GetItemText(languages.Items[args.Index]),
                    languages.Font, args.Bounds, languages.Enabled ? Ink : Muted,
                    TextFormatFlags.Left | TextFormatFlags.VerticalCenter | TextFormatFlags.EndEllipsis);
            args.DrawFocusRectangle();
        };
        languages.AccessibleName = "Langue du jeu";
        gameLanguage.Controls.Add(languages, 1, 0);
        Row(layout, gameLanguage, 36);
        layout.RowStyles.Add(new RowStyle(SizeType.Percent, 100));
        layout.RowCount++;
        return layout;
    }

    private Control BuildModes()
    {
        var layout = Grid(1, 0);
        Row(layout, Heading("Type d’installation"), 34);
        Row(layout, ModeCard(complete, "Core du mod et toutes les familles disponibles."), 57);
        Row(layout, ModeCard(custom, "Choisir les familles et composants à installer."), 57);

        options.BackColor = Surface;
        options.ForeColor = Ink;
        options.BorderStyle = BorderStyle.FixedSingle;
        options.AccessibleName = "Familles et composants à installer";
        var selection = Grid(1, 0);
        Row(selection, customHint, 27);
        Row(selection, options);
        Row(layout, selection);
        ShowMode();
        return layout;
    }

    private static Control ModeCard(RadioButton mode, string description)
    {
        var card = Grid(1, 0);
        card.Margin = new Padding(3, 3, 3, 4);
        card.Padding = new Padding(8, 4, 10, 4);
        mode.FlatStyle = FlatStyle.Flat;
        mode.AutoSize = false;
        mode.Dock = DockStyle.Fill;
        mode.CheckAlign = ContentAlignment.MiddleCenter;
        mode.Margin = Padding.Empty;
        var title = TextLabel(mode.Text, Ink, true);
        title.Margin = Padding.Empty;
        mode.AccessibleName = mode.Text;
        mode.Text = "";
        var caption = Grid(2, 1);
        caption.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 21));
        caption.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        caption.Controls.Add(mode, 0, 0);
        caption.Controls.Add(title, 1, 0);
        var detail = TextLabel(description, Muted);
        detail.Margin = new Padding(21, 0, 0, 0);
        EventHandler select = (sender, args) => {
            if (!mode.Enabled)
                return;
            mode.Focus();
            mode.Checked = true;
        };
        title.Click += select;
        detail.Click += select;
        Row(card, caption);
        Row(card, detail);
        Action update = () => {
            card.BackColor = mode.Checked ? SelectedSurface : Surface;
            card.Invalidate();
        };
        mode.CheckedChanged += (sender, args) => update();
        card.Paint += (sender, args) => {
            using (var pen = new Pen(mode.Checked ? SelectedOutline : Outline))
                args.Graphics.DrawRectangle(pen, 0, 0, card.Width - 1, card.Height - 1);
        };
        update();
        return card;
    }

    private Control BuildProgress()
    {
        var layout = Grid(1, 0);
        var current = Grid(2, 1);
        current.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        current.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 58));
        percentage.TextAlign = ContentAlignment.MiddleRight;
        current.Controls.Add(stage, 0, 0);
        current.Controls.Add(percentage, 1, 0);
        Row(layout, Heading("Progression"), 34);
        Row(layout, current, 36);
        Row(layout, progress, 22);
        Row(layout, new Panel());
        return layout;
    }

    private sealed class ProgressTrack : Control
    {
        private readonly System.Windows.Forms.Timer animation = new System.Windows.Forms.Timer { Interval = 30 };
        private double? fraction = 0;
        private float position;

        internal ProgressTrack()
        {
            Dock = DockStyle.Fill;
            AccessibleName = "Progression de l’installation";
            AccessibleRole = AccessibleRole.ProgressBar;
            SetStyle(ControlStyles.UserPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw, true);
            animation.Tick += (sender, args) => {
                position = (position + 0.016f) % 1;
                Invalidate();
            };
        }

        internal void ShowProgress(double? value)
        {
            fraction = value;
            animation.Enabled = !value.HasValue;
            Invalidate();
        }

        protected override void OnPaint(PaintEventArgs args)
        {
            if (Width < 2 || Height < 2)
                return;
            Graphics graphics = args.Graphics;
            graphics.SmoothingMode = SmoothingMode.AntiAlias;
            float width = Width - 2;
            float height = Math.Min(8 * graphics.DpiY / 96, Math.Min(Height - 2, width));
            float top = (Height - height) / 2;
            using (var shape = new GraphicsPath())
            using (var rail = new SolidBrush(Outline))
            using (var fill = new SolidBrush(Gold))
            {
                shape.AddArc(1, top, height, height, 90, 180);
                shape.AddArc(1 + width - height, top, height, height, 270, 180);
                shape.CloseFigure();
                graphics.FillPath(rail, shape);
                GraphicsState state = graphics.Save();
                graphics.SetClip(shape);
                if (fraction.HasValue)
                    graphics.FillRectangle(fill, 1, top, (float)fraction.Value * width, height);
                else
                    graphics.FillRectangle(fill, 1 + width * (position * 1.24f - 0.24f), top, width * 0.24f, height);
                graphics.Restore(state);
            }
        }

        protected override void Dispose(bool disposing)
        {
            if (disposing)
                animation.Dispose();
            base.Dispose(disposing);
        }
    }

    private Control BuildFooter()
    {
        var footer = Grid(3, 1);
        footer.BackColor = Chrome;
        footer.Padding = new Padding(38, 8, 38, 8);
        footer.ColumnStyles.Add(new ColumnStyle(SizeType.AutoSize));
        footer.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        footer.ColumnStyles.Add(new ColumnStyle(SizeType.AutoSize));
        journal.BackColor = Chrome;
        journal.ForeColor = Muted;
        journal.FlatAppearance.BorderSize = 0;
        journal.Anchor = AnchorStyles.Left;
        install.Anchor = AnchorStyles.Right;
        footer.Controls.Add(journal, 0, 0);
        footer.Controls.Add(install, 2, 0);
        return footer;
    }

    private void SetJournal(bool open)
    {
        journalOpen = open;
        journal.Text = open ? "Journal d’installation  ▴" : "Journal d’installation  ▾";
        journal.AccessibleDescription = open ? "Journal affiché" : "Journal replié";
        float scale = CurrentAutoScaleDimensions.Height / 96f;
        windowLayout.SuspendLayout();
        windowLayout.RowStyles[0].Height = (open ? 192 : 264) * scale;
        windowLayout.RowStyles[3].Height = open ? 108 * scale : 0;
        transcript.Visible = open;
        windowLayout.ResumeLayout(true);
        if (open)
            transcript.ScrollToCaret();
    }

    private void ShowMode()
    {
        options.Parent.Visible = custom.Checked;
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
            SetJournal(true);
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
        modePanel.Visible = false;
        progressPanel.Visible = true;
        pending = 0;
        transcript.Clear();
        AppendLog("Dossier du jeu  " + root);
        ShowStage("Vérification avant l’installation…");
        progressTimer.Start();
        try
        {
            await Task.Run(() => backend.Install(root, full, selected, gameLanguage, download, localArchive, output.Enqueue));
            UpdateProgress();
            ShowProgress(1);
            stage.Text = "Installation terminée";
            stage.ForeColor = Gold;
            gameStatus.Text = "BG2 HD installé";
            installationComplete = true;
            install.Text = "Fermer";
        }
        catch (Exception exception)
        {
            UpdateProgress();
            ShowProgress(pending > 0 ? (double)started / pending : 0);
            stage.Text = "Installation interrompue";
            stage.ForeColor = Red;
            AppendLog("Installation interrompue. " + exception.Message);
            SetJournal(true);
        }
        finally
        {
            progressTimer.Stop();
            SetBusy(false);
        }
        if (!installationComplete)
        {
            await InspectAsync(root);
            progressPanel.Visible = false;
            modePanel.Visible = true;
        }
    }

    private void ShowStage(string message)
    {
        ShowProgress(null);
        stage.Text = message;
        stage.ForeColor = Ink;
    }

    private void ShowProgress(double? fraction)
    {
        progress.ShowProgress(fraction);
        percentage.Text = fraction.HasValue ? Math.Floor(100 * fraction.Value) + " %" : "";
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
                        ShowProgress(0);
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
                    ShowProgress((double)(started - 1) / pending);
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
