#include "hooks.h"

#include <intrin.h>
#include <windows.h>
#include <zlib.h>

#include <algorithm>
#include <array>
#include <atomic>
#include <chrono>
#include <cstdio>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <exception>
#include <filesystem>
#include <iomanip>
#include <limits>
#include <map>
#include <optional>
#include <set>
#include <sstream>
#include <stdexcept>
#include <string>
#include <string_view>
#include <unordered_map>
#include <utility>
#include <vector>

#include "iee/am0205e_animation_x4_test.h"
#include "iee/biglogo_ui_upscale.h"
#include "iee/bridge_transition.h"
#include "iee/creature_sprite_filter.h"
#include "iee/creature_sprite_x2.h"
#include "iee/area_animation_clock_diagnostics.h"
#include "iee/area_animation_x4_registry.h"
#include "iee/effect_animation_x4_registry.h"
#include "iee/item_icon_x2.h"
#include "iee/ground_icon_x2.h"
#include "iee/item_description_x4.h"
#include "iee/paperdoll_q3m.h"
#include "iee/game/opengl_types.h"
#include "app_context.h"
#include "area_state.h"
#include "iee/core/hooking.h"
#include "iee/core/area_animation_timeline.h"
#include "iee/core/creature_interpolation_clock.h"
#include "iee/core/creature_pose_prefetch.h"
#include "iee/core/effect_playback_profile.h"
#include "iee/core/effect_surface_owner.h"
#include "iee/core/effect_smoke_palette.h"
#include "iee/core/effect_secondary_scope.h"
#include "iee/core/effect_texture_alias.h"
#include "iee/core/effect_native_underlay.h"
#include "iee/core/effect_presentation_trace.h"
#include "iee/core/projectile_motion.h"
#include "iee/core/config.h"
#include "iee/core/logger.h"
#include "iee/core/map_texture_telemetry.h"
#include "iee/core/map_view_burst_telemetry.h"
#include "iee/core/native_occlusion_probe.h"
#include "iee/core/bdforcew_visual_placement.h"
#include "iee/core/area_occlusion_smoothing.h"
#include "iee/core/planar_sphinct_world_masks.h"
#include "iee/core/pattern_scanner.h"
#include "iee/core/performance_samples.h"
#include "iee/core/process_resource_telemetry.h"
#include "iee/core/pvr_demand_telemetry.h"
#ifdef IEE_ENABLE_PVR_LIBDEFLATE
#include "iee/core/pvr_fast_inflate.h"
#endif
#include "iee/features/tile_render.h"
#include "iee/frame_hook.h"
#include "iee/game/active_area_runtime.h"
#include "iee/game/area_redraw_runtime.h"
#include "iee/game/game_types.h"
#include "iee/game/renderer.h"
#include "iee/game/resref_runtime.h"
#include "iee/game/runtime_types_x64.h"
#include "iee/map_page_prewarm.h"
#include "iee/map_page_prepare.h"
#include "iee/map_page_preload.h"
#include "iee/map_terrain.h"
#include "iee/native_occlusion_bridge.h"
#include "iee/shader_probe.h"
#include "iee/shader_suite.h"

namespace iee::hooks {
using LoadAreaFn = void* (*)(void*, void*, unsigned char, unsigned char, unsigned char);
using RenderTextureFn = void (*)(void*, int, void*, int, int, unsigned long);
using DrawColorToneFn = void (*)(int);
using GameStaticRenderBamFn = void (*)(void*, void*, void*);
// CProjectileBAM::Render uses RCX=this, RDX=draw flags and R8=render context
// on the manifested BG2EE 2.7.3 image. Keeping both non-this registers in the
// type preserves the native call ABI when the scoped original is invoked.
using ProjectileBamRenderFn = void (*)(void*, std::uintptr_t, void*);
// CVEFVidCell::Render uses RCX=this, RDX=CGameArea*, R8=CVidMode*.
using VvcVidCellRenderFn = void (*)(void*, void*, void*);
namespace {
thread_local unsigned g_circusVeilOpacity{255};

class CircusVeilPositionScope {
 public:
  CircusVeilPositionScope(void* cell, const void* area) noexcept;
  ~CircusVeilPositionScope() {
    g_circusVeilOpacity = previousOpacity_;
    if (frame_) std::memcpy(frame_, &originalFrame_, sizeof(originalFrame_));
    if (position_) std::memcpy(position_, &original_, sizeof(original_));
  }
  bool visible() const noexcept { return visible_; }
  CircusVeilPositionScope(const CircusVeilPositionScope&) = delete;
  CircusVeilPositionScope& operator=(const CircusVeilPositionScope&) = delete;

 private:
  unsigned previousOpacity_{std::exchange(g_circusVeilOpacity, 255u)};
  std::byte* position_{};
  game::CPoint original_{};
  std::byte* frame_{};
  std::int16_t originalFrame_{};
  bool visible_{true};
};
}  // namespace
// CInfinity::FXRender receives the prepared FX surface after projectile BAM
// or VVC composition. Scoping this call keeps the replacement away from the
// earlier clipping-polygons draw, which has no CVidCell identity left at
// RenderTexture.
using ProjectileFxRenderFn = int (*)(void*, void*, int, int, int, int, int);
using ProjectileFxPrepFn = int (*)(void*, void*, int, const core::ProjectilePoint*, void*);
using ProjectileLitFxPrepFn = int (*)(void*, void*, const core::ProjectilePoint*, void*, void*,
                                      std::uint32_t, std::uint32_t, int);
using EffectFxLockFn = int (*)(void*, void*, int);
using EffectFxRenderBamFn = int (*)(void*, void*, int, int, int, int);
using GroundFxClippedFn = int (*)(void*, void*, int, int, int, int, int, void*);
using EffectCellConstructFn = void* (*)(void*, std::uint64_t);
using EffectCellDestructFn = void (*)(void*);
using EffectVvcConfigureFn = std::uintptr_t (*)(void*, void*);
using EffectVvcSequenceFn = std::uintptr_t (*)(void*, int);
using EffectDestroyGameFn = void (*)(void*, unsigned char, unsigned char);
using EffectDeleteContextFn = BOOL (WINAPI*)(HGLRC);
using VidCellRenderTextureFn = void (*)(int, int, void*, std::uint64_t, void*, std::uint32_t);
using MultipartTextureQuadFn = void (*)(int, int, const std::int32_t*, const std::int32_t*,
                                         const std::int32_t*, const std::int32_t*, std::uint32_t);
using ItemVidCellRenderFn = int (*)(void*, std::uintptr_t, std::uintptr_t, std::uintptr_t,
                                    std::uintptr_t, std::uintptr_t, std::uintptr_t,
                                    std::uintptr_t, std::uintptr_t);
using ItemVidCellCommonRenderTextureFn = void (*)(int, int, void*, std::uint64_t, void*, void*,
                                                  std::uint32_t);
using InfinityFxRenderClippingPolysFn = int (*)(void*, int, int, int, void*, void*,
                                                std::uint8_t, std::uint32_t);
using VidPaletteRealizeFn = void (*)(void*, std::uint32_t*, std::uint32_t, void*, std::uint32_t,
                                    std::uint32_t);
using MonsterIcewindRenderFn = void (*)(void*, std::uintptr_t, std::uintptr_t,
                                        std::uintptr_t, std::uintptr_t, std::uintptr_t,
                                        std::uintptr_t, std::uintptr_t, std::uintptr_t,
                                        std::uintptr_t, std::uintptr_t, std::uintptr_t,
                                        std::uintptr_t, std::uintptr_t);
using MonsterRenderFn = MonsterIcewindRenderFn;
using CharacterRenderFn = MonsterIcewindRenderFn;
using MonsterQuadrantRenderFn = MonsterIcewindRenderFn;
using MultiNewRenderFn = MonsterIcewindRenderFn;
using MonsterMultiRenderFn = MonsterIcewindRenderFn;
using GameAreaRenderFn = void (*)(void*, void*);
using GameAreaRenderZoomedFn = void (*)(game::CGameArea*);
using InfinityRenderFn = int (*)(game::CInfinity*, void*, unsigned);
using InfinityRenderGroundShadowsFn = void (*)(game::CInfinity*, void*, game::CVisibilityMap*);
using TiledObjectCheckStateFn = void (*)(game::CTiledObject*, game::CInfinity*);
using FloatingTextRenderFn = void (*)(void*, game::CGameArea*, void*);
using GroundClickFn = void (*)(game::CGameArea*, const game::CPoint*);
using SpriteWalkUpdateFn = void (*)(game::CGameSprite*);
using SpriteSetSequenceFn = void (*)(game::CGameSprite*, std::uint16_t);
using DrawFlushGlFn = void (*)();
using CResPvrDemandFn = void* (*)(void*);
using CResPvrUncompressFn = int (*)(void*, std::uint32_t*, const void*, std::uint32_t);
using CResPvrReleaseFn = void (*)(void*);
using CResFileOpenFn = int (*)(void*, const void*, std::uint32_t, void*);
using CResFileReadFn = std::uint32_t (*)(void*, void*, std::uint32_t);

// Hook management - initialize MinHook
// Intentionally explicit lifetime: a static smart-pointer destructor would
// call MinHook from the Windows loader lock if the loader skipped ShutdownBindings.
static core::HookInit* g_hookInit = nullptr;
static std::atomic<bool> g_tileHooksReady{false};
static std::atomic<std::uint64_t> g_mapRedrawGeneration{1};
static core::Hook<LoadAreaFn> g_loadAreaHook;
static core::Hook<RenderTextureFn> g_renderTextureHook;
static core::Hook<DrawColorToneFn> g_drawColorToneHook;
static core::Hook<GameStaticRenderBamFn> g_gameStaticRenderBamHook;
static core::Hook<ProjectileBamRenderFn> g_projectileBamRenderHook;
static std::array<core::Hook<ProjectileBamRenderFn>, 2> g_beamRenderHooks;
using BeamGroundOffsetFn = int (*)(void*, const core::ProjectilePoint*, std::uint8_t);
static BeamGroundOffsetFn g_beamGroundOffset{};
struct ProjectileSurfaceCalls {
  std::uintptr_t prepReturn{}, clipReturn{}, renderReturn{};
};
static std::array<ProjectileSurfaceCalls, 2> g_beamRenderContracts;
using ChainTrailEmitFn = std::int32_t (*)(void*, void*, const core::ProjectilePoint*, std::int32_t,
                                          const core::ProjectilePoint*, int, int, int);
using ChainObjectLookupFn = std::uint8_t (*)(std::int32_t, void**);
static core::Hook<ChainTrailEmitFn> g_chainTrailEmitHook;
static ChainObjectLookupFn g_chainObjectLookup{};
static ChainObjectLookupFn g_parasiteObjectLookup{};
static std::uintptr_t g_chainTrailEmitReturn{};
static ProjectileSurfaceCalls g_chainSurfaceCalls;
static core::Hook<ProjectileBamRenderFn> g_skyStrikeTraceRenderHook;
static std::uintptr_t g_skyStrikeTraceFxReturn{};
static core::Hook<VvcVidCellRenderFn> g_vvcVidCellRenderHook;
static core::Hook<ProjectileFxRenderFn> g_projectileFxRenderHook;
static core::Hook<ProjectileFxPrepFn> g_projectileFxPrepHook;
static core::Hook<ProjectileLitFxPrepFn> g_projectileLitFxPrepHook;
struct ProjectileMotionContract {
  std::uintptr_t bamVtable{}, areaVtable{}, multiVtable{}, cowVtable{};
  std::uintptr_t prepReturn{}, clipReturn{}, renderReturn{}, litPrepReturn{}, haloRenderReturn{};
};
static ProjectileMotionContract g_projectileMotionContract;
static core::Hook<EffectFxLockFn> g_effectFxLockHook;
static core::Hook<EffectFxRenderBamFn> g_effectFxRenderBamHook;
static core::Hook<GroundFxClippedFn> g_groundFxClippedHook;
static std::uintptr_t g_groundFxRenderReturn{}, g_groundFxClippedReturn{};
static void remove_effect_surface_hooks() noexcept {
  (void)g_chainTrailEmitHook.remove();
  g_chainObjectLookup = nullptr;
  g_chainTrailEmitReturn = 0;
  g_chainSurfaceCalls = {};
  for (auto& hook : g_beamRenderHooks) (void)hook.remove();
  g_beamGroundOffset = nullptr;
  g_beamRenderContracts = {};
  (void)g_skyStrikeTraceRenderHook.remove();
  g_skyStrikeTraceFxReturn = 0;
  (void)g_projectileLitFxPrepHook.remove();
  (void)g_projectileFxPrepHook.remove();
  g_projectileMotionContract = {};
  (void)g_groundFxClippedHook.remove();
  g_groundFxRenderReturn = g_groundFxClippedReturn = 0;
  (void)g_effectFxRenderBamHook.remove();
  (void)g_effectFxLockHook.remove();
}
static core::Hook<EffectCellConstructFn> g_effectCellConstructHook;
static core::Hook<EffectCellDestructFn> g_effectCellDestructHook;
static core::Hook<EffectVvcConfigureFn> g_effectVvcConfigureHook;
static core::Hook<EffectVvcSequenceFn> g_effectVvcSequenceHook;
static core::Hook<EffectDestroyGameFn> g_effectDestroyGameHook;
static core::Hook<EffectDeleteContextFn> g_effectDeleteContextHook;
static bool g_effectStreamHooksPrepared{};
static void remove_effect_stream_hooks() noexcept {
  (void)g_effectCellConstructHook.remove(); (void)g_effectCellDestructHook.remove();
  (void)g_effectVvcConfigureHook.remove(); (void)g_effectVvcSequenceHook.remove();
  (void)g_effectDestroyGameHook.remove(); (void)g_effectDeleteContextHook.remove();
  g_effectStreamHooksPrepared = false;
}
static core::Hook<VidCellRenderTextureFn> g_vidCellRenderTextureHook;
static core::Hook<MultipartTextureQuadFn> g_multipartTextureQuadHook;
static std::uintptr_t g_multipartTextureQuadReturn{};
static core::Hook<ItemVidCellRenderFn> g_itemVidCellRenderHook;
static core::Hook<ItemVidCellCommonRenderTextureFn> g_itemVidCellCommonRenderTextureHook;
static core::Hook<InfinityFxRenderClippingPolysFn> g_infinityFxRenderClippingPolysHook;
static core::Hook<VidPaletteRealizeFn> g_vidPaletteRealizeHook;
static core::Hook<MonsterRenderFn> g_monsterRenderHook;
static core::Hook<MonsterIcewindRenderFn> g_monsterIcewindRenderHook;
static core::Hook<CharacterRenderFn> g_characterRenderHook;
static core::Hook<MonsterQuadrantRenderFn> g_monsterQuadrantRenderHook;
static core::Hook<MultiNewRenderFn> g_multiNewRenderHook;
static core::Hook<MonsterMultiRenderFn> g_monsterMultiRenderHook;
static std::array<core::Hook<MonsterRenderFn>, 10> g_additionalCreatureHooks;
static std::array<bool, 10> g_additionalCreatureEnabled{};
static core::Hook<GameAreaRenderFn> g_gameAreaRenderHook;
using AreaMapRectangleFn = int (*)(void*, const game::CRect*, const game::CRect*, std::uint32_t);
static core::Hook<AreaMapRectangleFn> g_areaMapRectangleHook;
static std::uintptr_t g_areaMapRectangleReturn{};
struct DeferredAreaMapRectangle {
  void* vidMode{};
  game::CRect rectangle{}, clip{};
  std::uint32_t color{};
  bool pending{};
};
static thread_local DeferredAreaMapRectangle* g_deferredAreaMapRectangle{};
static core::Hook<GameAreaRenderZoomedFn> g_vineRenderZoomedHook;
static core::Hook<InfinityRenderFn> g_infinityGroundRenderHook;
static core::Hook<InfinityRenderGroundShadowsFn> g_infinityGroundShadowsHook;
using AdalonSpriteRenderFn = void (*)(game::CGameSprite*, game::CGameArea*, void*);
static core::Hook<AdalonSpriteRenderFn> g_adalonSpriteRenderHook;
using SelectionMarkerFn = void (*)(void*, void*, const game::CGameSprite*);
using SelectionMarkerDrawFn = void (*)(void*, void*, const void*, const game::CPoint*, int, int);
static core::Hook<SelectionMarkerFn> g_selectionMarkerHook;
static core::Hook<SelectionMarkerDrawFn> g_selectionMarkerDrawHook;
static core::Hook<void (*)()> g_selectionPackedFlushHook;
static core::Hook<void (*)()> g_selectionFloatFlushHook;
static core::Hook<void (*)()> g_selectionProjectionHook;
static const std::byte* g_selectionModule{};
static bool g_adalonSpriteFilterReady{};
static core::Hook<TiledObjectCheckStateFn> g_vineTileStateHook;
static core::Hook<FloatingTextRenderFn> g_vineFloatingTextRenderHook;
static thread_local game::CGameArea* g_groundOverlayArea{};
static thread_local std::optional<std::int32_t> g_hiddenAdalonActor;
static thread_local const game::CGameArea* g_vinePreparedArea{};
static thread_local bool g_bridgePassViewPublished{};
static core::Hook<GroundClickFn> g_bridgeGroundClickHook;
static core::Hook<SpriteWalkUpdateFn> g_bridgeWalkUpdateHook;
static SpriteSetSequenceFn g_vineSetSequence{};
static core::Hook<CResPvrDemandFn> g_pvrDemandHook;
static core::Hook<CResPvrDemandFn> g_resDemandDiagnosticHook;
static core::Hook<CResPvrUncompressFn> g_pvrUncompressHook;
static core::Hook<CResPvrReleaseFn> g_pvrCacheReleaseHook;
static core::Hook<CResFileOpenFn> g_resFileOpenDiagnosticHook;
static core::Hook<CResFileReadFn> g_resFileReadDiagnosticHook;
static std::uintptr_t g_pvrOverlayReadReturn{};
static std::uintptr_t g_pvrUncompressExpectedReturn{};
#ifdef IEE_ENABLE_PVR_LIBDEFLATE
constexpr bool kPvrLibdeflateBuilt = true;
struct PvrInflateTelemetry {
  std::atomic<std::uint64_t> nativeCalls{}, nativeNs{};
  std::atomic<std::uint64_t> fastCalls{}, fastNs{};
};
static PvrInflateTelemetry g_pvrInflate;
#else
constexpr bool kPvrLibdeflateBuilt = false;
#endif
static const void* g_pvrCacheEntries{};
static std::atomic<unsigned> g_nativeAreaLoadDepth{0};
static core::Hook<void (*)()> g_eeexMapZoomHook;
struct MapZoomClock {
  std::byte* module{};
  std::int64_t maximumStepUs{};
  bool catchUp{};
  std::int64_t carriedUs{}, lastRemainingUs{};
  std::uint64_t limitedSteps{}, withheldUs{}, maximumNativeStepUs{};
  std::uint64_t recoveredUs{};
  std::uint64_t calls{}, areaCalls{}, autoZoomCalls{}, mapCalls{}, visibleAreaMatches{}, clockSamples{};
  float previousZoom{}, targetZoom{};
};
static MapZoomClock g_mapZoomClock;
static DrawFlushGlFn g_drawFlushGl{};

static AppContext* g_ctx = nullptr;
static const std::byte* g_route2TextureTable = nullptr;
static am0205e_x4::EngineTextureApi g_am0205eTextureApi{};
static area_animation_x4::EngineTextureApi g_areaAnimationTextureApi{};
static effect_animation_x4::EngineTextureApi g_effectAnimationTextureApi{};
static item_icon_x2::EngineTextureApi g_itemIconTextureApi{};
static item_icon_x2::EngineTextureApi g_groundIconTextureApi{};
static const area_animation_x4::NativePixelEncoding* g_groundPixelEncoding{};
static creature_sprite_x2::EngineTextureApi g_creatureSpriteTextureApi{};
static native_occlusion_bridge::EngineTextureApi g_nativeOcclusionTextureApi{};
static const std::byte* g_nativeFxSurfacePools{};
thread_local int g_am0205eRenderDepth = 0;
thread_local int g_am0205eFrameIndex = -1;
thread_local int g_areaAnimationRenderDepth = 0;
thread_local area_animation_x4::FrameHandle g_areaAnimationFrame{};
thread_local area_animation_x4::FrameResolution g_areaAnimationResolution{};
thread_local int g_areaAnimationSequence = -1;
thread_local int g_areaAnimationSlot = -1;
thread_local int g_areaAnimationTimelinePhase = -1;
struct AreaLightingScope {
  void* paletteOwner{};
  std::array<char, 8> resref{};
  core::area_lighting::Transfer transfer{};
  bool nightScene{};
};
thread_local AreaLightingScope* g_areaLightingScope = nullptr;
static bool g_areaLightingHooksEnabled = false;
thread_local int g_effectAnimationRenderDepth = 0;
thread_local void* g_effectAnimationInstance = nullptr;
thread_local void* g_effectAnimationCell = nullptr;
thread_local bool g_effectOnceProfile = false;
thread_local int g_effectAnimationFinalRenderDepth = 0;
thread_local bool g_spimpfrTraceActive = false;
thread_local int g_spimpfrTraceSequence = -1;
core::EffectPresentationTrace g_spimpfrPresentationTrace;
constexpr std::array<std::string_view, 40> kProjectileTraceResources{{
    "SPATTCK2", "ARARROW", "Y31N009", "ARROW", "BOLT", "Y31N019", "FIREBAT",
    "FIREBALL", "Y31N053", "SPMAGMIS", "SPLIGHTB", "SPCOMTRV", "SKYBOLT",
    "SPSCORCH", "SPSCORIC", "SPFIRSE2", "SPSMPUFF", "FSEEDA", "FSEEDX", "SPCOMEXP",
    "SPCHRORB", "Y31P054", "Y31P056", "Y31N046", "SPIPLARI", "X26PLAA",
    "SPSKULLT", "BGLRYT", "TRAVEL", "SKLT", "Y31P081",
    "SPFLAST2", "SPFLSRIN", "FLMSTRK", "SPFLMSTI", "ACOWG1",
    "SPCHLGT1", "SPCHLGT2", "SPCHLGT3", "CHAINFRONT",
}};
constexpr auto kChainFrontTraceResource = static_cast<int>(kProjectileTraceResources.size() - 1);
struct ProjectileTraceSubject {
  void* instance{};
  int resource{-1};
  std::uintptr_t worldPositionOffset{};
};
struct ProjectilePositionDraw {
  ProjectileTraceSubject subject;
  core::EffectPresentedPosition position;
  std::int32_t chainId{-1};
  core::ProjectilePosition chainNative{};
  bool chainFinished{};
};
bool g_projectilePositionTraceEnabled{};
thread_local ProjectileTraceSubject g_projectileTraceOwner;
thread_local ProjectileTraceSubject g_projectileTraceCell;
thread_local void* g_projectileTraceSurface{};
thread_local const ProjectilePositionDraw* g_projectileTraceDraw{};
core::EffectPresentationTrace g_projectilePositionTrace;
struct ChainFront {
  void* projectile{};
  void* area{};
  std::uint64_t session{}, lastEpoch{};
  std::int32_t projectileId{-1};
  core::ChainTrailHead head{};
  core::ProjectilePosition latestNative{}, visual{}, terminalPosition{};
  bool initialized{}, terminal{}, finished{};
};

struct ProjectileMotionScope {
  core::ProjectilePoint delta{};
  int heightDelta{};
  void* infinity{};
  const void* surfaceRect{};
  const ProjectileSurfaceCalls* beam{};
  const ChainFront* chainFront{};
  core::ChainTrailHead* pendingChainHead{};
  core::BeamGeometry beamGeometry{};
  core::ProjectilePoint beamAnchor{};
  bool preparingLitSurface{};

  [[nodiscard]] bool owns(void* owner, const void* rect) const noexcept {
    return surfaceRect && infinity == owner && surfaceRect == rect;
  }
};
thread_local ProjectileMotionScope* g_projectileMotionScope{};
thread_local core::ProjectileMotion g_projectileMotion;
thread_local core::ProjectileMotion g_beamMotion;
thread_local core::ProjectileMotion g_chainFrontMotion;
thread_local std::array<ChainFront, 32> g_chainFronts;
thread_local core::ChainTrailHead* g_pendingChainHeadDraw{};
struct ItemIconScope {
  void* cell{};
  bool spriteRoutingOwned{};
  bool paperdollProbeOwned{};
  bool paperdollHDOwned{};
  bool paperdollPaletteValid{};
  std::int16_t paperdollSequence{-1}, paperdollSlot{-1};
  core::palette_fraction::Palette paperdollPalette{};
};
thread_local ItemIconScope* g_itemIconScope = nullptr;
static bool g_itemIconHooksEnabled = false;
static bool g_spriteShaderScopePrepared = false;
static bool g_paperdollProbeReady = false;
static bool g_paperdollHDReady = false;
static paperdoll_q3m::TextureApi g_paperdollTextureApi{};
static std::uintptr_t g_paperdollProbeModuleBase{};
static bool g_spriteShaderScopeActive = false;
static std::uintptr_t g_groundItemVidCellRenderReturn{};
thread_local int g_nativeShaderTone = static_cast<int>(game::ShaderTone::None);
thread_local std::uint32_t g_forcedFpSpriteQueueDepth = 0;

// Bounded proof for registered effect resources. Counters are process-wide;
// stage and slot emission is independently gated per resref by the registry.
struct EffectAnimationDiagnosticSnapshot {
  std::uint64_t registeredCellReads{};
  std::uint64_t registryResolved{};
  std::uint64_t registryFallback{};
  std::uint64_t timelineResolved{};
  std::uint64_t x4Bound{};
  std::uint64_t bindFallback{};
};

struct EffectAnimationDiagnostics {
  std::atomic<std::uint64_t> registeredCellReads{0};
  std::atomic<std::uint64_t> registryResolved{0};
  std::atomic<std::uint64_t> registryFallback{0};
  std::atomic<std::uint64_t> timelineResolved{0};
  std::atomic<std::uint64_t> x4Bound{0};
  std::atomic<std::uint64_t> bindFallback{0};

  [[nodiscard]] EffectAnimationDiagnosticSnapshot snapshot() const noexcept {
    return {
        .registeredCellReads = registeredCellReads.load(std::memory_order_relaxed),
        .registryResolved = registryResolved.load(std::memory_order_relaxed),
        .registryFallback = registryFallback.load(std::memory_order_relaxed),
        .timelineResolved = timelineResolved.load(std::memory_order_relaxed),
        .x4Bound = x4Bound.load(std::memory_order_relaxed),
        .bindFallback = bindFallback.load(std::memory_order_relaxed),
    };
  }
};

constexpr std::uint32_t kEffectDiagnosticRegistryResolved = 1u << 0;
constexpr std::uint32_t kEffectDiagnosticRegistryFallback = 1u << 1;
constexpr std::uint32_t kEffectDiagnosticTimelineResolved = 1u << 2;
constexpr std::uint32_t kEffectDiagnosticX4Bound = 1u << 3;
constexpr std::uint32_t kEffectDiagnosticBindFallback = 1u << 4;
constexpr std::uint32_t kEffectDiagnosticOcclusionBound = 1u << 5;
constexpr std::uint32_t kEffectDiagnosticOcclusionFallback = 1u << 6;
constexpr std::uint32_t kEffectDiagnosticOwnerObserved = 1u << 7;
EffectAnimationDiagnostics g_effectAnimationDiagnostics;

[[nodiscard]] std::string effect_animation_resref_name(
    const std::array<char, 8>& resref) {
  const auto end = std::find(resref.begin(), resref.end(), '\0');
  return std::string(resref.begin(), end);
}

void log_effect_animation_diagnostic_once(const std::array<char, 8>& resref,
                                          std::uint32_t stage,
                                          std::string_view stageName,
                                          int sequence, int nativeFrame, int timelinePhase,
                                          int logicalWidth, int logicalHeight) noexcept {
  if (!effect_animation_x4::mark_diagnostic_stage_once(resref, stage)) return;
  if (effect_animation_x4::streaming()) {
    effect_animation_x4::queue_diagnostic(resref, stage, sequence, nativeFrame, timelinePhase,
                                        logicalWidth, logicalHeight);
    return;
  }
  try {
    const auto snapshot = g_effectAnimationDiagnostics.snapshot();
    LOG_INFO(
        "Effect animation x4 diagnostic: resref={}, stage={}, registeredCellReads={}, "
        "registryResolved={}, registryFallback={}, timelineResolved={}, x4Bound={}, "
        "bindFallback={}, sequence={}, nativeFrame={}, timelinePhase={}, logical={}x{}; "
        "x4Bound confirms the 4x backing texture was bound for the native draw geometry",
        effect_animation_resref_name(resref), stageName, snapshot.registeredCellReads,
        snapshot.registryResolved, snapshot.registryFallback, snapshot.timelineResolved,
        snapshot.x4Bound, snapshot.bindFallback, sequence, nativeFrame, timelinePhase,
        logicalWidth, logicalHeight);
  } catch (...) {
    // Diagnostics are never allowed to perturb rendering.
  }
}

void log_effect_animation_registry_fallback_slot_once(const std::array<char, 8>& resref,
                                                       int sequence, int nativeFrame,
                                                       int logicalWidth,
                                                       int logicalHeight) noexcept {
  if (!effect_animation_x4::mark_geometry_observation_once(resref, sequence, nativeFrame)) return;
  if (effect_animation_x4::streaming()) {
    effect_animation_x4::queue_diagnostic(resref, 0x80000000u, sequence, nativeFrame, -1,
                                        logicalWidth, logicalHeight);
    return;
  }
  try {
    LOG_INFO(
        "Effect animation x4 geometry diagnostic: resref={}, "
        "stage=registry-fallback-slot, sequence={}, nativeFrame={}, logical={}x{}",
        effect_animation_resref_name(resref), sequence, nativeFrame, logicalWidth,
        logicalHeight);
  } catch (...) {
    // Diagnostics are never allowed to perturb rendering.
  }
}
thread_local core::NativeOcclusionCorrelation* g_nativeOcclusionCorrelation = nullptr;
thread_local core::NativeOcclusionMaskCapture* g_nativeOcclusionMaskCapture = nullptr;
thread_local core::EffectSurfaceOwner g_effectSurfaceOwner;
thread_local core::NativeOcclusionMaskCapture g_effectSurfaceMask;
thread_local std::optional<core::NativeOcclusionCorrelation> g_effectSurfaceCorrelation;
thread_local void* g_effectSurfaceRealizingCell{};
thread_local core::area_lighting::Transfer g_effectSurfacePalette;
thread_local const core::area_lighting::Transfer* g_effectDrawPalette{};
thread_local core::effect_indexed_palette::Transfer g_effectSurfaceIndexedPalette;
thread_local const core::effect_indexed_palette::Transfer* g_effectDrawIndexedPalette{};
thread_local unsigned g_effectSurfacePaletteOpacity{255}, g_effectDrawPaletteOpacity{255};
struct EffectSurfacePlacement { int x{},y{},width{},height{}; bool valid{}; };
thread_local EffectSurfacePlacement g_effectSurfacePlacement;
thread_local const EffectSurfacePlacement* g_effectDrawPlacement{};
thread_local std::array<std::int32_t,4> g_effectSurfaceRect{};
thread_local std::vector<std::byte> g_effectSurfaceUnderlay;
thread_local const std::vector<std::byte>* g_effectDrawUnderlay{};
thread_local unsigned g_effectSurfaceNativeOpacity{255},g_effectDrawNativeOpacity{255};
thread_local bool g_effectSurfaceOpacityValid{};
thread_local bool g_effectNormalTextureProfile{};
struct DeathFragmentTrace {
  void* surface{};
  void* cell{};
  std::array<char,8> ref{};
  std::int16_t sequence{-1}, slot{-1};
  int phase{-1};
  int backing{-1};
  const char* reason{"no final texture draw"};
  bool registered{}, drawObserved{}, hd{};
};
thread_local DeathFragmentTrace g_deathFragmentSurface;
thread_local DeathFragmentTrace* g_deathFragmentDraw{};
static void log_death_fragment(const DeathFragmentTrace& trace, unsigned layers) {
  static std::array<std::atomic<unsigned>,6> counts{};
  const unsigned kind = trace.ref==core::effect_indexed_palette::bloodRef ? 0u : 1u;
  const unsigned result = trace.hd ? 0u : trace.drawObserved ? 1u : 2u;
  if (counts[kind*3+result].fetch_add(1,std::memory_order_relaxed)>=96) return;
  const unsigned animation = kind==0 && trace.sequence>=0 && trace.sequence<5
      ? 0x200u+static_cast<unsigned>(trace.sequence)*0x10u : kind==1 ? 0x100u : 0u;
  LOG_INFO("DEATH_FRAGMENT_DRAW resref={} animation=0x{:04X} result={} reason={} "
           "cell={:X} sequence={} slot={} phase={} backing={} layers={}",
           effect_animation_resref_name(trace.ref),animation,
           trace.hd ? "hd" : trace.drawObserved ? "vanilla" : "no-draw",trace.reason,
           reinterpret_cast<std::uintptr_t>(trace.cell),trace.sequence,trace.slot,trace.phase,
           trace.backing,layers);
}
using EffectCellGeometryFn = int (*)(void*,void*);
EffectCellGeometryFn g_effectCellCenter{},g_effectCellSize{};
struct GroundSurface {
  void* infinity{};
  std::array<std::int32_t, 4> rect{};
  std::uint32_t flags{};
  std::array<ground_icon_x2::Layer, 3> layers{};
  std::size_t count{};
  std::array<std::array<char, 8>, 8> resrefs{};
  std::size_t submissions{};
  const char* nativeReason{};
  bool nativeOnly{}, clippingObserved{}, finalDrawObserved{};
  core::NativeOcclusionMaskCapture mask;
};
thread_local GroundSurface g_groundSurface;
thread_local GroundSurface* g_groundFinalDraw{};
thread_local GroundSurface* g_groundTraceFinalDraw{};

void ground_native_only(GroundSurface& surface, const char* reason) noexcept {
  surface.nativeOnly = true;
  if (!surface.nativeReason) surface.nativeReason = reason;
}

void record_ground_submission(GroundSurface& surface, const std::array<char,8>& resref) noexcept {
  if (surface.submissions < surface.resrefs.size()) surface.resrefs[surface.submissions] = resref;
  ++surface.submissions;
}

void log_ground_result(const GroundSurface& surface, const char* result, const char* reason,
                       int x, int y, int width, int height) noexcept {
  try {
    std::string names;
    for (std::size_t i = 0; i < (std::min)(surface.submissions, surface.resrefs.size()); ++i) {
      if (!names.empty()) names += ',';
      const auto name = effect_animation_resref_name(surface.resrefs[i]);
      names += name.empty() ? "?" : name;
    }
    if (surface.submissions > surface.resrefs.size()) names += ",...";
    if (names.empty()) names = "?";
    const auto key = fmt::format("{}|{}|{}|{}|{}x{}", result, reason ? reason : "", names,
                                  surface.submissions, width, height);
    // Deduplicate repeated draws of the same pile; keep distinct HD/native results.
    thread_local std::set<std::string> seen;
    if (seen.size() < 1024 && seen.insert(key).second) {
      LOG_INFO("GROUND_ICON_DRAW result={} resrefs={} reason={} submitted={} HD_layers={} size={}x{} xy=({},{}) flags=0x{:X}",
          result, names, reason ? reason : "composite bound", surface.submissions,
          surface.count, width, height, x, y, surface.flags);
    }
  } catch (...) {}
}
thread_local const void* g_groundPaletteOwner{};
thread_local ground_icon_x2::Layer* g_groundPaletteLayer{};
thread_local core::NativeOcclusionSampleGate g_nativeOcclusionSampleGate{};
thread_local std::uint64_t g_nativeOcclusionSampleGeneration = 0;
thread_local map_page_prewarm::PvrConsumeAttempt* g_activePvrConsumeAttempt = nullptr;
thread_local void* g_activePvrConsumeResource = nullptr;
thread_local core::PvrPreloadTrace* g_activePvrPreloadTrace = nullptr;
thread_local unsigned g_preloadResourceDepth = 0;
bool g_nativeOcclusionProbeHookEnabled = false;
bool g_nativeOcclusionProbeLoggingEnabled = false;
bool g_nativeOcclusionBridgeEnabled = false;
core::MapViewBurstTelemetry g_mapViewBurstTelemetry;
std::atomic<bool> g_mapViewBurstTelemetryResetRequested{false};

constexpr std::size_t kMaximumCreatureSpriteLayers = 9;
constexpr std::size_t kNoCreatureSpriteLayer = kMaximumCreatureSpriteLayers;
constexpr std::uint16_t kOtyughAnimation = 0x7F08;
enum class CreatureSpriteOwner : std::uint8_t {
  None,
  Monster,
  MonsterIcewind,
  Character,
  MonsterQuadrant,
  MultiNew,
  MonsterMulti,
  Additional,
};

struct CreatureSpriteLayer {
  creature_sprite_x2::FrameHandle frame{};
  void* cell{};
  void* paletteOwner{};
  creature_sprite_x2::PaletteSnapshot palette{};
  std::uint64_t capturedGeneration{};
  void* capturedOwner{};
  bool captureValid{};
  bool replacementDone{};
  bool nativeDrawObserved{};
};

struct CreatureSpriteScope {
  std::array<CreatureSpriteLayer, kMaximumCreatureSpriteLayers> layers{};
  std::array<creature_sprite_x2::CompositeLayer,
             creature_sprite_x2::kMaximumCompositeLayers>
      composition{};
  std::array<void*, creature_sprite_x2::kMaximumCompositeLayers> compositionCells{};
  std::optional<bool> slowPosePhase;
  std::array<void*, kMaximumCreatureSpriteLayers - 1> unregisteredPaletteOwners{};
  std::size_t layerCount{};
  std::size_t compositionCount{};
  std::size_t unregisteredPaletteOwnerCount{};
  std::size_t pendingLayer{kNoCreatureSpriteLayer};
  std::size_t nativeDrawLayer{kNoCreatureSpriteLayer};
  std::uint64_t generation{};
  std::uint16_t animationId{};
  CreatureSpriteOwner owner{CreatureSpriteOwner::None};
  std::uint32_t targetRealizes{};
  std::uint32_t foreignRealizes{};
  std::uint32_t unregisteredLayerRealizes{};
  std::uint32_t replacements{};
  std::uint32_t submittedNativeDraws{};
  std::uint32_t unreplacedNativeDraws{};
  std::uint32_t uncorrelatedNativeDraws{};
  bool dynamicCells{};
  bool compositionIncomplete{};
  bool compositeReplacementDone{};
  bool layeredComposition{};
  bool p3PaletteCaptured{};
  bool traceMultipartFx{};
  unsigned multipartFxEvents{};
  unsigned multipartNearestDraws{};
  unsigned multipartGutterDraws{};
  unsigned multipartNativeDraws{};
};

thread_local CreatureSpriteScope* g_creatureSpriteScope = nullptr;
thread_local std::uint64_t g_creatureSpriteGeneration = 0;
bool g_creatureSpriteHooksEnabled = false;
bool g_creatureSpriteCharacterHookEnabled = false;
bool g_creatureSpriteMonsterHookEnabled = false;
bool g_creatureSpriteMonsterIcewindHookEnabled = false;
bool g_creatureSpriteMonsterQuadrantHookEnabled = false;
bool g_creatureSpriteMultiNewHookEnabled = false;
bool g_creatureSpriteMonsterMultiHookEnabled = false;
bool g_effectAnimationHooksEnabled = false;
std::uintptr_t g_creatureSpritePaletteReturn{};

// LoadArea can still resolve the outgoing area during a transition. The render
// thread resolves the settled area a moment later and retries this CPU-only
// selection before any animation frame is composed.
static void swap_area_animation_pack(AppContext& ctx, void* infGame) noexcept;

namespace {
enum class AreaCompositionMode : std::uint8_t { None, AM0205EPrototype, Registry };
AreaCompositionMode g_areaCompositionMode = AreaCompositionMode::None;

class CreatureSpriteScopeOverride {
 public:
  explicit CreatureSpriteScopeOverride(CreatureSpriteScope* scope) noexcept
      : previous_(g_creatureSpriteScope) {
    g_creatureSpriteScope = scope;
  }
  ~CreatureSpriteScopeOverride() { g_creatureSpriteScope = previous_; }

  CreatureSpriteScopeOverride(const CreatureSpriteScopeOverride&) = delete;
  CreatureSpriteScopeOverride& operator=(const CreatureSpriteScopeOverride&) = delete;

 private:
  CreatureSpriteScope* previous_{};
};

static bool is_multipart_sprite(const CreatureSpriteScope& scope) noexcept {
  return scope.owner == CreatureSpriteOwner::MonsterQuadrant ||
         scope.owner == CreatureSpriteOwner::MonsterMulti || scope.owner == CreatureSpriteOwner::MultiNew;
}

struct MultipartQuadSampling {
  int clipInset{};
};
thread_local const MultipartQuadSampling* g_multipartQuadSampling{};

class MultipartQuadSamplingOverride {
 public:
  explicit MultipartQuadSamplingOverride(const MultipartQuadSampling* sampling) noexcept
      : previous_(g_multipartQuadSampling) { g_multipartQuadSampling = sampling; }
  ~MultipartQuadSamplingOverride() { g_multipartQuadSampling = previous_; }
 private:
  const MultipartQuadSampling* previous_{};
};

static void detour_multipart_texture_quad(int x, int y, const std::int32_t* extent,
    const std::int32_t* clip, const std::int32_t* uvOrigin,
    const std::int32_t* unused, std::uint32_t flags) {
  const auto original = g_multipartTextureQuadHook.original();
  const auto* sampling = g_multipartQuadSampling;
  if (!sampling || reinterpret_cast<std::uintptr_t>(_ReturnAddress()) != g_multipartTextureQuadReturn) {
    original(x, y, extent, clip, uvOrigin, unused, flags);
    return;
  }
  constexpr int gutter = creature_sprite_x2::kMultipartLogicalGutter;
  // The native quad subtracts the UV origin when reflecting an axis.
  const std::array<std::int32_t, 2> origin{
      uvOrigin[0] + ((flags & 0x10) ? -gutter : gutter),
      uvOrigin[1] + ((flags & 0x20) ? -gutter : gutter)};
  std::array<std::int32_t, 4> interior{};
  if (sampling->clipInset) {
    const int inset = sampling->clipInset;
    interior = {(std::max)(clip[0], x + inset), (std::max)(clip[1], y + inset),
                (std::min)(clip[2], x + extent[0] - inset),
                (std::min)(clip[3], y + extent[1] - inset)};
    if (interior[0] >= interior[2] || interior[1] >= interior[3]) return;
    clip = interior.data();
  }
  original(x, y, extent, clip, origin.data(), unused, flags);
}

static bool sample_multipart_fx_render(std::uint16_t animationId) noexcept {
  static std::array<std::atomic<unsigned>, 65'536> renders{};
  const auto render = renders[animationId].fetch_add(1, std::memory_order_relaxed) + 1;
  return render <= 8 || (render <= 2048 && render % 128 == 0);
}

static void trace_multipart_fx(std::string_view event, std::uint32_t flags = 0,
                               int x = 0, int y = 0, const void* rect = nullptr,
                               const void* clip = nullptr,
                               std::size_t part = kNoCreatureSpriteLayer) noexcept {
  auto* scope = g_creatureSpriteScope;
  if (!scope || !scope->traceMultipartFx || scope->multipartFxEvents >= 128) return;

  try {
    std::array<int, 4> box{}, clipBox{};
    const bool boxValid = rect && core::safe_read(rect, box);
    const bool clipValid = clip && core::safe_read(clip, clipBox);
    LOG_INFO("MPFIX v16 multipart FX animation=0x{:04X} gen={} step={} {} tone={} flags=0x{:X} bit80={} xy=({},{}) "
             "rect={}[{},{},{},{}] clip={}[{},{},{},{}] part={}",
             scope->animationId, scope->generation, ++scope->multipartFxEvents, event,
             g_nativeShaderTone, flags, (flags & 0x80) != 0, x, y,
             boxValid ? "" : "-", box[0], box[1], box[2], box[3],
             clipValid ? "" : "-", clipBox[0], clipBox[1], clipBox[2], clipBox[3],
             part == kNoCreatureSpriteLayer ? -1 : static_cast<int>(part));
  } catch (...) {
  }
}

static void log_multipart_render_result(const CreatureSpriteScope& scope) noexcept {
  if (!scope.traceMultipartFx) return;
  try {
    LOG_INFO("MPFIX v16 multipart result animation=0x{:04X} gen={} HD={} gutters={} "
             "HD_nearest_fallback={} native={} targetRealizes={}", scope.animationId,
             scope.generation, scope.replacements, scope.multipartGutterDraws,
             scope.multipartNearestDraws, scope.multipartNativeDraws, scope.targetRealizes);
  } catch (...) {
  }
}

class NativeOcclusionCorrelationOverride {
 public:
  explicit NativeOcclusionCorrelationOverride(
      core::NativeOcclusionCorrelation* correlation) noexcept
      : previous_(g_nativeOcclusionCorrelation) {
    g_nativeOcclusionCorrelation = correlation;
  }
  ~NativeOcclusionCorrelationOverride() { g_nativeOcclusionCorrelation = previous_; }

  NativeOcclusionCorrelationOverride(const NativeOcclusionCorrelationOverride&) = delete;
  NativeOcclusionCorrelationOverride& operator=(const NativeOcclusionCorrelationOverride&) =
      delete;

 private:
  core::NativeOcclusionCorrelation* previous_{};
};

class NativeOcclusionMaskCaptureOverride {
 public:
  explicit NativeOcclusionMaskCaptureOverride(
      core::NativeOcclusionMaskCapture* capture) noexcept
      : previous_(g_nativeOcclusionMaskCapture) {
    g_nativeOcclusionMaskCapture = capture;
  }
  ~NativeOcclusionMaskCaptureOverride() { g_nativeOcclusionMaskCapture = previous_; }

  NativeOcclusionMaskCaptureOverride(const NativeOcclusionMaskCaptureOverride&) = delete;
  NativeOcclusionMaskCaptureOverride& operator=(const NativeOcclusionMaskCaptureOverride&) =
      delete;

 private:
  core::NativeOcclusionMaskCapture* previous_{};
};

std::uint64_t pack_probe_subject(const std::array<char, 8>& bytes) noexcept {
  std::uint64_t packed = 0;
  for (std::size_t index = 0; index < bytes.size(); ++index) {
    packed |= static_cast<std::uint64_t>(static_cast<unsigned char>(bytes[index])) <<
              (index * 8u);
  }
  return packed;
}

std::string_view native_occlusion_owner_label(core::NativeOcclusionOwner owner) noexcept {
  using Owner = core::NativeOcclusionOwner;
  switch (owner) {
    case Owner::AreaAnimation:
      return "CGameStatic";
    case Owner::Monster:
      return "Monster";
    case Owner::MonsterIcewind:
      return "MonsterIcewind";
    case Owner::Character:
      return "Character";
    case Owner::MonsterQuadrant:
      return "MonsterQuadrant";
    case Owner::MultiNew:
      return "MultiNew";
    case Owner::AdditionalCreature: return "AdditionalCreature";
    case Owner::MonsterMulti:
      return "MonsterMulti";
    case Owner::ProjectileBam: return "ProjectileBAM";
    case Owner::VvcEffect: return "VVC";
    default:
      return "None";
  }
}

std::string_view native_occlusion_replacement_label(
    core::NativeOcclusionReplacement replacement) noexcept {
  using Replacement = core::NativeOcclusionReplacement;
  switch (replacement) {
    case Replacement::AreaRegistry:
      return "area-registry";
    case Replacement::AreaPrototype:
      return "area-prototype";
    case Replacement::CreatureSprite:
      return "creature-sprite";
    case Replacement::EffectAnimation: return "effect-animation";
  }
  return "unknown";
}

void log_native_occlusion_sample(const core::NativeOcclusionSample& sample) noexcept {
  try {
    const auto owner = native_occlusion_owner_label(sample.owner);
    const auto replacement = native_occlusion_replacement_label(sample.draw.replacement);
    if (sample.clipping_seen()) {
      const auto& clipping = sample.lastClippingCall;
      LOG_INFO(
          "Native occlusion phase0: owner={} instance=0x{:X} subject=0x{:X}, "
          "clip_calls={} successful_clip_calls={}, native_clip=present "
          "infinity=0x{:X} at ({},{},z={}) "
          "fx_rect=0x{:X} clip_rect=0x{:X} dither={} clip_flags=0x{:X} result={}, "
          "final_draw=({},{}) logical={}x{} draw_flags=0x{:X} native_texture={} "
          "replacement={}",
          owner, sample.ownerKey, sample.subjectId, sample.clippingCallCount,
          sample.successfulClippingCallCount,
          clipping.infinity, clipping.x, clipping.y, clipping.referenceZ, clipping.fxRect,
          clipping.clipRect,
          static_cast<unsigned>(clipping.dither), clipping.flags, clipping.result,
          sample.draw.x, sample.draw.y, sample.draw.logicalWidth, sample.draw.logicalHeight,
          sample.draw.flags, sample.draw.nativeTextureId, replacement);
    } else {
      LOG_INFO(
          "Native occlusion phase0: owner={} instance=0x{:X} subject=0x{:X}, "
          "clip_calls=0 native_clip=absent, final_draw=({},{}) logical={}x{} "
          "draw_flags=0x{:X} native_texture={} replacement={}",
          owner, sample.ownerKey, sample.subjectId, sample.draw.x, sample.draw.y,
          sample.draw.logicalWidth, sample.draw.logicalHeight, sample.draw.flags,
          sample.draw.nativeTextureId, replacement);
    }
  } catch (...) {
    // Diagnostics must never affect the engine render path.
  }
}

std::uint64_t next_creature_sprite_generation() noexcept {
  ++g_creatureSpriteGeneration;
  if (g_creatureSpriteGeneration == 0) ++g_creatureSpriteGeneration;
  return g_creatureSpriteGeneration;
}

bool matches_pattern_at_rva(const core::ModuleSpan& module, std::uintptr_t rva,
                            std::string_view pattern) noexcept {
  std::vector<std::byte> bytes;
  std::vector<bool> mask;
  if (!core::parse_ida_pattern(pattern, bytes, mask) || rva > module.size ||
      bytes.size() > module.size - rva) {
    return false;
  }
  for (std::size_t index = 0; index < bytes.size(); ++index) {
    if (mask[index] && module.base[rva + index] != bytes[index]) return false;
  }
  return true;
}

static void detour_bridge_ground_click(game::CGameArea* area, const game::CPoint* point) {
  if (bridge::blocks_ground_click(area)) return;
  g_bridgeGroundClickHook.original()(area, point);
}

static void detour_bridge_walk_update(game::CGameSprite* sprite) {
  if (g_ctx && sprite && bridge::blocks_party_movement()) {
    // BG2EE 2.7.3.0: CGameObject::m_id and CInfGame::m_characters,
    // as read by GetCharacterSlotFromId. Party slots exclude nearby NPCs.
    const auto* infGame = static_cast<const std::byte*>(g_ctx->infGame.load(std::memory_order_relaxed));
    const auto* object = reinterpret_cast<const std::byte*>(sprite);
    std::int32_t id = -1;
    std::array<std::int32_t, 6> party{};
    if (infGame && core::safe_read(object + 0x48, id) && id >= 0 &&
        core::safe_read(infGame + 0x6600, party) &&
        std::find(party.begin(), party.end(), id) != party.end()) {
      constexpr std::uint16_t kWalk = 10;
      constexpr std::uint16_t kReady = 7;  // Native AI still processes the pending path in READY.
      std::uint16_t sequence{};
      if (g_vineSetSequence && bridge::blocks_vine_movement() &&
          core::safe_read(&sprite->m_nSequence, sequence) && sequence == kWalk) {
        g_vineSetSequence(sprite, kReady);
      }
      return;
    }
  }
  g_bridgeWalkUpdateHook.original()(sprite);
}

static void remove_vine_presentation_hooks() noexcept {
  g_parasiteObjectLookup = nullptr;
  bridge::configure_vine_hooks(false);
  (void)g_vineRenderZoomedHook.remove();
  (void)g_vineFloatingTextRenderHook.remove();
  (void)g_vineTileStateHook.remove();
}

static void remove_bridge_movement_hooks() noexcept {
  remove_vine_presentation_hooks();
  (void)g_bridgeGroundClickHook.remove();
  (void)g_bridgeWalkUpdateHook.remove();
  g_vineSetSequence = nullptr;
}

static bool install_bridge_movement_hooks(const core::ModuleSpan& module,
                                          const game::WorldOverlayRuntime& runtime) noexcept {
  constexpr std::uintptr_t kGroundClick = 0x1868E0;
  constexpr std::uintptr_t kWalkUpdate = 0x3467C0;
  try {
    if (!matches_pattern_at_rva(module, kGroundClick, "48 89 5C 24 10 56 57 41 56 48 83 EC 40") ||
        !matches_pattern_at_rva(module, kWalkUpdate, "48 89 5C 24 10 48 89 74 24 18 48 89 7C 24 20 55")) {
      LOG_WARN("AR0204 bridge movement lock disabled: BG2EE function signatures differ");
      return false;
    }
    const auto base = reinterpret_cast<std::uintptr_t>(module.base);
    if (runtime.spriteSetSequence && matches_pattern_at_rva(
            module, runtime.spriteSetSequence, runtime.spriteSetSequenceSignature)) {
      g_vineSetSequence = reinterpret_cast<SpriteSetSequenceFn>(base + runtime.spriteSetSequence);
      LOG_INFO("AR2806 VINE party standing pose configured");
    }
    g_bridgeGroundClickHook.create(reinterpret_cast<void*>(base + kGroundClick),
                                   reinterpret_cast<void*>(&detour_bridge_ground_click));
    g_bridgeWalkUpdateHook.create(reinterpret_cast<void*>(base + kWalkUpdate),
                                  reinterpret_cast<void*>(&detour_bridge_walk_update));
    g_bridgeGroundClickHook.enable();
    g_bridgeWalkUpdateHook.enable();
    LOG_INFO("AR0204 bridge movement lock hooks installed");
    return true;
  } catch (...) {
    remove_bridge_movement_hooks();
    LOG_WARN("AR0204 bridge movement lock could not be installed");
    return false;
  }
}

static void configure_bridge_framing(const core::ModuleSpan& module,
                                     const game::WorldOverlayRuntime& runtime) noexcept {
  // BG2EE 2.7.3.0. The HUD getter/setter are the same functions called by
  // CScreenWorld's HideInterface/UnhideInterface. The camera setter changes
  // the scroll origin and native subpixel position without setting zoom.
  constexpr std::uintptr_t kGetHudHidden = 0x3D9060;
  constexpr std::uintptr_t kSetHudHidden = 0x3DB370;
  constexpr std::uintptr_t kSetViewPosition = 0x2A3D00;
  if (!matches_pattern_at_rva(module, kGetHudHidden, "0F B6 05 CB EA 33 00 C3") ||
      !matches_pattern_at_rva(module, kSetHudHidden, "48 83 EC 28 88 0D B8 C7 33 00 48 8B 0D C7 C1 28 00") ||
      !matches_pattern_at_rva(module, kSetViewPosition, "48 8B C4 48 89 58 08 44 89 40 18 89 50 10 57")) {
    LOG_WARN("AR0204 bridge automatic framing disabled: BG2EE function signatures differ");
    return;
  }
  const auto base = reinterpret_cast<std::uintptr_t>(module.base);
  bridge::RiftFramingApi framing{};
  framing.isHudHidden = reinterpret_cast<decltype(framing.isHudHidden)>(base + kGetHudHidden);
  framing.setHudHidden = reinterpret_cast<decltype(framing.setHudHidden)>(base + kSetHudHidden);
  framing.setViewPosition = reinterpret_cast<decltype(framing.setViewPosition)>(base + kSetViewPosition);
  if (runtime.infinitySetZoom &&
      matches_pattern_at_rva(module, runtime.infinitySetZoom, runtime.infinitySetZoomSignature)) {
    framing.setZoom = reinterpret_cast<decltype(framing.setZoom)>(base + runtime.infinitySetZoom);
  } else {
    LOG_WARN("AR2806 VINE 3 disabled: native zoom signature differs");
  }
  if (runtime.infinityRefreshZoom &&
      matches_pattern_at_rva(module, runtime.infinityRefreshZoom, runtime.infinityRefreshZoomSignature)) {
    framing.refreshZoom = reinterpret_cast<decltype(framing.refreshZoom)>(base + runtime.infinityRefreshZoom);
  }
  bridge::configure_rift_framing(framing);
  LOG_INFO("AR0204 bridge automatic framing configured");
}

namespace {
// Installed EEex.dll on BG2EE 2.7.3.0. Code signatures below also validate
// the RIP-relative timing references before any mutable pointer is used.
constexpr std::uintptr_t kEeexMapAutoZoom = 0x36570;
constexpr std::uintptr_t kEeexChitinHolder = 0x131FA0;
constexpr std::uintptr_t kEeexQpcDivisor = 0x1316C8;
constexpr std::uintptr_t kEeexLastAutoZoomTime = 0x131738;
constexpr std::uintptr_t kEeexRemainingAutoZoomTime = 0x131740;

void limit_eeex_map_zoom_step() noexcept {
  auto& state = g_mapZoomClock;
  if (!state.module || !g_ctx) return;
  ++state.calls;
  const auto wed = g_ctx->wed.load(std::memory_order_acquire);
  if (!wed || wed->areaResrefView() != "AR1000") return;
  ++state.areaCalls;

  const std::byte* const* holder{};
  const std::byte* chitin{};
  const void* active{};
  const void* map{};
  const std::byte* world{};
  const std::byte* infGame{};
  const game::CGameArea* visibleArea{};
  std::uint8_t areaIndex{};
  std::int32_t autoZooming{};
  float previousZoom{}, targetZoom{};
  if (!core::safe_read(state.module + kEeexChitinHolder, holder) ||
      !holder || !core::safe_read(holder, chitin) || !chitin ||
      !core::safe_read(chitin + 0x1110, world) || !world ||
      !core::safe_read(world + 0xBA8, autoZooming) || autoZooming != 1 ||
      !core::safe_read(world + 0xBAC, previousZoom) ||
      !core::safe_read(world + 0xBB0, targetZoom)) return;
  ++state.autoZoomCalls;
  if (previousZoom != state.previousZoom || targetZoom != state.targetZoom) state.carriedUs = 0;
  state.previousZoom = previousZoom;
  state.targetZoom = targetZoom;
  if (!core::safe_read(chitin + 0x208, active) || !active ||
      !core::safe_read(chitin + 0x10E0, map) || active != map) return;
  ++state.mapCalls;
  if (!core::safe_read(chitin + 0x1090, infGame) || !infGame ||
      !core::safe_read(infGame + 0x6590, areaIndex) ||
      !core::safe_read(infGame + 0x6598 + areaIndex * sizeof(visibleArea), visibleArea) ||
      !visibleArea || visibleArea != g_ctx->activeArea.load(std::memory_order_acquire)) return;
  ++state.visibleAreaMatches;
  // EEex stores world pixels per logical pixel, so opening the map increases zoom.
  if (!(0.0f < previousZoom && previousZoom < targetZoom && std::isfinite(targetZoom))) return;

  std::int64_t divisor{}, last{}, remaining{};
  LARGE_INTEGER ticks{};
  auto* lastTime = state.module + kEeexLastAutoZoomTime;
  if (!core::safe_read(state.module + kEeexQpcDivisor, divisor) || divisor <= 0 ||
      !core::safe_read(lastTime, last) || last <= 0 ||
      !core::safe_read(state.module + kEeexRemainingAutoZoomTime, remaining) ||
      remaining <= 0 || remaining > 333333 || !QueryPerformanceCounter(&ticks)) return;
  const auto now = ticks.QuadPart / divisor;
  const auto step = now - last;
  if (step < 0) return;
  ++state.clockSamples;
  state.maximumNativeStepUs = (std::max)(state.maximumNativeStepUs, static_cast<std::uint64_t>(step));
  if (remaining >= state.lastRemainingUs) state.carriedUs = 0;
  state.lastRemainingUs = remaining;
  const auto nativeProgress = (std::min)(step, remaining);
  auto progress = (std::min)(nativeProgress, state.maximumStepUs);
  if (nativeProgress > progress) {
    const auto held = nativeProgress - progress;
    ++state.limitedSteps;
    state.withheldUs += static_cast<std::uint64_t>(held);
    if (state.catchUp) state.carriedUs = (std::min)(state.carriedUs + held, remaining - progress);
  } else if (state.catchUp && state.carriedUs > 0 && step <= state.maximumStepUs * 2 / 3) {
    const auto recovered = (std::min)({state.carriedUs, remaining - progress,
                                      state.maximumStepUs - progress});
    progress += recovered;
    state.carriedUs -= recovered;
    state.recoveredUs += static_cast<std::uint64_t>(recovered);
  }
  if (progress == nativeProgress) return;

  // The original publishes the real timestamp and applies this delta to
  // both its zoom and position interpolation.
  const auto adjustedLast = now - progress;
  std::memcpy(lastTime, &adjustedLast, sizeof(adjustedLast));
}

void detour_eeex_map_auto_zoom() {
  const auto error = GetLastError();
  limit_eeex_map_zoom_step();
  SetLastError(error);
  g_eeexMapZoomHook.original()();
}

void uninstall_map_zoom_pacing() noexcept {
  (void)g_eeexMapZoomHook.remove();
  g_mapZoomClock = {};
}

void install_map_zoom_pacing(const AppContext& ctx) {
  if (!ctx.cfg.mapAreaZoomMaxStepMs) return;
  try {
    const auto eeex = GetModuleHandleW(L"EEex.dll");
    const auto module = eeex ? core::get_module_span(eeex) : std::nullopt;
    if (!ctx.manifest || ctx.manifest->buildId != "BG2EE 2.7.3.x" || !module ||
        !matches_pattern_at_rva(*module, kEeexMapAutoZoom,
          "48 89 5C 24 10 48 89 74 24 18 57 48 83 EC 50 48 8B 05 BA 5A 0F 00 48 33 C4 "
          "48 89 44 24 30 48 8B 05 0B BA 0F 00 48 8B 10 48 8B 8A 90 10 00 00 "
          "48 8B BA 10 11 00 00 0F B6 81 90 65 00 00 83 BF A8 0B 00 00 00 "
          "48 8B 9C C1 98 65 00 00 75 5F 48 8B 82 E0 10 00 00 48 39 82 08 02 00 00") ||
        !matches_pattern_at_rva(*module, 0x36632,
          "F3 0F 10 8F B0 0B 00 00 48 99 48 F7 3D 85 B0 0F 00 48 8B 15 F6 B0 0F 00 "
          "48 8B C8 48 8B E8 48 2B 0D E1 B0 0F 00 48 2B D1 48 89 05 D7 B0 0F 00") ||
        !matches_pattern_at_rva(*module, 0x366F1, "F3 0F 10 87 AC 0B 00 00 B8 15 16 05 00") ||
        !core::is_read_write_non_executable_section(*module, kEeexLastAutoZoomTime, 16) ||
        !core::is_writable_non_executable_memory(module->base + kEeexLastAutoZoomTime, 16)) {
      LOG_WARN("Map zoom pacing unavailable: EEex zoom signature mismatch");
      return;
    }
    g_mapZoomClock.module = module->base;
    g_mapZoomClock.maximumStepUs = static_cast<std::int64_t>(ctx.cfg.mapAreaZoomMaxStepMs) * 1000;
    g_mapZoomClock.catchUp = ctx.cfg.enableMapAreaZoomCatchUp;
    g_eeexMapZoomHook.create(module->base + kEeexMapAutoZoom,
                            reinterpret_cast<void*>(&detour_eeex_map_auto_zoom));
    g_eeexMapZoomHook.enable();
    LOG_INFO("Map zoom pacing enabled: area=AR1000, limitMs={}, catchUp={}",
             ctx.cfg.mapAreaZoomMaxStepMs, g_mapZoomClock.catchUp);
  } catch (const std::exception& error) {
    uninstall_map_zoom_pacing();
    LOG_WARN("Map zoom pacing unavailable: {}", error.what());
  }
}
}  // namespace

int current_engine_texture_id(const native_occlusion_bridge::EngineTextureApi& api) noexcept {
  if (!api.glTextureState) return 0;
  std::uint32_t state = 0;
  if (!core::safe_read(api.glTextureState, state)) return 0;
  return static_cast<int>((state >> 21u) & 0x1FFu);
}

// Independent of sprite/occlusion feature flags; read-only use of the same
// manifested native descriptor layout. No DrawBindTexture call during GL draws.
const std::byte* validate_route2_texture_table(const AppContext& ctx) noexcept {
  if (!ctx.manifest || !ctx.manifest->areaAnimations.enabled) return nullptr;
  const auto module = core::get_module_span(nullptr);
  if (!module) return nullptr;
  const auto& runtime = ctx.manifest->areaAnimations;
  constexpr std::size_t kTableBytes = 0x28 * 512;
  if (!runtime.glTextureTable ||
      !core::is_read_write_non_executable_section(*module, runtime.glTextureTable,
                                                 kTableBytes)) return nullptr;
  const auto* table = module->base + runtime.glTextureTable;
  if (!core::is_writable_non_executable_memory(table, kTableBytes)) return nullptr;
  constexpr std::array<std::uintptr_t, 3> offsets{{0x28, 0x00, 0x0D}};
  for (std::size_t i = 0; i < runtime.glTextureTableReferences.size(); ++i) {
    if (!runtime.glTextureTableReferences[i] ||
        !matches_pattern_at_rva(*module, runtime.glTextureTableReferences[i],
                               runtime.signatures[10 + i])) return nullptr;
    const auto* instruction = module->base + runtime.glTextureTableReferences[i];
    std::int32_t displacement = 0;
    if (!core::safe_read(instruction + 3, displacement) ||
        instruction + 7 + displacement != table + offsets[i]) return nullptr;
  }
  if (!runtime.glTextureSecondarySelectorReference ||
      !matches_pattern_at_rva(*module, runtime.glTextureSecondarySelectorReference,
                              runtime.signatures[13])) return nullptr;
  std::uint8_t secondaryOffset = 0;
  if (!core::safe_read(module->base + runtime.glTextureSecondarySelectorReference + 5,
                       secondaryOffset) || secondaryOffset != 0x24) return nullptr;
  return table;
}

bool validate_native_occlusion_bridge_runtime(AppContext& ctx) noexcept {
  g_nativeOcclusionTextureApi = {};
  g_nativeFxSurfacePools = nullptr;
  if (!ctx.cfg.enableNativeOcclusionBridge) return false;
  if (ctx.cfg.enableFullFrameSsaa2x) {
    LOG_WARN(
        "Native occlusion phase1 bridge disabled: diagnostic full-frame SSAA2x "
        "owns glViewport during object-local FBO composition");
    return false;
  }
  if (!ctx.manifest || !ctx.manifest->areaAnimations.enabled) return false;
  const auto module = core::get_module_span(nullptr);
  if (!module) return false;
  const auto& runtime = ctx.manifest->areaAnimations;
  if (!runtime.fxSurfacePool || !runtime.fxSurfacePoolReference ||
      runtime.fxSurfacePoolReferenceSignature.empty() ||
      !matches_pattern_at_rva(*module, runtime.fxSurfacePoolReference,
                              runtime.fxSurfacePoolReferenceSignature)) {
    LOG_WARN("Native occlusion phase1 bridge disabled: FX surface-pool evidence is absent");
    return false;
  }

  const auto* reference = module->base + runtime.fxSurfacePoolReference;
  std::int32_t poolDisplacement = 0;
  if (reference[0] != std::byte{0x48} || reference[1] != std::byte{0x8D} ||
      reference[2] != std::byte{0x05} ||
      !core::safe_read(reference + 3, poolDisplacement) ||
      reference + 7 + poolDisplacement != module->base + runtime.fxSurfacePool) {
    LOG_WARN(
        "Native occlusion phase1 bridge disabled: manifested FX pool reference no "
        "longer resolves to its data span");
    return false;
  }

  constexpr std::size_t kFxPoolBytes = 0x60;
  constexpr std::size_t kTextureDescriptorBytes = 0x28 * 512;
  const auto moduleBase = reinterpret_cast<std::uintptr_t>(module->base);
  auto* textureTable = reinterpret_cast<std::byte*>(moduleBase + runtime.glTextureTable);
  const auto* fxPools = module->base + runtime.fxSurfacePool;
  if (!core::is_read_write_non_executable_section(*module, runtime.fxSurfacePool,
                                                   kFxPoolBytes) ||
      !core::is_writable_non_executable_memory(fxPools, kFxPoolBytes) ||
      !core::is_read_write_non_executable_section(*module, runtime.glTextureTable,
                                                   kTextureDescriptorBytes) ||
      !core::is_writable_non_executable_memory(textureTable,
                                                kTextureDescriptorBytes)) {
    LOG_WARN(
        "Native occlusion phase1 bridge disabled: FX pool or texture table is not "
        "a writable non-executable data span");
    return false;
  }

  constexpr std::array<std::uintptr_t, 3> kExpectedTableOffsets{{0x28, 0x00, 0x0D}};
  for (std::size_t index = 0; index < runtime.glTextureTableReferences.size(); ++index) {
    if (!matches_pattern_at_rva(*module, runtime.glTextureTableReferences[index],
                                runtime.signatures[10 + index])) {
      LOG_WARN(
          "Native occlusion phase1 bridge disabled: texture-table reference {} "
          "signature differs",
          index);
      return false;
    }
    const auto* instruction = module->base + runtime.glTextureTableReferences[index];
    std::int32_t displacement = 0;
    if (!core::safe_read(instruction + 3, displacement) ||
        instruction + 7 + displacement !=
            module->base + runtime.glTextureTable + kExpectedTableOffsets[index]) {
      return false;
    }
  }
  if (!matches_pattern_at_rva(*module, runtime.glTextureSecondarySelectorReference,
                              runtime.signatures[13])) {
    return false;
  }
  std::uint8_t secondaryOffset = 0;
  if (!core::safe_read(module->base + runtime.glTextureSecondarySelectorReference + 5,
                       secondaryOffset) ||
      secondaryOffset != 0x24) {
    return false;
  }

  g_nativeOcclusionTextureApi = {
      .DrawGenTexture =
          reinterpret_cast<native_occlusion_bridge::EngineTextureApi::DrawGenTextureFn>(
              moduleBase + runtime.drawGenTexture),
      .DrawBindTexture = ctx.draw.DrawBindTexture,
      .DrawDeleteTexture =
          reinterpret_cast<native_occlusion_bridge::EngineTextureApi::DrawDeleteTextureFn>(
              moduleBase + runtime.drawDeleteTexture),
      .TexImage = reinterpret_cast<native_occlusion_bridge::EngineTextureApi::TexImageFn>(
          moduleBase + runtime.texImage),
      .glTextureState =
          reinterpret_cast<const std::uint32_t*>(moduleBase + runtime.glTextureState),
      .glTextureTable = textureTable,
  };
  g_nativeFxSurfacePools = fxPools;
  return true;
}

bool read_native_fx_surface(std::uint32_t flags, const void* clipRect,
                            core::NativeFxSurfaceView& out) noexcept {
  out = {};
  if (!g_nativeOcclusionBridgeEnabled || !g_nativeFxSurfacePools || !clipRect ||
      !g_nativeOcclusionTextureApi.glTextureTable) {
    return false;
  }
  struct Rect {
    std::int32_t left{};
    std::int32_t top{};
    std::int32_t right{};
    std::int32_t bottom{};
  } rect{};
  if (!core::safe_read(clipRect, rect)) return false;
  const auto width64 = static_cast<std::int64_t>(rect.right) - rect.left;
  const auto height64 = static_cast<std::int64_t>(rect.bottom) - rect.top;
  if (width64 <= 0 || height64 <= 0 ||
      width64 > (std::numeric_limits<int>::max)() ||
      height64 > (std::numeric_limits<int>::max)()) {
    return false;
  }

  // FXRenderClippingPolys selects the second 0x30-byte allocator only for
  // filter 0x2601: ((~(flags >> 27)) & 1) | 0x2600.
  const bool linearPool = ((~(flags >> 27u)) & 1u) != 0;
  const auto* pool = g_nativeFxSurfacePools + (linearPool ? 0x30 : 0x00);
  std::int32_t pitchPixels = 0;
  std::int32_t originX = 0;
  std::int32_t originY = 0;
  const std::byte* allocation = nullptr;
  std::int32_t textureId = 0;
  if (!core::safe_read(pool + 0x00, pitchPixels) ||
      !core::safe_read(pool + 0x08, originX) ||
      !core::safe_read(pool + 0x0C, originY) ||
      !core::safe_read(pool + 0x20, allocation) ||
      !core::safe_read(pool + 0x28, textureId) || pitchPixels <= 0 || originX < 0 ||
      originY < 0 || !allocation || textureId <= 0 || textureId >= 512) {
    return false;
  }
  const auto* descriptor =
      g_nativeOcclusionTextureApi.glTextureTable +
      static_cast<std::size_t>(textureId) * 0x28;
  std::int32_t backingWidth = 0;
  std::int32_t backingHeight = 0;
  std::uint8_t deletePending = 0;
  if (!core::safe_read(descriptor + 0x04, backingWidth) ||
      !core::safe_read(descriptor + 0x08, backingHeight) ||
      !core::safe_read(descriptor + 0x0D, deletePending) || deletePending != 0 ||
      backingWidth != pitchPixels || backingHeight <= 0) {
    return false;
  }
  const auto width = static_cast<int>(width64);
  const auto height = static_cast<int>(height64);
  if (originX > backingWidth - width || originY > backingHeight - height ||
      pitchPixels > (std::numeric_limits<int>::max)() / 4) {
    return false;
  }
  const auto originPixels = static_cast<std::uint64_t>(originY) *
                                static_cast<std::uint64_t>(pitchPixels) +
                            static_cast<std::uint64_t>(originX);
  if (originPixels > (std::numeric_limits<std::size_t>::max)() / 4u) return false;
  out = {
      .pixels = allocation + static_cast<std::size_t>(originPixels) * 4u,
      .pitchBytes = pitchPixels * 4,
      .width = width,
      .height = height,
  };
  return true;
}

// Read the already drawn native prefix without modifying the locked FX buffer.
// No readback or re-render: native shadows/overlays retain their actual pixels.
bool capture_effect_native_underlay(std::uint32_t flags) noexcept {
  g_effectSurfaceUnderlay.clear();
  core::NativeFxSurfaceView surface{};
  area_animation_x4::NativePixelEncoding encoding{};
  if (!read_native_fx_surface(flags,g_effectSurfaceRect.data(),surface) ||
      surface.width>1024 || surface.height>1024 ||
      !core::safe_read(g_areaAnimationTextureApi.nativePixelEncoding,encoding) ||
      encoding.type!=game::gl::UNSIGNED_INT_8_8_8_8_REV ||
      (encoding.externalFormat!=game::gl::BGRA && encoding.externalFormat!=game::gl::RGBA)) return false;
  const auto readable=std::size_t(surface.pitchBytes)*(surface.height-1)+std::size_t(surface.width)*4;
  if(!core::is_readable(surface.pixels,readable)) return false;
  try {
    g_effectSurfaceUnderlay.resize(std::size_t(surface.width)*surface.height*4);
    for(int y=0;y<surface.height;++y) for(int x=0;x<surface.width;++x) {
      const auto* pixel=surface.pixels+std::size_t(y)*surface.pitchBytes+x*4;
      auto* target=g_effectSurfaceUnderlay.data()+(std::size_t(y)*surface.width+x)*4;
      target[0]=pixel[encoding.externalFormat==game::gl::BGRA?2:0];
      target[1]=pixel[1];target[2]=pixel[encoding.externalFormat==game::gl::BGRA?0:2];
      target[3]=pixel[3];
    }
    return true;
  } catch(...) {g_effectSurfaceUnderlay.clear();return false;}
}

bool read_am0205e_frame(void* gameStatic, int& frameIndex) noexcept {
  frameIndex = -1;
  if (!gameStatic || !g_ctx || !g_ctx->manifest) return false;
  const auto& runtime = g_ctx->manifest->areaAnimations;
  if (!runtime.enabled) return false;
  const auto base = reinterpret_cast<std::uintptr_t>(gameStatic);
  std::array<char, 8> resref{};
  std::int16_t currentFrame = -1;
  if (!core::safe_read(reinterpret_cast<const void*>(base + runtime.gameStaticResref), resref) ||
      !core::safe_read(reinterpret_cast<const void*>(base + runtime.gameStaticCurrentFrame),
                       currentFrame)) {
    return false;
  }
  constexpr std::array<char, 8> kTarget{{'A', 'M', '0', '2', '0', '5', 'E', '\0'}};
  if (resref != kTarget || currentFrame < 0 || currentFrame >= 27) return false;
  frameIndex = currentFrame / 3;
  return frameIndex >= 0 && frameIndex < 9;
}

struct ResolvedAreaAnimationFrame {
  area_animation_x4::FrameHandle handle{};
  area_animation_x4::FrameResolution registry{};
  std::array<char, 8> resref{};
  int sequence{-1};
  int slot{-1};
  int timelinePhase{-1};
};

struct ResolvedEffectAnimationFrame {
  bool onceProfile{};
  effect_animation_x4::FrameHandle handle{};
  effect_animation_x4::TimelineInfo timeline{};
  std::array<char, 8> resref{};
  int sequence{-1};
  int slot{-1};
  int timelinePhase{-1};
};

struct ResolvedCreatureSpriteFrame {
  creature_sprite_x2::FrameHandle handle{};
  std::array<char, 8> resref{};
  void* cell{};
  std::uint16_t animationId{};
  int sequence{-1};
  int slot{-1};
};

const char* creature_sprite_owner_label(CreatureSpriteOwner owner) noexcept {
  switch (owner) {
    case CreatureSpriteOwner::Character:
      return "CGameAnimationTypeCharacter";
    case CreatureSpriteOwner::Monster:
      return "CGameAnimationTypeMonster";
    case CreatureSpriteOwner::MonsterIcewind:
      return "CGameAnimationTypeMonsterIcewind";
    case CreatureSpriteOwner::MonsterQuadrant:
      return "CGameAnimationTypeMonsterQuadrant";
    case CreatureSpriteOwner::MultiNew:
      return "CGameAnimationTypeMultiNew";
    case CreatureSpriteOwner::Additional: return "CGameAnimationType additional native scope";
    case CreatureSpriteOwner::MonsterMulti:
      return "CGameAnimationTypeMonsterMulti";
    default:
      return "unknown creature owner";
  }
}

std::size_t expected_multipart_part_count(CreatureSpriteOwner owner,
                                          std::uint16_t animationId) noexcept {
  if (owner == CreatureSpriteOwner::MonsterQuadrant) return 4;
  if (owner != CreatureSpriteOwner::MultiNew && owner != CreatureSpriteOwner::MonsterMulti) return 0;
  if (creature_sprite_x2::is_monster_multi_dragon(animationId)) return 9;
  if (animationId == 0x1300u) return 4;
  return 0;
}

bool is_target_creature_animation(void* animation, CreatureSpriteOwner owner,
                                  std::uint16_t& animationId) noexcept {
  animationId = 0;
  if (!animation || !g_ctx || !g_ctx->manifest || !creature_sprite_x2::ready()) return false;
  const auto& runtime = g_ctx->manifest->areaAnimations;
  if (!runtime.enabled) return false;
  const auto base = reinterpret_cast<std::uintptr_t>(animation);
  if (!core::safe_read(
          reinterpret_cast<const void*>(base + runtime.monsterAnimationId),
          animationId) ||
      !creature_sprite_x2::contains_animation(animationId)) {
    return false;
  }
  switch (owner) {
    case CreatureSpriteOwner::Character:
      return creature_sprite_x2::animation_targets_character(animationId);
    case CreatureSpriteOwner::Monster:
      return creature_sprite_x2::animation_targets_monster(animationId);
    case CreatureSpriteOwner::MonsterIcewind:
      return creature_sprite_x2::animation_targets_monster_icewind(animationId);
    case CreatureSpriteOwner::MonsterQuadrant:
      return creature_sprite_x2::animation_targets_monster_quadrant(animationId);
    case CreatureSpriteOwner::MultiNew:
      return creature_sprite_x2::animation_targets_multi_new(animationId);
    case CreatureSpriteOwner::MonsterMulti:
      // Native class, catalog owner and exact native part count must all agree.
      return creature_sprite_x2::animation_targets_multi_new(animationId);
    default:
      return false;
  }
}

// Temporary MDR1 diagnostics: observe selection without resolving resources or
// changing render state. Sample startup and later calls; never log every frame.
std::uint32_t trace_multipart_entry(void* animation, std::uintptr_t caller,
                                   CreatureSpriteOwner owner) noexcept {
  if (!g_ctx || !g_ctx->manifest || !g_ctx->cfg.enablePerformanceLogging) return 0;
  static std::array<std::atomic<std::uint32_t>, 2> ownerCalls{};
  auto& calls = ownerCalls[owner == CreatureSpriteOwner::MonsterMulti ? 1 : 0];
  if (calls.load(std::memory_order_relaxed) >= 512) return 0;
  const auto sample = calls.fetch_add(1, std::memory_order_relaxed) + 1;
  if (sample > 3 && sample != 32 && sample != 128 && sample != 512) return 0;
  const auto& runtime = g_ctx->manifest->areaAnimations;
  const auto base = reinterpret_cast<std::uintptr_t>(animation);
  std::uint16_t animationId = 0;
  std::uintptr_t vtable = 0;
  std::uint8_t count = 0;
  void* cells = nullptr;
  const auto countOffset = owner == CreatureSpriteOwner::MonsterMulti
                               ? runtime.monsterMultiPartCount : runtime.multiNewPartCount;
  const bool idRead = animation && core::safe_read(
      reinterpret_cast<const void*>(base + runtime.monsterAnimationId), animationId);
  const bool vtableRead = animation && core::safe_read(animation, vtable);
  const bool countRead = animation && core::safe_read(
      reinterpret_cast<const void*>(base + countOffset), count);
  const bool cellsRead = animation && core::safe_read(
      reinterpret_cast<const void*>(base + runtime.multipartCurrentCells), cells);
  LOG_INFO(
      "MDR1 diagnostic v2 {} entry: call={}, this={}, caller=0x{:X}, "
      "vtable=0x{:X}, vtableRead={}, animation=0x{:04X}, idRead={}, "
      "hooks={}, runtime={}, registryReady={}, catalogMember={}, ownerMatches={}, "
      "nativeParts={}, countRead={}, cells={}, cellsRead={}",
      creature_sprite_owner_label(owner), sample, animation, caller, vtable,
      vtableRead, animationId, idRead,
      g_creatureSpriteHooksEnabled, runtime.enabled, creature_sprite_x2::ready(),
      idRead && creature_sprite_x2::contains_animation(animationId),
      idRead && creature_sprite_x2::animation_targets_multi_new(animationId),
      count, countRead, cells, cellsRead);
  if (!countRead || !cellsRead || !cells || count > kMaximumCreatureSpriteLayers ||
      runtime.vidCellStride == 0) return sample;
  const auto cellsBase = reinterpret_cast<std::uintptr_t>(cells);
  for (std::size_t index = 0; index < count; ++index) {
    if (index > ((std::numeric_limits<std::uintptr_t>::max)() - cellsBase) /
                    runtime.vidCellStride) break;
    const auto cellBase = cellsBase + index * runtime.vidCellStride;
    std::array<char, 8> resref{};
    std::uint16_t sequence = 0;
    std::int16_t slot = -1;
    const bool metadataRead = core::safe_read(
        reinterpret_cast<const void*>(cellBase + runtime.vidCellResref), resref) &&
        core::safe_read(reinterpret_cast<const void*>(
            cellBase + runtime.vidCellCurrentSequence), sequence) &&
        core::safe_read(reinterpret_cast<const void*>(
            cellBase + runtime.vidCellCurrentFrame), slot);
    LOG_INFO(
        "MDR1 diagnostic v2 {} cell: call={}, part={}/{}, cell=0x{:X}, "
        "metadataRead={}, resref={}, sequence={}, slot={}",
        creature_sprite_owner_label(owner), sample, index + 1, count, cellBase, metadataRead,
        effect_animation_resref_name(resref), sequence, slot);
  }
  return sample;
}

// Independent of owner selection: MDR1 can reach native CVidCell rendering
// without reaching our MultiNew detour. Trace only actual MDR1 cells, with a
// separate finite budget at each existing hook.
void trace_mdr1_native_cell(void* cell, std::uintptr_t caller,
                            bool paletteStage) noexcept {
  if (!g_ctx || !g_ctx->manifest || !g_ctx->cfg.enablePerformanceLogging ||
      !g_creatureSpriteMultiNewHookEnabled || !cell) return;
  static std::array<std::atomic<std::uint32_t>, 2> samples{};
  auto& counter = samples[paletteStage ? 1 : 0];
  if (counter.load(std::memory_order_relaxed) >= 18) return;
  const auto& runtime = g_ctx->manifest->areaAnimations;
  const auto base = reinterpret_cast<std::uintptr_t>(cell);
  std::array<char, 8> resref{};
  if (!core::safe_read(reinterpret_cast<const void*>(base + runtime.vidCellResref),
                       resref) || std::memcmp(resref.data(), "MDR1", 4) != 0) return;
  const auto sample = counter.fetch_add(1, std::memory_order_relaxed) + 1;
  if (sample > 18) return;
  std::uint16_t sequence = 0;
  std::int16_t slot = -1;
  const bool frameRead = core::safe_read(
      reinterpret_cast<const void*>(base + runtime.vidCellCurrentSequence), sequence) &&
      core::safe_read(reinterpret_cast<const void*>(base + runtime.vidCellCurrentFrame), slot);
  const auto* scope = g_creatureSpriteScope;
  const auto stage = paletteStage ? "palette" : "CVidCell::Render";
  LOG_INFO(
      "MDR1 diagnostic v1 native cell: stage={}, sample={}/18, cell={}, "
      "caller=0x{:X}, resref={}, frameRead={}, sequence={}, slot={}, scope={}, "
      "scopeAnimation=0x{:04X}, layers={}, generation={}",
      stage, sample, cell, caller, effect_animation_resref_name(resref),
      frameRead, sequence, slot,
      creature_sprite_owner_label(scope ? scope->owner : CreatureSpriteOwner::None),
      scope ? scope->animationId : 0, scope ? scope->layerCount : 0,
      scope ? scope->generation : 0);
}

int read_world_active() noexcept;
bool creature_interpolation_enabled() noexcept;
bool creature_interpolation_phase(std::uintptr_t cell, std::uint16_t animationId, std::uint16_t sequence,
                                  std::int16_t slot, const std::array<char, 8>& resref) noexcept;

bool read_registered_creature_cell(std::uint16_t animationId, void* cell,
                                   const char* ownerLabel,
                                   ResolvedCreatureSpriteFrame& resolved,
                                   std::optional<bool> posePhase = std::nullopt) noexcept {
  if (!cell || !g_ctx || !g_ctx->manifest) return false;
  const auto& runtime = g_ctx->manifest->areaAnimations;
  const auto cellBase = reinterpret_cast<std::uintptr_t>(cell);
  std::array<char, 8> resref{};
  std::int16_t currentFrame = -1;
  std::uint16_t currentSequence = 0;
  if (!core::safe_read(reinterpret_cast<const void*>(cellBase + runtime.vidCellResref), resref) ||
      !core::safe_read(reinterpret_cast<const void*>(cellBase + runtime.vidCellCurrentFrame),
                       currentFrame) ||
      !core::safe_read(reinterpret_cast<const void*>(cellBase + runtime.vidCellCurrentSequence),
                       currentSequence)) {
    static std::atomic<bool> unreadableFrameLogged{false};
    if (!unreadableFrameLogged.exchange(true, std::memory_order_relaxed)) {
      LOG_WARN("Target {} CVidCell metadata is unreadable; native rendering retained",
               ownerLabel);
    }
    return false;
  }
  // The same CVidCell::GetCurrentFrameSize playback field applies to every
  // registered body, equipment layer and spatial part, independent of owner.
  const auto playbackOffset = g_ctx->manifest->itemIcons.vidCellPlaybackMode;
  std::int32_t nativeMode = 0;
  if (!playbackOffset || !core::safe_read(
      reinterpret_cast<const void*>(cellBase + playbackOffset), nativeMode)) return false;
  const auto playback = nativeMode != 0 ? creature_sprite_x2::FramePlaybackMode::Loop
                                      : creature_sprite_x2::FramePlaybackMode::Clamp;
  const bool interpolated = creature_interpolation_enabled() &&
      read_world_active() == 1 &&
      (posePhase ? *posePhase : creature_interpolation_phase(cellBase, animationId, currentSequence,
                                                             currentFrame, resref));
  if (!creature_sprite_x2::resolve_frame(animationId, resref, currentSequence,
          currentFrame, resolved.handle,
          creature_sprite_x2::FrameResolveMode::WaitForRegisteredMetadata, playback,
          interpolated)) {
    if (g_ctx->cfg.enableCreatureSpritePaletteTrace && animationId == 0x6110) {
      thread_local std::set<std::array<char, 8>> unresolved;
      if (unresolved.size() < 64 && unresolved.insert(resref).second) {
        LOG_INFO("Q3M_P3_UNRESOLVED animation=6110 owner={} resref={} sequence={} slot={} registered={}",
                 ownerLabel, effect_animation_resref_name(resref), currentSequence, currentFrame,
                 creature_sprite_x2::contains_resource(animationId, resref));
      }
    }
    static std::array<std::atomic<bool>, 65'536> unresolvedFrameLogged{};
    if (!unresolvedFrameLogged[animationId].exchange(true, std::memory_order_relaxed)) {
      LOG_WARN(
          "Registered creature CVidCell frame could not be resolved: owner={}, "
          "animation=0x{:04X}, resref={}, sequence={}, slot={}, playback={}; native rendering "
          "retained",
          ownerLabel, animationId, effect_animation_resref_name(resref),
          currentSequence, currentFrame, nativeMode);
    }
    return false;
  }
  if (interpolated) {
    static std::array<std::atomic<bool>, 65'536> interpolationLogged{};
    if (!interpolationLogged[animationId].load(std::memory_order_relaxed) &&
        creature_sprite_x2::frame_is_interpolated(resolved.handle) &&
        !interpolationLogged[animationId].exchange(true, std::memory_order_relaxed)) {
      LOG_INFO("Creature sprite 30 fps intermediate frame shown: owner={}, animation=0x{:04X}, "
               "resref={}, sequence={}, slot={}, frame={}",
               ownerLabel, animationId, effect_animation_resref_name(resref), currentSequence,
               currentFrame, resolved.handle.frameIndex);
    }
  }
  resolved.resref = resref;
  resolved.cell = cell;
  resolved.animationId = animationId;
  resolved.sequence = currentSequence;
  resolved.slot = currentFrame;
  return true;
}

bool read_creature_sprite_frame(void* animation, CreatureSpriteOwner owner,
                                ResolvedCreatureSpriteFrame& resolved) noexcept {
  if (!animation || !g_ctx || !g_ctx->manifest) return false;
  const auto& runtime = g_ctx->manifest->areaAnimations;
  const auto base = reinterpret_cast<std::uintptr_t>(animation);
  std::uint16_t animationId = 0;
  void* cell = nullptr;
  if (!is_target_creature_animation(animation, owner, animationId)) return false;
  const auto currentCellOffset = owner == CreatureSpriteOwner::Character
                                     ? runtime.characterCurrentCell
                                     : runtime.monsterCurrentCell;
  const auto ownerLabel = creature_sprite_owner_label(owner);
  if (!core::safe_read(reinterpret_cast<const void*>(base + currentCellOffset), cell) ||
      !cell) {
    static std::atomic<bool> unreadableCellLogged{false};
    if (!unreadableCellLogged.exchange(true, std::memory_order_relaxed)) {
      LOG_WARN("Target {} body CVidCell is unavailable; native rendering retained", ownerLabel);
    }
    return false;
  }
  if (!read_registered_creature_cell(animationId, cell, ownerLabel, resolved)) {
    return false;
  }
  static std::array<std::atomic<bool>, 65'536> animationReachedLogged{};
  if (!animationReachedLogged[animationId].exchange(true,
                                                     std::memory_order_relaxed)) {
    LOG_INFO("Creature sprite animation 0x{:04X} reached {}::Render with a registered "
             "body CVidCell",
             animationId, ownerLabel);
  }
  return true;
}

bool append_creature_sprite_layer(CreatureSpriteScope& scope,
                                  const ResolvedCreatureSpriteFrame& resolved) noexcept {
  if (!g_ctx || !g_ctx->manifest || !resolved.cell ||
      scope.layerCount >= scope.layers.size()) {
    return false;
  }
  for (std::size_t index = 0; index < scope.layerCount; ++index) {
    if (scope.layers[index].cell == resolved.cell) return false;
  }
  auto& layer = scope.layers[scope.layerCount++];
  layer.frame = resolved.handle;
  layer.cell = resolved.cell;
  layer.paletteOwner = reinterpret_cast<std::byte*>(resolved.cell) +
                       g_ctx->manifest->areaAnimations.vidCellPalette;
  return true;
}

bool read_multipart_creature_sprite_scope(void* animation,
                                          CreatureSpriteOwner owner,
                                          CreatureSpriteScope& scope) noexcept {
  if (!animation || !g_ctx || !g_ctx->manifest) return false;
  const auto& runtime = g_ctx->manifest->areaAnimations;
  const auto animationBase = reinterpret_cast<std::uintptr_t>(animation);
  std::uint16_t animationId = 0;
  if (!is_target_creature_animation(animation, owner, animationId)) return false;
  const auto expectedCount = expected_multipart_part_count(owner, animationId);
  const auto partCountOffset = owner == CreatureSpriteOwner::MonsterQuadrant
                                   ? runtime.monsterQuadrantPartCount
                                   : owner == CreatureSpriteOwner::MonsterMulti
                                         ? runtime.monsterMultiPartCount
                                         : runtime.multiNewPartCount;
  std::uint8_t nativeCount = 0;
  void* cells = nullptr;
  if (expectedCount == 0 || expectedCount > scope.layers.size() ||
      runtime.vidCellStride == 0 ||
      !core::safe_read(
          reinterpret_cast<const void*>(animationBase + partCountOffset),
          nativeCount) ||
      nativeCount != expectedCount ||
      !core::safe_read(
          reinterpret_cast<const void*>(animationBase + runtime.multipartCurrentCells),
          cells) ||
      !cells) {
    static std::atomic<bool> invalidLayoutLogged{false};
    if (!invalidLayoutLogged.exchange(true, std::memory_order_relaxed)) {
      LOG_WARN(
          "Target multipart creature layout is invalid: owner={}, animation=0x{:04X}, "
          "expected parts={}, native parts={}; native rendering retained",
          creature_sprite_owner_label(owner), animationId, expectedCount,
          nativeCount);
    }
    return false;
  }

  std::array<ResolvedCreatureSpriteFrame, kMaximumCreatureSpriteLayers> resolved{};
  const auto cellsBase = reinterpret_cast<std::uintptr_t>(cells);
  if (creature_sprite_x2::is_monster_multi_dragon(animationId) || animationId == 0x1300u) {
    // Queue the current 4/9-cell group together. Resolve below waits for each
    // authenticated resource instead of exposing a transient all-native draw.
    // Frame payloads remain lazy; invalid resources still fail closed.
    for (std::size_t index = 0; index < expectedCount; ++index) {
      if (index > (std::numeric_limits<std::uintptr_t>::max)() / runtime.vidCellStride)
        return false;
      const auto offset = index * runtime.vidCellStride;
      if (cellsBase > (std::numeric_limits<std::uintptr_t>::max)() - offset ||
          cellsBase + offset > (std::numeric_limits<std::uintptr_t>::max)() - runtime.vidCellResref)
        return false;
      std::array<char, 8> ref{};
      if (!core::safe_read(reinterpret_cast<const void*>(cellsBase + offset + runtime.vidCellResref), ref))
        return false;
      if (!creature_sprite_x2::contains_resource(animationId, ref)) return false;
    }
  }
  for (std::size_t index = 0; index < expectedCount; ++index) {
    if (index > (std::numeric_limits<std::uintptr_t>::max)() /
                    runtime.vidCellStride) {
      return false;
    }
    const auto byteOffset = index * runtime.vidCellStride;
    if (cellsBase > (std::numeric_limits<std::uintptr_t>::max)() - byteOffset) {
      return false;
    }
    auto* cell = reinterpret_cast<void*>(cellsBase + byteOffset);
    std::array<char, 8> resref{};
    std::int16_t currentFrame = -1;
    std::uint16_t currentSequence = 0;
    const auto cellBase = reinterpret_cast<std::uintptr_t>(cell);
    if (!core::safe_read(
            reinterpret_cast<const void*>(cellBase + runtime.vidCellResref),
            resref) ||
        !core::safe_read(
            reinterpret_cast<const void*>(cellBase + runtime.vidCellCurrentFrame),
            currentFrame) ||
        !core::safe_read(reinterpret_cast<const void*>(
                             cellBase + runtime.vidCellCurrentSequence),
                         currentSequence)) {
      static std::array<std::atomic<bool>, 65'536> unreadablePartLogged{};
      if (!unreadablePartLogged[animationId].exchange(
              true, std::memory_order_relaxed)) {
        LOG_WARN(
            "Multipart creature preflight could not read owner={}, "
            "animation=0x{:04X}, part={}/{}; all parts remain native",
            creature_sprite_owner_label(owner), animationId, index + 1,
            expectedCount);
      }
      return false;
    }
    if (!read_registered_creature_cell(animationId, cell,
                                       creature_sprite_owner_label(owner),
                                       resolved[index]) ||
        !creature_sprite_x2::ensure_frame_payload_available(
            resolved[index].handle)) {
      static std::array<std::atomic<bool>, 65'536> unresolvedPartLogged{};
      if (!unresolvedPartLogged[animationId].exchange(
              true, std::memory_order_relaxed)) {
        LOG_WARN(
            "Multipart creature preflight failed: owner={}, animation=0x{:04X}, "
            "part={}/{}, resref={}, sequence={}, slot={}; all parts remain native",
            creature_sprite_owner_label(owner), animationId, index + 1,
            expectedCount, effect_animation_resref_name(resref), currentSequence,
            currentFrame);
      }
      return false;
    }
  }
  scope.animationId = animationId;
  std::size_t nativeEmptyParts = 0;
  for (std::size_t index = 0; index < expectedCount; ++index) {
    if (owner == CreatureSpriteOwner::MonsterQuadrant &&
        creature_sprite_x2::frame_is_native_empty_quadrant(resolved[index].handle)) {
      ++nativeEmptyParts; continue;
    }
    if (!append_creature_sprite_layer(scope, resolved[index])) return false;
  }
  if (scope.layerCount == 0) return false;
  static std::array<std::atomic<bool>, 65'536> animationReachedLogged{};
  if (!animationReachedLogged[animationId].exchange(true,
                                                     std::memory_order_relaxed)) {
    LOG_INFO(
        "Creature sprite animation 0x{:04X} reached {}::Render with {}/{} "
        "registered multipart CVidCells",
        animationId, creature_sprite_owner_label(owner), scope.layerCount,
        expectedCount);
  }
  return scope.layerCount + nativeEmptyParts == expectedCount;
}

bool append_unregistered_palette_owner(CreatureSpriteScope& scope, void* cell) noexcept {
  if (!g_ctx || !g_ctx->manifest || !cell ||
      scope.unregisteredPaletteOwnerCount >= scope.unregisteredPaletteOwners.size()) {
    return false;
  }
  auto* owner = reinterpret_cast<std::byte*>(cell) +
                g_ctx->manifest->areaAnimations.vidCellPalette;
  for (std::size_t index = 0; index < scope.layerCount; ++index) {
    if (scope.layers[index].paletteOwner == owner) return false;
  }
  for (std::size_t index = 0; index < scope.unregisteredPaletteOwnerCount; ++index) {
    if (scope.unregisteredPaletteOwners[index] == owner) return false;
  }
  scope.unregisteredPaletteOwners[scope.unregisteredPaletteOwnerCount++] = owner;
  return true;
}

bool read_area_animation_frame(void* gameStatic, ResolvedAreaAnimationFrame& resolved) noexcept {
  if (!gameStatic || !g_ctx || !g_ctx->manifest) return false;
  const auto& runtime = g_ctx->manifest->areaAnimations;
  if (!runtime.enabled) return false;
  const auto base = reinterpret_cast<std::uintptr_t>(gameStatic);
  std::array<char, 8> resref{};
  std::int16_t currentFrame = -1;
  std::int16_t currentSequence = -1;
  if (!core::safe_read(reinterpret_cast<const void*>(base + runtime.gameStaticResref), resref) ||
      !core::safe_read(reinterpret_cast<const void*>(base + runtime.gameStaticCurrentFrame),
                       currentFrame) ||
      !core::safe_read(reinterpret_cast<const void*>(base + runtime.gameStaticCurrentSequence),
                       currentSequence)) {
    return false;
  }
  // The raw ARE position distinguishes two occurrences of one resref, which is what lets each of
  // them carry its own occlusion. CGameStatic stores drawingY = ARE.y + ARE.height, so subtract
  // height before resolving the registry. The three offsets are optional on purpose: a build
  // without them, or an object whose fields cannot be read safely, falls back to resref-only
  // matching rather than failing the whole animation.
  int worldX = area_animation_x4::kAnyWorldPosition;
  int worldY = area_animation_x4::kAnyWorldPosition;
  if (runtime.gameStaticPositionX && runtime.gameStaticPositionY && runtime.gameStaticHeight) {
    std::int32_t positionX = 0;
    std::int32_t drawingY = 0;
    std::int32_t height = 0;
    if (core::safe_read(reinterpret_cast<const void*>(base + runtime.gameStaticPositionX),
                        positionX) &&
        core::safe_read(reinterpret_cast<const void*>(base + runtime.gameStaticPositionY),
                        drawingY) &&
        core::safe_read(reinterpret_cast<const void*>(base + runtime.gameStaticHeight),
                        height)) {
      if (const auto rawY = game::area_animation_are_y(drawingY, height)) {
        worldX = positionX;
        worldY = *rawY;
      }
    }
  }
  if (!area_animation_x4::resolve_frame(resref, worldX, worldY, currentSequence, currentFrame,
                                        resolved.registry)) {
    return false;
  }
  resolved.handle = resolved.registry.nativeFrame;
  resolved.resref = resref;
  resolved.sequence = currentSequence;
  resolved.slot = currentFrame;
  return true;
}

bool read_effect_resref(const void* address, std::array<char, 8>& resref,
                        bool* circusVeil = nullptr) noexcept {
  game::ResrefBuffer canonical{};
  if (!game::read_runtime_resref(address, canonical)) return false;
  std::copy_n(canonical.begin(), resref.size(), resref.begin());
  const bool circus = game::resref_view(canonical) == "B3KVEIL";
  if (circusVeil) *circusVeil = circus;
  if (circus) {
    resref = {'B', 'D', 'E', 'T', 'H', 'E', 'R', '\0'};
    return true;
  }
  const auto native = resref;
  resref = core::effect_texture_resref(native,g_effectNormalTextureProfile);
  if (resref != native) {
    static std::array<std::atomic<bool>,4> aliasLogged{};
    const std::size_t aliasIndex=native==std::array<char,8>{'S','P','C','L','O','U','D','K'}?0:
        native==std::array<char,8>{'S','P','C','L','O','U','D','S'}?1:
        native==std::array<char,8>{'S','P','D','F','O','G','A','\0'}?2:3;
    if (!aliasLogged[aliasIndex].exchange(true, std::memory_order_relaxed))
      LOG_INFO("EFX_TEXTURE_ALIAS native={} runtime={}; existing native-palette alpha pack, "
               "native resource and gameplay unchanged",
               effect_animation_resref_name(native), effect_animation_resref_name(resref));
  }
  return true;
}

// B3KVEIL keeps the original BDETHER images. Its second BAM cycle starts
// at source frame 16, where the veil is already fully visible.
void remap_circus_veil_slot(std::int16_t& sequence, std::int16_t& frame) noexcept {
  if (sequence == 1 && frame >= 0) frame += 16;
  sequence = 0;
}

bool read_registered_effect_resref(void* cell, std::array<char, 8>& resref) noexcept {
  if (!cell || !g_ctx || !g_ctx->manifest || !effect_animation_x4::ready()) return false;
  const auto& runtime = g_ctx->manifest->areaAnimations;
  return runtime.enabled &&
      read_effect_resref(static_cast<const std::byte*>(cell) + runtime.vidCellResref, resref) &&
      effect_animation_x4::contains_resource(resref);
}

int projectile_trace_resource(const std::array<char, 8>& ref) noexcept {
  if (ref.front() == '\0') return -1;
  const auto end = std::find(ref.begin(), ref.end(), '\0');
  const std::string_view name(ref.data(), static_cast<std::size_t>(end - ref.begin()));
  const auto target = std::find(kProjectileTraceResources.begin(), kProjectileTraceResources.end(), name);
  return target == kProjectileTraceResources.end()
      ? -1 : static_cast<int>(target - kProjectileTraceResources.begin());
}

bool read_effect_animation_frame(void* cell, int logicalWidth, int logicalHeight,
                                 ResolvedEffectAnimationFrame& resolved) noexcept {
  if (!cell || !g_ctx || !g_ctx->manifest || !effect_animation_x4::ready()) return false;
  const auto& effectRuntime = g_ctx->manifest->effectAnimations;
  const auto& cellRuntime = g_ctx->manifest->areaAnimations;
  if (!effectRuntime.enabled || !cellRuntime.enabled) return false;
  const auto cellBase = reinterpret_cast<std::uintptr_t>(cell);
  std::array<char, 8> resref{};
  std::int16_t currentFrame = -1;
  std::int16_t currentSequence = -1;
  bool circusVeil{};
  if (!read_effect_resref(reinterpret_cast<const void*>(cellBase + cellRuntime.vidCellResref),
                                resref, &circusVeil) ||
      !core::safe_read(reinterpret_cast<const void*>(cellBase + cellRuntime.vidCellCurrentFrame),
                       currentFrame) ||
      !core::safe_read(reinterpret_cast<const void*>(cellBase + cellRuntime.vidCellCurrentSequence),
                       currentSequence)) {
    return false;
  }
  if (circusVeil) remap_circus_veil_slot(currentSequence, currentFrame);
  const auto lookupSize=core::effect_frame_lookup_size(resref,logicalWidth,logicalHeight);
  logicalWidth=lookupSize[0];logicalHeight=lookupSize[1];
  if (!effect_animation_x4::resolve_frame(resref, currentSequence, currentFrame, logicalWidth,
                                          logicalHeight, resolved.handle, g_effectOnceProfile)) {
    if (effect_animation_x4::contains_resource(resref)) {
      g_effectAnimationDiagnostics.registeredCellReads.fetch_add(1, std::memory_order_relaxed);
      g_effectAnimationDiagnostics.registryFallback.fetch_add(1, std::memory_order_relaxed);
      log_effect_animation_registry_fallback_slot_once(resref, currentSequence, currentFrame,
                                                        logicalWidth, logicalHeight);
      log_effect_animation_diagnostic_once(
          resref, kEffectDiagnosticRegistryFallback, "registry-fallback", currentSequence,
          currentFrame, -1, logicalWidth, logicalHeight);
    }
    return false;
  }
  g_effectAnimationDiagnostics.registeredCellReads.fetch_add(1, std::memory_order_relaxed);
  g_effectAnimationDiagnostics.registryResolved.fetch_add(1, std::memory_order_relaxed);
  log_effect_animation_diagnostic_once(
      resref, kEffectDiagnosticRegistryResolved, "registry-resolved", currentSequence,
      currentFrame, -1, logicalWidth, logicalHeight);
  resolved.resref = resref;
  resolved.sequence = currentSequence;
  resolved.slot = currentFrame;
  resolved.onceProfile = g_effectOnceProfile;
  (void)effect_animation_x4::timeline_info(resref, currentSequence, resolved.timeline, resolved.onceProfile);
  return true;
}

int read_world_active() noexcept {
  if (!g_ctx) return -1;
  const auto* infGame = g_ctx->infGame.load(std::memory_order_relaxed);
  if (!infGame) return -1;
  constexpr auto kWorldActiveOffset =
      offsetof(game::CInfGame, m_worldTime) + offsetof(game::CTimerWorld, m_active);
  std::uint8_t active = 0;
  if (!core::safe_read(reinterpret_cast<const std::byte*>(infGame) + kWorldActiveOffset,
                       active)) {
    return -1;
  }
  return active != 0 ? 1 : 0;
}

// Read-only cadence probe for 30 fps creature interpolation
// (EnableCreatureCadenceTrace). It logs every native CVidCell slot change of
// Character/Monster/MonsterIcewind bodies and every actor position change,
// with QPC time and presentation frame. It never changes native state.
struct CreatureCadenceSprite {
  std::int32_t actorId{-1};
  game::CPoint position{};
  bool valid{};
};
thread_local CreatureCadenceSprite g_cadenceSprite{};
struct CreatureCadenceCell {
  std::uint16_t sequence{};
  std::int16_t slot{};
  std::int64_t ticks{};
  std::uint64_t epoch{};
  game::CPoint position{};
};
struct CreatureCadenceActor {
  game::CPoint position{};
  std::int64_t ticks{};
  std::uint64_t epoch{};
};
std::mutex g_cadenceMutex;
std::unordered_map<std::uintptr_t, CreatureCadenceCell> g_cadenceCells;
std::unordered_map<std::int32_t, CreatureCadenceActor> g_cadenceActors;
std::atomic<std::uint32_t> g_cadenceLines{0};
constexpr std::uint32_t kCadenceLineBudget = 80'000;

// Creature render state. Pose selection remains at 30 Hz; placement uses the
// time of the current presentation, independently of the selected pose.
struct CreatureInterpolationCell {
  std::uint16_t sequence{};
  std::int16_t slot{};
  core::CreatureInterpolationStamp firstShown{};
  std::array<char, 8> resref{};
  std::uint64_t slowSince{};
  std::int64_t slowInterval{};
  std::int64_t lastSeen{};
};
thread_local std::unordered_map<std::uintptr_t, CreatureInterpolationCell> g_interpolationCells;
struct CreatureInterpolationActor {
  const void* area{};
  const void* owner{};
  core::CreatureVisualMotion motion{};
  std::uint64_t slowPoseSince{};
};
thread_local std::unordered_map<std::int32_t, CreatureInterpolationActor> g_interpolationActors;
thread_local core::CreatureInterpolationClock g_creatureInterpolationClock;
using core::CreatureVisualCadence;
using core::CreatureVisualOffset;
struct CreatureInterpolationSprite {
  bool disabled{};
  CreatureVisualOffset offset{};
  std::uint64_t slowSince{};
  CreatureVisualCadence cadence{};
};
thread_local CreatureInterpolationSprite g_interpolationSprite{};

struct SelectionVertexBatch {
  std::byte* vertices{};
  std::int32_t first{};
  std::int32_t pending{};
  bool floating{};
  std::uint64_t upload{};

  [[nodiscard]] int end() const noexcept { return first + pending; }
  [[nodiscard]] bool same_storage(const SelectionVertexBatch& other) const noexcept {
    return vertices == other.vertices && floating == other.floating && upload == other.upload;
  }
};
struct SelectionMarkerVertices {
  const game::CGameSprite* actor{};
  SelectionVertexBatch batch{};
  int count{};
  std::uint64_t fingerprint{};
  core::SelectionCircleProjection projection{};
};
struct SelectionVisualPosition {
  const game::CGameSprite* actor{};
  CreatureVisualOffset offset{};
  CreatureVisualCadence cadence{};
};
struct SelectionMarkerPass {
  std::array<SelectionMarkerVertices, 128> markers{};
  std::array<SelectionVisualPosition, 256> sprites{};
  std::size_t markerCount{};
  std::size_t spriteCount{};
  std::uint64_t uploads{};
};
static thread_local SelectionMarkerPass* g_selectionPass{};

struct SelectionProjectionCapture {
  core::SelectionCircleProjection scale{};
  bool floating{};
  bool sampled{};
};
static thread_local SelectionProjectionCapture* g_selectionProjection{};

static void detour_selection_begin_projection() {
  g_selectionProjectionHook.original()();
  auto* capture = g_selectionProjection;
  if (!capture || capture->sampled || !g_selectionModule || !g_ctx || !g_ctx->manifest) return;
  // The ellipse uses these factors for its centre and radii, then restores
  // them before returning to the marker. Sample only inside this marker draw.
  const auto& runtime = g_ctx->manifest->worldOverlay;
  const auto rva = capture->floating ? runtime.selectionFloatScale : runtime.selectionPackedScale;
  core::SelectionCircleProjection scale{};
  if (core::safe_read(g_selectionModule + rva, scale) && scale.valid()) {
    capture->scale = scale;
    capture->sampled = true;
  }
}

static void detour_selection_packed_flush() {
  if (g_selectionPass) ++g_selectionPass->uploads;
  g_selectionPackedFlushHook.original()();
}

static void detour_selection_float_flush() {
  if (g_selectionPass) ++g_selectionPass->uploads;
  g_selectionFloatFlushHook.original()();
}
static thread_local const game::CGameSprite* g_selectionMarkerActor{};
static thread_local const game::CGameSprite* g_selectionRenderedActor{};

static std::optional<SelectionVertexBatch> selection_vertex_batch() noexcept {
  if (!g_selectionModule || !g_ctx || !g_ctx->manifest) return std::nullopt;
  const auto& runtime = g_ctx->manifest->worldOverlay;
  int mode{};
  if (!core::safe_read(g_selectionModule + runtime.selectionVertexMode, mode)) return std::nullopt;
  SelectionVertexBatch batch{};
  batch.floating = mode == 1;
  batch.upload = g_selectionPass ? g_selectionPass->uploads : 0;
  struct Counts { std::int32_t first, pending; };
  Counts counts{};
  const auto countsRva = batch.floating ? runtime.selectionFloatCounts : runtime.selectionPackedCounts;
  if (!core::safe_read(g_selectionModule + countsRva, counts) ||
      counts.first < 0 || counts.pending < 0 || counts.first > 1'000'000 ||
      counts.pending > 1'000'000 - counts.first) return std::nullopt;
  batch.first = counts.first;
  batch.pending = counts.pending;
  if (batch.floating) {
    if (!core::safe_read(g_selectionModule + runtime.selectionFloatVertices, batch.vertices))
      return std::nullopt;
  } else {
    batch.vertices = const_cast<std::byte*>(g_selectionModule + runtime.selectionPackedVertices);
  }
  if (!batch.vertices) return std::nullopt;
  return batch;
}

static std::uint64_t selection_vertex_fingerprint(const std::byte* vertices, std::size_t bytes) noexcept {
  std::uint64_t hash = 14695981039346656037ull;
  for (std::size_t i = 0; i < bytes; ++i) {
    hash ^= std::to_integer<unsigned char>(vertices[i]);
    hash *= 1099511628211ull;
  }
  return hash;
}

bool creature_cadence_enabled() noexcept {
  return g_ctx && g_ctx->manifest && g_ctx->cfg.enableCreatureCadenceTrace;
}

enum class SelectionCaptureResult : std::size_t {
  Captured, AlreadyPositioned, NoBatch, BatchChanged, Empty, InvalidRange, Full, OutsidePass, OtherAnchor, Count,
};
static void log_selection_marker_capture(const game::CGameSprite* actor, SelectionCaptureResult result,
                                         const std::optional<SelectionVertexBatch>& start,
                                         const std::optional<SelectionVertexBatch>& end) {
  if (!creature_cadence_enabled()) return;
  constexpr std::array reasons{"queued", "sprite-first", "batch-unavailable", "storage-or-upload-changed",
                                "empty", "range-invalid", "limit", "outside-area-pass", "other-anchor"};
  static std::array<std::atomic<unsigned>, static_cast<std::size_t>(SelectionCaptureResult::Count)>
      samples{};
  const auto index = static_cast<std::size_t>(result);
  if (samples[index].fetch_add(1, std::memory_order_relaxed) >= 16) return;
  LOG_INFO("Selection circle capture: epoch={}, actor=0x{:X}, result={}, "
           "first/pending={}/{}->{}/{}, upload={}->{}",
           frame::frame_count(), reinterpret_cast<std::uintptr_t>(actor), reasons[index],
           start ? start->first : -1, start ? start->pending : -1,
           end ? end->first : -1, end ? end->pending : -1,
           start ? start->upload : 0, end ? end->upload : 0);
}

static void log_selection_marker_offset(const game::CGameSprite* actor, bool queued,
                                        std::string_view result, CreatureVisualCadence cadence,
                                        CreatureVisualOffset offset, int count, std::string_view format,
                                        core::SelectionCircleProjection scale) {
  if (!creature_cadence_enabled()) return;
  constexpr std::array names{"walking", "slowed", "otyugh"};
  static std::array<std::array<std::atomic<unsigned>, 2>,
                    static_cast<std::size_t>(CreatureVisualCadence::Count)> samples{};
  const auto index = static_cast<std::size_t>(cadence);
  const unsigned limit = cadence == CreatureVisualCadence::Slowed ? 96 : 16;
  if (samples[index][result == "applied"].fetch_add(1, std::memory_order_relaxed) >= limit) return;
  const auto screen = scale.project(offset);
  LOG_INFO("Selection circle movement: epoch={}, actor=0x{:X}, order={}, motion={}, "
           "result={}, offset=({}, {}), vertices={}, format={}, requested=({:.3f}, {:.3f}), "
           "scale=({:.4f}, {:.4f}), projected=({:.3f}, {:.3f})",
           frame::frame_count(), reinterpret_cast<std::uintptr_t>(actor),
           queued ? "marker-first" : "sprite-first", names[index],
           result, screen.rounded_x(), screen.rounded_y(), count, format, offset.x, offset.y,
           scale.x, scale.y, screen.x, screen.y);
}

static std::string_view translate_queued_selection_marker(const SelectionMarkerVertices& marker,
                                                          CreatureVisualOffset worldOffset) noexcept {
  const auto offset = marker.projection.project(worldOffset);
  const auto current = selection_vertex_batch();
  const auto& batch = marker.batch;
  // Closing a native command advances first and clears pending, leaving its
  // vertices in the arena. Only an upload (or arena reuse) invalidates them.
  if (!current) return "batch-unavailable";
  if (!current->same_storage(batch)) return "storage-or-upload-changed";
  if (current->end() < batch.end() + marker.count) return "range-no-longer-queued";
  const std::size_t stride = batch.floating ? 32 : 20;
  auto* vertices = batch.vertices + stride * batch.end();
  const auto bytes = stride * marker.count;
  if (!core::is_writable_non_executable_memory(vertices, bytes)) return "range-not-writable";
  if (selection_vertex_fingerprint(vertices, bytes) != marker.fingerprint) return "vertices-reused";
  const int dx = offset.rounded_x(), dy = offset.rounded_y();
  if (!batch.floating) {
    if (!dx && !dy) return "applied";
    for (int i = 0; i < marker.count; ++i) {
      std::int16_t xy[2]{};
      std::memcpy(xy, vertices + stride * i, sizeof(xy));
      const int x = xy[0] + dx, y = xy[1] + dy;
      if (x < -32768 || x > 32767 || y < -32768 || y > 32767) return "coordinate-overflow";
    }
  }
  for (int i = 0; i < marker.count; ++i) {
    auto* point = vertices + stride * i;
    if (batch.floating) {
      float xy[2]{};
      std::memcpy(xy, point, sizeof(xy));
      xy[0] += static_cast<float>(offset.x);
      xy[1] += static_cast<float>(offset.y);
      std::memcpy(point, xy, sizeof(xy));
    } else {
      std::int16_t xy[2]{};
      std::memcpy(xy, point, sizeof(xy));
      xy[0] = static_cast<std::int16_t>(xy[0] + dx);
      xy[1] = static_cast<std::int16_t>(xy[1] + dy);
      std::memcpy(point, xy, sizeof(xy));
    }
  }
  return "applied";
}

static void record_selection_sprite_offset(CreatureVisualOffset offset, CreatureVisualCadence cadence) noexcept {
  auto* pass = g_selectionPass;
  const auto* actor = g_selectionRenderedActor;
  if (!pass || !actor || offset.zero()) return;
  for (std::size_t i = 0; i < pass->spriteCount; ++i) {
    if (pass->sprites[i].actor == actor) return;
  }
  if (pass->spriteCount < pass->sprites.size()) pass->sprites[pass->spriteCount++] = {actor, offset, cadence};
  for (std::size_t i = 0; i < pass->markerCount; ++i) {
    auto& marker = pass->markers[i];
    if (marker.actor != actor) continue;
    const auto result = translate_queued_selection_marker(marker, offset);
    marker.actor = nullptr;
    log_selection_marker_offset(actor, true, result, cadence, offset, marker.count,
                                marker.batch.floating ? "float" : "packed", marker.projection);
  }
}

static void detour_selection_marker(void* marker, void* vidMode, const game::CGameSprite* actor) {
  const auto* prior = std::exchange(g_selectionMarkerActor, actor);
  g_selectionMarkerHook.original()(marker, vidMode, actor);
  g_selectionMarkerActor = prior;
}

static void detour_selection_marker_draw(void* marker, void* vidMode, const void* infinity,
                                         const game::CPoint* world, int radiusX, int radiusY) {
  const auto original = g_selectionMarkerDrawHook.original();
  auto* pass = g_selectionPass;
  const auto* actor = g_selectionMarkerActor;
  if (!actor || !g_ctx || !g_ctx->manifest) {
    original(marker, vidMode, infinity, world, radiusX, radiusY);
    return;
  }
  if (!pass || !g_groundOverlayArea || infinity != &g_groundOverlayArea->m_cInfinity) {
    log_selection_marker_capture(actor, SelectionCaptureResult::OutsidePass, {}, {});
    original(marker, vidMode, infinity, world, radiusX, radiusY);
    return;
  }
  if (reinterpret_cast<const std::byte*>(world) != reinterpret_cast<const std::byte*>(actor) +
          g_ctx->manifest->worldOverlay.spritePosition) {
    log_selection_marker_capture(actor, SelectionCaptureResult::OtherAnchor, {}, {});
    original(marker, vidMode, infinity, world, radiusX, radiusY);
    return;
  }
  const auto start = selection_vertex_batch();
  const SelectionVisualPosition* positioned = nullptr;
  game::CPoint point{};
  CreatureVisualOffset residual{};
  for (std::size_t i = 0; i < pass->spriteCount; ++i) {
    const auto& visual = pass->sprites[i];
    if (visual.actor != actor) continue;
    if (!core::safe_read(world, point)) break;
    // Keep the native integer placement even if the draw flushes the batch.
    // At high zoom even the remaining fraction can span several screen pixels.
    const int dx = visual.offset.rounded_x(), dy = visual.offset.rounded_y();
    point.x += dx;
    point.y += dy;
    residual = {visual.offset.x - dx, visual.offset.y - dy};
    positioned = &visual;
    break;
  }
  SelectionProjectionCapture capture{.floating = start && start->floating};
  auto* previous = std::exchange(g_selectionProjection, start ? &capture : nullptr);
  original(marker, vidMode, infinity, positioned ? &point : world, radiusX, radiusY);
  g_selectionProjection = previous;
  if (start && !capture.sampled && creature_cadence_enabled()) {
    static std::atomic<bool> warned{false};
    if (!warned.exchange(true, std::memory_order_relaxed)) {
      LOG_INFO("Selection circle without viewport projection, retaining unit scale");
    }
  }
  if (positioned && (!start || residual.zero())) {
    log_selection_marker_capture(actor, SelectionCaptureResult::AlreadyPositioned, start, {});
    log_selection_marker_offset(actor, false, "applied", positioned->cadence, positioned->offset, 0,
                                !start ? "native" : start->floating ? "float" : "packed", capture.scale);
    return;
  }
  const auto end = selection_vertex_batch();
  auto result = SelectionCaptureResult::NoBatch;
  if (start && end) {
    if (!start->same_storage(*end)) {
      result = SelectionCaptureResult::BatchChanged;
    } else if (start->end() == end->end()) {
      result = SelectionCaptureResult::Empty;
    } else if (!positioned && pass->markerCount == pass->markers.size()) {
      result = SelectionCaptureResult::Full;
    } else {
      result = SelectionCaptureResult::InvalidRange;
      const int count = end->end() - start->end();
      if (count > 0 && count <= 4096) {
        const std::size_t stride = start->floating ? 32 : 20;
        const auto* points = start->vertices + stride * start->end();
        const auto bytes = stride * count;
        if (core::is_writable_non_executable_memory(points, bytes)) {
          const SelectionMarkerVertices captured{actor, *start, count,
              selection_vertex_fingerprint(points, bytes), capture.scale};
          if (positioned) {
            const auto moved = translate_queued_selection_marker(captured, residual);
            log_selection_marker_offset(actor, false, moved, positioned->cadence, positioned->offset, count,
                                        start->floating ? "float" : "packed", capture.scale);
            result = SelectionCaptureResult::AlreadyPositioned;
          } else {
            pass->markers[pass->markerCount++] = captured;
            result = SelectionCaptureResult::Captured;
          }
        }
      }
    }
  }
  log_selection_marker_capture(actor, result, start, end);
}

std::uintptr_t project_creature_render_position(std::uintptr_t argument, game::CPoint& projected) noexcept {
  const auto& sprite = g_interpolationSprite;
  if (sprite.offset.zero() || !argument ||
      !core::safe_read(reinterpret_cast<const void*>(argument), projected)) return argument;
  // The fifth animation Render argument is a pointer to a by-value CPoint.
  // Shift it before the native FX surface and WED clipping are calculated.
  projected.x += sprite.offset.rounded_x();
  projected.y += sprite.offset.rounded_y();
  record_selection_sprite_offset(sprite.offset, sprite.cadence);
  return reinterpret_cast<std::uintptr_t>(&projected);
}

bool creature_interpolation_enabled() noexcept {
  return g_ctx && g_ctx->manifest && g_ctx->cfg.enableCreatureSpriteInterpolation &&
      !g_interpolationSprite.disabled;
}

const core::CreatureInterpolationClock& creature_interpolation_clock() noexcept {
  const auto epoch = frame::frame_count();
  if (g_creatureInterpolationClock.needs_sample(epoch)) {
    g_creatureInterpolationClock.sample(epoch, frame::clock_ticks(), frame::clock_frequency());
  }
  return g_creatureInterpolationClock;
}

bool creature_interpolation_phase(std::uintptr_t cell, std::uint16_t animationId, std::uint16_t sequence,
                                  std::int16_t slot, const std::array<char, 8>& resref) noexcept {
  const auto& clock = creature_interpolation_clock();
  const auto now = clock.stamp();
  if (now.epoch == 0 || now.ticks <= 0) return false;
  if (g_interpolationCells.size() > 4096) g_interpolationCells.clear();
  auto [entry, created] = g_interpolationCells.try_emplace(cell);
  auto& state = entry->second;
  const auto slowSince = g_interpolationSprite.slowSince;
  const auto frequency = frame::clock_frequency();
  constexpr std::array<char, 8> kOtyughAttack{{'M', 'O', 'T', 'Y', 'G', '2'}};
  const bool shortAttackStart = animationId == kOtyughAnimation && slot == 0 && resref == kOtyughAttack;
  const bool discontinuity = (slowSince || shortAttackStart) &&
      (state.resref != resref || now.ticks - state.lastSeen > frequency / 4 ||
       now.ticks < state.lastSeen);
  if (created || state.sequence != sequence || state.slowSince != slowSince || discontinuity) {
    state = {.sequence = sequence, .slot = slot, .firstShown = now, .resref = resref,
             .slowSince = slowSince, .lastSeen = now.ticks};
    return false;
  }
  state.lastSeen = now.ticks;
  if (state.slot != slot) {
    state.slowInterval = slowSince ? core::creature_slow_interval(now.ticks - state.firstShown.ticks,
                                                                  frequency) : 0;
    state.resref = resref;
    state.slot = slot;
    state.firstShown = now;
    return false;
  }
  if (slowSince) {
    // Keep the catalogue's intermediate for the current native slot. Its BAM
    // geometry is tied to that slot, including on equipment layers. A long
    // native hold must not cycle back to the source before the next slot.
    return state.slowInterval > 0 && now.ticks - state.firstShown.ticks >= state.slowInterval / 2;
  }
  const auto phase = clock.phase_since(state.firstShown, shortAttackStart);
  return phase >= 1 && phase <= 2;
}

bool creature_cadence_budget() noexcept {
  const auto line = g_cadenceLines.fetch_add(1, std::memory_order_relaxed);
  if (line == kCadenceLineBudget) {
    LOG_INFO("CADENCE v1 budget exhausted after {} lines; tracing stopped", line);
  }
  return line < kCadenceLineBudget;
}

class CreatureInterpolationSpriteScope {
 public:
  CreatureInterpolationSpriteScope(const void* sprite, const void* area) noexcept
      : previous_(g_interpolationSprite) {
    g_interpolationSprite = {};
    if (!sprite || !creature_interpolation_enabled()) return;
    try {
      const auto* object = reinterpret_cast<const std::byte*>(sprite);
      game::ResrefBuffer actorResref{};
      if (game::read_runtime_resref(object + offsetof(game::CGameSprite, m_resref), actorResref) &&
          game::resref_view(actorResref) == "CHWRAITH") {
        // Its equipped Blur + Slow effects intentionally retain native cadence.
        // MXVT is shared with ordinary Xvarts, so exclude only this CRE.
        g_interpolationSprite.disabled = true;
        static std::atomic<bool> logged{false};
        if (!logged.exchange(true, std::memory_order_relaxed)) {
          LOG_INFO("MPFIX v16 CHWRAITH native pose and movement cadence; HD retained");
        }
        return;
      }
      const auto& manifest = *g_ctx->manifest;
      const auto& runtime = manifest.worldOverlay;
      const auto offset = runtime.spritePosition;
      std::int32_t actorId{};
      game::CPoint position{};
      if (!offset || !core::safe_read(object + 0x48, actorId) ||
          !core::safe_read(object + offset, position)) return;
      const auto& clock = creature_interpolation_clock();
      const auto now = clock.stamp();
      if (g_interpolationActors.size() > 4096) g_interpolationActors.clear();
      auto [entry, created] = g_interpolationActors.try_emplace(actorId);
      auto& actor = entry->second;
      const bool newActor = created || actor.owner != sprite || actor.area != area;
      if (newActor) actor = {.area = area, .owner = sprite};
      const auto frequency = frame::clock_frequency();
      if (frequency <= 0 || now.ticks <= 0 || !area) return;
      const auto animationOffset = manifest.creaturePosePrefetch.spriteAnimation;
      const auto animationIdOffset = manifest.areaAnimations.monsterAnimationId;
      const std::byte* animation{};
      std::uint16_t animationId{};
      const bool otyugh = animationOffset && animationIdOffset &&
          core::safe_read(object + animationOffset, animation) && animation &&
          core::safe_read(animation + animationIdOffset, animationId) && animationId == kOtyughAnimation;
      std::int32_t effectListCallAllowed{};
      std::uint32_t generalState{};
      constexpr std::uint32_t kStateSlowed = 0x10000;
      const bool slowed = runtime.spriteDerivedGeneralState && runtime.spriteTemporaryGeneralState &&
          runtime.spriteEffectListCallAllowed &&
          core::safe_read(object + runtime.spriteEffectListCallAllowed, effectListCallAllowed) &&
          core::safe_read(object + (effectListCallAllowed ? runtime.spriteDerivedGeneralState
                                                         : runtime.spriteTemporaryGeneralState),
                          generalState) &&
          (generalState & kStateSlowed) != 0;
      const int worldActive = read_world_active();
      if (worldActive < 0) {
        actor.motion = {};
        actor.slowPoseSince = 0;
        return;
      }
      g_interpolationSprite.cadence = slowed ? CreatureVisualCadence::Slowed :
          otyugh ? CreatureVisualCadence::Otyugh : CreatureVisualCadence::Walking;
      const auto sample = actor.motion.observe(position.x, position.y, now.ticks, frequency,
                                               worldActive == 1, g_interpolationSprite.cadence);
      const auto& segment = actor.motion.segment;
      if (slowed) {
        if (!actor.slowPoseSince || sample.reset) actor.slowPoseSince = now.epoch;
      } else if (sample.reset || sample.changed || !segment.pending(now.ticks)) {
        actor.slowPoseSince = 0;
      }
      g_interpolationSprite.slowSince = actor.slowPoseSince;
      // Share a single trajectory. Round only where the native ABI requires it.
      const auto offsetNow = segment.offset(now.ticks);
      g_interpolationSprite.offset = {segment.targetX - position.x + offsetNow.x,
                                      segment.targetY - position.y + offsetNow.y};
      if (slowed) {
        if (sample.changed && !sample.reset && creature_cadence_enabled()) {
          static std::atomic<unsigned> samples{};
          if (samples.fetch_add(1, std::memory_order_relaxed) < 48) {
            LOG_INFO("Slowed visual step: epoch={}, actor=0x{:X}, target=({}, {}), durationMs={:.2f}",
                     now.epoch, reinterpret_cast<std::uintptr_t>(sprite), position.x, position.y,
                     1000.0 * segment.duration / frequency);
          }
        }
        static std::atomic<bool> logged{false};
        if (!logged.exchange(true, std::memory_order_relaxed)) {
          LOG_INFO("Slowed creature cadence: confirmed positions and timed HD intermediate poses");
        }
      } else if (otyugh) {
        static std::atomic<bool> logged{false};
        if (!logged.exchange(true, std::memory_order_relaxed)) {
          LOG_INFO("Otyugh 0x7F08 movement: confirmed positions, standard HD pose cadence");
        }
      }
    } catch (...) {
    }
  }
  ~CreatureInterpolationSpriteScope() { g_interpolationSprite = previous_; }
  CreatureInterpolationSpriteScope(const CreatureInterpolationSpriteScope&) = delete;
  CreatureInterpolationSpriteScope& operator=(const CreatureInterpolationSpriteScope&) = delete;

 private:
  CreatureInterpolationSprite previous_;
};

class CreatureCadenceSpriteScope {
 public:
  explicit CreatureCadenceSpriteScope(const void* sprite) noexcept : previous_(g_cadenceSprite) {
    g_cadenceSprite = {};
    if (!sprite || !creature_cadence_enabled()) return;
    try {
      const auto* object = reinterpret_cast<const std::byte*>(sprite);
      const auto offset = g_ctx->manifest->worldOverlay.spritePosition;
      CreatureCadenceSprite current{};
      if (!offset || !core::safe_read(object + 0x48, current.actorId) ||
          !core::safe_read(object + offset, current.position)) return;
      current.valid = true;
      g_cadenceSprite = current;
      const auto frequency = frame::clock_frequency();
      const auto now = frame::clock_ticks();
      const auto epoch = frame::frame_count();
      if (frequency <= 0) return;
      std::lock_guard lock(g_cadenceMutex);
      if (g_cadenceActors.size() > 4096) g_cadenceActors.clear();
      auto [entry, created] = g_cadenceActors.try_emplace(current.actorId);
      auto& actor = entry->second;
      if (!created && actor.position.x == current.position.x &&
          actor.position.y == current.position.y) return;
      if (!created && creature_cadence_budget()) {
        LOG_INFO("CADENCE v1 pos: actor={}, x={}, y={}, dx={}, dy={}, dtMs={:.2f}, frames={}, "
                 "world={}",
                 current.actorId, current.position.x, current.position.y,
                 current.position.x - actor.position.x, current.position.y - actor.position.y,
                 static_cast<double>(now - actor.ticks) * 1000.0 / static_cast<double>(frequency),
                 epoch - actor.epoch, read_world_active());
      }
      actor = {.position = current.position, .ticks = now, .epoch = epoch};
    } catch (...) {
    }
  }
  ~CreatureCadenceSpriteScope() { g_cadenceSprite = previous_; }
  CreatureCadenceSpriteScope(const CreatureCadenceSpriteScope&) = delete;
  CreatureCadenceSpriteScope& operator=(const CreatureCadenceSpriteScope&) = delete;

 private:
  CreatureCadenceSprite previous_;
};

void trace_creature_cadence_cell(void* animation, CreatureSpriteOwner owner) noexcept {
  if (!animation || !creature_cadence_enabled()) return;
  try {
    const auto& runtime = g_ctx->manifest->areaAnimations;
    const auto base = reinterpret_cast<std::uintptr_t>(animation);
    std::uint16_t animationId = 0;
    void* cell = nullptr;
    const auto cellOffset = owner == CreatureSpriteOwner::Character
                                ? runtime.characterCurrentCell : runtime.monsterCurrentCell;
    if (!core::safe_read(reinterpret_cast<const void*>(base + runtime.monsterAnimationId),
                         animationId) ||
        !core::safe_read(reinterpret_cast<const void*>(base + cellOffset), cell) || !cell) return;
    const auto cellBase = reinterpret_cast<std::uintptr_t>(cell);
    std::array<char, 8> resref{};
    std::int16_t slot = -1;
    std::uint16_t sequence = 0;
    std::int32_t playback = -1;
    if (!core::safe_read(reinterpret_cast<const void*>(cellBase + runtime.vidCellResref), resref) ||
        !core::safe_read(reinterpret_cast<const void*>(cellBase + runtime.vidCellCurrentFrame), slot) ||
        !core::safe_read(reinterpret_cast<const void*>(cellBase + runtime.vidCellCurrentSequence),
                         sequence)) return;
    if (const auto playbackOffset = g_ctx->manifest->itemIcons.vidCellPlaybackMode) {
      (void)core::safe_read(reinterpret_cast<const void*>(cellBase + playbackOffset), playback);
    }
    const auto frequency = frame::clock_frequency();
    const auto now = frame::clock_ticks();
    const auto epoch = frame::frame_count();
    if (frequency <= 0) return;
    const auto sprite = g_cadenceSprite;
    std::lock_guard lock(g_cadenceMutex);
    if (g_cadenceCells.size() > 4096) g_cadenceCells.clear();
    auto [entry, created] = g_cadenceCells.try_emplace(cellBase);
    auto& previous = entry->second;
    if (!created && previous.sequence == sequence && previous.slot == slot) return;
    if (creature_cadence_budget()) {
      LOG_INFO("CADENCE v1 slot: cell=0x{:X}, actor={}, owner={}, animation=0x{:04X}, resref={}, "
               "sequence={}, slot={}, playback={}, previousSequence={}, previousSlot={}, "
               "dtMs={:.2f}, frames={}, x={}, y={}, dx={}, dy={}, world={}, created={}",
               cellBase, sprite.valid ? sprite.actorId : -1, creature_sprite_owner_label(owner),
               animationId, effect_animation_resref_name(resref), sequence, slot, playback,
               previous.sequence, previous.slot,
               created ? 0.0 : static_cast<double>(now - previous.ticks) * 1000.0 /
                                   static_cast<double>(frequency),
               created ? 0 : epoch - previous.epoch, sprite.position.x, sprite.position.y,
               created ? 0 : sprite.position.x - previous.position.x,
               created ? 0 : sprite.position.y - previous.position.y, read_world_active(),
               created);
    }
    previous = {.sequence = sequence, .slot = slot, .ticks = now, .epoch = epoch,
                .position = sprite.position};
  } catch (...) {
  }
}

std::atomic<std::uint64_t> g_requestedAreaTimelineGeneration{1};
std::uint64_t g_activeAreaTimelineGeneration{};
core::AreaAnimationTimelineClock g_areaTimelineClock;
bool g_areaTimelineActivationLogged{};
std::atomic<std::uint64_t> g_requestedEffectTimelineGeneration{1};
std::uint64_t g_activeEffectTimelineGeneration{};
core::AreaAnimationTimelineClock g_effectTimelineClock;
std::mutex g_effectTimelineMutex;
bool g_effectTimelineActivationLogged{};

void request_area_timeline_generation() noexcept {
  g_requestedAreaTimelineGeneration.fetch_add(1, std::memory_order_release);
}

void request_effect_timeline_generation() noexcept {
  effect_animation_x4::begin_session();
  g_requestedEffectTimelineGeneration.fetch_add(1, std::memory_order_release);
}

bool projectile_motion_active(std::uintptr_t timeStopOffset, std::int32_t objectId) noexcept {
  const auto* game = reinterpret_cast<const std::byte*>(g_ctx->infGame.load(std::memory_order_relaxed));
  std::array<std::int32_t, 2> timeStop{};
  return read_world_active() > 0 && game &&
      core::safe_read(game + timeStopOffset, timeStop) &&
      (timeStop[0] == 0 || timeStop[1] == objectId);
}

struct ChainProjectile {
  void* object{};
  void* area{};
  core::ProjectilePosition position{};
  core::ProjectilePoint target{};
  std::int32_t targetId{-1};
  std::int16_t speed{};
  std::uint16_t missile{};
  bool arrived{};
};

bool read_chain_projectile(std::int32_t id, ChainProjectile& projectile) noexcept {
  if (!g_chainObjectLookup || id == -1 || g_chainObjectLookup(id, &projectile.object) != 0 ||
      !projectile.object) return false;
  const auto& runtime = g_ctx->manifest->effectAnimations;
  const auto& motion = runtime.projectileMotion;
  const auto& chain = runtime.chainMotion;
  const auto* base = static_cast<const std::byte*>(projectile.object);
  std::uintptr_t vtable{};
  if (!core::safe_read(base, vtable) ||
      !core::safe_read(base + chain.missileId, projectile.missile)) return false;
  if (projectile.missile == chain.rootMissile && vtable == g_projectileMotionContract.areaVtable) {
    std::uint32_t arrived{};
    if (!core::safe_read(base + motion.areaArrived, arrived)) return false;
    projectile.arrived = arrived != 0;
  } else if (projectile.missile != chain.bounceMissile || vtable != g_projectileMotionContract.bamVtable) {
    return false;
  }
  return core::safe_read(base + motion.area, projectile.area) && projectile.area &&
      core::safe_read(base + runtime.projectilePosition, projectile.position) &&
      core::safe_read(base + chain.targetPosition, projectile.target) &&
      core::safe_read(base + chain.targetId, projectile.targetId) &&
      core::safe_read(base + motion.nativeSpeed, projectile.speed) && projectile.speed > 0;
}

static std::int32_t detour_chain_trail_emit(void* resource, void* area, const core::ProjectilePoint* position,
    std::int32_t ownerId, const core::ProjectilePoint* origin, int height, int attach, int duration) {
  const auto original = g_chainTrailEmitHook.original();
  const auto caller = reinterpret_cast<std::uintptr_t>(_ReturnAddress());
  const auto wrapperId = original(resource, area, position, ownerId, origin, height, attach, duration);
  if (!g_ctx || caller != g_chainTrailEmitReturn || wrapperId == -1) return wrapperId;
  ChainProjectile projectile{};
  if (!read_chain_projectile(ownerId, projectile) || projectile.area != area || projectile.arrived)
    return wrapperId;

  // The BAM branch adds a single CVEFVidCell object ID to the wrapper's child list.
  const auto& chain = g_ctx->manifest->effectAnimations.chainMotion;
  void* wrapper{};
  const std::byte* tail{};
  std::uint32_t childCount{};
  std::int32_t headId{-1};
  if (g_chainObjectLookup(wrapperId, &wrapper) != 0 || !wrapper ||
      !core::safe_read(static_cast<const std::byte*>(wrapper) + chain.childListCount, childCount) ||
      childCount != 1 ||
      !core::safe_read(static_cast<const std::byte*>(wrapper) + chain.childListTail, tail) || !tail ||
      !core::safe_read(tail + chain.childListNodeId, headId) || headId == -1) return wrapperId;

  const auto session = g_requestedEffectTimelineGeneration.load(std::memory_order_acquire);
  const auto epoch = frame::frame_count();
  auto track = std::find_if(g_chainFronts.begin(), g_chainFronts.end(), [&](const ChainFront& front) {
    return front.projectileId == ownerId && front.projectile == projectile.object &&
        front.area == area && front.session == session;
  });
  if (track == g_chainFronts.end()) {
    track = std::min_element(g_chainFronts.begin(), g_chainFronts.end(),
        [](const ChainFront& a, const ChainFront& b) { return a.lastEpoch < b.lastEpoch; });
    *track = {.projectile = projectile.object, .area = area, .session = session, .lastEpoch = epoch,
              .projectileId = ownerId};
    if (g_projectilePositionTraceEnabled)
      LOG_INFO("CHAIN_FRONT_LEG objectId={} missile={} targetId={}", ownerId, projectile.missile,
               projectile.targetId);
  }
  track->head.emit(headId, epoch);
  track->lastEpoch = epoch;
  return wrapperId;
}

bool prepare_chain_front(void* vvc, ProjectileMotionScope& scope) noexcept {
  if (!g_chainObjectLookup || !vvc || !frame::boundary_available()) return false;
  const auto& runtime = g_ctx->manifest->effectAnimations;
  const auto& motion = runtime.projectileMotion;
  const auto* base = static_cast<const std::byte*>(vvc);
  const auto session = g_requestedEffectTimelineGeneration.load(std::memory_order_acquire);
  const auto epoch = frame::frame_count();
  std::int32_t headId{-1};
  if (!runtime.vvcTracePosition || !core::safe_read(base + motion.objectId, headId) ||
      headId == -1 || !epoch) return false;
  auto track = std::find_if(g_chainFronts.begin(), g_chainFronts.end(), [&](ChainFront& front) {
    if (front.session != session) return false;
    front.head.advance(epoch);
    return front.head.active == headId || front.head.pending == headId;
  });
  if (track == g_chainFronts.end()) return false;
  void* area{};
  core::ProjectilePosition cellPosition{};
  if (!core::safe_read(base + motion.area, area) || area != track->area ||
      !core::safe_read(base + runtime.vvcTracePosition, cellPosition)) return false;
  track->lastEpoch = epoch;
  if (track->head.pending == headId) {
    // The native VVC can take a few frames to start drawing. Keep the
    // current front moving until the pending cell has actually drawn.
    scope.pendingChainHead = &track->head;
    return true;
  }
  if (!track->finished) {
    ChainProjectile projectile{};
    const bool live = read_chain_projectile(track->projectileId, projectile) &&
        projectile.object == track->projectile && projectile.area == area;
    if (!live || projectile.arrived) {
      if (!track->initialized) return false;
      // The authoritative arrival has already happened. The last visible cell
      // rests at the impact point when the final step was known.
      if (track->terminal) track->visual = track->terminalPosition;
      else if (live) track->visual = {projectile.position.x, projectile.position.y, cellPosition.z};
      track->finished = true;
    } else {
      track->latestNative = projectile.position;
      track->terminal = projectile.targetId != -1 &&
          core::chain_target_within_step(projectile.position, projectile.target, projectile.speed);
      track->terminalPosition = {projectile.target.x, projectile.target.y, cellPosition.z};
      const core::ProjectilePosition nativeTrailPoint{
          projectile.position.x, projectile.position.y, cellPosition.z};
      core::ProjectilePositionObservation observation{
          .instance = reinterpret_cast<std::uintptr_t>(projectile.object),
          .area = reinterpret_cast<std::uintptr_t>(area),
          .objectIdentity = static_cast<std::uint64_t>(static_cast<std::uint32_t>(track->projectileId)) + 1,
          .session = session, .epoch = epoch, .ticks = frame::clock_ticks(),
          .frequency = frame::clock_frequency(),
          .native = track->terminal ? track->terminalPosition : nativeTrailPoint,
          .nativeStepLimit = 2 * projectile.speed + 2,
          .active = projectile_motion_active(motion.timeStop, track->projectileId),
          .tracksAttachedPoint = true, .continuousRetarget = true};
      if (!track->initialized) {
        // On the first visible image the emitted cell is at the previous native point.
        auto seed = observation;
        --seed.epoch;
        seed.ticks -= seed.frequency / 60;
        seed.native = cellPosition;
        (void)g_chainFrontMotion.sample(seed);
        track->initialized = true;
      }
      track->visual = g_chainFrontMotion.sample(observation);
    }
  }
  scope.delta = {track->visual.x - cellPosition.x,
                 track->visual.y - cellPosition.y - (track->visual.z - cellPosition.z)};
  scope.heightDelta = track->visual.z - cellPosition.z;
  scope.chainFront = &*track;
  return true;
}

core::ProjectilePosition projectile_visual_delta(void* projectile, void* cell) noexcept {
  if (!g_projectileMotionContract.bamVtable || !projectile || !cell ||
      !frame::boundary_available()) return {};
  const auto& runtime = g_ctx->manifest->effectAnimations;
  const auto& motion = runtime.projectileMotion;
  const auto* base = static_cast<const std::byte*>(projectile);
  std::uintptr_t vtable{};
  if (!core::safe_read(base, vtable) || !vtable) return {};
  const bool cow = vtable == g_projectileMotionContract.cowVtable;
  const bool areaProjectile = vtable == g_projectileMotionContract.areaVtable;
  if (!cow && !areaProjectile && vtable != g_projectileMotionContract.bamVtable &&
      vtable != g_projectileMotionContract.multiVtable) return {};

  std::uint32_t travelDrawing{}, flags{};
  std::uint8_t renderMode{};
  // Modes 0 and 1 submit and clip the BAM at the same anchor; mode 2 skips clipping.
  if (!core::safe_read(base + motion.hasTravelDrawing, travelDrawing) || !travelDrawing ||
      !core::safe_read(base + motion.renderMode, renderMode) || renderMode > 1 ||
      !core::safe_read(base + motion.extendedFlags, flags) ||
      (flags & core::kSpecialProjectilePathFlags)) return {};
  if (areaProjectile) {
    std::uint32_t arrived{};
    if (!core::safe_read(base + motion.areaArrived, arrived) || arrived) return {};
  }
  const bool comet = (flags & core::kProjectileCometFlag) != 0;
  if (comet && !areaProjectile) return {};
  const bool interpolateHeight = comet || cow;
  if (interpolateHeight) {
    // This renderer projects height into the anchor for a single travel sprite.
    // Layered projectiles need independent height offsets for their ground layers.
    std::uint32_t halo{}, shadow{};
    if (!motion.drawsHalo || !motion.drawsShadow ||
        !core::safe_read(base + motion.drawsHalo, halo) || halo ||
        !core::safe_read(base + motion.drawsShadow, shadow) || shadow) return {};
  }

  std::uintptr_t area{};
  std::int32_t objectId{};
  std::int16_t speed{};
  core::ProjectilePosition native{};
  if (!core::safe_read(base + motion.area, area) || !area ||
      !core::safe_read(base + motion.objectId, objectId) || objectId == -1 ||
      !core::safe_read(base + runtime.projectilePosition, native) ||
      !core::safe_read(base + motion.nativeSpeed, speed) || speed <= 0) return {};
  if (!interpolateHeight) native.z = 0;

  const auto visual = g_projectileMotion.sample({
      .instance = reinterpret_cast<std::uintptr_t>(projectile), .area = area,
      .objectIdentity = static_cast<std::uint64_t>(static_cast<std::uint32_t>(objectId)) + 1,
      .session = g_requestedEffectTimelineGeneration.load(std::memory_order_acquire),
      .epoch = frame::frame_count(), .ticks = frame::clock_ticks(), .frequency = frame::clock_frequency(),
      .native = native, .nativeStepLimit = static_cast<int>(speed) + 2,
      .active = projectile_motion_active(motion.timeStop, objectId),
      .canRicochet = (flags & core::kProjectileRicochetFlag) != 0,
  });
  return {visual.x - native.x, visual.y - native.y, visual.z - native.z};
}

template <std::size_t Index>
static void detour_beam_render(void* thisPtr, std::uintptr_t drawFlags, void* renderContext) {
  const auto original = g_beamRenderHooks[Index].original();
  if (!thisPtr || !g_ctx || !frame::boundary_available()) {
    original(thisPtr, drawFlags, renderContext);
    return;
  }
  const auto& runtime = g_ctx->manifest->effectAnimations;
  const auto& nativeMotion = runtime.projectileMotion;
  const auto& beam = runtime.beamMotion;
  const auto* object = static_cast<const std::byte*>(thisPtr);
  void* area{};
  std::int32_t objectId{}, heightDifference{};
  std::uint8_t segmentCount{}, groundLayer{};
  core::ProjectilePosition source{};
  core::ProjectilePoint fixedOrigin{}, fixedStep{};
  if (!core::safe_read(object + nativeMotion.area, area) || !area ||
      !core::safe_read(object + nativeMotion.objectId, objectId) || objectId == -1 ||
      !core::safe_read(object + runtime.projectilePosition, source) ||
      !core::safe_read(object + beam.renderers[Index].segmentCount, segmentCount) || segmentCount < 2 ||
      !core::safe_read(object + beam.groundLayer, groundLayer) ||
      !core::safe_read(object + beam.fixedOrigin, fixedOrigin) ||
      !core::safe_read(object + beam.fixedStep, fixedStep) ||
      !core::safe_read(object + beam.heightDifference, heightDifference)) {
    original(thisPtr, drawFlags, renderContext);
    return;
  }
  const core::ProjectilePoint sourceXY{source.x, source.y};
  const int projectedHeight = g_beamGroundOffset(area, &sourceXY, groundLayer) - source.z;
  const core::ProjectilePoint start{source.x, source.y + projectedHeight};
  const auto end = core::beam_last_anchor(fixedOrigin, fixedStep, segmentCount - 1,
                                          projectedHeight, heightDifference);
  // A beam can turn with its target. Rebase on jumps larger than nearby actors
  // can normally move in one simulation step.
  core::ProjectilePositionObservation observation{
      .instance = reinterpret_cast<std::uintptr_t>(thisPtr),
      .area = reinterpret_cast<std::uintptr_t>(area),
      .objectIdentity = 2 * static_cast<std::uint64_t>(static_cast<std::uint32_t>(objectId)) + 1,
      .session = g_requestedEffectTimelineGeneration.load(std::memory_order_acquire),
      .epoch = frame::frame_count(), .ticks = frame::clock_ticks(), .frequency = frame::clock_frequency(),
      .native = {start.x, start.y}, .nativeStepLimit = 64,
      .active = projectile_motion_active(nativeMotion.timeStop, objectId), .tracksAttachedPoint = true};
  const auto startVisual = g_beamMotion.sample(observation);
  ++observation.objectIdentity;
  observation.native = {end.x, end.y};
  const auto endVisual = g_beamMotion.sample(observation);

  ProjectileMotionScope motion{};
  motion.beam = &g_beamRenderContracts[Index];
  motion.beamGeometry = {start, end, {startVisual.x - start.x, startVisual.y - start.y},
                        {endVisual.x - end.x, endVisual.y - end.y}};
  auto* previousMotion = g_projectileMotionScope;
  g_projectileMotionScope = (motion.beamGeometry.startDelta != core::ProjectilePoint{} ||
                             motion.beamGeometry.endDelta != core::ProjectilePoint{}) ? &motion : nullptr;
  original(thisPtr, drawFlags, renderContext);
  g_projectileMotionScope = previousMotion;
}

bool observe_spimpfr_owner(void* instance, void* cell,
                           const std::array<char, 8>& resref) noexcept {
  constexpr std::array<char, 8> target{{'S','P','I','M','P','F','R','\0'}};
  if (resref != target || !instance || !cell || !g_ctx || !g_ctx->manifest) return false;
  const auto& runtime = g_ctx->manifest->areaAnimations;
  std::int16_t slot = -1, sequence = -1;
  (void)core::safe_read(static_cast<const std::byte*>(cell) + runtime.vidCellCurrentFrame, slot);
  (void)core::safe_read(static_cast<const std::byte*>(cell) + runtime.vidCellCurrentSequence, sequence);
  g_spimpfrTraceSequence = sequence;
  g_spimpfrPresentationTrace.owner(reinterpret_cast<std::uintptr_t>(instance),
      g_requestedEffectTimelineGeneration.load(std::memory_order_acquire), sequence,
      slot, frame::frame_count());
  return true;
}

void select_area_timeline_frame(void* instance, int worldActive,
                                ResolvedAreaAnimationFrame& resolved) noexcept {
  if (!instance || !resolved.registry.timeline.enabled || !frame::boundary_available()) return;
  try {
    const auto frequency = frame::clock_frequency();
    const auto now = frame::clock_ticks();
    const auto epoch = frame::frame_count();
    if (frequency <= 0 || now <= 0 || epoch == 0) return;

    const auto generation =
        g_requestedAreaTimelineGeneration.load(std::memory_order_acquire);
    if (generation != g_activeAreaTimelineGeneration) {
      g_areaTimelineClock.begin_area(generation);
      g_activeAreaTimelineGeneration = generation;
    }

    const auto& timing = resolved.registry.timeline;
    const auto selection = g_areaTimelineClock.select(
        {.instance = reinterpret_cast<std::uintptr_t>(instance),
         .resref = resolved.resref,
         .sequence = resolved.sequence,
         .nativeSlot = resolved.slot,
         .presentationEpoch = epoch,
         .clockTicks = now,
         .ticksPerSecond = frequency,
         .worldActive = worldActive,
         .nativeFpsNumerator = timing.nativeFpsNumerator,
         .nativeFpsDenominator = timing.nativeFpsDenominator,
         .targetFpsNumerator = timing.targetFpsNumerator,
         .targetFpsDenominator = timing.targetFpsDenominator,
         .timelinePhaseCount = timing.phaseCount});
    if (!selection.valid) return;
    area_animation_x4::FrameHandle timelineFrame{};
    if (!area_animation_x4::resolve_timeline_frame(resolved.registry, resolved.sequence,
                                                    selection.phase, timelineFrame)) {
      return;
    }
    resolved.handle = timelineFrame;
    resolved.timelinePhase = static_cast<int>(selection.phase);
    if (!g_areaTimelineActivationLogged) {
      g_areaTimelineActivationLogged = true;
      LOG_INFO(
          "Area-animation TimedTimeline active: native={}/{}, target={}/{}, phases={}, "
          "QPC pause-aware scheduler with native fallback",
          timing.nativeFpsNumerator, timing.nativeFpsDenominator,
          timing.targetFpsNumerator, timing.targetFpsDenominator, timing.phaseCount);
    }
  } catch (...) {
    // The exact native frame selected by the registry remains the fallback.
  }
}

void select_effect_timeline_frame(void* instance, int worldActive, int logicalWidth,
                                  int logicalHeight,
                                  ResolvedEffectAnimationFrame& resolved) noexcept {
  if (!instance || !resolved.timeline.enabled || !frame::boundary_available()) return;
  const auto lookupSize=core::effect_frame_lookup_size(resolved.resref,logicalWidth,logicalHeight);
  logicalWidth=lookupSize[0];logicalHeight=lookupSize[1];
  try {
    const auto frequency = frame::clock_frequency();
    const auto now = frame::clock_ticks();
    const auto epoch = frame::frame_count();
    if (frequency <= 0 || now <= 0 || epoch == 0) return;
    const auto generation =
        g_requestedEffectTimelineGeneration.load(std::memory_order_acquire);
    const auto serial = effect_animation_x4::occurrence_serial(
        reinterpret_cast<std::uintptr_t>(g_effectAnimationCell));
    if (g_ctx && g_ctx->cfg.enableEffectAnimationStreaming && !serial) return;
    std::unique_lock clockLock(g_effectTimelineMutex);
    if (generation != g_activeEffectTimelineGeneration) {
      g_effectTimelineClock.begin_area(generation);
      g_activeEffectTimelineGeneration = generation;
    }
    const auto selection = g_effectTimelineClock.select(
        {.instance = reinterpret_cast<std::uintptr_t>(instance),
         .resref = resolved.resref,
         .sequence = resolved.sequence,
         .nativeSlot = resolved.slot,
         .presentationEpoch = epoch,
         .clockTicks = now,
         .ticksPerSecond = frequency,
         .worldActive = worldActive,
         .nativeFpsNumerator = resolved.timeline.nativeFpsNumerator,
         .nativeFpsDenominator = resolved.timeline.nativeFpsDenominator,
         .targetFpsNumerator = resolved.timeline.targetFpsNumerator,
         .targetFpsDenominator = resolved.timeline.targetFpsDenominator,
         .timelinePhaseCount = resolved.timeline.phaseCount,
         .roundToPresentation = true,
         .occurrenceSerial = serial});
    clockLock.unlock();
    if (!selection.valid) return;
    effect_animation_x4::FrameHandle timelineFrame{};
    if (!effect_animation_x4::resolve_timeline_frame(
            resolved.resref, resolved.sequence, selection.phase, logicalWidth, logicalHeight,
            timelineFrame, resolved.onceProfile)) {
      return;
    }
    resolved.handle = timelineFrame;
    resolved.timelinePhase = static_cast<int>(selection.phase);
    g_effectAnimationDiagnostics.timelineResolved.fetch_add(1, std::memory_order_relaxed);
    log_effect_animation_diagnostic_once(
        resolved.resref, kEffectDiagnosticTimelineResolved, "timeline-resolved",
        resolved.sequence, resolved.slot, resolved.timelinePhase, logicalWidth,
        logicalHeight);
    if (!g_effectTimelineActivationLogged) {
      g_effectTimelineActivationLogged = true;
      if (!effect_animation_x4::streaming()) LOG_INFO(
          "Effect TimedTimeline active: native={}/{}, target={}/{}, phases={}, "
          "QPC pause-aware scheduler with native fallback",
          resolved.timeline.nativeFpsNumerator, resolved.timeline.nativeFpsDenominator,
          resolved.timeline.targetFpsNumerator, resolved.timeline.targetFpsDenominator,
          resolved.timeline.phaseCount);
    }
  } catch (...) {
    // The native frame selected during CVidCell render remains authoritative fallback.
  }
}

bool validate_area_animation_runtime(AppContext& ctx, const char* label) noexcept {
  if (!ctx.manifest || !ctx.manifest->areaAnimations.enabled) {
    LOG_WARN("{} composition hook is unavailable for build {}", label,
             ctx.manifest ? ctx.manifest->buildId : "<none>");
    return false;
  }
  const auto module = core::get_module_span(nullptr);
  if (!module) {
    LOG_WARN("{} composition hook skipped: game module span is unavailable", label);
    return false;
  }
  const auto& runtime = ctx.manifest->areaAnimations;
  const std::array<std::uintptr_t, 6> rvas{{
      runtime.gameStaticRenderBam,
      runtime.vidCellRenderTexture,
      runtime.drawDeleteTexture,
      runtime.drawGenTexture,
      runtime.drawGetRenderer,
      runtime.texImage,
  }};
  for (std::size_t index = 0; index < rvas.size(); ++index) {
    if (!matches_pattern_at_rva(*module, rvas[index], runtime.signatures[index])) {
      LOG_WARN("{} composition hook skipped: signature {} differs at RVA 0x{:X}", label,
               index, rvas[index]);
      return false;
    }
  }
  if (runtime.glTextureState > module->size ||
      sizeof(std::uint32_t) > module->size - runtime.glTextureState) {
    LOG_WARN("{} composition hook skipped: GL texture state is outside the module", label);
    return false;
  }
  constexpr auto kRealizedPaletteBytes = sizeof(std::uint32_t) * 256;
  if (runtime.realizedPalette > module->size ||
      kRealizedPaletteBytes > module->size - runtime.realizedPalette) {
    LOG_WARN("{} composition hook skipped: realized palette is outside the module", label);
    return false;
  }
  return true;
}

bool validate_creature_sprite_palette_runtime(AppContext& ctx,
                                              const core::ModuleSpan& module) noexcept {
  if (!ctx.manifest) return false;
  const auto& runtime = ctx.manifest->areaAnimations;
  if (!matches_pattern_at_rva(module, runtime.vidPaletteRealize, runtime.signatures[7])) {
    LOG_WARN(
        "Creature sprite xN hook skipped: CVidPalette::Realize signature differs at "
        "RVA 0x{:X}",
        runtime.vidPaletteRealize);
    return false;
  }
  if (!matches_pattern_at_rva(module, runtime.vidPaletteRealizeCallsite,
                              runtime.signatures[8])) {
    LOG_WARN(
        "Creature sprite xN hook skipped: owner palette callsite signature differs at "
        "RVA 0x{:X}",
        runtime.vidPaletteRealizeCallsite);
    return false;
  }
  for (std::size_t index = 0; index < runtime.glTextureTableReferences.size(); ++index) {
    if (!matches_pattern_at_rva(module, runtime.glTextureTableReferences[index],
                                runtime.signatures[10 + index])) {
      LOG_WARN(
          "Creature sprite xN hook skipped: engine texture-table reference {} "
          "differs at RVA 0x{:X}",
          index, runtime.glTextureTableReferences[index]);
      return false;
    }
  }
  if (!matches_pattern_at_rva(module, runtime.glTextureSecondarySelectorReference,
                              runtime.signatures[13])) {
    LOG_WARN(
        "Creature sprite xN hook skipped: engine secondary-texture selector "
        "differs at RVA 0x{:X}",
        runtime.glTextureSecondarySelectorReference);
    return false;
  }
  std::uint8_t secondaryFieldOffset = 0;
  if (!core::safe_read(module.base + runtime.glTextureSecondarySelectorReference + 5,
                       secondaryFieldOffset) ||
      secondaryFieldOffset != 0x24) {
    LOG_WARN(
        "Creature sprite xN hook skipped: engine secondary-texture selector no "
        "longer reads descriptor field +0x24");
    return false;
  }
  constexpr auto kPaletteBytes = sizeof(std::uint32_t) * 256;
  constexpr auto kEncodingBytes = sizeof(area_animation_x4::NativePixelEncoding);
  constexpr auto kTextureDescriptorStride = std::size_t{0x28};
  constexpr auto kTextureDescriptorCount = std::size_t{512};
  constexpr auto kTextureTableBytes = kTextureDescriptorStride * kTextureDescriptorCount;
  const auto moduleBase = reinterpret_cast<std::uintptr_t>(module.base);
  const auto* paletteAddress = reinterpret_cast<const void*>(moduleBase + runtime.realizedPalette);
  const auto* encodingAddress =
      reinterpret_cast<const void*>(moduleBase + runtime.nativeTextureFormat);
  const auto* textureTableAddress =
      reinterpret_cast<const void*>(moduleBase + runtime.glTextureTable);
  if (!core::is_read_write_non_executable_section(module, runtime.realizedPalette,
                                                   kPaletteBytes) ||
      !core::is_writable_non_executable_memory(paletteAddress, kPaletteBytes)) {
    LOG_WARN(
        "Creature sprite xN hook skipped: realized palette RVA 0x{:X} is not a "
        "writable non-executable data span",
        runtime.realizedPalette);
    return false;
  }
  if (!core::is_read_write_non_executable_section(module, runtime.nativeTextureFormat,
                                                   kEncodingBytes) ||
      !core::is_writable_non_executable_memory(encodingAddress, kEncodingBytes)) {
    LOG_WARN(
        "Creature sprite xN hook skipped: native pixel encoding globals are not a "
        "writable non-executable data span");
    return false;
  }
  if (!core::is_read_write_non_executable_section(module, runtime.glTextureTable,
                                                   kTextureTableBytes) ||
      !core::is_writable_non_executable_memory(textureTableAddress,
                                               kTextureTableBytes)) {
    LOG_WARN(
        "Creature sprite xN hook skipped: engine texture descriptor table is not a "
        "writable non-executable data span");
    return false;
  }

  constexpr std::array<std::uintptr_t, 3> kExpectedTableOffsets{{0x28, 0x00, 0x0D}};
  for (std::size_t index = 0; index < runtime.glTextureTableReferences.size(); ++index) {
    const auto* instruction =
        module.base + runtime.glTextureTableReferences[index];
    std::int32_t displacement = 0;
    if (!core::safe_read(instruction + 3, displacement) ||
        instruction + 7 + displacement !=
            module.base + runtime.glTextureTable + kExpectedTableOffsets[index]) {
      LOG_WARN(
          "Creature sprite xN hook skipped: engine texture-table reference {} no "
          "longer resolves to the manifested descriptor field",
          index);
      return false;
    }
  }

  const auto* callsite = module.base + runtime.vidPaletteRealizeCallsite;
  std::int32_t paletteDisplacement = 0;
  if (!core::safe_read(callsite + 3, paletteDisplacement)) return false;
  const auto* callsitePalette = callsite + 7 + paletteDisplacement;
  const auto* callTarget = core::rel32_target_checked(callsite + 13, 0xE8, 1, 5);
  if (callsitePalette != module.base + runtime.realizedPalette ||
      callTarget != module.base + runtime.vidPaletteRealize) {
    LOG_WARN(
        "Creature sprite xN hook skipped: palette owner callsite no longer targets the "
        "manifest scratch/Realize pair");
    return false;
  }
  return true;
}

bool prepare_area_animation_composition_hooks(AppContext& ctx) noexcept {
  // With per-area packs nothing is resident until the first LoadArea, so readiness
  // cannot gate installation. The render path already fails closed: resolve_frame()
  // returns false while no pack is loaded and the engine draws its own BAM.
  if (!ctx.cfg.enableAreaAnimationX4) return false;
  if (!area_animation_x4::ready() && !area_animation_x4::per_area_packs_active()) return false;
  if (!validate_area_animation_runtime(ctx, "Area-animation x4")) return false;
  const auto module = core::get_module_span(nullptr);
  if (!module) return false;
  const auto moduleBase = reinterpret_cast<std::uintptr_t>(module->base);
  const auto& runtime = ctx.manifest->areaAnimations;
  g_areaAnimationTextureApi = {
      .DrawGenTexture =
          reinterpret_cast<area_animation_x4::EngineTextureApi::DrawGenTextureFn>(
              moduleBase + runtime.drawGenTexture),
      .DrawBindTexture = ctx.draw.DrawBindTexture,
      .DrawDeleteTexture =
          reinterpret_cast<area_animation_x4::EngineTextureApi::DrawDeleteTextureFn>(
              moduleBase + runtime.drawDeleteTexture),
      .TexImage = reinterpret_cast<area_animation_x4::EngineTextureApi::TexImageFn>(
          moduleBase + runtime.texImage),
      .DrawGetRenderer =
          reinterpret_cast<area_animation_x4::EngineTextureApi::DrawGetRendererFn>(
              moduleBase + runtime.drawGetRenderer),
      .glTextureState = reinterpret_cast<const std::uint32_t*>(
          moduleBase + runtime.glTextureState),
      .realizedPalette = reinterpret_cast<const std::uint32_t*>(moduleBase + runtime.realizedPalette),
      .nativePixelEncoding = reinterpret_cast<const area_animation_x4::NativePixelEncoding*>(
          moduleBase + runtime.nativeTextureFormat),
  };
  g_areaLightingHooksEnabled = validate_creature_sprite_palette_runtime(ctx, *module);
  return true;
}

bool prepare_item_icon_composition_hooks(AppContext& ctx) noexcept {
  g_itemIconHooksEnabled = false;
  g_itemIconTextureApi = {};
  if (!ctx.cfg.enableItemIconX2 || !item_icon_x2::ready()) return false;
  if (!validate_area_animation_runtime(ctx, "Item icon x2")) return false;
  if (!ctx.manifest || !ctx.manifest->itemIcons.enabled) {
    LOG_WARN("Item icon x2 hook is unavailable for build {}",
             ctx.manifest ? ctx.manifest->buildId : "<none>");
    return false;
  }
  const auto module = core::get_module_span(nullptr);
  if (!module) return false;
  const auto& itemRuntime = ctx.manifest->itemIcons;
  if (itemRuntime.vidCellGetCurrentFrameSize > module->size ||
      !matches_pattern_at_rva(*module, itemRuntime.vidCellGetCurrentFrameSize,
                              itemRuntime.vidCellGetCurrentFrameSizeSignature)) {
    LOG_WARN("Item icon x2 hook skipped: CVidCell::GetCurrentFrameSize signature differs at "
             "RVA 0x{:X}", itemRuntime.vidCellGetCurrentFrameSize);
    return false;
  }
  if (itemRuntime.vidCellRender > module->size ||
      !matches_pattern_at_rva(*module, itemRuntime.vidCellRender,
                              itemRuntime.vidCellRenderSignature)) {
    LOG_WARN("Item icon x2 hook skipped: CVidCell owner render signature differs at "
             "RVA 0x{:X}", itemRuntime.vidCellRender);
    return false;
  }
  if (itemRuntime.vidCellCommonRenderTexture > module->size ||
      !matches_pattern_at_rva(*module, itemRuntime.vidCellCommonRenderTexture,
                              itemRuntime.vidCellCommonRenderTextureSignature)) {
    LOG_WARN("Item icon x2 hook skipped: common texture-composition signature differs at "
             "RVA 0x{:X}", itemRuntime.vidCellCommonRenderTexture);
    return false;
  }
  const auto moduleBase = reinterpret_cast<std::uintptr_t>(module->base);
  const auto& textureRuntime = ctx.manifest->areaAnimations;
  g_itemIconTextureApi = {
      .DrawGenTexture = reinterpret_cast<item_icon_x2::EngineTextureApi::DrawGenTextureFn>(
          moduleBase + textureRuntime.drawGenTexture),
      .DrawBindTexture = ctx.draw.DrawBindTexture,
      .DrawDeleteTexture = reinterpret_cast<item_icon_x2::EngineTextureApi::DrawDeleteTextureFn>(
          moduleBase + textureRuntime.drawDeleteTexture),
      .TexImage = reinterpret_cast<item_icon_x2::EngineTextureApi::TexImageFn>(
          moduleBase + textureRuntime.texImage),
      .DrawGetRenderer = reinterpret_cast<item_icon_x2::EngineTextureApi::DrawGetRendererFn>(
          moduleBase + textureRuntime.drawGetRenderer),
      .glTextureState = reinterpret_cast<const std::uint32_t*>(
          moduleBase + textureRuntime.glTextureState),
  };
  g_itemIconHooksEnabled = true;
  return true;
}

bool prepare_sprite_shader_scope_hooks(AppContext& ctx) noexcept {
  g_spriteShaderScopePrepared = false;
  g_spriteShaderScopeActive = false;
  g_groundItemVidCellRenderReturn = 0;
  if (!ctx.cfg.sprite_shader_scope_enabled()) return false;
  if (!ctx.draw.DrawColorTone || !ctx.manifest ||
      !ctx.manifest->areaAnimations.enabled || !ctx.manifest->itemIcons.enabled) {
    LOG_WARN(
        "D7 x1 sprite routing unavailable for build {}: DrawColorTone or owner "
        "manifest is absent",
        ctx.manifest ? ctx.manifest->buildId : "<none>");
    return false;
  }
  const auto module = core::get_module_span(nullptr);
  if (!module) return false;
  const auto& runtime = ctx.manifest->areaAnimations;
  const auto& itemRuntime = ctx.manifest->itemIcons;
  const std::array<std::pair<std::uintptr_t, std::string_view>, 6> ownerBoundaries{{
      {runtime.vidCellRenderTexture, runtime.signatures[1]},
      {runtime.characterRender, runtime.signatures[9]},
      {runtime.monsterIcewindRender, runtime.signatures[6]},
      {runtime.monsterRender, runtime.signatures[14]},
      {itemRuntime.vidCellRender, itemRuntime.vidCellRenderSignature},
      {itemRuntime.vidCellCommonRenderTexture,
       itemRuntime.vidCellCommonRenderTextureSignature},
  }};
  for (const auto& [rva, signature] : ownerBoundaries) {
    if (!matches_pattern_at_rva(*module, rva, signature)) {
      LOG_WARN("D7 x1 sprite routing skipped: owner boundary differs at RVA 0x{:X}",
               rva);
      return false;
    }
  }
  if (!matches_pattern_at_rva(*module, itemRuntime.groundItemVidCellRenderCall,
                              itemRuntime.groundItemVidCellRenderCallSignature)) {
    LOG_WARN("D7 x1 ground-item routing skipped: callsite differs at RVA 0x{:X}",
             itemRuntime.groundItemVidCellRenderCall);
    return false;
  }
  const auto* groundCall = module->base + itemRuntime.groundItemVidCellRenderCall;
  if (core::rel32_target_checked(groundCall, 0xE8, 1, 5) !=
      module->base + itemRuntime.vidCellRender) {
    LOG_WARN(
        "D7 x1 ground-item routing skipped: manifested call no longer targets "
        "CVidCell::Render");
    return false;
  }

  g_groundItemVidCellRenderReturn =
      reinterpret_cast<std::uintptr_t>(groundCall + 5);
  g_spriteShaderScopePrepared = true;
  LOG_INFO(
      "D7 x1 owner routing prepared: creature Character/Monster/MonsterIcewind, "
      "ground-item call RVA 0x{:X}, fpSprite slot 5; native fpSELECT slot 7 retained",
      itemRuntime.groundItemVidCellRenderCall);
  return true;
}

bool prepare_paperdoll_ui_probe(AppContext& ctx) noexcept {
  if (!ctx.cfg.enablePaperdollUIProbe && !ctx.cfg.enablePaperdollQ3mTest) return false;
  if (!g_creatureSpriteHooksEnabled || !ctx.manifest || !ctx.manifest->itemIcons.enabled) {
    LOG_WARN("P7_UI_PROBE unavailable: validated creature-palette and CVidCell manifest required");
    return false;
  }
  const auto module = core::get_module_span(nullptr);
  if (!module) return false;
  const auto& runtime = ctx.manifest->itemIcons;
  const std::array<std::pair<std::uintptr_t, std::string_view>, 2> boundaries{{
      {runtime.vidCellRender, runtime.vidCellRenderSignature},
      {runtime.vidCellCommonRenderTexture, runtime.vidCellCommonRenderTextureSignature},
  }};
  for (const auto& [rva, signature] : boundaries) {
    if (!matches_pattern_at_rva(*module, rva, signature)) {
      LOG_WARN("P7_UI_PROBE unavailable: CVidCell boundary signature differs at RVA 0x{:X}", rva);
      return false;
    }
  }
  if (ctx.cfg.enablePaperdollQ3mTest && paperdoll_q3m::ready()) {
    const auto& flush = ctx.manifest->worldOverlay;
    if (flush.enabled && matches_pattern_at_rva(*module, flush.drawFlushGl, flush.drawFlushGlSignature)) {
      const auto& api = g_creatureSpriteTextureApi;
      g_paperdollTextureApi.engine = {api.DrawGenTexture, api.DrawBindTexture,
          api.DrawDeleteTexture, api.TexImage, api.DrawGetRenderer, api.glTextureState};
      g_paperdollTextureApi.glTextureTable = api.glTextureTable;
      g_paperdollTextureApi.DrawFlushGl = reinterpret_cast<void (*)()>(
          reinterpret_cast<std::uintptr_t>(module->base) + flush.drawFlushGl);
      g_paperdollHDReady = true;
    } else {
      LOG_WARN("P7_Q3M unavailable: DrawFlushGl boundary differs; native UI retained");
    }
  }
  return ctx.cfg.enablePaperdollUIProbe;
}

bool prepare_effect_animation_composition_hooks(AppContext& ctx) noexcept {
  g_effectAnimationHooksEnabled = false;
  g_effectAnimationTextureApi = {};
  if (!ctx.cfg.enableEffectAnimationX4 || !effect_animation_x4::ready()) return false;
  if (!validate_area_animation_runtime(ctx, "Effect animation x4")) return false;
  if (!ctx.manifest || !ctx.manifest->effectAnimations.enabled) {
    LOG_WARN("Effect animation x4 hook is unavailable for build {}",
             ctx.manifest ? ctx.manifest->buildId : "<none>");
    return false;
  }
  const auto module = core::get_module_span(nullptr);
  if (!module) return false;
  const auto& effectRuntime = ctx.manifest->effectAnimations;
  if (!matches_pattern_at_rva(*module, effectRuntime.infinityFxLock,
                              effectRuntime.infinityFxLockSignature) ||
      !matches_pattern_at_rva(*module, effectRuntime.infinityFxRenderBam,
                              effectRuntime.infinityFxRenderBamSignature) ||
      !matches_pattern_at_rva(*module, effectRuntime.vidCellFrameCenter,
                              effectRuntime.vidCellFrameCenterSignature) ||
      !matches_pattern_at_rva(*module, ctx.manifest->itemIcons.vidCellGetCurrentFrameSize,
                              ctx.manifest->itemIcons.vidCellGetCurrentFrameSizeSignature)) {
    LOG_WARN("Effect native FX cell bridge rejected: lock/BAM signature mismatch");
    return false;
  }
  if (effectRuntime.projectileBamRender > module->size ||
      !matches_pattern_at_rva(*module, effectRuntime.projectileBamRender,
                              effectRuntime.projectileBamRenderSignature)) {
    LOG_WARN("Effect animation x4 hook skipped: CProjectileBAM::Render signature differs at "
             "RVA 0x{:X}",
             effectRuntime.projectileBamRender);
    return false;
  }
  if (effectRuntime.vvcVidCellRender > module->size ||
      !matches_pattern_at_rva(*module, effectRuntime.vvcVidCellRender,
                              effectRuntime.vvcVidCellRenderSignature)) {
    LOG_WARN("Effect animation x4 hook skipped: CVEFVidCell::Render signature differs at "
             "RVA 0x{:X}",
             effectRuntime.vvcVidCellRender);
    return false;
  }
  if (effectRuntime.infinityFxRender > module->size ||
      !matches_pattern_at_rva(*module, effectRuntime.infinityFxRender,
                              effectRuntime.infinityFxRenderSignature)) {
    LOG_WARN("Effect animation x4 hook skipped: CInfinity::FXRender signature differs at "
             "RVA 0x{:X}",
             effectRuntime.infinityFxRender);
    return false;
  }
  const auto moduleBase = reinterpret_cast<std::uintptr_t>(module->base);
  g_effectCellCenter=reinterpret_cast<EffectCellGeometryFn>(moduleBase+effectRuntime.vidCellFrameCenter);
  g_effectCellSize=reinterpret_cast<EffectCellGeometryFn>(moduleBase+ctx.manifest->itemIcons.vidCellGetCurrentFrameSize);
  const auto& cellRuntime = ctx.manifest->areaAnimations;
  const auto& flush = ctx.manifest->worldOverlay;
  if (!flush.enabled || !ctx.draw.DrawPushState || !ctx.draw.DrawPopState ||
      !matches_pattern_at_rva(*module, flush.drawFlushGl, flush.drawFlushGlSignature)) return false;
  if (ctx.cfg.enableEffectAnimationStreaming && !g_effectStreamHooksPrepared) return false;
  g_effectAnimationTextureApi = {
      .DrawGenTexture =
          reinterpret_cast<effect_animation_x4::EngineTextureApi::DrawGenTextureFn>(
              moduleBase + cellRuntime.drawGenTexture),
      .DrawBindTexture = ctx.draw.DrawBindTexture,
      .DrawDeleteTexture =
          reinterpret_cast<effect_animation_x4::EngineTextureApi::DrawDeleteTextureFn>(
              moduleBase + cellRuntime.drawDeleteTexture),
      .TexImage = reinterpret_cast<effect_animation_x4::EngineTextureApi::TexImageFn>(
          moduleBase + cellRuntime.texImage),
      .DrawGetRenderer =
          reinterpret_cast<effect_animation_x4::EngineTextureApi::DrawGetRendererFn>(
              moduleBase + cellRuntime.drawGetRenderer),
      .glTextureState = reinterpret_cast<const std::uint32_t*>(
          moduleBase + cellRuntime.glTextureState),
      .DrawFlushGl = reinterpret_cast<void (*)()>(moduleBase + flush.drawFlushGl),
      .DrawPushState = ctx.draw.DrawPushState,
      .DrawPopState = ctx.draw.DrawPopState,
      .glTextureTable = reinterpret_cast<std::byte*>(moduleBase + cellRuntime.glTextureTable),
  };
  g_effectAnimationHooksEnabled = true;
  g_projectilePositionTraceEnabled =
      ctx.cfg.enableProjectilePositionTrace && effectRuntime.projectilePosition != 0;
  if (g_projectilePositionTraceEnabled) {
    LOG_INFO("Projectile position trace enabled: native XYZ when available and final draw bounds per swap");
  }
  LOG_INFO("SPIMPFR presentation trace enabled: post-occlusion draw + real swap return, "
           "QPC timestamps, max8 occurrences/2048 swaps each; buffered until effect disappears; "
           "no GPU readback, no interpolation or shader changes");
  return true;
}

bool prepare_creature_sprite_composition_hooks(AppContext& ctx) noexcept {
  g_creatureSpriteCharacterHookEnabled = false;
  g_creatureSpriteMonsterHookEnabled = false;
  g_creatureSpriteMonsterIcewindHookEnabled = false;
  g_creatureSpriteMonsterQuadrantHookEnabled = false;
  g_creatureSpriteMultiNewHookEnabled = false;
  g_creatureSpriteMonsterMultiHookEnabled = false;
  g_creatureSpritePaletteReturn = 0;
  g_additionalCreatureEnabled.fill(false);
  if (!ctx.cfg.creature_sprite_upscale_enabled() || !creature_sprite_x2::ready()) return false;
  if (!validate_area_animation_runtime(ctx, "Creature sprite xN")) return false;
  const auto module = core::get_module_span(nullptr);
  if (!module || !ctx.manifest) return false;
  const auto& runtime = ctx.manifest->areaAnimations;
  if (!validate_creature_sprite_palette_runtime(ctx, *module)) return false;
  const bool targetsCharacter = creature_sprite_x2::targets_character();
  const bool targetsMonster = creature_sprite_x2::targets_monster();
  const bool targetsMonsterIcewind =
      creature_sprite_x2::targets_monster_icewind();
  const bool targetsMonsterQuadrant =
      creature_sprite_x2::targets_monster_quadrant();
  const bool targetsMultiNew = creature_sprite_x2::targets_multi_new();
  const bool targetsMonsterMulti = targetsMultiNew;
  bool targetsAdditional = false;
  std::array<bool, 10> additionalSelected{};
  for (std::size_t index = 0; index < runtime.additionalCreatureRenders.size(); ++index) {
    const auto& entry = runtime.additionalCreatureRenders[index];
    const bool selected = creature_sprite_x2::targets_owner(entry.owner) ||
        (entry.alternateOwner && creature_sprite_x2::targets_owner(entry.alternateOwner));
    if (!selected) continue;
    if (!entry.render || !entry.vtable || entry.signature.empty() ||
        !matches_pattern_at_rva(*module, entry.render, entry.signature)) {
      LOG_WARN("Creature sprite additional owner {} native evidence differs", entry.owner);
      return false;
    }
    const auto moduleBase = reinterpret_cast<std::uintptr_t>(module->base);
    std::uintptr_t primary{}, alternate{};
    if (!runtime.additionalCreatureRenderSlot ||
        !core::safe_read(reinterpret_cast<const void*>(moduleBase + entry.vtable + runtime.additionalCreatureRenderSlot), primary) ||
        primary != moduleBase + entry.render ||
        (entry.alternateVtable &&
          (!core::safe_read(reinterpret_cast<const void*>(moduleBase + entry.alternateVtable + runtime.additionalCreatureRenderSlot), alternate) ||
           alternate != moduleBase + entry.render))) {
      LOG_WARN("Creature sprite additional owner {} vtable/render identity differs", entry.owner);
      return false;
    }
    targetsAdditional = true;
    additionalSelected[index] = true;
  }
  if (!targetsCharacter && !targetsMonster && !targetsMonsterIcewind &&
      !targetsMonsterQuadrant && !targetsMultiNew && !targetsAdditional) {
    LOG_WARN("Creature sprite xN hook skipped: pack has no validated owner scope");
    return false;
  }
  if (targetsCharacter &&
      !matches_pattern_at_rva(*module, runtime.characterRender,
                              runtime.signatures[9])) {
    LOG_WARN(
        "Creature sprite xN hook skipped: CGameAnimationTypeCharacter::Render "
        "signature differs at RVA 0x{:X}",
        runtime.characterRender);
    return false;
  }
  if (targetsMonsterIcewind &&
      !matches_pattern_at_rva(*module, runtime.monsterIcewindRender,
                              runtime.signatures[6])) {
    LOG_WARN(
        "Creature sprite xN hook skipped: CGameAnimationTypeMonsterIcewind::Render "
        "signature differs at RVA 0x{:X}",
        runtime.monsterIcewindRender);
    return false;
  }
  if (targetsMonster &&
      !matches_pattern_at_rva(*module, runtime.monsterRender,
                              runtime.signatures[14])) {
    LOG_WARN(
        "Creature sprite xN hook skipped: CGameAnimationTypeMonster::Render "
        "signature differs at RVA 0x{:X}",
        runtime.monsterRender);
    return false;
  }
  if (targetsMonsterQuadrant &&
      (!runtime.monsterQuadrantRender ||
       !runtime.monsterQuadrantPartCount || !runtime.multipartCurrentCells ||
       !runtime.vidCellStride ||
       !matches_pattern_at_rva(*module, runtime.monsterQuadrantRender,
                               runtime.monsterQuadrantRenderSignature))) {
    LOG_WARN(
        "Creature sprite xN hook skipped: CGameAnimationTypeMonsterQuadrant "
        "layout/signature evidence is unavailable or differs at RVA 0x{:X}",
        runtime.monsterQuadrantRender);
    return false;
  }
  if (targetsMultiNew &&
      (!runtime.multiNewRender || !runtime.multiNewPartCount ||
       !runtime.multipartCurrentCells || !runtime.vidCellStride ||
       !matches_pattern_at_rva(*module, runtime.multiNewRender,
                               runtime.multiNewRenderSignature))) {
    LOG_WARN(
        "Creature sprite xN hook skipped: CGameAnimationTypeMultiNew "
        "layout/signature evidence is unavailable or differs at RVA 0x{:X}",
        runtime.multiNewRender);
    return false;
  }
  if (targetsMonsterMulti &&
      (!runtime.monsterMultiRender || !runtime.monsterMultiPartCount ||
       !runtime.multipartCurrentCells || !runtime.vidCellStride ||
       !matches_pattern_at_rva(*module, runtime.monsterMultiRender,
                               runtime.monsterMultiRenderSignature))) {
    LOG_WARN("Creature sprite xN hook skipped: CGameAnimationTypeMonsterMulti "
             "layout/signature evidence is unavailable or differs at RVA 0x{:X}",
             runtime.monsterMultiRender);
    return false;
  }
  const auto moduleBase = reinterpret_cast<std::uintptr_t>(module->base);
  g_creatureSpritePaletteReturn =
      moduleBase + runtime.vidPaletteRealizeCallsite + 18;
  g_creatureSpriteTextureApi = {
      .DrawGenTexture =
          reinterpret_cast<creature_sprite_x2::EngineTextureApi::DrawGenTextureFn>(
              moduleBase + runtime.drawGenTexture),
      .DrawBindTexture = ctx.draw.DrawBindTexture,
      .DrawDeleteTexture =
          reinterpret_cast<creature_sprite_x2::EngineTextureApi::DrawDeleteTextureFn>(
              moduleBase + runtime.drawDeleteTexture),
      .TexImage = reinterpret_cast<creature_sprite_x2::EngineTextureApi::TexImageFn>(
          moduleBase + runtime.texImage),
      .DrawGetRenderer =
          reinterpret_cast<creature_sprite_x2::EngineTextureApi::DrawGetRendererFn>(
              moduleBase + runtime.drawGetRenderer),
      .glTextureState = reinterpret_cast<const std::uint32_t*>(
          moduleBase + runtime.glTextureState),
      .glTextureTable = reinterpret_cast<std::byte*>(
          moduleBase + runtime.glTextureTable),
      .realizedPalette = reinterpret_cast<const std::uint32_t*>(
          moduleBase + runtime.realizedPalette),
      .nativePixelEncoding =
          reinterpret_cast<const area_animation_x4::NativePixelEncoding*>(
              moduleBase + runtime.nativeTextureFormat),
  };
  // Publish owner selection only after every required signature and shared
  // palette/texture dependency has passed. A mixed catalog is all-or-nothing.
  g_creatureSpriteCharacterHookEnabled = targetsCharacter;
  g_creatureSpriteMonsterHookEnabled = targetsMonster;
  g_creatureSpriteMonsterIcewindHookEnabled = targetsMonsterIcewind;
  g_creatureSpriteMonsterQuadrantHookEnabled = targetsMonsterQuadrant;
  g_creatureSpriteMultiNewHookEnabled = targetsMultiNew;
  g_creatureSpriteMonsterMultiHookEnabled = targetsMonsterMulti;
  g_additionalCreatureEnabled = additionalSelected;
  return true;
}

bool prepare_am0205e_composition_hooks(AppContext& ctx) noexcept {
  if (!ctx.cfg.enableAM0205EAnimationX4Test || !am0205e_x4::ready()) return false;
  if (!validate_area_animation_runtime(ctx, "AM0205E x4")) return false;
  const auto module = core::get_module_span(nullptr);
  if (!module) return false;
  const auto moduleBase = reinterpret_cast<std::uintptr_t>(module->base);
  const auto& runtime = ctx.manifest->areaAnimations;
  g_am0205eTextureApi = {
      .DrawGenTexture = reinterpret_cast<am0205e_x4::EngineTextureApi::DrawGenTextureFn>(
          moduleBase + runtime.drawGenTexture),
      .DrawBindTexture = ctx.draw.DrawBindTexture,
      .DrawDeleteTexture =
          reinterpret_cast<am0205e_x4::EngineTextureApi::DrawDeleteTextureFn>(
              moduleBase + runtime.drawDeleteTexture),
      .TexImage = reinterpret_cast<am0205e_x4::EngineTextureApi::TexImageFn>(
          moduleBase + runtime.texImage),
      .DrawGetRenderer = reinterpret_cast<am0205e_x4::EngineTextureApi::DrawGetRendererFn>(
          moduleBase + runtime.drawGetRenderer),
      .glTextureState = reinterpret_cast<const std::uint32_t*>(
          moduleBase + runtime.glTextureState),
  };
  return true;
}

void record_render_performance(const AppContext& ctx, bool handled,
                               long long elapsedTicks) noexcept {
  if (!ctx.cfg.enablePerformanceLogging || elapsedTicks < 0) return;

  try {
    static const long long frequency = [] {
      LARGE_INTEGER value{};
      return QueryPerformanceFrequency(&value) ? value.QuadPart : 0LL;
    }();
    if (frequency <= 0) return;

    struct Window {
      long long startedAt{};
      long long totalTicks{};
      long long maximumTicks{};
      unsigned long long calls{};
      unsigned long long handledCalls{};
      unsigned long long activeFrame{};
      long long activeFrameTicks{};
      std::uint64_t areaGeneration{};
      core::PerformanceSamples<2048> frameCpuMs;
      core::ProcessResourceSnapshot processResourceBaseline{};

      void finish_frame(double ticksToMilliseconds) noexcept {
        if (activeFrame != 0) {
          frameCpuMs.add(static_cast<double>(activeFrameTicks) * ticksToMilliseconds);
        }
        activeFrameTicks = 0;
      }

      void reset(long long nextStart) noexcept {
        startedAt = nextStart;
        totalTicks = 0;
        maximumTicks = 0;
        calls = 0;
        handledCalls = 0;
        activeFrame = 0;
        activeFrameTicks = 0;
        frameCpuMs.reset();
        processResourceBaseline = core::capture_process_resource_snapshot();
      }
    };
    static Window window;

    LARGE_INTEGER now{};
    if (!QueryPerformanceCounter(&now)) return;
    const auto areaGeneration =
        ctx.performanceAreaGeneration.load(std::memory_order_relaxed);
    if (window.areaGeneration != areaGeneration) {
      window.reset(now.QuadPart);
      window.areaGeneration = areaGeneration;
    }
    if (window.startedAt == 0) window.reset(now.QuadPart);
    window.totalTicks += elapsedTicks;
    window.maximumTicks = (std::max)(window.maximumTicks, elapsedTicks);
    ++window.calls;
    if (handled) ++window.handledCalls;

    const auto frameNumber = frame::frame_count();
    const double ticksToMilliseconds = 1000.0 / static_cast<double>(frequency);
    g_mapViewBurstTelemetry.record_render_texture_cpu(
        frameNumber, static_cast<double>(elapsedTicks) * ticksToMilliseconds);
    if (frameNumber != 0 && frameNumber != window.activeFrame) {
      window.finish_frame(ticksToMilliseconds);
      window.activeFrame = frameNumber;
    }
    if (frameNumber != 0) window.activeFrameTicks += elapsedTicks;

    constexpr long long kReportSeconds = 5;
    if (now.QuadPart - window.startedAt < frequency * kReportSeconds) return;

    const double ticksToMicroseconds = 1'000'000.0 / static_cast<double>(frequency);
    const double averageMicroseconds = static_cast<double>(window.totalTicks) *
                                       ticksToMicroseconds / static_cast<double>(window.calls);
    const double maximumMicroseconds =
        static_cast<double>(window.maximumTicks) * ticksToMicroseconds;
    const auto frameSummary = window.frameCpuMs.summarize();
    const auto readability = core::take_readability_stats();
    const auto textureStats = game::take_texture_configuration_stats();
    const auto tileStats = features::tile_render_telemetry_snapshot();
    const auto glStats = core::gl_texture_telemetry_snapshot();
    const auto pvrStats = core::pvr_demand_telemetry_snapshot();
    const auto areaAnimationTextureStats =
        area_animation_x4::texture_cache_telemetry_snapshot();
    const auto areaAnimationCacheBudgetSimulation =
        area_animation_x4::cache_budget_simulation_snapshot();
    const auto processResources = core::capture_process_resource_snapshot();
    const auto wed = ctx.wed.load(std::memory_order_acquire);
    const auto area = wed ? wed->areaResrefView() : std::string_view{"?"};
    LOG_INFO(
        "RenderTexture enhancement perf: calls={}, handled={}, delegated={}, avg={:.2f}us, "
        "max={:.2f}us; per-frame CPU samples={}, avg={:.2f}ms, p95={:.2f}ms, max={:.2f}ms "
        "over {}s; safe-read cache hits={}, VirtualQuery calls={}; texture config calls={}, "
        "cacheHits={}, configured={}, latchedFailures={}, evictions={}",
        window.calls, window.handledCalls, window.calls - window.handledCalls, averageMicroseconds,
        maximumMicroseconds, frameSummary.count, frameSummary.average, frameSummary.percentile95,
        frameSummary.maximum, kReportSeconds, readability.cacheHits, readability.virtualQueries,
        textureStats.calls, textureStats.cacheHits, textureStats.configured,
        textureStats.latchedFailures, textureStats.evictions);
    LOG_INFO(
        "Map texture telemetry (area total): generation={}, area={}, ignoredNoOpLoadAreaCalls={}, "
        "decodedTileDraws={}, tablePagesObserved={}, negativeTablePageSamples={}, "
        "tablePageAboveCapacitySamples={}, sourceTextureIdsObserved={}, "
        "sourceTextureCapacityMisses={}; glUncompressedCalls={}, glUncompressedKnownBytes={}, "
        "glUncompressedUnknownByteCalls={}; glCompressedCalls={}, glCompressedBytes={}, "
        "glCompressedBaseLevelCalls={}, glLargeS3tcBaseLevelCalls={}, "
        "glLargeS3tcBaseLevelBytes={}; glDeleteCalls={}, glDeletedTextureNames={}",
        areaGeneration, area,
        ctx.performanceNoOpLoadAreaCalls.load(std::memory_order_relaxed),
        tileStats.decodedTileDraws, tileStats.distinctTablePagesObserved,
        tileStats.negativeTablePageSamples, tileStats.tablePageAboveCapacitySamples,
        tileStats.sourceTextureIdsObserved, tileStats.sourceTextureCapacityMisses,
        glStats.uncompressedUploadCalls, glStats.uncompressedKnownBytes,
        glStats.uncompressedUnknownByteCalls, glStats.compressedUploadCalls,
        glStats.compressedUploadBytes, glStats.compressedBaseLevelCalls,
        glStats.largeS3tcBaseLevelCalls, glStats.largeS3tcBaseLevelBytes,
        glStats.deleteCalls, glStats.deletedTextureNames);
    constexpr double kNanosecondsToMilliseconds = 1.0 / 1'000'000.0;
    LOG_INFO(
        "PVR demand phase telemetry (area total): generation={}, area={}, calls={}, "
        "materializations={}, ioMeasuredMaterializations={}, textureCreations={}, "
        "readOperations={}, readBytes={}, demandMs={:.3f}, textureGenerationCalls={}, "
        "textureGenerationMs={:.3f}, compressedUploadCalls={}, compressedUploadMs={:.3f}, "
        "residualMs={:.3f}; allGlTextureGenerationCalls={}, allGlGeneratedTextureNames={}, "
        "allGlTextureGenerationMs={:.3f}, allGlCompressedUploadMs={:.3f}, "
        "maximumGlCompressedUploadMs={:.3f}",
        areaGeneration, area, pvrStats.calls, pvrStats.materializations,
        pvrStats.ioMeasuredMaterializations, pvrStats.textureCreations,
        pvrStats.readOperations, pvrStats.readBytes,
        pvrStats.demandNanoseconds * kNanosecondsToMilliseconds,
        pvrStats.textureGenerationCalls,
        pvrStats.textureGenerationNanoseconds * kNanosecondsToMilliseconds,
        pvrStats.compressedUploadCalls,
        pvrStats.compressedUploadNanoseconds * kNanosecondsToMilliseconds,
        pvrStats.residualNanoseconds * kNanosecondsToMilliseconds,
        glStats.textureGenerationCalls, glStats.generatedTextureNames,
        glStats.textureGenerationNanoseconds * kNanosecondsToMilliseconds,
        glStats.compressedUploadNanoseconds * kNanosecondsToMilliseconds,
        glStats.maximumCompressedUploadNanoseconds * kNanosecondsToMilliseconds);
#ifdef IEE_ENABLE_PVR_LIBDEFLATE
    if (g_pvrUncompressExpectedReturn != 0) {
      LOG_INFO(
          "PVR inflate telemetry (area total): generation={}, area={}, nativeCalls={}, "
          "nativeMs={:.3f}, fastCalls={}, fastMs={:.3f}",
          areaGeneration, area,
          g_pvrInflate.nativeCalls.load(std::memory_order_relaxed),
          g_pvrInflate.nativeNs.load(std::memory_order_relaxed) * kNanosecondsToMilliseconds,
          g_pvrInflate.fastCalls.load(std::memory_order_relaxed),
          g_pvrInflate.fastNs.load(std::memory_order_relaxed) * kNanosecondsToMilliseconds);
    }
#endif
    const bool processMemoryAvailable =
        window.processResourceBaseline.memoryAvailable && processResources.memoryAvailable;
    const bool processIoAvailable =
        window.processResourceBaseline.ioAvailable && processResources.ioAvailable;
    const auto workingSetWindowDelta =
        processMemoryAvailable
            ? core::signed_resource_delta(window.processResourceBaseline.workingSetBytes,
                                          processResources.workingSetBytes)
            : 0;
    const auto privateWindowDelta =
        processMemoryAvailable
            ? core::signed_resource_delta(window.processResourceBaseline.privateBytes,
                                          processResources.privateBytes)
            : 0;
    const auto pageFaultsWindowDelta =
        processMemoryAvailable
            ? core::monotonic_resource_delta(window.processResourceBaseline.pageFaults,
                                             processResources.pageFaults)
            : 0;
    const auto readOperationsWindowDelta =
        processIoAvailable
            ? core::monotonic_resource_delta(window.processResourceBaseline.readOperations,
                                             processResources.readOperations)
            : 0;
    const auto readTransferBytesWindowDelta =
        processIoAvailable
            ? core::monotonic_resource_delta(window.processResourceBaseline.readTransferBytes,
                                             processResources.readTransferBytes)
            : 0;
    const auto writeOperationsWindowDelta =
        processIoAvailable
            ? core::monotonic_resource_delta(window.processResourceBaseline.writeOperations,
                                             processResources.writeOperations)
            : 0;
    const auto writeTransferBytesWindowDelta =
        processIoAvailable
            ? core::monotonic_resource_delta(window.processResourceBaseline.writeTransferBytes,
                                             processResources.writeTransferBytes)
            : 0;
    LOG_INFO(
        "Process resource telemetry: area={}, reason=periodic, memoryAvailable={}, "
        "workingSetBytes={}, workingSetWindowDeltaBytes={}, peakWorkingSetBytes={}, "
        "privateBytes={}, privateWindowDeltaBytes={}, pageFaultsWindowDelta={}, "
        "ioAvailable={}, readOperationsWindowDelta={}, readTransferBytesWindowDelta={}, "
        "writeOperationsWindowDelta={}, writeTransferBytesWindowDelta={}",
        area, processMemoryAvailable, processResources.workingSetBytes,
        workingSetWindowDelta, processResources.peakWorkingSetBytes,
        processResources.privateBytes, privateWindowDelta, pageFaultsWindowDelta,
        processIoAvailable, readOperationsWindowDelta, readTransferBytesWindowDelta,
        writeOperationsWindowDelta, writeTransferBytesWindowDelta);
    if (areaAnimationTextureStats.active) {
      LOG_INFO(
          "Area-animation GPU cache telemetry: area={}, reason=periodic, capacity={}, "
          "requests={}, hits={}, misses={}, textureNameCreations={}, "
          "textureNameCreationFailures={}, uploadAttempts={}, successfulUploads={}, "
          "failedUploads={}, lruEvictions={}, failedUploadTextureDeletes={}, "
          "contextInvalidatedTextureNames={}, uploadedBaseLevelBytes={}, "
          "residentTextureNames={}, residentBaseLevelBytes={}, peakResidentBaseLevelBytes={}",
          area, areaAnimationTextureStats.capacity, areaAnimationTextureStats.requests,
          areaAnimationTextureStats.hits, areaAnimationTextureStats.misses,
          areaAnimationTextureStats.textureNameCreations,
          areaAnimationTextureStats.textureNameCreationFailures,
          areaAnimationTextureStats.uploadAttempts,
          areaAnimationTextureStats.successfulUploads,
          areaAnimationTextureStats.failedUploads,
          areaAnimationTextureStats.lruEvictions,
          areaAnimationTextureStats.failedUploadTextureDeletes,
          areaAnimationTextureStats.contextInvalidatedTextureNames,
          areaAnimationTextureStats.uploadedBaseLevelBytes,
          areaAnimationTextureStats.residentTextureNames,
          areaAnimationTextureStats.residentBaseLevelBytes,
          areaAnimationTextureStats.peakResidentBaseLevelBytes);
    }
    if (areaAnimationCacheBudgetSimulation.active) {
      for (const auto& profile : areaAnimationCacheBudgetSimulation.profiles) {
        LOG_INFO(
            "Area-animation cache budget simulation: area={}, reason=periodic, "
            "frameCapacity={}, cpuBudgetBytes={}, gpuBudgetBytes={}, gpuEntryLimit={}, "
            "requests={}, distinctFrames={}, predictedFrameReadBytes={}, "
            "predictedUploadBytes={}, cpuRequests={}, cpuHits={}, cpuMisses={}, "
            "cpuEvictions={}, cpuUncacheableRequests={}, cpuResidentEntries={}, "
            "cpuResidentBytes={}, cpuPeakResidentBytes={}, gpuHits={}, gpuMisses={}, "
            "gpuEvictions={}, gpuUncacheableRequests={}, gpuResidentEntries={}, "
            "gpuResidentBytes={}, gpuPeakResidentBytes={}",
            area, areaAnimationCacheBudgetSimulation.frameCapacity,
            profile.cpu.budgetBytes, profile.gpu.budgetBytes, profile.gpu.entryLimit,
            profile.requests, profile.distinctFrames, profile.predictedFrameReadBytes,
            profile.predictedUploadBytes, profile.cpu.requests, profile.cpu.hits,
            profile.cpu.misses, profile.cpu.evictions, profile.cpu.uncacheableRequests,
            profile.cpu.residentEntries, profile.cpu.residentBytes,
            profile.cpu.peakResidentBytes, profile.gpu.hits, profile.gpu.misses,
            profile.gpu.evictions, profile.gpu.uncacheableRequests,
            profile.gpu.residentEntries, profile.gpu.residentBytes,
            profile.gpu.peakResidentBytes);
      }
    }
    window.reset(now.QuadPart);
  } catch (...) {
    // Performance diagnostics must not affect rendering.
  }
}

std::string format_map_view_burst_samples(
    const core::MapViewBurstCapture& capture) {
  std::ostringstream output;
  output << std::fixed << std::setprecision(2);
  for (std::size_t index = 0; index < capture.frameCount; ++index) {
    if (index != 0) output << ';';
    const auto& sample = capture.frames[index];
    output << index << ':' << sample.frame << ',' << sample.viewWorldWidth << 'x'
           << sample.viewWorldHeight << ',' << (sample.viewObserved ? 1 : 0) << ','
           << sample.presentationIntervalMilliseconds << ','
           << sample.renderTextureCpuMilliseconds << ','
           << sample.delta.tileDraws << ',' << sample.delta.tablePagesObserved << ','
           << sample.delta.sourceTextureIdsObserved << ','
           << sample.delta.compressedUploadCalls << ','
           << sample.delta.compressedUploadBytes << ','
           << sample.delta.largeS3tcBaseLevelCalls << ','
           << sample.delta.largeS3tcBaseLevelBytes << ','
           << sample.delta.deleteCalls << ','
           << sample.delta.deletedTextureNames;
  }
  return output.str();
}

std::string format_map_pvr_phase_samples(
    const core::MapViewBurstCapture& capture) {
  constexpr double kNanosecondsToMilliseconds = 1.0 / 1'000'000.0;
  std::ostringstream output;
  output << std::fixed << std::setprecision(3);
  for (std::size_t index = 0; index < capture.frameCount; ++index) {
    if (index != 0) output << ';';
    const auto& sample = capture.frames[index];
    const auto detail =
        core::pvr_demand_frame_detail_snapshot(sample.frame);
    const auto detailName = detail.valid()
                                ? std::string_view(detail.resref.data())
                                : std::string_view{"-"};
    output << index << ':' << sample.frame << ','
           << sample.delta.pvrDemandCalls << ','
           << sample.delta.pvrMaterializations << ','
           << sample.delta.pvrIoMeasuredMaterializations << ','
           << sample.delta.pvrTextureCreations << ','
           << sample.delta.pvrReadOperations << ','
           << sample.delta.pvrReadBytes << ','
           << sample.delta.pvrDemandNanoseconds * kNanosecondsToMilliseconds << ','
           << sample.delta.pvrTextureGenerationCalls << ','
           << sample.delta.pvrTextureGenerationNanoseconds *
                  kNanosecondsToMilliseconds
           << ',' << sample.delta.pvrCompressedUploadCalls << ','
           << sample.delta.pvrCompressedUploadNanoseconds *
                  kNanosecondsToMilliseconds
           << ',' << sample.delta.pvrResidualNanoseconds *
                          kNanosecondsToMilliseconds
           << ',' << sample.delta.compressedUploadNanoseconds *
                          kNanosecondsToMilliseconds
           << ',' << detailName << ',' << detail.width << 'x' << detail.height
           << ',' << detail.demandNanoseconds * kNanosecondsToMilliseconds
           << ',' << detail.textureGenerationNanoseconds *
                          kNanosecondsToMilliseconds
           << ',' << detail.compressedUploadNanoseconds *
                          kNanosecondsToMilliseconds
           << ',' << detail.residualNanoseconds * kNanosecondsToMilliseconds
           << ',' << detail.readBytes << ',' << (detail.ioMeasured ? 1 : 0);
  }
  return output.str();
}

std::string format_map_pvr_loading_samples(const core::MapViewBurstCapture& capture) {
  constexpr double ms = 1.0 / 1'000'000.0;
  std::ostringstream output;
  output << std::fixed << std::setprecision(3);
  for (std::size_t index = 0; index < capture.frameCount; ++index) {
    if (index != 0) output << ';';
    const auto frame = capture.frames[index].frame;
    const auto phase = core::pvr_demand_frame_phases_snapshot(frame);
    output << index << ':' << frame << ',' << phase.measured << ',' << phase.invalid << ','
           << phase.demandNs * ms << ',' << phase.fileOpenNs * ms << ','
           << phase.fileReadNs * ms << ',' << phase.fileReadCalls << ',' << phase.fileReadBytes << ','
           << phase.resourceOtherNs * ms << ',' << phase.nativeInflateNs * ms << ','
           << phase.fastInflateNs * ms << ',' << phase.crcNs * ms << ',' << phase.copyNs * ms << ','
           << phase.glNs * ms << ',' << phase.otherNs * ms << ',' << phase.preparedCopies << ','
           << phase.priorityCopies;
  }
  return output.str();
}

std::string format_map_pvr_loading_pages(const core::MapViewBurstCapture& capture) {
  std::ostringstream output;
  for (std::size_t index = 0; index < capture.frameCount; ++index) {
    if (index != 0) output << ';';
    const auto frame = capture.frames[index].frame;
    const auto pages = core::pvr_demand_frame_pages_snapshot(frame);
    output << index << ':' << frame << ',' << pages.dropped;
    for (std::size_t pageIndex = 0; pageIndex < pages.count; ++pageIndex) {
      const auto& page = pages.pages[pageIndex];
      output << ',' << page.resref.data() << ':' << page.path << ':' << page.demandNs << ':'
             << page.inflateNs << ':' << page.crcNs << ':' << page.copyNs;
    }
  }
  return output.str();
}

void install_shader_probes_once() {
  // Latch only on success: a transient first-frame failure (partial GL
  // table) must not permanently suppress the probes. Runs on the render
  // thread only, so plain statics are safe.
  static bool installed = false;
  static bool warnedOnce = false;
  static std::uint32_t lastAttemptTick = 0;
  if (installed) {
    return;
  }
  const auto now = GetTickCount();
  if (lastAttemptTick != 0 && now - lastAttemptTick < 1000) {
    return;
  }
  lastAttemptTick = now;
  if (!warnedOnce) {
    probe::log_shader_runtime_capabilities();
  }
  if (probe::install_shader_probes(g_ctx->cfg)) {
    installed = true;
  } else if (!warnedOnce) {
    warnedOnce = true;
    LOG_WARN("GL shader probes were not installed; will retry on subsequent frames");
  }
}

// Publishes the view transform while the engine's transient world-pass
// viewport is coherent.
// The active area is RE-RESOLVED here, not trusted from LoadArea time:
// on transitions the engine can settle the visible-area pointer after
// LoadArea returns, which left the cache on the OLD area (mask glued
// to the screen, or no water at all). When the resolved area differs,
// re-cache the WED from here — the render thread, where the GL upload
// belongs anyway. Throttled so a transiently unreadable WED retries
// once a second instead of every draw.
// The map screen may render the same area again in the same presentation with
// a different camera. Publish the exact transform of each native area pass.
void publish_bridge_pass_view(const game::CGameArea* renderedArea) noexcept {
  area::ViewTransform view{};
  game::ResrefBuffer areaName{};
  if (!renderedArea || !area::read_view_transform(renderedArea, view) ||
      !game::read_runtime_resref(&renderedArea->m_resref, areaName)) return;
  bridge::publish_view(view, game::resref_view(areaName));
  if (map_terrain::area_map_active()) {
    static thread_local std::string lastArea;
    static thread_local float lastWidth{}, lastHeight{};
    const auto name = game::resref_view(areaName);
    if (lastArea != name || lastWidth != view.viewWorldW || lastHeight != view.viewWorldH) {
      LOG_INFO("V20 map video projection area={} scroll=({}, {}) world-view={}x{}",
               name, view.scrollX, view.scrollY, view.viewWorldW, view.viewWorldH);
      lastArea = name;
      lastWidth = view.viewWorldW;
      lastHeight = view.viewWorldH;
    }
  }
}

void publish_view_state(bool force = false, bool flushGpuUpload = true) {
  if (!g_ctx) {
    return;
  }
  static unsigned long long lastPublishedFrame = 0;
  static bool publishedAtFrameZero = false;
  static std::uint32_t lastFallbackPublishTick = 0;
  const auto frameNumber = frame::frame_count();
  if (!force && frameNumber != 0 && frameNumber == lastPublishedFrame) {
    return;
  }
  if (!force && flushGpuUpload && frameNumber == 0) {
    if (frame::boundary_available()) {
      if (publishedAtFrameZero) return;
      publishedAtFrameZero = true;
    } else {
      // Unsupported fallback: coalesce a burst of per-tile Seam calls while
      // still allowing camera state to advance when no swap hook exists.
      const auto now = GetTickCount();
      if (lastFallbackPublishTick != 0 && now - lastFallbackPublishTick < 8) return;
      lastFallbackPublishTick = now;
      // Without a swap hook nothing else advances the safe-read epoch, and a
      // stale readability cache must never outlive engine resource churn.
      core::advance_readability_cache_epoch();
    }
  }
  // A LoadArea CPU-only publication must not consume the render callback's
  // once-per-frame slot; the next Seam callback still owns the queued upload.
  if (flushGpuUpload && frameNumber != 0) {
    lastPublishedFrame = frameNumber;
  }
  if (flushGpuUpload) {
    // DrawColorTone runs inside the world render pass with a current GL
    // context. Flush even when active-area resolution is temporarily
    // unavailable so a queued no-liquid transition clears stale data.
    (void)area::flush_pending_gpu_upload();
  }
  auto* infGame = g_ctx->infGame.load(std::memory_order_relaxed);
  if (!infGame) {
    return;
  }
  const auto* resolved = area::resolve_active_area(infGame, *g_ctx->manifest);
  if (!resolved) {
    return;
  }
  const bool areaChanged = resolved != g_ctx->activeArea.load();
  const auto cachedWed = g_ctx->wed.load();
  game::CResWED* liveWed = nullptr;
  game::CRes liveWedResource{};
  game::ResrefBuffer liveWedName{};
  const bool haveLiveWedName =
      core::safe_read(reinterpret_cast<const std::byte*>(resolved) +
                          offsetof(game::CGameArea, m_pResWED), liveWed) &&
      liveWed && core::safe_read(liveWed, liveWedResource) &&
      game::read_runtime_resref(liveWedResource.resref, liveWedName);
  // Day/night swaps replace the WED without replacing CGameArea or calling
  // LoadArea. Refresh the same CPU/GPU snapshot used for a normal area load.
  const bool wedChanged = haveLiveWedName &&
      (!cachedWed || game::resref_view(liveWedName) != cachedWed->areaResrefView());
  if (areaChanged || wedChanged) {
    static const game::CGameArea* s_lastRefreshTarget = nullptr;
    static game::ResrefBuffer s_lastRefreshWed{};
    static std::uint32_t s_lastRefreshTick = 0;
    const auto now = GetTickCount();
    if (resolved != s_lastRefreshTarget || liveWedName != s_lastRefreshWed ||
        now - s_lastRefreshTick > 1000) {
      s_lastRefreshTarget = resolved;
      s_lastRefreshWed = liveWedName;
      s_lastRefreshTick = now;
      LOG_INFO("Active area/WED changed after load; refreshing WED cache: {} -> {}",
               cachedWed ? cachedWed->areaResrefView() : std::string_view{"-"},
               game::resref_view(liveWedName));
      if (wedChanged) {
        core::advance_readability_cache_epoch();
        features::request_tile_render_state_reset();
        game::request_texture_configuration_cache_reset();
        map_page_prewarm::request_area_reset();
      }
      area::refresh_wed_cache(*g_ctx, infGame);
      map_page_prepare::observe_area(*g_ctx);
      if (flushGpuUpload) (void)area::flush_pending_gpu_upload();
      // LoadArea may have selected the outgoing area's pack before the engine
      // publishes its settled active-area pointer. Keep the resident animation
      // pack in lockstep with the render-thread area resolution as well.
      if (areaChanged) swap_area_animation_pack(*g_ctx, infGame);
    }
  }
  map_page_prepare::observe_area(*g_ctx);
  if (flushGpuUpload) map_page_prepare::retire_resident_pages(g_pvrCacheEntries);
  if (!g_ctx->wed.load()) {
    return;
  }
  area::ViewTransform view{};
  if (area::read_view_transform(resolved, view)) {
    if (flushGpuUpload && g_ctx->cfg.enablePerformanceLogging &&
        frame::boundary_available()) {
      g_mapViewBurstTelemetry.observe_view(frameNumber, view.viewWorldW,
                                           view.viewWorldH);
    }
    game::ResrefBuffer bridgeArea{};
    (void)game::read_runtime_resref(&resolved->m_resref, bridgeArea);
    probe::set_area_view(view.scrollX, view.scrollY, view.viewWorldW, view.viewWorldH);
    if (!g_groundOverlayArea) bridge::publish_view(view, game::resref_view(bridgeArea));
  }
}
}  // namespace

void on_frame_boundary(unsigned long long frame,
                       double presentationIntervalMilliseconds) noexcept {
  map_page_preload::on_frame_interval(presentationIntervalMilliseconds);
  try {
    auto* ctx = g_ctx;
    if (ctx && ctx->cfg.enableAr1000MapDeferredPriority &&
        g_nativeAreaLoadDepth.load(std::memory_order_acquire) == 0) {
      map_page_prepare::observe_presentation(*ctx, frame, read_world_active() > 0,
                                             presentationIntervalMilliseconds);
    }
    if (!ctx || !ctx->cfg.enablePerformanceLogging ||
        !frame::boundary_available()) {
      return;
    }
    if (g_mapViewBurstTelemetryResetRequested.exchange(false,
                                                       std::memory_order_acq_rel)) {
      g_mapViewBurstTelemetry.reset();
    }

    const auto tile = features::tile_render_telemetry_snapshot();
    const auto gl = core::gl_texture_telemetry_snapshot();
    const auto pvr = core::pvr_demand_telemetry_snapshot();
    const core::MapViewCumulativeCounters cumulative{
        .tileDraws = tile.decodedTileDraws,
        .tablePagesObserved = tile.distinctTablePagesObserved,
        .sourceTextureIdsObserved = tile.sourceTextureIdsObserved,
        .compressedUploadCalls = gl.compressedUploadCalls,
        .compressedUploadBytes = gl.compressedUploadBytes,
        .compressedUploadNanoseconds = gl.compressedUploadNanoseconds,
        .largeS3tcBaseLevelCalls = gl.largeS3tcBaseLevelCalls,
        .largeS3tcBaseLevelBytes = gl.largeS3tcBaseLevelBytes,
        .deleteCalls = gl.deleteCalls,
        .deletedTextureNames = gl.deletedTextureNames,
        .pvrDemandCalls = pvr.calls,
        .pvrMaterializations = pvr.materializations,
        .pvrIoMeasuredMaterializations = pvr.ioMeasuredMaterializations,
        .pvrTextureCreations = pvr.textureCreations,
        .pvrReadOperations = pvr.readOperations,
        .pvrReadBytes = pvr.readBytes,
        .pvrDemandNanoseconds = pvr.demandNanoseconds,
        .pvrTextureGenerationCalls = pvr.textureGenerationCalls,
        .pvrTextureGenerationNanoseconds = pvr.textureGenerationNanoseconds,
        .pvrCompressedUploadCalls = pvr.compressedUploadCalls,
        .pvrCompressedUploadNanoseconds = pvr.compressedUploadNanoseconds,
        .pvrResidualNanoseconds = pvr.residualNanoseconds,
    };
    const auto capture = g_mapViewBurstTelemetry.finish_frame(
        frame, cumulative, presentationIntervalMilliseconds);
    if (g_mapViewBurstTelemetry.capture_active()) {
      map_page_prewarm::notify_wide_view_expansion();
    }
    if (!capture) return;

    const auto wed = ctx->wed.load(std::memory_order_acquire);
    const auto area = wed ? wed->areaResrefView() : std::string_view{"?"};
    LOG_INFO(
        "Map wide-view burst telemetry: area={}, event={}, thresholdRatio={:.2f}, "
        "expansionWindowFrames={}, "
        "previousView={}x{}, triggerView={}x{}, frameCount={}, "
        "sampleFields=offset:frame,view,viewFresh,presentationMs,renderTextureCpuMs,tileDraws,"
        "newTablePages,newSourceTextures,compressedCalls,compressedBytes,"
        "largeS3tcCalls,largeS3tcBytes,deleteCalls,deletedTextureNames; samples=[{}]",
        area, capture->eventId, core::kMapViewBurstMinimumExpansionRatio,
        core::kMapViewBurstExpansionWindowFrameCount,
        capture->previousViewWorldWidth, capture->previousViewWorldHeight,
        capture->triggerViewWorldWidth, capture->triggerViewWorldHeight,
        capture->frameCount, format_map_view_burst_samples(*capture));
    LOG_INFO(
        "Map PVR demand phase telemetry: area={}, event={}, "
        "sampleFields=offset:frame,demandCalls,materializations,ioMeasuredMaterializations,"
        "textureCreations,readOperations,readBytes,demandMs,textureGenerationCalls,"
        "textureGenerationMs,pvrCompressedUploadCalls,pvrCompressedUploadMs,residualMs,"
        "allGlCompressedUploadMs,slowestResref,slowestDimensions,slowestDemandMs,"
        "slowestTextureGenerationMs,slowestCompressedUploadMs,slowestResidualMs,"
        "slowestReadBytes,slowestIoMeasured; samples=[{}]",
        area, capture->eventId, format_map_pvr_phase_samples(*capture));
    if (area == "AR1000" && g_pvrOverlayReadReturn != 0) {
      LOG_INFO(
          "Map PVR loading phases: area={}, event={}, "
          "sampleFields=offset:frame,measured,invalid,demandMs,fileOpenMs,overlayReadMs,"
          "overlayReadCalls,overlayReadBytes,resourceOtherMs,nativeInflateMs,fastInflateMs,"
          "preparedCrcMs,preparedCopyMs,glCpuMs,otherMs,preparedCopies,priorityCopies; samples=[{}]",
          area, capture->eventId, format_map_pvr_loading_samples(*capture));
      LOG_INFO(
          "Map PVR loading pages: area={}, event={}, "
          "sampleFields=offset:frame,dropped,resref:path:demandNs:inflateNs:crcNs:copyNs; "
          "paths=H:CPU-priority-copy/P:prepared-copy/L:libdeflate/Z:zlib/U:unclassified/X:invalid; samples=[{}]",
          area, capture->eventId, format_map_pvr_loading_pages(*capture));
    }
    if (area == "AR1000" && g_mapZoomClock.module) {
      auto& pacing = g_mapZoomClock;
      LOG_INFO("Map zoom pacing telemetry: area={}, event={}, limitUs={}, steps={}, "
               "withheldUs={}, recoveredUs={}, maximumNativeStepUs={}, calls={}, areaCalls={}, autoZoomCalls={}, "
               "mapCalls={}, visibleAreaMatches={}, clockSamples={}, previousZoom={:.4f}, targetZoom={:.4f}",
               area, capture->eventId, pacing.maximumStepUs, pacing.limitedSteps, pacing.withheldUs, pacing.recoveredUs,
               pacing.maximumNativeStepUs, pacing.calls, pacing.areaCalls, pacing.autoZoomCalls,
               pacing.mapCalls, pacing.visibleAreaMatches, pacing.clockSamples,
               pacing.previousZoom, pacing.targetZoom);
      pacing = {.module = pacing.module, .maximumStepUs = pacing.maximumStepUs, .catchUp = pacing.catchUp,
                .carriedUs = pacing.carriedUs, .lastRemainingUs = pacing.lastRemainingUs,
                .previousZoom = pacing.previousZoom, .targetZoom = pacing.targetZoom};
    }
  } catch (...) {
    // Buffered performance diagnostics must never affect presentation.
  }
}

static int detour_infinity_fx_render_clipping_polys(
    void* thisPtr, int x, int y, int referenceZ, void* fxRect, void* clipRect,
    std::uint8_t dither, std::uint32_t flags) {
  const auto original = g_infinityFxRenderClippingPolysHook.original();
  trace_multipart_fx("FXRenderClippingPolys 0x29E4C0", flags, x, y, fxRect, clipRect);
  std::array<int, 4> beamClip{};
  if (const auto* motion = g_projectileMotionScope; motion && motion->infinity == thisPtr) {
    const auto caller = reinterpret_cast<std::uintptr_t>(_ReturnAddress());
    const bool beamClipCall = motion->beam && caller == motion->beam->clipReturn &&
        motion->beamAnchor == core::ProjectilePoint{x, y};
    const bool chainClipCall = motion->chainFront && caller == g_chainSurfaceCalls.clipReturn;
    if ((beamClipCall || chainClipCall) && core::safe_read(clipRect, beamClip)) {
      // These renderers pass a world-space rectangle alongside the anchor.
      const int groundDeltaY = motion->delta.y + (chainClipCall ? motion->heightDelta : 0);
      if (chainClipCall) referenceZ -= motion->heightDelta;
      x += motion->delta.x;
      y += groundDeltaY;
      beamClip[0] += motion->delta.x;
      beamClip[1] += groundDeltaY;
      beamClip[2] += motion->delta.x;
      beamClip[3] += groundDeltaY;
      clipRect = beamClip.data();
    } else if (!motion->beam && !motion->chainFront && caller == g_projectileMotionContract.clipReturn &&
               motion->owns(thisPtr, clipRect)) {
      x += motion->delta.x;
      y += motion->delta.y;
    }
  }
  core::NativeFxSurfaceView fxSurface{};
  auto& ground = g_groundSurface;
  if (ground.infinity == thisPtr && ground.count && !ground.nativeOnly) {
    ground.clippingObserved = true;
    const bool captured = read_native_fx_surface(ground.flags, ground.rect.data(), fxSurface) &&
                          ground.mask.begin_call(fxSurface);
    if (!captured) ground_native_only(ground, "native clipping capture failed");
    const auto result = original(thisPtr, x, y, referenceZ, fxRect, clipRect, dither, flags);
    // A native return of zero also occurs when there are no clipping polygons.
    // In that case the before/after snapshots supply the identity transfer.
    if (captured) ground.mask.finish_call(fxSurface, 1);
    return result;
  }
  // A projectile owner can draw a clipped glow, unlock it, then lock a second
  // surface for the flight cell. The owner-wide capture would combine both
  // allocations and fail closed. The single-cell FX pass owns its own mask,
  // even when an enclosing projectile/VVC correlation is already active.
  const bool effectSurface = g_nativeOcclusionBridgeEnabled &&
      !g_creatureSpriteScope && g_effectSurfaceOwner.pending_candidate();
  auto* maskCapture = effectSurface ? &g_effectSurfaceMask : g_nativeOcclusionMaskCapture;
  // MonsterMulti/Quadrant/MultiNew clip one FX surface per native part.
  if (maskCapture && g_creatureSpriteScope && is_multipart_sprite(*g_creatureSpriteScope))
    *maskCapture = {};
  bool captureArmed = false;
  if (maskCapture) {
    if (read_native_fx_surface(flags, clipRect, fxSurface)) {
      captureArmed = maskCapture->begin_call(fxSurface);
    } else {
      maskCapture->invalidate();
    }
  }
  const int result = original(thisPtr, x, y, referenceZ, fxRect, clipRect, dither, flags);
  if (captureArmed) maskCapture->finish_call(fxSurface, result);
  auto* correlation = effectSurface && g_effectSurfaceCorrelation
      ? &*g_effectSurfaceCorrelation : g_nativeOcclusionCorrelation;
  if (correlation) {
    correlation->record_clipping({
        .infinity = reinterpret_cast<std::uintptr_t>(thisPtr),
        .x = x,
        .y = y,
        .referenceZ = referenceZ,
        .fxRect = reinterpret_cast<std::uintptr_t>(fxRect),
        .clipRect = reinterpret_cast<std::uintptr_t>(clipRect),
        .dither = dither,
        .flags = flags,
        .result = result,
    });
  }
  return result;
}

static void detour_game_static_render_bam(void* thisPtr, void* gameArea, void* vidMode) {
  if (bridge::replaces_basin_waterfall(static_cast<const game::CGameArea*>(gameArea))) {
    game::ResrefBuffer resref{};
    const auto offset = g_ctx->manifest->areaAnimations.gameStaticResref;
    if (offset && game::read_runtime_resref(static_cast<const std::byte*>(thisPtr) + offset, resref)) {
      const auto name = game::resref_view(resref);
      if (name == "AM28ADD" || name == "AM2805B" || name == "AM2805C") return;
    }
  }
  ResolvedAreaAnimationFrame resolvedAreaFrame{};
  int frameIndex = -1;
  const bool areaTarget =
      g_areaCompositionMode == AreaCompositionMode::Registry &&
      read_area_animation_frame(thisPtr, resolvedAreaFrame);
  const bool am0205eTarget =
      g_areaCompositionMode == AreaCompositionMode::AM0205EPrototype &&
      read_am0205e_frame(thisPtr, frameIndex);
  const auto previousAreaFrame = g_areaAnimationFrame;
  const auto previousAreaResolution = g_areaAnimationResolution;
  const int previousAreaSequence = g_areaAnimationSequence;
  const int previousAreaSlot = g_areaAnimationSlot;
  const int previousAreaTimelinePhase = g_areaAnimationTimelinePhase;
  const int previousFrame = g_am0205eFrameIndex;
  auto* previousLightingScope = g_areaLightingScope;
  AreaLightingScope lightingScope{};
  // Mask any outer owner, including unrelated nested CGameStatic calls.
  g_areaLightingScope = nullptr;
  if (areaTarget && g_areaLightingHooksEnabled && g_ctx && g_ctx->manifest &&
      core::area_lighting::enabled(resolvedAreaFrame.resref)) {
    const auto& runtime = g_ctx->manifest->areaAnimations;
    if (runtime.gameStaticResref >= runtime.vidCellResref) {
      lightingScope.paletteOwner = static_cast<std::byte*>(thisPtr) +
          (runtime.gameStaticResref - runtime.vidCellResref) + runtime.vidCellPalette;
      lightingScope.resref = resolvedAreaFrame.resref;
      if (gameArea) {
        const auto* areaBytes = static_cast<const std::byte*>(gameArea);
        game::CResRef areaRef{};
        game::CResWED* liveWed = nullptr;
        game::CRes wedResource{};
        game::ResrefBuffer areaName{}, wedName{};
        if (core::safe_read(areaBytes + offsetof(game::CGameArea, m_resref), areaRef) &&
            game::read_runtime_resref(areaRef.m_resRef.data(), areaName) &&
            core::safe_read(areaBytes + offsetof(game::CGameArea, m_pResWED), liveWed) &&
            liveWed && core::safe_read(liveWed, wedResource) &&
            game::read_runtime_resref(wedResource.resref, wedName)) {
          lightingScope.nightScene = core::area_lighting::tree_night_scene(
              game::resref_view(areaName), game::resref_view(wedName));
        }
      }
      g_areaLightingScope = &lightingScope;
    }
  }
  if (areaTarget) {
    const int worldActive = read_world_active();
    area_animation_clock::observe(thisPtr, resolvedAreaFrame.resref, resolvedAreaFrame.sequence,
                                  resolvedAreaFrame.slot, worldActive);
    select_area_timeline_frame(thisPtr, worldActive, resolvedAreaFrame);
    ++g_areaAnimationRenderDepth;
    g_areaAnimationFrame = resolvedAreaFrame.handle;
    g_areaAnimationResolution = resolvedAreaFrame.registry;
    g_areaAnimationSequence = resolvedAreaFrame.sequence;
    g_areaAnimationSlot = resolvedAreaFrame.slot;
    g_areaAnimationTimelinePhase = resolvedAreaFrame.timelinePhase;
  }
  if (am0205eTarget) {
    ++g_am0205eRenderDepth;
    g_am0205eFrameIndex = frameIndex;
  }
  constexpr std::array<char, 8> kAm0205e{{'A', 'M', '0', '2', '0', '5', 'E', '\0'}};
  const auto subjectId =
      areaTarget ? pack_probe_subject(resolvedAreaFrame.resref) : pack_probe_subject(kAm0205e);
  core::NativeOcclusionCorrelation nativeOcclusion{
      areaTarget || am0205eTarget ? core::NativeOcclusionOwner::AreaAnimation
                                 : core::NativeOcclusionOwner::None,
      reinterpret_cast<std::uintptr_t>(thisPtr), subjectId};
  // Every CGameStatic invocation masks an outer probe scope. Calls made by an
  // unrelated nested object must not be attributed to this replacement.
  NativeOcclusionCorrelationOverride nativeOcclusionOverride(
      g_nativeOcclusionProbeHookEnabled && (areaTarget || am0205eTarget)
          ? &nativeOcclusion
          : nullptr);
  core::NativeOcclusionMaskCapture nativeOcclusionMask{};
  NativeOcclusionMaskCaptureOverride nativeOcclusionMaskOverride(
      g_nativeOcclusionBridgeEnabled && areaTarget ? &nativeOcclusionMask : nullptr);

  g_gameStaticRenderBamHook.original()(thisPtr, gameArea, vidMode);
  if (g_areaLightingScope == &lightingScope && !lightingScope.transfer.valid) {
    thread_local std::set<std::array<char, 8>> reported;
    if (reported.insert(lightingScope.resref).second) {
      LOG_WARN("AREA_NATIVE_LIGHTING resref={} owner palette unavailable/incompatible; native BAM retained",
          std::string(lightingScope.resref.begin(), lightingScope.resref.end()));
    }
  }
  g_areaLightingScope = previousLightingScope;

  if (am0205eTarget) {
    --g_am0205eRenderDepth;
    g_am0205eFrameIndex = previousFrame;
  }
  if (areaTarget) {
    --g_areaAnimationRenderDepth;
    g_areaAnimationFrame = previousAreaFrame;
    g_areaAnimationResolution = previousAreaResolution;
    g_areaAnimationSequence = previousAreaSequence;
    g_areaAnimationSlot = previousAreaSlot;
    g_areaAnimationTimelinePhase = previousAreaTimelinePhase;
  }
}

static void retire_effect_cell(void* cell) noexcept {
  const auto serial = effect_animation_x4::end_occurrence(reinterpret_cast<std::uintptr_t>(cell));
  if (serial) { std::lock_guard lock(g_effectTimelineMutex); g_effectTimelineClock.forget(serial); }
}

static void* detour_effect_cell_construct(void* cell, std::uint64_t packedResref) {
  std::array<char, 8> resref{};
  (void)read_effect_resref(&packedResref, resref);
  retire_effect_cell(cell);
  effect_animation_x4::prefetch_resource(resref);
  if (effect_animation_x4::contains_resource(resref))
    (void)effect_animation_x4::begin_occurrence(reinterpret_cast<std::uintptr_t>(cell));
  auto* result = g_effectCellConstructHook.original()(cell, packedResref);
  return result;
}

static void detour_effect_cell_destruct(void* cell) {
  retire_effect_cell(cell);
  g_effectCellDestructHook.original()(cell);
}

static std::uintptr_t detour_effect_vvc_configure(void* owner, void* base) {
  std::array<char, 8> resref{};
  if (read_effect_resref(base, resref)) effect_animation_x4::prefetch_resource(resref);
  return g_effectVvcConfigureHook.original()(owner, base);
}

static std::uintptr_t detour_effect_vvc_sequence(void* owner, int direction) {
  const auto result = g_effectVvcSequenceHook.original()(owner, direction);
  if (g_ctx && g_ctx->manifest && owner) {
    void* cell = nullptr;
    std::array<char, 8> ref{};
    bool circusVeil{};
    const auto& rt = g_ctx->manifest->areaAnimations;
    if (core::safe_read(static_cast<const std::byte*>(owner) +
        g_ctx->manifest->effectAnimations.vvcVidCell, cell) && cell &&
        read_effect_resref(static_cast<const std::byte*>(cell) + rt.vidCellResref, ref, &circusVeil)) {
      std::int16_t sequence = -1, frame = -1;
      if (core::safe_read(static_cast<const std::byte*>(cell) + rt.vidCellCurrentSequence, sequence) &&
          core::safe_read(static_cast<const std::byte*>(cell) + rt.vidCellCurrentFrame, frame) && frame >= 0) {
        if (circusVeil) remap_circus_veil_slot(sequence, frame);
        std::uint32_t flags = 0;
        std::int32_t start = 0, loop = 0, current = 0;
        const auto* base = static_cast<const std::byte*>(owner);
        const bool profileRead = core::safe_read(base + game::EffectAnimationRuntime::Streaming::vvcFlags, flags) &&
            core::safe_read(base + game::EffectAnimationRuntime::Streaming::vvcStart, start) && core::safe_read(base + game::EffectAnimationRuntime::Streaming::vvcLoop, loop) &&
            core::safe_read(base + game::EffectAnimationRuntime::Streaming::vvcCurrent, current);
        const bool once = profileRead && core::effect_once_profile(flags, start, loop, current);
        effect_animation_x4::TimelineInfo timing{};
        auto phase = static_cast<std::uint32_t>(frame);
        if (effect_animation_x4::timeline_info(ref, sequence, timing, once))
          phase = static_cast<std::uint32_t>(static_cast<std::uint64_t>(frame) *
              timing.targetFpsNumerator * timing.nativeFpsDenominator /
              (static_cast<std::uint64_t>(timing.targetFpsDenominator) * timing.nativeFpsNumerator));
        effect_animation_x4::prefetch_window(reinterpret_cast<std::uintptr_t>(cell), ref,
            sequence, phase, once, read_world_active() <= 0);
      }
    }
  }
  return result;
}

static void detour_effect_destroy_game(void* game, unsigned char first, unsigned char second) {
  request_effect_timeline_generation();
  g_effectDestroyGameHook.original()(game, first, second);
}

static BOOL WINAPI detour_effect_delete_context(HGLRC context) {
  if (game::gl::current_context() == context) {
    effect_animation_x4::release_gpu(g_effectAnimationTextureApi);
    ground_icon_x2::forget_textures();
    item_description_x4::forget_textures();
  }
  const auto result = g_effectDeleteContextHook.original()(context);
  if (result) effect_animation_x4::context_destroyed(reinterpret_cast<std::uintptr_t>(context));
  return result;
}

static void detour_projectile_bam_render(void* thisPtr, std::uintptr_t drawFlags,
                                         void* renderContext) {
  void* cell = nullptr;
  const bool scoped = g_effectAnimationHooksEnabled;
  if (scoped && g_ctx && g_ctx->manifest && thisPtr) {
    (void)core::safe_read(
        reinterpret_cast<const std::byte*>(thisPtr) +
            g_ctx->manifest->effectAnimations.projectileVidCell,
        cell);
  }
  std::array<char, 8> resref{};
  const bool occlusionTarget = scoped && read_registered_effect_resref(cell, resref);
  const auto previousTraceOwner = g_projectileTraceOwner;
  const int traceResource = g_projectilePositionTraceEnabled && frame::boundary_available()
      ? projectile_trace_resource(resref) : -1;
  g_projectileTraceOwner = traceResource >= 0
      ? ProjectileTraceSubject{thisPtr, traceResource, g_ctx->manifest->effectAnimations.projectilePosition}
      : ProjectileTraceSubject{};
  const bool previousTraceActive = g_spimpfrTraceActive;
  const int previousTraceSequence = g_spimpfrTraceSequence;
  g_spimpfrTraceActive = occlusionTarget && observe_spimpfr_owner(thisPtr, cell, resref);
  core::NativeOcclusionCorrelation nativeOcclusion{
      core::NativeOcclusionOwner::ProjectileBam,
      reinterpret_cast<std::uintptr_t>(thisPtr), pack_probe_subject(resref)};
  NativeOcclusionCorrelationOverride nativeOcclusionOverride(
      g_nativeOcclusionProbeHookEnabled && occlusionTarget ? &nativeOcclusion : nullptr);
  core::NativeOcclusionMaskCapture nativeOcclusionMask{};
  NativeOcclusionMaskCaptureOverride nativeOcclusionMaskOverride(
      g_nativeOcclusionBridgeEnabled && occlusionTarget ? &nativeOcclusionMask : nullptr);
  const auto previousInstance = g_effectAnimationInstance;
  const auto previousCell = g_effectAnimationCell;
  if (scoped) {
    ++g_effectAnimationRenderDepth;
    g_effectAnimationInstance = thisPtr;
    g_effectAnimationCell = cell;
  }
  const bool previousOnceProfile = g_effectOnceProfile;
  g_effectOnceProfile = false;
  const auto delta = projectile_visual_delta(thisPtr, cell);
  ProjectileMotionScope motion{{delta.x, delta.y - delta.z}, delta.z};
  auto* previousMotion = g_projectileMotionScope;
  g_projectileMotionScope = delta != core::ProjectilePosition{} ? &motion : nullptr;
  g_projectileBamRenderHook.original()(thisPtr, drawFlags, renderContext);
  g_projectileMotionScope = previousMotion;
  g_effectOnceProfile = previousOnceProfile;
  if (scoped) {
    --g_effectAnimationRenderDepth;
    g_effectAnimationInstance = previousInstance;
    g_effectAnimationCell = previousCell;
  }
  g_spimpfrTraceActive = previousTraceActive;
  g_spimpfrTraceSequence = previousTraceSequence;
  g_projectileTraceOwner = previousTraceOwner;
}

static void detour_sky_strike_trace_render(void* thisPtr, std::uintptr_t drawFlags,
                                          void* renderContext) {
  const auto previousTraceOwner = g_projectileTraceOwner;
  g_projectileTraceOwner = {};
  if (thisPtr && g_ctx && frame::boundary_available()) {
    const auto& runtime = g_ctx->manifest->effectAnimations;
    void* cell = nullptr;
    std::array<char, 8> resref{};
    if (core::safe_read(static_cast<const std::byte*>(thisPtr) + runtime.projectileVidCell, cell) &&
        cell && read_effect_resref(static_cast<const std::byte*>(cell) +
            g_ctx->manifest->areaAnimations.vidCellResref, resref)) {
      const int resource = projectile_trace_resource(resref);
      if (resource >= 0) g_projectileTraceOwner = {thisPtr, resource, runtime.projectilePosition};
    }
  }
  g_skyStrikeTraceRenderHook.original()(thisPtr, drawFlags, renderContext);
  g_projectileTraceOwner = previousTraceOwner;
}

static void detour_vvc_vid_cell_render(void* thisPtr, void* gameArea, void* vidMode) {
  const CircusVeilPositionScope veilPosition(thisPtr, gameArea);
  if (!veilPosition.visible()) return;
  void* cell = nullptr;
  const bool scoped = g_effectAnimationHooksEnabled;
  if (scoped && g_ctx && g_ctx->manifest && thisPtr) {
    (void)core::safe_read(
        reinterpret_cast<const std::byte*>(thisPtr) +
            g_ctx->manifest->effectAnimations.vvcVidCell,
        cell);
  }
  std::array<char, 8> resref{};
  const bool occlusionTarget = scoped && read_registered_effect_resref(cell, resref);
  const auto previousTraceOwner = g_projectileTraceOwner;
  const int traceResource = g_projectilePositionTraceEnabled && frame::boundary_available()
      ? projectile_trace_resource(resref) : -1;
  g_projectileTraceOwner = traceResource >= 0
      ? ProjectileTraceSubject{thisPtr, traceResource, g_ctx->manifest->effectAnimations.vvcTracePosition}
      : ProjectileTraceSubject{};
  const bool previousTraceActive = g_spimpfrTraceActive;
  const int previousTraceSequence = g_spimpfrTraceSequence;
  g_spimpfrTraceActive = occlusionTarget && observe_spimpfr_owner(thisPtr, cell, resref);
  if (occlusionTarget) {
    log_effect_animation_diagnostic_once(
        resref, kEffectDiagnosticOwnerObserved, "owner-observed", -1, -1, -1, 0, 0);
  }
  core::NativeOcclusionCorrelation nativeOcclusion{
      core::NativeOcclusionOwner::VvcEffect,
      reinterpret_cast<std::uintptr_t>(thisPtr), pack_probe_subject(resref)};
  // Unregistered/nested effects must not inherit another object's WED mask.
  NativeOcclusionCorrelationOverride nativeOcclusionOverride(
      g_nativeOcclusionProbeHookEnabled && occlusionTarget ? &nativeOcclusion : nullptr);
  core::NativeOcclusionMaskCapture nativeOcclusionMask{};
  NativeOcclusionMaskCaptureOverride nativeOcclusionMaskOverride(
      g_nativeOcclusionBridgeEnabled && occlusionTarget ? &nativeOcclusionMask : nullptr);
  const auto previousInstance = g_effectAnimationInstance;
  const auto previousCell = g_effectAnimationCell;
  if (scoped) {
    ++g_effectAnimationRenderDepth;
    g_effectAnimationInstance = thisPtr;
    g_effectAnimationCell = cell;
  }
  const bool previousOnceProfile = g_effectOnceProfile;
  std::uint32_t flags = 0;
  std::int32_t start = 0, loop = 0, current = 0;
  const auto* owner = static_cast<const std::byte*>(thisPtr);
  const bool profileRead = scoped && thisPtr &&
      core::safe_read(owner + game::EffectAnimationRuntime::Streaming::vvcFlags, flags) && core::safe_read(owner + game::EffectAnimationRuntime::Streaming::vvcStart, start) &&
      core::safe_read(owner + game::EffectAnimationRuntime::Streaming::vvcLoop, loop) && core::safe_read(owner + game::EffectAnimationRuntime::Streaming::vvcCurrent, current);
  g_effectOnceProfile = profileRead && core::effect_once_profile(flags, start, loop, current);
  ProjectileMotionScope chainMotion{};
  auto* previousMotion = g_projectileMotionScope;
  g_projectileMotionScope = nullptr;
  if (g_chainObjectLookup && cell && g_ctx) {
    const std::string_view name(resref.data(), resref.size());
    if (name.starts_with("SPCHLGT") && prepare_chain_front(thisPtr, chainMotion))
      g_projectileMotionScope = &chainMotion;
  }
  g_vvcVidCellRenderHook.original()(thisPtr, gameArea, vidMode);
  g_projectileMotionScope = previousMotion;
  g_effectOnceProfile = previousOnceProfile;
  if (scoped) {
    --g_effectAnimationRenderDepth;
    g_effectAnimationInstance = previousInstance;
    g_effectAnimationCell = previousCell;
  }
  g_spimpfrTraceActive = previousTraceActive;
  g_spimpfrTraceSequence = previousTraceSequence;
  g_projectileTraceOwner = previousTraceOwner;
}

static int detour_effect_fx_lock(void* infinity, void* rect, int flags) {
  trace_multipart_fx("FXLock 0x29E190", flags, 0, 0, rect);
  g_projectileTraceCell = {};
  g_projectileTraceSurface = g_projectilePositionTraceEnabled ? infinity : nullptr;
  g_effectSurfaceOwner.begin(reinterpret_cast<std::uintptr_t>(infinity));
  g_deathFragmentSurface = {};
  g_effectSurfaceMask = {};
  g_effectSurfaceCorrelation.reset();
  g_effectSurfacePalette = {};
  g_effectSurfaceIndexedPalette = {};
  g_effectSurfacePlacement = {};
  g_effectSurfaceUnderlay.clear();
  g_effectSurfaceOpacityValid=false;
  g_effectSurfaceRect={};
  (void)core::safe_read(rect,g_effectSurfaceRect);
  const int result = g_effectFxLockHook.original()(infinity, rect, flags);
  if (!result) {
    g_effectSurfaceOwner.clear();
    g_projectileTraceSurface = nullptr;
  }
  if (g_groundFxRenderReturn) {
    g_groundSurface = {};
    if (result && core::safe_read(rect, g_groundSurface.rect)) {
      g_groundSurface.infinity = infinity;
      g_groundSurface.flags = static_cast<std::uint32_t>(flags);
    }
  }
  return result;
}

static int detour_projectile_fx_prep(void* infinity, void* rect, int flags,
                                    const core::ProjectilePoint* anchor, void* center) {
  const auto original = g_projectileFxPrepHook.original();
  auto* motion = g_projectileMotionScope;
  core::ProjectilePoint visual{};
  const auto caller = reinterpret_cast<std::uintptr_t>(_ReturnAddress());
  if (motion && motion->beam && caller == motion->beam->prepReturn) {
    motion->infinity = nullptr;
    motion->surfaceRect = nullptr;
    if (core::safe_read(anchor, visual)) {
      motion->beamAnchor = visual;
      motion->delta = motion->beamGeometry.segment_delta(visual);
      motion->infinity = infinity;
      motion->surfaceRect = rect;
      visual.x += motion->delta.x;
      visual.y += motion->delta.y;
      return original(infinity, rect, flags, &visual, center);
    }
  } else if (motion && !motion->beam && (flags & 0x80) &&
             caller == (motion->chainFront ? g_chainSurfaceCalls.prepReturn
                                          : g_projectileMotionContract.prepReturn) &&
             core::safe_read(anchor, visual)) {
    // The same world-space offset will be used by clipping and presentation.
    // Source-local geometry (including the shadow's height offset) is unchanged.
    motion->infinity = infinity;
    motion->surfaceRect = rect;
    visual.x += motion->delta.x;
    visual.y += motion->delta.y;
    return original(infinity, rect, flags, &visual, center);
  }
  return original(infinity, rect, flags, anchor, center);
}

static int detour_projectile_lit_fx_prep(void* infinity, void* rect,
    const core::ProjectilePoint* anchor, void* center, void* lightExtent,
    std::uint32_t lightTint, std::uint32_t areaTint, int flags) {
  const auto original = g_projectileLitFxPrepHook.original();
  auto* motion = g_projectileMotionScope;
  core::ProjectilePoint visual{};
  if (!motion ||
      reinterpret_cast<std::uintptr_t>(_ReturnAddress()) != g_projectileMotionContract.litPrepReturn ||
      !core::safe_read(anchor, visual)) {
    return original(infinity, rect, anchor, center, lightExtent, lightTint, areaTint, flags);
  }
  visual.x += motion->delta.x;
  visual.y += motion->delta.y;
  motion->infinity = infinity;
  // The helper renders and clips the halo itself, using the shifted anchor.
  motion->preparingLitSurface = true;
  const auto result = original(infinity, rect, &visual, center, lightExtent, lightTint, areaTint, flags);
  motion->preparingLitSurface = false;
  // The caller clips and submits the main surface after the helper returns.
  motion->surfaceRect = (result & 0xFF) ? rect : nullptr;
  return result;
}

static void install_projectile_motion(const AppContext& ctx) {
  if (!ctx.cfg.enableProjectileMotionPrototype) return;
  if (!g_effectAnimationHooksEnabled || !g_nativeOcclusionProbeHookEnabled || !ctx.manifest) {
    LOG_WARN("Projectile motion prototype unavailable: effect render or clipping hook missing");
    return;
  }
  const auto module = core::get_module_span(nullptr);
  const auto& runtime = ctx.manifest->effectAnimations;
  const auto& motion = runtime.projectileMotion;
  if (!module || !runtime.projectilePosition || !motion.bamVtable || !motion.areaVtable ||
      !motion.renderVtableSlot || !motion.area || !motion.objectId || !motion.renderMode ||
      !motion.nativeSpeed || !motion.extendedFlags || !motion.hasTravelDrawing ||
      !motion.areaArrived || !motion.timeStop ||
      !matches_pattern_at_rva(*module, motion.fxPrep, motion.fxPrepSignature)) {
    LOG_WARN("Projectile motion prototype unavailable: FX preparation signature differs");
    return;
  }
  const auto targets = [&](std::uintptr_t call, std::uintptr_t target) {
    return call && call < module->size && target &&
        core::rel32_target_checked(module->base + call, 0xE8, 1, 5) == module->base + target;
  };
  if (!targets(motion.prepCall, motion.fxPrep) ||
      !targets(motion.clipCall, ctx.manifest->areaAnimations.infinityFxRenderClippingPolys) ||
      !targets(motion.renderCall, runtime.infinityFxRender)) {
    LOG_WARN("Projectile motion prototype unavailable: native render callsites differ");
    return;
  }
  const auto base = reinterpret_cast<std::uintptr_t>(module->base);
  const auto renderMatches = [&](std::uintptr_t vtable) {
    const auto offset = vtable + motion.renderVtableSlot;
    std::uintptr_t renderer{};
    return offset <= module->size - sizeof(renderer) &&
        core::safe_read(module->base + offset, renderer) &&
        renderer == base + runtime.projectileBamRender;
  };
  if (!renderMatches(motion.bamVtable) || !renderMatches(motion.areaVtable)) {
    LOG_WARN("Projectile motion prototype unavailable: class render entries differ");
    return;
  }
  try {
    g_projectileFxPrepHook.create(reinterpret_cast<void*>(base + motion.fxPrep),
                                 reinterpret_cast<void*>(&detour_projectile_fx_prep));
    g_projectileFxPrepHook.enable();
    g_projectileMotionContract = {
        .bamVtable = base + motion.bamVtable, .areaVtable = base + motion.areaVtable,
        .prepReturn = base + motion.prepCall + 5, .clipReturn = base + motion.clipCall + 5,
        .renderReturn = base + motion.renderCall + 5};
    if (motion.cowVtable && renderMatches(motion.cowVtable))
      g_projectileMotionContract.cowVtable = base + motion.cowVtable;
    LOG_INFO("Projectile motion prototype enabled: buffered XY for shared BAM flight, "
             "XYZ for single-sprite descents, cow render={}", g_projectileMotionContract.cowVtable != 0);
  } catch (const std::exception& error) {
    (void)g_projectileFxPrepHook.remove();
    LOG_WARN("Projectile motion prototype unavailable: {}", error.what());
    return;
  }
  if (!matches_pattern_at_rva(*module, motion.litFxPrep, motion.litFxPrepSignature) ||
      !targets(motion.litPrepCall, motion.litFxPrep) ||
      !targets(motion.haloRenderCall, runtime.infinityFxRender)) {
    LOG_WARN("Projectile motion with halo unavailable: FX preparation or submission differs");
    return;
  }
  try {
    g_projectileLitFxPrepHook.create(reinterpret_cast<void*>(base + motion.litFxPrep),
                                    reinterpret_cast<void*>(&detour_projectile_lit_fx_prep));
    g_projectileLitFxPrepHook.enable();
    g_projectileMotionContract.litPrepReturn = base + motion.litPrepCall + 5;
    g_projectileMotionContract.haloRenderReturn = base + motion.haloRenderCall + 5;
    if (motion.multiVtable && renderMatches(motion.multiVtable))
      g_projectileMotionContract.multiVtable = base + motion.multiVtable;
    LOG_INFO("Projectile motion with halo enabled: shared anchor for halo and main surface, "
             "multi render={}", g_projectileMotionContract.multiVtable != 0);
  } catch (const std::exception& error) {
    (void)g_projectileLitFxPrepHook.remove();
    LOG_WARN("Projectile motion with halo unavailable: {}", error.what());
  }
}

static void install_beam_motion(const AppContext& ctx) {
  if (!g_projectileMotionContract.bamVtable) return;
  const auto module = core::get_module_span(nullptr);
  const auto& runtime = ctx.manifest->effectAnimations;
  const auto& beam = runtime.beamMotion;
  if (!module || !beam.fixedOrigin || !beam.fixedStep || !beam.heightDifference || !beam.groundLayer ||
      !beam.groundOffset || !matches_pattern_at_rva(*module, beam.groundOffset, beam.groundOffsetSignature))
    return;
  const auto base = reinterpret_cast<std::uintptr_t>(module->base);
  const auto targets = [&](std::uintptr_t call, std::uintptr_t target) {
    return call && call < module->size && target &&
        core::rel32_target_checked(module->base + call, 0xE8, 1, 5) == module->base + target;
  };
  g_beamGroundOffset = reinterpret_cast<BeamGroundOffsetFn>(base + beam.groundOffset);
  const std::array<ProjectileBamRenderFn, 2> detours{{&detour_beam_render<0>, &detour_beam_render<1>}};
  for (std::size_t i = 0; i < beam.renderers.size(); ++i) {
    const auto& renderer = beam.renderers[i];
    const auto slot = renderer.vtable + runtime.projectileMotion.renderVtableSlot;
    std::uintptr_t renderEntry{};
    if (!renderer.render || !renderer.vtable || !renderer.segmentCount ||
        !matches_pattern_at_rva(*module, renderer.render, renderer.signature) ||
        slot > module->size - sizeof(renderEntry) ||
        !core::safe_read(module->base + slot, renderEntry) || renderEntry != base + renderer.render ||
        !targets(renderer.prepCall, runtime.projectileMotion.fxPrep) ||
        !targets(renderer.clipCall, ctx.manifest->areaAnimations.infinityFxRenderClippingPolys) ||
        !targets(renderer.renderCall, runtime.infinityFxRender)) {
      LOG_WARN("Beam motion unavailable for renderer {:X}: native render contract differs", renderer.render);
      continue;
    }
    try {
      auto& hook = g_beamRenderHooks[i];
      hook.create(reinterpret_cast<void*>(renderEntry), reinterpret_cast<void*>(detours[i]));
      g_beamRenderContracts[i] = {base + renderer.prepCall + 5, base + renderer.clipCall + 5,
                                  base + renderer.renderCall + 5};
      hook.enable();
      LOG_INFO("Beam motion enabled for renderer {:X}: interpolated endpoints per displayed frame",
               renderer.render);
    } catch (const std::exception& error) {
      (void)g_beamRenderHooks[i].remove();
      g_beamRenderContracts[i] = {};
      LOG_WARN("Beam motion unavailable for renderer {:X}: {}", renderer.render, error.what());
    }
  }
}

static void install_chain_motion(const AppContext& ctx) {
  if (!g_projectileMotionContract.bamVtable) return;
  const auto module = core::get_module_span(nullptr);
  const auto& runtime = ctx.manifest->effectAnimations;
  const auto& chain = runtime.chainMotion;
  if (!module || !chain.emitTrail || !chain.lookupObject || !runtime.vvcTracePosition ||
      !chain.missileId || !chain.targetId || !chain.targetPosition ||
      !chain.childListTail || !chain.childListCount || !chain.childListNodeId ||
      !matches_pattern_at_rva(*module, chain.emitTrail, chain.emitTrailSignature) ||
      !matches_pattern_at_rva(*module, chain.lookupObject, chain.lookupObjectSignature)) return;
  const auto targets = [&](std::uintptr_t call, std::uintptr_t target) {
    return call && call < module->size && target &&
        core::rel32_target_checked(module->base + call, 0xE8, 1, 5) == module->base + target;
  };
  if (!targets(chain.emitTrailCall, chain.emitTrail) ||
      !targets(chain.prepCall, runtime.projectileMotion.fxPrep) ||
      !targets(chain.clipCall, ctx.manifest->areaAnimations.infinityFxRenderClippingPolys) ||
      !targets(chain.renderCall, runtime.infinityFxRender)) {
    LOG_WARN("Chain front motion unavailable: native trail or FX callsites differ");
    return;
  }
  const auto base = reinterpret_cast<std::uintptr_t>(module->base);
  try {
    g_chainTrailEmitHook.create(reinterpret_cast<void*>(base + chain.emitTrail),
                                reinterpret_cast<void*>(&detour_chain_trail_emit));
    g_chainObjectLookup = reinterpret_cast<ChainObjectLookupFn>(base + chain.lookupObject);
    g_chainTrailEmitReturn = base + chain.emitTrailCall + 5;
    g_chainSurfaceCalls = {base + chain.prepCall + 5, base + chain.clipCall + 5,
                           base + chain.renderCall + 5};
    g_chainTrailEmitHook.enable();
    LOG_INFO("Chain front motion enabled: visual front per native leg, including rebounds");
  } catch (const std::exception& error) {
    (void)g_chainTrailEmitHook.remove();
    g_chainObjectLookup = nullptr;
    g_chainTrailEmitReturn = 0;
    g_chainSurfaceCalls = {};
    LOG_WARN("Chain front motion unavailable: {}", error.what());
  }
}

static void install_vertical_strike_trace(const AppContext& ctx) {
  if (!g_projectilePositionTraceEnabled || !ctx.manifest) return;
  const auto module = core::get_module_span(nullptr);
  const auto& runtime = ctx.manifest->effectAnimations;
  if (!module || !runtime.skyStrikeRender || !runtime.skyStrikeFxRenderCall ||
      !matches_pattern_at_rva(*module, runtime.skyStrikeRender, runtime.skyStrikeRenderSignature) ||
      runtime.skyStrikeFxRenderCall >= module->size ||
      core::rel32_target_checked(module->base + runtime.skyStrikeFxRenderCall, 0xE8, 1, 5) !=
          module->base + runtime.infinityFxRender) {
    LOG_WARN("SkyStrike position trace unavailable: native render contract differs");
    return;
  }
  const auto base = reinterpret_cast<std::uintptr_t>(module->base);
  try {
    g_skyStrikeTraceRenderHook.create(reinterpret_cast<void*>(base + runtime.skyStrikeRender),
                                     reinterpret_cast<void*>(&detour_sky_strike_trace_render));
    g_skyStrikeTraceFxReturn = base + runtime.skyStrikeFxRenderCall + 5;
    g_skyStrikeTraceRenderHook.enable();
    LOG_INFO("SkyStrike position trace enabled: native XYZ and final draw anchor per swap");
  } catch (const std::exception& error) {
    (void)g_skyStrikeTraceRenderHook.remove();
    g_skyStrikeTraceFxReturn = 0;
    LOG_WARN("SkyStrike position trace unavailable: {}", error.what());
  }
}

static int render_ground_layer(void* infinity, void* cell, int x, int y,
                               int flags, int transparency) {
  auto& surface = g_groundSurface;
  const auto original = g_effectFxRenderBamHook.original();
  std::array<char, 8> resref{};
  const auto* bytes = static_cast<const std::byte*>(cell);
  const bool readableRef = cell && g_ctx && g_ctx->manifest &&
      core::safe_read(bytes + g_ctx->manifest->itemIcons.vidCellResref, resref);
  record_ground_submission(surface, resref);
  if (surface.nativeOnly) return original(infinity, cell, x, y, flags, transparency);
  if (!cell || !g_ctx || !g_ctx->manifest || surface.infinity != infinity ||
      !g_effectCellCenter || !g_effectCellSize) {
    ground_native_only(surface, "ground owner or geometry API unavailable");
    return original(infinity, cell, x, y, flags, transparency);
  }
  if (surface.count == surface.layers.size()) {
    ground_native_only(surface, "pile exceeds supported layer count");
    return original(infinity, cell, x, y, flags, transparency);
  }
  std::array<int, 2> center{}, size{};
  std::uint8_t highlighted{};
  auto& layer = surface.layers[surface.count];
  if (!readableRef ||
      !core::safe_read(bytes + offsetof(game::CVidCell, m_bShadowOn), highlighted) ||
      highlighted > 1 || !g_effectCellCenter(cell, center.data()) ||
      !g_effectCellSize(cell, size.data())) {
    ground_native_only(surface, "ground CVidCell metadata or geometry unavailable");
    return original(infinity, cell, x, y, flags, transparency);
  }
  const char* failure = nullptr;
  if (!ground_icon_x2::resolve(resref, size[0], size[1], layer.asset, failure)) {
    ground_native_only(surface, failure ? failure : "ground asset unresolved");
    return original(infinity, cell, x, y, flags, transparency);
  }
  layer.x = x - center[0];
  layer.y = y - center[1];
  layer.highlighted = highlighted != 0;
  const auto* previousOwner = g_groundPaletteOwner;
  auto* previousLayer = g_groundPaletteLayer;
  g_groundPaletteOwner = bytes + g_ctx->manifest->areaAnimations.vidCellPalette;
  g_groundPaletteLayer = &layer;
  const int result = original(infinity, cell, x, y, flags, transparency);
  g_groundPaletteOwner = previousOwner;
  g_groundPaletteLayer = previousLayer;
  if (result) ++surface.count;
  else ground_native_only(surface, "native ground layer render failed");
  return result;
}

static int detour_effect_fx_render_bam(void* infinity, void* cell, int x, int y,
                                      int flags, int transparency) {
  trace_multipart_fx("FXRenderBam 0x29E260 enter", flags, x, y);
  if (g_groundFxRenderReturn &&
      reinterpret_cast<std::uintptr_t>(_ReturnAddress()) == g_groundFxRenderReturn)
    return render_ground_layer(infinity, cell, x, y, flags, transparency);
  if (g_groundSurface.infinity == infinity && g_groundSurface.count)
    ground_native_only(g_groundSurface, "foreign FX layer mixed with ground pile");
  const bool previousNormalProfile=g_effectNormalTextureProfile;
  g_effectNormalTextureProfile=(flags & 8)==0;
  std::array<char,8> ref{};
  const bool registered = g_effectAnimationHooksEnabled &&
      !g_creatureSpriteScope && read_registered_effect_resref(cell, ref) &&
      core::effect_secondary_scope::enabled(ref);
  // Capture the source even when the registry or secondary scope rejects it.
  if (cell && !g_creatureSpriteScope && g_ctx && g_ctx->manifest) {
    auto nativeRef=ref;
    const auto& runtime = g_ctx->manifest->areaAnimations;
    const auto* cellBytes = static_cast<const std::byte*>(cell);
    if (runtime.enabled && (nativeRef[0] || read_effect_resref(cellBytes+runtime.vidCellResref,nativeRef)) &&
        core::effect_indexed_palette::death_fragment(nativeRef)) {
      g_deathFragmentSurface = {};
      auto& trace = g_deathFragmentSurface;
      trace.surface=infinity; trace.cell=cell; trace.ref=nativeRef; trace.registered=registered;
      (void)core::safe_read(cellBytes+runtime.vidCellCurrentSequence,trace.sequence);
      (void)core::safe_read(cellBytes+runtime.vidCellCurrentFrame,trace.slot);
      if (!registered) trace.reason=!effect_animation_x4::contains_resource(nativeRef) ?
          "resource missing" : "secondary scope refused";
    }
  }
  if (g_projectileTraceSurface == infinity && frame::boundary_available()) {
    const int resource = projectile_trace_resource(ref);
    if (resource >= 0) g_projectileTraceCell = {cell, resource};
  }
  g_effectSurfaceOwner.submit(reinterpret_cast<std::uintptr_t>(infinity),
                              reinterpret_cast<std::uintptr_t>(cell), registered);
  g_effectSurfaceUnderlay.clear();
  g_effectSurfaceIndexedPalette={};
  g_effectSurfaceOpacityValid=false;
  g_effectSurfaceNativeOpacity=255;
  g_effectSurfacePlacement={};
  if (g_effectSurfaceOwner.pending_candidate()) {
    std::array<int,2> center{},size{};
    if (g_effectCellCenter && g_effectCellSize &&
        g_effectCellCenter(cell,center.data()) && g_effectCellSize(cell,size.data()))
      g_effectSurfacePlacement={x-center[0],y-center[1],size[0],size[1],true};
    if (g_effectSurfaceOwner.submissions()>1) {
      // Native bit0x100 writes transparent source pixels too. Unsupported
      // destructive writes must retain the complete native composition.
      if ((flags & 0x100) || !capture_effect_native_underlay(flags))
        g_effectSurfacePlacement.valid=false;
    }
    g_effectSurfaceCorrelation.emplace(core::NativeOcclusionOwner::ProjectileBam,
        reinterpret_cast<std::uintptr_t>(cell), pack_probe_subject(ref));
    effect_animation_x4::prefetch_resource(ref);
    const auto key = reinterpret_cast<std::uintptr_t>(cell);
    if (!effect_animation_x4::occurrence_serial(key))
      (void)effect_animation_x4::begin_occurrence(key);
  } else {
    g_effectSurfaceCorrelation.reset();
    g_effectSurfacePlacement = {};
  }
  const auto previousRealizingCell = g_effectSurfaceRealizingCell;
  g_effectSurfaceRealizingCell = registered ? cell : nullptr;
  const int result = g_effectFxRenderBamHook.original()(infinity, cell, x, y, flags, transparency);
  trace_multipart_fx("FXRenderBam 0x29E260 return", flags, x, y);
  g_effectSurfaceRealizingCell = previousRealizingCell;
  g_effectNormalTextureProfile=previousNormalProfile;
  return result;
}

static int detour_ground_fx_clipped(void* infinity, void* sourceRect, int x, int y,
                                   int centerX, int centerY, int flags, void* clip) {
  auto& surface = g_groundSurface;
  const bool owned = reinterpret_cast<std::uintptr_t>(_ReturnAddress()) == g_groundFxClippedReturn;
  auto* previous = g_groundFinalDraw;
  auto* previousTrace = g_groundTraceFinalDraw;
  g_groundTraceFinalDraw = owned ? &surface : nullptr;
  g_groundFinalDraw = owned && surface.infinity == infinity && !surface.nativeOnly &&
      surface.count && g_nativeOcclusionProbeHookEnabled && surface.clippingObserved
      ? &surface : nullptr;
  if (owned && !g_groundFinalDraw) {
    const char* reason = surface.nativeReason;
    if (!reason) reason = surface.infinity != infinity ? "ground FX owner mismatch" :
        !surface.count ? "no registered ground layers" : "native clipping not observed";
    ground_native_only(surface, reason);
  }
  const auto result = g_groundFxClippedHook.original()(
      infinity, sourceRect, x, y, centerX, centerY, flags, clip);
  g_groundFinalDraw = previous;
  g_groundTraceFinalDraw = previousTrace;
  if (owned) {
    if (!surface.finalDrawObserved) {
      log_ground_result(surface, "no-draw", "ground final texture draw not observed", x, y,
          surface.rect[2] - surface.rect[0], surface.rect[3] - surface.rect[1]);
    }
    surface = {};
  }
  return result;
}

static void install_ground_fx_hook(AppContext& ctx, const core::ModuleSpan& module) noexcept {
  if (!ctx.cfg.enableGroundItemIconX2 || !ground_icon_x2::ready() ||
      !g_nativeOcclusionBridgeEnabled || !ctx.manifest) return;
  const auto& runtime = ctx.manifest->itemIcons;
  const auto base = reinterpret_cast<std::uintptr_t>(module.base);
  const auto verified = [&](std::uintptr_t rva, std::string_view signature) {
    return rva && !signature.empty() && matches_pattern_at_rva(module, rva, signature);
  };
  if (!verified(runtime.groundFxRenderCall, runtime.groundFxRenderCallSignature) ||
      !verified(runtime.groundFxClippedCall, runtime.groundFxClippedCallSignature) ||
      !verified(runtime.groundFxClipped, runtime.groundFxClippedSignature)) {
    LOG_WARN("Ground icon x2 hook skipped: CGameContainer FX signatures differ");
    return;
  }
  try {
    g_groundFxClippedHook.create(reinterpret_cast<void*>(base + runtime.groundFxClipped),
                                 reinterpret_cast<void*>(&detour_ground_fx_clipped));
    g_groundFxClippedHook.enable();
    const auto& fx = g_effectAnimationTextureApi;
    g_groundIconTextureApi = {fx.DrawGenTexture, fx.DrawBindTexture, fx.DrawDeleteTexture,
                             fx.TexImage, fx.DrawGetRenderer, fx.glTextureState};
    g_groundPixelEncoding = reinterpret_cast<const area_animation_x4::NativePixelEncoding*>(
        base + ctx.manifest->areaAnimations.nativeTextureFormat);
    g_groundFxRenderReturn = base + runtime.groundFxRenderCall + 5;
    g_groundFxClippedReturn = base + runtime.groundFxClippedCall + 5;
    LOG_INFO("Ground icon x2 world hooks enabled: CGameContainer FX and native highlight");
  } catch (const std::exception& error) {
    (void)g_groundFxClippedHook.remove();
    LOG_WARN("Ground icon x2 hook skipped: {}", error.what());
  }
}

static int detour_projectile_fx_render(void* thisPtr, void* sourceRect, int x, int y,
                                       int renderFlags, int transparency, int drawFlags) {
  trace_multipart_fx("FXRender 0x29DF60 enter", drawFlags, x, y, sourceRect);
  const auto caller = reinterpret_cast<std::uintptr_t>(_ReturnAddress());
  core::ProjectilePoint motionDelta{};
  int heightDelta{};
  const ChainFront* chainFront = nullptr;
  auto* pendingChainHead = g_projectileMotionScope && caller == g_chainSurfaceCalls.renderReturn
      ? g_projectileMotionScope->pendingChainHead : nullptr;
  if (const auto* motion = g_projectileMotionScope; motion && motion->infinity == thisPtr) {
    const auto renderReturn = motion->chainFront ? g_chainSurfaceCalls.renderReturn
        : motion->beam ? motion->beam->renderReturn : g_projectileMotionContract.renderReturn;
    if (caller == renderReturn && motion->owns(thisPtr, sourceRect)) {
      motionDelta = motion->delta;
      heightDelta = motion->heightDelta;
      chainFront = motion->chainFront;
      x += motionDelta.x;
      y += motionDelta.y;
    } else if (!motion->beam && !motion->chainFront &&
               caller == g_projectileMotionContract.haloRenderReturn &&
               motion->preparingLitSurface) {
      motionDelta = motion->delta;
    }
  }
  const bool previousNormalProfile=g_effectNormalTextureProfile;
  g_effectNormalTextureProfile=(drawFlags & 8)==0;
  // The surface records the CVidCell actually submitted, including CGameAnimation
  // smoke, fragments, trail and area effects without a CProjectileBAM owner.
  // The last registered layer may use a captured native prefix. Unknown top
  // layers and unsupported compositions retain the complete native draw.
  auto* surfaceCell = reinterpret_cast<void*>(
      g_effectSurfaceOwner.candidate_cell(reinterpret_cast<std::uintptr_t>(thisPtr)));
  const auto previousCell = g_effectAnimationCell;
  const auto previousInstance = g_effectAnimationInstance;
  std::array<char,8> surfaceRef{};
  const bool smoke = surfaceCell && read_registered_effect_resref(surfaceCell, surfaceRef) &&
      surfaceRef == std::array<char,8>{'S','P','S','M','P','U','F','F'};
  const bool indexed=surfaceCell && core::effect_indexed_palette::requires_transfer(
      surfaceRef,g_effectSurfaceIndexedPalette);
  const bool indexedReady=!indexed || (g_effectSurfaceIndexedPalette.valid &&
      g_effectSurfaceIndexedPalette.sourceKind==core::effect_indexed_palette::source_kind(surfaceRef) &&
      (!g_effectNormalTextureProfile || core::effect_indexed_palette::supports_normal(
          g_effectSurfaceIndexedPalette.sourceKind)));
  const bool composed=g_effectSurfaceOwner.submissions()>1;
  const auto surfaceLayout=core::effect_surface_layout(surfaceRef,
      g_effectSurfacePlacement.width,g_effectSurfacePlacement.height,composed);
  // The fragment is recolored before upload. Its captured native shadow
  // remains in the FX canvas and keeps the color it already has.
  const bool recoloredFragments=core::effect_indexed_palette::death_fragment(surfaceRef);
  const bool compositionReady=surfaceLayout!=core::EffectSurfaceLayout::NativeOnly &&
      (!composed || (!smoke && (!indexed || recoloredFragments) && g_effectSurfaceOpacityValid &&
      !g_effectSurfaceUnderlay.empty()));
  const bool surfaceOwned = g_effectAnimationHooksEnabled && surfaceCell && g_effectSurfacePlacement.valid &&
      compositionReady &&
      (!smoke || g_effectSurfacePalette.valid) && indexedReady &&
      !g_creatureSpriteScope;
  const bool suppressOwner=(composed || indexed) && !surfaceOwned && !g_creatureSpriteScope;
  if(suppressOwner) {
    g_effectAnimationCell=nullptr;
    std::array<char,8> ref{};
    if(read_registered_effect_resref(previousCell,ref) &&
        effect_animation_x4::mark_diagnostic_stage_once(ref,0x20000000u))
      LOG_INFO("EFX_COMPOSITE_REJECT resref={} layers={} placement={} prefixBytes={} "
          "opacityValid={} opacity={}; complete native surface retained",
          effect_animation_resref_name(ref),g_effectSurfaceOwner.submissions(),
          g_effectSurfacePlacement.valid,g_effectSurfaceUnderlay.size(),
          g_effectSurfaceOpacityValid,g_effectSurfaceNativeOpacity);
  }
  const auto* previousPalette = g_effectDrawPalette;
  const auto* previousIndexedPalette=g_effectDrawIndexedPalette;
  const auto previousOpacity = g_effectDrawPaletteOpacity;
  const auto* previousPlacement=g_effectDrawPlacement;
  const auto* previousUnderlay=g_effectDrawUnderlay;
  const auto previousNativeOpacity=g_effectDrawNativeOpacity;
  g_effectDrawUnderlay=surfaceOwned && composed ? &g_effectSurfaceUnderlay : nullptr;
  g_effectDrawNativeOpacity=g_effectSurfaceNativeOpacity;
  g_effectDrawPlacement=surfaceOwned ? &g_effectSurfacePlacement : nullptr;
  g_effectDrawPalette = surfaceOwned && smoke ? &g_effectSurfacePalette : nullptr;
  if(surfaceOwned && indexed) g_effectSurfaceIndexedPalette=core::effect_indexed_palette::for_draw(
      g_effectSurfaceIndexedPalette,g_effectNormalTextureProfile);
  g_effectDrawIndexedPalette=surfaceOwned && indexed ? &g_effectSurfaceIndexedPalette : nullptr;
  g_effectDrawPaletteOpacity = g_effectSurfacePaletteOpacity;
  if (surfaceOwned) {
    g_effectAnimationCell = surfaceCell;
    g_effectAnimationInstance = previousInstance ? previousInstance : surfaceCell;
    ++g_effectAnimationRenderDepth;
    if (effect_animation_x4::mark_diagnostic_stage_once(surfaceRef, 0x40000000u)) {
      LOG_INFO("EFX_NATIVE_SURFACE resref={} cell={:X} flags={:X} smokePalette={:016X} opacity={} "
          "source={}x{} offset={},{} layers={} nativePrefix={} nativeOpacity={}",
          std::string(surfaceRef.begin(), surfaceRef.end()),
          reinterpret_cast<std::uintptr_t>(surfaceCell), drawFlags,
          smoke ? g_effectSurfacePalette.fingerprint : 0,
          smoke ? g_effectSurfacePaletteOpacity : 255,
          g_effectSurfacePlacement.width,g_effectSurfacePlacement.height,
          g_effectSurfacePlacement.x,g_effectSurfacePlacement.y,
          g_effectSurfaceOwner.submissions(),composed,g_effectSurfaceNativeOpacity);
    }
  }
  NativeOcclusionCorrelationOverride correlationOverride(surfaceOwned && g_effectSurfaceCorrelation
      ? &*g_effectSurfaceCorrelation : g_nativeOcclusionCorrelation);
  NativeOcclusionMaskCaptureOverride maskOverride(surfaceOwned
      ? &g_effectSurfaceMask : g_nativeOcclusionMaskCapture);
  const bool scoped = g_effectAnimationHooksEnabled && g_effectAnimationRenderDepth > 0 &&
                      g_effectAnimationInstance && g_effectAnimationCell;
  if (scoped) ++g_effectAnimationFinalRenderDepth;
  ProjectilePositionDraw positionDraw{};
  positionDraw.position.anchorX = x;
  positionDraw.position.anchorY = y;
  positionDraw.position.motionDx = motionDelta.x;
  positionDraw.position.motionDy = motionDelta.y;
  positionDraw.position.motionDz = heightDelta;
  if (chainFront) {
    positionDraw.chainId = chainFront->projectileId;
    positionDraw.chainNative = chainFront->latestNative;
    positionDraw.chainFinished = chainFront->finished;
  }
  const auto* previousTraceDraw = g_projectileTraceDraw;
  g_projectileTraceDraw = nullptr;
  const auto traceCell = g_projectileTraceSurface == thisPtr
      ? g_projectileTraceCell : ProjectileTraceSubject{};
  g_projectileTraceCell = {};
  g_projectileTraceSurface = nullptr;
  if (g_projectileTraceOwner.instance &&
      (g_projectileTraceOwner.instance == previousInstance || caller == g_skyStrikeTraceFxReturn) &&
      (!traceCell.instance || traceCell.resource == g_projectileTraceOwner.resource)) {
    positionDraw.subject = g_projectileTraceOwner;
    const auto offset = positionDraw.subject.worldPositionOffset;
    positionDraw.position.worldValid = offset != 0 && core::safe_read(
        static_cast<const std::byte*>(positionDraw.subject.instance) + offset, positionDraw.position.world);
    // The HD owner may be suppressed above. The native final draw still supplies a sample.
  } else if (traceCell.instance) {
    // Special renders reach the FX bridge with a cell and no projectile object.
    positionDraw.subject = traceCell;
  }
  if (positionDraw.subject.instance) g_projectileTraceDraw = &positionDraw;
  auto* previousPendingChainHead = g_pendingChainHeadDraw;
  g_pendingChainHeadDraw = pendingChainHead;
  auto deathTrace=g_deathFragmentSurface;
  auto* previousDeathDraw=g_deathFragmentDraw;
  const bool deathPass=deathTrace.surface==thisPtr && deathTrace.cell;
  const auto deathLayers=g_effectSurfaceOwner.submissions();
  if(deathPass && deathTrace.registered && !surfaceOwned) {
    deathTrace.reason=surfaceCell!=deathTrace.cell ? "native top layer or owner mismatch" :
        !g_effectSurfacePlacement.valid ? "placement or native prefix rejected" :
        !indexedReady ? "realized palette rejected" :
        !compositionReady ? "composite or opacity rejected" : "FX owner unavailable";
  }
  g_deathFragmentDraw=deathPass ? &deathTrace : nullptr;
  const int result = g_projectileFxRenderHook.original()(
      thisPtr, sourceRect, x, y, renderFlags, transparency, drawFlags);
  g_deathFragmentDraw=previousDeathDraw;
  if (deathPass) log_death_fragment(deathTrace,deathLayers);
  g_deathFragmentSurface={};
  trace_multipart_fx("FXRender 0x29DF60 return", drawFlags, x, y, sourceRect);
  g_pendingChainHeadDraw = previousPendingChainHead;
  g_projectileTraceDraw = previousTraceDraw;
  if (scoped) --g_effectAnimationFinalRenderDepth;
  if (surfaceOwned) {
    --g_effectAnimationRenderDepth;
    g_effectAnimationInstance = previousInstance;
  }
  if(surfaceOwned || suppressOwner) g_effectAnimationCell=previousCell;
  g_effectSurfaceOwner.clear();
  g_effectDrawPalette = previousPalette;
  g_effectDrawIndexedPalette=previousIndexedPalette;
  g_effectDrawPaletteOpacity = previousOpacity;
  g_effectDrawPlacement=previousPlacement;
  g_effectDrawUnderlay=previousUnderlay;
  g_effectDrawNativeOpacity=previousNativeOpacity;
  g_effectNormalTextureProfile=previousNormalProfile;
  return result;
}

template <std::size_t Index>
static void detour_additional_creature_render(
    void* thisPtr, std::uintptr_t a2, std::uintptr_t a3, std::uintptr_t a4,
    std::uintptr_t a5, std::uintptr_t a6, std::uintptr_t a7, std::uintptr_t a8,
    std::uintptr_t a9, std::uintptr_t a10, std::uintptr_t a11, std::uintptr_t a12,
    std::uintptr_t a13, std::uintptr_t a14) {
  CreatureSpriteScope scope{};
  bool target = false;
  if (g_creatureSpriteHooksEnabled && g_ctx && g_ctx->manifest && thisPtr) {
    const auto& runtime = g_ctx->manifest->areaAnimations;
    const auto& entry = runtime.additionalCreatureRenders[Index];
    const auto module = core::get_module_span(nullptr);
    std::uintptr_t vtable{};
    std::uint16_t animation{};
    if (module && core::safe_read(thisPtr, vtable) &&
        core::safe_read(static_cast<const std::byte*>(thisPtr) + runtime.monsterAnimationId, animation)) {
      const auto base = reinterpret_cast<std::uintptr_t>(module->base);
      const auto owner = vtable == base + entry.vtable ? entry.owner :
          (entry.alternateVtable && vtable == base + entry.alternateVtable ? entry.alternateOwner : 0);
      target = owner && creature_sprite_x2::animation_targets_owner(animation, owner);
      if (target) {
        scope.owner = CreatureSpriteOwner::Additional;
        scope.animationId = animation;
        scope.generation = next_creature_sprite_generation();
        scope.dynamicCells = true;
        scope.layeredComposition = entry.composite;
      }
    }
  }
  CreatureSpriteScopeOverride scopeOverride(target ? &scope : nullptr);
  core::NativeOcclusionCorrelation nativeOcclusion{
      target ? core::NativeOcclusionOwner::AdditionalCreature : core::NativeOcclusionOwner::None,
      reinterpret_cast<std::uintptr_t>(thisPtr), scope.animationId};
  NativeOcclusionCorrelationOverride nativeOcclusionOverride(
      g_nativeOcclusionProbeHookEnabled && target ? &nativeOcclusion : nullptr);
  core::NativeOcclusionMaskCapture nativeOcclusionMask{};
  NativeOcclusionMaskCaptureOverride nativeOcclusionMaskOverride(
      g_nativeOcclusionBridgeEnabled && target ? &nativeOcclusionMask : nullptr);
  game::CPoint projectedPosition{};
  g_additionalCreatureHooks[Index].original()(thisPtr, a2, a3, a4, project_creature_render_position(a5, projectedPosition), a6, a7, a8,
      a9, a10, a11, a12, a13, a14);
  if (target) {
    static std::array<std::atomic<std::uint8_t>, 65'536> logged{};
    const auto state = static_cast<std::uint8_t>(scope.replacements ? 2 : 1);
    if (!(logged[scope.animationId].fetch_or(state, std::memory_order_relaxed) & state))
      LOG_INFO("Q3M_FAMILY_WITNESS animation={:04X} nativeScope={} replacements={} layers={} incomplete={}",
          scope.animationId, Index, scope.replacements, scope.layerCount, scope.compositionIncomplete);
  }
}

static void detour_monster_render(
    void* thisPtr, std::uintptr_t a2, std::uintptr_t a3, std::uintptr_t a4,
    std::uintptr_t a5, std::uintptr_t a6, std::uintptr_t a7, std::uintptr_t a8,
    std::uintptr_t a9, std::uintptr_t a10, std::uintptr_t a11, std::uintptr_t a12,
    std::uintptr_t a13, std::uintptr_t a14) {
  trace_creature_cadence_cell(thisPtr, CreatureSpriteOwner::Monster);
  ResolvedCreatureSpriteFrame resolved{};
  const bool target =
      g_creatureSpriteHooksEnabled &&
      read_creature_sprite_frame(thisPtr, CreatureSpriteOwner::Monster, resolved);
  CreatureSpriteScope scope{};
  const bool shaderScoped = g_spriteShaderScopeActive;
  if (target || shaderScoped) scope.owner = CreatureSpriteOwner::Monster;
  if (target) {
    scope.generation = next_creature_sprite_generation();
    scope.animationId = resolved.animationId;
    (void)append_creature_sprite_layer(scope, resolved);
    {
      // Every native Monster may submit body, extra cell and equipment into
      // one FX surface. Select composition by active layers, never by ID.
      const auto& runtime = g_ctx->manifest->areaAnimations;
      const auto* base = static_cast<const std::byte*>(thisPtr);
      for (std::size_t index = 0; index < runtime.monsterCompositeCells.size(); ++index) {
        std::int32_t enabled = 0;
        void* cell = nullptr;
        if (!runtime.monsterCompositeCells[index] ||
            !runtime.monsterCompositeEnabled[index] ||
            !core::safe_read(base + runtime.monsterCompositeEnabled[index], enabled)) {
          scope.layeredComposition = true;
          scope.compositionIncomplete = true;
          continue;
        }
        if (!enabled) continue;
        if (!core::safe_read(base + runtime.monsterCompositeCells[index], cell)) {
          scope.layeredComposition = true;
          scope.compositionIncomplete = true;
          continue;
        }
        // Native equipment is optional even when its enable flag is set.
        if (!cell && index == 1) continue;
        // An active unresolved layer must also select composition: falling
        // back to the body-only path would erase it when its bounds fit.
        scope.layeredComposition = true;
        ResolvedCreatureSpriteFrame overlay{};
        if (!read_registered_creature_cell(scope.animationId, cell,
                                            "CGameAnimationTypeMonster overlay", overlay) ||
            !append_creature_sprite_layer(scope, overlay)) {
          scope.compositionIncomplete = true;
        }
      }
    }
    if (scope.layeredComposition) {
      static std::array<std::atomic<bool>, 65'536> compositionScopeLogged{};
      if (!compositionScopeLogged[scope.animationId].exchange(true, std::memory_order_relaxed)) {
        LOG_INFO("Monster native composite scope animation=0x{:04X}, registered layers={}, incomplete={}",
                 scope.animationId, scope.layerCount, scope.compositionIncomplete);
      }
    }
  }
  // Every Monster invocation masks an outer creature scope. A nested
  // non-target render must never inherit the outer sprite's palette/frame.
  CreatureSpriteScopeOverride scopeOverride(target || shaderScoped ? &scope : nullptr);
  core::NativeOcclusionCorrelation nativeOcclusion{
      target ? core::NativeOcclusionOwner::Monster : core::NativeOcclusionOwner::None,
      reinterpret_cast<std::uintptr_t>(thisPtr), resolved.animationId};
  NativeOcclusionCorrelationOverride nativeOcclusionOverride(
      g_nativeOcclusionProbeHookEnabled && target ? &nativeOcclusion : nullptr);
  core::NativeOcclusionMaskCapture nativeOcclusionMask{};
  NativeOcclusionMaskCaptureOverride nativeOcclusionMaskOverride(
      g_nativeOcclusionBridgeEnabled && target ? &nativeOcclusionMask : nullptr);

  game::CPoint projectedPosition{};
  const auto displayPosition = project_creature_render_position(a5, projectedPosition);
  g_monsterRenderHook.original()(thisPtr, a2, a3, a4, displayPosition, a6, a7, a8, a9, a10,
                                 a11, a12, a13, a14);

  if (target) {
    static std::array<std::atomic<bool>, 65'536> noReplacementLogged{};
    if (scope.replacements == 0 &&
        !noReplacementLogged[scope.animationId].exchange(
            true, std::memory_order_relaxed)) {
      LOG_WARN(
          "Registered creature animation 0x{:04X} reached no compatible "
          "owner-scoped palette/texture (target Realize={}, foreign Realize={}, "
          "layers={}, captured={}, incomplete={}); "
          "native BAM rendering remains active",
          scope.animationId, scope.targetRealizes, scope.foreignRealizes,
          scope.layerCount, scope.compositionCount, scope.compositionIncomplete);
    }
  }
}

static void detour_monster_icewind_render(
    void* thisPtr, std::uintptr_t a2, std::uintptr_t a3, std::uintptr_t a4,
    std::uintptr_t a5, std::uintptr_t a6, std::uintptr_t a7, std::uintptr_t a8,
    std::uintptr_t a9, std::uintptr_t a10, std::uintptr_t a11, std::uintptr_t a12,
    std::uintptr_t a13, std::uintptr_t a14) {
  trace_creature_cadence_cell(thisPtr, CreatureSpriteOwner::MonsterIcewind);
  ResolvedCreatureSpriteFrame resolved{};
  const bool target =
      g_creatureSpriteHooksEnabled &&
      read_creature_sprite_frame(thisPtr, CreatureSpriteOwner::MonsterIcewind, resolved);
  CreatureSpriteScope scope{};
  // Native Icewind paints body and optional weapon into one FX surface.
  // Discover every actually realized cell; a missing weapon keeps the entire draw native.
  scope.layeredComposition = true;
  scope.dynamicCells = target;
  const bool shaderScoped = g_spriteShaderScopeActive;
  if (target || shaderScoped) scope.owner = CreatureSpriteOwner::MonsterIcewind;
  if (target) {
    scope.generation = next_creature_sprite_generation();
    scope.animationId = resolved.animationId;
    (void)append_creature_sprite_layer(scope, resolved);
  }
  // Every MonsterIcewind invocation masks an outer creature scope. A nested
  // non-target render must never inherit the outer sprite's palette/frame.
  CreatureSpriteScopeOverride scopeOverride(target || shaderScoped ? &scope : nullptr);
  core::NativeOcclusionCorrelation nativeOcclusion{
      target ? core::NativeOcclusionOwner::MonsterIcewind
             : core::NativeOcclusionOwner::None,
      reinterpret_cast<std::uintptr_t>(thisPtr), resolved.animationId};
  NativeOcclusionCorrelationOverride nativeOcclusionOverride(
      g_nativeOcclusionProbeHookEnabled && target ? &nativeOcclusion : nullptr);
  core::NativeOcclusionMaskCapture nativeOcclusionMask{};
  NativeOcclusionMaskCaptureOverride nativeOcclusionMaskOverride(
      g_nativeOcclusionBridgeEnabled && target ? &nativeOcclusionMask : nullptr);

  game::CPoint projectedPosition{};
  g_monsterIcewindRenderHook.original()(thisPtr, a2, a3, a4, project_creature_render_position(a5, projectedPosition), a6, a7, a8, a9, a10,
                                        a11, a12, a13, a14);

  if (target) {
    static std::array<std::atomic<bool>, 65'536> noReplacementLogged{};
    if (scope.replacements == 0 &&
        !noReplacementLogged[scope.animationId].exchange(
            true, std::memory_order_relaxed)) {
      LOG_WARN(
          "Registered creature animation 0x{:04X} reached no compatible "
          "owner-scoped palette/texture (target Realize={}, foreign Realize={}); "
          "native BAM rendering remains active",
          scope.animationId, scope.targetRealizes, scope.foreignRealizes);
    }
  }
}

static void detour_monster_quadrant_render(
    void* thisPtr, std::uintptr_t a2, std::uintptr_t a3, std::uintptr_t a4,
    std::uintptr_t a5, std::uintptr_t a6, std::uintptr_t a7, std::uintptr_t a8,
    std::uintptr_t a9, std::uintptr_t a10, std::uintptr_t a11, std::uintptr_t a12,
    std::uintptr_t a13, std::uintptr_t a14) {
  CreatureSpriteScope scope{};
  const bool target =
      g_creatureSpriteHooksEnabled &&
      read_multipart_creature_sprite_scope(
          thisPtr, CreatureSpriteOwner::MonsterQuadrant, scope);
  const bool shaderScoped = g_spriteShaderScopeActive;
  if (target || shaderScoped) scope.owner = CreatureSpriteOwner::MonsterQuadrant;
  if (target) {
    scope.generation = next_creature_sprite_generation();
    scope.traceMultipartFx = sample_multipart_fx_render(scope.animationId);
  }
  // Every invocation masks an outer creature scope. A target scope contains
  // all four cells or none, so a malformed quadrant never produces a partial
  // HD/native frame merely because its later parts were unreadable.
  CreatureSpriteScopeOverride scopeOverride(target || shaderScoped ? &scope : nullptr);
  core::NativeOcclusionCorrelation nativeOcclusion{
      target ? core::NativeOcclusionOwner::MonsterQuadrant
             : core::NativeOcclusionOwner::None,
      reinterpret_cast<std::uintptr_t>(thisPtr), scope.animationId};
  NativeOcclusionCorrelationOverride nativeOcclusionOverride(
      g_nativeOcclusionProbeHookEnabled && target ? &nativeOcclusion : nullptr);
  core::NativeOcclusionMaskCapture nativeOcclusionMask{};
  NativeOcclusionMaskCaptureOverride nativeOcclusionMaskOverride(
      g_nativeOcclusionBridgeEnabled && target ? &nativeOcclusionMask : nullptr);

  trace_multipart_fx("MonsterQuadrant::Render enter");
  game::CPoint projectedPosition{};
  g_monsterQuadrantRenderHook.original()(thisPtr, a2, a3, a4, project_creature_render_position(a5, projectedPosition), a6, a7, a8,
                                         a9, a10, a11, a12, a13, a14);
  trace_multipart_fx("MonsterQuadrant::Render returned");
  log_multipart_render_result(scope);

  if (target && scope.multipartNativeDraws != 0) {
    static std::array<std::atomic<bool>, 65'536> incompleteReplacementLogged{};
    if (!incompleteReplacementLogged[scope.animationId].exchange(
            true, std::memory_order_relaxed)) {
      LOG_WARN(
          "Registered MonsterQuadrant animation 0x{:04X} replaced {}/{} native "
          "parts (target Realize={}, foreign Realize={}); unresolved draws remained native",
          scope.animationId, scope.replacements, scope.layerCount,
          scope.targetRealizes, scope.foreignRealizes);
    }
  }
}

static void detour_multi_new_render(
    void* thisPtr, std::uintptr_t a2, std::uintptr_t a3, std::uintptr_t a4,
    std::uintptr_t a5, std::uintptr_t a6, std::uintptr_t a7, std::uintptr_t a8,
    std::uintptr_t a9, std::uintptr_t a10, std::uintptr_t a11, std::uintptr_t a12,
    std::uintptr_t a13, std::uintptr_t a14) {
  const auto diagnosticSample = trace_multipart_entry(
      thisPtr, reinterpret_cast<std::uintptr_t>(_ReturnAddress()), CreatureSpriteOwner::MultiNew);
  CreatureSpriteScope scope{};
  const bool target =
      g_creatureSpriteHooksEnabled &&
      read_multipart_creature_sprite_scope(thisPtr, CreatureSpriteOwner::MultiNew,
                                           scope);
  const bool shaderScoped = g_spriteShaderScopeActive;
  if (target || shaderScoped) scope.owner = CreatureSpriteOwner::MultiNew;
  if (target) {
    scope.generation = next_creature_sprite_generation();
    scope.traceMultipartFx = sample_multipart_fx_render(scope.animationId);
  }
  // MultiNew is also a native per-cell renderer: nine dragon cells or four
  // Demogorgon cells. It must not enter the character CPU-composite path.
  CreatureSpriteScopeOverride scopeOverride(target || shaderScoped ? &scope : nullptr);
  core::NativeOcclusionCorrelation nativeOcclusion{
      target ? core::NativeOcclusionOwner::MultiNew
             : core::NativeOcclusionOwner::None,
      reinterpret_cast<std::uintptr_t>(thisPtr), scope.animationId};
  NativeOcclusionCorrelationOverride nativeOcclusionOverride(
      g_nativeOcclusionProbeHookEnabled && target ? &nativeOcclusion : nullptr);
  core::NativeOcclusionMaskCapture nativeOcclusionMask{};
  NativeOcclusionMaskCaptureOverride nativeOcclusionMaskOverride(
      g_nativeOcclusionBridgeEnabled && target ? &nativeOcclusionMask : nullptr);

  trace_multipart_fx("MultiNew::Render enter");
  game::CPoint projectedPosition{};
  g_multiNewRenderHook.original()(thisPtr, a2, a3, a4, project_creature_render_position(a5, projectedPosition), a6, a7, a8, a9,
                                  a10, a11, a12, a13, a14);
  trace_multipart_fx("MultiNew::Render returned");
  log_multipart_render_result(scope);

  if (diagnosticSample != 0) {
    LOG_INFO(
        "MDR1 diagnostic v1 MultiNew result: call={}, selected={}, "
        "animation=0x{:04X}, layers={}, replacements={}, targetRealizes={}, "
        "foreignRealizes={}",
        diagnosticSample, target, scope.animationId, scope.layerCount,
        scope.replacements, scope.targetRealizes, scope.foreignRealizes);
  }
  if (target && scope.multipartNativeDraws != 0) {
    static std::array<std::atomic<bool>, 65'536> incompleteReplacementLogged{};
    if (!incompleteReplacementLogged[scope.animationId].exchange(
            true, std::memory_order_relaxed)) {
      LOG_WARN(
          "Registered MultiNew animation 0x{:04X} replaced {}/{} native parts "
          "(target Realize={}, foreign Realize={}); unresolved draws remained native",
          scope.animationId, scope.replacements, scope.layerCount,
          scope.targetRealizes, scope.foreignRealizes);
    }
  }
}

static void detour_monster_multi_render(
    void* thisPtr, std::uintptr_t a2, std::uintptr_t a3, std::uintptr_t a4,
    std::uintptr_t a5, std::uintptr_t a6, std::uintptr_t a7, std::uintptr_t a8,
    std::uintptr_t a9, std::uintptr_t a10, std::uintptr_t a11, std::uintptr_t a12,
    std::uintptr_t a13, std::uintptr_t a14) {
  const auto diagnosticSample = trace_multipart_entry(
      thisPtr, reinterpret_cast<std::uintptr_t>(_ReturnAddress()), CreatureSpriteOwner::MonsterMulti);
  CreatureSpriteScope scope{};
  const bool target = g_creatureSpriteHooksEnabled &&
      read_multipart_creature_sprite_scope(thisPtr, CreatureSpriteOwner::MonsterMulti, scope);
  const bool shaderScoped = g_spriteShaderScopeActive;
  if (target || shaderScoped) scope.owner = CreatureSpriteOwner::MonsterMulti;
  if (target) {
    scope.generation = next_creature_sprite_generation();
    scope.traceMultipartFx = sample_multipart_fx_render(scope.animationId);
  }
  // Preserve the native part draws, centers, clipping and ordering. A rejected
  // invocation masks any outer scope and never borrows its HD palette/frame.
  CreatureSpriteScopeOverride scopeOverride(target || shaderScoped ? &scope : nullptr);
  core::NativeOcclusionCorrelation nativeOcclusion{
      target ? core::NativeOcclusionOwner::MonsterMulti : core::NativeOcclusionOwner::None,
      reinterpret_cast<std::uintptr_t>(thisPtr), scope.animationId};
  NativeOcclusionCorrelationOverride nativeOcclusionOverride(
      g_nativeOcclusionProbeHookEnabled && target ? &nativeOcclusion : nullptr);
  core::NativeOcclusionMaskCapture nativeOcclusionMask{};
  NativeOcclusionMaskCaptureOverride nativeOcclusionMaskOverride(
      g_nativeOcclusionBridgeEnabled && target ? &nativeOcclusionMask : nullptr);

  trace_multipart_fx("MonsterMulti::Render enter");
  game::CPoint projectedPosition{};
  g_monsterMultiRenderHook.original()(thisPtr, a2, a3, a4, project_creature_render_position(a5, projectedPosition), a6, a7, a8, a9,
                                      a10, a11, a12, a13, a14);
  trace_multipart_fx("MonsterMulti::Render returned");
  log_multipart_render_result(scope);

  if (diagnosticSample != 0) {
    LOG_INFO("MDR1 diagnostic v3 MonsterMulti result: call={}, selected={}, "
             "animation=0x{:04X}, layers={}, replacements={}, targetRealizes={}, foreignRealizes={}, "
             "submittedDraws={}, nativeFallbackDraws={}, uncorrelatedDraws={}",
             diagnosticSample, target, scope.animationId, scope.layerCount,
             scope.replacements, scope.targetRealizes, scope.foreignRealizes,
             scope.submittedNativeDraws, scope.unreplacedNativeDraws,
             scope.uncorrelatedNativeDraws);
  }
  if (!target) return;
  const auto observedParts = static_cast<std::size_t>(std::count_if(
      scope.layers.begin(), scope.layers.begin() + scope.layerCount,
      [](const auto& layer) { return layer.nativeDrawObserved; }));
  if (scope.unreplacedNativeDraws != 0 || scope.uncorrelatedNativeDraws != 0) {
    static std::atomic<bool> incompleteLogged{false};
    if (!incompleteLogged.exchange(true, std::memory_order_relaxed)) {
      LOG_WARN("Registered MonsterMulti animation 0x{:04X}: {} submitted draws, "
               "{} native fallback draws, {} uncorrelated draws, {}/{} parts observed "
               "(target Realize={}, foreign Realize={})",
               scope.animationId, scope.submittedNativeDraws, scope.unreplacedNativeDraws,
               scope.uncorrelatedNativeDraws, observedParts, scope.layerCount,
               scope.targetRealizes, scope.foreignRealizes);
    }
  } else if (observedParts == scope.layerCount) {
    static std::atomic<bool> completeLogged{false};
    if (!completeLogged.exchange(true, std::memory_order_relaxed)) {
      LOG_INFO("Registered MonsterMulti animation 0x{:04X} replaced {}/{} native parts",
               scope.animationId, scope.replacements, scope.layerCount);
    }
  } else if (scope.submittedNativeDraws != 0) {
    static std::atomic<bool> partialLogged{false};
    if (!partialLogged.exchange(true, std::memory_order_relaxed)) {
      LOG_INFO("Registered MonsterMulti animation 0x{:04X}: all {} submitted draws HD; "
               "{}/{} registered parts not submitted (not a replacement failure)",
               scope.animationId, scope.submittedNativeDraws,
               scope.layerCount - observedParts, scope.layerCount);
    }
  }
}

static void detour_character_render(
    void* thisPtr, std::uintptr_t a2, std::uintptr_t a3, std::uintptr_t a4,
    std::uintptr_t a5, std::uintptr_t a6, std::uintptr_t a7, std::uintptr_t a8,
    std::uintptr_t a9, std::uintptr_t a10, std::uintptr_t a11, std::uintptr_t a12,
    std::uintptr_t a13, std::uintptr_t a14) {
  trace_creature_cadence_cell(thisPtr, CreatureSpriteOwner::Character);
  ResolvedCreatureSpriteFrame resolved{};
  const bool target =
      g_creatureSpriteHooksEnabled &&
      read_creature_sprite_frame(thisPtr, CreatureSpriteOwner::Character, resolved);
  CreatureSpriteScope scope{};
  scope.layeredComposition = true;
  const bool shaderScoped = g_spriteShaderScopeActive;
  if (target || shaderScoped) scope.owner = CreatureSpriteOwner::Character;
  if (target) {
    if (g_interpolationSprite.slowSince) {
      scope.slowPosePhase = creature_sprite_x2::frame_is_interpolated(resolved.handle);
    }
    scope.generation = next_creature_sprite_generation();
    scope.animationId = resolved.animationId;
    (void)append_creature_sprite_layer(scope, resolved);
    if (g_ctx && g_ctx->manifest) {
      const auto animationBase = reinterpret_cast<std::uintptr_t>(thisPtr);
      constexpr std::array<const char*, 3> kOverlayLabels{{
          "CGameAnimationTypeCharacter weapon",
          "CGameAnimationTypeCharacter offhand",
          "CGameAnimationTypeCharacter helmet",
      }};
      const auto& runtime = g_ctx->manifest->areaAnimations;
      for (std::size_t index = 0; index < runtime.characterOverlayCells.size(); ++index) {
        void* overlayCell = nullptr;
        if (!core::safe_read(
                reinterpret_cast<const void*>(animationBase + runtime.characterOverlayCells[index]),
                overlayCell)) {
          scope.compositionIncomplete = true;
          continue;
        }
        if (!overlayCell) {
          continue;
        }
        ResolvedCreatureSpriteFrame overlay{};
        if (read_registered_creature_cell(scope.animationId, overlayCell,
                                          kOverlayLabels[index], overlay, scope.slowPosePhase)) {
          (void)append_creature_sprite_layer(scope, overlay);
        } else {
          (void)append_unregistered_palette_owner(scope, overlayCell);
        }
      }
    }
  }
  // Character rendering is layered. Capture every registered native layer in
  // Realize order, then replace the engine's single final composite draw.
  CreatureSpriteScopeOverride scopeOverride(target || shaderScoped ? &scope : nullptr);
  core::NativeOcclusionCorrelation nativeOcclusion{
      target ? core::NativeOcclusionOwner::Character : core::NativeOcclusionOwner::None,
      reinterpret_cast<std::uintptr_t>(thisPtr), resolved.animationId};
  NativeOcclusionCorrelationOverride nativeOcclusionOverride(
      g_nativeOcclusionProbeHookEnabled && target ? &nativeOcclusion : nullptr);
  core::NativeOcclusionMaskCapture nativeOcclusionMask{};
  NativeOcclusionMaskCaptureOverride nativeOcclusionMaskOverride(
      g_nativeOcclusionBridgeEnabled && target ? &nativeOcclusionMask : nullptr);

  game::CPoint projectedPosition{};
  g_characterRenderHook.original()(thisPtr, a2, a3, a4, project_creature_render_position(a5, projectedPosition), a6, a7, a8, a9, a10,
                                   a11, a12, a13, a14);

  if (target) {
    if (scope.p3PaletteCaptured) {
      LOG_INFO("Q3M_P3_DRAW animation={:04X} generation={} replacementBound={} layers={} incomplete={}",
               scope.animationId, scope.generation, scope.replacements != 0,
               scope.compositionCount, scope.compositionIncomplete);
    }
    static std::array<std::atomic<bool>, 65'536> noReplacementLogged{};
    if (scope.replacements == 0 &&
        !noReplacementLogged[scope.animationId].exchange(
            true, std::memory_order_relaxed)) {
      LOG_WARN(
          "Registered character animation 0x{:04X} reached no compatible "
          "owner-scoped composite (target Realize={}, captured layers={}, foreign "
          "Realize={}, unregistered layers={}, incomplete={}); native BAM rendering "
          "remains active",
          scope.animationId, scope.targetRealizes, scope.compositionCount,
          scope.foreignRealizes, scope.unregisteredLayerRealizes,
          scope.compositionIncomplete);
    }
  }
}

// Opt-in P3 evidence only. The trace uses the already correlated snapshot;
// its extra CPU decode and log I/O must be disabled for timing comparisons.
void trace_q3m_p3_palette(CreatureSpriteScope& scope, std::size_t layerIndex,
                         const ResolvedCreatureSpriteFrame& current,
                         const creature_sprite_x2::PaletteSnapshot& captured,
                         std::uint32_t flags, std::uint32_t transparency) noexcept {
  if (!g_ctx || !g_ctx->cfg.enableCreatureSpritePaletteTrace ||
      scope.animationId != 0x6110 || scope.owner != CreatureSpriteOwner::Character ||
      !creature_sprite_x2::frame_uses_q3m_profile(current.handle)) return;
  try {
    constexpr std::size_t limit = 1024;
    thread_local std::set<std::array<std::uint64_t, 4>> seen;
    if (seen.size() >= limit) return;
    std::uint64_t paletteHash = 14695981039346656037ull;
    for (auto color : captured.colors) {
      for (unsigned n = 0; n < 4; ++n) {
        paletteHash = (paletteHash ^ (color & 255u)) * 1099511628211ull;
        color >>= 8;
      }
    }
    const std::array<std::uint64_t, 4> key{
        reinterpret_cast<std::uintptr_t>(current.cell), paletteHash,
        (static_cast<std::uint64_t>(current.handle.resourceIndex) << 32) |
            current.handle.frameIndex,
        (static_cast<std::uint64_t>(captured.encoding.externalFormat) << 32) |
            captured.encoding.type};
    if (!seen.insert(key).second) return;
    scope.p3PaletteCaptured = true;
    std::ostringstream colors;
    colors << std::hex << std::setfill('0');
    for (const auto color : captured.colors) colors << std::setw(8) << color;
    std::vector<std::uint32_t> pixels;
    std::uint64_t fingerprint{};
    const bool decoded = creature_sprite_x2::reconstruct_frame_pixels(
        current.handle, captured, pixels, fingerprint);
    const auto checksum = static_cast<std::uint32_t>(crc32(
        0, reinterpret_cast<const Bytef*>(pixels.data()),
        static_cast<uInt>(pixels.size() * sizeof(std::uint32_t))));
    LOG_INFO(
        "Q3M_P3_PALETTE animation={:04X} generation={} cell={:X} layer={} "
        "resref={} sequence={} slot={} frame={} format={:X} type={:X} "
        "flags={:X} transparency={} decoded={} pixels={} crc32={:08X} "
        "fingerprint={:016X} colors={}",
        scope.animationId, scope.generation, reinterpret_cast<std::uintptr_t>(current.cell),
        layerIndex, std::string(current.resref.data(),
            std::find(current.resref.begin(), current.resref.end(), '\0') - current.resref.begin()),
        current.sequence, current.slot, current.handle.frameIndex,
        captured.encoding.externalFormat, captured.encoding.type, flags, transparency,
        decoded, pixels.size(), checksum, fingerprint, colors.str());
    if (seen.size() == limit) LOG_INFO("Q3M_P3_PALETTE capture limit reached: {} unique records", limit);
  } catch (...) {
    // A diagnostic failure must leave the native palette/composition untouched.
  }
}

// Exact resref ownership shared by the read-only probe and opt-in UI pilot.
bool paperdoll_probe_cell(void* cell) noexcept {
  if ((!g_paperdollProbeReady && !g_paperdollHDReady) || !g_ctx || !g_ctx->manifest || !cell) return false;
  std::array<char, 8> resref{};
  paperdoll_q3m::ResourceId body{};
  return core::safe_read(static_cast<const std::byte*>(cell) +
                            g_ctx->manifest->itemIcons.vidCellResref, resref) &&
         paperdoll_q3m::resource_for_resref(resref, body);
}

void trace_paperdoll_palette(void* paletteThis, const std::uint32_t* output,
                             std::uintptr_t caller, std::uint32_t flags,
                             std::uint32_t transparency) noexcept {
  if (!g_paperdollProbeReady || !g_ctx || !g_ctx->manifest) return;
  try {
    const auto address = reinterpret_cast<std::uintptr_t>(paletteThis);
    const auto offset = g_ctx->manifest->areaAnimations.vidCellPalette;
    if (address < offset) return;
    auto* cell = reinterpret_cast<void*>(address - offset);
    if (!paperdoll_probe_cell(cell)) return;
    std::array<std::uint32_t, 256> colors{};
    creature_sprite_x2::NativePixelEncoding encoding{};
    game::CVidPalette native{};
    std::int16_t frame = -1, sequence = -1;
    const auto* bytes = static_cast<const std::byte*>(cell);
    const auto& runtime = g_ctx->manifest->itemIcons;
    std::array<char,8> resref{};
    paperdoll_q3m::ResourceId body{};
    if (!core::safe_read(bytes + runtime.vidCellResref,resref) ||
        !paperdoll_q3m::resource_for_resref(resref,body)) return;
    if (!core::safe_read(output, colors) || !core::safe_read(paletteThis, native) ||
        !core::safe_read(bytes + runtime.vidCellCurrentFrame, frame) ||
        !core::safe_read(bytes + runtime.vidCellCurrentSequence, sequence)) return;
    const bool encodingRead = core::safe_read(g_creatureSpriteTextureApi.nativePixelEncoding, encoding);
    const auto checksum = static_cast<std::uint32_t>(crc32(0,
        reinterpret_cast<const Bytef*>(colors.data()), static_cast<uInt>(sizeof(colors))));
    const auto callerRva = caller >= g_paperdollProbeModuleBase ? caller-g_paperdollProbeModuleBase : 0;
    thread_local std::array<std::set<std::array<std::uint64_t, 4>>,paperdoll_q3m::kScope.size()> seenByBody;
    auto& seen=seenByBody[static_cast<std::size_t>(body)];
    constexpr std::size_t limit = 64;
    const std::array<std::uint64_t, 4> key{checksum, callerRva,
        static_cast<std::uint16_t>(frame) | (static_cast<std::uint64_t>(static_cast<std::uint16_t>(sequence)) << 16),
        flags | (static_cast<std::uint64_t>(transparency) << 32)};
    if (seen.size() >= limit || !seen.insert(key).second) return;
    std::ostringstream palette, source, ranges;
    palette << std::hex << std::setfill('0');
    source << std::hex << std::setfill('0');
    for (const auto color : colors) palette << std::setw(8) << color;
    std::array<std::uint32_t, 256> sourceColors{};
    const bool sourceRead = native.m_nEntries == 256 && core::safe_read(native.m_pPalette, sourceColors);
    if (sourceRead) for (const auto color : sourceColors) source << std::setw(8) << color;
    for (const auto row : native.m_rangeColors) ranges << static_cast<unsigned>(row) << ',';
    LOG_INFO("P7_UI_PALETTE resref={} cell={:X} sequence={} slot={} callerRva={:X} "
             "kind={} entries={} ranges={} flags={:X} transparency={} encodingRead={} format={:X} type={:X} "
             "globalOutput={} crc32={:08X} sourceRead={} sourceColors={} colors={}",
        std::string(resref.begin(),resref.end()), reinterpret_cast<std::uintptr_t>(cell), sequence, frame, callerRva, native.m_nType,
        native.m_nEntries, ranges.str(), flags, transparency, encodingRead,
        encoding.externalFormat, encoding.type, output == g_creatureSpriteTextureApi.realizedPalette,
        checksum, sourceRead, source.str(), palette.str());
    if (seen.size() == limit) LOG_INFO("P7_UI_PALETTE limit={} reached", limit);
  } catch (...) { /* Diagnostic failure retains native rendering. */ }
}

void trace_paperdoll_draw(void* cell, std::uintptr_t caller, int x, int y,
                          int width, int height, const void* sourceRect,
                          const void* renderRect, const void* clipRect,
                          std::uint32_t flags) noexcept {
  if (!g_paperdollProbeReady || !paperdoll_probe_cell(cell)) return;
  try {
    const auto* bytes = static_cast<const std::byte*>(cell);
    const auto& runtime = g_ctx->manifest->itemIcons;
    std::array<char,8> resref{};
    paperdoll_q3m::ResourceId body{};
    if (!core::safe_read(bytes + runtime.vidCellResref,resref) ||
        !paperdoll_q3m::resource_for_resref(resref,body)) return;
    std::int16_t frame = -1, sequence = -1;
    std::array<std::int32_t, 12> rectangles{};
    std::array<std::int32_t, 4> source{}, render{}, clip{};
    const bool sr = core::safe_read(sourceRect, source);
    const bool rr = core::safe_read(renderRect, render);
    const bool cr = core::safe_read(clipRect, clip);
    if (!core::safe_read(bytes + runtime.vidCellCurrentFrame, frame) ||
        !core::safe_read(bytes + runtime.vidCellCurrentSequence, sequence)) return;
    std::copy(source.begin(), source.end(), rectangles.begin());
    std::copy(render.begin(), render.end(), rectangles.begin()+4);
    std::copy(clip.begin(), clip.end(), rectangles.begin()+8);
    const auto crc = static_cast<std::uint32_t>(crc32(0,
        reinterpret_cast<const Bytef*>(rectangles.data()), static_cast<uInt>(sizeof(rectangles))));
    // The native CVidCell may clear reserved entries after Realize. Observe the
    // shared palette again at draw submission, without changing those entries.
    std::array<std::uint32_t, 256> drawPalette{};
    const bool drawPaletteRead = core::safe_read(g_creatureSpriteTextureApi.realizedPalette, drawPalette);
    const auto paletteCrc = static_cast<std::uint32_t>(crc32(0,
        reinterpret_cast<const Bytef*>(drawPalette.data()), static_cast<uInt>(sizeof(drawPalette))));
    const auto callerRva = caller >= g_paperdollProbeModuleBase ? caller-g_paperdollProbeModuleBase : 0;
    thread_local std::array<std::set<std::array<std::uint64_t, 7>>,paperdoll_q3m::kScope.size()> seenByBody;
    auto& seen=seenByBody[static_cast<std::size_t>(body)];
    constexpr std::size_t limit = 128;
    const std::array<std::uint64_t, 7> key{callerRva, crc,
        static_cast<std::uint16_t>(frame) | (static_cast<std::uint64_t>(static_cast<std::uint16_t>(sequence)) << 16),
        static_cast<std::uint32_t>(x) | (static_cast<std::uint64_t>(static_cast<std::uint32_t>(y)) << 32),
        static_cast<std::uint32_t>(width) | (static_cast<std::uint64_t>(static_cast<std::uint32_t>(height)) << 32), flags, paletteCrc};
    if (seen.size() >= limit || !seen.insert(key).second) return;
    std::ostringstream palette;
    palette << std::hex << std::setfill('0');
    if (drawPaletteRead) for (const auto color : drawPalette) palette << std::setw(8) << color;
    LOG_INFO("P7_UI_DRAW resref={} cell={:X} sequence={} slot={} callerRva={:X} x={} y={} "
             "logical={}x{} flags={:X} sourceRead={} source={},{},{},{} renderRead={} render={},{},{},{} "
             "clipRead={} clip={},{},{},{} nativeTone={} drawPaletteRead={} drawPaletteCrc32={:08X} drawColors={}",
        std::string(resref.begin(),resref.end()), reinterpret_cast<std::uintptr_t>(cell), sequence, frame, callerRva, x, y, width, height, flags,
        sr, source[0], source[1], source[2], source[3], rr, render[0], render[1], render[2], render[3],
        cr, clip[0], clip[1], clip[2], clip[3], g_nativeShaderTone, drawPaletteRead, paletteCrc, palette.str());
    if (seen.size() == limit) LOG_INFO("P7_UI_DRAW limit={} reached", limit);
  } catch (...) { /* Diagnostic failure retains native rendering. */ }
}

static void detour_vid_palette_realize(void* paletteThis, std::uint32_t* realizedOutput,
                                       std::uint32_t flags, void* rangeEffects,
                                       std::uint32_t transparency, std::uint32_t arg6) {
  auto* areaScope = g_areaLightingScope;
  core::area_lighting::Palette areaSource{};
  game::CVidPalette areaNative{};
  const bool areaOwner = areaScope && areaScope->paletteOwner == paletteThis;
  bool areaSourceRead = false;
  if (areaOwner) {
    areaScope->transfer = {};
    areaSourceRead = core::safe_read(paletteThis, areaNative) && areaNative.m_nType == 0 &&
        areaNative.m_nEntries == 256 && core::safe_read(areaNative.m_pPalette, areaSource);
  }
  auto* scope = g_creatureSpriteScope;
  const auto generation = scope ? scope->generation : 0;
  const auto caller = reinterpret_cast<std::uintptr_t>(_ReturnAddress());
  if (caller == g_creatureSpritePaletteReturn && g_ctx && g_ctx->manifest) {
    const auto paletteBase = reinterpret_cast<std::uintptr_t>(paletteThis);
    const auto paletteOffset = g_ctx->manifest->areaAnimations.vidCellPalette;
    if (paletteBase >= paletteOffset) {
      trace_mdr1_native_cell(reinterpret_cast<void*>(paletteBase - paletteOffset),
                             caller, true);
    }
  }
  bool ownerCandidate = false;
  std::size_t ownerLayer = kNoCreatureSpriteLayer;
  bool unregisteredOwner = false;
  if (scope) {
    scope->nativeDrawLayer = kNoCreatureSpriteLayer;
    if (scope->dynamicCells && caller == g_creatureSpritePaletteReturn && g_ctx && g_ctx->manifest) {
      const auto address = reinterpret_cast<std::uintptr_t>(paletteThis);
      const auto offset = g_ctx->manifest->areaAnimations.vidCellPalette;
      ResolvedCreatureSpriteFrame discovered{};
      if (address >= offset && read_registered_creature_cell(scope->animationId,
          reinterpret_cast<void*>(address - offset), creature_sprite_owner_label(scope->owner), discovered)) {
        const bool known = std::any_of(scope->layers.begin(), scope->layers.begin() + scope->layerCount,
            [&](const auto& layer) { return layer.cell == discovered.cell; });
        if (!known && !append_creature_sprite_layer(*scope, discovered)) scope->compositionIncomplete = true;
      } else {
        // A native layer without a registered counterpart invalidates the complete composite.
        scope->compositionIncomplete = true;
      }
    }
    for (std::size_t index = 0; index < scope->layerCount; ++index) {
      if (paletteThis == scope->layers[index].paletteOwner) {
        ownerLayer = index;
        break;
      }
    }
    if (ownerLayer == kNoCreatureSpriteLayer) {
      for (std::size_t index = 0; index < scope->unregisteredPaletteOwnerCount; ++index) {
        if (paletteThis == scope->unregisteredPaletteOwners[index]) {
          unregisteredOwner = true;
          break;
        }
      }
    }
    const bool targetCallsite = caller == g_creatureSpritePaletteReturn;
    if (ownerLayer != kNoCreatureSpriteLayer && targetCallsite) {
      // A Monster frame can issue another, unrelated Realize between its body
      // palette and RenderTexture. Only a new correlated owner palette may
      // supersede the pending frame; a foreign Realize must not discard it.
      scope->pendingLayer = kNoCreatureSpriteLayer;
      ++scope->targetRealizes;
      // Track native submission independently of palette capture success.
      scope->nativeDrawLayer = ownerLayer;
      scope->layers[ownerLayer].captureValid = false;
      std::uint16_t paletteKind = 0xFFFF;
      ownerCandidate = core::safe_read(reinterpret_cast<const std::byte*>(paletteThis) + 0x20,
                                       paletteKind) &&
                       paletteKind <= 1;
      if (ownerCandidate && scope->animationId == 0x7314u) {
        // Realize can observe a different native bank/frame from Render entry.
        // Validate the palette against exactly the cell that is being realized.
        ResolvedCreatureSpriteFrame current{};
        ownerCandidate = read_registered_creature_cell(scope->animationId, scope->layers[ownerLayer].cell,
            creature_sprite_owner_label(scope->owner), current);
        if (ownerCandidate) scope->layers[ownerLayer].frame = current.handle;
      }
      if (ownerCandidate && creature_sprite_x2::frame_requires_fixed_monster_palette(scope->layers[ownerLayer].frame)) {
        game::CVidPalette native{};
        std::array<std::uint32_t, 256> sourceColors{};
        const bool nativeRead = core::safe_read(paletteThis, native);
        ownerCandidate = nativeRead && native.m_nEntries > 0 &&
                         native.m_nEntries <= 256 && core::is_readable(
                             native.m_pPalette, static_cast<std::size_t>(native.m_nEntries) * sizeof(std::uint32_t));
        if (ownerCandidate) {
          std::memcpy(sourceColors.data(), native.m_pPalette,
                      static_cast<std::size_t>(native.m_nEntries) * sizeof(std::uint32_t));
          ownerCandidate = creature_sprite_x2::frame_accepts_fixed_monster_palette(
              scope->layers[ownerLayer].frame, paletteKind, sourceColors,
              static_cast<std::uint32_t>(native.m_nEntries));
        }
      }
      if (scope->animationId == 0x7314u) {
          game::CVidPalette native{};
          std::array<std::uint32_t, 256> sourceColors{};
          const bool nativeRead = core::safe_read(paletteThis, native);
          const bool sourceRead = nativeRead && native.m_nEntries > 0 && native.m_nEntries <= 256 &&
              core::is_readable(native.m_pPalette, static_cast<std::size_t>(native.m_nEntries) * sizeof(std::uint32_t));
          if (sourceRead) std::memcpy(sourceColors.data(), native.m_pPalette,
              static_cast<std::size_t>(native.m_nEntries) * sizeof(std::uint32_t));
          // Bounded palette-only diagnostics for the remaining Burning Man QA.
          const auto crc = static_cast<std::uint32_t>(crc32(0,
              reinterpret_cast<const Bytef*>(sourceColors.data()), sizeof(sourceColors)));
          thread_local std::set<std::array<std::uint64_t, 3>> seen;
          const std::array<std::uint64_t, 3> key{crc,
              static_cast<std::uint32_t>(native.m_nEntries),
              paletteKind | (static_cast<std::uint64_t>(ownerCandidate) << 32)};
          if (seen.size() < 8 && seen.insert(key).second) {
            std::ostringstream colors;
            colors << std::hex << std::setfill('0');
            if (sourceRead) for (const auto color : sourceColors) colors << std::setw(8) << color;
            LOG_INFO("MFIE_PALETTE animation=0x7314 nativeRead={} sourceRead={} kind={} entries={} "
                     "accepted={} crc32={:08X} globalOutput={} flags={:X} colors={}",
                nativeRead, sourceRead, paletteKind, native.m_nEntries, ownerCandidate, crc,
                realizedOutput == g_creatureSpriteTextureApi.realizedPalette, flags, colors.str());
          }
      }
      if (!ownerCandidate && scope->layeredComposition) {
        scope->compositionIncomplete = true;
      }
    } else {
      ++scope->foreignRealizes;
      if (scope->layeredComposition &&
          (targetCallsite || ownerLayer != kNoCreatureSpriteLayer || unregisteredOwner)) {
        scope->compositionIncomplete = true;
        if (targetCallsite && unregisteredOwner) {
          ++scope->unregisteredLayerRealizes;
        }
      }
    }
  }

  g_vidPaletteRealizeHook.original()(paletteThis, realizedOutput, flags, rangeEffects,
                                      transparency, arg6);
  if (g_groundPaletteLayer && paletteThis == g_groundPaletteOwner) {
    core::area_lighting::Palette source{}, realized{};
    game::CVidPalette palette{};
    area_animation_x4::NativePixelEncoding encoding{};
    if (core::safe_read(paletteThis, palette) && palette.m_nType == 0 &&
        palette.m_nEntries == 256 && core::safe_read(palette.m_pPalette, source) &&
        core::safe_read(realizedOutput, realized) &&
        g_groundPixelEncoding && core::safe_read(g_groundPixelEncoding, encoding) &&
        encoding.type == game::gl::UNSIGNED_INT_8_8_8_8_REV &&
        (encoding.externalFormat == game::gl::BGRA || encoding.externalFormat == game::gl::RGBA)) {
      g_groundPaletteLayer->lighting = core::area_lighting::derive(
          source, realized, encoding.externalFormat == game::gl::BGRA);
    }
  }
  if (g_effectSurfaceRealizingCell && g_ctx && g_ctx->manifest &&
      paletteThis == static_cast<std::byte*>(g_effectSurfaceRealizingCell) +
          g_ctx->manifest->areaAnimations.vidCellPalette) {
    core::area_lighting::Palette nativePalette{};
    if(core::safe_read(realizedOutput,nativePalette)) {
      const auto alpha=core::effect_native_underlay::uniform_opacity(nativePalette);
      g_effectSurfaceOpacityValid=alpha.has_value();
      g_effectSurfaceNativeOpacity=alpha.value_or(255);
    }
    std::array<char,8> ref{};
    const bool paletteRefRead=read_registered_effect_resref(g_effectSurfaceRealizingCell,ref);
    if (paletteRefRead && core::effect_indexed_palette::enabled(ref)) {
      area_animation_x4::NativePixelEncoding encoding{};
      if (core::safe_read(g_areaAnimationTextureApi.nativePixelEncoding,encoding) &&
          encoding.type==game::gl::UNSIGNED_INT_8_8_8_8_REV &&
          (encoding.externalFormat==game::gl::BGRA || encoding.externalFormat==game::gl::RGBA)) {
        core::area_lighting::Palette realized{};
        if(core::safe_read(realizedOutput,realized))
          g_effectSurfaceIndexedPalette=core::effect_indexed_palette::derive(
              realized,encoding.externalFormat==game::gl::BGRA,
              core::effect_indexed_palette::source_kind(ref));
          if (ref==core::effect_indexed_palette::bloodRef && g_effectSurfaceIndexedPalette.valid) {
            // Only 185 source indices are material. Unused carrier entries
            // cannot invalidate the opacity of an otherwise valid fragment.
            g_effectSurfaceOpacityValid=true;
            g_effectSurfaceNativeOpacity=g_effectSurfaceIndexedPalette.opacity;
          }
      }
    }
    if (paletteRefRead && ref == std::array<char,8>{'S','P','S','M','P','U','F','F'}) {
      core::area_lighting::Palette realized{};
      area_animation_x4::NativePixelEncoding encoding{};
      if (core::safe_read(realizedOutput,realized) &&
          core::safe_read(g_areaAnimationTextureApi.nativePixelEncoding,encoding) &&
          encoding.type == game::gl::UNSIGNED_INT_8_8_8_8_REV &&
          (encoding.externalFormat == game::gl::BGRA || encoding.externalFormat == game::gl::RGBA)) {
        g_effectSurfacePalette = core::effect_smoke_palette::derive(realized,
            encoding.externalFormat == game::gl::BGRA);
        g_effectSurfacePaletteOpacity = realized[22]>>24;
      }
    }
  }
  if (areaOwner && areaSourceRead && g_areaLightingScope == areaScope &&
      realizedOutput == g_areaAnimationTextureApi.realizedPalette) {
    core::area_lighting::Palette realized{};
    area_animation_x4::NativePixelEncoding encoding{};
    if (core::safe_read(realizedOutput, realized) &&
        core::safe_read(g_areaAnimationTextureApi.nativePixelEncoding, encoding) &&
        encoding.type == game::gl::UNSIGNED_INT_8_8_8_8_REV &&
        (encoding.externalFormat == game::gl::BGRA || encoding.externalFormat == game::gl::RGBA)) {
      areaScope->transfer = core::area_lighting::derive(areaSource, realized,
          encoding.externalFormat == game::gl::BGRA);
      if (core::area_lighting::customize_tree_night(areaScope->transfer,
                                                  areaScope->resref, areaScope->nightScene)) {
        thread_local std::set<std::array<char, 8>> loggedNightCorrections;
        if (loggedNightCorrections.insert(areaScope->resref).second) {
          LOG_INFO("AREA_TREE_NIGHT_COLOR resref={} gainsRGB=0.60,0.55,0.85 "
                   "fingerprint={:016X}; live night WED, native lighting retained, alpha preserved",
                   std::string(areaScope->resref.begin(), areaScope->resref.end()),
                   areaScope->transfer.fingerprint);
        }
      }
      if (areaScope->transfer.valid) {
        thread_local std::set<std::array<char, 8>> logged;
        if (logged.insert(areaScope->resref).second) {
          LOG_INFO("AREA_NATIVE_LIGHTING resref={} paletteOwner={:X} fingerprint={:016X} "
                   "midRGB={},{},{} flags={:X}; owner palette transfer, alpha preserved",
              std::string(areaScope->resref.begin(), areaScope->resref.end()),
              reinterpret_cast<std::uintptr_t>(paletteThis), areaScope->transfer.fingerprint,
              areaScope->transfer.rgb[0][128], areaScope->transfer.rgb[1][128],
              areaScope->transfer.rgb[2][128], flags);
        }
      }
    }
  }
  trace_paperdoll_palette(paletteThis, realizedOutput, caller, flags, transparency);
  // Capture only a Realize belonging to the current supported paperdoll Render scope.
  // Foreign palettes cannot replace this snapshot; common draw checks it again.
  auto* ui = g_itemIconScope;
  if (ui && ui->paperdollHDOwned && g_ctx && g_ctx->manifest &&
      paletteThis == static_cast<std::byte*>(ui->cell) + g_ctx->manifest->areaAnimations.vidCellPalette) {
    ui->paperdollPaletteValid = false;
    game::CVidPalette native{};
    creature_sprite_x2::NativePixelEncoding encoding{};
    const auto* bytes = static_cast<const std::byte*>(ui->cell);
    const auto& runtime = g_ctx->manifest->itemIcons;
    ui->paperdollPaletteValid = realizedOutput == g_creatureSpriteTextureApi.realizedPalette &&
        core::safe_read(paletteThis, native) && native.m_nType == 1 && native.m_nEntries == 256 &&
        core::safe_read(g_creatureSpriteTextureApi.nativePixelEncoding, encoding) &&
        encoding.externalFormat == game::gl::BGRA && encoding.type == game::gl::UNSIGNED_INT_8_8_8_8_REV &&
        core::safe_read(realizedOutput, ui->paperdollPalette) &&
        core::safe_read(bytes + runtime.vidCellCurrentSequence, ui->paperdollSequence) &&
        core::safe_read(bytes + runtime.vidCellCurrentFrame, ui->paperdollSlot);
  }

  if (!ownerCandidate || g_creatureSpriteScope != scope || scope->generation != generation ||
      ownerLayer >= scope->layerCount ||
      scope->layers[ownerLayer].paletteOwner != paletteThis) {
    return;
  }
  creature_sprite_x2::PaletteSnapshot captured{};
  if (!creature_sprite_x2::capture_palette_snapshot(realizedOutput, g_creatureSpriteTextureApi,
                                                     captured)) {
    if (scope->layeredComposition) {
      scope->compositionIncomplete = true;
    }
    return;
  }
  auto& layer = scope->layers[ownerLayer];
  if (scope->layeredComposition) {
    ResolvedCreatureSpriteFrame current{};
    if (scope->compositionCount >= scope->composition.size() ||
        !read_registered_creature_cell(scope->animationId, layer.cell,
                                       creature_sprite_owner_label(scope->owner), current,
                                       scope->slowPosePhase)) {
      scope->compositionIncomplete = true;
      return;
    }
    if (scope->slowPosePhase.value_or(false)) {
      scope->compositionCells[scope->compositionCount] = layer.cell;
    }
    scope->composition[scope->compositionCount++] = {
        .frame = current.handle,
        .palette = captured,
    };
    trace_q3m_p3_palette(*scope, ownerLayer, current, captured, flags, transparency);
    layer.captureValid = true;
    return;
  }
  layer.palette = captured;
  layer.capturedOwner = paletteThis;
  layer.capturedGeneration = generation;
  layer.captureValid = true;
  scope->pendingLayer = ownerLayer;
}

static int detour_item_vid_cell_render(void* cell, std::uintptr_t arg2,
                                       std::uintptr_t arg3, std::uintptr_t arg4,
                                       std::uintptr_t arg5, std::uintptr_t arg6,
                                       std::uintptr_t arg7, std::uintptr_t arg8,
                                       std::uintptr_t arg9) {
  const auto original = g_itemVidCellRenderHook.original();
  const auto caller = reinterpret_cast<std::uintptr_t>(_ReturnAddress());
  const item_description_x4::CellScope descriptionScope(cell, caller);
  trace_mdr1_native_cell(cell, caller, false);
  const bool spriteRoutingOwned =
      g_spriteShaderScopeActive && caller == g_groundItemVidCellRenderReturn;
  const bool paperdollProbeOwned = paperdoll_probe_cell(cell);
  if ((!g_itemIconHooksEnabled && !spriteRoutingOwned && !paperdollProbeOwned) || !cell) {
    return original(cell, arg2, arg3, arg4, arg5, arg6, arg7, arg8, arg9);
  }
  ItemIconScope scope{.cell = cell, .spriteRoutingOwned = spriteRoutingOwned,
                      .paperdollProbeOwned = paperdollProbeOwned && g_paperdollProbeReady,
                      .paperdollHDOwned = paperdollProbeOwned && g_paperdollHDReady};
  auto* previousScope = g_itemIconScope;
  g_itemIconScope = &scope;
  const int result = original(cell, arg2, arg3, arg4, arg5, arg6, arg7, arg8, arg9);
  g_itemIconScope = previousScope;
  return result;
}

bool bind_paperdoll_draw(const ItemIconScope& scope, int x, int y, int width, int height,
                         const void* sourceRect, const void* renderRect, const void* clipRect,
                         std::uint32_t flags, int& previousTexture) noexcept {
  try {
    std::array<std::int32_t, 4> source{}, render{}, clip{};
    core::palette_fraction::Palette palette{};
    creature_sprite_x2::NativePixelEncoding encoding{};
    const auto* bytes = static_cast<const std::byte*>(scope.cell);
    const auto& runtime = g_ctx->manifest->itemIcons;
    std::array<char,8> resref{};
    paperdoll_q3m::ResourceId body{};
    if (!core::safe_read(bytes + runtime.vidCellResref,resref) ||
        !paperdoll_q3m::resource_for_resref(resref,body)) return false;
    std::int16_t sequence{-1}, slot{-1};
    const bool read = core::safe_read(sourceRect, source) && core::safe_read(renderRect, render) &&
        core::safe_read(clipRect, clip) && core::safe_read(g_creatureSpriteTextureApi.realizedPalette, palette) &&
        core::safe_read(g_creatureSpriteTextureApi.nativePixelEncoding, encoding) &&
        core::safe_read(bytes + runtime.vidCellCurrentSequence, sequence) &&
        core::safe_read(bytes + runtime.vidCellCurrentFrame, slot);
    const bool lower = slot >= 2;
    const auto* expected=paperdoll_q3m::native_geometry(body,slot);
    const bool geometry = read && expected && sequence == 0 && slot >= 0 && slot <= 3 &&
        width == expected->width && height == expected->height &&
        source == std::array<std::int32_t,4>{0,0,width,height} && render == clip &&
        std::int64_t(render[2])-render[0] == 128 && std::int64_t(render[3])-render[1] == 160 &&
        std::int64_t(x)-render[0] == -expected->centerX &&
        std::int64_t(y)-render[1] == -expected->centerY + (lower ? 80 : 0);
    const bool paletteMatches = scope.paperdollPaletteValid && read &&
        sequence == scope.paperdollSequence && slot == scope.paperdollSlot &&
        std::equal(palette.begin()+1, palette.end(), scope.paperdollPalette.begin()+1) &&
        encoding.externalFormat == game::gl::BGRA && encoding.type == game::gl::UNSIGNED_INT_8_8_8_8_REV;
    const bool contract = geometry && paletteMatches && paperdoll_probe_cell(scope.cell) &&
        flags == 0x4005 && g_nativeShaderTone == static_cast<int>(game::ShaderTone::Bitmap);
    std::uint32_t pixelCrc{}; bool uploaded{};
    const bool bound = contract && paperdoll_q3m::bind(sequence, slot, width, height, palette,
                                                     g_paperdollTextureApi, previousTexture, pixelCrc, uploaded, body);
    const auto paletteCrc = static_cast<std::uint32_t>(crc32(0,
        reinterpret_cast<const Bytef*>(palette.data()), static_cast<uInt>(sizeof(palette))));
    // Small independent proof even when the optional native probe saturates.
    // Logging cannot turn a successful binding into an unrestored fallback.
    try {
    thread_local std::array<std::set<std::array<std::uint64_t,5>>,paperdoll_q3m::kScope.size()> seenByBody;
    auto& seen=seenByBody[static_cast<std::size_t>(body)];
    const std::array<std::uint64_t,5> key{paletteCrc, static_cast<std::uint16_t>(slot),
        static_cast<std::uint64_t>(bound), static_cast<std::uint64_t>(contract), static_cast<std::uint64_t>(body)};
    if (seen.size()<64 && seen.insert(key).second) {
      std::ostringstream colors; colors << std::hex << std::setfill('0');
      if (read) for (const auto color : palette) colors << std::setw(8) << color;
      LOG_INFO("P7_Q3M_DRAW resref={} sequence={} slot={} logical={}x{} geometry={} "
          "paletteMatches={} contract={} bound={} uploaded={} uiSampler=Nearest nativeTone={} "
          "paletteCrc32={:08X} pixelCrc32={:08X} colors={}", std::string(resref.begin(),resref.end()), sequence, slot, width, height,
          geometry, paletteMatches, contract, bound, uploaded, g_nativeShaderTone, paletteCrc, pixelCrc, colors.str());
      if (seen.size()==64) LOG_INFO("P7_Q3M_DRAW limit=64 reached");
    }
    } catch (...) { /* Binding/restoration remains valid without diagnostics. */ }
    return bound;
  } catch (...) {return false;}
}

static void detour_item_vid_cell_common_render_texture(
    int x, int y, void* sourceRect, std::uint64_t logicalSize, void* renderRect,
    void* clipRect, std::uint32_t flags) {
  const auto original = g_itemVidCellCommonRenderTextureHook.original();
  const int logicalWidth = static_cast<std::int32_t>(logicalSize & 0xFFFFFFFFull);
  const int logicalHeight = static_cast<std::int32_t>(logicalSize >> 32u);
  int previousTextureId = 0;
  bool replacementBound = false;
  const auto* scope = g_itemIconScope;
  if (scope && scope->paperdollProbeOwned) {
    trace_paperdoll_draw(scope->cell, reinterpret_cast<std::uintptr_t>(_ReturnAddress()),
                         x, y, logicalWidth, logicalHeight, sourceRect, renderRect, clipRect, flags);
  }
  if (scope && scope->paperdollHDOwned && g_paperdollHDReady && g_ctx && g_ctx->manifest) {
    replacementBound = bind_paperdoll_draw(*scope, x, y, logicalWidth, logicalHeight,
        sourceRect, renderRect, clipRect, flags, previousTextureId);
  } else if (g_itemIconHooksEnabled && scope && scope->cell && g_ctx && g_ctx->manifest) {
    const auto& runtime = g_ctx->manifest->itemIcons;
    const auto* cellBytes = static_cast<const std::byte*>(scope->cell);
    std::array<char, 8> resref{};
    std::int16_t currentFrame = -1;
    std::int16_t currentSequence = -1;
    std::int32_t playbackMode = 0;
    item_icon_x2::FrameHandle handle{};
    replacementBound =
        core::safe_read(cellBytes + runtime.vidCellResref, resref) &&
        core::safe_read(cellBytes + runtime.vidCellCurrentFrame, currentFrame) &&
        core::safe_read(cellBytes + runtime.vidCellCurrentSequence, currentSequence) &&
        core::safe_read(cellBytes + runtime.vidCellPlaybackMode, playbackMode) &&
        item_icon_x2::resolve_frame(resref, currentSequence, currentFrame, playbackMode,
                                    logicalWidth, logicalHeight, handle) &&
        item_icon_x2::bind_frame_texture(handle, logicalWidth, logicalHeight,
                                         g_itemIconTextureApi, previousTextureId);
  }

  auto owner = shader_suite::SpriteScopeOwner::None;
  bool hdOwned = false;
  const char* ownerName = "none";
  if (g_spriteShaderScopeActive && g_creatureSpriteScope &&
      g_creatureSpriteScope->owner != CreatureSpriteOwner::None) {
    owner = shader_suite::SpriteScopeOwner::Creature;
    ownerName = "creature";
    std::uint32_t textureState = 0;
    if (g_creatureSpriteTextureApi.glTextureState &&
        core::safe_read(g_creatureSpriteTextureApi.glTextureState, textureState)) {
      const auto textureId = static_cast<unsigned>((textureState >> 21u) & 0x1FFu);
      const auto registryState = creature_sprite_filter::registry().state();
      std::uint32_t glName = 0;
      constexpr std::size_t kTextureDescriptorStride = 0x28;
      const bool descriptorReadable =
          textureId != 0 && g_creatureSpriteTextureApi.glTextureTable &&
          core::safe_read(g_creatureSpriteTextureApi.glTextureTable +
                              static_cast<std::size_t>(textureId) *
                                  kTextureDescriptorStride,
                          glName);
      hdOwned = registryState.contextIdentity != 0 && descriptorReadable &&
                glName != 0 &&
                creature_sprite_filter::registry()
                    .find(registryState.contextIdentity, glName)
                    .has_value();
    }
  } else if (g_spriteShaderScopeActive && scope && scope->spriteRoutingOwned) {
    owner = shader_suite::SpriteScopeOwner::GroundItem;
    ownerName = "ground-item";
  }
  const int nativeTone = g_nativeShaderTone;
  const bool textureRegistryReliable =
      !creature_sprite_filter::registry().state().capacityExceeded;
  if (owner != shader_suite::SpriteScopeOwner::None) {
    try {
      install_shader_probes_once();
    } catch (...) {
      // Contract readiness below keeps the route neutral.
    }
  }
  const bool fpSpriteContractReady =
      owner != shader_suite::SpriteScopeOwner::None &&
      textureRegistryReliable &&
      probe::sprite_scope_program_ready(
          static_cast<int>(game::ShaderTone::Sprite));
  const bool routeFpSprite =
      g_ctx && shader_suite::should_route_x1_to_fp_sprite(
                   g_ctx->cfg.shaderSuiteEnabled, g_ctx->cfg.fpSpriteShaderProfile,
                   owner, hdOwned, replacementBound, nativeTone,
                   fpSpriteContractReady);
  if (routeFpSprite) {
    g_drawColorToneHook.original()(static_cast<int>(game::ShaderTone::Sprite));
    ++g_forcedFpSpriteQueueDepth;
    if (g_ctx->cfg.enablePerformanceLogging) {
      static std::atomic<std::uint32_t> routedLogs{0};
      const auto logIndex = routedLogs.fetch_add(1, std::memory_order_relaxed);
      if (logIndex < 64) {
        LOG_INFO(
            "D7 x1 sprite route: owner={}, shader=fpSprite, slot=5, "
            "nativeTone={}, logical={}x{}, flags=0x{:X}, hdOwned={}, "
            "replacementBound={}, sample={}/64",
            ownerName, nativeTone, logicalWidth, logicalHeight, flags,
            hdOwned, replacementBound, logIndex + 1);
      }
    }
  }
  original(x, y, sourceRect, logicalSize, renderRect, clipRect, flags);
  if (routeFpSprite) {
    --g_forcedFpSpriteQueueDepth;
    g_drawColorToneHook.original()(nativeTone);
    g_nativeShaderTone = nativeTone;
  }
  if (replacementBound) {
    if (scope && scope->paperdollHDOwned) {
      g_paperdollTextureApi.engine.DrawBindTexture(previousTextureId);
    } else {
      item_icon_x2::restore_texture(g_itemIconTextureApi, previousTextureId);
    }
  }
}

static void detour_vid_cell_render_texture(int x, int y, void* sourceRect,
                                           std::uint64_t logicalSize, void* clipRect,
                                           std::uint32_t flags) {
  const auto original = g_vidCellRenderTextureHook.original();
  if (auto* ground = g_groundFinalDraw) {
    ground->finalDrawObserved = true;
    const int width = static_cast<std::int32_t>(logicalSize & 0xFFFFFFFFull);
    const int height = static_cast<std::int32_t>(logicalSize >> 32u);
    int previous = 0;
    const char* failure = nullptr;
    const bool bound = ground_icon_x2::bind(
        std::span(ground->layers).first(ground->count), width, height, ground->mask,
        g_groundIconTextureApi, previous, failure);
    original(x, y, sourceRect, logicalSize, clipRect, flags);
    log_ground_result(*ground, bound ? "HD" : "vanilla", failure, x, y, width, height);
    if (bound) {
      item_icon_x2::restore_texture(g_groundIconTextureApi, previous);
      static std::atomic<bool> logged[2]{};
      const auto highlighted = ground->layers[0].highlighted;
      if (!logged[highlighted].exchange(true))
        LOG_INFO("Ground icon x2 bound: logical={}x{}, layers={}, highlighted={}, sampler=nearest",
                 width, height, ground->count, highlighted);
    }
    return;
  }
  if (auto* ground = g_groundTraceFinalDraw) {
    ground->finalDrawObserved = true;
    log_ground_result(*ground, "vanilla", ground->nativeReason, x, y,
        static_cast<std::int32_t>(logicalSize & 0xFFFFFFFFull),
        static_cast<std::int32_t>(logicalSize >> 32u));
  }
  if (g_ctx && g_ctx->cfg.creature_sprite_upscale_enabled()) {
    try {
      install_shader_probes_once();
    } catch (...) {
      // Routing remains neutral when the optional GL probes are unavailable.
    }
  }
  enum class ReplacementKind : std::uint8_t {
    None,
    CreatureSprite,
    EffectAnimation,
    AreaRegistry,
    AM0205E,
  };
  const int logicalWidth = static_cast<std::int32_t>(logicalSize & 0xFFFFFFFFull);
  const int logicalHeight = static_cast<std::int32_t>(logicalSize >> 32u);
  int previousTextureId = 0;
  int transientCreatureTextureId = 0;
  int transientOcclusionTextureId = 0;
  area_animation_x4::FrameHandle areaAnimationDrawFrame{};
  effect_animation_x4::FrameHandle effectAnimationDrawFrame{};
  ResolvedEffectAnimationFrame resolvedEffectAnimationFrame{};
  auto effectDrawOutcome = effect_animation_x4::DrawOutcome::GpuRejected;
  ReplacementKind replacement = ReplacementKind::None;
  auto* creatureScope = g_creatureSpriteScope;
  std::optional<MultipartQuadSampling> multipartSampling;
  std::vector<std::uint8_t> multipartVisibilityTransfer;
  std::optional<bool> multipartTransferReady;
  bool multipartVisibilityChanged = false;
  if (creatureScope && creatureScope->traceMultipartFx) {
    trace_multipart_fx("RenderTexture", flags, x, y, sourceRect, clipRect, creatureScope->pendingLayer);
  }
  if (g_creatureSpriteHooksEnabled && creatureScope) {
    const auto mode = creature_sprite_filter::registry().effective_mode(
        creatureScope->animationId, static_cast<int>(creature_sprite_x2::loaded_scale()));
    const bool multipart = is_multipart_sprite(*creatureScope) && creatureScope->layerCount != 0;
    const bool shaderUnavailable = (mode == core::CreatureSpriteFilterMode::Box ||
        mode == core::CreatureSpriteFilterMode::Mipmaps) &&
        !probe::creature_minification_program_ready(g_nativeShaderTone);
    if (shaderUnavailable && !multipart) {
      original(x, y, sourceRect, logicalSize, clipRect, flags);
      return;
    }
    // The native shader can still draw straight RGBA HD textures. When its
    // minification contract is unavailable, cache a plain NEAREST backing
    // instead of suppressing the entire creature; MIPMAPS must not expose
    // its premultiplied backing to a native shader.
    const bool nativeNearestFallback = shaderUnavailable && multipart;
    if (nativeNearestFallback) {
      trace_multipart_fx("shader minification unavailable; keeping HD NEAREST",
                         flags, x, y, sourceRect, clipRect, creatureScope->pendingLayer);
    }
    // A creature scope owns this dispatch even when it fails closed. Never fall
    // through to an unrelated area-animation substitution during creature rendering.
    if (creatureScope->layeredComposition) {
      // MSAH's equipment extends the body bounds, especially during attacks.
      // Every active native layer must have its own captured palette/frame.
      const bool allMonsterLayersCaptured =
          creatureScope->owner != CreatureSpriteOwner::Monster ||
          std::all_of(creatureScope->layers.begin(),
                      creatureScope->layers.begin() + creatureScope->layerCount,
                      [](const CreatureSpriteLayer& layer) { return layer.captureValid; });
      if (!creatureScope->compositeReplacementDone &&
          !creatureScope->compositionIncomplete &&
          allMonsterLayersCaptured &&
          creatureScope->compositionCount > 0) {
        const auto layers = std::span(creatureScope->composition.data(), creatureScope->compositionCount);
        const auto bind = [&] {
          return creature_sprite_x2::bind_composite_texture(
              layers.data(), layers.size(), logicalWidth, logicalHeight, g_creatureSpriteTextureApi,
              previousTextureId, transientCreatureTextureId);
        };
        const bool slowMidpoint = creatureScope->slowPosePhase.value_or(false);
        bool bound = (!slowMidpoint || std::all_of(layers.begin(), layers.end(), [](const auto& layer) {
          return creature_sprite_x2::frame_is_interpolated(layer.frame);
        })) && bind();
        if (slowMidpoint && !bound) {
          // A removed or geometrically incompatible midpoint must fall back
          // for the whole character, including weapons and offhand layers.
          bool complete = true;
          for (std::size_t index = 0; index < layers.size(); ++index) {
            ResolvedCreatureSpriteFrame native{};
            if (!read_registered_creature_cell(creatureScope->animationId,
                    creatureScope->compositionCells[index], "CGameAnimationTypeCharacter", native, false)) {
              complete = false;
              break;
            }
            layers[index].frame = native.handle;
          }
          bound = complete && bind();
        }
        if (bound) {
          creatureScope->compositeReplacementDone = true;
          ++creatureScope->replacements;
          replacement = ReplacementKind::CreatureSprite;
        }
      }
    } else {
      if (creatureScope->owner == CreatureSpriteOwner::MonsterMulti) {
        ++creatureScope->submittedNativeDraws;
        const auto observedLayer = creatureScope->nativeDrawLayer;
        creatureScope->nativeDrawLayer = kNoCreatureSpriteLayer;
        if (observedLayer < creatureScope->layerCount) {
          creatureScope->layers[observedLayer].nativeDrawObserved = true;
        } else {
          ++creatureScope->uncorrelatedNativeDraws;
        }
      }
      const auto layerIndex = creatureScope->pendingLayer;
      std::string_view nativeFallbackReason = "no correlated palette";
      if (layerIndex < creatureScope->layerCount) {
        auto& layer = creatureScope->layers[layerIndex];
        // Generic Monster advances its CVidCell between the owner Render entry
        // and the final texture submission. Resolve again at the draw boundary
        // so the selected frame dimensions match RenderTexture exactly.
        ResolvedCreatureSpriteFrame current{};
        if (creatureScope->owner != CreatureSpriteOwner::Character &&
            read_registered_creature_cell(creatureScope->animationId, layer.cell,
                                          creature_sprite_owner_label(creatureScope->owner),
                                          current)) {
          layer.frame = current.handle;
        }
        if (!layer.replacementDone && layer.captureValid &&
            layer.capturedOwner == layer.paletteOwner &&
            layer.capturedGeneration == creatureScope->generation) {
          nativeFallbackReason = "HD frame texture bind failed";
          const auto layout = creatureScope->owner == CreatureSpriteOwner::MonsterMulti
              ? creature_sprite_x2::FrameTextureLayout::Unbordered
              : creature_sprite_x2::FrameTextureLayout::Bordered;
          bool bound = false;
          creature_sprite_x2::MultipartFrames neighbors{};
          if (multipart) {
            for (std::size_t i = 0; i < creatureScope->layerCount; ++i)
              neighbors[i] = creatureScope->layers[i].frame;
          }
          // The same complete pose mask applies even if this part uses the
          // ordinary unpadded texture for WED clipping.
          const auto* interiorShadowFrames = multipart ? &neighbors : nullptr;
          if (multipart && g_multipartTextureQuadReturn &&
              g_multipartTextureQuadHook.original() && !(flags & 0xC000u) && clipRect) {
            // The existing WED mask bridge expects an unpadded backing. Decide
            // before binding so ordinary multipart frames need only one texture.
            bool requiresMask = false;
            if (g_nativeOcclusionBridgeEnabled && g_nativeOcclusionCorrelation &&
                g_nativeOcclusionMaskCapture) {
              multipartTransferReady = g_nativeOcclusionMaskCapture->build_transfer(
                  logicalWidth, logicalHeight, multipartVisibilityTransfer, multipartVisibilityChanged);
              requiresMask = (*multipartTransferReady && multipartVisibilityChanged) ||
                  (!*multipartTransferReady && g_nativeOcclusionMaskCapture->successful_call_count() > 0);
            }
            std::array<std::int32_t, 4> source{};
            if (!requiresMask && core::safe_read(sourceRect, source) &&
                source == std::array<std::int32_t, 4>{0, 0, logicalWidth, logicalHeight}) {
              int inset = 0;
              bound = creature_sprite_x2::bind_frame_texture(layer.frame, logicalWidth, logicalHeight,
                  layer.palette, g_creatureSpriteTextureApi, previousTextureId, layout, &neighbors, &inset,
                  nativeNearestFallback, interiorShadowFrames);
              if (bound) {
                multipartSampling.emplace(MultipartQuadSampling{inset});
                ++creatureScope->multipartGutterDraws;
                trace_multipart_fx("native part with neighbor gutters", flags, x, y,
                                sourceRect, clipRect, layerIndex);
                static std::array<std::atomic<bool>, 65'536> logged{};
                if (!logged[creatureScope->animationId].exchange(true, std::memory_order_relaxed)) {
                  LOG_INFO("MPFIX v16 multipart gutter animation=0x{:04X} owner={} part={} logical={}x{} "
                           "gutter={} clipInset={}", creatureScope->animationId,
                           creature_sprite_owner_label(creatureScope->owner), layerIndex, logicalWidth,
                           logicalHeight, creature_sprite_x2::kMultipartLogicalGutter, inset);
                }
              }
            }
          }
          if (!bound) {
            bound = creature_sprite_x2::bind_frame_texture(layer.frame, logicalWidth, logicalHeight,
                layer.palette, g_creatureSpriteTextureApi, previousTextureId, layout, nullptr, nullptr,
                nativeNearestFallback, interiorShadowFrames);
            if (bound && multipart) {
              trace_multipart_fx("native part HD without gutters", flags, x, y,
                              sourceRect, clipRect, layerIndex);
            }
          }
          if (bound) {
            creatureScope->pendingLayer = kNoCreatureSpriteLayer;
            layer.replacementDone = true;
            ++creatureScope->replacements;
            replacement = ReplacementKind::CreatureSprite;
            if (nativeNearestFallback) {
              ++creatureScope->multipartNearestDraws;
              static std::array<std::atomic<bool>, 65'536> fallbackLogged{};
              if (!fallbackLogged[creatureScope->animationId].exchange(true, std::memory_order_relaxed)) {
                LOG_INFO("MPFIX v16 kept multipart HD animation=0x{:04X} tone={} requested={} fallback=NEAREST",
                         creatureScope->animationId, g_nativeShaderTone,
                         core::creature_sprite_filter_mode_name(mode));
              }
            }
          }
        } else {
          nativeFallbackReason = layer.replacementDone ? "part already submitted" : "palette capture rejected";
        }
      }
      if (multipart && replacement != ReplacementKind::CreatureSprite) {
        ++creatureScope->multipartNativeDraws;
        trace_multipart_fx(nativeFallbackReason, flags, x, y, sourceRect, clipRect, layerIndex);
        static std::array<std::atomic<bool>, 65'536> nativeLogged{};
        if (!nativeLogged[creatureScope->animationId].exchange(true, std::memory_order_relaxed)) {
          LOG_WARN("MPFIX v16 multipart actual native draw animation=0x{:04X} tone={} reason={} flags=0x{:X}",
                   creatureScope->animationId, g_nativeShaderTone, nativeFallbackReason, flags);
        }
      }
      if (creatureScope->owner == CreatureSpriteOwner::MonsterMulti &&
          replacement != ReplacementKind::CreatureSprite) {
        ++creatureScope->unreplacedNativeDraws;
      }
    }
  } else if (g_effectAnimationHooksEnabled && g_effectAnimationRenderDepth > 0 &&
             g_effectAnimationFinalRenderDepth > 0 && g_effectAnimationInstance &&
             g_effectAnimationCell &&
             (!g_effectDrawPlacement || (g_effectDrawPlacement->width<=logicalWidth &&
                                         g_effectDrawPlacement->height<=logicalHeight)) &&
             read_effect_animation_frame(g_effectAnimationCell,
                                         g_effectDrawPlacement ? g_effectDrawPlacement->width : logicalWidth,
                                         g_effectDrawPlacement ? g_effectDrawPlacement->height : logicalHeight,
                                         resolvedEffectAnimationFrame)) {
    select_effect_timeline_frame(g_effectAnimationInstance, read_world_active(),
                                 g_effectDrawPlacement ? g_effectDrawPlacement->width : logicalWidth,
                                 g_effectDrawPlacement ? g_effectDrawPlacement->height : logicalHeight,
                                 resolvedEffectAnimationFrame);
    const auto& timing = resolvedEffectAnimationFrame.timeline;
    const auto phase = resolvedEffectAnimationFrame.timelinePhase >= 0
        ? static_cast<std::uint32_t>(resolvedEffectAnimationFrame.timelinePhase)
        : timing.enabled ? static_cast<std::uint32_t>(
            static_cast<std::uint64_t>(resolvedEffectAnimationFrame.slot) * timing.targetFpsNumerator *
            timing.nativeFpsDenominator / (static_cast<std::uint64_t>(timing.targetFpsDenominator) *
                                         timing.nativeFpsNumerator))
        : static_cast<std::uint32_t>(resolvedEffectAnimationFrame.slot);
    effect_animation_x4::prefetch_window(reinterpret_cast<std::uintptr_t>(g_effectAnimationCell),
        resolvedEffectAnimationFrame.resref, resolvedEffectAnimationFrame.sequence, phase,
        resolvedEffectAnimationFrame.onceProfile, read_world_active() <= 0);
    effectAnimationDrawFrame = resolvedEffectAnimationFrame.handle;
    auto effectApi = g_effectAnimationTextureApi;
    if(g_effectDrawPlacement && core::effect_surface_layout(resolvedEffectAnimationFrame.resref,
        g_effectDrawPlacement->width,g_effectDrawPlacement->height,false)==
        core::EffectSurfaceLayout::CroppedSource) {
      effectApi.cropTop=7;effectApi.cropBottom=7;
    }
    effectApi.paletteTransfer = g_effectDrawPalette;
    effectApi.indexedPaletteTransfer = g_effectDrawIndexedPalette;
    effectApi.paletteOpacity = g_effectDrawPaletteOpacity;
    if (g_effectDrawPlacement) {
      effectApi.canvasWidth=logicalWidth;effectApi.canvasHeight=logicalHeight;
      effectApi.offsetX=g_effectDrawPlacement->x;effectApi.offsetY=g_effectDrawPlacement->y;
      if(g_effectDrawUnderlay) {
        effectApi.nativeUnderlay=*g_effectDrawUnderlay;
        effectApi.nativeOpacity=g_effectDrawNativeOpacity;
      }
    }
    if (effect_animation_x4::bind_frame_texture(effectAnimationDrawFrame,
                                                effectApi, previousTextureId, &effectDrawOutcome)) {
      g_effectAnimationDiagnostics.x4Bound.fetch_add(1, std::memory_order_relaxed);
      log_effect_animation_diagnostic_once(
          resolvedEffectAnimationFrame.resref, kEffectDiagnosticX4Bound, "x4-bound",
          resolvedEffectAnimationFrame.sequence, resolvedEffectAnimationFrame.slot,
          resolvedEffectAnimationFrame.timelinePhase, logicalWidth, logicalHeight);
      if (effectApi.indexedPaletteTransfer) {
        // Bounded proof per actual submitted palette, not just once per BAM.
        thread_local std::array<std::uint64_t,16> seen{};
        const auto fingerprint=effectApi.indexedPaletteTransfer->fingerprint;
        if(std::find(seen.begin(),seen.end(),fingerprint)==seen.end()) {
          const auto empty=std::find(seen.begin(),seen.end(),0);
          if(empty!=seen.end()) {
            *empty=fingerprint;
            LOG_INFO("EFX_PALETTE_BOUND resref={} fingerprint={:016X} opacity={} "
                "sequence={} phase={} backing={} canvas={}x{}; native palette at HD upload",
                effect_animation_resref_name(resolvedEffectAnimationFrame.resref),fingerprint,
                effectApi.indexedPaletteTransfer->opacity,resolvedEffectAnimationFrame.sequence,
                resolvedEffectAnimationFrame.timelinePhase,effectAnimationDrawFrame.frameIndex,
                logicalWidth,logicalHeight);
          }
        }
      }
      replacement = ReplacementKind::EffectAnimation;
    } else {
      g_effectAnimationDiagnostics.bindFallback.fetch_add(1, std::memory_order_relaxed);
      log_effect_animation_diagnostic_once(
          resolvedEffectAnimationFrame.resref, kEffectDiagnosticBindFallback, "bind-fallback",
          resolvedEffectAnimationFrame.sequence, resolvedEffectAnimationFrame.slot,
          resolvedEffectAnimationFrame.timelinePhase, logicalWidth, logicalHeight);
    }
  } else if (g_areaCompositionMode == AreaCompositionMode::Registry &&
             g_areaAnimationRenderDepth > 0) {
    bool resolved = false;
    if (g_areaAnimationResolution.timeline.enabled && g_areaAnimationTimelinePhase >= 0) {
      resolved = area_animation_x4::resolve_timeline_subframe(
          g_areaAnimationResolution, g_areaAnimationSequence,
          static_cast<std::uint32_t>(g_areaAnimationTimelinePhase), logicalWidth,
          logicalHeight, areaAnimationDrawFrame);
    } else {
      resolved = area_animation_x4::resolve_native_subframe(
          g_areaAnimationResolution, g_areaAnimationSequence, g_areaAnimationSlot,
          logicalWidth, logicalHeight, areaAnimationDrawFrame);
    }
    auto areaDrawApi = g_areaAnimationTextureApi;
    areaDrawApi.areaLighting = g_areaLightingScope ? &g_areaLightingScope->transfer : nullptr;
    areaDrawApi.blended = (flags & 0x208u) != 0;
    if (resolved && area_animation_x4::bind_frame_texture(
                        areaAnimationDrawFrame, areaDrawApi, previousTextureId,
                        g_ctx && g_ctx->cfg.enablePerformanceLogging, frame::frame_count())) {
      replacement = ReplacementKind::AreaRegistry;
    }
  } else if (g_areaCompositionMode == AreaCompositionMode::AM0205EPrototype &&
             g_am0205eRenderDepth > 0 && g_am0205eFrameIndex >= 0) {
    if (am0205e_x4::bind_frame_texture(g_am0205eFrameIndex, g_am0205eTextureApi,
                                      previousTextureId)) {
      replacement = ReplacementKind::AM0205E;
    }
  }
  std::optional<core::NativeOcclusionSample> nativeOcclusionSample;
  if (replacement != ReplacementKind::None && g_nativeOcclusionProbeHookEnabled &&
      g_nativeOcclusionCorrelation) {
    auto probeReplacement = core::NativeOcclusionReplacement::AreaRegistry;
    switch (replacement) {
      case ReplacementKind::CreatureSprite:
        probeReplacement = core::NativeOcclusionReplacement::CreatureSprite;
        break;
      case ReplacementKind::AM0205E:
        probeReplacement = core::NativeOcclusionReplacement::AreaPrototype;
        break;
      case ReplacementKind::EffectAnimation:
        probeReplacement = core::NativeOcclusionReplacement::EffectAnimation;
        break;
      case ReplacementKind::AreaRegistry:
      case ReplacementKind::None:
        break;
    }
    nativeOcclusionSample = g_nativeOcclusionCorrelation->correlate_draw({
        .x = x,
        .y = y,
        .logicalWidth = logicalWidth,
        .logicalHeight = logicalHeight,
        .flags = flags,
        .nativeTextureId = previousTextureId,
        .replacement = probeReplacement,
    });
    if (g_nativeOcclusionProbeLoggingEnabled && nativeOcclusionSample) {
      const auto areaGeneration =
          g_requestedAreaTimelineGeneration.load(std::memory_order_acquire);
      if (areaGeneration != g_nativeOcclusionSampleGeneration) {
        g_nativeOcclusionSampleGate.clear();
        g_nativeOcclusionSampleGeneration = areaGeneration;
      }
      if (g_nativeOcclusionSampleGate.accept(*nativeOcclusionSample)) {
        log_native_occlusion_sample(*nativeOcclusionSample);
      }
    }
  }
  const bool legacyBakedAreaOcclusion =
      replacement == ReplacementKind::AreaRegistry &&
      area_animation_x4::has_baked_occurrence_occlusion(areaAnimationDrawFrame);
  if (g_nativeOcclusionBridgeEnabled && nativeOcclusionSample &&
      replacement != ReplacementKind::AM0205E && !legacyBakedAreaOcclusion &&
      g_nativeOcclusionMaskCapture) {
    std::vector<std::uint8_t> visibilityTransfer;
    bool changed = multipartVisibilityChanged;
    bool transferReady = false;
    if (multipartTransferReady.has_value()) {
      visibilityTransfer = std::move(multipartVisibilityTransfer);
      transferReady = *multipartTransferReady;
    } else {
      transferReady = g_nativeOcclusionMaskCapture->build_transfer(
          logicalWidth, logicalHeight, visibilityTransfer, changed);
    }
    bool maskBound = false;
    if (transferReady && changed) {
      const int replacementTextureId =
          current_engine_texture_id(g_nativeOcclusionTextureApi);
      const auto smoothingWed = g_ctx ? g_ctx->wed.load(std::memory_order_acquire) : nullptr;
      const auto smoothingArea = smoothingWed ? smoothingWed->areaResrefView() : std::string_view{};
      const auto* creatureMaskCapture = replacement == ReplacementKind::CreatureSprite
          ? g_nativeOcclusionMaskCapture : nullptr;
      const auto planarMaskIndex = core::planar_sphinct_mask_index(
          *nativeOcclusionSample, smoothingArea, logicalWidth, logicalHeight);
      maskBound = native_occlusion_bridge::bind_masked_texture(
          visibilityTransfer, logicalWidth, logicalHeight, replacementTextureId,
          g_nativeOcclusionTextureApi, transientOcclusionTextureId,
          replacement == ReplacementKind::AreaRegistry &&
              core::area_occlusion_smoothing_enabled(*nativeOcclusionSample,
                  smoothingWed ? smoothingWed->areaResrefView() : std::string_view{}),
          nativeOcclusionSample->subjectId == 0x0054434E49485053ull,
          native_occlusion_bridge::planar_sphinct_mask(planarMaskIndex),
          replacement == ReplacementKind::EffectAnimation, creatureMaskCapture,
          replacement == ReplacementKind::AreaRegistry && (flags & 0x208u) != 0);
      if (maskBound && replacement == ReplacementKind::EffectAnimation) {
        log_effect_animation_diagnostic_once(
            resolvedEffectAnimationFrame.resref, kEffectDiagnosticOcclusionBound,
            "native-occlusion-bound", resolvedEffectAnimationFrame.sequence,
            resolvedEffectAnimationFrame.slot, resolvedEffectAnimationFrame.timelinePhase,
            logicalWidth, logicalHeight);
      }
    } else if (g_nativeOcclusionMaskCapture->successful_call_count() > 0 &&
               (g_nativeOcclusionMaskCapture->width() != logicalWidth ||
                g_nativeOcclusionMaskCapture->height() != logicalHeight)) {
      static std::atomic<bool> dimensionMismatchLogged{false};
      if (!dimensionMismatchLogged.exchange(true, std::memory_order_relaxed)) {
        LOG_WARN(
            "Native occlusion phase1 bridge skipped: captured FX surface {}x{} "
            "does not match final logical texture {}x{}; xN replacement retained",
            g_nativeOcclusionMaskCapture->width(),
            g_nativeOcclusionMaskCapture->height(), logicalWidth, logicalHeight);
      }
    }
    if (core::native_effect_occlusion_fallback_required(
            nativeOcclusionSample->draw.replacement,
            nativeOcclusionSample->successfulClippingCallCount,
            transferReady, changed, maskBound)) {
      // The engine's original FX texture already contains the native WED cut.
      // An unavailable/incompatible transfer must never expose unclipped light.
      effect_animation_x4::restore_texture(g_effectAnimationTextureApi, previousTextureId);
      effectDrawOutcome = effect_animation_x4::DrawOutcome::MaskRejected;
      replacement = ReplacementKind::None;
      if (effect_animation_x4::mark_diagnostic_stage_once(
              resolvedEffectAnimationFrame.resref, kEffectDiagnosticOcclusionFallback)) {
        if (effect_animation_x4::streaming()) {
          effect_animation_x4::queue_diagnostic(resolvedEffectAnimationFrame.resref,
              kEffectDiagnosticOcclusionFallback, resolvedEffectAnimationFrame.sequence,
              resolvedEffectAnimationFrame.slot, resolvedEffectAnimationFrame.timelinePhase,
              logicalWidth, logicalHeight);
        }
        LOG_WARN("EFX_MASK_FALLBACK resref={} maskReady={} maskChanged={} maskBound={} "
                 "captureValid={} captureCalls={} ownerCalls={} captured={}x{} draw={}x{}; "
                 "clipped native FX retained",
                 effect_animation_resref_name(resolvedEffectAnimationFrame.resref),
                 transferReady, changed, maskBound, g_nativeOcclusionMaskCapture->valid(),
                 g_nativeOcclusionMaskCapture->successful_call_count(),
                 nativeOcclusionSample->successfulClippingCallCount,
                 g_nativeOcclusionMaskCapture->width(), g_nativeOcclusionMaskCapture->height(),
                 logicalWidth, logicalHeight);
      }
    }
  }
  const bool preserveCreatureHdFpDraw =
      replacement == ReplacementKind::CreatureSprite &&
      g_forcedFpSpriteQueueDepth > 0;
  if (preserveCreatureHdFpDraw) {
    g_drawColorToneHook.original()(static_cast<int>(game::ShaderTone::None));
    if (g_ctx && g_ctx->cfg.enablePerformanceLogging) {
      static std::atomic<std::uint32_t> priorityLogs{0};
      const auto logIndex = priorityLogs.fetch_add(1, std::memory_order_relaxed);
      if (logIndex < 32) {
        LOG_INFO(
            "D7 HD priority route: owner=creature, shader=fpDraw, slot=0, "
            "replacement=CreatureSprite, logical={}x{}, sample={}/32",
            logicalWidth, logicalHeight, logIndex + 1);
      }
    }
  }
  int visualX = x;
  int visualY = y;
  if (replacement == ReplacementKind::AreaRegistry && nativeOcclusionSample && g_ctx) {
    const auto wed = g_ctx->wed.load(std::memory_order_acquire);
    visualX = core::bdforcew_visual_draw_x(
        *nativeOcclusionSample, wed ? wed->areaResrefView() : std::string_view{},
        transientOcclusionTextureId > 0, x);
    if (visualX != x && g_ctx->cfg.enablePerformanceLogging) {
      static std::array<std::atomic<bool>, 2> placementLogged{};
      const auto& clip = nativeOcclusionSample->lastClippingCall;
      const std::size_t occurrence = clip.x == 2286 ? 0 : 1;
      if (!placementLogged[occurrence].exchange(true, std::memory_order_relaxed)) {
        LOG_INFO("BDFORCEW visual placement: area=OH8100 world=({}, {}) "
                 "post-WED dx=6 x1, fade=16 x4, drawX={}->{}",
                 clip.x, clip.y, x, visualX);
      }
    }
  }
  const bool traceDraw = g_spimpfrTraceActive && g_effectAnimationFinalRenderDepth > 0;
  std::uint32_t traceTextureState = 0;
  if (traceDraw && g_effectAnimationTextureApi.glTextureState) {
    (void)core::safe_read(g_effectAnimationTextureApi.glTextureState, traceTextureState);
  }
  const auto traceDrawTicks = traceDraw ? frame::clock_ticks() : 0;
  const auto drawColor = g_ctx ? g_ctx->draw.DrawColor : nullptr;
  std::optional<unsigned long> originalColor;
  if (g_circusVeilOpacity < 255 && drawColor) {
    originalColor = drawColor(game::BLACK_COLOR);
    const unsigned blend = flags & 0x208u;
    // The additive FX modes use RGB for the contribution. With SRC_COLOR
    // the contribution is quadratic, so its vertex multiplier is sqrt(fade).
    const unsigned multiplier = blend == 0x208u
        ? static_cast<unsigned>(std::lround(std::sqrt(g_circusVeilOpacity / 255.0) * 255))
        : g_circusVeilOpacity;
    unsigned long color = 0;
    for (unsigned shift : {0u, 8u, 16u, 24u}) {
      auto channel = (*originalColor >> shift) & 0xFFu;
      if (blend || shift == 24u) channel = (channel * multiplier + 127) / 255;
      color |= channel << shift;
    }
    drawColor(color);
  }
  {
    MultipartQuadSamplingOverride samplingOverride(multipartSampling ? &*multipartSampling : nullptr);
    original(visualX, visualY, sourceRect, logicalSize, clipRect, flags);
  }
  if (auto* trace=g_deathFragmentDraw) {
    const bool hd=replacement==ReplacementKind::EffectAnimation &&
        resolvedEffectAnimationFrame.resref==trace->ref;
    if (!trace->drawObserved || !hd) {
      trace->hd=hd;
      if (resolvedEffectAnimationFrame.resref==trace->ref) {
        trace->phase=resolvedEffectAnimationFrame.timelinePhase;
        if (hd) trace->backing=static_cast<int>(effectAnimationDrawFrame.frameIndex);
        switch(effectDrawOutcome) {
          case effect_animation_x4::DrawOutcome::Hd: trace->reason=hd?"HD texture submitted":"HD draw rejected"; break;
          case effect_animation_x4::DrawOutcome::CpuNotReady: trace->reason="CPU frame not ready"; break;
          case effect_animation_x4::DrawOutcome::StorageFailed: trace->reason="storage failed"; break;
          case effect_animation_x4::DrawOutcome::GpuRejected: trace->reason="GPU texture rejected"; break;
          case effect_animation_x4::DrawOutcome::MaskRejected: trace->reason="native mask rejected"; break;
        }
      } else if (trace->registered && g_effectAnimationCell==trace->cell) {
        trace->reason="frame lookup or geometry rejected";
      }
    }
    trace->drawObserved=true;
  }
  if (originalColor) drawColor(*originalColor);
  if (g_pendingChainHeadDraw) g_pendingChainHeadDraw->readyEpoch = frame::frame_count();
  if (g_projectileTraceDraw) {
    const auto& draw = *g_projectileTraceDraw;
    const auto& subject = draw.subject;
    const auto ref = kProjectileTraceResources[static_cast<std::size_t>(subject.resource)];
    const bool chainTrail = ref.starts_with("SPCHLGT");
    const bool traceSegments = chainTrail || ref == "SPSCORCH" || ref == "SPSCORIC";
    auto position = g_projectileTraceDraw->position;
    position.renderX = visualX;
    position.renderY = y;
    position.width = logicalWidth;
    position.height = logicalHeight;
    // Chain trail cells are spawned independently. Group draws by resource so
    // one cast can record every trail anchor in the same presented frame.
    const auto instance = chainTrail ? reinterpret_cast<std::uintptr_t>(ref.data())
                                     : reinterpret_cast<std::uintptr_t>(subject.instance);
    g_projectilePositionTrace.record_position(
        instance,
        g_requestedEffectTimelineGeneration.load(std::memory_order_acquire),
        subject.resource, frame::frame_count(), frame::clock_ticks(), position, traceSegments);
    if (draw.chainId != -1) {
      position.world = {draw.chainNative.x, draw.chainNative.y, draw.chainNative.z};
      position.worldValid = true;
      position.chainFinished = draw.chainFinished;
      const auto chainKey = static_cast<std::uintptr_t>(static_cast<std::uint32_t>(draw.chainId)) + 1;
      g_projectilePositionTrace.record_position(chainKey,
          g_requestedEffectTimelineGeneration.load(std::memory_order_acquire),
          kChainFrontTraceResource, frame::frame_count(), frame::clock_ticks(), position);
    }
  }
  if (resolvedEffectAnimationFrame.resref[0] && g_effectAnimationCell) {
    const auto& ref=resolvedEffectAnimationFrame.resref;
    if (replacement==ReplacementKind::EffectAnimation &&
        (ref==std::array<char,8>{'F','I','R','E','B','A','T','\0'} ||
         ref==std::array<char,8>{'S','P','S','M','P','U','F','F'} ||
         ref==std::array<char,8>{'S','K','L','T','\0'} ||
         ref==std::array<char,8>{'S','P','C','H','R','O','R','B'} ||
         ref==std::array<char,8>{'X','5','8','C','L','S','\0','\0'} ||
         ref==std::array<char,8>{'X','5','8','D','F','O','G','\0'} ||
         ref==std::array<char,8>{'X','5','8','W','F','O','G','\0'} ||
         ref==std::array<char,8>{'X','2','8','W','R','T','H','\0'} ||
         core::effect_indexed_palette::enabled(ref) ||
         ref==std::array<char,8>{'T','R','A','V','E','L','\0','\0'} ||
         ref==std::array<char,8>{'Y','3','1','P','0','7','5','\0'} ||
         ref==std::array<char,8>{'Y','3','1','P','0','7','6','\0'} ||
         ref==std::array<char,8>{'Y','3','1','P','0','7','7','\0'} ||
         ref==std::array<char,8>{'Y','3','1','P','0','7','8','\0'} ||
         ref==std::array<char,8>{'X','5','8','C','L','K','\0','\0'})) {
      // Bounded per resource so the first cloud's many puffs cannot consume
      // the entire trace allowance before the next spell is tested.
      thread_local std::map<std::uint64_t,std::set<std::array<std::uint64_t,2>>> phaseTraces;
      auto& phases=phaseTraces[pack_probe_subject(ref)];
      const std::array<std::uint64_t,2> key{
          static_cast<std::uint64_t>(resolvedEffectAnimationFrame.sequence),
          static_cast<std::uint64_t>(resolvedEffectAnimationFrame.timelinePhase)};
      if (phases.size()<64 && phases.insert(key).second)
        LOG_INFO("EFX_BOUND_PHASE resref={} slot={} phase={} backing={} canvas={}x{} texture={}x{} "
            "source={}x{} offset={},{} targetFPS={}/{} ticks={} frequency={}",
            effect_animation_resref_name(ref),resolvedEffectAnimationFrame.slot,
            resolvedEffectAnimationFrame.timelinePhase,effectAnimationDrawFrame.frameIndex,
            logicalWidth,logicalHeight,logicalWidth*4,logicalHeight*4,
            g_effectDrawPlacement?g_effectDrawPlacement->width:logicalWidth,
            g_effectDrawPlacement?g_effectDrawPlacement->height:logicalHeight,
            g_effectDrawPlacement?g_effectDrawPlacement->x:0,g_effectDrawPlacement?g_effectDrawPlacement->y:0,
            resolvedEffectAnimationFrame.timeline.targetFpsNumerator,
            resolvedEffectAnimationFrame.timeline.targetFpsDenominator,
            frame::clock_ticks(),frame::clock_frequency());
    }
    effect_animation_x4::note_draw(reinterpret_cast<std::uintptr_t>(g_effectAnimationCell),
        resolvedEffectAnimationFrame.handle, resolvedEffectAnimationFrame.slot,
        resolvedEffectAnimationFrame.timelinePhase, frame::frame_count(), frame::clock_ticks(),
        replacement == ReplacementKind::EffectAnimation, transientOcclusionTextureId > 0,
        resolvedEffectAnimationFrame.sequence, resolvedEffectAnimationFrame.onceProfile,
        read_world_active() <= 0, effectDrawOutcome);
  }
  if (traceDraw) {
    const bool hd = replacement == ReplacementKind::EffectAnimation;
    g_spimpfrPresentationTrace.draw(
        reinterpret_cast<std::uintptr_t>(g_effectAnimationInstance),
        g_requestedEffectTimelineGeneration.load(std::memory_order_acquire),
        g_spimpfrTraceSequence, frame::frame_count(), resolvedEffectAnimationFrame.slot,
        resolvedEffectAnimationFrame.timelinePhase,
        hd ? static_cast<int>(effectAnimationDrawFrame.frameIndex) : -1,
        logicalWidth, logicalHeight, static_cast<int>((traceTextureState >> 21u) & 0x1FFu),
        hd, hd && transientOcclusionTextureId > 0, traceDrawTicks);
  }
  if (preserveCreatureHdFpDraw) {
    g_drawColorToneHook.original()(static_cast<int>(game::ShaderTone::Sprite));
  }
  if (transientOcclusionTextureId > 0) {
    native_occlusion_bridge::finish_masked_texture(
        g_nativeOcclusionTextureApi, previousTextureId, transientOcclusionTextureId);
  }
  if (replacement == ReplacementKind::CreatureSprite) {
    if (transientCreatureTextureId > 0) {
      creature_sprite_x2::finish_composite_texture(
          g_creatureSpriteTextureApi, previousTextureId, transientCreatureTextureId);
    } else {
      creature_sprite_x2::restore_texture(g_creatureSpriteTextureApi, previousTextureId);
    }
  } else if (replacement == ReplacementKind::AreaRegistry) {
    area_animation_x4::restore_texture(g_areaAnimationTextureApi, previousTextureId);
  } else if (replacement == ReplacementKind::EffectAnimation) {
    effect_animation_x4::restore_texture(g_effectAnimationTextureApi, previousTextureId);
  } else if (replacement == ReplacementKind::AM0205E) {
    am0205e_x4::restore_texture(g_am0205eTextureApi, previousTextureId);
  }
}

// Swaps the resident area-animation pack to the one owned by the area that just loaded.
// CPU-only by contract: LoadArea may not touch OpenGL, so the outgoing textures are
// parked and reclaimed by the next Seam pass.
static void swap_area_animation_pack(AppContext& ctx, void* infGame) noexcept {
  if (!area_animation_x4::per_area_packs_active() || !ctx.manifest) return;
  const auto* area = area::resolve_active_area(infGame, *ctx.manifest);
  if (!area) {
    LOG_DEBUG("LoadArea: no active area resolved; area-animation pack left untouched");
    return;
  }
  const auto* areaBytes = reinterpret_cast<const std::byte*>(area);
  game::CResRef runtimeAreaResref{};
  if (!core::safe_read(areaBytes + offsetof(game::CGameArea, m_resref), runtimeAreaResref)) {
    LOG_DEBUG("LoadArea: area resref unreadable; area-animation pack left untouched");
    return;
  }
  game::ResrefBuffer areaResref{};
  if (!game::read_runtime_resref(runtimeAreaResref.m_resRef.data(), areaResref)) return;
  (void)area_animation_x4::prepare_for_area(game::resref_view(areaResref),
                                           ctx.cfg.enablePerformanceLogging,
                                           ctx.cfg.enableProgressiveAreaAnimation);
}

// LoadArea hook - reset area-specific state for new area detection
static void* detour_load_area(void* thisPtr, void* pAreaNameString, unsigned char a2,
                              unsigned char a3, unsigned char a4) {
  struct AreaLoadScope {
    AreaLoadScope() { g_nativeAreaLoadDepth.fetch_add(1, std::memory_order_acq_rel); }
    ~AreaLoadScope() { g_nativeAreaLoadDepth.fetch_sub(1, std::memory_order_acq_rel); }
  } loading;
  const auto original = g_loadAreaHook.original();
  if (!g_ctx) {
    return original(thisPtr, pAreaNameString, a2, a3, a4);
  }

  auto& ctx = *g_ctx;
  game::ResrefBuffer previousPerformanceArea{};
  bool hadPreviousPerformanceArea = false;
  if (ctx.cfg.enablePerformanceLogging) {
    const auto previousWed = ctx.wed.load(std::memory_order_acquire);
    if (previousWed) {
      previousPerformanceArea = previousWed->areaResref;
      hadPreviousPerformanceArea = !game::resref_view(previousPerformanceArea).empty();
    }
  }
  LARGE_INTEGER totalStart{};
  const bool measurePerformance =
      ctx.cfg.enablePerformanceLogging && QueryPerformanceCounter(&totalStart);
  try {
    // On the validated BG2EE build, LoadArea's second argument is a narrow
    // CString object. The first pointer is its current string data.
    if (ctx.manifest && ctx.manifest->buildId == "BG2EE 2.7.3.x") {
      const char* name = nullptr;
      std::array<char, 7> areaName{};
      if (core::safe_read(pAreaNameString, name) && name && core::safe_read(name, areaName) &&
          areaName.back() == '\0') {
        for (auto& ch : areaName) {
          if (ch >= 'a' && ch <= 'z') ch = static_cast<char>(ch - 'a' + 'A');
        }
        const auto area = std::string_view(areaName.data(), areaName.size() - 1);
        const auto previousWed = ctx.wed.load(std::memory_order_acquire);
        if (previousWed && !previousWed->areaResrefView().empty() &&
            previousWed->areaResrefView() != area) {
          creature_sprite_x2::cancel_automatic_pose_hints();
        }
        if (!ctx.cfg.creaturePoseMetadataPlan.empty()) {
          creature_sprite_x2::on_pose_metadata_area_request(area == "AR0700");
        }
      }
    }
    area_animation_clock::request_area_generation();
    g_mapRedrawGeneration.fetch_add(1, std::memory_order_acq_rel);
    request_area_timeline_generation();
    request_effect_timeline_generation();
    bridge::reset_area();
    core::advance_readability_cache_epoch();
    LOG_DEBUG("LoadArea called - resetting scale detection for new area");
    ctx.infGame.store(thisPtr, std::memory_order_relaxed);
    // Invalidate any older refresh before clearing its published CPU state.
    area::reset_gpu_area_state();
    ctx.reset_area_state();
    features::request_tile_render_state_reset();
    game::request_texture_configuration_cache_reset();
    g_mapViewBurstTelemetryResetRequested.store(true, std::memory_order_release);
    map_page_prewarm::request_area_reset();
    map_page_prepare::reset();
  } catch (const std::exception& e) {
    LOG_ERROR("LoadArea pre-dispatch failed; continuing with the engine path: {}", e.what());
  } catch (...) {
    LOG_ERROR("LoadArea pre-dispatch failed; continuing with the engine path");
  }

  LARGE_INTEGER engineStart{};
  const bool measureEngine = measurePerformance && QueryPerformanceCounter(&engineStart);
  auto* result = original(thisPtr, pAreaNameString, a2, a3, a4);
  LARGE_INTEGER engineEnd{};
  const bool measuredEngine = measureEngine && QueryPerformanceCounter(&engineEnd);
  try {
    area::refresh_wed_cache(ctx, thisPtr);
    map_page_prepare::observe_area(ctx);
    swap_area_animation_pack(ctx, thisPtr);
    // Seed CPU transform state; the next Seam pass owns the GL upload.
    publish_view_state(true, false);
  } catch (const std::exception& e) {
    LOG_ERROR("LoadArea post-dispatch failed; the feature remains disabled for this area: {}",
              e.what());
    area::reset_gpu_area_state();
  } catch (...) {
    LOG_ERROR("LoadArea post-dispatch failed; the feature remains disabled for this area");
    area::reset_gpu_area_state();
  }
  if (ctx.cfg.enablePerformanceLogging) {
    LARGE_INTEGER totalEnd{};
    LARGE_INTEGER frequency{};
    const bool measuredTotal = measurePerformance && QueryPerformanceCounter(&totalEnd);
    const bool haveFrequency = QueryPerformanceFrequency(&frequency) && frequency.QuadPart > 0;
    const auto engineTicks =
        measuredEngine ? engineEnd.QuadPart - engineStart.QuadPart : -1LL;
    const auto currentWed = ctx.wed.load(std::memory_order_acquire);
    const bool haveCurrentArea =
        currentWed && !currentWed->areaResrefView().empty();
    const bool areaChanged =
        hadPreviousPerformanceArea != haveCurrentArea ||
        (hadPreviousPerformanceArea && haveCurrentArea &&
         game::resref_view(previousPerformanceArea) != currentWed->areaResrefView());
    const bool meaningfulLoad = core::is_meaningful_load_area_call(
        areaChanged, measuredEngine && haveFrequency, engineTicks,
        haveFrequency ? frequency.QuadPart : 0);

    const double ticksToMilliseconds =
        haveFrequency ? 1000.0 / static_cast<double>(frequency.QuadPart) : 0.0;
    const double engineMilliseconds =
        measuredEngine && haveFrequency ? static_cast<double>(engineTicks) * ticksToMilliseconds
                                        : -1.0;
    const double totalMilliseconds =
        measuredTotal && haveFrequency
            ? static_cast<double>(totalEnd.QuadPart - totalStart.QuadPart) * ticksToMilliseconds
            : -1.0;
    const auto currentArea =
        haveCurrentArea ? currentWed->areaResrefView() : std::string_view{"?"};

    if (meaningfulLoad) {
      const auto performanceGeneration =
          ctx.performanceAreaGeneration.fetch_add(1, std::memory_order_relaxed) + 1;
      ctx.performanceNoOpLoadAreaCalls.store(0, std::memory_order_relaxed);
      // LoadArea and its post-dispatch preparation are CPU-only. Reset after
      // classification so a same-area no-op cannot erase the real load window.
      core::reset_gl_texture_telemetry();
      core::reset_pvr_demand_telemetry();
#ifdef IEE_ENABLE_PVR_LIBDEFLATE
      g_pvrInflate.nativeCalls.store(0, std::memory_order_relaxed);
      g_pvrInflate.nativeNs.store(0, std::memory_order_relaxed);
      g_pvrInflate.fastCalls.store(0, std::memory_order_relaxed);
      g_pvrInflate.fastNs.store(0, std::memory_order_relaxed);
#endif
      LOG_INFO("Map telemetry marker: generation={}, area={}, overlays={}, base={}x{}",
               performanceGeneration, currentArea,
               currentWed ? currentWed->overlayCount : 0,
               currentWed ? currentWed->baseWidth : 0,
               currentWed ? currentWed->baseHeight : 0);
      LOG_INFO(
          "Map load telemetry: generation={}, area={}, engineLoad={:.2f}ms, "
          "totalDetour={:.2f}ms",
          performanceGeneration, currentArea, engineMilliseconds, totalMilliseconds);
    } else {
      ctx.performanceNoOpLoadAreaCalls.fetch_add(1, std::memory_order_relaxed);
      LOG_DEBUG("Ignored same-area LoadArea telemetry no-op: area={}, engineLoad={:.3f}ms",
                currentArea, engineMilliseconds);
    }
  }
  return result;
}

// DrawColorTone hook: the engine calls this throughout rendering (tile,
// sprite, font tones — decompile 464958/301145/245924). The Seam tone
// marks the tile pass on ALL map types (the engine's vanilla path and our
// upscale path both route through it), making it the reliable per-frame
// publish point with coherent viewport rects. Publish BEFORE the original:
// the original triggers the fpSEAM bind, which is when the uniform feed
// reads these values.
static void detour_draw_color_tone(int mode) {
  g_nativeShaderTone = mode;
  try {
    if (mode == static_cast<int>(game::ShaderTone::Seam)) {
      if (g_groundOverlayArea && !g_bridgePassViewPublished) {
        publish_bridge_pass_view(g_groundOverlayArea);
        g_bridgePassViewPublished = true;
      }
      publish_view_state();
      // Seam is the world pass, so a GL context is current here. This is where the
      // texture names parked by an area-pack swap are actually returned to the engine.
      if (g_areaCompositionMode == AreaCompositionMode::Registry &&
          area_animation_x4::has_retired_textures()) {
        area_animation_x4::flush_retired_textures(g_areaAnimationTextureApi,
                                                   g_ctx && g_ctx->cfg.enablePerformanceLogging);
      }
    }
  } catch (...) {
    // Rendering must never depend on IEE diagnostics or uniform state.
  }
  g_drawColorToneHook.original()(mode);
}

std::uint64_t performance_nanoseconds(const LARGE_INTEGER& start,
                                      const LARGE_INTEGER& end) noexcept {
  static const std::int64_t frequency = [] {
    LARGE_INTEGER value{};
    return QueryPerformanceFrequency(&value) ? value.QuadPart : 0;
  }();
  if (frequency <= 0 || start.QuadPart <= 0 || end.QuadPart < start.QuadPart) return 0;
  const auto ticks = static_cast<long double>(end.QuadPart - start.QuadPart);
  return static_cast<std::uint64_t>(
      ticks * 1'000'000'000.0L / static_cast<long double>(frequency));
}

constexpr std::size_t kPvrLifecycleCacheEntries = 128;

struct PvrLifecycleCacheSnapshot {
  bool readable{};
  std::uint32_t occupied{};
  std::int32_t resourceIndex{-1};
  std::uint32_t resourceDuplicates{};
  std::uintptr_t head{};
  std::uintptr_t tail{};
  std::uint64_t fingerprint{};
};

PvrLifecycleCacheSnapshot capture_pvr_lifecycle_cache(void* resource) noexcept {
  PvrLifecycleCacheSnapshot snapshot{};
  if (!g_pvrCacheEntries) return snapshot;
  std::array<void*, kPvrLifecycleCacheEntries> entries{};
  if (!core::safe_read(g_pvrCacheEntries, entries)) return snapshot;
  snapshot.readable = true;
  snapshot.fingerprint = 1469598103934665603ull;
  for (std::size_t index = 0; index < entries.size(); ++index) {
    const auto value = reinterpret_cast<std::uintptr_t>(entries[index]);
    snapshot.fingerprint ^= value;
    snapshot.fingerprint *= 1099511628211ull;
    if (!entries[index]) continue;
    if (snapshot.occupied == 0) snapshot.head = value;
    snapshot.tail = value;
    ++snapshot.occupied;
    if (entries[index] == resource) {
      snapshot.resourceIndex = static_cast<std::int32_t>(index);
      ++snapshot.resourceDuplicates;
    }
  }
  return snapshot;
}

game::ResrefBuffer diagnostic_pvr_resref(void* resource) noexcept {
  game::ResrefBuffer resref{};
  game::CResPVR snapshot{};
  if (!resource || !core::safe_read(resource, snapshot) ||
      !game::read_runtime_resref(snapshot.baseclass_0.resref, resref)) {
    resref[0] = '?';
  }
  return resref;
}

std::string_view consume_outcome_diagnostic_name(
    map_page_prewarm::PvrConsumeOutcome outcome) noexcept {
  using map_page_prewarm::PvrConsumeOutcome;
  switch (outcome) {
    case PvrConsumeOutcome::NotReached:
      return "not-reached";
    case PvrConsumeOutcome::Consumed:
      return "consumed";
    case PvrConsumeOutcome::UnexpectedReturnAddress:
      return "unexpected-return-address";
    case PvrConsumeOutcome::ResourceMismatch:
      return "resource-mismatch";
    case PvrConsumeOutcome::SourceMismatch:
      return "source-mismatch";
    case PvrConsumeOutcome::SizeMismatch:
      return "size-mismatch";
    case PvrConsumeOutcome::CrcMismatch:
      return "crc-mismatch";
    case PvrConsumeOutcome::MemoryRejected:
      return "memory-rejected";
    case PvrConsumeOutcome::InternalError:
      return "internal-error";
  }
  return "unknown";
}

class PvrDemandScopeGuard {
 public:
  PvrDemandScopeGuard() noexcept { core::begin_pvr_demand_scope(); }
  ~PvrDemandScopeGuard() {
    if (!finished_) (void)core::end_pvr_demand_scope();
  }

  [[nodiscard]] core::PvrDemandNestedTimings finish() noexcept {
    if (finished_) return {};
    finished_ = true;
    return core::end_pvr_demand_scope();
  }

 private:
  bool finished_{};
};

class PvrConsumeThreadScope {
 public:
  PvrConsumeThreadScope(void* resource,
                        map_page_prewarm::PvrConsumeAttempt* attempt,
                        core::PvrPreloadTrace* trace = nullptr) noexcept
      : previousAttempt_(g_activePvrConsumeAttempt),
        previousResource_(g_activePvrConsumeResource),
        previousTrace_(g_activePvrPreloadTrace), previousDepth_(g_preloadResourceDepth) {
    // Every nested Demand replaces the current scope, even when it has no
    // candidate. It can therefore never consume an outer Demand's page.
    g_activePvrConsumeAttempt = attempt;
    g_activePvrConsumeResource = resource;
    g_activePvrPreloadTrace = trace;
    g_preloadResourceDepth = 0;
  }

  ~PvrConsumeThreadScope() {
    g_activePvrConsumeAttempt = previousAttempt_;
    g_activePvrConsumeResource = previousResource_;
    g_activePvrPreloadTrace = previousTrace_;
    g_preloadResourceDepth = previousDepth_;
  }

 private:
  map_page_prewarm::PvrConsumeAttempt* previousAttempt_{};
  void* previousResource_{};
  core::PvrPreloadTrace* previousTrace_{};
  unsigned previousDepth_{};
};

map_page_prewarm::PvrConsumeOutcome consume_outcome(
    core::PvrConsumeValidationStatus status) noexcept {
  switch (status) {
    case core::PvrConsumeValidationStatus::UnexpectedReturnAddress:
      return map_page_prewarm::PvrConsumeOutcome::UnexpectedReturnAddress;
    case core::PvrConsumeValidationStatus::ResourceMismatch:
    case core::PvrConsumeValidationStatus::InactiveScope:
      return map_page_prewarm::PvrConsumeOutcome::ResourceMismatch;
    case core::PvrConsumeValidationStatus::SourceMismatch:
      return map_page_prewarm::PvrConsumeOutcome::SourceMismatch;
    case core::PvrConsumeValidationStatus::SizeMismatch:
      return map_page_prewarm::PvrConsumeOutcome::SizeMismatch;
    case core::PvrConsumeValidationStatus::CrcMismatch:
      return map_page_prewarm::PvrConsumeOutcome::CrcMismatch;
    case core::PvrConsumeValidationStatus::Ready:
      return map_page_prewarm::PvrConsumeOutcome::NotReached;
  }
  return map_page_prewarm::PvrConsumeOutcome::InternalError;
}

#ifdef IEE_ENABLE_PVR_LIBDEFLATE
static bool try_fast_pvr_uncompress(void* resource, void* destination,
                                    const std::uint32_t* destinationSize,
                                    const void* source, std::uint32_t sourceSize) noexcept {
  constexpr std::uint32_t kPvrHeaderBytes = 52;
  game::CResPVR native{};
  std::uint32_t declared{}, capacity{};
  if (!destination || !destinationSize || !source ||
      sourceSize > core::kShadowMaximumCompressedBytes - sizeof(declared) ||
      !core::safe_read(resource, native) || !native.baseclass_0.pData ||
      native.baseclass_0.nSize != sourceSize + sizeof(declared) ||
      reinterpret_cast<std::uintptr_t>(native.baseclass_0.pData) + sizeof(declared) !=
          reinterpret_cast<std::uintptr_t>(source) ||
      !core::safe_read(native.baseclass_0.pData, declared) || declared < kPvrHeaderBytes ||
      declared > core::kShadowMaximumDecodedBytes ||
      !core::safe_read(destinationSize, capacity) || capacity != declared ||
      !core::is_readable(source, sourceSize) ||
      !core::is_writable_non_executable_memory(destination, capacity)) {
    return false;
  }
  // The manifested call passes separate native allocations for source and destination.
  const auto in = reinterpret_cast<std::uintptr_t>(source);
  const auto out = reinterpret_cast<std::uintptr_t>(destination);
  if (out >= in ? out - in < sourceSize : in - out < capacity) return false;
  return core::try_pvr_libdeflate(source, sourceSize, destination, capacity);
}
#endif

// Global zlib wrapper detour, but substitution is legal only for the one
// manifested CResPVR::Demand callsite and its exact active render-thread scope.
// Every rejected condition delegates to the original embedded zlib wrapper.
static int detour_pvr_uncompress(void* destination, std::uint32_t* destinationSize,
                                 const void* source, std::uint32_t sourceSize) {
  const auto original = g_pvrUncompressHook.original();
  const auto actualReturn = reinterpret_cast<std::uintptr_t>(_ReturnAddress());
  auto* phaseTrace = g_pvrOverlayReadReturn != 0 && actualReturn == g_pvrUncompressExpectedReturn
                         ? g_activePvrPreloadTrace : nullptr;
  const auto nativeInflate = [&] {
    if (!phaseTrace) return original(destination, destinationSize, source, sourceSize);
    const DWORD entryError = GetLastError();
    LARGE_INTEGER start{}, end{};
    const bool timed = QueryPerformanceCounter(&start);
    SetLastError(entryError);
    const int status = original(destination, destinationSize, source, sourceSize);
    const DWORD lastError = GetLastError();
    if (timed && QueryPerformanceCounter(&end))
      phaseTrace->nativeInflateNs += performance_nanoseconds(start, end);
    else phaseTrace->phaseTimersValid = false;
    SetLastError(lastError);
    return status;
  };
  auto* attempt = g_activePvrConsumeAttempt;
  const auto* prepared = attempt
      ? (attempt->borrowedPage ? attempt->borrowedPage : &attempt->page) : nullptr;
  const auto logDecision = [&](std::string_view action, std::string_view reason) {
    if (g_ctx && g_ctx->cfg.enableMapPagePrepare) return;
    try {
      const auto resref = diagnostic_pvr_resref(g_activePvrConsumeResource);
      LOG_INFO(
          "Map page B2c zlib decision: page={}, resource=0x{:X}, action={}, reason={}, "
          "destination=0x{:X}, destinationSizePtr=0x{:X}, source=0x{:X}, sourceBytes={}, "
          "prepared=0x{:X}, preparedBytes={}",
          game::resref_view(resref),
          reinterpret_cast<std::uintptr_t>(g_activePvrConsumeResource), action, reason,
          reinterpret_cast<std::uintptr_t>(destination),
          reinterpret_cast<std::uintptr_t>(destinationSize),
          reinterpret_cast<std::uintptr_t>(source), sourceSize,
          attempt ? reinterpret_cast<std::uintptr_t>(prepared->decoded.data()) : 0,
          attempt ? prepared->decoded.size() : 0);
    } catch (...) {
    }
  };
  const auto fallback = [&](map_page_prewarm::PvrConsumeOutcome outcome) {
    if (attempt && attempt->outcome == map_page_prewarm::PvrConsumeOutcome::NotReached) {
      attempt->outcome = outcome;
    }
    logDecision("original-zlib", consume_outcome_diagnostic_name(outcome));
    return nativeInflate();
  };
  if (!attempt) {
#ifdef IEE_ENABLE_PVR_LIBDEFLATE
    const auto* ctx = g_ctx;
    if (ctx && g_activePvrConsumeResource &&
        actualReturn == g_pvrUncompressExpectedReturn) {
      const DWORD entryLastError = GetLastError();
      LARGE_INTEGER start{}, end{};
      const bool measured = ctx->cfg.enablePerformanceLogging && QueryPerformanceCounter(&start);
      const bool fast = ctx->cfg.enablePvrLibdeflate &&
          try_fast_pvr_uncompress(g_activePvrConsumeResource, destination, destinationSize,
                                  source, sourceSize);
      SetLastError(entryLastError);
      const int status = fast ? Z_OK : original(destination, destinationSize, source, sourceSize);
      const DWORD lastError = GetLastError();
      if (measured && QueryPerformanceCounter(&end)) {
        auto& calls = fast ? g_pvrInflate.fastCalls : g_pvrInflate.nativeCalls;
        auto& elapsed = fast ? g_pvrInflate.fastNs : g_pvrInflate.nativeNs;
        const auto duration = performance_nanoseconds(start, end);
        calls.fetch_add(1, std::memory_order_relaxed);
        elapsed.fetch_add(duration, std::memory_order_relaxed);
        if (phaseTrace) (fast ? phaseTrace->fastInflateNs : phaseTrace->nativeInflateNs) += duration;
      } else if (phaseTrace) phaseTrace->phaseTimersValid = false;
      SetLastError(lastError);
      return status;
    }
#endif
    logDecision("original-zlib", "no-active-claim");
    return nativeInflate();
  }

  try {
    if (attempt->borrowedPage && !map_page_prepare::current(attempt->identity.generation))
      return fallback(map_page_prewarm::PvrConsumeOutcome::ResourceMismatch);
    if (actualReturn != g_pvrUncompressExpectedReturn) {
      return fallback(map_page_prewarm::PvrConsumeOutcome::UnexpectedReturnAddress);
    }
    if (!destination || !destinationSize || !source || !attempt->resource ||
        attempt->resource != g_activePvrConsumeResource ||
        prepared->status != core::PvrzPrepareStatus::Ready ||
        prepared->decoded.empty() ||
        prepared->decoded.size() > core::kShadowMaximumDecodedBytes ||
        prepared->compressedBytes > core::kShadowMaximumCompressedBytes) {
      return fallback(map_page_prewarm::PvrConsumeOutcome::ResourceMismatch);
    }

    game::CResPVR native{};
    std::uint32_t declaredDecodedSize{};
    std::uint32_t destinationCapacity{};
    if (!core::safe_read(attempt->resource, native) || !native.baseclass_0.pData ||
        native.baseclass_0.nSize < 4u ||
        native.baseclass_0.nSize > core::kShadowMaximumCompressedBytes ||
        !core::is_readable(native.baseclass_0.pData, native.baseclass_0.nSize) ||
        !core::safe_read(native.baseclass_0.pData, declaredDecodedSize) ||
        !core::safe_read(destinationSize, destinationCapacity) ||
        !core::is_writable_non_executable_memory(destinationSize,
                                                  sizeof(destinationCapacity)) ||
        !core::is_writable_non_executable_memory(destination,
                                                  prepared->decoded.size())) {
      return fallback(map_page_prewarm::PvrConsumeOutcome::MemoryRejected);
    }

    core::PvrConsumeEvidence evidence{
        .scopeActive = true,
        .expectedReturnAddress = g_pvrUncompressExpectedReturn,
        .actualReturnAddress = actualReturn,
        .expectedResource = reinterpret_cast<std::uintptr_t>(attempt->resource),
        .activeResource = reinterpret_cast<std::uintptr_t>(g_activePvrConsumeResource),
        .nativeData = reinterpret_cast<std::uintptr_t>(native.baseclass_0.pData),
        .source = reinterpret_cast<std::uintptr_t>(source),
        .nativeResourceBytes = native.baseclass_0.nSize,
        .sourceBytes = sourceSize,
        .preparedCompressedBytes = static_cast<std::size_t>(prepared->compressedBytes),
        .declaredDecodedBytes = declaredDecodedSize,
        .destinationCapacity = destinationCapacity,
        .preparedDecodedBytes = prepared->decoded.size(),
        .expectedCompressedCrc32 = prepared->compressedCrc32,
        .actualCompressedCrc32 = prepared->compressedCrc32,
    };
    auto validation = core::validate_pvr_consume(evidence);
    if (validation != core::PvrConsumeValidationStatus::Ready) {
      return fallback(consume_outcome(validation));
    }

    LARGE_INTEGER crcStarted{};
    LARGE_INTEGER crcEnded{};
    const bool crcMeasured = QueryPerformanceCounter(&crcStarted);
    evidence.actualCompressedCrc32 = static_cast<std::uint32_t>(crc32(
        crc32(0L, Z_NULL, 0), reinterpret_cast<const Bytef*>(source), sourceSize));
    if (crcMeasured && QueryPerformanceCounter(&crcEnded)) {
      attempt->crcNanoseconds = performance_nanoseconds(crcStarted, crcEnded);
    }
    validation = core::validate_pvr_consume(evidence);
    if (validation != core::PvrConsumeValidationStatus::Ready) {
      return fallback(consume_outcome(validation));
    }

    // Re-read the native owner after hashing the source. Any concurrent or
    // re-entrant mutation invalidates the attempt before bytes are published.
    game::CResPVR stable{};
    if (!core::safe_read(attempt->resource, stable) ||
        stable.baseclass_0.pData != native.baseclass_0.pData ||
        stable.baseclass_0.nSize != native.baseclass_0.nSize) {
      return fallback(map_page_prewarm::PvrConsumeOutcome::ResourceMismatch);
    }

    if (attempt->borrowedPage && !map_page_prepare::current(attempt->identity.generation))
      return fallback(map_page_prewarm::PvrConsumeOutcome::ResourceMismatch);
    logDecision("prepared-copy", "validated");
    LARGE_INTEGER copyStarted{};
    LARGE_INTEGER copyEnded{};
    const bool copyMeasured = QueryPerformanceCounter(&copyStarted);
    std::memcpy(destination, prepared->decoded.data(), prepared->decoded.size());
    const auto produced = static_cast<std::uint32_t>(prepared->decoded.size());
    std::memcpy(destinationSize, &produced, sizeof(produced));
    if (copyMeasured && QueryPerformanceCounter(&copyEnded)) {
      attempt->copyNanoseconds = performance_nanoseconds(copyStarted, copyEnded);
    }
    attempt->outcome = map_page_prewarm::PvrConsumeOutcome::Consumed;
    return Z_OK;
  } catch (...) {
    return fallback(map_page_prewarm::PvrConsumeOutcome::InternalError);
  }
}

// Phase 3e-B2c observes the exact native CRes::Demand call nested inside the
// correlated CResPVR::Demand. Only statically proven data/size/loaded/texture
// fields and pointer/function boundaries are reported; no guessed count field
// or native return value is read or changed.
static void* detour_res_demand_diagnostic(void* thisPtr) {
  const auto original = g_resDemandDiagnosticHook.original();
  auto* trace = g_activePvrPreloadTrace;
  if (trace && thisPtr && thisPtr == g_activePvrConsumeResource && !g_preloadResourceDepth) {
    const DWORD entryError = GetLastError();
    LARGE_INTEGER start{}, end{};
    const bool timed = QueryPerformanceCounter(&start);
    ++g_preloadResourceDepth;
    SetLastError(entryError);
    void* result = original(thisPtr);
    const DWORD lastError = GetLastError();
    --g_preloadResourceDepth;
    ++trace->resourceCalls;
    if (timed && QueryPerformanceCounter(&end)) trace->resourceNs += performance_nanoseconds(start, end);
    else trace->phaseTimersValid = false;
    SetLastError(lastError);
    return result;
  }
  if (!g_ctx || !g_ctx->cfg.enableMapPageOffframeConsume ||
      !thisPtr || thisPtr != g_activePvrConsumeResource) {
    return original(thisPtr);
  }

  game::CResPVR before{};
  const bool haveBefore = core::safe_read(thisPtr, before);
  const auto resref = diagnostic_pvr_resref(thisPtr);
  const auto* attempt = g_activePvrConsumeAttempt;
  const auto claimOrdinal = attempt ? attempt->claimOrdinal : 0u;
  const auto claimLimit = core::kMapPageConsumeMaximumClaimsPerGeneration;
  const auto lifecycle = map_page_prewarm::lifecycle_snapshot(thisPtr);
  const auto cacheBefore = capture_pvr_lifecycle_cache(thisPtr);
  const auto processBefore = core::capture_process_resource_snapshot();
  try {
    LOG_INFO(
        "Map page B2c CRes::Demand entry: page={}, resource=0x{:X}, activeClaim={}, "
        "claim={}/{}, rawData=0x{:X}, rawSize={}, loaded={}, texture={}, prepared=0x{:X}, "
        "preparedBytes={}, cacheReadable={}, cacheOccupied={}, cacheIndex={}, "
        "cacheDuplicates={}, cacheHead=0x{:X}, cacheTail=0x{:X}, cacheHash=0x{:X}, "
        "queuePending={}, queueInFlight={}, nativeFallbackWaits={}, queueCompleted={}, "
        "queueBytes={}, workingSetBytes={}, "
        "privateBytes={}, handles={}",
        game::resref_view(resref), reinterpret_cast<std::uintptr_t>(thisPtr),
        attempt != nullptr, claimOrdinal, claimLimit,
        haveBefore ? reinterpret_cast<std::uintptr_t>(before.baseclass_0.pData) : 0,
        haveBefore ? before.baseclass_0.nSize : 0u,
        haveBefore && before.baseclass_0.bLoaded,
        haveBefore ? before.texture : 0,
        attempt ? reinterpret_cast<std::uintptr_t>(attempt->page.decoded.data()) : 0,
        attempt ? attempt->page.decoded.size() : 0,
        cacheBefore.readable, cacheBefore.occupied, cacheBefore.resourceIndex,
        cacheBefore.resourceDuplicates, cacheBefore.head, cacheBefore.tail,
        cacheBefore.fingerprint, lifecycle ? lifecycle->pendingPages : 0,
        lifecycle ? lifecycle->inFlightPages : 0,
        lifecycle ? lifecycle->nativeFallbackWaits : 0,
        lifecycle ? lifecycle->completedPages : 0,
        lifecycle ? lifecycle->completedBytes : 0,
        processBefore.memoryAvailable ? processBefore.workingSetBytes : 0,
        processBefore.memoryAvailable ? processBefore.privateBytes : 0,
        processBefore.handlesAvailable ? processBefore.handleCount : 0);
  } catch (...) {
  }

  void* result = original(thisPtr);
  const DWORD lastError = GetLastError();
  game::CResPVR after{};
  const bool haveAfter = core::safe_read(thisPtr, after);
  const auto cacheAfter = capture_pvr_lifecycle_cache(thisPtr);
  const auto processAfter = core::capture_process_resource_snapshot();
  try {
    LOG_INFO(
        "Map page B2c CRes::Demand return: page={}, resource=0x{:X}, activeClaim={}, "
        "claim={}/{}, result={}, lastError={}, rawData=0x{:X}, rawSize={}, loaded={}, "
        "texture={}, cacheReadable={}, cacheOccupied={}, cacheIndex={}, cacheDuplicates={}, "
        "cacheHead=0x{:X}, cacheTail=0x{:X}, cacheHash=0x{:X}, workingSetBytes={}, "
        "privateBytes={}, handles={}, readOperationsDelta={}, readBytesDelta={}",
        game::resref_view(resref), reinterpret_cast<std::uintptr_t>(thisPtr),
        attempt != nullptr, claimOrdinal, claimLimit, result != nullptr, lastError,
        haveAfter ? reinterpret_cast<std::uintptr_t>(after.baseclass_0.pData) : 0,
        haveAfter ? after.baseclass_0.nSize : 0u,
        haveAfter && after.baseclass_0.bLoaded,
        haveAfter ? after.texture : 0,
        cacheAfter.readable, cacheAfter.occupied, cacheAfter.resourceIndex,
        cacheAfter.resourceDuplicates, cacheAfter.head, cacheAfter.tail,
        cacheAfter.fingerprint,
        processAfter.memoryAvailable ? processAfter.workingSetBytes : 0,
        processAfter.memoryAvailable ? processAfter.privateBytes : 0,
        processAfter.handlesAvailable ? processAfter.handleCount : 0,
        processBefore.ioAvailable && processAfter.ioAvailable
            ? core::monotonic_resource_delta(processBefore.readOperations,
                                             processAfter.readOperations)
            : 0,
        processBefore.ioAvailable && processAfter.ioAvailable
            ? core::monotonic_resource_delta(processBefore.readTransferBytes,
                                             processAfter.readTransferBytes)
            : 0);
  } catch (...) {
  }
  SetLastError(lastError);
  return result;
}

static std::uint32_t detour_res_file_read_diagnostic(void* fileObject, void* output,
                                                     std::uint32_t requestedBytes) {
  const auto original = g_resFileReadDiagnosticHook.original();
  auto* trace = g_activePvrPreloadTrace;
  if (!trace || !g_preloadResourceDepth ||
      reinterpret_cast<std::uintptr_t>(_ReturnAddress()) != g_pvrOverlayReadReturn) {
    return original(fileObject, output, requestedBytes);
  }
  const DWORD entryError = GetLastError();
  LARGE_INTEGER start{}, end{};
  const bool timed = QueryPerformanceCounter(&start);
  SetLastError(entryError);
  const auto bytes = original(fileObject, output, requestedBytes);
  const DWORD lastError = GetLastError();
  ++trace->fileReadCalls;
  trace->fileReadBytes += bytes;
  if (timed && QueryPerformanceCounter(&end))
    trace->fileReadNs += performance_nanoseconds(start, end);
  else trace->phaseTimersValid = false;
  SetLastError(lastError);
  return bytes;
}

// The exact file-open helper at CRes::Demand+0xE2. Capturing GetLastError
// immediately after the native return distinguishes a path/open failure from
// later allocation or zlib work without changing the native result.
static int detour_res_file_open_diagnostic(void* fileObject, const void* pathObject,
                                           std::uint32_t mode, void* errorInfo) {
  const auto original = g_resFileOpenDiagnosticHook.original();
  auto* trace = g_activePvrPreloadTrace;
  if (trace && g_preloadResourceDepth) {
    const DWORD entryError = GetLastError();
    LARGE_INTEGER start{}, end{};
    const bool timed = QueryPerformanceCounter(&start);
    SetLastError(entryError);
    const int result = original(fileObject, pathObject, mode, errorInfo);
    const DWORD lastError = GetLastError();
    ++trace->fileOpenCalls;
    if (timed && QueryPerformanceCounter(&end)) trace->fileOpenNs += performance_nanoseconds(start, end);
    else trace->phaseTimersValid = false;
    SetLastError(lastError);
    return result;
  }
  if (!g_ctx || !g_ctx->cfg.enableMapPageOffframeConsume || !g_activePvrConsumeResource) {
    return original(fileObject, pathObject, mode, errorInfo);
  }

  const auto resref = diagnostic_pvr_resref(g_activePvrConsumeResource);
  const auto lifecycle =
      map_page_prewarm::lifecycle_snapshot(g_activePvrConsumeResource);
  if (!lifecycle) {
    return original(fileObject, pathObject, mode, errorInfo);
  }
  const auto cacheBefore = capture_pvr_lifecycle_cache(g_activePvrConsumeResource);
  const auto processBefore = core::capture_process_resource_snapshot();
  const int result = original(fileObject, pathObject, mode, errorInfo);
  const DWORD lastError = GetLastError();
  const auto cacheAfter = capture_pvr_lifecycle_cache(g_activePvrConsumeResource);
  const auto processAfter = core::capture_process_resource_snapshot();
  try {
    LOG_INFO(
        "Map page B2c CRes file open: page={}, resource=0x{:X}, fileObject=0x{:X}, "
        "pathObject=0x{:X}, mode=0x{:X}, errorInfo=0x{:X}, result={}, lastError={}, "
        "claim={}/{}, cacheBefore=0x{:X}, cacheAfter=0x{:X}, handlesBefore={}, "
        "handlesAfter={}, workingSetBefore={}, workingSetAfter={}, privateBefore={}, "
        "privateAfter={}, queueInFlight={}, nativeFallbackWaits={}, "
        "readOperationsDelta={}, readBytesDelta={}",
        game::resref_view(resref),
        reinterpret_cast<std::uintptr_t>(g_activePvrConsumeResource),
        reinterpret_cast<std::uintptr_t>(fileObject),
        reinterpret_cast<std::uintptr_t>(pathObject), mode,
        reinterpret_cast<std::uintptr_t>(errorInfo), result != 0, lastError,
        lifecycle->claims, lifecycle->claimLimit,
        cacheBefore.fingerprint, cacheAfter.fingerprint,
        processBefore.handlesAvailable ? processBefore.handleCount : 0,
        processAfter.handlesAvailable ? processAfter.handleCount : 0,
        processBefore.memoryAvailable ? processBefore.workingSetBytes : 0,
        processAfter.memoryAvailable ? processAfter.workingSetBytes : 0,
        processBefore.memoryAvailable ? processBefore.privateBytes : 0,
        processAfter.memoryAvailable ? processAfter.privateBytes : 0,
        lifecycle->inFlightPages, lifecycle->nativeFallbackWaits,
        processBefore.ioAvailable && processAfter.ioAvailable
            ? core::monotonic_resource_delta(processBefore.readOperations,
                                             processAfter.readOperations)
            : 0,
        processBefore.ioAvailable && processAfter.ioAvailable
            ? core::monotonic_resource_delta(processBefore.readTransferBytes,
                                             processAfter.readTransferBytes)
            : 0);
  } catch (...) {
  }
  SetLastError(lastError);
  return result;
}

// Observes the manifested CResPVR cache-release function for planned pages.
// The original call executes exactly once and owns every cache/texture change.
static void detour_pvr_cache_release_diagnostic(void* thisPtr) {
  const auto original = g_pvrCacheReleaseHook.original();
  const auto lifecycle = map_page_prewarm::lifecycle_snapshot(thisPtr);
  if (!lifecycle) {
    original(thisPtr);
    return;
  }

  const auto resref = diagnostic_pvr_resref(thisPtr);
  const auto cacheBefore = capture_pvr_lifecycle_cache(thisPtr);
  const auto processBefore = core::capture_process_resource_snapshot();
  try {
    LOG_INFO(
        "Map page B2c cache release entry: page={}, resource=0x{:X}, claim={}/{}, "
        "cacheOccupied={}, cacheIndex={}, cacheDuplicates={}, cacheHead=0x{:X}, "
        "cacheTail=0x{:X}, cacheHash=0x{:X}, handles={}",
        game::resref_view(resref), reinterpret_cast<std::uintptr_t>(thisPtr),
        lifecycle->claims, lifecycle->claimLimit, cacheBefore.occupied,
        cacheBefore.resourceIndex, cacheBefore.resourceDuplicates, cacheBefore.head,
        cacheBefore.tail, cacheBefore.fingerprint,
        processBefore.handlesAvailable ? processBefore.handleCount : 0);
  } catch (...) {
  }

  original(thisPtr);
  const DWORD lastError = GetLastError();
  const auto cacheAfter = capture_pvr_lifecycle_cache(thisPtr);
  const auto processAfter = core::capture_process_resource_snapshot();
  try {
    LOG_INFO(
        "Map page B2c cache release return: page={}, resource=0x{:X}, lastError={}, "
        "cacheOccupied={}, cacheIndex={}, cacheDuplicates={}, cacheHead=0x{:X}, "
        "cacheTail=0x{:X}, cacheHash=0x{:X}, handles={}",
        game::resref_view(resref), reinterpret_cast<std::uintptr_t>(thisPtr), lastError,
        cacheAfter.occupied, cacheAfter.resourceIndex, cacheAfter.resourceDuplicates,
        cacheAfter.head, cacheAfter.tail, cacheAfter.fingerprint,
        processAfter.handlesAvailable ? processAfter.handleCount : 0);
  } catch (...) {
  }
  SetLastError(lastError);
}

// Exact 2.7.3 CResPVR::Demand wrapper. It observes the engine's existing
// synchronous materialization and leaves the call, cache and texture policy
// unchanged. Nested GL hooks provide creation/upload time; the remaining time
// is intentionally reported as a combined resource/read/decode residual.
static void* dispatch_pvr_demand(void* thisPtr,
                               const core::MapPagePrepareQueue::Claim* reserved,
                               bool* consumed, core::PvrPreloadTrace* trace = nullptr) {
  if (consumed) *consumed = false;
  const auto original = g_pvrDemandHook.original();
  auto* ctx = g_ctx;
  // This boundary precedes native decompression/cache materialization/upload,
  // including the first START3EE texture. Do not wait for SwapBuffers or a map
  // draw, and do not throttle retries across the first group of UI pages.
  if (ctx && (ctx->cfg.enableSelectorX4 || ctx->cfg.enableGameplayMenusX4)) {
    const DWORD lastError = GetLastError();
    (void)probe::install_menu_upload_hook(ctx->cfg);
    if (ctx->cfg.enableDeferredUiAtlases && ctx->cfg.enableGameplayMenusX4 && thisPtr) {
      game::CResPVR page{};
      game::ResrefBuffer resref{};
      if (core::safe_read(thisPtr, page) && (page.texture <= 0 || !page.baseclass_0.bLoaded) &&
          game::read_runtime_resref(page.baseclass_0.resref, resref)) {
        biglogo::request(game::resref_view(resref));
      }
    }
    SetLastError(lastError);
  }
  if (reserved && (!ctx || !thisPtr || !reserved->current() || !reserved->page()))
    return nullptr;
  if (!ctx || (!ctx->cfg.enablePerformanceLogging && !map_page_prepare::enabled() &&
               !(kPvrLibdeflateBuilt && ctx->cfg.enablePvrLibdeflate &&
                 g_pvrUncompressExpectedReturn != 0)) ||
      !thisPtr) {
    return original(thisPtr);
  }

  game::CResPVR before{};
  const bool haveBefore = core::safe_read(thisPtr, before);

  const bool ioCandidate = haveBefore &&
                           (before.texture <= 0 || !before.baseclass_0.bLoaded);
  if (reserved && (!haveBefore || before.texture > 0)) return nullptr;
  auto preparedClaim = ioCandidate && !reserved ? map_page_prepare::begin_native_demand(thisPtr)
                                   : core::MapPagePrepareQueue::Claim{};
  const auto* borrowed = reserved ? reserved : (preparedClaim ? &preparedClaim : nullptr);
  auto consumeAttempt = ioCandidate && !ctx->cfg.enableMapPagePrepare
                            ? map_page_prewarm::begin_native_demand(thisPtr) : std::nullopt;
  if (borrowed) {
    consumeAttempt.emplace();
    consumeAttempt->resource = thisPtr;
    consumeAttempt->borrowedPage = borrowed->page();
    consumeAttempt->identity.generation = borrowed->generation();
  }
  if (!ctx->cfg.enablePerformanceLogging) {
    PvrConsumeThreadScope consumeScope(thisPtr, consumeAttempt ? &*consumeAttempt : nullptr);
    void* result = original(thisPtr);
    const DWORD lastError = GetLastError();
    if (consumed) *consumed = consumeAttempt &&
        consumeAttempt->outcome == map_page_prewarm::PvrConsumeOutcome::Consumed;
    if (consumeAttempt) map_page_prepare::record(
        consumeAttempt->outcome == map_page_prewarm::PvrConsumeOutcome::Consumed,
        consumeAttempt->crcNanoseconds, consumeAttempt->copyNanoseconds);
    SetLastError(lastError);
    return result;
  }
  const auto lifecycle = ioCandidate ? map_page_prewarm::lifecycle_snapshot(thisPtr)
                                     : std::nullopt;
  game::ResrefBuffer lifecycleResref{};
  if (ctx->cfg.enableMapPageOffframeConsume && lifecycle) {
    // These snapshots only feed the detailed consume diagnostic. In particular,
    // resident Demand calls must not query process memory, I/O and handles.
    lifecycleResref = diagnostic_pvr_resref(thisPtr);
    const auto lifecycleCacheBefore = capture_pvr_lifecycle_cache(thisPtr);
    const auto lifecycleProcessBefore = core::capture_process_resource_snapshot();
    try {
      LOG_INFO(
          "Map page B2c CResPVR::Demand entry: page={}, resource=0x{:X}, activeClaim={}, "
          "claim={}/{}, rawData=0x{:X}, rawSize={}, loaded={}, texture={}, prepared=0x{:X}, "
          "preparedBytes={}, cacheReadable={}, cacheOccupied={}, cacheIndex={}, "
          "cacheDuplicates={}, cacheHead=0x{:X}, cacheTail=0x{:X}, cacheHash=0x{:X}, "
          "queuePending={}, queueInFlight={}, nativeFallbackWaits={}, queueCompleted={}, "
          "queueBytes={}, workingSetBytes={}, "
          "privateBytes={}, handles={}",
          game::resref_view(lifecycleResref), reinterpret_cast<std::uintptr_t>(thisPtr),
          consumeAttempt.has_value(),
          consumeAttempt ? consumeAttempt->claimOrdinal : 0u,
          core::kMapPageConsumeMaximumClaimsPerGeneration,
          haveBefore ? reinterpret_cast<std::uintptr_t>(before.baseclass_0.pData) : 0,
          haveBefore ? before.baseclass_0.nSize : 0u,
          haveBefore && before.baseclass_0.bLoaded, haveBefore ? before.texture : 0,
          consumeAttempt
              ? reinterpret_cast<std::uintptr_t>(consumeAttempt->page.decoded.data())
              : 0,
          consumeAttempt ? consumeAttempt->page.decoded.size() : 0,
          lifecycleCacheBefore.readable, lifecycleCacheBefore.occupied,
          lifecycleCacheBefore.resourceIndex, lifecycleCacheBefore.resourceDuplicates,
          lifecycleCacheBefore.head, lifecycleCacheBefore.tail,
          lifecycleCacheBefore.fingerprint, lifecycle->pendingPages,
          lifecycle->inFlightPages, lifecycle->nativeFallbackWaits,
          lifecycle->completedPages, lifecycle->completedBytes,
          lifecycleProcessBefore.memoryAvailable
              ? lifecycleProcessBefore.workingSetBytes
              : 0,
          lifecycleProcessBefore.memoryAvailable ? lifecycleProcessBefore.privateBytes : 0,
          lifecycleProcessBefore.handlesAvailable ? lifecycleProcessBefore.handleCount : 0);
    } catch (...) {
    }
  }
  IO_COUNTERS ioBefore{};
  const bool haveIoBefore =
      ioCandidate && GetProcessIoCounters(GetCurrentProcess(), &ioBefore);

  std::optional<core::PvrPreloadTrace> nativePhases;
  if (!trace && ioCandidate && g_pvrOverlayReadReturn != 0) {
    const auto wed = ctx->wed.load(std::memory_order_acquire);
    if (wed && wed->areaResrefView() == "AR1000") nativePhases.emplace();
  }
  auto* nativeTrace = nativePhases ? &*nativePhases : nullptr;
  auto* phaseTrace = trace ? trace : nativeTrace;
  LARGE_INTEGER started{};
  const bool measured = QueryPerformanceCounter(&started);
  PvrDemandScopeGuard scope;
  PvrConsumeThreadScope consumeScope(
      thisPtr, consumeAttempt ? &*consumeAttempt : nullptr, phaseTrace);
  void* result = original(thisPtr);
  const DWORD lifecycleLastError = GetLastError();
  const auto nested = scope.finish();
  LARGE_INTEGER ended{};
  const auto durationNanoseconds = measured && QueryPerformanceCounter(&ended)
                                       ? performance_nanoseconds(started, ended)
                                       : 0;

  IO_COUNTERS ioAfter{};
  const bool ioMeasured =
      haveIoBefore && GetProcessIoCounters(GetCurrentProcess(), &ioAfter);
  game::CResPVR after{};
  const bool haveAfter = core::safe_read(thisPtr, after);
  if (ctx->cfg.enableMapPageOffframeConsume && lifecycle) {
    const auto lifecycleCacheAfter = capture_pvr_lifecycle_cache(thisPtr);
    const auto lifecycleProcessAfter = core::capture_process_resource_snapshot();
    try {
      LOG_INFO(
          "Map page B2c CResPVR::Demand return: page={}, resource=0x{:X}, activeClaim={}, "
          "claim={}/{}, result={}, lastError={}, rawData=0x{:X}, rawSize={}, loaded={}, "
          "texture={}, cacheReadable={}, cacheOccupied={}, cacheIndex={}, cacheDuplicates={}, "
          "cacheHead=0x{:X}, cacheTail=0x{:X}, cacheHash=0x{:X}, workingSetBytes={}, "
          "privateBytes={}, handles={}",
          game::resref_view(lifecycleResref), reinterpret_cast<std::uintptr_t>(thisPtr),
          consumeAttempt.has_value(),
          consumeAttempt ? consumeAttempt->claimOrdinal : 0u,
          core::kMapPageConsumeMaximumClaimsPerGeneration, result != nullptr,
          lifecycleLastError,
          haveAfter ? reinterpret_cast<std::uintptr_t>(after.baseclass_0.pData) : 0,
          haveAfter ? after.baseclass_0.nSize : 0u,
          haveAfter && after.baseclass_0.bLoaded, haveAfter ? after.texture : 0,
          lifecycleCacheAfter.readable, lifecycleCacheAfter.occupied,
          lifecycleCacheAfter.resourceIndex, lifecycleCacheAfter.resourceDuplicates,
          lifecycleCacheAfter.head, lifecycleCacheAfter.tail,
          lifecycleCacheAfter.fingerprint,
          lifecycleProcessAfter.memoryAvailable
              ? lifecycleProcessAfter.workingSetBytes
              : 0,
          lifecycleProcessAfter.memoryAvailable ? lifecycleProcessAfter.privateBytes : 0,
          lifecycleProcessAfter.handlesAvailable ? lifecycleProcessAfter.handleCount : 0);
    } catch (...) {
    }
  }
  const bool textureCreated =
      haveBefore && haveAfter && after.texture > 0 &&
      after.texture != before.texture;
  const bool materialized = textureCreated ||
                            nested.textureGenerationCalls != 0 ||
                            nested.compressedUploadCalls != 0;
  game::ResrefBuffer resref{};
  if (materialized &&
      (!haveAfter ||
       !game::read_runtime_resref(after.baseclass_0.resref, resref))) {
    resref[0] = '?';
  }
  const auto readOperations =
      ioMeasured && ioAfter.ReadOperationCount >= ioBefore.ReadOperationCount
          ? ioAfter.ReadOperationCount - ioBefore.ReadOperationCount
          : 0;
  const auto readBytes =
      ioMeasured && ioAfter.ReadTransferCount >= ioBefore.ReadTransferCount
          ? ioAfter.ReadTransferCount - ioBefore.ReadTransferCount
          : 0;
  const auto name = materialized ? game::resref_view(resref) : std::string_view{};
  if (phaseTrace) {
    phaseTrace->measured = measured && durationNanoseconds != 0;
    phaseTrace->demandNs = durationNanoseconds;
    phaseTrace->gl = nested;
    phaseTrace->ioMeasured = ioMeasured;
    phaseTrace->readOperations = readOperations;
    phaseTrace->readBytes = readBytes;
    if (consumeAttempt) {
      phaseTrace->crcNs = consumeAttempt->crcNanoseconds;
      phaseTrace->copyNs = consumeAttempt->copyNanoseconds;
      phaseTrace->outcome = consume_outcome_diagnostic_name(consumeAttempt->outcome).data();
      phaseTrace->consumed = consumeAttempt->outcome == map_page_prewarm::PvrConsumeOutcome::Consumed;
      phaseTrace->priorityCopy = phaseTrace->consumed && map_page_prepare::cpu_priority(name);
    }
  }
  core::record_pvr_demand(
      frame::frame_count(), name, materialized, ioMeasured, textureCreated,
      haveAfter ? after.size.cx : 0, haveAfter ? after.size.cy : 0,
      durationNanoseconds, readOperations, readBytes, nested, nativeTrace);
  if (consumeAttempt) {
    if (consumeAttempt->borrowedPage) map_page_prepare::record(
        consumeAttempt->outcome == map_page_prewarm::PvrConsumeOutcome::Consumed,
        consumeAttempt->crcNanoseconds, consumeAttempt->copyNanoseconds);
    else map_page_prewarm::record_consume_attempt(*consumeAttempt, durationNanoseconds);
  }
  if (consumed) *consumed = consumeAttempt &&
      consumeAttempt->outcome == map_page_prewarm::PvrConsumeOutcome::Consumed;
  SetLastError(lifecycleLastError);
  return result;
}

static void* detour_pvr_demand(void* thisPtr) {
  return dispatch_pvr_demand(thisPtr, nullptr, nullptr);
}
static core::PvrPreloadTrace demand_prepared_page(void* resource, const core::MapPagePrepareQueue::Claim& claim) {
  core::PvrPreloadTrace trace;
  dispatch_pvr_demand(resource, &claim, &trace.consumed, &trace);
  return trace;
}

// RenderTexture hook - thin dispatch into the tile upscale feature
static void detour_render_texture(void* thisPtr, int texId, void* unused, int x, int y,
                                  unsigned long flags) {
  const auto original = g_renderTextureHook.original();
  if (!g_ctx || !g_ctx->manifest) {
    original(thisPtr, texId, unused, x, y, flags);
    return;
  }

  auto& ctx = *g_ctx;
  bool handled = false;
  LARGE_INTEGER performanceStart{};
  const bool measurePerformance =
      ctx.cfg.enablePerformanceLogging && QueryPerformanceCounter(&performanceStart);
  try {
    install_shader_probes_once();
    handled = features::render_tile(ctx, thisPtr, texId, unused, x, y, flags);
  } catch (const std::exception& e) {
    LOG_ERROR("RenderTexture enhancement failed; using the engine renderer: {}", e.what());
  } catch (...) {
    LOG_ERROR("RenderTexture enhancement failed; using the engine renderer");
  }
  if (measurePerformance) {
    LARGE_INTEGER performanceEnd{};
    if (QueryPerformanceCounter(&performanceEnd)) {
      record_render_performance(ctx, handled,
                                performanceEnd.QuadPart - performanceStart.QuadPart);
    }
  }
  if (!handled) {
    original(thisPtr, texId, unused, x, y, flags);
  }
}

// CGameArea::RenderZoomed computes the scaled projection before calling Render.
// Update the vine camera first so native terrain and the parasite overlay read
// the same projection even during a large zoom change.
static void detour_vine_render_zoomed(game::CGameArea* area) {
  auto* prepared = bridge::prepare_vine_before_projection(area) ? area : nullptr;
  const auto* previous = std::exchange(g_vinePreparedArea, prepared);
  g_vineRenderZoomedHook.original()(area);
  g_vinePreparedArea = previous;
}

static void install_vine_render_zoomed_hook(const core::ModuleSpan& module,
                                            const game::WorldOverlayRuntime& runtime) noexcept {
  try {
    const auto rva = runtime.gameAreaRenderZoomed;
    if (!rva) return;
    const bool nativeEntry = matches_pattern_at_rva(module, rva, runtime.gameAreaRenderZoomedSignature);
    // EEex UncapFPS replaces this entry with a jump to its own RenderZoomed.
    // Chain that jump only when the original function's signature tail agrees.
    const bool entryJump = matches_pattern_at_rva(module, rva, "E9") ||
                           matches_pattern_at_rva(module, rva, "FF 25");
    if (!nativeEntry && (!entryJump || !core::confirm_pattern_with_patched_prologue(
            nullptr, rva, runtime.gameAreaRenderZoomedSignature))) {
      LOG_WARN("AR2806 VINE pre-projection camera hook disabled: RenderZoomed signature differs");
      return;
    }
    g_vineRenderZoomedHook.create(
        reinterpret_cast<void*>(reinterpret_cast<std::uintptr_t>(module.base) + rva),
        reinterpret_cast<void*>(&detour_vine_render_zoomed));
    g_vineRenderZoomedHook.enable();
    LOG_INFO("AR2806 VINE camera updates before the scaled map projection");
  } catch (...) {
    (void)g_vineRenderZoomedHook.remove();
    LOG_WARN("AR2806 VINE pre-projection camera hook unavailable");
  }
}

// Render runs between DrawBeginScaled and DrawEndScaled. Compose after the
// native area so the bridge is resolved as part of the map; all screen HUD and
// full-screen menus are consequently drawn above it.
static int detour_area_map_rectangle(void* vidMode, const game::CRect* rectangle,
                                     const game::CRect* clip, std::uint32_t color) {
  const auto original = g_areaMapRectangleHook.original();
  auto* deferred = g_deferredAreaMapRectangle;
  if (!deferred || deferred->pending ||
      reinterpret_cast<std::uintptr_t>(_ReturnAddress()) != g_areaMapRectangleReturn ||
      !core::safe_read(rectangle, deferred->rectangle) ||
      !core::safe_read(clip, deferred->clip)) {
    return original(vidMode, rectangle, clip, color);
  }
  deferred->vidMode = vidMode;
  deferred->color = color;
  deferred->pending = true;
  // The validated native function always returns success (EAX=1).
  return 1;
}

static void install_area_map_rectangle_hook(const core::ModuleSpan& module,
                                            const game::WorldOverlayRuntime& runtime) {
  if (!runtime.areaMapRectangle || !runtime.areaMapRectangleCall ||
      !matches_pattern_at_rva(module, runtime.areaMapRectangle, runtime.areaMapRectangleSignature) ||
      !matches_pattern_at_rva(module, runtime.areaMapRectangleCall, runtime.areaMapRectangleCallSignature)) {
    LOG_WARN("V21 area map rectangle hook unavailable: native signature differs");
    return;
  }
  try {
    g_areaMapRectangleReturn = reinterpret_cast<std::uintptr_t>(module.base) +
                               runtime.areaMapRectangleCall + 5;
    g_areaMapRectangleHook.create(module.base + runtime.areaMapRectangle,
                                  reinterpret_cast<void*>(&detour_area_map_rectangle));
    g_areaMapRectangleHook.enable();
    LOG_INFO("V21 area map rectangle ordering hook installed");
  } catch (const std::exception& error) {
    (void)g_areaMapRectangleHook.remove();
    LOG_WARN("V21 area map rectangle hook unavailable: {}", error.what());
  }
}

struct NearbyCreaturePosePass {
  const game::CGameArea* area{};
  core::CreaturePoseViewport viewport{};
  std::uintptr_t moduleBase{};
};
static thread_local const NearbyCreaturePosePass* g_nearbyCreaturePosePass{};

std::optional<NearbyCreaturePosePass> capture_nearby_creature_pose_pass(
    const game::CGameArea* area) noexcept {
  if (!area || !g_ctx || !g_ctx->manifest || !g_creatureSpriteHooksEnabled ||
      !g_adalonSpriteFilterReady || !creature_sprite_x2::ready() ||
      g_nativeAreaLoadDepth.load(std::memory_order_acquire) != 0) return std::nullopt;
  const auto& manifest = *g_ctx->manifest;
  if (!manifest.creaturePosePrefetch.enabled() || !manifest.worldOverlay.spritePosition ||
      !manifest.areaAnimations.additionalCreatureRenderSlot) return std::nullopt;
  static thread_local const game::CGameArea* lastArea{};
  static thread_local ULONGLONG lastScan{};
  const auto now = GetTickCount64();
  if (area == lastArea && now - lastScan < 100) return std::nullopt;
  const auto* infinity = reinterpret_cast<const std::byte*>(area) + offsetof(game::CGameArea, m_cInfinity);
  std::int32_t x{}, y{};
  game::CRect view{};
  const auto module = core::get_module_span(nullptr);
  // CGameSprite::Render (BG2EE, RVA 0x36BCA1..0x36BCFF) uses nNewX/Y
  // and rViewPort dimensions directly for its native world clip rectangle.
  if (!module || !module->base ||
      !core::safe_read(infinity + offsetof(game::CInfinity, nNewX), x) ||
      !core::safe_read(infinity + offsetof(game::CInfinity, nNewY), y) ||
      !core::safe_read(infinity + offsetof(game::CInfinity, rViewPort), view)) return std::nullopt;
  const core::CreaturePoseViewport viewport{
      x, y, static_cast<std::int64_t>(x) + view.right - view.left,
      static_cast<std::int64_t>(y) + view.bottom - view.top};
  if (!viewport.valid()) return std::nullopt;
  if (area != lastArea) LOG_INFO("Creature pose prefetch: camera neighborhood scan enabled (native sprite render)");
  lastArea = area;
  lastScan = now;
  return NearbyCreaturePosePass{area, viewport, reinterpret_cast<std::uintptr_t>(module->base)};
}

#include "fog_fade.inl"

static void detour_game_area_render(void* thisPtr, void* vidMode) {
  // Startup can finish LoadArea before this DLL has enabled its hooks. Seed the
  // missing owner from a validated round trip, then use the normal WED refresh.
  // Never overwrite an owner concurrently captured by a native LoadArea call.
  if (g_ctx && g_ctx->manifest && !g_ctx->infGame.load(std::memory_order_relaxed) &&
      g_nativeAreaLoadDepth.load(std::memory_order_acquire) == 0) {
    try {
      auto* owner = game::resolve_rendered_area_owner(
          static_cast<const game::CGameArea*>(thisPtr), *g_ctx->manifest,
          [](const auto* address, auto& value) { return core::safe_read(address, value); });
      void* missingOwner = nullptr;
      if (owner && g_ctx->infGame.compare_exchange_strong(missingOwner, owner)) {
        LOG_INFO("Recovered active game owner from CGameArea::Render; initial LoadArea was not observed");
        // CPU only; the next native world-pass draw owns the queued GL upload.
        publish_view_state(true, false);
      }
    } catch (const std::exception& error) {
      LOG_WARN("Rendered-area owner recovery failed; retaining native rendering: {}", error.what());
    } catch (...) {
      LOG_WARN("Rendered-area owner recovery failed; retaining native rendering");
    }
  }
  if (g_tileHooksReady.load(std::memory_order_acquire) && g_ctx && g_ctx->manifest &&
      g_nativeAreaLoadDepth.load(std::memory_order_acquire) == 0) {
    try {
      static game::AreaRedrawRequest redraw;
      // The engine may have cached the first map before our async startup
      // completed. Invalidate it before the original area's first HD render.
      // BG2EE 2.7.3 CInfinity::Render RVA 0x2A098E..0x2A09F1 consumes
      // bRefreshVRamRect and calls the native cache refresh without zooming.
      if (redraw.request(static_cast<game::CGameArea*>(thisPtr), *g_ctx->manifest,
                         g_mapRedrawGeneration.load(std::memory_order_acquire),
                         [](const auto* address, auto& value) { return core::safe_read(address, value); },
                         [](auto* address, const auto& value) {
                           if (!core::is_writable_non_executable_memory(address, sizeof(value))) return false;
                           std::memcpy(address, &value, sizeof(value));
                           return true;
                         })) {
        LOG_INFO("Map initial cache refresh requested before native render: area=0x{:X}, generation={}; zoom unchanged",
                 reinterpret_cast<std::uintptr_t>(thisPtr),
                 g_mapRedrawGeneration.load(std::memory_order_relaxed));
      }
    } catch (const std::exception& error) {
      LOG_WARN("Map initial cache refresh deferred: {}", error.what());
    } catch (...) {
      LOG_WARN("Map initial cache refresh deferred");
    }
  }
  if (g_ctx && g_ctx->manifest && g_ctx->cfg.enableBridgeTransitionPreview) {
    const auto offset = g_ctx->manifest->worldOverlay.infGameSfxVolume;
    const auto* infGame = static_cast<const std::byte*>(g_ctx->infGame.load(std::memory_order_relaxed));
    unsigned volume{};
    if (offset && infGame && core::safe_read(infGame + offset, volume)) {
      bridge::publish_sfx_volume(volume);
    }
  }
  auto* renderedArea = static_cast<game::CGameArea*>(thisPtr);
  publish_bridge_pass_view(renderedArea);
  if (g_vinePreparedArea != renderedArea) bridge::prepare_world_overlay(renderedArea);
  bridge::begin_parasite_frame(renderedArea);
  const map_terrain::DrawScope terrain(g_ctx, renderedArea);
  auto* previousGroundArea = std::exchange(g_groundOverlayArea, renderedArea);
  const auto nearbyPosePass = capture_nearby_creature_pose_pass(renderedArea);
  const auto* previousPosePass = std::exchange(g_nearbyCreaturePosePass,
                                               nearbyPosePass ? &*nearbyPosePass : nullptr);
  const bool previousBridgePassPublished = std::exchange(g_bridgePassViewPublished, false);
  const auto previousHiddenAdalonActor = std::exchange(g_hiddenAdalonActor, std::nullopt);
  DeferredAreaMapRectangle deferredRectangle{};
  auto* previousRectangle = std::exchange(g_deferredAreaMapRectangle, &deferredRectangle);
  {
    const bridge::WorldVideoFogScope videoFog(renderedArea);
    SelectionMarkerPass selectionPass{};
    auto* priorSelectionPass = std::exchange(g_selectionPass,
        g_selectionModule && creature_interpolation_enabled() ? &selectionPass : nullptr);
    fog_fade::begin(videoFog.active());
    g_gameAreaRenderHook.original()(thisPtr, vidMode);
    g_selectionPass = priorSelectionPass;
  }
  g_nearbyCreaturePosePass = previousPosePass;
  g_deferredAreaMapRectangle = previousRectangle;
  g_groundOverlayArea = previousGroundArea;
  g_bridgePassViewPublished = previousBridgePassPublished;
  g_hiddenAdalonActor = previousHiddenAdalonActor;
  if (bridge::parasite_foreground_pending() && g_drawFlushGl) g_drawFlushGl();
  bridge::render_parasite_foreground();
  if (bridge::shipwreck_foreground_pending()) {
    if (g_drawFlushGl) g_drawFlushGl();
    bridge::render_shipwreck_foreground();
  }
  if (bridge::promenade_foreground_pending()) {
    if (g_drawFlushGl) g_drawFlushGl();
    bridge::render_promenade_foreground();
  }
  if (!bridge::draws_with_ground()) {
    // The GL renderer batches the native area's commands until DrawEndScaled.
    // Flush them while its map FBO is still current; otherwise those deferred
    // commands execute after our raw GL draw and completely cover the bridge.
    if (g_drawFlushGl) g_drawFlushGl();
    bridge::render_world_overlay(renderedArea);
  }
  // Replay only the map camera rectangle, with the original geometry, color
  // and clip. The subsequent native DrawEndScaled resolves it above all video.
  if (deferredRectangle.pending) {
    g_areaMapRectangleHook.original()(deferredRectangle.vidMode, &deferredRectangle.rectangle,
                                      &deferredRectangle.clip, deferredRectangle.color);
    static bool logged = false;
    if (!std::exchange(logged, true)) LOG_INFO("V21 area map rectangle replayed after custom video");
  }
}

static bridge::ParasiteDistances nearest_parasite_party_members(const game::CGameArea* area) noexcept {
  bridge::ParasiteDistances closest{};
  closest.fill(std::numeric_limits<float>::infinity());
  if (!g_ctx || !g_ctx->manifest || !g_parasiteObjectLookup) return closest;
  const auto& runtime = g_ctx->manifest->effectAnimations;
  const auto partyOffset = g_ctx->manifest->worldOverlay.infGameParty;
  const auto* infGame = static_cast<const std::byte*>(g_ctx->infGame.load(std::memory_order_relaxed));
  std::array<std::int32_t, 6> party{};
  if (!infGame || !partyOffset || !core::safe_read(infGame + partyOffset, party)) return closest;
  for (const auto id : party) {
    void* object{};
    if (id < 0 || g_parasiteObjectLookup(id, &object) != 0 || !object) continue;
    const auto* base = static_cast<const std::byte*>(object);
    const game::CGameArea* memberArea{};
    game::CPoint position{};
    if (core::safe_read(base + runtime.projectileMotion.area, memberArea) && memberArea == area &&
        core::safe_read(base + runtime.projectilePosition, position)) {
      const auto current = bridge::distances_to_parasites(position);
      for (std::size_t i = 0; i < closest.size(); ++i)
        closest[i] = std::min(closest[i], current[i]);
    }
  }
  return closest;
}

static const std::byte* find_area_int(const std::byte* hash, std::string_view name) noexcept {
  if (name.size() >= 32) return nullptr;
  struct VariableHashHeader {
    const std::byte* entries;
    std::int32_t count;
  } table{};
  // BG2EE 2.7.3 stores inline, fixed-size CVariable records in the area hash table.
  constexpr std::size_t entrySize = 0x54;
  constexpr std::size_t intValueOffset = 0x28;
  if (!core::safe_read(hash, table) || !table.entries || table.count <= 0 ||
      table.count > 65'536) return nullptr;
  const auto bytes = static_cast<std::size_t>(table.count) * entrySize;
  if (!core::is_readable(table.entries, bytes)) return nullptr;
  for (std::size_t offset = 0; offset < bytes; offset += entrySize) {
    const auto* entry = table.entries + offset;
    if (entry[name.size()] != std::byte{} || std::memcmp(entry, name.data(), name.size()) != 0) continue;
    return entry + intValueOffset;
  }
  return nullptr;
}

static std::optional<std::int32_t> read_area_entry(const std::byte* hash,
                                                   std::string_view name) noexcept {
  std::int32_t value{};
  if (const auto* entry = find_area_int(hash, name); entry && core::safe_read(entry, value)) return value;
  return std::nullopt;
}

namespace {

constexpr ULONGLONG kCircusTravelMs = 7000;
constexpr ULONGLONG kCircusFadeMs = 1000;
constexpr ULONGLONG kCircusDissolveMs = 850;
// SPDISPMA's sparks have formed by frame 7 and die out through frame 40.
constexpr std::int16_t kCircusDissolveFirstFrame = 7;
constexpr std::int16_t kCircusDissolveFrames = 34;
constexpr std::size_t kCircusPartySlots = 6;

struct CircusSpriteTransition {
  const game::CGameArea* source{};
  const game::CGameArea* renderedArea{};
  ULONGLONG start{};
  ULONGLONG transferCueAt{};
  ULONGLONG arrival{};
  ULONGLONG frame{};
  std::array<std::int32_t, 9> pairedIds{};
  std::unordered_map<std::int32_t, ULONGLONG> fadeInStart{};
  std::unordered_map<std::int32_t, game::CPoint> sourceOrigins{};
  struct VeilPose {
    game::CPoint offset{};
    std::int16_t dissolveFrame{-1};
    bool visible{true};
    unsigned opacity{255};
  };
  std::unordered_map<std::int32_t, VeilPose> veilPoses{};
};

static bool g_circusSpriteTransitionReady{};
static thread_local CircusSpriteTransition g_circusSprites;
static core::Hook<VvcVidCellRenderFn> g_circusVisualCellHook;

static bool circus_transfers_actor(const CircusSpriteTransition& transition, std::int32_t actorId) {
  return std::find(transition.pairedIds.begin(), transition.pairedIds.end(), actorId) !=
      transition.pairedIds.end();
}

static unsigned circus_fade_progress(ULONGLONG elapsed, ULONGLONG duration) {
  return static_cast<unsigned>(255 * std::min(elapsed, duration) / duration);
}

static void update_circus_veil_offsets(CircusSpriteTransition& transition, const std::byte* variables) {
  transition.veilPoses.clear();
  if (!g_parasiteObjectLookup) return;
  const auto bind = [&](std::int32_t actorId, bool departing) {
    const auto effectId = read_area_entry(variables, "HDKV" + std::to_string(actorId));
    if (!effectId || *effectId < 0) return;
    void* effect{};
    if (g_parasiteObjectLookup(*effectId, &effect) != 0 || !effect) return;

    // The local veil is an area effect so native death and movement do not stop it.
    // Keep its native visual cells at the sprite's frozen departure point.
    const auto* parent = reinterpret_cast<const std::byte*>(effect);
    std::int32_t target{};
    game::CPoint position{};
    const std::byte* child{};
    if (!core::safe_read(parent + 0x2D0, target) || target != -1 ||
        !core::safe_read(parent + 0x228, child) ||
        !core::safe_read(parent + g_ctx->manifest->worldOverlay.spritePosition, position)) return;
    CircusSpriteTransition::VeilPose pose{};
    const auto origin = transition.sourceOrigins.find(actorId);
    if (origin != transition.sourceOrigins.end()) {
      pose.offset = {origin->second.x - position.x, origin->second.y - position.y};
    }
    if (departing) {
      const auto elapsed = std::min(kCircusDissolveMs, transition.frame - transition.start);
      pose.visible = elapsed < kCircusDissolveMs;
      pose.dissolveFrame = static_cast<std::int16_t>(
          kCircusDissolveFirstFrame + elapsed * kCircusDissolveFrames / kCircusDissolveMs);
    } else {
      pose.opacity = 255 - circus_fade_progress(transition.frame - transition.start, kCircusFadeMs);
      pose.visible = pose.opacity != 0;
    }
    for (unsigned count = 0; child && count < 8; ++count) {
      std::int32_t id{};
      if (!core::safe_read(child + 0x10, id)) break;
      transition.veilPoses.insert_or_assign(id, pose);
      if (!core::safe_read(child, child)) break;
    }
  };
  for (const auto actorId : transition.pairedIds) {
    if (actorId >= 0) bind(actorId, false);
  }
  for (const auto& entry : transition.sourceOrigins) {
    if (!circus_transfers_actor(transition, entry.first)) bind(entry.first, true);
  }
}

CircusVeilPositionScope::CircusVeilPositionScope(void* cell, const void* area) noexcept {
  const auto& transition = g_circusSprites;
  if (!cell || !area || area != g_groundOverlayArea || area != transition.renderedArea ||
      transition.arrival || transition.veilPoses.empty()) return;
  auto* base = static_cast<std::byte*>(cell);
  std::int32_t id{};
  if (!core::safe_read(base + 0x48, id)) return;
  const auto found = transition.veilPoses.find(id);
  if (found == transition.veilPoses.end()) return;
  const auto& pose = found->second;
  visible_ = pose.visible;
  if (!visible_) return;

  auto* position = base + g_ctx->manifest->worldOverlay.spritePosition;
  if (!core::safe_read(position, original_)) return;
  const game::CPoint projected{original_.x + pose.offset.x, original_.y + pose.offset.y};
  std::memcpy(position, &projected, sizeof(projected));
  position_ = position;
  if (pose.dissolveFrame < 0 && pose.opacity == 255) return;
  const auto& manifest = *g_ctx->manifest;
  const auto& layout = manifest.areaAnimations;
  std::byte* vidCell{};
  if (!core::safe_read(base + manifest.effectAnimations.vvcVidCell, vidCell) || !vidCell) return;
  game::ResrefBuffer resref{};
  if (!game::read_runtime_resref(vidCell + layout.vidCellResref, resref)) return;
  if (pose.dissolveFrame < 0) {
    if (game::resref_view(resref) == "B3KVEIL") g_circusVeilOpacity = pose.opacity;
    return;
  }
  if (game::resref_view(resref) != "SPDISPMA") return;
  auto* frame = vidCell + layout.vidCellCurrentFrame;
  if (!core::safe_read(frame, originalFrame_)) return;
  std::memcpy(frame, &pose.dissolveFrame, sizeof(pose.dissolveFrame));
  frame_ = frame;
}

static void detour_circus_visual_cell(void* cell, void* area, void* vidMode) {
  const CircusVeilPositionScope veilPosition(cell, area);
  if (veilPosition.visible()) g_circusVisualCellHook.original()(cell, area, vidMode);
}

static void update_circus_sprites(const game::CGameArea* area, int cue,
                                 const std::byte* variables) {
  if (!g_circusSpriteTransitionReady) return;
  auto& transition = g_circusSprites;
  const ULONGLONG now = GetTickCount64();
  transition.renderedArea = nullptr;

  if (cue > 0) {
    if (transition.source != area || transition.arrival ||
        now - transition.start > kCircusTravelMs + 3000) {
      transition = {};
      transition.source = area;
      transition.start = now;
      transition.pairedIds.fill(-1);
      LOG_INFO("AR0606 circus sprite transition started");
    }
    if (cue == 2 && !transition.transferCueAt) transition.transferCueAt = now;
  } else {
    if (!transition.transferCueAt) return;
    game::ResrefBuffer resref{};
    if (!game::read_runtime_resref(&area->m_resref, resref) ||
        game::resref_view(resref) != "AR0607") return;
    if (!transition.arrival) {
      if (now - transition.transferCueAt > 3500) return;
      transition.arrival = now;
      LOG_INFO("AR0607 circus sprite transition arrived");
    }
    if (now - transition.arrival > 3500) return;
  }

  transition.frame = now;
  transition.renderedArea = area;
  if (cue > 0) {
    const auto& runtime = g_ctx->manifest->worldOverlay;
    const auto* infGame = static_cast<const std::byte*>(g_ctx->infGame.load(std::memory_order_relaxed));
    std::array<std::int32_t, kCircusPartySlots> party{};
    if (infGame && core::safe_read(infGame + runtime.infGameParty, party))
      std::copy(party.begin(), party.end(), transition.pairedIds.begin());
    transition.pairedIds[6] = read_area_entry(variables + 0x10, "KALAHILLUSION").value_or(-1);
    transition.pairedIds[7] = read_area_entry(variables, "HDKQUAY").value_or(-1);
    transition.pairedIds[8] = read_area_entry(variables, "HDKAER").value_or(-1);
    update_circus_veil_offsets(transition, variables);
  }
}

static void render_circus_sprite(game::CGameSprite* sprite, game::CGameArea* area,
                                void* vidMode, std::int32_t actorId) {
  auto render = g_adalonSpriteRenderHook.original();
  auto& transition = g_circusSprites;
  const auto& runtime = g_ctx->manifest->worldOverlay;
  auto* base = reinterpret_cast<std::byte*>(sprite);
  unsigned transparency{};
  if (transition.arrival) {
    const auto sinceArrival = transition.frame - transition.arrival;
    // Let the destination camera settle before starting the visible sprite fade.
    if (sinceArrival < bridge::kKalahArrivalCameraMs) return;
    auto start = transition.fadeInStart.find(actorId);
    if (start == transition.fadeInStart.end() && sinceArrival < 2500) {
      start = transition.fadeInStart.emplace(actorId, transition.frame).first;
      game::CPoint position{};
      if (core::safe_read(base + runtime.spritePosition, position)) {
        LOG_INFO("AR0607 circus actor {} fade-in at {},{} ({} ms after arrival)",
                 actorId, position.x, position.y, sinceArrival);
      }
    }
    if (start != transition.fadeInStart.end()) {
      transparency = 255 - circus_fade_progress(transition.frame - start->second, kCircusFadeMs);
    }
  } else {
    const auto duration = circus_transfers_actor(transition, actorId) ? kCircusFadeMs : kCircusDissolveMs;
    transparency = circus_fade_progress(transition.frame - transition.start, duration);
  }
  if (transparency == 255) return;
  auto* position = base + runtime.spritePosition;
  game::CPoint original{};
  if (!transition.arrival) {
    std::memcpy(&original, position, sizeof(original));
    const auto origin = transition.sourceOrigins.try_emplace(actorId, original).first;
    std::memcpy(position, &origin->second, sizeof(origin->second));
  }
  if (!transparency) {
    render(sprite, area, vidMode);
    if (!transition.arrival) std::memcpy(position, &original, sizeof(original));
    return;
  }
  const std::array offsets{runtime.spriteTransparencyActive, runtime.spriteTransparencyInactive};
  std::array<std::uint16_t, offsets.size()> previous{};
  for (std::size_t i = 0; i < offsets.size(); ++i) {
    std::memcpy(&previous[i], base + offsets[i], sizeof(previous[i]));
    const auto native = static_cast<unsigned>(
        std::clamp<int>(static_cast<std::int16_t>(previous[i]), 0, 255));
    const auto combined = static_cast<std::uint16_t>(255 - (255 - native) * (255 - transparency) / 255);
    std::memcpy(base + offsets[i], &combined, sizeof(combined));
  }
  render(sprite, area, vidMode);
  for (std::size_t i = 0; i < offsets.size(); ++i)
    std::memcpy(base + offsets[i], &previous[i], sizeof(previous[i]));
  if (!transition.arrival) std::memcpy(position, &original, sizeof(original));
}

}  // namespace

static bool render_basin_party_sprite(game::CGameSprite* sprite, game::CGameArea* area,
                                      void* vidMode) {
  const auto fade = bridge::basin_party_fade(area);
  if (fade.opacity >= 1.0f || !g_ctx || !g_ctx->manifest) return false;
  // Match the native destinations in B3POOL.BAF.
  constexpr std::array<game::CPoint, 6> arrivals{{{336, 512}, {351, 553}, {342, 603},
                                               {261, 502}, {278, 638}, {212, 502}}};
  const auto& runtime = g_ctx->manifest->worldOverlay;
  const auto* infGame = static_cast<const std::byte*>(g_ctx->infGame.load(std::memory_order_relaxed));
  std::array<std::int32_t, arrivals.size()> party{};
  std::int32_t id{-1};
  auto* base = reinterpret_cast<std::byte*>(sprite);
  if (!infGame || !runtime.infGameParty || !runtime.spritePosition || !runtime.spriteTransparencyActive ||
      !runtime.spriteTransparencyInactive ||
      !core::safe_read(infGame + runtime.infGameParty, party) ||
      !core::safe_read(base + 0x48, id) || id < 0) return false;
  const auto slot = std::find(party.begin(), party.end(), id);
  if (slot == party.end()) return false;
  const auto index = static_cast<std::size_t>(slot - party.begin());
  const auto slotMask = static_cast<std::uint8_t>(1u << index);
  if (fade.arriving) {
    if (fade.stationaryPartySlots & slotMask) return false;
  } else {
    game::CPoint origin{};
    if (!core::safe_read(base + runtime.spritePosition, origin)) return false;
    const auto& arrival = arrivals[index];
    const bool stationary = origin.x == arrival.x && origin.y == arrival.y;
    bridge::record_basin_party_position(slotMask, stationary);
    if (stationary) return false;
  }
  if (fade.opacity <= 0.0f) return true;

  const std::array offsets{runtime.spriteTransparencyActive, runtime.spriteTransparencyInactive};
  std::array<std::uint16_t, offsets.size()> previous{};
  for (std::size_t i = 0; i < offsets.size(); ++i) {
    if (!core::safe_read(base + offsets[i], previous[i])) return false;
  }
  for (std::size_t i = 0; i < offsets.size(); ++i) {
    const auto native = std::clamp<int>(static_cast<std::int16_t>(previous[i]), 0, 255);
    const auto combined = static_cast<std::uint16_t>(255 - std::lround((255 - native) * fade.opacity));
    std::memcpy(base + offsets[i], &combined, sizeof(combined));
  }
  g_adalonSpriteRenderHook.original()(sprite, area, vidMode);
  for (std::size_t i = 0; i < offsets.size(); ++i)
    std::memcpy(base + offsets[i], &previous[i], sizeof(previous[i]));
  return true;
}

static void prefetch_nearby_creature_pose(game::CGameSprite* sprite, game::CGameArea* area) noexcept {
  const auto* pass = g_nearbyCreaturePosePass;
  if (!pass || pass->area != area || !sprite || !g_ctx || !g_ctx->manifest) return;
  const auto& manifest = *g_ctx->manifest;
  const auto& runtime = manifest.areaAnimations;
  const auto* object = reinterpret_cast<const std::byte*>(sprite);
  game::CPoint position{};
  if (!core::safe_read(object + manifest.worldOverlay.spritePosition, position) ||
      !pass->viewport.nearby(position.x, position.y)) return;

  void* animation{};
  std::uintptr_t vtable{}, render{};
  if (!core::safe_read(object + manifest.creaturePosePrefetch.spriteAnimation, animation) || !animation ||
      !core::safe_read(animation, vtable) || !vtable ||
      !core::safe_read(reinterpret_cast<const void*>(vtable + runtime.additionalCreatureRenderSlot), render) ||
      render < pass->moduleBase) return;
  const auto renderRva = render - pass->moduleBase;
  CreatureSpriteOwner owner = CreatureSpriteOwner::None;
  if (g_creatureSpriteCharacterHookEnabled && renderRva == runtime.characterRender) owner = CreatureSpriteOwner::Character;
  else if (g_creatureSpriteMonsterHookEnabled && renderRva == runtime.monsterRender) owner = CreatureSpriteOwner::Monster;
  else if (g_creatureSpriteMonsterIcewindHookEnabled && renderRva == runtime.monsterIcewindRender) owner = CreatureSpriteOwner::MonsterIcewind;
  else if (g_creatureSpriteMonsterQuadrantHookEnabled && renderRva == runtime.monsterQuadrantRender) owner = CreatureSpriteOwner::MonsterQuadrant;
  else if (g_creatureSpriteMultiNewHookEnabled && renderRva == runtime.multiNewRender) owner = CreatureSpriteOwner::MultiNew;
  else if (g_creatureSpriteMonsterMultiHookEnabled && renderRva == runtime.monsterMultiRender) owner = CreatureSpriteOwner::MonsterMulti;
  else return;
  std::uint16_t animationId{};
  if (!is_target_creature_animation(animation, owner, animationId)) return;

  std::array<std::array<char, 8>, kMaximumCreatureSpriteLayers> refs{};
  std::size_t count{};
  const auto* bytes = static_cast<const std::byte*>(animation);
  const auto appendCell = [&](const void* cell) {
    std::array<char, 8> resref{};
    if (!cell || count >= refs.size() ||
        !core::safe_read(static_cast<const std::byte*>(cell) + runtime.vidCellResref, resref) || !resref[0]) return;
    for (auto& ch : resref) {
      if (ch >= 'a' && ch <= 'z') ch = static_cast<char>(ch - 'a' + 'A');
    }
    if (std::find(refs.begin(), refs.begin() + count, resref) == refs.begin() + count)
      refs[count++] = resref;
  };
  const auto appendPointer = [&](std::uintptr_t offset) {
    void* cell{};
    if (offset && core::safe_read(bytes + offset, cell)) appendCell(cell);
  };
  if (owner == CreatureSpriteOwner::Character) {
    appendPointer(runtime.characterCurrentCell);
    if (!count) return;
    for (const auto offset : runtime.characterOverlayCells) appendPointer(offset);
  } else if (owner == CreatureSpriteOwner::Monster || owner == CreatureSpriteOwner::MonsterIcewind) {
    appendPointer(runtime.monsterCurrentCell);
    if (!count) return;
    if (owner == CreatureSpriteOwner::Monster) {
      for (std::size_t index = 0; index < runtime.monsterCompositeCells.size(); ++index) {
        std::int32_t enabled{};
        if (runtime.monsterCompositeEnabled[index] &&
            core::safe_read(bytes + runtime.monsterCompositeEnabled[index], enabled) && enabled)
          appendPointer(runtime.monsterCompositeCells[index]);
      }
    }
  } else {
    const auto expected = expected_multipart_part_count(owner, animationId);
    const auto countOffset = owner == CreatureSpriteOwner::MonsterQuadrant ? runtime.monsterQuadrantPartCount :
        owner == CreatureSpriteOwner::MonsterMulti ? runtime.monsterMultiPartCount : runtime.multiNewPartCount;
    std::uint8_t nativeCount{};
    const std::byte* cells{};
    if (!expected || expected > refs.size() || !runtime.vidCellStride || !countOffset ||
        !core::safe_read(bytes + countOffset, nativeCount) || nativeCount != expected ||
        !core::safe_read(bytes + runtime.multipartCurrentCells, cells) || !cells) return;
    for (std::size_t index = 0; index < expected; ++index) appendCell(cells + index * runtime.vidCellStride);
  }
  if (!count) return;
  const auto admitted = creature_sprite_x2::prefetch_nearby_pose_metadata(animationId,
                                                                         std::span(refs.data(), count));
  const auto distance = pass->viewport.outside_distance(position.x, position.y);
  if (distance > 0 && admitted && g_ctx->cfg.enableCreaturePosePerformance) {
    LOG_INFO("Creature pose near camera: animation=0x{:04X}, body={}, outsideWorldPixels={}, activeLayers={}, exactHints={}",
             animationId, effect_animation_resref_name(refs[0]), distance, count, admitted);
  }
}

static void detour_adalon_sprite_render(game::CGameSprite* sprite, game::CGameArea* area, void* vidMode) {
  // CGameArea enumerates its native sprite lists before CGameSprite::Render
  // applies the visibility/viewport cull (verified at 0x1896A0..0x1896C0).
  // Capture the current cells of nearby sprites here, while they are live.
  prefetch_nearby_creature_pose(sprite, area);
  const CreatureCadenceSpriteScope cadenceScope(sprite);
  const CreatureInterpolationSpriteScope interpolationScope(sprite, area);
  if (area && area == g_groundOverlayArea && render_basin_party_sprite(sprite, area, vidMode)) return;
  const bool circus = area && area == g_circusSprites.renderedArea;
  if (area == g_groundOverlayArea && (g_hiddenAdalonActor || circus)) {
    std::int32_t actorId{};
    const auto* object = reinterpret_cast<const std::byte*>(sprite);
    if (core::safe_read(object + 0x48, actorId)) {
      if (actorId == g_hiddenAdalonActor) return;
      if (circus && actorId >= 0) {
        render_circus_sprite(sprite, area, vidMode, actorId);
        return;
      }
    }
  }
  const auto* priorSelectionActor = std::exchange(g_selectionRenderedActor,
      area == g_groundOverlayArea ? sprite : nullptr);
  g_adalonSpriteRenderHook.original()(sprite, area, vidMode);
  g_selectionRenderedActor = priorSelectionActor;
}

static void remove_selection_marker_hooks() noexcept {
  g_selectionModule = nullptr;
  (void)g_selectionMarkerDrawHook.remove();
  (void)g_selectionMarkerHook.remove();
  (void)g_selectionProjectionHook.remove();
  (void)g_selectionPackedFlushHook.remove();
  (void)g_selectionFloatFlushHook.remove();
}

static void install_selection_marker_hooks(const core::ModuleSpan& module,
                                           const game::WorldOverlayRuntime& runtime) {
  if (!runtime.selectionMarker || !runtime.selectionFloatFlush || !runtime.selectionBeginProjection ||
      !runtime.selectionPackedScale || !runtime.selectionFloatScale ||
      !matches_pattern_at_rva(module, runtime.selectionBeginProjection,
          "83 3D 69 73 31 00 01 0F 84 23 5F 01 00 E9 BE 95 01 00") ||
      !matches_pattern_at_rva(module, 0x413D71, "E8 CA F8 FF FF B9 E1 0D 00 00") ||
      !matches_pattern_at_rva(module, 0x42CC73, "F3 0F 11 0D 35 73 B4 02") ||
      !matches_pattern_at_rva(module, 0x42CC95, "F3 0F 11 15 17 73 B4 02") ||
      !matches_pattern_at_rva(module, 0x4295D3, "F3 0F 11 0D 65 D8 32 00") ||
      !matches_pattern_at_rva(module, 0x4295F5, "F3 0F 11 15 47 D8 32 00") ||
      !matches_pattern_at_rva(module, runtime.drawFlushGl, runtime.drawFlushGlSignature) ||
      !matches_pattern_at_rva(module, runtime.selectionFloatFlush, runtime.selectionFloatFlushSignature) ||
      !matches_pattern_at_rva(module, runtime.selectionMarker,
          "48 89 5C 24 08 48 89 6C 24 10 48 89 74 24 18 57") ||
      !matches_pattern_at_rva(module, runtime.selectionMarkerDraw,
          "40 53 55 56 57 41 56 48 83 EC 60 48 8B 05 06 29") ||
      !matches_pattern_at_rva(module, 0x42CF00,
          "48 63 05 69 70 B4 02 4C 8D 0D 9A F2 32 00 4C 63 05 5F 70 B4 02") ||
      !matches_pattern_at_rva(module, 0x429DD0,
          "4C 8B 15 C9 4F 31 00 4D 85 D2 0F 84 1B 01 00 00 44 8B 05 0D D0 32 00")) return;
  try {
    const auto base = reinterpret_cast<std::uintptr_t>(module.base);
    g_selectionPackedFlushHook.create(reinterpret_cast<void*>(base + runtime.drawFlushGl),
        reinterpret_cast<void*>(&detour_selection_packed_flush));
    g_selectionFloatFlushHook.create(reinterpret_cast<void*>(base + runtime.selectionFloatFlush),
        reinterpret_cast<void*>(&detour_selection_float_flush));
    g_selectionProjectionHook.create(reinterpret_cast<void*>(base + runtime.selectionBeginProjection),
        reinterpret_cast<void*>(&detour_selection_begin_projection));
    g_selectionMarkerDrawHook.create(reinterpret_cast<void*>(base + runtime.selectionMarkerDraw),
        reinterpret_cast<void*>(&detour_selection_marker_draw));
    g_selectionMarkerHook.create(reinterpret_cast<void*>(base + runtime.selectionMarker),
        reinterpret_cast<void*>(&detour_selection_marker));
    g_selectionPackedFlushHook.enable();
    g_selectionFloatFlushHook.enable();
    g_selectionProjectionHook.enable();
    g_selectionMarkerDrawHook.enable();
    g_selectionMarkerHook.enable();
    g_selectionModule = reinterpret_cast<const std::byte*>(module.base);
    LOG_INFO("Selection circle interpolation installed with per-draw viewport projection");
  } catch (const std::exception& error) {
    remove_selection_marker_hooks();
    LOG_WARN("Selection circle interpolation unavailable: {}", error.what());
  }
}

static void remove_adalon_hook() noexcept {
  g_adalonSpriteFilterReady = false;
  g_circusSpriteTransitionReady = false;
  remove_selection_marker_hooks();
  (void)g_circusVisualCellHook.remove();
  (void)g_adalonSpriteRenderHook.remove();
}

static void install_adalon_hook(const core::ModuleSpan& module, const game::WorldOverlayRuntime& runtime) {
  if (!runtime.spriteRender || !runtime.areaVariables ||
      !matches_pattern_at_rva(module, runtime.spriteRender, runtime.spriteRenderSignature)) return;
  try {
    const auto base = reinterpret_cast<std::uintptr_t>(module.base);
    g_adalonSpriteRenderHook.create(reinterpret_cast<void*>(base + runtime.spriteRender),
                                   reinterpret_cast<void*>(&detour_adalon_sprite_render));
    g_adalonSpriteRenderHook.enable();
    g_adalonSpriteFilterReady = true;
    g_circusSpriteTransitionReady = runtime.spritePosition && runtime.spriteTransparencyActive &&
        runtime.spriteTransparencyInactive && runtime.infGameParty && runtime.spriteTransparencyRead &&
        matches_pattern_at_rva(module, runtime.spriteTransparencyRead, runtime.spriteTransparencyReadSignature);
    // The effect x4 detour already applies the same scope when it owns this entry point.
    const auto& effects = g_ctx->manifest->effectAnimations;
    if (g_circusSpriteTransitionReady && !g_vvcVidCellRenderHook.original() &&
        effects.vvcVidCellRender &&
        matches_pattern_at_rva(module, effects.vvcVidCellRender, effects.vvcVidCellRenderSignature)) {
      try {
        g_circusVisualCellHook.create(reinterpret_cast<void*>(base + effects.vvcVidCellRender),
                                      reinterpret_cast<void*>(&detour_circus_visual_cell));
        g_circusVisualCellHook.enable();
      } catch (const std::exception& error) {
        (void)g_circusVisualCellHook.remove();
        LOG_WARN("AR0606 circus veil tracking unavailable: {}", error.what());
      }
    }
    install_selection_marker_hooks(module, runtime);
    LOG_INFO("AR2102 Adalon ground video and sprite filter installed");
  } catch (const std::exception& error) {
    remove_adalon_hook();
    LOG_WARN("AR2102 Adalon sprite filter unavailable: {}", error.what());
  }
}

static void detour_infinity_ground_shadows(game::CInfinity* infinity, void* vidMode,
                                          game::CVisibilityMap* visibility) {
  g_infinityGroundShadowsHook.original()(infinity, vidMode, visibility);
  const auto* area = g_groundOverlayArea;
  if (!area || &area->m_cInfinity != infinity || !bridge::has_kalah_overlay(area)) return;
  const auto* variables = reinterpret_cast<const std::byte*>(area) + g_ctx->manifest->worldOverlay.areaVariables;
  if (read_area_entry(variables, "HDKALAH").value_or(0) <= 0) return;

  // The old map's edge gradients follow the terrain. Composite the new canvas
  // after those queued draws and before CGameArea renders sprites and effects.
  g_drawFlushGl();
  bridge::render_kalah_ground();
}

static void install_circus_ground_shadows_hook(const core::ModuleSpan& module,
                                              const game::WorldOverlayRuntime& runtime) {
  if (!runtime.infinityRenderGroundShadows ||
      !matches_pattern_at_rva(module, runtime.infinityRenderGroundShadows,
                             runtime.infinityRenderGroundShadowsSignature)) {
    LOG_WARN("AR0606 post-shadow video hook unavailable: native signature differs");
    return;
  }
  try {
    g_infinityGroundShadowsHook.create(module.base + runtime.infinityRenderGroundShadows,
                                       reinterpret_cast<void*>(&detour_infinity_ground_shadows));
    g_infinityGroundShadowsHook.enable();
    LOG_INFO("AR0606 video compositing installed after native ground shadows");
  } catch (const std::exception& error) {
    (void)g_infinityGroundShadowsHook.remove();
    LOG_WARN("AR0606 post-shadow video hook unavailable: {}", error.what());
  }
}

int detour_infinity_ground_render(game::CInfinity* infinity, void* vidMode, unsigned flags) {
  const int result = g_infinityGroundRenderHook.original()(infinity, vidMode, flags);
  auto* area = g_groundOverlayArea;
  if (result >= 0 && area && &area->m_cInfinity == infinity) {
    // Native ground rendering has established the projection for this pass,
    // including the map screen's zoom and optional vanilla terrain bank.
    publish_bridge_pass_view(area);
    g_bridgePassViewPublished = true;
    const bool terrainVideo = bridge::draws_with_ground();
    const bool parasites = bridge::parasite_ground_pending();
    const bool adalon = g_adalonSpriteFilterReady && bridge::has_adalon_overlay(area);
    const bool kalah = bridge::has_kalah_overlay(area);
    const auto* variables = reinterpret_cast<const std::byte*>(area) + g_ctx->manifest->worldOverlay.areaVariables;
    const bool adalonCue = adalon && read_area_entry(variables, "HDADALON") == 1;
    const int kalahCue = kalah ? read_area_entry(variables, "HDKALAH").value_or(0) : 0;
    const bool kalahUsesGroundPass = kalahCue && !g_infinityGroundShadowsHook.original();
    const int shipwreckCue = bridge::has_shipwreck_overlay(area)
        ? read_area_entry(variables, "HDSHIP").value_or(0) : 0;
    const int promenadeCue = bridge::has_promenade_overlay(area)
        ? read_area_entry(variables, "HDPROM").value_or(0) : 0;
    const bool basin = g_gameStaticRenderBamHook.original() && bridge::has_basin_overlay(area);
    const auto basinCue = basin ? read_area_entry(variables, "HDPOOL").value_or(0) : 0;
    const bool basinPending = basin && bridge::basin_overlay_pending(area, basinCue);
    const bool ilmaterJet = !map_terrain::drawing_vanilla() && bridge::has_ilmater_jet(area);
    update_circus_sprites(area, kalahCue, variables);
    if (terrainVideo || parasites || adalonCue || kalahUsesGroundPass || shipwreckCue ||
        promenadeCue == 1 || promenadeCue == 3 || promenadeCue == 4 || basinPending || ilmaterJet)
      g_drawFlushGl();
    if (ilmaterJet) bridge::render_ilmater_jet_ground();
    if (basinPending) {
      const bool finished = bridge::render_basin_ground(area, basinCue > 0);
      // Allow the cutscene to play native SFX once the first frame has been presented.
      const std::int32_t nextCue = finished ? 2 :
          basinCue == 1 && bridge::replaces_basin_waterfall(area) ? 3 : basinCue;
      if (nextCue != basinCue) {
        const auto* entry = find_area_int(variables, "HDPOOL");
        if (entry && core::is_writable_non_executable_memory(entry, sizeof(nextCue)))
          std::memcpy(const_cast<std::byte*>(entry), &nextCue, sizeof(nextCue));
      }
    }
    if (shipwreckCue == 1) bridge::render_shipwreck_ground(area);
    if (shipwreckCue == 2) bridge::finish_shipwreck(area);
    if (promenadeCue) bridge::render_promenade_ground(area, promenadeCue);
    if (terrainVideo) bridge::render_world_overlay(area);
    if (kalahUsesGroundPass) bridge::render_kalah_ground();
    if (adalon) {
      // The named-creature table follows m_variables. It identifies the same
      // object as CUT44C even after a save reload or the native Polymorph.
      g_hiddenAdalonActor = bridge::render_adalon_ground(adalonCue)
          ? read_area_entry(variables + 0x10, "UDSILVER")
          : std::nullopt;
    }
    if (parasites)
      bridge::render_parasite_ground(area, nearest_parasite_party_members(area));
  }
  return result;
}

static void detour_vine_tile_state(game::CTiledObject* object, game::CInfinity* infinity) {
  auto* area = g_groundOverlayArea;
  if (area && &area->m_cInfinity == infinity) {
    bridge::observe_parasite_tiles(object);
    if (bridge::defer_transition_tiles(area, object)) return;
  }
  g_vineTileStateHook.original()(object, infinity);
}

static void detour_vine_floating_text(void* text, game::CGameArea* area, void* vidMode) {
  if (!bridge::hides_vine_floating_text(area)) {
    g_vineFloatingTextRenderHook.original()(text, area, vidMode);
  }
}

static void install_vine_presentation_hooks(const core::ModuleSpan& module,
                                            const game::WorldOverlayRuntime& runtime) noexcept {
  if (!runtime.tiledObjectCheckState || !runtime.floatingTextRender ||
      !matches_pattern_at_rva(module, runtime.tiledObjectCheckState, runtime.tiledObjectCheckStateSignature)) {
    LOG_WARN("AR2806 VINE 3 disabled: native tile state or floating text signature differs");
    return;
  }
  try {
    const auto base = reinterpret_cast<std::uintptr_t>(module.base);
    const auto textAddress = base + runtime.floatingTextRender;
    if (!matches_pattern_at_rva(module, runtime.floatingTextRender, runtime.floatingTextRenderSignature)) {
      // EEex::Fix replaces this prologue with a jump to Override_Render.
      // Chain that renderer, preserving both of its native arguments.
      std::array<std::uint8_t, 2> opcode{};
      const bool eeexJump = GetModuleHandleW(L"EEex.dll") &&
          core::safe_read(reinterpret_cast<const void*>(textAddress), opcode) &&
          (opcode[0] == 0xE9 || (opcode[0] == 0xFF && opcode[1] == 0x25));
      if (!eeexJump || !core::confirm_pattern_with_patched_prologue(
              nullptr, runtime.floatingTextRender, runtime.floatingTextRenderSignature, 16, 12)) {
        LOG_WARN("AR2806 VINE 3 disabled: floating text renderer signature differs");
        return;
      }
    }
    g_vineTileStateHook.create(reinterpret_cast<void*>(base + runtime.tiledObjectCheckState),
                                reinterpret_cast<void*>(&detour_vine_tile_state));
    g_vineFloatingTextRenderHook.create(reinterpret_cast<void*>(textAddress),
                                         reinterpret_cast<void*>(&detour_vine_floating_text));
    g_vineTileStateHook.enable();
    g_vineFloatingTextRenderHook.enable();
    bridge::configure_vine_hooks(true);
    LOG_INFO("AR2806 VINE 3 native tile deferral and floating text hooks installed");
  } catch (...) {
    remove_vine_presentation_hooks();
    LOG_WARN("AR2806 VINE 3 disabled: presentation hooks could not be installed");
  }
}

bool prepare_core_hooks(AppContext& ctx) {
  try {
    if (!g_hookInit) g_hookInit = new core::HookInit();
    g_loadAreaHook.create(reinterpret_cast<void*>(ctx.addrs.LoadArea),
                          reinterpret_cast<void*>(&detour_load_area));
    g_renderTextureHook.create(reinterpret_cast<void*>(ctx.addrs.RenderTexture),
                               reinterpret_cast<void*>(&detour_render_texture));
    if (ctx.cfg.enableEffectAnimationX4 && ctx.cfg.enableEffectAnimationStreaming &&
        ctx.manifest && ctx.manifest->effectAnimations.enabled) {
      const auto module = core::get_module_span(nullptr);
      if (!module) throw std::runtime_error("effect streaming module unavailable");
      const auto& rt = ctx.manifest->effectAnimations.streaming;
      if (!rt.validate()) throw std::runtime_error("effect streaming lifecycle is not manifested");
      const std::array<std::pair<std::uintptr_t, std::string_view>, 5> entries{{
          {rt.cellConstruct, rt.cellConstructSignature}, {rt.cellDestruct, rt.cellDestructSignature},
          {rt.vvcConfigure, rt.vvcConfigureSignature}, {rt.vvcSequence, rt.vvcSequenceSignature},
          {rt.destroyGame, rt.destroyGameSignature}}};
      for (const auto& [rva, signature] : entries)
        if (!matches_pattern_at_rva(*module, rva, signature))
          throw std::runtime_error("effect streaming lifecycle signature mismatch");
      const auto base = reinterpret_cast<std::uintptr_t>(module->base);
      g_effectCellConstructHook.create(reinterpret_cast<void*>(base + rt.cellConstruct),
          reinterpret_cast<void*>(&detour_effect_cell_construct));
      g_effectCellDestructHook.create(reinterpret_cast<void*>(base + rt.cellDestruct),
          reinterpret_cast<void*>(&detour_effect_cell_destruct));
      g_effectVvcConfigureHook.create(reinterpret_cast<void*>(base + rt.vvcConfigure),
          reinterpret_cast<void*>(&detour_effect_vvc_configure));
      g_effectVvcSequenceHook.create(reinterpret_cast<void*>(base + rt.vvcSequence),
          reinterpret_cast<void*>(&detour_effect_vvc_sequence));
      g_effectDestroyGameHook.create(reinterpret_cast<void*>(base + rt.destroyGame),
          reinterpret_cast<void*>(&detour_effect_destroy_game));
      const auto deleteContext = GetProcAddress(GetModuleHandleW(L"opengl32.dll"), "wglDeleteContext");
      if (!deleteContext) throw std::runtime_error("wglDeleteContext is unavailable");
      g_effectDeleteContextHook.create(reinterpret_cast<void*>(deleteContext),
          reinterpret_cast<void*>(&detour_effect_delete_context));
      g_effectStreamHooksPrepared = true;
    }
    LOG_INFO("Core/effect lifecycle trampolines reserved before asset loading; hooks remain disabled");
    return true;
  } catch (const std::exception& error) {
    LOG_ERROR("Core hook trampoline preparation failed: {}", error.what());
    return false;
  }
}

namespace {

using NativeAnimationTypeFn = void* (*)(void*, std::uint16_t, const void*, std::uint16_t);
using NativeBamResrefFn = void (*)(void*, const void*);
using NativeEquipItemFn = void (*)(void*, void*, int, int);
core::Hook<NativeAnimationTypeFn> g_poseSetAnimationTypeHook;
core::Hook<NativeBamResrefFn> g_poseBamResrefHook;
core::Hook<NativeEquipItemFn> g_poseEquipItemHook;
thread_local std::uint16_t g_nativePosePrefetchAnimation{};

class NativePosePrefetchScope {
 public:
  explicit NativePosePrefetchScope(std::uint16_t animationId) noexcept
      : previous_(std::exchange(g_nativePosePrefetchAnimation, animationId)) {}
  ~NativePosePrefetchScope() { g_nativePosePrefetchAnimation = previous_; }
  NativePosePrefetchScope(const NativePosePrefetchScope&) = delete;
  NativePosePrefetchScope& operator=(const NativePosePrefetchScope&) = delete;
 private:
  std::uint16_t previous_{};
};

void* detour_pose_set_animation_type(void* animation, std::uint16_t id,
                                    const void* colors, std::uint16_t direction) {
  const NativePosePrefetchScope scope(id);
  return g_poseSetAnimationTypeHook.original()(animation, id, colors, direction);
}

void detour_pose_bam_resref(void* resource, const void* nativeResref) {
  if (g_nativePosePrefetchAnimation != 0 && nativeResref) {
    std::array<char, 8> resref{};
    if (core::safe_read(nativeResref, resref)) {
      for (auto& ch : resref) {
        if (ch >= 'a' && ch <= 'z') ch = static_cast<char>(ch - 'a' + 'A');
      }
      creature_sprite_x2::prefetch_native_pose_metadata(g_nativePosePrefetchAnimation, resref);
    }
  }
  g_poseBamResrefHook.original()(resource, nativeResref);
}

void detour_pose_equip_item(void* item, void* sprite, int slot, int flags) {
  std::uint16_t id = 0;
  if (sprite && g_ctx && g_ctx->manifest) {
    const void* nativeAnimation = nullptr;
    const auto* object = static_cast<const std::byte*>(sprite);
    if (core::safe_read(object + g_ctx->manifest->creaturePosePrefetch.spriteAnimation, nativeAnimation) &&
        nativeAnimation) {
      (void)core::safe_read(static_cast<const std::byte*>(nativeAnimation) +
                            g_ctx->manifest->areaAnimations.monsterAnimationId, id);
    }
  }
  const NativePosePrefetchScope scope(id != 0 ? id : g_nativePosePrefetchAnimation);
  g_poseEquipItemHook.original()(item, sprite, slot, flags);
}

void disable_creature_pose_prefetch_hooks() noexcept {
  (void)g_poseSetAnimationTypeHook.disable();
  (void)g_poseEquipItemHook.disable();
  (void)g_poseBamResrefHook.disable();
}

void remove_creature_pose_prefetch_hooks() noexcept {
  disable_creature_pose_prefetch_hooks();
  (void)g_poseSetAnimationTypeHook.remove();
  (void)g_poseEquipItemHook.remove();
  (void)g_poseBamResrefHook.remove();
}

void install_creature_pose_prefetch_hooks(const AppContext& ctx) noexcept {
  if (!g_creatureSpriteHooksEnabled || !ctx.manifest) return;
  const auto& runtime = ctx.manifest->creaturePosePrefetch;
  if (!runtime.enabled()) return;
  const auto module = core::get_module_span(nullptr);
  if (!module || !module->base ||
      !matches_pattern_at_rva(*module, runtime.setAnimationType, runtime.setAnimationTypeSignature) ||
      !matches_pattern_at_rva(*module, runtime.setBamResref, runtime.setBamResrefSignature) ||
      !matches_pattern_at_rva(*module, runtime.equipItem, runtime.equipItemSignature)) {
    LOG_WARN("Creature pose initialization prefetch unavailable: native signatures differ");
    return;
  }
  try {
    const auto base = reinterpret_cast<std::uintptr_t>(module->base);
    g_poseSetAnimationTypeHook.create(reinterpret_cast<void*>(base + runtime.setAnimationType),
                                     reinterpret_cast<void*>(&detour_pose_set_animation_type));
    g_poseBamResrefHook.create(reinterpret_cast<void*>(base + runtime.setBamResref),
                               reinterpret_cast<void*>(&detour_pose_bam_resref));
    g_poseEquipItemHook.create(reinterpret_cast<void*>(base + runtime.equipItem),
                               reinterpret_cast<void*>(&detour_pose_equip_item));
    g_poseBamResrefHook.enable();
    g_poseSetAnimationTypeHook.enable();
    g_poseEquipItemHook.enable();
    LOG_INFO("Creature pose prefetch: native animation initialization and equipment BAM assignments");
  } catch (...) {
    remove_creature_pose_prefetch_hooks();
    LOG_WARN("Creature pose initialization prefetch could not be installed; demand loading retained");
  }
}

}  // namespace

bool install_all(AppContext& ctx) {
  g_tileHooksReady.store(false, std::memory_order_release);
  g_ctx = &ctx;
  g_route2TextureTable = nullptr;
  area::configure_texture_table(nullptr);

  try {
    if (ctx.cfg.enableWaterOverlayRoute2) {
      g_route2TextureTable = validate_route2_texture_table(ctx);
      area::configure_texture_table(g_route2TextureTable);
      LOG_INFO("WATER_ROUTE2 native texture table validated={}",
               g_route2TextureTable != nullptr);
    }
    if (!g_hookInit) g_hookInit = new core::HookInit();
    g_loadAreaHook.create(reinterpret_cast<void*>(ctx.addrs.LoadArea),
                          reinterpret_cast<void*>(&detour_load_area));
    LOG_INFO("LoadArea hook created");

    g_renderTextureHook.create(reinterpret_cast<void*>(ctx.addrs.RenderTexture),
                               reinterpret_cast<void*>(&detour_render_texture));
    LOG_INFO("RenderTexture hook created");

    features::configure_resource_page_demand(nullptr);
    if (ctx.manifest && ctx.manifest->pvrDemand.enabled()) {
      const auto module = core::get_module_span(nullptr);
      const auto& runtime = ctx.manifest->pvrDemand;
      if (module && module->base &&
          matches_pattern_at_rva(*module, runtime.demand, runtime.signature)) {
        features::configure_resource_page_demand(reinterpret_cast<CResPvrDemandFn>(
            reinterpret_cast<std::uintptr_t>(module->base) + runtime.demand));
        LOG_INFO("Tile resource pages bound through CResPVR::Demand RVA 0x{:X} (PVRZ rain variants)",
                 runtime.demand);
      } else {
        LOG_WARN("CResPVR::Demand signature mismatch; PVRZ rain variants keep the engine's dry page");
      }
    }

    map_page_prewarm::configure(nullptr);
    (void)map_page_prewarm::configure_shadow(false, false, {});
    const bool fastInflate = kPvrLibdeflateBuilt && ctx.cfg.enablePvrLibdeflate;
    if (ctx.cfg.enablePvrLibdeflate && !kPvrLibdeflateBuilt) {
      LOG_WARN("PVR libdeflate requested but this DLL was built without it");
    }
    if ((fastInflate || ctx.cfg.enablePerformanceLogging || ctx.cfg.enableMapPagePrewarm ||
          ctx.cfg.enableMapPageOffframeProbe ||
          ctx.cfg.enableMapPageOffframeConsume || ctx.cfg.enableMapPagePrepare ||
          ctx.cfg.enableMapPagePreload) &&
        ctx.manifest) {
      try {
        if (ctx.cfg.enableMapPagePreload && !ctx.cfg.enableMapPagePrepare)
          throw std::runtime_error("B1.3 preloading requires B1 preparation");
        if (ctx.cfg.enableMapPagePrepare && (ctx.cfg.enableMapPagePrewarm ||
            ctx.cfg.enableMapPageOffframeProbe || ctx.cfg.enableMapPageOffframeConsume))
          throw std::runtime_error("B1 cannot run alongside the legacy map-page experiments");
        const auto module = core::get_module_span(nullptr);
        const auto& runtime = ctx.manifest->pvrDemand;
        if (!module || !module->base) {
          throw std::runtime_error("module unavailable");
        }
        if (!runtime.enabled()) {
          throw std::runtime_error("manifest has no CResPVR::Demand evidence");
        }
        if (!matches_pattern_at_rva(*module, runtime.demand, runtime.signature)) {
          throw std::runtime_error("CResPVR::Demand signature mismatch");
        }
        const auto moduleBase = reinterpret_cast<std::uintptr_t>(module->base);
        const auto demandEntry = reinterpret_cast<CResPvrDemandFn>(moduleBase + runtime.demand);
        map_page_prewarm::configure(demandEntry);
        CResPvrDemandFn resourceDemandEntry = nullptr;
        CResPvrReleaseFn cacheReleaseEntry = nullptr;
        CResFileOpenFn resourceFileOpenEntry = nullptr;
        const auto& boundary = runtime.decodeBoundary;
        const auto validateDecodeBoundary = [&] {
          if (!boundary.enabled() ||
              !matches_pattern_at_rva(*module, boundary.uncompress, boundary.uncompressSignature) ||
              !matches_pattern_at_rva(*module, runtime.demand + boundary.consumeWindowOffset,
                                      boundary.consumeWindowSignature)) {
            return false;
          }
          const auto call = moduleBase + runtime.demand + boundary.uncompressCallOffset;
          return boundary.consumeWindowOffset == boundary.uncompressCallOffset + 5u &&
              core::rel32_target_checked(reinterpret_cast<const void*>(call), 0xE8, 1, 5) ==
                  reinterpret_cast<void*>(moduleBase + boundary.uncompress);
        };
        if (ctx.cfg.enableMapPagePrepare ||
            (ctx.cfg.enableMapPageOffframeConsume && ctx.cfg.enablePerformanceLogging)) {
          const auto& lifecycle = runtime.lifecycleBoundary;
          if (!validateDecodeBoundary()) {
            throw std::runtime_error("PVR decode wrapper, call edge or consume window mismatch");
          }
          if (!lifecycle.enabled()) {
            throw std::runtime_error("manifest has no PVR lifecycle diagnostic boundary");
          }
          const auto resourceCallAddress = moduleBase + runtime.demand +
                                           boundary.resourceDemandCallOffset;
          const auto decodedResourceTarget = core::rel32_target_checked(
              reinterpret_cast<const void*>(resourceCallAddress), 0xE8, 1, 5);
          if (decodedResourceTarget !=
              reinterpret_cast<void*>(moduleBase + boundary.resourceDemand)) {
            throw std::runtime_error("CRes::Demand diagnostic call edge mismatch");
          }
          if (!matches_pattern_at_rva(*module, lifecycle.cacheRelease,
                                      lifecycle.cacheReleaseSignature)) {
            throw std::runtime_error("PVR cache-release signature mismatch");
          }
          if (!matches_pattern_at_rva(*module, lifecycle.resourceFileOpen,
                                      lifecycle.resourceFileOpenSignature)) {
            throw std::runtime_error("CRes file-open signature mismatch");
          }
          constexpr std::size_t kCacheEntryBytes =
              kPvrLifecycleCacheEntries * sizeof(void*);
          if (lifecycle.cacheEntryCount != kPvrLifecycleCacheEntries ||
              !core::is_read_write_non_executable_section(
                  *module, lifecycle.cacheEntries, kCacheEntryBytes) ||
              !core::is_writable_non_executable_memory(
                  reinterpret_cast<const void*>(moduleBase + lifecycle.cacheEntries),
                  kCacheEntryBytes)) {
            throw std::runtime_error("PVR cache table memory evidence mismatch");
          }
          const auto demandCacheReference = reinterpret_cast<const std::uint8_t*>(
              moduleBase + runtime.demand + lifecycle.cacheReferenceOffset);
          std::int32_t demandCacheDisplacement{};
          if (demandCacheReference[0] != 0x4C || demandCacheReference[1] != 0x8D ||
              demandCacheReference[2] != 0x35 ||
              !core::safe_read(demandCacheReference + 3, demandCacheDisplacement) ||
              reinterpret_cast<std::uintptr_t>(demandCacheReference + 7) +
                      demandCacheDisplacement !=
                  moduleBase + lifecycle.cacheEntries) {
            throw std::runtime_error("CResPVR::Demand cache reference mismatch");
          }
          const auto releaseCacheReference = reinterpret_cast<const std::uint8_t*>(
              moduleBase + lifecycle.cacheRelease +
              lifecycle.cacheReleaseReferenceOffset);
          std::int32_t releaseCacheDisplacement{};
          if (releaseCacheReference[0] != 0x48 || releaseCacheReference[1] != 0x8D ||
              releaseCacheReference[2] != 0x15 ||
              !core::safe_read(releaseCacheReference + 3, releaseCacheDisplacement) ||
              reinterpret_cast<std::uintptr_t>(releaseCacheReference + 7) +
                      releaseCacheDisplacement !=
                  moduleBase + lifecycle.cacheEntries) {
            throw std::runtime_error("PVR cache-release table reference mismatch");
          }
          const auto fileOpenCallAddress =
              moduleBase + boundary.resourceDemand +
              lifecycle.resourceFileOpenCallOffset;
          const auto decodedFileOpenTarget = core::rel32_target_checked(
              reinterpret_cast<const void*>(fileOpenCallAddress), 0xE8, 1, 5);
          if (decodedFileOpenTarget !=
              reinterpret_cast<void*>(moduleBase + lifecycle.resourceFileOpen)) {
            throw std::runtime_error("CRes file-open diagnostic call edge mismatch");
          }
          resourceDemandEntry = reinterpret_cast<CResPvrDemandFn>(decodedResourceTarget);
          cacheReleaseEntry = reinterpret_cast<CResPvrReleaseFn>(
              moduleBase + lifecycle.cacheRelease);
          resourceFileOpenEntry = reinterpret_cast<CResFileOpenFn>(
              decodedFileOpenTarget);
          g_pvrCacheEntries =
              reinterpret_cast<const void*>(moduleBase + lifecycle.cacheEntries);
          g_pvrUncompressExpectedReturn =
              moduleBase + runtime.demand + boundary.consumeWindowOffset;
        }
        if ((ctx.cfg.enableMapPageOffframeProbe ||
             ctx.cfg.enableMapPageOffframeConsume) &&
            ctx.cfg.enablePerformanceLogging) {
          const auto resourceDirectory =
              core::ConfigManager::config_path().parent_path() / "override";
          const bool shadowConfigured = map_page_prewarm::configure_shadow(
              true, ctx.cfg.enableMapPageOffframeConsume, resourceDirectory);
          if (ctx.cfg.enableMapPageOffframeConsume && !shadowConfigured) {
            throw std::runtime_error("off-frame consume worker unavailable");
          }
        }
        if (ctx.cfg.enableMapPagePrepare) {
          auto cache = ctx.cfg.mapPagePrepareCache;
          if (cache.empty()) throw std::runtime_error("B1 cache directory is not configured");
          if (cache.is_relative()) cache = core::ConfigManager::config_path().parent_path() / cache;
          core::PvrzExactInflate workerInflate = nullptr;
#ifdef IEE_ENABLE_PVR_LIBDEFLATE
          if (ctx.cfg.enableMapPagePrepareFastInflate) workerInflate = core::try_pvr_libdeflate;
#endif
          if (!map_page_prepare::configure(cache, workerInflate,
                                           ctx.cfg.ar1000MapPriorityHoldSeconds,
                                           ctx.cfg.enableAr1000MapDeferredPriority))
            throw std::runtime_error("B1 private cache/worker unavailable");
          g_pvrUncompressHook.create(
              reinterpret_cast<void*>(moduleBase + boundary.uncompress),
              reinterpret_cast<void*>(&detour_pvr_uncompress));
          g_pvrUncompressHook.enable();
        }
        if (ctx.cfg.enableMapPageOffframeConsume && ctx.cfg.enablePerformanceLogging) {
          g_pvrUncompressHook.create(
              reinterpret_cast<void*>(moduleBase + boundary.uncompress),
              reinterpret_cast<void*>(&detour_pvr_uncompress));
          g_pvrUncompressHook.enable();
          LOG_INFO(
              "Map page off-frame diagnostic consume installed at zlib RVA 0x{:X}; "
              "expected return RVA 0x{:X}, up to {} claims per area generation, strict native "
              "fallback",
              boundary.uncompress, runtime.demand + boundary.consumeWindowOffset,
              core::kMapPageConsumeMaximumClaimsPerGeneration);
          g_resDemandDiagnosticHook.create(
              reinterpret_cast<void*>(resourceDemandEntry),
              reinterpret_cast<void*>(&detour_res_demand_diagnostic));
          g_resDemandDiagnosticHook.enable();
          LOG_INFO(
              "Map page off-frame CRes::Demand diagnostic installed at RVA 0x{:X}; native "
              "return value and resource fields remain authoritative",
              boundary.resourceDemand);
          g_resFileOpenDiagnosticHook.create(
              reinterpret_cast<void*>(resourceFileOpenEntry),
              reinterpret_cast<void*>(&detour_res_file_open_diagnostic));
          g_resFileOpenDiagnosticHook.enable();
          LOG_INFO(
              "Map page B2c file-open diagnostic installed at RVA 0x{:X}; return value "
              "and GetLastError remain authoritative",
              runtime.lifecycleBoundary.resourceFileOpen);
          g_pvrCacheReleaseHook.create(
              reinterpret_cast<void*>(cacheReleaseEntry),
              reinterpret_cast<void*>(&detour_pvr_cache_release_diagnostic));
          g_pvrCacheReleaseHook.enable();
          LOG_INFO(
              "Map page B2c cache-release diagnostic installed at RVA 0x{:X}; {} cache "
              "entries are observed read-only",
              runtime.lifecycleBoundary.cacheRelease,
              runtime.lifecycleBoundary.cacheEntryCount);
        }
        if (ctx.cfg.enableMapPagePreload && ctx.cfg.enablePerformanceLogging) {
          g_resDemandDiagnosticHook.create(reinterpret_cast<void*>(resourceDemandEntry),
                                          reinterpret_cast<void*>(&detour_res_demand_diagnostic));
          g_resDemandDiagnosticHook.enable();
          g_resFileOpenDiagnosticHook.create(reinterpret_cast<void*>(resourceFileOpenEntry),
                                            reinterpret_cast<void*>(&detour_res_file_open_diagnostic));
          g_resFileOpenDiagnosticHook.enable();
          LOG_INFO("Map page B1.4 profiling enabled: proactive Demand only, resource/open timings; "
                   "B1.3 scheduling and budgets unchanged");
          if (ctx.cfg.enableMapPvrPhaseDiagnostics && map_page_prepare::target_area() == "AR1000") {
            // Steam BG2EE 2.7.3.0 override-file read edge in CRes::Demand.
            constexpr std::uintptr_t readRva = 0x4085D0;
            constexpr std::uintptr_t callOffset = 0x11E;
            constexpr auto signature =
                "48 83 EC 38 45 85 C0 75 07 33 C0 48 83 C4 38 C3 8B 49 08 "
                "4C 8D 4C 24 50 48 C7 44 24 20 00 00 00 00 FF 15 ? ? ? ? 85 C0";
            const auto call = moduleBase + boundary.resourceDemand + callOffset;
            try {
              if (!matches_pattern_at_rva(*module, readRva, signature) ||
                  core::rel32_target_checked(reinterpret_cast<const void*>(call), 0xE8, 1, 5) !=
                      reinterpret_cast<void*>(moduleBase + readRva)) {
                throw std::runtime_error("CRes override read boundary mismatch");
              }
              g_resFileReadDiagnosticHook.create(
                  reinterpret_cast<void*>(moduleBase + readRva),
                  reinterpret_cast<void*>(&detour_res_file_read_diagnostic));
              g_pvrOverlayReadReturn = call + 5;
              g_resFileReadDiagnosticHook.enable();
              LOG_INFO("Map PVR loading phases enabled for AR1000 override reads");
            } catch (const std::exception& error) {
              (void)g_resFileReadDiagnosticHook.remove();
              g_pvrOverlayReadReturn = 0;
              LOG_WARN("Map PVR loading phases unavailable: {}", error.what());
            }
          }
        }
        if (fastInflate && !g_pvrUncompressHook.original()) {
          try {
            if (!validateDecodeBoundary())
              throw std::runtime_error("PVR decode boundary mismatch");
            g_pvrUncompressHook.create(
                reinterpret_cast<void*>(moduleBase + boundary.uncompress),
                reinterpret_cast<void*>(&detour_pvr_uncompress));
            g_pvrUncompressExpectedReturn = moduleBase + runtime.demand + boundary.consumeWindowOffset;
            g_pvrUncompressHook.enable();
          } catch (const std::exception& error) {
            (void)g_pvrUncompressHook.remove();
            g_pvrUncompressExpectedReturn = 0;
            LOG_WARN("PVR libdeflate unavailable: {}", error.what());
          }
        }
        const bool fastInflateActive = fastInflate && g_pvrUncompressExpectedReturn != 0;
        if (fastInflateActive) LOG_INFO("PVR libdeflate enabled at the native Demand decode boundary");
        if (ctx.cfg.enablePerformanceLogging || ctx.cfg.enableMapPagePrepare || fastInflateActive) {
          g_pvrDemandHook.create(
              reinterpret_cast<void*>(demandEntry),
              reinterpret_cast<void*>(&detour_pvr_demand));
          g_pvrDemandHook.enable();
          LOG_INFO(
              "PVR demand telemetry hook installed at CResPVR::Demand RVA 0x{:X}; "
              "native calls remain authoritative",
              runtime.demand);
        }
        if (ctx.cfg.enableMapPagePreload) {
          auto bindings = ctx.cfg.mapPagePreloadBindings;
          if (bindings.is_relative())
            bindings = core::ConfigManager::config_path().parent_path() / bindings;
          if (!g_pvrCacheEntries || !map_page_preload::configure(
                  bindings, &demand_prepared_page, ctx.cfg.enableAr1000MapPreload30Fps))
            throw std::runtime_error("B1.3 requires B1, validated cache and preload bindings");
        }
        if (ctx.cfg.enableMapPagePrewarm) {
          if (ctx.cfg.enablePerformanceLogging) {
            LOG_INFO(
                "Map page prewarm prepared at manifested CResPVR::Demand RVA 0x{:X}; "
                "opt-in post-swap scheduler with native synchronous fallback",
                runtime.demand);
          } else {
            LOG_WARN(
                "Map page prewarm is enabled but inactive because PerformanceLogs=false; "
                "the first prototype requires deletion telemetry for its eviction guard");
          }
        }
        if (ctx.cfg.enableMapPageOffframeProbe && !ctx.cfg.enablePerformanceLogging) {
          LOG_WARN(
              "Map page shadow probe is enabled but inactive because PerformanceLogs=false; "
              "the probe requires demand correlation telemetry");
        }
        if (ctx.cfg.enableMapPageOffframeConsume && !ctx.cfg.enablePerformanceLogging) {
          LOG_WARN(
              "Map page off-frame bounded consume is enabled but inactive because "
              "PerformanceLogs=false; strict demand correlation is required");
        }
      } catch (const std::exception& error) {
        (void)g_pvrUncompressHook.remove();
        g_pvrUncompressExpectedReturn = 0;
        (void)g_resFileReadDiagnosticHook.remove();
        g_pvrOverlayReadReturn = 0;
        (void)g_resFileOpenDiagnosticHook.remove();
        (void)g_resDemandDiagnosticHook.remove();
        (void)g_pvrCacheReleaseHook.remove();
        (void)g_pvrDemandHook.remove();
        g_pvrCacheEntries = nullptr;
        map_page_preload::shutdown();
        map_page_prepare::shutdown();
        (void)map_page_prewarm::configure_shadow(false, false, {});
        map_page_prewarm::configure(nullptr);
        LOG_WARN("PVR demand phase telemetry unavailable: {}", error.what());
      } catch (...) {
        (void)g_pvrUncompressHook.remove();
        g_pvrUncompressExpectedReturn = 0;
        (void)g_resFileReadDiagnosticHook.remove();
        g_pvrOverlayReadReturn = 0;
        (void)g_resFileOpenDiagnosticHook.remove();
        (void)g_resDemandDiagnosticHook.remove();
        (void)g_pvrCacheReleaseHook.remove();
        (void)g_pvrDemandHook.remove();
        g_pvrCacheEntries = nullptr;
        map_page_preload::shutdown();
        map_page_prepare::shutdown();
        (void)map_page_prewarm::configure_shadow(false, false, {});
        map_page_prewarm::configure(nullptr);
        LOG_WARN("PVR demand phase telemetry unavailable: unknown installation error");
      }
    }

    g_areaCompositionMode = AreaCompositionMode::None;
    g_nativeOcclusionProbeHookEnabled = false;
    g_nativeOcclusionProbeLoggingEnabled = false;
    g_nativeOcclusionBridgeEnabled = false;
    g_nativeOcclusionTextureApi = {};
    g_nativeFxSurfacePools = nullptr;
    // The selector must also work with all map diagnostics/preparation disabled.
    // Its guarded Demand interceptor is independent of those optional features.
    if ((ctx.cfg.enableSelectorX4 || ctx.cfg.enableGameplayMenusX4) && !g_pvrDemandHook.original()) {
      const auto module = core::get_module_span(nullptr);
      const auto& runtime = ctx.manifest->pvrDemand;
      if (!module || !runtime.enabled() ||
          !matches_pattern_at_rva(*module, runtime.demand, runtime.signature))
        throw std::runtime_error("Selector x4 requires the manifested PVR Demand boundary");
      g_pvrDemandHook.create(
          reinterpret_cast<void*>(reinterpret_cast<std::uintptr_t>(module->base) + runtime.demand),
          reinterpret_cast<void*>(&detour_pvr_demand));
      g_pvrDemandHook.enable();
      LOG_INFO("Selector x4 native PVR Demand startup hook installed");
    }

    g_effectAnimationHooksEnabled = false;
    g_effectAnimationTextureApi = {};
    g_itemIconHooksEnabled = false;
    g_itemIconTextureApi = {};
    g_spriteShaderScopePrepared = false;
    g_spriteShaderScopeActive = false;
    g_groundItemVidCellRenderReturn = 0;
    g_nativeShaderTone = static_cast<int>(game::ShaderTone::None);
    g_forcedFpSpriteQueueDepth = 0;
    g_paperdollProbeReady = false;
    g_paperdollHDReady = false;
    g_paperdollTextureApi = {};
    g_paperdollProbeModuleBase = 0;
    if (prepare_area_animation_composition_hooks(ctx)) {
      g_areaCompositionMode = AreaCompositionMode::Registry;
    } else if (prepare_am0205e_composition_hooks(ctx)) {
      g_areaCompositionMode = AreaCompositionMode::AM0205EPrototype;
    }
    g_effectAnimationHooksEnabled = prepare_effect_animation_composition_hooks(ctx);
    g_creatureSpriteHooksEnabled = prepare_creature_sprite_composition_hooks(ctx);
    g_itemIconHooksEnabled = prepare_item_icon_composition_hooks(ctx);
    const auto descriptionModule = core::get_module_span(nullptr);
    const bool itemDescriptionReady = item_description_x4::ready() && descriptionModule &&
        validate_area_animation_runtime(ctx, "Item description x4") &&
        ctx.manifest->itemIcons.enabled &&
        matches_pattern_at_rva(*descriptionModule, ctx.manifest->itemIcons.vidCellRender,
                               ctx.manifest->itemIcons.vidCellRenderSignature);
    g_spriteShaderScopePrepared = prepare_sprite_shader_scope_hooks(ctx);
    // Native UI observation must work with the user's fpSprite/fpSELECT styling
    // disabled. Validate the owner/common entries without enabling D7 styling.
    g_paperdollProbeReady = prepare_paperdoll_ui_probe(ctx);
    const bool hasBridgeTarget =
        g_areaCompositionMode == AreaCompositionMode::Registry ||
        g_creatureSpriteHooksEnabled || g_effectAnimationHooksEnabled;
    if (ctx.cfg.enableNativeOcclusionBridge && hasBridgeTarget) {
      g_nativeOcclusionBridgeEnabled = validate_native_occlusion_bridge_runtime(ctx);
      if (g_nativeOcclusionBridgeEnabled) {
        LOG_INFO(
            "Native occlusion phase1 A/B bridge prepared: native FX alpha "
            "capture plus transient GPU visibility composition; disabled packs and "
            "non-xN draws remain native");
      }
    } else if (ctx.cfg.enableNativeOcclusionBridge) {
      LOG_WARN(
          "Native occlusion phase1 bridge not prepared: no registry-backed area "
          "animation, creature or effect xN path is active");
    }
    const bool circusVeilFadeReady = ctx.cfg.enableBridgeTransitionPreview && ctx.draw.DrawColor &&
        ctx.manifest && ctx.manifest->areaAnimations.vidCellRenderTexture;
    if (g_areaCompositionMode != AreaCompositionMode::None || g_effectAnimationHooksEnabled ||
        g_creatureSpriteHooksEnabled || g_itemIconHooksEnabled ||
        g_spriteShaderScopePrepared || itemDescriptionReady || circusVeilFadeReady) {
      try {
        struct QueuedHook {
          void* address;
          void (*finish)(void*) noexcept;
        };
        std::vector<QueuedHook> queuedHooks;
        const auto activate = [&](auto& hook) {
          if (!ctx.cfg.enableBatchedStartupHooks) {
            hook.enable();
            return;
          }
          using HookType = std::remove_reference_t<decltype(hook)>;
          queuedHooks.push_back({&hook, [](void* address) noexcept {
            static_cast<HookType*>(address)->finish_queued_enable();
          }});
          hook.queue_enable();
        };
        const auto module = core::get_module_span(nullptr);
        if (!module || !ctx.manifest) throw std::runtime_error("module or manifest unavailable");
        const auto moduleBase = reinterpret_cast<std::uintptr_t>(module->base);
        if (g_paperdollProbeReady || g_paperdollHDReady) {
          g_paperdollProbeModuleBase = moduleBase;
        }
        const auto& runtime = ctx.manifest->areaAnimations;
        g_vidCellRenderTextureHook.create(
            reinterpret_cast<void*>(moduleBase + runtime.vidCellRenderTexture),
            reinterpret_cast<void*>(&detour_vid_cell_render_texture));
        activate(g_vidCellRenderTextureHook);
        if (g_creatureSpriteHooksEnabled && runtime.multipartTextureQuad && runtime.multipartTextureQuadCall &&
            matches_pattern_at_rva(*module, runtime.multipartTextureQuad, runtime.multipartTextureQuadSignature) &&
            core::rel32_target_checked(module->base + runtime.multipartTextureQuadCall, 0xE8, 1, 5) ==
                module->base + runtime.multipartTextureQuad) {
          try {
            g_multipartTextureQuadHook.create(
                reinterpret_cast<void*>(moduleBase + runtime.multipartTextureQuad),
                reinterpret_cast<void*>(&detour_multipart_texture_quad));
            g_multipartTextureQuadHook.enable();
            g_multipartTextureQuadReturn = moduleBase + runtime.multipartTextureQuadCall + 5;
            LOG_INFO("MPFIX v16 native multipart texture quad installed RVA 0x{:X}",
                     runtime.multipartTextureQuad);
          } catch (...) {
            (void)g_multipartTextureQuadHook.remove();
            g_multipartTextureQuadReturn = 0;
            LOG_WARN("MPFIX v16 native multipart texture quad unavailable; individual HD parts retained");
          }
        }
        if (g_itemIconHooksEnabled || g_spriteShaderScopePrepared || g_paperdollProbeReady ||
            g_paperdollHDReady || itemDescriptionReady) {
          const auto& itemRuntime = ctx.manifest->itemIcons;
          g_itemVidCellCommonRenderTextureHook.create(
              reinterpret_cast<void*>(moduleBase + itemRuntime.vidCellCommonRenderTexture),
              reinterpret_cast<void*>(&detour_item_vid_cell_common_render_texture));
          activate(g_itemVidCellCommonRenderTextureHook);
          g_itemVidCellRenderHook.create(
              reinterpret_cast<void*>(moduleBase + itemRuntime.vidCellRender),
              reinterpret_cast<void*>(&detour_item_vid_cell_render));
          activate(g_itemVidCellRenderHook);
          LOG_INFO(
              "CVidCell owner/common scopes prepared: Render RVA 0x{:X}, "
              "common RVA 0x{:X}, item-x2={}, D7-x1={}, paperdollProbe={}, paperdollQ3m={}",
              itemRuntime.vidCellRender, itemRuntime.vidCellCommonRenderTexture,
              g_itemIconHooksEnabled, g_spriteShaderScopePrepared, g_paperdollProbeReady, g_paperdollHDReady);
        }
        if (g_areaCompositionMode != AreaCompositionMode::None) {
          g_gameStaticRenderBamHook.create(
              reinterpret_cast<void*>(moduleBase + runtime.gameStaticRenderBam),
              reinterpret_cast<void*>(&detour_game_static_render_bam));
          activate(g_gameStaticRenderBamHook);
          LOG_INFO("{} high-level composition scope prepared",
                   g_areaCompositionMode == AreaCompositionMode::Registry
                       ? "Area-animation x4 registry"
                       : "AM0205E x4");
        }
        if (g_effectAnimationHooksEnabled) {
          const auto& effectRuntime = ctx.manifest->effectAnimations;
          g_effectFxLockHook.create(
              reinterpret_cast<void*>(moduleBase + effectRuntime.infinityFxLock),
              reinterpret_cast<void*>(&detour_effect_fx_lock));
          activate(g_effectFxLockHook);
          g_effectFxRenderBamHook.create(
              reinterpret_cast<void*>(moduleBase + effectRuntime.infinityFxRenderBam),
              reinterpret_cast<void*>(&detour_effect_fx_render_bam));
          activate(g_effectFxRenderBamHook);
          install_ground_fx_hook(ctx, *module);
          if (g_effectStreamHooksPrepared) {
            activate(g_effectCellConstructHook); activate(g_effectCellDestructHook);
            activate(g_effectVvcConfigureHook); activate(g_effectVvcSequenceHook);
            activate(g_effectDestroyGameHook); activate(g_effectDeleteContextHook);
          }
          g_projectileFxRenderHook.create(
              reinterpret_cast<void*>(moduleBase + effectRuntime.infinityFxRender),
              reinterpret_cast<void*>(&detour_projectile_fx_render));
          activate(g_projectileFxRenderHook);
          g_projectileBamRenderHook.create(
              reinterpret_cast<void*>(moduleBase + effectRuntime.projectileBamRender),
              reinterpret_cast<void*>(&detour_projectile_bam_render));
          activate(g_projectileBamRenderHook);
          g_vvcVidCellRenderHook.create(
              reinterpret_cast<void*>(moduleBase + effectRuntime.vvcVidCellRender),
              reinterpret_cast<void*>(&detour_vvc_vid_cell_render));
          activate(g_vvcVidCellRenderHook);
          LOG_INFO(
              "Effect animation x4 owner scopes prepared: CProjectileBAM::Render RVA "
              "0x{:X} (CVidCell +0x{:X}), CVEFVidCell::Render RVA 0x{:X} "
              "(CVidCell +0x{:X}), final CInfinity::FXRender RVA 0x{:X}",
              effectRuntime.projectileBamRender, effectRuntime.projectileVidCell,
              effectRuntime.vvcVidCellRender, effectRuntime.vvcVidCell,
              effectRuntime.infinityFxRender);
        }
        if (g_creatureSpriteHooksEnabled || g_effectAnimationHooksEnabled ||
            (g_areaCompositionMode == AreaCompositionMode::Registry && g_areaLightingHooksEnabled)) {
          g_vidPaletteRealizeHook.create(
              reinterpret_cast<void*>(moduleBase + runtime.vidPaletteRealize),
              reinterpret_cast<void*>(&detour_vid_palette_realize));
          activate(g_vidPaletteRealizeHook);
          if (g_paperdollProbeReady) {
            LOG_INFO("P7_UI_PROBE ready: 81 whitelisted paperdoll resources only; native palette/draw trace; paletteLimit=64 drawLimit=128; no render-state writes");
          }
          if (g_paperdollHDReady) {
            LOG_INFO("P7_Q3M ready: 81 whitelisted paperdoll resources only; palette captured in native Render scope; UI x2/Nearest/native Bitmap; world filter unchanged");
          }
        }
        for (std::size_t index = 0; index < g_additionalCreatureHooks.size(); ++index) {
          if (!g_additionalCreatureEnabled[index]) continue;
          constexpr std::array<MonsterRenderFn, 10> detours{{
              detour_additional_creature_render<0>, detour_additional_creature_render<1>,
              detour_additional_creature_render<2>, detour_additional_creature_render<3>,
              detour_additional_creature_render<4>, detour_additional_creature_render<5>,
              detour_additional_creature_render<6>, detour_additional_creature_render<7>,
              detour_additional_creature_render<8>, detour_additional_creature_render<9>}};
          const auto& entry = runtime.additionalCreatureRenders[index];
          g_additionalCreatureHooks[index].create(reinterpret_cast<void*>(moduleBase + entry.render),
              reinterpret_cast<void*>(detours[index]));
          activate(g_additionalCreatureHooks[index]);
          LOG_INFO("Creature sprite native owner {} scope prepared at RVA {:X}", entry.owner, entry.render);
        }
        if (g_creatureSpriteCharacterHookEnabled || g_spriteShaderScopePrepared) {
          g_characterRenderHook.create(
              reinterpret_cast<void*>(moduleBase + runtime.characterRender),
              reinterpret_cast<void*>(&detour_character_render));
          activate(g_characterRenderHook);
          LOG_INFO(
              "Creature Character owner scope prepared: Render RVA 0x{:X}, "
              "xN={}, D7-x1={}",
              runtime.characterRender, g_creatureSpriteCharacterHookEnabled,
              g_spriteShaderScopePrepared);
        }
        if (g_creatureSpriteMonsterHookEnabled || g_spriteShaderScopePrepared) {
          g_monsterRenderHook.create(
              reinterpret_cast<void*>(moduleBase + runtime.monsterRender),
              reinterpret_cast<void*>(&detour_monster_render));
          activate(g_monsterRenderHook);
          LOG_INFO(
              "Creature Monster owner scope prepared: Render RVA 0x{:X}, "
              "xN={}, D7-x1={}",
              runtime.monsterRender, g_creatureSpriteMonsterHookEnabled,
              g_spriteShaderScopePrepared);
        }
        if (g_creatureSpriteMonsterIcewindHookEnabled ||
            g_spriteShaderScopePrepared) {
          g_monsterIcewindRenderHook.create(
              reinterpret_cast<void*>(moduleBase + runtime.monsterIcewindRender),
              reinterpret_cast<void*>(&detour_monster_icewind_render));
          activate(g_monsterIcewindRenderHook);
          LOG_INFO(
              "Creature MonsterIcewind owner scope prepared: Render RVA 0x{:X}, "
              "xN={}, D7-x1={}",
              runtime.monsterIcewindRender,
              g_creatureSpriteMonsterIcewindHookEnabled,
              g_spriteShaderScopePrepared);
        }
        if (g_creatureSpriteMonsterQuadrantHookEnabled) {
          g_monsterQuadrantRenderHook.create(
              reinterpret_cast<void*>(moduleBase + runtime.monsterQuadrantRender),
              reinterpret_cast<void*>(&detour_monster_quadrant_render));
          activate(g_monsterQuadrantRenderHook);
          LOG_INFO(
              "Creature MonsterQuadrant owner scope prepared: Render RVA 0x{:X}, "
              "cells +0x{:X}, count +0x{:X}, stride 0x{:X}",
              runtime.monsterQuadrantRender, runtime.multipartCurrentCells,
              runtime.monsterQuadrantPartCount, runtime.vidCellStride);
        }
        if (g_creatureSpriteMultiNewHookEnabled) {
          g_multiNewRenderHook.create(
              reinterpret_cast<void*>(moduleBase + runtime.multiNewRender),
              reinterpret_cast<void*>(&detour_multi_new_render));
          activate(g_multiNewRenderHook);
          LOG_INFO(
              "Creature MultiNew owner scope prepared: Render RVA 0x{:X}, "
              "cells +0x{:X}, count +0x{:X}, stride 0x{:X}",
              runtime.multiNewRender, runtime.multipartCurrentCells,
              runtime.multiNewPartCount, runtime.vidCellStride);
          LOG_INFO("MDR1 diagnostic v1 armed: performanceLogging={}, "
                   "MultiNew entry calls=1,2,3,32,128,512; native cell samples=18 "
                   "per CVidCell/palette hook; first stack depth<=12",
                   ctx.cfg.enablePerformanceLogging);
        }
        if (g_creatureSpriteMonsterMultiHookEnabled) {
          g_monsterMultiRenderHook.create(
              reinterpret_cast<void*>(moduleBase + runtime.monsterMultiRender),
              reinterpret_cast<void*>(&detour_monster_multi_render));
          activate(g_monsterMultiRenderHook);
          LOG_INFO("Creature MonsterMulti owner scope prepared: Render RVA 0x{:X}, "
                   "cells +0x{:X}, count +0x{:X}, stride 0x{:X}; registered multi_new IDs, catalog-owner=5",
                   runtime.monsterMultiRender, runtime.multipartCurrentCells,
                   runtime.monsterMultiPartCount, runtime.vidCellStride);
          LOG_INFO("MDR1 metadata prefetch queued: {} shards; frame payloads remain lazy",
                   creature_sprite_x2::prefetch_mdr1_metadata());
        }
        if (!queuedHooks.empty()) {
          // The game is waiting at the startup barrier. A failed apply can
          // enable a subset. Mark all entries for the existing rollback.
          const auto status = core::HookStartupProfile::measure(
              &core::HookStartupProfile::applyQueued, [] { return MH_ApplyQueued(); });
          for (const auto& entry : queuedHooks) entry.finish(entry.address);
          if (status != MH_OK) throw std::runtime_error(MH_StatusToString(status));
          LOG_INFO("Startup MinHook composition batch: {} hooks", queuedHooks.size());
        }
        LOG_INFO("CVidCell high-level composition dispatcher installed");
      } catch (const std::exception& error) {
        (void)g_characterRenderHook.remove();
        (void)g_monsterRenderHook.remove();
        for (auto& hook : g_additionalCreatureHooks) (void)hook.remove();
        (void)g_monsterIcewindRenderHook.remove();
        (void)g_monsterQuadrantRenderHook.remove();
        (void)g_multiNewRenderHook.remove();
        (void)g_monsterMultiRenderHook.remove();
        (void)g_projectileBamRenderHook.remove();
        remove_effect_stream_hooks();
        (void)g_vvcVidCellRenderHook.remove();
        (void)g_projectileFxRenderHook.remove(); remove_effect_surface_hooks();
        (void)g_gameStaticRenderBamHook.remove();
        (void)g_vidPaletteRealizeHook.remove();
        (void)g_vidCellRenderTextureHook.remove();
        (void)g_multipartTextureQuadHook.remove();
        g_multipartTextureQuadReturn = 0;
        (void)g_itemVidCellRenderHook.remove();
        (void)g_itemVidCellCommonRenderTextureHook.remove();
        g_areaAnimationTextureApi = {};
        g_effectAnimationTextureApi = {};
        g_itemIconTextureApi = {};
        g_am0205eTextureApi = {};
        g_creatureSpriteTextureApi = {};
        g_creatureSpriteHooksEnabled = false;
        g_creatureSpriteCharacterHookEnabled = false;
        g_creatureSpriteMonsterHookEnabled = false;
        g_creatureSpriteMonsterIcewindHookEnabled = false;
        g_creatureSpriteMonsterQuadrantHookEnabled = false;
        g_creatureSpriteMultiNewHookEnabled = false;
        g_creatureSpriteMonsterMultiHookEnabled = false;
        g_effectAnimationHooksEnabled = false;
        g_itemIconHooksEnabled = false;
        g_spriteShaderScopePrepared = false;
        g_spriteShaderScopeActive = false;
        g_groundItemVidCellRenderReturn = 0;
        g_creatureSpritePaletteReturn = 0;
        g_areaCompositionMode = AreaCompositionMode::None;
        g_nativeOcclusionBridgeEnabled = false;
        g_nativeOcclusionTextureApi = {};
        g_nativeFxSurfacePools = nullptr;
        LOG_WARN("High-level composition hooks could not be installed: {}",
                 error.what());
      } catch (...) {
        (void)g_characterRenderHook.remove();
        (void)g_monsterRenderHook.remove();
        for (auto& hook : g_additionalCreatureHooks) (void)hook.remove();
        (void)g_monsterIcewindRenderHook.remove();
        (void)g_monsterQuadrantRenderHook.remove();
        (void)g_multiNewRenderHook.remove();
        (void)g_monsterMultiRenderHook.remove();
        (void)g_projectileBamRenderHook.remove();
        remove_effect_stream_hooks();
        (void)g_vvcVidCellRenderHook.remove();
        (void)g_projectileFxRenderHook.remove(); remove_effect_surface_hooks();
        (void)g_gameStaticRenderBamHook.remove();
        (void)g_vidPaletteRealizeHook.remove();
        (void)g_vidCellRenderTextureHook.remove();
        (void)g_multipartTextureQuadHook.remove();
        g_multipartTextureQuadReturn = 0;
        (void)g_itemVidCellRenderHook.remove();
        (void)g_itemVidCellCommonRenderTextureHook.remove();
        g_areaAnimationTextureApi = {};
        g_effectAnimationTextureApi = {};
        g_itemIconTextureApi = {};
        g_am0205eTextureApi = {};
        g_creatureSpriteTextureApi = {};
        g_creatureSpriteHooksEnabled = false;
        g_creatureSpriteCharacterHookEnabled = false;
        g_creatureSpriteMonsterHookEnabled = false;
        g_creatureSpriteMonsterIcewindHookEnabled = false;
        g_creatureSpriteMonsterQuadrantHookEnabled = false;
        g_creatureSpriteMultiNewHookEnabled = false;
        g_creatureSpriteMonsterMultiHookEnabled = false;
        g_effectAnimationHooksEnabled = false;
        g_itemIconHooksEnabled = false;
        g_spriteShaderScopePrepared = false;
        g_spriteShaderScopeActive = false;
        g_groundItemVidCellRenderReturn = 0;
        g_creatureSpritePaletteReturn = 0;
        g_areaCompositionMode = AreaCompositionMode::None;
        g_nativeOcclusionBridgeEnabled = false;
        g_nativeOcclusionTextureApi = {};
        g_nativeFxSurfacePools = nullptr;
        LOG_WARN("High-level composition hooks could not be installed");
      }
    }

    if (ctx.cfg.enableNativeOcclusionProbe || g_nativeOcclusionBridgeEnabled) {
      if (g_areaCompositionMode == AreaCompositionMode::None &&
          !g_creatureSpriteHooksEnabled && !g_effectAnimationHooksEnabled) {
        LOG_WARN(
            "Native occlusion phase0 probe not installed: no xN area-animation, "
            "creature or effect composition path is active");
      } else {
        try {
          const auto module = core::get_module_span(nullptr);
          if (!module || !module->base || !ctx.manifest) {
            throw std::runtime_error("module or manifest unavailable");
          }
          const auto& runtime = ctx.manifest->areaAnimations;
          if (!runtime.infinityFxRenderClippingPolys ||
              runtime.infinityFxRenderClippingPolysSignature.empty()) {
            throw std::runtime_error("manifest has no FXRenderClippingPolys evidence");
          }
          if (!matches_pattern_at_rva(
                  *module, runtime.infinityFxRenderClippingPolys,
                  runtime.infinityFxRenderClippingPolysSignature)) {
            throw std::runtime_error("FXRenderClippingPolys signature mismatch");
          }
          const auto moduleBase = reinterpret_cast<std::uintptr_t>(module->base);
          g_infinityFxRenderClippingPolysHook.create(
              reinterpret_cast<void*>(moduleBase + runtime.infinityFxRenderClippingPolys),
              reinterpret_cast<void*>(&detour_infinity_fx_render_clipping_polys));
          g_infinityFxRenderClippingPolysHook.enable();
          g_nativeOcclusionProbeHookEnabled = true;
          g_nativeOcclusionProbeLoggingEnabled = ctx.cfg.enableNativeOcclusionProbe;
          if (g_nativeOcclusionBridgeEnabled) {
            LOG_INFO(
                "Native occlusion phase1 hook installed at "
                "CInfinity::FXRenderClippingPolys RVA 0x{:X}; exact pre/post FX "
                "visibility capture enabled",
                runtime.infinityFxRenderClippingPolys);
          } else {
            LOG_INFO(
                "Native occlusion phase0 probe installed at "
                "CInfinity::FXRenderClippingPolys RVA 0x{:X}; metadata only, no "
                "pixel or render-state changes",
                runtime.infinityFxRenderClippingPolys);
          }
        } catch (const std::exception& error) {
          (void)g_infinityFxRenderClippingPolysHook.remove();
          g_nativeOcclusionProbeHookEnabled = false;
          g_nativeOcclusionProbeLoggingEnabled = false;
          g_nativeOcclusionBridgeEnabled = false;
          g_nativeOcclusionTextureApi = {};
          g_nativeFxSurfacePools = nullptr;
          LOG_ERROR("Native occlusion hook disabled: {}", error.what());
        } catch (...) {
          (void)g_infinityFxRenderClippingPolysHook.remove();
          g_nativeOcclusionProbeHookEnabled = false;
          g_nativeOcclusionProbeLoggingEnabled = false;
          g_nativeOcclusionBridgeEnabled = false;
          g_nativeOcclusionTextureApi = {};
          g_nativeFxSurfacePools = nullptr;
          LOG_ERROR("Native occlusion hook disabled: unknown installation error");
        }
      }
    }

    install_projectile_motion(ctx);
    install_beam_motion(ctx);
    install_chain_motion(ctx);
    install_vertical_strike_trace(ctx);

    if (ctx.manifest && ctx.manifest->worldOverlay.enabled) {
      try {
        const auto module = core::get_module_span(nullptr);
        if (!module || !module->base) throw std::runtime_error("module unavailable");
        const auto& runtime = ctx.manifest->worldOverlay;
        const bool exactMatch = matches_pattern_at_rva(
            *module, runtime.gameAreaRender, runtime.gameAreaRenderSignature);
        if (!exactMatch &&
            !core::confirm_pattern_with_patched_prologue(
                nullptr, runtime.gameAreaRender, runtime.gameAreaRenderSignature)) {
          throw std::runtime_error("CGameArea::Render signature mismatch");
        }
        if (!exactMatch) {
          LOG_WARN(
              "CGameArea::Render prologue is already detoured; validated the remaining "
              "manifest signature before chaining the world-overlay hook");
        }
        if (!matches_pattern_at_rva(*module, runtime.drawFlushGl,
                                    runtime.drawFlushGlSignature)) {
          throw std::runtime_error("DrawFlush_GL signature mismatch");
        }
        const auto moduleBase = reinterpret_cast<std::uintptr_t>(module->base);
        g_drawFlushGl = reinterpret_cast<DrawFlushGlFn>(moduleBase + runtime.drawFlushGl);
        g_gameAreaRenderHook.create(
            reinterpret_cast<void*>(moduleBase + runtime.gameAreaRender),
            reinterpret_cast<void*>(&detour_game_area_render));
        g_gameAreaRenderHook.enable();
        fog_fade::install(*module);
        if (ctx.cfg.enableBridgeTransitionPreview) {
          install_area_map_rectangle_hook(*module, runtime);
          configure_bridge_framing(*module, runtime);
          const bool movementAvailable = install_bridge_movement_hooks(*module, runtime);
          if (runtime.infinityRender &&
              matches_pattern_at_rva(*module, runtime.infinityRender, runtime.infinityRenderSignature)) {
            try {
              g_infinityGroundRenderHook.create(
                  reinterpret_cast<void*>(moduleBase + runtime.infinityRender),
                  reinterpret_cast<void*>(&detour_infinity_ground_render));
              g_infinityGroundRenderHook.enable();
              install_adalon_hook(*module, runtime);
              install_circus_ground_shadows_hook(*module, runtime);
              if (movementAvailable) {
                install_vine_presentation_hooks(*module, runtime);
                install_vine_render_zoomed_hook(*module, runtime);
              }
              const auto& lookup = ctx.manifest->effectAnimations.chainMotion;
              if (runtime.infGameParty && lookup.lookupObject &&
                  matches_pattern_at_rva(*module, lookup.lookupObject, lookup.lookupObjectSignature)) {
                g_parasiteObjectLookup =
                    reinterpret_cast<ChainObjectLookupFn>(moduleBase + lookup.lookupObject);
              }
              LOG_INFO("AR1504 TRAP01 and AR2806 VINE 3 ground overlay hook installed");
            } catch (const std::exception& error) {
              remove_adalon_hook();
              (void)g_infinityGroundShadowsHook.remove();
              (void)g_infinityGroundRenderHook.remove();
              LOG_WARN("Map event ground overlay hook unavailable: {}", error.what());
            }
          }
        }
        (void)map_terrain::install(ctx);
        LOG_INFO(
            "AR1300 bridge map-overlay hook installed at CGameArea::Render RVA "
            "0x{:X}; scaled map framebuffer below, all screen UI above",
            runtime.gameAreaRender);
      } catch (const std::exception& error) {
        remove_vine_presentation_hooks();
        remove_adalon_hook();
        (void)g_infinityGroundShadowsHook.remove();
        (void)g_infinityGroundRenderHook.remove();
        (void)g_areaMapRectangleHook.remove();
        fog_fade::remove();
        (void)g_gameAreaRenderHook.remove();
        g_drawFlushGl = nullptr;
        LOG_ERROR("AR1300 bridge transition disabled: world-overlay hook failed ({})",
                  error.what());
      } catch (...) {
        remove_vine_presentation_hooks();
        remove_adalon_hook();
        (void)g_infinityGroundShadowsHook.remove();
        (void)g_infinityGroundRenderHook.remove();
        (void)g_areaMapRectangleHook.remove();
        fog_fade::remove();
        (void)g_gameAreaRenderHook.remove();
        g_drawFlushGl = nullptr;
        LOG_ERROR("AR1300 bridge transition disabled: world-overlay hook failed");
      }
    }

    if (ctx.draw.DrawColorTone) {
      try {
        g_drawColorToneHook.create(reinterpret_cast<void*>(ctx.draw.DrawColorTone),
                                   reinterpret_cast<void*>(&detour_draw_color_tone));
        g_drawColorToneHook.enable();
        g_spriteShaderScopeActive = g_spriteShaderScopePrepared;
        LOG_INFO("DrawColorTone hook installed");
        if (g_spriteShaderScopeActive) {
          LOG_INFO(
              "D7 x1 sprite routing active: owner-scoped neutral draws queue fpSprite; "
              "native fpSELECT and CreatureHD fpDraw priority are preserved");
        }
      } catch (const std::exception& e) {
        g_spriteShaderScopeActive = false;
        ctx.cfg.enableWaterEffect = false;
        ctx.cfg.enableDebugHotkeys = false;
        if (g_spriteShaderScopePrepared) {
          LOG_ERROR("D7 x1 sprite routing disabled: DrawColorTone hook failed ({})",
                    e.what());
        }
        LOG_ERROR(
            "Water effect disabled: DrawColorTone hook installation failed ({}); a coherent "
            "world-view transform cannot be published safely. Tile upscaling remains enabled.",
            e.what());
      } catch (...) {
        g_spriteShaderScopeActive = false;
        ctx.cfg.enableWaterEffect = false;
        ctx.cfg.enableDebugHotkeys = false;
        if (g_spriteShaderScopePrepared) {
          LOG_ERROR(
              "D7 x1 sprite routing disabled: DrawColorTone hook failed with an "
              "unknown error");
        }
        LOG_ERROR(
            "Water effect disabled: DrawColorTone hook installation failed with an unknown "
            "error; a coherent world-view transform cannot be published safely. Tile "
            "upscaling remains enabled.");
      }
    } else {
      g_spriteShaderScopeActive = false;
      ctx.cfg.enableWaterEffect = false;
      ctx.cfg.enableDebugHotkeys = false;
      LOG_ERROR(
          "Water effect disabled: DrawColorTone was not resolved; a coherent world-view "
          "transform cannot be published safely. Tile upscaling remains enabled.");
    }

    g_loadAreaHook.enable();
    LOG_INFO("LoadArea hook enabled");

    g_renderTextureHook.enable();
    g_tileHooksReady.store(true, std::memory_order_release);
    LOG_INFO("RenderTexture hook enabled");
    if (itemDescriptionReady && g_itemVidCellRenderHook.original())
      item_description_x4::install(ctx);

    LOG_INFO("All hooks installed successfully");
    LOG_INFO("LoadArea: 0x{:X}", ctx.addrs.LoadArea);
    LOG_INFO("RenderTexture: 0x{:X}", ctx.addrs.RenderTexture);
    LOG_INFO("RenderTexture hook enabled - will detect upscaled textures automatically");

    install_map_zoom_pacing(ctx);
    install_creature_pose_prefetch_hooks(ctx);
    return true;
  } catch (const std::exception& e) {
    LOG_ERROR("Exception during hook installation: {}", e.what());
    uninstall_map_zoom_pacing();
    map_terrain::remove();
    bridge::configure_rift_framing({});
    remove_bridge_movement_hooks();
    g_tileHooksReady.store(false, std::memory_order_release);
    remove_adalon_hook();
    (void)g_infinityGroundShadowsHook.remove();
    (void)g_infinityGroundRenderHook.remove();
    (void)g_areaMapRectangleHook.remove();
    fog_fade::remove();
    (void)g_gameAreaRenderHook.remove();
    g_drawFlushGl = nullptr;
    (void)g_drawColorToneHook.remove();
    (void)g_characterRenderHook.remove();
    (void)g_monsterRenderHook.remove();
    for (auto& hook : g_additionalCreatureHooks) (void)hook.remove();
    (void)g_monsterIcewindRenderHook.remove();
    (void)g_monsterQuadrantRenderHook.remove();
    (void)g_multiNewRenderHook.remove();
    (void)g_monsterMultiRenderHook.remove();
    (void)g_projectileBamRenderHook.remove();
    remove_effect_stream_hooks();
    (void)g_vvcVidCellRenderHook.remove();
    (void)g_projectileFxRenderHook.remove(); remove_effect_surface_hooks();
    (void)g_gameStaticRenderBamHook.remove();
    (void)g_infinityFxRenderClippingPolysHook.remove();
    (void)g_vidPaletteRealizeHook.remove();
    (void)g_vidCellRenderTextureHook.remove();
    (void)g_multipartTextureQuadHook.remove();
    g_multipartTextureQuadReturn = 0;
    (void)g_itemVidCellRenderHook.remove();
    (void)g_itemVidCellCommonRenderTextureHook.remove();
    (void)g_pvrUncompressHook.remove();
    g_pvrUncompressExpectedReturn = 0;
    (void)g_resFileReadDiagnosticHook.remove();
    g_pvrOverlayReadReturn = 0;
    (void)g_resFileOpenDiagnosticHook.remove();
    (void)g_resDemandDiagnosticHook.remove();
    (void)g_pvrCacheReleaseHook.remove();
    (void)g_pvrDemandHook.remove();
    g_pvrCacheEntries = nullptr;
    map_page_prewarm::shutdown();
    map_page_preload::shutdown();
    map_page_prepare::shutdown();
    (void)g_renderTextureHook.remove();
    (void)g_loadAreaHook.remove();
    g_areaCompositionMode = AreaCompositionMode::None;
    g_nativeOcclusionProbeHookEnabled = false;
    g_nativeOcclusionProbeLoggingEnabled = false;
    g_nativeOcclusionBridgeEnabled = false;
    g_nativeOcclusionTextureApi = {};
    g_nativeFxSurfacePools = nullptr;
    g_areaAnimationTextureApi = {};
    g_effectAnimationTextureApi = {};
    g_itemIconTextureApi = {};
    g_am0205eTextureApi = {};
    g_creatureSpriteTextureApi = {};
    g_creatureSpriteHooksEnabled = false;
    g_creatureSpriteCharacterHookEnabled = false;
    g_creatureSpriteMonsterHookEnabled = false;
    g_creatureSpriteMonsterIcewindHookEnabled = false;
    g_creatureSpriteMonsterQuadrantHookEnabled = false;
    g_creatureSpriteMultiNewHookEnabled = false;
    g_creatureSpriteMonsterMultiHookEnabled = false;
    g_effectAnimationHooksEnabled = false;
    g_itemIconHooksEnabled = false;
    g_spriteShaderScopePrepared = false;
    g_spriteShaderScopeActive = false;
    g_groundItemVidCellRenderReturn = 0;
    g_creatureSpritePaletteReturn = 0;
    area::configure_texture_table(nullptr);
    g_ctx = nullptr;
    delete g_hookInit;
    g_hookInit = nullptr;
    return false;
  } catch (...) {
    LOG_ERROR("Unknown exception during hook installation");
    uninstall_map_zoom_pacing();
    map_terrain::remove();
    bridge::configure_rift_framing({});
    remove_bridge_movement_hooks();
    remove_adalon_hook();
    (void)g_infinityGroundShadowsHook.remove();
    (void)g_infinityGroundRenderHook.remove();
    (void)g_areaMapRectangleHook.remove();
    fog_fade::remove();
    (void)g_gameAreaRenderHook.remove();
    g_drawFlushGl = nullptr;
    (void)g_drawColorToneHook.remove();
    (void)g_characterRenderHook.remove();
    (void)g_monsterRenderHook.remove();
    for (auto& hook : g_additionalCreatureHooks) (void)hook.remove();
    (void)g_monsterIcewindRenderHook.remove();
    (void)g_monsterQuadrantRenderHook.remove();
    (void)g_multiNewRenderHook.remove();
    (void)g_monsterMultiRenderHook.remove();
    (void)g_projectileBamRenderHook.remove();
    remove_effect_stream_hooks();
    (void)g_vvcVidCellRenderHook.remove();
    (void)g_projectileFxRenderHook.remove(); remove_effect_surface_hooks();
    (void)g_gameStaticRenderBamHook.remove();
    (void)g_infinityFxRenderClippingPolysHook.remove();
    (void)g_vidPaletteRealizeHook.remove();
    (void)g_vidCellRenderTextureHook.remove();
    (void)g_multipartTextureQuadHook.remove();
    g_multipartTextureQuadReturn = 0;
    (void)g_itemVidCellRenderHook.remove();
    (void)g_itemVidCellCommonRenderTextureHook.remove();
    (void)g_pvrUncompressHook.remove();
    g_pvrUncompressExpectedReturn = 0;
    (void)g_resFileReadDiagnosticHook.remove();
    g_pvrOverlayReadReturn = 0;
    (void)g_resFileOpenDiagnosticHook.remove();
    (void)g_resDemandDiagnosticHook.remove();
    (void)g_pvrCacheReleaseHook.remove();
    (void)g_pvrDemandHook.remove();
    g_pvrCacheEntries = nullptr;
    map_page_prewarm::shutdown();
    map_page_preload::shutdown();
    map_page_prepare::shutdown();
    (void)g_renderTextureHook.remove();
    (void)g_loadAreaHook.remove();
    g_areaCompositionMode = AreaCompositionMode::None;
    g_nativeOcclusionProbeHookEnabled = false;
    g_nativeOcclusionProbeLoggingEnabled = false;
    g_nativeOcclusionBridgeEnabled = false;
    g_nativeOcclusionTextureApi = {};
    g_nativeFxSurfacePools = nullptr;
    g_areaAnimationTextureApi = {};
    g_effectAnimationTextureApi = {};
    g_itemIconTextureApi = {};
    g_am0205eTextureApi = {};
    g_creatureSpriteTextureApi = {};
    g_creatureSpriteHooksEnabled = false;
    g_creatureSpriteCharacterHookEnabled = false;
    g_creatureSpriteMonsterHookEnabled = false;
    g_creatureSpriteMonsterIcewindHookEnabled = false;
    g_creatureSpriteMonsterQuadrantHookEnabled = false;
    g_creatureSpriteMultiNewHookEnabled = false;
    g_creatureSpriteMonsterMultiHookEnabled = false;
    g_effectAnimationHooksEnabled = false;
    g_itemIconHooksEnabled = false;
    g_spriteShaderScopePrepared = false;
    g_spriteShaderScopeActive = false;
    g_groundItemVidCellRenderReturn = 0;
    g_creatureSpritePaletteReturn = 0;
    area::configure_texture_table(nullptr);
    g_ctx = nullptr;
    delete g_hookInit;
    g_hookInit = nullptr;
    return false;
  }
}

void uninstall_all() noexcept {
  remove_creature_pose_prefetch_hooks();
  uninstall_map_zoom_pacing();
  map_terrain::remove();
  bridge::configure_rift_framing({});
  remove_bridge_movement_hooks();
  g_tileHooksReady.store(false, std::memory_order_release);
  item_description_x4::remove();
  try {
    LOG_INFO("Uninstalling all hooks...");
  } catch (...) {
  }

  remove_adalon_hook();
  (void)g_infinityGroundShadowsHook.remove();
  (void)g_infinityGroundRenderHook.remove();
  (void)g_areaMapRectangleHook.remove();
  fog_fade::remove();
  (void)g_gameAreaRenderHook.remove();
  g_drawFlushGl = nullptr;
  (void)g_drawColorToneHook.remove();
  (void)g_characterRenderHook.remove();
  (void)g_monsterRenderHook.remove();
  for (auto& hook : g_additionalCreatureHooks) (void)hook.remove();
  (void)g_monsterIcewindRenderHook.remove();
  (void)g_monsterQuadrantRenderHook.remove();
  (void)g_multiNewRenderHook.remove();
  (void)g_monsterMultiRenderHook.remove();
  (void)g_projectileBamRenderHook.remove();
  remove_effect_stream_hooks();
  (void)g_vvcVidCellRenderHook.remove();
  (void)g_projectileFxRenderHook.remove(); remove_effect_surface_hooks();
  (void)g_gameStaticRenderBamHook.remove();
  (void)g_infinityFxRenderClippingPolysHook.remove();
  (void)g_vidPaletteRealizeHook.remove();
  (void)g_vidCellRenderTextureHook.remove();
    (void)g_multipartTextureQuadHook.remove();
    g_multipartTextureQuadReturn = 0;
  (void)g_itemVidCellRenderHook.remove();
  (void)g_itemVidCellCommonRenderTextureHook.remove();
  (void)g_pvrUncompressHook.remove();
  g_pvrUncompressExpectedReturn = 0;
  (void)g_resFileReadDiagnosticHook.remove();
  g_pvrOverlayReadReturn = 0;
  (void)g_resFileOpenDiagnosticHook.remove();
  (void)g_resDemandDiagnosticHook.remove();
  (void)g_pvrCacheReleaseHook.remove();
  (void)g_pvrDemandHook.remove();
  g_pvrCacheEntries = nullptr;
  map_page_prewarm::shutdown();
  map_page_preload::shutdown();
  map_page_prepare::shutdown();
  (void)g_renderTextureHook.remove();
  (void)g_loadAreaHook.remove();

  native_occlusion_bridge::shutdown();
  area_animation_x4::forget_engine_textures();
  item_icon_x2::forget_engine_textures();
  paperdoll_q3m::forget_engine_textures();
  creature_sprite_x2::forget_engine_textures();
  am0205e_x4::forget_engine_textures();
  g_areaAnimationTextureApi = {};
  g_effectAnimationTextureApi = {};
  g_itemIconTextureApi = {};
  g_am0205eTextureApi = {};
  g_creatureSpriteTextureApi = {};
  g_creatureSpriteHooksEnabled = false;
  g_creatureSpriteCharacterHookEnabled = false;
  g_creatureSpriteMonsterHookEnabled = false;
  g_creatureSpriteMonsterIcewindHookEnabled = false;
  g_creatureSpriteMonsterQuadrantHookEnabled = false;
  g_creatureSpriteMultiNewHookEnabled = false;
  g_creatureSpriteMonsterMultiHookEnabled = false;
  g_effectAnimationHooksEnabled = false;
  g_itemIconHooksEnabled = false;
  g_spriteShaderScopePrepared = false;
  g_spriteShaderScopeActive = false;
  g_groundItemVidCellRenderReturn = 0;
  g_creatureSpritePaletteReturn = 0;
  g_areaCompositionMode = AreaCompositionMode::None;
  g_nativeOcclusionProbeHookEnabled = false;
  g_nativeOcclusionProbeLoggingEnabled = false;
  g_nativeOcclusionBridgeEnabled = false;
  g_nativeOcclusionTextureApi = {};
  g_nativeFxSurfacePools = nullptr;

  area::configure_texture_table(nullptr);
  g_ctx = nullptr;
  delete g_hookInit;
  g_hookInit = nullptr;

  try {
    LOG_INFO("Hook cleanup complete");
  } catch (...) {
  }
}

void prepare_for_shutdown() noexcept {
  disable_creature_pose_prefetch_hooks();
  item_description_x4::disable();
  g_tileHooksReady.store(false, std::memory_order_release);
  // Quiesce engine entry points before dependent frame/GL hooks and shared
  // state are torn down. MinHook itself stays initialized until
  // uninstall_all(), after every MinHook-backed subsystem has removed its
  // hooks.
  g_spriteShaderScopeActive = false;
  g_nativeShaderTone = static_cast<int>(game::ShaderTone::None);
  g_forcedFpSpriteQueueDepth = 0;
  (void)g_bridgeGroundClickHook.disable();
  (void)g_bridgeWalkUpdateHook.disable();
  (void)g_vineRenderZoomedHook.disable();
  (void)g_vineFloatingTextRenderHook.disable();
  (void)g_vineTileStateHook.disable();
  (void)g_infinityGroundShadowsHook.disable();
  (void)g_infinityGroundRenderHook.disable();
  g_adalonSpriteFilterReady = false;
  g_selectionModule = nullptr;
  (void)g_selectionMarkerHook.disable();
  (void)g_selectionMarkerDrawHook.disable();
  (void)g_selectionProjectionHook.disable();
  (void)g_selectionPackedFlushHook.disable();
  (void)g_selectionFloatFlushHook.disable();
  (void)g_adalonSpriteRenderHook.disable();
  (void)g_circusVisualCellHook.disable();
  (void)g_areaMapRectangleHook.disable();
  fog_fade::disable();
  (void)g_gameAreaRenderHook.disable();
  map_terrain::disable();
  (void)g_drawColorToneHook.disable();
  (void)g_characterRenderHook.disable();
  (void)g_monsterRenderHook.disable();
  for (auto& hook : g_additionalCreatureHooks) (void)hook.disable();
  (void)g_monsterIcewindRenderHook.disable();
  (void)g_monsterQuadrantRenderHook.disable();
  (void)g_multiNewRenderHook.disable();
  (void)g_monsterMultiRenderHook.disable();
  (void)g_effectCellConstructHook.disable(); (void)g_effectCellDestructHook.disable();
  (void)g_effectVvcConfigureHook.disable(); (void)g_effectVvcSequenceHook.disable();
  (void)g_effectDestroyGameHook.disable(); (void)g_effectDeleteContextHook.disable();
  effect_animation_x4::release_gpu(g_effectAnimationTextureApi);
  (void)g_projectileBamRenderHook.disable();
  (void)g_chainTrailEmitHook.disable();
  g_chainObjectLookup = nullptr;
  g_chainTrailEmitReturn = 0;
  g_chainSurfaceCalls = {};
  for (auto& hook : g_beamRenderHooks) (void)hook.disable();
  g_beamGroundOffset = nullptr;
  g_beamRenderContracts = {};
  (void)g_skyStrikeTraceRenderHook.disable();
  g_skyStrikeTraceFxReturn = 0;
  (void)g_vvcVidCellRenderHook.disable();
  (void)g_projectileLitFxPrepHook.disable();
  (void)g_projectileFxPrepHook.disable();
  g_projectileMotionContract = {};
  (void)g_projectileFxRenderHook.disable();
  (void)g_effectFxLockHook.disable(); (void)g_effectFxRenderBamHook.disable();
  (void)g_groundFxClippedHook.disable();
  (void)g_gameStaticRenderBamHook.disable();
  (void)g_infinityFxRenderClippingPolysHook.disable();
  (void)g_vidPaletteRealizeHook.disable();
  (void)g_vidCellRenderTextureHook.disable();
  (void)g_multipartTextureQuadHook.disable();
  g_multipartTextureQuadReturn = 0;
  (void)g_itemVidCellRenderHook.disable();
  (void)g_itemVidCellCommonRenderTextureHook.disable();
  (void)g_pvrUncompressHook.disable();
  g_pvrUncompressExpectedReturn = 0;
  (void)g_resFileOpenDiagnosticHook.disable();
  (void)g_resDemandDiagnosticHook.disable();
  (void)g_pvrCacheReleaseHook.disable();
  (void)g_pvrDemandHook.disable();
  g_pvrCacheEntries = nullptr;
  map_page_prewarm::shutdown();
  map_page_preload::shutdown();
  map_page_prepare::shutdown();
  (void)g_renderTextureHook.disable();
  (void)g_loadAreaHook.disable();
  area::configure_texture_table(nullptr);
  g_ctx = nullptr;
}

std::optional<water_route2::Match> route2_water_overlay_match(
    unsigned texture, int width, int height) noexcept {
  return g_ctx && g_route2TextureTable && g_ctx->cfg.enableWaterOverlayRoute2
             ? area::route2_water_overlay_match(*g_ctx, texture, width, height,
                                                g_route2TextureTable)
             : std::optional<water_route2::Match>{};
}

std::optional<bool> game_nearest_neighbour_scaling() noexcept {
  if (!g_ctx || !g_ctx->manifest) return std::nullopt;
  const auto offset = g_ctx->manifest->infGameNearestNeighbourScaling;
  const auto* infGame =
      static_cast<const std::byte*>(g_ctx->infGame.load(std::memory_order_relaxed));
  int nearest = 0;
  if (!offset || !infGame || !core::safe_read(infGame + offset, nearest) ||
      (nearest != 0 && nearest != 1)) {
    return std::nullopt;
  }
  return nearest != 0;
}

bool is_active() {
  // The RenderTexture hook is intentionally disabled on standard-resolution
  // areas while the DLL, area hooks, and shader features remain active.
  return g_ctx != nullptr;
}

void retry_shader_probe_install() noexcept {
  try {
    if (g_ctx) install_shader_probes_once();
  } catch (...) {
    // A frame boundary must never depend on optional shader-probe setup.
  }
}

void on_post_swap() noexcept {
  try {
    if (g_ctx) {
      map_page_prewarm::on_post_swap(*g_ctx);
      if (g_ctx->cfg.enableMapPagePreload &&
          g_nativeAreaLoadDepth.load(std::memory_order_acquire) == 0)
        map_page_preload::on_post_swap(*g_ctx, g_pvrCacheEntries, read_world_active() > 0);
    }
  } catch (...) {
    // Optional scheduling must never escape through the presentation ABI.
  }
}

static void log_projectile_positions(unsigned long long epoch, long long ticks, bool success) {
  auto& trace = g_projectilePositionTrace;
  if (!trace.count()) return;
  const auto frequency = frame::clock_frequency();
  trace.swap(epoch, ticks, frequency, read_world_active(), success);
  if (!trace.ready_to_publish(ticks, frequency)) return;
  for (std::size_t i = 0; i < trace.count(); ++i) {
    auto& capture = trace.capture(i);
    if (capture.published) continue;
    LOG_INFO("PROJECTILE_POSITION_BEGIN id={} resref={} frequency={} bufferedSwaps={} overflow={} droppedOwners={}",
             capture.id, kProjectileTraceResources[static_cast<std::size_t>(capture.sequence)],
             frequency, capture.rowCount, capture.overflow, trace.dropped_owners());
    if (capture.sequence == kChainFrontTraceResource)
      LOG_INFO("PROJECTILE_CHAIN_FRONT id={} objectId={}", capture.id,
               static_cast<std::int32_t>(capture.instance - 1));
    for (std::size_t row = 0; row < capture.rowCount; ++row) {
      const auto& sample = capture.rows[row];
      if (!sample.draws) continue;
      const auto& pos = sample.position;
      LOG_INFO("PROJECTILE_POSITION_ROW id={} epoch={} qpc={} drawQpc={} active={} "
               "worldValid={} x={} y={} z={} anchorX={} anchorY={} drawX={} drawY={} "
               "motionDx={} motionDy={} motionDz={} bounds={},{},{},{} "
               "draws={} conflict={} swapOk={} chainFinished={}",
               capture.id, sample.epoch, sample.swapTicks, sample.drawTicks, sample.worldActive,
               pos.worldValid, pos.world[0], pos.world[1], pos.world[2],
               pos.anchorX, pos.anchorY, pos.renderX, pos.renderY,
               pos.motionDx, pos.motionDy, pos.motionDz,
               sample.drawBounds[0], sample.drawBounds[1], sample.drawBounds[2], sample.drawBounds[3],
               sample.draws, sample.conflictingDraws, sample.swapOk, pos.chainFinished);
      if (sample.segmentCount) {
        std::string anchors;
        for (std::size_t segment = 0; segment < sample.segmentCount; ++segment) {
          const auto& [x, y] = sample.segmentAnchors[segment];
          if (!anchors.empty()) anchors.push_back(';');
          anchors += std::to_string(x);
          anchors.push_back(',');
          anchors += std::to_string(y);
        }
        LOG_INFO("PROJECTILE_SEGMENTS id={} epoch={} anchors={} truncated={}",
                 capture.id, sample.epoch, anchors, sample.segmentCount < sample.draws);
      }
    }
    LOG_INFO("PROJECTILE_POSITION_END id={}", capture.id);
    capture.published = true;
  }
  trace.recycle_published();
}

void on_effect_swap(unsigned long long epoch, long long ticks, bool success) noexcept {
  try {
    if (success) {
      const auto frequency = frame::clock_frequency();
      area_animation_x4::record_entry_presentation(epoch, ticks, frequency);
      creature_sprite_x2::observe_pose_presentation(epoch, ticks, frequency);
    }
    effect_animation_x4::observe_gpu_retirements(g_effectAnimationTextureApi);
    effect_animation_x4::note_swap(epoch, ticks, success, read_world_active());
    log_projectile_positions(epoch, ticks, success);
    if (!g_ctx || !g_spimpfrPresentationTrace.count()) return;
    const auto frequency = frame::clock_frequency();
    g_spimpfrPresentationTrace.swap(epoch, ticks, frequency, read_world_active(), success);
    if (!g_spimpfrPresentationTrace.ready_to_publish(ticks, frequency)) return;
    for (std::size_t i = 0; i < g_spimpfrPresentationTrace.count(); ++i) {
      auto& c = g_spimpfrPresentationTrace.capture(i);
      if (c.published) continue;
      LOG_INFO("SPIMPFR_PRESENT_BEGIN id={} instance=0x{:X} generation={} sequence={} "
               "frequency={} rows={} overflow={} droppedOwners={} stage=swap-returned",
               c.id, c.instance, c.generation, c.sequence, c.frequency, c.rowCount,
               c.overflow, g_spimpfrPresentationTrace.dropped_owners());
      for (std::size_t row = 0; row < c.rowCount; ++row) {
        const auto& p = c.rows[row];
        LOG_INFO("SPIMPFR_PRESENT_ROW id={} epoch={} qpc={} drawQpc={} active={} owner={} "
                 "draws={} nativeSlot={} phase={} backing={} hd={} masked={} texture={} size={}x{} conflict={} swapOk={}",
                 c.id, p.epoch, p.swapTicks, p.drawTicks, p.worldActive, p.ownerSeen,
                 p.draws, p.nativeSlot, p.phase, p.backing, p.hd, p.masked, p.texture,
                 p.width, p.height, p.conflictingDraws, p.swapOk);
      }
      LOG_INFO("SPIMPFR_PRESENT_END id={} rows={}; repeated presentation of one phase is "
               "normal above30Hz or during pause; inspect QPC phase holds/skips/backing/fallback",
               c.id, c.rowCount);
      c.published = true;
    }
  } catch (...) {
    // Diagnostic failure must never affect presentation or animation timing.
  }
}
}  // namespace iee::hooks
