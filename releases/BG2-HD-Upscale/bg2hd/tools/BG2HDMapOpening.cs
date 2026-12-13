using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Web.Script.Serialization;

public static class BG2HDMapOpening
{
    private const ushort Wed = 0x3E9, Tis = 0x3EB, Pvrz = 0x404;
    private const string StagePath = "bg2hd/state/map-opening";
    private const string Callback = "EEex_scripts/EEex_UncapFPS.lua";
    private const string Index = "IEE-map-terrain.index";
    private const string Marker = "-- BG2HD local map terrain";
    private static readonly Encoding Utf8 = new UTF8Encoding(false);

    public sealed class Plan
    {
        public int version;
        public string rendererHash;
        public Row[] variants;
    }

    public sealed class Row
    {
        public string wed, hd, alias, wedHash, hdHash, stockHash, patchedHash, index, lua;
        public int slot;
        public int[] repairOffsets;
        public string[] hdPages;
        public Page[] stockPages;
    }

    public sealed class Page
    {
        public string name, alias, hash;
    }

    private sealed class NativeResources : IDisposable
    {
        private readonly string root;
        private readonly string[] bifs;
        private readonly Dictionary<string, uint> keys = new Dictionary<string, uint>();
        private readonly Dictionary<string, Bif> opened = new Dictionary<string, Bif>();
        public readonly HashSet<string> Names = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        public readonly byte[] KeyBytes;
        public readonly int Count;

        public NativeResources(string root)
        {
            this.root = root;
            KeyBytes = File.ReadAllBytes(Path.Combine(root, "chitin.key"));
            using (var rd = new BinaryReader(new MemoryStream(KeyBytes)))
            {
                if (Encoding.ASCII.GetString(rd.ReadBytes(8)) != "KEY V1  ")
                    throw new InvalidDataException("Unsupported chitin.key signature.");
                int bifCount = rd.ReadInt32();
                Count = rd.ReadInt32();
                int bifOffset = rd.ReadInt32();
                int keyOffset = rd.ReadInt32();
                if (bifCount < 1 || bifCount > 4096 || Count < 0 || bifOffset < 24 ||
                    bifOffset + bifCount * 12L > keyOffset || keyOffset + Count * 14L != KeyBytes.Length)
                    throw new InvalidDataException("Unsupported chitin.key table layout.");
                bifs = new string[bifCount];
                for (int i = 0; i < bifCount; i++)
                {
                    rd.BaseStream.Position = bifOffset + i * 12L + 4;
                    int nameOffset = rd.ReadInt32();
                    int nameLength = rd.ReadUInt16();
                    if (nameOffset < 24 || nameOffset + (long)nameLength > keyOffset)
                        throw new InvalidDataException("Invalid chitin.key BIF name.");
                    rd.BaseStream.Position = nameOffset;
                    bifs[i] = Encoding.GetEncoding(1252).GetString(rd.ReadBytes(nameLength)).Split('\0')[0];
                }
                rd.BaseStream.Position = keyOffset;
                for (int i = 0; i < Count; i++)
                {
                    string name = Encoding.GetEncoding(1252).GetString(rd.ReadBytes(8))
                        .TrimEnd('\0').ToUpperInvariant();
                    ushort type = rd.ReadUInt16();
                    uint locator = rd.ReadUInt32();
                    string key = Identity(name, type);
                    if (!keys.ContainsKey(key))
                        keys.Add(key, locator);
                    else
                        keys[key] = uint.MaxValue;
                    Names.Add(name);
                }
            }
        }

        private static string Identity(string name, ushort type)
        {
            return name + ":" + type.ToString(CultureInfo.InvariantCulture);
        }

        public byte[] Read(string name, ushort type, out uint locator)
        {
            if (!keys.TryGetValue(Identity(name, type), out locator) || (locator >> 20) >= bifs.Length)
                throw new InvalidDataException("Missing or ambiguous stock resource " + name);
            string path = Path.GetFullPath(Path.Combine(root, bifs[locator >> 20]));
            if (!path.StartsWith(root + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase))
                throw new InvalidDataException("Stock BIF path outside the game.");
            Bif bif;
            if (!opened.TryGetValue(path, out bif))
            {
                if (!File.Exists(path))
                    throw new InvalidDataException("Missing stock BIF " + Path.GetFileName(path));
                bif = new Bif(path);
                opened.Add(path, bif);
            }
            return bif.Read(type, locator);
        }

        public void Dispose()
        {
            foreach (var bif in opened.Values)
                bif.Dispose();
        }
    }

    private sealed class Bif : IDisposable
    {
        private readonly BinaryReader rd;
        private readonly Dictionary<uint, uint[]> files = new Dictionary<uint, uint[]>();
        private readonly Dictionary<uint, uint[]> tilesets = new Dictionary<uint, uint[]>();

        public Bif(string path)
        {
            rd = new BinaryReader(File.Open(path, FileMode.Open, FileAccess.Read, FileShare.Read));
            try
            {
                if (Encoding.ASCII.GetString(rd.ReadBytes(8)) != "BIFFV1  ")
                    throw new InvalidDataException("Unsupported stock BIF " + Path.GetFileName(path));
                uint fileCount = rd.ReadUInt32(), tisCount = rd.ReadUInt32(), offset = rd.ReadUInt32();
                if (offset < 20 || offset + fileCount * 16L + tisCount * 20L > rd.BaseStream.Length)
                    throw new InvalidDataException("Invalid stock BIF table.");
                rd.BaseStream.Position = offset;
                for (uint i = 0; i < fileCount; i++)
                {
                    uint key = rd.ReadUInt32() & 0x3fff;
                    uint start = rd.ReadUInt32(), size = rd.ReadUInt32();
                    files[key] = new[] { start, size, rd.ReadUInt32() & 0xffff };
                }
                for (uint i = 0; i < tisCount; i++)
                {
                    uint key = (rd.ReadUInt32() >> 14) & 0x3f;
                    uint start = rd.ReadUInt32(), count = rd.ReadUInt32(), stride = rd.ReadUInt32();
                    tilesets[key] = new[] { start, count, stride, rd.ReadUInt32() & 0xffff };
                }
            }
            catch
            {
                rd.Dispose();
                throw;
            }
        }

        public byte[] Read(ushort type, uint locator)
        {
            uint[] entry;
            if (type != Tis)
            {
                if (!files.TryGetValue(locator & 0x3fff, out entry) || entry[2] != type)
                    throw new InvalidDataException("Missing stock BIF resource.");
                return ReadSpan(entry[0], entry[1]);
            }
            if (!tilesets.TryGetValue((locator >> 14) & 0x3f, out entry) || entry[2] != 12 || entry[3] != Tis)
                throw new InvalidDataException("Unsupported stock BIF tileset.");
            byte[] raw = ReadSpan(entry[0], entry[1] * 12L);
            using (var result = new MemoryStream())
            using (var wr = new BinaryWriter(result))
            {
                wr.Write(Encoding.ASCII.GetBytes("TIS V1  "));
                wr.Write(entry[1]);
                wr.Write(12);
                wr.Write(24);
                wr.Write(64);
                wr.Write(raw);
                return result.ToArray();
            }
        }

        private byte[] ReadSpan(uint start, long size)
        {
            if (size > Int32.MaxValue || start + size > rd.BaseStream.Length)
                throw new InvalidDataException("Invalid stock BIF resource bounds.");
            rd.BaseStream.Position = start;
            return rd.ReadBytes((int)size);
        }

        public void Dispose() { rd.Dispose(); }
    }

    private static string Hash(byte[] bytes)
    {
        using (var sha = SHA256.Create())
            return BitConverter.ToString(sha.ComputeHash(bytes)).Replace("-", "");
    }

    private static void Check(byte[] bytes, string expected, string resource)
    {
        if (Hash(bytes) != expected)
            throw new InvalidDataException("Changed " + resource);
    }

    private static byte[] PatchWed(byte[] input, Row row)
    {
        byte[] output = new byte[input.Length + 12];
        Buffer.BlockCopy(input, 0, output, 0, input.Length);
        foreach (int offset in row.repairOffsets)
        {
            output[offset] = 255;
            output[offset + 1] = 255;
        }
        using (var wr = new BinaryWriter(new MemoryStream(output, true)))
        {
            wr.BaseStream.Position = BitConverter.ToUInt32(input, 16) + row.slot * 24L;
            wr.Write((ushort)1);
            wr.Write((ushort)1);
            wr.Write(Resref(row.alias));
            wr.Write(0);
            wr.Write(input.Length);
            wr.Write(input.Length + 10);
            wr.BaseStream.Position = input.Length;
            wr.Write(new byte[] { 0, 0, 1, 0, 255, 255, 0, 0, 0, 0, 0, 0 });
        }
        Check(output, row.patchedHash, row.wed + " patched WED");
        return output;
    }

    private static byte[] Resref(string name)
    {
        return Encoding.ASCII.GetBytes(name.PadRight(8, '\0'));
    }

    public static void Stage(string root)
    {
        string destination = Path.Combine(root, StagePath);
        Directory.CreateDirectory(destination);
        var actions = new List<string>();
        var lua = new List<string>();
        var index = new List<string>();
        var aliases = new List<KeyValuePair<string, uint>>();
        var serializer = new JavaScriptSerializer { MaxJsonLength = Int32.MaxValue };
        var plan = serializer.Deserialize<Plan>(
            File.ReadAllText(Path.Combine(root, "bg2hd/manifests/map-opening-install.json"), Utf8));
        if (plan.version != 1)
            throw new InvalidDataException("Unsupported map opening install plan.");
        if (Hash(File.ReadAllBytes(Path.Combine(root, "InfinityEngine-Enhancer.dll"))) != plan.rendererHash)
            throw new InvalidDataException("Update the BG2 HD Core component before optimizing maps.");

        Action<string, string, byte[]> copy = (name, target, bytes) =>
        {
            File.WriteAllBytes(Path.Combine(destination, name), bytes);
            actions.Add("COPY_LARGE ~" + StagePath + "/" + name + "~ ~" + target + "~");
        };
        string overrides = Path.Combine(root, "override");
        var overrideNames = new HashSet<string>(
            Directory.EnumerateFiles(overrides).Select(Path.GetFileNameWithoutExtension),
            StringComparer.OrdinalIgnoreCase);
        using (var native = new NativeResources(root))
        {
            foreach (var row in plan.variants)
            {
                string hd = Path.Combine(overrides, row.hd + ".TIS");
                if (!File.Exists(hd))
                    continue;
                byte[] stock;
                byte[] patched = null;
                var pages = new List<KeyValuePair<string, uint>>();
                try
                {
                    Check(File.ReadAllBytes(hd), row.hdHash, row.hd + " HD TIS");
                    if (row.hdPages.Any(page => !File.Exists(Path.Combine(overrides, page + ".PVRZ"))))
                        throw new InvalidDataException("Missing HD PVRZ.");
                    var names = row.stockPages.Select(page => page.alias).Concat(new[] { row.alias, row.alias + "R" });
                    if (names.Any(name => native.Names.Contains(name) || overrideNames.Contains(name)))
                        throw new InvalidDataException("Alias collision.");
                    if (row.index != null && File.Exists(Path.Combine(root, Index)))
                        throw new InvalidDataException("Detached terrain index already exists.");
                    uint location;
                    string wed = Path.Combine(overrides, row.wed + ".WED");
                    byte[] current = File.Exists(wed) ? File.ReadAllBytes(wed) : native.Read(row.wed, Wed, out location);
                    Check(current, row.wedHash, row.wed + " WED");
                    stock = native.Read(row.hd, Tis, out location);
                    Check(stock, row.stockHash, row.hd + " stock TIS");
                    if (row.alias == "ZV0413")
                    {
                        const int headerSize = 24, tileSize = 12;
                        int[] sentinels = { 55, 56, 57, 58, 59, 78, 79, 80, 82, 83, 107, 108 };
                        foreach (int tile in sentinels)
                            Buffer.BlockCopy(stock, headerSize + 54 * tileSize, stock,
                                headerSize + tile * tileSize, tileSize);
                        Check(stock, "51CA70FCD0EA2ACDEC01FEC486457F707155FB35FC0D3A5D1D883CB386C94EE6",
                            row.alias + " corrected stock TIS");
                    }
                    foreach (var page in row.stockPages)
                    {
                        Check(native.Read(page.name, Pvrz, out location), page.hash, page.name + " stock PVRZ");
                        pages.Add(new KeyValuePair<string, uint>(page.alias, location));
                    }
                    if (row.slot >= 0)
                        patched = PatchWed(current, row);
                    native.Names.UnionWith(names);
                }
                catch (InvalidDataException error)
                {
                    Console.WriteLine(row.wed + " keeps its HD map: " + error.Message);
                    continue;
                }

                if (patched != null)
                    copy(row.wed + ".WED", "override/" + row.wed + ".WED", patched);
                copy(row.alias + ".TIS", "override/" + row.alias + ".TIS", stock);
                if (row.index != null)
                    index.Add(row.index);
                aliases.AddRange(pages);
                lua.Add(row.lua);
            }

            if (lua.Count > 0)
            {
                var original = File.ReadAllBytes(Path.Combine(root, Callback));
                if (Utf8.GetString(original).Contains(Marker))
                    throw new InvalidDataException("The EEex map callback already contains a BG2HD patch.");
                string source = File.ReadAllText(Path.Combine(root, "bg2hd/tools/map_opening.lua"), Utf8);
                string suffix = "\n\n" + Marker + "\ndo\nlocal terrain = {\n" + String.Join(",\n", lua)
                    + "\n}\n" + source + "\nend\n";
                copy("EEex_UncapFPS.lua", Callback, original.Concat(Utf8.GetBytes(suffix)).ToArray());
                if (index.Count > 0)
                    copy(Index, Index, Utf8.GetBytes("BG2HD_MAP_TERRAIN 1\n" + String.Join("\n", index) + "\n"));
                using (var result = new MemoryStream())
                using (var wr = new BinaryWriter(result))
                {
                    wr.Write(native.KeyBytes);
                    foreach (var alias in aliases)
                    {
                        wr.Write(Resref(alias.Key));
                        wr.Write(Pvrz);
                        wr.Write(alias.Value);
                    }
                    result.Position = 12;
                    wr.Write(native.Count + aliases.Count);
                    copy("chitin.key", "chitin.key", result.ToArray());
                }
            }
        }
        actions.Add("PRINT ~" + lua.Count + " HD map variants optimized (" + index.Count
            + " Route 2, " + aliases.Count + " stock atlas aliases).~");
        File.WriteAllLines(Path.Combine(destination, "apply.tpa"), actions, Utf8);
    }
}
