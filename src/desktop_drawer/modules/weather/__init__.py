"""DeskDrawer 官方「天气」独立子包（Open-Meteo 实时天气与未来预报，免密钥开箱即用）。"""

from .plugin import WeatherPlugin, create_plugin

__all__ = ["WeatherPlugin", "create_plugin"]
