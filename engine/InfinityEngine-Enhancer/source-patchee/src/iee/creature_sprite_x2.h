#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <filesystem>
#include <limits>
#include <span>
#include <vector>

#include "iee/area_animation_x4_registry.h"

namespace iee::core {
enum class CreatureSpriteFilterMode : std::uint8_t;
}

namespace iee::creature_sprite_x2 {
inline constexpr int kNativeLogicalBorder = 1;
inline constexpr int kMultipartLogicalGutter = 2;
inline constexpr std::size_t kMaximumCompositeLayers = 8;
inline constexpr std::size_t kMaximumMultipartParts = 9;
inline constexpr std::uint16_t kMonsterMultiDragonFirst = 0x1200;
inline constexpr std::uint16_t kMonsterMultiDragonLast = 0x1208;
inline constexpr std::size_t kMonsterMultiDragonCount =
    kMonsterMultiDragonLast - kMonsterMultiDragonFirst + 1;

constexpr bool is_monster_multi_dragon(std::uint32_t animationId) noexcept {
  return animationId >= kMonsterMultiDragonFirst && animationId <= kMonsterMultiDragonLast;
}
inline constexpr std::uint64_t kMaximumX2RegistryBytes =
    128ull * 1024ull * 1024ull;
inline constexpr std::uint64_t kMaximumX4RegistryBytes =
    512ull * 1024ull * 1024ull;
// Compatibility name for the historical/legacy x2 bound.
inline constexpr std::uint64_t kMaximumRegistryBytes = kMaximumX2RegistryBytes;
// A registry-set is intentionally much larger than one process-resident pack:
// each shard retains the 128-resource boundary and uses the scale-specific
// 128-MiB (x2) or 512-MiB (x4) byte bound, while only frame metadata and a
// bounded working set of palette indices stay resident. These limits cover the
// measured complete 0x6110 x4 inventory without permitting an unbounded
// manifest or cache allocation.
inline constexpr std::uint32_t kMaximumRegistrySetShards = 64;
inline constexpr std::uint32_t kMaximumRegistrySetResources = 8192;
inline constexpr std::uint64_t kMaximumRegistrySetFrames = 1'048'576;
inline constexpr std::uint64_t kMaximumRegistrySetBytes =
    8ull * 1024ull * 1024ull * 1024ull;
inline constexpr std::uint64_t kLazyIndexCacheBudgetBytes =
    128ull * 1024ull * 1024ull;
inline constexpr std::uint64_t kCatalogMetadataCacheBudgetBytes =
    128ull * 1024ull * 1024ull;
// Registry V5 stores each lazy frame independently. These values are part of
// the on-disk format, not Windows Compression API algorithm identifiers.
inline constexpr std::uint8_t kRegistryFrameCodecRaw = 0;
inline constexpr std::uint8_t kRegistryFrameCodecXpressHuff = 1;
inline constexpr std::uint32_t kMaximumCatalogDirectoryEntries = 4'194'304;
// The catalog is a bounded, immutable map from animation ids to reusable V3 or
// V5 components. Its limits are deliberately independent from the legacy
// set-V1 limits: a catalog may grow incrementally without flattening every
// animation into one registry-set.
// These counts are parser guards, not memory budgets: frames, index bytes and
// registry bytes are only summed; resident memory is bounded by the three
// 128 MiB LRU caches. Only small per-shard/per-entry bookkeeping scales with
// the counts (sized 2026-12-14 for every creature of the game at 30 fps).
inline constexpr std::uint32_t kMaximumCatalogAnimations = 4'096;
inline constexpr std::uint32_t kMaximumCatalogComponents = 131'072;
inline constexpr std::uint32_t kMaximumCatalogMemberships = 1'048'576;
inline constexpr std::uint32_t kMaximumCatalogShards = 131'072;
inline constexpr std::uint32_t kMaximumCatalogResources = 262'144;
inline constexpr std::uint64_t kMaximumCatalogFrames = 67'108'864;
inline constexpr std::uint64_t kMaximumCatalogRegistryBytes =
    1024ull * 1024ull * 1024ull * 1024ull;

[[nodiscard]] constexpr bool supported_physical_scale(std::uint32_t scale) noexcept {
  return scale == 2 || scale == 4;
}

[[nodiscard]] constexpr std::uint64_t maximum_registry_bytes_for_scale(
    std::uint32_t scale) noexcept {
  return scale == 2 ? kMaximumX2RegistryBytes
                    : (scale == 4 ? kMaximumX4RegistryBytes : 0);
}

// Ordinary CVidCell frames have a transparent logical pixel on every side.
// Layered Monster/Character draws use the union of their BAM centers, not a
// padding allowance on the body. Native MonsterMulti uses the BAM extent
// directly. The owning hook selects the contract explicitly.
enum class FrameTextureLayout : std::uint8_t {
  Bordered,
  Unbordered,
};

[[nodiscard]] constexpr int logical_texture_extent(
    int frameExtent, FrameTextureLayout layout = FrameTextureLayout::Bordered) noexcept {
  return frameExtent + (layout == FrameTextureLayout::Unbordered ? 0 : 2 * kNativeLogicalBorder);
}

[[nodiscard]] constexpr std::int64_t physical_texture_extent(
    int frameExtent, std::uint32_t scale,
    FrameTextureLayout layout = FrameTextureLayout::Bordered) noexcept {
  return static_cast<std::int64_t>(logical_texture_extent(frameExtent, layout)) * scale;
}

[[nodiscard]] constexpr std::int64_t physical_content_offset(
    std::uint32_t scale, FrameTextureLayout layout = FrameTextureLayout::Bordered) noexcept {
  return layout == FrameTextureLayout::Unbordered
             ? 0 : static_cast<std::int64_t>(kNativeLogicalBorder) * scale;
}

[[nodiscard]] constexpr std::int64_t physical_layer_offset(
    int frameCenter, int compositeOrigin, std::uint32_t scale) noexcept {
  return (-static_cast<std::int64_t>(frameCenter) -
          static_cast<std::int64_t>(compositeOrigin) + kNativeLogicalBorder) *
         static_cast<std::int64_t>(scale);
}

struct FrameHandle {
  std::size_t resourceIndex{};
  std::size_t frameIndex{};
  // Resolution scope is part of the handle identity. Components may be shared
  // and distinct animations may legally expose the same resref, so QA and
  // composition diagnostics must never infer this id from the resource alone.
  std::uint16_t animationId{};
  // Catalog metadata is evictable. These fields make a handle fail closed if
  // its owning shard was evicted and later reused between resolve and draw.
  std::uint32_t catalogShardIndex{(std::numeric_limits<std::uint32_t>::max)()};
  std::uint64_t catalogGeneration{};

  [[nodiscard]] constexpr bool operator==(const FrameHandle&) const noexcept = default;
};

using MultipartFrames = std::array<FrameHandle, kMaximumMultipartParts>;

// The same indexed frame/palette can be drawn by distinct native paths and
// observed backing sizes. Those GPU textures must never share a cache entry.
struct FrameTextureCacheKey {
  FrameHandle frame{};
  std::uint64_t paletteFingerprint{};
  FrameTextureLayout layout{FrameTextureLayout::Bordered};
  int logicalWidth{};
  int logicalHeight{};
  core::CreatureSpriteFilterMode filterMode{};

  [[nodiscard]] constexpr bool operator==(const FrameTextureCacheKey&) const noexcept = default;
};

using EngineTextureApi = area_animation_x4::EngineTextureApi;
using NativePixelEncoding = area_animation_x4::NativePixelEncoding;

struct PaletteSnapshot {
  std::array<std::uint32_t, 256> colors{};
  NativePixelEncoding encoding{};
};

struct CompositeLayer {
  FrameHandle frame{};
  PaletteSnapshot palette{};
};

struct FrameGeometry {
  int logicalWidth{};
  int logicalHeight{};
  int centerX{};
  int centerY{};
};

struct CompositeBounds {
  int left{};
  int top{};
  int right{};
  int bottom{};

  [[nodiscard]] constexpr int content_width() const noexcept { return right - left; }
  [[nodiscard]] constexpr int content_height() const noexcept { return bottom - top; }
  [[nodiscard]] constexpr int logical_width() const noexcept {
    return logical_texture_extent(content_width());
  }
  [[nodiscard]] constexpr int logical_height() const noexcept {
    return logical_texture_extent(content_height());
  }
};

// Character and layered Monster BAMs share a world-space origin. Their centers map each
// frame into that coordinate system; the final native composite is their union
// plus CVidCell's one-logical-pixel transparent border.
bool calculate_composite_bounds(const FrameGeometry* frames, std::size_t frameCount,
                                CompositeBounds& out) noexcept;

// Character's native CPU compositor copies every non-zero palette color over
// the previous layer and preserves its alpha for the final GPU draw.
[[nodiscard]] constexpr std::uint32_t overwrite_nontransparent_pixel(
    std::uint32_t destination, std::uint32_t source) noexcept {
  return source != 0 ? source : destination;
}

// Replays Scalepix pixelInterpolate exactly over the engine's packed palette
// colors. RGB and BGR layouts are both safe because the three color bytes are
// blended independently; every supported native format stores alpha in the
// high byte of the host dword.
[[nodiscard]] constexpr std::uint32_t xbr_blend_pixel(
    std::uint32_t destination, std::uint32_t source,
    std::uint8_t blendCode) noexcept {
  constexpr std::array<std::array<std::uint8_t, 2>, 5> kWeights{{
      {{7, 1}}, {{3, 1}}, {{1, 1}}, {{1, 3}}, {{1, 7}},
  }};
  if (blendCode >= kWeights.size()) return destination;
  const auto q1 = kWeights[blendCode][0];
  const auto q2 = kWeights[blendCode][1];
  const auto alphaDestination = static_cast<std::uint8_t>(destination >> 24u);
  const auto alphaSource = static_cast<std::uint8_t>(source >> 24u);
  std::uint32_t result = 0;
  for (unsigned shift = 0; shift < 24; shift += 8) {
    const auto destinationChannel =
        static_cast<std::uint8_t>(destination >> shift);
    const auto sourceChannel = static_cast<std::uint8_t>(source >> shift);
    const auto channel =
        alphaDestination == 0
            ? sourceChannel
            : (alphaSource == 0
                   ? destinationChannel
                   : static_cast<std::uint8_t>(
                         (q2 * sourceChannel + q1 * destinationChannel) /
                         (q1 + q2)));
    result |= static_cast<std::uint32_t>(channel) << shift;
  }
  const auto alpha = static_cast<std::uint8_t>(
      (q2 * alphaSource + q1 * alphaDestination) / (q1 + q2));
  return result | (static_cast<std::uint32_t>(alpha) << 24u);
}

[[nodiscard]] constexpr bool supported_native_pixel_encoding(
    NativePixelEncoding encoding) noexcept {
  constexpr std::uint32_t kRgba = 0x1908;
  constexpr std::uint32_t kBgra = 0x80E1;
  constexpr std::uint32_t kUnsignedByte = 0x1401;
  constexpr std::uint32_t kUnsignedInt8888Rev = 0x8367;
  return (encoding.externalFormat == kRgba && encoding.type == kUnsignedByte) ||
         (encoding.externalFormat == kBgra && encoding.type == kUnsignedByte) ||
         (encoding.externalFormat == kBgra && encoding.type == kUnsignedInt8888Rev);
}

// Prefers the multi-animation xN catalog when present, then the xN
// registry-set, the version-3 monolithic xN registry, and finally the legacy
// x2 registry. A present but invalid higher-priority source fails closed
// without falling through. No game or GL state is touched.
void configure_filter_mode(core::CreatureSpriteFilterMode mode,
                           std::uint16_t animationId = 0) noexcept;
bool prepare(const std::filesystem::path& assetsDirectory) noexcept;
void release() noexcept;
[[nodiscard]] bool ready() noexcept;
// Compatibility surface for legacy single-animation packs. A catalog returns
// its id only when it contains exactly one animation; multi-animation catalogs
// return zero so callers cannot accidentally resolve an ambiguous resref.
[[nodiscard]] std::uint16_t target_animation_id() noexcept;
[[nodiscard]] std::uint32_t loaded_scale() noexcept;
[[nodiscard]] bool contains_animation(std::uint16_t animationId) noexcept;
[[nodiscard]] bool animation_targets_character(std::uint16_t animationId) noexcept;
[[nodiscard]] bool animation_targets_monster(std::uint16_t animationId) noexcept;
[[nodiscard]] bool animation_targets_monster_icewind(
    std::uint16_t animationId) noexcept;
[[nodiscard]] bool animation_targets_monster_quadrant(
    std::uint16_t animationId) noexcept;
[[nodiscard]] bool animation_targets_multi_new(std::uint16_t animationId) noexcept;
[[nodiscard]] bool animation_targets_owner(std::uint16_t animationId, std::uint32_t owner) noexcept;
[[nodiscard]] bool targets_owner(std::uint32_t owner) noexcept;
[[nodiscard]] bool targets_character() noexcept;
[[nodiscard]] bool targets_monster() noexcept;
[[nodiscard]] bool targets_monster_icewind() noexcept;
[[nodiscard]] bool targets_monster_quadrant() noexcept;
[[nodiscard]] bool targets_multi_new() noexcept;
[[nodiscard]] bool contains_resource(std::uint16_t animationId,
                                     const std::array<char, 8>& resref) noexcept;
[[nodiscard]] bool contains_resource(const std::array<char, 8>& resref) noexcept;

// Resolves CVidCell's current cycle slot through the original BAM lookup.
enum class FrameResolveMode : std::uint8_t {
  NonBlocking,
  // Character draws must not alternate native/HD while an authenticated V2
  // shard loads. Wait only for this resource's metadata; payloads stay lazy.
  // Unknown mappings, invalid shards and legacy discovery still fail closed.
  WaitForCharacterMetadata,
  // Authenticated owner-9 Ankheg resources must be ready on their first draw.
  WaitForAnkhegMetadata,
  // Owner-5 dragons/Demogorgon: cold action/direction changes stay HD.
  WaitForMultiNewMetadata,
  WaitForIcewindMetadata,
  // Owner-3 generic Monster: action changes resolve their exact HD metadata.
  WaitForMonsterMetadata,
  // Any authenticated catalog owner: wait for this exact resource only.
  WaitForRegisteredMetadata,
};
// Native CVidCell playback is explicit; Strict remains the default for offline callers.
enum class FramePlaybackMode : std::uint8_t { Strict, Clamp, Loop };
bool resolve_frame(std::uint16_t animationId, const std::array<char, 8>& resref,
                   int sequence, int currentFrame, FrameHandle& out,
                   FrameResolveMode mode = FrameResolveMode::NonBlocking,
                   FramePlaybackMode playback = FramePlaybackMode::Strict,
                   bool interpolated = false) noexcept;
// True when the handle selects a 30 fps intermediate frame of its resource.
bool frame_is_interpolated(const FrameHandle& handle) noexcept;
bool resolve_frame(const std::array<char, 8>& resref, int sequence, int currentFrame,
                   FrameHandle& out) noexcept;

// Materializes a lazy xN frame in the bounded index cache. This is also a
// read-only diagnostic surface for native tests; normal rendering calls it
// implicitly before composing a frame. Any backing registry removal or
// metadata change disables the whole pack so creature rendering falls back
// atomically. Retained handles do not extend source validity: every public
// payload/bind call rechecks the owning file identity before using a cache,
// and each newly read lazy payload must match the SHA-256 captured while its
// fully validated shard was parsed.
bool ensure_frame_payload_available(FrameHandle handle) noexcept;
// Authenticated V7 0x0 stock quadrant declaration: no draw, unchanged cycles.
bool frame_is_native_empty_quadrant(FrameHandle handle) noexcept;
[[nodiscard]] std::uint64_t resident_index_bytes() noexcept;
// Host diagnostics use the same validated lazy payload, LUT, fingerprint and
// CPU compositor as rendering; no game or GL context is needed. The reported
// residency includes both I and F for V6 (I-only for older formats).
bool reconstruct_frame_pixels(FrameHandle handle, const PaletteSnapshot& palette,
                              std::vector<std::uint32_t>& pixels,
                              std::uint64_t& fingerprint) noexcept;
// V9 host diagnostics expose the exact encoded GPU plane, six-texel border.
bool reconstruct_frame_sdf_pixels(FrameHandle handle, const PaletteSnapshot& palette,
                                  std::vector<std::uint32_t>& pixels, std::uint64_t& fingerprint) noexcept;
bool reconstruct_composite_sdf_pixels(const CompositeLayer* layers, std::size_t layerCount,
                                      std::vector<std::uint32_t>& pixels, CompositeBounds& bounds) noexcept;
// Diagnostic routing: V6 uses the Q3m profile even when F is absent.
[[nodiscard]] bool frame_uses_q3m_profile(FrameHandle handle) noexcept;
[[nodiscard]] bool frame_requires_fixed_monster_palette(FrameHandle handle) noexcept;
bool frame_accepts_fixed_monster_palette(FrameHandle handle, std::uint16_t kind,
                                        const std::array<std::uint32_t, 256>& colors,
                                        std::uint32_t entryCount = 256) noexcept;
bool reconstruct_composite_pixels(const CompositeLayer* layers, std::size_t layerCount,
                                  std::vector<std::uint32_t>& pixels,
                                  CompositeBounds& bounds) noexcept;
[[nodiscard]] std::uint64_t composite_rebuild_count() noexcept;
[[nodiscard]] std::uint64_t resident_catalog_metadata_bytes() noexcept;
[[nodiscard]] std::size_t pending_catalog_loads() noexcept;
// Optional startup hint after installing the 0x1200 hook: queue at most eight
// MDR1 shards from a V2 x2 catalog. Uses the existing worker/budgets; no payload
// inflation, GL calls, pinning, or synchronous shard I/O. Returns newly queued work.
[[nodiscard]] std::size_t prefetch_mdr1_metadata() noexcept;
void prefetch_native_pose_metadata(std::uint16_t animationId,
                                   const std::array<char, 8>& resref) noexcept;
// Current body and equipped layers from a native sprite near the live camera.
std::size_t prefetch_nearby_pose_metadata(std::uint16_t animationId,
                                         std::span<const std::array<char, 8>> resrefs) noexcept;
void cancel_automatic_pose_hints() noexcept;
// Monotonic diagnostic used by native tests/QA to prove that cache-hit draws
// do not reopen, stat, or reread catalog/shard files.
[[nodiscard]] std::uint64_t filesystem_access_count() noexcept;
// P1.4 diagnostics. Samples use the renderer's presentation clock.
void configure_pose_performance(bool enabled) noexcept;
void configure_pose_metadata_plan(const std::filesystem::path& path) noexcept;
void on_pose_metadata_area_request(bool isAr0700) noexcept;
void observe_pose_presentation(std::uint64_t epoch, std::int64_t tick,
                               std::int64_t frequency) noexcept;

// Reuses the synchronous CVidPalette::Realize output, reconstructs the upscaled
// frame from its current palette colors, and binds a physical x2/x4 backing
// while retaining the engine's native logical texture descriptor. The default
// keeps the established border; Unbordered is restricted to the x2 0x1200 trial.
bool capture_palette_snapshot(const std::uint32_t* realizedOutput, const EngineTextureApi& api,
                              PaletteSnapshot& out) noexcept;
bool bind_frame_texture(FrameHandle handle, int logicalWidth, int logicalHeight,
                        const PaletteSnapshot& palette, const EngineTextureApi& api,
                        int& previousTextureId,
                        FrameTextureLayout layout = FrameTextureLayout::Bordered,
                        const MultipartFrames* neighbors = nullptr,
                        int* multipartClipInset = nullptr,
                        bool nativeNearestFallback = false,
                        const MultipartFrames* interiorShadowFrames = nullptr) noexcept;
bool bind_composite_texture(const CompositeLayer* layers, std::size_t layerCount,
                            int logicalWidth, int logicalHeight,
                            const EngineTextureApi& api,
                            int& previousTextureId,
                            int& transientTextureId) noexcept;
void restore_texture(const EngineTextureApi& api, int previousTextureId) noexcept;
void finish_composite_texture(const EngineTextureApi& api, int previousTextureId,
                              int transientTextureId) noexcept;

// Drops enhancer-owned cached logical texture ids after hooks are quiesced or
// a WGL context is recreated. Character composite IDs are transient and are
// marked delete-pending immediately after their queued draw.
void forget_engine_textures() noexcept;
}  // namespace iee::creature_sprite_x2
