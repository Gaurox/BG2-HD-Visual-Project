#include "map_page_prepare.h"

#include <windows.h>
#include <algorithm>
#include <array>
#include <atomic>
#include <chrono>
#include <condition_variable>
#include <fstream>
#include <mutex>
#include <sstream>
#include <thread>

#include "app_context.h"
#include "area_state.h"
#include "iee/core/logger.h"
#include "iee/core/map_page_preload_policy.h"
#include "iee/core/pattern_scanner.h"
#include "iee/core/process_lifetime_worker.h"
#include "iee/game/runtime_types_x64.h"
#include "iee/game/wed_runtime.h"

namespace iee::map_page_prepare {
namespace {
constexpr std::array<std::string_view, 4> kAr1000PriorityHoldPages{
    "A100001", "A100002", "A100069", "A100097"};
// Ordinary pages observed outside the slow frames of the AR1000 trial.
constexpr std::array<std::string_view, 8> kAr1000ReplaceablePages{
    "A100010", "A100012", "A100048", "A100050", "A100011", "A100047", "A100049", "A100013"};
constexpr double kDeferredStableMs = 500.0;
constexpr double kDeferredMaximumIntervalMs = 37.0;

// Lifetime state intentionally survives process teardown, like the worker's
// module reference. Explicit shutdown joins first. No destructor races DllMain.
struct Runtime {
  core::MapPagePrepareQueue queue;
  core::ProcessLifetimeWorker worker;
  std::atomic<bool> enabled{false}, stop{false};
  std::mutex waitMutex;
  std::condition_variable wake;
  std::vector<std::string> overlays;
  std::vector<std::string> cpuPriorityPages;
  std::vector<std::string> firstPriorityPages;
  std::vector<std::string_view> deferredReplaceablePages;
  std::chrono::seconds firstPriorityLifetime{2};
  bool useDeferredPriority{};
  std::atomic<std::uint64_t> deferredGeneration{}, deferredFrame{}, deferredCompletedGeneration{};
  std::uint64_t terrainGeneration{}; // render thread only
  double stableTerrainMs{};
  bool sawTerrain{}, terrainClosed{};
  std::string area;
  core::PvrzExactInflate fastInflate{};
  std::atomic<std::uint64_t> consumed{0}, rejected{0}, crcNs{0}, copyNs{0};
  std::uint64_t scannedGeneration{}; // render thread only
};
Runtime& runtime() { static auto* value = new Runtime; return *value; }

bool valid_name(std::string_view name) {
  if (name.empty() || name.size() > 8) return false;
  for (char c : name)
    if (!((c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_')) return false;
  return true;
}

core::PvrzPreparedPage load_private(const core::PrivatePageEntry& e) {
  const auto started = std::chrono::steady_clock::now();
  core::PvrzPreparedPage result;
  // Do not follow a reparse point or accept a hardlink to native resources.
  const auto handle = CreateFileW(e.path.c_str(), GENERIC_READ, FILE_SHARE_READ,
      nullptr, OPEN_EXISTING, FILE_FLAG_OPEN_REPARSE_POINT | FILE_FLAG_SEQUENTIAL_SCAN, nullptr);
  if (handle == INVALID_HANDLE_VALUE) return result;
  struct Close {
    HANDLE value;
    ~Close() { if (value != INVALID_HANDLE_VALUE) CloseHandle(value); }
  } close{handle};
  BY_HANDLE_FILE_INFORMATION info{};
  if (!GetFileInformationByHandle(handle, &info) || info.nNumberOfLinks != 1 ||
      (info.dwFileAttributes & (FILE_ATTRIBUTE_REPARSE_POINT | FILE_ATTRIBUTE_DIRECTORY)) ||
      info.nFileSizeHigh || info.nFileSizeLow != e.compressedBytes) return result;
  std::vector<std::byte> bytes(e.compressedBytes);
  DWORD read{};
  if (!ReadFile(handle, bytes.data(), e.compressedBytes, &read, nullptr) ||
      read != e.compressedBytes) return result;
  CloseHandle(handle);
  close.value = INVALID_HANDLE_VALUE;
  // Private handle cannot collide with override. Decode limits also constrain
  // a replaced/corrupted private file to the queue's admitted allocation.
  result = core::prepare_pvrz_bytes(bytes, {e.compressedBytes, e.decodedBytes, 4096},
                                    runtime().fastInflate);
  result.prepareNanoseconds = static_cast<std::uint64_t>(
      std::chrono::duration_cast<std::chrono::nanoseconds>(
          std::chrono::steady_clock::now() - started).count());
  return result;
}

unsigned __stdcall worker_entry(void*) {
  auto& r = runtime();
  auto lastLog = std::chrono::steady_clock::now();
  auto priorityDeadline = lastLog;
  auto firstPriorityDeadline = lastLog;
  std::uint64_t priorityGeneration{};
  bool priorityExpired = true;
  bool firstPriorityExpired = true;
  const bool longerHold = r.firstPriorityLifetime > std::chrono::seconds(2);
  core::MapPagePrepareQueue::DeferredPriority deferred{
      .pages = r.firstPriorityPages, .replaceablePages = r.deferredReplaceablePages};
  bool deferredStarted{}, deferredDone{};
  std::uint64_t lastDeferredFrame{};
  while (!r.stop.load()) {
    try {
      bool worked = false;
      if (!r.cpuPriorityPages.empty()) {
        const auto generation = r.queue.generation();
        const auto now = std::chrono::steady_clock::now();
        if (generation != priorityGeneration) {
          priorityGeneration = generation;
          priorityExpired = !(generation & 1u);
          priorityDeadline = now + std::chrono::seconds(2);
          firstPriorityExpired = priorityExpired || !longerHold;
          firstPriorityDeadline = now + r.firstPriorityLifetime;
          deferred.generation = generation;
          deferred.replacements = 0;
          deferredStarted = deferredDone = false;
          lastDeferredFrame = 0;
        }
        if (!priorityExpired && now >= priorityDeadline) {
          for (const auto& page : r.cpuPriorityPages) {
            if (!longerHold || (r.useDeferredPriority && !deferredStarted) ||
                std::find(r.firstPriorityPages.begin(), r.firstPriorityPages.end(), page) ==
                    r.firstPriorityPages.end())
              r.queue.retire(page, generation);
          }
          priorityExpired = true;
          if (r.useDeferredPriority && !deferredStarted)
            r.deferredCompletedGeneration.store(generation, std::memory_order_release);
        }
        if (!firstPriorityExpired && now >= firstPriorityDeadline) {
          for (const auto& page : r.firstPriorityPages) r.queue.retire(page, generation);
          firstPriorityExpired = true;
          if (r.useDeferredPriority)
            r.deferredCompletedGeneration.store(generation, std::memory_order_release);
        }
        if (r.useDeferredPriority && !deferredDone && !firstPriorityExpired &&
            (deferredStarted || !priorityExpired)) {
          const auto frame = r.deferredFrame.load(std::memory_order_acquire);
          if (frame && frame != lastDeferredFrame &&
              r.deferredGeneration.load(std::memory_order_acquire) == generation) {
            lastDeferredFrame = frame;
            deferredStarted = true;
            worked = r.queue.work_one(load_private, &deferred);
            const auto ready = std::count_if(r.firstPriorityPages.begin(), r.firstPriorityPages.end(),
                [&](const auto& page) { return r.queue.ready_on_worker(page, generation); });
            deferredDone = !worked || static_cast<std::size_t>(ready) == r.firstPriorityPages.size();
            if (deferredDone)
              r.deferredCompletedGeneration.store(generation, std::memory_order_release);
            LOG_INFO("Map page B1 deferred: generation={}, frame={}, loaded={}, ready={}, replaced={}, done={}",
                     generation, frame - 1, worked, ready, deferred.replacements, deferredDone);
          }
        }
      }
      if (!worked) worked = r.queue.work_one(load_private);
      const auto now = std::chrono::steady_clock::now();
      if (now - lastLog >= std::chrono::seconds(2)) {
        lastLog = now;
        const auto generation = r.queue.generation();
        const auto holdReady = r.cpuPriorityPages.empty() ? 0 :
            std::count_if(kAr1000PriorityHoldPages.begin(), kAr1000PriorityHoldPages.end(),
                [&](auto page) { return r.queue.ready_on_worker(page, generation); });
        LOG_INFO("Map page B1: generation={}, pages={}, prepared={}, hits={}, misses={}, "
                 "consumed={}, rejected={}, failures={}, reservedBytes={}, peakBytes={}, "
                 "crcMs={:.3f}, copyMs={:.3f}, holdReady={}, renderWorkerWaits=0",
                 generation, r.queue.page_count(), r.queue.prepared(),
                 r.queue.hits(), r.queue.misses(), r.consumed.load(), r.rejected.load(),
                 r.queue.failures(), r.queue.reserved_bytes(), r.queue.peak_bytes(),
                 r.crcNs.load() / 1e6, r.copyNs.load() / 1e6, holdReady);
      }
      if (!worked) {
        std::unique_lock lock(r.waitMutex);
        r.wake.wait_for(lock, std::chrono::milliseconds(5));
      }
    } catch (...) { r.enabled.store(false); r.queue.activate(false); }
  }
  r.queue.activate(false);
  (void)r.queue.work_one(nullptr); // retire unborrowed buffers on this worker
  return 0;
}
}

bool configure(const std::filesystem::path& directory, core::PvrzExactInflate fastInflate,
               std::uint32_t ar1000MapPriorityHoldSeconds, bool deferredPriority) noexcept {
  auto& r = runtime();
  if (r.worker.active()) return false;
  try {
    // Both manifests are explicit private trials with no native asset writes.
    const auto index = directory / "pages.index";
    if (std::filesystem::file_size(index) > 32768) return false;
    std::ifstream file(index);
    std::string magic, keyword, area;
    unsigned count{};
    if (!(file >> magic >> keyword >> area >> count) ||
        keyword != "AREA" || count == 0 || count > 5 ||
        !(file >> keyword) || keyword != "OVERLAYS") return false;
    const bool priorityTrial = magic == "IEE_PRIVATE_PVRZ_V3" && area == core::kViewportPreloadTrialArea;
    const bool viewportTrial = priorityTrial ||
        (magic == "IEE_PRIVATE_PVRZ_V2" && area == core::kViewportPreloadTrialArea);
    if (!viewportTrial && (magic != "IEE_PRIVATE_PVRZ_V1" || area != "AR0900")) return false;
    std::vector<std::string> overlays(count);
    for (auto& overlay : overlays)
      if (!(file >> overlay) || (overlay != "-" && !valid_name(overlay))) return false;
    if (overlays[0] != area) return false;
    const auto pageLimit = viewportTrial ? core::kViewportPreloadTrialPageLimit : core::kPreparePageLimit;
    const auto budget = viewportTrial ? core::kViewportPreloadTrialCpuBytes : core::kPrepareBudgetBytes;
    std::vector<core::PrivatePageEntry> entries;
    std::vector<std::string> priorityPages;
    std::size_t regularPages{};
    while (file >> keyword) {
      core::PrivatePageEntry e;
      if (!(file >> e.resref >> e.compressedBytes >> e.decodedBytes >> e.crc32) ||
          !valid_name(e.resref)) return false;
      if (keyword == "PRIORITY" && priorityTrial) {
        if (priorityPages.size() >= core::kViewportCpuPriorityPageLimit ||
            !e.resref.starts_with("A1000") || e.decodedBytes != 4u * 1024u * 1024u + 52u) return false;
        priorityPages.push_back(e.resref);
      } else {
        if (keyword != "PAGE" || regularPages >= pageLimit) return false;
        ++regularPages;
      }
      e.path = directory / (e.resref + ".b1pvrz");
      entries.push_back(std::move(e));
    }
    if (!file.eof() || regularPages == 0 || (priorityTrial && priorityPages.empty())) return false;
    std::vector<std::string> firstPriorityPages;
    if (priorityTrial && (deferredPriority || ar1000MapPriorityHoldSeconds == 2 ||
                          ar1000MapPriorityHoldSeconds == 20)) {
      for (auto page : kAr1000PriorityHoldPages) {
        if (std::find(priorityPages.begin(), priorityPages.end(), page) != priorityPages.end())
          firstPriorityPages.emplace_back(page);
      }
      if (!deferredPriority) {
        std::stable_partition(entries.begin(), entries.end(), [&](const auto& entry) {
          return std::find(firstPriorityPages.begin(), firstPriorityPages.end(), entry.resref) !=
                 firstPriorityPages.end();
        });
      }
    }
    if (!r.queue.configure(std::move(entries), budget)) return false;
    r.useDeferredPriority = deferredPriority && !firstPriorityPages.empty();
    r.deferredReplaceablePages.clear();
    if (r.useDeferredPriority) {
      for (auto page : kAr1000ReplaceablePages) {
        if (std::find(priorityPages.begin(), priorityPages.end(), page) == priorityPages.end())
          r.deferredReplaceablePages.push_back(page);
      }
    }
    r.deferredFrame.store(0);
    r.deferredGeneration.store(0);
    r.deferredCompletedGeneration.store(0);
    r.terrainGeneration = 0;
    const auto lifetime = r.useDeferredPriority ? 20u : ar1000MapPriorityHoldSeconds;
    r.firstPriorityLifetime = std::chrono::seconds(firstPriorityPages.empty() ? 2u : lifetime);
    r.firstPriorityPages = std::move(firstPriorityPages);
    r.area = std::move(area);
    r.overlays = std::move(overlays);
    r.cpuPriorityPages = std::move(priorityPages);
    r.fastInflate = viewportTrial ? fastInflate : nullptr;
    r.stop.store(false);
    r.scannedGeneration = 0;
    r.consumed.store(0); r.rejected.store(0); r.crcNs.store(0); r.copyNs.store(0);
    if (!r.worker.start(worker_entry, nullptr, worker_entry)) return false;
    (void)r.worker.set_priority(THREAD_PRIORITY_BELOW_NORMAL);
    r.enabled.store(true);
    LOG_INFO("Map page B1 enabled: {}, {} pages, CPU budget {} MiB, private cache={}; "
             "workerInflate={}, cpuPriority={}, priorityFirst={}, priorityHoldSec={}, priorityDeferred={}, "
             "native Demand/upload retained",
             r.area, r.queue.page_count(), budget / (1024 * 1024), directory.string(),
             r.fastInflate ? "libdeflate" : "zlib", r.cpuPriorityPages.size(),
             r.useDeferredPriority ? 0u : r.firstPriorityPages.size(), r.firstPriorityLifetime.count(),
             r.useDeferredPriority);
    return true;
  } catch (...) { return false; }
}
bool enabled() noexcept { return runtime().enabled.load(std::memory_order_acquire); }
std::string_view target_area() noexcept { return enabled() ? runtime().area : std::string_view{}; }
bool cpu_priority(std::string_view page) noexcept {
  for (const auto& candidate : runtime().cpuPriorityPages) {
    if (candidate == page) return true;
  }
  return false;
}
void reset() noexcept {
  auto& r = runtime();
  if (r.enabled.load()) r.queue.activate(false);
}
void observe_area(const AppContext& ctx) noexcept {
  auto& r = runtime();
  if (!r.enabled.load()) return;
  const auto wed = ctx.wed.load(std::memory_order_acquire);
  bool matches = wed && wed->areaResrefView() == r.area &&
                 wed->overlays.size() == r.overlays.size();
  if (matches) {
    for (std::size_t i = 0; i < r.overlays.size(); ++i) {
      const auto& overlay = wed->overlays[i];
      const auto name = overlay.width && overlay.height ? overlay.tilesetResrefView()
                                                        : std::string_view{"-"};
      if (name != r.overlays[i]) { matches = false; break; }
    }
  }
  r.queue.activate(matches);
}
void observe_presentation(const AppContext& ctx, std::uint64_t frame, bool worldActive,
                          double intervalMs) noexcept {
  auto& r = runtime();
  if (!r.enabled.load(std::memory_order_acquire) || !r.useDeferredPriority) return;
  const auto generation = r.queue.generation();
  if (generation != r.terrainGeneration) {
    r.terrainGeneration = generation;
    r.stableTerrainMs = 0;
    r.sawTerrain = r.terrainClosed = false;
    r.deferredFrame.store(0, std::memory_order_release);
  }
  if (!(generation & 1u) || r.terrainClosed ||
      r.deferredCompletedGeneration.load(std::memory_order_acquire) == generation) return;
  const auto* activeArea = ctx.activeArea.load(std::memory_order_acquire);
  area::ViewTransform view{};
  if (!worldActive || !activeArea || !area::read_view_transform(activeArea, view) ||
      !(view.viewWorldW > 0 && view.viewWorldW <= 2048.0f)) {
    r.terrainClosed = r.sawTerrain;
    r.stableTerrainMs = 0;
    r.deferredFrame.store(0, std::memory_order_release);
    return;
  }
  if (r.sawTerrain && intervalMs > 0 && intervalMs <= kDeferredMaximumIntervalMs)
    r.stableTerrainMs += intervalMs;
  else
    r.stableTerrainMs = 0;
  r.sawTerrain = true;
  if (r.stableTerrainMs >= kDeferredStableMs) {
    r.deferredGeneration.store(generation, std::memory_order_release);
    r.deferredFrame.store(frame + 1, std::memory_order_release);
  } else {
    r.deferredFrame.store(0, std::memory_order_release);
  }
}
void retire_resident_pages(const void* cacheEntries) noexcept {
  auto& r = runtime();
  if (!r.enabled.load() || !cacheEntries) return;
  const auto generation = r.queue.generation();
  if (!(generation & 1u) || generation == r.scannedGeneration) return;
  std::array<void*, 128> entries{};
  if (!core::safe_read(cacheEntries, entries)) return;
  r.scannedGeneration = generation;
  for (auto* resource : entries) {
    game::CResPVR native{};
    game::ResrefBuffer name{};
    if (resource && core::safe_read(resource, native) && native.texture > 0 &&
        game::read_runtime_resref(native.baseclass_0.resref, name))
      r.queue.retire_resident(game::resref_view(name));
  }
}
core::MapPagePrepareQueue::Claim begin_native_demand(void* resource) noexcept {
  if (!enabled() || !resource) return {};
  game::CResPVR native{};
  game::ResrefBuffer name{};
  if (!core::safe_read(resource, native) || native.texture > 0 ||
      !game::read_runtime_resref(native.baseclass_0.resref, name)) return {};
  return runtime().queue.try_claim(game::resref_view(name));
}
bool current(std::uint64_t generation) noexcept {
  return enabled() && (generation & 1u) && runtime().queue.generation() == generation;
}
core::MapPagePrepareQueue::Claim reserve_ready(std::string_view page) noexcept {
  return enabled() ? runtime().queue.try_reserve_ready(page) : core::MapPagePrepareQueue::Claim{};
}
std::uint64_t generation() noexcept { return runtime().queue.generation(); }
void record(bool consumed, std::uint64_t crcNanoseconds, std::uint64_t copyNanoseconds) noexcept {
  auto& r = runtime();
  (consumed ? r.consumed : r.rejected).fetch_add(1, std::memory_order_relaxed);
  r.crcNs.fetch_add(crcNanoseconds, std::memory_order_relaxed);
  r.copyNs.fetch_add(copyNanoseconds, std::memory_order_relaxed);
}
void shutdown() noexcept {
  auto& r = runtime();
  r.enabled.store(false);
  r.stop.store(true);
  r.queue.activate(false);
  r.wake.notify_all();
  const auto joined = r.worker.join();
  if (joined == core::ProcessLifetimeWorker::JoinResult::Joined ||
      joined == core::ProcessLifetimeWorker::JoinResult::NotStarted)
    (void)r.worker.release_module_reference();
}
} // namespace iee::map_page_prepare
