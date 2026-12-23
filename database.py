"""
数据库操作模块
负责SQLite数据库的创建、连接和所有数据操作
包括：应用记录表、窗口标题记录表、电脑使用状态表
"""

import sqlite3
import os
import sys
from datetime import datetime, timedelta


def _get_app_dir():
    """获取应用程序所在目录（兼容PyInstaller打包）"""
    if getattr(sys, 'frozen', False):
        # PyInstaller 打包后，使用 exe 所在目录
        return os.path.dirname(sys.executable)
    else:
        # 开发环境，使用脚本所在目录
        return os.path.dirname(os.path.abspath(__file__))


class Database:
    """数据库管理类，封装所有数据库操作"""

    def __init__(self, db_path=None):
        """初始化数据库连接，如果数据库不存在则创建"""
        if db_path is None:
            # 默认将数据库文件放在程序所在目录下
            db_path = os.path.join(_get_app_dir(), "usage_data.db")

        self.db_path = db_path
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._create_tables()

    def _create_tables(self):
        """创建数据库表结构"""
        cursor = self.conn.cursor()

        # 应用信息表：记录每个应用的名称、分配的颜色和可执行文件路径
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS apps (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE NOT NULL,
                color TEXT NOT NULL,
                exe_path TEXT
            )
        """)

        # 应用使用记录表：记录每次使用应用的开始和结束时间
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS app_usage (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                app_id INTEGER NOT NULL,
                date TEXT NOT NULL,
                start_time TEXT NOT NULL,
                end_time TEXT,
                duration REAL,
                FOREIGN KEY (app_id) REFERENCES apps(id)
            )
        """)

        # 窗口标题记录表：记录每个窗口的标题和使用时间
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS window_titles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                app_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                date TEXT NOT NULL,
                start_time TEXT NOT NULL,
                end_time TEXT,
                duration REAL,
                FOREIGN KEY (app_id) REFERENCES apps(id)
            )
        """)

        # 电脑使用状态表：记录电脑是否在使用
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS computer_usage (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                start_time TEXT NOT NULL,
                end_time TEXT,
                is_active INTEGER NOT NULL,
                duration REAL
            )
        """)

        self.conn.commit()

        # 数据库迁移：为旧版数据库添加exe_path列
        self._migrate_add_exe_path()

    def _migrate_add_exe_path(self):
        """数据库迁移：为旧版apps表添加exe_path列"""
        cursor = self.conn.cursor()
        # 检查exe_path列是否已存在
        cursor.execute("PRAGMA table_info(apps)")
        columns = [col[1] for col in cursor.fetchall()]
        if 'exe_path' not in columns:
            cursor.execute("ALTER TABLE apps ADD COLUMN exe_path TEXT")
            self.conn.commit()

    def get_or_create_app(self, app_name, color, exe_path=None):
        """获取或创建应用记录，返回应用ID"""
        cursor = self.conn.cursor()
        cursor.execute("SELECT id FROM apps WHERE name = ?", (app_name,))
        row = cursor.fetchone()
        if row:
            # 如果提供了exe_path且数据库中没有，则更新
            if exe_path:
                cursor.execute("UPDATE apps SET exe_path = ? WHERE name = ? AND (exe_path IS NULL OR exe_path = '')",
                               (exe_path, app_name))
                self.conn.commit()
            return row[0]
        cursor.execute("INSERT INTO apps (name, color, exe_path) VALUES (?, ?, ?)", (app_name, color, exe_path))
        self.conn.commit()
        return cursor.lastrowid

    def update_app_color(self, app_name, color):
        """更新应用的颜色"""
        cursor = self.conn.cursor()
        cursor.execute("UPDATE apps SET color = ? WHERE name = ?", (color, app_name))
        self.conn.commit()

    def get_app_color(self, app_name):
        """获取应用的颜色，如果不存在返回None"""
        cursor = self.conn.cursor()
        cursor.execute("SELECT color FROM apps WHERE name = ?", (app_name,))
        row = cursor.fetchone()
        return row[0] if row else None

    def get_all_apps(self):
        """获取所有已注册的应用信息"""
        cursor = self.conn.cursor()
        cursor.execute("SELECT id, name, color FROM apps ORDER BY id")
        return [dict(row) for row in cursor.fetchall()]

    def update_app_color_by_id(self, app_id, color):
        """根据应用ID更新颜色"""
        cursor = self.conn.cursor()
        cursor.execute("UPDATE apps SET color = ? WHERE id = ?", (color, app_id))
        self.conn.commit()

    def get_app_exe_path(self, app_name):
        """获取应用的可执行文件路径"""
        cursor = self.conn.cursor()
        cursor.execute("SELECT exe_path FROM apps WHERE name = ?", (app_name,))
        row = cursor.fetchone()
        return row[0] if row else None

    def start_app_usage(self, app_id, date_str, start_time):
        """记录应用开始使用，返回记录ID"""
        cursor = self.conn.cursor()
        cursor.execute(
            "INSERT INTO app_usage (app_id, date, start_time) VALUES (?, ?, ?)",
            (app_id, date_str, start_time)
        )
        self.conn.commit()
        return cursor.lastrowid

    def end_app_usage(self, record_id, end_time, duration):
        """记录应用结束使用"""
        cursor = self.conn.cursor()
        cursor.execute(
            "UPDATE app_usage SET end_time = ?, duration = ? WHERE id = ?",
            (end_time, duration, record_id)
        )
        self.conn.commit()

    def update_usage_progress(self, app_usage_id, title_usage_id, duration):
        """更新仍在进行中的应用和窗口标题时长，不关闭记录"""
        cursor = self.conn.cursor()
        if app_usage_id:
            cursor.execute(
                "UPDATE app_usage SET duration = ? WHERE id = ? AND end_time IS NULL",
                (duration, app_usage_id)
            )
        if title_usage_id:
            cursor.execute(
                "UPDATE window_titles SET duration = ? WHERE id = ? AND end_time IS NULL",
                (duration, title_usage_id)
            )
        self.conn.commit()

    def delete_app_usage(self, record_id):
        """删除应用使用记录（用于短时切换合并）"""
        cursor = self.conn.cursor()
        cursor.execute("DELETE FROM app_usage WHERE id = ?", (record_id,))
        self.conn.commit()

    def get_app_usage_duration(self, record_id):
        """获取应用使用记录的持续时间"""
        cursor = self.conn.cursor()
        cursor.execute("SELECT duration FROM app_usage WHERE id = ?", (record_id,))
        row = cursor.fetchone()
        return row[0] if row else None

    def get_open_usage_record(self, app_id, date_str):
        """获取某个应用当天未结束的使用记录"""
        cursor = self.conn.cursor()
        cursor.execute(
            "SELECT id, start_time FROM app_usage WHERE app_id = ? AND date = ? AND end_time IS NULL",
            (app_id, date_str)
        )
        return cursor.fetchone()

    def start_window_title(self, app_id, title, date_str, start_time):
        """记录窗口标题开始使用，返回记录ID"""
        cursor = self.conn.cursor()
        cursor.execute(
            "INSERT INTO window_titles (app_id, title, date, start_time) VALUES (?, ?, ?, ?)",
            (app_id, title, date_str, start_time)
        )
        self.conn.commit()
        return cursor.lastrowid

    def end_window_title(self, record_id, end_time, duration):
        """记录窗口标题结束使用"""
        cursor = self.conn.cursor()
        cursor.execute(
            "UPDATE window_titles SET end_time = ?, duration = ? WHERE id = ?",
            (end_time, duration, record_id)
        )
        self.conn.commit()

    def delete_window_title(self, record_id):
        """删除窗口标题记录（用于短时切换合并）"""
        cursor = self.conn.cursor()
        cursor.execute("DELETE FROM window_titles WHERE id = ?", (record_id,))
        self.conn.commit()

    def get_window_title_duration(self, record_id):
        """获取窗口标题记录的持续时间"""
        cursor = self.conn.cursor()
        cursor.execute("SELECT duration FROM window_titles WHERE id = ?", (record_id,))
        row = cursor.fetchone()
        return row[0] if row else None

    def get_open_title_record(self, app_id, title, date_str):
        """获取某个窗口标题当天未结束的记录"""
        cursor = self.conn.cursor()
        cursor.execute(
            "SELECT id, start_time FROM window_titles WHERE app_id = ? AND title = ? AND date = ? AND end_time IS NULL",
            (app_id, title, date_str)
        )
        return cursor.fetchone()

    def start_computer_usage(self, date_str, start_time, is_active):
        """记录电脑使用状态开始，返回记录ID"""
        cursor = self.conn.cursor()
        cursor.execute(
            "INSERT INTO computer_usage (date, start_time, is_active) VALUES (?, ?, ?)",
            (date_str, start_time, int(is_active))
        )
        self.conn.commit()
        return cursor.lastrowid

    def end_computer_usage(self, record_id, end_time, duration):
        """记录电脑使用状态结束"""
        cursor = self.conn.cursor()
        cursor.execute(
            "UPDATE computer_usage SET end_time = ?, duration = ? WHERE id = ?",
            (end_time, duration, record_id)
        )
        self.conn.commit()

    def get_computer_usage_start_time(self, record_id):
        """获取电脑使用状态记录的开始时间"""
        cursor = self.conn.cursor()
        cursor.execute(
            "SELECT start_time FROM computer_usage WHERE id = ?",
            (record_id,)
        )
        row = cursor.fetchone()
        return row[0] if row else None

    def get_open_computer_record(self, date_str):
        """获取当天未结束的电脑使用状态记录"""
        cursor = self.conn.cursor()
        cursor.execute(
            "SELECT id, start_time, is_active FROM computer_usage WHERE date = ? AND end_time IS NULL",
            (date_str,)
        )
        return cursor.fetchone()

    def get_day_app_usage(self, date_str):
        """获取某天所有应用的使用记录"""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT au.id, au.app_id, a.name, a.color, au.start_time, au.end_time, au.duration
            FROM app_usage au
            JOIN apps a ON au.app_id = a.id
            WHERE au.date = ?
            ORDER BY au.start_time
        """, (date_str,))
        return [dict(row) for row in cursor.fetchall()]

    def get_day_window_titles(self, date_str):
        """获取某天所有窗口标题的使用记录，合并连续的相同应用+标题记录"""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT wt.id, wt.app_id, a.name, a.color, wt.title, wt.start_time, wt.end_time, wt.duration
            FROM window_titles wt
            JOIN apps a ON wt.app_id = a.id
            WHERE wt.date = ?
            ORDER BY wt.start_time
        """, (date_str,))
        rows = [dict(row) for row in cursor.fetchall()]

        # 合并连续的相同应用+标题记录
        merged = []
        for row in rows:
            if (merged and merged[-1]['name'] == row['name']
                    and merged[-1]['title'] == row['title']):
                # 同一应用同一标题的连续记录，合并时长
                prev = merged[-1]
                prev['duration'] = (prev['duration'] or 0) + (row['duration'] or 0)
                # 更新结束时间为较晚的那个
                prev['end_time'] = row['end_time']
            else:
                merged.append(row)
        return merged

    def get_range_window_titles(self, start_date, end_date):
        """获取日期范围内的窗口标题记录"""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT wt.id, wt.app_id, a.name, a.color, wt.title, wt.date,
                   wt.start_time, wt.end_time, wt.duration
            FROM window_titles wt
            JOIN apps a ON wt.app_id = a.id
            WHERE wt.date >= ? AND wt.date <= ?
            ORDER BY wt.date, wt.start_time
        """, (start_date, end_date))
        return [dict(row) for row in cursor.fetchall()]

    def get_day_computer_usage(self, date_str):
        """获取某天电脑使用状态记录"""
        cursor = self.conn.cursor()
        cursor.execute(
            "SELECT id, start_time, end_time, is_active, duration FROM computer_usage WHERE date = ? ORDER BY start_time",
            (date_str,)
        )
        return [dict(row) for row in cursor.fetchall()]

    def get_day_app_summary(self, date_str):
        """获取某天各应用的使用时长汇总"""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT a.name, a.color, SUM(au.duration) as total_duration
            FROM app_usage au
            JOIN apps a ON au.app_id = a.id
            WHERE au.date = ? AND au.duration IS NOT NULL
            GROUP BY au.app_id
            ORDER BY total_duration DESC
        """, (date_str,))
        return [dict(row) for row in cursor.fetchall()]

    def get_week_app_summary(self, start_date, end_date):
        """获取某周各应用的使用时长汇总"""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT a.name, a.color, SUM(au.duration) as total_duration
            FROM app_usage au
            JOIN apps a ON au.app_id = a.id
            WHERE au.date >= ? AND au.date <= ? AND au.duration IS NOT NULL
            GROUP BY au.app_id
            ORDER BY total_duration DESC
        """, (start_date, end_date))
        return [dict(row) for row in cursor.fetchall()]

    def get_all_time_app_duration(self, app_name):
        """获取某个应用有史以来的总使用时长"""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT COALESCE(SUM(au.duration), 0) as total
            FROM app_usage au
            JOIN apps a ON au.app_id = a.id
            WHERE a.name = ? AND au.duration IS NOT NULL
        """, (app_name,))
        row = cursor.fetchone()
        return row[0] if row else 0

    def get_week_daily_usage(self, start_date, end_date):
        """获取某周每天各应用的使用时长"""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT au.date, a.name, a.color, SUM(au.duration) as total_duration
            FROM app_usage au
            JOIN apps a ON au.app_id = a.id
            WHERE au.date >= ? AND au.date <= ? AND au.duration IS NOT NULL
            GROUP BY au.date, au.app_id
            ORDER BY au.date, total_duration DESC
        """, (start_date, end_date))
        return [dict(row) for row in cursor.fetchall()]

    def close(self):
        """关闭数据库连接"""
        if self.conn:
            self.conn.close()
