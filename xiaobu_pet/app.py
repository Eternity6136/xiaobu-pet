# -*- coding: utf-8 -*-
"""窗口 + 渲染 + 交互的粘合层。行为逻辑都在 brain.py 里。"""
from __future__ import annotations

import ctypes.wintypes as wt
import math
import os
import time
import traceback

from PIL import Image, ImageDraw, ImageGrab

from . import art, config, skin as skinmod, win32
from .brain import Bounds, Brain

WM_DESTROY, WM_PAINT, WM_TIMER = 0x0002, 0x000F, 0x0113
WM_MOUSEMOVE, WM_LBUTTONDOWN, WM_LBUTTONUP = 0x0200, 0x0201, 0x0202
WM_LBUTTONDBLCLK, WM_RBUTTONUP, WM_MOUSEWHEEL = 0x0203, 0x0205, 0x020A
WM_CLOSE = 0x0010

# 菜单命令（宠物菜单与托盘菜单共用）
CMD_PAT, CMD_SLEEP, CMD_WATER = 100, 102, 103
CMD_MOVE, CMD_SMALLER, CMD_BIGGER, CMD_THEME = 104, 105, 106, 107
CMD_THROUGH, CMD_AUTOSTART, CMD_QUIT, CMD_TOGGLE = 108, 109, 110, 111
CMD_POMO, CMD_SKIN, CMD_SKIN_DIR = 112, 113, 114

# 热键 id
HK_TOGGLE, HK_QUIT, HK_THROUGH = 1, 2, 3

THEME_ORDER = ["cream", "orange", "black", "gray"]

SKIN_README = """把 PNG 丢进这个文件夹，就能换掉小猫的形象。

单图：  我的猫.png
分状态：我的猫/idle.png  happy.png  sleep.png  drag.png

- 图片会自动裁掉透明边、等比缩放、脚底对齐
- 分状态时缺哪张就用 idle.png 顶替
- 放好后在猫身上右键 →「换个形象」里选
"""


class PetApp:
    CW, CH = 400, 460          # 画布尺寸
    ANCHOR = (200, 420)        # 猫的落脚点在画布中的位置
    HEAD_UP = 88               # 头心相对落脚点的高度（scale=1）
    FALLBACK_TOGGLES = ["Ctrl+Alt+P", "Ctrl+Alt+F9", "Ctrl+Shift+Alt+P", "Ctrl+Alt+Grave"]

    def __init__(self, cfg, cfg_path=None, scale=0.0, selftest=False,
                 start_pomodoro=False):
        win32.set_dpi_awareness()
        self.cfg = cfg
        self.cfg_path = cfg_path
        self.theme = cfg.get("theme", "cream")
        self.scale = self._auto_scale(scale or cfg.get("scale") or 0)
        self.cat = art.CatSprite()
        self.heart_img = art.make_heart(20)
        self.zzz_img = art.make_zzz(20)
        self.bubble_cache = {}
        self._scaled_cache = {}
        self.hearts = []           # [x, y, age]（画布坐标）
        self.zzz = []
        self.selftest_at = None
        self._hidden = False
        self._shown = False
        self._last_toggle = 0.0
        self._walk_phase = 0.0
        self._cfg_dirty = False
        self._menu_pending = None
        self._dragging = False
        self._drag_off = (0, 0)
        self._drag_moved = 0
        self._hover_since = None
        self._last_bounds_check = 0.0
        self._bbox = (0, 0, self.CW, self.CH)
        self._canvas = Image.new("RGBA", (self.CW, self.CH), (0, 0, 0, 0))
        self._timer_ms = 32
        self.last_tick = None
        self.log_path = os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), "pet.log")

        wa = win32.work_area()
        self.bounds = Bounds(*wa)
        start = (wa[2] - 240, wa[3] - 26)
        self.brain = Brain(cfg, self.bounds, start, now=time.time())
        self.skin = None
        self.skin_name = ""
        self._apply_skin(cfg.get("skin") or "", quiet=True)
        if start_pomodoro:
            self.brain.toggle_pomodoro(time.time())
        else:
            self.brain.greet()

        self.win = win32.LayeredWindow("小布猫", self.CW, self.CH,
                                       *self._win_pos(), on_message=self._on_message,
                                       class_name="XiaoBuPetWnd")
        self.tray = win32.TrayIcon(self.win.hwnd, self._icon_path(), "小布猫")
        self._msg_toggle = win32.toggle_message()
        self._msg_taskbar = win32.taskbar_created_message()
        tray_ok = self.tray.add() if cfg.get("tray", True) else None
        self.win.start_timer(32)
        self._setup_hotkeys()
        self._update_tip()
        self._sync_click_through()
        self._trim_log()
        self.log("启动 v%s pid=%d scale=%.2f theme=%s tray=%s hotkeys=%s"
                 % (__import__("xiaobu_pet").__version__, os.getpid(), self.scale,
                    self.theme, tray_ok, self.hk_ok))
        if tray_ok is False:
            self.log("托盘图标创建失败：%s" % getattr(self.tray, "icon_error", "?"))
        if selftest:
            self.selftest_at = time.perf_counter() + 2.2

    # ------------------------------------------------------------ 基础
    # ------------------------------------------------------------ 快捷键
    def _setup_hotkeys(self):
        hk = self.cfg.get("hotkeys") or {}
        self.hotkey_toggle = hk.get("toggle") or ""
        self.hotkey_quit = hk.get("quit") or ""
        self.hotkey_through = hk.get("through") or ""
        self.hk_ok = {
            "toggle": bool(self.hotkey_toggle) and
            win32.register_hotkey(self.win.hwnd, HK_TOGGLE, self.hotkey_toggle),
            "quit": bool(self.hotkey_quit) and
            win32.register_hotkey(self.win.hwnd, HK_QUIT, self.hotkey_quit),
            "through": bool(self.hotkey_through) and
            win32.register_hotkey(self.win.hwnd, HK_THROUGH, self.hotkey_through),
        }
        if self.hotkey_toggle and not self.hk_ok["toggle"]:
            for alt in self.FALLBACK_TOGGLES:
                if alt.lower() == self.hotkey_toggle.lower():
                    continue
                if win32.register_hotkey(self.win.hwnd, HK_TOGGLE, alt):
                    self.brain.say("%s 被占用了，改用 %s 开关。" % (self.hotkey_toggle, alt))
                    self.log("hotkey busy: %s -> fallback %s" % (self.hotkey_toggle, alt))
                    self.hotkey_toggle = alt
                    self.hk_ok["toggle"] = True
                    break
            else:
                self.brain.say("快捷键被占用了，双击桌面「开关小猫」也能开关。")
                self.log("hotkey busy, no fallback: %s" % self.hotkey_toggle)
        for key, hid, alts in (("quit", HK_QUIT, ("Ctrl+Alt+F10", "Ctrl+Shift+Alt+Q")),
                               ("through", HK_THROUGH, ("Ctrl+Alt+F8", "Ctrl+Shift+Alt+O"))):
            if getattr(self, "hotkey_" + key) and not self.hk_ok[key]:
                for alt in alts:
                    if win32.register_hotkey(self.win.hwnd, hid, alt):
                        self.log("%s hotkey busy: %s -> %s"
                                 % (key, getattr(self, "hotkey_" + key), alt))
                        setattr(self, "hotkey_" + key, alt)
                        self.hk_ok[key] = True
                        break

    def _on_hotkey(self, hid):
        if hid == HK_TOGGLE:
            self.toggle_visible()
        elif hid == HK_QUIT:
            self.shutdown()
        elif hid == HK_THROUGH:
            self._set_through(not self._is_through())

    def _hk_hint(self, spec):
        return "    " + spec if spec else ""

    def _toggle_label(self):
        return ("显示小猫" if self._hidden else "隐藏小猫") + self._hk_hint(self.hotkey_toggle)

    def _update_tip(self):
        if self._hidden:
            self.tray.set_tip("小布猫（已隐藏）· %s 召回" % (self.hotkey_toggle or "托盘"))
        elif self._is_through():
            self.tray.set_tip("小布猫（已穿透）· %s 开关" % (self.hotkey_toggle or "托盘"))
        else:
            self.tray.set_tip("小布猫 · %s 开关 · 右键菜单" % (self.hotkey_toggle or "点图标"))

    def _auto_scale(self, v):
        if v:
            return max(0.6, min(1.6, float(v)))
        return 1.25 if win32.user32.GetSystemMetrics(0) >= 2560 else 1.0

    def _icon_path(self):
        """图标跟着包走（pip 安装后也在），缺了就现画一个。"""
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "icon.ico")
        if not os.path.exists(path):
            try:
                os.makedirs(os.path.dirname(path), exist_ok=True)
                art.make_icon(path, self.theme)
            except Exception:
                return None
        return path

    def _win_pos(self):
        b = self.brain
        return int(b.ax - self.ANCHOR[0]), int(b.ay - self.ANCHOR[1])

    def _base_dir(self):
        return os.path.dirname(os.path.abspath(self.cfg_path or config.default_path()))

    def _pomo_label(self):
        pomo = self.brain.pomo
        if pomo.phase == "off":
            return "开始专注（%d 分钟）" % int(pomo.focus_minutes)
        left = int(pomo.remaining(time.time()))
        tag = "专注中" if pomo.phase == "focus" else "休息中"
        return "%s %02d:%02d（点此停止）" % (tag, left // 60, left % 60)

    def _resolve_skin(self, spec):
        if os.path.isabs(spec) and os.path.exists(spec):
            return spec, os.path.splitext(os.path.basename(spec.rstrip("\\/")))[0]
        for name, path in skinmod.scan(self._base_dir()):
            if name == spec:
                return path, name
        p = os.path.join(self._base_dir(), spec)
        if os.path.exists(p):
            return p, os.path.splitext(spec)[0]
        return None, spec

    def _apply_skin(self, spec, quiet=False):
        """spec 为空 = 手绘版；否则是 skins/ 里的名字或一个路径。"""
        self.skin = None
        self.skin_name = ""
        self.cfg["skin"] = ""
        if spec:
            path, name = self._resolve_skin(spec)
            if path:
                sk = skinmod.Skin(path, name)
                if sk.ok:
                    self.skin, self.skin_name = sk, name
                    self.cfg["skin"] = name
                    if sk.warn and not quiet:
                        self.brain.say(sk.warn)
                elif not quiet:
                    self.brain.say("这个形象用不了：%s" % (sk.error or "原因不明"))
                    self.log("skin failed: %s (%s)" % (path, sk.error))
            elif not quiet:
                self.brain.say("没找到形象「%s」" % spec)
        self._scaled_cache.clear()
        self._update_margins()
        if not quiet:
            self._cfg_dirty = True

    def _cycle_skin(self):
        names = [""] + [n for n, _ in skinmod.scan(self._base_dir())]
        cur = self.cfg.get("skin") or ""
        i = names.index(cur) if cur in names else 0
        self._apply_skin(names[(i + 1) % len(names)])
        self.brain.say("换成%s了。" % (self.skin_name or "手绘版"))

    def _open_skins_dir(self):
        d = skinmod.skins_dir(self._base_dir())
        try:
            os.makedirs(d, exist_ok=True)
            readme = os.path.join(d, "说明.txt")
            if not os.path.exists(readme):
                with open(readme, "w", encoding="utf-8") as f:
                    f.write(SKIN_README)
            os.startfile(d)
        except Exception:
            self.log(traceback.format_exc())
            self.brain.say("打不开形象文件夹。")

    def _update_margins(self):
        """猫的落脚点离屏幕边要留够距离，否则尾巴会被裁掉。"""
        s = self.scale
        if self.skin and self.skin.ok:
            l, r, t, b = self.skin.margins()
            self.brain.set_margins(l * s + 4, r * s + 4, t * s + 6, b * s)
        else:
            self.brain.set_margins(80 * s + 4, 130 * s + 4, 212 * s + 6, 14 * s)

    def _save_config(self):
        """只回写自己改过的两项，别覆盖用户手改的台词和配置。"""
        if not self.cfg_path or not self._cfg_dirty:
            return
        try:
            disk = config.load(self.cfg_path)
            disk["scale"] = self.scale
            disk["theme"] = self.theme
            disk["skin"] = self.cfg.get("skin") or ""
            config.save(disk, self.cfg_path)
        except Exception:
            self.log(traceback.format_exc())

    def _trim_log(self):
        """日志超过 256KB 就砍掉旧的，避免长期挂着越长越大。"""
        try:
            if os.path.getsize(self.log_path) > 262144:
                with open(self.log_path, "r", encoding="utf-8", errors="replace") as f:
                    tail = f.readlines()[-200:]
                with open(self.log_path, "w", encoding="utf-8") as f:
                    f.writelines(tail)
        except Exception:
            pass

    def log(self, msg):
        try:
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(time.strftime("[%H:%M:%S] ") + msg + "\n")
        except Exception:
            pass

    # ------------------------------------------------------------ 消息
    def _on_message(self, hwnd, msg, wp, lp):
        if msg == WM_TIMER:
            self.tick()
            return True
        if msg == WM_PAINT:
            win32.user32.ValidateRect(hwnd, None)
            return True
        if msg == WM_LBUTTONDOWN:
            self._drag_start()
            return True
        if msg == WM_MOUSEMOVE:
            if self._dragging:
                self._drag_move()
            return True
        if msg == WM_LBUTTONUP:
            self._drag_end()
            return True
        if msg == WM_LBUTTONDBLCLK:
            self.brain.on_double_click(time.time())
            return True
        if msg == WM_RBUTTONUP:
            self._menu_pending = "pet"
            return True
        if msg == WM_MOUSEWHEEL:
            d = (wp >> 16) & 0xFFFF
            d = d - 0x10000 if d > 0x7FFF else d
            self.set_scale(self.scale + (0.1 if d > 0 else -0.1))
            return True
        if msg == win32.WM_TRAY:
            if lp == WM_RBUTTONUP:
                self._menu_pending = "tray"
            elif lp in (WM_LBUTTONUP, WM_LBUTTONDBLCLK):
                self.toggle_visible()          # 点一下图标就开关，不用进菜单
            return True
        if msg == self._msg_taskbar:
            # 资源管理器重启后托盘图标会消失，这里补回来
            self.tray.readd()
            self._update_tip()
            return True
        if msg == self._msg_toggle:
            self.toggle_visible()
            return True
        if msg == win32.WM_HOTKEY:
            self._on_hotkey(int(wp))
            return True
        if msg == WM_CLOSE:
            self.shutdown()
            return True
        if msg == WM_DESTROY:
            win32.user32.KillTimer(hwnd, 1)
            win32.user32.PostQuitMessage(0)
            return True
        return False

    # ------------------------------------------------------------ 拖拽
    def _drag_start(self):
        x, y = self._win_pos()
        cx, cy = win32.cursor_pos()
        self._drag_off = (cx - x, cy - y)
        self._drag_moved = 0
        self._dragging = True
        win32.user32.SetCapture(self.win.hwnd)
        self.brain.begin_drag(time.time())

    def _drag_move(self):
        cx, cy = win32.cursor_pos()
        nx, ny = cx - self._drag_off[0], cy - self._drag_off[1]
        px, py = self._win_pos()
        self._drag_moved += abs(nx - px) + abs(ny - py)
        self.brain.drag_to(nx + self.ANCHOR[0], ny + self.ANCHOR[1])

    def _drag_end(self):
        win32.user32.ReleaseCapture()
        if not self._dragging:
            return
        self._dragging = False
        now = time.time()
        if self._drag_moved < 8:
            self.brain.on_click(now)
        else:
            self.brain.end_drag(now)
            self._check_bounds(force=True)

    # ------------------------------------------------------------ 菜单
    def _pet_menu_items(self):
        br = self.brain
        return [
            ("摸摸头", CMD_PAT, False, True),
            ("去睡觉" if br.mode != "sleep" else "叫醒它", CMD_SLEEP, False, True),
            ("提醒我喝水", CMD_WATER, br.remind_on, br.remind_minutes > 0),
            None,
            ("换个地方待着", CMD_MOVE, False, True),
            ("小一点", CMD_SMALLER, False, self.scale > 0.62),
            ("大一点", CMD_BIGGER, False, self.scale < 1.58),
            ("换个毛色", CMD_THEME, False, True),
            None,
            (self._pomo_label(), CMD_POMO, self.brain.pomo.phase != "off", True),
            ("换个形象" + ("：" + self.skin_name if self.skin_name else "：手绘版"),
             CMD_SKIN, False, True),
            ("打开形象文件夹", CMD_SKIN_DIR, False, True),
            None,
            ("鼠标穿透" + self._hk_hint(self.hotkey_through), CMD_THROUGH,
             self._is_through(), True),
            ("开机自启", CMD_AUTOSTART, win32.get_autostart(), True),
            None,
            ("退出" + self._hk_hint(self.hotkey_quit), CMD_QUIT, False, True),
        ]

    def _tray_menu_items(self):
        br = self.brain
        return [
            (self._toggle_label(), CMD_TOGGLE, False, True),
            None,
            ("去睡觉" if br.mode != "sleep" else "叫醒它", CMD_SLEEP, False, True),
            ("提醒我喝水", CMD_WATER, br.remind_on, br.remind_minutes > 0),
            ("鼠标穿透", CMD_THROUGH, self._is_through(), True),
            ("开机自启", CMD_AUTOSTART, win32.get_autostart(), True),
            None,
            ("退出" + self._hk_hint(self.hotkey_quit), CMD_QUIT, False, True),
        ]

    def _is_through(self):
        ex = win32.user32.GetWindowLongPtrW(self.win.hwnd, win32.GWL_EXSTYLE)
        return bool(ex & win32.WS_EX_TRANSPARENT)

    def _show_menu(self, kind):
        x, y = win32.cursor_pos()
        items = self._pet_menu_items() if kind == "pet" else self._tray_menu_items()
        rows = [it if it else (None, 0, False, True) for it in items]
        cmd = win32.popup_menu(self.win.hwnd, rows, x, y)
        if cmd:
            self._handle_command(cmd)

    def _handle_command(self, cmd):
        now = time.time()
        br = self.brain
        if cmd == CMD_PAT:
            br.on_click(now)
        elif cmd == CMD_SLEEP:
            br.sleep_now(now)
        elif cmd == CMD_WATER:
            on = br.set_reminder(now, not br.remind_on)
            br.say("每 %d 分钟提醒你喝水。" % br.remind_minutes if on else "那就不提醒了。", now)
        elif cmd == CMD_MOVE:
            br.move_somewhere(now)
            self._check_bounds(force=True)
        elif cmd in (CMD_SMALLER, CMD_BIGGER):
            self.set_scale(self.scale + (0.1 if cmd == CMD_BIGGER else -0.1))
        elif cmd == CMD_THEME:
            i = THEME_ORDER.index(self.theme) if self.theme in THEME_ORDER else 0
            self.theme = THEME_ORDER[(i + 1) % len(THEME_ORDER)]
            self.cfg["theme"] = self.theme
            self._cfg_dirty = True
            self.bubble_cache.clear()
            self._scaled_cache.clear()
            br.say("换身新毛。", now)
        elif cmd == CMD_POMO:
            br.toggle_pomodoro(now)
        elif cmd == CMD_SKIN:
            self._cycle_skin()
        elif cmd == CMD_SKIN_DIR:
            self._open_skins_dir()
        elif cmd == CMD_THROUGH:
            self._set_through(not self._is_through())
        elif cmd == CMD_AUTOSTART:
            ok = win32.set_autostart(not win32.get_autostart())
            br.say("开机我自己出来。" if ok and win32.get_autostart() else "不自启了。", now)
        elif cmd == CMD_TOGGLE:
            self.toggle_visible()
        elif cmd == CMD_QUIT:
            self.shutdown()

    def _set_through(self, on, hint=True):
        self.win.set_click_through(on)
        if on and not self.tray._added:
            self.tray.add()
        self._update_tip()
        if hint:
            if on:
                self.brain.say("穿透了：%s 恢复，或右键托盘图标。"
                               % (self.hotkey_through or "再点一次菜单"), secs=8)
            else:
                self.brain.say("又能摸到我了。")

    def _sync_click_through(self):
        if self.cfg.get("click_through"):
            self._set_through(True, hint=False)
            self.brain.say("当前是穿透模式，%s 可以恢复。"
                           % (self.hotkey_through or "从托盘菜单点一下"))

    def toggle_visible(self):
        now = time.time()
        if now - self._last_toggle < 0.3:      # 防止托盘图标被连点两下又切回去
            return
        self._last_toggle = now
        self._hidden = not self._hidden
        if self._hidden:
            self.win.show(False)
            self.win.stop_timer()
        else:
            self.win.show(True)
            self.win.start_timer(self._timer_ms)
        self._update_tip()

    def set_scale(self, v):
        self.scale = max(0.6, min(1.6, round(v, 2)))
        self.cfg["scale"] = self.scale
        self._cfg_dirty = True
        self._update_margins()

    # ------------------------------------------------------------ 每帧
    def tick(self):
        t = time.perf_counter()
        dt = 0.032 if self.last_tick is None else min(0.06, t - self.last_tick)
        self.last_tick = t
        now = time.time()

        if self.selftest_at and t > self.selftest_at:
            self._finish_selftest()
            return

        if self.brain.mode == "sleep":
            want = 60          # 睡着了没什么可画，省点电
        elif self.brain.mode in ("walk", "happy", "drag"):
            want = 25
        else:
            want = 40
        if want != self._timer_ms:
            self._timer_ms = want
            self.win.start_timer(want)

        try:
            cursor = win32.cursor_pos()
            if now - self._last_bounds_check > 1.0:
                self._last_bounds_check = now
                self._check_bounds()
            self.brain.tick(now, cursor, dt)
            self._drain_events()
            self._check_hover(now, cursor)
            self._render(t, dt, now)
        except Exception:
            self.log(traceback.format_exc())

        if self._menu_pending:
            kind, self._menu_pending = self._menu_pending, None
            self._show_menu(kind)

    def _check_bounds(self, force=False):
        """跟着窗口走：拖到第二块屏幕后，闲逛范围也跟着换。"""
        wa = win32.work_area(self.win.hwnd)
        if force or wa != (self.bounds.left, self.bounds.top,
                           self.bounds.right, self.bounds.bottom):
            self.bounds = Bounds(*wa)
            self.brain.set_bounds(self.bounds)

    def _drain_events(self):
        y_off = self.ANCHOR[1] - art.FEET * self.scale
        for kind, n in self.brain.events:
            if kind == "hearts":
                for _ in range(n):
                    self.hearts.append([self.ANCHOR[0] + self.brain.rng.uniform(-34, 34),
                                        y_off + self.brain.rng.uniform(6, 26), 0.0])
            elif kind == "zzz":
                self.zzz.append([self.ANCHOR[0] + 34 * self.scale,
                                 self.ANCHOR[1] - 128 * self.scale, 0.0])
        self.brain.events.clear()

    def _check_hover(self, now, cursor):
        """鼠标在头顶停住 = 被摸头。"""
        hx = self.brain.ax
        hy = self.brain.ay - self.HEAD_UP * self.scale
        inside = ((cursor[0] - hx) ** 2 + (cursor[1] - hy) ** 2) < (58 * self.scale) ** 2
        if not inside:
            self._hover_since = None
            return
        if self._hover_since is None:
            self._hover_since = now
        elif now - self._hover_since > 1.0:
            if self.brain.try_pat(now):
                self._hover_since = now + 8

    # ------------------------------------------------------------ 画面
    def _bubble_img(self, text):
        fs = max(15, int(round(13 * self.scale)) + 3)
        key = (text, fs)
        img = self.bubble_cache.get(key)
        if img is None:
            img = art.make_bubble(text, fs=fs, theme=self.theme)
            if len(self.bubble_cache) > 60:
                self.bubble_cache.clear()
            self.bubble_cache[key] = img
        return img

    def _scaled(self, sprite, s):
        size = (int(sprite.width * s), int(sprite.height * s))
        key = id(sprite)
        hit = self._scaled_cache.get(key)
        if hit is not None and hit[0] is sprite and hit[1].size == size:
            return hit[1]
        if len(self._scaled_cache) > 32:
            self._scaled_cache.clear()
        out = sprite.resize(size, Image.LANCZOS)
        self._scaled_cache[key] = (sprite, out)
        return out

    def _render(self, t, dt, now):
        br = self.brain
        s = self.scale
        x_off = int(self.ANCHOR[0] - art.CX * s)
        y_off = int(self.ANCHOR[1] - art.FEET * s)

        mx, my = br.last_cursor or (br.ax, br.ay - 120 * s)
        look = (max(-1.0, min(1.0, (mx - br.ax) / 260.0)),
                max(-1.0, min(1.0, (my - (br.ay - 120 * s)) / 260.0)))
        if br.mode == "sleep":
            look = (0.0, 0.45)

        tail = math.sin(t * 1.9)
        dy = 0.0
        sx = sy = 1.0
        rot = 0.0
        state = br.mode

        if state == "walk":
            self._walk_phase = (self._walk_phase + dt * 5.5) % 1.0
            ph = self._walk_phase
            dy = -abs(math.sin(ph * math.pi)) * 7.0
            sy = 1.0 + 0.035 * math.sin(ph * math.pi * 2)
            tail = math.sin(t * 5.0)
        elif state == "happy":
            # 挤压参数只取 6 档，精灵缓存才不会被连续值打爆
            k = round(min(1.0, (now - br.mode_t0) / 0.28) * 5) / 5
            sy = 1.0 - 0.075 * math.sin(k * math.pi)
            sx = 1.0 + 0.055 * math.sin(k * math.pi)
            dy = -abs(math.sin(t * 9.0)) * 2.5
            tail = 0.8 * math.sin(k * math.pi * 2)
        elif state == "sleep":
            br2 = math.sin(t * 1.25)
            sy = 1.0 + 0.012 * br2
            sx = 1.0 - 0.008 * br2
            tail = 0.15 + math.sin(t * 0.8) * 0.1
        elif state == "drag":
            rot = math.sin(t * 5.2) * 7.0
            sy, sx = 1.06, 0.97
            tail = 0.6
            look = (0.0, -0.85)
        else:
            # 呼吸用贴图位移做，不进精灵缓存键，几乎零成本
            dy = math.sin(t * 1.7) * 1.3

        if br.jump_t0 is not None:
            jt = now - br.jump_t0
            if jt < 0.44:
                k = jt / 0.44
                dy = -math.sin(k * math.pi) * 34.0
                sy = 1.0 + 0.10 * math.sin(k * math.pi)
                sx = 1.0 - 0.06 * math.sin(k * math.pi)
            else:
                br.jump_t0 = None

        blink = 1.0 if now < br.blink_until else 0.0
        ear = 0.0
        if now < br.ear_until:
            ear = 0.5 + 0.5 * math.cos((br.ear_until - now) * 40.0)

        if self.skin and self.skin.ok:
            sprite = self.skin.get(state, sx=sx, sy=sy, rot=rot)
        else:
            sprite = self.cat.get(state=state, theme=self.theme, eye=look, blink=blink,
                                  tail=tail, ear=ear, dy=0.0, sx=sx, sy=sy, rot=rot)
        if abs(s - 1.0) > 0.01:
            sprite = self._scaled(sprite, s)

        frame = self._canvas
        frame.paste((0, 0, 0, 0), self._bbox)      # 只清上一帧画过的地方

        # 番茄钟进度环画在脚底下，先画再贴猫，才像踩着它
        pomo = br.pomo
        if pomo.phase != "off":
            cx, cy = self.ANCHOR[0], self.ANCHOR[1] - 10
            rx, ry = 94 * s, 26 * s
            box = (cx - rx, cy - ry, cx + rx, cy + ry)
            w = max(3, int(3 * s))
            color = ((226, 96, 82, 215) if pomo.phase == "focus"
                     else (92, 172, 120, 205))
            dd = ImageDraw.Draw(frame)
            # 底槽用中性灰，深色和浅色壁纸上都看得见；进度从 12 点方向顺时针走
            dd.ellipse(box, outline=(132, 128, 138, 120), width=w)
            dd.arc(box, 270, 270 + 360 * pomo.progress(now), fill=color, width=w)

        frame.alpha_composite(sprite, (x_off, int(y_off + dy)))

        if br.bubble:
            b = self._bubble_img(br.bubble)
            bx = int(self.CW / 2 - b.width / 2)
            by = int(y_off + dy - 4 - b.height + 6)
            frame.alpha_composite(b, (max(2, bx), max(2, by)))

        alive = []
        for hx, hy, age in self.hearts:
            age += dt
            if age > 1.6:
                continue
            img = self.heart_img
            al = int(255 * max(0.0, min(1.0, 1.6 - age)))
            if al < 255:
                img = img.copy()
                img.putalpha(img.getchannel("A").point(lambda v: v * al // 255))
            frame.alpha_composite(img, (int(hx), int(hy - age * 46)))
            alive.append([hx, hy, age])
        self.hearts = alive

        alive = []
        for zx, zy, age in self.zzz:
            age += dt
            if age > 2.4:
                continue
            img = self.zzz_img.copy()
            al = int(235 * max(0.0, min(1.0, 2.4 - age)))
            img.putalpha(img.getchannel("A").point(lambda v: v * al // 255))
            frame.alpha_composite(img, (int(zx + age * 14), int(zy - age * 26)))
            alive.append([zx, zy, age])
        self.zzz = alive

        raw = frame.getbbox()
        if not raw:
            return
        G = 32
        bbox = (max(0, raw[0] // G * G), max(0, raw[1] // G * G),
                min(self.CW, -(-raw[2] // G) * G), min(self.CH, -(-raw[3] // G) * G))
        self._bbox = bbox
        crop = frame.crop(bbox)
        x, y = self._win_pos()
        self.win.present(crop, x + bbox[0], y + bbox[1])
        if not self._shown:
            self.win.show(True)
            self._shown = True

    # ------------------------------------------------------------ 生命周期
    def shutdown(self):
        self.log("退出 pid=%d" % os.getpid())
        if self.win.hwnd:
            for hid in (HK_TOGGLE, HK_QUIT, HK_THROUGH):
                win32.unregister_hotkey(self.win.hwnd, hid)
        try:
            self.tray.remove()
        except Exception:
            pass
        self._save_config()
        self.win.stop_timer()
        self.win.close()

    # ------------------------------------------------------------ 自检
    def _finish_selftest(self):
        self.selftest_at = None
        try:
            x, y = self._win_pos()
            shot = ImageGrab.grab(bbox=(x, y, x + self.CW, y + self.CH))
            shot.save(os.path.join(os.path.dirname(self.log_path), "selftest_screen.png"))
            out = ["pos=(%d,%d)" % (x, y), "scale=%.2f" % self.scale,
                   "bbox=%s" % (self._bbox,), "mode=%s" % self.brain.mode,
                   "tray=%s" % self.tray._added]
            for name, pt in (("corner", (x + 8, y + 8)),
                             ("body", (x + self.ANCHOR[0], y + self.ANCHOR[1] - 90))):
                h = win32.user32.WindowFromPoint(wt.POINT(*pt))
                out.append("WindowFromPoint %-6s -> %s" % (name, "self" if h == self.win.hwnd else "other"))
            with open(os.path.join(os.path.dirname(self.log_path), "selftest.txt"),
                      "w", encoding="utf-8") as f:
                f.write("\n".join(out))
            print("\n".join(out))
        except Exception:
            self.log(traceback.format_exc())
        self.shutdown()
