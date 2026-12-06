# -*- coding: utf-8 -*-
"""简单跑分：python tools/bench.py

会真的开一个窗口，跑 200 帧后关掉，报告每帧耗时。
"""
from __future__ import annotations

import os
import statistics
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir))

import ctypes                             # noqa: E402

from xiaobu_pet import config, win32        # noqa: E402
from xiaobu_pet.app import PetApp           # noqa: E402


class _PMC(ctypes.Structure):
    _fields_ = [("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong),
                ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]


def rss_mb():
    pmc = _PMC()
    pmc.cb = ctypes.sizeof(pmc)
    psapi = ctypes.WinDLL("psapi")
    psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.POINTER(_PMC),
                                           ctypes.c_ulong]
    psapi.GetProcessMemoryInfo(ctypes.windll.kernel32.GetCurrentProcess(),
                               ctypes.byref(pmc), pmc.cb)
    return pmc.WorkingSetSize / 1048576.0


def bench(mode="idle", n=200):
    win32.set_dpi_awareness()
    cfg = config.load()
    app = PetApp(cfg, cfg_path=None, scale=0)
    app.brain._set_mode(mode, time.time())
    if mode == "walk":
        app.brain.target_x = app.brain.ax - 500
    for _ in range(10):
        app.tick()
    ts = []
    for _ in range(n):
        t0 = time.perf_counter()
        app.tick()
        ts.append((time.perf_counter() - t0) * 1000)
    app.shutdown()
    print("%-6s 平均 %.2f ms | p95 %.2f ms | 最大 %.2f ms | 精灵 %d | 内存 %.0f MB"
          % (mode, statistics.mean(ts), sorted(ts)[int(n * 0.95)], max(ts),
             len(app.cat.cache), rss_mb()))
    return statistics.mean(ts)


if __name__ == "__main__":
    for m in ("idle", "walk", "happy"):
        bench(m)
