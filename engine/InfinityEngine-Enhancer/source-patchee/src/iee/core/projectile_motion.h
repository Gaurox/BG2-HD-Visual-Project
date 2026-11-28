#pragma once

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>

namespace iee::core {

struct ProjectilePoint {
  int x{}, y{};
  bool operator==(const ProjectilePoint&) const = default;
};

struct ProjectilePosition {
  int x{}, y{}, z{};
  bool operator==(const ProjectilePosition&) const = default;
};

struct ProjectilePositionObservation {
  std::uintptr_t instance{}, area{};
  std::uint64_t objectIdentity{}, session{}, epoch{};
  std::int64_t ticks{}, frequency{};
  ProjectilePosition native{};
  int nativeStepLimit{};
  bool active{};
  bool canRicochet{};
  bool tracksAttachedPoint{};
  bool continuousRetarget{};
};

struct BeamGeometry {
  ProjectilePoint start{}, end{}, startDelta{}, endDelta{};

  [[nodiscard]] ProjectilePoint segment_delta(ProjectilePoint anchor) const noexcept {
    const double dx = static_cast<double>(end.x) - start.x;
    const double dy = static_cast<double>(end.y) - start.y;
    const double lengthSquared = dx * dx + dy * dy;
    if (lengthSquared == 0) return startDelta;
    const double t = std::clamp(((static_cast<double>(anchor.x) - start.x) * dx +
                                (static_cast<double>(anchor.y) - start.y) * dy) /
                                   lengthSquared, 0.0, 1.0);
    return {static_cast<int>(std::lround(std::lerp(
                static_cast<double>(startDelta.x), static_cast<double>(endDelta.x), t))),
            static_cast<int>(std::lround(std::lerp(
                static_cast<double>(startDelta.y), static_cast<double>(endDelta.y), t)))};
  }
};

// Native beam coordinates in 10-bit fixed point, with Y stretched by 4/3.
inline ProjectilePoint beam_last_anchor(ProjectilePoint origin, ProjectilePoint step,
                                        int lastSegment, int projectedHeight,
                                        int heightDifference) noexcept {
  const auto x = origin.x + static_cast<std::int64_t>(lastSegment) * step.x;
  const auto y = origin.y + static_cast<std::int64_t>(lastSegment) * step.y;
  const int slope = std::clamp(heightDifference, -lastSegment, lastSegment);
  return {static_cast<int>(x >> 10),
          static_cast<int>((y * 3 / 4) >> 10) + projectedHeight - slope};
}

inline bool chain_target_within_step(ProjectilePosition position, ProjectilePoint target,
                                     int speed) noexcept {
  const double dx = static_cast<double>(target.x) - position.x;
  const double dy = static_cast<double>(target.y) - position.y;
  const double reach = static_cast<double>(speed) + 1;
  return speed > 0 && dx * dx + dy * dy <= reach * reach;
}

struct ChainTrailHead {
  std::int32_t active{-1}, pending{-1};
  std::uint64_t readyEpoch{};

  void advance(std::uint64_t epoch) noexcept {
    if (readyEpoch && epoch > readyEpoch) {
      active = pending;
      pending = -1;
      readyEpoch = 0;
    }
  }

  void emit(std::int32_t id, std::uint64_t epoch) noexcept {
    advance(epoch);
    if (active == -1) {
      active = id;
    } else {
      pending = id;
      readyEpoch = 0;
    }
  }
};

// Ricochet and pass-target projectiles use the shared BAM flight path.
inline constexpr std::uint32_t kProjectileRicochetFlag = 1u << 0;
inline constexpr std::uint32_t kProjectileCometFlag = 1u << 13;
inline constexpr std::uint32_t kSpecialProjectilePathFlags =
    (1u << 3) | (1u << 5) | (1u << 7) | (1u << 10) |
    (1u << 12) | (1u << 14) | (1u << 17) | (1u << 18) | (1u << 19) | (1u << 21);

// Render-thread history. Native coordinates are observations, never written.
class ProjectileMotion {
 public:
  ProjectilePosition sample(const ProjectilePositionObservation& observation) noexcept {
    const auto& o = observation;
    if (!o.instance || !o.objectIdentity || o.frequency <= 0 || o.ticks <= 0 || o.nativeStepLimit <= 0)
      return o.native;
    auto slot = std::find_if(tracks_.begin(), tracks_.end(), [&](const Track& track) {
      return track.instance == o.instance && track.area == o.area &&
             track.objectIdentity == o.objectIdentity && track.session == o.session;
    });
    if (slot == tracks_.end()) {
      slot = std::min_element(tracks_.begin(), tracks_.end(), [](const Track& a, const Track& b) {
        return a.epoch < b.epoch;
      });
      reset(*slot, o);
      return o.native;
    }
    auto& track = *slot;
    if (o.epoch == track.epoch) return track.visual;
    if (o.epoch != track.epoch + 1 || o.ticks <= track.lastDraw ||
        o.ticks - track.lastDraw > o.frequency / 8) {
      reset(track, o);
      return o.native;
    }

    const auto drawInterval = o.ticks - track.lastDraw;
    track.epoch = o.epoch;
    track.lastDraw = o.ticks;
    // The native collision handler can clear the flag during the last ricochet.
    track.canRicochet |= o.canRicochet;
    if (!o.active || !track.active) {
      if (o.native != track.to) {
        reset(track, o);
        return o.native;
      }
      track.segmentStart += drawInterval;
      track.active = o.active;
      return track.visual;
    }
    if (o.native != track.to) {
      const auto interval = o.ticks - track.segmentStart;
      const auto dx = static_cast<double>(o.native.x) - track.to.x;
      const auto dy = static_cast<double>(o.native.y) - track.to.y;
      const auto limit = static_cast<double>(o.nativeStepLimit);
      const auto previousDx = static_cast<double>(track.to.x) - track.from.x;
      const auto previousDy = static_cast<double>(track.to.y) - track.from.y;
      if ((!o.tracksAttachedPoint && interval > o.frequency / 8) ||
          dx * dx + dy * dy > limit * limit ||
          (!o.tracksAttachedPoint && !track.canRicochet && dx * previousDx + dy * previousDy < 0)) {
        reset(track, o);
        return o.native;
      }
      // A new target can arrive early when a chain front first becomes visible.
      // Retain the position at that instant to avoid skipping the remainder.
      const auto from = o.continuousRetarget ? interpolate(track, o.ticks) : track.to;
      if (interval >= o.frequency / 23 && interval <= o.frequency / 9)
        track.period = (track.period * 3 + interval) / 4;
      track.from = from;
      track.to = o.native;
      track.segmentStart = o.ticks;
    }
    track.visual = interpolate(track, o.ticks);
    return track.visual;
  }

 private:
  struct Track {
    std::uintptr_t instance{}, area{};
    std::uint64_t objectIdentity{}, session{}, epoch{};
    std::int64_t lastDraw{}, segmentStart{}, period{};
    ProjectilePosition from{}, to{}, visual{};
    bool active{}, canRicochet{};
  };

  static ProjectilePosition interpolate(const Track& track, std::int64_t ticks) noexcept {
    const double alpha = std::clamp(
        static_cast<double>(ticks - track.segmentStart) / track.period, 0.0, 1.0);
    const auto lerp = [alpha](int from, int to) {
      return static_cast<int>(std::lround(std::lerp(static_cast<double>(from),
                                                  static_cast<double>(to), alpha)));
    };
    return {lerp(track.from.x, track.to.x), lerp(track.from.y, track.to.y),
            lerp(track.from.z, track.to.z)};
  }

  static void reset(Track& track, const ProjectilePositionObservation& o) noexcept {
    track = {.instance = o.instance, .area = o.area, .objectIdentity = o.objectIdentity,
             .session = o.session, .epoch = o.epoch,
             .lastDraw = o.ticks, .segmentStart = o.ticks,
             .period = std::max<std::int64_t>(1, o.frequency / 15),
             .from = o.native, .to = o.native, .visual = o.native, .active = o.active,
             .canRicochet = o.canRicochet};
  }

  std::array<Track, 128> tracks_{};
};

}  // namespace iee::core
