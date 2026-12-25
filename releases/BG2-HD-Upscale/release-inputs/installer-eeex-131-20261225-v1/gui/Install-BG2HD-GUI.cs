using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Text;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;

internal static class GuiProgram
{
    // One binary, two names: the same file is shipped as Install-BG2HD-GUI.exe and Uninstall-BG2HD-GUI.exe.
    private static readonly bool Uninstalling = Path.GetFileName(Application.ExecutablePath)
        .StartsWith("Uninstall", StringComparison.OrdinalIgnoreCase);

    // All icon sizes come from the package file; the icon of this program is the fallback.
    private static Icon WindowIcon()
    {
        try { return new Icon(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "bg2hd", "startup", "BG2HD.ico")); }
        catch (Exception exception)
        {
            if (!(exception is IOException || exception is ArgumentException || exception is UnauthorizedAccessException)) throw;
            return Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        }
    }

    [STAThread]
    private static void Main()
    {
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        bool firstInstance;
        using (var instance = new Mutex(true, @"Local\BG2HD-Graphical-Installer", out firstInstance))
        {
            if (!firstInstance)
            {
                MessageBox.Show(BG2HDLocalization.Text(BG2HDLocalization.Preference() ?? BG2HDLocalization.SystemLocale,
                    Uninstalling ? "busyUninstaller" : "busyWindow"), "BG2 HD");
                return;
            }
            try
            {
                var backend = new BG2HDGuiBackend();
                using (Icon icon = WindowIcon())
                using (var form = new InstallerWindow(backend, Uninstalling))
                {
                    form.Icon = icon;
                    Application.Run(form);
                }
            }
            catch (Exception exception)
            {
                MessageBox.Show(exception.Message, "BG2 HD", MessageBoxButtons.OK, MessageBoxIcon.Error);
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
    private readonly bool uninstalling;
    private readonly TextBox gamePath = new TextBox { ReadOnly = true, Dock = DockStyle.Fill };
    private readonly Button browse = ButtonFor("Parcourir…");
    private readonly Button recheck = ButtonFor("Revérifier");
    private readonly Label gameStatus = TextLabel("", Muted);
    private readonly Label eeexStatus = TextLabel("", Muted);
    private readonly RadioButton complete = new RadioButton { AutoSize = true, Checked = true };
    private readonly RadioButton custom = new RadioButton { AutoSize = true };
    private readonly ComboBox languages = new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, Width = 178, DropDownWidth = 240 };
    private readonly ComboBox uiLanguages = new ComboBox { DropDownStyle = ComboBoxStyle.DropDownList, Width = 178 };
    private readonly Dictionary<Control, string> captions = new Dictionary<Control, string>();
    private string uiChoice = BG2HDLocalization.Preference();
    private string locale = BG2HDLocalization.SystemLocale;
    private readonly TreeView options = new TreeView { CheckBoxes = true, Dock = DockStyle.Fill, HideSelection = false };
    private TreeNode creatureSprites;
    private TreeNode creatureInterpolation;
    private readonly Label customHint = TextLabel("Core inclus. Les animations ajoutent leurs cartes HD.", Muted);
    private readonly Button install = ButtonFor("", true);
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
    private bool updatingLanguage;

    // The banner is a plain file of the package. The window still opens without it.
    private static Bitmap LoadArtwork()
    {
        string path = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "bg2hd", "startup", "BG2HD-Installer.png");
        try
        {
            using (Image image = Image.FromFile(path))
                return new Bitmap(image);
        }
        catch (Exception exception)
        {
            if (!(exception is IOException || exception is OutOfMemoryException || exception is UnauthorizedAccessException)) throw;
            var plain = new Bitmap(1920, 1080);
            using (Graphics graphics = Graphics.FromImage(plain))
                graphics.Clear(Canvas);
            return plain;
        }
    }

    internal InstallerWindow(BG2HDGuiBackend backend, bool uninstalling)
    {
        this.backend = backend;
        this.uninstalling = uninstalling;
        locale = uiChoice ?? BG2HDLocalization.SystemLocale;
        Text = "BG2 HD Visual Project — Installation";
        Font = new Font("Segoe UI", 10);
        BackColor = Canvas;
        ForeColor = Ink;
        StartPosition = FormStartPosition.CenterScreen;
        AutoScaleDimensions = new SizeF(96, 96);
        AutoScaleMode = AutoScaleMode.Dpi;
        MinimumSize = new Size(920, 700);
        ClientSize = new Size(1060, 685);
        artwork = LoadArtwork();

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

        Bind(browse, "browse");
        Bind(recheck, "recheck");
        Bind(customHint, "coreHint");
        stage.Text = T("waiting");
        ApplyLanguage(null);
        uiLanguages.SelectedIndexChanged += async (sender, args) =>
        {
            if (updatingLanguage) return;
            string choice = uiLanguages.SelectedIndex <= 0 ? null : BG2HDLocalization.Locales[uiLanguages.SelectedIndex - 1];
            if (choice == uiChoice) return;
            uiChoice = choice;
            try { BG2HDLocalization.SavePreference(choice); }
            catch (IOException exception) { AppendLog(exception.Message); }
            catch (UnauthorizedAccessException exception) { AppendLog(exception.Message); }
            ApplyLanguage(detected);
            await InspectAsync(gamePath.Text);
        };

        Shown += async (sender, args) => await DetectAsync();
        browse.Click += async (sender, args) => await BrowseAsync();
        recheck.Click += async (sender, args) => await InspectAsync(gamePath.Text);
        install.Click += async (sender, args) =>
        {
            if (OffersClose())
                Close();
            else if (uninstalling)
                await UninstallAsync();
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
        options.BeforeCheck += (sender, args) =>
        {
            if (args.Node == creatureInterpolation && !creatureSprites.Checked && !args.Node.Checked)
                args.Cancel = true;
        };
        options.AfterCheck += UpdateChecks;
        progressTimer.Tick += (sender, args) => UpdateProgress();
        FormClosing += (sender, args) => args.Cancel = busy;
    }

    private string T(string key, params object[] values)
    {
        return BG2HDLocalization.Text(locale, key, values);
    }

    private Control Bind(Control control, string key)
    {
        captions.Add(control, key);
        control.Text = T(key);
        return control;
    }

    private void ApplyLanguage(BG2HDGuiBackend.GameState state)
    {
        locale = uiChoice ?? BG2HDLocalization.Match(state == null ? null : state.profile_language ?? state.game_language)
            ?? BG2HDLocalization.SystemLocale;
        Text = "BG2 HD Visual Project — " + T(uninstalling ? "uninstall" : "installation");
        foreach (var caption in captions) caption.Key.Text = T(caption.Value);
        string automatic = T("automatic");
        if (!Equals(uiLanguages.Items[0], automatic))
        {
            int selected = uiLanguages.SelectedIndex;
            updatingLanguage = true;
            try
            {
                uiLanguages.Items[0] = automatic;
                uiLanguages.SelectedIndex = selected;
            }
            finally { updatingLanguage = false; }
        }
        gamePath.AccessibleName = T("gameFolder");
        languages.AccessibleName = T("gameLanguage");
        uiLanguages.AccessibleName = T("uiLanguage");
        options.AccessibleName = T("customHelp");
        progress.AccessibleName = T("progress");
        transcript.AccessibleName = T(uninstalling ? "uninstallJournal" : "journal");
        SetJournal(journalOpen);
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
        heading.Controls.Add(Bind(Heading(""), "gameFolder"), 0, 0);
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
        Row(layout, gameStatus, uninstalling ? 48 : 36);
        Row(layout, eeexStatus, 48);

        if (!uninstalling)
            Row(layout, BuildGameLanguage(), 32);
        var uiLanguage = new FlowLayoutPanel { Dock = DockStyle.Fill, WrapContents = false, Margin = Padding.Empty };
        uiLanguage.Controls.Add(Bind(new Label { AutoSize = true, Margin = new Padding(3, 5, 12, 0),
            ForeColor = Ink }, "uiLanguage"));
        uiLanguages.FlatStyle = FlatStyle.Flat;
        uiLanguages.BackColor = Surface;
        uiLanguages.ForeColor = Ink;
        uiLanguages.Items.Add(T("automatic"));
        foreach (string code in BG2HDLocalization.Locales)
            uiLanguages.Items.Add(BG2HDLocalization.Text(code, "native"));
        uiLanguages.SelectedIndex = Array.IndexOf(BG2HDLocalization.Locales, uiChoice) + 1;
        uiLanguage.Controls.Add(uiLanguages);
        Row(layout, uiLanguage, 32);
        if (uninstalling)
            Row(layout, Bind(TextLabel("", Muted), "closeBeforeUninstall"), 56);
        Row(layout, new Panel());
        return layout;
    }

    private Control BuildGameLanguage()
    {
        var gameLanguage = Grid(3, 1);
        gameLanguage.ColumnStyles.Add(new ColumnStyle(SizeType.AutoSize));
        gameLanguage.ColumnStyles.Add(new ColumnStyle(SizeType.AutoSize));
        gameLanguage.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        gameLanguage.Controls.Add(Bind(new Label { AutoSize = true, Anchor = AnchorStyles.Left,
            Margin = new Padding(3, 0, 12, 0), ForeColor = Ink
        }, "gameLanguage"), 0, 0);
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
            {
                string code = languages.GetItemText(languages.Items[args.Index]);
                string match = BG2HDLocalization.Match(code);
                string name = match == null ? code : BG2HDLocalization.Text(match, "native") + " · " + code;
                TextRenderer.DrawText(args.Graphics, name,
                    languages.Font, args.Bounds, languages.Enabled ? Ink : Muted,
                    TextFormatFlags.Left | TextFormatFlags.VerticalCenter | TextFormatFlags.EndEllipsis);
            }
            args.DrawFocusRectangle();
        };
        languages.AccessibleName = "Langue du jeu";
        gameLanguage.Controls.Add(languages, 1, 0);
        return gameLanguage;
    }

    private Control BuildModes()
    {
        var layout = Grid(1, 0);
        if (uninstalling)
        {
            Row(layout, Bind(Heading(""), "uninstall"), 34);
            Row(layout, ModeCard(complete, "keepEeex", "keepEeexTitle"), 82);
            Row(layout, ModeCard(custom, "removeEeex", "restoreVanillaTitle"), 82);
            Row(layout, new Panel());
            return layout;
        }
        Row(layout, Bind(Heading(""), "installType"), 34);
        Row(layout, ModeCard(complete, "completeHelp", "complete"), 57);
        Row(layout, ModeCard(custom, "customHelp", "custom"), 57);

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

    private Control ModeCard(RadioButton mode, string description, string titleKey)
    {
        var card = Grid(1, 0);
        card.Margin = new Padding(3, 3, 3, 4);
        card.Padding = new Padding(8, 4, 10, 4);
        mode.FlatStyle = FlatStyle.Flat;
        mode.AutoSize = false;
        mode.Dock = DockStyle.Fill;
        mode.CheckAlign = ContentAlignment.MiddleCenter;
        mode.Margin = Padding.Empty;
        // The label carries the translated title; the radio button itself stays without text.
        var title = (Label)Bind(TextLabel("", Ink, true), titleKey);
        title.Margin = Padding.Empty;
        mode.Text = "";
        mode.AccessibleName = title.Text;
        title.TextChanged += (sender, args) => mode.AccessibleName = title.Text;
        var caption = Grid(2, 1);
        caption.ColumnStyles.Add(new ColumnStyle(SizeType.Absolute, 21));
        caption.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100));
        caption.Controls.Add(mode, 0, 0);
        caption.Controls.Add(title, 1, 0);
        var detail = (Label)Bind(TextLabel("", Muted), description);
        detail.Margin = new Padding(21, 0, 0, 0);
        if (uninstalling)
            detail.AutoEllipsis = false;
        EventHandler select = (sender, args) => {
            if (!mode.Enabled)
                return;
            mode.Focus();
            mode.Checked = true;
        };
        title.Click += select;
        detail.Click += select;
        card.Click += select;
        Row(card, caption, uninstalling ? 25 : 0);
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
        Row(layout, Bind(Heading(""), "progress"), 34);
        if (uninstalling)
            stage.AutoEllipsis = false;
        Row(layout, current, uninstalling ? 56 : 36);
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
        string title = T(uninstalling ? "uninstallJournal" : "journal");
        journal.Text = title + (open ? "  ▴" : "  ▾");
        journal.AccessibleDescription = title;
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
        if (!uninstalling)
            options.Parent.Visible = custom.Checked;
    }

    private void FillOptions(string root)
    {
        var catalog = BG2HDGuiBackend.Options(root);
        var components = BG2HDGuiBackend.Components(root);
        var translations = BG2HDGuiBackend.ComponentNames(root, locale);
        var ids = new HashSet<int>(components.Select(component => component.id));
        options.BeginUpdate();
        try
        {
            options.Nodes.Clear();
            creatureSprites = creatureInterpolation = null;
            foreach (var option in catalog.options)
            {
                var family = new TreeNode(T(FamilyLabel(option.key)));
                if (!string.IsNullOrEmpty(option.match))
                {
                    foreach (var component in components.Where(item => Regex.IsMatch(item.label, option.match))
                        .OrderBy(item => item.label, StringComparer.OrdinalIgnoreCase))
                    {
                        string name;
                        if (!translations.TryGetValue(component.id, out name)) name = component.name;
                        family.Nodes.Add(new TreeNode(name) { Tag = new[] { component.id } });
                    }
                    if (family.Nodes.Count == 0)
                        continue;
                }
                else if (option.choices != null || option.key == "ui")
                {
                    var entries = option.choices ?? catalog.interface_options;
                    foreach (var entry in entries.Where(item => ids.Contains(item.component)))
                    {
                        string name;
                        if (option.key == "custom-animations")
                        {
                            string description = T(entry.area);
                            name = entry.area + " · " + (description == entry.area ? entry.name : description);
                        }
                        else if (!translations.TryGetValue(entry.component, out name))
                        {
                            name = entry.name;
                        }
                        family.Nodes.Add(new TreeNode(name) { Tag = new[] { entry.component } });
                    }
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
                if (option.key == "sprites")
                {
                    creatureSprites = family;
                    creatureInterpolation = new TreeNode(T("spriteInterpolation")) { ForeColor = Muted, Tag = new int[0] };
                    options.Nodes.Add(creatureInterpolation);
                }
            }
        }
        finally { options.EndUpdate(); }
    }

    private static string FamilyLabel(string key)
    {
        switch (key)
        {
            case "custom-animations": return "animations";
            case "ui": return "interface";
            case "descriptions": return "itemDescriptions";
            case "map-opening": return "mapOpening";
            default: return key;
        }
    }

    private void UpdateChecks(object sender, TreeViewEventArgs args)
    {
        if (updatingChecks)
            return;
        updatingChecks = true;
        options.BeginUpdate();
        try
        {
            if (creatureInterpolation != null)
            {
                if (!creatureSprites.Checked && creatureInterpolation.Checked)
                    creatureInterpolation.Checked = false;
                creatureInterpolation.ForeColor = creatureSprites.Checked ? options.ForeColor : Muted;
            }
            bool selected = args.Node.Checked;
            var changed = new HashSet<int>(ComponentNodes(args.Node).SelectMany(node => (int[])node.Tag));
            foreach (TreeNode family in options.Nodes)
            {
                if (family.Nodes.Count == 0)
                    continue;
                var children = family.Nodes.Cast<TreeNode>();
                foreach (TreeNode child in children)
                {
                    var components = (int[])child.Tag;
                    if (components.Length == 1 && changed.Contains(components[0]) && child.Checked != selected)
                        child.Checked = selected;
                }
                bool fullySelected = children.All(child => child.Checked);
                if (family.Checked != fullySelected)
                    family.Checked = fullySelected;
            }
        }
        finally
        {
            options.EndUpdate();
            updatingChecks = false;
        }
    }

    private static IEnumerable<TreeNode> ComponentNodes(TreeNode group)
    {
        return group.Nodes.Count == 0 ? new[] { group } : group.Nodes.Cast<TreeNode>();
    }

    private int[] SelectedComponents()
    {
        return options.Nodes.Cast<TreeNode>()
            .SelectMany(ComponentNodes).Where(node => node.Checked)
            .SelectMany(node => (int[])node.Tag).Distinct().ToArray();
    }

    private async Task DetectAsync()
    {
        SetBusy(true);
        gameStatus.Text = T("searchGame");
        string found = null;
        try { found = await Task.Run((Func<string>)BG2HDGuiBackend.FindGame); }
        catch (Exception exception) { AppendLog(exception.Message); }
        finally { SetBusy(false); }
        await InspectAsync(found);
    }

    private async Task BrowseAsync()
    {
        using (var dialog = new FolderBrowserDialog {
            Description = T("chooseFolder"),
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
        gameStatus.ForeColor = Muted;
        eeexStatus.Text = "";
        eeexStatus.ForeColor = Muted;
        languages.Items.Clear();
        try
        {
            if (!BG2HDGuiBackend.IsGame(root))
            {
                gameStatus.Text = T("gameMissing");
                return;
            }
            if (!BG2HDGuiBackend.HasPackage(root))
            {
                gameStatus.Text = T("extract");
                return;
            }
            gameStatus.Text = T("checking");
            BG2HDGuiBackend.GameState state = await Task.Run(() => backend.Inspect(root, uninstalling));
            root = state.game_root;
            gamePath.Text = root;
            ApplyLanguage(state);
            if (uninstalling)
            {
                bool hasMod = state.uninstall_phase == "installed" || state.uninstall_phase == "failed";
                bool eeexRetained = state.uninstall_phase == "eeex-retained";
                // A full removal stopped halfway: only that one can be finished.
                bool unfinished = state.uninstall_phase == "vanilla-removal-incomplete";
                if (unfinished)
                    custom.Checked = true;
                gameStatus.Text = T(unfinished ? "uninstallFailed" : hasMod ? "modInstalled" : eeexRetained ? "eeexRetained" : "uninstallUnavailable");
                gameStatus.ForeColor = hasMod ? Gold : Muted;
                eeexStatus.Text = state.eeex_state == "compatible"
                    ? "EEex " + state.eeex_required_version + "  ·  " + T("compatible")
                    : T(hasMod || eeexRetained ? "eeexPartial" : "waiting");
                detected = state;
                return;
            }
            int[] checkedIds = sameFolder ? SelectedComponents() : new int[0];
            bool interpolationChecked = sameFolder && creatureInterpolation != null && creatureInterpolation.Checked;
            FillOptions(root);
            foreach (TreeNode family in options.Nodes)
                foreach (TreeNode node in ComponentNodes(family))
                    node.Checked = node == creatureInterpolation ? interpolationChecked : ((int[])node.Tag).All(checkedIds.Contains);
            string game = state.installation_complete ? T("modInstalled")
                : state.game_state == "bg2hd-steam-shim-installed" ? T("countInstalled", state.installed_components, state.package_components)
                : state.game_state == "steam-repaired-bg2hd" ? T("steamRepaired")
                : T("steamCompatible");
            gameStatus.Text = game + (state.visual_cxx_available ? "" : " · " + T("vcRequired"));
            if (state.installation_complete)
                gameStatus.ForeColor = Gold;
            if (!string.IsNullOrEmpty(state.installation_issue))
            {
                AppendLog(state.installation_issue);
                SetJournal(true);
            }
            string eeex;
            switch (state.eeex_state)
            {
                case "compatible": eeex = T("compatible"); break;
                case "absent": eeex = T("eeexAbsent"); break;
                case "inactive": eeex = T("eeexInactive"); break;
                case "partial": eeex = T(state.eeex_repairable ? "eeexRepair" : "eeexBlocked"); break;
                default: eeex = T("eeexMismatch", state.eeex_accepted_versions); break;
            }
            // The text names the version to install: a leading "EEex 1.2.0" would read as the one found.
            bool otherVersion = state.eeex_state == "unknown_or_changed";
            if (otherVersion)
            {
                AppendLog(eeex);
                if (state.eeex_others_after)
                    AppendLog(T("eeexMismatchMods"));
                AppendLog(T("eeexMismatchNext", state.eeex_required_version));
                AppendLog("(" + string.Join(", ", state.eeex_changed ?? new string[0]) + ")");
                SetJournal(true);
            }
            else if (state.eeex_state == "partial")
            {
                AppendLog("EEex · " + eeex + " " + T("eeexMissing", string.Join(", ", state.eeex_missing ?? new string[0])));
                SetJournal(true);
            }
            eeexStatus.Text = otherVersion ? eeex : "EEex " + state.eeex_required_version + "  ·  " + eeex;
            if (otherVersion)
                eeexStatus.ForeColor = Red;
            FillLanguages(root, state.game_language, state.profile_language);
            detected = state;
        }
        catch (Exception exception)
        {
            gameStatus.Text = T("checkFailed");
            AppendLog(exception.Message);
            SetJournal(true);
        }
        finally { SetBusy(false); }
    }

    private void FillLanguages(string root, string configured, string profile)
    {
        if (!string.IsNullOrEmpty(configured))
        {
            languages.Items.Add(configured);
            languages.SelectedIndex = 0;
            return;
        }
        foreach (string code in BG2HDGuiBackend.GameLanguages(root))
            languages.Items.Add(code);
        string preferred = BG2HDLocalization.Match(profile) ?? BG2HDLocalization.SystemLocale;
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

    private bool OffersClose()
    {
        return installationComplete || (detected != null && detected.installation_complete);
    }

    private void UpdateControls()
    {
        bool editable = !busy && !installationComplete;
        browse.Enabled = editable;
        recheck.Enabled = editable && gamePath.Text.Length > 0;
        complete.Enabled = custom.Enabled = options.Enabled = editable && detected != null;
        uiLanguages.Enabled = !busy && (!uninstalling || !installationComplete);
        if (uninstalling)
        {
            bool unfinished = detected != null && detected.uninstall_phase == "vanilla-removal-incomplete";
            bool canUninstall = editable && detected != null && (unfinished || detected.eeex_state == "compatible")
                && (unfinished || detected.uninstall_phase == "installed" || detected.uninstall_phase == "failed"
                    || detected.uninstall_phase == "eeex-retained");
            custom.Enabled = canUninstall;
            complete.Enabled = canUninstall && !unfinished;
            install.Text = T(installationComplete ? "close" : "uninstall");
            install.Enabled = !busy && (installationComplete || canUninstall);
            return;
        }
        languages.Enabled = editable && detected != null && detected.game_language == null;
        bool canInstall = detected != null && detected.visual_cxx_available
            && languages.SelectedIndex >= 0
            && (detected.eeex_state == "compatible" || detected.eeex_state == "absent" || detected.eeex_state == "inactive"
                || (detected.eeex_state == "partial" && detected.eeex_repairable));
        bool readyToClose = OffersClose();
        install.Text = readyToClose ? T("close")
            : detected != null && detected.installed_components > 0 ? T("finishInstall")
            : T("install");
        install.Enabled = !busy && (readyToClose || canInstall);
    }

    private async Task InstallAsync()
    {
        string localArchive = null;
        bool download = false;
        if (detected.eeex_state != "compatible")
        {
            var answer = MessageBox.Show(this,
                T("eeexPrompt", detected.eeex_required_version) + "\n\n" + T("eeexHow"),
                T("eeexInstaller"), MessageBoxButtons.YesNoCancel, MessageBoxIcon.Question);
            if (answer == DialogResult.Cancel)
                return;
            download = answer == DialogResult.Yes;
            if (!download)
            {
                using (var dialog = new OpenFileDialog {
                    Title = T("eeexInstaller"), Filter = T("eeexInstaller") + "|EEex-*.exe",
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
        bool interpolation = creatureInterpolation != null && creatureInterpolation.Checked;
        string gameLanguage = (string)languages.SelectedItem;
        string installLocale = locale;
        SetBusy(true);
        modePanel.Visible = false;
        progressPanel.Visible = true;
        pending = 0;
        transcript.Clear();
        AppendLog(T("gameFolder") + "  " + root);
        ShowStage(T("prepare"));
        progressTimer.Start();
        try
        {
            await Task.Run(() => backend.Install(root, full, selected, interpolation, gameLanguage, installLocale, download, localArchive, output.Enqueue));
            UpdateProgress();
            ShowProgress(1);
            stage.Text = T("done");
            stage.ForeColor = Gold;
            gameStatus.Text = T("modInstalled");
            gameStatus.ForeColor = Gold;
            installationComplete = true;
        }
        catch (Exception exception)
        {
            UpdateProgress();
            ShowProgress(pending > 0 ? (double)started / pending : 0);
            stage.Text = T("failed");
            stage.ForeColor = Red;
            AppendLog(T("failed") + " · " + exception.Message);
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

    private bool ConfirmUninstall(string title, string message, string action)
    {
        using (var dialog = new Form {
            Text = title, Font = Font, Icon = Icon, BackColor = Canvas, ForeColor = Ink,
            AutoScaleDimensions = new SizeF(96, 96), AutoScaleMode = AutoScaleMode.Dpi,
            AutoSize = true, AutoSizeMode = AutoSizeMode.GrowAndShrink,
            FormBorderStyle = FormBorderStyle.FixedDialog, StartPosition = FormStartPosition.CenterParent,
            ShowInTaskbar = false, MinimizeBox = false, MaximizeBox = false
        })
        {
            var content = new FlowLayoutPanel {
                AutoSize = true, AutoSizeMode = AutoSizeMode.GrowAndShrink, Dock = DockStyle.Fill,
                FlowDirection = FlowDirection.TopDown, WrapContents = false, Padding = new Padding(22)
            };
            content.Controls.Add(new Label {
                Text = message, AutoSize = true, MaximumSize = new Size(430, 0), ForeColor = Ink,
                Margin = new Padding(3, 3, 3, 20)
            });
            var buttons = new FlowLayoutPanel {
                AutoSize = true, WrapContents = false, Anchor = AnchorStyles.Right
            };
            Button confirm = ButtonFor(action, true);
            confirm.DialogResult = DialogResult.OK;
            Button cancel = ButtonFor(T("cancel"));
            cancel.DialogResult = DialogResult.Cancel;
            buttons.Controls.Add(cancel);
            buttons.Controls.Add(confirm);
            content.Controls.Add(buttons);
            dialog.Controls.Add(content);
            dialog.AcceptButton = cancel;
            dialog.CancelButton = cancel;
            dialog.ActiveControl = cancel;
            return dialog.ShowDialog(this) == DialogResult.OK;
        }
    }

    private async Task UninstallAsync()
    {
        bool vanilla = custom.Checked;
        string title = T(vanilla ? "restoreVanillaTitle" : "keepEeexTitle");
        string warning = T(vanilla ? "removeEeex" : "keepEeex");
        if (vanilla && detected.eeex_origin != "bg2hd-bootstrap")
            warning += "\n\n" + T("eeexOrigin");
        if (!ConfirmUninstall(title, warning, T(vanilla ? "continue" : "uninstall")))
            return;
        if (vanilla && !ConfirmUninstall(title, T("confirmRemove"), title))
            return;

        string root = gamePath.Text;
        string uiLocale = locale;
        SetBusy(true);
        modePanel.Visible = false;
        progressPanel.Visible = true;
        transcript.Clear();
        AppendLog(T("gameFolder") + "  " + root);
        ShowStage(T("removingBg2hd"));
        progressTimer.Start();
        try
        {
            await Task.Run(() => backend.Uninstall(root, vanilla, uiLocale, output.Enqueue));
            UpdateProgress();
            ShowProgress(1);
            stage.Text = T(vanilla ? "vanillaRestored" : "eeexRetained");
            stage.ForeColor = Gold;
            gameStatus.Text = stage.Text;
            gameStatus.ForeColor = Gold;
            if (vanilla)
                eeexStatus.Text = "";
            installationComplete = true;
        }
        catch (Exception exception)
        {
            UpdateProgress();
            ShowProgress(0);
            stage.Text = T("uninstallFailed");
            stage.ForeColor = Red;
            AppendLog(stage.Text + Environment.NewLine + exception.Message);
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
                    case "prepare": ShowStage(T("prepare")); break;
                    case "eeex":
                        ShowStage(T("prepare") + " · EEex " + detected.eeex_required_version);
                        break;
                    case "eeex-install":
                        ShowStage("EEex " + detected.eeex_required_version + "  ·  Minimal");
                        eeexStatus.Text = T("eeexHow");
                        eeexStatus.ForeColor = Gold;
                        break;
                    case "eeex-ready":
                        ShowStage(T("checking"));
                        eeexStatus.Text = "EEex " + detected.eeex_required_version + "  ·  " + T("compatible");
                        eeexStatus.ForeColor = Muted;
                        break;
                    case "weidu":
                        pending = int.Parse(fields[2], CultureInfo.InvariantCulture);
                        started = 0;
                        if (pending == 1)
                            ShowStage(SingleComponentStage());
                        else
                        {
                            ShowProgress(0);
                            stage.Text = T("prepare");
                        }
                        break;
                    case "refresh": ShowStage(T("refresh")); break;
                    case "verify": ShowStage(T("verify")); break;
                    case "remove-bg2hd": ShowStage(T("removingBg2hd")); break;
                    case "restore-vanilla": ShowStage(T("restoringVanilla")); break;
                }
            }
            else if (!string.IsNullOrWhiteSpace(line))
            {
                batch.AppendLine(line);
                if (pending > 0 && started < pending && line.StartsWith("Installing [", StringComparison.Ordinal))
                {
                    started++;
                    if (pending > 1)
                    {
                        ShowProgress((double)(started - 1) / pending);
                        stage.Text = T("weiduProgress", started, pending);
                    }
                }
            }
        }
        if (batch.Length > 0)
            AppendLog(batch.ToString().TrimEnd());
    }

    private string SingleComponentStage()
    {
        return detected != null && detected.game_state == "steam-repaired-bg2hd"
            ? T("repairInProgress")
            : T("weiduProgress", 1, 1);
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
