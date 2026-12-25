using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Security;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Web.Script.Serialization;
using Microsoft.Win32;

internal sealed class BG2HDGuiBackend
{
    internal sealed class GameState
    {
        public string game_root { get; set; }
        public string game_state { get; set; }
        public string eeex_state { get; set; }
        public string eeex_required_version { get; set; }
        public string eeex_accepted_versions { get; set; }
        public bool visual_cxx_available { get; set; }
        public string game_language { get; set; }
        public string profile_language { get; set; }
        public int package_components { get; set; }
        public int installed_components { get; set; }
        public bool installation_complete { get; set; }
        public string installation_issue { get; set; }
        public string uninstall_phase { get; set; }
        public string eeex_origin { get; set; }
        public string[] eeex_missing { get; set; }
        public string[] eeex_changed { get; set; }
        public bool eeex_repairable { get; set; }
        public bool eeex_others_after { get; set; }
    }

    internal sealed class Component
    {
        public int id { get; set; }
        public string label { get; set; }
        public string name { get; set; }
    }

    internal sealed class ComponentCatalog
    {
        public Component[] components { get; set; }
    }

    internal sealed class InstallOption
    {
        public string key { get; set; }
        public string name { get; set; }
        public string match { get; set; }
        public int[] components { get; set; }
        public ComponentChoice[] choices { get; set; }
    }

    internal sealed class ComponentChoice
    {
        public string area { get; set; }
        public string name { get; set; }
        public int component { get; set; }
    }

    internal sealed class OptionCatalog
    {
        public InstallOption[] options { get; set; }
        public ComponentChoice[] interface_options { get; set; }
    }

    private const string EntryScript = "Invoke-BG2HDGui.ps1";

    // The GUI runs only the readable scripts shipped in bg2hd/tools. Each one must match
    // the SHA-256 list embedded at build time and stays locked against writes while in use.
    private static List<FileStream> OpenVerifiedScripts(string tools)
    {
        var locks = new List<FileStream>();
        try
        {
            using (var reader = new StreamReader(Resource("scripts.sha256")))
            using (SHA256 sha = SHA256.Create())
            {
                string line;
                while ((line = reader.ReadLine()) != null)
                {
                    if (line.Length == 0) continue;
                    string name = line.Substring(66);
                    var file = new FileStream(Path.Combine(tools, name), FileMode.Open, FileAccess.Read, FileShare.Read);
                    locks.Add(file);
                    string actual = BitConverter.ToString(sha.ComputeHash(file)).Replace("-", "");
                    if (!string.Equals(actual, line.Substring(0, 64), StringComparison.OrdinalIgnoreCase))
                        throw new InvalidDataException("bg2hd/tools/" + name + ": SHA-256 mismatch. Extract the complete BG2 HD package again.");
                }
            }
            return locks;
        }
        catch
        {
            foreach (FileStream file in locks) file.Dispose();
            throw;
        }
    }

    internal static Stream Resource(string name)
    {
        return Assembly.GetExecutingAssembly().GetManifestResourceStream(name);
    }

    private static T ReadJson<T>(string text)
    {
        return new JavaScriptSerializer().Deserialize<T>(text);
    }

    internal static Component[] Components(string root)
    {
        return ReadJson<ComponentCatalog>(File.ReadAllText(
            Path.Combine(root, "bg2hd", "manifests", "components.json"))).components;
    }

    internal static OptionCatalog Options(string root)
    {
        string path = Path.Combine(root, "bg2hd", "manifests", "install-options.json");
        if (File.Exists(path))
            return ReadJson<OptionCatalog>(File.ReadAllText(path));
        using (var reader = new StreamReader(Resource("install-options.json")))
            return ReadJson<OptionCatalog>(reader.ReadToEnd());
    }

    internal static bool IsGame(string root)
    {
        return !string.IsNullOrWhiteSpace(root)
            && File.Exists(Path.Combine(root, "Baldur.exe"))
            && File.Exists(Path.Combine(root, "chitin.key"));
    }

    internal static bool HasPackage(string root)
    {
        return File.Exists(Path.Combine(root, "setup-bg2hd.exe"))
            && File.Exists(Path.Combine(root, "bg2hd", "bg2hd.tp2"));
    }

    private static IEnumerable<string> SteamRoots()
    {
        string[] paths = {
            SteamRegistryPath(@"HKEY_CURRENT_USER\Software\Valve\Steam", "SteamPath"),
            SteamRegistryPath(@"HKEY_LOCAL_MACHINE\SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath"),
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86), "Steam")
        };
        foreach (string path in paths.Where(Directory.Exists))
        {
            yield return path;
            string libraries = Path.Combine(path, "steamapps", "libraryfolders.vdf");
            string entries = ReadSteamFile(libraries);
            foreach (Match match in Regex.Matches(entries, @"""path""\s+""([^""]+)""", RegexOptions.IgnoreCase))
                yield return match.Groups[1].Value.Replace(@"\\", @"\");
        }
        // A detached library can still be found via its own app manifest.
        foreach (DriveInfo drive in DriveInfo.GetDrives().Where(drive => drive.DriveType == DriveType.Fixed))
        {
            yield return Path.Combine(drive.Name, "SteamLibrary");
            yield return Path.Combine(drive.Name, "Steam");
        }
    }

    private static string SteamRegistryPath(string key, string property)
    {
        try { return Registry.GetValue(key, property, null) as string; }
        catch (SecurityException) { return null; }
        catch (UnauthorizedAccessException) { return null; }
    }

    private static string ReadSteamFile(string path)
    {
        try { return File.Exists(path) ? File.ReadAllText(path) : ""; }
        catch (IOException) { return ""; }
        catch (UnauthorizedAccessException) { return ""; }
    }

    internal static string FindGame()
    {
        string besideLauncher = AppDomain.CurrentDomain.BaseDirectory;
        if (IsGame(besideLauncher))
            return besideLauncher;

        var candidates = new List<string>();
        foreach (string library in SteamRoots().Distinct(StringComparer.OrdinalIgnoreCase))
        {
            string steamapps = Path.Combine(library, "steamapps");
            string manifest = ReadSteamFile(Path.Combine(steamapps, "appmanifest_257350.acf"));
            Match name = Regex.Match(manifest, @"""installdir""\s+""([^""/\\]+)""", RegexOptions.IgnoreCase);
            if (!name.Success)
                continue;
            string root = Path.Combine(steamapps, "common", name.Groups[1].Value);
            if (IsGame(root))
                candidates.Add(root);
        }
        return candidates.FirstOrDefault(HasPackage) ?? candidates.FirstOrDefault();
    }

    internal static string[] GameLanguages(string root)
    {
        string lang = Path.Combine(root, "lang");
        if (!Directory.Exists(lang))
            return new string[0];
        return Directory.GetDirectories(lang)
            .Where(folder => File.Exists(Path.Combine(folder, "dialog.tlk")))
            .Select(Path.GetFileName)
            .OrderBy(code => code, StringComparer.OrdinalIgnoreCase)
            .ToArray();
    }

    internal static Dictionary<int, string> ComponentNames(string root, string locale)
    {
        var result = new Dictionary<int, string>();
        var catalog = ReadJson<LanguageCatalog>(File.ReadAllText(Path.Combine(root, "bg2hd", "manifests", "languages.json")));
        var language = catalog.supported_game_languages.FirstOrDefault(entry => entry.locale == locale);
        if (language == null) return result;
        string path = Path.Combine(root, "bg2hd", "tra", language.directory, "setup.tra");
        foreach (string line in File.ReadLines(path))
        {
            Match match = Regex.Match(line, @"^@(\d+)\s*=\s*~([^~]*)~$");
            int id;
            if (match.Success && Int32.TryParse(match.Groups[1].Value, out id) && id >= 100000)
                result[id - 100000] = match.Groups[2].Value;
        }
        return result;
    }

    private sealed class LanguageCatalog
    {
        public LanguageEntry[] supported_game_languages { get; set; }
    }

    private sealed class LanguageEntry
    {
        public string locale { get; set; }
        public string directory { get; set; }
    }

    internal GameState Inspect(string root, bool uninstalling)
    {
        var output = new StringBuilder();
        Run(root, new[] { "-Action", uninstalling ? "InspectUninstall" : "Inspect" }, line => output.AppendLine(line));
        return ReadJson<GameState>(output.ToString());
    }

    internal void Install(string root, bool complete, int[] components, bool spriteInterpolation, string gameLanguage, string uiLanguage,
        bool downloadEEex, string eeexInstaller, Action<string> onOutput)
    {
        // The choices go through standard input: no temporary file is written.
        string request = new JavaScriptSerializer().Serialize(new {
            mode = complete ? "complete" : "custom",
            components = components,
            sprite_interpolation = spriteInterpolation,
            game_language = gameLanguage
        });
        var arguments = new List<string> { "-Action", "Install", "-UiLanguage", uiLanguage, "-GuiRequestPath", "stdin" };
        if (downloadEEex)
            arguments.Add("-DownloadEEex");
        if (!string.IsNullOrEmpty(eeexInstaller))
            arguments.AddRange(new[] { "-EEexInstallerPath", eeexInstaller });
        Run(root, arguments, onOutput, uiLanguage, request);
    }

    internal void Uninstall(string root, bool vanilla, string uiLanguage, Action<string> onOutput)
    {
        string mode = vanilla ? "full-vanilla" : "keep-eeex";
        Run(root, new[] { "-Action", "Uninstall", "-GuiUninstallMode", mode, "-UiLanguage", uiLanguage },
            onOutput, uiLanguage);
    }

    // Windows command-line quoting compatible with CommandLineToArgvW.
    private static string Quote(string value)
    {
        return "\"" + Regex.Replace(Regex.Replace(value, @"(\\*)""", @"$1$1\"""), @"(\\+)$", "$1$1") + "\"";
    }

    private void Run(string root, IEnumerable<string> arguments, Action<string> onOutput, string uiLanguage = null, string input = null)
    {
        string package = Path.Combine(root, "bg2hd");
        string tools = Path.Combine(package, "tools");
        List<FileStream> scripts = OpenVerifiedScripts(tools);
        try { RunVerified(root, package, Path.Combine(tools, EntryScript), arguments, onOutput, uiLanguage, input); }
        finally { foreach (FileStream file in scripts) file.Dispose(); }
    }

    private static void RunVerified(string root, string package, string script, IEnumerable<string> arguments,
        Action<string> onOutput, string uiLanguage, string input)
    {
        string powershell = Path.Combine(Environment.SystemDirectory, "WindowsPowerShell", "v1.0", "powershell.exe");
        var errors = new StringBuilder();
        using (var process = new Process())
        {
            process.StartInfo = new ProcessStartInfo(powershell,
                "-NoLogo -NoProfile -NonInteractive -OutputFormat Text -ExecutionPolicy Bypass -File " +
                string.Join(" ", new[] { script, "-GameRoot", root, "-GuiPackageRoot", package }.Concat(arguments).Select(Quote))) {
                WorkingDirectory = root,
                UseShellExecute = false,
                CreateNoWindow = true,
                RedirectStandardInput = true,
                RedirectStandardOutput = true,
                RedirectStandardError = true,
                StandardOutputEncoding = Encoding.UTF8,
                StandardErrorEncoding = Encoding.UTF8
            };
            process.OutputDataReceived += (sender, args) => {
                if (args.Data != null)
                    onOutput(args.Data);
            };
            process.ErrorDataReceived += (sender, args) => {
                if (args.Data != null)
                    errors.AppendLine(args.Data);
            };
            process.Start();
            process.BeginOutputReadLine();
            process.BeginErrorReadLine();
            try
            {
                if (input != null)
                {
                    byte[] bytes = Encoding.UTF8.GetBytes(input);
                    process.StandardInput.BaseStream.Write(bytes, 0, bytes.Length);
                }
                process.StandardInput.Close();
            }
            catch (IOException) { } // The script stopped before reading; its exit code and message are reported below.
            process.WaitForExit();
            if (process.ExitCode != 0)
                throw new InvalidOperationException(errors.Length > 0
                    ? errors.ToString().Trim()
                    : BG2HDLocalization.Text(uiLanguage ?? BG2HDLocalization.SystemLocale, "failed") + " (" + process.ExitCode + ")");
            if (errors.Length > 0)
                onOutput(errors.ToString().TrimEnd());
        }
    }
}
