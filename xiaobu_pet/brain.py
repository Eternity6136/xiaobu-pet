# -*- coding: utf-8 -*-
"""行为大脑：纯逻辑，不碰窗口、不碰 Win32，所以可以直接跑单元测试。

输入：当前时间、鼠标位置、屏幕范围
输出：模式（idle/walk/happy/sleep/drag）、位置、要说的话，以及事件（冒爱心/冒 z）
"""
from __future__ import annotations

import datetime
import random
from dataclasses import dataclass
from typing import List, Optional, Tuple

MODES = ("idle", "walk", "happy", "sleep", "drag")


@dataclass
class Bounds:
    left: float
    top: float
    right: float
    bottom: float

    @property
    def width(self):
        return self.right - self.left

    @property
    def height(self):
        return self.bottom - self.top


class Brain:
    WALK_SPEED = 76.0
    FOLLOW_SPEED = 128.0
    FOLLOW_GAP = 140.0
    HAPPY_TIME = 1.15
    PAT_COOLDOWN = 25.0
    WAKE_MOVE = 20.0

    def __init__(self, cfg, bounds: Bounds, start: Tuple[float, float],
                 now: float = 0.0, rng: Optional[random.Random] = None):
        self.cfg = cfg
        self.bounds = bounds
        self.rng = rng or random.Random()
        self.now = now
        self.ax, self.ay = start
        self.mode = "idle"
        self.mode_t0 = now
        self.target_x = self.ax
        self.next_wander = now + 4.5
        self.blink_at = now + 3.0
        self.blink_until = 0.0
        self.ear_at = now + 5.0
        self.ear_until = 0.0
        self.bubble: Optional[str] = None
        self.bubble_until = 0.0
        self.following = bool(cfg.get("follow"))
        self.remind_on = (cfg.get("water_reminder_minutes") or 0) > 0
        self.next_remind = now + (cfg.get("water_reminder_minutes") or 0) * 60
        lo, hi = sorted(max(1, v) for v in (cfg.get("chat_interval_minutes") or [7, 13])[:2])
        self.next_chat = now + self.rng.uniform(lo * 60, hi * 60)
        self.last_cursor: Optional[Tuple[int, int]] = None
        self.last_move_at = now
        self.last_touch = now
        self.last_pat = -1e9
        self.dragging = False
        self.jump_t0: Optional[float] = None
        self.events: List[Tuple[str, int]] = []
        self.zzz_due = 0.0

    # ------------------------------------------------------------ 工具
    def pick(self, key):
        lines = (self.cfg.get("lines") or {}).get(key) or ["喵～"]
        return self.rng.choice(lines)

    def say(self, text, now=None, secs=None):
        if not text:
            return
        now = self.now if now is None else now
        secs = secs if secs else max(2.6, min(6.0, 1.1 + len(text) * 0.18))
        self.bubble = text
        self.bubble_until = now + secs

    def is_night(self, now=None):
        now = self.now if now is None else now
        hour = datetime.datetime.fromtimestamp(now).hour
        night = self.cfg.get("night") or {"start": 23, "end": 5}
        start, end = night.get("start", 23), night.get("end", 5)
        return hour >= start or hour < end if start > end else start <= hour < end

    def _set_mode(self, mode, now):
        assert mode in MODES
        self.mode = mode
        self.mode_t0 = now

    def _emit(self, kind, n=1):
        self.events.append((kind, n))

    def _clamp(self):
        b = self.bounds
        self.ax = min(max(self.ax, b.left + 40), b.right - 40)
        self.ay = min(max(self.ay, b.top + 220), b.bottom + 4)

    def set_bounds(self, bounds: Bounds):
        """拖到另一块屏幕后调用，换一套边界。"""
        self.bounds = bounds
        self._clamp()

    # ------------------------------------------------------------ 交互
    def greet(self, now=None):
        now = self.now if now is None else now
        self.say(self.pick("night") if self.is_night(now) else
                 (self.cfg.get("greet") or "你好呀，我是小布猫。"), now)

    def wake(self, now=None):
        now = self.now if now is None else now
        self._set_mode("happy", now)
        self.say(self.pick("wake"), now)

    def on_click(self, now):
        """单击：摸一下。睡着就叫醒。"""
        self.last_touch = now
        if self.mode == "sleep":
            self.wake(now)
            return
        self._set_mode("happy", now)
        self._emit("hearts", 3)
        self.say(self.pick("pet"), now)

    def on_double_click(self, now):
        self.last_touch = now
        self.jump_t0 = now
        self.say(self.pick("jump"), now)

    def begin_drag(self, now):
        self.dragging = True
        self.last_touch = now
        self._set_mode("drag", now)

    def drag_to(self, ax, ay):
        self.ax, self.ay = ax, ay

    def end_drag(self, now):
        self.dragging = False
        self.last_touch = now
        self._set_mode("happy", now)
        self._clamp()

    def try_pat(self, now):
        """鼠标在头顶停留一会儿 = 被摸头。"""
        if self.mode in ("sleep", "drag"):
            return False
        if now - self.last_pat < self.PAT_COOLDOWN:
            return False
        self.last_pat = now
        self.last_touch = now
        self._set_mode("happy", now)
        self._emit("hearts", 3)
        self.say(self.pick("pet"), now)
        return True

    def toggle_follow(self, now):
        self.following = not self.following
        self.say(self.pick("follow_on" if self.following else "follow_off"), now)
        return self.following

    def sleep_now(self, now):
        if self.mode == "sleep":
            self.wake(now)
            return False
        self._set_mode("sleep", now)
        self.say(self.pick("sleep"), now)
        return True

    def move_somewhere(self, now):
        b = self.bounds
        self.ax = self.rng.uniform(b.left + 180, max(b.left + 181, b.right - 180))
        self.ay = self.rng.uniform(b.top + 300, max(b.top + 301, b.bottom - 10))
        self._clamp()
        self._set_mode("happy", now)
        self.say(self.pick("move"), now)

    # ------------------------------------------------------------ 每帧
    def tick(self, now, cursor, dt=0.032):
        self.now = now
        self.events.clear()

        moved = self._moved(cursor)
        if moved > 6:
            self.last_move_at = now
            if self.mode == "sleep" and moved > 20:
                self.wake(now)
        self.last_cursor = cursor
        el = now - self.mode_t0

        # 打盹（sleep_after_seconds = 0 表示永远不睡）
        sleep_after = self.cfg.get("sleep_after_seconds", 150)
        sleep_after = 150 if sleep_after is None else sleep_after
        if self.mode in ("idle", "walk", "happy") and not self.dragging and sleep_after > 0:
            if now - self.last_move_at > sleep_after:
                self._set_mode("sleep", now)
                el = 0.0

        if self.mode == "happy" and el > self.HAPPY_TIME:
            self._set_mode("idle", now)
            el = 0.0

        # 走动
        if self.mode in ("idle", "walk") and not self.dragging:
            if self.following:
                dx = cursor[0] - self.ax
                if abs(dx) > self.FOLLOW_GAP:
                    self.ax += (self.FOLLOW_SPEED if dx > 0 else -self.FOLLOW_SPEED) * dt
                    self.mode = "walk"
                elif self.mode == "walk":
                    self._set_mode("idle", now)
            elif self.mode == "walk":
                if abs(self.ax - self.target_x) < 6:
                    self._set_mode("idle", now)
                    self.next_wander = now + self.rng.uniform(6, 13)
                else:
                    self.ax += (self.WALK_SPEED if self.target_x > self.ax else -self.WALK_SPEED) * dt
            elif now > self.next_wander:
                b = self.bounds
                self.target_x = min(max(self.ax + self.rng.uniform(-190, 190), b.left + 120),
                                    max(b.left + 121, b.right - 120))
                if abs(self.target_x - self.ax) < 40:
                    self.next_wander = now + self.rng.uniform(5, 9)
                else:
                    self._set_mode("walk", now)

        # 眨眼 / 抖耳朵
        if now > self.blink_at:
            self.blink_until = now + 0.13
            self.blink_at = now + self.rng.uniform(2.6, 6.5)
        if now > self.ear_at:
            self.ear_until = now + 0.35
            self.ear_at = now + self.rng.uniform(4.0, 9.0)

        # 喝水提醒
        if self.remind_on and now > self.next_remind:
            self.next_remind = now + self.cfg["water_reminder_minutes"] * 60
            self._set_mode("happy", now)
            self._emit("hearts", 4)
            self.say(self.pick("water"), now)

        # 随口搭话
        if now > self.next_chat and self.mode != "sleep":
            lo, hi = sorted(max(1, v) for v in (self.cfg.get("chat_interval_minutes") or [7, 13])[:2])
            self.next_chat = now + self.rng.uniform(lo * 60, hi * 60)
            self.say(self.pick("night") if self.is_night(now) else self.pick("idle"), now)

        if self.bubble and now > self.bubble_until:
            self.bubble = None

        # 睡觉冒 z
        if self.mode == "sleep" and now > self.zzz_due:
            self.zzz_due = now + 0.85
            self._emit("zzz", 1)

        self._clamp()

    def _moved(self, cursor):
        if self.last_cursor is None:
            return 0.0
        return abs(cursor[0] - self.last_cursor[0]) + abs(cursor[1] - self.last_cursor[1])
