#pragma once

#include <array>
#include <cstdint>
#include <filesystem>
#include <set>
#include <string>
#include <string_view>

#include "area_state.h"
#ifdef _WIN32
#include "iee/core/process_lifetime_worker.h"
#endif

namespace iee::bridge {

#ifdef _WIN32
namespace detail {
using ProcessLifetimeWorker = core::ProcessLifetimeWorker;

}  // namespace detail
#endif

// Prepares the optional bridge transitions. Video decoding runs
// on a worker; all OpenGL work remains on the render thread.
bool prepare(const std::filesystem::path& assetDirectory,
             const std::set<std::string>& disabledAreas = {}) noexcept;

// Receives the coherent world transform from the Seam render callback.  The
// caller supplies the area match so this module never displays a stale bridge
// over a newly loaded area.
void publish_view(const area::ViewTransform& view, std::string_view areaResref) noexcept;

// Observes the actual WED tile variant selected by BRIDGE01. A state
// edge starts the matching direction; another edge reverses from the currently
// displayed logical frame.
void observe_rendered_tile(int tileIndex, const game::CResTileSet* tileset) noexcept;
void reset_area() noexcept;

// AR0204 suspends party walking while the transition covers the bridge.
bool blocks_party_movement() noexcept;
bool blocks_vine_movement() noexcept;
bool blocks_ground_click(const game::CGameArea* area) noexcept;

// Native H toggle and scroll-position setter for the AR0204 presentation.
struct RiftFramingApi {
  bool (*isHudHidden)(){};
  void (*setHudHidden)(bool){};
  int (*setViewPosition)(game::CInfinity*, int, int, bool){};
  void (*setZoom)(game::CInfinity*, float){};
  void (*refreshZoom)(game::CInfinity*){};
};

void configure_rift_framing(RiftFramingApi api) noexcept;
void configure_vine_hooks(bool available) noexcept;
bool defer_transition_tiles(const game::CGameArea* area, const game::CTiledObject* object) noexcept;
bool hides_vine_floating_text(const game::CGameArea* area) noexcept;
void prepare_world_overlay(game::CGameArea* renderedArea) noexcept;
bool prepare_vine_before_projection(game::CGameArea* renderedArea) noexcept;
bool draws_with_ground() noexcept;

class WorldVideoFogScope {
 public:
  explicit WorldVideoFogScope(const game::CGameArea* area) noexcept;
  ~WorldVideoFogScope();
  bool active() const noexcept { return first_ != nullptr; }
  WorldVideoFogScope(const WorldVideoFogScope&) = delete;
  WorldVideoFogScope& operator=(const WorldVideoFogScope&) = delete;

 private:
  using Row = std::array<std::uint16_t, 56>;
  std::array<Row, 38> original_{};
  std::uint16_t* first_{};
  int stride_{};
  int width_{};
  int height_{};
};

// AR2806 parasites observe native WED state without delaying the tile update.
void begin_parasite_frame(const game::CGameArea* area) noexcept;
void observe_parasite_tiles(const game::CTiledObject* object) noexcept;
bool parasite_ground_pending() noexcept;
bool parasite_foreground_pending() noexcept;
using ParasiteDistances = std::array<float, 3>;
ParasiteDistances distances_to_parasites(const game::CPoint& position) noexcept;
void render_parasite_ground(const game::CGameArea* area, const ParasiteDistances& partyDistances) noexcept;
void render_parasite_foreground() noexcept;

// Starts an opening playback from the closed endpoint. This remains exported
// and bound to F9 as a diagnostic; normal gameplay follows the rendered door.
bool request() noexcept;

// Called at the end of CGameArea::Render while the engine's scaled map
// framebuffer is still bound. DrawEndScaled resolves the result afterward, so
// the bridge remains part of the map and below every HUD or full-screen menu.
void render_world_overlay(game::CGameArea* renderedArea) noexcept;
bool has_adalon_overlay(const game::CGameArea* renderedArea) noexcept;
bool has_basin_overlay(const game::CGameArea* renderedArea) noexcept;
bool has_ilmater_jet(const game::CGameArea* area) noexcept;
void render_ilmater_jet_ground() noexcept;
bool basin_overlay_pending(const game::CGameArea* area, int cue) noexcept;
bool replaces_basin_waterfall(const game::CGameArea* renderedArea) noexcept;
struct BasinPartyFade {
  float opacity{1.0f};
  std::uint8_t stationaryPartySlots{};
  bool arriving{};
};
BasinPartyFade basin_party_fade(const game::CGameArea* renderedArea) noexcept;
void record_basin_party_position(std::uint8_t slotMask, bool stationary) noexcept;
bool render_basin_ground(game::CGameArea* renderedArea, bool sourceCue) noexcept;
bool has_shipwreck_overlay(const game::CGameArea* renderedArea) noexcept;
bool has_promenade_overlay(const game::CGameArea* area) noexcept;
void render_promenade_ground(game::CGameArea* area, int cue) noexcept;
bool promenade_foreground_pending() noexcept;
void render_promenade_foreground() noexcept;
void render_shipwreck_ground(game::CGameArea* renderedArea) noexcept;
void finish_shipwreck(game::CGameArea* renderedArea) noexcept;
bool shipwreck_foreground_pending() noexcept;
void render_shipwreck_foreground() noexcept;
bool has_kalah_overlay(const game::CGameArea* renderedArea) noexcept;
inline constexpr unsigned kKalahArrivalCameraMs = 850;
game::CPoint project_kalah_arrival(game::CPoint point) noexcept;
void render_kalah_ground() noexcept;
// Returns whether Adalon's native sprite should be hidden in this render pass.
bool render_adalon_ground(bool cued) noexcept;

void shutdown() noexcept;
void publish_sfx_volume(unsigned volume) noexcept;

}  // namespace iee::bridge
