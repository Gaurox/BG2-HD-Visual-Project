#include "frame_hook.h"

#include <windows.h>

#include <atomic>
#include <exception>

#include "iee/beta_overlay.h"
#include "iee/core/hooking.h"
#include "iee/core/logger.h"
#include "iee/core/pattern_scanner.h"
#include "iee/core/performance_samples.h"
#include "iee/core/sprite_p4_probe.h"
#include "iee/game/build_manifest.h"
#include "iee/hooks.h"
#include "iee/post_process.h"
#include "iee/shader_probe.h"
#include "iee/supersample.h"

namespace iee::frame {
namespace {
using Fn_SdlSwapWindow = void (*)(void*);
using Fn_SwapBuffers = BOOL(WINAPI*)(HDC);

core::Hook<Fn_SdlSwapWindow> g_sdlSwapHook;
core::Hook<Fn_SwapBuffers> g_gdiSwapHook;
std::atomic<unsigned long long> g_frames{0};
std::atomic<bool> g_boundaryAvailable{false};
LARGE_INTEGER g_freq{};
LARGE_INTEGER g_start{};
bool g_performanceLogging{};
LARGE_INTEGER g_lastFrameTick{};
LARGE_INTEGER g_performanceWindowStart{};
core::PerformanceSamples<2048> g_frameIntervalsMs;
using Fn_Delay = void (*)(std::uint32_t);
const game::BuildManifest::EeexFramePacingRuntime* g_pendingPacing{};
HMODULE g_pacingModule{};
void* volatile* g_delaySlot{};
Fn_Delay g_nativeDelay{};
HANDLE g_frameTimer{};
core::PerformanceSamples<4096> g_timerOvershootMs;
std::uint64_t g_timerRequestedMs{};
std::size_t g_timerFallbacks{};

bool matches_signature(const core::ModuleSpan& module, std::uintptr_t rva,
                       std::string_view signature) {
  std::vector<std::byte> bytes;
  std::vector<bool> mask;
  if (!core::parse_ida_pattern(signature, bytes, mask) || bytes.empty() ||
      rva > module.size || bytes.size() > module.size - rva ||
      !core::is_readable(module.base + rva, bytes.size())) return false;
  return core::find_pattern({module.base + rva, bytes.size()}, bytes, mask) == module.base + rva;
}

// Returns the SDL_Delay slot called by one EEex wait, or nullptr if that wait
// is absent or ambiguous in the loaded EEex build.
std::byte* find_delay_slot(HMODULE eeex, const game::BuildManifest::EeexFramePacingRuntime::Wait& wait) {
  const auto* site = static_cast<const std::byte*>(core::find_unique_in_module(eeex, wait.signature));
  return site ? static_cast<std::byte*>(core::indirect_call_slot(site + wait.callOffset)) : nullptr;
}

// EEex still computes both deadlines and spins during the final millisecond.
// Replace only its two coarse waits. SDL_Delay(0) retains its native yield.
void precise_eeex_delay(std::uint32_t milliseconds) noexcept {
  if (milliseconds == 0 || milliseconds > 100 || !g_frameTimer) {
    g_nativeDelay(milliseconds);
    return;
  }
  const auto start = g_performanceLogging ? clock_ticks() : 0;
  LARGE_INTEGER due{};
  due.QuadPart = -static_cast<LONGLONG>(milliseconds) * 10000;
  if (!SetWaitableTimer(g_frameTimer, &due, 0, nullptr, nullptr, FALSE) ||
      WaitForSingleObject(g_frameTimer, INFINITE) != WAIT_OBJECT_0) {
    if (g_performanceLogging) ++g_timerFallbacks;
    g_nativeDelay(milliseconds);
    return;
  }
  if (start > 0 && g_freq.QuadPart > 0) {
    const auto elapsed = static_cast<double>(clock_ticks() - start) * 1000.0 /
                         static_cast<double>(g_freq.QuadPart);
    g_timerOvershootMs.add(elapsed - milliseconds);
    g_timerRequestedMs += milliseconds;
  }
}

void install_precise_eeex_wait() {
  if (!g_pendingPacing) return;
  const auto& runtime = *g_pendingPacing;
  g_pendingPacing = nullptr;
  const auto eeex = GetModuleHandleW(L"EEex.dll");
  const auto eeexImage = eeex ? core::get_module_span(eeex) : std::nullopt;
  const auto gameImage = core::get_module_span(nullptr);
  std::byte* slotAddress{};
  if (eeexImage && gameImage &&
      matches_signature(*gameImage, runtime.delayThunk, runtime.delayThunkSignature)) {
    slotAddress = find_delay_slot(eeex, runtime.waits[0]);
    if (slotAddress != find_delay_slot(eeex, runtime.waits[1])) slotAddress = nullptr;
  }
  if (!slotAddress || slotAddress < eeexImage->base ||
      !core::is_read_write_non_executable_section(
          *eeexImage, static_cast<std::uintptr_t>(slotAddress - eeexImage->base), sizeof(void*))) {
    LOG_INFO("EEex precise frame wait unavailable: scheduler signature mismatch");
    return;
  }
  auto* slot = reinterpret_cast<void* volatile*>(slotAddress);
  auto* expected = gameImage->base + runtime.delayThunk;
  if (!core::is_writable_non_executable_memory(slotAddress, sizeof(void*)) ||
      *slot != expected) {
    LOG_INFO("EEex precise frame wait unavailable: native SDL_Delay slot mismatch");
    return;
  }
  // CREATE_WAITABLE_TIMER_HIGH_RESOLUTION (Windows 10 1803+). Older systems
  // leave the original scheduler intact. No global timer-period change.
  constexpr DWORD highResolution = 0x00000002;
  HANDLE timer = CreateWaitableTimerExW(nullptr, nullptr, highResolution,
                                      TIMER_MODIFY_STATE | SYNCHRONIZE);
  if (!timer) {
    LOG_INFO("EEex precise frame wait unavailable: high-resolution timer error={}", GetLastError());
    return;
  }
  g_nativeDelay = reinterpret_cast<Fn_Delay>(expected);
  g_frameTimer = timer;
  const auto replacement = reinterpret_cast<void*>(&precise_eeex_delay);
  if (InterlockedCompareExchangePointer(slot, replacement, expected) != expected) {
    CloseHandle(timer);
    g_frameTimer = nullptr;
    g_nativeDelay = nullptr;
    LOG_INFO("EEex precise frame wait unavailable: SDL_Delay slot changed");
    return;
  }
  g_delaySlot = slot;
  g_pacingModule = eeex;
  LOG_INFO("EEex precise frame wait installed: high-resolution timer, native deadlines and busy-wait retained");
}

void uninstall_precise_eeex_wait() noexcept {
  g_pendingPacing = nullptr;
  if (g_delaySlot && GetModuleHandleW(L"EEex.dll") == g_pacingModule) {
    (void)InterlockedCompareExchangePointer(g_delaySlot, reinterpret_cast<void*>(g_nativeDelay),
                                           reinterpret_cast<void*>(&precise_eeex_delay));
  }
  g_delaySlot = nullptr;
  g_pacingModule = nullptr;
  if (g_frameTimer) CloseHandle(g_frameTimer);
  g_frameTimer = nullptr;
  g_nativeDelay = nullptr;
}

void log_precise_wait_samples() {
  if (!g_frameTimer) return;
  const auto summary = g_timerOvershootMs.summarize();
  LOG_INFO("EEex precise wait perf: waits={}, dropped={}, nativeFallbacks={}, requestedTotal={}ms, "
           "overshoot avg={:.3f}ms p95={:.3f}ms max={:.3f}ms over 5s",
           summary.count, summary.dropped, g_timerFallbacks, g_timerRequestedMs, summary.average,
           summary.percentile95, summary.maximum);
  g_timerOvershootMs.reset();
  g_timerRequestedMs = 0;
  g_timerFallbacks = 0;
}

double record_frame_interval() noexcept {
  try {
    if (g_freq.QuadPart <= 0) return -1.0;

    LARGE_INTEGER now{};
    if (!QueryPerformanceCounter(&now)) return -1.0;
    if (g_performanceWindowStart.QuadPart == 0) g_performanceWindowStart = now;
    double latestIntervalMilliseconds = -1.0;
    if (g_lastFrameTick.QuadPart != 0 && now.QuadPart >= g_lastFrameTick.QuadPart) {
      latestIntervalMilliseconds =
          static_cast<double>(now.QuadPart - g_lastFrameTick.QuadPart) * 1000.0 /
          static_cast<double>(g_freq.QuadPart);
      if (g_performanceLogging) g_frameIntervalsMs.add(latestIntervalMilliseconds);
    }
    g_lastFrameTick = now;
    if (!g_performanceLogging) return latestIntervalMilliseconds;

    if (now.QuadPart - g_performanceWindowStart.QuadPart < g_freq.QuadPart * 5) {
      return latestIntervalMilliseconds;
    }
    const auto summary = g_frameIntervalsMs.summarize();
    const double fps = summary.average > 0.0 ? 1000.0 / summary.average : 0.0;
    LOG_INFO(
        "Frame presentation perf: samples={}, dropped={}, avg={:.2f}ms, p95={:.2f}ms, "
        "max={:.2f}ms, cadence={:.1f}fps over 5s",
        summary.count, summary.dropped, summary.average, summary.percentile95, summary.maximum,
        fps);
    log_precise_wait_samples();
    g_frameIntervalsMs.reset();
    g_performanceWindowStart = now;
    return latestIntervalMilliseconds;
  } catch (...) {
    // Diagnostics must never escape through the SDL/GDI swap ABI.
    return -1.0;
  }
}

void frame_tick() {
  // Initialization after the first real presentation ensures EEex has bound
  // SDL_Delay before inspecting its pointer slot.
  try {
    install_precise_eeex_wait();
  } catch (...) {
    // Keep the frame boundary available if optional pacing setup fails.
  }
  const double presentationIntervalMilliseconds = record_frame_interval();
  core::sprite_p4::on_frame(presentationIntervalMilliseconds);
  hooks::on_frame_boundary(g_frames.load(std::memory_order_relaxed),
                           presentationIntervalMilliseconds);
  core::advance_readability_cache_epoch();
  g_frames.fetch_add(1, std::memory_order_relaxed);
  hooks::retry_shader_probe_install();
  probe::on_frame_tick(seconds_since_install());
}

void detour_sdl_swap(void* window) {
  const auto presentedEpoch = frame_count();
  frame_tick();
  supersample::before_swap();
  post::apply_frame_fxaa();
  beta_overlay::before_present(wglGetCurrentDC());
  g_sdlSwapHook.original()(window);
  hooks::on_effect_swap(presentedEpoch, clock_ticks(), true);
  supersample::after_swap();
  hooks::on_post_swap();
}

BOOL WINAPI detour_gdi_swap(HDC hdc) {
  const auto presentedEpoch = frame_count();
  frame_tick();
  supersample::before_swap();
  post::apply_frame_fxaa();
  beta_overlay::before_present(hdc);
  const BOOL result = g_gdiSwapHook.original()(hdc);
  hooks::on_effect_swap(presentedEpoch, clock_ticks(), result != FALSE);
  supersample::after_swap();
  hooks::on_post_swap();
  return result;
}

bool install_sdl_hook() {
  const HMODULE sdl = GetModuleHandleA("SDL2.dll");
  if (!sdl) {
    return false;
  }
  const auto target = reinterpret_cast<void*>(GetProcAddress(sdl, "SDL_GL_SwapWindow"));
  if (!target) {
    return false;
  }
  g_sdlSwapHook.create(target, reinterpret_cast<void*>(&detour_sdl_swap));
  g_sdlSwapHook.enable();
  LOG_INFO("Frame hook installed on SDL2!SDL_GL_SwapWindow");
  return true;
}

bool install_gdi_hook() {
  // BGEE statically links SDL (confirmed live: no SDL2.dll module).
  // gdi32!SwapBuffers is the universal WGL frame boundary: both
  // SDL's GL backend and direct wglSwapBuffers route through it.
  const HMODULE gdi32 = GetModuleHandleA("gdi32.dll");
  if (!gdi32) {
    return false;
  }
  const auto target = reinterpret_cast<void*>(GetProcAddress(gdi32, "SwapBuffers"));
  if (!target) {
    return false;
  }
  g_gdiSwapHook.create(target, reinterpret_cast<void*>(&detour_gdi_swap));
  g_gdiSwapHook.enable();
  LOG_INFO("Frame hook installed on gdi32!SwapBuffers");
  return true;
}
}  // namespace

bool install(bool enablePerformanceLogging, bool enableFullFrameFxaa,
             bool enableFullFrameSsaa2x, const game::BuildManifest* manifest) {
  g_boundaryAvailable.store(false, std::memory_order_release);
  QueryPerformanceFrequency(&g_freq);
  QueryPerformanceCounter(&g_start);
  g_performanceLogging = enablePerformanceLogging;
  g_lastFrameTick = {};
  g_performanceWindowStart = {};
  g_frameIntervalsMs.reset();
  g_timerOvershootMs.reset();
  g_timerRequestedMs = 0;
  g_timerFallbacks = 0;
  g_pendingPacing = manifest && manifest->eeexFramePacing.enabled()
      ? &manifest->eeexFramePacing : nullptr;
  post::configure(enableFullFrameFxaa);
  (void)supersample::configure(enableFullFrameSsaa2x);

  try {
    if (install_sdl_hook()) {
      g_boundaryAvailable.store(true, std::memory_order_release);
      return true;
    }
    if (install_gdi_hook()) {
      g_boundaryAvailable.store(true, std::memory_order_release);
      return true;
    }
    LOG_WARN(
        "Frame hook unavailable: neither SDL2!SDL_GL_SwapWindow nor gdi32!SwapBuffers resolved");
    supersample::shutdown();
    g_boundaryAvailable.store(false, std::memory_order_release);
    return false;
  } catch (const std::exception& e) {
    LOG_WARN("Frame hook install failed: {}", e.what());
    (void)g_sdlSwapHook.remove();
    (void)g_gdiSwapHook.remove();
    supersample::shutdown();
    return false;
  } catch (...) {
    LOG_WARN("Frame hook install failed with an unknown exception");
    (void)g_sdlSwapHook.remove();
    (void)g_gdiSwapHook.remove();
    supersample::shutdown();
    return false;
  }
}

void uninstall() noexcept {
  uninstall_precise_eeex_wait();
  (void)g_sdlSwapHook.remove();
  (void)g_gdiSwapHook.remove();
  supersample::shutdown();
  post::release_resources();
  beta_overlay::shutdown();
  g_boundaryAvailable.store(false, std::memory_order_release);
}

unsigned long long frame_count() noexcept { return g_frames.load(std::memory_order_relaxed); }

bool boundary_available() noexcept {
  return g_boundaryAvailable.load(std::memory_order_acquire);
}

std::int64_t clock_ticks() noexcept {
  LARGE_INTEGER now{};
  return QueryPerformanceCounter(&now) ? now.QuadPart : 0;
}

std::int64_t clock_frequency() noexcept { return g_freq.QuadPart; }

float seconds_since_install() noexcept {
  if (g_freq.QuadPart == 0) {
    return 0.0f;
  }
  LARGE_INTEGER now{};
  QueryPerformanceCounter(&now);
  return static_cast<float>(static_cast<double>(now.QuadPart - g_start.QuadPart) /
                            static_cast<double>(g_freq.QuadPart));
}
}  // namespace iee::frame
