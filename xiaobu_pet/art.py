# -*- coding: utf-8 -*-
"""绘图内核：一只圆滚滚的猫，全部由 Pillow 现画（3 倍超采样后缩小）。

没有图片资源，换毛色只是换一组色值；想加新配色，往 THEMES 里塞一条就行。
"""
from __future__ import annotations

import math
from collections import OrderedDict

from PIL import Image, ImageDraw, ImageFont

SPR_W, SPR_H = 240, 220      # 精灵画布
CX, FEET = 100, 208          # 身体中轴 x / 脚底 y
SS = 3                       # 超采样倍数

FONT_CANDIDATES = [
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\segoeui.ttf",
    "/System/Library/Fonts/PingFang.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
]
FONT_BOLD_CANDIDATES = [
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\segoeuib.ttf",
    "/System/Library/Fonts/PingFang.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
]

THEMES = {
    "cream": dict(fur=(247, 196, 128), fur_dk=(228, 158, 84), cream=(255, 242, 224),
                  pink=(242, 150, 150), eye=(54, 41, 36), outline=(74, 58, 48)),
    "orange": dict(fur=(238, 158, 92), fur_dk=(210, 122, 60), cream=(255, 236, 214),
                   pink=(240, 144, 144), eye=(52, 38, 32), outline=(72, 50, 36)),
    "black": dict(fur=(98, 94, 104), fur_dk=(76, 72, 82), cream=(232, 228, 236),
                  pink=(232, 140, 158), eye=(240, 206, 96), outline=(32, 30, 38)),
    "gray": dict(fur=(198, 198, 206), fur_dk=(170, 170, 182), cream=(250, 248, 246),
                 pink=(238, 152, 156), eye=(56, 50, 50), outline=(72, 70, 78)),
}


def palette(name):
    p = dict(THEMES.get(name, THEMES["cream"]))
    r, g, b = p["pink"]
    p["blush"] = (r, g, b, 70)
    p["alpha"] = 255
    return p


def _font(size, bold=False):
    for path in (FONT_BOLD_CANDIDATES if bold else FONT_CANDIDATES):
        try:
            return ImageFont.truetype(path, int(size))
        except Exception:
            continue
    try:
        return ImageFont.truetype("arial.ttf", int(size))
    except Exception:
        return ImageFont.load_default()


# ---------------------------------------------------------------- 几何小工具
def _rot(p, c, deg):
    a = math.radians(deg)
    dx, dy = p[0] - c[0], p[1] - c[1]
    return (c[0] + dx * math.cos(a) - dy * math.sin(a),
            c[1] + dx * math.sin(a) + dy * math.cos(a))


def _bez(p0, p1, p2, n=18):
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        out.append((u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0],
                    u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]))
    return out


def _scale_poly(pts, f):
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    return [(cx + (x - cx) * f, cy + (y - cy) * f) for x, y in pts]


def overlay(img, draw_fn, S, sx, sy, dy):
    """在独立透明层上画半透明细节，再合成回去。

    直接往 RGBA 上画半透明颜色是“替换”而不是“混合”，会留下半透明的洞
    （深色壁纸上肉眼可见），所以腮红、胡须这类必须走这一层。
    """
    deco = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw_fn(Pen(ImageDraw.Draw(deco), S, sx, sy, dy))
    return Image.alpha_composite(img, deco)


class Pen:
    """把精灵坐标（脚底为原点、可挤压）映射到超采样画布。"""

    def __init__(self, draw, S, sx, sy, dy):
        self.d, self.S, self.sx, self.sy, self.dy = draw, S, sx, sy, dy

    def p(self, x, y):
        X = CX + (x - CX) * self.sx
        Y = FEET + (y - FEET) * self.sy + self.dy
        return (X * self.S, Y * self.S)

    def box(self, b):
        x0, y0, x1, y1 = b
        a, c = self.p(x0, y0), self.p(x1, y1)
        return (min(a[0], c[0]), min(a[1], c[1]), max(a[0], c[0]), max(a[1], c[1]))

    def pts(self, ps):
        return [self.p(*q) for q in ps]

    def ellipse(self, b, **kw):
        if "width" in kw:
            kw["width"] = max(1, int(round(kw["width"] * self.S)))
        self.d.ellipse(self.box(b), **kw)

    def poly(self, ps, **kw):
        self.d.polygon(self.pts(ps), **kw)

    def line(self, ps, w, fill):
        q = self.pts(ps)
        wpx = max(1, int(round(w * self.S)))
        if len(q) >= 3:
            self.d.line(q, fill=fill, width=wpx, joint="curve")
        else:
            self.d.line(q, fill=fill, width=wpx)

    def arc(self, b, s, e, w, fill):
        self.d.arc(self.box(b), s, e, fill=fill, width=max(1, int(round(w * self.S))))


# ---------------------------------------------------------------- 画猫
def draw_cat(state="idle", t=0.0, eye=(0.0, 0.0), blink=0.0, tail=0.0,
             ear=0.0, dy=0.0, sx=1.0, sy=1.0, rot=0.0, theme="cream"):
    pal = palette(theme)
    fur, fur_dk = pal["fur"], pal["fur_dk"]
    cream, pink, blush = pal["cream"], pal["pink"], pal["blush"]
    eye_c, outline = pal["eye"], pal["outline"]
    white = (255, 255, 255, 255)

    S = SS
    img = Image.new("RGBA", (SPR_W * S, SPR_H * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    P = Pen(d, S, sx, sy, dy)
    ow = 4.0

    # 尾巴：锥形，一串半径渐变的圆，摆动 = 控制点绕根部旋转
    base = (150, 190)
    p1 = _rot((214, 196), base, tail * 9.0)
    p2 = _rot((200, 122), base, tail * 9.0)
    spine = _bez(base, p1, p2, 18)

    def tail_r(i):
        return 13.0 - 5.6 * (i / (len(spine) - 1))

    for i, (x, y) in enumerate(spine):
        r = tail_r(i) + ow
        P.ellipse((x - r, y - r, x + r, y + r), fill=outline)

    # 耳朵（先算好，剪影一起画）
    l_ear = [(44, 46), (35, 3), (95, 21)]
    r_ear = [(156, 46), (165, 3), (105, 21)]
    l_ear = [_rot(q, (66, 34), -7 * ear) for q in l_ear]
    r_ear = [_rot(q, (134, 34), 7 * ear) for q in r_ear]

    # 剪影：先整体描边，再上色，只留外轮廓
    P.ellipse((28 - ow, 92 - ow, 172 + ow, 212 + ow), fill=outline)
    P.poly(_scale_poly(l_ear, 1.16), fill=outline)
    P.poly(_scale_poly(r_ear, 1.16), fill=outline)
    P.ellipse((42 - ow, 26 - ow, 158 + ow, 142 + ow), fill=outline)

    for i, (x, y) in enumerate(spine):
        r = tail_r(i)
        P.ellipse((x - r, y - r, x + r, y + r), fill=fur)
    P.ellipse((28, 92, 172, 212), fill=fur)                    # 身体
    P.ellipse((46, 130, 154, 210), fill=cream)                 # 肚皮
    P.poly(l_ear, fill=fur)                                    # 耳
    P.poly(r_ear, fill=fur)
    P.ellipse((42, 26, 158, 142), fill=fur)                    # 头
    P.poly(_scale_poly(l_ear, 0.58), fill=pink)                # 耳内侧
    P.poly(_scale_poly(r_ear, 0.58), fill=pink)

    # 下巴线 + 腮红（半透明，走独立图层）
    def _blush(DD):
        DD.arc((46, 30, 154, 138), 34, 146, 2.8,
               (max(0, fur_dk[0] - 8), max(0, fur_dk[1] - 12), max(0, fur_dk[2] - 16), 165))
        DD.ellipse((54, 96, 82, 114), fill=blush)
        DD.ellipse((118, 96, 146, 114), fill=blush)

    img = overlay(img, _blush, S, sx, sy, dy)
    d = ImageDraw.Draw(img)
    P = Pen(d, S, sx, sy, dy)

    # 额头虎斑
    P.line([(88, 34), (86, 48)], 4.0, fur_dk)
    P.line([(100, 30), (100, 46)], 4.0, fur_dk)
    P.line([(112, 34), (114, 48)], 4.0, fur_dk)

    # 肩上的虎斑
    P.line([(40, 116), (56, 124)], 4.5, fur_dk)
    P.line([(34, 136), (50, 144)], 4.5, fur_dk)

    # 前爪
    for px in (72, 128):
        P.ellipse((px - 17, 186, px + 17, 212), fill=cream, outline=outline, width=3.2)
        P.line([(px - 6, 198), (px - 6, 209)], 2.2, (219, 189, 158, 255) if theme != "black" else (150, 146, 156, 255))
        P.line([(px + 6, 198), (px + 6, 209)], 2.2, (219, 189, 158, 255) if theme != "black" else (150, 146, 156, 255))

    # 五官
    ex, ey = eye
    eox, eoy = ex * 3.4, ey * 2.4

    if state == "sleep" or blink >= 0.6:
        kind = "sleep" if state == "sleep" else "blink"
        for cx in (80, 120):
            if kind == "sleep":
                P.arc((cx - 12, 82, cx + 12, 98), 20, 160, 3.6, eye_c)
            else:
                P.arc((cx - 12, 78, cx + 12, 94), 200, 340, 3.6, eye_c)
    elif state == "happy":
        for cx in (80, 120):
            P.arc((cx - 13, 80, cx + 13, 100), 200, 340, 4.2, eye_c)
    else:
        for cx in (80, 120):
            x = cx + eox
            y = 88 + eoy
            P.ellipse((x - 9, y - 12, x + 9, y + 12), fill=eye_c)
            P.ellipse((x - 6.5, y - 10, x - 0.5, y - 2.5), fill=white)

    P.poly([(94, 101), (106, 101), (100, 109)], fill=pink)
    P.line([(100, 109), (100, 113)], 2.2, (150, 110, 105, 255))

    if state == "happy":
        P.arc((86, 108, 100, 122), 0, 180, 3.4, outline)
        P.arc((100, 108, 114, 122), 0, 180, 3.4, outline)
    elif state == "talk":
        P.ellipse((90, 110, 110, 124), fill=(120, 66, 62, 255))
        P.ellipse((94, 116, 106, 124), fill=pink)
    elif state != "sleep":
        P.arc((88, 108, 100, 118), 0, 180, 3.0, outline)
        P.arc((100, 108, 112, 118), 0, 180, 3.0, outline)

    # 胡须 + 眼睛次高光（同样是半透明）
    def _whiskers(DD):
        for sign in (-1, 1):
            bx = 100 + sign * 32
            for (dx1, dy1, dx2, dy2) in ((4, -7, 27, -13), (4, 1, 30, 1), (4, 9, 26, 15)):
                DD.line([(bx + sign * dx1, 100 + dy1), (bx + sign * dx2, 100 + dy2)],
                        1.8, (146, 112, 90, 150) if theme != "black" else (200, 196, 206, 130))
        if state not in ("sleep", "happy") and blink < 0.6:
            for cx in (80, 120):
                x, y = cx + eox, 88 + eoy
                DD.ellipse((x + 1.5, y + 2.5, x + 6.0, y + 8.0), fill=(255, 255, 255, 120))

    img = overlay(img, _whiskers, S, sx, sy, dy)

    if rot:
        img = img.rotate(rot, resample=Image.BICUBIC, center=(CX * S, FEET * S), expand=False)
    return img.resize((SPR_W, SPR_H), Image.BOX)   # 3 倍整数降采样，BOX 又快又准


class CatSprite:
    """带 LRU 缓存的精灵渲染器：同一个姿势只画一次。"""

    MAX = 120

    def __init__(self):
        self.cache = OrderedDict()

    def get(self, **kw):
        key = (kw.get("state", "idle"), kw.get("theme", "cream"),
               round(kw.get("eye", (0, 0))[0] * 2) / 2,
               round(kw.get("eye", (0, 0))[1] * 2) / 2, round(kw.get("blink", 0)),
               round(kw.get("tail", 0) * 2) / 2, round(kw.get("ear", 0)),
               round(kw.get("sx", 1), 2), round(kw.get("sy", 1), 2),
               round(kw.get("rot", 0) / 2) * 2)
        img = self.cache.get(key)
        if img is not None:
            self.cache.move_to_end(key)
            return img
        img = draw_cat(**kw)
        self.cache[key] = img
        if len(self.cache) > self.MAX:
            self.cache.popitem(last=False)
        return img


# ---------------------------------------------------------------- UI 元素
def make_bubble(text, maxw=214, fs=16, theme="cream"):
    pal = palette(theme)
    S = 2
    f = _font(fs * S)
    lines, cur = [], ""
    for ch in text:
        if ch == "\n":
            lines.append(cur)
            cur = ""
            continue
        if f.getlength(cur + ch) > maxw * S:
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    lines.append(cur)
    lines = [ln for ln in lines if ln] or [""]
    lh = int(fs * 1.45)
    tw = max(int(f.getlength(ln)) for ln in lines) // S
    bw = tw + 30
    bh = lh * len(lines) + 20

    pad = 8 * S
    W, H = (bw + 20) * S, (bh + 16) * S
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    bx0, by0, bx1, by1 = pad, pad, W - pad, H - pad - 10 * S
    d.rounded_rectangle((bx0, by0, bx1, by1), radius=13 * S,
                        fill=(255, 253, 248, 246), outline=pal["outline"], width=3 * S)
    mid = (bx0 + bx1) // 2
    d.polygon([(mid - 7 * S, by1 - 2), (mid + 7 * S, by1 - 2), (mid - 1 * S, by1 + 10 * S)],
              fill=(255, 253, 248, 246))
    d.line([(mid - 7 * S, by1), (mid - 1 * S, by1 + 10 * S), (mid + 7 * S, by1)],
           fill=pal["outline"], width=3 * S)

    for i, ln in enumerate(lines):
        ty = by0 + 10 * S + i * lh * S
        d.text((W // 2, ty + lh * S // 2), ln, font=f, fill=(62, 48, 42, 255), anchor="mm")
    return img.resize((W // S, H // S), Image.LANCZOS)


def make_heart(size=22):
    S = 4
    W = size * S
    img = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    r = W * 0.26
    d.ellipse((W * 0.06, W * 0.10, W * 0.06 + 2 * r, W * 0.10 + 2 * r), fill=(244, 110, 128, 255))
    d.ellipse((W * 0.94 - 2 * r, W * 0.10, W * 0.94, W * 0.10 + 2 * r), fill=(244, 110, 128, 255))
    d.polygon([(W * 0.06, W * 0.10 + r * 1.05), (W * 0.94, W * 0.10 + r * 1.05), (W * 0.5, W * 0.94)],
              fill=(244, 110, 128, 255))
    return img.resize((size, size), Image.LANCZOS)


def make_zzz(size=20):
    S = 4
    f = _font(size * S, bold=True)
    W, H = int(size * 1.3) * S, int(size * 1.3) * S
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.text((W // 2, H // 2), "z", font=f, fill=(255, 255, 255, 255), anchor="mm",
           stroke_width=2 * S, stroke_fill=(74, 58, 48, 255))
    return img.resize((int(size * 1.3), int(size * 1.3)), Image.LANCZOS)


def make_icon(path, theme="cream"):
    """画一个猫头，存成多尺寸 .ico（托盘 + exe 图标都能用）。"""
    S = 4
    N = 64 * S
    img = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pal = palette(theme)
    fur, outline, pink = pal["fur"], pal["outline"], pal["pink"]

    def E(box, fill):
        d.ellipse([v * S for v in box], fill=fill)

    def PO(pts, fill):
        d.polygon([(x * S, y * S) for x, y in pts], fill=fill)

    PO([(10, 30), (8, 4), (30, 16)], outline)
    PO([(54, 30), (56, 4), (34, 16)], outline)
    E((5, 12, 59, 62), outline)
    PO([(12, 30), (10, 9), (28, 19)], fur)
    PO([(52, 30), (54, 9), (36, 19)], fur)
    E((8, 15, 56, 60), fur)
    PO([(14, 28), (13, 14), (25, 21)], pink)
    PO([(50, 28), (51, 14), (39, 21)], pink)
    E((19, 28, 29, 40), pal["eye"])
    E((35, 28, 45, 40), pal["eye"])
    E((21, 30, 24, 34), (255, 255, 255, 255))
    E((37, 30, 40, 34), (255, 255, 255, 255))
    PO([(28, 42), (36, 42), (32, 47)], pink)
    img.resize((256, 256), Image.LANCZOS).save(
        path, format="ICO", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (256, 256)])
    return path
