# -*- coding: utf-8 -*-
"""行为逻辑单测：不创建窗口，纯算时间和位置。"""
import datetime
import random
import unittest

from xiaobu_pet import config
from xiaobu_pet.brain import Bounds, Brain

T0 = 1_800_000_000.0            # 随便一个时间戳，往后都是相对时间
SCREEN = Bounds(0, 0, 1920, 1040)


def make(cfg=None, start=(900, 1000), now=T0):
    c = config.deep_merge(config.DEFAULTS, cfg or {})
    return Brain(c, SCREEN, start, now=now, rng=random.Random(0))


def run(brain, seconds, cursor=(900, 500), step=0.5):
    t = brain.now
    end = t + seconds
    while t < end:
        t += step
        brain.tick(t, cursor, step)
    return brain


class TestIdle(unittest.TestCase):
    def test_starts_idle(self):
        b = make()
        self.assertEqual(b.mode, "idle")

    def test_sleeps_when_mouse_still(self):
        b = make({"sleep_after_seconds": 30})
        run(b, 40)
        self.assertEqual(b.mode, "sleep")

    def test_wakes_on_mouse_move(self):
        b = make({"sleep_after_seconds": 30})
        run(b, 40)
        self.assertEqual(b.mode, "sleep")
        b.tick(b.now + 0.5, (1200, 700), 0.5)     # 移动 300+ px
        self.assertNotEqual(b.mode, "sleep")

    def test_stays_inside_bounds(self):
        """不能出屏，而且要按精灵实际外扩留白（否则尾巴会被裁掉）。"""
        b = make(start=(5, 1100))
        run(b, 60, cursor=(900, 500))
        self.assertGreaterEqual(b.ax, SCREEN.left + b.ml)
        self.assertLessEqual(b.ax, SCREEN.right - b.mr)
        self.assertLessEqual(b.ay, SCREEN.bottom + b.mb)

    def test_wander_target_is_reachable(self):
        """目标点必须落在能站稳的区间里，否则会贴着屏幕边一直原地走。"""
        for _ in range(60):
            b = make(start=(1900, 1000))
            b.next_wander = 0
            run(b, 3, cursor=(900, 500))
            if b.mode == "walk":
                lo, hi = b._reachable_x()
                self.assertGreaterEqual(b.target_x, lo - 0.001)
                self.assertLessEqual(b.target_x, hi + 0.001)


class TestInteract(unittest.TestCase):
    def test_click_makes_happy_and_hearts(self):
        b = make()
        b.tick(T0 + 0.1, (900, 500))
        b.events.clear()
        b.on_click(T0 + 0.2)
        self.assertEqual(b.mode, "happy")
        self.assertIn(("hearts", 3), b.events)
        self.assertIsNotNone(b.bubble)

    def test_click_wakes_sleeper(self):
        b = make({"sleep_after_seconds": 30})
        run(b, 40)
        self.assertEqual(b.mode, "sleep")
        b.on_click(b.now)
        self.assertEqual(b.mode, "happy")

    def test_happy_falls_back_to_idle(self):
        b = make()
        b.on_click(T0)
        run(b, 2.0)
        self.assertEqual(b.mode, "idle")

    def test_double_click_jumps(self):
        b = make()
        b.on_double_click(T0 + 1)
        self.assertEqual(b.jump_t0, T0 + 1)

    def test_pat_has_cooldown(self):
        b = make()
        self.assertTrue(b.try_pat(T0 + 1))
        self.assertFalse(b.try_pat(T0 + 2))

    def test_pat_ignored_while_sleeping(self):
        b = make()
        b._set_mode("sleep", T0)
        self.assertFalse(b.try_pat(T0 + 1))

    def test_drag_moves_and_releases(self):
        b = make()
        b.begin_drag(T0)
        self.assertEqual(b.mode, "drag")
        b.drag_to(500, 600)
        b.end_drag(T0 + 1)
        self.assertEqual((b.ax, b.ay), (500, 600))
        self.assertEqual(b.mode, "happy")


class TestReminders(unittest.TestCase):
    def test_water_reminder_fires(self):
        b = make({"water_reminder_minutes": 1})
        got = False
        t = T0
        for _ in range(200):
            t += 1.0
            b.tick(t, (900, 500), 1.0)
            if ("hearts", 4) in b.events:
                got = True
                break
        self.assertTrue(got)

    def test_water_reminder_can_be_disabled(self):
        b = make({"water_reminder_minutes": 0})
        self.assertFalse(b.remind_on)

    def test_zero_interval_cannot_be_enabled_by_toggle(self):
        """间隔 0 时点菜单不该变成“每帧提醒”。"""
        b = make({"water_reminder_minutes": 0})
        self.assertFalse(b.set_reminder(T0, True))
        self.assertFalse(b.remind_on)

    def test_toggle_reschedules_from_now(self):
        b = make({"water_reminder_minutes": 30})
        b.remind_on = False
        self.assertTrue(b.set_reminder(T0 + 100, True))
        self.assertAlmostEqual(b.next_remind, T0 + 100 + 30 * 60)


class TestNight(unittest.TestCase):
    def test_night_detected(self):
        b = make(now=datetime.datetime(2026, 1, 1, 23, 30).timestamp())
        self.assertTrue(b.is_night())

    def test_day_not_night(self):
        b = make(now=datetime.datetime(2026, 1, 1, 12, 0).timestamp())
        self.assertFalse(b.is_night())


if __name__ == "__main__":
    unittest.main()
