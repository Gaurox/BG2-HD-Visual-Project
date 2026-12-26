#include "iee/startup_shell.h"

#include <windows.h>
#include <objidl.h>
#include <propsys.h>
#include <shellapi.h>
#include <shobjidl.h>

#include <filesystem>
#include <string>

#include "iee/core/logger.h"

// The banner and the hidden loader console belong to BG2HD-Splash.exe, which starts the loader.
// This code only keeps one game per session and gives the game window its icons and taskbar identity.
namespace iee::startup_shell {
namespace {
constexpr wchar_t kInstanceMutex[] = L"Local\\BG2HD.Game.Instance";
constexpr wchar_t kGameWindowClass[] = L"SDL_app";
// Marks the decorated window, so that a second launch finds it without inspecting other processes.
constexpr wchar_t kGameWindowMark[] = L"BG2HD.GameWindow";
constexpr wchar_t kGameTitle[] = L"Baldur's Gate II: Enhanced Edition";
constexpr ULONGLONG kWindowWaitMs = 60000;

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

DWORD window_pid(HWND window) {
  DWORD pid{};
  GetWindowThreadProcessId(window, &pid);
  return pid;
}

std::filesystem::path executable_path() {
  wchar_t path[32768]{};
  const auto length = GetModuleFileNameW(nullptr, path, ARRAYSIZE(path));
  if (!length || length >= ARRAYSIZE(path)) return {};
  return std::filesystem::path(std::wstring(path, length));
}

// Visible top-level game window of this process, or the marked one of another instance.
struct WindowLookup {
  DWORD pid{};
  bool otherProcess{};
  HWND found{};
};

BOOL CALLBACK find_game_window(HWND window, LPARAM parameter) {
  auto& lookup = *reinterpret_cast<WindowLookup*>(parameter);
  if (!IsWindowVisible(window) || class_name(window) != kGameWindowClass) return TRUE;
  const bool own = window_pid(window) == lookup.pid;
  if (lookup.otherProcess ? own || !GetPropW(window, kGameWindowMark) : !own) return TRUE;
  lookup.found = window;
  return FALSE;
}

HWND game_window(bool otherProcess = false) {
  WindowLookup lookup{GetCurrentProcessId(), otherProcess};
  EnumWindows(find_game_window, reinterpret_cast<LPARAM>(&lookup));
  return lookup.found;
}

// --- Game window -------------------------------------------------------------

void decorate_game_window(HWND window) {
  SetPropW(window, kGameWindowMark, reinterpret_cast<HANDLE>(1));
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
  LOG_INFO("Startup shell: game window decorated (icons, taskbar identity={})", committed);
}

DWORD WINAPI shell_thread(void* module) {
  try {
    const auto started = GetTickCount64();
    while (GetTickCount64() - started < kWindowWaitMs) {
      if (const HWND window = game_window()) {
        decorate_game_window(window);
        break;
      }
      Sleep(100);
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
  if (const HWND other = game_window(true)) {
    if (IsIconic(other)) ShowWindow(other, SW_RESTORE);
    SetForegroundWindow(other);
  }
  LOG_WARN("Startup shell: another BG2EE instance is already running; this launch exits");
  return false;
}

void start() noexcept {
  // Pin the DLL while the worker runs: a FreeLibrary during startup must not
  // unmap code the worker is still executing.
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
