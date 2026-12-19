#include "area_animation_x4_registry.h"

#include <algorithm>
#include <atomic>
#include <cctype>
#include <chrono>
#include <condition_variable>
#include <cstdio>
#include <cstring>
#include <exception>
#include <fstream>
#include <limits>
#include <memory>
#include <mutex>
#include <stdexcept>
#include <string>
#include <type_traits>
#include <utility>
#include <vector>

#include "iee/core/area_animation_archive.h"
#include "iee/core/logger.h"
#include "iee/core/pattern_scanner.h"
#include "iee/core/process_lifetime_worker.h"
#include "iee/game/opengl_types.h"

namespace iee::area_animation_x4 {
namespace {
constexpr std::array<char, 8> kRegistryMagic{{'I', 'E', 'E', 'A', 'A', 'X', '4', '\0'}};
constexpr std::uint32_t kLegacyRegistryVersion = 1;
constexpr std::uint32_t kRegistryVersion = 2;
constexpr std::uint32_t kScale = 4;
constexpr std::size_t kTextureCacheLimit = 128;
constexpr std::uint32_t kMaxResources = 512;
constexpr std::uint32_t kMaxFramesPerResource = 4096;
constexpr std::uint32_t kMaxCyclesPerResource = 256;
constexpr std::uint32_t kMaxCycleSlots = 65536;
constexpr std::uint32_t kMaxRateComponent = 1000;
constexpr std::uint64_t kMaxRawBytes = 512ull * 1024ull * 1024ull;
constexpr std::uint32_t kProgressiveMaxFrames = 128;
constexpr std::uint64_t kProgressiveMaxRawBytes = 32ull * 1024ull * 1024ull;
constexpr std::size_t kCacheBudgetSimulationMaxFrames = 16384;
constexpr std::uint64_t kMiB = 1024ull * 1024ull;
struct CacheBudgetSimulationProfileConfig {
  std::uint64_t cpuBudgetBytes{};
  std::uint64_t gpuBudgetBytes{};
  std::size_t gpuEntryLimit{};
};
constexpr std::array<CacheBudgetSimulationProfileConfig,
                     kCacheBudgetSimulationProfileCount>
    kCacheBudgetSimulationProfiles{{
        {.cpuBudgetBytes = 64ull * kMiB,
         .gpuBudgetBytes = 96ull * kMiB,
         .gpuEntryLimit = 128},
        {.cpuBudgetBytes = 128ull * kMiB,
         .gpuBudgetBytes = 128ull * kMiB,
         .gpuEntryLimit = 128},
        {.cpuBudgetBytes = 128ull * kMiB,
         .gpuBudgetBytes = 128ull * kMiB,
         .gpuEntryLimit = 192},
        {.cpuBudgetBytes = 128ull * kMiB,
         .gpuBudgetBytes = 256ull * kMiB,
         .gpuEntryLimit = 192},
        {.cpuBudgetBytes = 192ull * kMiB,
         .gpuBudgetBytes = 256ull * kMiB,
         .gpuEntryLimit = 192},
    }};
// v3 keeps every v2 field and appends the optional world position that binds a resource to one
// occurrence. v1 and v2 stay loadable: packs already installed must not stop working.
constexpr std::uint32_t kPositionRegistryVersion = 3;
// v4 = v3 plus one u32 per resource: stored scale 2..kScale (frames are logical x1 size * scale).
constexpr std::uint32_t kScaleRegistryVersion = 4;

enum class PlaybackMode : std::uint32_t { Native = 0, TimedTimeline = 1 };

struct Frame {
  int logicalWidth{};
  int logicalHeight{};
  int scale{static_cast<int>(kScale)};
  std::vector<std::byte> replacement;

  unsigned width() const noexcept { return static_cast<unsigned>(logicalWidth * scale); }
  unsigned height() const noexcept { return static_cast<unsigned>(logicalHeight * scale); }
  std::size_t byte_size() const noexcept { return std::size_t{width()} * height() * 4; }
};

// Old saves retain OHHNECR, whose effects carrier has a fixed 122x73
// canvas centred at (63,34). The area alias restores each of the original
// 11 BAM geometries. Every timed phase has one of these exact geometries.
// Fit the HD pixels into the retained native canvas without touching the save
// or the independent OHHNECR VVC. Only a resident OH7300 pack may opt in.
struct LegacyCanvasPlacement {
  int width, height, centerX, centerY;
};
constexpr int kLegacyCanvasWidth = 122, kLegacyCanvasHeight = 73;
constexpr int kLegacyCenterX = 63, kLegacyCenterY = 34;
constexpr std::array<LegacyCanvasPlacement, 8> kNecroPlacements{{
    {118, 70, 60, 32}, {117, 71, 59, 32}, {116, 70, 58, 32},
    {119, 70, 61, 32}, {121, 70, 62, 32}, {120, 71, 62, 33},
    {121, 73, 63, 34}, {121, 71, 63, 32},
}};
constexpr std::array<char, 8> kLegacyNecroRef{'O','H','H','N','E','C','R','\0'};
constexpr std::array<char, 8> kAreaNecroRef{'O','H','7','3','N','E','C','R'};
const LegacyCanvasPlacement* legacy_canvas_placement(const Frame& frame) noexcept {
  const auto found = std::find_if(kNecroPlacements.begin(), kNecroPlacements.end(),
      [&](const auto& entry) {
        return entry.width == frame.logicalWidth && entry.height == frame.logicalHeight;
      });
  return found == kNecroPlacements.end() ? nullptr : &*found;
}

bool matches_legacy_canvas(const Frame& frame, int width, int height) noexcept {
  return width == kLegacyCanvasWidth && height == kLegacyCanvasHeight &&
         legacy_canvas_placement(frame);
}

struct Cycle {
  std::vector<std::uint32_t> nativeFrames;
  std::vector<std::uint32_t> timelineFrames;
};

struct Resource {
  std::array<char, 8> resref{};
  // A variant bound to a world position serves exactly one occurrence of its resref; an unbound
  // variant serves every other one. Several bound variants may share a resref, which is the whole
  // point: two occurrences of the same BAM can need different pixels when the decor in front of
  // them differs.
  bool positionBound{};
  std::int32_t worldX{};
  std::int32_t worldY{};
  // Disambiguates the asset filenames of several variants sharing one resref. Declared by the
  // registry rather than inferred from load order, so a writer that emits them in another order
  // is caught instead of silently reading the wrong bytes.
  std::uint32_t variantIndex{};
  std::uint32_t scale{kScale};
  std::size_t cacheBudgetSimulationFrameOffset{};
  std::string displayName;
  std::vector<Frame> frames;
  PlaybackMode playbackMode{PlaybackMode::Native};
  std::uint32_t nativeFpsNumerator{};
  std::uint32_t nativeFpsDenominator{};
  std::uint32_t targetFpsNumerator{};
  std::uint32_t targetFpsDenominator{};
  std::vector<Cycle> cycles;
  std::vector<bool> compositionLogged;
  std::size_t firstVisibleFrame{};
  unsigned visibleSampleCount{};
};

struct FrameRead {
  std::size_t resourceIndex{};
  std::size_t frameIndex{};
  std::uint32_t ordinal{};
  unsigned width{}, height{};
  std::size_t priority{};
};

struct ProgressivePack {
  std::unique_ptr<core::AreaAnimationArchive> demandReader;
  std::unique_ptr<core::AreaAnimationArchive> workerReader;
  std::vector<FrameRead> schedule;
  bool requested{};
  bool log{};
  std::uint32_t demandReads{};
};

struct TextureCacheEntry {
  FrameHandle handle{};
  std::uint64_t lightingFingerprint{};
  bool blended{};
  int textureId{};
  std::uint64_t lastUse{};
  std::uint64_t baseLevelBytes{};
};

struct PositionMiss {
  std::array<char, 8> resref{};
  int worldX{};
  int worldY{};
};

struct CacheBudgetSimulationState {
  bool attempted{};
  bool active{};
  std::uint64_t frameCapacity{};
  std::array<core::HierarchicalCacheBudgetSimulator,
             kCacheBudgetSimulationProfileCount>
      profiles;
};

class BinaryReader {
 public:
  explicit BinaryReader(std::vector<std::byte> bytes) : bytes_(std::move(bytes)) {}

  template <class T>
  bool read(T& out) noexcept {
    static_assert(std::is_trivially_copyable_v<T>);
    if (offset_ > bytes_.size() || sizeof(T) > bytes_.size() - offset_) return false;
    std::memcpy(&out, bytes_.data() + offset_, sizeof(T));
    offset_ += sizeof(T);
    return true;
  }

  template <class T, std::size_t N>
  bool read(std::array<T, N>& out) noexcept {
    static_assert(std::is_trivially_copyable_v<T>);
    constexpr auto byteCount = sizeof(T) * N;
    if (offset_ > bytes_.size() || byteCount > bytes_.size() - offset_) return false;
    std::memcpy(out.data(), bytes_.data() + offset_, byteCount);
    offset_ += byteCount;
    return true;
  }

  [[nodiscard]] bool at_end() const noexcept { return offset_ == bytes_.size(); }

 private:
  std::vector<std::byte> bytes_;
  std::size_t offset_{};
};

std::mutex g_mutex;
std::mutex g_transitionMutex;
std::atomic<bool> g_ready{false};
std::uint64_t g_generation{};
std::shared_ptr<ProgressivePack> g_progressivePack;
std::vector<Resource> g_resources;
std::vector<PositionMiss> g_positionMisses;
std::vector<TextureCacheEntry> g_textureCache;
std::uint64_t g_textureUseCounter{};
TextureCacheTelemetryStats g_textureCacheTelemetry{.capacity = kTextureCacheLimit};
CacheBudgetSimulationState g_cacheBudgetSimulation;
bool g_creationFailureLogged = false;
// Engine texture names whose owning context is still alive but which no longer back a
// resident frame. Only the GL thread may delete them, so they wait here.
std::vector<int> g_retiredTextureIds;
std::atomic<bool> g_hasRetiredTextures{false};
std::filesystem::path g_areaPacksRoot;
bool g_perAreaPacks = false;
std::string g_residentArea;
std::uint64_t g_residentRawBytes{};
std::atomic<bool> g_entryCaptureArmed{false};
bool g_entryCaptureStarted{};
std::uint64_t g_entryFirstEpoch{};
std::size_t g_entryPresentCount{};
std::array<std::int64_t, 512> g_entryPresentTicks{};
#ifdef _WIN32
HGLRC g_textureContext{};
HGLRC g_retiredContext{};
#endif

using TelemetryClock = std::chrono::steady_clock;

double elapsed_milliseconds(TelemetryClock::time_point start,
                            TelemetryClock::time_point end) noexcept {
  return std::chrono::duration<double, std::milli>(end - start).count();
}

#ifdef _WIN32
struct ProgressiveWorker {
  core::ProcessLifetimeWorker thread;
  std::condition_variable wake;
  bool stop{};  // g_mutex
};

// Keep synchronization objects alive during DLL process teardown.
ProgressiveWorker* g_progressiveWorker{};

unsigned __stdcall decode_progressive_frames(void* context) {
  auto& worker = *static_cast<ProgressiveWorker*>(context);
  const bool background = SetThreadPriority(GetCurrentThread(), THREAD_MODE_BACKGROUND_BEGIN);
  std::unique_lock lock(g_mutex);
  for (;;) {
    worker.wake.wait(lock, [&] {
      return worker.stop || (g_progressivePack && g_progressivePack->requested);
    });
    if (worker.stop) break;
    const auto pack = g_progressivePack;
    auto& reader = pack->workerReader;
    const auto started = TelemetryClock::now();
    unsigned decoded = 0, failed = 0;
    for (const auto& job : pack->schedule) {
      if (worker.stop || pack != g_progressivePack) break;
      if (!g_resources[job.resourceIndex].frames[job.frameIndex].replacement.empty()) continue;
      lock.unlock();
      std::vector<std::byte> pixels;
      try {
        pixels.resize(std::size_t{job.width} * job.height * 4);
        if (!reader->read_frame(job.ordinal, job.width, job.height, pixels)) pixels.clear();
      } catch (...) {
        pixels.clear();
      }
      lock.lock();
      if (worker.stop || pack != g_progressivePack) break;
      if (pixels.empty()) {
        ++failed;
        continue;
      }
      auto& current = g_resources[job.resourceIndex].frames[job.frameIndex];
      if (current.replacement.empty()) {
        g_residentRawBytes += pixels.size();
        current.replacement = std::move(pixels);
        ++decoded;
      }
    }
    if (!worker.stop && pack == g_progressivePack && pack->log) {
      LOG_INFO("Area-animation progressive worker: area={}, decoded={}, failed={}, "
               "demandReads={}, bytesRead={}, residentRawBytes={}, elapsed={:.2f}ms",
               g_residentArea, decoded, failed, pack->demandReads, reader->bytes_read(),
               g_residentRawBytes, elapsed_milliseconds(started, TelemetryClock::now()));
    }
    reader.reset();
    pack->requested = false;
  }
  lock.unlock();
  if (background) SetThreadPriority(GetCurrentThread(), THREAD_MODE_BACKGROUND_END);
  return 0;
}

bool start_progressive_worker() {
  if (!g_progressiveWorker) g_progressiveWorker = new ProgressiveWorker;
  auto& worker = *g_progressiveWorker;
  return worker.thread.active() || worker.thread.start(
      decode_progressive_frames, &worker, reinterpret_cast<const void*>(&decode_progressive_frames));
}
#endif

std::vector<std::byte> read_file(const std::filesystem::path& path,
                                 std::uint64_t expectedBytes = 0,
                                 PackPreparationStats* frameStats = nullptr) {
  const auto started = frameStats ? TelemetryClock::now() : TelemetryClock::time_point{};
  std::ifstream file(path, std::ios::binary | std::ios::ate);
  if (!file) throw std::runtime_error("missing asset: " + path.string());
  const auto end = file.tellg();
  if (end < 0) throw std::runtime_error("cannot size asset: " + path.string());
  const auto byteCount = static_cast<std::uint64_t>(end);
  if (byteCount > kMaxRawBytes || (expectedBytes != 0 && byteCount != expectedBytes)) {
    throw std::runtime_error("invalid asset size: " + path.string());
  }
  file.seekg(0);
  const auto opened = frameStats ? TelemetryClock::now() : TelemetryClock::time_point{};
  std::vector<std::byte> bytes(static_cast<std::size_t>(byteCount));
  const auto allocated = frameStats ? TelemetryClock::now() : TelemetryClock::time_point{};
  if (!bytes.empty() &&
      !file.read(reinterpret_cast<char*>(bytes.data()), static_cast<std::streamsize>(bytes.size()))) {
    throw std::runtime_error("cannot read asset: " + path.string());
  }
  if (frameStats) {
    const auto read = TelemetryClock::now();
    file.close();
    const auto closed = TelemetryClock::now();
    frameStats->frameOpenMilliseconds += elapsed_milliseconds(started, opened);
    frameStats->frameAllocateMilliseconds += elapsed_milliseconds(opened, allocated);
    frameStats->frameStreamReadMilliseconds += elapsed_milliseconds(allocated, read);
    frameStats->frameCloseMilliseconds += elapsed_milliseconds(read, closed);
    const auto total = elapsed_milliseconds(started, closed);
    if (frameStats->slowestFrame.empty() || total > frameStats->slowestFrameMilliseconds) {
      frameStats->slowestFrameMilliseconds = total;
      frameStats->slowestFrameBytes = byteCount;
      frameStats->slowestFrame = path.filename().string();
    }
  }
  return bytes;
}

std::string resref_name(const std::array<char, 8>& resref) {
  const auto end = std::find(resref.begin(), resref.end(), '\0');
  return std::string(resref.begin(), end);
}

std::string frame_asset_name_v0(const std::string& resref, std::size_t frameIndex) {
  char name[64]{};
  const auto written = std::snprintf(name, sizeof(name), "AAX4-%s-frame%03zu.rgba",
                                     resref.c_str(), frameIndex);
  if (written <= 0 || static_cast<std::size_t>(written) >= sizeof(name)) {
    throw std::runtime_error("runtime frame asset name is too long");
  }
  return name;
}

// Variant 0 keeps the historical name, so every pack ever produced still resolves. Only the
// extra variants a v3 registry may declare need a suffix, and they need one: two variants of one
// resref must not read the same bytes, which is the entire reason they exist.
std::string frame_asset_name(const std::string& resref, std::size_t frameIndex,
                             std::uint32_t variantIndex) {
  if (variantIndex == 0) return frame_asset_name_v0(resref, frameIndex);
  char name[64]{};
  const auto written = std::snprintf(name, sizeof(name), "AAX4-%s-v%u-frame%03zu.rgba",
                                     resref.c_str(), variantIndex, frameIndex);
  if (written <= 0 || static_cast<std::size_t>(written) >= sizeof(name)) {
    throw std::runtime_error("runtime frame asset name is too long");
  }
  return name;
}

int logical_texture_id(const EngineTextureApi& api) noexcept {
  if (!api.glTextureState) return 0;
  std::uint32_t state = 0;
  if (!core::safe_read(api.glTextureState, state)) return 0;
  return static_cast<int>((state >> 21u) & 0x1FFu);
}

void refresh_texture_cache_residency_locked() noexcept {
  std::uint64_t residentBytes = 0;
  for (const TextureCacheEntry& entry : g_textureCache) {
    residentBytes += entry.baseLevelBytes;
  }
  g_textureCacheTelemetry.residentTextureNames =
      static_cast<std::uint64_t>(g_textureCache.size());
  g_textureCacheTelemetry.residentBaseLevelBytes = residentBytes;
  g_textureCacheTelemetry.peakResidentBaseLevelBytes =
      (std::max)(g_textureCacheTelemetry.peakResidentBaseLevelBytes, residentBytes);
}

TextureCacheTelemetryStats texture_cache_telemetry_snapshot_locked() noexcept {
  auto stats = g_textureCacheTelemetry;
  stats.active = g_ready.load(std::memory_order_relaxed);
  return stats;
}

void reset_texture_cache_telemetry_locked() noexcept {
  g_textureCacheTelemetry = {.capacity = kTextureCacheLimit};
  refresh_texture_cache_residency_locked();
}

void reset_cache_budget_simulation_locked() noexcept {
  g_cacheBudgetSimulation = {};
}

CacheBudgetSimulationSnapshot cache_budget_simulation_snapshot_locked() noexcept {
  CacheBudgetSimulationSnapshot snapshot{
      .active = g_cacheBudgetSimulation.active,
      .frameCapacity = g_cacheBudgetSimulation.frameCapacity,
  };
  if (!snapshot.active) return snapshot;
  for (std::size_t index = 0; index < snapshot.profiles.size(); ++index) {
    snapshot.profiles[index] = g_cacheBudgetSimulation.profiles[index].snapshot();
  }
  return snapshot;
}

bool initialise_cache_budget_simulation_locked() {
  if (g_cacheBudgetSimulation.attempted) return g_cacheBudgetSimulation.active;
  g_cacheBudgetSimulation.attempted = true;
  std::size_t frameCount = 0;
  for (const Resource& resource : g_resources) {
    if (resource.frames.size() > kCacheBudgetSimulationMaxFrames - frameCount) {
      LOG_WARN(
          "Area-animation cache budget simulation skipped: frame count exceeds bounded "
          "diagnostic capacity {}",
          kCacheBudgetSimulationMaxFrames);
      return false;
    }
    frameCount += resource.frames.size();
  }
  if (frameCount == 0) return false;

  for (std::size_t index = 0; index < g_cacheBudgetSimulation.profiles.size(); ++index) {
    const auto& config = kCacheBudgetSimulationProfiles[index];
    g_cacheBudgetSimulation.profiles[index].reset(
        frameCount, config.cpuBudgetBytes, config.gpuBudgetBytes,
        config.gpuEntryLimit);
  }
  g_cacheBudgetSimulation.frameCapacity = static_cast<std::uint64_t>(frameCount);
  g_cacheBudgetSimulation.active = true;
  return true;
}

void record_cache_budget_simulation_locked(FrameHandle handle,
                                           std::uint64_t frameBytes) noexcept {
  try {
    if (!initialise_cache_budget_simulation_locked() ||
        handle.resourceIndex >= g_resources.size()) {
      return;
    }
    const Resource& resource = g_resources[handle.resourceIndex];
    if (handle.frameIndex >= resource.frames.size()) return;
    const auto flatIndex = resource.cacheBudgetSimulationFrameOffset + handle.frameIndex;
    for (auto& profile : g_cacheBudgetSimulation.profiles) {
      profile.observe(flatIndex, frameBytes);
    }
  } catch (...) {
    // Diagnostics must never turn an otherwise valid x4 frame into a native
    // fallback. Disable only the shadow models for the resident area.
    reset_cache_budget_simulation_locked();
    g_cacheBudgetSimulation.attempted = true;
    LOG_WARN("Area-animation cache budget simulation disabled after an internal failure");
  }
}

void clear_cache_budget_simulation_gpu_locked() noexcept {
  if (!g_cacheBudgetSimulation.active) return;
  for (auto& profile : g_cacheBudgetSimulation.profiles) {
    profile.clear_gpu_residency();
  }
}

// Abandons the cached names. Callers must be certain the names are already invalid
// (context recreated, hooks torn down); otherwise use retire_texture_cache_locked().
void clear_texture_cache_locked(bool recordTelemetry = false) noexcept {
  if (recordTelemetry) {
    g_textureCacheTelemetry.contextInvalidatedTextureNames +=
        static_cast<std::uint64_t>(g_textureCache.size());
  }
  g_textureCache.clear();
  g_textureUseCounter = 0;
  refresh_texture_cache_residency_locked();
  clear_cache_budget_simulation_gpu_locked();
}

// Parks the cached names for deletion by the GL thread. Used when the pack is swapped
// while the owning context is still current, which is what an area transition does.
void retire_texture_cache_locked() noexcept {
  for (const TextureCacheEntry& entry : g_textureCache) {
    if (entry.textureId > 0) g_retiredTextureIds.push_back(entry.textureId);
  }
#ifdef _WIN32
  // Names belong to the context that created them. If that context is gone the names
  // may already have been reissued, so flushing must not delete them blindly.
  g_retiredContext = g_textureContext;
#endif
  g_hasRetiredTextures.store(!g_retiredTextureIds.empty(), std::memory_order_release);
  g_textureCache.clear();
  g_textureUseCounter = 0;
  refresh_texture_cache_residency_locked();
}

void drop_retired_textures_locked() noexcept {
  g_retiredTextureIds.clear();
  g_hasRetiredTextures.store(false, std::memory_order_release);
#ifdef _WIN32
  g_retiredContext = nullptr;
#endif
}

struct ReleaseSummary {
  std::string outgoingArea;
  std::uint64_t outgoingRawBytes{};
  std::uint64_t outgoingTextureNames{};
  std::uint64_t deferredTextureNames{};
  TextureCacheTelemetryStats outgoingTextureCache{};
  CacheBudgetSimulationSnapshot outgoingCacheBudgetSimulation{};
};

ReleaseSummary release_locked() {
  ReleaseSummary summary{
      .outgoingArea = g_residentArea,
      .outgoingRawBytes = g_residentRawBytes,
      .outgoingTextureNames = static_cast<std::uint64_t>(g_textureCache.size()),
      .outgoingTextureCache = texture_cache_telemetry_snapshot_locked(),
      .outgoingCacheBudgetSimulation = cache_budget_simulation_snapshot_locked(),
  };
  g_ready.store(false, std::memory_order_release);
  g_progressivePack.reset();
  g_entryCaptureArmed.store(false, std::memory_order_relaxed);
  retire_texture_cache_locked();
#ifdef _WIN32
  g_textureContext = nullptr;
#endif
  g_resources.clear();
  g_resources.shrink_to_fit();
  g_positionMisses.clear();
  g_residentArea.clear();
  g_residentRawBytes = 0;
  g_creationFailureLogged = false;
  summary.deferredTextureNames = static_cast<std::uint64_t>(g_retiredTextureIds.size());
  reset_texture_cache_telemetry_locked();
  reset_cache_budget_simulation_locked();
  return summary;
}

void log_texture_cache_telemetry(std::string_view area, std::string_view reason,
                                 const TextureCacheTelemetryStats& stats) {
  LOG_INFO(
      "Area-animation GPU cache telemetry: area={}, reason={}, capacity={}, requests={}, "
      "hits={}, misses={}, textureNameCreations={}, textureNameCreationFailures={}, "
      "uploadAttempts={}, successfulUploads={}, failedUploads={}, lruEvictions={}, "
      "failedUploadTextureDeletes={}, contextInvalidatedTextureNames={}, "
      "uploadedBaseLevelBytes={}, residentTextureNames={}, residentBaseLevelBytes={}, "
      "peakResidentBaseLevelBytes={}",
      area, reason, stats.capacity, stats.requests, stats.hits, stats.misses,
      stats.textureNameCreations, stats.textureNameCreationFailures, stats.uploadAttempts,
      stats.successfulUploads, stats.failedUploads, stats.lruEvictions,
      stats.failedUploadTextureDeletes, stats.contextInvalidatedTextureNames,
      stats.uploadedBaseLevelBytes, stats.residentTextureNames, stats.residentBaseLevelBytes,
      stats.peakResidentBaseLevelBytes);
}

void log_cache_budget_simulation(std::string_view area, std::string_view reason,
                                 const CacheBudgetSimulationSnapshot& snapshot) {
  if (!snapshot.active) return;
  for (const auto& profile : snapshot.profiles) {
    LOG_INFO(
        "Area-animation cache budget simulation: area={}, reason={}, frameCapacity={}, "
        "cpuBudgetBytes={}, gpuBudgetBytes={}, gpuEntryLimit={}, requests={}, "
        "distinctFrames={}, predictedFrameReadBytes={}, predictedUploadBytes={}, "
        "cpuRequests={}, cpuHits={}, cpuMisses={}, cpuEvictions={}, "
        "cpuUncacheableRequests={}, cpuResidentEntries={}, cpuResidentBytes={}, "
        "cpuPeakResidentBytes={}, gpuHits={}, gpuMisses={}, gpuEvictions={}, "
        "gpuUncacheableRequests={}, gpuResidentEntries={}, gpuResidentBytes={}, "
        "gpuPeakResidentBytes={}",
        area, reason, snapshot.frameCapacity, profile.cpu.budgetBytes,
        profile.gpu.budgetBytes, profile.gpu.entryLimit, profile.requests,
        profile.distinctFrames, profile.predictedFrameReadBytes,
        profile.predictedUploadBytes, profile.cpu.requests, profile.cpu.hits,
        profile.cpu.misses, profile.cpu.evictions, profile.cpu.uncacheableRequests,
        profile.cpu.residentEntries, profile.cpu.residentBytes,
        profile.cpu.peakResidentBytes, profile.gpu.hits, profile.gpu.misses,
        profile.gpu.evictions, profile.gpu.uncacheableRequests,
        profile.gpu.residentEntries, profile.gpu.residentBytes,
        profile.gpu.peakResidentBytes);
  }
}

void log_pack_process_resource_telemetry(std::string_view area,
                                         const PackPreparationStats& stats) {
  const bool memoryAvailable = stats.processBefore.memoryAvailable &&
                               stats.processAtCoexistence.memoryAvailable &&
                               stats.processAfterSwap.memoryAvailable;
  const bool ioAvailable =
      stats.processBefore.ioAvailable && stats.processAfterSwap.ioAvailable;
  const auto workingSetDelta =
      memoryAvailable
          ? core::signed_resource_delta(stats.processBefore.workingSetBytes,
                                        stats.processAfterSwap.workingSetBytes)
          : 0;
  const auto privateDelta =
      memoryAvailable
          ? core::signed_resource_delta(stats.processBefore.privateBytes,
                                        stats.processAfterSwap.privateBytes)
          : 0;
  const auto pageFaultsDelta =
      memoryAvailable
          ? core::monotonic_resource_delta(stats.processBefore.pageFaults,
                                           stats.processAfterSwap.pageFaults)
          : 0;
  const auto readOperationsDelta =
      ioAvailable
          ? core::monotonic_resource_delta(stats.processBefore.readOperations,
                                           stats.processAfterSwap.readOperations)
          : 0;
  const auto readTransferBytesDelta =
      ioAvailable
          ? core::monotonic_resource_delta(stats.processBefore.readTransferBytes,
                                           stats.processAfterSwap.readTransferBytes)
          : 0;
  const auto writeOperationsDelta =
      ioAvailable
          ? core::monotonic_resource_delta(stats.processBefore.writeOperations,
                                           stats.processAfterSwap.writeOperations)
          : 0;
  const auto writeTransferBytesDelta =
      ioAvailable
          ? core::monotonic_resource_delta(stats.processBefore.writeTransferBytes,
                                           stats.processAfterSwap.writeTransferBytes)
          : 0;
  LOG_INFO(
      "Area-animation process resource telemetry: area={}, reason=pack-load, "
      "memoryAvailable={}, workingSetBeforeBytes={}, workingSetAtCoexistenceBytes={}, "
      "workingSetAfterSwapBytes={}, workingSetDeltaBytes={}, privateBeforeBytes={}, "
      "privateAtCoexistenceBytes={}, privateAfterSwapBytes={}, privateDeltaBytes={}, "
      "peakWorkingSetAfterBytes={}, pageFaultsDelta={}, ioAvailable={}, "
      "readOperationsDelta={}, readTransferBytesDelta={}, writeOperationsDelta={}, "
      "writeTransferBytesDelta={}",
      area, memoryAvailable, stats.processBefore.workingSetBytes,
      stats.processAtCoexistence.workingSetBytes,
      stats.processAfterSwap.workingSetBytes, workingSetDelta,
      stats.processBefore.privateBytes, stats.processAtCoexistence.privateBytes,
      stats.processAfterSwap.privateBytes, privateDelta,
      stats.processAfterSwap.peakWorkingSetBytes, pageFaultsDelta, ioAvailable,
      readOperationsDelta, readTransferBytesDelta, writeOperationsDelta,
      writeTransferBytesDelta);
}

std::string normalised_area_name(std::string_view value) {
  std::string result;
  for (const char character : value) {
    if (character == '\0') break;
    if (!(static_cast<unsigned char>(character) < 128) ||
        !(std::isalnum(static_cast<unsigned char>(character)) != 0)) {
      return {};
    }
    result.push_back(static_cast<char>(std::toupper(static_cast<unsigned char>(character))));
  }
  return (result.empty() || result.size() > 8) ? std::string{} : result;
}

void delete_texture_entry_locked(const EngineTextureApi& api, std::size_t entryIndex,
                                 bool recordTelemetry) noexcept {
  if (entryIndex >= g_textureCache.size()) return;
  const int textureId = g_textureCache[entryIndex].textureId;
  if (textureId > 0 && api.DrawDeleteTexture) {
    api.DrawDeleteTexture(textureId);
    if (recordTelemetry) ++g_textureCacheTelemetry.failedUploadTextureDeletes;
  }
  g_textureCache.erase(g_textureCache.begin() + static_cast<std::ptrdiff_t>(entryIndex));
  refresh_texture_cache_residency_locked();
}

// Soft additive artwork with an already-neutral canvas perimeter must have an
// exactly transparent guard. Leave intentional open edges and tiled artwork
// alone: any visible perimeter texel disqualifies this frame.
bool neutral_blended_perimeter(const std::vector<std::byte>& pixels, unsigned width,
                               unsigned height, unsigned scale) {
  if (width <= 4 * scale || height <= 4 * scale ||
      pixels.size() != static_cast<std::size_t>(width) * height * 4) return false;
  const auto neutral = [&](unsigned x, unsigned y) {
    const auto i = (static_cast<std::size_t>(y) * width + x) * 4;
    return std::all_of(pixels.begin() + i, pixels.begin() + i + 4,
                       [](std::byte value) { return std::to_integer<unsigned>(value) <= 2; });
  };
  for (unsigned x = 0; x < width; ++x)
    if (!neutral(x, 0) || !neutral(x, height - 1)) return false;
  for (unsigned y = 1; y + 1 < height; ++y)
    if (!neutral(0, y) || !neutral(width - 1, y)) return false;
  return true;
}

void neutralize_blended_border(std::vector<std::byte>& pixels, unsigned width,
                               unsigned height, unsigned scale) {
  // One logical texel of zero coverage prevents edge-clamped bilinear samples
  // from reintroducing a residual border. Fade the next logical texel in.
  for (unsigned y = 0; y < height; ++y) {
    for (unsigned x = 0; x < width; ++x) {
      const unsigned edge = (std::min)({x, y, width - x - 1, height - y - 1});
      if (edge >= 2 * scale) continue;
      const unsigned weight = edge < scale ? 0 : edge - scale + 1;
      const auto i = (static_cast<std::size_t>(y) * width + x) * 4;
      for (unsigned c = 0; c < 4; ++c) {
        const unsigned value = std::to_integer<unsigned>(pixels[i + c]);
        pixels[i + c] = static_cast<std::byte>((value * weight + scale / 2) / scale);
      }
    }
  }
}

bool upload_frame_locked(const Frame& frame, int textureId, const EngineTextureApi& api,
                         int previousTextureId, std::string_view name,
                         const LegacyCanvasPlacement* legacyPlacement) {
  if (frame.replacement.size() != frame.byte_size()) return false;
  std::vector<std::byte> lit;
  const void* pixels = frame.replacement.data();
  const bool guarded = api.blended && neutral_blended_perimeter(
      frame.replacement, frame.width(), frame.height(), frame.scale);
  if (api.areaLighting || guarded) {
    lit = frame.replacement;
    if (api.areaLighting) core::area_lighting::apply(lit, *api.areaLighting);
    if (guarded) {
      neutralize_blended_border(lit, frame.width(), frame.height(), frame.scale);
      if (name == "OH73NECR" || name == "OHHNECR") {
        static bool fogLogged = false;
        if (!std::exchange(fogLogged, true))
          LOG_INFO("V20 {} HD transparent border guard active at x{}", name, frame.scale);
      }
    }
    pixels = lit.data();
  }
  std::vector<std::byte> padded;
  int logicalWidth = frame.logicalWidth, logicalHeight = frame.logicalHeight;
  if (legacyPlacement) {
    logicalWidth = kLegacyCanvasWidth;
    logicalHeight = kLegacyCanvasHeight;
    const int x = (kLegacyCenterX - legacyPlacement->centerX) * frame.scale;
    const int y = (kLegacyCenterY - legacyPlacement->centerY) * frame.scale;
    const int width = logicalWidth * frame.scale;
    const int height = logicalHeight * frame.scale;
    if (x < 0 || y < 0 || x + frame.width() > static_cast<unsigned>(width) ||
        y + frame.height() > static_cast<unsigned>(height)) return false;
    padded.resize(static_cast<std::size_t>(width) * height * 4);
    const auto* source = static_cast<const std::byte*>(pixels);
    const auto rowBytes = static_cast<std::size_t>(frame.width()) * 4;
    for (unsigned row = 0; row < frame.height(); ++row) {
      std::memcpy(padded.data() + (static_cast<std::size_t>(y + row) * width + x) * 4,
                  source + row * rowBytes, rowBytes);
    }
    pixels = padded.data();
  }
  auto& gl = game::gl::get_gl_functions();
  if ((!gl.valid && !gl.initialize()) || !gl.glGetIntegerv || !gl.glTexImage2D ||
      !gl.glTexParameteri || !gl.glPixelStorei || !gl.glGetTexLevelParameteriv ||
      !gl.glGetError) {
    return false;
  }
  const auto physicalWidth = logicalWidth * frame.scale;
  const auto physicalHeight = logicalHeight * frame.scale;
  const auto expectedBytes = static_cast<std::uint64_t>(physicalWidth) *
                             static_cast<std::uint64_t>(physicalHeight) * 4ull;
  if (expectedBytes != (legacyPlacement ? padded.size() : frame.replacement.size())) return false;

  int unpackAlignment = 4;
  int unpackRowLength = 0;
  int unpackSkipRows = 0;
  int unpackSkipPixels = 0;
  int unpackBuffer = 0;
  gl.glGetIntegerv(game::gl::UNPACK_ALIGNMENT, &unpackAlignment);
  gl.glGetIntegerv(game::gl::UNPACK_ROW_LENGTH, &unpackRowLength);
  gl.glGetIntegerv(game::gl::UNPACK_SKIP_ROWS, &unpackSkipRows);
  gl.glGetIntegerv(game::gl::UNPACK_SKIP_PIXELS, &unpackSkipPixels);
  gl.glGetIntegerv(game::gl::PIXEL_UNPACK_BUFFER_BINDING, &unpackBuffer);
  game::gl::discard_errors();
  if (unpackBuffer != 0) return false;

  const auto restoreState = [&] {
    gl.glPixelStorei(game::gl::UNPACK_ALIGNMENT, unpackAlignment);
    gl.glPixelStorei(game::gl::UNPACK_ROW_LENGTH, unpackRowLength);
    gl.glPixelStorei(game::gl::UNPACK_SKIP_ROWS, unpackSkipRows);
    gl.glPixelStorei(game::gl::UNPACK_SKIP_PIXELS, unpackSkipPixels);
    api.DrawBindTexture(previousTextureId);
  };
  gl.glPixelStorei(game::gl::UNPACK_ALIGNMENT, 1);
  gl.glPixelStorei(game::gl::UNPACK_ROW_LENGTH, 0);
  gl.glPixelStorei(game::gl::UNPACK_SKIP_ROWS, 0);
  gl.glPixelStorei(game::gl::UNPACK_SKIP_PIXELS, 0);

  api.DrawBindTexture(textureId);
  api.TexImage(logicalWidth, logicalHeight, nullptr, 0);
  int boundTexture = 0;
  gl.glGetIntegerv(game::gl::TEXTURE_BINDING_2D, &boundTexture);
  if (boundTexture <= 0 || gl.glGetError() != game::gl::GL_NO_ERROR) {
    restoreState();
    return false;
  }
  gl.glTexImage2D(game::gl::TEXTURE_2D, 0, static_cast<int>(game::gl::RGBA8), physicalWidth,
                  physicalHeight, 0, game::gl::RGBA, game::gl::UNSIGNED_BYTE,
                  pixels);
  gl.glTexParameteri(game::gl::TEXTURE_2D, game::gl::TEXTURE_WRAP_S,
                     static_cast<int>(game::gl::CLAMP_TO_EDGE));
  gl.glTexParameteri(game::gl::TEXTURE_2D, game::gl::TEXTURE_WRAP_T,
                     static_cast<int>(game::gl::CLAMP_TO_EDGE));
  gl.glTexParameteri(game::gl::TEXTURE_2D, game::gl::TEXTURE_MIN_FILTER,
                     static_cast<int>(game::gl::LINEAR));
  gl.glTexParameteri(game::gl::TEXTURE_2D, game::gl::TEXTURE_MAG_FILTER,
                     static_cast<int>(game::gl::LINEAR));
  gl.glTexParameteri(game::gl::TEXTURE_2D, game::gl::TEXTURE_MAX_LEVEL, 0);
  int actualWidth = 0;
  int actualHeight = 0;
  gl.glGetTexLevelParameteriv(game::gl::TEXTURE_2D, 0, game::gl::TEXTURE_WIDTH, &actualWidth);
  gl.glGetTexLevelParameteriv(game::gl::TEXTURE_2D, 0, game::gl::TEXTURE_HEIGHT, &actualHeight);
  const bool success = actualWidth == physicalWidth && actualHeight == physicalHeight &&
                       gl.glGetError() == game::gl::GL_NO_ERROR;
  restoreState();
  return success;
}

bool ensure_texture_locked(FrameHandle handle, const EngineTextureApi& api,
                           int previousTextureId, int& textureId,
                           bool recordTelemetry) {
  textureId = 0;
  if (recordTelemetry) ++g_textureCacheTelemetry.requests;
  auto& resource = g_resources[handle.resourceIndex];
  auto& frame = resource.frames[handle.frameIndex];
  const auto lightingFingerprint = api.areaLighting ? api.areaLighting->fingerprint : 0;
  const auto* legacyPlacement = handle.legacyCanvas ? legacy_canvas_placement(frame) : nullptr;
  if (handle.legacyCanvas && !legacyPlacement) return false;
  const std::uint64_t uploadBytes = legacyPlacement
      ? std::uint64_t{kLegacyCanvasWidth} * kLegacyCanvasHeight * frame.scale * frame.scale * 4
      : frame.byte_size();
  if (recordTelemetry) {
    record_cache_budget_simulation_locked(handle, uploadBytes);
  }
  const auto existing = std::find_if(
      g_textureCache.begin(), g_textureCache.end(),
      [&](const TextureCacheEntry& entry) {
        return entry.handle == handle && entry.lightingFingerprint == lightingFingerprint &&
               entry.blended == api.blended;
      });
  if (existing != g_textureCache.end()) {
    if (recordTelemetry) ++g_textureCacheTelemetry.hits;
    existing->lastUse = ++g_textureUseCounter;
    textureId = existing->textureId;
    return textureId > 0;
  }
  if (recordTelemetry) ++g_textureCacheTelemetry.misses;
  if (frame.replacement.empty()) {
    if (!g_progressivePack) return false;
    auto& pack = *g_progressivePack;
    const auto started = TelemetryClock::now();
    const auto ordinal = resource.cacheBudgetSimulationFrameOffset + handle.frameIndex;
    std::vector<std::byte> pixels(frame.byte_size());
    if (!pack.demandReader->read_frame(static_cast<std::uint32_t>(ordinal),
                                       frame.width(), frame.height(), pixels)) return false;
    g_residentRawBytes += pixels.size();
    frame.replacement = std::move(pixels);
    ++pack.demandReads;
    if (pack.log) {
      LOG_INFO("Area-animation progressive demand: area={}, resref={}, frame={}, bytes={}, "
               "elapsed={:.2f}ms", g_residentArea, resource.displayName, handle.frameIndex,
               frame.replacement.size(), elapsed_milliseconds(started, TelemetryClock::now()));
    }
  }

  std::size_t entryIndex = 0;
  bool newTexture = g_textureCache.size() < kTextureCacheLimit;
  if (newTexture) {
    const int generated = api.DrawGenTexture(static_cast<int>(game::gl::LINEAR), 0, 0, 0);
    if (generated <= 0) {
      if (recordTelemetry) ++g_textureCacheTelemetry.textureNameCreationFailures;
      return false;
    }
    if (recordTelemetry) ++g_textureCacheTelemetry.textureNameCreations;
    g_textureCache.push_back(
        {.handle = handle, .textureId = generated, .lastUse = 0, .baseLevelBytes = 0});
    entryIndex = g_textureCache.size() - 1;
  } else {
    const auto lru = std::min_element(
        g_textureCache.begin(), g_textureCache.end(),
        [](const TextureCacheEntry& left, const TextureCacheEntry& right) {
          return left.lastUse < right.lastUse;
        });
    entryIndex = static_cast<std::size_t>(std::distance(g_textureCache.begin(), lru));
    lru->handle = handle;
    if (recordTelemetry) ++g_textureCacheTelemetry.lruEvictions;
  }

  auto& entry = g_textureCache[entryIndex];
  entry.lightingFingerprint = lightingFingerprint;
  entry.blended = api.blended;
  if (recordTelemetry) ++g_textureCacheTelemetry.uploadAttempts;
  if (!upload_frame_locked(frame, entry.textureId, api, previousTextureId, resource.displayName,
                           legacyPlacement)) {
    if (recordTelemetry) ++g_textureCacheTelemetry.failedUploads;
    delete_texture_entry_locked(api, entryIndex, recordTelemetry);
    api.DrawBindTexture(previousTextureId);
    return false;
  }
  entry.baseLevelBytes = uploadBytes;
  if (recordTelemetry) {
    ++g_textureCacheTelemetry.successfulUploads;
    g_textureCacheTelemetry.uploadedBaseLevelBytes += entry.baseLevelBytes;
  }
  refresh_texture_cache_residency_locked();
  entry.lastUse = ++g_textureUseCounter;
  textureId = entry.textureId;
  LOG_DEBUG("Area animation x4 texture {}: {} frame {:03}, logical {}x{}, physical {}x{}{}",
            textureId, resource.displayName, handle.frameIndex, frame.logicalWidth,
            frame.logicalHeight, frame.logicalWidth * frame.scale, frame.logicalHeight * frame.scale,
            newTexture ? "" : " (LRU reuse)");
  return true;
}
}  // namespace

static bool prepare_impl(const std::filesystem::path& assetsDirectory,
                         const std::filesystem::path& archiveDirectory,
                         PackPreparationStats* stats, std::string_view area = {},
                         bool tryProgressive = false) noexcept {
  if (stats) {
    *stats = {};
    stats->processBefore = core::capture_process_resource_snapshot();
  }
  const auto totalStarted = stats ? TelemetryClock::now() : TelemetryClock::time_point{};
  try {
    const auto registryReadStarted =
        stats ? TelemetryClock::now() : TelemetryClock::time_point{};
    auto registryPayload = read_file(assetsDirectory / "AreaAnimations-X4.registry");
    std::unique_ptr<core::AreaAnimationArchive> archive;
    std::unique_ptr<core::AreaAnimationArchive> workerReader;
    if (!archiveDirectory.empty()) {
      auto index = archiveDirectory / assetsDirectory.filename();
      index += ".index";
      if (std::filesystem::exists(index)) {
        archive = std::make_unique<core::AreaAnimationArchive>(archiveDirectory, index,
                                                               registryPayload, !tryProgressive);
        if (tryProgressive && archive->frame_count() <= kProgressiveMaxFrames) {
          workerReader = std::make_unique<core::AreaAnimationArchive>(archiveDirectory, index,
                                                                     registryPayload, false);
        }
      }
    }
    if (stats) {
      stats->registryReadMilliseconds =
          elapsed_milliseconds(registryReadStarted, TelemetryClock::now());
      stats->registryBytes = static_cast<std::uint64_t>(registryPayload.size());
    }
    BinaryReader reader(std::move(registryPayload));
    std::array<char, 8> magic{};
    std::uint32_t version = 0;
    std::uint32_t scale = 0;
    std::uint32_t resourceCount = 0;
    std::uint32_t reserved = 0;
    if (!reader.read(magic) || !reader.read(version) || !reader.read(scale) ||
        !reader.read(resourceCount) || !reader.read(reserved) || magic != kRegistryMagic ||
        (version != kLegacyRegistryVersion && version != kRegistryVersion &&
         version != kPositionRegistryVersion && version != kScaleRegistryVersion) || scale != kScale ||
        reserved != 0 || resourceCount == 0 || resourceCount > kMaxResources) {
      throw std::runtime_error("invalid AreaAnimations-X4.registry header");
    }

    std::vector<Resource> loaded;
    loaded.reserve(resourceCount);
    std::uint64_t totalRawBytes = 0;
    std::size_t totalFrames = 0;
    std::size_t timedResources = 0;
    for (std::uint32_t resourceIndex = 0; resourceIndex < resourceCount; ++resourceIndex) {
      Resource resource;
      std::uint32_t frameCount = 0;
      std::uint32_t cycleCount = 0;
      if (!reader.read(resource.resref) || !reader.read(frameCount) || !reader.read(cycleCount) ||
          frameCount == 0 || frameCount > kMaxFramesPerResource || cycleCount == 0 ||
          cycleCount > kMaxCyclesPerResource) {
        throw std::runtime_error("invalid area-animation resource header");
      }
      if (version >= kRegistryVersion) {
        std::uint32_t playbackMode = 0;
        if (!reader.read(playbackMode) || !reader.read(resource.nativeFpsNumerator) ||
            !reader.read(resource.nativeFpsDenominator) ||
            !reader.read(resource.targetFpsNumerator) ||
            !reader.read(resource.targetFpsDenominator) ||
            playbackMode > static_cast<std::uint32_t>(PlaybackMode::TimedTimeline)) {
          throw std::runtime_error("invalid area-animation playback header");
        }
        resource.playbackMode = static_cast<PlaybackMode>(playbackMode);
        const bool nativeMode = resource.playbackMode == PlaybackMode::Native;
        const bool emptyRate = resource.nativeFpsNumerator == 0 &&
                               resource.nativeFpsDenominator == 0 &&
                               resource.targetFpsNumerator == 0 &&
                               resource.targetFpsDenominator == 0;
        const bool validTimedRate = resource.nativeFpsNumerator > 0 &&
                                    resource.nativeFpsNumerator <= kMaxRateComponent &&
                                    resource.nativeFpsDenominator > 0 &&
                                    resource.nativeFpsDenominator <= kMaxRateComponent &&
                                    resource.targetFpsNumerator > 0 &&
                                    resource.targetFpsNumerator <= kMaxRateComponent &&
                                    resource.targetFpsDenominator > 0 &&
                                    resource.targetFpsDenominator <= kMaxRateComponent;
        if ((nativeMode && !emptyRate) || (!nativeMode && !validTimedRate)) {
          throw std::runtime_error("invalid area-animation playback rate");
        }
      }
      if (version >= kPositionRegistryVersion) {
        std::uint32_t positionMode = 0;
        if (!reader.read(positionMode) || !reader.read(resource.worldX) ||
            !reader.read(resource.worldY) || !reader.read(resource.variantIndex) ||
            positionMode > 1 || resource.variantIndex >= kMaxResources) {
          throw std::runtime_error("invalid area-animation position header");
        }
        resource.positionBound = positionMode == 1;
        // An unbound variant must not smuggle a position: it would read as meaningful later.
        if (!resource.positionBound && (resource.worldX != 0 || resource.worldY != 0)) {
          throw std::runtime_error("unbound area-animation resource carries a position");
        }
      }
      resource.displayName = resref_name(resource.resref);
      // A resref may now appear several times, but each appearance must be distinguishable:
      // at most one unbound variant, and no two bound variants on the same spot. Anything else
      // would make resolution depend on load order, which is not a contract we can keep.
      if (resource.displayName.empty() ||
          std::any_of(loaded.begin(), loaded.end(), [&](const Resource& candidate) {
            if (candidate.resref != resource.resref) return false;
            if (candidate.variantIndex == resource.variantIndex) return true;
            if (candidate.positionBound != resource.positionBound) return false;
            if (!resource.positionBound) return true;
            return candidate.worldX == resource.worldX && candidate.worldY == resource.worldY;
          })) {
        throw std::runtime_error("empty or duplicate area-animation resref");
      }

      if (version == kScaleRegistryVersion) {
        std::uint32_t resourceScale = 0;
        if (!reader.read(resourceScale) || resourceScale < 2 || resourceScale > kScale) {
          throw std::runtime_error("invalid area-animation resource scale");
        }
        resource.scale = resourceScale;
      }

      resource.cacheBudgetSimulationFrameOffset = totalFrames;
      resource.frames.reserve(frameCount);
      for (std::uint32_t frameIndex = 0; frameIndex < frameCount; ++frameIndex) {
        std::uint32_t logicalWidth = 0;
        std::uint32_t logicalHeight = 0;
        if (!reader.read(logicalWidth) || !reader.read(logicalHeight) || logicalWidth == 0 ||
            logicalHeight == 0 || logicalWidth > 8192 || logicalHeight > 8192) {
          throw std::runtime_error("invalid area-animation frame dimensions");
        }
        const auto physicalWidth = static_cast<std::uint64_t>(logicalWidth) * resource.scale;
        const auto physicalHeight = static_cast<std::uint64_t>(logicalHeight) * resource.scale;
        const auto rawBytes = physicalWidth * physicalHeight * 4ull;
        if (rawBytes > kMaxRawBytes || totalRawBytes > kMaxRawBytes - rawBytes) {
          throw std::runtime_error("area-animation runtime pack exceeds memory limit");
        }
        totalRawBytes += rawBytes;
        resource.frames.push_back({.logicalWidth = static_cast<int>(logicalWidth),
                                   .logicalHeight = static_cast<int>(logicalHeight),
                                   .scale = static_cast<int>(resource.scale)});
      }

      resource.cycles.reserve(cycleCount);
      for (std::uint32_t cycleIndex = 0; cycleIndex < cycleCount; ++cycleIndex) {
        std::uint32_t slotCount = 0;
        if (!reader.read(slotCount) || slotCount == 0 || slotCount > kMaxCycleSlots) {
          throw std::runtime_error("invalid area-animation cycle length");
        }
        Cycle cycle;
        cycle.nativeFrames.resize(slotCount);
        for (auto& frameIndex : cycle.nativeFrames) {
          if (!reader.read(frameIndex) || frameIndex >= frameCount) {
            throw std::runtime_error("invalid area-animation cycle frame index");
          }
        }
        if (version >= kRegistryVersion) {
          std::uint32_t timelineCount = 0;
          if (!reader.read(timelineCount) || timelineCount > kMaxCycleSlots) {
            throw std::runtime_error("invalid area-animation timeline length");
          }
          cycle.timelineFrames.resize(timelineCount);
          for (auto& frameIndex : cycle.timelineFrames) {
            if (!reader.read(frameIndex) || frameIndex >= frameCount) {
              throw std::runtime_error("invalid area-animation timeline frame index");
            }
          }
          if (resource.playbackMode == PlaybackMode::Native && timelineCount != 0) {
            throw std::runtime_error("native area-animation contains a timed timeline");
          }
          if (resource.playbackMode == PlaybackMode::TimedTimeline) {
            if (timelineCount == 0) {
              throw std::runtime_error("timed area-animation has an empty timeline");
            }
            const std::uint64_t timelineDurationLeft =
                static_cast<std::uint64_t>(timelineCount) * resource.nativeFpsNumerator *
                resource.targetFpsDenominator;
            const std::uint64_t nativeDurationRight =
                static_cast<std::uint64_t>(slotCount) * resource.targetFpsNumerator *
                resource.nativeFpsDenominator;
            if (timelineDurationLeft != nativeDurationRight) {
              throw std::runtime_error("timed area-animation duration mismatch");
            }
          }
        }
        resource.cycles.push_back(std::move(cycle));
      }
      if (resource.playbackMode == PlaybackMode::TimedTimeline) ++timedResources;
      resource.compositionLogged.assign(frameCount, false);
      totalFrames += frameCount;
      loaded.push_back(std::move(resource));
    }
    if (!reader.at_end()) throw std::runtime_error("trailing bytes in area-animation registry");
    if (archive && archive->frame_count() != totalFrames)
      throw std::runtime_error("area-animation archive index frame count mismatch");

    std::shared_ptr<ProgressivePack> progressive;
#ifdef _WIN32
    if (workerReader && totalRawBytes <= kProgressiveMaxRawBytes && start_progressive_worker()) {
      progressive = std::make_shared<ProgressivePack>();
      progressive->workerReader = std::move(workerReader);
      progressive->log = stats != nullptr;
      progressive->schedule.reserve(totalFrames);
    }
#endif
    std::uint64_t residentRawBytes = 0;
    std::size_t preparedFrames = 0;
    for (std::size_t resourceIndex = 0; resourceIndex < loaded.size(); ++resourceIndex) {
      auto& resource = loaded[resourceIndex];
      std::vector<std::size_t> priorities;
      if (progressive) {
        priorities.assign(resource.frames.size(), std::numeric_limits<std::size_t>::max());
        for (const auto& cycle : resource.cycles) {
          for (const auto* sequence : {&cycle.nativeFrames, &cycle.timelineFrames}) {
            for (std::size_t slot = 0; slot < sequence->size(); ++slot) {
              auto& priority = priorities[(*sequence)[slot]];
              priority = std::min(priority, slot);
            }
          }
        }
      }
      for (std::size_t frameIndex = 0; frameIndex < resource.frames.size(); ++frameIndex) {
        auto& frame = resource.frames[frameIndex];
        const auto ordinal = static_cast<std::uint32_t>(
            resource.cacheBudgetSimulationFrameOffset + frameIndex);
        if (progressive && priorities[frameIndex] != 0) {
          progressive->schedule.push_back({resourceIndex, frameIndex, ordinal, frame.width(),
                                           frame.height(), priorities[frameIndex]});
          continue;
        }
        const auto frameReadStarted = stats ? TelemetryClock::now() : TelemetryClock::time_point{};
        if (archive) {
          frame.replacement.resize(frame.byte_size());
          const bool valid = progressive
              ? archive->read_frame(ordinal, frame.width(), frame.height(), frame.replacement)
              : archive->read(frame.width(), frame.height(), frame.replacement);
          if (!valid)
            throw std::runtime_error("invalid archived area-animation frame: " +
                                     frame_asset_name(resource.displayName, frameIndex,
                                                      resource.variantIndex));
        } else {
          frame.replacement = read_file(
              assetsDirectory /
                  frame_asset_name(resource.displayName, frameIndex, resource.variantIndex),
              frame.byte_size(), stats);
        }
        residentRawBytes += frame.replacement.size();
        ++preparedFrames;
        if (stats) {
          stats->frameReadMilliseconds +=
              elapsed_milliseconds(frameReadStarted, TelemetryClock::now());
          if (!archive) ++stats->frameFiles;
        }
      }
    }
    if (progressive) {
      std::stable_sort(progressive->schedule.begin(), progressive->schedule.end(),
                       [](const FrameRead& left, const FrameRead& right) {
                         return left.priority < right.priority;
                       });
    }

    if (stats) {
      stats->frameBytes = residentRawBytes;
      stats->preparedFrameCount = preparedFrames;
      stats->progressive = static_cast<bool>(progressive);
      if (archive) {
        stats->archiveFrames = true;
        stats->archiveFrameBytes = archive->bytes_read();
        stats->archiveBitmapCapacity = archive->bitmap_capacity();
      }
      stats->processAtCoexistence = core::capture_process_resource_snapshot();
    }
    if (archive && archive->grouped()) {
      LOG_INFO("Area-animation grouped archive: area={}, frames={}, bytes={}",
               area, preparedFrames, archive->bytes_read());
    }
    if (progressive) progressive->demandReader = std::move(archive);
    auto areaName = std::string(area);
    const auto swapStarted = stats ? TelemetryClock::now() : TelemetryClock::time_point{};
    {
      std::lock_guard lock(g_mutex);
      if (stats) {
        stats->outgoingRawBytes = g_residentRawBytes;
        stats->residentRawBytes = residentRawBytes;
        stats->peakRawBytes = g_residentRawBytes + residentRawBytes;
        stats->resourceCount = static_cast<std::uint64_t>(resourceCount);
        stats->timedResourceCount = static_cast<std::uint64_t>(timedResources);
        stats->frameCount = static_cast<std::uint64_t>(totalFrames);
        stats->outgoingTextureNames =
            static_cast<std::uint64_t>(g_textureCache.size());
        stats->outgoingTextureCache = texture_cache_telemetry_snapshot_locked();
        stats->outgoingCacheBudgetSimulation =
            cache_budget_simulation_snapshot_locked();
      }
      g_ready.store(false, std::memory_order_release);
      g_entryCaptureArmed.store(false, std::memory_order_relaxed);
      g_entryCaptureStarted = false;
      ++g_generation;
      g_progressivePack = std::move(progressive);
      g_resources = std::move(loaded);
      g_residentArea = std::move(areaName);
      g_positionMisses.clear();
      // A reload happens while the render context is live, so the outgoing textures are
      // parked for the GL thread rather than abandoned. At first load the cache is empty
      // and this is a no-op.
      retire_texture_cache_locked();
      reset_texture_cache_telemetry_locked();
      reset_cache_budget_simulation_locked();
      g_residentRawBytes = residentRawBytes;
      if (stats) {
        stats->deferredTextureNames =
            static_cast<std::uint64_t>(g_retiredTextureIds.size());
      }
      g_creationFailureLogged = false;
#ifdef _WIN32
      g_textureContext = nullptr;
#endif
      g_ready.store(true, std::memory_order_release);
    }
    if (stats) {
      stats->processAfterSwap = core::capture_process_resource_snapshot();
      const auto finished = TelemetryClock::now();
      stats->swapMilliseconds = elapsed_milliseconds(swapStarted, finished);
      stats->totalMilliseconds = elapsed_milliseconds(totalStarted, finished);
      stats->parseAndAllocateMilliseconds =
          std::max(0.0, stats->totalMilliseconds - stats->registryReadMilliseconds -
                            stats->frameReadMilliseconds - stats->swapMilliseconds);
    }
    LOG_INFO(
             "Prepared area-animation x4 runtime pack v{}: {} BAM, {} timed, {} frames, "
             "{:.2f} MiB raw prepared of {:.2f} MiB",
             version, resourceCount, timedResources, totalFrames,
             static_cast<double>(residentRawBytes) / kMiB,
             static_cast<double>(totalRawBytes) / kMiB);
    return true;
  } catch (const std::exception& error) {
    LOG_WARN("Area-animation x4 runtime pack disabled: {}", error.what());
  } catch (...) {
    LOG_WARN("Area-animation x4 runtime pack disabled by an unknown loading error");
  }
  // prepare() may also be used for a guarded reload. Never leave a previously
  // loaded pack active after a malformed replacement was presented.
  std::lock_guard lock(g_mutex);
  (void)release_locked();
  return false;
}

bool prepare(const std::filesystem::path& assetsDirectory, PackPreparationStats* stats) noexcept {
  std::lock_guard transition(g_transitionMutex);
  return prepare_impl(assetsDirectory, {}, stats);
}

void release() noexcept {
  std::lock_guard transition(g_transitionMutex);
  {
    std::lock_guard lock(g_mutex);
    (void)release_locked();
#ifdef _WIN32
    if (g_progressiveWorker) g_progressiveWorker->stop = true;
#endif
  }
#ifdef _WIN32
  if (g_progressiveWorker) {
    auto& worker = *g_progressiveWorker;
    worker.wake.notify_one();
    const auto joined = worker.thread.join(true);
    if (joined == core::ProcessLifetimeWorker::JoinResult::Joined ||
        joined == core::ProcessLifetimeWorker::JoinResult::NotStarted) {
      (void)worker.thread.release_module_reference();
      delete std::exchange(g_progressiveWorker, nullptr);
    }
  }
#endif
}

bool ready() noexcept { return g_ready.load(std::memory_order_acquire); }

bool resolve_frame(const std::array<char, 8>& resref, int worldX, int worldY, int sequence,
                   int currentFrame, FrameResolution& out) noexcept {
  if (!g_ready.load(std::memory_order_acquire) || sequence < 0 || currentFrame < 0) return false;
  try {
    std::lock_guard lock(g_mutex);
    if (!g_ready.load(std::memory_order_acquire)) return false;

    // Selection order is the contract: a variant bound to this exact occurrence wins, and only
    // when none matches does the unbound variant answer for it. Positions are compared exactly,
    // never within a tolerance — a position is a key here, not a measurement, and an approximate
    // match would silently serve one occurrence the pixels meant for another.
    const auto select = [&](const std::array<char, 8>& name, bool wantBound) -> std::size_t {
      for (std::size_t index = 0; index < g_resources.size(); ++index) {
        const Resource& candidate = g_resources[index];
        if (candidate.resref != name || candidate.positionBound != wantBound) continue;
        if (wantBound && (candidate.worldX != worldX || candidate.worldY != worldY)) continue;
        return index;
      }
      return g_resources.size();
    };

    const bool positionKnown = worldX != kAnyWorldPosition && worldY != kAnyWorldPosition;
    std::size_t resourceIndex = positionKnown ? select(resref, true) : g_resources.size();
    if (resourceIndex == g_resources.size()) resourceIndex = select(resref, false);
    bool legacyCanvas = false;
    if (resourceIndex == g_resources.size() && g_residentArea == "OH7300" &&
        resref == kLegacyNecroRef) {
      resourceIndex = positionKnown ? select(kAreaNecroRef, true) : g_resources.size();
      if (resourceIndex == g_resources.size()) resourceIndex = select(kAreaNecroRef, false);
      legacyCanvas = resourceIndex != g_resources.size();
    }
    if (resourceIndex == g_resources.size()) {
      const bool registeredResref =
          std::any_of(g_resources.begin(), g_resources.end(),
                      [&](const Resource& candidate) { return candidate.resref == resref; });
      const bool alreadyLogged =
          std::any_of(g_positionMisses.begin(), g_positionMisses.end(),
                      [&](const PositionMiss& miss) {
                        return miss.resref == resref && miss.worldX == worldX && miss.worldY == worldY;
                      });
      // A bounded sample makes a bad offset observable without turning RenderBam into a log flood.
      // These values are diagnostic only; matching remains exact and fail-closed.
      if (registeredResref && !alreadyLogged && g_positionMisses.size() < 16) {
        g_positionMisses.push_back({.resref = resref, .worldX = worldX, .worldY = worldY});
        LOG_WARN("Area-animation position miss: resref={}, read=({}, {}), no unbound fallback",
                 resref_name(resref), worldX, worldY);
      }
      return false;
    }

    const Resource& resource = g_resources[resourceIndex];
    if (sequence >= static_cast<int>(resource.cycles.size())) return false;
    const auto& cycle = resource.cycles[static_cast<std::size_t>(sequence)];
    if (currentFrame >= static_cast<int>(cycle.nativeFrames.size())) return false;
    const auto frameIndex = cycle.nativeFrames[static_cast<std::size_t>(currentFrame)];
    if (frameIndex >= resource.frames.size()) return false;
    out = {};
    out.nativeFrame = {resourceIndex, frameIndex, g_generation, legacyCanvas};
    if (resource.playbackMode == PlaybackMode::TimedTimeline) {
      out.timeline = {.enabled = true,
                      .nativeFpsNumerator = resource.nativeFpsNumerator,
                      .nativeFpsDenominator = resource.nativeFpsDenominator,
                      .targetFpsNumerator = resource.targetFpsNumerator,
                      .targetFpsDenominator = resource.targetFpsDenominator,
                      .phaseCount = static_cast<std::uint32_t>(cycle.timelineFrames.size())};
    }
    return true;
  } catch (...) {
  }
  return false;
}

bool resolve_timeline_frame(const FrameResolution& resolution, int sequence,
                            std::uint32_t phase, FrameHandle& out) noexcept {
  if (!g_ready.load(std::memory_order_acquire) || !resolution.timeline.enabled || sequence < 0) {
    return false;
  }
  try {
    std::lock_guard lock(g_mutex);
    if (!g_ready.load(std::memory_order_acquire) ||
        resolution.nativeFrame.generation != g_generation ||
        resolution.nativeFrame.resourceIndex >= g_resources.size()) {
      return false;
    }
    const auto& resource = g_resources[resolution.nativeFrame.resourceIndex];
    if (resource.playbackMode != PlaybackMode::TimedTimeline ||
        sequence >= static_cast<int>(resource.cycles.size())) {
      return false;
    }
    const auto& timeline = resource.cycles[static_cast<std::size_t>(sequence)].timelineFrames;
    if (phase >= timeline.size()) return false;
    const auto frameIndex = timeline[phase];
    if (frameIndex >= resource.frames.size()) return false;
    out = {resolution.nativeFrame.resourceIndex, frameIndex, g_generation,
           resolution.nativeFrame.legacyCanvas};
    return true;
  } catch (...) {
  }
  return false;
}

bool resolve_timeline_subframe(const FrameResolution& resolution, int sequence,
                               std::uint32_t phase, int logicalWidth, int logicalHeight,
                               FrameHandle& out) noexcept {
  if (!g_ready.load(std::memory_order_acquire) || !resolution.timeline.enabled || sequence < 0 ||
      logicalWidth <= 0 || logicalHeight <= 0) {
    return false;
  }
  try {
    std::lock_guard lock(g_mutex);
    if (!g_ready.load(std::memory_order_acquire) ||
        resolution.nativeFrame.generation != g_generation ||
        resolution.nativeFrame.resourceIndex >= g_resources.size()) {
      return false;
    }
    const auto& resource = g_resources[resolution.nativeFrame.resourceIndex];
    if (resource.playbackMode != PlaybackMode::TimedTimeline ||
        sequence >= static_cast<int>(resource.cycles.size())) {
      return false;
    }

    const auto& selectedCycle = resource.cycles[static_cast<std::size_t>(sequence)];
    if (phase >= selectedCycle.timelineFrames.size()) return false;
    const auto selectedFrameIndex = selectedCycle.timelineFrames[phase];
    if (selectedFrameIndex >= resource.frames.size()) return false;
    const auto& selectedFrame = resource.frames[selectedFrameIndex];
    if (resolution.nativeFrame.legacyCanvas) {
      if (!matches_legacy_canvas(selectedFrame, logicalWidth, logicalHeight)) return false;
      out = {resolution.nativeFrame.resourceIndex, selectedFrameIndex, g_generation, true};
      return true;
    }
    if (selectedFrame.logicalWidth == logicalWidth && selectedFrame.logicalHeight == logicalHeight) {
      out = {resolution.nativeFrame.resourceIndex, selectedFrameIndex, g_generation};
      return true;
    }

    FrameHandle match{};
    bool found = false;
    for (std::size_t cycleIndex = 0; cycleIndex < resource.cycles.size(); ++cycleIndex) {
      if (cycleIndex == static_cast<std::size_t>(sequence)) continue;
      const auto& cycle = resource.cycles[cycleIndex];
      if (phase >= cycle.timelineFrames.size()) continue;
      const auto frameIndex = cycle.timelineFrames[phase];
      if (frameIndex >= resource.frames.size()) return false;
      const auto& frame = resource.frames[frameIndex];
      if (frame.logicalWidth != logicalWidth || frame.logicalHeight != logicalHeight) continue;
      if (found) return false;
      match = {resolution.nativeFrame.resourceIndex, frameIndex, g_generation};
      found = true;
    }
    if (!found) return false;
    out = match;
    return true;
  } catch (...) {
  }
  return false;
}

bool resolve_native_subframe(const FrameResolution& resolution, int sequence, int nativeSlot,
                             int logicalWidth, int logicalHeight, FrameHandle& out) noexcept {
  if (!g_ready.load(std::memory_order_acquire) || sequence < 0 || nativeSlot < 0 ||
      logicalWidth <= 0 || logicalHeight <= 0) {
    return false;
  }
  try {
    std::lock_guard lock(g_mutex);
    if (!g_ready.load(std::memory_order_acquire) ||
        resolution.nativeFrame.generation != g_generation ||
        resolution.nativeFrame.resourceIndex >= g_resources.size()) {
      return false;
    }
    const auto& resource = g_resources[resolution.nativeFrame.resourceIndex];
    if (sequence >= static_cast<int>(resource.cycles.size())) return false;

    const auto& selectedCycle = resource.cycles[static_cast<std::size_t>(sequence)];
    if (nativeSlot >= static_cast<int>(selectedCycle.nativeFrames.size())) return false;
    const auto selectedFrameIndex =
        selectedCycle.nativeFrames[static_cast<std::size_t>(nativeSlot)];
    if (selectedFrameIndex >= resource.frames.size()) return false;
    const auto& selectedFrame = resource.frames[selectedFrameIndex];
    // Most BAMs dispatch only their selected cycle. Prefer that exact cycle before looking for
    // a sibling component: several independent cycles may legitimately share the same geometry.
    if (resolution.nativeFrame.legacyCanvas) {
      if (!matches_legacy_canvas(selectedFrame, logicalWidth, logicalHeight)) return false;
      out = {resolution.nativeFrame.resourceIndex, selectedFrameIndex, g_generation, true};
      return true;
    }
    if (selectedFrame.logicalWidth == logicalWidth && selectedFrame.logicalHeight == logicalHeight) {
      out = {resolution.nativeFrame.resourceIndex, selectedFrameIndex, g_generation};
      return true;
    }

    FrameHandle match{};
    bool found = false;
    for (std::size_t cycleIndex = 0; cycleIndex < resource.cycles.size(); ++cycleIndex) {
      if (cycleIndex == static_cast<std::size_t>(sequence)) continue;
      const auto& cycle = resource.cycles[cycleIndex];
      if (nativeSlot >= static_cast<int>(cycle.nativeFrames.size())) continue;
      const auto frameIndex = cycle.nativeFrames[static_cast<std::size_t>(nativeSlot)];
      if (frameIndex >= resource.frames.size()) return false;
      const auto& frame = resource.frames[frameIndex];
      if (frame.logicalWidth != logicalWidth || frame.logicalHeight != logicalHeight) continue;
      if (found) return false;
      match = {resolution.nativeFrame.resourceIndex, frameIndex, g_generation};
      found = true;
    }
    if (!found) return false;
    out = match;
    return true;
  } catch (...) {
  }
  return false;
}

bool has_baked_occurrence_occlusion(FrameHandle handle) noexcept {
  if (!g_ready.load(std::memory_order_acquire)) return false;
  try {
    std::lock_guard lock(g_mutex);
    return g_ready.load(std::memory_order_acquire) &&
           handle.generation == g_generation &&
           handle.resourceIndex < g_resources.size() &&
           handle.frameIndex < g_resources[handle.resourceIndex].frames.size() &&
           g_resources[handle.resourceIndex].positionBound;
  } catch (...) {
  }
  // Unknown metadata must preserve existing pack pixels.
  return true;
}

bool bind_frame_texture(FrameHandle handle, const EngineTextureApi& api,
                        int& previousTextureId, bool enablePerformanceLogging,
                        std::uint64_t frameEpoch) noexcept {
  previousTextureId = 0;
  if (!g_ready.load(std::memory_order_acquire) || !api.DrawGenTexture ||
      !api.DrawBindTexture || !api.DrawDeleteTexture || !api.TexImage ||
      !api.DrawGetRenderer || !api.glTextureState) {
    return false;
  }
  try {
    std::lock_guard lock(g_mutex);
    if (!g_ready.load(std::memory_order_acquire) || handle.generation != g_generation ||
        handle.resourceIndex >= g_resources.size() ||
        handle.frameIndex >= g_resources[handle.resourceIndex].frames.size()) {
      return false;
    }
    auto drawApi = api;
    if (core::area_lighting::enabled(g_resources[handle.resourceIndex].resref)) {
      if (!api.areaLighting || !api.areaLighting->valid) return false;
    } else {
      drawApi.areaLighting = nullptr;
    }
    if (api.DrawGetRenderer() == 1) {
      if (!g_creationFailureLogged) {
        g_creationFailureLogged = true;
        LOG_WARN("Area-animation x4 skipped: active renderer is not OpenGL");
      }
      return false;
    }
#ifdef _WIN32
    const auto context = game::gl::current_context();
    if (!context) return false;
    if (g_textureContext != context) {
      clear_texture_cache_locked(enablePerformanceLogging);
      g_textureContext = context;
      for (auto& resource : g_resources) {
        std::fill(resource.compositionLogged.begin(), resource.compositionLogged.end(), false);
      }
    }
#endif
    previousTextureId = logical_texture_id(api);
    if (previousTextureId <= 0) return false;
    int replacementTexture = 0;
    if (!ensure_texture_locked(handle, drawApi, previousTextureId, replacementTexture,
                               enablePerformanceLogging)) {
      if (!g_creationFailureLogged) {
        g_creationFailureLogged = true;
        LOG_WARN("Area-animation x4 texture creation failed; delegating to original BAM");
      }
      return false;
    }
    api.DrawBindTexture(replacementTexture);
    auto& resource = g_resources[handle.resourceIndex];
    if (resource.resref == kAreaNecroRef && g_residentArea == "OH7300") {
      static std::array<bool, 2> logged{};
      if (!std::exchange(logged[handle.legacyCanvas ? 1 : 0], true)) {
        const auto& frame = resource.frames[handle.frameIndex];
        const auto width = handle.legacyCanvas ? kLegacyCanvasWidth : frame.logicalWidth;
        const auto height = handle.legacyCanvas ? kLegacyCanvasHeight : frame.logicalHeight;
        LOG_INFO("V21 OH7300 fog HD bound: source={} registry=OH73NECR scale=x{} "
                 "logical={}x{} physical={}x{} legacyCanvas={}",
                 handle.legacyCanvas ? "OHHNECR" : "OH73NECR", frame.scale,
                 width, height, width * frame.scale, height * frame.scale, handle.legacyCanvas);
      }
    }
    if (enablePerformanceLogging && g_residentArea == "AR0700" &&
        (resource.visibleSampleCount == 0 ||
         (resource.visibleSampleCount == 1 && resource.firstVisibleFrame != handle.frameIndex))) {
      if (resource.visibleSampleCount == 0) resource.firstVisibleFrame = handle.frameIndex;
      ++resource.visibleSampleCount;
#ifdef _WIN32
      LARGE_INTEGER ticks{};
      QueryPerformanceCounter(&ticks);
      LOG_INFO("Area-animation HD bind: area={}, resref={}, variant={}, sample={}, frame={}, "
               "epoch={}, qpc={}", g_residentArea, resource.displayName, resource.variantIndex,
               resource.visibleSampleCount, handle.frameIndex, frameEpoch, ticks.QuadPart);
      if (!g_entryCaptureStarted) {
        g_entryCaptureStarted = true;
        g_entryPresentCount = 0;
        g_entryCaptureArmed.store(true, std::memory_order_relaxed);
      }
#endif
    }
#ifdef _WIN32
    if (g_progressivePack && g_progressivePack->workerReader && !g_progressivePack->requested) {
      g_progressivePack->requested = true;
      g_progressiveWorker->wake.notify_one();
    }
#endif
    if (!resource.compositionLogged[handle.frameIndex]) {
      resource.compositionLogged[handle.frameIndex] = true;
      const auto& frame = resource.frames[handle.frameIndex];
      LOG_DEBUG("Composing area animation {} frame {:03}: logical {}x{}, physical {}x{}",
                resource.displayName, handle.frameIndex, frame.logicalWidth, frame.logicalHeight,
                frame.logicalWidth * frame.scale, frame.logicalHeight * frame.scale);
    }
    return true;
  } catch (const std::exception& error) {
    LOG_WARN("Area-animation x4 composition failed: {}", error.what());
  } catch (...) {
    LOG_WARN("Area-animation x4 composition failed with an unknown error");
  }
  return false;
}

void record_entry_presentation(std::uint64_t epoch, std::int64_t ticks,
                               std::int64_t frequency) noexcept {
  if (!g_entryCaptureArmed.load(std::memory_order_relaxed) || ticks <= 0 || frequency <= 0)
    return;
  try {
    std::lock_guard lock(g_mutex);
    if (!g_entryCaptureArmed.load(std::memory_order_relaxed)) return;
    if (g_entryPresentCount == 0) g_entryFirstEpoch = epoch;
    g_entryPresentTicks[g_entryPresentCount++] = ticks;
    if (g_entryPresentCount < g_entryPresentTicks.size() &&
        ticks - g_entryPresentTicks[0] < frequency * 3) return;
    g_entryCaptureArmed.store(false, std::memory_order_relaxed);
    std::string intervals;
    for (std::size_t i = 1; i < g_entryPresentCount; ++i) {
      if (!intervals.empty()) intervals += ',';
      intervals += std::to_string(g_entryPresentTicks[i] - g_entryPresentTicks[i - 1]);
    }
    LOG_INFO("Area-animation entry presents: area={}, firstEpoch={}, qpc={}, frequency={}, "
             "intervalTicks=[{}]", g_residentArea, g_entryFirstEpoch, g_entryPresentTicks[0],
             frequency, intervals);
  } catch (...) {
  }
}

void restore_texture(const EngineTextureApi& api, int previousTextureId) noexcept {
  if (api.DrawBindTexture && previousTextureId > 0) api.DrawBindTexture(previousTextureId);
}

TextureCacheTelemetryStats texture_cache_telemetry_snapshot() noexcept {
  try {
    std::lock_guard lock(g_mutex);
    return texture_cache_telemetry_snapshot_locked();
  } catch (...) {
    return {.capacity = kTextureCacheLimit};
  }
}

CacheBudgetSimulationSnapshot cache_budget_simulation_snapshot() noexcept {
  try {
    std::lock_guard lock(g_mutex);
    return cache_budget_simulation_snapshot_locked();
  } catch (...) {
    return {};
  }
}

void forget_engine_textures() noexcept {
  std::lock_guard lock(g_mutex);
  clear_texture_cache_locked();
  // Anything parked for deletion belonged to a context that is going away too.
  drop_retired_textures_locked();
#ifdef _WIN32
  g_textureContext = nullptr;
#endif
  for (auto& resource : g_resources) {
    std::fill(resource.compositionLogged.begin(), resource.compositionLogged.end(), false);
  }
}

bool has_retired_textures() noexcept {
  return g_hasRetiredTextures.load(std::memory_order_acquire);
}

void flush_retired_textures(const EngineTextureApi& api,
                            bool enablePerformanceLogging) noexcept {
  if (!g_hasRetiredTextures.load(std::memory_order_acquire) || !api.DrawDeleteTexture) return;
  try {
    std::lock_guard lock(g_mutex);
    if (g_retiredTextureIds.empty()) {
      drop_retired_textures_locked();
      return;
    }
#ifdef _WIN32
    // Deleting into a different context would target names this pack never owned.
    const auto context = game::gl::current_context();
    if (!context || (g_retiredContext != nullptr && g_retiredContext != context)) {
      drop_retired_textures_locked();
      return;
    }
#endif
    const auto count = g_retiredTextureIds.size();
    for (const int textureId : g_retiredTextureIds) {
      if (textureId > 0) api.DrawDeleteTexture(textureId);
    }
    drop_retired_textures_locked();
    if (enablePerformanceLogging) {
      LOG_INFO("Area-animation GPU retirement telemetry: deletedTextureNames={}", count);
    } else {
      LOG_DEBUG("Area animation x4: released {} engine texture(s) after a pack swap", count);
    }
  } catch (...) {
    // Reclaiming names is best-effort; never let it disturb the render pass.
  }
}

bool configure_area_packs(const std::filesystem::path& assetsDirectory) noexcept {
  std::lock_guard transition(g_transitionMutex);
  try {
    std::error_code error;
    auto root = assetsDirectory / "areas";
    const bool present = std::filesystem::is_directory(root, error) && !error;
    std::lock_guard lock(g_mutex);
    g_perAreaPacks = present;
    g_areaPacksRoot = present ? std::move(root) : std::filesystem::path{};
    g_residentArea.clear();
    if (present) {
      LOG_INFO("Area-animation x4: per-area packs enabled from {}", g_areaPacksRoot.string());
    }
    return present;
  } catch (...) {
    std::lock_guard lock(g_mutex);
    g_perAreaPacks = false;
    g_areaPacksRoot.clear();
    return false;
  }
}

bool per_area_packs_active() noexcept {
  std::lock_guard lock(g_mutex);
  return g_perAreaPacks;
}

bool prepare_for_area(std::string_view areaResref, bool enablePerformanceLogging,
                      bool enableProgressiveAreaAnimation) noexcept {
  std::lock_guard transition(g_transitionMutex);
  std::filesystem::path packDirectory;
  std::string outgoingArea;
  TextureCacheTelemetryStats outgoingTextureCache{};
  CacheBudgetSimulationSnapshot outgoingCacheBudgetSimulation{};
  const auto area = normalised_area_name(areaResref);
  {
    std::lock_guard lock(g_mutex);
    if (!g_perAreaPacks) return false;
    if (area.empty()) {
      LOG_DEBUG("Area-animation x4: unusable area resref; keeping the resident pack");
      return false;
    }
    // Re-entering the same area (or a LoadArea that resolves to it) must not pay for a
    // reload, and must not retire textures that are about to be needed again.
    if (g_ready.load(std::memory_order_acquire) && g_residentArea == area) return true;
    outgoingArea = g_residentArea;
    outgoingTextureCache = texture_cache_telemetry_snapshot_locked();
    outgoingCacheBudgetSimulation = cache_budget_simulation_snapshot_locked();
    packDirectory = g_areaPacksRoot / area;
  }

  std::error_code error;
  if (!std::filesystem::is_directory(packDirectory, error) || error) {
    const auto releaseStarted = enablePerformanceLogging ? TelemetryClock::now()
                                                         : TelemetryClock::time_point{};
    ReleaseSummary releaseSummary{};
    {
      std::lock_guard lock(g_mutex);
      releaseSummary = release_locked();
    }
    if (enablePerformanceLogging) {
      if (!releaseSummary.outgoingArea.empty()) {
        log_texture_cache_telemetry(releaseSummary.outgoingArea, "area-release",
                                    releaseSummary.outgoingTextureCache);
        log_cache_budget_simulation(releaseSummary.outgoingArea, "area-release",
                                    releaseSummary.outgoingCacheBudgetSimulation);
      }
      LOG_INFO(
          "Area-animation pack telemetry: area={}, outcome=native, outgoingRawBytes={}, "
          "residentRawBytes=0, outgoingTextureNames={}, deferredTextureNames={}, "
          "release={:.2f}ms",
          area, releaseSummary.outgoingRawBytes, releaseSummary.outgoingTextureNames,
          releaseSummary.deferredTextureNames,
          elapsed_milliseconds(releaseStarted, TelemetryClock::now()));
    }
    LOG_INFO("Area-animation x4: no pack for area {}; the engine renders its own BAM", area);
    return false;
  }
  PackPreparationStats stats{};
  if (!prepare_impl(packDirectory, packDirectory.parent_path().parent_path() / "area-animation-pack",
                    enablePerformanceLogging ? &stats : nullptr, area,
                    enableProgressiveAreaAnimation && area == "AR0700")) {
    if (enablePerformanceLogging && !outgoingArea.empty()) {
      log_texture_cache_telemetry(outgoingArea, "pack-load-failure", outgoingTextureCache);
      log_cache_budget_simulation(outgoingArea, "pack-load-failure",
                                  outgoingCacheBudgetSimulation);
    }
    LOG_WARN("Area-animation x4: pack for area {} refused; falling back to the engine BAM", area);
    return false;
  }
  if (enablePerformanceLogging) {
    if (!outgoingArea.empty()) {
      log_texture_cache_telemetry(outgoingArea, "pack-swap", stats.outgoingTextureCache);
      log_cache_budget_simulation(outgoingArea, "pack-swap",
                                  stats.outgoingCacheBudgetSimulation);
    }
    LOG_INFO(
        "Area-animation pack telemetry: area={}, outcome=loaded, registryBytes={}, "
        "frameFiles={}, frameBytes={}, outgoingRawBytes={}, residentRawBytes={}, "
        "peakRawBytes={}, resources={}, timedResources={}, frames={}, "
        "outgoingTextureNames={}, deferredTextureNames={}, registryRead={:.2f}ms, "
        "frameRead={:.2f}ms, parseAllocate={:.2f}ms, swap={:.2f}ms, total={:.2f}ms",
        area, stats.registryBytes, stats.frameFiles, stats.frameBytes,
        stats.outgoingRawBytes, stats.residentRawBytes, stats.peakRawBytes,
        stats.resourceCount, stats.timedResourceCount, stats.frameCount,
        stats.outgoingTextureNames, stats.deferredTextureNames,
        stats.registryReadMilliseconds, stats.frameReadMilliseconds,
        stats.parseAndAllocateMilliseconds, stats.swapMilliseconds, stats.totalMilliseconds);
    if (stats.archiveFrames) {
      LOG_INFO("Area-animation archive stream: area={}, frames={}, bytesRead={}, bitmapCapacity={}",
               area, stats.preparedFrameCount, stats.archiveFrameBytes, stats.archiveBitmapCapacity);
      if (area == "AR0700") {
        LOG_INFO("Area-animation loading mode: area={}, progressive={}, seedFrames={}, "
                 "scheduledFrames={}", area, stats.progressive, stats.preparedFrameCount,
                 stats.frameCount - stats.preparedFrameCount);
      }
    } else {
      LOG_INFO("Area-animation frame read phases: area={}, files={}, bytes={}, openSizeSeekMs={:.3f}, "
               "allocateZeroMs={:.3f}, streamReadMs={:.3f}, closeMs={:.3f}, "
               "slowestFrame={}, slowestBytes={}, slowestMs={:.3f}; "
               "phases included in frameRead; streamRead is not physical disk time",
               area, stats.frameFiles, stats.frameBytes, stats.frameOpenMilliseconds,
               stats.frameAllocateMilliseconds, stats.frameStreamReadMilliseconds,
               stats.frameCloseMilliseconds, stats.slowestFrame, stats.slowestFrameBytes,
               stats.slowestFrameMilliseconds);
    }
    log_pack_process_resource_telemetry(area, stats);
  }
  return true;
}
}  // namespace iee::area_animation_x4
