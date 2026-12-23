"""
颜色管理模块
负责为不同的应用分配和管理颜色
优先从应用图标中提取主色调，提取失败时回退到预定义调色板

注意：此模块在后台监控线程中调用，不能使用Qt GUI相关功能
"""

from icon_extractor import extract_dominant_color_from_exe

# 预定义的调色板，包含20种区分度较高的颜色（作为图标提取失败时的回退方案）
COLOR_PALETTE = [
    "#4E79A7",  # 蓝色
    "#F28E2B",  # 橙色
    "#E15759",  # 红色
    "#76B7B2",  # 青色
    "#59A14F",  # 绿色
    "#EDC948",  # 黄色
    "#B07AA1",  # 紫色
    "#FF9DA7",  # 粉色
    "#9C755F",  # 棕色
    "#BAB0AC",  # 灰色
    "#86BCB6",  # 薄荷绿
    "#8CD17D",  # 浅绿
    "#B6992D",  # 深黄
    "#499894",  # 深青
    "#D37295",  # 玫红
    "#FABFD2",  # 浅粉
    "#D4A6C8",  # 淡紫
    "#A0CBE8",  # 浅蓝
    "#FFBE7D",  # 浅橙
    "#D7B5A6",  # 米色
]

# 颜色索引计数器（仅在回退方案中使用）
_color_index = 0


def _get_fallback_color():
    """获取回退调色板中的下一个颜色，循环使用"""
    global _color_index
    color = COLOR_PALETTE[_color_index % len(COLOR_PALETTE)]
    _color_index += 1
    return color


def get_color_for_app(app_name, db, exe_path=None):
    """
    获取指定应用的颜色
    优先从图标提取主色调，提取失败时使用回退调色板
    如果数据库中已有颜色记录则直接使用

    参数:
        app_name: 应用名称，如"chrome.exe"
        db: 数据库实例
        exe_path: 可执行文件完整路径（可选，优先使用）

    返回:
        十六进制颜色字符串
    """
    # 先检查数据库中是否已有颜色
    existing_color = db.get_app_color(app_name)
    if existing_color:
        return existing_color

    # 尝试从图标提取主色调
    if exe_path:
        dominant_color = extract_dominant_color_from_exe(exe_path)
    else:
        # 如果没有传入exe_path，尝试从数据库获取
        saved_path = db.get_app_exe_path(app_name)
        if saved_path:
            dominant_color = extract_dominant_color_from_exe(saved_path)
        else:
            dominant_color = None

    if dominant_color:
        db.get_or_create_app(app_name, dominant_color, exe_path)
        return dominant_color

    # 提取失败，使用回退调色板
    fallback_color = _get_fallback_color()
    db.get_or_create_app(app_name, fallback_color, exe_path)
    return fallback_color
