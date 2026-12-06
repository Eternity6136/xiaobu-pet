# -*- coding: utf-8 -*-
"""生成 README 用的形象预览图：python tools/preview.py [输出路径]

不需要窗口，纯离屏渲染，方便改完配色后一眼看效果。
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir))

from PIL import Image, ImageDraw           # noqa: E402

from xiaobu_pet import art                  # noqa: E402

POSES = [
    ("idle", dict(tail=0.3)),
    ("idle", dict(tail=-0.6, eye=(0.6, 0.1), blink=1.0)),
    ("happy", dict(tail=0.8, sy=0.94, sx=1.05, ear=0.6)),
    ("sleep", dict(tail=-0.2, sy=0.97)),
    ("talk", dict(tail=0.4, ear=1.0)),
    ("drag", dict(tail=0.5, rot=7, sy=1.06, eye=(0.2, -0.4))),
]


def main(out="docs/preview.png", theme="cream"):
    cat = art.CatSprite()
    cols, rows = 3, 2
    cw, ch = art.SPR_W + 16, art.SPR_H + 26
    sheet = Image.new("RGBA", (cw * cols, ch * rows), (236, 239, 243, 255))
    d = ImageDraw.Draw(sheet)
    for i, (st, kw) in enumerate(POSES):
        x, y = (i % cols) * cw, (i // cols) * ch
        d.rounded_rectangle((x + 2, y + 2, x + cw - 3, y + ch - 3), radius=10,
                            fill=(255, 255, 255, 255), outline=(206, 212, 220, 255))
        sheet.alpha_composite(cat.get(state=st, theme=theme, **kw), (x + 8, y + 8))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    sheet.convert("RGB").save(out)
    print("saved", out, sheet.size)


if __name__ == "__main__":
    main(*sys.argv[1:])
