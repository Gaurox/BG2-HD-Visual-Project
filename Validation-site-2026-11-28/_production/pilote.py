import ctypes
import json
import subprocess
import sys
import time
from pathlib import Path

import win32api as api
import win32clipboard as clip
import win32con as con
import win32gui as gui
from PIL import ImageGrab

ctypes.windll.user32.SetProcessDPIAware()
ROOT = Path(__file__).resolve().parents[1]


def game(side=None):
    matches = []
    gui.EnumWindows(lambda hwnd, _: matches.append(hwnd)
                    if gui.IsWindowVisible(hwnd) and
                    "Enhanced Edition" in gui.GetWindowText(hwnd) and
                    " - v2." in gui.GetWindowText(hwnd) else None, None)
    if side:
        matches = [h for h in matches if ("VANILLA" in gui.GetWindowText(h)) == (side == "vanilla")]
    if len(matches) != 1:
        raise RuntimeError(f"Fenêtres de jeu détectées : {matches}")
    return matches[0]


def key(code, hold=.06):
    scan = api.MapVirtualKey(code, 0)
    flags = con.KEYEVENTF_EXTENDEDKEY if code in (con.VK_HOME, con.VK_END, con.VK_DELETE,
                                                con.VK_LEFT, con.VK_RIGHT, con.VK_UP, con.VK_DOWN) else 0
    api.keybd_event(code, scan, flags, 0)
    time.sleep(hold)
    api.keybd_event(code, scan, flags | con.KEYEVENTF_KEYUP, 0)


def shortcut(modifier, code):
    api.keybd_event(modifier, api.MapVirtualKey(modifier, 0), 0, 0)
    try:
        key(code)
    finally:
        api.keybd_event(modifier, api.MapVirtualKey(modifier, 0), con.KEYEVENTF_KEYUP, 0)


def focus(hwnd):
    if gui.GetForegroundWindow() != hwnd:
        key(con.VK_MENU)
        try:
            gui.SetForegroundWindow(hwnd)
        except Exception:
            left, top, right, bottom = gui.GetWindowRect(hwnd)
            x, y = gui.ClientToScreen(hwnd, (0, 0))
            if y > max(top, 0) + 3:
                api.SetCursorPos((max(left, 0) + 170, y - 9))
                api.mouse_event(con.MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
                api.mouse_event(con.MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
        time.sleep(.2)
    if gui.GetForegroundWindow() != hwnd:
        raise RuntimeError("Fenêtre du jeu hors premier plan")


def bounds(hwnd):
    _, _, w, h = gui.GetClientRect(hwnd)
    x, y = gui.ClientToScreen(hwnd, (0, 0))
    return x, y, x + w, y + h


def move(hwnd, x, y):
    left, top, right, bottom = bounds(hwnd)
    api.SetCursorPos((left + round(x * (right-left)), top + round(y * (bottom-top))))


def click(hwnd, x, y):
    move(hwnd, x, y)
    time.sleep(.08)
    api.mouse_event(con.MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
    time.sleep(.05)
    api.mouse_event(con.MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)


def paste(text):
    clip.OpenClipboard()
    try:
        clip.EmptyClipboard()
        clip.SetClipboardText(text, con.CF_UNICODETEXT)
    finally:
        clip.CloseClipboard()
    shortcut(con.VK_CONTROL, ord("V"))


def command(text, delay=.35):
    shortcut(con.VK_CONTROL, con.VK_SPACE)
    time.sleep(.2)
    replace_command(text)
    key(con.VK_RETURN)
    time.sleep(delay)


def replace_command(text):
    shortcut(con.VK_CONTROL, con.VK_END)
    key(con.VK_END)
    scan = api.MapVirtualKey(con.VK_BACK, 0)
    for index in range(310):
        api.keybd_event(con.VK_BACK, scan, 0, 0)
        api.keybd_event(con.VK_BACK, scan, con.KEYEVENTF_KEYUP, 0)
        if index % 12 == 11:
            time.sleep(.015)
    time.sleep(.45)
    paste(text)
    time.sleep(.15)


def lua(text, delay=.5):
    (ROOT / "_production" / "requete.lua").write_text(text, encoding="utf-8")
    shortcut(con.VK_CONTROL, con.VK_SPACE)
    time.sleep(.22)
    paste('dofile("' + (ROOT / "_production" / "requete.lua").as_posix() + '")')
    time.sleep(.18)
    key(con.VK_RETURN)
    time.sleep(delay)


def record(hwnd, name, seconds, spell=None, pause=False):
    x, y, right, bottom = bounds(hwnd)
    width, height = (right-x)//2*2, (bottom-y)//2*2
    dest = ROOT / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    ff = ["ffmpeg", "-hide_banner", "-loglevel", "warning", "-y",
          "-thread_queue_size", "32", "-f", "gdigrab", "-framerate", "60",
          "-offset_x", str(x), "-offset_y", str(y), "-draw_mouse", "0",
          "-video_size", f"{width}x{height}", "-i", "desktop", "-t", str(seconds),
          "-c:v", "h264_nvenc", "-preset", "p5", "-rc", "constqp", "-qp", "15",
          "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(dest)]
    with dest.with_suffix(".log").open("wb") as log:
        proc = subprocess.Popen(ff, stdout=log, stderr=log, creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            if spell:
                time.sleep(.75)
                if pause:
                    key(con.VK_SPACE)
                    time.sleep(.15)
                lua(spell, .08)
                key(ord("H"))
                if pause:
                    time.sleep(.4)
                    key(con.VK_SPACE)
            proc.wait(timeout=seconds + 15)
            if proc.returncode:
                raise RuntimeError(f"FFmpeg: {proc.returncode}; {dest.with_suffix('.log')}")
        finally:
            if proc.poll() is None:
                proc.terminate()


def snapshot(hwnd, name, preview=False):
    if gui.GetForegroundWindow() != hwnd:
        raise RuntimeError("Capture refusée car le jeu a perdu le premier plan")
    img = ImageGrab.grab(bbox=bounds(hwnd), all_screens=True)
    if preview:
        img.thumbnail((1280, 720))
    path = ROOT / name
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    img.save(temporary, format="PNG")
    temporary.replace(path)
    return img


def main(actions):
    side = actions.pop(0)[1] if actions[0][0] == "side" else None
    hwnd = game(side)
    focus(hwnd)
    for name, *args in actions:
        if name == "key":
            key(getattr(con, "VK_" + args[0], ord(args[0]) if len(args[0]) == 1 else 0))
        elif name == "click":
            click(hwnd, *args)
        elif name == "move":
            move(hwnd, *args)
        elif name == "wheel":
            api.mouse_event(con.MOUSEEVENTF_WHEEL, 0, 0, args[0], 0)
        elif name == "maximize":
            gui.ShowWindow(hwnd, con.SW_MAXIMIZE)
        elif name == "place":
            gui.ShowWindow(hwnd, con.SW_RESTORE)
            gui.MoveWindow(hwnd, *args, True)
        elif name == "console":
            shortcut(con.VK_CONTROL, con.VK_SPACE)
        elif name == "paste":
            paste(*args)
        elif name == "replace":
            replace_command(*args)
        elif name == "shortcut":
            shortcut(getattr(con, "VK_" + args[0]),
                     ord(args[1]) if len(args[1]) == 1 else getattr(con, "VK_" + args[1]))
        elif name == "cmd":
            command(*args)
        elif name == "lua":
            lua(*args)
        elif name == "wait":
            time.sleep(*args)
        elif name == "shot":
            snapshot(hwnd, *args)
        elif name == "video":
            record(hwnd, *args)
        elif name == "bounds":
            print(bounds(hwnd), flush=True)
        elif name == "close":
            gui.PostMessage(hwnd, con.WM_CLOSE, 0, 0)
        else:
            raise ValueError(name)


def station():
    directory = ROOT / "_production" / "station"
    directory.mkdir(exist_ok=True)
    observed = set(directory.glob("*.json"))
    while True:
        for path in sorted(directory.glob("*.json")):
            if path in observed:
                continue
            observed.add(path)
            result = path.with_suffix(".result")
            try:
                actions = json.loads(path.read_text(encoding="utf-8-sig"))
                if actions == [["end"]]:
                    result.write_text("OK")
                    return
                if actions[0][0] == "launch":
                    exe = Path(actions[0][1])
                    flag = subprocess.CREATE_NO_WINDOW if exe.name == "InfinityLoader.exe" else 0
                    subprocess.Popen([str(exe)], cwd=exe.parent, creationflags=flag)
                else:
                    live = {"__name__": "pilote_live", "__file__": __file__}
                    exec(compile(Path(__file__).read_bytes(), __file__, "exec"), live)
                    live["main"](actions)
                result.write_text("OK")
            except Exception:
                import traceback
                result.write_text(traceback.format_exc(), encoding="utf-8")
        time.sleep(.15)


if __name__ == "__main__":
    if sys.argv[1] == "--station":
        station()
    else:
        main(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig")))
