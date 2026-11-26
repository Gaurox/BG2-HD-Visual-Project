#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <string_view>

namespace iee::core {

// PerformanceLogs-only accounting for CResPVR::Demand. The engine hook owns
// the total duration while nested GL hooks contribute only the time spent in
// texture-name creation and compressed upload. The remainder is deliberately
// labeled residual: it includes resource lookup/read, zlib/PVR preparation and
// engine bookkeeping, and must not be presented as pure decompression time.
struct PvrDemandNestedTimings {
  std::uint64_t textureGenerationCalls{};
  std::uint64_t textureGenerationNanoseconds{};
  std::uint64_t compressedUploadCalls{};
  std::uint64_t compressedUploadNanoseconds{};
};

// One proactive or render-time Demand. File-open and overlay reads are nested
// inside resource time. The separate process I/O counters include the worker.
struct PvrPreloadTrace {
  bool consumed{}, measured{}, ioMeasured{}, phaseTimersValid{true};
  const char* outcome{"not-called"};
  std::uint64_t demandNs{}, resourceNs{}, fileOpenNs{}, crcNs{}, copyNs{};
  std::uint64_t resourceCalls{}, fileOpenCalls{}, readOperations{}, readBytes{};
  PvrDemandNestedTimings gl{};
  std::uint64_t fileReadNs{}, fileReadCalls{}, fileReadBytes{};
  std::uint64_t nativeInflateNs{}, fastInflateNs{};
  bool priorityCopy{};
};
struct PvrPreloadResidual {
  bool valid{};
  std::uint64_t nanoseconds{};
};
[[nodiscard]] PvrPreloadResidual preload_residual(const PvrPreloadTrace& trace) noexcept;

struct PvrDemandFramePhases {
  std::uint64_t frame{}, measured{}, invalid{}, demandNs{};
  std::uint64_t fileOpenNs{}, fileReadNs{}, fileReadCalls{}, fileReadBytes{}, resourceOtherNs{};
  std::uint64_t nativeInflateNs{}, fastInflateNs{}, crcNs{}, copyNs{}, glNs{}, otherNs{};
  std::uint64_t preparedCopies{}, priorityCopies{};
};

struct PvrDemandPageSample {
  std::array<char, 9> resref{};
  std::uint64_t demandNs{}, inflateNs{}, crcNs{}, copyNs{};
  char path{};
};

inline constexpr std::size_t kPvrDemandPagesPerFrame = 48;
struct PvrDemandFramePages {
  std::uint64_t frame{}, dropped{};
  std::size_t count{};
  std::array<PvrDemandPageSample, kPvrDemandPagesPerFrame> pages{};
};

struct PvrDemandTelemetryStats {
  std::uint64_t calls{};
  std::uint64_t materializations{};
  std::uint64_t ioMeasuredMaterializations{};
  std::uint64_t textureCreations{};
  std::uint64_t readOperations{};
  std::uint64_t readBytes{};
  std::uint64_t demandNanoseconds{};
  std::uint64_t textureGenerationCalls{};
  std::uint64_t textureGenerationNanoseconds{};
  std::uint64_t compressedUploadCalls{};
  std::uint64_t compressedUploadNanoseconds{};
  std::uint64_t residualNanoseconds{};
};

struct PvrDemandFrameDetail {
  std::uint64_t frame{};
  std::array<char, 9> resref{};
  std::uint64_t demandNanoseconds{};
  std::uint64_t textureGenerationNanoseconds{};
  std::uint64_t compressedUploadNanoseconds{};
  std::uint64_t residualNanoseconds{};
  std::uint64_t readBytes{};
  std::int32_t width{};
  std::int32_t height{};
  bool ioMeasured{};

  [[nodiscard]] bool valid() const noexcept {
    return frame != 0 && demandNanoseconds != 0;
  }
};

void reset_pvr_demand_telemetry() noexcept;

// Scope is thread-local so unrelated GL calls on another thread cannot be
// charged to a PVR materialization. Nested scopes fail closed: only the outer
// scope receives the accumulated GL timings.
void begin_pvr_demand_scope() noexcept;
[[nodiscard]] PvrDemandNestedTimings end_pvr_demand_scope() noexcept;
void record_pvr_scope_texture_generation(std::uint64_t calls,
                                         std::uint64_t nanoseconds) noexcept;
void record_pvr_scope_compressed_upload(std::uint64_t nanoseconds) noexcept;

void record_pvr_demand(std::uint64_t frame, std::string_view resref,
                       bool materialized, bool ioMeasured,
                       bool textureCreated, std::int32_t width,
                       std::int32_t height, std::uint64_t demandNanoseconds,
                       std::uint64_t readOperations,
                       std::uint64_t readBytes,
                       const PvrDemandNestedTimings& nested,
                       const PvrPreloadTrace* phases = nullptr) noexcept;

[[nodiscard]] PvrDemandTelemetryStats pvr_demand_telemetry_snapshot() noexcept;
[[nodiscard]] PvrDemandFrameDetail pvr_demand_frame_detail_snapshot(
    std::uint64_t frame) noexcept;
[[nodiscard]] PvrDemandFramePhases pvr_demand_frame_phases_snapshot(
    std::uint64_t frame) noexcept;
[[nodiscard]] PvrDemandFramePages pvr_demand_frame_pages_snapshot(std::uint64_t frame) noexcept;

}  // namespace iee::core
