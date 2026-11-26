"""Probe one real terrain page with the Windows OpenGL driver (no game process)."""

import ctypes as ct
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
import zlib

import numpy as np

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
import pygame

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "pipeline" / "scripts"))
from workspace_paths import get_path


TEXTURE = 0x0DE1
FRAMEBUFFER = 0x8D40
RGBA = 0x1908
UNSIGNED_BYTE = 0x1401
BC3 = 0x83F3
BC1_RGB = 0x83F0
BC1_RGBA = 0x83F1
SOURCE_TIS_SHA = "34f982a73be9d6b022b9175560a72970096526f90915e9198370cfde00f2a4e7"


def page_data():
    root = get_path("bg2ee_game_root") / "override"
    tis = (root / "AR1000.TIS").read_bytes()
    assert hashlib.sha256(tis).hexdigest() == SOURCE_TIS_SHA
    count, entry_size, offset, side = struct.unpack_from("<4I", tis, 8)
    assert entry_size == 12 and len(tis) == offset + count * entry_size and side == 256
    cells = [(x, y) for page, x, y in struct.iter_unpack("<iii", tis[offset:]) if page == 1]
    packed = (root / "A100001.PVRZ").read_bytes()
    raw = zlib.decompress(packed[4:])
    assert len(raw) == struct.unpack_from("<I", packed)[0]
    assert struct.unpack_from("<Q", raw, 8)[0] == 11
    height, width = struct.unpack_from("<II", raw, 24)
    assert height == width == 2048
    payload = raw[52 + struct.unpack_from("<I", raw, 48)[0]:]
    blocks = np.frombuffer(payload, dtype="<u8").reshape(height // 4, width // 4, 2)
    mask = np.zeros(blocks.shape[:2], dtype=bool)
    for x, y in cells:
        mask[(y - 4) // 4:(y + side + 4) // 4, (x - 4) // 4:(x + side + 4) // 4] = True
    colors = np.where(mask, blocks[:, :, 1], np.uint64(0xFFFFFFFF00000000))
    # A rightmost cell with unused storage immediately beyond its four-pixel gutter.
    x, y = max(cells)
    mid_y = y + side // 2
    assert mask[mid_y // 4, (x + side + 3) // 4] and not mask[mid_y // 4, (x + side + 4) // 4]
    points = {
        "interior": (x + 73.2, mid_y + 1.25),
        "left_uv_edge": (x - 0.5, mid_y),
        "right_uv_edge": (x + side - 0.5, mid_y),
        "inside_gutter": (x + side + 2, mid_y),
        "last_gutter_texel": (x + side + 3, mid_y),
        "gutter_to_unused": (x + side + 3.5, mid_y),
        "unused": (x + side + 8, mid_y),
    }
    return width, height, payload, colors.astype("<u8").tobytes(), points, hashlib.sha256(packed).hexdigest()


def run():
    width, height, bc3, bc1, points, digest = page_data()
    pygame.display.init()
    try:
        pygame.display.set_mode((32, 16), pygame.OPENGL | pygame.HIDDEN)
        gl = ct.WinDLL("opengl32")
        gl.wglGetProcAddress.argtypes = [ct.c_char_p]
        gl.wglGetProcAddress.restype = ct.c_void_p

        def proc(name, result, *args):
            try:
                direct = getattr(gl, name)
                direct.restype, direct.argtypes = result, args
                return direct
            except AttributeError:
                address = gl.wglGetProcAddress(name.encode("ascii"))
                if address in (None, 1, 2, 3, ct.c_void_p(-1).value):
                    raise RuntimeError(f"Missing OpenGL entry point {name}")
                return ct.WINFUNCTYPE(result, *args)(address)

        u, i, f, ptr = ct.c_uint, ct.c_int, ct.c_float, ct.c_void_p
        gen = proc("glGenTextures", None, i, ct.POINTER(u))
        bind = proc("glBindTexture", None, u, u)
        param = proc("glTexParameteri", None, u, u, i)
        get_level = proc("glGetTexLevelParameteriv", None, u, i, u, ct.POINTER(i))
        tex_image = proc("glTexImage2D", None, u, i, i, i, i, i, u, u, ptr)
        compressed = proc("glCompressedTexImage2D", None, u, i, u, i, i, i, i, ptr)
        ids = (u * 4)()
        gen(len(ids), ids)
        bind(TEXTURE, ids[0])
        tex_image(TEXTURE, 0, 0x8058, len(points), 1, 0, RGBA, UNSIGNED_BYTE, None)
        target = u()
        proc("glGenFramebuffers", None, i, ct.POINTER(u))(1, ct.byref(target))
        proc("glBindFramebuffer", None, u, u)(FRAMEBUFFER, target)
        proc("glFramebufferTexture2D", None, u, u, u, u, i)(FRAMEBUFFER, 0x8CE0, TEXTURE, ids[0], 0)
        assert proc("glCheckFramebufferStatus", u, u)(FRAMEBUFFER) == 0x8CD5
        proc("glViewport", None, i, i, i, i)(0, 0, len(points), 1)
        proc("glDisable", None, u)(0x0BD0)  # Dither
        proc("glEnable", None, u)(TEXTURE)
        proc("glTexEnvi", None, u, u, i)(0x2300, 0x2200, 0x1E01)  # REPLACE
        begin, end = proc("glBegin", None, u), proc("glEnd", None)
        texcoord, vertex = proc("glTexCoord2f", None, f, f), proc("glVertex2f", None, f, f)
        read = proc("glReadPixels", None, i, i, i, i, u, u, ptr)
        get_string = proc("glGetString", ct.c_char_p, u)
        result = {
            "page": "A100001", "pvrz_sha256": digest, "tis_sha256": SOURCE_TIS_SHA,
            "gl_vendor": get_string(0x1F00).decode(), "gl_renderer": get_string(0x1F01).decode(),
            "gl_version": get_string(0x1F02).decode(), "texel_center_coordinates": points, "formats": {},
        }
        for index, (name, fmt, data) in enumerate([
            ("BC3", BC3, bc3), ("BC1_RGB", BC1_RGB, bc1), ("BC1_RGBA", BC1_RGBA, bc1),
        ], 1):
            bind(TEXTURE, ids[index])
            compressed(TEXTURE, 0, fmt, width, height, 0, len(data), ct.c_char_p(data))
            observed = {}
            for field, enum in [("internal_format", 0x1003), ("alpha_bits", 0x805F), ("compressed_bytes", 0x86A0)]:
                value = i()
                get_level(TEXTURE, 0, enum, ct.byref(value))
                observed[field] = value.value
            result["formats"][name] = observed
            for mode, filtering in [("nearest", 0x2600), ("linear", 0x2601)]:
                param(TEXTURE, 0x2801, filtering)
                param(TEXTURE, 0x2800, filtering)
                begin(0x0000)  # GL_POINTS
                for point_index, (x, y) in enumerate(points.values()):
                    texcoord((x + 0.5) / width, (y + 0.5) / height)
                    vertex((point_index + 0.5) * 2 / len(points) - 1, 0)
                end()
                pixels = (ct.c_ubyte * (len(points) * 4))()
                read(0, 0, len(points), 1, RGBA, UNSIGNED_BYTE, pixels)
                observed[mode] = dict(zip(points, np.ctypeslib.as_array(pixels).reshape(-1, 4).tolist()))
            assert proc("glGetError", u)() == 0
        assert result["formats"]["BC1_RGB"]["internal_format"] == BC1_RGB
        for mode in ("nearest", "linear"):
            baseline = result["formats"]["BC3"][mode]
            assert baseline == result["formats"]["BC1_RGBA"][mode]
            rgb = result["formats"]["BC1_RGB"][mode]
            assert rgb["unused"][-1] == 255 and baseline["unused"][-1] == 0
            for where in ("interior", "left_uv_edge", "right_uv_edge", "inside_gutter", "last_gutter_texel"):
                assert baseline[where] == rgb[where]
        return result
    finally:
        pygame.display.quit()


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
