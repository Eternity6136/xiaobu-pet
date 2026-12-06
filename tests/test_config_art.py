# -*- coding: utf-8 -*-
"""配置读写与图形资源的基础检查（不需要窗口）。"""
import json
import os
import tempfile
import unittest

from PIL import Image

from xiaobu_pet import art, config


class TestConfig(unittest.TestCase):
    def test_deep_merge_keeps_nested_defaults(self):
        base = {"a": 1, "n": {"x": 1, "y": 2}}
        out = config.deep_merge(base, {"n": {"y": 9}})
        self.assertEqual(out, {"a": 1, "n": {"x": 1, "y": 9}})
        self.assertEqual(base["n"]["y"], 2, "不该改到原对象")

    def test_load_creates_default_file(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "config.json")
            cfg = config.load(path)
            self.assertEqual(cfg["theme"], config.DEFAULTS["theme"])
            self.assertTrue(os.path.exists(path))

    def test_load_merges_partial_file(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "config.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"scale": 1.3, "lines": {"idle": ["喵"]}}, f)
            cfg = config.load(path)
            self.assertEqual(cfg["scale"], 1.3)
            self.assertEqual(cfg["lines"]["idle"], ["喵"])
            self.assertTrue(cfg["lines"]["pet"], "没写的键要用默认值补上")

    def test_broken_file_falls_back(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "config.json")
            with open(path, "w", encoding="utf-8") as f:
                f.write("{ 这不是 json")
            cfg = config.load(path)
            self.assertEqual(cfg["theme"], config.DEFAULTS["theme"])

    def test_save_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "config.json")
            cfg = config.load(path)
            cfg["theme"] = "black"
            config.save(cfg, path)
            self.assertEqual(config.load(path)["theme"], "black")


class TestArt(unittest.TestCase):
    def test_all_themes_and_states_render(self):
        cat = art.CatSprite()
        for theme in art.THEMES:
            for state in ("idle", "happy", "sleep", "talk", "drag"):
                img = cat.get(state=state, theme=theme, tail=0.3, eye=(0.2, -0.2))
                self.assertEqual(img.size, (art.SPR_W, art.SPR_H))
                self.assertEqual(img.mode, "RGBA")

    def test_sprite_cache_reuses_object(self):
        cat = art.CatSprite()
        a = cat.get(state="idle", theme="cream")
        b = cat.get(state="idle", theme="cream")
        self.assertIs(a, b)

    def test_sprite_is_opaque_inside(self):
        """脸中央不能是半透明的——那说明半透明细节被“替换”成了洞。"""
        img = art.CatSprite().get(state="idle", theme="cream")
        r, g, b, a = img.getpixel((art.CX, 100))
        self.assertEqual(a, 255, "脸的像素应当完全不透明")

    def test_bubble_wraps_long_text(self):
        short = art.make_bubble("喵")
        long = art.make_bubble("起来走两步，喝口水吧～别一直坐着不动")
        self.assertGreater(long.width, short.width)
        self.assertGreater(long.height, short.height)

    def test_icon_written(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "icon.ico")
            art.make_icon(path)
            self.assertTrue(os.path.getsize(path) > 1000)
            with Image.open(path) as im:
                self.assertEqual(im.size, (256, 256))


if __name__ == "__main__":
    unittest.main()
