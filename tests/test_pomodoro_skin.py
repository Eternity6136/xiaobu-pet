# -*- coding: utf-8 -*-
"""番茄钟与自定义形象的测试：都不需要窗口。"""
import os
import random
import tempfile
import unittest

from PIL import Image, ImageDraw

from xiaobu_pet import art, config, skin
from xiaobu_pet.brain import Bounds, Brain, Pomodoro

T0 = 1_800_000_000.0
SCREEN = Bounds(0, 0, 1920, 1040)


class TestPomodoro(unittest.TestCase):
    def test_counts_down_and_finishes(self):
        p = Pomodoro(25, 5, auto_break=False)
        p.start(T0)
        self.assertEqual(p.phase, "focus")
        self.assertAlmostEqual(p.remaining(T0), 25 * 60)
        self.assertAlmostEqual(p.progress(T0 + 25 * 30), 0.5, places=2)
        self.assertIsNone(p.tick(T0 + 24 * 60))
        self.assertEqual(p.tick(T0 + 25 * 60), "focus_done")
        self.assertEqual(p.phase, "off")

    def test_auto_break_then_done(self):
        p = Pomodoro(1, 2, auto_break=True)
        p.start(T0)
        self.assertEqual(p.tick(T0 + 60), "focus_done")
        self.assertEqual(p.phase, "break")
        self.assertAlmostEqual(p.remaining(T0 + 60), 120)
        self.assertEqual(p.tick(T0 + 180), "break_done")
        self.assertEqual(p.phase, "off")

    def test_stop(self):
        p = Pomodoro()
        p.start(T0)
        p.stop()
        self.assertEqual(p.phase, "off")
        self.assertEqual(p.remaining(T0), 0)
        self.assertIsNone(p.tick(T0 + 9999))

    def test_min_duration_guard(self):
        """配置里写 0 分钟也不能立刻触发。"""
        p = Pomodoro(0, 0)
        p.start(T0)
        self.assertGreaterEqual(p.remaining(T0), 1.0)
        self.assertIsNone(p.tick(T0 + 0.1))


class TestPomodoroInBrain(unittest.TestCase):
    def make(self, cfg=None):
        c = config.deep_merge(config.DEFAULTS, cfg or {})
        return Brain(c, SCREEN, (900, 1000), now=T0, rng=random.Random(0))

    def test_toggle_and_quiet_while_focusing(self):
        b = self.make({"pomodoro": {"focus_minutes": 1, "break_minutes": 1}})
        self.assertEqual("focus", b.toggle_pomodoro(T0))
        self.assertTrue(b.focusing)
        b.next_wander = T0            # 正常情况下该开始溜达了
        b.tick(T0 + 0.5, (900, 500), 0.5)
        self.assertEqual("idle", b.mode, "专注期间不该自己溜达")
        self.assertEqual("off", b.toggle_pomodoro(T0 + 1))
        self.assertFalse(b.focusing)

    def test_finish_emits_hearts(self):
        b = self.make({"pomodoro": {"focus_minutes": 1, "break_minutes": 1}})
        b.toggle_pomodoro(T0)
        got = False
        for i in range(1, 40):
            b.tick(T0 + i * 2, (900, 500), 2.0)
            if ("hearts", 5) in b.events:
                got = True
                break
        self.assertTrue(got, "专注结束要冒爱心")
        self.assertIn("休息", b.bubble or "")


def _png(path, size=(120, 160)):
    im = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((4, 4, size[0] - 4, size[1] - 4), fill=(120, 200, 160, 255))
    im.save(path)


class TestSkin(unittest.TestCase):
    def test_single_image(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "mine.png")
            _png(p)
            sk = skin.Skin(p, "mine")
            self.assertTrue(sk.ok)
            img = sk.get("idle")
            self.assertEqual(img.size, (art.SPR_W, art.SPR_H))
            l, r, t, b = sk.margins()
            self.assertTrue(0 <= l <= art.SPR_W and 0 <= t <= art.SPR_H)
            # 脚底对齐：内容底部应当贴着 FEET 附近
            box = img.getbbox()
            self.assertLessEqual(abs(box[3] - art.FEET), 3)

    def test_state_folder_and_fallback(self):
        with tempfile.TemporaryDirectory() as d:
            sub = os.path.join(d, "kitty")
            os.makedirs(sub)
            _png(os.path.join(sub, "idle.png"), (100, 140))
            _png(os.path.join(sub, "happy.png"), (100, 140))
            sk = skin.Skin(sub, "kitty")
            self.assertTrue(sk.ok)
            self.assertIs(sk.get("sleep"), sk.get("idle"), "缺的状态要退回 idle")
            self.assertIsNot(sk.get("happy"), sk.get("idle"))

    def test_broken_image_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "bad.png")
            with open(p, "wb") as f:
                f.write(b"not a png")
            sk = skin.Skin(p)
            self.assertFalse(sk.ok)
            self.assertTrue(sk.error)

    def test_empty_folder(self):
        with tempfile.TemporaryDirectory() as d:
            sk = skin.Skin(d)
            self.assertFalse(sk.ok)

    def test_scan_finds_folders_and_files(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "skins", "a"))
            _png(os.path.join(d, "skins", "a", "idle.png"))
            _png(os.path.join(d, "skins", "b.png"))
            names = [n for n, _ in skin.scan(d)]
            self.assertIn("a", names)
            self.assertIn("b", names)

    def test_transparent_image_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "empty.png")
            Image.new("RGBA", (50, 50), (0, 0, 0, 0)).save(p)
            sk = skin.Skin(p)
            self.assertFalse(sk.ok)


if __name__ == "__main__":
    unittest.main()
