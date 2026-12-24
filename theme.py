"""
粘土拟态主题配置
支持粉色、薄荷绿、白色（日间）与黑色（夜间）四种主题切换

说明：
- 四套主题使用相同的控件布局与交互，仅切换配色。
- Qt QSS 无法完全实现 CSS 的多重 box-shadow，因此采用「大圆角 + 柔和渐变 +
  主题色边框」来还原粘土拟态的软糯质感。
- 阴影/圆角/间距共用，仅色彩随主题切换。
"""

import re

from PyQt5.QtCore import QObject, pyqtSignal
from PyQt5.QtGui import QColor


# ======================== 主题数据定义 ========================

class ThemeColors:
    """单个主题的所有颜色与样式常量集合"""

    def __init__(self, data):
        for key, value in data.items():
            setattr(self, key, value)


_PINK_DATA = {
    "name": "pink",
    "display_name": "粉色主题",

    # 背景（由深到浅，均为极浅的粉色系，禁止纯黑）
    "bg_darkest": "#fff0f5",
    "bg_dark": "#fff5f7",          # 主窗口背景
    "bg_card": "#ffffff",          # 卡片起始色
    "bg_card_end": "#fdf2f8",      # 卡片结束色（pink-50）
    "bg_control": "#fbcfe8",       # 控件背景（pink-200）
    "bg_control_hover": "#f9a8d4", # pink-300
    "bg_control_pressed": "#f472b6",  # pink-400
    "alternate_bg": "#fff0f5",

    # 主题强调色（按钮渐变：pink-300 -> pink-400）
    "accent": "#f9a8d4",           # pink-300
    "accent_strong": "#f472b6",    # pink-400
    "accent_dark": "#be185d",      # pink-700
    "accent_text": "#db2777",      # pink-600

    # 按钮专用渐变（粉色保持原样：pink-300 -> pink-400，白字对比度充足）
    "button_top": "#f9a8d4",       # pink-300
    "button_bottom": "#f472b6",    # pink-400
    "button_hover_top": "#fbcfe8", # pink-200（悬停顶部略亮）

    # 文字（标题/正文/弱化/禁用）
    "text_primary": "#be185d",     # pink-700，标题
    "text_secondary": "#db2777",   # pink-600，正文
    "text_muted": "#f472b6",       # pink-400，弱化文字
    "text_disabled": "#f9a8d4",    # pink-300，禁用文字
    "button_text": "#ffffff",      # 按钮文字（共用白色）

    # 边框（半透明主题色，不抢视觉重心）
    "border": "rgba(190, 24, 93, 0.15)",
    "border_strong": "rgba(190, 24, 93, 0.25)",
    "border_dim": "rgba(190, 24, 93, 0.08)",

    # 交互状态背景
    "hover_bg": "rgba(249, 168, 212, 0.35)",
    "selected_bg": "rgba(249, 168, 212, 0.45)",
    "pressed_bg": "rgba(244, 114, 182, 0.55)",

    # 输入框（共用中性灰，不随主题变色）
    "input_bg_top": "#f3f4f6",     # gray-100
    "input_bg_bottom": "#e5e7eb",  # gray-200
    "input_text": "#db2777",       # pink-600

    # Focus 外发光环（theme-pink：rgba(248,180,217,0.3)）
    "focus_glow": "rgba(248, 180, 217, 0.3)",
    "focus_glow_hex": "#f8b4d9",

    # 日历弹窗配色
    "calendar_selected_bg": "#f472b6",   # pink-400
    "calendar_selected_text": "#ffffff",
    "calendar_today_bg": "#fbcfe8",      # pink-200
    "calendar_today_border": "#be185d",  # pink-700
    "calendar_today_text": "#be185d",
    "calendar_nav_bg": "#fbcfe8",
    "calendar_week_text": "#f472b6",
    "calendar_outside_text": "#f9a8d4",

    # 字体（优先圆润中文字体，避免 Inter/Roboto/Geist）
    "font_family": "'Microsoft YaHei', 'PingFang SC', 'Hiragino Sans GB', sans-serif",
    "font_title": "'Microsoft YaHei', 'PingFang SC', 'Hiragino Sans GB', sans-serif",

    # 字号（共用）
    "font_size_normal": "12px",
    "font_size_small": "10px",
    "font_size_large": "13px",
    "font_size_title": "14px",

    # 标题栏尺寸
    "title_bar_height": 40,
    "title_button_size": 26,

    # Matplotlib 图表配色（matplotlib 不接受 CSS rgba 字符串，必须为元组或 hex）
    "mpl_bg": "#fff5f7",
    "mpl_axes_bg": "#ffffff",
    "mpl_text": "#be185d",
    "mpl_tick": "#db2777",
    "mpl_spine": (0.745, 0.094, 0.357, 0.25),
    "mpl_grid": (0.745, 0.094, 0.357, 0.1),
    "mpl_tooltip_bg": "#ffffff",
    "mpl_tooltip_text": "#be185d",
    "mpl_tooltip_border": (0.745, 0.094, 0.357, 0.3),
    "mpl_other_color": "#f472b6",
}


_MINT_DATA = {
    "name": "mint",
    "display_name": "薄荷绿主题",

    # 背景（极浅的薄荷绿色系）
    "bg_darkest": "#ecfdf5",
    "bg_dark": "#f0fdf4",
    "bg_card": "#ffffff",
    "bg_card_end": "#ecfdf5",      # emerald-50
    "bg_control": "#a7f3d0",       # 主色 #a7f3d0
    "bg_control_hover": "#6ee7b7", # emerald-300
    "bg_control_pressed": "#34d399",  # emerald-400
    "alternate_bg": "#ecfdf5",

    # 主题强调色（按钮渐变：#a7f3d0 -> emerald-300）
    "accent": "#a7f3d0",
    "accent_strong": "#6ee7b7",    # emerald-300
    "accent_dark": "#047857",      # emerald-700
    "accent_text": "#059669",      # emerald-600

    # 按钮专用渐变（薄荷绿加深为 emerald-400 -> emerald-500，保证白字清晰）
    "button_top": "#34d399",       # emerald-400
    "button_bottom": "#10b981",    # emerald-500
    "button_hover_top": "#6ee7b7", # emerald-300（悬停顶部略亮）

    # 文字
    "text_primary": "#047857",     # emerald-700
    "text_secondary": "#059669",   # emerald-600
    "text_muted": "#34d399",       # emerald-400
    "text_disabled": "#6ee7b7",    # emerald-300
    "button_text": "#ffffff",

    # 边框
    "border": "rgba(4, 120, 87, 0.15)",
    "border_strong": "rgba(4, 120, 87, 0.25)",
    "border_dim": "rgba(4, 120, 87, 0.08)",

    # 交互状态背景
    "hover_bg": "rgba(167, 243, 208, 0.40)",
    "selected_bg": "rgba(167, 243, 208, 0.50)",
    "pressed_bg": "rgba(110, 231, 183, 0.60)",

    # 输入框（共用中性灰）
    "input_bg_top": "#f3f4f6",
    "input_bg_bottom": "#e5e7eb",
    "input_text": "#059669",       # emerald-600

    # Focus 外发光环（theme-mint：rgba(167,243,208,0.35)）
    "focus_glow": "rgba(167, 243, 208, 0.35)",
    "focus_glow_hex": "#a7f3d0",

    # 日历弹窗配色
    "calendar_selected_bg": "#6ee7b7",   # emerald-300
    "calendar_selected_text": "#ffffff",
    "calendar_today_bg": "#a7f3d0",      # 主色
    "calendar_today_border": "#047857",  # emerald-700
    "calendar_today_text": "#047857",
    "calendar_nav_bg": "#a7f3d0",
    "calendar_week_text": "#34d399",
    "calendar_outside_text": "#6ee7b7",

    # 字体
    "font_family": "'Microsoft YaHei', 'PingFang SC', 'Hiragino Sans GB', sans-serif",
    "font_title": "'Microsoft YaHei', 'PingFang SC', 'Hiragino Sans GB', sans-serif",

    # 字号（共用）
    "font_size_normal": "12px",
    "font_size_small": "10px",
    "font_size_large": "13px",
    "font_size_title": "14px",

    # 标题栏尺寸
    "title_bar_height": 40,
    "title_button_size": 26,

    # Matplotlib 图表配色
    "mpl_bg": "#f0fdf4",
    "mpl_axes_bg": "#ffffff",
    "mpl_text": "#047857",
    "mpl_tick": "#059669",
    "mpl_spine": (0.016, 0.471, 0.341, 0.25),
    "mpl_grid": (0.016, 0.471, 0.341, 0.1),
    "mpl_tooltip_bg": "#ffffff",
    "mpl_tooltip_text": "#047857",
    "mpl_tooltip_border": (0.016, 0.471, 0.341, 0.3),
    "mpl_other_color": "#6ee7b7",
}

_WHITE_DATA = dict(_PINK_DATA, **{
    "name": "white",
    "display_name": "白色主题",
    "bg_darkest": "#f1f3f5",
    "bg_dark": "#f7f8fa",
    "bg_card": "#ffffff",
    "bg_card_end": "#f1f3f5",
    "bg_control": "#e2e6ea",
    "bg_control_hover": "#d3d9df",
    "bg_control_pressed": "#c2cad2",
    "alternate_bg": "#f1f3f5",
    "accent": "#8b95a1",
    "accent_strong": "#697582",
    "accent_dark": "#343a40",
    "accent_text": "#495057",
    "button_top": "#8b95a1",
    "button_bottom": "#697582",
    "button_hover_top": "#aab2bb",
    "text_primary": "#212529",
    "text_secondary": "#495057",
    "text_muted": "#6c757d",
    "text_disabled": "#adb5bd",
    "button_text": "#ffffff",
    "border": "rgba(52, 58, 64, 0.18)",
    "border_strong": "rgba(52, 58, 64, 0.30)",
    "border_dim": "rgba(52, 58, 64, 0.10)",
    "hover_bg": "rgba(108, 117, 125, 0.14)",
    "selected_bg": "rgba(108, 117, 125, 0.22)",
    "pressed_bg": "rgba(108, 117, 125, 0.30)",
    "input_bg_top": "#ffffff",
    "input_bg_bottom": "#e9ecef",
    "input_text": "#343a40",
    "focus_glow": "rgba(108, 117, 125, 0.25)",
    "focus_glow_hex": "#6c757d",
    "calendar_selected_bg": "#6c757d",
    "calendar_selected_text": "#ffffff",
    "calendar_today_bg": "#e2e6ea",
    "calendar_today_border": "#495057",
    "calendar_today_text": "#212529",
    "calendar_nav_bg": "#e2e6ea",
    "calendar_week_text": "#6c757d",
    "calendar_outside_text": "#adb5bd",
    "mpl_bg": "#f7f8fa",
    "mpl_axes_bg": "#ffffff",
    "mpl_text": "#212529",
    "mpl_tick": "#495057",
    "mpl_spine": (0.20, 0.23, 0.25, 0.25),
    "mpl_grid": (0.20, 0.23, 0.25, 0.10),
    "mpl_tooltip_bg": "#ffffff",
    "mpl_tooltip_text": "#212529",
    "mpl_tooltip_border": (0.20, 0.23, 0.25, 0.30),
    "mpl_other_color": "#adb5bd",
})

_BLACK_DATA = dict(_PINK_DATA, **{
    "name": "black",
    "display_name": "黑色主题",
    "bg_darkest": "#111315",
    "bg_dark": "#181a1b",
    "bg_card": "#222526",
    "bg_card_end": "#1c1f20",
    "bg_control": "#34393b",
    "bg_control_hover": "#454c4e",
    "bg_control_pressed": "#596164",
    "alternate_bg": "#202324",
    "accent": "#6c8ea0",
    "accent_strong": "#83a9bb",
    "accent_dark": "#b2d0dd",
    "accent_text": "#a9c8d5",
    "button_top": "#526e7b",
    "button_bottom": "#3e5864",
    "button_hover_top": "#698895",
    "text_primary": "#f1f3f4",
    "text_secondary": "#d0d5d7",
    "text_muted": "#aab2b6",
    "text_disabled": "#747d81",
    "button_text": "#ffffff",
    "border": "rgba(220, 228, 231, 0.18)",
    "border_strong": "rgba(220, 228, 231, 0.30)",
    "border_dim": "rgba(220, 228, 231, 0.10)",
    "hover_bg": "rgba(160, 181, 190, 0.16)",
    "selected_bg": "rgba(160, 181, 190, 0.24)",
    "pressed_bg": "rgba(160, 181, 190, 0.32)",
    "input_bg_top": "#292d2f",
    "input_bg_bottom": "#202426",
    "input_text": "#f1f3f4",
    "focus_glow": "rgba(131, 169, 187, 0.32)",
    "focus_glow_hex": "#83a9bb",
    "calendar_selected_bg": "#526e7b",
    "calendar_selected_text": "#ffffff",
    "calendar_today_bg": "#34393b",
    "calendar_today_border": "#a9c8d5",
    "calendar_today_text": "#f1f3f4",
    "calendar_nav_bg": "#34393b",
    "calendar_week_text": "#aab2b6",
    "calendar_outside_text": "#747d81",
    "mpl_bg": "#181a1b",
    "mpl_axes_bg": "#222526",
    "mpl_text": "#f1f3f4",
    "mpl_tick": "#d0d5d7",
    "mpl_spine": (0.86, 0.89, 0.90, 0.30),
    "mpl_grid": (0.86, 0.89, 0.90, 0.12),
    "mpl_tooltip_bg": "#222526",
    "mpl_tooltip_text": "#f1f3f4",
    "mpl_tooltip_border": (0.86, 0.89, 0.90, 0.35),
    "mpl_other_color": "#8b969b",
})


def _rgba_to_mpl(rgba_str):
    """将 Qt/CSS 用的 rgba(r,g,b,a) 字符串转换为 matplotlib 可用的 (r,g,b,a) 元组"""
    m = re.match(r"rgba\((\d+),\s*(\d+),\s*(\d+),\s*([\d.]+)\)", rgba_str)
    if m:
        r, g, b, a = (float(x) for x in m.groups())
        return (r / 255.0, g / 255.0, b / 255.0, a)
    return rgba_str


def qcolor(color_str, fallback="#000000"):
    """
    将主题色字符串解析为 QColor

    注意：QColor 不支持 CSS 的 rgba(r,g,b,a浮点) 格式（会解析失败返回纯黑），
    而 QSS 支持。自定义委托绘制时不能直接用 QColor(current.selected_bg)，
    必须经由本函数转换。

    参数:
        color_str: 形如 "#RRGGBB" 或 "rgba(r,g,b,a)"（a 为 0~1 浮点）的颜色字符串
        fallback: 解析失败时的兜底颜色

    返回:
        QColor 对象
    """
    if color_str:
        m = re.match(r"rgba\((\d+),\s*(\d+),\s*(\d+),\s*([\d.]+)\)", color_str)
        if m:
            r, g, b, a = (float(x) for x in m.groups())
            return QColor(int(r), int(g), int(b), int(a * 255))
        return QColor(color_str)
    return QColor(fallback)


# ======================== 主题管理器 ========================

class ThemeManager(QObject):
    """主题管理器：负责当前主题切换、持久化与样式生成"""

    # 当主题发生切换时发射，通知所有界面重新应用样式
    theme_changed = pyqtSignal()

    _THEMES = {
        "pink": ThemeColors(_PINK_DATA),
        "mint": ThemeColors(_MINT_DATA),
        "white": ThemeColors(_WHITE_DATA),
        "black": ThemeColors(_BLACK_DATA),
    }

    def __init__(self, settings=None):
        super().__init__()
        self._settings = settings
        self._current_key = self._load_key()

    def _load_key(self):
        """从设置中读取主题键，默认粉色"""
        if self._settings:
            key = self._settings.get("theme", "pink")
            if key in self._THEMES:
                return key
        return "pink"

    @property
    def current(self):
        """当前主题的 ThemeColors 实例"""
        return self._THEMES[self._current_key]

    @property
    def current_key(self):
        """当前主题键"""
        return self._current_key

    def get_theme_keys(self):
        """返回所有可用主题键"""
        return list(self._THEMES.keys())

    def get_theme_display_name(self, key):
        """返回主题显示名称"""
        return self._THEMES[key].display_name

    def set_theme(self, key):
        """切换主题并持久化到设置文件"""
        if key == self._current_key or key not in self._THEMES:
            return
        self._current_key = key
        if self._settings:
            self._settings.set("theme", key)
            self._settings.save()
        self.theme_changed.emit()

    def preview_theme(self, key):
        """仅预览主题，不写入设置文件；取消设置时可无痕恢复"""
        if key not in self._THEMES or key == self._current_key:
            return
        self._current_key = key
        self.theme_changed.emit()

    def commit_theme(self, key=None):
        """确认主题：切换并持久化到设置文件"""
        if key is not None:
            if key not in self._THEMES:
                return
            changed = key != self._current_key
            self._current_key = key
        else:
            changed = False
        if self._settings:
            self._settings.set("theme", self._current_key)
            self._settings.save()
        if changed:
            self.theme_changed.emit()

    # 便捷访问器：theme_manager.text_primary 等价于 theme_manager.current.text_primary
    def __getattr__(self, name):
        return getattr(self.current, name)

    # ======================== 常用 QSS 生成器 ========================

    def _card_gradient(self):
        """卡片弱渐变：from-white to-theme-50"""
        t = self.current
        return f"qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {t.bg_card}, stop:1 {t.bg_card_end})"

    def _button_gradient(self):
        """按钮渐变：button_top -> button_bottom（各主题专属，确保白字清晰）"""
        t = self.current
        return f"qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {t.button_top}, stop:1 {t.button_bottom})"

    def _button_gradient_hover(self):
        """按钮悬停渐变：顶部略亮"""
        t = self.current
        return f"qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {t.button_hover_top}, stop:1 {t.button_top})"

    def _input_gradient(self):
        """输入框渐变：gray-100 -> gray-200"""
        t = self.current
        return f"qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {t.input_bg_top}, stop:1 {t.input_bg_bottom})"

    def main_window_style(self):
        """主窗口全局样式表"""
        t = self.current
        card_grad = self._card_gradient()
        return f"""
        QMainWindow {{
            background-color: {t.bg_dark};
        }}
        QTabWidget::pane {{
            border: none;
            background-color: {t.bg_dark};
            top: -1px;
        }}
        QTabBar {{
            background-color: {t.bg_dark};
            padding: 6px 0px 0px 12px;
        }}
        QTabBar::tab {{
            background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {t.bg_card}, stop:1 {t.bg_card_end});
            color: {t.text_secondary};
            border: 1px solid {t.border};
            border-radius: 18px;
            padding: 8px 28px;
            margin: 2px 5px 2px 5px;
            font-size: {t.font_size_large};
            font-family: {t.font_family};
        }}
        QTabBar::tab:selected {{
            background: {t.bg_control};
            color: {t.text_primary};
            border: 1px solid {t.accent_strong};
            font-weight: bold;
        }}
        QTabBar::tab:hover:!selected {{
            background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {t.bg_card}, stop:1 {t.hover_bg});
            color: {t.text_primary};
            border: 1px solid {t.border_strong};
        }}
        QPushButton {{
            background: {self._button_gradient()};
            color: {t.button_text};
            border: none;
            border-radius: 16px;
            padding: 6px 16px;
            font-size: {t.font_size_normal};
            font-family: {t.font_family};
            font-weight: bold;
        }}
        QPushButton:hover {{
            background: {self._button_gradient_hover()};
        }}
        QPushButton:pressed {{
            background: {t.accent_dark};
        }}
        QPushButton:disabled {{
            background: {t.border};
            color: {t.text_disabled};
        }}
        QTableWidget {{
            background-color: {t.bg_dark};
            color: {t.text_primary};
            gridline-color: {t.border_dim};
            border: 1px solid {t.border};
            border-radius: 20px;
            font-size: {t.font_size_normal};
            font-family: {t.font_family};
            alternate-background-color: {t.alternate_bg};
        }}
        QTableWidget::item {{
            padding: 4px;
            border: none;
        }}
        QTableWidget::item:selected {{
            background-color: {t.selected_bg};
            color: {t.text_primary};
        }}
        QTableWidget::item:hover {{
            background-color: {t.hover_bg};
        }}
        QHeaderView::section {{
            background: {card_grad};
            color: {t.text_primary};
            padding: 6px;
            border: 1px solid {t.border};
            border-radius: 0px;
            font-size: {t.font_size_normal};
            font-weight: bold;
            font-family: {t.font_family};
        }}
        QTableCornerButton::section {{
            background-color: {t.bg_card};
            border: 1px solid {t.border};
        }}
        QLineEdit {{
            background: {self._input_gradient()};
            color: {t.input_text};
            border: 1px solid {t.border};
            border-radius: 12px;
            padding: 4px 10px;
            font-size: {t.font_size_normal};
            font-family: {t.font_family};
        }}
        QLineEdit:focus {{
            border: 2px solid {t.accent};
        }}
        QComboBox {{
            background: {self._input_gradient()};
            color: {t.text_primary};
            border: 1px solid {t.border};
            border-radius: 12px;
            padding: 4px 10px;
            font-family: {t.font_family};
        }}
        QComboBox:hover {{
            border: 1px solid {t.accent};
        }}
        QComboBox::drop-down {{
            border: none;
            width: 24px;
        }}
        QComboBox QAbstractItemView {{
            background-color: {t.bg_card};
            color: {t.text_primary};
            border: 1px solid {t.border};
            border-radius: 12px;
            selection-background-color: {t.selected_bg};
        }}
        QSpinBox {{
            background: {self._input_gradient()};
            color: {t.text_primary};
            border: 1px solid {t.border};
            border-radius: 12px;
            padding: 4px;
            font-family: {t.font_family};
        }}
        QSpinBox:focus {{
            border: 2px solid {t.accent};
        }}
        QCheckBox {{
            color: {t.text_primary};
            font-family: {t.font_family};
        }}
        QCheckBox::indicator {{
            width: 18px;
            height: 18px;
            background-color: {t.bg_card};
            border: 1px solid {t.border};
            border-radius: 6px;
        }}
        QCheckBox::indicator:checked {{
            background-color: {t.accent};
            border: 1px solid {t.accent_strong};
        }}
        QSplitter::handle {{
            background-color: {t.border};
            border-radius: 2px;
        }}
        QLabel {{
            color: {t.text_primary};
            font-family: {t.font_family};
        }}
        QFrame {{
            background-color: {t.bg_dark};
        }}
        QDialog {{
            background-color: {t.bg_dark};
        }}
        QMenu {{
            background-color: {t.bg_card};
            color: {t.text_primary};
            border: 1px solid {t.border};
            border-radius: 14px;
            padding: 6px;
        }}
        QMenu::item {{
            padding: 8px 24px;
            border-radius: 10px;
        }}
        QMenu::item:selected {{
            background-color: {t.hover_bg};
            color: {t.text_primary};
        }}
        QMenu::separator {{
            height: 1px;
            background-color: {t.border};
            margin: 6px 12px;
        }}
        QScrollBar:vertical {{
            background-color: {t.bg_dark};
            width: 12px;
            border: none;
            border-radius: 6px;
        }}
        QScrollBar::handle:vertical {{
            background-color: {t.bg_control};
            border: 1px solid {t.border};
            border-radius: 6px;
            min-height: 20px;
        }}
        QScrollBar::handle:vertical:hover {{
            background-color: {t.accent};
            border: 1px solid {t.accent_strong};
        }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
            height: 0px;
        }}
        QScrollBar:horizontal {{
            background-color: {t.bg_dark};
            height: 12px;
            border: none;
            border-radius: 6px;
        }}
        QScrollBar::handle:horizontal {{
            background-color: {t.bg_control};
            border: 1px solid {t.border};
            border-radius: 6px;
            min-width: 20px;
        }}
        QScrollBar::handle:horizontal:hover {{
            background-color: {t.accent};
            border: 1px solid {t.accent_strong};
        }}
        QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
            width: 0px;
        }}
        """

    def title_bar_style(self):
        """标题栏样式（无底边线）"""
        t = self.current
        return f"""
        QFrame {{
            background-color: {t.bg_darkest};
            border-top-left-radius: 12px;
            border-top-right-radius: 12px;
        }}
        QLabel {{
            color: {t.text_primary};
            font-family: {t.font_family};
            font-size: {t.font_size_normal};
        }}
        """

    def title_btn_style(self, bg_color=None):
        """标题栏普通按钮样式"""
        t = self.current
        bg = bg_color or t.bg_control
        return f"""
        QPushButton {{
            background-color: {bg};
            color: {t.text_primary};
            border: 1px solid {t.border};
            border-radius: 8px;
            font-family: {t.font_family};
            font-size: 11px;
            padding: 0px;
        }}
        QPushButton:hover {{
            background-color: {t.hover_bg};
            border: 1px solid {t.accent};
        }}
        QPushButton:pressed {{
            background-color: {t.pressed_bg};
        }}
        """

    def close_btn_style(self):
        """标题栏关闭按钮样式：与最小化/最大化按钮格式一致，仅悬停变红提示危险操作"""
        t = self.current
        return f"""
        QPushButton {{
            background-color: {t.bg_control};
            color: {t.text_primary};
            border: 1px solid {t.border};
            border-radius: 8px;
            font-family: {t.font_family};
            font-size: 11px;
            padding: 0px;
        }}
        QPushButton:hover {{
            background-color: rgba(244, 63, 94, 0.22);
            color: #e11d48;
            border: 1px solid rgba(244, 63, 94, 0.55);
        }}
        QPushButton:pressed {{
            background-color: rgba(244, 63, 94, 0.45);
        }}
        """

    def menu_style(self):
        """设置下拉菜单样式"""
        t = self.current
        return f"""
        QMenu {{
            background-color: {t.bg_card};
            color: {t.text_primary};
            border: 1px solid {t.border};
            border-radius: 14px;
            padding: 6px;
        }}
        QMenu::item {{
            padding: 8px 30px;
            border-radius: 10px;
        }}
        QMenu::item:selected {{
            background-color: {t.hover_bg};
            color: {t.text_primary};
        }}
        QMenu::separator {{
            height: 1px;
            background-color: {t.border};
            margin: 4px 10px;
        }}
        """

    def dialog_style(self):
        """通用对话框样式"""
        t = self.current
        return f"""
        QDialog {{ background-color: {t.bg_dark}; }}
        QLabel {{ color: {t.text_primary}; font-family: {t.font_family}; font-size: 12px; }}
        QCheckBox {{ color: {t.text_primary}; font-family: {t.font_family}; font-size: 12px; }}
        QCheckBox::indicator {{
            width: 18px; height: 18px;
            background-color: {t.bg_card};
            border: 1px solid {t.border};
            border-radius: 6px;
        }}
        QCheckBox::indicator:checked {{
            background-color: {t.accent};
            border: 1px solid {t.accent_strong};
        }}
        QPushButton {{
            background: {self._button_gradient()};
            color: {t.button_text};
            border: none;
            border-radius: 14px;
            padding: 6px 20px;
            font-family: {t.font_family};
            font-size: 12px;
            font-weight: bold;
        }}
        QPushButton:hover {{
            background: {self._button_gradient_hover()};
        }}
        QPushButton:pressed {{
            background: {t.accent_dark};
        }}
        QLineEdit {{
            background: {self._input_gradient()};
            color: {t.input_text};
            border: 1px solid {t.border};
            border-radius: 12px;
            padding: 4px 10px;
            font-family: {t.font_family};
            font-size: 12px;
        }}
        QLineEdit:focus {{
            border: 2px solid {t.accent};
        }}
        QSpinBox {{
            background: {self._input_gradient()};
            color: {t.text_primary};
            border: 1px solid {t.border};
            border-radius: 12px;
            padding: 4px;
            font-family: {t.font_family};
            font-size: 12px;
        }}
        QSpinBox:focus {{
            border: 2px solid {t.accent};
        }}
        """

    def calendar_style(self):
        """日历弹窗样式"""
        t = self.current
        return f"""
        QWidget {{
            background-color: {t.bg_dark};
            border: 1px solid {t.border};
            border-radius: 14px;
        }}
        QLabel {{
            color: {t.text_primary};
            background-color: {t.bg_dark};
        }}
        QPushButton {{
            background-color: {t.bg_control};
            color: {t.text_primary};
            border: 1px solid {t.border};
            border-radius: 6px;
        }}
        QPushButton:hover {{
            background-color: {t.hover_bg};
            border: 1px solid {t.accent};
        }}
        QPushButton:pressed {{
            background-color: {t.pressed_bg};
        }}
        """

    def card_style(self, radius=24):
        """卡片基础样式（大圆角 + 弱渐变）"""
        t = self.current
        return f"""
        background: {self._card_gradient()};
        border: 1px solid {t.border};
        border-radius: {radius}px;
        """

    def flat_button_style(self):
        """扁平按钮样式（用于标题栏内的小图标按钮等）"""
        t = self.current
        return f"""
        QPushButton {{
            background-color: {t.bg_control};
            color: {t.text_primary};
            border: 1px solid {t.border};
            border-radius: 10px;
            font-family: {t.font_family};
            font-size: 12px;
        }}
        QPushButton:hover {{
            background-color: {t.hover_bg};
            border: 1px solid {t.accent};
        }}
        QPushButton:pressed {{
            background-color: {t.pressed_bg};
        }}
        """

    def secondary_btn_style(self):
        """主界面控件统一样式。

        用于 Tab、设置、日期/周导航、日历、复制、条形图/折线图切换等全部主要按钮，
        统一高度、圆角、边框、字重与状态反馈。
        """
        t = self.current
        return f"""
        QPushButton {{
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 {t.bg_card}, stop:1 {t.bg_control});
            color: {t.text_secondary};
            border: 1px solid {t.border};
            border-radius: 8px;
            font-size: 12px;
            font-family: {t.font_family};
            font-weight: normal;
            padding: 0px 10px;
        }}
        QPushButton:hover {{
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 {t.bg_card}, stop:1 {t.bg_control_hover});
            color: {t.text_primary};
            border: 1px solid {t.accent_strong};
        }}
        QPushButton:pressed {{
            background: {t.bg_control_hover};
            color: {t.text_primary};
            border: 1px solid {t.accent_strong};
        }}
        QPushButton:checked {{
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 {t.bg_control}, stop:1 {t.bg_control_hover});
            color: {t.text_primary};
            border: 1px solid {t.accent_strong};
            font-weight: bold;
        }}
        QPushButton:disabled {{
            background: {t.bg_control};
            color: {t.text_disabled};
            border: 1px solid {t.border_dim};
        }}
        """


# ======================== 全局默认主题管理器 ========================

_theme_manager = None


def get_theme_manager(settings=None):
    """获取全局主题管理器单例"""
    global _theme_manager
    if _theme_manager is None:
        _theme_manager = ThemeManager(settings)
    elif settings is not None:
        # 如果已存在但传入了新的 settings，仅同步（不破坏现有信号连接）
        _theme_manager._settings = settings
    return _theme_manager


class _CurrentTheme:
    """模块级主题代理：`current.bg_dark` 动态返回当前主题的颜色值。

    与直接 `from theme import BG_DARK`（import 时快照、切换后不更新）不同，
    通过 `current` 代理每次访问都会取当前主题的最新值，主题切换后立即生效。
    供所有视图（日视图/周视图/日历弹窗等）在绘制时动态取色。
    """

    def __getattr__(self, name):
        return getattr(get_theme_manager().current, name)


# 模块级便捷代理：所有视图统一通过它动态取色
current = _CurrentTheme()
