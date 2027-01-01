import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import RinUI
import DeskDrawerUI

// 官方天气模块总控设置页（全球城市搜索 + 热门城市快选 + 温标/刷新周期/详情预报开关）
Column {
    id: root

    property var bridge: null
    readonly property var hostWin: Window.window
    readonly property var refreshChoices: [15, 30, 60, 120]
    spacing: 4

    function t(key, fallback) {
        if (bridge && bridge.strings && bridge.strings[key])
            return bridge.strings[key]
        return fallback || ""
    }

    Connections {
        target: root.bridge
        ignoreUnknownSignals: true
        function onRefreshFinished(ok, message) {
            if (root.hostWin && root.hostWin.showToast)
                root.hostWin.showToast(ok ? "success" : "warning", message, "", 2000)
        }
    }

    // 分组 1：城市与同步
    Text {
        typography: Typography.BodyStrong
        text: root.t("weather.settings.locationSection", "Location")
        bottomPadding: 4
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_weather_sunny_20_regular"
        title: root.bridge ? root.bridge.cityDisplay : root.t("weather.settings.city", "City")
        description: (root.t("weather.settings.lastUpdated", "Last updated") + ": "
            + (root.bridge ? root.bridge.lastUpdatedText : "--"))

        Button {
            enabled: !(root.bridge && root.bridge.loading)
            icon.name: "ic_fluent_arrow_sync_20_regular"
            text: (root.bridge && root.bridge.loading)
                ? root.t("weather.loading", "Updating…")
                : root.t("weather.settings.refreshBtn", "Refresh")
            onClicked: if (root.bridge) root.bridge.refreshNow()
        }
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_search_20_regular"
        title: root.t("weather.settings.searchTitle", "Search city")
        description: root.t("weather.settings.searchDesc", "")

        RowLayout {
            spacing: 8

            TextField {
                id: citySearchField
                Layout.preferredWidth: 190
                placeholderText: root.t("weather.settings.searchPlaceholder", "City name")
                onAccepted: if (root.bridge) root.bridge.searchCity(text)
            }

            Button {
                enabled: !(root.bridge && root.bridge.searching)
                icon.name: "ic_fluent_search_20_regular"
                text: root.t("weather.settings.searchBtn", "Search")
                onClicked: if (root.bridge) root.bridge.searchCity(citySearchField.text)
            }
        }
    }

    // 城市搜索结果列表（搜索后展示，点击即切换并拉取该城天气）
    Frame {
        visible: root.bridge && (root.bridge.searchResults || []).length > 0
        width: parent.width
        padding: 8

        Column {
            width: parent.width
            spacing: 4

            Repeater {
                model: root.bridge ? root.bridge.searchResults : []

                delegate: Button {
                    width: parent.width
                    flat: true
                    text: modelData.label
                    onClicked: {
                        if (root.bridge) {
                            root.bridge.selectCity(
                                modelData.name,
                                modelData.region,
                                modelData.latitude,
                                modelData.longitude
                            )
                            citySearchField.text = ""
                        }
                    }
                }
            }
        }
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_earth_20_regular"
        title: root.t("weather.settings.presetCity", "Quick select city")

        ScrollComboBox {
            Layout.preferredWidth: 210
            model: {
                const list = root.bridge ? (root.bridge.presetCities || []) : []
                const out = []
                for (let i = 0; i < list.length; ++i)
                    out.push(list[i].label)
                return out
            }
            currentIndex: {
                const list = root.bridge ? (root.bridge.presetCities || []) : []
                const cur = root.bridge ? root.bridge.cityName : ""
                for (let i = 0; i < list.length; ++i) {
                    if (list[i].name === cur)
                        return i
                }
                return 0
            }
            onActivated: (idx) => {
                if (root.bridge)
                    root.bridge.selectPresetCity(idx)
            }
        }
    }

    // 分组 2：显示与刷新
    Item { width: 1; height: 8 }

    Text {
        typography: Typography.BodyStrong
        text: root.t("weather.settings.displaySection", "Display & Refresh")
        bottomPadding: 4
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_temperature_20_regular"
        title: root.t("weather.settings.unit", "Temperature unit")

        ScrollComboBox {
            Layout.preferredWidth: 160
            model: [
                root.t("weather.settings.unit.c", "Celsius °C"),
                root.t("weather.settings.unit.f", "Fahrenheit °F")
            ]
            currentIndex: (root.bridge && root.bridge.unit === "f") ? 1 : 0
            onActivated: (idx) => {
                if (root.bridge)
                    root.bridge.setUnit(idx === 1 ? "f" : "c")
            }
        }
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_timer_20_regular"
        title: root.t("weather.settings.refreshInterval", "Auto refresh interval")

        ScrollComboBox {
            Layout.preferredWidth: 160
            model: [
                root.t("weather.settings.interval.15", "15 min"),
                root.t("weather.settings.interval.30", "30 min"),
                root.t("weather.settings.interval.60", "1 hour"),
                root.t("weather.settings.interval.120", "2 hours")
            ]
            currentIndex: {
                const cur = root.bridge ? root.bridge.refreshMinutes : 30
                const idx = root.refreshChoices.indexOf(cur)
                return idx >= 0 ? idx : 1
            }
            onActivated: (idx) => {
                if (root.bridge && idx >= 0 && idx < root.refreshChoices.length)
                    root.bridge.setRefreshMinutes(root.refreshChoices[idx])
            }
        }
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_weather_humidity_20_regular"
        title: root.t("weather.settings.showDetails", "Show feels-like & humidity")

        Switch {
            checked: root.bridge ? root.bridge.showDetails : true
            checkedText: ""
            uncheckedText: ""
            onToggled: if (root.bridge) root.bridge.setShowDetails(checked)
        }
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_calendar_3_day_20_regular"
        title: root.t("weather.settings.showForecast", "Show 3-day forecast")
        description: root.t("weather.settings.showForecastDesc", "")

        Switch {
            checked: root.bridge ? root.bridge.showForecast : true
            checkedText: ""
            uncheckedText: ""
            onToggled: if (root.bridge) root.bridge.setShowForecast(checked)
        }
    }

    Item { width: 1; height: 8 }
}
