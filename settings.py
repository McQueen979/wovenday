"""
设置管理模块
负责保存和读取用户界面配置，包括：
- 表格列宽
- 分栏比例
使用JSON文件存储，文件位于程序目录下的 settings.json
"""

import json
import os
import sys


def _get_app_dir():
    """获取应用程序所在目录（兼容PyInstaller打包）"""
    if getattr(sys, 'frozen', False):
        # PyInstaller 打包后，使用 exe 所在目录
        return os.path.dirname(sys.executable)
    else:
        # 开发环境，使用脚本所在目录
        return os.path.dirname(os.path.abspath(__file__))


class Settings:
    """设置管理类，负责持久化用户界面配置"""

    def __init__(self, path=None):
        """初始化设置，指定存储路径"""
        if path is None:
            path = os.path.join(_get_app_dir(), "settings.json")
        self.path = path
        self._data = {}
        self._load()

    def _load(self):
        """从文件加载设置"""
        if os.path.exists(self.path):
            try:
                with open(self.path, 'r', encoding='utf-8') as f:
                    self._data = json.load(f)
            except (json.JSONDecodeError, IOError):
                self._data = {}

    def save(self):
        """将设置保存到文件"""
        try:
            with open(self.path, 'w', encoding='utf-8') as f:
                json.dump(self._data, f, indent=2, ensure_ascii=False)
        except IOError:
            pass

    def get(self, key, default=None):
        """获取设置值"""
        return self._data.get(key, default)

    def set(self, key, value):
        """设置值"""
        self._data[key] = value

    def get_column_widths(self, table_name, defaults):
        """获取表格列宽，如果不存在则返回默认值"""
        widths = self.get(f"{table_name}_col_widths")
        if widths and len(widths) == len(defaults):
            return widths
        return defaults

    def set_column_widths(self, table_name, widths):
        """保存表格列宽"""
        self.set(f"{table_name}_col_widths", widths)

    def get_splitter_sizes(self, splitter_name, defaults):
        """获取分栏比例，如果不存在则返回默认值"""
        sizes = self.get(f"{splitter_name}_sizes")
        if sizes and len(sizes) == len(defaults):
            return sizes
        return defaults

    def set_splitter_sizes(self, splitter_name, sizes):
        """保存分栏比例"""
        self.set(f"{splitter_name}_sizes", sizes)
