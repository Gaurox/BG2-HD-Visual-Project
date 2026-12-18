#include "iee/core/multipart_shadow_alpha.h"

#include <algorithm>
#include <cstdint>
#include <cstring>
#include <vector>

namespace shadow = iee::core::multipart_shadow_alpha;

struct AuditCounts {
  std::uint32_t shadowPixels{};
  std::uint32_t interiorPixels{};
  std::uint32_t components{};
  std::uint32_t largestComponent{};
};

// Use the runtime v12 classification verbatim. Return the optional binary
// interior mask so spatial groups can attribute corrections to their parts.
extern "C" __declspec(dllexport) int audit_indices(
    const std::uint8_t* source, int width, int height,
    AuditCounts* counts, std::uint8_t* interiorMask) noexcept {
  *counts = {};
  if (width <= 0 || height <= 0) return 1;
  const auto size = static_cast<std::size_t>(width) * height;
  if (width > 2048 || height > 2048) return 0;
  if (interiorMask) std::memset(interiorMask, 0, size);
  if (!std::memchr(source, 1, size)) return 1;
  try {
    thread_local std::vector<std::uint8_t> classes;
    classes.resize(size);
    for (std::size_t i = 0; i < size; ++i) {
      classes[i] = (std::min)(source[i], std::uint8_t{2});
      counts->shadowPixels += classes[i] == 1;
    }
    std::size_t interior = 0;
    if (!shadow::classify(classes, width, height, interior)) return 0;
    counts->interiorPixels = static_cast<std::uint32_t>(interior);
    if (!interior) return 1;
    thread_local std::vector<std::uint32_t> queue;
    for (std::size_t i = 0; i < size; ++i) {
      if (classes[i] != shadow::kInteriorShadow) continue;
      queue.clear();
      queue.push_back(static_cast<std::uint32_t>(i));
      classes[i] = shadow::kOpaqueMaterial;
      if (interiorMask) interiorMask[i] = 1;
      for (std::size_t cursor = 0; cursor < queue.size(); ++cursor) {
        const int x = static_cast<int>(queue[cursor] % width);
        const int y = static_cast<int>(queue[cursor] / width);
        for (int row = (std::max)(0, y - 1); row <= (std::min)(height - 1, y + 1); ++row) {
          for (int col = (std::max)(0, x - 1); col <= (std::min)(width - 1, x + 1); ++col) {
            const auto next = static_cast<std::size_t>(row) * width + col;
            if (classes[next] != shadow::kInteriorShadow) continue;
            classes[next] = shadow::kOpaqueMaterial;
            if (interiorMask) interiorMask[next] = 1;
            queue.push_back(static_cast<std::uint32_t>(next));
          }
        }
      }
      ++counts->components;
      counts->largestComponent = (std::max)(counts->largestComponent,
                                            static_cast<std::uint32_t>(queue.size()));
    }
    return 1;
  } catch (...) {
    return 0;
  }
}

// Decode BG2 native BAM V1 transparent-index RLE. The final transparent run
// is truncated to the declared frame size, matching palette_oracle.py.
extern "C" __declspec(dllexport) int decode_bam_indices(
    const std::uint8_t* bam, std::size_t bamSize, std::uint32_t tagged,
    int width, int height, std::uint8_t transparent, std::uint8_t* out) noexcept {
  const std::size_t size = static_cast<std::size_t>(width) * height;
  std::size_t offset = tagged & 0x7fffffffu;
  if (offset > bamSize) return 0;
  if (tagged & 0x80000000u) {
    if (size > bamSize - offset) return 0;
    std::memcpy(out, bam + offset, size);
    return 1;
  }
  std::size_t cursor = 0;
  while (cursor < size) {
    if (offset >= bamSize) return 0;
    const auto index = bam[offset++];
    if (index != transparent) {
      out[cursor++] = index;
      continue;
    }
    if (offset >= bamSize) return 0;
    const auto run = (std::min)(static_cast<std::size_t>(bam[offset++]) + 1, size - cursor);
    std::memset(out + cursor, transparent, run);
    cursor += run;
  }
  return 1;
}
