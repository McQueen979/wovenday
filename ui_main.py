"""
主界面框架模块
包含Tab栏切换，整合日视图和周视图
采用粘土拟态（Claymorphism）双主题风格：粉色 / 薄荷绿
"""

from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QTabWidget,
    QSystemTrayIcon, QMenu, QAction, QApplication,
    QFileDialog, QMessageBox, QPushButton, QHBoxLayout,
    QDialog, QCheckBox, QLabel, QDialogButtonBox,
    QFrame, QGraphicsDropShadowEffect,
    QButtonGroup, QStackedWidget, QComboBox, QDateEdit, QGridLayout
)
from PyQt5.QtCore import Qt, QTimer, QSize, QRectF, QDate
from PyQt5.QtGui import QIcon, QFont, QPainter, QPen, QBrush, QPixmap, QColor

from database import Database
from monitor import WindowMonitor
from ui_day_view import DayView
from ui_week_view import WeekView
from settings import Settings
from exporter import DataExporter
from theme import get_theme_manager


def _create_gear_icon(theme_manager, size=32):
    """绘制齿轮图标（8齿齿轮，让"设置"一眼可辨）"""
    t = theme_manager
    pixmap = QPixmap(size, size)
    pixmap.fill(QColor(0, 0, 0, 0))
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.translate(size / 2, size / 2)

    c = QColor(t.text_primary)
    # 外圈齿牙（8个）
    tooth_w = size * 0.085
    tooth_h = size * 0.14
    ring_r = size * 0.36
    painter.setPen(Qt.NoPen)
    painter.setBrush(QBrush(c))
    for i in range(8):
        painter.save()
        painter.rotate(i * 45)
        painter.drawRect(QRectF(-tooth_w / 2, -ring_r - tooth_h, tooth_w, tooth_h))
        painter.restore()

    # 主体圆
    painter.drawEllipse(QRectF(-ring_r, -ring_r, ring_r * 2, ring_r * 2))

    # 中心孔（用背景色挖空，形成齿轮内孔）
    painter.setBrush(QBrush(QColor(t.bg_darkest)))
    painter.drawEllipse(QRectF(-size * 0.14, -size * 0.14, size * 0.28, size * 0.28))

    painter.end()
    return QIcon(pixmap)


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
        self.title_label = QLabel("WovenDay · 织日")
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
        """绘制应用窗口图标：主题色圆环 + 背景色中心"""
        t = self.theme_manager
        pixmap = QPixmap(size, size)
        pixmap.fill(QColor(0, 0, 0, 0))
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(QColor(t.accent)))
        # 整体下移1px，使图标与右侧标题文字在视觉上对齐
        painter.drawEllipse(1, 2, size - 2, size - 2)
        painter.setBrush(QBrush(QColor(t.bg_dark)))
        inner = size // 3
        offset = (size - inner) // 2
        painter.drawEllipse(offset, offset + 1, inner, inner)
        painter.end()
        return pixmap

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


class ThemeDialog(QDialog):
    """主题切换对话框，展示四种配色主题"""

    CARD_SIZE = QSize(150, 88)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.theme_manager = get_theme_manager()
        self.setWindowTitle("主题设置")
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        self.setFixedSize(390, 300)
        self.setStyleSheet(self.theme_manager.dialog_style())
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 16, 20, 16)

        # 标题
        title = QLabel("选择你喜欢的主题")
        title.setStyleSheet(
            f"color: {self.theme_manager.text_primary}; font-size: 16px; font-weight: bold;"
        )
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)

        cards_layout = QGridLayout()
        cards_layout.setHorizontalSpacing(12)
        cards_layout.setVerticalSpacing(10)
        themes = [
            ("pink", "粉色主题", "#fff5f7", "#f472b6", "#be185d"),
            ("mint", "薄荷绿主题", "#f0fdf4", "#34d399", "#047857"),
            ("white", "白色主题", "#f7f8fa", "#697582", "#212529"),
            ("black", "黑色主题", "#181a1b", "#526e7b", "#f1f3f4"),
        ]
        self.theme_buttons = {}
        for index, (key, name, bg, accent, text) in enumerate(themes):
            button = self._create_theme_card(key, name, bg, accent, text)
            self.theme_buttons[key] = button
            cards_layout.addWidget(button, index // 2, index % 2)
        layout.addLayout(cards_layout)

        # 底部取消按钮
        bottom = QHBoxLayout()
        bottom.addStretch()
        cancel_btn = QPushButton("取消")
        cancel_btn.clicked.connect(self.reject)
        bottom.addWidget(cancel_btn)
        layout.addLayout(bottom)

        self._update_selection()

    def _create_theme_card(self, key, text, bg_color, accent_color, text_color):
        """创建一个主题预览卡片按钮"""
        btn = QPushButton(text)
        btn.setFixedSize(self.CARD_SIZE)
        btn.setCheckable(True)
        btn.setProperty("theme_key", key)
        btn.clicked.connect(lambda: self._on_theme_selected(key))

        # 卡片样式：大圆角 + 弱渐变 + 主题色装饰条
        btn.setStyleSheet(f"""
            QPushButton {{
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 #ffffff, stop:1 {bg_color});
                color: {text_color};
                border: 2px solid rgba(0, 0, 0, 0.06);
                border-radius: 20px;
                font-family: {self.theme_manager.font_family};
                font-size: 13px;
                font-weight: bold;
                padding: 8px;
            }}
            QPushButton:hover {{
                border: 2px solid {accent_color};
            }}
            QPushButton:checked {{
                border: 3px solid {accent_color};
                background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                    stop:0 #ffffff, stop:1 {bg_color});
            }}
        """)

        # 给卡片加柔和外阴影，增强粘土立体感
        shadow = QGraphicsDropShadowEffect(btn)
        shadow.setBlurRadius(16)
        shadow.setColor(QColor(0, 0, 0, 30))
        shadow.setOffset(4, 4)
        btn.setGraphicsEffect(shadow)

        return btn

    def _on_theme_selected(self, key):
        """用户点击主题卡片"""
        self.theme_manager.set_theme(key)
        self._update_selection()
        # 立即应用新主题的对话框背景
        self.setStyleSheet(self.theme_manager.dialog_style())
        self.accept()

    def _update_selection(self):
        """根据当前主题更新卡片选中状态"""
        current = self.theme_manager.current_key
        for key, button in self.theme_buttons.items():
            button.setChecked(current == key)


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
        self._init_tray()
        self._init_refresh_timer()

        # 监听主题切换，自动重刷整个界面样式
        self.theme_manager.theme_changed.connect(self._apply_theme)

    def _init_ui(self):
        """初始化主界面（无边框 + 自定义标题栏）"""
        self.setWindowTitle("WovenDay · 织日 - 应用使用追踪")
        # 无边框窗口（保留任务栏图标、最大最小化按钮功能）
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowMinimizeButtonHint | Qt.WindowMaximizeButtonHint)
        self.setAttribute(Qt.WA_TranslucentBackground, False)

        # 设置窗口图标
        self.setWindowIcon(QIcon(self._create_app_icon_pixmap(32)))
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

        # 设置按钮（与按天/按周按钮同尺寸、同间距、同样式）
        self.btn_settings = QPushButton("设置")
        self.btn_settings.setToolTip("设置")
        self.btn_settings.setFixedSize(88, 32)
        self.btn_settings.setIcon(_create_gear_icon(self.theme_manager))
        self.btn_settings.setIconSize(QSize(16, 16))
        self.btn_settings.setCursor(Qt.PointingHandCursor)
        self.btn_settings.clicked.connect(self._show_settings_menu_from)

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

    def _show_settings_menu_from(self):
        """从Tab栏设置按钮弹出设置菜单"""
        btn = self.btn_settings
        menu = self._create_settings_menu()
        btn_pos = btn.mapToGlobal(btn.rect().bottomLeft())
        menu.adjustSize()
        menu_width = menu.sizeHint().width()
        menu_height = menu.sizeHint().height()
        screen = QApplication.screenAt(btn_pos) or QApplication.primaryScreen()
        bounds = screen.availableGeometry()
        x = min(max(btn_pos.x(), bounds.left()), bounds.right() - menu_width + 1)
        y = btn_pos.y()
        if y + menu_height > bounds.bottom() + 1:
            y = btn.mapToGlobal(btn.rect().topLeft()).y() - menu_height
        y = min(max(y, bounds.top()), bounds.bottom() - menu_height + 1)
        btn_pos.setX(x)
        btn_pos.setY(y)
        menu.exec_(btn_pos)

    def _apply_theme(self):
        """主题切换后统一刷新全局样式与各子视图"""
        self.setStyleSheet(self.theme_manager.main_window_style())
        self.title_bar.apply_theme()
        self.day_view.apply_theme()
        self.week_view.apply_theme()
        header_style = self.theme_manager.secondary_btn_style()
        for button in self._header_buttons:
            button.setStyleSheet(header_style)
        self.btn_settings.setIcon(_create_gear_icon(self.theme_manager))
        self.setWindowIcon(QIcon(self._create_app_icon_pixmap(32)))
        self._update_tray_icon()

    def _create_app_icon_pixmap(self, size):
        """创建应用图标：主题色圆环 + 背景色中心"""
        t = self.theme_manager
        pixmap = QPixmap(size, size)
        pixmap.fill(QColor(0, 0, 0, 0))
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(QColor(t.accent)))
        painter.drawEllipse(2, 2, size - 4, size - 4)
        painter.setBrush(QBrush(QColor(t.bg_dark)))
        inner = size // 3
        offset = (size - inner) // 2
        painter.drawEllipse(offset, offset, inner, inner)
        painter.end()
        return pixmap

    def _create_settings_menu(self):
        """创建设置下拉菜单"""
        menu = QMenu(self)
        menu.setStyleSheet(self.theme_manager.menu_style())

        # 主题设置
        theme_action = QAction("主题设置...", self)
        theme_action.triggered.connect(self._show_theme_dialog)
        menu.addAction(theme_action)

        menu.addSeparator()

        export_action = QAction("导出数据...", self)
        export_action.triggered.connect(self._show_export_dialog)
        menu.addAction(export_action)

        menu.addSeparator()

        # 开机启动选项
        autostart_action = QAction("开机启动设置...", self)
        autostart_action.triggered.connect(self._show_autostart_dialog)
        menu.addAction(autostart_action)

        menu.addSeparator()

        # 跟踪设置选项
        tracking_action = QAction("跟踪设置...", self)
        tracking_action.triggered.connect(self._show_tracking_dialog)
        menu.addAction(tracking_action)

        return menu

    def _show_theme_dialog(self):
        """显示主题切换对话框"""
        dialog = ThemeDialog(self)
        dialog.exec_()

    def _show_export_dialog(self):
        """选择导出日期范围及格式，或导出完整数据库副本"""
        dialog = QDialog(self)
        dialog.setWindowTitle("导出数据")
        dialog.setWindowFlags(dialog.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        dialog.setFixedSize(390, 240)
        dialog.setStyleSheet(self.theme_manager.dialog_style())

        layout = QVBoxLayout(dialog)
        form = QGridLayout()
        form.setHorizontalSpacing(10)
        form.setVerticalSpacing(12)

        scope_combo = QComboBox()
        scope_combo.addItem("单日数据", "day")
        scope_combo.addItem("日期范围", "range")
        scope_combo.addItem("数据库副本", "database")
        format_combo = QComboBox()
        format_combo.addItem("CSV", "csv")
        format_combo.addItem("Excel", "excel")
        format_combo.addItem("JSON", "json")

        start_date = QDateEdit(QDate.currentDate())
        start_date.setCalendarPopup(True)
        start_date.setDisplayFormat("yyyy-MM-dd")
        end_date = QDateEdit(QDate.currentDate())
        end_date.setCalendarPopup(True)
        end_date.setDisplayFormat("yyyy-MM-dd")

        form.addWidget(QLabel("导出内容"), 0, 0)
        form.addWidget(scope_combo, 0, 1)
        form.addWidget(QLabel("开始日期"), 1, 0)
        form.addWidget(start_date, 1, 1)
        form.addWidget(QLabel("结束日期"), 2, 0)
        form.addWidget(end_date, 2, 1)
        form.addWidget(QLabel("文件格式"), 3, 0)
        form.addWidget(format_combo, 3, 1)
        layout.addLayout(form)

        buttons = QHBoxLayout()
        buttons.addStretch()
        cancel_button = QPushButton("取消")
        export_button = QPushButton("继续")
        buttons.addWidget(cancel_button)
        buttons.addWidget(export_button)
        layout.addLayout(buttons)
        cancel_button.clicked.connect(dialog.reject)
        export_button.clicked.connect(dialog.accept)

        def update_export_options():
            is_database = scope_combo.currentData() == "database"
            is_range = scope_combo.currentData() == "range"
            start_date.setEnabled(not is_database)
            end_date.setEnabled(is_range)
            format_combo.setEnabled(not is_database)

        scope_combo.currentIndexChanged.connect(update_export_options)
        update_export_options()

        if dialog.exec_() != QDialog.Accepted:
            return

        scope = scope_combo.currentData()
        date_start = start_date.date().toString("yyyy-MM-dd")
        date_end = end_date.date().toString("yyyy-MM-dd")
        if scope == "range" and start_date.date() > end_date.date():
            QMessageBox.warning(self, "日期范围无效", "开始日期不能晚于结束日期。")
            return

        file_format = format_combo.currentData()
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

    def _show_autostart_dialog(self):
        """弹出开机启动设置对话框"""
        dialog = QDialog(self)
        dialog.setWindowTitle("开机启动设置")
        dialog.setWindowFlags(dialog.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        dialog.setFixedSize(320, 150)
        dialog.setStyleSheet(self.theme_manager.dialog_style())

        layout = QVBoxLayout(dialog)
        layout.setSpacing(12)

        # 标题
        title_label = QLabel("开机启动设置")
        title_label.setStyleSheet(
            f"color: {self.theme_manager.text_primary}; font-size: 15px; font-weight: bold;"
        )
        layout.addWidget(title_label)

        # 复选框
        checkbox = QCheckBox("开机时自动启动 WovenDay")
        checkbox.setChecked(self._is_autostart_enabled())
        layout.addWidget(checkbox)

        # 按钮
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        ok_btn = QPushButton("确定")
        cancel_btn = QPushButton("取消")
        btn_layout.addWidget(ok_btn)
        btn_layout.addWidget(cancel_btn)
        layout.addLayout(btn_layout)

        def on_ok():
            success, error = self._set_autostart(checkbox.isChecked())
            if not success:
                QMessageBox.warning(dialog, "设置失败", f"无法更新开机启动设置：\n{error}")
                return
            status = "已开启" if checkbox.isChecked() else "已关闭"
            QMessageBox.information(dialog, "设置成功", f"开机启动{status}。")
            dialog.accept()

        ok_btn.clicked.connect(on_ok)
        cancel_btn.clicked.connect(dialog.reject)

        dialog.exec_()

    def _show_tracking_dialog(self):
        """弹出跟踪设置对话框"""
        from PyQt5.QtWidgets import QSpinBox

        current_min_duration = int(self.monitor.min_duration)

        dialog = QDialog(self)
        dialog.setWindowTitle("跟踪设置")
        dialog.setWindowFlags(dialog.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        dialog.setFixedSize(360, 180)
        dialog.setStyleSheet(self.theme_manager.dialog_style())

        layout = QVBoxLayout(dialog)
        layout.setSpacing(12)

        # 标题
        title_label = QLabel("跟踪设置")
        title_label.setStyleSheet(
            f"color: {self.theme_manager.text_primary}; font-size: 15px; font-weight: bold;"
        )
        layout.addWidget(title_label)

        # 最短持续时间设置
        duration_layout = QHBoxLayout()
        duration_label = QLabel("最短持续时间：")
        duration_layout.addWidget(duration_label)

        spinbox = QSpinBox()
        spinbox.setRange(1, 60)
        spinbox.setValue(current_min_duration)
        spinbox.setSuffix(" 秒")
        duration_layout.addWidget(spinbox)
        duration_layout.addStretch()
        layout.addLayout(duration_layout)

        # 说明文字
        hint_label = QLabel("短于此时间的应用切换将被忽略，合并到前一个应用")
        hint_label.setStyleSheet(f"color: {self.theme_manager.text_muted}; font-size: 10px;")
        layout.addWidget(hint_label)

        # 按钮
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        ok_btn = QPushButton("确定")
        cancel_btn = QPushButton("取消")
        btn_layout.addWidget(ok_btn)
        btn_layout.addWidget(cancel_btn)
        layout.addLayout(btn_layout)

        def on_ok():
            new_duration = spinbox.value()
            self.monitor.min_duration = new_duration
            # 保存到设置文件
            self.settings.set("min_duration", new_duration)
            self.settings.save()
            dialog.accept()

        ok_btn.clicked.connect(on_ok)
        cancel_btn.clicked.connect(dialog.reject)

        dialog.exec_()

    # ==================== 系统托盘 ====================

    def _init_tray(self):
        """初始化系统托盘图标，使程序可以最小化到托盘"""
        self.tray_icon = QSystemTrayIcon(self)
        self._update_tray_icon()
        self.tray_icon.setToolTip("WovenDay · 织日 - 应用使用追踪")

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
        """根据当前主题绘制托盘图标"""
        t = self.theme_manager
        tray_pixmap = QPixmap(16, 16)
        tray_pixmap.fill(QColor(0, 0, 0, 0))
        painter = QPainter(tray_pixmap)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(QColor(t.accent)))
        painter.drawEllipse(1, 1, 14, 14)
        painter.setBrush(QBrush(QColor(t.bg_dark)))
        painter.drawEllipse(5, 5, 6, 6)
        painter.end()
        self.tray_icon.setIcon(QIcon(tray_pixmap))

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
