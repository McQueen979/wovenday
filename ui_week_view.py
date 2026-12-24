"""
周视图界面模块
显示一周内应用使用情况，包括：
- 上半部分：应用使用统计表（图标、应用名、本周时长、历史总时长）
- 下半部分：每天各应用使用时长的图表（支持折线图和条形图切换，只显示前10+其他）
"""

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QTableWidget,
    QTableWidgetItem, QHeaderView, QPushButton, QComboBox,
    QSplitter, QFrame, QItemDelegate, QStyleOptionViewItem,
    QLineEdit, QApplication
)
from PyQt5.QtCore import Qt, QDate, QSize, QPoint, pyqtSignal
from PyQt5.QtGui import QColor, QPainter, QFont, QBrush, QPen, QPixmap, QIcon
from PyQt5.QtWidgets import QStyle
from calendar_popup import CalendarPopup
import html

from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
import matplotlib
matplotlib.use('Qt5Agg')
# 设置matplotlib中文字体
matplotlib.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'Fira Code']
matplotlib.rcParams['axes.unicode_minus'] = False

from database import Database
from icon_extractor import get_app_icon_and_color
from theme import current, qcolor, get_theme_manager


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


class MplCanvas(FigureCanvas):
    """支持鼠标悬停提示的matplotlib画布（浮动窗口为Qt顶层窗口，永远显示在最前）"""

    def __init__(self, figure, parent=None):
        super().__init__(figure)
        self.setParent(parent)
        self._hover_label = None
        self._day_data = {}  # {day_index: [(app_name, hours), ...]}
        self.setMouseTracking(True)
        self.mpl_connect('motion_notify_event', self._on_motion)
        self.mpl_connect('figure_leave_event', self._on_leave)

    def set_day_data(self, day_data):
        """设置每天的应用数据，用于悬停提示"""
        self._day_data = day_data

    def _create_hover_label(self):
        """创建Qt顶层浮动窗口（无边框、置顶、不抢鼠标焦点）"""
        label = QLabel()
        label.setWindowFlags(Qt.ToolTip | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        label.setAttribute(Qt.WA_TransparentForMouseEvents)
        label.setTextFormat(Qt.RichText)
        label.setWordWrap(False)
        label.setStyleSheet(
            f"background-color: {current.mpl_tooltip_bg};"
            f"color: {current.mpl_tooltip_text};"
            f"border: 1px solid {current.border_strong};"
            f"border-radius: 8px;"
            f"padding: 6px 10px;"
            f"font-family: 'Microsoft YaHei';"
            f"font-size: 11px;"
        )
        label.hide()
        return label

    @staticmethod
    def _display_width(text):
        """按中英文显示宽度估算字符宽度（中文等全角字符按 2 计算）"""
        width = 0
        for ch in str(text):
            if '\u4e00' <= ch <= '\u9fff' or '\u3000' <= ch <= '\u303f' or '\uff00' <= ch <= '\uffef':
                width += 2
            else:
                width += 1
        return width

    @classmethod
    def _truncate_name(cls, text, max_width=24):
        """截断过长的应用名，保证提示窗口两列宽度稳定"""
        text = str(text)
        if cls._display_width(text) <= max_width:
            return text
        ellipsis = "..."
        budget = max_width - cls._display_width(ellipsis)
        result = []
        used = 0
        for ch in text:
            char_width = cls._display_width(ch)
            if used + char_width > budget:
                break
            result.append(ch)
            used += char_width
        return "".join(result).rstrip() + ellipsis

    @classmethod
    def _build_hover_html(cls, day_label, items):
        """生成两列表格提示：按当天时长降序，应用名左对齐，时长右对齐"""
        rows = []
        for app_name, hours in sorted(items, key=lambda item: item[1], reverse=True):
            safe_name = html.escape(cls._truncate_name(app_name))
            rows.append(
                "<tr>"
                f'<td align="left" style="padding-right: 14px;">{safe_name}</td>'
                f'<td align="right" style="font-family: Consolas, monospace;">{hours:.2f} h</td>'
                "</tr>"
            )
        return (
            f"<b>{day_label}</b>"
            '<table cellspacing="0" cellpadding="2" style="margin-top: 4px;">'
            + "".join(rows)
            + "</table>"
        )

    def _on_leave(self, event):
        """鼠标离开画布时隐藏浮动窗口"""
        if self._hover_label:
            self._hover_label.hide()

    def _hide_hover(self):
        """隐藏浮动窗口"""
        if self._hover_label:
            self._hover_label.hide()

    def leaveEvent(self, event):
        """鼠标离开画布时隐藏浮动窗口（Qt层兜底）"""
        self._hide_hover()
        super().leaveEvent(event)

    def _on_motion(self, event):
        """鼠标移动事件，仅当鼠标位于某个条形上时显示Qt顶层浮动窗口"""
        if event.inaxes is None or event.xdata is None:
            self._hide_hover()
            return

        ax = event.inaxes

        # 遍历所有条形，找到鼠标所在的bar（鼠标不在任何条形上则隐藏）
        day_index = None
        for container in ax.containers:
            for bar in container:
                if bar.contains(event)[0]:
                    x = bar.get_x() + bar.get_width() / 2.0
                    day_index = int(round(x))
                    break
            if day_index is not None:
                break

        if day_index is None:
            self._hide_hover()
            return

        week_days = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
        if day_index < 0 or day_index > 6 or day_index not in self._day_data or not self._day_data[day_index]:
            self._hide_hover()
            return

        day_items = self._day_data[day_index]
        tooltip_html = self._build_hover_html(week_days[day_index], day_items)

        if self._hover_label is None:
            self._hover_label = self._create_hover_label()

        self._hover_label.setText(tooltip_html)
        self._hover_label.adjustSize()

        # matplotlib event.x/y 为 figure 像素坐标（y 从底部向上），转为 Qt 坐标（y 向下）
        px = int(event.x)
        py = int(self.height() - event.y)
        global_pos = self.mapToGlobal(QPoint(px, py))

        # 浮动窗口显示在鼠标右下方，超出屏幕右/下边界时反向偏移
        w = self._hover_label.width()
        h = self._hover_label.height()
        screen = QApplication.primaryScreen().availableGeometry()
        x = global_pos.x() + 15
        y = global_pos.y() + 15
        if x + w > screen.right():
            x = global_pos.x() - w - 15
        if y + h > screen.bottom():
            y = global_pos.y() - h - 15
        self._hover_label.move(x, y)
        self._hover_label.show()
        self._hover_label.raise_()


class WeekView(QWidget):
    """周视图主界面，包含统计表和图表"""

    date_selected = pyqtSignal(QDate)
    week_selected = pyqtSignal(QDate)

    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        # 计算当前周的起始日期（周一）
        self.current_date = QDate.currentDate()
        self.week_start = self._get_week_start(self.current_date)
        self.chart_type = "bar"  # 默认条形图
        self._init_ui()
        self._load_data()

    def _init_ui(self):
        """初始化界面布局"""
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(8)

        # 顶部周选择栏
        week_bar = QHBoxLayout()
        week_bar.setSpacing(8)

        # 主界面主要按钮统一：与日视图、设置等按钮共享同一套尺寸与样式
        secondary_style = get_theme_manager().secondary_btn_style()

        self.btn_prev_week = QPushButton("< 上一周")
        self.btn_prev_week.setFixedSize(104, 32)
        self.btn_prev_week.setStyleSheet(secondary_style)
        self.btn_prev_week.clicked.connect(self._prev_week)

        # 日历按钮（绘制日历图标）
        self.btn_calendar = QPushButton()
        self.btn_calendar.setFixedSize(32, 32)
        self.btn_calendar.setToolTip("选择日期跳转到该周")
        self.btn_calendar.setIconSize(QSize(16, 16))
        self.btn_calendar.setStyleSheet(secondary_style)
        calendar_icon = self._create_calendar_icon()
        self.btn_calendar.setIcon(calendar_icon)
        self.btn_calendar.clicked.connect(self._show_calendar)

        # 周显示框（只读）
        self.week_display = QLineEdit()
        self.week_display.setReadOnly(True)
        self.week_display.setFixedSize(208, 32)
        self.week_display.setAlignment(Qt.AlignCenter)
        self.week_display.setStyleSheet(self._week_display_style())

        self.btn_next_week = QPushButton("下一周 >")
        self.btn_next_week.setFixedSize(104, 32)
        self.btn_next_week.setStyleSheet(secondary_style)
        self.btn_next_week.clicked.connect(self._next_week)

        self.btn_this_week = QPushButton("本周")
        self.btn_this_week.setFixedSize(64, 32)
        self.btn_this_week.setStyleSheet(secondary_style)
        self.btn_this_week.clicked.connect(self._go_this_week)

        week_bar.addStretch()
        week_bar.addWidget(self.btn_prev_week)
        week_bar.addWidget(self.btn_calendar)
        week_bar.addWidget(self.week_display)
        week_bar.addWidget(self.btn_next_week)
        week_bar.addWidget(self.btn_this_week)
        week_bar.addStretch()

        # 上下分栏
        # 上半部分：统计表
        top_frame = QFrame()
        top_layout = QVBoxLayout(top_frame)
        top_layout.setContentsMargins(0, 0, 0, 0)
        top_layout.setSpacing(8)

        # 标题栏：标题 + 复制按钮
        title_bar = QHBoxLayout()
        title_bar.setSpacing(8)
        self.top_title = QLabel("本周应用使用统计")
        self.top_title.setFixedHeight(32)
        self.top_title.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)
        self.top_title.setStyleSheet(self._section_title_style())
        title_bar.addWidget(self.top_title)
        title_bar.addStretch()

        self.btn_export_stats = QPushButton("复制")
        self.btn_export_stats.setFixedSize(64, 32)
        self.btn_export_stats.setToolTip("复制本周应用使用统计表")
        self.btn_export_stats.setStyleSheet(secondary_style)
        self.btn_export_stats.clicked.connect(self._export_stats_to_clipboard)
        title_bar.addWidget(self.btn_export_stats)

        top_layout.addLayout(title_bar)

        self.stats_table = QTableWidget()
        # 分两栏展示（左5右5），共10列
        self.stats_table.setColumnCount(10)
        self.stats_table.setHorizontalHeaderLabels(
            ["序号", "图标", "应用", "本周时长", "历史总时长"] * 2)
        stats_header = self.stats_table.horizontalHeader()
        stats_header.setSectionResizeMode(QHeaderView.Interactive)
        # 隐藏默认的垂直表头，改用数据列来显示序号
        self.stats_table.verticalHeader().setVisible(False)
        for i, w in enumerate([40, 40, 200, 120, 120, 40, 40, 200, 120, 120]):
            self.stats_table.setColumnWidth(i, w)
        self.stats_table.setAlternatingRowColors(True)
        self.stats_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.stats_table.setSelectionBehavior(QTableWidget.SelectRows)
        # 表头点击事件，用于排序切换
        self.stats_table.horizontalHeader().sectionClicked.connect(self._on_header_clicked)

        # 为图标列设置自定义委托（左右两组各一个图标列）
        self.icon_delegate = IconDelegate(self.stats_table)
        self.stats_table.setItemDelegateForColumn(1, self.icon_delegate)
        self.stats_table.setItemDelegateForColumn(6, self.icon_delegate)

        top_layout.addWidget(self.stats_table)

        # 下半部分：图表
        bottom_frame = QFrame()
        bottom_layout = QVBoxLayout(bottom_frame)
        bottom_layout.setContentsMargins(0, 8, 0, 0)
        bottom_layout.setSpacing(8)

        # 图表类型切换（两个独立按钮，与导航/复制按钮统一）
        chart_bar = QHBoxLayout()
        chart_bar.setSpacing(8)
        self.chart_title = QLabel("每日应用使用时长（Top 10）")
        self.chart_title.setFixedHeight(32)
        self.chart_title.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)
        self.chart_title.setStyleSheet(self._section_title_style())
        chart_bar.addWidget(self.chart_title)

        chart_bar.addStretch()

        self.btn_bar_chart = QPushButton("条形图")
        self.btn_bar_chart.setFixedSize(72, 32)
        self.btn_bar_chart.setCheckable(True)
        self.btn_bar_chart.setChecked(True)
        self.btn_bar_chart.setStyleSheet(secondary_style)
        self.btn_bar_chart.clicked.connect(lambda: self._set_chart_type("bar"))
        chart_bar.addWidget(self.btn_bar_chart)

        self.btn_line_chart = QPushButton("折线图")
        self.btn_line_chart.setFixedSize(72, 32)
        self.btn_line_chart.setCheckable(True)
        self.btn_line_chart.setStyleSheet(secondary_style)
        self.btn_line_chart.clicked.connect(lambda: self._set_chart_type("line"))
        chart_bar.addWidget(self.btn_line_chart)

        bottom_layout.addLayout(chart_bar)

        # matplotlib图表画布（支持悬停提示）
        self.figure = Figure(figsize=(8, 4), dpi=100)
        self.figure.patch.set_facecolor(current.mpl_bg)
        self.canvas = MplCanvas(self.figure, self)
        bottom_layout.addWidget(self.canvas)

        # 组装布局（上下直接排列，无分隔线，靠圆角卡片区分）
        main_layout.addLayout(week_bar)
        main_layout.addWidget(top_frame, 3)
        main_layout.addWidget(bottom_frame, 4)

    # ==================== 主题相关样式辅助 ====================

    def _week_display_style(self):
        """周显示框样式（随当前主题动态取色）"""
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

    def apply_theme(self):
        """主题切换后刷新样式与重绘"""
        secondary_style = get_theme_manager().secondary_btn_style()
        self.btn_prev_week.setStyleSheet(secondary_style)
        self.btn_calendar.setStyleSheet(secondary_style)
        self.btn_next_week.setStyleSheet(secondary_style)
        self.btn_this_week.setStyleSheet(secondary_style)
        self.btn_export_stats.setStyleSheet(secondary_style)
        self.btn_bar_chart.setStyleSheet(secondary_style)
        self.btn_line_chart.setStyleSheet(secondary_style)
        self.week_display.setStyleSheet(self._week_display_style())
        self.top_title.setStyleSheet(self._section_title_style())
        self.chart_title.setStyleSheet(self._section_title_style())
        self.btn_calendar.setIcon(self._create_calendar_icon())
        self.figure.patch.set_facecolor(current.mpl_bg)
        self._recolor_app_names()
        self.stats_table.viewport().update()
        self._draw_chart()

    def _recolor_app_names(self):
        """重新设置应用名列的前景色以匹配当前主题（左右两栏）"""
        color = QColor(current.text_secondary)
        for i in range(self.stats_table.rowCount()):
            for col in (2, 7):
                item = self.stats_table.item(i, col)
                if item:
                    item.setForeground(color)

    def _get_week_start(self, date):
        """获取指定日期所在周的周一日期"""
        # Qt中周一=1，周日=7
        day_of_week = date.dayOfWeek()
        return date.addDays(-(day_of_week - 1))

    def _prev_week(self):
        """切换到上一周"""
        self.week_start = self.week_start.addDays(-7)
        self._update_week_label()
        self._load_data()

    def _next_week(self):
        """切换到下一周"""
        self.week_start = self.week_start.addDays(7)
        self._update_week_label()
        self._load_data()

    def _go_this_week(self):
        """切换到本周"""
        self.week_start = self._get_week_start(QDate.currentDate())
        self._update_week_label()
        self._load_data()

    def reset_to_this_week(self):
        """重新打开窗口时回到本周（公开接口）"""
        self._go_this_week()

    def _update_week_label(self):
        """更新周标签显示"""
        week_end = self.week_start.addDays(6)
        self.week_display.setText(
            f"{self.week_start.toString('yyyy-MM-dd')} ~ {week_end.toString('yyyy-MM-dd')}"
        )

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
        """弹出日历选择器（自定义暗色主题），选择日期后跳转到日视图"""
        calendar = CalendarPopup(
            self, self.week_start, self._on_calendar_date_clicked,
            self._on_calendar_week_clicked)
        # 定位在日历按钮下方
        btn_pos = self.btn_calendar.mapToGlobal(self.btn_calendar.rect().bottomLeft())
        calendar.move(btn_pos)
        calendar.show()

    def _on_calendar_date_clicked(self, date):
        """日历日期点击事件：请求切换到该日期对应的日视图"""
        self.date_selected.emit(date)

    def _on_calendar_week_clicked(self, week_start):
        """日历周数点击事件：显示该周"""
        self.week_selected.emit(week_start)

    def set_date(self, date):
        """切换到指定日期所在的周"""
        self.current_date = QDate(date)
        self.week_start = self._get_week_start(self.current_date)
        self._update_week_label()
        self._load_data()

    def _set_chart_type(self, chart_type):
        """设置图表类型并重绘"""
        self.chart_type = chart_type
        # 更新按钮选中状态
        self.btn_bar_chart.setChecked(chart_type == "bar")
        self.btn_line_chart.setChecked(chart_type == "line")
        self._draw_chart()

    def refresh(self):
        """刷新当前周的数据"""
        self._load_data()

    @staticmethod
    def _strip_exe(name):
        """去掉应用名称中的.exe后缀"""
        if name and name.lower().endswith('.exe'):
            return name[:-4]
        return name

    def _load_data(self):
        """从数据库加载当前周的数据并更新界面"""
        self._update_week_label()

        start_str = self.week_start.toString("yyyy-MM-dd")
        end_str = self.week_start.addDays(6).toString("yyyy-MM-dd")

        # 加载统计表
        summary = self.db.get_week_app_summary(start_str, end_str)

        # 为每个应用计算历史总时长
        for s in summary:
            all_time = self.db.get_all_time_app_duration(s['name'])
            s['all_time_hours'] = all_time / 3600.0 if all_time else 0
            s['week_hours'] = s['total_duration'] / 3600.0 if s['total_duration'] else 0

        # 默认按本周时长降序排列
        summary.sort(key=lambda x: x['week_hours'], reverse=True)

        # 只取前10
        self._all_summary = summary[:10]
        self._sort_order = 'week'  # 当前排序方式
        self._populate_stats_table()

        # 加载图表数据
        self._chart_data = self.db.get_week_daily_usage(start_str, end_str)
        self._draw_chart()

    def _populate_stats_table(self):
        """填充统计表数据（优先排满左栏，再排右栏；少于5个全在左栏）"""
        data = self._all_summary
        n = len(data)
        if n <= 5:
            rows = n  # 不足5个全部排在左栏
        else:
            rows = 5  # 左5右(数量-5)
        self.stats_table.setRowCount(rows)
        self.stats_table.clearContents()
        for i, s in enumerate(data):
            if i < rows:
                row = i
                col_base = 0  # 左栏
            else:
                row = i - rows
                col_base = 5  # 右栏
            # 序号列
            seq_item = QTableWidgetItem(str(i + 1))
            seq_item.setTextAlignment(Qt.AlignCenter)
            self.stats_table.setItem(row, col_base + 0, seq_item)
            # 图标列
            icon_pixmap, _ = get_app_icon_and_color(s['name'], self.db)
            icon_item = QTableWidgetItem()
            icon_item.setData(Qt.UserRole, icon_pixmap)
            icon_item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            self.stats_table.setItem(row, col_base + 1, icon_item)
            # 应用名称（去掉.exe，主题色文字）
            name = self._strip_exe(s['name'])
            name_item = QTableWidgetItem(name)
            name_item.setForeground(QColor(current.text_secondary))
            self.stats_table.setItem(row, col_base + 2, name_item)
            # 本周时长
            self.stats_table.setItem(row, col_base + 3, QTableWidgetItem(f"{s['week_hours']:.2f}h"))
            # 历史总时长
            self.stats_table.setItem(row, col_base + 4, QTableWidgetItem(f"{s['all_time_hours']:.2f}h"))

    def _on_header_clicked(self, logical_index):
        """表头点击事件，切换排序方式"""
        if logical_index in (3, 8):
            # 点击"本周时长"列（左右任一），按本周时长降序
            self._sort_order = 'week'
            self._all_summary.sort(key=lambda x: x['week_hours'], reverse=True)
            self._populate_stats_table()
        elif logical_index in (4, 9):
            # 点击"历史总时长"列（左右任一），按历史总时长降序
            self._sort_order = 'all_time'
            self._all_summary.sort(key=lambda x: x['all_time_hours'], reverse=True)
            self._populate_stats_table()

    def _export_stats_to_clipboard(self):
        """复制本周应用使用统计表到剪贴板"""
        from PyQt5.QtWidgets import QApplication

        if not self._all_summary:
            return

        lines = ["排名\t应用\t本周时长\t历史总时长"]
        for index, s in enumerate(self._all_summary, 1):
            name = self._strip_exe(s['name'])
            lines.append(
                f"{index}\t{name}\t{s['week_hours']:.2f}h\t{s['all_time_hours']:.2f}h")

        # 复制到剪贴板
        clipboard = QApplication.clipboard()
        clipboard.setText("\n".join(lines))

        # 按钮反馈：临时改变文字提示已复制
        self.btn_export_stats.setText("已复制")
        self.btn_export_stats.setEnabled(False)

        def reset_button():
            self.btn_export_stats.setText("复制")
            self.btn_export_stats.setEnabled(True)

        from PyQt5.QtCore import QTimer
        QTimer.singleShot(1500, reset_button)

    def _draw_chart(self):
        """绘制图表，只显示使用时长前10的应用，其余合并为其他"""
        self.figure.clear()
        ax = self.figure.add_subplot(111)
        ax.set_facecolor(current.mpl_bg)

        # 准备数据
        week_days = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
        day_dates = [self.week_start.addDays(i).toString("yyyy-MM-dd") for i in range(7)]

        # 收集所有应用，按总时长排序
        apps = {}
        for record in self._chart_data:
            name = self._strip_exe(record['name'])
            color = record['color']
            if name not in apps:
                apps[name] = {'color': color, 'data': {}}
            apps[name]['data'][record['date']] = record['total_duration']

        if not apps:
            ax.set_title("暂无数据", color=current.mpl_text)
            self.canvas.draw()
            self.canvas.set_day_data({})
            return

        # 计算每个应用本周总时长并排序
        app_totals = []
        for name, info in apps.items():
            total = sum(info['data'].values())
            app_totals.append((name, info['color'], total, info['data']))

        app_totals.sort(key=lambda x: x[2], reverse=True)

        # 取前10个，其余合并为"其他"
        top_apps = app_totals[:10]
        other_apps = app_totals[10:]

        if other_apps:
            other_data = {}
            for _, _, _, data in other_apps:
                for d, dur in data.items():
                    other_data[d] = other_data.get(d, 0) + dur
            top_apps.append(("其他", current.mpl_other_color, sum(t[2] for t in other_apps), other_data))

        # Tooltip 按当天使用时长从长到短排列，并与条形图色块从上到下的顺序一致。
        day_data = {}
        day_series = {}
        for day_idx, date_str in enumerate(day_dates):
            day_items = []
            for name, color, total, data in top_apps:
                duration = data.get(date_str, 0)
                if duration and duration > 0:
                    day_items.append((name, duration / 3600.0, color))
            day_items.sort(key=lambda item: item[1], reverse=True)
            day_data[day_idx] = [(name, hours) for name, hours, _ in day_items]
            day_series[day_idx] = day_items

        # 将悬停数据传给画布
        self.canvas.set_day_data(day_data)

        if self.chart_type == "bar":
            # 每天独立按当天时长升序堆叠：最大应用显示在最上方，与提示一致。
            for day_idx in range(7):
                bottom = 0.0
                for name, hours, color in reversed(day_series[day_idx]):
                    ax.bar(day_idx, hours, bottom=bottom, color=color, width=0.6)
                    bottom += hours
            ax.set_xticks(range(7))
            ax.set_xticklabels(week_days)
            ax.set_xlim(-0.6, 6.6)
            ax.set_ylabel("使用时长（小时）", color=current.mpl_text)

        else:
            # 折线图
            for name, color, _, data in top_apps:
                values = []
                for d in day_dates:
                    duration = data.get(d, 0)
                    values.append(duration / 3600.0 if duration else 0)
                ax.plot(week_days, values, color=color,
                        marker='o', label=name, linewidth=2)

            ax.set_ylabel("使用时长（小时）", color=current.mpl_text)

        # 设置图表样式
        ax.tick_params(colors=current.mpl_tick)
        ax.spines['bottom'].set_color(current.mpl_spine)
        ax.spines['top'].set_color(current.mpl_spine)
        ax.spines['left'].set_color(current.mpl_spine)
        ax.spines['right'].set_color(current.mpl_spine)
        ax.set_title("每日应用使用时长（Top 10）", color=current.mpl_text, fontsize=12)

        self.figure.tight_layout()
        self.canvas.draw()
