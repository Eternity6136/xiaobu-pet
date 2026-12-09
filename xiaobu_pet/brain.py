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
class Pomodoro:
    """番茄钟：专注 N 分钟 → 休息 M 分钟。纯计时，不碰界面。"""
    focus_minutes: float = 25.0
    break_minutes: float = 5.0
    auto_break: bool = True
    phase: str = "off"          # off | focus | break
    ends_at: float = 0.0
    total: float = 0.0

    def start(self, now, phase="focus"):
        self.phase = phase
        self.total = max(1.0, (self.focus_minutes if phase == "focus"
                               else self.break_minutes) * 60.0)
        self.ends_at = now + self.total

    def stop(self):
        self.phase = "off"
        self.ends_at = 0.0
        self.total = 0.0

    def remaining(self, now):
        return max(0.0, self.ends_at - now) if self.phase != "off" else 0.0

    def progress(self, now):
        if self.phase == "off" or self.total <= 0:
            return 0.0
        return max(0.0, min(1.0, 1.0 - self.remaining(now) / self.total))

    def tick(self, now):
        """到点返回 focus_done / break_done，否则 None。"""
        if self.phase == "off" or now < self.ends_at:
            return None
        if self.phase == "focus":
            if self.auto_break:
                self.start(now, "break")
            else:
                self.stop()
            return "focus_done"
        self.stop()
        return "break_done"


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
    # 精灵相对落脚点往外伸多少（scale=1 时实测：左 76 / 右 116，尾巴摆动再加点余量）
    MARGIN = (80.0, 130.0, 212.0, 14.0)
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
        self.remind_minutes = max(0, int(cfg.get("water_reminder_minutes") or 0))
        self.remind_on = self.remind_minutes > 0
        self.next_remind = now + self.remind_minutes * 60
        self.chat_range = self._chat_range()
        self.next_chat = now + self.rng.uniform(*self.chat_range)
        self.last_cursor: Optional[Tuple[int, int]] = None
        self.last_move_at = now
        self.last_touch = now
        self.last_pat = -1e9
        self.dragging = False
        self.jump_t0: Optional[float] = None
        self.events: List[Tuple[str, int]] = []
        self.zzz_due = 0.0
        p = cfg.get("pomodoro") or {}
        self.pomo = Pomodoro(float(p.get("focus_minutes", 25) or 25),
                             float(p.get("break_minutes", 5) or 5),
                             bool(p.get("auto_break", True)))
        self.set_margins(*self.MARGIN)

    # ------------------------------------------------------------ 工具
    def _chat_range(self):
        lo, hi = (self.cfg.get("chat_interval_minutes") or [7, 13])[:2]
        lo, hi = sorted([max(1.0, float(lo)), max(1.0, float(hi))])
        return (lo * 60, hi * 60)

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
        if start <= end:
            return start <= hour < end
        return hour >= start or hour < end

    def _set_mode(self, mode, now):
        assert mode in MODES
        self.mode = mode
        self.mode_t0 = now

    def _emit(self, kind, n=1):
        self.events.append((kind, n))

    def set_margins(self, left, right, top, bottom):
        """精灵外扩尺寸（像素）。不挡住屏幕边缘就不会被裁掉。"""
        self.ml, self.mr, self.mt, self.mb = left, right, top, bottom

    def _clamp(self):
        b = self.bounds
        self.ax = min(max(self.ax, b.left + self.ml), max(b.left + self.ml, b.right - self.mr))
        self.ay = min(max(self.ay, b.top + self.mt), b.bottom + self.mb)

    def _reachable_x(self):
        """猫能站稳的横向区间（目标点必须落在这里，否则会一直原地走）。"""
        b = self.bounds
        return b.left + self.ml + 6, max(b.left + self.ml + 7, b.right - self.mr - 6)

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

    def sleep_now(self, now):
        if self.mode == "sleep":
            self.wake(now)
            return False
        self._set_mode("sleep", now)
        self.say(self.pick("sleep"), now)
        return True

    @property
    def focusing(self):
        return self.pomo.phase == "focus"

    def toggle_pomodoro(self, now):
        """开始专注 / 中途叫停。返回新的 phase。"""
        if self.pomo.phase != "off":
            self.pomo.stop()
            self.say("番茄钟停了。", now)
            return "off"
        self.pomo.start(now, "focus")
        self.say("专注 %d 分钟，我陪你。" % int(self.pomo.focus_minutes), now)
        return self.pomo.phase

    def set_reminder(self, now, on):
        """开/关喝水提醒。配置里间隔为 0 时视为关闭，返回实际状态。"""
        self.remind_on = bool(on) and self.remind_minutes > 0
        if self.remind_on:
            self.next_remind = now + self.remind_minutes * 60
        return self.remind_on

    def move_somewhere(self, now):
        b = self.bounds
        lo, hi = self._reachable_x()
        self.ax = self.rng.uniform(lo, max(lo + 1, hi))
        self.ay = self.rng.uniform(b.top + self.mt + 20,
                                   max(b.top + self.mt + 21, b.bottom - 10))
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
            if self.mode == "sleep" and moved > self.WAKE_MOVE:
                self.wake(now)
        self.last_cursor = cursor
        el = now - self.mode_t0

        # 打盹（sleep_after_seconds = 0 表示永远不睡）
        sleep_after = self.cfg.get("sleep_after_seconds", 150)
        sleep_after = 150 if sleep_after is None else sleep_after
        if (self.mode in ("idle", "walk", "happy") and not self.dragging
                and not self.focusing and sleep_after > 0):
            if now - self.last_move_at > sleep_after:
                self._set_mode("sleep", now)
                el = 0.0

        if self.mode == "happy" and el > self.HAPPY_TIME:
            self._set_mode("idle", now)
            el = 0.0

        # 自己溜达
        if self.mode in ("idle", "walk") and not self.dragging:
            if self.mode == "walk":
                if abs(self.ax - self.target_x) < 6:
                    self._set_mode("idle", now)
                    self.next_wander = now + self.rng.uniform(6, 13)
                else:
                    self.ax += (self.WALK_SPEED if self.target_x > self.ax
                                else -self.WALK_SPEED) * dt
            elif now > self.next_wander and not self.focusing:
                lo, hi = self._reachable_x()
                self.target_x = min(max(self.ax + self.rng.uniform(-190, 190), lo), hi)
                if abs(self.target_x - self.ax) < 40:
                    self.next_wander = now + self.rng.uniform(5, 9)
                else:
                    self._set_mode("walk", now)

        # 番茄钟
        ev = self.pomo.tick(now)
        if ev == "focus_done":
            self._set_mode("happy", now)
            self._emit("hearts", 5)
            self.say(("专注结束！休息 %d 分钟。" % int(self.pomo.break_minutes))
                     if self.pomo.phase == "break" else "专注结束！", now)
        elif ev == "break_done":
            self._set_mode("happy", now)
            self.say("休息好了，继续。", now)

        # 眨眼 / 抖耳朵
        if now > self.blink_at:
            self.blink_until = now + 0.13
            self.blink_at = now + self.rng.uniform(2.6, 6.5)
        if now > self.ear_at:
            self.ear_until = now + 0.35
            self.ear_at = now + self.rng.uniform(4.0, 9.0)

        # 喝水提醒
        if self.remind_on and now > self.next_remind:
            self.next_remind = now + max(1, self.remind_minutes) * 60
            self._set_mode("happy", now)
            self._emit("hearts", 4)
            self.say(self.pick("water"), now)

        # 随口搭话
        if now > self.next_chat and self.mode != "sleep" and not self.focusing:
            self.next_chat = now + self.rng.uniform(*self.chat_range)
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
