#include <windows.h>
#include <dwmapi.h>
#include <objidl.h>
#include <gdiplus.h>
#include <propkey.h>
#include <shellapi.h>
#include <shlobj.h>
#include <windowsx.h>

#include "../../beta_badge_win32.h"
#include "startup_splash_resources.h"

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
#include <type_traits>
#include <vector>

namespace {

constexpr wchar_t splashClass[] = L"BG2HDStartupSplash";
constexpr wchar_t splashTitle[] = L"BG2 HD Visual Project";

struct CloseHandleDeleter {
    void operator()(HANDLE handle) const { if (handle) CloseHandle(handle); }
};
using Handle = std::unique_ptr<void, CloseHandleDeleter>;
namespace badge = bg2hd::beta_badge;

struct ArgumentsDeleter {
    void operator()(wchar_t** argv) const { LocalFree(argv); }
};

Handle openFile(const std::filesystem::path& path, DWORD access, DWORD share, DWORD mode) {
    SECURITY_ATTRIBUTES security{sizeof(security), nullptr, TRUE};
    const auto file = CreateFileW(path.c_str(), access, share, &security, mode, FILE_ATTRIBUTE_NORMAL, nullptr);
    return Handle(file == INVALID_HANDLE_VALUE ? nullptr : file);
}

Handle startInfinityLoader(const std::filesystem::path& game, const std::filesystem::path& executable,
                           const std::filesystem::path& log) {
    STARTUPINFOEXW startup{};
    startup.StartupInfo.cb = sizeof(STARTUPINFOW);
    startup.StartupInfo.dwFlags = STARTF_USESHOWWINDOW;
    startup.StartupInfo.wShowWindow = SW_HIDE;

    const auto output = openFile(log, GENERIC_WRITE, FILE_SHARE_READ, CREATE_ALWAYS);
    const auto input = openFile(L"NUL", GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, OPEN_EXISTING);
    DWORD flags = CREATE_NEW_CONSOLE;
    SIZE_T bytes{};
    std::vector<unsigned char> attributes;
    HANDLE inherited[] = {input.get(), output.get()};
    if (input && output) {
        InitializeProcThreadAttributeList(nullptr, 1, 0, &bytes);
        attributes.resize(bytes);
        startup.lpAttributeList = reinterpret_cast<LPPROC_THREAD_ATTRIBUTE_LIST>(attributes.data());
        if (InitializeProcThreadAttributeList(startup.lpAttributeList, 1, 0, &bytes)) {
            if (UpdateProcThreadAttribute(startup.lpAttributeList, 0, PROC_THREAD_ATTRIBUTE_HANDLE_LIST,
                                          inherited, sizeof(inherited), nullptr, nullptr)) {
                startup.StartupInfo.cb = sizeof(startup);
                startup.StartupInfo.dwFlags |= STARTF_USESTDHANDLES;
                startup.StartupInfo.hStdInput = input.get();
                startup.StartupInfo.hStdOutput = output.get();
                startup.StartupInfo.hStdError = output.get();
                flags |= EXTENDED_STARTUPINFO_PRESENT;
            }
        } else {
            startup.lpAttributeList = nullptr;
        }
    }

    // EEex attaches to InfinityLoader's console during initialization.
    // A real console starts hidden, with stdout/stderr kept for diagnostics.
    PROCESS_INFORMATION process{};
    const bool created = CreateProcessW(executable.c_str(), nullptr, nullptr, nullptr,
                                        (flags & EXTENDED_STARTUPINFO_PRESENT) != 0,
                                        flags, nullptr, game.c_str(), &startup.StartupInfo, &process);
    const auto error = created ? ERROR_SUCCESS : GetLastError();
    if (startup.lpAttributeList) DeleteProcThreadAttributeList(startup.lpAttributeList);
    if (!created) {
        SetLastError(error);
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

struct DestroyIconDeleter {
    void operator()(HICON icon) const { if (icon) DestroyIcon(icon); }
};
using Icon = std::unique_ptr<std::remove_pointer_t<HICON>, DestroyIconDeleter>;

void applyGameIcons(HWND window, const Icon& largeWindowIcon, const Icon& smallWindowIcon) {
    const auto setIcon = [window](WPARAM size, const Icon& icon) {
        if (icon) {
            SendMessageTimeoutW(window, WM_SETICON, size, reinterpret_cast<LPARAM>(icon.get()),
                                SMTO_ABORTIFHUNG | SMTO_BLOCK, 500, nullptr);
        }
    };
    setIcon(ICON_BIG, largeWindowIcon);
    setIcon(ICON_SMALL, smallWindowIcon);
}

void applyTaskbarIdentity(HWND window, const std::filesystem::path& launcher) {
    const std::wstring icon = launcher.wstring() + L",-" + std::to_wstring(IDI_BG2HD);
    const std::wstring title = L"@" + launcher.wstring() + L",-" + std::to_wstring(IDS_BG2EE_TITLE);
    const auto apartment = CoInitializeEx(nullptr, COINIT_APARTMENTTHREADED);
    if (FAILED(apartment) && apartment != RPC_E_CHANGED_MODE) return;

    IPropertyStore* properties{};
    if (SUCCEEDED(SHGetPropertyStoreForWindow(window, IID_PPV_ARGS(&properties)))) {
        const auto set = [properties](const PROPERTYKEY& key, const wchar_t* text) {
            PROPVARIANT value{};
            value.vt = VT_LPWSTR;
            value.pwszVal = const_cast<PWSTR>(text);
            return SUCCEEDED(properties->SetValue(key, value));
        };
        // Set the ID last so Explorer sees the relaunch metadata when it groups the window.
        if (set(PKEY_AppUserModel_RelaunchIconResource, icon.c_str()) &&
            set(PKEY_AppUserModel_RelaunchDisplayNameResource, title.c_str()) &&
            set(PKEY_AppUserModel_RelaunchCommand, L"steam://rungameid/257350")) {
            set(PKEY_AppUserModel_ID, L"BG2HD.BaldursGateIIEnhancedEdition");
            properties->Commit();
        }
        properties->Release();
    }
    if (SUCCEEDED(apartment)) CoUninitialize();
}

struct SplashContent {
    Gdiplus::Image& image;
    const std::filesystem::path& game;
    bool beta;
};

LRESULT CALLBACK paintSplash(HWND window, UINT message, WPARAM wParam, LPARAM lParam) {
    if (message == WM_NCCREATE) {
        const auto* params = reinterpret_cast<CREATESTRUCTW*>(lParam);
        SetWindowLongPtrW(window, GWLP_USERDATA, reinterpret_cast<LONG_PTR>(params->lpCreateParams));
    }
    const auto content = reinterpret_cast<const SplashContent*>(GetWindowLongPtrW(window, GWLP_USERDATA));
    if (message == WM_SETCURSOR && LOWORD(lParam) == HTCLIENT && content && content->beta &&
        badge::hovered(window)) {
        SetCursor(LoadCursorW(nullptr, IDC_HAND));
        return TRUE;
    }
    if (message == WM_LBUTTONUP && content && content->beta) {
        RECT area{};
        GetClientRect(window, &area);
        const auto box = badge::bounds(area.right, area.bottom);
        if (PtInRect(&box, POINT{GET_X_LPARAM(lParam), GET_Y_LPARAM(lParam)})) {
            badge::open_report(content->game, L"--startup");
            return 0;
        }
    }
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
        if (content->beta) badge::paint(dc, badge::bounds(area.right, area.bottom));
        EndPaint(window, &paint);
        return 0;
    }
    return DefWindowProcW(window, message, wParam, lParam);
}

std::optional<RECT> readGameWindowBounds(std::istream& profile) {
    constexpr std::string_view keys = "xywh";
    std::array<std::optional<LONG>, keys.size()> values;
    const std::regex setting(R"(^\s*SetPrivateProfileString\s*\(\s*['"]Window['"]\s*,\s*['"]([xywh])['"]\s*,\s*['"](-?[0-9]+)['"]\s*\))");
    for (std::string line; std::getline(profile, line);) {
        std::smatch entry;
        if (!std::regex_search(line, entry, setting)) continue;
        const auto value = entry[2].str();
        LONG number{};
        const auto parsed = std::from_chars(value.data(), value.data() + value.size(), number);
        if (parsed.ec == std::errc{}) values[keys.find(*entry[1].first)] = number;
    }
    const auto& [x, y, width, height] = values;
    if (!x || !y || !width || !height || *width <= 0 || *height <= 0) return std::nullopt;
    if (*x > std::numeric_limits<LONG>::max() - *width || *y > std::numeric_limits<LONG>::max() - *height) {
        return std::nullopt;
    }
    return RECT{*x, *y, *x + *width, *y + *height};
}

HMONITOR splashMonitor(bool primaryOnly) {
    if (!primaryOnly) {
        // BG2EE stores the last window rectangle in its Documents profile.
        wchar_t documents[MAX_PATH]{};
        if (SUCCEEDED(SHGetFolderPathW(nullptr, CSIDL_PERSONAL, nullptr, SHGFP_TYPE_CURRENT, documents))) {
            const auto path = std::filesystem::path(documents) / L"Baldur's Gate II - Enhanced Edition" / L"Baldur.lua";
            std::ifstream profile(path);
            if (const auto bounds = readGameWindowBounds(profile)) {
                return MonitorFromRect(&*bounds, MONITOR_DEFAULTTOPRIMARY);
            }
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
    const auto message = L"InfinityLoader a rencontré une erreur (" + std::to_wstring(code) +
                         L").\n\nJournal : " + log.wstring();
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
    const bool beta = installed && std::filesystem::is_regular_file(game / L"BG2HD-BetaReport.exe", fileError);
    if (gameWindow(executable)) return 0;

    SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);
    const auto loader = startInfinityLoader(game, loaderPath, log);
    if (!loader) {
        const auto error = GetLastError();
        if (beta) badge::open_report(game, L"--launch-error " + std::to_wstring(error));
        return reportFailure(error, log);
    }
    if (beta) badge::open_report(game, L"--watch " + std::to_wstring(GetProcessId(loader.get())));

    Gdiplus::GdiplusStartupInput input;
    ULONG_PTR token{};
    HWND splash{};
    DWORD result{};
    if (Gdiplus::GdiplusStartup(&token, &input, nullptr) == Gdiplus::Ok) {
        {
            Gdiplus::Image image(banner.c_str());
            SplashContent content{image, game, beta};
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
    if (installed) {
        HICON largeIcon{}, smallIcon{};
        ExtractIconExW(executable.c_str(), 0, &largeIcon, &smallIcon, 1);
        // The game window may retain these icon handles until it closes.
        const Icon largeWindowIcon(largeIcon), smallWindowIcon(smallIcon);
        HWND decorated{};
        DWORD wait{};
        do {
            if (!decorated || !IsWindow(decorated)) {
                if (const auto window = gameWindow(executable)) {
                    applyGameIcons(window, largeWindowIcon, smallWindowIcon);
                    applyTaskbarIdentity(window, game / L"Baldur.exe");
                    decorated = window;
                }
            }
            wait = WaitForSingleObject(loader.get(), decorated ? 1000 : 250);
        } while (wait == WAIT_TIMEOUT);
        if (wait == WAIT_FAILED) return reportFailure(GetLastError(), log);
        DWORD status{};
        if (!GetExitCodeProcess(loader.get(), &status)) return reportFailure(GetLastError(), log);
        return static_cast<int>(status);
    }
    return 0;
}
