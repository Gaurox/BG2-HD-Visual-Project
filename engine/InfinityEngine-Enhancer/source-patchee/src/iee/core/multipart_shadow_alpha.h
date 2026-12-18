#pragma once

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <span>
#include <vector>

namespace iee::core::multipart_shadow_alpha {
inline constexpr std::uint8_t kTransparent = 0;
inline constexpr std::uint8_t kInteriorShadow = 1;
inline constexpr std::uint8_t kOpaqueMaterial = 2;
inline constexpr std::uint8_t kExteriorShadow = 3;

// Mark every eight-connected shadow component that touches transparency or
// the canvas edge. Only the remaining shadow islands are enclosed by material.
inline bool classify(std::span<std::uint8_t> pixels, int width, int height,
                     std::size_t& interiorCount) {
  interiorCount = 0;
  if (width <= 0 || height <= 0 ||
      width > 2048 || height > 2048 ||
      pixels.size() != static_cast<std::size_t>(width) * height) return false;

  std::vector<std::uint32_t> exterior;
  const auto mark = [&](std::size_t offset) {
    pixels[offset] = kExteriorShadow;
    exterior.push_back(static_cast<std::uint32_t>(offset));
  };
  for (int y = 0; y < height; ++y) {
    for (int x = 0; x < width; ++x) {
      const auto offset = static_cast<std::size_t>(y) * width + x;
      if (pixels[offset] != kInteriorShadow) continue;
      bool touchesExterior = x == 0 || y == 0 || x == width - 1 || y == height - 1;
      for (int dy = -1; dy <= 1 && !touchesExterior; ++dy) {
        for (int dx = -1; dx <= 1; ++dx) {
          const auto neighbor = static_cast<std::size_t>(y + dy) * width + x + dx;
          if (pixels[neighbor] == kTransparent) {
            touchesExterior = true;
            break;
          }
        }
      }
      if (touchesExterior) mark(offset);
    }
  }

  for (std::size_t cursor = 0; cursor < exterior.size(); ++cursor) {
    const int y = static_cast<int>(exterior[cursor] / width);
    const int x = static_cast<int>(exterior[cursor] % width);
    for (int row = (std::max)(0, y - 1); row <= (std::min)(height - 1, y + 1); ++row) {
      for (int col = (std::max)(0, x - 1); col <= (std::min)(width - 1, x + 1); ++col) {
        const auto neighbor = static_cast<std::size_t>(row) * width + col;
        if (pixels[neighbor] == kInteriorShadow) mark(neighbor);
      }
    }
  }
  interiorCount = static_cast<std::size_t>(std::count(pixels.begin(), pixels.end(), kInteriorShadow));
  return true;
}
}  // namespace iee::core::multipart_shadow_alpha
