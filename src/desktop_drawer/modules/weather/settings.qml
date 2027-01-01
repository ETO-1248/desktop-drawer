import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import RinUI
import DeskDrawerUI

// 官方天气模块总控设置页（多天气源切换 + 小米/wttr 城市搜索弹窗 + Open-Meteo/MET 经纬度手动与网络定位）
Column {
    id: root

    property var bridge: null
    readonly property var hostWin: Window.window
    readonly property var refreshChoices: [15, 30, 60, 120]
    spacing: 4

    function t(key, fallback) {
        if (bridge && bridge.strings && bridge.strings[key] !== undefined && bridge.strings[key] !== "")
            return bridge.strings[key]
        return fallback || ""
    }

    function syncCoordInputs() {
        if (!root.bridge)
            return
        if (!latField.activeFocus)
            latField.text = root.bridge.latitudeText
        if (!lonField.activeFocus)
            lonField.text = root.bridge.longitudeText
        if (!coordNameField.activeFocus)
            coordNameField.text = root.bridge.cityName
    }

    Component.onCompleted: syncCoordInputs()
    onBridgeChanged: syncCoordInputs()

    Connections {
        target: root.bridge
        ignoreUnknownSignals: true
        function onConfigChanged() {
            root.syncCoordInputs()
        }
        function onRefreshFinished(ok, message) {
            if (root.hostWin && root.hostWin.showToast)
                root.hostWin.showToast(ok ? "success" : "warning", message, "", 2000)
        }
        function onLocateFinished(ok, message) {
            if (root.hostWin && root.hostWin.showToast)
                root.hostWin.showToast(ok ? "success" : "warning", message, "", 2400)
        }
    }

    // 分组 1：天气源与位置
    Text {
        typography: Typography.BodyStrong
        text: root.t("weather.settings.locationSection", "Source & Location")
        bottomPadding: 4
    }

    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_weather_sunny_20_regular"
        title: root.bridge ? root.bridge.cityDisplay : root.t("weather.settings.city", "City")
        description: {
            if (!root.bridge)
                return ""
            var parts = [root.bridge.providerDisplayName]
            if (root.bridge.providerUsesCoords)
                parts.push(root.bridge.coordinatesDisplay)
            parts.push(root.t("weather.settings.lastUpdated", "Last updated") + ": " + root.bridge.lastUpdatedText)
            return parts.join("  ·  ")
        }

        Button {
            enabled: !(root.bridge && root.bridge.loading)
            icon.name: "ic_fluent_arrow_sync_20_regular"
            text: (root.bridge && root.bridge.loading)
                ? root.t("weather.loading", "Updating…")
                : root.t("weather.settings.refreshBtn", "Refresh")
            onClicked: if (root.bridge) root.bridge.refreshNow()
        }
    }

    // 天气数据源选择
    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_cloud_20_regular"
        title: root.t("weather.settings.provider", "Weather source")
        description: (root.bridge && root.bridge.providerUsesCoords)
            ? root.t("weather.settings.providerCoordsDesc", "Uses latitude & longitude coordinates")
            : root.t("weather.settings.providerCityDesc", "Uses city search or auto location")

        ScrollComboBox {
            Layout.preferredWidth: 210
            model: {
                const list = root.bridge ? (root.bridge.providerOptions || []) : []
                const out = []
                for (let i = 0; i < list.length; ++i)
                    out.push(list[i].label)
                return out
            }
            currentIndex: {
                const list = root.bridge ? (root.bridge.providerOptions || []) : []
                const cur = root.bridge ? root.bridge.provider : "xiaomi"
                for (let i = 0; i < list.length; ++i) {
                    if (list[i].id === cur)
                        return i
                }
                return 0
            }
            onActivated: (idx) => {
                const list = root.bridge ? (root.bridge.providerOptions || []) : []
                if (root.bridge && idx >= 0 && idx < list.length)
                    root.bridge.setProvider(list[idx].id)
            }
        }
    }

    // 城市模式（小米天气 / wttr.in）：选择城市弹窗按钮 + 自动定位按钮
    SettingCard {
        visible: !(root.bridge && root.bridge.providerUsesCoords)
        width: parent.width
        icon.name: "ic_fluent_location_20_regular"
        title: root.t("weather.settings.selectCityTitle", "City")
        description: root.bridge ? root.bridge.cityDisplay : ""

        RowLayout {
            spacing: 8

            Button {
                enabled: !(root.bridge && root.bridge.locating)
                icon.name: "ic_fluent_my_location_20_regular"
                text: (root.bridge && root.bridge.locating)
                    ? root.t("weather.settings.locating", "Locating…")
                    : root.t("weather.settings.autoLocateCityBtn", "Auto locate")
                onClicked: if (root.bridge) root.bridge.locateNow()
            }

            Button {
                highlighted: true
                icon.name: "ic_fluent_search_20_regular"
                text: root.t("weather.settings.chooseCityBtn", "Choose city")
                onClicked: {
                    if (root.bridge)
                        root.bridge.clearSearch()
                    cityPickerDialogLoader.active = true
                    if (cityPickerDialogLoader.item)
                        cityPickerDialogLoader.item.openFresh()
                }
            }
        }
    }

    // 坐标模式（Open-Meteo / MET Norway）：网络获取本地经纬度 + 手动填写经纬度
    SettingCard {
        visible: !!(root.bridge && root.bridge.providerUsesCoords)
        width: parent.width
        icon.name: "ic_fluent_my_location_20_regular"
        title: root.t("weather.settings.networkCoordsTitle", "Auto detect local coordinates")
        description: root.t("weather.settings.networkCoordsDesc", "Fetch current latitude and longitude from network")

        Button {
            highlighted: true
            enabled: !(root.bridge && root.bridge.locating)
            icon.name: "ic_fluent_my_location_20_regular"
            text: (root.bridge && root.bridge.locating)
                ? root.t("weather.settings.locating", "Locating…")
                : root.t("weather.settings.fetchCoordsBtn", "Get local coordinates")
            onClicked: if (root.bridge) root.bridge.locateNow()
        }
    }

    Frame {
        visible: !!(root.bridge && root.bridge.providerUsesCoords)
        width: parent.width
        padding: 14

        ColumnLayout {
            width: parent.width
            spacing: 10

            RowLayout {
                Layout.fillWidth: true
                spacing: 8

                IconWidget {
                    icon: "ic_fluent_globe_20_regular"
                    size: 18
                    color: Theme.currentTheme.colors.textColor
                }

                Text {
                    typography: Typography.BodyStrong
                    text: root.t("weather.settings.manualCoordsTitle", "Manual coordinates")
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 10

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4

                    Text {
                        typography: Typography.Caption
                        color: Theme.currentTheme.colors.textSecondaryColor
                        text: root.t("weather.settings.latitude", "Latitude")
                    }

                    TextField {
                        id: latField
                        Layout.fillWidth: true
                        placeholderText: "-90 ~ 90"
                        onAccepted: {
                            if (root.bridge)
                                root.bridge.applyCoordinates(latField.text, lonField.text, coordNameField.text)
                        }
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4

                    Text {
                        typography: Typography.Caption
                        color: Theme.currentTheme.colors.textSecondaryColor
                        text: root.t("weather.settings.longitude", "Longitude")
                    }

                    TextField {
                        id: lonField
                        Layout.fillWidth: true
                        placeholderText: "-180 ~ 180"
                        onAccepted: {
                            if (root.bridge)
                                root.bridge.applyCoordinates(latField.text, lonField.text, coordNameField.text)
                        }
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 10

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4

                    Text {
                        typography: Typography.Caption
                        color: Theme.currentTheme.colors.textSecondaryColor
                        text: root.t("weather.settings.locationLabel", "Display name")
                    }

                    TextField {
                        id: coordNameField
                        Layout.fillWidth: true
                        placeholderText: root.t("weather.settings.locationLabelPlaceholder", "City or place label")
                        onAccepted: {
                            if (root.bridge)
                                root.bridge.applyCoordinates(latField.text, lonField.text, coordNameField.text)
                        }
                    }
                }

                Button {
                    Layout.alignment: Qt.AlignBottom
                    highlighted: true
                    text: root.t("weather.settings.applyCoordsBtn", "Apply")
                    onClicked: {
                        if (root.bridge)
                            root.bridge.applyCoordinates(latField.text, lonField.text, coordNameField.text)
                    }
                }
            }
        }
    }

    // 启动时自动定位开关
    SettingCard {
        width: parent.width
        icon.name: "ic_fluent_earth_20_regular"
        title: root.t("weather.settings.autoLocateStartup", "Auto locate on startup")
        description: root.t("weather.settings.autoLocateStartupDesc", "Automatically detect your city or coordinates when starting")

        Switch {
            checked: root.bridge ? root.bridge.autoLocate : false
            checkedText: ""
            uncheckedText: ""
            onToggled: if (root.bridge) root.bridge.setAutoLocate(checked)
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

    // 城市搜索与选择弹窗（按需懒加载，关闭后销毁释放 ListView 内存）
    Loader {
        id: cityPickerDialogLoader
        active: false
        sourceComponent: Dialog {
            id: cityPickerDialog
            parent: Overlay.overlay
            anchors.centerIn: parent
            modal: true
            title: root.t("weather.settings.chooseCityTitle", "Choose City")

            function openFresh() {
                modalSearchField.text = ""
                open()
                modalSearchField.forceActiveFocus()
            }

            onClosed: cityPickerDialogLoader.active = false

            ColumnLayout {
                Layout.fillWidth: true
                Layout.preferredWidth: 420
                spacing: 10

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8

                    TextField {
                        id: modalSearchField
                        Layout.fillWidth: true
                        placeholderText: root.t("weather.settings.searchPlaceholder", "Enter city name")
                        onAccepted: if (root.bridge) root.bridge.searchCity(text)
                    }

                    Button {
                        highlighted: true
                        enabled: !(root.bridge && root.bridge.searching)
                        icon.name: "ic_fluent_search_20_regular"
                        text: root.t("weather.settings.searchBtn", "Search")
                        onClicked: if (root.bridge) root.bridge.searchCity(modalSearchField.text)
                    }
                }

                Text {
                    Layout.fillWidth: true
                    typography: Typography.Caption
                    color: Theme.currentTheme.colors.textSecondaryColor
                    text: {
                        if (!root.bridge)
                            return ""
                        if (root.bridge.searching)
                            return root.t("weather.settings.searching", "Searching…")
                        if (root.bridge.hasSearched && (root.bridge.searchResults || []).length === 0)
                            return root.t("weather.settings.noSearchResult", "No matching city found")
                        if ((root.bridge.searchResults || []).length > 0)
                            return root.t("weather.settings.searchResultHint", "Click a city below to apply")
                        return root.t("weather.settings.presetHint", "Search above or pick a common city")
                    }
                }

                Frame {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 240
                    padding: 4

                    ListView {
                        id: cityResultList
                        anchors.fill: parent
                        clip: true
                        spacing: 2
                        model: {
                            if (!root.bridge)
                                return []
                            const res = root.bridge.searchResults || []
                            if (res.length > 0)
                                return res
                            if (root.bridge.hasSearched)
                                return []
                            return root.bridge.presetCities || []
                        }

                        ScrollBar.vertical: ScrollBar {
                            policy: ScrollBar.AsNeeded
                        }

                        delegate: Rectangle {
                            id: cityRow
                            width: cityResultList.width - 10
                            height: 36
                            radius: 6
                            color: cityRowMouse.containsMouse
                                ? Theme.currentTheme.colors.subtleSecondaryColor
                                : "transparent"

                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 10
                                anchors.rightMargin: 10
                                spacing: 8

                                Text {
                                    typography: Typography.BodyStrong
                                    color: Theme.currentTheme.colors.textColor
                                    text: modelData.name || ""
                                }

                                Text {
                                    Layout.fillWidth: true
                                    typography: Typography.Caption
                                    color: Theme.currentTheme.colors.textSecondaryColor
                                    elide: Text.ElideRight
                                    text: modelData.region || ""
                                }
                            }

                            MouseArea {
                                id: cityRowMouse
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: {
                                    if (root.bridge) {
                                        root.bridge.selectCityWithKey(
                                            modelData.name || "",
                                            modelData.region || "",
                                            Number(modelData.latitude || 0),
                                            Number(modelData.longitude || 0),
                                            modelData.location_key || ""
                                        )
                                    }
                                    cityPickerDialog.accept()
                                }
                            }
                        }
                    }
                }
            }

            footer: DialogButtonBox {
                Button {
                    text: root.t("weather.settings.cancel", "Cancel")
                    DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
                    onClicked: cityPickerDialog.reject()
                }
            }
        }
    }
}
