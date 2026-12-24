"""
主界面框架模块
包含Tab栏切换，整合日视图和周视图
采用粘土拟态（Claymorphism）双主题风格：粉色 / 薄荷绿
"""

import os
import sys

from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QTabWidget,
    QSystemTrayIcon, QMenu, QAction, QApplication,
    QFileDialog, QMessageBox, QPushButton, QHBoxLayout,
    QDialog, QCheckBox, QLabel, QFrame, QGraphicsDropShadowEffect,
    QButtonGroup, QStackedWidget, QComboBox, QGridLayout,
    QSpinBox, QScrollArea, QSizePolicy, QLineEdit
)
from PyQt5.QtCore import Qt, QTimer, QSize, QRectF, QDate, QEvent, QPointF
from PyQt5.QtGui import (
    QIcon, QFont, QPainter, QPen, QBrush, QPixmap, QColor,
    QLinearGradient
)

from database import Database
from monitor import WindowMonitor
from ui_day_view import DayView
from ui_week_view import WeekView
from settings import Settings
from exporter import DataExporter
from theme import get_theme_manager, qcolor
from calendar_popup import CalendarPopup


def app_icon_path():
    """获取源码或 PyInstaller 临时资源目录中的应用图标路径"""
    base_dir = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base_dir, "app_icon.ico")


class TitleBar(QFrame):
    """自定义标题栏：无边框窗口的顶部控制栏"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._parent = parent
        self._is_dragging = False
        self._drag_pos = None
        self.theme_manager = get_theme_manager()
        self._init_ui()

    def _init_ui(self):
        self.setFixedHeight(self.theme_manager.title_bar_height)
        self.setStyleSheet(self.theme_manager.title_bar_style())

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 0, 10, 0)
        layout.setSpacing(8)

        # 应用图标（与标题垂直居中，视觉对齐）
        self.icon_label = QLabel()
        self.icon_label.setPixmap(self._create_window_icon_pixmap(18))
        self.icon_label.setFixedSize(18, 18)
        self.icon_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.icon_label, 0, Qt.AlignVCenter)

        # 窗口标题
        self.title_label = QLabel("WovenDay · 织就光阴")
        self.title_label.setStyleSheet(
            f"color: {self.theme_manager.text_primary}; font-weight: bold; font-size: 13px;"
        )
        self.title_label.setAlignment(Qt.AlignVCenter)
        layout.addWidget(self.title_label, 0, Qt.AlignVCenter)

        layout.addStretch()

        btn_size = self.theme_manager.title_button_size

        # 最小化按钮
        self.btn_minimize = QPushButton()
        self.btn_minimize.setFixedSize(btn_size, btn_size)
        self.btn_minimize.setToolTip("最小化")
        self.btn_minimize.setIcon(self._create_minimize_icon())
        self.btn_minimize.setIconSize(QSize(14, 14))
        self.btn_minimize.setStyleSheet(self.theme_manager.title_btn_style())
        self.btn_minimize.clicked.connect(self._on_minimize)
        layout.addWidget(self.btn_minimize)

        # 最大化/还原按钮
        self.btn_maximize = QPushButton()
        self.btn_maximize.setFixedSize(btn_size, btn_size)
        self.btn_maximize.setToolTip("最大化")
        self.btn_maximize.setIcon(self._create_maximize_icon())
        self.btn_maximize.setIconSize(QSize(14, 14))
        self.btn_maximize.setStyleSheet(self.theme_manager.title_btn_style())
        self.btn_maximize.clicked.connect(self._on_maximize)
        layout.addWidget(self.btn_maximize)

        # 关闭按钮
        self.btn_close = QPushButton()
        self.btn_close.setFixedSize(btn_size, btn_size)
        self.btn_close.setToolTip("关闭")
        self.btn_close.setIcon(self._create_close_icon())
        self.btn_close.setIconSize(QSize(14, 14))
        self.btn_close.setStyleSheet(self.theme_manager.close_btn_style())
        self.btn_close.clicked.connect(self._on_close)
        layout.addWidget(self.btn_close)

    def _create_window_icon_pixmap(self, size):
        """加载软件标志并缩放到标题栏尺寸"""
        return QIcon(app_icon_path()).pixmap(size, size)

    def _create_minimize_icon(self):
        """绘制最小化图标：一条水平短线（与其它窗口控制按钮同风格）"""
        t = self.theme_manager
        pixmap = QPixmap(14, 14)
        pixmap.fill(QColor(0, 0, 0, 0))
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)
        pen = QPen(QColor(t.text_primary), 1.6)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        painter.drawLine(3, 7, 11, 7)
        painter.end()
        return QIcon(pixmap)

    def _create_maximize_icon(self):
        """绘制最大化图标：一个方框"""
        t = self.theme_manager
        pixmap = QPixmap(14, 14)
        pixmap.fill(QColor(0, 0, 0, 0))
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)
        pen = QPen(QColor(t.text_primary), 1.4)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(3, 3, 8, 8, 1.5, 1.5)
        painter.end()
        return QIcon(pixmap)

    def _create_restore_icon(self):
        """绘制还原图标：两个重叠方框"""
        t = self.theme_manager
        pixmap = QPixmap(14, 14)
        pixmap.fill(QColor(0, 0, 0, 0))
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)
        pen = QPen(QColor(t.text_primary), 1.4)
        painter.setPen(pen)
        painter.setBrush(Qt.NoBrush)
        # 右下方框（靠后）
        painter.drawRoundedRect(5, 5, 7, 7, 1.5, 1.5)
        # 左上方框（靠前）
        painter.drawRoundedRect(2, 2, 7, 7, 1.5, 1.5)
        painter.end()
        return QIcon(pixmap)

    def _create_close_icon(self):
        """绘制关闭图标：一个叉"""
        t = self.theme_manager
        pixmap = QPixmap(14, 14)
        pixmap.fill(QColor(0, 0, 0, 0))
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)
        pen = QPen(QColor(t.text_primary), 1.6)
        pen.setCapStyle(Qt.RoundCap)
        painter.setPen(pen)
        painter.drawLine(3, 3, 11, 11)
        painter.drawLine(11, 3, 3, 11)
        painter.end()
        return QIcon(pixmap)

    def apply_theme(self):
        """主题切换后刷新样式"""
        self.setStyleSheet(self.theme_manager.title_bar_style())
        btn_style = self.theme_manager.title_btn_style()
        self.btn_minimize.setStyleSheet(btn_style)
        self.btn_maximize.setStyleSheet(btn_style)
        self.btn_close.setStyleSheet(self.theme_manager.close_btn_style())
        self.title_label.setStyleSheet(
            f"color: {self.theme_manager.text_primary}; font-weight: bold; font-size: 13px;"
        )
        self.icon_label.setPixmap(self._create_window_icon_pixmap(18))
        self.btn_minimize.setIcon(self._create_minimize_icon())
        self.btn_maximize.setIcon(self._create_maximize_icon())
        self.btn_close.setIcon(self._create_close_icon())
        self.update_maximize_button()

    def _on_minimize(self):
        if self._parent:
            self._parent.showMinimized()

    def _on_maximize(self):
        if not self._parent:
            return
        if self._parent.isMaximized():
            self._parent.showNormal()
            self.btn_maximize.setIcon(self._create_maximize_icon())
            self.btn_maximize.setToolTip("最大化")
        else:
            self._parent.showMaximized()
            self.btn_maximize.setIcon(self._create_restore_icon())
            self.btn_maximize.setToolTip("还原")

    def _on_close(self):
        if self._parent:
            self._parent.close()

    def update_maximize_button(self):
        """根据窗口最大化状态更新按钮图标"""
        if self._parent and self._parent.isMaximized():
            self.btn_maximize.setIcon(self._create_restore_icon())
            self.btn_maximize.setToolTip("还原")
        else:
            self.btn_maximize.setIcon(self._create_maximize_icon())
            self.btn_maximize.setToolTip("最大化")

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self.childAt(event.pos()) is None:
            self._is_dragging = True
            self._drag_pos = event.globalPos() - self._parent.frameGeometry().topLeft()
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._is_dragging and event.buttons() == Qt.LeftButton:
            self._parent.move(event.globalPos() - self._drag_pos)
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._is_dragging = False
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        if self.childAt(event.pos()) is None:
            self._on_maximize()
            event.accept()
        else:
            super().mouseDoubleClickEvent(event)


class ClayArrowButton(QPushButton):
    """粘土风格圆角箭头按钮，用于数值步进"""

    def __init__(self, direction="up", parent=None):
        super().__init__(parent)
        self._direction = direction
        self.setFixedSize(28, 18)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)

    def enterEvent(self, event):
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        t = get_theme_manager().current
        rect = QRectF(1, 1, self.width() - 2, self.height() - 2)

        gradient = QLinearGradient(0, rect.top(), 0, rect.bottom())
        if self.isDown():
            gradient.setColorAt(0, qcolor(t.bg_control_pressed))
            gradient.setColorAt(1, qcolor(t.bg_control_hover))
            border_color = qcolor(t.accent_strong)
        elif self.underMouse():
            gradient.setColorAt(0, qcolor(t.bg_card))
            gradient.setColorAt(1, qcolor(t.bg_control_hover))
            border_color = qcolor(t.accent_strong)
        else:
            gradient.setColorAt(0, qcolor(t.bg_card))
            gradient.setColorAt(1, qcolor(t.bg_control))
            border_color = qcolor(t.border_strong)

        painter.setPen(QPen(border_color, 1.0))
        painter.setBrush(QBrush(gradient))
        radius = rect.height() / 2
        painter.drawRoundedRect(rect, radius, radius)

        pen = QPen(qcolor(t.text_secondary), 1.8)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        painter.setPen(pen)
        cx = rect.center().x()
        cy = rect.center().y()
        half_w, half_h = 4.0, 2.2
        if self._direction == "up":
            painter.drawLine(QPointF(cx - half_w, cy + half_h), QPointF(cx, cy - half_h))
            painter.drawLine(QPointF(cx, cy - half_h), QPointF(cx + half_w, cy + half_h))
        else:
            painter.drawLine(QPointF(cx - half_w, cy - half_h), QPointF(cx, cy + half_h))
            painter.drawLine(QPointF(cx, cy + half_h), QPointF(cx + half_w, cy - half_h))
        painter.end()


class ClaySpinBox(QWidget):
    """带圆润上下箭头的粘土风格整数输入框"""

    def __init__(self, minimum=1, maximum=60, value=5, parent=None):
        super().__init__(parent)
        self._spin = QSpinBox()
        self._spin.setRange(minimum, maximum)
        self._spin.setValue(value)
        self._spin.setSuffix(" 秒")
        self._spin.setButtonSymbols(QSpinBox.NoButtons)
        self._spin.setAlignment(Qt.AlignCenter)
        self._spin.setFixedSize(88, 38)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)
        layout.addWidget(self._spin)

        arrows = QVBoxLayout()
        arrows.setContentsMargins(0, 0, 0, 0)
        arrows.setSpacing(2)
        self._btn_up = ClayArrowButton("up")
        self._btn_down = ClayArrowButton("down")
        self._btn_up.setToolTip("增加 1 秒")
        self._btn_down.setToolTip("减少 1 秒")
        self._btn_up.clicked.connect(self._spin.stepUp)
        self._btn_down.clicked.connect(self._spin.stepDown)
        arrows.addWidget(self._btn_up)
        arrows.addWidget(self._btn_down)
        layout.addLayout(arrows)

        self.setFixedSize(121, 38)
        self.apply_theme()

    def value(self):
        return self._spin.value()

    def setValue(self, value):
        self._spin.setValue(value)

    def apply_theme(self):
        t = get_theme_manager().current
        self._spin.setStyleSheet(f"""
            QSpinBox {{
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                    stop:0 {t.bg_card}, stop:1 {t.bg_control});
                color: {t.text_primary};
                border: 1px solid {t.border};
                border-radius: 12px;
                padding: 2px 6px;
                font-family: {t.font_family};
                font-size: 13px;
                font-weight: bold;
            }}
            QSpinBox:focus {{
                border: 2px solid {t.accent_strong};
            }}
        """)
        self._btn_up.update()
        self._btn_down.update()


class ClayCheckBox(QCheckBox):
    """粘土风格复选框：选中显示对勾，未选中只显示圆角空框"""

    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(28)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)

    def sizeHint(self):
        width = 22 + 10 + self.fontMetrics().horizontalAdvance(self.text()) + 6
        return QSize(width, 28)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        t = get_theme_manager().current
        box_size = 22
        top = (self.height() - box_size) / 2
        box_rect = QRectF(1, top, box_size, box_size)
        checked = self.isChecked()

        if checked:
            painter.setBrush(qcolor(t.accent_strong))
            painter.setPen(QPen(qcolor(t.accent_dark), 1.2))
        else:
            painter.setBrush(qcolor(t.bg_card))
            painter.setPen(QPen(qcolor(t.border_strong), 1.4))
        painter.drawRoundedRect(box_rect, 7, 7)

        if checked:
            pen = QPen(QColor(t.button_text), 2.4)
            pen.setCapStyle(Qt.RoundCap)
            pen.setJoinStyle(Qt.RoundJoin)
            painter.setPen(pen)
            x, y = box_rect.left(), box_rect.top()
            painter.drawLine(QPointF(x + 5.5, y + 11), QPointF(x + 9.2, y + 15))
            painter.drawLine(QPointF(x + 9.2, y + 15), QPointF(x + 16.5, y + 7))

        painter.setFont(QFont("Microsoft YaHei", 10))
        painter.setPen(qcolor(t.text_primary))
        text_rect = QRectF(box_rect.right() + 10, 0,
                           self.width() - box_rect.right() - 10, self.height())
        painter.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft, self.text())
        painter.end()


class CalendarDateField(QWidget):
    """与主界面一致的自定义日期选择控件（日历图标 + 日期框 + CalendarPopup）"""

    def __init__(self, date, parent=None):
        super().__init__(parent)
        self._date = QDate(date)
        self.setFixedSize(150, 32)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        self.btn_calendar = QPushButton()
        self.btn_calendar.setFixedSize(32, 32)
        self.btn_calendar.setIconSize(QSize(16, 16))
        self.btn_calendar.setCursor(Qt.PointingHandCursor)
        self.btn_calendar.setToolTip("选择日期")
        self.btn_calendar.clicked.connect(self._show_calendar)

        self.display = QLineEdit(self._date.toString("yyyy-MM-dd"))
        self.display.setReadOnly(True)
        self.display.setFixedSize(112, 32)
        self.display.setAlignment(Qt.AlignCenter)
        self.display.setCursor(Qt.PointingHandCursor)
        self.display.installEventFilter(self)

        layout.addWidget(self.btn_calendar)
        layout.addWidget(self.display)
        self.apply_theme()

    def date(self):
        return QDate(self._date)

    def setDate(self, date):
        self._date = QDate(date)
        self.display.setText(self._date.toString("yyyy-MM-dd"))

    def eventFilter(self, obj, event):
        if (obj is self.display and self.isEnabled()
                and event.type() == QEvent.MouseButtonRelease
                and event.button() == Qt.LeftButton):
            self._show_calendar()
            return True
        return super().eventFilter(obj, event)

    def apply_theme(self):
        t = get_theme_manager()
        self.btn_calendar.setStyleSheet(t.secondary_btn_style())
        self.btn_calendar.setIcon(self._create_calendar_icon())
        self.display.setStyleSheet(f"""
            QLineEdit {{
                background-color: {t.bg_control};
                color: {t.text_secondary};
                border: 1px solid {t.border};
                border-radius: 8px;
                padding: 0px 8px;
                font-size: 12px;
                font-weight: bold;
                font-family: {t.font_family};
            }}
            QLineEdit:focus {{
                border: 1px solid {t.text_secondary};
            }}
            QLineEdit:disabled {{
                color: {t.text_disabled};
                border: 1px solid {t.border_dim};
            }}
        """)

    @staticmethod
    def _create_calendar_icon():
        """创建与主界面一致的日历图标"""
        t = get_theme_manager()
        pixmap = QPixmap(20, 20)
        pixmap.fill(QColor(0, 0, 0, 0))
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)

        painter.setPen(QPen(qcolor(t.border), 1))
        painter.setBrush(QBrush(QColor(t.bg_control)))
        painter.drawRoundedRect(1, 4, 18, 15, 4, 4)

        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(QColor(t.text_secondary)))
        painter.drawRect(1, 4, 18, 4)

        painter.setPen(QPen(QColor(t.text_secondary), 1.5))
        painter.setBrush(Qt.NoBrush)
        painter.drawLine(5, 2, 5, 6)
        painter.drawLine(15, 2, 15, 6)

        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(QColor(t.text_primary)))
        dots = [(4, 11), (8, 11), (12, 11), (16, 11),
                (4, 15), (8, 15), (12, 15), (16, 15)]
        for x, y in dots:
            painter.drawEllipse(x - 1, y - 1, 2, 2)

        painter.end()
        return QIcon(pixmap)

    def _show_calendar(self):
        popup = CalendarPopup(self, self._date, self._on_date_clicked)
        btn_pos = self.btn_calendar.mapToGlobal(self.btn_calendar.rect().bottomLeft())
        popup.move(btn_pos)
        popup.show()

    def _on_date_clicked(self, date):
        self.setDate(date)


class SettingsDialog(QDialog):
    """统一设置窗口：主题、数据导出、开机启动、跟踪设置与软件说明"""

    THEME_CARDS = [
        ("pink", "粉色主题", "#ffffff", "#fff5f7", "#f472b6", "#be185d"),
        ("mint", "薄荷绿主题", "#ffffff", "#f0fdf4", "#34d399", "#047857"),
        ("white", "白色主题", "#ffffff", "#f7f8fa", "#697582", "#212529"),
        ("black", "黑色主题", "#2a2e30", "#181a1b", "#83a9bb", "#f1f3f4"),
    ]

    def __init__(self, parent, settings, monitor, exporter,
                 autostart_enabled, set_autostart):
        super().__init__(parent)
        self.settings = settings
        self.monitor = monitor
        self.exporter = exporter
        self._set_autostart = set_autostart
        self._initial_autostart = bool(autostart_enabled)
        self.theme_manager = get_theme_manager()
        self._original_theme = self.theme_manager.current_key
        self._selected_theme = self._original_theme
        self._committed = False

        self.setWindowTitle("设置")
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        self.setMinimumSize(680, 480)
        self.resize(700, 600)
        self._init_ui()
        self._update_theme_selection()
        self._apply_theme()
        self.theme_manager.theme_changed.connect(self._apply_theme)

    def _init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 14, 20, 14)
        main_layout.setSpacing(10)

        title = QLabel("设置")
        title.setObjectName("settingsTitle")
        main_layout.addWidget(title)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.viewport().setAutoFillBackground(False)

        content = QWidget()
        content.setObjectName("settingsContent")
        content.setAutoFillBackground(False)
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(2, 0, 4, 0)
        content_layout.setSpacing(10)

        content_layout.addWidget(self._build_theme_section())
        content_layout.addWidget(self._build_export_section())
        content_layout.addWidget(self._build_autostart_section())
        content_layout.addWidget(self._build_tracking_section())
        content_layout.addWidget(self._build_about_section())

        scroll.setWidget(content)
        self._scroll = scroll
        main_layout.addWidget(scroll, 1)

        bottom = QHBoxLayout()
        bottom.setSpacing(10)
        bottom.addStretch()
        self.btn_cancel = QPushButton("取消")
        self.btn_cancel.setObjectName("settingsCancelButton")
        self.btn_cancel.setFixedSize(108, 34)
        self.btn_cancel.setCursor(Qt.PointingHandCursor)
        self.btn_cancel.clicked.connect(self.reject)
        self.btn_confirm = QPushButton("确定")
        self.btn_confirm.setObjectName("settingsConfirmButton")
        self.btn_confirm.setFixedSize(108, 34)
        self.btn_confirm.setCursor(Qt.PointingHandCursor)
        self.btn_confirm.setDefault(True)
        self.btn_confirm.clicked.connect(self._on_confirm)
        bottom.addWidget(self.btn_cancel)
        bottom.addWidget(self.btn_confirm)
        main_layout.addLayout(bottom)

    def _create_section(self, title):
        frame = QFrame()
        frame.setObjectName("settingsSection")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        title_label = QLabel(title)
        title_label.setObjectName("settingsSectionTitle")
        layout.addWidget(title_label)
        return frame, layout

    def _build_theme_section(self):
        frame, layout = self._create_section("主题设置")
        cards_row = QHBoxLayout()
        cards_row.setSpacing(10)
        self.theme_buttons = {}
        for key, name, top, bottom, accent, text in self.THEME_CARDS:
            button = self._create_theme_card(key, name, top, bottom, accent, text)
            self.theme_buttons[key] = button
            cards_row.addWidget(button, 1)
        layout.addLayout(cards_row)
        return frame

    def _create_theme_card(self, key, text, top_color, bottom_color,
                           accent_color, text_color):
        btn = QPushButton(text)
        btn.setMinimumWidth(130)
        btn.setFixedHeight(32)
        btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        btn.setCheckable(True)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setProperty("theme_key", key)
        btn.setToolTip("点击预览该主题，点击底部“确定”后保存")
        btn.clicked.connect(lambda checked=False, k=key: self._on_theme_selected(k))
        btn.setStyleSheet(f"""
            QPushButton {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 {top_color}, stop:1 {bottom_color});
                color: {text_color};
                border: 2px solid rgba(128, 128, 128, 0.22);
                border-radius: 16px;
                font-family: {self.theme_manager.current.font_family};
                font-size: 13px;
                font-weight: bold;
                padding: 6px;
            }}
            QPushButton:hover {{
                border: 2px solid {accent_color};
            }}
            QPushButton:checked {{
                border: 3px solid {accent_color};
            }}
        """)
        shadow = QGraphicsDropShadowEffect(btn)
        shadow.setBlurRadius(12)
        shadow.setColor(QColor(0, 0, 0, 32))
        shadow.setOffset(3, 3)
        btn.setGraphicsEffect(shadow)
        return btn

    def _build_export_section(self):
        frame, layout = self._create_section("数据导出")

        self.scope_combo = QComboBox()
        self.scope_combo.addItem("单日数据", "day")
        self.scope_combo.addItem("日期范围", "range")
        self.scope_combo.addItem("数据库副本", "database")
        self.scope_combo.setFixedSize(150, 32)

        self.format_combo = QComboBox()
        self.format_combo.addItem("CSV", "csv")
        self.format_combo.addItem("Excel", "excel")
        self.format_combo.addItem("JSON", "json")
        self.format_combo.setFixedSize(150, 32)

        self.export_start_field = CalendarDateField(QDate.currentDate())
        self.export_end_field = CalendarDateField(QDate.currentDate())

        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)
        grid.addWidget(QLabel("导出内容"), 0, 0)
        grid.addWidget(self.scope_combo, 0, 1)
        grid.addWidget(QLabel("文件格式"), 0, 2)
        grid.addWidget(self.format_combo, 0, 3)
        grid.addWidget(QLabel("开始日期"), 1, 0)
        grid.addWidget(self.export_start_field, 1, 1)
        grid.addWidget(QLabel("结束日期"), 1, 2)
        grid.addWidget(self.export_end_field, 1, 3)
        grid.setColumnStretch(4, 1)

        self.btn_export = QPushButton("导出数据")
        self.btn_export.setObjectName("settingsExportButton")
        self.btn_export.setFixedSize(104, 34)
        self.btn_export.setCursor(Qt.PointingHandCursor)
        self.btn_export.clicked.connect(self._on_export_clicked)
        grid.addWidget(self.btn_export, 0, 4, 2, 1, Qt.AlignRight | Qt.AlignVCenter)
        layout.addLayout(grid)

        self.scope_combo.currentIndexChanged.connect(self._update_export_options)
        self._update_export_options()
        return frame

    def _build_autostart_section(self):
        frame, layout = self._create_section("开机自启动")
        self.autostart_checkbox = ClayCheckBox("开机时自动启动 WovenDay")
        self.autostart_checkbox.setChecked(self._initial_autostart)
        layout.addWidget(self.autostart_checkbox)
        return frame

    def _build_tracking_section(self):
        frame, layout = self._create_section("跟踪设置")
        row = QHBoxLayout()
        row.setSpacing(10)
        row.addWidget(QLabel("最短持续时间："))
        self.duration_spin = ClaySpinBox(1, 60, int(self.monitor.min_duration))
        row.addWidget(self.duration_spin)
        row.addWidget(QLabel("短于此时间的应用切换将被忽略，并合并到前一个应用。"))
        row.addStretch()
        layout.addLayout(row)
        return frame

    def _build_about_section(self):
        frame, layout = self._create_section("关于 WovenDay · 织就光阴")
        self.about_label = QLabel()
        self.about_label.setObjectName("settingsAbout")
        self.about_label.setWordWrap(True)
        self.about_label.setTextFormat(Qt.RichText)
        self.about_label.setOpenExternalLinks(True)
        self.about_label.setTextInteractionFlags(Qt.TextBrowserInteraction)
        self.about_label.setText(self._about_html(self.theme_manager.current))
        layout.addWidget(self.about_label)
        return frame

    @staticmethod
    def _about_html(t):
        link_style = f"color: {t.accent_dark}; text-decoration: underline;"
        repo = "https://github.com/McQueen979/WovenDay"
        return (
            "<p style='margin: 0 0 12px 0'>"
            "版本：v0.1.0<br>"
            "项目主页："
            f"<a href='{repo}' style='{link_style}'>{repo} ↗</a><br>"
            "问题反馈："
            f"<a href='{repo}/issues' style='{link_style}'>GitHub Issues ↗</a>，"
            "欢迎 Star、反馈与贡献"
            "</p>"
            "<p style='margin: 0 0 12px 0'>"
            "本软件由 McQueen979 基于 MIT License 开源发布，官方版本可在 GitHub 仓库免费获取。"
            "<br>若通过非官方渠道获得，请注意甄别。"
            "</p>"
            "<p style='margin: 0 0 12px 0'>"
            f"© 2026 McQueen979 · "
            f"<a href='{repo}/blob/main/LICENSE' style='{link_style}'>MIT License ↗</a>"
            "</p>"
            "<p style='margin: 0'>"
            "本软件按“现状”提供，不保证无错误或适用于特定用途。"
            "因使用本软件产生的风险由使用者自行承担。"
            "</p>"
        )

    def _update_export_options(self):
        scope = self.scope_combo.currentData()
        is_database = scope == "database"
        is_range = scope == "range"
        self.export_start_field.setEnabled(not is_database)
        self.export_end_field.setEnabled(not is_database and is_range)
        self.format_combo.setEnabled(not is_database)

    def _on_export_clicked(self):
        scope = self.scope_combo.currentData()
        start_date = self.export_start_field.date()
        end_date = self.export_end_field.date()
        if scope == "range" and start_date > end_date:
            QMessageBox.warning(self, "日期范围无效", "开始日期不能晚于结束日期。")
            return

        date_start = start_date.toString("yyyy-MM-dd")
        date_end = end_date.toString("yyyy-MM-dd")
        file_format = self.format_combo.currentData()
        if scope == "database":
            file_path, _ = QFileDialog.getSaveFileName(
                self, "导出数据库副本", "schedule_backup.db", "SQLite数据库 (*.db)")
            if file_path and not file_path.lower().endswith(".db"):
                file_path += ".db"
        else:
            if scope == "day":
                date_hint = date_start
                params = {"date_str": date_start}
            else:
                date_hint = f"{date_start}_{date_end}"
                params = {"date_start": date_start, "date_end": date_end}
            extensions = {"csv": ("CSV文件 (*.csv)", ".csv"),
                          "excel": ("Excel文件 (*.xlsx)", ".xlsx"),
                          "json": ("JSON文件 (*.json)", ".json")}
            filter_text, extension = extensions[file_format]
            file_path, _ = QFileDialog.getSaveFileName(
                self, "导出数据", f"schedule_{date_hint}{extension}", filter_text)
            if file_path and not file_path.lower().endswith(extension):
                file_path += extension

        if not file_path:
            return
        try:
            if scope == "database":
                self.exporter.export_sqlite(file_path)
            else:
                export_method = {
                    "csv": self.exporter.export_csv,
                    "excel": self.exporter.export_excel,
                    "json": self.exporter.export_json,
                }[file_format]
                export_method(file_path, **params)
            QMessageBox.information(self, "导出成功", f"数据已导出到:\n{file_path}")
        except ImportError as error:
            QMessageBox.warning(self, "缺少依赖", str(error))
        except Exception as error:
            QMessageBox.critical(self, "导出失败", f"导出时出错:\n{error}")

    def _on_theme_selected(self, key):
        self._selected_theme = key
        self.theme_manager.preview_theme(key)
        self._update_theme_selection()

    def _update_theme_selection(self):
        for key, button in self.theme_buttons.items():
            button.setChecked(key == self._selected_theme)

    def _on_confirm(self):
        autostart_checked = self.autostart_checkbox.isChecked()
        if autostart_checked != self._initial_autostart:
            success, error = self._set_autostart(autostart_checked)
            if not success:
                QMessageBox.warning(
                    self, "设置失败", f"无法更新开机启动设置：\n{error}")
                return
            self._initial_autostart = autostart_checked

        duration = self.duration_spin.value()
        self.monitor.min_duration = duration
        self.settings.set("min_duration", duration)
        self.theme_manager.commit_theme(self._selected_theme)
        self._committed = True
        self.accept()

    def done(self, result):
        if result != QDialog.Accepted and not self._committed:
            self.theme_manager.preview_theme(self._original_theme)
        try:
            self.theme_manager.theme_changed.disconnect(self._apply_theme)
        except (TypeError, RuntimeError):
            pass
        super().done(result)

    def _apply_theme(self):
        t = self.theme_manager.current
        self.setStyleSheet(self._dialog_stylesheet(t))
        self.export_start_field.apply_theme()
        self.export_end_field.apply_theme()
        self.duration_spin.apply_theme()
        self.autostart_checkbox.update()
        self.about_label.setText(self._about_html(t))

    def showEvent(self, event):
        super().showEvent(event)
        # 显示后重新应用一次，确保子窗口样式优先于主窗口样式表
        self._apply_theme()
        self._fit_dialog_height()
        parent = self.parentWidget()
        if parent is not None:
            self.move(parent.frameGeometry().center() - self.rect().center())

    def _fit_dialog_height(self):
        """尽量完整展示全部设置项；屏幕较小时保留滚动"""
        self.ensurePolished()
        content = self._scroll.widget()
        content_height = max(
            content.sizeHint().height(), content.minimumSizeHint().height())
        chrome = self.height() - self._scroll.viewport().height()
        desired = content_height + chrome + 12
        screen = QApplication.screenAt(self.geometry().center()) or QApplication.primaryScreen()
        max_height = desired
        if screen is not None:
            max_height = max(480, screen.availableGeometry().height() - 60)
        self.resize(self.width(), min(max(desired, 480), max_height))

    def _dialog_stylesheet(self, t):
        return f"""
        QDialog {{
            background-color: {t.bg_dark};
        }}
        QLabel {{
            color: {t.text_primary};
            font-family: {t.font_family};
            font-size: 12px;
        }}
        QLabel#settingsTitle {{
            color: {t.text_primary};
            font-size: 18px;
            font-weight: bold;
        }}
        QLabel#settingsSectionTitle {{
            color: {t.text_primary};
            font-size: 13px;
            font-weight: bold;
        }}
        QLabel#settingsAbout {{
            color: {t.text_secondary};
            font-size: 12px;
        }}
        QFrame#settingsSection {{
            background: transparent;
            border: none;
            border-radius: 0px;
        }}
        QScrollArea {{
            background: transparent;
            border: none;
        }}
        QWidget#settingsContent {{
            background: transparent;
        }}
        QComboBox {{
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 {t.bg_card}, stop:1 {t.bg_control});
            color: {t.text_primary};
            border: 1px solid {t.border};
            border-radius: 10px;
            padding: 0px 10px;
            font-family: {t.font_family};
            font-size: 12px;
        }}
        QComboBox:hover {{
            border: 1px solid {t.accent_strong};
        }}
        QComboBox:disabled {{
            color: {t.text_disabled};
            border: 1px solid {t.border_dim};
        }}
        QComboBox::drop-down {{
            border: none;
            width: 24px;
        }}
        QComboBox QAbstractItemView {{
            background-color: {t.bg_card};
            color: {t.text_primary};
            border: 1px solid {t.border};
            border-radius: 10px;
            selection-background-color: {t.selected_bg};
            outline: none;
        }}
        QPushButton#settingsCancelButton {{
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 {t.bg_card}, stop:1 {t.bg_control});
            color: {t.text_secondary};
            border: 1px solid {t.border};
            border-radius: 12px;
            font-family: {t.font_family};
            font-size: 12px;
            font-weight: bold;
            padding: 0px;
        }}
        QPushButton#settingsCancelButton:hover {{
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 {t.bg_card}, stop:1 {t.bg_control_hover});
            color: {t.text_primary};
            border: 1px solid {t.accent_strong};
        }}
        QPushButton#settingsConfirmButton {{
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 {t.button_top}, stop:1 {t.button_bottom});
            color: {t.button_text};
            border: none;
            border-radius: 12px;
            font-family: {t.font_family};
            font-size: 12px;
            font-weight: bold;
            padding: 0px;
        }}
        QPushButton#settingsConfirmButton:hover {{
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 {t.button_hover_top}, stop:1 {t.button_top});
        }}
        QPushButton#settingsConfirmButton:pressed {{
            background: {t.accent_dark};
        }}
        QPushButton#settingsExportButton {{
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 {t.bg_card}, stop:1 {t.bg_control});
            color: {t.text_secondary};
            border: 1px solid {t.border};
            border-radius: 10px;
            font-family: {t.font_family};
            font-size: 12px;
            font-weight: bold;
            padding: 0px;
        }}
        QPushButton#settingsExportButton:hover {{
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 {t.bg_card}, stop:1 {t.bg_control_hover});
            color: {t.text_primary};
            border: 1px solid {t.accent_strong};
        }}
        QScrollBar:vertical {{
            background: transparent;
            width: 10px;
            border: none;
        }}
        QScrollBar::handle:vertical {{
            background: {t.bg_control};
            border: 1px solid {t.border};
            border-radius: 5px;
            min-height: 24px;
        }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
            height: 0px;
        }}
        """


class MainWindow(QMainWindow):
    """主窗口，包含日视图和周视图两个Tab页（无边框自定义标题栏）"""

    def __init__(self, db, monitor, settings, theme_manager):
        super().__init__()
        self.db = db
        self.monitor = monitor
        self.settings = settings
        self.theme_manager = theme_manager
        self.exporter = DataExporter(db)
        self._storage_closed = False
        self._migrate_legacy_autostart()
        self._init_ui()
        # 日历联动：周视图点日期进入日视图，点周数进入周视图
        self.week_view.date_selected.connect(self._show_day_for_date)
        self.day_view.week_selected.connect(self._show_week_for_date)
        self.week_view.week_selected.connect(self._show_week_for_date)
        self._init_tray()
        self._init_refresh_timer()

        # 监听主题切换，自动重刷整个界面样式
        self.theme_manager.theme_changed.connect(self._apply_theme)

    def _init_ui(self):
        """初始化主界面（无边框 + 自定义标题栏）"""
        self.setWindowTitle("WovenDay · 织就光阴 - 应用使用追踪")
        # 无边框窗口（保留任务栏图标、最大最小化按钮功能）
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowMinimizeButtonHint | Qt.WindowMaximizeButtonHint)
        self.setAttribute(Qt.WA_TranslucentBackground, False)

        # 设置窗口图标
        self.setWindowIcon(QIcon(app_icon_path()))
        self.setMinimumSize(1100, 750)
        self.resize(1200, 800)

        # 应用当前主题的全局样式表
        self.setStyleSheet(self.theme_manager.main_window_style())

        # 中央控件
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        layout = QVBoxLayout(central_widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 自定义标题栏
        self.title_bar = TitleBar(self)

        # 日视图 / 周视图
        self.day_view = DayView(self.db, self.settings)
        self.week_view = WeekView(self.db)

        # 主界面导航按钮：与设置及视图内主要按钮共用同一套控件样式
        self._current_tab_index = 0
        self.tab_group = QButtonGroup(self)
        self.tab_group.setExclusive(True)

        self.btn_day_tab = QPushButton("按天查看")
        self.btn_day_tab.setCheckable(True)
        self.btn_day_tab.setChecked(True)
        self.btn_day_tab.setFixedSize(104, 32)
        self.btn_day_tab.setCursor(Qt.PointingHandCursor)

        self.btn_week_tab = QPushButton("按周查看")
        self.btn_week_tab.setCheckable(True)
        self.btn_week_tab.setFixedSize(104, 32)
        self.btn_week_tab.setCursor(Qt.PointingHandCursor)

        self.tab_group.addButton(self.btn_day_tab, 0)
        self.tab_group.addButton(self.btn_week_tab, 1)
        self.btn_day_tab.clicked.connect(lambda: self._switch_tab(0))
        self.btn_week_tab.clicked.connect(lambda: self._switch_tab(1))

        # 设置按钮（与按天/按周按钮完全同尺寸、同间距、同样式）
        self.btn_settings = QPushButton("设置")
        self.btn_settings.setToolTip("打开设置")
        self.btn_settings.setFixedSize(104, 32)
        self.btn_settings.setCursor(Qt.PointingHandCursor)
        self.btn_settings.clicked.connect(self._show_settings_dialog)

        self._header_buttons = (
            self.btn_day_tab, self.btn_week_tab, self.btn_settings)

        tab_header = QHBoxLayout()
        tab_header.setSpacing(8)
        tab_header.setContentsMargins(12, 12, 12, 8)
        for button in self._header_buttons:
            button.setStyleSheet(self.theme_manager.secondary_btn_style())
            tab_header.addWidget(button, 0)
        tab_header.addStretch()

        self.stack = QStackedWidget()
        self.stack.addWidget(self.day_view)
        self.stack.addWidget(self.week_view)

        layout.addWidget(self.title_bar)
        layout.addLayout(tab_header)
        layout.addWidget(self.stack, 1)

    def _switch_tab(self, index):
        """切换日/周视图"""
        self._current_tab_index = index
        self.stack.setCurrentIndex(index)
        self.btn_day_tab.setChecked(index == 0)
        self.btn_week_tab.setChecked(index == 1)

    def _show_settings_dialog(self):
        """弹出一个浮动设置窗口，集中展示全部四项设置与软件说明"""
        dialog = SettingsDialog(
            self,
            settings=self.settings,
            monitor=self.monitor,
            exporter=self.exporter,
            autostart_enabled=self._is_autostart_enabled(),
            set_autostart=self._set_autostart,
        )
        dialog.exec_()

    def _show_day_for_date(self, date):
        """从周视图日历点击日期：切换到日视图并显示该日期"""
        self.day_view.set_date(date)
        self._switch_tab(0)

    def _show_week_for_date(self, date):
        """从日历点击周数：切换到周视图并显示对应周"""
        self.week_view.set_date(date)
        self._switch_tab(1)

    def _apply_theme(self):
        """主题切换后统一刷新全局样式与各子视图"""
        self.setStyleSheet(self.theme_manager.main_window_style())
        self.title_bar.apply_theme()
        self.day_view.apply_theme()
        self.week_view.apply_theme()
        header_style = self.theme_manager.secondary_btn_style()
        for button in self._header_buttons:
            button.setStyleSheet(header_style)
        self.setWindowIcon(QIcon(app_icon_path()))
        self._update_tray_icon()

    # ==================== 开机启动功能 ====================

    AUTOSTART_VALUE_NAME = "WovenDay"
    AUTOSTART_LEGACY_VALUE_NAMES = ("ScheduleTracker",)
    AUTOSTART_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
    AUTOSTART_APPROVED_KEY = (
        r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run")

    @staticmethod
    def _build_autostart_command():
        """生成当前程序的启动命令；打包环境始终给可执行路径加引号"""
        import os
        import subprocess
        import sys

        if getattr(sys, 'frozen', False):
            return f'"{sys.executable}"'

        app_dir = os.path.dirname(os.path.abspath(__file__))
        pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        interpreter = pythonw if os.path.isfile(pythonw) else sys.executable
        return subprocess.list2cmdline(
            [interpreter, os.path.join(app_dir, "main.py")])

    @staticmethod
    def _autostart_commands_match(saved_command, expected_command):
        """兼容旧版未加引号的路径，避免仅因格式不同误判为未开启"""
        import os
        import sys

        if getattr(sys, 'frozen', False):
            saved = saved_command.strip().strip('"')
            expected = expected_command.strip().strip('"')
            return os.path.normcase(saved) == os.path.normcase(expected)
        return saved_command.strip() == expected_command.strip()

    @classmethod
    def _is_startup_approved_disabled(cls, value_name):
        """检查指定启动项是否存在 Windows 任务管理器的禁用标记"""
        import winreg

        approved_key = None
        try:
            approved_key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, cls.AUTOSTART_APPROVED_KEY, 0, winreg.KEY_READ)
            state, _ = winreg.QueryValueEx(approved_key, value_name)
            return isinstance(state, (bytes, bytearray)) and bool(state and (state[0] & 1))
        except OSError:
            return False
        finally:
            if approved_key is not None:
                winreg.CloseKey(approved_key)

    @classmethod
    def _is_autostart_enabled(cls):
        """检查是否已设置开机启动，并排除任务管理器中的“已禁用”状态"""
        import winreg

        key = None
        value = None
        try:
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, cls.AUTOSTART_RUN_KEY, 0, winreg.KEY_READ)
            value, _ = winreg.QueryValueEx(key, cls.AUTOSTART_VALUE_NAME)
        except OSError:
            return False
        finally:
            if key is not None:
                winreg.CloseKey(key)

        if not value:
            return False
        if not cls._autostart_commands_match(value, cls._build_autostart_command()):
            return False
        return not cls._is_startup_approved_disabled(cls.AUTOSTART_VALUE_NAME)

    @classmethod
    def _clear_startup_approved_override(cls, value_name=None):
        """清除任务管理器留下的禁用标记，使新写入的 Run 项能够真正生效"""
        import winreg

        value_name = value_name or cls.AUTOSTART_VALUE_NAME
        approved_key = None
        try:
            approved_key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, cls.AUTOSTART_APPROVED_KEY, 0, winreg.KEY_SET_VALUE)
            try:
                winreg.DeleteValue(approved_key, value_name)
            except FileNotFoundError:
                pass
        except FileNotFoundError:
            pass
        finally:
            if approved_key is not None:
                winreg.CloseKey(approved_key)

    @classmethod
    def _remove_legacy_autostart_entries(cls):
        """清理旧版 ScheduleTracker 名称的启动项及禁用标记"""
        import winreg

        if not cls.AUTOSTART_LEGACY_VALUE_NAMES:
            return
        key = None
        try:
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, cls.AUTOSTART_RUN_KEY, 0, winreg.KEY_SET_VALUE)
            for legacy_name in cls.AUTOSTART_LEGACY_VALUE_NAMES:
                try:
                    winreg.DeleteValue(key, legacy_name)
                except FileNotFoundError:
                    pass
        except FileNotFoundError:
            pass
        finally:
            if key is not None:
                winreg.CloseKey(key)
        for legacy_name in cls.AUTOSTART_LEGACY_VALUE_NAMES:
            cls._clear_startup_approved_override(legacy_name)

    @classmethod
    def _migrate_legacy_autostart(cls):
        """迁移旧版启动项并修复因程序移动导致的启动路径失效"""
        import sys
        import winreg

        if not getattr(sys, 'frozen', False) or not cls.AUTOSTART_LEGACY_VALUE_NAMES:
            return
        key = None
        legacy_present = False
        legacy_enabled = False
        current_present = False
        current_mismatch = False
        expected_command = cls._build_autostart_command()
        try:
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, cls.AUTOSTART_RUN_KEY, 0, winreg.KEY_READ)
            for legacy_name in cls.AUTOSTART_LEGACY_VALUE_NAMES:
                try:
                    value, _ = winreg.QueryValueEx(key, legacy_name)
                except OSError:
                    continue
                legacy_present = True
                if value and not cls._is_startup_approved_disabled(legacy_name):
                    legacy_enabled = True
            try:
                current_value, _ = winreg.QueryValueEx(key, cls.AUTOSTART_VALUE_NAME)
                current_present = bool(current_value)
                current_mismatch = (
                    current_present
                    and not cls._autostart_commands_match(current_value, expected_command))
            except OSError:
                pass
        except OSError:
            return
        finally:
            if key is not None:
                winreg.CloseKey(key)

        current_active = (
            current_present
            and not cls._is_startup_approved_disabled(cls.AUTOSTART_VALUE_NAME))
        if not legacy_present and not (current_active and current_mismatch):
            return
        try:
            if legacy_enabled or (current_active and current_mismatch):
                cls._set_autostart(True)
            else:
                cls._remove_legacy_autostart_entries()
        except OSError:
            pass

    @classmethod
    def _set_autostart(cls, enabled):
        """设置或取消开机启动，同时清理系统的启动禁用标记和旧版启动项"""
        import winreg

        key = None
        try:
            key = winreg.CreateKeyEx(
                winreg.HKEY_CURRENT_USER, cls.AUTOSTART_RUN_KEY, 0,
                winreg.KEY_SET_VALUE | winreg.KEY_QUERY_VALUE)
            if enabled:
                command = cls._build_autostart_command()
                winreg.SetValueEx(
                    key, cls.AUTOSTART_VALUE_NAME, 0, winreg.REG_SZ, command)
                saved_command, _ = winreg.QueryValueEx(key, cls.AUTOSTART_VALUE_NAME)
                if saved_command != command:
                    return False, "注册表中的启动命令校验失败。"
                cls._clear_startup_approved_override()
            else:
                try:
                    winreg.DeleteValue(key, cls.AUTOSTART_VALUE_NAME)
                except FileNotFoundError:
                    pass
                cls._clear_startup_approved_override()
            cls._remove_legacy_autostart_entries()
            return True, None
        except OSError as error:
            return False, f"{error}"
        finally:
            if key is not None:
                winreg.CloseKey(key)

    # ==================== 系统托盘 ====================

    def _init_tray(self):
        """初始化系统托盘图标，使程序可以最小化到托盘"""
        self.tray_icon = QSystemTrayIcon(self)
        self._update_tray_icon()
        self.tray_icon.setToolTip("WovenDay · 织就光阴 - 应用使用追踪")

        tray_menu = QMenu()
        tray_menu.setStyleSheet(self.theme_manager.menu_style())
        show_action = QAction("显示主窗口", self)
        show_action.triggered.connect(self._show_window)
        quit_action = QAction("退出", self)
        quit_action.triggered.connect(self._quit_app)

        tray_menu.addAction(show_action)
        tray_menu.addSeparator()
        tray_menu.addAction(quit_action)

        self.tray_icon.setContextMenu(tray_menu)
        self.tray_icon.activated.connect(self._on_tray_activated)
        self.tray_icon.show()

        # 主题变化时刷新托盘菜单样式
        self.theme_manager.theme_changed.connect(self._update_tray_menu)

    def _update_tray_icon(self):
        """设置系统托盘使用软件标志"""
        self.tray_icon.setIcon(QIcon(app_icon_path()))

    def _update_tray_menu(self):
        """主题变化时刷新托盘菜单样式"""
        if hasattr(self, 'tray_icon') and self.tray_icon.contextMenu():
            self.tray_icon.contextMenu().setStyleSheet(self.theme_manager.menu_style())

    def _init_refresh_timer(self):
        """初始化定时刷新器，每隔一段时间自动刷新界面数据"""
        self.refresh_timer = QTimer(self)
        self.refresh_timer.timeout.connect(self._refresh_current_view)
        self.refresh_timer.start(5000)  # 每5秒刷新一次

        # 定时保存布局（每60秒自动保存一次）
        self.save_timer = QTimer(self)
        self.save_timer.timeout.connect(self._auto_save_layout)
        self.save_timer.start(60000)

    def _refresh_current_view(self):
        """刷新当前显示的视图"""
        current = self._current_tab_index
        if current == 0:
            self.day_view.refresh()
        else:
            self.week_view.refresh()

    def _show_window(self):
        """显示主窗口，并回到今天/本周"""
        # 每次重新打开窗口时，默认展示今天（日视图）与本周（周视图）
        self.day_view.reset_to_today()
        self.week_view.reset_to_this_week()
        self.showNormal()
        self.activateWindow()

    def _on_tray_activated(self, reason):
        """系统托盘图标被点击时的处理"""
        if reason == QSystemTrayIcon.DoubleClick:
            self._show_window()

    def _quit_app(self):
        """退出应用，保存界面布局"""
        success, error = self.shutdown()
        if not success:
            QMessageBox.critical(
                self, "退出失败", f"无法安全停止监控并关闭数据存储：\n{error}")
            return
        QApplication.quit()

    def shutdown(self):
        """等待监控线程完全退出后关闭数据库；可安全重复调用"""
        if self._storage_closed:
            return True, None
        self._auto_save_layout()
        try:
            self.monitor.stop()
        except Exception as error:
            return False, error
        self.db.close()
        self._storage_closed = True
        return True, None

    def _auto_save_layout(self):
        """自动保存界面布局"""
        try:
            self.day_view.save_layout()
        except Exception:
            pass

    def closeEvent(self, event):
        """重写关闭事件，保存布局后最小化到系统托盘"""
        self._auto_save_layout()
        event.ignore()
        self.hide()

    def nativeEvent(self, eventType, message):
        """处理Windows系统消息：无边框窗口拖拽/缩放 + 关机注销清理"""
        if eventType == b"windows_generic_MSG":
            import ctypes
            msg = ctypes.wintypes.MSG.from_address(message.__int__())

            # WM_NCHITTEST = 0x0084：让标题栏支持拖拽和贴边分屏，边缘支持缩放
            if msg.message == 0x0084:
                # 从 lParam 提取屏幕坐标（有符号 16 位）
                screen_x = msg.lParam & 0xFFFF
                screen_y = (msg.lParam >> 16) & 0xFFFF
                if screen_x >= 0x8000:
                    screen_x -= 0x10000
                if screen_y >= 0x8000:
                    screen_y -= 0x10000

                from PyQt5.QtCore import QPoint
                pos = self.mapFromGlobal(QPoint(screen_x, screen_y))
                x, y = pos.x(), pos.y()
                w, h = self.width(), self.height()
                border = 5  # 可缩放边距

                # 标题栏区域：空白处返回 HTCAPTION 支持拖拽和 Aero Snap；
                # 命中标题栏内的按钮/标签时返回 HTCLIENT，让 Qt 正常处理点击
                title_bar_rect = self.title_bar.geometry()
                if title_bar_rect.contains(x, y):
                    child = self.childAt(QPoint(x, y))
                    if child is self.title_bar:
                        return True, 2  # HTCAPTION
                    return True, 1  # HTCLIENT

                # 窗口边缘返回对应缩放方向
                if y < border:
                    if x < border:
                        return True, 13  # HTTOPLEFT
                    elif x > w - border:
                        return True, 14  # HTTOPRIGHT
                    return True, 12  # HTTOP
                elif y > h - border:
                    if x < border:
                        return True, 16  # HTBOTTOMLEFT
                    elif x > w - border:
                        return True, 17  # HTBOTTOMRIGHT
                    return True, 15  # HTBOTTOM
                elif x < border:
                    return True, 10  # HTLEFT
                elif x > w - border:
                    return True, 11  # HTRIGHT

            # WM_QUERYENDSESSION = 0x0011，系统关机/注销时发送
            # WM_ENDSESSION = 0x0016，系统确认关机
            if msg.message in (0x0011, 0x0016):
                # 系统正在关机/注销，等待监控线程退出后关闭存储
                self.shutdown()
        return super().nativeEvent(eventType, message)

    def changeEvent(self, event):
        """监听窗口状态变化"""
        if event.type() == event.WindowStateChange:
            # 更新最大化/还原按钮状态
            if hasattr(self, 'title_bar'):
                self.title_bar.update_maximize_button()
            if self.windowState() & Qt.WindowMinimized:
                # 最小化时隐藏到托盘
                QTimer.singleShot(0, self.hide)
        super().changeEvent(event)
