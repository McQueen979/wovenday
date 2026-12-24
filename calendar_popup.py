"""
自定义日历弹窗组件
完全自定义绘制，支持暗色主题、窄格子、简短星期标题
"""

from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton
from PyQt5.QtCore import Qt, QDate
from PyQt5.QtGui import QColor
from theme import current


class CalendarPopup(QWidget):
    """自定义日历弹窗，暗色主题，周一开头，窄格子"""

    def __init__(self, parent, selected_date, on_date_clicked, on_week_clicked=None):
        """
        初始化日历弹窗
        :param parent: 父控件
        :param selected_date: 当前选中日期
        :param on_date_clicked: 日期点击回调函数，参数为QDate
        :param on_week_clicked: 周数点击回调函数，参数为周一日期QDate；为None时周数仅显示
        """
        super().__init__(parent, Qt.Popup)
        self.selected_date = QDate(selected_date)
        self.display_year = self.selected_date.year()
        self.display_month = self.selected_date.month()
        self.on_date_clicked = on_date_clicked
        self.on_week_clicked = on_week_clicked
        self.date_buttons = []
        self._init_ui()
        self._update_display()

    def _init_ui(self):
        """初始化界面布局"""
        self.setStyleSheet(f"background-color: {current.bg_dark}; border: 1px solid {current.border};")

        layout = QVBoxLayout(self)
        layout.setSpacing(2)
        layout.setContentsMargins(6, 6, 6, 6)

        # 月份导航栏
        nav = QHBoxLayout()
        nav.setSpacing(4)

        nav_btn_style = (
            f"QPushButton {{ background-color: {current.bg_control}; color: {current.text_primary}; "
            f"border: 1px solid {current.border}; border-radius: 6px; font-size: 12px; "
            f"font-family: {current.font_family}; }}"
            f"QPushButton:hover {{ background-color: {current.hover_bg}; border: 1px solid {current.text_secondary}; }}"
            f"QPushButton:pressed {{ background-color: {current.pressed_bg}; }}"
        )

        self.btn_prev = QPushButton("<")
        self.btn_prev.setFixedSize(24, 22)
        self.btn_prev.setStyleSheet(nav_btn_style)
        self.btn_prev.clicked.connect(self._prev_month)

        self.month_label = QLabel()
        self.month_label.setAlignment(Qt.AlignCenter)
        self.month_label.setStyleSheet(
            f"color: {current.text_secondary}; font-size: 12px; font-weight: bold; font-family: {current.font_family};"
        )

        self.btn_next = QPushButton(">")
        self.btn_next.setFixedSize(24, 22)
        self.btn_next.setStyleSheet(nav_btn_style)
        self.btn_next.clicked.connect(self._next_month)

        nav.addWidget(self.btn_prev)
        nav.addWidget(self.month_label, 1)
        nav.addWidget(self.btn_next)
        layout.addLayout(nav)

        # 星期标题行（含周数列）
        header = QHBoxLayout()
        header.setSpacing(1)

        # 周数列标题
        wn = QLabel("周")
        wn.setFixedSize(20, 18)
        wn.setAlignment(Qt.AlignCenter)
        wn.setStyleSheet(
            f"color: {current.calendar_week_text}; font-size: 9px; background-color: {current.bg_dark};"
        )
        header.addWidget(wn)

        # 星期标题：一二三四五六日
        for name in ["一", "二", "三", "四", "五", "六", "日"]:
            label = QLabel(name)
            label.setFixedSize(26, 18)
            label.setAlignment(Qt.AlignCenter)
            label.setStyleSheet(
                f"color: {current.text_secondary}; font-size: 10px; background-color: {current.bg_dark};"
            )
            header.addWidget(label)

        layout.addLayout(header)

        # 日期网格容器
        self.grid_container = QVBoxLayout()
        self.grid_container.setSpacing(1)
        layout.addLayout(self.grid_container)

        # 设置固定总大小（7*26 + 20周数列 + 间距 + 边距 ≈ 240）
        self.setFixedSize(240, 200)

    def _update_display(self):
        """更新日历显示内容"""
        # 更新月份标签
        self.month_label.setText(f"{self.display_year}年{self.display_month}月")

        # 清除旧的日期按钮
        for week_layout in self.date_buttons:
            while week_layout.count():
                item = week_layout.takeAt(0)
                if item.widget():
                    item.widget().deleteLater()
            self.grid_container.removeItem(week_layout)
        self.date_buttons.clear()

        # 计算本月第一天是周几（1=周一, 7=周日）
        first_day = QDate(self.display_year, self.display_month, 1)
        first_day_of_week = first_day.dayOfWeek()  # 1=Mon, 7=Sun

        # 回退到本周的周一
        current_date = first_day.addDays(-(first_day_of_week - 1))

        today = QDate.currentDate()

        # 最多6行
        for week in range(6):
            week_layout = QHBoxLayout()
            week_layout.setSpacing(1)

            # 周数列（可点击时以按钮呈现，点击跳转到对应周）
            week_start = QDate(current_date)
            week_num = week_start.weekNumber()
            if self.on_week_clicked is not None:
                wn_btn = QPushButton(str(week_num[0]))
                wn_btn.setFixedSize(20, 20)
                wn_btn.setCursor(Qt.PointingHandCursor)
                wn_btn.setToolTip(
                    f"查看第 {week_num[0]} 周（{week_start.toString('yyyy-MM-dd')} 起）")
                wn_btn.setStyleSheet(
                    f"QPushButton {{ background-color: transparent; color: {current.calendar_week_text}; "
                    f"border: 1px solid transparent; border-radius: 7px; font-size: 9px; padding: 0px; "
                    f"font-family: {current.font_family}; font-weight: normal; }}"
                    f"QPushButton:hover {{ background-color: {current.hover_bg}; color: {current.text_primary}; "
                    f"border: 1px solid {current.accent_strong}; }}"
                    f"QPushButton:pressed {{ background-color: {current.pressed_bg}; }}"
                )
                wn_btn.clicked.connect(
                    lambda checked, d=week_start: self._on_week_clicked(d)
                )
                week_layout.addWidget(wn_btn)
            else:
                wn_label = QLabel(str(week_num[0]))
                wn_label.setFixedSize(20, 20)
                wn_label.setAlignment(Qt.AlignCenter)
                wn_label.setStyleSheet(
                    f"color: {current.calendar_week_text}; font-size: 9px; background-color: {current.bg_dark};"
                )
                week_layout.addWidget(wn_label)

            # 7天
            for day in range(7):
                btn = QPushButton(str(current_date.day()))
                btn.setFixedSize(26, 20)

                is_current_month = current_date.month() == self.display_month
                is_selected = current_date == self.selected_date
                is_today = current_date == today

                base_style = (
                    f"border-radius: 8px; font-size: 10px; padding: 0px; "
                    f"font-family: {current.font_family};"
                )

                if is_selected:
                    style = (
                        f"QPushButton {{ background-color: {current.calendar_selected_bg}; "
                        f"color: {current.calendar_selected_text}; border: none; {base_style} }}"
                    )
                elif is_today and is_current_month:
                    style = (
                        f"QPushButton {{ background-color: {current.calendar_today_bg}; "
                        f"color: {current.calendar_today_text}; border: 1px solid {current.calendar_today_border}; "
                        f"{base_style} }}"
                        f"QPushButton:hover {{ background-color: {current.hover_bg}; }}"
                    )
                elif is_current_month:
                    style = (
                        f"QPushButton {{ background-color: {current.bg_dark}; color: {current.text_primary}; "
                        f"border: none; {base_style} }}"
                        f"QPushButton:hover {{ background-color: {current.hover_bg}; border: 1px solid {current.text_secondary}; }}"
                    )
                else:
                    style = (
                        f"QPushButton {{ background-color: {current.bg_dark}; color: {current.calendar_outside_text}; "
                        f"border: none; {base_style} }}"
                    )

                btn.setStyleSheet(style)

                if is_current_month:
                    btn.clicked.connect(
                        lambda checked, d=QDate(current_date): self._on_date_clicked(d)
                    )

                week_layout.addWidget(btn)
                current_date = current_date.addDays(1)

            self.grid_container.addLayout(week_layout)
            self.date_buttons.append(week_layout)

    def _prev_month(self):
        """切换到上一个月"""
        if self.display_month == 1:
            self.display_month = 12
            self.display_year -= 1
        else:
            self.display_month -= 1
        self._update_display()

    def _next_month(self):
        """切换到下一个月"""
        if self.display_month == 12:
            self.display_month = 1
            self.display_year += 1
        else:
            self.display_month += 1
        self._update_display()

    def _on_date_clicked(self, date):
        """日期点击事件"""
        self.on_date_clicked(date)
        self.close()

    def _on_week_clicked(self, week_start):
        """周数点击事件"""
        self.on_week_clicked(week_start)
        self.close()
