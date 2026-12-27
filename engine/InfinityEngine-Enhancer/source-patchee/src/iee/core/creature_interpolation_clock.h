#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>

namespace iee::core {

struct CreatureInterpolationStamp {
  std::uint64_t epoch{};
  std::int64_t ticks{};
};

// Time between confirmed native changes. A stop or a loading gap is not a
// movement interval and must not slow down the first step after it.
inline std::int64_t creature_slow_interval(std::int64_t elapsed, std::int64_t frequency) noexcept {
  const auto nativeInterval = std::max<std::int64_t>(1, frequency / 15);
  return elapsed >= nativeInterval && elapsed <= frequency / 4 ? elapsed : nativeInterval;
}

struct CreatureConfirmedMotion {
  int targetX{};
  int targetY{};
  double startX{};
  double startY{};
  std::int64_t started{};
  std::int64_t duration{};

  void reset(int x, int y, std::int64_t now) noexcept {
    *this = {x, y, static_cast<double>(x), static_cast<double>(y), now, 0};
  }

  [[nodiscard]] bool pending(std::int64_t now) const noexcept {
    return now - started < duration;
  }

  void confirm(int x, int y, std::int64_t now, std::int64_t frequency, bool useMeasuredInterval) noexcept {
    if (x == targetX && y == targetY) return;
    if (std::abs(static_cast<std::int64_t>(x) - targetX) > 24 ||
        std::abs(static_cast<std::int64_t>(y) - targetY) > 24) {
      reset(x, y, now);
      return;
    }
    // Retarget from the current visual point even if the previous step is
    // still in flight. The new native point is a destination, never a guess.
    const auto progress = fraction(now);
    startX = std::lerp(startX, static_cast<double>(targetX), progress);
    startY = std::lerp(startY, static_cast<double>(targetY), progress);
    targetX = x;
    targetY = y;
    duration = useMeasuredInterval ? creature_slow_interval(now - started, frequency)
                                   : std::max<std::int64_t>(1, frequency / 30);
    started = now;
  }

  [[nodiscard]] double fraction(std::int64_t now) const noexcept {
    return duration > 0 ? std::clamp(static_cast<double>(now - started) / duration, 0.0, 1.0)
                        : 1.0;
  }

  [[nodiscard]] int offset_x(std::int64_t now) const noexcept {
    return static_cast<int>(std::lround((startX - targetX) * (1.0 - fraction(now))));
  }

  [[nodiscard]] int offset_y(std::int64_t now) const noexcept {
    return static_cast<int>(std::lround((startY - targetY) * (1.0 - fraction(now))));
  }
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
  unsigned phase_since(CreatureInterpolationStamp start, bool shortAttackStart = false) const noexcept {
    if (frequency_ <= 0 || current_.ticks <= 0 || start.ticks <= 0 ||
        current_.epoch <= start.epoch || current_.ticks < start.ticks) {
      return 0;
    }
    const auto phase = (static_cast<double>(current_.ticks - start.ticks) + halfIntervalTicks_) *
                       30.0 / static_cast<double>(frequency_);
    // At attack entry the native slot can last only one 30 Hz tick. Select
    // its existing midpoint after half a tick, without advancing on the
    // presentation that first displayed the native pose.
    if (shortAttackStart && phase >= 0.5 && phase < 1.0) return 1;
    return phase >= 3.0 ? 3u : static_cast<unsigned>(phase);
  }

 private:
  CreatureInterpolationStamp current_{};
  std::int64_t frequency_{};
  double halfIntervalTicks_{};
};

}  // namespace iee::core
