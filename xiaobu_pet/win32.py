# -*- coding: utf-8 -*-
"""Win32 薄封装：分层窗口、原生菜单、托盘图标、开机自启。

只依赖 ctypes，不装 pywin32。所有坐标都是物理像素（进程已声明 DPI 感知）。
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import os
import sys
from ctypes import WINFUNCTYPE, byref, c_int, c_ssize_t, c_uint, c_void_p

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
shell32 = ctypes.WinDLL("shell32", use_last_error=True)

# ---- 消息
WM_DESTROY, WM_PAINT, WM_TIMER, WM_NULL = 0x0002, 0x000F, 0x0113, 0x0000
WM_MOUSEMOVE, WM_LBUTTONDOWN, WM_LBUTTONUP = 0x0200, 0x0201, 0x0202
WM_LBUTTONDBLCLK, WM_RBUTTONUP, WM_MOUSEWHEEL = 0x0203, 0x0205, 0x020A
WM_CLOSE, WM_HOTKEY = 0x0010, 0x0312
WM_TOGGLE_FALLBACK = 0x8000 + 3      # 自定义消息兜底（WM_APP 常量在后面才定义）

# ---- 全局热键
MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN = 0x0001, 0x0002, 0x0004, 0x0008
MOD_NOREPEAT = 0x4000

_VK_NAMES = {
    "space": 0x20, "tab": 0x09, "enter": 0x0D, "esc": 0x1B, "escape": 0x1B,
    "insert": 0x2D, "delete": 0x2E, "home": 0x24, "end": 0x23,
    "pageup": 0x21, "pagedown": 0x22, "left": 0x25, "up": 0x26,
    "right": 0x27, "down": 0x28, "`": 0xC0, "grave": 0xC0, "-": 0xBD, "=": 0xBB,
}
WM_APP = 0x8000
WM_TRAY = WM_APP + 1

# ---- 窗口
WS_POPUP = 0x80000000
WS_EX_LAYERED, WS_EX_TOOLWINDOW = 0x00080000, 0x00000080
WS_EX_TOPMOST, WS_EX_NOACTIVATE, WS_EX_TRANSPARENT = 0x00000008, 0x08000000, 0x00000020
CS_DBLCLKS = 0x0008
GWL_EXSTYLE = -20
ULW_ALPHA, AC_SRC_OVER, AC_SRC_ALPHA = 0x02, 0x00, 0x01
SWP_NOSIZE, SWP_NOMOVE, SWP_NOZORDER, SWP_NOACTIVATE = 0x0001, 0x0002, 0x0004, 0x0010
HWND_TOPMOST = -1
SW_HIDE, SW_SHOWNOACTIVATE = 0, 4

# ---- 菜单
MF_STRING, MF_SEPARATOR, MF_CHECKED, MF_GRAYED = 0x0000, 0x0800, 0x0008, 0x0001
TPM_RETURNCMD, TPM_RIGHTBUTTON, TPM_NONOTIFY = 0x0100, 0x0002, 0x0080

# ---- 托盘
NIM_ADD, NIM_MODIFY, NIM_DELETE = 0, 1, 2
NIF_MESSAGE, NIF_ICON, NIF_TIP = 1, 2, 4
IMAGE_ICON, LR_LOADFROMFILE, LR_DEFAULTSIZE = 1, 0x0010, 0x0040
IDI_APPLICATION = 32512

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
AUTOSTART_NAME = "XiaoBuPet"

WNDPROC = WINFUNCTYPE(c_ssize_t, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)


class WNDCLASSEXW(ctypes.Structure):
    _fields_ = [("cbSize", c_uint), ("style", c_uint), ("lpfnWndProc", WNDPROC),
                ("cbClsExtra", c_int), ("cbWndExtra", c_int), ("hInstance", wt.HINSTANCE),
                ("hIcon", c_void_p), ("hCursor", c_void_p), ("hbrBackground", c_void_p),
                ("lpszMenuName", wt.LPCWSTR), ("lpszClassName", wt.LPCWSTR),
                ("hIconSm", c_void_p)]


class BLENDFUNCTION(ctypes.Structure):
    _fields_ = [("BlendOp", ctypes.c_ubyte), ("BlendFlags", ctypes.c_ubyte),
                ("SourceConstantAlpha", ctypes.c_ubyte), ("AlphaFormat", ctypes.c_ubyte)]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
                ("biPlanes", wt.WORD), ("biBitCount", wt.WORD), ("biCompression", wt.DWORD),
                ("biSizeImage", wt.DWORD), ("biXPelsPerMeter", wt.LONG),
                ("biYPelsPerMeter", wt.LONG), ("biClrUsed", wt.DWORD),
                ("biClrImportant", wt.DWORD)]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", wt.DWORD * 3)]


class MSG(ctypes.Structure):
    _fields_ = [("hwnd", wt.HWND), ("message", wt.UINT), ("wParam", wt.WPARAM),
                ("lParam", wt.LPARAM), ("time", wt.DWORD), ("pt", wt.POINT)]


class GUID(ctypes.Structure):
    _fields_ = [("Data1", wt.DWORD), ("Data2", wt.WORD), ("Data3", wt.WORD),
                ("Data4", ctypes.c_ubyte * 8)]


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("hWnd", wt.HWND), ("uID", wt.UINT),
                ("uFlags", wt.UINT), ("uCallbackMessage", wt.UINT), ("hIcon", c_void_p),
                ("szTip", wt.WCHAR * 128), ("dwState", wt.DWORD), ("dwStateMask", wt.DWORD),
                ("szInfo", wt.WCHAR * 256), ("uVersion", wt.UINT),
                ("szInfoTitle", wt.WCHAR * 64), ("dwInfoFlags", wt.DWORD),
                ("guidItem", GUID), ("hBalloonIcon", c_void_p)]


def _declare():
    user32.DefWindowProcW.restype = c_ssize_t
    user32.DefWindowProcW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
    user32.CreateWindowExW.restype = wt.HWND
    user32.CreateWindowExW.argtypes = [wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD, c_int,
                                       c_int, c_int, c_int, wt.HWND, c_void_p,
                                       wt.HINSTANCE, c_void_p]
    user32.RegisterClassExW.argtypes = [ctypes.POINTER(WNDCLASSEXW)]
    user32.UpdateLayeredWindow.restype = wt.BOOL
    user32.UpdateLayeredWindow.argtypes = [wt.HWND, wt.HDC, ctypes.POINTER(wt.POINT),
                                           ctypes.POINTER(wt.SIZE), wt.HDC,
                                           ctypes.POINTER(wt.POINT), wt.DWORD,
                                           ctypes.POINTER(BLENDFUNCTION), wt.DWORD]
    user32.GetDC.restype = wt.HDC
    user32.GetDC.argtypes = [wt.HWND]
    user32.LoadCursorW.restype = c_void_p
    user32.LoadCursorW.argtypes = [wt.HINSTANCE, c_void_p]
    user32.LoadImageW.restype = c_void_p
    user32.CreatePopupMenu.restype = c_void_p
    user32.AppendMenuW.argtypes = [c_void_p, c_uint, ctypes.c_size_t, wt.LPCWSTR]
    user32.TrackPopupMenu.argtypes = [c_void_p, c_uint, c_int, c_int, c_int, wt.HWND, c_void_p]
    user32.DestroyMenu.argtypes = [c_void_p]
    user32.SetForegroundWindow.argtypes = [wt.HWND]
    user32.PostMessageW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
    user32.SetCapture.argtypes = [wt.HWND]
    user32.SetWindowPos.argtypes = [wt.HWND, wt.HWND, c_int, c_int, c_int, c_int, wt.UINT]
    user32.SetTimer.argtypes = [wt.HWND, ctypes.c_size_t, wt.UINT, c_void_p]
    user32.KillTimer.argtypes = [wt.HWND, ctypes.c_size_t]
    user32.SetWindowLongPtrW.restype = c_ssize_t
    user32.SetWindowLongPtrW.argtypes = [wt.HWND, c_int, c_ssize_t]
    user32.GetWindowLongPtrW.restype = c_ssize_t
    user32.GetWindowLongPtrW.argtypes = [wt.HWND, c_int]
    shell32.Shell_NotifyIconW.restype = wt.BOOL
    shell32.Shell_NotifyIconW.argtypes = [wt.DWORD, ctypes.POINTER(NOTIFYICONDATAW)]
    user32.LoadIconW.restype = c_void_p
    user32.LoadIconW.argtypes = [wt.HINSTANCE, c_void_p]
    user32.LoadImageW.argtypes = [wt.HINSTANCE, wt.LPCWSTR, wt.UINT, c_int, c_int, wt.UINT]
    user32.RegisterWindowMessageW.restype = wt.UINT
    user32.RegisterWindowMessageW.argtypes = [wt.LPCWSTR]
    user32.RegisterHotKey.argtypes = [wt.HWND, c_int, wt.UINT, wt.UINT]
    user32.UnregisterHotKey.argtypes = [wt.HWND, c_int]
    user32.FindWindowW.restype = wt.HWND
    user32.FindWindowW.argtypes = [wt.LPCWSTR, wt.LPCWSTR]
    user32.ValidateRect.argtypes = [wt.HWND, c_void_p]
    user32.ShowWindow.argtypes = [wt.HWND, c_int]
    user32.DestroyWindow.argtypes = [wt.HWND]
    user32.SetCapture.restype = wt.HWND
    user32.SetCapture.argtypes = [wt.HWND]
    user32.ReleaseCapture.restype = wt.BOOL
    user32.GetMessageW.argtypes = [ctypes.POINTER(MSG), wt.HWND, wt.UINT, wt.UINT]
    user32.TranslateMessage.argtypes = [ctypes.POINTER(MSG)]
    user32.DispatchMessageW.argtypes = [ctypes.POINTER(MSG)]
    user32.DispatchMessageW.restype = c_ssize_t
    user32.PostQuitMessage.argtypes = [c_int]
    user32.GetCursorPos.argtypes = [ctypes.POINTER(wt.POINT)]
    user32.GetSystemMetrics.argtypes = [c_int]
    user32.MonitorFromWindow.restype = c_void_p
    user32.MonitorFromWindow.argtypes = [wt.HWND, wt.DWORD]
    user32.GetMonitorInfoW.argtypes = [c_void_p, c_void_p]
    kernel32.GetModuleHandleW.restype = c_void_p
    kernel32.GetModuleHandleW.argtypes = [wt.LPCWSTR]
    gdi32.CreateDIBSection.restype = c_void_p
    gdi32.CreateDIBSection.argtypes = [wt.HDC, ctypes.POINTER(BITMAPINFO), c_uint,
                                       ctypes.POINTER(c_void_p), c_void_p, wt.DWORD]
    gdi32.CreateCompatibleDC.restype = wt.HDC
    gdi32.CreateCompatibleDC.argtypes = [wt.HDC]
    gdi32.DeleteObject.argtypes = [c_void_p]
    gdi32.SelectObject.restype = c_void_p
    gdi32.SelectObject.argtypes = [wt.HDC, c_void_p]


_declare()


def set_dpi_awareness():
    """必须在任何窗口之前调用，否则坐标会被系统按缩放虚拟化。"""
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            user32.SetProcessDPIAware()
        except Exception:
            pass


class RECT(ctypes.Structure):
    _fields_ = [("left", wt.LONG), ("top", wt.LONG), ("right", wt.LONG), ("bottom", wt.LONG)]


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("rcMonitor", RECT), ("rcWork", RECT),
                ("dwFlags", wt.DWORD)]


def cursor_pos():
    p = wt.POINT()
    user32.GetCursorPos(byref(p))
    return (p.x, p.y)


def work_area(hwnd=None):
    """窗口所在显示器的工作区（避开任务栏）；传 None 用主显示器。"""
    if hwnd:
        mon = user32.MonitorFromWindow(hwnd, 2)          # MONITOR_DEFAULTTONEAREST
        if mon:
            mi = MONITORINFO()
            mi.cbSize = ctypes.sizeof(MONITORINFO)
            if user32.GetMonitorInfoW(mon, byref(mi)):
                r = mi.rcWork
                return (r.left, r.top, r.right, r.bottom)
    r = RECT()
    user32.SystemParametersInfoW(0x0030, 0, byref(r), 0)
    if r.right <= 0:
        return (0, 0, user32.GetSystemMetrics(0), user32.GetSystemMetrics(1))
    return (r.left, r.top, r.right, r.bottom)


# 窗口类的 WndProc 在注册时就固定了，所以只注册一次、用一张表分发到实例。
# （否则同进程里第二个窗口的消息会派给第一个已销毁的对象。）
_WINDOWS = {}
_REGISTERED = set()


def _dispatch(hwnd, msg, wp, lp):
    win = _WINDOWS.get(hwnd)
    if win is not None:
        return win._handle(msg, wp, lp)
    return user32.DefWindowProcW(hwnd, msg, wp, lp)


_DISPATCH = WNDPROC(_dispatch)


class LayeredWindow:
    """WS_EX_LAYERED + UpdateLayeredWindow：逐像素 alpha，透明处不挡鼠标。"""

    def __init__(self, title, width, height, x, y, on_message=None, class_name="XiaoBuPetWnd"):
        self._on_message = on_message
        self._class_name = class_name
        self.hinst = kernel32.GetModuleHandleW(None)
        self.hwnd = None
        self._create(title, width, height, x, y)

    # -- 创建
    def _create(self, title, width, height, x, y):
        if self._class_name not in _REGISTERED:
            wc = WNDCLASSEXW()
            wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
            wc.style = CS_DBLCLKS
            wc.lpfnWndProc = _DISPATCH
            wc.hInstance = self.hinst
            wc.hCursor = user32.LoadCursorW(None, 32512)     # IDC_ARROW
            wc.lpszClassName = self._class_name
            if not user32.RegisterClassExW(byref(wc)):
                if ctypes.get_last_error() not in (0, 1410):
                    raise ctypes.WinError(ctypes.get_last_error())
            _REGISTERED.add(self._class_name)

        ex = WS_EX_LAYERED | WS_EX_TOOLWINDOW | WS_EX_TOPMOST | WS_EX_NOACTIVATE
        self.hwnd = user32.CreateWindowExW(ex, self._class_name, title, WS_POPUP,
                                           int(x), int(y), int(width), int(height),
                                           None, None, self.hinst, None)
        if not self.hwnd:
            raise ctypes.WinError(ctypes.get_last_error())
        _WINDOWS[self.hwnd] = self

        self.hdc_screen = user32.GetDC(None)
        self.memdc = gdi32.CreateCompatibleDC(self.hdc_screen)
        self.dib = None
        self.bits = c_void_p()
        self._size = (0, 0)
        self._make_dib(int(width), int(height))

    def _make_dib(self, w, h):
        bmi = BITMAPINFO()
        bmi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        bmi.bmiHeader.biWidth = w
        bmi.bmiHeader.biHeight = -h                     # 负数 = 自上而下
        bmi.bmiHeader.biPlanes = 1
        bmi.bmiHeader.biBitCount = 32
        bmi.bmiHeader.biCompression = 0                 # BI_RGB
        old = self.dib
        self.dib = gdi32.CreateDIBSection(self.hdc_screen, byref(bmi), 0,
                                          byref(self.bits), None, 0)
        gdi32.SelectObject(self.memdc, self.dib)
        if old:
            gdi32.DeleteObject(old)
        self._size = (w, h)

    # -- 呈现
    def present(self, img, x, y):
        """把 RGBA 图贴到 (x, y)。图尺寸变了会自动重建 DIB。"""
        if img.size != self._size:
            self._make_dib(img.width, img.height)
        data = img.tobytes("raw", "BGRa")               # 小写 a = 预乘 alpha
        ctypes.memmove(self.bits.value, data, len(data))
        size = wt.SIZE(img.width, img.height)
        dst, src = wt.POINT(int(x), int(y)), wt.POINT(0, 0)
        bf = BLENDFUNCTION(AC_SRC_OVER, 0, 255, AC_SRC_ALPHA)
        user32.UpdateLayeredWindow(self.hwnd, self.hdc_screen, byref(dst), byref(size),
                                   self.memdc, byref(src), 0, byref(bf), ULW_ALPHA)

    def show(self, visible=True):
        user32.ShowWindow(self.hwnd, SW_SHOWNOACTIVATE if visible else SW_HIDE)

    def start_timer(self, ms=32):
        user32.SetTimer(self.hwnd, 1, ms, None)

    def stop_timer(self):
        if self.hwnd:
            user32.KillTimer(self.hwnd, 1)

    def set_click_through(self, on):
        ex = user32.GetWindowLongPtrW(self.hwnd, GWL_EXSTYLE)
        ex = (ex | WS_EX_TRANSPARENT) if on else (ex & ~WS_EX_TRANSPARENT)
        user32.SetWindowLongPtrW(self.hwnd, GWL_EXSTYLE, ex)

    def close(self):
        hwnd = self.hwnd
        if not hwnd:
            return
        user32.DestroyWindow(hwnd)      # 期间还要收 WM_DESTROY，所以别提前摘表
        _WINDOWS.pop(hwnd, None)
        self.hwnd = None

    # -- 消息
    def _handle(self, msg, wp, lp):
        try:
            if self._on_message and self._on_message(self.hwnd, msg, wp, lp):
                return 0
        except Exception:
            import traceback
            traceback.print_exc()
        return user32.DefWindowProcW(self.hwnd, msg, wp, lp)


def popup_menu(hwnd, items, x, y):
    """弹出原生菜单。items: [(label|None, id, checked, enabled), ...]，返回选中的 id。"""
    hm = user32.CreatePopupMenu()
    for label, cid, checked, enabled in items:
        if label is None:
            user32.AppendMenuW(hm, MF_SEPARATOR, 0, None)
            continue
        flags = MF_STRING
        if checked:
            flags |= MF_CHECKED
        if not enabled:
            flags |= MF_GRAYED
        user32.AppendMenuW(hm, flags, cid, label)
    user32.SetForegroundWindow(hwnd)
    cmd = user32.TrackPopupMenu(hm, TPM_RETURNCMD | TPM_RIGHTBUTTON | TPM_NONOTIFY,
                                int(x), int(y), 0, hwnd, None)
    user32.PostMessageW(hwnd, WM_NULL, 0, 0)
    user32.DestroyMenu(hm)
    return cmd


class TrayIcon:
    """任务栏托盘图标。点击事件通过 WM_TRAY 发到 hwnd，lparam 是鼠标消息。"""

    def __init__(self, hwnd, icon_path=None, tip="小布猫"):
        self.hwnd = hwnd
        self.hicon = None
        self._added = False
        self._icon_path = icon_path
        self.tip = tip

    def _load_icon(self):
        self.icon_error = None
        if self._icon_path and os.path.exists(self._icon_path):
            h = user32.LoadImageW(None, self._icon_path, IMAGE_ICON, 0, 0,
                                  LR_LOADFROMFILE | LR_DEFAULTSIZE)
            if h:
                return h
            self.icon_error = "LoadImage 失败: %s" % self._icon_path
        else:
            self.icon_error = "图标文件不存在: %s" % self._icon_path
        return user32.LoadIconW(None, IDI_APPLICATION)

    def _data(self):
        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        nid.hWnd = self.hwnd
        nid.uID = 1
        nid.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
        nid.uCallbackMessage = WM_TRAY
        nid.hIcon = self.hicon
        nid.szTip = self.tip
        return nid

    def add(self):
        if self._added:
            return True
        self.hicon = self._load_icon()
        nid = self._data()
        ok = bool(shell32.Shell_NotifyIconW(NIM_ADD, byref(nid)))
        self._added = ok
        return ok

    def readd(self):
        """资源管理器重启后托盘图标会消失，重新加一次。"""
        self._added = False
        return self.add()

    def set_tip(self, tip):
        self.tip = tip
        if self._added:
            nid = self._data()
            shell32.Shell_NotifyIconW(NIM_MODIFY, byref(nid))

    def remove(self):
        if not self._added:
            return
        nid = self._data()
        shell32.Shell_NotifyIconW(NIM_DELETE, byref(nid))
        self._added = False


# ---------------------------------------------------------------- 单实例开关
TOGGLE_MESSAGE_NAME = "XiaoBuPet_Toggle_v1"


TASKBAR_CREATED_NAME = "TaskbarCreated"


def taskbar_created_message():
    """资源管理器重启时会向所有顶层窗口广播这条消息。"""
    return user32.RegisterWindowMessageW(TASKBAR_CREATED_NAME) or 0


def toggle_message():
    """一个系统级注册消息：外部进程（开关.bat）靠它让猫显示/隐藏。"""
    return user32.RegisterWindowMessageW(TOGGLE_MESSAGE_NAME) or WM_TOGGLE_FALLBACK


def post_toggle():
    """给正在跑的实例发开关消息；没有实例返回 False。"""
    hwnd = user32.FindWindowW("XiaoBuPetWnd", None)
    if not hwnd:
        return False
    return bool(user32.PostMessageW(hwnd, toggle_message(), 0, 0))


# ---------------------------------------------------------------- 热键
def parse_hotkey(spec):
    """把 "Ctrl+Alt+P" 解析成 (mods, vk)；必须带修饰键，避免抢占普通按键。"""
    if not spec:
        return None
    mods, vk = 0, None
    for part in str(spec).replace(" ", "").split("+"):
        p = part.lower()
        if p in ("ctrl", "control", "ctl"):
            mods |= MOD_CONTROL
        elif p == "alt":
            mods |= MOD_ALT
        elif p == "shift":
            mods |= MOD_SHIFT
        elif p in ("win", "meta", "super", "cmd"):
            mods |= MOD_WIN
        elif len(p) == 1 and (p.isalpha() or p.isdigit()):
            vk = ord(p.upper())
        elif p.startswith("f") and p[1:].isdigit() and 1 <= int(p[1:]) <= 24:
            vk = 0x70 + int(p[1:]) - 1
        elif p in _VK_NAMES:
            vk = _VK_NAMES[p]
        else:
            return None
    if vk is None or mods == 0:
        return None
    return (mods | MOD_NOREPEAT, vk)


def register_hotkey(hwnd, hid, spec):
    parsed = parse_hotkey(spec)
    if parsed is None:
        return False
    return bool(user32.RegisterHotKey(hwnd, hid, parsed[0], parsed[1]))


def unregister_hotkey(hwnd, hid):
    try:
        user32.UnregisterHotKey(hwnd, hid)
    except Exception:
        pass


# ---------------------------------------------------------------- 开机自启
def _startup_command():
    if getattr(sys, "frozen", False):                 # PyInstaller 打出来的 exe
        return '"%s"' % sys.executable
    pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    exe = pyw if os.path.exists(pyw) else sys.executable
    script = os.path.abspath(sys.argv[0])
    return '"%s" "%s"' % (exe, script)


def get_autostart():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, AUTOSTART_NAME)
            return True
    except Exception:
        return False


def set_autostart(enable):
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            if enable:
                winreg.SetValueEx(k, AUTOSTART_NAME, 0, winreg.REG_SZ, _startup_command())
            else:
                try:
                    winreg.DeleteValue(k, AUTOSTART_NAME)
                except FileNotFoundError:
                    pass
        return True
    except Exception:
        return False


def message_loop():
    msg = MSG()
    while user32.GetMessageW(byref(msg), None, 0, 0) > 0:
        user32.TranslateMessage(byref(msg))
        user32.DispatchMessageW(byref(msg))


def quit_app(hwnd):
    user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
