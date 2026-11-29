#include "bridge_transition.h"

#include <windows.h>
#include <mmsystem.h>
#include <mfapi.h>
#include <mfidl.h>
#include <mfreadwrite.h>

#include <algorithm>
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
#include "iee/game/opengl_types.h"
#include "iee/game/resref_runtime.h"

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
constexpr wchar_t kAudioAlias[] = L"IEEBridgeTransition";
constexpr std::size_t kFrameCacheLimit = 8;
constexpr int kFrameCount = 124;
constexpr std::int64_t kHundredNanosecondsPerSecond = 10'000'000;
constexpr std::int64_t kFrameHoldHundredNanoseconds = kHundredNanosecondsPerSecond / 24;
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

  constexpr int last_frame() const noexcept { return frameCount - 1; }
};

constexpr BridgePlacement kArnise{"AR1300", "BRIDGE01", 2048, 2048, kFrameCount, 2848.0f, 1984.0f};
constexpr BridgePlacement kRift{"AR0204", "BRIDGE01", 1152, 1152, kFrameCount, 3344.0f, 2224.0f};
constexpr BridgePlacement kSpellhold{"AR1504", "TRAP01", 1792, 1344, 39, 198.0f, 140.25f};
constexpr ULONGLONG kRiftPanMs = 420;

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
  if ((tileIndex >= 2527 && tileIndex <= 2528) ||
      (tileIndex >= 2606 && tileIndex <= 2608) ||
      (tileIndex >= 2685 && tileIndex <= 2689) ||
      (tileIndex >= 2765 && tileIndex <= 2769) ||
      (tileIndex >= 2845 && tileIndex <= 2850) ||
      (tileIndex >= 2925 && tileIndex <= 2931) ||
      (tileIndex >= 3007 && tileIndex <= 3010) || tileIndex == 3089) {
    return RenderedDoorState::Open;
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
static_assert(rendered_door_state_for_tile(kArnise, 2528) == RenderedDoorState::Open);
static_assert(rendered_door_state_for_tile(kArnise, 4841) == RenderedDoorState::Closed);
// Cell 3006 has WED secondary=-1 and is rendered in both door states. It must
// never vote "open" while the other BRIDGE01 cells select their closed tiles.
static_assert(rendered_door_state_for_tile(kArnise, 3006) == RenderedDoorState::Unknown);
static_assert(rendered_door_state_for_tile(kArnise, 4872) == RenderedDoorState::Unknown);
static_assert(rendered_door_state_for_tile(kRift, 2328) == RenderedDoorState::Open);
static_assert(rendered_door_state_for_tile(kRift, 4020) == RenderedDoorState::Closed);
static_assert(rendered_door_state_for_tile(kRift, 2528) == RenderedDoorState::Unknown);

struct VideoFrame {
  int width{};
  int height{};
  std::int64_t timestamp{};
  int assetFrame{-1};
  std::vector<std::uint8_t> bgra;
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
BridgeAssets g_riftAssets;
BridgeAssets g_spellholdAssets;
std::deque<std::shared_ptr<const VideoFrame>> g_decodedFrames;
std::uint64_t g_requestedSerial{};
Direction g_requestedDirection{Direction::Opening};
int g_requestedStartLogicalFrame{};
const BridgeAssets* g_requestedAssets{};
std::uint64_t g_handledSerial{};
std::uint64_t g_streamEndedSerial{};
std::uint64_t g_failedSerial{};
bool g_stopping{};
bool g_mediaFoundationStarted{};
std::atomic<bool> g_ready{false};
// Safety deadline also releases movement if rendering stops while a scene is pending.
std::atomic<ULONGLONG> g_partyMovementDeadline{};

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
bool g_audioAliasOpen{};
ViewState g_view;

// Only the game/render thread owns the framing and its temporary HUD state.
RiftFramingApi g_riftFramingApi;
struct RiftFraming {
  bool active{};
  bool centered{};
  bool hudWasHidden{};
  ULONGLONG startedAt{};
  int startX{};
  int startY{};
};
RiftFraming g_riftFraming;

void restore_rift_hud() noexcept {
  if (!g_riftFraming.active) return;
  const bool wasHidden = g_riftFraming.hudWasHidden;
  g_riftFraming = {};
  if (g_riftFramingApi.isHudHidden() != wasHidden) g_riftFramingApi.setHudHidden(wasHidden);
}

bool is_rift_area(const game::CGameArea* area) noexcept {
  game::ResrefBuffer resref{};
  return area && game::read_runtime_resref(&area->m_resref, resref) &&
         game::resref_view(resref) == kRift.area;
}

// Render-thread-owned GL resources.
HGLRC g_context{};
unsigned g_program{};
unsigned g_texture{};
unsigned g_vao{};
int g_sourceUniform{-1};
int g_pregradedUniform{-1};
int g_rectOriginUniform{-1};
int g_rectSizeUniform{-1};
int g_viewportUniform{-1};
int g_textureWidth{};
int g_textureHeight{};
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

void main() {
    const vec2 positions[6] = vec2[6](
        vec2(0.0, 0.0), vec2(1.0, 0.0), vec2(0.0, 1.0),
        vec2(0.0, 1.0), vec2(1.0, 0.0), vec2(1.0, 1.0)
    );
    vec2 local = positions[gl_VertexID];
    vec2 pixel = uRectOrigin + local * uRectSize;
    vec2 clip = vec2(pixel.x / uViewportSize.x * 2.0 - 1.0,
                     1.0 - pixel.y / uViewportSize.y * 2.0);
    gl_Position = vec4(clip, 0.0, 1.0);
    // Media Foundation's RGB32 buffer begins with its top scanline. OpenGL
    // treats that row as texture-v=0, so preserve the original top-to-bottom
    // image by mapping v=0 to the top screen edge.
    vUv = local;
}
)glsl";

constexpr const char* kFragmentSource = R"glsl(
#version 330 core
in vec2 vUv;
out vec4 outColor;
uniform sampler2D uSource;
uniform bool uPregraded;
uniform vec2 uRectSize;
uniform vec2 uViewportSize;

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

void main() {
    // The source bridge frames need the same AR1300 presentation transform as
    // the native map. These coefficients
    // were fitted from matching pixels in the native closed-bridge crop and an
    // in-game capture of AR1300.  Apply the same transform to every decoded
    // frame; no spatial mask or animation-phase adjustment is involved.
    vec4 sampleColor = texture(uSource, vUv);
    if (uPregraded) {
        outColor = sampleColor;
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
    graded *= ar1300LightingGain(vUv);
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

void stop_audio() noexcept {
  if (!g_audioAliasOpen) return;
  const std::wstring stopCommand = std::wstring(L"stop ") + kAudioAlias;
  const std::wstring closeCommand = std::wstring(L"close ") + kAudioAlias;
  (void)mciSendStringW(stopCommand.c_str(), nullptr, 0, nullptr);
  (void)mciSendStringW(closeCommand.c_str(), nullptr, 0, nullptr);
  g_audioAliasOpen = false;
}

void start_audio(const BridgeAssets& assets, Direction direction, int assetFrame) noexcept {
  try {
    stop_audio();
    const auto& path = direction == Direction::Opening ? assets.openingAudio : assets.closingAudio;
    if (!std::filesystem::is_regular_file(path)) return;

    // The legacy waveaudio driver can reject long absolute filenames even when the file exists.
    const auto relative = path.lexically_relative(std::filesystem::current_path());
    const auto& audioPath = !relative.empty() && relative.native().size() < path.native().size()
                                ? relative : path;
    const std::wstring openCommand = std::wstring(L"open \"") + audioPath.wstring() +
                                     L"\" type waveaudio alias " + kAudioAlias;
    MCIERROR error = mciSendStringW(openCommand.c_str(), nullptr, 0, nullptr);
    if (error != 0) {
      LOG_WARN("{} bridge transition audio could not open (MCI error {})",
               assets.placement->area, static_cast<unsigned>(error));
      return;
    }
    g_audioAliasOpen = true;

    const std::wstring formatCommand =
        std::wstring(L"set ") + kAudioAlias + L" time format milliseconds";
    error = mciSendStringW(formatCommand.c_str(), nullptr, 0, nullptr);
    const auto milliseconds = timestamp_for_frame(std::clamp(assetFrame, 0, assets.placement->last_frame())) / 10'000;
    const std::wstring playCommand = std::wstring(L"play ") + kAudioAlias + L" from " +
                                     std::to_wstring(milliseconds);
    if (error == 0) error = mciSendStringW(playCommand.c_str(), nullptr, 0, nullptr);
    if (error != 0) {
      LOG_WARN("{} bridge transition audio could not seek/play (MCI error {})",
               assets.placement->area, static_cast<unsigned>(error));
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
  g_decodedFrames.clear();
  g_streamEndedSerial = 0;
  g_failedSerial = 0;
  if (assets.placement == &kRift) {
    g_partyMovementDeadline.store(GetTickCount64() + 8'000, std::memory_order_release);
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
  g_rectOriginUniform = -1;
  g_rectSizeUniform = -1;
  g_viewportUniform = -1;
  g_textureWidth = 0;
  g_textureHeight = 0;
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
  g_rectOriginUniform = gl.glGetUniformLocation(program, "uRectOrigin");
  g_rectSizeUniform = gl.glGetUniformLocation(program, "uRectSize");
  g_viewportUniform = gl.glGetUniformLocation(program, "uViewportSize");
  LOG_INFO("AR1300 bridge transition renderer initialized");
  return true;
}

bool upload_frame(const game::gl::OpenGLFunctions& gl, const VideoFrame& frame) noexcept {
  if (frame.width <= 0 || frame.height <= 0 || frame.bgra.size() !=
          static_cast<std::size_t>(frame.width) * static_cast<std::size_t>(frame.height) * 4u) {
    return false;
  }
  int unpackAlignment = 4;
  gl.glGetIntegerv(game::gl::UNPACK_ALIGNMENT, &unpackAlignment);
  game::gl::discard_errors();
  gl.glPixelStorei(game::gl::UNPACK_ALIGNMENT, 1);
  gl.glBindTexture(game::gl::TEXTURE_2D, g_texture);
  gl.glTexParameteri(game::gl::TEXTURE_2D, game::gl::TEXTURE_MIN_FILTER,
                     static_cast<int>(game::gl::LINEAR));
  gl.glTexParameteri(game::gl::TEXTURE_2D, game::gl::TEXTURE_MAG_FILTER,
                     static_cast<int>(game::gl::LINEAR));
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

bool queue_frame(std::uint64_t serial, std::shared_ptr<const VideoFrame> frame) {
  std::unique_lock lock(g_decodeMutex);
  g_decodeWake.wait(lock, [&] {
    return g_stopping || serial != g_requestedSerial || g_decodedFrames.size() < kFrameCacheLimit;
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
  IMFMediaType* requestedType = nullptr;
  IMFMediaType* actualType = nullptr;
  bool success = false;

  const auto cleanup = [&] {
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
  result = MFCreateMediaType(&requestedType);
  if (SUCCEEDED(result)) result = requestedType->SetGUID(MF_MT_MAJOR_TYPE, MFMediaType_Video);
  if (SUCCEEDED(result)) result = requestedType->SetGUID(MF_MT_SUBTYPE, MFVideoFormat_RGB32);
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
  const auto& placement = *assets.placement;
  const auto lastFrame = placement.last_frame();
  if (FAILED(result) || width == 0 || height == 0 || width > 4096 || height > 4096 ||
      (!assets.matte.empty() && (width != static_cast<UINT32>(placement.mediaWidth) ||
                                 height != static_cast<UINT32>(placement.mediaHeight)))) {
    LOG_ERROR("{} bridge transition: unsupported decoded frame format (HRESULT 0x{:08X})",
              assets.placement->area, static_cast<unsigned>(result));
    cleanup();
    return false;
  }
  const auto stride = rawStride == 0 ? static_cast<LONG>(width * 4)
                                     : static_cast<LONG>(rawStride);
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
    const auto expectedMin = static_cast<std::uint64_t>(width) * static_cast<std::uint64_t>(height) * 4u;
    if (FAILED(result) || !data || currentLength < expectedMin) {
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
    frame->bgra.resize(static_cast<std::size_t>(width) * static_cast<std::size_t>(height) * 4u);
    const auto rowBytes = static_cast<std::size_t>(width) * 4u;
    for (UINT32 row = 0; row < height; ++row) {
      const auto sourceRow = stride >= 0 ? static_cast<std::ptrdiff_t>(row) * stride
                                         : static_cast<std::ptrdiff_t>(height - 1 - row) * -stride;
      std::copy_n(data + sourceRow, rowBytes, frame->bgra.data() + static_cast<std::size_t>(row) * rowBytes);
    }
    buffer->Unlock();
    release_com(buffer);
    if (&placement != &kArnise && (assetFrame == 0 || assetFrame == lastFrame)) {
      const int logicalFrame = frame_for(placement, direction, assetFrame);
      const auto& endpoint = logicalFrame == 0 ? assets.closedHoldFrame : assets.openHoldFrame;
      frame->bgra = endpoint->bgra;
    } else {
      apply_pregraded_matte(*frame, assets.matte);
    }
    if (!queue_frame(serial, std::move(frame))) break;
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
          if (assets->placement == &kRift) {
            g_partyMovementDeadline.store(0, std::memory_order_release);
          }
        }
        g_decodeWake.notify_all();
      }
    }
  } catch (...) {
    std::lock_guard lock(g_decodeMutex);
    g_failedSerial = g_requestedSerial;
    g_decodeWake.notify_all();
    LOG_ERROR("AR1300 bridge transition decoder stopped after an unexpected exception");
  }
}

unsigned __stdcall decoder_thread_entry(void*) noexcept {
  decoder_thread_main();
  return 0;
}

bool acquire_playback_frame(const BridgeAssets& assets, std::int64_t nowTicks,
                            std::shared_ptr<const VideoFrame>& out, AudioUpdate& audio) {
  audio = {};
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
    const bool waitingForCamera = assets.placement == &kRift && g_riftFramingApi.setViewPosition &&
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
    if (assets.placement == &kRift) {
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
    g_decodeWake.notify_all();
  }

  const auto frequency = frame::clock_frequency();
  if (frequency <= 0 || !g_displayFrame) return false;
  const auto elapsed = nowTicks >= g_playStartTicks ? nowTicks - g_playStartTicks : 0;
  const auto targetTimestamp = timestamp_for_frame(g_renderStartAssetFrame) +
                               elapsed * kHundredNanosecondsPerSecond / frequency;
  while (!g_decodedFrames.empty() &&
         g_decodedFrames.front()->timestamp <= targetTimestamp) {
    g_displayFrame = g_decodedFrames.front();
    g_decodedFrames.pop_front();
    g_displayLogicalFrame =
        frame_for(placement, g_renderDirection, g_displayFrame->assetFrame);
    g_decodeWake.notify_all();
  }
  const bool exhausted = g_streamEndedSerial == g_renderSerial && g_decodedFrames.empty() &&
                         targetTimestamp >=
                             timestamp_for_frame(lastFrame) + kFrameHoldHundredNanoseconds;
  if (exhausted) {
    g_playing = false;
    g_displayFrame.reset();
    g_displayLogicalFrame = -1;
    g_requestedAssets = nullptr;
    audio.stop = true;
    if (assets.placement == &kRift) {
      g_partyMovementDeadline.store(0, std::memory_order_release);
    }
    return false;
  }
  out = g_displayFrame;
  return true;
}

bool calculate_rect(const BridgePlacement& placement, const int viewport[4], float& x, float& y,
                    float& width, float& height) noexcept {
  if (!g_view.valid || viewport[2] <= 0 || viewport[3] <= 0 ||
      g_view.transform.viewWorldW <= 0.0f || g_view.transform.viewWorldH <= 0.0f) {
    return false;
  }
  // Scale the logical CInfinity world transform into the live GL viewport.
  // Vertex coordinates are local to glViewport: its x/y origin is applied by
  // OpenGL after NDC conversion and must not be added here a second time.
  const float screenWidth = static_cast<float>(viewport[2]);
  const float screenHeight = static_cast<float>(viewport[3]);
  x = (placement.x - g_view.transform.scrollX) * screenWidth / g_view.transform.viewWorldW;
  y = (placement.y - g_view.transform.scrollY) * screenHeight / g_view.transform.viewWorldH;
  width = (placement.mediaWidth * .25f) * screenWidth / g_view.transform.viewWorldW;
  height = (placement.mediaHeight * .25f) * screenHeight / g_view.transform.viewWorldH;
  return width > 0.0f && height > 0.0f;
}

BridgeAssets load_assets(const std::filesystem::path& directory, const BridgePlacement& placement) {
  BridgeAssets assets;
  const bool localized = &placement != &kArnise;
  const auto* areaName = placement.area;
  try {
    if (localized && !std::filesystem::is_directory(directory)) return {};
    assets.openingVideo = directory / (localized ? L"open.mp4" : kForwardVideoName);
    assets.closingVideo = directory / (localized ? L"close.mp4" : kReverseVideoName);
    assets.openingAudio = directory / (localized ? L"open.wav" : kForwardAudioName);
    assets.closingAudio = directory / (localized ? L"close.wav" : kReverseAudioName);
    const auto closedHold = directory / (&placement == &kRift ? L"end.bgra" : localized ? L"closed.bgra" : kClosedHoldFrameName);
    const auto openHold = directory / (&placement == &kRift ? L"start.bgra" : localized ? L"open.bgra" : kOpenHoldFrameName);
    const auto mattePath = directory / (localized ? L"matte.alpha" : kPregradedMatteName);
    if (!std::filesystem::is_regular_file(assets.openingVideo) ||
        !std::filesystem::is_regular_file(assets.closingVideo)) {
      LOG_WARN("{} bridge transition disabled: opening or closing video is missing", areaName);
      return {};
    }
    if (!load_hold_frame(closedHold, placement, 0, assets.closedHoldFrame) ||
        !load_hold_frame(openHold, placement, placement.last_frame(), assets.openHoldFrame)) {
      LOG_WARN("{} bridge transition disabled: invalid BGRA endpoints", areaName);
      return {};
    }
    if (localized || std::filesystem::exists(mattePath)) {
      assets.matte.resize(static_cast<std::size_t>(placement.mediaWidth) * placement.mediaHeight);
      std::ifstream stream(mattePath, std::ios::binary);
      if (!stream.read(reinterpret_cast<char*>(assets.matte.data()),
                       static_cast<std::streamsize>(assets.matte.size())) ||
          stream.peek() != std::char_traits<char>::eof()) {
        LOG_WARN("{} bridge transition disabled: invalid pregraded matte", areaName);
        return {};
      }
      // The legacy MCI waveaudio driver can reject the long reverse basename.
      if (!localized) assets.closingAudio = directory / kPregradedReverseAudioName;
      if (!std::filesystem::is_regular_file(assets.openingAudio) ||
          !std::filesystem::is_regular_file(assets.closingAudio)) {
        LOG_WARN("{} bridge transition disabled: pregraded audio is missing", areaName);
        return {};
      }
      LOG_INFO("{} bridge pregraded media and localized matte enabled", areaName);
    }
    assets.placement = &placement;
    return assets;
  } catch (const std::exception& error) {
    LOG_WARN("{} bridge transition disabled: {}", areaName, error.what());
    return {};
  }
}

}  // namespace

bool prepare(const std::filesystem::path& assetDirectory) noexcept {
  shutdown();
  try {
    g_arniseAssets = load_assets(assetDirectory, kArnise);
    g_riftAssets = load_assets(assetDirectory / "AR0204", kRift);
    g_spellholdAssets = load_assets(assetDirectory / "AR1504", kSpellhold);
    if (!g_arniseAssets.placement && !g_riftAssets.placement && !g_spellholdAssets.placement) return false;
    const HRESULT result = MFStartup(MF_VERSION, MFSTARTUP_LITE);
    if (FAILED(result)) {
      LOG_WARN("Bridge transition disabled: Media Foundation startup failed (HRESULT 0x{:08X})",
               static_cast<unsigned>(result));
      shutdown();
      return false;
    }
    g_mediaFoundationStarted = true;
    if (!g_decodeWorker.start(&decoder_thread_entry, nullptr, &g_decodeWorker)) {
      LOG_WARN("Bridge transition disabled: decoder worker or DLL lifetime guard could not start");
      shutdown();
      return false;
    }
    g_ready.store(true, std::memory_order_release);
    for (const auto* assets : {&g_arniseAssets, &g_riftAssets, &g_spellholdAssets}) {
      if (assets->placement) {
        LOG_INFO("{} bridge transition prepared for rendered WED door tracking: {}",
                 assets->placement->area, assets->openingVideo.string());
      }
    }
    return true;
  } catch (const std::exception& error) {
    LOG_WARN("Bridge transition disabled: {}", error.what());
  } catch (...) {
    LOG_WARN("Bridge transition disabled by an unknown initialization failure");
  }
  shutdown();
  return false;
}

void publish_view(const area::ViewTransform& view, std::string_view areaResref) noexcept {
  const BridgeAssets* assets = nullptr;
  if (g_ready.load(std::memory_order_acquire)) {
    if (areaResref == kArnise.area && g_arniseAssets.placement) assets = &g_arniseAssets;
    if (areaResref == kRift.area && g_riftAssets.placement) assets = &g_riftAssets;
    if (areaResref == kSpellhold.area && g_spellholdAssets.placement) assets = &g_spellholdAssets;
  }
  if (g_view.assets != assets) reset_area();
  g_view = {view, view.viewWorldW > 0.0f && view.viewWorldH > 0.0f, assets};
}

void reset_area() noexcept {
  g_partyMovementDeadline.store(0, std::memory_order_release);
  restore_rift_hud();
  g_view = {};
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
    g_decodeWake.notify_all();
  } catch (...) {
  }
  stop_audio();
}

bool blocks_party_movement() noexcept {
  const auto deadline = g_partyMovementDeadline.load(std::memory_order_acquire);
  return deadline != 0 && GetTickCount64() < deadline;
}

void configure_rift_framing(RiftFramingApi api) noexcept {
  restore_rift_hud();
  g_riftFramingApi = api.isHudHidden && api.setHudHidden && api.setViewPosition ? api : RiftFramingApi{};
}

void prepare_world_overlay(game::CGameArea* renderedArea) noexcept {
  if (!g_riftFramingApi.setViewPosition) return;
  try {
    bool playingRift = false;
    {
      std::lock_guard lock(g_decodeMutex);
      playingRift = g_requestedAssets == &g_riftAssets && g_requestedSerial != g_failedSerial;
    }
    if (!playingRift || !blocks_party_movement() || !is_rift_area(renderedArea)) {
      restore_rift_hud();
      return;
    }
    auto& infinity = renderedArea->m_cInfinity;
    area::ViewTransform view{};
    int x{}, y{};
    if (!core::safe_read(&infinity.nNewX, x) || !core::safe_read(&infinity.nNewY, y) ||
        !area::read_view_transform(renderedArea, view)) {
      return;
    }
    const auto now = GetTickCount64();
    if (!g_riftFraming.active) {
      g_riftFraming = {true, false, g_riftFramingApi.isHudHidden(), now, x, y};
      LOG_INFO("AR0204 bridge framing began: scroll=({}, {}), HUD previously hidden={}",
               x, y, g_riftFraming.hudWasHidden);
    }
    if (!g_riftFramingApi.isHudHidden()) g_riftFramingApi.setHudHidden(true);
    if (g_riftFraming.centered) return;

    const double t = std::min(1.0, static_cast<double>(now - g_riftFraming.startedAt) / kRiftPanMs);
    const double eased = t * t * (3.0 - 2.0 * t);
    // SetViewPosition takes the viewport's native origin. Convert from the
    // same view transform used to draw the video, including any inset.
    const double targetX = kRift.x + (kRift.mediaWidth * .25 - view.viewWorldW) * .5 + (x - view.scrollX);
    const double targetY = kRift.y + (kRift.mediaHeight * .25 - view.viewWorldH) * .5 + (y - view.scrollY);
    const int nextX = static_cast<int>(std::lround(g_riftFraming.startX + (targetX - g_riftFraming.startX) * eased));
    const int nextY = static_cast<int>(std::lround(g_riftFraming.startY + (targetY - g_riftFraming.startY) * eased));
    (void)g_riftFramingApi.setViewPosition(&infinity, nextX, nextY, true);
    if (t >= 1.0) {
      g_riftFraming.centered = true;
      LOG_INFO("AR0204 bridge framing centered: scroll=({}, {}), world-view={}x{}",
               nextX, nextY, view.viewWorldW, view.viewWorldH);
    }
  } catch (...) {
    restore_rift_hud();
  }
}

void observe_rendered_tile(int tileIndex, const game::CResTileSet* tileset) noexcept {
  if (!g_ready.load(std::memory_order_acquire) || !g_view.assets) return;
  const auto& assets = *g_view.assets;
  const auto& placement = *assets.placement;
  const auto state = rendered_door_state_for_tile(placement, tileIndex);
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
    if (!g_renderedDoorStateKnown) {
      g_renderedDoorStateKnown = true;
      g_renderedDoorOpen = open;
      LOG_INFO("{} {} rendered state acquired: {}, tile={}",
               placement.area, placement.object, open ? "open" : "closed", tileIndex);
      return;
    }
    if (open == g_renderedDoorOpen) return;

    g_renderedDoorOpen = open;
    const Direction direction = open ? Direction::Opening : Direction::Closing;
    // Spellhold has independent source clips. Their frame numbers do not
    // describe a shared trajectory when a new WED edge interrupts playback.
    const bool reversing = &placement != &kSpellhold && g_displayLogicalFrame >= 0 &&
                           (g_playing || g_waitingForStart);
    if (&placement == &kSpellhold) g_displayFrame.reset();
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
  return g_view.assets == &g_spellholdAssets;
}

bool request() noexcept {
  if (!g_ready.load(std::memory_order_acquire)) return false;
  try {
    std::lock_guard lock(g_decodeMutex);
    if (!g_arniseAssets.placement ||
        (g_requestedAssets && g_requestedAssets != &g_arniseAssets)) {
      return false;
    }
    return submit_request_locked(g_arniseAssets, Direction::Opening, 0, "F9/export-diagnostic");
  } catch (...) {
    return false;
  }
}

void render_world_overlay(const game::CGameArea* renderedArea) noexcept {
  if (!g_ready.load(std::memory_order_acquire)) return;
  try {
    static bool f9WasDown = false;
    const bool f9Down = (GetAsyncKeyState(VK_F9) & 0x8000) != 0;
    const auto* assets = g_view.assets;
    if (f9Down && !f9WasDown && assets == &g_arniseAssets) {
      (void)request();
    }
    f9WasDown = f9Down;
    if (!assets) return;
    if (assets->placement == &kRift && g_riftFraming.active && is_rift_area(renderedArea)) {
      area::ViewTransform view{};
      if (area::read_view_transform(renderedArea, view)) g_view.transform = view;
    }

    std::shared_ptr<const VideoFrame> frame;
    AudioUpdate audio{};
    const bool hasFrame = acquire_playback_frame(*assets, frame::clock_ticks(), frame, audio);
    if (audio.stop) stop_audio();
    if (audio.start) start_audio(*assets, audio.direction, audio.assetFrame);
    if (!hasFrame || !frame) {
      if (assets->placement == &kRift) restore_rift_hud();
      return;
    }

    const HGLRC context = game::gl::current_context();
    if (!context) return;
    const auto& gl = game::gl::get_gl_functions();
    if (g_context && g_context != context) forget_gl_resources();
    if (!g_program && !initialize_gl_resources(gl, context)) {
      if (!g_loggedFailure) {
        LOG_ERROR("{} bridge transition renderer disabled after an OpenGL initialization failure",
                  assets->placement->area);
        g_loggedFailure = true;
      }
      return;
    }

    DrawState state{};
    if (!capture_draw_state(gl, state)) return;
    int viewport[4]{};
    gl.glGetIntegerv(game::gl::VIEWPORT, viewport);
    float rectX = 0.0f;
    float rectY = 0.0f;
    float rectWidth = 0.0f;
    float rectHeight = 0.0f;
    if (!calculate_rect(*assets->placement, viewport, rectX, rectY, rectWidth, rectHeight) ||
        !upload_frame(gl, *frame)) {
      restore_draw_state(gl, state);
      return;
    }
    if (!g_loggedGeometry) {
      LOG_INFO(
          "{} bridge map target: framebuffer={}, viewport=({}, {}, {}x{}), "
          "rect=({}, {}, {}x{}), scroll=({}, {}), world-view={}x{}",
          assets->placement->area, state.framebuffer, viewport[0], viewport[1], viewport[2],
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
    gl.glUniform1i(g_pregradedUniform, !assets->matte.empty());
    gl.glUniform2f(g_rectOriginUniform, rectX, rectY);
    gl.glUniform2f(g_rectSizeUniform, rectWidth, rectHeight);
    gl.glUniform2f(g_viewportUniform, static_cast<float>(viewport[2]), static_cast<float>(viewport[3]));
    gl.glBindVertexArray(g_vao);
    gl.glDrawArrays(game::gl::TRIANGLES, 0, 6);
    const bool succeeded = game::gl::check_error("Bridge transition draw");
    restore_draw_state(gl, state);
    if (succeeded && !g_loggedActive) {
      LOG_INFO("{} {} transition is actively rendering; rendered WED tiles drive it",
               assets->placement->area, assets->placement->object);
      g_loggedActive = true;
    }
  } catch (...) {
    if (!g_loggedFailure) {
      LOG_ERROR("Bridge transition renderer raised an unexpected exception");
      g_loggedFailure = true;
    }
  }
}

void shutdown() noexcept {
  g_partyMovementDeadline.store(0, std::memory_order_release);
  restore_rift_hud();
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
      if (g_vao && gl.glDeleteVertexArrays) gl.glDeleteVertexArrays(1, &g_vao);
      if (g_texture && gl.glDeleteTextures) gl.glDeleteTextures(1, &g_texture);
      if (g_program && gl.glDeleteProgram) gl.glDeleteProgram(g_program);
    }
    forget_gl_resources();
    if (g_mediaFoundationStarted) {
      MFShutdown();
      g_mediaFoundationStarted = false;
    }
    stop_audio();
    g_arniseAssets = {};
    g_riftAssets = {};
    g_spellholdAssets = {};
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
