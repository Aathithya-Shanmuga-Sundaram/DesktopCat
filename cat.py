#!/usr/bin/env python3
"""
Desktop Cat - a little kitten that lives on your Windows desktop.

* Transparent, frameless, always-on-top, no taskbar button.
* Click-through everywhere except on the cat's own pixels, so it never blocks your work.
* Walks / runs / jumps / sleeps on the taskbar / stretches / plays / chases your cursor.
* Works across multiple monitors (it leaps from one screen to the next).
* Can perch on top of your open windows (toggle in the menu).

Right-click the cat (or its tray icon) for options.  Drag it to pick it up.
"""
import sys, os, json, math, random, time

IS_WIN = sys.platform == "win32"
if IS_WIN:
    import ctypes
    from ctypes import wintypes

from PySide6.QtCore import Qt, QTimer, QPointF, QLockFile, QDir
from PySide6.QtGui import (QPixmap, QImage, QPainter, QCursor, QIcon, QColor,
                           QFont, QPainterPath, QGuiApplication, QAction, QActionGroup)
from PySide6.QtWidgets import QApplication, QWidget, QSystemTrayIcon, QMenu

APP_NAME = "DesktopCat"


# --------------------------------------------------------------------------- paths / settings
def res_dir():
    return getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))


SKIN_DIR = os.path.join(res_dir(), "skins")


def settings_path():
    base = os.environ.get("APPDATA") or os.path.expanduser("~/.config")
    d = os.path.join(base, APP_NAME)
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "settings.json")


DEFAULTS = dict(skin="hat", scale=0.55, chase=False, perch=True, hide_fullscreen=True)


def load_settings():
    cfg = dict(DEFAULTS)
    try:
        with open(settings_path(), "r", encoding="utf-8") as f:
            cfg.update(json.load(f))
    except Exception:
        pass
    return cfg


def save_settings(cfg):
    try:
        with open(settings_path(), "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=1)
    except Exception:
        pass


# --------------------------------------------------------------------------- animation tables
# frames: sprite-sheet cells "r<row>c<col>", fps, native facing of the art:
#   'L' / 'R' = drawn facing left / right (mirrored when the cat faces the other way)
#   'F' = front / neutral (never mirrored)
def A(frames, fps, native):
    return dict(frames=frames, fps=fps, native=native)


def rc(r, cols):
    return ["r%dc%d" % (r, c) for c in cols]


ANIMS = {
    # ---- kitten with the plain tricorn hat (sheet 1, art faces right)
    "hat": dict(
        sit=A(rc(0, range(9)), 5, "F"),
        look=A(rc(3, range(8)), 4, "F"),
        walk=A(rc(1, [5, 6, 7, 8]), 9, "R"),
        run=A(rc(2, range(9)), 16, "R"),
        jump_prep=A(rc(5, [2]), 1, "F"),
        jump_up=A(rc(5, [4]), 1, "R"),
        jump_peak=A(rc(5, [5]), 1, "R"),
        fall=A(rc(2, [3]), 1, "R"),
        land=A(rc(5, [2, 0]), 9, "F"),
        sleep_in=A(rc(6, [0, 1]) + rc(4, [0, 1, 2]), 2.2, "F"),
        sleep=A(rc(4, [3, 4, 5, 4]), 1.1, "F"),
        sleep_out=A(rc(4, [2, 1, 0]) + rc(6, [1, 0]), 2.5, "F"),
        yawn=A(rc(6, [1, 2, 2, 1]), 2.5, "L"),
        stretch=A(rc(6, [3, 4, 5, 6, 5, 4, 3]), 3.0, "R"),
        play=A(rc(5, [1, 2, 3, 2, 3, 0]), 5, "F"),
        groom=A(rc(5, [6, 6, 6, 5, 6, 6]), 2.5, "R"),
        meow=A(rc(6, [2, 2, 1]), 3, "L"),
        held=A(rc(5, [3]), 1, "F"),
        swat=A(rc(5, [3, 4]), 6, "F"),
    ),
    # ---- kitten with the feathered hat (sheet 2, art faces left)
    "feather": dict(
        sit=A(rc(0, range(9)), 5, "F"),
        look=A(rc(3, range(5)), 3.5, "F"),
        walk=A(rc(1, range(9)), 10, "L"),
        run=A(rc(2, range(7)), 15, "L"),
        jump_prep=A(rc(4, [0]), 1, "L"),
        jump_up=A(rc(4, [1]), 1, "L"),
        jump_peak=A(rc(4, [2]), 1, "L"),
        fall=A(rc(4, [3]), 1, "L"),
        land=A(rc(4, [4, 5, 6]), 9, "L"),
        sleep_in=A(rc(6, [0, 1]) + rc(3, [5, 6]), 2.2, "F"),
        sleep=A(rc(3, [7, 8, 9, 8]), 1.1, "F"),
        sleep_out=A(rc(3, [6, 5]) + rc(6, [1, 0]), 2.5, "F"),
        yawn=A(rc(6, [0, 1, 2, 2, 1]), 2.8, "L"),
        stretch=A(rc(6, [3, 4, 5, 6, 7, 6, 5, 4, 3]), 3.4, "L"),
        play=A(rc(5, [0, 1, 0, 2, 0, 1]), 5, "L"),
        groom=A(rc(5, [3, 4, 3, 4, 3, 4, 5]), 3.5, "L"),
        meow=A(rc(5, [1, 2, 1, 2]), 5, "L"),
        held=A(rc(5, [1, 2]), 5, "L"),
        swat=A(rc(5, [0, 3, 4]), 6, "L"),
    ),
}

SKIN_TITLES = {"hat": "Tricorn kitten", "feather": "Feather-hat kitten"}
SIZES = [("Tiny", 0.35), ("Small", 0.45), ("Medium", 0.55), ("Large", 0.75), ("Huge", 1.0)]


# --------------------------------------------------------------------------- Windows helpers
GWL_EXSTYLE = -20
WS_EX_TRANSPARENT = 0x20
WS_EX_TOOLWINDOW = 0x80
WS_EX_APPWINDOW = 0x40000
WS_EX_NOACTIVATE = 0x08000000
HWND_TOPMOST = -1
SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE = 0x1, 0x2, 0x10
SKIP_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd",
                "NotifyIconOverflowWindow", "Windows.UI.Core.CoreWindow"}


class Win:
    """Thin ctypes wrapper. Every method is a no-op / empty on non-Windows."""

    def __init__(self):
        self.ok = IS_WIN
        if not self.ok:
            return
        try:
            u = ctypes.windll.user32
            self.u = u
            self.dwm = ctypes.windll.dwmapi
            if not hasattr(u, "GetWindowLongPtrW"):          # 32-bit Python
                u.GetWindowLongPtrW = u.GetWindowLongW
                u.SetWindowLongPtrW = u.SetWindowLongW
            u.GetWindowLongPtrW.restype = ctypes.c_ssize_t
            u.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
            u.SetWindowLongPtrW.restype = ctypes.c_ssize_t
            u.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
            u.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                       ctypes.c_int, ctypes.c_int, wintypes.UINT]
            u.IsWindowVisible.argtypes = [wintypes.HWND]
            u.IsIconic.argtypes = [wintypes.HWND]
            u.GetWindowTextLengthW.argtypes = [wintypes.HWND]
            u.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
            u.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
            u.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
            u.GetForegroundWindow.restype = wintypes.HWND
            self.ENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
            u.EnumWindows.argtypes = [self.ENUMPROC, wintypes.LPARAM]
            self.dwm.DwmGetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD,
                                                       ctypes.c_void_p, wintypes.DWORD]
            self.pid = os.getpid()
        except Exception:
            self.ok = False

    # -- our own window
    def prepare(self, hwnd):
        if not self.ok:
            return
        try:
            ex = self.u.GetWindowLongPtrW(hwnd, GWL_EXSTYLE)
            ex |= WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW
            self.u.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, ex)
        except Exception:
            pass

    def click_through(self, hwnd, on):
        if not self.ok:
            return
        try:
            ex = self.u.GetWindowLongPtrW(hwnd, GWL_EXSTYLE)
            new = (ex | WS_EX_TRANSPARENT) if on else (ex & ~WS_EX_TRANSPARENT)
            if new != ex:
                self.u.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, new)
        except Exception:
            pass

    def topmost(self, hwnd):
        if not self.ok:
            return
        try:
            self.u.SetWindowPos(hwnd, wintypes.HWND(HWND_TOPMOST), 0, 0, 0, 0,
                                SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)
        except Exception:
            pass

    # -- other windows (physical pixels, top of z-order first)
    def _rect(self, hwnd):
        r = wintypes.RECT()
        hr = self.dwm.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(r), ctypes.sizeof(r))
        if hr != 0:
            self.u.GetWindowRect(hwnd, ctypes.byref(r))
        return r.left, r.top, r.right, r.bottom

    def _class(self, hwnd):
        buf = ctypes.create_unicode_buffer(128)
        self.u.GetClassNameW(hwnd, buf, 128)
        return buf.value

    def top_windows(self):
        if not self.ok:
            return []
        out = []

        def cb(hwnd, lp):
            try:
                if not self.u.IsWindowVisible(hwnd) or self.u.IsIconic(hwnd):
                    return True
                ex = self.u.GetWindowLongPtrW(hwnd, GWL_EXSTYLE)
                if (ex & WS_EX_TOOLWINDOW) and not (ex & WS_EX_APPWINDOW):
                    return True
                cloaked = wintypes.DWORD(0)
                self.dwm.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), 4)
                if cloaked.value:
                    return True
                pid = wintypes.DWORD(0)
                self.u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                if pid.value == self.pid:
                    return True
                if self.u.GetWindowTextLengthW(hwnd) == 0:
                    return True
                if self._class(hwnd) in SKIP_CLASSES:
                    return True
                l, t, r, b = self._rect(hwnd)
                if r - l > 40 and b - t > 20:
                    out.append((int(hwnd), l, t, r, b))
            except Exception:
                pass
            return True

        try:
            self.u.EnumWindows(self.ENUMPROC(cb), 0)
        except Exception:
            return []
        return out

    def fullscreen_rect_active(self):
        """Physical rect of the foreground window if it looks like a fullscreen app, else None."""
        if not self.ok:
            return None
        try:
            hwnd = self.u.GetForegroundWindow()
            if not hwnd:
                return None
            if self._class(hwnd) in SKIP_CLASSES:
                return None
            pid = wintypes.DWORD(0)
            self.u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value == self.pid:
                return None
            style = self.u.GetWindowLongPtrW(hwnd, -16)          # GWL_STYLE
            if (style & 0xC00000) == 0xC00000:                    # has a title bar -> just maximised
                return None
            r = wintypes.RECT()
            self.u.GetWindowRect(hwnd, ctypes.byref(r))
            return r.left, r.top, r.right, r.bottom
        except Exception:
            return None


def autostart_enabled():
    if not IS_WIN:
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Run") as k:
            winreg.QueryValueEx(k, APP_NAME)
            return True
    except Exception:
        return False


def autostart_set(on):
    if not IS_WIN:
        return
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Run", 0,
                            winreg.KEY_SET_VALUE) as k:
            if on:
                if getattr(sys, "frozen", False):
                    cmd = '"%s"' % sys.executable
                else:
                    exe = sys.executable
                    pyw = os.path.join(os.path.dirname(exe), "pythonw.exe")
                    if os.path.exists(pyw):
                        exe = pyw
                    cmd = '"%s" "%s"' % (exe, os.path.abspath(__file__))
                winreg.SetValueEx(k, APP_NAME, 0, winreg.REG_SZ, cmd)
            else:
                try:
                    winreg.DeleteValue(k, APP_NAME)
                except FileNotFoundError:
                    pass
    except Exception:
        pass


# --------------------------------------------------------------------------- world (screens + platforms)
class Plat:
    __slots__ = ("x0", "x1", "y", "kind", "key")

    def __init__(self, x0, x1, y, kind, key):
        self.x0, self.x1, self.y, self.kind, self.key = x0, x1, y, kind, key


def subtract_interval(segs, a, b):
    out = []
    for s0, s1 in segs:
        if b <= s0 or a >= s1:
            out.append((s0, s1))
            continue
        if a > s0:
            out.append((s0, a))
        if b < s1:
            out.append((b, s1))
    return out


def to_logical(px, py):
    """Windows physical pixel -> Qt logical coordinates (handles per-monitor DPI)."""
    for sc in QGuiApplication.screens():
        g = sc.geometry()
        d = sc.devicePixelRatio()
        if g.x() <= px < g.x() + g.width() * d and g.y() <= py < g.y() + g.height() * d:
            return g.x() + (px - g.x()) / d, g.y() + (py - g.y()) / d, sc
    sc = QGuiApplication.primaryScreen()
    d = sc.devicePixelRatio()
    return px / d, py / d, sc


class World:
    def __init__(self, win):
        self.win = win
        self.plats = []
        self.bounds = (0, 0, 1920, 1080)

    def screens_platforms(self):
        out = []
        for sc in QGuiApplication.screens():
            g, a = sc.geometry(), sc.availableGeometry()
            floor_y = a.y() + a.height()          # top edge of a bottom taskbar
            out.append(Plat(g.x(), g.x() + g.width(), floor_y, "floor", ("s", sc.name())))
        return out

    def refresh(self, perch, cat_w, cat_h):
        plats = self.screens_platforms()
        scr = QGuiApplication.screens()
        if scr:
            self.bounds = (min(s.geometry().x() for s in scr), min(s.geometry().y() for s in scr),
                           max(s.geometry().right() + 1 for s in scr),
                           max(s.geometry().bottom() + 1 for s in scr))
        floors = {p.key: p for p in plats}
        if perch and self.win.ok:
            try:
                rects = []
                for hwnd, l, t, r, b in self.win.top_windows():
                    x0, y0, sc = to_logical(l, t)
                    d = sc.devicePixelRatio()
                    rects.append((hwnd, x0, y0, x0 + (r - l) / d, y0 + (b - t) / d, sc))
                for i, (hwnd, l, t, r, b, sc) in enumerate(rects):
                    g = sc.geometry()
                    floor = floors.get(("s", sc.name()))
                    if r - l < 2.2 * cat_w:
                        continue
                    if t < g.y() + cat_h * 1.15:                 # no head-room (maximised etc.)
                        continue
                    if floor is not None and t > floor.y - 0.8 * cat_h:
                        continue
                    segs = [(l, r)]
                    for (_, l2, t2, r2, b2, _s) in rects[:i]:    # windows above this one hide part of its edge
                        if t2 <= t < b2:
                            segs = subtract_interval(segs, l2, r2)
                    for a, b2 in segs:
                        a, b2 = max(a, g.x()), min(b2, g.x() + g.width())
                        if b2 - a >= 1.7 * cat_w:
                            plats.append(Plat(a, b2, t, "win", ("w", hwnd)))
            except Exception:
                pass
        self.plats = plats

    def floors(self):
        return [p for p in self.plats if p.kind == "floor"]

    def find(self, key, near_x=None):
        c = [p for p in self.plats if p.key == key]
        if not c:
            return None
        if near_x is not None:
            c.sort(key=lambda p: 0 if p.x0 <= near_x <= p.x1 else min(abs(near_x - p.x0), abs(near_x - p.x1)))
        return c[0]


# --------------------------------------------------------------------------- the cat
class Cat(QWidget):
    def __init__(self, cfg):
        flags = (Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint |
                 Qt.WindowType.Tool | Qt.WindowType.WindowDoesNotAcceptFocus |
                 Qt.WindowType.NoDropShadowWindowHint)
        super().__init__(None, flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setMouseTracking(True)
        self.setWindowTitle(APP_NAME)

        self.cfg = cfg
        self.win = Win()
        self.world = World(self.win)
        self.dpr = QGuiApplication.primaryScreen().devicePixelRatio()
        self.frames = {}
        self.load_skin(cfg["skin"], cfg["scale"])

        # --- kinematic state (x, y = feet position in global logical px; y grows downward)
        self.x = 0.0
        self.y = 0.0
        self.vx = 0.0
        self.vy = 0.0
        self.vx_cur = 0.0
        self.facing = 1
        self.platform = None
        self.plat_key = None
        self.plat_x0 = 0.0

        # --- behaviour state
        self.state = "idle"
        self.st_t = 0.0
        self.st_dur = 3.0
        self.anim = "sit"
        self.anim_t = 0.0
        self.anim_speed = 1.0
        self.queue = []
        self.mv_x = 0.0
        self.mv_kind = "walk"
        self.mv_then = None
        self.hop = None            # (Plat, tx)
        self.hop_resume = None
        self.chase_active = False
        self.chase_t = 0.0
        self.chase_dur = 10.0
        self.last_swat = 0.0
        self.last_hop = 0.0
        self.last_sleep = time.time()
        self.sleep_cursor = (0, 0)
        self.vy_peak = 1.0
        self.pending = None
        self.ignore_key = None     # platform we just jumped off: pass through it
        self.hidden_by_user = False
        self.hidden_fullscreen = False

        # --- cursor tracking
        self.cur_pos = QCursor.pos()
        self.cur_moved_t = time.time()

        # --- mouse interaction
        self.press_pos = None
        self.dragging = False
        self.grab_off = (0.0, 0.0)
        self.drag_samples = []
        self.clicks = []
        self.over_cat = False
        self._draw_key = None

        # --- particles (hearts / zzz)
        self.parts = []
        self.z_timer = 0.0

        self.menu = self.build_menu()
        self.tray = self.build_tray()

        self.last = time.perf_counter()
        self.last_world = 0.0
        self.last_top = 0.0
        self.last_mouse_check = 0.0
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.timeout.connect(self.tick)

        QGuiApplication.instance().screenAdded.connect(lambda *_: self.refresh_world(True))
        QGuiApplication.instance().screenRemoved.connect(lambda *_: self.refresh_world(True))

        self.show()
        self.win.prepare(int(self.winId()))
        self.refresh_world(True)
        self.spawn()
        self.timer.start(16)

    # ------------------------------------------------------------------ skin / frames
    def load_skin(self, skin, scale):
        self.skin, self.s = skin, scale
        self.anims = ANIMS[skin]
        with open(os.path.join(SKIN_DIR, "manifest.json"), "r") as f:
            man = json.load(f)[skin]
        dpr = self.dpr
        self.frames = {}
        maxl = maxr = maxh = 0.0
        for name, (w, h, ax) in man.items():
            img = QImage(os.path.join(SKIN_DIR, skin, name + ".png"))
            img = img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
            pw, ph = max(1, round(w * scale * dpr)), max(1, round(h * scale * dpr))
            img = img.scaled(pw, ph, Qt.AspectRatioMode.IgnoreAspectRatio,
                             Qt.TransformationMode.SmoothTransformation)
            flip = img.mirrored(True, False)
            lw, lh = pw / dpr, ph / dpr
            lax = ax * scale
            fr = dict(img=img, imgf=flip, pm=QPixmap.fromImage(img), pmf=QPixmap.fromImage(flip),
                      w=lw, h=lh, ax=lax, axf=lw - lax)
            fr["pm"].setDevicePixelRatio(dpr)
            fr["pmf"].setDevicePixelRatio(dpr)
            self.frames[name] = fr
            maxl, maxr, maxh = max(maxl, lax), max(maxr, lw - lax), max(maxh, lh)
        sit = self.frames["r0c0"]
        self.H = sit["h"]                     # standing height
        self.hw = sit["w"] / 2                # half width
        self.g = 5800.0 * scale               # gravity
        self.walk_v = 150.0 * scale
        self.run_v = 520.0 * scale
        self.margin_top = int(0.55 * maxh)
        half = int(max(maxl, maxr)) + 10
        self.ww, self.wh = half * 2, int(maxh) + self.margin_top + 4
        self.sink = max(1, round(3 * scale))
        self.resize(self.ww, self.wh)
        self.cur_frame = (self.frames["r0c0"], False)
        sh = QGuiApplication.primaryScreen().geometry().height()
        self.max_up = min(max(5.0 * self.H, 0.40 * sh), 0.55 * sh)
        self.max_gap = 6.0 * self.H

    def set_skin(self, skin):
        if skin == self.skin:
            return
        self.cfg["skin"] = skin
        save_settings(self.cfg)
        self.load_skin(skin, self.cfg["scale"])
        self.refresh_world(True)
        self.tray.setIcon(self.make_icon())
        self.start_seq([("play", 1)])

    def set_scale(self, s):
        self.cfg["scale"] = s
        save_settings(self.cfg)
        self.load_skin(self.skin, s)
        self.refresh_world(True)
        self.tray.setIcon(self.make_icon())

    # ------------------------------------------------------------------ menu / tray
    def make_icon(self):
        return QIcon(self.frames["r0c0"]["pm"])

    def build_menu(self):
        m = QMenu()
        a = m.addAction("Play with me!")
        a.triggered.connect(lambda: self.user_action("play"))
        self.act_chase = m.addAction("Always chase my cursor")
        self.act_chase.setCheckable(True)
        self.act_chase.setChecked(self.cfg["chase"])
        self.act_chase.toggled.connect(self.toggle_chase)
        a = m.addAction("Chase my cursor for a bit")
        a.triggered.connect(lambda: self.user_action("chase"))
        a = m.addAction("Take a nap")
        a.triggered.connect(lambda: self.user_action("sleep"))
        a = m.addAction("Jump to the other screen")
        a.triggered.connect(lambda: self.user_action("screen"))
        m.addSeparator()
        sm = m.addMenu("Look")
        g = QActionGroup(sm)
        for key, title in SKIN_TITLES.items():
            act = sm.addAction(title)
            act.setCheckable(True)
            act.setChecked(key == self.cfg["skin"])
            act.triggered.connect(lambda _=False, k=key: self.set_skin(k))
            g.addAction(act)
        zm = m.addMenu("Size")
        g2 = QActionGroup(zm)
        for title, val in SIZES:
            act = zm.addAction(title)
            act.setCheckable(True)
            act.setChecked(abs(val - self.cfg["scale"]) < 0.01)
            act.triggered.connect(lambda _=False, v=val: self.set_scale(v))
            g2.addAction(act)
        self.act_perch = m.addAction("Perch on open windows")
        self.act_perch.setCheckable(True)
        self.act_perch.setChecked(self.cfg["perch"])
        self.act_perch.setEnabled(IS_WIN)
        self.act_perch.toggled.connect(self.toggle_perch)
        self.act_fs = m.addAction("Hide during fullscreen apps")
        self.act_fs.setCheckable(True)
        self.act_fs.setChecked(self.cfg["hide_fullscreen"])
        self.act_fs.setEnabled(IS_WIN)
        self.act_fs.toggled.connect(self.toggle_fs)
        self.act_auto = m.addAction("Start with Windows")
        self.act_auto.setCheckable(True)
        self.act_auto.setChecked(autostart_enabled())
        self.act_auto.setEnabled(IS_WIN)
        self.act_auto.toggled.connect(autostart_set)
        m.addSeparator()
        self.act_hide = m.addAction("Hide cat")
        self.act_hide.triggered.connect(self.toggle_hidden)
        a = m.addAction("Quit")
        a.triggered.connect(QApplication.quit)
        return m

    def build_tray(self):
        t = QSystemTrayIcon(self.make_icon(), self)
        t.setToolTip("Desktop Cat")
        t.setContextMenu(self.menu)
        t.activated.connect(lambda r: self.toggle_hidden()
                            if r == QSystemTrayIcon.ActivationReason.Trigger else None)
        t.show()
        return t

    def toggle_chase(self, on):
        self.cfg["chase"] = bool(on)
        save_settings(self.cfg)
        if on:
            self.user_action("chase")
        else:
            self.chase_dur = min(self.chase_dur, self.chase_t + 2)

    def toggle_perch(self, on):
        self.cfg["perch"] = bool(on)
        save_settings(self.cfg)
        self.refresh_world(True)

    def toggle_fs(self, on):
        self.cfg["hide_fullscreen"] = bool(on)
        save_settings(self.cfg)

    def toggle_hidden(self):
        self.hidden_by_user = not self.hidden_by_user
        self.act_hide.setText("Show cat" if self.hidden_by_user else "Hide cat")
        self.apply_visibility()

    def apply_visibility(self):
        want = not (self.hidden_by_user or self.hidden_fullscreen)
        if want and not self.isVisible():
            self.show()
            self.win.prepare(int(self.winId()))
        elif not want and self.isVisible():
            self.hide()

    def user_action(self, what):
        if self.state in ("held",):
            return
        self.chase_active = False
        self.pending = None
        if what == "play":
            self.start_seq([("play", 2), ("meow", 1)])
            self.spawn_hearts(3)
        elif what == "chase":
            self.start_chase(15 if not self.cfg["chase"] else 1e9)
        elif what == "sleep":
            self.go_sleep()
        elif what == "screen":
            if not self.hop_to_other_screen():
                self.start_seq([("meow", 1)])

    # ------------------------------------------------------------------ world
    def refresh_world(self, force=False):
        now = time.time()
        iv = 0.12 if (self.platform is not None and self.platform.kind == "win") else 0.35
        if not force and now - self.last_world < iv:
            return
        self.last_world = now
        self.world.refresh(self.cfg["perch"], self.hw * 2, self.H)
        # fullscreen apps
        if self.cfg["hide_fullscreen"] and self.win.ok and not self.hidden_by_user:
            r = self.win.fullscreen_rect_active()
            fs = False
            if r:
                l, t, rr, b = r
                _, _, sc = to_logical(l + 1, t + 1)
                d = sc.devicePixelRatio()
                g = sc.geometry()
                if (l <= g.x() + 1 and t <= g.y() + 1 and
                        rr >= g.x() + g.width() * d - 1 and b >= g.y() + g.height() * d - 1):
                    fs = True
            if fs != self.hidden_fullscreen:
                self.hidden_fullscreen = fs
                self.apply_visibility()
        elif self.hidden_fullscreen:
            self.hidden_fullscreen = False
            self.apply_visibility()
        # keep following the platform we stand on
        if self.platform is not None and self.state not in ("air", "held"):
            p = self.world.find(self.plat_key, self.x)
            if p is None or not (p.x0 - 4 <= self.x <= p.x1 + 4):
                self.platform, self.plat_key = None, None
                self.vx = self.vy = 0.0
                self.enter_air()
            else:
                if p.kind == "win" and abs((p.x1 - p.x0) - (self.platform.x1 - self.platform.x0)) < 2:
                    self.x += p.x0 - self.platform.x0
                self.y = p.y
                self.platform = p

    def spawn(self):
        fl = self.world.floors()
        prim = QGuiApplication.primaryScreen()
        p = None
        for f in fl:
            if f.key == ("s", prim.name()):
                p = f
        p = p or (fl[0] if fl else None)
        if p is None:
            self.x, self.y = 400.0, 600.0
        else:
            self.x = random.uniform(p.x0 + 0.3 * (p.x1 - p.x0), p.x0 + 0.7 * (p.x1 - p.x0))
            self.y = p.y - 700
            self.platform, self.plat_key = None, None
        self.vx = self.vy = 0.0
        self.enter_air()

    def land_on(self, p):
        self.platform, self.plat_key = p, p.key
        self.y = p.y
        self.vx = self.vy = 0.0
        self.vx_cur = 0.0
        if self.chase_active:
            self.state = "chase"
            self.st_t = 0.0
            self.play("sit")
        else:
            self.start_seq([("land", 1)])

    def respawn(self):
        self.platform, self.plat_key = None, None
        fl = self.world.floors()
        if not fl:
            return
        p = min(fl, key=lambda f: abs((f.x0 + f.x1) / 2 - self.x))
        self.x = min(max(self.x, p.x0 + self.hw), p.x1 - self.hw)
        self.y = p.y - 500
        self.vx = self.vy = 0.0
        self.enter_air()

    # ------------------------------------------------------------------ animation helpers
    def play(self, name):
        if name != self.anim:
            self.anim = name
            self.anim_t = 0.0

    def anim_len(self, name):
        a = self.anims[name]
        return len(a["frames"]) / a["fps"]

    def pick_frame(self):
        a = self.anims[self.anim]
        n = len(a["frames"])
        idx = int(self.anim_t * a["fps"] * self.anim_speed) % n
        fr = self.frames[a["frames"][idx]]
        nat = a["native"]
        flip = (nat == "L" and self.facing > 0) or (nat == "R" and self.facing < 0)
        return fr, flip

    # ------------------------------------------------------------------ behaviour
    def start_seq(self, items, then=None):
        self.queue = [(i, 1) if isinstance(i, str) else i for i in items]
        self.seq_then = then
        self.next_seq()

    def next_seq(self):
        if not self.queue:
            if self.chase_active:
                self.state, self.st_t = "chase", 0.0
                self.play("sit")
            else:
                self.state = "idle"
                self.decide()
            return
        name, reps = self.queue.pop(0)
        self.state = "seq"
        self.st_t = 0.0
        self.st_dur = self.anim_len(name) * reps
        self.anim_speed = 1.0
        self.play(name)

    def start_idle(self, name=None, dur=None):
        self.state = "idle"
        self.st_t = 0.0
        self.st_dur = dur or random.uniform(3.0, 8.0)
        self.anim_speed = 1.0
        self.play(name or ("look" if random.random() < 0.3 else "sit"))

    def start_move(self, x, kind="walk", then=None):
        p = self.platform
        if p is not None:
            x = min(max(x, p.x0 + 0.9 * self.hw), p.x1 - 0.9 * self.hw)
        self.mv_x, self.mv_kind, self.mv_then = x, kind, then
        self.state = "move"
        self.st_t = 0.0
        self.st_dur = 40.0

    def decide(self):
        if self.platform is None:
            self.enter_air()
            return
        if self.cfg["chase"]:
            self.start_chase(1e9)
            return
        now = time.time()
        sleepy = min(1.0, max(0.0, (now - self.last_sleep) - 40.0) / 220.0)
        opts = [("sit", 16), ("wander", 24), ("run", 7), ("groom", 8), ("play", 6),
                ("stretch", 5), ("chase", 6), ("sleep", 0.8 + 10 * sleepy)]
        if self.hop_options():
            opts.append(("hop", 13))
        if len(self.world.floors()) > 1:
            opts.append(("screen", 6))
        r = random.uniform(0, sum(w for _, w in opts))
        for name, w in opts:
            r -= w
            if r <= 0:
                break
        p = self.platform
        if name == "sit":
            self.start_idle()
        elif name == "wander":
            self.start_move(self.rand_x(p), "walk")
        elif name == "run":
            self.start_move(self.rand_x(p, far=True), "run")
        elif name == "groom":
            self.start_seq([("groom", 2), ("sit", 1)])
        elif name == "play":
            self.start_seq([("play", 2)])
        elif name == "stretch":
            self.start_seq(["yawn", "stretch"])
        elif name == "chase":
            self.start_chase(random.uniform(7, 15))
        elif name == "sleep":
            self.go_sleep()
        elif name == "hop":
            self.hop_random()
        elif name == "screen":
            if not self.hop_to_other_screen():
                self.start_idle()

    def rand_x(self, p, far=False):
        lo, hi = p.x0 + self.hw, p.x1 - self.hw
        if hi <= lo:
            return (p.x0 + p.x1) / 2
        if far:
            for _ in range(6):
                x = random.uniform(lo, hi)
                if abs(x - self.x) > 0.25 * (hi - lo) or abs(x - self.x) > 400:
                    return x
        return min(max(self.x + random.uniform(-500, 500), lo), hi)

    # ---- hopping between platforms
    def hop_plan(self, cur, p, want_x=None):
        if p is cur or cur is None:
            return None
        m = 0.9 * self.hw
        dy_up = cur.y - p.y
        if dy_up > self.max_up:
            return None
        ox0, ox1 = max(cur.x0, p.x0) + m, min(cur.x1, p.x1) - m
        if ox0 < ox1:
            if abs(dy_up) < 0.5 * self.H:
                return None
            base = want_x if want_x is not None else random.uniform(ox0, ox1)
            lx = min(max(base, ox0), ox1)
            tx = min(max(lx + random.uniform(-0.6, 0.6) * self.H, p.x0 + m), p.x1 - m)
        else:
            if p.x0 >= cur.x1:
                gap = p.x0 - cur.x1
                lx, tx = cur.x1 - m, p.x0 + 1.5 * self.hw
            else:
                gap = cur.x0 - p.x1
                lx, tx = cur.x0 + m, p.x1 - 1.5 * self.hw
            if gap > self.max_gap:
                return None
            tx = min(max(tx, p.x0 + 0.5 * self.hw), p.x1 - 0.5 * self.hw)
        return p, lx, tx

    def hop_options(self):
        res = []
        for p in self.world.plats:
            o = self.hop_plan(self.platform, p)
            if o:
                res.append(o)
        return res

    def hop_random(self):
        opts = self.hop_options()
        if not opts:
            return self.start_idle()
        self.begin_hop(random.choice(opts))

    def begin_hop(self, opt, kind="run"):
        p, lx, tx = opt
        self.hop = (p, tx)
        self.start_move(lx, kind, then="hop")

    def hop_to_other_screen(self):
        cur = self.platform
        if cur is None:
            return False
        opts = [self.hop_plan(cur, f) for f in self.world.floors() if f.key != cur.key]
        opts = [o for o in opts if o]
        if not opts:
            # not on a floor: try any hop down to another floor
            return False
        self.begin_hop(random.choice(opts))
        return True

    def start_prep(self):
        self.state = "prep"
        self.st_t = 0.0
        self.st_dur = 0.07 if self.vx_cur > 0.6 * self.run_v else 0.22
        self.play("jump_prep")

    def launch(self, tx, ty, apex_min=0.0, leave=False):
        dy = self.y - ty
        dx = tx - self.x
        clear = 0.45 * self.H + 0.10 * abs(dx)
        apex = max(max(dy, 0.0) + clear, apex_min)
        apex = min(apex, self.max_up + clear)
        t_up = math.sqrt(2 * apex / self.g)
        t_dn = math.sqrt(max(2 * (apex - dy) / self.g, 1e-4))
        self.vx = dx / (t_up + t_dn)
        self.vy = -math.sqrt(2 * self.g * apex)
        self.vy_peak = abs(self.vy)
        if abs(dx) > 4:
            self.facing = 1 if dx > 0 else -1
        self.ignore_key = self.plat_key if leave else None
        self.platform, self.plat_key = None, None
        self.enter_air()

    def enter_air(self):
        self.state = "air"
        self.st_t = 0.0
        self.vy_peak = max(self.vy_peak, abs(self.vy), 1.0)

    # ---- sleeping
    def go_sleep(self):
        p = self.platform
        if p is None:
            return
        if p.kind != "floor":
            # climb down to a floor first
            opts = [self.hop_plan(p, f) for f in self.world.floors()]
            opts = [o for o in opts if o]
            if opts:
                self.pending = "sleep"
                self.begin_hop(random.choice(opts))
                return
        # sleep somewhere along the taskbar edge, not under the cursor
        x = self.rand_x(p)
        self.start_move(x, "walk", then="sleep")

    def start_sleep(self):
        self.last_sleep = time.time()
        cp = QCursor.pos()
        self.sleep_cursor = (cp.x(), cp.y())
        self.queue = []
        self.state = "sleep_in"
        self.st_t = 0.0
        self.st_dur = self.anim_len("sleep_in")
        self.play("sleep_in")

    # ---- chasing the mouse
    def start_chase(self, dur):
        self.chase_active = True
        self.chase_t = 0.0
        self.chase_dur = dur
        self.state = "chase"
        self.st_t = 0.0
        self.last_hop = 0.0
        self.play("sit")

    def end_chase(self):
        self.chase_active = False
        if self.platform is None:
            self.enter_air()
        else:
            self.start_seq([("meow", 1)] if random.random() < 0.4 else [("sit", 1)])

    def platform_for_point(self, cx, cy):
        best = None
        slack = 0.5 * self.hw
        for p in self.world.plats:
            if p.x0 - slack <= cx <= p.x1 + slack and p.y >= cy - 0.3 * self.H:
                if best is None or p.y < best.y:
                    best = p
        return best

    def do_chase(self, dt):
        cp = QCursor.pos()
        cx, cy = float(cp.x()), float(cp.y())
        now = time.time()
        self.chase_t += dt
        still = now - self.cur_moved_t
        if not self.cfg["chase"]:
            if self.chase_t > self.chase_dur or still > 5.0:
                return self.end_chase()
        elif still > 25.0 and self.chase_t > 5.0:
            self.chase_active = False
            return self.go_sleep()
        p = self.platform
        if p is None:
            return self.enter_air()
        # need to change platform to reach the cursor?
        tp = self.platform_for_point(cx, cy)
        if tp is not None and tp is not p and now - self.last_hop > 1.2:
            opt = self.hop_plan(p, tp, want_x=cx)
            if opt:
                self.last_hop = now
                self.hop_resume = "chase"
                self.begin_hop(opt, "run")
                return
        dx = cx - self.x
        dist = abs(dx)
        near = self.hw + 26
        if dist > near:
            self.facing = 1 if dx > 0 else -1
            fast = dist > 2.5 * self.H
            target = self.run_v if fast else self.walk_v * 1.3
            self.vx_cur += (target - self.vx_cur) * min(1.0, dt * 7)
            step = min(self.vx_cur * dt, dist - near * 0.8)
            self.x += self.facing * max(step, 0)
            self.x = min(max(self.x, p.x0 + 0.9 * self.hw), p.x1 - 0.9 * self.hw)
            self.play("run" if self.vx_cur > 0.62 * self.run_v else "walk")
            self.anim_speed = max(0.5, min(1.5, self.vx_cur / (self.run_v if self.anim == "run" else self.walk_v)))
        else:
            self.vx_cur *= max(0.0, 1 - dt * 10)
            self.anim_speed = 1.0
            self.facing = 1 if dx >= 0 else -1
            above = self.y - cy
            if now - self.last_swat > 1.6 and above > 0.7 * self.H:
                # cursor is above her head: leap up at it
                self.last_swat = now
                tx = self.x + self.facing * 0.35 * self.H
                self.hop_resume = "chase"
                self.launch(tx, self.y, apex_min=min(above, self.max_up))
                return
            if now - self.last_swat > 1.8 and above <= 0.7 * self.H and still < 1.2:
                self.last_swat = now
                self.start_seq([("swat", 1)])
                self.chase_active = True
                return
            self.play("sit")

    # ------------------------------------------------------------------ per-state updates
    def tick(self):
        now = time.perf_counter()
        dt = min(now - self.last, 0.05)
        self.last = now
        if not self.isVisible():
            return
        self.refresh_world()
        cp = QCursor.pos()
        if (cp - self.cur_pos).manhattanLength() > 2:
            self.cur_moved_t = time.time()
            self.cur_pos = cp
        if now - self.last_top > 2.0:
            self.last_top = now
            self.win.topmost(int(self.winId()))
        self.st_t += dt
        self.anim_t += dt
        st = self.state
        if st == "idle":
            if self.st_t >= self.st_dur:
                self.decide()
        elif st == "seq":
            if self.st_t >= self.st_dur:
                self.next_seq()
        elif st == "move":
            self.do_move(dt)
        elif st == "prep":
            if self.st_t >= self.st_dur:
                self.do_launch_from_hop()
        elif st == "air":
            self.do_air(dt)
        elif st == "chase":
            self.do_chase(dt)
        elif st == "sleep_in":
            if self.st_t >= self.st_dur:
                self.state, self.st_t = "sleep", 0.0
                self.st_dur = random.uniform(20, 55)
                self.play("sleep")
                self.z_timer = 0.0
        elif st == "sleep":
            self.do_sleep(dt)
        elif st == "held":
            self.do_held(dt)
        self.update_particles(dt)
        self.update_view()

    def do_move(self, dt):
        p = self.platform
        if p is None:
            return self.enter_air()
        dx = self.mv_x - self.x
        dist = abs(dx)
        base = self.run_v if self.mv_kind == "run" else self.walk_v
        target = base
        if dist < 0.9 * self.H and self.mv_then in (None, "sleep"):
            target = max(0.3 * self.walk_v, base * dist / (0.9 * self.H))
        self.vx_cur += (target - self.vx_cur) * min(1.0, dt * 6)
        step = self.vx_cur * dt
        if dist <= max(step, 2.0) or self.st_t > self.st_dur:
            self.x = self.mv_x
            return self.arrive()
        self.facing = 1 if dx > 0 else -1
        self.x += self.facing * step
        self.play("run" if self.vx_cur > 0.62 * self.run_v else "walk")
        ref = self.run_v if self.anim == "run" else self.walk_v
        self.anim_speed = max(0.45, min(1.6, self.vx_cur / ref))

    def arrive(self):
        then = self.mv_then
        self.mv_then = None
        self.anim_speed = 1.0
        if then == "hop":
            self.start_prep()
        elif then == "sleep":
            self.vx_cur = 0
            self.start_sleep()
        else:
            self.vx_cur = 0
            self.start_idle()

    def do_launch_from_hop(self):
        if self.hop is None:
            return self.launch(self.x + self.facing * 80, self.y)
        p, tx = self.hop
        self.hop = None
        cur = self.world.find(p.key, tx)
        if cur is None:
            self.hop_resume = None
            self.pending = None
            return self.launch(self.x + self.facing * 80, self.y)
        self.launch(tx, cur.y, leave=True)

    def do_air(self, dt):
        self.vy += self.g * dt
        prev_y = self.y
        self.x += self.vx * dt
        self.y += self.vy * dt
        b = self.world.bounds
        if self.x < b[0] + self.hw * 0.5:
            self.x, self.vx = b[0] + self.hw * 0.5, abs(self.vx) * 0.3
        if self.x > b[2] - self.hw * 0.5:
            self.x, self.vx = b[2] - self.hw * 0.5, -abs(self.vx) * 0.3
        if self.vy > 0:
            best = None
            for p in self.world.plats:
                if p.key == self.ignore_key and self.y < p.y + 6 and p.x0 <= self.x <= p.x1:
                    continue
                if p.x0 <= self.x <= p.x1 and prev_y <= p.y + 0.5 and self.y >= p.y:
                    if best is None or p.y < best.y:
                        best = p
            if best is not None:
                self.land_on(best)
                if self.pending == "sleep" and self.state != "chase":
                    self.pending = None
                    self.queue = []
                    self.go_sleep_after_land(best)
                return
        if self.y > b[3] + 400:
            self.respawn()
            return
        v1 = 0.22 * self.vy_peak
        if self.vy < -v1:
            self.play("jump_up")
        elif self.vy > v1:
            self.play("fall")
        else:
            self.play("jump_peak")
        if abs(self.vx) > 5:
            self.facing = 1 if self.vx > 0 else -1

    def go_sleep_after_land(self, p):
        self.queue = []
        self.start_move(self.rand_x(p), "walk", then="sleep")

    def do_sleep(self, dt):
        self.z_timer += dt
        if self.z_timer > 1.7:
            self.z_timer = 0.0
            self.parts.append(dict(k="z", ox=self.facing * 0.25 * self.hw * 2, oy=-0.55 * self.H,
                                   vx=8.0, vy=-16.0, life=0.0, max=3.2, size=0.22 * self.H))
        wake = self.st_t >= self.st_dur
        if self.cfg["chase"]:
            cp = QCursor.pos()
            if math.hypot(cp.x() - self.sleep_cursor[0], cp.y() - self.sleep_cursor[1]) > 260:
                wake = True
        if wake:
            self.wake_up()

    def wake_up(self, startle=False):
        if startle:
            self.start_seq([("sleep_out", 1)])
            self.queue.append(("meow", 1))
        else:
            self.start_seq([("sleep_out", 1), ("yawn", 1), ("stretch", 1)])

    def do_held(self, dt):
        cp = QCursor.pos()
        nx, ny = cp.x() + self.grab_off[0], cp.y() + self.grab_off[1]
        t = time.perf_counter()
        self.drag_samples.append((t, nx, ny))
        self.drag_samples = [s for s in self.drag_samples if t - s[0] < 0.12]
        if abs(nx - self.x) > 1.5:
            self.facing = 1 if nx > self.x else -1
        self.x, self.y = nx, ny

    # ------------------------------------------------------------------ mouse
    def hit(self, gpos):
        fr, flip = self.cur_frame
        lx = gpos.x() - self.pos().x()
        ly = gpos.y() - self.pos().y()
        ax = fr["axf"] if flip else fr["ax"]
        dx = lx - (self.ww / 2 - ax)
        dy = ly - (self.wh - fr["h"] + self.sink)
        if dx < 0 or dy < 0 or dx >= fr["w"] or dy >= fr["h"]:
            return False
        img = fr["imgf"] if flip else fr["img"]
        px, py = int(dx * self.dpr), int(dy * self.dpr)
        if px >= img.width() or py >= img.height():
            return False
        return (img.pixel(px, py) >> 24) > 40

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.press_pos = e.globalPosition().toPoint()
            self.dragging = False
        elif e.button() == Qt.MouseButton.RightButton:
            self.menu.popup(e.globalPosition().toPoint())

    def mouseMoveEvent(self, e):
        if self.press_pos is None or not (e.buttons() & Qt.MouseButton.LeftButton):
            return
        gp = e.globalPosition().toPoint()
        if not self.dragging and (gp - self.press_pos).manhattanLength() > 6:
            self.dragging = True
            self.chase_active = False
            self.pending = None
            self.queue = []
            self.platform, self.plat_key = None, None
            self.state = "held"
            self.st_t = 0.0
            self.grab_off = (self.x - gp.x(), self.y - gp.y())
            self.drag_samples = []
            self.anim_speed = 1.0
            self.play("held")
            self.spawn_hearts(0)

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.MouseButton.LeftButton:
            return
        if self.dragging:
            self.dragging = False
            vx = vy = 0.0
            s = self.drag_samples
            if len(s) >= 2 and s[-1][0] - s[0][0] > 0.02:
                dt = s[-1][0] - s[0][0]
                vx, vy = (s[-1][1] - s[0][1]) / dt, (s[-1][2] - s[0][2]) / dt
            vx = max(-1500, min(1500, vx * 0.8))
            vy = max(-1500, min(1500, vy * 0.8))
            self.vx, self.vy = vx, vy
            self.vy_peak = max(abs(vy), 300.0)
            self.ignore_key = None
            self.enter_air()
        elif self.press_pos is not None:
            self.on_click()
        self.press_pos = None

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.state in ("idle", "seq", "move", "chase"):
            self.chase_active = False
            self.start_idle("sit", 3.5)
            self.spawn_hearts(6)

    def on_click(self):
        now = time.time()
        self.clicks = [t for t in self.clicks if now - t < 2.5] + [now]
        self.spawn_hearts(2)
        if self.state in ("sleep", "sleep_in"):
            self.wake_up(startle=True)
            return
        if self.platform is None:
            return
        if len(self.clicks) >= 5:                       # too much poking: run away
            self.clicks = []
            self.chase_active = False
            self.queue = []
            self.start_move(self.rand_x(self.platform, far=True), "run")
            return
        self.chase_active = False
        r = random.random()
        if r < 0.45:                                    # happy hop
            self.queue = []
            self.hop_resume = None
            self.vx = random.choice([-1, 1]) * 60 * self.s
            self.vy = -math.sqrt(2 * self.g * 0.55 * self.H)
            self.vy_peak = abs(self.vy)
            self.ignore_key = None
            self.platform, self.plat_key = None, None
            self.enter_air()
        elif r < 0.8:
            self.start_seq([("meow", 2), ("sit", 1)])
        else:
            self.start_seq([("play", 2)])

    # ------------------------------------------------------------------ particles
    def spawn_hearts(self, n):
        for _ in range(n):
            self.parts.append(dict(k="h", ox=random.uniform(-0.3, 0.3) * self.hw * 2, oy=-0.9 * self.H,
                                   vx=random.uniform(-14, 14), vy=random.uniform(-48, -30), life=-random.uniform(0, 0.35),
                                   max=1.3, size=0.17 * self.H))

    def update_particles(self, dt):
        for p in self.parts:
            p["life"] += dt
            if p["life"] > 0:
                p["ox"] += p["vx"] * dt
                p["oy"] += p["vy"] * dt
        self.parts = [p for p in self.parts if p["life"] < p["max"]]

    # ------------------------------------------------------------------ view
    def update_view(self):
        self.cur_frame = self.pick_frame()
        lx = round(self.x - self.ww / 2)
        ly = round(self.y - self.wh)
        if (lx, ly) != (self.pos().x(), self.pos().y()):
            self.move(lx, ly)
        # click-through unless the pointer is on a cat pixel (or dragging)
        over = self.state == "held" or self.hit(QCursor.pos())
        if over != self.over_cat:
            self.over_cat = over
        self.win.click_through(int(self.winId()), not over)
        key = (id(self.cur_frame[0]), self.cur_frame[1])
        if self.parts or key != self._draw_key:
            self._draw_key = key
            self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        fr, flip = self.cur_frame
        pm = fr["pmf"] if flip else fr["pm"]
        ax = fr["axf"] if flip else fr["ax"]
        p.drawPixmap(round(self.ww / 2 - ax), round(self.wh - fr["h"] + self.sink), pm)
        base_x, base_y = self.ww / 2, self.wh - self.sink
        for q in self.parts:
            if q["life"] < 0:
                continue
            t = q["life"] / q["max"]
            a = int(255 * (1 - t) ** 0.7)
            if q["k"] == "h":
                self.draw_heart(p, base_x + q["ox"], base_y + q["oy"], q["size"], a)
            else:
                f = QFont("Segoe UI", max(7, int(q["size"] * (0.8 + 0.6 * t))))
                f.setBold(True)
                p.setFont(f)
                p.setPen(QColor(110, 150, 235, a))
                p.drawText(QPointF(base_x + q["ox"], base_y + q["oy"]), "z")
        p.end()

    @staticmethod
    def draw_heart(p, cx, cy, s, alpha):
        path = QPainterPath()
        path.moveTo(cx, cy + s * 0.9)
        path.cubicTo(cx - s * 1.6, cy - s * 0.1, cx - s * 0.7, cy - s * 1.2, cx, cy - s * 0.35)
        path.cubicTo(cx + s * 0.7, cy - s * 1.2, cx + s * 1.6, cy - s * 0.1, cx, cy + s * 0.9)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 92, 130, alpha))
        p.drawPath(path)


# --------------------------------------------------------------------------- main
def _install_crash_log():
    path = os.path.join(os.path.dirname(settings_path()), "error.log")

    def hook(exc_type, exc, tb):
        try:
            import traceback
            with open(path, "a", encoding="utf-8") as f:
                f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + "".join(
                    traceback.format_exception(exc_type, exc, tb)) + "\n")
        except Exception:
            pass
    sys.excepthook = hook


def main():
    _install_crash_log()
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setQuitOnLastWindowClosed(False)
    lock = QLockFile(os.path.join(QDir.tempPath(), APP_NAME + ".lock"))
    if not lock.tryLock(100):
        return 0                      # already running
    cfg = load_settings()
    if cfg.get("skin") not in ANIMS:
        cfg["skin"] = DEFAULTS["skin"]
    if not isinstance(cfg.get("scale"), (int, float)) or not 0.2 <= cfg["scale"] <= 1.5:
        cfg["scale"] = DEFAULTS["scale"]
    cat = Cat(cfg)                    # noqa: F841 (kept alive by the event loop)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
