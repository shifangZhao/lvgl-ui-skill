#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""零依赖测试：python -m unittest discover -s tests"""

import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
FIXTURES = ROOT / "tests" / "fixtures"
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")


def load_module(name, filename):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / filename)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run_script(name, *args):
    return subprocess.run(
        [sys.executable, str(SCRIPTS / name), *map(str, args)],
        cwd=str(ROOT), capture_output=True, text=True,
        encoding="utf-8", env=ENV,
    )


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


class CjkEscapeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = load_module("cjk_escape", "cjk_to_utf8_escapes.py")

    def test_hex_following_cjk_is_split(self):
        line = 'const char *s = "\u6e29\u5ea61A";\n'
        out, _, converted, has_cjk = self.mod.convert_line(line, False)
        self.assertTrue(has_cjk)
        self.assertEqual(converted, 2)
        self.assertIn(r'\xE6\xB8\xA9\xE5\xBA\xA6""1A', out)

    def test_cjk_without_hex_needs_no_split(self):
        line = 'const char *s = "\u6e29\u5ea6";\n'
        out, _, _, _ = self.mod.convert_line(line, False)
        self.assertIn(r'\xE6\xB8\xA9\xE5\xBA\xA6', out)
        self.assertNotIn('""', out)

    def test_comment_is_untouched(self):
        line = '/* \u6e29\u5ea61A */ const char *s = "ok";\n'
        out, _, converted, has_cjk = self.mod.convert_line(line, False)
        self.assertEqual(out, line)
        self.assertEqual(converted, 0)
        self.assertFalse(has_cjk)

    def test_cli_check_then_write(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "sample.c"
            path.write_bytes('const char *s = "\u6e29\u5ea61A";\n'.encode("gbk"))

            check = run_script("cjk_to_utf8_escapes.py", path, "--check")
            self.assertEqual(check.returncode, 1, check.stderr)

            write = run_script("cjk_to_utf8_escapes.py", path, "--write")
            self.assertEqual(write.returncode, 0, write.stderr)

            text = path.read_bytes().decode("gbk")
            self.assertIn(r'\xE6\xB8\xA9\xE5\xBA\xA6""1A', text)


class AuditLayoutTests(unittest.TestCase):
    def test_parent_padding_shifts_child_out_of_bounds(self):
        proc = run_script("audit_layout.py", FIXTURES / "padded.guiguider", "--json")
        self.assertEqual(proc.returncode, 1, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(len(data["issues"]), 1)
        issue = data["issues"][0]
        self.assertEqual(issue["kind"], "out_of_bounds")
        self.assertEqual(issue["node"], "child")
        self.assertIn("(242,62,20x20)", issue["detail"])

    def test_touch_target_is_opt_in(self):
        without = run_script("audit_layout.py", FIXTURES / "touch.guiguider", "--json")
        self.assertEqual(without.returncode, 0, without.stderr)

        proc = run_script("audit_layout.py", FIXTURES / "touch.guiguider",
                          "--check-touch", "--json")
        self.assertEqual(proc.returncode, 1, proc.stderr)
        data = json.loads(proc.stdout)
        names = [i["node"] for i in data["issues"] if i["kind"] == "touch_target"]
        self.assertEqual(names, ["btn_small"])


class FontCoverageTests(unittest.TestCase):
    def test_covered_text_passes(self):
        proc = run_script("font_coverage.py", FIXTURES / "fonts",
                          "--text", "\u5f85\u5df2", "--size", "14")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_missing_text_fails(self):
        proc = run_script("font_coverage.py", FIXTURES / "fonts",
                          "--text", "\u5f85\u540c\u6b65", "--size", "14")
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertIn("\u540c\u6b65", proc.stdout)

    def test_real_cjk_font_size_from_name(self):
        # 文件名以 _cjk.c 结尾时仍要能识别字号。
        font = Path("E:/CODEAPP/gui guide/Gui-Guider/environment/template/board/"
                    "v8/KW45B41Z-EVK/sdk/Core/lvgl/lvgl/src/font/"
                    "lv_font_simsun_16_cjk.c")
        if not font.exists():
            self.skipTest("本机没有 GUI Guider 示例字体")
        proc = run_script("font_coverage.py", font, "--text", "\u5df2", "--json")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["fonts"][0]["size"], 16)


class UiBudgetTests(unittest.TestCase):
    def test_240x320_21mhz(self):
        proc = run_script("ui_budget.py", "--width", "240", "--height", "320",
                          "--spi", "21000000", "--lines", "20", "--json")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["frame_bytes"], 153600)
        self.assertEqual(data["buffer_ram_bytes"], 19200)
        self.assertEqual(data["chunk_count"], 16)
        self.assertAlmostEqual(data["fps_theory_limit"], 17.1, places=1)
        self.assertIn("chunk_transfer_fps_limit", data)

    def test_invalid_buffer_count(self):
        proc = run_script("ui_budget.py", "--buffers", "3")
        self.assertEqual(proc.returncode, 2)


class TemplateTests(unittest.TestCase):
    def test_design_tokens_layers(self):
        data = load_json(ROOT / "templates" / "presets" /
                         "small-dark-240x320" / "design-tokens.json")
        self.assertIn("primitive", data["color"])
        self.assertIn("semantic", data["color"])
        self.assertIn("component", data["color"])
        self.assertEqual(len(data["font"]["scale"]), 7)
        self.assertEqual(data["touch"]["min_target"], 40)

    def test_page_spec_points_to_existing_tokens(self):
        base = ROOT / "templates" / "presets" / "small-dark-240x320"
        data = load_json(base / "page-spec.example.json")
        self.assertTrue((base / data["meta"]["design_tokens"]).exists())


if __name__ == "__main__":
    unittest.main()
