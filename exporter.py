"""
数据导出模块
支持导出为 CSV、Excel、JSON、SQLite 数据库副本
"""

import csv
import json
import os
import sqlite3
from datetime import datetime


class DataExporter:
    """数据导出器，负责将数据库中的数据导出为多种格式"""

    def __init__(self, db):
        self.db = db

    def export_csv(self, file_path, date_str=None, week_start=None, week_end=None,
                   date_start=None, date_end=None):
        """
        导出数据为CSV格式
        CSV（逗号分隔值）：纯文本表格格式，可用Excel等软件打开
        """
        with open(file_path, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)

            if date_str:
                # 日视图导出
                writer.writerow([f"日期: {date_str}"])
                writer.writerow([])

                # 应用使用统计
                writer.writerow(["=== 应用使用统计 ==="])
                writer.writerow(["应用", "使用时长(秒)", "使用时长(格式化)"])
                summary = self.db.get_day_app_summary(date_str)
                for s in summary:
                    name = s['name'].replace('.exe', '') if s['name'] else ''
                    writer.writerow([name, s['total_duration'],
                                     self._format_duration(s['total_duration'])])

                writer.writerow([])

                # 文档使用详情
                writer.writerow(["=== 文档使用详情 ==="])
                writer.writerow(["应用", "文档标题", "开始时间", "结束时间", "持续时间"])
                titles = self.db.get_day_window_titles(date_str)
                for t in titles:
                    name = t['name'].replace('.exe', '') if t['name'] else ''
                    writer.writerow([name, t['title'], t['start_time'],
                                     t['end_time'] or "使用中",
                                     self._format_duration(t['duration'])])

            elif week_start and week_end:
                # 周视图导出
                writer.writerow([f"周范围: {week_start} ~ {week_end}"])
                writer.writerow([])

                # 应用使用统计
                writer.writerow(["=== 本周应用使用统计 ==="])
                writer.writerow(["应用", "本周时长(秒)", "本周时长(格式化)", "历史总时长(小时)"])
                summary = self.db.get_week_app_summary(week_start, week_end)
                for s in summary:
                    name = s['name'].replace('.exe', '') if s['name'] else ''
                    all_time = self.db.get_all_time_app_duration(s['name'])
                    all_hours = all_time / 3600.0 if all_time else 0
                    writer.writerow([name, s['total_duration'],
                                     self._format_duration(s['total_duration']),
                                     f"{all_hours:.2f}"])

                writer.writerow([])

                # 每日使用详情
                writer.writerow(["=== 每日应用使用详情 ==="])
                writer.writerow(["日期", "应用", "使用时长(秒)", "使用时长(格式化)"])
                daily = self.db.get_week_daily_usage(week_start, week_end)
                for record in daily:
                    name = record['name'].replace('.exe', '') if record['name'] else ''
                    writer.writerow([record['date'], name,
                                     record['total_duration'],
                                     self._format_duration(record['total_duration'])])

            elif date_start and date_end:
                writer.writerow([f"日期范围: {date_start} ~ {date_end}"])
                writer.writerow([])
                writer.writerow(["=== 应用使用统计 ==="])
                writer.writerow(["应用", "使用时长(秒)", "使用时长(格式化)"])
                summary = self.db.get_week_app_summary(date_start, date_end)
                for record in summary:
                    name = record['name'].replace('.exe', '') if record['name'] else ''
                    writer.writerow([name, record['total_duration'],
                                     self._format_duration(record['total_duration'])])

                writer.writerow([])
                writer.writerow(["=== 每日应用使用详情 ==="])
                writer.writerow(["日期", "应用", "使用时长(秒)", "使用时长(格式化)"])
                for record in self.db.get_week_daily_usage(date_start, date_end):
                    name = record['name'].replace('.exe', '') if record['name'] else ''
                    writer.writerow([record['date'], name, record['total_duration'],
                                     self._format_duration(record['total_duration'])])

                writer.writerow([])
                writer.writerow(["=== 文档使用详情 ==="])
                writer.writerow(["日期", "应用", "文档标题", "开始时间", "结束时间", "持续时间"])
                for record in self.db.get_range_window_titles(date_start, date_end):
                    name = record['name'].replace('.exe', '') if record['name'] else ''
                    writer.writerow([record['date'], name, record['title'],
                                     record['start_time'], record['end_time'] or "使用中",
                                     self._format_duration(record['duration'])])

    def export_excel(self, file_path, date_str=None, week_start=None, week_end=None,
                     date_start=None, date_end=None):
        """
        导出数据为Excel格式
        需要openpyxl库支持
        """
        try:
            from openpyxl import Workbook
            from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
        except ImportError:
            raise ImportError("导出Excel需要安装openpyxl库，请运行: pip install openpyxl")

        wb = Workbook()
        header_font = Font(bold=True, size=11, color="FFFFFF")
        header_fill = PatternFill(start_color="4A6FA5", end_color="4A6FA5", fill_type="solid")

        if date_str:
            # 日视图导出
            ws = wb.active
            ws.title = f"日视图_{date_str}"

            # 标题样式
            title_font = Font(bold=True, size=14, color="FFFFFF")

            thin_border = Border(
                left=Side(style='thin', color='CCCCCC'),
                right=Side(style='thin', color='CCCCCC'),
                top=Side(style='thin', color='CCCCCC'),
                bottom=Side(style='thin', color='CCCCCC')
            )

            # 应用使用统计
            ws.append([f"日期: {date_str}"])
            ws.merge_cells('A1:D1')
            ws['A1'].font = title_font
            ws.append([])
            ws.append(["应用使用统计"])
            ws.merge_cells('A3:C3')
            ws['A3'].font = Font(bold=True, size=12)
            ws.append(["应用", "使用时长", "占比"])

            summary = self.db.get_day_app_summary(date_str)
            total = sum(s['total_duration'] for s in summary) if summary else 1
            for s in summary:
                name = s['name'].replace('.exe', '') if s['name'] else ''
                pct = f"{s['total_duration'] / total * 100:.1f}%" if total else "0%"
                ws.append([name, self._format_duration(s['total_duration']), pct])

            ws.append([])

            # 文档使用详情
            ws.append(["文档使用详情"])
            ws.merge_cells(start_row=ws.max_row, start_column=1,
                           end_row=ws.max_row, end_column=5)
            ws.cell(row=ws.max_row, column=1).font = Font(bold=True, size=12)
            ws.append(["应用", "文档标题", "开始时间", "结束时间", "持续时间"])

            titles = self.db.get_day_window_titles(date_str)
            for t in titles:
                name = t['name'].replace('.exe', '') if t['name'] else ''
                ws.append([name, t['title'], t['start_time'],
                           t['end_time'] or "使用中",
                           self._format_duration(t['duration'])])

            # 设置表头样式
            for row in ws.iter_rows(min_row=4, max_row=4, min_col=1, max_col=3):
                for cell in row:
                    cell.font = header_font
                    cell.fill = header_fill
                    cell.border = thin_border

            header_row = ws.max_row - len(titles)
            for row in ws.iter_rows(min_row=header_row, max_row=header_row, min_col=1, max_col=5):
                for cell in row:
                    cell.font = header_font
                    cell.fill = header_fill
                    cell.border = thin_border

            # 自动调整列宽
            from openpyxl.utils import get_column_letter
            for col_idx in range(1, ws.max_column + 1):
                max_length = 0
                for row_idx in range(1, ws.max_row + 1):
                    cell = ws.cell(row=row_idx, column=col_idx)
                    if cell.value:
                        max_length = max(max_length, len(str(cell.value)))
                ws.column_dimensions[get_column_letter(col_idx)].width = min(max_length + 4, 50)

        elif week_start and week_end:
            # 周视图导出 - 多个Sheet
            # Sheet1: 本周应用使用统计
            ws1 = wb.active
            ws1.title = "本周应用使用统计"

            header_font = Font(bold=True, size=11, color="FFFFFF")
            header_fill = PatternFill(start_color="4A6FA5", end_color="4A6FA5", fill_type="solid")

            ws1.append([f"周范围: {week_start} ~ {week_end}"])
            ws1.merge_cells('A1:D1')
            ws1['A1'].font = Font(bold=True, size=14)
            ws1.append([])
            ws1.append(["应用", "本周时长", "历史总时长(h)"])

            summary = self.db.get_week_app_summary(week_start, week_end)
            for s in summary:
                name = s['name'].replace('.exe', '') if s['name'] else ''
                all_time = self.db.get_all_time_app_duration(s['name'])
                all_hours = all_time / 3600.0 if all_time else 0
                ws1.append([name, self._format_duration(s['total_duration']),
                            f"{all_hours:.2f}"])

            for row in ws1.iter_rows(min_row=3, max_row=3, min_col=1, max_col=3):
                for cell in row:
                    cell.font = header_font
                    cell.fill = header_fill

            # Sheet2: 每日使用详情
            ws2 = wb.create_sheet("每日使用详情")
            ws2.append(["日期", "应用", "使用时长"])

            daily = self.db.get_week_daily_usage(week_start, week_end)
            for record in daily:
                name = record['name'].replace('.exe', '') if record['name'] else ''
                ws2.append([record['date'], name,
                            self._format_duration(record['total_duration'])])

            for row in ws2.iter_rows(min_row=1, max_row=1, min_col=1, max_col=3):
                for cell in row:
                    cell.font = header_font
                    cell.fill = header_fill

            # 自动调整列宽
            from openpyxl.utils import get_column_letter
            for ws_sheet in [ws1, ws2]:
                for col_idx in range(1, ws_sheet.max_column + 1):
                    max_length = 0
                    for row_idx in range(1, ws_sheet.max_row + 1):
                        cell = ws_sheet.cell(row=row_idx, column=col_idx)
                        if cell.value:
                            max_length = max(max_length, len(str(cell.value)))
                    ws_sheet.column_dimensions[get_column_letter(col_idx)].width = min(max_length + 4, 50)

        elif date_start and date_end:
            ws_summary = wb.active
            ws_summary.title = "应用使用统计"
            ws_summary.append([f"日期范围: {date_start} ~ {date_end}"])
            ws_summary.merge_cells('A1:C1')
            ws_summary['A1'].font = Font(bold=True, size=14)
            ws_summary.append([])
            ws_summary.append(["应用", "使用时长", "使用时长(秒)"])
            for cell in ws_summary[3]:
                cell.font = header_font
                cell.fill = header_fill
            summary = self.db.get_week_app_summary(date_start, date_end)
            for record in summary:
                name = record['name'].replace('.exe', '') if record['name'] else ''
                ws_summary.append([name, self._format_duration(record['total_duration']),
                                   record['total_duration']])

            ws_daily = wb.create_sheet("每日应用详情")
            ws_daily.append(["日期", "应用", "使用时长", "使用时长(秒)"])
            for cell in ws_daily[1]:
                cell.font = header_font
                cell.fill = header_fill
            for record in self.db.get_week_daily_usage(date_start, date_end):
                name = record['name'].replace('.exe', '') if record['name'] else ''
                ws_daily.append([record['date'], name,
                                 self._format_duration(record['total_duration']),
                                 record['total_duration']])

            ws_documents = wb.create_sheet("文档使用详情")
            ws_documents.append(["日期", "应用", "文档标题", "开始时间", "结束时间", "持续时间"])
            for cell in ws_documents[1]:
                cell.font = header_font
                cell.fill = header_fill
            for record in self.db.get_range_window_titles(date_start, date_end):
                name = record['name'].replace('.exe', '') if record['name'] else ''
                ws_documents.append([
                    record['date'], name, record['title'], record['start_time'],
                    record['end_time'] or "使用中", self._format_duration(record['duration'])
                ])

            from openpyxl.utils import get_column_letter
            for ws_sheet in [ws_summary, ws_daily, ws_documents]:
                for col_idx in range(1, ws_sheet.max_column + 1):
                    max_length = max(
                        (len(str(ws_sheet.cell(row=row_idx, column=col_idx).value))
                         for row_idx in range(1, ws_sheet.max_row + 1)
                         if ws_sheet.cell(row=row_idx, column=col_idx).value),
                        default=0
                    )
                    ws_sheet.column_dimensions[get_column_letter(col_idx)].width = min(max_length + 4, 50)

        wb.save(file_path)

    def export_json(self, file_path, date_str=None, week_start=None, week_end=None,
                    date_start=None, date_end=None):
        """
        导出数据为JSON格式
        JSON（JavaScript对象表示法）：结构化数据通用交换格式
        """
        data = {
            "export_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "type": "day" if date_str else "week" if week_start else "range",
        }

        if date_str:
            data["date"] = date_str

            # 应用使用统计
            summary = self.db.get_day_app_summary(date_str)
            data["app_summary"] = []
            for s in summary:
                name = s['name'].replace('.exe', '') if s['name'] else ''
                data["app_summary"].append({
                    "name": name,
                    "duration_seconds": s['total_duration'],
                    "duration_formatted": self._format_duration(s['total_duration'])
                })

            # 文档使用详情
            titles = self.db.get_day_window_titles(date_str)
            data["document_details"] = []
            for t in titles:
                name = t['name'].replace('.exe', '') if t['name'] else ''
                data["document_details"].append({
                    "app": name,
                    "title": t['title'],
                    "start_time": t['start_time'],
                    "end_time": t['end_time'] or "使用中",
                    "duration_seconds": t['duration'],
                    "duration_formatted": self._format_duration(t['duration'])
                })

        elif week_start and week_end:
            data["week_start"] = week_start
            data["week_end"] = week_end

            # 应用使用统计
            summary = self.db.get_week_app_summary(week_start, week_end)
            data["app_summary"] = []
            for s in summary:
                name = s['name'].replace('.exe', '') if s['name'] else ''
                all_time = self.db.get_all_time_app_duration(s['name'])
                all_hours = all_time / 3600.0 if all_time else 0
                data["app_summary"].append({
                    "name": name,
                    "week_duration_seconds": s['total_duration'],
                    "week_duration_formatted": self._format_duration(s['total_duration']),
                    "all_time_hours": round(all_hours, 2)
                })

            # 每日使用详情
            daily = self.db.get_week_daily_usage(week_start, week_end)
            data["daily_usage"] = []
            for record in daily:
                name = record['name'].replace('.exe', '') if record['name'] else ''
                data["daily_usage"].append({
                    "date": record['date'],
                    "app": name,
                    "duration_seconds": record['total_duration'],
                    "duration_formatted": self._format_duration(record['total_duration'])
                })

        elif date_start and date_end:
            data["date_start"] = date_start
            data["date_end"] = date_end
            data["app_summary"] = []
            for record in self.db.get_week_app_summary(date_start, date_end):
                name = record['name'].replace('.exe', '') if record['name'] else ''
                data["app_summary"].append({
                    "name": name,
                    "duration_seconds": record['total_duration'],
                    "duration_formatted": self._format_duration(record['total_duration'])
                })

            data["daily_usage"] = []
            for record in self.db.get_week_daily_usage(date_start, date_end):
                name = record['name'].replace('.exe', '') if record['name'] else ''
                data["daily_usage"].append({
                    "date": record['date'],
                    "app": name,
                    "duration_seconds": record['total_duration'],
                    "duration_formatted": self._format_duration(record['total_duration'])
                })

            data["document_details"] = []
            for record in self.db.get_range_window_titles(date_start, date_end):
                name = record['name'].replace('.exe', '') if record['name'] else ''
                data["document_details"].append({
                    "date": record['date'],
                    "app": name,
                    "title": record['title'],
                    "start_time": record['start_time'],
                    "end_time": record['end_time'] or "使用中",
                    "duration_seconds": record['duration'],
                    "duration_formatted": self._format_duration(record['duration'])
                })

        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def export_sqlite(self, file_path):
        """
        导出SQLite数据库副本
        使用SQLite在线备份接口生成一致的数据库副本
        """
        db_path = self.db.conn.execute("PRAGMA database_list").fetchone()[2]
        if os.path.normcase(os.path.abspath(db_path)) == os.path.normcase(os.path.abspath(file_path)):
            raise ValueError("导出路径不能与当前数据库文件相同。")
        destination = sqlite3.connect(file_path)
        try:
            self.db.conn.backup(destination)
        finally:
            destination.close()

    def get_day_summary_text(self, date_str):
        """
        生成当天应用使用统计表的制表符分隔文本
        返回文本内容（调用方负责复制到剪贴板）
        """
        summary = self.db.get_day_app_summary(date_str)
        total_duration = sum((record['total_duration'] or 0) for record in summary)
        lines = ["排名\t应用\t使用占比\t总时长"]
        for i, s in enumerate(summary, 1):
            name = s['name'].replace('.exe', '') if s['name'] else ''
            seconds = s['total_duration'] or 0
            percentage = seconds / total_duration * 100 if total_duration else 0
            lines.append(
                f"{i}\t{name}\t{percentage:.1f}%\t{self._format_duration(seconds)}")
        return "\n".join(lines)

    @staticmethod
    def _format_duration(seconds):
        """将秒数格式化为 hh:mm:ss 格式"""
        if not seconds:
            return "00:00:00"
        seconds = int(seconds)
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        secs = seconds % 60
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
