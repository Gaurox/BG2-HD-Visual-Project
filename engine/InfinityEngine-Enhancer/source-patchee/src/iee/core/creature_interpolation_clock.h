#pragma once

#include <algorithm>
#include <cstdint>

namespace iee::core {

struct CreatureInterpolationStamp {
  std::uint64_t epoch{};
  std::int64_t ticks{};
};

// The pose tables and world movement use 30 Hz visual phases regardless of the
// number of presentations. Sample once per presentation so all actor layers
// select their phase together, even across a phase boundary during rendering.
class CreatureInterpolationClock {
 public:
  bool needs_sample(std::uint64_t epoch) const noexcept {
    return epoch != current_.epoch || current_.ticks <= 0;
  }

  void sample(std::uint64_t epoch, std::int64_t ticks, std::int64_t frequency) noexcept {
    if (!needs_sample(epoch)) return;
    halfIntervalTicks_ = 0.0;
    if (frequency > 0 && frequency == frequency_ && current_.ticks > 0 &&
        ticks > current_.ticks && epoch > current_.epoch) {
      // Round a 30 Hz boundary to the nearest available presentation. Cap the
      // tolerance so a slow frame or loading stall cannot advance the phase.
      const auto interval = static_cast<double>(ticks - current_.ticks) /
                            static_cast<double>(epoch - current_.epoch);
      halfIntervalTicks_ = std::min(interval * 0.5, static_cast<double>(frequency) / 60.0);
    }
    current_ = {epoch, ticks};
    frequency_ = frequency;
  }

  CreatureInterpolationStamp stamp() const noexcept { return current_; }

  // 0 = source, 1 = midpoint (pose and half-step), 2 = late midpoint pose,
  // 3 = expired hold. Returning the source on expiry retains native long holds.
  unsigned phase_since(CreatureInterpolationStamp start) const noexcept {
    if (frequency_ <= 0 || current_.ticks <= 0 || start.ticks <= 0 ||
        current_.epoch <= start.epoch || current_.ticks < start.ticks) {
      return 0;
    }
    const auto phase = (static_cast<double>(current_.ticks - start.ticks) + halfIntervalTicks_) *
                       30.0 / static_cast<double>(frequency_);
    return phase >= 3.0 ? 3u : static_cast<unsigned>(phase);
  }

 private:
  CreatureInterpolationStamp current_{};
  std::int64_t frequency_{};
  double halfIntervalTicks_{};
};

}  // namespace iee::core
