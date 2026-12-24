"""Shaders sent to the graphics driver stay ASCII, comments included: GLSL allows nothing else and a driver may refuse it."""
from pathlib import Path
import re
import unittest

ENGINE = Path(__file__).resolve().parents[2] / "engine/InfinityEngine-Enhancer/source-patchee"
RAW_STRING = re.compile(r'R"(\w*)\((.*?)\)\1"', re.S)
GLSL = re.compile(r"\bvoid\s+main\b|\bgl_\w+|\bsampler2D\b|\buniform\s")


def faults(name, text):
    return [f"{name}:{number}: {line.strip()[:100]}" for number, line in enumerate(text.splitlines(), 1)
            if not line.isascii()]


class ShaderAsciiTests(unittest.TestCase):
    def test_shader_files(self):
        files = sorted(path for path in (ENGINE / "assets").rglob("*")
                       if path.suffix.lower() in {".glsl", ".vert", ".frag"})
        self.assertIn("fpSEAM.glsl", {path.name for path in files})
        self.assertEqual([], [fault for path in files for fault in faults(path.name, path.read_text(encoding="utf-8"))])

    def test_shaders_embedded_in_the_dll(self):
        found, wrong = 0, []
        for path in sorted((ENGINE / "src").rglob("*")):
            if path.suffix.lower() in {".cpp", ".h", ".hpp"}:
                for match in RAW_STRING.finditer(path.read_text(encoding="utf-8", errors="replace")):
                    if GLSL.search(match[2]):
                        found += 1
                        wrong += faults(path.name, match[2])
        self.assertGreater(found, 0)
        self.assertEqual([], wrong)

    def test_a_dash_in_a_comment_is_reported(self):
        self.assertEqual(["x.glsl:2: // a \u2014 b"], faults("x.glsl", "void main() {}\n// a \u2014 b\n"))


if __name__ == "__main__":
    unittest.main()
