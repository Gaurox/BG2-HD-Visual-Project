#include <windows.h>
#include <dwmapi.h>
#include <objidl.h>
#include <gdiplus.h>
#include <shellapi.h>
#include <shlobj.h>

#include "startup_splash_resources.h"

#include <algorithm>
#include <array>
#include <cstdio>
#include <filesystem>
#include <limits>
#include <memory>
#include <optional>
#include <string>
#include <string_view>
#include <type_traits>
#include <vector>

namespace {

constexpr wchar_t splashClass[] = L"BG2HDStartupSplash";
constexpr wchar_t splashTitle[] = L"BG2 HD Visual Project";

struct CloseHandleDeleter {
    void operator()(HANDLE handle) const { if (handle) CloseHandle(handle); }
};
using Handle = std::unique_ptr<void, CloseHandleDeleter>;

struct ArgumentsDeleter {
    void operator()(wchar_t** argv) const { LocalFree(argv); }
};

Handle startInfinityLoader(const std::filesystem::path& game, const std::filesystem::path& executable) {
    // EEex attaches to InfinityLoader's console during initialization, so the
    // loader gets a real console, created hidden. No redirected handles, no
    // inherited handle list (Defender ML signal, 2026-12-14): the loader writes
    // its own log through InfinityLoader.ini LogFile=InfinityLoader-startup.log.
    STARTUPINFOW startup{};
    startup.cb = sizeof(startup);
    startup.dwFlags = STARTF_USESHOWWINDOW;
    startup.wShowWindow = SW_HIDE;
    PROCESS_INFORMATION process{};
    if (!CreateProcessW(executable.c_str(), nullptr, nullptr, nullptr, FALSE, CREATE_NEW_CONSOLE, nullptr,
                        game.c_str(), &startup, &process)) {
        return {};
    }
    CloseHandle(process.hThread);
    return Handle(process.hProcess);
}

struct GameWindow {
    const std::filesystem::path& executable;
    DWORD loaderPid{};
    HWND found{};
};

BOOL CALLBACK findGameWindow(HWND window, LPARAM parameter) {
    auto& lookup = *reinterpret_cast<GameWindow*>(parameter);
    if (!IsWindowVisible(window) || IsIconic(window)) return TRUE;
    wchar_t windowClass[32]{};
    GetClassNameW(window, windowClass, ARRAYSIZE(windowClass));
    const bool gameWindow = wcscmp(windowClass, L"SDL_app") == 0;
    const bool startupDialog = lookup.loaderPid && wcscmp(windowClass, L"#32770") == 0;
    if (!gameWindow && !startupDialog) return TRUE;
    DWORD cloaked{};
    if (SUCCEEDED(DwmGetWindowAttribute(window, DWMWA_CLOAKED, &cloaked, sizeof(cloaked))) && cloaked) {
        return TRUE;
    }

    DWORD pid{};
    GetWindowThreadProcessId(window, &pid);
    if (startupDialog && pid == lookup.loaderPid) {
        lookup.found = window;
        return FALSE;
    }
    const Handle process(OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, pid));
    wchar_t path[32768];
    DWORD length = ARRAYSIZE(path);
    if (!process || !QueryFullProcessImageNameW(process.get(), 0, path, &length)) return TRUE;
    if (_wcsicmp(path, lookup.executable.c_str()) != 0) return TRUE;
    lookup.found = window;
    return FALSE;
}

HWND gameWindow(const std::filesystem::path& executable, DWORD loaderPid = 0) {
    GameWindow lookup{executable, loaderPid};
    EnumWindows(findGameWindow, reinterpret_cast<LPARAM>(&lookup));
    return lookup.found;
}

struct SplashContent {
    Gdiplus::Image& image;
};

LRESULT CALLBACK paintSplash(HWND window, UINT message, WPARAM wParam, LPARAM lParam) {
    if (message == WM_NCCREATE) {
        const auto* params = reinterpret_cast<CREATESTRUCTW*>(lParam);
        SetWindowLongPtrW(window, GWLP_USERDATA, reinterpret_cast<LONG_PTR>(params->lpCreateParams));
    }
    const auto content = reinterpret_cast<const SplashContent*>(GetWindowLongPtrW(window, GWLP_USERDATA));
    if (message == WM_PAINT && content) {
        PAINTSTRUCT paint{};
        const auto dc = BeginPaint(window, &paint);
        RECT area{};
        GetClientRect(window, &area);
        {
            Gdiplus::Graphics graphics(dc);
            graphics.SetInterpolationMode(Gdiplus::InterpolationModeHighQualityBicubic);
            graphics.DrawImage(&content->image, 0, 0, area.right, area.bottom);
        }
        EndPaint(window, &paint);
        return 0;
    }
    return DefWindowProcW(window, message, wParam, lParam);
}

// Reads SetPrivateProfileString('Window','x','123') and its y, w, h siblings.
std::optional<RECT> readGameWindowBounds(const std::string& profile) {
    std::array<std::optional<LONG>, 4> values;
    for (size_t start = 0; start < profile.size();) {
        const auto end = std::min(profile.find('\n', start), profile.size());
        const auto line = profile.substr(start, end - start);
        start = end + 1;
        char key{};
        long number{};
        if (sscanf_s(line.c_str(), " SetPrivateProfileString ( %*1['\"]Window%*1['\"] , %*1['\"]%c%*1['\"] , %*1['\"]%ld",
                     &key, 1u, &number) != 2) continue;
        const auto index = std::string_view("xywh").find(key);
        if (index == std::string_view::npos) continue;
        values[index] = number;
    }
    const auto& [x, y, width, height] = values;
    if (!x || !y || !width || !height || *width <= 0 || *height <= 0) return std::nullopt;
    if (*x > std::numeric_limits<LONG>::max() - *width || *y > std::numeric_limits<LONG>::max() - *height) {
        return std::nullopt;
    }
    return RECT{*x, *y, *x + *width, *y + *height};
}

std::string readFile(const std::filesystem::path& path) {
    std::string text;
    FILE* file{};
    if (_wfopen_s(&file, path.c_str(), L"rb") != 0 || !file) return text;
    char buffer[4096];
    while (const auto count = fread(buffer, 1, sizeof(buffer), file)) text.append(buffer, count);
    fclose(file);
    return text;
}

HMONITOR splashMonitor(bool primaryOnly) {
    if (!primaryOnly) {
        // BG2EE stores the last window rectangle in its Documents profile.
        PWSTR documents{};
        std::filesystem::path path;
        if (SUCCEEDED(SHGetKnownFolderPath(FOLDERID_Documents, KF_FLAG_DEFAULT, nullptr, &documents))) {
            path = std::filesystem::path(documents) / L"Baldur's Gate II - Enhanced Edition" / L"Baldur.lua";
        }
        CoTaskMemFree(documents);
        if (const auto bounds = readGameWindowBounds(readFile(path))) {
            return MonitorFromRect(&*bounds, MONITOR_DEFAULTTOPRIMARY);
        }
    }
    return MonitorFromPoint(POINT{}, MONITOR_DEFAULTTOPRIMARY);
}

HWND showSplash(HINSTANCE instance, SplashContent& content, HMONITOR display) {
    MONITORINFO monitor{sizeof(monitor)};
    if (!GetMonitorInfoW(display, &monitor)) return nullptr;
    const auto work = monitor.rcWork;
    const int workWidth = work.right - work.left, workHeight = work.bottom - work.top;
    const double ratio = static_cast<double>(content.image.GetWidth()) / content.image.GetHeight();
    const int width = static_cast<int>(std::min({workWidth * .56, workHeight * .60 * ratio, 1920.0}));
    const int height = static_cast<int>(width / ratio);

    WNDCLASSW cls{};
    cls.lpfnWndProc = paintSplash;
    cls.hInstance = instance;
    cls.hIcon = LoadIconW(instance, MAKEINTRESOURCEW(IDI_BG2HD));
    cls.hCursor = LoadCursorW(nullptr, IDC_ARROW);
    cls.lpszClassName = splashClass;
    if (!RegisterClassW(&cls)) return nullptr;
    const auto window = CreateWindowExW(WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE | WS_EX_TOPMOST, splashClass, splashTitle,
                                       WS_POPUP, work.left + (workWidth - width) / 2,
                                       work.top + (workHeight - height) / 2, width, height,
                                       nullptr, nullptr, instance, &content);
    if (window) {
        ShowWindow(window, SW_SHOWNOACTIVATE);
        UpdateWindow(window);
    }
    return window;
}

DWORD waitForHandoff(HANDLE loader, HWND splash, const std::filesystem::path& executable) {
    const auto deadline = GetTickCount64() + 30000;
    const auto loaderPid = GetProcessId(loader);
    while (GetTickCount64() < deadline) {
        if (gameWindow(executable, loaderPid)) return ERROR_SUCCESS;
        const auto wait = MsgWaitForMultipleObjectsEx(1, &loader, 40, QS_ALLINPUT, MWMO_INPUTAVAILABLE);
        if (wait == WAIT_OBJECT_0) {
            DWORD exitCode{};
            return GetExitCodeProcess(loader, &exitCode) ? exitCode : GetLastError();
        }
        if (wait == WAIT_FAILED) return GetLastError();
        MSG message{};
        while (PeekMessageW(&message, nullptr, 0, 0, PM_REMOVE)) {
            if (message.message == WM_QUIT) return ERROR_SUCCESS;
            DispatchMessageW(&message);
        }
        if (splash && !IsWindow(splash)) return ERROR_SUCCESS;
    }
    return ERROR_SUCCESS;
}

int reportFailure(DWORD code, const std::filesystem::path& log) {
    const bool french = PRIMARYLANGID(GetUserDefaultUILanguage()) == LANG_FRENCH;
    const auto message = (french ? L"InfinityLoader a rencontré une erreur (" : L"InfinityLoader encountered an error (") +
                         std::to_wstring(code) + (french ? L").\n\nJournal : " : L").\n\nLog: ") + log.wstring();
    MessageBoxW(nullptr, message.c_str(), splashTitle, MB_OK | MB_ICONERROR);
    return 1;
}

} // namespace

int WINAPI wWinMain(HINSTANCE instance, HINSTANCE, PWSTR, int) {
    wchar_t modulePath[32768];
    const auto length = GetModuleFileNameW(nullptr, modulePath, ARRAYSIZE(modulePath));
    if (!length || length == ARRAYSIZE(modulePath)) return 1;
    const std::filesystem::path module(modulePath);
    const auto filename = module.filename();
    const bool replacesLoader = _wcsicmp(filename.c_str(), L"InfinityLoader.exe") == 0;
    const bool installed = _wcsicmp(filename.c_str(), L"Baldur.exe") == 0 || replacesLoader;

    int count{};
    const std::unique_ptr<wchar_t*, ArgumentsDeleter> argv(CommandLineToArgvW(GetCommandLineW(), &count));
    const bool primaryOnly = !installed && argv && count == 4 && wcscmp(argv.get()[3], L"--primary") == 0;
    if (!installed && (!argv || (count != 3 && !primaryOnly))) {
        MessageBoxW(nullptr, L"BG2HD-Splash.exe <dossier du jeu> <bannière PNG> [--primary]", splashTitle,
                    MB_OK | MB_ICONINFORMATION);
        return 1;
    }
    const auto game = installed ? module.parent_path() : std::filesystem::path(argv.get()[1]).lexically_normal();
    const auto banner = installed ? game / L"BG2HD-Startup.png" : std::filesystem::path(argv.get()[2]);
    const auto executable = game / L"BaldurReal.exe";
    const auto consoleLoader = game / L"InfinityLoader-Console.exe";
    std::error_code fileError;
    const auto loaderPath = replacesLoader || (!installed && std::filesystem::is_regular_file(consoleLoader, fileError))
                                ? consoleLoader : game / L"InfinityLoader.exe";
    const auto log = module.parent_path() / L"InfinityLoader-startup.log";
    if (gameWindow(executable)) return 0;

    const auto loader = startInfinityLoader(game, loaderPath);
    if (!loader) {
        const auto error = GetLastError();
        return reportFailure(error, log);
    }

    Gdiplus::GdiplusStartupInput input;
    ULONG_PTR token{};
    HWND splash{};
    DWORD result{};
    if (Gdiplus::GdiplusStartup(&token, &input, nullptr) == Gdiplus::Ok) {
        {
            Gdiplus::Image image(banner.c_str());
            SplashContent content{image};
            if (image.GetLastStatus() == Gdiplus::Ok && image.GetWidth() && image.GetHeight() &&
                !gameWindow(executable, GetProcessId(loader.get()))) {
                splash = showSplash(instance, content, splashMonitor(primaryOnly));
            }
            result = waitForHandoff(loader.get(), splash, executable);
            if (splash && IsWindow(splash)) DestroyWindow(splash);
        }
        Gdiplus::GdiplusShutdown(token);
    } else {
        result = waitForHandoff(loader.get(), nullptr, executable);
    }
    if (result != ERROR_SUCCESS) return reportFailure(result, log);
    // Keep Steam's normal entry point running until InfinityLoader and the game exit.
    // Icons and taskbar identity are set by the renderer DLL inside the game process.
    if (installed) {
        if (WaitForSingleObject(loader.get(), INFINITE) == WAIT_FAILED) return reportFailure(GetLastError(), log);
        DWORD status{};
        if (!GetExitCodeProcess(loader.get(), &status)) return reportFailure(GetLastError(), log);
        return static_cast<int>(status);
    }
    return 0;
}
