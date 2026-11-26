#include "map_page_preload.h"
#include <windows.h>
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <fstream>

#include "app_context.h"
#include "area_state.h"
#include "frame_hook.h"
#include "map_page_prepare.h"
#include "iee/core/logger.h"
#include "iee/core/map_page_preload_policy.h"
#include "iee/core/pattern_scanner.h"
#include "iee/core/performance_samples.h"
#include "iee/game/opengl_types.h"
#include "iee/game/runtime_types_x64.h"
#include "iee/game/tis_runtime.h"
#include "iee/game/wed_runtime.h"

namespace iee::map_page_preload {
namespace {
using Clock = std::chrono::steady_clock;
struct PendingTrace {
  bool active{}, validated{};
  std::array<char, 9> page{};
  std::uint64_t generation{}, frame{};
  std::size_t occupied{};
  double previousIntervalMs{}, callMs{}, pumpMs{};
  core::PvrPreloadTrace native;
};
struct Runtime {
  std::vector<core::MapPageBinding> bindings;
  std::string targetArea;
  DemandPrepared demand{};
  core::MapPagePreloadPolicy policy;
  int targetFps{30};
  core::PerformanceSamples<2048> narrowIntervals;
  std::size_t narrowIntervalsAbove55{};
  std::uint64_t generation{}, attempts{}, submitted{}, budgetSkips{}, notReady{}, unresolved{}, reportFrame{};
  const game::CGameArea* area{};
  HGLRC context{};
  double intervalMs{-1}, totalMs{}, maximumMs{};
  double maximumFollowingMs{};
  std::size_t submittedDecodedBytes{};
  std::uint64_t lastPresented{~std::uint64_t{0}};
  std::array<bool, core::kPreparePageLimit> done{};
  bool completeLogged{}, narrowView{};
  PendingTrace pending;

  bool viewport_trial() const noexcept { return targetArea == core::kViewportPreloadTrialArea; }
};
Runtime& runtime() { static auto* r = new Runtime; return *r; }
double elapsed(Clock::time_point start) {
  return std::chrono::duration<double, std::milli>(Clock::now() - start).count();
}
void summary(Runtime& r, const char* reason) {
  LOG_INFO("Map page B1.3: area={}, generation={}, reason={}, attempts={}, submitted={}, "
           "notReady={}, unresolved={}, budgetSkips={}, totalMs={:.3f}, maximumMs={:.3f}, "
           "estimateMs={:.3f}, submittedDecodedBytes={}, maximumFollowingMs={:.3f}",
           r.targetArea, r.generation, reason, r.attempts, r.submitted, r.notReady,
           r.unresolved, r.budgetSkips, r.totalMs, r.maximumMs, r.policy.estimate_ms(),
           r.submittedDecodedBytes, r.maximumFollowingMs);
}

void* resolve_page(const AppContext& ctx, const core::MapPageBinding& binding,
                   std::string_view targetArea, game::CResPVR& pvr) {
  const auto* area = ctx.activeArea.load(std::memory_order_acquire);
  const auto wed = ctx.wed.load(std::memory_order_acquire);
  if (!area || !wed || wed->areaResrefView() != targetArea) return nullptr;
  const auto* areaBytes = reinterpret_cast<const std::byte*>(area);
  game::CResWED* liveWed{};
  game::CRes live{};
  game::ResrefBuffer name{};
  if (!core::safe_read(areaBytes + offsetof(game::CGameArea, m_pResWED), liveWed) ||
      !liveWed || !core::safe_read(liveWed, live) ||
      !game::read_runtime_resref(live.resref, name) || game::resref_view(name) != targetArea)
    return nullptr;
  const auto* infinity = areaBytes + offsetof(game::CGameArea, m_cInfinity);
  std::int32_t rain{};
  std::uint16_t type{};
  if (!core::safe_read(infinity + offsetof(game::CInfinity, nCurrentRainLevel), rain) ||
      !core::safe_read(infinity + offsetof(game::CInfinity, m_areaType), type) ||
      ((type & 4) && rain != 0)) return nullptr; // private trials cover dry variants
  std::array<game::CInfTileSet*, 5> sets{};
  if (!core::safe_read(infinity + offsetof(game::CInfinity, pTileSets), sets)) return nullptr;
  for (std::size_t i = 0; i < sets.size() && i < wed->overlays.size(); ++i) {
    if (wed->overlays[i].tilesetResrefView() != binding.tileset || !sets[i]) continue;
    game::CInfTileSet set{};
    game::CResTileSet tis{};
    if (!core::safe_read(sets[i], set) || !set.tis[0] || !set.pResTiles ||
        binding.tileIndex >= set.nTiles || !core::safe_read(set.tis[0], tis) ||
        !tis.baseclass_0.bLoaded || tis.baseclass_0.nSize != sizeof(game::PVRZTileEntry) ||
        !tis.baseclass_0.pData || binding.tileIndex >= tis.baseclass_0.nCount ||
        !game::read_runtime_resref(tis.baseclass_0.resref, name) ||
        game::resref_view(name) != binding.tileset) return nullptr;
    game::TileInfo tileInfo{};
    tileInfo.table = static_cast<const game::PVRZTileEntry*>(tis.baseclass_0.pData);
    tileInfo.tileCount = tis.baseclass_0.nCount;
    game::PVRZTileEntry entry{};
    void* wrapper{};
    game::CResTile tile{};
    if (!game::read_tis_tile_entry(tileInfo, binding.tileIndex, entry) ||
        entry.page != binding.pageNumber ||
        !core::safe_read(set.pResTiles + binding.tileIndex, wrapper) || !wrapper ||
        !core::safe_read(wrapper, tile) || tile.tis != set.tis[0] ||
        !game::matches_tis_tile_identity(tile.tileIndex, binding.tileset,
                                          binding.tileIndex, binding.tileset) ||
        !tile.pvr || !core::safe_read(tile.pvr, pvr) ||
        !game::read_runtime_resref(pvr.baseclass_0.resref, name) ||
        game::resref_view(name) != binding.page ||
        !game::matches_pvrz_page_identity(binding.page, binding.tileset, entry.page))
      return nullptr;
    return tile.pvr;
  }
  return nullptr;
}

// Select unit zero for native upload. Restore its upload-facing GL state before the
// next engine frame; never touch texture contents, filtering, or engine slots.
class UploadState {
 public:
  bool capture() {
    auto& gl = game::gl::get_gl_functions();
    if (!gl.glGetIntegerv || !gl.glActiveTexture || !gl.glBindTexture || !gl.glPixelStorei)
      return false;
    gl.glGetIntegerv(game::gl::PIXEL_UNPACK_BUFFER_BINDING, &unpackBuffer_);
    if (unpackBuffer_ != 0) return false;
    context_ = wglGetCurrentContext();
    gl.glGetIntegerv(game::gl::ACTIVE_TEXTURE, &active_);
    if (active_ < static_cast<int>(game::gl::TEXTURE0)) return false;
    for (std::size_t i = 0; i < pixelKeys_.size(); ++i) gl.glGetIntegerv(pixelKeys_[i], &pixel_[i]);
    gl.glActiveTexture(game::gl::TEXTURE0);
    gl.glGetIntegerv(game::gl::TEXTURE_BINDING_2D, &binding_);
    captured_ = true;
    return true;
  }
  ~UploadState() {
    if (!captured_ || wglGetCurrentContext() != context_) return;
    auto& gl = game::gl::get_gl_functions();
    gl.glActiveTexture(game::gl::TEXTURE0);
    gl.glBindTexture(game::gl::TEXTURE_2D, static_cast<unsigned>(binding_));
    for (std::size_t i = 0; i < pixelKeys_.size(); ++i) gl.glPixelStorei(pixelKeys_[i], pixel_[i]);
    gl.glActiveTexture(static_cast<unsigned>(active_));
  }
 private:
  static constexpr std::array<unsigned, 4> pixelKeys_{game::gl::UNPACK_ALIGNMENT,
      game::gl::UNPACK_ROW_LENGTH, game::gl::UNPACK_SKIP_ROWS, game::gl::UNPACK_SKIP_PIXELS};
  std::array<int, 4> pixel_{};
  int active_{}, binding_{}, unpackBuffer_{};
  HGLRC context_{};
  bool captured_{};
};
}

bool configure(const std::filesystem::path& bindings, DemandPrepared demand,
               bool ar1000At30Fps) noexcept {
  auto& r = runtime();
  r = {};
  try {
    if (!demand || !map_page_prepare::enabled() || std::filesystem::file_size(bindings) > 32768)
      return false;
    std::ifstream input(bindings);
    if (!core::parse_map_page_bindings(input, r.bindings, &r.targetArea) ||
        r.targetArea != map_page_prepare::target_area()) return false;
    r.demand = demand;
    r.targetFps = r.viewport_trial() && !ar1000At30Fps ? 60 : 30;
    LOG_INFO("Map page B1.3 configured: area={}, bindings={}, one ready page/frame, "
             "soft budget=8ms, target={}fps, native cache reserve=32",
             r.targetArea, r.bindings.size(), r.targetFps);
    return true;
  } catch (...) { r.demand = nullptr; return false; }
}
void on_frame_interval(double milliseconds) noexcept {
  auto& r = runtime();
  r.intervalMs = milliseconds;
  if (!r.pending.active) return;
  const auto p = r.pending;
  r.pending.active = false;
  if (r.viewport_trial()) {
    r.maximumFollowingMs = (std::max)(r.maximumFollowingMs, milliseconds);
    if (r.completeLogged || r.policy.stopped()) {
      try { summary(r, "following-interval-recorded"); } catch (...) {}
    }
    return;
  }
  // Emit after the next interval has been captured, outside both timed windows.
  // Logging itself can still affect the subsequent image.
  try {
    const auto& t = p.native;
    const auto residual = core::preload_residual(t);
    constexpr double ms = 1.0 / 1000000.0;
    LOG_INFO("Map page B1.4 phases: generation={}, frame={}, page={}, measured={}, outcome={}, "
             "demandMs={:.3f}, resourceCalls={}, resourceMs={:.3f}, fileOpenCalls={}, fileOpenMs={:.3f}, "
             "crcMs={:.3f}, copyMs={:.3f}, textureGenerationMs={:.3f}, compressedUploadMs={:.3f}, "
             "residualValid={}, otherMs={:.3f}, ioMeasured={}, processReadOperations={}, processReadBytes={}; "
             "fileOpen included in resource; process IO includes worker",
             p.generation, p.frame, p.page.data(), t.measured, t.outcome, t.demandNs * ms,
             t.resourceCalls, t.resourceNs * ms, t.fileOpenCalls, t.fileOpenNs * ms,
             t.crcNs * ms, t.copyNs * ms, t.gl.textureGenerationNanoseconds * ms,
             t.gl.compressedUploadNanoseconds * ms, residual.valid, residual.nanoseconds * ms,
             t.ioMeasured, t.readOperations, t.readBytes);
    LOG_INFO("Map page B1.4 presentation: generation={}, frame={}, page={}, validated={}, "
             "sameGeneration={}, occupiedBefore={}, previousIntervalMs={:.3f}, "
             "followingIntervalMs={:.3f}, callWithGlStateMs={:.3f}, pumpMs={:.3f}; "
             "following interval includes preload and subsequent frame, not isolated preload cost",
             p.generation, p.frame, p.page.data(), p.validated,
             map_page_prepare::current(p.generation), p.occupied, p.previousIntervalMs,
             milliseconds, p.callMs, p.pumpMs);
  } catch (...) {}
}
void on_post_swap(AppContext& ctx, const void* cacheEntries, bool worldActive) noexcept {
  auto& r = runtime();
  if (!r.demand || !cacheEntries || !map_page_prepare::enabled() || !frame::boundary_available()) return;
  try {
    const auto context = wglGetCurrentContext();
    const auto* area = ctx.activeArea.load(std::memory_order_acquire);
    const auto generation = map_page_prepare::generation();
    if (!context || !area || !(generation & 1u)) return;
    const bool wasNarrowView = r.narrowView;
    if (r.viewport_trial()) {
      area::ViewTransform view{};
      if (!worldActive || !area::read_view_transform(area, view) ||
          view.viewWorldW > 2048.0f) {
        if (r.narrowView) {
          if (r.generation == generation && r.area == area && r.context == context &&
              ctx.cfg.enablePerformanceLogging) {
            summary(r, "narrow-view-ended");
            const auto intervals = r.narrowIntervals.summarize();
            LOG_INFO("Map page B1.3 terrain: area={}, generation={}, frames={}, dropped={}, "
                     "avgMs={:.3f}, p95Ms={:.3f}, maxMs={:.3f}, above55={}",
                     r.targetArea, generation, intervals.count, intervals.dropped,
                     intervals.average, intervals.percentile95, intervals.maximum,
                     r.narrowIntervalsAbove55);
          }
          r.narrowView = false;
          r.narrowIntervals.reset();
          r.narrowIntervalsAbove55 = 0;
        }
        return;
      }
      r.narrowView = true;
    }
    const auto frameNumber = frame::frame_count();
    if (frameNumber == r.lastPresented) return;
    r.lastPresented = frameNumber;
    if (generation != r.generation || area != r.area || context != r.context) {
      if (r.generation && r.attempts) summary(r, "plan-changed");
      r.generation = generation; r.area = area; r.context = context;
      r.policy = core::MapPagePreloadPolicy(1000.0 / r.targetFps);
      r.narrowIntervals.reset();
      r.narrowIntervalsAbove55 = 0;
      r.done.fill(false); r.completeLogged = false;
      r.attempts = r.submitted = r.budgetSkips = r.notReady = r.unresolved = 0;
      r.reportFrame = frameNumber;
      r.totalMs = r.maximumMs = 0;
      r.submittedDecodedBytes = 0;
      r.maximumFollowingMs = 0;
      summary(r, "plan-start");
    } else if (r.narrowView && wasNarrowView && ctx.cfg.enablePerformanceLogging &&
               r.intervalMs > 0 && std::isfinite(r.intervalMs)) {
      // Both ends of the interval are on terrain. Exclude loading and the first wide frame.
      r.narrowIntervals.add(r.intervalMs);
      if (r.intervalMs > 55) ++r.narrowIntervalsAbove55;
    }
    if (r.policy.stopped() || r.completeLogged) return;
    if (frameNumber - r.reportFrame >= 120) {
      summary(r, "progress"); r.reportFrame = frameNumber;
    }
    const auto started = Clock::now();
    std::array<std::uintptr_t, 128> before{};
    if (!core::safe_read(cacheEntries, before)) return;
    const auto occupied = static_cast<std::size_t>(std::count_if(before.begin(), before.end(),
                                                               [](auto p) { return p != 0; }));
    if (!r.policy.admit(frameNumber, r.intervalMs, elapsed(started), 52, occupied)) {
      ++r.budgetSkips;
      return;
    }
    for (std::size_t i = 0; i < r.bindings.size(); ++i) {
      if (r.done[i]) continue;
      if (!r.policy.admit(frameNumber, r.intervalMs, elapsed(started), 52, occupied)) {
        ++r.budgetSkips; break;
      }
      // Metadata checks do not consume a slot or cancel a pending worker job.
      game::CResPVR native{};
      auto* resource = resolve_page(ctx, r.bindings[i], r.targetArea, native);
      if (!resource) { ++r.unresolved; continue; }
      if (native.texture > 0) { r.done[i] = true; continue; }
      auto claim = map_page_prepare::reserve_ready(r.bindings[i].page);
      if (!claim) { ++r.notReady; continue; }
      if (r.viewport_trial() && claim.page()->decoded.size() >
          core::kViewportPreloadTrialDecodedBytes - r.submittedDecodedBytes) {
        claim.defer();
        r.completeLogged = true;
        summary(r, "decoded-byte-limit");
        return;
      }
      if (!claim.current() || ctx.activeArea.load() != area || wglGetCurrentContext() != context ||
          !r.policy.admit(frameNumber, r.intervalMs, elapsed(started), claim.page()->decoded.size(), occupied)) {
        claim.defer(); ++r.budgetSkips; return;
      }
      core::PvrPreloadTrace trace;
      const auto callStart = Clock::now();
      {
        UploadState state;
        if (!state.capture()) { claim.defer(); return; }
        trace = r.demand(resource, claim);
      }
      const auto milliseconds = elapsed(callStart);
      ++r.attempts;
      r.totalMs += milliseconds; r.maximumMs = (std::max)(r.maximumMs, milliseconds);
      std::array<std::uintptr_t, 128> after{};
      game::CResPVR loaded{};
      const bool valid = trace.consumed && claim.current() && wglGetCurrentContext() == context &&
          ctx.activeArea.load() == area && core::safe_read(resource, loaded) && loaded.texture > 0 &&
          core::safe_read(cacheEntries, after) && core::preserves_pvr_cache(before, after);
      const auto pumpMs = elapsed(started);
      r.policy.completed(frameNumber, pumpMs, valid);
      if (ctx.cfg.enablePerformanceLogging) {
        r.pending = {};
        auto& p = r.pending;
        p.active = true; p.validated = valid; p.generation = generation; p.frame = frameNumber;
        p.occupied = occupied; p.previousIntervalMs = r.intervalMs;
        p.callMs = milliseconds; p.pumpMs = pumpMs; p.native = trace;
        std::copy(r.bindings[i].page.begin(), r.bindings[i].page.end(), p.page.begin());
      }
      r.done[i] = true;
      if (valid) {
        ++r.submitted;
        r.submittedDecodedBytes += claim.page()->decoded.size();
      }
      if (r.policy.stopped()) summary(r, valid ? "soft-budget-overrun" : "native-validation-failed");
      break; // one monolithic native upload at most, even if it ran cheaply
    }
    if (std::all_of(r.done.begin(), r.done.begin() + r.bindings.size(), [](bool v) { return v; })) {
      r.completeLogged = true;
      summary(r, "all-bindings-resident-or-processed");
    }
  } catch (...) {
    r.policy.completed(frame::frame_count(), 0, false);
    try { summary(r, "exception"); } catch (...) {}
  }
}
void shutdown() noexcept { runtime().demand = nullptr; }
}
