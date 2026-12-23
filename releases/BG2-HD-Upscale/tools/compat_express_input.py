"""Send UI input only to the uniquely titled, explicitly isolated QA game window."""
import argparse
import ctypes
from ctypes import wintypes
import time

from PIL import ImageGrab


user32 = ctypes.windll.user32
TITLE = "BG2EE - BG2HD r3 Express QA"


def game_window():
    matches = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def collect(hwnd, _):
        title = ctypes.create_unicode_buffer(256)
        user32.GetWindowTextW(hwnd, title, len(title))
        if user32.IsWindowVisible(hwnd) and title.value.startswith(TITLE):
            matches.append(hwnd)
        return True

    user32.EnumWindows(collect, 0)
    if len(matches) != 1:
        raise RuntimeError(f"Expected one QA window, found {len(matches)}")
    return matches[0]


def window_rect():
    rect = wintypes.RECT()
    user32.GetWindowRect(game_window(), ctypes.byref(rect))
    return max(rect.left, 0), max(rect.top, 0), rect.right, rect.bottom


def activate(hwnd):
    deadline = time.monotonic() + 5
    while user32.GetForegroundWindow() != hwnd and time.monotonic() < deadline:
        user32.SetForegroundWindow(hwnd)
        if user32.GetForegroundWindow() != hwnd:
            # Windows may refuse background focus during startup. Click only an
            # exposed part of this QA window's title bar, never another app.
            if user32.IsIconic(hwnd):
                user32.ShowWindow(hwnd, 9)
            user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0053)  # size/position unchanged, show, no activation
            rect = wintypes.RECT()
            if user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                point = wintypes.POINT(rect.left + 100, rect.top + 10)
                user32.WindowFromPoint.argtypes = [wintypes.POINT]
                user32.WindowFromPoint.restype = wintypes.HWND
                if user32.GetAncestor(user32.WindowFromPoint(point), 2) == hwnd:
                    user32.SetCursorPos(point.x, point.y)
                    user32.mouse_event(2, 0, 0, 0, 0)
                    user32.mouse_event(4, 0, 0, 0, 0)
        time.sleep(0.15)
    if user32.GetForegroundWindow() != hwnd:
        raise RuntimeError("QA window is not foreground")


def key(vk, up=False):
    scan = user32.MapVirtualKeyW(vk, 0)
    hwnd = game_window()
    if user32.GetForegroundWindow() != hwnd:
        raise RuntimeError("QA window is not foreground")
    user32.PostMessageW(hwnd, 0x101 if up else 0x100, vk, 1 | (scan << 16) | (0xC0000000 if up else 0))


def tap(vk):
    key(vk)
    time.sleep(0.04)
    key(vk, True)


def post_tap(vk):
    """Tap a QA hotkey without focus: SDL handles messages posted to its own window."""
    scan = user32.MapVirtualKeyW(vk, 0)
    hwnd = game_window()
    user32.PostMessageW(hwnd, 0x100, vk, 1 | (scan << 16))
    time.sleep(0.04)
    user32.PostMessageW(hwnd, 0x101, vk, 1 | (scan << 16) | 0xC0000000)


def click(x, y):
    width, height = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
    point = wintypes.POINT(round(x * width / 1280), round(y * height / 720))
    hwnd = game_window()
    user32.WindowFromPoint.argtypes = [wintypes.POINT]
    user32.WindowFromPoint.restype = wintypes.HWND
    under = user32.WindowFromPoint(point)
    if user32.GetAncestor(under, 2) != hwnd:
        raise RuntimeError("Click point is outside the QA game window")
    user32.SetCursorPos(point.x, point.y)
    user32.mouse_event(2, 0, 0, 0, 0)
    time.sleep(0.10)
    user32.mouse_event(4, 0, 0, 0, 0)


def type_text(text):
    hwnd = game_window()
    for ch in text:
        user32.PostMessageW(hwnd, 0x102, ord(ch), 1)
        time.sleep(0.01)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--click", nargs=2, type=float, action="append", default=[])
    parser.add_argument("--key", type=lambda s: int(s, 0), action="append", default=[])
    parser.add_argument("--console")
    parser.add_argument("--console-open", action="store_true", help="Debug input is already open")
    parser.add_argument("--keep-console", action="store_true")
    parser.add_argument("--wait", type=float, default=0.5)
    parser.add_argument("--screen")
    args = parser.parse_args()
    hwnd = game_window()
    activate(hwnd)
    for x, y in args.click:
        activate(hwnd)
        click(x, y)
        time.sleep(args.wait)
    for vk in args.key:
        activate(hwnd)
        tap(vk)
        time.sleep(args.wait)
    if args.console:
        if not args.console_open:
            key(0x11)
            tap(0x20)
            key(0x11, True)
            time.sleep(0.2)
        type_text(args.console)
        tap(0x0D)
        time.sleep(0.2)
        if not args.keep_console:
            tap(0x1B)
        time.sleep(args.wait)
    if args.screen:
        image = ImageGrab.grab()
        image.thumbnail((1280, 720))
        image.save(args.screen)


if __name__ == "__main__":
    main()
