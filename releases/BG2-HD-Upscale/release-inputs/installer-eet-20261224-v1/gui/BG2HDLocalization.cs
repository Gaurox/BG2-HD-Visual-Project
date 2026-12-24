using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;

internal static class BG2HDLocalization
{
    private static readonly Dictionary<string, string[]> messages = new Dictionary<string, string[]>();
    internal static readonly string[] Locales;
    internal static readonly string PreferencePath = Path.Combine(
        Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "BG2HD", "InterfaceLanguage.txt");

    static BG2HDLocalization()
    {
        using (var reader = new StreamReader(BG2HDGuiBackend.Resource("bg2hd-locales.txt")))
        {
            Locales = reader.ReadLine().Split('|').Skip(1).ToArray();
            string line;
            while ((line = reader.ReadLine()) != null)
            {
                if (line.Length == 0) continue;
                string[] cells = line.Split('|');
                if (cells.Length != Locales.Length + 1) throw new InvalidDataException(cells[0]);
                messages.Add(cells[0], cells.Skip(1).ToArray());
            }
        }
    }

    internal static string Preference()
    {
        try { return Match(File.ReadAllText(PreferencePath).Trim()); }
        catch (IOException) { return null; }
        catch (UnauthorizedAccessException) { return null; }
    }

    internal static void SavePreference(string code)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(PreferencePath));
        File.WriteAllText(PreferencePath, code ?? "auto");
    }

    internal static string Match(string code)
    {
        if (String.IsNullOrEmpty(code)) return null;
        var parts = code.Replace('-', '_').Split('_');
        return Locales.FirstOrDefault(x => x.Equals(code.Replace('-', '_'), StringComparison.OrdinalIgnoreCase))
            ?? Locales.FirstOrDefault(x => x.StartsWith(parts[0] + "_", StringComparison.OrdinalIgnoreCase));
    }

    internal static string SystemLocale
    {
        get { return Match(CultureInfo.CurrentUICulture.Name) ?? "en_US"; }
    }

    internal static string Text(string locale, string key, params object[] values)
    {
        string[] translations;
        int column = Array.IndexOf(Locales, locale);
        string text = messages.TryGetValue(key, out translations)
            ? translations[Math.Max(0, column)] : key;
        return values.Length == 0 ? text : String.Format(text, values);
    }
}
