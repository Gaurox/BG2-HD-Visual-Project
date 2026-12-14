#include "config.h"
#include "water_overlay_policy.h"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <fstream>
#include <limits>
#include <optional>
#include <stdexcept>
#include <string_view>

#ifdef _WIN64
#include <windows.h>
#endif

namespace iee::core {

constexpr std::string_view customAnimationPrefix = "EnableCustomAnimation";
static std::string trim(std::string s) {
  auto issp = [](unsigned char c) { return c == ' ' || c == '\t' || c == '\r' || c == '\n'; };
  s.erase(s.begin(), std::find_if(s.begin(), s.end(), [&](unsigned char c) { return !issp(c); }));
  s.erase(std::find_if(s.rbegin(), s.rend(), [&](unsigned char c) { return !issp(c); }).base(),
          s.end());
  return s;
}

static bool ensure_parent_dir(const std::filesystem::path& p) {
  std::error_code ec;
  const auto d = p.parent_path();
  if (d.empty() || std::filesystem::exists(d)) return true;
  return std::filesystem::create_directories(d, ec) && !ec;
}

static bool iequals(std::string a, std::string b) {
  const auto lower = [](unsigned char c) { return static_cast<char>(::tolower(c)); };
  std::transform(a.begin(), a.end(), a.begin(), lower);
  std::transform(b.begin(), b.end(), b.begin(), lower);
  return a == b;
}

static std::optional<bool> parse_bool(const std::string& s) {
  if (iequals(s, "1") || iequals(s, "true") || iequals(s, "yes") || iequals(s, "on")) return true;
  if (iequals(s, "0") || iequals(s, "false") || iequals(s, "no") || iequals(s, "off")) return false;
  return std::nullopt;
}

static std::optional<CreatureSpriteFilterMode> parse_creature_sprite_filter_mode(
    const std::string& s) {
  if (iequals(s, "Nearest")) return CreatureSpriteFilterMode::Nearest;
  if (iequals(s, "Linear")) return CreatureSpriteFilterMode::Linear;
  if (iequals(s, "CatmullRom")) return CreatureSpriteFilterMode::CatmullRom;
  if (iequals(s, "Box")) return CreatureSpriteFilterMode::Box;
  if (iequals(s, "Mipmaps")) return CreatureSpriteFilterMode::Mipmaps;
  return std::nullopt;
}

const char* creature_sprite_filter_mode_name(CreatureSpriteFilterMode mode) noexcept {
  switch (mode) {
    case CreatureSpriteFilterMode::Nearest:
      return "Nearest";
    case CreatureSpriteFilterMode::Linear:
      return "Linear";
    case CreatureSpriteFilterMode::CatmullRom:
      return "CatmullRom";
    case CreatureSpriteFilterMode::Box:
      return "Box";
    case CreatureSpriteFilterMode::Mipmaps:
      return "Mipmaps";
  }
  return "Nearest";
}

static std::optional<float> parse_float(const std::string& s) {
  try {
    std::size_t parsedBytes = 0;
    const float value = std::stof(s, &parsedBytes);
    return parsedBytes == s.size() && std::isfinite(value) ? std::optional<float>{value}
                                                           : std::nullopt;
  } catch (const std::invalid_argument&) {
    return std::nullopt;
  } catch (const std::out_of_range&) {
    return std::nullopt;
  }
}

static std::optional<std::uint32_t> parse_u32(const std::string& s) {
  try {
    std::size_t parsedBytes = 0;
    const auto value = std::stoull(s, &parsedBytes, 10);
    if (parsedBytes != s.size() || value > (std::numeric_limits<std::uint32_t>::max)()) {
      return std::nullopt;
    }
    return static_cast<std::uint32_t>(value);
  } catch (const std::invalid_argument&) {
    return std::nullopt;
  } catch (const std::out_of_range&) {
    return std::nullopt;
  }
}

static void normalize(EngineConfig& cfg) noexcept {
  cfg.effectCpuCacheMiB = std::clamp(cfg.effectCpuCacheMiB, 32u, 8192u);
  cfg.effectInFlightMiB = std::clamp(cfg.effectInFlightMiB, 1u, cfg.effectCpuCacheMiB);
  cfg.effectHeadCacheMiB = std::min(cfg.effectHeadCacheMiB, cfg.effectCpuCacheMiB / 2);
  cfg.effectGpuCacheMiB = std::clamp(cfg.effectGpuCacheMiB, 8u, 1024u);
  cfg.effectMetadataMiB = std::clamp(cfg.effectMetadataMiB, 1u, 256u);
  cfg.effectPackGiB = std::clamp(cfg.effectPackGiB, 1u, 4096u);
  cfg.effectMaxResources = std::clamp(cfg.effectMaxResources, 1u, 65536u);
  cfg.effectPrefetchMs = std::clamp(cfg.effectPrefetchMs, 0u, 2000u);
  cfg.waterOverlayStrength = route2_water_strength(cfg.waterOverlayStrength);
  if (!std::isfinite(cfg.maxAnisotropy)) cfg.maxAnisotropy = 8.0f;
  if (!std::isfinite(cfg.lodBias)) cfg.lodBias = -0.25f;
  if (!std::isfinite(cfg.mapPagePrewarmBudgetMs)) cfg.mapPagePrewarmBudgetMs = 8.0f;
  cfg.maxAnisotropy = std::clamp(cfg.maxAnisotropy, 1.0f, 64.0f);
  cfg.lodBias = std::clamp(cfg.lodBias, -4.0f, 4.0f);
  cfg.mapPagePrewarmPagesPerFrame =
      std::clamp(cfg.mapPagePrewarmPagesPerFrame, std::uint32_t{1}, std::uint32_t{8});
  cfg.mapPagePrewarmBudgetMs = std::clamp(cfg.mapPagePrewarmBudgetMs, 0.25f, 50.0f);
  if (cfg.mapAreaZoomMaxStepMs != 0)
    cfg.mapAreaZoomMaxStepMs = std::clamp(cfg.mapAreaZoomMaxStepMs, 12u, 50u);
  cfg.mapPagePrewarmMaxPages =
      std::clamp(cfg.mapPagePrewarmMaxPages, std::uint32_t{1}, std::uint32_t{96});
  cfg.mapPagePrewarmDelayFrames =
      std::clamp(cfg.mapPagePrewarmDelayFrames, std::uint32_t{0}, std::uint32_t{600});
}

struct ConfigParseState {
  bool creatureSpriteFilterPresent{};
};

static void apply_kv(EngineConfig& cfg, ConfigParseState& state, const std::string& section,
                     const std::string& key, const std::string& val,
                     ConfigLoadDiagnostics* diagnostics) {
  const auto assign_bool = [&](bool& target) {
    if (const auto parsed = parse_bool(val)) {
      target = *parsed;
    } else if (diagnostics) {
      ++diagnostics->invalidValues;
    }
  };
  const auto assign_float = [&](float& target) {
    if (const auto parsed = parse_float(val)) {
      target = *parsed;
    } else if (diagnostics) {
      ++diagnostics->invalidValues;
    }
  };
  const auto assign_u32 = [&](std::uint32_t& target) {
    if (const auto parsed = parse_u32(val)) {
      target = *parsed;
    } else if (diagnostics) {
      ++diagnostics->invalidValues;
    }
  };

  // [Core]
  if (iequals(section, "core")) {
    if (iequals(key, "VerboseLogs"))
      assign_bool(cfg.enableVerboseLogging);
    else if (iequals(key, "PerformanceLogs"))
      assign_bool(cfg.enablePerformanceLogging);
    return;
  }

  // [Rendering]
  if (iequals(section, "rendering")) {
    if (iequals(key, "EnableAnisotropicFiltering"))
      assign_bool(cfg.enableAnisotropicFiltering);
    else if (iequals(key, "MaxAnisotropy"))
      assign_float(cfg.maxAnisotropy);
    else if (iequals(key, "LODBias"))
      assign_float(cfg.lodBias);
    else if (iequals(key, "EnableTileMipmaps"))
      assign_bool(cfg.enableTileMipmaps);
    else if (iequals(key, "ForceTextureFilterEveryDraw"))
      assign_bool(cfg.forceTextureFilterEveryDraw);
    else if (iequals(key, "EnableWTPOOLTileTrace"))
      assign_bool(cfg.enableWtpoolTileTrace);
    else if (iequals(key, "BypassWTPOOLTileRenderHook"))
      assign_bool(cfg.bypassWtpoolTileRenderHook);
    else if (iequals(key, "EnableTilePageDiagnostics"))
      assign_bool(cfg.enableTilePageDiagnostics);
    else if (iequals(key, "EnableMapPvrPhaseDiagnostics"))
      assign_bool(cfg.enableMapPvrPhaseDiagnostics);
    else if (iequals(key, "MapAreaZoomMaxStepMs"))
      assign_u32(cfg.mapAreaZoomMaxStepMs);
    else if (iequals(key, "EnableMapAreaZoomCatchUp"))
      assign_bool(cfg.enableMapAreaZoomCatchUp);
    else if (iequals(key, "EnableMapPagePrewarm"))
      assign_bool(cfg.enableMapPagePrewarm);
    else if (iequals(key, "EnableMapPageOffframeProbe"))
      assign_bool(cfg.enableMapPageOffframeProbe);
    else if (iequals(key, "EnableMapPageOffframeConsume"))
      assign_bool(cfg.enableMapPageOffframeConsume);
    else if (iequals(key, "EnableMapPagePrepare"))
      assign_bool(cfg.enableMapPagePrepare);
    else if (iequals(key, "EnableMapPagePrepareFastInflate"))
      assign_bool(cfg.enableMapPagePrepareFastInflate);
    else if (iequals(key, "Ar1000MapPriorityHoldSeconds"))
      assign_u32(cfg.ar1000MapPriorityHoldSeconds);
    else if (iequals(key, "EnableAr1000MapDeferredPriority"))
      assign_bool(cfg.enableAr1000MapDeferredPriority);
    else if (iequals(key, "EnablePvrLibdeflate"))
      assign_bool(cfg.enablePvrLibdeflate);
    else if (iequals(key, "MapPagePrepareCache"))
      cfg.mapPagePrepareCache = std::filesystem::path(std::string(val));
    else if (iequals(key, "EnableMapPagePreload"))
      assign_bool(cfg.enableMapPagePreload);
    else if (iequals(key, "EnableAr1000MapPreload30Fps"))
      assign_bool(cfg.enableAr1000MapPreload30Fps);
    else if (iequals(key, "MapPagePreloadBindings"))
      cfg.mapPagePreloadBindings = std::filesystem::path(std::string(val));
    else if (iequals(key, "MapPagePrewarmPagesPerFrame"))
      assign_u32(cfg.mapPagePrewarmPagesPerFrame);
    else if (iequals(key, "MapPagePrewarmBudgetMs"))
      assign_float(cfg.mapPagePrewarmBudgetMs);
    else if (iequals(key, "MapPagePrewarmMaxPages"))
      assign_u32(cfg.mapPagePrewarmMaxPages);
    else if (iequals(key, "MapPagePrewarmDelayFrames"))
      assign_u32(cfg.mapPagePrewarmDelayFrames);
    else if (iequals(key, "EnableFullFrameFXAA"))
      assign_bool(cfg.enableFullFrameFxaa);
    else if (iequals(key, "EnableFullFrameSSAA2x"))
      assign_bool(cfg.enableFullFrameSsaa2x);
    return;
  }

  // [Shaders]
  if (iequals(section, "shaders")) {
    if (iequals(key, "DumpEngineShaders"))
      assign_bool(cfg.dumpEngineShaders);
    else if (iequals(key, "EnableDebugHotkeys"))
      assign_bool(cfg.enableDebugHotkeys);
    else if (iequals(key, "EnableWaterEffect"))
      assign_bool(cfg.enableWaterEffect);
    else if (iequals(key, "EnableWaterOverlayRoute2"))
      assign_bool(cfg.enableWaterOverlayRoute2);
    else if (iequals(key, "EnableParallelWaterValidation"))
      assign_bool(cfg.enableParallelWaterValidation);
    else if (iequals(key, "EnableBatchedStartupHooks"))
      assign_bool(cfg.enableBatchedStartupHooks);
    else if (iequals(key, "WaterOverlayStrength"))
      assign_float(cfg.waterOverlayStrength);
    else if (iequals(key, "EnableBamUiTextureProbe"))
      assign_bool(cfg.enableBamUiTextureProbe);
    else if (iequals(key, "EnableAM3000AFrameX4Test"))
      assign_bool(cfg.enableAM3000AFrameX4Test);
    else if (iequals(key, "EnableAM0700AAnimationX4Test"))
      assign_bool(cfg.enableAM0700AAnimationX4Test);
    else if (iequals(key, "EnableAM0205EAnimationX4Test"))
      assign_bool(cfg.enableAM0205EAnimationX4Test);
    else if (iequals(key, "EnableItemIconX2"))
      assign_bool(cfg.enableItemIconX2);
    else if (iequals(key, "EnableGroundItemIconX2"))
      assign_bool(cfg.enableGroundItemIconX2);
    else if (iequals(key, "EnableItemDescriptionX4"))
      assign_bool(cfg.enableItemDescriptionX4);
    else if (iequals(key, "EnableAreaAnimationX4"))
      assign_bool(cfg.enableAreaAnimationX4);
    else if (iequals(key, "EnableProgressiveAreaAnimation"))
      assign_bool(cfg.enableProgressiveAreaAnimation);
    else if (iequals(key, "EnableEffectAnimationX4"))
      assign_bool(cfg.enableEffectAnimationX4);
    else if (iequals(key, "EnableEffectAnimationStreaming"))
      assign_bool(cfg.enableEffectAnimationStreaming);
    else if (iequals(key, "EnableEffectTextureLinearFiltering"))
      assign_bool(cfg.enableEffectTextureLinearFiltering);
    else if (iequals(key, "EnableEffectStreamingTrace"))
      assign_bool(cfg.enableEffectStreamingTrace);
    else if (iequals(key, "EnableProjectilePositionTrace"))
      assign_bool(cfg.enableProjectilePositionTrace);
    else if (iequals(key, "EnableProjectileMotionPrototype"))
      assign_bool(cfg.enableProjectileMotionPrototype);
    else if (iequals(key, "EffectCpuCacheMiB")) { if (auto v = parse_u32(val)) cfg.effectCpuCacheMiB = *v; }
    else if (iequals(key, "EffectInFlightMiB")) { if (auto v = parse_u32(val)) cfg.effectInFlightMiB = *v; }
    else if (iequals(key, "EffectHeadCacheMiB")) { if (auto v = parse_u32(val)) cfg.effectHeadCacheMiB = *v; }
    else if (iequals(key, "EffectGpuCacheMiB")) { if (auto v = parse_u32(val)) cfg.effectGpuCacheMiB = *v; }
    else if (iequals(key, "EffectMetadataMiB")) { if (auto v = parse_u32(val)) cfg.effectMetadataMiB = *v; }
    else if (iequals(key, "EffectPackGiB")) { if (auto v = parse_u32(val)) cfg.effectPackGiB = *v; }
    else if (iequals(key, "EffectMaxResources")) { if (auto v = parse_u32(val)) cfg.effectMaxResources = *v; }
    else if (iequals(key, "EffectPrefetchMs")) { if (auto v = parse_u32(val)) cfg.effectPrefetchMs = *v; }
    else if (iequals(key, "EnableNativeOcclusionProbe"))
      assign_bool(cfg.enableNativeOcclusionProbe);
    else if (iequals(key, "EnableNativeOcclusionBridge"))
      assign_bool(cfg.enableNativeOcclusionBridge);
    else if (iequals(key, "EnableCreatureSpriteUpscaleTest"))
      assign_bool(cfg.enableCreatureSpriteUpscaleTest);
    else if (iequals(key, "EnableCreatureSpriteX2Test"))
      assign_bool(cfg.enableCreatureSpriteX2Test);
    else if (iequals(key, "EnableCreatureSpritePaletteTrace"))
      assign_bool(cfg.enableCreatureSpritePaletteTrace);
    else if (iequals(key, "EnableCreatureCadenceTrace"))
      assign_bool(cfg.enableCreatureCadenceTrace);
    else if (iequals(key, "EnableCreatureSpriteInterpolation"))
      assign_bool(cfg.enableCreatureSpriteInterpolation);
    else if (iequals(key, "EnablePaperdollUIProbe"))
      assign_bool(cfg.enablePaperdollUIProbe);
    else if (iequals(key, "EnablePaperdollQ3mTest"))
      assign_bool(cfg.enablePaperdollQ3mTest);
    else if (iequals(key, "EnableCreatureSpriteP4Probe"))
      assign_bool(cfg.enableCreatureSpriteP4Probe);
    else if (iequals(key, "EnableCreaturePosePerformance"))
      assign_bool(cfg.enableCreaturePosePerformance);
    else if (iequals(key, "CreaturePoseMetadataPlan"))
      cfg.creaturePoseMetadataPlan = std::filesystem::path(std::string(val));
    else if (iequals(key, "CreatureSpriteP4Output"))
      cfg.creatureSpriteP4Output = std::filesystem::path(val);
    else if (iequals(key, "EnableCreatureSpriteLinearFiltering"))
      assign_bool(cfg.enableCreatureSpriteLinearFiltering);
    else if (iequals(key, "CreatureSpriteFilter")) {
      state.creatureSpriteFilterPresent = true;
      if (const auto parsed = parse_creature_sprite_filter_mode(val)) {
        cfg.creatureSpriteFilter = *parsed;
      } else {
        cfg.creatureSpriteFilter = CreatureSpriteFilterMode::Nearest;
        if (diagnostics) ++diagnostics->invalidValues;
      }
    }
    else if (iequals(key, "CreatureSpriteFilterFollowGame"))
      assign_bool(cfg.creatureSpriteFilterFollowGame);
    else if (iequals(key, "CreatureSpriteFilterAnimation")) {
      try {
        std::size_t consumed = 0;
        const auto animation = std::stoul(val, &consumed, 0);
        if (consumed != val.size() || animation > 0xffffu || val.front() == '-')
          throw std::invalid_argument("animation");
        cfg.creatureSpriteFilterAnimation = static_cast<std::uint16_t>(animation);
      } catch (...) {
        // Invalid scope must never broaden a filter experiment to other families.
        cfg.creatureSpriteFilterAnimation = 0xffffu;
        if (diagnostics) ++diagnostics->invalidValues;
      }
    }
    else if (iequals(key, "EnableBridgeTransitionPreview"))
      assign_bool(cfg.enableBridgeTransitionPreview);
    else if (key.size() == customAnimationPrefix.size() + 6 &&
             iequals(key.substr(0, customAnimationPrefix.size()), std::string(customAnimationPrefix))) {
      auto area = key.substr(customAnimationPrefix.size());
      for (auto& ch : area) ch = static_cast<char>(std::toupper(static_cast<unsigned char>(ch)));
      const auto enabled = parse_bool(val);
      if (enabled && area.compare(0, 2, "AR") == 0 &&
          area.find_first_not_of("0123456789", 2) == std::string::npos) {
        if (*enabled) cfg.disabledCustomAnimations.erase(area);
        else cfg.disabledCustomAnimations.insert(area);
      } else if (diagnostics) {
        ++diagnostics->invalidValues;
      }
    }
    else if (iequals(key, "EnableBigLogoX4Test"))
      assign_bool(cfg.enableBigLogoX4Test);
    else if (iequals(key, "EnableMainMenuX4Test"))
      assign_bool(cfg.enableMainMenuX4Test);
    else if (iequals(key, "EnableSelectorX4"))
      assign_bool(cfg.enableSelectorX4);
    else if (iequals(key, "EnableGameplayMenusX4"))
      assign_bool(cfg.enableGameplayMenusX4);
    else if (iequals(key, "EnableDeferredUiAtlases"))
      assign_bool(cfg.enableDeferredUiAtlases);
    else if (iequals(key, "EnableMenuX2Test"))
      assign_bool(cfg.enableMenuX2Test);
    return;
  }

  // [ShaderSuite]
  if (iequals(section, "shaderSuite")) {
    if (iequals(key, "Enabled")) assign_bool(cfg.shaderSuiteEnabled);
    return;
  }

  // [ShaderSuite.CreatureHD]
  if (iequals(section, "shaderSuite.CreatureHD")) {
    const auto result = shader_suite::apply_creature_hd_parameter(
        cfg.creatureHdShaderProfile, key, val);
    if (result == shader_suite::ApplyResult::Invalid && diagnostics) {
      ++diagnostics->invalidValues;
    }
    return;
  }

  // [ShaderSuite.fpSprite] / [ShaderSuite.fpSELECT]
  if (iequals(section, "shaderSuite.fpSprite") ||
      iequals(section, "shaderSuite.fpSELECT")) {
    auto& profile = iequals(section, "shaderSuite.fpSprite")
                        ? cfg.fpSpriteShaderProfile
                        : cfg.fpSelectShaderProfile;
    const auto result = shader_suite::apply_sprite_parameter(profile, key, val);
    if (result == shader_suite::ApplyResult::Invalid && diagnostics) {
      ++diagnostics->invalidValues;
    }
    return;
  }
}

static void write_section(std::ofstream& f, const char* name) { f << "\n[" << name << "]\n"; }

static void write_bool(std::ofstream& f, const char* key, bool v) {
  f << key << " = " << (v ? "true" : "false") << "\n";
}

static void write_sprite_profile(
    std::ofstream& f, const shader_suite::SpriteProfile& profile) {
  write_bool(f, "Enabled", profile.enabled);
  f << "Filter = " << shader_suite::filter_name(profile.filter) << "\n";
  f << "ColorSpace = " << shader_suite::color_space_name(profile.colorSpace) << "\n";
  f << "Sharpen = " << profile.sharpen << "\n";
  f << "Gamma = " << profile.gamma << "\n";
  f << "Contrast = " << profile.contrast << "\n";
  f << "Brightness = " << profile.brightness << "\n";
  f << "Saturation = " << profile.saturation << "\n";
  f << "HueDegrees = " << profile.hueDegrees << "\n";
  f << "OutlineMode = " << shader_suite::outline_mode_name(profile.outlineMode) << "\n";
  f << "OutlineSize = " << profile.outlineSize << "\n";
}

std::filesystem::path ConfigManager::config_path() {
#ifdef _WIN64
  wchar_t wpath[MAX_PATH]{};
  GetModuleFileNameW(GetModuleHandleW(nullptr), wpath, MAX_PATH);
  std::filesystem::path p(wpath);
  p = p.remove_filename() / "InfinityEngine-Enhancer.ini";
  return p;
#else
  return std::filesystem::current_path() / "InfinityEngine-Enhancer.ini";
#endif
}

bool ConfigManager::load(const std::filesystem::path& path, EngineConfig& out,
                         ConfigLoadDiagnostics* diagnostics) {
  std::ifstream in(path);
  if (!in) {
    return false;
  }

  EngineConfig cfg = out;
  ConfigParseState state{};
  std::string section;
  std::string line;

  while (std::getline(in, line)) {
    auto raw = trim(line);
    if (raw.empty() || raw[0] == ';' || raw[0] == '#') continue;

    if (raw.front() == '[' && raw.back() == ']') {
      section = trim(raw.substr(1, raw.size() - 2));
      continue;
    }

    auto eq = raw.find('=');
    if (eq == std::string::npos) {
      if (diagnostics) ++diagnostics->malformedLines;
      continue;
    }

    auto key = trim(raw.substr(0, eq));
    auto val = trim(raw.substr(eq + 1));
    apply_kv(cfg, state, section, key, val, diagnostics);
  }

  if (!state.creatureSpriteFilterPresent) {
    cfg.creatureSpriteFilter = cfg.enableCreatureSpriteLinearFiltering
                                   ? CreatureSpriteFilterMode::Linear
                                   : CreatureSpriteFilterMode::Nearest;
  }

  normalize(cfg);
  out = cfg;
  return true;
}

bool ConfigManager::save(const std::filesystem::path& path, const EngineConfig& cfg) {
  if (!ensure_parent_dir(path)) return false;

  std::ofstream f(path, std::ios::trunc);
  if (!f) return false;

  f << "; InfinityEngine-Enhancer configuration\n";
  f << "; Lines starting with ';' or '#' are comments.\n";
  f << "; Hook addresses are resolved from the validated build manifest.\n\n";

  write_section(f, "Core");
  write_bool(f, "VerboseLogs", cfg.enableVerboseLogging);
  write_bool(f, "PerformanceLogs", cfg.enablePerformanceLogging);

  write_section(f, "Rendering");
  write_bool(f, "EnableAnisotropicFiltering", cfg.enableAnisotropicFiltering);
  f << "MaxAnisotropy = " << cfg.maxAnisotropy << "\n";
  f << "LODBias = " << cfg.lodBias << "\n";
  write_bool(f, "EnableTileMipmaps", cfg.enableTileMipmaps);
  write_bool(f, "ForceTextureFilterEveryDraw", cfg.forceTextureFilterEveryDraw);
  write_bool(f, "EnableWTPOOLTileTrace", cfg.enableWtpoolTileTrace);
  write_bool(f, "BypassWTPOOLTileRenderHook", cfg.bypassWtpoolTileRenderHook);
  write_bool(f, "EnableTilePageDiagnostics", cfg.enableTilePageDiagnostics);
  write_bool(f, "EnableMapPvrPhaseDiagnostics", cfg.enableMapPvrPhaseDiagnostics);
  f << "MapAreaZoomMaxStepMs = " << cfg.mapAreaZoomMaxStepMs << "\n";
  write_bool(f, "EnableMapAreaZoomCatchUp", cfg.enableMapAreaZoomCatchUp);
  write_bool(f, "EnableMapPagePrewarm", cfg.enableMapPagePrewarm);
  write_bool(f, "EnableMapPageOffframeProbe", cfg.enableMapPageOffframeProbe);
  write_bool(f, "EnableMapPageOffframeConsume", cfg.enableMapPageOffframeConsume);
  write_bool(f, "EnableMapPagePrepare", cfg.enableMapPagePrepare);
  write_bool(f, "EnableMapPagePrepareFastInflate", cfg.enableMapPagePrepareFastInflate);
  f << "Ar1000MapPriorityHoldSeconds = " << cfg.ar1000MapPriorityHoldSeconds << "\n";
  write_bool(f, "EnableAr1000MapDeferredPriority", cfg.enableAr1000MapDeferredPriority);
  write_bool(f, "EnablePvrLibdeflate", cfg.enablePvrLibdeflate);
  f << "MapPagePrepareCache = " << cfg.mapPagePrepareCache.string() << "\n";
  write_bool(f, "EnableMapPagePreload", cfg.enableMapPagePreload);
  write_bool(f, "EnableAr1000MapPreload30Fps", cfg.enableAr1000MapPreload30Fps);
  f << "MapPagePreloadBindings = " << cfg.mapPagePreloadBindings.string() << "\n";
  f << "MapPagePrewarmPagesPerFrame = " << cfg.mapPagePrewarmPagesPerFrame << "\n";
  f << "MapPagePrewarmBudgetMs = " << cfg.mapPagePrewarmBudgetMs << "\n";
  f << "MapPagePrewarmMaxPages = " << cfg.mapPagePrewarmMaxPages << "\n";
  f << "MapPagePrewarmDelayFrames = " << cfg.mapPagePrewarmDelayFrames << "\n";
  write_bool(f, "EnableFullFrameFXAA", cfg.enableFullFrameFxaa);
  write_bool(f, "EnableFullFrameSSAA2x", cfg.enableFullFrameSsaa2x);

  write_section(f, "Shaders");
  write_bool(f, "DumpEngineShaders", cfg.dumpEngineShaders);
  write_bool(f, "EnableDebugHotkeys", cfg.enableDebugHotkeys);
  write_bool(f, "EnableWaterEffect", cfg.enableWaterEffect);
  write_bool(f, "EnableWaterOverlayRoute2", cfg.enableWaterOverlayRoute2);
  write_bool(f, "EnableParallelWaterValidation", cfg.enableParallelWaterValidation);
  write_bool(f, "EnableBatchedStartupHooks", cfg.enableBatchedStartupHooks);
  f << "WaterOverlayStrength = " << cfg.waterOverlayStrength << "\n";
  write_bool(f, "EnableBamUiTextureProbe", cfg.enableBamUiTextureProbe);
  write_bool(f, "EnableAM3000AFrameX4Test", cfg.enableAM3000AFrameX4Test);
  write_bool(f, "EnableAM0700AAnimationX4Test", cfg.enableAM0700AAnimationX4Test);
  write_bool(f, "EnableAM0205EAnimationX4Test", cfg.enableAM0205EAnimationX4Test);
  write_bool(f, "EnableItemIconX2", cfg.enableItemIconX2);
  write_bool(f, "EnableGroundItemIconX2", cfg.enableGroundItemIconX2);
  write_bool(f, "EnableItemDescriptionX4", cfg.enableItemDescriptionX4);
  write_bool(f, "EnableAreaAnimationX4", cfg.enableAreaAnimationX4);
  write_bool(f, "EnableProgressiveAreaAnimation", cfg.enableProgressiveAreaAnimation);
  write_bool(f, "EnableEffectAnimationX4", cfg.enableEffectAnimationX4);
  write_bool(f, "EnableEffectAnimationStreaming", cfg.enableEffectAnimationStreaming);
  write_bool(f, "EnableEffectTextureLinearFiltering", cfg.enableEffectTextureLinearFiltering);
  write_bool(f, "EnableEffectStreamingTrace", cfg.enableEffectStreamingTrace);
  write_bool(f, "EnableProjectilePositionTrace", cfg.enableProjectilePositionTrace);
  write_bool(f, "EnableProjectileMotionPrototype", cfg.enableProjectileMotionPrototype);
  f << "EffectCpuCacheMiB = " << cfg.effectCpuCacheMiB << "\n";
  f << "EffectInFlightMiB = " << cfg.effectInFlightMiB << "\n";
  f << "EffectHeadCacheMiB = " << cfg.effectHeadCacheMiB << "\n";
  f << "EffectGpuCacheMiB = " << cfg.effectGpuCacheMiB << "\n";
  f << "EffectMetadataMiB = " << cfg.effectMetadataMiB << "\n";
  f << "EffectPackGiB = " << cfg.effectPackGiB << "\n";
  f << "EffectMaxResources = " << cfg.effectMaxResources << "\n";
  f << "EffectPrefetchMs = " << cfg.effectPrefetchMs << "\n";
  write_bool(f, "EnableNativeOcclusionProbe", cfg.enableNativeOcclusionProbe);
  write_bool(f, "EnableNativeOcclusionBridge", cfg.enableNativeOcclusionBridge);
  write_bool(f, "EnableCreatureSpriteUpscaleTest", cfg.enableCreatureSpriteUpscaleTest);
  write_bool(f, "EnableCreatureSpriteX2Test", cfg.enableCreatureSpriteX2Test);
  write_bool(f, "EnableCreatureSpritePaletteTrace", cfg.enableCreatureSpritePaletteTrace);
  write_bool(f, "EnableCreatureCadenceTrace", cfg.enableCreatureCadenceTrace);
  write_bool(f, "EnableCreatureSpriteInterpolation", cfg.enableCreatureSpriteInterpolation);
  write_bool(f, "EnablePaperdollUIProbe", cfg.enablePaperdollUIProbe);
  write_bool(f, "EnablePaperdollQ3mTest", cfg.enablePaperdollQ3mTest);
  write_bool(f, "EnableCreatureSpriteP4Probe", cfg.enableCreatureSpriteP4Probe);
  write_bool(f, "EnableCreaturePosePerformance", cfg.enableCreaturePosePerformance);
  f << "CreaturePoseMetadataPlan = " << cfg.creaturePoseMetadataPlan.string() << "\n";
  f << "CreatureSpriteP4Output = " << cfg.creatureSpriteP4Output.string() << "\n";
  write_bool(f, "EnableCreatureSpriteLinearFiltering", cfg.enableCreatureSpriteLinearFiltering);
  f << "CreatureSpriteFilter = "
    << creature_sprite_filter_mode_name(cfg.creatureSpriteFilter) << "\n";
  f << "CreatureSpriteFilterAnimation = " << cfg.creatureSpriteFilterAnimation << "\n";
  write_bool(f, "CreatureSpriteFilterFollowGame", cfg.creatureSpriteFilterFollowGame);
  write_bool(f, "EnableBridgeTransitionPreview", cfg.enableBridgeTransitionPreview);
  for (const auto& area : cfg.disabledCustomAnimations)
    write_bool(f, (std::string(customAnimationPrefix) + area).c_str(), false);
  write_bool(f, "EnableBigLogoX4Test", cfg.enableBigLogoX4Test);
  write_bool(f, "EnableMainMenuX4Test", cfg.enableMainMenuX4Test);
  write_bool(f, "EnableSelectorX4", cfg.enableSelectorX4);
  write_bool(f, "EnableGameplayMenusX4", cfg.enableGameplayMenusX4);
  write_bool(f, "EnableDeferredUiAtlases", cfg.enableDeferredUiAtlases);
  write_bool(f, "EnableMenuX2Test", cfg.enableMenuX2Test);

  write_section(f, "ShaderSuite");
  write_bool(f, "Enabled", cfg.shaderSuiteEnabled);

  write_section(f, "ShaderSuite.CreatureHD");
  const auto& creatureHd = cfg.creatureHdShaderProfile;
  write_bool(f, "Enabled", creatureHd.enabled);
  f << "ColorSpace = " << shader_suite::color_space_name(creatureHd.colorSpace) << "\n";
  f << "Sharpen = " << creatureHd.sharpen << "\n";
  f << "Gamma = " << creatureHd.gamma << "\n";
  f << "Contrast = " << creatureHd.contrast << "\n";
  f << "Brightness = " << creatureHd.brightness << "\n";
  f << "Saturation = " << creatureHd.saturation << "\n";
  f << "HueDegrees = " << creatureHd.hueDegrees << "\n";
  f << "OutlineMode = " << shader_suite::outline_mode_name(creatureHd.outlineMode) << "\n";
  f << "OutlineSize = " << creatureHd.outlineSize << "\n";
  f << "SelectedOutlineSize = " << creatureHd.selectedOutlineSize << "\n";

  write_section(f, "ShaderSuite.fpSprite");
  write_sprite_profile(f, cfg.fpSpriteShaderProfile);

  write_section(f, "ShaderSuite.fpSELECT");
  write_sprite_profile(f, cfg.fpSelectShaderProfile);

  return true;
}

EngineConfig ConfigManager::load_or_default(ConfigLoadDiagnostics* diagnostics) {
  if (diagnostics) *diagnostics = {};
  EngineConfig cfg{};
  const auto path = config_path();
  std::error_code existsError;
  const bool exists = std::filesystem::exists(path, existsError);
  if (diagnostics) diagnostics->fileExisted = exists && !existsError;
  if (existsError || !exists) {
    const bool written = !existsError && save(path, cfg);
    if (diagnostics) diagnostics->defaultFileWritten = written;
    return cfg;
  }
  const bool loaded = load(path, cfg, diagnostics);
  if (diagnostics) diagnostics->loadSucceeded = loaded;
  return cfg;
}
}  // namespace iee::core
