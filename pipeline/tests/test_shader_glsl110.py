"""The engine compiles the shaders without #version, so as GLSL 1.10: a strict driver refuses the array features of 1.20."""
from pathlib import Path
import re
import unittest

OVERRIDE = Path(__file__).resolve().parents[2] / "engine/InfinityEngine-Enhancer/source-patchee/assets/override"
COMMENT = re.compile(r"//[^\n]*|/\*.*?\*/", re.S)
FORBIDDEN = {
    "array parameter": re.compile(r"\b(?:in|out|inout)\s+(?:(?:const|lowp|mediump|highp)\s+)*\w+\s+\w+\s*\["),
    "array constructor": re.compile(r"\b(?:float|int|bool|[ib]?vec[234]|mat[234])\s*\[\s*\w*\s*\]\s*\("),
    "array length": re.compile(r"\.length\s*\(\s*\)"),
    "version": re.compile(r"^\s*#\s*version\b", re.M),
}


def faults(source):
    code = COMMENT.sub("", source)
    return [name for name, pattern in FORBIDDEN.items() if pattern.search(code)]


class ShaderGlsl110Tests(unittest.TestCase):
    def test_overrides(self):
        files = sorted(OVERRIDE.glob("*.glsl"))
        self.assertGreaterEqual(len(files), 8)
        self.assertEqual({}, {path.name: found for path in files if (found := faults(path.read_text(encoding="utf-8")))})

    def test_the_forbidden_forms_are_seen(self):
        self.assertEqual(["array parameter"], faults("void f(in vec2 a,\n\t out lowp float region[36]) {}"))
        self.assertEqual(["array constructor"], faults("const float w[2] = float[2](0.0, 1.0);"))
        self.assertEqual(["array length"], faults("int n = w.length();"))
        self.assertEqual(["version"], faults("#version 120\nvoid main() {}"))
        self.assertEqual([], faults("lowp float region[36];\nvoid f(in int x) { region[x] = 0.0; } // out float a[2]"))


if __name__ == "__main__":
    unittest.main()
