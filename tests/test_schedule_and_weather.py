"""官方「日程/课表（ClassIsland/CSES）」与「天气（Open-Meteo）」独立子包单测。"""

from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from desktop_drawer.modules.schedule.model import (
    export_classisland_profile,
    get_day_plan_entries,
    import_classisland_profile,
    import_schedule_file,
    normalize_schedule_config,
    resolve_day_schedule,
    update_day_plan_entries,
)
from desktop_drawer.modules.weather.model import (
    format_temp,
    normalize_weather_config,
    parse_open_meteo_forecast,
    search_cities_open_meteo,
    wmo_weather_info,
)


class ScheduleClassIslandTest(unittest.TestCase):
    def _sample_ci_v1_profile(self) -> dict:
        s_cn = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1"
        s_math = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa2"
        s_phy = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa3"
        tl_id = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbb1"
        cp_odd = "cccccccc-cccc-4ccc-8ccc-ccccccccccc1"
        cp_even = "cccccccc-cccc-4ccc-8ccc-ccccccccccc2"
        cp_overlay = "cccccccc-cccc-4ccc-8ccc-ccccccccccc9"
        return {
            "Name": "高二(3)班课表",
            "SelectedClassPlanGroupId": "00000000-0000-0000-0000-000000000001",
            "Subjects": {
                s_cn: {"Name": "语文", "Initial": "语", "TeacherName": "王老师", "IsOutDoor": False},
                s_math: {"Name": "数学", "Initial": "数", "TeacherName": "李老师", "IsOutDoor": False},
                s_phy: {"Name": "物理", "Initial": "物", "TeacherName": "张老师", "IsOutDoor": False},
            },
            "TimeLayouts": {
                tl_id: {
                    "Name": "标准作息",
                    "Layouts": [
                        {"StartSecond": "2024-09-01T08:00:00", "EndSecond": "2024-09-01T08:45:00", "TimeType": 0},
                        {
                            "StartSecond": "2024-09-01T08:45:00",
                            "EndSecond": "2024-09-01T08:55:00",
                            "TimeType": 1,
                            "BreakName": "眼保健操",
                        },
                        {"StartSecond": "2024-09-01T08:55:00", "EndSecond": "2024-09-01T09:40:00", "TimeType": 0},
                    ],
                }
            },
            "ClassPlans": {
                cp_odd: {
                    "Name": "周一单周",
                    "TimeLayoutId": tl_id,
                    "TimeRule": {"WeekDay": 1, "WeekCountDiv": 1, "WeekCountDivTotal": 2},
                    "Classes": [
                        {"SubjectId": s_cn, "IsEnabled": True},
                        {"SubjectId": s_math, "IsEnabled": True},
                    ],
                    "IsEnabled": True,
                    "IsOverlay": False,
                },
                cp_even: {
                    "Name": "周一双周",
                    "TimeLayoutId": tl_id,
                    "TimeRule": {"WeekDay": 1, "WeekCountDiv": 2, "WeekCountDivTotal": 2},
                    "Classes": [
                        {"SubjectId": s_phy, "IsEnabled": True},
                        {"SubjectId": s_cn, "IsEnabled": True},
                    ],
                    "IsEnabled": True,
                    "IsOverlay": False,
                },
                cp_overlay: {
                    "Name": "临时覆盖应忽略",
                    "TimeLayoutId": tl_id,
                    "TimeRule": {"WeekDay": 1, "WeekCountDiv": 0, "WeekCountDivTotal": 2},
                    "Classes": [{"SubjectId": s_phy}],
                    "IsOverlay": True,
                },
            },
        }

    def test_import_export_classisland_v1_and_week_rotation(self) -> None:
        raw = self._sample_ci_v1_profile()
        cfg = import_classisland_profile(raw)
        cfg["semester_start"] = "2027-01-04"  # 周一，第 1 周（单周）
        cfg["show_breaks"] = True
        self.assertEqual(cfg["profile_name"], "高二(3)班课表")
        self.assertEqual(len(cfg["class_plans"]), 2)  # IsOverlay 已跳过

        # 第 1 周（单周）周一 08:20 -> 正在上语文，剩余 25 分钟，下一节是数学
        plan_name, wk, entries = resolve_day_schedule(cfg, datetime(2027, 1, 4, 8, 20, 0))
        self.assertEqual(plan_name, "周一单周")
        self.assertEqual(wk, 1)
        self.assertEqual(len(entries), 3)
        self.assertEqual(entries[0].subject, "语文")
        self.assertEqual(entries[0].teacher, "王老师")
        self.assertEqual(entries[0].status, "current")
        self.assertEqual(entries[0].remaining_min, 25)
        self.assertTrue(entries[1].is_break)
        self.assertEqual(entries[1].subject, "眼保健操")
        self.assertEqual(entries[2].subject, "数学")
        self.assertEqual(entries[2].status, "next")
        self.assertEqual(entries[2].starts_in_min, 35)

        # 第 2 周（双周）周一 08:10 -> 自动切换为物理课
        plan_even, wk2, entries2 = resolve_day_schedule(cfg, datetime(2027, 1, 11, 8, 10, 0))
        self.assertEqual(plan_even, "周一双周")
        self.assertEqual(wk2, 2)
        self.assertEqual(entries2[0].subject, "物理")

        # 导出再重新导入应保持无损兼容
        exported = export_classisland_profile(cfg)
        self.assertIn("ClassPlans", exported)
        self.assertIn("TimeLayouts", exported)
        self.assertIn("Subjects", exported)
        reimported = import_classisland_profile(exported)
        self.assertEqual(len(reimported["class_plans"]), 2)
        self.assertEqual(len(reimported["subjects"]), 3)

    def test_import_classisland_v2_and_cses_yaml_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            # ClassIsland v2 (StartTime / EndTime)
            v2_path = base / "ci_v2.json"
            v2_payload = {
                "Name": "V2Profile",
                "Subjects": {"s1": {"Name": "化学", "Initial": "化", "TeacherName": "陈老师"}},
                "TimeLayouts": {
                    "t1": {
                        "Name": "作息",
                        "Layouts": [{"StartTime": "09:00:00", "EndTime": "09:45:00", "TimeType": 0}],
                    }
                },
                "ClassPlans": {
                    "p1": {
                        "Name": "周二",
                        "TimeLayoutId": "t1",
                        "TimeRule": {"WeekDay": 2, "WeekCountDiv": 0, "WeekCountDivTotal": 2},
                        "Classes": [{"SubjectId": "s1"}],
                    }
                },
            }
            v2_path.write_text(json.dumps(v2_payload, ensure_ascii=False), encoding="utf-8")
            cfg_v2, fmt_v2 = import_schedule_file(v2_path)
            self.assertEqual(fmt_v2, "ClassIsland")
            _pname, _wk, rows = resolve_day_schedule(cfg_v2, datetime(2027, 1, 5, 9, 10, 0))
            self.assertEqual(rows[0].subject, "化学")
            self.assertEqual(rows[0].status, "current")

            # CSES YAML 文件导入
            cses_path = base / "my_cses.yaml"
            cses_path.write_text(
                "\n".join(
                    [
                        "version: 1",
                        "subjects:",
                        "  - name: 生物",
                        "    simplified_name: 生",
                        "    teacher: 周老师",
                        "schedules:",
                        "  - name: 星期三",
                        "    enable_day: 3",
                        "    weeks: all",
                        "    classes:",
                        "      - subject: 生物",
                        "        start_time: '10:00:00'",
                        "        end_time: '10:45:00'",
                    ]
                ),
                encoding="utf-8",
            )
            cfg_cses, fmt_cses = import_schedule_file(cses_path)
            self.assertEqual(fmt_cses, "CSES")
            _pname, _wk, cses_rows = resolve_day_schedule(cfg_cses, datetime(2027, 1, 6, 10, 5, 0))
            self.assertEqual(cses_rows[0].subject, "生物")
            self.assertEqual(cses_rows[0].teacher, "周老师")

    def test_in_app_day_editor_updates_class_plan_cleanly(self) -> None:
        cfg = normalize_schedule_config(None)
        updated = update_day_plan_entries(
            cfg,
            week_day=6,  # 周六
            week_div=0,
            entries=[
                {"start": "09:00", "end": "10:00", "subject": "编程社团", "teacher": "机房 402"},
            ],
            day_label="星期六",
        )
        rows = get_day_plan_entries(updated, week_day=6, week_div=0)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["subject"], "编程社团")
        self.assertEqual(rows[0]["teacher"], "机房 402")


class WeatherModuleModelTest(unittest.TestCase):
    def test_weather_config_units_and_wmo_mapping(self) -> None:
        cfg = normalize_weather_config({"city_name": "杭州", "latitude": 30.27, "longitude": 120.15, "unit": "f", "refresh_minutes": 5})
        self.assertEqual(cfg["city_name"], "杭州")
        self.assertEqual(cfg["unit"], "f")
        self.assertEqual(cfg["refresh_minutes"], 10)  # 下限 10 分钟

        self.assertEqual(format_temp(25.0, "c"), "25°C")
        self.assertEqual(format_temp(25.0, "f"), "77°F")
        self.assertEqual(format_temp(None, "c"), "--")

        key_day, icon_day, _c1 = wmo_weather_info(0, is_day=True)
        key_night, icon_night, _c2 = wmo_weather_info(0, is_day=False)
        self.assertEqual(key_day, "weather.cond.clear")
        self.assertEqual(key_night, "weather.cond.clear")
        self.assertIn("sunny", icon_day)
        self.assertIn("moon", icon_night)

        key_storm, icon_storm, _c3 = wmo_weather_info(95, is_day=True)
        self.assertEqual(key_storm, "weather.cond.thunderstorm")
        self.assertIn("thunderstorm", icon_storm)

    def test_parse_open_meteo_forecast_and_geocoding(self) -> None:
        sample_resp = {
            "current": {
                "temperature_2m": 22.4,
                "apparent_temperature": 21.8,
                "relative_humidity_2m": 46,
                "is_day": 1,
                "weather_code": 2,
                "wind_speed_10m": 11.3,
            },
            "daily": {
                "time": ["2027-01-01", "2027-01-02", "2027-01-03", "2027-01-04"],
                "weather_code": [2, 0, 61, 3],
                "temperature_2m_max": [24.0, 26.2, 19.5, 21.0],
                "temperature_2m_min": [14.1, 15.0, 12.0, 13.4],
            },
        }
        snap = parse_open_meteo_forecast(sample_resp, fetched_at=1798761600.0)
        self.assertTrue(snap["ok"])
        self.assertAlmostEqual(snap["temp_c"], 22.4)
        self.assertEqual(snap["humidity"], 46)
        self.assertEqual(len(snap["daily"]), 4)
        self.assertAlmostEqual(snap["today_max_c"], 24.0)
        self.assertAlmostEqual(snap["today_min_c"], 14.1)

        fake_geo = {
            "results": [
                {"name": "杭州", "admin1": "浙江省", "country": "中国", "latitude": 30.29365, "longitude": 120.16142}
            ]
        }
        with patch("desktop_drawer.modules.weather.model._http_get_json", return_value=fake_geo):
            cities = search_cities_open_meteo("杭州", language="zh_CN")
        self.assertEqual(len(cities), 1)
        self.assertEqual(cities[0]["name"], "杭州")
        self.assertIn("浙江省", cities[0]["region"])
        self.assertAlmostEqual(cities[0]["latitude"], 30.2936, places=4)


if __name__ == "__main__":
    unittest.main()
