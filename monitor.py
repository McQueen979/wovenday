"""
后台监控模块
负责定时追踪当前活动窗口的信息，包括应用名称和窗口标题
通过Windows API获取前台窗口信息，并将数据写入数据库
"""

import threading
import time
import ctypes
from datetime import datetime, timedelta
import pythoncom
import win32gui
import win32process
import psutil

from database import Database
from color_manager import get_color_for_app


class WindowMonitor:
    """窗口监控类，定时追踪活动窗口并记录使用数据"""

    # 监控轮询间隔（秒）
    POLL_INTERVAL = 1
    # 电脑空闲判定阈值（秒），超过此时间无键鼠操作视为空闲
    IDLE_THRESHOLD = 180  # 3分钟

    # 媒体播放类应用列表（空闲时仍继续记录）
    MEDIA_APPS = {
        # 视频播放器
        "vlc.exe", "potplayer.exe", "potplayermini64.exe", "potplayermini.exe",
        "mpc-hc.exe", "mpc-hc64.exe", "kmplayer.exe", "5kplayer.exe",
        "wmplayer.exe", "honeyview.exe", "honeyview64.exe",
        "bilibili.exe", "microsoft.media.player.exe",
        # 音乐播放器
        "cloudmusic.exe", "qqmusic.exe", "kugou.exe", "kuwo.exe",
        "spotify.exe", "foobar2000.exe", "aimp.exe", "musicbee.exe",
        # 直播/会议（长时间观看不操作）
        "zoom.exe", "dingtalk.exe", "wemeet.exe", "lark.exe",
        "teams.exe", "skype.exe",
    }

    # 窗口标题中包含这些关键词时，视为正在播放媒体
    MEDIA_TITLE_KEYWORDS = [
        "播放", "直播", "视频", "影片", "电影", "剧集",
        "watch", "play", "video", "live", "stream",
        "- YouTube", "- Bilibili", "- 哔哩哔哩",
    ]

    def __init__(self, db, min_duration=5):
        """初始化监控器

        Args:
            db: 数据库实例
            min_duration: 最短持续时间（秒），短于此时间的切换记录将被合并
        """
        self.db = db
        self._running = False
        self._thread = None
        self._stop_event = threading.Event()
        self._stop_lock = threading.Lock()
        self.min_duration = min_duration
        # 当前正在追踪的应用信息
        self._current_app_name = None
        self._current_app_id = None
        self._current_title = None
        self._current_usage_id = None
        self._current_title_id = None
        self._current_start_time = None
        # 前一个应用的记录信息（用于短时切换合并）
        self._prev_app_name = None
        self._prev_app_id = None
        self._prev_title = None
        self._prev_usage_id = None
        self._prev_title_id = None
        self._prev_start_time = None
        # 电脑使用状态追踪
        self._computer_usage_id = None
        self._computer_active = False
        # 空闲暂停追踪
        self._idle_paused = False
        # 当前日期（用于跨天检测）
        self._current_date = datetime.now().strftime("%Y-%m-%d")

    def start(self):
        """启动监控线程"""
        with self._stop_lock:
            if self._running:
                return
            self._stop_event.clear()
            self._running = True
            self._thread = threading.Thread(target=self._monitor_loop, daemon=True)
            self._thread.start()

    def stop(self):
        """停止并等待监控线程退出后，再关闭当前记录"""
        with self._stop_lock:
            self._running = False
            self._stop_event.set()
            if self._thread:
                self._thread.join()
                self._thread = None
            self._close_current_records()
            self._close_computer_record()

    def _monitor_loop(self):
        """监控主循环，在独立线程中运行"""
        # 初始化COM（Windows组件对象模型），用于win32gui调用
        pythoncom.CoInitialize()
        try:
            # 初始化电脑使用状态
            self._init_computer_state()
            while self._running and not self._stop_event.is_set():
                try:
                    self._check_day_change()
                    self._check_active_window()
                    self._check_computer_idle()
                    self._update_current_records()
                except Exception as e:
                    print(f"监控出错: {e}")
                self._stop_event.wait(self.POLL_INTERVAL)
        finally:
            pythoncom.CoUninitialize()

    def _update_current_records(self):
        """每轮轮询刷新正在使用的时长，供统计和时间轴实时显示"""
        if self._current_start_time is None:
            return
        duration = max(0, (datetime.now() - self._current_start_time).total_seconds())
        self.db.update_usage_progress(
            self._current_usage_id, self._current_title_id, duration)

    def _close_computer_record(self):
        """结束当前电脑状态记录"""
        if not self._computer_usage_id:
            return
        now = datetime.now()
        start_time = self.db.get_computer_usage_start_time(self._computer_usage_id)
        if start_time:
            try:
                start = datetime.strptime(
                    f"{self._current_date} {start_time}", "%Y-%m-%d %H:%M:%S")
                duration = max(0, (now - start).total_seconds())
            except ValueError:
                duration = 0
        else:
            duration = 0
        self.db.end_computer_usage(
            self._computer_usage_id, now.strftime("%H:%M:%S"), duration)
        self._computer_usage_id = None

    def _init_computer_state(self):
        """初始化电脑使用状态"""
        now = datetime.now()
        date_str = now.strftime("%Y-%m-%d")
        time_str = now.strftime("%H:%M:%S")
        self._computer_active = True
        self._computer_usage_id = self.db.start_computer_usage(date_str, time_str, True)

    def _check_day_change(self):
        """检测日期变化，跨天时拆分所有当前记录"""
        today = datetime.now().strftime("%Y-%m-%d")
        if today != self._current_date:
            # 日期变了，关闭旧记录（会自动拆分到23:59:59）
            self._close_current_records()
            # 关闭电脑使用状态记录
            if self._computer_usage_id:
                now = datetime.now()
                self.db.end_computer_usage(self._computer_usage_id, "23:59:59", 0)
            # 重新开始新一天的记录
            self._current_date = today
            self._idle_paused = False
            # 重新开始电脑使用状态
            now = datetime.now()
            date_str = now.strftime("%Y-%m-%d")
            time_str = now.strftime("%H:%M:%S")
            self._computer_usage_id = self.db.start_computer_usage(date_str, time_str, True)
            self._computer_active = True

    @staticmethod
    def _get_system_idle_seconds():
        """通过Windows API获取系统空闲时间（秒）"""
        class LASTINPUTINFO(ctypes.Structure):
            _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]
        lii = LASTINPUTINFO()
        lii.cbSize = ctypes.sizeof(LASTINPUTINFO)
        if ctypes.windll.user32.GetLastInputInfo(ctypes.byref(lii)):
            millis = ctypes.windll.kernel32.GetTickCount() - lii.dwTime
            return millis / 1000.0
        return 0

    def _is_media_app(self, app_name, title):
        """判断当前应用是否为媒体播放类应用（空闲时仍应记录）"""
        app_lower = app_name.lower()
        # 检查进程名是否在媒体应用列表中
        if app_lower in self.MEDIA_APPS:
            return True
        # 浏览器需要结合标题判断是否在播放视频
        browsers = {"chrome.exe", "firefox.exe", "msedge.exe", "opera.exe",
                     "brave.exe", "vivaldi.exe", "iexplore.exe"}
        if app_lower in browsers:
            title_lower = title.lower()
            for kw in self.MEDIA_TITLE_KEYWORDS:
                if kw.lower() in title_lower:
                    return True
        return False

    def _check_active_window(self):
        """检查当前活动窗口并更新记录"""
        # 获取系统空闲时间
        idle_seconds = self._get_system_idle_seconds()
        is_idle = idle_seconds > self.IDLE_THRESHOLD

        # 获取前台窗口句柄（Windows系统中标识窗口的唯一编号）
        hwnd = win32gui.GetForegroundWindow()
        if not hwnd:
            return

        # 获取窗口标题
        title = win32gui.GetWindowText(hwnd)
        if not title:
            title = "无标题"

        # 获取窗口所属进程的信息
        try:
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            process = psutil.Process(pid)
            app_name = process.name()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            app_name = "未知应用"

        now = datetime.now()
        date_str = now.strftime("%Y-%m-%d")
        time_str = now.strftime("%H:%M:%S")

        # 判断是否为媒体播放应用（空闲时仍继续记录）
        is_media = self._is_media_app(app_name, title)

        if is_idle and not is_media:
            # 空闲且非媒体应用：暂停记录
            if not self._idle_paused:
                self._close_current_records()
                self._idle_paused = True
            return

        # 活跃或媒体应用：恢复记录
        if self._idle_paused:
            self._idle_paused = False
            # 从空闲恢复时，需要重新开始记录当前应用
            # 即使应用没变，也需要重新创建记录（因为空闲期间没有记录）
            self._close_current_records()
            self._start_new_record(app_name, title, date_str, time_str, now)
            return

        # 如果应用或标题发生变化，记录切换
        if app_name != self._current_app_name or title != self._current_title:
            self._handle_app_switch(app_name, title, date_str, time_str, now)

    def _start_new_record(self, app_name, title, date_str, time_str, now):
        """开始新的应用使用记录（不关闭旧记录）"""
        # 尝试获取进程的可执行文件完整路径
        exe_path = None
        try:
            _, pid = win32process.GetWindowThreadProcessId(win32gui.GetForegroundWindow())
            process = psutil.Process(pid)
            exe_path = process.exe()
        except (psutil.NoSuchProcess, psutil.AccessDenied, Exception):
            pass

        # 获取或创建应用记录
        color = get_color_for_app(app_name, self.db, exe_path)
        app_id = self.db.get_or_create_app(app_name, color, exe_path)

        # 开始新的应用使用记录
        self._current_app_name = app_name
        self._current_app_id = app_id
        self._current_title = title
        self._current_start_time = now
        self._current_usage_id = self.db.start_app_usage(app_id, date_str, time_str)
        self._current_title_id = self.db.start_window_title(app_id, title, date_str, time_str)

    def _handle_app_switch(self, app_name, title, date_str, time_str, now):
        """处理应用切换事件，支持短时切换合并"""
        # 检查当前记录是否为短时切换（持续时间 < min_duration）
        if self._current_start_time is not None:
            current_duration = (now - self._current_start_time).total_seconds()
            if current_duration < self.min_duration and self._prev_app_name is not None:
                # 当前记录持续时间太短，且前一个应用存在
                # 检查是否切回了前一个应用
                if app_name == self._prev_app_name and title == self._prev_title:
                    # 切回了前一个应用：删除当前短记录，恢复前一个记录
                    self._delete_current_short_record()
                    self._restore_previous_record(now)
                    return
                else:
                    # 切到了第三个应用：当前短记录也需要合并
                    # 先把当前短记录的时间加到前一个记录上，然后删除当前短记录
                    self._merge_current_to_previous(now)
                    # 然后开始新记录，但保留前一个应用信息以便后续合并
                    self._start_new_record(app_name, title, date_str, time_str, now)
                    return

        # 正常切换：关闭当前记录，保存为前一个记录信息
        self._save_current_as_previous()
        self._close_current_records()
        self._start_new_record(app_name, title, date_str, time_str, now)

    def _save_current_as_previous(self):
        """将当前记录信息保存为前一个记录（用于短时切换合并）"""
        self._prev_app_name = self._current_app_name
        self._prev_app_id = self._current_app_id
        self._prev_title = self._current_title
        self._prev_usage_id = self._current_usage_id
        self._prev_title_id = self._current_title_id
        self._prev_start_time = self._current_start_time

    def _delete_current_short_record(self):
        """删除当前短时记录（从数据库中删除）"""
        if self._current_usage_id:
            self.db.delete_app_usage(self._current_usage_id)
        if self._current_title_id:
            self.db.delete_window_title(self._current_title_id)
        self._current_usage_id = None
        self._current_title_id = None
        self._current_start_time = None

    def _restore_previous_record(self, now):
        """恢复前一个记录，将结束时间延长到当前时间"""
        self._current_app_name = self._prev_app_name
        self._current_app_id = self._prev_app_id
        self._current_title = self._prev_title
        self._current_usage_id = self._prev_usage_id
        self._current_title_id = self._prev_title_id
        self._current_start_time = self._prev_start_time
        # 清空前一个记录信息
        self._prev_app_name = None
        self._prev_app_id = None
        self._prev_title = None
        self._prev_usage_id = None
        self._prev_title_id = None
        self._prev_start_time = None

    def _merge_current_to_previous(self, now):
        """将当前短时记录的时间合并到前一个记录上，并删除当前短记录"""
        # 计算当前短记录的持续时间
        short_duration = (now - self._current_start_time).total_seconds()

        # 更新前一个记录的结束时间和持续时间
        if self._prev_usage_id:
            # 获取前一个记录的原始持续时间
            prev_duration = self.db.get_app_usage_duration(self._prev_usage_id)
            if prev_duration is not None:
                new_duration = prev_duration + short_duration
                time_str = now.strftime("%H:%M:%S")
                self.db.end_app_usage(self._prev_usage_id, time_str, new_duration)

        if self._prev_title_id:
            prev_duration = self.db.get_window_title_duration(self._prev_title_id)
            if prev_duration is not None:
                new_duration = prev_duration + short_duration
                time_str = now.strftime("%H:%M:%S")
                self.db.end_window_title(self._prev_title_id, time_str, new_duration)

        # 删除当前短记录
        self._delete_current_short_record()

    def _close_current_records(self):
        """关闭当前所有未结束的记录，支持跨天拆分"""
        if self._current_start_time is None:
            return

        now = datetime.now()
        start_date = self._current_start_time.strftime("%Y-%m-%d")
        end_date = now.strftime("%Y-%m-%d")

        if start_date == end_date:
            # 同一天，正常关闭
            time_str = now.strftime("%H:%M:%S")
            duration = (now - self._current_start_time).total_seconds()
            if self._current_usage_id:
                self.db.end_app_usage(self._current_usage_id, time_str, duration)
            if self._current_title_id:
                self.db.end_window_title(self._current_title_id, time_str, duration)
        else:
            # 跨天，需要拆分记录
            self._close_cross_day_records(now)

        self._current_usage_id = None
        self._current_title_id = None
        self._current_start_time = None

    def _close_cross_day_records(self, now):
        """关闭跨天的记录，按天拆分为多条记录"""
        start = self._current_start_time
        current = start

        while current.date() < now.date():
            # 计算当天的结束时间（23:59:59）
            day_end = datetime(current.year, current.month, current.day, 23, 59, 59)
            # 当天持续时间
            day_duration = (day_end - current).total_seconds() + 1  # +1秒包含23:59:59

            # 结束当天的记录
            end_time_str = "23:59:59"
            if self._current_usage_id:
                self.db.end_app_usage(self._current_usage_id, end_time_str, day_duration)
            if self._current_title_id:
                self.db.end_window_title(self._current_title_id, end_time_str, day_duration)

            # 下一天从 00:00:00 开始新记录
            next_day = current.date() + timedelta(days=1)
            next_date_str = next_day.strftime("%Y-%m-%d")
            next_start_str = "00:00:00"

            if self._current_app_id:
                self._current_usage_id = self.db.start_app_usage(
                    self._current_app_id, next_date_str, next_start_str)
                self._current_title_id = self.db.start_window_title(
                    self._current_app_id, self._current_title, next_date_str, next_start_str)

            current = datetime(next_day.year, next_day.month, next_day.day, 0, 0, 0)

        # 最后一天（当天）的记录
        if current.date() == now.date():
            time_str = now.strftime("%H:%M:%S")
            duration = (now - current).total_seconds()
            if self._current_usage_id:
                self.db.end_app_usage(self._current_usage_id, time_str, duration)
            if self._current_title_id:
                self.db.end_window_title(self._current_title_id, time_str, duration)

    def _check_computer_idle(self):
        """检查电脑是否空闲，更新电脑使用状态（基于系统键鼠空闲时间）"""
        now = datetime.now()
        date_str = now.strftime("%Y-%m-%d")
        time_str = now.strftime("%H:%M:%S")

        idle_seconds = self._get_system_idle_seconds()
        is_idle = idle_seconds > self.IDLE_THRESHOLD

        # 判断当前前台应用是否为媒体应用
        is_media = False
        if self._current_app_name:
            is_media = self._is_media_app(self._current_app_name, self._current_title or "")

        if self._computer_active and is_idle and not is_media:
            # 从活跃切换到空闲
            if self._computer_usage_id:
                duration = self.IDLE_THRESHOLD
                self.db.end_computer_usage(self._computer_usage_id, time_str, duration)
            self._computer_active = False
            self._computer_usage_id = self.db.start_computer_usage(date_str, time_str, False)
        elif not self._computer_active and (not is_idle or is_media):
            # 从空闲切换到活跃
            if self._computer_usage_id:
                duration = (now - datetime.strptime(
                    self.db.get_computer_usage_start_time(self._computer_usage_id) or time_str,
                    "%H:%M:%S"
                )).total_seconds()
                if duration < 0:
                    duration = 0
                self.db.end_computer_usage(self._computer_usage_id, time_str, duration)
            self._computer_active = True
            self._computer_usage_id = self.db.start_computer_usage(date_str, time_str, True)
