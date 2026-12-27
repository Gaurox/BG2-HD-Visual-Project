#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <functional>
#include <limits>
#include <optional>
#include <string>
#include <string_view>

namespace iee::game {
// Validated native texture descriptor ABI; RVAs remain per-build below.
struct TextureDescriptorLayout {
  static constexpr std::size_t count = 512, stride = 0x28;
  static constexpr std::size_t name = 0, width = 4, height = 8, deletePending = 0x0D;
};
enum class BranchInstructionKind : std::uint8_t {
  CallRel32,
  JmpRel32,
};

struct BranchInstructionDesc {
  const char* name{};
  std::size_t offset{};
  BranchInstructionKind kind{BranchInstructionKind::CallRel32};
  std::uint8_t opcode{};
  std::size_t displacementOffset{};
  std::size_t instructionSize{};
  bool required{true};

  [[nodiscard]] constexpr bool validate() const noexcept {
    return name != nullptr && name[0] != '\0' && instructionSize > displacementOffset;
  }
};

struct PatternSet {
  std::string_view loadArea{};
  std::string_view renderTexture{};
};

struct ReferenceRvas {
  std::uintptr_t loadArea{};
  std::uintptr_t renderTexture{};
};

// Optional, static evidence for the render-thread-only decoded-PVR handoff.
// Nothing calls or patches this boundary until a consuming prototype validates
// both the unique uncompress wrapper and the native post-decode field/upload
// window on the positively identified build.
struct PvrDecodeBoundary {
  std::size_t resourceDemandCallOffset{};
  std::uintptr_t resourceDemand{};
  std::size_t uncompressCallOffset{};
  std::uintptr_t uncompress{};
  std::string_view uncompressSignature{};
  std::size_t consumeWindowOffset{};
  std::string_view consumeWindowSignature{};

  [[nodiscard]] constexpr bool enabled() const noexcept {
    return resourceDemandCallOffset != 0 && resourceDemand != 0 &&
           uncompressCallOffset != 0 && uncompress != 0 &&
           !uncompressSignature.empty() && consumeWindowOffset != 0 &&
           !consumeWindowSignature.empty();
  }

  [[nodiscard]] constexpr bool validate() const noexcept {
    const bool empty = resourceDemandCallOffset == 0 && resourceDemand == 0 &&
                       uncompressCallOffset == 0 && uncompress == 0 &&
                       uncompressSignature.empty() && consumeWindowOffset == 0 &&
                       consumeWindowSignature.empty();
    return empty || enabled();
  }
};

// Optional Phase 3e-B2c evidence for observing the native PVR cache and the
// file-open boundary nested in CRes::Demand. These RVAs are diagnostic only:
// runtime code may read stable pointer identities and hook function entries,
// but must never edit cache slots or native resource fields.
struct PvrLifecycleBoundary {
  std::size_t cacheReferenceOffset{};
  std::uintptr_t cacheEntries{};
  std::size_t cacheEntryCount{};
  std::uintptr_t cacheRelease{};
  std::string_view cacheReleaseSignature{};
  std::size_t cacheReleaseReferenceOffset{};
  std::size_t resourceFileOpenCallOffset{};
  std::uintptr_t resourceFileOpen{};
  std::string_view resourceFileOpenSignature{};

  [[nodiscard]] constexpr bool enabled() const noexcept {
    return cacheReferenceOffset != 0 && cacheEntries != 0 && cacheEntryCount != 0 &&
           cacheRelease != 0 && !cacheReleaseSignature.empty() &&
           cacheReleaseReferenceOffset != 0 && resourceFileOpenCallOffset != 0 &&
           resourceFileOpen != 0 && !resourceFileOpenSignature.empty();
  }

  [[nodiscard]] constexpr bool validate() const noexcept {
    const bool empty = cacheReferenceOffset == 0 && cacheEntries == 0 &&
                       cacheEntryCount == 0 && cacheRelease == 0 &&
                       cacheReleaseSignature.empty() && cacheReleaseReferenceOffset == 0 &&
                       resourceFileOpenCallOffset == 0 && resourceFileOpen == 0 &&
                       resourceFileOpenSignature.empty();
    return empty || (enabled() && cacheEntryCount == 128);
  }
};

// Optional CResPVR::Demand target. Diagnostics use the entry signature alone;
// Phase 3e-B consumers additionally require the exact decoded-PVR boundary.
struct PvrDemandRuntime {
  std::uintptr_t demand{};
  std::string_view signature{};
  PvrDecodeBoundary decodeBoundary{};
  PvrLifecycleBoundary lifecycleBoundary{};

  [[nodiscard]] constexpr bool enabled() const noexcept {
    return demand != 0 && !signature.empty();
  }

  [[nodiscard]] constexpr bool validate() const noexcept {
    return (demand == 0) == signature.empty() && decodeBoundary.validate() &&
           lifecycleBoundary.validate() &&
           (!decodeBoundary.enabled() || enabled()) &&
           (!lifecycleBoundary.enabled() || (enabled() && decodeBoundary.enabled()));
  }
};

struct RuntimeOffsets {
  std::uintptr_t vidTileResource{};
  std::uintptr_t tisLinearTilesFlag{};
  std::uintptr_t tisHeaderTileDimension{};
  std::uintptr_t infGameVisibleArea{};
  std::uintptr_t infGameAreas{};
  std::uintptr_t infGameAreaMaster{};
};

// CGameStatic stores its drawing Y, while registry-v3 occurrences use the raw ARE coordinate.
// Widen the subtraction so a malformed object cannot trigger signed overflow in the render hook.
[[nodiscard]] constexpr std::optional<std::int32_t> area_animation_are_y(
    std::int32_t drawingY, std::int32_t height) noexcept {
  const auto rawY = static_cast<std::int64_t>(drawingY) - static_cast<std::int64_t>(height);
  if (rawY < (std::numeric_limits<std::int32_t>::min)() ||
      rawY > (std::numeric_limits<std::int32_t>::max)()) {
    return std::nullopt;
  }
  return static_cast<std::int32_t>(rawY);
}

// Optional high-level CGameStatic/CVidCell composition bridge used by external
// area-animation runtime packs. Every RVA, object offset and signature is tied
// to one positively identified executable manifest.
struct AdditionalCreatureRender {
  std::uintptr_t render{}, vtable{};
  std::uint32_t owner{};
  std::uintptr_t alternateVtable{};
  std::uint32_t alternateOwner{};
  bool composite{};
  std::string_view signature{};
};
struct AreaAnimationRuntime {
  bool enabled{};
  std::uintptr_t gameStaticRenderBam{};
  std::uintptr_t vidCellRenderTexture{};
  std::uintptr_t drawDeleteTexture{};
  std::uintptr_t drawGenTexture{};
  std::uintptr_t drawGetRenderer{};
  std::uintptr_t texImage{};
  std::uintptr_t glTextureState{};
  std::uintptr_t glTextureTable{};
  std::array<std::uintptr_t, 3> glTextureTableReferences{};
  std::uintptr_t glTextureSecondarySelectorReference{};
  std::uintptr_t realizedPalette{};
  std::uintptr_t vidPaletteRealize{};
  std::uintptr_t vidPaletteRealizeCallsite{};
  std::uintptr_t nativeTextureFormat{};
  std::uintptr_t nativeTextureType{};
  std::uintptr_t gameStaticResref{};
  std::uintptr_t gameStaticCurrentFrame{};
  std::uintptr_t gameStaticCurrentSequence{};
  // Optional generic-monster and Icewind-monster creature-sprite scopes for
  // the same high-level CVidCell bridge. BG2EE animation families 0x7000 and
  // 0xE000 use these distinct subclasses.
  std::uintptr_t monsterRender{};
  std::uintptr_t monsterIcewindRender{};
  std::uintptr_t monsterAnimationId{};
  std::uintptr_t monsterCurrentCell{};
  // Optional layered-character scope. BG2EE animation families 0x5000/0x6000
  // use this subclass. characterCurrentCell selects the body CVidCell;
  // characterOverlayCells select weapon, offhand/shield, and helmet cells.
  std::uintptr_t characterRender{};
  std::uintptr_t characterCurrentCell{};
  std::array<std::uintptr_t, 3> characterOverlayCells{};
  std::uintptr_t vidCellPalette{};
  std::uintptr_t vidCellResref{};
  std::uintptr_t vidCellCurrentFrame{};
  std::uintptr_t vidCellCurrentSequence{};
  std::array<std::string_view, 15> signatures{};
  // Position and height of the animated object, in pixels, inside CGameStatic.
  //
  // Found by static analysis of CGameStatic::RenderBam: its fog-of-war gate computes the
  // visibility cell as (drawingY - height) / 64 * areaWidthInTiles + positionX / 64, bounded by
  // the area's cell count. Runtime observation confirms that drawingY is ARE.y + ARE.height;
  // the hook therefore subtracts height to recover the registry's raw ARE y coordinate.
  //
  // OPTIONAL by design: a build without them keeps the historical behaviour of matching a
  // replacement texture on the resref alone, so a registry that binds a variant to a position
  // simply finds no match and the engine renders its own BAM.
  //
  // Appended after `signatures` rather than grouped with the other CGameStatic offsets because
  // this manifest is built from a positional initializer list: appending is the only edit that
  // cannot silently shift the RVAs that follow it.
  std::uintptr_t gameStaticPositionX{};
  std::uintptr_t gameStaticPositionY{};
  std::uintptr_t gameStaticHeight{};
  // Optional phase-0 diagnostic hook. It observes the native WED clipping pass
  // without altering its arguments, result, surface, or the subsequent draw.
  // Kept as an appended pair because this aggregate uses positional initializers.
  std::uintptr_t infinityFxRenderClippingPolys{};
  std::string_view infinityFxRenderClippingPolysSignature{};
  // Optional phase-1 bridge evidence. The OpenGL FX allocator keeps two
  // 0x30-byte CPU staging-pool descriptors here; the manifested LEA reference
  // must resolve to the exact data address before any alpha is observed.
  std::uintptr_t fxSurfacePool{};
  std::uintptr_t fxSurfacePoolReference{};
  std::string_view fxSurfacePoolReferenceSignature{};
  // Optional multipart creature owners. Kept appended because this aggregate
  // has positional initializers. Both classes expose a pointer to a contiguous
  // CVidCell array and render one cell per native part.
  std::uintptr_t monsterQuadrantRender{};
  std::string_view monsterQuadrantRenderSignature{};
  std::uintptr_t monsterQuadrantPartCount{};
  std::uintptr_t multiNewRender{};
  std::string_view multiNewRenderSignature{};
  std::uintptr_t multiNewPartCount{};
  std::uintptr_t multipartCurrentCells{};
  std::uintptr_t vidCellStride{};
  // Firkraag uses native MonsterMulti despite its INI/catalog MultiNew label.
  // Separate evidence: do not replace MultiNew's distinct Render/layout.
  std::uintptr_t monsterMultiRender{};
  std::string_view monsterMultiRenderSignature{};
  std::uintptr_t monsterMultiPartCount{};

  // Generic Monster::Render submits body, optional extra cell, then equipment
  // into ONE FX surface. BG2EE 2.7.3 evidence: 0x32DB02..0x32DB64.
  // Each pointer is gated by its corresponding native int32 enable flag.
  std::array<std::uintptr_t, 2> monsterCompositeCells{};
  std::array<std::uintptr_t, 2> monsterCompositeEnabled{};
  std::array<AdditionalCreatureRender, 10> additionalCreatureRenders{};
  std::uintptr_t additionalCreatureRenderSlot{};
  // CVidCell::RenderTexture's regular clipped quad, with a logical UV origin.
  std::uintptr_t multipartTextureQuad{};
  std::uintptr_t multipartTextureQuadCall{};
  std::string_view multipartTextureQuadSignature{};

  [[nodiscard]] constexpr bool validate() const noexcept {
    if (!enabled) return true;
    if (!gameStaticRenderBam || !vidCellRenderTexture || !drawDeleteTexture ||
        !drawGenTexture || !drawGetRenderer || !texImage || !glTextureState ||
        !glTextureTable || !glTextureTableReferences[0] ||
        !glTextureTableReferences[1] || !glTextureTableReferences[2] ||
        !glTextureSecondarySelectorReference ||
        !realizedPalette || !vidPaletteRealize || !vidPaletteRealizeCallsite ||
        !nativeTextureFormat || nativeTextureType != nativeTextureFormat + sizeof(std::uint32_t) ||
        !gameStaticResref || !gameStaticCurrentFrame || !gameStaticCurrentSequence ||
        !monsterRender || !monsterIcewindRender || !monsterAnimationId ||
        !monsterCurrentCell ||
        !characterRender || !characterCurrentCell || !characterOverlayCells[0] ||
        !characterOverlayCells[1] || !characterOverlayCells[2] || !vidCellPalette ||
        !vidCellResref || !vidCellCurrentFrame || !vidCellCurrentSequence) {
      return false;
    }
    for (const auto signature : signatures) {
      if (signature.empty()) return false;
    }
    const bool hasAnyPositionOffset =
        gameStaticPositionX || gameStaticPositionY || gameStaticHeight;
    const bool hasCompletePositionOffsets =
        gameStaticPositionX && gameStaticPositionY && gameStaticHeight;
    if (hasAnyPositionOffset && !hasCompletePositionOffsets) return false;
    const bool hasClippingProbeRva = infinityFxRenderClippingPolys != 0;
    const bool hasClippingProbeSignature = !infinityFxRenderClippingPolysSignature.empty();
    if (hasClippingProbeRva != hasClippingProbeSignature) return false;
    const bool hasAnyFxSurfaceEvidence =
        fxSurfacePool || fxSurfacePoolReference || !fxSurfacePoolReferenceSignature.empty();
    const bool hasCompleteFxSurfaceEvidence =
        fxSurfacePool && fxSurfacePoolReference && !fxSurfacePoolReferenceSignature.empty();
    if (hasAnyFxSurfaceEvidence && !hasCompleteFxSurfaceEvidence) return false;
    const bool hasAnyMultipartCreatureEvidence =
        monsterQuadrantRender || !monsterQuadrantRenderSignature.empty() ||
        monsterQuadrantPartCount || multiNewRender ||
        !multiNewRenderSignature.empty() || multiNewPartCount ||
        multipartCurrentCells || vidCellStride;
    const bool hasCompleteMultipartCreatureEvidence =
        monsterQuadrantRender && !monsterQuadrantRenderSignature.empty() &&
        monsterQuadrantPartCount && multiNewRender &&
        !multiNewRenderSignature.empty() && multiNewPartCount &&
        multipartCurrentCells && vidCellStride;
    if (hasAnyMultipartCreatureEvidence && !hasCompleteMultipartCreatureEvidence) {
      return false;
    }
    const bool hasAnyMonsterMultiEvidence = monsterMultiRender ||
        !monsterMultiRenderSignature.empty() || monsterMultiPartCount;
    const bool hasCompleteMonsterMultiEvidence = monsterMultiRender &&
        !monsterMultiRenderSignature.empty() && monsterMultiPartCount &&
        multipartCurrentCells && vidCellStride;
    if (hasAnyMonsterMultiEvidence && !hasCompleteMonsterMultiEvidence) return false;
    for (const auto& entry : additionalCreatureRenders) {
      const bool present = entry.render || entry.vtable || entry.owner ||
          entry.alternateVtable || entry.alternateOwner || !entry.signature.empty();
      if (present && (!additionalCreatureRenderSlot || !entry.render || !entry.vtable || entry.owner < 6 || entry.owner > 15 ||
          entry.signature.empty() || ((entry.alternateVtable == 0) != (entry.alternateOwner == 0)))) return false;
    }
    return true;
  }
};

// Optional high-level effect/CVidCell composition bridge for external spell
// packs. Projectile BAMs and VVC-backed CVEFVidCell instances provide distinct
// owner scopes; both converge on the final CInfinity::FXRender boundary.
struct EffectAnimationRuntime {
  struct Streaming {
    static constexpr std::uintptr_t vvcFlags = 0x78, vvcStart = 0xC0;
    static constexpr std::uintptr_t vvcLoop = 0xC4, vvcCurrent = 0xC8;
    std::uintptr_t cellConstruct{}, cellDestruct{}, vvcConfigure{}, vvcSequence{}, destroyGame{};
    std::string_view cellConstructSignature{}, cellDestructSignature{}, vvcConfigureSignature{};
    std::string_view vvcSequenceSignature{}, destroyGameSignature{};
    [[nodiscard]] constexpr bool validate() const noexcept {
      return cellConstruct && cellDestruct && vvcConfigure && vvcSequence && destroyGame &&
          !cellConstructSignature.empty() && !cellDestructSignature.empty() &&
          !vvcConfigureSignature.empty() && !vvcSequenceSignature.empty() && !destroyGameSignature.empty();
    }
  };
  bool enabled{};
  std::uintptr_t projectileBamRender{};
  std::uintptr_t projectileVidCell{};
  std::string_view projectileBamRenderSignature{};
  std::uintptr_t vvcVidCellRender{};
  std::uintptr_t vvcVidCell{};
  std::string_view vvcVidCellRenderSignature{};
  std::uintptr_t infinityFxRender{};
  std::string_view infinityFxRenderSignature{};
  Streaming streaming{};
  std::uintptr_t infinityFxLock{}, infinityFxRenderBam{};
  std::string_view infinityFxLockSignature{}, infinityFxRenderBamSignature{};
  std::uintptr_t vidCellFrameCenter{};
  std::string_view vidCellFrameCenterSignature{};
  std::uintptr_t projectilePosition{};
  struct ProjectileMotion {
    std::uintptr_t bamVtable{}, areaVtable{}, multiVtable{}, cowVtable{}, renderVtableSlot{};
    std::uintptr_t area{}, objectId{}, renderMode{}, nativeSpeed{}, extendedFlags{};
    std::uintptr_t hasTravelDrawing{}, drawsHalo{}, drawsShadow{}, areaArrived{}, timeStop{};
    std::uintptr_t fxPrep{}, prepCall{}, clipCall{}, renderCall{};
    std::string_view fxPrepSignature{};
    std::uintptr_t litFxPrep{}, litPrepCall{}, haloRenderCall{};
    std::string_view litFxPrepSignature{};
  };
  ProjectileMotion projectileMotion{};
  std::uintptr_t skyStrikeRender{}, skyStrikeFxRenderCall{}, vvcTracePosition{};
  std::string_view skyStrikeRenderSignature{};
  struct BeamMotion {
    struct Renderer {
      std::uintptr_t render{}, vtable{}, segmentCount{};
      std::uintptr_t prepCall{}, clipCall{}, renderCall{};
      std::string_view signature{};
    };
    std::array<Renderer, 2> renderers{};
    std::uintptr_t fixedOrigin{}, fixedStep{}, heightDifference{}, groundLayer{};
    std::uintptr_t groundOffset{};
    std::string_view groundOffsetSignature{};
  };
  BeamMotion beamMotion{};
  struct ChainMotion {
    std::uintptr_t emitTrail{}, emitTrailCall{}, lookupObject{};
    std::uintptr_t prepCall{}, clipCall{}, renderCall{};
    std::uintptr_t missileId{}, targetId{}, targetPosition{};
    std::uintptr_t childListTail{}, childListCount{}, childListNodeId{};
    std::uint16_t rootMissile{}, bounceMissile{};
    std::string_view emitTrailSignature{}, lookupObjectSignature{};
  };
  ChainMotion chainMotion{};

  [[nodiscard]] constexpr bool validate() const noexcept {
    if (!enabled) return true;
    return projectileBamRender != 0 && projectileVidCell != 0 &&
           !projectileBamRenderSignature.empty() && vvcVidCellRender != 0 &&
           vvcVidCell != 0 && !vvcVidCellRenderSignature.empty() &&
           infinityFxRender != 0 && !infinityFxRenderSignature.empty() &&
           infinityFxLock != 0 && infinityFxRenderBam != 0 &&
           !infinityFxLockSignature.empty() && !infinityFxRenderBamSignature.empty() &&
           vidCellFrameCenter != 0 && !vidCellFrameCenterSignature.empty();
  }
};

struct ItemIconRuntime {
  bool enabled{};
  std::uintptr_t vidCellGetCurrentFrameSize{};
  std::string_view vidCellGetCurrentFrameSizeSignature{};
  std::uintptr_t vidCellResref{};
  std::uintptr_t vidCellCurrentFrame{};
  std::uintptr_t vidCellCurrentSequence{};
  std::uintptr_t vidCellPlaybackMode{};
  // CVidCell owner and common texture-composition boundary. The historical
  // RenderTexture wrapper is bypassed by the inventory path.
  std::uintptr_t vidCellRender{};
  std::string_view vidCellRenderSignature{};
  std::uintptr_t vidCellCommonRenderTexture{};
  std::string_view vidCellCommonRenderTextureSignature{};
  // Legacy D7 owner call in CIcon::RenderIcon. The world pile uses the FX path.
  std::uintptr_t groundItemVidCellRenderCall{};
  std::string_view groundItemVidCellRenderCallSignature{};
  std::uintptr_t groundFxRenderCall{};
  std::string_view groundFxRenderCallSignature{};
  std::uintptr_t groundFxClippedCall{};
  std::string_view groundFxClippedCallSignature{};
  std::uintptr_t groundFxClipped{};
  std::string_view groundFxClippedSignature{};

  [[nodiscard]] constexpr bool validate() const noexcept {
    return !enabled ||
           (vidCellGetCurrentFrameSize != 0 &&
            !vidCellGetCurrentFrameSizeSignature.empty() && vidCellResref != 0 &&
            vidCellCurrentFrame != 0 && vidCellCurrentSequence != 0 &&
            vidCellPlaybackMode != 0 && vidCellRender != 0 &&
            !vidCellRenderSignature.empty() && vidCellCommonRenderTexture != 0 &&
            !vidCellCommonRenderTextureSignature.empty() &&
            groundItemVidCellRenderCall != 0 &&
            !groundItemVidCellRenderCallSignature.empty());
  }
};

// Optional map-composition point used by area-specific overlays. The overlay
// is drawn at the end of CGameArea::Render, while DrawBeginScaled's map
// framebuffer is still bound. DrawEndScaled then resolves the map (including
// the overlay) before any screen UI is composed.
struct WorldOverlayRuntime {
  bool enabled{};
  std::uintptr_t gameAreaRender{};
  std::string_view gameAreaRenderSignature{};
  std::uintptr_t drawFlushGl{};
  std::string_view drawFlushGlSignature{};
  std::uintptr_t infinityRender{};
  std::string_view infinityRenderSignature{};
  std::uintptr_t infinitySetZoom{};
  std::string_view infinitySetZoomSignature{};
  std::uintptr_t tiledObjectCheckState{};
  std::string_view tiledObjectCheckStateSignature{};
  std::uintptr_t floatingTextRender{};
  std::string_view floatingTextRenderSignature{};
  std::size_t infGameParty{};
  std::uintptr_t gameAreaRenderZoomed{};
  std::string_view gameAreaRenderZoomedSignature{};
  std::uintptr_t spriteSetSequence{};
  std::string_view spriteSetSequenceSignature{};
  std::uintptr_t spriteRender{};
  std::string_view spriteRenderSignature{};
  std::size_t areaVariables{};
  std::size_t spritePosition{};
  std::size_t spriteTransparencyActive{};
  std::size_t spriteTransparencyInactive{};
  std::uintptr_t spriteTransparencyRead{};
  std::string_view spriteTransparencyReadSignature{};
  std::uintptr_t infinityRefreshZoom{};
  std::string_view infinityRefreshZoomSignature{};
  std::uintptr_t infinityRenderGroundShadows{};
  std::string_view infinityRenderGroundShadowsSignature{};
  std::size_t infGameSfxVolume{};
  std::uintptr_t areaMapRectangle{};
  std::string_view areaMapRectangleSignature{};
  std::uintptr_t areaMapRectangleCall{};
  std::string_view areaMapRectangleCallSignature{};
  std::size_t spriteDerivedGeneralState{};
  std::size_t spriteTemporaryGeneralState{};
  std::size_t spriteEffectListCallAllowed{};
  std::uintptr_t selectionMarker{};
  std::uintptr_t selectionMarkerDraw{};
  std::uintptr_t selectionVertexMode{};
  std::uintptr_t selectionPackedVertices{};
  std::uintptr_t selectionPackedCounts{};
  std::uintptr_t selectionFloatVertices{};
  std::uintptr_t selectionFloatCounts{};
  std::uintptr_t selectionFloatFlush{};
  std::string_view selectionFloatFlushSignature{};
  std::uintptr_t selectionBeginProjection{};
  std::uintptr_t selectionPackedScale{};
  std::uintptr_t selectionFloatScale{};

  [[nodiscard]] constexpr bool validate() const noexcept {
    return !enabled ||
           (gameAreaRender != 0 && !gameAreaRenderSignature.empty() && drawFlushGl != 0 &&
            !drawFlushGlSignature.empty() &&
            ((infinityRender == 0) == infinityRenderSignature.empty()) &&
            ((infinitySetZoom == 0) == infinitySetZoomSignature.empty()) &&
            ((infinityRefreshZoom == 0) == infinityRefreshZoomSignature.empty()) &&
            ((infinityRenderGroundShadows == 0) == infinityRenderGroundShadowsSignature.empty()) &&
            ((tiledObjectCheckState == 0) == tiledObjectCheckStateSignature.empty()) &&
            ((floatingTextRender == 0) == floatingTextRenderSignature.empty()) &&
            ((gameAreaRenderZoomed == 0) == gameAreaRenderZoomedSignature.empty()) &&
            ((spriteSetSequence == 0) == spriteSetSequenceSignature.empty()) &&
            ((spriteRender == 0) == spriteRenderSignature.empty()) &&
            ((spriteRender == 0) == (areaVariables == 0)) &&
            ((areaMapRectangle == 0) == areaMapRectangleSignature.empty()) &&
            ((areaMapRectangleCall == 0) == areaMapRectangleCallSignature.empty()) &&
            ((areaMapRectangle == 0) == (areaMapRectangleCall == 0)));
  }
};

struct ExecutableVersion {
  static constexpr std::uint16_t kAnyRevision = 0xFFFF;

  std::uint16_t major{};
  std::uint16_t minor{};
  std::uint16_t patch{};
  std::uint16_t revision{};

  [[nodiscard]] constexpr bool matches(std::uint16_t candidateMajor, std::uint16_t candidateMinor,
                                       std::uint16_t candidatePatch,
                                       std::uint16_t candidateRevision) const noexcept {
    return major == candidateMajor && minor == candidateMinor && patch == candidatePatch &&
           (revision == kAnyRevision || revision == candidateRevision);
  }
};

struct MapTerrainRuntime {
  struct Target {
    std::uintptr_t rva;
    std::string_view signature;
  };
  Target render, construct, setResID, lookup, demand, dump, freeArray, freeTile, destroyVidTile;
  std::uintptr_t chitin, activeScreen, mapScreen, worldScreen, autoZoom;
};

struct CreaturePosePrefetchRuntime {
  std::uintptr_t setAnimationType{};
  std::string_view setAnimationTypeSignature{};
  std::uintptr_t setBamResref{};
  std::string_view setBamResrefSignature{};
  std::uintptr_t equipItem{};
  std::string_view equipItemSignature{};
  std::size_t spriteAnimation{};

  [[nodiscard]] constexpr bool enabled() const noexcept { return setAnimationType != 0; }
  [[nodiscard]] constexpr bool validate() const noexcept {
    return !enabled() || (!setAnimationTypeSignature.empty() && setBamResref != 0 &&
        !setBamResrefSignature.empty() && equipItem != 0 && !equipItemSignature.empty() &&
        spriteAnimation != 0);
  }
};

struct BuildManifest {
  std::string_view buildId{};
  std::array<std::string_view, 2> supportedProductNames{};
  ExecutableVersion executableVersion{};
  PatternSet patterns{};
  ReferenceRvas referenceRvas{};
  RuntimeOffsets offsets{};
  AreaAnimationRuntime areaAnimations{};
  WorldOverlayRuntime worldOverlay{};
  std::array<BranchInstructionDesc, 11> renderTextureCallsites{};
  // Appended because this aggregate uses positional initializers.
  PvrDemandRuntime pvrDemand{};
  // Appended after PVR demand to preserve every existing positional manifest.
  EffectAnimationRuntime effectAnimations{};
  // Appended after effect animations to preserve every existing positional manifest.
  ItemIconRuntime itemIcons{};
  std::size_t infGameNearestNeighbourScaling{};
  CreaturePosePrefetchRuntime creaturePosePrefetch{};
  // EEex scheduler: both short sleeps call the same SDL_Delay slot. Addresses
  // move between EEex builds (1.2.0 and 1.3.1 checked), so each wait must match
  // exactly once and lead to one slot still holding the original game thunk.
  struct EeexFramePacingRuntime {
    struct Wait {
      std::string_view signature{};
      std::size_t callOffset{};  // FF 15 rel32 inside the signature.
    };
    std::uintptr_t delayThunk{};
    std::string_view delayThunkSignature{};
    std::array<Wait, 2> waits{};

    [[nodiscard]] constexpr bool enabled() const noexcept { return delayThunk != 0; }
    [[nodiscard]] constexpr bool validate() const noexcept {
      if (!enabled()) return delayThunkSignature.empty() &&
          waits[0].signature.empty() && waits[1].signature.empty();
      return !delayThunkSignature.empty() &&
          !waits[0].signature.empty() && waits[0].callOffset != 0 &&
          !waits[1].signature.empty() && waits[1].callOffset != 0;
    }
  } eeexFramePacing{};

  [[nodiscard]] constexpr bool validate() const noexcept {
    if (buildId.empty() || supportedProductNames[0].empty() || executableVersion.major == 0 ||
        patterns.loadArea.empty() || patterns.renderTexture.empty()) {
      return false;
    }
    if (!referenceRvas.loadArea || !referenceRvas.renderTexture) {
      return false;
    }
    if (!offsets.vidTileResource || !offsets.tisLinearTilesFlag ||
        !offsets.tisHeaderTileDimension) {
      return false;
    }
    if (!offsets.infGameVisibleArea || !offsets.infGameAreas || !offsets.infGameAreaMaster) {
      return false;
    }
    if (!areaAnimations.validate()) return false;
    if (!effectAnimations.validate()) return false;
    if (!itemIcons.validate()) return false;
    if (!worldOverlay.validate()) return false;
    if (!pvrDemand.validate()) return false;
    if (!creaturePosePrefetch.validate()) return false;
    if (!eeexFramePacing.validate()) return false;

    for (const auto& callsite : renderTextureCallsites) {
      if (!callsite.validate()) {
        return false;
      }
    }

    return true;
  }
};

[[nodiscard]] const BuildManifest& current_manifest() noexcept;
[[nodiscard]] const MapTerrainRuntime* map_terrain_runtime(const BuildManifest& manifest) noexcept;

[[nodiscard]] std::optional<std::reference_wrapper<const BuildManifest>> find_manifest(
    std::string_view buildId) noexcept;

[[nodiscard]] std::optional<std::reference_wrapper<const BuildManifest>> find_manifest_for_version(
    std::uint16_t major, std::uint16_t minor, std::uint16_t patch, std::uint16_t revision) noexcept;

// Sibling Infinity Engine games ship the same unified engine image and thus the
// same fixed file version; only the version resource distinguishes them. Select
// on version *and* product name so a shared version cannot pick a sibling's
// manifest.
[[nodiscard]] std::optional<std::reference_wrapper<const BuildManifest>> find_manifest_for_identity(
    std::uint16_t major, std::uint16_t minor, std::uint16_t patch, std::uint16_t revision,
    std::string_view productName);

// Product names are compared case-insensitively after removing ASCII
// punctuation/spacing. This accepts harmless version-resource punctuation
// differences while rejecting sibling Infinity Engine games.
[[nodiscard]] bool supports_product_name(const BuildManifest& manifest,
                                         std::string_view productName);

// Selects a manifest from the main executable's fixed file version. Unknown
// versions are deliberately unsupported and return nullptr before scanning
// or installing any hooks.
[[nodiscard]] const BuildManifest* detect_manifest(
    ExecutableVersion* detectedVersion = nullptr,
    std::string* detectedProductName = nullptr) noexcept;
}  // namespace iee::game
