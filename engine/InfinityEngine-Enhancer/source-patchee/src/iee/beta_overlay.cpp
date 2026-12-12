#include "iee/beta_overlay.h"
#include "iee/game/opengl_types.h"

#include <commctrl.h>
#include <shellapi.h>
#include <windowsx.h>
#include <GL/gl.h>

#include <array>

#include "../../../../beta_badge_win32.h"
#include "iee/core/logger.h"

namespace iee::beta_overlay {
namespace {
namespace badge = bg2hd::beta_badge;
using namespace game::gl;

constexpr UINT_PTR subclassId = 0x42473248;
constexpr unsigned drawFramebuffer = 0x8CA9;
constexpr unsigned pixelUnpackBuffer = 0x88EC;
constexpr unsigned vertexShader = 0x8B31;
constexpr unsigned fragmentShader = 0x8B30;
constexpr unsigned compileStatus = 0x8B81;
constexpr unsigned linkStatus = 0x8B82;
constexpr std::array capabilities{BLEND, CULL_FACE, DEPTH_TEST, SCISSOR_TEST, STENCIL_TEST, FRAMEBUFFER_SRGB};

struct Resources {
  HGLRC context{};
  unsigned program{};
  unsigned texture{};
  unsigned vao{};
  bool attempted{};
};
Resources resources;
HWND inputWindow{};
bool badgePressed{};
bool drawn{};
bool handActive{};
HCURSOR previousCursor{};
HICON gameIcon{}, smallGameIcon{};

void set_game_window_icon(HWND window) noexcept {
  wchar_t executable[32768];
  const auto size = GetModuleFileNameW(nullptr, executable, ARRAYSIZE(executable));
  if (!size || size >= ARRAYSIZE(executable)) return;
  ExtractIconExW(executable, 0, &gameIcon, &smallGameIcon, 1);
  const auto root = GetAncestor(window, GA_ROOT);
  if (gameIcon) SendMessageW(root, WM_SETICON, ICON_BIG, reinterpret_cast<LPARAM>(gameIcon));
  if (smallGameIcon) SendMessageW(root, WM_SETICON, ICON_SMALL, reinterpret_cast<LPARAM>(smallGameIcon));
}

bool update_badge_cursor(HWND window) noexcept {
  static const auto hand = LoadCursor(nullptr, IDC_HAND);
  if (hand && GetForegroundWindow() == GetAncestor(window, GA_ROOT) && badge::hovered(window)) {
    const auto previous = SetCursor(hand);
    if (!handActive || previous != hand) previousCursor = previous;
    handActive = true;
    return true;
  }
  if (handActive && GetCursor() == hand) SetCursor(previousCursor);
  handActive = false;
  return false;
}

LRESULT CALLBACK report_input(HWND window, UINT message, WPARAM wParam, LPARAM lParam,
                              UINT_PTR id, DWORD_PTR) {
  if (message == WM_NCDESTROY) {
    RemoveWindowSubclass(window, report_input, id);
    inputWindow = nullptr;
    badgePressed = false;
    handActive = false;
    if (gameIcon) DestroyIcon(gameIcon);
    if (smallGameIcon) DestroyIcon(smallGameIcon);
    gameIcon = smallGameIcon = nullptr;
  } else if (message == WM_SETCURSOR && LOWORD(lParam) == HTCLIENT && update_badge_cursor(window)) {
    return TRUE;
  } else if (message == WM_MOUSEMOVE) {
    const auto result = DefSubclassProc(window, message, wParam, lParam);
    update_badge_cursor(window);
    return result;
  } else if (message == WM_CAPTURECHANGED) {
    badgePressed = false;
  } else if (message == WM_LBUTTONDOWN || message == WM_LBUTTONDBLCLK || message == WM_LBUTTONUP) {
    RECT client{};
    GetClientRect(window, &client);
    const auto rect = badge::bounds(client.right, client.bottom);
    const bool inside = PtInRect(&rect, POINT{GET_X_LPARAM(lParam), GET_Y_LPARAM(lParam)}) != FALSE;
    if (message == WM_LBUTTONUP && badgePressed) {
      badgePressed = false;
      if (GetCapture() == window) ReleaseCapture();
      if (inside) {
        try {
          badge::open_report(badge::game_directory(), L"--live " + std::to_wstring(GetCurrentProcessId()),
                             GetAncestor(window, GA_ROOT));
        } catch (...) {
          // A report failure must never leave the game's window procedure.
        }
      }
      return 0;
    }
    if (message != WM_LBUTTONUP && inside) {
      badgePressed = true;
      SetCapture(window);
      return 0;
    }
  }
  return DefSubclassProc(window, message, wParam, lParam);
}

constexpr const char* vertexSource = R"glsl(
#version 330 core
out vec2 uv;
void main() {
    const vec2 p[3] = vec2[3](vec2(-1,-1), vec2(3,-1), vec2(-1,3));
    gl_Position = vec4(p[gl_VertexID],0,1);
    uv = p[gl_VertexID] * 0.5 + 0.5;
}
)glsl";
constexpr const char* fragmentSource = R"glsl(
#version 330 core
in vec2 uv;
out vec4 color;
uniform sampler2D badgeTexture;
void main() { color = vec4(texture(badgeTexture, vec2(uv.x, 1.0-uv.y)).rgb, 1.0); }
)glsl";

unsigned compile(const OpenGLFunctions& gl, unsigned type, const char* source) noexcept {
  const auto shader = gl.glCreateShader(type);
  if (!shader) return 0;
  gl.glShaderSource(shader, 1, &source, nullptr);
  gl.glCompileShader(shader);
  int ok{};
  gl.glGetShaderiv(shader, compileStatus, &ok);
  if (ok) return shader;
  gl.glDeleteShader(shader);
  return 0;
}

bool upload_image(const OpenGLFunctions& gl) noexcept {
  constexpr auto width = badge::artWidth * 2;
  constexpr auto height = badge::artHeight * 2;
  const auto memory = CreateCompatibleDC(nullptr);
  if (!memory) return false;
  BITMAPINFO info{};
  info.bmiHeader.biSize = sizeof(info.bmiHeader);
  info.bmiHeader.biWidth = width;
  info.bmiHeader.biHeight = -height;
  info.bmiHeader.biPlanes = 1;
  info.bmiHeader.biBitCount = 32;
  info.bmiHeader.biCompression = BI_RGB;
  void* pixels{};
  const auto bitmap = CreateDIBSection(memory, &info, DIB_RGB_COLORS, &pixels, nullptr, 0);
  if (!bitmap || !pixels) {
    if (bitmap) DeleteObject(bitmap);
    DeleteDC(memory);
    return false;
  }
  const auto previous = SelectObject(memory, bitmap);
  badge::paint(memory, RECT{0, 0, width, height});
  GdiFlush();

  using BindBuffer = void(APIENTRY*)(unsigned, unsigned);
  const auto bindBuffer = reinterpret_cast<BindBuffer>(wglGetProcAddress("glBindBuffer"));
  int unpackBuffer{};
  if (bindBuffer) {
    gl.glGetIntegerv(PIXEL_UNPACK_BUFFER_BINDING, &unpackBuffer);
    bindBuffer(pixelUnpackBuffer, 0);
  }
  constexpr std::array settings{UNPACK_ALIGNMENT, UNPACK_ROW_LENGTH, UNPACK_SKIP_PIXELS, UNPACK_SKIP_ROWS};
  std::array<int, settings.size()> saved{};
  for (std::size_t i = 0; i < saved.size(); ++i) {
    gl.glGetIntegerv(settings[i], &saved[i]);
    gl.glPixelStorei(settings[i], i == 0 ? 4 : 0);
  }
  gl.glGenTextures(1, &resources.texture);
  gl.glBindTexture(TEXTURE_2D, resources.texture);
  gl.glTexParameteri(TEXTURE_2D, TEXTURE_MIN_FILTER, GL_LINEAR);
  gl.glTexParameteri(TEXTURE_2D, TEXTURE_MAG_FILTER, GL_LINEAR);
  gl.glTexParameteri(TEXTURE_2D, TEXTURE_WRAP_S, CLAMP_TO_EDGE);
  gl.glTexParameteri(TEXTURE_2D, TEXTURE_WRAP_T, CLAMP_TO_EDGE);
  gl.glTexImage2D(TEXTURE_2D, 0, RGBA8, width, height, 0, BGRA, UNSIGNED_BYTE, pixels);
  for (std::size_t i = 0; i < saved.size(); ++i) gl.glPixelStorei(settings[i], saved[i]);
  if (bindBuffer) bindBuffer(pixelUnpackBuffer, static_cast<unsigned>(unpackBuffer));
  SelectObject(memory, previous);
  DeleteObject(bitmap);
  DeleteDC(memory);
  return resources.texture != 0;
}

void release_image(const OpenGLFunctions& gl) noexcept {
  if (resources.texture) gl.glDeleteTextures(1, &resources.texture);
  if (resources.vao) gl.glDeleteVertexArrays(1, &resources.vao);
  if (resources.program) gl.glDeleteProgram(resources.program);
  resources.texture = resources.vao = resources.program = 0;
}

bool prepare(const OpenGLFunctions& gl) noexcept {
  if (resources.attempted) return resources.program != 0;
  resources.attempted = true;
  const auto vs = compile(gl, vertexShader, vertexSource);
  const auto fs = compile(gl, fragmentShader, fragmentSource);
  if (vs && fs) {
    resources.program = gl.glCreateProgram();
    if (resources.program) {
      gl.glAttachShader(resources.program, vs);
      gl.glAttachShader(resources.program, fs);
      gl.glLinkProgram(resources.program);
    }
  }
  if (vs) gl.glDeleteShader(vs);
  if (fs) gl.glDeleteShader(fs);
  int linked{};
  if (resources.program) gl.glGetProgramiv(resources.program, linkStatus, &linked);
  if (linked) gl.glGenVertexArrays(1, &resources.vao);
  if (linked && resources.vao && upload_image(gl)) return true;
  release_image(gl);
  return false;
}

struct State {
  int framebuffer{}, viewport[4]{}, program{}, vao{}, texture{}, active{};
  GLboolean color[4]{};
  std::array<bool, capabilities.size()> enabled{};

  explicit State(const OpenGLFunctions& gl) noexcept {
    gl.glGetIntegerv(FRAMEBUFFER_BINDING, &framebuffer);
    gl.glGetIntegerv(VIEWPORT, viewport);
    gl.glGetIntegerv(CURRENT_PROGRAM, &program);
    gl.glGetIntegerv(VERTEX_ARRAY_BINDING, &vao);
    gl.glGetIntegerv(ACTIVE_TEXTURE, &active);
    gl.glActiveTexture(TEXTURE0);
    gl.glGetIntegerv(TEXTURE_BINDING_2D, &texture);
    glGetBooleanv(GL_COLOR_WRITEMASK, color);
    for (std::size_t i = 0; i < enabled.size(); ++i) enabled[i] = gl.glIsEnabled(capabilities[i]) != 0;
  }
  void restore(const OpenGLFunctions& gl) const noexcept {
    gl.glBindFramebuffer(drawFramebuffer, static_cast<unsigned>(framebuffer));
    gl.glViewport(viewport[0], viewport[1], viewport[2], viewport[3]);
    gl.glUseProgram(static_cast<unsigned>(program));
    gl.glBindVertexArray(static_cast<unsigned>(vao));
    gl.glBindTexture(TEXTURE_2D, static_cast<unsigned>(texture));
    gl.glActiveTexture(static_cast<unsigned>(active));
    glColorMask(color[0], color[1], color[2], color[3]);
    for (std::size_t i = 0; i < enabled.size(); ++i) {
      if (enabled[i]) gl.glEnable(capabilities[i]); else gl.glDisable(capabilities[i]);
    }
  }
};

bool installed() {
  const auto game = badge::game_directory();
  return !game.empty() && std::filesystem::is_regular_file(game / L"BG2HD-BetaReport.exe");
}
} // namespace

void before_present(HDC dc) noexcept {
  try {
    static const bool enabled = installed();
    if (!enabled) return;
    const auto context = wglGetCurrentContext();
    const auto window = dc ? WindowFromDC(dc) : nullptr;
    RECT client{};
    if (!context || !window || !GetClientRect(window, &client) || client.right < 320 || client.bottom < 180) return;
    auto& gl = get_gl_functions();
    if ((!gl.valid && !gl.initialize()) || !gl.shaderObjectsAvailable || !gl.shaderIntrospectionAvailable ||
        !gl.textureUploadAvailable || !gl.glGenVertexArrays || !gl.glDeleteVertexArrays ||
        !gl.glBindVertexArray || !gl.glUseProgram || !gl.glBindFramebuffer || !gl.glDrawArrays ||
        !gl.glActiveTexture || !gl.glViewport || !gl.glIsEnabled || !gl.glEnable || !gl.glDisable) return;

    if (resources.context != context) {
      resources = {};
      resources.context = context;
    }
    const State state(gl);
    if (prepare(gl)) {
      const auto rect = badge::bounds(client.right, client.bottom);
      gl.glBindFramebuffer(drawFramebuffer, 0);
      gl.glViewport(rect.left, client.bottom - rect.bottom, rect.right - rect.left, rect.bottom - rect.top);
      for (const auto cap : capabilities) gl.glDisable(cap);
      glColorMask(GL_TRUE, GL_TRUE, GL_TRUE, GL_TRUE);
      gl.glUseProgram(resources.program);
      gl.glBindVertexArray(resources.vao);
      gl.glBindTexture(TEXTURE_2D, resources.texture);
      gl.glDrawArrays(TRIANGLES, 0, 3);
      state.restore(gl);
      if (GetWindowThreadProcessId(window, nullptr) == GetCurrentThreadId()) {
        if (!inputWindow && SetWindowSubclass(window, report_input, subclassId, 0)) {
          inputWindow = window;
          set_game_window_icon(window);
        }
        if (inputWindow == window) update_badge_cursor(window);
      }
      if (!drawn) {
        drawn = true;
        LOG_INFO("BG2 HD beta badge rendered before frame presentation; input attached={}", inputWindow == window);
      }
    } else {
      state.restore(gl);
    }
  } catch (...) {
    // Keep frame presentation available if beta UI initialization fails.
  }
}

void shutdown() noexcept {
  if (inputWindow && GetWindowThreadProcessId(inputWindow, nullptr) == GetCurrentThreadId())
    RemoveWindowSubclass(inputWindow, report_input, subclassId);
  inputWindow = nullptr;
  if (resources.context && resources.context == wglGetCurrentContext())
    release_image(get_gl_functions());
  resources = {};
  drawn = false;
}
} // namespace iee::beta_overlay
