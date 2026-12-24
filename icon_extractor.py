"""
应用图标提取与主色调分析模块
负责从Windows可执行文件中提取图标，并分析图标的主色调
使用Windows API获取图标，通过像素颜色统计提取占比最大的颜色

注意：
- extract_dominant_color_from_exe() 可在任意线程调用（不依赖Qt GUI）
- extract_icon_from_exe() 和 get_app_icon_and_color() 必须在Qt GUI线程中调用
"""

import os
import shutil
import ctypes
import ctypes.wintypes
import threading
from collections import Counter

from PyQt5.QtGui import QImage, QPixmap
from PyQt5.QtCore import Qt
from PyQt5.QtWinExtras import QtWin


# Windows API常量和函数声明
user32 = ctypes.windll.user32
shell32 = ctypes.windll.shell32
gdi32 = ctypes.windll.gdi32

# 用于提取图标的Windows API
ExtractIconW = shell32.ExtractIconW
ExtractIconW.argtypes = [ctypes.wintypes.HMODULE, ctypes.wintypes.LPCWSTR, ctypes.wintypes.UINT]
ExtractIconW.restype = ctypes.wintypes.HICON

DestroyIcon = user32.DestroyIcon
DestroyIcon.argtypes = [ctypes.wintypes.HICON]
DestroyIcon.restype = ctypes.wintypes.BOOL

# 图标缓存，避免重复提取
_icon_cache = {}
_color_cache = {}

# find_exe_path 相关缓存：已查询结果 + 惰性构建的 .exe 文件索引
_find_path_cache = {}
_exe_index = None
_exe_index_lock = threading.Lock()
_FIND_MAX_DEPTH = 6


def _build_exe_index():
    """
    惰性构建常见安装目录下所有 .exe 文件的索引 {文件名小写: [路径,...]}
    只索引 .exe 文件，限制目录深度，避免全盘扫描过慢。
    进程内只构建一次，供 find_exe_path 多次快速查询（覆盖深层安装目录的应用，
    如 WPS、VALORANT 等）。

    只扫描「高价值」安装目录（Program Files 等），避免遍历 AppData 下的海量
    缓存目录导致启动卡顿；其它位置的应用一般已由监控进程记录 exe_path。
    """
    global _exe_index
    index = {}
    local = os.environ.get('LOCALAPPDATA', '')
    common_dirs = [
        os.environ.get('ProgramFiles', 'C:\\Program Files'),
        os.environ.get('ProgramFiles(x86)', 'C:\\Program Files (x86)'),
        os.path.join(local, 'Programs'),   # VS Code、Discord 等多安装于此
        os.path.join(local, 'Kingsoft'),   # WPS Office 安装于此
        'C:\\Riot Games',                  # VALORANT / 拳头游戏
    ]
    for base in common_dirs:
        if not base or not os.path.isdir(base):
            continue
        base_norm = os.path.normcase(base)
        for root, dirs, files in os.walk(base):
            # 目录深度超出限制则剪枝，避免扫到过深的无用目录
            depth = os.path.normcase(root)[len(base_norm):].count(os.sep)
            if depth > _FIND_MAX_DEPTH:
                dirs[:] = []
                continue
            for f in files:
                if f.lower().endswith('.exe'):
                    index.setdefault(f.lower(), []).append(os.path.join(root, f))
    _exe_index = index
    return index


def find_exe_path(app_name):
    """
    根据应用名称查找可执行文件的完整路径
    依次搜索：系统PATH、常见安装目录（含深层子目录，覆盖 WPS、VALORANT 等）

    参数:
        app_name: 应用名称，如"chrome.exe"

    返回:
        可执行文件的完整路径，找不到则返回None
    """
    if not app_name or not app_name.lower().endswith('.exe'):
        return None

    key = app_name.lower()
    if key in _find_path_cache:
        return _find_path_cache[key]

    # 1. 搜索PATH环境变量（shutil.which 更可靠，兼容 PATHEXT）
    found = shutil.which(app_name)
    if found:
        _find_path_cache[key] = found
        return found

    # 2. 惰性构建 .exe 文件索引，支持深层安装目录
    global _exe_index
    if _exe_index is None:
        with _exe_index_lock:
            if _exe_index is None:
                _exe_index = _build_exe_index()
    candidates = _exe_index.get(key)
    if candidates:
        found = candidates[0]
        _find_path_cache[key] = found
        return found

    _find_path_cache[key] = None
    return None


def extract_dominant_color_from_exe(exe_path):
    """
    从可执行文件的图标中提取主色调（不依赖Qt GUI，可在后台线程调用）
    使用Windows GDI API直接读取图标位图数据

    参数:
        exe_path: 可执行文件的完整路径

    返回:
        十六进制颜色字符串，如"#4285F4"，提取失败返回None
    """
    if not exe_path or not os.path.isfile(exe_path):
        return None

    # 检查缓存
    if exe_path in _color_cache:
        return _color_cache[exe_path]

    try:
        hicon = ExtractIconW(None, exe_path, 0)
        if not hicon or hicon <= 1:
            return None

        # 使用GetIconInfo获取图标的位图信息
        class ICONINFO(ctypes.Structure):
            _fields_ = [
                ("fIcon", ctypes.wintypes.BOOL),
                ("xHotspot", ctypes.wintypes.DWORD),
                ("yHotspot", ctypes.wintypes.DWORD),
                ("hbmMask", ctypes.wintypes.HBITMAP),
                ("hbmColor", ctypes.wintypes.HBITMAP),
            ]

        icon_info = ICONINFO()
        if not user32.GetIconInfo(hicon, ctypes.byref(icon_info)):
            DestroyIcon(hicon)
            return None

        # 获取颜色位图
        hbm_color = icon_info.hbmColor
        if not hbm_color:
            hbm_color = icon_info.hbmMask

        # 获取位图信息
        class BITMAP(ctypes.Structure):
            _fields_ = [
                ("bmType", ctypes.c_long),
                ("bmWidth", ctypes.c_long),
                ("bmHeight", ctypes.c_long),
                ("bmWidthBytes", ctypes.c_long),
                ("bmPlanes", ctypes.c_ushort),
                ("bmBitsPixel", ctypes.c_ushort),
                ("bmBits", ctypes.c_void_p),
            ]

        bmp = BITMAP()
        if not gdi32.GetObjectW(hbm_color, ctypes.sizeof(BITMAP), ctypes.byref(bmp)):
            DestroyIcon(hicon)
            return None

        width = bmp.bmWidth
        height = bmp.bmHeight

        if width <= 0 or height <= 0:
            DestroyIcon(hicon)
            return None

        # 创建兼容DC和位图来读取像素数据
        hdc_screen = user32.GetDC(None)
        hdc_mem = gdi32.CreateCompatibleDC(hdc_screen)

        class BITMAPINFOHEADER(ctypes.Structure):
            _fields_ = [
                ("biSize", ctypes.wintypes.DWORD),
                ("biWidth", ctypes.c_long),
                ("biHeight", ctypes.c_long),
                ("biPlanes", ctypes.wintypes.WORD),
                ("biBitCount", ctypes.wintypes.WORD),
                ("biCompression", ctypes.wintypes.DWORD),
                ("biSizeImage", ctypes.wintypes.DWORD),
                ("biXPelsPerMeter", ctypes.c_long),
                ("biYPelsPerMeter", ctypes.c_long),
                ("biClrUsed", ctypes.wintypes.DWORD),
                ("biClrImportant", ctypes.wintypes.DWORD),
            ]

        bmi = BITMAPINFOHEADER()
        bmi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        bmi.biWidth = width
        bmi.biHeight = -height  # 负值表示从上到下的位图
        bmi.biPlanes = 1
        bmi.biBitCount = 32  # 32位ARGB
        bmi.biCompression = 0  # BI_RGB

        pixel_count = width * height
        pixel_buffer = (ctypes.c_ubyte * (pixel_count * 4))()

        hbm_old = gdi32.SelectObject(hdc_mem, hbm_color)

        result = gdi32.GetDIBits(
            hdc_mem, hbm_color, 0, height,
            pixel_buffer,
            ctypes.cast(ctypes.byref(bmi), ctypes.c_void_p),
            0
        )

        gdi32.SelectObject(hdc_mem, hbm_old)
        gdi32.DeleteDC(hdc_mem)
        user32.ReleaseDC(None, hdc_screen)

        if not result:
            DestroyIcon(hicon)
            return None

        # 统计颜色
        color_counter = Counter()
        for i in range(pixel_count):
            offset = i * 4
            b = pixel_buffer[offset]
            g = pixel_buffer[offset + 1]
            r = pixel_buffer[offset + 2]
            a = pixel_buffer[offset + 3]

            # 跳过透明像素
            if a < 128:
                continue
            # 跳过接近纯黑和纯白的像素（通常是背景或边框）
            if r < 20 and g < 20 and b < 20:
                continue
            if r > 235 and g > 235 and b > 235:
                continue
            # 颜色量化，合并相近颜色
            qr = (r // 32) * 32
            qg = (g // 32) * 32
            qb = (b // 32) * 32
            # 过滤量化后为纯黑的颜色
            if qr == 0 and qg == 0 and qb == 0:
                continue
            color_counter[(qr, qg, qb)] += 1

        DestroyIcon(hicon)

        if not color_counter:
            return None

        # 颜色选择策略：
        # 1. 先取频率最高的前5种颜色（保证是图标中的大面积颜色）
        # 2. 在这5种中选饱和度最高的（排除灰暗的背景色）
        # 这样既不会选到面积小但高饱和度的颜色（如微信的红色气泡），
        # 也不会选到面积大但灰暗的颜色（如某些图标的灰色背景）
        top_colors = color_counter.most_common(5)

        def saturation(rgb):
            """计算RGB颜色的饱和度（0~1）"""
            r, g, b = rgb[0] / 255.0, rgb[1] / 255.0, rgb[2] / 255.0
            max_c = max(r, g, b)
            min_c = min(r, g, b)
            if max_c == 0:
                return 0
            return (max_c - min_c) / max_c

        # 在频率前5中选饱和度最高的
        best_color = max(top_colors, key=lambda item: saturation(item[0]))[0]

        hex_color = "#{:02X}{:02X}{:02X}".format(*best_color)

        _color_cache[exe_path] = hex_color
        return hex_color

    except Exception:
        return None


def extract_icon_from_exe(exe_path, size=32):
    """
    从可执行文件中提取图标，返回QPixmap
    注意：此函数必须在Qt GUI线程中调用

    参数:
        exe_path: 可执行文件的完整路径
        size: 图标尺寸（像素）

    返回:
        QPixmap对象，提取失败返回None
    """
    if not exe_path or not os.path.isfile(exe_path):
        return None

    # 检查缓存
    cache_key = f"{exe_path}_{size}"
    if cache_key in _icon_cache:
        return _icon_cache[cache_key]

    try:
        hicon = ExtractIconW(None, exe_path, 0)
        if not hicon or hicon <= 1:
            return None

        # 将HICON转换为QPixmap（使用QtWin.fromHICON）
        pixmap = QtWin.fromHICON(hicon)
        DestroyIcon(hicon)

        if pixmap.isNull():
            return None

        # 缩放到指定尺寸
        pixmap = pixmap.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        _icon_cache[cache_key] = pixmap
        return pixmap

    except Exception:
        return None


def get_app_icon_and_color(app_name, db=None):
    """
    获取应用的图标和主色调（必须在Qt GUI线程中调用）
    优先使用数据库中保存的exe_path，否则尝试搜索

    参数:
        app_name: 应用名称，如"chrome.exe"
        db: 数据库实例（可选，用于获取保存的exe_path）

    返回:
        (icon_pixmap, color_hex) 元组
        icon_pixmap: QPixmap对象，找不到图标时为None
        color_hex: 十六进制颜色字符串，提取失败时为None
    """
    # 优先从数据库获取exe_path
    exe_path = None
    if db:
        exe_path = db.get_app_exe_path(app_name)

    # 数据库中没有则搜索
    if not exe_path:
        exe_path = find_exe_path(app_name)

    icon_pixmap = extract_icon_from_exe(exe_path, size=24) if exe_path else None
    color_hex = extract_dominant_color_from_exe(exe_path) if exe_path else None
    return icon_pixmap, color_hex


def get_app_color_from_icon(app_name, db=None):
    """
    仅获取应用图标的主色调（不依赖Qt GUI，可在后台线程调用）
    供color_manager在监控线程中使用

    参数:
        app_name: 应用名称，如"chrome.exe"
        db: 数据库实例（可选）

    返回:
        十六进制颜色字符串，提取失败返回None
    """
    exe_path = None
    if db:
        exe_path = db.get_app_exe_path(app_name)

    if not exe_path:
        exe_path = find_exe_path(app_name)

    if exe_path:
        return extract_dominant_color_from_exe(exe_path)
    return None
