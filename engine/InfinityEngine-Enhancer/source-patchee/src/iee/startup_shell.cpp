#include "iee/startup_shell.h"

#include <windows.h>
#include <objidl.h>
#include <gdiplus.h>
#include <propsys.h>
#include <shellapi.h>
#include <shlobj.h>
#include <tlhelp32.h>
#include <windowsx.h>

#include <algorithm>
#include <array>
#include <charconv>
#include <filesystem>
#include <fstream>
#include <limits>
#include <memory>
#include <optional>
#include <regex>
#include <string>
#include <string_view>

#include "../../../../beta_badge_win32.h"
#include "iee/core/logger.h"

// Ported from engine/InfinityLoader/startup-splash/startup_splash.cpp. The
// shim ran before the loader; this code runs inside BaldurReal.exe once the
// renderer initializes (about 3 s after Steam starts Baldur.exe), so the
// loader console can be visible briefly before it is hidden.
namespace iee::startup_shell {
namespace {
namespace badge = bg2hd::beta_badge;

constexpr wchar_t kBannerClass[] = L"BG2HDStartupBanner";
constexpr wchar_t kBannerTitle[] = L"BG2 HD Visual Project";
constexpr wchar_t kInstanceMutex[] = L"Local\\BG2HD.Game.Instance";
constexpr wchar_t kGameWindowClass[] = L"SDL_app";
constexpr wchar_t kGameTitle[] = L"Baldur's Gate II: Enhanced Edition";
constexpr ULONGLONG kBannerTimeoutMs = 60000;
constexpr ULONGLONG kConsoleWatchMs = 20000;
// After startup the console is rechecked for the whole session: a later
// console tab can re-show a shared Windows Terminal window, and closing that
// window would send CTRL_CLOSE to the game.
constexpr DWORD kSessionConsolePollMs = 500;

// Shell property keys (propkey.h) spelled out to avoid a propsys/uuid link.
constexpr GUID kAppUserModelFormat = {0x9F4C2855, 0x9F79, 0x4B39,
                                      {0xA8, 0xD0, 0xE1, 0xD4, 0x2D, 0xE1, 0xD5, 0xF3}};
constexpr PROPERTYKEY kRelaunchCommand{kAppUserModelFormat, 2};
constexpr PROPERTYKEY kRelaunchIcon{kAppUserModelFormat, 3};
constexpr PROPERTYKEY kRelaunchName{kAppUserModelFormat, 4};
constexpr PROPERTYKEY kAppUserModelId{kAppUserModelFormat, 5};

HANDLE g_instanceMutex{};

std::wstring class_name(HWND window) {
  wchar_t name[64]{};
  GetClassNameW(window, name, ARRAYSIZE(name));
  return name;
}

std::wstring window_title(HWND window) {
  wchar_t title[1024]{};
  GetWindowTextW(window, title, ARRAYSIZE(title));
  return title;
}

DWORD window_pid(HWND window) {
  DWORD pid{};
  GetWindowThreadProcessId(window, &pid);
  return pid;
}

DWORD parent_pid(DWORD self = GetCurrentProcessId()) {
  const HANDLE snapshot = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
  if (snapshot == INVALID_HANDLE_VALUE) return 0;
  PROCESSENTRY32W entry{sizeof(entry)};
  DWORD parent = 0;
  for (BOOL ok = Process32FirstW(snapshot, &entry); ok; ok = Process32NextW(snapshot, &entry)) {
    if (entry.th32ProcessID == self) {
      parent = entry.th32ParentProcessID;
      break;
    }
  }
  CloseHandle(snapshot);
  return parent;
}

std::wstring process_image(DWORD pid) {
  const HANDLE process = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, pid);
  if (!process) return {};
  wchar_t path[32768]{};
  DWORD length = ARRAYSIZE(path);
  std::wstring result;
  if (QueryFullProcessImageNameW(process, 0, path, &length)) result.assign(path, length);
  CloseHandle(process);
  return result;
}

std::filesystem::path executable_path() {
  wchar_t path[32768]{};
  const auto length = GetModuleFileNameW(nullptr, path, ARRAYSIZE(path));
  if (!length || length >= ARRAYSIZE(path)) return {};
  return std::filesystem::path(std::wstring(path, length));
}

// Visible top-level game window of this process, or of another BaldurReal.exe.
struct WindowLookup {
  DWORD pid{};
  bool otherProcess{};
  std::wstring executable;
  HWND found{};
};

BOOL CALLBACK find_game_window(HWND window, LPARAM parameter) {
  auto& lookup = *reinterpret_cast<WindowLookup*>(parameter);
  if (!IsWindowVisible(window) || class_name(window) != kGameWindowClass) return TRUE;
  const auto pid = window_pid(window);
  if (lookup.otherProcess) {
    if (pid == lookup.pid) return TRUE;
    if (_wcsicmp(process_image(pid).c_str(), lookup.executable.c_str()) != 0) return TRUE;
  } else if (pid != lookup.pid) {
    return TRUE;
  }
  lookup.found = window;
  return FALSE;
}

HWND game_window(bool otherProcess = false) {
  WindowLookup lookup{GetCurrentProcessId(), otherProcess, executable_path().wstring()};
  EnumWindows(find_game_window, reinterpret_cast<LPARAM>(&lookup));
  return lookup.found;
}

// --- Console -----------------------------------------------------------------

struct ConsoleLookup {
  DWORD self{};
  DWORD parent{};
  std::wstring parentImage;
  int hidden{};
};

bool hide(HWND window, const char* what) {
  if (!window || !IsWindowVisible(window)) return false;
  ShowWindow(window, SW_HIDE);
  LOG_INFO("Startup shell: hid loader console ({})", what);
  return true;
}

BOOL CALLBACK hide_console_window(HWND window, LPARAM parameter) {
  auto& lookup = *reinterpret_cast<ConsoleLookup*>(parameter);
  const auto cls = class_name(window);
  const auto pid = window_pid(window);
  const bool ours = pid == lookup.self || (lookup.parent && pid == lookup.parent);
  if (!ours) return TRUE;
  if (cls == L"ConsoleWindowClass") {
    if (hide(window, "conhost")) ++lookup.hidden;
  } else if (cls == L"PseudoConsoleWindow") {
    // Windows Terminal: the pseudo window ignores SW_HIDE, its owner is the
    // terminal window. Only hide a terminal whose active tab is the loader.
    const HWND owner = GetAncestor(window, GA_ROOTOWNER);
    if (owner && owner != window && class_name(owner) == L"CASCADIA_HOSTING_WINDOW_CLASS" &&
        !lookup.parentImage.empty() && _wcsicmp(window_title(owner).c_str(), lookup.parentImage.c_str()) == 0) {
      if (hide(owner, "terminal")) ++lookup.hidden;
    }
  }
  return TRUE;
}

int hide_loader_console(DWORD parent, const std::wstring& parentImage) {
  ConsoleLookup lookup{GetCurrentProcessId(), parent, parentImage};
  if (const HWND own = GetConsoleWindow(); own && class_name(own) == L"ConsoleWindowClass") {
    if (hide(own, "conhost")) ++lookup.hidden;
  }
  EnumWindows(hide_console_window, reinterpret_cast<LPARAM>(&lookup));
  return lookup.hidden;
}

// --- Banner ------------------------------------------------------------------

struct Banner {
  std::unique_ptr<Gdiplus::Image> image;
  std::filesystem::path game;
  bool beta{};
};

LRESULT CALLBACK banner_proc(HWND window, UINT message, WPARAM wParam, LPARAM lParam) {
  if (message == WM_NCCREATE) {
    const auto* create = reinterpret_cast<CREATESTRUCTW*>(lParam);
    SetWindowLongPtrW(window, GWLP_USERDATA, reinterpret_cast<LONG_PTR>(create->lpCreateParams));
  }
  const auto* banner = reinterpret_cast<const Banner*>(GetWindowLongPtrW(window, GWLP_USERDATA));
  if (message == WM_SETCURSOR && LOWORD(lParam) == HTCLIENT && banner && banner->beta &&
      badge::hovered(window)) {
    SetCursor(LoadCursorW(nullptr, MAKEINTRESOURCEW(32649)));
    return TRUE;
  }
  if (message == WM_LBUTTONUP && banner && banner->beta) {
    RECT area{};
    GetClientRect(window, &area);
    const auto box = badge::bounds(area.right, area.bottom);
    if (PtInRect(&box, POINT{GET_X_LPARAM(lParam), GET_Y_LPARAM(lParam)})) {
      badge::open_report(banner->game, L"--startup");
      return 0;
    }
  }
  if (message == WM_PAINT && banner) {
    PAINTSTRUCT paint{};
    const auto dc = BeginPaint(window, &paint);
    RECT area{};
    GetClientRect(window, &area);
    {
      Gdiplus::Graphics graphics(dc);
      graphics.SetInterpolationMode(Gdiplus::InterpolationModeHighQualityBicubic);
      graphics.DrawImage(banner->image.get(), 0, 0, area.right, area.bottom);
    }
    if (banner->beta) badge::paint(dc, badge::bounds(area.right, area.bottom));
    EndPaint(window, &paint);
    return 0;
  }
  return DefWindowProcW(window, message, wParam, lParam);
}

std::optional<RECT> saved_window_bounds(std::istream& profile) {
  constexpr std::string_view keys = "xywh";
  std::array<std::optional<LONG>, keys.size()> values;
  const std::regex setting(
      R"(^\s*SetPrivateProfileString\s*\(\s*['"]Window['"]\s*,\s*['"]([xywh])['"]\s*,\s*['"](-?[0-9]+)['"]\s*\))");
  for (std::string line; std::getline(profile, line);) {
    std::smatch entry;
    if (!std::regex_search(line, entry, setting)) continue;
    const auto value = entry[2].str();
    LONG number{};
    if (std::from_chars(value.data(), value.data() + value.size(), number).ec == std::errc{}) {
      values[keys.find(*entry[1].first)] = number;
    }
  }
  const auto& [x, y, width, height] = values;
  if (!x || !y || !width || !height || *width <= 0 || *height <= 0) return std::nullopt;
  if (*x > (std::numeric_limits<LONG>::max)() - *width || *y > (std::numeric_limits<LONG>::max)() - *height) {
    return std::nullopt;
  }
  return RECT{*x, *y, *x + *width, *y + *height};
}

HMONITOR banner_monitor() {
  // BG2EE stores the last window rectangle in its Documents profile.
  wchar_t documents[MAX_PATH]{};
  if (SUCCEEDED(SHGetFolderPathW(nullptr, CSIDL_PERSONAL, nullptr, SHGFP_TYPE_CURRENT, documents))) {
    std::ifstream profile(std::filesystem::path(documents) / L"Baldur's Gate II - Enhanced Edition" / L"Baldur.lua");
    if (const auto bounds = saved_window_bounds(profile)) return MonitorFromRect(&*bounds, MONITOR_DEFAULTTOPRIMARY);
  }
  return MonitorFromPoint(POINT{}, MONITOR_DEFAULTTOPRIMARY);
}

HINSTANCE this_module() {
  HMODULE module{};
  GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS | GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
                     reinterpret_cast<LPCWSTR>(&banner_proc), &module);
  return module;
}

HWND show_banner(Banner& banner) {
  MONITORINFO monitor{sizeof(monitor)};
  if (!GetMonitorInfoW(banner_monitor(), &monitor)) return nullptr;
  const auto work = monitor.rcWork;
  const int workWidth = work.right - work.left, workHeight = work.bottom - work.top;
  const double ratio = static_cast<double>(banner.image->GetWidth()) / banner.image->GetHeight();
  const int width = static_cast<int>((std::min)({workWidth * .56, workHeight * .60 * ratio, 1920.0}));
  const int height = static_cast<int>(width / ratio);

  WNDCLASSW cls{};
  cls.lpfnWndProc = banner_proc;
  cls.hInstance = this_module();
  cls.hCursor = LoadCursorW(nullptr, MAKEINTRESOURCEW(32512));
  cls.lpszClassName = kBannerClass;
  if (!RegisterClassW(&cls) && GetLastError() != ERROR_CLASS_ALREADY_EXISTS) return nullptr;
  const HWND window = CreateWindowExW(WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE | WS_EX_TOPMOST, kBannerClass, kBannerTitle,
                                      WS_POPUP, work.left + (workWidth - width) / 2,
                                      work.top + (workHeight - height) / 2, width, height, nullptr, nullptr,
                                      cls.hInstance, &banner);
  if (window) {
    ShowWindow(window, SW_SHOWNOACTIVATE);
    UpdateWindow(window);
  }
  return window;
}

// --- Game window -------------------------------------------------------------

void decorate_game_window(HWND window, const std::filesystem::path& game) {
  const auto official = executable_path();
  HICON largeIcon{}, smallIcon{};
  ExtractIconExW(official.c_str(), 0, &largeIcon, &smallIcon, 1);
  // The window keeps these handles for its lifetime; they are never destroyed.
  if (largeIcon) SendMessageTimeoutW(window, WM_SETICON, ICON_BIG, reinterpret_cast<LPARAM>(largeIcon), SMTO_ABORTIFHUNG, 500, nullptr);
  if (smallIcon) SendMessageTimeoutW(window, WM_SETICON, ICON_SMALL, reinterpret_cast<LPARAM>(smallIcon), SMTO_ABORTIFHUNG, 500, nullptr);

  const auto icon = official.wstring() + L",0";
  const auto apartment = CoInitializeEx(nullptr, COINIT_APARTMENTTHREADED);
  if (FAILED(apartment) && apartment != RPC_E_CHANGED_MODE) return;
  IPropertyStore* properties{};
  bool committed = false;
  if (SUCCEEDED(SHGetPropertyStoreForWindow(window, IID_PPV_ARGS(&properties)))) {
    const auto set = [properties](const PROPERTYKEY& key, const wchar_t* text) {
      PROPVARIANT value{};
      value.vt = VT_LPWSTR;
      value.pwszVal = const_cast<PWSTR>(text);
      return SUCCEEDED(properties->SetValue(key, value));
    };
    // Set the ID last so Explorer sees the relaunch metadata when it groups the window.
    if (set(kRelaunchIcon, icon.c_str()) && set(kRelaunchName, kGameTitle) &&
        set(kRelaunchCommand, L"steam://rungameid/257350")) {
      set(kAppUserModelId, L"BG2HD.BaldursGateIIEnhancedEdition");
      committed = SUCCEEDED(properties->Commit());
    }
    properties->Release();
  }
  if (SUCCEEDED(apartment)) CoUninitialize();
  (void)game;
  LOG_INFO("Startup shell: game window decorated (icons, taskbar identity={})", committed);
}

DWORD WINAPI shell_thread(void* module) {
  try {
    const auto game = executable_path().parent_path();
    const DWORD parent = parent_pid();
    const auto parentImage = parent ? process_image(parent) : std::wstring{};
    // Legacy layout: Baldur.exe = BG2HD-Splash.exe -> InfinityLoader.exe -> game.
    // That shim already owns the banner, console and watcher.
    const auto parentName = std::filesystem::path(parentImage).filename().wstring();
    if (_wcsicmp(parentName.c_str(), L"InfinityLoader.exe") == 0 ||
        _wcsicmp(parentName.c_str(), L"InfinityLoader-Console.exe") == 0) {
      const DWORD grandparent = parent_pid(parent);
      const auto shim = grandparent ? std::filesystem::path(process_image(grandparent)) : std::filesystem::path{};
      if (_wcsicmp(shim.filename().c_str(), L"Baldur.exe") == 0) {
        // Icons and taskbar identity stay here (in-process): the splash no
        // longer decorates another process's window.
        LOG_INFO("Startup shell: BG2HD splash launcher detected; banner, console and watcher left to it");
        const auto started = GetTickCount64();
        while (GetTickCount64() - started < kBannerTimeoutMs) {
          if (const HWND gameWin = game_window()) {
            decorate_game_window(gameWin, game);
            break;
          }
          Sleep(100);
        }
        FreeLibraryAndExitThread(static_cast<HMODULE>(module), 0);
      }
    }
    const bool beta = std::filesystem::is_regular_file(game / L"BG2HD-BetaReport.exe");
    if (beta) {
      const bool watching = badge::open_report(game, L"--watch " + std::to_wstring(GetCurrentProcessId()));
      LOG_INFO("Startup shell: beta crash watcher started={}", watching);
    }

    hide_loader_console(parent, parentImage);

    Gdiplus::GdiplusStartupInput input;
    ULONG_PTR token{};
    const bool gdiplus = Gdiplus::GdiplusStartup(&token, &input, nullptr) == Gdiplus::Ok;
    Banner banner{nullptr, game, beta};
    HWND bannerWindow{};
    if (gdiplus && !game_window()) {
      banner.image = std::make_unique<Gdiplus::Image>((game / L"BG2HD-Startup.png").c_str());
      if (banner.image->GetLastStatus() == Gdiplus::Ok && banner.image->GetWidth() && banner.image->GetHeight()) {
        bannerWindow = show_banner(banner);
      }
    }
    LOG_INFO("Startup shell: banner shown={}", bannerWindow != nullptr);

    const auto started = GetTickCount64();
    HWND gameWin{};
    while (GetTickCount64() - started < (std::max)(kBannerTimeoutMs, kConsoleWatchMs)) {
      const auto elapsed = GetTickCount64() - started;
      if (elapsed < kConsoleWatchMs) hide_loader_console(parent, parentImage);
      if (!gameWin) {
        gameWin = game_window();
        if (gameWin) {
          if (bannerWindow) {
            DestroyWindow(bannerWindow);
            bannerWindow = nullptr;
          }
          decorate_game_window(gameWin, game);
        }
      }
      if (gameWin && elapsed >= kConsoleWatchMs && !bannerWindow) break;
      if (bannerWindow && elapsed >= kBannerTimeoutMs) {
        DestroyWindow(bannerWindow);
        bannerWindow = nullptr;
      }
      MsgWaitForMultipleObjectsEx(0, nullptr, 50, QS_ALLINPUT, MWMO_INPUTAVAILABLE);
      MSG message{};
      while (PeekMessageW(&message, nullptr, 0, 0, PM_REMOVE)) DispatchMessageW(&message);
    }
    if (bannerWindow) DestroyWindow(bannerWindow);
    banner.image.reset();
    if (gdiplus) Gdiplus::GdiplusShutdown(token);
    for (;;) {
      hide_loader_console(parent, parentImage);
      Sleep(kSessionConsolePollMs);
    }
  } catch (...) {
    // Startup cosmetics must never affect the game.
  }
  // The worker holds its own module reference (see start()).
  FreeLibraryAndExitThread(static_cast<HMODULE>(module), 0);
}

} // namespace

bool claim_single_instance() noexcept {
  g_instanceMutex = CreateMutexW(nullptr, FALSE, kInstanceMutex);
  if (!g_instanceMutex || GetLastError() != ERROR_ALREADY_EXISTS) return true;
  const DWORD parent = parent_pid();
  const auto parentImage = parent ? process_image(parent) : std::wstring{};
  hide_loader_console(parent, parentImage);
  if (const HWND other = game_window(true)) {
    if (IsIconic(other)) ShowWindow(other, SW_RESTORE);
    SetForegroundWindow(other);
  }
  // Former shim contract: a second launch does nothing. Ending only the game
  // makes InfinityLoader report a failure, so this launch's own loader goes too
  // (only a loader image from this game folder).
  bool loaderEnded = false;
  const auto loader = std::filesystem::path(parentImage);
  const auto loaderName = loader.filename().wstring();
  if (parent && _wcsicmp(loader.parent_path().c_str(), executable_path().parent_path().c_str()) == 0 &&
      (_wcsicmp(loaderName.c_str(), L"Baldur.exe") == 0 || _wcsicmp(loaderName.c_str(), L"InfinityLoader.exe") == 0)) {
    if (const HANDLE process = OpenProcess(PROCESS_TERMINATE, FALSE, parent)) {
      loaderEnded = TerminateProcess(process, 0) != FALSE;
      CloseHandle(process);
    }
  }
  LOG_WARN("Startup shell: another BG2EE instance is already running; this launch exits (loader ended={})",
           loaderEnded);
  return false;
}

void start() noexcept {
  // Pin the DLL while the worker runs: a FreeLibrary during startup must not
  // unmap code the banner thread is still executing.
  HMODULE module{};
  if (!GetModuleHandleExW(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS, reinterpret_cast<LPCWSTR>(&shell_thread), &module)) {
    return;
  }
  if (HANDLE thread = CreateThread(nullptr, 0, shell_thread, module, 0, nullptr)) {
    CloseHandle(thread);
  } else {
    FreeLibrary(module);
  }
}

} // namespace iee::startup_shell
