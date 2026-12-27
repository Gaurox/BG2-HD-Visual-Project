#include "build_manifest.h"

#ifdef _WIN64
#include <windows.h>

#include <array>
#include <cwchar>
#include <limits>
#include <vector>
#endif

namespace iee::game {
namespace {
constexpr bool is_hex_char(char c) noexcept {
  return (c >= '0' && c <= '9') || (c >= 'A' && c <= 'F') || (c >= 'a' && c <= 'f');
}

constexpr bool is_wildcard_token(std::string_view token) noexcept {
  return token == "?" || token == "??";
}

constexpr bool is_hex_token(std::string_view token) noexcept {
  return token.size() == 2 && is_hex_char(token[0]) && is_hex_char(token[1]);
}

constexpr bool validate_pattern_format(std::string_view pattern) noexcept {
  if (pattern.empty()) {
    return false;
  }

  std::size_t tokenStart = 0;
  bool sawToken = false;
  while (tokenStart < pattern.size()) {
    while (tokenStart < pattern.size() && pattern[tokenStart] == ' ') {
      ++tokenStart;
    }
    if (tokenStart >= pattern.size()) {
      break;
    }

    std::size_t tokenEnd = tokenStart;
    while (tokenEnd < pattern.size() && pattern[tokenEnd] != ' ') {
      ++tokenEnd;
    }

    const auto token = pattern.substr(tokenStart, tokenEnd - tokenStart);
    if (!is_hex_token(token) && !is_wildcard_token(token)) {
      return false;
    }

    sawToken = true;
    tokenStart = tokenEnd;
  }

  return sawToken;
}

std::string normalize_product_name(std::string_view productName) {
  std::string normalized;
  normalized.reserve(productName.size());
  for (const unsigned char ch : productName) {
    if (ch >= 'A' && ch <= 'Z') {
      normalized.push_back(static_cast<char>(ch - 'A' + 'a'));
    } else if ((ch >= 'a' && ch <= 'z') || (ch >= '0' && ch <= '9')) {
      normalized.push_back(static_cast<char>(ch));
    }
  }
  return normalized;
}

#ifdef _WIN64
std::string wide_to_utf8(std::wstring_view value) {
  if (value.empty() || value.size() > static_cast<std::size_t>((std::numeric_limits<int>::max)())) {
    return {};
  }
  const auto inputLength = static_cast<int>(value.size());
  const int outputLength =
      WideCharToMultiByte(CP_UTF8, 0, value.data(), inputLength, nullptr, 0, nullptr, nullptr);
  if (outputLength <= 0) return {};
  std::string output(static_cast<std::size_t>(outputLength), '\0');
  if (WideCharToMultiByte(CP_UTF8, 0, value.data(), inputLength, output.data(), outputLength,
                          nullptr, nullptr) != outputLength) {
    return {};
  }
  return output;
}

std::string read_product_name(const std::vector<std::byte>& versionData) {
  struct LanguageAndCodePage {
    WORD language;
    WORD codePage;
  };

  LanguageAndCodePage* translations = nullptr;
  UINT translationBytes = 0;
  std::array<LanguageAndCodePage, 3> fallbacks{{
      {0x0409, 0x04B0},
      {0x0409, 0x04E4},
      {0x0000, 0x04B0},
  }};
  const LanguageAndCodePage* candidates = fallbacks.data();
  std::size_t candidateCount = fallbacks.size();
  if (VerQueryValueW(versionData.data(), L"\\VarFileInfo\\Translation",
                     reinterpret_cast<void**>(&translations), &translationBytes) &&
      translations && translationBytes >= sizeof(LanguageAndCodePage)) {
    candidates = translations;
    candidateCount = translationBytes / sizeof(LanguageAndCodePage);
  }

  const auto readField = [&](const wchar_t* fieldName) -> std::string {
    for (std::size_t index = 0; index < candidateCount; ++index) {
      wchar_t query[96]{};
      if (swprintf_s(query, sizeof(query) / sizeof(query[0]),
                     L"\\StringFileInfo\\%04x%04x\\%ls",
                     static_cast<unsigned>(candidates[index].language),
                     static_cast<unsigned>(candidates[index].codePage), fieldName) <= 0) {
        continue;
      }
      wchar_t* value = nullptr;
      UINT valueChars = 0;
      if (!VerQueryValueW(versionData.data(), query, reinterpret_cast<void**>(&value),
                          &valueChars) ||
          !value || valueChars <= 1) {
        continue;
      }
      std::size_t length = valueChars;
      if (value[length - 1] == L'\0') --length;
      if (auto utf8 = wide_to_utf8(std::wstring_view(value, length)); !utf8.empty()) return utf8;
    }
    return {};
  };

  if (auto productName = readField(L"ProductName"); !productName.empty()) return productName;
  return readField(L"FileDescription");
}
#endif

constexpr BuildManifest kKnownBuilds[] = {
    {
        "BGEE 2.6.6.x",
        {"Baldur's Gate Enhanced Edition", "Baldur's Gate"},
        {2, 6, 6, ExecutableVersion::kAnyRevision},
        {
            "40 55 53 56 57 41 54 41 55 41 56 41 57 48 8D AC 24 48 FD FF FF",
            "48 8B C4 44 89 48 20 48 83 EC 48 48 89 58 08 8B DA 48 89 68 10",
        },
        {0x27E710, 0x4247E0},
        {0x100, 0x1DC, 0x14, 0x6590, 0x6598, 0x65F8},
        {},
        {},
        {{
            {"CRes_Demand", 0x36, BranchInstructionKind::CallRel32, 0xE8, 1, 5, true},
            {"DrawBindTexture", 0x6E, BranchInstructionKind::CallRel32, 0xE8, 1, 5, true},
            {"DrawDisable", 0x7F, BranchInstructionKind::CallRel32, 0xE8, 1, 5, true},
            {"DrawColor", 0x89, BranchInstructionKind::CallRel32, 0xE8, 1, 5, true},
            {"DrawPushState", 0x91, BranchInstructionKind::CallRel32, 0xE8, 1, 5, true},
            {"DrawColorTone", 0xB6, BranchInstructionKind::CallRel32, 0xE8, 1, 5, true},
            {"DrawBegin", 0xC0, BranchInstructionKind::CallRel32, 0xE8, 1, 5, true},
            {"DrawTexCoord", 0xCD, BranchInstructionKind::CallRel32, 0xE8, 1, 5, true},
            {"DrawVertex", 0xDB, BranchInstructionKind::CallRel32, 0xE8, 1, 5, true},
            {"DrawEnd", 0x17A, BranchInstructionKind::CallRel32, 0xE8, 1, 5, true},
            {"DrawPopState", 0x1AD, BranchInstructionKind::JmpRel32, 0xE9, 1, 5, true},
        }},
    },
    // Offline-validated 2026-07-16 (docs/validation/bgee-2.7.3-evidence.md):
    // both signatures match exactly once, all 10 callsites decode at the same
    // intra-function offsets, and CVidTile::pRes is read at RenderTexture+0x1D
    // as on 2.6.6. Only the function RVAs moved.
    {
        "BGEE 2.7.3.x",
        {"Baldur's Gate Enhanced Edition", "Baldur's Gate"},
        {2, 7, 3, ExecutableVersion::kAnyRevision},
        {
            "40 55 53 56 57 41 54 41 55 41 56 41 57 48 8D AC 24 48 FD FF FF",
            "48 8B C4 44 89 48 20 48 83 EC 48 48 89 58 08 8B DA 48 89 68 10",
        },
        {0x27EBD0, 0x4257C0},
        {0x100, 0x1DC, 0x14, 0x6590, 0x6598, 0x65F8},
        {},
        {},
        {{
            {"CRes_Demand", 0x36, BranchInstructionKind::CallRel32, 0xE8, 1, 5, true},
            {"DrawBindTexture", 0x6E, BranchInstructionKind::CallRel32, 0xE8, 1, 5, true},
            {"DrawDisable", 0x7F, BranchInstructionKind::CallRel32, 0xE8, 1, 5, true},
            {"DrawColor", 0x89, BranchInstructionKind::CallRel32, 0xE8, 1, 5, true},
            {"DrawPushState", 0x91, BranchInstructionKind::CallRel32, 0xE8, 1, 5, true},
            {"DrawColorTone", 0xB6, BranchInstructionKind::CallRel32, 0xE8, 1, 5, true},
            {"DrawBegin", 0xC0, BranchInstructionKind::CallRel32, 0xE8, 1, 5, true},
            {"DrawTexCoord", 0xCD, BranchInstructionKind::CallRel32, 0xE8, 1, 5, true},
            {"DrawVertex", 0xDB, BranchInstructionKind::CallRel32, 0xE8, 1, 5, true},
            {"DrawEnd", 0x17A, BranchInstructionKind::CallRel32, 0xE8, 1, 5, true},
            {"DrawPopState", 0x1AD, BranchInstructionKind::JmpRel32, 0xE9, 1, 5, true},
        }},
        {0x3F6DC0,
         "48 89 5C 24 10 48 89 74 24 18 48 89 7C 24 20 41 56 48 83 EC 30 83 79 58 00",
         {0xDC,
          0x402A00,
          0x15F,
          0x4000F0,
          "40 53 48 83 EC 20 8B 02 48 8B DA 48 8D 54 24 38 89 44 24 38 E8 ? ? ? ? "
          "8B 4C 24 38 89 0B 48 83 C4 20 5B C3",
          0x164,
           "8B 4F 30 48 8D 57 34 44 8B 47 08 48 03 D1 44 8B 4C 24 40 44 89 43 5C "
           "44 2B CA 8B 4F 1C 44 03 CF 89 4B 64 8B 47 18 89 43 68 8B 4F 1C 48 89 "
           "54 24 20 8B 57 18 E8 ? ? ? ? 48 8B CF E8 ? ? ? ?"},
          {0x19,
           0x721B70,
           128,
           0x3F70B0,
           "48 89 5C 24 08 57 48 83 EC 20 33 FF 48 8D 15 ? ? ? ? 48 8B D9 39 79 58 "
           "0F 84 ? ? ? ?",
           0x0C,
           0xE2,
           0x408430,
           "40 53 55 56 57 41 54 41 56 41 57 48 81 EC 80 02 00 00 48 8B 05 ? ? ? ? "
           "48 33 C4 48 89 84 24 70 02 00 00"}},
    },
    // Offline-validated 2026-08-13 (docs/validation/bg2ee-2.7.3-evidence.md):
    // BG2EE 2.7.3.0 ships the same unified engine image as BGEE 2.7.3 (the game
    // is selected at runtime by engine.lua's engine_mode). Both signatures match
    // exactly once at the *same* RVAs as BGEE 2.7.3, all 10 callsites decode at
    // the same intra-function offsets to the same targets, CVidTile::pRes is
    // read at RenderTexture+0x1D, and the .text disp32 census is identical.
    // Only the version-resource product name differs, hence a separate entry.
    {
        "BG2EE 2.7.3.x",
        {"Baldur's Gate II: Enhanced Edition", "Baldur's Gate II"},
        {2, 7, 3, ExecutableVersion::kAnyRevision},
        {
            "40 55 53 56 57 41 54 41 55 41 56 41 57 48 8D AC 24 48 FD FF FF",
            "48 8B C4 44 89 48 20 48 83 EC 48 48 89 58 08 8B DA 48 89 68 10",
        },
        {0x27EBD0, 0x4257C0},
        {0x100, 0x1DC, 0x14, 0x6590, 0x6598, 0x65F8},
        {
            true,
            0x1F2B50,
            0x425790,
            0x413270,
            0x413350,
            0x413390,
            0x4135E0,
            0x2F73F6C,
            0x757040,
            {{0x42BBEC, 0x42D074, 0x42B037}},
            0x42B90F,
            0x72A1B0,
            0x421430,
            0x4242C1,
            0x2F7401C,
            0x2F74020,
            0x1C0,
            0x1C8,
            0x1CA,
            0x32D770,
            0x32E360,
            0x08,
            0xCD8,
            0x32C240,
            0xD00,
            {{0x1360, 0x1888, 0x1DB0}},
            0x08,
            0x110,
            0x118,
            0x11A,
            {{
                "40 55 53 41 55 41 56 48 8D 6C 24",
                "48 83 EC 48 8B 44 24 78",
                "83 3D 39 77 31 00 01",
                "83 3D 59 76 31 00 01",
                "8B 05 1A 76 31 00 C3",
                "83 3D C9 73 31 00 01",
                "40 55 56 41 54 41 55 41 56 41 57 48 8D 6C 24 F9 48 81 EC D8 00 00 00",
                "44 0F B7 51 20 45 85 D2 74 0B 41 83 FA 01 75 0A E9 ? ? ? ? E9 ? ? ? ? C3",
                "4C 8D 35 E8 5E 30 00 44 8B C5 49 8B D6 E8 5D D1 FF FF",
                "40 55 56 57 41 54 41 55 41 56 41 57 48 8D 6C 24 F9 48 81 EC B0 00 00 00",
                "48 8D 1D 75 B4 32 00",
                "48 8D 0D C5 9F 32 00",
                "48 8D 05 0F C0 32 00",
                "4C 8B FF 83 7F 24 00 0F 84 01 01 00 00 B9 C0 84 00 00",
                "40 55 56 41 54 41 55 41 56 48 8D 6C 24 F9 48 81 EC E0 00 00 00 48 8B 05 4C 72 33 00",
            }},
            0x0C,
            0x10,
            0x14,
            0x29E4C0,
            "40 57 41 55 48 81 EC 18 01 00 00 48 8B 05 ? ? ? ? 48 33 C4",
            0x2F74050,
            0x42CB1B,
            "48 8D 05 ? ? ? ? 48 03 D8 44 8B 43 28 41 C1 E0 15",
            0x3305A0,
            "40 55 53 41 54 41 55 41 57 48 8D 6C 24 F9 48 81 EC D0 00 00 00 48 8B 05 ? ? ? ?",
            0xD59,
            0x32FD20,
            "40 55 53 56 41 56 41 57 48 8D 6C 24 F9 48 81 EC C0 00 00 00 48 8B 05 ? ? ? ?",
            0xD35,
            0xCD8,
            0x138,
            0x32F8D0,
            "40 55 53 56 57 41 54 41 55 41 57 48 8D 6C 24 F9 48 81 EC D0 00 00 00 48 8B 05 ? ? ? ?",
            0x12F9,
            {{0x1288, 0xF88}},
            {{0x127C, 0x125C}},
            {{
                {0x32c910, 0x5aae10, 6, 0, 0, true, "40 55 56 57 41 54 41 55 41 56 41 57 48 8D 6C 24 F9 48 81 EC A0 00 00 00 48 8B 05 A9 80 33 00 48"},
                {0x330180, 0x5a9ab0, 7, 0, 0, false, "40 55 56 41 54 41 55 41 56 41 57 48 8D 6C 24 F9 48 81 EC C8 00 00 00 48 8B 05 3A 48 33 00 48 33"},
                {0x32ee90, 0x5aa650, 8, 0, 0, true, "40 55 56 57 41 54 41 55 41 56 41 57 48 8D 6C 24 F9 48 81 EC A0 00 00 00 48 8B 05 29 5B 33 00 48"},
                {0x32dd70, 0x5aaa30, 9, 0, 0, false, "48 89 5C 24 18 55 56 57 41 54 41 55 41 56 41 57 48 8D 6C 24 F9 48 81 EC D0 00 00 00 48 8B 05 45"},
                {0x32eab0, 0x5a9e90, 10, 0x5aa080, 11, false, "40 55 41 54 41 55 41 56 41 57 48 8D 6C 24 F9 48 81 EC D0 00 00 00 48 8B 05 0B 5F 33 00 48 33 C4"},
                {0x32ba40, 0x5a96c0, 12, 0, 0, false, "40 55 53 56 41 54 41 55 41 56 41 57 48 8D 6C 24 F9 48 81 EC C0 00 00 00 48 8B 05 79 8F 33 00 48"},
                {0x32be60, 0x5a94d0, 13, 0, 0, false, "40 55 41 54 41 55 41 56 41 57 48 8D 6C 24 F9 48 81 EC D0 00 00 00 48 8B 05 5B 8B 33 00 48 33 C4"},
                {0x3309b0, 0x5a92e0, 14, 0, 0, false, "40 55 41 54 41 55 41 56 41 57 48 8D 6C 24 F9 48 81 EC D0 00 00 00 48 8B 05 0B 40 33 00 48 33 C4"},
                {0x32d390, 0x5a90f0, 15, 0, 0, false, "40 55 56 41 54 41 55 41 56 41 57 48 8D 6C 24 F9 48 81 EC C8 00 00 00 48 8B 05 2A 76 33 00 48 33"},
                {0x32f3b0, 0x5aa840, 8, 0, 0, true, "40 55 56 57 41 54 41 55 41 56 41 57 48 8D 6C 24 F9 48 81 EC A0 00 00 00 48 8B 05 09 56 33 00 48"},
            }},
            0x130,
            0x415730, 0x42575D,
            "40 56 48 83 EC 40 44 8B DA 8B F1 41 8B 51 08 3B CA 0F 8F ? ? ? ?",
        },
        {
            true,
            0x189360,
            "40 55 41 56 41 57 48 8D 6C 24 B9 48 81 EC 90 00 00 00 48 8B 05 5F B6 4D 00",
            0x42B350,
            "4C 8B DC 55 41 56 41 57 49 8D 6B D8 48 81 EC 10 01 00 00 48 8B 05 6E 96",
            0x2A04C0,
            "4C 8B DC 55 53 56 57 41 57 49 8D 6B A1 48 81 EC D0 00 00 00 48 8B 05 FD 44 3C 00",
            0x2A3D80, "40 53 48 83 EC 20 0F 28 D1 0F 57 C0 0F 2E D0 48 8B D9",
            0x250C30, "40 53 41 56 48 83 EC 28 0F B7 41 10 4C 8B F2 48 8B D9",
            0x1F39A0, "40 57 48 81 EC B0 00 00 00 48 8B 05 ? ? ? ? 48 33 C4 "
                      "48 89 44 24 78 48 8B C2 48 8B F9 4D 85 C0 74 15 48",
            0x6600,  // CInfGame::m_characters.
            0x189E20, "48 89 5C 24 10 48 89 74 24 18 57 48 83 EC 40 44 8B 99 34 06 00 00 "
                      "48 8B F1 8B 99 30 06 00 00",
            0x3752C0, "40 55 53 56 48 8B EC 48 81 EC 80 00 00 00 48 8B 05 ? ? ? ? 48 33 C4",
            0x36BA50, "48 89 5C 24 10 55 56 57 41 54 41 55 41 56 41 57 48 8D 6C 24 A0",
            0xF80,  // CGameArea::m_variables.
            0x0C, 0x11D8, 0x1E80,
            0x36C40B, "45 85 C9 B8 D8 11 00 00 B9 80 1E 00 00 0F 44 C1 44 0F B7 04 30",
            0x29C060, "40 53 48 83 EC 30 8B 81 80 00 00 00 48 8B D9 2B 41 78 99 2B C2 44 8B",
            0x2A1670, "40 55 53 57 41 54 41 55 41 56 41 57 48 8D 6C 24 80 48 81 EC 80 01 00 00",
            0x7CEC,  // CInfGame::m_options.m_soundFXVolume, 0..100.
            // CGameArea::Render's CScreenMap-only green camera rectangle.
            0x415920, "48 89 5C 24 08 48 89 6C 24 10 48 89 74 24 18 57 41 54 41 55",
            0x18986E, "E8 AD C0 28 00 48 8B 05 CE DC 4D 00",
            // CGameSprite::GetActiveStats and CGameEffectSlow::ApplyEffect.
            0x1120, 0x1DC8, 0x4EA4,
            // Ground selection marker, native circle draw, and the two render batches.
            0x3C1FC0, 0x3C20C0, 0x72A9B0, 0x75C1A8, 0x2F73F70, 0x73EDA0, 0x756DF4,
            0x428860, "41 54 41 56 48 81 EC 98 00 00 00 48 8B 0D 36 65 31 00",
            // Ellipse viewport setup and transient XY multipliers (packed / float).
            0x413640, 0x2F73FB0, 0x756E40,
        },
        {{
            {"CRes_Demand", 0x36, BranchInstructionKind::CallRel32, 0xE8, 1, 5, true},
            {"DrawBindTexture", 0x6E, BranchInstructionKind::CallRel32, 0xE8, 1, 5, true},
            {"DrawDisable", 0x7F, BranchInstructionKind::CallRel32, 0xE8, 1, 5, true},
            {"DrawColor", 0x89, BranchInstructionKind::CallRel32, 0xE8, 1, 5, true},
            {"DrawPushState", 0x91, BranchInstructionKind::CallRel32, 0xE8, 1, 5, true},
            {"DrawColorTone", 0xB6, BranchInstructionKind::CallRel32, 0xE8, 1, 5, true},
            {"DrawBegin", 0xC0, BranchInstructionKind::CallRel32, 0xE8, 1, 5, true},
            {"DrawTexCoord", 0xCD, BranchInstructionKind::CallRel32, 0xE8, 1, 5, true},
            {"DrawVertex", 0xDB, BranchInstructionKind::CallRel32, 0xE8, 1, 5, true},
            {"DrawEnd", 0x17A, BranchInstructionKind::CallRel32, 0xE8, 1, 5, true},
            {"DrawPopState", 0x1AD, BranchInstructionKind::JmpRel32, 0xE9, 1, 5, true},
        }},
        {0x3F6DC0,
         "48 89 5C 24 10 48 89 74 24 18 48 89 7C 24 20 41 56 48 83 EC 30 83 79 58 00",
         {0xDC,
          0x402A00,
          0x15F,
          0x4000F0,
          "40 53 48 83 EC 20 8B 02 48 8B DA 48 8D 54 24 38 89 44 24 38 E8 ? ? ? ? "
          "8B 4C 24 38 89 0B 48 83 C4 20 5B C3",
          0x164,
           "8B 4F 30 48 8D 57 34 44 8B 47 08 48 03 D1 44 8B 4C 24 40 44 89 43 5C "
           "44 2B CA 8B 4F 1C 44 03 CF 89 4B 64 8B 47 18 89 43 68 8B 4F 1C 48 89 "
           "54 24 20 8B 57 18 E8 ? ? ? ? 48 8B CF E8 ? ? ? ?"},
          {0x19,
           0x721B70,
           128,
           0x3F70B0,
           "48 89 5C 24 08 57 48 83 EC 20 33 FF 48 8D 15 ? ? ? ? 48 8B D9 39 79 58 "
           "0F 84 ? ? ? ?",
           0x0C,
           0xE2,
           0x408430,
           "40 53 55 56 57 41 54 41 56 41 57 48 81 EC 80 02 00 00 48 8B 05 ? ? ? ? "
           "48 33 C4 48 89 84 24 70 02 00 00"}},
        {
            true,
            0x233F20,
            0x1B8,
            "4C 8B DC 55 41 54 41 56 49 8D 6B A1 48 81 EC C0 00 00 00 48 8B 05 ? ? ? ? "
            "48 33 C4",
            0x254B00,
            0x248,
            "4C 8B DC 55 56 41 57 49 8D 6B A1 48 81 EC D0 00 00 00 48 8B 05 ? ? ? ? "
            "48 33 C4",
            0x29DF60,
            "48 89 5C 24 08 57 48 83 EC 40 48 8B 05 ? ? ? ? 41 8B D9 41 8B F8 "
            "4C 8B D9 4C 8B 90 10 02 00 00 41 80 7A 19 00",
            // EFFECT_STREAMING_ABI_BEGIN
            {0x410E10, 0x411200, 0x254010, 0x2551F0, 0x272A20,
             // Exact BG2EE 2.7.3 function starts, checked against PE unwind ranges.
             // CVidCell ctor takes an eight-byte RESREF by value (RDX).
             "48 89 5C 24 18 48 89 74 24 20 48 89 54 24 10 57 48 83 EC 30",
             "48 89 6C 24 18 56 48 83 EC 20 33 ED 48 89 7C 24 38",
             "40 53 55 56 57 41 54 48 83 EC 40 48 8B 05 ? ? ? ? 48 33 C4",
             "48 89 5C 24 08 48 89 6C 24 10 48 89 74 24 18 48 89 7C 24 20 41 54 41 56 41 57",
             // DestroyGame(this, unsigned char, unsigned char); EEex patches
             // its last call, not this prologue. Do not detour DecodeProjectile.
             "48 89 5C 24 10 48 89 74 24 18 48 89 7C 24 20 55 41 54 41 55 41 56 41 57"},
            // EFFECT_STREAMING_ABI_END
            0x29E190, 0x29E260,
            "48 8B 05 ? ? ? ? 48 8B 88 10 02 00 00 E9 ? ? ? ?",
            "40 53 57 41 54 41 55 41 57 48 83 EC 50 48 8B 0D ? ? ? ? 33 FF 33 DB",
            0x411660,
            "48 89 5C 24 10 48 89 74 24 18 57 48 83 EC 20 48 8B F9 33 DB 48 8B 89 08 01 00 00",
            0xC,  // CProjectileBAM native XYZ, verified in Render and AIUpdate.
            {.bamVtable = 0x59B268, .areaVtable = 0x59BD80, .multiVtable = 0x59BEB8,
             .cowVtable = 0x59BC48,
             .renderVtableSlot = 0x98,
             .area = 0x18, .objectId = 0x48, .renderMode = 0x62, .nativeSpeed = 0x64,
             .extendedFlags = 0x188, .hasTravelDrawing = 0x21C, .drawsHalo = 0x200,
             .drawsShadow = 0x210, .areaArrived = 0x3C8,
             .timeStop = 0x9690, .fxPrep = 0x29E1B0, .prepCall = 0x23434E,
             .clipCall = 0x234487, .renderCall = 0x2344D8,
             .fxPrepSignature =
                 "48 83 EC 68 48 8B 05 ? ? ? ? 48 33 C4 48 89 44 24 50 4C 8B 9C 24 90 00 00 00",
             .litFxPrep = 0x2A4090, .litPrepCall = 0x23432C, .haloRenderCall = 0x2A43A1,
             .litFxPrepSignature =
                 "4C 8B DC 55 41 54 41 55 41 57 49 8D 6B C1 48 81 EC C8 00 00 00 48 8B 05 ? ? ? ?"},
            0x2352F0, 0x235635, 0xC,  // SkyStrike Render, final FXRender call, VVC native XYZ.
            "4C 8B DC 55 57 49 8D 6B A1 48 81 EC C8 00 00 00 48 8B 05 ? ? ? ? 48 33 C4",
            {.renderers = {{
                 {0x234520, 0x59B4D8, 0x3B8, 0x2347D1, 0x234838, 0x234875,
                  "4C 8B DC 55 53 49 8D 6B A1 48 81 EC C8 00 00 00 48 8B 05 ? ? ? ? 48 33 C4"},
                 {0x234A20, 0x59B3A0, 0x3B9, 0x234CFE, 0x234D65, 0x234DA0,
                  "4C 8B DC 55 57 49 8D 6B A1 48 81 EC C8 00 00 00 48 8B 05 ? ? ? ? 48 33 C4"},
             }},
             .fixedOrigin = 0xCC, .fixedStep = 0xD4, .heightDifference = 0x3BC, .groundLayer = 0x28,
             .groundOffset = 0x180C10,
             .groundOffsetSignature = "48 89 5C 24 08 48 89 74 24 10 57 48 83 EC 30 44 3A 05"},
            {.emitTrail = 0x258DA0, .emitTrailCall = 0x228E1A, .lookupObject = 0x276700,
             .prepCall = 0x254F4D, .clipCall = 0x255098, .renderCall = 0x2550D7,
             .missileId = 0x60, .targetId = 0x6C, .targetPosition = 0xF8,
             .childListTail = 0x230, .childListCount = 0x238, .childListNodeId = 0x10,
             .rootMissile = 212, .bounceMissile = 240,
             .emitTrailSignature = "40 55 53 41 54 41 55 41 56 41 57 48 8B EC 48 83 EC 78",
             .lookupObjectSignature = "48 C7 02 00 00 00 00 83 F9 FF 74 49 8B C1 41 B8 FF 7F 00 00"},
        },
        {
            true,
            0x411780,
            "48 89 5C 24 10 48 89 74 24 18 57 48 83 EC 20 48 8B F9 33 DB 48 8B 89 08 01 00 00",
            0x110,
            0x118,
            0x11A,
            0x11C,
            0x424780,
            "40 53 56 57 41 54 41 55 41 56 41 57 48 81 EC 90 00 00 00 48 8B 05 ? ? ? ? "
            "48 33 C4 48 89 44 24 70",
            0x425530,
            "4C 89 4C 24 20 55 53 56 41 55 41 56 41 57 48 8B EC 48 83 EC 68 "
            "48 8B 05 ? ? ? ? 48 33 C4",
            0x1F7C7D,
            "E8 ? ? ? ? 0F B7 9D B0 02 00 00 4C 8B AC 24 40 03 00 00",
            0x194B91, "E8 CA 96 10 00 40 84 FF",
            0x194C9F, "E8 4C 93 10 00 33 C9",
            0x29DFF0, "41 54 41 55 41 57 48 81 EC 90 00 00 00 48 8B 05 ? ? ? ?",
        },
        0x7DD4,  // CInfGame::m_options.m_bUseNearestNeighbourScaling.
        {
            // CGameAnimation::SetAnimationType, CResHelper<CResCell>::SetResRef,
            // CItem::Equip; the latter LEAs CGameSprite::m_animation at +0x3C40.
            0x28CB60, "48 89 5C 24 08 48 89 6C 24 10 48 89 74 24 18 57 48 83 EC 20 48 8B D9",
            0x14D080, "48 89 5C 24 18 48 89 74 24 20 57 48 83 EC 30 48 8B 05 ? ? ? ? 48 33 C4",
            0x1FAEB0, "40 53 55 56 41 55 41 57 48 81 EC 90 00 00 00 48 8B 05 ? ? ? ? 48 33 C4",
            0x3C40,
        },
        {
            // EEex 1.2.0 and 1.3.1: the two deadline-aware SDL_Delay calls in Override_Update.
            0x448510, "48 FF 25 81 20 14 00 CC CC CC CC CC CC CC CC CC",
            {{{"41 83 BD 30 10 00 00 00 75 5B 2B C1 8B C8 FF 15 ? ? ? ? EB 4F", 14},
              {"48 63 0D ? ? ? ? 48 3B D1 7C 0A 2B D1 8B CA FF 15 ? ? ? ?", 16}}},
        },
    },
};

static_assert(validate_pattern_format(kKnownBuilds[0].patterns.loadArea),
              "LoadArea pattern format is invalid");
static_assert(validate_pattern_format(kKnownBuilds[0].patterns.renderTexture),
              "RenderTexture pattern format is invalid");
static_assert(kKnownBuilds[0].validate(), "Known build manifest is invalid");
static_assert(validate_pattern_format(kKnownBuilds[1].patterns.loadArea),
              "2.7.3 LoadArea pattern format is invalid");
static_assert(validate_pattern_format(kKnownBuilds[1].patterns.renderTexture),
              "2.7.3 RenderTexture pattern format is invalid");
static_assert(validate_pattern_format(kKnownBuilds[1].pvrDemand.signature),
              "2.7.3 CResPVR::Demand pattern format is invalid");
static_assert(validate_pattern_format(
                  kKnownBuilds[1].pvrDemand.decodeBoundary.uncompressSignature),
              "2.7.3 PVR uncompress pattern format is invalid");
static_assert(validate_pattern_format(
                  kKnownBuilds[1].pvrDemand.decodeBoundary.consumeWindowSignature),
              "2.7.3 PVR consume-window pattern format is invalid");
static_assert(validate_pattern_format(
                  kKnownBuilds[1].pvrDemand.lifecycleBoundary.cacheReleaseSignature),
              "2.7.3 PVR cache-release pattern format is invalid");
static_assert(validate_pattern_format(
                  kKnownBuilds[1].pvrDemand.lifecycleBoundary.resourceFileOpenSignature),
              "2.7.3 CRes file-open pattern format is invalid");
static_assert(kKnownBuilds[1].validate(), "2.7.3 build manifest is invalid");
static_assert(validate_pattern_format(kKnownBuilds[2].patterns.loadArea),
              "BG2EE 2.7.3 LoadArea pattern format is invalid");
static_assert(validate_pattern_format(kKnownBuilds[2].patterns.renderTexture),
              "BG2EE 2.7.3 RenderTexture pattern format is invalid");
static_assert(validate_pattern_format(kKnownBuilds[2].pvrDemand.signature),
              "BG2EE 2.7.3 CResPVR::Demand pattern format is invalid");
static_assert(validate_pattern_format(
                  kKnownBuilds[2].pvrDemand.decodeBoundary.uncompressSignature),
              "BG2EE 2.7.3 PVR uncompress pattern format is invalid");
static_assert(validate_pattern_format(
                  kKnownBuilds[2].pvrDemand.decodeBoundary.consumeWindowSignature),
              "BG2EE 2.7.3 PVR consume-window pattern format is invalid");
static_assert(validate_pattern_format(
                  kKnownBuilds[2].pvrDemand.lifecycleBoundary.cacheReleaseSignature),
              "BG2EE 2.7.3 PVR cache-release pattern format is invalid");
static_assert(validate_pattern_format(
                  kKnownBuilds[2].pvrDemand.lifecycleBoundary.resourceFileOpenSignature),
              "BG2EE 2.7.3 CRes file-open pattern format is invalid");
static_assert(validate_pattern_format(
                  kKnownBuilds[2].areaAnimations.infinityFxRenderClippingPolysSignature),
              "BG2EE 2.7.3 FXRenderClippingPolys pattern format is invalid");
static_assert(validate_pattern_format(
                  kKnownBuilds[2].areaAnimations.fxSurfacePoolReferenceSignature),
              "BG2EE 2.7.3 FX surface-pool reference pattern format is invalid");
static_assert(validate_pattern_format(
                  kKnownBuilds[2].effectAnimations.projectileBamRenderSignature),
              "BG2EE 2.7.3 projectile render signature format is invalid");
static_assert(validate_pattern_format(
                  kKnownBuilds[2].effectAnimations.vvcVidCellRenderSignature),
              "BG2EE 2.7.3 VVC render signature format is invalid");
static_assert(validate_pattern_format(
                  kKnownBuilds[2].effectAnimations.infinityFxRenderSignature),
              "BG2EE 2.7.3 effect FXRender signature format is invalid");
static_assert(validate_pattern_format(
                  kKnownBuilds[2].itemIcons.vidCellGetCurrentFrameSizeSignature),
              "BG2EE 2.7.3 item CVidCell frame-size signature format is invalid");
static_assert(validate_pattern_format(kKnownBuilds[2].itemIcons.vidCellRenderSignature),
              "BG2EE 2.7.3 item CVidCell render signature format is invalid");
static_assert(validate_pattern_format(
                  kKnownBuilds[2].itemIcons.vidCellCommonRenderTextureSignature),
              "BG2EE 2.7.3 item common texture-composition signature format is invalid");
static_assert(validate_pattern_format(
                  kKnownBuilds[2].itemIcons.groundItemVidCellRenderCallSignature),
              "BG2EE 2.7.3 ground-item CVidCell call signature format is invalid");
static_assert([] {
  for (const auto signature : kKnownBuilds[2].areaAnimations.signatures) {
    if (!validate_pattern_format(signature)) return false;
  }
  return true;
}(), "BG2EE 2.7.3 area-animation signature format is invalid");
static_assert(validate_pattern_format(
                  kKnownBuilds[2].areaAnimations.monsterQuadrantRenderSignature),
              "BG2EE 2.7.3 MonsterQuadrant Render signature format is invalid");
static_assert(validate_pattern_format(
                  kKnownBuilds[2].areaAnimations.multiNewRenderSignature),
              "BG2EE 2.7.3 MultiNew Render signature format is invalid");
static_assert(validate_pattern_format(
                  kKnownBuilds[2].areaAnimations.monsterMultiRenderSignature),
              "BG2EE 2.7.3 MonsterMulti Render signature format is invalid");
static_assert(
    validate_pattern_format(kKnownBuilds[2].worldOverlay.gameAreaRenderSignature),
    "BG2EE 2.7.3 CGameArea::Render signature format is invalid");
static_assert(validate_pattern_format(kKnownBuilds[2].worldOverlay.drawFlushGlSignature),
              "BG2EE 2.7.3 DrawFlush_GL signature format is invalid");
static_assert(validate_pattern_format(kKnownBuilds[2].worldOverlay.infinityRenderSignature),
              "BG2EE 2.7.3 CInfinity::Render signature format is invalid");
static_assert(validate_pattern_format(kKnownBuilds[2].worldOverlay.infinitySetZoomSignature),
              "BG2EE 2.7.3 CInfinity::SetZoom signature format is invalid");
static_assert(validate_pattern_format(kKnownBuilds[2].worldOverlay.tiledObjectCheckStateSignature));
static_assert(validate_pattern_format(kKnownBuilds[2].worldOverlay.floatingTextRenderSignature));
static_assert(validate_pattern_format(kKnownBuilds[2].worldOverlay.gameAreaRenderZoomedSignature));
static_assert(validate_pattern_format(kKnownBuilds[2].worldOverlay.spriteSetSequenceSignature));
static_assert(validate_pattern_format(kKnownBuilds[2].worldOverlay.spriteRenderSignature));
static_assert(validate_pattern_format(kKnownBuilds[2].creaturePosePrefetch.setAnimationTypeSignature));
static_assert(validate_pattern_format(kKnownBuilds[2].creaturePosePrefetch.setBamResrefSignature));
static_assert(validate_pattern_format(kKnownBuilds[2].creaturePosePrefetch.equipItemSignature));
static_assert(validate_pattern_format(kKnownBuilds[2].worldOverlay.spriteTransparencyReadSignature));
static_assert(validate_pattern_format(kKnownBuilds[2].worldOverlay.infinityRenderGroundShadowsSignature));
static_assert(kKnownBuilds[2].validate(), "BG2EE 2.7.3 build manifest is invalid");
}  // namespace

const BuildManifest& current_manifest() noexcept { return kKnownBuilds[0]; }

const MapTerrainRuntime* map_terrain_runtime(const BuildManifest& manifest) noexcept {
    // BG2EE 2.7.3.0 x64. Constructor, SetResID and ownership calls are from
    // CInfinity::AttachWED / FreeWED. Screen fields agree with EEex map zoom.
    static constexpr MapTerrainRuntime runtime{
        {0x2A4570, "89 54 24 10 56 57 41 54 41 55 48 83 EC 48"},
        {0x29B010, "48 89 5C 24 08 57 48 83 EC 20 48 8B F9 48 8B DA"},
        {0x2A38A0, "48 89 5C 24 20 4C 89 44 24 18 55 56 57 48 83 EC 20"},
        {0x403790, "40 53 55 56 57 41 56 48 81 EC A0 00 00 00"},
        {0x3F6D50, "40 53 48 83 EC 20 48 8B D9 48 85 C9"},
        {0x402FE0, "48 85 C9 74 58 53 48 83 EC 20"},
        {0x4FDAB8, "C7 44 24 10 00 00 00 00 8B 44 24 10 E9"},
        {0x45E690, "E9 8B 79 F7 FF"},
        {0x411320, "E9 DB FD 00 00"},
        0x667548, 0x208, 0x10E0, 0x1110, 0xBA8,
    };
    return manifest.buildId == kKnownBuilds[2].buildId ? &runtime : nullptr;
}

std::optional<std::reference_wrapper<const BuildManifest>> find_manifest(
    std::string_view buildId) noexcept {
  for (const auto& manifest : kKnownBuilds) {
    if (manifest.buildId == buildId) {
      return manifest;
    }
  }
  return std::nullopt;
}

std::optional<std::reference_wrapper<const BuildManifest>> find_manifest_for_version(
    std::uint16_t major, std::uint16_t minor, std::uint16_t patch,
    std::uint16_t revision) noexcept {
  for (const auto& manifest : kKnownBuilds) {
    if (manifest.executableVersion.matches(major, minor, patch, revision)) {
      return manifest;
    }
  }
  return std::nullopt;
}

std::optional<std::reference_wrapper<const BuildManifest>> find_manifest_for_identity(
    std::uint16_t major, std::uint16_t minor, std::uint16_t patch, std::uint16_t revision,
    std::string_view productName) {
  for (const auto& manifest : kKnownBuilds) {
    if (manifest.executableVersion.matches(major, minor, patch, revision) &&
        supports_product_name(manifest, productName)) {
      return manifest;
    }
  }
  return std::nullopt;
}

bool supports_product_name(const BuildManifest& manifest, std::string_view productName) {
  const auto normalizedCandidate = normalize_product_name(productName);
  if (normalizedCandidate.empty()) return false;
  for (const auto expected : manifest.supportedProductNames) {
    if (!expected.empty() && normalize_product_name(expected) == normalizedCandidate) return true;
  }
  return false;
}

const BuildManifest* detect_manifest(ExecutableVersion* detectedVersion,
                                     std::string* detectedProductName) noexcept {
  if (detectedVersion) *detectedVersion = {};
  if (detectedProductName) detectedProductName->clear();
#ifdef _WIN64
  try {
    wchar_t executablePath[MAX_PATH]{};
    const auto pathLength = GetModuleFileNameW(nullptr, executablePath, MAX_PATH);
    if (pathLength == 0 || pathLength >= MAX_PATH) {
      return nullptr;
    }

    DWORD ignored = 0;
    const auto versionBytes = GetFileVersionInfoSizeW(executablePath, &ignored);
    if (versionBytes == 0) {
      return nullptr;
    }

    std::vector<std::byte> versionData(versionBytes);
    if (!GetFileVersionInfoW(executablePath, 0, versionBytes, versionData.data())) {
      return nullptr;
    }

    VS_FIXEDFILEINFO* fixedInfo = nullptr;
    UINT fixedInfoBytes = 0;
    if (!VerQueryValueW(versionData.data(), L"\\", reinterpret_cast<void**>(&fixedInfo),
                        &fixedInfoBytes) ||
        !fixedInfo || fixedInfoBytes < sizeof(VS_FIXEDFILEINFO) ||
        fixedInfo->dwSignature != 0xFEEF04BD) {
      return nullptr;
    }

    const auto major = static_cast<std::uint16_t>(HIWORD(fixedInfo->dwFileVersionMS));
    const auto minor = static_cast<std::uint16_t>(LOWORD(fixedInfo->dwFileVersionMS));
    const auto patch = static_cast<std::uint16_t>(HIWORD(fixedInfo->dwFileVersionLS));
    const auto revision = static_cast<std::uint16_t>(LOWORD(fixedInfo->dwFileVersionLS));
    if (detectedVersion) *detectedVersion = {major, minor, patch, revision};
    const auto productName = read_product_name(versionData);
    if (detectedProductName) *detectedProductName = productName;
    // Several games share a fixed file version because they ship the same
    // unified engine image, so the product name is part of the identity: select
    // the manifest that matches both, not merely the first version match.
    if (const auto manifest =
            find_manifest_for_identity(major, minor, patch, revision, productName)) {
      return &manifest->get();
    }
    return nullptr;
  } catch (...) {
    return nullptr;
  }
#else
  (void)detectedVersion;
  return nullptr;
#endif
}
}  // namespace iee::game
