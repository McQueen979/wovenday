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
    # 键鼠空闲判定阈值（秒），超过此时间无输入视为空闲，不再记录普通应用
    IDLE_THRESHOLD = 120
    # 两次轮询间隔超过此值视为系统休眠或进程卡顿，避免把休眠时间计入使用时长
    LOOP_GAP_THRESHOLD = 15

    # 媒体播放类应用列表（空闲时若确实在播放音频/视频仍继续记录）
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

    BROWSER_APPS = {
        "chrome.exe", "firefox.exe", "msedge.exe", "opera.exe",
        "brave.exe", "vivaldi.exe", "iexplore.exe",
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
        self._computer_start_time = None
        self._computer_active = False
        # 空闲暂停追踪
        self._idle_paused = False
        # 当前记录是否因空闲期间仍在播放媒体而保持记录
        self._media_idle_kept = False
        # 上一次轮询时间，用于检测系统休眠造成的长时间中断
        self._last_tick = None
        # 音频会话工具类（首次空闲时惰性加载）
        self._audio_utilities = None
        self._audio_import_failed = False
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
            now = datetime.now()
            self._close_current_records(now)
            self._close_computer_record(now)

    def _monitor_loop(self):
        """监控主循环，在独立线程中运行"""
        # 初始化COM（Windows组件对象模型），用于win32gui调用
        pythoncom.CoInitialize()
        try:
            now = datetime.now()
            self._last_tick = now
            self._current_date = now.strftime("%Y-%m-%d")
            self._init_computer_state(now)
            while self._running and not self._stop_event.is_set():
                try:
                    now = datetime.now()
                    if self._last_tick is not None:
                        gap = (now - self._last_tick).total_seconds()
                        if gap > self.LOOP_GAP_THRESHOLD:
                            self._handle_system_gap(self._last_tick, now)
                    self._last_tick = now
                    self._check_day_change(now)
                    self._update_state(now)
                    self._update_current_records(now)
                except Exception as e:
                    print(f"监控出错: {e}")
                self._stop_event.wait(self.POLL_INTERVAL)
        finally:
            pythoncom.CoUninitialize()

    def _update_current_records(self, now=None):
        """每轮轮询刷新正在使用的时长，供统计和时间轴实时显示"""
        if self._current_start_time is None:
            return
        now = now or datetime.now()
        duration = max(0, (now - self._current_start_time).total_seconds())
        self.db.update_usage_progress(
            self._current_usage_id, self._current_title_id, duration)

    def _start_computer_segment(self, start_time, active):
        """开始一段电脑使用状态记录"""
        self._computer_active = active
        self._computer_start_time = start_time
        self._computer_usage_id = self.db.start_computer_usage(
            start_time.strftime("%Y-%m-%d"),
            start_time.strftime("%H:%M:%S"),
            active,
        )

    def _end_computer_segment(self, end_time):
        """在指定时间结束当前电脑状态记录"""
        if not self._computer_usage_id:
            self._computer_start_time = None
            return
        if self._computer_start_time:
            duration = max(0, (end_time - self._computer_start_time).total_seconds())
        else:
            duration = 0
        self.db.end_computer_usage(
            self._computer_usage_id, end_time.strftime("%H:%M:%S"), duration)
        self._computer_usage_id = None
        self._computer_start_time = None

    def _close_computer_record(self, now=None):
        """结束当前电脑状态记录"""
        self._end_computer_segment(now or datetime.now())

    def _set_computer_active(self, active, transition_time):
        """在指定时间切换电脑活跃/空闲状态"""
        if self._computer_usage_id and self._computer_active == active:
            return
        if self._computer_usage_id:
            end_time = transition_time
            if self._computer_start_time and end_time < self._computer_start_time:
                end_time = self._computer_start_time
            self._end_computer_segment(end_time)
            transition_time = end_time
        self._start_computer_segment(transition_time, active)

    def _init_computer_state(self, now=None):
        """初始化电脑使用状态"""
        now = now or datetime.now()
        self._start_computer_segment(now, True)

    def _handle_system_gap(self, last_tick, now):
        """处理系统休眠或长时间卡顿造成的轮询中断，中断时间不计入使用时长"""
        self._close_current_records(last_tick)
        self._reset_current_app_state()
        self._clear_previous_record()
        self._idle_paused = False
        self._media_idle_kept = False
        self._end_computer_segment(last_tick)
        self._current_date = now.strftime("%Y-%m-%d")
        self._start_computer_segment(now, True)

    def _check_day_change(self, now=None):
        """检测日期变化，跨天时拆分所有当前记录"""
        now = now or datetime.now()
        today = now.strftime("%Y-%m-%d")
        if today != self._current_date:
            self._clear_previous_record()
            # 日期变了，关闭旧记录（会自动拆分到23:59:59并补齐当天已记录部分）
            if self._current_start_time is not None:
                self._close_current_records(now)
                self._reset_current_app_state()
            # 关闭电脑使用状态记录，并重新开始新一天的记录
            self._end_computer_segment(now)
            self._current_date = today
            self._idle_paused = False
            self._media_idle_kept = False
            self._start_computer_segment(now, True)

    @staticmethod
    def _get_system_idle_seconds():
        """通过Windows API获取系统空闲时间（秒）"""
        class LASTINPUTINFO(ctypes.Structure):
            _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]

        lii = LASTINPUTINFO()
        lii.cbSize = ctypes.sizeof(LASTINPUTINFO)
        if ctypes.windll.user32.GetLastInputInfo(ctypes.byref(lii)):
            # GetTickCount 为 32 位计数，长时间运行后高位会被解释为负数，需要按无符号处理
            ticks = ctypes.windll.kernel32.GetTickCount() & 0xFFFFFFFF
            millis = (ticks - lii.dwTime) & 0xFFFFFFFF
            return millis / 1000.0
        return 0

    def _get_foreground_info(self):
        """获取前台窗口的应用名、标题和可执行文件路径"""
        hwnd = win32gui.GetForegroundWindow()
        if not hwnd:
            return None

        title = win32gui.GetWindowText(hwnd)
        if not title:
            title = "无标题"

        try:
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            process = psutil.Process(pid)
            app_name = process.name()
            try:
                exe_path = process.exe()
            except (psutil.NoSuchProcess, psutil.AccessDenied, Exception):
                exe_path = None
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            app_name = "未知应用"
            exe_path = None

        return app_name, title, exe_path

    def _load_audio_utilities(self):
        """惰性加载音频会话工具，用于判断是否真的有音频在播放"""
        if self._audio_utilities is not None or self._audio_import_failed:
            return self._audio_utilities
        try:
            from pycaw.pycaw import AudioUtilities
            self._audio_utilities = AudioUtilities
        except Exception:
            self._audio_import_failed = True
        return self._audio_utilities

    def _get_active_audio_apps(self):
        """获取当前有活动音频会话的进程名映射；无法检测时返回None"""
        utilities = self._load_audio_utilities()
        if utilities is None:
            return None
        active = {}
        try:
            sessions = utilities.GetAllSessions()
        except Exception:
            return None
        for session in sessions:
            try:
                # AudioSessionStateActive == 1
                if session.State != 1:
                    continue
                process = session.Process
                if process is None:
                    continue
                name = process.name().lower()
                if name in active:
                    continue
                try:
                    exe_path = process.exe()
                except Exception:
                    exe_path = None
                active[name] = (process.pid, exe_path)
            except Exception:
                continue
        return active

    def _is_media_capable(self, app_name):
        """判断应用是否属于允许空闲时按播放状态继续记录的媒体/浏览器应用"""
        app_lower = app_name.lower()
        return app_lower in self.MEDIA_APPS or app_lower in self.BROWSER_APPS

    def _is_media_app(self, app_name, title):
        """无法读取音频会话时的回退判断"""
        app_lower = app_name.lower()
        if app_lower in self.MEDIA_APPS:
            return True
        if app_lower in self.BROWSER_APPS:
            title_lower = title.lower()
            for kw in self.MEDIA_TITLE_KEYWORDS:
                if kw.lower() in title_lower:
                    return True
        return False

    def _find_window_title(self, pid=None, process_name=None):
        """按进程ID或进程名查找可见窗口标题"""
        found_by_pid = []
        fallback = None
        target_name = process_name.lower() if process_name else None

        def callback(hwnd, _):
            nonlocal fallback
            try:
                if not win32gui.IsWindowVisible(hwnd):
                    return True
                title = win32gui.GetWindowText(hwnd)
                if not title:
                    return True
                _, window_pid = win32process.GetWindowThreadProcessId(hwnd)
                if pid is not None and window_pid == pid:
                    found_by_pid.append(title)
                    return True
                if fallback is None and target_name:
                    try:
                        if psutil.Process(window_pid).name().lower() == target_name:
                            fallback = title
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        pass
            except Exception:
                pass
            return True

        try:
            win32gui.EnumWindows(callback, None)
        except Exception:
            pass
        if found_by_pid:
            return found_by_pid[0]
        return fallback

    def _get_idle_media_target(self, foreground_app, foreground_title, foreground_exe):
        """空闲时判断是否有媒体正在播放，返回应继续记录的应用信息"""
        active_audio = self._get_active_audio_apps()
        if active_audio is None:
            if self._is_media_app(foreground_app, foreground_title):
                return foreground_app, foreground_title, foreground_exe
            return None

        foreground_lower = foreground_app.lower()
        if foreground_lower in active_audio and self._is_media_capable(foreground_app):
            return foreground_app, foreground_title, foreground_exe

        candidates = [name for name in active_audio if self._is_media_capable(name)]
        if not candidates:
            return None
        # 桌面媒体播放器优先于浏览器，保证结果稳定
        candidates.sort(key=lambda name: (0 if name in self.MEDIA_APPS else 1, name))
        target_name = candidates[0]
        pid, exe_path = active_audio[target_name]
        title = self._find_window_title(pid, target_name) or target_name
        return target_name, title, exe_path

    def _update_state(self, now):
        """根据键鼠空闲状态和媒体播放情况更新当前记录"""
        idle_seconds = max(0.0, self._get_system_idle_seconds())
        last_input = now - timedelta(seconds=idle_seconds)
        is_idle = idle_seconds > self.IDLE_THRESHOLD
        foreground = self._get_foreground_info()

        if foreground is None:
            self._enter_idle(now, last_input, media_kept=self._media_idle_kept)
            return

        app_name, title, exe_path = foreground

        if not is_idle:
            self._media_idle_kept = False
            self._set_computer_active(True, now)
            if self._idle_paused:
                self._idle_paused = False
                self._clear_previous_record()
                self._start_new_record(app_name, title, now, exe_path)
                return
            if self._current_start_time is None:
                self._clear_previous_record()
                self._start_new_record(app_name, title, now, exe_path)
            elif app_name != self._current_app_name or title != self._current_title:
                self._handle_app_switch(app_name, title, now, exe_path)
            return

        media_target = self._get_idle_media_target(app_name, title, exe_path)
        if media_target is not None:
            media_app, media_title, media_exe = media_target
            self._set_computer_active(True, now)
            if self._idle_paused:
                self._idle_paused = False
                self._clear_previous_record()
                self._start_new_record(media_app, media_title, now, media_exe)
            elif self._current_start_time is None:
                self._clear_previous_record()
                self._start_new_record(media_app, media_title, now, media_exe)
            elif (media_app != self._current_app_name
                  or media_title != self._current_title):
                self._clear_previous_record()
                self._close_current_records(now)
                self._reset_current_app_state()
                self._start_new_record(media_app, media_title, now, media_exe)
            self._media_idle_kept = True
            return

        self._enter_idle(now, last_input, media_kept=self._media_idle_kept)

    def _enter_idle(self, now, last_input, media_kept):
        """进入空闲暂停状态，回滚掉未产生有效操作的这段时间"""
        if self._idle_paused:
            self._set_computer_active(False, now)
            return
        # 媒体刚停止时按当前时间截断；普通空闲则回滚到最后一次键鼠输入时刻
        cut_time = now if media_kept else min(last_input, now)
        if self._current_start_time is not None:
            if cut_time <= self._current_start_time:
                self._discard_current_records()
            else:
                self._close_current_records(cut_time)
        self._reset_current_app_state()
        self._clear_previous_record()
        self._idle_paused = True
        self._media_idle_kept = False
        self._set_computer_active(False, cut_time)

    def _reset_current_app_state(self):
        """清空当前应用记录的内存状态"""
        self._current_app_name = None
        self._current_app_id = None
        self._current_title = None
        self._current_usage_id = None
        self._current_title_id = None
        self._current_start_time = None

    def _clear_previous_record(self):
        """清空前一个应用记录信息，避免跨空闲或跨天时错误合并"""
        self._prev_app_name = None
        self._prev_app_id = None
        self._prev_title = None
        self._prev_usage_id = None
        self._prev_title_id = None
        self._prev_start_time = None

    def _discard_current_records(self):
        """删除当前记录（该记录完全位于空闲时间段内或时长为0）"""
        if self._current_usage_id:
            self.db.delete_app_usage(self._current_usage_id)
        if self._current_title_id:
            self.db.delete_window_title(self._current_title_id)
        self._reset_current_app_state()

    def _start_new_record(self, app_name, title, now, exe_path=None):
        """开始新的应用使用记录（不关闭旧记录）"""
        date_str = now.strftime("%Y-%m-%d")
        time_str = now.strftime("%H:%M:%S")

        if exe_path is None:
            try:
                hwnd = win32gui.GetForegroundWindow()
                _, pid = win32process.GetWindowThreadProcessId(hwnd)
                exe_path = psutil.Process(pid).exe()
            except (psutil.NoSuchProcess, psutil.AccessDenied, Exception):
                exe_path = None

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

    def _handle_app_switch(self, app_name, title, now, exe_path=None):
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
                    self._start_new_record(app_name, title, now, exe_path)
                    return

        # 正常切换：关闭当前记录，保存为前一个记录信息
        self._save_current_as_previous()
        self._close_current_records(now)
        self._start_new_record(app_name, title, now, exe_path)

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
        self._clear_previous_record()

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

    def _close_current_records(self, end_time=None):
        """关闭当前所有未结束的记录，支持跨天拆分为指定结束时间"""
        if self._current_start_time is None:
            return

        end_time = end_time or datetime.now()
        if end_time <= self._current_start_time:
            self._discard_current_records()
            return

        start_date = self._current_start_time.strftime("%Y-%m-%d")
        end_date = end_time.strftime("%Y-%m-%d")

        if start_date == end_date:
            # 同一天，正常关闭
            time_str = end_time.strftime("%H:%M:%S")
            duration = (end_time - self._current_start_time).total_seconds()
            if self._current_usage_id:
                self.db.end_app_usage(self._current_usage_id, time_str, duration)
            if self._current_title_id:
                self.db.end_window_title(self._current_title_id, time_str, duration)
        else:
            # 跨天，需要拆分记录
            self._close_cross_day_records(end_time)

        self._current_usage_id = None
        self._current_title_id = None
        self._current_start_time = None

    def _close_cross_day_records(self, end_time):
        """关闭跨天的记录，按天拆分为多条记录"""
        start = self._current_start_time
        current = start

        while current.date() < end_time.date():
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
        if current.date() == end_time.date():
            time_str = end_time.strftime("%H:%M:%S")
            duration = (end_time - current).total_seconds()
            if self._current_usage_id:
                self.db.end_app_usage(self._current_usage_id, time_str, duration)
            if self._current_title_id:
                self.db.end_window_title(self._current_title_id, time_str, duration)
