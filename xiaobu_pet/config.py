# -*- coding: utf-8 -*-
"""配置：默认值、合并、加载/保存。

配置放在程序目录的 config.json，用户可以直接改，也可以用 --config 指定。
缺少的键会自动补默认值，所以老版本的配置文件不会被新版本写坏。
"""
from __future__ import annotations

import copy
import json
import os
from typing import Any, Dict

DEFAULTS: Dict[str, Any] = {
    # 形象
    "theme": "cream",            # cream | orange | black | gray
    "scale": 0.0,                # 0 = 按屏幕自动；0.6 ~ 1.6 之间有效
    # 行为
    "click_through": False,      # 一启动就完全穿透（只能从托盘关掉）
    "sleep_after_seconds": 150,  # 鼠标静止多久开始打盹
    "chat_interval_minutes": [7, 13],
    "water_reminder_minutes": 45,   # 0 = 关
    "night": {"start": 23, "end": 5},  # 夜间时段：不随机搭话，只说“早点睡”
    "skin": "",                   # skins/ 里的名字，空 = 手绘版
    "pomodoro": {"focus_minutes": 25, "break_minutes": 5, "auto_break": True},
    # 外观杂项
    "tray": True,
    "autostart": False,
    # 全局快捷键：至少带一个修饰键；留空 = 不注册
    "hotkeys": {"toggle": "Ctrl+Alt+P", "quit": "Ctrl+Alt+Q", "through": "Ctrl+Alt+O"},
    "greet": "你好呀，我是小布猫。",
    # 台词（想改成什么都行，随机挑一句）
    "lines": {
        "night": ["这么晚还不睡？", "夜深了，早点休息吧。", "熬夜会长不高的喵。"],
        "idle": ["喵～", "在呢在呢。", "别老盯着我，看屏幕。", "写代码记得存盘。",
                 "今天也辛苦了。", "摸一下就要好好干活了哦。", "我帮你看着时间。",
                 "有点困……你呢？", "喵喵喵。", "坐直一点，腰会疼的。", "这事儿不着急，慢慢来。"],
        "pet": ["呼噜呼噜……", "再摸一下。", "舒服。", "喵～", "就这一下？"],
        "jump": ["喵！", "跳一个！", "看我的！"],
        "wake": ["唔……我睡着了？", "叫我干嘛～", "醒了醒了。"],
        "water": ["起来走两步，喝口水吧～", "该喝水了，别硬扛。", "眼睛歇一下，看远处十秒。"],
        "move": ["这儿不错。"],
        "sleep": ["睡一会儿……"],
    },
}


def deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    """把 override 合并进 base 的副本（只合 dict，其它类型直接覆盖）。"""
    out = copy.deepcopy(base)
    for k, v in (override or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def default_path() -> str:
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, "config.json")


def load(path: str | None = None) -> Dict[str, Any]:
    """读配置；文件不存在或坏掉都返回默认值（并尝试写出一份默认文件）。"""
    path = os.path.abspath(path or default_path())
    cfg = copy.deepcopy(DEFAULTS)
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                cfg = deep_merge(DEFAULTS, json.load(f))
        except Exception:
            pass
    else:
        try:
            save(cfg, path)
        except Exception:
            pass
    return cfg


def save(cfg: Dict[str, Any], path: str | None = None) -> str:
    path = os.path.abspath(path or default_path())
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)
    return path
