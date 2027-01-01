"""DeskDrawer 官方「日程 / 课表」独立子包（原生兼容 ClassIsland / CSES 课表格式）。"""

from .plugin import SchedulePlugin, create_plugin

__all__ = ["SchedulePlugin", "create_plugin"]
