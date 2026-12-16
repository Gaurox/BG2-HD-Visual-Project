#pragma once

#include <windows.h>

#include <algorithm>
#include <filesystem>
#include <string>
#include <string_view>

namespace bg2hd::beta_badge {

inline constexpr wchar_t title[] = L"Bg2 HD Beta Test";
inline constexpr int artWidth = 350;
inline constexpr int artHeight = 38;

inline RECT bounds(int width, int height) noexcept {
    const auto scale = std::clamp(height / 1080.0, 0.72, 2.0);
    const auto w = std::min(static_cast<int>(artWidth * scale), width - 16);
    const auto h = static_cast<int>(artHeight * scale);
    const auto left = (width - w) / 2;
    const auto top = static_cast<int>(8 * scale);
    return {left, top, left + w, top + h};
}

inline bool hovered(HWND window) noexcept {
    RECT client{};
    POINT point{};
    if (!GetClientRect(window, &client) || !GetCursorPos(&point) ||
        !ScreenToClient(window, &point) || !PtInRect(&client, point)) return false;
    const auto badge = bounds(client.right, client.bottom);
    return PtInRect(&badge, point) != FALSE;
}

inline bool fullscreen(HWND window) noexcept {
    RECT area{};
    MONITORINFO display{sizeof(display)};
    if (!GetClientRect(window, &area) || !GetMonitorInfoW(MonitorFromWindow(window, MONITOR_DEFAULTTONEAREST), &display))
        return false;
    POINT origin{area.left, area.top};
    if (!ClientToScreen(window, &origin)) return false;
    const auto& screen = display.rcMonitor;
    return origin.x <= screen.left && origin.y <= screen.top &&
        origin.x + area.right >= screen.right && origin.y + area.bottom >= screen.bottom;
}

inline void fill(HDC dc, const RECT& area, COLORREF color) noexcept {
    if (const auto brush = CreateSolidBrush(color)) {
        FillRect(dc, &area, brush);
        DeleteObject(brush);
    }
}

inline void text(HDC dc, RECT area, const wchar_t* value, int height, COLORREF color) noexcept {
    const auto font = CreateFontW(-height, 0, 0, 0, FW_BOLD, FALSE, FALSE, FALSE,
        DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS, ANTIALIASED_QUALITY,
        DEFAULT_PITCH | FF_ROMAN, L"Georgia");
    const auto previous = font ? SelectObject(dc, font) : nullptr;
    SetTextColor(dc, color);
    DrawTextW(dc, value, -1, &area, DT_CENTER | DT_VCENTER | DT_SINGLELINE | DT_NOPREFIX);
    if (font) {
        SelectObject(dc, previous);
        DeleteObject(font);
    }
}

inline void paint(HDC dc, const RECT& area) noexcept {
    const int height = area.bottom - area.top;
    if (!dc || area.right - area.left < 150 || height < 20) return;
    const int state = SaveDC(dc);
    const auto split = area.left + (area.right - area.left) * 58 / 100;
    const int inset = std::max(1, height / artHeight);
    fill(dc, area, RGB(145, 105, 61));
    fill(dc, RECT{area.left + inset, area.top + inset, split, area.bottom - inset}, RGB(34, 24, 17));
    fill(dc, RECT{split + inset, area.top + inset, area.right - inset, area.bottom - inset}, RGB(49, 35, 25));
    fill(dc, RECT{area.left + inset, area.top + inset, area.right - inset,
                   area.top + 2 * inset}, RGB(91, 65, 41));
    SetBkMode(dc, TRANSPARENT);
    text(dc, RECT{area.left, area.top, split, area.bottom}, title, height * 51 / 100, RGB(249, 191, 95));
    text(dc, RECT{split, area.top, area.right, area.bottom}, L"Report a Bug", height * 45 / 100, RGB(255, 234, 192));
    if (state) RestoreDC(dc, state);
}

inline std::filesystem::path game_directory() {
    wchar_t module[32768];
    const auto count = GetModuleFileNameW(nullptr, module, ARRAYSIZE(module));
    if (!count || count >= ARRAYSIZE(module)) return {};
    return std::filesystem::path(module).parent_path();
}

inline bool open_report(const std::filesystem::path& game, std::wstring_view arguments,
                        HWND gameWindow = nullptr) noexcept {
    try {
        if (game.empty()) return false;
        const auto executable = game / L"BG2HD-BetaReport.exe";
        auto command = L"\"" + executable.wstring() + L"\" " + std::wstring(arguments);
        STARTUPINFOW startup{};
        startup.cb = sizeof(startup);
        PROCESS_INFORMATION process{};
        // No CREATE_SUSPENDED/ResumeThread: Defender ML reads that pair as process
        // injection (Bearfoos.B!ml, 2026-12-14). The game is minimized first and the
        // report's window appears long after AllowSetForegroundWindow below.
        const bool minimize = gameWindow && !IsIconic(gameWindow) && fullscreen(gameWindow);
        if (minimize) ShowWindow(gameWindow, SW_MINIMIZE);
        if (!CreateProcessW(executable.c_str(), command.data(), nullptr, nullptr, FALSE, 0,
                           nullptr, game.c_str(), &startup, &process)) {
            if (minimize) ShowWindow(gameWindow, SW_RESTORE);
            return false;
        }
        AllowSetForegroundWindow(process.dwProcessId);
        CloseHandle(process.hThread);
        CloseHandle(process.hProcess);
        return true;
    } catch (...) {
        return false;
    }
}

} // namespace bg2hd::beta_badge
