"""官方「日程/课表（ClassIsland/CSES）」与「天气（Open-Meteo）」独立子包单测。"""

from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from desktop_drawer.modules.schedule.ics_parser import (
    calendar_event_matches_date,
    parse_ics_text,
)
from desktop_drawer.modules.schedule.model import (
    export_classisland_profile,
    get_day_plan_entries,
    import_classisland_profile,
    import_ics_file,
    import_schedule_file,
    normalize_schedule_config,
    resolve_day_schedule,
    slice_visible_entries,
    update_day_plan_entries,
)
from desktop_drawer.modules.weather.model import (
    fetch_weather_for_config,
    format_temp,
    locate_by_ip,
    met_symbol_to_wmo,
    normalize_weather_config,
    parse_met_norway_forecast,
    parse_open_meteo_forecast,
    parse_wttr_forecast,
    parse_xiaomi_weather,
    provider_uses_coords,
    resolve_located_city,
    search_cities_open_meteo,
    search_cities_xiaomi,
    wmo_weather_info,
    wwo_code_to_wmo,
    xiaomi_code_to_wmo,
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

    def test_max_visible_clamping_and_active_window_slicing(self) -> None:
        cfg = normalize_schedule_config({**normalize_schedule_config(None), "max_visible": 99})
        self.assertEqual(cfg["max_visible"], 12)
        cfg_neg = normalize_schedule_config({**normalize_schedule_config(None), "max_visible": -3})
        self.assertEqual(cfg_neg["max_visible"], 0)

        items = [
            {"subject": "第1节", "status": "done"},
            {"subject": "第2节", "status": "done"},
            {"subject": "第3节", "status": "current"},
            {"subject": "第4节", "status": "next"},
            {"subject": "第5节", "status": "upcoming"},
            {"subject": "第6节", "status": "upcoming"},
        ]
        # 0 表示不限制，返回全部
        all_rows, idx_all = slice_visible_entries(items, 0)
        self.assertEqual(len(all_rows), 6)
        self.assertEqual(idx_all, 2)

        # 限制最多 3 条：从当前进行中（第3节）起展示 3、4、5 节
        win3, idx3 = slice_visible_entries(items, 3)
        self.assertEqual([r["subject"] for r in win3], ["第3节", "第4节", "第5节"])
        self.assertEqual(idx3, 0)

        # 接近末尾（第5节为 current）限制最多 3 条：自动回退补满 3 条（第4、5、6节）
        tail_items = [
            {"subject": "第1节", "status": "done"},
            {"subject": "第2节", "status": "done"},
            {"subject": "第3节", "status": "done"},
            {"subject": "第4节", "status": "done"},
            {"subject": "第5节", "status": "current"},
            {"subject": "第6节", "status": "next"},
        ]
        win_tail, idx_tail = slice_visible_entries(tail_items, 3)
        self.assertEqual([r["subject"] for r in win_tail], ["第4节", "第5节", "第6节"])
        self.assertEqual(idx_tail, 1)

    def test_ics_calendar_import_rrule_and_merge_with_classes(self) -> None:
        from datetime import date, timedelta, timezone

        ics_sample = "\r\n".join(
            [
                "BEGIN:VCALENDAR",
                "VERSION:2.0",
                "PRODID:-//Test//Calendar//EN",
                "BEGIN:VEVENT",
                "UID:ev-allday-1",
                "SUMMARY:期末复习日",
                "DTSTART;VALUE=DATE:20270104",
                "DTEND;VALUE=DATE:20270105",
                "LOCATION:图书馆",
                "BEGIN:VALARM",
                "TRIGGER:-PT15M",
                "SUMMARY:闹钟不应覆盖标题",
                "END:VALARM",
                "END:VEVENT",
                "BEGIN:VEVENT",
                "UID:ev-meeting-1",
                "SUMMARY:项目周会\\,核心",
                " 讨论",
                "DTSTART;TZID=Asia/Shanghai:20270104T083000",
                "DTEND;TZID=Asia/Shanghai:20270104T091500",
                "LOCATION:会议室 A",
                "RRULE:FREQ=WEEKLY;BYDAY=MO,WE;INTERVAL=1;COUNT=4",
                "EXDATE;TZID=Asia/Shanghai:20270106T083000",
                "END:VEVENT",
                "BEGIN:VEVENT",
                "UID:ev-cancelled",
                "STATUS:CANCELLED",
                "SUMMARY:已取消活动",
                "DTSTART;VALUE=DATE:20270104",
                "END:VEVENT",
                "END:VCALENDAR",
            ]
        )
        tz8 = timezone(timedelta(hours=8))
        events = parse_ics_text(ics_sample, source="work.ics", local_tz=tz8)
        self.assertEqual(len(events), 2)
        all_day = next(e for e in events if e["id"] == "ev-allday-1")
        meeting = next(e for e in events if e["id"] == "ev-meeting-1")

        self.assertTrue(all_day["all_day"])
        self.assertEqual(all_day["title"], "期末复习日")
        self.assertEqual(all_day["date"], "2027-01-04")
        self.assertEqual(all_day["end_date"], "2027-01-04")

        self.assertEqual(meeting["title"], "项目周会,核心讨论")
        self.assertEqual(meeting["start"], "08:30")
        self.assertEqual(meeting["end"], "09:15")
        self.assertTrue(calendar_event_matches_date(meeting, date(2027, 1, 4)))   # 周一第 1 次
        self.assertFalse(calendar_event_matches_date(meeting, date(2027, 1, 6)))  # EXDATE 排除周三
        self.assertTrue(calendar_event_matches_date(meeting, date(2027, 1, 11)))  # 下周一第 3 次
        self.assertFalse(calendar_event_matches_date(meeting, date(2027, 1, 18))) # 超过 COUNT=4

        # 通过文件导入自动识别 .ics 并与课表按时间顺序合并
        with tempfile.TemporaryDirectory() as tmp:
            ics_path = Path(tmp) / "personal.ics"
            ics_path.write_text(ics_sample, encoding="utf-8")
            base_cfg = import_classisland_profile(self._sample_ci_v1_profile())
            base_cfg["semester_start"] = "2027-01-04"
            merged, fmt = import_schedule_file(ics_path, base_config=base_cfg, local_tz=tz8)
            self.assertIn("iCalendar", fmt)
            self.assertEqual(len(merged["calendar_events"]), 2)

            # 2027-01-04 08:40：应包含全天事件 + 08:00 语文 + 08:30 项目周会 + 08:55 数学
            _pname, _wk, rows = resolve_day_schedule(merged, datetime(2027, 1, 4, 8, 40, 0))
            titles = [r.subject for r in rows]
            self.assertEqual(titles[0], "期末复习日")
            self.assertTrue(rows[0].is_all_day)
            self.assertEqual(titles[1:], ["语文", "项目周会,核心讨论", "数学"])
            self.assertEqual(rows[2].status, "current")
            self.assertTrue(rows[2].is_calendar)

            # 重复导入同一 .ics 文件不产生重复条目
            merged2, cnt2 = import_ics_file(ics_path, base_config=merged, local_tz=tz8)
            self.assertEqual(cnt2, 2)
            self.assertEqual(len(merged2["calendar_events"]), 2)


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

    def test_xiaomi_weather_parse_search_and_codes(self) -> None:
        self.assertEqual(xiaomi_code_to_wmo(0), 0)
        self.assertEqual(xiaomi_code_to_wmo(4), 95)
        self.assertEqual(xiaomi_code_to_wmo(7), 61)
        self.assertEqual(xiaomi_code_to_wmo(18), 45)

        sample_xiaomi = {
            "current": {
                "temperature": {"unit": "℃", "value": "21"},
                "feelsLike": {"unit": "℃", "value": "22"},
                "humidity": {"unit": "%", "value": "56"},
                "weather": "0",
                "pubTime": "2027-01-01T14:25:00+08:00",
                "wind": {"speed": {"unit": "km/h", "value": "6.5"}},
            },
            "forecastDaily": {
                "pubTime": "2027-01-01T14:10:00+08:00",
                "sunRiseSet": {
                    "value": [
                        {"from": "2027-01-01T07:00:00+08:00", "to": "2027-01-01T17:30:00+08:00"},
                        {"from": "2027-01-02T07:00:00+08:00", "to": "2027-01-02T17:31:00+08:00"},
                        {"from": "2027-01-03T07:00:00+08:00", "to": "2027-01-03T17:32:00+08:00"},
                        {"from": "2027-01-04T07:00:00+08:00", "to": "2027-01-04T17:33:00+08:00"},
                    ]
                },
                "temperature": {
                    "value": [
                        {"from": "23", "to": "9"},
                        {"from": "18", "to": "7"},
                        {"from": "15", "to": "5"},
                        {"from": "20", "to": "8"},
                    ]
                },
                "weather": {
                    "value": [
                        {"from": "1", "to": "1"},
                        {"from": "7", "to": "2"},
                        {"from": "0", "to": "0"},
                        {"from": "4", "to": "2"},
                    ]
                },
            },
        }
        snap = parse_xiaomi_weather(sample_xiaomi, fetched_at=1798761600.0)
        self.assertTrue(snap["ok"])
        self.assertEqual(snap["provider"], "xiaomi")
        self.assertAlmostEqual(snap["temp_c"], 21.0)
        self.assertAlmostEqual(snap["feels_c"], 22.0)
        self.assertEqual(snap["humidity"], 56)
        self.assertTrue(snap["is_day"])
        self.assertEqual(snap["weather_code"], 0)
        self.assertAlmostEqual(snap["today_max_c"], 23.0)
        self.assertAlmostEqual(snap["today_min_c"], 9.0)
        self.assertEqual(len(snap["daily"]), 4)
        self.assertEqual(snap["daily"][1]["weather_code"], 61)
        self.assertEqual(snap["daily"][3]["weather_code"], 95)

        fake_search = [
            {
                "name": "海淀",
                "affiliation": "北京, 中国",
                "locationKey": "weathercn:101010200",
                "latitude": "39.956",
                "longitude": "116.310",
            },
            {
                "name": "无效项",
                "affiliation": "",
                "locationKey": "other:999",
            },
        ]
        with patch("desktop_drawer.modules.weather.model._xiaomi_get_json", return_value=fake_search):
            found = search_cities_xiaomi("海淀", language="zh_CN")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["name"], "海淀")
        self.assertEqual(found[0]["location_key"], "weathercn:101010200")
        self.assertEqual(found[0]["region"], "北京 · 中国")

    def test_met_norway_and_wttr_parsers(self) -> None:
        self.assertEqual(met_symbol_to_wmo("clearsky_night"), (0, False))
        self.assertEqual(met_symbol_to_wmo("heavyrainandthunder"), (95, True))
        self.assertEqual(wwo_code_to_wmo(113), 0)
        self.assertEqual(wwo_code_to_wmo(389), 95)

        met_payload = {
            "geometry": {"coordinates": [120.1551, 30.2741, 20]},
            "properties": {
                "timeseries": [
                    {
                        "time": "2027-01-01T04:00:00Z",
                        "data": {
                            "instant": {
                                "details": {
                                    "air_temperature": 14.5,
                                    "relative_humidity": 62.0,
                                    "wind_speed": 3.0,
                                }
                            },
                            "next_1_hours": {"summary": {"symbol_code": "partlycloudy_day"}},
                        },
                    },
                    {
                        "time": "2027-01-01T10:00:00Z",
                        "data": {
                            "instant": {"details": {"air_temperature": 10.2}},
                            "next_1_hours": {"summary": {"symbol_code": "cloudy"}},
                        },
                    },
                    {
                        "time": "2027-01-02T04:00:00Z",
                        "data": {
                            "instant": {"details": {"air_temperature": 16.0}},
                            "next_6_hours": {"summary": {"symbol_code": "rain"}},
                        },
                    },
                ]
            },
        }
        met_snap = parse_met_norway_forecast(met_payload, fetched_at=1798761600.0)
        self.assertEqual(met_snap["provider"], "met_norway")
        self.assertAlmostEqual(met_snap["temp_c"], 14.5)
        self.assertEqual(met_snap["humidity"], 62)
        self.assertEqual(met_snap["weather_code"], 2)
        self.assertAlmostEqual(met_snap["today_max_c"], 14.5)
        self.assertAlmostEqual(met_snap["today_min_c"], 10.2)
        self.assertEqual(len(met_snap["daily"]), 2)
        self.assertEqual(met_snap["daily"][1]["weather_code"], 61)

        wttr_payload = {
            "current_condition": [
                {
                    "temp_C": "19",
                    "FeelsLikeC": "18",
                    "humidity": "50",
                    "windspeedKmph": "9",
                    "weatherCode": "116",
                    "localObsDateTime": "2027-01-01 02:00 PM",
                }
            ],
            "weather": [
                {"date": "2027-01-01", "maxtempC": "22", "mintempC": "11", "hourly": [{"time": "1200", "weatherCode": "116"}]},
                {"date": "2027-01-02", "maxtempC": "20", "mintempC": "10", "hourly": [{"time": "1200", "weatherCode": "302"}]},
            ],
        }
        wttr_snap = parse_wttr_forecast(wttr_payload, fetched_at=1798761600.0)
        self.assertEqual(wttr_snap["provider"], "wttr")
        self.assertAlmostEqual(wttr_snap["temp_c"], 19.0)
        self.assertEqual(wttr_snap["weather_code"], 2)
        self.assertEqual(wttr_snap["daily"][1]["weather_code"], 63)

    def test_provider_modes_ip_location_and_dispatch(self) -> None:
        self.assertFalse(provider_uses_coords("xiaomi"))
        self.assertTrue(provider_uses_coords("open_meteo"))
        self.assertTrue(provider_uses_coords("met_norway"))
        self.assertFalse(provider_uses_coords("wttr"))

        # 默认新配置使用 xiaomi 且自动匹配预设 location_key
        fresh = normalize_weather_config(None)
        self.assertEqual(fresh["provider"], "xiaomi")
        self.assertEqual(fresh["location_key"], "weathercn:101010100")

        # 旧版配置（无 provider 字段）兼容保留 open_meteo
        legacy = normalize_weather_config({"city_name": "杭州", "latitude": 30.27, "longitude": 120.15})
        self.assertEqual(legacy["provider"], "open_meteo")
        self.assertEqual(legacy["location_key"], "weathercn:101210101")

        # IP 自动定位 + 小米城市反查
        fake_ip = {
            "status": "success",
            "country": "中国",
            "regionName": "浙江省",
            "city": "杭州市",
            "lat": 30.2936,
            "lon": 120.1614,
        }
        fake_mi = [
            {
                "name": "杭州",
                "affiliation": "浙江, 中国",
                "locationKey": "weathercn:101210101",
                "latitude": "30.2741",
                "longitude": "120.1551",
            }
        ]
        with patch("desktop_drawer.modules.weather.model._http_get_json", return_value=fake_ip):
            ip_loc = locate_by_ip(language="zh_CN")
            self.assertEqual(ip_loc["city_name"], "杭州")
            self.assertAlmostEqual(ip_loc["latitude"], 30.2936, places=4)
            with patch("desktop_drawer.modules.weather.model._xiaomi_get_json", return_value=fake_mi):
                mi_loc = resolve_located_city("xiaomi", language="zh_CN")
                self.assertEqual(mi_loc["location_key"], "weathercn:101210101")
                self.assertEqual(mi_loc["city_name"], "杭州")

        with patch("desktop_drawer.modules.weather.model.fetch_xiaomi_weather", return_value={"ok": True, "provider": "xiaomi"}) as m_mi:
            res = fetch_weather_for_config({"provider": "xiaomi", "city_name": "北京"})
            self.assertEqual(res["provider"], "xiaomi")
            m_mi.assert_called_once()


if __name__ == "__main__":
    unittest.main()
