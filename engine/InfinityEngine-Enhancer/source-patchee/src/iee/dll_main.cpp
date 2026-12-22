#include <windows.h>

#include <atomic>
#include <chrono>
#include <cstdint>
#include <exception>
#include <filesystem>
#include <future>
#include <memory>
#include <mutex>
#include <string>
#include <system_error>

#include "app_context.h"
#include "am0205e_animation_x4_test.h"
#include "am0700a_animation_x4_test.h"
#include "am3000a_frame_x4_test.h"
#include "area_animation_clock_diagnostics.h"
#include "area_animation_x4_registry.h"
#include "area_state.h"
#include "biglogo_ui_upscale.h"
#include "bridge_transition.h"
#include "creature_sprite_x2.h"
#include "effect_animation_x4_registry.h"
#include "frame_hook.h"
#include "hooks.h"
#include "item_icon_x2.h"
#include "ground_icon_x2.h"
#include "item_description_x4.h"
#include "paperdoll_q3m.h"
#include "iee/core/config.h"
#include "iee/core/hooking.h"
#include "iee/core/logger.h"
#include "iee/core/sprite_p4_probe.h"
#include "iee/core/startup_barrier.h"
#include "iee/core/pattern_scanner.h"
#include "iee/game/build_manifest.h"
#include "iee/game/game_addrs.h"
#include "iee/game/renderer.h"
#include "iee/shader_probe.h"
#include "iee/startup_shell.h"
#include "water_route2_registry.h"
#include "water_textures.h"

namespace iee {
static std::unique_ptr<AppContext> g_appContext;
enum class LifecycleState : std::uint8_t {
  NotStarted,
  Starting,
  Running,
  Failed,
  Stopping,
  Stopped
};
static std::atomic<LifecycleState> g_lifecycle{LifecycleState::NotStarted};
static std::atomic<HANDLE> g_initThread{nullptr};
static std::mutex g_initThreadMutex;
const std::string LOG_FILE = "InfinityEngine-Enhancer.log";
static void CleanupHooks() noexcept;

static std::filesystem::path ModuleDirectory(const std::filesystem::path& fallback) noexcept {
  try {
    HMODULE selfModule = nullptr;
    if (!GetModuleHandleExA(
            GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
            reinterpret_cast<LPCSTR>(&ModuleDirectory), &selfModule)) {
      return fallback;
    }
    wchar_t path[MAX_PATH]{};
    const auto length = GetModuleFileNameW(selfModule, path, MAX_PATH);
    if (length == 0 || length >= MAX_PATH) return fallback;
    return std::filesystem::path(path).parent_path();
  } catch (...) {
    return fallback;
  }
}

static DWORD WINAPI InitThread(LPVOID) {
  struct FinalizeState {
    bool success{};
    ~FinalizeState() {
      if (!success) CleanupHooks();
      g_lifecycle.store(success ? LifecycleState::Running : LifecycleState::Failed,
                        std::memory_order_release);
    }
  } finalize;

  try {
    if (g_lifecycle.load(std::memory_order_acquire) != LifecycleState::Starting) return 1;
    const auto cfgPath = core::ConfigManager::config_path();
    core::ConfigLoadDiagnostics configDiagnostics{};
    core::EngineConfig cfg = core::ConfigManager::load_or_default(&configDiagnostics);
    core::set_readability_stats_enabled(cfg.enablePerformanceLogging);

    auto logPath = cfgPath.parent_path() / LOG_FILE;
    core::init_logger(logPath.string(), cfg.enableVerboseLogging);

    LOG_INFO("Infinity Engine Enhancer initializing...");
    if (!startup_shell::claim_single_instance()) {
      // Same contract as the former Baldur.exe shim: one game per session.
      ExitProcess(0);
    }
    startup_shell::start();
    if (configDiagnostics.fileExisted && !configDiagnostics.loadSucceeded) {
      LOG_WARN("Could not read {}; built-in defaults are active", cfgPath.filename().string());
    } else if (!configDiagnostics.fileExisted && !configDiagnostics.defaultFileWritten) {
      LOG_WARN("Could not create {}; built-in defaults are active", cfgPath.filename().string());
    }
    if (configDiagnostics.invalidValues != 0 || configDiagnostics.malformedLines != 0) {
      LOG_WARN("Configuration retained defaults for {} invalid values and ignored {} malformed "
               "lines",
               configDiagnostics.invalidValues, configDiagnostics.malformedLines);
    }

    g_appContext = std::make_unique<AppContext>();
    auto& ctx = *g_appContext;
    ctx.cfg = cfg;
    game::ExecutableVersion detectedVersion{};
    std::string detectedProductName;
    ctx.manifest = game::detect_manifest(&detectedVersion, &detectedProductName);

    LOG_INFO("InfinityEngine-Enhancer loaded (config applied)");
    if (!ctx.manifest) {
      if (detectedVersion.major != 0) {
        LOG_ERROR(
            "Unsupported executable identity: product='{}', version={}.{}.{}.{}; no hooks were "
            "installed",
            detectedProductName.empty() ? "<unavailable>" : detectedProductName,
            detectedVersion.major, detectedVersion.minor, detectedVersion.patch,
            detectedVersion.revision);
      } else {
        LOG_ERROR("Could not read the executable version; no hooks were installed");
      }
      return 1;
    }
    LOG_INFO("Selected build manifest: {}", ctx.manifest->buildId);

    core::HookStartupProfile hookStartup(cfg.enablePerformanceLogging);
    // MinHook needs executable trampoline memory near the game image. Large
    // retained CPU packs can occupy that address range even with ample RAM.
    // Resolve and reserve the core hooks now; they stay disabled until all
    // assets are ready and install_all() completes the renderer setup.
    if (!game::resolve_addresses(ctx.addrs, ctx.cfg, *ctx.manifest)) {
      LOG_ERROR("Critical error: Failed to locate game functions");
      return 1;
    }
    if (!game::resolve_draw_api(ctx.draw, ctx.addrs.RenderTexture, *ctx.manifest)) {
      LOG_ERROR("Failed to resolve draw API functions");
      return 1;
    }
    if (!hooks::prepare_core_hooks(ctx)) return 1;

    if (cfg.enableWaterEffect || cfg.enableDebugHotkeys) {
      // Decode retained CPU assets before any render hook can run. GL object
      // creation remains lazy on the context-owning render thread.
      const auto moduleDir = ModuleDirectory(cfgPath.parent_path());
      (void)water::prepare_water_textures(moduleDir / "iee-textures");
    }
    const auto prepareWaterRegistry = [
        root = ModuleDirectory(cfgPath.parent_path()) / "override",
        mode = cfg.enableWaterOverlayRoute2 ? water_route2::RegistryMode::FullRoute2
                                            : water_route2::RegistryMode::Ar3000ArtOnly] {
      return water_route2::prepare(root, mode);
    };
    const auto reportWaterValidation = [enabled = cfg.enableWaterOverlayRoute2](bool validated) {
      if (enabled && !validated) {
        LOG_WARN("WATER_ROUTE2 registry has no validated entry; native q=0 fallback is active");
      }
    };
    // Keep the worker inside this scope so an early return joins it before
    // FinalizeState can release the registry and other runtime state.
    std::future<bool> waterValidation;
    if (cfg.enableWaterOverlayRoute2 && cfg.enableParallelWaterValidation) {
      try {
        waterValidation = std::async(std::launch::async, prepareWaterRegistry);
      } catch (const std::system_error& error) {
        LOG_WARN("WATER_ROUTE2 startup worker unavailable; validating on the startup thread ({})",
                 error.what());
      }
    }
    if (!waterValidation.valid()) reportWaterValidation(prepareWaterRegistry());

    if (cfg.enableMenuX2Test) {
      const auto moduleDir = ModuleDirectory(cfgPath.parent_path());
      (void)biglogo::prepare(moduleDir / "iee-assets", 2, true, true);
    } else if (cfg.enableBigLogoX4Test || cfg.enableMainMenuX4Test || cfg.enableSelectorX4 || cfg.enableGameplayMenusX4) {
      const auto moduleDir = ModuleDirectory(cfgPath.parent_path());
      (void)biglogo::prepare(moduleDir / "iee-assets", 4, cfg.enableBigLogoX4Test,
                             cfg.enableMainMenuX4Test, cfg.enableSelectorX4,
                             cfg.enableGameplayMenusX4, cfg.enableDeferredUiAtlases);
    }
    if (cfg.enableAM3000AFrameX4Test) {
      const auto moduleDir = ModuleDirectory(cfgPath.parent_path());
      (void)am3000a_x4::prepare(moduleDir / "iee-assets");
    }
    if (cfg.enableAM0700AAnimationX4Test) {
      const auto moduleDir = ModuleDirectory(cfgPath.parent_path());
      (void)am0700a_x4::prepare(moduleDir / "iee-assets");
    }
    if (cfg.enableAM0205EAnimationX4Test) {
      const auto moduleDir = ModuleDirectory(cfgPath.parent_path());
      (void)am0205e_x4::prepare(moduleDir / "iee-assets");
    }
    if (cfg.enableItemIconX2) {
      const auto moduleDir = ModuleDirectory(cfgPath.parent_path());
      (void)item_icon_x2::prepare(moduleDir / "iee-assets" / "icons");
    }
    if (cfg.enableItemDescriptionX4) {
      const auto moduleDir = ModuleDirectory(cfgPath.parent_path());
      if (!item_description_x4::prepare(moduleDir / "iee-assets" / "icons"))
        LOG_WARN("Item description x4 registry unavailable; native illustrations retained");
    }
    if (cfg.enableGroundItemIconX2) {
      const auto moduleDir = ModuleDirectory(cfgPath.parent_path());
      if (!ground_icon_x2::prepare(moduleDir / "iee-assets" / "icons"))
        LOG_WARN("Ground icon x2 registry unavailable; native ground items retained");
    }
    if (cfg.enablePaperdollQ3mTest) {
      const auto moduleDir = ModuleDirectory(cfgPath.parent_path());
      (void)paperdoll_q3m::prepare(moduleDir / "iee-assets" / "paperdolls");
    }
    if (cfg.enableAreaAnimationX4) {
      const auto moduleDir = ModuleDirectory(cfgPath.parent_path());
      const auto assets = moduleDir / "iee-assets";
      // With iee-assets/areas present, each area owns its pack and the first one is
      // loaded by the LoadArea hook. Without it, the historical single global pack in
      // iee-assets is loaded here exactly as before.
      if (!area_animation_x4::configure_area_packs(assets)) {
        (void)area_animation_x4::prepare(assets);
      }
    }
    if (cfg.enableEffectAnimationX4) {
      const auto moduleDir = ModuleDirectory(cfgPath.parent_path());
      effect_animation_x4::Options options;
      options.streaming = cfg.enableEffectAnimationStreaming;
      options.linearFiltering = cfg.enableEffectTextureLinearFiltering;
      options.cpu.bytes = static_cast<std::uint64_t>(cfg.effectCpuCacheMiB) << 20;
      options.cpu.inFlightBytes = static_cast<std::uint64_t>(cfg.effectInFlightMiB) << 20;
      options.cpu.headBytes = static_cast<std::uint64_t>(cfg.effectHeadCacheMiB) << 20;
      options.gpuBytes = static_cast<std::uint64_t>(cfg.effectGpuCacheMiB) << 20;
      options.metadataBytes = static_cast<std::uint64_t>(cfg.effectMetadataMiB) << 20;
      options.packBytes = static_cast<std::uint64_t>(cfg.effectPackGiB) << 30;
      options.maxResources = cfg.effectMaxResources;
      options.horizonMs = cfg.effectPrefetchMs;
      options.trace = cfg.enableEffectStreamingTrace;
      options.preloadImpactFrames = true;
      (void)effect_animation_x4::prepare(moduleDir / "iee-assets" / "effects", options);
    }
    creature_sprite_x2::configure_pose_performance(cfg.enableCreaturePosePerformance &&
                                                   cfg.creature_sprite_upscale_enabled());
    if (cfg.creature_sprite_upscale_enabled()) {
      const auto moduleDir = ModuleDirectory(cfgPath.parent_path());
      creature_sprite_x2::configure_filter_mode(cfg.creatureSpriteFilter,
                                                cfg.creatureSpriteFilterAnimation);
      (void)creature_sprite_x2::prepare(moduleDir / "iee-assets" / "creature-sprites");
      creature_sprite_x2::configure_pose_metadata_plan(cfg.creaturePoseMetadataPlan);
    }
    (void)core::sprite_p4::configure(cfg.enableCreatureSpriteP4Probe &&
                                      cfg.creature_sprite_upscale_enabled(),
                                  cfg.creatureSpriteP4Output);
    if (cfg.enableBridgeTransitionPreview) {
      const auto moduleDir = ModuleDirectory(cfgPath.parent_path());
      (void)bridge::prepare(moduleDir / "iee-assets" / "bridge-transition", cfg.disabledCustomAnimations);
    }

    if (cfg.enableVerboseLogging) {
      const auto& creatureHd = ctx.cfg.creatureHdShaderProfile;
      const auto logSpriteProfile = [](const char* name,
                                       const core::shader_suite::SpriteProfile& profile) {
        LOG_DEBUG(
            "Shader-suite {}: enabled={}, filter={}, colorSpace={}, sharpen={}, "
            "gamma={}, contrast={}, brightness={}, saturation={}, hueDegrees={}, "
            "outlineMode={}, outlineSize={}",
            name, profile.enabled, core::shader_suite::filter_name(profile.filter),
            core::shader_suite::color_space_name(profile.colorSpace), profile.sharpen,
            profile.gamma, profile.contrast, profile.brightness, profile.saturation,
            profile.hueDegrees,
            core::shader_suite::outline_mode_name(profile.outlineMode),
            profile.outlineSize);
      };
      LOG_DEBUG(
          "Rendering config: linear=true, anisotropic={}, maxAnisotropy={:.1f}, "
          "LOD bias={:.2f}, tileMipmaps={}, forceTextureFilterEveryDraw={}, fullFrameFxaa={}, "
          "fullFrameSsaa2x={}, bamUiTextureProbe={}, am3000aFrameX4Test={}, "
          "am0700aAnimationX4Test={}, am0205eAnimationX4Test={}, itemIconX2={}, areaAnimationX4={}, "
          "effectAnimationX4={}, "
          "creatureSpriteUpscaleTest={}, creatureSpriteFilter={}, "
          "bridgeTransitionPreview={}, "
          "bigLogoX4Test={}, "
          "mainMenuX4Test={}, menuX2Test={}, performanceLogs={}",
          ctx.cfg.enableAnisotropicFiltering, ctx.cfg.maxAnisotropy, ctx.cfg.lodBias,
          ctx.cfg.enableTileMipmaps, ctx.cfg.forceTextureFilterEveryDraw,
          ctx.cfg.enableFullFrameFxaa,
          ctx.cfg.enableFullFrameSsaa2x,
          ctx.cfg.enableBamUiTextureProbe,
          ctx.cfg.enableAM3000AFrameX4Test,
          ctx.cfg.enableAM0700AAnimationX4Test,
          ctx.cfg.enableAM0205EAnimationX4Test,
          ctx.cfg.enableItemIconX2,
          ctx.cfg.enableAreaAnimationX4, ctx.cfg.enableEffectAnimationX4,
          ctx.cfg.creature_sprite_upscale_enabled(),
          core::creature_sprite_filter_mode_name(ctx.cfg.creatureSpriteFilter),
          ctx.cfg.enableBridgeTransitionPreview,
          ctx.cfg.enableBigLogoX4Test, ctx.cfg.enableMainMenuX4Test, ctx.cfg.enableMenuX2Test,
          ctx.cfg.enablePerformanceLogging);
      LOG_DEBUG(
          "Shader-suite CreatureHD: master={}, enabled={}, colorSpace={}, sharpen={}, "
          "gamma={}, contrast={}, brightness={}, saturation={}, hueDegrees={}, "
          "outlineMode={}, outlineSize={}, selectedOutlineSize={}",
          ctx.cfg.shaderSuiteEnabled, creatureHd.enabled,
          core::shader_suite::color_space_name(creatureHd.colorSpace),
          creatureHd.sharpen, creatureHd.gamma, creatureHd.contrast,
          creatureHd.brightness, creatureHd.saturation, creatureHd.hueDegrees,
          core::shader_suite::outline_mode_name(creatureHd.outlineMode),
          creatureHd.outlineSize, creatureHd.selectedOutlineSize);
      logSpriteProfile("fpSprite", ctx.cfg.fpSpriteShaderProfile);
      logSpriteProfile("fpSELECT", ctx.cfg.fpSelectShaderProfile);
    }

    if (auto moduleInfo = core::get_module_span(nullptr)) {
      LOG_DEBUG("Base=0x{:X}  LoadArea=0x{:X}  RenderTexture=0x{:X}",
                reinterpret_cast<std::uintptr_t>(moduleInfo->base), ctx.addrs.LoadArea,
                ctx.addrs.RenderTexture);
    }

    if (g_lifecycle.load(std::memory_order_acquire) != LifecycleState::Starting) return 1;

    if (!hooks::install_all(ctx)) {
      LOG_ERROR("Failed to install hooks");
      return 1;
    }

    // Frame boundary: SDL2 export, available without a GL context.
    // Failure is non-fatal (time-driven shader effects stay at t=0).
    (void)frame::install(ctx.cfg.enablePerformanceLogging, ctx.cfg.enableFullFrameFxaa,
                         ctx.cfg.enableFullFrameSsaa2x, ctx.manifest);
    area_animation_clock::configure(ctx.cfg.enablePerformanceLogging);

    if (cfg.enablePerformanceLogging) {
      LOG_INFO("Startup MinHook: create={} createMs={:.3f}, enable={} enableMs={:.3f}, batch={} batchMs={:.3f}",
               hookStartup.create.count, hookStartup.create.milliseconds(),
               hookStartup.enable.count, hookStartup.enable.milliseconds(),
               hookStartup.applyQueued.count, hookStartup.applyQueued.milliseconds());
    }

    // Draw and area hooks only consume this registry after EEex resumes.
    if (waterValidation.valid()) {
      const auto started = std::chrono::steady_clock::now();
      reportWaterValidation(waterValidation.get());
      const std::chrono::duration<double, std::milli> waited =
          std::chrono::steady_clock::now() - started;
      LOG_INFO("WATER_ROUTE2 parallel startup validation joined: waitMs={:.3f}", waited.count());
    }

    LOG_DEBUG("Installation complete");

    finalize.success = true;
    return 0;
  } catch (const std::exception& e) {
    try {
      LOG_ERROR("Exception during initialization: {}", e.what());
    } catch (...) {
      OutputDebugStringA("InfinityEngine-Enhancer: exception during initialization");
    }
    return 1;
  } catch (...) {
    try {
      LOG_ERROR("Unknown exception during initialization");
    } catch (...) {
      OutputDebugStringA("InfinityEngine-Enhancer: unknown exception during initialization");
    }
    return 1;
  }
}

static void CleanupHooks() noexcept {
  if (g_appContext) {
    // Stop engine callbacks before releasing any state they can reach. EEex
    // invokes ShutdownBindings before FreeLibrary; this ordering also keeps
    // explicit shutdown safe if rendering has only just quiesced.
    hooks::prepare_for_shutdown();
    bridge::shutdown();
    area_animation_clock::shutdown();
    frame::uninstall();
    probe::uninstall_shader_probes();
    hooks::uninstall_all();
    core::sprite_p4::shutdown();
    area::release_gpu_area_resources();
    water_route2::release();
    water::release_water_textures();
    biglogo::release();
    area_animation_x4::release();
    effect_animation_x4::release();
    creature_sprite_x2::release();
    item_icon_x2::release();
    paperdoll_q3m::release();
    am0205e_x4::release();
    am0700a_x4::release();
    am3000a_x4::release();
    g_appContext->reset_all_state();
    g_appContext.reset();
  }
}
}  // namespace iee

// EEex integration
extern "C" __declspec(dllexport) void __stdcall InitBindings(void* argSharedState) {
  (void)argSharedState;
  auto expected = iee::LifecycleState::NotStarted;
  if (!iee::g_lifecycle.compare_exchange_strong(expected, iee::LifecycleState::Starting,
                                                std::memory_order_acq_rel)) {
    return;
  }

  iee::core::StartupWaitHandle startup;
  bool completed = false;
  {
    // Publish the worker handle while shutdown is excluded. Without this
    // handshake, ShutdownBindings can observe Starting plus a null handle and
    // unload state while an untracked worker continues initialization.
    std::lock_guard lock(iee::g_initThreadMutex);
    if (iee::g_lifecycle.load(std::memory_order_acquire) != iee::LifecycleState::Starting) return;
    if (HANDLE thread = CreateThread(nullptr, 0, iee::InitThread, nullptr, 0, nullptr)) {
      iee::g_initThread.store(thread, std::memory_order_release);
      if (!startup.capture(thread)) {
        // Rare duplicate-handle failure: the owner handle remains valid while
        // publication is locked. InitThread never takes this mutex.
        completed = WaitForSingleObject(thread, INFINITE) == WAIT_OBJECT_0;
      }
    } else {
      iee::g_lifecycle.store(iee::LifecycleState::Failed, std::memory_order_release);
      OutputDebugStringA("InfinityEngine-Enhancer: Failed to create initialization thread");
    }
  }
  // EEex calls InitBindings outside DllMain. Do not resume the host's Lua/game
  // startup while HD atlas textures would still use the vanilla tile path.
  // The worker still owns all setup and teardown; wait without its ownership
  // mutex so an explicit concurrent shutdown can safely join it as before.
  if (startup.captured()) completed = startup.wait();
  try {
    if (completed && iee::g_lifecycle.load(std::memory_order_acquire) == iee::LifecycleState::Running) {
      LOG_INFO("Renderer startup barrier released: hooks and CPU assets ready before host resumes");
    } else {
      LOG_ERROR("Renderer startup barrier completed without an active renderer");
    }
  } catch (...) {
    OutputDebugStringA("InfinityEngine-Enhancer: startup barrier finished");
  }
}

// EEex or another loader must call this before FreeLibrary. It deliberately
// does not run from DllMain, where MinHook, mutexes, logging, and GL calls are
// unsafe under the Windows loader lock.
extern "C" __declspec(dllexport) void __stdcall ShutdownBindings() {
  const auto previous =
      iee::g_lifecycle.exchange(iee::LifecycleState::Stopping, std::memory_order_acq_rel);
  if (previous == iee::LifecycleState::Stopping) {
    return;
  }
  if (previous == iee::LifecycleState::NotStarted || previous == iee::LifecycleState::Stopped) {
    iee::g_lifecycle.store(iee::LifecycleState::Stopped, std::memory_order_release);
    return;
  }

  HANDLE thread = nullptr;
  {
    std::lock_guard lock(iee::g_initThreadMutex);
    thread = iee::g_initThread.exchange(nullptr, std::memory_order_acq_rel);
  }
  if (thread) {
    if (GetThreadId(thread) != GetCurrentThreadId()) {
      WaitForSingleObject(thread, INFINITE);
    }
    CloseHandle(thread);
  }
  iee::CleanupHooks();
  iee::g_lifecycle.store(iee::LifecycleState::Stopped, std::memory_order_release);
}

BOOL APIENTRY DllMain(HMODULE h, DWORD r, LPVOID reserved) {
  switch (r) {
    case DLL_PROCESS_ATTACH:
      DisableThreadLibraryCalls(h);
      break;

    case DLL_PROCESS_DETACH:
      // Never join workers, take locks, call Media Foundation, or uninstall
      // hooks under the loader lock. The bridge worker uses a trivially
      // destructible Win32 handle and retains this module while it can execute;
      // normal ShutdownBindings performs the blocking cleanup beforehand.
      if (reserved == nullptr &&
          iee::g_lifecycle.load(std::memory_order_acquire) != iee::LifecycleState::Stopped) {
        OutputDebugStringA(
            "InfinityEngine-Enhancer: FreeLibrary called without ShutdownBindings; skipping unsafe "
            "loader-lock cleanup");
      }
      break;
    default:
      break;
  }
  return TRUE;
}
