"""
WovenDay - 应用使用追踪程序入口
启动后台监控和主界面
"""

import sys
from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QFont

from database import Database
from monitor import WindowMonitor
from ui_main import MainWindow
from settings import Settings
from theme import get_theme_manager


def update_existing_app_colors(db):
    """
    为数据库中尚未提取过图标颜色的应用提取主色调
    已有exe_path的应用说明之前已提取过，跳过以避免重复开销
    同时为缺少exe_path的应用补充路径信息
    """
    import psutil
    from icon_extractor import extract_dominant_color_from_exe, find_exe_path

    # 先收集所有运行中进程的exe路径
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

    apps = db.get_all_apps()
    for app_info in apps:
        exe_path = db.get_app_exe_path(app_info['name'])

        # 如果已有exe_path，说明颜色已提取过，跳过
        if exe_path:
            continue

        # 尝试获取exe_path
        if app_info['name'] in running_exe_paths:
            exe_path = running_exe_paths[app_info['name']]

        if not exe_path:
            exe_path = find_exe_path(app_info['name'])

        # 保存exe_path并提取颜色
        if exe_path:
            dominant_color = extract_dominant_color_from_exe(exe_path)
            if dominant_color:
                db.get_or_create_app(app_info['name'], dominant_color, exe_path)
            else:
                db.get_or_create_app(app_info['name'], app_info['color'], exe_path)


def main():
    """程序主函数，初始化并启动应用"""
    # 创建Qt应用实例
    app = QApplication(sys.argv)
    app.setApplicationName("WovenDay")
    app.setApplicationDisplayName("WovenDay · 织日")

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

    # 更新已有应用的颜色为图标主色调
    update_existing_app_colors(db)

    # 初始化并启动后台监控（读取最短持续时间设置）
    min_duration = settings.get("min_duration", 5)
    monitor = WindowMonitor(db, min_duration=min_duration)
    monitor.start()

    # 创建并显示主窗口
    window = MainWindow(db, monitor, settings, theme_manager)
    window.show()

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
