"""Sonde séparée de la case Notes. Le driver fournit la fenêtre du jeu isolé.

run_notes_probe(ui, out_dir, label, reference) part du terrain chargé et
revient au terrain. reference est une capture validée de la carte ouverte,
1200 × 642, avec la même interface et la même valeur initiale de showNotes.
Les timestamps perf_counter_ns sont QPC sur Windows. Aucun délai mesuré ici
ne représente le temps de traitement isolé d'un handler du moteur.
"""

import ctypes
import hashlib
import json
import struct
import time
from ctypes import wintypes
from pathlib import Path

import numpy as np
from PIL import Image
import win32api
import win32con


BOX = (510, 0, 888, 68)
BUTTON = (713, 18, 881, 58)
CHECK = (516, 36, 543, 64)


def region(rgb, box):
    x, y, right, bottom = box
    return rgb[y - BOX[1]:bottom - BOX[1], x - BOX[0]:right - BOX[0]]


def anchor(rgb):
    return np.array(Image.fromarray(region(rgb, BUTTON)).convert("L").resize(
        (42, 10), Image.Resampling.BOX), dtype=np.float32)


def red_count(rgb):
    r, g, b = region(rgb, CHECK).astype(np.int16).transpose(2, 0, 1)
    return int(np.count_nonzero((r > 40) & (r > 1.8 * g) & (r > 1.8 * b)))


def checked(count):
    if count >= 70:
        return True
    if count <= 12:
        return False
    return None


class Strip:
    def __init__(self, ui):
        self.ui = ui
        left, top, right, bottom = ui.bounds(ui.active())
        scale = (right - left) / 1200
        if abs((bottom - top) / scale - 642) > 1:
            raise ValueError("Geometry differs from the 1200 x 642 reference")
        x, y, end_x, end_y = BOX
        self.w, self.h = end_x - x, end_y - y
        self.x, self.y = left + round(x * scale), top + round(y * scale)
        self.sw, self.sh = round(end_x * scale) - round(x * scale), round(end_y * scale) - round(y * scale)
        self.bits = wintypes.LPVOID()
        info = ctypes.create_string_buffer(struct.pack("<IiiHHIIiiII", 40, self.w, -self.h,
                                                      1, 32, 0, 0, 0, 0, 0, 0))
        self.screen = ui.getdc(None)
        self.dc = ui.make_dc(self.screen)
        self.bmp = ui.mk_bmp(self.dc, info, 0, ctypes.byref(self.bits), None, 0)
        self.prev = ui.select(self.dc, self.bmp) if self.bmp else None
        if not all((self.screen, self.dc, self.bmp, self.prev, self.bits)):
            self.close()
            raise OSError("Cannot allocate GDI strip")
        ui.bind(ui.gdi, "SetStretchBltMode", ctypes.c_int, [wintypes.HDC, ctypes.c_int])(self.dc, 3)
        self.flush = ui.bind(ui.gdi, "GdiFlush", wintypes.BOOL, [])

    def sample(self):
        t0 = time.perf_counter_ns()
        if not self.ui.blit(self.dc, 0, 0, self.w, self.h, self.screen,
                            self.x, self.y, self.sw, self.sh, 0xCC0020) or not self.flush():
            raise OSError("Cannot capture GDI strip")
        raw = ctypes.string_at(self.bits, self.w * self.h * 4)
        t1 = time.perf_counter_ns()
        return t0, t1, np.frombuffer(raw, np.uint8).reshape(self.h, self.w, 4)[:, :, 2::-1]

    def close(self):
        if self.prev:
            self.ui.select(self.dc, self.prev)
        if self.bmp:
            self.ui.delete(self.bmp)
        if self.dc:
            self.ui.del_dc(self.dc)
        if self.screen:
            self.ui.release(None, self.screen)


def run_notes_probe(ui, out_dir, label, reference):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    dest = out / f"{label}-notes.json"
    if dest.exists():
        raise FileExistsError(dest)
    ref_path = Path(reference)
    with Image.open(ref_path) as image:
        if image.size != (1200, 642):
            raise ValueError("Reference must be 1200 x 642")
        ref = np.array(image.convert("RGB").crop(BOX))
    expected = checked(red_count(ref))
    if expected is None:
        raise ValueError("Reference checkbox ambiguous")
    map_anchor = anchor(ref)
    strip = Strip(ui)
    data = {"label": label, "reference": str(ref_path), "reference_sha256": hashlib.sha256(
        ref_path.read_bytes()).hexdigest(), "expected_checked": expected, "samples": [],
        "events_qpc_ns": {}, "observations": {}, "status": "incomplete"}
    events = data["events_qpc_ns"]
    marks = data["observations"]
    pictures = {}
    latest = None
    scan = win32api.MapVirtualKey(77, 0)
    key_held = mouse_held = False

    def observe(name, first, confirmed, last_miss):
        marks[name] = {"first_qpc_ns": list(first[:2]), "confirmed_qpc_ns": list(confirmed[:2]),
                       "last_miss_qpc_ns": list(last_miss[:2]) if last_miss else None}
        pictures[name] = first[2]

    def poll():
        nonlocal latest
        start, end, rgb = strip.sample()
        current = anchor(rgb)
        d_map = float(np.abs(current - map_anchor).mean())
        d_terrain = float(np.abs(current - terrain_anchor).mean())
        # 6.12 MAE is the stable same-button offset between the real GDI strip
        # and the 1200-wide Pillow reference across the four n_ calibration runs.
        shown = d_map < map_limit and d_map + scene_gap * .35 < d_terrain
        back = d_terrain < max(5, scene_gap * .25) and d_terrain + scene_gap * .35 < d_map
        count = red_count(rgb)
        data["samples"].append([start, end, round(d_map, 2), round(d_terrain, 2), count, shown, back])
        latest = start, end, rgb, shown, checked(count), back
        return latest

    def wait_state(name, predicate, update=lambda now: None, timeout=6):
        first = last_miss = None
        limit = time.monotonic() + timeout
        while time.monotonic() < limit:
            update(time.perf_counter_ns())
            item = poll()
            if predicate(item):
                if first is None:
                    first = item
                elif item[0] >= first[1] + 12_000_000:
                    observe(name, first, item, last_miss)
                    return
            else:
                first = None
                last_miss = item
            time.sleep(.005)
        raise TimeoutError(name)

    def release_m(now):
        nonlocal key_held
        if key_held and now - events["m_down"] >= 60_000_000:
            events["m_up"] = time.perf_counter_ns()
            win32api.keybd_event(77, scan, win32con.KEYEVENTF_KEYUP, 0)
            key_held = False

    def click_and_verify(name, target):
        nonlocal mouse_held
        ui.active()
        # A changed or disappearing banner invalidates this click; never retry it.
        before = poll()
        if not before[3] or before[4] != (not target):
            raise RuntimeError("Button no longer eligible before LEFTDOWN")
        events[name + "_down"] = time.perf_counter_ns()
        win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
        mouse_held = True

        def release(now):
            nonlocal mouse_held
            if mouse_held and now - events[name + "_down"] >= 50_000_000:
                events[name + "_up"] = time.perf_counter_ns()
                win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
                mouse_held = False

        wait_state(name, lambda s: s[3] and s[4] == target, release)
        while mouse_held:
            release(time.perf_counter_ns())
            time.sleep(.002)

    try:
        ui.move(600, 50)
        time.sleep(.15)
        terrain = strip.sample()
        terrain_anchor = anchor(terrain[2])
        scene_gap = float(np.abs(terrain_anchor - map_anchor).mean())
        map_limit = max(8, scene_gap * .32)
        data["anchor_separation"] = round(scene_gap, 2)
        data["map_anchor_max_mae"] = round(map_limit, 2)
        if scene_gap < 13:
            raise ValueError("Terrain and area-map reference too similar")
        observe("terrain", terrain, terrain, None)
        ui.active()
        events["m_down"] = time.perf_counter_ns()
        win32api.keybd_event(77, scan, 0, 0)
        key_held = True
        wait_state("banner", lambda s: s[3] and s[4] == expected, release_m)
        wait_state("clickable", lambda s: s[3] and s[4] == expected, release_m)
        scheduled = events["m_down"] + 100_000_000
        while time.perf_counter_ns() < scheduled:
            release_m(time.perf_counter_ns())
            poll()
            time.sleep(.002)
        click_and_verify("toggle", not expected)
        time.sleep(.25)
        click_and_verify("restore", expected)
        events["escape_down"] = ui.key(27)
        wait_state("terrain_return", lambda s: s[5])
        data["status"] = "verified"
    except Exception as exc:
        data["error"] = f"{type(exc).__name__}: {exc}"
        if latest is not None:
            observe("last_on_error", latest, latest, None)
        raise
    finally:
        if key_held:
            win32api.keybd_event(77, scan, win32con.KEYEVENTF_KEYUP, 0)
        if mouse_held:
            win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
        strip.close()
        data["sample_fields"] = ["qpc_start_ns", "qpc_end_ns", "map_mae", "terrain_mae",
                                 "red_pixels", "banner_match", "terrain_match"]
        dest.write_text(json.dumps(data, indent=2), encoding="utf8")
        for name, rgb in pictures.items():
            Image.fromarray(rgb).save(out / f"{label}-notes-{name}.png")
    return data
