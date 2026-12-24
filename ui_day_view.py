"""
日视图界面模块
显示某一天的应用使用情况，包括：
- 可缩放拖拽的应用使用时间轴（0-24小时，彩色色块）
- 左侧：文档/窗口标题使用详情表（含图标列）
- 右侧：应用使用时长统计表（含图标列和百分比色条）
"""

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTableWidget,
    QTableWidgetItem, QHeaderView, QPushButton,
    QSplitter, QFrame, QStyleOptionViewItem, QItemDelegate,
    QToolTip, QLineEdit, QMessageBox
)
from PyQt5.QtCore import Qt, QDate, QRectF, QPoint, QSize, QTimer, pyqtSignal
from PyQt5.QtGui import QPainter, QColor, QFont, QPen, QBrush, QPixmap, QCursor, QIcon
from PyQt5.QtWidgets import QStyle
from calendar_popup import CalendarPopup
from datetime import datetime

from database import Database
from settings import Settings
from icon_extractor import get_app_icon_and_color
from theme import current, qcolor, get_theme_manager


class TimelineWidget(QWidget):
    """
    可缩放拖拽的时间轴控件
    在0-24小时的时间轴上绘制彩色色块
    支持鼠标滚轮缩放、拖拽平移、悬停显示文档标题
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.blocks = []  # 色块列表，每项为 (start_hour, end_hour, color, label)
        self.setMinimumHeight(80)
        self.setMaximumHeight(105)

        # 缩放和偏移参数
        self._zoom = 1.0       # 缩放倍数，1.0表示显示完整24小时
        self._offset = 0.0     # 水平偏移量（小时为单位）
        self._dragging = False
        self._last_mouse_x = 0

        self.setMouseTracking(True)

    def set_blocks(self, blocks):
        """设置色块数据"""
        self.blocks = blocks
        self.update()

    def get_zoom(self):
        """获取当前缩放倍数"""
        return self._zoom

    def get_offset(self):
        """获取当前偏移量"""
        return self._offset

    def set_view(self, zoom, offset):
        """设置缩放和偏移，供外部同步调用"""
        self._zoom = zoom
        self._offset = max(0, min(offset, 24 - 24 / self._zoom))
        self.update()

    def _hour_to_x(self, hour, margin_left, usable_w):
        """将小时数转换为x坐标"""
        return margin_left + ((hour - self._offset) * self._zoom / 24.0) * usable_w

    def _x_to_hour(self, x, margin_left, usable_w):
        """将x坐标转换为小时数"""
        if usable_w <= 0:
            return 0
        return self._offset + ((x - margin_left) / usable_w) * 24.0 / self._zoom

    def paintEvent(self, event):
        """绘制时间轴和色块"""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        w = self.width()
        h = self.height()

        # 绘制参数
        margin_left = 30
        margin_right = 10
        label_h = 20       # 数字标签区域高度（增大）
        timeline_y = label_h + 2
        timeline_h = h - timeline_y - 4
        usable_w = w - margin_left - margin_right

        # 绘制背景
        painter.fillRect(self.rect(), QColor(current.bg_dark))

        # 绘制时间轴背景
        painter.fillRect(
            int(margin_left), int(timeline_y),
            int(usable_w), int(timeline_h),
            QColor(current.bg_control)
        )

        # 绘制时间刻度和标签
        font = QFont("Fira Code", 9)
        painter.setFont(font)

        # 计算每小时占用的像素宽度，决定刻度精度
        # zoom=1.0时显示24小时，每小时约33px；zoom=4.8时显示5小时，每小时约160px
        hour_pixel_width = self._zoom * usable_w / 24.0

        # 根据缩放级别决定显示哪些刻度
        # 可见小时数 = 24 / zoom
        visible_hours = 24.0 / self._zoom

        if visible_hours <= 0.75:
            # 显示45分钟以内：显示1分钟刻度
            minute_interval = 1
            label_minutes = 5  # 每5分钟显示标签
        elif visible_hours <= 3:
            # 显示3小时以内：显示5分钟刻度
            minute_interval = 5
            label_minutes = 15  # 每15分钟显示标签
        elif visible_hours <= 8:
            # 显示3~8小时：显示15分钟刻度
            minute_interval = 15
            label_minutes = 15  # 每个15分钟都显示标签
        else:
            # 显示8小时以上：只显示小时刻度
            minute_interval = 0
            label_minutes = 0

        for hour in range(0, 25):
            x = self._hour_to_x(hour, margin_left, usable_w)
            # 小时刻度线和标签（仅绘制可见范围内的）
            if x >= margin_left - 5 and x <= margin_left + usable_w + 5:
                # 小时刻度线（贯穿整个时间轴高度）
                painter.setPen(QPen(QColor(current.text_muted), 1))
                painter.drawLine(int(x), int(timeline_y), int(x), int(timeline_y + timeline_h))
                # 小时数字标签
                painter.setPen(QColor(current.text_secondary))
                painter.drawText(
                    int(x - 12), 0,
                    24, label_h,
                    Qt.AlignCenter,
                    str(hour)
                )

            # 绘制子刻度（即使整点不可见，子刻度仍可能可见）
            if minute_interval > 0 and hour < 24:
                for minute in range(minute_interval, 60, minute_interval):
                    sub_hour = hour + minute / 60.0
                    sx = self._hour_to_x(sub_hour, margin_left, usable_w)
                    if sx < margin_left - 5 or sx > margin_left + usable_w + 5:
                        continue
                    # 判断是否需要显示标签
                    is_label = (minute % label_minutes == 0)
                    # 刻度线高度：有标签的用1/2，无标签的用1/4
                    tick_height = timeline_h // 2 if is_label else timeline_h // 4
                    painter.setPen(QPen(QColor(current.border_dim), 1))
                    painter.drawLine(
                        int(sx), int(timeline_y + timeline_h - tick_height),
                        int(sx), int(timeline_y + timeline_h)
                    )
                    # 显示分钟标签
                    if is_label:
                        painter.setPen(QColor(current.text_muted))
                        painter.setFont(QFont("Fira Code", 7))
                        painter.drawText(
                            int(sx - 15), 0,
                            30, label_h,
                            Qt.AlignCenter,
                            str(minute)
                        )
                        painter.setFont(font)

        # 绘制色块
        for start_h, end_h, color_hex, label in self.blocks:
            x1 = self._hour_to_x(start_h, margin_left, usable_w)
            x2 = self._hour_to_x(end_h, margin_left, usable_w)
            # 跳过不可见的色块
            if x2 < margin_left or x1 > margin_left + usable_w:
                continue
            # 裁剪到可见区域
            x1 = max(x1, margin_left)
            x2 = min(x2, margin_left + usable_w)
            color = QColor(color_hex)
            painter.fillRect(
                int(x1) + 1, int(timeline_y) + 1,
                max(int(x2 - x1) - 2, 1), int(timeline_h) - 2,
                color
            )

        painter.end()

    def wheelEvent(self, event):
        """鼠标滚轮缩放时间轴"""
        delta = event.angleDelta().y()
        old_zoom = self._zoom

        if delta > 0:
            self._zoom = min(self._zoom * 1.2, 48.0)  # 最大放大48倍
        else:
            self._zoom = max(self._zoom / 1.2, 1.0)   # 最小1倍（显示完整24小时）

        # 以鼠标位置为中心缩放
        margin_left = 30
        usable_w = self.width() - margin_left - 10
        mouse_x = event.pos().x() - margin_left
        if usable_w > 0 and mouse_x > 0:
            # 鼠标指向的小时数
            mouse_hour = self._offset + (mouse_x / usable_w) * 24.0 / old_zoom
            # 缩放后保持鼠标指向的小时数不变
            self._offset = mouse_hour - (mouse_x / usable_w) * 24.0 / self._zoom

        self._offset = max(0, min(self._offset, 24 - 24 / self._zoom))
        self._notify_sync()
        self.update()

    def mousePressEvent(self, event):
        """鼠标按下开始拖拽"""
        if event.button() == Qt.LeftButton:
            self._dragging = True
            self._last_mouse_x = event.pos().x()
            self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, event):
        """鼠标移动：拖拽或显示悬停提示"""
        if self._dragging:
            delta_x = event.pos().x() - self._last_mouse_x
            self._last_mouse_x = event.pos().x()

            margin_left = 30
            usable_w = self.width() - margin_left - 10
            if usable_w > 0:
                # 像素偏移转换为小时偏移
                delta_hour = -delta_x * 24.0 / (usable_w * self._zoom)
                self._offset = max(0, min(self._offset + delta_hour, 24 - 24 / self._zoom))
                self._notify_sync()
                self.update()
        else:
            # 悬停提示：显示鼠标所在位置对应的文档标题
            self._show_hover_tooltip(event.pos())

    def _show_hover_tooltip(self, pos):
        """在鼠标位置显示悬停提示，只显示最前方窗口对应的应用信息"""
        margin_left = 30
        margin_right = 10
        usable_w = self.width() - margin_left - margin_right
        timeline_y = 22
        timeline_h = self.height() - timeline_y - 4

        # 检查鼠标是否在时间轴区域内
        if pos.x() < margin_left or pos.x() > margin_left + usable_w:
            QToolTip.hideText()
            return
        if pos.y() < timeline_y or pos.y() > timeline_y + timeline_h:
            QToolTip.hideText()
            return

        # 计算鼠标指向的小时数
        mouse_hour = self._x_to_hour(pos.x(), margin_left, usable_w)

        # 查找鼠标所在位置对应的色块（只显示最后匹配的，即最前方的窗口）
        found_label = None
        for start_h, end_h, color_hex, label in self.blocks:
            if start_h <= mouse_hour <= end_h:
                start_str = self._hour_to_time_str(start_h)
                end_str = self._hour_to_time_str(end_h)
                found_label = f"{label} ({start_str}-{end_str})"

        if found_label:
            QToolTip.showText(self.mapToGlobal(pos), found_label, self)
        else:
            # 没有色块时显示时间
            time_str = self._hour_to_time_str(mouse_hour)
            QToolTip.showText(self.mapToGlobal(pos), time_str, self)

    @staticmethod
    def _hour_to_time_str(hour):
        """将小时浮点数转换为时间字符串"""
        h = int(hour)
        m = int((hour - h) * 60)
        return f"{h:02d}:{m:02d}"

    def mouseReleaseEvent(self, event):
        """鼠标释放结束拖拽"""
        if event.button() == Qt.LeftButton:
            self._dragging = False
            self.setCursor(Qt.ArrowCursor)

    def _notify_sync(self):
        """通知父组件（不再需要同步PC时间轴，保留接口）"""
        pass


class IconDelegate(QItemDelegate):
    """
    自定义委托，在图标列绘制应用图标
    图标数据通过Qt.UserRole存储为QPixmap
    """

    def __init__(self, parent=None):
        super().__init__(parent)

    def paint(self, painter, option, index):
        """绘制应用图标"""
        model = index.model()
        pixmap = model.data(index, Qt.UserRole)

        # 绘制背景（交替行颜色）
        if option.state & QStyle.State_Selected:
            painter.fillRect(option.rect, qcolor(current.selected_bg))
        elif option.features & QStyleOptionViewItem.Alternate:
            painter.fillRect(option.rect, QColor(current.alternate_bg))
        else:
            painter.fillRect(option.rect, QColor(current.bg_dark))

        if pixmap and isinstance(pixmap, QPixmap):
            # 在单元格中心绘制图标
            icon_size = 20
            x = option.rect.x() + (option.rect.width() - icon_size) // 2
            y = option.rect.y() + (option.rect.height() - icon_size) // 2
            painter.drawPixmap(x, y, icon_size, icon_size, pixmap)


class ColorRectDelegate(QItemDelegate):
    """
    自定义委托，在颜色列绘制一个填满颜色的矩形
    """

    def __init__(self, parent=None):
        super().__init__(parent)

    def paint(self, painter, option, index):
        """绘制颜色矩形"""
        model = index.model()
        color_hex = model.data(index, Qt.UserRole)

        # 绘制背景
        if option.state & QStyle.State_Selected:
            painter.fillRect(option.rect, qcolor(current.selected_bg))
        elif option.features & QStyleOptionViewItem.Alternate:
            painter.fillRect(option.rect, QColor(current.alternate_bg))
        else:
            painter.fillRect(option.rect, QColor(current.bg_dark))

        if color_hex:
            rect = option.rect
            margin = 4
            painter.fillRect(
                rect.x() + margin,
                rect.y() + margin,
                rect.width() - 2 * margin,
                rect.height() - 2 * margin,
                QColor(color_hex)
            )


class PercentageDelegate(QItemDelegate):
    """
    自定义委托，在表格单元格中绘制百分比色条和文字
    色条长度对应百分比，颜色与应用颜色一致
    """

    def __init__(self, parent=None):
        super().__init__(parent)

    def paint(self, painter, option, index):
        """绘制带色条的百分比单元格"""
        # 获取数据
        model = index.model()
        pct_data = model.data(index, Qt.UserRole)
        color_hex = model.data(index, Qt.UserRole + 1)

        if pct_data is None:
            super().paint(painter, option, index)
            return

        # 绘制背景（交替行颜色）
        if option.state & QStyle.State_Selected:
            painter.fillRect(option.rect, qcolor(current.selected_bg))
        elif option.features & QStyleOptionViewItem.Alternate:
            painter.fillRect(option.rect, QColor(current.alternate_bg))
        else:
            painter.fillRect(option.rect, QColor(current.bg_dark))

        # 绘制色条
        rect = option.rect
        bar_margin = 4
        bar_height = rect.height() - 2 * bar_margin
        bar_max_width = rect.width() - 2 * bar_margin

        if pct_data > 0 and color_hex:
            bar_width = bar_max_width * (pct_data / 100.0)
            color = QColor(color_hex)
            color.setAlpha(180)
            painter.fillRect(
                rect.x() + bar_margin,
                rect.y() + bar_margin,
                int(bar_width),
                int(bar_height),
                color
            )

        # 绘制百分比文字
        painter.setPen(QColor(current.text_primary))
        font = QFont("Fira Code", 9)
        painter.setFont(font)
        painter.drawText(
            rect.x() + bar_margin,
            rect.y(),
            int(bar_max_width),
            rect.height(),
            Qt.AlignVCenter | Qt.AlignLeft,
            f" {pct_data:.1f}%"
        )


class DayView(QWidget):
    """日视图主界面，包含时间轴、文档详情和统计表"""

    week_selected = pyqtSignal(QDate)

    def __init__(self, db, settings, parent=None):
        super().__init__(parent)
        self.db = db
        self.settings = settings
        self.current_date = QDate.currentDate()
        self._init_ui()
        self._restore_layout()
        self._load_data()

    def _init_ui(self):
        """初始化界面布局"""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(8)

        # 顶部日期选择栏
        date_bar = QHBoxLayout()
        date_bar.setSpacing(8)

        # 主界面主要按钮统一：与周视图、设置等按钮共享同一套尺寸与样式
        secondary_style = get_theme_manager().secondary_btn_style()

        self.btn_prev_day = QPushButton("< 前一天")
        self.btn_prev_day.setFixedSize(104, 32)
        self.btn_prev_day.setStyleSheet(secondary_style)
        self.btn_prev_day.clicked.connect(self._prev_day)

        # 日历按钮（绘制日历图标）
        self.btn_calendar = QPushButton()
        self.btn_calendar.setFixedSize(32, 32)
        self.btn_calendar.setToolTip("选择日期")
        self.btn_calendar.setIconSize(QSize(16, 16))
        self.btn_calendar.setStyleSheet(secondary_style)
        calendar_icon = self._create_calendar_icon()
        self.btn_calendar.setIcon(calendar_icon)
        self.btn_calendar.clicked.connect(self._show_calendar)

        # 日期显示框（只读）
        self.date_display = QLineEdit(self.current_date.toString("yyyy-MM-dd"))
        self.date_display.setReadOnly(True)
        self.date_display.setFixedSize(128, 32)
        self.date_display.setAlignment(Qt.AlignCenter)
        self.date_display.setStyleSheet(self._date_display_style())

        self.btn_next_day = QPushButton("后一天 >")
        self.btn_next_day.setFixedSize(104, 32)
        self.btn_next_day.setStyleSheet(secondary_style)
        self.btn_next_day.clicked.connect(self._next_day)

        self.btn_today = QPushButton("今天")
        self.btn_today.setFixedSize(64, 32)
        self.btn_today.setStyleSheet(secondary_style)
        self.btn_today.clicked.connect(self._go_today)

        date_bar.addStretch()
        date_bar.addWidget(self.btn_prev_day)
        date_bar.addWidget(self.btn_calendar)
        date_bar.addWidget(self.date_display)
        date_bar.addWidget(self.btn_next_day)
        date_bar.addWidget(self.btn_today)
        date_bar.addStretch()

        # 时间轴标题行：标题 + 右侧缩放提示（离时间轴更近、颜色更深）
        timeline_title_bar = QHBoxLayout()
        timeline_title_bar.setSpacing(8)
        self.timeline_label = QLabel("应用使用时间轴")
        self.timeline_label.setFixedHeight(32)
        self.timeline_label.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)
        self.timeline_label.setStyleSheet(self._section_title_style())
        timeline_title_bar.addWidget(self.timeline_label)
        timeline_title_bar.addStretch()
        self.zoom_hint = QLabel("滚轮缩放 | 拖拽平移")
        self.zoom_hint.setFixedHeight(32)
        self.zoom_hint.setAlignment(Qt.AlignVCenter | Qt.AlignRight)
        self.zoom_hint.setStyleSheet(self._zoom_hint_style())
        timeline_title_bar.addWidget(self.zoom_hint)

        self.timeline = TimelineWidget()

        # 下方左右分栏
        self.splitter = QSplitter(Qt.Horizontal)

        # 左侧：文档详情表
        left_frame = QFrame()
        left_layout = QVBoxLayout(left_frame)
        left_layout.setContentsMargins(0, 0, 8, 0)
        left_layout.setSpacing(8)

        self.left_title = QLabel("文档使用详情")
        self.left_title.setFixedHeight(32)
        self.left_title.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)
        self.left_title.setStyleSheet(self._section_title_style())
        left_layout.addWidget(self.left_title)

        self.doc_table = QTableWidget()
        self.doc_table.setColumnCount(7)
        self.doc_table.setHorizontalHeaderLabels(["序号", "图标", "应用", "文档标题", "开始时间", "结束时间", "持续时间"])
        header = self.doc_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Interactive)
        self.doc_table.verticalHeader().setVisible(False)
        self.doc_table.setColumnWidth(0, 40)
        self.doc_table.setColumnWidth(1, 40)
        self.doc_table.setColumnWidth(2, 100)
        self.doc_table.setColumnWidth(3, 250)
        self.doc_table.setColumnWidth(4, 90)
        self.doc_table.setColumnWidth(5, 90)
        self.doc_table.setColumnWidth(6, 90)
        self.doc_table.setAlternatingRowColors(True)
        self.doc_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.doc_table.setSelectionBehavior(QTableWidget.SelectRows)
        left_layout.addWidget(self.doc_table)

        self.doc_icon_delegate = IconDelegate(self.doc_table)
        self.doc_table.setItemDelegateForColumn(1, self.doc_icon_delegate)

        # 右侧：统计表
        right_frame = QFrame()
        right_layout = QVBoxLayout(right_frame)
        right_layout.setContentsMargins(8, 0, 0, 0)
        right_layout.setSpacing(8)

        # 标题栏：标题 + 复制按钮
        right_title_bar = QHBoxLayout()
        right_title_bar.setSpacing(8)
        self.right_title = QLabel("应用使用统计")
        self.right_title.setFixedHeight(32)
        self.right_title.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)
        self.right_title.setStyleSheet(self._section_title_style())
        right_title_bar.addWidget(self.right_title)
        right_title_bar.addStretch()

        self.btn_export_today = QPushButton("复制")
        self.btn_export_today.setFixedSize(64, 32)
        self.btn_export_today.setToolTip("复制当天应用使用统计表")
        self.btn_export_today.setStyleSheet(secondary_style)
        self.btn_export_today.clicked.connect(self._copy_day_summary)
        right_title_bar.addWidget(self.btn_export_today)

        right_layout.addLayout(right_title_bar)

        self.stats_table = QTableWidget()
        self.stats_table.setColumnCount(5)
        self.stats_table.setHorizontalHeaderLabels(["序号", "图标", "应用", "使用占比", "总时长"])
        stats_header = self.stats_table.horizontalHeader()
        stats_header.setSectionResizeMode(QHeaderView.Interactive)
        self.stats_table.verticalHeader().setVisible(False)
        self.stats_table.setColumnWidth(0, 40)
        self.stats_table.setColumnWidth(1, 40)
        self.stats_table.setColumnWidth(2, 120)
        self.stats_table.setColumnWidth(3, 200)
        self.stats_table.setColumnWidth(4, 90)
        self.stats_table.setAlternatingRowColors(True)
        self.stats_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.stats_table.setSelectionBehavior(QTableWidget.SelectRows)

        self.stats_icon_delegate = IconDelegate(self.stats_table)
        self.stats_table.setItemDelegateForColumn(1, self.stats_icon_delegate)

        self.pct_delegate = PercentageDelegate(self.stats_table)
        self.stats_table.setItemDelegateForColumn(3, self.pct_delegate)

        right_layout.addWidget(self.stats_table)

        self.splitter.addWidget(left_frame)
        self.splitter.addWidget(right_frame)
        self.splitter.setSizes([400, 400])

        # 组装布局
        main_layout.addLayout(date_bar)
        main_layout.addLayout(timeline_title_bar)
        main_layout.addWidget(self.timeline)
        main_layout.addWidget(self.splitter, 1)

    # ==================== 主题相关样式辅助 ====================

    def _date_display_style(self):
        """日期显示框样式（随当前主题动态取色）"""
        return (
            f"QLineEdit {{ background-color: {current.bg_control}; color: {current.text_secondary}; "
            f"border: 1px solid {current.border}; border-radius: 8px; padding: 0px 8px; "
            f"font-size: 12px; font-weight: bold; font-family: {current.font_family}; }}"
            f"QLineEdit:focus {{ border: 1px solid {current.text_secondary}; }}"
        )

    def _section_title_style(self):
        """分区标题样式"""
        return (
            f"color: {current.text_secondary}; font-size: 13px; font-weight: bold; "
            f"font-family: {current.font_family};"
        )

    def _zoom_hint_style(self):
        """缩放提示样式（颜色更深，贴近时间轴）"""
        return f"color: {current.text_secondary}; font-size: 11px; font-weight: bold;"

    def apply_theme(self):
        """主题切换后刷新样式与重绘"""
        secondary_style = get_theme_manager().secondary_btn_style()
        self.btn_prev_day.setStyleSheet(secondary_style)
        self.btn_calendar.setStyleSheet(secondary_style)
        self.btn_next_day.setStyleSheet(secondary_style)
        self.btn_today.setStyleSheet(secondary_style)
        self.btn_export_today.setStyleSheet(secondary_style)
        self.date_display.setStyleSheet(self._date_display_style())
        self.zoom_hint.setStyleSheet(self._zoom_hint_style())
        self.timeline_label.setStyleSheet(self._section_title_style())
        self.left_title.setStyleSheet(self._section_title_style())
        self.right_title.setStyleSheet(self._section_title_style())
        self.btn_calendar.setIcon(self._create_calendar_icon())
        self._recolor_app_names()
        self.timeline.update()
        self.doc_table.viewport().update()
        self.stats_table.viewport().update()

    def _recolor_app_names(self):
        """重新设置应用名列的前景色以匹配当前主题"""
        color = QColor(current.text_secondary)
        for table, col in ((self.doc_table, 2), (self.stats_table, 2)):
            for i in range(table.rowCount()):
                item = table.item(i, col)
                if item:
                    item.setForeground(color)

    @staticmethod
    def _create_calendar_icon():
        """创建日历图标"""
        pixmap = QPixmap(20, 20)
        pixmap.fill(QColor(0, 0, 0, 0))  # 透明背景
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)

        # 日历主体
        painter.setPen(QPen(QColor(current.border), 1))
        painter.setBrush(QBrush(QColor(current.bg_control)))
        painter.drawRoundedRect(1, 4, 18, 15, 4, 4)

        # 顶部主题色横条
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(QColor(current.text_secondary)))
        painter.drawRect(1, 4, 18, 4)

        # 顶部两个小环（挂环）
        painter.setPen(QPen(QColor(current.text_secondary), 1.5))
        painter.setBrush(Qt.NoBrush)
        painter.drawLine(5, 2, 5, 6)
        painter.drawLine(15, 2, 15, 6)

        # 日期网格点
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(QColor(current.text_primary)))
        dots = [(4, 11), (8, 11), (12, 11), (16, 11),
                (4, 15), (8, 15), (12, 15), (16, 15)]
        for x, y in dots:
            painter.drawEllipse(x - 1, y - 1, 2, 2)

        painter.end()
        return QIcon(pixmap)

    def _show_calendar(self):
        """弹出日历选择器（自定义暗色主题）"""
        calendar = CalendarPopup(
            self, self.current_date, self._on_calendar_date_clicked,
            self._on_calendar_week_clicked)
        # 定位在日历按钮下方
        btn_pos = self.btn_calendar.mapToGlobal(self.btn_calendar.rect().bottomLeft())
        calendar.move(btn_pos)
        calendar.show()

    def _on_calendar_date_clicked(self, date):
        """日历日期点击事件"""
        self.set_date(date)

    def _on_calendar_week_clicked(self, week_start):
        """日历周数点击事件：请求切换到周视图"""
        self.week_selected.emit(week_start)

    def set_date(self, date):
        """切换到指定日期（供主窗口与日历联动调用）"""
        self.current_date = QDate(date)
        self.date_display.setText(self.current_date.toString("yyyy-MM-dd"))
        self._load_data()

    def _copy_day_summary(self):
        """复制当天应用使用统计表到剪贴板"""
        from exporter import DataExporter
        from PyQt5.QtWidgets import QApplication

        try:
            date_str = self.current_date.toString("yyyy-MM-dd")
            text = DataExporter(self.db).get_day_summary_text(date_str)
            QApplication.clipboard().setText(text)

            self.btn_export_today.setText("已复制")
            self.btn_export_today.setEnabled(False)
            QTimer.singleShot(1500, self._reset_export_today_btn)
        except Exception as error:
            self.btn_export_today.setText("复制")
            self.btn_export_today.setEnabled(True)
            QMessageBox.warning(self, "复制失败", f"无法复制应用使用统计表：\n{error}")

    def _reset_export_today_btn(self):
        """恢复导出按钮为初始状态"""
        self.btn_export_today.setText("复制")
        self.btn_export_today.setEnabled(True)

    def _restore_layout(self):
        """从设置中恢复界面布局（列宽和分栏比例）"""
        # 恢复文档详情表列宽
        doc_defaults = [40, 40, 100, 250, 90, 90, 90]
        doc_widths = self.settings.get_column_widths("day_doc_table", doc_defaults)
        if len(doc_widths) == self.doc_table.columnCount():
            for i, w in enumerate(doc_widths):
                self.doc_table.setColumnWidth(i, w)

        # 恢复统计表列宽
        stats_defaults = [40, 40, 120, 200, 90]
        stats_widths = self.settings.get_column_widths("day_stats_table", stats_defaults)
        if len(stats_widths) == self.stats_table.columnCount():
            for i, w in enumerate(stats_widths):
                self.stats_table.setColumnWidth(i, w)

        # 恢复分栏比例
        splitter_defaults = [400, 400]
        splitter_sizes = self.settings.get_splitter_sizes("day_splitter", splitter_defaults)
        self.splitter.setSizes(splitter_sizes)

    def save_layout(self):
        """保存当前界面布局到设置"""
        # 保存文档详情表列宽
        doc_widths = [self.doc_table.columnWidth(i) for i in range(self.doc_table.columnCount())]
        self.settings.set_column_widths("day_doc_table", doc_widths)

        # 保存统计表列宽
        stats_widths = [self.stats_table.columnWidth(i) for i in range(self.stats_table.columnCount())]
        self.settings.set_column_widths("day_stats_table", stats_widths)

        # 保存分栏比例
        self.settings.set_splitter_sizes("day_splitter", self.splitter.sizes())

        self.settings.save()

    def sync_timelines(self, zoom, offset, sender):
        """同步时间轴（已移除PC时间轴，保留接口）"""
        pass

    def _prev_day(self):
        """切换到前一天"""
        self.current_date = self.current_date.addDays(-1)
        self.date_display.setText(self.current_date.toString("yyyy-MM-dd"))
        self._load_data()

    def _next_day(self):
        """切换到后一天"""
        self.current_date = self.current_date.addDays(1)
        self.date_display.setText(self.current_date.toString("yyyy-MM-dd"))
        self._load_data()

    def _go_today(self):
        """切换到今天"""
        self.current_date = QDate.currentDate()
        self.date_display.setText(self.current_date.toString("yyyy-MM-dd"))
        self._load_data()

    def reset_to_today(self):
        """重新打开窗口时回到今天（公开接口）"""
        self._go_today()

    def refresh(self):
        """刷新当前日期的数据"""
        self._load_data()

    def _load_data(self):
        """从数据库加载当前日期的数据并更新界面"""
        date_str = self.current_date.toString("yyyy-MM-dd")

        # 加载应用使用时间轴
        app_usage = self.db.get_day_app_usage(date_str)
        timeline_blocks = []
        for record in app_usage:
            end_time = record['end_time']
            if not end_time and self.current_date == QDate.currentDate():
                end_time = datetime.now().strftime("%H:%M:%S")
            if record['start_time'] and end_time:
                start_h = self._time_to_hours(record['start_time'])
                end_h = self._time_to_hours(end_time)
                name = self._strip_exe(record['name'])
                timeline_blocks.append((start_h, end_h, record['color'], name))
        self.timeline.set_blocks(timeline_blocks)

        # 加载文档详情表（倒序排列，最新在最上面）
        titles = self.db.get_day_window_titles(date_str)
        titles.reverse()  # 倒序：最新数据在最上面
        self.doc_table.setRowCount(len(titles))
        for i, t in enumerate(titles):
            name = self._strip_exe(t['name'])
            # 序号列
            seq_item = QTableWidgetItem(str(i + 1))
            seq_item.setTextAlignment(Qt.AlignCenter)
            self.doc_table.setItem(i, 0, seq_item)
            # 图标列 - 提取应用图标（传入db以获取保存的exe_path）
            icon_pixmap, _ = get_app_icon_and_color(t['name'], self.db)
            icon_item = QTableWidgetItem()
            icon_item.setData(Qt.UserRole, icon_pixmap)
            icon_item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            self.doc_table.setItem(i, 1, icon_item)
            # 应用名（主题色文字）
            app_item = QTableWidgetItem(name)
            app_item.setForeground(QColor(current.text_secondary))
            self.doc_table.setItem(i, 2, app_item)
            # 其他列
            self.doc_table.setItem(i, 3, QTableWidgetItem(t['title']))
            self.doc_table.setItem(i, 4, QTableWidgetItem(t['start_time'] or ""))
            self.doc_table.setItem(i, 5, QTableWidgetItem(t['end_time'] or "使用中"))
            self.doc_table.setItem(i, 6, QTableWidgetItem(self._format_duration(t['duration'])))

        # 加载统计表
        summary = self.db.get_day_app_summary(date_str)
        total_seconds = sum(s['total_duration'] for s in summary) if summary else 1
        self.stats_table.setRowCount(len(summary))
        for i, s in enumerate(summary):
            name = self._strip_exe(s['name'])
            # 序号列
            seq_item = QTableWidgetItem(str(i + 1))
            seq_item.setTextAlignment(Qt.AlignCenter)
            self.stats_table.setItem(i, 0, seq_item)
            # 图标列 - 提取应用图标
            icon_pixmap, _ = get_app_icon_and_color(s['name'], self.db)
            icon_item = QTableWidgetItem()
            icon_item.setData(Qt.UserRole, icon_pixmap)
            icon_item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            self.stats_table.setItem(i, 1, icon_item)
            # 应用名（主题色文字）
            app_item = QTableWidgetItem(name)
            app_item.setForeground(QColor(current.text_secondary))
            self.stats_table.setItem(i, 2, app_item)
            # 使用占比列 - 存储百分比和颜色数据供委托使用
            pct = (s['total_duration'] / total_seconds * 100) if total_seconds > 0 else 0
            pct_item = QTableWidgetItem()
            pct_item.setData(Qt.UserRole, pct)
            pct_item.setData(Qt.UserRole + 1, s['color'])
            self.stats_table.setItem(i, 3, pct_item)
            # 总时长
            self.stats_table.setItem(i, 4, QTableWidgetItem(self._format_duration(s['total_duration'])))

    def _time_to_hours(self, time_str):
        """将时间字符串(HH:MM:SS)转换为小时浮点数"""
        try:
            parts = time_str.split(":")
            h, m, s = int(parts[0]), int(parts[1]), int(parts[2])
            return h + m / 60.0 + s / 3600.0
        except (ValueError, IndexError):
            return 0.0

    @staticmethod
    def _strip_exe(name):
        """去掉应用名称中的.exe后缀"""
        if name and name.lower().endswith('.exe'):
            return name[:-4]
        return name

    def _format_duration(self, seconds):
        """将秒数格式化为hh:mm:ss格式"""
        if seconds is None:
            return "-"
        seconds = int(seconds)
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        secs = seconds % 60
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
