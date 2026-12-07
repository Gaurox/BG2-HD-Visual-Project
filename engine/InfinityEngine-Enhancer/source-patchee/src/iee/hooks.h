#pragma once
#include <optional>

#include "app_context.h"
#include "iee/water_route2_registry.h"

namespace iee::hooks {
// Reserve disabled engine trampolines while the near-image address space is
// still available, before large CPU effect/water payloads are allocated.
bool prepare_core_hooks(AppContext& ctx);
bool install_all(AppContext& ctx);

void uninstall_all() noexcept;

// Disables engine entry-point hooks without uninitializing MinHook. The
// caller must remove other MinHook-backed subsystems, then call
// uninstall_all().
void prepare_for_shutdown() noexcept;

// Render-thread retry point used by the frame boundary. Probe recovery must
// not depend on successful tile decoding or a later RenderTexture call.
void retry_shader_probe_install() noexcept;

// Presentation-boundary publication for the buffered map wide-view burst
// diagnostic. `frame` is the completed frame, before frame_count advances.
void on_frame_boundary(unsigned long long frame,
                       double presentationIntervalMilliseconds) noexcept;

// Render-thread callback after presentation and post-process restoration.
// Experimental page prewarm runs here so no mid-draw binding is disturbed.
void on_post_swap() noexcept;

// Targeted buffered SPIMPFR trace; called only after the real SDL/GDI swap
// returns, with the epoch captured before frame_tick increments it.
void on_effect_swap(unsigned long long epoch, long long ticks, bool success) noexcept;

bool is_active();
[[nodiscard]] std::optional<bool> game_nearest_neighbour_scaling() noexcept;
std::optional<water_route2::Match> route2_water_overlay_match(
    unsigned texture, int width, int height) noexcept;
}  // namespace iee::hooks
