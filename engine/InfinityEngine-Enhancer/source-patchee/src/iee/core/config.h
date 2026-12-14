#pragma once
#include <cstddef>
#include <cstdint>
#include <filesystem>
#include <set>
#include <string>

#include "iee/core/shader_suite_config.h"

namespace iee::core {

enum class CreatureSpriteFilterMode : std::uint8_t {
  Nearest = 0,
  Linear = 1,
  CatmullRom = 2,
  Box = 3,
  Mipmaps = 4,
};

[[nodiscard]] const char* creature_sprite_filter_mode_name(
    CreatureSpriteFilterMode mode) noexcept;

struct EngineConfig {
  bool enableAnisotropicFiltering = false;
  float maxAnisotropy = 8.0f;
  float lodBias = -0.25f;
  // Generate a mip chain for upscaled PVRZ tile pages.  They are rendered
  // into the original 64px world quad and therefore normally minified.
  bool enableTileMipmaps = false;
  // Diagnostic switch: reapply tile filtering for every draw instead of
  // trusting the renderer's texture-state cache.
  bool forceTextureFilterEveryDraw = false;
  // Temporary WTPOOL-only diagnostic. It records the tile index seen by one
  // overlay draw instance; it never changes frame selection.
  bool enableWtpoolTileTrace = false;
  // Temporary A/B switch: delegate the x2 WPOOL00 page to the native
  // RenderTexture implementation instead of the custom tile renderer.
  bool bypassWtpoolTileRenderHook = false;
  // First-draw PVRZ-page diagnostics perform guarded engine-memory reads and
  // emit an INFO record for every observed page. Keep them opt-in so normal
  // rendering and performance telemetry do not pay that cost.
  bool enableTilePageDiagnostics = false;
  bool enableMapPvrPhaseDiagnostics = false;
  std::uint32_t mapAreaZoomMaxStepMs{};
  bool enableMapAreaZoomCatchUp{};
  // Experimental map-only PVRZ prewarm. The engine's normal synchronous
  // Demand path remains authoritative for pages that are not ready yet.
  bool enableMapPagePrewarm = false;
  // Phase 3e-A read/decode-only probe. It never publishes bytes to the engine
  // or calls OpenGL; native Demand remains authoritative.
  bool enableMapPageOffframeProbe = false;
  // Phase 3e-B2 bounded diagnostics. The render thread may copy a fixed small
  // number of strictly matched prepared PVRs into destinations allocated by
  // native Demand per area generation; later pages use the native path.
  bool enableMapPageOffframeConsume = false;
  // B1 private-copy CPU preparation; independent from performance diagnostics.
  bool enableMapPagePrepare = false;
  bool enableMapPagePrepareFastInflate = false;
  std::uint32_t ar1000MapPriorityHoldSeconds{};
  bool enableAr1000MapDeferredPriority{};
  bool enablePvrLibdeflate = false;
  std::filesystem::path mapPagePrepareCache{};
  // B1.3 opt-in native materialization of ready B1 pages after presentation.
  bool enableMapPagePreload = false;
  bool enableAr1000MapPreload30Fps = false;
  std::filesystem::path mapPagePreloadBindings{};
  std::uint32_t mapPagePrewarmPagesPerFrame = 1;
  float mapPagePrewarmBudgetMs = 8.0f;
  // Leave 32 of the engine's evidenced 128 PVR slots outside the plan. This
  // is an engine-cache safety reserve, not a GPU-specific tuning value.
  std::uint32_t mapPagePrewarmMaxPages = 96;
  std::uint32_t mapPagePrewarmDelayFrames = 30;

  [[nodiscard]] constexpr bool wtpool_page_check_enabled() const noexcept {
    return enableWtpoolTileTrace || bypassWtpoolTileRenderHook;
  }
  // Diagnostic full-frame FXAA at the swap boundary. Until a world/UI render
  // bracket exists, this affects both the assembled world and the interface.
  bool enableFullFrameFxaa = false;
  // Diagnostic true supersampling: render both axes at 2x into an offscreen
  // target, then reduce the complete frame at presentation.
  bool enableFullFrameSsaa2x = false;

  bool dumpEngineShaders = false;
  bool enableDebugHotkeys = false;
  bool enableWaterEffect = true;
  // Experimental overlay-only composition. Non-target draws remain native.
  bool enableWaterOverlayRoute2 = false;
  bool enableParallelWaterValidation = false;
  bool enableBatchedStartupHooks = false;
  float waterOverlayStrength = 0.0f;
  // Master gate for the Dshaders-compatible suite. D6 adds an independently
  // gated CreatureHD profile; disabled profiles preserve the D5 path.
  bool shaderSuiteEnabled = false;
  // D6 virtual profile. Catalog-owned x2/x4 textures keep this profile's
  // priority over the D7 per-shader profiles.
  shader_suite::CreatureHdProfile creatureHdShaderProfile{};
  // D7 shader scopes. These profiles target non-HD x1/equipment/ground
  // sprite draws and may style HD draws only when CreatureHD is disabled;
  // their Filter never overrides CreatureSpriteFilter on catalog textures.
  shader_suite::SpriteProfile fpSpriteShaderProfile{};
  shader_suite::SpriteProfile fpSelectShaderProfile{};
  [[nodiscard]] constexpr bool sprite_shader_scope_enabled() const noexcept {
    return shaderSuiteEnabled &&
           (fpSpriteShaderProfile.enabled || fpSelectShaderProfile.enabled);
  }
  // One-shot diagnostic for BAM/UI research. It logs texture uploads and
  // their call sites only; it never substitutes an asset or changes GL state.
  bool enableBamUiTextureProbe = false;
  // Reversible prototype: replace AM3000A's 248x221 uncompressed frame upload
  // with a 4x frame 000 texture while keeping the engine's draw geometry x1.
  bool enableAM3000AFrameX4Test = false;
  // Reversible prototype: replaces the seven fingerprinted AM0700A fountain
  // uploads at x4 while retaining the original x1 draw geometry and cadence.
  bool enableAM0700AAnimationX4Test = false;
  // Reversible prototype: replaces the nine fingerprinted AM0205E ground
  // animation uploads at x4 while retaining its original x1 draw geometry.
  bool enableAM0205EAnimationX4Test = false;
  // Complete item-inventory icon pack. Exact stock x1 frame uploads are
  // replaced by x2 RGBA storage while BAM/UI geometry remains native.
  bool enableItemIconX2 = false;
  bool enableItemDescriptionX4 = false;
  bool enableGroundItemIconX2 = false;
  // External multi-resource area-animation pack. Resrefs, BAM cycles and
  // native per-frame dimensions come from AreaAnimations-X4.registry.
  bool enableAreaAnimationX4 = false;
  bool enableProgressiveAreaAnimation = false;  // AR0700 benchmark opt-in.
  // External spell/projectile pack. Each candidate is scoped by
  // CProjectileBAM and falls back to the native BAM on any mismatch.
  bool enableEffectAnimationX4 = false;
  // Start-only backend selection. Packs and accepted pixel contracts are shared.
  bool enableEffectAnimationStreaming = true;
  // Test: LINEAR instead of NEAREST sampling for effect textures. Default false.
  bool enableEffectTextureLinearFiltering = false;
  std::uint32_t effectCpuCacheMiB = 768;
  std::uint32_t effectInFlightMiB = 32;
  std::uint32_t effectHeadCacheMiB = 256;
  std::uint32_t effectGpuCacheMiB = 288;
  std::uint32_t effectMetadataMiB = 16;
  std::uint32_t effectPackGiB = 512;
  std::uint32_t effectMaxResources = 8192;
  std::uint32_t effectPrefetchMs = 500;
  bool enableEffectStreamingTrace = false;
  bool enableProjectilePositionTrace = false;
  bool enableProjectileMotionPrototype = false;
  // Read-only phase-0 diagnostic. Correlates the native WED clipping pass with
  // registry-backed xN draws; it never changes pixels or render state.
  bool enableNativeOcclusionProbe = false;
  // Experimental phase-1 A/B bridge. Captures the object-local visibility
  // transfer produced by the native WED clipping kernels and applies it to the
  // external xN backing. Disabled until the phase-0 in-game gates pass.
  bool enableNativeOcclusionBridge = false;
  // Reversible creature-sprite xN prototype. The native geometry remains x1;
  // the external registry supplies an x2 or x4 pixel backing.
  bool enableCreatureSpriteUpscaleTest = false;
  // Legacy activation key kept as an alias and regression surface for existing
  // x2 installations. New installers write EnableCreatureSpriteUpscaleTest.
  bool enableCreatureSpriteX2Test = false;
  // P3-only bounded capture of realized Character palettes and decoded CRCs.
  // Disable during performance measurements; never changes native draw state.
  bool enableCreatureSpritePaletteTrace = false;
  // Read-only cadence probe for 30 fps creature interpolation: logs native
  // CVidCell slot changes and actor positions with QPC time. Never draws.
  bool enableCreatureCadenceTrace = false;
  // 30 fps creature prototype: on the second presentation of a native slot, show
  // the leaf's intermediate frame (V7 annex table) shifted by half the last step.
  bool enableCreatureSpriteInterpolation = false;
  // P7 read-only CHFF1INV palette/geometry trace; native inventory pixels kept.
  // Requires validated creature-palette and CVidCell owner/common scopes.
  bool enablePaperdollUIProbe = false;
  bool enablePaperdollQ3mTest = false;
  // P4 read-only telemetry: CSV per session; no hotkeys or draw-state changes.
  bool enableCreatureSpriteP4Probe = false;
  bool enableCreaturePosePerformance = false;
  std::filesystem::path creaturePoseMetadataPlan{};
  std::filesystem::path creatureSpriteP4Output{};
  // Explicit A/B diagnostic for creature-sprite xN backing textures. The
  // new enum takes precedence when CreatureSpriteFilter is present. This bool
  // remains a parsed and serialized compatibility surface for older INIs.
  bool enableCreatureSpriteLinearFiltering = false;
  // Project display default: NearestRGB-SilhouetteAlphaAA; see sprite/display-default.json.
  // Nearest + active ShaderSuite/CreatureHD = nearest interior, silhouette-only alpha AA.
  // CatmullRom uses a NEAREST sampler plus the targeted shader path.
  CreatureSpriteFilterMode creatureSpriteFilter = CreatureSpriteFilterMode::Nearest;
  // 0 retains the global filter policy. A scoped test leaves other animations
  // at Nearest; P4 uses 0x6110. Box/Mipmaps are supported on x4 only.
  std::uint16_t creatureSpriteFilterAnimation = 0;
  bool creatureSpriteFilterFollowGame = false;

  [[nodiscard]] constexpr bool creature_sprite_upscale_enabled() const noexcept {
    return enableCreatureSpriteUpscaleTest || enableCreatureSpriteX2Test;
  }
  // AR1300 BRIDGE01 transition: the final primary/secondary WED tile selection
  // drives bidirectional playback; F9 remains an opening-only diagnostic.
  bool enableBridgeTransitionPreview = false;
  std::set<std::string> disabledCustomAnimations;
  // Reversible visual test: replace BIGLOGO's shared PVRZ page with a 4x
  // DXT5 atlas while leaving its BAM geometry untouched.
  bool enableBigLogoX4Test = false;
  // Reversible visual test: replace the static main-menu PVRZ pages (background,
  // title and button chrome) with 4x DXT5 atlases.  UI coordinates remain native.
  bool enableMainMenuX4Test = false;
  // Only the seven START3EE selector pages; leaves the other menus/HUD disabled.
  bool enableSelectorX4 = false;
  bool enableGameplayMenusX4 = false;
  bool enableDeferredUiAtlases = false;
  // Reversible comparison mode: replace the complete menu with x2 atlases.
  // This includes BIGLOGO and takes precedence over the x4 switches.
  bool enableMenuX2Test = false;

  bool enableVerboseLogging = false;
  bool enablePerformanceLogging = false;
};

struct ConfigLoadDiagnostics {
  bool fileExisted{};
  bool loadSucceeded{};
  bool defaultFileWritten{};
  std::size_t malformedLines{};
  std::size_t invalidValues{};
};

class ConfigManager {
 public:
  static std::filesystem::path config_path();

  static bool load(const std::filesystem::path& path, EngineConfig& out,
                   ConfigLoadDiagnostics* diagnostics = nullptr);

  static bool save(const std::filesystem::path& path, const EngineConfig& cfg);

  static EngineConfig load_or_default(ConfigLoadDiagnostics* diagnostics = nullptr);
};
}  // namespace iee::core
