#include "bridge_transition.h"

#include <windows.h>
#include <mfapi.h>
#include <mfidl.h>
#include <mfreadwrite.h>
#include <xaudio2.h>

#include <algorithm>
#include <array>
#include <atomic>
#include <cmath>
#include <condition_variable>
#include <cstdint>
#include <deque>
#include <filesystem>
#include <fstream>
#include <memory>
#include <mutex>
#include <string>
#include <utility>
#include <vector>

#include "iee/core/logger.h"
#include "iee/core/pattern_scanner.h"
#include "iee/frame_hook.h"
#include "iee/game/file_formats.h"
#include "iee/game/opengl_types.h"
#include "iee/game/resref_runtime.h"
#include "iee/parasite_video.h"

namespace iee::bridge {
namespace {

constexpr wchar_t kForwardVideoName[] = L"BRIDGE01-classic-2048-audio.mp4";
constexpr wchar_t kReverseVideoName[] = L"BRIDGE01-classic-2048-reverse.mp4";
constexpr wchar_t kForwardAudioName[] = L"BRIDGE01-classic-audio.wav";
constexpr wchar_t kReverseAudioName[] = L"BRIDGE01-classic-audio-reverse.wav";
constexpr wchar_t kPregradedReverseAudioName[] = L"BRIDGE01-close.wav";
constexpr wchar_t kClosedHoldFrameName[] = L"BRIDGE01-classic-2048-closed.bgra";
constexpr wchar_t kOpenHoldFrameName[] = L"BRIDGE01-classic-2048-open.bgra";
constexpr wchar_t kPregradedMatteName[] = L"BRIDGE01-pregraded-2048.alpha";
constexpr std::size_t kFrameCacheLimit = 8;
constexpr std::size_t kVineHdCacheBytes = 224u * 1024u * 1024u;
constexpr int kFrameCount = 124;
constexpr std::int64_t kHundredNanosecondsPerSecond = 10'000'000;
constexpr std::int64_t kFrameHoldHundredNanoseconds = kHundredNanosecondsPerSecond / 24;
constexpr std::int64_t kVineFadeDuration = kHundredNanosecondsPerSecond / 2;
constexpr DWORD kFirstVideoStream = static_cast<DWORD>(MF_SOURCE_READER_FIRST_VIDEO_STREAM);
constexpr unsigned kVertexShader = 0x8B31;
constexpr unsigned kFragmentShader = 0x8B30;
constexpr unsigned kCompileStatus = 0x8B81;
constexpr unsigned kLinkStatus = 0x8B82;
constexpr unsigned kInfoLogLength = 0x8B84;

enum class Direction : std::uint8_t { Opening, Closing };
enum class RenderedDoorState : std::uint8_t { Unknown, Open, Closed };

struct BridgePlacement {
  const char* area;
  const char* object;
  int mediaWidth;
  int mediaHeight;
  int frameCount;
  float x;
  float y;
  float worldPerPixel{.25f};
  int closingFrameCount{};

  constexpr int last_frame() const noexcept { return frameCount - 1; }
  constexpr int asset_last_frame(Direction direction) const noexcept {
    return direction == Direction::Closing && closingFrameCount ? closingFrameCount - 1 : last_frame();
  }
  constexpr float world_width() const noexcept { return mediaWidth * worldPerPixel; }
  constexpr float world_height() const noexcept { return mediaHeight * worldPerPixel; }
};

constexpr BridgePlacement kArnise{"AR1300", "BRIDGE01", 2048, 2048, kFrameCount, 2848.0f, 1984.0f};
// AR1304 is the post-siege de'Arnise: same WED geometry and BRIDGE01 cells, its own
// raised-bridge tile indices. It reuses the AR1300 media as-is.
constexpr BridgePlacement kArnise1304{"AR1304", "BRIDGE01", 2048, 2048, kFrameCount, 2848.0f, 1984.0f};
constexpr std::array<int, 34> kArnise1304ClosedTiles{
    4853, 4854, 4859, 4860, 4861, 4866, 4867, 4868, 4869, 4870, 4873, 4874,
    4875, 4876, 4877, 4879, 4880, 4881, 4882, 4883, 4884, 4885, 4886, 4887,
    4888, 4889, 4890, 4891, 4892, 4893, 4894, 4895, 4896, 4898};
constexpr bool is_arnise(const BridgePlacement& placement) noexcept {
  return &placement == &kArnise || &placement == &kArnise1304;
}
constexpr BridgePlacement kRift{"AR0204", "BRIDGE01", 1152, 1152, kFrameCount, 3344.0f, 2224.0f};
constexpr BridgePlacement kSpellhold{"AR1504", "TRAP01", 1792, 1344, 39, 198.0f, 140.25f};
constexpr BridgePlacement kSpellholdBlocks{"AR1512", "TRAP01", 1408, 1408, 39, 1860.0f, 535.0f, .25f, 22};
constexpr BridgePlacement kSpellholdWall{"AR1514", "TRAP01", 1408, 1056, 39, 432.0f, 1148.0f, .25f, 22};
constexpr BridgePlacement kIllithidCapsules{"AR3021", "EGG01+EGG02", 2240, 960, 73, 232.0f, 808.0f};
constexpr BridgePlacement kAdalon{"AR2102", "UDSILVER", 1344, 1344, 124, 1278.72f, 1143.31f, .426018f};
// The start PNG places AR0606 at (-134, 134) on the AR0607 canvas.
constexpr BridgePlacement kKalah{"AR0606", "CUT86A", 960, 640, 158, 134.0f, -134.0f, 1.0f};
constexpr BridgePlacement kKalahX2{"AR0606", "CUT86A", 1920, 1280, kKalah.frameCount,
                                   kKalah.x, kKalah.y, 0.5f};
static_assert(kKalahX2.world_width() == kKalah.world_width() &&
              kKalahX2.world_height() == kKalah.world_height());

constexpr bool is_kalah(const BridgePlacement& placement) noexcept {
  return &placement == &kKalah || &placement == &kKalahX2;
}
constexpr BridgePlacement kShipwreck{"AR1607", "CUT41R", 2560, 1440, 158, 238.0f, 1456.0f};
constexpr BridgePlacement kPromenade{"AR0700", "CUT01", 1920, 1080, 168, 1616.0f, 112.0f, 1.0f};
constexpr int kPromenadeMaskScale = 4;
constexpr ULONGLONG kPromenadeStillMs = 2200;
constexpr ULONGLONG kPromenadeLoadTimeoutMs = 900;
constexpr int kShipwreckFadeFrames = 8;  // 333 ms at 24 fps.
constexpr BridgePlacement kBasin{"AR2804", "CUT55A", 1664, 1664, 141, 208.0f, 160.0f};
constexpr BridgePlacement kBasinArrival{"AR2805", "CUT55A", 1664, 1664, 141, 208.0f, 160.0f};
constexpr std::array kIlmaterJetAreas{"AR0408", "AR0703"};
constexpr int kIlmaterJetFps = 30;
constexpr BridgePlacement kIlmaterJet{kIlmaterJetAreas[0], "JET", 80, 144, 36, 482.0f, 266.0f};
// World-space bounds of the visible basin matte, excluding transparent padding.
constexpr float kBasinLeft = 340.0f;
constexpr float kBasinTop = 167.0f;
constexpr float kBasinRight = 620.0f;
constexpr float kBasinBottom = 568.0f;
struct AbyssEye {
  BridgePlacement video;
  std::array<int, 4> openTiles;
  std::array<int, 4> closedTiles;
};
constexpr std::array kAbyssEyes{
    AbyssEye{{"AR2900", "EYE01", 384, 384, 56, 1804.0f, 368.0f}, {400, 401, -1, -1}, {2991, 2992, -1, -1}},
    AbyssEye{{"AR2900", "EYE02", 384, 384, 56, 1818.0f, 235.0f}, {276, 277, -1, -1}, {2980, 2981, -1, -1}},
    AbyssEye{{"AR2900", "EYE03", 320, 320, 56, 1978.0f, 117.0f}, {155, -1, -1, -1}, {2976, -1, -1, -1}},
    AbyssEye{{"AR2900", "EYE04", 320, 320, 56, 2123.0f, 255.0f}, {281, 282, 343, -1}, {2985, 2986, 2990, -1}},
    AbyssEye{{"AR2900", "EYE05", 320, 320, 56, 2135.0f, 384.0f}, {405, 406, 467, 468}, {2996, 2997, 2998, 2999}},
};

bool is_abyss_eye(const BridgePlacement& placement) noexcept {
  return std::string_view(placement.area) == kAbyssEyes.front().video.area;
}
struct VineLayout {
  BridgePlacement video;
  const char* directory;
};
constexpr std::array kVines{
    VineLayout{{"AR2806", "VINE 1", 832, 832, 124, 480.0f, 128.0f, 1.0f}, "VINE1"},
    VineLayout{{"AR2806", "VINE 2", 1024, 448, 124, 1376.0f, 192.0f, 1.0f}, "VINE2"},
    VineLayout{{"AR2806", "VINE 3", 1248, 1248, 125, 48.0f, 1488.0f, 1.0f}, "VINE3"},
    VineLayout{{"AR2806", "VINE 4", 1312, 576, 124, 2064.0f, 1952.0f, 1.0f}, "VINE4"},
};
constexpr int kVineHdScale = 4;

constexpr float vine_opacity(std::int64_t elapsed, std::int64_t remaining) noexcept {
  const auto edge = std::min(elapsed, remaining);
  const auto progress = std::clamp(static_cast<float>(edge) / kVineFadeDuration, 0.0f, 1.0f);
  return progress * progress * (3.0f - 2.0f * progress);
}

static_assert(vine_opacity(0, kVineFadeDuration) == 0.0f);
static_assert(vine_opacity(kVineFadeDuration, kVineFadeDuration) == 1.0f);
static_assert(vine_opacity(kVineFadeDuration, kVineFadeDuration / 2) == .5f);
constexpr auto kLegacyVine3 = [] {
  auto video = kVines[2].video;
  video.frameCount = 124;
  return video;
}();
constexpr int kFirstVineWedIndex = 1;

constexpr bool is_vine(const BridgePlacement& placement) noexcept {
  if (&placement == &kLegacyVine3) return true;
  for (const auto& vine : kVines)
    if (&placement == &vine.video) return true;
  return false;
}
constexpr bool is_vine_hd(const BridgePlacement& placement, UINT32 width, UINT32 height) noexcept {
  return &placement != &kLegacyVine3 && is_vine(placement) &&
         width == static_cast<UINT32>(placement.mediaWidth * kVineHdScale) &&
         height == static_cast<UINT32>(placement.mediaHeight * kVineHdScale);
}
constexpr std::array<float, 3> vine_yuv_parameters(UINT32 matrix, UINT32 range) noexcept {
  const float fullRange = range == MFNominalRange_0_255 ? 1.0f : 0.0f;
  switch (matrix) {
    case MFVideoTransferMatrix_BT601: return {.299f, .114f, fullRange};
    case MFVideoTransferMatrix_SMPTE240M: return {.2122f, .0865f, fullRange};
    case MFVideoTransferMatrix_BT2020_10:
    case MFVideoTransferMatrix_BT2020_12: return {.2627f, .0593f, fullRange};
    default: return {.2126f, .0722f, fullRange};  // BT.709 for HD without a matrix tag.
  }
}

static_assert(is_vine_hd(kVines[0].video, 3328, 3328));
static_assert(is_vine_hd(kVines[1].video, 4096, 1792));
static_assert(is_vine_hd(kVines[2].video, 4992, 4992));
static_assert(is_vine_hd(kVines[3].video, 5248, 2304));
static_assert(!is_vine_hd(kLegacyVine3, 4992, 4992));

constexpr BridgePlacement kCarston{"AR3017", "GLASS01", 1024, 1024, 73, 3168.0f, 1952.0f};
constexpr BridgePlacement kSuldanessellar{"AR2800", "GATE02", 1920, 2560, 73, 2280.0f, 928.0f};
constexpr int kSuldanessellarGateWedIndex = 3;
constexpr BridgePlacement kShaft{"AR2100", "TRAP", 1856, 1856, 124, 3064.0f, 120.0f};
constexpr int kShaftWedIndex = 2;
constexpr ULONGLONG kShaftZoomMs = 350;
constexpr ULONGLONG kShaftPanMs = 550;
constexpr ULONGLONG kShaftSettleMs = 150;
constexpr float kShaftMapWidth = 80 * 64;
constexpr float kShaftMapHeight = 60 * 64;
constexpr int kCarstonGlassBreakFrame = 16;
constexpr ULONGLONG kCarstonMaxTileDeferralMs = 1'250;
struct ParasiteLayout {
  BridgePlacement video;
  const char* directory;
  const BridgePlacement* ground;
  float soundX;
  float soundY;
  bool audio;
  bool oneShot{};

  constexpr std::size_t frame_bytes() const noexcept {
    const auto pixels = static_cast<std::size_t>(video.mediaWidth) * video.mediaHeight;
    return ground ? pixels : pixels / 2;  // BC3 coverage or opaque BC1 preview.
  }
};
constexpr std::array kParasiteLayouts{
    ParasiteLayout{{"AR2806", "CREAT 1", 1536, 1024, 56, 1216.0f, 0.0f}, "CREAT1",
                   nullptr, 1390.0f, 181.0f, true},
    ParasiteLayout{{"AR2806", "CREAT 2", 1280, 1280, 56, 1098.0f, 1260.0f}, "CREAT2",
                   nullptr, 1210.0f, 1460.0f, true},
    ParasiteLayout{{"AR2806", "CREAT 3", 1280, 1280, 56, 3688.0f, 1784.0f}, "CREAT3",
                   nullptr, 3827.0f, 2002.0f, true},
};
constexpr auto kParasiteDeathLayouts = [] {
  auto layouts = kParasiteLayouts;
  for (auto& layout : layouts) {
    layout.ground = nullptr;
    layout.oneShot = true;
  }
  return layouts;
}();
constexpr int kFirstParasiteWedIndex = 5;
constexpr int kParasiteFps = 24;
constexpr int kParasiteAudioRate = 48'000;
constexpr ULONGLONG kRiftPanMs = 420;
constexpr ULONGLONG kVineReadingMs = 5'000;
constexpr ULONGLONG kVineZoomMs = 850;
constexpr ULONGLONG kVinePanMs = 1'300;
constexpr ULONGLONG kVineSettleMs = 350;
constexpr float kVineMinZoom = .5f;
constexpr float kVineMaxZoom = 1.4f;  // Native AdjustZoom limit in BG2EE 2.7.3.
constexpr float kVineMapWidth = 65 * 64;
constexpr float kVineMapHeight = 43 * 64;

constexpr bool uses_framing(const BridgePlacement& placement) noexcept {
  return &placement == &kRift || is_vine(placement) || &placement == &kShaft ||
         &placement == &kShipwreck || &placement == &kBasin;
}

constexpr bool has_independent_clips(const BridgePlacement& placement) noexcept {
  return &placement == &kSpellhold || &placement == &kSpellholdBlocks || &placement == &kSpellholdWall;
}

double eased_camera_progress(ULONGLONG elapsed, ULONGLONG duration, bool gentle) noexcept {
  const double t = std::min(1.0, static_cast<double>(elapsed) / duration);
  if (!gentle) return t * t * (3.0 - 2.0 * t);
  return t * t * t * (t * (6.0 * t - 15.0) + 10.0);
}

// AR1300.WED / BRIDGE01 owns these base-overlay resource indices. Primary
// indices are the lowered bridge; secondary indices are the raised bridge.
// Watching the final resource selected by CInfTileSet follows the exact state
// the player sees, including script-driven CloseDoor actions.
constexpr RenderedDoorState rendered_door_state_for_tile(const BridgePlacement& placement,
                                                         int tileIndex) noexcept {
  if (&placement == &kRift) {
    switch (tileIndex) {
      case 2328: case 2329: case 2330:
      case 2393: case 2394: case 2395:
      case 2458: case 2459: case 2460:
      case 2523: case 2524:
        return RenderedDoorState::Open;
      default:
        return tileIndex >= 4020 && tileIndex <= 4030
                   ? RenderedDoorState::Closed : RenderedDoorState::Unknown;
    }
  }
  if (&placement == &kSpellhold) {
    if (tileIndex >= 140 && tileIndex <= 173 && tileIndex != 170) return RenderedDoorState::Closed;
    if ((tileIndex >= 33 && tileIndex <= 36) || (tileIndex >= 45 && tileIndex <= 50) ||
        (tileIndex >= 59 && tileIndex <= 65) || (tileIndex >= 73 && tileIndex <= 79) ||
        (tileIndex >= 87 && tileIndex <= 92) || (tileIndex >= 102 && tileIndex <= 104)) {
      return RenderedDoorState::Open;
    }
    return RenderedDoorState::Unknown;
  }
  if (&placement == &kSpellholdBlocks) {
    // PPCRUS1 opens the WED object to trigger the blocks, thereby closing the
    // passage. Only use indices exclusive to a single state of TRAP01.
    switch (tileIndex) {
      case 390: case 391: case 392: case 433: case 434: case 435: case 436: case 437:
      case 479: case 480: case 481: case 482: case 483: case 484: case 523: case 524:
      case 525: case 526: case 527: case 528: case 529: case 568: case 571: case 572:
      case 573: case 574: case 615: case 616:
        return RenderedDoorState::Closed;
      case 1710: case 1711: case 1712: case 1715: case 1716: case 1717: case 1718: case 1719:
      case 1724: case 1725: case 1726: case 1727: case 1728: case 1729: case 1734: case 1735:
      case 1736: case 1737: case 1738: case 1739: case 1740: case 1744: case 1745: case 1746:
      case 1747: case 1748: case 1754: case 1755:
        return RenderedDoorState::Open;
      default:
        return RenderedDoorState::Unknown;
    }
  }
  if (&placement == &kSpellholdWall) {
    switch (tileIndex) {
      case 800: case 801: case 802: case 803: case 843: case 844: case 845: case 846:
      case 847: case 888: case 889: case 890: case 891: case 932: case 933: case 934:
        return RenderedDoorState::Open;
      case 1510: case 1511: case 1512: case 1513: case 1517: case 1518: case 1519: case 1520:
      case 1521: case 1523: case 1524: case 1525: case 1526: case 1527: case 1528: case 1529:
        return RenderedDoorState::Closed;
      default:
        return RenderedDoorState::Unknown;
    }
  }
  if (&placement == &kIllithidCapsules) {
    // The stock scene opens both capsules together. Observe only EGG01 so
    // drawing the two WED objects in different orders cannot retrigger it.
    switch (tileIndex) {
      case 504: case 505: case 542: case 543: case 580: case 581:
        return RenderedDoorState::Open;
      case 1228: case 1229: case 1239: case 1240: case 1250: case 1251:
        return RenderedDoorState::Closed;
      default:
        return RenderedDoorState::Unknown;
    }
  }
  if ((tileIndex >= 2527 && tileIndex <= 2528) ||
      (tileIndex >= 2606 && tileIndex <= 2608) ||
      (tileIndex >= 2685 && tileIndex <= 2689) ||
      (tileIndex >= 2765 && tileIndex <= 2769) ||
      (tileIndex >= 2845 && tileIndex <= 2850) ||
      (tileIndex >= 2925 && tileIndex <= 2931) ||
      (tileIndex >= 3007 && tileIndex <= 3010) || tileIndex == 3089) {
    return RenderedDoorState::Open;
  }
  if (&placement == &kArnise1304) {
    for (const int tile : kArnise1304ClosedTiles)
      if (tile == tileIndex) return RenderedDoorState::Closed;
    return RenderedDoorState::Unknown;
  }
  if (tileIndex >= 4840 && tileIndex <= 4873 && tileIndex != 4872) {
    return RenderedDoorState::Closed;
  }
  return RenderedDoorState::Unknown;
}

constexpr int frame_for(const BridgePlacement& placement, Direction direction, int oppositeFrame) noexcept {
  return direction == Direction::Opening ? oppositeFrame : placement.last_frame() - oppositeFrame;
}

constexpr std::int64_t timestamp_for_frame(int frameIndex) noexcept {
  return static_cast<std::int64_t>(frameIndex) * kHundredNanosecondsPerSecond / 24;
}

constexpr const char* direction_name(Direction direction) noexcept {
  return direction == Direction::Opening ? "opening" : "closing";
}

static_assert(frame_for(kArnise, Direction::Opening, 25) == 25);
static_assert(frame_for(kArnise, Direction::Closing, 25) == 98);
static_assert(frame_for(kArnise, Direction::Closing, 98) == 25);
static_assert(rendered_door_state_for_tile(kSpellhold, 45) == RenderedDoorState::Open);
static_assert(rendered_door_state_for_tile(kSpellhold, 144) == RenderedDoorState::Closed);
static_assert(rendered_door_state_for_tile(kSpellhold, 170) == RenderedDoorState::Unknown);
static_assert(rendered_door_state_for_tile(kSpellholdBlocks, 480) == RenderedDoorState::Closed);
static_assert(rendered_door_state_for_tile(kSpellholdBlocks, 1725) == RenderedDoorState::Open);
static_assert(kSpellholdBlocks.asset_last_frame(Direction::Closing) == 21);
static_assert(kSpellholdBlocks.asset_last_frame(Direction::Opening) == 38);
static_assert(rendered_door_state_for_tile(kSpellholdWall, 845) == RenderedDoorState::Open);
static_assert(rendered_door_state_for_tile(kSpellholdWall, 1519) == RenderedDoorState::Closed);
static_assert(kSpellholdWall.asset_last_frame(Direction::Closing) == 21);
static_assert(rendered_door_state_for_tile(kIllithidCapsules, 504) == RenderedDoorState::Open);
static_assert(rendered_door_state_for_tile(kIllithidCapsules, 1228) == RenderedDoorState::Closed);
static_assert(rendered_door_state_for_tile(kIllithidCapsules, 498) == RenderedDoorState::Unknown);
static_assert(rendered_door_state_for_tile(kArnise, 2528) == RenderedDoorState::Open);
static_assert(rendered_door_state_for_tile(kArnise, 4841) == RenderedDoorState::Closed);
// Cell 3006 has WED secondary=-1 and is rendered in both door states. It must
// never vote "open" while the other BRIDGE01 cells select their closed tiles.
static_assert(rendered_door_state_for_tile(kArnise, 3006) == RenderedDoorState::Unknown);
static_assert(rendered_door_state_for_tile(kArnise, 4872) == RenderedDoorState::Unknown);
static_assert(rendered_door_state_for_tile(kArnise1304, 2528) == RenderedDoorState::Open);
static_assert(rendered_door_state_for_tile(kArnise1304, 4898) == RenderedDoorState::Closed);
static_assert(rendered_door_state_for_tile(kArnise1304, 4840) == RenderedDoorState::Unknown);
static_assert(rendered_door_state_for_tile(kArnise1304, 4878) == RenderedDoorState::Unknown);
static_assert(rendered_door_state_for_tile(kRift, 2328) == RenderedDoorState::Open);
static_assert(rendered_door_state_for_tile(kRift, 4020) == RenderedDoorState::Closed);
static_assert(rendered_door_state_for_tile(kRift, 2528) == RenderedDoorState::Unknown);

struct VideoFrame {
  int width{};
  int height{};
  std::int64_t timestamp{};
  int assetFrame{-1};
  std::vector<std::uint8_t> bgra;
  std::vector<std::uint8_t> nv12;
  std::array<float, 3> yuvParameters{};
};

struct AudioUpdate {
  bool stop{};
  bool start{};
  Direction direction{Direction::Opening};
  int assetFrame{};
};

struct BridgeAssets {
  const BridgePlacement* placement{};
  std::filesystem::path openingVideo;
  std::filesystem::path closingVideo;
  std::filesystem::path openingAudio;
  std::filesystem::path closingAudio;
  std::shared_ptr<const VideoFrame> closedHoldFrame;
  std::shared_ptr<const VideoFrame> openHoldFrame;
  std::vector<std::uint8_t> matte;
  // Optional BGRA8 night/day ratio (x 1/127.5) for areas with a distinct
  // night WED. Applied only while that WED is the rendered one.
  std::vector<std::uint8_t> nightRatio;
  const char* nightWed{};
};

struct ViewState {
  area::ViewTransform transform{};
  bool valid{};
  const BridgeAssets* assets{};
};

// CPU decoder state.  Only its queue is shared with the render thread.
std::mutex g_decodeMutex;
std::condition_variable g_decodeWake;
detail::ProcessLifetimeWorker g_decodeWorker;
// Asset sets are immutable until the shared worker is joined.
BridgeAssets g_arniseAssets;
BridgeAssets g_arnise1304Assets;
BridgeAssets g_riftAssets;
BridgeAssets g_spellholdAssets;
BridgeAssets g_spellholdBlocksAssets;
BridgeAssets g_spellholdWallAssets;
BridgeAssets g_illithidCapsuleAssets;
std::array<BridgeAssets, kAbyssEyes.size()> g_abyssEyeAssets;
std::array<RenderedDoorState, kAbyssEyes.size()> g_abyssEyeStates{};
std::deque<std::size_t> g_pendingAbyssEyes;
const BridgeAssets* g_activeAbyssEye{};
std::array<BridgeAssets, kVines.size()> g_vineAssets;
BridgeAssets g_adalonAssets;
BridgeAssets g_kalahAssets;
BridgeAssets g_shipwreckAssets;
BridgeAssets g_promenadeAssets;
std::vector<std::uint8_t> g_promenadeSmoke;
std::shared_ptr<const VideoFrame> g_promenadeFrame;
ULONGLONG g_promenadeStarted{};
ULONGLONG g_promenadeReleased{};
bool g_promenadeFinished{};
BridgeAssets g_basinAssets;
const BridgeAssets g_ilmaterJetAssets{&kIlmaterJet};
std::array<std::shared_ptr<const VideoFrame>, kIlmaterJet.frameCount> g_ilmaterJetFrames;
std::array<bool, kIlmaterJetAreas.size()> g_ilmaterJetEnabled{};
struct BasinPlayback {
  bool requested{};
  bool finished{};
  bool visible{};
  bool needsPan{};
  std::uint8_t stationaryPartySlots{};
  int frame{-1};
};
BasinPlayback g_basin;
struct BasinHandoff {
  ULONGLONG finalFrameAt{};
  ULONGLONG arrivedAt{};
  game::CPoint camera{};
  std::uint8_t stationaryPartySlots{};
};
thread_local BasinHandoff g_basinHandoff;
bool g_shipwreckRequested{};
bool g_shipwreckFinished{};
std::shared_ptr<const VideoFrame> g_shipwreckFrame;
bool g_kalahCueLatched{};
bool g_kalahFinalFramePresented{};
struct KalahCameraHandoff {
  ULONGLONG finalFrameAt{};
  ULONGLONG arrivedAt{};
  game::CPoint start{};
  game::CPoint end{};
};
thread_local KalahCameraHandoff g_kalahCamera;
bool g_adalonCueLatched{};
bool g_adalonVideoEnded{};
bool g_adalonFinalFramePresented{};
const BridgeAssets* g_activeVine{};
BridgeAssets g_carstonAssets;
BridgeAssets g_suldanessellarAssets;
BridgeAssets g_shaftAssets;
std::deque<std::shared_ptr<const VideoFrame>> g_decodedFrames;
std::uint64_t g_requestedSerial{};
Direction g_requestedDirection{Direction::Opening};
int g_requestedStartLogicalFrame{};
const BridgeAssets* g_requestedAssets{};
ULONGLONG g_requestedAt{};
std::uint64_t g_handledSerial{};
std::uint64_t g_streamEndedSerial{};
std::uint64_t g_failedSerial{};
bool g_stopping{};
bool g_mediaFoundationStarted{};
std::atomic<bool> g_ready{false};
// Safety deadline also releases movement if rendering stops while a scene is pending.
std::atomic<ULONGLONG> g_partyMovementDeadline{};
std::atomic<const BridgePlacement*> g_movementPlacement{};

// Render-thread-owned playback state.  request() may be called from another
// thread, so the serial is sampled while holding g_decodeMutex.
std::uint64_t g_renderSerial{};
Direction g_renderDirection{Direction::Opening};
int g_renderStartLogicalFrame{};
int g_renderStartAssetFrame{};
bool g_playing{};
bool g_waitingForStart{};
std::int64_t g_playStartTicks{};
std::shared_ptr<const VideoFrame> g_displayFrame;
int g_displayLogicalFrame{-1};
bool g_renderedDoorStateKnown{};
bool g_renderedDoorOpen{};
struct VineState {
  enum class Phase : std::uint8_t { Waiting, FadeIn, FadeInComplete, TilesReleased };
  bool sawClosed{};
  bool changeObserved{};
  Phase phase{Phase::Waiting};
};
std::array<VineState, kVines.size()> g_vineStates{};
HMODULE g_audioModule{};
IXAudio2* g_audioMixer{};
IXAudio2MasteringVoice* g_audioMaster{};
IXAudio2SourceVoice* g_transitionVoice{};
std::vector<std::uint8_t> g_transitionPcm;
unsigned g_sfxVolume{100};
ViewState g_view;

// Only the game/render thread owns the framing and its temporary HUD state.
RiftFramingApi g_riftFramingApi;
bool g_vineHooksAvailable{};
bool g_carstonSawIntactState{};
bool g_carstonTileChangeObserved{};
bool g_suldanessellarSawClosedState{};
bool g_shaftSawOpenState{};
bool g_shaftTilesReleased{};
struct RiftFraming {
  bool active{};
  bool centered{};
  bool hudWasHidden{};
  ULONGLONG startedAt{};
  int startX{};
  int startY{};
  float startZoom{};
  float targetZoom{};
  const game::CGameArea* area{};
  bool zoomFinished{};
  bool panReady{};
  int panTargetX{};
  int panTargetY{};
  ULONGLONG stableSince{};
  area::ViewTransform stableView{};
  bool keepFinalView{};
};
RiftFraming g_riftFraming;

bool matches_area(const game::CGameArea* area, const BridgePlacement& placement) noexcept {
  game::ResrefBuffer resref{};
  return area && game::read_runtime_resref(&area->m_resref, resref) &&
         game::resref_view(resref) == placement.area;
}

void set_shipwreck_zoom(game::CInfinity& infinity, float zoom) noexcept {
  // StartCutSceneMode disables SetZoom. Refresh the native world viewport in
  // the same way SetZoom would, without enabling player zoom during the scene.
  infinity.m_fZoom = zoom;
  g_riftFramingApi.refreshZoom(&infinity);
}

void restore_framing(game::CGameArea* renderedArea = nullptr) noexcept {
  if (!g_riftFraming.active) return;
  const auto framing = g_riftFraming;
  g_riftFraming = {};
  const bool sameZoomedArea = renderedArea == framing.area &&
                              (matches_area(renderedArea, kVines.front().video) || matches_area(renderedArea, kShaft) ||
                               matches_area(renderedArea, kShipwreck));
  area::ViewTransform finalView{};
  const bool keepView = sameZoomedArea && framing.keepFinalView &&
                        area::read_view_transform(renderedArea, finalView);
  if (sameZoomedArea && !framing.keepFinalView && framing.startZoom > 0.0f &&
      g_riftFramingApi.setZoom) {
    if (matches_area(renderedArea, kShipwreck)) {
      set_shipwreck_zoom(renderedArea->m_cInfinity, framing.startZoom);
    } else {
      g_riftFramingApi.setZoom(&renderedArea->m_cInfinity, framing.startZoom);
      g_riftFramingApi.setZoom(&renderedArea->m_cInfinity, 0.0f);
    }
  }
  if (g_riftFramingApi.isHudHidden() != framing.hudWasHidden) {
    g_riftFramingApi.setHudHidden(framing.hudWasHidden);
  }
  if (keepView) {
    // The native H toggle can re-fit the viewport against the HUD's insets.
    // Keep the last world origin in the same render pass as the HUD restore.
    auto& infinity = renderedArea->m_cInfinity;
    area::ViewTransform restoredView{};
    int x{}, y{};
    if (area::read_view_transform(renderedArea, restoredView) &&
        core::safe_read(&infinity.nNewX, x) && core::safe_read(&infinity.nNewY, y)) {
      const int shiftX = static_cast<int>(std::lround(finalView.scrollX - restoredView.scrollX));
      const int shiftY = static_cast<int>(std::lround(finalView.scrollY - restoredView.scrollY));
      if (shiftX || shiftY) {
        (void)g_riftFramingApi.setViewPosition(&infinity, x + shiftX, y + shiftY, true);
        (void)area::read_view_transform(renderedArea, restoredView);
      }
      LOG_INFO("{} final camera view on HUD restore: scroll=({}, {}) -> ({}, {}), world-view={}x{}",
               matches_area(renderedArea, kShaft) ? kShaft.area : kVines.front().video.area,
               finalView.scrollX, finalView.scrollY, restoredView.scrollX, restoredView.scrollY,
               restoredView.viewWorldW, restoredView.viewWorldH);
    }
  }
}

// Render-thread-owned GL resources.
HGLRC g_context{};
unsigned g_program{};
unsigned g_texture{};
unsigned g_vao{};
int g_sourceUniform{-1};
int g_pregradedUniform{-1};
int g_fillOutsideUniform{-1};
int g_shipFloodUniform{-1};
int g_promenadeLayerUniform{-1};
int g_shipFadeUniform{-1};
int g_vineYuvUniform{-1};
int g_alphaScaleUniform{-1};
int g_rectOriginUniform{-1};
int g_rectSizeUniform{-1};
int g_viewportUniform{-1};
int g_worldLightingUniform{-1};
int g_nightRatioUniform{-1};
// AR2806 parasites: engine night tint of the rendered area, read each ground pass.
std::array<float, 3> g_parasiteLighting{1.0f, 1.0f, 1.0f};
std::uint32_t g_loggedParasiteLighting{0xFFFFFFFFu};
int g_nightRatioEnabledUniform{-1};
unsigned g_nightRatioTexture{};
const BridgeAssets* g_nightRatioUploaded{};
// True while the rendered area shows the night WED named by the active assets.
bool g_nightWedActive{};
// Live CInfinity::m_rgbGlobalLighting (COLORREF 0x00BBGGRR) of the rendered
// area. Native tiles of day-only WEDs such as AR1300 are multiplied by it at
// night; the HD bridge frames must follow the same time-of-day transfer.
std::array<float, 3> g_worldLighting{1.0f, 1.0f, 1.0f};
std::uint32_t g_loggedWorldLighting{0xFFFFFFFFu};
int g_textureWidth{};
std::weak_ptr<const VideoFrame> g_uploadedFrame;
int g_textureHeight{};
const BridgeAssets* g_packedVineMatte{};

struct ParasiteIdle {
  const ParasiteLayout* layout{};
  std::vector<std::uint8_t> ground;
  std::vector<std::uint8_t> pcm;
  const std::uint8_t* frames{};
  std::filesystem::path videoPath;
  detail::ParasiteVideo* video{};
  unsigned groundTexture{}, foregroundTexture{};
  std::int64_t uploadedFrame{-1};
  area::ViewTransform view{};
  bool inArea{}, closed{}, drewGround{}, logged{}, failed{};
  bool active{}, resumed{}, audioFailed{};
  ULONGLONG started{}, lastGainUpdate{};
  float gain{};
  DWORD lastVolume{1001};
  IXAudio2SourceVoice* voice{};
};

std::array<ParasiteIdle, kParasiteLayouts.size()> g_parasites;
struct ParasiteDeath {
  ParasiteIdle playback;
  bool sawClosed{};
  ULONGLONG started{};
};
std::array<ParasiteDeath, kParasiteLayouts.size()> g_parasiteDeaths;
std::array<detail::ParasiteVideo, kParasiteLayouts.size() * 2> g_parasiteVideos;
bool g_loggedActive{};
bool g_loggedFailure{};
bool g_loggedGeometry{};

bool load_hold_frame(const std::filesystem::path& path, const BridgePlacement& placement,
                     int logicalFrame,
                     std::shared_ptr<const VideoFrame>& out) {
  const auto byteCount = static_cast<std::size_t>(placement.mediaWidth) * placement.mediaHeight * 4u;
  if (!std::filesystem::is_regular_file(path) ||
      std::filesystem::file_size(path) != byteCount) {
    return false;
  }
  auto frame = std::make_shared<VideoFrame>();
  frame->width = placement.mediaWidth;
  frame->height = placement.mediaHeight;
  frame->timestamp = timestamp_for_frame(logicalFrame);
  frame->assetFrame = logicalFrame;
  frame->bgra.resize(byteCount);
  std::ifstream stream(path, std::ios::binary);
  if (!stream.read(reinterpret_cast<char*>(frame->bgra.data()),
                   static_cast<std::streamsize>(frame->bgra.size()))) {
    return false;
  }
  out = std::move(frame);
  return true;
}

void load_ilmater_jet(const std::filesystem::path& path) {
  if (!std::filesystem::is_regular_file(path)) return;
  constexpr auto frameBytes = kIlmaterJet.mediaWidth * kIlmaterJet.mediaHeight * 4;
  decltype(g_ilmaterJetFrames) frames;
  std::ifstream stream(path, std::ios::binary);
  if (std::filesystem::file_size(path) != frameBytes * frames.size()) {
    LOG_WARN("Ilmater jet disabled: invalid frame data size");
    return;
  }
  for (auto& output : frames) {
    auto frame = std::make_shared<VideoFrame>();
    frame->width = kIlmaterJet.mediaWidth;
    frame->height = kIlmaterJet.mediaHeight;
    frame->bgra.resize(frameBytes);
    if (!stream.read(reinterpret_cast<char*>(frame->bgra.data()), frameBytes)) {
      LOG_WARN("Ilmater jet disabled: could not read frame data");
      return;
    }
    output = std::move(frame);
  }
  g_ilmaterJetFrames = std::move(frames);
  LOG_INFO("Ilmater jet prepared: {} frames at {} FPS", kIlmaterJet.frameCount, kIlmaterJetFps);
}

void apply_pregraded_matte(VideoFrame& frame, const std::vector<std::uint8_t>& matte) noexcept {
  for (std::size_t pixel = 0; pixel < matte.size(); ++pixel) {
    frame.bgra[pixel * 4 + 3] = matte[pixel];
  }
}

constexpr const char* kVertexSource = R"glsl(
#version 330 core
out vec2 vUv;
uniform vec2 uRectOrigin;
uniform vec2 uRectSize;
uniform vec2 uViewportSize;
uniform bool uFillOutside;

void main() {
    const vec2 positions[6] = vec2[6](
        vec2(0.0, 0.0), vec2(1.0, 0.0), vec2(0.0, 1.0),
        vec2(0.0, 1.0), vec2(1.0, 0.0), vec2(1.0, 1.0)
    );
    vec2 local = positions[gl_VertexID];
    vec2 pixel = uFillOutside ? local * uViewportSize : uRectOrigin + local * uRectSize;
    vec2 clip = vec2(pixel.x / uViewportSize.x * 2.0 - 1.0,
                     1.0 - pixel.y / uViewportSize.y * 2.0);
    gl_Position = vec4(clip, 0.0, 1.0);
    // Media Foundation's RGB32 buffer begins with its top scanline. OpenGL
    // treats that row as texture-v=0, so preserve the original top-to-bottom
    // image by mapping v=0 to the top screen edge.
    vUv = uFillOutside ? (pixel - uRectOrigin) / uRectSize : local;
}
)glsl";

constexpr const char* kFragmentSource = R"glsl(
#version 330 core
in vec2 vUv;
out vec4 outColor;
uniform sampler2D uSource;
uniform bool uPregraded;
uniform bool uFillOutside;
uniform float uShipFlood;
uniform float uShipFade;
uniform vec3 uVineYuv;
uniform float uAlphaScale;
uniform int uPromenadeLayer;
uniform vec2 uRectSize;
uniform vec2 uViewportSize;
uniform vec3 uWorldLighting;
uniform sampler2D uNightRatio;
uniform bool uNightRatioEnabled;

// Spatial presentation gain measured from two consecutive, pixel-aligned
// screenshots: native AR1300 followed by the first transition frame.  BG2EE's
// baked lighting is not uniform over this world rectangle; the sunlit upper
// gate needs substantially more energy than the shaded lower approach.
const float kAr1300Lighting[64] = float[](
    1.357, 1.770, 1.759, 1.745, 1.274, 0.956, 0.955, 0.957,
    1.689, 1.816, 1.783, 0.963, 0.967, 0.962, 0.968, 0.956,
    0.958, 1.402, 1.309, 1.188, 0.947, 0.955, 0.991, 0.945,
    0.940, 0.954, 0.856, 0.937, 0.961, 1.080, 1.053, 1.028,
    0.957, 0.905, 0.939, 1.018, 0.961, 1.028, 0.988, 1.057,
    0.951, 0.957, 0.970, 0.955, 0.951, 0.939, 0.915, 0.976,
    0.963, 0.949, 0.961, 0.962, 0.957, 0.899, 0.895, 0.892,
    0.984, 0.945, 0.979, 0.973, 0.946, 0.967, 0.892, 0.930
);

float ar1300LightingGain(vec2 uv) {
    vec2 grid = clamp(uv, vec2(0.0), vec2(1.0)) * 7.0;
    ivec2 cell = ivec2(min(floor(grid), vec2(6.0)));
    vec2 blend = grid - vec2(cell);
    int topLeft = cell.y * 8 + cell.x;
    float top = mix(kAr1300Lighting[topLeft],
                    kAr1300Lighting[topLeft + 1], blend.x);
    float bottom = mix(kAr1300Lighting[topLeft + 8],
                       kAr1300Lighting[topLeft + 9], blend.x);
    return mix(top, bottom, blend.y);
}

vec4 vineColor() {
    // R8 atlas: full-width luma, interleaved CbCr at half height, then the x1 matte.
    ivec2 size = textureSize(uSource, 0) * ivec2(1, 4) / ivec2(1, 7);
    ivec2 p = clamp(ivec2(vUv * vec2(size)), ivec2(0), size - 1);
    ivec2 chroma = ivec2(p.x & ~1, size.y + p.y / 2);
    float y = texelFetch(uSource, p, 0).r;
    float cb = texelFetch(uSource, chroma, 0).r - (128.0 / 255.0);
    float cr = texelFetch(uSource, chroma + ivec2(1, 0), 0).r - (128.0 / 255.0);
    if (uVineYuv.z == 0.0) {
        y = (y * 255.0 - 16.0) / 219.0;
        cb *= 255.0 / 224.0;
        cr *= 255.0 / 224.0;
    }
    float kr = uVineYuv.x;
    float kb = uVineYuv.y;
    float red = y + 2.0 * (1.0 - kr) * cr;
    float blue = y + 2.0 * (1.0 - kb) * cb;
    float green = (y - kr * red - kb * blue) / (1.0 - kr - kb);
    float matte = texelFetch(uSource, p / 4 + ivec2(0, size.y * 3 / 2), 0).r;
    return vec4(clamp(vec3(red, green, blue) * uWorldLighting, 0.0, 1.0), matte * uAlphaScale);
}

void main() {
    if (uShipFade >= 1.0) {
        outColor = vec4(0.0, 0.0, 0.0, 1.0);
        return;
    }
    if (uFillOutside && (any(lessThan(vUv, vec2(0.0))) || any(greaterThan(vUv, vec2(1.0))))) {
        outColor = vec4(vec3(0.0), mix(uAlphaScale, 1.0, uShipFade));
        return;
    }
    if (uVineYuv.x > 0.0) {
        outColor = vineColor();
        return;
    }
    // The source bridge frames need the same AR1300 presentation transform as
    // the native map. These coefficients
    // were fitted from matching pixels in the native closed-bridge crop and an
    // in-game capture of AR1300.  Apply the same transform to every decoded
    // frame; no spatial mask or animation-phase adjustment is involved.
    vec4 sampleColor = texture(uSource, vUv);
    if (uPromenadeLayer != 0) {
        vec2 edge = min(vUv, vec2(1.0) - vUv) * vec2(textureSize(uSource, 0));
        float coverage = smoothstep(0.0, 22.0, min(edge.x, edge.y));
        if (uPromenadeLayer == 2) coverage *= sampleColor.a;
        outColor = vec4(sampleColor.rgb, coverage * uAlphaScale);
        return;
    }
    if (uPregraded) {
        float opacity = sampleColor.a * uAlphaScale;
        if (uShipFlood >= 1.0) {
            // Pale foam occludes sprites first, then the darker water behind it.
            float foam = smoothstep(0.35, 0.65, min(sampleColor.g, sampleColor.b));
            opacity *= mix(foam, 1.0, uShipFlood - 1.0);
        }
        if (uShipFade > 0.0) {
            // Fold a black screen-wide pass into the foreground. This fades
            // the water and everything visible through its matte together.
            float visible = opacity * (1.0 - uShipFade);
            float coverage = visible + uShipFade;
            outColor = vec4(sampleColor.rgb * (visible / coverage), coverage);
            return;
        }
        vec3 lit = sampleColor.rgb * uWorldLighting;
        if (uNightRatioEnabled) lit *= texture(uNightRatio, vUv).rgb * 2.0;
        outColor = vec4(clamp(lit, 0.0, 1.0), opacity);
        return;
    }
    vec3 source = sampleColor.rgb;
    vec3 presentationSource = pow(max(source, vec3(0.0)), vec3(1.05));
    mat3 ar1300Presentation = mat3(
         0.612465,  0.177050,  0.090400,
        -0.114695,  0.305485, -0.001538,
        -0.007613,  0.007816,  0.418410
    );
    vec3 graded = ar1300Presentation * presentationSource +
                  vec3(0.018913, 0.014819, 0.002986);
    graded *= ar1300LightingGain(vUv) * uWorldLighting;
    vec2 edgePixels = min(vUv, vec2(1.0) - vUv) * uRectSize;
    float edgeDistance = min(edgePixels.x, edgePixels.y);
    float alpha = smoothstep(0.0, 64.0, edgeDistance);
    outColor = vec4(clamp(graded, 0.0, 1.0), alpha);
}
)glsl";

struct DrawState {
  int framebuffer{};
  int program{};
  int activeTexture{};
  int texture0Binding{};
  int vertexArray{};
  int blendSource{};
  int blendDestination{};
  bool blend{};
  bool cull{};
  bool depth{};
  bool scissor{};
  bool stencil{};
  bool framebufferSrgb{};
};

template <typename T>
void release_com(T*& value) noexcept {
  if (value) value->Release();
  value = nullptr;
}

bool ensure_audio_mixer() noexcept {
  if (g_audioMaster) return true;
  using CreateMixer = HRESULT (WINAPI*)(IXAudio2**, UINT32, XAUDIO2_PROCESSOR);
  if (!g_audioModule)
    g_audioModule = LoadLibraryExW(L"xaudio2_9.dll", nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32);
  if (!g_audioModule) return false;
  const auto create = reinterpret_cast<CreateMixer>(GetProcAddress(g_audioModule, "XAudio2Create"));
  if (!create) return false;
  const HRESULT com = CoInitializeEx(nullptr, COINIT_MULTITHREADED);
  if (FAILED(com) && com != RPC_E_CHANGED_MODE) return false;
  const bool ready = SUCCEEDED(create(&g_audioMixer, 0, XAUDIO2_DEFAULT_PROCESSOR)) &&
      SUCCEEDED(g_audioMixer->CreateMasteringVoice(&g_audioMaster)) &&
      SUCCEEDED(g_audioMaster->SetVolume(g_sfxVolume / 100.0f));
  if (!ready) {
    if (g_audioMaster) g_audioMaster->DestroyVoice();
    g_audioMaster = nullptr;
    release_com(g_audioMixer);
  }
  if (SUCCEEDED(com)) CoUninitialize();
  return ready;
}

void stop_audio() noexcept {
  if (g_transitionVoice) g_transitionVoice->DestroyVoice();
  g_transitionVoice = nullptr;
  g_transitionPcm.clear();
}

bool read_pcm_wave(const std::filesystem::path& path, WAVEFORMATEX& format) {
  std::ifstream stream(path, std::ios::binary | std::ios::ate);
  const auto fileSize = stream.tellg();
  stream.seekg(0);
  const auto read = [&](auto& value) {
    return static_cast<bool>(stream.read(reinterpret_cast<char*>(&value), sizeof(value)));
  };
  std::array<char, 4> id{};
  const std::string_view tag(id.data(), id.size());
  std::uint32_t size{};
  if (!read(id) || tag != "RIFF" || !read(size)) return false;
  const auto end = static_cast<std::streamoff>(size) + 8;
  if (end < 12 || end > fileSize || !read(id) || tag != "WAVE") return false;
  while (stream && stream.tellg() <= end - 8 && read(id) && read(size)) {
    const auto dataAt = static_cast<std::streamoff>(stream.tellg());
    const auto next = dataAt + size + (size & 1);
    if (next > end) return false;
    if (tag == "fmt ") {
      PCMWAVEFORMAT pcm{};
      if (size < sizeof(pcm) || !read(pcm)) return false;
      const auto& wf = pcm.wf;
      if (wf.wFormatTag != WAVE_FORMAT_PCM || (wf.nChannels != 1 && wf.nChannels != 2) ||
          pcm.wBitsPerSample != 16 || wf.nSamplesPerSec < XAUDIO2_MIN_SAMPLE_RATE ||
          wf.nSamplesPerSec > XAUDIO2_MAX_SAMPLE_RATE || wf.nBlockAlign != wf.nChannels * 2 ||
          wf.nAvgBytesPerSec != wf.nSamplesPerSec * wf.nBlockAlign) return false;
      format = {wf.wFormatTag, wf.nChannels, wf.nSamplesPerSec, wf.nAvgBytesPerSec,
                wf.nBlockAlign, pcm.wBitsPerSample, 0};
    } else if (tag == "data") {
      if (!format.nBlockAlign || !size || size > XAUDIO2_MAX_BUFFER_BYTES ||
          size % format.nBlockAlign) return false;
      g_transitionPcm.resize(size);
      return static_cast<bool>(stream.read(reinterpret_cast<char*>(g_transitionPcm.data()), size));
    }
    stream.seekg(next);
  }
  return false;
}

void start_audio(const BridgeAssets& assets, Direction direction, int assetFrame) noexcept {
  try {
    stop_audio();
    const auto& path = direction == Direction::Opening ? assets.openingAudio : assets.closingAudio;
    if (!std::filesystem::is_regular_file(path)) return;

    // The legacy waveaudio driver can reject long absolute filenames even when the file exists.
    WAVEFORMATEX format{};
    if (!read_pcm_wave(path, format)) {
      LOG_WARN("{} bridge transition audio is not a valid PCM WAV: {}",
               assets.placement->area, path.filename().string());
      stop_audio();
      return;
    }
    const auto timestamp =
        timestamp_for_frame(std::clamp(assetFrame, 0, assets.placement->asset_last_frame(direction)));
    const auto startSample = timestamp * format.nSamplesPerSec / kHundredNanosecondsPerSecond;
    if (startSample >= static_cast<std::int64_t>(g_transitionPcm.size() / format.nBlockAlign)) {
      stop_audio();
      return;
    }
    XAUDIO2_BUFFER audio{};
    audio.Flags = XAUDIO2_END_OF_STREAM;
    audio.AudioBytes = static_cast<UINT32>(g_transitionPcm.size());
    audio.pAudioData = g_transitionPcm.data();
    audio.PlayBegin = static_cast<UINT32>(startSample);
    if (!ensure_audio_mixer() ||
        FAILED(g_audioMixer->CreateSourceVoice(&g_transitionVoice, &format)) ||
        FAILED(g_transitionVoice->SubmitSourceBuffer(&audio)) ||
        FAILED(g_transitionVoice->Start())) {
      LOG_WARN("{} bridge transition audio could not start on the SFX mixer",
               assets.placement->area);
      stop_audio();
    }
  } catch (...) {
    stop_audio();
  }
}

bool submit_request_locked(const BridgeAssets& assets, Direction direction, int startLogicalFrame,
                           const char* reason) {
  ++g_requestedSerial;
  g_requestedDirection = direction;
  g_requestedStartLogicalFrame = std::clamp(startLogicalFrame, 0, assets.placement->last_frame());
  g_requestedAssets = &assets;
  g_requestedAt = GetTickCount64();
  g_decodedFrames.clear();
  g_streamEndedSerial = 0;
  g_failedSerial = 0;
  if (uses_framing(*assets.placement)) {
    g_movementPlacement.store(assets.placement, std::memory_order_release);
    const auto readingMs = is_vine(*assets.placement) ? kVineReadingMs : 0;
    g_partyMovementDeadline.store(g_requestedAt + readingMs + 8'000, std::memory_order_release);
  }
  g_decodeWake.notify_all();
  LOG_INFO("{} bridge transition requested: {}, logical frame {}, serial {}, source={}",
           assets.placement->area, direction_name(direction), g_requestedStartLogicalFrame,
           g_requestedSerial, reason);
  return true;
}

void set_capability(const game::gl::OpenGLFunctions& gl, unsigned capability, bool enabled) noexcept {
  if (enabled)
    gl.glEnable(capability);
  else
    gl.glDisable(capability);
}

bool capture_draw_state(const game::gl::OpenGLFunctions& gl, DrawState& state) noexcept {
  if (!gl.glGetIntegerv || !gl.glIsEnabled || !gl.glActiveTexture || !gl.glBindTexture ||
      !gl.glBindVertexArray || !gl.glUseProgram || !gl.glBlendFunc) {
    return false;
  }
  gl.glGetIntegerv(game::gl::FRAMEBUFFER_BINDING, &state.framebuffer);
  gl.glGetIntegerv(game::gl::CURRENT_PROGRAM, &state.program);
  gl.glGetIntegerv(game::gl::ACTIVE_TEXTURE, &state.activeTexture);
  gl.glGetIntegerv(game::gl::VERTEX_ARRAY_BINDING, &state.vertexArray);
  gl.glGetIntegerv(game::gl::BLEND_SRC, &state.blendSource);
  gl.glGetIntegerv(game::gl::BLEND_DST, &state.blendDestination);
  state.blend = gl.glIsEnabled(game::gl::BLEND) != 0;
  state.cull = gl.glIsEnabled(game::gl::CULL_FACE) != 0;
  state.depth = gl.glIsEnabled(game::gl::DEPTH_TEST) != 0;
  state.scissor = gl.glIsEnabled(game::gl::SCISSOR_TEST) != 0;
  state.stencil = gl.glIsEnabled(game::gl::STENCIL_TEST) != 0;
  state.framebufferSrgb = gl.glIsEnabled(game::gl::FRAMEBUFFER_SRGB) != 0;
  gl.glActiveTexture(game::gl::TEXTURE0);
  gl.glGetIntegerv(game::gl::TEXTURE_BINDING_2D, &state.texture0Binding);
  return true;
}

void restore_draw_state(const game::gl::OpenGLFunctions& gl, const DrawState& state) noexcept {
  gl.glBlendFunc(static_cast<unsigned>(state.blendSource),
                 static_cast<unsigned>(state.blendDestination));
  gl.glBindTexture(game::gl::TEXTURE_2D, static_cast<unsigned>(state.texture0Binding));
  gl.glBindVertexArray(static_cast<unsigned>(state.vertexArray));
  gl.glUseProgram(static_cast<unsigned>(state.program));
  gl.glActiveTexture(static_cast<unsigned>(state.activeTexture));
  set_capability(gl, game::gl::BLEND, state.blend);
  set_capability(gl, game::gl::CULL_FACE, state.cull);
  set_capability(gl, game::gl::DEPTH_TEST, state.depth);
  set_capability(gl, game::gl::SCISSOR_TEST, state.scissor);
  set_capability(gl, game::gl::STENCIL_TEST, state.stencil);
  set_capability(gl, game::gl::FRAMEBUFFER_SRGB, state.framebufferSrgb);
}

std::string shader_log(const game::gl::OpenGLFunctions& gl, unsigned shader) {
  int length = 0;
  gl.glGetShaderiv(shader, kInfoLogLength, &length);
  if (length <= 1) return {};
  std::string result(static_cast<std::size_t>(length), '\0');
  int written = 0;
  gl.glGetShaderInfoLog(shader, length, &written, result.data());
  if (written >= 0 && written < length) result.resize(static_cast<std::size_t>(written));
  return result;
}

std::string program_log(const game::gl::OpenGLFunctions& gl, unsigned program) {
  int length = 0;
  gl.glGetProgramiv(program, kInfoLogLength, &length);
  if (length <= 1) return {};
  std::string result(static_cast<std::size_t>(length), '\0');
  int written = 0;
  gl.glGetProgramInfoLog(program, length, &written, result.data());
  if (written >= 0 && written < length) result.resize(static_cast<std::size_t>(written));
  return result;
}

unsigned compile_shader(const game::gl::OpenGLFunctions& gl, unsigned type, const char* source) {
  const unsigned shader = gl.glCreateShader(type);
  if (!shader) return 0;
  gl.glShaderSource(shader, 1, &source, nullptr);
  gl.glCompileShader(shader);
  int compiled = 0;
  gl.glGetShaderiv(shader, kCompileStatus, &compiled);
  if (compiled) return shader;
  LOG_ERROR("AR1300 bridge transition shader compilation failed: {}", shader_log(gl, shader));
  gl.glDeleteShader(shader);
  return 0;
}

void forget_gl_resources() noexcept {
  g_context = nullptr;
  g_program = 0;
  g_texture = 0;
  g_vao = 0;
  g_sourceUniform = -1;
  g_pregradedUniform = -1;
  g_fillOutsideUniform = -1;
  g_shipFloodUniform = -1;
  g_promenadeLayerUniform = -1;
  g_shipFadeUniform = -1;
  g_vineYuvUniform = -1;
  g_alphaScaleUniform = -1;
  g_rectOriginUniform = -1;
  g_rectSizeUniform = -1;
  g_viewportUniform = -1;
  g_worldLightingUniform = -1;
  g_nightRatioUniform = -1;
  g_nightRatioEnabledUniform = -1;
  g_nightRatioTexture = 0;
  g_nightRatioUploaded = nullptr;
  g_textureWidth = 0;
  g_textureHeight = 0;
  g_uploadedFrame.reset();
  g_packedVineMatte = nullptr;
  for (auto& idle : g_parasites) {
    idle.groundTexture = idle.foregroundTexture = 0;
    idle.uploadedFrame = -1;
  }
  for (auto& death : g_parasiteDeaths) {
    death.playback.foregroundTexture = 0;
    death.playback.uploadedFrame = -1;
  }
}

bool initialize_gl_resources(const game::gl::OpenGLFunctions& gl, HGLRC context) {
  if (!gl.shaderObjectsAvailable || !gl.shaderIntrospectionAvailable || !gl.uniformApiAvailable ||
      !gl.textureUploadAvailable || !gl.glTexSubImage2D || !gl.glGenVertexArrays ||
      !gl.glBindVertexArray || !gl.glDeleteVertexArrays || !gl.glDrawArrays || !gl.glIsEnabled ||
      !gl.glEnable || !gl.glDisable || !gl.glBlendFunc) {
    LOG_ERROR("AR1300 bridge transition unavailable: required OpenGL entry points are missing");
    return false;
  }

  const unsigned vertex = compile_shader(gl, kVertexShader, kVertexSource);
  if (!vertex) return false;
  const unsigned fragment = compile_shader(gl, kFragmentShader, kFragmentSource);
  if (!fragment) {
    gl.glDeleteShader(vertex);
    return false;
  }

  const unsigned program = gl.glCreateProgram();
  gl.glAttachShader(program, vertex);
  gl.glAttachShader(program, fragment);
  gl.glLinkProgram(program);
  gl.glDeleteShader(vertex);
  gl.glDeleteShader(fragment);
  int linked = 0;
  gl.glGetProgramiv(program, kLinkStatus, &linked);
  if (!linked) {
    LOG_ERROR("AR1300 bridge transition shader link failed: {}", program_log(gl, program));
    gl.glDeleteProgram(program);
    return false;
  }

  unsigned texture = 0;
  unsigned vao = 0;
  gl.glGenTextures(1, &texture);
  gl.glGenVertexArrays(1, &vao);
  if (!texture || !vao) {
    if (texture) gl.glDeleteTextures(1, &texture);
    if (vao) gl.glDeleteVertexArrays(1, &vao);
    gl.glDeleteProgram(program);
    LOG_ERROR("AR1300 bridge transition could not allocate OpenGL objects");
    return false;
  }

  g_context = context;
  g_program = program;
  g_texture = texture;
  g_vao = vao;
  g_sourceUniform = gl.glGetUniformLocation(program, "uSource");
  g_pregradedUniform = gl.glGetUniformLocation(program, "uPregraded");
  g_fillOutsideUniform = gl.glGetUniformLocation(program, "uFillOutside");
  g_shipFloodUniform = gl.glGetUniformLocation(program, "uShipFlood");
  g_promenadeLayerUniform = gl.glGetUniformLocation(program, "uPromenadeLayer");
  g_shipFadeUniform = gl.glGetUniformLocation(program, "uShipFade");
  g_vineYuvUniform = gl.glGetUniformLocation(program, "uVineYuv");
  g_alphaScaleUniform = gl.glGetUniformLocation(program, "uAlphaScale");
  g_rectOriginUniform = gl.glGetUniformLocation(program, "uRectOrigin");
  g_rectSizeUniform = gl.glGetUniformLocation(program, "uRectSize");
  g_viewportUniform = gl.glGetUniformLocation(program, "uViewportSize");
  g_worldLightingUniform = gl.glGetUniformLocation(program, "uWorldLighting");
  g_nightRatioUniform = gl.glGetUniformLocation(program, "uNightRatio");
  g_nightRatioEnabledUniform = gl.glGetUniformLocation(program, "uNightRatioEnabled");
  LOG_INFO("AR1300 bridge transition renderer initialized");
  return true;
}

bool upload_vine_nv12(const game::gl::OpenGLFunctions& gl, const VideoFrame& frame,
                      const BridgeAssets& assets) noexcept {
  const int videoRows = frame.height * 3 / 2;
  const auto& placement = *assets.placement;
  const int atlasHeight = videoRows + placement.mediaHeight;
  if (frame.nv12.size() != static_cast<std::size_t>(frame.width) * videoRows ||
      assets.matte.size() != static_cast<std::size_t>(placement.mediaWidth) * placement.mediaHeight) {
    return false;
  }
  int unpackAlignment = 4;
  gl.glGetIntegerv(game::gl::UNPACK_ALIGNMENT, &unpackAlignment);
  game::gl::discard_errors();
  gl.glPixelStorei(game::gl::UNPACK_ALIGNMENT, 1);
  gl.glBindTexture(game::gl::TEXTURE_2D, g_texture);
  if (g_packedVineMatte != &assets) {
    gl.glTexParameteri(game::gl::TEXTURE_2D, game::gl::TEXTURE_MIN_FILTER, game::gl::NEAREST);
    gl.glTexParameteri(game::gl::TEXTURE_2D, game::gl::TEXTURE_MAG_FILTER, game::gl::NEAREST);
    gl.glTexParameteri(game::gl::TEXTURE_2D, game::gl::TEXTURE_MAX_LEVEL, 0);
    gl.glTexImage2D(game::gl::TEXTURE_2D, 0, game::gl::R8, frame.width, atlasHeight,
                    0, game::gl::RED, game::gl::UNSIGNED_BYTE, nullptr);
    gl.glTexSubImage2D(game::gl::TEXTURE_2D, 0, 0, videoRows,
                       placement.mediaWidth, placement.mediaHeight, game::gl::RED,
                       game::gl::UNSIGNED_BYTE, assets.matte.data());
  }
  gl.glTexSubImage2D(game::gl::TEXTURE_2D, 0, 0, 0, frame.width, videoRows,
                     game::gl::RED, game::gl::UNSIGNED_BYTE, frame.nv12.data());
  gl.glPixelStorei(game::gl::UNPACK_ALIGNMENT, unpackAlignment);
  g_textureWidth = g_textureHeight = 0;
  const bool uploaded = game::gl::check_error("VINE NV12 texture upload");
  g_packedVineMatte = uploaded ? &assets : nullptr;
  return uploaded;
}

bool upload_frame(const game::gl::OpenGLFunctions& gl, const VideoFrame& frame,
                  const BridgeAssets& assets) noexcept {
  if (!frame.nv12.empty()) return upload_vine_nv12(gl, frame, assets);
  if (frame.width <= 0 || frame.height <= 0 || frame.bgra.size() !=
          static_cast<std::size_t>(frame.width) * static_cast<std::size_t>(frame.height) * 4u) {
    return false;
  }
  int unpackAlignment = 4;
  gl.glGetIntegerv(game::gl::UNPACK_ALIGNMENT, &unpackAlignment);
  game::gl::discard_errors();
  gl.glPixelStorei(game::gl::UNPACK_ALIGNMENT, 1);
  gl.glBindTexture(game::gl::TEXTURE_2D, g_texture);
  g_packedVineMatte = nullptr;
  const bool nearest = is_vine(*assets.placement);
  const int filter = static_cast<int>(nearest ? game::gl::NEAREST : game::gl::LINEAR);
  gl.glTexParameteri(game::gl::TEXTURE_2D, game::gl::TEXTURE_MIN_FILTER, filter);
  gl.glTexParameteri(game::gl::TEXTURE_2D, game::gl::TEXTURE_MAG_FILTER, filter);
  gl.glTexParameteri(game::gl::TEXTURE_2D, game::gl::TEXTURE_WRAP_S,
                     static_cast<int>(game::gl::CLAMP_TO_EDGE));
  gl.glTexParameteri(game::gl::TEXTURE_2D, game::gl::TEXTURE_WRAP_T,
                     static_cast<int>(game::gl::CLAMP_TO_EDGE));
  gl.glTexParameteri(game::gl::TEXTURE_2D, game::gl::TEXTURE_MAX_LEVEL, 0);
  if (g_textureWidth != frame.width || g_textureHeight != frame.height) {
    gl.glTexImage2D(game::gl::TEXTURE_2D, 0, static_cast<int>(game::gl::RGBA8), frame.width,
                    frame.height, 0, game::gl::BGRA, game::gl::UNSIGNED_BYTE, nullptr);
    g_textureWidth = frame.width;
    g_textureHeight = frame.height;
  }
  gl.glTexSubImage2D(game::gl::TEXTURE_2D, 0, 0, 0, frame.width, frame.height, game::gl::BGRA,
                     game::gl::UNSIGNED_BYTE, frame.bgra.data());
  gl.glPixelStorei(game::gl::UNPACK_ALIGNMENT, unpackAlignment);
  return game::gl::check_error("Bridge transition texture upload");
}

bool queue_frame(std::uint64_t serial, std::shared_ptr<const VideoFrame> frame, std::size_t limit) {
  std::unique_lock lock(g_decodeMutex);
  g_decodeWake.wait(lock, [&] {
    return g_stopping || serial != g_requestedSerial || g_decodedFrames.size() < limit;
  });
  if (g_stopping || serial != g_requestedSerial) return false;
  g_decodedFrames.push_back(std::move(frame));
  g_decodeWake.notify_all();
  return true;
}

bool decode_video(const BridgeAssets& assets, std::uint64_t serial, Direction direction,
                  int startLogicalFrame) {
  CoInitializeEx(nullptr, COINIT_MULTITHREADED);
  IMFSourceReader* reader = nullptr;
  IMFAttributes* readerAttributes = nullptr;
  IMFMediaType* nativeType = nullptr;
  IMFMediaType* requestedType = nullptr;
  IMFMediaType* actualType = nullptr;
  bool success = false;

  const auto cleanup = [&] {
    release_com(nativeType);
    release_com(actualType);
    release_com(requestedType);
    release_com(readerAttributes);
    release_com(reader);
    CoUninitialize();
  };

  // An H.264 source reader ordinarily exposes an NV12 decoder output.  Ask
  // Media Foundation to insert its software video processor so the reader can
  // produce the RGB32 pixels consumed by our OpenGL upload. Without this
  // attribute, SetCurrentMediaType() rejects this conversion with
  // MF_E_INVALIDMEDIATYPE on the retail Windows decoder.
  HRESULT result = MFCreateAttributes(&readerAttributes, 1);
  if (SUCCEEDED(result)) {
    result = readerAttributes->SetUINT32(MF_SOURCE_READER_ENABLE_VIDEO_PROCESSING, TRUE);
  }
  if (SUCCEEDED(result)) {
    const auto& videoPath =
        direction == Direction::Opening ? assets.openingVideo : assets.closingVideo;
    result = MFCreateSourceReaderFromURL(videoPath.c_str(), readerAttributes, &reader);
  }
  if (FAILED(result) || !reader) {
    LOG_ERROR("{} bridge transition: cannot open video (HRESULT 0x{:08X})",
              assets.placement->area, static_cast<unsigned>(result));
    cleanup();
    return false;
  }
  const auto& placement = *assets.placement;
  UINT32 nativeWidth = 0, nativeHeight = 0;
  UINT32 matrix = MFVideoTransferMatrix_Unknown;
  UINT32 range = MFNominalRange_Unknown;
  bool useNv12 = false;
  if (is_vine(placement) && &placement != &kVines[1].video && !assets.matte.empty() &&
      SUCCEEDED(reader->GetNativeMediaType(kFirstVideoStream, 0, &nativeType)) &&
      SUCCEEDED(MFGetAttributeSize(nativeType, MF_MT_FRAME_SIZE, &nativeWidth, &nativeHeight))) {
    useNv12 = is_vine_hd(placement, nativeWidth, nativeHeight);
    (void)nativeType->GetUINT32(MF_MT_YUV_MATRIX, &matrix);
    (void)nativeType->GetUINT32(MF_MT_VIDEO_NOMINAL_RANGE, &range);
  }
  result = MFCreateMediaType(&requestedType);
  if (SUCCEEDED(result)) result = requestedType->SetGUID(MF_MT_MAJOR_TYPE, MFMediaType_Video);
  if (SUCCEEDED(result)) {
    result = requestedType->SetGUID(MF_MT_SUBTYPE, useNv12 ? MFVideoFormat_NV12 : MFVideoFormat_RGB32);
  }
  if (SUCCEEDED(result)) {
    result = reader->SetCurrentMediaType(kFirstVideoStream, nullptr, requestedType);
  }
  if (SUCCEEDED(result)) {
    result = reader->GetCurrentMediaType(kFirstVideoStream, &actualType);
  }
  UINT32 width = 0;
  UINT32 height = 0;
  UINT32 rawStride = 0;
  if (SUCCEEDED(result)) result = MFGetAttributeSize(actualType, MF_MT_FRAME_SIZE, &width, &height);
  if (SUCCEEDED(result)) (void)actualType->GetUINT32(MF_MT_DEFAULT_STRIDE, &rawStride);
  const auto lastFrame = placement.asset_last_frame(direction);
  const bool vineHd = !assets.matte.empty() && is_vine_hd(placement, width, height);
  const bool matteSizeMatches = assets.matte.empty() ||
      (width == static_cast<UINT32>(placement.mediaWidth) &&
       height == static_cast<UINT32>(placement.mediaHeight));
  if (FAILED(result) || width == 0 || height == 0 ||
      (useNv12 && (!vineHd || nativeWidth != width || nativeHeight != height)) ||
      (!vineHd && (width > 4096 || height > 4096 || !matteSizeMatches))) {
    LOG_ERROR("{} bridge transition: unsupported decoded frame format (HRESULT 0x{:08X})",
              assets.placement->area, static_cast<unsigned>(result));
    cleanup();
    return false;
  }
  if (useNv12) {
    UINT32 value = 0;
    if (SUCCEEDED(actualType->GetUINT32(MF_MT_YUV_MATRIX, &value)) && value) matrix = value;
    if (SUCCEEDED(actualType->GetUINT32(MF_MT_VIDEO_NOMINAL_RANGE, &value)) && value) range = value;
  }
  const auto yuvParameters = vine_yuv_parameters(matrix, range);
  const auto stride = rawStride == 0 ? static_cast<LONG>(width * 4)
                                     : static_cast<LONG>(rawStride);
  const auto framePixels = static_cast<std::size_t>(width) * height;
  const auto frameBytes = useNv12 ? framePixels * 3 / 2 : framePixels * 4;
  const auto queueLimit = vineHd
      ? std::clamp(kVineHdCacheBytes / frameBytes, std::size_t{2}, kFrameCacheLimit)
      : kFrameCacheLimit;
  std::vector<std::uint8_t> vineHdMatte;
  if (vineHd && !useNv12) {
    // Keep the installed world-space coverage at x1, including its feather.
    vineHdMatte.resize(framePixels);
    for (UINT32 y = 0; y < height; ++y) {
      const auto* source = assets.matte.data() + (y / kVineHdScale) * placement.mediaWidth;
      auto* target = vineHdMatte.data() + static_cast<std::size_t>(y) * width;
      for (UINT32 x = 0; x < width; ++x) target[x] = source[x / kVineHdScale];
    }
  }
  const auto& matte = vineHd ? vineHdMatte : assets.matte;
  const int startAssetFrame = frame_for(placement, direction, startLogicalFrame);
  if (startAssetFrame > 0) {
    PROPVARIANT position{};
    position.vt = VT_I8;
    position.hVal.QuadPart = timestamp_for_frame(startAssetFrame);
    result = reader->SetCurrentPosition(GUID_NULL, position);
    if (FAILED(result)) {
      LOG_ERROR("{} bridge transition: seek to asset frame {} failed (HRESULT 0x{:08X})",
                assets.placement->area, startAssetFrame, static_cast<unsigned>(result));
      cleanup();
      return false;
    }
  }

  for (;;) {
    {
      std::lock_guard lock(g_decodeMutex);
      if (g_stopping || serial != g_requestedSerial) break;
    }
    DWORD streamFlags = 0;
    LONGLONG timestamp = 0;
    IMFSample* sample = nullptr;
    result = reader->ReadSample(kFirstVideoStream, 0, nullptr, &streamFlags,
                                &timestamp, &sample);
    if (FAILED(result)) {
      release_com(sample);
      LOG_ERROR("{} bridge transition: video decode failed (HRESULT 0x{:08X})",
                assets.placement->area, static_cast<unsigned>(result));
      cleanup();
      return false;
    }
    if ((streamFlags & MF_SOURCE_READERF_ENDOFSTREAM) != 0) {
      release_com(sample);
      success = true;
      break;
    }
    if (!sample) continue;

    const int assetFrame = std::clamp(
        static_cast<int>((timestamp * 24 + kHundredNanosecondsPerSecond / 2) /
                         kHundredNanosecondsPerSecond),
        0, lastFrame);
    if (assetFrame < startAssetFrame) {
      release_com(sample);
      continue;
    }

    IMFMediaBuffer* buffer = nullptr;
    result = sample->ConvertToContiguousBuffer(&buffer);
    release_com(sample);
    if (FAILED(result) || !buffer) {
      release_com(buffer);
      LOG_ERROR("{} bridge transition: video sample cannot be made contiguous", assets.placement->area);
      cleanup();
      return false;
    }
    BYTE* data = nullptr;
    DWORD maxLength = 0;
    DWORD currentLength = 0;
    result = buffer->Lock(&data, &maxLength, &currentLength);
    if (FAILED(result) || !data || currentLength < frameBytes) {
      if (SUCCEEDED(result)) buffer->Unlock();
      release_com(buffer);
      LOG_ERROR("{} bridge transition: decoded frame has an invalid buffer", assets.placement->area);
      cleanup();
      return false;
    }

    auto frame = std::make_shared<VideoFrame>();
    frame->width = static_cast<int>(width);
    frame->height = static_cast<int>(height);
    frame->timestamp = timestamp;
    frame->assetFrame = assetFrame;
    if (useNv12) {
      // IMFMediaBuffer::Lock exposes the contiguous Y + UV representation.
      frame->nv12.assign(data, data + frameBytes);
      frame->yuvParameters = yuvParameters;
      buffer->Unlock();
      release_com(buffer);
      if (!queue_frame(serial, std::move(frame), queueLimit)) break;
      continue;
    }
    frame->bgra.resize(framePixels * 4u);
    const auto rowBytes = static_cast<std::size_t>(width) * 4u;
    for (UINT32 row = 0; row < height; ++row) {
      const auto sourceRow = stride >= 0 ? static_cast<std::ptrdiff_t>(row) * stride
                                         : static_cast<std::ptrdiff_t>(height - 1 - row) * -stride;
      std::copy_n(data + sourceRow, rowBytes, frame->bgra.data() + static_cast<std::size_t>(row) * rowBytes);
    }
    buffer->Unlock();
    release_com(buffer);
    // Keep the HD clip's native samples at both endpoints.
    if (!vineHd && !is_arnise(placement) && (assetFrame == 0 || assetFrame == lastFrame)) {
      const bool closed = (assetFrame == 0) == (direction == Direction::Opening);
      const auto& endpoint = closed ? assets.closedHoldFrame : assets.openHoldFrame;
      frame->bgra = endpoint->bgra;
    } else {
      apply_pregraded_matte(*frame, matte);
    }
    if (&placement == &kPromenade) {
      // Share the RGB texture across the terrain and foreground draws. Its
      // alpha channel carries the foreground smoke only.
      constexpr int maskWidth = kPromenade.mediaWidth / kPromenadeMaskScale;
      constexpr int maskHeight = kPromenade.mediaHeight / kPromenadeMaskScale;
      const auto* mask = g_promenadeSmoke.data() + assetFrame * maskWidth * maskHeight;
      for (UINT32 row = 0; row < height; ++row) {
        for (UINT32 column = 0; column < width; ++column) {
          frame->bgra[(static_cast<std::size_t>(row) * width + column) * 4 + 3] =
              mask[row / kPromenadeMaskScale * maskWidth + column / kPromenadeMaskScale];
        }
      }
    }
    if (!queue_frame(serial, std::move(frame), queueLimit)) break;
  }

  cleanup();
  return success;
}

void decoder_thread_main() noexcept {
  try {
    for (;;) {
      std::uint64_t serial = 0;
      Direction direction = Direction::Opening;
      int startLogicalFrame = 0;
      const BridgeAssets* assets = nullptr;
      {
        std::unique_lock lock(g_decodeMutex);
        g_decodeWake.wait(lock, [] { return g_stopping || g_requestedSerial != g_handledSerial; });
        if (g_stopping) return;
        serial = g_requestedSerial;
        direction = g_requestedDirection;
        startLogicalFrame = g_requestedStartLogicalFrame;
        assets = g_requestedAssets;
        g_handledSerial = serial;
        g_streamEndedSerial = 0;
        g_failedSerial = 0;
        g_decodedFrames.clear();
        g_decodeWake.notify_all();
      }
      if (!assets) continue;
      const bool success = decode_video(*assets, serial, direction, startLogicalFrame);
      std::lock_guard lock(g_decodeMutex);
      if (!g_stopping && serial == g_requestedSerial) {
        if (success)
          g_streamEndedSerial = serial;
        else {
          g_failedSerial = serial;
          if (uses_framing(*assets->placement)) {
            g_partyMovementDeadline.store(0, std::memory_order_release);
          }
        }
        g_decodeWake.notify_all();
      }
    }
  } catch (...) {
    std::lock_guard lock(g_decodeMutex);
    g_failedSerial = g_requestedSerial;
    g_partyMovementDeadline.store(0, std::memory_order_release);
    g_decodeWake.notify_all();
    LOG_ERROR("AR1300 bridge transition decoder stopped after an unexpected exception");
  }
}

unsigned __stdcall decoder_thread_entry(void*) noexcept {
  decoder_thread_main();
  return 0;
}

bool acquire_playback_frame(const BridgeAssets& assets, std::int64_t nowTicks,
                            std::shared_ptr<const VideoFrame>& out, AudioUpdate& audio, float& opacity) {
  audio = {};
  opacity = 1.0f;
  std::lock_guard lock(g_decodeMutex);
  if (g_requestedAssets != &assets) return false;
  const auto& placement = *assets.placement;
  const auto lastFrame = placement.last_frame();
  if (g_renderSerial != g_requestedSerial) {
    g_renderSerial = g_requestedSerial;
    g_renderDirection = g_requestedDirection;
    g_renderStartLogicalFrame = g_requestedStartLogicalFrame;
    g_renderStartAssetFrame =
        frame_for(placement, g_renderDirection, g_renderStartLogicalFrame);
    g_playing = false;
    g_waitingForStart = g_renderSerial != 0;
    g_playStartTicks = 0;
    // Keep the current image visible while the decoder seeks to the matching
    // frame in the opposite stream. It is replaced only when that frame is
    // ready, so a direction change never flashes the native map.
    // For a new transition from rest there is no current video frame to keep:
    // cover the engine's already-switched WED tiles immediately with the old
    // endpoint until Media Foundation produces the first requested sample.
    if (!g_displayFrame) {
      if (g_renderStartLogicalFrame == 0) {
        g_displayFrame = assets.closedHoldFrame;
        g_displayLogicalFrame = 0;
      } else if (g_renderStartLogicalFrame == lastFrame) {
        g_displayFrame = assets.openHoldFrame;
        g_displayLogicalFrame = lastFrame;
      }
    }
    audio.stop = true;
  }
  if (g_renderSerial == 0) {
    g_displayFrame.reset();
    g_displayLogicalFrame = -1;
    return false;
  }
  if (g_failedSerial == g_renderSerial) {
    g_playing = false;
    g_waitingForStart = false;
    g_displayFrame.reset();
    g_displayLogicalFrame = -1;
    g_requestedAssets = nullptr;
    audio.stop = true;
    return false;
  }

  if (g_waitingForStart) {
    const bool waitingForCamera = uses_framing(placement) && g_riftFramingApi.setViewPosition &&
                                  !g_riftFraming.centered && blocks_party_movement();
    if (waitingForCamera || g_decodedFrames.empty()) {
      if (g_displayFrame) {
        out = g_displayFrame;
        return true;
      }
      return false;
    }
    g_displayFrame = g_decodedFrames.front();
    g_decodedFrames.pop_front();
    g_displayLogicalFrame =
        frame_for(placement, g_renderDirection, g_displayFrame->assetFrame);
    g_playStartTicks = nowTicks;
    g_playing = true;
    g_waitingForStart = false;
    if (uses_framing(placement)) {
      const auto remainingMs = (placement.frameCount - g_displayFrame->assetFrame) * 1'000 / 24;
      g_partyMovementDeadline.store(GetTickCount64() + remainingMs + 1'000,
                                    std::memory_order_release);
    }
    audio.start = true;
    audio.direction = g_renderDirection;
    audio.assetFrame = g_displayFrame->assetFrame;
    LOG_INFO("{} bridge transition began: {}, requested logical frame {}, decoded logical frame {}",
             assets.placement->area, direction_name(g_renderDirection), g_renderStartLogicalFrame,
             g_displayLogicalFrame);
    if (is_vine(placement))
      LOG_INFO("AR2806 {} video playback: {}x{}, world rect {}x{}",
               placement.object, g_displayFrame->width, g_displayFrame->height,
               placement.world_width(), placement.world_height());
    g_decodeWake.notify_all();
  }

  const auto frequency = frame::clock_frequency();
  if (frequency <= 0 || !g_displayFrame) return false;
  const auto elapsed = nowTicks >= g_playStartTicks ? nowTicks - g_playStartTicks : 0;
  const auto startTimestamp = timestamp_for_frame(g_renderStartAssetFrame);
  const auto targetTimestamp = startTimestamp + elapsed * kHundredNanosecondsPerSecond / frequency;
  const auto endTimestamp = timestamp_for_frame(placement.asset_last_frame(g_renderDirection)) +
                            kFrameHoldHundredNanoseconds;
  while (!g_decodedFrames.empty() &&
         g_decodedFrames.front()->timestamp <= targetTimestamp) {
    g_displayFrame = g_decodedFrames.front();
    g_decodedFrames.pop_front();
    g_displayLogicalFrame =
        frame_for(placement, g_renderDirection, g_displayFrame->assetFrame);
    g_decodeWake.notify_all();
  }
  const bool exhausted = g_streamEndedSerial == g_renderSerial && g_decodedFrames.empty() &&
                         targetTimestamp >= endTimestamp;
  const bool adalonFinalFramePending = &placement == &kAdalon &&
      g_displayFrame->assetFrame == lastFrame && !g_adalonFinalFramePresented;
  if (exhausted && !adalonFinalFramePending && &placement != &kShipwreck && &placement != &kBasin) {
    if (&placement == &kAdalon) {
      g_adalonVideoEnded = true;
      LOG_INFO("AR2102 Adalon video ended; native sprite released");
    }
    if (is_vine(placement) || &placement == &kShaft) g_riftFraming.keepFinalView = true;
    g_playing = false;
    g_displayFrame.reset();
    g_displayLogicalFrame = -1;
    g_requestedAssets = nullptr;
    audio.stop = true;
    if (uses_framing(placement)) {
      g_partyMovementDeadline.store(0, std::memory_order_release);
    }
    return false;
  }
  if (is_vine_hd(placement, g_displayFrame->width, g_displayFrame->height)) {
    const auto sinceStart = targetTimestamp - startTimestamp;
    opacity = vine_opacity(sinceStart, endTimestamp - targetTimestamp);
    auto& phase = g_vineStates[&assets - g_vineAssets.data()].phase;
    if (phase == VineState::Phase::FadeIn && sinceStart >= kVineFadeDuration)
      phase = VineState::Phase::FadeInComplete;
  }
  out = g_displayFrame;
  return true;
}

bool calculate_rect(const BridgePlacement& placement, const area::ViewTransform& view,
                    const int viewport[4], float& x, float& y,
                    float& width, float& height) noexcept {
  if (viewport[2] <= 0 || viewport[3] <= 0 || view.viewWorldW <= 0.0f || view.viewWorldH <= 0.0f) {
    return false;
  }
  // Scale the logical CInfinity world transform into the live GL viewport.
  // Vertex coordinates are local to glViewport: its x/y origin is applied by
  // OpenGL after NDC conversion and must not be added here a second time.
  const float screenWidth = static_cast<float>(viewport[2]);
  const float screenHeight = static_cast<float>(viewport[3]);
  x = (placement.x - view.scrollX) * screenWidth / view.viewWorldW;
  y = (placement.y - view.scrollY) * screenHeight / view.viewWorldH;
  width = placement.world_width() * screenWidth / view.viewWorldW;
  height = placement.world_height() * screenHeight / view.viewWorldH;
  return width > 0.0f && height > 0.0f;
}

bool read_parasite_media(const std::filesystem::path& parent, const ParasiteLayout& layout,
                         ParasiteIdle& idle) {
  const auto directory = parent / layout.directory;
  if (!std::filesystem::is_directory(directory)) return false;
  const auto read_exact = [&](const wchar_t* name, std::size_t bytes, auto& data) {
    std::ifstream file(directory / name, std::ios::binary);
    data.resize(bytes);
    return static_cast<bool>(file.read(reinterpret_cast<char*>(data.data()), bytes)) &&
           file.peek() == std::char_traits<char>::eof();
  };
  if (layout.ground &&
      !read_exact(L"ground.bgra", layout.ground->mediaWidth * layout.ground->mediaHeight * 4ull,
                  idle.ground)) return false;
  const auto pcmBytes = layout.video.frameCount * (kParasiteAudioRate / kParasiteFps) * 2ull;
  if (layout.audio && !read_exact(layout.oneShot ? L"death.pcm" : L"idle.pcm", pcmBytes, idle.pcm))
    return false;
  const auto videoPath = directory / (layout.oneShot ? L"death.mp4" : L"idle.mp4");
  if (!layout.ground && std::filesystem::is_regular_file(videoPath)) {
    idle.videoPath = videoPath;
    idle.layout = &layout;
    return true;
  }
  const auto path = directory / (layout.oneShot ? L"death.bc1" : layout.ground ? L"idle.bc3" : L"idle.bc1");
  if (std::filesystem::file_size(path) != layout.frame_bytes() * layout.video.frameCount) return false;
  HANDLE file = CreateFileW(path.c_str(), GENERIC_READ, FILE_SHARE_READ, nullptr, OPEN_EXISTING,
                            FILE_ATTRIBUTE_NORMAL, nullptr);
  if (file == INVALID_HANDLE_VALUE) return false;
  HANDLE mapping = CreateFileMappingW(file, nullptr, PAGE_READONLY, 0, 0, nullptr);
  CloseHandle(file);
  if (!mapping) return false;
  idle.frames = static_cast<const std::uint8_t*>(MapViewOfFile(mapping, FILE_MAP_READ, 0, 0, 0));
  CloseHandle(mapping);
  if (idle.frames) {
    idle.layout = &layout;
    LOG_INFO("AR2806 {} {} prepared: {} frames, {}", layout.video.object,
             layout.oneShot ? "death" : "idle", layout.video.frameCount,
             layout.ground ? "masked terrain and foreground" : "opaque terrain preview");
  }
  return idle.frames != nullptr;
}

void stop_parasite_idle(ParasiteIdle& idle) noexcept {
  if (idle.voice) {
    idle.voice->DestroyVoice();
    idle.voice = nullptr;
  }
  if (idle.active) {
    if (idle.video) idle.video->set_active(false);
    LOG_INFO("AR2806 {} {} stopped; native terrain resumed", idle.layout->video.object,
             idle.layout->oneShot ? "death" : "idle");
  }
  idle.uploadedFrame = -1;
  idle.active = false;
  idle.gain = 0.0f;
  idle.lastVolume = 1001;
  idle.resumed = false;
}

void stop_parasite_death(ParasiteDeath& death) noexcept {
  if (death.started && death.playback.video) death.playback.video->set_active(false);
  stop_parasite_idle(death.playback);
  death.started = 0;
}

void reset_parasite_deaths() noexcept {
  for (auto& death : g_parasiteDeaths) {
    death.sawClosed = false;
    stop_parasite_death(death);
  }
}

bool start_parasite_audio(ParasiteIdle& idle, ULONGLONG elapsedMs) noexcept {
  const WAVEFORMATEX format{WAVE_FORMAT_PCM, 1, kParasiteAudioRate, kParasiteAudioRate * 2, 2, 16, 0};
  if (!ensure_audio_mixer() || FAILED(g_audioMixer->CreateSourceVoice(&idle.voice, &format))) return false;
  XAUDIO2_BUFFER audio{};
  audio.AudioBytes = static_cast<UINT32>(idle.pcm.size());
  audio.pAudioData = idle.pcm.data();
  if (idle.layout->oneShot) {
    audio.Flags = XAUDIO2_END_OF_STREAM;
    audio.PlayBegin = static_cast<UINT32>(elapsedMs * kParasiteAudioRate / 1000);
  } else {
    audio.LoopCount = XAUDIO2_LOOP_INFINITE;
  }
  if (FAILED(idle.voice->SetVolume(0.0f)) ||
      FAILED(idle.voice->SubmitSourceBuffer(&audio)) ||
      FAILED(idle.voice->Start())) {
    idle.voice->DestroyVoice();
    idle.voice = nullptr;
    return false;
  }
  return true;
}

void update_parasite_audio(ParasiteIdle& idle, ULONGLONG now, float partyDistance) noexcept {
  if (!idle.voice) return;
  const auto& view = idle.view;
  const float camera = std::hypot(view.scrollX + view.viewWorldW * .5f - idle.layout->soundX,
                                  view.scrollY + view.viewWorldH * .5f - idle.layout->soundY);
  const auto falloff = [](float distance) {
    const float t = std::clamp((distance - 128.0f) / 256.0f, 0.0f, 1.0f);
    return 1.0f - t * t * (3.0f - 2.0f * t);
  };
  const float target = falloff(camera) * falloff(partyDistance);
  const float coefficient = 1.0f - std::exp(-static_cast<float>(now - idle.lastGainUpdate) / 100.0f);
  idle.lastGainUpdate = now;
  idle.gain = target == 0.0f ? 0.0f : std::lerp(idle.gain, target, coefficient);
  const auto volume = static_cast<DWORD>(std::lround(idle.gain * 1000.0f));
  if (volume == idle.lastVolume) return;
  idle.lastVolume = volume;
  (void)idle.voice->SetVolume(volume / 1000.0f);
  if (!idle.resumed && volume > 0) {
    idle.resumed = true;
    LOG_INFO("AR2806 {} {} audio audible: camera={} x1, party={} x1",
             idle.layout->video.object, idle.layout->oneShot ? "death" : "idle", camera, partyDistance);
  }
}

void prepare_parasite_texture(const game::gl::OpenGLFunctions& gl, unsigned& texture) {
  using namespace game::gl;
  if (!texture) gl.glGenTextures(1, &texture);
  gl.glBindTexture(TEXTURE_2D, texture);
  gl.glTexParameteri(TEXTURE_2D, TEXTURE_MIN_FILTER, LINEAR);
  gl.glTexParameteri(TEXTURE_2D, TEXTURE_MAG_FILTER, LINEAR);
  gl.glTexParameteri(TEXTURE_2D, TEXTURE_WRAP_S, CLAMP_TO_EDGE);
  gl.glTexParameteri(TEXTURE_2D, TEXTURE_WRAP_T, CLAMP_TO_EDGE);
  gl.glTexParameteri(TEXTURE_2D, TEXTURE_MAX_LEVEL, 0);
}

bool draw_parasite_layer(const game::gl::OpenGLFunctions& gl, const int viewport[4],
                         const area::ViewTransform& view, const BridgePlacement& placement,
                         unsigned texture, float alpha) noexcept {
  using namespace game::gl;
  float x{}, y{}, w{}, h{};
  if (!calculate_rect(placement, view, viewport, x, y, w, h)) return false;
  gl.glBindTexture(TEXTURE_2D, texture);
  gl.glUniform1f(g_alphaScaleUniform, alpha);
  gl.glUniform2f(g_rectOriginUniform, x, y);
  gl.glUniform2f(g_rectSizeUniform, w, h);
  gl.glDrawArrays(TRIANGLES, 0, 6);
  return true;
}

bool draw_parasite(const game::gl::OpenGLFunctions& gl, ParasiteIdle& idle, bool groundPass,
                   std::int64_t index, const std::uint8_t* videoPixels = nullptr) {
  using namespace game::gl;
  const auto& layout = *idle.layout;
  DrawState state{};
  if (!capture_draw_state(gl, state)) return false;
  bool ok = true;
  game::gl::discard_errors();
  if (groundPass && layout.ground && !idle.groundTexture) {
    // 1792-wide BGRA rows naturally meet the native four-byte alignment.
    int rowLength{}, skipRows{}, skipPixels{}, unpackBuffer{};
    gl.glGetIntegerv(UNPACK_ROW_LENGTH, &rowLength);
    gl.glGetIntegerv(UNPACK_SKIP_ROWS, &skipRows);
    gl.glGetIntegerv(UNPACK_SKIP_PIXELS, &skipPixels);
    gl.glGetIntegerv(PIXEL_UNPACK_BUFFER_BINDING, &unpackBuffer);
    if (unpackBuffer) {
      restore_draw_state(gl, state);
      return false;
    }
    gl.glPixelStorei(UNPACK_ROW_LENGTH, 0);
    gl.glPixelStorei(UNPACK_SKIP_ROWS, 0);
    gl.glPixelStorei(UNPACK_SKIP_PIXELS, 0);
    prepare_parasite_texture(gl, idle.groundTexture);
    gl.glTexImage2D(TEXTURE_2D, 0, RGBA8, layout.ground->mediaWidth, layout.ground->mediaHeight,
                    0, BGRA, UNSIGNED_BYTE, idle.ground.data());
    gl.glPixelStorei(UNPACK_ROW_LENGTH, rowLength);
    gl.glPixelStorei(UNPACK_SKIP_ROWS, skipRows);
    gl.glPixelStorei(UNPACK_SKIP_PIXELS, skipPixels);
    ok = idle.groundTexture && check_error("AR2806 parasite ground upload");
  }
  if (ok && groundPass && idle.uploadedFrame != index) {
    int unpackBuffer{};
    gl.glGetIntegerv(PIXEL_UNPACK_BUFFER_BINDING, &unpackBuffer);
    if (unpackBuffer) {
      restore_draw_state(gl, state);
      return false;
    }
    const bool newTexture = !idle.foregroundTexture;
    prepare_parasite_texture(gl, idle.foregroundTexture);
    if (videoPixels) {
      int rowLength{}, skipRows{}, skipPixels{};
      gl.glGetIntegerv(UNPACK_ROW_LENGTH, &rowLength);
      gl.glGetIntegerv(UNPACK_SKIP_ROWS, &skipRows);
      gl.glGetIntegerv(UNPACK_SKIP_PIXELS, &skipPixels);
      gl.glPixelStorei(UNPACK_ROW_LENGTH, 0);
      gl.glPixelStorei(UNPACK_SKIP_ROWS, 0);
      gl.glPixelStorei(UNPACK_SKIP_PIXELS, 0);
      constexpr int kRgb8 = 0x8051;  // RGB32 from Media Foundation has no alpha channel.
      if (newTexture)
        gl.glTexImage2D(TEXTURE_2D, 0, kRgb8, layout.video.mediaWidth, layout.video.mediaHeight,
                        0, BGRA, UNSIGNED_BYTE, videoPixels);
      else
        gl.glTexSubImage2D(TEXTURE_2D, 0, 0, 0, layout.video.mediaWidth, layout.video.mediaHeight,
                           BGRA, UNSIGNED_BYTE, videoPixels);
      gl.glPixelStorei(UNPACK_ROW_LENGTH, rowLength);
      gl.glPixelStorei(UNPACK_SKIP_ROWS, skipRows);
      gl.glPixelStorei(UNPACK_SKIP_PIXELS, skipPixels);
    } else {
      const auto format = layout.ground ? COMPRESSED_RGBA_S3TC_DXT5_EXT : COMPRESSED_RGB_S3TC_DXT1_EXT;
      const auto bytes = layout.frame_bytes();
      gl.glCompressedTexImage2D(TEXTURE_2D, 0, format, layout.video.mediaWidth, layout.video.mediaHeight,
                                0, static_cast<int>(bytes), idle.frames + bytes * index);
    }
    ok = idle.foregroundTexture && check_error("AR2806 parasite frame upload");
    if (ok) idle.uploadedFrame = index;
  }
  if (ok) {
    int viewport[4]{};
    gl.glGetIntegerv(VIEWPORT, viewport);
    gl.glEnable(BLEND);
    gl.glBlendFunc(SRC_ALPHA, ONE_MINUS_SRC_ALPHA);
    for (const auto capability : {CULL_FACE, DEPTH_TEST, SCISSOR_TEST, STENCIL_TEST, FRAMEBUFFER_SRGB})
      gl.glDisable(capability);
    gl.glUseProgram(g_program);
    gl.glBindVertexArray(g_vao);
    gl.glUniform1i(g_sourceUniform, 0);
    gl.glUniform1i(g_pregradedUniform, 1);
    gl.glUniform3f(g_worldLightingUniform, g_parasiteLighting[0], g_parasiteLighting[1], g_parasiteLighting[2]);
    gl.glUniform1i(g_nightRatioEnabledUniform, 0);
    gl.glUniform2f(g_viewportUniform, static_cast<float>(viewport[2]), static_cast<float>(viewport[3]));
    if (groundPass && layout.ground)
      ok = draw_parasite_layer(gl, viewport, idle.view, *layout.ground, idle.groundTexture, 1.0f);
    if (ok) ok = draw_parasite_layer(gl, viewport, idle.view, layout.video, idle.foregroundTexture,
                                    groundPass ? 1.0f : .5f);
    ok = check_error("AR2806 parasite draw") && ok;
  }
  restore_draw_state(gl, state);
  return ok;
}

BridgeAssets load_assets(const std::filesystem::path& directory, const BridgePlacement& placement) {
  BridgeAssets assets;
  const bool localized = !is_arnise(placement);
  const bool closeOnly = &placement == &kShaft || is_abyss_eye(placement);
  const bool openOnly = is_vine(placement) || &placement == &kCarston || &placement == &kAdalon ||
                        &placement == &kSuldanessellar || &placement == &kIllithidCapsules ||
                        is_kalah(placement) || &placement == &kShipwreck || &placement == &kBasin ||
                        &placement == &kPromenade;
  const bool nativeAudio = &placement == &kCarston || is_kalah(placement) || &placement == &kBasin;
  const auto* areaName = placement.area;
  try {
    if (localized && !std::filesystem::is_directory(directory)) return {};
    assets.openingVideo = directory / (localized ? L"open.mp4" : kForwardVideoName);
    assets.closingVideo = directory / (localized ? L"close.mp4" : kReverseVideoName);
    if (!nativeAudio) {
      assets.openingAudio = directory / (localized ? L"open.wav" : kForwardAudioName);
      assets.closingAudio = directory / (localized ? L"close.wav" : kReverseAudioName);
    }
    const auto closedHold = directory / (&placement == &kPromenade ? L"start.bgra" : &placement == &kRift ? L"end.bgra" : localized ? L"closed.bgra" : kClosedHoldFrameName);
    const auto openHold = directory / (&placement == &kPromenade ? L"end.bgra" : &placement == &kRift ? L"start.bgra" : localized ? L"open.bgra" : kOpenHoldFrameName);
    const auto mattePath = directory / (localized ? L"matte.alpha" : kPregradedMatteName);
    if ((!closeOnly && !std::filesystem::is_regular_file(assets.openingVideo)) ||
        (!openOnly && !std::filesystem::is_regular_file(assets.closingVideo))) {
      LOG_WARN("{} bridge transition disabled: video is missing", areaName);
      return {};
    }
    if (!load_hold_frame(closedHold, placement, 0, assets.closedHoldFrame) ||
        !load_hold_frame(openHold, placement, placement.last_frame(), assets.openHoldFrame)) {
      LOG_WARN("{} bridge transition disabled: invalid BGRA endpoints", areaName);
      return {};
    }
    if (&placement == &kPromenade) {
      constexpr auto maskBytes = static_cast<std::size_t>(kPromenade.mediaWidth / kPromenadeMaskScale) *
          (kPromenade.mediaHeight / kPromenadeMaskScale) * kPromenade.frameCount;
      std::vector<std::uint8_t> mask(maskBytes);
      std::ifstream stream(directory / L"smoke.alpha", std::ios::binary);
      if (!std::filesystem::is_regular_file(assets.openingAudio) ||
          !stream.read(reinterpret_cast<char*>(mask.data()), static_cast<std::streamsize>(mask.size())) ||
          stream.peek() != std::char_traits<char>::eof()) {
        LOG_WARN("AR0700 collapse disabled: invalid smoke matte or missing SFX");
        return {};
      }
      g_promenadeSmoke = std::move(mask);
    } else if (localized || std::filesystem::exists(mattePath)) {
      assets.matte.resize(static_cast<std::size_t>(placement.mediaWidth) * placement.mediaHeight);
      std::ifstream stream(mattePath, std::ios::binary);
      if (!stream.read(reinterpret_cast<char*>(assets.matte.data()),
                       static_cast<std::streamsize>(assets.matte.size())) ||
          stream.peek() != std::char_traits<char>::eof()) {
        LOG_WARN("{} bridge transition disabled: invalid pregraded matte", areaName);
        return {};
      }
      // The installed pregraded bridge uses this basename for the reverse track.
      if (!localized) assets.closingAudio = directory / kPregradedReverseAudioName;
      if (!nativeAudio && ((!closeOnly && !std::filesystem::is_regular_file(assets.openingAudio)) ||
          (!openOnly && !std::filesystem::is_regular_file(assets.closingAudio)))) {
        LOG_WARN("{} bridge transition disabled: pregraded audio is missing", areaName);
        return {};
      }
      LOG_INFO("{} bridge pregraded media and localized matte enabled", areaName);
    }
    if (&placement == &kSuldanessellar) {
      const auto ratioPath = directory / L"night-ratio.bgra";
      if (std::filesystem::exists(ratioPath)) {
        std::vector<std::uint8_t> ratio(static_cast<std::size_t>(placement.mediaWidth) * placement.mediaHeight * 4);
        std::ifstream stream(ratioPath, std::ios::binary);
        if (stream.read(reinterpret_cast<char*>(ratio.data()), static_cast<std::streamsize>(ratio.size())) &&
            stream.peek() == std::char_traits<char>::eof()) {
          assets.nightRatio = std::move(ratio);
          assets.nightWed = "AR2800N";
          LOG_INFO("{} night ratio enabled for {}", areaName, assets.nightWed);
        } else {
          LOG_WARN("{} night ratio ignored: invalid size", areaName);
        }
      }
    }
    assets.placement = &placement;
    return assets;
  } catch (const std::exception& error) {
    LOG_WARN("{} bridge transition disabled: {}", areaName, error.what());
    return {};
  }
}

}  // namespace

bool prepare(const std::filesystem::path& assetDirectory,
             const std::set<std::string>& disabledAreas) noexcept {
  shutdown();
  try {
    for (std::size_t i = 0; i < kIlmaterJetAreas.size(); ++i)
      g_ilmaterJetEnabled[i] = !disabledAreas.count(kIlmaterJetAreas[i]);
    if (g_ilmaterJetEnabled[0] || g_ilmaterJetEnabled[1])
      load_ilmater_jet(assetDirectory / "ILMATER" / "jet.bgra");
    const auto loadEnabled = [&](const std::filesystem::path& path, const BridgePlacement& placement) {
      return disabledAreas.count(placement.area) ? BridgeAssets{} : load_assets(path, placement);
    };
    for (const auto& area : disabledAreas) LOG_INFO("{} custom animations disabled by player", area);
    for (std::size_t i = 0; i < kParasiteLayouts.size(); ++i) {
      const auto& layout = kParasiteLayouts[i];
      if (disabledAreas.count(layout.video.area)) continue;
      try {
        (void)read_parasite_media(assetDirectory / "AR2806", layout, g_parasites[i]);
      } catch (const std::exception& error) {
        LOG_WARN("AR2806 {} idle media unavailable: {}", layout.video.object, error.what());
      }
      const auto& death = kParasiteDeathLayouts[i];
      try {
        const auto area = assetDirectory / "AR2806";
        if (g_parasites[i].layout &&
            (std::filesystem::exists(area / death.directory / "death.mp4") ||
             std::filesystem::exists(area / death.directory / "death.bc1")) &&
            !read_parasite_media(area, death, g_parasiteDeaths[i].playback))
          LOG_WARN("AR2806 {} death media unavailable", death.video.object);
      } catch (const std::exception& error) {
        LOG_WARN("AR2806 {} death media unavailable: {}", death.video.object, error.what());
      }
    }
    g_arniseAssets = loadEnabled(assetDirectory, kArnise);
    g_arnise1304Assets = loadEnabled(assetDirectory, kArnise1304);
    g_riftAssets = loadEnabled(assetDirectory / "AR0204", kRift);
    g_spellholdAssets = loadEnabled(assetDirectory / "AR1504", kSpellhold);
    g_spellholdBlocksAssets = loadEnabled(assetDirectory / "AR1512", kSpellholdBlocks);
    g_spellholdWallAssets = loadEnabled(assetDirectory / "AR1514", kSpellholdWall);
    g_illithidCapsuleAssets = loadEnabled(assetDirectory / "AR3021", kIllithidCapsules);
    g_adalonAssets = loadEnabled(assetDirectory / kAdalon.area, kAdalon);
    const auto kalahDirectory = assetDirectory / kKalah.area;
    g_kalahAssets = loadEnabled(kalahDirectory / "x2", kKalahX2);
    if (!g_kalahAssets.placement) g_kalahAssets = loadEnabled(kalahDirectory, kKalah);
    g_shipwreckAssets = loadEnabled(assetDirectory / kShipwreck.area, kShipwreck);
    g_promenadeAssets = loadEnabled(assetDirectory / kPromenade.area, kPromenade);
    g_basinAssets = loadEnabled(assetDirectory / kBasin.area, kBasin);
    for (std::size_t i = 0; i < kAbyssEyes.size(); ++i) {
      const auto& eye = kAbyssEyes[i].video;
      g_abyssEyeAssets[i] = loadEnabled(assetDirectory / eye.area / eye.object, eye);
    }
    for (std::size_t i = 0; i < kVines.size(); ++i) {
      const auto& vine = kVines[i];
      const auto area = assetDirectory / vine.video.area;
      const auto directory = area / vine.directory;
      // Older packages ship the accepted 124-frame VINE 3 in the area root.
      g_vineAssets[i] = i == 2 && !std::filesystem::exists(directory)
          ? loadEnabled(area, kLegacyVine3)
          : loadEnabled(directory, vine.video);
    }
    g_carstonAssets = loadEnabled(assetDirectory / "AR3017", kCarston);
    g_suldanessellarAssets = loadEnabled(assetDirectory / "AR2800", kSuldanessellar);
    g_shaftAssets = loadEnabled(assetDirectory / "AR2100", kShaft);
    if (!g_arniseAssets.placement && !g_arnise1304Assets.placement && !g_riftAssets.placement &&
        !g_spellholdAssets.placement && !g_spellholdBlocksAssets.placement && !g_spellholdWallAssets.placement &&
        !g_illithidCapsuleAssets.placement && !g_carstonAssets.placement && !g_adalonAssets.placement &&
        !g_suldanessellarAssets.placement && !g_shaftAssets.placement && !g_kalahAssets.placement &&
        !g_shipwreckAssets.placement && !g_basinAssets.placement && !g_promenadeAssets.placement &&
        std::none_of(g_vineAssets.begin(), g_vineAssets.end(), [](const auto& vine) { return vine.placement; }) &&
        std::none_of(g_abyssEyeAssets.begin(), g_abyssEyeAssets.end(), [](const auto& eye) { return eye.placement; }) &&
        std::none_of(g_parasites.begin(), g_parasites.end(), [](const auto& idle) { return !idle.videoPath.empty(); }) &&
        std::none_of(g_parasiteDeaths.begin(), g_parasiteDeaths.end(),
                     [](const auto& death) { return !death.playback.videoPath.empty(); }))
      return g_ilmaterJetFrames.front() ||
             std::any_of(g_parasites.begin(), g_parasites.end(), [](const auto& idle) { return idle.layout; });
    const HRESULT result = MFStartup(MF_VERSION, MFSTARTUP_LITE);
    if (FAILED(result)) {
      LOG_WARN("Bridge transition disabled: Media Foundation startup failed (HRESULT 0x{:08X})",
               static_cast<unsigned>(result));
      shutdown();
      return false;
    }
    g_mediaFoundationStarted = true;
    const auto startParasite = [](ParasiteIdle& idle, detail::ParasiteVideo& player) {
      if (idle.videoPath.empty()) return;
      const auto& layout = *idle.layout;
      if (player.start(idle.videoPath, layout.video.mediaWidth, layout.video.mediaHeight,
                       layout.video.frameCount, !layout.oneShot)) {
        idle.video = &player;
        LOG_INFO("AR2806 {} {} H.264 prepared: {}x{}, {} frames",
                 layout.video.object, layout.oneShot ? "death" : "idle",
                 layout.video.mediaWidth, layout.video.mediaHeight, layout.video.frameCount);
      } else {
        idle.failed = true;
        LOG_WARN("AR2806 {} H.264 worker unavailable: {}", layout.video.object, idle.videoPath.string());
      }
    };
    for (std::size_t i = 0; i < g_parasites.size(); ++i) {
      startParasite(g_parasites[i], g_parasiteVideos[2 * i]);
      startParasite(g_parasiteDeaths[i].playback, g_parasiteVideos[2 * i + 1]);
    }
    if (!g_decodeWorker.start(&decoder_thread_entry, nullptr, &g_decodeWorker)) {
      LOG_WARN("Bridge transition disabled: decoder worker or DLL lifetime guard could not start");
      shutdown();
      return false;
    }
    g_ready.store(true, std::memory_order_release);
    for (const auto* assets : {&g_arniseAssets, &g_arnise1304Assets, &g_riftAssets, &g_spellholdAssets, &g_spellholdBlocksAssets,
                               &g_spellholdWallAssets, &g_illithidCapsuleAssets,
                               &g_carstonAssets, &g_suldanessellarAssets, &g_shaftAssets,
                               &g_adalonAssets, &g_kalahAssets, &g_shipwreckAssets, &g_basinAssets,
                               &g_promenadeAssets}) {
      if (assets->placement) {
        LOG_INFO("{} bridge transition prepared: {}",
                 assets->placement->area,
                 (assets == &g_shaftAssets ? assets->closingVideo : assets->openingVideo).string());
      }
    }
    for (const auto& assets : g_vineAssets)
      if (assets.placement)
        LOG_INFO("{} {} bridge transition prepared: {}", assets.placement->area,
                 assets.placement->object, assets.openingVideo.string());
    return true;
  } catch (const std::exception& error) {
    LOG_WARN("Bridge transition disabled: {}", error.what());
  } catch (...) {
    LOG_WARN("Bridge transition disabled by an unknown initialization failure");
  }
  shutdown();
  return false;
}

void publish_sfx_volume(unsigned volume) noexcept {
  if (volume > 100 || volume == g_sfxVolume) return;
  if (!g_audioMaster || SUCCEEDED(g_audioMaster->SetVolume(volume / 100.0f))) {
    g_sfxVolume = volume;
  }
}

void publish_view(const area::ViewTransform& view, std::string_view areaResref) noexcept {
  const BridgeAssets* assets = nullptr;
  if (g_ready.load(std::memory_order_acquire)) {
    if (areaResref == kArnise.area && g_arniseAssets.placement) assets = &g_arniseAssets;
    if (areaResref == kArnise1304.area && g_arnise1304Assets.placement) assets = &g_arnise1304Assets;
    if (areaResref == kRift.area && g_riftAssets.placement) assets = &g_riftAssets;
    if (areaResref == kSpellhold.area && g_spellholdAssets.placement) assets = &g_spellholdAssets;
    if (areaResref == kSpellholdBlocks.area && g_spellholdBlocksAssets.placement) assets = &g_spellholdBlocksAssets;
    if (areaResref == kSpellholdWall.area && g_spellholdWallAssets.placement) assets = &g_spellholdWallAssets;
    if (areaResref == kIllithidCapsules.area && g_illithidCapsuleAssets.placement) assets = &g_illithidCapsuleAssets;
    if (areaResref == kAdalon.area && g_adalonAssets.placement) assets = &g_adalonAssets;
    if (areaResref == kKalah.area && g_kalahAssets.placement) assets = &g_kalahAssets;
    if (areaResref == kPromenade.area && g_promenadeAssets.placement) assets = &g_promenadeAssets;
    if (areaResref == kShipwreck.area && g_shipwreckAssets.placement && g_riftFramingApi.refreshZoom)
      assets = &g_shipwreckAssets;
    if ((areaResref == kBasin.area || areaResref == kBasinArrival.area) && g_basinAssets.placement)
      assets = &g_basinAssets;
    if (areaResref == kAbyssEyes.front().video.area) {
      const auto eye = std::find_if(g_abyssEyeAssets.begin(), g_abyssEyeAssets.end(),
                                    [](const auto& entry) { return entry.placement; });
      if (eye != g_abyssEyeAssets.end()) assets = &*eye;
    }
    if (areaResref == kCarston.area && g_carstonAssets.placement && g_vineHooksAvailable)
      assets = &g_carstonAssets;
    if (areaResref == kSuldanessellar.area && g_suldanessellarAssets.placement && g_vineHooksAvailable)
      assets = &g_suldanessellarAssets;
    if (areaResref == kShaft.area && g_shaftAssets.placement && g_vineHooksAvailable &&
        g_riftFramingApi.setZoom) assets = &g_shaftAssets;
    if (areaResref == kVines.front().video.area && g_vineHooksAvailable && g_riftFramingApi.setZoom) {
      // Keep the area identity stable while the active vine changes.
      const auto vine = std::find_if(g_vineAssets.begin(), g_vineAssets.end(),
                                     [](const auto& entry) { return entry.placement; });
      if (vine != g_vineAssets.end()) assets = &*vine;
    }
  }
  if (g_view.assets != assets) reset_area();
  g_view = {view, view.viewWorldW > 0.0f && view.viewWorldH > 0.0f, assets};
}

void reset_area() noexcept {
  for (auto& idle : g_parasites) stop_parasite_idle(idle);
  reset_parasite_deaths();
  for (auto& player : g_parasiteVideos) player.set_active(false);
  g_partyMovementDeadline.store(0, std::memory_order_release);
  restore_framing();
  g_view = {};
  g_adalonCueLatched = false;
  g_kalahCueLatched = false;
  g_kalahFinalFramePresented = false;
  g_shipwreckRequested = false;
  g_shipwreckFinished = false;
  g_shipwreckFrame.reset();
  g_promenadeFrame.reset();
  g_promenadeStarted = 0;
  g_promenadeReleased = 0;
  g_promenadeFinished = false;
  g_basin = {};
  g_adalonVideoEnded = false;
  g_adalonFinalFramePresented = false;
  g_abyssEyeStates.fill(RenderedDoorState::Unknown);
  g_pendingAbyssEyes.clear();
  g_activeAbyssEye = nullptr;
  g_activeVine = nullptr;
  g_vineStates = {};
  try {
    std::lock_guard lock(g_decodeMutex);
    if (g_ready.load(std::memory_order_acquire)) ++g_requestedSerial;
    g_requestedAssets = nullptr;
    g_decodedFrames.clear();
    g_streamEndedSerial = 0;
    g_failedSerial = 0;
    g_playing = false;
    g_waitingForStart = false;
    g_displayFrame.reset();
    g_displayLogicalFrame = -1;
    g_renderedDoorStateKnown = false;
    g_renderedDoorOpen = false;
    g_carstonSawIntactState = false;
    g_carstonTileChangeObserved = false;
    g_suldanessellarSawClosedState = false;
    g_shaftSawOpenState = false;
    g_shaftTilesReleased = false;
    g_decodeWake.notify_all();
  } catch (...) {
  }
  stop_audio();
}

bool blocks_party_movement() noexcept {
  const auto deadline = g_partyMovementDeadline.load(std::memory_order_acquire);
  return deadline != 0 && GetTickCount64() < deadline;
}

bool blocks_vine_movement() noexcept {
  const auto* placement = g_movementPlacement.load(std::memory_order_acquire);
  return placement && is_vine(*placement) && blocks_party_movement();
}

bool blocks_ground_click(const game::CGameArea* area) noexcept {
  if (!blocks_party_movement()) return false;
  const auto* placement = g_movementPlacement.load(std::memory_order_acquire);
  return placement && matches_area(area, *placement);
}

void configure_vine_hooks(bool available) noexcept {
  g_vineHooksAvailable = available;
}

void begin_parasite_frame(const game::CGameArea* area) noexcept {
  const bool matches = matches_area(area, kParasiteLayouts[0].video);
  const bool updateVideos = matches || std::any_of(g_parasites.begin(), g_parasites.end(),
                                                   [](const auto& idle) { return idle.inArea; });
  if (!matches) reset_parasite_deaths();
  for (auto& idle : g_parasites) {
    if (idle.video && updateVideos) idle.video->set_active(matches && !idle.failed);
    idle.inArea = idle.layout && matches;
    idle.closed = false;
    idle.drewGround = false;
    if (!idle.inArea) stop_parasite_idle(idle);
  }
  for (auto& death : g_parasiteDeaths)
    if (death.playback.video && updateVideos)
      death.playback.video->set_active(matches && !death.playback.failed);
}

void observe_parasite_tiles(const game::CTiledObject* object) noexcept {
  if (!object || std::none_of(g_parasites.begin(), g_parasites.end(),
                              [](const auto& idle) { return idle.inArea; })) return;
  game::CTiledObject state{};
  if (!core::safe_read(object, state) || state.m_nWedIndex < kFirstParasiteWedIndex) return;
  const auto position = static_cast<std::size_t>(state.m_nWedIndex-kFirstParasiteWedIndex);
  if (position >= g_parasites.size()) return;
  auto& idle = g_parasites[position];
  if (!idle.inArea) return;
  game::CResWED wed{};
  game::WED_WedHeader_st header{};
  if (!state.m_pResWed || !core::safe_read(state.m_pResWed, wed) || !wed.baseclass_0.bLoaded ||
      !wed.pWEDHeader || wed.pWEDHeader != wed.baseclass_0.pData ||
      wed.baseclass_0.nSize < sizeof(header) || !core::safe_read(wed.pWEDHeader, header) ||
      header.nFileType != 0x20444557 || header.nFileVersion != 0x332E3156 ||
      header.nTiledObjects <= static_cast<unsigned>(state.m_nWedIndex)) return;
  game::WED_TiledObject_st entry{};
  const auto offset = static_cast<std::size_t>(header.nOffsetToTiledObjects) +
                      state.m_nWedIndex * sizeof(entry);
  if (offset + sizeof(entry) > wed.baseclass_0.nSize ||
      !core::safe_read(static_cast<const std::byte*>(wed.pWEDHeader) + offset, entry) ||
      std::string_view(reinterpret_cast<const char*>(entry.resID.data()), 7) != idle.layout->video.object)
    return;
  constexpr std::uint16_t secondaryTiles = 2;
  constexpr std::uint16_t primaryTiles = 1;
  idle.closed = state.m_wAIState == secondaryTiles;
  if (!idle.closed) stop_parasite_idle(idle);
  auto& death = g_parasiteDeaths[position];
  if (!death.playback.layout || death.playback.failed) return;
  if (idle.closed) {
    death.sawClosed = true;
    stop_parasite_death(death);
  } else if (state.m_wAIState == primaryTiles && std::exchange(death.sawClosed, false) &&
             state.m_wRenderState == secondaryTiles) {
    death.started = GetTickCount64();
  }
}

static bool parasite_active_in_wed(const ParasiteIdle& idle) noexcept {
  return idle.inArea && idle.closed && !idle.failed;
}

bool parasite_ground_pending() noexcept {
  return std::any_of(g_parasiteDeaths.begin(), g_parasiteDeaths.end(),
                     [](const auto& death) { return death.started != 0; }) ||
         std::any_of(g_parasites.begin(), g_parasites.end(), parasite_active_in_wed);
}

static bool has_parasite_foreground(const ParasiteIdle& idle) noexcept {
  return parasite_active_in_wed(idle) && idle.layout->ground && idle.drewGround;
}

bool parasite_foreground_pending() noexcept {
  return std::any_of(g_parasites.begin(), g_parasites.end(), has_parasite_foreground);
}

ParasiteDistances distances_to_parasites(const game::CPoint& position) noexcept {
  ParasiteDistances result{};
  for (std::size_t i = 0; i < result.size(); ++i) {
    const auto& layout = kParasiteLayouts[i];
    result[i] = std::hypot(position.x - layout.soundX, position.y - layout.soundY);
  }
  return result;
}

static bool parasite_rect_visible(const BridgePlacement& p, const area::ViewTransform& view) noexcept {
  return p.x < view.scrollX + view.viewWorldW && p.x + p.world_width() > view.scrollX &&
         p.y < view.scrollY + view.viewWorldH && p.y + p.world_height() > view.scrollY;
}

void render_parasite_ground(const game::CGameArea* area, const ParasiteDistances& partyDistances) noexcept {
  if (!parasite_ground_pending()) return;
  area::ViewTransform view{};
  if (!area::read_view_transform(area, view)) return;
  const HGLRC context = game::gl::current_context();
  if (!context) return;
  const auto& gl = game::gl::get_gl_functions();
  if (g_context && g_context != context) forget_gl_resources();
  if (area) {
    const std::uint32_t lighting = area->m_cInfinity.m_rgbGlobalLighting;
    g_parasiteLighting = {static_cast<float>(lighting & 0xFFu) / 255.0f,
                          static_cast<float>((lighting >> 8) & 0xFFu) / 255.0f,
                          static_cast<float>((lighting >> 16) & 0xFFu) / 255.0f};
    if (lighting != g_loggedParasiteLighting) {
      LOG_INFO("AR2806 parasites world lighting 0x{:06X}", lighting & 0xFFFFFFu);
      g_loggedParasiteLighting = lighting;
    }
  }
  for (std::size_t i = 0; i < g_parasites.size(); ++i) {
    auto& transition = g_parasiteDeaths[i];
    const bool death = transition.started != 0;
    auto& idle = death ? transition.playback : g_parasites[i];
    if (!death && !parasite_active_in_wed(idle)) continue;
    const auto& layout = *idle.layout;
    idle.view = view;
    try {
      const auto now = GetTickCount64();
      const auto deathElapsed = death ? now - transition.started : 0;
      if (death && deathElapsed * kParasiteFps / 1000 >= layout.video.frameCount) {
        stop_parasite_death(transition);
        continue;
      }
      if (!parasite_rect_visible(layout.ground ? *layout.ground : layout.video, view)) {
        update_parasite_audio(idle, now, partyDistances[i]);
        continue;
      }
      if ((!idle.video && !gl.compressedTextureUploadAvailable) || !gl.glUniform1f ||
          (!g_program && !initialize_gl_resources(gl, context))) {
        idle.failed = true;
        stop_parasite_idle(idle);
        if (death) transition.started = 0;
        LOG_WARN("AR2806 {} {} disabled: required OpenGL capabilities are missing",
                 layout.video.object, death ? "death" : "idle");
        continue;
      }
      if (!idle.active) idle.started = idle.lastGainUpdate = now;
      const auto elapsedFrames = (death ? deathElapsed : now - idle.started) * kParasiteFps / 1000;
      auto index = static_cast<std::int64_t>(elapsedFrames % layout.video.frameCount);
      std::shared_ptr<const detail::ParasiteVideo::Frame> sample;
      if (idle.video) {
        sample = idle.video->frame_at(elapsedFrames, idle.failed);
        if (idle.failed) {
          stop_parasite_idle(idle);
          if (death) transition.started = 0;
          continue;
        }
        if (!sample) continue;
        index = static_cast<std::int64_t>(sample->index);
      }
      idle.drewGround = draw_parasite(gl, idle, true, index, sample ? sample->pixels.data() : nullptr);
      if (!idle.drewGround) {
        stop_parasite_idle(idle);
        if (death) transition.started = 0;
        continue;
      }
      if (!idle.active) {
        idle.active = true;
        LOG_INFO("AR2806 {} {} rendering: {}-frame {} {} before actors, codec={}", layout.video.object,
                 death ? "death" : "idle", layout.video.frameCount, layout.ground ? "masked" : "opaque",
                 death ? "one-shot" : "loop", idle.video ? "H.264" : "BC");
        if (layout.audio && !idle.audioFailed && !start_parasite_audio(idle, deathElapsed)) {
          idle.audioFailed = true;
          LOG_WARN("AR2806 {} {} audio could not initialize XAudio2",
                   layout.video.object, death ? "death" : "idle");
        }
      }
      update_parasite_audio(idle, now, partyDistances[i]);
    } catch (...) {
      idle.failed = true;
      stop_parasite_idle(idle);
      if (death) transition.started = 0;
      LOG_WARN("AR2806 {} {} disabled after a ground-render failure",
               layout.video.object, death ? "death" : "idle");
    }
  }
}

void render_parasite_foreground() noexcept {
  for (auto& idle : g_parasites) {
    if (!parasite_active_in_wed(idle)) {
      stop_parasite_idle(idle);
      continue;
    }
    if (has_parasite_foreground(idle) &&
        draw_parasite(game::gl::get_gl_functions(), idle, false, idle.uploadedFrame) && !idle.logged) {
      idle.logged = true;
      LOG_INFO("AR2806 {} translucent parasite and branch mask rendered above actors",
               idle.layout->video.object);
    }
  }
}

bool defer_transition_tiles(const game::CGameArea* area, const game::CTiledObject* object) noexcept {
  if (!g_ready.load(std::memory_order_acquire) || !object || !g_view.assets) return false;
  auto* selected = g_view.assets;
  const bool vine = is_vine(*selected->placement);
  if (!vine && selected != &g_carstonAssets && selected != &g_suldanessellarAssets &&
      selected != &g_shaftAssets) return false;
  game::CTiledObject state{};
  if (!core::safe_read(object, state)) return false;
  VineState* vineState = nullptr;
  if (vine) {
    const auto index = static_cast<std::size_t>(state.m_nWedIndex - kFirstVineWedIndex);
    if (index >= g_vineAssets.size() || !g_vineAssets[index].placement) return false;
    selected = &g_vineAssets[index];
    vineState = &g_vineStates[index];
  }
  const auto& assets = *selected;
  const auto& placement = *assets.placement;
  if (!matches_area(area, placement)) return false;
  constexpr std::uint16_t kSecondaryTiles = 2;
  constexpr std::uint16_t kPrimaryTiles = 1;
  const bool carston = &placement == &kCarston;
  const bool suldanessellar = &placement == &kSuldanessellar;
  const bool shaft = &placement == &kShaft;
  const int wedIndex = vine ? state.m_nWedIndex :
      shaft ? kShaftWedIndex : suldanessellar ? kSuldanessellarGateWedIndex : 6;
  const auto initialTiles = carston ? kPrimaryTiles : kSecondaryTiles;
  const auto finalTiles = carston ? kSecondaryTiles : kPrimaryTiles;
  game::CResWED wed{};
  game::WED_WedHeader_st header{};
  if (state.m_nWedIndex != wedIndex ||
      !state.m_pResWed || !core::safe_read(state.m_pResWed, wed) || !wed.baseclass_0.bLoaded ||
      !wed.pWEDHeader || wed.pWEDHeader != wed.baseclass_0.pData ||
      wed.baseclass_0.nSize < sizeof(header) || !core::safe_read(wed.pWEDHeader, header) ||
      header.nFileType != 0x20444557 || header.nFileVersion != 0x332E3156 ||
      header.nTiledObjects <= static_cast<unsigned>(wedIndex)) return false;
  game::WED_TiledObject_st entry{};
  const auto offset = static_cast<std::size_t>(header.nOffsetToTiledObjects) +
                      wedIndex * sizeof(entry);
  if (offset + sizeof(entry) > wed.baseclass_0.nSize ||
      !core::safe_read(static_cast<const std::byte*>(wed.pWEDHeader) + offset, entry)) return false;
  const auto nameEnd = std::find(entry.resID.begin(), entry.resID.end(), 0);
  if (std::string_view(reinterpret_cast<const char*>(entry.resID.data()),
                       static_cast<std::size_t>(nameEnd - entry.resID.begin())) != placement.object)
    return false;
  if (shaft) {
    try {
      std::lock_guard lock(g_decodeMutex);
      if (state.m_wAIState == kPrimaryTiles) {
        g_shaftSawOpenState = true;
        g_shaftTilesReleased = false;
        return false;
      }
      if (state.m_wAIState != kSecondaryTiles || state.m_wRenderState != kPrimaryTiles) return false;
      if (std::exchange(g_shaftSawOpenState, false))
        (void)submit_request_locked(assets, Direction::Closing, placement.last_frame(), "native-wed-state");
      if (g_requestedAssets != &assets || g_requestedSerial == g_failedSerial ||
          !blocks_party_movement() || g_shaftTilesReleased) return false;
      if (!g_riftFraming.centered || g_decodedFrames.empty()) return true;
      g_shaftTilesReleased = true;
      LOG_INFO("AR2100 TRAP native sealed tiles released at video start");
    } catch (...) {
    }
    return false;
  }
  if (suldanessellar) {
    // Keep the native gate state and pathfinding immediate. The overlay starts
    // with the exact closed plate and is the only part that plays over time.
    try {
      std::lock_guard lock(g_decodeMutex);
      if (state.m_wAIState == kSecondaryTiles) {
        g_suldanessellarSawClosedState = true;
        if (g_requestedAssets == &assets) {
          ++g_requestedSerial;
          g_requestedAssets = nullptr;
          g_decodedFrames.clear();
          g_displayFrame.reset();
          g_displayLogicalFrame = -1;
          g_waitingForStart = false;
          g_playing = false;
          g_decodeWake.notify_all();
          stop_audio();
        }
      } else if (state.m_wAIState == kPrimaryTiles && state.m_wRenderState == kSecondaryTiles &&
                 std::exchange(g_suldanessellarSawClosedState, false)) {
        (void)submit_request_locked(assets, Direction::Opening, 0, "native-wed-state");
      }
    } catch (...) {
    }
    return false;
  }
  auto& sawInitialState = vineState ? vineState->sawClosed : g_carstonSawIntactState;
  auto& tileChangeObserved = vineState ? vineState->changeObserved : g_carstonTileChangeObserved;
  if (state.m_wAIState == initialTiles) {
    if (vineState && g_activeVine != &assets) *vineState = {};
    sawInitialState = true;
    return false;
  }
  // Initialize sets an opposite render state to force the first tile update.
  // A loaded save whose bridge is already open must not start the cinematic.
  if (!sawInitialState || state.m_wAIState != finalTiles ||
      state.m_wRenderState != initialTiles) return false;

  try {
    std::lock_guard lock(g_decodeMutex);
    if (!tileChangeObserved) {
      if (vineState && g_activeVine && g_activeVine != &assets) return true;
      tileChangeObserved = true;
      if (vineState) {
        g_activeVine = &assets;
        g_displayFrame.reset();
      }
      (void)submit_request_locked(assets, Direction::Opening, 0, "native-wed-state");
    }
    if (g_requestedAssets != &assets || g_requestedSerial == g_failedSerial) return false;
    if (carston) {
      // Keep native intact tiles and their occlusion until the glass breaks.
      // Bound the delay so the original cutscene can proceed if decoding stalls.
      if (g_displayLogicalFrame < kCarstonGlassBreakFrame &&
          GetTickCount64() - g_requestedAt < kCarstonMaxTileDeferralMs) return true;
      LOG_INFO("AR3017 GLASS01 native broken tiles released at logical frame {}",
               g_displayLogicalFrame);
      return false;
    }
    if (!blocks_party_movement()) return false;
    // Keep the closed tiles beneath the HD clip until its fade-in is opaque.
    // The next ground pass publishes the open tiles beneath the rest of the clip.
    auto& phase = vineState->phase;
    if (phase == VineState::Phase::Waiting) {
      if (!g_riftFraming.centered || g_decodedFrames.empty()) return true;
      const auto& first = *g_decodedFrames.front();
      if (is_vine_hd(placement, first.width, first.height)) phase = VineState::Phase::FadeIn;
    }
    if (phase == VineState::Phase::FadeIn) return true;
    if (phase != VineState::Phase::TilesReleased) {
      LOG_INFO("{} {} native tiles released {}", placement.area, placement.object,
               phase == VineState::Phase::FadeInComplete ? "after fade-in" : "at video start");
      phase = VineState::Phase::TilesReleased;
    }
  } catch (...) {
  }
  return false;
}

bool hides_vine_floating_text(const game::CGameArea* area) noexcept {
  return g_activeVine && g_riftFraming.active &&
         area && area == g_riftFraming.area && blocks_party_movement();
}

void configure_rift_framing(RiftFramingApi api) noexcept {
  restore_framing();
  g_riftFramingApi = api.isHudHidden && api.setHudHidden && api.setViewPosition ? api : RiftFramingApi{};
}

WorldVideoFogScope::WorldVideoFogScope(const game::CGameArea* area) noexcept {
  if (!area) return;
  const bool shaft = g_view.assets == &g_shaftAssets && area == g_riftFraming.area &&
                     g_riftFraming.centered && blocks_party_movement();
  const bool kalah = g_kalahCueLatched && has_kalah_overlay(area);
  // AR2805 explores itself on entry, after its first render can already run.
  const bool basinArrival = g_basinHandoff.arrivedAt && matches_area(area, kBasinArrival);
  if (!shaft && !kalah && !basinArrival) return;
  if (kalah && !g_kalahFinalFramePresented) {
    std::lock_guard lock(g_decodeMutex);
    if (g_requestedAssets != &g_kalahAssets || g_requestedSerial == g_failedSerial) return;
  }
  // BG2EE 2.7.3 CVisibilityMap::Init / GetSubTileCode: 32-pixel cells.
  // Bit 15 is explored, bits 0..14 are the active observers.
  constexpr int cellSize = 32;
  game::CVisibilityMap visibility{};
  if (!core::safe_read(&area->m_visibility, visibility) || !visibility.m_pMap ||
      visibility.m_nWidth <= 0 || visibility.m_nHeight <= 0 ||
      visibility.m_nMapSize != static_cast<std::int64_t>(visibility.m_nWidth) * visibility.m_nHeight) return;
  // The shaft replaces a local crop. Kalah replaces the whole visible floor,
  // including parts of the restored tent beyond the player's old sight range.
  const int left = shaft ? static_cast<int>(kShaft.x) / cellSize - 1 : 0;
  const int top = shaft ? static_cast<int>(kShaft.y) / cellSize - 1 : 0;
  const int right = shaft ?
      (static_cast<int>(kShaft.x + kShaft.world_width()) + cellSize - 1) / cellSize + 1 :
      visibility.m_nWidth;
  const int bottom = shaft ?
      (static_cast<int>(kShaft.y + kShaft.world_height()) + cellSize - 1) / cellSize + 1 :
      visibility.m_nHeight;
  const int width = right - left;
  const int height = bottom - top;
  if (right > visibility.m_nWidth || bottom > visibility.m_nHeight ||
      width > static_cast<int>(original_[0].size()) || height > static_cast<int>(original_.size())) return;
  const auto bytes = static_cast<std::size_t>(width) * sizeof(std::uint16_t);
  auto* first = visibility.m_pMap + top * visibility.m_nWidth + left;
  for (int row = 0; row < height; ++row) {
    const auto* cells = first + row * visibility.m_nWidth;
    if (!core::is_writable_non_executable_memory(cells, bytes)) return;
    std::memcpy(original_[row].data(), cells, bytes);
  }
  first_ = first;
  stride_ = visibility.m_nWidth;
  width_ = width;
  height_ = height;
  for (int row = 0; row < height_; ++row) {
    auto* cells = first_ + row * stride_;
    for (int col = 0; col < width_; ++col) cells[col] = original_[row][col] | 0x8001u;
  }
}

WorldVideoFogScope::~WorldVideoFogScope() {
  if (!first_) return;
  const auto bytes = static_cast<std::size_t>(width_) * sizeof(std::uint16_t);
  for (int row = 0; row < height_; ++row)
    std::memcpy(first_ + row * stride_, original_[row].data(), bytes);
}

static void prepare_kalah_arrival_camera(game::CGameArea* area) {
  auto& camera = g_kalahCamera;
  if (!area || !camera.finalFrameAt) return;
  const auto now = GetTickCount64();
  if (now - camera.finalFrameAt > 3000) {
    camera = {};
    return;
  }
  game::ResrefBuffer resref{};
  if (!game::read_runtime_resref(&area->m_resref, resref) ||
      game::resref_view(resref) != "AR0607") return;
  auto& view = area->m_cInfinity;
  if (!camera.arrivedAt) {
    camera.arrivedAt = now;
    camera.end = {view.nNewX, view.nNewY};
    LOG_INFO("AR0607 camera handoff: {},{} to {},{}", camera.start.x, camera.start.y,
             camera.end.x, camera.end.y);
  }
  const double progress = std::min(1.0, double(now - camera.arrivedAt) / kKalahArrivalCameraMs);
  const double eased = progress * progress * (3.0 - 2.0 * progress);
  const auto x = static_cast<int>(std::lround(std::lerp(double(camera.start.x), double(camera.end.x), eased)));
  const auto y = static_cast<int>(std::lround(std::lerp(double(camera.start.y), double(camera.end.y), eased)));
  if (x != view.nNewX || y != view.nNewY)
    (void)g_riftFramingApi.setViewPosition(&view, x, y, true);
  if (progress == 1.0) camera = {};
}

static void prepare_basin_arrival_camera(game::CGameArea* area) {
  auto& handoff = g_basinHandoff;
  if (!handoff.finalFrameAt) return;
  const auto now = GetTickCount64();
  if (now - handoff.finalFrameAt > 4000 ||
      (handoff.arrivedAt && now - handoff.arrivedAt > 1250)) {
    handoff = {};
    return;
  }
  if (!matches_area(area, kBasinArrival)) return;
  if (!handoff.arrivedAt) {
    handoff.arrivedAt = now;
    LOG_INFO("AR2805 handoff at source camera ({}, {})", handoff.camera.x, handoff.camera.y);
  }
  auto& view = area->m_cInfinity;
  if (view.nNewX != handoff.camera.x || view.nNewY != handoff.camera.y)
    (void)g_riftFramingApi.setViewPosition(&view, handoff.camera.x, handoff.camera.y, true);
}

void prepare_world_overlay(game::CGameArea* renderedArea) noexcept {
  if (!g_riftFramingApi.setViewPosition) return;
  try {
    prepare_kalah_arrival_camera(renderedArea);
    prepare_basin_arrival_camera(renderedArea);
    const BridgePlacement* placement = nullptr;
    ULONGLONG requestedAt{};
    {
      std::lock_guard lock(g_decodeMutex);
      if (g_requestedAssets && uses_framing(*g_requestedAssets->placement) &&
          g_requestedSerial != g_failedSerial) {
        placement = g_requestedAssets->placement;
        requestedAt = g_requestedAt;
      }
    }
    if (!placement || !matches_area(renderedArea, *placement)) {
      restore_framing(renderedArea);
      if (g_activeVine) reset_area();
      return;
    }
    if (!blocks_party_movement()) {
      restore_framing(renderedArea);
      if (is_vine(*placement)) reset_area();
      return;
    }
    const bool vine = is_vine(*placement);
    const bool shaft = placement == &kShaft;
    const bool shipwreck = placement == &kShipwreck;
    const bool basin = placement == &kBasin;
    const bool zoomed = vine || shaft || shipwreck;
    const auto zoomDuration = shaft || shipwreck ? kShaftZoomMs : kVineZoomMs;
    const auto settleDuration = shaft || shipwreck ? kShaftSettleMs : kVineSettleMs;
    const auto now = GetTickCount64();
    // VINE scripts display the narrative text before the native OpenDoor.
    // Keep the original framing and native closed tiles while the player reads.
    if (vine && now - requestedAt < kVineReadingMs) return;
    auto& infinity = renderedArea->m_cInfinity;
    area::ViewTransform view{};
    int x{}, y{};
    if (!core::safe_read(&infinity.nNewX, x) || !core::safe_read(&infinity.nNewY, y) ||
        !area::read_view_transform(renderedArea, view)) {
      return;
    }
    if (basin && !g_riftFraming.active && !g_riftFramingApi.isHudHidden()) {
      g_riftFraming = {true, false, false, now, x, y};
      g_riftFraming.area = renderedArea;
      g_riftFramingApi.setHudHidden(true);
      return;
    }
    if (!g_riftFraming.active) {
      g_riftFraming = {true, false, g_riftFramingApi.isHudHidden(), now, x, y};
      g_riftFraming.area = renderedArea;
      if (zoomed) {
        float zoom{};
        if (!core::safe_read(&infinity.m_fZoom, zoom) || !std::isfinite(zoom) || zoom <= 0.0f) {
          reset_area();
          return;
        }
        g_riftFraming.startZoom = zoom;
      }
      LOG_INFO("{} bridge framing began: scroll=({}, {}), HUD previously hidden={}",
               placement->area, x, y, g_riftFraming.hudWasHidden);
      if (zoomed) {
        // Let the native H transition settle before measuring the full viewport.
        if (!g_riftFraming.hudWasHidden) g_riftFramingApi.setHudHidden(true);
        return;
      }
    }
    if (!g_riftFramingApi.isHudHidden()) g_riftFramingApi.setHudHidden(true);
    if (basin && !g_riftFraming.panReady) {
      g_riftFraming.panReady = true;
      g_riftFraming.startedAt = now;
      g_riftFraming.startX = x;
      g_riftFraming.startY = y;
      g_basin.needsPan = view.scrollX > kBasinLeft || view.scrollY > kBasinTop ||
          view.scrollX + view.viewWorldW < kBasinRight ||
          view.scrollY + view.viewWorldH < kBasinBottom;
      LOG_INFO("AR2804 basin framing: {}", g_basin.needsPan ? "pan" : "keep current view");
    }
    if (g_riftFraming.centered) {
      if ((shaft || shipwreck) && (x != g_riftFraming.panTargetX || y != g_riftFraming.panTargetY))
        (void)g_riftFramingApi.setViewPosition(&infinity, g_riftFraming.panTargetX,
                                             g_riftFraming.panTargetY, true);
      return;
    }
    if (basin && !g_basin.needsPan) {
      // Keep the existing cue-to-video delay so the native SFX stays in sync.
      g_riftFraming.centered = now - g_riftFraming.startedAt >= kShaftPanMs;
      return;
    }
    if (zoomed && g_riftFraming.stableSince != 0) {
      const auto& stable = g_riftFraming.stableView;
      if (view.scrollX != stable.scrollX || view.scrollY != stable.scrollY ||
          view.viewWorldW != stable.viewWorldW || view.viewWorldH != stable.viewWorldH) {
        g_riftFraming.stableView = view;
        g_riftFraming.stableSince = now;
      } else if (now - g_riftFraming.stableSince >= settleDuration) {
        g_riftFraming.centered = true;
        LOG_INFO("{} bridge framing stabilized for {} ms; video can start", placement->area, settleDuration);
      }
      return;
    }

    // SetViewPosition takes the native origin. Convert from the world scroll
    // used to draw the video after the HUD and zoom changes have settled.
    float targetX = placement->x + (placement->world_width() - view.viewWorldW) * .5f;
    float targetY = placement->y + (placement->world_height() - view.viewWorldH) * .5f;
    const float insetX = x - view.scrollX;
    const float insetY = y - view.scrollY;
    if (zoomed) {
      if (g_riftFraming.targetZoom == 0.0f) {
        // Native zoom is world pixels per logical pixel.
        const float fit = shipwreck
            ? std::max(480.0f / view.viewWorldW, placement->world_height() / view.viewWorldH)
            : shaft
                ? std::min(view.viewWorldW / placement->world_width(),
                           view.viewWorldH / placement->world_height()) * .78f
                : std::max(placement->world_width() / view.viewWorldW,
                           placement->world_height() / view.viewWorldH) * 1.08f;
        g_riftFraming.targetZoom = std::clamp(g_riftFraming.startZoom * fit,
                                             kVineMinZoom, kVineMaxZoom);
        g_riftFraming.startedAt = now;
      }
      if (!g_riftFraming.zoomFinished) {
        // Let SetZoom own the origin during zoom. Pan only once zoom is fixed.
        const auto elapsed = now - g_riftFraming.startedAt;
        const auto eased = static_cast<float>(eased_camera_progress(elapsed, zoomDuration, true));
        const auto zoom = std::lerp(g_riftFraming.startZoom, g_riftFraming.targetZoom, eased);
        float currentZoom{};
        if (core::safe_read(&infinity.m_fZoom, currentZoom) && std::abs(currentZoom - zoom) > .0001f) {
          if (shipwreck) set_shipwreck_zoom(infinity, zoom);
          else g_riftFramingApi.setZoom(&infinity, zoom);
        }
        if (elapsed >= zoomDuration) {
          if (!shipwreck) g_riftFramingApi.setZoom(&infinity, 0.0f);
          g_riftFraming.zoomFinished = true;
        }
        return;
      }
      if (!g_riftFraming.panReady) {
        g_riftFraming.panReady = true;
        g_riftFraming.startedAt = now;
        g_riftFraming.startX = x;
        g_riftFraming.startY = y;
        const float mapWidth = shipwreck ? 1856.0f : shaft ? kShaftMapWidth : kVineMapWidth;
        const float mapHeight = shipwreck ? 2240.0f : shaft ? kShaftMapHeight : kVineMapHeight;
        g_riftFraming.panTargetX = static_cast<int>(std::lround(
            std::clamp(targetX, 0.0f, std::max(0.0f, mapWidth - view.viewWorldW)) + insetX));
        g_riftFraming.panTargetY = static_cast<int>(std::lround(
            std::clamp(targetY, 0.0f, std::max(0.0f, mapHeight - view.viewWorldH)) + insetY));
      }
      targetX = static_cast<float>(g_riftFraming.panTargetX);
      targetY = static_cast<float>(g_riftFraming.panTargetY);
    } else if (basin) {
      // Pan only as far as necessary to bring the matte back into view.
      const auto fit = [](float scroll, float size, float begin, float end, float mapSize) {
        if (scroll <= begin && scroll + size >= end) return scroll;
        const auto origin = size >= end - begin
            ? std::clamp(scroll, end - size, begin) : (begin + end - size) * .5f;
        return std::clamp(origin, 0.0f, std::max(0.0f, mapSize - size));
      };
      targetX = fit(g_riftFraming.startX - insetX, view.viewWorldW, kBasinLeft, kBasinRight, 1664.0f) + insetX;
      targetY = fit(g_riftFraming.startY - insetY, view.viewWorldH, kBasinTop, kBasinBottom, 1088.0f) + insetY;
    } else {
      targetX += insetX;
      targetY += insetY;
    }
    const auto duration = shaft || shipwreck || basin ? kShaftPanMs : vine ? kVinePanMs : kRiftPanMs;
    const auto elapsed = now - g_riftFraming.startedAt;
    const double eased = eased_camera_progress(elapsed, duration, zoomed);
    const int nextX = static_cast<int>(std::lround(g_riftFraming.startX + (targetX - g_riftFraming.startX) * eased));
    const int nextY = static_cast<int>(std::lround(g_riftFraming.startY + (targetY - g_riftFraming.startY) * eased));
    if (nextX != x || nextY != y) (void)g_riftFramingApi.setViewPosition(&infinity, nextX, nextY, true);
    if (elapsed >= duration) {
      if (zoomed) {
        // Observe the native camera after its final update. Keep the native
        // closed tiles until the viewport has remained still for the hold.
        (void)area::read_view_transform(renderedArea, view);
        g_riftFraming.stableView = view;
        g_riftFraming.stableSince = now;
      } else {
        g_riftFraming.centered = true;
      }
      (void)core::safe_read(&infinity.nNewX, x);
      (void)core::safe_read(&infinity.nNewY, y);
      LOG_INFO("{} bridge framing centered: scroll=({}, {}), world-view={}x{}, target-zoom={}",
               placement->area, x, y, view.viewWorldW, view.viewWorldH, g_riftFraming.targetZoom);
    }
  } catch (...) {
    restore_framing(renderedArea);
  }
}

bool prepare_vine_before_projection(game::CGameArea* renderedArea) noexcept {
  if (!matches_area(renderedArea, kVines.front().video) && !has_shipwreck_overlay(renderedArea) &&
      !has_basin_overlay(renderedArea) &&
      !(g_basinHandoff.finalFrameAt && matches_area(renderedArea, kBasinArrival))) return false;
  prepare_world_overlay(renderedArea);
  return true;
}

void observe_rendered_tile(int tileIndex, const game::CResTileSet* tileset) noexcept {
  if (!g_ready.load(std::memory_order_acquire) || !g_view.assets ||
      is_vine(*g_view.assets->placement) || g_view.assets == &g_carstonAssets ||
      g_view.assets == &g_suldanessellarAssets || g_view.assets == &g_shaftAssets ||
      g_view.assets == &g_adalonAssets || g_view.assets == &g_kalahAssets ||
      g_view.assets == &g_shipwreckAssets || g_view.assets == &g_basinAssets ||
      g_view.assets == &g_promenadeAssets) return;
  const auto& assets = *g_view.assets;
  const auto& placement = *assets.placement;
  auto state = RenderedDoorState::Unknown;
  std::size_t eyeIndex = 0;
  const bool abyss = is_abyss_eye(placement);
  if (abyss && tileIndex >= 0) {
    for (; eyeIndex < kAbyssEyes.size(); ++eyeIndex) {
      if (!g_abyssEyeAssets[eyeIndex].placement) continue;
      const auto& eye = kAbyssEyes[eyeIndex];
      if (std::find(eye.openTiles.begin(), eye.openTiles.end(), tileIndex) != eye.openTiles.end()) {
        state = RenderedDoorState::Open;
        break;
      }
      if (std::find(eye.closedTiles.begin(), eye.closedTiles.end(), tileIndex) != eye.closedTiles.end()) {
        state = RenderedDoorState::Closed;
        break;
      }
    }
  } else if (!abyss) {
    state = rendered_door_state_for_tile(placement, tileIndex);
  }
  if (state == RenderedDoorState::Unknown) return;
  game::CResTileSet tileSetResource{};
  game::ResrefBuffer resref{};
  if (!core::safe_read(tileset, tileSetResource) ||
      !game::read_runtime_resref(tileSetResource.baseclass_0.resref, resref) ||
      game::resref_view(resref) != placement.area) {
    return;
  }
  const bool open = state == RenderedDoorState::Open;
  try {
    std::lock_guard lock(g_decodeMutex);
    if (abyss) {
      auto& previous = g_abyssEyeStates[eyeIndex];
      if (previous == RenderedDoorState::Open && !open) {
        g_pendingAbyssEyes.push_back(eyeIndex);
        LOG_INFO("AR2900 {} closure queued from WED tile {}", kAbyssEyes[eyeIndex].video.object, tileIndex);
      } else if (previous == RenderedDoorState::Closed && open) {
        std::erase(g_pendingAbyssEyes, eyeIndex);
        if (g_activeAbyssEye == &g_abyssEyeAssets[eyeIndex]) {
          ++g_requestedSerial;
          g_requestedAssets = nullptr;
          g_decodedFrames.clear();
          g_displayFrame.reset();
          g_activeAbyssEye = nullptr;
          g_decodeWake.notify_all();
          stop_audio();
        }
      }
      previous = state;
      return;
    }
    if (!g_renderedDoorStateKnown) {
      g_renderedDoorStateKnown = true;
      g_renderedDoorOpen = open;
      LOG_INFO("{} {} rendered state acquired: {}, tile={}",
               placement.area, placement.object, open ? "open" : "closed", tileIndex);
      return;
    }
    if (open == g_renderedDoorOpen) return;

    g_renderedDoorOpen = open;
    if (!open && &placement == &kIllithidCapsules) return;
    const Direction direction = open ? Direction::Opening : Direction::Closing;
    // Spellhold has independent source clips. Their frame numbers do not
    // describe a shared trajectory when a new WED edge interrupts playback.
    const bool independent = has_independent_clips(placement);
    const bool reversing = !independent && g_displayLogicalFrame >= 0 &&
                           (g_playing || g_waitingForStart);
    if (independent) g_displayFrame.reset();
    const int startLogicalFrame =
        reversing ? g_displayLogicalFrame : (open ? 0 : placement.last_frame());
    LOG_INFO("{} {} rendered tile changed to {} (tile={}): {} from logical frame {}",
             placement.area, placement.object, open ? "open" : "closed", tileIndex,
             reversing ? "reversing" : "starting", startLogicalFrame);
    (void)submit_request_locked(assets, direction, startLogicalFrame, "rendered-wed-state");
  } catch (...) {
  }
}

bool draws_with_ground() noexcept {
  return g_view.assets == &g_spellholdAssets || g_view.assets == &g_spellholdBlocksAssets ||
         g_view.assets == &g_spellholdWallAssets || g_view.assets == &g_illithidCapsuleAssets ||
         g_view.assets == &g_carstonAssets || g_view.assets == &g_suldanessellarAssets || g_view.assets == &g_shaftAssets ||
         (g_view.assets && (is_vine(*g_view.assets->placement) || is_abyss_eye(*g_view.assets->placement)));
}

bool request() noexcept {
  if (!g_ready.load(std::memory_order_acquire)) return false;
  try {
    std::lock_guard lock(g_decodeMutex);
    auto* target = g_view.assets == &g_arnise1304Assets ? &g_arnise1304Assets : &g_arniseAssets;
    if (!target->placement || (g_requestedAssets && g_requestedAssets != target)) {
      return false;
    }
    return submit_request_locked(*target, Direction::Opening, 0, "F9/export-diagnostic");
  } catch (...) {
    return false;
  }
}

static bool draw_transition_frame(const BridgeAssets& assets,
                                  const std::shared_ptr<const VideoFrame>& frame,
                                  float opacity = 1.0f, float shipFlood = -1.0f,
                                  float shipFade = 0.0f, bool smokeForeground = false) {
  if (opacity <= 0.0f) return false;
  const HGLRC context = game::gl::current_context();
  if (!context) return false;
  const auto& gl = game::gl::get_gl_functions();
  if (g_context && g_context != context) forget_gl_resources();
  if (!g_program && !initialize_gl_resources(gl, context)) {
    if (!g_loggedFailure) {
      LOG_ERROR("{} bridge transition renderer disabled after an OpenGL initialization failure",
                assets.placement->area);
      g_loggedFailure = true;
    }
    return false;
  }

  DrawState state{};
  if (!capture_draw_state(gl, state)) return false;
  int viewport[4]{};
  gl.glGetIntegerv(game::gl::VIEWPORT, viewport);
  float rectX = 0.0f;
  float rectY = 0.0f;
  float rectWidth = 0.0f;
  float rectHeight = 0.0f;
  if (!g_view.valid ||
      !calculate_rect(*assets.placement, g_view.transform, viewport, rectX, rectY, rectWidth, rectHeight)) {
    restore_draw_state(gl, state);
    return false;
  }
  if (shipFade < 1.0f && g_uploadedFrame.lock() != frame) {
    g_uploadedFrame.reset();
    if (!upload_frame(gl, *frame, assets)) {
      restore_draw_state(gl, state);
      return false;
    }
    g_uploadedFrame = frame;
  }
  if (!g_loggedGeometry) {
    LOG_INFO(
        "{} bridge map target: framebuffer={}, viewport=({}, {}, {}x{}), "
        "rect=({}, {}, {}x{}), scroll=({}, {}), world-view={}x{}",
        assets.placement->area, state.framebuffer, viewport[0], viewport[1], viewport[2],
        viewport[3], rectX, rectY,
        rectWidth, rectHeight, g_view.transform.scrollX, g_view.transform.scrollY,
        g_view.transform.viewWorldW, g_view.transform.viewWorldH);
    g_loggedGeometry = true;
  }

  gl.glEnable(game::gl::BLEND);
  gl.glBlendFunc(game::gl::SRC_ALPHA, game::gl::ONE_MINUS_SRC_ALPHA);
  gl.glDisable(game::gl::CULL_FACE);
  gl.glDisable(game::gl::DEPTH_TEST);
  gl.glDisable(game::gl::SCISSOR_TEST);
  gl.glDisable(game::gl::STENCIL_TEST);
  gl.glDisable(game::gl::FRAMEBUFFER_SRGB);
  gl.glActiveTexture(game::gl::TEXTURE0);
  gl.glBindTexture(game::gl::TEXTURE_2D, g_texture);
  gl.glUseProgram(g_program);
  gl.glUniform1i(g_sourceUniform, 0);
  gl.glUniform1i(g_pregradedUniform, !assets.matte.empty() || &assets == &g_ilmaterJetAssets);
  gl.glUniform1i(g_fillOutsideUniform, is_kalah(*assets.placement) || shipFlood >= 0.0f);
  if (gl.glUniform1f) gl.glUniform1f(g_shipFloodUniform, shipFlood + 1.0f);
  if (gl.glUniform1f) gl.glUniform1f(g_shipFadeUniform, shipFade);
  gl.glUniform1i(g_promenadeLayerUniform,
                 &assets == &g_promenadeAssets ? (smokeForeground ? 2 : 1) : 0);
  if (!frame->nv12.empty()) {
    const auto& yuv = frame->yuvParameters;
    gl.glUniform3f(g_vineYuvUniform, yuv[0], yuv[1], yuv[2]);
  }
  if (gl.glUniform1f) gl.glUniform1f(g_alphaScaleUniform, opacity);
  gl.glUniform2f(g_rectOriginUniform, rectX, rectY);
  gl.glUniform2f(g_rectSizeUniform, rectWidth, rectHeight);
  gl.glUniform2f(g_viewportUniform, static_cast<float>(viewport[2]), static_cast<float>(viewport[3]));
  if (&assets == &g_arniseAssets || &assets == &g_arnise1304Assets || is_vine(*assets.placement))
    gl.glUniform3f(g_worldLightingUniform, g_worldLighting[0], g_worldLighting[1], g_worldLighting[2]);
  else
    gl.glUniform3f(g_worldLightingUniform, 1.0f, 1.0f, 1.0f);
  const bool nightRatio = g_nightWedActive && !assets.nightRatio.empty() && g_nightRatioUniform >= 0;
  int previousUnit1Texture = 0;
  if (nightRatio) {
    gl.glActiveTexture(game::gl::TEXTURE0 + 1);
    gl.glGetIntegerv(game::gl::TEXTURE_BINDING_2D, &previousUnit1Texture);
    if (!g_nightRatioTexture || g_nightRatioUploaded != &assets) {
      prepare_parasite_texture(gl, g_nightRatioTexture);
      gl.glTexImage2D(game::gl::TEXTURE_2D, 0, static_cast<int>(game::gl::RGBA8), assets.placement->mediaWidth,
                      assets.placement->mediaHeight, 0, game::gl::BGRA, game::gl::UNSIGNED_BYTE,
                      assets.nightRatio.data());
      g_nightRatioUploaded = &assets;
    } else {
      gl.glBindTexture(game::gl::TEXTURE_2D, g_nightRatioTexture);
    }
    gl.glUniform1i(g_nightRatioUniform, 1);
    gl.glActiveTexture(game::gl::TEXTURE0);
  }
  gl.glUniform1i(g_nightRatioEnabledUniform, nightRatio ? 1 : 0);
  gl.glBindVertexArray(g_vao);
  gl.glDrawArrays(game::gl::TRIANGLES, 0, 6);
  gl.glUniform1i(g_promenadeLayerUniform, 0);
  gl.glUniform1i(g_fillOutsideUniform, 0);
  if (gl.glUniform1f) gl.glUniform1f(g_shipFloodUniform, 0.0f);
  if (gl.glUniform1f) gl.glUniform1f(g_shipFadeUniform, 0.0f);
  if (!frame->nv12.empty()) gl.glUniform3f(g_vineYuvUniform, 0.0f, 0.0f, 0.0f);
  if (nightRatio) {
    gl.glActiveTexture(game::gl::TEXTURE0 + 1);
    gl.glBindTexture(game::gl::TEXTURE_2D, static_cast<unsigned>(previousUnit1Texture));
    gl.glActiveTexture(game::gl::TEXTURE0);
  }
  const bool succeeded = game::gl::check_error("Bridge transition draw");
  restore_draw_state(gl, state);
  if (succeeded && !g_loggedActive) {
    LOG_INFO("{} {} transition is actively rendering",
             assets.placement->area, assets.placement->object);
    g_loggedActive = true;
  }
  return succeeded;
}

bool has_adalon_overlay(const game::CGameArea* renderedArea) noexcept {
  return g_view.valid && g_view.assets == &g_adalonAssets && matches_area(renderedArea, kAdalon);
}

bool has_basin_overlay(const game::CGameArea* area) noexcept {
  return g_view.valid && g_view.assets == &g_basinAssets &&
         (matches_area(area, kBasin) || matches_area(area, kBasinArrival));
}

bool has_ilmater_jet(const game::CGameArea* area) noexcept {
  if (!g_ilmaterJetFrames.front() || !g_view.valid || !area) return false;
  game::ResrefBuffer resref{};
  if (!game::read_runtime_resref(&area->m_resref, resref)) return false;
  const auto name = game::resref_view(resref);
  const auto found = std::find(kIlmaterJetAreas.begin(), kIlmaterJetAreas.end(), name);
  if (found == kIlmaterJetAreas.end() || !g_ilmaterJetEnabled[found - kIlmaterJetAreas.begin()]) return false;

  // The crop spans two vertically adjacent 32px fog cells on the same column.
  constexpr int column = static_cast<int>(kIlmaterJet.x) / 32;
  constexpr int top = static_cast<int>(kIlmaterJet.y) / 32;
  constexpr int bottom = static_cast<int>(kIlmaterJet.y + kIlmaterJet.world_height() - 1) / 32;
  game::CVisibilityMap visibility{};
  if (!core::safe_read(&area->m_visibility, visibility) || !visibility.m_pMap ||
      visibility.m_nWidth <= column || visibility.m_nHeight <= bottom ||
      visibility.m_nMapSize != static_cast<int>(visibility.m_nWidth) * visibility.m_nHeight) return false;
  for (int row = top; row <= bottom; ++row) {
    std::uint16_t cell{};
    if (!core::safe_read(visibility.m_pMap + row * visibility.m_nWidth + column, cell) || !(cell & 0x8000u))
      return false;
  }
  return true;
}

void render_ilmater_jet_ground() noexcept {
  try {
    const auto phase = GetTickCount64() * kIlmaterJetFps / 1000 % g_ilmaterJetFrames.size();
    (void)draw_transition_frame(g_ilmaterJetAssets, g_ilmaterJetFrames[phase]);
  } catch (...) {
    g_ilmaterJetFrames = {};
    LOG_WARN("Ilmater jet disabled after a renderer failure");
  }
}

bool basin_overlay_pending(const game::CGameArea* area, int cue) noexcept {
  if (matches_area(area, kBasin)) return cue == 1 || ((cue == 2 || cue == 3) && g_basin.requested);
  return g_basinHandoff.arrivedAt && GetTickCount64() - g_basinHandoff.arrivedAt < 450 &&
         matches_area(area, kBasinArrival);
}

bool replaces_basin_waterfall(const game::CGameArea* area) noexcept {
  return g_basin.visible && matches_area(area, kBasin);
}

BasinPartyFade basin_party_fade(const game::CGameArea* area) noexcept {
  const auto now = GetTickCount64();
  if (g_basinHandoff.arrivedAt && matches_area(area, kBasinArrival)) {
    const auto elapsed = now - g_basinHandoff.arrivedAt;
    constexpr ULONGLONG kFadeInStartMs = 180;
    constexpr ULONGLONG kFadeInEndMs = 850;
    const auto progress = eased_camera_progress(
        std::max(elapsed, kFadeInStartMs) - kFadeInStartMs, kFadeInEndMs - kFadeInStartMs, true);
    return {static_cast<float>(progress), g_basinHandoff.stationaryPartySlots, true};
  }
  if (!g_basin.requested || !g_riftFraming.active || !matches_area(area, kBasin)) return {};
  const auto fade = g_basin.needsPan
      ? eased_camera_progress(now - g_riftFraming.startedAt, kShaftPanMs, true)
      : eased_camera_progress(static_cast<ULONGLONG>(std::max(0, g_basin.frame - 126)), 14, true);
  return {static_cast<float>(1.0 - fade), 0, false};
}

void record_basin_party_position(std::uint8_t slotMask, bool stationary) noexcept {
  if (stationary) g_basin.stationaryPartySlots |= slotMask;
  else g_basin.stationaryPartySlots &= static_cast<std::uint8_t>(~slotMask);
  if (g_basin.finished) g_basinHandoff.stationaryPartySlots = g_basin.stationaryPartySlots;
}

bool render_basin_ground(game::CGameArea* area, bool sourceCue) noexcept {
  try {
    if (matches_area(area, kBasinArrival)) {
      if (!g_basinHandoff.arrivedAt) return false;
      const auto elapsed = GetTickCount64() - g_basinHandoff.arrivedAt;
      if (elapsed < 450 && area::read_view_transform(area, g_view.transform))
        (void)draw_transition_frame(g_basinAssets, g_basinAssets.openHoldFrame, 1.0f - elapsed / 450.0f);
      return false;
    }
    g_basin.visible = false;
    if (!sourceCue || !matches_area(area, kBasin)) return false;
    if (!std::exchange(g_basin.requested, true)) {
      std::lock_guard lock(g_decodeMutex);
      submit_request_locked(g_basinAssets, Direction::Opening, 0, "CUT55A");
    }
    if (g_basin.finished) {
      g_basin.visible = draw_transition_frame(g_basinAssets, g_basinAssets.openHoldFrame);
      return g_basin.visible;
    }
    std::shared_ptr<const VideoFrame> frame;
    AudioUpdate audio{};
    float opacity{};
    (void)acquire_playback_frame(g_basinAssets, frame::clock_ticks(), frame, audio, opacity);
    if (audio.stop) stop_audio();
    if (!g_riftFraming.centered || !g_playing || !frame ||
        !area::read_view_transform(area, g_view.transform)) return false;
    if (!draw_transition_frame(g_basinAssets, frame)) return false;
    g_basin.visible = true;
    g_basin.frame = frame->assetFrame;
    if (g_basin.frame != kBasin.last_frame()) return false;
    g_basinHandoff = {GetTickCount64(), 0, {area->m_cInfinity.nNewX, area->m_cInfinity.nNewY},
                      g_basin.stationaryPartySlots};
    g_basin.finished = true;
    LOG_INFO("AR2804 basin final video frame presented: {}/{}", g_basin.frame + 1, kBasin.frameCount);
    return true;
  } catch (...) {
    g_basin.visible = false;
    LOG_WARN("AR2804 basin rendering failed");
    return false;
  }
}

bool has_shipwreck_overlay(const game::CGameArea* renderedArea) noexcept {
  return g_view.valid && g_view.assets == &g_shipwreckAssets && matches_area(renderedArea, kShipwreck);
}

bool has_promenade_overlay(const game::CGameArea* area) noexcept {
  return g_view.valid && g_view.assets == &g_promenadeAssets && matches_area(area, kPromenade);
}

void render_promenade_ground(game::CGameArea* area, int cue) noexcept {
  g_promenadeFrame.reset();
  if (cue == 2) {
    if (g_promenadeStarted) reset_area();
    return;
  }
  if (g_promenadeFinished) return;
  try {
    if (!area::read_view_transform(area, g_view.transform)) return;
    const auto now = GetTickCount64();
    if (!g_promenadeStarted) {
      g_promenadeStarted = now;
      std::lock_guard lock(g_decodeMutex);
      submit_request_locked(g_promenadeAssets, Direction::Opening, 0, "CUT01");
    }
    // CUT01 holds on cue 3 during the chant, then releases the primed
    // decoder on cue 4. Cue 1 supports the original timed dev override.
    if (cue == 3 || (cue == 1 && now - g_promenadeStarted < kPromenadeStillMs)) {
      draw_transition_frame(g_promenadeAssets, g_promenadeAssets.closedHoldFrame);
      return;
    }
    if (!g_promenadeReleased) g_promenadeReleased = now;

    std::shared_ptr<const VideoFrame> frame;
    AudioUpdate audio{};
    float opacity{};
    const bool active = acquire_playback_frame(g_promenadeAssets, frame::clock_ticks(), frame,
                                               audio, opacity);
    if (audio.stop) stop_audio();
    if (!active || (!g_playing && now - g_promenadeReleased >= kPromenadeLoadTimeoutMs)) {
      g_promenadeFinished = true;
      LOG_INFO("AR0700 collapse returned to native terrain");
      return;
    }
    if (audio.start) start_audio(g_promenadeAssets, audio.direction, audio.assetFrame);
    if (draw_transition_frame(g_promenadeAssets, frame)) g_promenadeFrame = std::move(frame);
  } catch (...) {
    g_promenadeFinished = true;
    stop_audio();
    LOG_WARN("AR0700 collapse rendering was interrupted");
  }
}

bool promenade_foreground_pending() noexcept {
  return g_promenadeFrame && g_promenadeFrame->assetFrame > 0 &&
      g_promenadeFrame->assetFrame < kPromenade.last_frame();
}

void render_promenade_foreground() noexcept {
  auto frame = std::exchange(g_promenadeFrame, {});
  if (!frame) return;
  try {
    draw_transition_frame(g_promenadeAssets, frame, 1.0f, -1.0f, 0.0f, true);
  } catch (...) {
    LOG_WARN("AR0700 collapse foreground rendering failed");
  }
}

void render_shipwreck_ground(game::CGameArea* area) noexcept {
  try {
    g_shipwreckFrame.reset();
    if (!std::exchange(g_shipwreckRequested, true)) {
      std::lock_guard lock(g_decodeMutex);
      submit_request_locked(g_shipwreckAssets, Direction::Opening, 0, "CUT41R");
    }
    if (g_shipwreckFinished) {
      g_shipwreckFrame = g_shipwreckAssets.openHoldFrame;
      return;
    }
    std::shared_ptr<const VideoFrame> frame;
    AudioUpdate audio{};
    float opacity{};
    (void)acquire_playback_frame(g_shipwreckAssets, frame::clock_ticks(), frame, audio, opacity);
    if (audio.stop) stop_audio();
    if (audio.start) start_audio(g_shipwreckAssets, audio.direction, audio.assetFrame);
    if (!g_riftFraming.centered || !g_playing || !frame ||
        !area::read_view_transform(area, g_view.transform)) return;
    const auto entrance = std::min(1.0f, (frame->assetFrame + 1) / 18.0f);
    if (draw_transition_frame(g_shipwreckAssets, frame, entrance)) g_shipwreckFrame = frame;
  } catch (...) {
    LOG_WARN("AR1607 shipwreck ground rendering failed");
  }
}

void finish_shipwreck(game::CGameArea* area) noexcept {
  if (!g_shipwreckRequested) return;
  restore_framing(area);
  reset_area();
}

bool shipwreck_foreground_pending() noexcept {
  return static_cast<bool>(g_shipwreckFrame);
}

void render_shipwreck_foreground() noexcept {
  try {
    if (!g_shipwreckFrame) return;
    const auto index = g_shipwreckFrame->assetFrame;
    const auto entrance = std::min(1.0f, (index + 1) / 18.0f);
    const auto flood = std::clamp((index - 66) / 30.0f, 0.0f, 1.0f);
    const auto fade = g_shipwreckFinished ? 1.0f :
        std::clamp(1.0f - (kShipwreck.last_frame() - index) / float(kShipwreckFadeFrames),
                   0.0f, 1.0f);
    if (draw_transition_frame(g_shipwreckAssets, g_shipwreckFrame, entrance, flood, fade) &&
        index == kShipwreck.last_frame() && !std::exchange(g_shipwreckFinished, true))
      LOG_INFO("AR1607 shipwreck final video frame presented: {}/{}", index + 1, kShipwreck.frameCount);
    g_shipwreckFrame.reset();
  } catch (...) {
    g_shipwreckFrame.reset();
  }
}

bool has_kalah_overlay(const game::CGameArea* renderedArea) noexcept {
  return g_view.valid && g_view.assets == &g_kalahAssets && matches_area(renderedArea, kKalah);
}

game::CPoint project_kalah_arrival(game::CPoint point) noexcept {
  return {point.x + static_cast<int>(kKalah.x), point.y + static_cast<int>(kKalah.y)};
}

void render_kalah_ground() noexcept {
  try {
    if (!std::exchange(g_kalahCueLatched, true)) {
      std::lock_guard lock(g_decodeMutex);
      (void)submit_request_locked(g_kalahAssets, Direction::Opening, 0, "CUT86A");
    }
    // Keep the restored canvas under the outgoing actors until the scripted
    // area switch. AR0607 then renders its own terrain and native actors.
    if (g_kalahFinalFramePresented) {
      if (draw_transition_frame(g_kalahAssets, g_kalahAssets.openHoldFrame)) {
        const auto offset = project_kalah_arrival({});
        g_kalahCamera = {GetTickCount64(), 0, {
            static_cast<int>(std::lround(g_view.transform.scrollX)) - offset.x,
            static_cast<int>(std::lround(g_view.transform.scrollY)) - offset.y,
        }, {}};
      }
      return;
    }
    std::shared_ptr<const VideoFrame> frame;
    AudioUpdate audio{};
    float opacity{};
    if (!acquire_playback_frame(g_kalahAssets, frame::clock_ticks(), frame, audio, opacity) || !frame)
      return;
    const float entrance = std::min(frame->assetFrame / 7.0f, 1.0f);
    if (draw_transition_frame(g_kalahAssets, frame, entrance) && frame->assetFrame == kKalah.last_frame()) {
      g_kalahFinalFramePresented = true;
      LOG_INFO("AR0606 Kalah final video frame presented: {}/{}", frame->assetFrame + 1, kKalah.frameCount);
    }
  } catch (...) {
    LOG_WARN("AR0606 Kalah ground video could not be rendered");
  }
}

bool render_adalon_ground(bool cued) noexcept {
  try {
    if (!cued) {
      if (std::exchange(g_adalonCueLatched, false)) {
        {
          std::lock_guard lock(g_decodeMutex);
          ++g_requestedSerial;
          g_requestedAssets = nullptr;
          g_decodedFrames.clear();
          g_displayFrame.reset();
          g_displayLogicalFrame = -1;
          g_decodeWake.notify_all();
        }
        stop_audio();
      }
      return false;
    }
    if (!std::exchange(g_adalonCueLatched, true)) {
      g_adalonVideoEnded = false;
      g_adalonFinalFramePresented = false;
      std::lock_guard lock(g_decodeMutex);
      (void)submit_request_locked(g_adalonAssets, Direction::Opening, 0, "CUT44C");
    }
    if (g_adalonVideoEnded) return false;
    std::shared_ptr<const VideoFrame> frame;
    AudioUpdate audio{};
    float opacity{};
    (void)acquire_playback_frame(g_adalonAssets, frame::clock_ticks(), frame, audio, opacity);
    if (audio.stop) stop_audio();
    if (!frame) return false;
    if (draw_transition_frame(g_adalonAssets, frame) && frame->assetFrame == kAdalon.last_frame() &&
        !std::exchange(g_adalonFinalFramePresented, true)) {
      LOG_INFO("AR2102 Adalon final video frame presented: {}/{}", frame->assetFrame + 1, kAdalon.frameCount);
    }
    if (audio.start) start_audio(g_adalonAssets, audio.direction, audio.assetFrame);
    return true;
  } catch (...) {
    return false;
  }
}

void render_world_overlay(game::CGameArea* renderedArea) noexcept {
  if (!g_ready.load(std::memory_order_acquire)) return;
  try {
    static bool f9WasDown = false;
    const bool f9Down = (GetAsyncKeyState(VK_F9) & 0x8000) != 0;
    const auto* assets = g_view.assets;
    if (assets == &g_adalonAssets || assets == &g_kalahAssets ||
        assets == &g_shipwreckAssets || assets == &g_basinAssets || assets == &g_promenadeAssets) return;
    const bool abyss = assets && is_abyss_eye(*assets->placement);
    const bool vine = assets && is_vine(*assets->placement);
    if (abyss) {
      if (!g_activeAbyssEye && !g_pendingAbyssEyes.empty()) {
        std::lock_guard lock(g_decodeMutex);
        g_activeAbyssEye = &g_abyssEyeAssets[g_pendingAbyssEyes.front()];
        g_pendingAbyssEyes.pop_front();
        g_displayFrame.reset();
        LOG_INFO("AR2900 {} playing closure", g_activeAbyssEye->placement->object);
        (void)submit_request_locked(*g_activeAbyssEye, Direction::Closing,
                                    g_activeAbyssEye->placement->last_frame(), "rendered-wed-state");
      }
      for (const auto index : g_pendingAbyssEyes) {
        const auto& queued = g_abyssEyeAssets[index];
        draw_transition_frame(queued, queued.openHoldFrame);
      }
      assets = g_activeAbyssEye;
    }
    if (f9Down && !f9WasDown && (assets == &g_arniseAssets || assets == &g_arnise1304Assets)) {
      (void)request();
    }
    f9WasDown = f9Down;
    if (vine) {
      assets = g_activeVine;
      if (assets && g_vineStates[assets - g_vineAssets.data()].phase == VineState::Phase::Waiting)
        return;
    }
    if (!assets || (assets == &g_shaftAssets && !g_shaftTilesReleased)) return;
    if (uses_framing(*assets->placement) && g_riftFraming.active &&
        matches_area(renderedArea, *assets->placement)) {
      area::ViewTransform view{};
      if (area::read_view_transform(renderedArea, view)) g_view.transform = view;
    }

    std::shared_ptr<const VideoFrame> frame;
    AudioUpdate audio{};
    float opacity = 1.0f;
    const bool hasFrame = acquire_playback_frame(*assets, frame::clock_ticks(), frame, audio, opacity);
    if (audio.stop) stop_audio();
    if (audio.start) start_audio(*assets, audio.direction, audio.assetFrame);
    if (!hasFrame || !frame) {
      if (abyss) g_activeAbyssEye = nullptr;
      if (vine) {
        g_activeVine = nullptr;
        g_partyMovementDeadline.store(0, std::memory_order_release);
      }
      if (assets->placement == &kRift) restore_framing(renderedArea);
      return;
    }

    if ((assets == &g_arniseAssets || assets == &g_arnise1304Assets || vine) &&
        matches_area(renderedArea, *assets->placement)) {
      const std::uint32_t lighting = renderedArea->m_cInfinity.m_rgbGlobalLighting;
      g_worldLighting = {static_cast<float>(lighting & 0xFFu) / 255.0f,
                         static_cast<float>((lighting >> 8) & 0xFFu) / 255.0f,
                         static_cast<float>((lighting >> 16) & 0xFFu) / 255.0f};
      if (lighting != g_loggedWorldLighting) {
        LOG_INFO("{} {} world lighting 0x{:06X}", assets->placement->area,
                 assets->placement->object, lighting & 0xFFFFFFu);
        g_loggedWorldLighting = lighting;
      }
    }
    {
      bool night = false;
      if (assets->nightWed && renderedArea && renderedArea->m_pResWED) {
        game::ResrefBuffer wed{};
        night = game::read_runtime_resref(renderedArea->m_pResWED->baseclass_0.resref, wed) &&
                game::resref_view(wed) == assets->nightWed;
      }
      if (night != g_nightWedActive)
        LOG_INFO("{} {} night ratio {}", assets->placement->area, assets->placement->object,
                 night ? "active" : "inactive");
      g_nightWedActive = night;
    }
    draw_transition_frame(*assets, frame, opacity);
  } catch (...) {
    if (!g_loggedFailure) {
      LOG_ERROR("Bridge transition renderer raised an unexpected exception");
      g_loggedFailure = true;
    }
  }
}

void shutdown() noexcept {
  for (auto& idle : g_parasites) stop_parasite_idle(idle);
  reset_parasite_deaths();
  stop_audio();
  if (g_audioMaster) g_audioMaster->DestroyVoice();
  g_audioMaster = nullptr;
  release_com(g_audioMixer);
  if (g_audioModule) FreeLibrary(g_audioModule);
  g_audioModule = nullptr;
  g_sfxVolume = 100;
  g_carstonSawIntactState = false;
  g_carstonTileChangeObserved = false;
  g_suldanessellarSawClosedState = false;
  g_shaftSawOpenState = false;
  g_shaftTilesReleased = false;
  g_partyMovementDeadline.store(0, std::memory_order_release);
  restore_framing();
  g_ready.store(false, std::memory_order_release);
  try {
    {
      std::lock_guard lock(g_decodeMutex);
      g_stopping = true;
      g_decodeWake.notify_all();
    }
    const auto joinResult = g_decodeWorker.join();
    if (joinResult == detail::ProcessLifetimeWorker::JoinResult::SelfJoinRejected) {
      LOG_ERROR(
          "AR1300 bridge transition shutdown rejected a decoder self-join; worker state retained");
      return;
    }
    if (joinResult == detail::ProcessLifetimeWorker::JoinResult::WaitFailed) {
      LOG_ERROR(
          "AR1300 bridge transition shutdown could not join the decoder; worker state retained");
      return;
    }
    {
      std::lock_guard lock(g_decodeMutex);
      g_decodedFrames.clear();
      g_requestedSerial = 0;
      g_requestedDirection = Direction::Opening;
      g_requestedStartLogicalFrame = 0;
      g_requestedAssets = nullptr;
      g_handledSerial = 0;
      g_streamEndedSerial = 0;
      g_failedSerial = 0;
      g_stopping = false;
    }
    if (g_context && game::gl::current_context() == g_context) {
      const auto& gl = game::gl::get_gl_functions();
      if (gl.glDeleteTextures) {
        for (auto& death : g_parasiteDeaths) {
          if (death.playback.foregroundTexture) gl.glDeleteTextures(1, &death.playback.foregroundTexture);
        }
        for (auto& idle : g_parasites) {
          if (idle.groundTexture) gl.glDeleteTextures(1, &idle.groundTexture);
          if (idle.foregroundTexture) gl.glDeleteTextures(1, &idle.foregroundTexture);
        }
      }
      if (g_vao && gl.glDeleteVertexArrays) gl.glDeleteVertexArrays(1, &g_vao);
      if (g_texture && gl.glDeleteTextures) gl.glDeleteTextures(1, &g_texture);
      if (g_program && gl.glDeleteProgram) gl.glDeleteProgram(g_program);
    }
    forget_gl_resources();
    const auto releaseParasite = [](ParasiteIdle& idle) {
      if (idle.frames) UnmapViewOfFile(idle.frames);
      idle = {};
    };
    for (auto& idle : g_parasites) releaseParasite(idle);
    for (auto& death : g_parasiteDeaths) releaseParasite(death.playback);
    for (auto& player : g_parasiteVideos) {
      if (!player.stop()) {
        LOG_ERROR("AR2806 parasite decoder could not be joined");
        return;
      }
    }
    if (g_mediaFoundationStarted) {
      MFShutdown();
      g_mediaFoundationStarted = false;
    }
    g_arniseAssets = {};
    g_arnise1304Assets = {};
    g_riftAssets = {};
    g_spellholdAssets = {};
    g_spellholdBlocksAssets = {};
    g_spellholdWallAssets = {};
    g_illithidCapsuleAssets = {};
    g_abyssEyeAssets = {};
    g_abyssEyeStates.fill(RenderedDoorState::Unknown);
    g_pendingAbyssEyes.clear();
    g_activeAbyssEye = nullptr;
    g_vineAssets = {};
    g_carstonAssets = {};
    g_suldanessellarAssets = {};
    g_shaftAssets = {};
    g_adalonAssets = {};
    g_kalahAssets = {};
    g_shipwreckAssets = {};
    g_promenadeAssets = {};
    g_promenadeSmoke.clear();
    g_basinAssets = {};
    g_ilmaterJetFrames = {};
    g_ilmaterJetEnabled = {};
    g_basin = {};
    g_basinHandoff = {};
    g_shipwreckRequested = false;
    g_shipwreckFinished = false;
    g_shipwreckFrame.reset();
    g_kalahCueLatched = false;
    g_kalahFinalFramePresented = false;
    g_adalonCueLatched = false;
    g_adalonVideoEnded = false;
    g_adalonFinalFramePresented = false;
    g_view = {};
    g_renderSerial = 0;
    g_renderDirection = Direction::Opening;
    g_renderStartLogicalFrame = 0;
    g_renderStartAssetFrame = 0;
    g_playing = false;
    g_waitingForStart = false;
    g_displayFrame.reset();
    g_displayLogicalFrame = -1;
    g_renderedDoorStateKnown = false;
    g_renderedDoorOpen = false;
    g_activeVine = nullptr;
    g_vineStates = {};
    g_loggedActive = false;
    g_loggedFailure = false;
  } catch (...) {
    // The worker has either been joined or remains protected by its DLL
    // self-reference. Never force cleanup from this noexcept boundary.
    return;
  }
  // Must be the final operation: explicit callers still own the normal loader
  // reference, while the worker-only reference is no longer needed.
  (void)g_decodeWorker.release_module_reference();
}

}  // namespace iee::bridge
