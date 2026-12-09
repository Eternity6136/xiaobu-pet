# -*- coding: utf-8 -*-
"""命令行入口。"""
from __future__ import annotations

import argparse
import ctypes
import faulthandler
import os
import sys
import time

from . import config, win32

MUTEX_NAME = "XiaoBuPet_SingleInstance"


def build_parser():
    p = argparse.ArgumentParser(
        prog="xiaobu-pet",
        description="一只住在桌面上的猫：透明、置顶、不挡鼠标；会打盹、会提醒喝水、能当番茄钟。")
    p.add_argument("-c", "--config", default=None, help="配置文件路径（默认 config.json）")
    p.add_argument("-s", "--scale", type=float, default=0.0, help="缩放 0.6~1.6，默认按屏幕自动")
    p.add_argument("-t", "--theme", default=None,
                   choices=["cream", "orange", "black", "gray"], help="毛色")
    p.add_argument("--click-through", action="store_true", help="启动就完全穿透鼠标")
    p.add_argument("--no-tray", action="store_true", help="不创建托盘图标")
    p.add_argument("--skin", default=None, help="自定义形象：skins/ 里的名字，或图片路径")
    p.add_argument("--pomodoro", action="store_true", help="启动就开一个番茄钟（时长看配置）")
    p.add_argument("--toggle", action="store_true",
                   help="开/关正在运行的小猫（没在跑就直接启动）")
    p.add_argument("--status", action="store_true", help="看看它现在有没有在跑")
    p.add_argument("--selftest", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("-v", "--version", action="store_true", help="显示版本后退出")
    return p


def _single_instance():
    try:
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateMutexW.restype = ctypes.c_void_p
        h = k32.CreateMutexW(None, False, MUTEX_NAME)
        if ctypes.get_last_error() == 183:      # ERROR_ALREADY_EXISTS
            # 互斥量可能是上一个崩掉的进程留下的，等两秒看窗口会不会出现
            for _ in range(10):
                if win32.user32.FindWindowW("XiaoBuPetWnd", None):
                    return None
                time.sleep(0.2)
        return h
    except Exception:
        return 0


def main(argv=None):
    args = build_parser().parse_args(argv)

    if args.version:
        from . import __version__
        print("xiaobu-pet", __version__)
        return 0

    win32.set_dpi_awareness()

    if args.status:
        hwnd = win32.user32.FindWindowW("XiaoBuPetWnd", None)
        print("运行中 hwnd=%s" % hwnd if hwnd else "没在运行")
        return 0
    if args.toggle and win32.post_toggle():
        return 0

    cfg = config.load(args.config)
    if args.theme:
        cfg["theme"] = args.theme
    if args.scale:
        cfg["scale"] = args.scale
    if args.click_through:
        cfg["click_through"] = True
    if args.no_tray:
        cfg["tray"] = False
    if args.skin is not None:
        cfg["skin"] = args.skin
    if cfg.get("click_through") and not cfg.get("tray", True):
        cfg["tray"] = True                       # 穿透后总得留个出口

    if not args.selftest:
        lock = _single_instance()
        if lock is None:
            print("小布猫已经在跑了。")
            return 1

    base = os.path.dirname(os.path.abspath(config.default_path()))
    try:
        # 崩溃栈单独写一个文件：faulthandler 会一直占着句柄，混在 pet.log 里就没法清理了
        _crash = open(os.path.join(base, "pet-crash.log"), "a", encoding="utf-8")
        faulthandler.enable(_crash, all_threads=True)
    except Exception:
        pass

    from .app import PetApp
    app = PetApp(cfg, cfg_path=args.config or config.default_path(),
                 scale=args.scale, selftest=args.selftest,
                 start_pomodoro=args.pomodoro)
    try:
        win32.message_loop()
    except KeyboardInterrupt:
        app.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
