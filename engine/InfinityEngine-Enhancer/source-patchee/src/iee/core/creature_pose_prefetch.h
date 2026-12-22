#pragma once

#include <array>
#include <algorithm>
#include <cstdint>
#include <string_view>

namespace iee::core {

struct CreaturePoseViewport {
  std::int64_t left{}, top{}, right{}, bottom{};

  [[nodiscard]] bool valid() const noexcept {
    return right > left && bottom > top && right - left <= 16384 && bottom - top <= 16384;
  }

  [[nodiscard]] std::int64_t outside_distance(std::int32_t x, std::int32_t y) const noexcept {
    return (std::max)({left - x, x - right, top - y, y - bottom, std::int64_t{0}});
  }

  [[nodiscard]] bool nearby(std::int32_t x, std::int32_t y) const noexcept {
    if (!valid()) return false;
    // Cover a generous world-pixel lead even when the player scrolls quickly.
    const auto margin = std::clamp((std::max)(right - left, bottom - top) / 2,
                                   std::int64_t{256}, std::int64_t{512});
    return outside_distance(x, y) <= margin;
  }
};

// BAM families that the engine uses for movement and standing. Split BAMs
// share the two-letter/digit action suffix; only the final split number and
// east/extra variant may differ (e.g. CHFT1G1, CHFT1G12, CHFT1G17).
inline std::string_view creature_motion_family(std::string_view resref) noexcept {
  constexpr std::array groups{"G1", "G2", "G3", "WK", "SD", "SC", "TW", "GU", "GH"};
  for (const std::string_view group : groups) {
    const auto position = resref.rfind(group);
    if (position == std::string_view::npos) continue;
    auto suffix = resref.substr(position + group.size());
    if (group.front() == 'G' && !suffix.empty() && suffix.front() >= '0' && suffix.front() <= '9') {
      suffix.remove_prefix(1);
    }
    if (suffix.empty() || suffix == "E" || suffix == "X") {
      return resref.substr(0, position + group.size());
    }
  }
  return {};
}

}  // namespace iee::core
