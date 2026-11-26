#pragma once
#include <filesystem>
#include "iee/core/map_page_prepare_queue.h"

namespace iee { struct AppContext; }
namespace iee::map_page_prepare {
bool configure(const std::filesystem::path& directory,
               core::PvrzExactInflate fastInflate,
               std::uint32_t ar1000MapPriorityHoldSeconds, bool deferredPriority) noexcept;
bool enabled() noexcept;
std::string_view target_area() noexcept;
bool cpu_priority(std::string_view page) noexcept;
void reset() noexcept;
void observe_area(const AppContext& ctx) noexcept;
void observe_presentation(const AppContext& ctx, std::uint64_t frame, bool worldActive,
                          double intervalMs) noexcept;
// Once per generation on render thread, using the signature-validated LRU.
void retire_resident_pages(const void* cacheEntries) noexcept;
core::MapPagePrepareQueue::Claim begin_native_demand(void* resource) noexcept;
core::MapPagePrepareQueue::Claim reserve_ready(std::string_view page) noexcept;
std::uint64_t generation() noexcept;
bool current(std::uint64_t generation) noexcept;
void record(bool consumed, std::uint64_t crcNanoseconds, std::uint64_t copyNanoseconds) noexcept;
void shutdown() noexcept;
}
