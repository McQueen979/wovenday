"""
WovenDay - 应用使用追踪程序入口
启动后台监控和主界面
"""

import sys
from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QFont, QIcon

from database import Database
from monitor import WindowMonitor
from ui_main import MainWindow, app_icon_path
from settings import Settings
from theme import get_theme_manager


def _collect_missing_app_colors(apps):
    """查找缺失的 exe 路径并提取图标主色（不访问数据库，可在后台线程运行）"""
    import psutil
    from icon_extractor import extract_dominant_color_from_exe, find_exe_path

    running_exe_paths = {}
    try:
        for proc in psutil.process_iter(['name', 'exe']):
            try:
                name = proc.info['name']
                exe = proc.info['exe']
                if name and exe and name not in running_exe_paths:
                    running_exe_paths[name] = exe
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
    except Exception:
        pass

    updates = []
    for app_info in apps:
        exe_path = running_exe_paths.get(app_info['name'])
        if not exe_path:
            exe_path = find_exe_path(app_info['name'])
        if not exe_path:
            continue
        dominant_color = extract_dominant_color_from_exe(exe_path)
        updates.append((
            app_info['name'],
            dominant_color or app_info['color'],
            exe_path,
        ))
    return updates


def _get_apps_missing_exe_path(db):
    return [
        app_info for app_info in db.get_all_apps()
        if not db.get_app_exe_path(app_info['name'])
    ]


def update_existing_app_colors(db):
    """同步补充历史应用的 exe 路径与图标颜色（保留直接调用接口）"""
    missing_apps = _get_apps_missing_exe_path(db)
    for name, color, exe_path in _collect_missing_app_colors(missing_apps):
        db.get_or_create_app(name, color, exe_path)


def schedule_existing_app_colors_backfill(db, window):
    """窗口显示后在后台补充历史应用图标颜色，避免阻塞程序启动"""
    import queue
    import threading
    from PyQt5.QtCore import QTimer

    missing_apps = _get_apps_missing_exe_path(db)
    if not missing_apps:
        return

    result_queue = queue.Queue(maxsize=1)

    def worker():
        try:
            result_queue.put(_collect_missing_app_colors(missing_apps))
        except Exception:
            result_queue.put([])

    threading.Thread(
        target=worker, name="WovenDayColorBackfill", daemon=True).start()

    timer = QTimer(window)
    timer.setInterval(200)

    def apply_results():
        try:
            updates = result_queue.get_nowait()
        except queue.Empty:
            return
        timer.stop()
        try:
            for name, color, exe_path in updates:
                db.get_or_create_app(name, color, exe_path)
        except Exception:
            pass

    timer.timeout.connect(apply_results)
    timer.start()


def main():
    """程序主函数，初始化并启动应用"""
    # 创建Qt应用实例
    app = QApplication(sys.argv)
    app.setApplicationName("WovenDay")
    app.setApplicationDisplayName("WovenDay · 织就光阴")
    app.setWindowIcon(QIcon(app_icon_path()))

    # 初始化数据库
    db = Database()

    # 初始化设置管理器
    settings = Settings()

    # 初始化主题管理器（读取持久化的主题设置，默认粉色）
    theme_manager = get_theme_manager(settings)

    # 设置全局字体为圆润中文字体
    font = QFont("Microsoft YaHei", 10)
    app.setFont(font)

    # 应用当前主题的全球样式表
    app.setStyleSheet(theme_manager.main_window_style())

    # 初始化并启动后台监控（读取最短持续时间设置）
    min_duration = settings.get("min_duration", 5)
    monitor = WindowMonitor(db, min_duration=min_duration)
    monitor.start()

    # 创建并显示主窗口
    window = MainWindow(db, monitor, settings, theme_manager)
    window.show()
    app.processEvents()

    # 历史应用图标颜色在窗口显示后由后台线程补齐，避免阻塞启动
    schedule_existing_app_colors_backfill(db, window)

    # 注册Windows关机/注销信号处理，确保关机前正确关闭所有记录
    import ctypes
    import atexit

    def handle_shutdown():
        """等待监控线程退出后关闭数据库"""
        success, error = window.shutdown()
        if not success:
            print(f"关闭监控或数据库失败: {error}")

    # 注册atexit处理（Python退出时自动调用）
    atexit.register(handle_shutdown)

    # 使用Windows API接收关机/注销通知
    try:
        # 通过Ctrl+C等信号触发清理
        import signal

        def signal_handler(sig, frame):
            handle_shutdown()
            sys.exit(0)

        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
    except (OSError, ValueError):
        pass

    # 运行应用事件循环
    exit_code = app.exec_()

    # 清理资源
    monitor.stop()
    db.close()

    sys.exit(exit_code)


if __name__ == "__main__":
    main()
