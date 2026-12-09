# -*- coding: utf-8 -*-
"""自定义形象：把一张（或几张）PNG 归一化成和手绘猫同尺寸的精灵。

约定：
- `skins/` 下放 `名字.png` → 单图形象，所有状态共用这一张
- 或 `skins/名字/idle.png`、`happy.png`、`sleep.png`、`drag.png` → 分状态，缺的退回 idle
- 图会自动裁掉透明边、等比缩放到 200×205 以内、脚底对齐、水平居中
"""
from __future__ import annotations

import os
from collections import OrderedDict

from PIL import Image

from .art import CX, FEET, SPR_H, SPR_W

BOX_W, BOX_H = 200, 205
STATES = ("idle", "happy", "sleep", "drag")
EXTS = (".png", ".webp")


def skins_dir(base_dir):
    return os.path.join(base_dir, "skins")


def scan(base_dir):
    """返回 [(名字, 路径)]，目录形象在前，散装单图在后。"""
    root = skins_dir(base_dir)
    found = []
    if not os.path.isdir(root):
        return found
    for entry in sorted(os.listdir(root)):
        p = os.path.join(root, entry)
        if os.path.isdir(p):
            if any(f.lower().endswith(EXTS) for f in os.listdir(p)):
                found.append((entry, p))
        elif entry.lower().endswith(EXTS):
            found.append((os.path.splitext(entry)[0], p))
    return found


def _load_png(path):
    try:
        img = Image.open(path)
        img.draft("RGB", (2048, 2048))     # JPEG 能直接降采样解码，手机照片不至于吃掉几百 MB
        img.load()
        if max(img.size) > 2048:
            img.thumbnail((2048, 2048), Image.LANCZOS)
        return img.convert("RGBA")
    except Exception:
        return None


def _normalize(src):
    """裁透明边 + 等比缩放 + 脚底对齐。"""
    img = src.convert("RGBA")
    box = img.getbbox()
    if not box:
        return None
    img = img.crop(box)
    w, h = img.size
    k = min(BOX_W / float(w), BOX_H / float(h))
    nw, nh = max(1, int(round(w * k))), max(1, int(round(h * k)))
    if (nw, nh) != (w, h):
        img = img.resize((nw, nh), Image.LANCZOS)
    return img


class Skin:
    """加载并缓存一个自定义形象；对外只暴露 get()/margins()。"""

    MAX_CACHE = 60

    def __init__(self, path, name="自定义"):
        self.path = path
        self.name = name
        self.frames = {}
        self.cache = OrderedDict()
        self.error = None
        self.warn = None
        self._load()

    def _load(self):
        if os.path.isdir(self.path):
            base = None
            for st in STATES:
                for f in os.listdir(self.path):
                    stem, ext = os.path.splitext(f)
                    if stem.lower() == st and ext.lower() in EXTS:
                        img = _load_png(os.path.join(self.path, f))
                        if img is not None:
                            img = _normalize(img)
                        if img is not None:
                            self.frames[st] = img
                            base = base or img
                        break
            if not self.frames:
                self.error = "文件夹里没找到可用的 PNG"
                return
            if "idle" not in self.frames:
                self.frames["idle"] = base
        else:
            img = _load_png(self.path)
            if img is None:
                self.error = "读不出这张图"
                return
            img = _normalize(img)
            if img is None:
                self.error = "这张图是全透明的"
                return
            self.frames = {st: img for st in STATES}

        box = self.frames["idle"].getbbox()
        if not box:
            self.error = "形象是空的"
            return
        w, h = self.frames["idle"].size
        left = CX - w // 2
        top = FEET - h
        self._box = (left + box[0], top + box[1], left + box[2], top + box[3])
        if self.frames["idle"].getchannel("A").getextrema() == (255, 255):
            self.warn = "这张图没有透明背景，会显示成一个方块"

    @property
    def ok(self):
        return not self.error and bool(self.frames)

    def margins(self):
        """相对落脚点的外扩尺寸，交给 Brain 做屏幕留白。"""
        if not self.ok:
            return 80.0, 130.0, 212.0, 14.0
        l, t, r, b = self._box
        return (float(CX - l), float(r - CX), float(FEET - t), float(b - FEET))

    def get(self, state="idle", sx=1.0, sy=1.0, rot=0.0):
        if state not in self.frames:          # 缺的状态直接并到 idle，省一份缓存
            state = "idle"
        key = (state, round(sx, 2), round(sy, 2), round(rot))
        hit = self.cache.get(key)
        if hit is not None:
            self.cache.move_to_end(key)
            return hit
        content = self.frames[state]
        w, h = content.size
        nw, nh = max(1, int(round(w * sx))), max(1, int(round(h * sy)))
        im = content if (nw, nh) == (w, h) else content.resize((nw, nh), Image.LANCZOS)
        out = Image.new("RGBA", (SPR_W, SPR_H), (0, 0, 0, 0))
        out.alpha_composite(im, (CX - nw // 2, FEET - nh))
        if rot:
            out = out.rotate(rot, resample=Image.BICUBIC, center=(CX, FEET), expand=False)
        self.cache[key] = out
        if len(self.cache) > self.MAX_CACHE:
            self.cache.popitem(last=False)
        return out
